"""Repeating a playback: rounds, the pause between them, the summary, the main window and the command line."""
import json
import sys
import threading
import tkinter as tk
import time

import pytest

import app
import recorder
import terms
from repeat import Tally, parse_pause, parse_rounds, repeat_rounds


@pytest.mark.parametrize("text, rounds", [("20", 20), (" 3 ", 3), ("forever", None), ("sonsuz", None)])
def test_reading_the_number_of_rounds(text, rounds):
    assert parse_rounds(text) == rounds


@pytest.mark.parametrize("text", ["0", "-2", "2.5", "çok", "100001"])
def test_a_wrong_number_of_rounds_is_refused(text):
    with pytest.raises(ValueError, match="Tur sayısı"):
        parse_rounds(text)


def test_reading_the_pause():
    assert [parse_pause(text) for text in ("0", "5", "2,5")] == [0, 5, 2.5]
    with pytest.raises(ValueError, match="Turlar arası bekleme"):
        parse_pause("-1")


def test_rounds_with_a_pause_between_them():
    played, waits = [], []
    last = repeat_rounds(3, 2, lambda n: played.append(n) or True, lambda: False, waits.append)
    assert played == [1, 2, 3] and waits == [2, 2] and last == 3  # no pause after the last round


def test_until_stopped_ends_on_a_stop_or_a_halt():
    played = []
    stop = threading.Event()
    repeat_rounds(None, 0, lambda n: played.append(n) or (n < 4 or stop.set() or True), stop.is_set, None)
    assert played == [1, 2, 3, 4]
    assert repeat_rounds(None, 0, lambda n: n < 2, lambda: False, None) == 2  # halted in round 2


def test_the_summary_counts_rounds_and_lists_failures():
    tally = Tally("giris.json", 5)
    tally.completed = 5
    tally.fail(2, "Senaryo 1/2", 4, "Hedef bulunamadı")
    tally.fail(2, "Senaryo 2/2", None, "Sayfa açılmadı")
    tally.fail(4, "", 3, "Metin yok")
    assert tally.summary() == ("giris.json: 5 turda 2 hata. 3 tur geçti.\n"
                               "Tur 2 · Senaryo 1/2 · 4. adım: Hedef bulunamadı\n"
                               "Tur 2 · Senaryo 2/2: Sayfa açılmadı\n"
                               "Tur 4 · 3. adım: Metin yok")
    assert tally.summary(limit=1).endswith("… ve 2 hata daha (hepsi işlem günlüğünde).")


def test_a_stopped_round_counts_only_when_it_failed():
    tally = Tally("giris.json", None)
    tally.completed, tally.stopped = 3, True
    assert tally.headline() == "giris.json: 3 turun hepsi geçti. Tekrar elle durduruldu."
    tally.fail(4, "", 2, "Hata")
    assert tally.headline() == "giris.json: 4 turda 1 hata. 3 tur geçti. Tekrar elle durduruldu."


# ---- the main window ----

@pytest.fixture
def window(root, monkeypatch, tmp_path):
    shown = []
    monkeypatch.setattr(app.messagebox, "showerror", lambda *args, **kwargs: shown.append(args[1]))
    main = app.MainWindow(root)
    main.shown = shown
    main.file = tmp_path / "giris.json"
    main.file.write_text(json.dumps({"url": "https://a.test/", "viewport": {"width": 800, "height": 600},
                                     "steps": [{"action": "click", "url": "https://a.test/", "selector": "#a"}]}))
    return main


def fake_runs(monkeypatch, fail_on=()):
    """Replace playback: round numbers in fail_on fail at step 1. Returns the captions played."""
    captions = []

    def run(path, *args, caption="", on_step=None, control=None, **kwargs):
        captions.append(caption)
        on_step(1)
        control.stop()  # as the closing browser does at the end of every run
        if len(captions) in fail_on:
            raise ValueError("Hedef bulunamadı")
        return True

    monkeypatch.setattr(app, "run", run)
    return captions


