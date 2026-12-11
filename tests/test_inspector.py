"""The recording inspector: the step table, editing steps and their tabs, without a browser."""
import gc
import json
import tkinter as tk
from tkinter import simpledialog

import pytest

import inspector
from inspector import RecordingInspector, StepDialog

URL = "https://a.test/"


@pytest.fixture
def root():
    try:
        window = tk.Tk()
    except tk.TclError as exc:  # no display
        pytest.skip(f"Tk is not available: {exc}")
    window.withdraw()
    yield window
    window.destroy()
    # Free the Tk objects here, on the main thread. Left to a later garbage collection, they can be
    # freed on a browser test's background thread, and Tcl aborts the whole process for that.
    gc.collect()


@pytest.fixture
def answer(monkeypatch):
    """answer(fill) makes the next dialogs call fill(dialog) and then press Kaydet, without showing them."""
    def install(fill):
        def wait_window(dialog, window=None):
            fill(dialog)
            dialog.ok()
        monkeypatch.setattr(simpledialog.Dialog, "wait_window", wait_window)
    return install


@pytest.fixture
def open_flow(root, tmp_path):
    def make(steps, **fields):
        file = tmp_path / "flow.json"
        data = {"url": URL, "viewport": {"width": 1280, "height": 800}, "steps": steps, **fields}
        file.write_text(json.dumps(data))
        window = RecordingInspector(root, file, json.loads(file.read_text(encoding="utf-8")), replay=lambda *a: None)
        root.update_idletasks()
        return window
    return make


def rows(window):
    return [window.table.item(item, "values")[1:] for item in window.table.get_children()]


def select(window, number):
    window.table.selection_set(str(number))
    window.table.focus(str(number))


def replace(entry, text):
    entry.delete(0, "end")
    entry.insert(0, text)


TAB_FLOW = [{"action": "click", "url": URL, "selector": "#open"},
            {"action": "input", "url": URL + "second", "selector": "#name", "value": "Ada", "tab": 2},
            {"action": "press", "url": URL + "second", "selector": "", "key": "Tab", "tab": 2}]


def test_the_table_shows_actions_targets_and_tabs(open_flow):
    window = open_flow(TAB_FLOW)
    assert rows(window) == [("Tıklama", "#open", ""), ("Yazı", "Sekme 2 · #name", "Ada"),
                            ("Tuşa basma", "Sekme 2 · Sayfa", "Tab")]


def test_the_table_in_english(english, open_flow):
    window = open_flow(TAB_FLOW + [{"action": "assert", "kind": "url", "url": URL, "selector": "",
                                    "expected": URL + "ok"}])
    assert rows(window)[1:] == [("Type text", "Tab 2 · #name", "Ada"), ("Key press", "Tab 2 · Page", "Tab"),
                                ("Check", "Page address", f"Starts with: {URL}ok")]


def test_editing_a_step(open_flow, answer):
    window = open_flow(TAB_FLOW)
    select(window, 1)
    answer(lambda dialog: replace(dialog.selector, "#ac"))
    window.edit_step()
    assert window.steps[0] == {"action": "click", "url": URL, "selector": "#ac"} and window.dirty


def test_moving_and_deleting_steps(open_flow):
    window = open_flow(TAB_FLOW)
    select(window, 3)
    window.move_step(-1)
    assert [s["action"] for s in window.steps] == ["click", "press", "input"]
    window.delete_step()  # the selection moved with the step
    assert [s["action"] for s in window.steps] == ["click", "input"]


@pytest.mark.parametrize("typed, tab", [("3", 3), ("1", None)])
def test_the_tab_can_be_changed(root, answer, typed, tab):
    answer(lambda dialog: replace(dialog.tab, typed))
    result = StepDialog(root, TAB_FLOW[1], tabs=True).result
    assert result.get("tab") == tab and ("tab" in result) == (tab is not None)


def test_a_wrong_tab_is_refused(root, answer):
    seen = {}

    def fill(dialog):
        replace(dialog.tab, "0")
        seen["dialog"] = dialog

    answer(fill)
    assert StepDialog(root, TAB_FLOW[1], tabs=True).result is None
    assert seen["dialog"].error.cget("text") == "⚠  Sekme 1 veya daha büyük bir tam sayı olmalı."


def test_one_tab_flows_have_no_tab_field(root, answer):
    seen = {}
    answer(lambda dialog: seen.setdefault("tab", dialog.tab))
    StepDialog(root, TAB_FLOW[0])
    assert seen["tab"] is None


def test_a_new_step_starts_in_its_neighbours_tab(open_flow, answer):
    window = open_flow(TAB_FLOW)
    select(window, 3)
    answer(lambda dialog: replace(dialog.selector, "#go"))
    window.add_step("click")
    assert window.steps[3] == {"action": "click", "url": URL + "second", "selector": "#go", "tab": 2}


def test_adding_a_close_tab_step(open_flow, answer):
    window = open_flow(TAB_FLOW)
    select(window, 1)
    seen = {}
    answer(lambda dialog: seen.update(selector=dialog.selector, tab=dialog.tab.get()))
    window.add_step("close")
    assert seen == {"selector": None, "tab": "2"}
    assert window.steps[1] == {"action": "close", "url": URL + "second", "selector": "", "tab": 2}
    assert rows(window)[1] == ("Sekmeyi kapat", "Sekme 2", "")


def test_the_first_tab_cannot_be_closed(root, answer):
    seen = {}

    def fill(dialog):
        replace(dialog.tab, "1")
        seen["dialog"] = dialog

    answer(fill)
    step = {"action": "close", "url": URL, "selector": "", "tab": 2}
    assert StepDialog(root, step).result is None
    assert "İlk sekme kapatılamaz" in seen["dialog"].error.cget("text")


def test_the_add_step_menu_lists_every_kind(open_flow):
    window = open_flow(TAB_FLOW)
    menu = window.add_menu
    labels = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) == "command"]
    assert labels == [inspector.add_label(kind) for kind in
                      (*inspector.ADD_BASICS, *inspector.ADD_INTERACTIONS, *inspector.ADD_CHECKS)]
    assert len(labels) == 16


FRAGILE = "html > body:nth-of-type(1) > div:nth-of-type(2) > button:nth-of-type(1)"


def test_fragile_selectors_stand_out(open_flow):
    window = open_flow([{"action": "click", "url": URL, "selector": FRAGILE},
                        {"action": "click", "url": URL, "selector": 'role=button[name="Gönder"i]',
                         "fallbacks": ["button[id=g]", FRAGILE]}])
    assert rows(window)[0][1] == "⚠ " + FRAGILE
    assert rows(window)[1][1] == 'role=button[name="Gönder"i]'
    select(window, 1)
    window.render_detail()
    assert "Konuma bağlı seçici" in window.detail_label.cget("text")
    select(window, 2)
    window.render_detail()
    assert window.detail_label.cget("text").endswith("Bulunamazsa 2 yedek seçici denenir.")


def test_editing_the_selector_drops_its_fallbacks(root, answer):
    step = {"action": "hover", "url": URL, "selector": "#a", "fallbacks": ["#b"]}
    answer(lambda dialog: replace(dialog.selector, "#c"))
    assert StepDialog(root, step).result == {"action": "hover", "url": URL, "selector": "#c"}
    answer(lambda dialog: None)  # saved unchanged: the fallbacks stay
    assert StepDialog(root, step).result == step
