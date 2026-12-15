"""The recording inspector: the step table, editing steps and their tabs, without a browser."""
import json
from tkinter import simpledialog

import pytest

import inspector
from inspector import RecordingInspector, StepDialog

URL = "https://a.test/"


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


def test_a_moved_step_takes_the_page_of_its_new_place(open_flow):
    window = open_flow([{"action": "click", "url": URL, "selector": "#giris"},
                        {"action": "click", "url": URL + "liste", "selector": "#sepet", "tab": 2},
                        {"action": "password", "url": URL + "liste", "selector": "#parola", "credential": "r",
                         "tab": 2}])
    select(window, 3)
    window.move_step(-1)
    window.move_step(-1)
    assert window.steps[0] == {"action": "password", "url": URL, "selector": "#parola", "credential": "r"}
    assert window.steps[2] == {"action": "click", "url": URL + "liste", "selector": "#sepet", "tab": 2}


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
    assert len(labels) == 17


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


class FakeStore:
    """The device's password store, in memory."""

    def __init__(self, fail=False):
        self.passwords, self.fail = {}, fail

    def set_password(self, service, account, password):
        if self.fail:
            raise OSError("Anahtar Zinciri kilitli")
        self.passwords[service, account] = password

    def get_password(self, service, account):
        return self.passwords.get((service, account))

    def has_password(self, service, account):
        return (service, account) in self.passwords

    def delete_password(self, service, account):
        return self.passwords.pop((service, account), None) is not None


@pytest.fixture
def store(monkeypatch):
    fake = FakeStore()
    monkeypatch.setattr(inspector.credentials, "credential_store", lambda: fake)
    return fake


def fill_password(selector, password):
    def fill(dialog):
        replace(dialog.selector, selector)
        if password is not None:
            dialog.password.insert(0, password)
    return fill


def test_adding_a_password_step_keeps_the_password_out_of_the_file(open_flow, answer, store, tmp_path):
    window = open_flow([{"action": "click", "url": URL + "login", "selector": "#giris"}])
    answer(fill_password("#parola", "çok gizli"))
    window.add_step("password")
    step = window.steps[1]
    assert step == {"action": "password", "url": URL + "login", "selector": "#parola",
                    "credential": step["credential"]}
    assert store.passwords == {("Clicker Bot https://a.test", step["credential"]): "çok gizli"}
    assert rows(window)[1] == ("Parola", "#parola", "Cihazda saklanan parola")
    assert window.forget_holder.winfo_manager() == "pack" and not window.enter_holder.winfo_manager()
    window.data["manual"] = True
    window.save()
    assert "çok gizli" not in (tmp_path / "flow.json").read_text(encoding="utf-8")


def test_a_second_password_step_on_the_site_reuses_the_stored_password(open_flow, answer, store):
    window = open_flow([{"action": "click", "url": URL, "selector": "#giris"}])
    answer(fill_password("#parola", "gizli"))
    window.add_step("password")
    asked = {}
    answer(lambda dialog: asked.setdefault("password", dialog.password) or replace(dialog.selector, "#tekrar"))
    window.add_step("password")
    assert asked["password"] is None
    assert window.steps[1]["credential"] == window.steps[2]["credential"] and len(store.passwords) == 1


def test_an_empty_password_is_refused(open_flow, answer, store):
    window = open_flow([{"action": "click", "url": URL, "selector": "#giris"}])
    seen = {}
    answer(lambda dialog: seen.setdefault("dialog", dialog) and fill_password("#parola", None)(dialog))
    window.add_step("password")
    assert len(window.steps) == 1 and not store.passwords
    assert "Parola boş bırakılamaz" in seen["dialog"].error.cget("text")


def test_a_password_step_needs_https(open_flow, answer, store):
    window = open_flow([{"action": "click", "url": "http://a.test/", "selector": "#giris"}])
    answer(lambda dialog: pytest.fail("no dialog without HTTPS"))
    window.add_step("password")
    assert len(window.steps) == 1 and "HTTPS" in window.detail.get()


def test_no_step_without_a_stored_password(open_flow, answer, monkeypatch):
    monkeypatch.setattr(inspector.credentials, "credential_store", lambda: FakeStore(fail=True))
    monkeypatch.setattr(inspector.messagebox, "showerror", lambda *a, **kw: None)
    window = open_flow([{"action": "click", "url": URL, "selector": "#giris"}])
    answer(fill_password("#parola", "gizli"))
    window.add_step("password")
    assert len(window.steps) == 1 and not window.dirty


def test_playback_fills_the_added_password(open_flow, answer, store, monkeypatch):
    from playwright.sync_api import sync_playwright
    import playback
    window = open_flow([{"action": "click", "url": URL, "selector": "#giris"}])
    answer(fill_password("#parola", "gizli"))
    window.add_step("password")
    monkeypatch.setattr(playback, "credential_store", lambda: store)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        page = browser.new_page()
        page.route("https://a.test/**", lambda route: route.fulfill(
            content_type="text/html", body='<input id="parola" type="password">'))
        page.goto(URL)
        playback.perform(page, window.steps[1], 3000)
        assert page.input_value("#parola") == "gizli"
        browser.close()


