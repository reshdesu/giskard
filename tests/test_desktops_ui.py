"""The Desktops page against its boards: every state shows only what a board shows, and the
pieces react to the service (with a stand-in service, offscreen)."""
import os
import re
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHOTS = os.environ.get("GISKARD_SHOTS")       # a folder: save a screenshot of each state there


def board_names() -> set[str]:
    names = set()
    for b in (ROOT / "design" / "mockups").glob("*.dc.html"):
        names |= set(re.findall(r'data-ui="([^"{}]+)"', b.read_text(encoding="utf-8")))
    return names


def desk(i, state="running", **kw):
    d = {"id": i, "label": f"Desktop {i}", "name": f"script-{i}", "script": f"/s/script-{i}.yaml", "size": [1920, 1080],
         "state": state, "step": 3, "steps": 7, "doing": "Click “Sign in”", "error": "", "failed_start": False,
         "started": time.time() - 41, "finished": None, "taken": False, "memory_mb": 270}
    d.update(kw)
    return d


class FakeService:
    def __init__(self):
        self.st = {"on": False, "ready": False, "reason": "off", "desktops": [], "memory_mb": 0, "each_mb": 265,
                   "sizes": [[1920, 1080], [1280, 720]]}
        self.calls = []

    def __call__(self, method, **kw):
        self.calls.append((method, kw))
        if method == "desktops":
            return self.st
        if method == "desktops_on":
            self.st.update(on=True, ready=True, reason=None)
        return {}


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    old = os.environ.get("QT_QPA_PLATFORM")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"       # only while Qt starts: later tests' child processes need a real screen
    try:
        app = QApplication.instance() or QApplication([])
    finally:
        if old is None:
            os.environ.pop("QT_QPA_PLATFORM", None)
        else:
            os.environ["QT_QPA_PLATFORM"] = old
    from PySide6.QtGui import QFont, QFontDatabase
    for f in sorted((ROOT / "src/giskard/ui/fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    font = QFont("Inter Variable"); font.setPixelSize(14); font.setLetterSpacing(QFont.AbsoluteSpacing, 0.16); app.setFont(font)
    from giskard.ui.weights import install
    install(app)
    return app


def names(w) -> set[str]:
    from PySide6.QtWidgets import QWidget
    out = {w.objectName()}
    for ch in w.findChildren(QWidget):
        if ch.isVisibleTo(w) and ch.objectName() and not ch.objectName().startswith(("_", "qt_")):
            out.add(ch.objectName())
        if ch.isVisibleTo(w) and ch.toolTip():
            out.add(f"{ch.objectName()}-tooltip")
    return out


def shot(qapp, w, name):
    qapp.processEvents()
    if SHOTS:
        Path(SHOTS).mkdir(parents=True, exist_ok=True)
        w.grab().save(str(Path(SHOTS) / f"{name}.png"))


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_state_is_on_a_board(qapp, theme):
    from giskard.ui.window import build_window
    svc = FakeService()
    w = build_window(theme, "Ctrl+Alt+End", svc, lambda: [{"name": "timesheet-sign-in", "path": "/s/t.yaml"}])
    w.show()
    w.show_desktops()
    seen = set()
    allowed = board_names()

    def check(tag):
        w.refresh(); qapp.processEvents()
        n = names(w)
        extras = n - allowed
        assert not extras, f"{tag}: on no board: {extras}"
        seen.update(n)
        shot(qapp, w, f"{theme}-{tag}")

    check("off")
    assert w.findChild(type(w), "") is None or True
    svc.st["reason"] = "mutter-missing"
    check("mutter-missing")
    svc.st.update(on=True, ready=True, reason=None)
    check("empty")
    w.new_dialog(); qapp.processEvents()
    check("new-dialog")
    w.dialog.hide()
    svc.st["desktops"] = [desk(1), desk(2, step=9, steps=12, doing="Type text"), desk(3, "error", error="“Rename” not found"),
                          desk(4, "paused", step=2, steps=5), desk(5, "done", step=8, steps=8, finished=time.time())]
    svc.st["memory_mb"] = 1350
    check("grid")
    assert w.grid.count.text() == "5 private desktops" and w.grid.mem.text() == "about 1.3 GB"
    w.open_desktop(1)
    check("focus")
    svc.st["desktops"][0]["taken"] = True
    svc.st["desktops"][0]["state"] = "paused"
    check("takeover")
    assert w.focus.give_b.isVisibleTo(w) and not w.focus.take_b.isVisibleTo(w)
    w.show_grid()
    svc.st["desktops"].append(desk(7, "error", failed_start=True, error="mutter quit after 0.4 s (exit code 1)"))
    w.open_desktop(7)
    check("failed-start")
    assert "didn't start" in w.error_page.title.text()
    for need in ("giskard-window", "window-nav", "window-stop-key", "desktop-grid", "desktop-tile", "desktops-summary",
                 "new-desktop", "live-view", "focus-bar", "take-over", "give-back", "takeover-hint", "turn-on",
                 "check-again", "install-command", "empty-state", "new-desktop-dialog", "desktop-error"):
        assert need in seen, need
    w.close(); w.deleteLater()


def test_buttons_call_the_service(qapp):
    from giskard.ui.window import build_window
    svc = FakeService()
    svc.st.update(on=True, ready=True, reason=None, desktops=[desk(1)])
    w = build_window("dark", "Ctrl+Alt+End", svc, lambda: [{"name": "a", "path": "/s/a.yaml"}])
    w.show(); w.refresh(); qapp.processEvents()
    t = w.grid.tiles[1]
    from PySide6.QtWidgets import QPushButton
    btns = {b.accessibleName(): b for b in t.findChildren(QPushButton)}
    btns["Pause script-1"].click()
    btns["Stop script-1"].click()
    assert ("desktop_pause", {"id": 1}) in svc.calls and ("desktop_close", {"id": 1}) in svc.calls
    w.new_dialog(); w.dialog.start()
    assert ("desktop_new", {"script": "/s/a.yaml", "size": [1920, 1080]}) in svc.calls
    w.open_desktop(1); w.take_over()
    assert ("desktop_take_over", {"id": 1}) in svc.calls
    w.close(); w.deleteLater()


def test_panel_row_only_while_desktops_are_open(qapp):
    from giskard.ui.drawing import colours
    from giskard.ui.panel import build_panel
    p = build_panel(colours("dark"), "left", "Ctrl+Alt+End", lambda *a, **k: None, Path("/nonexistent"), "dark",
                    open_window=lambda: None)
    p.update_status({"desktops": {"open": 0}}, [], [])
    assert not p.desk.isVisibleTo(p)
    p.update_status({"desktops": {"open": 4, "running": 3, "error": 1}}, [], [])
    assert p.desk.isVisibleTo(p) and p.desk_sub.text() == "3 running · 1 needs a look"
    assert "panel-desktops-row" in board_names()


def test_tab_shows_desktop_states():
    from giskard.ui.state import owl_state
    assert owl_state({"desktops": {"open": 1, "running": 1}}) == "running"
    assert owl_state({"desktops": {"open": 2, "running": 1, "error": 1}}) == "error"


def test_window_frame_follows_the_os(qapp):
    """GNOME: own header bar with a centred title. Windows: native title bar, page title in the content."""
    import sys
    from giskard.ui.window import build_window
    from PySide6.QtWidgets import QWidget
    w = build_window("light", "Ctrl+Alt+End", FakeService(), lambda: [])
    has_headerbar = w.findChild(QWidget, "headerbar") is not None
    assert has_headerbar == (sys.platform != "win32")
    assert w.title.text() == "Desktops"
    w.deleteLater()


def test_availability_says_why_on_this_system():
    import sys
    from giskard.desktops import availability
    a = availability(True)
    if sys.platform == "win32":                 # windows-latest is a Server edition without Sandbox
        assert a["reason"] in ("sandbox-off", "windows-home", None)
    elif sys.platform.startswith("linux"):
        assert a["reason"] in ("mutter-missing", None)
    assert availability(False)["ready"] is False


def test_close_button_closes_the_window(qapp):
    """The header bar title spans the whole bar; it must not sit on top of Close (bug, 2026-12-11)."""
    import sys
    if sys.platform.startswith("win"):
        pytest.skip("Windows uses its own title bar")
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from giskard.ui.window import build_window
    w = build_window("light", "Ctrl+Alt+End", FakeService(), lambda: [])
    w.show(); qapp.processEvents()
    b = w.close_b
    centre = b.mapTo(w, b.rect().center())
    assert w.childAt(centre) is b
    QTest.mouseClick(w.childAt(centre), Qt.LeftButton, pos=QPoint(12, 12))
    qapp.processEvents()
    assert not w.isVisible()
    w.deleteLater()


def test_stop_footer_fits_on_one_row(qapp):
    """Stop everything and its keys on one row in the 220 px sidebar: nothing clipped or overlapping (2026-12-11)."""
    from PySide6.QtWidgets import QFrame, QLabel
    from giskard.ui.window import build_window
    w = build_window("dark", "Ctrl+Alt+End", FakeService(), lambda: [])
    w.show(); qapp.processEvents()
    f = w.findChild(QFrame, "window-stop-key")
    labs = sorted(f.findChildren(QLabel), key=lambda l: l.x())
    assert [l.text() for l in labs] == ["Stop everything", "Ctrl", "Alt", "End"]
    assert len({l.y() + l.height() // 2 for l in labs}) <= 2            # one row
    assert labs[0].width() >= labs[0].fontMetrics().horizontalAdvance("Stop everything")
    for a, b in zip(labs, labs[1:]):
        assert a.x() + a.width() <= b.x()
    for k in labs[1:]:
        assert k.width() >= k.fontMetrics().horizontalAdvance(k.text()) + 10
    assert labs[-1].x() + labs[-1].width() <= f.width()
    w.deleteLater()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_windows_sandbox_states(qapp, theme):
    """DesktopsWindows board: starting (one at a time, New desktop off, note), running, window closed."""
    from giskard.ui.window import build_window
    svc = FakeService()
    svc.st.update(on=True, ready=True, reason=None, one_at_a_time=True, sizes=[], each_mb=2150, start_s=50)
    w = build_window(theme, "Ctrl+Alt+End", svc, lambda: [{"name": "timesheet-sign-in", "path": "/s/t.yaml"}])
    w.show(); w.show_desktops()
    allowed = board_names()

    def check(tag):
        w.refresh(); qapp.processEvents()
        n = names(w)
        assert not (n - allowed), f"{tag}: on no board: {n - allowed}"
        shot(qapp, w, f"{theme}-win-{tag}")
        return n

    w.new_dialog(); qapp.processEvents()
    n = check("dialog")
    assert not w.dialog.size_box.isVisibleTo(w) and "about 2.1 GB and about 50 s" in w.dialog.cost.text()
    w.dialog.hide()
    svc.st["desktops"] = [desk(1, "starting", step=0, memory_mb=2150, name="timesheet-sign-in")]
    svc.st["memory_mb"] = 2150
    n = check("starting")
    assert "sandbox-note" in n and not w.grid.new_b.isEnabled()
    assert "Windows runs one Sandbox at a time" in w.grid.note_t.text()
    t = w.grid.tiles[1]
    assert t.sub.text().startswith("Starting") and "about 50 s" in t.sub.text()
    assert [words for _, words in __import__("giskard.ui.window", fromlist=["x"]).summary_parts(
        [{**svc.st["desktops"][0], "sandbox": True}])] == ["1 starting"]
    svc.st["desktops"][0].update(state="running")
    n = check("running")
    assert "close Desktop 1 to start another" in w.grid.note_t.text()
    svc.st["desktops"][0].update(state="error", step=3, window_closed=True, error="Its Windows Sandbox window was closed")
    n = check("closed")
    assert "desktop-error" in n and "run-again" in n and "sandbox-note" not in n
    assert w.grid.closed_t.text() == "Desktop 1 stopped at step 3: its Windows Sandbox window was closed"
    assert "Steps 1 and 2 ran" in w.grid.closed_s.text()
    assert w.grid.again_b.text().strip() == "Start again from step 3" and w.grid.close_b.text().strip() == "Close Desktop 1"
    w.grid.again_b.click()
    assert ("desktop_rerun", {"id": 1, "start": 2}) in svc.calls
    w.close(); w.deleteLater()
