"""Points, rectangles and monitors in desktop logical pixels.

Everything above the backend layer speaks one coordinate space: the desktop layout the
compositor reports, in logical pixels (for example HDMI-1 at 0,0 and DP-3 at 1920,0). Frames
know how their buffer pixels map onto that space, so a match found in a frame converts back
exactly even under fractional scaling.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def __add__(self, other: "Point | tuple[float, float]") -> "Point":
        ox, oy = other if isinstance(other, tuple) else (other.x, other.y)
        return Point(self.x + ox, self.y + oy)

    def rounded(self) -> tuple[int, int]:
        return round(self.x), round(self.y)


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def center(self) -> Point:
        return Point(self.x + self.w / 2, self.y + self.h / 2)

    def contains(self, p: Point) -> bool:
        return self.x <= p.x < self.right and self.y <= p.y < self.bottom

    def intersect(self, other: "Rect") -> "Rect | None":
        x0, y0 = max(self.x, other.x), max(self.y, other.y)
        x1, y1 = min(self.right, other.right), min(self.bottom, other.bottom)
        if x1 <= x0 or y1 <= y0:
            return None
        return Rect(x0, y0, x1 - x0, y1 - y0)

    def union(self, other: "Rect") -> "Rect":
        x0, y0 = min(self.x, other.x), min(self.y, other.y)
        x1, y1 = max(self.right, other.right), max(self.bottom, other.bottom)
        return Rect(x0, y0, x1 - x0, y1 - y0)

    def expand(self, margin: float) -> "Rect":
        return Rect(self.x - margin, self.y - margin, self.w + 2 * margin, self.h + 2 * margin)

    @classmethod
    def around(cls, p: Point, w: float, h: float) -> "Rect":
        return cls(p.x - w / 2, p.y - h / 2, w, h)

    @classmethod
    def parse(cls, value: "Rect | tuple | list | str | None") -> "Rect | None":
        """Accept a Rect, (x, y, w, h) or 'x,y,w,h'."""
        if value is None or isinstance(value, Rect):
            return value
        if isinstance(value, str):
            value = [float(v) for v in value.split(",")]
        x, y, w, h = value
        return cls(float(x), float(y), float(w), float(h))


@dataclass(frozen=True)
class Monitor:
    """One output: its rectangle in desktop logical pixels and its backend handle.

    ``handle`` is backend-specific (a PipeWire node id for the portal backend, a monitor index
    for Windows). ``scale`` is buffer pixels per logical pixel for frames captured from it.
    """

    name: str
    rect: Rect
    scale: float = 1.0
    handle: object = None


def desktop_bounds(monitors: list[Monitor]) -> Rect:
    if not monitors:
        raise ValueError("no monitors")
    r = monitors[0].rect
    for m in monitors[1:]:
        r = r.union(m.rect)
    return r


def monitor_at(monitors: list[Monitor], p: Point) -> Monitor | None:
    for m in monitors:
        if m.rect.contains(p):
            return m
    return None


def clamp_to_desktop(monitors: list[Monitor], p: Point) -> Point:
    """Move a point that falls in a gap between monitors onto the nearest monitor."""
    if monitor_at(monitors, p):
        return p
    best, best_d = p, float("inf")
    for m in monitors:
        cx = min(max(p.x, m.rect.x), m.rect.right - 1)
        cy = min(max(p.y, m.rect.y), m.rect.bottom - 1)
        d = (cx - p.x) ** 2 + (cy - p.y) ** 2
        if d < best_d:
            best, best_d = Point(cx, cy), d
    return best
