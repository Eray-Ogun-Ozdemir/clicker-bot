"""Schedules: play a collection at set times, also while the app is closed.

The schedules are kept in schedules.json next to settings.json. Each active one is also handed to the
operating system's own scheduler (launchd on macOS, Task Scheduler on Windows), which starts
`app.py run-schedule <id>` on a clock grid. That run (run_scheduled) reads the schedule again and
decides whether to play: a paused schedule, a day that is not chosen or a time outside the window
is skipped. A run plays headless, never waits for input and writes the collection's report.
"""
import json
import os
import plistlib
import subprocess
import sys
import uuid
from datetime import datetime, time as clock
from pathlib import Path

import theme
from i18n import t

# Minutes between runs; each one divides an hour or a day, so the runs keep to the same times every day.
INTERVALS = [5, 10, 15, 20, 30, 60, 120, 180, 240, 360, 720]
DAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]  # datetime.weekday() order
WEEKDAYS, WEEKEND, EVERY_DAY = [0, 1, 2, 3, 4], [5, 6], list(range(7))
SPEEDS = ["normal", "fast", "instant"]
LOG_LIMIT = 256 * 1024


def schedules_path():
    return theme.settings_path().with_name("schedules.json")


def runs_folder():
    """Each schedule's last result (<id>.last.json) and the scheduler's output (<id>.log)."""
    return theme.settings_path().with_name("schedules")


# ---- one schedule ----

def parse_time(text):
    """"9:05" or "09:05" as a time; ValueError otherwise."""
    hours, sep, minutes = str(text).strip().partition(":")
    if sep and hours.isdigit() and minutes.isdigit() and len(minutes) == 2 and len(hours) <= 2:
        if int(hours) < 24 and int(minutes) < 60:
            return clock(int(hours), int(minutes))
    raise ValueError(t("Saati SS:DD biçiminde gir, örneğin 09:00."))


def time_text(value):
    return f"{value.hour:02d}:{value.minute:02d}"


def check(schedule):
    """A cleaned copy of a schedule; ValueError with a message for the user when it is not valid."""
    kind = schedule.get("kind")
    if kind not in ("daily", "interval"):
        raise ValueError(t("Bilinmeyen zamanlama türü."))
    collection = " ".join(str(schedule.get("collection") or "").split())
    if not collection:
        raise ValueError(t("Bir koleksiyon seç."))
    days = sorted({int(day) for day in schedule.get("days") or [] if 0 <= int(day) <= 6})
    if not days:
        raise ValueError(t("En az bir gün seç."))
    clean = {"id": schedule.get("id") or uuid.uuid4().hex[:8], "collection": collection, "kind": kind,
             "days": days, "speed": schedule.get("speed") if schedule.get("speed") in SPEEDS else "normal",
             "paused": bool(schedule.get("paused"))}
    if kind == "daily":
        clean["at"] = time_text(parse_time(schedule.get("at")))
    else:
        every = int(schedule.get("every") or 0)
        if every not in INTERVALS:
            raise ValueError(t("Bilinmeyen tekrar aralığı."))
        clean["every"] = every
        window = schedule.get("window")
        if window:
            start, end = (parse_time(value) for value in window)
            if start == end:
                raise ValueError(t("Başlangıç ve bitiş saati aynı olamaz."))
            clean["window"] = [time_text(start), time_text(end)]
        else:
            clean["window"] = None
    return clean


