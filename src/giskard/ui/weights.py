"""Make stylesheet font weights real with the bundled variable fonts.

Qt registers Inter Variable and JetBrains Mono as one Regular face, so ``font-weight:600`` in a
stylesheet drew regular text (and 700 a fake bold). This filter sets the font's ``wght`` axis
to the weight the stylesheet asked for whenever a widget is polished, so text matches the boards.
"""

from __future__ import annotations


def install(app) -> None:
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QWidget

    tag = QFont.Tag("wght")

    class Weights(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() in (QEvent.Polish, QEvent.FontChange) and isinstance(obj, QWidget):
                f = obj.font()
                w = float(f.weight())
                if f.variableAxisValue(tag) != w if f.isVariableAxisSet(tag) else w != 400.0:
                    f.setVariableAxis(tag, w)
                    obj.setFont(f)
            return False

    if getattr(app, "_giskard_weights", None) is None:
        app._giskard_weights = Weights(app)
        app.installEventFilter(app._giskard_weights)
