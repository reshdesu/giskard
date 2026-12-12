"""Linux (Wayland) backend: one xdg-desktop-portal RemoteDesktop session with screen cast.

The user sees one GNOME dialog naming what is shared (monitors, keyboard, pointer) and can
refuse. The returned restore token is saved so later runs can reuse that grant without asking
again; the user can revoke it in GNOME Settings, or stop the session from the top bar.

Frames come from the PipeWire streams through GStreamer. Pointer moves are absolute and in
each monitor's stream coordinates (logical pixels), so scaling and acceleration don't apply.

Needs PyGObject with GStreamer (Ubuntu: python3-gi, gir1.2-gstreamer-1.0,
gstreamer1.0-pipewire). Not unit-tested in CI; see ``jander doctor --live``.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
import time
from pathlib import Path

import numpy as np

from .. import keys as K
from ..frame import Frame, compose
from ..geometry import Monitor, Point, Rect, clamp_to_desktop, monitor_at
from .base import Backend

BUS_NAME = "org.freedesktop.portal.Desktop"
OBJ_PATH = "/org/freedesktop/portal/desktop"
RD_IFACE = "org.freedesktop.portal.RemoteDesktop"
SC_IFACE = "org.freedesktop.portal.ScreenCast"

DEVICE_KEYBOARD, DEVICE_POINTER = 1, 2
SOURCE_MONITOR = 1
CURSOR_HIDDEN = 1
CURSOR_METADATA = 4   # cursor not drawn into frames; its position comes as stream metadata
PERSIST_UNTIL_REVOKED = 2
BTN_CODES = {"left": 0x110, "right": 0x111, "middle": 0x112}

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "jander"
TOKEN_FILE = CONFIG_DIR / "portal.json"


class PortalError(RuntimeError):
    pass


class PortalDenied(PortalError):
    """The user said no in the dialog (or closed it)."""


def _load_token() -> str | None:
    try:
        return json.loads(TOKEN_FILE.read_text()).get("restore_token")
    except (OSError, ValueError):
        return None


def _save_token(token: str | None) -> None:
    if not token:
        return
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps({"restore_token": token}))
    TOKEN_FILE.chmod(0o600)


def forget_grant() -> bool:
    """Delete the saved restore token so the next run asks again."""
    try:
        TOKEN_FILE.unlink()
        return True
    except FileNotFoundError:
        return False


class NoFrames(PortalError):
    """The screen was shared but a stream never sent a frame."""


class _Stream:
    def __init__(self, node: int, monitor: Monitor, pipeline, sink):
        self.node, self.monitor, self.pipeline, self.sink = node, monitor, pipeline, sink
        self.last: np.ndarray | None = None
        self.lock = threading.Lock()


APP_ID = "io.github.reshdesu.jander"


def register_app_id(bus, Gio, GLib) -> str | None:
    """Tell the portal who we are, so its dialog says "jander" (not "An app") and the screen
    grant belongs to jander whether the service or the CLI asks. Must come before any other
    portal call on this connection. Returns the app id, or None where the portal can't do it
    (older portal, or the id was already set from our systemd unit name)."""
    try:
        bus.call_sync(BUS_NAME, OBJ_PATH, "org.freedesktop.host.portal.Registry", "Register",
                      GLib.Variant("(sa{sv})", (APP_ID, {})), None, Gio.DBusCallFlags.NONE, 2000, None)
        return APP_ID
    except Exception:  # noqa: BLE001
        return None


class PortalBackend(Backend):
    name = "portal"

    def __init__(self, *, persist: bool = True, timeout: float = 120.0, keysym_typing: bool = True,
                 track_cursor: bool = False):
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gio, GLib, Gst

        self._Gio, self._GLib, self._Gst = Gio, GLib, Gst
        Gst.init(None)
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.sender = self.bus.get_unique_name().lstrip(":").replace(".", "_")
        self.timeout = timeout
        self.keysym_typing = keysym_typing
        self.session: str | None = None
        self.streams: list[_Stream] = []
        self._pointer: Point | None = None
        self.track_cursor = track_cursor          # real pointer from cursor metadata (the recorder)
        self.cursor_readers: list = []
        self.cursor_error: str | None = None
        self._closed = False
        self.app_id = register_app_id(self.bus, Gio, GLib)
        try:
            for attempt in range(3):        # a silent stream (GNOME 50, about 1 in 3 starts): start over
                try:
                    self._open(persist)
                    break
                except NoFrames:
                    if attempt == 2:
                        raise
                    self.close()
                    self._closed, self.session = False, None
        except PortalError as e:
            if not isinstance(e, PortalDenied) and self._screen_locked():
                raise PortalError("the screen is locked, so GNOME won't share it; unlock and try again") from e
            raise

    def _screen_locked(self) -> bool:
        try:
            r = self.bus.call_sync("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver",
                                   "GetActive", None, None, self._Gio.DBusCallFlags.NONE, 1000, None)
            return bool(r.unpack()[0])
        except Exception:  # noqa: BLE001
            return False

    # -- portal plumbing ---------------------------------------------------------------
    def _request(self, iface: str, method: str, args_fmt: str, args: tuple, options: dict) -> dict:
        """Call a portal method that answers through a Request object, wait for Response."""
        GLib = self._GLib
        token = "jander_" + secrets.token_hex(6)
        path = f"/org/freedesktop/portal/desktop/request/{self.sender}/{token}"
        result: dict = {}
        done = threading.Event()

        def on_response(_conn, _sender, _path, _iface, _signal, params):
            code, results = params.unpack()
            result["code"], result["results"] = code, results
            done.set()

        sub = self.bus.signal_subscribe(BUS_NAME, "org.freedesktop.portal.Request", "Response", path,
                                        None, self._Gio.DBusSignalFlags.NO_MATCH_RULE, on_response)
        try:
            opts = {k: v for k, v in options.items()}
            opts["handle_token"] = GLib.Variant("s", token)
            self.bus.call_sync(BUS_NAME, OBJ_PATH, iface, method,
                               GLib.Variant(f"({args_fmt}a{{sv}})", (*args, opts)),
                               None, self._Gio.DBusCallFlags.NONE, -1, None)
            ctx = GLib.MainContext.default()
            deadline = time.monotonic() + self.timeout
            while not done.is_set():
                if time.monotonic() > deadline:
                    raise PortalError(f"{method}: no answer from the portal after {self.timeout:.0f}s")
                ctx.iteration(False)
                time.sleep(0.01)
        finally:
            self.bus.signal_unsubscribe(sub)
        if result["code"] == 1:
            raise PortalDenied(f"{method}: permission refused")
        if result["code"] != 0:
            raise PortalError(f"{method}: portal error (code {result['code']})")
        return result["results"]

    def _notify(self, method: str, fmt: str, *args) -> None:
        if self._closed or self.session is None:
            raise PortalError("portal session is closed")
        GLib = self._GLib
        self.bus.call_sync(BUS_NAME, OBJ_PATH, RD_IFACE, method,
                           GLib.Variant(f"(oa{{sv}}{fmt})", (self.session, {}, *args)),
                           None, self._Gio.DBusCallFlags.NONE, -1, None)

    def _open(self, persist: bool) -> None:
        GLib = self._GLib
        r = self._request(RD_IFACE, "CreateSession", "", (),
                          {"session_handle_token": GLib.Variant("s", "jander_" + secrets.token_hex(6))})
        self.session = r["session_handle"]
        self.bus.signal_subscribe(BUS_NAME, "org.freedesktop.portal.Session", "Closed", self.session,
                                  None, self._Gio.DBusSignalFlags.NONE, self._on_closed)

        dev_opts = {"types": GLib.Variant("u", DEVICE_KEYBOARD | DEVICE_POINTER)}
        if persist:
            dev_opts["persist_mode"] = GLib.Variant("u", PERSIST_UNTIL_REVOKED)
            token = _load_token()
            if token:
                dev_opts["restore_token"] = GLib.Variant("s", token)
        self._request(RD_IFACE, "SelectDevices", "o", (self.session,), dev_opts)
        self._request(SC_IFACE, "SelectSources", "o", (self.session,), {
            "types": GLib.Variant("u", SOURCE_MONITOR),
            "multiple": GLib.Variant("b", True),
            "cursor_mode": GLib.Variant("u", self._cursor_mode()),
        })
        r = self._request(RD_IFACE, "Start", "os", (self.session, ""), {})
        if persist:
            _save_token(r.get("restore_token"))
        streams = r.get("streams") or []
        if not streams:
            raise PortalError("no screens were shared")
        if not (r.get("devices", 0) & DEVICE_POINTER):
            # GNOME's dialog has an "Allow remote interaction" switch; without it the session can
            # see but not click. Drop the grant so the next run asks again.
            forget_grant()
            raise PortalDenied("screens were shared but keyboard and mouse control was not allowed: "
                               "run again and turn on 'Allow remote interaction' in GNOME's dialog")
        # One PipeWire connection per stream: dup'd copies of a single fd share one socket, and a
        # second pipewiresrc on it never gets frames (seen with two monitors on GNOME 50).
        for node, props in streams:
            x, y = props.get("position", (0, 0))
            w, h = props.get("size", (0, 0))
            mon = Monitor(f"stream-{node}", Rect(x, y, w, h), 1.0, node)
            self.streams.append(self._pipeline(self._pipewire_fd(), node, mon))
        self._wait_first_frames()
        if self.track_cursor:
            self._start_cursor_readers()

    def _cursor_mode(self) -> int:
        """Metadata where the portal offers it (GNOME does), so the recorder can see the real
        pointer; frames look the same either way (no cursor drawn)."""
        try:
            r = self.bus.call_sync(BUS_NAME, OBJ_PATH, "org.freedesktop.DBus.Properties", "Get",
                                   self._GLib.Variant("(ss)", (SC_IFACE, "AvailableCursorModes")),
                                   None, self._Gio.DBusCallFlags.NONE, 2000, None)
            return CURSOR_METADATA if r.unpack()[0] & CURSOR_METADATA else CURSOR_HIDDEN
        except Exception:  # noqa: BLE001
            return CURSOR_HIDDEN

    def _start_cursor_readers(self) -> None:
        """One pw_cursor helper per stream, each on its own PipeWire connection."""
        from ..native import CursorReader, NativeBuildError
        try:
            for st in self.streams:
                self.cursor_readers.append(
                    CursorReader(self._pipewire_fd(), st.node, lambda pos, st=st: self._on_cursor(st, pos)))
        except (NativeBuildError, OSError) as e:
            self.cursor_error = str(e)

    def _on_cursor(self, st: "_Stream", pos) -> None:
        if pos is None:
            return
        r = st.monitor.rect
        img = st.last
        sx = r.w / img.shape[1] if img is not None and img.shape[1] else 1.0   # stream px -> layout
        sy = r.h / img.shape[0] if img is not None and img.shape[0] else 1.0
        self._pointer = Point(r.x + round(pos[0] * sx), r.y + round(pos[1] * sy))

    def _pipewire_fd(self) -> int:
        GLib = self._GLib
        ret, fds = self.bus.call_with_unix_fd_list_sync(
            BUS_NAME, OBJ_PATH, SC_IFACE, "OpenPipeWireRemote",
            GLib.Variant("(oa{sv})", (self.session, {})), GLib.VariantType("(h)"),
            self._Gio.DBusCallFlags.NONE, -1, None, None)
        return fds.get(ret.unpack()[0])

    def _pipeline(self, fd: int, node: int, mon: Monitor) -> _Stream:
        Gst = self._Gst
        desc = (f"pipewiresrc fd={fd} path={node} always-copy=true keepalive-time=1000 "
                f"! videoconvert ! video/x-raw,format=BGRx "
                f"! appsink name=sink max-buffers=1 drop=true sync=false emit-signals=false")
        pipeline = Gst.parse_launch(desc)
        sink = pipeline.get_by_name("sink")
        pipeline.set_state(Gst.State.PLAYING)
        return _Stream(node, mon, pipeline, sink)

    def _pull(self, s: _Stream, timeout_s: float = 0.0) -> np.ndarray | None:
        Gst = self._Gst
        sample = s.sink.emit("try-pull-sample", int(timeout_s * Gst.SECOND))
        if sample is None:
            return s.last
        caps = sample.get_caps().get_structure(0)
        w, h = caps.get_value("width"), caps.get_value("height")
        buf = sample.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if not ok:
            return s.last
        try:
            stride = len(info.data) // h
            arr = np.frombuffer(info.data, np.uint8).reshape(h, stride)[:, : w * 4].reshape(h, w, 4)
            img = arr[:, :, :3].copy()
        finally:
            buf.unmap(info)
        with s.lock:
            s.last = img
            if s.monitor.rect.w:
                scale = w / s.monitor.rect.w
                if abs(scale - s.monitor.scale) > 1e-3:
                    s.monitor = Monitor(s.monitor.name, s.monitor.rect, scale, s.monitor.handle)
        return img

    def _wait_first_frames(self, timeout: float = 4.0) -> None:
        deadline = time.monotonic() + timeout
        for s in self.streams:
            while s.last is None and time.monotonic() < deadline:
                self._pull(s, 0.2)
            if s.last is None:
                raise NoFrames(f"no frames from PipeWire stream {s.node}")

    def _on_closed(self, *_):
        self._closed = True

    # -- Backend -----------------------------------------------------------------------
    def monitors(self) -> list[Monitor]:
        return [s.monitor for s in self.streams]

    def grab(self, region: Rect | None = None) -> Frame:
        parts = []
        for s in self.streams:
            img = self._pull(s)
            parts.append((s.monitor, img))
        f = compose(parts)
        return f.crop(region) if region is not None else f

    def move(self, p: Point) -> None:
        mons = self.monitors()
        p = clamp_to_desktop(mons, p)
        m = monitor_at(mons, p)
        assert m is not None
        self._notify("NotifyPointerMotionAbsolute", "udd", m.handle, p.x - m.rect.x, p.y - m.rect.y)
        self._pointer = p

    def button(self, button: str, down: bool) -> None:
        self._notify("NotifyPointerButton", "iu", BTN_CODES[button], 1 if down else 0)

    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        if dy:
            self._notify("NotifyPointerAxisDiscrete", "ui", 0, int(dy))
        if dx:
            self._notify("NotifyPointerAxisDiscrete", "ui", 1, int(dx))

    def key(self, name: str, down: bool) -> None:
        self._notify("NotifyKeyboardKeycode", "iu", K.evdev_code(name), 1 if down else 0)

    def type_text(self, text: str, interval: float = 0.0) -> None:
        if not self.keysym_typing:
            return super().type_text(text, interval)
        for ch in K.normalize_text(text):
            sym = K.char_to_keysym(ch)
            self._notify("NotifyKeyboardKeysym", "iu", sym, 1)
            self._notify("NotifyKeyboardKeysym", "iu", sym, 0)
            if interval:
                time.sleep(interval)

    @property
    def pointer_is_real(self) -> bool:
        return bool(self.cursor_readers) and any(c.proc.poll() is None for c in self.cursor_readers)

    def pointer(self) -> Point | None:
        return self._pointer

    def close(self) -> None:
        for c in self.cursor_readers:
            c.close()
        self.cursor_readers = []
        for s in self.streams:
            s.pipeline.set_state(self._Gst.State.NULL)
        self.streams = []
        if self.session and not self._closed:
            try:
                self.bus.call_sync(BUS_NAME, self.session, "org.freedesktop.portal.Session", "Close",
                                   None, None, self._Gio.DBusCallFlags.NONE, -1, None)
            except Exception:
                pass
        self._closed = True
