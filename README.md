# Mori Boot Theme

The Mori OS boot artwork: the Plymouth boot splash and the GRUB boot menu theme.

This is where the system first says Mori. It is the one place the Mori Bloom
symbol appears in full colour — everywhere else on the desktop it is a
monochrome mark — so the two files that matter most here are the flower and the
dark field it sits on.

Nothing in this repository came from `cutefishos/plymouth-theme`. That repository
carries no licence text, so its artwork cannot be moved here; see
`mori-packaging/debian/plymouth-theme/MISSING.md` in the history for the
analysis. Every image in `plymouth/` and `grub/` is rendered by `artwork/render.py`
from the Mori Bloom masters, which since 1.4 live in
[mori-toolkit](https://github.com/Morii-OS/mori-toolkit) at `data/brand` and are
installed to `/usr/share/mori/brand` - the same eleven files the menu bar, the About
page and the login screen draw. This repository holds no copy of the mark, which is
the thing that had gone wrong: its own flower had drifted from the reference the
developer approved, and nothing was checking.

## What is in here

| Path | Becomes |
|---|---|
| `artwork/brand.py` | the one place this repository resolves the masters, mirroring the toolkit's C++ resolver |
| `artwork/render.py` | the PNGs Plymouth and GRUB load |
| `artwork/fastfetch-logo.py` | the terminal banner shipped in the ISO |
| `artwork/check-plymouth-script.py` | a static check of the theme script |
| `artwork/check-assets.py` | sizes, references and palette of everything committed |
| `artwork/check-boot-sequence.py` | the 4.6 s and the empty field, read out of the theme script without booting |
| `artwork/boot-frames.py` | the 4.6 s, measured off a real panel from a captured boot |
| `artwork/boot-frames-selftest.py` | eleven synthetic panels, so the panel checker is itself tested |
| `artwork/ci-boot-sequence.sh`, `artwork/boot-vm-prepare.sh` | the guest that produces a panel to measure |
| `artwork/ci-brand.sh` | the masters resolve, and are the identity they claim to be |
| `plymouth/mori-bloom/` | `/usr/share/plymouth/themes/mori-bloom` |
| `grub/themes/mori/` | `/usr/share/grub/themes/mori` |

The splash itself is specified in section 3 of `docs/IDENTITY.md` and what was measured on
a real panel, in this guest and with what caveats, is recorded in `docs/BOOT.md`.

## Building it

The rendered PNGs are committed, so a build needs nothing beyond the files. To
regenerate them after changing the palette or the geometry, point at the masters:

```console
$ apt-get install librsvg2-bin imagemagick        # or rpm -y install librsvg2-tools
$ git clone https://github.com/Morii-OS/mori-toolkit ../mori-toolkit
$ export MORI_BRAND_DIR=$PWD/../mori-toolkit/data/brand
$ python3 artwork/render.py
$ python3 artwork/check-plymouth-script.py plymouth/mori-bloom/mori-bloom.script
$ python3 artwork/check-assets.py
```

`brand.py` exits rather than inventing a mark when it cannot find the masters;
`check-plymouth-script.py` fails if the theme script calls a method Plymouth
does not have or defines a function after the line that uses it, and
`check-assets.py` fails if a committed bitmap is not the size `docs/IDENTITY.md`
gives it, if the theme or `theme.txt` names an image that is not beside it, if a
bitmap sits in a theme directory that the specification does not list, or if
artwork uses a colour the specification does not name.

## In CI

`.github/workflows/build.yml` runs every check above on every push, in a
`debian:trixie` container, by calling the scripts above by path - the same
commands, in the same order, as the list here. A first step asserts that every
script the workflow invokes that way is committed executable with an interpreter
line, because a step that dies with exit 126 says nothing about the artwork.

It checks the masters it is handed - that they resolve, that every file
`render.py` and `fastfetch-logo.py` names is there, that the geometry record carries
the numbers the renderer reads, that each master is inked the way its name promises,
and that `artwork/brand.py` still searches the same directories as the toolkit's
resolver. It does **not** compare the PNGs byte for byte, because rsvg's output moves
with the librsvg release and a check that fails on every Debian point update is a
check someone deletes. The banner is regenerated twice and required to match itself. Neither comparison uses `git diff`: the container has no git when
`actions/checkout` runs, so it delivers a tarball with no `.git`, and the checks
compare the files themselves.

A second job builds `mori-plymouth-theme` from `mori-packaging` and uploads the
`.deb`. It is dispatch-only, with the packaging ref as an input, because the
packaging for this theme is still in
[mori-packaging#3](https://github.com/Morii-OS/mori-packaging/pull/3): on every
push it would be red for a reason that has nothing to do with this repository.

## Packaging

The Debian packaging lives in `mori-packaging`, in `debian/plymouth-theme/`. The
project name there stays `plymouth-theme` because that is the key `versions` and
the CI use; the repository is `mori-boot-theme` and the package it builds is
`mori-plymouth-theme`.

## Trying the splash without rebooting

Plymouth only loads a theme script against a pixel display, and a pixel display
needs a virtual terminal the kernel handed it, so this cannot be done in a
container. On a machine that owns its console:

```console
$ sudo apt install ./mori-plymouth-theme_1.0-1_amd64.deb
$ sudo plymouth-set-default-theme -R mori-bloom
$ sudo update-initramfs -u
$ sudo plymouthd --no-daemon --tty=/dev/tty3 &   # on a spare VT
$ sudo plymouth show-splash
```

The real test is a boot, and a boot is a physical-machine or VM check.

## Licence

GPL-3.0-or-later, see `LICENSE`. The Mori Bloom masters this repository renders from
are Mori OS's own, generated from the reference sheet the developer supplied, and live
in mori-toolkit; the bitmaps here are derived from them.

## Status and contributing

**Status.** Mori CI checks on every push that the committed bitmaps are what these source files render from mori-toolkit's masters, at the sizes the specification gives. Mori publishes no download yet - no APT repository, no signing key of its own, no ISO to install from - so the way to use it is to build it from source.

**Contributing.** [How to send a change](https://github.com/Morii-OS/.github/blob/main/CONTRIBUTING.md) - [build guide](https://github.com/Morii-OS/mori-os/blob/main/docs/building.md) - [where to ask](https://github.com/Morii-OS/.github/blob/main/SUPPORT.md)
