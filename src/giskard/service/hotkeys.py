"""The stop shortcut: one system-wide key combo that cancels every giskard job.

Default Ctrl+Alt+End ("end the run"): free on Windows and on stock GNOME (Ctrl+Alt+Esc is
GNOME's cycle-panels). Windows uses RegisterHotKey on a thread with its own message loop.
Linux uses the GlobalShortcuts portal: GNOME shows its own dialog the first time so the person
sees and can change the key (never silent), then sends ``Activated`` while giskard runs.
"""

from __future__ import annotations

import sys
import threading
import time
from typing import Callable

DEFAULT_STOP = "ctrl+alt+end"
MODS = ("ctrl", "alt", "shift", "super")
_ALIASES = {"control": "ctrl", "win": "super", "logo": "super", "meta": "super", "escape": "esc"}


def parse_combo(combo: str) -> tuple[frozenset[str], str]:
    """'Ctrl+Alt+End' -> ({'ctrl', 'alt'}, 'end'). Exactly one non-modifier key."""
    parts = [_ALIASES.get(p.strip().lower(), p.strip().lower()) for p in combo.split("+") if p.strip()]
    mods = frozenset(p for p in parts if p in MODS)
    keys = [p for p in parts if p not in MODS]
    if len(keys) != 1:
        raise ValueError(f"a shortcut needs exactly one key besides modifiers: {combo!r}")
    if not mods:
        raise ValueError(f"a system-wide shortcut needs at least one modifier: {combo!r}")
    return mods, keys[0]


# xdg "shortcuts" spec: modifiers CTRL ALT SHIFT LOGO, then an xkb keysym name
_PORTAL_MOD = {"ctrl": "CTRL", "alt": "ALT", "shift": "SHIFT", "super": "LOGO"}
_KEYSYM_NAME = {"end": "End", "home": "Home", "esc": "Escape", "pause": "Pause", "delete": "Delete",
                "insert": "Insert", "pageup": "Page_Up", "pagedown": "Page_Down", "space": "space",
                "enter": "Return", "tab": "Tab", "backspace": "BackSpace"}


def portal_trigger(combo: str) -> str:
    mods, key = parse_combo(combo)
    name = _KEYSYM_NAME.get(key) or (key.upper() if key.startswith("f") and key[1:].isdigit() else key)
    return "+".join([_PORTAL_MOD[m] for m in MODS if m in mods] + [name])


def win_hotkey(combo: str) -> tuple[int, int]:
    """(RegisterHotKey modifiers incl. MOD_NOREPEAT, virtual-key code)."""
    from .. import keys as K
    bits = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "super": 0x8}
    mods, key = parse_combo(combo)
    return sum(bits[m] for m in mods) | 0x4000, K.vk_code(key)


class StopShortcut:
    """Calls ``on_stop`` each time the combo is pressed. ``start()`` returns once the shortcut is
    registered (True) or failed (False, reason in ``error``). ``latency`` holds the last press's
    time (``time.monotonic()``) so tests and logs can measure how fast a stop lands."""

    def __init__(self, on_stop: Callable[[], object], combo: str = DEFAULT_STOP):
        parse_combo(combo)
        self.combo, self.on_stop = combo, on_stop
        self.error: str | None = None
        self.pressed_at: float | None = None
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._impl = None

    def _fire(self) -> None:
        self.pressed_at = time.monotonic()
        try:
            self.on_stop()
        except Exception as e:  # noqa: BLE001
            self.error = f"stop failed: {e}"

    def start(self, timeout: float = 5.0) -> bool:
        self._impl = _WindowsHotkey(self) if sys.platform == "win32" else _PortalShortcut(self)
        self._thread = threading.Thread(target=self._impl.run, name="giskard-stop-shortcut", daemon=True)
        self._thread.start()
        self._ready.wait(timeout)
        return self.error is None and self._ready.is_set()

    def stop(self) -> None:
        if self._impl:
            self._impl.quit()
        if self._thread:
            self._thread.join(2)


