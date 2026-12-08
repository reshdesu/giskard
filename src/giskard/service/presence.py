"""Is the person using the computer right now? Screen jobs pause when they are.

The OS idle clock counts giskard's own input too (spike, 2026-12-07: Mutter 3.7 s -> 0.13 s,
GetLastInputInfo 1.6 s -> 0.09 s after one injected move). So :class:`Presence` keeps a ledger
of when giskard itself last sent input: if the idle clock was reset *after* that (beyond a small
margin), someone else did it.

Idle sources: GNOME Mutter IdleMonitor over D-Bus on Linux, GetLastInputInfo on Windows. With
no source (a hidden desktop has nobody on it) the person is treated as away.
"""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from typing import Callable

from ..backends.base import Backend

IdleSource = Callable[[], float | None]      # seconds since the last input of any kind, or None


def mutter_idle() -> float | None:
    try:
        out = subprocess.run(
            ["gdbus", "call", "--session", "--dest", "org.gnome.Mutter.IdleMonitor",
             "--object-path", "/org/gnome/Mutter/IdleMonitor/Core",
             "--method", "org.gnome.Mutter.IdleMonitor.GetIdletime"],
            capture_output=True, text=True, timeout=2).stdout
        # "(uint64 1234,)"
        return int(out.strip().strip("(),").split()[-1]) / 1000.0
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def windows_idle() -> float | None:
    import ctypes
    from ctypes import wintypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    return ((ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0


def default_idle_source() -> IdleSource | None:
    if sys.platform == "win32":
        return windows_idle
    if sys.platform.startswith("linux"):
        return mutter_idle if mutter_idle() is not None else None
    return None


class Presence:
    """``margin``: how long after giskard's own input the idle clock may still read as reset by
    it. ``quiet``: how long the person must leave the computer alone before a paused job resumes."""

    def __init__(self, idle: IdleSource | None, *, margin: float = 0.15, quiet: float = 3.0,
                 clock: Callable[[], float] = time.monotonic):
        self.idle, self.margin, self.quiet, self.clock = idle, margin, quiet, clock
        self._own = float("-inf")
        self._lock = threading.Lock()

    def mark_own_input(self) -> None:
        with self._lock:
            self._own = self.clock()

    def user_input_ago(self) -> float | None:
        """Seconds since the person's (not giskard's) last input, or None when unknown/never."""
        if self.idle is None:
            return None
        idle = self.idle()
        if idle is None:
            return None
        now = self.clock()
        last_any = now - idle
        with self._lock:
            own = self._own
        if last_any <= own + self.margin:
            return None                          # the last input was ours
        return idle

    def person_active(self) -> bool:
        ago = self.user_input_ago()
        return ago is not None and ago < self.quiet

    def wait_until_away(self, check: Callable[[], None] = lambda: None,
                        on_pause: Callable[[], None] = lambda: None,
                        on_resume: Callable[[], None] = lambda: None, poll: float = 0.2) -> bool:
        """Block while the person is active. Returns True if it had to pause."""
        if not self.person_active():
            return False
        on_pause()
        while self.person_active():
            check()
            time.sleep(poll)
        on_resume()
        return True


class TrackedBackend(Backend):
    """Wraps a backend and marks every input it sends as giskard's own."""

    def __init__(self, inner: Backend, presence: Presence):
        self.inner, self.presence = inner, presence
        self.name = inner.name

    def __getattr__(self, item):
        return getattr(self.inner, item)

    def monitors(self):
        return self.inner.monitors()

    def grab(self, region=None):
        return self.inner.grab(region)

    def pointer(self):
        return self.inner.pointer()

    def close(self):
        self.inner.close()

    def _mark(self, fn, *a, **kw):
        self.presence.mark_own_input()
        try:
            return fn(*a, **kw)
        finally:
            self.presence.mark_own_input()

    def move(self, p):
        return self._mark(self.inner.move, p)

    def button(self, button, down):
        return self._mark(self.inner.button, button, down)

    def scroll(self, dx=0, dy=0):
        return self._mark(self.inner.scroll, dx, dy)

    def key(self, name, down):
        return self._mark(self.inner.key, name, down)

    def type_text(self, text, interval=0.0):
        return self._mark(self.inner.type_text, text, interval)
