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

import gen_panel_modern as PM   # the selected panel (2026-12-09); same drawing as the PanelModern board

def panel_body(edge, wide=False):
    t = "t"
    scripts = lambda run: '<div style="display:flex;flex-direction:column;gap:2px;min-height:0">' + PM.section_head(t, 4) + PM.rows(t, hover=-1, running=run) + '</div>'
    def layout(head, top, run):
        if wide:
            return (f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">'
                    f'<div style="display:flex;flex-direction:column;gap:12px">{head}{top}<div style="flex:1"></div>{PM.footer(t)}</div>{scripts(run)}</div>')
        return head + top + scripts(run) + PM.footer(t)
    running = layout(PM.header(t, "Running", "#468C4E", f"ep-{edge}-r", "{{t.successText}}"), PM.run_card(t) + PM.record_btn(t, True), 0)
    idle = layout(PM.header(t, "Ready · 1 watching", "#468C4E", f"ep-{edge}-i"), PM.record_btn(t), None)
    return (f'<sc-if value="{{{{running}}}}" hint-placeholder-val="{{{{ false }}}}"><div style="display:contents">{running}</div></sc-if>'
            f'<sc-if value="{{{{notRunning}}}}" hint-placeholder-val="{{{{ true }}}}"><div style="display:contents">{idle}</div></sc-if>')

import edgetab_spec as ES

TPL = {k: "{{t.%s}}" % k for k in ("text", "text2", "successText", "recording", "accent", "onAccent", "bg", "warning", "warningText", "surface2", "surface", "indicator")}
TPL.update(panelBorder="{{t.edgeBorder}}", ink="{{bangInk}}", edgeBorder="{{tabBorder}}", shadow="{{tabShadow}}", themeKey="tpl")

def tab_html(states, edge):
    """The shared edge tab drawing (same as the EdgeTab board), one copy per state."""
    return "".join(f'<sc-if value="{{{{tab_{st.replace('-', '_')}}}}}" hint-placeholder-val="{{{{ false }}}}"><div data-ui="edge-tab-state-{st}" style="display:contents">{ES.tab(TPL, st, edge)}</div></sc-if>'
                   for st in states)

DESK = '''position:relative;width:1920px;height:1080px;overflow:hidden;background:radial-gradient(1800px 950px at 70% 20%, #2B3A5C 0%, #141B2E 55%, #0B0F19 100%)'''
TOPBAR = '''<div style="position:absolute;left:0;top:0;right:0;height:28px;background:#000;color:#fff;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:600;z-index:1">Sat 6 Dec 21:05</div>'''
APP = '''<div aria-hidden="true" style="position:absolute;left:620px;top:200px;width:860px;height:580px;border-radius:12px;background:#FAFAFB;box-shadow:0 0 0 1px rgba(0,0,0,.12),0 24px 56px rgba(0,0,0,.5);overflow:hidden;font-family:Inter,'Adwaita Sans',system-ui,sans-serif;color:#1E1E22;display:flex;flex-direction:column">
<div style="height:46px;flex:none;background:#EBEBED;border-bottom:1px solid #DADADF;display:flex;align-items:center;padding:0 8px;gap:6px">
<span style="width:34px;height:34px;border-radius:6px;display:flex;align-items:center;justify-content:center"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="#3D3D45" stroke-width="1.6" stroke-linecap="round"><path d="M2.5 4h11M2.5 8h11M2.5 12h11"/></svg></span>
<span style="flex:1;text-align:center;font-size:14px;font-weight:700">Timesheets</span>
<span style="width:34px;height:34px;display:flex;align-items:center;justify-content:center"><span style="width:24px;height:24px;border-radius:50%;background:#DCDCE0;display:flex;align-items:center;justify-content:center"><svg width="10" height="10" viewBox="0 0 10 10" stroke="#3D3D45" stroke-width="1.6" stroke-linecap="round"><path d="M2 2l6 6M8 2 2 8"/></svg></span></span></div>
<div style="flex:1;display:flex">
<div style="width:200px;flex:none;background:#F2F2F4;border-right:1px solid #E1E1E6;padding:12px 8px;display:flex;flex-direction:column;gap:2px;font-size:13px;color:#8A8A93">
<span style="padding:8px 10px;border-radius:6px;background:#E1E1E6;color:#5E5E66;font-weight:600">This week</span><span style="padding:8px 10px">Projects</span><span style="padding:8px 10px">Reports</span><span style="padding:8px 10px">Approvals</span>
<span style="margin-top:auto;padding:8px 10px;font-size:12px">Signed out</span></div>
<div style="flex:1;display:flex;align-items:center;justify-content:center">
<div style="width:320px;display:flex;flex-direction:column;gap:14px">
<div style="display:flex;flex-direction:column;align-items:center;gap:8px;margin-bottom:6px"><span style="width:56px;height:56px;border-radius:14px;background:#3584E4;display:flex;align-items:center;justify-content:center"><svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg></span>
<span style="font-size:20px;font-weight:700">Sign in</span><span style="font-size:13px;color:#6E6E77">Use your work account to log your hours.</span></div>
<div style="display:flex;flex-direction:column;gap:6px"><span style="font-size:12px;font-weight:600;color:#55555D">Email</span><div style="height:36px;border-radius:6px;background:#E8E8EC;display:flex;align-items:center;padding:0 12px;font-size:14px">alex@example.com</div></div>
<div style="display:flex;flex-direction:column;gap:6px"><span style="font-size:12px;font-weight:600;color:#55555D">Password</span><div style="height:36px;border-radius:6px;background:#FFFFFF;box-shadow:0 0 0 2px #3584E4;display:flex;align-items:center;padding:0 12px;font-size:14px;letter-spacing:2px">••••••••</div></div>
<div style="display:flex;align-items:center;justify-content:space-between;font-size:13px"><span style="display:flex;align-items:center;gap:8px"><span style="width:16px;height:16px;border-radius:4px;background:#3584E4;display:flex;align-items:center;justify-content:center"><svg width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m2 5 2 2 4-4"/></svg></span>Remember me</span><span style="color:#1C71D8">Forgot password?</span></div>
<div style="height:38px;border-radius:6px;background:#3584E4;color:#fff;font-size:14px;font-weight:700;display:flex;align-items:center;justify-content:center;margin-top:4px">Sign in</div>
</div></div></div></div>'''

