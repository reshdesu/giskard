"""The one edge tab drawing. Every board (EdgeTab close-ups, EdgePanel, Theme) uses this function,
so the tab looks the same everywhere: 16x46 (20x46 on hover), 4 px radius on the side facing the
screen, 8x10 arrow, status in the slot above the arrow: owl (grey idle, green running), REC, tick, amber owl with tilted "!", sweep inside a filled
2 px border so the size never changes.

``c`` maps colour names (camelCase token names, plus ``shadow``, ``ink`` and ``edgeBorder``) to
values: real colours for static boards, or ``{{...}}`` template references for EdgePanel.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from giskard.ui.drawing import OWL_BODY, OWL_CUTS, CLOSED_EYES, BEAK, tab_symbol  # the one owl source

W, H = 16, 46  # same size in every state; hover changes colour only
# Thin chevrons, not solid triangles: a solid triangle reads as Play/Run (decided 2026-12-07).
ARROWS = {"right": "M2.5 1.5 L6 5 L2.5 8.5", "left": "M5.5 1.5 L2 5 L5.5 8.5", "up": "M1.5 5.5 L5 2 L8.5 5.5", "down": "M1.5 2.5 L5 6 L8.5 2.5"}
TICK = "M1.5 5.5 L3.6 7.6 L8.5 2.4"
REC_FRAME = "M1 3.2 V1 H3.2 M7.8 1 H10 V3.2 M10 7.8 V10 H7.8 M3.2 10 H1 V7.8"  # viewfinder corners around the REC dot
BADGE_TICK = "M2.5 5.1 L4.3 6.8 L7.6 3.2"    # optically centred in the 10 px badge (checked at 12x zoom)
INTO = {"left": "right", "right": "left", "bottom": "up"}       # hidden: arrow points into the screen
BACK = {"left": "left", "right": "right", "bottom": "down"}     # open: arrow points back at the edge
RADIUS = {"left": "0 4px 4px 0", "right": "4px 0 0 4px", "bottom": "4px 4px 0 0"}
CORNER = {"left": ("right", "top"), "right": ("left", "top"), "bottom": ("right", "top")}

SWEEP_CSS = """@property --a{syntax:'<angle>';inherits:false;initial-value:0deg}
@keyframes spin{to{--a:360deg}}
@keyframes pulse{0%,100%{transform:scale(1)}50%{transform:scale(1.25)}}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}
.blink{animation:blink 1s steps(1,end) infinite}
.sweep{border-color:transparent !important;background:linear-gradient(var(--fill),var(--fill)) padding-box,conic-gradient(from var(--a),var(--edge) 0 65%,var(--sweep) 85%,var(--edge) 100%) border-box !important;border-width:1px !important;animation:spin 2s linear infinite}
@media (prefers-reduced-motion: reduce){.sweep{animation:none;background:linear-gradient(var(--fill),var(--fill)) padding-box,linear-gradient(var(--sweep),var(--sweep)) border-box !important}.blink{animation:none}}
"""


def camel_theme(t: dict) -> dict:
    import re
    return {re.sub(r"-(\w)", lambda m: m.group(1).upper(), k): v for k, v in t.items()}


def static_colours(theme: str, t: dict, elevation: dict) -> dict:
    hc = theme.endswith("hc")
    return {**t, "shadow": "none" if hc else elevation[theme],
            "edgeBorder": t["borderStrong"],
            "ink": t["bg"] if theme.startswith("dark") else t["text"]}


def tab(c: dict, state: str, edge: str = "left", seam_line: bool = False, family: str = "") -> str:
    """state: hidden | hover | open | running | open-running | done | recording | error.
    No outline on the side that touches the screen edge (person chose option B, 2026-12-08);
    seam_line=True draws it, for the comparison only."""
    vertical = edge in ("left", "right")
    w, h = (W, H) if vertical else (H, W)
    d = BACK[edge] if state in ("open", "open-running") else INTO[edge]
    vb, sw, sh = ("0 0 8 10", 8, 10) if d in ("left", "right") else ("0 0 10 8", 10, 8)
    ink = c["text"] if state == "hover" else c["text2"]
    shift = "translate:0 6px" if vertical else "translate:6px 0"   # chevron always in the lower slot, so it never moves between states
    inner = f'<svg width="{sw}" height="{sh}" viewBox="{vb}" aria-hidden="true" style="{shift}"><path d="{ARROWS[d]}" fill="none" stroke="{ink}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    bg = f'color-mix(in srgb, {c["surface2"]} 88%, {c["text"]})' if state == "hover" else c["surface2"]
    # status symbol sits inside the tab, above the chevron (left of it on the bottom edge); Running has none: the sweep says it
    sym = ""
    pos = "position:absolute;top:7px;left:50%;translate:-50% 0;" if vertical else "position:absolute;left:7px;top:50%;translate:0 -50%;"
    if state == "error":   # Needs a look: the normal owl in the warning colour, with a tilted "!" by its right ear
        # same scale as the plain owl (10 px per 106 units) and the owl body in the same spot
        epos = "position:absolute;top:6.25px;left:1.72px;" if vertical else "position:absolute;left:6.25px;top:50%;translate:0 -50%;"
        sym = (f'<svg data-ui="edge-tab-status" width="11.89" height="10.75" viewBox="14 2 126 114" aria-hidden="true" style="{epos}flex:none">'
               f'<mask id="gk-owl-e" maskUnits="userSpaceOnUse" x="0" y="0" width="140" height="128"><path d="{OWL_BODY}" fill="white" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>{OWL_CUTS}</mask>'
               f'<rect x="0" y="0" width="140" height="128" fill="{c["warningText"]}" mask="url(#gk-owl-e)"/>'
               f'<g transform="rotate(15 125.5 30)"><rect x="119" y="4" width="13" height="36" rx="6.5" fill="{c["warningText"]}"/><circle cx="125.5" cy="53" r="7" fill="{c["warningText"]}"/></g></svg>')  # tilted, like a surprised "!"
    owl_ink = c["successText"] if state in ("running", "open-running") else ink   # the owl turns green while a job runs
    if state in ("hidden", "hover", "open", "open-running", "running"):   # no status: the giskard owl says whose tab this is
        sym = (f'<svg data-ui="edge-tab-owl" width="10" height="10" viewBox="17 10 94 106" aria-hidden="true" style="{pos}flex:none">'
               f'<mask id="gk-owl" maskUnits="userSpaceOnUse" x="0" y="0" width="128" height="128"><path d="{OWL_BODY}" fill="white" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>{OWL_CUTS}</mask>'
               f'<rect x="0" y="0" width="128" height="128" fill="{owl_ink}" mask="url(#gk-owl)"/></svg>')
    if state == "recording":
        sym = (f'<svg data-ui="edge-tab-status" width="11" height="11" viewBox="0 0 11 11" aria-hidden="true" style="{pos}flex:none">'
               f'<path d="{REC_FRAME}" fill="none" stroke="{ink}" stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round"/>'
               f'<circle cx="5.5" cy="5.5" r="2.3" fill="{c["recording"]}"/></svg>')  # steady REC: red dot in viewfinder corners
    if tab_symbol(state, ink):   # paused, permission, offline (added 2026-12-08)
        x, y, w2, h2, vb2, body = tab_symbol(state, ink)
        spos = f"position:absolute;top:{y}px;left:{x}px;" if vertical else f"position:absolute;left:{y}px;top:50%;translate:0 -50%;"
        sym = f'<svg data-ui="edge-tab-status" width="{w2}" height="{h2}" viewBox="{vb2}" aria-hidden="true" style="{spos}flex:none">{body}</svg>'
    if state == "done":
        sym = (f'<svg data-ui="edge-tab-status" width="9" height="9" viewBox="0 0 10 10" aria-hidden="true" style="{pos}flex:none"><path d="{TICK}" fill="none" '
               f'stroke="{c["successText"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    if family:   # proposal 2026-12-08: the selected owl state family icon (12 px) in the upper slot
        fpos = "position:absolute;top:5px;left:1.5px;" if vertical else "position:absolute;left:5px;top:50%;translate:0 -50%;"
        sym = f'<div data-ui="edge-tab-status" style="{fpos}width:12px;height:12px">{family}</div>'
    sweep = ' class="sweep"' if state in ("running", "open-running", "recording", "error") else ""
    edge_col = c["recording"] if state == "recording" else c["warning"] if state == "error" else c["accent"]
    return (f'<div data-ui="edge-tab"{sweep} style="position:relative;width:{w}px;height:{h}px;box-sizing:border-box;'
            f'border-radius:{RADIUS[edge]};background:{bg};border:1px solid {c["edgeBorder"]};box-shadow:{c["shadow"]};'
            f'{"" if seam_line else f"border-{edge}-width:0 !important;"}'
            f'display:flex;align-items:center;justify-content:center;flex:none;--sweep:{edge_col};--fill:{c["surface2"]};--edge:{c["edgeBorder"]}">'
            f'{inner}{sym}</div>')
