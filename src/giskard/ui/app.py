"""`giskard ui`: the tray owl and the edge tab, both following the service's state.

Linux runs under XWayland so the tab can sit on the screen edge above other windows
(override-redirect; docs/SPEC.md "Edge panel"). Windows uses a topmost tool window that
doesn't take focus. The tab is drawn from design/mockups/edgetab_spec.py (signed off 2026-12-07).
"""

from __future__ import annotations

import os
import sys
import time

POLL_MS = 250          # status poll; the local socket answers in well under a millisecond
FRAME_MS = 33          # sweep animation, 2 s per lap


def _reduced_motion() -> bool:
    if sys.platform.startswith("linux"):
        try:
            from gi.repository import Gio
            return not Gio.Settings.new("org.gnome.desktop.interface").get_boolean("enable-animations")
        except Exception:  # noqa: BLE001
            return False
    return False


# what each owl state looks like on the tab, by its name on the EdgeTab board
TAB_BOARD_STATE = {"idle": "hidden", "running": "running", "paused": "paused", "permission": "permission",
                   "recording": "recording", "done": "done", "error": "error", "offline": "offline"}


def run(theme: str = "dark", edge: str = "left") -> int:
    app, _ui = build(theme, edge)
    return app.exec()


def inventory(app, ui) -> list[str]:
    """Everything the UI can show, by the data-ui names of the mockups: widgets (objectName),
    tooltips, menu entries, and each state and interaction of the tab. tests/test_no_extras.py
    fails on any name no board shows (no tooltip, menu or state goes in without a mockup)."""
    names = set()
    for w in app.allWidgets():
        if w.isWindow() and not w.objectName():
            names.add(f"unnamed window {type(w).__name__}")
        if w.objectName():
            names.add(w.objectName())
        if w.toolTip():
            names.add(f"{w.objectName() or type(w).__name__}-tooltip")
    names.add(ui.tray.objectName() or "unnamed tray")
    if ui.tray.toolTip():
        names.add("tray-tooltip")
    if ui.tray.contextMenu() is not None:
        names.add("tray-menu")
    names |= {f"edge-tab-state-{s}" for s in TAB_BOARD_STATE.values()}
    names.add("edge-tab-state-hover")
    return sorted(names)


