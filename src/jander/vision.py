"""Finding things in frames: template matching and colour checks."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .frame import Frame, load_image
from .geometry import Point, Rect


@dataclass
class Template:
    """A picture to look for.

    ``scale`` is the buffer scale it was captured at, so it can be resized to match frames from
    a monitor with a different scale. ``anchor`` is where to click inside it, in template
    pixels (defaults to the centre); the recorder sets it to the exact click offset.
    """

    image: np.ndarray
    name: str = "template"
    scale: float = 1.0
    anchor: tuple[float, float] | None = None
    threshold: float | None = None
    _gray: np.ndarray | None = field(default=None, repr=False)

    @classmethod
    def load(cls, path: str | Path) -> "Template":
        path = Path(path)
        t = cls(load_image(path), name=path.stem)
        side = path.with_suffix(".json")
        if side.exists():
            d = json.loads(side.read_text())
            t.scale = d.get("scale", 1.0)
            t.anchor = tuple(d["anchor"]) if d.get("anchor") else None
            t.threshold = d.get("threshold")
        return t

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), self.image)
        meta = {"scale": self.scale}
        if self.anchor is not None:
            meta["anchor"] = list(self.anchor)
        if self.threshold is not None:
            meta["threshold"] = self.threshold
        path.with_suffix(".json").write_text(json.dumps(meta))
        return path

    @classmethod
    def coerce(cls, target: "Template | str | Path | np.ndarray") -> "Template":
        if isinstance(target, Template):
            return target
        if isinstance(target, np.ndarray):
            return cls(target)
        return cls.load(target)

    @property
    def size(self) -> tuple[int, int]:
        h, w = self.image.shape[:2]
        return w, h

    @property
    def gray(self) -> np.ndarray:
        if self._gray is None:
            self._gray = cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY) if self.image.ndim == 3 else self.image
        return self._gray


@dataclass(frozen=True)
class Match:
    rect: Rect          # desktop logical coords
    score: float
    click: Point        # where to click (template anchor, mapped to the desktop)

    @property
    def center(self) -> Point:
        return self.rect.center


class NotFound(LookupError):
    def __init__(self, what: str, best: float | None = None, debug_path: Path | None = None, *,
                 frame=None, where=None, threshold: float | None = None, target=None, step: int | None = None):
        self.what, self.best, self.debug_path = what, best, debug_path
        # for the Failure page: what was on screen, where the best guess was, the bar it missed
        self.frame, self.where, self.threshold, self.target, self.step = frame, where, threshold, target, step
        msg = f"{what} not found"
        if best is not None:
            msg += f" (best score {best:.3f})"
        if debug_path is not None:
            msg += f"; debug image: {debug_path}"
        super().__init__(msg)


DEFAULT_THRESHOLD = 0.88


def _score_map(hay: np.ndarray, needle: np.ndarray) -> np.ndarray:
    """Similarity in [0, 1] (1 = identical) for each placement of ``needle`` in ``hay``."""
    if float(needle.std()) < 1.0:
        # A flat template has no variance, so normalised correlation is undefined: use SSD.
        r = cv2.matchTemplate(hay, needle, cv2.TM_SQDIFF_NORMED)
        return 1.0 - r
    r = cv2.matchTemplate(hay, needle, cv2.TM_CCOEFF_NORMED)
    return np.nan_to_num(r, nan=0.0, posinf=0.0, neginf=0.0)


def _scaled(img: np.ndarray, factor: float) -> np.ndarray:
    if abs(factor - 1.0) < 1e-6:
        return img
    h, w = img.shape[:2]
    size = (max(1, int(round(w * factor))), max(1, int(round(h * factor))))
    return cv2.resize(img, size, interpolation=cv2.INTER_AREA if factor < 1 else cv2.INTER_CUBIC)


def find_all(
    frame: Frame,
    target: "Template | str | Path | np.ndarray",
    threshold: float | None = None,
    region: Rect | None = None,
    scales: tuple[float, ...] = (1.0,),
    color: bool = False,
    limit: int = 50,
) -> list[Match]:
    """Every place ``target`` appears in ``frame`` (best first), after non-maximum suppression.

    ``scales`` are extra factors to try on top of the frame/template scale correction, for a
    template captured at a different size (for example ``(0.8, 0.9, 1.0, 1.1, 1.25)``).
    """
    t = Template.coerce(target)
    threshold = threshold if threshold is not None else (t.threshold or DEFAULT_THRESHOLD)
    view = frame.crop(region) if region is not None else frame
    hay = view.image if color else view.gray
    base = t.image if color else t.gray

    candidates: list[tuple[float, float, float, float, float, float]] = []  # score, x, y, w, h, factor
    for extra in scales:
        factor = (view.scale / t.scale) * extra
        needle = _scaled(base, factor)
        nh, nw = needle.shape[:2]
        if nh > hay.shape[0] or nw > hay.shape[1]:
            continue
        scores = _score_map(hay, needle).astype(np.float32)
        # Keep only local peaks (within half a template) so a strong match isn't reported
        # once per neighbouring pixel, and flat areas don't explode the candidate list.
        k = cv2.getStructuringElement(cv2.MORPH_RECT, (max(1, nw // 2) | 1, max(1, nh // 2) | 1))
        peaks = (scores >= threshold) & (scores >= cv2.dilate(scores, k))
        ys, xs = np.nonzero(peaks)
        if len(ys) > 5000:
            top = np.argsort(scores[ys, xs])[-5000:]
            ys, xs = ys[top], xs[top]
        for y, x in zip(ys, xs):
            candidates.append((float(scores[y, x]), float(x), float(y), float(nw), float(nh), factor))

    candidates.sort(key=lambda c: -c[0])
    kept: list[tuple[float, float, float, float, float, float]] = []
    for c in candidates:
        if all(_iou(c, k) < 0.3 for k in kept):
            kept.append(c)
            if len(kept) >= limit:
                break

    out = []
    for score, x, y, w, h, factor in kept:
        ax, ay = t.anchor if t.anchor is not None else (t.size[0] / 2, t.size[1] / 2)
        click = view.to_desktop(x + ax * factor, y + ay * factor)
        out.append(Match(view.rect_to_desktop(x, y, w, h), score, click))
    return out


def best_score(
    frame: Frame,
    target: "Template | str | Path | np.ndarray",
    region: Rect | None = None,
    scales: tuple[float, ...] = (1.0,),
    color: bool = False,
) -> tuple[float, Rect | None]:
    """The best similarity anywhere, matched or not (for diagnostics)."""
    t = Template.coerce(target)
    view = frame.crop(region) if region is not None else frame
    hay = view.image if color else view.gray
    base = t.image if color else t.gray
    best, where = -1.0, None
    for extra in scales:
        needle = _scaled(base, (view.scale / t.scale) * extra)
        nh, nw = needle.shape[:2]
        if nh > hay.shape[0] or nw > hay.shape[1]:
            continue
        _, mx, _, loc = cv2.minMaxLoc(_score_map(hay, needle))
        if mx > best:
            best, where = float(mx), view.rect_to_desktop(loc[0], loc[1], nw, nh)
    return best, where


COARSE_MIN_PIXELS = 600_000   # search areas bigger than this get a half-scale first pass
COARSE_MIN_SIDE = 24          # ...when the (scaled) template is at least this big


def find(frame: Frame, target, threshold: float | None = None, region: Rect | None = None,
         scales: tuple[float, ...] = (1.0,), color: bool = False) -> Match | None:
    """The best match above threshold, or None.

    Big searches run coarse-to-fine: a half-scale pass picks a few candidate spots, then each is
    confirmed at full resolution in a small window around it. That is several times faster on a
    whole desktop and gives the same answer; if the coarse pass finds nothing it falls back to
    the full search, so it never misses what a full search would find.
    """
    t = Template.coerce(target)
    view = frame.crop(region) if region is not None else frame
    hay_px = view.image.shape[0] * view.image.shape[1]
    tw, th = t.size
    side = min(tw, th) * view.scale / t.scale
    if len(scales) == 1 and hay_px > COARSE_MIN_PIXELS and side >= COARSE_MIN_SIDE:
        hit = _coarse_to_fine(view, t, threshold if threshold is not None else (t.threshold or DEFAULT_THRESHOLD),
                              scales[0], color)
        if hit is not None:
            return hit
    hits = find_all(view, t, threshold, None, scales, color, limit=1)
    return hits[0] if hits else None


def _coarse_to_fine(view: Frame, t: Template, threshold: float, extra: float, color: bool) -> Match | None:
    hay = view.image if color else view.gray
    base = t.image if color else t.gray
    factor = (view.scale / t.scale) * extra
    needle = _scaled(base, factor)
    nh, nw = needle.shape[:2]
    if nh > hay.shape[0] or nw > hay.shape[1]:
        return None
    small_hay = cv2.resize(hay, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    small_needle = cv2.resize(needle, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    scores = _score_map(small_hay, small_needle)
    best: tuple[float, int, int] | None = None
    for _ in range(3):  # confirm the top few coarse peaks
        _, mx, _, (cx, cy) = cv2.minMaxLoc(scores)
        if mx < threshold - 0.15:
            break
        x0, y0 = max(0, 2 * cx - 6), max(0, 2 * cy - 6)
        x1, y1 = min(hay.shape[1], 2 * cx + nw + 6), min(hay.shape[0], 2 * cy + nh + 6)
        fine = _score_map(hay[y0:y1, x0:x1], needle)
        _, fmx, _, (fx, fy) = cv2.minMaxLoc(fine)
        if fmx >= threshold and (best is None or fmx > best[0]):
            best = (float(fmx), x0 + fx, y0 + fy)
        sh, sw = small_needle.shape[:2]
        scores[max(0, cy - sh // 2):cy + sh // 2 + 1, max(0, cx - sw // 2):cx + sw // 2 + 1] = -1
    if best is None:
        return None
    score, x, y = best
    ax, ay = t.anchor if t.anchor is not None else (t.size[0] / 2, t.size[1] / 2)
    return Match(view.rect_to_desktop(x, y, nw, nh), score, view.to_desktop(x + ax * factor, y + ay * factor))


def _iou(a, b) -> float:
    ax0, ay0, ax1, ay1 = a[1], a[2], a[1] + a[3], a[2] + a[4]
    bx0, by0, bx1, by1 = b[1], b[2], b[1] + b[3], b[2] + b[4]
    iw, ih = max(0.0, min(ax1, bx1) - max(ax0, bx0)), max(0.0, min(ay1, by1) - max(ay0, by0))
    inter = iw * ih
    union = a[3] * a[4] + b[3] * b[4] - inter
    return inter / union if union > 0 else 0.0


# -- colour ------------------------------------------------------------------------------

def parse_color(c: "str | tuple[int, int, int]") -> tuple[int, int, int]:
    """'#RRGGBB' or (r, g, b)."""
    if isinstance(c, str):
        c = c.strip().lstrip("#")
        if len(c) == 3:                                   # '#d33' = '#dd3333'
            c = "".join(ch * 2 for ch in c)
        return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return tuple(int(v) for v in c)  # type: ignore[return-value]


def color_matches(actual: tuple[int, int, int], expected, tolerance: int = 10) -> bool:
    e = parse_color(expected)
    return all(abs(a - b) <= tolerance for a, b in zip(actual, e))


def find_color(frame: Frame, color, tolerance: int = 10, region: Rect | None = None,
               min_area: int = 1) -> list[Rect]:
    """Bounding boxes (desktop coords) of blobs within ``tolerance`` of ``color``."""
    view = frame.crop(region) if region is not None else frame
    r, g, b = parse_color(color)
    lo = np.array([max(0, b - tolerance), max(0, g - tolerance), max(0, r - tolerance)], np.uint8)
    hi = np.array([min(255, b + tolerance), min(255, g + tolerance), min(255, r + tolerance)], np.uint8)
    mask = cv2.inRange(view.image, lo, hi)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area >= min_area:
            out.append(view.rect_to_desktop(x, y, w, h))
    out.sort(key=lambda rc: -(rc.w * rc.h))
    return out


def annotate(frame: Frame, boxes: list[tuple[Rect, str]], region: Rect | None = None) -> np.ndarray:
    """A copy of the frame with labelled boxes drawn on it, for debug images."""
    img = frame.image.copy()

    def px(r: Rect):
        x0, y0 = frame.to_pixels(Point(r.x, r.y))
        x1, y1 = frame.to_pixels(Point(r.right, r.bottom))
        return (int(x0), int(y0)), (int(x1), int(y1))

    if region is not None:
        a, b = px(region)
        cv2.rectangle(img, a, b, (255, 160, 0), 2)
    for rect, label in boxes:
        a, b = px(rect)
        cv2.rectangle(img, a, b, (0, 0, 255), 2)
        cv2.putText(img, label, (a[0], max(12, a[1] - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 1)
    return img


# -- watching an area: colour share and gauge level (SPEC "Watching an area") -------------------

def colour_mask(image: np.ndarray, colour, tolerance: float = 20) -> np.ndarray:
    """Pixels of a BGR image that look like ``colour``, as a bool mask. Compared in HSV, so
    shading, a hover tint or dark mode still match. ``tolerance`` 0 (strict) to 100 (loose):
    hue within 6 + 0.6*tolerance degrees for colours; for greys, white and black, brightness within
    1.3*tolerance (of 255) and little saturation."""
    r, g, b = parse_color(colour)
    th, ts, tv = cv2.cvtColor(np.uint8([[[b, g, r]]]), cv2.COLOR_BGR2HSV)[0, 0].astype(int)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    h, s, v = (hsv[..., i].astype(np.int16) for i in range(3))
    t = max(0.0, min(100.0, float(tolerance)))
    if ts < 50 or tv < 40:                                  # grey, white or black: brightness decides
        return (s < 50 + t) & (np.abs(v - tv) <= 1.3 * t)
    dh = np.abs(h - th)
    dh = np.minimum(dh, 180 - dh)                           # hue wraps (OpenCV hue is 0..179)
    return (dh <= (6 + 0.6 * t) / 2) & (s >= max(40, ts * 0.35)) & (v >= max(40, tv * 0.35))


def colour_share(frame: Frame, box: Rect, colour, tolerance: float = 20) -> float:
    """Share (0..1) of the box's pixels that look like ``colour``."""
    view = frame.crop(box)
    if view.image.size == 0:
        return 0.0
    return float(colour_mask(view.image, colour, tolerance).mean())