class _WindowsHotkey:
    WM_HOTKEY, WM_QUIT, ID = 0x0312, 0x0012, 0x6B01

    def __init__(self, owner: StopShortcut):
        self.o = owner
        self.tid = 0

    def run(self) -> None:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32")
        self.tid = kernel32.GetCurrentThreadId()
        mods, vk = win_hotkey(self.o.combo)
        if not user32.RegisterHotKey(None, self.ID, mods, vk):
            err = ctypes.get_last_error()
            self.o.error = ("another app already uses this shortcut" if err == 1409
                            else f"RegisterHotKey failed (error {err})")
            self.o._ready.set()
            return
        self.o._ready.set()
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == self.WM_HOTKEY and msg.wParam == self.ID:
                    self.o._fire()
        finally:
            user32.UnregisterHotKey(None, self.ID)

    def quit(self) -> None:
        if self.tid:
            import ctypes
            ctypes.WinDLL("user32").PostThreadMessageW(self.tid, self.WM_QUIT, 0, 0)


class _PortalShortcut:
    """GlobalShortcuts portal on its own D-Bus connection and GLib main loop."""
    IFACE = "org.freedesktop.portal.GlobalShortcuts"
    ID = "stop"

    def __init__(self, owner: StopShortcut):
        self.o = owner
        self.loop = None

    def run(self) -> None:
        try:
            import gi
            gi.require_version("GLib", "2.0")
            from gi.repository import Gio, GLib
        except Exception as e:  # noqa: BLE001
            self.o.error = f"no GLib: {e}"
            self.o._ready.set()
            return
        from ..backends.portal import BUS_NAME, OBJ_PATH, register_app_id
        ctx = GLib.MainContext.new()
        ctx.push_thread_default()
        self.loop = GLib.MainLoop.new(ctx, False)
        try:
            addr = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
            bus = Gio.DBusConnection.new_for_address_sync(
                addr, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None, None)
            register_app_id(bus, Gio, GLib)
            sender = bus.get_unique_name().lstrip(":").replace(".", "_")

            def request(method, args_fmt, args, options):
                token = f"giskard_{method.lower()}_{int(time.time() * 1000) % 10**8}"
                path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
                box = {}

                def on_resp(_c, _s, _p, _i, _n, params):
                    box["code"], box["res"] = params.unpack()
                    self.loop.quit()

                sub = bus.signal_subscribe(BUS_NAME, "org.freedesktop.portal.Request", "Response", path,
                                           None, Gio.DBusSignalFlags.NO_MATCH_RULE, on_resp)
                opts = dict(options, handle_token=GLib.Variant("s", token))
                bus.call_sync(BUS_NAME, OBJ_PATH, self.IFACE, method,
                              GLib.Variant(f"({args_fmt}a{{sv}})", (*args, opts)), None,
                              Gio.DBusCallFlags.NONE, -1, None)
                self.loop.run()                    # until Response (the person may take a while)
                bus.signal_unsubscribe(sub)
                if box.get("code") != 0:
                    raise RuntimeError(f"{method} refused (code {box.get('code')})")
                return box["res"]

            r = request("CreateSession", "", (), {"session_handle_token": GLib.Variant("s", "giskard_keys")})
            session = r["session_handle"]
            shortcut = (self.ID, {"description": GLib.Variant("s", "Stop giskard (cancel all jobs)"),
                                  "preferred_trigger": GLib.Variant("s", portal_trigger(self.o.combo))})
            request("BindShortcuts", "oa(sa{sv})s", (session, [shortcut], ""), {})

            def on_activated(_c, _s, _p, _i, _n, params):
                if params.unpack()[1] == self.ID:
                    self.o._fire()

            bus.signal_subscribe(BUS_NAME, self.IFACE, "Activated", OBJ_PATH, None,
                                 Gio.DBusSignalFlags.NONE, on_activated)
        except Exception as e:  # noqa: BLE001
            self.o.error = f"GlobalShortcuts: {e}"
            self.o._ready.set()
            return
        self.o._ready.set()
        self.loop.run()

    def quit(self) -> None:
        if self.loop:
            self.loop.quit()
