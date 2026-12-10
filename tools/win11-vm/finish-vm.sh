#!/bin/bash
# Second half of the unattended build (build-vm.sh calls it once Windows setup is done).
# Safe to run again on an existing VM. Steps, all over SSH, nothing by hand:
#   1. update Windows Sandbox to the app that ships the wsb CLI (needs the desktop session)
#   2. dev-setup.ps1: Python 3.12, Git, giskard clone + venv + pytest -> C:\giskard-tests.txt
#   3. sandbox-smoke.ps1: start, exec in, stop one Windows Sandbox -> C:\giskard-sandbox.txt
#   4. shut down and save the qcow2 snapshot "clean" (reset-vm.sh goes back to it)
set -uo pipefail
NAME=giskard-win11
HERE=$(dirname "$(readlink -f "$0")")
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}   # same libvirt as virt-manager
VMDIR=${VMDIR:-$HOME/vms/$NAME}
V="virsh -c qemu:///session"
S="$HERE/vmssh"
ps() { $S "powershell -NoProfile -ExecutionPolicy Bypass -Command -"; }   # script on stdin
put() { $S "powershell -NoProfile -Command \"\$input | Set-Content C:\\$(basename "$1")\"" < "$1"; }
# run a command in the logged-in desktop session (Sandbox needs it; SSH is a service session)
desktop() {  # desktop "<cmd line>" <marker file> <timeout s>
  printf '%s\n' "Remove-Item C:\\$2 -ErrorAction SilentlyContinue" \
    "Set-Content C:\\giskard-task.cmd '$1 & echo done> C:\\$2'" \
    "schtasks /create /tn giskard-task /tr C:\\giskard-task.cmd /sc once /st 23:59 /it /f /rl highest | Out-Null" \
    "schtasks /run /tn giskard-task | Out-Null" | ps
  for _ in $(seq 1 $(( $3 / 10 ))); do sleep 10; $S "if exist C:\\$2 echo yes" 2>/dev/null | grep -q yes && return 0; done
  echo "timed out: $1"; return 1
}
$V domstate $NAME | grep -q "shut off" && $V start $NAME >/dev/null
FAIL=0
up=0; for _ in $(seq 1 60); do $S "echo up" >/dev/null 2>&1 && { up=1; break; }; sleep 10; done
[ $up = 1 ] || { echo "SSH to the VM never came up. Last error:"; $S "echo up"; exit 1; }
for f in dev-setup.ps1 sandbox-smoke.ps1; do put "$HERE/$f"; done
echo "== 1/4 Windows Sandbox app update"
printf '%s\n' '$p = "$env:LOCALAPPDATA\Microsoft\WindowsApps\wsb.exe"' \
  'if (-not (Test-Path $p)) { Start-Process -FilePath C:\Windows\System32\WindowsSandbox.exe }' \
  'for ($i = 0; $i -lt 60 -and -not (Test-Path $p); $i++) { Start-Sleep 10 }' \
  'Get-Process WindowsSandbox* -ErrorAction SilentlyContinue | Stop-Process -Force' \
  'if (Test-Path $p) { "wsb ok" } else { "wsb missing" }' > /tmp/giskard-sbx-update.ps1
put /tmp/giskard-sbx-update.ps1
desktop "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\giskard-sbx-update.ps1 > C:\\giskard-sbx-update.txt 2>&1" giskard-sbx-update.done 900
$S "type C:\\giskard-sbx-update.txt" | tee /dev/stderr | grep -q "wsb ok" || FAIL=1
echo "== 2/4 Python, Git, giskard, tests"
$S "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\dev-setup.ps1" > /tmp/giskard-dev-setup.log 2>&1 || FAIL=1
tail -5 /tmp/giskard-dev-setup.log
echo "== 3/4 Windows Sandbox smoke test"
desktop "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\sandbox-smoke.ps1 > C:\\giskard-sandbox.txt 2>&1" giskard-sandbox.done 300
$S "type C:\\giskard-sandbox.txt" | tee /dev/stderr | grep -q "smoke test OK" || FAIL=1
[ $FAIL = 0 ] || { echo "FAILED: a step above failed, no snapshot saved (VM left running to look at)"; exit 1; }
echo "== 4/4 snapshot 'clean'"
$S "shutdown /s /t 5" >/dev/null 2>&1
for _ in $(seq 1 60); do $V domstate $NAME | grep -q "shut off" && break; sleep 5; done
qemu-img snapshot -d clean "$VMDIR/disk.qcow2" 2>/dev/null
qemu-img snapshot -c clean "$VMDIR/disk.qcow2" && echo "snapshot clean saved. Reset any time with reset-vm.sh"