GAUGE_DIRECTIONS = ("right", "left", "up", "down")      # the way the bar grows as it fills


def gauge_level(frame: Frame, box: Rect, fill, direction: str = "right", tolerance: float = 20) -> float:
    """How full a straight bar is, 0..1. ``box`` is the whole bar (empty part included); ``fill``
    the filled part's colour; ``direction`` the way it grows ("right": fills from the left).
    A column (row, for up/down) counts as filled when 40% of it matches; the level is where the
    filled run from the start edge ends, bridging gaps up to 5% of the bar (at least 3 px), so a
    label drawn over the bar doesn't cut it short and a stray mark further on doesn't stretch it."""
    if direction not in GAUGE_DIRECTIONS:
        raise ValueError(f"direction must be one of {GAUGE_DIRECTIONS}, not {direction!r}")
    view = frame.crop(box)
    m = colour_mask(view.image, fill, tolerance)
    if m.size == 0:
        return 0.0
    if direction in ("up", "down"):
        m = m.T                                            # rows become columns
    cols = m.mean(axis=0) >= 0.4
    if direction in ("left", "up"):                        # start edge is on the right / bottom
        cols = cols[::-1]
    gap_max, end, gap = max(3, round(0.05 * len(cols))), 0, 0
    for i, on in enumerate(cols):
        if on:
            end, gap = i + 1, 0
        else:
            gap += 1
            if gap > gap_max:
                break
    return end / len(cols)
