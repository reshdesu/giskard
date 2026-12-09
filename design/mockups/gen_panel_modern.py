# Proposal board: modernised edge panel (UX review, Dec 9). Writes PanelModern.dc.html.
# Two theme rows (props themeA / themeB) x four states: first run, idle, running, recording.
# Region tags are data-ui-proposed until the person approves; then rename to data-ui (keeps test_no_extras honest).
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page

def camel(k): return re.sub(r'-(\w)', lambda m: m.group(1).upper(), k)
TH = {n: {camel(k): v for k, v in t.items()} for n, t in T["themes"].items()}
EL = T["elevation"]
BEFORE = "/_blob/6c6234cb97c381f3b6f5c9d3ceaeb484"

OWL = ('<svg width="{s}" height="{s}" viewBox="0 0 16 16" aria-hidden="true"><defs><mask id="pm-owl-{id}" maskUnits="userSpaceOnUse" x="0" y="0" width="16" height="16">'
       '<g transform="translate(8 8) scale(0.1475) translate(-63.75 -63.5)"><path d="M20.5 14 L40 27.5 C48 22.5 56 21 64 21 C72 21 80 22.5 88 27.5 L107 14 V106.5 Q107 113 100.5 113 H60 C38 113 20.5 92 20.5 66 Z" fill="white" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>'
       '<circle cx="48.7" cy="53" r="9.6" fill="black"/><circle cx="78.7" cy="53" r="9.6" fill="black"/><path d="M64 73.5 L60 64.6 A4.3 4.3 0 1 1 68 64.6 Z" fill="black"/></g></mask></defs>'
       '<rect width="16" height="16" fill="{c}" mask="url(#pm-owl-{id})"/></svg>')

def ico(path, size=16, sw=1.6):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>')
I_OPEN = ico('<path d="M9 3h4v4"/><path d="M13 3 7.5 8.5"/><path d="M11 9.5V13H3V5h3.5"/>')
I_PLUS = ico('<path d="M8 3v10M3 8h10"/>')
I_PLAY = '<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.8v8.4c0 .5.5.8.9.5l6.5-4.2a.6.6 0 0 0 0-1L3.9 1.3c-.4-.3-.9 0-.9.5z" fill="currentColor"/></svg>'
I_CHECK = ico('<path d="m3.5 8.5 3 3 6-7"/>', 14, 1.8)
I_EYE = ico('<path d="M1.5 8s2.4-4.5 6.5-4.5S14.5 8 14.5 8 12.1 12.5 8 12.5 1.5 8 1.5 8z"/><circle cx="8" cy="8" r="1.8"/>', 14)
I_WARN = ico('<path d="M8 2.2 14.2 13H1.8z"/><path d="M8 6.5v3"/><path d="M8 11.2v.1"/>', 14)
I_UNDO = ico('<path d="M5.5 4 2.5 7l3 3"/><path d="M2.5 7H10a3.5 3.5 0 0 1 0 7H8"/>', 14)
I_PAUSE = ico('<path d="M5.5 3.5v9M10.5 3.5v9"/>', 14, 2)

def kbd(keys, p):
    return "".join(f'<kbd style="font:500 11px/1 \'JetBrains Mono\',monospace;padding:3px 5px;border-radius:4px;background:{{{{{p}.surface2}}}};'
                   f'border:1px solid {{{{{p}.border}}}};border-bottom-width:2px;color:{{{{{p}.text2}}}}">{k}</kbd>' for k in keys)

def btn_icon(icon, label, p, extra=""):
    return (f'<button type="button" aria-label="{label}" style="width:32px;height:32px;flex:none;border:0;border-radius:6px;background:transparent;'
            f'color:{{{{{p}.text2}}}};display:flex;align-items:center;justify-content:center;padding:0;{extra}">{icon}</button>')

