"""Fidelity gate, part 3: the parts with no regions to measure (edge tab, drag strip and hint, private
desktop setup cards, New desktop dialog, Desktops row) by pixels, in all four themes, 90 or more; the
tray menu (drawn by the system) by its rows and words, 100 (tools/fidelity/pixels.py)."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _playwright() -> bool:
    if not shutil.which("node"):
        return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, check=False).returncode == 0


@pytest.mark.skipif(not _playwright(), reason="needs node + playwright to draw the boards")
def test_painted_parts_match_their_boards(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    import os
    # Playwright finds its browsers under HOME; keep the real place before HOME moves to tmp_path
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH",
                       os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or str(Path.home() / ".cache" / "ms-playwright"))
    monkeypatch.setenv("HOME", str(tmp_path))
    sys.path.insert(0, str(ROOT / "tools" / "fidelity"))
    from pixels import run, table
    rows = run(["light", "dark", "light-hc", "dark-hc"], tmp_path)
    low = [r for r in rows if r["score"] < (100 if r["size"] is None else 90)]
    assert not low, table(low)
