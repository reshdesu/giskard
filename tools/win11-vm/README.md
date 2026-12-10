# Windows 11 test VM (odin)

Rebuildable Windows 11 Enterprise evaluation VM for testing giskard on Windows (Sandbox, Hyper-V).
User-mode libvirt (qemu:///session); no window on screen; files in ~/vms/giskard-win11.
Everything is scripted: nothing is set up by hand inside the VM. A fix goes into these files, not the live VM.

- `./build-vm.sh` builds the finished VM unattended (download ~8 GB once, then ~40 min).
  `./build-vm.sh --rebuild` when the 90-day trial expires. Progress: `~/vms/giskard-win11/build.log`.
  1. `autounattend.xml`: Windows install, local user `giskard` + autologon, Sandbox + Hyper-V, OpenSSH,
     trial activation, screen and sleep timeouts off.
  2. `finish-vm.sh` (also safe to run alone): updates the Windows Sandbox app (brings the `wsb` CLI),
     runs `dev-setup.ps1` (Python 3.12, Git, giskard clone + venv + pytest -> `C:\giskard-tests.txt`),
     runs `sandbox-smoke.ps1` (start / exec / stop a Sandbox -> `C:\giskard-sandbox.txt`), shuts down
     and saves the disk snapshot `clean`.
- `./reset-vm.sh [--start]` goes back to `clean` in seconds.
- `./vmssh '<command>'` runs a command in the VM (SSH on 127.0.0.1:22822).
- `vmtype.py` types into the VM through libvirt when SSH is not up yet.
- Watch it: `virt-manager -c qemu:///session --show-domain-console giskard-win11`.

Notes:
- The scripts set `XDG_RUNTIME_DIR=/run/user/<uid>` so they use the same user libvirt as virt-manager;
  without it a second libvirt starts and virt-manager shows the VM as off.
- Windows Sandbox and `wsb` only work from the logged-in desktop session, not over SSH, so
  `finish-vm.sh` runs those steps through a one-off interactive scheduled task.
- passt networking gave Windows no DHCP lease, so the VM uses QEMU's built-in network with a host
  port forward.
