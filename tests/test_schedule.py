"""Schedules: checking and describing them, the operating system's scheduler, and a scheduled run."""
import json
import plistlib
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

import recorder
import schedule as plan
import terms
from library import Library
from schedule import Schedules

MONDAY = datetime(2026, 12, 14, 9, 30)  # a Monday
SATURDAY = datetime(2026, 12, 19, 9, 30)


def daily(**fields):
    return plan.check({"collection": "Giriş testleri", "kind": "daily", "at": "9:00", "days": plan.EVERY_DAY,
                       **fields})


def repeating(**fields):
    return plan.check({"collection": "Giriş testleri", "kind": "interval", "every": 30, "days": plan.WEEKDAYS,
                       "window": ["09:00", "18:00"], **fields})


# ---- one schedule ----

def test_a_schedule_is_cleaned_and_described():
    item = daily()
    assert item["at"] == "09:00" and len(item["id"]) == 8 and item["speed"] == "normal" and not item["paused"]
    assert plan.describe(item) == "Her gün 09:00"
    assert plan.describe(repeating()) == "Hafta içi 30 dakikada bir, 09:00–18:00"
    assert plan.describe(repeating(every=120, window=None, days=[5, 6])) == "Hafta sonu 2 saatte bir"
    assert plan.describe(daily(days=[0, 2, 4])) == "Pzt, Çar, Cum 09:00"


def test_english_descriptions(english):
    assert plan.describe(repeating(every=60)) == "Weekdays every hour, 09:00–18:00"


@pytest.mark.parametrize("fields, message", [
    ({"at": "25:00"}, "SS:DD"), ({"at": "9"}, "SS:DD"), ({"days": []}, "En az bir gün"),
    ({"collection": " "}, "Bir koleksiyon"), ({"kind": "weekly"}, "Bilinmeyen zamanlama"),
])
def test_wrong_schedules_are_refused(fields, message):
    with pytest.raises(ValueError, match=message):
        daily(**fields)


def test_wrong_intervals_and_windows_are_refused():
    with pytest.raises(ValueError, match="aralığı"):
        repeating(every=7)
    with pytest.raises(ValueError, match="aynı olamaz"):
        repeating(window=["09:00", "9:00"])


def test_runs_outside_the_days_or_the_window_are_skipped():
    item = repeating()
    assert plan.skip_reason(item, MONDAY) is None
    assert plan.skip_reason(item, MONDAY.replace(hour=18, minute=0)) is None  # the end is inside
    assert "aralığının dışında (09:00–18:00)" in plan.skip_reason(item, MONDAY.replace(hour=18, minute=30))
    assert "günlerinden biri değil" in plan.skip_reason(item, SATURDAY)
    assert "duraklatılmış" in plan.skip_reason({**item, "paused": True}, MONDAY)
    assert plan.skip_reason(daily(), SATURDAY.replace(hour=23)) is None  # a daily run has no window


def test_a_window_may_cross_midnight():
    night = repeating(window=["22:00", "06:00"], days=plan.EVERY_DAY)
    assert plan.skip_reason(night, MONDAY.replace(hour=23)) is None
    assert plan.skip_reason(night, MONDAY.replace(hour=5, minute=59)) is None
    assert plan.skip_reason(night, MONDAY.replace(hour=12)) is not None


def test_the_clock_grid_starts_at_the_window():
    assert plan.calendar(daily(at="07:45")) == [{"Hour": 7, "Minute": 45}]
    assert plan.calendar(repeating(window=["09:10", "18:00"])) == [{"Minute": 10}, {"Minute": 40}]
    assert plan.calendar(repeating(every=15, window=None)) == [{"Minute": m} for m in (0, 15, 30, 45)]
    assert plan.calendar(repeating(every=360, window=["08:30", "20:00"])) == [
        {"Hour": h, "Minute": 30} for h in (2, 8, 14, 20)]


# ---- the list ----

def test_the_list_is_saved_and_follows_collections(settings):
    schedules = Schedules()
    first = schedules.put(daily())
    schedules.put(repeating(collection="Sepet"))
    schedules.put({**first, "at": "10:00"})
    again = Schedules()
    assert [(item["collection"], item.get("at")) for item in again.items] == [("Giriş testleri", "10:00"),
                                                                             ("Sepet", None)]
    again.rename_collection("Giriş testleri", "Girişler")
    again.remove(again.items[1]["id"])
    assert [item["collection"] for item in Schedules().items] == ["Girişler"]


def test_broken_entries_are_dropped(settings):
    plan.schedules_path().parent.mkdir(parents=True)
    plan.schedules_path().write_text(json.dumps({"schedules": [daily(), {"kind": "daily"}, "x"]}))
    assert len(Schedules().items) == 1


# ---- the operating system ----

@pytest.fixture(autouse=True)
def user_id(monkeypatch):
    """launchd's gui/<uid> domain; Windows has no os.getuid, and these tests run launchd with fakes everywhere."""
    monkeypatch.setattr(plan.os, "getuid", lambda: 501, raising=False)


