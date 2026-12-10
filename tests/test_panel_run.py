"""A script starts: the panel gets off the screen the script reads, wherever the pointer is,
and hovering the tab doesn't bring it back until the script ends (a click on the tab still does)."""

import os

import pytest


def test_panel_closes_when_a_script_starts(monkeypatch, tmp_path):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from giskard.ui.app import build
    app, ui = build("dark", poll=False)
    status = {"running": 0, "queued": 0}
    monkeypatch.setattr(ui, "call", lambda m, **kw: dict(status) if m == "status" else [])
    ui.open_panel()
    ui.pointer(True)                         # the pointer rests on the panel (pressed Run)
    assert ui.panel.is_open
    status["running"] = 1
    ui.poll()
    assert not ui.panel.is_open              # closed although the pointer is still there
    ui.pointer(True)
    assert not ui.opener.isActive()          # hover doesn't reopen while it runs
    ui.toggle()
    assert ui.panel.is_open                  # a click on the tab does (to press Stop)
    status["running"] = 0
    ui.close_panel(); ui.poll()
    ui.pointer(True)
    assert ui.opener.isActive()              # back to normal when the script ends
