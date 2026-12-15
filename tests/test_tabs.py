"""New tabs, popups and closing them, through record and replay."""
import pytest

import playback
import recorder
from playwright.sync_api import Error as PlaywrightError
from conftest import bar_button


def tabs_of(data):
    return [(step["action"], step.get("tab", 1)) for step in data["steps"]]


def open_tab(page, selector):
    with page.context.expect_page() as info:
        page.click(selector)
    tab = info.value
    tab.wait_for_load_state()
    return tab


def test_new_tab_and_self_closing_popup_round_trip(site, record, play, tmp_path):
    def use(page):
        second = open_tab(page, "#yeni")
        second.fill("#name", "Ada")
        second.click("#go")
        second.wait_for_timeout(300)
        page.bring_to_front()
        popup = open_tab(page, "#popup")
        popup.click("#ok")
        popup.wait_for_event("close")
        page.click("#sonra")
        page.wait_for_timeout(300)

    data = record(site.url, use)
    assert tabs_of(data) == [("click", 1), ("input", 2), ("click", 2), ("click", 1), ("click", 3),
                             ("close", 3), ("click", 1)]
    recorded = site.take_hits()
    assert recorded == ["second&Ada", "popup", "sonra"]
    assert play(tmp_path / "flow.json")[0] is True
    assert site.take_hits() == recorded


def test_closing_a_tab_is_recorded_and_replayed(site, record, play, flow):
    def use(page):
        second = open_tab(page, "#yeni")
        second.close()
        open_tab(page, "#yeni")  # still open when Bitir is pressed: not a close step

    assert tabs_of(record(site.url, use)) == [("click", 1), ("close", 2), ("click", 1)]
    # The close really happens: a later step in that tab finds it closed.
    file = flow(site.url, [{"action": "click", "url": site.url, "selector": "#yeni"},
                           {"action": "close", "url": site.url + "second", "selector": "", "tab": 2},
                           {"action": "click", "url": site.url + "second", "selector": "#go", "tab": 2}],
                timeout=2)
    with pytest.raises(ValueError, match="^2. sekme bu adımdan önce kapandı.$"):
        play(file)


def test_bar_works_in_every_tab(site, record):
    def use(page):
        popup = open_tab(page, "#popup")
        popup.click("#stay")
        bar_button(popup, "Bitir").click()

    assert tabs_of(record(site.url, use, finish=None)) == [("click", 1), ("click", 2)]


def test_a_tab_that_never_opens_fails_after_the_time_limit(site, flow, play):
    file = flow(site.url, [{"action": "click", "url": site.url, "selector": "#gonder"},
                           {"action": "click", "url": site.url + "second", "selector": "#go", "tab": 2}],
                timeout=1)
    with pytest.raises(ValueError, match="^1 sn içinde 2. sekme açılmadı.$"):
        play(file)


def test_closing_a_popup_that_already_closed_passes(site, flow, play):
    file = flow(site.url, [{"action": "click", "url": site.url, "selector": "#popup"},
                           {"action": "click", "url": site.url + "popup", "selector": "#ok", "tab": 2},
                           {"action": "sleep", "url": site.url, "selector": "", "seconds": 0.5},
                           {"action": "close", "url": site.url + "popup", "selector": "", "tab": 2},
                           {"action": "click", "url": site.url, "selector": "#sonra"}])
    assert play(file)[0] is True
    assert site.take_hits() == ["popup", "sonra"]


def test_a_fixed_wait_outlives_a_popup_that_closes_during_it(site, flow, play):
    # The popup closes 0.3 s into the wait; the wait counts on the first tab, which stays open.
    file = flow(site.url, [{"action": "click", "url": site.url, "selector": "#popup"},
                           {"action": "click", "url": site.url + "popup", "selector": "#later", "tab": 2},
                           {"action": "sleep", "url": site.url, "selector": "", "seconds": 1},
                           {"action": "click", "url": site.url, "selector": "#sonra"}])
    assert play(file)[0] is True
    assert site.take_hits() == ["sonra"]


def test_durdur_in_a_later_tab_stops_playback(site, flow, play, monkeypatch):
    real_play = recorder.play

    def press_durdur(page, step, timeout, stopped):
        if step.get("tab") == 2:
            bar_button(page, "Durdur").click()
        return real_play(page, step, timeout, stopped)

    monkeypatch.setattr(recorder, "play", press_durdur)
    file = flow(site.url, [{"action": "click", "url": site.url, "selector": "#yeni"},
                           {"action": "wait", "url": site.url + "second", "selector": "#go", "timeout": 5, "tab": 2},
                           {"action": "click", "url": site.url + "second", "selector": "#go", "tab": 2}])
    result, messages = play(file)
    assert result is False and messages[-1] == "Oynatma durduruldu. Tarayıcı kapatıldı."
    assert site.take_hits() == []


class ClosingPage:
    """A page that is still open when checked, and closes while it is brought to the front."""

    def __init__(self):
        self.closed = False

    def is_closed(self):
        return self.closed

    def bring_to_front(self):
        self.closed = True
        raise PlaywrightError("Target page, context or browser has been closed")


def tabs_with(*pages):
    tabs = playback.Tabs.__new__(playback.Tabs)
    tabs.pages = list(pages)
    return tabs


def test_a_tab_closing_while_brought_to_front():
    popup = ClosingPage()
    assert tabs_with(object(), popup).get(2, 1, closed_ok=True) is popup  # a close step: nothing to do
    with pytest.raises(ValueError, match="^2. sekme bu adımdan önce kapandı.$"):
        tabs_with(object(), ClosingPage()).get(2, 1)
