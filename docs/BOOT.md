# The boot splash, from the file to the panel

The specification is section 3 of [IDENTITY.md](IDENTITY.md): four and a half seconds, pure
black, the Mori Bloom alone in the middle of the panel and nothing else — no progress bar, no
percentage, no second indicator — ending on the approved artwork at full strength. This document
is about the rest: how a Plymouth theme reaches a screen during a boot nobody is watching, and how
Mori knows it did.

## 1. What is on the panel

| Seconds | What the panel shows |
|---|---|
| 0.00–0.30 | `#000000`, nothing drawn |
| 0.30–2.90 | the mark's opacity rising on a smoothstep, 0 → 1 |
| 2.90–4.00 | exactly the approved mark, unmoving |
| 4.00 onward | the same frame, until Plymouth quits |

Nothing about the mark moves. The animation is one number — the opacity of `logo.png` — so the
frame the sequence ends on is the shipped artwork rather than a transformation of it, and the
final frame is the logo at 1:1, upright, at full strength, on any panel that can hold it.

Plymouth gives a script no clock, so the sequence counts refreshes (15 black, 130 rising, 55
held) and Plymouth drives refresh at a nominal 50 a second. How many wall-clock seconds that
comes to is a property of the renderer, and is measured, not assumed — see §5.

## 2. How the theme reaches a boot

Five things have to be true at once, and the reason this section exists is that four of them
are in different repositories:

1. **The theme is installed.** `plymouth/mori-bloom/` is copied to
   `/usr/share/plymouth/themes/mori-bloom/` by the `mori-plymouth-theme` package
   (`mori-packaging`, `debian/plymouth-theme/`), together with the `mori-bloom.plymouth`
   descriptor that names the script, the master `logo.png` and the label-pango plugin.
2. **It is the default theme.** The package's postinst sets `DefaultTheme=mori-bloom` in
   `/etc/plymouth/plymouthd.conf` only when no theme was chosen already, so a user who picked
   another one keeps it.
3. **It is inside the initramfs.** The packaging hook
   `debian/plymouth-theme/hooks/plymouth` runs on `update-initramfs`, so the theme is available
   before the root filesystem exists. Without this the first seconds of a real boot draw
   nothing, and the splash only appears after `pivot_root`.
4. **The kernel arguments let it.** `debian/plymouth-theme/50-mori-boot-theme.cfg` installs
   `loglevel=3 splash plymouth.force-scale=1` through `kernel-install`, and the ISO build passes
   `quiet splash`. `splash` is what makes Plymouth the default splash rather than the detailed
   one; `plymouth.force-scale=1` fixes the mark's size against the panel rather than the
   distribution default.
5. **Something asks for the splash.** `plymouth-start.service` runs
   `plymouthd --mode=boot --pid-file=/run/plymouth/pid --attach-to-session` and then, in
   `ExecStartPost`, `plymouth show-splash`. That client call is what sets the virtual terminal
   to graphics mode and loads the theme; a daemon started without it sits there with a renderer
   and no splash.

The sequence ends on the mark and stays there. A passphrase prompt, a message, the root being
mounted or a quit all park it on its final frame instead of interrupting it, and dim the mark to
0.45 so a prompt below it is legible.

Nothing else reaches the panel. Until 1.4.1 the theme registered `SetBootProgressFunction` and
drew a hairline under the mark once the intro was over and Plymouth reported a boot fraction; that
bar, its track and the two rasters they were drawn from are gone, the theme no longer registers the
function, and `check-boot-sequence.py` fails the theme if either the call or a `progress*` raster
comes back. The mark is the whole picture, and a bar would say the splash knows how far the boot
has got, which it does not.

## 3. Checked without booting

Four checkers run in CI on every push, and none of them needs a panel:

- `artwork/check-boot-sequence.py` reads `mori-bloom.script` and holds it to the table above:
  the field set twice and flat, the timeline summing to 200 refreshes, nothing but opacity
  changing between frames, the ending assigned from the shipped master, and every one of
  prompt / message / root-mounted / quit reaching that same frame.
- `artwork/check-plymouth-script.py` parses the script against the function list Plymouth 24.004
  actually exports, so a call to a function this Plymouth does not have fails here rather than
  during a boot.
- `artwork/check-assets.py` checks the bitmaps: dimensions, that every pixel of `logo.png` is
  grey, that the mark's ink extent is what the placement rule assumes, and that no artwork
  carries a colour the identity forbids. It reads PNGs through `artwork/pngio.py`, standard
  library only.
