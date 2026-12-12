"""UI fidelity score: the built jander window against its approved boards (docs/SPEC.md "UI fidelity score").

For every window frame on a board (GNOME and Windows) and every theme, the app is built offscreen in the
same state and frame, at the board's size, and compared region by region (data-ui name = objectName):
  structure 40 %: board regions present in the app; app regions the board frame doesn't show count against
  layout    35 %: position and size of each matched region (full marks within 4 px, none at 24 px)
  style     25 %: the region's main colour in both pictures (full marks within dE 2, none at dE 12, OKLab)
A page's score is its lowest frame. Windows frames leave out the title bar (Windows draws it).
usage: .venv/bin/python tools/fidelity/score.py [--themes light,dark] [--out /tmp/fid]
"""
from __future__ import annotations

import argparse
import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
import quality
import base64
import json
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).parent), str(ROOT / "tests")]
WEIGHTS = (0.40, 0.35, 0.25)
QUALITY: list = [[]]          # design-quality issues of the last app frame (quality.py)
SKIP = {"jander-window", "titlebar"}
PICTURES = {"live-view", "seen"}            # a live picture inside: no style check (fixtures have none)


# -- app states, one per board frame ---------------------------------------------------------
def _svc():
    import test_script_pages_ui as T
    if len(T.DETAIL["steps"]) < 7:                 # the board shows seven steps
        T.DETAIL["steps"] += [{"verb": "Wait for", "what": "“Saved”", "sub": "", "when": "", "picture_png": ""},
                              {"verb": "Press", "what": "Ctrl+W", "sub": "", "when": "", "picture_png": ""}]
    return T.Svc()


def grid(w, s):
    from test_desktops_ui import desk
    s.st["desktops"] = [desk(1), desk(2, step=9, steps=12, doing="Type text"), desk(3, "error", error="“Rename” not found"),
                        desk(4, "paused", step=2, steps=5), desk(5, "done", step=8, steps=8, finished=time.time()),
                        desk(6, step=1, steps=4, doing="Open firefox")]
    s.st["memory_mb"] = 1620
    w.show_desktops()


def focus(w, s):
    grid(w, s); w.refresh(); w.open_desktop(1)


def takeover(w, s):
    focus(w, s); s.st["desktops"][0].update(taken=True, state="paused")


def scripts(w, s):
    w.show_scripts(); w.refresh()
    sp = w.scripts_page                                  # the board shows the second row selected
    sp.select(list(sp.rows.values())[1])


def one_script(w, s):
    w.show_scripts(); w.refresh(); w.open_script("/s/timesheet-sign-in.yaml")


def failure_here(w, s):
    w.show_scripts(); w.refresh(); w.open_failure("/s/timesheet-sign-in.yaml")


def failure_desktop(w, s):
    from test_desktops_ui import desk
    s.fail = {**s.fail, "where": "Desktop 2"}
    s.st["desktops"] = [desk(2, "error", error="“Connect” not found", name="timesheet-sign-in", script="/s/timesheet-sign-in.yaml")]
    w.show_scripts(); w.refresh(); w.open_failure("/s/timesheet-sign-in.yaml", here="Desktop 2")


def _sandbox(w, s, **kw):
    from test_desktops_ui import desk
    s.st.update(one_at_a_time=True, sizes=[], each_mb=2150, start_s=50, memory_mb=2150)
    s.st["desktops"] = [desk(1, name="timesheet-sign-in", memory_mb=2150, **kw)]
    w.show_desktops()


def win_starting(w, s):
    _sandbox(w, s, state="starting", step=0)


def win_running(w, s):
    _sandbox(w, s, state="running", step=3, doing="Click “Sign in”")


def win_closed(w, s):
    _sandbox(w, s, state="error", step=3, window_closed=True, error="Sandbox window closed")


