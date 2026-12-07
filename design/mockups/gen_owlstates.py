"""OwlStates board: one owl family for every state display (SPEC "Owl states"), at 48/32/24/16 px, Dark and Light."""
import sys, re, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page
import edgetab_spec as ES

def camel(k): return re.sub(r'-(\w)', lambda m: m.group(1).upper(), k)
TH = {n: {camel(k): v for k, v in t.items()} for n, t in T["themes"].items()}

# Full-face cuts from assets/app-icon-48.svg (face line, wing swooshes); used at 48 px and up.
FACE = ('<path d="M64 38 C59 31.5 52.5 29.5 46 30 C35 31 28 41.5 28 56 C28 74 44.5 86.5 64 86.5 C83.5 86.5 99.5 74 99.5 56 '
        'C99.5 41.5 93 31 82 30 C75.5 29.5 69 31.5 64 38 Z" fill="none" stroke="black" stroke-width="{w}" stroke-linejoin="round"/>'
        '<path d="M20.5 76 C27 88 42 95 54 99 C62 102 67 107 69 114" fill="none" stroke="black" stroke-width="{w}" stroke-linecap="round"/>'
        '<path d="M61 86.4 C67.5 87.6 74 92 77 98 C80 104 81 108 81.5 114" fill="none" stroke="black" stroke-width="{w}" stroke-linecap="round"/>')
VB = (14, 2, 126, 114)   # owl plus room for the symbol by its right ear (same box as the edge tab's error symbol)

STATES = [
    ("idle", "Idle", "Ready"),
    ("running", "Running", "Running"),
    ("paused", "Paused", "Paused: you're using the computer"),
    ("permission", "Waiting for permission", "Needs your OK"),
    ("recording", "Recording", "Recording"),
    ("done", "Done", "Done"),
    ("error", "Needs a look", "Needs a look"),
    ("offline", "Offline", "Service not running"),
]

def left_edge(state, u):
    """Leftmost x of each symbol (owl units, before scaling), so the gap to the ear can be set exactly."""
    sw = max(6.5, 1.15 * u)
    return {"paused": 126 - 2.5 - sw, "permission": 118 - sw / 2, "recording": 111.5 + 2.7 * (1 - max(1.1, u / 2.7) / 2),
            "done": 113 - sw * 0.55, "error": 112.5}.get(state, 110)

def symbol(state, t, u):
    """The one symbol by the top-right ear, centred near (126, 30) in owl units; u = owl units per screen pixel."""
    ink, sw = t["text2"], max(6.5, 1.15 * u)
    if state == "paused":
        return (f'<rect x="{126 - 2.5 - sw}" y="16" width="{sw}" height="30" rx="{sw/2}" fill="{ink}"/>'
                f'<rect x="{126 + 2.5}" y="16" width="{sw}" height="30" rx="{sw/2}" fill="{ink}"/>')
    if state == "permission":
        return (f'<circle cx="126" cy="19" r="8" fill="none" stroke="{ink}" stroke-width="{sw}"/>'
                f'<path d="M126 27 V54 M126 45 H134 M126 53 H132" fill="none" stroke="{ink}" stroke-width="{sw}" stroke-linecap="round"/>')
    if state == "recording":
        return (f'<g transform="translate(111.5 15.5) scale(2.7)"><path d="{ES.REC_FRAME}" fill="none" stroke="{ink}" '
                f'stroke-width="{max(1.1, 1.0 * u / 2.7)}" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<circle cx="5.5" cy="5.5" r="2.4" fill="{t["recording"]}"/></g>')
    if state == "done":
        return f'<path d="M113 31 L122 40 L139 21" fill="none" stroke="{t["successText"]}" stroke-width="{sw * 1.1}" stroke-linecap="round" stroke-linejoin="round"/>'
    if state == "error":
        c = t["warningText"]
        return f'<g transform="rotate(15 125.5 30)"><rect x="119" y="4" width="13" height="36" rx="6.5" fill="{c}"/><circle cx="125.5" cy="53" r="7" fill="{c}"/></g>'
    return ""

