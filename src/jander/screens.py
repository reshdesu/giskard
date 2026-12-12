"""Which of the computer's screens jander can't see.

On GNOME the share dialog lets the person pick some screens and not others. jander compares the
screens it was given with the desktop's own list (Mutter DisplayConfig) and names the rest, so a
script that looks on an unshared screen is explained instead of just failing. Windows captures
every monitor, so nothing is ever missed there.
"""

from __future__ import annotations

import sys

from .geometry import Rect


def os_screens() -> list[tuple[str, Rect]]:
    """The desktop's screens: connector name (DP-3, HDMI-1) and rectangle in logical pixels.
    Empty when that can't be read (not GNOME, no session bus)."""
    if not sys.platform.startswith("linux"):
        return []
    try:
        from gi.repository import Gio
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        r = bus.call_sync("org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
                          "org.gnome.Mutter.DisplayConfig", "GetCurrentState", None, None,
                          Gio.DBusCallFlags.NONE, 2000, None).unpack()
    except Exception:  # noqa: BLE001
        return []
    return parse_state(r)


def parse_state(state) -> list[tuple[str, Rect]]:
    """GetCurrentState → screens. Layout mode 1 is logical (sizes divided by scale), 2 physical."""
    _serial, monitors, logical, props = state
    modes = {}
    for (conn, *_), mlist, *_ in monitors:
        cur = next((m for m in mlist if m[6].get("is-current")), None)
        if cur:
            modes[conn] = (cur[1], cur[2])
    logical_layout = props.get("layout-mode", 1) == 1
    out = []
    for x, y, scale, transform, _primary, conns, *_ in logical:
        if not conns or conns[0][0] not in modes:
            continue
        w, h = modes[conns[0][0]]
        if transform % 2:                       # 90° and 270°, flipped or not
            w, h = h, w
        if logical_layout and scale:
            w, h = round(w / scale), round(h / scale)
        out.append(("+".join(c[0] for c in conns), Rect(x, y, w, h)))
    return out


def missed(shared: list[Rect], screens: list[tuple[str, Rect]], tol: int = 2) -> list[str]:
    """Names of screens that no shared stream covers."""
    def same(a: Rect, b: Rect) -> bool:
        return all(abs(p - q) <= tol for p, q in ((a.x, b.x), (a.y, b.y), (a.w, b.w), (a.h, b.h)))
    return [name for name, r in screens if not any(same(r, s) for s in shared)]
