"""The command line asks for the terms of use before it records or plays."""
import json
import sys

import pytest

import recorder
import terms


@pytest.fixture
def flow_file(tmp_path):
    file = tmp_path / "flow.json"
    file.write_text(json.dumps({"url": "https://a.test/", "viewport": {"width": 800, "height": 600},
                                "steps": [{"action": "click", "url": "https://a.test/", "selector": "#a"}]}))
    return file


@pytest.fixture
def runs(monkeypatch):
    calls = []
    monkeypatch.setattr(recorder, "run", lambda *args, **kwargs: calls.append(kwargs) or True)
    return calls


def main(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["recorder.py", *argv])
    recorder.main()


def test_play_needs_the_terms_accepted(monkeypatch, flow_file, runs, capsys):
    with pytest.raises(SystemExit):
        main(monkeypatch, "play", str(flow_file))
    assert "--accept-terms" in capsys.readouterr().err and runs == [] and not terms.accepted()


def test_accept_terms_records_them_once(monkeypatch, flow_file, runs):
    main(monkeypatch, "--accept-terms", "play", str(flow_file))
    assert terms.accepted() and len(runs) == 1
    main(monkeypatch, "play", str(flow_file))
    assert len(runs) == 2


def test_every_scenario_is_played_with_its_caption(monkeypatch, flow_file, runs):
    data = json.loads(flow_file.read_text(encoding="utf-8"))
    data["steps"][0] = {"action": "input", "url": "https://a.test/", "selector": "#a", "value": "{{ad}}"}
    data["testData"] = [{"ad": "Ada"}, {"ad": "Can"}]
    flow_file.write_text(json.dumps(data))
    main(monkeypatch, "--accept-terms", "play", str(flow_file))
    assert [call["caption"] for call in runs] == ["Senaryo 1/2", "Senaryo 2/2"]
    assert [call["data"]["steps"][0]["value"] for call in runs] == ["Ada", "Can"]


def test_errors_are_reported_in_english(monkeypatch, english, tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"url": "https://a.test/", "steps": [{"action": "click"}]}))
    with pytest.raises(SystemExit):
        main(monkeypatch, "--accept-terms", "play", str(bad))
    assert "Step 1 is invalid." in capsys.readouterr().err


def test_play_passes_speed_and_headless(monkeypatch, flow_file, runs):
    monkeypatch.setattr(terms, "accepted", lambda: True)
    main(monkeypatch, "play", str(flow_file))
    main(monkeypatch, "play", "--speed", "instant", "--headless", str(flow_file))
    assert [(call["speed"], call["headless"]) for call in runs] == [("normal", False), ("instant", True)]


def test_play_refuses_an_unknown_speed(monkeypatch, flow_file, runs):
    monkeypatch.setattr(terms, "accepted", lambda: True)
    with pytest.raises(SystemExit):
        main(monkeypatch, "play", "--speed", "slow", str(flow_file))
    assert runs == []
