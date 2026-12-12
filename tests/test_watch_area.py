"""Watching an area (SPEC "Watching an area"): colour share and gauge level, the Bot waits, the
YAML steps and the agent tool. Synthetic frames: shading, dark and high-contrast backgrounds,
text over the bar, a stray dot, an anchor that moves with the window."""
import cv2
import numpy as np
import pytest

from jander.actions import Bot
from jander.backends.fake import FakeBackend
from jander.frame import Frame
from jander.geometry import Rect
from jander.script import Script, ScriptError
from jander.vision import NotFound, colour_share, gauge_level, parse_color

RED, GREEN, GREY = "#d33a2c", "#3fae49", "#8a8a8a"


def bgr(hex_):
    r, g, b = parse_color(hex_)
    return (b, g, r)


def canvas(bg="#1e1e20", w=400, h=200):
    return np.full((h, w, 3), bgr(bg), np.uint8)


def bar(img, x, y, w, h, level, fill=GREEN, empty="#3a3a3c", direction="right"):
    img[y:y + h, x:x + w] = bgr(empty)
    if direction in ("right", "left"):
        n = round(w * level)
        xs = slice(x, x + n) if direction == "right" else slice(x + w - n, x + w)
        img[y:y + h, xs] = bgr(fill)
    else:
        n = round(h * level)
        ys = slice(y + h - n, y + h) if direction == "up" else slice(y, y + n)
        img[ys, x:x + w] = bgr(fill)
    return img


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def sleep(self, s): self.t += s


def bot_for(frames):
    c = Clock()
    return Bot(FakeBackend(frames), poll=0.25, debug_dir=None, sleep=c.sleep, clock=c)


# -- vision -------------------------------------------------------------------------------------

@pytest.mark.parametrize("bg", ["#ffffff", "#1e1e20", "#000000"])
def test_colour_share_on_any_background(bg):
    img = canvas(bg)
    img[50:62, 100:112] = bgr(RED)
    f = Frame.from_image(img)
    assert colour_share(f, Rect(100, 50, 12, 12), RED) == 1.0
    assert colour_share(f, Rect(100, 50, 12, 12), GREEN) == 0.0
    assert colour_share(f, Rect(94, 50, 12, 12), RED) == pytest.approx(0.5)


def test_shading_and_hover_tint_still_match_but_orange_does_not():
    img = canvas()
    img[0:10, 0:30] = bgr("#a82a20")          # darker red (shadow)
    img[10:20, 0:30] = bgr("#f06a5c")         # lighter red (hover)
    img[20:30, 0:30] = bgr("#e8902c")         # orange
    f = Frame.from_image(img)
    assert colour_share(f, Rect(0, 0, 30, 20), RED) == 1.0
    assert colour_share(f, Rect(0, 20, 30, 10), RED) == 0.0


def test_greys_match_by_brightness():
    img = canvas("#ffffff")
    img[0:10, 0:10] = bgr(GREY)
    f = Frame.from_image(img)
    assert colour_share(f, Rect(0, 0, 10, 10), GREY) == 1.0
    assert colour_share(f, Rect(0, 0, 10, 10), "#ffffff") == 0.0


@pytest.mark.parametrize("direction", ["right", "left", "up", "down"])
@pytest.mark.parametrize("level", [0.0, 0.25, 0.5, 1.0])
def test_gauge_level_each_direction(direction, level):
    img = bar(canvas(h=300), 50, 50, 200, 200 if direction in ("up", "down") else 14, level, direction=direction)
    box = Rect(50, 50, 200, 200 if direction in ("up", "down") else 14)
    assert gauge_level(Frame.from_image(img), box, GREEN, direction) == pytest.approx(level, abs=0.01)


