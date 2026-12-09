"""EdgeTab board: the edge tab alone, zoomed 4x and at real size, in every state, light and dark."""
import sys, json, re, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page

def camel(k): return re.sub(r'-(\w)', lambda m: m.group(1).upper(), k)
TH = {n: {camel(k): v for k, v in t.items()} for n, t in T["themes"].items()}
EL = T["elevation"]

ARROW_IN = "M1 1 L7 5 L1 9 Z"      # tab on the left edge: points into the screen
ARROW_OUT = "M7 1 L1 5 L7 9 Z"     # panel open: points back to the edge (click to close)
TICK = "M1.5 5.5 L3.6 7.6 L8.5 2.4"

import edgetab_spec as ES

def tab(t, theme, state):
    """The 1x tab from the shared drawing; Open adds a sliver of the panel it hangs from."""
    c = ES.static_colours(theme, t, EL)
    panel = ""
    if state == "open":
        panel = (f'<div style="width:22px;height:120px;background:{t["surface"]};border:1px solid {t["border"]};border-left:none;'
                 f'border-radius:0 8px 8px 0;box-shadow:{c["shadow"]};margin-right:-1px"></div>')
    return f'<div style="display:flex;align-items:center">{panel}{ES.tab(c, state, "left")}</div>'

STATES = [
    ("hidden", "Hidden", "Arrow points into the screen. Rest the pointer on the tab for a moment, or click it, to open."),
    ("hover", "Hover", "Same size; the tab turns one step stronger and the arrow darkens, so you know it's live."),
    ("open", "Open", "Arrow flips to point back at the edge: click it to close."),
    ("running", "Running", "Green light sweeps around the tab and the owl turns green."),
    ("done", "Done", "The owl with a green tick badge after a run ends; stays until you hover or open the panel."),
    ("recording", "Recording", "Red sweep, and the owl with the REC badge (red dot in viewfinder corners)."),
    ("error", "Needs a look", "Amber sweep; the owl turns amber with a \"!\" badge until you open the panel."),
    ("paused", "Paused", "The owl with a pause badge while a screen job waits for you to stop using the computer. No sweep."),
    ("permission", "Needs your OK", "The owl with a key badge while GNOME or Windows asks for your yes. No sweep."),
    ("offline", "Service not running", "The sleeping owl: the same filled owl, eyes closed. No sweep."),
]

def cell(theme, key, label, desc):
    t = TH[theme]
    big = f'<div style="transform:scale(4);transform-origin:left center">{tab(t, theme, key)}</div>'
    return f'''<div data-ui="edge-tab-state-{key}" style="display:flex;flex-direction:column;gap:8px;width:280px">
<div style="position:relative;height:220px;border-radius:8px;background:{t["bg"]};border:1px solid {t["border"]};overflow:hidden;display:flex;align-items:center">
<div style="position:absolute;left:0;top:0;bottom:0;width:2px;background:{t["borderStrong"]};opacity:.5"></div>
<div style="height:46px;display:flex;align-items:center">{big}</div>
<div style="position:absolute;right:14px;bottom:12px;display:flex;align-items:center;gap:6px;font-size:11px;color:{t["text2"]}"><span>1x</span>
<div data-ui="edge-tab-1x" style="position:relative;width:70px;height:55px;box-sizing:border-box;border-radius:2px;background:{t["bg"]};border:1px solid {t["border"]};overflow:hidden;display:flex;align-items:center">
<div style="position:absolute;left:0;top:0;bottom:0;width:1px;background:{t["borderStrong"]};opacity:.5"></div>{tab(t, theme, key)}</div></div>
</div>
<div style="font-size:14px;font-weight:600;color:{t["text"]}">{label}</div>
<div style="font-size:12px;color:{t["text2"]};line-height:1.4">{desc}</div></div>'''

def sheet(theme, title):
    t = TH[theme]
    cells = "".join(cell(theme, *s) for s in STATES)
    return f'''<section data-theme="{theme}" style="background:{t["surface"]};color:{t["text"]};padding:20px 24px;border-radius:8px;display:flex;flex-direction:column;gap:14px">
<h2 style="font-size:17px;font-weight:600">{title}</h2>
<div style="display:grid;grid-template-columns:repeat(4,280px);gap:20px 22px">{cells}</div></section>'''

def screen(theme, edge, seam, state):
    """A corner of a real screen at 4x, the tab on its edge."""
    t = TH[theme]
    c = ES.static_colours(theme, t, EL)
    pos = {"left": "left:0;top:50%;translate:0 -50%", "right": "right:0;top:50%;translate:0 -50%",
           "bottom": "bottom:0;left:50%;translate:-50% 0"}[edge]
    origin = {"left": "left center", "right": "right center", "bottom": "center bottom"}[edge]
    return (f'<div data-theme="{theme}" style="position:relative;width:150px;height:150px;overflow:hidden;background:{t["bg"]}">'
            f'<div style="position:absolute;{pos}"><div style="transform:scale(3);transform-origin:{origin}">{ES.tab(c, state, edge, seam)}</div></div></div>')

