"""The edge panel window itself (spike). Plain Qt, so the same file runs on Linux and Windows.

Hidden, only a small arrow tab shows; an invisible strip along the edge senses the pointer.
Touching the edge slides the panel out; leaving slides it back after a short delay. Dragging
the tab moves it to any outer screen edge (left, right, bottom) on any monitor; it snaps to
the nearest one and remembers where it was.

On Linux (GNOME Wayland) run it under XWayland (QT_QPA_PLATFORM=xcb) so stay-on-top works.

    python spikes/edge_panel_window.py --state state.json --log log.json --seconds 60

Colours are loud on purpose (magenta panel, cyan tab) so the test harness can find them.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time

from PySide6.QtCore import QElapsedTimer, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPolygon, QRegion
from PySide6.QtWidgets import QApplication, QWidget

TAB_W, TAB_L = 14, 44       # tab thickness (out from the edge) and length (along the edge)
STRIP = 3                   # invisible hover strip thickness
PANEL_W, PANEL_L = 334, 560  # open thickness (320 panel + 14 tab riding on its free side) and length
DURATION_MS = 200
HIDE_DELAY_MS = 350
TAB_DWELL_MS = 120          # hovering the tab itself opens after a short dwell, so it can be dragged
DRAG_SLOP = 6
BYPASS = os.environ.get("GISKARD_PANEL_BYPASS", "1") == "1"


def animations_enabled() -> bool:
    """GNOME's 'Reduce animation' switch, and Windows' 'Animation effects'."""
    if sys.platform == "win32":
        import ctypes
        val = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(val), 0)  # SPI_GETCLIENTAREAANIMATION
        return bool(val.value)
    try:
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"],
                             capture_output=True, text=True, timeout=2).stdout.strip()
        return out != "false"
    except Exception:
        return True


def ease_out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


def outer_edges(screen_rects: list[QRect]) -> dict:
    """For each screen, which of left/right/bottom are real outer edges (no screen beyond them)."""
    out = {}
    for i, r in enumerate(screen_rects):
        def blocked(test):
            return any(j != i and test(o) for j, o in enumerate(screen_rects))
        ov_y = lambda o: o.top() <= r.bottom() and o.bottom() >= r.top()
        ov_x = lambda o: o.left() <= r.right() and o.right() >= r.left()
        out[i] = {
            "left": not blocked(lambda o: o.right() + 1 == r.left() and ov_y(o)),
            "right": not blocked(lambda o: o.left() == r.right() + 1 and ov_y(o)),
            "bottom": not blocked(lambda o: o.top() == r.bottom() + 1 and ov_x(o)),
            "top": not blocked(lambda o: o.bottom() + 1 == r.top() and ov_x(o)),
        }
    return out


class EdgePanel(QWidget):
    def __init__(self, state_path: str, log: list):
        flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
        if BYPASS:
            # X11 override-redirect: mutter doesn't move us into the work area (off the dock/top bar).
            flags |= Qt.X11BypassWindowManagerHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.state_path, self.log = state_path, log
        self.screens = [s.geometry() for s in QGuiApplication.screens()]
        self.edges = outer_edges(self.screens)
        st = self._load()
        self.screen_i, self.edge, self.pos_along = st["screen"], st["edge"], st["along"]
        self.thick = TAB_W                    # current thickness, animated
        self.anim_from = self.anim_to = TAB_W
        self.clock = QElapsedTimer()
        self.tick = QTimer(self, timerType=Qt.PreciseTimer, interval=4, timeout=self._step)
        self.hide_timer = QTimer(self, singleShot=True, interval=HIDE_DELAY_MS, timeout=lambda: self.slide(False))
        self.dwell = QTimer(self, singleShot=True, interval=TAB_DWELL_MS, timeout=lambda: self.slide(True))
        self.animate = animations_enabled()
        self.press = None
        self.dragging = False
        self.setMouseTracking(True)
        self._place()

    # -- persistence --------------------------------------------------------------------
    def _load(self) -> dict:
        try:
            st = json.load(open(self.state_path))
            if st["screen"] < len(self.screens) and self.edges[st["screen"]].get(st["edge"]):
                return st
        except Exception:
            pass
        left = min(range(len(self.screens)), key=lambda i: self.screens[i].left())
        return {"screen": left, "edge": "left", "along": 0.5}

    def _save(self):
        json.dump({"screen": self.screen_i, "edge": self.edge, "along": round(self.pos_along, 4)},
                  open(self.state_path, "w"))

    # -- geometry -------------------------------------------------------------------------
    def _length(self) -> int:
        return PANEL_L if self.thick > TAB_W else TAB_L

    def _rect_for(self, thick: int) -> QRect:
        r = self.screens[self.screen_i]
        L = PANEL_L if thick > TAB_W else max(TAB_L, PANEL_L)  # keep the hover strip as long as the panel
        if self.edge in ("left", "right"):
            c = r.top() + self.pos_along * r.height()
            y = int(min(max(c - L / 2, r.top()), r.bottom() + 1 - L))
            x = r.left() if self.edge == "left" else r.right() + 1 - thick
            return QRect(x, y, thick, L)
        c = r.left() + self.pos_along * r.width()
        x = int(min(max(c - L / 2, r.left()), r.right() + 1 - L))
        y = r.top() if self.edge == "top" else r.bottom() + 1 - thick
        return QRect(x, y, L, thick)

    def _place(self):
        self.setGeometry(self._rect_for(self.thick))
        self._mask()
        self.update()

    def _tab_rect(self) -> QRect:
        w, h = self.width(), self.height()
        # The tab rides on the panel's free side, so it stays grabbable while the panel is open.
        if self.edge == "left":
            return QRect(w - TAB_W, h // 2 - TAB_L // 2, TAB_W, TAB_L)
        if self.edge == "right":
            return QRect(0, h // 2 - TAB_L // 2, TAB_W, TAB_L)
        if self.edge == "top":
            return QRect(w // 2 - TAB_L // 2, h - TAB_W, TAB_L, TAB_W)
        return QRect(w // 2 - TAB_L // 2, 0, TAB_L, TAB_W)

    def _body_rect(self) -> QRect:
        w, h = self.width(), self.height()
        if self.edge == "left":
            return QRect(0, 0, w - TAB_W, h)
        if self.edge == "right":
            return QRect(TAB_W, 0, w - TAB_W, h)
        if self.edge == "top":
            return QRect(0, 0, w, h - TAB_W)
        return QRect(0, TAB_W, w, h - TAB_W)

    def _strip_rect(self) -> QRect:
        w, h = self.width(), self.height()
        if self.edge == "left":
            return QRect(0, 0, STRIP, h)
        if self.edge == "right":
            return QRect(w - STRIP, 0, STRIP, h)
        if self.edge == "top":
            return QRect(0, 0, w, STRIP)
        return QRect(0, h - STRIP, w, STRIP)

    def _mask(self):
        if self.thick <= TAB_W and not self.dragging:
            self.setMask(QRegion(self._strip_rect()) + QRegion(self._tab_rect()))
        elif self.dragging:
            self.setMask(QRegion(self._tab_rect()))
        else:
            self.clearMask()

    # -- animation ------------------------------------------------------------------------
    def slide(self, open_: bool):
        to = PANEL_W if open_ else TAB_W
        if to == self.anim_to and (self.tick.isActive() or self.thick == to):
            return
        self.log.append(["slide", to, time.monotonic()])
        self.anim_from, self.anim_to = self.thick, to
        if not self.animate:
            self.thick = to
            self._place()
            return
        if open_:
            self.clearMask()
        self.clock.start()
        self.tick.start()

    def _step(self):
        t = min(1.0, self.clock.elapsed() / DURATION_MS)
        new = round(self.anim_from + (self.anim_to - self.anim_from) * ease_out_cubic(t))
        if new != self.thick:
            self.thick = new
            self.setGeometry(self._rect_for(self.thick))
            self.repaint()
        if t >= 1.0:
            self.tick.stop()
            self._mask()

    # -- input ----------------------------------------------------------------------------
    def enterEvent(self, e):
        self.log.append(["enter", 0, time.monotonic()])
        self.hide_timer.stop()
        if self.dragging or self.thick > TAB_W:
            return
        p = e.position().toPoint()
        if self._tab_rect().contains(p):
            self.dwell.start()
        else:
            self.slide(True)

    def leaveEvent(self, e):
        self.log.append(["leave", 0, time.monotonic()])
        self.dwell.stop()
        if not self.dragging:
            self.hide_timer.start()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._tab_rect().contains(e.position().toPoint()):
            self.press = e.globalPosition().toPoint()
            self.dwell.stop()

    def mouseMoveEvent(self, e):
        g = e.globalPosition().toPoint()
        if self.press is not None and not self.dragging and (g - self.press).manhattanLength() > DRAG_SLOP:
            self.dragging = True
            self.tick.stop()
            self.thick = TAB_W
            self.log.append(["drag-start", 0, time.monotonic()])
        if self.dragging:
            # Follow the pointer as a free-floating tab.
            self.setGeometry(g.x() - TAB_W // 2, g.y() - TAB_L // 2, TAB_W, TAB_L)
            self.setMask(QRegion(0, 0, TAB_W, TAB_L))
            self.update()

    def mouseReleaseEvent(self, e):
        g = e.globalPosition().toPoint()
        if self.dragging:
            self.dragging = False
            self.press = None
            self._snap(g)
            self.log.append(["snapped", [self.screen_i, self.edge, self.pos_along], time.monotonic()])
            return
        if self.press is not None:          # a click on the tab toggles the panel
            self.press = None
            self.slide(self.thick <= TAB_W)

    def _snap(self, g: QPoint):
        idx = next((i for i, r in enumerate(self.screens) if r.contains(g)),
                   min(range(len(self.screens)), key=lambda i: (self.screens[i].center() - g).manhattanLength()))
        r = self.screens[idx]
        dist = {"left": g.x() - r.left(), "right": r.right() - g.x(), "bottom": r.bottom() - g.y(),
                "top": g.y() - r.top()}
        allowed = {k: v for k, v in dist.items() if self.edges[idx][k]}
        edge = min(allowed, key=allowed.get) if allowed else "left"
        along = (g.y() - r.top()) / r.height() if edge in ("left", "right") else (g.x() - r.left()) / r.width()
        self.screen_i, self.edge, self.pos_along = idx, edge, min(max(along, 0.0), 1.0)
        self.thick = TAB_W
        self._place()
        self._save()

    # -- paint ----------------------------------------------------------------------------
    def paintEvent(self, e):
        self.log.append(["paint", self.thick, time.monotonic()])
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        # On Windows a fully transparent layered pixel lets clicks through, so the strip uses alpha 1.
        clear = QColor(0, 0, 0, 1 if sys.platform == "win32" else 0)
        p.fillRect(self.rect(), clear)
        if self.thick > TAB_W and not self.dragging:
            p.fillRect(self._body_rect(), QColor("#FF00FF"))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if True:
            t = self._tab_rect() if not self.dragging else QRect(0, 0, TAB_W, TAB_L)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#00FFFF"))
            p.drawRect(t)
            p.setBrush(QColor("#1C2520"))
            c = t.center()
            inward = {"left": [(-3, -5), (3, 0), (-3, 5)], "right": [(3, -5), (-3, 0), (3, 5)],
                      "bottom": [(-5, 3), (0, -3), (5, 3)], "top": [(-5, -3), (0, 3), (5, -3)]}
            outward = {"left": "right", "right": "left", "bottom": "top", "top": "bottom"}
            key = "left" if self.dragging else self.edge
            pts = inward[key] if self.thick <= TAB_W or self.dragging else inward[outward[key]]
            p.drawPolygon(QPolygon([QPoint(c.x() + dx, c.y() + dy) for dx, dy in pts]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default=os.path.expanduser("~/.config/giskard/edge-panel.json"))
    ap.add_argument("--log", default="")
    ap.add_argument("--seconds", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.state)), exist_ok=True)
    app = QApplication(sys.argv)
    log: list = []
    w = EdgePanel(a.state, log)
    w.show()

    def done():
        if a.log:
            json.dump({"events": log, "animate": w.animate, "edges": w.edges,
                       "available": [[r.availableGeometry().x(), r.availableGeometry().y(), r.availableGeometry().width(), r.availableGeometry().height()] for r in QGuiApplication.screens()],
                       "screens": [[r.x(), r.y(), r.width(), r.height()] for r in w.screens],
                       "refresh": [s.refreshRate() for s in QGuiApplication.screens()]}, open(a.log, "w"))
        app.quit()
    if a.seconds:
        QTimer.singleShot(a.seconds * 1000, done)
    import signal
    signal.signal(signal.SIGTERM, lambda *_: done())
    QTimer(app, interval=200, timeout=lambda: None).start()  # let Python see the signal
    app.exec()
    return 0


if __name__ == "__main__":
    sys.exit(main())
