"""No extras: everything the app can show (widgets, tooltips, menus, tab states and hover) must
be on a mockup board, by its data-ui name. A missing mockup fails here, so an unmocked tooltip
or menu can't slip in again (person's rule, 2026-12-08). Run before reporting any UI as done."""
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def board_names() -> set[str]:
    names = set()
    for b in (ROOT / "design" / "mockups").glob("*.dc.html"):      # rejected/ boards don't count
        names |= set(re.findall(r'data-ui="([^"{}]+)"', b.read_text(encoding="utf-8")))
    return names


def test_ui_shows_nothing_the_mockups_dont():
    pytest.importorskip("PySide6")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from giskard.ui.app import build, inventory
    app, ui = build(poll=False)
    extras = [n for n in inventory(app, ui) if n not in board_names()]
    assert not extras, f"in the app but on no mockup board (mock it up first): {extras}"
