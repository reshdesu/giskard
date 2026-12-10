# Windows 11 test VM (odin)

Rebuildable Windows 11 Enterprise evaluation VM for testing giskard on Windows (Sandbox, Hyper-V).
User-mode libvirt (qemu:///session); no window on screen; files in ~/vms/giskard-win11.

- `./build-vm.sh` builds it unattended (download ~8 GB, ~20 min). `./build-vm.sh --rebuild` when the
  90-day trial expires.
- Answer file turns on Windows Sandbox + Hyper-V, activates the trial, installs OpenSSH.
- `./vmssh '<command>'` runs a command in the VM (SSH on 127.0.0.1:22822).
- `vmtype.py` types into the VM through libvirt when SSH is not up yet.
- Watch it: `virt-manager -c qemu:///session --show-domain-console giskard-win11`.

Notes: passt networking gave Windows no DHCP lease, so the VM uses QEMU's built-in network with a host
port forward. Still to automate: Python + Git + giskard install and the test run (see setup-in-vm.ps1 / PLAN).
