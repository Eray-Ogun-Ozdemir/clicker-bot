import argparse
import copy
import os
import sys
import json
import random
import re
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from i18n import t
from playwright.sync_api import Error as PlaywrightError, TimeoutError as PlaywrightTimeout, sync_playwright


CLICK_COORDINATES = ("x", "y", "scrollX", "scrollY")
# Scripts injected into every page of the browser: the control bar, and the recorder.
OVERLAY = Path(__file__).parent / "web" / "overlay.js"
CAPTURE = Path(__file__).parent / "web" / "capture.js"
DEFAULT_TIMEOUT = 5  # seconds each step may wait for its page and target
MAX_TIMEOUT = 300
MAX_HOLD = 30  # seconds a hold step may keep the mouse button down
KEEP_SCREENSHOTS = 5  # failure screenshots kept per recording
MAX_FALLBACKS = 5  # fallback selectors a step may keep
# Seconds between steps, drawn at random within the range so a playback paces like a person.
SPEEDS = {"normal": (1, 2), "fast": (0.2, 0.5), "instant": (0, 0)}
SPEED_LABELS = {"normal": "Normal", "fast": "Hızlı", "instant": "Beklemesiz"}
ACTION_LABELS = {"click": "Tıklama", "input": "Yazı", "select": "Liste seçimi", "keydown": "Enter",
                 "password": "Parola", "wait": "Bekleme", "sleep": "Sabit bekleme", "assert": "Doğrulama", "scroll": "Kaydırma",
                 "hover": "Üzerine gelme", "hold": "Basılı tutma", "dblclick": "Çift tıklama",
                 "rightclick": "Sağ tıklama", "press": "Tuşa basma", "drag": "Sürükle-bırak",
                 "close": "Sekmeyi kapat"}
# Steps that may leave the selector empty to act on the page as a whole.
PAGE_ACTIONS = ("scroll", "press")


def step_label(step):
    """The Turkish name of a step, as the app, the log and the in-browser bar show it."""
    if step["action"] == "assert":
        return t("Adres doğrulaması") if step.get("kind") == "url" else t("Metin doğrulaması")
    return t(ACTION_LABELS[step["action"]]) if step["action"] in ACTION_LABELS else step["action"]


class Control:
    """Stop request shared by the Tk thread, the in-browser bar and the Playwright thread."""

    def __init__(self):
        self.event = threading.Event()
        self.cancelled = False

    def stop(self, cancel=False):
        self.cancelled = self.cancelled or cancel
        self.event.set()

    @property
    def stopped(self):
        return self.event.is_set()


def overlay(page, name, value):
    # The page may be navigating or closed; the bar is a convenience, never a failure.
    try:
        page.evaluate("([name, value]) => window.__clickerBotOverlay?.[name](value)", [name, value])
    except PlaywrightError:
        pass


def pause(page, seconds, control):
    # Wait through Playwright so clicks on the in-browser bar are still delivered.
    end = time.monotonic() + seconds
    while not control.stopped and (left := end - time.monotonic()) > 0:
        try:
            page.wait_for_timeout(min(200, left * 1000))
        except PlaywrightError:
            return


def credential_store():
    if sys.platform == "darwin":
        from mac_credentials import Keyring
        return Keyring()
    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring
        return WindowsStore(WinVaultKeyring())
    raise ValueError(t("Parola saklama macOS ve Windows üzerinde destekleniyor."))


class WindowsStore:
    """Credential Manager with the same delete_password contract as mac_credentials."""

    def __init__(self, backend):
        self.backend = backend
        self.get_password = backend.get_password
        self.set_password = backend.set_password

    def has_password(self, service, account):
        return self.backend.get_password(service, account) is not None

    def delete_password(self, service, account):
        from keyring.errors import PasswordDeleteError
        try:
            self.backend.delete_password(service, account)
        except PasswordDeleteError:
            return False
        return True


def credential_service(url):
    return "Clicker Bot " + origin_of(url)


