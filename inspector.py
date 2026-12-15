import os
import subprocess
import sys
import tkinter as tk
import uuid
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import theme
from i18n import t
from sidebar import ask_collection_name
import credentials
from credentials import (credential_service, delete_credentials, missing_credentials, origin_of,
                         save_credentials, stored_credentials)
from flow_file import (ACTION_LABELS, CLICK_COORDINATES, DEFAULT_TIMEOUT, MAX_HOLD, MAX_TIMEOUT, PAGE_ACTIONS,
                       format_seconds, fragile_selector, overwrite_recording, save_recording, step_label, step_tab,
                       step_variables, valid_timeout)


def parse_seconds(text, limit=MAX_TIMEOUT):
    """Read a duration typed as "5", "2.5" or "2,5"; None when it is not between 0 and the limit."""
    try:
        value = float(text.strip().replace(",", "."))
    except ValueError:
        return None
    value = int(value) if value.is_integer() else value
    return value if valid_timeout(value) and value <= limit else None


def parse_tab(text):
    """Read a tab number such as "2"; None when it is not a whole number from 1 up."""
    try:
        value = int(text.strip())
    except ValueError:
        return None
    return value if value >= 1 else None


def parse_pixels(text):
    """Read a whole number of pixels such as "600" or "-300"; None when it is not one or is zero."""
    try:
        value = int(text.strip())
    except ValueError:
        return None
    return value or None


# What "Adım ekle" offers, in menu order: interactions, then waits and checks.
ADD_BASICS = ("click", "input", "password", "keydown", "select")
ADD_INTERACTIONS = ("scroll", "hover", "hold", "dblclick", "rightclick", "press", "drag", "close")
ADD_CHECKS = ("wait", "sleep", "text", "url")
def add_label(kind):
    """The name of an "Adım ekle" menu entry."""
    extra = {"keydown": "Enter tuşu", "text": "Metin doğrulaması", "url": "Adres doğrulaması"}
    return t(extra[kind]) if kind in extra else step_label({"action": kind})


def same_site(url, other):
    """Whether a password stored for url's site also serves other: both HTTPS, on the same origin."""
    try:
        return origin_of(url) == origin_of(other)
    except ValueError:  # not HTTPS
        return False


def step_title(step):
    return step_label(step) if step["action"] == "assert" else t("{name} adımı", name=step_label(step))


def field_label(master, text, first=False):
    tk.Label(master, text=text, bg=theme.BG, fg=theme.INK,
             font=theme.font(12, True)).pack(anchor="w", pady=(0 if first else 14, 6))


def hint(master, text):
    tk.Label(master, text=text, bg=theme.BG, fg=theme.MUTED, font=theme.font(11),
             justify="left").pack(anchor="w", pady=(6, 0))