- `artwork/ci-brand.sh` checks the theme's mark against the identity set in `mori-toolkit`, so
  the boot logo and the desktop logo are the same drawing.

These prove what the files say. They cannot prove the renderer obeyed them.

## 4. Checked on a panel

A splash is a thing on a screen, so the claim is finally measured on a screen:

- `artwork/boot-vm-prepare.sh` builds a disposable Debian 13 (trixie, amd64) guest holding
  Plymouth, systemd, udev and the kernel, installs this theme as its default, and hands the
  whole filesystem to the kernel as the initramfs. It adds two units that exist only in this
  guest and are documented there: `mori-drm-node`, because in this guest udev never creates
  `/dev/dri/card0` even though the kernel exported it, and `mori-probe`, which prints what the
  boot stack attached to.
- `artwork/ci-boot-sequence.sh` boots that guest under QEMU with a plain VGA panel, dumps the
  panel as fast as the monitor answers, keeps only the frames that changed, and stamps each one
  with its time from the start of the capture. Nothing is composited, simulated or drawn by
  this harness: it records a screen.
- `artwork/boot-frames.py` reads the capture and returns six verdicts — FIELD, GEOMETRY, RISE,
  SEQUENCE, TIMING, MASTER (with SHAPE reported alongside MASTER). Frames are grouped by the
  mode the guest reported, because a capture spans a whole boot and contains the firmware's
  640x480 and the kernel's 720x400 text console; only the group the mark was drawn in is judged.
- `artwork/boot-frames-selftest.py` feeds `boot-frames.py` eleven synthetic panels — the
  sequence as specified, and ten each broken in exactly one way — and fails if the checker
  disagrees with the panel it was given. This is what makes the capture trustworthy in the runs
  CI cannot make: a checker that always says ok is worse than no checker, because it is what a
  claim rests on.
- `artwork/ci-boot-sequence.sh` runs in CI too, and skips cleanly where there is no QEMU guest to
  boot.

## 5. The measured run

Recorded 2026-12-30 in a disposable sandbox, on a machine that is not the developer's laptop.

The guest: Debian 13 trixie amd64, 157 packages, Plymouth 24.004.60-5, kernel
6.12.117+deb13-amd64, `systemd-detect-virt` = qemu. The host: QEMU 6.2.0 without `/dev/kvm`, so
every instruction was interpreted (TCG), `-machine q35 -m 2560 -smp 2 -vga std`, whose guest
driver is bochs-drm. Kernel arguments:
`console=ttyS0,115200 console=tty0 loglevel=3 quiet splash plymouth.ignore-serial-consoles
plymouth.force-scale=1 video=1400x1050 vt.global_cursor_default=0`. Two captures were taken,
4197 panel dumps over 110.03 s (92 of which differed) and 4060 over 110.02 s (94 differed), and
they are reported side by side below: the artwork came out identical and the refresh rate did not,
which is exactly what a theme that counts refreshes predicts.

`plymouth.ignore-serial-consoles` is there because of the harness, not because of the product.
The first eleven runs drew nothing at all, and the guest's own trace said why:
`/sys/class/tty/console/active` reads `ttyS0 tty0`, because this harness needs a serial console
to read the guest's logs, and Plymouth's device manager — `create_devices_from_terminals()` in
`src/libply-splash-core/ply-device-manager.c` — returns as soon as it has found serial consoles,
before it ever looks at DRM. The daemon therefore built a text display for `/dev/tty1` and no
renderer, and a text display cannot draw a PNG. The traces confirm both halves: the plain daemon
logged only "adding text display for terminal /dev/tty1", while the same daemon told to ignore
serial consoles logged "found DRM device /dev/dri/card0", "drm driver: bochs-drm", "Found user
set mode 1400x1050 at index 5", "Creating 1400x1050 renderer head", "Adding displays for 1 heads".
A real Mori boot has no serial console on the command line, so it takes the second path without
being told to.

With that, the panel measured as follows.

