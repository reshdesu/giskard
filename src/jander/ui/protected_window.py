"""Protected apps window (board "Protected apps switch", approved 2026-12-12).

One switch, "Pause jander while a protected app runs", on by default. Under it the protected list
and a caution about game bans. Turning it off asks first ("Turn off the protected-apps check?",
Keep it on / Turn off); while it is off a warning banner stays visible. The choice is saved in
``protection.txt`` (``jander protected on|off`` writes the same file), so it is remembered after
restarts. Widget names are the board's data-ui names (tests/test_protected_window.py)."""

from __future__ import annotations

from ..protected import list_path, names, set_user_switch, user_switched_off
from .drawing import colours

CAUTION = ("<b>Caution:</b> games forbid automation, and their anti-cheat or rules can ban your account. "
           "Only turn this off if you are sure no script, hotkey, schedule or agent will touch a game.")
OFF_NOTE = ("<b>Off.</b> jander will act even while Wakfu or another protected app is running. Turn it back "
            "on when you play. jander remembers this choice after restarts and logins.")
CONFIRM_TITLE = "Turn off the protected-apps check?"
CONFIRM_TEXT = ("Games forbid automation, and their anti-cheat or rules can ban your account. With the check "
                "off, jander can click, type and take screenshots while a game runs.")

# How the list reads on the board: friendly names for the defaults, the rest as typed.
FRIENDLY = {"wakfu": "Wakfu", "dofus": "Dofus", "steamapps/common": "Any Steam game"}
ANTI_CHEAT = {"easyanticheat", "beservice", "battleye", "vgc.exe", "vgtray", "faceit", "ace-base", "nprotect", "xigncode"}


def chips(entries: list[str]) -> list[str]:
    out: list[str] = []
    for e in entries:
        if e in ANTI_CHEAT:
            label = "Anti-cheat services"
        elif e in ("steamapps\\common",):
            label = "Any Steam game"
        else:
            label = FRIENDLY.get(e, e)
        if label not in out:
            out.append(label)
    return out