def edge_block(edge):
    vertical = edge in ("left", "right")
    hidden_dir = {"left": "right", "right": "left", "bottom": "up"}[edge]
    open_dir = {"left": "left", "right": "right", "bottom": "down"}[edge]
    if vertical:
        side = "left:0" if edge == "left" else "right:0"
        wrap = f"position:absolute;{side};top:160px;height:760px;display:flex;align-items:center;flex-direction:{'row' if edge == 'left' else 'row-reverse'};z-index:2"
        pstyle = f"width:320px;max-height:760px;box-sizing:border-box;padding:12px;display:flex;flex-direction:column;gap:12px;background:{{{{t.surface}}}};color:{{{{t.text}}}};border:1px solid {{{{t.edgeBorder}}}};{'border-left:none;border-radius:0 12px 12px 0' if edge == 'left' else 'border-right:none;border-radius:12px 0 0 12px'};box-shadow:{{{{t.shadow}}}}"
    else:
        wrap = "position:absolute;bottom:0;left:640px;width:640px;display:flex;flex-direction:column-reverse;align-items:center;z-index:2"
        pstyle = "width:640px;box-sizing:border-box;padding:12px;display:flex;flex-direction:column;gap:12px;background:{{t.surface}};color:{{t.text}};border:1px solid {{t.edgeBorder}};border-bottom:none;border-radius:12px 12px 0 0;box-shadow:{{t.shadow}}"
    return f'''<sc-if value="{{{{is_{edge}}}}}" hint-placeholder-val="{{{{ {'true' if edge == 'left' else 'false'} }}}}">
<div style="{wrap}">
<sc-if value="{{{{isOpen}}}}" hint-placeholder-val="{{{{ true }}}}"><div data-ui="edge-panel" class="gk" style="{pstyle}">{panel_body(edge, wide=not vertical)}</div>{tab_html(("open", "open-running"), edge)}</sc-if>
<sc-if value="{{{{isHidden}}}}" hint-placeholder-val="{{{{ false }}}}">{tab_html(("hidden", "running", "done", "recording", "error"), edge)}</sc-if>
</div></sc-if>'''

