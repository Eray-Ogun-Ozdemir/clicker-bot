"""Recording and playing a flow in a browser (run), and the command line (main).

The recording file format is in flow_file.py, stored passwords in credentials.py and how one step
is played in playback.py."""
import argparse
import json
import random
import sys
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError, sync_playwright

from credentials import credential_service, credential_store, fill_password, origin_of
from flow_file import (CLICK_COORDINATES, POINTER_ACTIONS, load_recording, playback_cases, save_recording,
                       step_label, step_tab, step_timeout)
from i18n import t, tn
from journal import PlainJournal, heading_time
from playback import Tabs, failure_screenshot, play
from repeat import describe, parse_pause, parse_rounds
from report import ReportJournal, TeeJournal, write_report
from suite import Hooks, load_plays, play_suite, summary_lines


# Scripts injected into every page of the browser: the control bar, and the recorder.
OVERLAY = Path(__file__).parent / "web" / "overlay.js"
CAPTURE = Path(__file__).parent / "web" / "capture.js"
# Seconds between steps, drawn at random within the range so a playback paces like a person.
SPEEDS = {"normal": (1, 2), "fast": (0.2, 0.5), "instant": (0, 0)}
SPEED_LABELS = {"normal": "Normal", "fast": "Hızlı", "instant": "Beklemesiz"}


class Control:
    """Stop request shared by the Tk thread, the in-browser bar and the Playwright thread."""

    def __init__(self):
        self.event = threading.Event()
        self.cancelled = False
        self.reason = None  # what stopped it first: "app", "bar", "closed" or "interrupt" (journal.STOP_REASONS)

    def stop(self, cancel=False, reason=None):
        self.cancelled = self.cancelled or cancel
        if not self.event.is_set():
            self.reason = reason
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
    collection_command = modes.add_parser("play-collection")
    collection_command.add_argument("name", help=t("Koleksiyonun adı"))
    collection_command.add_argument("--report-dir", type=Path, metavar=t("KLASÖR"),
                                    help=t("Raporun yazılacağı klasör (varsayılan: koleksiyonların yanındaki reports)"))
    for command in (play_command, collection_command):
        command.add_argument("--speed", choices=list(SPEEDS), default="normal",
                             help=t("Adımlar arasındaki bekleme: normal (1–2 sn), fast (0,2–0,5 sn), instant (yok)"))
        command.add_argument("--headless", action="store_true", help=t("Tarayıcı penceresi açmadan oynat"))
        command.add_argument("--repeat", default="1", metavar=t("SAYI|forever"),
                             help=t("Kaydı bu kadar tur oynat; forever ile Ctrl+C'ye kadar. Hata veren tur tekrarı durdurmaz."))
        command.add_argument("--repeat-pause", default="0", metavar=t("SN"), help=t("Turlar arası bekleme (sn)"))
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
        rounds, pause_seconds = parse_rounds(args.repeat), parse_pause(args.repeat_pause)
        playback = {"speed": args.speed, "headless": args.headless}
        details = playback_details(playback, rounds, pause_seconds)
        if args.mode == "play-collection":
            sys.exit(play_collection(args.name, rounds, pause_seconds, args.report_dir, **playback))
        cases = playback_cases(load_recording(args.file))
        journal = PlainJournal()
        journal.playback(args.file.name, details, heading_time())
        if rounds == 1:
            play_once(args.file, cases, journal, **playback)
            return
        tally = repeat_playback(args.file, cases, rounds, pause_seconds, journal, **playback)
        if tally.failures:
            sys.exit(1)
    except ValueError as exc:
        parser.error(str(exc))


def playback_details(playback, rounds, pause_seconds):
    """A playback heading's settings: speed, browser window and repeat."""
    details = [t("Hız: {speed}", speed=t(SPEED_LABELS[playback["speed"]])),
               t("tarayıcı penceresi açılmadan") if playback["headless"] else t("tarayıcı penceresinde")]
    if rounds != 1:
        details.append(t("Tekrar: {how}", how=describe(rounds, pause_seconds)))
    return details


def scenario_caption(number, cases):
    return t("Senaryo {number}/{total}", number=number, total=len(cases)) if number else ""


