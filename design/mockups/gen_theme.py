import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
sys.path.insert(0, '/home/reshdesu/development/giskard/design')
from common import T, page
import build_theme as B

NAMES = {"light": "Light", "dark": "Dark", "light-hc": "High contrast light", "dark-hc": "High contrast dark"}
GROUPS = [
    ("Surfaces", ["bg", "surface", "surface-2", "border", "border-strong"]),
    ("Text", ["text", "text-2", "text-disabled"]),
    ("Accent", ["accent", "accent-hover", "on-accent", "accent-soft", "focus"]),
    ("Status (always with an icon and a word)", ["success", "warning", "error", "info", "recording", "indicator"]),
]
STATUS = [("success", "✓", "Done"), ("warning", "!", "Needs a look"), ("error", "✕", "Failed"),
          ("info", "i", "Tip"), ("recording", "●", "Recording")]

def ratio_for(th, tok):
    t = T["themes"][th]
    if tok in ("text", "text-2", "text-disabled", "accent", "focus", "border-strong") or tok in [s[0] for s in STATUS] or tok == "indicator":
        return B.contrast(t[tok], t["surface"]), "on surface"
    if tok == "on-accent":
        return B.contrast(t[tok], t["accent"]), "on accent"
    return None, ""

def swatch(th, tok):
    t = T["themes"][th]
    c = t[tok]
    r, what = ratio_for(th, tok)
    need = 3.0 if tok in ("success", "warning", "error", "info", "recording", "indicator", "focus", "border-strong") else 4.5
    badge = ""
    if r is not None and tok != "text-disabled":
        ok = r >= need
        badge = (f'<span class="num" style="font-size:11px;padding:1px 6px;border-radius:4px;border:1px solid {t["border"]};'
                 f'color:{t["text-2"]}">{r:.1f}:1 {"AA" if ok else "low"}</span>')
    return (f'<div style="display:flex;align-items:center;gap:8px;min-height:26px">'
            f'<span style="width:22px;height:22px;border-radius:4px;background:{c};border:1px solid {t["border"]};flex:none"></span>'
            f'<span style="font-size:12px;color:{t["text"]};flex:1">{tok}</span>'
            f'<span class="mono" style="font-size:11px;color:{t["text-2"]}">{c}</span>{badge}</div>')

def chips(th, colors=None, small=False):
    t = T["themes"][th]
    out = []
    for tok, icon, word in STATUS:
        col = (colors or t)[tok]
        if tok == "recording":
            mark = f'<span style="width:9px;height:9px;border-radius:50%;background:{col};display:inline-block"></span>'
        else:
            mark = (f'<span style="width:16px;height:16px;border-radius:50%;background:{col};color:{t["surface"] if th in ("light","light-hc") else t["bg"]};'
                    f'font-size:11px;font-weight:700;display:inline-flex;align-items:center;justify-content:center">{icon}</span>')
        out.append(f'<span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px 4px 7px;border-radius:4px;'
                   f'background:{t["surface-2"]};border:1px solid {t["border"]};font-size:12px;color:{t["text"]}">{mark}{word}</span>')
    return f'<div style="display:flex;flex-wrap:wrap;gap:6px">{"".join(out)}</div>'

