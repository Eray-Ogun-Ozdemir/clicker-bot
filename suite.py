"""Playing a suite: one recording's test scenarios, or every recording of a collection, in rounds when
repeating. A failure never stops the rest; a stop leaves what is left listed as not run.

Shared by the main window, the command line and scheduled runs. It knows nothing about Tk; playing one
scenario is the run function it is given (recorder.run), and everything it has to say goes to a journal
(journal.py) and to the hooks.
"""
import time

from flow_file import load_recording, playback_cases
from i18n import t, tn
from repeat import Tally, repeat_rounds, round_caption
from scoreboard import Score


def load_plays(paths):
    """A collection's recordings with their test data scenarios; one that cannot be loaded keeps the error,
    to be reported as a failed recording when its turn comes."""
    plays = []
    for path in paths:
        try:
            plays.append((path, playback_cases(load_recording(path))))
        except (OSError, ValueError) as exc:
            plays.append((path, exc if path.is_file() else ValueError(t("Kayıt dosyası bulunamadı."))))
    return plays


class Hooks:
    """What a suite asks of whoever plays it. The defaults suit the command line."""

    def __init__(self, new_control):
        self.new_control = new_control  # new_control(first) -> the Control for the next scenario

    def stopping(self):
        """Whether a stop was asked for from outside the browser."""
        return False

    def wait(self, seconds):
        time.sleep(seconds)

    def on_step(self, index):
        pass

    def progress(self, text):
        pass

    def case_failed(self, caption, step, message, screenshot):
        pass

    def score(self, score):
        pass


class Outcome:
    """What a suite came to: the Tally, the Score, the failed scenarios of a single round and the time."""

    def __init__(self, tally, score, failed, stopped, seconds):
        self.tally, self.score, self.failed, self.stopped, self.seconds = tally, score, failed, stopped, seconds


def play_suite(name, plays, *, run, journal, hooks, rounds=1, pause=0, collection=False, playback=None):
    """Play plays, [(recording path, [(scenario number or None, data)] or the error that kept it from
    loading)], rounds times (None: until stopped). Returns an Outcome."""
    playback = playback or {}
    started = time.monotonic()
    last = {"step": None}
    failed, halted, first = [], False, [True]
    tally = Tally(name, rounds)
    cases = plays[0][1] if len(plays) == 1 and not isinstance(plays[0][1], Exception) else []
    # The score counts rounds when repeating, else a collection's recordings or one file's scenarios.
    level = "round" if rounds != 1 else "recording" if collection else "scenario"
    score = Score(name, level, rounds if rounds != 1 else len(plays) if collection else len(cases))
    hooks.score(score)
    control = [None]

    def on_step(index):
        last["step"] = index or last["step"]
        hooks.on_step(index)

    def count(at, failed_here):
        if level == at:
            if failed_here:
                score.failed += 1
            else:
                score.passed += 1
            hooks.score(score)

    def where_now(round_number, position):
        """Where the run is, for a status badge: "Tur 2/5 · sepet (2/3)"."""
        parts = [round_caption(round_number, rounds)] if rounds != 1 else []
        if collection:
            parts.append(f"{plays[position][0].stem} ({position + 1}/{len(plays)})")
        return " · ".join(parts)

    def item_caption(recording, recording_cases, number):
        """A result line's caption: the recording in a collection, and the scenario when there is one."""
        scenario = t("Senaryo {number}/{total}", number=number, total=len(recording_cases)) if number else ""
        return " · ".join(part for part in (recording.stem if collection else "", scenario) if part) \
            or recording.stem

    def still_to_run(position, case_index):
        """Captions of what this round has not reached, from the given recording and scenario on."""
        captions = []
        for later, (recording, recording_cases) in enumerate(plays[position:]):
            if isinstance(recording_cases, Exception):
                captions.append(recording.stem)
                continue
            for number, _ in recording_cases[case_index if later == 0 else 0:]:
                captions.append(item_caption(recording, recording_cases, number))
        return captions

    def stop_reason():
        return (control[0].reason if control[0] else None) or ("app" if hooks.stopping() else None)

    next_round = [1]

    def wait(seconds):
        coming = round_caption(next_round[0], rounds)
        hooks.progress(t("Turlar arası bekleme · sıradaki: {next}", next=coming))
        journal.pause(seconds, coming)
        hooks.wait(seconds)

    def play_round(round_number):
        nonlocal halted
        next_round[0] = round_number + 1
        round_failed = recording_failed = False
        if rounds != 1:
            journal.round(round_caption(round_number, rounds))

        def stop_here(position, case_index):
            """Halted partway: what already failed still counts, as the summary counts it, and the rest
            of the round is listed as not run."""
            if recording_failed:
                count("recording", True)
            if round_failed:
                count("round", True)
            if collection or len(cases) > 1:
                journal.not_run(still_to_run(position, case_index))
            return False

        for position, (recording, recording_cases) in enumerate(plays):
            recording_failed = False  # the one before is already counted
            if hooks.stopping():
                return stop_here(position, 0)
            progress = where_now(round_number, position)
            if progress:
                hooks.progress(t("Oynatılıyor") + " · " + progress)
            title = recording.stem if collection else ""
            if isinstance(recording_cases, Exception):  # it could not be loaded: a failed recording
                tally.fail(round_number, title, None, str(recording_cases))
                journal.item(title)
                journal.result("failed")
                journal.failure(str(recording_cases))
                hooks.case_failed(title, None, str(recording_cases), None)
                round_failed = True
                count("recording", True)
                continue
            for case_index, (number, case) in enumerate(recording_cases):
                if hooks.stopping():
                    return stop_here(position, case_index)
                control[0] = hooks.new_control(first[0])
                first[0] = False
                # A stop may have signalled the previous control just before; it is asked for first,
                # so a stop from now on reaches the new control.
                if hooks.stopping():
                    return stop_here(position, case_index)
                scenario = t("Senaryo {number}/{total}", number=number, total=len(recording_cases)) if number else ""
                where = " · ".join(part for part in (title, scenario) if part)
                caption = " · ".join(part for part in (
                    round_caption(round_number, rounds) if rounds != 1 else "", where) if part)
                journal.item(item_caption(recording, recording_cases, number))
                last["step"] = None
                begun = time.monotonic()
                try:
                    if not run(recording, data=case, status=journal.info, control=control[0], on_step=on_step,
                               caption=caption, journal=journal, **playback):
                        halted = True  # Durdur, or the browser tab was closed
                        journal.result("stopped", step=last["step"], seconds=time.monotonic() - begun,
                                       reason=stop_reason())
                        return stop_here(position, case_index + 1)
                    journal.result("passed", steps=last["step"] or 0, seconds=time.monotonic() - begun)
                    count("scenario", False)
                except KeyboardInterrupt:
                    halted = True
                    journal.result("stopped", step=last["step"], seconds=time.monotonic() - begun,
                                   reason="interrupt")
                    return stop_here(position, case_index + 1)
                except Exception as exc:
                    failed.append((number, last["step"]))
                    screenshot = getattr(exc, "screenshot", None)
                    tally.fail(round_number, where, last["step"], str(exc), screenshot)
                    journal.result("failed", step=last["step"], seconds=time.monotonic() - begun)
                    journal.failure(str(exc), screenshot)
                    hooks.case_failed(caption, last["step"], str(exc), screenshot)
                    recording_failed = round_failed = True
                    count("scenario", True)
            count("recording", recording_failed)
        tally.completed += 1
        count("round", round_failed)
        return True

    try:
        repeat_rounds(rounds, pause, play_round, hooks.stopping, wait)
    except KeyboardInterrupt:  # Ctrl+C during the pause between rounds
        halted = True
    stopped = halted or hooks.stopping()
    tally.stopped = stopped
    return Outcome(tally, score, failed, stopped, time.monotonic() - started)


