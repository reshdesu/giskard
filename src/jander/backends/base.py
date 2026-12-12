"""The thin layer every platform implements: capture frames, send input."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod

from .. import keys as K
from ..frame import Frame
from ..geometry import Monitor, Point, Rect

BUTTONS = ("left", "right", "middle")


class Backend(ABC):
    """Capture and input in desktop logical pixels.

    Subclasses implement the abstract methods. ``key`` takes normalised key names (see
    ``jander.keys``); ``type_text`` has a US-layout default that backends with keysym support
    override.
    """

    name = "base"
    pointer_is_real = False   # True when pointer() follows the person's real mouse (not just our moves)

    @abstractmethod
    def monitors(self) -> list[Monitor]: ...

    @abstractmethod
    def grab(self, region: Rect | None = None) -> Frame:
        """A fresh frame of the whole desktop, or of ``region`` (desktop coords)."""

    @abstractmethod
    def move(self, p: Point) -> None:
        """Put the pointer exactly at ``p`` (absolute, no acceleration)."""

    @abstractmethod
    def button(self, button: str, down: bool) -> None: ...

    @abstractmethod
    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        """Wheel clicks; positive dy scrolls down, positive dx scrolls right."""

    @abstractmethod
    def key(self, name: str, down: bool) -> None: ...

    def type_text(self, text: str, interval: float = 0.0) -> None:
        for ch in K.normalize_text(text):
            mapped = K.char_to_us_key(ch)
            if mapped is None:
                raise ValueError(f"{self.name} backend can't type {ch!r} (US layout only)")
            name, shift = mapped
            if shift:
                self.key("shift", True)
            self.key(name, True)
            self.key(name, False)
            if shift:
                self.key("shift", False)
            if interval:
                time.sleep(interval)

    def launch(self, command: str | list[str]) -> int:
        """Start an app (a ``launch`` step). Private desktops start it inside themselves."""
        import shlex
        import subprocess
        import sys
        argv = command if isinstance(command, list) else (command if sys.platform == "win32" else shlex.split(command))
        kw = {"creationflags": 0x00000008} if sys.platform == "win32" else {"start_new_session": True}  # DETACHED
        return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, **kw).pid

    def pointer(self) -> Point | None:
        """Last known pointer position, if the backend knows it."""
        return None

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
