# Runs inside the giskard-win11 VM: start one Windows Sandbox, run a command in it, stop it.
# Needs Windows 11 24H2+ (wsb CLI) and the Containers-DisposableClientVM feature.
$ErrorActionPreference = 'Stop'
$wsb = (Get-Command wsb -ErrorAction SilentlyContinue).Source
if (-not $wsb) { throw 'wsb CLI not found (Windows Sandbox not enabled, or needs a reboot/update)' }
$t0 = Get-Date
$out = & wsb start | Out-String
$id = ([regex]'[0-9a-fA-F-]{36}').Match($out).Value
if (-not $id) { throw "wsb start gave no id: $out" }
"started $id in $([int]((Get-Date) - $t0).TotalMilliseconds) ms"
& wsb list
& wsb exec --id $id -c 'cmd /c echo hello from sandbox' -r System
& wsb stop --id $id
'sandbox smoke test OK'
