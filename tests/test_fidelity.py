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


def test_theme_tweak_covers_its_options(tmp_path):
    tweak = '{"theme":{"editor":"enum","options":["light","dark","light-hc","dark-hc"]}}'
    (tmp_path / "t.html").write_text(f'<div data-theme="{{{{t.name}}}}"><b data-ui="x"></b></div><script data-props=\'{tweak}\'></script>')
    assert gaps(tmp_path / "t.html") == []


SCREENS = ["EdgePanel", "FirstRun", "Scripts", "Recorder", "Failure", "Labeler"]


def test_every_screen_board_can_be_scored_in_all_themes():
    for name in SCREENS:
        assert gaps(BOARDS / f"{name}.dc.html") == [], name


def test_report_on_real_boards():
    # not a gate yet (no screen is scored until Phase 3); prints what each board still lacks
    for b in sorted(BOARDS.glob("*.dc.html")):
        print(b.name, gaps(b) or "ready to score")
