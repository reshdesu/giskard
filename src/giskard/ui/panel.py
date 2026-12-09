"""The edge panel (EdgePanel board, signed off 2026-12-07): 320 x 600 on the left or right edge,
slides out in 200 ms when the edge is touched or the tab clicked, slides back 350 ms after the
pointer leaves. Header, run status (Running with Stop, or Ready), Record and New script, the
scripts list with Run buttons, and the drag hint. Every block carries its board's data-ui name.

Built with Qt widgets and a style sheet from design/tokens.json. Kept to what the board shows."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

W, H, TOP = 320, 600, 110          # board: 320 x 600 px, 110 px from the top
SLIDE_MS, CLOSE_MS = 200, 350

OWL_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 16 16"><mask id="m" '
           'maskUnits="userSpaceOnUse" x="0" y="0" width="16" height="16"><g transform="translate(8 8) scale(0.1475) '
           'translate(-63.75 -63.5)"><path d="{body}" fill="white" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>'
           '{cuts}</g></mask><rect width="16" height="16" fill="#468C4E" mask="url(#m)"/></svg>')
OPEN_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="{c}" '
            'stroke-width="1.5" stroke-linecap="round"><path d="M8 2 H12 V6 M12 2 L7 7 M10 9 V12 H2 V4 H5"/></svg>')
RUN_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="12" viewBox="0 0 10 12"><path d="M1 1 L9 6 L1 11 Z" fill="{c}"/></svg>'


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


def build_panel(c: dict, edge: str, stop_key: str, call, scripts_dir: Path):
    from PySide6.QtCore import QByteArray, QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, Signal
    from PySide6.QtGui import QIcon, QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtSvgWidgets import QSvgWidget
    from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSizePolicy,
                                   QVBoxLayout, QWidget)

    from .drawing import OWL_BODY, OWL_CUTS

    def svg_icon(svg: str, w: int, h: int) -> QIcon:
        pm = QPixmap(w * 2, h * 2)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        QSvgRenderer(QByteArray(svg.encode())).render(p)
        p.end()
        pm.setDevicePixelRatio(2)
        return QIcon(pm)

    left = edge == "left"
    radius = "border-top-right-radius:8px;border-bottom-right-radius:8px;border-left:none;" if left else \
             "border-top-left-radius:8px;border-bottom-left-radius:8px;border-right:none;"
    qss = f"""
    #edge-panel {{ background:{c['surface']}; border:1px solid {c['border']}; {radius} }}
    QLabel {{ color:{c['text']}; font-size:14px; }}
    #_title {{ font-size:17px; font-weight:600; }}
    QLabel[class="sub"], #panel-hint {{ color:{c['text_2']}; font-size:12px; }}
    QLabel[class="caps"] {{ color:{c['text_2']}; font-size:12px; font-weight:600; letter-spacing:0.7px; }}
    #run-status, #idle-status {{ background:{c['surface_2']}; border:1px solid {c['border']}; border-radius:8px; }}
    #_running-word {{ color:{c['success_text']}; font-size:12px; font-weight:600; letter-spacing:0.7px; }}
    #_job-name {{ font-size:15px; font-weight:600; }}
    QProgressBar {{ background:{c['border']}; border:none; border-radius:2px; max-height:4px; min-height:4px; }}
    QProgressBar::chunk {{ background:{c['accent']}; border-radius:2px; }}
    #stop {{ height:36px; border-radius:4px; border:1.5px solid {c['error']}; background:{c['surface']}; color:{c['text']};
             font-weight:600; font-size:14px; }}
    #_record {{ height:40px; border-radius:4px; border:none; background:{c['accent']}; color:{c['on_accent']};
               font-weight:600; font-size:14px; }}
    #_new-script {{ height:40px; border-radius:4px; border:1px solid {c['border_strong']}; background:{c['surface']};
                   color:{c['text']}; font-weight:500; font-size:14px; }}
    QPushButton[class="square"] {{ width:32px; height:32px; border-radius:4px; border:1px solid {c['border']}; background:{c['surface']}; }}
    #_done-mark {{ background:{c['success']}; color:{c['surface']}; border-radius:10px; font-size:12px; font-weight:700; }}
    """

    def label(text, name=None, cls=None):
        lab = QLabel(text)
        if name:
            lab.setObjectName(name)
        if cls:
            lab.setProperty("class", cls)
        return lab

    def square(svg, tip_name):
        b = QPushButton()
        b.setProperty("class", "square")
        b.setFixedSize(32, 32)
        b.setIcon(svg_icon(svg, 14, 14))
        b.setIconSize(QSize(14, 14))
        b.setAccessibleName(tip_name)
        b.setCursor(Qt.PointingHandCursor)
        return b

    class Panel(QWidget):
        hovered = Signal(bool)

        def __init__(self):
            flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
            flags |= Qt.X11BypassWindowManagerHint if sys.platform.startswith("linux") else Qt.Tool
            super().__init__(None, flags)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WA_StyledBackground)
            self.setObjectName("edge-panel")
            self.setFixedSize(W, H)
            self.setStyleSheet(qss)
            self.setAccessibleName("giskard panel")
            v = QVBoxLayout(self)
            v.setContentsMargins(16, 16, 16, 16)
            v.setSpacing(14)

            # header: owl, "giskard", open the giskard window
            head = QWidget(); head.setObjectName("panel-header")
            h = QHBoxLayout(head); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(10)
            owl = QSvgWidget(); owl.load(QByteArray(OWL_SVG.format(body=OWL_BODY, cuts=OWL_CUTS).encode())); owl.setFixedSize(22, 22)
            h.addWidget(owl); h.addWidget(label("giskard", "_title"), 1)
            self.open_btn = square(OPEN_SVG.format(c=c["text_2"]), "Open the giskard window")
            self.open_btn.clicked.connect(lambda: _open_path(scripts_dir))
            h.addWidget(self.open_btn)
            v.addWidget(head)

            # run status: Running (name, step, progress, Stop) or Ready
            self.run = QFrame(); self.run.setObjectName("run-status")
            r = QVBoxLayout(self.run); r.setContentsMargins(12, 12, 12, 12); r.setSpacing(8)
            word = QHBoxLayout(); word.setSpacing(8)
            dot = QLabel(); dot.setFixedSize(10, 10); dot.setStyleSheet(f"background:{c['accent']};border-radius:5px")
            word.addWidget(dot); word.addWidget(label("RUNNING", "_running-word")); word.addStretch(1)
            r.addLayout(word)
            self.job_name = label("", "_job-name"); r.addWidget(self.job_name)
            self.job_step = label("", None, "sub"); r.addWidget(self.job_step)
            self.bar = QProgressBar(); self.bar.setTextVisible(False); self.bar.setRange(0, 100); r.addWidget(self.bar)
            self.stop = QPushButton(); self.stop.setObjectName("stop")
            sl = QHBoxLayout(self.stop); sl.setContentsMargins(0, 0, 0, 0); sl.setSpacing(8)
            sq = QLabel(); sq.setFixedSize(10, 10); sq.setStyleSheet(f"background:{c['error']};border-radius:2px")
            sw = label("Stop"); sw.setStyleSheet("font-weight:600")
            sk = label(stop_key); sk.setStyleSheet(f"font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:500;color:{c['text_2']}")
            sl.addStretch(1); sl.addWidget(sq); sl.addWidget(sw); sl.addWidget(sk); sl.addStretch(1)
            for wdg in (sq, sw, sk):
                wdg.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.stop.setMinimumHeight(36)
            self.stop.clicked.connect(lambda: call("stop_all")); r.addWidget(self.stop)
            v.addWidget(self.run)
            self.run.setVisible(False)   # until the first status says something runs
            self.idle = QFrame(); self.idle.setObjectName("idle-status")
            i = QHBoxLayout(self.idle); i.setContentsMargins(12, 12, 12, 12); i.setSpacing(10)
            mark = QLabel("✓"); mark.setObjectName("_done-mark"); mark.setFixedSize(20, 20); mark.setAlignment(Qt.AlignCenter)
            i.addWidget(mark)
            words = QVBoxLayout(); words.setSpacing(0)
            words.addWidget(label("Ready")); words.addWidget(label(f"Stop anything with {stop_key}", None, "sub"))
            i.addLayout(words, 1)
            v.addWidget(self.idle)

            # actions
            act = QWidget(); act.setObjectName("actions")
            a = QHBoxLayout(act); a.setContentsMargins(0, 0, 0, 0); a.setSpacing(8)
            rec = QPushButton("●  Record"); rec.setObjectName("_record"); rec.clicked.connect(self.record)
            new = QPushButton("New script"); new.setObjectName("_new-script"); new.clicked.connect(self.new_script)
            a.addWidget(rec, 1); a.addWidget(new, 1)
            v.addWidget(act)

            # scripts
            self.scripts = QWidget(); self.scripts.setObjectName("scripts")
            self.rows = QVBoxLayout(self.scripts); self.rows.setContentsMargins(0, 0, 0, 0); self.rows.setSpacing(2)
            self.rows.addWidget(label("SCRIPTS", None, "caps"))
            v.addWidget(self.scripts)
            v.addStretch(1)
            v.addWidget(label("Drag the arrow to move this panel to another edge.", "panel-hint"))
            self._shown_scripts = None
            self.anim = QPropertyAnimation(self, b"pos", self)
            self.anim.setDuration(SLIDE_MS)
            self.anim.setEasingCurve(QEasingCurve.OutCubic)
            self.is_open = False

        # -- slide ------------------------------------------------------------------------------
        def geometry_for(self, open_: bool, screen):
            g = screen.geometry()
            y = g.top() + TOP
            if left:
                return (g.left() if open_ else g.left() - W), y
            return (g.right() - W + 1 if open_ else g.right() + 1), y

        def slide(self, open_: bool, screen, still: bool):
            from PySide6.QtCore import QPoint
            self.is_open = open_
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

        def enterEvent(self, _):
            self.hovered.emit(True)

        def leaveEvent(self, _):
            self.hovered.emit(False)

        # -- content ----------------------------------------------------------------------------
        def update_status(self, status: dict | None, jobs: list[dict], scripts: list[dict]):
            running = next((j for j in jobs if j["state"] in ("running", "paused")), None)
            self.run.setVisible(running is not None)
            self.idle.setVisible(running is None)
            if running:
                name = Path(running["params"].get("path", running["kind"])).stem
                self.job_name.setText(name)
                st = step_of(running)
                if st:
                    n, total, text = st
                    self.job_step.setText(f"Step {n} of {total} · {text}")
                    self.bar.setValue(int(100 * (n - 1) / max(total, 1)))
                else:
                    self.job_step.setText("Starting")
                    self.bar.setValue(0)
            last = {}
            for j in jobs:
                p = j["params"].get("path")
                if p and j.get("finished"):
                    last[str(Path(p))] = j
            rows = [(s["name"], s["path"], last.get(str(Path(s["path"])))) for s in scripts[:8]]
            key = [(n, p, (j or {}).get("state"), int((j or {}).get("finished") or 0) // 60) for n, p, j in rows]
            if key != self._shown_scripts:
                self._shown_scripts = key
                self._fill_rows(rows)

        def _fill_rows(self, rows):
            while self.rows.count() > 1:
                w = self.rows.takeAt(1).widget()
                if w:
                    w.deleteLater()
            for name, path, job in rows:
                row = QWidget()
                hl = QHBoxLayout(row); hl.setContentsMargins(6, 8, 6, 8); hl.setSpacing(10)
                col = QVBoxLayout(); col.setSpacing(0)
                n = label(name); n.setStyleSheet("font-weight:500"); n.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                col.addWidget(n)
                if job and job["state"] == "failed":
                    st = job.get("log") or []
                    step = next((l.split("/")[0] for l in reversed(st) if "/" in l.split(" ")[0]), "?")
                    sub = f'<span style="color:{c["warning"]}">!</span> Failed on step {step}'
                elif job:
                    sub = f'<span style="color:{c["success"]}">✓</span> {ago(job["finished"])}'
                else:
                    sub = "Not run yet"
                s = label(sub, None, "sub"); s.setTextFormat(Qt.RichText); col.addWidget(s)
                hl.addLayout(col, 1)
                run = square(RUN_SVG.format(c=c["text"]), f"Run {name}")
                run.clicked.connect(lambda _=False, p=path: call("submit", kind="play", params={"path": p}))
                hl.addWidget(run)
                self.rows.addWidget(row)

        # -- actions ----------------------------------------------------------------------------
        def record(self):
            scripts_dir.mkdir(parents=True, exist_ok=True)
            out = scripts_dir / time.strftime("recording-%Y%m%d-%H%M%S.yaml")
            subprocess.Popen([sys.executable, "-m", "giskard", "record", str(out)], start_new_session=True)

        def new_script(self):
            scripts_dir.mkdir(parents=True, exist_ok=True)
            out = scripts_dir / time.strftime("new-script-%Y%m%d-%H%M%S.yaml")
            out.write_text("giskard: 1\nname: new script\nsteps: []\n", encoding="utf-8")
            _open_path(out)

    return Panel()


def _open_path(p: Path) -> None:
    """Until the main window exists, open the file or folder in the system's own app."""
    p.mkdir(parents=True, exist_ok=True) if p.suffix == "" else None
    if sys.platform == "win32":
        os.startfile(str(p))  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(p)], start_new_session=True)
