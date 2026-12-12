"""Fidelity gate, part 1: can a screen be scored at all? (docs/SPEC.md "UI fidelity score")

A screen is scored per theme against its mockup board. A board with no frame for a theme or no
``data-ui`` regions leaves nothing to compare, so that screen fails fidelity for that theme
(rule from the person, 2026-12-08). A board covers a theme with a frame marked
``data-theme="dark"``, or with a templated ``data-theme="{{...}}"`` root plus a ``theme`` tweak
whose options list the themes (the scorer renders the board once per option)."""

from __future__ import annotations

import json
import re
from pathlib import Path

THEMES = ("light", "dark", "light-hc", "dark-hc")


def coverage(html: str) -> dict:
    themes = set(re.findall(r'data-theme="([a-z-]+)"', html))
    if re.search(r'data-theme="\{\{[^"]+\}\}"', html):
        m = re.search(r"data-props='([^']*)'", html)
        if m:
            tweak = json.loads(m.group(1)).get("theme", {})
            themes |= set(tweak.get("options", []))
    regions = sorted(set(re.findall(r'data-ui="([^"]+)"', html)))
    return {"themes": {t: t in themes for t in THEMES}, "regions": regions}


def gaps(board: Path | str) -> list[str]:
    """Reasons the screen fails before any pixels are compared; empty means it can be scored."""
    cov = coverage(Path(board).read_text(encoding="utf-8"))
    out = [f"no {t} frame" for t, ok in cov["themes"].items() if not ok]
    if not cov["regions"]:
        out.append("no data-ui regions")
    return out
