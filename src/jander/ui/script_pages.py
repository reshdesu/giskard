"""The Scripts page (all scripts, one script) and the Failure page of the jander window, built to
the approved boards ScriptsPage and FailurePage (design/mockups/gen_window_pages.py, 2026-12-10).

``make(k)`` returns the three page classes; ``k`` carries the window's helpers (colours, label,
button, icon_button, owl_state, kbd, clear, gnome). Object names are the boards' data-ui names.
"""

from __future__ import annotations

import base64
import time
from pathlib import Path

from .window import (I_MONITOR, I_TRASH, I_BACK, I_CLOCK, I_DESKTOPS, I_LOOSE, I_NEXT, I_PICK, I_PLAY, I_PLUS, I_SKIP, I_STOP,
                           I_TEXT, I_TEXTFIND, I_WARN, rec_svg)

OWL = {"running": "running", "error": "error", "done": "done", "idle": "idle", "paused": "paused"}


def when_words(t: float | None, now: float | None = None) -> str:
    """'today 09:12', 'yesterday 17:40' or 'Dec 9'."""
    if not t:
        return ""
    lt, ln = time.localtime(t), time.localtime(now or time.time())
    day = (time.mktime(ln[:3] + (0, 0, 0, 0, 0, -1)) - time.mktime(lt[:3] + (0, 0, 0, 0, 0, -1))) / 86400
    if day < 0.5:
        return time.strftime("today %H:%M", lt)
    if day < 1.5:
        return time.strftime("yesterday %H:%M", lt)
    return time.strftime("%b ", lt) + str(lt.tm_mday)


def pct(x: float | None) -> str:
    return f"{round((x or 0) * 100)}%"


def row_text(s: dict) -> tuple[str, str, str, bool]:
    """(owl key, word, detail, see why) for a script row, as the board writes them."""
    last, n = s.get("last"), s.get("steps")
    steps = "not a script yet" if n is None else f"{n} step{'s' if n != 1 else ''}"
    if not last:
        return "idle", "", f"{steps} · never run", False
    st = last["state"]
    if st == "running":
        return "running", "Running", f"Step {max(last['step'], 1)} of {last['steps']}" + (
            f" · {last['doing']}" if last.get("doing") else ""), False
    if st == "error":
        f = last.get("failure") or {}
        if f.get("verb"):
            return "error", "Needs a look", f"Step {f['step']} didn’t find {f.get('what', '')}", True
        return "error", "Needs a look", f"Step {f.get('step', 1)}: {f.get('error', 'failed')}", True
    if st == "done":
        secs = round((last.get("finished") or last["started"]) - last["started"])
        return "done", "Done", f"{last['steps']} steps in {secs} s · {when_words(last.get('finished'))}", False
    return "idle", "", f"{steps} · ran {when_words(last.get('finished') or last['started'])}", False


def failure_title(f: dict) -> str:
    if f.get("verb"):
        return f"Step {f['step']} of {f['steps']} didn’t find {f['target']}"
    return f"Step {f['step']} of {f['steps']} didn’t work"


def failure_sub(f: dict, here: str | None) -> str:
    n = f["step"]
    worked = ("" if n == 1 else " · step 1 worked" if n == 2 else f" · steps 1 to {n - 1} worked")
    waited = f" · waited {f['waited']:g} s" if f.get("waited") else ""
    return (f"{here + ' · ' if here else ''}{f['name']} · {when_words(f.get('at'))}{waited}{worked}, "
            f"nothing after step {n} ran")


def causes(f: dict) -> list[tuple[str, str]]:
    """(bold, rest) for each likely reason, most likely first."""
    best, target = f.get("best"), f.get("target", "it")
    if not f.get("verb"):
        return [("", f.get("error", ""))]
    out = []
    if f.get("now_says"):
        out.append((f"The button now says “{f['now_says']}”.", f"It is where {target} was; only the word changed."))
    elif best is not None and best >= 0.5:
        out.append(("It looks different now.", f"The closest match, marked, is only {pct(best)} alike."))
    else:
        out.append(("It isn’t on the screen.", f"Nothing there is more than {pct(best)} alike."))
    if f.get("waited"):
        out.append(("", f"The page may still be loading (jander waited {f['waited']:g} s)."))
    return out


