"""Linux private desktop: one headless mutter on its own D-Bus bus, driven through Mutter's own
RemoteDesktop + ScreenCast API.

Nothing here touches the person's desktop: the compositor has its own bus, its own Wayland
socket and its own seat, so no portal dialog is involved (jander owns the whole session) and
the person's pointer and keyboard are never used. Apps started with ``launch`` get a throwaway
home folder, so they can't read or change the person's files and settings.

Frames come over the person's PipeWire (the stream node is public on it, so the UI could read it
too) through GStreamer. Input is absolute, in stream pixels. Opt-in and needs the ``mutter``
binary (Ubuntu: ``sudo apt install mutter``); ``mutter_path()`` says whether it is there.
"""

from __future__ import annotations

import os
import shlex
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

from .. import keys as K
from ..frame import Frame
from ..geometry import Monitor, Point, Rect, clamp_to_desktop
from .base import Backend

RD = "org.gnome.Mutter.RemoteDesktop"
SC = "org.gnome.Mutter.ScreenCast"
DC = "org.gnome.Mutter.DisplayConfig"
CURSOR_EMBEDDED = 1       # the pointer is drawn into frames, so the live view shows it
BTN_CODES = {"left": 0x110, "right": 0x111, "middle": 0x112}


class DesktopError(RuntimeError):
    pass


def mutter_path() -> str | None:
    """The mutter binary, or None when it isn't installed (the dashboard then shows the hint)."""
    return shutil.which(os.environ.get("JANDER_MUTTER", "mutter"))


def _clean_env(**extra) -> dict:
    env = {k: v for k, v in os.environ.items()
           if k not in ("WAYLAND_DISPLAY", "DISPLAY", "WAYLAND_SOCKET", "DBUS_SESSION_BUS_ADDRESS",
                        "XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP", "DESKTOP_STARTUP_ID", "GNOME_SETUP_DISPLAY")}
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    env.update(extra)
    return env


def _rss_mb(pid: int) -> float:
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


