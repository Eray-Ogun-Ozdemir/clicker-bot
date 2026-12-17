"""Playing a recording again and again: the rounds, the pause between them and the summary at the end.

Used by the main window and the command line; it knows nothing about Tk or Playwright. A round plays
every test scenario once. A failing round never stops the repeat.
"""
from flow_file import KEEP_SCREENSHOTS, format_seconds
from i18n import t, tn

MAX_ROUNDS = 100_000
MAX_PAUSE = 3600  # seconds between rounds
SHOWN_FAILURES = 10  # failures listed in a summary dialog; the log gets them all


def parse_rounds(text):
    """Read a number of rounds such as "20", or "forever" / "sonsuz" for until stopped (None).
    Raises ValueError for anything else."""
    text = str(text).strip().lower()
    if text in ("forever", "sonsuz", "∞"):
        return None
    try:
        rounds = int(text)
    except ValueError:
        rounds = 0
    if not 1 <= rounds <= MAX_ROUNDS:
        raise ValueError(t("Tur sayısı 1 ile {limit} arasında bir tam sayı olmalı.", limit=MAX_ROUNDS))
    return rounds


def parse_pause(text):
    """Read the pause between rounds in seconds, such as "0", "5" or "2,5". Raises ValueError."""
    try:
        seconds = float(str(text).strip().replace(",", "."))
    except ValueError:
        seconds = -1
    if not 0 <= seconds <= MAX_PAUSE:
        raise ValueError(t("Turlar arası bekleme 0 ile {limit} sn arasında olmalı.", limit=MAX_PAUSE))
    return int(seconds) if seconds.is_integer() else seconds


def round_caption(number, rounds):
    """"Tur 3/20", or "Tur 3" when the repeat runs until stopped."""
    return t("Tur {number}", number=number) if rounds is None else t("Tur {number}/{total}", number=number,
                                                                     total=rounds)


class Tally:
    """What the rounds of one repeat came to."""

    def __init__(self, name, rounds):
        self.name, self.rounds = name, rounds
        self.completed = 0  # rounds that played every scenario
        self.failures = []  # (round, scenario caption or "", step number or None, message, screenshot or None)
        self.stopped = False

    def fail(self, number, scenario, step, message, screenshot=None):
        self.failures.append((number, scenario, step, message, screenshot))

    @property
    def failed_rounds(self):
        return sorted({number for number, *_ in self.failures})

    @property
    def played(self):
        """Completed rounds, plus a round stopped halfway that had already failed."""
        unfinished = [n for n in self.failed_rounds if n > self.completed]
        return self.completed + len(unfinished)

    @property
    def passed(self):
        return self.completed - len([n for n in self.failed_rounds if n <= self.completed])

    def headline(self):
        if not self.failures:
            text = tn("{name}: {runs} turun hepsi geçti.", self.played, name=self.name, runs=self.played)
        else:
            text = tn("{name}: {runs} turda {failed} hata. {passed} tur geçti.", self.played, name=self.name,
                      runs=self.played, failed=len(self.failed_rounds), passed=self.passed)
        if self.stopped:
            text += " " + t("Tekrar elle durduruldu.")
        return text

    def failure_lines(self, limit=None):
        lines, pruned = [], False
        for number, scenario, step, message, screenshot in self.failures[:limit]:
            where = [t("Tur {number}", number=number)] if self.rounds != 1 else []
            if scenario:
                where.append(scenario)
            if step:
                where.append(t("{step}. adım", step=step))
            line = " · ".join(where) + f": {message}"
            if screenshot:
                line += " " + t("(ekran görüntüsü: {name})", name=screenshot.name)
                pruned = pruned or not screenshot.exists()
            lines.append(line)
        if limit is not None and len(self.failures) > limit:
            lines.append(tn("… ve {count} hata daha (hepsi işlem günlüğünde).", len(self.failures) - limit,
                            count=len(self.failures) - limit))
        if pruned:  # a long repeat outlives the screenshots kept per recording
            lines.append(t("Kayıt başına en yeni {keep} ekran görüntüsü saklanır; eskileri silindi.",
                           keep=KEEP_SCREENSHOTS))
        return lines

    def summary(self, limit=None):
        return "\n".join([self.headline(), *self.failure_lines(limit)])


def repeat_rounds(rounds, pause, play_round, stopped, wait):
    """Play rounds (None: until stopped) by calling play_round(number), with pause seconds between them.

    play_round returns False when the playback was halted (Durdur, or the browser was closed); stopped()
    says whether a stop was asked for; wait(seconds) pauses and returns early on a stop. Returns the
    number of the last round started."""
    number = 0
    while rounds is None or number < rounds:
        if stopped():
            break
        number += 1
        if not play_round(number):
            break
        if pause and (rounds is None or number < rounds):
            wait(pause)
    return number


def describe(rounds, pause):
    """A one-line description for the log, such as "20 tur, turlar arası 5 sn"."""
    text = t("durdurulana kadar") if rounds is None else tn("{rounds} tur", rounds, rounds=rounds)
    if pause:
        text += ", " + t("turlar arası {seconds} sn", seconds=format_seconds(pause))
    return text
