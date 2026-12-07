import json
T = json.load(open('' + __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', 'tokens.json') + ''))
FONTS = '<link href="https://fonts.googleapis.com/css2?family=Inter:opsz,wght@14..32,400..700&amp;family=JetBrains+Mono:wght@400;500&amp;display=swap" rel="stylesheet">'
BASE_CSS = """body{margin:0}
.gk{font-family:Inter,'Adwaita Sans','Segoe UI',system-ui,sans-serif;font-optical-sizing:auto;font-variation-settings:'opsz' 14;letter-spacing:0.01em;font-variant-ligatures:no-common-ligatures no-discretionary-ligatures no-contextual;line-height:1.45}
.gk .mono{font-family:'JetBrains Mono','Cascadia Mono',monospace;letter-spacing:0;font-variant-ligatures:none}
.gk .num{font-variant-numeric:tabular-nums}
.gk h1,.gk h2,.gk h3{letter-spacing:0;line-height:1.25;margin:0}
"""
def page(title, body, css="", props='{"$preview":{"width":1280,"height":800}}', logic="renderVals() { return {}; }"):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
{FONTS}
<style>
{BASE_CSS}{css}
</style>
</helmet>
{body}
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{props}'>
class Component extends DCLogic {{
{logic}
}}
</script>
</body>
</html>
"""