def every_text(minutes):
    if minutes < 60:
        return t("{count} dakikada bir", count=minutes)
    if minutes == 60:
        return t("saatte bir")
    return t("{count} saatte bir", count=minutes // 60)


def days_text(days):
    if days == EVERY_DAY:
        return t("Her gün")
    if days == WEEKDAYS:
        return t("Hafta içi")
    if days == WEEKEND:
        return t("Hafta sonu")
    return ", ".join(t(DAYS[day]) for day in days)


def describe(schedule):
    """"Hafta içi 09:00" or "Her gün 30 dakikada bir, 09:00–18:00"."""
    days = days_text(schedule["days"])
    if schedule["kind"] == "daily":
        return f"{days} {schedule['at']}"
    text = f"{days} {every_text(schedule['every'])}"
    if schedule.get("window"):
        text += ", " + "–".join(schedule["window"])
    return text


def in_window(window, now):
    start, end = (parse_time(value) for value in window)
    moment = clock(now.hour, now.minute)
    return start <= moment <= end if start < end else moment >= start or moment <= end


def skip_reason(schedule, now):
    """Why a run starting now is skipped, or None when it should play."""
    if schedule.get("paused"):
        return t("Zamanlama duraklatılmış.")
    if now.weekday() not in schedule["days"]:
        return t("Bugün bu zamanlamanın günlerinden biri değil.")
    if schedule["kind"] == "interval" and schedule.get("window") and not in_window(schedule["window"], now):
        return t("Zaman aralığının dışında ({window}).", window="–".join(schedule["window"]))
    return None


def start_time(schedule):
    """The first time of the day on the schedule's grid: its time, its window's start, or midnight."""
    if schedule["kind"] == "daily":
        return parse_time(schedule["at"])
    if schedule.get("window"):
        return parse_time(schedule["window"][0])
    return clock(0, 0)


def calendar(schedule):
    """launchd StartCalendarInterval entries; the days and the window are checked by the run itself."""
    first = start_time(schedule)
    if schedule["kind"] == "daily":
        return [{"Hour": first.hour, "Minute": first.minute}]
    every = schedule["every"]
    if every < 60:
        return [{"Minute": minute} for minute in range(first.minute % every, 60, every)]
    hours = every // 60
    return [{"Hour": hour, "Minute": first.minute} for hour in range(first.hour % hours, 24, hours)]


# ---- the list of schedules ----

class Schedules:
    def __init__(self, path=None):
        self.path = Path(path) if path else schedules_path()
        self.items = []
        self.listeners = []
        self.load()

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        items = data.get("schedules") if isinstance(data, dict) else None
        self.items = []
        for item in items if isinstance(items, list) else []:
            try:
                self.items.append(check(item) if isinstance(item, dict) else None)
            except (TypeError, ValueError):
                continue
        self.items = [item for item in self.items if item]

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(json.dumps({"schedules": self.items}, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)
        for listener in self.listeners:
            listener()

    def on_change(self, callback):
        self.listeners.append(callback)

    def get(self, schedule_id):
        return next((item for item in self.items if item["id"] == schedule_id), None)

    def put(self, schedule):
        """Add or replace a schedule (by id) and save. Returns the cleaned schedule."""
        schedule = check(schedule)
        old = self.get(schedule["id"])
        if old:
            self.items[self.items.index(old)] = schedule
        else:
            self.items.append(schedule)
        self.save()
        return schedule

    def remove(self, schedule_id):
        self.items = [item for item in self.items if item["id"] != schedule_id]
        self.save()

    def of_collection(self, name):
        return [item for item in self.items if item["collection"] == name]

    def rename_collection(self, name, new_name):
        changed = self.of_collection(name)
        for item in changed:
            item["collection"] = new_name
        if changed:
            self.save()


def last_run(schedule_id):
    """The last result written by run_scheduled, or None."""
    try:
        data = json.loads((runs_folder() / f"{schedule_id}.last.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def save_last_run(schedule_id, result):
    folder = runs_folder()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{schedule_id}.last.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")


def forget_runs(schedule_id):
    for suffix in (".last.json", ".log"):
        (runs_folder() / f"{schedule_id}{suffix}").unlink(missing_ok=True)


# ---- the operating system's scheduler ----

def program():
    """The command that starts a scheduled run, without its schedule id."""
    if getattr(sys, "frozen", False):  # the packaged Windows app
        return [sys.executable, "run-schedule"]
    python = Path(sys.executable)
    if sys.platform == "win32" and python.with_name("pythonw.exe").is_file():
        python = python.with_name("pythonw.exe")  # no console window popping up for every run
    return [str(python), str(Path(__file__).resolve().with_name("app.py")), "run-schedule"]


def hidden():
    """subprocess options that keep a console window from flashing up on Windows."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


class LaunchAgents:
    """macOS: one LaunchAgent per active schedule in ~/Library/LaunchAgents."""

    def __init__(self, folder=None, run=subprocess.run):
        self.folder = Path(folder) if folder else Path.home() / "Library" / "LaunchAgents"
        self.run = run

    def label(self, schedule_id):
        return f"com.clickerbot.schedule.{schedule_id}"

    def plist_path(self, schedule_id):
        return self.folder / f"{self.label(schedule_id)}.plist"

    def domain(self):
        return f"gui/{os.getuid()}"

    def job(self, schedule):
        log = str(runs_folder() / f"{schedule['id']}.log")
        return {"Label": self.label(schedule["id"]), "ProgramArguments": program() + [schedule["id"]],
                "StartCalendarInterval": calendar(schedule), "StandardOutPath": log, "StandardErrorPath": log,
                "WorkingDirectory": str(Path(__file__).resolve().parent),
                "EnvironmentVariables": {"PYTHONIOENCODING": "utf-8"}}

    def installed(self, schedule):
        """Whether the schedule's job is in place and starts this copy of the app at its times."""
        try:
            return plistlib.loads(self.plist_path(schedule["id"]).read_bytes()) == self.job(schedule)
        except (OSError, ValueError, plistlib.InvalidFileException):
            return False

    def install(self, schedule):
        runs_folder().mkdir(parents=True, exist_ok=True)
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.plist_path(schedule["id"])
        self.run(["launchctl", "bootout", f"{self.domain()}/{self.label(schedule['id'])}"], capture_output=True)
        path.write_bytes(plistlib.dumps(self.job(schedule)))
        done = self.run(["launchctl", "bootstrap", self.domain(), str(path)], capture_output=True, text=True)
        if done.returncode:
            path.unlink(missing_ok=True)
            raise ValueError(t("Zamanlama kurulamadı: {error}", error=(done.stderr or "").strip()
                               or done.returncode))

    def remove(self, schedule_id):
        # The file goes first: a run that removes its own job is stopped by launchd at bootout.
        self.plist_path(schedule_id).unlink(missing_ok=True)
        self.run(["launchctl", "bootout", f"{self.domain()}/{self.label(schedule_id)}"], capture_output=True)


class TaskScheduler:
    """Windows: one task per active schedule in Task Scheduler's Clicker Bot folder."""

    def __init__(self, run=subprocess.run):
        self.run = run

    def name(self, schedule_id):
        return f"Clicker Bot\\{schedule_id}"

    def command(self, schedule):
        line = subprocess.list2cmdline(program() + [schedule["id"]])
        if len(line) > 261:  # the most schtasks /TR takes
            raise ValueError(t("Uygulamanın klasör yolu Görev Zamanlayıcı için çok uzun."))
        return line

    def trigger(self, schedule):
        first = time_text(start_time(schedule))
        if schedule["kind"] == "daily":
            return ["/SC", "DAILY", "/ST", first]
        every = schedule["every"]
        if every < 60:
            return ["/SC", "MINUTE", "/MO", str(every), "/ST", first]
        return ["/SC", "HOURLY", "/MO", str(every // 60), "/ST", first]

    def installed(self, schedule):
        done = self.run(["schtasks", "/Query", "/TN", self.name(schedule["id"]), "/XML"],
                        capture_output=True, text=True, **hidden())
        return done.returncode == 0 and schedule["id"] in (done.stdout or "")

    def install(self, schedule):
        done = self.run(["schtasks", "/Create", "/F", "/TN", self.name(schedule["id"]),
                         "/TR", self.command(schedule)] + self.trigger(schedule),
                        capture_output=True, text=True, **hidden())
        if done.returncode:
            raise ValueError(t("Zamanlama kurulamadı: {error}", error=(done.stderr or done.stdout or "").strip()
                               or done.returncode))

    def remove(self, schedule_id):
        self.run(["schtasks", "/Delete", "/F", "/TN", self.name(schedule_id)], capture_output=True, **hidden())


def scheduler():
    if sys.platform == "darwin":
        return LaunchAgents()
    if sys.platform == "win32":
        return TaskScheduler()
    raise ValueError(t("Zamanlamalar macOS ve Windows üzerinde destekleniyor."))


def apply(schedule, system=None):
    """Bring the operating system in line with a saved schedule: installed while active, gone while paused."""
    system = system or scheduler()
    if schedule["paused"]:
        system.remove(schedule["id"])
    else:
        system.install(schedule)


def sync(schedules, system=None):
    """Reinstall active schedules whose job is missing or points elsewhere (the app was moved, say).
    Returns the messages of the ones that could not be installed."""
    system = system or scheduler()
    problems = []
    for schedule in schedules.items:
        if schedule["paused"] or system.installed(schedule):
            continue
        try:
            system.install(schedule)
        except (OSError, ValueError) as exc:
            problems.append(f"{schedule['collection']}: {exc}")
    return problems


# ---- notifications ----

def notify(title, message, run=subprocess.run):
    """A system notification; best effort, never raises."""
    try:
        if sys.platform == "darwin":
            run(["osascript", "-e", "on run argv", "-e",
                 "display notification (item 2 of argv) with title (item 1 of argv)", "-e", "end run",
                 title, message], capture_output=True, timeout=20)
        elif sys.platform == "win32":
            script = (
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
                "ContentType = WindowsRuntime] > $null;"
                "$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
                "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                "$t = $x.GetElementsByTagName('text');"
                "$t.Item(0).AppendChild($x.CreateTextNode($env:CLICKER_BOT_TITLE)) > $null;"
                "$t.Item(1).AppendChild($x.CreateTextNode($env:CLICKER_BOT_MESSAGE)) > $null;"
                "$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe';"
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show("
                "[Windows.UI.Notifications.ToastNotification]::new($x))")
            run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
                timeout=30, env={**os.environ, "CLICKER_BOT_TITLE": title, "CLICKER_BOT_MESSAGE": message},
                **hidden())
    except Exception:  # noqa: BLE001  a notice that cannot be shown must not fail the run
        pass


# ---- a scheduled run ----

def trim_log(schedule_id):
    """Keep the scheduler's output file small: start it again once it grows past LOG_LIMIT."""
    log = runs_folder() / f"{schedule_id}.log"
    try:
        if log.stat().st_size > LOG_LIMIT:
            os.truncate(log, 0)
    except OSError:
        pass


def run_scheduled(schedule_id, now=None, force=False, play=None, alert=notify, system=None):
    """Play the schedule's collection if it is due; the entry point the operating system starts.

    force plays even outside the schedule's days and window (Şimdi çalıştır). Returns the exit code:
    0 when the run passed or was skipped, 1 when it failed."""
    import terms
    trim_log(schedule_id)
    now = now or datetime.now()
    print(f"\n== {now:%Y-%m-%d %H:%M:%S} ==", flush=True)
    schedules = Schedules()
    schedule = schedules.get(schedule_id)
    if schedule is None:
        print(t("Bu zamanlama artık yok; işletim sistemindeki kaydı kaldırılıyor."), flush=True)
        try:
            (system or scheduler()).remove(schedule_id)
        except (OSError, ValueError):
            pass
        return 0
    reason = None if force else skip_reason(schedule, now)
    if reason:
        print(t("Atlandı: {reason}", reason=reason), flush=True)
        return 0
    result = {"time": now.isoformat(timespec="seconds"), "ok": False, "summary": "", "report": None}
    try:
        if not terms.accepted():
            raise ValueError(t("Kullanım koşulları kabul edilmemiş. Uygulamayı açıp koşulları kabul et."))
        if play is None:
            from recorder import run_collection
            play = run_collection
        ok, lines, report = play(schedule["collection"], speed=schedule["speed"], headless=True,
                                 details=[t("Zamanlanmış koşu: {when}", when=describe(schedule))])
        result.update(ok=ok, summary=next((line.splitlines()[0] for line in lines if line), ""),
                      report=str(report) if report else None)
    except Exception as exc:  # noqa: BLE001  a scheduled run has no one to show a traceback to
        result["summary"] = str(exc) or exc.__class__.__name__
        print(t("Hata: {error}", error=result["summary"]), flush=True)
    try:
        save_last_run(schedule_id, result)
    except OSError:
        pass
    if result["ok"] is False:
        alert(t("Clicker Bot · {name}", name=schedule["collection"]),
              t("Zamanlanmış koşu hata verdi: {summary}", summary=result["summary"]))
    return 0 if result["ok"] else 1


def main(argv):
    """`app.py run-schedule <id> [--now]`."""
    if not argv:
        print("run-schedule <id> [--now]", file=sys.stderr)
        return 2
    if sys.stdout is None or sys.platform == "win32":
        # A windowed Windows app has no console, and Task Scheduler keeps no output: write the log ourselves.
        runs_folder().mkdir(parents=True, exist_ok=True)
        trim_log(argv[0])
        sys.stdout = sys.stderr = open(runs_folder() / f"{argv[0]}.log", "a", encoding="utf-8", buffering=1)
    return run_scheduled(argv[0], force="--now" in argv[1:])
