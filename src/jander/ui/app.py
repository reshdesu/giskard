"""`jander ui`: the tray owl and the edge tab, both following the service's state.

Linux runs under XWayland so the tab can sit on the screen edge above other windows
(override-redirect; docs/SPEC.md "Edge panel"). Windows uses a topmost tool window that
doesn't take focus. The tab is drawn from design/mockups/edgetab_spec.py (signed off 2026-12-07).
"""

from __future__ import annotations

import os
import sys
import time

POLL_MS = 250          # status poll; the local socket answers in well under a millisecond
FRAME_MS = 33          # sweep animation, 2 s per lap


def _reduced_motion() -> bool:
    if sys.platform.startswith("linux"):
        try:
            from gi.repository import Gio
            return not Gio.Settings.new("org.gnome.desktop.interface").get_boolean("enable-animations")
        except Exception:  # noqa: BLE001
            return False
    return False


# what each owl state looks like on the tab, by its name on the EdgeTab board
TAB_BOARD_STATE = {"idle": "hidden", "running": "running", "paused": "paused", "permission": "permission",
                   "recording": "recording", "done": "done", "error": "error", "offline": "offline"}


def edge_path():
    from ..mcp import config_dir
    return config_dir() / "edge"


def saved_edge() -> str:
    """The edge the tab was last dragged to (left by default)."""
    try:
        e = edge_path().read_text(encoding="utf-8").strip()
    except OSError:
        return "left"
    return e if e in ("left", "right") else "left"


def system_theme(app) -> str:
    """The desktop's own choice (GNOME Appearance / Windows Colors, plus their high-contrast
    switch). Dark when the desktop says nothing, as before."""
    from PySide6.QtCore import Qt
    hints = app.styleHints()
    base = "light" if hints.colorScheme() == Qt.ColorScheme.Light else "dark"
    try:
        hc = hints.accessibility().contrastPreference() == Qt.ContrastPreference.HighContrast
    except AttributeError:                                  # Qt before 6.10
        hc = False
    return base + ("-hc" if hc else "")


def watch_system_theme(app, changed) -> None:
    """Call ``changed(theme)`` when the desktop's light/dark or high-contrast setting changes.
    One call per change: a burst of signals (GNOME sends several) is merged within 300 ms."""
    from PySide6.QtCore import QTimer
    timer = QTimer(app, singleShot=True, interval=300)
    timer.timeout.connect(lambda: changed(system_theme(app)))
    hints = app.styleHints()
    hints.colorSchemeChanged.connect(lambda *_: timer.start())
    try:
        hints.accessibility().contrastPreferenceChanged.connect(lambda *_: timer.start())
    except AttributeError:
        pass


def run(theme: str = "system", edge: str | None = None) -> int:
    app, _ui = build(theme, edge)
    return app.exec()


def inventory(app, ui) -> list[str]:
    """Everything the UI can show, by the data-ui names of the mockups: widgets (objectName),
    tooltips, menu entries, and each state and interaction of the tab. tests/test_no_extras.py
    fails on any name no board shows (no tooltip, menu or state goes in without a mockup)."""
    names = set()
    for w in app.allWidgets():
        if w.isWindow() and not w.objectName():
            names.add(f"unnamed window {type(w).__name__}")
        if w.objectName() and not w.objectName().startswith(("_", "qt_")):   # "_x": styling inside a named region; qt_: Qt's own parts
            names.add(w.objectName())
        if w.toolTip():
            names.add(f"{w.objectName() or type(w).__name__}-tooltip")
    names.add(ui.tray.objectName() or "unnamed tray")
    if ui.tray.toolTip():
        names.add("tray-tooltip")
    menu = ui.tray.contextMenu()
    if menu is not None:
        names.add(menu.objectName() or "unnamed tray menu")
        for a in menu.actions():
            if a.isSeparator() or a.objectName().startswith("_"):
                continue
            names.add(a.objectName() or f"unnamed menu entry {a.text()!r}")
    names |= {f"edge-tab-state-{s}" for s in TAB_BOARD_STATE.values()}
    names |= {"edge-tab-state-hover", "edge-tab-state-open", "edge-tab-state-open-running"}
    return sorted(names)


