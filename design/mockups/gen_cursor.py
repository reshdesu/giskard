"""Cursor board: the owl foot that shows while giskard drives the mouse (for review, 2026-12-09).
Owl foot pointer variants (round 2, traced from the person's photos) at 24/32/48 px, light and dark desktops, colour-blind previews, Windows (system
cursor swap) vs GNOME Wayland (a claw badge that rides beside the person's own arrow), hover and
click feedback, reduce motion. Mockup only: nothing is built yet."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page

L, D = T["themes"]["light"], T["themes"]["dark"]
G = T["brand"]; CLAW = "#1E252D"; EDGE = "#10151B"; WHITE = "#FFFFFF"

# ---------------------------------------------------------------- the owl foot, traced
# Traced over the person's reference photo of a great horned owl's foot (overlay, 447 px photo coords):
# zygodactyl, four toes in an X, each a chain of bumpy pads, ending in a dark, strongly hooked claw.
PALM = [(212, 250, 46), (180, 262, 34), (248, 262, 34)]
TOES = [([(168, 238, 27), (161, 187, 25), (154, 137, 19), (152, 98, 19)], (149, 22), -0.16),   # (pads palm->out, claw tip, hook)
        ([(238, 190, 22), (260, 152, 20), (281, 124, 16), (305, 96, 19)], (356, 30), 0.20),
        ([(262, 272, 21), (287, 286, 17), (312, 301, 17)], (373, 342), 0.16),
        ([(150, 298, 19), (136, 322, 16), (126, 346, 16)], (106, 400), -0.18)]

def claw_path(B, T, w, bend):
    """Hooked claw from base centre B to tip T, base width w; bend bulges it sideways (fraction of length)."""
    bx, by = B; tx, ty = T; dx, dy = tx - bx, ty - by; n = math.hypot(dx, dy); ux, uy = dx / n, dy / n; nx, ny = uy, -ux
    bl = (bx + nx * w / 2, by + ny * w / 2); br = (bx - nx * w / 2, by - ny * w / 2); o = bend * n
    c1 = (bl[0] + ux * n * 0.3 + nx * o, bl[1] + uy * n * 0.3 + ny * o); c2 = (tx - ux * n * 0.2 + nx * o * 1.1, ty - uy * n * 0.2 + ny * o * 1.1)
    i1 = (tx - ux * n * 0.3 + nx * o * 0.75, ty - uy * n * 0.3 + ny * o * 0.75); i2 = (br[0] + ux * n * 0.35 + nx * o * 0.5, br[1] + uy * n * 0.35 + ny * o * 0.5)
    f = lambda p: f"{p[0]:.2f} {p[1]:.2f}"
    return f"M{f(bl)} C{f(c1)} {f(c2)} {f(T)} C{f(i1)} {f(i2)} {f(br)} Z"

def _xf(p, ang, rm, c=(212, 250)):
    a = math.radians(ang); x, y = p[0] - c[0], p[1] - c[1]
    q = (c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a))
    return q + (p[2] * rm,) if len(p) > 2 else q

def tune(toes, keep, claw_k, bend_k=1.0):
    """keep[i] pads on toe i; claw_k[i] scales its claw; bend_k deepens every hook."""
    out = []
    for (pads, tip, bend), k, ck in zip(toes, keep, claw_k):
        x, y, _ = pads[-1]; p = pads[:k]; lx, ly, _ = p[-1]
        out.append((p, (lx + (tip[0] - x) * ck, ly + (tip[1] - y) * ck), bend * bend_k))
    return out

FEET = {   # variant: (palm, toes, turn in degrees, pad size, link width); toe 0's claw is the click point
    "foot": (PALM, tune(TOES, [4, 4, 3, 3], [1.4, 0.8, 0.85, 0.85], 1.25), -30, 1.25, 0.68),
    "chunky": ([(212, 250, 46), (184, 262, 36), (244, 262, 36)], tune(TOES, [3, 3, 2, 2], [1.9, 1.2, 1.3, 1.3], 1.7), -30, 1.65, 0.68),
}

def _foot(v):
    """Body (green) and claw (dark) elements in 32-unit grid coords, plus the hotspot."""
    palm, toes, ang, rm, link = FEET[v]
    P = [_xf(p, ang, rm) for p in palm]
    T = [([_xf(p, ang, rm) for p in pads], _xf(tip, ang, 1), bend) for pads, tip, bend in toes]
    circ = P + [p for pads, _, _ in T for p in pads]
    xs = [x - r for x, y, r in circ] + [t[0] for _, t, _ in T]; xe = [x + r for x, y, r in circ] + [t[0] for _, t, _ in T]
    ys = [y - r for x, y, r in circ] + [t[1] for _, t, _ in T]; ye = [y + r for x, y, r in circ] + [t[1] for _, t, _ in T]
    k = 30.5 / max(max(xe) - min(xs), max(ye) - min(ys)); ox, oy = min(xs), min(ys)
    g = lambda x, y: ((x - ox) * k + 0.75, (y - oy) * k + 0.75)
    body, claws = [], []
    for x, y, r in P:
        cx, cy = g(x, y); body.append(("circle", f'cx="{cx:.2f}" cy="{cy:.2f}" r="{r * k:.2f}"'))
    for pads, tip, bend in T:
        pts = [(P[0][0], P[0][1], pads[0][2])] + pads
        for (x1, y1, r1), (x2, y2, r2) in zip(pts, pts[1:]):
            (a1, b1), (a2, b2) = g(x1, y1), g(x2, y2)
            n = math.hypot(a2 - a1, b2 - b1); w = 2 * min(r1, r2) * k * link; an = math.degrees(math.atan2(b2 - b1, a2 - a1))
            body.append(("rect", f'x="{a1:.2f}" y="{b1 - w / 2:.2f}" width="{n:.2f}" height="{w:.2f}" rx="{w / 2:.2f}" transform="rotate({an:.1f} {a1:.2f} {b1:.2f})"'))
        for x, y, r in pads:
            cx, cy = g(x, y); body.append(("circle", f'cx="{cx:.2f}" cy="{cy:.2f}" r="{r * k:.2f}"'))
        x, y, r = pads[-1]; dx, dy = tip[0] - x, tip[1] - y; n = math.hypot(dx, dy)
        claws.append(("path", claw_path(g(x + dx / n * r * 0.25, y + dy / n * r * 0.25), g(*tip), r * k * 1.55, bend)))
    return body, claws, g(*T[0][1])

SHAPES, HOT = {}, {}
for _v in FEET:
    _b, _c, HOT[_v] = _foot(_v)
    SHAPES[_v] = [("claw",) + e for e in _c] + [("body",) + e for e in _b]     # claws first: they grow out from under the pads
# the person's own pointer, for the GNOME and hand-back scenes
SHAPES["sysarrow"] = [("body", "path", "M2 2 L2 24.5 L7.4 19.6 L10.8 27.4 L14.4 25.8 L11 18.2 L18.2 18.2 Z")]; HOT["sysarrow"] = (2, 2)
VARIANTS = [
    ("foot", "A · Owl foot", "Traced from your photo: four padded toes in an X, dark hooked claws. The front claw is the longest and its tip is the click point.", True),
    ("chunky", "B · Chunky talon", "The same foot drawn like the cartoon: fatter toes, bigger, deeper hooks. Reads better at 24 px, less like a real owl.", False),
]
REC = "foot"
MONO = dict(fill=WHITE, claw=EDGE, edge=EDGE, halo=WHITE)       # shape only: no colour at all

def _el(kind, geo, attrs):
    return f'<path d="{geo}" {attrs}/>' if kind == "path" else f'<{kind} {geo} {attrs}/>'

def glyph(v, S, fill=G, claw=CLAW, edge=EDGE, halo=WHITE):
    """The pointer's SVG in grid units: 0.75 px dark edge, 1 px white halo, then the fills (works on any background)."""
    u = 34 / S
    sh = SHAPES[v]
    g = "".join(_el(k, geo, f'fill="{edge}" stroke="{edge}" stroke-width="{3.5 * u:.2f}" stroke-linejoin="round"') for _, k, geo in sh)
    g += "".join(_el(k, geo, f'fill="{halo}" stroke="{halo}" stroke-width="{2 * u:.2f}" stroke-linejoin="round"') for _, k, geo in sh)
    g += "".join(_el(k, geo, f'fill="{fill if r == "body" else claw}"') for r, k, geo in sh)
    return g

