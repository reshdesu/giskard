import sys, json, re; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from common import T, page

def camel(k): return re.sub(r'-(\w)', lambda m: m.group(1).upper(), k)
THEMES = {n: {camel(k): v for k, v in t.items()} for n, t in T["themes"].items()}

OWL = ('<svg width="22" height="22" viewBox="0 0 16 16" aria-hidden="true"><defs><mask id="owl-{id}" maskUnits="userSpaceOnUse" x="0" y="0" width="16" height="16">'
       '<g transform="translate(8 8) scale(0.1475) translate(-63.75 -63.5)"><path d="M20.5 14 L40 27.5 C48 22.5 56 21 64 21 C72 21 80 22.5 88 27.5 L107 14 V106.5 Q107 113 100.5 113 H60 C38 113 20.5 92 20.5 66 Z" fill="white" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>'
       '<circle cx="48.7" cy="53" r="9.6" fill="black"/><circle cx="78.7" cy="53" r="9.6" fill="black"/><path d="M64 73.5 L60 64.6 A4.3 4.3 0 1 1 68 64.6 Z" fill="black"/></g></mask></defs>'
       '<rect width="16" height="16" fill="#468C4E" mask="url(#owl-{id})"/></svg>')

SCRIPTS = [("timesheet-sign-in", "Ran 2 min ago", "ok"), ("close-update-popups", "Watching the screen", "watch"),
           ("export-weekly-report", "Ran yesterday", "ok"), ("rename-screenshots", "Failed on step 4", "fail")]

def script_rows():
    out = []
    for i, (name, sub, st) in enumerate(SCRIPTS):
        mark = {"ok": '<span style="color:{{t.success}}">✓</span>', "watch": '<span style="color:{{t.info}}">◉</span>',
                "fail": '<span style="color:{{t.warning}}">!</span>'}[st]
        out.append(f'''<li style="display:flex;align-items:center;gap:10px;padding:8px 6px;border-radius:8px">
<div style="flex:1;min-width:0;display:flex;flex-direction:column"><span style="font-size:14px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{name}</span>
<span style="font-size:12px;color:{{{{t.text2}}}};display:flex;gap:5px;align-items:center">{mark}{sub}</span></div>
<button type="button" aria-label="Run {name}" style="width:32px;height:32px;border-radius:4px;border:1px solid {{{{t.border}}}};background:{{{{t.surface}}}};color:{{{{t.text}}}};display:flex;align-items:center;justify-content:center"><svg width="10" height="12" viewBox="0 0 10 12" aria-hidden="true"><path d="M1 1 L9 6 L1 11 Z" fill="currentColor"/></svg></button></li>''')
    return "".join(out)

def panel_body(wide=False):
    status = '''<sc-if value="{{running}}" hint-placeholder-val="{{ false }}">
<div data-ui="run-status" style="border-radius:8px;background:{{t.surface2}};border:1px solid {{t.border}};padding:12px;display:flex;flex-direction:column;gap:8px">
<div style="display:flex;align-items:center;gap:8px"><span class="ring" style="width:10px;height:10px;border-radius:50%;background:{{t.accent}}"></span><span style="font-size:12px;font-weight:600;color:{{t.successText}};text-transform:uppercase;letter-spacing:0.06em">Running</span></div>
<span style="font-size:15px;font-weight:600">timesheet-sign-in</span>
<span class="num" style="font-size:13px;color:{{t.text2}}">Step 3 of 7 · Click “Sign in”</span>
<div style="height:4px;border-radius:2px;background:{{t.border}}"><div style="width:43%;height:4px;border-radius:2px;background:{{t.accent}}"></div></div>
<button type="button" data-ui="stop" style="height:36px;border-radius:4px;border:1.5px solid {{t.error}};background:{{t.surface}};color:{{t.text}};font:inherit;font-weight:600;font-size:14px;display:flex;align-items:center;justify-content:center;gap:8px"><span style="width:10px;height:10px;border-radius:2px;background:{{t.error}}"></span>Stop<span class="mono" style="font-size:12px;color:{{t.text2}};font-weight:500">Ctrl+Alt+Q</span></button>
</div></sc-if>
<sc-if value="{{notRunning}}" hint-placeholder-val="{{ true }}">
<div data-ui="idle-status" style="border-radius:8px;background:{{t.surface2}};border:1px solid {{t.border}};padding:12px;display:flex;align-items:center;gap:10px">
<span style="width:20px;height:20px;border-radius:50%;background:{{t.success}};color:{{t.surface}};font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:center">✓</span>
<div style="display:flex;flex-direction:column"><span style="font-size:14px;font-weight:500">Ready</span><span style="font-size:12px;color:{{t.text2}}">Stop anything with <span class="mono">Ctrl+Alt+Q</span></span></div></div></sc-if>'''
    actions = '''<div data-ui="actions" style="display:flex;gap:8px">
<button type="button" style="flex:1;height:40px;border-radius:4px;border:none;background:{{t.accent}};color:{{t.onAccent}};font:inherit;font-weight:600;font-size:14px;display:flex;align-items:center;justify-content:center;gap:8px"><span style="width:10px;height:10px;border-radius:50%;background:{{t.onAccent}}"></span>Record</button>
<button type="button" style="flex:1;height:40px;border-radius:4px;border:1px solid {{t.borderStrong}};background:{{t.surface}};color:{{t.text}};font:inherit;font-weight:500;font-size:14px">New script</button></div>'''
    scripts = f'''<div data-ui="scripts" style="display:flex;flex-direction:column;gap:2px;min-height:0"><span style="font-size:12px;font-weight:600;color:{{{{t.text2}}}};text-transform:uppercase;letter-spacing:0.06em;padding:0 6px">Scripts</span>
<ul style="margin:0;padding:0;list-style:none">{script_rows()}</ul></div>'''
    header = '''<div data-ui="panel-header" style="display:flex;align-items:center;gap:10px">''' + OWL.format(id="{{edge}}") + '''<span style="font-size:17px;font-weight:600;flex:1">giskard</span>
<button type="button" aria-label="Open the giskard window" style="width:32px;height:32px;border-radius:4px;border:1px solid {{t.border}};background:{{t.surface}};color:{{t.text2}};display:flex;align-items:center;justify-content:center"><svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M8 2 H12 V6 M12 2 L7 7 M10 9 V12 H2 V4 H5"/></svg></button></div>'''
    footer = '''<span data-ui="panel-hint" style="font-size:12px;color:{{t.text2}}">Drag the arrow to move this panel to another edge.</span>'''
    if wide:
        return f'''{header}<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;flex:1;min-height:0"><div style="display:flex;flex-direction:column;gap:12px">{status}{actions}{footer}</div>{scripts}</div>'''
    return f'''{header}{status}{actions}{scripts}<div style="flex:1"></div>{footer}'''