PAGES = {  # board -> [(frame index, page name, setup)]
    "DesktopsWindows": [(0, "Windows: starting", win_starting), (1, "Windows: running", win_running),
                        (2, "Windows: window closed", win_closed)],
    "Desktops": [(0, "Desktops grid", grid), (1, "Desktops grid", grid)],
    "DesktopFocus": [(0, "Focus view", focus), (1, "Focus view (taking over)", takeover)],
    "ScriptsPage": [(0, "Scripts list", scripts), (1, "One script", one_script), (2, "Scripts list", scripts),
                    (3, "One script", one_script)],
    "FailurePage": [(0, "Failure page", failure_here), (1, "Failure page (on a desktop)", failure_desktop)],
}


# -- edge panel states (PanelModern board) ------------------------------------------------------
NOW = time.time()
P_SCRIPTS = [{"name": "export-weekly-report", "path": "/s/export-weekly-report.yaml"},
             {"name": "timesheet-sign-in", "path": "/s/timesheet-sign-in.yaml"},
             {"name": "rename-screenshots", "path": "/s/rename-screenshots.yaml"},
             {"name": "backup-notes", "path": "/s/backup-notes.yaml"}]
P_JOBS_DONE = [{"state": "done", "kind": "play", "params": {"path": "/s/rename-screenshots.yaml"}, "finished": NOW - 120,
                "log": []}]
P_RUN = {"state": "running", "kind": "play", "params": {"path": "/s/export-weekly-report.yaml"}, "finished": None,
         "log": ["4/12 type: the file name"]}
P_REC = {"name": "new script", "since": NOW - 42, "count": 4,
         "steps": [{"verb": "Click", "text": "“Timesheets” in the dock", "crop": ""},
                   {"verb": "Click", "text": "the Password field", "crop": ""},
                   {"verb": "Type", "text": "•••••••• (hidden)", "crop": ""}, {"verb": "Click", "text": "“Connect”", "crop": ""}]}
PANEL = {   # frame index on the board -> (state, status, jobs, scripts)
    0: ("First run", {}, [], []),
    1: ("Ready", {}, P_JOBS_DONE, P_SCRIPTS),
    2: ("Running", {}, [P_RUN, *P_JOBS_DONE], P_SCRIPTS),
    3: ("Recording", {"recording": P_REC}, [], P_SCRIPTS),
    4: ("Recording, paused", {"recording": {**P_REC, "paused": True}}, [], P_SCRIPTS),
}


def regions_of(top):
    from PySide6.QtWidgets import QWidget
    out = []
    for ch in [top, *top.findChildren(QWidget)]:
        n = ch.objectName()
        if not n or n.startswith(("_", "qt_")) or not ch.isVisibleTo(top) or ch.width() == 0:
            continue
        p = ch.mapTo(top, ch.rect().topLeft()) if ch is not top else ch.rect().topLeft()
        out.append({"name": n, "x": p.x(), "y": p.y(), "w": ch.width(), "h": ch.height()})
    return out


def pixels(widget):
    from PySide6.QtGui import QImage
    img = widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine() // 4, 4)
    return arr[:, :img.width(), :3].copy()


def panel_frame(qa, theme, idx, tmp: Path):
    from pathlib import Path as P
    from jander.ui import panel as PM
    from jander.ui.drawing import colours
    _, status, jobs, scripts = PANEL[idx]
    seen = tmp / "hint-seen"
    PM.hint_seen_path = lambda: seen                       # the tip shows on first run only
    p = PM.build_panel(colours(theme), "left", "Ctrl+Alt+End", lambda *a, **k: None, P("/nonexistent"), theme,
                       open_window=lambda: None)
    p.update_status(status, jobs, scripts)
    p.show(); qa.processEvents(); p.adjustSize(); qa.processEvents()
    img, regs = pixels(p), regions_of(p)
    QUALITY[-1:] = [quality.check(p)]
    p.hide(); p.deleteLater(); qa.processEvents()
    return img, regs