class StepDialog(simpledialog.Dialog):
    def __init__(self, parent, step, title=None, tabs=False, ask_password=False):
        """tabs: the flow uses more than one browser tab, so the step's tab can be changed.
        ask_password: a new password step whose password is not on this device yet; the dialog asks for it
        and leaves it in self.password_value, never in the step."""
        self.step = step
        self.ask_password = ask_password
        self.password_value = None
        self.show_tab = (tabs or step_tab(step) > 1 or step["action"] == "close") and step["action"] != "sleep"
        super().__init__(parent, title=title or t("Adımı düzenle"))

    def entry(self, master, label, value, first=False, mono=False, width=58):
        field_label(master, label, first)
        holder, widget = theme.entry(master, value, width=width)
        if mono:
            widget.configure(font=theme.mono(12))
        holder.pack(fill="x" if width > 20 else None, anchor="w")
        return widget

    def body(self, master):
        self.configure(bg=theme.BG)
        master.configure(bg=theme.BG, padx=10, pady=6)
        master.pack_configure(fill="both", expand=True)
        tk.Label(master, text=step_title(self.step), bg=theme.BG, fg=theme.INK,
                 font=theme.font(17, True)).pack(anchor="w")
        theme.divider(master, pady=(10, 14))
        step, action = self.step, self.step["action"]
        self.selector = self.value = self.timeout = self.expected = None
        self.amount = self.duration = self.key = self.to = self.seconds = self.values = self.tab = None
        self.password = None
        url_check = action == "assert" and step["kind"] == "url"
        if not url_check and action not in ("sleep", "close"):  # these act on a page, a tab or the clock
            label = t("Hedef (selector) · boş bırakılırsa sayfa") if action in PAGE_ACTIONS else t("Hedef (selector)")
            self.selector = self.entry(master, label, step["selector"], first=True, mono=True)
        if action == "assert":
            self.expected = self.entry(
                master, t("Sayfa adresi şununla başlamalı") if url_check else t("Hedefin içermesi gereken metin"),
                step["expected"], first=url_check, mono=url_check)
            hint(master, t("Oynatma, sonuç tutana kadar en fazla adım zaman aşımı kadar bekler."))
        elif action == "wait":
            self.timeout = self.entry(master, t("Hedef görünene kadar en fazla (sn)"),
                                      format_seconds(step["timeout"]), width=8)
        elif action == "sleep":
            self.seconds = self.entry(master, t("Beklenecek süre (sn, en fazla {limit})", limit=MAX_TIMEOUT),
                                      format_seconds(step["seconds"]), first=True, width=8)
            hint(master, t("Oynatma, sayfaya bakmadan bu süre kadar durur. Durdur ile hemen bitirilebilir."))
        elif action == "scroll":
            self.amount = self.entry(master, t("Hedef boşsa kaydırma miktarı (px)"), str(step.get("amount", "")), width=8)
            hint(master, t("Hedef doluysa sayfa o öğe görünene kadar kaydırılır.\n"
                           "Hedef boşsa sayfa bu kadar kaydırılır: aşağı için artı, yukarı için eksi."))
        elif action == "hold":
            self.duration = self.entry(master, t("Basılı tutma süresi (sn, en fazla {limit})", limit=MAX_HOLD),
                                       format_seconds(step["duration"]), width=8)
        elif action == "press":
            self.key = self.entry(master, t("Tuş"), step["key"], mono=True, width=24)
            hint(master, t("Örnek: Tab, Escape, ArrowDown, Backspace, Control+A, Meta+C.\n"
                           "Hedef boşsa tuş sayfaya, doluysa o öğeye gönderilir."))
        elif action == "drag":
            self.to = self.entry(master, t("Bırakılacak yer (selector)"), step["to"], mono=True)
        elif action == "select":
            self.values = self.entry(master, t("Seçilecek seçenek (value)"), ", ".join(step["values"]), mono=True)
            hint(master, t("Seçeneğin görünen adı değil, value değeri. Birden fazlaysa virgülle ayır."))
        elif action == "input":
            field_label(master, t("Girilecek değer"))
            outer, inner = theme.bordered(master)
            outer.pack(fill="x")
            self.value = tk.Text(inner, width=56, height=4, relief="flat", bg=theme.BG, fg=theme.INK,
                                 insertbackground=theme.INK, highlightthickness=0, font=theme.font(13),
                                 padx=10, pady=8, wrap="word")
            self.value.insert("1.0", step.get("value", ""))
            self.value.pack(fill="x")
            self.value.bind("<FocusIn>", lambda _: outer.configure(bg=theme.RED))
            self.value.bind("<FocusOut>", lambda _: outer.configure(bg=theme.FIELD_BORDER))
            hint(master, t("Her test senaryosunda farklı olacaksa {{kullanici}} gibi bir değişken yaz;\n"
                           "değerlerini Test verisi penceresinden girersin."))
        elif action == "password" and self.ask_password:
            field_label(master, t("Parola"))
            holder, self.password = theme.entry(master, show="•", width=40)
            holder.pack(fill="x")
            hint(master, t("Parola yalnızca bu cihazda saklanır, kayıt dosyasına yazılmaz."))
        elif action == "password":
            hint(master, t("Parolanın kendisi bu cihazda saklanır, kayıt dosyasında yer almaz."))
        if self.show_tab:
            self.tab = self.entry(master, t("Sekme"), str(step_tab(step)), first=action == "close", width=8)
            hint(master, t("1, kaydın başladığı sekmedir. Adımların açtığı sekmeler ve açılır pencereler\n"
                           "açıldıkları sırayla 2, 3… diye sayılır."))
        self.error = tk.Label(master, bg=theme.BG, fg=theme.RED, font=theme.font(12), anchor="w")
        # Start where something is still missing: new checks and key presses come with a target filled in.
        missing = [f for f in (self.expected, self.key, self.to, self.values) if f is not None and not f.get()]
        return missing[0] if missing else self.fields[0]

    @property
    def fields(self):
        return [f for f in (self.selector, self.password, self.timeout, self.seconds, self.expected, self.amount,
                            self.duration, self.key, self.to, self.values, self.tab) if f is not None]

    def buttonbox(self):
        box = tk.Frame(self, bg=theme.BG, padx=20, pady=16)
        box.pack(fill="x")
        save, _ = theme.button(box, t("Kaydet"), self.ok, "Primary", "Medium.")
        save.pack(side="right")
        cancel, _ = theme.button(box, t("İptal"), self.cancel, "Outline", "Medium.")
        cancel.pack(side="right", padx=(0, 8))
        for field in self.fields:
            field.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def validate(self):
        page_level = self.step["action"] in PAGE_ACTIONS
        selector = self.selector.get().strip() if self.selector is not None else None
        if self.selector is not None and not selector and not page_level:
            return self.reject(t("Hedef boş bırakılamaz."), self.selector)
        for field, message in ((self.expected, t("Beklenen değer boş bırakılamaz.")),
                               (self.key, t("Basılacak tuşu yaz.")),
                               (self.to, t("Bırakılacak yeri yaz.")),
                               (self.values, t("Seçilecek seçeneğin value değerini yaz.")),
                               (self.password, t("Parola boş bırakılamaz."))):
            if field is not None and not (field.get() if field is self.password else field.get().strip()):
                return self.reject(message, field)
        for field in (self.timeout, self.seconds):
            if field is not None and parse_seconds(field.get()) is None:
                return self.reject(t("Süre 0 ile {limit} sn arasında bir sayı olmalı.", limit=MAX_TIMEOUT), field)
        if self.duration is not None and parse_seconds(self.duration.get(), MAX_HOLD) is None:
            return self.reject(t("Süre 0 ile {limit} sn arasında bir sayı olmalı.", limit=MAX_HOLD), self.duration)
        if self.amount is not None and not selector and parse_pixels(self.amount.get()) is None:
            return self.reject(t("Hedef yoksa sıfırdan farklı bir piksel miktarı yaz (ör. 600 veya -300)."),
                               self.amount)
        if self.tab is not None and parse_tab(self.tab.get()) is None:
            return self.reject(t("Sekme 1 veya daha büyük bir tam sayı olmalı."), self.tab)
        if self.step["action"] == "close" and parse_tab(self.tab.get()) == 1:
            return self.reject(t("İlk sekme kapatılamaz; kapatınca oynatma biter. 2 veya daha büyük bir sekme yaz."),
                               self.tab)
        return True

    def reject(self, message, field):
        self.error.configure(text=f"⚠  {message}")
        self.error.pack(anchor="w", fill="x", pady=(10, 0))
        field.focus_set()
        return False

    def apply(self):
        self.result = dict(self.step)
        if self.password is not None:
            self.password_value = self.password.get()
        if self.selector is not None:
            selector = self.selector.get().strip()
            if selector != self.step["selector"]:
                # The fallbacks, page coordinates and click offset belong to the old target.
                for key in ("fallbacks", *CLICK_COORDINATES, "position"):
                    self.result.pop(key, None)
            self.result["selector"] = selector
        for name, field in (("expected", self.expected), ("key", self.key), ("to", self.to)):
            if field is not None:
                self.result[name] = field.get().strip()
        if self.value is not None:
            self.result["value"] = self.value.get("1.0", "end-1c")
        if self.values is not None:
            self.result["values"] = [v.strip() for v in self.values.get().split(",") if v.strip()]
        if self.timeout is not None:
            self.result["timeout"] = parse_seconds(self.timeout.get())
        if self.seconds is not None:
            self.result["seconds"] = parse_seconds(self.seconds.get())
        if self.duration is not None:
            self.result["duration"] = parse_seconds(self.duration.get(), MAX_HOLD)
        if self.tab is not None:
            tab = parse_tab(self.tab.get())
            if tab == 1:
                self.result.pop("tab", None)  # the first tab is the default
            else:
                self.result["tab"] = tab
        if self.amount is not None:
            amount = parse_pixels(self.amount.get())
            if amount is None:
                self.result.pop("amount", None)  # the step scrolls to its target instead
            else:
                self.result["amount"] = amount