def play_once(file, cases, journal, **playback):
    """Play every scenario in turn and stop at the first failure, which the caller reports as an error."""
    last = {"step": None}

    def on_step(index):
        last["step"] = index or last["step"]

    for number, data in cases:
        caption = scenario_caption(number, cases)
        journal.item(caption or file.stem)
        last["step"], begun = None, time.monotonic()
        control = Control()
        try:
            if not run(file, data=data, console=True, caption=caption, on_step=on_step, journal=journal,
                       control=control, **playback):
                journal.result("stopped", step=last["step"], seconds=time.monotonic() - begun,
                               reason=control.reason or "bar")
                return
        except ValueError as exc:
            journal.result("failed", step=last["step"], seconds=time.monotonic() - begun)
            raise ValueError(f"{caption} · {exc}" if caption else str(exc)) from exc
        journal.result("passed", steps=last["step"] or 0, seconds=time.monotonic() - begun)


def command_line_run(**playback):
    """recorder.run as the suite plays it from the command line: with the terminal's own output."""
    return lambda *args, **kwargs: run(*args, console=True, **kwargs, **playback)


def repeat_playback(file, cases, rounds, pause_seconds, journal=None, **playback):
    """Play every scenario in rounds from the command line; a failure never stops the repeat, Ctrl+C
    does. Prints the summary and returns the Tally."""
    journal = journal or PlainJournal()
    outcome = play_suite(file.name, [(file, cases)], run=command_line_run(**playback), journal=journal,
                         hooks=Hooks(lambda first: Control()), rounds=rounds, pause=pause_seconds)
    lines, ok = summary_lines(outcome, collection=False)
    journal.summary(lines, ok, seconds=outcome.seconds)
    return outcome.tally


def play_collection(name, rounds, pause_seconds, report_dir=None, **playback):
    """Play a collection from the command line, as the app's ▶ Koleksiyonu oynat does, and write its
    report. Returns the exit code: 0 when everything passed, 1 otherwise."""
    ok, _, _ = run_collection(name, rounds, pause_seconds, report_dir=report_dir, **playback)
    return 0 if ok else 1


def run_collection(name, rounds=1, pause_seconds=0, details=(), report_dir=None, **playback):
    """Play a collection, printing its log, and write its report. details are added to the heading's
    settings. Returns (ok, summary lines, report path or None); ok is as summary_lines gives it."""
    from library import Library, same_name  # loads tkinter through theme; only this command needs it
    library = Library()
    match = next((known for known in library.names() if same_name(known, name)), None)
    if match is None:
        raise ValueError(t("{name} adında bir koleksiyon yok.", name=name))
    paths = library.recordings(match)
    if not paths:
        raise ValueError(t("{name} koleksiyonunda kayıt yok.", name=match))
    plays = load_plays(paths)
    journal, record = PlainJournal(), ReportJournal()
    heading = (tn("{name} koleksiyonu · {count} kayıt", len(plays), name=match, count=len(plays)),
               playback_details(playback, rounds, pause_seconds) + list(details), heading_time())
    journal.playback(*heading)
    record.playback(*heading)
    outcome = play_suite(match, plays, run=command_line_run(**playback), journal=TeeJournal(journal, record),
                         hooks=Hooks(lambda first: Control()), rounds=rounds, pause=pause_seconds, collection=True)
    lines, ok = summary_lines(outcome, collection=True)
    journal.summary(lines, ok, seconds=outcome.seconds)
    report = None
    try:
        report = write_report(record, match, lines, ok, outcome.seconds, folder=report_dir)
        journal.link(t("Rapor"), report)
    except OSError as exc:
        journal.info(t("Rapor yazılamadı: {error}", error=exc))
    return ok, lines, report


def frame_path(frame):
    """The selectors of the iframes around frame, outermost first; None when one cannot be found."""
    path = []
    try:
        while frame.parent_frame is not None:
            selector = frame.frame_element().evaluate(
                "el => window.__clickerBotFrameSelector ? window.__clickerBotFrameSelector(el) : null")
            if not selector:
                return None
            path.insert(0, selector)
            frame = frame.parent_frame
    except PlaywrightError:  # the frame went away while the step was reported
        return None
    return path