def tab_html(direction, edge):
    # direction: which way the arrow points; edge: which screen edge the tab hangs from.
    # The tab's flat side always faces its edge (or the panel), its rounded side faces the screen.
    arrows = {"right": "M1 1 L7 5 L1 9 Z", "left": "M7 1 L1 5 L7 9 Z", "up": "M1 7 L5 1 L9 7 Z", "down": "M1 1 L5 7 L9 1 Z"}
    vertical = direction in ("left", "right")
    w, h = (16, 46) if vertical else (46, 16)
    rad = {"left": "0 4px 4px 0", "right": "4px 0 0 4px", "bottom": "4px 4px 0 0"}[edge]
    corner = {"left": "right:{{{{badgeOff}}}};top:{{{{badgeOff}}}}", "right": "left:{{{{badgeOff}}}};top:{{{{badgeOff}}}}", "bottom": "right:{{{{badgeOff}}}};top:{{{{badgeOff}}}}"}[edge]
    vb = "0 0 8 10" if vertical else "0 0 10 8"
    sw, shh = (8, 10) if vertical else (10, 8)
    return f'''<div data-ui="edge-tab" class="{{{{tabClass}}}}" style="position:relative;width:{w}px;height:{h}px;box-sizing:border-box;border-radius:{rad};background:{{{{tabBg}}}};border:1px solid {{{{tabBorder}}}};box-shadow:{{{{tabShadow}}}};display:flex;align-items:center;justify-content:center;flex:none;--sweep:{{{{t.indicator}}}};--fill:{{{{t.surface2}}}}">
<sc-if value="{{{{tabArrow}}}}" hint-placeholder-val="{{{{ true }}}}"><svg width="{sw}" height="{shh}" viewBox="{vb}" aria-hidden="true"><path d="{{{{arrow_{direction}}}}}" fill="{{{{t.text2}}}}"/></svg></sc-if>
<sc-if value="{{{{tabTick}}}}" hint-placeholder-val="{{{{ false }}}}"><svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 5.5 L3.6 7.6 L8.5 2.4" fill="none" stroke="{{{{t.successText}}}}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></sc-if>
<sc-if value="{{{{tabBadge}}}}" hint-placeholder-val="{{{{ false }}}}"><span data-ui="edge-tab-badge" class="{{{{badgeClass}}}}" style="position:absolute;{corner};width:{{{{badgeSize}}}};height:{{{{badgeSize}}}};border-radius:50%;background:{{{{badgeBg}}}};border:1.5px solid {{{{t.bg}}}};display:flex;align-items:center;justify-content:center;font-size:8px;line-height:1;font-weight:800;color:{{{{bangInk}}}}">{{{{badgeText}}}}</span></sc-if>
</div>'''

