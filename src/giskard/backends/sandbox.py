"""Windows private desktop: one Windows Sandbox, driven by giskard's helper inside it.

Measured in the spike (2026-12-10, spikes/windows-sandbox): a Sandbox starts in 10-15 s, its user
session only exists after ``wsb connect`` (+20-30 s), so about 50 s in all; about 2.1 GB; Windows runs
one at a time. Its screen is the size of its window (1008 x 599 by default). giskard sees and types in
it only while that window is open: minimized is fine (we minimize it right away, the person decided
2026-12-11), closed disconnects the session, and ``reconnect()`` opens it again ("Start again").

The helper (``giskard.sandbox_agent``) runs with the host's own Python and giskard, mapped read-only at
the same paths, and listens on TCP inside the Sandbox's network. Nothing is downloaded: offline.
"""
from __future__ import annotations

import base64
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

from .. import keys as K
from ..frame import Frame
from ..geometry import Monitor, Point, Rect, clamp_to_desktop
from .base import Backend

PORT = 47800
EST_MB = 2150                  # one Sandbox, measured (spike: ~2.1 GB)
POLL_S = 0.25                  # live preview rate (the person's own picture of it)
EVDEV_NAME = {v: k for k, v in K.EVDEV.items()}


class SandboxError(RuntimeError):
    pass


class SandboxClosed(SandboxError):
    """The Sandbox's window was closed: giskard can't see or type in it until it is opened again."""

    def __init__(self, msg: str = "its Windows Sandbox window was closed"):
        super().__init__(msg)


def wsb(*args, timeout: float = 120) -> subprocess.CompletedProcess:
    flags = 0x08000000 if sys.platform == "win32" else 0                    # CREATE_NO_WINDOW
    return subprocess.run(["wsb", *args], capture_output=True, text=True, timeout=timeout, creationflags=flags)


def minimize_sandbox_window(timeout: float = 20) -> bool:
    """Minimize the Sandbox's own window (without stealing focus) as soon as it shows."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    user32, k32 = ctypes.windll.user32, ctypes.windll.kernel32

    def exe(pid: int) -> str:
        h = k32.OpenProcess(0x1000, False, pid)                               # QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(520); n = wintypes.DWORD(520)
            return buf.value if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
        finally:
            k32.CloseHandle(h)

    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def cb(h, _):
            if user32.IsWindowVisible(h):
                pid = wintypes.DWORD(); user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if "windowssandbox" in Path(exe(pid.value)).name.lower().replace(" ", ""):
                    found.append(h)
            return True
        user32.EnumWindows(cb, 0)
        if found:
            for h in found:
                if not user32.IsIconic(h):
                    user32.ShowWindow(h, 7)                                   # SW_SHOWMINNOACTIVE
            return True
        time.sleep(0.5)
    return False


def elevated() -> bool:
    """giskard running as administrator: Windows Sandbox then refuses to start ("Cancelled"), VM run 2026-12-11."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (OSError, AttributeError):
        return False


def mapped_folders() -> list[tuple[str, str, bool]]:
    """Host Python, giskard and its packages, read-only at the same paths inside the Sandbox."""
    import giskard
    want = [Path(sys.base_prefix), Path(giskard.__file__).resolve().parents[1]]
    want += [Path(p) for p in sys.path if p and Path(p).is_dir() and "site-packages" in p]
    out: list[Path] = []
    for p in sorted({w.resolve() for w in want}, key=lambda p: len(p.parts)):
        if not any(p == o or o in p.parents for o in out):                    # no folder inside another
            out.append(p)
    return [(str(p), str(p), True) for p in out]


def config_xml(folders, work: str) -> str:
    def m(host, inside, ro):
        return (f"<MappedFolder><HostFolder>{host}</HostFolder><SandboxFolder>{inside}</SandboxFolder>"
                f"<ReadOnly>{'true' if ro else 'false'}</ReadOnly></MappedFolder>")
    return ("<Configuration><Networking>Enable</Networking><MappedFolders>"
            + "".join(m(*f) for f in folders) + m(work, r"C:\gk", False) + "</MappedFolders></Configuration>")


