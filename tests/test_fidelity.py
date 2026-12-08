from pathlib import Path

from giskard.ui.fidelity import THEMES, gaps

BOARDS = Path(__file__).resolve().parents[1] / "design" / "mockups"


def test_missing_theme_fails(tmp_path):
    full = "".join(f'<div data-theme="{t}"><b data-ui="x"></b></div>' for t in THEMES)
    (tmp_path / "a.html").write_text(full)
    assert gaps(tmp_path / "a.html") == []
    (tmp_path / "b.html").write_text('<div data-theme="dark"><b data-ui="x"></b></div>')
    assert gaps(tmp_path / "b.html") == ["no light frame", "no light-hc frame", "no dark-hc frame"]
    (tmp_path / "c.html").write_text("".join(f'<div data-theme="{t}"></div>' for t in THEMES))
    assert gaps(tmp_path / "c.html") == ["no data-ui regions"]


def test_report_on_real_boards():
    # not a gate yet (no screen is scored until Phase 3); prints what each board still lacks
    for b in sorted(BOARDS.glob("*.dc.html")):
        print(b.name, gaps(b) or "ready to score")
