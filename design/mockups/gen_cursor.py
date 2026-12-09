"""Cursor board: the owl talon that shows while giskard drives the mouse (for review, 2026-12-09).
Three talon variants at 24/32/48 px, light and dark desktops, colour-blind previews, Windows (system
cursor swap) vs GNOME Wayland (a talon badge that rides beside the person's own arrow), hover and
click feedback, reduce motion. Mockup only: nothing is built yet."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page

L, D = T["themes"]["light"], T["themes"]["dark"]
G = T["brand"]; CLAW = "#1E252D"; EDGE = "#10151B"; WHITE = "#FFFFFF"

def cap(x1, y1, x2, y2, w):
    n = math.hypot(x2 - x1, y2 - y1); a = math.degrees(math.atan2(y2 - y1, x2 - x1))
    return ("rect", f'x="{x1:.2f}" y="{y1 - w / 2:.2f}" width="{n:.2f}" height="{w}" rx="{w / 2}" transform="rotate({a:.1f} {x1} {y1})"')

# 32-unit grid; the click point (hotspot) is (2, 2) in every variant. (role, kind, geometry)
CLAW_HOOK = "M2 2 C9.4 2.6 16 6.6 19 13.4 L13.4 18.6 C11.6 11.4 7.6 5.6 2 2 Z"
SHAPES = {
    "hook": [("body",) + cap(13.2, 13.6, 27.4, 27.6, 9.6), ("claw", "path", CLAW_HOOK)],
    "arrow": [("body", "path", "M2 2 C8.5 5.5 15 11 19.5 18.5 L12.8 18.8 C14.8 21.6 16.2 24.6 16.8 28.2 C17 29.4 16.2 30.2 15 30.3 "
               "L13.8 30.4 C12.8 30.5 12.1 29.9 11.9 28.9 C11.3 25.8 10.2 23.4 8.4 21.3 L3.8 25.2 C4.6 16.6 4.2 8.6 2 2 Z"),
              ("claw", "path", "M2 2 C6.2 4.3 9.6 7 12.2 9.8 C9.6 10.2 6.6 11.2 3.7 12.8 C3.5 9 3 5.4 2 2 Z")],
    "foot": [("body", "circle", 'cx="20" cy="20" r="6.6"'), ("body",) + cap(20, 20, 9.4, 9.4, 5.6),
             ("body",) + cap(20, 20, 22.6, 6.2, 5.0), ("body",) + cap(20, 20, 6.2, 22.6, 5.0), ("body",) + cap(20, 20, 27.6, 27.6, 5.0),
             ("claw", "path", "M2 2 C6.4 2.6 9.8 4.8 11.8 8 L8 11.8 C4.8 9.8 2.6 6.4 2 2 Z"),
             ("claw", "path", "M22 5.6 C22.6 3.4 24 1.9 26 1.2 C25.8 3.6 25.6 5.8 25.2 7.6 Z"),
             ("claw", "path", "M5.6 22 C3.4 22.6 1.9 24 1.2 26 C3.6 25.8 5.8 25.6 7.6 25.2 Z"),
             ("claw", "path", "M27 25.4 C29 26.6 30.6 28.4 31.4 31 C29 30.6 27 29.6 25.4 28.2 Z")],
    # the person's own pointer, for the GNOME and hand-back scenes
    "sysarrow": [("body", "path", "M2 2 L2 24.5 L7.4 19.6 L10.8 27.4 L14.4 25.8 L11 18.2 L18.2 18.2 Z")],
}
SCALES = {"hook": "M17.6 22.6 L22.4 17.8 M21.4 26.4 L26.2 21.6", "arrow": "M12.5 25.3 L15.7 24.5"}
VARIANTS = [
    ("hook", "A · Single talon", "One hooked claw on a scaly toe. Reads as a talon at every size; one sharp tip, so the click point is never in doubt.", True),
    ("arrow", "B · Talon arrow", "The familiar arrow, its tip a dark claw. Easiest to aim with, but at 24 px it reads as a green arrow more than a talon.", False),
    ("foot", "C · Owl foot", "The whole foot, four toes. The most owl, but busy at 24 px, and four claw tips blur which one clicks.", False),
]
MONO = dict(fill=WHITE, claw=EDGE, edge=EDGE, halo=WHITE)       # shape only: no colour at all

def _el(kind, geo, attrs):
    return f'<path d="{geo}" {attrs}/>' if kind == "path" else f'<{kind} {geo} {attrs}/>'

def glyph(v, S, fill=G, claw=CLAW, edge=EDGE, halo=WHITE):
    """The talon's SVG group in grid units: 0.75 px dark edge, 1 px white halo, then the fills (works on any background)."""
    u = 34 / S
    sh = SHAPES[v]
    g = "".join(_el(k, geo, f'fill="{edge}" stroke="{edge}" stroke-width="{3.5 * u:.2f}" stroke-linejoin="round"') for _, k, geo in sh)
    g += "".join(_el(k, geo, f'fill="{halo}" stroke="{halo}" stroke-width="{2 * u:.2f}" stroke-linejoin="round"') for _, k, geo in sh)
    g += "".join(_el(k, geo, f'fill="{fill if r == "body" else claw}"') for r, k, geo in sh)
    if v in SCALES:
        g += f'<path d="{SCALES[v]}" stroke="{halo}" stroke-width="{max(u, 1.3):.2f}" stroke-linecap="round" fill="none"/>'
    return g

