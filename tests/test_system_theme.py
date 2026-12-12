"""Follow the system theme (SystemTheme board, approved 2026-12-12): the desktop's light/dark and
high-contrast choice, live, without a restart."""
import os

import pytest

pytest.importorskip("PySide6")


@pytest.fixture
def qapp_offscreen():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ui(qapp_offscreen):
    from jander.ui.app import build
    app, ui = build("dark", poll=False)
    yield app, ui
    ui.tray.hide()
    for w in app.topLevelWidgets():
        w.hide()


def test_system_theme_is_one_of_the_four(qapp_offscreen):
    from jander.ui.app import system_theme
    assert system_theme(qapp_offscreen) in ("dark", "light", "dark-hc", "light-hc")


def test_unknown_scheme_stays_dark(qapp_offscreen, monkeypatch):
    from PySide6.QtCore import Qt
    from jander.ui.app import system_theme
    hints = qapp_offscreen.styleHints()
    monkeypatch.setattr(type(hints), "colorScheme", lambda self: Qt.ColorScheme.Unknown)
    assert system_theme(qapp_offscreen).startswith("dark")


def _bg(widget):
    from PySide6.QtCore import QPoint
    img = widget.grab().toImage()
    return img.pixelColor(QPoint(img.width() // 2, img.height() - 4)).name()


def test_retheme_switches_panel_tab_and_window_in_place(ui):
    app, u = ui
    u.open_window()
    u.window.show_scripts()
    u.window.setGeometry(40, 30, u.window.width() + 37, u.window.height() + 21)
    geo = u.window.geometry()
    dark_bg = _bg(u.window)
    u.retheme("light")
    assert u.window is not None and u.window.isVisible()
    assert u.window.section == "scripts"
    assert u.window.geometry() == geo
    assert _bg(u.window) != dark_bg
    assert u.tab.parts                                   # tab redrawn
    u.retheme("dark-hc")
    u.retheme("dark-hc")                                 # no change: nothing rebuilt
