# Crude local preview of a .dc.html board: evaluate renderVals with node, then substitute {{x}} and sc-if.
import json, re, subprocess, sys
src, out, props = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
h = open(src).read()
logic = re.search(r'class Component extends DCLogic \{(.*)\}\s*</script>', h, re.S).group(1)
js = f"class DCLogic{{}};class Component extends DCLogic{{{logic}}};const c=new Component();c.props={json.dumps(props)};console.log(JSON.stringify(c.renderVals()))"
vals = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
def get(expr):
    expr = expr.strip()
    if expr in ("true", "false"): return expr == "true"
    v = vals
    try:
        for p in expr.split("."): v = v[p]
    except (KeyError, TypeError): return ""
    return v
body = re.search(r'<x-dc>(.*)</x-dc>', h, re.S).group(1)
helmet = re.search(r'<helmet>(.*)</helmet>', body, re.S).group(1)
body = re.sub(r'<helmet>.*</helmet>', '', body, flags=re.S)
# sc-if (innermost first)
pat = re.compile(r'<sc-if value="\{\{([^}]*)\}\}"[^>]*>((?:(?!<sc-if).)*?)</sc-if>', re.S)
while pat.search(body):
    body = pat.sub(lambda m: m.group(2) if get(m.group(1)) else "", body)
body = re.sub(r'\{\{([^}]*)\}\}', lambda m: str(get(m.group(1))), body)
open(out, "w").write(f"<!doctype html><html><head><meta charset=utf-8>{helmet}</head><body>{body}</body></html>")
