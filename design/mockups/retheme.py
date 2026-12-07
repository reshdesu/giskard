"""Move the older boards onto design/tokens.json: pearl/slate neutrals, green accent.
Pixels that depict other apps or the OS (GNOME top bar, tray menu, Windows taskbar,
app screenshots) keep their own colours."""
import json, re, sys
T = json.load(open('' + __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', 'tokens.json') + ''))['themes']
L, D = T['light'], T['dark']
P = '' + __import__('os').path.dirname(__import__('os').path.abspath(__file__)) + '/'
KEY = {'bg': 'bg', 'header': 'surface-2', 'surface': 'surface', 'side': 'bg', 'chip': 'surface-2',
       'thumb': 'surface-2', 'row': 'bg', 'sunken': 'bg', 'ink': 'text', 'muted': 'text-2',
       'border': 'border', 'border2': 'border-strong', 'todo': 'border', 'select': 'accent-soft',
       'ok': 'success-text', 'okBg': 'accent-soft', 'warn': 'warning-text', 'amber': 'warning-text',
       'warnBg': 'warning-soft', 'danger': 'error-text', 'dangerBg': 'error-soft',
       'accent': 'accent', 'link': 'accent'}
EXTRA = {'light': {'desk': '#D8D4CA', 'on': L['surface'], 'dangerLine': '#E6BFAF'},
         'dark': {'desk': '#10151B', 'on': D['border'], 'dangerLine': '#6A3A30'}}
def themed(name, t):
    out = {k: t[v] for k, v in KEY.items()}
    out.update(EXTRA[name])
    out.update(accent=t['accent'], accentHover=t['accent-hover'], onAccent=t['on-accent'],
               accentRing=t['accent'] + '66', warnFill=t['warning'],
               onWarn=t['text'] if name == 'light' else t['on-accent'],
               rec=t['recording'], onRec=L['surface'], info=t['info'])
    return out
NEW = {'light': themed('light', L), 'dark': themed('dark', D)}

def fix_dict(src):
    def rep(m):
        name, body = m.group(1), m.group(2)
        keys = re.findall(r"(\w+):\s*'#[0-9A-Fa-f]{3,8}'", body)
        vals = NEW[name]
        allk = keys + [k for k in ('accent', 'accentHover', 'onAccent', 'accentRing', 'warnFill', 'onWarn', 'rec', 'onRec', 'info') if k not in keys]
        return f"{name}: {{ " + ", ".join(f"{k}: '{vals[k]}'" for k in allk) + " }"
    return re.sub(r"^(light|dark): \{([^}]*)\}", rep, src, flags=re.M)

def sub_line(src, n, pairs):
    lines = src.split('\n')
    for a, b in pairs:
        assert a in lines[n - 1], (n, a)
        lines[n - 1] = lines[n - 1].replace(a, b)
    return '\n'.join(lines)

ACC_BTN = [('background: #1C71D8; color: #FFFFFF', 'background: {{t.accent}}; color: {{t.onAccent}}')]
LINK = 'a{color:%s}a:hover{color:%s}' % (L['accent'], L['accent-hover'])
edits = {
 'Failure': [(31, ACC_BTN), (69, [('2px solid #1C71D8', '2px solid {{t.accent}}'), ('rgba(28,113,216,0.4)', '{{t.accentRing}}')]),
             (52, [('#E66100', '{{t.warnFill}}')]), (53, [('background: #E66100; color: #FFFFFF', 'background: {{t.warnFill}}; color: {{t.onWarn}}')])],
 'FirstRun': [(54, [('#1C71D8', '{{t.accent}}')]), (72, [('2px solid #1C71D8', '2px solid {{t.accent}}'), ('rgba(28,113,216,0.35)', '{{t.accentRing}}')]),
              (90, ACC_BTN), (107, [("'#1C71D8'", 't.accent')])],
 'Labeler': [(30, ACC_BTN), (53, [('accent-color: #1C71D8', 'accent-color: {{t.accent}}')]), (57, ACC_BTN),
             (40, [('#3584E4', '{{t.accent}}')]), (41, [('background: #3584E4; color: #FFFFFF', 'background: {{t.accent}}; color: {{t.onAccent}}')]),
             (42, [('#E66100', '{{t.warnFill}}')]), (43, [('#E66100', '{{t.warnFill}}')]), (44, [('#E66100', '{{t.warnFill}}')]),
             (45, [('#F6C343', '{{t.info}}')]), (46, [('background: #F6C343; color: #1B2333', 'background: {{t.info}}; color: ' + L['surface'])])],
 'Recorder': [(25, [('#FF5A4E', D['recording'])]), (55, [('background: #C01C28; color: #FFFFFF', 'background: {{t.rec}}; color: {{t.onRec}}')])],
 'Scripts': [(23, ACC_BTN + [('fill="#FFFFFF"', 'fill="{{t.onAccent}}"')]), (40, [('#1C71D8', '{{t.accent}}')]), (60, [('#1C71D8', '{{t.accent}}')]),
             (80, [('#1C71D8', '{{t.accent}}')]), (81, [('color: #FFFFFF; background: #1C71D8', 'color: {{t.onAccent}}; background: {{t.accent}}')]),
             (115, [("'2px solid #1C71D8'", "'2px solid ' + t.accent"), ("'2px solid rgba(28,113,216,0.45)'", "'2px solid ' + t.accentRing")])],
 'Main': [(19, [('#F6F4EE', L['surface']), ('#1B2333', L['text'])]),
          (28, [('background: #FFFFFF; border: 1px solid #DEDDDA', f"background: {L['surface']}; border: 1px solid {L['border']}"),
                ('background-color: #FFFFFF', f"background-color: {L['surface']}"), ('1px solid #DEDDDA', f"1px solid {L['border']}"),
                ('fill="#1B2333"', f'fill="{L["text"]}"')]),
          (30, [('#0F141C', D['bg']), ('#E8E4D8', D['text'])]),
          (36, [('#FF5A4E', D['recording']), ('background: #F6C343; color: #000', f"background: {D['warning']}; color: {D['bg']}")])],
}
for f, es in edits.items():
    p = P + f + '.dc.html'
    s = open(p).read()
    s = re.sub(r"a\{color:#[0-9A-F]{6}\}a:hover\{color:#[0-9A-F]{6}\}", LINK, s)
    for n, pairs in es:
        s = sub_line(s, n, pairs)
    if f == 'Main':
        s = s.replace('color: #5A6272', 'color: ' + L['text-2']).replace('color: #9AA3B2', 'color: ' + D['text-2'])
        s = s.replace('fill="#1B2333" mask="url(#gk608)"', f'fill="{L["text"]}" mask="url(#gk608)"')
    else:
        s = fix_dict(s)
    open(p, 'w').write(s)
    print('ok', f)
