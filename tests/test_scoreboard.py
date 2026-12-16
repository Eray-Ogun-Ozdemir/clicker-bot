"""The last run's score in the main window: the counts, the ring and how a run feeds them."""
import json
import threading

import pytest

import app
import theme
from scoreboard import Score, Scoreboard


def test_what_has_not_run_is_counted_from_the_total():
    score = Score("giris.json", "round", 20)
    score.passed, score.failed = 15, 2
    assert score.parts() == [("passed", 15), ("failed", 2), ("waiting", 3)]
    forever = Score("giris.json", "round")
    forever.passed = 4
    assert forever.waiting == 0  # until stopped: nothing is left to run


def arcs(board):
    ring = board.ring
    return sorted((ring.type(item), ring.itemcget(item, "outline"))
                  for item in ring.find_all() if ring.type(item) in ("arc", "oval"))


def texts(board):
    return [board.ring.itemcget(item, "text") for item in board.ring.find_all() if board.ring.type(item) == "text"]


def test_the_ring_before_any_run(root):
    board = Scoreboard(root)
    assert arcs(board) == [("oval", theme.BORDER)] and texts(board) == ["–"]
    assert board.caption.cget("text") == "Henüz koşum yok"


def test_the_ring_shows_passed_failed_and_waiting(root):
    board = Scoreboard(root)
    score = Score("giris.json", "round", 20)
    score.passed, score.failed = 15, 2
    board.show(score)
    assert arcs(board) == sorted([("arc", theme.SUCCESS), ("arc", theme.RED), ("arc", theme.SLASH)])
    assert texts(board) == ["15/20", "tur geçti"]
    assert [board.rows[key][2].cget("text") for key in ("passed", "failed", "waiting")] == ["15", "2", "3"]


def test_a_single_colour_is_a_full_circle(root):
    board = Scoreboard(root)
    score = Score("giris.json", "run", 1)
    score.passed = 1
    board.show(score)
    assert arcs(board) == [("oval", theme.SUCCESS)] and texts(board) == ["1/1", "koşum geçti"]


def test_the_ring_follows_a_palette_change(root):
    board = Scoreboard(root)
    score = Score("giris.json", "scenario", 2)
    score.failed = 2
    board.show(score)
    theme.use_palette(True)
    try:
        board.paint()
        assert arcs(board) == [("oval", theme.DARK["RED"])] and board.ring.cget("bg") == theme.DARK["BG"]
    finally:
        theme.use_palette(False)


# ---- fed by a run ----

@pytest.fixture
def window(root, monkeypatch, tmp_path):
    monkeypatch.setattr(app.messagebox, "showerror", lambda *args, **kwargs: None)
    main = app.MainWindow(root)
    main.file = tmp_path / "giris.json"
    main.file.write_text(json.dumps({"url": "https://a.test/", "viewport": {"width": 800, "height": 600},
                                     "steps": [{"action": "input", "url": "https://a.test/", "selector": "#a",
                                                "value": "{{ad}}"}],
                                     "testData": [{"ad": "Ada"}, {"ad": "Can"}, {"ad": "Efe"}]}))
    return main


def play(window, monkeypatch, outcomes):
    """Play with fake runs that pass (True), fail (False) or are stopped (None) in turn; return the scores shown."""
    shown, outcomes = [], iter(outcomes)
    monkeypatch.setattr(window.scoreboard, "show", lambda score: shown.append(
        (score.passed, score.failed, score.waiting)))

    def run(*args, control=None, on_step=None, **kwargs):
        outcome = next(outcomes)
        control.stop()
        if outcome is False:
            raise ValueError("Hedef bulunamadı")
        if outcome is None:
            window.user_stop.set()
        return bool(outcome)
    monkeypatch.setattr(app, "run", run)
    before = set(threading.enumerate())
    window.start(False, window.file)
    for thread in threading.enumerate():
        if thread not in before:
            thread.join(10)
    window.apply_events()
    return shown


def test_scenarios_are_scored_one_by_one(window, monkeypatch):
    assert play(window, monkeypatch, [True, False, True]) == [(0, 0, 3), (1, 0, 2), (1, 1, 1), (2, 1, 0)]


def test_a_stop_leaves_the_rest_not_run(window, monkeypatch):
    assert play(window, monkeypatch, [True, None]) == [(0, 0, 3), (1, 0, 2)]


def test_rounds_are_scored_once_each(window, monkeypatch):
    window.set_repeat("count", 2, 0)
    shown = play(window, monkeypatch, [False, False, True, True, True, True])
    assert shown[-1] == (1, 1, 0)  # round 1 failed twice but counts once; round 2 passed


def test_a_single_run_without_test_data(window, monkeypatch):
    data = json.loads(window.file.read_text(encoding="utf-8"))
    del data["testData"]
    data["steps"][0]["value"] = "Ada"
    window.file.write_text(json.dumps(data))
    assert play(window, monkeypatch, [False]) == [(0, 0, 1), (0, 1, 0)]
