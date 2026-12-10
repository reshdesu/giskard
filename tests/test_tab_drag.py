"""Dragging the tab snaps the panel to the nearest real outer edge and remembers it."""

import pytest


def test_drag_snaps_to_nearest_edge_and_is_remembered(monkeypatch, tmp_path):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from PySide6.QtCore import QPoint
    from giskard.ui import app as appmod
    app, ui = appmod.build("dark", poll=False)
    geo = app.primaryScreen().geometry()
    assert ui.tab.x() == geo.left()                       # left by default
    ui.drag_start()
    assert [t.objectName() for t in ui.targets] == ["edge-drag-target"] * 2
    ui.drag_move(QPoint(geo.right() - 100, 400))
    assert [t.near for t in ui.targets] == [False, True]
    assert ui.hint.label.text() == "Release to snap to the right edge"
    ui.drop(QPoint(geo.right() - 100, 400))
    assert ui.tab.x() == geo.right() - ui.tab.width() + 1  # on the right edge now
    assert appmod.saved_edge() == "right"
    ui.open_panel()
    assert ui.panel.geometry_for(True, app.primaryScreen())[0] == geo.right() - 320 + 1
    _, ui2 = appmod.build("dark", poll=False)              # next start: still on the right
    assert ui2.tab.x() == geo.right() - ui2.tab.width() + 1
