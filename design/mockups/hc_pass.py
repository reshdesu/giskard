"""Theme pass (2026-12-08): the window boards switch with a Theme tweak (light, dark, light-hc,
dark-hc) instead of a Dark switch, and mark their root with data-theme so the fidelity check
knows which themes each board covers. Colours come from design/tokens.json via retheme's map."""
import json, os, re
P = os.path.dirname(os.path.abspath(__file__)) + "/"
T = json.load(open(P + "../tokens.json"))["themes"]
KEY = {'bg': 'bg', 'header': 'surface-2', 'surface': 'surface', 'side': 'bg', 'chip': 'surface-2',
       'thumb': 'surface-2', 'row': 'bg', 'sunken': 'bg', 'ink': 'text', 'muted': 'text-2',
       'border': 'border', 'border2': 'border-strong', 'todo': 'border', 'select': 'accent-soft',
       'ok': 'success-text', 'okBg': 'accent-soft', 'warn': 'warning-text', 'amber': 'warning-text',
       'warnBg': 'warning-soft', 'danger': 'error-text', 'dangerBg': 'error-soft',
       'accent': 'accent', 'link': 'accent'}

def themed(name):
    t = T[name]
    light = name.startswith("light")
    out = {k: t[v] for k, v in KEY.items()}
    out.update(desk=T["light"]["border"] if light else T["dark"]["bg"] if name == "dark" else "#05080B",
               on=t["surface"] if light else t["border"], dangerLine=t["error"],
               accentHover=t["accent-hover"], onAccent=t["on-accent"], accentRing=t["accent"] + "66",
               warnFill=t["warning"], onWarn=t["text"] if light else t["on-accent"],
               rec=t["recording"], onRec=T["light"]["surface"] if name != "light-hc" else t["surface"], info=t["info"])
    out.update({"light": {"desk": "#D8D4CA", "dangerLine": "#E6BFAF"},     # as signed off (retheme.py)
                "dark": {"desk": "#10151B", "dangerLine": "#6A3A30"}}.get(name, {}))
    return out

OPTS = '"theme":{"editor":"enum","options":["light","dark","light-hc","dark-hc"],"default":"%s"}'

for f in ("Scripts", "Recorder", "FirstRun", "Failure", "Labeler"):
    p = P + f + ".dc.html"
    s = open(p).read()
    m = re.search(r'"dark":\{"editor":"boolean","default":(true|false)\}', s)
    if not m:
        print("skip (already done)", f); continue
    s = s.replace(m.group(0), OPTS % ("dark" if m.group(1) == "true" else "light"))
    # palettes: keep each board's own keys, add both high-contrast themes
    lm = re.search(r"^light: \{([^}]*)\}", s, re.M)
    keys = re.findall(r"(\w+):\s*'#", lm.group(1))
    def line(name):
        v = themed(name)
        return f"'{name}': {{ name: '{name}', " + ", ".join(f"{k}: '{v[k]}'" for k in keys) + " }"
    s = re.sub(r"^light: \{[^}]*\},?\n", line("light") + ",\n", s, count=1, flags=re.M)
    s = re.sub(r"^dark: \{[^}]*\}", line("dark") + ",\n" + line("light-hc") + ",\n" + line("dark-hc"), s, count=1, flags=re.M)
    s = re.sub(r"T\[this\.props\.dark (\? 'dark' : 'light'|=== false \? 'light' : 'dark')\]",
               "T[this.props.theme ?? '%s']" % ("dark" if m.group(1) == "true" else "light"), s)
    assert "this.props.dark" not in s, f
    # root element carries the theme name for the fidelity check
    s = re.sub(r"(</helmet>\n<div)", r'\1 data-theme="{{t.name}}"', s, count=1)
    open(p, "w").write(s)
    print("ok", f)