def header(p, sub, owl_c, uid, sub_c=None):
    sc = sub_c or f"{{{{{p}.text2}}}}"
    return (f'<div data-ui-proposed="panel-header" style="display:flex;align-items:center;gap:10px;padding:4px 4px 4px 6px">'
            + OWL.format(s=28, id=uid, c=owl_c) +
            f'<div style="flex:1;display:flex;flex-direction:column;line-height:1.25"><span style="font-size:15px;font-weight:600">giskard</span>'
            f'<span style="font-size:12px;color:{sc}">{sub}</span></div>'
            + btn_icon(I_OPEN, "Open giskard window", p) + '</div>')

def record_btn(p, disabled=False):
    if disabled:
        return (f'<button type="button" data-ui-proposed="record" disabled style="height:40px;border:0;border-radius:6px;background:{{{{{p}.surface2}}}};color:{{{{{p}.textDisabled}}}};'
                f'font:inherit;font-size:14px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:8px">'
                f'<span style="width:10px;height:10px;border-radius:50%;border:2px solid currentColor;box-sizing:border-box"></span>Record</button>')
    return (f'<button type="button" data-ui-proposed="record" style="height:40px;border:0;border-radius:6px;background:{{{{{p}.accent}}}};color:{{{{{p}.onAccent}}}};'
            f'font:inherit;font-size:14px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:8px">'
            f'<span style="width:10px;height:10px;border-radius:50%;background:{{{{{p}.recording}}}};box-shadow:0 0 0 2px {{{{{p}.onAccent}}}}"></span>Record</button>')

def section_head(p, n=None):
    count = f'<span class="num" style="font-weight:500;color:{{{{{p}.text2}}}}">{n}</span>' if n is not None else ""
    return (f'<div style="display:flex;align-items:center;gap:6px;padding:0 2px 0 8px;height:32px">'
            f'<span style="font-size:13px;font-weight:600;color:{{{{{p}.text}}}};flex:none">Scripts</span>{count}<span style="flex:1"></span>'
            + btn_icon(I_PLUS, "New script", p) + '</div>')

SCRIPTS = [("timesheet-sign-in", "Ran 2 min ago", "ok"), ("close-update-popups", "Watching the screen", "watch"),
           ("export-weekly-report", "Ran yesterday", "ok"), ("rename-screenshots", "Failed on step 4 · see why", "fail")]

def rows(p, hover=0, running=None):
    out = []
    for i, (name, sub, st) in enumerate(SCRIPTS):
        icon, col = {"ok": (I_CHECK, f"{{{{{p}.successText}}}}"), "watch": (I_EYE, f"{{{{{p}.info}}}}"),
                     "fail": (I_WARN, f"{{{{{p}.warningText}}}}")}[st]
        if running == i:
            sub, icon, col = "Running now", '<span style="width:8px;height:8px;border-radius:50%;background:currentColor"></span>', f"{{{{{p}.successText}}}}"
        bg = f"background:{{{{{p}.surface2}}}};" if i == hover else ""
        subc = col if st == "fail" else f"{{{{{p}.text2}}}}"
        run = btn_icon(I_PLAY, f"Run {name}", p, f"border-radius:50%;color:{{{{{p}.accent}}}};" + (f"background:{{{{{p}.accentSoft}}}};" if i == hover else ""))
        out.append(f'<li data-ui-proposed="script-row" style="display:flex;align-items:center;gap:10px;height:48px;padding:0 6px 0 8px;border-radius:8px;{bg}">'
                   f'<span style="width:20px;display:flex;justify-content:center;color:{col}">{icon}</span>'
                   f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;line-height:1.3">'
                   f'<span style="font-size:14px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{name}</span>'
                   f'<span style="font-size:12px;color:{subc};white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{sub}</span></div>{run}</li>')
    return f'<ul data-ui-proposed="scripts" style="list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:2px">{"".join(out)}</ul>'

def footer(p):
    return (f'<div data-ui-proposed="panel-stop-key" style="display:flex;align-items:center;gap:6px;padding:10px 8px 2px;border-top:1px solid {{{{{p}.border}}}};'
            f'font-size:12px;color:{{{{{p}.text2}}}}"><span style="flex:1">Stop everything</span>{kbd(["Ctrl", "Alt", "End"], p)}</div>')

