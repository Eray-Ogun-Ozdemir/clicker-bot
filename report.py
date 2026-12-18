"""A report for every collection run: an HTML page to read and a JUnit XML file for CI tools, in a folder
of its own next to the collections file, with copies of the failure screenshots.

ReportJournal takes the same calls as the activity log (journal.py) and keeps them as data; TeeJournal
hands each call to several journals, so one playback fills the log and the report at once.
"""
import html
import re
import shutil
import time
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import theme
from i18n import t
from journal import ICONS, PlainJournal, duration_text, result_text

KEEP_REPORTS = 50  # per collection; older report folders are removed


def reports_folder():
    """Where reports live: beside collections.json and settings.json."""
    return theme.settings_path().with_name("reports")


def folder_name(name):
    """A collection name made safe for a folder name on every system."""
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name).strip(" .")
    return safe or "koleksiyon"


class ReportJournal:
    """Keeps a playback's journal calls as data: its heading, and an entry per recording or scenario."""

    def __init__(self):
        self.title, self.details, self.at = "", [], None
        self.round_caption = ""
        self.entries = []  # dicts: round, caption, steps, notes, outcome, seconds, step, reason, message, screenshot

    def playback(self, title, details, at=None):
        self.title, self.details, self.at = title, list(details), at

    def round(self, caption):
        self.round_caption = caption

    def item(self, caption):
        self.entries.append(dict(round=self.round_caption, caption=caption, steps=[], notes=[], outcome="running",
                                 seconds=None, step=None, reason=None, message="", screenshot=None))

    def step(self, index, name):
        if self.entries:
            self.entries[-1]["steps"].append(t("{index}. adım: {name}", index=index, name=name))

    def note(self, text):
        if self.entries:
            self.entries[-1]["notes"].append(text)

    def result(self, outcome, steps=0, seconds=None, step=None, reason=None):
        if self.entries:
            self.entries[-1].update(outcome=outcome, seconds=seconds, step=step, reason=reason, step_count=steps)

    def failure(self, message, screenshot=None):
        if self.entries:
            entry = self.entries[-1]
            entry["message"] = "\n".join(part for part in (entry["message"], message) if part)
            entry["screenshot"] = screenshot or entry["screenshot"]

    def not_run(self, captions):
        for caption in captions:
            self.item(caption)
            self.entries[-1]["outcome"] = "not_run"

    def pause(self, seconds, next_caption):
        pass

    def summary(self, lines, ok, seconds=None):
        pass

    def info(self, text):
        pass

    def link(self, label, path):
        pass


class TeeJournal:
    """Hands every journal call to each of the given journals."""

    def __init__(self, *journals):
        self._journals = journals

    def __getattr__(self, name):
        if name.startswith("_") or not hasattr(PlainJournal, name):
            raise AttributeError(name)

        def call(*args, **kwargs):
            for journal in self._journals:
                getattr(journal, name)(*args, **kwargs)
        return call


def write_report(record, name, lines, ok, seconds, folder=None, now=None):
    """Write report.html and junit.xml for a collection run into a new folder and return the HTML file.

    record is the ReportJournal of the run; lines, ok and seconds are its summary (suite.summary_lines)."""
    now = now or time.localtime()
    base = (folder or reports_folder()) / folder_name(name)
    target = base / time.strftime("%Y%m%d-%H%M%S", now)
    number = 1
    while target.exists():  # two runs in the same second
        number += 1
        target = base / (time.strftime("%Y%m%d-%H%M%S", now) + f"-{number}")
    target.mkdir(parents=True)
    shots = {}
    for entry in record.entries:
        shot = entry["screenshot"]
        if shot and Path(shot).is_file() and shot not in shots:
            copy = target / Path(shot).name
            shutil.copy2(shot, copy)
            shots[shot] = copy.name
    (target / "report.html").write_text(html_page(record, name, lines, ok, seconds, shots, now), encoding="utf-8")
    ElementTree.ElementTree(junit(record, name, seconds)).write(target / "junit.xml", encoding="utf-8",
                                                                xml_declaration=True)
    prune(base)
    return target / "report.html"


