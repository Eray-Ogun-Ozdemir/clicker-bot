"""Recording files: the steps they hold, how they are checked on load, saved, and filled with test data.

Nothing here needs a browser, so the inspector and the sidebar can use it without loading Playwright."""
import copy
import json
import os
import re

from i18n import t


CLICK_COORDINATES = ("x", "y", "scrollX", "scrollY")
DEFAULT_TIMEOUT = 5  # seconds each step may wait for its page and target
KEEP_SCREENSHOTS = 5  # failure screenshots kept per recording
MAX_TIMEOUT = 300
MAX_HOLD = 30  # seconds a hold step may keep the mouse button down
MAX_FALLBACKS = 5  # fallback selectors a step may keep
MAX_FRAMES = 10  # iframes nested around a step's target
ACTION_LABELS = {"click": "Tıklama", "input": "Yazı", "select": "Liste seçimi", "keydown": "Enter",
                 "password": "Parola", "wait": "Bekleme", "sleep": "Sabit bekleme", "assert": "Doğrulama", "scroll": "Kaydırma",
                 "hover": "Üzerine gelme", "hold": "Basılı tutma", "dblclick": "Çift tıklama",
                 "rightclick": "Sağ tıklama", "press": "Tuşa basma", "drag": "Sürükle-bırak",
                 "close": "Sekmeyi kapat"}
# Steps that may leave the selector empty to act on the page as a whole.
PAGE_ACTIONS = ("scroll", "press")
# Steps where the mouse acts on the page; the in-browser bar is hidden while they run.
POINTER_ACTIONS = ("click", "dblclick", "rightclick", "hover", "hold", "drag")
# Steps that always act on one element, so their selector may not be empty.
ELEMENT_ACTIONS = ("click", "input", "select", "keydown", "hover", "hold", "dblclick", "rightclick", "drag")
# {{name}} in a step value is filled from the selected test data row at playback.
VARIABLE = re.compile(r"\{\{\s*([^{}\s]+)\s*\}\}")
# Step fields that describe the step itself rather than what it types or looks for.
FIXED_FIELDS = ("action", "kind", "credential", "tag", "frame")


def step_label(step):
    """The Turkish name of a step, as the app, the log and the in-browser bar show it."""
    if step["action"] == "assert":
        return t("Adres doğrulaması") if step.get("kind") == "url" else t("Metin doğrulaması")
    return t(ACTION_LABELS[step["action"]]) if step["action"] in ACTION_LABELS else step["action"]


