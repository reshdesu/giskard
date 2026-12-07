"""Spike: an auto-hiding edge panel on GNOME Wayland, through XWayland.

A thin always-on-top strip sits on the left edge of the first shared monitor. When the pointer
touches it, it slides out into a 320 px panel; when the pointer leaves, it slides back after a
short delay. The harness drives the real pointer through the portal and times, from the screen
capture, how long the panel takes to appear and to hide. The panel process logs its own frame
times during the slide so we can see whether the animation drops frames.

Run:  .venv/bin/python spikes/edge_panel.py      (reuses the saved screen-sharing grant)
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time

PANEL = r"""
import json, sys, time
from PySide6.QtCore import Qt, QTimer, QVariantAnimation, QEasingCurve, QRect
from PySide6.QtGui import QCursor, QPainter, QColor, QRegion, QPolygon
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication(sys.argv)
x, y, h, strip, wide, log = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
events = []

class Panel(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.tab = 14
        self.setGeometry(x, y, self.tab, h)
        self.collapsed_mask()
        self.anim = QVariantAnimation(self, duration=140, easingCurve=QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(lambda w: self.setGeometry(x, y, int(w), h))
        self.hide_timer = QTimer(self, singleShot=True, interval=350, timeout=lambda: self.slide(self.tab))
        self.paints = []
    def collapsed_mask(self):
        # 3 px hover strip along the whole edge, plus a 14x44 tab with an arrow in the middle.
        r = QRegion(0, 0, strip, h) + QRegion(0, h // 2 - 22, self.tab, 44)
        self.setMask(r)
    def slide(self, to):
        events.append(("slide", to, time.monotonic()))
        if to > self.tab: self.clearMask()
        else: self.anim.finished.connect(self.after_close)
        self.anim.stop(); self.anim.setStartValue(self.width()); self.anim.setEndValue(to); self.anim.start()
    def enterEvent(self, e):
        events.append(("enter", 0, time.monotonic()))
        self.hide_timer.stop()
        if self.width() < wide: self.slide(wide)
    def after_close(self):
        self.anim.finished.disconnect(self.after_close)
        if self.width() <= self.tab: self.collapsed_mask()
    def mousePressEvent(self, e):
        events.append(("click", 0, time.monotonic()))
        if self.width() < wide: self.slide(wide)
    def leaveEvent(self, e):
        events.append(("leave", 0, time.monotonic()))
        self.hide_timer.start()
    def paintEvent(self, e):
        events.append(("paint", self.width(), time.monotonic()))
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#FF00FF"))
        if self.width() <= self.tab:
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor("#2A3630")); p.setPen(Qt.NoPen)
            p.drawRoundedRect(-6, h // 2 - 22, self.tab + 6, 44, 6, 6)
            p.setBrush(QColor("#7FC98A"))
            c = h // 2
            p.drawPolygon(QPolygon([QPoint(4, c - 5), QPoint(10, c), QPoint(4, c + 5)]))

p = Panel(); p.show()
# Can an XWayland client see the pointer when it is NOT over one of its windows?
seen = []
def poll():
    seen.append(QCursor.pos().x())
QTimer(p, interval=50, timeout=poll).start()
def done():
    json.dump({"events": events, "cursor_x": seen, "geometry": [p.x(), p.y(), p.width(), p.height()]}, open(log, "w"))
    app.quit()
QTimer.singleShot(int(sys.argv[7]) * 1000, done)
app.exec()
"""

STRIP, WIDE = 3, 320


def panel_width(bot, mon) -> int:
    """Width of the magenta panel at the left edge, from a live capture (0 if not visible)."""
    import numpy as np
    f = bot.backend.grab()
    x0 = int((mon.x - f.rect.x) * f.scale)
    img = f.image[:, x0:]
    y = img.shape[0] // 2 - int(img.shape[0] * 0.18)
    row = img[y, : WIDE + 40].astype(int)
    mag = (abs(row[:, 2] - 255) < 20) & (row[:, 1] < 30) & (abs(row[:, 0] - 255) < 20)
    if not mag[0]:
        return 0
    return int(np.argmin(mag)) if not mag.all() else len(mag)


def wait_width(bot, mon, ok, timeout=2.0) -> float | None:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if ok(panel_width(bot, mon)):
            return 1000 * (time.monotonic() - t0)
        time.sleep(0.002)
    return None


def main() -> int:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
    from giskard import Bot
    from giskard.geometry import Point

    rounds = 8
    log = os.path.join(tempfile.mkdtemp(), "panel.json")
    with Bot.connect("portal", debug_dir="debug") as bot:
        mon = min(bot.backend.monitors(), key=lambda m: m.rect.x).rect  # outer left edge
        h = int(mon.h * 0.6)
        y0 = int(mon.y + (mon.h - h) / 2)
        cy = mon.y + mon.h / 2
        bot.backend.move(Point(mon.x + 700, cy))
        env = dict(os.environ, QT_QPA_PLATFORM="xcb")
        proc = subprocess.Popen([sys.executable, "-c", PANEL, str(int(mon.x)), str(y0), str(h), str(STRIP),
                                 str(WIDE), log, str(8 + rounds * 3)], env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2.5)
        w = panel_width(bot, mon)
        print(f"monitor {mon}; collapsed strip visible at the left edge: {w} px wide")
        bot.screenshot(path="debug/edge-collapsed.png")

        show_first, show_full, hide = [], [], []
        for i in range(rounds):
            # Approach the edge like a hand would: a quick glide over ~80 ms ending at x=0.
            for x in (240, 160, 90, 40, 12):
                bot.backend.move(Point(mon.x + x, cy)); time.sleep(0.016)
            t0 = time.monotonic()
            bot.backend.move(Point(mon.x, cy))
            a = wait_width(bot, mon, lambda w: w > STRIP + 4)
            b = wait_width(bot, mon, lambda w: w >= WIDE - 2)
            if a is not None and b is not None:
                show_first.append(1000 * (time.monotonic() - t0) - b + a if False else a)
                show_full.append(1000 * (time.monotonic() - t0))
            if i == 0:
                time.sleep(0.2); bot.screenshot(path="debug/edge-open.png")
            time.sleep(0.4)
            # Leave: move well away from the panel.
            bot.backend.move(Point(mon.x + 900, cy))
            t1 = time.monotonic()
            c = wait_width(bot, mon, lambda w: w <= STRIP + 1, timeout=3)
            if c is not None:
                hide.append(1000 * (time.monotonic() - t1))
            time.sleep(0.4)
        proc.wait(60)

    data = json.load(open(log))
    ev = data["events"]

    def med(xs):
        return f"{statistics.median(xs):6.1f} ms (min {min(xs):.0f}, max {max(xs):.0f})" if xs else "n/a"

    print(f"pointer hits edge -> panel starts showing on screen: {med(show_first)}")
    print(f"pointer hits edge -> panel fully open (140 ms slide):  {med(show_full)}")
    print(f"pointer leaves -> panel fully hidden (350 ms delay + slide): {med(hide)}")

    # Frame pacing during slides: gaps between paints while the width is changing.
    gaps, slides = [], 0
    for i, e in enumerate(ev):
        if e[0] == "slide":
            slides += 1
            ts = [p[2] for p in ev[i + 1:] if p[0] == "paint" and p[2] - e[2] < 0.2]
            ts = [e[2]] + ts
            gaps += [1000 * (b - a) for a, b in zip(ts, ts[1:])]
    if gaps:
        gaps.sort()
        print(f"slides: {slides}, paints during slides: {len(gaps)}, frame gap median {statistics.median(gaps):.1f} ms, "
              f"p90 {gaps[int(0.9 * (len(gaps) - 1))]:.1f} ms, max {gaps[-1]:.1f} ms")
    enters = sum(1 for e in ev if e[0] == "enter")
    print(f"enter events: {enters} of {rounds} touches")
    xs = data["cursor_x"]
    print(f"QCursor.pos() x values seen while the pointer was away: {sorted(set(xs))[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
