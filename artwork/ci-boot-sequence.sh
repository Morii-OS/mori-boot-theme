#!/usr/bin/env bash
# Boots a disposable Debian 13 guest and measures the boot splash it actually drew.
#
# This is the only check in this repository that cannot be satisfied by reading files: the
# question is whether Plymouth draws the four-second sequence on a real kernel VT, with real
# udev, real systemd and real plymouthd, and a container has never had a virtual terminal the
# kernel owns. So the answer comes from a guest.
#
# What the guest is:
#
#   artwork/boot-vm-prepare.sh builds it - debootstrap trixie, amd64 only, this repository's
#   theme installed into it, the packaged DefaultTheme and the packaged boot arguments, plus
#   a serial console that logs root in so the guest can be asked what it attached to. The
#   theme is inside the initramfs the same way the mori-plymouth-theme hook puts it there,
#   which is separately confirmed with lsinitramfs.
#
# What the harness does:
#
#   QEMU's monitor command `screendump` writes the guest's console surface as a PPM - what
#   Plymouth composited, with nothing between. Every dump is hashed and only the ones that
#   differ from the previous are kept, each with the host's wall-clock time, so the result is
#   a frame-by-frame record of the sequence rather than a guess at a polling rate. Then
#   artwork/boot-frames.py measures what was on the panel.
#
# Not claimed: this is not the developer's hardware, and it is not bare metal. If /dev/kvm is
# unusable the guest runs under QEMU's TCG interpreter, and a sequence timed there is timed
# on an emulator, which boot-frames.py reports as such.
#
# Usage: ci-boot-sequence.sh OUTDIR            (defaults: 90 s of boot, frames as they change)
# Environment:
#   MORI_BOOT_INITRD  guest root, as a cpio.gz handed over as the initramfs
#   MORI_BOOT_KERNEL  guest kernel
#   MORI_BOOT_APPEND  kernel arguments; defaults to the ones the packaging installs
#   MORI_BOOT_SECONDS how long to watch the panel
#   MORI_BOOT_MAX     stop after this many changed frames
#   MORI_BOOT_GRACE   seconds to leave the guest up afterwards, for late units to log
#   MORI_BOOT_KVM     1 to ask QEMU for /dev/kvm
set -Eeuo pipefail

cd "$(dirname "$0")/.."
OUT=${1:?usage: ci-boot-sequence.sh OUTDIR}
INITRD=${MORI_BOOT_INITRD:-/dev/shm/mori-boot-vm/initrd.cpio.gz}
KERNEL=${MORI_BOOT_KERNEL:-/dev/shm/mori-boot-vm/vmlinuz}
SECONDS_LIMIT=${MORI_BOOT_SECONDS:-90}
# The guest is left running after the panel stops being photographed, so that a unit which
# starts late still gets to say something on the serial log before the machine goes away.
GRACE=${MORI_BOOT_GRACE:-30}
MAXFRAMES=${MORI_BOOT_MAX:-400}
# console=tty0 as well as the serial port, and in that order, so the serial log is complete and
# there is still a VT for Plymouth to take over.
#
# plymouth.ignore-serial-consoles is not in the packaging's arguments and must not be read as
# though it were: it is here because this harness puts a serial console on the kernel command
# line, and Plymouth's device manager (create_devices_from_terminals, in
# src/libply-splash-core/ply-device-manager.c) returns as soon as it has found one, before it
# ever looks at DRM. Measured, not guessed: eleven captures drew nothing, and the guest's own
# trace showed the boot daemon opening /dev/tty1 as a text display with no renderer behind it,
# while the same daemon told to ignore serial consoles logged "found DRM device /dev/dri/card0",
# "drm driver: bochs-drm" and "Creating 1400x1050 renderer head". A real boot has no serial
# console and needs no such argument; without it here the capture would measure the harness.
#
# vt.global_cursor_default=0 because a blinking text cursor makes the panel differ every half
# second for the rest of the capture, and the frame cap would then be spent on the blink instead
# of on the splash. Plymouth blanks the cursor itself, so this only removes noise.
APPEND=${MORI_BOOT_APPEND:-"console=ttyS0,115200 console=tty0 loglevel=3 quiet splash plymouth.ignore-serial-consoles plymouth.force-scale=1 video=1400x1050 vt.global_cursor_default=0"}

skip() {
    echo "SKIPPED: $1"
    echo "SKIPPED: the boot sequence was not measured by this run, so no claim about it is"
    echo "SKIPPED: being made here. See artwork/boot-vm-prepare.sh for the guest to build."
    exit 0
}

