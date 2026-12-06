import cv2
import numpy as np
import pytest

from conftest import make_screen
from giskard import Bot, Frame, NotFound, Point, Rect, Script, Template, find, find_all
from giskard import keys as K
from giskard.backends import FakeBackend
from giskard.frame import compose
from giskard.geometry import Monitor, clamp_to_desktop
from giskard.record import StepBuilder
from giskard.vision import best_score, find_color


# -- geometry / frames ---------------------------------------------------------------------

def test_rect_ops():
    a, b = Rect(0, 0, 10, 10), Rect(5, 5, 10, 10)
    assert a.intersect(b) == Rect(5, 5, 5, 5)
    assert a.union(b) == Rect(0, 0, 15, 15)
    assert Rect(0, 0, 10, 10).intersect(Rect(20, 20, 1, 1)) is None
    assert Rect.parse("1,2,3,4") == Rect(1, 2, 3, 4)


def test_clamp_into_monitor_gap():
    mons = [Monitor("a", Rect(0, 0, 100, 100)), Monitor("b", Rect(100, 50, 100, 100))]
    assert clamp_to_desktop(mons, Point(150, 10)) == Point(150, 50)
    assert clamp_to_desktop(mons, Point(50, 50)) == Point(50, 50)


def test_scaled_frame_maps_back_to_logical():
    img = np.zeros((200, 400, 3), np.uint8)
    f = Frame.from_image(img, origin=(1920, 0), scale=2.0)
    assert f.rect == Rect(1920, 0, 200, 100)
    assert f.to_desktop(100, 50) == Point(1970, 25)
    sub = f.crop(Rect(1950, 10, 20, 20))
    assert sub.image.shape[:2] == (40, 40)
    assert sub.rect == Rect(1950, 10, 20, 20)


def test_compose_mixed_scales_goes_logical():
    a = Monitor("left", Rect(0, 0, 100, 50), 1.0)
    b = Monitor("right", Rect(100, 0, 100, 50), 2.0)
    f = compose([(a, np.full((50, 100, 3), 10, np.uint8)), (b, np.full((100, 200, 3), 200, np.uint8))])
    assert f.scale == 1.0 and f.image.shape[:2] == (50, 200)
    assert f.pixel(Point(150, 25)) == (200, 200, 200)


def test_frame_save_load_keeps_position(tmp_path):
    f = Frame.from_image(np.zeros((10, 20, 3), np.uint8), origin=(1920, 0))
    f.save(tmp_path / "s.png")
    g = Frame.load(tmp_path / "s.png")
    assert g.rect == f.rect


# -- vision --------------------------------------------------------------------------------

def test_find_button(screen, save_button):
    m = find(screen, save_button)
    assert m is not None and m.score > 0.99
    assert m.rect == Rect(700, 540, 91, 37)
    assert m.click.rounded() == (746, 558)


def test_find_all_and_region():
    f = Frame.from_image(make_screen(popup=False, closes=3))
    cross = f.image[92:109, 872:889].copy()
    hits = find_all(f, cross, threshold=0.9)
    assert len(hits) == 3
    only = find_all(f, cross, threshold=0.9, region=Rect(800, 50, 200, 100))
    assert len(only) == 1 and only[0].center.rounded() == (880, 100)


def test_not_found_and_best_score(screen):
    other = np.zeros((30, 30, 3), np.uint8)
    cv2.circle(other, (15, 15), 10, (0, 0, 255), -1)
    assert find(screen, other) is None
    score, where = best_score(screen, other)
    assert score < 0.88 and where is not None


def test_flat_template_does_not_explode():
    f = Frame.from_image(np.full((300, 300, 3), 255, np.uint8))
    hits = find_all(f, np.full((10, 10, 3), 255, np.uint8), threshold=0.99)
    assert 0 < len(hits) <= 50


