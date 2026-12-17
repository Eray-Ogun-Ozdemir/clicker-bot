"""The main window: starting URL, preparation mode, account details, playback options, the log and
the collections sidebar. Recording and playback run on a worker thread that reports through a queue."""
import copy
import os
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from urllib.parse import urlsplit

import i18n
import terms
import theme
from flow_file import format_seconds, load_recording, overwrite_recording, playback_cases, save_recording
from i18n import t, tn
from inspector import RecordingInspector
from journal import QueueJournal, heading_time
from library import Library
from logview import JournalView
from recorder import SPEED_LABELS, SPEEDS, Control, run
from scoreboard import Score, Scoreboard
from repeat import SHOWN_FAILURES, Tally, describe, parse_pause, parse_rounds, repeat_rounds, round_caption
from sidebar import CollectionsPanel

LOGO = Path(__file__).parent / "assets" / "logo.png"
REPEAT_MODES = {"once": "Bir kez", "count": "Belirli sayıda", "forever": "Durdurana kadar"}


def url_message():
    return t("http:// veya https:// ile başlayan bir URL gir. Örnek: https://example.com")


def valid_url(address):
    try:
        parsed = urlsplit(address)
        return parsed.scheme in ("http", "https") and bool(parsed.hostname)
    except ValueError:
        return False


def recording_types():
    """File types for the open and save dialogs."""
    return [(t("Bot kaydı"), "*.json")]


def save_option(key, value):
    try:
        theme.save_setting(key, value)
    except OSError:
        pass  # cannot write the settings file: keep the choice for this session


def outcome(tally):
    """A summary's mark: False when something failed, None when stopped before the end, else True."""
    return False if tally.failures else None if tally.stopped else True


def first_lines(lines):
    """Each summary line's first line: the full details are already under their recording in the log."""
    return [line.splitlines()[0] if line else line for line in lines]


class RepeatDialog(simpledialog.Dialog):
    """Choose how often a playback repeats and the pause between rounds."""

    def __init__(self, parent, mode, count, pause):
        self.mode, self.count, self.pause = mode, count, pause
        super().__init__(parent, title=t("Tekrar"))

    def body(self, master):
        self.configure(bg=theme.BG)
        master.configure(bg=theme.BG, padx=10, pady=6)
        master.pack_configure(fill="both", expand=True)
        tk.Label(master, text=t("Tekrar"), bg=theme.BG, fg=theme.INK, font=theme.font(17, True)).pack(anchor="w")
        theme.divider(master, pady=(10, 12))
        tk.Label(master, text=t("Her turda kayıt, tüm test senaryolarıyla yeni bir tarayıcıda baştan oynatılır. "
                                "Hata veren tur tekrarı durdurmaz; sonda bir özet gösterilir."),
                 bg=theme.BG, fg=theme.MUTED, font=theme.font(12), justify="left", wraplength=440).pack(anchor="w")
        chooser, self.paint = theme.segmented(
            master, "", [(key, t(label)) for key, label in REPEAT_MODES.items()], lambda: self.mode, self.choose)
        chooser.pack(anchor="w", pady=(14, 0))
        fields = tk.Frame(master, bg=theme.BG)
        fields.pack(fill="x", pady=(14, 0))
        self.count_label = tk.Label(fields, text=t("Tur sayısı"), bg=theme.BG, fg=theme.INK, font=theme.font(12, True))
        self.count_label.grid(row=0, column=0, sticky="w", padx=(0, 12), pady=(0, 6))
        holder, self.count_field = theme.entry(fields, str(self.count), width=8, justify="right")
        holder.grid(row=1, column=0, sticky="w", padx=(0, 24))
        self.pause_label = tk.Label(fields, text=t("Turlar arası bekleme (sn)"), bg=theme.BG, fg=theme.INK,
                                    font=theme.font(12, True))
        self.pause_label.grid(row=0, column=1, sticky="w", pady=(0, 6))
        holder, self.pause_field = theme.entry(fields, str(self.pause), width=8, justify="right")
        holder.grid(row=1, column=1, sticky="w")
        self.error = tk.Label(master, bg=theme.BG, fg=theme.RED, font=theme.font(12), anchor="w", justify="left",
                              wraplength=440)
        self.enable_fields()
        return self.count_field if self.mode == "count" else None

    def choose(self, key):
        self.mode = key
        self.paint()
        self.enable_fields()

    def enable_fields(self):
        for label, field, on in ((self.count_label, self.count_field, self.mode == "count"),
                                 (self.pause_label, self.pause_field, self.mode != "once")):
            field.configure(state="normal" if on else "disabled")
            label.configure(fg=theme.INK if on else theme.MUTED)
        self.error.pack_forget()

    def buttonbox(self):
        box = tk.Frame(self, bg=theme.BG, padx=20, pady=16)
        box.pack(fill="x")
        save, _ = theme.button(box, t("Kaydet"), self.ok, "Primary", "Medium.")
        save.pack(side="right")
        cancel, _ = theme.button(box, t("İptal"), self.cancel, "Outline", "Medium.")
        cancel.pack(side="right", padx=(0, 8))
        for field in (self.count_field, self.pause_field):
            field.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def validate(self):
        try:
            count = parse_rounds(self.count_field.get()) if self.mode == "count" else self.count
            pause = parse_pause(self.pause_field.get()) if self.mode != "once" else self.pause
        except ValueError as exc:
            self.error.configure(text=f"⚠  {exc}")
            self.error.pack(anchor="w", fill="x", pady=(10, 0))
            return False
        self.result = {"mode": self.mode, "count": count, "pause": pause}
        return True


