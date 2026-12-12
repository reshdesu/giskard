"""Giskard: desktop automation that can see the screen."""

from .actions import Bot
from .frame import Frame
from .geometry import Monitor, Point, Rect
from .script import Script, Step
from .vision import Match, NotFound, Template, find, find_all

try:
    from ._version import __version__  # written from the git tag at install/build time
except ImportError:  # running from a plain source tree
    __version__ = "0.0.0"

__all__ = ["Bot", "Frame", "Match", "Monitor", "NotFound", "Point", "Rect", "Script", "Step",
           "Template", "find", "find_all"]
