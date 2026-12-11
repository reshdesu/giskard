"""The Scripts page and the Failure page against their boards (ScriptsPage, FailurePage), offscreen
with a stand-in service: every state shows only what a board shows, and buttons call the service."""
import base64
import time

import cv2
import numpy as np

from test_desktops_ui import FakeService, board_names, desk, names, qapp, shot  # noqa: F401  (qapp: fixture)


def png(w, h, colour=(209, 108, 46)):
    img = np.full((h, w, 3), colour, np.uint8)
    return base64.b64encode(cv2.imencode(".png", img)[1].tobytes()).decode()


def jpg(w, h):
    img = np.full((h, w, 3), 240, np.uint8)
    return base64.b64encode(cv2.imencode(".jpg", img)[1].tobytes()).decode()


NOW = time.time()
SCRIPTS = [
    {"name": "export-weekly-report", "path": "/s/export-weekly-report.yaml", "modified": "x", "steps": 12,
     "last": {"state": "running", "step": 4, "steps": 12, "doing": "Type text", "started": NOW - 5, "finished": None,
              "where": "", "failure": None}},
    {"name": "timesheet-sign-in", "path": "/s/timesheet-sign-in.yaml", "modified": "x", "steps": 7,
     "last": {"state": "error", "step": 4, "steps": 7, "started": NOW - 60, "finished": NOW - 50, "where": "",
              "failure": {"step": 4, "verb": "Click", "what": "“Connect”"}}},
    {"name": "rename-screenshots", "path": "/s/rename-screenshots.yaml", "modified": "x", "steps": 8,
     "last": {"state": "done", "step": 8, "steps": 8, "started": NOW - 100, "finished": NOW - 59, "where": "", "failure": None}},
    {"name": "backup-notes", "path": "/s/backup-notes.yaml", "modified": "x", "steps": 6,
     "last": {"state": "idle", "step": 2, "steps": 6, "started": NOW - 90000, "finished": NOW - 89990, "where": "",
              "failure": None}},
    {"name": "invoice-upload", "path": "/s/invoice-upload.yaml", "modified": "x", "steps": 9, "last": None},
]
DETAIL = {"path": "/s/timesheet-sign-in.yaml", "name": "timesheet-sign-in", "screen": [1920, 1080], "steps": [
    {"verb": "Open", "what": "firefox timesheets.example.org", "sub": "", "when": "", "picture_png": ""},
    {"verb": "Click", "what": "“Email”", "sub": "", "when": "after 1.4 s", "picture_png": png(60, 20, (255, 255, 255))},
    {"verb": "Type", "what": "text", "sub": "••••••••••", "when": "", "picture_png": ""},
    {"verb": "Click", "what": "“Connect”", "sub": "", "when": "after 0.8 s", "picture_png": png(64, 24)},
    {"verb": "Press", "what": "Ctrl+S", "sub": "", "when": "", "picture_png": ""},
]}


def failure(where=""):
    return {"script": "/s/timesheet-sign-in.yaml", "name": "timesheet-sign-in", "steps": 7, "where": where,
            "started": NOW - 60, "step": 4, "verb": "Click", "what": "“Connect”", "target": "“Connect”",
            "best": 0.71, "threshold": 0.88, "waited": 10.0, "at": NOW - 50, "error": "not found",
            "picture_png": png(80, 26), "recorded": NOW - 86400, "screen": [1920, 1080],
            "seen_jpg": jpg(560, 315), "seen_size": [1920, 1080], "box_px": [200, 190, 150, 26],
            "now_says": "Sign in", "applied": None,
            "fixes": {"retake": True, "text": True, "loose": True, "optional": True}}


class Svc(FakeService):
    def __init__(self):
        super().__init__()
        self.st.update(on=True, ready=True, reason=None)
        self.fail = failure()

    def __call__(self, method, **kw):
        if method == "scripts_list":
            self.calls.append((method, kw))
            return {"folder": "/home/x/giskard/scripts", "scripts": SCRIPTS}
        if method == "script_detail":
            self.calls.append((method, kw))
            return {**DETAIL, "last": SCRIPTS[1]["last"]}
        if method == "script_failure":
            self.calls.append((method, kw))
            return self.fail
        if method == "script_fix":
            self.calls.append((method, kw))
            self.fail = {**self.fail, "applied": kw["kind"]}
            return self.fail
        if method == "script_undo":
            self.calls.append((method, kw))
            self.fail = {**self.fail, "applied": None}
            return True
        return super().__call__(method, **kw)