def valid_timeout(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value <= MAX_TIMEOUT


def step_timeout(data, step):
    """Seconds a step may wait: a wait step's own limit, otherwise the recording's."""
    return step.get("timeout") or data.get("timeout") or DEFAULT_TIMEOUT


def format_seconds(value):
    return f"{value:g}"


def fragile_selector(selector):
    """Whether a selector finds its element only by its position from the top of the page, so any
    change to the page's layout can break it."""
    return selector.startswith("html > ")


def step_tab(step):
    """The browser tab a step acts in, counted from 1 in the order the tabs opened; 1 when not set."""
    return step.get("tab", 1)


def valid_tab(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def valid_step_fields(step):
    """Check the fields each step type needs beyond action, selector and url."""
    action, selector = step["action"], step["selector"]
    if action in ELEMENT_ACTIONS and not selector:
        return False
    if action == "input":
        return isinstance(step.get("value"), str)
    if action == "select":
        values = step.get("values")
        return isinstance(values, list) and bool(values) and all(isinstance(v, str) for v in values)
    if action == "scroll":
        amount = step.get("amount")
        return bool(selector) or (isinstance(amount, int) and not isinstance(amount, bool) and amount != 0)
    if action == "press":
        return isinstance(step.get("key"), str) and bool(step["key"].strip())
    if action == "drag":
        return isinstance(step.get("to"), str) and bool(step["to"].strip())
    if action == "sleep":
        return valid_timeout(step.get("seconds"))
    if action == "close":  # closing the first tab would end the playback
        return valid_tab(step.get("tab")) and step["tab"] > 1
    if action == "hold":
        duration = step.get("duration")
        return isinstance(duration, (int, float)) and not isinstance(duration, bool) and 0 < duration <= MAX_HOLD
    return True


def _texts(data):
    """Every text a variable may appear in, with a function that writes a new value back."""
    yield data["url"], lambda value: data.__setitem__("url", value)
    for step in data["steps"]:
        for key, value in step.items():
            if key in FIXED_FIELDS:
                continue
            if isinstance(value, str):
                yield value, lambda v, step=step, key=key: step.__setitem__(key, v)
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    if isinstance(item, str):
                        yield item, lambda v, value=value, i=i: value.__setitem__(i, v)


def step_variables(data):
    """Names of the variables a recording uses, in the order they first appear."""
    names = {}
    for text, _ in _texts(data):
        for name in VARIABLE.findall(text):
            names.setdefault(name, None)
    return list(names)


def fill_variables(data, row):
    """A copy of the recording with every {{name}} replaced by the row's value."""
    filled = copy.deepcopy(data)
    def value_of(match):
        name = match.group(1)
        if name not in row:
            raise ValueError(t("Test verisinde {name} değişkeninin değeri yok.", name=name))
        return row[name]
    for text, write in list(_texts(filled)):
        if VARIABLE.search(text):
            write(VARIABLE.sub(value_of, text))
    return filled


def playback_cases(data):
    """The runs a playback makes: one per test scenario, or the recording itself when it has no variables."""
    names = step_variables(data)
    if not names:
        return [(None, data)]
    rows = data.get("testData") or []
    if not rows:
        raise ValueError(t("Bu akış değişken kullanıyor ({names}). "
                           "Kaydı incele penceresindeki Test verisi ile en az bir senaryo gir.", names=", ".join(names)))
    cases = []
    for number, row in enumerate(rows, 1):
        missing = [name for name in names if name not in row]
        if missing:
            raise ValueError(t("Test verisinin {number}. senaryosunda değer eksik: {names}.",
                               number=number, names=", ".join(missing)))
        cases.append((number, fill_variables(data, row)))
    return cases


def load_recording(file):
    data = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
        raise ValueError(t("Kayıtta adım listesi bulunamadı."))
    for index, step in enumerate(data["steps"], 1):
        if not isinstance(step, dict) or not all(isinstance(step.get(k), str)
                                                for k in ("action", "selector", "url")):
            raise ValueError(t("{index}. adım geçersiz.", index=index))
        fallbacks = step.get("fallbacks", [])
        if not (isinstance(fallbacks, list) and len(fallbacks) <= MAX_FALLBACKS
                and all(isinstance(f, str) and f.strip() for f in fallbacks)):
            raise ValueError(t("{index}. adımın yedek seçicileri geçersiz.", index=index))
        frame = step.get("frame", [])
        if not (isinstance(frame, list) and len(frame) <= MAX_FRAMES
                and all(isinstance(f, str) and f.strip() for f in frame)):
            raise ValueError(t("{index}. adımın çerçeve yolu geçersiz.", index=index))
        if "tab" in step and not valid_tab(step["tab"]):
            raise ValueError(t("{index}. adımın sekme numarası geçersiz.", index=index))
        if "timeout" in step and not (step["action"] == "wait" and valid_timeout(step["timeout"])):
            raise ValueError(t("{index}. adımın bekleme süresi geçersiz.", index=index))
        if not valid_step_fields(step):
            raise ValueError(t("{index}. adımın ({name}) bilgileri eksik veya geçersiz.", index=index, name=step_label(step)))
        if step["action"] == "assert" and not (
                step.get("kind") in ("text", "url") and isinstance(step.get("expected"), str)
                and step["expected"] and (step["kind"] == "url" or step["selector"])):
            raise ValueError(t("{index}. adımdaki doğrulama eksik.", index=index))
    if "timeout" in data and not valid_timeout(data["timeout"]):
        raise ValueError(t("Zaman aşımı 0 ile {limit} sn arasında olmalı.", limit=MAX_TIMEOUT))
    rows = data.get("testData", [])
    if not isinstance(rows, list) or not all(
            isinstance(row, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in row.items())
            for row in rows):
        raise ValueError(t("Kayıttaki test verisi geçersiz."))
    return data


def overwrite_recording(file, data):
    """Replace a recording in place; a half-written file never takes the old one's place."""
    content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    temporary = file.with_name(f".{file.name}.tmp")
    try:
        temporary.write_bytes(content)
        os.replace(temporary, file)
    finally:
        temporary.unlink(missing_ok=True)


def save_recording(file, data):
    content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    output = file.open("xb")
    try:
        with output:
            output.write(content)
    except OSError:
        file.unlink(missing_ok=True)
        raise