def ring(v, S, r_px=7, w_px=1.5, opacity=1.0):
    """Target ring around the click point; grows with the pointer size."""
    u = 34 / S; c = L["focus"]; r_px *= S / 32; hx, hy = HOT[v]
    return (f'<circle cx="{hx:.2f}" cy="{hy:.2f}" r="{r_px * u:.2f}" fill="none" stroke="{WHITE}" stroke-width="{(w_px + 2) * u:.2f}" opacity="{opacity}"/>'
            f'<circle cx="{hx:.2f}" cy="{hy:.2f}" r="{r_px * u:.2f}" fill="none" stroke="{c}" stroke-width="{w_px * u:.2f}" opacity="{opacity}"/>')

def cursor(v, S, ui=None, rot=0, rings=None, filt=None, **kw):
    g = glyph(v, S, **kw)
    hx, hy = HOT[v]
    if rot: g = f'<g transform="rotate({rot} {hx:.2f} {hy:.2f})">{g}</g>'
    if filt: g = f'<g filter="url(#{filt})">{g}</g>'
    under = ring(v, S, *rings) if rings else ""
    d = f' data-ui="{ui}"' if ui else ""
    return f'<svg{d} width="{S}" height="{S}" viewBox="-1 -1 34 34" style="display:block;overflow:visible">{under}{g}</svg>'

