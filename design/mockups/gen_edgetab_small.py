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

def bigger():
    rows = ""
    for theme, name in (("dark", "Dark"), ("light", "Light"), ("dark-hc", "Dark, high contrast"), ("light-hc", "Light, high contrast")):
        t = TH[theme]
        c = ES.static_colours(theme, t, EL)
        def shot(scale, zoom, st):
            return (f'<div style="position:relative;width:{int(30 * zoom)}px;height:{int(80 * zoom)}px;background:{t["bg"]};border-left:1px solid {t["borderStrong"]};overflow:hidden">'
                    f'<div style="position:absolute;left:0;top:50%;transform:translateY(-50%) scale({zoom});transform-origin:left center">{ES.tab(c, st, "left", scale=scale)}</div></div>')
        cells = ""
        for label, scale in (("Rejected: 16 x 46, 12 px owl", 1.0), ("Chosen: 20 x 58, 15 px owl", 1.25)):
            real = "".join(shot(scale, 1, st) for st in ("hidden", "running", "recording", "error"))
            zoom = "".join(shot(scale, 3, st) for st in ("hidden", "running", "recording", "error"))
            cells += (f'<div style="display:flex;flex-direction:column;gap:8px"><div style="font-size:13px;font-weight:600">{label}</div>'
                      f'<div style="display:flex;gap:10px;align-items:center">{real}<span style="font-size:11px;color:{t["text2"]}">real size</span></div>'
                      f'<div style="display:flex;gap:10px">{zoom}</div></div>')
        rows += (f'<section data-theme="{theme}" data-ui="edge-tab-size-option" style="background:{t["surface"]};color:{t["text"]};padding:16px 20px;border-radius:8px;display:flex;flex-direction:column;gap:10px">'
                 f'<h3 style="font-size:15px;font-weight:600;margin:0">{name}</h3><div style="display:flex;gap:48px">{cells}</div></section>')
    t = TH["light"]
    return (f'<div><h2 style="font-size:19px;font-weight:600;color:{t["text"]};margin:0">Rejected 2026-12-09: the 16 x 46 tab (chose 20 x 58)</h2>'
            f'<p style="margin:6px 0 0;font-size:14px;color:{t["text2"]};max-width:1060px">Everything scales by 1.25: owl, badge, arrow, corner radius and sweep. '
            f'Next to the new panel the small tab read as a sliver; the person chose the bigger one. Ready, Running, Recording and Needs a look, at real size and zoomed 3x.</p></div>{rows}')



body = f'''<div class="gk" style="width:1280px;box-sizing:border-box;padding:24px;background:{TH["light"]["bg"]};display:flex;flex-direction:column;gap:20px">{bigger()}</div>'''
html = page("Rejected: 16 x 46 edge tab", body, ES.SWEEP_CSS, props='{"$preview":{"width":1280,"height":1600}}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rejected", "EdgeTabSmall.dc.html"), "w").write(html)
print("ok", len(html))
