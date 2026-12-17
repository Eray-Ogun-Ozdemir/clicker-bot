"""Playing a whole collection: every recording in turn, going on after a failure, with a score and a summary."""
import json
import threading

import pytest

import app


def recording(folder, name, scenarios=None):
    file = folder / f"{name}.json"
    step = {"action": "input", "url": "https://a.test/", "selector": "#a", "value": "{{ad}}" if scenarios else "x"}
    data = {"url": "https://a.test/", "viewport": {"width": 800, "height": 600}, "steps": [step]}
    if scenarios:
        data["testData"] = [{"ad": value} for value in scenarios]
    file.write_text(json.dumps(data))
    return file


@pytest.fixture
def window(root, monkeypatch, tmp_path):
    shown = []
    monkeypatch.setattr(app.messagebox, "showerror", lambda *args, **kwargs: shown.append(args[1]))
    monkeypatch.setattr(app.messagebox, "showinfo", lambda *args, **kwargs: shown.append(args[1]))
    main = app.MainWindow(root)
    main.shown = shown
    main.library.add_collection("Giriş testleri")
    for file in (recording(tmp_path, "giris", ["Ada", "Can"]), recording(tmp_path, "sepet"),
                 recording(tmp_path, "odeme")):
        main.library.add("Giriş testleri", file)
    return main


def play(window, monkeypatch, fail=(), stop_at=None):
    """Play the collection with fake runs; fail names the captions that fail. Returns the captions played
    and the scores shown."""
    captions, scores = [], []
    monkeypatch.setattr(window.scoreboard, "show", lambda score: scores.append(
        (score.unit, score.passed, score.failed, score.waiting)))

    def run(path, *args, caption="", control=None, on_step=None, **kwargs):
        captions.append(caption)
        on_step(1)
        control.stop()
        if caption == stop_at:
            window.user_stop.set()
            return False
        if caption in fail:
            raise ValueError("Hedef bulunamadı")
        return True
    monkeypatch.setattr(app, "run", run)
    before = set(threading.enumerate())
    window.play_collection("Giriş testleri")
    for thread in threading.enumerate():
        if thread not in before:
            thread.join(10)
    window.apply_events()
    return captions, scores


def test_every_recording_plays_and_a_failure_does_not_stop_the_rest(window, monkeypatch):
    captions, scores = play(window, monkeypatch, fail={"giris · Senaryo 2/2"})
    assert captions == ["giris · Senaryo 1/2", "giris · Senaryo 2/2", "sepet", "odeme"]
    assert scores == [("recording", 0, 0, 3), ("recording", 0, 1, 2), ("recording", 1, 1, 1),
                      ("recording", 2, 1, 0)]
    assert window.status.get() == "Hata" and not window.busy
    assert window.shown == ["Giriş testleri: 3 kayıttan 2 tanesi geçti, 1 tanesi hata verdi.\n"
                            "giris · Senaryo 2/2 · 1. adım: Hedef bulunamadı"]


def test_all_passing(window, monkeypatch):
    statuses = []
    window.status.trace_add("write", lambda *_: statuses.append(window.status.get()))
    play(window, monkeypatch)
    assert [s for s in statuses if "(" in s] == ["Oynatılıyor · giris (1/3)", "Oynatılıyor · sepet (2/3)",
                                                 "Oynatılıyor · odeme (3/3)"]
    assert statuses[-1] == "Hazır"
    assert window.shown == [] and "Giriş testleri: 3 kaydın hepsi geçti." in window.history.get("1.0", "end")


def test_a_stop_leaves_the_rest_not_run(window, monkeypatch):
    captions, scores = play(window, monkeypatch, stop_at="sepet")
    assert captions == ["giris · Senaryo 1/2", "giris · Senaryo 2/2", "sepet"]
    assert scores[-1] == ("recording", 1, 0, 2)
    assert "kalan kayıtlar çalıştırılmadı" in window.history.get("1.0", "end")


def test_a_missing_recording_counts_as_failed(window, monkeypatch, tmp_path):
    (tmp_path / "sepet.json").unlink()
    captions, scores = play(window, monkeypatch)
    assert captions == ["giris · Senaryo 1/2", "giris · Senaryo 2/2", "odeme"]
    assert scores[-1] == ("recording", 2, 1, 0)
    assert "sepet: Kayıt dosyası bulunamadı." in window.shown[0]