DESK = '''position:relative;width:1280px;height:800px;overflow:hidden;background:radial-gradient(1200px 700px at 70% 20%, #2B3A5C 0%, #141B2E 55%, #0B0F19 100%)'''
TOPBAR = '''<div style="position:absolute;left:0;top:0;right:0;height:28px;background:#000;color:#fff;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:600;z-index:1">Sat 6 Dec 21:05</div>'''
APP = '''<div aria-hidden="true" style="position:absolute;left:210px;top:90px;width:860px;height:560px;border-radius:12px;background:#F4F4F2;box-shadow:0 20px 50px rgba(0,0,0,.45);overflow:hidden">
<div style="height:42px;background:#E6E6E3;display:flex;align-items:center;padding:0 16px;font-size:13px;font-weight:600;color:#333">Timesheets</div>
<div style="padding:40px;display:flex;flex-direction:column;gap:14px;align-items:flex-start;color:#333"><div style="width:280px;height:34px;border-radius:6px;background:#fff;border:1px solid #ccc"></div><div style="width:280px;height:34px;border-radius:6px;background:#fff;border:1px solid #ccc"></div><div style="padding:9px 18px;border-radius:6px;background:#2F6FC9;color:#fff;font-size:13px;font-weight:600">Sign in</div></div></div>'''

def edge_block(edge):
    vertical = edge in ("left", "right")
    hidden_dir = {"left": "right", "right": "left", "bottom": "up"}[edge]
    open_dir = {"left": "left", "right": "right", "bottom": "down"}[edge]
    if vertical:
        side = "left:0" if edge == "left" else "right:0"
        wrap = f"position:absolute;{side};top:110px;height:600px;display:flex;align-items:center;flex-direction:{'row' if edge == 'left' else 'row-reverse'};z-index:2"
        pstyle = f"width:320px;height:600px;box-sizing:border-box;padding:16px;display:flex;flex-direction:column;gap:14px;background:{{{{t.surface}}}};color:{{{{t.text}}}};border:1px solid {{{{t.border}}}};{'border-left:none;border-radius:0 8px 8px 0' if edge == 'left' else 'border-right:none;border-radius:8px 0 0 8px'};box-shadow:0 12px 40px rgba(0,0,0,.35)"
    else:
        wrap = "position:absolute;bottom:0;left:360px;width:560px;display:flex;flex-direction:column-reverse;align-items:center;z-index:2"
        pstyle = "width:560px;height:320px;box-sizing:border-box;padding:16px;display:flex;flex-direction:column;gap:12px;background:{{t.surface}};color:{{t.text}};border:1px solid {{t.border}};border-bottom:none;border-radius:8px 8px 0 0;box-shadow:0 -12px 40px rgba(0,0,0,.35)"
    return f'''<sc-if value="{{{{is_{edge}}}}}" hint-placeholder-val="{{{{ {'true' if edge == 'left' else 'false'} }}}}">
<div style="{wrap}">
<sc-if value="{{{{isOpen}}}}" hint-placeholder-val="{{{{ true }}}}"><div data-ui="edge-panel" class="gk" style="{pstyle}">{panel_body(wide=not vertical)}</div>{tab_html(open_dir, edge)}</sc-if>
<sc-if value="{{{{isHidden}}}}" hint-placeholder-val="{{{{ false }}}}">{tab_html(hidden_dir, edge)}</sc-if>
</div></sc-if>'''

DRAG = '''<sc-if value="{{isDragging}}" hint-placeholder-val="{{ false }}">
<div aria-hidden="true" style="position:absolute;inset:28px 0 0 0;z-index:3;pointer-events:none">
<div style="position:absolute;left:0;top:40px;bottom:40px;width:6px;border-radius:0 4px 4px 0;background:{{t.indicator}};opacity:.9"></div>
<div style="position:absolute;right:0;top:40px;bottom:40px;width:6px;border-radius:4px 0 0 4px;background:{{t.indicator}};opacity:.35"></div>
<div style="position:absolute;bottom:0;left:40px;right:40px;height:6px;border-radius:4px 4px 0 0;background:{{t.indicator}};opacity:.35"></div>
<div style="position:absolute;top:0;left:40px;right:40px;height:6px;border-radius:0 0 4px 4px;background:{{t.indicator}};opacity:.35"></div>
<div style="position:absolute;left:150px;top:330px;display:flex;align-items:center;gap:12px">
<div style="width:16px;height:46px;border-radius:4px;background:{{t.surface2}};border:1px solid {{t.borderStrong}};box-shadow:0 6px 18px rgba(0,0,0,.4);display:flex;align-items:center;justify-content:center"><svg width="8" height="10" viewBox="0 0 8 10"><path d="M1 1 L7 5 L1 9 Z" fill="{{t.text2}}"/></svg></div>
<span class="gk" style="font-size:13px;color:#fff;background:rgba(0,0,0,.55);padding:6px 10px;border-radius:8px">Release to snap to the left edge</span></div>
</div></sc-if>'''

