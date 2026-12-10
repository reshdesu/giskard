#!/bin/bash
# Four private headless GNOME displays side by side, each in its own D-Bus session.
# Nothing is installed; the user's desktop, pointer and keyboard are not used.
# Usage: run.sh [count=4] [seconds=20]
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
N=${1:-4}; S=${2:-20}; D=$(dirname "$(readlink -f "$0")")
echo "host: $(uname -r), $(gnome-shell --version), GPU: $(lspci 2>/dev/null | grep -iE 'vga|3d' | head -1 | cut -d: -f3)"
GPU_BUSY=$(ls /sys/class/drm/card*/device/gpu_busy_percent 2>/dev/null | head -1)
for i in $(seq 1 $N); do
  SUMS=(0 "12+30" "7*6" "100-58" "84/2"); dbus-run-session -- /usr/bin/python3 "$D/one_display.py" "giskard-spike-$i" "$S" "${SUMS[$i]}" &
done
if [ -n "$GPU_BUSY" ]; then
  sleep $((S/2)); echo "gpu_busy_percent mid-run: $(cat $GPU_BUSY)"
fi
wait
echo "done; logs in /tmp/giskard-spike-*.log"