class Calls:
    def __init__(self, fail=None, stdout=""):
        self.calls, self.fail, self.stdout = [], fail, stdout

    def __call__(self, command, **kwargs):
        self.calls.append(command)
        failed = self.fail and self.fail in command
        return subprocess.CompletedProcess(command, 1 if failed else 0, self.stdout, "denied" if failed else "")


def test_launchd_gets_a_job_per_active_schedule(tmp_path):
    calls = Calls()
    agents = plan.LaunchAgents(tmp_path, run=calls)
    item = repeating()
    agents.install(item)
    job = plistlib.loads(agents.plist_path(item["id"]).read_bytes())
    assert job["ProgramArguments"][-2:] == ["run-schedule", item["id"]]
    assert job["ProgramArguments"][1].endswith("app.py")
    assert job["StartCalendarInterval"] == [{"Minute": 0}, {"Minute": 30}]
    assert job["StandardOutPath"] == str(plan.runs_folder() / f"{item['id']}.log")
    assert calls.calls[-1][:2] == ["launchctl", "bootstrap"]
    assert agents.installed(item) and not agents.installed({**item, "every": 15})
    agents.remove(item["id"])
    assert not agents.plist_path(item["id"]).exists() and calls.calls[-1][:2] == ["launchctl", "bootout"]


def test_a_refused_launchd_job_is_not_left_behind(tmp_path):
    agents = plan.LaunchAgents(tmp_path / "agents", run=Calls(fail="bootstrap"))
    with pytest.raises(ValueError, match="kurulamadı: denied"):
        agents.install(daily())
    assert list((tmp_path / "agents").iterdir()) == []


@pytest.mark.parametrize("item, trigger", [
    (daily(at="07:45"), ["/SC", "DAILY", "/ST", "07:45"]),
    (repeating(window=["09:10", "18:00"]), ["/SC", "MINUTE", "/MO", "30", "/ST", "09:10"]),
    (repeating(every=120, window=None), ["/SC", "HOURLY", "/MO", "2", "/ST", "00:00"]),
])
def test_task_scheduler_triggers(item, trigger):
    calls = Calls()
    plan.TaskScheduler(run=calls).install(item)
    command = calls.calls[0]
    assert command[:5] == ["schtasks", "/Create", "/F", "/TN", f"Clicker Bot\\{item['id']}"]
    assert command[6].endswith(f"run-schedule {item['id']}") and command[7:] == trigger


def test_sync_puts_back_missing_jobs_only(tmp_path, settings):
    schedules = Schedules()
    kept, missing, paused = (schedules.put(daily()), schedules.put(repeating()),
                             schedules.put(daily(paused=True)))
    agents = plan.LaunchAgents(tmp_path, run=Calls())
    agents.install(kept)
    assert plan.sync(schedules, agents) == []
    assert agents.installed(missing) and not agents.plist_path(paused["id"]).exists()
    assert plan.sync(Schedules(), plan.LaunchAgents(tmp_path / "x", run=Calls(fail="bootstrap"))) == [
        "Giriş testleri: Zamanlama kurulamadı: denied"] * 2


def test_pausing_removes_the_job(tmp_path):
    agents = plan.LaunchAgents(tmp_path, run=Calls())
    item = daily()
    plan.apply(item, agents)
    plan.apply({**item, "paused": True}, agents)
    assert not agents.plist_path(item["id"]).exists()


# ---- a scheduled run ----

@pytest.fixture
def saved(settings):
    terms.accept()
    schedules = Schedules()
    return schedules.put(repeating(speed="fast"))


def fake_play(ok, played):
    def play(name, **playback):
        played.append((name, playback))
        return ok, [("Giriş testleri: 2 kayıttan 1 tanesi geçti, 1 tanesi hata verdi.\nayrıntı" if ok is False
                     else "Giriş testleri: 2 kaydın hepsi geçti."), ""], Path("/r/report.html")
    return play


def test_a_scheduled_run_plays_headless_and_keeps_its_result(saved):
    played, alerts = [], []
    assert plan.run_scheduled(saved["id"], now=MONDAY, play=fake_play(True, played), alert=alerts.append) == 0
    assert played == [("Giriş testleri", {"speed": "fast", "headless": True,
                                         "details": ["Zamanlanmış koşu: Hafta içi 30 dakikada bir, 09:00–18:00"]})]
    last = plan.last_run(saved["id"])
    assert last == {"time": "2026-12-14T09:30:00", "ok": True, "summary": "Giriş testleri: 2 kaydın hepsi geçti.",
                    "report": str(Path("/r/report.html"))}
    assert alerts == []


def test_a_failed_run_sends_a_notification(saved):
    alerts = []
    code = plan.run_scheduled(saved["id"], now=MONDAY, play=fake_play(False, []),
                              alert=lambda title, message: alerts.append((title, message)))
    assert code == 1
    assert alerts == [("Clicker Bot · Giriş testleri", "Zamanlanmış koşu hata verdi: Giriş testleri: 2 kayıttan "
                                                       "1 tanesi geçti, 1 tanesi hata verdi.")]