def shell(p, inner, label, note):
    return (f'<figure style="margin:0;display:flex;flex-direction:column;gap:10px;width:320px">'
            f'<figcaption style="display:flex;flex-direction:column;gap:2px;color:{{{{{p}.text2}}}}"><span style="font-size:14px;font-weight:600;color:{{{{{p}.text}}}}">{label}</span>'
            f'<span style="font-size:12px;line-height:1.4">{note}</span></figcaption>'
            f'<div data-ui-proposed="edge-panel" class="gk" style="width:320px;box-sizing:border-box;background:{{{{{p}.surface}}}};color:{{{{{p}.text}}}};'
            f'border:1px solid {{{{{p}.edgeBorder}}}};border-left:0;border-radius:0 12px 12px 0;box-shadow:{{{{{p}.shadow}}}};'
            f'padding:12px;display:flex;flex-direction:column;gap:12px">{inner}</div></figure>')

def first_run(p, uid):
    empty = (f'<div data-ui-proposed="empty-state" style="display:flex;flex-direction:column;align-items:center;text-align:center;gap:8px;padding:20px 12px 16px">'
             + OWL.format(s=48, id=uid + "e", c="#468C4E") +
             f'<span style="font-size:15px;font-weight:600;margin-top:4px">No scripts yet</span>'
             f'<span style="font-size:13px;color:{{{{{p}.text2}}}};max-width:240px">Press Record and do the task once. giskard turns it into a script you can run again.</span>'
             f'<button type="button" style="margin-top:4px;border:0;background:transparent;font:inherit;font-size:13px;font-weight:600;color:{{{{{p}.accent}}}};padding:6px 8px;border-radius:6px">Write a script instead</button>'
             f'</div>'
             f'<div data-ui-proposed="panel-hint" style="display:flex;gap:8px;align-items:flex-start;padding:10px;border-radius:8px;background:{{{{{p}.infoSoft}}}};font-size:12px;color:{{{{{p}.text}}}}">'
             f'<span style="flex:1">Drag the tab to move this panel to any screen edge.</span>'
             f'<button type="button" style="border:0;background:transparent;font:inherit;font-size:12px;font-weight:600;color:{{{{{p}.text}}}};padding:0 2px">Got it</button></div>')
    return header(p, "Ready", "#468C4E", uid) + record_btn(p) + empty + footer(p)

def idle(p, uid):
    return header(p, "Ready · 1 watching", "#468C4E", uid) + record_btn(p) + '<div style="display:flex;flex-direction:column;gap:2px">' + section_head(p, 4) + rows(p, hover=1) + '</div>' + footer(p)

def running(p, uid):
    card = (f'<div data-ui-proposed="run-status" style="border-radius:10px;background:{{{{{p}.accentSoft}}}};padding:12px;display:flex;flex-direction:column;gap:10px">'
            f'<div style="display:flex;flex-direction:column;gap:2px"><span style="font-size:14px;font-weight:600">timesheet-sign-in</span>'
            f'<span class="num" style="font-size:12px;color:{{{{{p}.text2}}}}">Step 3 of 7 · Click “Sign in”</span></div>'
            f'<div role="progressbar" aria-valuenow="3" aria-valuemin="0" aria-valuemax="7" aria-label="Progress" style="height:4px;border-radius:2px;background:{{{{{p}.surface}}}}"><div style="width:43%;height:4px;border-radius:2px;background:{{{{{p}.accent}}}}"></div></div>'
            f'<button type="button" data-ui-proposed="stop" style="height:36px;border:0;border-radius:6px;background:{{{{{p}.surface}}}};color:{{{{{p}.errorText}}}};font:inherit;font-size:14px;font-weight:600;'
            f'display:flex;align-items:center;justify-content:center;gap:8px"><span style="width:10px;height:10px;border-radius:2px;background:currentColor"></span>Stop</button></div>')
    return (header(p, "Running", "#468C4E", uid, f"{{{{{p}.successText}}}}") + card + record_btn(p, True)
            + '<div style="display:flex;flex-direction:column;gap:2px">' + section_head(p, 4) + rows(p, hover=-1, running=0) + '</div>' + footer(p))

