#!/usr/bin/env bash
# Builds the disposable Debian 13 guest that artwork/ci-boot-sequence.sh boots.
#
# amd64 only, like everything else in Mori. The guest is a test input, not an artefact: it is
# thrown away when the measurement is done, it runs on a machine that is not the developer's
# laptop, and it holds no user data.
#
# Two things about it are worth stating out loud rather than discovering later.
#
# The packages are not signature-checked, because the sandbox this was built in has no
# debian-archive-keyring installed and debootstrap therefore warns and continues. For a
# throwaway guest measuring a splash that is accepted; for anything else it is not.
#
# The guest filesystem is handed to the kernel as the initramfs instead of being written to a
# disk image. That is not a shortcut around the thing being measured - the theme, the
# plymouthd.conf, the module set, systemd and udev are the same files the packaging hook copies
# into a real initramfs, and the hook itself is checked separately with update-initramfs and
# lsinitramfs at the end of this script. It avoids a block layer only because writing an ext4
# image onto a tmpfs, then mounting it without losetup or FUSE, is not possible in this
# sandbox; both were tried and both failed. The consequence is real and is stated in the
# measured report: the sequence runs after systemd starts rather than inside the early
# initramfs, so what is proven here is the theme under a real plymouthd on a real kernel VT,
# not the first few seconds of a physical boot.
#
# Usage: MORI_BOOT_GUEST=/dev/shm/mori-boot-vm artwork/boot-vm-prepare.sh
#        (run as root; it needs to debootstrap, chroot and write /etc)
set -Eeuo pipefail