DRAG = '''<sc-if value="{{isDragging}}" hint-placeholder-val="{{ false }}">
<div aria-hidden="true" style="position:absolute;inset:28px 0 0 0;z-index:3;pointer-events:none">
<div data-ui="edge-drag-target" style="position:absolute;left:0;top:40px;bottom:40px;width:6px;border-radius:0 4px 4px 0;background:{{t.indicator}};opacity:.9"></div>
<div style="position:absolute;right:0;top:40px;bottom:40px;width:6px;border-radius:4px 0 0 4px;background:{{t.indicator}};opacity:.35"></div>
<div style="position:absolute;bottom:0;left:40px;right:40px;height:6px;border-radius:4px 4px 0 0;background:{{t.indicator}};opacity:.35"></div>
<div style="position:absolute;top:0;left:40px;right:40px;height:6px;border-radius:0 0 4px 4px;background:{{t.indicator}};opacity:.35"></div>
<div data-ui="edge-drag" style="position:absolute;left:150px;top:520px;display:flex;align-items:center;gap:12px">
<div style="width:20px;height:58px;border-radius:5px;background:{{t.surface2}};border:1px solid {{t.borderStrong}};box-shadow:0 6px 18px rgba(0,0,0,.4);display:flex;align-items:center;justify-content:center"><svg width="8" height="10" viewBox="0 0 8 10"><path d="M2.5 1.5 L6 5 L2.5 8.5" fill="none" stroke="{{t.text2}}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
<span data-ui="edge-drag-hint" class="gk" style="font-size:13px;color:#fff;background:rgba(0,0,0,.55);padding:6px 10px;border-radius:8px">Release to snap to the left edge</span></div>
</div></sc-if>'''

body = f'''<div class="gk" data-ui="edge-desktop" data-theme="{{{{themeName}}}}" style="{DESK}">{TOPBAR}{APP}
{edge_block("left")}{edge_block("right")}{edge_block("bottom")}{DRAG}
<div class="gk" style="position:absolute;right:16px;top:40px;z-index:4;font-size:12px;color:rgba(255,255,255,.75);text-align:right;max-width:420px">{{{{caption}}}}</div>
</div>'''

css = ES.SWEEP_CSS + """.ring{animation:pulse 2s ease-in-out infinite}
@media (prefers-reduced-motion: reduce){.ring{animation:none}}
"""

props = json.dumps({
    "state": {"editor": "enum", "options": ["hidden", "running", "done", "recording", "error", "open", "open-running", "dragging"], "default": "open-running"},
    "edge": {"editor": "enum", "options": ["left", "right", "bottom"], "default": "left"},
    "theme": {"editor": "enum", "options": ["light", "dark", "light-hc", "dark-hc"], "default": "dark"},
    "$preview": {"width": 1920, "height": 1080}})

logic = f'''renderVals() {{
const TH = {PM.theme_js()};
const t = TH[this.props.theme ?? 'dark'];
const EL = {json.dumps(T['elevation'])};
const hc = (this.props.theme ?? 'dark').endsWith('-hc');
const state = this.props.state ?? 'open-running';
const edge = this.props.edge ?? 'left';
const open = state === 'open' || state === 'open-running';
const err = state === 'error';
const caps = {{
  hidden: 'Hidden: only the arrow tab shows. Rest the pointer on the tab or click it to open; the rest of the edge does nothing.',
  running: 'Running while hidden: a soft green light sweeps around the tab and the owl turns green.',
  done: 'Done: the owl gets a green tick badge after a run ends; it stays until you hover the tab or open the panel.',
  recording: 'Recording while hidden: a red light sweeps around the tab, like Running, and the owl shows the REC badge (red dot in viewfinder corners).',
  error: 'Something needs a look: an amber light sweeps around the tab and the owl turns amber with a "!" badge until you open the panel.',
  open: 'Open: slides out in 200 ms with an ease-out; slides back 350 ms after the pointer leaves.',
  'open-running': 'Open while a script runs: the tab keeps its green sweep and green owl; the panel shows progress and Stop, and the stop keys stay at the bottom.',
  dragging: 'Dragging the tab: real outer edges light up; release to snap to the nearest. The spot is remembered.'
}};
return {{
  t, edge, caption: caps[state], themeName: this.props.theme ?? 'dark',
  is_left: edge === 'left' && state !== 'dragging', is_right: edge === 'right' && state !== 'dragging', is_bottom: edge === 'bottom' && state !== 'dragging',
  isOpen: open, isHidden: !open, isDragging: state === 'dragging',
  running: state === 'open-running', notRunning: state !== 'open-running',
  tab_hidden: state === 'hidden' || state === 'dragging', tab_running: state === 'running', tab_done: state === 'done',
  tab_recording: state === 'recording', tab_error: err, tab_open: state === 'open', tab_open_running: state === 'open-running',
  tabBg: t.surface2, tabBorder: t.borderStrong,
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
