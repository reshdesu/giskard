"""The edge panel (PanelModern board, selected 2026-12-09): 320 px wide and only as tall as what it
shows, centred on the tab. Slides out in 200 ms from the tab, slides back 350 ms after the pointer
leaves. Header (owl, name, status in words), Record (the one filled button), the run card while a
script runs, the scripts list with + and Run, a real empty state, and "Stop everything" with its
keys at the bottom in every state. Every block carries its board's data-ui name as objectName.

While `giskard record` runs the panel is the Recorder: Recording with its time, Pause (Resume
while paused), Stop and save, and the captured steps with Undo last step. The recorder reports
steps through the service (record_link); the panel sends the presses back the same way.

Built with Qt widgets and a style sheet from design/tokens.json. Kept to what the board shows."""

from __future__ import annotations

import html
import os
import re
import subprocess
import sys
import time
from pathlib import Path

W, BAND_TOP, BAND_H = 320, 110, 600   # centred in the 600 px band 110 px from the top, beside the tab
SLIDE_MS, CLOSE_MS = 200, 350
GREEN = "#468C4E"                      # brand owl

OWL_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 16 16"><mask id="m" '
           'maskUnits="userSpaceOnUse" x="0" y="0" width="16" height="16"><g transform="translate(8 8) scale(0.1475) '
           'translate(-63.75 -63.5)"><path d="{body}" fill="white" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>'
           '{cuts}</g></mask><rect width="16" height="16" fill="{c}" mask="url(#m)"/></svg>')


def _ico(path: str, size: int = 16, sw: float = 1.6) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 16 16" fill="none" '
            f'stroke="currentColor" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{path}</svg>')


I_OPEN = _ico('<path d="M9 3h4v4"/><path d="M13 3 7.5 8.5"/><path d="M11 9.5V13H3V5h3.5"/>')
I_PLUS = _ico('<path d="M8 3v10M3 8h10"/>')
I_DESKTOPS = _ico('<rect x="1.5" y="2.5" width="5.5" height="4.5" rx="1"/><rect x="9" y="2.5" width="5.5" height="4.5" rx="1"/>'
                  '<rect x="1.5" y="9" width="5.5" height="4.5" rx="1"/><rect x="9" y="9" width="5.5" height="4.5" rx="1"/>')
I_PLAY = ('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12"><path d="M3 1.8v8.4c0 .5.5.8.9.5'
          'l6.5-4.2a.6.6 0 0 0 0-1L3.9 1.3c-.4-.3-.9 0-.9.5z" fill="currentColor"/></svg>')
I_CHECK = _ico('<path d="m3.5 8.5 3 3 6-7"/>', 14, 1.8)
I_UNDO = _ico('<path d="M5.5 4 2.5 7l3 3"/><path d="M2.5 7H10a3.5 3.5 0 0 1 0 7H8"/>', 14)
I_PAUSE = _ico('<path d="M5.5 3.5v9M10.5 3.5v9"/>', 14, 2)
I_WARN = _ico('<path d="M8 2.2 14.2 13H1.8z"/><path d="M8 6.5v3"/><path d="M8 11.2v.1"/>', 14)


