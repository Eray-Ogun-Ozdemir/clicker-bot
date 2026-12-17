"""Interface language. The code is written with Turkish strings; t() returns them in the chosen language.

The language is read once, when the app starts, from settings.json ("language"). Without a saved
choice it follows the system: English when the system language is English, Turkish otherwise.
A new choice is saved at once and applies after a restart.
"""
import os
import subprocess
import sys

import theme
from translations import EN

LANGUAGES = {"tr": "Türkçe", "en": "English"}
DEFAULT = "tr"
_current = None


def system_language():
    """The two-letter code of the system's first preferred language, or None."""
    try:
        if sys.platform == "darwin":
            output = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True,
                                    text=True, timeout=2).stdout
            for line in output.splitlines():
                code = line.strip().strip('(),"').strip()
                if code:
                    return code[:2].lower()
        elif sys.platform == "win32":
            import ctypes
            primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
            return {0x1F: "tr", 0x09: "en"}.get(primary)
        code = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
        return code[:2].lower() or None
    except Exception:
        return None


def saved_language():
    value = theme.read_setting("language")
    return value if value in LANGUAGES else None


def language():
    """The language this run of the app uses."""
    global _current
    if _current is None:
        choice = os.environ.get("CLICKER_BOT_LANGUAGE", "").strip().lower()
        if choice not in LANGUAGES:
            choice = saved_language() or ("en" if system_language() == "en" else DEFAULT)
        _current = choice
    return _current


def set_language(code):
    """Save a new choice; it takes effect the next time the app starts."""
    if code not in LANGUAGES:
        raise ValueError(code)
    theme.save_setting("language", code)


def reset():
    """Forget the language read at start-up (used by tests)."""
    global _current
    _current = None


def t(text, **values):
    """text in the current language, with {name} placeholders filled from values."""
    if language() == "en":
        text = EN.get(text, text)
    return text.format(**values) if values else text


def tn(text, n, /, **values):
    """t() for a text that counts something. Turkish keeps a noun singular after a number, so one text
    serves every count; English uses the "#1" entry when n is one, if there is one. n is positional, so a
    text may have its own {count}."""
    if language() == "en" and n == 1 and text + "#1" in EN:
        return EN[text + "#1"].format(**values)
    return t(text, **values)