def owl(state, theme, size):
    t = TH[theme]
    u = VB[3] / size                       # owl units per screen pixel
    full = size >= 48
    colour = {"running": t["successText"], "error": t["warningText"]}.get(state, t["text2"])
    mid = f"os-{theme}-{state}-{size}"
    k = {48: 1.0, 32: 1.15, 24: 1.3, 16: 1.5}[size]   # symbols grow at small sizes so they still read
    L = 108.25 + 1.0 * u          # ear's outer edge plus exactly 1 px of air at every size
    xl = left_edge(state, u / k)
    right = L + (144 - xl) * k
    vb = f"{VB[0]} {VB[1]} {right - VB[0]:.1f} {VB[3]}"
    w = round(size * (right - VB[0]) / VB[3], 2)
    sym = symbol(state, t, u / k)
    if sym: sym = f'<g transform="translate({L:.1f} {2 + 28 * k:.1f}) scale({k}) translate({-xl:.2f} -30)">{sym}</g>'
    if state == "offline":   # asleep: outline only, eyes closed
        body = (f'<path d="{ES.OWL_BODY}" fill="none" stroke="{colour}" stroke-width="{1.2 * u}" stroke-linejoin="round"/>'
                f'<path d="M38.5 51 Q48.7 61 58.9 51 M68.5 51 Q78.7 61 88.9 51" fill="none" stroke="{colour}" stroke-width="{max(5, 1.15 * u)}" stroke-linecap="round"/>'
                f'<path d="M64 73.5 L60 64.6 A4.3 4.3 0 1 1 68 64.6 Z" fill="{colour}"/>')
    else:
        cuts = (FACE.format(w=max(1.75, 0.75 * u)) if full else "") + ES.OWL_CUTS
        body = (f'<mask id="{mid}" maskUnits="userSpaceOnUse" x="0" y="0" width="140" height="128">'
                f'<path d="{ES.OWL_BODY}" fill="white" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>{cuts}</mask>'
                f'<rect width="140" height="128" fill="{colour}" mask="url(#{mid})"/>')
    return (f'<svg data-ui="owl-{state}" width="{w}" height="{size}" viewBox="{vb}" role="img" aria-label="giskard: {state}" style="display:block">'
            f'{body}{sym}</svg>')

SIZES = [48, 32, 24, 16]

def sheet(theme, title):
    t = TH[theme]
    head = "".join(f'<div style="font-size:11px;color:{t["text2"]};text-align:center">{s} px</div>' for s in SIZES)
    rows = ""
    for key, label, word in STATES:
        cells = "".join(f'<div style="display:flex;align-items:center;justify-content:center;height:56px">{owl(key, theme, s)}</div>' for s in SIZES)
        zoom = f'<div style="display:flex;align-items:center;justify-content:center;height:56px"><div style="transform:scale(3);transform-origin:center">{owl(key, theme, 16)}</div></div>'
        rows += (f'<div style="display:flex;flex-direction:column;justify-content:center;height:56px"><div style="font-size:14px;font-weight:600">{label}</div>'
                 f'<div style="font-size:12px;color:{t["text2"]}">"{word}"</div></div>{cells}{zoom}')
    return f'''<section style="background:{t["surface"]};color:{t["text"]};padding:18px 22px;border-radius:8px;display:flex;flex-direction:column;gap:10px;flex:1">
<h2 style="font-size:17px;font-weight:600">{title}</h2>
<div style="display:grid;grid-template-columns:172px repeat(4,58px) 84px;column-gap:10px;align-items:center">
<div></div>{head}<div style="font-size:11px;color:{t["text2"]};text-align:center">16 px at 3x</div>{rows}</div></section>'''

L = TH["light"]
body = f'''<div class="gk" style="width:1280px;box-sizing:border-box;padding:24px;background:{L["bg"]};display:flex;flex-direction:column;gap:20px">
<div><h1 style="font-size:22px;font-weight:600;color:{L["text"]}">Owl states: one icon family for every state display</h1>
<p style="margin:6px 0 0;font-size:14px;color:{L["text2"]};max-width:1000px;line-height:1.45">The same owl everywhere (tray, notifications, edge tab, empty and Failure screens). A state changes it in only two ways:
the owl's colour (green while running, amber when something needs a look) or one symbol by its right ear. Full face at 48 px, simplified below.
Every state also has its own shape and its own word, so colour is never the only signal. Where the brand shows (app icon, About), Idle uses the full-colour logo.</p></div>
<div style="display:flex;gap:20px">{sheet("dark", "Dark")}{sheet("light", "Light")}</div></div>'''

html = page("giskard owl states", body, props='{"$preview":{"width":1280,"height":760}}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "OwlStates.dc.html"), "w").write(html)
print("ok", len(html))