def recording(p, uid):
    steps = [("1", "Click", "“Timesheets” in the dock"), ("2", "Click", "the Password field"), ("3", "Type", "•••••••• (hidden)"), ("4", "Click", "“Connect”")]
    li = "".join(f'<li style="display:flex;align-items:center;gap:10px;height:40px;padding:0 8px;border-radius:6px;{"background:{{%s.surface2}};" % p if n == "4" else ""}">'
                 f'<span class="num" style="width:16px;font-size:12px;color:{{{{{p}.text2}}}};text-align:right">{n}</span>'
                 f'<span style="width:36px;height:24px;border-radius:4px;background:{{{{{p}.surface2}}}};border:1px solid {{{{{p}.border}}}};flex:none"></span>'
                 f'<span style="font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"><b style="font-weight:600">{v}</b> {o}</span></li>' for n, v, o in steps)
    card = (f'<div data-ui-proposed="rec-status" style="border-radius:10px;background:{{{{{p}.errorSoft}}}};padding:12px;display:flex;flex-direction:column;gap:10px">'
            f'<div style="display:flex;align-items:center;gap:8px"><span class="ring" style="width:10px;height:10px;border-radius:50%;background:{{{{{p}.recording}}}}"></span>'
            f'<span style="font-size:14px;font-weight:600;flex:1">Recording</span><span class="num mono" style="font-size:12px;color:{{{{{p}.text2}}}}">00:42</span></div>'
            f'<div style="display:flex;gap:8px">'
            f'<button type="button" style="flex:1;height:36px;border:0;border-radius:6px;background:{{{{{p}.surface}}}};color:{{{{{p}.text}}}};font:inherit;font-size:13px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:6px">{I_PAUSE}Pause</button>'
            f'<button type="button" data-ui-proposed="stop" style="flex:1.4;height:36px;border:0;border-radius:6px;background:{{{{{p}.recording}}}};color:#FFFFFF;font:inherit;font-size:13px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:6px">'
            f'<span style="width:10px;height:10px;border-radius:2px;background:currentColor"></span>Stop and save</button></div></div>')
    lst = (f'<div style="display:flex;flex-direction:column;gap:2px"><div style="display:flex;align-items:center;gap:6px;padding:0 2px 0 8px;height:32px">'
           f'<span style="font-size:13px;font-weight:600;flex:1">Captured steps <span class="num" style="font-weight:500;color:{{{{{p}.text2}}}}">4</span></span>'
           + btn_icon(I_UNDO, "Undo last step", p) + f'</div><ol data-ui-proposed="captured-steps" style="list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:2px">{li}</ol></div>')
    return header(p, "Recording · timesheet-sign-in", "#468C4E", uid, f"{{{{{p}.errorText}}}}") + card + lst + footer(p)

STATES = [("First run", "Empty list teaches the one next step; tip shows once.", first_run),
          ("Ready", "Flat rows, one primary action, quiet stop key.", idle),
          ("Running", "Progress and Stop on top; Record waits its turn.", running),
          ("Recording", "Proposed: the panel is the Recorder. No extra window.", recording)]

def row(p, theme_hole):
    figs = "".join(shell(p, fn(p, f"{p}{i}"), lab, note) for i, (lab, note, fn) in enumerate(STATES))
    return (f'<section style="display:flex;flex-direction:column;gap:14px"><h2 style="font-size:13px;font-weight:600;color:#4A535E;text-transform:none">Theme: {{{{{theme_hole}}}}}</h2>'
            f'<div style="display:flex;gap:24px;align-items:flex-start;padding:20px 24px 28px;border-radius:12px;background:{{{{{p}.bg}}}}">{figs}</div></section>')

CHANGES = [
    ("Fit the content", "The panel hugs what it shows, up to the screen height. No tall empty slab."),
    ("Teach when empty", "An empty list says what to do next, with Record as the way in."),
    ("One primary action", "Record is the only filled button. New script becomes + beside Scripts."),
    ("Fewer boxes", "No borders around the status, buttons or rows. Tints and spacing group things."),
    ("Status in the header", "Ready, Running or Recording sits under the name, in words and colour. The tab keeps its owl state badges."),
    ("Panic stop always there", "Stop everything and its keys sit at the bottom in every state."),
    ("Sentence-case headings", "“Scripts”, not tracked capitals, as in GNOME 50 and Windows 11."),
    ("Softer corners", "6 px controls, 12 px panel (was 4 and 8). Needs a token change."),
]

