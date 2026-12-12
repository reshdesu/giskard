"""Protected apps: jander never captures the screen, clicks or types while one of them is running
(decided 2026-12-09).

Games forbid automated input (Wakfu's rules ban bots), so one slip, such as a script started by
accident or an agent aiming at the wrong window, could cost an account. The guard is on by
default, in every build and in CI. The list is ``protected.txt`` in jander's config folder, one
name per line (matched, case ignored, against running process names and command lines); it is
created with the defaults below the first time it is read.

User switch (decided 2026-12-12): ``jander protected off`` turns the guard off for everyone on
this computer until ``jander protected on``. It is off by default and prints a caution first:
games ban automation, and with the guard off a script or agent can act on a running game. The
choice is the file ``protection.txt`` in jander's config folder (``off`` or ``on``); the running
service reads it within a couple of seconds, and ``jander doctor`` warns while it is off.

Dev override, for the local dev setup only: a line ``JANDER_DEV_ALLOW_PROTECTED=1`` in
``.env.local`` at the root of a git checkout of jander (gitignored, never committed). It is read
only when jander runs from that checkout, so installed and packaged builds can't be overridden,
and an environment variable alone does nothing.

How it stays invisible to anti-cheat: jander only reads the list of running process names, as
any task manager does. It never opens, reads or injects into another process, installs no driver,
and while a protected app runs it sends no input and takes no screenshots at all.

Checked by process, not by focused window: GNOME Wayland does not tell apps which window has
focus, and "while the game runs at all" is the safer rule anyway. Works offline on both OSes.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

DEFAULTS = (
    # games the person plays
    "wakfu", "dofus",
    # any Steam game (Linux and Windows paths; Proton games too)
    "steamapps/common", "steamapps\\common",
    # anti-cheat services: if one runs, a protected game is running
    "easyanticheat", "beservice", "battleye", "vgc.exe", "vgtray", "faceit", "ace-base", "nprotect", "xigncode",
)
OVERRIDE = "JANDER_DEV_ALLOW_PROTECTED"
CACHE_S = 2.0


CAUTION = ("Caution: games forbid automation, and their anti-cheat or rules can ban your account.\n"
           "With the protected-apps check off, a script, hotkey, schedule or agent can click, type or\n"
           "take screenshots while a game runs. Turn it back on with: jander protected on")


def switch_path() -> Path:
    from .mcp import config_dir
    return config_dir() / "protection.txt"


def user_switched_off(path: Path | None = None) -> bool:
    """True when the person turned the guard off with ``jander protected off``."""
    try:
        return (path or switch_path()).read_text(encoding="utf-8").strip().lower() == "off"
    except OSError:
        return False


def set_user_switch(on: bool, path: Path | None = None) -> Path:
    path = path or switch_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("on\n" if on else "off\n", encoding="utf-8")
    return path


class ProtectedAppRunning(RuntimeError):
    pass


def list_path() -> Path:
    from .mcp import config_dir
    return config_dir() / "protected.txt"


def names(path: Path | None = None) -> list[str]:
    path = path or list_path()
    if not path.exists():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# jander pauses (no screenshots, clicks or keys) while one of these is running.\n"
                            "# One name per line, matched against process names and command lines (case ignored).\n"
                            + "".join(f"{n}\n" for n in DEFAULTS), encoding="utf-8")
        except OSError:
            return list(DEFAULTS)
    out = [ln.strip().lower() for ln in path.read_text(encoding="utf-8").splitlines()]
    return [n for n in out if n and not n.startswith("#")]


def dev_override(root: Path | None = None) -> bool:
    """True only in a source checkout whose untracked .env.local sets the override."""
    root = root or Path(__file__).resolve().parents[2]
    if not ((root / ".git").exists() and (root / "pyproject.toml").exists()):
        return False                       # installed or packaged: no override, ever
    env = root / ".env.local"
    try:
        lines = env.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    return any(ln.strip().replace(" ", "") == f"{OVERRIDE}=1" for ln in lines)


def processes() -> list[str]:
    """Lower-case 'name cmdline' of every running process this user can see."""
    if sys.platform == "win32":
        return _windows_processes()
    out = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            comm = (d / "comm").read_text().strip()
            cmd = (d / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            continue
        out.append(f"{comm} {cmd}".lower())
    return out


def _windows_processes() -> list[str]:
    """Program names from a process snapshot (no process is ever opened), plus "steamapps\\common"
    when Steam reports a running game (HKCU\\Software\\Valve\\Steam RunningAppID, set by Steam)."""
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
    k32 = ctypes.WinDLL("kernel32")
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)          # TH32CS_SNAPPROCESS
    out = []
    e = Entry(); e.dwSize = ctypes.sizeof(Entry)
    try:
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append(e.szExeFile.lower())
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            if winreg.QueryValueEx(k, "RunningAppID")[0]:
                out.append("steamapps\\common (steam reports a running game)")
    except OSError:
        pass
    return out


class Guard:
    """Call ``check()`` before any input. Raises ProtectedAppRunning while a protected app runs."""

    def __init__(self, path: Path | None = None, list_processes=processes, clock=time.monotonic,
                 switch: Path | None = None):
        self.path, self._list, self._clock, self._switch = path, list_processes, clock, switch
        self._at, self._hit = -CACHE_S, None

    def running(self) -> str | None:
        now = self._clock()
        if now - self._at >= CACHE_S:
            watch = names(self.path)
            procs = self._list()
            self._hit = next((n for n in watch for p in procs if n in p), None)
            self._at = now
        return self._hit

    def check(self) -> None:
        if dev_override():
            return
        if user_switched_off(self._switch):
            return
        hit = self.running()
        if hit:
            raise ProtectedAppRunning(
                f"jander is paused while {hit} is running (protected app, so a script can't "
                f"act on a game by accident). Close it, or edit {self.path or list_path()}.")
