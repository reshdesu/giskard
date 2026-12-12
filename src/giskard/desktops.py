"""Private desktops: invisible screens where giskard runs a script while the person keeps working.

One run = one desktop. ``Desktops`` lives in the service; the dashboard (Desktops page, panel
row) talks to it over the service socket. Each desktop gets its own thread for the script and
stays open after the run (so you can see how it went) until it is closed. Stop ends the script
and closes the desktop; Stop everything does that for all of them.

Opt-in: off until the person turns it on. Linux needs the ``mutter`` binary (giskard never
installs it); Windows uses Windows Sandbox on Pro/Enterprise/Education, and on Home offers a
monitor of giskard's own instead (see ``availability``). Everything works offline.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "giskard" / "desktops.json"
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "giskard" / "desktops"
SANDBOX_MB = 2150      # one Windows Sandbox, measured in the spike (2026-12-10)
SANDBOX_START_S = 50   # start + session after wsb connect, measured
EST_MB = 265          # bare headless mutter, measured (review doc 2026-12-09); real use is shown once open
SIZES = [(1920, 1080), (1280, 720), (2560, 1440)]


class Stopped(Exception):
    """The desktop was stopped (Stop, Stop everything or Close)."""


def describe(step) -> str:
    """A short human label for a step, as the tile shows it. Typed text never shows."""
    a, v = step.action, step.value
    word = {"click": "Click", "double_click": "Double-click", "right_click": "Right-click", "move": "Point at",
            "wait": "Wait for", "wait_gone": "Wait for the end of", "close_popup": "Close", "type": "Type",
            "press": "Press", "scroll": "Scroll", "sleep": "Wait", "click_text": "Click", "launch": "Open"}[a]
    if a == "type":
        return "Type text"
    if a == "sleep":
        return f"Wait {float(v):g} s"
    if a == "scroll":
        return "Scroll"
    if a == "launch":
        cmd = v if isinstance(v, str) else " ".join(v)
        return f"Open {Path(cmd.split()[0]).name}"
    if isinstance(v, str) and a not in ("press", "click_text"):
        v = Path(v).stem
    if isinstance(v, (list, tuple)):
        return f"{word} {int(v[0])}, {int(v[1])}"
    return f"{word} “{v}”"


@dataclass
class Desktop:
    id: int
    script: str                       # path
    size: tuple[int, int]
    state: str = "starting"           # starting | running | paused | done | error
    step: int = 0                     # 1-based step about to run / running
    steps: int = 0
    doing: str = ""
    error: str = ""                   # why it needs a look
    failed_start: bool = False
    started: float = field(default_factory=time.time)
    finished: float | None = None
    taken: bool = False               # the person took over its mouse and keys
    window_closed: bool = False       # Windows: its Sandbox window was closed (Start again from step N)
    backend: object = None
    thread: threading.Thread | None = None
    stop: threading.Event = field(default_factory=threading.Event)
    go: threading.Event = field(default_factory=threading.Event)   # set = may run (cleared = paused)

    @property
    def label(self) -> str:
        return f"Desktop {self.id}"

    @property
    def name(self) -> str:
        return Path(self.script).stem

    def info(self) -> dict:
        b = self.backend
        return {"id": self.id, "label": self.label, "name": self.name, "script": self.script,
                "size": list(self.size), "state": self.state, "step": self.step, "steps": self.steps,
                "doing": self.doing, "error": self.error, "failed_start": self.failed_start,
                "started": self.started, "finished": self.finished, "taken": self.taken,
                "window_closed": self.window_closed,
                "memory_mb": round(b.memory_mb()) if b is not None and hasattr(b, "memory_mb") else 0}


def windows_edition() -> str:
    """'home', 'pro' (or better) on Windows; '' elsewhere."""
    if sys.platform != "win32":
        return ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            ed = winreg.QueryValueEx(k, "EditionID")[0]
        return "home" if ed.lower().startswith("core") else "pro"
    except OSError:
        return "pro"


def availability(on: bool) -> dict:
    """What the Desktops page shows: ready, or why not (off / mutter missing / Sandbox off / Home)."""
    if sys.platform.startswith("linux"):
        from .backends.mutter import mutter_path
        if not mutter_path():
            return {"on": on, "ready": False, "reason": "mutter-missing"}
        return {"on": on, "ready": on, "reason": None if on else "off"}
    if sys.platform == "win32":
        if windows_edition() == "home":
            return {"on": on, "ready": False, "reason": "windows-home"}
        import shutil
        if not shutil.which("wsb"):
            return {"on": on, "ready": False, "reason": "sandbox-off"}
        return {"on": on, "ready": on, "reason": None if on else "off"}
    return {"on": on, "ready": False, "reason": "unsupported"}


def default_opener(label: str, size: tuple[int, int]):
    if sys.platform.startswith("linux"):
        from .backends.mutter import MutterDesktop
        return MutterDesktop(label.replace(" ", "-").lower(), size, log_dir=STATE_DIR)
    if sys.platform == "win32":
        from .backends.sandbox import SandboxDesktop
        return SandboxDesktop(label)                  # its screen is its window's size: no size to pick
    raise RuntimeError("private desktops on this system aren't built yet")


def one_at_a_time() -> bool:
    """Windows runs a single Windows Sandbox (Microsoft's FAQ; DesktopsWindows board)."""
    return sys.platform == "win32"


class Desktops:
    """Every private desktop of this service. Thread-safe; all methods return plain dicts."""

    def __init__(self, opener: Callable = default_opener, *, config: Path = CONFIG,
                 bot_factory: Callable | None = None, avail: Callable[[bool], dict] = availability,
                 debug_dir: str | None = None, runs=None, single: bool | None = None):
        self.opener = opener
        self.runs = runs                  # giskard.runs.Runs: last run per script (Failure page)
        self.config = config
        self.avail = avail
        self.debug_dir = debug_dir
        self.bot_factory = bot_factory
        self.single = (one_at_a_time() and opener is default_opener) if single is None else single   # one Sandbox
        self._lock = threading.Lock()
        self._next = 1
        self.items: dict[int, Desktop] = {}

    # -- on/off ---------------------------------------------------------------------------
    def is_on(self) -> bool:
        try:
            return bool(json.loads(self.config.read_text()).get("on"))
        except (OSError, ValueError):
            return False

    def set_on(self, on: bool) -> dict:
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(json.dumps({"on": bool(on)}))
        if not on:
            self.stop_all()
        return self.status()

    def status(self) -> dict:
        with self._lock:
            items = [d.info() for d in sorted(self.items.values(), key=lambda d: d.id)]
        a = self.avail(self.is_on())
        measured = [i["memory_mb"] for i in items if i["memory_mb"]]
        if self.single:                   # Windows Sandbox (spike: ~2.1 GB, ~50 s, screen = its window)
            return {**a, "desktops": items, "memory_mb": sum(measured), "each_mb": SANDBOX_MB,
                    "sizes": [], "one_at_a_time": True, "start_s": SANDBOX_START_S}
        return {**a, "desktops": items, "memory_mb": sum(measured),
                "each_mb": round(sum(measured) / len(measured)) if measured else EST_MB,
                "sizes": [list(s) for s in SIZES]}

    # -- lifecycle ------------------------------------------------------------------------
    def new(self, script: str, size=(1920, 1080)) -> dict:
        a = self.avail(self.is_on())
        if not a["ready"]:
            raise RuntimeError({"off": "private desktops are turned off",
                                "mutter-missing": "private desktops need mutter (sudo apt install mutter)",
                                "sandbox-off": "turn on Windows Sandbox first",
                                "windows-home": "Windows Home has no Sandbox"}.get(a["reason"], "not available here"))
        from .script import Script
        s = Script.load(script)
        with self._lock:
            if self.single and self.items:
                first = min(self.items)
                raise RuntimeError(f"Windows runs one Sandbox at a time: close Desktop {first} first")
            d = Desktop(self._next, str(Path(script)), (int(size[0]), int(size[1])), steps=len(s.steps))
            self._next += 1
            self.items[d.id] = d
        d.go.set()
        d.thread = threading.Thread(target=self._run, args=(d, s), name=f"desktop-{d.id}", daemon=True)
        d.thread.start()
        return d.info()

    def _run(self, d: Desktop, script) -> None:
        try:
            d.backend = self.opener(d.label, d.size)
        except Exception as e:  # noqa: BLE001
            d.state, d.failed_start, d.error, d.finished = "error", True, str(e), time.time()
            return
        if d.stop.is_set():
            return
        self._play(d, script)

    def _play(self, d: Desktop, script, start: int = 0) -> None:
        try:
            self._play_script(d, script, start)
        except Exception as e:  # noqa: BLE001  (never leave a desktop "running" after its thread died)
            if not d.stop.is_set():
                d.state, d.finished, d.error = "error", time.time(), str(e) or type(e).__name__

    def _play_script(self, d: Desktop, script, start: int = 0) -> None:
        d.state = "running"
        from .actions import Bot
        bot = (self.bot_factory or (lambda b: Bot(b, debug_dir=self.debug_dir, sleep=self._sleeper(d))))(d.backend)
        rec = self.runs.begin(d.script, len(script.steps), d.label) if self.runs else None

        def on_step(i, step):
            d.step, d.doing = i + 1, describe(step)
            if rec is not None:
                self.runs.step(rec, i, step)

        try:
            script.run(bot, check=lambda: self._gate(d), on_step=on_step, start=start)
            if rec is not None:
                self.runs.end(rec, "done")
            d.state, d.finished, d.doing = "done", time.time(), ""
        except Stopped:
            if rec is not None:
                self.runs.end(rec, "idle")
        except Exception as e:  # noqa: BLE001
            if _window_closed(e) and not d.stop.is_set():
                if rec is not None:
                    self.runs.end(rec, "idle")       # not the script's fault: no Failure page
                d.window_closed = True
                d.state, d.finished, d.error = "error", time.time(), "Its Windows Sandbox window was closed"
                return
            if not d.stop.is_set():
                if rec is not None:
                    self.runs.fail(rec, e, script)       # before the state: the page reads it on "error"
                d.state, d.finished, d.error = "error", time.time(), _why(e)

    def rerun(self, id, start: int = 0) -> dict:
        """Run again from a step on the same desktop (Failure page: Run again from step N here)."""
        d = self._get(id)
        if d.backend is None or d.failed_start or d.state not in ("error", "done"):
            raise RuntimeError(f"{d.label} can't run again now")
        from .script import Script
        s = Script.load(d.script)
        reopen = d.window_closed
        d.steps, d.step, d.error, d.finished, d.started = len(s.steps), start, "", None, time.time()
        d.go.set()
        if reopen:
            d.state, d.doing = "starting", ""

        def go():
            if reopen:
                try:
                    d.backend.reconnect()          # opens the Sandbox's window again, minimized
                except Exception as e:  # noqa: BLE001
                    d.state, d.finished, d.error = "error", time.time(), str(e) or type(e).__name__
                    return
                d.window_closed = False
            self._play(d, s, start)
        d.thread = threading.Thread(target=go, name=f"desktop-{d.id}", daemon=True)
        d.thread.start()
        return d.info()

    def _gate(self, d: Desktop) -> None:
        """Before each step: stop if asked; wait while paused or taken over."""
        while not d.go.wait(0.05):
            if d.stop.is_set():
                raise Stopped()
        if d.stop.is_set():
            raise Stopped()

    def _sleeper(self, d: Desktop):
        def sleep(seconds: float) -> None:
            end = time.monotonic() + seconds
            while True:
                if d.stop.is_set():
                    raise Stopped()
                left = end - time.monotonic()
                if left <= 0:
                    return
                time.sleep(min(left, 0.05))
        return sleep

    def _get(self, id) -> Desktop:
        with self._lock:
            d = self.items.get(int(id))
        if d is None:
            raise KeyError(f"no desktop {id}")
        return d

    def pause(self, id) -> dict:
        d = self._get(id)
        if d.state in ("running", "starting"):
            d.go.clear()
            d.state = "paused"
        return d.info()

    def resume(self, id) -> dict:
        d = self._get(id)
        if d.state == "paused":
            d.taken = False
            d.state = "running"
            d.go.set()
        return d.info()

    def take_over(self, id) -> dict:
        d = self._get(id)
        if d.backend is None:
            raise RuntimeError(f"{d.label} isn't running")
        if d.state in ("running", "starting"):
            d.go.clear()
            d.state = "paused"
        d.taken = True
        return d.info()

    def give_back(self, id) -> dict:
        d = self._get(id)
        d.taken = False
        return self.resume(id)

    def close(self, id) -> dict:
        """Stop its script (if any) and close the desktop, freeing its memory."""
        d = self._get(id)
        d.stop.set()
        d.go.set()
        with self._lock:
            self.items.pop(d.id, None)
        threading.Thread(target=self._shut, args=(d,), daemon=True).start()
        return {"closed": d.id}

    stop = close

    def _shut(self, d: Desktop) -> None:
        if d.thread is not None:
            d.thread.join(5)
        if d.backend is not None:
            try:
                d.backend.close()
            except Exception:  # noqa: BLE001
                pass

    def stop_all(self) -> int:
        with self._lock:
            ids = list(self.items)
        for i in ids:
            self.close(i)
        return len(ids)

    def shutdown(self) -> None:
        with self._lock:
            ds = list(self.items.values())
            self.items.clear()
        for d in ds:
            d.stop.set()
            d.go.set()
        for d in ds:
            self._shut(d)

    # -- view and take over ---------------------------------------------------------------
    def frame(self, id, width: int = 480, height: int = 270, quality: int = 80) -> dict:
        """The newest picture, scaled to fit width x height, as base64 JPEG."""
        import cv2
        d = self._get(id)
        b = d.backend
        img = b.latest() if b is not None and hasattr(b, "latest") else None
        if img is None:
            return {"id": d.id, "jpeg": None}
        h, w = img.shape[:2]
        s = min(width / w, height / h)
        if s < 1:
            img = cv2.resize(img, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
        return {"id": d.id, "jpeg": base64.b64encode(buf.tobytes()).decode() if ok else None,
                "w": int(img.shape[1]), "h": int(img.shape[0]), "frames": getattr(b, "frames", 0)}

    def input(self, id, events: list) -> int:
        """The person's own mouse and keys while they have taken over: [kind, ...] each."""
        from .geometry import Point
        d = self._get(id)
        if not d.taken:
            raise PermissionError(f"take over {d.label} first")
        b = d.backend
        for ev in events:
            kind = ev[0]
            if kind == "move":
                b.move(Point(float(ev[1]), float(ev[2])))
            elif kind == "button":
                b.button(str(ev[1]), bool(ev[2]))
            elif kind == "scroll":
                b.scroll(int(ev[1]), int(ev[2]))
            elif kind == "key":
                b.keycode(int(ev[1]), bool(ev[2]))
        return len(events)


def _window_closed(e: Exception) -> bool:
    from .backends.sandbox import SandboxClosed
    return isinstance(e, SandboxClosed) or isinstance(getattr(e, "__cause__", None), SandboxClosed)


def _why(e: Exception) -> str:
    from .vision import NotFound
    if isinstance(e, NotFound):
        msg = str(e)
        # "step 3/7 click: crops/rename.png ..." -> "“rename” not found"
        try:
            target = msg.split(": ", 1)[1].split()[0]
            return f"“{Path(target).stem}” not found"
        except IndexError:
            return "a picture wasn't found"
    return str(e) or type(e).__name__