body = f'''<div class="gk" data-ui="edge-desktop" style="{DESK}">{TOPBAR}{APP}
{edge_block("left")}{edge_block("right")}{edge_block("bottom")}{DRAG}
<div class="gk" style="position:absolute;right:16px;top:40px;z-index:4;font-size:12px;color:rgba(255,255,255,.75);text-align:right;max-width:420px">{{{{caption}}}}</div>
</div>'''

css = """@property --a{syntax:'<angle>';inherits:false;initial-value:0deg}
@keyframes spin{to{--a:360deg}}
@keyframes pulse{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.25);opacity:.7}}
.pulse{animation:pulse 1.6s ease-in-out infinite}
.sweep{border-color:transparent !important;background:linear-gradient(var(--fill),var(--fill)) padding-box,conic-gradient(from var(--a),transparent 0 65%,var(--sweep) 85%,transparent 100%) border-box !important;border-width:2px !important;animation:spin 2s linear infinite}
.ring{animation:pulse 2s ease-in-out infinite}
@media (prefers-reduced-motion: reduce){.sweep{animation:none;background:linear-gradient(var(--fill),var(--fill)) padding-box,linear-gradient(var(--sweep),var(--sweep)) border-box !important}.pulse,.ring{animation:none}}
"""

props = json.dumps({
    "state": {"editor": "enum", "options": ["hidden", "running", "done", "recording", "error", "open", "open-running", "dragging"], "default": "open-running"},
    "edge": {"editor": "enum", "options": ["left", "right", "bottom"], "default": "left"},
    "theme": {"editor": "enum", "options": ["light", "dark", "light-hc", "dark-hc"], "default": "dark"},
    "$preview": {"width": 1280, "height": 800}})

logic = f'''renderVals() {{
const TH = {json.dumps(THEMES)};
const t = TH[this.props.theme ?? 'dark'];
const EL = {json.dumps(T['elevation'])};
const hc = (this.props.theme ?? 'dark').endsWith('-hc');
const state = this.props.state ?? 'open-running';
const edge = this.props.edge ?? 'left';
const open = state === 'open' || state === 'open-running';
const err = state === 'error';
const caps = {{
  hidden: 'Hidden: only the arrow tab shows. Touch the edge or click the tab to open.',
  running: 'Running while hidden: a soft green light sweeps around the tab, plus a steady green dot.',
  done: 'Done: a green tick replaces the arrow for 3 s after a run ends, then the arrow comes back.',
  recording: 'Recording while hidden: a red dot with a gentle pulse.',
  error: 'Something needs a look: the arrow stays and a small amber "!" badge sits on the corner until you open the panel.',
  open: 'Open: slides out in 200 ms with an ease-out; slides back 350 ms after the pointer leaves.',
  'open-running': 'Open while a script runs: the tab keeps its green sweep and green dot; the panel shows progress and a Stop button with the shortcut.',
  dragging: 'Dragging the tab: real outer edges light up; release to snap to the nearest. The spot is remembered.'
}};
return {{
  t, edge, caption: caps[state],
  is_left: edge === 'left' && state !== 'dragging', is_right: edge === 'right' && state !== 'dragging', is_bottom: edge === 'bottom' && state !== 'dragging',
  isOpen: open, isHidden: !open, isDragging: state === 'dragging',
  running: state === 'open-running', notRunning: state !== 'open-running',
  tabClass: (state === 'running' || state === 'open-running') ? 'sweep' : '',
  tabBg: t.surface2, tabBorder: hc ? t.borderStrong : 'transparent',
  tabShadow: hc ? 'none' : EL[this.props.theme ?? 'dark'],
  tabArrow: state !== 'done', tabTick: state === 'done',
  tabBadge: err || state === 'running' || state === 'open-running' || state === 'recording',
  badgeBg: err ? t.warning : (state === 'running' || state === 'open-running') ? t.accent : t.recording,
  badgeText: err ? '!' : '', badgeSize: err ? '10px' : '8px', badgeOff: err ? '-5px' : '-4px',
  badgeClass: state === 'recording' ? 'pulse' : '',
  bangInk: (this.props.theme ?? 'dark').startsWith('dark') ? t.bg : t.text,
  arrow_right: 'M1 1 L7 5 L1 9 Z', arrow_left: 'M7 1 L1 5 L7 9 Z', arrow_up: 'M1 7 L5 1 L9 7 Z', arrow_down: 'M1 1 L5 7 L9 1 Z'
}};
}}'''
html = page("giskard edge panel", body, css, props=props, logic=logic)
open('' + __import__('os').path.dirname(__import__('os').path.abspath(__file__)) + '/EdgePanel.dc.html', 'w').write(html)
print("ok", len(html))