def cursor(v, S, ui=None, rot=0, under="", over="", filt=None, **kw):
    g = glyph(v, S, **kw)
    if rot: g = f'<g transform="rotate({rot} 2 2)">{g}</g>'
    if filt: g = f'<g filter="url(#{filt})">{g}</g>'
    d = f' data-ui="{ui}"' if ui else ""
    return f'<svg{d} width="{S}" height="{S}" viewBox="-1 -1 34 34" style="display:block;overflow:visible">{under}{g}{over}</svg>'

def sysarrow(S, gnome=True):
    """The person's own pointer: Adwaita-style black on GNOME, white on Windows."""
    return cursor("sysarrow", S, fill=EDGE if gnome else WHITE, edge=WHITE if gnome else EDGE, halo=WHITE if gnome else EDGE)

def ring(S, r_px=7, w_px=1.5, colour=None, opacity=1.0):
    u = 34 / S; c = colour or L["focus"]; r_px *= S / 32    # ring grows with the pointer size
    return (f'<circle cx="2" cy="2" r="{r_px * u:.2f}" fill="none" stroke="{WHITE}" stroke-width="{(w_px + 2) * u:.2f}" opacity="{opacity}"/>'
            f'<circle cx="2" cy="2" r="{r_px * u:.2f}" fill="none" stroke="{c}" stroke-width="{w_px * u:.2f}" opacity="{opacity}"/>')

def badge(S=16, ui=None):
    """GNOME: a 16 px green disc with the white claw, riding below-right of the person's arrow."""
    d = f' data-ui="{ui}"' if ui else ""
    return (f'<svg{d} width="{S}" height="{S}" viewBox="0 0 20 20" style="display:block">'
            f'<circle cx="10" cy="10" r="9.6" fill="{EDGE}"/><circle cx="10" cy="10" r="8.8" fill="{WHITE}"/><circle cx="10" cy="10" r="7.8" fill="{G}"/>'
            f'<g transform="translate(4.2 3.6) scale(0.62)"><path d="{CLAW_HOOK}" fill="{WHITE}"/></g></svg>')

def hotspot_zoom(v, theme):
    """32 px cursor at 6x on its pixel grid, the click point marked."""
    t = T["themes"][theme]; z = 6; S = 32
    grid = (f'background-image:linear-gradient({t["border"]} 1px,transparent 1px),linear-gradient(90deg,{t["border"]} 1px,transparent 1px);'
            f'background-size:{z}px {z}px;background-color:{t["surface"]}')
    hx = hy = 3 / 34 * S * z
    mark = (f'<div style="position:absolute;left:{hx - 9}px;top:{hy - 9}px;width:18px;height:18px;border:2px solid {t["focus"]};border-radius:50%;box-sizing:border-box"></div>'
            f'<div style="position:absolute;left:{hx + 14}px;top:{hy - 9}px;font-size:11px;color:{t["focus"]};font-weight:600;white-space:nowrap">click point = claw tip</div>')
    return (f'<div style="position:relative;width:{S * z}px;height:{S * z}px;{grid};border-radius:4px">'
            f'<div style="position:absolute;inset:0">{cursor(v, S * z)}</div>{mark}</div>')

