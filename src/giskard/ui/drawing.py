"""Edge tab drawing for Qt, from the signed-off spec (design/mockups/edgetab_spec.py): the same
paths, sizes and slots. Qt paints the fill, outline and sweep; this builds the SVG for the
chevron and the status symbol in the upper slot."""

from __future__ import annotations

import json
from pathlib import Path

W, H = 16, 46
ARROWS = {"right": "M2.5 1.5 L6 5 L2.5 8.5", "left": "M5.5 1.5 L2 5 L5.5 8.5"}
TICK = "M1.5 5.5 L3.6 7.6 L8.5 2.4"
OWL_BODY = ("M20.5 14 L40 27.5 C48 22.5 56 21 64 21 C72 21 80 22.5 88 27.5 L107 14 V106.5 "
            "Q107 113 100.5 113 H60 C38 113 20.5 92 20.5 66 Z")
# The owl's parts, in the logo's 128-unit grid (assets/giskard-symbolic.svg). Every owl in the app,
# the mockups and the exported icons uses exactly these; tests/test_owl_shapes.py checks it.
EYE_R, EYES = 9.6, ((48.7, 53), (78.7, 53))
BEAK = "M64 73.5 L60 64.6 A4.3 4.3 0 1 1 68 64.6 Z"
# asleep (Offline): each closed eye is an arc exactly as wide as the open eye
CLOSED_EYES = " ".join(f"M{x - EYE_R:g} {y - 2} Q{x:g} {y + 8} {x + EYE_R:g} {y - 2}" for x, y in EYES)
OWL_CUTS = "".join(f'<circle cx="{x}" cy="{y}" r="{EYE_R}" fill="black"/>' for x, y in EYES) + \
    f'<path d="{BEAK}" fill="black"/>'
REC_FRAME = "M1 3.2 V1 H3.2 M7.8 1 H10 V3.2 M10 7.8 V10 H7.8 M3.2 10 H1 V7.8"
INTO = {"left": "right", "right": "left"}        # hidden: the chevron points into the screen
BACK = {"left": "left", "right": "right"}        # open: it points back at the edge (click to close)

TOKENS = Path(__file__).resolve().parents[3] / "design" / "tokens.json"
ASSETS = Path(__file__).resolve().parents[3] / "assets"


def colours(theme: str = "dark") -> dict:
    t = json.loads(TOKENS.read_text())["themes"][theme]
    return {k.replace("-", "_"): v for k, v in t.items()}


def tray_icon_path(state: str, size: int = 24, panel: str = "dark") -> Path:
    return ASSETS / "tray" / f"giskard-{state}-{size}-{panel}.svg"


def tab_symbol(state: str, ink: str):
    """Tab-scale symbols for Paused, Waiting for permission and Offline (EdgeTab board, 2026-12-08):
    (x, y, w, h, viewBox, body) in the tab's upper slot. Same drawings as the Owl states board."""
    if state == "paused":     # two bars, 11 px slot
        return (2.5, 7, 11, 11, "0 0 11 11", f'<rect x="2.7" y="1.5" width="2.2" height="8" rx="1.1" fill="{ink}"/>'
                f'<rect x="6.1" y="1.5" width="2.2" height="8" rx="1.1" fill="{ink}"/>')
    if state == "permission":  # the key from the Owl states board, 11 px tall
        return (5.35, 7, 5.3, 11, "113 6 26 54", f'<circle cx="126" cy="19" r="8" fill="none" stroke="{ink}" stroke-width="5.4"/>'
                f'<path d="M126 27 V54 M126 45 H134 M126 53 H132" fill="none" stroke="{ink}" stroke-width="5.4" stroke-linecap="round"/>')
    if state == "offline":     # the sleeping owl: outline, closed eyes, beak, in the owl's own spot
        return (3, 7, 10, 10, "17 10 94 106", f'<path d="{OWL_BODY}" fill="none" stroke="{ink}" stroke-width="10.6" stroke-linejoin="round"/>'
                f'<path d="{CLOSED_EYES}" fill="none" stroke="{ink}" stroke-width="10.6" stroke-linecap="round"/><path d="{BEAK}" fill="{ink}"/>')
    return None


def sweep_colour(state: str, c: dict) -> str | None:
    """Live states run a light around the outline: green running, red recording, amber error."""
    return {"running": c["accent"], "recording": c["recording"], "error": c["warning"]}.get(state)


def _doc(x, y, w, h, vb, body):
    """One small SVG document and where it goes on the tab (QtSvg can't nest <svg>)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}">{body}</svg>',
            (x, y, w, h))


def _owl_body(fill: str, mid: str, size: int = 128) -> str:
    return (f'<mask id="{mid}" maskUnits="userSpaceOnUse" x="0" y="0" width="{size}" height="128">'
            f'<path d="{OWL_BODY}" fill="white" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>'
            f'{OWL_CUTS}</mask><rect width="{size}" height="128" fill="{fill}" mask="url(#{mid})"/>')


def tab_parts(state: str, c: dict, edge: str = "left", hover: bool = False, open_: bool = False) -> list:
    """The status symbol (upper slot) and the chevron (lower slot, never moves) on the 16x46 tab,
    as (svg, (x, y, w, h)) pairs. ``state`` is an owl state (ui.state.STATES)."""
    ink = c["text"] if hover else c["text_2"]
    # chevron: 8x10, centred, shifted 6 px down into the lower slot
    chev = _doc(4, 24, 8, 10, "0 0 8 10", f'<path d="{ARROWS[(BACK if open_ else INTO)[edge]]}" fill="none" stroke="{ink}" '
                'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
    if state == "error":    # amber owl with a tilted "!" by its right ear
        w = c["warning_text"]
        # same scale as the plain owl (10 px per 106 units): 11.89 x 10.75 px, owl top still at y=7;
        # 1 px left of the plain owl so the "!" keeps clear of the outline (comment, 2026-12-08)
        sym = _doc(2 - 3 * 10 / 106, 7 - 8 * 10 / 106, 126 * 10 / 106, 114 * 10 / 106, "14 2 126 114", _owl_body(w, "e", 140) +
                   f'<g transform="rotate(15 125.5 30)"><rect x="119" y="4" width="13" height="36" rx="6.5" '
                   f'fill="{w}"/><circle cx="125.5" cy="53" r="7" fill="{w}"/></g>')
    elif state == "recording":
        sym = _doc(2.5, 7, 11, 11, "0 0 11 11", f'<path d="{REC_FRAME}" fill="none" stroke="{ink}" '
                   'stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round"/>'
                   f'<circle cx="5.5" cy="5.5" r="2.3" fill="{c["recording"]}"/>')
    elif state == "done":
        sym = _doc(3.5, 7, 9, 9, "0 0 10 10", f'<path d="{TICK}" fill="none" stroke="{c["success_text"]}" '
                   'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
    elif tab_symbol(state, ink):   # paused, permission, offline: the symbol replaces the owl
        x, y, w, h, vb, body = tab_symbol(state, ink)
        sym = _doc(x, y, w, h, vb, body)
    else:                   # idle: grey owl; running: green owl
        sym = _doc(3, 7, 10, 10, "17 10 94 106", _owl_body(c["success_text"] if state == "running" else ink, "o"))
    return [sym, chev]
