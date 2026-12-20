"""The sidebar's ZAMANLAMALAR list and the dialog that sets up a schedule (schedule.py)."""
import subprocess
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

import schedule as plan
import theme
from i18n import t
from logview import open_file
from recorder import SPEED_LABELS

KINDS = {"daily": "Günde bir kez", "interval": "Aralıklarla"}
REFRESH_MS = 30_000


class ScheduleDialog(simpledialog.Dialog):
    """Set up or change one schedule. result is the checked schedule, or None when cancelled."""

    def __init__(self, parent, collections, schedule):
        self.collections = collections
        self.schedule = dict(schedule)
        self.kind = self.schedule.get("kind", "daily")
        self.speed = self.schedule.get("speed", "normal")
        super().__init__(parent, title=t("Zamanlama"))

    def label(self, parent, text, **grid):
        widget = tk.Label(parent, text=text, bg=theme.BG, fg=theme.INK, font=theme.font(12, True))
        widget.grid(sticky="w", pady=(12, 6), **grid)
        return widget

    def body(self, master):
        self.configure(bg=theme.BG)
        master.configure(bg=theme.BG, padx=10, pady=6)
        master.pack_configure(fill="both", expand=True)
        tk.Label(master, text=t("Zamanlama"), bg=theme.BG, fg=theme.INK, font=theme.font(17, True)).pack(anchor="w")
        theme.divider(master, pady=(10, 4))
        tk.Label(master, text=t("Koleksiyon tarayıcı penceresi açılmadan oynatılır; uygulama kapalıyken de, "
                                "bilgisayar açık, uyanık ve oturumun açıkken çalışır. Uykudaki ya da kapalı bilgisayarda "
                                "çalışmaz. Her koşu bir rapor bırakır, "
                                "hata olursa bildirim gelir."),
                 bg=theme.BG, fg=theme.MUTED, font=theme.font(12), justify="left", wraplength=460).pack(anchor="w")
        form = tk.Frame(master, bg=theme.BG)
        form.pack(fill="x")
        self.label(form, t("Koleksiyon"), row=0, column=0, columnspan=4)
        self.collection = ttk.Combobox(form, values=self.collections, state="readonly", width=34)
        self.collection.set(self.schedule.get("collection") or (self.collections[0] if self.collections else ""))
        self.collection.grid(row=1, column=0, columnspan=4, sticky="w")

        self.label(form, t("Ne zaman"), row=2, column=0, columnspan=4)
        chooser, self.paint_kind = theme.segmented(form, "", [(k, t(v)) for k, v in KINDS.items()],
                                                   lambda: self.kind, self.choose_kind)
        chooser.grid(row=3, column=0, columnspan=4, sticky="w")
        self.when = tk.Frame(form, bg=theme.BG)
        self.when.grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))
        self.daily = tk.Frame(self.when, bg=theme.BG)
        tk.Label(self.daily, text=t("Saat"), bg=theme.BG, fg=theme.MUTED, font=theme.font(12)).pack(side="left")
        holder, self.at = theme.entry(self.daily, self.schedule.get("at", "09:00"), width=6, justify="center")
        holder.pack(side="left", padx=(8, 0))
        self.interval = tk.Frame(self.when, bg=theme.BG)
        self.every_names = [plan.every_text(minutes) for minutes in plan.INTERVALS]
        self.every = ttk.Combobox(self.interval, values=self.every_names, state="readonly", width=16)
        self.every.set(plan.every_text(self.schedule.get("every", 30)))
        self.every.pack(anchor="w")
        window = self.schedule.get("window")
        self.windowed = tk.BooleanVar(value=bool(window))
        span = tk.Frame(self.interval, bg=theme.BG)
        span.pack(anchor="w", pady=(10, 0))
        ttk.Checkbutton(span, text=t("Yalnızca şu saatler arasında"), variable=self.windowed,
                        command=self.enable_window).pack(side="left")
        holder, self.start = theme.entry(span, (window or ["09:00", "18:00"])[0], width=6, justify="center")
        holder.pack(side="left", padx=(10, 0))
        tk.Label(span, text="–", bg=theme.BG, fg=theme.MUTED).pack(side="left", padx=6)
        holder, self.end = theme.entry(span, (window or ["09:00", "18:00"])[1], width=6, justify="center")
        holder.pack(side="left")

        self.label(form, t("Günler"), row=5, column=0, columnspan=4)
        days = tk.Frame(form, bg=theme.BG)
        days.grid(row=6, column=0, columnspan=4, sticky="w")
        chosen = self.schedule.get("days", plan.EVERY_DAY)
        self.days = [tk.BooleanVar(value=day in chosen) for day in range(7)]
        for day, variable in enumerate(self.days):
            ttk.Checkbutton(days, text=t(plan.DAYS[day]), variable=variable).pack(side="left", padx=(0, 8))

        self.label(form, t("Oynatma hızı"), row=7, column=0, columnspan=4)
        speed, self.paint_speed = theme.segmented(form, "", [(k, t(v)) for k, v in SPEED_LABELS.items()],
                                                  lambda: self.speed, self.choose_speed)
        speed.grid(row=8, column=0, columnspan=4, sticky="w")
        self.error = tk.Label(master, bg=theme.BG, fg=theme.RED, font=theme.font(12), anchor="w", justify="left",
                              wraplength=460)
        self.choose_kind(self.kind)
        return self.at if self.kind == "daily" else None

    def choose_kind(self, kind):
        self.kind = kind
        self.paint_kind()
        self.daily.pack_forget()
        self.interval.pack_forget()
        (self.daily if kind == "daily" else self.interval).pack(anchor="w")
        self.enable_window()

    def choose_speed(self, speed):
        self.speed = speed
        self.paint_speed()

    def enable_window(self):
        for field in (self.start, self.end):
            field.configure(state="normal" if self.windowed.get() else "disabled")
        self.error.pack_forget()

    def buttonbox(self):
        box = tk.Frame(self, bg=theme.BG, padx=20, pady=16)
        box.pack(fill="x")
        save, _ = theme.button(box, t("Kaydet"), self.ok, "Primary", "Medium.")
        save.pack(side="right")
        cancel, _ = theme.button(box, t("İptal"), self.cancel, "Outline", "Medium.")
        cancel.pack(side="right", padx=(0, 8))
        self.bind("<Escape>", self.cancel)

    def chosen(self):
        """The schedule as the fields show it, not yet checked."""
        result = {**self.schedule, "collection": self.collection.get(), "kind": self.kind, "speed": self.speed,
                  "days": [day for day, variable in enumerate(self.days) if variable.get()]}
        if self.kind == "daily":
            result["at"] = self.at.get()
        else:
            result["every"] = plan.INTERVALS[self.every_names.index(self.every.get())]
            result["window"] = [self.start.get(), self.end.get()] if self.windowed.get() else None
        return result

    def validate(self):
        try:
            self.result = plan.check(self.chosen())
        except ValueError as exc:
            self.error.configure(text=f"⚠  {exc}")
            self.error.pack(anchor="w", fill="x", pady=(10, 0))
            return False
        return True


