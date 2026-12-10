# Private displays spike (Dec 2026)

Hidden headless GNOME desktops with giskard's own pointer and keyboard. See the review doc
"giskard on a virtual monitor: expert review" and docs/DECISIONS.md.

- `run.sh [count] [seconds]`: start N hidden displays, type into each, print timings (JSON per display).
- `watch.sh [count] [seconds]`: same, plus one viewer window showing all displays (60 fps).
- Needs `mutter` (`sudo apt install mutter`); `COMPOSITOR=gnome-shell` also works but costs twice the memory.
- Apps run with a throwaway HOME so they never touch the user's files.

Measured on odin (Ryzen 9 3900X, RTX 4060 Ti, GNOME 50.1), 4 displays at once with bare mutter:
~265 MB each, first frame ~60 ms, 32-36 fps per stream while the pointer glides at 60 Hz, pointer call ~0.7 ms.
