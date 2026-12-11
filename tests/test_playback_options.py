"""Playback speed and playing without a browser window."""
import pytest

import recorder

HIT = "<script>function hit(n) { fetch('/hit?' + n); }</script>"


@pytest.fixture
def three_clicks(site, flow):
    url = site.serve("/sayfa", HIT + "".join(f"<button id=b{n} onclick=\"hit('{n}')\">{n}</button>"
                                             for n in range(1, 4)))
    return flow(url, [{"action": "click", "url": url, "selector": f"button[id=b{n}]"} for n in range(1, 4)])


@pytest.fixture
def pauses(monkeypatch):
    drawn = []
    monkeypatch.setattr(recorder.random, "uniform", lambda a, b: drawn.append((a, b)) or 0.01)
    return drawn


@pytest.mark.parametrize("speed, expected", [("normal", [(1, 2)] * 2), ("fast", [(0.2, 0.5)] * 2),
                                              ("instant", [])])
def test_speed_sets_the_pause_between_steps(site, three_clicks, play, pauses, speed, expected):
    assert play(three_clicks, speed=speed)[0] is True
    assert pauses == expected
    assert site.take_hits() == ["1", "2", "3"]


def test_an_unknown_speed_is_refused(three_clicks, play):
    with pytest.raises(ValueError, match="^Bilinmeyen oynatma hızı: slow$"):
        play(three_clicks, speed="slow")


def test_headless_playback_opens_no_window(site, three_clicks, play, browser):
    assert play(three_clicks, headless=True, speed="instant")[0] is True
    assert browser[-1]["headless"] is True and site.take_hits() == ["1", "2", "3"]
    play(three_clicks, speed="instant")
    assert browser[-1]["headless"] is False


def test_recording_always_shows_the_browser(site, browser, record, monkeypatch):
    url = site.serve("/kayit", "<button>Bir</button>")
    real_run = recorder.run
    monkeypatch.setattr(recorder, "run", lambda *args, **kwargs: real_run(*args, **kwargs, headless=True))
    assert record(url, lambda page: page.click("button"))["steps"]
    assert browser[-1]["headless"] is False
