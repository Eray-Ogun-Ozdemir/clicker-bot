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
from i18n import t
from mascot import Mascot
from inspector import RecordingInspector
from library import Library
from sidebar import CollectionsPanel
from flow_file import load_recording, overwrite_recording, playback_cases, save_recording
from recorder import SPEED_LABELS, SPEEDS, Control, run

def url_message():
    return t("http:// veya https:// ile başlayan bir URL gir. Örnek: https://example.com")


def main():
    root = tk.Tk()
    root.title("Clicker Bot")
    logo_path = Path(__file__).parent / "assets" / "logo.png"
    if logo_path.is_file():
        logo = tk.PhotoImage(file=str(logo_path))
        root.iconphoto(True, logo)
    theme.apply(root)  # picks the light or dark palette; everything below reads it
    if not terms.accepted():
        # Nothing else is built until the current terms of use are accepted.
        root.withdraw()
        if not terms.show_terms(root, require=True):
            root.destroy()
            return
        root.deiconify()
    white, ink, muted, red = theme.BG, theme.INK, theme.MUTED, theme.RED
    root.geometry("1000x700")
    root.minsize(800, 620)
    bar = tk.Frame(root, bg=theme.BAR)
    bar.pack(fill="x")
    for text, color, bold, padx in (("➤", red, False, (20, 0)), ("Clicker Bot", ink, True, (10, 0)),
                                    ("/", theme.SLASH, False, 14), (t("Çalışma alanım"), muted, False, 0)):
        tk.Label(bar, text=text, bg=theme.BAR, fg=color, pady=12,
                 font=(theme.FAMILY, 12, "bold" if bold else "normal")).pack(side="left", padx=padx)

    # "Görünüm" segmented control: follow the system, or keep the app light or dark.
    appearance = tk.Frame(bar, bg=theme.BAR)
    appearance.pack(side="right", padx=(16, 16))
    tk.Label(appearance, text=t("Görünüm"), bg=theme.BAR, fg=muted,
             font=(theme.FAMILY, 11)).pack(side="left", padx=(0, 8))
    segment_box, segments = theme.bordered(appearance, theme.BORDER, theme.BAR)
    segment_box.pack(side="left")
    appearance_options = {}
    for value, text in (("system", t("Sistem")), ("light", t("Açık")), ("dark", t("Koyu"))):
        option = tk.Label(segments, text=text, padx=10, pady=3, cursor="hand2", takefocus=1,
                          highlightthickness=1, highlightbackground=theme.BAR, highlightcolor=theme.RED)
        option.pack(side="left")
        for event in ("<Button-1>", "<Return>", "<space>"):
            option.bind(event, lambda _, v=value: theme.set_preference(root, v))
        appearance_options[value] = option

    def paint_appearance():
        for value, option in appearance_options.items():
            chosen = theme.PREFERENCE == value
            option.configure(bg=theme.SELECTED if chosen else theme.BAR, fg=theme.RED if chosen else theme.MUTED,
                             highlightbackground=theme.SELECTED if chosen else theme.BAR,
                             font=(theme.FAMILY, 11, "bold" if chosen else "normal"))
    paint_appearance()
    theme.on_palette_change(paint_appearance)

    # "Dil" segmented control: the choice is saved at once and applies after a restart.
    language_box = tk.Frame(bar, bg=theme.BAR)
    language_box.pack(side="right")
    tk.Label(language_box, text=t("Dil"), bg=theme.BAR, fg=muted,
             font=(theme.FAMILY, 11)).pack(side="left", padx=(0, 8))
    segment_box, segments = theme.bordered(language_box, theme.BORDER, theme.BAR)
    segment_box.pack(side="left")
    language_options = {}
    for code in i18n.LANGUAGES:
        option = tk.Label(segments, text=code.upper(), padx=10, pady=3, cursor="hand2", takefocus=1,
                          highlightthickness=1, highlightbackground=theme.BAR, highlightcolor=theme.RED)
        option.pack(side="left")
        for event in ("<Button-1>", "<Return>", "<space>"):
            option.bind(event, lambda _, c=code: choose_language(c))
        language_options[code] = option

    def paint_language():
        chosen_code = i18n.saved_language() or i18n.language()
        for code, option in language_options.items():
            chosen = code == chosen_code
            option.configure(bg=theme.SELECTED if chosen else theme.BAR, fg=theme.RED if chosen else theme.MUTED,
                             highlightbackground=theme.SELECTED if chosen else theme.BAR,
                             font=(theme.FAMILY, 11, "bold" if chosen else "normal"))
    paint_language()
    theme.on_palette_change(paint_language)

    def choose_language(code):
        if code == (i18n.saved_language() or i18n.language()):
            return
        i18n.set_language(code)
        paint_language()
        if code == i18n.language():
            return  # back to the language already on screen
        # Shown in both languages: the person may not read the one on screen.
        if busy:
            messagebox.showinfo("Clicker Bot", "Dil, uygulama yeniden başlatılınca değişecek.\n"
                                               "The language changes when the app restarts.")
            return
        if messagebox.askyesno("Clicker Bot", "Dil, uygulama yeniden başlatılınca değişecek. Şimdi yeniden "
                                              "başlatılsın mı?\n\nThe language changes when the app restarts. "
                                              "Restart now?"):
            restart()

    def restart():
        if inspector is not None and not inspector.confirm_discard():
            return
        root.destroy()
        if getattr(sys, "frozen", False):  # the packaged Windows app
            os.execv(sys.executable, [sys.executable, *sys.argv[1:]])
        os.execv(sys.executable, [sys.executable, os.path.abspath(sys.argv[0]), *sys.argv[1:]])
    tk.Frame(root, bg=theme.BORDER, height=1).pack(fill="x")
    body = tk.Frame(root, bg=white)
    body.pack(fill="both", expand=True)
    sidebar = tk.Frame(body, bg=theme.SIDEBAR, width=190)
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)
    tk.Label(sidebar, text=t("ÇALIŞMA ALANI"), bg=theme.SIDEBAR, fg=muted,
             font=(theme.FAMILY, 10, "bold"), padx=14, pady=18).pack(anchor="w")
    selected = tk.Frame(sidebar, bg=theme.SELECTED)
    selected.pack(fill="x")
    tk.Frame(selected, bg=red, width=3).pack(side="left", fill="y")
    tk.Label(selected, text="◍   " + t("Tarayıcı otomasyonu"), bg=theme.SELECTED, fg=ink,
             anchor="w", padx=12, pady=11).pack(side="left", fill="x", expand=True)
    library = Library()
    # open_path and busy are defined further down; the panel only calls them after start-up.
    collections_panel = CollectionsPanel(sidebar, library, lambda path, autoplay: open_path(path, autoplay),
                                         busy=lambda: busy)
    collections_panel.pack(fill="x")
    tk.Frame(body, bg=theme.BORDER, width=1).pack(side="left", fill="y")
    panel = ttk.Frame(body, padding=(24, 18))
    panel.pack(side="left", fill="both", expand=True)
    header = ttk.Frame(panel)
    header.pack(fill="x")
    mascot = Mascot(header)

    title = ttk.Frame(header)
    title.pack(side="left")
    ttk.Label(title, text="➤   " + t("MASAÜSTÜ YARDIMCISI"), foreground=muted,
              font=(theme.FAMILY, 10, "bold")).pack(anchor="w")
    ttk.Label(title, text="Clicker Bot", font=(theme.FAMILY, 38, "bold")).pack(anchor="w", pady=8)
    tk.Frame(title, width=34, height=3, bg=red).pack(anchor="w")
    tk.Frame(panel, height=1, bg=theme.BORDER).pack(fill="x", pady=(16, 18))

    def section(number, title):
        row = ttk.Frame(panel)
        row.pack(fill="x")
        badge = tk.Canvas(row, width=26, height=26, bg=white, highlightthickness=0)
        badge.pack(side="left")
        badge.create_oval(1, 1, 24, 24, outline=theme.BADGE_RING)
        badge.create_text(13, 13, text=number, fill=muted, font=(theme.FAMILY, 10))
        ttk.Label(row, text=title, font=(theme.FAMILY, 15, "bold")).pack(side="left", padx=8)

    section("01", t("Başlangıç URL’si"))
    # A 1px frame around a white box: Tk on macOS does not draw highlight borders reliably.
    field = tk.Frame(panel, bg=theme.FIELD_BORDER)
    field.pack(fill="x", pady=(12, 0))
    url_box = tk.Frame(field, bg=white)
    url_box.pack(fill="both", padx=1, pady=1)
    tk.Label(url_box, text="◎", fg=muted, bg=white).pack(side="left", padx=12)
    url = tk.Entry(url_box, relief="flat", bg=white, fg=ink, insertbackground=ink,
                   disabledbackground=theme.MUTED_SURFACE, disabledforeground=muted,
                   highlightthickness=0, font=(theme.FAMILY, 14))
    url.pack(side="left", fill="x", expand=True, ipady=11)
    hint = tk.Label(url, text="https://example.com", bg=white, fg=theme.HINT)
    hint.place(x=3, rely=0.5, anchor="w")
    hint.bind("<Button-1>", lambda _: url.focus_set())
    address_text = tk.StringVar()
    url.configure(textvariable=address_text)
    url_error = tk.Label(panel, bg=white, fg=red, anchor="w", font=(theme.FAMILY, 12))

    def show_url_error(message):
        url_error.configure(text="⚠  " + message)
        url_error.pack(after=field, fill="x", pady=(8, 0))
        field.configure(bg=theme.RED)

    def clear_url_error():
        url_error.pack_forget()
        field.configure(bg=theme.RED if root.focus_get() == url else theme.FIELD_BORDER)

    def valid_url(address):
        try:
            parsed = urlsplit(address)
            return parsed.scheme in ("http", "https") and bool(parsed.hostname)
        except ValueError:
            return False

    def show_hint(*_):
        clear_url_error()
        if address_text.get():
            hint.place_forget()
        else:
            hint.place(x=3, rely=0.5, anchor="w")
    address_text.trace_add("write", show_hint)

    def leave_url(_):
        address = address_text.get().strip()
        if address and not valid_url(address):
            show_url_error(url_message())
        elif not url_error.winfo_ismapped():
            field.configure(bg=theme.FIELD_BORDER)
    url.bind("<FocusIn>", lambda _: field.configure(bg=theme.RED))
    url.bind("<FocusOut>", leave_url)
    url.focus_set()
    ttk.Frame(panel, height=18).pack()
    section("02", t("Hazırlama yöntemi"))
    modes = ttk.Frame(panel)
    modes.pack(fill="x", pady=(10, 0))
    mode = tk.StringVar(value="record")  # "record": record in the browser; "manual": build steps by hand
    mode_cards = {}
    for column, (value, text) in enumerate((("record", t("Kaydederek hazırla")), ("manual", t("Manuel hazırla")))):
        modes.columnconfigure(column, weight=1, uniform="cards")
        card = tk.Frame(modes)
        card.grid(row=0, column=column, sticky="ew", padx=(0, 7) if column == 0 else (7, 0))
        label = tk.Label(card, anchor="w", padx=18, pady=20, cursor="hand2", takefocus=1)
        label.pack(fill="x", padx=1, pady=1)
        for widget in (card, label):
            widget.bind("<Button-1>", lambda _, v=value: choose_mode(v))
        for key in ("<Return>", "<space>"):
            label.bind(key, lambda _, v=value: choose_mode(v))
        mode_cards[value] = (card, label, text)

    def paint_modes():
        for value, (card, label, text) in mode_cards.items():
            chosen = mode.get() == value
            card.configure(bg=theme.SELECTED_BORDER if chosen else theme.BORDER)
            label.configure(text=("●    " if chosen else "○    ") + text,
                            bg=theme.CARD_SELECTED if chosen else theme.BG, fg=theme.RED if chosen else theme.MUTED)
    paint_modes()
    theme.on_palette_change(paint_modes)
    ttk.Frame(panel, height=14).pack()
    section("03", t("Hesap bilgileri · isteğe bağlı"))
    account = ttk.Frame(panel)
    account.pack(fill="x", pady=(6, 0))
    fields = []
    for column, label in enumerate((t("Kullanıcı adı / e-posta"), t("Parola"))):
        account.columnconfigure(column, weight=1, uniform="account")
        ttk.Label(account, text=label).grid(row=0, column=column, sticky="w", pady=(0, 5))
        holder, entry = theme.entry(account, show="•" if column else "")
        holder.grid(row=1, column=column, sticky="ew", padx=(0, 6) if not column else (6, 0))
        fields.append(entry)

    def start_label():
        return t("Akışı oluştur") if mode.get() == "manual" else t("Kaydı başlat")

    def account_state():
        # A manual flow has no login to record, so the account fields only apply to recording.
        return "disabled" if busy or mode.get() == "manual" else "normal"

    def choose_mode(value):
        if busy or mode.get() == value:
            return
        mode.set(value)
        paint_modes()
        buttons[0].configure(text=start_label())
        for field_entry in fields:
            field_entry.configure(state=account_state())
    READY, FAILED = t("Hazır"), t("Hata")  # the status badge compares its text with these
    status = tk.StringVar(value=READY)
    events = queue.Queue()
    busy = False

    inspector = None
    recorded = None  # the file a recording in progress will be saved to
    active_step = None
    control = None

    user_stop = threading.Event()  # Durdur in the app: also skips the test scenarios still to come

    def stop():
        if control and not control.stopped:
            user_stop.set()
            control.stop()
            buttons[0].state(["disabled"])
            log(t("Durduruluyor…"))

    def open_recording(autoplay):
        filename = filedialog.askopenfilename(filetypes=[(t("Bot kaydı"), "*.json")])
        if filename:
            open_path(Path(filename), autoplay)

    def new_inspector(path, data):
        return RecordingInspector(root, path, data, lambda path, data: start(False, path, data), library=library)

    def collect(path):
        """Add a new recording or flow to the collection selected in the sidebar, if any."""
        name = collections_panel.selected_collection()
        if name and path.is_file():
            library.add(name, path)
            log(t("{name} koleksiyonuna eklendi: {stem}", name=name, stem=path.stem))

    def open_path(path, autoplay):
        nonlocal inspector
        if busy:
            return
        path = path.resolve()  # the same file opened from the sidebar or the file dialog compares equal
        if inspector and inspector.path == path and inspector.dirty:
            inspector.deiconify()
            inspector.lift()
            if autoplay:
                start(False, path, inspector.data)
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
        inspector = new_inspector(path, data)
        if autoplay:
            start(False, path, data)

    def primary_action():
        if busy:
            stop()
        elif mode.get() == "manual":
            create_flow()
        else:
            start(True)

    def create_flow():
        """Save an empty flow for the starting URL and open it in the inspector to add steps."""
        nonlocal inspector
        address = url.get().strip()
        if not valid_url(address):
            mascot.move("fail")
            status.set(FAILED)
            show_url_error(url_message())
            url.focus_set()
            return
        if inspector and not inspector.confirm_discard():
            return
        filename = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[(t("Bot kaydı"), "*.json")])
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
        if inspector:
            inspector.destroy()
        inspector = new_inspector(path, data)
        collect(path)
        inspector.show_message(t("Boş akış oluşturuldu. İlk adımı Adım ekle ile ekle."))
        log(t("Yeni akış oluşturuldu: {name}", name=path.name))

    def start(recording, path=None, data=None):
        nonlocal busy, active_step, control, recorded
        if busy:
            return
        address = url.get().strip() if recording else None
        if recording:
            if not valid_url(address):
                mascot.move("fail")
                status.set(FAILED)
                show_url_error(url_message())
                url.focus_set()
                return
            if any(field.get() for field in fields) and urlsplit(address).scheme != "https":
                show_url_error(t("Hesap bilgileri için HTTPS adresi gir."))
                return
            path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[(t("Bot kaydı"), "*.json")])
            if not path:
                return
        credentials = dict(zip(("username", "password"), (field.get() for field in fields))) if recording else {}
        if recording:
            fields[1].delete(0, "end")
        for field_entry in fields:
            field_entry.configure(state="disabled")
        url.configure(state="disabled")
        active_step = None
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
                if inspector and recording is False:
                    inspector.set_busy(False)
                for field_entry in fields:
                    field_entry.configure(state=account_state())
                url.configure(state="normal")
                messagebox.showerror("Clicker Bot", str(exc))
                return
        busy = True
        recorded = Path(path) if recording else None
        user_stop.clear()
        control = Control()
        mascot.move("recording" if recording else "playing")
        buttons[0].configure(text="■   " + (t("Kaydı bitir") if recording else t("Oynatmayı durdur")))
        for button in buttons[1:]:
            button.state(["disabled"])
        status.set(t("Kaydediliyor") if recording else t("Oynatılıyor"))
        log(t("Tarayıcı açılıyor…"))

        playback = {"speed": speed.get(), "headless": headless.get()}
        if not recording and playback["headless"]:
            log(t("Tarayıcı penceresi açılmadan oynatılıyor; durdurmak için {button} düğmesini kullan.",
                  button=t("Oynatmayı durdur")))

        def worker():
            nonlocal control
            def report(msg):
                events.put(("status", msg))
            last = {"step": None}
            def on_step(index):
                last["step"] = index or last["step"]
                events.put(("step", index))
            try:
                if recording or cases[0][0] is None:  # a recording, or a playback without test data
                    run(Path(path), address, report, data=cases[0][1], credentials=credentials, control=control,
                        on_step=on_step, **({} if recording else playback))
                    return
                failed, halted = [], False
                for number, case in cases:
                    if user_stop.is_set():
                        break
                    if number > 1:
                        control = Control()  # each run's closing browser stops its own control
                    caption = t("Senaryo {number}/{total}", number=number, total=len(cases))
                    report(f"— {caption}")
                    last["step"] = None
                    try:
                        if not run(Path(path), data=case, status=report, control=control, on_step=on_step,
                                   caption=caption, **playback):
                            halted = True  # Durdur, or the browser tab was closed
                            break
                    except Exception as exc:
                        failed.append((number, last["step"]))
                        events.put(("case_failed", (caption, last["step"], str(exc),
                                                    getattr(exc, "screenshot", None))))
                events.put(("summary", (len(cases), failed, halted or user_stop.is_set())))
            except Exception as exc:
                events.put(("error", (str(exc), getattr(exc, "screenshot", None))))
            finally:
                events.put(("done", None))
        threading.Thread(target=worker, daemon=True).start()

    def update():
        nonlocal busy, active_step
        while not events.empty():
            kind, value = events.get()
            if kind == "done":
                busy = False
                if recorded:  # nothing is written when a recording is cancelled
                    collect(recorded)
                for field_entry in fields:
                    field_entry.configure(state=account_state())
                url.configure(state="normal")
                if inspector:
                    inspector.set_busy(False)
                if status.get() != FAILED:
                    mascot.move("idle")
                    status.set(READY)
                buttons[0].configure(text=start_label())
                for button in buttons:
                    button.state(["!disabled"])
            elif kind == "step":
                active_step = value
                if value is not None:
                    inspector.highlight(value)
            elif kind == "case_failed":
                caption, step, message, screenshot = value
                where = (t("{caption} · {step}. adımda hata", caption=caption, step=step) if step
                         else t("{caption} · hata", caption=caption))
                if inspector:
                    if step:
                        inspector.highlight(step)
                    inspector.show_message(f"{where} · {message}", error=True)
                    inspector.show_screenshot(screenshot)
                    inspector.deiconify()
                mascot.move("fail")
                log(f"{where}: {message}")
            elif kind == "summary":
                total, failed, stopped = value
                if stopped:
                    log(t("Oynatma durduruldu; kalan senaryolar çalıştırılmadı."))
                elif failed:
                    status.set(FAILED)
                    if inspector and failed[-1][1]:
                        inspector.highlight(failed[-1][1])  # later rows moved the selection on
                    message = t("{total} senaryodan {passed} tanesi geçti. Başarısız senaryolar: {failed}.\n\n"
                                "Son hatanın ayrıntısı Kayıt adımları penceresinde.",
                                total=total, passed=total - len(failed), failed=", ".join(str(n) for n, _ in failed))
                    log(message)
                    messagebox.showerror("Clicker Bot", message)
                else:
                    log(t("{total} senaryonun hepsi geçti.", total=total))
            elif kind == "error":
                message, screenshot = value
                if active_step is not None:
                    inspector.highlight(active_step)
                    inspector.show_message(t("{step}. adımda hata · {message}", step=active_step, message=message), error=True)
                    inspector.show_screenshot(screenshot)
                    inspector.deiconify()
                if screenshot:
                    message += "\n\n" + t("Ekran görüntüsü kaydedildi: {name}", name=screenshot.name)
                mascot.move("fail")
                status.set(FAILED)
                log(message)
                messagebox.showerror("Clicker Bot", message)
            else:
                log(value)
        root.after(100, update)

    # Playback options, saved at once and used by every playback, from here and from the inspector.
    options = ttk.Frame(panel)
    options.pack(fill="x", pady=(18, 0))
    tk.Label(options, text=t("Oynatma hızı"), bg=theme.BG, fg=muted,
             font=(theme.FAMILY, 11)).pack(side="left", padx=(0, 8))
    speed_box, speed_segments = theme.bordered(options, theme.BORDER, theme.BG)
    speed_box.pack(side="left")
    speed = tk.StringVar(value=theme.read_setting("playbackSpeed") if theme.read_setting("playbackSpeed")
                         in SPEEDS else "normal")
    speed_options = {}
    for key in SPEEDS:
        option = tk.Label(speed_segments, text=t(SPEED_LABELS[key]), padx=10, pady=3, cursor="hand2", takefocus=1,
                          highlightthickness=1, highlightbackground=theme.BG, highlightcolor=theme.RED)
        option.pack(side="left")
        for event in ("<Button-1>", "<Return>", "<space>"):
            option.bind(event, lambda _, k=key: choose_speed(k))
        speed_options[key] = option

    def paint_speed():
        for key, option in speed_options.items():
            chosen = key == speed.get()
            option.configure(bg=theme.SELECTED if chosen else theme.BG, fg=theme.RED if chosen else theme.MUTED,
                             highlightbackground=theme.SELECTED if chosen else theme.BG,
                             font=(theme.FAMILY, 11, "bold" if chosen else "normal"))

    def choose_speed(key):
        speed.set(key)
        paint_speed()
        save_option("playbackSpeed", key)

    def save_option(key, value):
        try:
            theme.save_setting(key, value)
        except OSError:
            pass  # cannot write the settings file: keep the choice for this session
    paint_speed()
    theme.on_palette_change(paint_speed)
    headless = tk.BooleanVar(value=theme.read_setting("headless") is True)
    ttk.Checkbutton(options, text=t("Tarayıcıyı göstermeden oynat"), variable=headless,
                    command=lambda: save_option("headless", headless.get())).pack(side="right")

    actions = ttk.Frame(panel)
    actions.pack(fill="x", pady=(16, 0))
    buttons = [ttk.Button(actions, style="Primary.TButton", text=t("Kaydı başlat"), command=lambda: primary_action()),
               ttk.Button(tk.Frame(actions, bg=theme.BORDER), style="Outline.TButton", text=t("Kayıt dosyasını oynat"),
                          command=lambda: open_recording(True)),
               ttk.Button(actions, style="Text.TButton", text=t("Kaydı incele"), command=lambda: open_recording(False))]
    actions.rowconfigure(0, minsize=48)
    for col, button in enumerate(buttons):
        actions.columnconfigure(col * 2, weight=1, uniform="actions")
        if button.master is actions:
            button.grid(row=0, column=col * 2, sticky="nsew")
        else:  # outlined button: its frame supplies the 1px border
            button.master.grid(row=0, column=col * 2, sticky="nsew")
            button.pack(fill="both", expand=True, padx=1, pady=1)
        if col < len(buttons) - 1:
            actions.columnconfigure(col * 2 + 1, minsize=14)
    journal = tk.Frame(sidebar, bg=white, highlightbackground=theme.BORDER, highlightthickness=1)
    journal.pack(fill="both", expand=True, padx=7, pady=16)
    tk.Label(journal, text="∿    " + t("İşlem günlüğü"), bg=theme.MUTED_SURFACE, fg=ink,
             anchor="w", padx=14, pady=8).pack(fill="x")
    history = tk.Text(journal, height=3, width=1, bg=white, fg=ink, wrap="word",
                      relief="flat", highlightthickness=0, padx=12, pady=8, state="disabled")
    history.pack(fill="both", expand=True)
    empty = tk.Label(history, text=t("Henüz bir işlem yok."), bg=white, fg=muted)
    empty.place(relx=.5, rely=.5, anchor="center")

    def log(message):
        empty.place_forget()
        history.configure(state="normal")
        history.insert("end", message + "\n")
        history.see("end")
        history.configure(state="disabled")

    ttk.Frame(panel).pack(fill="both", expand=True)
    tk.Frame(panel, height=1, bg=theme.BORDER).pack(fill="x")
    footer = ttk.Frame(panel)
    footer.pack(fill="x", pady=(10, 0))
    ttk.Label(footer, text=t("Durum"), foreground=muted).pack(side="left")
    badge = tk.Label(footer, padx=8, pady=3)
    badge.pack(side="left", padx=8)
    holder, _ = theme.button(footer, t("Kullanım koşulları"), lambda: terms.show_terms(root), "Text", "Small.")
    holder.pack(side="right")

    def paint_status(*_):
        ready = status.get() == READY
        badge.configure(text="● " + status.get(), bg=theme.SUCCESS_SURFACE if ready else theme.SELECTED,
                        fg=theme.SUCCESS if ready else theme.RED)
    status.trace_add("write", paint_status)
    paint_status()

    def close():
        if busy:
            messagebox.showinfo("Clicker Bot", t("Önce tarayıcıdaki Bitir veya Durdur düğmesini kullan."))
        elif inspector is None or inspector.confirm_discard():
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)
    update()
    root.mainloop()


if __name__ == "__main__":
    main()