# ---------------------------------------------------------------- desktop scene pieces
def desk(theme, w, h, inner, label=None):
    t = T["themes"][theme]
    bg = "#C9CEC4" if theme == "light" else "#0C1015"
    lab = (f'<div style="position:absolute;left:8px;top:6px;font-size:11px;color:{t["text2"]}">{label}</div>' if label else "")
    return (f'<div data-theme="{theme}" style="position:relative;width:{w}px;height:{h}px;background:{bg};border-radius:6px;overflow:hidden">'
            f'<div style="position:absolute;left:16px;top:26px;right:16px;bottom:14px;background:{t["surface"]};border:1px solid {t["border"]};border-radius:12px">'
            f'<div style="position:absolute;left:14px;top:12px;width:46%;height:8px;border-radius:4px;background:{t["surface-2"]}"></div>'
            f'<div style="position:absolute;left:14px;top:28px;width:62%;height:8px;border-radius:4px;background:{t["surface-2"]}"></div>'
            f'<div style="position:absolute;right:16px;bottom:14px;padding:5px 14px;border-radius:6px;background:{t["accent"]};color:{t["on-accent"]};font-size:13px;font-weight:600">Save</div>'
            f'</div>{lab}{inner}</div>')

def at(x, y, svg, hot=3 / 34, S=32):
    """Place a cursor so its click point lands on (x, y)."""
    o = hot * S
    return f'<div style="position:absolute;left:{x - o:.1f}px;top:{y - o:.1f}px">{svg}</div>'

def card(theme, inner, pad="16px 18px", gap=12):
    t = T["themes"][theme]
    return (f'<section style="background:{t["surface"]};color:{t["text"]};padding:{pad};border-radius:10px;display:flex;flex-direction:column;gap:{gap}px">{inner}</section>')

def h2(s): return f'<h2 style="font-size:17px;font-weight:600">{s}</h2>'
def p(s, c=L["text-2"], mw=1180): return f'<p style="margin:0;font-size:13px;color:{c};line-height:1.45;max-width:{mw}px">{s}</p>'
def small(s, c=L["text-2"]): return f'<div style="font-size:11px;color:{c};text-align:center">{s}</div>'

FILTERS = """<svg width="0" height="0" style="position:absolute"><defs>
<filter id="cb-protan" color-interpolation-filters="linearRGB"><feColorMatrix type="matrix" values="0.152286 1.052583 -0.204868 0 0  0.114503 0.786281 0.099216 0 0  -0.003882 -0.048116 1.051998 0 0  0 0 0 1 0"/></filter>
<filter id="cb-deutan" color-interpolation-filters="linearRGB"><feColorMatrix type="matrix" values="0.367322 0.860646 -0.227968 0 0  0.280085 0.672501 0.047413 0 0  -0.011820 0.042940 0.968881 0 0  0 0 0 1 0"/></filter>
<filter id="cb-tritan" color-interpolation-filters="linearRGB"><feColorMatrix type="matrix" values="1.255528 -0.076749 -0.178779 0 0  -0.078411 0.930809 0.147602 0 0  0.004733 0.691367 0.303900 0 0  0 0 0 1 0"/></filter>
<filter id="cb-mono" color-interpolation-filters="linearRGB"><feColorMatrix type="saturate" values="0"/></filter>
</defs></svg>"""