def finish(window, thread_started):
    """Wait for the worker, then apply its reports as the Tk loop would."""
    for thread in threading.enumerate():
        if thread not in thread_started:
            thread.join(10)
    window.apply_events()


def test_repeating_a_number_of_times(window, monkeypatch, settings):
    captions = fake_runs(monkeypatch, fail_on={2})
    window.set_repeat("count", 3, 0)
    assert window.repeat_button.cget("text") == "↻  3 tur"
    before = set(threading.enumerate())
    window.start(False, window.file)
    finish(window, before)
    assert captions == ["Tur 1/3", "Tur 2/3", "Tur 3/3"]  # the failure did not stop the repeat
    assert window.status.get() == "Hata" and not window.busy
    assert window.shown == ["giris.json: 3 turda 1 hata. 2 tur geçti.\nTur 2 · 1. adım: Hedef bulunamadı"]
    saved = json.loads(settings.read_text(encoding="utf-8"))
    assert saved["repeat"] == "count" and saved["repeatCount"] == 3


def test_stopping_during_the_pause_between_rounds(window, monkeypatch):
    captions = fake_runs(monkeypatch)
    window.set_repeat("forever", 10, 30)
    assert window.repeat_button.cget("text") == "↻  Durdurana kadar · 30 sn"
    before = set(threading.enumerate())
    window.start(False, window.file)
    statuses = []
    window.status.trace_add("write", lambda *_: statuses.append(window.status.get()))
    pausing = "Turlar arası bekleme · sıradaki: Tur 2"
    deadline = time.monotonic() + 5
    while pausing not in statuses and time.monotonic() < deadline:  # the round, then the pause after it
        window.apply_events()
        time.sleep(0.01)
    assert statuses[-2:] == ["Oynatılıyor · Tur 1", pausing]
    started = time.monotonic()
    window.stop()
    finish(window, before)
    assert time.monotonic() - started < 5 and captions == ["Tur 1"]  # the 30 s pause ended at once
    assert "giris.json: 1 turun hepsi geçti. Tekrar elle durduruldu." in window.history.get("1.0", "end")


def dialog(root, monkeypatch, answer, **chosen):
    """Open the repeat dialog with chosen values; answer(dialog) fills it in before it waits."""
    shown = {}

    def wait(self, window=None):
        shown["dialog"] = self
        answer(self)
    monkeypatch.setattr(app.RepeatDialog, "wait_window", wait)
    result = app.RepeatDialog(root, **({"mode": "once", "count": 10, "pause": 0} | chosen)).result
    shown["dialog"].destroy()
    return result, shown["dialog"]


def test_the_dialog_returns_the_choice(root, monkeypatch):
    def answer(box):
        box.choose("count")
        assert str(box.count_field.cget("state")) == "normal" and str(box.pause_field.cget("state")) == "normal"
        box.count_field.delete(0, "end")
        box.count_field.insert(0, "25")
        box.pause_field.delete(0, "end")
        box.pause_field.insert(0, "2,5")
        box.ok()
    result, _ = dialog(root, monkeypatch, answer)
    assert result == {"mode": "count", "count": 25, "pause": 2.5}


def test_the_dialog_refuses_a_wrong_number(root, monkeypatch):
    errors = []

    def answer(box):
        box.count_field.delete(0, "end")
        box.count_field.insert(0, "sıfır")
        box.ok()
        errors.append(box.error.cget("text"))  # the dialog stays open with the reason
    result, _ = dialog(root, monkeypatch, answer, mode="count")
    assert result is None and errors[0].startswith("⚠  Tur sayısı")


def test_once_leaves_the_fields_off(root, monkeypatch):
    def answer(box):
        assert str(box.count_field.cget("state")) == "disabled" and str(box.pause_field.cget("state")) == "disabled"
        box.choose("forever")
        assert str(box.count_field.cget("state")) == "disabled" and str(box.pause_field.cget("state")) == "normal"
        box.ok()
    result, _ = dialog(root, monkeypatch, answer, count=7, pause=3)
    assert result == {"mode": "forever", "count": 7, "pause": 3}