MAX_CASES = 20
GRID_WIDTH = 720  # beyond this the scenarios scroll sideways


class TestDataDialog(simpledialog.Dialog):
    """Edit the test data: one row per variable, one column per test scenario."""

    def __init__(self, parent, names, rows):
        self.names = names
        self.rows = [dict(row) for row in rows] or [{}]  # one dict per scenario, as saved
        super().__init__(parent, title=t("Test verisi"))

    def body(self, master):
        self.configure(bg=theme.BG)
        master.configure(bg=theme.BG, padx=10, pady=6)
        master.pack_configure(fill="both", expand=True)
        tk.Label(master, text=t("Test verisi"), bg=theme.BG, fg=theme.INK, font=theme.font(17, True)).pack(anchor="w")
        theme.divider(master, pady=(10, 12))
        hint(master, t("Her sütun bir test senaryosu, her satır akıştaki bir {{değişken}}. Oynatma, akışı her\n"
                       "senaryo için sırayla baştan çalıştırır. Değerler kayıt dosyasında düz metin olarak\n"
                       "saklanır; gerçek parola yazma."))
        # The grid sits on a canvas so that many scenarios scroll sideways instead of widening the window.
        holder = tk.Frame(master, bg=theme.BG)
        holder.pack(fill="x", pady=(14, 0))
        self.canvas = tk.Canvas(holder, bg=theme.BG, highlightthickness=0, height=1)
        self.canvas.pack(fill="x")
        self.scroll = ttk.Scrollbar(holder, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=self.scroll.set)
        self.grid_frame = tk.Frame(self.canvas, bg=theme.BG)
        self.canvas.create_window(0, 0, window=self.grid_frame, anchor="nw")
        actions = tk.Frame(master, bg=theme.BG)
        actions.pack(fill="x", pady=(10, 0))
        holder, self.add_button = theme.button(actions, t("Senaryo ekle"), self.add_case, "Outline", "Small.")
        holder.pack(side="left")
        self.error = tk.Label(master, bg=theme.BG, fg=theme.RED, font=theme.font(12), anchor="w")
        self.cells = []
        self.render()
        return self.cells[0][0]

    def collect(self):
        """Read what is typed into the grid back into self.rows (one dict per scenario)."""
        self.rows = [{name: cell.get() for name, cell in zip(self.names, cells)} for cells in self.cells]

    def render(self):
        for child in self.grid_frame.winfo_children():
            child.destroy()
        self.cells = []
        for line, name in enumerate(self.names, 1):
            tk.Label(self.grid_frame, text=f"{{{{{name}}}}}", bg=theme.BG, fg=theme.MUTED, font=theme.mono(11)).grid(
                row=line, column=0, sticky="w", padx=(0, 12))
        for column, row in enumerate(self.rows, 1):
            head = tk.Frame(self.grid_frame, bg=theme.BG)
            head.grid(row=0, column=column, sticky="ew", padx=(0, 8), pady=(0, 4))
            tk.Label(head, text=t("Senaryo {number}", number=column), bg=theme.BG, fg=theme.INK,
                     font=theme.font(11, True)).pack(side="left")
            button_holder, remove = theme.button(head, t("Sil"), lambda i=column - 1: self.remove_case(i), "Text", "Small.")
            button_holder.pack(side="right")
            if len(self.rows) == 1:
                remove.state(["disabled"])
            cells = []
            for line, name in enumerate(self.names, 1):
                cell_holder, cell = theme.entry(self.grid_frame, row.get(name, ""), width=14)
                cell_holder.grid(row=line, column=column, sticky="ew", padx=(0, 8), pady=3)
                cell.bind("<Return>", self.ok)
                cells.append(cell)
            self.cells.append(cells)
        self.add_button.state(["disabled" if len(self.rows) >= MAX_CASES else "!disabled"])
        # simpledialog returns focus here when validation fails; the old cells no longer exist.
        self.initial_focus = self.cells[0][0]
        self.grid_frame.update_idletasks()
        width, height = self.grid_frame.winfo_reqwidth(), self.grid_frame.winfo_reqheight()
        self.canvas.configure(width=min(width, GRID_WIDTH), height=height, scrollregion=(0, 0, width, height))
        if width > GRID_WIDTH:
            self.scroll.pack(fill="x", pady=(4, 0))
        else:
            self.scroll.pack_forget()

    def add_case(self):
        self.collect()
        if len(self.rows) < MAX_CASES:
            self.rows.append({})
            self.render()
            self.canvas.xview_moveto(1)  # show the new scenario
            self.cells[-1][0].focus_set()

    def remove_case(self, index):
        self.collect()
        if len(self.rows) > 1:
            del self.rows[index]
            self.render()

    def buttonbox(self):
        box = tk.Frame(self, bg=theme.BG, padx=20, pady=16)
        box.pack(fill="x")
        save, _ = theme.button(box, t("Kaydet"), self.ok, "Primary", "Medium.")
        save.pack(side="right")
        cancel, _ = theme.button(box, t("İptal"), self.cancel, "Outline", "Medium.")
        cancel.pack(side="right", padx=(0, 8))
        self.bind("<Escape>", self.cancel)

    def validate(self):
        self.collect()
        # A completely empty scenario is a leftover, not a test case.
        filled = [row for row in self.rows if any(row.values())]
        if not filled:
            self.error.configure(text="⚠  " + t("En az bir senaryoya değer gir."))
            self.error.pack(anchor="w", fill="x", pady=(10, 0))
            return False
        self.rows = filled
        return True

    def apply(self):
        self.result = self.rows