def changes():
    li = "".join(f'<li style="display:flex;gap:10px"><span class="num" style="flex:none;width:22px;height:22px;border-radius:50%;background:#E6EEE2;color:#286329;font-size:12px;font-weight:600;display:flex;align-items:center;justify-content:center">{i+1}</span>'
                 f'<div style="display:flex;flex-direction:column;gap:2px"><span style="font-size:14px;font-weight:600">{h}</span><span style="font-size:13px;color:#4A535E">{b}</span></div></li>'
                 for i, (h, b) in enumerate(CHANGES))
    return f'<ol style="list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:14px">{li}</ol>'

BODY = f'''<div class="gk" data-ui-proposed="panel-proposal" style="width:1860px;box-sizing:border-box;padding:48px;background:#F7F5F0;color:#1E252D;display:flex;flex-direction:column;gap:32px">
<header style="display:flex;flex-direction:column;gap:6px;max-width:980px">
<span style="font-size:12px;font-weight:600;color:#286329">Proposal for review · not built</span>
<h1 style="font-size:32px;font-weight:600">Edge panel, modernised</h1>
<p style="margin:0;font-size:15px;color:#4A535E">Same features, same tab, same owl. Fewer boxes, one clear action, a real empty state, and the panel only as tall as its content. Drawn with design/tokens.json colours; no blur or translucency, so it stays fast on Wayland and Windows.</p>
</header>
<div style="display:flex;gap:48px;align-items:flex-start">
<aside style="width:300px;flex:none;display:flex;flex-direction:column;gap:20px">
<figure style="margin:0;display:flex;flex-direction:column;gap:8px">
<figcaption style="font-size:14px;font-weight:600">Before: built panel today (dark, first run)</figcaption>
<img src="{BEFORE}" alt="Current edge panel: owl header, Ready card, Record and New script buttons, empty Scripts heading, tall empty space, drag hint at the bottom" style="width:254px;height:491px;border-radius:8px;border:1px solid #D5D1C7">
<span style="font-size:12px;color:#4A535E">Real screenshot, shown at 75%.</span>
</figure>
<div style="display:flex;flex-direction:column;gap:12px"><span style="font-size:14px;font-weight:600">What changes</span>{changes()}</div>
</aside>
<div style="display:flex;flex-direction:column;gap:32px">{row("a", "themeA")}{row("b", "themeB")}</div>
</div>
</div>'''

CSS = """@keyframes pm-pulse{0%,100%{opacity:1}50%{opacity:.35}}
.ring{animation:pm-pulse 1.2s ease-in-out infinite}
@media (prefers-reduced-motion: reduce){.ring{animation:none}}
.gk button{cursor:default}"""

def theme_js():
    out = {}
    for n, t in TH.items():
        t = dict(t)
        hc = n.endswith("-hc")
        t["shadow"] = "none" if hc else EL[n]
        t["edgeBorder"] = t["borderStrong"] if hc else t["border"]
        t["owlRun"] = t["indicator"] if n.startswith("dark") else "#3E9A4A"
        t["owlRec"] = t["recording"]
        out[n] = t
    return json.dumps(out)

LOGIC = f"""renderVals() {{
const TH = {theme_js()};
const A = this.props.themeA ?? 'dark', B = this.props.themeB ?? 'light';
return {{ a: TH[A], b: TH[B], themeA: A, themeB: B }};
}}"""

opts = list(TH.keys())
PROPS = json.dumps({"themeA": {"editor": "enum", "options": opts, "default": "dark"},
                    "themeB": {"editor": "enum", "options": opts, "default": "light"},
                    "$preview": {"width": 1860, "height": 1620}})

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "PanelModern.dc.html")
open(out, "w").write(page("Edge panel, modernised (proposal)", BODY, CSS, PROPS, LOGIC))
print("wrote", out)
