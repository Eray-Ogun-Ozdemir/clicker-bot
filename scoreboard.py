"""The last run's score in the main window's header: a ring of passed, failed and not-run plays, with
their counts beside it. It follows the run as it goes, scenario by scenario or round by round."""
import tkinter as tk

import theme
from i18n import t, tn

SIZE = 128  # the ring's canvas, in pixels
WIDTH = 14  # the ring's thickness


class Score:
    """How a run came out so far. unit names what is counted: a run, scenarios or rounds."""

    def __init__(self, name, unit, total=None):
        self.name, self.unit, self.total = name, unit, total  # total None: until stopped
        self.passed = self.failed = 0

    @property
    def waiting(self):
        """Plays that did not run (yet): stopped before them, or still to come."""
        return 0 if self.total is None else max(0, self.total - self.passed - self.failed)

    def parts(self):
        return [("passed", self.passed), ("failed", self.failed), ("waiting", self.waiting)]


LEGEND = {"passed": ("SUCCESS", "geçti"), "failed": ("RED", "hata"), "waiting": ("SLASH", "koşmadı")}
UNITS = {"run": "koşum", "scenario": "senaryo", "recording": "kayıt", "round": "tur"}


class Scoreboard(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=theme.BG)
        self.score = None
        legend = tk.Frame(self, bg=theme.BG)
        legend.pack(side="left", padx=(0, 16))
        self.heading = tk.Label(legend, text=t("SON KOŞUM"), font=(theme.FAMILY, 10, "bold"), anchor="w")
        self.heading.pack(anchor="w")
        self.caption = tk.Label(legend, font=theme.font(11), anchor="w", justify="left", wraplength=220)
        self.caption.pack(anchor="w", pady=(2, 8))
        self.rows = {}
        for key in LEGEND:
            row = tk.Frame(legend, bg=theme.BG)
            row.pack(anchor="w", pady=1)
            dot = tk.Canvas(row, width=10, height=10, highlightthickness=0)
            dot.pack(side="left", padx=(0, 8))
            count = tk.Label(row, font=theme.font(13, True), width=4, anchor="e")
            count.pack(side="left")
            label = tk.Label(row, font=theme.font(12), anchor="w")
            label.pack(side="left", padx=(6, 0))
            self.rows[key] = (row, dot, count, label)
        self.ring = tk.Canvas(self, width=SIZE, height=SIZE, highlightthickness=0)
        self.ring.pack(side="left")
        theme.on_palette_change(self.paint)
        self.paint()

    def show(self, score):
        self.score = score
        self.paint()

    def paint(self):
        background = theme.BG
        for widget in (self, self.heading.master, self.ring):
            widget.configure(bg=background)
        self.heading.configure(bg=background, fg=theme.MUTED)
        self.caption.configure(bg=background, fg=theme.MUTED)
        score = self.score
        self.caption.configure(text=t("Henüz koşum yok") if score is None else score.name)
        counts = dict(score.parts()) if score else {}
        for key, (row, dot, count, label) in self.rows.items():
            color = getattr(theme, LEGEND[key][0])
            for widget in (row, dot, count, label):
                widget.configure(bg=background)
            dot.delete("all")
            dot.create_oval(1, 1, 9, 9, fill=color, outline=color)
            count.configure(text=str(counts.get(key, "–")), fg=theme.INK)
            label.configure(text=t(LEGEND[key][1]), fg=theme.MUTED)
        self.draw_ring()

    def draw_ring(self):
        ring, score = self.ring, self.score
        ring.delete("all")
        box = (WIDTH / 2 + 1, WIDTH / 2 + 1, SIZE - WIDTH / 2 - 1, SIZE - WIDTH / 2 - 1)
        parts = [(key, n) for key, n in score.parts() if n] if score else []
        total = sum(n for _, n in parts)
        if not total:
            ring.create_oval(*box, outline=theme.BORDER, width=WIDTH)
        elif len(parts) == 1:  # a full circle: an arc of 360 degrees draws nothing in Tk
            ring.create_oval(*box, outline=getattr(theme, LEGEND[parts[0][0]][0]), width=WIDTH)
        else:
            start = 90  # from the top, clockwise
            for key, n in parts:
                extent = 360 * n / total
                ring.create_arc(*box, start=start, extent=-extent, style="arc", width=WIDTH,
                                outline=getattr(theme, LEGEND[key][0]))
                start -= extent
        middle = SIZE / 2
        if score is None:
            ring.create_text(middle, middle, text="–", fill=theme.MUTED, font=theme.font(22, True))
            return
        done = score.passed + score.failed
        ring.create_text(middle, middle - 9, text=f"{score.passed}/{score.total if score.total else done}",
                         fill=theme.INK, font=theme.font(20, True))
        whole = score.total if score.total else done
        ring.create_text(middle, middle + 15, text=tn(UNITS[score.unit], whole) + " " + t("geçti"), fill=theme.MUTED,
                         font=theme.font(10))
