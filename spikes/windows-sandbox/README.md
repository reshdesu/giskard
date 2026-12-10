# Windows Sandbox spike (private desktops on Windows)

Decided 2026-12-10: on Windows, private desktops are Windows Sandbox, one at a time (Sandbox runs a
single instance), spike first. This spike answers whether giskard can run a script in a Sandbox
out of the person's way: start/stop time, whether the Sandbox has a desktop without its window,
frames and input through a giskard helper inside (`agent.py`, TCP), and memory.

Run on the test VM (tools/win11-vm, PR 6) from its logged-on desktop session:

```
cd %USERPROFILE%\giskard
git fetch origin claude/project-thread-ueqyfh && git checkout -B spike FETCH_HEAD
.venv\Scripts\python spikes\windows-sandbox\spike.py
```

Over SSH, wrap it in a one-off `/it` scheduled task (as finish-vm.sh does), then read
`C:\gk-spike-out\result.json`, `spike.log` and the JPEGs.
