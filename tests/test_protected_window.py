"""The Protected apps window matches its board (design/mockups/ProtectedApps.dc.html)."""
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "design" / "mockups" / "ProtectedApps.dc.html"


@pytest.fixture
def win(tmp_path):
    pytest.importorskip("PySide6")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from jander.ui.protected_window import build_protected_window
    lst = tmp_path / "protected.txt"
    lst.write_text("wakfu\ndofus\nsteamapps/common\neasyanticheat\nbattleye\n")
    sw = tmp_path / "protection.txt"
    w = build_protected_window("light", switch=sw, list_file=lst)
    w.show(); app.processEvents()
    yield w, sw, app
    w.close()


def names(w):
    out = {w.objectName()}
    out |= {c.objectName() for c in w.findChildren(object) if getattr(c, "objectName", None)
            and c.objectName() and not c.objectName().startswith(("_", "qt_"))}
    return out


def test_every_name_is_on_the_board(win):
    w, _sw, _app = win
    board = set(re.findall(r'data-ui="([^"{}]+)"', BOARD.read_text(encoding="utf-8")))
    shown = names(w) | {"protected-off", "protected-confirm", "protected-confirm-cancel", "protected-confirm-off"}
    assert shown <= board, shown - board


def test_on_by_default_with_the_caution(win):
    w, sw, _app = win
    assert w.switch.isChecked() and w.objectName() == "protected-on"
    assert w.caution.isVisibleTo(w) and not w.off_banner.isVisibleTo(w)
    assert not sw.exists()


def test_list_reads_like_the_board(win):
    from PySide6.QtWidgets import QLabel
    w, _sw, _app = win
    chips = [l.text() for l in w.findChildren(QLabel, "_chip")]
    assert chips == ["Wakfu", "Dofus", "Any Steam game", "Anti-cheat services"]


def test_keep_it_on_leaves_it_on(win):
    w, sw, _app = win
    w.ask = lambda: False
    w.switch.click()
    assert w.switch.isChecked() and not sw.exists()


def test_turn_off_is_saved_and_shows_the_warning(win):
    from jander.protected import user_switched_off
    w, sw, _app = win
    w.ask = lambda: True
    w.switch.click()
    assert not w.switch.isChecked() and w.objectName() == "protected-off"
    assert w.off_banner.isVisibleTo(w) and not w.caution.isVisibleTo(w)
    assert user_switched_off(sw)                      # remembered after a restart
    w.switch.click()                                  # back on: no question
    assert w.switch.isChecked() and not user_switched_off(sw)


def test_confirm_dialog_matches_the_board(win):
    from PySide6.QtWidgets import QPushButton
    w, _sw, _app = win
    from jander.ui import protected_window as pw
    from PySide6.QtCore import QTimer
    seen = {}
    def look():
        from PySide6.QtWidgets import QApplication
        d = QApplication.activeModalWidget()
        seen["name"] = d.objectName()
        seen["buttons"] = [b.text() for b in d.findChildren(QPushButton)]
        seen["default"] = [b.text() for b in d.findChildren(QPushButton) if b.isDefault()]
        d.reject()
    QTimer.singleShot(50, look)
    assert w.ask() is False
    assert seen == {"name": "protected-confirm", "buttons": ["Keep it on", "Turn off"], "default": ["Keep it on"]}
