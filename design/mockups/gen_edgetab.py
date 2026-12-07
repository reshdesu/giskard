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
    ("hidden", "Hidden", "Arrow points into the screen. Click or touch the edge to open."),
    ("hover", "Hover", "Same size; the tab turns one step stronger and the arrow darkens, so you know it's live."),
    ("open", "Open", "Arrow flips to point back at the edge: click it to close."),
    ("running", "Running", "Green light sweeps around the tab, plus a steady green dot."),
    ("done", "Done", "Arrow stays; green tick badge on the corner for 3 s after a run ends."),
    ("recording", "Recording", "Arrow stays; a red light sweeps around the tab, like Running, and the red dot pulses gently."),
    ("error", "Needs a look", "Arrow stays; amber sweep and \"!\" badge until you open the panel."),
]

def cell(theme, key, label, desc):
    t = TH[theme]
    big = f'<div style="transform:scale(4);transform-origin:left center">{tab(t, theme, key)}</div>'
    return f'''<div style="display:flex;flex-direction:column;gap:8px;width:280px">
<div style="position:relative;height:220px;border-radius:8px;background:{t["bg"]};border:1px solid {t["border"]};overflow:hidden;display:flex;align-items:center">
<div style="position:absolute;left:0;top:0;bottom:0;width:2px;background:{t["borderStrong"]};opacity:.5"></div>
<div style="height:46px;display:flex;align-items:center">{big}</div>
<div style="position:absolute;right:14px;bottom:12px;display:flex;align-items:center;gap:6px;font-size:11px;color:{t["text2"]}"><span>1x</span>
<div style="position:relative;width:44px;height:60px;border-left:2px solid {t["borderStrong"]};display:flex;align-items:center">{tab(t, theme, key)}</div></div>
</div>
<div style="font-size:14px;font-weight:600;color:{t["text"]}">{label}</div>
<div style="font-size:12px;color:{t["text2"]};line-height:1.4">{desc}</div></div>'''

REC_OPTIONS = [
    ("pulse", "A: Grow (current)", "Solid red, gently grows and shrinks. Always reads as on."),
    ("breathe", "B: Breathe", "Grows and fades to 70%, softer, but looks half-off at the low point."),
    ("blink", "C: Camera REC blink", "Hard on/off once a second, like a camera's REC light. Most familiar, most attention-grabbing."),
]

def rec_cell(theme, cls, label, desc):
    t = TH[theme]
    c = ES.static_colours(theme, t, EL)
    one = ES.tab(c, "recording", "left").replace('class="pulse"', f'class="{cls}"')
    return f'''<div style="display:flex;flex-direction:column;gap:8px;width:280px">
<div style="position:relative;height:220px;border-radius:8px;background:{t["bg"]};border:1px solid {t["border"]};overflow:hidden;display:flex;align-items:center">
<div style="position:absolute;left:0;top:0;bottom:0;width:2px;background:{t["borderStrong"]};opacity:.5"></div>
<div style="height:46px;display:flex;align-items:center"><div style="transform:scale(4);transform-origin:left center">{one}</div></div>
<div style="position:absolute;right:14px;bottom:12px;display:flex;align-items:center;gap:6px;font-size:11px;color:{t["text2"]}"><span>1x</span>
<div style="position:relative;width:44px;height:60px;border-left:2px solid {t["borderStrong"]};display:flex;align-items:center">{one}</div></div>
</div>
<div style="font-size:14px;font-weight:600;color:{t["text"]}">{label}</div>
<div style="font-size:12px;color:{t["text2"]};line-height:1.4">{desc}</div></div>'''

def rec_compare():
    t = TH["dark"]
    cells = "".join(rec_cell("dark", *o) for o in REC_OPTIONS)
    return f'''<section data-ui="rec-dot-options" style="background:{t["surface"]};color:{t["text"]};padding:20px 24px;border-radius:8px;display:flex;flex-direction:column;gap:14px">
<h2 style="font-size:17px;font-weight:600">Recording dot: pick one (all keep the red sweep)</h2>
<div style="display:grid;grid-template-columns:repeat(4,280px);gap:20px 22px">{cells}</div></section>'''

def sheet(theme, title):
    t = TH[theme]
    cells = "".join(cell(theme, *s) for s in STATES)
    return f'''<section style="background:{t["surface"]};color:{t["text"]};padding:20px 24px;border-radius:8px;display:flex;flex-direction:column;gap:14px">
<h2 style="font-size:17px;font-weight:600">{title}</h2>
<div style="display:grid;grid-template-columns:repeat(4,280px);gap:20px 22px">{cells}</div></section>'''

body = f'''<div class="gk" style="width:1280px;box-sizing:border-box;padding:24px;background:{TH["light"]["bg"]};display:flex;flex-direction:column;gap:20px">
<div><h1 style="font-size:22px;font-weight:600;color:{TH["light"]["text"]}">Edge tab: every state, zoomed 4x (real size bottom right)</h1>
<p style="margin:6px 0 0;font-size:14px;color:{TH["light"]["text2"]};max-width:900px">The tab sits on the screen edge (the line on the left). Status shows as a small corner badge so the arrow
always stays visible: green dot while running, green tick when done, red dot while recording, amber "!" when something needs a look.</p></div>
{rec_compare()}{sheet("dark", "Dark")}{sheet("light", "Light")}</div>'''

css = ES.SWEEP_CSS + """@keyframes breathe{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.25);opacity:.7}}
.breathe{animation:breathe 1.6s ease-in-out infinite}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}
.blink{animation:blink 1s steps(1,end) infinite}
@media (prefers-reduced-motion: reduce){.breathe,.blink{animation:none}}"""
html = page("giskard edge tab states", body, css, props='{"$preview":{"width":1280,"height":1700}}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "EdgeTab.dc.html"), "w").write(html)
print("ok", len(html))
