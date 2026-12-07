"""EdgeTab board: the edge tab alone, zoomed 4x and at real size, in every state, light and dark."""
import sys, json, re, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page

def camel(k): return re.sub(r'-(\w)', lambda m: m.group(1).upper(), k)
TH = {n: {camel(k): v for k, v in t.items()} for n, t in T["themes"].items()}
EL = T["elevation"]

ARROW_IN = "M1 1 L7 5 L1 9 Z"      # tab on the left edge: points into the screen
ARROW_OUT = "M7 1 L1 5 L7 9 Z"     # panel open: points back to the edge (click to close)
TICK = "M1.5 5.5 L3.6 7.6 L8.5 2.4"

def tab(t, theme, state):
    """The 1x tab (16x46 on the left edge; 20x46 on hover)."""
    w = 20 if state == "hover" else 16
    shadow = EL[theme] if not theme.endswith("hc") else "none"
    border = "1px solid transparent"
    cls = ""
    inner = f'<svg width="8" height="10" viewBox="0 0 8 10" aria-hidden="true"><path d="{ARROW_IN}" fill="{t["text2"] if state != "hover" else t["text"]}"/></svg>'
    badge = ""
    bg = t["surface2"]
    if state == "open":
        inner = f'<svg width="8" height="10" viewBox="0 0 8 10" aria-hidden="true"><path d="{ARROW_OUT}" fill="{t["text2"]}"/></svg>'
    if state == "running":
        cls = "sweep"
        badge = f'<span style="position:absolute;right:-4px;top:-4px;width:8px;height:8px;border-radius:50%;background:{t["accent"]};border:1.5px solid {t["bg"]}"></span>'
    if state == "done":
        inner = f'<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="{TICK}" fill="none" stroke="{t["successText"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    if state == "recording":
        badge = f'<span class="pulse" style="position:absolute;right:-4px;top:-4px;width:8px;height:8px;border-radius:50%;background:{t["recording"]};border:1.5px solid {t["bg"]}"></span>'
    if state == "error":
        ink = t["bg"] if theme.startswith("dark") else t["text"]
        badge = (f'<span style="position:absolute;right:-5px;top:-5px;width:10px;height:10px;border-radius:50%;background:{t["warning"]};'
                 f'border:1.5px solid {t["bg"]};display:flex;align-items:center;justify-content:center;font-size:8px;line-height:1;font-weight:800;color:{ink}">!</span>')
    if state == "error-old":
        bg = t["warning"]
        ink = t["bg"] if theme.startswith("dark") else t["text"]
        inner = f'<span style="font-size:12px;font-weight:800;color:{ink}">!</span>'
    panel = ""
    if state == "open":
        panel = f'<div style="width:22px;height:120px;background:{t["surface"]};border:1px solid {t["border"]};border-left:none;border-radius:0 8px 8px 0;box-shadow:{shadow if shadow != "none" else "none"};margin-right:-1px"></div>'
        radius = "0 4px 4px 0"
    else:
        radius = "0 4px 4px 0"
    return (f'<div style="display:flex;align-items:center">{panel}'
            f'<div data-ui="edge-tab" class="{cls}" style="position:relative;width:{w}px;height:46px;box-sizing:border-box;border-radius:{radius};'
            f'background:{bg};border:{border};box-shadow:{shadow};display:flex;align-items:center;justify-content:center;flex:none;'
            f'--sweep:{t["indicator"]};--fill:{t["surface2"]}">{inner}{badge}</div></div>')

STATES = [
    ("hidden", "Hidden", "Arrow points into the screen. Click or touch the edge to open."),
    ("hover", "Hover", "Grows 4 px and the arrow darkens, so you know it's live."),
    ("open", "Open", "Arrow flips to point back at the edge: click it to close."),
    ("running", "Running", "Green light sweeps around the tab, plus a steady green dot."),
    ("done", "Done", "Green tick for 3 s after a run ends, then back to the arrow."),
    ("recording", "Recording", "Arrow stays; red dot pulses gently in the corner."),
    ("error", "Needs a look", "Proposed: arrow stays, small amber \"!\" badge until you open the panel."),
    ("error-old", "Needs a look (before)", "Current board: the whole tab turns amber. Shown to compare."),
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
{sheet("dark", "Dark")}{sheet("light", "Light")}</div>'''

css = """@property --a{syntax:'<angle>';inherits:false;initial-value:0deg}
@keyframes spin{to{--a:360deg}}
@keyframes pulse{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.25);opacity:.7}}
.pulse{animation:pulse 1.6s ease-in-out infinite}
.sweep{border-color:transparent !important;background:linear-gradient(var(--fill),var(--fill)) padding-box,conic-gradient(from var(--a),transparent 0 65%,var(--sweep) 85%,transparent 100%) border-box !important;border-width:2px !important;animation:spin 2s linear infinite}
@media (prefers-reduced-motion: reduce){.sweep{animation:none;background:linear-gradient(var(--fill),var(--fill)) padding-box,linear-gradient(var(--sweep),var(--sweep)) border-box !important}.pulse{animation:none}}
"""
html = page("giskard edge tab states", body, css, props='{"$preview":{"width":1280,"height":1360}}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "EdgeTab.dc.html"), "w").write(html)
print("ok", len(html))
