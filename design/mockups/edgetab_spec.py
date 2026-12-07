"""The one edge tab drawing. Every board (EdgeTab close-ups, EdgePanel, Theme) uses this function,
so the tab looks the same everywhere: 16x46 (20x46 on hover), 4 px radius on the side facing the
screen, 8x10 arrow, status as one corner badge: a 10 px circle with a 1.5 px ring, same size and spot for every state, sweep inside a filled
2 px border so the size never changes.

``c`` maps colour names (camelCase token names, plus ``shadow``, ``ink`` and ``edgeBorder``) to
values: real colours for static boards, or ``{{...}}`` template references for EdgePanel.
"""

W, H, HOVER_W = 16, 46, 20
# Thin chevrons, not solid triangles: a solid triangle reads as Play/Run (decided 2026-12-07).
ARROWS = {"right": "M2.5 1.5 L6 5 L2.5 8.5", "left": "M5.5 1.5 L2 5 L5.5 8.5", "up": "M1.5 5.5 L5 2 L8.5 5.5", "down": "M1.5 2.5 L5 6 L8.5 2.5"}
TICK = "M1.5 5.5 L3.6 7.6 L8.5 2.4"
BADGE_TICK = "M2.5 5.1 L4.3 6.8 L7.6 3.2"    # optically centred in the 10 px badge (checked at 12x zoom)
INTO = {"left": "right", "right": "left", "bottom": "up"}       # hidden: arrow points into the screen
BACK = {"left": "left", "right": "right", "bottom": "down"}     # open: arrow points back at the edge
RADIUS = {"left": "0 4px 4px 0", "right": "4px 0 0 4px", "bottom": "4px 4px 0 0"}
CORNER = {"left": ("right", "top"), "right": ("left", "top"), "bottom": ("right", "top")}

SWEEP_CSS = """@property --a{syntax:'<angle>';inherits:false;initial-value:0deg}
@keyframes spin{to{--a:360deg}}
@keyframes pulse{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.25);opacity:.7}}
.pulse{animation:pulse 1.6s ease-in-out infinite}
@keyframes edgepulse{0%,100%{opacity:1}50%{opacity:.2}}
.edgepulse::after{content:"";position:absolute;inset:-1px;border-radius:inherit;border:2px solid var(--sweep);pointer-events:none;animation:edgepulse 1.6s ease-in-out infinite}
.sweep{border-color:transparent !important;background:linear-gradient(var(--fill),var(--fill)) padding-box,conic-gradient(from var(--a),var(--fill) 0 65%,var(--sweep) 85%,var(--fill) 100%) border-box !important;border-width:2px !important;animation:spin 2s linear infinite}
@media (prefers-reduced-motion: reduce){.sweep{animation:none;background:linear-gradient(var(--fill),var(--fill)) padding-box,linear-gradient(var(--sweep),var(--sweep)) border-box !important}.pulse{animation:none}.edgepulse::after{animation:none}}
"""


def camel_theme(t: dict) -> dict:
    import re
    return {re.sub(r"-(\w)", lambda m: m.group(1).upper(), k): v for k, v in t.items()}


def static_colours(theme: str, t: dict, elevation: dict) -> dict:
    hc = theme.endswith("hc")
    return {**t, "shadow": "none" if hc else elevation[theme],
            "edgeBorder": t["borderStrong"] if hc else "transparent",
            "ink": t["bg"] if theme.startswith("dark") else t["text"]}


def tab(c: dict, state: str, edge: str = "left") -> str:
    """state: hidden | hover | open | running | open-running | done | recording | error."""
    vertical = edge in ("left", "right")
    w, h = ((HOVER_W if state == "hover" else W), H) if vertical else (H, (HOVER_W if state == "hover" else W))
    d = BACK[edge] if state in ("open", "open-running") else INTO[edge]
    vb, sw, sh = ("0 0 8 10", 8, 10) if d in ("left", "right") else ("0 0 10 8", 10, 8)
    ink = c["text"] if state == "hover" else c["text2"]
    inner = f'<svg width="{sw}" height="{sh}" viewBox="{vb}" aria-hidden="true"><path d="{ARROWS[d]}" fill="none" stroke="{ink}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    x, y = CORNER[edge]
    badge = ""
    if state in ("running", "open-running", "recording"):
        col = c["recording"] if state == "recording" else c["accent"]
        cls = ' class="pulse"' if state == "recording" else ""
        badge = (f'<span data-ui="edge-tab-badge"{cls} style="position:absolute;{x}:-5px;{y}:-5px;width:10px;height:10px;'
                 f'border-radius:50%;background:{col};border:1.5px solid {c["surface2"]}"></span>')
    if state == "done":     # same 10 px badge as error, green with a tick; the arrow stays
        badge = (f'<span data-ui="edge-tab-badge" style="position:absolute;{x}:-5px;{y}:-5px;width:10px;height:10px;border-radius:50%;'
                 f'background:{c["accent"]};border:1.5px solid {c["surface2"]};display:flex;align-items:center;justify-content:center">'
                 f'<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="{BADGE_TICK}" fill="none" stroke="{c["onAccent"]}" '
                 f'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg></span>')
    if state == "error":
        badge = (f'<span data-ui="edge-tab-badge" style="position:absolute;{x}:-5px;{y}:-5px;width:10px;height:10px;border-radius:50%;'
                 f'background:{c["warning"]};border:1.5px solid {c["surface2"]};display:flex;align-items:center;justify-content:center;'
                 f'font-size:8px;line-height:1;font-weight:800;color:{c["ink"]}">!</span>')
    sweep = ' class="sweep"' if state in ("running", "open-running") else ' class="edgepulse"' if state == "recording" else ""
    edge_col = c["recording"] if state == "recording" else c["accent"]
    return (f'<div data-ui="edge-tab"{sweep} style="position:relative;width:{w}px;height:{h}px;box-sizing:border-box;'
            f'border-radius:{RADIUS[edge]};background:{c["surface2"]};border:1px solid {c["edgeBorder"]};box-shadow:{c["shadow"]};'
            f'display:flex;align-items:center;justify-content:center;flex:none;--sweep:{edge_col};--fill:{c["surface2"]}">'
            f'{inner}{badge}</div>')
