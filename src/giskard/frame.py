"""A captured image plus where it sits on the desktop."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .geometry import Monitor, Point, Rect


@dataclass
class Frame:
    """A BGR uint8 image covering ``rect`` (desktop logical pixels).

    ``scale`` is buffer pixels per logical pixel: 1.0 normally, 1.25 / 1.5 / 2.0 when the
    capture comes from a scaled monitor at native resolution.
    """

    image: np.ndarray
    rect: Rect
    scale: float = 1.0
    monitors: list[Monitor] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.image.ndim == 2:
            self.image = cv2.cvtColor(self.image, cv2.COLOR_GRAY2BGR)
        elif self.image.shape[2] == 4:
            self.image = cv2.cvtColor(self.image, cv2.COLOR_BGRA2BGR)

    @classmethod
    def from_image(cls, image: np.ndarray, origin: tuple[float, float] = (0, 0), scale: float = 1.0) -> "Frame":
        h, w = image.shape[:2]
        return cls(image, Rect(origin[0], origin[1], w / scale, h / scale), scale)

    # -- coordinates -------------------------------------------------------------------
    def to_desktop(self, px: float, py: float) -> Point:
        return Point(self.rect.x + px / self.scale, self.rect.y + py / self.scale)

    def to_pixels(self, p: Point) -> tuple[float, float]:
        return (p.x - self.rect.x) * self.scale, (p.y - self.rect.y) * self.scale

    def rect_to_desktop(self, px: float, py: float, pw: float, ph: float) -> Rect:
        o = self.to_desktop(px, py)
        return Rect(o.x, o.y, pw / self.scale, ph / self.scale)

    # -- views -------------------------------------------------------------------------
    def crop(self, region: Rect) -> "Frame":
        """A sub-frame for ``region`` (desktop coords), clipped to this frame."""
        r = region.intersect(self.rect)
        if r is None:
            raise ValueError(f"region {region} is outside the frame {self.rect}")
        x0, y0 = self.to_pixels(Point(r.x, r.y))
        x1, y1 = self.to_pixels(Point(r.right, r.bottom))
        x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
        sub = self.image[y0:y1, x0:x1].copy()
        return Frame(sub, self.rect_to_desktop(x0, y0, x1 - x0, y1 - y0), self.scale, self.monitors)

    def pixel(self, p: Point) -> tuple[int, int, int]:
        """RGB colour at a desktop point."""
        px, py = self.to_pixels(p)
        b, g, r = self.image[int(py), int(px)]
        return int(r), int(g), int(b)

    @property
    def gray(self) -> np.ndarray:
        return cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY)

    # -- files -------------------------------------------------------------------------
    def save(self, path: str | Path, meta: bool = True) -> Path:
        """Write a PNG, plus ``<name>.json`` with its desktop position when ``meta``."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(path), self.image):
            raise OSError(f"could not write {path}")
        if meta:
            path.with_suffix(".json").write_text(json.dumps({
                "rect": [self.rect.x, self.rect.y, self.rect.w, self.rect.h],
                "scale": self.scale,
                "monitors": [{"name": m.name, "rect": [m.rect.x, m.rect.y, m.rect.w, m.rect.h],
                              "scale": m.scale} for m in self.monitors],
            }, indent=1))
        return path

    @classmethod
    def load(cls, path: str | Path) -> "Frame":
        """Read a PNG; uses the ``.json`` sidecar for its desktop position when present."""
        path = Path(path)
        image = load_image(path)
        side = path.with_suffix(".json")
        if side.exists():
            d = json.loads(side.read_text())
            mons = [Monitor(m["name"], Rect(*m["rect"]), m.get("scale", 1.0)) for m in d.get("monitors", [])]
            return cls(image, Rect(*d["rect"]), d.get("scale", 1.0), mons)
        return cls.from_image(image)


def load_image(path: str | Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(f"could not read image {path}")
    return image


def compose(parts: list[tuple[Monitor, np.ndarray]]) -> Frame:
    """Stitch per-monitor buffers into one desktop frame.

    When every monitor shares a scale the frame keeps it (native pixels). With mixed scales
    every part is resized to logical pixels (scale 1.0) so one image can hold them all.
    """
    monitors = [m for m, _ in parts]
    scales = {m.scale for m in monitors}
    scale = scales.pop() if len(scales) == 1 else 1.0
    bounds = monitors[0].rect
    for m in monitors[1:]:
        bounds = bounds.union(m.rect)
    canvas = np.zeros((int(round(bounds.h * scale)), int(round(bounds.w * scale)), 3), np.uint8)
    for m, img in parts:
        if img.ndim == 3 and img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        tw, th = int(round(m.rect.w * scale)), int(round(m.rect.h * scale))
        if img.shape[1] != tw or img.shape[0] != th:
            img = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)
        x0, y0 = int(round((m.rect.x - bounds.x) * scale)), int(round((m.rect.y - bounds.y) * scale))
        canvas[y0:y0 + th, x0:x0 + tw] = img
    return Frame(canvas, bounds, scale, monitors)