class MutterDesktop(Backend):
    """A private desktop: start it, ``launch`` apps in it, then use it like any backend."""

    name = "mutter"

    def __init__(self, name: str, size: tuple[int, int] = (1920, 1080), *, log_dir: str | Path | None = None,
                 start_timeout: float = 10.0):
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gio, GLib, Gst

        self._Gio, self._GLib, self._Gst = Gio, GLib, Gst
        Gst.init(None)
        self.label = name
        self.size = (int(size[0]), int(size[1]))
        self.socket = f"jander-{name}-{os.getpid()}"
        self.home = Path(tempfile.mkdtemp(prefix=f"jander-{name}-home-"))
        self.log_path = Path(log_dir or self.home) / f"{name}-mutter.log"
        self.apps: list[subprocess.Popen] = []
        self.timings: dict[str, float] = {}
        self._last: np.ndarray | None = None
        self._frames = 0
        self._lock = threading.Lock()
        self._pointer = Point(0, 0)
        self._closed = False
        self.bus_proc = self.proc = self.pipeline = None
        self.bus = None
        try:
            self._start(start_timeout)
        except BaseException:
            self.close()
            raise

    # -- start --------------------------------------------------------------------------
    def _start(self, timeout: float) -> None:
        Gio, GLib = self._Gio, self._GLib
        mutter = mutter_path()
        if not mutter:
            raise DesktopError("mutter isn't installed (Ubuntu: sudo apt install mutter)")
        t0 = time.perf_counter()
        # 1. a private session bus: the compositor and its apps never see the person's
        self.bus_proc = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--nopidfile", "--print-address=1"],
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                         start_new_session=True)
        self.bus_address = self.bus_proc.stdout.readline().strip()
        if not self.bus_address:
            raise DesktopError("couldn't start a private D-Bus bus (dbus-daemon)")
        # 2. headless mutter on that bus
        w, h = self.size
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log = open(self.log_path, "w")
        self.proc = subprocess.Popen([mutter, "--headless", "--no-x11", "--virtual-monitor", f"{w}x{h}",
                                      "--wayland-display", self.socket],
                                     env=_clean_env(DBUS_SESSION_BUS_ADDRESS=self.bus_address, HOME=str(self.home)),
                                     stdout=self._log, stderr=subprocess.STDOUT, start_new_session=True)
        self.bus = Gio.DBusConnection.new_for_address_sync(
            self.bus_address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
            None, None)
        deadline = time.monotonic() + timeout
        while True:
            if self.proc.poll() is not None:
                raise DesktopError(f"mutter quit after {time.perf_counter() - t0:.1f} s (exit code {self.proc.returncode})")
            try:
                self._call(RD, "/org/gnome/Mutter/RemoteDesktop", "org.freedesktop.DBus.Peer", "Ping")
                break
            except GLib.Error:
                if time.monotonic() > deadline:
                    raise DesktopError(f"mutter didn't answer within {timeout:.0f} s")
                time.sleep(0.02)
        self.timings["compositor_s"] = time.perf_counter() - t0
        # 3. Mutter's own remote desktop + screen cast session
        self.rd = self._call(RD, "/org/gnome/Mutter/RemoteDesktop", RD, "CreateSession", None, "(o)")[0]
        sid = self._call(RD, self.rd, "org.freedesktop.DBus.Properties", "Get",
                         GLib.Variant("(ss)", (RD + ".Session", "SessionId")), "(v)")[0]
        sc = self._call(SC, "/org/gnome/Mutter/ScreenCast", SC, "CreateSession",
                        GLib.Variant("(a{sv})", ({"remote-desktop-session-id": GLib.Variant("s", sid)},)), "(o)")[0]
        state = self._call(DC, "/org/gnome/Mutter/DisplayConfig", DC, "GetCurrentState")
        connector = state[1][0][0][0]
        self.stream = self._call(SC, sc, SC + ".Session", "RecordMonitor",
                                 GLib.Variant("(sa{sv})", (connector, {"cursor-mode": GLib.Variant("u", CURSOR_EMBEDDED)})),
                                 "(o)")[0]
        node: dict = {}
        sub = self.bus.signal_subscribe(SC, SC + ".Stream", "PipeWireStreamAdded", self.stream, None, 0,
                                        lambda *a: node.__setitem__("id", a[5][0]))
        self._call(RD, self.rd, RD + ".Session", "Start")
        ctx = GLib.MainContext.default()
        while "id" not in node:
            if time.monotonic() > deadline:
                raise DesktopError("mutter gave no screen stream")
            ctx.iteration(False)
            time.sleep(0.005)
        self.bus.signal_unsubscribe(sub)
        self.node = int(node["id"])
        # 4. frames: newest only, never queued
        self.pipeline = self._Gst.parse_launch(
            f"pipewiresrc path={self.node} always-copy=true keepalive-time=500 ! videoconvert ! video/x-raw,format=BGRx "
            "! appsink name=sink max-buffers=1 drop=true sync=false emit-signals=true")
        self.pipeline.get_by_name("sink").connect("new-sample", self._on_sample)
        # PLAYING blocks until PipeWire links the stream (needs its session manager): don't hang on it
        threading.Thread(target=self.pipeline.set_state, args=(self._Gst.State.PLAYING,), daemon=True).start()
        while self._last is None:
            if time.monotonic() > deadline:
                raise DesktopError(f"no frames from the private desktop (PipeWire node {self.node}); "
                                   "is PipeWire with WirePlumber running?")
            time.sleep(0.01)
        self.timings["first_frame_s"] = time.perf_counter() - t0
        # a new virtual keyboard drops its first event: a harmless Shift tap first
        for down in (True, False):
            self._notify("NotifyKeyboardKeysym", "(ub)", 0xFFE1, down)

    def _call(self, dest, path, iface, method, args=None, rtype=None):
        GLib = self._GLib
        return self.bus.call_sync(dest, path, iface, method, args, GLib.VariantType(rtype) if rtype else None,
                                  self._Gio.DBusCallFlags.NONE, 5000, None).unpack()

    def _notify(self, method: str, fmt: str, *args) -> None:
        if self._closed:
            raise DesktopError("this desktop is closed")
        self.bus.call_sync(RD, self.rd, RD + ".Session", method, self._GLib.Variant(fmt, args), None,
                           self._Gio.DBusCallFlags.NONE, 5000, None)

    def _on_sample(self, sink):
        Gst = self._Gst
        sample = sink.emit("pull-sample")
        caps = sample.get_caps().get_structure(0)
        w, h = caps.get_value("width"), caps.get_value("height")
        buf = sample.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if ok:
            try:
                stride = len(info.data) // h
                img = np.frombuffer(info.data, np.uint8).reshape(h, stride)[:, : w * 4].reshape(h, w, 4)[:, :, :3].copy()
            finally:
                buf.unmap(info)
            with self._lock:
                self._last = img
                self._frames += 1
        return Gst.FlowReturn.OK

    # -- apps ---------------------------------------------------------------------------
    def launch(self, command: str | list[str]) -> int:
        """Start an app inside this desktop, with the throwaway home. Returns its pid."""
        argv = shlex.split(command) if isinstance(command, str) else list(command)
        h = self.home
        env = _clean_env(WAYLAND_DISPLAY=self.socket, DBUS_SESSION_BUS_ADDRESS=self.bus_address, HOME=str(h),
                         XDG_CONFIG_HOME=str(h / ".config"), XDG_DATA_HOME=str(h / ".local/share"),
                         XDG_STATE_HOME=str(h / ".local/state"), XDG_CACHE_HOME=str(h / ".cache"),
                         GDK_BACKEND="wayland", QT_QPA_PLATFORM="wayland", SDL_VIDEODRIVER="wayland",
                         MOZ_ENABLE_WAYLAND="1", ELECTRON_OZONE_PLATFORM_HINT="wayland")
        p = subprocess.Popen(argv, env=env, cwd=h, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        self.apps.append(p)
        return p.pid

    # -- Backend ------------------------------------------------------------------------
    def monitors(self) -> list[Monitor]:
        w, h = self.size
        return [Monitor(self.label, Rect(0, 0, w, h), 1.0, self.stream)]

    def latest(self) -> np.ndarray | None:
        """The newest frame as BGR pixels (shared, don't modify)."""
        with self._lock:
            return self._last

    @property
    def frames(self) -> int:
        return self._frames

    def grab(self, region: Rect | None = None) -> Frame:
        img = self.latest()
        if img is None:
            raise DesktopError("no frame yet")
        f = Frame(img.copy(), Rect(0, 0, img.shape[1], img.shape[0]), 1.0, self.monitors())
        return f.crop(region) if region is not None else f

    def move(self, p: Point) -> None:
        p = clamp_to_desktop(self.monitors(), p)
        self._notify("NotifyPointerMotionAbsolute", "(sdd)", self.stream, float(p.x), float(p.y))
        self._pointer = p

    def button(self, button: str, down: bool) -> None:
        self._notify("NotifyPointerButton", "(ib)", BTN_CODES[button], bool(down))

    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        if dy:
            self._notify("NotifyPointerAxisDiscrete", "(ui)", 0, int(dy))
        if dx:
            self._notify("NotifyPointerAxisDiscrete", "(ui)", 1, int(dx))

    def key(self, name: str, down: bool) -> None:
        self._notify("NotifyKeyboardKeycode", "(ub)", K.evdev_code(name), bool(down))

    def keycode(self, code: int, down: bool) -> None:
        """A raw evdev key code (take over: the person's own key, whatever their layout)."""
        self._notify("NotifyKeyboardKeycode", "(ub)", int(code), bool(down))

    def type_text(self, text: str, interval: float = 0.0) -> None:
        for ch in K.normalize_text(text):
            sym = K.char_to_keysym(ch)
            self._notify("NotifyKeyboardKeysym", "(ub)", sym, True)
            self._notify("NotifyKeyboardKeysym", "(ub)", sym, False)
            if interval:
                time.sleep(interval)

    def pointer(self) -> Point | None:
        return self._pointer

    def memory_mb(self) -> float:
        """Compositor plus the apps it runs, in MB (resident)."""
        pids = [p.pid for p in [self.proc, *self.apps] if p is not None and p.poll() is None]
        return sum(_rss_mb(pid) for pid in pids)

    def alive(self) -> bool:
        return not self._closed and self.proc is not None and self.proc.poll() is None

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self.pipeline is not None:
            self.pipeline.set_state(self._Gst.State.NULL)
        for p in [*self.apps, self.proc, self.bus_proc]:
            if p is None or p.poll() is not None:
                continue
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                p.terminate()
        for p in [*self.apps, self.proc, self.bus_proc]:
            if p is None:
                continue
            try:
                p.wait(3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    p.kill()
        if getattr(self, "_log", None):
            self._log.close()
        shutil.rmtree(self.home, ignore_errors=True)