def test_a_password_step_starts_on_the_selected_password_field(open_flow, answer, store):
    window = open_flow([{"action": "click", "url": URL + "login", "selector": "input[data-test=password]"},
                        {"action": "click", "url": URL + "login", "selector": "#giris"}])
    select(window, 1)
    seen = {}

    def fill(dialog):
        seen["selector"] = dialog.selector.get()
        dialog.password.insert(0, "gizli")

    answer(fill)
    window.add_step("password")
    assert seen["selector"] == "input[data-test=password]"
    assert window.steps[1]["url"] == URL + "login"


@pytest.mark.parametrize("other", ["https://b.test/", "http://a.test/"])
def test_a_password_step_stays_on_its_site_when_moved(open_flow, other):
    window = open_flow([{"action": "click", "url": other, "selector": "#baska"},
                        {"action": "password", "url": URL + "login", "selector": "#parola", "credential": "r"},
                        {"action": "click", "url": URL + "liste", "selector": "#sepet"}])
    select(window, 2)
    window.move_step(-1)
    assert window.steps[0]["url"] == URL + "login"  # the password is stored for this site only
    assert "başka bir siteye" in window.detail.get()
    window.move_step(1)
    window.move_step(1)
    assert window.steps[2]["url"] == URL + "liste"  # the same site: it takes its new page


DRAG_FLOW = [{"action": "click", "url": URL, "selector": "#a"},
             {"action": "click", "url": URL, "selector": "#b"},
             {"action": "click", "url": URL + "iki", "selector": "#c"},
             {"action": "click", "url": URL + "iki", "selector": "#d"}]


class Pointer:
    def __init__(self, y):
        self.y = y


def middle(window, number):
    top, height = window.table.bbox(str(number))[1::2]
    return top + height // 2


def drag(window, number, y, check=None):
    """Press on row number, move to height y in steps, then release."""
    start = middle(window, number)
    window.drag_start(Pointer(start))
    for point in range(start, y, 3 if y > start else -3):
        window.drag_motion(Pointer(point))
    window.drag_motion(Pointer(y))
    if check:
        check()
    window.drag_end(Pointer(y))


def selectors(window):
    return [step["selector"] for step in window.steps]


@pytest.fixture
def drag_flow(open_flow):
    window = open_flow([dict(step) for step in DRAG_FLOW])
    window.update()
    return window


def test_dragging_a_step_down_several_rows(drag_flow):
    window = drag_flow
    shown = []
    top, height = window.table.bbox("4")[1::2]
    drag(window, 1, top + 3, check=lambda: shown.append(window.drop_line.winfo_manager()))
    assert shown == ["place"] and not window.drop_line.winfo_manager()  # the line shows only while dragging
    assert selectors(window) == ["#b", "#c", "#a", "#d"]
    assert window.steps[2]["url"] == URL + "iki"  # it takes the page of its new place
    assert window.selected_index() == 2 and window.dirty


def test_dragging_to_the_first_and_the_last_place(drag_flow):
    window = drag_flow
    drag(window, 3, 1)  # over the heading
    assert selectors(window) == ["#c", "#a", "#b", "#d"]
    drag(window, 1, window.table.winfo_height() - 20)  # below the last row
    assert selectors(window) == ["#a", "#b", "#d", "#c"]
    assert window.selected_index() == 3


def test_a_click_or_a_drop_in_place_moves_nothing(drag_flow):
    window = drag_flow
    window.drag_start(Pointer(middle(window, 2)))
    window.drag_end(Pointer(middle(window, 2) + 2))  # a click that moved a little
    drag(window, 2, middle(window, 2) + 4)  # dropped onto its own place
    assert selectors(window) == ["#a", "#b", "#c", "#d"] and not window.dirty


def test_dragging_is_off_while_busy(drag_flow):
    window = drag_flow
    window.set_busy(True)
    drag(window, 1, middle(window, 4))
    assert selectors(window) == ["#a", "#b", "#c", "#d"]


def test_escape_cancels_a_drag(drag_flow):
    window = drag_flow
    window.drag_start(Pointer(middle(window, 1)))
    window.drag_motion(Pointer(middle(window, 4)))
    window.drag_cancel()
    window.drag_end(Pointer(middle(window, 4)))
    assert selectors(window) == ["#a", "#b", "#c", "#d"] and not window.drop_line.winfo_manager()


def test_dragging_with_the_mouse(drag_flow):
    """The same drag through Tk's own mouse events, so the bindings are covered too."""
    window, table = drag_flow, drag_flow.table
    start, end = middle(window, 1), table.bbox("4")[1] + 2
    table.event_generate("<ButtonPress-1>", x=50, y=start)
    for y in range(start, end, 4):
        table.event_generate("<B1-Motion>", x=50, y=y, state=0x100)
    table.event_generate("<ButtonRelease-1>", x=50, y=end, state=0x100)
    window.update()
    assert selectors(window) == ["#b", "#c", "#a", "#d"]


def test_a_drop_on_the_heading_of_a_scrolled_table(open_flow):
    window = open_flow([{"action": "click", "url": URL, "selector": f"#s{n}"} for n in range(40)])
    window.update()
    window.table.yview_moveto(1)
    window.update()
    first_shown = next(int(row) - 1 for row in window.table.get_children() if window.table.bbox(row))
    assert first_shown > 0  # the first step is scrolled out of sight
    assert window.drop_slot(1) == first_shown  # before the top row in sight, not at the end