def make(k):
    from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
    from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
                                   QVBoxLayout, QWidget)

    c, gnome, label, button, icon_button, owl_state, kbd, clear = (
        k.c, k.gnome, k.label, k.button, k.icon_button, k.owl_state, k.kbd, k.clear)
    ButtonGroup, seg, lone = k.ButtonGroup, k.seg, k.lone

    def repolish(w, prop: str, value) -> None:
        if w.property(prop) != value:
            w.setProperty(prop, value)
            w.style().unpolish(w); w.style().polish(w)

    def image(b64: str) -> QImage:
        return QImage.fromData(QByteArray(base64.b64decode(b64))) if b64 else QImage()

    def scroller(inner: QWidget) -> QScrollArea:
        s = QScrollArea(); s.setWidgetResizable(True); s.setFrameShape(QFrame.NoFrame)
        # only the area, its viewport and the holder: a bare "background:transparent" would reach every child
        inner.setObjectName("_holder")
        s.setStyleSheet("QScrollArea, #qt_scrollarea_viewport, #_holder { background:transparent; }")
        s.setObjectName("_scroll")
        s.setWidget(inner)
        return s

    def picture_box(img: QImage, w: int, h: int, radius: int, pad: int = 6, name: str = "_pic") -> QLabel:
        """A recorded picture on the app's own light backdrop, at its real size (smaller if it must)."""
        box = QLabel(); box.setObjectName(name); box.setFixedSize(w, h); box.setAlignment(Qt.AlignCenter)
        box.setStyleSheet(f"background:#F3F4F6;border:1px solid {c['border']};border-radius:{radius}px")
        if not img.isNull():
            pm = QPixmap.fromImage(img)
            if pm.width() > w - pad * 2 or pm.height() > h - pad * 2:
                pm = pm.scaled(w - pad * 2, h - pad * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            box.setPixmap(pm)
        return box

    # ------------------------------------------------------------------ all scripts
    class ScriptRow(QFrame):
        def __init__(self, page, s: dict):
            super().__init__()
            self.setObjectName("script-row")
            self.setFixedHeight(56)
            self.setCursor(Qt.PointingHandCursor)
            self.page, self.s = page, s
            h = QHBoxLayout(self); h.setContentsMargins(12, 0, 8, 0); h.setSpacing(12)
            self.badge = QHBoxLayout(); self.badge.setContentsMargins(0, 0, 0, 0); h.addLayout(self.badge)
            words = QVBoxLayout(); words.setSpacing(0)
            words.addStretch(1)
            words.addWidget(label(Path(s["name"]).name, "font-size:14px;font-weight:600"))
            self.sub = k.StatusLine(lambda: page.window.open_failure(self.s["path"], "list"))
            words.addWidget(self.sub)
            words.addStretch(1)
            h.addLayout(words, 1)
            self.btns = QHBoxLayout(); self.btns.setSpacing(2); self.btns.setContentsMargins(0, 0, 0, 0)
            h.addLayout(self.btns)
            self.key = None
            self.update_info(s, False)

        def update_info(self, s: dict, desks: bool):
            self.s = s
            okey, word, detail, see = row_text(s)
            if (okey, desks) != self.key:
                self.key = (okey, desks)
                clear(self.badge); clear(self.btns)
                self.badge.addWidget(owl_state(OWL[okey]))
                W, name, path = self.page.window, Path(s["name"]).name, s["path"]
                if okey == "running":
                    b = icon_button(I_STOP, f"Stop {name}", c["error_text"]); b.clicked.connect(lambda: W.stop_script(path))
                else:
                    b = icon_button(I_PLAY, f"Run {name}", c["accent"]); b.clicked.connect(lambda: W.run_script(path))
                self.btns.addWidget(b)
                if desks:
                    d = icon_button(I_DESKTOPS, f"Run {name} on a new private desktop")
                    d.clicked.connect(lambda: W.run_on_desktop(path)); self.btns.addWidget(d)
                o = icon_button(I_NEXT, f"Open {name}"); o.clicked.connect(lambda: W.open_script(path))
                self.btns.addWidget(o)
            col = {"running": c["success_text"], "error": c["warning_text"]}.get(okey, c["text"])
            self.sub.set(word, col, detail, see)

        def set_selected(self, on: bool):
            repolish(self, "sel", on)

        def enterEvent(self, _):
            self.page.select(self)

        def mousePressEvent(self, e):
            self.page.window.open_script(self.s["path"])

    class ScriptsList(QWidget):
        def __init__(self, window):
            super().__init__()
            self.window = window
            v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
            head = QHBoxLayout(); head.setContentsMargins(32, 16 if gnome else 8, 32, 16); head.setSpacing(12)
            self.count = label("", f"font-size:13px;color:{c['text_2']}")
            head.addWidget(self.count, 1)
            new = seg(I_PLUS, "New script", "new-script"); new.clicked.connect(window.new_script)
            rec = seg(I_PLUS, "Record", "record", filled=True)
            rec.setIcon(k.svg_icon(rec_svg(c["on_accent"], c["recording"]), "", 16, 16))
            rec.clicked.connect(window.record)
            grp = ButtonGroup("scripts-actions"); grp.add(new); grp.add(rec)
            head.addWidget(grp)
            v.addLayout(head)
            self.list_w = QWidget(); self.list_w.setObjectName("scripts-list"); self.list_w.setAccessibleName("Scripts")
            self.rows_box = QVBoxLayout(self.list_w); self.rows_box.setContentsMargins(24, 0, 24, 0); self.rows_box.setSpacing(2)
            holder = QWidget(); hv = QVBoxLayout(holder); hv.setContentsMargins(0, 0, 0, 16)
            hv.addWidget(self.list_w); hv.addStretch(1)
            v.addWidget(scroller(holder), 1)
            self.rows: dict[str, ScriptRow] = {}
            self.sel = 0
            self.setFocusPolicy(Qt.StrongFocus)

        def update_info(self, lst: dict, desks: bool):
            ss = lst.get("scripts", [])
            folder = lst.get("folder", "")
            home = str(Path.home())
            if folder.startswith(home):
                folder = "~" + folder[len(home):]
            self.count.setText(f"{len(ss)} script{'s' if len(ss) != 1 else ''} in {folder}")
            paths = [s["path"] for s in ss]
            if list(self.rows) != paths:
                clear(self.rows_box)
                self.rows = {}
                for s in ss:
                    r = ScriptRow(self, s)
                    self.rows[s["path"]] = r
                    self.rows_box.addWidget(r)
                self.sel = min(self.sel, max(0, len(ss) - 1))
            for s in ss:
                self.rows[s["path"]].update_info(s, desks)
            self._paint_sel()

        def select(self, row):
            self.sel = list(self.rows.values()).index(row)
            self._paint_sel()

        def _paint_sel(self):
            for i, r in enumerate(self.rows.values()):
                r.set_selected(i == self.sel)

        def keyPressEvent(self, e):
            rows = list(self.rows.values())
            if not rows:
                return super().keyPressEvent(e)
            if e.key() in (Qt.Key_Up, Qt.Key_Down):
                self.sel = max(0, min(len(rows) - 1, self.sel + (1 if e.key() == Qt.Key_Down else -1)))
                self._paint_sel()
            elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.window.open_script(rows[self.sel].s["path"])
            elif e.key() == Qt.Key_Delete:
                self.window.delete_script(rows[self.sel].s["path"])
            else:
                super().keyPressEvent(e)

    # ------------------------------------------------------------------ one script
    class StepRow(QFrame):
        def __init__(self, i: int, st: dict, failed: bool):
            super().__init__()
            self.setObjectName("step-row")
            self.setMinimumHeight(64)
            self.setProperty("failed", failed)
            h = QHBoxLayout(self); h.setContentsMargins(12, 6, 12, 6); h.setSpacing(12)
            n = label(str(i), f"font-size:12px;color:{c['text_2']}"); n.setFixedWidth(20); n.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            h.addWidget(n)
            if st.get("picture_png"):
                h.addWidget(picture_box(image(st["picture_png"]), 64, 40, 6, 3))
            else:
                sp = QWidget(); sp.setFixedSize(64, 40); sp.setObjectName("_gap"); h.addWidget(sp)
            words = QVBoxLayout(); words.setSpacing(0)
            words.addStretch(1)
            line = QHBoxLayout(); line.setSpacing(0)
            line.addWidget(label(st["verb"] + " ", "font-size:14px;font-weight:600"))
            what = label(st["what"], "font-size:14px"); what.setMinimumWidth(1)
            line.addWidget(what); line.addStretch(1)
            words.addLayout(line)
            if st.get("sub"):
                words.addWidget(label(st["sub"], f"font-family:'JetBrains Mono',monospace;font-size:12px;color:{c['text_2']}"))
            words.addStretch(1)
            h.addLayout(words, 1)
            if failed:
                m = QHBoxLayout(); m.setSpacing(4)
                m.addWidget(k.icon_label(I_WARN, c["warning_text"], 14))
                m.addWidget(label("Failed last run", f"font-size:12px;font-weight:600;color:{c['warning_text']}"))
                h.addLayout(m)
            if st.get("when"):
                m = QHBoxLayout(); m.setSpacing(4)
                m.addWidget(k.icon_label(I_CLOCK, c["text_2"], 12))
                m.addWidget(label(st["when"], f"font-size:12px;color:{c['text_2']}"))
                h.addLayout(m)

    class ScriptView(QWidget):
        def __init__(self, window):
            super().__init__()
            self.window = window
            v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
            bar = QWidget(); bar.setObjectName("script-bar")
            b = QHBoxLayout(bar); b.setContentsMargins(16, 10 if gnome else 6, 24, 12); b.setSpacing(10)
            back = icon_button(I_BACK, "Back to all scripts"); back.clicked.connect(window.show_scripts)
            b.addWidget(back)
            self.badge = QHBoxLayout(); self.badge.setContentsMargins(0, 0, 0, 0); b.addLayout(self.badge)
            words = QVBoxLayout(); words.setSpacing(0)
            self.name = label("", "font-size:14px;font-weight:600"); words.addWidget(self.name)
            self.sub = k.StatusLine(lambda: window.open_failure(self.path, "script"))
            words.addWidget(self.sub)
            b.addLayout(words, 1)
            delete = lone(I_TRASH, "Delete script", "script-delete", c["text_2"])
            delete.clicked.connect(lambda: window.delete_script(self.path))
            b.addWidget(delete); b.addSpacing(8)
            edit = seg(I_TEXT, "Edit as text", "edit-as-text"); edit.clicked.connect(lambda: window.edit_script(self.path))
            self.on_desk = seg(I_MONITOR, "Run on a private desktop", "run-on-desktop")
            self.on_desk.clicked.connect(lambda: window.run_on_desktop(self.path))
            run = seg(I_PLAY, "Run", "run", filled=True); run.clicked.connect(lambda: window.run_script(self.path))
            grp = ButtonGroup("script-actions")
            for w in (edit, self.on_desk, run):
                grp.add(w)
            b.addWidget(grp)
            v.addWidget(bar)
            self.steps_w = QWidget(); self.steps_w.setObjectName("script-steps"); self.steps_w.setAccessibleName("Steps")
            self.steps_box = QVBoxLayout(self.steps_w); self.steps_box.setContentsMargins(32, 0, 24, 0); self.steps_box.setSpacing(2)
            holder = QWidget(); hv = QVBoxLayout(holder); hv.setContentsMargins(0, 0, 0, 16); hv.setSpacing(0)
            hv.addWidget(self.steps_w)
            note = label("Typed text shows as dots. To change steps, edit the script as text; jander reloads it when you save.",
                         f"font-size:12px;color:{c['text_2']};padding:14px 48px 0")
            note.setWordWrap(True)
            hv.addWidget(note); hv.addStretch(1)
            v.addWidget(scroller(holder), 1)
            self.path, self.key = "", None

        def update_info(self, d: dict, s: dict | None, desks: bool):
            """``d`` from script_detail; ``s`` the script's row from scripts_list (its last run)."""
            self.path = d["path"]
            self.on_desk.setVisible(desks)
            last = (s or {}).get("last") or d.get("last")
            okey, word, _, see = row_text({"steps": len(d["steps"]), "last": last})
            clear(self.badge); self.badge.addWidget(owl_state(OWL[okey]))
            self.name.setText(d["name"])
            col = {"running": c["success_text"], "error": c["warning_text"]}.get(okey, c["text"])
            n = len(d["steps"])
            parts = [f"{n} step{'s' if n != 1 else ''}"]
            if d.get("screen"):
                parts.append(f"recorded at {d['screen'][0]} × {d['screen'][1]}")
            self.sub.set(word, col, " · ".join(parts), see)
            failed = (last or {}).get("failure", {}).get("step") if (last or {}).get("state") == "error" else None
            key = (d.get("stamp"), failed, n)
            if key != self.key:
                self.key = key
                clear(self.steps_box)
                for i, st in enumerate(d["steps"]):
                    self.steps_box.addWidget(StepRow(i + 1, st, failed == i + 1))

    # ------------------------------------------------------------------ failure
    class FixButton(QPushButton):
        def __init__(self, svg: str, title: str, sub: str, name: str = "_fix"):
            super().__init__()
            self.setObjectName(name)
            self.setCursor(Qt.PointingHandCursor)
            self.setMinimumHeight(58)
            self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            h = QHBoxLayout(self); h.setContentsMargins(12, 12, 12, 12); h.setSpacing(10)   # 10 px + the board's 2 px border
            self.icon_l = QHBoxLayout(); self.svg = svg; h.addLayout(self.icon_l)
            words = QVBoxLayout(); words.setSpacing(2)                                       # line-height 1.3
            self.title = label(title, "font-size:13px;font-weight:600"); words.addWidget(self.title)
            self.sub = label(sub, f"font-size:12px;color:{c['text_2']}"); self.sub.setWordWrap(True); words.addWidget(self.sub)
            h.addLayout(words, 1)
            self.setAccessibleName(title)

        def paint(self, outlined: bool, enabled: bool):
            self.setEnabled(enabled)
            repolish(self, "outlined", outlined)
            ink = c["text_disabled"] if not enabled else c["accent"] if outlined else c["text_2"]
            clear(self.icon_l); self.icon_l.addWidget(k.icon_label(self.svg, ink, 14))
            self.title.setStyleSheet(f"font-size:13px;font-weight:600;color:{c['text'] if enabled else c['text_disabled']}")

    class FailureView(QWidget):
        def __init__(self, window):
            super().__init__()
            self.window = window
            outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0)
            inner = QWidget(); v = QVBoxLayout(inner); v.setContentsMargins(0, 0, 0, 24); v.setSpacing(0)
            if gnome:
                bar = QHBoxLayout(); bar.setContentsMargins(16, 10, 24, 0)
                back = icon_button(I_BACK, "Back"); back.clicked.connect(window.failure_back)
                bar.addWidget(back); bar.addStretch(1); v.addLayout(bar)
            banner = QFrame(); banner.setObjectName("failure-banner")
            bh = QHBoxLayout(banner); bh.setContentsMargins(16, 14, 16, 14); bh.setSpacing(14)
            bh.addWidget(owl_state("error"))
            bw = QVBoxLayout(); bw.setSpacing(0)
            self.title = label("", "font-size:16px;font-weight:600"); bw.addWidget(self.title)
            self.sub = label("", f"font-size:12px;color:{c['text_2']}"); self.sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            bw.addWidget(self.sub)
            bh.addLayout(bw, 1)
            self.again = button("", I_PLAY, "primary", "run-again"); self.again.clicked.connect(window.run_again)
            bh.addWidget(self.again)
            wrap = QHBoxLayout(); wrap.setContentsMargins(32, 4, 32, 0); wrap.addWidget(banner); v.addLayout(wrap)
            # what it wanted, what it saw
            row = QHBoxLayout(); row.setContentsMargins(32, 16, 32, 0); row.setSpacing(24)
            self.expected = QWidget(); self.expected.setObjectName("expected"); self.expected.setFixedWidth(220)
            ev = QVBoxLayout(self.expected); ev.setContentsMargins(0, 0, 0, 0); ev.setSpacing(8)
            ev.addWidget(label("Looking for", "font-size:13px;font-weight:600"))
            self.want_box = QVBoxLayout(); self.want_box.setContentsMargins(0, 0, 0, 0); ev.addLayout(self.want_box)
            self.facts = QGridLayout(); self.facts.setHorizontalSpacing(10); self.facts.setVerticalSpacing(2)
            ev.addLayout(self.facts); ev.addStretch(1)
            row.addWidget(self.expected, 0)          # as tall as what it saw, like the board
            self.seen = QWidget(); self.seen.setObjectName("seen")
            sv = QVBoxLayout(self.seen); sv.setContentsMargins(0, 0, 0, 0); sv.setSpacing(8)
            self.seen_t = label("", "font-size:13px;font-weight:600"); sv.addWidget(self.seen_t)
            self.shot = QLabel(); self.shot.setObjectName("_shot"); self.shot.setFixedSize(560, 315)
            self.shot.setStyleSheet("background:#101317;border-radius:10px")
            sv.addWidget(self.shot); sv.addStretch(1)
            row.addWidget(self.seen, 1, Qt.AlignTop)
            v.addLayout(row)
            # why and fixes
            row2 = QHBoxLayout(); row2.setContentsMargins(32, 16, 32, 0); row2.setSpacing(32)
            why = QWidget(); why.setObjectName("causes")
            wv = QVBoxLayout(why); wv.setContentsMargins(0, 0, 0, 0); wv.setSpacing(8)
            wv.addWidget(label("Likely why", "font-size:13px;font-weight:600"))
            self.why_box = QVBoxLayout(); self.why_box.setSpacing(4); wv.addLayout(self.why_box); wv.addStretch(1)
            row2.addWidget(why, 1)                   # as tall as the fixes beside it
            fixes = QWidget(); fixes.setObjectName("fixes")
            fv = QVBoxLayout(fixes); fv.setContentsMargins(0, 0, 0, 0); fv.setSpacing(8)
            fv.addWidget(label("Fix it", "font-size:13px;font-weight:600"))
            g = QGridLayout(); g.setSpacing(8)
            self.fix_b = {
                "retake": FixButton(I_PICK, "", "Recommended: retakes the picture at the marked spot", "fix-primary"),
                "text": FixButton(I_TEXTFIND, "Find it by its text", "Looks for the word, so a new look doesn’t matter"),
                "loose": FixButton(I_LOOSE, "Be less exact", ""),
                "optional": FixButton(I_SKIP, "Make this step optional", "Skip it when it isn’t there"),
            }
            for i, (kind, b) in enumerate(self.fix_b.items()):
                b.clicked.connect(lambda _=False, kind=kind: window.apply_fix(kind))
                g.addWidget(b, i // 2, i % 2)
            fv.addLayout(g)
            note = QHBoxLayout(); note.setSpacing(6)
            note.addWidget(label("Each fix changes the script;", f"font-size:12px;color:{c['text_2']}"))
            note.addWidget(kbd("Ctrl")); note.addWidget(kbd("Z"))
            note.addWidget(label("undoes it.", f"font-size:12px;color:{c['text_2']}")); note.addStretch(1)
            fv.addLayout(note)
            row2.addWidget(fixes, 1, Qt.AlignTop)
            v.addLayout(row2); v.addStretch(1)
            outer.addWidget(scroller(inner))
            self.f: dict = {}

        def update_info(self, f: dict, here: str | None):
            self.f = f
            n = f["step"]
            self.title.setText(failure_title(f))
            self.sub.setText(failure_sub(f, here))
            self.again.setText(f"  Run again from step {n}" + (" here" if here else ""))
            pic = bool(f.get("verb"))
            self.expected.setVisible(pic); self.seen.setVisible(pic and bool(f.get("seen_jpg")))
            clear(self.want_box)
            self.want_box.addWidget(picture_box(image(f.get("picture_png", "")), 220, 120, 10))
            while self.facts.count():
                it = self.facts.takeAt(0)
                if it.widget():
                    it.widget().hide(); it.widget().deleteLater()
            facts = [("Needs", f"{pct(f.get('threshold'))} alike", c["text"])]
            if f.get("best") is not None:
                facts.append(("Best seen", pct(f["best"]), c["warning_text"]))
            if f.get("recorded"):
                rec = time.strftime("%b ", time.localtime(f["recorded"])) + str(time.localtime(f["recorded"]).tm_mday)
                if f.get("screen"):
                    rec += f" at {f['screen'][0]} × {f['screen'][1]}"
                facts.append(("Recorded", rec, c["text"]))
            for r, (a, b, col) in enumerate(facts):
                self.facts.addWidget(label(a, f"font-size:12px;color:{c['text_2']}"), r, 0)
                self.facts.addWidget(label(b, f"font-size:12px;color:{col};" + ("font-weight:600" if a == "Best seen" else "")), r, 1)
            self.facts.setColumnStretch(1, 1)
            self.seen_t.setText(f"What jander saw at {time.strftime('%H:%M', time.localtime(f.get('at') or 0))}")
            self.shot.setPixmap(self.marked(f))
            clear(self.why_box)
            for i, (bold, rest) in enumerate(causes(f)):
                t = label(f"{i + 1}. " + (f"<b>{bold}</b> " if bold else "") + rest,     # <b>: rich text can't do 600
                          f"font-size:13px;color:{c['text'] if i == 0 else c['text_2']}")
                t.setTextFormat(Qt.RichText); t.setWordWrap(True)
                self.why_box.addWidget(t)
            fx = f.get("fixes", {})
            rec = "retake" if fx.get("retake") else "optional"
            outlined = f.get("applied") or rec
            ns = f.get("now_says")
            self.fix_b["retake"].title.setText(f"Use “{ns}” instead" if ns else "Use what’s there now")
            self.fix_b["retake"].sub.setText(("Recommended: " if rec == "retake" else "") + "retakes the picture at the marked spot")
            new = round(max(0.5, min(0.70, (f.get("best") or 0.70) - 0.01)) * 100)
            self.fix_b["loose"].sub.setText(f"{pct(f.get('threshold'))} → {new}%, may click the wrong thing")
            self.fix_b["optional"].sub.setText(("Recommended: " if rec == "optional" else "") + "Skip it when it isn’t there")
            for kind, b in self.fix_b.items():
                b.paint(kind == outlined, bool(fx.get(kind)) or kind == f.get("applied"))

        def marked(self, f: dict) -> QPixmap:
            """What jander saw, with its best guess outlined and the score beside it."""
            img = image(f.get("seen_jpg", ""))
            pm = QPixmap(560, 315); pm.fill(QColor("#101317"))
            if img.isNull():
                return pm
            p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
            scaled = img.scaled(560, 315, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            ox, oy = (560 - scaled.width()) / 2, (315 - scaled.height()) / 2
            p.drawImage(int(ox), int(oy), scaled)
            if f.get("box_px"):
                s = scaled.width() / img.width()
                x, y, w, h = (v * s for v in f["box_px"])
                r = QRectF(ox + x - 4, oy + y - 4, w + 8, h + 8)
                pen = QPen(QColor("#E0A93B"), 2); pen.setStyle(Qt.DashLine); p.setPen(pen)
                p.drawRoundedRect(r, 4, 4)
                text = f"best {pct(f.get('best'))}, needs {pct(f.get('threshold'))}"
                font = QFont(p.font()); font.setPixelSize(11); font.setWeight(QFont.DemiBold); p.setFont(font)
                tw = p.fontMetrics().horizontalAdvance(text) + 14
                chip = QRectF(r.x(), r.bottom() + 5, tw, 18)
                if chip.bottom() > 315:
                    chip.moveBottom(r.y() - 5)
                p.setPen(Qt.NoPen); p.setBrush(QColor("#E0A93B")); p.drawRoundedRect(chip, 6, 6)
                p.setPen(QColor("#1E252D")); p.drawText(chip, Qt.AlignCenter, text)
            p.end()
            return pm

    return ScriptsList, ScriptView, FailureView
