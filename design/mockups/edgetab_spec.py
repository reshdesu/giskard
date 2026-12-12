"""The one edge tab drawing. Every board (EdgeTab close-ups, EdgePanel, Theme) uses this function,
so the tab looks the same everywhere: drawn at 16x46 and shown 1.25x as 20x58 with a 15 px owl
(person chose the bigger tab 2026-12-09; CSS zoom scales owl, badge, chevron, corners and sweep), 4 px radius on the side facing the
screen, 8x10 arrow, status in the slot above the arrow: owl (grey idle, green running), REC, tick, amber owl with tilted "!", sweep inside a filled
2 px border so the size never changes.

``c`` maps colour names (camelCase token names, plus ``shadow``, ``ink`` and ``edgeBorder``) to
values: real colours for static boards, or ``{{...}}`` template references for EdgePanel.
"""
import re

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from giskard.ui.drawing import OWL_BODY, OWL_CUTS, CLOSED_EYES, BEAK, tab_symbol  # the one owl source

W, H = 16, 46  # drawing units; same size in every state; hover changes colour only
SCALE = 1.25   # shown at 20 x 58 (chosen 2026-12-09)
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
            "edgeBorder": t["borderStrong"], "panelBorder": t["border"], "themeKey": theme,   # open: the panel's own outline (as EdgePanel)
            "ink": t["bg"] if theme.startswith("dark") else t["text"]}


FAMILY_KEY = {"hidden": "idle", "hover": "idle", "open": "idle", "open-running": "running", "dragging": "idle"}


def tab(c: dict, state: str, edge: str = "left", seam_line: bool = False, family: str = "", scale: float = SCALE) -> str:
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
    # open: the tab is the panel's handle, one shape with it: the panel's colour, no line where they
    # meet (it overlaps the panel's border by 1 px), outline continuing round both (decided 2026-12-09)
    joined = state in ("open", "open-running")
    bg = (f'color-mix(in srgb, {c["surface2"]} 88%, {c["text"]})' if state == "hover"
          else c["surface"] if joined else c["surface2"])
    line = c.get("panelBorder", c["edgeBorder"]) if joined else c["edgeBorder"]
    # status: the selected owl state icon (Owl states board), 12 px in the upper slot, in every state
    # (approved 2026-12-09); the sweep stays for live states
    if not family:
        import gen_owlstates as OS   # lazy: gen_owlstates imports this module
        fam = FAMILY_KEY.get(state, state)
        family = OS.decided(fam, c.get("themeKey", "dark"), 12)
        family = re.sub(r'^<div[^>]*>', '', family)[:-len('</div>')]
        family = re.sub(r'id="([^"]+)"', lambda m: f'id="tab-{m.group(1)}"', family).replace('url(#', 'url(#tab-')
    fpos = (f"position:absolute;top:5px;left:{1.5 if edge == 'left' else 2.5}px;" if vertical
            else "position:absolute;left:5px;top:50%;translate:0 -50%;")
    sym = f'<div data-ui="edge-tab-status" style="{fpos}width:12px;height:12px">{family}</div>'
    sweep = ' class="sweep"' if state in ("running", "open-running", "recording", "error") else ""
    edge_col = c["recording"] if state == "recording" else c["warning"] if state == "error" else c["accent"]
    return (f'<div data-ui="edge-tab"{sweep} style="{f"zoom:{scale};" if scale != 1 else ""}position:relative;width:{w}px;height:{h}px;box-sizing:border-box;'
            f'border-radius:{RADIUS[edge]};background:{bg};border:1px solid {line};box-shadow:{c["shadow"]};'
            f'{"" if seam_line else f"border-{edge}-width:0 !important;"}'
            f'{("margin-" + {"left": "left", "right": "right", "bottom": "bottom"}[edge] + ":-1px;box-shadow:none;") if joined else ""}'
            f'display:flex;align-items:center;justify-content:center;flex:none;--sweep:{edge_col};--fill:{bg};--edge:{line}">'
            f'{inner}{sym}</div>')
