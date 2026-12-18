"""The main window's activity log: the journal's blocks drawn with colours and indents, a recording's
line updated in place when its result is known, step lines that can be hidden, clickable screenshots
and a right-click menu."""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox

import theme
from i18n import t
from journal import ICONS, duration_text, result_text

MARGIN = 16  # pixels of indent for steps, notes and failure details


def open_file(path, parent=None):
    """Open a file with the system's own viewer; say so when it is gone."""
    if not path or not path.exists():
        messagebox.showerror("Clicker Bot", t("Dosya bulunamadı: {name}", name=path.name if path else ""),
                             parent=parent)
        return
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    elif sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


class JournalView:
    def __init__(self, parent):
        self.text = tk.Text(parent, height=3, width=1, wrap="word", relief="flat", highlightthickness=0,
                            padx=12, pady=8, state="disabled", cursor="arrow")
        self.empty = tk.Label(self.text, text=t("Henüz bir işlem yok."))
        self.empty.place(relx=.5, rely=.5, anchor="center")
        self.blocks = 0
        self.items = 0
        self.links = {}  # tag -> screenshot path
        self.show_steps = tk.BooleanVar(value=theme.read_setting("logSteps") is not False)
        self.menu = tk.Menu(self.text, tearoff=False)
        for button in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):
            self.text.bind(button, self.show_menu)
        # Selectable and copyable, but never typed into.
        self.text.bind("<Key>", lambda e: None if (e.state & 0x4 or e.state & 0x8) else "break")
        theme.on_palette_change(self.paint)
        self.paint()

    # ---- the journal's calls ----

    def playback(self, title, details, at=None):
        if self.blocks:
            self.add("\n", "divider")
        self.blocks += 1
        self.add(f"{at or ''}  ", "time")
        self.add(title + "\n", "heading")
        if details:
            self.add(" · ".join(details) + "\n", "muted")

    def round(self, caption):
        self.add(caption + "\n", "round")

    def item(self, caption):
        self.items += 1
        mark = f"item{self.items}"
        self.text.mark_set(mark, "end-1c")
        self.text.mark_gravity(mark, "left")
        self.add(ICONS["running"], "icon_running", mark)
        self.add(f" {caption}\n", "item")

    def step(self, index, name):
        self.add(t("{index}. adım: {name}", index=index, name=name) + "\n", "step")

    def note(self, text):
        self.add(text + "\n", "note")

    def result(self, outcome, steps=0, seconds=None, step=None, reason=None):
        """Put the result on the line of the recording or scenario that just ended."""
        mark = f"item{self.items}"
        if not self.items:
            self.add(f"{ICONS[outcome]} {result_text(outcome, steps, seconds, step, reason)}\n", outcome)
            return
        self.edit(lambda: (
            self.text.delete(mark, f"{mark} +1c"),
            self.text.insert(mark, ICONS[outcome], ("icon_" + outcome,)),
            self.text.insert(f"{mark} lineend", " · " + result_text(outcome, steps, seconds, step, reason),
                             ("result",))))

    def failure(self, message, screenshot=None):
        self.add(message + "\n", "failure")
        if screenshot:
            self.add(t("Ekran görüntüsü: "), "failure")
            self.add_link(screenshot.name, screenshot)
            self.add("\n", "failure")

    def link(self, label, path):
        self.add(f"{label}: ", "info")
        self.add_link(path.name, path)
        self.add("\n", "info")

    def add_link(self, text, path):
        tag = f"link{len(self.links)}"
        self.links[tag] = path
        self.add(text, ("link", tag))
        self.text.tag_bind(tag, "<Button-1>", lambda _, tag=tag: self.open_link(tag))

    def open_link(self, tag):
        open_file(self.links[tag], self.text)

    def not_run(self, captions):
        for caption in captions:
            self.add(f"{ICONS['not_run']} {caption} · {t('koşmadı')}\n", "muted")

    def pause(self, seconds, next_caption):
        self.add(t("{seconds} bekleniyor; sıradaki: {next}", seconds=duration_text(seconds), next=next_caption)
                 + "\n", "muted")

    def summary(self, lines, ok, seconds=None):
        head, *rest = lines
        if seconds is not None:
            head += " " + t("Toplam süre: {time}.", time=duration_text(seconds))
        mark = "■" if ok is None else "✓" if ok else "✗"
        style = "summary_stopped" if ok is None else "summary_ok" if ok else "summary_failed"
        self.add(f"{mark} {head}\n", style)
        for line in rest:
            self.add(line + "\n", "summary_line")

    def info(self, text):
        self.add(text + "\n", "info")

    # ---- drawing ----

    def add(self, text, tags=(), mark=None):
        tags = (tags,) if isinstance(tags, str) else tags
        self.empty.place_forget()
        self.edit(lambda: self.text.insert(mark or "end-1c", text, tags))
        self.text.see("end")

    def edit(self, change):
        self.text.configure(state="normal")
        change()
        self.text.configure(state="disabled")

    def paint(self):
        text = self.text
        text.configure(bg=theme.BG, fg=theme.INK, insertbackground=theme.INK, selectbackground=theme.SELECTED,
                       selectforeground=theme.INK)
        self.empty.configure(bg=theme.BG, fg=theme.MUTED)
        indent = dict(lmargin1=MARGIN, lmargin2=MARGIN)
        styles = {
            "divider": dict(font=theme.font(4), spacing1=6, spacing3=6, background=theme.BORDER),
            "time": dict(foreground=theme.MUTED, font=theme.font(11, True), spacing1=4),
            "heading": dict(foreground=theme.INK, font=theme.font(12, True), spacing1=4),
            "muted": dict(foreground=theme.MUTED),
            "round": dict(foreground=theme.INK, font=theme.font(12, True), spacing1=6),
            "item": dict(foreground=theme.INK, lmargin2=MARGIN, spacing1=3),
            "result": dict(foreground=theme.MUTED),
            "icon_running": dict(foreground=theme.MUTED),
            "icon_passed": dict(foreground=theme.SUCCESS),
            "icon_failed": dict(foreground=theme.RED),
            "icon_stopped": dict(foreground=theme.SLASH),
            "step": dict(foreground=theme.MUTED, elide=not self.show_steps.get(), **indent),
            "note": dict(foreground=theme.MUTED, **indent),
            "failure": dict(foreground=theme.RED, **indent),
            "link": dict(foreground=theme.RED, underline=True),
            "summary_ok": dict(foreground=theme.SUCCESS, font=theme.font(12, True), spacing1=8),
            "summary_failed": dict(foreground=theme.RED, font=theme.font(12, True), spacing1=8),
            "summary_stopped": dict(foreground=theme.INK, font=theme.font(12, True), spacing1=8),
            "summary_line": dict(foreground=theme.INK, **indent),
            "info": dict(foreground=theme.INK),
        }
        for outcome in ICONS:
            styles.setdefault(outcome, dict(foreground=theme.MUTED))
        for tag, options in styles.items():
            text.tag_configure(tag, **options)
        text.tag_raise("link")
        text.tag_bind("link", "<Enter>", lambda _: text.configure(cursor="hand2"))
        text.tag_bind("link", "<Leave>", lambda _: text.configure(cursor="arrow"))

    # ---- the menu ----

    def toggle_steps(self):
        theme.save_setting("logSteps", self.show_steps.get())
        self.text.tag_configure("step", elide=not self.show_steps.get())

    def show_menu(self, event):
        menu = self.menu
        menu.delete(0, "end")
        has_text = bool(self.plain_text().strip())
        menu.add_command(label=t("Kopyala"), command=self.copy_selection,
                         state="normal" if self.text.tag_ranges("sel") else "disabled")
        menu.add_command(label=t("Tümünü kopyala"), command=self.copy_all, state="normal" if has_text else "disabled")
        menu.add_separator()
        menu.add_checkbutton(label=t("Adımları göster"), variable=self.show_steps, command=self.toggle_steps)
        menu.add_separator()
        menu.add_command(label=t("Metin olarak kaydet…"), command=self.save_as_text,
                         state="normal" if has_text else "disabled")
        menu.add_command(label=t("Temizle"), command=self.clear, state="normal" if has_text else "disabled")
        menu.tk_popup(event.x_root, event.y_root)

    def plain_text(self):
        return self.text.get("1.0", "end-1c")

    def copy(self, text):
        self.text.clipboard_clear()
        self.text.clipboard_append(text)

    def copy_selection(self):
        if self.text.tag_ranges("sel"):
            self.copy(self.text.get("sel.first", "sel.last"))

    def copy_all(self):
        self.copy(self.plain_text())

    def save_as_text(self):
        path = filedialog.asksaveasfilename(parent=self.text, defaultextension=".txt",
                                            filetypes=[(t("Metin dosyası"), "*.txt")],
                                            initialfile="clicker-bot-gunluk.txt")
        if path:
            with open(path, "w", encoding="utf-8") as file:
                file.write(self.plain_text().strip() + "\n")

    def clear(self):
        self.edit(lambda: self.text.delete("1.0", "end"))
        for tag in self.links:
            self.text.tag_delete(tag)
        self.blocks = self.items = 0
        self.links = {}
        self.empty.place(relx=.5, rely=.5, anchor="center")

