"""Fidelity gate, part 3: the parts with no regions to measure (edge tab, drag strip and hint, private
desktop setup cards, Desktops row) by pixels, and the tray menu by its rows and words
(tools/fidelity/pixels.py). The pixel score is stricter than the region score: Chromium and Qt
anti-alias text and the 20 px tab differently, so identical-looking parts land in the 80s. This gate
is a floor against regressions (75); the table in docs/SPEC.md has the real numbers."""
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
    monkeypatch.setenv("HOME", str(tmp_path))
    sys.path.insert(0, str(ROOT / "tools" / "fidelity"))
    from pixels import run, table
    rows = run(["light", "dark"], tmp_path)
    low = [r for r in rows if r["score"] < (100 if r["size"] is None else 75)]
    assert not low, table(low)
