"""The terms of use in TERMS.md, and whether this user has accepted their current version."""
import re
from datetime import datetime, timezone
from pathlib import Path

import theme
from i18n import t

TERMS_FILE = Path(__file__).with_name("TERMS.md")
SETTING = "termsAccepted"


def terms_text():
    return TERMS_FILE.read_text(encoding="utf-8")


def terms_version():
    """The number after "Version:" at the top of TERMS.md; raising the number asks everyone again."""
    match = re.search(r"Version:\s*(\d+)", terms_text())
    if not match:
        raise ValueError("TERMS.md has no version line.")
    return int(match.group(1))


def accepted():
    record = theme.read_setting(SETTING)
    return isinstance(record, dict) and record.get("version") == terms_version()


def accept():
    theme.save_setting(SETTING, {"version": terms_version(),
                                 "acceptedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")})


def localized_text(code=None):
    """The shared header of TERMS.md and the section in the interface language ("## Türkçe" / "## English")."""
    import i18n
    code = code or i18n.language()
    text = terms_text()
    header, _, rest = text.partition("\n## ")
    sections = {}
    for chunk in ("## " + rest).split("\n## "):
        title, _, body = chunk.removeprefix("## ").partition("\n")
        sections[title.strip()] = body
    wanted = {"tr": "Türkçe", "en": "English"}.get(code, "Türkçe")
    body = sections.get(wanted)
    return text if body is None else f"{header.rstrip()}\n\n{body.strip()}\n"


def plain(text):
    """TERMS.md without Markdown markers, for showing in a plain text box."""
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
    return text.replace("**", "")


def show_terms(parent, require=False):
    """Show the terms. With require, the user must tick the box and accept; returns whether they did."""
    import tkinter as tk
    from tkinter import ttk

    window = tk.Toplevel(parent)
    window.title(t("Kullanım koşulları"))
    window.configure(bg=theme.BG)
    window.geometry("720x560")
    window.minsize(520, 420)
    result = {"accepted": False}
    panel = tk.Frame(window, bg=theme.BG, padx=24, pady=18)
    panel.pack(fill="both", expand=True)
    tk.Label(panel, text=t("Kullanım koşulları ve sorumluluk reddi"), bg=theme.BG, fg=theme.INK,
             font=theme.font(18, True)).pack(anchor="w")
    if require:
        tk.Label(panel, text=t("Clicker Bot'u kullanmak için aşağıdaki koşulları okuyup kabul etmen gerekiyor."),
                 bg=theme.BG, fg=theme.MUTED, font=theme.font(12)).pack(anchor="w", pady=(6, 0))
    theme.divider(panel, pady=(12, 12))
    actions = tk.Frame(panel, bg=theme.BG)
    actions.pack(side="bottom", fill="x", pady=(14, 0))
    outer, inner = theme.bordered(panel, theme.BORDER)
    outer.pack(fill="both", expand=True)
    text = tk.Text(inner, wrap="word", relief="flat", bg=theme.BG, fg=theme.INK, highlightthickness=0,
                   font=theme.font(12), padx=14, pady=12)
    scroll = ttk.Scrollbar(inner, command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    text.pack(side="left", fill="both", expand=True)
    text.insert("1.0", plain(localized_text()))
    text.configure(state="disabled")

    def close(accepted=False):
        result["accepted"] = accepted
        window.destroy()

    if require:
        agreed = tk.BooleanVar(master=window, value=False)
        check = ttk.Checkbutton(actions, text=t("Okudum ve kabul ediyorum"), variable=agreed,
                                command=lambda: accept_button.state(["!disabled" if agreed.get() else "disabled"]))
        check.pack(side="left")
        holder, accept_button = theme.button(actions, t("Kabul et"), lambda: close(True), "Primary", "Medium.")
        holder.pack(side="right")
        accept_button.state(["disabled"])
        holder, _ = theme.button(actions, t("Kabul etmiyorum"), lambda: close(False), "Outline", "Medium.")
        holder.pack(side="right", padx=(0, 8))
        window.protocol("WM_DELETE_WINDOW", lambda: close(False))
        window.check, window.accept_button = check, accept_button  # reachable for tests
    else:
        holder, _ = theme.button(actions, t("Kapat"), close, "Primary", "Medium.")
        holder.pack(side="right")
        window.bind("<Escape>", lambda _: close())
        window.protocol("WM_DELETE_WINDOW", close)
    window.lift()
    window.focus_force()
    window.grab_set()
    window.wait_window()
    if result["accepted"]:
        accept()
    return result["accepted"]
