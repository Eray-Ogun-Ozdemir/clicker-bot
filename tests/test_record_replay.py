"""Record on the local test site, replay the file and compare what the pages were made to do."""
import threading
import time

import flow_file
import playback
import recorder
from conftest import bar_button


def actions_of(data):
    return [step["action"] for step in data["steps"]]


def test_click_input_dropdown_and_enter_round_trip(site, record, play, tmp_path):
    def use(page):
        page.fill("#ad", "Ada")
        # select_option() sends untrusted events, which the recorder ignores like any script;
        # type-ahead on the focused list is a real selection.
        page.focus("#renk")
        page.keyboard.type("Mavi")
        page.click("#gonder")
        page.fill("#ara", "elma")
        page.press("#ara", "Enter")
        page.wait_for_timeout(300)

    data = record(site.url, use)
    assert actions_of(data) == ["input", "select", "click", "input", "keydown"]
    recorded = site.take_hits()
    assert recorded == ["gonder&Ada&m", "ara&elma"]
    result, messages = play(tmp_path / "flow.json")
    assert result is True
    assert site.take_hits() == recorded
    assert messages[-1] == "Oynatma tamamlandı. Tarayıcı kapatıldı."


def test_checkbox_radio_drag_and_hold_round_trip(site, record, play, tmp_path):
    def use(page):
        page.click("#kosul")
        page.click("text=Hızlı")
        page.drag_and_drop("#kaynak", "#hedef")
        box = page.locator("#basili").bounding_box()
        page.mouse.move(box["x"] + 10, box["y"] + 10)
        page.mouse.down()
        page.wait_for_timeout(900)
        page.mouse.up()
        page.wait_for_timeout(300)

    data = record(site.url, use)
    assert actions_of(data) == ["click", "click", "drag", "hold"]
    recorded = site.take_hits()
    assert recorded == ["kosul&true", "kargo&hizli", "drop", "hold"]
    assert play(tmp_path / "flow.json")[0] is True
    assert site.take_hits() == recorded


def test_clicks_on_the_control_bar_are_not_recorded(site, record):
    def use(page):
        page.locator("clicker-bot-overlay .label").click()  # moves the bar to the other corner
        page.click("#gonder")

    data = record(site.url, use)
    assert actions_of(data) == ["click"]
    assert data["steps"][0]["selector"] == "button[id=gonder]"


def test_bitir_saves_the_recording(site, record, tmp_path):
    data = record(site.url, lambda page: page.click("#gonder"))
    assert (tmp_path / "flow.json").exists() and actions_of(data) == ["click"]


def test_iptal_creates_no_file(site, record, tmp_path):
    assert record(site.url, lambda page: page.click("#gonder"), finish="İptal") is None
    assert not (tmp_path / "flow.json").exists()


def test_closing_the_first_tab_saves_the_recording(site, record):
    def use(page):
        page.click("#gonder")
        page.close()

    assert actions_of(record(site.url, use)) == ["click"]


def test_an_existing_file_is_never_overwritten_by_a_recording(site, browser, tmp_path):
    file = tmp_path / "flow.json"
    file.write_text("{}")
    try:
        recorder.run(file, site.url, status=lambda m: None)
    except ValueError as exc:
        assert "kullanılıyor" in str(exc)
    assert file.read_text(encoding="utf-8") == "{}"


def test_stopping_mid_playback_closes_the_browser_quickly(site, flow, play):
    file = flow(site.url, [{"action": "sleep", "url": site.url, "selector": "", "seconds": 60}])
    control = recorder.Control()
    threading.Timer(1, control.stop).start()  # what Oynatmayı durdur in the app does
    started = time.monotonic()
    result, messages = play(file, control=control)
    assert result is False
    assert time.monotonic() - started < 10
    assert messages[-1] == "Oynatma durduruldu. Tarayıcı kapatıldı."


def test_durdur_in_the_bar_stops_playback(site, flow, play, monkeypatch):
    real_play = recorder.play

    def press_durdur(page, step, timeout, stopped):
        bar_button(page, "Durdur").click()
        return real_play(page, step, timeout, stopped)

    monkeypatch.setattr(recorder, "play", press_durdur)
    file = flow(site.url, [{"action": "sleep", "url": site.url, "selector": "", "seconds": 30},
                           {"action": "click", "url": site.url, "selector": "#gonder"}])
    assert play(file)[0] is False
    assert site.take_hits() == []


def test_playback_clicks_an_element_under_the_control_bar(site, flow, play, browser):
    # The button really is under the bar while it is shown.
    from playwright.sync_api import sync_playwright
    with sync_playwright() as driver:
        page = driver.chromium.launch().new_page(viewport={"width": 1000, "height": 700})
        page.add_init_script(script="window.__clickerBotMode = 'play';\n" + recorder.OVERLAY.read_text("utf-8"))
        page.goto(site.url)
        covered = page.evaluate("""() => { const b = corner.getBoundingClientRect();
            return document.elementFromPoint(b.right - 30, b.top + b.height / 2).localName; }""")
        assert covered == "clicker-bot-overlay"
    file = flow(site.url, [{"action": "click", "url": site.url, "selector": "#corner"}])
    assert play(file)[0] is True
    assert site.take_hits() == ["corner"]


def test_a_missing_target_fails_with_the_selector(site, flow, play):
    file = flow(site.url, [{"action": "click", "url": site.url, "selector": "#yok"}], timeout=1)
    try:
        play(file)
    except ValueError as exc:
        assert str(exc) == "Hedef 1 sn içinde hazır olmadı: #yok"
    else:
        raise AssertionError("playback should fail")


def test_failed_text_check_shows_expected_and_actual(site, flow, play):
    file = flow(site.url, [{"action": "assert", "kind": "text", "url": site.url, "selector": "#gonder",
                            "expected": "Başka"}], timeout=1)
    try:
        play(file)
    except playback.StepFailure as exc:
        assert exc.expected == '#gonder içinde "Başka"' and exc.actual == '"Gönder"'
    else:
        raise AssertionError("the check should fail")


def test_variables_fill_each_scenario(site, flow, play):
    file = flow(site.url, [{"action": "input", "url": site.url, "selector": "#ad", "value": "{{ad}}"},
                           {"action": "click", "url": site.url, "selector": "#gonder"}],
                testData=[{"ad": "Ada"}, {"ad": "Can"}])
    cases = flow_file.playback_cases(flow_file.load_recording(file))
    assert [number for number, _ in cases] == [1, 2]
    for _, data in cases:
        assert play(file, data=data)[0] is True
    assert site.take_hits() == ["gonder&Ada&k", "gonder&Can&k"]