def bigger():
    """For review 2026-12-09: the tab 1.25x (20 x 58 px, 15 px owl) next to today's 16 x 46."""
    rows = ""
    for theme, name in (("dark", "Dark"), ("light", "Light"), ("dark-hc", "Dark, high contrast"), ("light-hc", "Light, high contrast")):
        t = TH[theme]
        c = ES.static_colours(theme, t, EL)
        def shot(scale, zoom, st):
            return (f'<div style="position:relative;width:{int(30 * zoom)}px;height:{int(80 * zoom)}px;background:{t["bg"]};border-left:1px solid {t["borderStrong"]};overflow:hidden">'
                    f'<div style="position:absolute;left:0;top:50%;transform:translateY(-50%) scale({scale * zoom});transform-origin:left center">{ES.tab(c, st, "left")}</div></div>')
        cells = ""
        for label, scale in (("Now: 16 x 46", 1.0), ("Bigger: 20 x 58", 1.25)):
            real = "".join(shot(scale, 1, st) for st in ("hidden", "running", "recording", "error"))
            zoom = "".join(shot(scale, 3, st) for st in ("hidden", "running", "recording", "error"))
            cells += (f'<div style="display:flex;flex-direction:column;gap:8px"><div style="font-size:13px;font-weight:600">{label}</div>'
                      f'<div style="display:flex;gap:10px;align-items:center">{real}<span style="font-size:11px;color:{t["text2"]}">real size</span></div>'
                      f'<div style="display:flex;gap:10px">{zoom}</div></div>')
        rows += (f'<section data-theme="{theme}" data-ui="edge-tab-size-option" style="background:{t["surface"]};color:{t["text"]};padding:16px 20px;border-radius:8px;display:flex;flex-direction:column;gap:10px">'
                 f'<h3 style="font-size:15px;font-weight:600;margin:0">{name}</h3><div style="display:flex;gap:48px">{cells}</div></section>')
    t = TH["light"]
    return (f'<div><h2 style="font-size:19px;font-weight:600;color:{t["text"]};margin:0">For review 2026-12-09: a bigger tab, 20 x 58 px with a 15 px owl</h2>'
            f'<p style="margin:6px 0 0;font-size:14px;color:{t["text2"]};max-width:1060px">Everything scales by 1.25: owl, badge, arrow, corner radius and sweep. '
            f'Easier to see and to hit; it still covers very little of the screen edge. Ready, Running, Recording and Needs a look, at real size and zoomed 3x.</p></div>{rows}')


def compare():
    rows = ""
    for theme, name in (("dark", "Dark"), ("light", "Light"), ("dark-hc", "Dark, high contrast"), ("light-hc", "Light, high contrast")):
        t = TH[theme]
        cells = ""
        for seam, label in ((True, "A: outline on all sides (now)"), (False, "B: no outline on the screen side")):
            shots = "".join(screen(theme, e, seam, st) for e in ("left", "right", "bottom") for st in ("hidden", "recording"))
            cells += (f'<div data-ui="seam-option-{"a" if seam else "b"}" style="display:flex;flex-direction:column;gap:6px">'
                      f'<div style="font-size:13px;font-weight:600;color:{t["text"]}">{label}</div>'
                      f'<div style="display:grid;grid-template-columns:repeat(6,150px);gap:8px">{shots}</div></div>')
        rows += (f'<section data-theme="{theme}" style="background:{t["surface"]};color:{t["text"]};padding:16px 20px;border-radius:8px;display:flex;flex-direction:column;gap:10px">'
                 f'<h3 style="font-size:15px;font-weight:600;margin:0">{name}</h3>{cells}</section>')
    t = TH["light"]
    return (f'<div><h2 style="font-size:19px;font-weight:600;color:{t["text"]};margin:0">Chosen 2026-12-08: B, no outline where the tab meets the screen edge</h2>'
            f'<p style="margin:6px 0 0;font-size:14px;color:{t["text2"]};max-width:1000px">Left, right and bottom edge, idle and recording, zoomed 3x. '
            f'B reads as part of the edge instead of a box laid on it; the sweep runs on the three free sides only. '
            f'The person chose B; every tab on these boards and in the app now draws it.</p></div>{rows}')

body = f'''<div class="gk" style="width:1280px;box-sizing:border-box;padding:24px;background:{TH["light"]["bg"]};display:flex;flex-direction:column;gap:20px">
<div><h1 style="font-size:22px;font-weight:600;color:{TH["light"]["text"]}">Edge tab: every state, zoomed 4x (real size bottom right)</h1>
<p style="margin:6px 0 0;font-size:14px;color:{TH["light"]["text2"]};max-width:900px">The tab sits on the screen edge (the line on the left). Status lives inside the tab, above the arrow, so nothing
sticks out: the selected owl state icon from the Owl states board (approved 2026-12-09), with a sweep in the state colour while live.</p></div>
{bigger()}{compare()}{sheet("dark", "Dark")}{sheet("light", "Light")}{sheet("dark-hc", "Dark, high contrast")}{sheet("light-hc", "Light, high contrast")}</div>'''

css = ES.SWEEP_CSS
html = page("giskard edge tab states", body, css, props='{"$preview":{"width":1280,"height":7700}}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "EdgeTab.dc.html"), "w").write(html)
print("ok", len(html))
