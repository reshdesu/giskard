"""Design quality, measured on the app alone (not against a board), so a flaw the board shares
can't score 100. Each defect found costs PENALTY points off a cap of 100; a page's fidelity
score is min(board match, quality cap). Checks:

- clip:     a label or button too small for its text (cut off)
- centre:   an icon button's ink centroid more than 0.3 px off centre across, 0.75 px up/down (a
            monitor's stand or a hand's wrist is meant to carry a little weight)
- height:   icon buttons and joined groups in one bar not all 36 px
- contrast: text below WCAG AA against what is behind it (4.5:1, 3:1 for 18 px+ or 14 px+ bold)
"""
import numpy as np

PENALTY = 5


def _arr(w):
    from PySide6.QtGui import QImage
    img = w.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    a = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine() // 4, 4)
    return a[:, :img.width(), :3].astype(float)


def _lum(bgr):
    c = bgr[..., ::-1] / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c[..., 0] * 0.2126 + c[..., 1] * 0.7152 + c[..., 2] * 0.0722


def _contrast(top, lab, img):
    p = lab.mapTo(top, lab.rect().topLeft())
    r = img[p.y():p.y() + lab.height(), p.x():p.x() + lab.width()]
    if r.size == 0:
        return None
    flat = r.reshape(-1, 3)
    vals, counts = np.unique(flat.astype(np.uint8), axis=0, return_counts=True)
    bg = vals[counts.argmax()].astype(float)
    L, Lb = _lum(flat), float(_lum(bg[None])[0])
    ratios = (np.maximum(L, Lb) + 0.05) / (np.minimum(L, Lb) + 0.05)
    if (ratios > 1.3).sum() < 6:                      # no visible ink (empty or an image)
        return None
    ink = ratios[ratios > 1.3]
    return float(ink.max() if len(ink) < 200 else np.percentile(ink, 97))   # tiny text: its darkest pixel


def check(top) -> list[dict]:
    from PySide6.QtWidgets import QAbstractButton, QFrame, QLabel, QPushButton
    issues = []
    img = _arr(top)
    for w in top.findChildren(QLabel) + top.findChildren(QAbstractButton):
        if not w.isVisibleTo(top) or w.width() == 0:
            continue
        text = w.text().strip() if hasattr(w, "text") else ""
        if text and not text.startswith("<"):
            wrap = isinstance(w, QLabel) and w.wordWrap()
            sh = w.sizeHint()
            need_h = w.heightForWidth(w.width()) if wrap else sh.height()
            if (not wrap and sh.width() > w.width() + 1) or need_h > w.height() + 1:
                issues.append({"check": "clip", "name": w.objectName(), "text": text[:40]})
            if isinstance(w, QLabel):
                f = w.font(); px = f.pixelSize() if f.pixelSize() > 0 else f.pointSizeF() * 96 / 72
                need = 3.0 if px >= 18 or (px >= 14 and f.bold()) else 4.5
                c = _contrast(top, w, img)
                if c is not None and c < need:
                    issues.append({"check": "contrast", "name": w.objectName(), "text": text[:40], "ratio": round(c, 2)})
    for b in top.findChildren(QPushButton):
        if b.property("kind") != "seg" or not b.isVisibleTo(top):
            continue
        a = _arr(b); H, W = a.shape[:2]
        d = np.abs(a - a[H // 2, W // 2 - 11]).sum(2)      # background just left of the 16 px icon
        keep = np.zeros_like(d, bool); keep[H // 2 - 11:H // 2 + 11, W // 2 - 11:W // 2 + 11] = True
        d[~keep] = 0                                       # only the icon's own square, never the outline
        ys, xs = np.nonzero(d > 60)
        if len(xs):
            wt = d[ys, xs]
            cx, cy = (xs * wt).sum() / wt.sum() - (W - 1) / 2, (ys * wt).sum() / wt.sum() - (H - 1) / 2
            if abs(cx) > 0.3 or abs(cy) > 0.75:
                issues.append({"check": "centre", "name": b.objectName(), "off": [round(cx, 2), round(cy, 2)]})
        if b.height() != 36:
            issues.append({"check": "height", "name": b.objectName(), "h": b.height()})
    for g in top.findChildren(QFrame):
        if g.objectName().endswith("-actions") and g.isVisibleTo(top) and g.height() != 36:
            issues.append({"check": "height", "name": g.objectName(), "h": g.height()})
    return issues


def cap(issues) -> int:
    return max(0, 100 - PENALTY * len(issues))