def sysarrow(S, gnome=True, rings=None):
    """The person's own pointer: Adwaita-style black on GNOME, white on Windows."""
    return cursor("sysarrow", S, rings=rings, fill=EDGE if gnome else WHITE, edge=WHITE if gnome else EDGE, halo=WHITE if gnome else EDGE)

def badge(S=16, ui=None):
    """GNOME: a 16 px green disc with one white hooked claw, riding below-right of the person's arrow."""
    d = f' data-ui="{ui}"' if ui else ""
    return (f'<svg{d} width="{S}" height="{S}" viewBox="0 0 20 20" style="display:block">'
            f'<circle cx="10" cy="10" r="9.6" fill="{EDGE}"/><circle cx="10" cy="10" r="8.8" fill="{WHITE}"/><circle cx="10" cy="10" r="7.8" fill="{G}"/>'
            f'<path d="{claw_path((12.6, 15.2), (6.2, 4.4), 5.2, -0.22)}" fill="{WHITE}"/></svg>')

def hotspot_zoom(v, theme):
    """32 px pointer at 6x on its pixel grid, the click point marked."""
    t = T["themes"][theme]; z = 6; S = 32
    grid = (f'background-image:linear-gradient({t["border"]} 1px,transparent 1px),linear-gradient(90deg,{t["border"]} 1px,transparent 1px);'
            f'background-size:{z}px {z}px;background-color:{t["surface"]}')
    hx, hy = ((HOT[v][0] + 1) / 34 * S * z, (HOT[v][1] + 1) / 34 * S * z)
    mark = (f'<div style="position:absolute;left:{hx - 9:.1f}px;top:{hy - 9:.1f}px;width:18px;height:18px;border:2px solid {t["focus"]};border-radius:50%;box-sizing:border-box"></div>'
            f'<div style="position:absolute;left:{hx - 4:.1f}px;top:{S * z + 6}px;font-size:11px;color:{t["focus"]};font-weight:600;white-space:nowrap">&#8593; click point = front claw tip</div>')
    return (f'<div style="position:relative;width:{S * z}px;height:{S * z + 22}px">'
            f'<div style="position:absolute;left:0;top:0;width:{S * z}px;height:{S * z}px;{grid};border-radius:4px"></div>'
            f'<div style="position:absolute;left:0;top:0">{cursor(v, S * z)}</div>{mark}</div>')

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

def at(x, y, svg, v="sysarrow", S=32):
    """Place a pointer so its click point lands on (x, y)."""
    ox, oy = ((HOT[v][0] + 1) / 34 * S, (HOT[v][1] + 1) / 34 * S)
    return f'<div style="position:absolute;left:{x - ox:.1f}px;top:{y - oy:.1f}px">{svg}</div>'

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
{p(note, mw=560)}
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
        c = at(x, y, cursor(REC, 32, ui="cursor-windows"), REC)
    elif kind == "gnome-you":
        c = at(x, y, sysarrow(32))
    else:
        c = at(x, y, sysarrow(32)) + f'<div style="position:absolute;left:{x + 13}px;top:{y + 15}px">{badge(16, ui="cursor-badge")}</div>'
    return desk(theme, w, h, c)

def feedback_frame(label, ms, inner_svg, theme="light", S=48, v=None):
    v = v or REC
    t = T["themes"][theme]
    return (f'<div style="display:flex;flex-direction:column;gap:6px;align-items:center">'
            f'<div style="position:relative;width:150px;height:120px;border-radius:6px;background:{"#C9CEC4" if theme == "light" else "#0C1015"}">'
            f'<div style="position:absolute;left:30px;top:52px;width:96px;height:30px;border-radius:6px;background:{t["accent"]}"></div>'
            f'{at(48, 64, inner_svg, v, S)}</div>'
            f'<div style="font-size:12px;font-weight:600;color:{L["text"]}">{label}</div>{small(ms)}</div>')