| Verdict | capture 1 | capture 2 |
|---|---|---|
| FIELD | ok — in all 72 sequence frames every pixel outside the mark was `#000000` | ok — same, in 73 frames |
| RISE | ok — ink rose monotonically to the settled frame, which then held 1.31 s | ok — same, held 1.32 s |
| SEQUENCE | first ink t=41.13 s, complete t=45.21 s, held to t=46.52 s | first ink t=40.50 s, complete t=44.23 s, held to t=45.55 s |
| TIMING | the theme's own curve fitted: 29.0 refreshes/s, residual 2.8% of peak | 33.0 refreshes/s, residual 3.8% of peak |
| GEOMETRY | ok — lit ink 464,115 472x508; the rule and the artwork's own extent give 464,115 472x508 | ok — identical |
| MASTER | ok — the artwork times one number, 0.9868, and after that 0 of 331776 pixels differ by more than ±1 | ok — identical factor, identical residual |
| SHAPE | +0.05 degrees off the master's upright; a mirror would read −3.008 rad against +3.011 | identical phases |

The guest's own probe corroborated the panel rather than merely describing it: `plymouth --ping`
and `plymouth --has-active-vt` both exited 0, `default theme: mori-bloom`, `/proc/fb` was
`0 bochs-drmdrmfb`, and the daemon's open files included the DRM card rather than only a tty.

Three things in those numbers deserve to be read carefully rather than admired.

**The four seconds ran to 6.9 and 6.1.** (These are the 1.4.0 splash's numbers, taken while the mark was 576 px and the sequence 4.00 s; the 1.4.1 splash is 192 px and 4.60 s and is measured again below.) The theme counts refreshes and this emulated renderer
managed 29 and 33 of them a second instead of 50, so the sequence was stretched 1.5–1.7×, and the
wall-clock rise came out at 4.08 s and 3.73 s against the 2.60 s the theme asks for. That is the
renderer, not the theme: on a panel that refreshes at Plymouth's nominal rate the same 200
refreshes are 4.00 s. It is reported rather than hidden because it is the one number in this
document that is not a property of Mori's artwork, and because a claim of "four seconds" that
was never measured is worth nothing.

**The mark came out 0.9868 times as bright as the file says.** Raw against `logo.png`, 302802 of
331776 pixels differ, by at most 3 of 255, and the difference is proportional to brightness:
43→42, 128→126, 248→245. Fitting one multiplier leaves every pixel correct to ±1, which is
rounding. So the panel is this artwork through the DRM renderer's colour path — not resampled,
not recoloured, not dimmed to the 0.45 a prompt leaves behind. The theme cannot influence it:
it hands Plymouth the shipped file unchanged, and `logo.png` carries no gAMA, iCCP or sRGB chunk
that a loader could act on. Both the raw difference and the fitted factor are printed by
`boot-frames.py`, because the honest version of "exactly the approved logo" is "the approved
logo times the renderer's own 0.987, uniform over the mark".

**Monochrome is measured, not asserted.** The widest gap between two channels of any one pixel of
the settled mark was 0. This is the check that would fail if the mark ever picked up a tint from
a background, a blend mode or a resampling filter.

## 6. What this does not prove

- It is not the developer's hardware. Everything above was measured in a QEMU guest without KVM,
  inside a sandbox, on AMD64. Nothing here has been seen on a physical machine, and physical
  acceptance is the developer's own decision.
- The guest's root *is* the initramfs, so the sequence runs after systemd has started rather than
  in the early seconds of a real boot. What is proven is this theme under a real `plymouthd` on
  a real kernel VT with a real DRM renderer. That the theme also reaches the *early* boot is a
  separate claim, checked separately: `update-initramfs -u` inside the guest and then
  `lsinitramfs` on the result lists `usr/share/plymouth/themes/mori-bloom/mori-bloom.script`,
  `logo.png` and the nine files beside it, together with `renderers/drm.so`,
  `renderers/frame-buffer.so` and `label-pango.so` - which is what the packaging hook in
  `mori-packaging` exists for. That listing is not this capture, and neither one shows the other.
- The guest's packages were not signature-checked while building it, because the sandbox has no
  debian-archive-keyring. For a throwaway measurement input that was accepted; it is not
  acceptable for anything a user runs.
- `mori-drm-node` creates `/dev/dri/card0` in this guest because udev failed to. That is
  scaffolding around a sandbox limitation and it is stated in the guest, in the unit file, and
  here. On real hardware the node comes from udev and the unit does nothing.
- The panel was read through QEMU's screendump. That is the same path a person's eyes would use
  on this emulated display, but it is not a photograph of a physical panel, and a physical panel
  could add its own path — which is what the 0.9868 above is a reminder of.