class PasswordDialog(simpledialog.Dialog):
    """Ask for the password of a recording's login; it is stored on this device only."""

    def __init__(self, parent, origin):
        self.origin = origin
        super().__init__(parent, title=t("Parolayı gir"))

    def body(self, master):
        self.configure(bg=theme.BG)
        master.configure(bg=theme.BG, padx=10, pady=6)
        master.pack_configure(fill="both", expand=True)
        tk.Label(master, text=t("Parolayı gir"), bg=theme.BG, fg=theme.INK,
                 font=theme.font(17, True)).pack(anchor="w")
        theme.divider(master, pady=(10, 12))
        tk.Label(master, text=t("Bu kayıt {origin} adresinde parola kullanıyor. Parola yalnızca bu cihazda "
                                "saklanır, kayıt dosyasına yazılmaz.", origin=self.origin),
                 bg=theme.BG, fg=theme.MUTED, font=theme.font(12), justify="left", wraplength=420).pack(anchor="w")
        tk.Label(master, text=t("Parola"), bg=theme.BG, fg=theme.INK,
                 font=theme.font(12, True)).pack(anchor="w", pady=(14, 6))
        holder, self.password = theme.entry(master, show="•", width=40)
        holder.pack(fill="x")
        self.error = tk.Label(master, bg=theme.BG, fg=theme.RED, font=theme.font(12), anchor="w")
        self.password.bind("<Key>", lambda _: self.error.pack_forget(), add="+")
        return self.password

    def buttonbox(self):
        box = tk.Frame(self, bg=theme.BG, padx=20, pady=16)
        box.pack(fill="x")
        save, _ = theme.button(box, t("Kaydet"), self.ok, "Primary", "Medium.")
        save.pack(side="right")
        cancel, _ = theme.button(box, t("İptal"), self.cancel, "Outline", "Medium.")
        cancel.pack(side="right", padx=(0, 8))
        self.password.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def validate(self):
        if self.password.get():
            return True
        self.error.configure(text="⚠  " + t("Parola boş bırakılamaz."))
        self.error.pack(anchor="w", fill="x", pady=(10, 0))
        return False

    def apply(self):
        self.result = self.password.get()