def prune(base):
    """Keep the newest KEEP_REPORTS report folders of a collection."""
    folders = sorted((path for path in base.iterdir() if path.is_dir()), key=lambda path: path.name)
    for old in folders[:-KEEP_REPORTS]:
        shutil.rmtree(old, ignore_errors=True)


def counts(record):
    found = {outcome: 0 for outcome in ("passed", "failed", "stopped", "not_run")}
    for entry in record.entries:
        if entry["outcome"] in found:
            found[entry["outcome"]] += 1
    return found


def junit(record, name, seconds):
    """JUnit XML: a test suite per round (one when not repeating), a test case per recording or scenario."""
    found = counts(record)
    root = ElementTree.Element("testsuites", name=name, tests=str(len(record.entries)),
                               failures=str(found["failed"]), skipped=str(found["stopped"] + found["not_run"]),
                               time=f"{seconds or 0:.3f}")
    suites = {}
    for entry in record.entries:
        caption = entry["round"] or name
        if caption not in suites:
            suites[caption] = ElementTree.SubElement(root, "testsuite", name=caption, tests="0", failures="0",
                                                     skipped="0", time="0")
        suite = suites[caption]
        suite.set("tests", str(int(suite.get("tests")) + 1))
        suite.set("time", f"{float(suite.get('time')) + (entry['seconds'] or 0):.3f}")
        case = ElementTree.SubElement(suite, "testcase", classname=name, name=entry["caption"],
                                      time=f"{entry['seconds'] or 0:.3f}")
        if entry["outcome"] == "failed":
            suite.set("failures", str(int(suite.get("failures")) + 1))
            message = entry["message"] or t("hata")
            failure = ElementTree.SubElement(case, "failure", message=message.splitlines()[0],
                                             type=t("{step}. adımda hata", step=entry["step"]) if entry["step"]
                                             else t("hata"))
            failure.text = message
        elif entry["outcome"] in ("stopped", "not_run"):
            suite.set("skipped", str(int(suite.get("skipped")) + 1))
            ElementTree.SubElement(case, "skipped", message=result_text(entry["outcome"], step=entry["step"],
                                                                        reason=entry["reason"]))
        if entry["steps"] or entry["notes"]:
            ElementTree.SubElement(case, "system-out").text = "\n".join(entry["steps"] + entry["notes"])
    return root


PAGE = """<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: light dark; --ink: #1f2328; --muted: #6e7781; --line: #d8dee4; --bg: #ffffff;
        --card: #f6f8fa; --green: #1a7f37; --red: #cf222e; --amber: #9a6700; }}
@media (prefers-color-scheme: dark) {{
  :root {{ --ink: #e6edf3; --muted: #8d96a0; --line: #30363d; --bg: #0d1117; --card: #161b22;
          --green: #3fb950; --red: #f85149; --amber: #d29922; }} }}
body {{ margin: 0; background: var(--bg); color: var(--ink);
       font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
main {{ max-width: 920px; margin: 0 auto; padding: 32px 20px 48px; }}
h1 {{ font-size: 22px; margin: 0 0 4px; }}
.muted {{ color: var(--muted); }}
.summary {{ margin: 20px 0; padding: 14px 16px; border-radius: 8px; background: var(--card);
           border-left: 4px solid var(--muted); }}
.summary.passed {{ border-color: var(--green); }} .summary.failed {{ border-color: var(--red); }}
.summary.stopped {{ border-color: var(--amber); }}
.summary strong {{ display: block; font-size: 16px; }}
.counts {{ display: flex; gap: 18px; flex-wrap: wrap; margin-top: 8px; }}
h2 {{ font-size: 15px; margin: 28px 0 8px; padding-bottom: 6px; border-bottom: 1px solid var(--line); }}
details {{ border: 1px solid var(--line); border-radius: 8px; margin: 8px 0; background: var(--bg); }}
summary {{ cursor: pointer; padding: 10px 14px; display: flex; gap: 10px; align-items: baseline; }}
summary .caption {{ font-weight: 600; flex: 1; }}
.icon {{ width: 1.2em; text-align: center; font-weight: 700; }}
.passed .icon {{ color: var(--green); }} .failed .icon {{ color: var(--red); }}
.stopped .icon {{ color: var(--amber); }} .not_run .icon {{ color: var(--muted); }}
.body {{ padding: 0 14px 12px 40px; }}
ol {{ margin: 4px 0; padding-left: 20px; color: var(--muted); }}
pre {{ white-space: pre-wrap; margin: 8px 0; padding: 10px 12px; border-radius: 6px; background: var(--card);
      color: var(--red); font: 13px/1.45 ui-monospace, SFMono-Regular, Menlo, monospace; }}
img {{ max-width: 100%; border: 1px solid var(--line); border-radius: 6px; margin-top: 6px; }}
</style>
</head>
<body>
<main>
<h1>{title}</h1>
<div class="muted">{when}{details}</div>
<div class="summary {state}"><strong>{headline}</strong>{lines}
<div class="counts">{counts}</div></div>
{sections}
<p class="muted">{footer}</p>
</main>
</body>
</html>
"""