def build_protected_window(theme: str = "light", switch=None, list_file=None, open_list=None):
    """``switch``/``list_file``: paths for tests; ``open_list()`` opens protected.txt (Edit list…)."""
    from PySide6.QtCore import Qt, Signal
    from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

    c = colours(theme)
    lst = list_file or list_path()

    class Switch(QPushButton):
        """The board's switch: 46 x 26 track, 20 px knob, accent when on."""
        def __init__(self):
            super().__init__()
            self.setObjectName("protected-switch")
            self.setCheckable(True)
            self.setFixedSize(46, 26)
            self.setCursor(Qt.PointingHandCursor)
            self.setAccessibleName("Pause jander while a protected app runs")
            self.toggled.connect(lambda _on: self.update())

        def paintEvent(self, _e):
            from PySide6.QtGui import QColor, QPainter
            p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
            on = self.isChecked()
            p.setPen(QColor(c["border"])); p.setBrush(QColor(c["accent"] if on else c["surface_2"]))
            p.drawRoundedRect(0.5, 0.5, 45, 25, 12.5, 12.5)
            p.setPen(Qt.NoPen); p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(24 if on else 3, 3, 20, 20)
            p.end()

    def note(name: str, html: str) -> QFrame:
        f = QFrame(); f.setObjectName(name)
        f.setStyleSheet(f"#{name}{{background:{c['error_soft']};border:1px solid {c['error']};border-radius:10px}}")
        h = QHBoxLayout(f); h.setContentsMargins(14, 12, 14, 12); h.setSpacing(10)
        mark = QLabel("!"); mark.setObjectName("_mark"); mark.setFixedSize(22, 22); mark.setAlignment(Qt.AlignCenter)
        mark.setStyleSheet(f"background:{c['error_text']};color:{c['bg']};border-radius:11px;font-weight:700;font-size:13px;border:none")
        text = QLabel(f'<div style="line-height:19.5px">{html}</div>'); text.setObjectName("_text"); text.setWordWrap(True); text.setTextFormat(Qt.RichText)
        text.setStyleSheet(f"font-size:13px;color:{c['text']};background:transparent;border:none")
        h.addWidget(mark, 0, Qt.AlignTop); h.addWidget(text, 1)
        return f

    class Confirm(QDialog):
        def __init__(self, parent):
            super().__init__(parent)
            self.setObjectName("protected-confirm")
            self.setWindowTitle(CONFIRM_TITLE)
            self.setModal(True)
            self.setFixedWidth(460)                 # the board: 420 + 20 px padding each side
            self.setStyleSheet(f"#protected-confirm{{background:{c['surface']}}}")
            v = QVBoxLayout(self); v.setContentsMargins(20, 20, 20, 20); v.setSpacing(12)
            t = QLabel(CONFIRM_TITLE); t.setObjectName("_title"); t.setStyleSheet(f"font-size:16px;font-weight:700;color:{c['text']}")
            body = QLabel(CONFIRM_TEXT); body.setObjectName("_body"); body.setWordWrap(True)
            body.setStyleSheet(f"font-size:13px;color:{c['text']}")
            row = QHBoxLayout(); row.addStretch(1); row.setSpacing(8)
            keep = QPushButton("Keep it on"); keep.setObjectName("protected-confirm-cancel")
            keep.setStyleSheet(f"height:36px;padding:0 14px;border-radius:6px;border:1px solid {c['border']};"
                               f"background:{c['surface']};color:{c['text']};font-weight:600")
            off = QPushButton("Turn off"); off.setObjectName("protected-confirm-off")
            off.setStyleSheet(f"height:36px;padding:0 14px;border-radius:6px;border:none;"
                              f"background:{c['error_text']};color:{c['bg']};font-weight:700")
            keep.setDefault(True)              # Enter keeps it on: the safe choice
            keep.clicked.connect(self.reject); off.clicked.connect(self.accept)
            row.addWidget(keep); row.addWidget(off)
            v.addWidget(t); v.addWidget(body); v.addLayout(row)

    class ProtectedWindow(QWidget):
        changed = Signal(bool)                 # True: the check is on

        def __init__(self):
            super().__init__()
            self.setWindowTitle("Protected apps")
            self.setFixedWidth(640)
            self.setAutoFillBackground(True)                          # Qt ignores a class selector on a Python subclass
            from PySide6.QtGui import QColor
            pal = self.palette(); pal.setColor(self.backgroundRole(), QColor(c['surface'])); self.setPalette(pal)
            self.setStyleSheet(f"ProtectedWindow{{background:{c['surface']}}} QLabel{{color:{c['text']}}}")
            v = QVBoxLayout(self); v.setContentsMargins(20, 18, 20, 18); v.setSpacing(16)

            row = QHBoxLayout(); row.setSpacing(14)
            words = QVBoxLayout(); words.setSpacing(2)
            head = QLabel("Pause jander while a protected app runs"); head.setObjectName("_head")
            head.setStyleSheet("font-weight:700;font-size:14px")
            sub = QLabel("No screenshots, clicks or keys while one of these is running."); sub.setObjectName("_sub")
            sub.setStyleSheet(f"font-size:13px;color:{c['text_2']}")
            words.addWidget(head); words.addWidget(sub)
            self.switch = Switch()
            row.addLayout(words, 1); row.addWidget(self.switch, 0, Qt.AlignVCenter)
            v.addLayout(row)

            listbox = QWidget(); listbox.setObjectName("protected-list"); listbox.setFixedHeight(26)
            lh = QHBoxLayout(listbox); lh.setContentsMargins(0, 0, 0, 0); lh.setSpacing(6)
            for label in chips(names(lst)):
                chip = QLabel(label); chip.setObjectName("_chip")
                chip.setStyleSheet(f"padding:0 10px;border-radius:6px;background:{c['surface_2']};font-size:13px")
                chip.setFixedHeight(26)
                lh.addWidget(chip)
            edit = QPushButton("Edit list…"); edit.setObjectName("_edit"); edit.setCursor(Qt.PointingHandCursor)
            edit.setFixedHeight(26)
            edit.setStyleSheet(f"padding:0 10px;border-radius:6px;border:1px dashed {c['border']};"
                               f"background:transparent;color:{c['text_2']};font-size:13px")
            if open_list:
                edit.clicked.connect(open_list)
            lh.addWidget(edit); lh.addStretch(1)
            v.addWidget(listbox)

            self.caution = note("protected-caution", CAUTION)
            self.off_banner = note("protected-off-banner", OFF_NOTE)
            v.addWidget(self.caution); v.addWidget(self.off_banner)
            v.addStretch(1)                        # content stays at the top, as on the board

            self.switch.setChecked(not user_switched_off(switch))
            self._show(self.switch.isChecked())
            self.switch.clicked.connect(self._clicked)

        def _show(self, on: bool):
            self.setObjectName("protected-on" if on else "protected-off")
            self.caution.setVisible(on)
            self.off_banner.setVisible(not on)

        def ask(self) -> bool:
            """Turning it off asks first (board state 2). Tests replace this."""
            return Confirm(self).exec() == QDialog.Accepted

        def _clicked(self, checked: bool):
            if not checked and not self.ask():
                self.switch.setChecked(True)       # Keep it on
                return
            set_user_switch(checked, switch)       # saved: remembered after restarts
            self._show(checked)
            self.changed.emit(checked)

    return ProtectedWindow()


def run(theme: str = "system") -> int:
    import os
    import subprocess
    import sys
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("jander")
    app.setDesktopFileName("io.github.reshdesu.jander")

    def open_list():
        path = str(list_path())
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", path])

    from .app import system_theme, watch_system_theme
    follow = theme == "system"
    holder = {"w": build_protected_window(system_theme(app) if follow else theme, open_list=open_list)}
    holder["w"].show()

    def retheme(new: str):                       # same place and size, in the desktop's new theme
        old = holder["w"]
        holder["w"] = build_protected_window(new, open_list=open_list)
        holder["w"].setGeometry(old.geometry())
        holder["w"].show()
        old.hide(); old.deleteLater()
    if follow:
        watch_system_theme(app, retheme)
    return app.exec()