def stored_credentials(data):
    """(service, account) pairs of the passwords a recording refers to."""
    return sorted({(credential_service(step["url"]), step["credential"])
                   for step in data["steps"] if step["action"] == "password" and step.get("credential")})


def missing_credentials(data):
    """The recording's password references that have no stored password on this device."""
    pairs = stored_credentials(data)
    if not pairs:
        return []
    store = credential_store()
    return [pair for pair in pairs if not store.has_password(*pair)]


def save_credentials(data, password):
    """Store (or replace) the password for every password step of the recording on this device."""
    pairs = stored_credentials(data)
    if not password or not pairs:
        raise ValueError(t("Kaydedilecek parola bulunamadı."))
    store = credential_store()
    for service, account in pairs:
        store.delete_password(service, account)
        store.set_password(service, account, password)
    return len(pairs)


def delete_credentials(data):
    """Remove the recording's passwords from this device. Returns how many were found."""
    pairs = stored_credentials(data)
    if not pairs:
        return 0
    store = credential_store()
    return sum(store.delete_password(service, account) for service, account in pairs)


def origin_of(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError(t("Parola kullanmak için HTTPS adresi gerekli."))
    return "https://" + parts.netloc.lower()


def fill_password(target, origin, password):
    # Check the document and field in the same call that writes the secret.
    ok = target.evaluate("""(el, [origin, value]) => {
        if (location.origin !== origin || !(el instanceof HTMLInputElement)
            || el.type !== 'password') return false;
        const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
        setter.call(el, value);
        el.dispatchEvent(new Event('input', {bubbles:true}));
        el.dispatchEvent(new Event('change', {bubbles:true}));
        return true;
    }""", [origin, password])
    if not ok:
        raise ValueError(t("Parola alanı veya site adresi değişti."))


class StepFailure(ValueError):
    """A step that ran but did not find what it expected on the page."""

    def __init__(self, message, expected, actual):
        super().__init__(message + "\n" + t("Beklenen: {value}", value=expected) + "\n" + t("Gerçekte: {value}", value=actual))
        self.expected, self.actual = expected, actual


def normalize(text):
    return " ".join(text.split())


def shorten(text, limit=160):
    return text if len(text) <= limit else text[:limit - 1] + "…"


def check(page, step):
    """Whether an assert step holds right now, and what the page shows instead when it does not."""
    if step["kind"] == "url":
        return page.url.startswith(step["expected"]), page.url
    expected = normalize(step["expected"])
    texts = [normalize(text) for text in page.locator(step["selector"]).all_inner_texts()]
    if any(expected in text for text in texts):
        return True, None
    return False, f'"{shorten(texts[0])}"' if texts else t("Hedefle eşleşen öğe yok")


def failure_screenshot(page, file):
    """Save what the page shows next to the recording; None when the page cannot be captured."""
    path = file.with_name(f"{file.stem}-hata-{time.strftime('%Y%m%d-%H%M%S')}.png")
    try:
        page.screenshot(path=str(path))
    except PlaywrightError:
        return None
    prune_screenshots(file)
    return path


def prune_screenshots(file, keep=KEEP_SCREENSHOTS):
    """Delete all but the newest failure screenshots of a recording."""
    pattern = re.compile(re.escape(file.stem) + r"-hata-\d{8}-\d{6}\.png")
    shots = sorted(p for p in file.parent.iterdir() if pattern.fullmatch(p.name))  # names sort by time
    for old in shots[:-keep]:
        old.unlink(missing_ok=True)


def valid_timeout(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value <= MAX_TIMEOUT


def step_timeout(data, step):
    """Seconds a step may wait: a wait step's own limit, otherwise the recording's."""
    return step.get("timeout") or data.get("timeout") or DEFAULT_TIMEOUT


def format_seconds(value):
    return f"{value:g}"


def fragile_selector(selector):
    """Whether a selector finds its element only by its position from the top of the page, so any
    change to the page's layout can break it."""
    return selector.startswith("html > ")


def step_tab(step):
    """The browser tab a step acts in, counted from 1 in the order the tabs opened; 1 when not set."""
    return step.get("tab", 1)


def valid_tab(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


class Tabs:
    """The pages of one browser context in the order they opened; closed ones keep their number."""

    def __init__(self, context):
        self.pages = []
        context.on("page", lambda page: self.pages.append(page))

    @property
    def first(self):
        return self.pages[0]

    def number(self, page):
        return self.pages.index(page) + 1

    def get(self, number, timeout, stopped=lambda: False, closed_ok=False):
        """The page of tab number, waiting up to timeout seconds for a tab a click is still opening.

        With closed_ok a tab that has already closed is returned as it is, instead of failing."""
        deadline = time.monotonic() + timeout
        while len(self.pages) < number:
            if stopped() or time.monotonic() >= deadline:
                raise ValueError(t("{seconds} sn içinde {tab}. sekme açılmadı.", tab=number,
                                   seconds=format_seconds(timeout)))
            self.first.wait_for_timeout(100)
        page = self.pages[number - 1]
        if page.is_closed() and closed_ok:
            return page
        if page.is_closed():
            raise ValueError(t("{tab}. sekme bu adımdan önce kapandı.", tab=number))
        if number > 1 or len(self.pages) > 1:
            page.bring_to_front()
        return page


def play(page, step, timeout=DEFAULT_TIMEOUT, stopped=lambda: False):
    if step["action"] == "close":
        # A popup often closes itself after a click; then there is nothing left to close.
        if not page.is_closed():
            page.close()
        return
    if step["action"] == "sleep":
        # Wait in short slices so Durdur ends it at once.
        end = time.monotonic() + step["seconds"]
        while not stopped() and (left := end - time.monotonic()) > 0:
            page.wait_for_timeout(min(200, left * 1000))
        return
    if step["action"] == "assert":
        verify(page, step, timeout, stopped)
        return
    try:
        return perform(page, step, timeout * 1000)
    except PlaywrightTimeout:
        seconds = format_seconds(timeout)
        if step["action"] != "wait" and page.url != step["url"]:
            raise ValueError(t("Sayfa {seconds} sn içinde beklenen adrese geçmedi: {url}",
                               seconds=seconds, url=step["url"])) from None
        if step["action"] == "drag":
            raise ValueError(t("Sürüklenecek hedef veya bırakılacak yer {seconds} sn içinde hazır olmadı: "
                               "{source} → {target}", seconds=seconds, source=step["selector"],
                               target=step["to"])) from None
        raise ValueError(t("Hedef {seconds} sn içinde hazır olmadı: {selector}",
                           seconds=seconds, selector=step["selector"])) from None
    except PlaywrightError as exc:
        if step["action"] == "press" and "Unknown key" in str(exc):
            raise ValueError(t("Bilinmeyen tuş: {key}", key=step["key"])) from None
        raise


def verify(page, step, timeout, stopped):
    # Pages keep loading after the previous step, so give the check until the timeout to hold.
    deadline = time.monotonic() + timeout
    while True:
        try:
            passed, actual = check(page, step)
        except PlaywrightError:  # the page is navigating; look again
            passed, actual = False, t("Sayfa yükleniyordu")
        if passed:
            return
        if stopped() or time.monotonic() >= deadline:
            break
        try:
            page.wait_for_timeout(200)
        except PlaywrightError:
            break
    seconds = format_seconds(timeout)
    if step["kind"] == "url":
        raise StepFailure(t("Sayfa adresi {seconds} sn içinde beklenen adrese ulaşmadı.", seconds=seconds),
                          t("{value} ile başlayan adres", value=step["expected"]), actual)
    raise StepFailure(t("Beklenen metin {seconds} sn içinde görünmedi.", seconds=seconds),
                      t("{selector} içinde \"{value}\"", selector=step["selector"], value=step["expected"]), actual)


# How long playback looks only for a step's own selector before it also tries the fallbacks, so a
# fallback never wins just because the page is still loading the real target.
FALLBACK_GRACE = 2  # seconds, or 40% of the step timeout when that is shorter


def locate(page, step, timeout):
    """The step's target and the selector that found it: its own selector, or the first fallback that
    finds exactly one element once the selector does not. timeout is in milliseconds."""
    choices = [step["selector"], *step.get("fallbacks", [])]
    if len(choices) == 1:
        return page.locator(choices[0]), choices[0]
    started = time.monotonic()
    grace = min(FALLBACK_GRACE, timeout / 1000 * 0.4)
    while True:
        waited = time.monotonic() - started
        for choice in choices if waited >= grace else choices[:1]:
            try:
                if page.locator(choice).count() == 1:
                    return page.locator(choice), choice
            except PlaywrightError:  # the page is navigating, or cannot read this selector
                pass
        if waited >= timeout / 1000:
            break
        page.wait_for_timeout(100)
    # Several matches for the selector itself: a click falls back to the recorded position.
    if page.locator(step["selector"]).count() > 1:
        return page.locator(step["selector"]), step["selector"]
    raise PlaywrightTimeout("no selector found the target")


def perform(page, step, timeout):
    """Run one step; returns the selector that found its target, when it has one."""
    if step["action"] == "wait":
        # Several matches are fine: the step only waits until one of them shows up.
        page.locator(step["selector"]).first.wait_for(state="visible", timeout=timeout)
        return None
    page.wait_for_url(lambda url: url == step["url"], timeout=timeout)
    used = None
    if step["selector"]:
        target, used = locate(page, step, timeout)
    else:
        target = page.locator(step["selector"])
    if step["action"] == "password":
        origin = origin_of(step["url"])
        password = credential_store().get_password(credential_service(step["url"]), step["credential"])
        if password is None:
            raise ValueError(t("Bu kayıt için cihazda saklanan parola bulunamadı. "
                               "Kaydı incele penceresindeki Parolayı gir ile ekleyebilirsin."))
        fill_password(target, origin, password)
    elif step["action"] == "input":
        target.fill(step["value"], timeout=timeout)
    elif step["action"] == "select":
        target.select_option(value=step["values"], timeout=timeout)
    elif step["action"] == "keydown":
        target.press("Enter", timeout=timeout)
    elif step["action"] == "scroll":
        if step["selector"]:
            target.scroll_into_view_if_needed(timeout=timeout)
        else:
            page.mouse.wheel(0, step["amount"])
    elif step["action"] == "hover":
        target.hover(timeout=timeout)
    elif step["action"] == "dblclick":
        target.dblclick(timeout=timeout)
    elif step["action"] == "rightclick":
        target.click(button="right", timeout=timeout)
    elif step["action"] == "press":
        if step["selector"]:
            target.press(step["key"], timeout=timeout)
        else:
            page.keyboard.press(step["key"])
    elif step["action"] == "drag":
        target.drag_to(page.locator(step["to"]), timeout=timeout)
    elif step["action"] == "hold":
        target.scroll_into_view_if_needed(timeout=timeout)
        box = target.bounding_box(timeout=timeout)
        if box is None:
            raise ValueError(t("Basılı tutulacak hedef görünmüyor: {selector}", selector=step["selector"]))
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        try:
            page.wait_for_timeout(step["duration"] * 1000)
        finally:
            page.mouse.up()
    elif step["action"] == "click":
        if target.count() == 1 or not all(key in step for key in CLICK_COORDINATES):
            target.click(position=step.get("position"), timeout=timeout)
        else:
            page.evaluate("p => window.scrollTo(p)", {
                "left": step["scrollX"], "top": step["scrollY"], "behavior": "instant"
            })
            page.mouse.click(step["x"], step["y"])
    else:
        raise ValueError(t("Bilinmeyen işlem"))
    return used


def main():
    parser = argparse.ArgumentParser(description=t("Tarayıcı hareketlerini kaydet ve oynat"))
    parser.add_argument("--accept-terms", action="store_true",
                        help=t("TERMS.md'deki kullanım koşullarını okudum ve kabul ediyorum"))
    modes = parser.add_subparsers(dest="mode", required=True)
    record = modes.add_parser("record")
    record.add_argument("url")
    play_command = modes.add_parser("play")
    for command in (record, play_command):
        command.add_argument("file", type=Path)
    play_command.add_argument("--speed", choices=list(SPEEDS), default="normal",
                              help=t("Adımlar arasındaki bekleme: normal (1–2 sn), fast (0,2–0,5 sn), instant (yok)"))
    play_command.add_argument("--headless", action="store_true",
                              help=t("Tarayıcı penceresi açmadan oynat"))
    args = parser.parse_args()
    import terms  # loads tkinter through theme, so only the command line pays for it here
    if not terms.accepted():
        if not args.accept_terms:
            parser.error(t("Önce kullanım koşullarını kabul et: {file} dosyasını oku, sonra komutu "
                           "--accept-terms ile çalıştır ya da uygulamayı açıp kabul et.", file=terms.TERMS_FILE))
        terms.accept()
        print(t("Kullanım koşulları kabul edildi (sürüm {version}): {file}", version=terms.terms_version(),
                file=terms.TERMS_FILE))
    try:
        if args.mode == "record":
            run(args.file, args.url, console=True)
            return
        cases = playback_cases(load_recording(args.file))
        for number, data in cases:
            caption = t("Senaryo {number}/{total}", number=number, total=len(cases)) if number else ""
            if caption:
                print(f"— {caption}")
            try:
                if not run(args.file, data=data, console=True, caption=caption, speed=args.speed,
                           headless=args.headless):
                    break
            except ValueError as exc:
                raise ValueError(f"{caption} · {exc}" if caption else str(exc)) from exc
    except ValueError as exc:
        parser.error(str(exc))


# Steps where the mouse acts on the page; the in-browser bar is hidden while they run.
POINTER_ACTIONS = ("click", "dblclick", "rightclick", "hover", "hold", "drag")
# Steps that always act on one element, so their selector may not be empty.
ELEMENT_ACTIONS = ("click", "input", "select", "keydown", "hover", "hold", "dblclick", "rightclick", "drag")


def valid_step_fields(step):
    """Check the fields each step type needs beyond action, selector and url."""
    action, selector = step["action"], step["selector"]
    if action in ELEMENT_ACTIONS and not selector:
        return False
    if action == "input":
        return isinstance(step.get("value"), str)
    if action == "select":
        values = step.get("values")
        return isinstance(values, list) and bool(values) and all(isinstance(v, str) for v in values)
    if action == "scroll":
        amount = step.get("amount")
        return bool(selector) or (isinstance(amount, int) and not isinstance(amount, bool) and amount != 0)
    if action == "press":
        return isinstance(step.get("key"), str) and bool(step["key"].strip())
    if action == "drag":
        return isinstance(step.get("to"), str) and bool(step["to"].strip())
    if action == "sleep":
        return valid_timeout(step.get("seconds"))
    if action == "close":  # closing the first tab would end the playback
        return valid_tab(step.get("tab")) and step["tab"] > 1
    if action == "hold":
        duration = step.get("duration")
        return isinstance(duration, (int, float)) and not isinstance(duration, bool) and 0 < duration <= MAX_HOLD
    return True


# {{name}} in a step value is filled from the selected test data row at playback.
VARIABLE = re.compile(r"\{\{\s*([^{}\s]+)\s*\}\}")
# Step fields that describe the step itself rather than what it types or looks for.
FIXED_FIELDS = ("action", "kind", "credential", "tag")


def _texts(data):
    """Every text a variable may appear in, with a function that writes a new value back."""
    yield data["url"], lambda value: data.__setitem__("url", value)
    for step in data["steps"]:
        for key, value in step.items():
            if key in FIXED_FIELDS:
                continue
            if isinstance(value, str):
                yield value, lambda v, step=step, key=key: step.__setitem__(key, v)
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    if isinstance(item, str):
                        yield item, lambda v, value=value, i=i: value.__setitem__(i, v)


def step_variables(data):
    """Names of the variables a recording uses, in the order they first appear."""
    names = {}
    for text, _ in _texts(data):
        for name in VARIABLE.findall(text):
            names.setdefault(name, None)
    return list(names)


def fill_variables(data, row):
    """A copy of the recording with every {{name}} replaced by the row's value."""
    filled = copy.deepcopy(data)
    def value_of(match):
        name = match.group(1)
        if name not in row:
            raise ValueError(t("Test verisinde {name} değişkeninin değeri yok.", name=name))
        return row[name]
    for text, write in list(_texts(filled)):
        if VARIABLE.search(text):
            write(VARIABLE.sub(value_of, text))
    return filled


def playback_cases(data):
    """The runs a playback makes: one per test scenario, or the recording itself when it has no variables."""
    names = step_variables(data)
    if not names:
        return [(None, data)]
    rows = data.get("testData") or []
    if not rows:
        raise ValueError(t("Bu akış değişken kullanıyor ({names}). "
                           "Kaydı incele penceresindeki Test verisi ile en az bir senaryo gir.", names=", ".join(names)))
    cases = []
    for number, row in enumerate(rows, 1):
        missing = [name for name in names if name not in row]
        if missing:
            raise ValueError(t("Test verisinin {number}. senaryosunda değer eksik: {names}.",
                               number=number, names=", ".join(missing)))
        cases.append((number, fill_variables(data, row)))
    return cases


def load_recording(file):
    data = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
        raise ValueError(t("Kayıtta adım listesi bulunamadı."))
    for index, step in enumerate(data["steps"], 1):
        if not isinstance(step, dict) or not all(isinstance(step.get(k), str)
                                                for k in ("action", "selector", "url")):
            raise ValueError(t("{index}. adım geçersiz.", index=index))
        fallbacks = step.get("fallbacks", [])
        if not (isinstance(fallbacks, list) and len(fallbacks) <= MAX_FALLBACKS
                and all(isinstance(f, str) and f.strip() for f in fallbacks)):
            raise ValueError(t("{index}. adımın yedek seçicileri geçersiz.", index=index))
        if "tab" in step and not valid_tab(step["tab"]):
            raise ValueError(t("{index}. adımın sekme numarası geçersiz.", index=index))
        if "timeout" in step and not (step["action"] == "wait" and valid_timeout(step["timeout"])):
            raise ValueError(t("{index}. adımın bekleme süresi geçersiz.", index=index))
        if not valid_step_fields(step):
            raise ValueError(t("{index}. adımın ({name}) bilgileri eksik veya geçersiz.", index=index, name=step_label(step)))
        if step["action"] == "assert" and not (
                step.get("kind") in ("text", "url") and isinstance(step.get("expected"), str)
                and step["expected"] and (step["kind"] == "url" or step["selector"])):
            raise ValueError(t("{index}. adımdaki doğrulama eksik.", index=index))
    if "timeout" in data and not valid_timeout(data["timeout"]):
        raise ValueError(t("Zaman aşımı 0 ile {limit} sn arasında olmalı.", limit=MAX_TIMEOUT))
    rows = data.get("testData", [])
    if not isinstance(rows, list) or not all(
            isinstance(row, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in row.items())
            for row in rows):
        raise ValueError(t("Kayıttaki test verisi geçersiz."))
    return data


def overwrite_recording(file, data):
    """Replace a recording in place; a half-written file never takes the old one's place."""
    content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    temporary = file.with_name(f".{file.name}.tmp")
    try:
        temporary.write_bytes(content)
        os.replace(temporary, file)
    finally:
        temporary.unlink(missing_ok=True)


def save_recording(file, data):
    content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    output = file.open("xb")
    try:
        with output:
            output.write(content)
    except OSError:
        file.unlink(missing_ok=True)
        raise


def overlay_text():
    """The in-browser bar's labels in the interface language (overlay.js keeps Turkish fallbacks)."""
    return {key: t(text) for key, text in (
        ("recording", "Kaydediliyor"), ("finish", "Bitir"), ("cancel", "İptal"), ("playing", "Oynatılıyor"),
        ("stop", "Durdur"), ("cancelling", "İptal ediliyor…"), ("stopping", "Durduruluyor…"),
        ("move", "Çubuğu diğer köşeye taşı"))}


def run(file, url_to_record=None, status=print, console=False, *, data=None, on_step=None, credentials=None,
        control=None, caption="", speed="normal", headless=False):
    """Record into file, or play data (or the file); a playback returns False when it was stopped.

    caption, such as "Senaryo 2/3", goes before the step count in the in-browser bar. speed, a key of
    SPEEDS, sets the pause between steps; headless plays without a browser window (never records)."""
    recording = url_to_record is not None
    if speed not in SPEEDS:
        raise ValueError(t("Bilinmeyen oynatma hızı: {speed}", speed=speed))
    headless = headless and not recording
    if recording:
        if file.exists():
            raise ValueError(t("Bu kayıt adı kullanılıyor. Yeni bir dosya adı seç."))
        data = {"url": url_to_record, "steps": [], "viewport": {"width": 1280, "height": 800}}
    elif data is None:
        data = load_recording(file)
    url = urlsplit(data["url"])
    if url.scheme not in ("http", "https") or not url.hostname:
        raise ValueError(t("http veya https bağlantısı gir."))
    control = control or Control()
    state = {"text": ""}
    with sync_playwright() as driver:
        channel = "chrome" if sys.platform == "darwin" else None
        browser = driver.chromium.launch(channel=channel, headless=headless)
        # One context, so tabs and popups that a page opens get the bar, the bindings and the recorder too.
        context = browser.new_context(viewport=data["viewport"])
        tabs = Tabs(context)
        context.expose_binding("clickerBotControl",
                               lambda source, command: control.stop(cancel=command == "cancel"))
        context.expose_function("clickerBotState", lambda: state["text"])
        context.add_init_script(script=f"window.__clickerBotMode = {json.dumps('record' if recording else 'play')};\n"
                                + f"window.__clickerBotText = {json.dumps(overlay_text(), ensure_ascii=False)};\n"
                                + OVERLAY.read_text(encoding="utf-8"))
        page = context.new_page()
        page.on("close", lambda _: control.stop())  # closing the first tab ends it; other tabs may close
        if recording:
            references = {}

            def closed(tab):
                # Browser.close() at the end closes every tab too; only closes before that are steps.
                if not control.stopped and tabs.number(tab) > 1:
                    data["steps"].append(dict(action="close", url=tab.url, selector="", tab=tabs.number(tab)))

            context.on("page", lambda tab: tab.on("close", lambda _: closed(tab)))
            def capture(source, step):
                tab = source["page"]
                if source["frame"] != tab.main_frame:
                    return
                if tabs.number(tab) > 1:
                    step["tab"] = tabs.number(tab)
                steps = data["steps"]
                if step["action"] == "accountFocus":
                    kind = step.get("kind")
                    if not credentials or not credentials.get(kind) or kind not in ("username", "password"):
                        return
                    if tab.url != step["url"] or urlsplit(tab.url).scheme != "https" or origin_of(tab.url) != origin_of(url_to_record):
                        return
                    target = tab.locator(step["selector"])
                    if not target.evaluate("el => el === document.activeElement"):
                        return
                    if kind == "password":
                        fill_password(target, origin_of(tab.url), credentials[kind])
                        reference = references.setdefault(kind, str(uuid.uuid4()))
                        steps.append(with_tab(dict(action=kind, url=step["url"], selector=step["selector"],
                                                   credential=reference), step))
                    else:
                        target.fill(credentials[kind], timeout=3000)
                        # fill() also fires an input event that capture.js may report first; merge with it.
                        add(with_tab(dict(action="input", url=step["url"], selector=step["selector"],
                                          value=credentials[kind]), step))
                    return
                add(step)

            def with_tab(new, source):
                """new, with the tab and fallback selectors of the step capture.js reported."""
                for key in ("tab", "fallbacks"):
                    if key in source:
                        new[key] = source[key]
                return new

            def add(step):
                steps = data["steps"]
                if step["action"] == "input" and steps and all(
                    steps[-1].get(k) == step.get(k) for k in ("action", "url", "selector", "tab")
                ):
                    steps[-1] = step
                else:
                    steps.append(step)

            context.expose_binding("recordAction", capture)
            context.add_init_script(path=CAPTURE)
        page.goto(data["url"], wait_until="domcontentloaded")
        if recording:
            status(t("Kayıt başladı. Bitirmek için tarayıcıdaki Bitir düğmesini kullan."))
            pause(page, float("inf"), control)
            control.stop()  # already set by Bitir or İptal; closing the browser below adds no close steps
            browser.close()
            if control.cancelled:
                status(t("Kayıt iptal edildi. Dosya oluşturulmadı."))
                return
            # Write the file first: a password is only stored once a recording refers to it.
            save_recording(file, data)
            if "password" in references:
                try:
                    credential_store().set_password(credential_service(url_to_record),
                                                    references["password"], credentials["password"])
                except Exception:
                    file.unlink(missing_ok=True)
                    raise
            status(t("{count} adım kaydedildi: {file}", count=len(data["steps"]), file=file))
        else:
            total = len(data["steps"])
            current = page  # the tab the last step acted in, where the bar shows progress
            for index, step in enumerate(data["steps"], 1):
                if index > 1 and SPEEDS[speed][1]:
                    pause(page, random.uniform(*SPEEDS[speed]), control)
                if control.stopped:
                    break
                if on_step:
                    on_step(index)
                state["text"] = (f"{caption} · " if caption else "") + t("{index}/{total}. adım · {name}", index=index,
                                                                          total=total, name=step_label(step))
                status(t("{index}. adım: {name}", index=index, name=step_label(step)))
                # Hide the bar only while the mouse acts on the page, so it never covers the element
                # being clicked; through waits and checks it stays up, with Durdur in reach.
                pointer = step["action"] in POINTER_ACTIONS
                try:
                    timeout = step_timeout(data, step)
                    if step["action"] != "sleep":  # a fixed wait looks at the clock, not at a tab
                        current = tabs.get(step_tab(step), timeout, lambda: control.stopped,
                                           closed_ok=step["action"] == "close")
                    if current.is_closed() and step["action"] != "close":
                        current = page
                    overlay(current, "progress", state["text"])
                    if pointer:
                        overlay(current, "visible", False)
                    # A fixed wait counts on the first tab, which stays open for the whole playback;
                    # the last tab may be a popup that closes itself during the wait.
                    used = play(page if step["action"] == "sleep" else current, step, timeout,
                                lambda: control.stopped)
                    if used and used != step["selector"]:
                        status(t("{index}. adımın hedefi bulunamadı; yedek seçici kullanıldı: {selector}",
                                 index=index, selector=used))
                except Exception as exc:
                    if control.stopped:  # the page was closed or stop was pressed mid-step
                        break
                    if data.get("failureScreenshot") and file is not None:
                        shown = page if current.is_closed() else current
                        overlay(shown, "visible", False)  # show the page, not the bar
                        exc.screenshot = failure_screenshot(shown, file)
                    raise
                if pointer and not current.is_closed():
                    overlay(current, "visible", True)
            if on_step:
                on_step(None)
            stopped = control.stopped  # read before close(), whose close event also sets it
            browser.close()
            status(t("Oynatma durduruldu. Tarayıcı kapatıldı.") if stopped
                   else t("Oynatma tamamlandı. Tarayıcı kapatıldı."))
            return not stopped


if __name__ == "__main__":
    main()