GUEST=${MORI_BOOT_GUEST:-/dev/shm/mori-boot-vm}
SUITE=${MORI_BOOT_SUITE:-trixie}
MIRROR=${MORI_BOOT_MIRROR:-http://deb.debian.org/debian}
REPO=$(cd "$(dirname "$0")/.." && pwd)

[ "$(id -u)" = 0 ] || { echo "run as root: it debootstraps and chroots" >&2; exit 1; }
command -v debootstrap > /dev/null || { echo "debootstrap is not installed" >&2; exit 1; }
[ -d "$REPO/plymouth/mori-bloom" ] || { echo "no theme in $REPO" >&2; exit 1; }

mkdir -p "$GUEST"
ROOT=$GUEST/rootfs

if [ ! -d "$ROOT/usr/lib/systemd" ]; then
    echo "==> debootstrap $SUITE into $ROOT"
    debootstrap --variant=minbase --arch=amd64 --components=main "$SUITE" "$ROOT" "$MIRROR" \
        > "$GUEST/debootstrap.log" 2>&1
fi

echo "==> the packages the boot stack needs"
cat > "$ROOT/etc/apt/sources.list" <<EOF
deb $MIRROR $SUITE main
EOF
chroot "$ROOT" apt-get -qq update
chroot "$ROOT" apt-get -qq install -y --no-install-recommends \
    plymouth plymouth-label udev kmod initramfs-tools fonts-dejavu-core fontconfig

echo "==> this repository's theme, as the package installs it"
rm -rf "$ROOT/usr/share/plymouth/themes/mori-bloom"
cp -a "$REPO/plymouth/mori-bloom" "$ROOT/usr/share/plymouth/themes/mori-bloom"

# The same two lines mori-plymouth-theme's postinst writes when DefaultTheme is still the
# distribution's own, from mori-packaging/debian/plymouth-theme/postinst.
chroot "$ROOT" python3 - <<'EOF'
import configparser
import os

path = "/etc/plymouth/plymouthd.conf"
os.makedirs("/etc/plymouth", exist_ok=True)
reader = configparser.ConfigParser()
if os.path.exists(path):
    reader.read(path)
section = "Daemon"
if not reader.has_section(section):
    reader.add_section(section)
if not reader.has_option(section, "Theme"):
    reader.set(section, "Theme", "mori-bloom")
reader.set(section, "ShowDelay", "0")
with open(path, "w") as handle:
    reader.write(handle)
EOF

echo "==> a serial console the harness can read"
echo mori-vm > "$ROOT/etc/hostname"
cat > "$ROOT/etc/systemd/system/serial-getty@ttyS0.service.d/mori-autologin.conf" <<'EOF'
# Local disposable VM only: the serial console logs root in so the harness can ask the
# guest what it is running. Not a shipped configuration.
[Service]
ExecStart=
ExecStart=/sbin/agetty --autologin root --keep-baud 115200,38400,9600 ttyS0 vt220
EOF

# The splash has to still be on the panel when the measurement window closes; a real boot
# would have taken it over by now. Masking these three is what keeps it up.
for unit in plymouth-quit.service plymouth-quit-wait.service plymouth-read-write.service; do
    ln -sf /dev/null "$ROOT/etc/systemd/system/$unit"
done

# Without dbus and logind this guest has no greeter, so systemd's own fallbacks put agetty on
# the virtual terminal plymouthd has just taken: getty-static.service does tty1 through tty6,
# and getty.target.wants/getty@tty1.service does tty1 by itself. getty@.service is ordered
# After=plymouth-start.service, not after the splash, and the unit that would have held it back
# - plymouth-quit.service - is masked above, so agetty arrives mid-intro and what the panel
# shows afterwards is a blinking text cursor over no splash at all. The prompts go; the serial
# console the harness reads stays, and none of this touches the theme.
rm -f "$ROOT/etc/systemd/system/getty.target.wants/getty@tty1.service"
ln -sf /dev/null "$ROOT/etc/systemd/system/getty-static.service"
ln -sf /dev/null "$ROOT/etc/systemd/system/getty@tty1.service"

# The guest's -vga std device is a Bochs DISPI card. Coldplugging it never produced a DRM
# card on this QEMU, so the module is asked for by name; without /dev/dri, Plymouth has no
# renderer and draws nothing at all.
cat > "$ROOT/etc/modules-load.d/mori-drm.conf" <<'EOF'
# Disposable 1.4 validation guest: -vga std is a Bochs DISPI device and Plymouth needs a
# DRM card, so ask for it at modules-load time.
bochs
drm
EOF

# There is no root device to name, because the filesystem is the initramfs.
cat > "$ROOT/etc/fstab" <<'EOF'
# Disposable 1.4 validation guest only. The filesystem is handed to the kernel as the
# initramfs, so there is no block device to name here.
EOF

# The kernel will not run an /init that is a symlink out of a cpio built this way, so the
# guest is handed a real file that reports what it found and then becomes systemd.
cat > "$GUEST/mori-init.c" <<'EOF'
/* Disposable 1.4 validation guest only. Prints what the root actually contains, then becomes
   systemd, so a boot that got nowhere says why. */
#include <dirent.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static void probe(const char *path)
{
    printf("mori-init: access(%s, X_OK) = %d (%s)\n", path, access(path, X_OK), strerror(errno));
}

int main(void)
{
    DIR *dir;
    struct dirent *entry;

    printf("mori-init: wrapper running as pid %d\n", (int)getpid());
    probe("/lib/systemd/systemd");
    probe("/usr/lib/systemd/systemd");
    probe("/bin/sh");
    dir = opendir("/");
    if (dir != NULL) {
        while ((entry = readdir(dir)) != NULL)
            printf("mori-init: /%s\n", entry->d_name);
        closedir(dir);
    }
    fflush(stdout);
    execl("/lib/systemd/systemd", "init", "--system", (char *)NULL);
    execl("/usr/lib/systemd/systemd", "init", "--system", (char *)NULL);
    printf("mori-init: exec systemd failed: %s\n", strerror(errno));
    return 1;
}
EOF
gcc -static -Os -o "$ROOT/init" "$GUEST/mori-init.c"
chmod 755 "$ROOT/init"

echo "==> the two units this guest needs and a real system does not"
# Both are guest-only scaffolding, and both are worth stating because each one changes what the
# measurement is a measurement of.
#
# mori-drm-node: in this guest udev never creates /dev/dri/card0 even though the kernel has
# exported the sysfs entry for it, so plymouthd finds no renderer and draws nothing. Creating the
# node the kernel already described is the smallest possible intervention, and it says so on the
# console. On a real Mori system udev makes the node and this unit has nothing to do.
#
# mori-probe: prints what the boot stack attached to, and can be told to ask two foreground
# daemons what they make of the machine. It runs after plymouth-start so the answers describe a
# boot that has already happened.
cat > "$ROOT/usr/local/bin/mori-drm-node.sh" <<'EOF'
#!/bin/sh
# Disposable 1.4 validation guest only. On a real system udev makes /dev/dri/card0; in this
# guest it does not, and plymouthd then has no renderer and draws nothing at all. Rather than
# let the measurement quietly become a measurement of nothing, create the node the kernel has
# already exported a sysfs entry for, and say that it happened.
exec >>/dev/kmsg 2>&1
if [ -e /dev/dri/card0 ] || [ ! -e /sys/class/drm/card0 ]; then
    echo "mori-drm-node: /dev/dri/card0 present=$( [ -e /dev/dri/card0 ] && echo yes || echo no) sysfs=$( [ -e /sys/class/drm/card0 ] && echo yes || echo no), nothing to do"
    exit 0
fi
major=$(cat /sys/class/drm/card0/dev | cut -d: -f1)
minor=$(cat /sys/class/drm/card0/dev | cut -d: -f2)
mkdir -p /dev/dri
mknod /dev/dri/card0 c "$major" "$minor"
chmod 600 /dev/dri/card0
echo "mori-drm-node: mknod /dev/dri/card0 c $major $minor"

EOF
chmod 755 "$ROOT/usr/local/bin/mori-drm-node.sh"
cat > "$ROOT/usr/lib/systemd/system/mori-drm-node.service" <<'EOF'
[Unit]
Description=Give Plymouth a DRM node (disposable validation guest only)
DefaultDependencies=no
After=systemd-udev-settle.service
Before=plymouth-start.service
Wants=systemd-udev-settle.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/bin/mori-drm-node.sh
EOF
cat > "$ROOT/usr/lib/systemd/system/mori-probe.service" <<'EOF'
[Unit]
Description=Mori 1.4 boot-stack probe (disposable validation guest only)
After=plymouth-start.service
Wants=plymouth-start.service

[Service]
Type=oneshot
TimeoutStartSec=240
ExecStart=/usr/local/bin/mori-probe.sh

[Install]
WantedBy=multi-user.target
EOF
mkdir -p "$ROOT/etc/systemd/system/multi-user.target.wants" \
         "$ROOT/etc/systemd/system/sysinit.target.wants" \
         "$ROOT/etc/systemd/system/plymouth-start.service.d"
ln -sf /lib/systemd/system/mori-drm-node.service \
    "$ROOT/etc/systemd/system/sysinit.target.wants/mori-drm-node.service"
ln -sf /lib/systemd/system/mori-probe.service \
    "$ROOT/etc/systemd/system/multi-user.target.wants/mori-probe.service"
cat > "$ROOT/etc/systemd/system/plymouth-start.service.d/mori-drm-node.conf" <<'EOF'
# Disposable 1.4 validation guest only: make sure the node exists before Plymouth looks for a
# renderer, whatever else is or is not in the transaction.
[Unit]
Wants=mori-drm-node.service
After=mori-drm-node.service
EOF

echo "==> a probe that says what the boot stack attached to"
cat > "$ROOT/usr/local/bin/mori-probe.sh" <<'EOF'
#!/bin/sh
# Disposable 1.4 validation guest only. Prints what the boot stack actually attached to,
# with UTC stamps the host can line its screendumps up against.
exec >>/dev/ttyS0 2>&1
echo "=== MORI PROBE ==="
date -u "+probe_utc %Y-%m-%dT%H:%M:%S.%N"
echo "uptime now: $(cut -d' ' -f1 /proc/uptime)"
echo "cmdline: $(cat /proc/cmdline)"
for unit in systemd-udevd systemd-modules-load plymouth-start systemd-vconsole-setup; do
    printf '%s: %s entered=%s\n' "$unit" "$(systemctl is-active $unit 2>&1)" "$(systemctl show -p ActiveEnterTimestamp --value $unit 2>&1)"
done
echo "plymouth pid: $(cat /run/plymouth/pid 2>&1)"
PID=$(cat /run/plymouth/pid 2>/dev/null)
echo "--- what plymouthd has open ---"
ls -l /proc/$PID/fd 2>&1 | grep -vE "socket|pipe|eventfd|null|anon_inode" | head -8
echo "--- drm ---"
ls /dev/dri/ 2>&1
ls /sys/class/drm/ 2>&1
cat /sys/class/drm/card*/enabled /sys/class/drm/card*/modes 2>&1
echo "--- vga pci ---"
for dev in /sys/bus/pci/devices/*; do
    cls=$(cat "$dev/class" 2>/dev/null)
    case "$cls" in 0x0300*|0x0380*) echo "$dev class=$cls device=$(cat $dev/device) vendor=$(cat $dev/vendor) modalias=$(cat $dev/modalias)";; esac
done
echo "--- modules ---"
lsmod 2>&1 | head -12
dmesg | grep -iE "bochs|\[drm|fb0|vgaarb: switched" 2>&1 | head -12
echo "--- /dev mount ---"
findmnt -n -o TARGET,SOURCE,FSTYPE /dev 2>&1
grep -m1 -a ' /dev ' /proc/1/mountinfo 2>&1
systemd-detect-virt 2>&1
systemctl status mori-drm-node --no-pager -n4 2>&1 | head -12
echo "--- nodes ---"
ls -l /dev/dri/ 2>&1
dmesg | grep -aiE "bochs|\\[drm|devtmpfs|mori-drm-node" 2>&1 | head -14
echo "--- udev ---"
udevadm info -q all -n /sys/class/drm/card0 2>&1 | head -10
echo "--- theme in use ---"
cat /etc/plymouth/plymouthd.conf
echo "default theme: $(plymouth-set-default-theme 2>&1)"
echo "--- journal ---"
journalctl -b --no-pager -u plymouth-start -u systemd-modules-load 2>&1 | tail -20
# There is no `plymouth status` in 24.004.60 - the client prints its own usage. `--ping` says
# the daemon is there and `--has-active-vt` says it took the panel, which together are the two
# answers this measurement turns on. `--details` is deliberately NOT run: it is a command that
# tells the daemon to show the detailed splash, so asking it would tear down the very thing the
# capture is recording.
echo "--- plymouth says ---"
plymouth --ping 2>&1
echo "ping exit: $?"
plymouth --has-active-vt 2>&1
echo "has-active-vt exit: $?"
cat /sys/class/drm/card0/device/boot_vga 2>&1
echo "--- how Plymouth finds the card ---"
echo "  /proc/fb: $(cat /proc/fb 2>&1)"
ls -l /dev/fb0 2>&1
echo "  /sys/dev: $(ls /sys/dev 2>&1 | tr '\n' ' ')"
ls -l /sys/dev/framebuffer/ 2>&1
ls -l /sys/dev/graphics/ 2>&1
readlink -f /sys/dev/graphics/29:0 2>&1
readlink -f /sys/dev/graphics/29:0/subsystem/dev 2>&1
ls -l /sys/class/graphics/ 2>&1
# The experiment is only run when /run/mori-experiment exists, because it kills the boot-time
# daemon and with it any splash the panel might be showing. Runs that want the splash on the
# panel leave the file absent; runs that want the daemon traces touch it.
echo "--- the experiment: two foreground daemons, traced to files, read off the panel ---"
if [ ! -e /run/mori-experiment ]; then
    echo "experiment skipped: /run/mori-experiment absent"
    echo "=== END PROBE ==="
    exit 0
fi
# The boot-time daemon drew nothing: its fds were /dev/tty1, /dev/ptmx, /dev/kmsg and
# /dev/ttyS0 - the text plugin's, not a DRM renderer's. Ask two daemons, in the foreground, what
# they make of this machine, one plain and one with --graphical-boot, and read their traces off
# the panel, because the serial console stops carrying this script's output the moment the
# boot-time daemon is killed and the panel is the one thing this harness always records.
# No `plymouth quit` anywhere: against a daemon in text mode it never returns.
{
    echo "=== MORI EXPERIMENT ==="
    echo "experiment_utc $(date -u +%Y-%m-%dT%H:%M:%S) uptime $(awk '{print $1}' /proc/uptime)"
    echo "active consoles: $(cat /sys/class/tty/console/active 2>&1)"
    pkill -9 -x plymouthd
    rm -f /run/plymouth/pid
    sleep 2
    timeout -k 2 14 plymouthd --debug --no-daemon --debug-file=/run/mori-a.log --tty=/dev/tty1
    echo "A exited $?"
    clear
    echo "=== TRACE A head ==="
    head -38 /run/mori-a.log | sed -E 's/^[0-9:.]+[[:space:]]+//; s#\.\./src/[a-z/-]*/##'
    sleep 6
    rm -f /run/plymouth/pid
    timeout -k 2 18 plymouthd --debug --no-daemon --graphical-boot --debug-file=/run/mori-b.log --tty=/dev/tty1 &
    BPID=$!
    sleep 5
    ls -l /proc/$BPID/fd > /run/mori-b-fds.txt 2>&1
    sleep 14
    clear
    echo "=== TRACE B head ==="
    head -38 /run/mori-b.log | sed -E 's/^[0-9:.]+[[:space:]]+//; s#\.\./src/[a-z/-]*/##'
    sleep 6
    clear
    echo "=== TRACE B tail and fds ==="
    tail -16 /run/mori-b.log | sed -E 's/^[0-9:.]+[[:space:]]+//; s#\.\./src/[a-z/-]*/##'
    head -8 /run/mori-b-fds.txt
    sleep 6
    echo "=== END EXPERIMENT ==="
} >/dev/console 2>&1
echo "=== END PROBE ==="
exit 0
EOF
chmod 755 "$ROOT/usr/local/bin/mori-probe.sh"