def test_a_run_outside_its_window_is_skipped_unless_forced(saved, capsys):
    played = []
    assert plan.run_scheduled(saved["id"], now=SATURDAY, play=fake_play(True, played)) == 0
    assert played == [] and "Atlandı: Bugün" in capsys.readouterr().out and plan.last_run(saved["id"]) is None
    assert plan.run_scheduled(saved["id"], now=SATURDAY, force=True, play=fake_play(True, played)) == 0
    assert len(played) == 1


def test_a_run_that_cannot_start_fails_with_its_reason(saved):
    def play(name, **playback):
        raise ValueError("Giriş testleri adında bir koleksiyon yok.")
    alerts = []
    assert plan.run_scheduled(saved["id"], now=MONDAY, play=play, alert=lambda *a: alerts.append(a)) == 1
    assert plan.last_run(saved["id"])["summary"] == "Giriş testleri adında bir koleksiyon yok."
    assert "koleksiyon yok" in alerts[0][1]


def test_a_run_without_accepted_terms_fails(saved, settings):
    settings.write_text("{}")
    assert plan.run_scheduled(saved["id"], now=MONDAY, play=fake_play(True, []), alert=lambda *a: None) == 1
    assert "Kullanım koşulları" in plan.last_run(saved["id"])["summary"]


def test_a_deleted_schedule_removes_its_job(settings, tmp_path):
    calls = Calls()
    assert plan.run_scheduled("gone", system=plan.LaunchAgents(tmp_path, run=calls)) == 0
    assert calls.calls[0][:2] == ["launchctl", "bootout"]


def test_a_scheduled_run_plays_the_real_collection(saved, browser, site, flow, tmp_path):
    """run_collection end to end: headless, a failure does not stop the rest, and the report is written."""
    library = Library()
    library.add_collection("Giriş testleri")
    page = site.url + "second"
    library.add("Giriş testleri", flow(page, [{"action": "click", "url": page, "selector": "#missing"}],
                                       name="eksik.json", timeout=1))
    library.add("Giriş testleri", flow(page, [{"action": "click", "url": page, "selector": "#go"}], name="tik.json"))
    alerts = []
    code = plan.run_scheduled(saved["id"], now=MONDAY, alert=lambda *a: alerts.append(a))
    last = plan.last_run(saved["id"])
    assert code == 1 and last["ok"] is False and Path(last["report"]).is_file()
    assert last["summary"] == "Giriş testleri: 2 kayıttan 1 tanesi geçti, 1 tanesi hata verdi."
    assert browser and all(launch["headless"] for launch in browser)
    assert "second&" in " ".join(site.take_hits())
    text = Path(last["report"]).read_text(encoding="utf-8")
    assert "eksik" in text and "tik" in text and "Zamanlanmış koşu" in text
    assert alerts


def test_the_app_starts_a_scheduled_run(monkeypatch):
    calls = []
    monkeypatch.setattr(plan, "run_scheduled", lambda schedule_id, force=False: calls.append((schedule_id, force)) or 0)
    assert plan.main(["abc", "--now"]) == 0 and calls == [("abc", True)]
    assert plan.main([]) == 2
    assert recorder  # recorder must import without a display; the run imports it lazily


# ---- the sidebar list ----

def test_the_sidebar_lists_pauses_and_removes_schedules(root, settings, tmp_path, monkeypatch):
    from schedules_panel import SchedulesPanel
    agents = plan.LaunchAgents(tmp_path / "agents", run=Calls())
    library = Library()
    library.add_collection("Giriş testleri")
    panel = SchedulesPanel(root, Schedules(), library, system=agents)
    item = repeating()
    assert panel.save(item) and agents.installed(item)
    panel.select(item["id"])
    assert [panel.tree.item(node, "text") for node in panel.tree.get_children()] == ["◷  Giriş testleri"]
    assert panel.details.cget("text") == "Hafta içi 30 dakikada bir, 09:00–18:00\nHenüz çalışmadı."
    panel.toggle_pause(item["id"])
    assert not agents.plist_path(item["id"]).exists()
    assert panel.tree.item(panel.tree.get_children()[0], "text") == "⏸  Giriş testleri"
    assert "Duraklatıldı" in panel.details.cget("text")
    plan.save_last_run(item["id"], {"time": "2026-12-14T09:30:00", "ok": False, "summary": "1 hata", "report": None})
    panel.show_details()
    assert panel.details.cget("text").endswith("Son koşu: 14.12 09:30 ✕ 1 hata")
    panel.remove_collection("Giriş testleri")
    assert panel.schedules.items == [] and plan.last_run(item["id"]) is None


def test_a_schedule_that_cannot_be_installed_is_not_saved(root, settings, tmp_path, monkeypatch):
    from schedules_panel import SchedulesPanel, messagebox
    shown = []
    monkeypatch.setattr(messagebox, "showerror", lambda title, message, **kw: shown.append(message))
    panel = SchedulesPanel(root, Schedules(), Library(), system=plan.LaunchAgents(tmp_path, run=Calls(fail="bootstrap")))
    assert not panel.save(daily()) and panel.schedules.items == [] and shown == ["Zamanlama kurulamadı: denied"]