command -v qemu-system-x86_64 > /dev/null || skip "qemu-system-x86_64 is not installed"
[ -r "$INITRD" ] || skip "$INITRD is not a readable guest root (MORI_BOOT_INITRD)"
[ -r "$KERNEL" ] || skip "$KERNEL is not a readable kernel (MORI_BOOT_KERNEL)"

# The reference is the file Plymouth was handed - plymouth/mori-bloom/logo.png. That is the
# right thing to compare a panel against, because it is what the renderer composites; that it
# is still the toolkit's master is proven by ci-bitmaps.sh, which re-renders it from
# MORI_BRAND_DIR and fails on any difference, so a panel matching logo.png matches the Bloom.
MASTER=plymouth/mori-bloom/logo.png
[ -r "$MASTER" ] || skip "$MASTER is not in this checkout"

ACCEL="-cpu qemu64"
if [ "${MORI_BOOT_KVM:-0}" = "1" ] && [ -w /dev/kvm ]; then
    ACCEL="-enable-kvm"
fi

MON=$(mktemp -u /tmp/mori-boot-mon.XXXXXX)
mkdir -p "$OUT"
rm -f "$OUT"/*.ppm "$OUT"/console.log "$MON"

timeout $((SECONDS_LIMIT + 240)) qemu-system-x86_64 $ACCEL -machine q35 -m 2560 -smp 2 \
    -kernel "$KERNEL" -initrd "$INITRD" \
    -append "$APPEND" \
    -vga std -display none \
    -monitor "unix:$MON,server,nowait" \
    -serial "file:$OUT/console.log" \
    -no-reboot -no-shutdown &
QPID=$!

python3 - "$MON" "$OUT" "$SECONDS_LIMIT" "$MAXFRAMES" <<'PY'
"""Dump the guest panel until it stops changing, keeping only what changed and when."""

import hashlib
import os
import socket
import sys
import time

mon, out, limit, maximum = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])


def connect():
    for _ in range(600):
        if os.path.exists(mon):
            try:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(10)
                sock.connect(mon)
                sock.recv(4096)                     # "(qemu)\n"
                return sock
            except OSError:
                pass
        time.sleep(0.05)
    raise SystemExit("qemu never opened its monitor socket")


def command(sock, text):
    sock.sendall((text + "\n").encode())
    got = b""
    while b"(qemu)" not in got:
        try:
            chunk = sock.recv(4096)
        except socket.timeout:
            break
        if not chunk:
            break
        got += chunk
    return got.decode(errors="replace")


def dump(sock, path):
    """The bytes QEMU just wrote, or None if this frame did not arrive."""
    try:
        os.unlink(path)
    except OSError:
        pass
    command(sock, "screendump %s" % path)
    for _ in range(200):
        try:
            first = os.path.getsize(path)
        except OSError:
            time.sleep(0.005)
            continue
        time.sleep(0.01)
        if os.path.getsize(path) == first and first > 0:
            with open(path, "rb") as handle:
                return handle.read()
    return None


sock = connect()
start = time.monotonic()
current = os.path.join(out, ".current.ppm")
stamps = open(os.path.join(out, "stamps.txt"), "w")
with open(os.path.join(out, "start.txt"), "w") as handle:
    handle.write("%.6f\n" % time.time())             # host UTC, to line up with the guest

previous = None
kept = 0
polls = 0
while time.monotonic() - start < limit and kept < maximum:
    frame = dump(sock, current)
    polls += 1
    if frame is None:
        continue
    digest = hashlib.sha256(frame).hexdigest()
    if digest == previous:
        continue
    previous = digest
    with open(os.path.join(out, "f%04d.ppm" % kept), "wb") as handle:
        handle.write(frame)
    stamps.write("%d %.3f\n" % (kept, time.monotonic() - start))
    stamps.flush()
    kept += 1

stamps.write("# polls=%d kept=%d end=%.3f\n" % (polls, kept, time.monotonic() - start))
stamps.close()
os.unlink(current)
print("kept %d changed frames from %d panel dumps over %.2f s" % (kept, polls, time.monotonic() - start))
PY

sleep "$GRACE"
kill "$QPID" 2>/dev/null || true
wait "$QPID" 2>/dev/null || true
rm -f "$MON"

python3 artwork/boot-frames.py "$OUT" "$MASTER"