def last_run_text(result):
    if not result:
        return t("Henüz çalışmadı.")
    try:
        when = datetime.fromisoformat(result["time"]).strftime("%d.%m %H:%M")
    except (KeyError, TypeError, ValueError):
        when = "?"
    mark = "✓" if result.get("ok") else "✕" if result.get("ok") is False else "■"
    return t("Son koşu: {when} {mark} {summary}", when=when, mark=mark, summary=result.get("summary", "")).strip()


class SchedulesPanel(tk.Frame):
    """ZAMANLAMALAR: every schedule, paused ones marked; the selected one's details under the list."""

    def __init__(self, parent, schedules, library, system=None):
        super().__init__(parent, bg=theme.SIDEBAR)
        self.schedules = schedules
        self.library = library
        self.system = system  # the operating system's scheduler; None picks it on first use
        self.items = {}  # tree item id -> schedule id
        header = tk.Frame(self, bg=theme.SIDEBAR)
        header.pack(fill="x", padx=(14, 7), pady=(18, 4))
        tk.Label(header, text=t("ZAMANLAMALAR"), bg=theme.SIDEBAR, fg=theme.MUTED,
                 font=theme.font(10, True)).pack(side="left")
        holder, _ = theme.button(header, "+", lambda: self.new_schedule(), "Text", "Small.")
        holder.configure(bg=theme.SIDEBAR)
        holder.pack(side="right")
        self.tree = ttk.Treeview(self, show="tree", selectmode="browse", style="Sidebar.Treeview", height=4)
        self.tree.pack(fill="x", padx=(7, 7))
        self.details = tk.Label(self, bg=theme.SIDEBAR, fg=theme.MUTED, font=theme.font(11), justify="left",
                                anchor="w", wraplength=165)
        self.report_holder, self.report_button = theme.button(self, t("Son raporu aç"), self.open_report,
                                                              "Outline", "Small.")
        self.empty = tk.Label(self, text=t("Henüz zamanlama yok.\n+ ile bir tane kur."), bg=theme.SIDEBAR,
                              fg=theme.HINT, font=theme.font(11), justify="left")
        self.menu = tk.Menu(self, tearoff=False)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_details(), add="+")
        self.tree.bind("<Double-1>", lambda e: self.edit(self.items.get(self.tree.identify_row(e.y))))
        for key in ("<Delete>", "<BackSpace>"):
            self.tree.bind(key, lambda e: self.remove(self.selected()))
        for button in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):
            self.tree.bind(button, self.show_menu)
        schedules.on_change(self.refresh)
        theme.on_palette_change(self.refresh)
        self.timer = self.after(REFRESH_MS, self.tick)
        self.bind("<Destroy>", lambda e: e.widget is self and self.after_cancel(self.timer), add="+")
        self.refresh()

    def scheduler(self):
        if self.system is None:
            self.system = plan.scheduler()
        return self.system

    def tick(self):
        self.show_details()  # a scheduled run may have finished meanwhile
        self.timer = self.after(REFRESH_MS, self.tick)

    # Contents

    def refresh(self):
        chosen = self.selected()
        self.tree.delete(*self.tree.get_children())
        self.items = {}
        self.tree.tag_configure("paused", foreground=theme.HINT)
        for item in self.schedules.items:
            text = ("⏸  " if item["paused"] else "◷  ") + item["collection"]
            node = self.tree.insert("", "end", text=text, tags=("paused",) if item["paused"] else ())
            self.items[node] = item["id"]
            if item["id"] == chosen:
                self.tree.selection_set(node)
                self.tree.focus(node)
        if self.items:
            self.empty.pack_forget()
        else:
            self.empty.pack(anchor="w", padx=14, pady=(4, 0))
        self.show_details()

    def selected(self):
        return self.items.get(self.tree.focus()) if self.tree.selection() else None

    def show_details(self):
        item = self.schedules.get(self.selected() or "")
        self.details.pack_forget()
        self.report_holder.pack_forget()
        if item is None:
            return
        last = plan.last_run(item["id"])
        lines = [plan.describe(item)]
        if item["paused"]:
            lines.append(t("Duraklatıldı"))
        lines.append(last_run_text(last))
        self.details.configure(text="\n".join(lines), fg=theme.RED if last and last.get("ok") is False
                               else theme.MUTED)
        self.details.pack(fill="x", padx=14, pady=(6, 0))
        if last and last.get("report") and Path(last["report"]).is_file():
            self.report_holder.pack(fill="x", padx=14, pady=(6, 0))

    # Actions

    def ask(self, schedule):
        names = self.library.names()
        if not names:
            messagebox.showinfo(t("Zamanlama"), t("Önce bir koleksiyon oluştur ve içine kayıt ekle."), parent=self)
            return None
        return ScheduleDialog(self.winfo_toplevel(), names, schedule).result

    def save(self, schedule):
        """Save a schedule and hand it to the operating system; False with a message when that fails."""
        try:
            plan.apply(schedule, self.scheduler())
        except (OSError, ValueError) as exc:
            messagebox.showerror(t("Zamanlama kurulamadı"), str(exc), parent=self)
            return False
        self.schedules.put(schedule)
        return True

    def new_schedule(self, collection=None):
        schedule = self.ask({"collection": collection} if collection else {})
        if schedule and self.save(schedule):
            self.select(schedule["id"])

    def edit(self, schedule_id):
        item = self.schedules.get(schedule_id or "")
        if item:
            changed = self.ask(item)
            if changed:
                self.save(changed)

    def toggle_pause(self, schedule_id):
        item = self.schedules.get(schedule_id or "")
        if item:
            self.save({**item, "paused": not item["paused"]})

    def run_now(self, schedule_id):
        """Start the scheduled run now, as the operating system would, but whatever the time."""
        try:
            subprocess.Popen(plan.program() + [schedule_id, "--now"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **plan.hidden())
        except OSError as exc:
            messagebox.showerror(t("Zamanlama"), str(exc), parent=self)
            return
        self.details.configure(text=self.details.cget("text") + "\n" + t("Başlatıldı; bitince sonuç burada görünür."))

    def remove(self, schedule_id, ask=True):
        item = self.schedules.get(schedule_id or "")
        if item is None:
            return
        if ask and not messagebox.askyesno(
                t("Zamanlamayı sil"), t("{name} için {when} zamanlaması silinecek. Raporlar silinmez. Devam edilsin mi?",
                                        name=item["collection"], when=plan.describe(item)), parent=self):
            return
        try:
            self.scheduler().remove(item["id"])
        except (OSError, ValueError):
            pass  # nothing installed on this system; the saved schedule still goes
        plan.forget_runs(item["id"])
        self.schedules.remove(item["id"])

    def remove_collection(self, name):
        for item in self.schedules.of_collection(name):
            self.remove(item["id"], ask=False)

    def open_report(self):
        last = plan.last_run(self.selected() or "")
        if last and last.get("report"):
            open_file(Path(last["report"]), parent=self)

    def select(self, schedule_id):
        for node, value in self.items.items():
            if value == schedule_id:
                self.tree.selection_set(node)
                self.tree.focus(node)
                self.tree.see(node)
        self.show_details()

    def show_menu(self, event):
        node = self.tree.identify_row(event.y)
        self.menu.delete(0, "end")
        if node:
            self.tree.selection_set(node)
            self.tree.focus(node)
            schedule_id = self.items[node]
            item = self.schedules.get(schedule_id)
            self.menu.add_command(label=t("Düzenle…"), command=lambda: self.edit(schedule_id))
            self.menu.add_command(label=t("Sürdür") if item["paused"] else t("Duraklat"),
                                  command=lambda: self.toggle_pause(schedule_id))
            self.menu.add_command(label=t("Şimdi çalıştır"), command=lambda: self.run_now(schedule_id))
            self.menu.add_separator()
            self.menu.add_command(label=t("Zamanlamayı sil"), command=lambda: self.remove(schedule_id))
        else:
            self.menu.add_command(label=t("Yeni zamanlama…"), command=self.new_schedule)
        self.menu.tk_popup(event.x_root, event.y_root)
