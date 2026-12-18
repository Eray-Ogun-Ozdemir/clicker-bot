"""The main window: built against a temporary settings folder, without a browser."""
import json

import pytest

import app
import theme


@pytest.fixture
def window(root, monkeypatch):
    shown = []
    monkeypatch.setattr(app.messagebox, "showerror", lambda *args, **kwargs: shown.append(args[1]))
    monkeypatch.setattr(app.messagebox, "showinfo", lambda *args, **kwargs: shown.append(args[1]))
    main = app.MainWindow(root)
    main.shown = shown
    root.update_idletasks()
    return main


def labels(widget):
    """Text of every label under widget, in creation order."""
    found = []
    for child in widget.winfo_children():
        try:
            found.append(child.cget("text"))
        except Exception:
            pass
        found += labels(child)
    return found


def test_the_window_shows_every_section(window, root):
    texts = labels(root)
    for text in ("Başlangıç URL’si", "Hazırlama yöntemi", "Hesap bilgileri · isteğe bağlı", "Görünüm", "Dil",
                 "Oynatma hızı", "Normal", "Hızlı", "Beklemesiz", "Tarayıcıyı göstermeden oynat",
                 "∿    İşlem günlüğü", "● Hazır"):
        assert text in texts, text
    assert [button.cget("text") for button in window.buttons] == ["Kaydı başlat", "Kayıt dosyasını oynat",
                                                                    "Kaydı incele"]


def test_playback_options_are_saved(window, settings):
    fast = next(w for w in all_widgets(window.panel) if text_of(w) == "Hızlı")
    window.choose_speed("fast")  # what a click on Hızlı runs; a hidden window receives no clicks
    assert window.speed.get() == "fast"
    assert fast.cget("fg") == theme.RED  # painted as chosen
    assert json.loads(settings.read_text(encoding="utf-8"))["playbackSpeed"] == "fast"


def test_saved_playback_options_are_restored(root, settings):
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"playbackSpeed": "instant", "headless": True}), encoding="utf-8")
    window = app.MainWindow(root)
    assert window.speed.get() == "instant" and window.headless.get() is True


def test_manual_mode_changes_the_start_button_and_disables_the_account(window):
    window.choose_mode("manual")
    assert window.buttons[0].cget("text") == "Akışı oluştur"
    assert all(str(entry.cget("state")) == "disabled" for entry in window.fields)
    window.choose_mode("record")
    assert window.buttons[0].cget("text") == "Kaydı başlat"
    assert all(str(entry.cget("state")) == "normal" for entry in window.fields)


def test_recording_needs_a_valid_url(window, monkeypatch):
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **kwargs: pytest.fail("no dialog expected"))
    window.address.set("example")
    window.start(True)
    assert window.url_error.cget("text").startswith("⚠  http:// veya https://")
    assert window.status.get() == "Hata" and not window.busy


def test_worker_reports_reach_the_log_and_status(window):
    window.busy = True
    window.status.set("Oynatılıyor")
    for event in (("status", "1. adım: Tıklama"), ("summary", (2, [], False, 3.5)), ("done", None)):
        window.events.put(event)
    window.update()
    log = window.history.get("1.0", "end")
    assert "1. adım: Tıklama" in log and "2 senaryonun hepsi geçti." in log
    assert window.status.get() == "Hazır" and not window.busy


def test_a_failed_scenario_is_reported(window):
    window.events.put(("summary", (3, [(2, 4)], False, 3.5)))
    window.update()
    assert window.status.get() == "Hata"
    assert window.shown and window.shown[0].startswith("3 senaryodan 2 tanesi geçti. Başarısız senaryolar: 2.")


def all_widgets(widget):
    for child in widget.winfo_children():
        yield child
        yield from all_widgets(child)


def text_of(widget):
    try:
        return widget.cget("text")
    except Exception:
        return None


def test_choosers_follow_a_palette_change(window, root):
    window.choose_speed("instant")
    theme.switch_palette(root, True)
    try:
        options = {text_of(w): w for w in all_widgets(window.panel) if text_of(w) in ("Normal", "Beklemesiz")}
        assert options["Beklemesiz"].cget("bg") == theme.SELECTED and options["Beklemesiz"].cget("fg") == theme.RED
        assert options["Normal"].cget("bg") == theme.BG and options["Normal"].cget("fg") == theme.MUTED
    finally:
        theme.switch_palette(root, False)
