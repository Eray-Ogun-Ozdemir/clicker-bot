"""Collection reports (HTML and JUnit XML) and playing a collection from the command line."""
import json
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import pytest

import recorder
import report
import terms
from library import Library
from report import ReportJournal, TeeJournal, folder_name, write_report

STEPS = [{"action": "click", "url": "https://a.test/", "selector": "#a"}]


def a_run(record):
    record.playback("Giriş testleri koleksiyonu · 3 kayıt", ["Hız: Hızlı"], "10:15:00")
    record.round("Tur 1/1")
    record.item("giris")
    record.step(1, "Tıklama")
    record.result("passed", steps=1, seconds=2.5)
    record.item("sepet · Senaryo 1/2")
    record.step(1, "Tıklama")
    record.result("failed", step=1, seconds=1.0)


def test_a_report_shows_results_failures_and_screenshots(tmp_path):
    shot = tmp_path / "sepet-hata.png"
    shot.write_bytes(b"png")
    record = ReportJournal()
    a_run(record)
    record.failure('Beklenen: <b>"Merhaba"</b>\nGerçekte: "Selam"', shot)
    record.not_run(["sepet · Senaryo 2/2", "odeme"])
    page = write_report(record, "Giriş testleri", ["Giriş testleri: 3 kayıttan 1 tanesi geçti."], False, 3.5,
                        folder=tmp_path / "reports")
    assert page.parent.parent == tmp_path / "reports" / "Giriş testleri"
    text = page.read_text(encoding="utf-8")
    assert "&lt;b&gt;" in text and "<b>" not in text  # page text is escaped
    assert 'src="sepet-hata.png"' in text and (page.parent / "sepet-hata.png").read_bytes() == b"png"
    assert "1. adımda hata · 1 sn" in text and "Toplam süre: 3,5 sn." in text

    suites = ElementTree.parse(page.parent / "junit.xml").getroot()
    assert (suites.get("tests"), suites.get("failures"), suites.get("skipped")) == ("4", "1", "2")
    cases = suites.findall("testsuite/testcase")
    assert [case.get("name") for case in cases] == ["giris", "sepet · Senaryo 1/2", "sepet · Senaryo 2/2", "odeme"]
    failure = cases[1].find("failure")
    assert failure.get("message") == 'Beklenen: <b>"Merhaba"</b>' and "Gerçekte" in failure.text
    assert cases[0].find("system-out").text == "1. adım: Tıklama"
    assert cases[3].find("skipped") is not None


def test_old_reports_are_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "KEEP_REPORTS", 2)
    record = ReportJournal()
    a_run(record)
    pages = [write_report(record, "Giriş", ["x"], True, 1, folder=tmp_path, now=(2026, 12, 18, 9, minute, 0, 0, 0, 0))
             for minute in range(4)]
    assert sorted(path.name for path in (tmp_path / "Giriş").iterdir()) == [p.parent.name for p in pages[2:]]


def test_two_runs_in_one_second_keep_both_reports(tmp_path):
    record = ReportJournal()
    now = (2026, 12, 18, 9, 0, 0, 0, 0, 0)
    first = write_report(record, "Giriş", ["x"], True, 1, folder=tmp_path, now=now)
    second = write_report(record, "Giriş", ["x"], True, 1, folder=tmp_path, now=now)
    assert first != second and first.exists() and second.exists()


@pytest.mark.parametrize("name, folder", [("Giriş testleri", "Giriş testleri"), ('a/b:c*?"<>|', "a_b_c_"),
                                          ("..", "koleksiyon")])
def test_folder_names_are_safe(name, folder):
    assert folder_name(name) == folder


def test_tee_hands_every_call_on():
    first, second = ReportJournal(), ReportJournal()
    tee = TeeJournal(first, second)
    tee.item("giris")
    assert first.entries[0]["caption"] == second.entries[0]["caption"] == "giris"
    with pytest.raises(AttributeError):
        tee.write


# ---- the command line ----

@pytest.fixture
def collection(tmp_path):
    library = Library()
    library.add_collection("Giriş testleri")
    for name in ("giris", "sepet"):
        file = tmp_path / f"{name}.json"
        file.write_text(json.dumps({"url": "https://a.test/", "viewport": {"width": 800, "height": 600},
                                    "steps": STEPS}))
        library.add("Giriş testleri", file)
    terms.accept()
    return library


def play(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["recorder.py", "play-collection", *args])
    with pytest.raises(SystemExit) as exit_:
        recorder.main()
    return exit_.value.code


def test_a_collection_from_the_command_line(collection, monkeypatch, capsys, tmp_path, settings):
    played = []

    def run(path, *args, on_step=None, journal=None, **kwargs):
        played.append((path.stem, kwargs["speed"], kwargs["headless"], kwargs["console"]))
        on_step(1)
        journal.step(1, "Tıklama")
        if path.stem == "giris":
            raise ValueError("Hedef bulunamadı")
        return True
    monkeypatch.setattr(recorder, "run", run)
    assert play(monkeypatch, "giriş TESTLERİ", "--headless", "--speed", "instant") == 1
    assert played == [("giris", "instant", True, True), ("sepet", "instant", True, True)]  # a failure goes on
    out = capsys.readouterr().out
    assert "── " in out and "· Giriş testleri koleksiyonu · 2 kayıt\n    Hız: Beklemesiz · tarayıcı penceresi açılmadan" in out
    assert "▸ giris\n    1. adım: Tıklama\n    ✗ 1. adımda hata" in out and "        Hedef bulunamadı" in out
    assert "✗ Giriş testleri: 2 kayıttan 1 tanesi geçti, 1 tanesi hata verdi." in out
    page = Path(out.rsplit("Rapor: ", 1)[1].strip())
    assert page.parent.parent == settings.with_name("reports") / "Giriş testleri" and page.is_file()
    assert (page.parent / "junit.xml").is_file()


def test_report_dir_and_a_passing_run(collection, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(recorder, "run", lambda *args, **kwargs: True)
    assert play(monkeypatch, "Giriş testleri", "--report-dir", str(tmp_path / "ci"), "--repeat", "2") == 0
    out = capsys.readouterr().out
    assert "Tur 1/2\n▸ giris" in out and "✓ Giriş testleri: 2 turun hepsi geçti." in out
    junit = next((tmp_path / "ci" / "Giriş testleri").glob("*/junit.xml"))
    assert [suite.get("name") for suite in ElementTree.parse(junit).getroot()] == ["Tur 1/2", "Tur 2/2"]


def test_an_unknown_collection_is_refused(collection, monkeypatch, capsys):
    assert play(monkeypatch, "Yok") == 2
    assert "Yok adında bir koleksiyon yok." in capsys.readouterr().err
