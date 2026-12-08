"""Small native helpers, built on first use with the system C compiler.

``pw_cursor`` reads the pointer position from a ScreenCast stream's cursor metadata (GStreamer's
pipewiresrc drops it). It needs ``libpipewire-0.3-dev`` and ``cc`` at build time only.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Callable

SRC = Path(__file__).with_name("pw_cursor.c")


class NativeBuildError(RuntimeError):
    pass


def cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "giskard"


def build_pw_cursor(out_dir: Path | None = None) -> Path:
    """Compile pw_cursor once per source version; returns the binary's path."""
    digest = hashlib.sha256(SRC.read_bytes()).hexdigest()[:12]
    out = (out_dir or cache_dir()) / f"pw_cursor-{digest}"
    if out.exists():
        return out
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not cc or not shutil.which("pkg-config"):
        raise NativeBuildError("building pw_cursor needs a C compiler and pkg-config")
    flags = subprocess.run(["pkg-config", "--cflags", "--libs", "libpipewire-0.3"],
                           capture_output=True, text=True)
    if flags.returncode != 0:
        raise NativeBuildError("libpipewire-0.3-dev is not installed (needed to build pw_cursor)")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    r = subprocess.run([cc, "-O2", str(SRC), *flags.stdout.split(), "-o", str(tmp)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise NativeBuildError(f"pw_cursor didn't build:\n{r.stderr.strip()}")
    tmp.replace(out)
    return out


def parse_line(line: str) -> tuple[int, int] | None | str:
    """'12 34' -> (12, 34); 'hidden' -> None; anything else -> 'ignore'."""
    s = line.strip()
    if s == "hidden":
        return None
    parts = s.split()
    if len(parts) == 2 and all(p.lstrip("-").isdigit() for p in parts):
        return int(parts[0]), int(parts[1])
    return "ignore"


class CursorReader:
    """Runs pw_cursor on one stream; calls ``on_move((x, y) | None)`` with stream-pixel positions
    (None when the cursor leaves this stream). ``fd`` is handed over and closed here."""

    def __init__(self, fd: int, node: int, on_move: Callable[[tuple[int, int] | None], None],
                 binary: Path | None = None):
        self.binary = binary or build_pw_cursor()
        self.on_move = on_move
        self.proc = subprocess.Popen([str(self.binary), str(fd), str(node)], pass_fds=(fd,),
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        os.close(fd)
        self.stderr: list[str] = []
        self._threads = [threading.Thread(target=self._read_out, daemon=True),
                         threading.Thread(target=self._read_err, daemon=True)]
        for t in self._threads:
            t.start()

    def _read_out(self) -> None:
        for line in self.proc.stdout:
            pos = parse_line(line)
            if pos != "ignore":
                self.on_move(pos)

    def _read_err(self) -> None:
        for line in self.proc.stderr:
            self.stderr.append(line.rstrip())

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
