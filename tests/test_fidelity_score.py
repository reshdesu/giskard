"""Fidelity gate, part 2: every built window page scores 90 or more against its board, in light and dark,
on the GNOME and Windows frames (tools/fidelity/score.py). Needs node + Playwright's Chromium to draw
the boards; skipped where they're missing."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _playwright() -> bool:
    if not shutil.which("node"):
        return False
    r = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True)
    return r.returncode == 0


@pytest.mark.skipif(not _playwright(), reason="needs node + playwright to draw the boards")
def test_window_pages_match_their_boards(tmp_path):
    pytest.importorskip("PySide6")
    sys.path.insert(0, str(ROOT / "tools" / "fidelity"))
    from score import run, table
    rows = run(["light", "dark"], tmp_path)
    low = [r for r in rows if r["score"] < 90]
    assert not low, table(low)
