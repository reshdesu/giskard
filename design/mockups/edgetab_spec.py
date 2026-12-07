"""The one edge tab drawing. Every board (EdgeTab close-ups, EdgePanel, Theme) uses this function,
so the tab looks the same everywhere: 16x46 (20x46 on hover), 4 px radius on the side facing the
screen, 8x10 arrow, status as a small symbol inside the tab above the arrow (red dot, tick, "!"; Running has none), sweep inside a filled
2 px border so the size never changes.

``c`` maps colour names (camelCase token names, plus ``shadow``, ``ink`` and ``edgeBorder``) to
values: real colours for static boards, or ``{{...}}`` template references for EdgePanel.
"""

W, H = 16, 46  # same size in every state; hover changes colour only
# Thin chevrons, not solid triangles: a solid triangle reads as Play/Run (decided 2026-12-07).
ARROWS = {"right": "M2.5 1.5 L6 5 L2.5 8.5", "left": "M5.5 1.5 L2 5 L5.5 8.5", "up": "M1.5 5.5 L5 2 L8.5 5.5", "down": "M1.5 2.5 L5 6 L8.5 2.5"}
TICK = "M1.5 5.5 L3.6 7.6 L8.5 2.4"
OWL_BODY = "M20.5 14 L40 27.5 C48 22.5 56 21 64 21 C72 21 80 22.5 88 27.5 L107 14 V106.5 Q107 113 100.5 113 H60 C38 113 20.5 92 20.5 66 Z"  # from assets/giskard-symbolic.svg
OWL_CUTS = '<circle cx="48.7" cy="53" r="9.6" fill="black"/><circle cx="78.7" cy="53" r="9.6" fill="black"/><path d="M64 73.5 L60 64.6 A4.3 4.3 0 1 1 68 64.6 Z" fill="black"/>'
OWL_SURPRISED = '<circle cx="47" cy="47" r="11" fill="black"/><circle cx="80.5" cy="47" r="11" fill="black"/><rect x="58" y="62" width="12" height="27" rx="6" fill="black"/><circle cx="64" cy="101" r="6.5" fill="black"/>'  # normal eyes, "!" cut where the beak was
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


def tab(c: dict, state: str, edge: str = "left") -> str:
    """state: hidden | hover | open | running | open-running | done | recording | error."""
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
    if state == "error-owl":   # idea: the normal owl in the warning colour, with a "!" by its right ear (like a surprised owl)
        sym = (f'<svg data-ui="edge-tab-status" width="12" height="11" viewBox="14 2 126 114" aria-hidden="true" style="{pos}flex:none">'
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
    if state == "done":
        sym = (f'<svg data-ui="edge-tab-status" width="9" height="9" viewBox="0 0 10 10" aria-hidden="true" style="{pos}flex:none"><path d="{TICK}" fill="none" '
               f'stroke="{c["successText"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    if state == "error":
        sym = (f'<span data-ui="edge-tab-status" style="{pos}flex:none;width:8px;text-align:center;font-size:10px;line-height:9px;font-weight:800;'
               f'color:{c["warningText"]}">!</span>')
    sweep = ' class="sweep"' if state in ("running", "open-running", "recording", "error", "error-owl") else ""
    edge_col = c["recording"] if state == "recording" else c["warning"] if state in ("error", "error-owl") else c["accent"]
    return (f'<div data-ui="edge-tab"{sweep} style="position:relative;width:{w}px;height:{h}px;box-sizing:border-box;'
            f'border-radius:{RADIUS[edge]};background:{bg};border:1px solid {c["edgeBorder"]};box-shadow:{c["shadow"]};'
            f'display:flex;align-items:center;justify-content:center;flex:none;--sweep:{edge_col};--fill:{c["surface2"]};--edge:{c["edgeBorder"]}">'
            f'{inner}{sym}</div>')
