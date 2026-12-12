"""Key names, combos and text-to-keystroke mapping.

Names follow AHK/xdotool habits, lower case: ``ctrl``, ``shift``, ``alt``, ``super``, ``enter``,
``esc``, ``tab``, ``f1``…``f12``, letters and digits. ``parse_combo("ctrl+shift+s")`` gives the
key names in press order.

Each backend maps names to its own codes: Linux evdev keycodes (portal + uinput) and Windows
virtual-key codes. Text is typed as keysyms where the backend supports it (layout-independent,
any Unicode), otherwise as US-layout keystrokes.
"""

from __future__ import annotations

ALIASES = {
    "control": "ctrl", "lctrl": "ctrl", "leftctrl": "ctrl", "rctrl": "rightctrl",
    "lshift": "shift", "leftshift": "shift", "rshift": "rightshift",
    "lalt": "alt", "leftalt": "alt", "ralt": "rightalt", "altgr": "rightalt",
    "win": "super", "meta": "super", "cmd": "super", "lwin": "super",
    "return": "enter", "escape": "esc", "del": "delete", "ins": "insert",
    "pgup": "pageup", "pgdn": "pagedown", "bs": "backspace", "spacebar": "space",
}

# Linux input-event-codes.h
EVDEV = {
    "esc": 1, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10, "0": 11,
    "minus": 12, "equal": 13, "backspace": 14, "tab": 15,
    "q": 16, "w": 17, "e": 18, "r": 19, "t": 20, "y": 21, "u": 22, "i": 23, "o": 24, "p": 25,
    "leftbrace": 26, "rightbrace": 27, "enter": 28, "ctrl": 29,
    "a": 30, "s": 31, "d": 32, "f": 33, "g": 34, "h": 35, "j": 36, "k": 37, "l": 38,
    "semicolon": 39, "apostrophe": 40, "grave": 41, "shift": 42, "backslash": 43,
    "z": 44, "x": 45, "c": 46, "v": 47, "b": 48, "n": 49, "m": 50,
    "comma": 51, "dot": 52, "slash": 53, "rightshift": 54, "kpasterisk": 55, "alt": 56,
    "space": 57, "capslock": 58,
    "f1": 59, "f2": 60, "f3": 61, "f4": 62, "f5": 63, "f6": 64, "f7": 65, "f8": 66, "f9": 67,
    "f10": 68, "f11": 87, "f12": 88,
    "numlock": 69, "scrolllock": 70, "rightctrl": 97, "sysrq": 99, "print": 99, "rightalt": 100,
    "home": 102, "up": 103, "pageup": 104, "left": 105, "right": 106, "end": 107, "down": 108,
    "pagedown": 109, "insert": 110, "delete": 111, "mute": 113, "volumedown": 114,
    "volumeup": 115, "pause": 119, "super": 125, "rightsuper": 126, "menu": 127,
}

# Windows virtual-key codes
VK = {
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "shift": 0xA0, "ctrl": 0xA2, "alt": 0xA4,
    "rightshift": 0xA1, "rightctrl": 0xA3, "rightalt": 0xA5, "pause": 0x13, "capslock": 0x14,
    "esc": 0x1B, "space": 0x20, "pageup": 0x21, "pagedown": 0x22, "end": 0x23, "home": 0x24,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "print": 0x2C, "insert": 0x2D,
    "delete": 0x2E, "super": 0x5B, "rightsuper": 0x5C, "menu": 0x5D, "numlock": 0x90,
    "scrolllock": 0x91, "mute": 0xAD, "volumedown": 0xAE, "volumeup": 0xAF,
    "semicolon": 0xBA, "equal": 0xBB, "comma": 0xBC, "minus": 0xBD, "dot": 0xBE, "slash": 0xBF,
    "grave": 0xC0, "leftbrace": 0xDB, "backslash": 0xDC, "rightbrace": 0xDD, "apostrophe": 0xDE,
}
VK.update({str(d): 0x30 + d for d in range(10)})
VK.update({chr(c): c - 32 for c in range(ord("a"), ord("z") + 1)})
VK.update({f"f{i}": 0x6F + i for i in range(1, 13)})

