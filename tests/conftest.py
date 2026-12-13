"""Shared fixtures: settings in a temporary folder, Turkish by default, and headless browser runs
against a local test site."""
import gc
import json
import os
import sys
import tkinter as tk
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["CLICKER_BOT_LANGUAGE"] = "tr"
os.environ["CLICKER_BOT_THEME"] = "light"

import i18n  # noqa: E402
import recorder  # noqa: E402
import theme  # noqa: E402
from site_server import PAGES, Site  # noqa: E402


@pytest.fixture(autouse=True)
def settings(tmp_path, monkeypatch):
    """Never touch the real settings.json or collections.json."""
    path = tmp_path / "settings" / "settings.json"
    monkeypatch.setattr(theme, "settings_path", lambda: path)
    monkeypatch.setenv("CLICKER_BOT_LANGUAGE", "tr")
    i18n.reset()
    yield path
    i18n.reset()


@pytest.fixture
def root(monkeypatch):
    """A hidden Tk window, or a skip where there is no display. Palette listeners registered by its
    widgets are dropped with it, so a later palette change never paints a destroyed window."""
    monkeypatch.setattr(theme, "_listeners", [])
    try:
        window = tk.Tk()
    except tk.TclError as exc:  # no display
        pytest.skip(f"Tk is not available: {exc}")
    window.withdraw()
    yield window
    window.destroy()
    # Free the Tk objects here, on the main thread. Left to a later garbage collection, they can be
    # freed on a browser test's background thread, and Tcl aborts the whole process for that.
    gc.collect()


@pytest.fixture
def english(monkeypatch):
    monkeypatch.setenv("CLICKER_BOT_LANGUAGE", "en")
    i18n.reset()


@pytest.fixture(scope="session")
def _site():
    site = Site()
    yield site
    site.close()


@pytest.fixture
def site(_site):
    _site.take_hits()
    _site.pages = dict(PAGES)
    return _site


@pytest.fixture
def browser(monkeypatch):
    """Run recorder.run with headless Chromium and short pauses between steps. Returns the keyword
    arguments of each browser launch, before headless is forced."""
    real = recorder.sync_playwright
    launches = []

    class Headless:
        def __enter__(self):
            self.manager = real()
            driver = self.manager.__enter__()
            launch = driver.chromium.launch
            driver.chromium.launch = lambda **kw: launches.append(kw) or launch(
                **{**kw, "channel": None, "headless": True})
            return driver

        def __exit__(self, *exc):
            return self.manager.__exit__(*exc)

    monkeypatch.setattr(recorder, "sync_playwright", Headless)
    monkeypatch.setattr(recorder.random, "uniform", lambda a, b: 0.05)
    return launches


def bar_button(page, label):
    """A button of the in-browser control bar (it lives in an open shadow root)."""
    return page.locator("clicker-bot-overlay button", has_text=label)


@pytest.fixture
def record(browser, tmp_path, monkeypatch):
    """record(url, actions, finish="Bitir") drives a recording: actions(page) acts in the browser,
    then the bar's Bitir (or İptal) button ends it. Returns the saved recording, or None."""
    real_pause = recorder.pause

    def run(url, actions, finish="Bitir", name="flow.json"):
        file = tmp_path / name

        def pause(page, seconds, control):
            if seconds != float("inf"):
                return real_pause(page, seconds, control)
            actions(page)
            if not control.stopped and finish:
                bar_button(page, i18n.t(finish)).click()
            real_pause(page, seconds, control)

        monkeypatch.setattr(recorder, "pause", pause)
        try:
            recorder.run(file, url, status=lambda message: None)
        finally:
            monkeypatch.setattr(recorder, "pause", real_pause)
        return json.loads(file.read_text(encoding="utf-8")) if file.exists() else None

    return run


@pytest.fixture
def flow(tmp_path):
    """flow(url, steps, **fields) writes a recording file and returns its path."""
    def write(url, steps, name="flow.json", **fields):
        file = tmp_path / name
        file.write_text(json.dumps({"url": url, "viewport": {"width": 1000, "height": 700}, "steps": steps,
                                    **fields}), encoding="utf-8")
        return file
    return write


@pytest.fixture
def play(browser):
    """play(file) replays a recording; returns (result, status messages)."""
    def run(file, **kwargs):
        messages = []
        result = recorder.run(file, status=messages.append, **kwargs)
        return result, messages
    return run
