"""The interface language: how it is chosen, and that every Turkish string has an English one."""
import ast
import string
from pathlib import Path

import pytest

import app
import i18n
import journal
import flow_file
import recorder
import schedule
import schedules_panel
import scoreboard
from i18n import t
from translations import EN

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ["app.py", "inspector.py", "recorder.py", "flow_file.py", "credentials.py", "playback.py", "repeat.py", "scoreboard.py", "journal.py", "logview.py", "report.py", "suite.py", "schedule.py", "schedules_panel.py", "sidebar.py", "library.py", "terms.py", "i18n.py"]


def source_strings():
    """Every literal passed to t(), plus the names translated through a variable."""
    found = set()
    for name in SOURCES:
        for node in ast.walk(ast.parse((ROOT / name).read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", None) in ("t", "tn") and node.args
                    and isinstance(node.args[0], ast.Constant)):
                found.add(node.args[0].value)
    return (found | set(flow_file.ACTION_LABELS.values()) | set(app.REPEAT_MODES.values())
            | {label for _, label in scoreboard.LEGEND.values()} | set(scoreboard.UNITS.values())
            | set(journal.STOP_REASONS.values()) | set(schedule.DAYS) | set(schedules_panel.KINDS.values()))


def fields(text):
    return sorted(field for _, field, _, _ in string.Formatter().parse(text) if field)


def test_every_string_has_an_english_translation():
    assert sorted(source_strings() - EN.keys()) == []


def test_translations_keep_their_placeholders():
    assert [key for key in EN if fields(key) != fields(EN[key])] == []


@pytest.mark.parametrize("system, expected", [("en", "en"), ("tr", "tr"), ("de", "tr"), (None, "tr")])
def test_without_a_choice_the_system_language_decides(monkeypatch, system, expected):
    monkeypatch.delenv("CLICKER_BOT_LANGUAGE")
    monkeypatch.setattr(i18n, "system_language", lambda: system)
    i18n.reset()
    assert i18n.language() == expected


def test_a_saved_choice_beats_the_system_and_the_variable_beats_both(monkeypatch, settings):
    monkeypatch.delenv("CLICKER_BOT_LANGUAGE")
    monkeypatch.setattr(i18n, "system_language", lambda: "tr")
    i18n.set_language("en")
    i18n.reset()
    assert i18n.language() == "en"
    monkeypatch.setenv("CLICKER_BOT_LANGUAGE", "tr")
    i18n.reset()
    assert i18n.language() == "tr"


def test_english_text(english):
    assert t("Kaydı başlat") == "Start recording"
    assert t("{index}/{total}. adım · {name}", index=1, total=2, name="x") == "Step 1/2 · x"
    assert t("Bu metin sözlükte yok") == "Bu metin sözlükte yok"  # falls back to Turkish
    assert recorder.overlay_text()["stop"] == "Stop"
    assert flow_file.step_label({"action": "close"}) == "Close tab"


def test_turkish_text_is_the_source():
    assert t("{count} adım kaydedildi: {file}", count=2, file="a.json") == "2 adım kaydedildi: a.json"
    assert flow_file.step_label({"action": "assert", "kind": "url"}) == "Adres doğrulaması"


def test_every_singular_has_its_counted_text():
    assert [key for key in EN if key.endswith("#1") and key[:-2] not in EN] == []


def test_english_uses_the_singular_for_one(english):
    assert [i18n.tn("{rounds} tur", n, rounds=n) for n in (1, 2)] == ["1 round", "2 rounds"]
    assert i18n.tn("tur", 1) == "round"


def test_turkish_has_one_text_for_every_count():
    assert [i18n.tn("{rounds} tur", n, rounds=n) for n in (1, 2)] == ["1 tur", "2 tur"]
