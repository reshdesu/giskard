"""Spike: can a giskard window stay above other windows on GNOME Wayland?

For each variant it opens a small magenta "recorder" window with Qt's WindowStaysOnTopHint,
then opens a big green window and clicks on it (through the portal, so it really has focus),
and checks with a capture whether any magenta is still visible.

Variants: Qt on native Wayland, and Qt on XWayland (QT_QPA_PLATFORM=xcb), where mutter may
still honour keep-above and window positions for X11 clients.

Run:  .venv/bin/python spikes/always_on_top.py      (GNOME asks to share once)
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

WINDOW = r"""
import sys
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication(sys.argv)
kind, x, y, w, h = sys.argv[1], *map(int, sys.argv[2:6])
w_ = QLabel("giskard on top?" if kind == "top" else "other app")
w_.setAlignment(Qt.AlignCenter)
w_.setStyleSheet("background:#FF00FF;color:black;font-size:20px" if kind == "top" else "background:#00C040;font-size:28px")
if kind == "top":
    w_.setWindowFlags(w_.windowFlags() | Qt.WindowStaysOnTopHint)
w_.setWindowTitle("giskard-spike-" + kind)
w_.resize(w, h)
w_.move(x, y)
w_.show()
QTimer.singleShot(30000, app.quit)
app.exec()
"""


def launch(kind: str, platform: str, geom: tuple[int, int, int, int]) -> subprocess.Popen:
    env = dict(os.environ, QT_QPA_PLATFORM=platform)
    return subprocess.Popen([sys.executable, "-c", WINDOW, kind, *map(str, geom)], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def magenta(bot) -> int:
    from giskard.vision import find_color
    boxes = find_color(bot.backend.grab(), "#FF00FF", tolerance=12, min_area=200)
    return int(sum(b.w * b.h for b in boxes))


def main() -> int:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
    from giskard import Bot

    with Bot.connect("portal", debug_dir="debug") as bot:
        mon = bot.backend.monitors()[0].rect
        print(f"testing on {mon}")
        results = []
        for platform in ("wayland", "xcb"):
            top = launch("top", platform, (int(mon.x) + 80, int(mon.y) + 80, 320, 160))
            time.sleep(2.0)
            before = magenta(bot)
            other = launch("other", platform if platform == "xcb" else "wayland",
                           (int(mon.x), int(mon.y), int(mon.w), int(mon.h)))
            time.sleep(2.0)
            # Click the green window away from where the magenta one would be, to focus it.
            bot.backend.move(mon.center + (mon.w * 0.3, mon.h * 0.3))
            bot.backend.button("left", True); bot.backend.button("left", False)
            time.sleep(1.0)
            after = magenta(bot)
            bot.screenshot(path=f"debug/aot-{platform}.png")
            for p in (other, top):
                p.terminate()
            for p in (other, top):
                p.wait(5)
            verdict = "STAYS ON TOP" if before and after >= 0.8 * before else (
                "window never showed" if not before else "covered")
            results.append((platform, before, after, verdict))
            print(f"{platform:8s} visible before {before:>7} px, after other window focused {after:>7} px: {verdict}")
            time.sleep(1.0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