# X11 keysyms for named keys (portal NotifyKeyboardKeysym)
KEYSYM = {
    "backspace": 0xFF08, "tab": 0xFF09, "enter": 0xFF0D, "esc": 0xFF1B, "delete": 0xFFFF,
    "home": 0xFF50, "left": 0xFF51, "up": 0xFF52, "right": 0xFF53, "down": 0xFF54,
    "pageup": 0xFF55, "pagedown": 0xFF56, "end": 0xFF57, "insert": 0xFF63, "menu": 0xFF67,
    "shift": 0xFFE1, "rightshift": 0xFFE2, "ctrl": 0xFFE3, "rightctrl": 0xFFE4,
    "capslock": 0xFFE5, "alt": 0xFFE9, "rightalt": 0xFFEA, "super": 0xFFEB, "rightsuper": 0xFFEC,
    "space": 0x20, "print": 0xFF61, "pause": 0xFF13, "numlock": 0xFF7F, "scrolllock": 0xFF14,
}
KEYSYM.update({f"f{i}": 0xFFBD + i for i in range(1, 13)})

# US layout: printable char -> (key name, needs shift)
_US_SHIFTED = dict(zip('!@#$%^&*()_+{}|:"~<>?', "1234567890") )
_US_SHIFTED.update({"_": "minus", "+": "equal", "{": "leftbrace", "}": "rightbrace", "|": "backslash",
                    ":": "semicolon", '"': "apostrophe", "~": "grave", "<": "comma", ">": "dot", "?": "slash"})
_US_PLAIN = {"-": "minus", "=": "equal", "[": "leftbrace", "]": "rightbrace", "\\": "backslash",
             ";": "semicolon", "'": "apostrophe", "`": "grave", ",": "comma", ".": "dot", "/": "slash",
             " ": "space", "\n": "enter", "\t": "tab"}


def normalize(name: str) -> str:
    n = name.strip().lower()
    return ALIASES.get(n, n)


def parse_combo(combo: str) -> list[str]:
    """'ctrl+shift+s' -> ['ctrl', 'shift', 's']. A literal '+' key is written 'plus'."""
    parts = [normalize(p) for p in combo.split("+") if p.strip()]
    return ["equal" if p == "plus" else p for p in parts]


def char_to_us_key(ch: str) -> tuple[str, bool] | None:
    """(key name, shift) for a character on a US keyboard, or None if it has no key."""
    if "a" <= ch <= "z" or "0" <= ch <= "9":
        return ch, False
    if "A" <= ch <= "Z":
        return ch.lower(), True
    if ch in _US_PLAIN:
        return _US_PLAIN[ch], False
    if ch in _US_SHIFTED:
        return _US_SHIFTED[ch], True
    return None


def normalize_text(text: str) -> str:
    """Windows and old Mac line endings type as one Enter each (\r\n would otherwise be two)."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def utf16_units(ch: str) -> list[int]:
    """UTF-16 code units of one character: one, or a surrogate pair for emoji and the like."""
    b = ch.encode("utf-16-le")
    return [int.from_bytes(b[i:i + 2], "little") for i in range(0, len(b), 2)]


def char_to_keysym(ch: str) -> int:
    if ch == "\n":
        return KEYSYM["enter"]
    if ch == "\t":
        return KEYSYM["tab"]
    cp = ord(ch)
    if 0x20 <= cp <= 0x7E or 0xA0 <= cp <= 0xFF:
        return cp
    return 0x01000000 + cp


def evdev_code(name: str) -> int:
    n = normalize(name)
    if n not in EVDEV:
        raise KeyError(f"unknown key {name!r}")
    return EVDEV[n]


def vk_code(name: str) -> int:
    n = normalize(name)
    if n not in VK:
        raise KeyError(f"unknown key {name!r}")
    return VK[n]
