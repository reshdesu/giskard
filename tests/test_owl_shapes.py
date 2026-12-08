"""Every owl (logo, app icons, tray icons, every mockup board) uses the same body, eyes and beak
from giskard.ui.drawing, so sizes and ratios never drift (person's rule, 2026-12-08)."""
import re
from pathlib import Path

import pytest

from giskard.ui import drawing as D

ROOT = Path(__file__).resolve().parents[1]
EXPLORATIONS = {"EyeSize.dc.html"}   # deliberately different, for the person to compare
FILES = sorted([*ROOT.glob("assets/**/*.svg"),
                *(p for p in ROOT.glob("design/mockups/*.dc.html") if p.name not in EXPLORATIONS)])


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_one_owl(path):
    s = path.read_text(encoding="utf-8")
    for d in re.findall(r'd="(M20\.5 14[^"]*)"', s):
        assert d == D.OWL_BODY
    for d in re.findall(r'd="(M6\d[^"]*L60[^"]*)"', s):
        assert d == D.BEAK
    for cx, r in re.findall(r'<circle cx="([\d.]+)" cy="53" r="([\d.]+)" fill="black"', s):
        assert (float(cx), 53) in D.EYES and float(r) == D.EYE_R
    for d in re.findall(r'd="(M[\d.]+ 51 Q48\.7[^"]*)"', s):
        assert d == D.CLOSED_EYES


def test_closed_eyes_as_wide_as_open_eyes():
    for (x, _), seg in zip(D.EYES, D.CLOSED_EYES.split(" M")):
        nums = [float(n) for n in re.findall(r"[\d.]+", seg)]
        assert nums[0] == pytest.approx(x - D.EYE_R) and nums[4] == pytest.approx(x + D.EYE_R)