def ago(t: float) -> str:
    m = int((time.time() - t) // 60)
    if m < 1:
        return "Ran just now"
    if m < 60:
        return f"Ran {m} min ago"
    h = m // 60
    return f"Ran {h} h ago" if h < 24 else ("Ran yesterday" if h < 48 else f"Ran {h // 24} days ago")


def step_of(job: dict) -> tuple[int, int, str] | None:
    """(step, steps, text) from the running job's last 'i/n action: value' log line."""
    for line in reversed(job.get("log") or []):
        head, _, rest = line.partition(" ")
        if "/" in head and head.replace("/", "").isdigit():
            i, n = head.split("/")
            action, _, value = rest.partition(": ")
            text = f'{action.capitalize()} “{value}”' if value else action.capitalize()
            return int(i), int(n), text
    return None


def record_log_path() -> Path:
    from ..mcp import config_dir
    config_dir().mkdir(parents=True, exist_ok=True)
    return config_dir() / "last-record.log"


def hint_seen_path() -> Path:
    from ..mcp import config_dir
    return config_dir() / "panel-hint-seen"


def build_panel(c: dict, edge: str, stop_key: str, call, scripts_dir: Path, theme: str = "dark",
                open_window=None):
    from PySide6.QtCore import QByteArray, QEasingCurve, QPoint, QPropertyAnimation, QSize, Qt, QTimer, Signal
    from PySide6.QtGui import QIcon, QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtSvgWidgets import QSvgWidget
    from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

    from .drawing import OWL_BODY, OWL_CUTS, REC_FRAME, owl_svg

    hc = theme.endswith("-hc")
    left = edge == "left"
    edge_border = c["border_strong"] if hc else c["border"]

    def svg_icon(svg: str, colour: str, w: int, h: int) -> QIcon:
        pm = QPixmap(w * 2, h * 2)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        QSvgRenderer(QByteArray(svg.replace("currentColor", colour).encode())).render(p)
        p.end()
        pm.setDevicePixelRatio(2)
        return QIcon(pm)

    def owl(size: int, colour: str = GREEN) -> QSvgWidget:
        w = QSvgWidget()
        w.load(QByteArray(owl_svg(size, colour).encode()))
        w.setFixedSize(size, size)
        return w

    def line_h(px: int) -> int:
        return round(px * 1.45)                       # the boards' line-height (type decision: 1.4-1.5)

    def label(text: str, style: str = "", name: str | None = None) -> QLabel:
        lab = QLabel(text)
        if style:
            lab.setStyleSheet(style)
            m = re.search(r"font-size:(\d+)px", style)
            if m:
                lab.setMinimumHeight(line_h(int(m.group(1))))
        if name:
            lab.setObjectName(name)
        return lab

    def wrapped_height(lab: QLabel, width: int, px: int) -> int:
        lab.ensurePolished()
        lines = max(1, round(lab.heightForWidth(width) / max(1, lab.fontMetrics().lineSpacing())))
        return lines * line_h(px)

    def icon_button(svg: str, name: str, colour: str, round_: bool = False, size: int = 16) -> QPushButton:
        b = QPushButton()
        b.setProperty("kind", "round" if round_ else "icon")
        b.setFixedSize(32, 32)
        b.setIcon(svg_icon(svg, colour, size, size))
        b.setIconSize(QSize(size, size))
        b.setAccessibleName(name)
        b.setCursor(Qt.PointingHandCursor)
        return b

    rad = "border-top-right-radius:12px;border-bottom-right-radius:12px;border-left:none;" if left else \
          "border-top-left-radius:12px;border-bottom-left-radius:12px;border-right:none;"
    qss = f"""
    #edge-panel {{ background:{c['surface']}; border:1px solid transparent; {rad} }}
    QLabel {{ color:{c['text']}; font-size:14px; background:transparent; }}
    QPushButton[kind="icon"], QPushButton[kind="round"] {{ border:none; background:transparent; border-radius:6px; }}
    QPushButton[kind="round"] {{ border-radius:16px; }}
    QPushButton[kind="icon"]:hover {{ background:{c['surface_2']}; }}
    QPushButton[kind="round"]:hover {{ background:{c['accent_soft']}; }}
    #record {{ height:40px; border:none; border-radius:6px; background:{c['accent']}; color:{c['on_accent']};
               font-size:14px; font-weight:600; }}
    #record:disabled {{ background:{c['surface_2']}; color:{c['text_disabled']}; }}
    #run-status {{ background:{c['accent_soft']}; border-radius:10px; }}
    #_track {{ background:{c['surface']}; border-radius:2px; }}
    #_fill {{ background:{c['accent']}; border-radius:2px; }}
    #stop {{ height:36px; border:none; border-radius:6px; background:{c['surface']}; color:{c['error_text']};
             font-size:14px; font-weight:600; }}
    #rec-status {{ background:{c['error_soft']}; border-radius:10px; }}
    #_rec-pause {{ height:36px; border:none; border-radius:6px; background:{c['surface']}; color:{c['text']};
                   font-size:13px; font-weight:600; }}
    QPushButton#stop[rec="true"] {{ height:36px; border:none; border-radius:6px; background:{c['recording']}; color:#FFFFFF;
                  font-size:13px; font-weight:600; }}
    #_cap-row {{ border-radius:6px; }}
    #_cap-row[last="true"] {{ background:{c['surface_2']}; }}
    #script-row {{ border-radius:8px; }}
    #script-row:hover {{ background:{c['surface_2']}; }}
    #panel-stop-key {{ border-top:1px solid {c['border']}; }}
    #panel-hint {{ background:{c['info_soft']}; border-radius:8px; }}
    QPushButton[kind="link"] {{ border:none; background:transparent; color:{c['accent']}; font-size:13px; font-weight:600;
                                padding:6px 8px; border-radius:6px; }}
    QPushButton[kind="link"]:hover {{ background:{c['surface_2']}; }}
    """

    def kbd(key: str) -> QLabel:
        k = QLabel(key)
        k.setStyleSheet(f"font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:500;color:{c['text_2']};"
                        f"background:{c['surface_2']};border:1px solid {c['border']};border-bottom-width:2px;"
                        f"border-radius:4px;padding:2px 5px")
        return k

    class Row(QFrame):
        def __init__(self, name: str, sub: str, state: str | None, path: str):
            super().__init__()
            self.setObjectName("script-row")
            self.setAttribute(Qt.WA_Hover)
            self.setAttribute(Qt.WA_StyledBackground)
            self.setFixedHeight(48)
            h = QHBoxLayout(self)
            h.setContentsMargins(8, 0, 6, 0)
            h.setSpacing(10)
            mark = QLabel()
            mark.setFixedWidth(20)
            mark.setAlignment(Qt.AlignCenter)
            if state == "running":
                mark.setPixmap(svg_icon('<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><circle cx="4" cy="4" r="4" '
                                        'fill="currentColor"/></svg>', c["success_text"], 8, 8).pixmap(8, 8))
            elif state in ("done", "failed"):
                svg, col = (I_CHECK, c["success_text"]) if state == "done" else (I_WARN, c["warning_text"])
                mark.setPixmap(svg_icon(svg, col, 14, 14).pixmap(14, 14))
            h.addWidget(mark)
            col = QVBoxLayout()
            col.setSpacing(0)
            n = label(name, "font-size:14px;font-weight:500")
            n.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            col.addWidget(n)
            subc = c["warning_text"] if state == "failed" else c["text_2"]
            col.addWidget(label(sub, f"font-size:12px;color:{subc}"))
            h.addLayout(col, 1)
            run = icon_button(I_PLAY, f"Run {name}", c["accent"], round_=True, size=12)
            run.clicked.connect(lambda _=False: call("submit", kind="play", params={"path": path}))
            h.addWidget(run)

    class Panel(QWidget):
        hovered = Signal(bool)

        def __init__(self):
            flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
            flags |= Qt.X11BypassWindowManagerHint if sys.platform.startswith("linux") else Qt.Tool
            super().__init__(None, flags)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WA_StyledBackground)
            self.setObjectName("edge-panel")
            self.setFixedWidth(W)
            self.setStyleSheet(qss)
            self.ensurePolished()
            self.setAccessibleName("giskard panel")
            v = QVBoxLayout(self)
            v.setContentsMargins(12, 12, 12, 12)
            v.setSpacing(12)

            # header: owl, name, status in words, open the giskard window
            head = QWidget(); head.setObjectName("panel-header")
            h = QHBoxLayout(head); h.setContentsMargins(6, 4, 4, 4); h.setSpacing(10)
            h.addWidget(owl(28))
            names = QVBoxLayout(); names.setSpacing(0)
            names.addWidget(label("giskard", "font-size:15px;font-weight:600"))
            self.status_word = label("Ready", f"font-size:12px;color:{c['text_2']}", "idle-status")
            self.status_word.setWordWrap(True)
            names.addWidget(self.status_word)
            h.addLayout(names, 1)
            self.open_btn = icon_button(I_OPEN, "Open giskard window", c["text_2"])
            self.open_btn.clicked.connect(lambda: open_window() if open_window else _open_path(scripts_dir))
            h.addWidget(self.open_btn)
            v.addWidget(head)

            # run card: name, step, progress, Stop
            self.run = QFrame(); self.run.setObjectName("run-status")
            r = QVBoxLayout(self.run); r.setContentsMargins(12, 12, 12, 12); r.setSpacing(10)
            words = QVBoxLayout(); words.setSpacing(2)
            self.job_name = label("", "font-size:14px;font-weight:600")
            self.job_step = label("", f"font-size:12px;color:{c['text_2']}")
            words.addWidget(self.job_name); words.addWidget(self.job_step)
            r.addLayout(words)
            self.track = QFrame(); self.track.setObjectName("_track"); self.track.setFixedHeight(4)
            self.fill = QFrame(self.track); self.fill.setObjectName("_fill"); self.fill.setFixedHeight(4)
            r.addWidget(self.track)
            self.stop = QPushButton("■  Stop"); self.stop.setObjectName("stop")
            self.stop.setCursor(Qt.PointingHandCursor)
            self.stop.clicked.connect(lambda: call("stop_all"))
            r.addWidget(self.stop)
            self.run.setVisible(False)
            v.addWidget(self.run)

            # private desktops: one row, only while desktops are open (DesktopsSetup board, Panel row)
            self.desk = QPushButton(); self.desk.setObjectName("panel-desktops-row")
            self.desk.setFixedHeight(48); self.desk.setCursor(Qt.PointingHandCursor)
            self.desk.setStyleSheet(f"#panel-desktops-row {{ border:none; border-radius:8px; background:{c['surface_2']}; }}")
            dl = QHBoxLayout(self.desk); dl.setContentsMargins(10, 0, 10, 0); dl.setSpacing(10)
            di = QLabel(); di.setPixmap(svg_icon(I_DESKTOPS, c["text_2"], 16, 16).pixmap(16, 16)); dl.addWidget(di)
            dw = QVBoxLayout(); dw.setSpacing(0); dw.addStretch(1)            # the two lines together, centred
            dt = label("Desktops", "font-size:14px;font-weight:500"); dt.setFixedHeight(18); dt.setAlignment(Qt.AlignLeft | Qt.AlignVCenter); dw.addWidget(dt)     # line-height 1.3
            self.desk_sub = label("", f"font-size:12px;color:{c['text_2']}"); self.desk_sub.setFixedHeight(16); self.desk_sub.setAlignment(Qt.AlignLeft | Qt.AlignVCenter); dw.addWidget(self.desk_sub); dw.addStretch(1)
            dl.addLayout(dw, 1)
            self.desk_owl = QSvgWidget(); self.desk_owl.setFixedSize(16, 16); dl.addWidget(self.desk_owl)
            self.desk.clicked.connect(lambda: open_window() if open_window else None)
            self.desk.setVisible(False)
            self._desk_key = None
            v.addWidget(self.desk)

            # recording: the panel is the Recorder
            self.recc = QFrame(); self.recc.setObjectName("rec-status")
            rc = QVBoxLayout(self.recc); rc.setContentsMargins(12, 12, 12, 12); rc.setSpacing(10)
            top = QHBoxLayout(); top.setSpacing(8)
            self.rec_dot = QLabel(); self.rec_dot.setFixedSize(10, 10)
            top.addWidget(self.rec_dot)
            self.rec_word = label("Recording", "font-size:14px;font-weight:600")
            top.addWidget(self.rec_word, 1)
            self.rec_time = label("00:00", f"font-family:'JetBrains Mono',monospace;font-size:12px;color:{c['text_2']}")
            top.addWidget(self.rec_time)
            rc.addLayout(top)
            btns = QHBoxLayout(); btns.setSpacing(8)
            self.pause = QPushButton("Pause"); self.pause.setObjectName("_rec-pause")
            self.pause.setIcon(svg_icon(I_PAUSE, c["text"], 14, 14)); self.pause.setCursor(Qt.PointingHandCursor)
            self.pause.clicked.connect(lambda: call("recording_cmd", cmd="resume" if self._paused else "pause"))
            btns.addWidget(self.pause, 10)
            save = QPushButton("■  Stop and save"); save.setObjectName("stop"); save.setProperty("rec", "true"); save.setCursor(Qt.PointingHandCursor)
            save.clicked.connect(lambda: call("recording_cmd", cmd="stop"))
            btns.addWidget(save, 14)
            rc.addLayout(btns)
            self.recc.setVisible(False)
            v.addWidget(self.recc)
            self._paused = False

            self.caps = QWidget()
            cv = QVBoxLayout(self.caps); cv.setContentsMargins(0, 0, 0, 0); cv.setSpacing(2)
            ch = QHBoxLayout(); ch.setContentsMargins(8, 0, 2, 0); ch.setSpacing(6)
            ch.addWidget(label("Captured steps", "font-size:13px;font-weight:600"))
            self.cap_count = label("", f"font-size:13px;font-weight:500;color:{c['text_2']}")
            ch.addWidget(self.cap_count); ch.addStretch(1)
            undo = icon_button(I_UNDO, "Undo last step", c["text_2"], size=14)
            undo.clicked.connect(lambda: call("recording_cmd", cmd="undo"))
            ch.addWidget(undo)
            cv.addLayout(ch)
            self.cap_list = QWidget(); self.cap_list.setObjectName("captured-steps")
            self.cap_rows = QVBoxLayout(self.cap_list); self.cap_rows.setContentsMargins(0, 0, 0, 0)
            self.cap_rows.setSpacing(2)
            cv.addWidget(self.cap_list)
            self.caps.setVisible(False)
            v.addWidget(self.caps)
            self._caps_shown = None

            # Record: the one filled button
            act = QWidget(); act.setObjectName("actions")
            a = QVBoxLayout(act); a.setContentsMargins(0, 0, 0, 0)
            self.rec = QPushButton("  Record"); self.rec.setObjectName("record")
            def rec_svg(ink, dot):   # REC viewfinder: corners split apart around a red dot (PanelModern board)
                return ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 11 11"><path '
                        f'd="{REC_FRAME}" fill="none" stroke="{ink}" stroke-width="1.2" stroke-linecap="round" '
                        f'stroke-linejoin="round"/><circle cx="5.5" cy="5.5" r="2.4" fill="{dot}"/></svg>')
            self.rec_icons = (svg_icon(rec_svg(c["on_accent"], c["recording"]), "", 16, 16),
                              svg_icon(rec_svg(c["text_disabled"], c["text_disabled"]), "", 16, 16))
            self.rec.setIcon(self.rec_icons[0])
            self.rec.setIconSize(QSize(16, 16))
            self.rec.setCursor(Qt.PointingHandCursor)
            self.rec.clicked.connect(self.record)
            a.addWidget(self.rec)
            v.addWidget(act)
            self.act = act

            # scripts: heading with count and +, rows
            self.list = QWidget()
            lv = QVBoxLayout(self.list); lv.setContentsMargins(0, 0, 0, 0); lv.setSpacing(2)
            sh = QHBoxLayout(); sh.setContentsMargins(8, 0, 2, 0); sh.setSpacing(6)
            sh.addWidget(label("Scripts", "font-size:13px;font-weight:600"))
            self.count = label("", f"font-size:13px;font-weight:500;color:{c['text_2']}")
            sh.addWidget(self.count); sh.addStretch(1)
            plus = icon_button(I_PLUS, "New script", c["text_2"]); plus.clicked.connect(self.new_script)
            sh.addWidget(plus)
            lv.addLayout(sh)
            self.scripts = QWidget(); self.scripts.setObjectName("scripts")
            self.rows = QVBoxLayout(self.scripts); self.rows.setContentsMargins(0, 0, 0, 0); self.rows.setSpacing(2)
            lv.addWidget(self.scripts)
            v.addWidget(self.list)

            # empty state: teach the one next step
            self.empty = QWidget(); self.empty.setObjectName("empty-state")
            e = QVBoxLayout(self.empty); e.setContentsMargins(12, 20, 12, 16); e.setSpacing(8)
            e.addWidget(owl(48), 0, Qt.AlignHCenter)
            e.addSpacing(4)
            e.addWidget(label("No scripts yet", "font-size:15px;font-weight:600"), 0, Qt.AlignHCenter)
            why = label("Press Record and do the task once. giskard turns it into a script you can run again.",
                        f"font-size:13px;color:{c['text_2']}")
            why.setWordWrap(True); why.setAlignment(Qt.AlignCenter); why.setFixedWidth(240)
            why.setFixedHeight(wrapped_height(why, 240, 13))                   # wrapped text: reserve its real height
            e.addWidget(why, 0, Qt.AlignHCenter)
            e.addSpacing(4)
            write = QPushButton("Write a script instead"); write.setProperty("kind", "link"); write.setFixedHeight(31)
            write.setCursor(Qt.PointingHandCursor); write.clicked.connect(self.new_script)
            e.addWidget(write, 0, Qt.AlignHCenter)
            self.empty.setVisible(False)
            v.addWidget(self.empty)

            # the drag tip, shown once (until "Got it")
            self.hint = QFrame(); self.hint.setObjectName("panel-hint")
            hh = QHBoxLayout(self.hint); hh.setContentsMargins(10, 10, 10, 10); hh.setSpacing(8)
            tip = label("Drag the tab to move this panel to any screen edge.", "font-size:12px")
            tip.setWordWrap(True)
            tip.setMinimumHeight(wrapped_height(tip, 230, 12))
            hh.addWidget(tip, 1)
            got = QPushButton("Got it"); got.setProperty("kind", "link")
            got.setStyleSheet(f"color:{c['text']};font-size:12px;padding:0 2px")
            got.clicked.connect(self.hint_done)
            hh.addWidget(got)
            self.hint.setVisible(False)
            v.addWidget(self.hint)

            # Stop everything, with its keys, in every state
            foot = QFrame(); foot.setObjectName("panel-stop-key")
            f = QHBoxLayout(foot); f.setContentsMargins(8, 10, 8, 2); f.setSpacing(6)
            f.addWidget(label("Stop everything", f"font-size:12px;color:{c['text_2']}"), 1)
            for k in stop_key.split("+"):
                f.addWidget(kbd(k))
            v.addWidget(foot)

            self._shown = None
            self.anim = QPropertyAnimation(self, b"pos", self)
            self.anim.setDuration(SLIDE_MS)
            self.anim.setEasingCurve(QEasingCurve.OutCubic)
            self.anim.finished.connect(lambda: self.centre())
            self.is_open = False

        def fit(self, again: bool = True):
            """320 px wide always; only as tall as what it shows (the board). Measured again once
            the event loop has laid out widgets that were just shown (their size isn't known yet)."""
            if again:
                QTimer.singleShot(0, lambda: self.fit(False))
            lay = self.layout()
            lay.activate()
            h = lay.totalHeightForWidth(W) if lay.hasHeightForWidth() else lay.totalSizeHint().height()
            if h != self.height() or self.minimumHeight() != h:
                self.setFixedHeight(h)
                self.centre()

        def centre(self):
            """Stay centred on the tab as the height changes (after a slide, if one is running)."""
            scr = getattr(self, "_screen", None)
            if scr is not None and self.isVisible() and self.anim.state() != QPropertyAnimation.Running:
                g = scr.geometry()
                self.move(self.x(), g.top() + BAND_TOP + BAND_H // 2 - self.height() // 2)

        # -- slide ------------------------------------------------------------------------------
        def geometry_for(self, open_: bool, screen):
            g = screen.geometry()
            self.fit()
            y = g.top() + BAND_TOP + BAND_H // 2 - self.height() // 2     # centred on the tab
            if left:
                return (g.left() if open_ else g.left() - W), y
            return (g.right() - W + 1 if open_ else g.right() + 1), y

        def slide(self, open_: bool, screen, still: bool):
            self.is_open, self._screen = open_, screen
            x, y = self.geometry_for(open_, screen)
            if not self.isVisible():
                sx, sy = self.geometry_for(False, screen)
                self.move(sx, sy)
                self.show()
            self.anim.stop()
            if still:
                self.move(x, y)
            else:
                self.anim.setStartValue(self.pos())
                self.anim.setEndValue(QPoint(x, y))
                self.anim.start()

        def paintEvent(self, e):
            """The outline, drawn here so it can open where the tab joins (one shape with it)."""
            super().paintEvent(e)
            from PySide6.QtGui import QColor, QPainterPath, QPen
            from PySide6.QtCore import QRectF
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(edge_border), 1))
            r, rad = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12.0
            g = self.tab_gap()                         # (top, bottom) of the tab, in panel coordinates
            path = QPainterPath()
            if left:                                   # open side is the right; screen side has no line
                path.moveTo(r.left(), r.top()); path.lineTo(r.right() - rad, r.top())
                path.quadTo(r.right(), r.top(), r.right(), r.top() + rad)
                if g:
                    path.lineTo(r.right(), g[0]); path.moveTo(r.right(), g[1])
                path.lineTo(r.right(), r.bottom() - rad)
                path.quadTo(r.right(), r.bottom(), r.right() - rad, r.bottom()); path.lineTo(r.left(), r.bottom())
            else:
                path.moveTo(r.right(), r.top()); path.lineTo(r.left() + rad, r.top())
                path.quadTo(r.left(), r.top(), r.left(), r.top() + rad)
                if g:
                    path.lineTo(r.left(), g[0]); path.moveTo(r.left(), g[1])
                path.lineTo(r.left(), r.bottom() - rad)
                path.quadTo(r.left(), r.bottom(), r.left() + rad, r.bottom()); path.lineTo(r.right(), r.bottom())
            p.drawPath(path)
            p.end()

        def tab_gap(self):
            from .drawing import H
            scr = getattr(self, "_screen", None)
            if scr is None:
                return None
            top = scr.geometry().top() + BAND_TOP + (BAND_H - H) // 2 - self.y()
            return (top + 1, top + H - 1)

        def enterEvent(self, _):
            self.hovered.emit(True)

        def leaveEvent(self, _):
            self.hovered.emit(False)

        # -- content ----------------------------------------------------------------------------
        def _show_desktops(self, n: dict | None):
            open_ = bool(n and n.get("open"))
            self.desk.setVisible(open_)
            if not open_:
                return
            run = n.get("running", 0) + n.get("starting", 0)
            parts = [(run, "running", "running"), (n.get("error", 0), "need a look" if n.get("error", 0) > 1 else "needs a look", "error"),
                     (n.get("paused", 0), "paused", "paused"), (n.get("done", 0), "done", "done")]
            words = " · ".join(f"{k} {w}" for k, w, _ in parts if k)
            urgent = next((key for k, _, key in sorted(parts, key=lambda p: ["error", "paused", "running", "done"].index(p[2])) if k), "idle")
            if (words, urgent) != self._desk_key:
                self._desk_key = (words, urgent)
                self.desk_sub.setText(words)
                from .drawing import tray_icon_path
                self.desk_owl.load(str(tray_icon_path(urgent, 16, "light" if theme.startswith("light") else "dark")))

        def update_status(self, status: dict | None, jobs: list[dict], scripts: list[dict]):
            self._show_desktops((status or {}).get("desktops"))
            rec = (status or {}).get("recording")
            self._show_recording(rec)
            if rec:
                return
            running = next((j for j in jobs if j["state"] in ("running", "paused")), None)
            self.run.setVisible(running is not None)
            self.rec.setEnabled(running is None)
            self.rec.setIcon(self.rec_icons[running is not None])
            if status is None:
                self.status_word.setText("Service not running")
                self.status_word.setStyleSheet(f"font-size:12px;color:{c['text_2']}")
            elif running:
                self.status_word.setObjectName("_status")
                self.status_word.setText("Running")
                self.status_word.setStyleSheet(f"font-size:12px;color:{c['success_text']}")
                self.job_name.setText(Path(running["params"].get("path", running["kind"])).stem)
                st = step_of(running)
                n, total = (st[0], st[1]) if st else (0, 1)
                self.job_step.setText(f"Step {n} of {total} · {st[2]}" if st else "Starting")
                self.fill.setFixedWidth(max(0, int((W - 48) * (n - 1) / max(total, 1))))
            elif self._record_failed():
                self.status_word.setText(self._rec_error)
                self.status_word.setStyleSheet(f"font-size:12px;color:{c['error_text']}")
            elif getattr(self, "_rec_proc", None) is not None:
                self.status_word.setText("Starting…")
            else:
                self.status_word.setObjectName("idle-status")
                self.status_word.setText("Ready")
                self.status_word.setStyleSheet(f"font-size:12px;color:{c['text_2']}")
            last = {}
            for j in jobs:
                p = j["params"].get("path")
                if p and j.get("finished"):
                    last[str(Path(p))] = j
            run_path = str(Path(running["params"]["path"])) if running and running["params"].get("path") else None
            rows = [(s["name"], s["path"], last.get(str(Path(s["path"]))), str(Path(s["path"])) == run_path)
                    for s in scripts[:8]]
            key = ([(n, p, (j or {}).get("state"), int((j or {}).get("finished") or 0) // 60, r) for n, p, j, r in rows],
                   hint_seen_path().exists())
            if key != self._shown:
                self._shown = key
                self._fill(rows)

        def _show_recording(self, rec: dict | None):
            on = rec is not None
            was = self.recc.isVisible()
            self.recc.setVisible(on); self.caps.setVisible(on)
            if on:
                self.run.setVisible(False); self.act.setVisible(False)
                self.list.setVisible(False); self.empty.setVisible(False); self.hint.setVisible(False)
                self._paused = bool(rec.get("paused"))
                name = rec.get("name") or "new script"
                self.status_word.setObjectName("_status")
                self.status_word.setText(f"Paused · {name}" if self._paused else f"Recording · {name}")
                self.status_word.setStyleSheet(f"font-size:12px;color:{c['error_text']}")
                self.rec_word.setText("Paused" if self._paused else "Recording")
                self.pause.setText("Resume" if self._paused else "Pause")
                self.pause.setIcon(svg_icon(I_PLAY if self._paused else I_PAUSE, c["text"], 14, 14))
                s = int(time.time() - rec.get("since", time.time()))
                self.rec_time.setText(f"{s // 60:02d}:{s % 60:02d}")
                blink = self._paused or int(time.time() * 2) % 3 != 2      # steady while paused
                self.rec_dot.setStyleSheet(f"border-radius:5px;background:{c['recording'] if blink else c['error_soft']}")
                key = (tuple((x["verb"], x["text"], x["crop"]) for x in rec.get("steps") or []), rec.get("count", 0))
                if key != self._caps_shown:
                    self._caps_shown = key
                    self._fill_caps(rec.get("steps") or [], rec.get("count", 0))
                self.fit()
            elif was:
                self._shown = None              # back to the scripts: refill and resize
                self.act.setVisible(True)
                self.fit()

        def _fill_caps(self, steps: list[dict], count: int):
            while self.cap_rows.count():
                w = self.cap_rows.takeAt(0).widget()
                if w:
                    w.deleteLater()
            shown = steps[-8:]                                  # the panel stays short; the newest at the bottom
            first = count - len(shown) + 1
            for i, st in enumerate(shown):
                row = QFrame(); row.setObjectName("_cap-row"); row.setAttribute(Qt.WA_StyledBackground)
                row.setProperty("last", "true" if i == len(shown) - 1 else "false")
                row.setFixedHeight(40)
                h = QHBoxLayout(row); h.setContentsMargins(8, 0, 8, 0); h.setSpacing(10)
                n = label(str(first + i), f"font-size:12px;color:{c['text_2']}"); n.setFixedWidth(16)
                n.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                h.addWidget(n)
                thumb = QLabel(); thumb.setFixedSize(36, 24); thumb.setAlignment(Qt.AlignCenter)
                thumb.setStyleSheet(f"background:{c['surface_2']};border:1px solid {c['border']};border-radius:4px")
                if st.get("crop"):
                    pm = QPixmap(st["crop"])
                    if not pm.isNull():
                        thumb.setPixmap(pm.scaled(34, 22, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                h.addWidget(thumb)
                t = label(f"<b>{html.escape(st['verb'])}</b> {html.escape(st['text'])}", "font-size:13px")
                t.setTextFormat(Qt.RichText); t.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                h.addWidget(t, 1)
                self.cap_rows.addWidget(row)
            self.cap_count.setText(str(count))
            self.cap_list.setVisible(bool(shown))

        def _fill(self, rows):
            while self.rows.count():
                w = self.rows.takeAt(0).widget()
                if w:
                    w.deleteLater()
            for name, path, job, now in rows:
                if now:
                    sub, state = "Running now", "running"
                elif job and job["state"] == "failed":
                    step = next((l.split("/")[0] for l in reversed(job.get("log") or []) if "/" in l.split(" ")[0]), "?")
                    sub, state = f"Failed on step {step}", "failed"
                elif job:
                    sub, state = ago(job["finished"]), "done"
                else:
                    sub, state = "Not run yet", None
                self.rows.addWidget(Row(name, sub, state, path))
            self.count.setText(str(len(rows)))
            self.list.setVisible(bool(rows))
            self.empty.setVisible(not rows)
            self.hint.setVisible(not rows and not hint_seen_path().exists())
            self.fit()

        def hint_done(self):
            try:
                hint_seen_path().parent.mkdir(parents=True, exist_ok=True)
                hint_seen_path().touch()
            except OSError:
                pass
            self.hint.setVisible(False)
            self.fit()

        # -- actions ----------------------------------------------------------------------------
        def record(self):
            scripts_dir.mkdir(parents=True, exist_ok=True)
            out = scripts_dir / time.strftime("recording-%Y%m%d-%H%M%S.yaml")
            log = open(record_log_path(), "w", encoding="utf-8")
            self._rec_proc = subprocess.Popen([sys.executable, "-m", "giskard", "record", str(out)],
                                              stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            log.close()
            self._rec_error = None
            self.status_word.setText("Starting…")

        def _record_failed(self) -> str | None:
            """Why the last Record didn't start, shown under the name instead of failing silently."""
            p = getattr(self, "_rec_proc", None)
            if p is not None and p.poll() not in (None, 0):
                lines = [l for l in record_log_path().read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
                why = lines[-1].removeprefix("error: ") if lines else f"exit code {p.returncode}"
                if "no frames from PipeWire" in why:
                    why = "the screen share sent no picture. Press Record to try again."
                self._rec_error, self._rec_proc = f"Recording didn't start: {why}", None
            elif p is not None and p.poll() == 0:
                self._rec_proc = None
            return getattr(self, "_rec_error", None)

        def new_script(self):
            scripts_dir.mkdir(parents=True, exist_ok=True)
            out = scripts_dir / time.strftime("new-script-%Y%m%d-%H%M%S.yaml")
            out.write_text("giskard: 1\nname: new script\nsteps: []\n", encoding="utf-8")
            _open_path(out)

    return Panel()


def _open_path(p: Path) -> None:
    """Until the main window exists, open the file or folder in the system's own app."""
    if p.suffix == "":
        p.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(str(p))  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(p)], start_new_session=True)
