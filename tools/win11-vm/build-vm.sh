#!/bin/bash
# Build (or rebuild) giskard's Windows 11 Enterprise evaluation test VM, fully unattended.
# User-mode libvirt (qemu:///session): no root, no libvirt group, no bridge.
# Nothing appears on screen: the VM's display is VNC on 127.0.0.1 only.
# The 90-day trial expires; run this again with --rebuild to start fresh.
set -euo pipefail
NAME=giskard-win11
HERE=$(dirname "$(readlink -f "$0")")
VMDIR=${VMDIR:-$HOME/vms/$NAME}
ISO_URL='https://go.microsoft.com/fwlink/?LinkId=2382600&clcid=0x409&culture=en-us&country=us'
ISO=$VMDIR/win11-enterprise-eval.iso
MEM=${MEM:-8192}; CPUS=${CPUS:-6}; DISK_GB=${DISK_GB:-64}; SSH_PORT=${SSH_PORT:-22822}
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}   # same libvirt as virt-manager
V="virsh -c qemu:///session"
mkdir -p "$VMDIR"; chmod 700 "$VMDIR"

if [ "${1:-}" = "--rebuild" ]; then
  $V destroy $NAME 2>/dev/null || true
  $V undefine $NAME --nvram --tpm 2>/dev/null || $V undefine $NAME --nvram 2>/dev/null || true
  rm -f "$VMDIR/disk.qcow2" "$VMDIR/unattend.iso"
fi
if $V dominfo $NAME >/dev/null 2>&1; then echo "$NAME already exists (use --rebuild)"; exit 0; fi

if [ ! -s "$ISO" ]; then
  echo "Downloading Windows 11 Enterprise evaluation ISO (~7 GB)…"
  curl -L --fail --retry 3 -C - -o "$ISO.part" "$ISO_URL" && mv "$ISO.part" "$ISO"
fi

# local password, kept next to the VM (mode 600)
[ -s "$VMDIR/password" ] || { head -c 18 /dev/urandom | base64 | tr -d '/+=' > "$VMDIR/password"; chmod 600 "$VMDIR/password"; }
PW=$(cat "$VMDIR/password")
T=$(mktemp -d); sed "s|@@PASSWORD@@|$PW|g" "$HERE/autounattend.xml" > "$T/autounattend.xml"
xorriso -as mkisofs -quiet -V UNATTEND -J -r -o "$VMDIR/unattend.iso" "$T"; rm -rf "$T"

virt-install --connect qemu:///session --name $NAME \
  --osinfo win11 --memory $MEM --vcpus $CPUS --cpu host-passthrough \
  --machine q35 --boot uefi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=yes \
  --tpm backend.type=emulator,backend.version=2.0,model=tpm-crb \
  --disk path="$VMDIR/disk.qcow2",size=$DISK_GB,bus=sata,format=qcow2 \
  --cdrom "$ISO" --disk path="$VMDIR/unattend.iso",device=cdrom,bus=sata \
  --network none \
  --qemu-commandline="-netdev user,id=gisknet,hostfwd=tcp:127.0.0.1:$SSH_PORT-:22 -device e1000e,netdev=gisknet,bus=pcie.0,addr=0x1f.0x7" \
  --graphics vnc,listen=127.0.0.1 --video qxl \
  --noautoconsole --wait 0
# virt-install stops the VM at the installer's first reboot; restart it until setup is done
( for i in $(seq 1 120); do sleep 30; $V domstate $NAME 2>/dev/null | grep -q "shut off" && $V start $NAME >/dev/null 2>&1; \
    SSHPASS=$PW timeout 15 sshpass -e ssh -p $SSH_PORT -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR giskard@127.0.0.1 "type C:\\giskard-setup-done.txt" >/dev/null 2>&1 && { echo "Windows ready, finishing setup"; if "$HERE/finish-vm.sh"; then echo "VM ready: ssh -p $SSH_PORT giskard@127.0.0.1"; else echo "BUILD FAILED in finish-vm.sh (see above)"; fi; break; }; done ) >> "$VMDIR/build.log" 2>&1 &
# UEFI asks "Press any key to boot from CD": press Enter for the first 20 s
for i in $(seq 1 20); do $V send-key $NAME KEY_ENTER >/dev/null 2>&1 || true; sleep 1; done
echo "Installing in the background (~40 min: Windows, reboots, then giskard + tests; log: $VMDIR/build.log). Watch with: virt-manager -c qemu:///session --show-domain-console $NAME"
echo "When done: ssh -p $SSH_PORT giskard@127.0.0.1   (password in $VMDIR/password)"
