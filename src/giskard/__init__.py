"""Giskard: desktop automation that can see the screen."""

from .actions import Bot
from .frame import Frame
from .geometry import Monitor, Point, Rect
from .script import Script, Step
from .vision import Match, NotFound, Template, find, find_all

__version__ = "0.1.0"
__all__ = ["Bot", "Frame", "Match", "Monitor", "NotFound", "Point", "Rect", "Script", "Step",
           "Template", "find", "find_all"]