def test_every_scripts_state_is_on_a_board(qapp):
    from giskard.ui.window import build_window
    allowed, seen = board_names(), set()
    for theme in ("dark", "light"):
        svc = Svc()
        w = build_window(theme, "Ctrl+Alt+End", svc, lambda: [])
        w.show()                                 # no desktops open: lands on Scripts

        def check(tag):
            qapp.processEvents()
            extras = names(w) - allowed
            assert not extras, f"{tag}: on no board: {extras}"
            seen.update(names(w))
            shot(qapp, w, f"{theme}-{tag}")

        assert w.section == "scripts" and w.stack.currentWidget() is w.scripts_page
        check("scripts")
        assert w.scripts_page.count.text() == "5 scripts in /home/x/giskard/scripts"
        subs = [r.sub.text() for r in w.scripts_page.rows.values()]
        from giskard.ui.script_pages import when_words          # by the clock, so midnight can't flip it
        assert "Step 4 of 12 · Type text" in subs[0] and "See why" in subs[1]
        assert f"8 steps in 41 s · {when_words(NOW - 59)}" in subs[2]
        assert f"6 steps · ran {when_words(NOW - 89990)}" in subs[3] and subs[4] == "9 steps · never run"
        w.open_script("/s/timesheet-sign-in.yaml")
        check("script")
        assert w.title.text() == "timesheet-sign-in"
        assert "recorded at 1920 × 1080" in w.script_view.sub.text()
        w.open_failure("/s/timesheet-sign-in.yaml", "script")
        check("failure")
        assert w.failure.title.text() == "Step 4 of 7 didn’t find “Connect”"
        assert w.failure.again.text().strip() == "Run again from step 4"
        assert w.failure.fix_b["retake"].title.text() == "Use “Sign in” instead"
        assert "steps 1 to 3 worked, nothing after step 4 ran" in w.failure.sub.text()
        # a failure on a private desktop that is still open: run again there
        svc.st["desktops"] = [desk(4, "error", error="“Connect” not found")]
        svc.fail = failure("Desktop 4")
        w.refresh(); w.open_failure("/s/timesheet-sign-in.yaml", "grid")
        check("failure-desktop")
        assert w.failure.again.text().strip() == "Run again from step 4 here" and w.title.text() == "Desktop 4"
        assert w.nav_desktops.property("on") is True
        w.close(); w.deleteLater()
    for need in ("scripts-list", "script-row", "new-script", "record", "script-bar", "edit-as-text", "run-on-desktop",
                 "run", "script-steps", "step-row", "failure-banner", "run-again", "expected", "seen", "causes",
                 "fixes", "fix-primary"):
        assert need in seen, need


def test_scripts_buttons_call_the_service(qapp):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QPushButton
    from giskard.ui.window import build_window
    svc = Svc()
    w = build_window("dark", "Ctrl+Alt+End", svc, lambda: [])
    w.show(); qapp.processEvents()
    rows = list(w.scripts_page.rows.values())
    btns = {b.accessibleName(): b for r in rows for b in r.findChildren(QPushButton)}
    btns["Run invoice-upload"].click()
    assert ("submit", {"kind": "play", "params": {"path": "/s/invoice-upload.yaml"}}) in svc.calls
    btns["Run backup-notes on a new private desktop"].click()
    assert ("desktop_new", {"script": "/s/backup-notes.yaml", "size": [1920, 1080]}) in svc.calls
    rows[1].sub.see.click()                                 # See why ›
    assert w.stack.currentWidget() is w.failure
    w.failure.fix_b["optional"].click()
    assert ("script_fix", {"path": "/s/timesheet-sign-in.yaml", "kind": "optional"}) in svc.calls
    w.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Z, Qt.ControlModifier))
    assert ("script_undo", {"path": "/s/timesheet-sign-in.yaml"}) in svc.calls
    w.failure.again.click()
    assert ("submit", {"kind": "play", "params": {"path": "/s/timesheet-sign-in.yaml", "start": 3}}) in svc.calls
    assert w.stack.currentWidget() is w.scripts_page           # back where See why came from
    w.close(); w.deleteLater()


def test_desktop_tile_see_why_opens_the_failure_page(qapp):
    from giskard.ui.window import build_window
    svc = Svc()
    svc.st["desktops"] = [desk(4, "error", script="/s/timesheet-sign-in.yaml", error="“Connect” not found")]
    svc.fail = failure("Desktop 4")
    w = build_window("dark", "Ctrl+Alt+End", svc, lambda: [])
    w.show(); qapp.processEvents()
    assert w.section == "desktops"
    t = w.grid.tiles[4]
    assert "See why" in t.sub.text()
    t.sub.see.click()
    assert w.stack.currentWidget() is w.failure
    w.failure.again.click()
    assert ("desktop_rerun", {"id": 4, "start": 3}) in svc.calls
    assert w.stack.currentWidget() is w.grid
    w.close(); w.deleteLater()


def test_row_words():
    from giskard.ui.script_pages import causes, row_text, when_words
    assert when_words(time.time()).startswith("today ")
    assert row_text({"steps": 1, "last": None}) == ("idle", "", "1 step · never run", False)
    assert causes({"verb": "Click", "best": 0.3, "target": "“X”"})[0][0] == "It isn’t on the screen."