# -- app side -----------------------------------------------------------------------------
def app():
    # one 1920 x 1080 screen, as the boards draw (edge strips are as tall as the screen)
    import tempfile
    cfg = Path(tempfile.gettempdir()) / "jander-fidelity-screen.json"
    cfg.write_text(json.dumps({"screens": [{"name": "fidelity", "x": 0, "y": 0, "width": 1920, "height": 1080,
                                            "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}))
    # Qt splits platform options at ":", so a Windows drive letter would break configfile=; use its default screen there
    os.environ["QT_QPA_PLATFORM"] = "offscreen" if os.name == "nt" else f"offscreen:configfile={cfg}"
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    a = QApplication.instance() or QApplication([])
    for f in sorted((ROOT / "src/jander/ui/fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    font = QFont("Inter Variable"); font.setPixelSize(14); font.setLetterSpacing(QFont.AbsoluteSpacing, 0.16); a.setFont(font)
    from jander.ui.weights import install
    install(a)
    return a


def app_window(qa, theme, os_, setup, size):
    """The main window offscreen in one board state (``os_`` picks the GNOME or Windows frame)."""
    from jander.ui.window import build_window
    s = _svc()
    real = sys.platform
    sys.platform = "win32" if os_ == "windows" else "linux"
    try:
        w = build_window(theme, "Ctrl+Alt+End", s, lambda: [{"name": "timesheet-sign-in", "path": "/s/timesheet-sign-in.yaml"}])
    finally:
        sys.platform = real
    w.resize(*size); w.show(); qa.processEvents()
    setup(w, s)
    for _ in range(3):
        w.refresh(); qa.processEvents()
    return w


def app_frame(qa, theme, os_, setup, size):
    from PySide6.QtWidgets import QWidget
    w = app_window(qa, theme, os_, setup, size)
    from PySide6.QtGui import QImage
    img = w.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    ptr = img.constBits()
    arr = np.frombuffer(ptr, np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), :3].copy()
    regions = []
    for ch in [w, *w.findChildren(QWidget)]:
        n = ch.objectName()
        if not n or n.startswith(("_", "qt_")) or not ch.isVisibleTo(w) or ch.width() == 0:
            continue
        p = ch.mapTo(w, ch.rect().topLeft()) if ch is not w else ch.rect().topLeft()
        regions.append({"name": n, "x": p.x(), "y": p.y(), "w": ch.width(), "h": ch.height()})
    QUALITY[-1:] = [quality.check(w)]
    w.close(); w.deleteLater(); qa.processEvents()
    return arr, regions


# -- comparing ----------------------------------------------------------------------------
def oklab(bgr):
    rgb = np.asarray(bgr[::-1], float) / 255
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return m2 @ np.cbrt(m1 @ lin)


def main_colour(img, r):
    """The region's own background: the most common colour of a 3 px ring just inside its edge (so live
    pictures and text inside don't count)."""
    x0, y0 = max(0, int(round(r["x"]))) + 1, max(0, int(round(r["y"]))) + 1
    x1, y1 = int(round(r["x"] + r["w"])) - 1, int(round(r["y"] + r["h"])) - 1
    crop = img[y0:y1, x0:x1]
    if crop.size == 0:
        return None
    t = 3
    ring = np.concatenate([crop[:t].reshape(-1, 3), crop[-t:].reshape(-1, 3), crop[:, :t].reshape(-1, 3), crop[:, -t:].reshape(-1, 3)])
    vals, counts = np.unique(ring // 4, axis=0, return_counts=True)
    return vals[counts.argmax()] * 4 + 2


def lin(v, full, none):
    return float(np.clip(1 - (v - full) / (none - full), 0, 1))


BOTTOM = {"window-stop-key"}                  # sits at the window's foot: compare from the bottom edge


def with_quality(res):
    """A page scores no more than its quality cap (quality.py): defects the board shares still count."""
    issues = QUALITY[-1]
    q = quality.cap(issues)
    return {**res, "match": res["score"], "quality": q, "issues": issues, "score": min(res["score"], q)}


def compare(board_img, board_regs, app_img, app_regs):
    b = [r for r in board_regs if r["name"] not in SKIP]
    a = [r for r in app_regs[1:] if r["name"] not in SKIP]        # [0] is the frame itself
    dh = board_img.shape[0] - app_img.shape[0]          # the app can't shrink below its minimum height
    if dh:
        a = [{**r, "y": r["y"] + dh, "_y": r["y"]} if r["name"] in BOTTOM else r for r in a]
    names_b = {r["name"] for r in b}
    used, pairs, missing = set(), [], []
    for r in b:
        cands = [(abs(x["x"] - r["x"]) + abs(x["y"] - r["y"]), i) for i, x in enumerate(a)
                 if x["name"] == r["name"] and i not in used]
        if not cands:
            missing.append(r["name"]); continue
        _, i = min(cands); used.add(i); pairs.append((r, a[i]))
    extras = sorted({x["name"] for x in a if x["name"] not in names_b})
    structure = len(pairs) / max(1, len(b) + len(extras))
    lay, sty, worst = [], [], []
    for r, x in pairs:
        d = max(abs(r["x"] - x["x"]), abs(r["y"] - x["y"]), abs(r["w"] - x["w"]), abs(r["h"] - x["h"]))
        ls = lin(d, 4, 24); lay.append(ls)
        cb, ca = main_colour(board_img, r), main_colour(app_img, {**x, "y": x.get("_y", x["y"])})
        de = 100 * float(np.linalg.norm(oklab(cb) - oklab(ca))) if cb is not None and ca is not None else 99
        if r["name"] in PICTURES:
            de = 0.0
        ss = lin(de, 2, 12); sty.append(ss)
        if ls < 1 or ss < 1:
            worst.append({"name": r["name"], "off_px": round(d), "dE": round(de, 1),
                          "board": [round(r[k]) for k in "xywh"], "app": [x[k] for k in "xywh"]})
    layout = sum(lay) / len(lay) if lay else 0
    style = sum(sty) / len(sty) if sty else 0
    total = WEIGHTS[0] * structure + WEIGHTS[1] * layout + WEIGHTS[2] * style
    worst.sort(key=lambda w: (-w["off_px"], -w["dE"]))
    return {"score": round(100 * total), "structure": round(100 * structure), "layout": round(100 * layout),
            "style": round(100 * style), "missing": missing, "extras": extras, "worst": worst}


def run(themes, out: Path, boards=None):
    from render import dump
    qa = app()
    rows = []
    for board, frames in PAGES.items():
        if boards and board not in boards:
            continue
        for theme in themes:
            bf = dump(ROOT / f"design/mockups/{board}.dc.html", theme, out / board / theme)
            for idx, page, setup in frames:
                f = bf[idx]
                bimg = cv2.imread(str(out / board / theme / f"frame-{idx}.png"))
                regs = [dict(r) for r in f["regions"]]
                top = next((r["h"] for r in regs if r["name"] == "titlebar"), 0)
                if top:                                    # Windows draws its own title bar
                    bimg = bimg[int(round(top)):]
                    for r in regs:
                        r["y"] -= top
                size = (int(f["w"]), int(f["h"] - top))
                aimg, aregs = app_frame(qa, theme, f["os"], setup, size)
                cv2.imwrite(str(out / board / theme / f"app-{idx}.png"), aimg)
                res = with_quality(compare(bimg, regs, aimg, aregs))
                rows.append({"board": board, "frame": idx, "page": page, "os": f["os"], "theme": theme, **res})
    if not boards or "PanelModern" in boards:
        for theme in themes:
            bf = dump(ROOT / "design/mockups/PanelModern.dc.html", theme, out / "PanelModern" / theme, "edge-panel")
            for idx, (state, *_r) in PANEL.items():
                f = bf[idx]
                bimg = cv2.imread(str(out / "PanelModern" / theme / f"frame-{idx}.png"))
                aimg, aregs = panel_frame(qa, theme, idx, out / "PanelModern" / theme)
                cv2.imwrite(str(out / "PanelModern" / theme / f"app-{idx}.png"), aimg)
                res = with_quality(compare(bimg, [dict(r) for r in f["regions"]], aimg, aregs))
                rows.append({"board": "PanelModern", "frame": idx, "page": f"Edge panel: {state}", "os": "both",
                             "theme": theme, **res})
    if not boards or "ProtectedApps" in boards:
        rows += protected_rows(qa, themes, out)
    (out / "scores.json").write_text(json.dumps(rows, indent=1))
    return rows


# -- protected apps window (ProtectedApps board, approved 2026-12-12) -------------------------------
PROTECTED_LIST = "wakfu\ndofus\nsteamapps/common\neasyanticheat\nbattleye\n"


def protected_frame(qa, theme, kind: str, tmp: Path):
    """kind: "on" (switch on, caution), "off" (switch off, warning) or "confirm" (the question)."""
    from jander.ui.protected_window import build_protected_window
    tmp.mkdir(parents=True, exist_ok=True)
    lst, sw = tmp / "protected.txt", tmp / "protection.txt"
    lst.write_text(PROTECTED_LIST)
    sw.write_text("off\n" if kind == "off" else "on\n")
    w = build_protected_window(theme, switch=sw, list_file=lst)
    top = _confirm_dialog(w) if kind == "confirm" else w
    top.show(); qa.processEvents(); top.adjustSize(); qa.processEvents()
    img, regs = pixels(top), regions_of(top)
    QUALITY[-1:] = [quality.check(top)]
    top.close(); w.close()
    return img, regs


def _confirm_dialog(w):
    """The window's confirm dialog, built the way ask() builds it but not run modally."""
    from PySide6.QtWidgets import QDialog
    held = {}
    orig = QDialog.exec
    QDialog.exec = lambda self: held.setdefault("d", self) and 0    # keep the dialog, answer "no"
    try:
        w.ask()
    finally:
        QDialog.exec = orig
    return held["d"]


def protected_rows(qa, themes, out: Path):
    from render import dump
    rows = []
    board = ROOT / "design/mockups/ProtectedApps.dc.html"
    for theme in themes:
        d = out / "ProtectedApps" / theme
        frames = [(f, k) for f, k in zip(dump(board, theme, d / "win", "protected-window"), ("on", "off"))]
        frames += [(f, "confirm") for f in dump(board, theme, d / "dlg", "protected-dialog")]
        for f, kind in frames:
            sub = d / ("dlg" if kind == "confirm" else "win")
            bimg = cv2.imread(str(sub / f"frame-{f['index']}.png"))
            regs = [dict(r) for r in f["regions"]]
            top = next((r["h"] for r in regs if r["name"] == "titlebar"), 0)
            if top:                                   # the desktop draws the title bar
                bimg = bimg[int(round(top)):]
                for r in regs:
                    r["y"] -= top
            aimg, aregs = protected_frame(qa, theme, kind, d / f"app-{kind}")
            cv2.imwrite(str(d / f"app-{kind}.png"), aimg)
            res = with_quality(compare(bimg, regs, aimg, aregs))
            rows.append({"board": "ProtectedApps", "frame": f["index"], "page": f"Protected apps: {kind}", "os": "both",
                         "theme": theme, **res})
    return rows


def table(rows) -> str:
    lines = ["| Page | Frame | Theme | Score | Structure | Layout | Style | Quality |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['page']} | {r['os']} | {r['theme']} | {r['score']} | {r['structure']} | {r['layout']} | {r['style']} | {r.get('quality', '')} |")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--themes", default="light,dark")
    ap.add_argument("--out", default="/tmp/fid")
    ap.add_argument("--boards", default="")
    a = ap.parse_args()
    rows = run(a.themes.split(","), Path(a.out), [b for b in a.boards.split(",") if b])
    print(table(rows))
    for r in rows:
        if r["missing"] or r["extras"] or r["worst"]:
            print(f"\n{r['page']} / {r['os']} / {r['theme']}: missing {r['missing']} extras {r['extras']}")
            for w in r["worst"][:6]:
                print("   ", w)