def overlay_text():
    """The in-browser bar's labels in the interface language (overlay.js keeps Turkish fallbacks)."""
    return {key: t(text) for key, text in (
        ("recording", "Kaydediliyor"), ("finish", "Bitir"), ("cancel", "İptal"), ("playing", "Oynatılıyor"),
        ("stop", "Durdur"), ("cancelling", "İptal ediliyor…"), ("stopping", "Durduruluyor…"),
        ("move", "Çubuğu diğer köşeye taşı"))}


def run(file, url_to_record=None, status=print, console=False, *, data=None, on_step=None, credentials=None,
        control=None, caption="", speed="normal", headless=False, journal=None):
    """Record into file, or play data (or the file); a playback returns False when it was stopped.

    caption, such as "Senaryo 2/3", goes before the step count in the in-browser bar. speed, a key of
    SPEEDS, sets the pause between steps; headless plays without a browser window (never records).
    journal (journal.py) gets a playback's steps and notes instead of status."""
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
                               lambda source, command: control.stop(cancel=command == "cancel", reason="bar"))
        context.expose_function("clickerBotState", lambda: state["text"])
        context.add_init_script(script=f"window.__clickerBotMode = {json.dumps('record' if recording else 'play')};\n"
                                + f"window.__clickerBotText = {json.dumps(overlay_text(), ensure_ascii=False)};\n"
                                + OVERLAY.read_text(encoding="utf-8"))
        page = context.new_page()
        page.on("close", lambda _: control.stop(reason="closed"))  # closing the first tab ends it
        if recording:
            references = {}

            def closed(tab):
                # Browser.close() at the end closes every tab too; only closes before that are steps.
                if not control.stopped and tabs.number(tab) > 1:
                    data["steps"].append(dict(action="close", url=tab.url, selector="", tab=tabs.number(tab)))

            context.on("page", lambda tab: tab.on("close", lambda _: closed(tab)))
            frame_paths = {}

            def capture(source, step):
                tab, frame = source["page"], source["frame"]
                if frame != tab.main_frame:
                    if frame not in frame_paths:
                        frame_paths[frame] = frame_path(frame)
                    if not frame_paths[frame]:
                        return
                    # The step waits for the tab's address on replay; the iframe is found through its path.
                    step.update(frame=frame_paths[frame], url=tab.url)
                    for key in CLICK_COORDINATES:  # page coordinates mean nothing inside a frame
                        step.pop(key, None)
                if tabs.number(tab) > 1:
                    step["tab"] = tabs.number(tab)
                steps = data["steps"]
                if step["action"] == "accountFocus":
                    kind = step.get("kind")
                    if not credentials or not credentials.get(kind) or kind not in ("username", "password"):
                        return
                    # A login form inside an iframe counts only when it is on the recorded site's own origin.
                    if (tab.url != step["url"] or urlsplit(frame.url).scheme != "https"
                            or origin_of(tab.url) != origin_of(url_to_record)
                            or origin_of(frame.url) != origin_of(url_to_record)):
                        return
                    target = frame.locator(step["selector"])
                    if not target.evaluate("el => el === document.activeElement"):
                        return
                    if kind == "password":
                        fill_password(target, origin_of(frame.url), credentials[kind])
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
                for key in ("tab", "fallbacks", "frame"):
                    if key in source:
                        new[key] = source[key]
                return new

            def add(step):
                steps = data["steps"]
                if step["action"] == "input" and steps and all(
                    steps[-1].get(k) == step.get(k) for k in ("action", "url", "selector", "tab", "frame")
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
                if journal:
                    journal.step(index, step_label(step))
                else:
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
                        (journal.note if journal else status)(
                            t("{index}. adımın hedefi bulunamadı; yedek seçici kullanıldı: {selector}",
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
            if not journal:  # a journal shows the result on the recording's own line
                status(t("Oynatma durduruldu. Tarayıcı kapatıldı.") if stopped
                       else t("Oynatma tamamlandı. Tarayıcı kapatıldı."))
            return not stopped


if __name__ == "__main__":
    main()
