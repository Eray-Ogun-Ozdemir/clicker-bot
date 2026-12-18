"""The activity log: its plain text for the command line, the window's view of the same calls, and how a
playback fills it."""
import json
import threading
from pathlib import Path

import pytest

import app
import journal
import logview
from journal import PlainJournal, duration_text, result_text


def test_durations():
    assert [duration_text(s) for s in (0.04, 4.25, 12, 72.4)] == ["0 sn", "4,2 sn", "12 sn", "1 dk 12 sn"]


@pytest.mark.parametrize("args, text", [
    (("passed", 3, 4.2), "3 adım · 4,2 sn"),
    (("failed", 0, 1.5, 3), "3. adımda hata · 1,5 sn"),
    (("stopped", 0, None, 2, "bar"), "2. adımda · tarayıcıdaki Durdur ile durduruldu"),
    (("stopped", 0, None, None, "closed"), "tarayıcı penceresi kapatıldı"),
    (("not_run",), "koşmadı"),
])
def test_result_lines(args, text):
    assert result_text(*args) == text


def plain(calls):
    lines = []
    page = PlainJournal(lines.append)
    for name, *args in calls:
        getattr(page, name)(*args)
    return "\n".join(lines)


def test_the_plain_log_of_a_round():
    text = plain([("playback", "giris.json", ["Hız: Normal"], "10:15:00"), ("round", "Tur 1/2"), ("item", "giris"),
                  ("step", 1, "Tıklama"), ("result", "failed", 0, 1.5, 1),
                  ("failure", "Hedef bulunamadı", Path("giris-hata.png")), ("pause", 2, "Tur 2/2"),
                  ("summary", ["giris.json: 1 turda 1 hata.", "Tur 1 · 1. adım: Hedef bulunamadı"], False, 3)])
    assert text == ("\n── 10:15:00 · giris.json\n    Hız: Normal\nTur 1/2\n▸ giris\n    1. adım: Tıklama\n"
                    "    ✗ 1. adımda hata · 1,5 sn\n        Hedef bulunamadı\n        Ekran görüntüsü: giris-hata.png\n"
                    "2 sn bekleniyor; sıradaki: Tur 2/2\n\n✗ giris.json: 1 turda 1 hata. Toplam süre: 3 sn.\n"
                    "    Tur 1 · 1. adım: Hedef bulunamadı")


def test_the_view_answers_every_call_of_the_plain_log():
    calls = {name for name in vars(PlainJournal) if not name.startswith("_") and name != "write"}
    assert calls <= set(vars(logview.JournalView))


def test_the_queue_carries_only_journal_calls():
    put = []
    queue = journal.QueueJournal(put.append)
    queue.step(2, "Yazı")
    assert put == [("journal", ("step", (2, "Yazı"), {}))]
    with pytest.raises(AttributeError):
        queue.write


# ---- the window's view ----

@pytest.fixture
def view(root):
    return logview.JournalView(root)


def tags_at(view, text):
    return set(view.text.tag_names(view.text.search(text, "1.0")))


def test_a_result_lands_on_its_recordings_line(view):
    view.playback("Giriş testleri", ["Hız: Hızlı"], "10:15:00")
    view.item("giris")
    view.step(1, "Tıklama")
    view.result("passed", 1, 2.0)
    view.item("sepet")
    view.result("stopped", 0, 1.0, 2, "app")
    lines = view.plain_text().splitlines()
    assert lines[2:] == ["✓ giris · 1 adım · 2 sn", "1. adım: Tıklama",
                         "■ sepet · 2. adımda · Oynatmayı durdur ile durduruldu · 1 sn"]
    assert "icon_passed" in tags_at(view, "✓") and "icon_stopped" in tags_at(view, "■")


def test_steps_can_be_hidden_and_the_choice_is_kept(view, root):
    view.item("giris")
    view.step(1, "Tıklama")
    view.show_steps.set(False)
    view.toggle_steps()
    assert view.text.tag_cget("step", "elide") in (True, 1, "1")
    assert logview.JournalView(root).show_steps.get() is False


def test_a_screenshot_name_opens_the_file(view, monkeypatch, tmp_path):
    shot = tmp_path / "giris-hata.png"
    opened = []
    monkeypatch.setattr(logview, "open_file", lambda path, parent=None: opened.append(path))
    view.failure("Hedef bulunamadı", shot)
    tag = next(tag for tag in tags_at(view, "giris-hata.png") if tag.startswith("link") and tag != "link")
    assert view.text.tk.call(view.text, "tag", "bind", tag, "<Button-1>")  # clicking the name opens it
    view.open_link(tag)
    assert opened == [shot] and "link" in tags_at(view, "giris-hata.png")


def test_clear_and_save(view, monkeypatch, tmp_path):
    view.playback("giris.json", [], "10:15:00")
    view.info("Hazır")
    target = tmp_path / "gunluk.txt"
    monkeypatch.setattr(logview.filedialog, "asksaveasfilename", lambda **kwargs: str(target))
    view.save_as_text()
    assert target.read_text(encoding="utf-8") == "10:15:00  giris.json\nHazır\n"
    view.clear()
    assert view.plain_text() == "" and view.empty.winfo_manager() == "place"


def test_the_log_cannot_be_typed_into(view):
    view.info("Hazır")
    view.text.focus_force()
    view.text.event_generate("<Key>", keysym="a")
    view.text.update()
    assert view.plain_text() == "Hazır\n"


# ---- a playback fills it ----

def test_a_collection_playback_in_the_log(root, monkeypatch, tmp_path):
    monkeypatch.setattr(app.messagebox, "showerror", lambda *args, **kwargs: None)
    window = app.MainWindow(root)
    window.library.add_collection("Giriş testleri")
    for name in ("giris", "sepet", "odeme"):
        file = tmp_path / f"{name}.json"
        file.write_text(json.dumps({"url": "https://a.test/", "viewport": {"width": 800, "height": 600},
                                    "steps": [{"action": "click", "url": "https://a.test/", "selector": "#a"}]}))
        window.library.add("Giriş testleri", file)

    def run(path, *args, control=None, on_step=None, journal=None, **kwargs):
        on_step(1)
        journal.step(1, "Tıklama")
        control.stop()
        if path.stem == "sepet":
            window.user_stop.set()  # Oynatmayı durdur during sepet
            control.reason = "app"
            return False
        return True
    monkeypatch.setattr(app, "run", run)
    before = set(threading.enumerate())
    window.play_collection("Giriş testleri")
    for thread in threading.enumerate():
        if thread not in before:
            thread.join(10)
    window.apply_events()
    lines = [line for line in window.journal.plain_text().splitlines() if line]
    assert lines[0].endswith("Giriş testleri koleksiyonu · 3 kayıt")
    assert lines[2:] == ["✓ giris · 1 adım · 0 sn", "1. adım: Tıklama",
                         "■ sepet · 1. adımda · Oynatmayı durdur ile durduruldu · 0 sn", "1. adım: Tıklama",
                         "– odeme · koşmadı",
                         lines[-2], "Rapor: report.html"]
    assert lines[-2].startswith("■ Giriş testleri: 3 kayıttan 1 tanesi geçti. Oynatma durduruldu")
