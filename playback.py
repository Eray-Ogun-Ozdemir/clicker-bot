"""Playing one step in a browser tab: finding its tab and target, acting, and checking what it expects."""
import re
import time

from playwright.sync_api import Error as PlaywrightError, TimeoutError as PlaywrightTimeout

from credentials import credential_service, credential_store, fill_password, origin_of
from flow_file import CLICK_COORDINATES, DEFAULT_TIMEOUT, KEEP_SCREENSHOTS, format_seconds
from i18n import t


# How long playback looks only for a step's own selector before it also tries the fallbacks, so a
# fallback never wins just because the page is still loading the real target.
FALLBACK_GRACE = 2  # seconds, or 40% of the step timeout when that is shorter


class StepFailure(ValueError):
    """A step that ran but did not find what it expected on the page."""

    def __init__(self, message, expected, actual):
        super().__init__(message + "\n" + t("Beklenen: {value}", value=expected) + "\n" + t("Gerçekte: {value}", value=actual))
        self.expected, self.actual = expected, actual


def normalize(text):
    return " ".join(text.split())


def shorten(text, limit=160):
    return text if len(text) <= limit else text[:limit - 1] + "…"


def scope(page, step):
    """Where a step's selectors are looked up: the page, or the iframe its frame path leads to."""
    where = page
    for selector in step.get("frame") or ():
        where = where.frame_locator(selector)
    return where


def check(page, step):
    """Whether an assert step holds right now, and what the page shows instead when it does not."""
    if step["kind"] == "url":
        return page.url.startswith(step["expected"]), page.url
    expected = normalize(step["expected"])
    texts = [normalize(text) for text in scope(page, step).locator(step["selector"]).all_inner_texts()]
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
            try:
                page.bring_to_front()
            except PlaywrightError:
                if not page.is_closed():
                    raise
                # It closed after the check above, for example a popup closing itself.
                if closed_ok:
                    return page
                raise ValueError(t("{tab}. sekme bu adımdan önce kapandı.", tab=number))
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


def locate(page, step, timeout):
    """The step's target and the selector that found it: its own selector, or the first fallback that
    finds exactly one element once the selector does not. timeout is in milliseconds."""
    where = scope(page, step)
    choices = [step["selector"], *step.get("fallbacks", [])]
    if len(choices) == 1:
        return where.locator(choices[0]), choices[0]
    started = time.monotonic()
    grace = min(FALLBACK_GRACE, timeout / 1000 * 0.4)
    while True:
        waited = time.monotonic() - started
        for choice in choices if waited >= grace else choices[:1]:
            try:
                if where.locator(choice).count() == 1:
                    return where.locator(choice), choice
            except PlaywrightError:  # the page is navigating, or cannot read this selector
                pass
        if waited >= timeout / 1000:
            break
        page.wait_for_timeout(100)
    # Several matches for the selector itself: a click falls back to the recorded position.
    if where.locator(step["selector"]).count() > 1:
        return where.locator(step["selector"]), step["selector"]
    raise PlaywrightTimeout("no selector found the target")


def perform(page, step, timeout):
    """Run one step; returns the selector that found its target, when it has one."""
    if step["action"] == "wait":
        # Several matches are fine: the step only waits until one of them shows up.
        scope(page, step).locator(step["selector"]).first.wait_for(state="visible", timeout=timeout)
        return None
    page.wait_for_url(lambda url: url == step["url"], timeout=timeout)
    used = None
    if step["selector"]:
        target, used = locate(page, step, timeout)
    else:
        target = scope(page, step).locator(step["selector"])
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
        target.drag_to(scope(page, step).locator(step["to"]), timeout=timeout)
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
