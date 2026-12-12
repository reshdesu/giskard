"""Missed-screen check: screens the person didn't share in GNOME's dialog are named."""
from jander.geometry import Rect
from jander.screens import missed, parse_state


def _mon(conn, w, h):
    return ((conn, "v", "p", "s"), [("m", w, h, 60.0, 1.0, [1.0], {"is-current": True})], {})


def _lm(x, y, scale, transform, conn):
    return (x, y, scale, transform, False, [(conn, "v", "p", "s")], {})


def test_parse_state_two_screens_logical_scale_and_rotation():
    state = (1, [_mon("DP-3", 3840, 2160), _mon("HDMI-1", 1920, 1080)],
             [_lm(0, 0, 2.0, 0, "DP-3"), _lm(1920, 0, 1.0, 1, "HDMI-1")], {"layout-mode": 1})
    assert parse_state(state) == [("DP-3", Rect(0, 0, 1920, 1080)), ("HDMI-1", Rect(1920, 0, 1080, 1920))]


def test_physical_layout_keeps_buffer_size():
    state = (1, [_mon("eDP-1", 2880, 1800)], [_lm(0, 0, 2.0, 0, "eDP-1")], {"layout-mode": 2})
    assert parse_state(state) == [("eDP-1", Rect(0, 0, 2880, 1800))]


def test_one_of_two_shared_names_the_other():
    screens = [("DP-3", Rect(1920, 0, 1920, 1080)), ("HDMI-1", Rect(0, 0, 1920, 1080))]
    assert missed([Rect(1920, 0, 1920, 1080)], screens) == ["HDMI-1"]
    assert missed([Rect(0, 0, 1920, 1080), Rect(1920, 0, 1920, 1080)], screens) == []
    assert missed([Rect(1921, 1, 1919, 1080)], screens) == ["HDMI-1"]    # within 2 px counts


def test_unknown_desktop_misses_nothing():
    assert missed([Rect(0, 0, 10, 10)], []) == []
