"""Backends: capture + input per platform. ``open_backend("auto")`` picks one."""

from __future__ import annotations

import os
import sys

from .base import Backend
from .fake import FakeBackend

__all__ = ["Backend", "FakeBackend", "open_backend"]


def open_backend(kind: str = "auto", **kwargs) -> Backend:
    """``auto`` | ``portal`` | ``portal+uinput`` | ``windows`` | ``fake``."""
    kind = kind or "auto"
    if kind == "auto":
        if sys.platform == "win32":
            kind = "windows"
        elif sys.platform.startswith("linux"):
            if os.environ.get("XDG_SESSION_TYPE") != "wayland":
                raise RuntimeError("only Wayland sessions are supported on Linux for now")
            kind = "portal"
        else:
            raise RuntimeError(f"no backend for {sys.platform} yet")
    if kind == "portal":
        from .portal import PortalBackend
        return PortalBackend(**kwargs)
    if kind == "portal+uinput":
        from .portal import PortalBackend
        from .uinput import Combined
        return Combined(PortalBackend(**kwargs))
    if kind == "windows":
        from .windows import WindowsBackend
        return WindowsBackend()
    if kind == "fake":
        return FakeBackend(**kwargs)
    raise ValueError(f"unknown backend {kind!r}")