def test_template_from_other_scale(save_button):
    """A template captured at 100% still matches a 200% frame."""
    big = cv2.resize(make_screen(), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    f = Frame.from_image(big, scale=2.0)
    m = find(f, Template(save_button, scale=1.0), threshold=0.8)
    assert m is not None
    assert abs(m.click.x - 745.5) < 2 and abs(m.click.y - 558.5) < 2


def test_anchor_offsets_click(screen, save_button):
    m = find(screen, Template(save_button, anchor=(5, 5)))
    assert m.click == Point(705, 545)


def test_find_color(screen):
    boxes = find_color(screen, "#2F6FB0", tolerance=3)
    assert boxes and boxes[0].w >= 90


def test_template_roundtrip(tmp_path, save_button):
    Template(save_button, anchor=(3, 4), scale=1.25, threshold=0.8).save(tmp_path / "t.png")
    t = Template.load(tmp_path / "t.png")
    assert t.anchor == (3, 4) and t.scale == 1.25 and t.threshold == 0.8


# -- keys ----------------------------------------------------------------------------------

def test_keys():
    assert K.parse_combo("Ctrl+Shift+S") == ["ctrl", "shift", "s"]
    assert K.parse_combo("win+plus") == ["super", "equal"]
    assert K.char_to_us_key("A") == ("a", True)
    assert K.char_to_us_key("?") == ("slash", True)
    assert K.char_to_keysym("é") == 0xE9 and K.char_to_keysym("€") == 0x010020AC
    assert K.evdev_code("enter") == 28 and K.vk_code("a") == 0x41


# -- Bot -----------------------------------------------------------------------------------

def make_bot(frames, clock, **kw):
    be = FakeBackend(frames)
    return be, Bot(be, sleep=clock.sleep, clock=clock, debug_dir=None, **kw)


def test_click_template(screen, save_button, clock):
    be, bot = make_bot([screen], clock)
    p = bot.click(save_button)
    assert p.rounded() == (746, 558)
    assert be.clicks() == [(745.5, 558.5, "left")]


def test_wait_until_popup_appears(save_button, clock):
    no, yes = Frame.from_image(make_screen(popup=False)), Frame.from_image(make_screen(popup=True))
    later = yes.image[370:405, 680:781].copy()
    be, bot = make_bot([no, no, yes], clock)
    m = bot.wait(later, timeout=5)
    assert m.center.rounded() == (730, 388)
    assert be.grabs == 3


def test_wait_times_out_with_debug_image(tmp_path, clock):
    no = Frame.from_image(make_screen(popup=False))
    later = make_screen(popup=True)[370:405, 680:781].copy()
    be = FakeBackend([no])
    bot = Bot(be, sleep=clock.sleep, clock=clock, debug_dir=tmp_path)
    with pytest.raises(NotFound) as e:
        bot.wait(later, timeout=1)
    assert e.value.best is not None and e.value.debug_path.exists()


def test_close_popup_absent_is_fine(clock):
    no = Frame.from_image(make_screen(popup=False))
    later = make_screen(popup=True)[370:405, 680:781].copy()
    be, bot = make_bot([no], clock)
    assert bot.close_popup(later) is False
    assert be.events == []


def test_press_combo_order(screen, clock):
    be, bot = make_bot([screen], clock)
    bot.press("ctrl+shift+s")
    assert be.events == [("key", "ctrl", True), ("key", "shift", True), ("key", "s", True),
                         ("key", "s", False), ("key", "shift", False), ("key", "ctrl", False)]


def test_click_point_offscreen_is_clamped(screen, clock):
    be, bot = make_bot([screen], clock)
    bot.click(Point(5000, 10), timeout=0)
    assert be.clicks()[0][:2] == (1279, 10)


# -- scripts -------------------------------------------------------------------------------

def test_script_roundtrip_and_run(tmp_path, clock):
    yes = Frame.from_image(make_screen(popup=True))
    Template(yes.image[370:405, 680:781].copy()).save(tmp_path / "later.png")
    Template(yes.image[540:577, 700:791].copy()).save(tmp_path / "save.png")
    text = """
giskard: 1
steps:
  - close_popup: later.png
  - click: save.png
    offset: [2, 0]
  - type: "report.csv\\n"
  - press: ctrl+s
  - click: missing.png
    optional: true
    timeout: 0
  - sleep: 0.5
"""
    (tmp_path / "missing.png").write_bytes(cv2.imencode(".png", np.zeros((20, 20, 3), np.uint8))[1].tobytes())
    s = Script.parse(text, base=tmp_path)
    assert Script.parse(s.dump(), base=tmp_path).steps == s.steps
    be, bot = make_bot([yes], clock)
    s.run(bot)
    clicks = be.clicks()
    assert [c[:2] for c in clicks] == [(730.5, 387.5), (747.5, 558.5)]
    assert ("type", "report.csv\n") in be.events


def test_script_rejects_bad_step():
    with pytest.raises(ValueError):
        Script.parse("steps:\n  - jump: 3\n")


# -- recording -----------------------------------------------------------------------------

def test_step_builder_crops_and_merges(tmp_path):
    f = Frame.from_image(make_screen(popup=False, closes=3))
    b = StepBuilder(tmp_path, crop_size=24)
    b.click(f, Point(745, 558))
    b.key("shift", True); b.key("h", True); b.key("h", False); b.key("shift", False)
    for ch in "i!":
        name, shift = K.char_to_us_key(ch)
        if shift:
            b.key("shift", True)
        b.key(name, True)
        if shift:
            b.key("shift", False)
    b.key("ctrl", True); b.key("s", True); b.key("ctrl", False)
    b.click(f, Point(880, 100))  # one of three identical crosses: crop must grow
    s = b.finish()
    assert [st.action for st in s.steps] == ["click", "type", "press", "click"]
    assert s.steps[1].value == "Hi!" and s.steps[2].value == "ctrl+s"
    t = Template.load(tmp_path / s.steps[3].value)
    assert t.size[0] > 24
    # replay: the crop is found and clicked at the recorded point
    m = find(f, t, threshold=0.95)
    assert m.click.rounded() == (880, 100)


def test_coarse_to_fine_matches_full_search():
    """Whole-desktop searches take the fast path and must agree with the exhaustive one."""
    rng = np.random.default_rng(1)
    img = cv2.GaussianBlur(rng.integers(0, 255, (1080, 2560, 3), dtype=np.uint8), (9, 9), 3)
    f = Frame.from_image(img)
    t = Template(img[700:760, 2000:2080].copy())
    fast = find(f, t)
    slow = find_all(f, t, limit=1)[0]
    assert fast.rect == slow.rect and abs(fast.score - slow.score) < 1e-4