def feedback():
    S = 48
    moving = cursor(REC, S, ui="cursor-moving")
    hover = cursor(REC, S, rings=(7,), ui="cursor-hover")
    click1 = cursor(REC, S, rot=-10, rings=(7, 2.5), ui="cursor-click")
    click2 = cursor(REC, S, rot=-10, rings=(11, 1.5, 0.5))
    drag = cursor(REC, S, rot=-10, rings=(7,), ui="cursor-drag")
    rm_click = cursor(REC, S, rings=(7, 2.5), ui="cursor-click-reduced")
    gn_click = sysarrow(S)
    frames = (feedback_frame("Moving", "glides to the target", moving) + feedback_frame("Over target", "ring = found it", hover)
              + feedback_frame("Click", "0 to 80 ms: foot grips, turns 10°", click1) + feedback_frame("Click", "80 to 160 ms: ring fades out", click2)
              + feedback_frame("Drag", "foot stays gripped", drag))
    rm = feedback_frame("Over target", "ring", hover) + feedback_frame("Click", "ring thickens 160 ms, no turn", rm_click) + feedback_frame("Drag", "ring stays", cursor(REC, S, rings=(7,)))
    gn = (f'<div style="display:flex;flex-direction:column;gap:6px;align-items:center"><div style="position:relative;width:150px;height:120px;border-radius:6px;background:#C9CEC4">'
          f'<div style="position:absolute;left:30px;top:52px;width:96px;height:30px;border-radius:6px;background:{L["accent"]}"></div>'
          f'{at(48, 64, sysarrow(32, rings=(7, 2.5)))}'
          f'<div style="position:absolute;left:61px;top:79px">{badge(16)}</div></div>'
          f'<div style="font-size:12px;font-weight:600;color:{L["text"]}">GNOME click</div>{small("same ring, drawn by the badge")}</div>')
    return card("light", f'''{h2("Hover and click feedback (shown at 48 px)")}
{p("The claw tip never leaves the click point: the grip turns the foot around that tip. Only a click and a drag move anything; hovering adds one thin ring (focus blue) so you can see what giskard is about to press.")}
<div style="display:flex;gap:18px;flex-wrap:wrap">{frames}</div>
<div style="display:flex;gap:40px;align-items:flex-start;margin-top:6px">
<div style="display:flex;flex-direction:column;gap:8px"><div style="font-size:14px;font-weight:600">Reduce motion on (GNOME "Animations" off, Windows "Animation effects" off)</div>
<div style="display:flex;gap:18px">{rm}</div>{small("No turn, no fade: the ring just thickens for 160 ms, then thins again.")}</div>
<div style="display:flex;flex-direction:column;gap:8px"><div style="font-size:14px;font-weight:600">On GNOME</div><div style="display:flex;gap:18px">{gn}</div></div></div>''')

def os_panel():
    win = card("light", f'''{h2("Windows: the owl foot replaces the system pointer while giskard drives")}
<div style="display:flex;gap:12px;align-items:flex-start">
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("light", "you")}{small("You: your own pointer")}</div>
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("light", "win")}{small("giskard drives: arrow, hand and I-beam all become the owl foot")}</div>
<div style="display:flex;flex-direction:column;gap:6px">{os_scene("dark", "win")}{small("Same on a dark desktop")}</div></div>
{p("How: <span class=mono>SetSystemCursor</span> with one .cur file (32, 48, 64, 96 and 128 px; Windows picks the size for the display scale and your pointer size setting). "
   "Put back with <span class=mono>SystemParametersInfo(SPI_SETCURSORS)</span> the moment a job ends, pauses because you touched the mouse, or Stop everything is pressed, "
   "and again when the service starts, so a crash can never leave you with an owl foot. Feasibility: easy, a few lines; tested on <span class=mono>windows-latest</span> CI by reading the cursor handle back, plus the VM checklist.")}''')
    gn = card("light", f'''{h2("GNOME Wayland: your arrow stays, a claw badge rides beside it")}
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
<div><h1 style="font-size:22px;font-weight:600">Pointer while giskard drives: an owl foot (round 2, for review, pick one)</h1>
{p("While giskard has the mouse, the pointer becomes an owl foot, so you can tell at a glance who is in control. The moment you move the mouse, giskard pauses and your own pointer is back at once (no fade). "
   "Round 2 is traced from your reference photos of a real owl foot: four padded toes in an X (two forward, two back), each ending in a dark, hooked claw. Toes in the brand green #468C4E, claws dark, a 1 px white halo and a 0.75 px dark edge, so it reads on light, dark and busy desktops. The front claw is the longest; its tip is always the click point. "
   "Real sizes 24, 32 and 48 px (1 CSS px = 1 logical px).")}</div>
<div style="display:grid;grid-template-columns:repeat(2,1fr);gap:20px">{vcards}</div>
{card("light", h2("Colour-blind safe: the shape carries it, colour is a bonus") + p("Each variant through colour-blindness simulations (Machado 2009) and greyscale, on light and dark. The foot shape, dark claws and white halo stay distinct in every one. With a high contrast theme on, giskard uses the shape-only version (white and black, like the system pointer).") +
      f'<div style="display:grid;grid-template-columns:130px repeat(12,1fr);gap:6px 6px;align-items:center"><div></div>{heads}{cb}</div>')}
{os_panel()}
{feedback()}
</div>'''
    html = page("giskard pointer: owl talon", body, props='{"$preview":{"width":1280,"height":2600}}')
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Cursor.dc.html"), "w").write(html)
    print("ok", len(html))