def summary_lines(outcome, collection):
    """The summary's headline and failure lines, and its mark: True passed, False failed, None stopped."""
    tally, score = outcome.tally, outcome.score
    if tally.rounds != 1:
        head = tally.headline()
    elif collection:
        head = collection_headline(tally, score)
    else:
        head = scenarios_headline(score.total, outcome.failed, outcome.stopped)
    lines = [head]
    if tally.rounds != 1 or collection:
        lines += [line.splitlines()[0] if line else line for line in tally.failure_lines()]
    ok = False if tally.failures else None if outcome.stopped else True
    return lines, ok


def collection_headline(tally, score):
    if score.failed:
        text = tn("{name}: {total} kayıttan {passed} tanesi geçti, {failed} tanesi hata verdi.", score.total,
                  name=tally.name, total=score.total, passed=score.passed, failed=score.failed)
    elif tally.stopped:
        text = tn("{name}: {total} kayıttan {passed} tanesi geçti.", score.total, name=tally.name,
                  total=score.total, passed=score.passed)
    else:
        text = tn("{name}: {passed} kaydın hepsi geçti.", score.passed, name=tally.name, passed=score.passed)
    if tally.stopped:
        text += " " + t("Oynatma durduruldu; kalan kayıtlar çalıştırılmadı.")
    return text


def scenarios_headline(total, failed, stopped):
    if failed:
        head = t("{total} senaryodan {passed} tanesi geçti. Başarısız senaryolar: {failed}.", total=total,
                 passed=total - len(failed), failed=", ".join(str(n) for n, _ in failed))
        if stopped:
            head += " " + t("Oynatma durduruldu; kalan senaryolar çalıştırılmadı.")
        return head
    if stopped:
        return t("Oynatma durduruldu; kalan senaryolar çalıştırılmadı.")
    return t("{total} senaryonun hepsi geçti.", total=total)
