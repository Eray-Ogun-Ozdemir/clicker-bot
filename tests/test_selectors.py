"""Selectors that survive layout changes, and fallbacks when a selector stops working."""
import pytest

HIT = "<script>function hit(n) { fetch('/hit?' + n); }</script>"

PAGE = HIT + """
<button data-testid=kaydet id=k1 onclick="hit('kaydet')">Kaydet</button>
<button id=ember123 onclick="hit('sil')">Sil</button>
<input id=":r1:" name=email>
<label for=":r2:">Şehir</label><input id=":r2:">
<input placeholder="Ara">
<button aria-label="Kapat" onclick="hit('kapat')">×</button>
<section id=sepet><button onclick="hit('sepet')">Ekle</button></section>
<div><button onclick="hit('liste')">Ekle</button></div>
"""


def recorded(site, record, page_html, clicks):
    url = site.serve("/sayfa", page_html)

    def use(page):
        for selector in clicks:
            page.click(selector)
        page.wait_for_timeout(200)

    return record(url, use)["steps"]


def test_the_most_stable_selector_comes_first(site, record):
    steps = recorded(site, record, PAGE, ["text=Kaydet", "text=Sil", "[name=email]", "[id=':r2:']",
                                          "[placeholder=Ara]", "[aria-label=Kapat]", "#sepet button",
                                          "div > button"])
    assert [step["selector"] for step in steps] == [
        "button[data-testid=kaydet]",                         # a test id beats a hand-written id
        'role=button[name="Sil"i]',                          # ember123 looks generated
        "input[name=email]",                                 # :r1: looks generated
        'role=textbox[name="Şehir"i]',                       # found through its label
        'role=textbox[name="Ara"i]',                         # found through its placeholder
        'role=button[name="Kapat"i]',                        # found through aria-label
        "section[id=sepet] > button:nth-of-type(1)",         # "Ekle" twice: a path from a stable id
        "html > body:nth-of-type(1) > div:nth-of-type(1) > button:nth-of-type(1)",  # last resort
    ]


def test_steps_keep_fallbacks_ending_with_the_page_path(site, record):
    kaydet, sil = recorded(site, record, PAGE, ["text=Kaydet", "text=Sil"])
    assert kaydet["fallbacks"] == ["button[id=k1]", "html > body:nth-of-type(1) > button:nth-of-type(1)"]
    assert sil["fallbacks"] == ["html > body:nth-of-type(1) > button:nth-of-type(2)"]


def test_replay_survives_a_layout_change(site, record, play, tmp_path):
    recorded(site, record, PAGE, ["text=Sil", "[aria-label=Kapat]", "#sepet button"])
    assert site.take_hits() == ["sil", "kapat", "sepet"]
    # The same controls, wrapped and reordered; the page paths no longer point at them.
    site.serve("/sayfa", HIT + """<header><nav><button aria-label="Kapat" onclick="hit('kapat')">×</button></nav></header>
<main><div class=araclar><span><button onclick="hit('baska')">Başka</button></span>
<button id=ember456 onclick="hit('sil')">Sil</button></div>
<section id=sepet><button onclick="hit('sepet')">Ekle</button></section></main>""")
    result, messages = play(tmp_path / "flow.json")
    assert result is True and site.take_hits() == ["sil", "kapat", "sepet"]
    assert not any("yedek" in message for message in messages)


def test_a_fallback_is_used_when_the_selector_breaks(site, flow, play):
    url = site.serve("/sayfa", HIT + "<button id=yeni onclick=\"hit('yeni')\">Yeni ad</button>")
    file = flow(url, [{"action": "click", "url": url, "selector": 'role=button[name="Eski ad"i]',
                       "fallbacks": ["button[id=yok]", "button[id=yeni]"]}])
    result, messages = play(file)
    assert result is True and site.take_hits() == ["yeni"]
    assert "1. adımın hedefi bulunamadı; yedek seçici kullanıldı: button[id=yeni]" in messages


def test_a_fallback_does_not_win_while_the_target_is_loading(site, flow, play):
    # The real target appears after half a second; the fallback finds another button at once.
    url = site.serve("/sayfa", HIT + """<button id=baska onclick="hit('baska')">Başka</button>
<script>setTimeout(() => document.body.insertAdjacentHTML('beforeend',
  '<button id=dogru onclick="hit(\\'dogru\\')">Doğru</button>'), 500)</script>""")
    file = flow(url, [{"action": "click", "url": url, "selector": "button[id=dogru]",
                       "fallbacks": ["button[id=baska]"]}])
    assert play(file)[0] is True and site.take_hits() == ["dogru"]


def test_no_selector_finding_the_target_fails_with_the_selector(site, flow, play):
    url = site.serve("/sayfa", "<button>Bir</button>")
    file = flow(url, [{"action": "click", "url": url, "selector": "button[id=yok]",
                       "fallbacks": ["button[id=hic]"]}], timeout=1)
    with pytest.raises(ValueError, match=r"^Hedef 1 sn içinde hazır olmadı: button\[id=yok\]$"):
        play(file)


def test_icon_font_text_is_not_used_as_a_name(site, record):
    # The browser's name includes the generated ★, so a role selector built from "Giriş" would miss.
    page = """<style>.ikon::before { content: "★"; }</style>
<form id=giris><button type=button><i class=ikon></i> Giriş</button></form>"""
    (step,) = recorded(site, record, page, ["button"])
    assert step["selector"] == "form[id=giris] > button:nth-of-type(1)"


COUNT_SCANS = """() => {
  window.__scans = 0;
  const real = Document.prototype.querySelectorAll;
  Document.prototype.querySelectorAll = function (...args) { window.__scans++; return real.apply(this, args); };
}"""


def test_typing_builds_the_selector_once(site, record):
    url = site.serve("/sayfa", "<label>Ad <input class=ad></label><label>Soyad <input></label>")
    scans = {}

    def use(page):
        page.evaluate(COUNT_SCANS)
        for text in ("A", "Ada Lovelace"):
            page.click("text=Soyad")  # leave the field, so the next round builds its selector afresh
            page.evaluate("document.querySelector('.ad').value = ''")
            page.click(".ad")
            page.evaluate("window.__scans = 0")
            page.keyboard.type(text)
            scans[text] = page.evaluate("window.__scans")
        page.wait_for_timeout(200)

    steps = record(url, use)["steps"]
    assert scans["Ada Lovelace"] == scans["A"] > 0  # twelve keystrokes cost what one does
    typed = [step for step in steps if step["action"] == "input"]
    assert typed[-1]["selector"] == 'role=textbox[name="Ad"i]' and typed[-1]["value"] == "Ada Lovelace"


def test_a_changed_field_gets_a_new_selector(site, record):
    url = site.serve("/sayfa", "<label>Ad <input class=ad></label>")

    def use(page):
        page.click(".ad")
        page.keyboard.type("Ada")
        page.evaluate("document.querySelector('.ad').id = 'ad-alani'")
        page.keyboard.type(" Lovelace")
        page.wait_for_timeout(200)

    typed = [step for step in record(url, use)["steps"] if step["action"] == "input"]
    assert [(step["selector"], step["value"]) for step in typed] == [
        ('role=textbox[name="Ad"i]', "Ada"), ("input[id=ad-alani]", "Ada Lovelace")]
