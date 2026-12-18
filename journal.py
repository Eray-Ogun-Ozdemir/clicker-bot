"""The activity log's structure: one block per playback, a result line for every recording or scenario,
the reason a playback stopped, and the summary at the end.

A producer calls the same methods whatever shows the log: PlainJournal prints it for the command line,
the main window's JournalView (logview.py) draws it with colours, and QueueJournal carries the calls
from the worker thread to the window. Nothing here knows about Tk or Playwright.
"""
import time

from i18n import t, tn

ICONS = {"running": "▸", "passed": "✓", "failed": "✗", "stopped": "■", "not_run": "–"}
STOP_REASONS = {
    "app": "Oynatmayı durdur ile durduruldu",
    "bar": "tarayıcıdaki Durdur ile durduruldu",
    "closed": "tarayıcı penceresi kapatıldı",
    "interrupt": "Ctrl+C ile durduruldu",
}
INDENT = "    "


def duration_text(seconds):
    """"4,2 sn", or "1 dk 12 sn" from a minute on."""
    if seconds < 60:
        return t("{seconds} sn", seconds=f"{seconds:.1f}".replace(".", ",").removesuffix(",0"))
    minutes, rest = divmod(round(seconds), 60)
    return t("{minutes} dk {seconds} sn", minutes=minutes, seconds=rest)


def stop_reason(reason):
    return t(STOP_REASONS.get(reason, "durduruldu"))


def result_text(outcome, steps=0, seconds=None, step=None, reason=None):
    """What follows a recording's or scenario's caption once it is done, e.g. "3 adım · 4,2 sn"."""
    if outcome == "passed":
        parts = [tn("{count} adım", steps, count=steps)]
    elif outcome == "failed":
        parts = [t("{step}. adımda hata", step=step) if step else t("hata")]
    elif outcome == "stopped":
        parts = [t("{step}. adımda", step=step)] if step else []
        parts.append(stop_reason(reason))
    else:
        parts = [t("koşmadı")]
    if seconds is not None:
        parts.append(duration_text(seconds))
    return " · ".join(parts)


def heading_time():
    return time.strftime("%H:%M:%S")


class PlainJournal:
    """The log as plain text, written line by line: for the command line, and for Metin olarak kaydet."""

    def __init__(self, write=print):
        self.write = write

    def playback(self, title, details, at=None):
        self.write("")
        self.write(f"── {at or heading_time()} · {title}")
        if details:
            self.write(INDENT + " · ".join(details))

    def round(self, caption):
        self.write(caption)

    def item(self, caption):
        self.write(f"{ICONS['running']} {caption}")

    def step(self, index, name):
        self.write(INDENT + t("{index}. adım: {name}", index=index, name=name))

    def note(self, text):
        self.write(INDENT + text)

    def result(self, outcome, steps=0, seconds=None, step=None, reason=None):
        self.write(f"{INDENT}{ICONS[outcome]} {result_text(outcome, steps, seconds, step, reason)}")

    def failure(self, message, screenshot=None):
        for line in message.splitlines():
            self.write(INDENT * 2 + line)
        if screenshot:
            self.write(INDENT * 2 + t("Ekran görüntüsü: {name}", name=screenshot.name))

    def not_run(self, captions):
        for caption in captions:
            self.write(f"{ICONS['not_run']} {caption} · {t('koşmadı')}")

    def pause(self, seconds, next_caption):
        self.write(t("{seconds} bekleniyor; sıradaki: {next}", seconds=duration_text(seconds), next=next_caption))

    def summary(self, lines, ok, seconds=None):
        """ok: True when everything passed, False when something failed, None when stopped before the end."""
        self.write("")
        head, *rest = lines
        if seconds is not None:
            head += " " + t("Toplam süre: {time}.", time=duration_text(seconds))
        self.write(("■ " if ok is None else "✓ " if ok else "✗ ") + head)
        for line in rest:
            self.write(INDENT + line)

    def info(self, text):
        self.write(text)

    def link(self, label, path):
        """A file to open, such as a run's report."""
        self.write(f"{label}: {path}")


class QueueJournal:
    """Hands every call to put(("journal", (name, args, kwargs))), for the window to apply on the Tk thread."""

    def __init__(self, put):
        self._put = put

    def __getattr__(self, name):
        if name.startswith("_") or not hasattr(PlainJournal, name):
            raise AttributeError(name)
        return lambda *args, **kwargs: self._put(("journal", (name, args, kwargs)))