def build(theme: str = "system", edge: str | None = None, poll: bool = True):
    edge = edge or saved_edge()
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtCore import QByteArray, QRectF, Qt, QTimer
    from PySide6.QtGui import (QColor, QConicalGradient, QGuiApplication, QIcon, QPainter,
                               QPainterPath, QPen)
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

    from ..service.client import Client, ServiceNotRunning
    from . import drawing
    from .state import WORDS, owl_state

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("jander")
    app.setDesktopFileName("io.github.reshdesu.jander")
    app.setQuitOnLastWindowClosed(False)
    # bundled fonts (Inter, JetBrains Mono; SIL OFL, approved 2026-12-09): the UI matches the boards offline
    from pathlib import Path
    from PySide6.QtGui import QFont, QFontDatabase
    for f in sorted((Path(__file__).parent / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    font = QFont("Inter Variable")
    font.setPixelSize(14)
    font.setLetterSpacing(QFont.AbsoluteSpacing, 0.16)      # the boards: +0.01em of their 16 px root, inherited as 0.16 px
    app.setFont(font)
    from .weights import install as real_weights
    real_weights(app)
    follow = theme == "system"                  # the desktop's setting, live (SystemTheme board, 2026-12-12)
    if follow:
        theme = system_theme(app)
    c = drawing.colours(theme)
    still = _reduced_motion()

    def edge_screen():
        # an outer edge, never the seam between two monitors: leftmost (or rightmost) screen
        pick = min if edge == "left" else max
        return pick(QGuiApplication.screens(), key=lambda s: s.geometry().left())

    class Tab(QWidget):
        def __init__(self):
            flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
            flags |= Qt.X11BypassWindowManagerHint if sys.platform.startswith("linux") else Qt.Tool
            super().__init__(None, flags)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setFixedSize(drawing.W, drawing.H)
            self.setAccessibleName("jander")
            self.setObjectName("edge-tab")
            self.state, self.hover, self.open, self.t0 = "idle", False, False, time.monotonic()
            self.parts = []
            self._load()
            self.anim = QTimer(self, interval=FRAME_MS, timeout=self.update)
            self.place()

        def place(self, panel_x=None):
            # the panel (600 px tall) sits 110 px from the top; the tab rides at its middle, on
            # the panel's free side, so it moves with the panel as it slides
            geo = edge_screen().geometry()
            y = geo.top() + 110 + (600 - drawing.H) // 2
            if panel_x is None:
                x = geo.left() if edge == "left" else geo.right() - drawing.W + 1
            else:
                # open: the tab is the panel's handle, overlapping its border by 1 px (one shape)
                x = panel_x + 320 - 1 if edge == "left" else panel_x - drawing.W + 1
            self.move(x, y)

        def _load(self):
            self.parts = [(QSvgRenderer(QByteArray(svg.encode())), QRectF(*rect))
                          for svg, rect in drawing.tab_parts(self.state, c, edge, self.hover, self.open, theme)]

        def set_state(self, state: str):
            if state != self.state:
                self.state = state
                self._load()
                live = drawing.sweep_colour(state, c) is not None and not still
                self.anim.start() if live else self.anim.stop()
                self.update()

        def paintEvent(self, _):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            # the shape on whole device pixels (a crisp 1 px outline, as the board's CSS border); the
            # owl and the chevron are drawn in 16 x 46 units, shown at 20 x 58
            r, rad = QRectF(0.5, 0.5, drawing.W - 1, drawing.H - 1), 4.0 * drawing.SCALE
            r_line = r            # the fill reaches the screen edge itself; the outline stays on whole pixels
            r = r.adjusted(-0.5, 0, 0, 0) if edge == "left" else r.adjusted(0, 0, 0.5, 0)
            path = QPainterPath()   # square on the screen side, 4 px radius on the free side
            if edge == "left":
                path.moveTo(r.left(), r.top()); path.lineTo(r.right() - rad, r.top())
                path.quadTo(r.right(), r.top(), r.right(), r.top() + rad)
                path.lineTo(r.right(), r.bottom() - rad)
                path.quadTo(r.right(), r.bottom(), r.right() - rad, r.bottom())
                path.lineTo(r.left(), r.bottom())
            else:
                path.moveTo(r.right(), r.top()); path.lineTo(r.left() + rad, r.top())
                path.quadTo(r.left(), r.top(), r.left(), r.top() + rad)
                path.lineTo(r.left(), r.bottom() - rad)
                path.quadTo(r.left(), r.bottom(), r.left() + rad, r.bottom())
                path.lineTo(r.right(), r.bottom())
            path.closeSubpath()
            fill = QColor(c["surface" if self.open else "surface_2"])    # open: the panel's colour
            if self.hover:          # hover changes colour only: 12% toward the text colour
                t = QColor(c["text"])
                fill = QColor.fromRgbF(fill.redF() * .88 + t.redF() * .12, fill.greenF() * .88 + t.greenF() * .12,
                                       fill.blueF() * .88 + t.blueF() * .12)
            p.fillPath(path, fill)
            r = r_line

            joined = self.open and not theme.endswith("-hc")             # open: the panel's outline colour
            edge_c, sweep = QColor(c["border" if joined else "border_strong"]), drawing.sweep_colour(self.state, c)
            if sweep and still:
                pen = QPen(QColor(sweep), 1)
            elif sweep:             # CSS conic: edge 0-65%, sweep at 85%, edge at 100%, 2 s per lap
                a = ((time.monotonic() - self.t0) / 2.0 % 1.0) * 360
                g = QConicalGradient(r.center(), 90 - a)
                g.setColorAt(0, edge_c); g.setColorAt(0.15, QColor(sweep))
                g.setColorAt(0.35, edge_c); g.setColorAt(1, edge_c)
                pen = QPen(g, 1)
            else:
                pen = QPen(edge_c, 1)
            # no outline on the side touching the screen edge (EdgeTab board, option B)
            outline = QPainterPath()
            if edge == "left":
                outline.moveTo(r.left(), r.top()); outline.lineTo(r.right() - rad, r.top())
                outline.quadTo(r.right(), r.top(), r.right(), r.top() + rad)
                outline.lineTo(r.right(), r.bottom() - rad)
                outline.quadTo(r.right(), r.bottom(), r.right() - rad, r.bottom())
                outline.lineTo(r.left(), r.bottom())
            else:
                outline.moveTo(r.right(), r.top()); outline.lineTo(r.left() + rad, r.top())
                outline.quadTo(r.left(), r.top(), r.left(), r.top() + rad)
                outline.lineTo(r.left(), r.bottom() - rad)
                outline.quadTo(r.left(), r.bottom(), r.left() + rad, r.bottom())
                outline.lineTo(r.right(), r.bottom())
            p.strokePath(outline, pen)
            p.scale(drawing.SCALE, drawing.SCALE)
            for svg, rect in self.parts:
                svg.render(p, rect)

        def set_open(self, open_: bool):
            self.open = open_
            self._load(); self.update()

        def enterEvent(self, _):
            self.hover = True
            ui.seen = time.time()
            ui.pointer(True)
            self._load(); self.update()

        def leaveEvent(self, _):
            self.hover = False
            ui.pointer(False)
            self._load(); self.update()

        # drag the tab to another outer edge (EdgePanel board, state "dragging"). The pointer is
        # read from QCursor while the button is down: under XWayland a moved override-redirect
        # window can miss motion events, and event positions can be stale.
        def mousePressEvent(self, e):
            from PySide6.QtGui import QCursor
            self.press, self.grab_at, self.dragging = QCursor.pos(), e.position().toPoint(), False
            if not hasattr(self, "follow"):
                self.follow = QTimer(self, interval=FRAME_MS, timeout=self._follow)
            self.follow.start()

        def mouseMoveEvent(self, _):
            self._follow()

        def _follow(self):
            from PySide6.QtGui import QCursor
            if getattr(self, "press", None) is None:
                return
            g = QCursor.pos()
            if not self.dragging and (g - self.press).manhattanLength() >= 8:
                self.dragging = True
                ui.drag_start()
            if self.dragging:
                self.move(g - self.grab_at)
                ui.drag_move(g)

        def mouseReleaseEvent(self, _):
            from PySide6.QtGui import QCursor
            press, self.press = getattr(self, "press", None), None
            if hasattr(self, "follow"):
                self.follow.stop()
            if press is None:
                return
            if self.dragging:
                self.dragging = False
                ui.drop(QCursor.pos())
            else:
                ui.toggle()

    class Strip(QWidget):
        """An invisible strip a little wider than the tab (28 x 74 px, on the edge): it counts as the
        tab, so it's easy to hit. Resting on it (or the tab) for 150 ms opens the panel."""
        def __init__(self):
            flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
            flags |= Qt.X11BypassWindowManagerHint if sys.platform.startswith("linux") else Qt.Tool
            super().__init__(None, flags)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setObjectName("_edge-strip")   # invisible: SPEC "Edge panel"
            self.place()

        def place(self):
            geo = edge_screen().geometry()
            y = geo.top() + 110 + (600 - drawing.H) // 2 - 8
            self.setGeometry(geo.left() if edge == "left" else geo.right() - drawing.W - 7, y, drawing.W + 8, drawing.H + 16)

        def paintEvent(self, _):
            p = QPainter(self)
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))   # alpha 1: invisible but takes the pointer

        def enterEvent(self, _):
            ui.pointer(True)

        def leaveEvent(self, _):
            ui.pointer(False)

        def mousePressEvent(self, _):
            ui.toggle()

    def outer_edges():
        """The two real outer edges: left of the leftmost screen, right of the rightmost (never a seam)."""
        scr = QGuiApplication.screens()
        return {"left": min(scr, key=lambda s: s.geometry().left()).geometry(),
                "right": max(scr, key=lambda s: s.geometry().right()).geometry()}

    def nearest_edge(p) -> str:
        e = outer_edges()
        return "left" if abs(p.x() - e["left"].left()) <= abs(e["right"].right() - p.x()) else "right"

    class DragTarget(QWidget):
        """A real outer edge lighting up while the tab is dragged; the nearest one brighter."""
        def __init__(self, side):
            flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
            flags |= Qt.X11BypassWindowManagerHint if sys.platform.startswith("linux") else Qt.Tool
            super().__init__(None, flags)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.setObjectName("edge-drag-target")
            self.side, self.near = side, False
            g = outer_edges()[side]
            work = next(sc.availableGeometry() for sc in QGuiApplication.screens() if sc.geometry() == g)   # below the top bar
            self.setGeometry(g.left() if side == "left" else g.right() - 5, work.top() + 40, 6, work.height() - 80)

        def paintEvent(self, _):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            col = QColor(c["indicator"]); col.setAlphaF(0.9 if self.near else 0.35)
            path = QPainterPath()
            r = QRectF(self.rect()).adjusted(-4 if self.side == "left" else 0, 0, 0 if self.side == "left" else 4, 0)
            path.addRoundedRect(r, 4, 4)
            p.fillPath(path, col)

    class DragHint(QWidget):
        """'Release to snap to the left edge', beside the dragged tab."""
        def __init__(self):
            from PySide6.QtWidgets import QLabel, QHBoxLayout
            flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
            flags |= Qt.X11BypassWindowManagerHint if sys.platform.startswith("linux") else Qt.Tool
            super().__init__(None, flags)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.setObjectName("edge-drag-hint")
            self.label = QLabel(self)
            self.label.setObjectName("_edge-drag-hint-text")
            self.label.setStyleSheet("color:#fff; background:rgba(0,0,0,.55); padding:6px 10px; border-radius:8px; font-size:13px")
            self.label.setFixedHeight(31)
            self.label.setIndent(0)                 # Qt's default indent adds ~4 px beside the padding          # 13 px at line-height 1.45 plus its padding, as the board
            lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.addWidget(self.label)

        def show_for(self, side, at):
            self.label.setText(f"Release to snap to the {side} edge")
            self.adjustSize()
            self.move(at.x() + drawing.W // 2 + 12, at.y() - self.height() // 2)
            self.show()

    class UI:
        def __init__(self, poll=True):
            self.seen = time.time()   # Done and Needs a look from before the UI started stay quiet
            self.client = None
            self.status = None
            self.tab = Tab()
            from ..mcp import scripts_dir
            self.scripts_dir = scripts_dir()
            self.window = None
            self.build_panel()
            self.strip = Strip()
            self.closer = QTimer(singleShot=True, interval=350, timeout=self.close_panel)
            self.opener = QTimer(singleShot=True, interval=150, timeout=self.open_panel)   # hover dwell
            self.jobs, self.scripts, self.slow = [], [], 0
            self.was_running = False
            self.tray = QSystemTrayIcon()
            self.tray.setObjectName("tray-icons")
            # the tray menu (TrayMenu board, approved 2026-12-09): state line, Open panel,
            # Stop everything (only while something runs), Quit jander
            self.menu = QMenu()
            self.menu.setObjectName("tray-menu")
            self.m_state = self.menu.addAction("Ready"); self.m_state.setObjectName("_tray-menu-state"); self.m_state.setEnabled(False)
            self.m_open = self.menu.addAction("Open panel", self.open_panel); self.m_open.setObjectName("tray-menu-open")
            self.m_stop = self.menu.addAction("Stop everything\tCtrl+Alt+End", lambda: self.safe_call("stop_all"))
            self.m_stop.setObjectName("tray-menu-stop")
            self.menu.addSeparator()
            self.m_quit = self.menu.addAction("Quit jander", self.quit); self.m_quit.setObjectName("tray-menu-quit")
            self.menu.aboutToShow.connect(self.fill_menu)
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(self.tray_clicked)
            self.state = None
            self.apply("offline")
            self.tray.show()
            self.strip.show()
            self.tab.show()
            self.timer = QTimer(interval=POLL_MS, timeout=self.poll)
            if poll:
                self.timer.start()
                self.poll()

        # -- tray menu --------------------------------------------------------------------------
        def tray_clicked(self, reason):
            self.seen = time.time()
            if reason == QSystemTrayIcon.Trigger and sys.platform == "win32":   # GNOME opens the menu itself
                from PySide6.QtGui import QCursor
                self.menu.popup(QCursor.pos())

        def fill_menu(self):
            job = next((j for j in self.jobs if j["state"] in ("running", "paused")), None)
            if job:
                name = os.path.splitext(os.path.basename(job["params"].get("path", job["kind"])))[0]
                self.m_state.setText(f"● Running {name}")
            else:
                self.m_state.setText(WORDS.get(self.state or "offline", "Ready"))
            self.m_stop.setVisible(job is not None)

        def quit(self):
            """Stop the service (a running script stops with it) and close the owl and the tab.
            jander starts again at the next login if autostart is on."""
            self.safe_call("stop_all")
            self.safe_call("shutdown")
            self.tray.hide()
            QApplication.instance().quit()

        # -- panel ------------------------------------------------------------------------------
        def open_panel(self):
            self.closer.stop()
            self.opener.stop()
            if not self.panel.is_open:
                self.seen = self.opened_at = time.time()
                self.panel.slide(True, edge_screen(), still)
                self.tab.set_open(True)
                if still:
                    self.tab.place(self.panel.x())
                self.tab.raise_()                       # the tab covers the panel's border where they join
                QTimer.singleShot(60, self.tab.raise_)

        def close_panel(self):
            if self.panel.is_open:
                self.panel.slide(False, edge_screen(), still)
                self.tab.set_open(False)
                if still:
                    self.tab.place()

        # -- drag the tab to another edge ------------------------------------------------------
        def drag_start(self):
            self.opener.stop(); self.closer.stop()
            if self.panel.is_open:
                self.panel.slide(False, edge_screen(), True)
                self.tab.set_open(False)
            self.targets = [DragTarget("left"), DragTarget("right")]
            self.hint = DragHint()
            for t in self.targets:
                t.show()

        def drag_move(self, p):
            side = nearest_edge(p)
            for t in self.targets:
                if t.near != (t.side == side):
                    t.near = t.side == side
                    t.update()
            self.hint.show_for(side, p)

        def drop(self, p):
            """Snap to the nearest real edge and remember it."""
            nonlocal edge
            for w in [*getattr(self, "targets", []), getattr(self, "hint", None)]:
                if w is not None:
                    w.hide(); w.deleteLater()
            self.targets, self.hint = [], None
            side = nearest_edge(p)
            if side != edge:
                edge = side
                try:
                    edge_path().parent.mkdir(parents=True, exist_ok=True)
                    edge_path().write_text(side, encoding="utf-8")
                except OSError:
                    pass
                self.build_panel()
            self.tab._load(); self.tab.update()
            self.tab.place()
            self.strip.place()          # moved, never hidden and re-shown: a re-mapped strip broke the next drag
            self.tab.raise_()

        def build_panel(self):
            from .panel import build_panel
            old = getattr(self, "panel", None)
            self.panel = build_panel(c, edge, "Ctrl+Alt+End", self.safe_call, self.scripts_dir, theme,
                                     open_window=self.open_window)
            self.panel.anim.valueChanged.connect(lambda pos: self.tab.place(pos.x()))
            self.panel.anim.finished.connect(self.tab.raise_)
            self.panel.hovered.connect(self.pointer)
            if old is not None:
                old.hide(); old.deleteLater()
                self.panel.update_status(self.status, self.jobs, self.scripts)

        def toggle(self):
            self.opener.stop()
            if self.panel.is_open and time.time() - getattr(self, "opened_at", 0) < 0.6:
                return        # hover just opened it and the click came right after: keep it open
            self.close_panel() if self.panel.is_open else self.open_panel()

        def pointer(self, inside: bool):
            """On the tab (or its strip) for 150 ms: open. Over the panel or tab: stay open.
            Left them all: close after 350 ms."""
            if inside:
                self.closer.stop()
                if not self.panel.is_open and not self.script_running():   # while a script runs: click the tab
                    self.opener.start()
            else:
                self.opener.stop()
                if self.panel.is_open:
                    self.closer.start()

        def open_window(self):
            """The jander window: Desktops while any are open, else Scripts."""
            if self.window is None:
                from ..mcp import list_scripts
                from .window import build_window
                self.window = build_window(theme, "Ctrl+Alt+End", self.call,
                                           lambda: list_scripts(self.scripts_dir)["scripts"],
                                           lambda: Client(timeout=1.0), record=self.record_from_window)
            self.close_panel()
            self.window.show()
            self.window.raise_()
            self.window.activateWindow()

        def record_from_window(self):
            """Record on the window's Scripts page: the panel is the Recorder, so it opens with it."""
            self.panel.record()
            self.open_panel()

        def script_running(self) -> bool:
            return bool(self.status and (self.status.get("running") or self.status.get("queued")))

        def safe_call(self, method, **kw):
            try:
                return self.call(method, **kw)
            except Exception:  # noqa: BLE001
                return None

        def call(self, method, **kw):
            if self.client is None:
                self.client = Client(timeout=0.3)
            return self.client.call(method, **kw)

        def poll(self):
            try:
                self.status = self.call("status")
            except (ServiceNotRunning, OSError, EOFError, Exception):  # noqa: BLE001
                self.client, self.status = None, None
            self.apply(owl_state(self.status, self.seen))
            running = self.script_running()
            if running and not self.was_running and self.panel.is_open:
                self.close_panel()        # a script starts: get the panel off the screen it reads, wherever the pointer is
            self.was_running = running
            if self.status and self.status.get("recording"):     # clicks on the tab or panel aren't steps
                ws = [w for w in (self.tab, self.panel, getattr(self, "strip", None)) if w is not None and w.isVisible()]
                self.safe_call("panel_rects", rects=[[w.x(), w.y(), w.width(), w.height()] for w in ws])
            self.slow += 1
            if self.panel.is_open or self.slow % 4 == 0:    # jobs and scripts: 1 s, or every poll while open
                from ..mcp import list_scripts
                self.jobs = (self.safe_call("jobs") or []) if self.status else []
                self.scripts = list_scripts(self.scripts_dir)["scripts"]
                self.panel.update_status(self.status, self.jobs, self.scripts)

        def apply(self, state):
            self.tab.set_state(state)
            if state != self.state:
                self.state = state
                self.tray.setIcon(QIcon(str(drawing.tray_icon_path(state, panel=tray_panel()))))

        def retheme(self, new: str):
            """Switch every surface to ``new`` in place: tab, panel, window, tray. The window
            comes back on the same page, place and size; an open panel stays open."""
            nonlocal theme
            if new == theme:
                return
            theme = new
            c.clear()
            c.update(drawing.colours(new))
            self.tab._load(); self.tab.update()
            was_open = self.panel.is_open
            self.build_panel()
            if was_open:
                self.panel.slide(True, edge_screen(), True)
                self.tab.place(self.panel.x()); self.tab.raise_()
            self.strip.update()
            if self.window is not None:
                old = self.window
                shown, geo = old.isVisible(), old.geometry()
                where = (old.section, getattr(old, "sview", "list"), getattr(old, "script_path", None))
                self.window = None
                if shown:
                    self.open_window()
                    self.window.setGeometry(geo)
                    section, sview, path = where
                    if section == "scripts" and sview == "script" and path:
                        self.window.open_script(path)
                    elif section == "scripts":
                        self.window.show_scripts()
                    else:
                        self.window.show_desktops()
                old.hide(); old.deleteLater()
            state, self.state = self.state, None
            self.apply(state)                           # the tray owl for the new theme

    def tray_panel() -> str:
        """Tray owl variant. Windows' taskbar follows the theme; GNOME's top bar is dark in both."""
        return "light" if sys.platform == "win32" and theme.startswith("light") else "dark"

    ui = UI(poll)
    if follow:
        watch_system_theme(app, ui.retheme)
    return app, ui