class RecordingInspector(tk.Toplevel):
    def __init__(self, parent, path, data, replay, library=None):
        super().__init__(parent)
        self.library = library
        self.path = path
        self.data = data
        self.dirty = False
        self.busy = False
        self.message = ""
        self.title(t("Kayıt adımları · {name}", name=path.name))
        self.start_replay = replay
        self.geometry("880x500")
        self.minsize(720, 380)  # wide enough for the step toolbar with room for one more button
        self.configure(bg=theme.BG)
        self.protocol("WM_DELETE_WINDOW", self.withdraw)
        panel = tk.Frame(self, bg=theme.BG, padx=24, pady=18)
        panel.pack(fill="both", expand=True)

        header = tk.Frame(panel, bg=theme.BG)
        header.pack(fill="x")
        tk.Label(header, text=t("KAYIT ADIMLARI"), bg=theme.BG, fg=theme.MUTED,
                 font=theme.font(10, True)).pack(anchor="w")
        title_row = tk.Frame(header, bg=theme.BG)
        title_row.pack(fill="x", pady=(6, 0))
        if library is not None:
            # Packed first so a long file name is the one that gets cut when the window is narrow.
            holder, self.collection_button = theme.button(title_row, t("Koleksiyon") + "  ▾", self.show_collection_menu,
                                                          "Outline", "Small.")
            holder.pack(side="right")
            self.collection_menu = tk.Menu(self, tearoff=False)
        self.name_label = tk.Label(title_row, bg=theme.BG, fg=theme.INK, font=theme.font(20, True))
        self.name_label.pack(side="left")
        self.count_badge = theme.badge(title_row)
        self.count_badge.pack(side="left", padx=(12, 0))
        self.dirty_badge = theme.badge(title_row, t("Kaydedilmemiş değişiklikler"), active=True)

        # Playback settings saved with the recording.
        settings = tk.Frame(header, bg=theme.BG)
        settings.pack(fill="x", pady=(10, 0))
        tk.Label(settings, text=t("Adım zaman aşımı (sn)"), bg=theme.BG, fg=theme.MUTED,
                 font=theme.font(12)).pack(side="left", padx=(0, 8))
        holder, self.timeout_entry = theme.entry(settings, width=5, justify="right")
        holder.pack(side="left")
        self.timeout_entry.bind("<Return>", lambda _: self.apply_timeout(), add="+")
        self.timeout_entry.bind("<FocusOut>", lambda _: self.apply_timeout(), add="+")
        self.screenshot_setting = tk.BooleanVar(master=self, value=bool(data.get("failureScreenshot")))
        self.screenshot_check = ttk.Checkbutton(settings, text=t("Hata olunca ekran görüntüsü kaydet"),
                                                variable=self.screenshot_setting, command=self.toggle_screenshot)
        self.screenshot_check.pack(side="left", padx=(20, 0))
        self.data_holder, self.data_button = theme.button(settings, t("Test verisi"), self.edit_test_data, "Text", "Small.")
        self.data_holder.pack(side="right")
        theme.divider(panel, pady=(14, 14))

        outer, grid = theme.bordered(panel, theme.BORDER)
        outer.pack(fill="both", expand=True)
        columns = ("number", "action", "selector", "value")
        # A small requested height lets the table grow into spare room without pushing the buttons out.
        self.table = ttk.Treeview(grid, columns=columns, show="headings", selectmode="browse",
                                  style="Steps.Treeview", height=4)
        for key, label, width in zip(columns, ("#", t("İşlem"), t("Hedef"), t("Değer")), (44, 110, 380, 190)):
            self.table.heading(key, text=label, anchor="w")
            self.table.column(key, width=width, minwidth=width if key in ("number", "action") else 80,
                              stretch=key in ("selector", "value"), anchor="w")
        scroll = ttk.Scrollbar(grid, command=self.table.yview)

        def scrolled(first, last):  # show the scrollbar only when the steps do not fit
            scroll.set(first, last)
            if float(first) <= 0 and float(last) >= 1:
                scroll.pack_forget()
            elif not scroll.winfo_ismapped():
                scroll.pack(side="right", fill="y", before=self.table)
        self.table.configure(yscrollcommand=scrolled)
        self.table.pack(side="left", fill="both", expand=True)
        self.table.bind("<Double-1>", lambda event: self.edit_step() if self.table.identify_row(event.y) else None)
        self.table.bind("<<TreeviewSelect>>", lambda event: self.selection_changed())
        # Drag a row to move its step; a line shows where it will land.
        self.drag = None  # {"index": the dragged step, "y": where the press was, "slot": where it would drop}
        self.drop_line = tk.Frame(grid, height=2, bg=theme.RED)
        self.table.bind("<ButtonPress-1>", self.drag_start, add="+")
        self.table.bind("<B1-Motion>", self.drag_motion, add="+")
        self.table.bind("<ButtonRelease-1>", self.drag_end, add="+")
        self.table.bind("<Escape>", self.drag_cancel, add="+")

        self.detail = tk.StringVar(master=self)  # playback errors and notices; set through show_message
        self.detail_error = False
        self.detail.trace_add("write", lambda *_: (self.show_screenshot(None), self.render_detail()))
        detail_row = tk.Frame(panel, bg=theme.BG)
        detail_row.pack(fill="x", pady=(10, 0))
        self.screenshot = None
        self.screenshot_holder, self.screenshot_button = theme.button(
            detail_row, t("Ekran görüntüsünü aç"), self.open_screenshot, "Text", "Small.")
        self.detail_label = tk.Label(detail_row, bg=theme.BG, anchor="w", justify="left", wraplength=800)
        self.detail_label.pack(side="left", fill="x", expand=True)
        self.detail_label.bind("<Configure>", lambda e: self.detail_label.configure(wraplength=max(200, e.width)))

        controls = tk.Frame(panel, bg=theme.BG)
        controls.pack(fill="x", pady=(12, 0))
        self.step_buttons = {}
        for key, text, command in (("edit", t("Düzenle"), self.edit_step), ("up", t("Yukarı"), lambda: self.move_step(-1)),
                                   ("down", t("Aşağı"), lambda: self.move_step(1)),
                                   ("delete", t("Sil"), self.delete_step)):
            holder, widget = theme.button(controls, text, command, "Outline", "Small.")
            holder.pack(side="left", padx=(0, 8))
            self.step_buttons[key] = widget
        holder, self.add_button = theme.button(controls, t("Adım ekle") + "  ▾", self.show_add_menu, "Outline", "Small.")
        holder.pack(side="left", padx=(8, 0))
        self.add_menu = tk.Menu(self, tearoff=False)
        for group in (ADD_BASICS, ADD_INTERACTIONS, ADD_CHECKS):
            if self.add_menu.index("end") is not None:
                self.add_menu.add_separator()
            for kind in group:
                self.add_menu.add_command(label=add_label(kind), command=lambda kind=kind: self.add_step(kind))
        self.edit_button, self.up_button = self.step_buttons["edit"], self.step_buttons["up"]
        self.down_button, self.delete_button = self.step_buttons["down"], self.step_buttons["delete"]

        footer_line = theme.divider(panel, pady=(16, 14))
        file_actions = tk.Frame(panel, bg=theme.BG)
        file_actions.pack(fill="x")
        holder, self.play_button = theme.button(file_actions, t("Bu kaydı oynat"),
                                                self.replay, "Primary", "Medium.")
        holder.pack(side="right")
        holder, self.save_button = theme.button(file_actions, t("Kopyasını kaydet"), self.save_copy, "Outline", "Medium.")
        holder.pack(side="right", padx=(0, 8))
        # Flows built by hand are saved in place; recordings keep their original and are saved as copies.
        self.save_in_place_holder, self.save_in_place_button = theme.button(
            file_actions, "Kaydet", self.save, "Outline", "Medium.")
        if data.get("manual"):
            self.save_in_place_holder.pack(side="right", padx=(0, 8))
        # Exactly one of these shows for recordings with a password step, depending on this device.
        self.forget_holder, self.forget_button = theme.button(
            file_actions, t("Parolayı cihazdan sil"), self.forget_password, "Text", "Medium.")
        self.enter_holder, self.enter_button = theme.button(
            file_actions, t("Parolayı gir"), self.enter_password, "Text", "Medium.")
        self.password_missing = False
        # Pack the step table last so that, when the window is short, it shrinks and the buttons
        # below it stay visible; the parts under it are stacked from the bottom up.
        for part in (file_actions, footer_line, controls, detail_row):
            options = {key: value for key, value in part.pack_info().items() if key != "in"}
            part.pack_forget()
            part.pack(**{**options, "side": "bottom"})
        outer.pack_forget()
        outer.pack(fill="both", expand=True)
        self.refresh_password_state()
        self.refresh_steps()

    @property
    def steps(self):
        return self.data["steps"]

    def selected_index(self):
        selection = self.table.selection()
        return int(selection[0]) - 1 if selection else None

    def update_controls(self):
        index = self.selected_index()
        selected = not self.busy and index is not None
        for button, enabled in (
            (self.edit_button, selected),
            (self.delete_button, selected),
            (self.up_button, selected and index > 0),
            (self.down_button, selected and index < len(self.steps) - 1),
            (self.add_button, not self.busy),
            (self.screenshot_check, not self.busy),
            (self.data_button, not self.busy),
            *(((self.collection_button, not self.busy),) if self.library is not None else ()),
            (self.play_button, not self.busy),
            (self.save_button, not self.busy),
            (self.save_in_place_button, not self.busy and self.dirty),
            (self.forget_button, not self.busy),
            (self.enter_button, not self.busy),
        ):
            button.state(["!disabled" if enabled else "disabled"])
        self.timeout_entry.configure(state="disabled" if self.busy else "normal")

    def set_busy(self, busy):
        self.busy = busy
        self.update_controls()

    def refresh_summary(self):
        self.name_label.configure(text=self.path.name)
        self.count_badge.configure(text=t("{count} adım", count=len(self.steps)))
        if self.dirty:
            self.dirty_badge.pack(side="left", padx=(8, 0))
        else:
            self.dirty_badge.pack_forget()
        self.title(t("Kayıt adımları · {name}", name=self.path.name))

    def selection_changed(self):
        self.update_controls()
        self.render_detail()

    def show_message(self, text, error=False):
        """Show a notice, or an error in red, below the steps until the steps change."""
        self.detail_error = error
        self.detail.set(text)

    def render_detail(self):
        """Show a playback error or notice if there is one, otherwise the selected step's full target."""
        message = self.detail.get()
        if message:
            error = self.detail_error
            self.detail_label.configure(text=("⚠  " if error else "") + message, font=theme.font(11, error),
                                        fg=theme.RED if error else theme.MUTED)
            return
        index = self.selected_index()
        step = self.steps[index] if index is not None and index < len(self.steps) else {}
        text = step.get("selector") or step.get("expected", "")
        notes = []
        if fragile_selector(step.get("selector", "")):
            notes.append(t("Konuma bağlı seçici: sayfa düzeni değişince bozulabilir."))
        if step.get("fallbacks"):
            notes.append(t("Bulunamazsa {count} yedek seçici denenir.", count=len(step["fallbacks"])))
        if notes:
            text += "\n" + " ".join(notes)
        self.detail_label.configure(text=text, font=theme.mono(11), fg=theme.MUTED)

    def refresh_steps(self, selected=None):
        self.table.delete(*self.table.get_children())
        for index, step in enumerate(self.steps, 1):
            value = "Enter" if step["action"] == "keydown" else step.get("value", "")
            action = t(ACTION_LABELS[step["action"]]) if step["action"] in ACTION_LABELS else step["action"]
            if step["action"] == "password":
                value = t("Parola girilmemiş") if self.password_missing else t("Cihazda saklanan parola")
            elif step["action"] == "select":
                value = ", ".join(step["values"])
            elif step["action"] == "wait":
                value = t("Görünene kadar · en fazla {seconds} sn", seconds=format_seconds(step["timeout"]))
            elif step["action"] == "assert":
                value = (t("Başlar: {value}", value=step["expected"]) if step["kind"] == "url"
                         else t("İçerir: \"{value}\"", value=step["expected"]))
            elif step["action"] == "scroll":
                value = (t("Görünene kadar") if step["selector"] else
                         t("Aşağı {pixels} px" if step["amount"] > 0 else "Yukarı {pixels} px",
                           pixels=abs(step["amount"])))
            elif step["action"] == "hold":
                value = t("{seconds} sn", seconds=format_seconds(step["duration"]))
            elif step["action"] == "sleep":
                value = t("{seconds} sn", seconds=format_seconds(step["seconds"]))
            elif step["action"] == "press":
                value = step["key"]
            elif step["action"] == "drag":
                value = f"→ {step['to']}"
            if step["action"] == "close":
                target = t("Sekme {tab}", tab=step_tab(step))
            elif step["action"] == "assert" and step["kind"] == "url":
                target = t("Sayfa adresi")
            else:
                target = step["selector"] or (t("Sayfa") if step["action"] in PAGE_ACTIONS else "")
            if fragile_selector(target):
                target = "⚠ " + target
            if step_tab(step) > 1 and step["action"] != "close":
                target = t("Sekme {tab} · {target}", tab=step_tab(step), target=target)
            self.table.insert("", "end", iid=str(index), values=(index, action, target, value))
        if selected is not None:
            self.highlight(selected + 1)
        self.show_timeout()
        self.show_test_data()
        self.refresh_summary()
        self.update_controls()
        self.render_detail()

    def changed(self, selected):
        self.dirty = True
        self.detail.set("")
        self.refresh_steps(selected)

    def edit_step(self):
        index = self.selected_index()
        if self.busy or index is None:
            return
        dialog = StepDialog(self, self.steps[index], tabs=self.uses_tabs)
        if dialog.result is not None and dialog.result != self.steps[index]:
            self.steps[index] = dialog.result
            self.changed(index)

    @property
    def uses_tabs(self):
        return any(step_tab(step) > 1 for step in self.steps)

    @property
    def timeout(self):
        return self.data.get("timeout", DEFAULT_TIMEOUT)

    def show_timeout(self):
        state = self.timeout_entry.cget("state")
        self.timeout_entry.configure(state="normal")
        self.timeout_entry.delete(0, "end")
        self.timeout_entry.insert(0, format_seconds(self.timeout))
        self.timeout_entry.configure(state=state)

    def apply_timeout(self):
        if self.busy:
            return
        value = parse_seconds(self.timeout_entry.get())
        if value is None:
            self.show_timeout()
            self.show_message(t("Zaman aşımı 0 ile {limit} sn arasında bir sayı olmalı.", limit=MAX_TIMEOUT), error=True)
        elif value != self.timeout:
            self.data["timeout"] = value
            self.changed(self.selected_index())

    def show_add_menu(self):
        if self.busy:
            return
        button = self.add_button
        self.add_menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    def add_step(self, kind):
        """Insert a new step of the given kind after the selected step, or at the end."""
        if self.busy:
            return
        index = self.selected_index()
        position = len(self.steps) if index is None else index + 1
        # A new step usually acts on the page of the step that follows it, so start from that step.
        neighbours = self.steps[position:position + 1] or self.steps[position - 1:position]
        neighbour = neighbours[0] if neighbours else {"url": self.data["url"], "selector": ""}
        url, selector = neighbour["url"], neighbour["selector"]
        title = t("Adım ekle")
        if kind == "wait":
            step = {"action": "wait", "url": url, "selector": selector, "timeout": max(10, self.timeout)}
            title = t("Bekleme ekle")
        elif kind in ("text", "url"):
            # The page as a whole is a useful default: "this text appears somewhere".
            step = {"action": "assert", "kind": kind, "url": url, "selector": "" if kind == "url" else "body",
                    "expected": url if kind == "url" else ""}
            title = t("Doğrulama ekle")
        elif kind in ("click", "keydown"):
            step = {"action": kind, "url": url, "selector": selector}
        elif kind == "input":
            step = {"action": "input", "url": url, "selector": selector, "value": ""}
        elif kind == "password":
            selected = self.steps[index] if index is not None else None
            if selected and (selected["action"] == "password" or "password" in selected["selector"].lower()):
                neighbour = selected  # the password goes into the field the selected step acts on
            return self.add_password_step(position, neighbour)
        elif kind == "select":
            step = {"action": "select", "url": url, "selector": selector, "values": []}
        elif kind == "sleep":
            step = {"action": "sleep", "url": url, "selector": "", "seconds": 2}
            title = t("Bekleme ekle")
        elif kind == "scroll":
            step = {"action": "scroll", "url": url, "selector": "", "amount": 600}
        elif kind == "press":
            step = {"action": "press", "url": url, "selector": "", "key": ""}
        elif kind == "hold":
            step = {"action": "hold", "url": url, "selector": selector, "duration": 1}
        elif kind == "drag":
            step = {"action": "drag", "url": url, "selector": selector, "to": ""}
        elif kind == "close":
            step = {"action": "close", "url": url, "selector": "", "tab": max(2, step_tab(neighbour))}
        else:  # hover, dblclick, rightclick
            step = {"action": kind, "url": url, "selector": selector}
        if step_tab(neighbour) > 1 and kind not in ("sleep", "close"):
            step["tab"] = step_tab(neighbour)
        dialog = StepDialog(self, step, title=title, tabs=self.uses_tabs)
        if dialog.result is not None:
            self.steps.insert(position, dialog.result)
            self.changed(position)

    def add_password_step(self, position, neighbour):
        """A password step for the neighbour's page. The password goes to this device's password store
        under one reference per site, shared with the recording's other password steps there."""
        url = neighbour["url"]
        try:
            service = credential_service(url)
        except ValueError as exc:  # not HTTPS
            self.show_message(str(exc), error=True)
            return
        reference = next((s["credential"] for s in self.steps if s["action"] == "password" and s.get("credential")
                          and credential_service(s["url"]) == service), None)
        try:
            store = credentials.credential_store()
            stored = reference is not None and store.has_password(service, reference)
        except (OSError, ValueError) as exc:
            messagebox.showerror(t("Parola ekle"), str(exc), parent=self)
            return
        step = {"action": "password", "url": url, "selector": neighbour["selector"],
                "credential": reference or str(uuid.uuid4())}
        if step_tab(neighbour) > 1:
            step["tab"] = step_tab(neighbour)
        dialog = StepDialog(self, step, title=t("Parola ekle"), tabs=self.uses_tabs, ask_password=not stored)
        if dialog.result is None:
            return
        if dialog.password_value is not None:
            try:
                store.delete_password(service, step["credential"])
                store.set_password(service, step["credential"], dialog.password_value)
            except Exception as exc:  # the step is useless without its password
                messagebox.showerror(t("Parola ekle"), str(exc), parent=self)
                return
        self.steps.insert(position, dialog.result)
        self.changed(position)
        self.refresh_password_state()

    def show_collection_menu(self):
        """Tick the collections this recording belongs to; ticking one adds or removes it there."""
        menu = self.collection_menu
        menu.delete(0, "end")
        member = set(self.library.containing(self.path))
        self.collection_vars = []
        for name in self.library.names():
            var = tk.BooleanVar(master=self, value=name in member)
            self.collection_vars.append(var)
            menu.add_checkbutton(label=name, variable=var, command=lambda n=name, v=var: self.toggle_collection(n, v))
        if self.library.names():
            menu.add_separator()
        menu.add_command(label=t("Yeni koleksiyon…"), command=self.new_collection)
        button = self.collection_button
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    def toggle_collection(self, name, var):
        if var.get():
            self.library.add(name, self.path)
            self.show_message(t("{name} koleksiyonuna eklendi.", name=name))
        else:
            self.library.remove(name, self.path)
            self.show_message(t("{name} koleksiyonundan çıkarıldı. Kayıt dosyası duruyor.", name=name))

    def new_collection(self):
        name = ask_collection_name(self, self.library)
        if name:
            self.library.add_collection(name)
            self.library.add(name, self.path)
            self.show_message(t("{name} koleksiyonu oluşturuldu ve bu kayıt eklendi.", name=name))

    def edit_test_data(self):
        if self.busy:
            return
        names = step_variables(self.data)
        if not names:
            messagebox.showinfo(
                t("Test verisi"),
                t("Bu akışta değişken yok. Bir adımın değerine {{kullanici}} gibi bir değişken yaz; "
                  "sonra her test senaryosu için değerlerini buradan gir."), parent=self)
            return
        dialog = TestDataDialog(self, names, self.data.get("testData", []))
        if dialog.result is not None and dialog.result != self.data.get("testData"):
            self.data["testData"] = dialog.result
            self.changed(self.selected_index())

    def show_test_data(self):
        names = step_variables(self.data)
        rows = len(self.data.get("testData", []))
        if not names:
            text = t("Test verisi")
        elif rows:
            text = t("Test verisi · {count} senaryo", count=rows)
        else:
            text = t("Test verisi · girilmedi")
        self.data_button.configure(text=text)

    def toggle_screenshot(self):
        if self.busy:
            return
        if self.screenshot_setting.get():
            self.data["failureScreenshot"] = True
        else:
            self.data.pop("failureScreenshot", None)
        self.changed(self.selected_index())

    def show_screenshot(self, path):
        """Offer to open the screenshot of the latest failure; None hides the offer."""
        self.screenshot = path
        if path:
            self.screenshot_holder.pack(side="right", padx=(12, 0), before=self.detail_label)
        else:
            self.screenshot_holder.pack_forget()

    def open_screenshot(self):
        if not self.screenshot or not self.screenshot.exists():
            messagebox.showerror(t("Ekran görüntüsü"), t("Ekran görüntüsü dosyası bulunamadı."), parent=self)
            return
        if sys.platform == "darwin":
            subprocess.run(["open", str(self.screenshot)], check=False)
        else:
            os.startfile(self.screenshot)

    def move_step(self, direction):
        index = self.selected_index()
        if self.busy or index is None:
            return
        target = index + direction
        if 0 <= target < len(self.steps):
            self.move_step_to(index, target)

    def move_step_to(self, index, target):
        """Move the step at index so that it ends up at target, and keep it selected."""
        if self.busy or index == target:
            return
        self.steps.insert(target, self.steps.pop(index))
        moved = self.take_neighbours_page(target)
        self.changed(target)
        if not moved:
            self.show_message(t("Parola adımı başka bir siteye taşınamaz; sayfa adresi değişmedi."), error=True)

    def drop_slot(self, y):
        """Where a step dropped at height y lands: 0 is before the first step, len(steps) after the last."""
        shown = next((row for row in self.table.get_children() if self.table.bbox(row)), None)
        if shown is None:
            return len(self.steps)
        # Over the heading, or above the rows in sight: before the top row in sight. In a scrolled table
        # that is not the first step, and identify_row can name a row hidden behind the heading.
        if self.table.identify_region(1, y) == "heading" or y < self.table.bbox(shown)[1]:
            return int(shown) - 1
        row = self.table.identify_row(y)
        box = self.table.bbox(row) if row else None
        if not box:
            return len(self.steps)  # below the last row
        top, height = box[1::2]
        return int(row) - 1 + (y >= top + height / 2)

    def drag_start(self, event):
        row = self.table.identify_row(event.y)
        self.drag = None if self.busy or not row else {"index": int(row) - 1, "y": event.y, "slot": None}

    def drag_motion(self, event):
        drag = self.drag
        if drag is None or (drag["slot"] is None and abs(event.y - drag["y"]) < 4):
            return  # a click, not a drag yet
        height = self.table.winfo_height()
        if event.y < 12:
            self.table.yview_scroll(-1, "units")
        elif event.y > height - 12:
            self.table.yview_scroll(1, "units")
        drag["slot"] = slot = self.drop_slot(event.y)
        self.table.configure(cursor="fleur")
        rows = self.table.get_children()
        if slot < len(rows):
            box = self.table.bbox(rows[slot])
            y = box[1] if box else None
        else:
            box = self.table.bbox(rows[-1])
            y = box[1] + box[3] if box else None
        if y is None:  # that row is scrolled out of sight
            self.drop_line.place_forget()
        else:
            self.drop_line.configure(bg=theme.RED)
            self.drop_line.place(in_=self.table, x=0, y=max(0, y - 1), relwidth=1)
            self.drop_line.lift()

    def drag_end(self, event=None):
        drag, self.drag = self.drag, None
        self.drop_line.place_forget()
        self.table.configure(cursor="")
        if drag is None or drag["slot"] is None:
            return
        index, slot = drag["index"], drag["slot"]
        self.move_step_to(index, slot - 1 if slot > index else slot)

    def drag_cancel(self, event=None):
        if self.drag is not None:
            self.drag["slot"] = None
        self.drag_end()

    def take_neighbours_page(self, index):
        """A moved step now runs on the page of the step after it (or before it, at the end), as a new
        step there would; playback waits for that address before acting. Returns False for a password
        step next to another site's page: its password is stored for its own site, so it stays there."""
        step = self.steps[index]
        neighbours = self.steps[index + 1:index + 2] or self.steps[index - 1:index]
        if not neighbours:
            return True
        neighbour = neighbours[0]
        if step["action"] == "password" and not same_site(step["url"], neighbour["url"]):
            return False
        step["url"] = neighbour["url"]
        if step["action"] not in ("sleep", "close"):  # a wait has no tab; close names the tab it closes
            step.pop("tab", None)
            if step_tab(neighbour) > 1:
                step["tab"] = step_tab(neighbour)
        return True

    def delete_step(self):
        index = self.selected_index()
        if self.busy or index is None:
            return
        del self.steps[index]
        self.changed(min(index, len(self.steps) - 1) if self.steps else None)

    def replay(self):
        self.apply_timeout()  # a value typed just before clicking may not have lost focus yet
        self.start_replay(self.path, self.data)

    def save(self):
        """Save a hand-built flow over its own file."""
        self.apply_timeout()
        if self.busy or not self.data.get("manual"):
            return
        try:
            overwrite_recording(self.path, self.data)
        except OSError as exc:
            messagebox.showerror(t("Kaydet"), str(exc), parent=self)
            return
        self.dirty = False
        self.show_message(t("Kaydedildi · {name}", name=self.path.name))
        self.refresh_summary()
        self.update_controls()

    def save_copy(self):
        self.apply_timeout()
        filename = filedialog.asksaveasfilename(
            parent=self, defaultextension=".json", filetypes=[(t("Bot kaydı"), "*.json")],
            initialdir=self.path.parent, initialfile=f"{self.path.stem}-edited.json")
        if not filename:
            return
        path = Path(filename)
        try:
            save_recording(path, self.data)
        except FileExistsError:
            messagebox.showerror(t("Kayıt"), t("Bu dosya zaten var. Yeni bir ad seç."), parent=self)
            return
        except (OSError, ValueError) as exc:
            messagebox.showerror(t("Kayıt"), str(exc), parent=self)
            return
        self.path = path
        self.dirty = False
        self.show_message(t("Kopya kaydedildi · {name}", name=path.name))
        self.refresh_summary()
        self.update_controls()  # nothing left to save in place

    def forget_password(self):
        if self.busy or not messagebox.askyesno(
                t("Parolayı cihazdan sil"),
                t("Bu kayıt için saklanan parola Anahtar Zinciri / Kimlik Bilgisi Yöneticisi'nden silinecek. "
                  "Bu kaydı ve kopyalarını oynatmak için parolalı adımı yeniden kaydetmen gerekecek. Devam edilsin mi?"),
                icon="warning", parent=self):
            return
        try:
            found = delete_credentials(self.data)
        except (OSError, ValueError) as exc:
            messagebox.showerror(t("Parolayı cihazdan sil"), str(exc), parent=self)
            return
        self.show_message(t("Parola cihazdan silindi.") if found else t("Bu kayıt için cihazda saklanan parola bulunamadı."))
        self.refresh_password_state()

    def enter_password(self):
        if self.busy or not stored_credentials(self.data):
            return
        origin = origin_of(next(s["url"] for s in self.steps if s["action"] == "password"))
        dialog = PasswordDialog(self, origin)
        if dialog.result is None:
            return
        try:
            save_credentials(self.data, dialog.result)
        except (OSError, ValueError) as exc:
            messagebox.showerror(t("Parolayı gir"), str(exc), parent=self)
            return
        self.show_message(t("Parola bu cihaza kaydedildi."))
        self.refresh_password_state()

    def refresh_password_state(self):
        """Show "Parolayı cihazdan sil" when the password is stored, "Parolayı gir" when it is missing."""
        self.forget_holder.pack_forget()
        self.enter_holder.pack_forget()
        if not stored_credentials(self.data):
            self.password_missing = False
        else:
            try:
                self.password_missing = bool(missing_credentials(self.data))
            except (OSError, ValueError):
                self.password_missing = False  # store unavailable: offer removal, which reports the error
            (self.enter_holder if self.password_missing else self.forget_holder).pack(side="left")
        if self.table.get_children():
            selected = self.selected_index()
            self.refresh_steps(selected)

    def confirm_discard(self):
        return not self.dirty or messagebox.askyesno(
            t("Kaydedilmemiş değişiklikler"), t("Değişiklikleri kaydetmeden devam edilsin mi?"),
            parent=self if self.winfo_viewable() else self.master)

    def highlight(self, index):
        row = str(index)
        self.table.selection_set(row)
        self.table.focus(row)
        self.table.see(row)
