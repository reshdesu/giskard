#!/bin/bash
# Watch giskard's hidden desktops live: starts N private mutter displays (default 4),
# each with a calculator that giskard types into, and opens ONE window showing them all.
# Only the viewer window appears on your screen; giskard never touches your own mouse or keyboard.
# Usage: watch.sh [count=4] [seconds=60]      Close the viewer or wait; everything stops by itself.
N=${1:-4}; S=${2:-60}; D=$(dirname "$(readlink -f "$0")")
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
OUT=$(mktemp -d /tmp/giskard-watch.XXXX); export OUT NO_CAPTURE=1 COMPOSITOR=${COMPOSITOR:-mutter} KEY_DELAY=${KEY_DELAY:-0.15}
# a different job in each hidden desktop, so you can see they are independent
APPS=(x "gnome-calculator" "gnome-text-editor" "nautilus" "gnome-characters")
FIRST=(x "12+30" "hello" "Doc" "owl")
LOOP=(x "+1+1+1+1+1+1+1+1\n" "giskard types here on its own keyboard while you keep yours. " "" "")
for i in $(seq 1 $N); do
  k=$(( (i-1) % 4 + 1 ))
  APP="${APPS[$k]}" LOOP_TEXT="$(printf "${LOOP[$k]}")" dbus-run-session -- /usr/bin/python3 "$D/one_display.py" "giskard-watch-$$-$i" "$S" "${FIRST[$k]}" > "$OUT/result-$i.json" 2>/dev/null &
done
for t in $(seq 1 100); do [ "$(ls $OUT/node-* 2>/dev/null | wc -l)" -ge "$N" ] && break; sleep 0.1; done
sleep 2
echo "Showing $N hidden desktops for $S s (close the window to stop watching)"
timeout $((S+5)) /usr/bin/python3 "$D/view.py" "$S" $(cat $(ls $OUT/node-* | sort)) &
wait
cat $OUT/result-*.json; rm -rf "$OUT"