def test_repeating_a_collection_counts_rounds(window, monkeypatch):
    window.set_repeat("count", 2, 0)
    captions, scores = play(window, monkeypatch, fail={"Tur 1/2 · sepet"})
    assert captions[:4] == ["Tur 1/2 · giris · Senaryo 1/2", "Tur 1/2 · giris · Senaryo 2/2", "Tur 1/2 · sepet",
                            "Tur 1/2 · odeme"] and len(captions) == 8
    assert scores[-1] == ("round", 1, 1, 0)
    assert window.shown[0].startswith("Giriş testleri: 2 turda 1 hata.")


def test_an_empty_collection_says_so(window, monkeypatch):
    window.library.add_collection("Boş")
    window.play_collection("Boş")
    assert window.shown == ["Boş koleksiyonunda kayıt yok."] and not window.busy


# ---- the sidebar ----

def select(panel, name):
    panel.select_collection(name)
    panel.update()


def test_the_play_button_shows_for_a_selected_collection(window, monkeypatch):
    panel = window.collections_panel
    assert not panel.play_holder.winfo_manager()
    select(panel, "Giriş testleri")
    assert panel.play_holder.winfo_manager() and panel.play_button.cget("text") == "▶  Koleksiyonu oynat"
    played = []
    monkeypatch.setattr(panel, "play_collection", played.append)
    panel.play_button.invoke()
    assert played == ["Giriş testleri"]


def test_the_play_button_is_off_while_busy(window):
    panel = window.collections_panel
    select(panel, "Giriş testleri")
    window.busy = True
    panel.show_play_button()
    assert panel.play_button.instate(["disabled"])


def test_the_menu_plays_the_collection(window, monkeypatch):
    panel = window.collections_panel
    played = []
    monkeypatch.setattr(panel, "play_collection", played.append)
    monkeypatch.setattr(panel.menu, "tk_popup", lambda *args: None)
    item = next(item for item, value in panel.items.items() if value == ("Giriş testleri", None))
    panel.tree.see(item)
    panel.update()
    y = panel.tree.bbox(item)[1] + 2
    panel.show_menu(type("Event", (), {"y": y, "x_root": 0, "y_root": 0})())
    labels = [panel.menu.entrycget(i, "label") for i in range(panel.menu.index("end") + 1)
              if panel.menu.type(i) == "command"]
    assert labels[0] == "Koleksiyonu oynat"
    panel.menu.invoke(0)
    assert played == ["Giriş testleri"]


def test_a_stop_after_a_failure_still_counts_it(window, monkeypatch):
    captions, scores = play(window, monkeypatch, fail={"giris · Senaryo 1/2"}, stop_at="giris · Senaryo 2/2")
    assert scores[-1] == ("recording", 0, 1, 2)  # giris failed before the stop; the other two did not run


def test_a_stop_after_a_failed_round_still_counts_it(window, monkeypatch):
    window.set_repeat("count", 3, 0)
    captions, scores = play(window, monkeypatch, fail={"Tur 1/3 · giris · Senaryo 1/2"},
                            stop_at="Tur 1/3 · sepet")
    assert scores[-1] == ("round", 0, 1, 2)


def test_a_stop_between_two_scenarios_opens_no_browser(window, monkeypatch):
    """stop() signals the control of the run that just ended; the next scenario must not start."""
    captions = []

    class Control:
        def __init__(self):
            if captions:  # the worker replaces the control between giris's two scenarios: stop() lands now
                window.user_stop.set()  # what stop() does, without its Tk calls from this thread
                window.control.stop()
            self.stopped = False

        def stop(self, cancel=False):
            self.stopped = True

    monkeypatch.setattr(app, "Control", Control)
    monkeypatch.setattr(app, "run", lambda path, *args, caption="", **kwargs: captions.append(caption) or True)
    before = set(threading.enumerate())
    window.play_collection("Giriş testleri")
    for thread in threading.enumerate():
        if thread not in before:
            thread.join(10)
    window.apply_events()
    assert captions == ["giris · Senaryo 1/2"]


def test_the_log_names_a_failure_screenshot(window, monkeypatch, tmp_path):
    shot = tmp_path / "sepet-hata-20261217-101500.png"
    shot.write_bytes(b"png")

    def run(path, *args, caption="", control=None, on_step=None, **kwargs):
        on_step(1)
        control.stop()
        if caption == "sepet":
            error = ValueError("Hedef bulunamadı")
            error.screenshot = shot
            raise error
        return True
    monkeypatch.setattr(app, "run", run)
    before = set(threading.enumerate())
    window.play_collection("Giriş testleri")
    for thread in threading.enumerate():
        if thread not in before:
            thread.join(10)
    window.apply_events()
    line = "sepet · 1. adım: Hedef bulunamadı (ekran görüntüsü: sepet-hata-20261217-101500.png)"
    assert line in window.shown[0] and "(ekran görüntüsü: sepet-hata" in window.history.get("1.0", "end")