# ---------------------------------------------------------------- sections
def variant_card(v, name, note, rec):
    t = L
    sizes = "".join(f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px"><div style="height:52px;display:flex;align-items:center">{cursor(v, S, ui=f"talon-{v}-{S}")}</div>{small(f"{S} px")}</div>' for S in (24, 32, 48))
    strip = lambda th: (f'<div style="display:flex;gap:22px;align-items:center;justify-content:center;padding:12px;border-radius:6px;background:{"#C9CEC4" if th == "light" else "#0C1015"}">'
                        + "".join(cursor(v, S) for S in (24, 32, 48)) + "</div>")
    tag = (f'<span style="font-size:11px;font-weight:600;color:{t["on-accent"]};background:{t["accent"]};padding:2px 8px;border-radius:10px;margin-left:8px">Recommended</span>' if rec else "")
    return card("light", f'''<div style="display:flex;align-items:center"><h2 style="font-size:17px;font-weight:600">{name}</h2>{tag}</div>
{p(note, mw=360)}
<div style="display:flex;gap:18px;align-items:flex-end;justify-content:center">{sizes}</div>
{strip("light")}{strip("dark")}
<div style="display:flex;justify-content:center">{hotspot_zoom(v, "light")}</div>
{small("32 px at 6x on its pixel grid. HiDPI 2x is the same drawing at 48, 64 and 96 device px")}''')

def cb_row(v, name):
    cells = [("As drawn", None, {}), ("Protanopia", "cb-protan", {}), ("Deuteranopia", "cb-deutan", {}),
             ("Tritanopia", "cb-tritan", {}), ("Greyscale", "cb-mono", {}), ("Shape only (high contrast)", None, MONO)]
    out = f'<div style="font-size:14px;font-weight:600;align-self:center">{name}</div>'
    for _, f, kw in cells:
        out += (f'<div style="display:flex;gap:10px;align-items:center;justify-content:center;padding:10px;border-radius:6px;background:#C9CEC4">{cursor(v, 32, filt=f, **kw)}</div>'
                f'<div style="display:flex;gap:10px;align-items:center;justify-content:center;padding:10px;border-radius:6px;background:#0C1015">{cursor(v, 32, filt=f, **kw)}</div>')
    return out

def os_scene(theme, kind, w=250, h=150):
    x, y = w - 64, h - 32       # over the Save button
    if kind == "you":
        c = at(x, y, sysarrow(32, gnome=False))
    elif kind == "win":
        c = at(x, y, cursor("hook", 32, ui="cursor-windows"))
    elif kind == "gnome-you":
        c = at(x, y, sysarrow(32))
    else:
        c = at(x, y, sysarrow(32)) + f'<div style="position:absolute;left:{x + 13}px;top:{y + 15}px">{badge(16, ui="cursor-badge")}</div>'
    return desk(theme, w, h, c)

def feedback_frame(label, ms, inner_svg, theme="light", S=48):
    t = T["themes"][theme]
    return (f'<div style="display:flex;flex-direction:column;gap:6px;align-items:center">'
            f'<div style="position:relative;width:150px;height:120px;border-radius:6px;background:{"#C9CEC4" if theme == "light" else "#0C1015"}">'
            f'<div style="position:absolute;left:30px;top:52px;width:96px;height:30px;border-radius:6px;background:{t["accent"]}"></div>'
            f'{at(48, 64, inner_svg, S=S)}</div>'
            f'<div style="font-size:12px;font-weight:600;color:{L["text"]}">{label}</div>{small(ms)}</div>')

def feedback():
    S = 48
    moving = cursor("hook", S, ui="cursor-moving")
    hover = cursor("hook", S, under=ring(S), ui="cursor-hover")
    click1 = cursor("hook", S, rot=-10, under=ring(S, 7, 2.5), ui="cursor-click")
    click2 = cursor("hook", S, rot=-10, under=ring(S, 11, 1.5, opacity=0.5))
    drag = cursor("hook", S, rot=-10, under=ring(S), ui="cursor-drag")
    rm_click = cursor("hook", S, under=ring(S, 7, 2.5), ui="cursor-click-reduced")
    gn_click = sysarrow(S)
    frames = (feedback_frame("Moving", "glides to the target", moving) + feedback_frame("Over target", "ring = found it", hover)
              + feedback_frame("Click", "0 to 80 ms: claw curls 10°", click1) + feedback_frame("Click", "80 to 160 ms: ring fades out", click2)
              + feedback_frame("Drag", "claw stays curled", drag))
    rm = feedback_frame("Over target", "ring", hover) + feedback_frame("Click", "ring thickens 160 ms, no curl", rm_click) + feedback_frame("Drag", "ring stays", cursor("hook", S, under=ring(S)))
    gn = (f'<div style="display:flex;flex-direction:column;gap:6px;align-items:center"><div style="position:relative;width:150px;height:120px;border-radius:6px;background:#C9CEC4">'
          f'<div style="position:absolute;left:30px;top:52px;width:96px;height:30px;border-radius:6px;background:{L["accent"]}"></div>'
          f'{at(48, 64, cursor("sysarrow", 32, fill=EDGE, edge=WHITE, halo=WHITE, under=ring(32, 7, 2.5)))}'
          f'<div style="position:absolute;left:61px;top:79px">{badge(16)}</div></div>'
          f'<div style="font-size:12px;font-weight:600;color:{L["text"]}">GNOME click</div>{small("same ring, drawn by the badge")}</div>')
    return card("light", f'''{h2("Hover and click feedback (shown at 48 px)")}
{p("The claw tip never leaves the click point: the curl turns the talon around its own tip. Only a click and a drag move anything; hovering adds one thin ring (focus blue) so you can see what giskard is about to press.")}
<div style="display:flex;gap:18px;flex-wrap:wrap">{frames}</div>
<div style="display:flex;gap:40px;align-items:flex-start;margin-top:6px">
<div style="display:flex;flex-direction:column;gap:8px"><div style="font-size:14px;font-weight:600">Reduce motion on (GNOME "Animations" off, Windows "Animation effects" off)</div>
<div style="display:flex;gap:18px">{rm}</div>{small("No curl, no fade: the ring just thickens for 160 ms, then thins again.")}</div>
<div style="display:flex;flex-direction:column;gap:8px"><div style="font-size:14px;font-weight:600">On GNOME</div><div style="display:flex;gap:18px">{gn}</div></div></div>''')

def os_panel():
    win = card("light", f'''{h2("Windows: the talon replaces the system pointer while giskard drives")}
<div style="display:flex;gap:12px;align-items:flex-start">
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("light", "you")}{small("You: your own pointer")}</div>
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("light", "win")}{small("giskard drives: talon, arrow, hand and I-beam all become the talon")}</div>
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("dark", "win")}{small("Same on a dark desktop")}</div></div>
{p("How: <span class=mono>SetSystemCursor</span> with one .cur file (32, 48, 64, 96 and 128 px; Windows picks the size for the display scale and your pointer size setting). "
   "Put back with <span class=mono>SystemParametersInfo(SPI_SETCURSORS)</span> the moment a job ends, pauses because you touched the mouse, or Stop everything is pressed, "
   "and again when the service starts, so a crash can never leave you with a talon. Feasibility: easy, a few lines; tested on <span class=mono>windows-latest</span> CI by reading the cursor handle back, plus the VM checklist.")}''')
    gn = card("light", f'''{h2("GNOME Wayland: your arrow stays, a talon badge rides beside it")}
<div style="display:flex;gap:12px;align-items:flex-start">
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("light", "gnome-you")}{small("You: your own pointer")}</div>
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("light", "gnome")}{small("giskard drives: 16 px badge below-right of the tip")}</div>
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("dark", "gnome")}{small("Same on a dark desktop")}</div></div>
{p("Why a badge: Wayland lets no app change the global pointer. How: a tiny click-through window (Qt under XWayland, override-redirect, empty input shape), the same trick the edge panel spike proved. "
   "giskard already knows where the pointer is, because it puts it there with the portal's absolute moves, so the badge follows each move step with no tracking. "
   "Feasibility: likely, needs a short spike to measure. Limits to check: about one frame of lag behind the pointer; it sits under GNOME's own top bar, menus and the overview; "
   "with fractional scaling XWayland may blur it, so it is drawn at 2x. Not chosen: a GNOME Shell extension (could swap the real pointer, but it is one more thing to install and breaks with GNOME releases).")}''')
    return win + gn

if __name__ == "__main__":
    vcards = "".join(variant_card(*v) for v in VARIANTS)
    cb = "".join(cb_row(v, n) for v, n, _, _ in VARIANTS)
    heads = "".join(f'<div style="grid-column:span 2;font-size:12px;font-weight:600;text-align:center">{h}</div>' for h in
                    ("As drawn", "Protanopia", "Deuteranopia", "Tritanopia", "Greyscale", "Shape only (high contrast)"))
    body = f'''{FILTERS}<div class="gk" data-theme="light" style="width:1280px;box-sizing:border-box;padding:24px;background:{L["bg"]};color:{L["text"]};display:flex;flex-direction:column;gap:20px">
<div><h1 style="font-size:22px;font-weight:600">Pointer while giskard drives: an owl talon (for review, pick one)</h1>
{p("While giskard has the mouse, the pointer becomes an owl talon, so you can tell at a glance who is in control. The moment you move the mouse, giskard pauses and your own pointer is back at once (no fade). "
   "Every variant is the brand green #468C4E with a dark claw, a 1 px white halo and a 0.75 px dark edge, so it reads on light, dark and busy desktops. The claw tip is always the click point. "
   "Real sizes 24, 32 and 48 px (1 CSS px = 1 logical px).")}</div>
<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:20px">{vcards}</div>
{card("light", h2("Colour-blind safe: the shape carries it, colour is a bonus") + p("Each variant through colour-blindness simulations (Machado 2009) and greyscale, on light and dark. The talon shape, dark claw and white halo stay distinct in every one. With a high contrast theme on, giskard uses the shape-only version (white and black, like the system pointer).") +
      f'<div style="display:grid;grid-template-columns:130px repeat(12,1fr);gap:6px 6px;align-items:center"><div></div>{heads}{cb}</div>')}
{os_panel()}
{feedback()}
</div>'''
    html = page("giskard pointer: owl talon", body, props='{"$preview":{"width":1280,"height":2600}}')
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Cursor.dc.html"), "w").write(html)
    print("ok", len(html))
