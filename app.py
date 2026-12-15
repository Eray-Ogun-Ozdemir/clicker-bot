"""The main window: starting URL, preparation mode, account details, playback options, the log and
the collections sidebar. Recording and playback run on a worker thread that reports through a queue."""
import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlsplit

import i18n
import terms
import theme
from flow_file import load_recording, overwrite_recording, playback_cases, save_recording
from i18n import t
from inspector import RecordingInspector
from library import Library
from mascot import Mascot
from recorder import SPEED_LABELS, SPEEDS, Control, run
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
        self.collections_panel = CollectionsPanel(self.sidebar, self.library, self.open_path, busy=lambda: self.busy)
        self.collections_panel.pack(fill="x")

    def build_header(self):
        header = ttk.Frame(self.panel)
        header.pack(fill="x")
        self.mascot = Mascot(header)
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
        self.headless = tk.BooleanVar(value=theme.read_setting("headless") is True)
        ttk.Checkbutton(options, text=t("Tarayıcıyı göstermeden oynat"), variable=self.headless,
                        command=lambda: save_option("headless", self.headless.get())).pack(side="right")
        self.build_repeat_options()

    def build_repeat_options(self):
        """Tekrar: once, a number of rounds, or until stopped, with a pause between rounds."""
        row = ttk.Frame(self.panel)
        row.pack(fill="x", pady=(10, 0))
        saved = theme.read_setting("repeat")
        self.repeat = tk.StringVar(value=saved if saved in REPEAT_MODES else "once")
        chooser, self.paint_repeat = theme.segmented(
            row, t("Tekrar"), [(key, t(label)) for key, label in REPEAT_MODES.items()], self.repeat.get,
            self.choose_repeat)
        chooser.pack(side="left")
        self.repeat_fields = tk.Frame(row, bg=theme.BG)
        theme.on_palette_change(lambda: self.repeat_fields.configure(bg=theme.BG))
        self.count_holder, self.repeat_count = theme.entry(
            self.repeat_fields, str(theme.read_setting("repeatCount") or 10), width=6, justify="right")
        self.count_label = ttk.Label(self.repeat_fields, text=t("tur"), foreground=theme.MUTED)
        pause_box = ttk.Frame(self.repeat_fields)
        pause_box.pack(side="right")
        ttk.Label(pause_box, text=t("Turlar arası bekleme (sn)"), foreground=theme.MUTED).pack(side="left",
                                                                                           padx=(16, 8))
        holder, self.repeat_pause = theme.entry(
            pause_box, str(theme.read_setting("repeatPause") or 0), width=5, justify="right")
        holder.pack(side="left")
        for field in (self.repeat_count, self.repeat_pause):
            field.bind("<FocusOut>", lambda _: self.save_repeat_fields(), add="+")
            field.bind("<Return>", lambda _: self.save_repeat_fields(), add="+")
        self.show_repeat_fields()

    def show_repeat_fields(self):
        mode = self.repeat.get()
        self.count_holder.pack_forget()
        self.count_label.pack_forget()
        if mode == "once":
            self.repeat_fields.pack_forget()
            return
        self.repeat_fields.pack(side="left", padx=(12, 0), fill="x", expand=True)
        if mode == "count":
            self.count_holder.pack(side="left")
            self.count_label.pack(side="left", padx=(6, 0))

    def choose_repeat(self, key):
        self.repeat.set(key)
        self.paint_repeat()
        self.show_repeat_fields()
        save_option("repeat", key)

    def save_repeat_fields(self):
        """Keep valid values typed in the repeat fields; wrong ones are reported when a playback starts."""
        for key, field, parse in (("repeatCount", self.repeat_count, parse_rounds),
                                  ("repeatPause", self.repeat_pause, parse_pause)):
            try:
                value = parse(field.get())
            except ValueError:
                continue
            if value is not None:
                save_option(key, value)

    def repeat_choice(self):
        """(rounds, pause) for the next playback: rounds is 1, a number, or None for until stopped.
        Raises ValueError for a wrong number."""
        mode = self.repeat.get()
        if mode == "once":
            return 1, 0
        self.save_repeat_fields()
        rounds = parse_rounds(self.repeat_count.get()) if mode == "count" else None
        return rounds, parse_pause(self.repeat_pause.get())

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
        self.history = tk.Text(journal, height=3, width=1, bg=theme.BG, fg=theme.INK, wrap="word",
                               relief="flat", highlightthickness=0, padx=12, pady=8, state="disabled")
        self.history.pack(fill="both", expand=True)
        self.empty = tk.Label(self.history, text=t("Henüz bir işlem yok."), bg=theme.BG, fg=theme.MUTED)
        self.empty.place(relx=.5, rely=.5, anchor="center")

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
        self.empty.place_forget()
        self.history.configure(state="normal")
        self.history.insert("end", message + "\n")
        self.history.see("end")
        self.history.configure(state="disabled")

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
        self.mascot.move("fail")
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
                self.control.stop()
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
        repeat = (1, 0)
        if not recording:
            try:
                repeat = self.repeat_choice()
            except ValueError as exc:
                messagebox.showerror("Clicker Bot", str(exc))
                return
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
        self.busy = True
        self.recorded = Path(path) if recording else None
        self.user_stop.clear()
        self.control = Control()
        self.mascot.move("recording" if recording else "playing")
        self.buttons[0].configure(text="■   " + (t("Kaydı bitir") if recording else t("Oynatmayı durdur")))
        for button in self.buttons[1:]:
            button.state(["disabled"])
        self.status.set(t("Kaydediliyor") if recording else t("Oynatılıyor"))
        self.log(t("Tarayıcı açılıyor…"))
        playback = {"speed": self.speed.get(), "headless": self.headless.get()}
        if not recording and playback["headless"]:
            self.log(t("Tarayıcı penceresi açılmadan oynatılıyor; durdurmak için {button} düğmesini kullan.",
                       button=t("Oynatmayı durdur")))
        if repeat[0] != 1:
            self.log(t("Tekrar: {how}.", how=describe(*repeat)))
        args = (Path(path), address, credentials, cases, {} if recording else playback, repeat)
        threading.Thread(target=self.work, args=args, daemon=True).start()

    def work(self, path, address, credentials, cases, playback, repeat=(1, 0)):
        """Run on the worker thread: record, or play every test scenario, in rounds when repeating;
        report through self.events."""
        events = self.events
        last = {"step": None}
        rounds, pause = repeat

        def report(message):
            events.put(("status", message))

        def on_step(index):
            last["step"] = index or last["step"]
            events.put(("step", index))
        try:
            if address is not None or (rounds == 1 and cases[0][0] is None):
                # A recording, or a single playback without test data: a failure is an error dialog.
                run(path, address, report, data=cases[0][1], credentials=credentials, control=self.control,
                    on_step=on_step, **playback)
                return
            failed, halted, fresh = [], False, [True]
            tally = Tally(path.name, rounds)

            def play_round(round_number):
                nonlocal halted
                for number, case in cases:
                    if self.user_stop.is_set():
                        return False
                    if not fresh[0]:
                        self.control = Control()  # each run's closing browser stops its own control
                    fresh[0] = False
                    scenario = t("Senaryo {number}/{total}", number=number, total=len(cases)) if number else ""
                    caption = " · ".join(part for part in (
                        round_caption(round_number, rounds) if rounds != 1 else "", scenario) if part)
                    report(f"— {caption}")
                    last["step"] = None
                    try:
                        if not run(path, data=case, status=report, control=self.control, on_step=on_step,
                                   caption=caption, **playback):
                            halted = True  # Durdur, or the browser tab was closed
                            return False
                    except Exception as exc:
                        failed.append((number, last["step"]))
                        tally.fail(round_number, scenario, last["step"], str(exc))
                        events.put(("case_failed", (caption, last["step"], str(exc),
                                                    getattr(exc, "screenshot", None))))
                tally.completed += 1
                return True

            repeat_rounds(rounds, pause, play_round, self.user_stop.is_set, self.user_stop.wait)
            stopped = halted or self.user_stop.is_set()
            if rounds == 1:
                events.put(("summary", (len(cases), failed, stopped)))
            else:
                tally.stopped = stopped
                events.put(("repeat_summary", tally))
        except Exception as exc:
            events.put(("error", (str(exc), getattr(exc, "screenshot", None))))
        finally:
            events.put(("done", None))

    def update(self):
        """Apply the worker's reports on the Tk thread, ten times a second."""
        while not self.events.empty():
            kind, value = self.events.get()
            getattr(self, "on_" + kind)(value)
        self.root.after(100, self.update)

    def on_done(self, _):
        self.busy = False
        if self.recorded:  # nothing is written when a recording is cancelled
            self.collect(self.recorded)
        self.enable_inputs()
        if self.inspector:
            self.inspector.set_busy(False)
        if self.status.get() != self.failed:
            self.mascot.move("idle")
            self.status.set(self.ready)
        self.buttons[0].configure(text=self.start_label())
        for button in self.buttons:
            button.state(["!disabled"])

    def on_step(self, index):
        self.active_step = index
        if index is not None and self.inspector:
            self.inspector.highlight(index)

    def on_case_failed(self, value):
        caption, step, message, screenshot = value
        where = (t("{caption} · {step}. adımda hata", caption=caption, step=step) if step
                 else t("{caption} · hata", caption=caption))
        if self.inspector:
            if step:
                self.inspector.highlight(step)
            self.inspector.show_message(f"{where} · {message}", error=True)
            self.inspector.show_screenshot(screenshot)
            self.inspector.deiconify()
        self.mascot.move("fail")
        self.log(f"{where}: {message}")

    def on_summary(self, value):
        total, failed, stopped = value
        if stopped:
            self.log(t("Oynatma durduruldu; kalan senaryolar çalıştırılmadı."))
        elif failed:
            self.status.set(self.failed)
            if self.inspector and failed[-1][1]:
                self.inspector.highlight(failed[-1][1])  # later rows moved the selection on
            message = t("{total} senaryodan {passed} tanesi geçti. Başarısız senaryolar: {failed}.\n\n"
                        "Son hatanın ayrıntısı Kayıt adımları penceresinde.",
                        total=total, passed=total - len(failed), failed=", ".join(str(n) for n, _ in failed))
            self.log(message)
            messagebox.showerror("Clicker Bot", message)
        else:
            self.log(t("{total} senaryonun hepsi geçti.", total=total))

    def on_repeat_summary(self, tally):
        self.log(tally.summary())
        if tally.failures:
            self.status.set(self.failed)
            messagebox.showerror("Clicker Bot", tally.summary(limit=SHOWN_FAILURES))

    def on_error(self, value):
        message, screenshot = value
        if self.active_step is not None and self.inspector:
            self.inspector.highlight(self.active_step)
            self.inspector.show_message(t("{step}. adımda hata · {message}", step=self.active_step,
                                          message=message), error=True)
            self.inspector.show_screenshot(screenshot)
            self.inspector.deiconify()
        if screenshot:
            message += "\n\n" + t("Ekran görüntüsü kaydedildi: {name}", name=screenshot.name)
        self.mascot.move("fail")
        self.status.set(self.failed)
        self.log(message)
        messagebox.showerror("Clicker Bot", message)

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
