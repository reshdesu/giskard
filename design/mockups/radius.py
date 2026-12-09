"""Apply the radius rule (2026-12-09): 6 px for buttons, fields, chips and rows; 10 px for panels, cards
and dialogs (the edge panel itself is 12, drawn by gen_panel_modern). Round things (dots, switches, avatars) and app-icon tiles keep their shape.
Regions that depict GNOME, Windows or other apps keep their real radii."""
import re, sys

SKIP_MARKERS = ['data-ui="gnome-dialog-preview"', 'data-ui="gnome-topbar"', 'data-ui="tray-menu"',
                'data-ui="notification"', 'data-ui="topbar-demo"', 'data-ui="windows-tray"', 'aria-hidden="true" style="position:absolute;left:210px']

def px(v): 
    m = re.fullmatch(r'(\d+(?:\.\d+)?)px', v.strip()); return float(m.group(1)) if m else None

def decide(n, style, tag):
    h = re.search(r'(?<![-\w])height: ?(\d+)px', style)
    w = re.search(r'(?<![-\w])width: ?(\d+)px', style)
    h = int(h.group(1)) if h else None; w = int(w.group(1)) if w else None
    if n >= 17 and n != 999: return None                       # icon tiles
    if h and h <= 24 and n * 2 >= h - 1 and (w is None or w <= 40): return None   # dots, switches
    if n == 999:
        return None if (h and h <= 24 and w and w <= 40) else 6
    if tag in ('button', 'input', 'select', 'textarea'):
        return 10 if 'min-height' in style and n >= 8 else 6
    if h is not None and h <= 48: return 6
    if n <= 6: return 6
    return 10

def transform(text):
    out, pos = [], 0
    skip_until = -1
    for m in re.finditer(r'style="([^"]*)"', text):
        s, e = m.span(1)
        # find tag name
        lt = text.rfind('<', 0, m.start()); tag = re.match(r'<\s*(\w+)', text[lt:]); tag = tag.group(1).lower() if tag else ''
        pre = text[max(0, lt - 5):m.end()]
        if any(k in text[lt:m.end()] for k in SKIP_MARKERS):
            # skip until this element's region ends: approximate by the next 4000 chars or closing marker
            skip_until = max(skip_until, m.end() + regionlen(text, lt))
        if m.start() < skip_until: continue
        style = m.group(1)
        def rep(rm):
            vals = rm.group(2).split()
            new = []
            for v in vals:
                n = px(v)
                if n is None or n == 0: new.append(v); continue
                d = decide(n if len(vals) == 1 else n, style, tag) if len(vals) == 1 else (6 if n <= 7 else 10)
                new.append(v if d is None else f'{d}px')
            return rm.group(1) + ' '.join(new)
        ns = re.sub(r'(border-radius: ?)([^;]+)', rep, style)
        if ns != style:
            out.append(text[pos:s]); out.append(ns); pos = e
    out.append(text[pos:])
    return ''.join(out)

def regionlen(text, lt):
    # length of the element starting at lt, by matching its tag
    tag = re.match(r'<\s*(\w+)', text[lt:]).group(1)
    depth, i = 0, lt
    for t in re.finditer(r'<(/?)%s\b[^>]*>' % tag, text[lt:]):
        depth += -1 if t.group(1) else 1
        if depth == 0: return t.end() - (m_end := 0)
    return 4000

if __name__ == '__main__':
    for p in sys.argv[1:]:
        t = open(p).read(); n = transform(t)
        open(p, 'w').write(n); print(p, 'changed' if n != t else 'same')