def test_the_choice_is_restored(window, root, settings):
    window.set_repeat("count", 20, 5)
    again = app.MainWindow(tk.Toplevel(root))
    assert again.repeat_choice() == (20, 5) and again.repeat_button.cget("text") == "↻  20 tur · 5 sn"


def test_the_window_cannot_shrink_below_its_options_and_buttons(window, root):
    before = root.minsize()
    window.set_repeat("count", 100_000, 2.5)  # the longest choice widens the playback row
    root.update_idletasks()
    width, height = root.minsize()
    assert width >= root.winfo_reqwidth() and height >= root.winfo_reqheight() and width > before[0]


def test_once_plays_as_before(window, monkeypatch):
    captions = fake_runs(monkeypatch, fail_on={1})
    before = set(threading.enumerate())
    window.start(False, window.file)
    finish(window, before)
    assert captions == [""] and window.shown == ["Hedef bulunamadı"]  # a single run: the error dialog


# ---- the command line ----

def test_repeat_from_the_command_line(monkeypatch, tmp_path, capsys):
    terms.accept()
    file = tmp_path / "giris.json"
    file.write_text(json.dumps({"url": "https://a.test/", "viewport": {"width": 800, "height": 600},
                                "steps": [{"action": "click", "url": "https://a.test/", "selector": "#a"}]}))
    calls = []

    def run(path, *args, caption="", on_step=None, **kwargs):
        calls.append((caption, kwargs["speed"]))
        on_step(1)
        if len(calls) == 2:
            raise ValueError("Hedef bulunamadı")
        return True

    monkeypatch.setattr(recorder, "run", run)
    monkeypatch.setattr(sys, "argv", ["recorder.py", "play", str(file), "--repeat", "3", "--speed", "fast"])
    with pytest.raises(SystemExit) as exit_:
        recorder.main()
    assert exit_.value.code == 1  # a failing round fails the command
    assert calls == [("Tur 1/3", "fast"), ("Tur 2/3", "fast"), ("Tur 3/3", "fast")]
    out = capsys.readouterr().out
    assert "✗ giris.json: 3 turda 1 hata. 2 tur geçti." in out and "\n    Tur 2 · 1. adım: Hedef bulunamadı\n" in out
    assert "Tur 2/3\n▸ giris\n    ✗ 1. adımda hata" in out


def test_repeat_plays_in_a_fresh_browser_every_round(site, flow, browser):
    file = flow(site.url, [{"action": "click", "url": site.url, "selector": "#gonder"},
                           {"action": "sleep", "url": site.url, "selector": "", "seconds": 0.3}])
    tally = recorder.repeat_playback(file, [(None, json.loads(file.read_text(encoding="utf-8")))], 2, 0,
                                     speed="instant", headless=True)
    assert tally.completed == 2 and not tally.failures
    assert len(browser) == 2  # one browser per round
    assert len(site.take_hits()) == 2


def test_failures_name_their_screenshots(tmp_path):
    kept = tmp_path / "giris-hata-20261217-101500.png"
    kept.write_bytes(b"png")
    tally = Tally("giris.json", 3)
    tally.fail(1, "", 2, "Hedef bulunamadı", tmp_path / "giris-hata-20261217-101000.png")  # pruned since
    tally.fail(3, "", 2, "Hedef bulunamadı", kept)
    assert tally.failure_lines() == [
        "Tur 1 · 2. adım: Hedef bulunamadı (ekran görüntüsü: giris-hata-20261217-101000.png)",
        "Tur 3 · 2. adım: Hedef bulunamadı (ekran görüntüsü: giris-hata-20261217-101500.png)",
        "Kayıt başına en yeni 5 ekran görüntüsü saklanır; eskileri silindi."]


def test_a_summary_of_one_round_in_english(english):
    tally = Tally("giris.json", 1)
    tally.completed = 1
    assert tally.headline() == "giris.json: the 1 round passed."