def html_page(record, name, lines, ok, seconds, shots, now):
    escape = html.escape
    state = "stopped" if ok is None else "passed" if ok else "failed"
    found = counts(record)
    labels = {"passed": t("geçti"), "failed": t("hata verdi"), "stopped": t("durduruldu"), "not_run": t("koşmadı")}
    count_text = "".join(f'<span class="{outcome}"><span class="icon">{ICONS[outcome]}</span> {number} '
                         f"{escape(labels[outcome])}</span>" for outcome, number in found.items() if number)
    if seconds is not None:
        count_text += f'<span class="muted">{escape(t("Toplam süre: {time}.", time=duration_text(seconds)))}</span>'
    sections, current = [], None
    for entry in record.entries:
        if entry["round"] != current:
            current = entry["round"]
            if current:
                sections.append(f"<h2>{escape(current)}</h2>")
        outcome = entry["outcome"] if entry["outcome"] in ICONS else "running"
        result = (result_text(outcome, entry.get("step_count", 0), entry["seconds"], entry["step"], entry["reason"])
                  if outcome != "running" else "")
        body = ""
        if entry["steps"] or entry["notes"]:
            body += "<ol>" + "".join(f"<li>{escape(step.split(': ', 1)[-1])}</li>" for step in entry["steps"]) + "</ol>"
            body += "".join(f'<div class="muted">{escape(note)}</div>' for note in entry["notes"])
        if entry["message"]:
            body += f"<pre>{escape(entry['message'])}</pre>"
        shot = shots.get(entry["screenshot"])
        if shot:
            body += (f'<div class="muted">{escape(t("Ekran görüntüsü: {name}", name=shot))}</div>'
                     f'<a href="{escape(shot)}"><img src="{escape(shot)}" alt="{escape(shot)}"></a>')
        opened = " open" if outcome == "failed" else ""
        sections.append(f'<details class="{outcome}"{opened}><summary><span class="icon">{ICONS[outcome]}</span>'
                        f'<span class="caption">{escape(entry["caption"])}</span>'
                        f'<span class="muted">{escape(result)}</span></summary>'
                        + (f'<div class="body">{body}</div>' if body else "") + "</details>")
    headline, *rest = lines
    return PAGE.format(
        lang="en" if t("geçti") != "geçti" else "tr",
        title=escape(t("{name} raporu", name=name)),
        when=escape(time.strftime("%Y-%m-%d %H:%M:%S", now)),
        details="".join(f" · {escape(detail)}" for detail in record.details),
        state=state, headline=escape(headline),
        lines="".join(f'<div class="muted">{escape(line)}</div>' for line in rest),
        counts=count_text, sections="\n".join(sections),
        footer=escape(t("Clicker Bot ile oluşturuldu.")))
