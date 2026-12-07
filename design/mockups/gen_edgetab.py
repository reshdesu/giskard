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
    ("running", "Running", "Green light sweeps around the tab and the owl turns green."),
    ("done", "Done", "Green tick above the arrow after a run ends; stays until you hover or open the panel."),
    ("recording", "Recording", "Red sweep, and a steady REC symbol (red dot in viewfinder corners) above the arrow."),
    ("error", "Needs a look", "Amber sweep and an amber \"!\" above the arrow until you open the panel."),
]

def cell(theme, key, label, desc):
    t = TH[theme]
    big = f'<div style="transform:scale(4);transform-origin:left center">{tab(t, theme, key)}</div>'
    return f'''<div style="display:flex;flex-direction:column;gap:8px;width:280px">
<div style="position:relative;height:220px;border-radius:8px;background:{t["bg"]};border:1px solid {t["border"]};overflow:hidden;display:flex;align-items:center">
<div style="position:absolute;left:0;top:0;bottom:0;width:2px;background:{t["borderStrong"]};opacity:.5"></div>
<div style="height:46px;display:flex;align-items:center">{big}</div>
<div style="position:absolute;right:14px;bottom:12px;display:flex;align-items:center;gap:6px;font-size:11px;color:{t["text2"]}"><span>1x</span>
<div data-ui="edge-tab-1x" style="position:relative;width:70px;height:55px;box-sizing:border-box;border-radius:2px;background:{t["bg"]};border:1px solid {t["border"]};overflow:hidden;display:flex;align-items:center">
<div style="position:absolute;left:0;top:0;bottom:0;width:1px;background:{t["borderStrong"]};opacity:.5"></div>{tab(t, theme, key)}</div></div>
</div>
<div style="font-size:14px;font-weight:600;color:{t["text"]}">{label}</div>
<div style="font-size:12px;color:{t["text2"]};line-height:1.4">{desc}</div></div>'''

def idea():
    def panel(theme, title):
        t = TH[theme]
        cells = cell(theme, "error", "Current", "Amber sweep and \"!\".") + cell(theme, "error-owl", "Owl with !", "Amber sweep; our owl, unchanged, in amber with a tilted \"!\" by its ear.")
        return f'''<div style="background:{t["surface"]};color:{t["text"]};padding:14px 12px;border-radius:8px;display:flex;flex-direction:column;gap:12px">
<h3 style="font-size:14px;font-weight:600">{title}</h3><div style="display:flex;gap:12px">{cells}</div></div>'''
    L = TH["light"]
    return f'''<section data-ui="idea-surprised-owl" style="display:flex;flex-direction:column;gap:10px">
<h2 style="font-size:17px;font-weight:600;color:{L["text"]}">Idea: the owl with a \"!\" for Needs a look (not decided)</h2>
<div style="display:flex;gap:16px">{panel("dark", "Dark")}{panel("light", "Light")}</div></section>'''

def sheet(theme, title):
    t = TH[theme]
    cells = "".join(cell(theme, *s) for s in STATES)
    return f'''<section style="background:{t["surface"]};color:{t["text"]};padding:20px 24px;border-radius:8px;display:flex;flex-direction:column;gap:14px">
<h2 style="font-size:17px;font-weight:600">{title}</h2>
<div style="display:grid;grid-template-columns:repeat(4,280px);gap:20px 22px">{cells}</div></section>'''

body = f'''<div class="gk" style="width:1280px;box-sizing:border-box;padding:24px;background:{TH["light"]["bg"]};display:flex;flex-direction:column;gap:20px">
<div><h1 style="font-size:22px;font-weight:600;color:{TH["light"]["text"]}">Edge tab: every state, zoomed 4x (real size bottom right)</h1>
<p style="margin:6px 0 0;font-size:14px;color:{TH["light"]["text2"]};max-width:900px">The tab sits on the screen edge (the line on the left). Status lives inside the tab, above the arrow, so nothing
sticks out: a sweep in the state colour while live, a steady REC symbol while recording, a green tick when done, an amber "!" when something needs a look. With no status, the giskard owl sits there.</p></div>
{idea()}{sheet("dark", "Dark")}{sheet("light", "Light")}</div>'''

css = ES.SWEEP_CSS
html = page("giskard edge tab states", body, css, props='{"$preview":{"width":1280,"height":1700}}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "EdgeTab.dc.html"), "w").write(html)
print("ok", len(html))
