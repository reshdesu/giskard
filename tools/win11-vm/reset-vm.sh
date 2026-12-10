#!/bin/bash
# Put the giskard-win11 VM back to the "clean" snapshot made at the end of the build (seconds).
set -euo pipefail
NAME=giskard-win11
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
VMDIR=${VMDIR:-$HOME/vms/$NAME}
V="virsh -c qemu:///session"
if ! $V domstate $NAME | grep -q "shut off"; then
  $V shutdown $NAME >/dev/null; for _ in $(seq 1 60); do $V domstate $NAME | grep -q "shut off" && break; sleep 2; done
  $V domstate $NAME | grep -q "shut off" || $V destroy $NAME
fi
qemu-img snapshot -a clean "$VMDIR/disk.qcow2"
[ "${1:-}" = "--start" ] && $V start $NAME
echo "reset to clean"