class MainWindow:
    """Builds the window into root and runs recordings and playbacks from it."""

    def __init__(self, root):
        self.root = root
        self.ready, self.failed = t("Hazır"), t("Hata")  # the status badge compares its text with these
        self.status = tk.StringVar(value=self.ready)
        self.events = queue.Queue()
        self.busy = False
        self.inspector = None
        self.recorded = None  # the file a recording in progress will be saved to
        self.active_step = None
        self.control = None
        self.suite = False  # a collection is playing: the inspector's recording is not the one playing
        self.user_stop = threading.Event()  # Durdur in the app: also skips the test scenarios still to come
        self.library = Library()

        root.geometry("1000x700")
        root.minsize(800, 620)
        self.build_top_bar()
        tk.Frame(root, bg=theme.BORDER, height=1).pack(fill="x")
        body = tk.Frame(root, bg=theme.BG)
        body.pack(fill="both", expand=True)
        self.build_sidebar(body)
        tk.Frame(body, bg=theme.BORDER, width=1).pack(side="left", fill="y")
        self.panel = ttk.Frame(body, padding=(24, 18))
        self.panel.pack(side="left", fill="both", expand=True)
        self.build_header()
        self.build_url_section()
        ttk.Frame(self.panel, height=18).pack()
        self.build_mode_section()
        ttk.Frame(self.panel, height=14).pack()
        self.build_account_section()
        self.build_playback_options()
        self.build_actions()
        self.build_log()
        self.build_footer()
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.fit_window()
        # Tcl timers outlive the window: a tick left behind would fire into the next window's event loop.
        root.bind("<Destroy>", lambda event: event.widget is root and root.after_cancel(self.tick), add="+")
        self.update()

    # ---- building the window ----

    def build_top_bar(self):
        bar = tk.Frame(self.root, bg=theme.BAR)
        bar.pack(fill="x")
        for text, color, bold, padx in (("➤", theme.RED, False, (20, 0)), ("Clicker Bot", theme.INK, True, (10, 0)),
                                        ("/", theme.SLASH, False, 14), (t("Çalışma alanım"), theme.MUTED, False, 0)):
            tk.Label(bar, text=text, bg=theme.BAR, fg=color, pady=12,
                     font=(theme.FAMILY, 12, "bold" if bold else "normal")).pack(side="left", padx=padx)
        # Görünüm: follow the system, or keep the app light or dark.
        appearance, _ = theme.segmented(
            bar, t("Görünüm"), [("system", t("Sistem")), ("light", t("Açık")), ("dark", t("Koyu"))],
            lambda: theme.PREFERENCE, lambda value: theme.set_preference(self.root, value), surface="BAR")
        appearance.pack(side="right", padx=(16, 16))
        # Dil: saved at once, applied after a restart.
        language, self.paint_language = theme.segmented(
            bar, t("Dil"), [(code, code.upper()) for code in i18n.LANGUAGES],
            lambda: i18n.saved_language() or i18n.language(), self.choose_language, surface="BAR")
        language.pack(side="right")

    def build_sidebar(self, body):
        self.sidebar = tk.Frame(body, bg=theme.SIDEBAR, width=190)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar, text=t("ÇALIŞMA ALANI"), bg=theme.SIDEBAR, fg=theme.MUTED,
                 font=(theme.FAMILY, 10, "bold"), padx=14, pady=18).pack(anchor="w")
        selected = tk.Frame(self.sidebar, bg=theme.SELECTED)
        selected.pack(fill="x")
        tk.Frame(selected, bg=theme.RED, width=3).pack(side="left", fill="y")
        tk.Label(selected, text="◍   " + t("Tarayıcı otomasyonu"), bg=theme.SELECTED, fg=theme.INK,
                 anchor="w", padx=12, pady=11).pack(side="left", fill="x", expand=True)
        self.collections_panel = CollectionsPanel(self.sidebar, self.library, self.open_path, busy=lambda: self.busy,
                                                  play_collection=self.play_collection)
        self.collections_panel.pack(fill="x")

    def build_header(self):
        header = ttk.Frame(self.panel)
        header.pack(fill="x")
        self.scoreboard = Scoreboard(header)
        self.scoreboard.pack(side="right")
        title = ttk.Frame(header)
        title.pack(side="left")
        ttk.Label(title, text="➤   " + t("MASAÜSTÜ YARDIMCISI"), foreground=theme.MUTED,
                  font=(theme.FAMILY, 10, "bold")).pack(anchor="w")
        ttk.Label(title, text="Clicker Bot", font=(theme.FAMILY, 38, "bold")).pack(anchor="w", pady=8)
        tk.Frame(title, width=34, height=3, bg=theme.RED).pack(anchor="w")
        tk.Frame(self.panel, height=1, bg=theme.BORDER).pack(fill="x", pady=(16, 18))

    def section(self, number, title):
        row = ttk.Frame(self.panel)
        row.pack(fill="x")
        badge = tk.Canvas(row, width=26, height=26, bg=theme.BG, highlightthickness=0)
        badge.pack(side="left")
        badge.create_oval(1, 1, 24, 24, outline=theme.BADGE_RING)
        badge.create_text(13, 13, text=number, fill=theme.MUTED, font=(theme.FAMILY, 10))
        ttk.Label(row, text=title, font=(theme.FAMILY, 15, "bold")).pack(side="left", padx=8)

    def build_url_section(self):
        self.section("01", t("Başlangıç URL’si"))
        # A 1px frame around a white box: Tk on macOS does not draw highlight borders reliably.
        self.field = tk.Frame(self.panel, bg=theme.FIELD_BORDER)
        self.field.pack(fill="x", pady=(12, 0))
        url_box = tk.Frame(self.field, bg=theme.BG)
        url_box.pack(fill="both", padx=1, pady=1)
        tk.Label(url_box, text="◎", fg=theme.MUTED, bg=theme.BG).pack(side="left", padx=12)
        self.address = tk.StringVar()
        self.url = tk.Entry(url_box, relief="flat", bg=theme.BG, fg=theme.INK, insertbackground=theme.INK,
                            disabledbackground=theme.MUTED_SURFACE, disabledforeground=theme.MUTED,
                            highlightthickness=0, font=(theme.FAMILY, 14), textvariable=self.address)
        self.url.pack(side="left", fill="x", expand=True, ipady=11)
        self.hint = tk.Label(self.url, text="https://example.com", bg=theme.BG, fg=theme.HINT)
        self.hint.place(x=3, rely=0.5, anchor="w")
        self.hint.bind("<Button-1>", lambda _: self.url.focus_set())
        self.url_error = tk.Label(self.panel, bg=theme.BG, fg=theme.RED, anchor="w", font=(theme.FAMILY, 12))
        self.address.trace_add("write", self.show_hint)
        self.url.bind("<FocusIn>", lambda _: self.field.configure(bg=theme.RED))
        self.url.bind("<FocusOut>", self.leave_url)
        self.url.focus_set()

    def build_mode_section(self):
        self.section("02", t("Hazırlama yöntemi"))
        modes = ttk.Frame(self.panel)
        modes.pack(fill="x", pady=(10, 0))
        self.mode = tk.StringVar(value="record")  # "record": record in the browser; "manual": build steps by hand
        self.mode_cards = {}
        for column, (value, text) in enumerate((("record", t("Kaydederek hazırla")),
                                                ("manual", t("Manuel hazırla")))):
            modes.columnconfigure(column, weight=1, uniform="cards")
            card = tk.Frame(modes)
            card.grid(row=0, column=column, sticky="ew", padx=(0, 7) if column == 0 else (7, 0))
            label = tk.Label(card, anchor="w", padx=18, pady=20, cursor="hand2", takefocus=1)
            label.pack(fill="x", padx=1, pady=1)
            for widget in (card, label):
                widget.bind("<Button-1>", lambda _, v=value: self.choose_mode(v))
            for key in ("<Return>", "<space>"):
                label.bind(key, lambda _, v=value: self.choose_mode(v))
            self.mode_cards[value] = (card, label, text)
        self.paint_modes()
        theme.on_palette_change(self.paint_modes)

    def build_account_section(self):
        self.section("03", t("Hesap bilgileri · isteğe bağlı"))
        account = ttk.Frame(self.panel)
        account.pack(fill="x", pady=(6, 0))
        self.fields = []
        for column, label in enumerate((t("Kullanıcı adı / e-posta"), t("Parola"))):
            account.columnconfigure(column, weight=1, uniform="account")
            ttk.Label(account, text=label).grid(row=0, column=column, sticky="w", pady=(0, 5))
            holder, entry = theme.entry(account, show="•" if column else "")
            holder.grid(row=1, column=column, sticky="ew", padx=(0, 6) if not column else (6, 0))
            self.fields.append(entry)

    def build_playback_options(self):
        # Saved at once and used by every playback, from here and from the inspector.
        options = ttk.Frame(self.panel)
        options.pack(fill="x", pady=(18, 0))
        saved = theme.read_setting("playbackSpeed")
        self.speed = tk.StringVar(value=saved if saved in SPEEDS else "normal")
        speed, self.paint_speed = theme.segmented(
            options, t("Oynatma hızı"), [(key, t(SPEED_LABELS[key])) for key in SPEEDS], self.speed.get,
            self.choose_speed)
        speed.pack(side="left")
        self.build_repeat_button(options)
        self.headless = tk.BooleanVar(value=theme.read_setting("headless") is True)
        self.headless_box = ttk.Checkbutton(options, text=t("Tarayıcıyı göstermeden oynat"), variable=self.headless,
                                            command=lambda: save_option("headless", self.headless.get()))
        self.headless_box.pack(side="right")

    def build_repeat_button(self, row):
        """Tekrar: a button that shows the choice and opens the repeat dialog."""
        saved = theme.read_setting("repeat")
        self.repeat = {"mode": saved if saved in REPEAT_MODES else "once",
                       "count": theme.read_setting("repeatCount") or 10,
                       "pause": theme.read_setting("repeatPause") or 0}
        holder, self.repeat_button = theme.button(row, "", self.open_repeat_dialog, "Outline", "Small.")
        holder.pack(side="left", padx=(14, 0))
        self.show_repeat()

    def show_repeat(self):
        mode, count, pause = self.repeat["mode"], self.repeat["count"], self.repeat["pause"]
        text = tn("{rounds} tur", count, rounds=count) if mode == "count" else t(REPEAT_MODES[mode])
        if mode != "once" and pause:
            text += " · " + t("{seconds} sn", seconds=format_seconds(pause))
        self.repeat_button.configure(text="↻  " + text)

    def open_repeat_dialog(self):
        if self.busy:
            return
        result = RepeatDialog(self.root, **self.repeat).result
        if result:
            self.set_repeat(**result)

    def fit_window(self):
        """Small enough for a laptop, big enough that every option, the buttons and the status line show."""
        self.root.update_idletasks()
        self.root.minsize(max(800, self.root.winfo_reqwidth()), max(620, self.root.winfo_reqheight()))

    def set_repeat(self, mode, count, pause):
        self.repeat = {"mode": mode, "count": count, "pause": pause}
        save_option("repeat", mode)
        save_option("repeatCount", count)
        save_option("repeatPause", pause)
        self.show_repeat()
        self.fit_window()  # a longer choice such as "100 tur · 2,5 sn" needs a little more width

    def repeat_choice(self):
        """(rounds, pause) for the next playback: rounds is 1, a number, or None for until stopped."""
        mode = self.repeat["mode"]
        if mode == "once":
            return 1, 0
        return (self.repeat["count"] if mode == "count" else None), self.repeat["pause"]

    def build_actions(self):
        actions = ttk.Frame(self.panel)
        actions.pack(fill="x", pady=(16, 0))
        self.buttons = [
            ttk.Button(actions, style="Primary.TButton", text=t("Kaydı başlat"), command=self.primary_action),
            ttk.Button(tk.Frame(actions, bg=theme.BORDER), style="Outline.TButton", text=t("Kayıt dosyasını oynat"),
                       command=lambda: self.open_recording(True)),
            ttk.Button(actions, style="Text.TButton", text=t("Kaydı incele"),
                       command=lambda: self.open_recording(False))]
        actions.rowconfigure(0, minsize=48)
        for col, button in enumerate(self.buttons):
            actions.columnconfigure(col * 2, weight=1, uniform="actions")
            if button.master is actions:
                button.grid(row=0, column=col * 2, sticky="nsew")
            else:  # outlined button: its frame supplies the 1px border
                button.master.grid(row=0, column=col * 2, sticky="nsew")
                button.pack(fill="both", expand=True, padx=1, pady=1)
            if col < len(self.buttons) - 1:
                actions.columnconfigure(col * 2 + 1, minsize=14)

    def build_log(self):
        journal = tk.Frame(self.sidebar, bg=theme.BG, highlightbackground=theme.BORDER, highlightthickness=1)
        journal.pack(fill="both", expand=True, padx=7, pady=16)
        tk.Label(journal, text="∿    " + t("İşlem günlüğü"), bg=theme.MUTED_SURFACE, fg=theme.INK,
                 anchor="w", padx=14, pady=8).pack(fill="x")
        self.journal = JournalView(journal)
        self.history = self.journal.text
        self.history.pack(fill="both", expand=True)

    def build_footer(self):
        ttk.Frame(self.panel).pack(fill="both", expand=True)
        tk.Frame(self.panel, height=1, bg=theme.BORDER).pack(fill="x")
        footer = ttk.Frame(self.panel)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Label(footer, text=t("Durum"), foreground=theme.MUTED).pack(side="left")
        self.badge = tk.Label(footer, padx=8, pady=3)
        self.badge.pack(side="left", padx=8)
        holder, _ = theme.button(footer, t("Kullanım koşulları"), lambda: terms.show_terms(self.root),
                                 "Text", "Small.")
        holder.pack(side="right")
        self.status.trace_add("write", self.paint_status)
        self.paint_status()

    # ---- small view updates ----

    def log(self, message):
        self.journal.info(message)

    def paint_status(self, *_):
        ready = self.status.get() == self.ready
        self.badge.configure(text="● " + self.status.get(), bg=theme.SUCCESS_SURFACE if ready else theme.SELECTED,
                             fg=theme.SUCCESS if ready else theme.RED)

    def paint_modes(self):
        for value, (card, label, text) in self.mode_cards.items():
            chosen = self.mode.get() == value
            card.configure(bg=theme.SELECTED_BORDER if chosen else theme.BORDER)
            label.configure(text=("●    " if chosen else "○    ") + text,
                            bg=theme.CARD_SELECTED if chosen else theme.BG, fg=theme.RED if chosen else theme.MUTED)

    def show_url_error(self, message):
        self.url_error.configure(text="⚠  " + message)
        self.url_error.pack(after=self.field, fill="x", pady=(8, 0))
        self.field.configure(bg=theme.RED)

    def clear_url_error(self):
        self.url_error.pack_forget()
        self.field.configure(bg=theme.RED if self.root.focus_get() == self.url else theme.FIELD_BORDER)

    def show_hint(self, *_):
        self.clear_url_error()
        if self.address.get():
            self.hint.place_forget()
        else:
            self.hint.place(x=3, rely=0.5, anchor="w")

    def leave_url(self, _):
        address = self.address.get().strip()
        if address and not valid_url(address):
            self.show_url_error(url_message())
        elif not self.url_error.winfo_ismapped():
            self.field.configure(bg=theme.FIELD_BORDER)

    def reject_url(self):
        """Point at the starting URL when it is missing or invalid."""
        self.status.set(self.failed)
        self.show_url_error(url_message())
        self.url.focus_set()

    def start_label(self):
        return t("Akışı oluştur") if self.mode.get() == "manual" else t("Kaydı başlat")

    def account_state(self):
        # A manual flow has no login to record, so the account fields only apply to recording.
        return "disabled" if self.busy or self.mode.get() == "manual" else "normal"

    def enable_inputs(self):
        for entry in self.fields:
            entry.configure(state=self.account_state())
        self.url.configure(state="normal")

    # ---- user choices ----

    def choose_mode(self, value):
        if self.busy or self.mode.get() == value:
            return
        self.mode.set(value)
        self.paint_modes()
        self.buttons[0].configure(text=self.start_label())
        for entry in self.fields:
            entry.configure(state=self.account_state())

    def choose_speed(self, key):
        self.speed.set(key)
        self.paint_speed()
        save_option("playbackSpeed", key)

    def choose_language(self, code):
        if code == (i18n.saved_language() or i18n.language()):
            return
        i18n.set_language(code)
        self.paint_language()
        if code == i18n.language():
            return  # back to the language already on screen
        # Shown in both languages: the person may not read the one on screen.
        if self.busy:
            messagebox.showinfo("Clicker Bot", "Dil, uygulama yeniden başlatılınca değişecek.\n"
                                               "The language changes when the app restarts.")
            return
        if messagebox.askyesno("Clicker Bot", "Dil, uygulama yeniden başlatılınca değişecek. Şimdi yeniden "
                                              "başlatılsın mı?\n\nThe language changes when the app restarts. "
                                              "Restart now?"):
            self.restart()

    def restart(self):
        if self.inspector is not None and not self.inspector.confirm_discard():
            return
        self.root.destroy()
        if getattr(sys, "frozen", False):  # the packaged Windows app
            os.execv(sys.executable, [sys.executable, *sys.argv[1:]])
        os.execv(sys.executable, [sys.executable, os.path.abspath(sys.argv[0]), *sys.argv[1:]])

    def close(self):
        if self.busy:
            messagebox.showinfo("Clicker Bot", t("Önce tarayıcıdaki Bitir veya Durdur düğmesini kullan."))
        elif self.inspector is None or self.inspector.confirm_discard():
            self.root.destroy()

    # ---- recordings and flows ----

    def primary_action(self):
        if self.busy:
            self.stop()
        elif self.mode.get() == "manual":
            self.create_flow()
        else:
            self.start(True)

    def stop(self):
        # Between two rounds of a repeat the last browser is closed and its control already stopped,
        # so the stop request itself decides.
        if self.busy and not self.user_stop.is_set():
            self.user_stop.set()
            if self.control:
                self.control.stop(reason="app")
            self.buttons[0].state(["disabled"])
            self.log(t("Durduruluyor…"))

    def open_recording(self, autoplay):
        filename = filedialog.askopenfilename(filetypes=recording_types())
        if filename:
            self.open_path(Path(filename), autoplay)

    def new_inspector(self, path, data):
        return RecordingInspector(self.root, path, data, lambda path, data: self.start(False, path, data),
                                  library=self.library)

    def collect(self, path):
        """Add a new recording or flow to the collection selected in the sidebar, if any."""
        name = self.collections_panel.selected_collection()
        if name and path.is_file():
            self.library.add(name, path)
            self.log(t("{name} koleksiyonuna eklendi: {stem}", name=name, stem=path.stem))

    def open_path(self, path, autoplay):
        if self.busy:
            return
        path = path.resolve()  # the same file opened from the sidebar or the file dialog compares equal
        inspector = self.inspector
        if inspector and inspector.path == path and inspector.dirty:
            inspector.deiconify()
            inspector.lift()
            if autoplay:
                self.start(False, path, inspector.data)
            return
        try:
            data = load_recording(path)
        except (OSError, ValueError) as exc:
            messagebox.showerror(t("Kayıt"), str(exc))
            return
        if inspector:
            if not inspector.confirm_discard():
                return
            inspector.destroy()
        self.inspector = self.new_inspector(path, data)
        if autoplay:
            self.start(False, path, data)

    def create_flow(self):
        """Save an empty flow for the starting URL and open it in the inspector to add steps."""
        address = self.url.get().strip()
        if not valid_url(address):
            self.reject_url()
            return
        if self.inspector and not self.inspector.confirm_discard():
            return
        filename = filedialog.asksaveasfilename(defaultextension=".json", filetypes=recording_types())
        if not filename:
            return
        path = Path(filename)
        data = {"url": address, "viewport": {"width": 1280, "height": 800}, "steps": [], "manual": True}
        try:
            # The save dialog has already asked before replacing an existing file.
            (overwrite_recording if path.exists() else save_recording)(path, data)
        except OSError as exc:
            messagebox.showerror(t("Akış"), str(exc))
            return
        if self.inspector:
            self.inspector.destroy()
        self.inspector = self.new_inspector(path, data)
        self.collect(path)
        self.inspector.show_message(t("Boş akış oluşturuldu. İlk adımı Adım ekle ile ekle."))
        self.log(t("Yeni akış oluşturuldu: {name}", name=path.name))

    # ---- running ----

    def start(self, recording, path=None, data=None):
        if self.busy:
            return
        repeat = (1, 0) if recording else self.repeat_choice()
        address = self.url.get().strip() if recording else None
        if recording:
            if not valid_url(address):
                self.reject_url()
                return
            if any(entry.get() for entry in self.fields) and urlsplit(address).scheme != "https":
                self.show_url_error(t("Hesap bilgileri için HTTPS adresi gir."))
                return
            path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=recording_types())
            if not path:
                return
        credentials = (dict(zip(("username", "password"), (entry.get() for entry in self.fields)))
                       if recording else {})
        if recording:
            self.fields[1].delete(0, "end")
        for entry in self.fields:
            entry.configure(state="disabled")
        self.url.configure(state="disabled")
        self.active_step = None
        inspector = self.inspector
        if inspector:
            inspector.set_busy(True)
            if not recording:
                inspector.detail.set("")
                inspector.table.selection_remove(*inspector.table.selection())
        cases = [(None, data)]
        if not recording:
            # One run per test scenario; a missing value stops here, before any browser opens.
            try:
                cases = playback_cases(data if data is not None else load_recording(Path(path)))
            except (OSError, ValueError) as exc:
                if inspector:
                    inspector.set_busy(False)
                self.enable_inputs()
                messagebox.showerror("Clicker Bot", str(exc))
                return
        self.recorded = Path(path) if recording else None
        self.launch(recording, repeat, Path(path), address, credentials, cases)

    def play_collection(self, name):
        """Play every recording of a collection in turn, each with all of its test data scenarios. A
        failing recording does not stop the others; a summary follows."""
        if self.busy:
            return
        paths = self.library.recordings(name)
        if not paths:
            messagebox.showinfo("Clicker Bot", t("{name} koleksiyonunda kayıt yok.", name=name))
            return
        plays = []
        for path in paths:
            try:
                plays.append((path, playback_cases(load_recording(path))))
            except (OSError, ValueError) as exc:  # reported as a failed recording when its turn comes
                plays.append((path, exc if path.is_file() else ValueError(t("Kayıt dosyası bulunamadı."))))
        for entry in self.fields:
            entry.configure(state="disabled")
        self.url.configure(state="disabled")
        self.active_step = None
        if self.inspector:
            self.inspector.set_busy(True)
        self.recorded = None
        self.launch(False, self.repeat_choice(), None, None, {}, None, suite=(name, plays))

    def launch(self, recording, repeat, path, address, credentials, cases, suite=None):
        """Mark the window busy, open the playback's block in the log and start the worker thread."""
        self.busy = True
        self.suite = suite is not None
        self.collections_panel.show_play_button()
        self.user_stop.clear()
        self.control = Control()
        self.buttons[0].configure(text="■   " + (t("Kaydı bitir") if recording else t("Oynatmayı durdur")))
        for button in self.buttons[1:]:
            button.state(["disabled"])
        self.status.set(t("Kaydediliyor") if recording else t("Oynatılıyor"))
        playback = {"speed": self.speed.get(), "headless": self.headless.get()}
        if recording:
            self.journal.playback(t("Kayıt · {address}", address=address), [path.name], heading_time())
        else:
            details = [t("Hız: {speed}", speed=t(SPEED_LABELS[playback["speed"]])),
                       t("tarayıcı penceresi açılmadan") if playback["headless"] else t("tarayıcı penceresinde")]
            if repeat[0] != 1:
                details.append(t("Tekrar: {how}", how=describe(*repeat)))
            title = (tn("{name} koleksiyonu · {count} kayıt", len(suite[1]), name=suite[0], count=len(suite[1]))
                     if suite else path.name)
            self.journal.playback(title, details, heading_time())
        args = (path, address, credentials, cases, {} if recording else playback, repeat, suite)
        threading.Thread(target=self.work, args=args, daemon=True).start()

    def work(self, path, address, credentials, cases, playback, repeat=(1, 0), suite=None):
        """Run on the worker thread: record, or play every test scenario, in rounds when repeating;
        report through self.events. suite (name, [(path, cases or the error that kept it from loading)])
        plays a collection's recordings in turn instead of path."""
        events = self.events
        journal = QueueJournal(events.put)
        last = {"step": None}
        rounds, pause = repeat
        started = time.monotonic()

        def report(message):
            events.put(("status", message))

        def on_step(index):
            last["step"] = index or last["step"]
            events.put(("step", index))

        def show_score(score):
            events.put(("score", copy.copy(score)))  # a snapshot: the worker keeps counting

        def stop_reason():
            return self.control.reason or ("app" if self.user_stop.is_set() else None)
        try:
            if address is not None:  # a recording
                run(path, address, report, data=cases[0][1], credentials=credentials, control=self.control,
                    on_step=on_step, **playback)
                return
            if suite is None and rounds == 1 and cases[0][0] is None:
                # A single playback without test data: a failure is an error dialog.
                score = Score(path.name, "run", 1)
                show_score(score)
                journal.item(path.stem)
                begun = time.monotonic()
                try:
                    if run(path, data=cases[0][1], status=report, control=self.control, on_step=on_step,
                           journal=journal, **playback):
                        score.passed = 1
                        journal.result("passed", steps=last["step"] or 0, seconds=time.monotonic() - begun)
                    else:
                        journal.result("stopped", step=last["step"], seconds=time.monotonic() - begun,
                                       reason=stop_reason())
                except Exception as exc:
                    score.failed = 1
                    journal.result("failed", step=last["step"], seconds=time.monotonic() - begun)
                    journal.failure(str(exc), getattr(exc, "screenshot", None))
                    raise
                finally:
                    show_score(score)
                return
            name, plays = suite if suite else (path.name, [(path, cases)])
            failed, halted, fresh = [], False, [True]
            tally = Tally(name, rounds)
            # The score counts rounds when repeating, else a collection's recordings or one file's scenarios.
            level = "round" if rounds != 1 else "recording" if suite else "scenario"
            score = Score(name, level, rounds if rounds != 1 else len(plays) if suite else len(cases))
            show_score(score)

            def count(at, failed_here):
                if level == at:
                    if failed_here:
                        score.failed += 1
                    else:
                        score.passed += 1
                    show_score(score)

            def where_now(round_number, position=None):
                """Where the run is, for the status badge: "Tur 2/5 · sepet (2/3)"."""
                parts = [round_caption(round_number, rounds)] if rounds != 1 else []
                if suite and position is not None:
                    parts.append(f"{plays[position][0].stem} ({position + 1}/{len(plays)})")
                return " · ".join(parts)

            def item_caption(recording, recording_cases, number):
                """A result line's caption: the recording in a collection, and the scenario when there is one."""
                scenario = (t("Senaryo {number}/{total}", number=number, total=len(recording_cases))
                            if number else "")
                return " · ".join(part for part in (recording.stem if suite else "", scenario) if part) \
                    or recording.stem

            def still_to_run(position, case_index):
                """Captions of what this round has not reached, from the given recording and scenario on."""
                captions = []
                for later, (recording, recording_cases) in enumerate(plays[position:]):
                    if isinstance(recording_cases, Exception):
                        captions.append(recording.stem)
                        continue
                    for number, _ in recording_cases[case_index if later == 0 else 0:]:
                        captions.append(item_caption(recording, recording_cases, number))
                return captions

            def wait(seconds):
                coming = round_caption(next_round[0], rounds)
                events.put(("progress", t("Turlar arası bekleme · sıradaki: {next}", next=coming)))
                journal.pause(seconds, coming)
                self.user_stop.wait(seconds)

            next_round = [1]

            def play_round(round_number):
                nonlocal halted
                next_round[0] = round_number + 1
                round_failed = recording_failed = False
                if rounds != 1:
                    journal.round(round_caption(round_number, rounds))

                def stop_here(position, case_index):
                    """Halted partway: what already failed still counts, as the summary counts it, and the
                    rest of the round is listed as not run."""
                    if recording_failed:
                        count("recording", True)
                    if round_failed:
                        count("round", True)
                    if suite or len(cases) > 1:
                        journal.not_run(still_to_run(position, case_index))
                    return False

                for position, (recording, recording_cases) in enumerate(plays):
                    recording_failed = False  # the one before is already counted
                    if self.user_stop.is_set():
                        return stop_here(position, 0)
                    progress = where_now(round_number, position)
                    if progress:
                        events.put(("progress", t("Oynatılıyor") + " · " + progress))
                    title = recording.stem if suite else ""
                    if isinstance(recording_cases, Exception):  # it could not be loaded: a failed recording
                        tally.fail(round_number, title, None, str(recording_cases))
                        journal.item(title)
                        journal.result("failed")
                        journal.failure(str(recording_cases))
                        events.put(("case_failed", (title, None, str(recording_cases), None)))
                        round_failed = True
                        count("recording", True)
                        continue
                    for case_index, (number, case) in enumerate(recording_cases):
                        if self.user_stop.is_set():
                            return stop_here(position, case_index)
                        if not fresh[0]:
                            self.control = Control()  # each run's closing browser stops its own control
                            # stop() may have signalled the old control just before; it sets user_stop
                            # first, so a stop from now on reaches the new control.
                            if self.user_stop.is_set():
                                return stop_here(position, case_index)
                        fresh[0] = False
                        scenario = (t("Senaryo {number}/{total}", number=number, total=len(recording_cases))
                                    if number else "")
                        where = " · ".join(part for part in (title, scenario) if part)
                        caption = " · ".join(part for part in (
                            round_caption(round_number, rounds) if rounds != 1 else "", where) if part)
                        journal.item(item_caption(recording, recording_cases, number))
                        last["step"] = None
                        begun = time.monotonic()
                        try:
                            if not run(recording, data=case, status=report, control=self.control,
                                       on_step=on_step, caption=caption, journal=journal, **playback):
                                halted = True  # Durdur, or the browser tab was closed
                                journal.result("stopped", step=last["step"], seconds=time.monotonic() - begun,
                                               reason=stop_reason())
                                return stop_here(position, case_index + 1)
                            journal.result("passed", steps=last["step"] or 0, seconds=time.monotonic() - begun)
                            count("scenario", False)
                        except Exception as exc:
                            failed.append((number, last["step"]))
                            screenshot = getattr(exc, "screenshot", None)
                            tally.fail(round_number, where, last["step"], str(exc), screenshot)
                            journal.result("failed", step=last["step"], seconds=time.monotonic() - begun)
                            journal.failure(str(exc), screenshot)
                            events.put(("case_failed", (caption, last["step"], str(exc), screenshot)))
                            recording_failed = round_failed = True
                            count("scenario", True)
                    count("recording", recording_failed)
                tally.completed += 1
                count("round", round_failed)
                return True

            repeat_rounds(rounds, pause, play_round, self.user_stop.is_set, wait)
            stopped = halted or self.user_stop.is_set()
            tally.stopped = stopped
            seconds = time.monotonic() - started
            if rounds != 1:
                events.put(("repeat_summary", (tally, seconds)))
            elif suite:
                events.put(("suite_summary", (tally, copy.copy(score), seconds)))
            else:
                events.put(("summary", (len(cases), failed, stopped, seconds)))
        except Exception as exc:
            # A single playback has already put its failure in the log; the dialog still shows it.
            events.put(("error", (str(exc), getattr(exc, "screenshot", None), address is None)))
        finally:
            events.put(("done", None))

    def update(self):
        """Apply the worker's reports on the Tk thread, ten times a second."""
        self.apply_events()
        self.tick = self.root.after(100, self.update)

    def apply_events(self):
        while not self.events.empty():
            kind, value = self.events.get()
            getattr(self, "on_" + kind)(value)

    def on_done(self, _):
        self.busy = False
        self.collections_panel.show_play_button()
        if self.recorded:  # nothing is written when a recording is cancelled
            self.collect(self.recorded)
        self.enable_inputs()
        if self.inspector:
            self.inspector.set_busy(False)
        if self.status.get() != self.failed:
            self.status.set(self.ready)
        self.buttons[0].configure(text=self.start_label())
        for button in self.buttons:
            button.state(["!disabled"])

    def on_step(self, index):
        self.active_step = index
        if index is not None and self.inspector and not self.suite:
            self.inspector.highlight(index)

    def on_case_failed(self, value):
        """A failed scenario or recording: its details are already in the log; the inspector shows it."""
        caption, step, message, screenshot = value
        if self.inspector and not self.suite:
            where = (t("{caption} · {step}. adımda hata", caption=caption, step=step) if step
                     else t("{caption} · hata", caption=caption))
            if step:
                self.inspector.highlight(step)
            self.inspector.show_message(f"{where} · {message}", error=True)
            self.inspector.show_screenshot(screenshot)
            self.inspector.deiconify()

    def on_summary(self, value):
        total, failed, stopped, seconds = value
        if failed:
            head = t("{total} senaryodan {passed} tanesi geçti. Başarısız senaryolar: {failed}.", total=total,
                     passed=total - len(failed), failed=", ".join(str(n) for n, _ in failed))
        elif stopped:
            head = t("Oynatma durduruldu; kalan senaryolar çalıştırılmadı.")
        else:
            head = t("{total} senaryonun hepsi geçti.", total=total)
        if failed and stopped:
            head += " " + t("Oynatma durduruldu; kalan senaryolar çalıştırılmadı.")
        self.journal.summary([head], ok=False if failed else None if stopped else True, seconds=seconds)
        if failed:
            self.status.set(self.failed)
            if self.inspector and failed[-1][1]:
                self.inspector.highlight(failed[-1][1])  # later rows moved the selection on
            messagebox.showerror("Clicker Bot", head + "\n\n" + t("Son hatanın ayrıntısı Kayıt adımları penceresinde."))

    def on_score(self, score):
        self.scoreboard.show(score)

    def on_suite_summary(self, value):
        tally, score, seconds = value
        if score.failed:
            text = tn("{name}: {total} kayıttan {passed} tanesi geçti, {failed} tanesi hata verdi.", score.total,
                      name=tally.name, total=score.total, passed=score.passed, failed=score.failed)
        elif tally.stopped:
            text = tn("{name}: {total} kayıttan {passed} tanesi geçti.", score.total, name=tally.name,
                      total=score.total, passed=score.passed)
        else:
            text = tn("{name}: {passed} kaydın hepsi geçti.", score.passed, name=tally.name, passed=score.passed)
        if tally.stopped:
            text += " " + t("Oynatma durduruldu; kalan kayıtlar çalıştırılmadı.")
        self.journal.summary([text, *first_lines(tally.failure_lines())], ok=outcome(tally), seconds=seconds)
        if tally.failures:
            self.status.set(self.failed)
            messagebox.showerror("Clicker Bot", "\n".join([text, *tally.failure_lines(SHOWN_FAILURES)]))

    def on_repeat_summary(self, value):
        tally, seconds = value
        self.journal.summary([tally.headline(), *first_lines(tally.failure_lines())], ok=outcome(tally),
                             seconds=seconds)
        if tally.failures:
            self.status.set(self.failed)
            messagebox.showerror("Clicker Bot", tally.summary(limit=SHOWN_FAILURES))

    def on_error(self, value):
        message, screenshot, logged = value
        if self.active_step is not None and self.inspector:
            self.inspector.highlight(self.active_step)
            self.inspector.show_message(t("{step}. adımda hata · {message}", step=self.active_step,
                                          message=message), error=True)
            self.inspector.show_screenshot(screenshot)
            self.inspector.deiconify()
        if not logged:  # a playback has put it under its recording already
            self.journal.failure(message, screenshot)
        if screenshot:
            message += "\n\n" + t("Ekran görüntüsü kaydedildi: {name}", name=screenshot.name)
        self.status.set(self.failed)
        messagebox.showerror("Clicker Bot", message)

    def on_journal(self, value):
        """A log call from the worker thread, applied on the Tk thread."""
        name, args, kwargs = value
        getattr(self.journal, name)(*args, **kwargs)

    def on_progress(self, text):
        """Where a repeat or a collection is, shown on the status badge."""
        if self.busy and self.status.get() != self.failed:
            self.status.set(text)

    def on_status(self, message):
        self.log(message)


def main():
    root = tk.Tk()
    root.title("Clicker Bot")
    if LOGO.is_file():
        root.logo = tk.PhotoImage(file=str(LOGO))  # kept on root so it lives as long as the window
        root.iconphoto(True, root.logo)
    theme.apply(root)  # picks the light or dark palette; everything below reads it
    if not terms.accepted():
        # Nothing else is built until the current terms of use are accepted.
        root.withdraw()
        if not terms.show_terms(root, require=True):
            root.destroy()
            return
        root.deiconify()
    MainWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
