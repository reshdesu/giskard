"""Where the service listens, and the shared secret that guards it.

Linux: a Unix socket in a 0700 folder under $XDG_RUNTIME_DIR, socket mode 0600.
Windows: a named pipe (the default DACL gives access to the current user, SYSTEM and admins).
Both: multiprocessing's HMAC handshake with a random key kept in a file only the user can read,
so another local user can't drive the screen even if they reach the endpoint.
"""

from __future__ import annotations

import getpass
import hashlib
import os
import secrets
import sys
import tempfile
from pathlib import Path


def _runtime_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "giskard"
    else:
        base = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()) / f"giskard-{os.getuid()}"
    base.mkdir(parents=True, exist_ok=True)
    if sys.platform != "win32":
        os.chmod(base, 0o700)
    return base


def endpoint(name: str = "service") -> tuple[str, str]:
    """(address, family) for multiprocessing.connection. GISKARD_RUNTIME_DIR overrides (tests)."""
    if sys.platform == "win32":
        user = hashlib.sha256(getpass.getuser().encode()).hexdigest()[:12]
        tag = os.environ.get("GISKARD_PIPE_TAG", "")
        return rf"\\.\pipe\giskard-{user}-{name}{tag}", "AF_PIPE"
    d = Path(os.environ["GISKARD_RUNTIME_DIR"]) if os.environ.get("GISKARD_RUNTIME_DIR") else _runtime_dir()
    return str(d / f"{name}.sock"), "AF_UNIX"


def key_file() -> Path:
    d = Path(os.environ["GISKARD_RUNTIME_DIR"]) if os.environ.get("GISKARD_RUNTIME_DIR") else _runtime_dir()
    return d / "service.key"


def authkey(create: bool = False) -> bytes:
    f = key_file()
    if f.exists() and not create:
        return f.read_bytes()
    if not create:
        raise FileNotFoundError(f)
    key = secrets.token_bytes(32)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(key)
    return key
