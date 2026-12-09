"""Every board that shows the tray owl uses the selected owl state family (assets/tray), not an
older drawing: re-running design/mockups/family_pass.py must change nothing, and no board outside
rejected/ may keep the old tray badges (a red dot or a round "!" beside the owl) or the dropped
"Watching" state."""
import re

import pytest
import subprocess
import sys
from pathlib import Path

MOCKUPS = Path(__file__).resolve().parents[1] / "design" / "mockups"
BOARDS = ("Main.dc.html", "Recorder.dc.html")


@pytest.mark.skipif(sys.platform == "win32", reason="boards are checked out with CRLF on Windows; Linux CI checks them")
def test_family_pass_is_already_applied():
    before = {b: (MOCKUPS / b).read_bytes() for b in BOARDS}
    try:
        subprocess.run([sys.executable, str(MOCKUPS / "family_pass.py")], check=True, capture_output=True)
        after = {b: (MOCKUPS / b).read_bytes() for b in BOARDS}
    finally:
        for b, data in before.items():
            (MOCKUPS / b).write_bytes(data)
    stale = [b for b in BOARDS if before[b] != after[b]]
    assert not stale, f"boards not using the selected owl family (run family_pass.py): {stale}"


def test_no_old_tray_badges():
    old = re.compile(r"border-radius: 50%; background: #EA494F|>Watching<|right: -4px; bottom: -3px; width: 9px")
    bad = [p.name for p in MOCKUPS.glob("*.dc.html") if old.search(p.read_text(encoding="utf-8"))]
    assert not bad, f"old tray owl badges on: {bad}"
