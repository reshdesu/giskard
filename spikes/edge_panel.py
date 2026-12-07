"""Spike harness: drive the edge panel (edge_panel_window.py) with the real pointer and time it.

Uses giskard's own portal input, like a person would: hover the edge, drag the tab to other
edges and monitors, restart to check it remembers its spot. Times come from the live screen
capture; animation smoothness comes from the panel's own paint log.

Run:  .venv/bin/python spikes/edge_panel.py     (needs a saved grant with remote interaction on)
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from giskard import Bot  # noqa: E402
from giskard.geometry import Point, Rect  # noqa: E402
from giskard.vision import find_color  # noqa: E402


def boxes(bot, color: str, min_area: int) -> list[Rect]:
    return find_color(bot.backend.grab(), color, tolerance=10, min_area=min_area)


def tab(bot) -> Rect | None:
    b = boxes(bot, "#00FFFF", 150)
    return max(b, key=lambda r: r.w * r.h) if b else None


def panel(bot) -> Rect | None:
    b = boxes(bot, "#FF00FF", 2000)
    return max(b, key=lambda r: r.w * r.h) if b else None


def thickness(r: Rect | None) -> float:
    return 0 if r is None else min(r.w, r.h)


def wait(cond, timeout=2.0, step=0.002) -> float | None:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if cond():
            return 1000 * (time.monotonic() - t0)
        time.sleep(step)
    return None


def glide(bot, a: Point, b: Point, ms: float = 120, steps: int = 12):
    for i in range(1, steps + 1):
        t = i / steps
        bot.backend.move(Point(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t))
        time.sleep(ms / 1000 / steps)


def med(xs):
    return f"{statistics.median(xs):.0f} ms" if xs else "n/a"


def hover_test(bot, edge_point: Point, away: Point, inward: Point, rounds: int, label: str, shot: str):
    opened, full, hidden = [], [], []
    for i in range(rounds):
        bot.backend.move(away)
        time.sleep(0.25)
        glide(bot, Point(edge_point.x + inward.x * 250, edge_point.y + inward.y * 250),
              Point(edge_point.x + inward.x * 10, edge_point.y + inward.y * 10), ms=80, steps=6)
        t0 = time.monotonic()
        bot.backend.move(edge_point)
        a = wait(lambda: thickness(panel(bot)) > 30)
        b = wait(lambda: thickness(panel(bot)) >= 316)
        if a is not None:
            opened.append(a)
        if b is not None:
            full.append(1000 * (time.monotonic() - t0))
        if i == 0 and shot:
            bot.screenshot(path=shot)
        time.sleep(0.3)
        bot.backend.move(away)
        t1 = time.monotonic()
        if wait(lambda: panel(bot) is None, timeout=3):
            hidden.append(1000 * (time.monotonic() - t1))
    print(f"[{label}] touches that opened it: {len(full)}/{rounds}; starts showing {med(opened)}, "
          f"fully open {med(full)}, hidden after leaving {med(hidden)}")


def drag(bot, to: Point, label: str, state: str, shot: str):
    t = tab(bot)
    if t is None:
        print(f"[{label}] tab not found before drag")
        return None
    start = t.center
    bot.backend.move(start)
    time.sleep(0.03)
    bot.backend.button("left", True)
    time.sleep(0.05)
    glide(bot, start, to, ms=500, steps=30)
    time.sleep(0.05)
    bot.backend.button("left", False)
    time.sleep(0.4)
    t2 = tab(bot)
    st = json.load(open(state)) if os.path.exists(state) else None
    bot.screenshot(path=shot)
    print(f"[{label}] dragged tab from {start.rounded()} to {to.rounded()}: tab now at "
          f"{(t2.x, t2.y, t2.w, t2.h) if t2 else None}; saved {st}")
    return t2


def launch(state: str, log: str, seconds: int) -> subprocess.Popen:
    env = dict(os.environ, QT_QPA_PLATFORM="xcb")
    return subprocess.Popen([sys.executable, os.path.join(HERE, "edge_panel_window.py"), "--state", state,
                             "--log", log, "--seconds", str(seconds)], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> int:
    tmp = tempfile.mkdtemp()
    state, log = os.path.join(tmp, "state.json"), os.path.join(tmp, "log.json")
    os.makedirs("debug", exist_ok=True)
    with Bot.connect("portal", debug_dir="debug") as bot:
        mons = sorted((m.rect for m in bot.backend.monitors()), key=lambda r: r.x)
        L, R = mons[0], mons[-1]
        print("monitors:", ", ".join(f"{r.w:g}x{r.h:g} at {r.x:g},{r.y:g}" for r in mons))
        bot.backend.move(Point(L.x + 900, L.y + 500))
        proc = launch(state, log, 150)
        time.sleep(2.5)
        t, p = tab(bot), panel(bot)
        print(f"hidden: tab at {(t.x, t.y, t.w, t.h) if t else None}, panel visible: {p is not None}")
        bot.screenshot(path="debug/edge-hidden.png")

        cy = L.y + L.h / 2
        hover_test(bot, Point(L.x, cy + 150), Point(L.x + 900, cy), Point(1, 0), 6, "left edge, left screen",
                   "debug/edge-open-left.png")

        t = drag(bot, Point(R.x + R.w - 30, R.y + R.h * 0.35), "drag to right edge", state,
                 "debug/edge-dragged-right.png")
        if t:
            hover_test(bot, Point(R.x + R.w - 1, t.center.y + 150), Point(R.x + R.w - 900, t.center.y),
                       Point(-1, 0), 4, "right edge, right screen", "debug/edge-open-right.png")

        for label, scr, to, along_edge in [
            ("bottom, right screen", R, Point(R.x + R.w * 0.6, R.y + R.h - 30), "bottom"),
            ("bottom, left screen (dock side)", L, Point(L.x + L.w * 0.4, L.y + L.h - 30), "bottom"),
            ("top, left screen (top bar side)", L, Point(L.x + L.w * 0.4, L.y + 30), "top"),
        ]:
            t = drag(bot, to, "drag to " + label, state, f"debug/edge-dragged-{along_edge}-{int(scr.x)}.png")
            if t:
                y_edge = scr.y + scr.h - 1 if along_edge == "bottom" else scr.y
                inward = Point(0, -1) if along_edge == "bottom" else Point(0, 1)
                hover_test(bot, Point(t.center.x + 150, y_edge), Point(t.center.x, scr.y + scr.h / 2), inward, 4,
                           label, f"debug/edge-open-{along_edge}-{int(scr.x)}.png")
        drag(bot, Point(R.x + 25, R.y + R.h * 0.5), "drop at the seam between screens", state, "debug/edge-seam.png")

        proc.terminate()
        proc.wait(5)
        proc = launch(state, log + ".2", 6)
        time.sleep(2.5)
        t = tab(bot)
        print(f"after restart: tab at {(t.x, t.y, t.w, t.h) if t else None}; state {json.load(open(state))}")
        proc.wait(10)

    if os.path.exists(log):
        d = json.load(open(log))
        ev, gaps = d["events"], []
        for i, e in enumerate(ev):
            if e[0] == "slide":
                ps = [q for q in ev[i + 1:] if q[0] == "paint" and q[2] - e[2] < 0.22]
                ts, last = [e[2]], None
                for q in ps:          # one frame per new thickness
                    if q[1] != last:
                        ts.append(q[2]); last = q[1]
                gaps += [1000 * (b - a) for a, b in zip(ts, ts[1:])]
        gaps.sort()
        if gaps:
            print(f"animation: {len(gaps)} frames, gap median {statistics.median(gaps):.1f} ms, "
                  f"p90 {gaps[int(0.9 * (len(gaps) - 1))]:.1f} ms, max {gaps[-1]:.1f} ms; "
                  f"screens refresh {d['refresh']} Hz; animations on: {d['animate']}")
        print(f"usable edges per screen {d['edges']}; work areas {d['available']}")
    else:
        print("no paint log (panel process was terminated before it could write one)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
