"""Cursor board: the owl foot that shows while giskard drives the mouse (for review, 2026-12-09).
Owl foot pointer variants (round 3: cartoon, cute like the logo) at 24/32/48 px, light and dark desktops, colour-blind previews, Windows (system
cursor swap) vs GNOME Wayland (a claw badge that rides beside the person's own arrow), hover and
click feedback, reduce motion. Mockup only: nothing is built yet."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page

L, D = T["themes"]["light"], T["themes"]["dark"]
G = T["brand"]; CLAW = "#1E252D"; EDGE = "#10151B"; WHITE = "#FFFFFF"

# ---------------------------------------------------------------- the owl foot, cartoon
# Round 3 (person: "more cartoon", "our logo owl is cute so the talon can be cute"). Anatomy from the
# traced photo (round 2, in Rejected): four toes in a zygodactyl X, two forward about 50 degrees apart,
# two back, each ending in a hooked claw. Drawn like the logo: filled, plump, rounded, one soft knuckle
# per toe, soft curved claws, a bold dark outline. The front-left claw is the longest; its tip clicks.
TOE_ANGLES = [-125, -76, 8, 104]      # front-left (click), front-right, back-right, back-left

def claw_path(B, T, w, bend):
    """Hooked claw from base centre B to tip T, base width w; bend bulges it sideways (fraction of length)."""
    bx, by = B; tx, ty = T; dx, dy = tx - bx, ty - by; n = math.hypot(dx, dy); ux, uy = dx / n, dy / n; nx, ny = uy, -ux
    bl = (bx + nx * w / 2, by + ny * w / 2); br = (bx - nx * w / 2, by - ny * w / 2); o = bend * n
    c1 = (bl[0] + ux * n * 0.3 + nx * o, bl[1] + uy * n * 0.3 + ny * o); c2 = (tx - ux * n * 0.2 + nx * o * 1.1, ty - uy * n * 0.2 + ny * o * 1.1)
    i1 = (tx - ux * n * 0.3 + nx * o * 0.75, ty - uy * n * 0.3 + ny * o * 0.75); i2 = (br[0] + ux * n * 0.35 + nx * o * 0.5, br[1] + uy * n * 0.35 + ny * o * 0.5)
    f = lambda p: f"{p[0]:.2f} {p[1]:.2f}"
    return f"M{f(bl)} C{f(c1)} {f(c2)} {f(T)} C{f(i1)} {f(i2)} {f(br)} Z"

def hull(c1, c2):
    """Tapered toe: the outline around two circles (base and tip)."""
    (x1, y1, r1), (x2, y2, r2) = c1, c2
    d = math.hypot(x2 - x1, y2 - y1); th = math.atan2(y2 - y1, x2 - x1); a = math.acos(max(-1, min(1, (r1 - r2) / d)))
    pt = lambda x, y, r, t: (x + r * math.cos(t), y + r * math.sin(t))
    pts = [pt(x1, y1, r1, th + a), pt(x2, y2, r2, th + a), pt(x2, y2, r2, th - a), pt(x1, y1, r1, th - a)]
    return "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in pts) + "Z"

FEET = {   # palm radius; per toe: (length, base radius, tip radius, claw length, claw width x tip radius, hook)
    "plump": (64, [(198, 40, 31, 72, 1.5, -0.26), (150, 38, 29, 45, 1.45, 0.24), (132, 36, 28, 42, 1.45, 0.26), (138, 36, 28, 42, 1.45, -0.26)]),
    "bean": (68, [(180, 46, 37, 63, 1.35, -0.32), (132, 44, 35, 36, 1.3, 0.30), (114, 42, 34, 36, 1.3, 0.32), (120, 42, 34, 36, 1.3, -0.32)]),
}

def _foot(v):
    """Body (green) and claw elements in 32-unit grid coords, plus the hotspot (front-left claw tip)."""
    palm, toes = FEET[v]
    circles, hulls, claws, tips = [(0, 0, palm)], [], [], []
    for ang, (ln, rb, rt, cl, cw, bend) in zip(TOE_ANGLES, toes):
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        b = (ux * rb * 0.4, uy * rb * 0.4, rb); e = (ux * ln, uy * ln, rt)
        hulls.append((b, e)); circles.append(e)
        circles.append((b[0] + (e[0] - b[0]) / 2, b[1] + (e[1] - b[1]) / 2, (rb + rt) / 2 * 1.08))   # one soft knuckle
        tip = (ux * (ln + rt + cl), uy * (ln + rt + cl))
        claws.append(((ux * (ln + rt * 0.2), uy * (ln + rt * 0.2)), tip, rt * cw, bend)); tips.append(tip)
    xs = [x - r for x, y, r in circles] + [t[0] for t in tips]; xe = [x + r for x, y, r in circles] + [t[0] for t in tips]
    ys = [y - r for x, y, r in circles] + [t[1] for t in tips]; ye = [y + r for x, y, r in circles] + [t[1] for t in tips]
    k = 30 / max(max(xe) - min(xs), max(ye) - min(ys)); ox, oy = min(xs), min(ys)
    g = lambda x, y: ((x - ox) * k + 1, (y - oy) * k + 1)
    gc = lambda c: g(c[0], c[1]) + (c[2] * k,)
    body = [("path", hull(gc(b), gc(e))) for b, e in hulls]
    body += [("circle", 'cx="%.2f" cy="%.2f" r="%.2f"' % gc(c)) for c in circles]
    cl = [("path", claw_path(g(*B), g(*T), w * k, bend)) for B, T, w, bend in claws]
    return body, cl, g(*tips[0])

SHAPES, HOT = {}, {}
for _v in FEET:
    _b, _c, HOT[_v] = _foot(_v)
    SHAPES[_v] = [("claw",) + e for e in _c] + [("body",) + e for e in _b]     # claws first: they grow out from under the toes
# the person's own pointer, for the GNOME and hand-back scenes
SHAPES["sysarrow"] = [("body", "path", "M2 2 L2 24.5 L7.4 19.6 L10.8 27.4 L14.4 25.8 L11 18.2 L18.2 18.2 Z")]; HOT["sysarrow"] = (2, 2)
VARIANTS = [
    ("plump", "A · Plump foot", "Cartoon owl foot like the logo: plump rounded toes, soft hooked claws in dark ink. The front claw is the longest; its tip is the click point.", True),
    ("bean", "B · Bean toes", "Even rounder and cuter: shorter bean toes, small ivory claws (the logo tile's ivory). Friendliest, but the claws read less at 24 px.", False),
]
REC = "plump"
MONO = dict(fill=WHITE, claw=EDGE, edge=EDGE, halo=WHITE)       # shape only: no colour at all

def _el(kind, geo, attrs):
    return f'<path d="{geo}" {attrs}/>' if kind == "path" else f'<{kind} {geo} {attrs}/>'

CLAWS = {"plump": "#2B333C", "bean": "#F7F4EA"}

def glyph(v, S, fill=G, claw=None, edge=EDGE, halo=WHITE):
    """The pointer's SVG in grid units: a bold 1.25 px dark outline and a 0.9 px white halo outside it (reads on any background)."""
    u = 34 / S
    sh = SHAPES[v]; claw = claw or CLAWS.get(v, CLAW)
    g = "".join(_el(k, geo, f'fill="{halo}" stroke="{halo}" stroke-width="{2 * 2.15 * u:.2f}" stroke-linejoin="round"') for _, k, geo in sh)
    g += "".join(_el(k, geo, f'fill="{edge}" stroke="{edge}" stroke-width="{2 * 1.25 * u:.2f}" stroke-linejoin="round"') for _, k, geo in sh)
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
<div><h1 style="font-size:22px;font-weight:600">Pointer while giskard drives: a cute owl foot (round 3, for review, pick one)</h1>
{p("While giskard has the mouse, the pointer becomes an owl foot, so you can tell at a glance who is in control. The moment you move the mouse, giskard pauses and your own pointer is back at once (no fade). "
   "Round 3: a cute cartoon owl foot, drawn like the logo. The anatomy comes from your photos (four toes in an X, two forward, two back, hooked claws), the style from the logo: filled brand green #468C4E, plump rounded toes, soft curved claws, a bold dark outline with a thin white halo so it reads on light, dark and busy desktops. The front claw is the longest; its tip is always the click point. "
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
