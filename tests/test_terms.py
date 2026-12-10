"""The terms of use: their version, the acceptance record and the section for each language."""
import json

import terms
import theme


def test_accepting_records_the_version_and_time(settings):
    assert not terms.accepted()
    terms.accept()
    record = json.loads(settings.read_text(encoding="utf-8"))["termsAccepted"]
    assert record["version"] == terms.terms_version() and record["acceptedAt"].endswith("+00:00")
    assert terms.accepted()


def test_other_settings_are_kept():
    theme.save_setting("appearance", "dark")
    terms.accept()
    assert theme.read_setting("appearance") == "dark" and terms.accepted()


def test_a_new_version_asks_again(monkeypatch):
    terms.accept()
    monkeypatch.setattr(terms, "terms_version", lambda: 999)
    assert not terms.accepted()


def test_each_language_shows_only_its_own_section():
    turkish, english = terms.localized_text("tr"), terms.localized_text("en")
    header = terms.terms_text().partition("\n## ")[0].strip()
    assert turkish.startswith(header) and english.startswith(header)
    assert "## Türkçe" not in turkish and "## English" not in english
    assert turkish != english and len(turkish) < len(terms.terms_text())


def test_plain_text_has_no_markdown():
    text = terms.plain(terms.localized_text("en"))
    assert "**" not in text and not any(line.startswith("#") for line in text.splitlines())
