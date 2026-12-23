"""Steps inside iframes: recorded with the path of iframes around them, and played through it."""
import json

import pytest

import flow_file
import playback

INNER = """<input id=ad><button id=gonder onclick="fetch('/hit?ic&' + encodeURIComponent(ad.value))">Gönder</button>"""


@pytest.fixture
def framed(site):
    """A page with a same-origin iframe, and a cross-origin one (localhost instead of 127.0.0.1)
    that holds an iframe of its own. Returns the page's address."""
    site.serve("/inner", INNER)
    other = site.url.replace("127.0.0.1", "localhost")
    site.serve("/outer", f'<p>Dış</p><iframe title="İç çerçeve" src="{other}inner"></iframe>')
    return site.serve("/framed", f"""<button id=ust onclick="fetch('/hit?ust')">Üst</button>
<iframe name=giris src="/inner"></iframe>
<iframe id=dis src="{other}outer"></iframe>""")


def use_frames(page):
    page.click("#ust")
    login = page.frame_locator("iframe[name=giris]")
    login.locator("#ad").fill("Ada")
    login.locator("#gonder").click()
    nested = page.frame_locator("#dis").frame_locator("iframe")
    nested.locator("#ad").fill("Ece")
    nested.locator("#gonder").click()
    page.wait_for_timeout(300)
    # The control bar stays in the top-level page.
    assert page.locator("clicker-bot-overlay").count() == 1
    assert login.locator("clicker-bot-overlay").count() == nested.locator("clicker-bot-overlay").count() == 0


def test_steps_inside_iframes_are_recorded_and_played(site, framed, record, play, tmp_path):
    data = record(framed, use_frames)
    steps = data["steps"]
    assert [(s["action"], s.get("frame", [])) for s in steps] == [
        ("click", []),
        ("input", ["iframe[name=giris]"]), ("click", ["iframe[name=giris]"]),
        ("input", ["iframe[id=dis]", "iframe[title=İç\\ çerçeve]"]),
        ("click", ["iframe[id=dis]", "iframe[title=İç\\ çerçeve]"])]
    assert all(s["url"] == framed for s in steps)  # the tab's address, not the iframe's
    assert not any("x" in s for s in steps[1:])  # page coordinates mean nothing inside a frame
    recorded = site.take_hits()
    assert recorded == ["ust", "ic&Ada", "ic&Ece"]
    result, _ = play(tmp_path / "flow.json")
    assert result is True and site.take_hits() == recorded


def test_a_step_in_a_missing_frame_fails_clearly(site, framed, flow, play):
    file = flow(framed, [{"action": "click", "url": framed, "selector": "#gonder", "frame": ["iframe[name=yok]"]}],
                timeout=1)
    with pytest.raises(ValueError, match="Hedef 1 sn içinde hazır olmadı: #gonder"):
        play(file)


def test_text_checks_look_inside_the_frame(site, framed, flow, play):
    inside = {"action": "assert", "kind": "text", "url": framed, "selector": "#gonder", "expected": "Gönder",
              "frame": ["iframe[name=giris]"]}
    assert play(flow(framed, [inside]))[0] is True
    with pytest.raises(playback.StepFailure):
        play(flow(framed, [{**inside, "frame": []}], name="ust.json", timeout=1))


@pytest.mark.parametrize("frame", ["iframe", [""], [1], ["a"] * 11])
def test_a_wrong_frame_path_is_refused(tmp_path, frame):
    file = tmp_path / "f.json"
    file.write_text(json.dumps({"url": "https://a.test/", "steps": [
        {"action": "click", "url": "https://a.test/", "selector": "#a", "frame": frame}]}))
    with pytest.raises(ValueError, match="çerçeve yolu geçersiz"):
        flow_file.load_recording(file)


def test_typing_in_a_rich_text_editor_is_recorded_and_played(site, record, play, tmp_path):
    """Editors such as TinyMCE are a contenteditable body in an iframe, not an input."""
    site.serve("/editor", """<body id=editor contenteditable=true><p>Eski <b>metin</b></p>
<script>document.body.addEventListener('blur', () => fetch('/hit?' + encodeURIComponent(document.body.innerText)))</script>""")
    url = site.serve("/page", '<iframe name=ed src="/editor"></iframe><button id=ust>Üst</button>')

    def use(page):
        body = page.frame_locator("iframe").locator("body")
        body.click()
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.press("Delete")
        page.keyboard.type("Merhaba iframe")
        page.keyboard.press("Enter")
        page.keyboard.type("ikinci")
        page.click("#ust")
        body.click()  # formatting alone changes no text, so it adds no typing step
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.press("ControlOrMeta+b")
        page.click("#ust")
        page.wait_for_timeout(300)

    steps = record(url, use)["steps"]
    typed = [s for s in steps if s["action"] == "input"]
    assert [(s["selector"], s["frame"]) for s in typed] == [("body[id=editor]", ["iframe[name=ed]"])]
    assert typed[0]["value"] == "Merhaba iframe\nikinci"
    recorded = site.take_hits()
    assert "Merhaba" in recorded[0] and "ikinci" in recorded[0]
    result, _ = play(tmp_path / "flow.json")
    assert result is True and site.take_hits() == recorded
