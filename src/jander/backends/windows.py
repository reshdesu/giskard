"""Windows backend: mss for capture, SendInput for input.

The process is made per-monitor DPI aware, so Windows reports physical pixels everywhere and
logical = physical (scale 1.0). Pointer moves use MOUSEEVENTF_ABSOLUTE | VIRTUALDESK, which
maps 0..65535 onto the virtual desktop and skips pointer acceleration.

Untested by the author; CI exercises it on a windows-latest runner.
"""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes

import numpy as np

from .. import keys as K
from ..frame import Frame, compose
from ..geometry import Monitor, Point, Rect, clamp_to_desktop
from .base import Backend

if sys.platform != "win32":  # pragma: no cover
    raise ImportError("the windows backend only runs on Windows")

user32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE, MOUSEEVENTF_ABSOLUTE, MOUSEEVENTF_VIRTUALDESK = 0x0001, 0x8000, 0x4000
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP = 0x0020, 0x0040
MOUSEEVENTF_WHEEL, MOUSEEVENTF_HWHEEL = 0x0800, 0x01000
KEYEVENTF_KEYUP, KEYEVENTF_UNICODE, KEYEVENTF_EXTENDEDKEY = 0x0002, 0x0004, 0x0001
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
WHEEL_DELTA = 120
EXTENDED_VK = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C, 0x5D, 0xA3, 0xA5}

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


def _send(*inputs: INPUT) -> None:
    arr = (INPUT * len(inputs))(*inputs)
    n = user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
    if n != len(inputs):
        raise OSError(ctypes.get_last_error(), "SendInput was blocked (UAC prompt or secure desktop?)")


def _mouse(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> INPUT:
    i = INPUT(type=INPUT_MOUSE)
    i.u.mi = MOUSEINPUT(dx, dy, ctypes.c_ulong(data & 0xFFFFFFFF).value, flags, 0, 0)
    return i


def _key(vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
    i = INPUT(type=INPUT_KEYBOARD)
    i.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return i


def cursor_pos() -> Point:
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return Point(pt.x, pt.y)


class WindowsBackend(Backend):
    name = "windows"

    def __init__(self):
        try:
            ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)  # per-monitor aware
        except (OSError, AttributeError):
            user32.SetProcessDPIAware()
        import mss

        self._mss = mss.mss()
        self._monitors = [Monitor(f"monitor-{i}", Rect(m["left"], m["top"], m["width"], m["height"]), 1.0, i)
                          for i, m in enumerate(self._mss.monitors[1:], start=1)]

    def monitors(self) -> list[Monitor]:
        return list(self._monitors)

    def grab(self, region: Rect | None = None) -> Frame:
        parts = []
        for m in self._monitors:
            shot = self._mss.grab(self._mss.monitors[m.handle])
            parts.append((m, np.asarray(shot)[:, :, :3]))
        f = compose(parts)
        return f.crop(region) if region is not None else f

    def move(self, p: Point) -> None:
        p = clamp_to_desktop(self._monitors, p)
        vx, vy = user32.GetSystemMetrics(SM_XVIRTUALSCREEN), user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        vw, vh = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN), user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
        ax = round((p.x - vx) * 65535 / max(1, vw - 1))
        ay = round((p.y - vy) * 65535 / max(1, vh - 1))
        _send(_mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, ax, ay))

    def button(self, button: str, down: bool) -> None:
        flags = {("left", True): MOUSEEVENTF_LEFTDOWN, ("left", False): MOUSEEVENTF_LEFTUP,
                 ("right", True): MOUSEEVENTF_RIGHTDOWN, ("right", False): MOUSEEVENTF_RIGHTUP,
                 ("middle", True): MOUSEEVENTF_MIDDLEDOWN, ("middle", False): MOUSEEVENTF_MIDDLEUP}
        _send(_mouse(flags[(button, down)]))

    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        if dy:
            _send(_mouse(MOUSEEVENTF_WHEEL, data=-int(dy) * WHEEL_DELTA))
        if dx:
            _send(_mouse(MOUSEEVENTF_HWHEEL, data=int(dx) * WHEEL_DELTA))

    def key(self, name: str, down: bool) -> None:
        vk = K.vk_code(name)
        flags = (0 if down else KEYEVENTF_KEYUP) | (KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VK else 0)
        _send(_key(vk=vk, flags=flags))

    def type_text(self, text: str, interval: float = 0.0) -> None:
        for ch in K.normalize_text(text):
            if ch in ("\n", "\t"):                       # real keys: a Unicode tab or newline is ignored by many apps
                name = "enter" if ch == "\n" else "tab"
                self.key(name, True)
                self.key(name, False)
            else:
                units = K.utf16_units(ch)                 # a surrogate pair goes down together, then up together
                _send(*[_key(scan=u, flags=KEYEVENTF_UNICODE) for u in units],
                      *[_key(scan=u, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP) for u in units])
            if interval:
                time.sleep(interval)

    def pointer(self) -> Point | None:
        return cursor_pos()

    def close(self) -> None:
        self._mss.close()