def build(theme: str = "dark", edge: str = "left", poll: bool = True):
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtCore import QByteArray, QRectF, Qt, QTimer
    from PySide6.QtGui import (QColor, QConicalGradient, QGuiApplication, QIcon, QPainter,
                               QPainterPath, QPen)
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

    from ..service.client import Client, ServiceNotRunning
    from . import drawing
    from .state import owl_state

    app = QApplication(sys.argv)
    app.setApplicationName("giskard")
    app.setDesktopFileName("io.github.reshdesu.giskard")
    app.setQuitOnLastWindowClosed(False)
    c = drawing.colours(theme)
    still = _reduced_motion()

    class Tab(QWidget):
        def __init__(self):
            flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
            flags |= Qt.X11BypassWindowManagerHint if sys.platform.startswith("linux") else Qt.Tool
            super().__init__(None, flags)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setFixedSize(drawing.W, drawing.H)
            self.setAccessibleName("giskard")
            self.setObjectName("edge-tab")
            self.state, self.hover, self.t0 = "idle", False, time.monotonic()
            self.parts = []
            self._load()
            self.anim = QTimer(self, interval=FRAME_MS, timeout=self.update)
            self.place()

        def place(self):
            # an outer edge, never the seam between two monitors: leftmost (or rightmost) screen
            screens = QGuiApplication.screens()
            pick = min if edge == "left" else max
            geo = pick(screens, key=lambda s: s.geometry().left()).geometry()
            # the panel (600 px tall) sits 110 px from the top; the tab rides at its middle
            y = geo.top() + 110 + (600 - drawing.H) // 2
            x = geo.left() if edge == "left" else geo.right() - drawing.W + 1
            self.move(x, y)

        def _load(self):
            self.parts = [(QSvgRenderer(QByteArray(svg.encode())), QRectF(*rect))
                          for svg, rect in drawing.tab_parts(self.state, c, edge, self.hover)]

        def set_state(self, state: str):
            if state != self.state:
                self.state = state
                self._load()
                live = drawing.sweep_colour(state, c) is not None and not still
                self.anim.start() if live else self.anim.stop()
                self.update()

        def paintEvent(self, _):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            r, rad = QRectF(0.5, 0.5, drawing.W - 1, drawing.H - 1), 4.0
            path = QPainterPath()   # square on the screen side, 4 px radius on the free side
            if edge == "left":
                path.moveTo(r.left(), r.top()); path.lineTo(r.right() - rad, r.top())
                path.quadTo(r.right(), r.top(), r.right(), r.top() + rad)
                path.lineTo(r.right(), r.bottom() - rad)
                path.quadTo(r.right(), r.bottom(), r.right() - rad, r.bottom())
                path.lineTo(r.left(), r.bottom())
            else:
                path.moveTo(r.right(), r.top()); path.lineTo(r.left() + rad, r.top())
                path.quadTo(r.left(), r.top(), r.left(), r.top() + rad)
                path.lineTo(r.left(), r.bottom() - rad)
                path.quadTo(r.left(), r.bottom(), r.left() + rad, r.bottom())
                path.lineTo(r.right(), r.bottom())
            path.closeSubpath()
            fill = QColor(c["surface_2"])
            if self.hover:          # hover changes colour only: 12% toward the text colour
                t = QColor(c["text"])
                fill = QColor.fromRgbF(fill.redF() * .88 + t.redF() * .12, fill.greenF() * .88 + t.greenF() * .12,
                                       fill.blueF() * .88 + t.blueF() * .12)
            p.fillPath(path, fill)
            edge_c, sweep = QColor(c["border_strong"]), drawing.sweep_colour(self.state, c)
            if sweep and still:
                pen = QPen(QColor(sweep), 1)
            elif sweep:             # CSS conic: edge 0-65%, sweep at 85%, edge at 100%, 2 s per lap
                a = ((time.monotonic() - self.t0) / 2.0 % 1.0) * 360
                g = QConicalGradient(r.center(), 90 - a)
                g.setColorAt(0, edge_c); g.setColorAt(0.15, QColor(sweep))
                g.setColorAt(0.35, edge_c); g.setColorAt(1, edge_c)
                pen = QPen(g, 1)
            else:
                pen = QPen(edge_c, 1)
            # no outline on the side touching the screen edge (EdgeTab board, option B)
            outline = QPainterPath()
            if edge == "left":
                outline.moveTo(r.left(), r.top()); outline.lineTo(r.right() - rad, r.top())
                outline.quadTo(r.right(), r.top(), r.right(), r.top() + rad)
                outline.lineTo(r.right(), r.bottom() - rad)
                outline.quadTo(r.right(), r.bottom(), r.right() - rad, r.bottom())
                outline.lineTo(r.left(), r.bottom())
            else:
                outline.moveTo(r.right(), r.top()); outline.lineTo(r.left() + rad, r.top())
                outline.quadTo(r.left(), r.top(), r.left(), r.top() + rad)
                outline.lineTo(r.left(), r.bottom() - rad)
                outline.quadTo(r.left(), r.bottom(), r.left() + rad, r.bottom())
                outline.lineTo(r.right(), r.bottom())
            p.strokePath(outline, pen)
            for svg, rect in self.parts:
                svg.render(p, rect)

        def enterEvent(self, _):
            self.hover = True
            ui.seen = time.time()
            self._load(); self.update()

        def leaveEvent(self, _):
            self.hover = False
            self._load(); self.update()

    class UI:
        def __init__(self, poll=True):
            self.seen = time.time()   # Done and Needs a look from before the UI started stay quiet
            self.client = None
            self.status = None
            self.tab = Tab()
            self.tray = QSystemTrayIcon()
            self.tray.setObjectName("tray-icons")   # icon only: the tray menu waits for its mockup
            self.tray.activated.connect(lambda *_: setattr(self, "seen", time.time()))
            self.state = None
            self.apply("offline")
            self.tray.show()
            self.tab.show()
            self.timer = QTimer(interval=POLL_MS, timeout=self.poll)
            if poll:
                self.timer.start()
                self.poll()

        def call(self, method, **kw):
            if self.client is None:
                self.client = Client(timeout=0.3)
            return self.client.call(method, **kw)

        def poll(self):
            try:
                self.status = self.call("status")
            except (ServiceNotRunning, OSError, EOFError, Exception):  # noqa: BLE001
                self.client, self.status = None, None
            self.apply(owl_state(self.status, self.seen))

        def apply(self, state):
            self.tab.set_state(state)
            if state != self.state:
                self.state = state
                self.tray.setIcon(QIcon(str(drawing.tray_icon_path(state))))


    ui = UI(poll)
    return app, ui