echo "==> the packaging hook, which is the part that ships"
# This is the real test of mori-packaging/debian/plymouth-theme/hooks/plymouth: the theme has
# to end up inside a Debian-generated initramfs, or a boot before pivot_root draws nothing.
chroot "$ROOT" update-initramfs -u
chroot "$ROOT" lsinitramfs /boot/initrd.img-* 2>/dev/null | grep -E "mori-bloom|label-pango" \
    | tee "$GUEST/initramfs-theme.txt"
grep -q "mori-bloom/mori-bloom.script" "$GUEST/initramfs-theme.txt" \
    || { echo "the hook did not put the theme in the initramfs" >&2; exit 1; }

echo "==> the guest as an initramfs"
# Directory before contents, because the kernel's cpio reader does not create a parent it has
# not seen: with -depth this unpacks a /usr with nothing under it and /init is not found.
rm -f "$GUEST/initrd.cpio.gz"
( cd "$ROOT" && find . -xdev -print0 | cpio --null -o -H newc -R 0:0 2>/dev/null | gzip -4 ) \
    > "$GUEST/initrd.cpio.gz.new"
KERNEL_FILE=$(ls "$ROOT"/boot/vmlinuz-* | head -1)
[ -r "$KERNEL_FILE" ] || { echo "no kernel in $ROOT/boot" >&2; exit 1; }
cp "$KERNEL_FILE" "$GUEST/vmlinuz"
mv "$GUEST/initrd.cpio.gz.new" "$GUEST/initrd.cpio.gz"
chroot "$ROOT" apt-get -qq clean

echo "built: $GUEST/initrd.cpio.gz ($(stat -c %s "$GUEST/initrd.cpio.gz") bytes) and $GUEST/vmlinuz"
echo "next:  MORI_BOOT_INITRD=$GUEST/initrd.cpio.gz MORI_BOOT_KERNEL=$GUEST/vmlinuz \\"
echo "           artwork/ci-boot-sequence.sh /tmp/mori-boot-frames"