def tab(th, state):
    """Same tab and badges as the EdgeTab board: status is a corner badge, the arrow stays."""
    t = T["themes"][th]
    arrow = f'<svg width="8" height="10" viewBox="0 0 8 10" aria-hidden="true"><path d="M1 1 L7 5 L1 9 Z" fill="{t["text-2"]}"/></svg>'
    extra, cls = "", ""
    bg, border = t["surface-2"], t["border-strong"]
    dot = lambda col, c="": (f'<span class="{c}" style="position:absolute;right:-4px;top:-4px;width:8px;height:8px;border-radius:50%;'
                             f'background:{col};border:1.5px solid {t["bg"]}"></span>')
    if state == "running":
        cls = f"sweep-{th}"
        extra = dot(t["accent"])
    if state == "done":
        arrow = (f'<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 5.5 L3.6 7.6 L8.5 2.4" fill="none" '
                 f'stroke="{t["success-text"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    if state == "recording":
        extra = dot(t["recording"], "pulse")
    if state == "error":
        ink = t["bg"] if th.startswith("dark") else t["text"]
        extra = (f'<span style="position:absolute;right:-5px;top:-5px;width:10px;height:10px;border-radius:50%;background:{t["warning"]};'
                 f'border:1.5px solid {t["bg"]};display:flex;align-items:center;justify-content:center;font-size:8px;line-height:1;font-weight:800;color:{ink}">!</span>')
    edge_style = (f'border:1px solid {border};border-left:none' if th.endswith('-hc')
                  else f'border:1px solid transparent;border-left:none;box-shadow:{T["elevation"][th]}')
    return (f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px">'
            f'<div title="The tab is flush with the screen edge (the line on its left), so that side has no border" style="display:flex;align-items:center;padding:6px 10px 6px 0;border-left:2px solid {t["border"]}">'
            f'<div class="{cls}" style="position:relative;width:16px;height:46px;border-radius:0 4px 4px 0;background:{bg};'
            f'{edge_style};display:flex;align-items:center;justify-content:center">{arrow}{extra}</div></div>'
            f'<span style="font-size:11px;color:{t["text-2"]}">{state.capitalize()}</span></div>')

def theme_col(th):
    t = T["themes"][th]
    groups = "".join(f'<div style="display:flex;flex-direction:column;gap:2px"><span style="font-size:11px;font-weight:600;color:{t["text-2"]};text-transform:uppercase;letter-spacing:0.06em;margin:6px 0 2px">{g}</span>{"".join(swatch(th, k) for k in ks)}</div>' for g, ks in GROUPS)
    tabs = "".join(tab(th, s) for s in ("idle", "running", "done", "recording", "error"))
    return (f'<section data-ui="theme-{th}" style="background:{t["bg"]};color:{t["text"]};border-radius:8px;border:1px solid {t["border"]};padding:18px;display:flex;flex-direction:column;gap:12px">'
            f'<h2 style="font-size:17px;font-weight:600">{NAMES[th]}</h2>{groups}'
            f'<div style="display:flex;flex-direction:column;gap:6px"><span style="font-size:11px;font-weight:600;color:{t["text-2"]};text-transform:uppercase;letter-spacing:0.06em">Status chips</span>{chips(th)}</div>'
            f'<div style="display:flex;flex-direction:column;gap:6px"><span style="font-size:11px;font-weight:600;color:{t["text-2"]};text-transform:uppercase;letter-spacing:0.06em">Edge tab states (line = screen edge)</span><div style="display:flex;gap:12px;padding-left:4px">{tabs}</div></div>'
            f'<div style="display:flex;gap:8px;align-items:center"><button type="button" style="height:36px;padding:0 16px;border-radius:4px;border:none;background:{t["accent"]};color:{t["on-accent"]};font:inherit;font-weight:600;font-size:14px">Run script</button>'
            f'<button type="button" style="height:36px;padding:0 14px;border-radius:4px;border:1px solid {t["border-strong"]};background:{t["surface"]};color:{t["text"]};font:inherit;font-size:14px;outline:2px solid {t["focus"]};outline-offset:2px">Focused</button></div>'
            f'</section>')

def cvd_block(th):
    t = T["themes"][th]
    sims = T["simulated"][th]
    rows = [("As designed", None)] + [(k.capitalize(), sims[k]) for k in ("protanopia", "deuteranopia", "tritanopia", "achromatopsia")]
    desc = {"Protanopia": "no red cones", "Deuteranopia": "no green cones", "Tritanopia": "no blue cones", "Achromatopsia": "no colour at all"}
    body = "".join(
        f'<div style="display:grid;grid-template-columns:150px 1fr;align-items:center;gap:10px;padding:5px 0;border-top:1px solid {t["border"]}">'
        f'<span style="font-size:12px;color:{t["text"]}">{name}<br><span style="color:{t["text-2"]};font-size:11px">{desc.get(name, "")}</span></span>'
        f'{chips(th, cols)}</div>' for name, cols in rows)
    return (f'<div data-ui="cvd-{th}" style="background:{t["bg"]};border:1px solid {t["border"]};border-radius:8px;padding:16px">'
            f'<h3 style="font-size:14px;font-weight:600;color:{t["text"]};margin-bottom:6px">{NAMES[th]}: colour-blind previews</h3>{body}</div>')

css_sweeps = ""
for th, t in T["themes"].items():
    css_sweeps += (f".sweep-{th}{{border-color:transparent !important;background:"
                   f"linear-gradient({t['surface-2']},{t['surface-2']}) padding-box,"
                   f"conic-gradient(from var(--a), {t['surface-2']} 0 65%, {t['indicator']} 85%, {t['surface-2']} 100%) border-box !important;"
                   f"border:2px solid transparent !important;border-left:none !important;animation:spin 2s linear infinite}}\n")
css = """@property --a{syntax:'<angle>';inherits:false;initial-value:0deg}
@keyframes spin{to{--a:360deg}}
@keyframes pulse{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.25);opacity:.75}}
.pulse{animation:pulse 1.6s ease-in-out infinite}
@media (prefers-reduced-motion: reduce){[class^=sweep-],.pulse{animation:none !important}}
""" + css_sweeps

L = T["themes"]["light"]
body = f'''<div class="gk" data-ui="theme" style="width:100%;box-sizing:border-box;padding:36px;background:{L["bg"]};color:{L["text"]};display:flex;flex-direction:column;gap:22px">
<div style="display:flex;align-items:flex-end;justify-content:space-between;gap:24px">
<div style="display:flex;flex-direction:column;gap:6px"><h1 style="font-size:28px;font-weight:600">This is our theme</h1>
<p style="margin:0;font-size:14px;color:{L["text-2"]};max-width:760px">One palette for everyone, built from the logo green ({T["brand"]}) on pearl and slate. <strong style="color:{L["text"]}">No pure white or black anywhere:</strong> light themes sit on pearl, dark themes on dark slate, and text is slate ink or pearl. Light, dark and two high-contrast versions. Every colour pair we use for text passes WCAG AA, and state is never shown by colour alone: each status has its own icon and word. Source of truth: <span class="mono" style="font-size:13px">design/tokens.json</span>.</p></div>
<div style="display:flex;align-items:center;gap:10px"><span style="width:44px;height:44px;border-radius:4px;background:{T["brand"]}"></span><span style="font-size:12px;color:{L["text-2"]}">Brand green<br><span class="mono">{T["brand"]}</span><br>logo only</span></div>
</div>
<div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px">{"".join(theme_col(th) for th in T["themes"])}</div>
<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px">{cvd_block("light")}{cvd_block("dark")}</div>
<div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;font-size:13px;color:{L["text-2"]}">
<p style="margin:0"><strong style="color:{L["text"]}">Status colours step in lightness</strong> (light: warning, then error, success, info, from light to dark), so they stay apart in greyscale and for red-green colour blindness. Error and Recording are both red on purpose; one is a "!" and the other a dot.</p>
<p style="margin:0"><strong style="color:{L["text"]}">Status messages</strong> use normal text on a soft tint next to the icon. The strong status colours are only for icons, dots and badges.</p>
<p style="margin:0"><strong style="color:{L["text"]}">Activity on the edge tab</strong> uses the theme's indicator colour: status is a small badge on the tab's outer corner and the arrow always stays: a green light sweeps around the tab plus a steady green dot while running, a green tick for 3 s when done, a pulsing red dot while recording, an amber "!" badge on error. With reduced motion, the sweep becomes a still ring. The Edge tab board shows each state up close.</p>
</div>
</div>'''
open('' + __import__('os').path.dirname(__import__('os').path.abspath(__file__)) + '/Theme.dc.html', 'w').write(
    page("giskard theme", body, css, props='{"$preview":{"width":1280,"height":1500}}'))
print("ok")