def test_gauge_ignores_text_over_the_bar_and_a_stray_dot():
    img = bar(canvas(), 50, 50, 200, 14, 0.7)
    cv2.putText(img, "70 / 100", (90, 61), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    img[52:58, 245:248] = bgr(GREEN)                 # a stray green mark near the empty end
    assert gauge_level(Frame.from_image(img), Rect(50, 50, 200, 14), GREEN) == pytest.approx(0.7, abs=0.02)


def test_gauge_at_display_scaling():
    img = bar(canvas(w=600, h=300), 75, 75, 300, 21, 0.5)        # drawn at 150 %
    f = Frame.from_image(img, scale=1.5)
    assert gauge_level(f, Rect(50, 50, 200, 14), GREEN) == pytest.approx(0.5, abs=0.01)


def test_bad_direction():
    with pytest.raises(ValueError):
        gauge_level(Frame.from_image(canvas()), Rect(0, 0, 10, 10), GREEN, "sideways")


def test_three_digit_hex():
    assert parse_color("#d33") == (0xdd, 0x33, 0x33)


# -- Bot ----------------------------------------------------------------------------------------

def test_wait_color_reacts_when_the_light_turns_red():
    green, red = canvas(), canvas()
    green[50:62, 100:112] = bgr(GREEN)
    red[50:62, 100:112] = bgr(RED)
    bot = bot_for([green, green, green, red])
    assert bot.wait_color((100, 50, 12, 12), RED, timeout=5) == 1.0
    assert len(bot.backend.events) == 0                 # only looked


def test_wait_color_gone_and_timeout_says_what_it_saw(tmp_path):
    red = canvas()
    red[50:62, 100:112] = bgr(RED)
    bot = bot_for([red])
    bot.debug_dir = tmp_path
    with pytest.raises(NotFound) as e:
        bot.wait_color((100, 50, 12, 12), RED, timeout=1, until="gone")
    assert "saw 100%" in str(e.value) and e.value.seen == 1.0
    assert e.value.debug_path.exists()


def test_wait_gauge_below_half():
    frames = [bar(canvas(), 50, 50, 200, 14, lv) for lv in (1.0, 0.8, 0.6, 0.45)]
    bot = bot_for(frames)
    assert bot.wait_gauge((50, 50, 200, 14), GREEN, timeout=5, below=0.5) == pytest.approx(0.45, abs=0.01)
    with pytest.raises(ValueError):
        bot.wait_gauge((50, 50, 200, 14), GREEN, below=0.5, above=0.2)


def test_anchored_box_follows_the_window(tmp_path):
    def window(x, level):
        img = canvas(w=600)
        img[40:56, x:x + 40] = (255, 255, 255)
        cv2.putText(img, "HP", (x + 8, 53), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1)
        return bar(img, x + 50, 42, 120, 12, level)
    label = tmp_path / "hp.png"
    cv2.imwrite(str(label), window(10, 1.0)[40:56, 10:50])
    bot = bot_for([window(10, 1.0), window(300, 0.9), window(300, 0.3)])   # the window moved
    assert bot.wait_gauge((50, 2, 120, 12), GREEN, timeout=5, below=0.5, anchor=str(label)) == pytest.approx(0.3, abs=0.02)


def test_gate_runs_while_watching():
    bot = bot_for([canvas()])
    calls = []
    bot.gate = lambda: calls.append(1)
    with pytest.raises(NotFound):
        bot.wait_color((0, 0, 5, 5), RED, timeout=1)
    assert len(calls) >= 4


# -- YAML steps and the agent tool -----------------------------------------------------------

def test_yaml_steps(tmp_path):
    frames = [bar(canvas(), 50, 50, 200, 14, lv) for lv in (1.0, 0.4)]
    frames[1][100:112, 300:312] = bgr(RED)
    s = Script.parse('''
jander: 1
steps:
  - wait_gauge: "#3fae49"
    box: 50,50,200,14
    below: 0.5
  - wait_color: "#d33"
    box: [300, 100, 12, 12]
    timeout: 2
''', tmp_path)
    bot = bot_for(frames)
    s.run(bot)


def test_yaml_needs_box_and_one_level(tmp_path):
    with pytest.raises(ScriptError, match="box"):
        Script.parse('jander: 1\nsteps:\n  - wait_color: "#d33"\n', tmp_path)
    with pytest.raises(ScriptError, match="below"):
        Script.parse('jander: 1\nsteps:\n  - wait_gauge: "#d33"\n    box: 0,0,9,9\n', tmp_path)


def test_agent_area_op():
    from jander.mcp import TOOL_NAMES, run_op
    img = bar(canvas(), 50, 50, 200, 14, 0.25)
    bot = bot_for([img])
    assert "jander_area" in TOOL_NAMES
    assert run_op(bot, {"op": "area", "region": [50, 50, 200, 14], "colour": GREEN, "gauge": True}) == {"level": 0.25}
    assert run_op(bot, {"op": "area", "region": [50, 50, 50, 14], "colour": GREEN}) == {"share": 1.0}


# -- speed --------------------------------------------------------------------------------------

def test_speed_on_a_full_hd_frame():
    import time
    img = bar(np.full((1080, 1920, 3), 30, np.uint8), 800, 500, 300, 16, 0.6)
    f = Frame.from_image(img)
    t0 = time.perf_counter()
    for _ in range(200):
        colour_share(f, Rect(800, 500, 300, 16), GREEN)
        gauge_level(f, Rect(800, 500, 300, 16), GREEN)
    per = (time.perf_counter() - t0) / 200
    assert per < 0.002, f"{per * 1000:.2f} ms per share + gauge"