class SandboxDesktop(Backend):
    name = "sandbox"

    def __init__(self, label: str = "Desktop 1", *, run=wsb, popen=subprocess.Popen, minimize=minimize_sandbox_window,
                 folders=None, port: int = PORT, connect_timeout: float = 90, agent_timeout: float = 60,
                 poll: float = POLL_S, on_stage=None, token: str | None = None):
        self.label = label
        self.token = token or secrets.token_hex(16)            # the agent answers only this host
        self.run, self.popen, self.minimize = run, popen, minimize
        self.port, self.poll = port, poll
        self.connect_timeout, self.agent_timeout = connect_timeout, agent_timeout
        self.on_stage = on_stage or (lambda s: None)
        self.work = Path(tempfile.mkdtemp(prefix="giskard-sandbox-"))
        self.folders = mapped_folders() if folders is None else folders
        self.id = ""
        self.ip = ""
        self.conn_proc = None
        self.sock = None
        self.f = None
        self._io = threading.Lock()
        self._lock = threading.Lock()
        self._last: np.ndarray | None = None
        self._frames = 0
        self._pointer: Point | None = None
        self.window_closed = False
        self._closed = False
        self._poller = None
        try:
            self._start()
        except BaseException:
            self.close()
            raise

    # -- start ----------------------------------------------------------------------------
    def _start(self) -> None:
        self.on_stage("starting")
        r = self.run("start", "--config", config_xml(self.folders, str(self.work)), timeout=180)
        m = re.search(r"[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}", (r.stdout or "") + (r.stderr or ""))
        if r.returncode != 0 or not m:
            why = (r.stderr or r.stdout or "").strip()
            if "Cancelled" in why and elevated():
                raise SandboxError("Windows Sandbox won't start for giskard running as administrator. "
                                   "Start giskard normally, without Run as administrator.")
            raise SandboxError(f"Windows Sandbox didn't start: {why[:300]}")
        self.id = m.group(0)
        rule = (f"netsh advfirewall firewall add rule name=giskard-agent dir=in action=allow protocol=TCP "
                f"localport={self.port}")
        if self.run("exec", "--id", self.id, "-c", rule, "-r", "System", timeout=60).returncode != 0:
            raise SandboxError("couldn't open giskard's port inside the Sandbox")
        self._open_window()
        self._start_agent()
        r = self.run("ip", "--id", self.id, timeout=30)
        self.ip = (r.stdout or "").strip().split()[-1] if r.returncode == 0 and (r.stdout or "").strip() else ""
        if not self.ip:
            raise SandboxError("the Sandbox has no network address")
        self._dial(self.agent_timeout)
        self._poller = threading.Thread(target=self._poll, name=f"{self.label}-frames", daemon=True)
        self._poller.start()

    def _open_window(self) -> None:
        """``wsb connect`` opens the Sandbox's window, which creates its user session; minimize it."""
        self.on_stage("connecting")
        if self.conn_proc is not None and self.conn_proc.poll() is None:
            self.conn_proc.terminate()
        self.conn_proc = self.popen(["wsb", "connect", "--id", self.id])
        threading.Thread(target=self.minimize, kwargs={"timeout": self.connect_timeout}, daemon=True).start()
        end = time.monotonic() + self.connect_timeout
        while time.monotonic() < end:
            if self.run("exec", "--id", self.id, "-c", "cmd /c exit 0", "-r", "ExistingLogin", timeout=30).returncode == 0:
                self.minimize(timeout=5)          # again once the session is up: the window can restore itself
                return
            time.sleep(1)
        raise SandboxError("the Sandbox's session didn't open")

    def _start_agent(self) -> None:
        paths = ";".join(f[1] for f in self.folders if f[1] != str(Path(sys.base_prefix).resolve()))
        py = Path(sys.base_prefix) / "python.exe"
        (self.work / "agent.cmd").write_text(
            "@echo off\n"
            f'set "PYTHONPATH={paths}"\nset "GISKARD_AGENT_PORT={self.port}"\n'
            f'set "GISKARD_AGENT_TOKEN={self.token}"\n'
            f'"{py}" -m giskard.sandbox_agent > C:\\gk\\agent.log 2>&1\n', encoding="utf-8")
        cmd = ('powershell -NoProfile -c "Start-Process cmd -ArgumentList '
               "'/c C:\\gk\\agent.cmd' -WindowStyle Hidden\"")
        if self.run("exec", "--id", self.id, "-c", cmd, "-r", "ExistingLogin", timeout=60).returncode != 0:
            raise SandboxError("giskard's helper didn't start inside the Sandbox")

    def _dial(self, timeout: float) -> None:
        end = time.monotonic() + timeout
        err: Exception | None = None
        while time.monotonic() < end and not self._closed:
            try:
                s = socket.create_connection((self.ip, self.port), timeout=10)
                f = s.makefile("rwb")
                with self._io:
                    if self.sock is not None:
                        self.sock.close()
                    self.sock, self.f = s, f
                if self._call({"op": "hello", "token": self.token}).get("ok") and self._call({"op": "ping"}).get("ok"):
                    return
            except OSError as e:
                err = e
            time.sleep(1)
        log = self.work / "agent.log"
        tail = log.read_text(errors="replace")[-300:] if log.exists() else ""
        raise SandboxError(f"giskard's helper in the Sandbox didn't answer ({err}) {tail}".strip())

    def reconnect(self) -> None:
        """Open the Sandbox's window again after it was closed (Start again from step N)."""
        self._open_window()
        try:
            self._dial(10)
        except SandboxError:
            self._start_agent()
            self._dial(self.agent_timeout)
        self.window_closed = False
        self._frame()                                                     # proves we can see it again

    # -- talking to the helper ----------------------------------------------------------------
    def _call(self, m: dict) -> dict:
        with self._io:
            if self.f is None:
                raise SandboxError("not connected to the Sandbox")
            try:
                self.f.write(json.dumps(m).encode() + b"\n"); self.f.flush()
                line = self.f.readline()
            except OSError as e:
                raise SandboxError(f"lost the Sandbox's helper: {e}") from e
        if not line:
            raise SandboxError("the Sandbox's helper hung up")
        return json.loads(line)

    def _do(self, **m) -> dict:
        if self.window_closed:
            raise SandboxClosed()
        r = self._call(m)
        if not r.get("ok"):
            if r.get("closed"):
                self.window_closed = True
                raise SandboxClosed()
            raise SandboxError(r.get("error", "the Sandbox's helper failed"))
        return r

    def _frame(self) -> np.ndarray:
        import cv2
        r = self._do(op="grab")
        img = cv2.imdecode(np.frombuffer(base64.b64decode(r["png"]), np.uint8), cv2.IMREAD_COLOR)
        with self._lock:
            self._last = img
            self._frames += 1
        return img

    def _poll(self) -> None:
        while not self._closed:
            if not self.window_closed:
                try:
                    self._frame()
                except SandboxError:
                    pass
            time.sleep(self.poll)

    # -- Backend --------------------------------------------------------------------------------
    def monitors(self) -> list[Monitor]:
        img = self.latest()
        w, h = (img.shape[1], img.shape[0]) if img is not None else (1008, 599)
        return [Monitor(self.label, Rect(0, 0, w, h), 1.0, 0)]

    def latest(self) -> np.ndarray | None:
        with self._lock:
            return self._last

    @property
    def frames(self) -> int:
        return self._frames

    def grab(self, region: Rect | None = None) -> Frame:
        img = self._frame()
        f = Frame(img.copy(), Rect(0, 0, img.shape[1], img.shape[0]), 1.0, self.monitors())
        return f.crop(region) if region is not None else f

    def move(self, p: Point) -> None:
        p = clamp_to_desktop(self.monitors(), p)
        self._do(op="move", x=p.x, y=p.y)
        self._pointer = p

    def button(self, button: str, down: bool) -> None:
        self._do(op="button", button=button, down=bool(down))

    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        self._do(op="scroll", dx=int(dx), dy=int(dy))

    def key(self, name: str, down: bool) -> None:
        self._do(op="key", name=K.normalize(name), down=bool(down))

    def keycode(self, code: int, down: bool) -> None:
        """The person's own key while they have taken over (an evdev code, as the live view sends)."""
        name = EVDEV_NAME.get(int(code))
        if name is not None and name in K.VK:
            self._do(op="key", name=name, down=bool(down))

    def type_text(self, text: str, interval: float = 0.0) -> None:
        self._do(op="type", text=text)

    def launch(self, command: str | list[str]) -> int:
        self._do(op="launch", cmd=command if isinstance(command, str) else subprocess.list2cmdline(command))
        return 0

    def pointer(self) -> Point | None:
        return self._pointer

    def memory_mb(self) -> float:
        return EST_MB if not self._closed and self.id else 0

    def alive(self) -> bool:
        return not self._closed and bool(self.id)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        with self._io:
            if self.sock is not None:
                try:
                    self.sock.close()
                except OSError:
                    pass
            self.sock = self.f = None
        if self.id:
            try:
                self.run("stop", "--id", self.id, timeout=60)
            except (OSError, subprocess.SubprocessError):
                pass
        if self.conn_proc is not None and self.conn_proc.poll() is None:
            self.conn_proc.terminate()
        shutil.rmtree(self.work, ignore_errors=True)


def available() -> bool:
    return sys.platform == "win32" and shutil.which("wsb") is not None and os.environ.get("GISKARD_NO_SANDBOX") is None
