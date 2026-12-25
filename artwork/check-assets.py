#!/usr/bin/env python3
"""Checks the Mori Bloom assets without booting anything.

Four things can rot here without anyone noticing: a rendered bitmap can be
committed at the wrong size, a theme file can name an image that is not in the
package, the colours can drift away from the palette in docs/IDENTITY.md, and a
bitmap can sit in a theme directory that the specification has never heard of.
None of that needs a display - Plymouth needs a kernel-owned virtual terminal,
which a container does not have, so what CI can say has to be said from the
files themselves.

Run from the repository root:  python3 artwork/check-assets.py
It prints every problem it finds and exits non-zero if there was one.
"""

import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLY = os.path.join(ROOT, "plymouth", "mori-bloom")
GRUB = os.path.join(ROOT, "grub", "themes", "mori")

# docs/IDENTITY.md section 3, as sizes on disk. A splash composites at device
# pixels, so Plymouth art is rendered at 2x a logical mark; GRUB art is at the
# panel size it is drawn into.
SIZES = {
    "plymouth/mori-bloom/logo.png": (576, 576),
    "plymouth/mori-bloom/box.png": (720, 168),
    "plymouth/mori-bloom/entry.png": (640, 64),
    "plymouth/mori-bloom/bullet.png": (32, 32),
    "plymouth/mori-bloom/lock.png": (56, 56),
    "plymouth/mori-bloom/progress_box.png": (960, 12),
    "plymouth/mori-bloom/progress_bar.png": (960, 12),
    "plymouth/mori-bloom/watermark.png": (256, 256),
    "grub/themes/mori/background.png": (1920, 1080),
    "grub/themes/mori/frame.png": (1200, 480),
    "grub/themes/mori/selection.png": (1120, 76),
    "grub/themes/mori/booticon.png": (48, 48),
}

# The Bloom palette, from section 2 of docs/IDENTITY.md.
PALETTE = {
    "#9FB79A", "#6F8A6C", "#4F8B86", "#2F5B58",
    "#FFF3E2", "#CFC7E6", "#16211F", "#22302D",
    "#1C2826", "#101817",
}

problems = []


def fail(message):
    problems.append(message)


def png_size(path):
    """Width and height from a PNG's IHDR, without an image library."""
    with open(path, "rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if header[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", header[16:24])


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def check_sizes():
    for relative, expected in sorted(SIZES.items()):
        path = os.path.join(ROOT, relative)
        if not os.path.isfile(path):
            fail(f"missing asset: {relative}")
            continue
        actual = png_size(path)
        if actual is None:
            fail(f"{relative}: not a readable PNG")
        elif tuple(actual) != expected:
            fail(f"{relative}: {actual[0]}x{actual[1]}, the specification says "
                 f"{expected[0]}x{expected[1]}")
        elif os.path.getsize(path) == 0:
            fail(f"{relative}: empty file")


def check_strays():
    """No bitmap may sit in a theme directory unaccounted for.

    Sizes and references are both checked against SIZES, so a leftover PNG that
    nothing names - a rename half done, a file from the reference theme - would
    pass every other check here while still being installed by the package and
    counted in its size.
    """
    for directory in (PLY, GRUB):
        where = os.path.relpath(directory, ROOT)
        for entry in sorted(os.listdir(directory)):
            if entry.lower().endswith(".png") and f"{where}/{entry}" not in SIZES:
                fail(f"{where}/{entry}: no size in SIZES, so the specification "
                     "does not know about this bitmap - add it or delete it")


def check_plymouth_references():
    """Every image the theme names must be in the theme directory.

    A script theme is selected by the name of its directory - that is what
    `plymouth-set-default-theme --list` prints and what the .plymouth file is
    called after - while its `Name=` key is the human-readable label Plymouth
    shows in a menu, so the two are checked differently on purpose.
    """
    name = os.path.basename(PLY)
    plymouth = os.path.join(PLY, name + ".plymouth")
    script = os.path.join(PLY, name + ".script")
    if not os.path.isfile(plymouth):
        fail(f"plymouth/mori-bloom/{name}.plymouth is missing: Plymouth takes "
             "the theme name from the file and directory name")
        return
    if not os.path.isfile(script):
        fail(f"the theme's script {name}.script is missing")
        return

    definition = read(plymouth)
    match = re.search(r"^\s*Name\s*=\s*(\S.*?)\s*$", definition, re.M)
    if not match:
        fail("mori-bloom.plymouth declares no Name= label for Plymouth's menu")
    if "ModuleName=script" not in definition.replace(" ", ""):
        fail("mori-bloom.plymouth is not a ModuleName=script theme, but the "
             "artwork here is drawn for the script plugin")

    # ImageDir and ScriptFile are installed paths; their last component has to
    # be this directory and this script, or the package installs them elsewhere.
    for key, expected in (("ImageDir", f"/usr/share/plymouth/themes/{name}"),
                          ("ScriptFile", f"/usr/share/plymouth/themes/{name}/{name}.script")):
        found = re.search(rf"^\s*{key}\s*=\s*(\S+)", definition, re.M)
        if not found:
            fail(f"mori-bloom.plymouth has no {key}=")
        elif found.group(1).rstrip("/") != expected:
            fail(f"{key}={found.group(1)}, expected {expected}")

    named = set(re.findall(r'Image\(\s*"([^"]+\.png)"\s*\)', read(script)))
    named |= set(re.findall(r"^\s*File\s*=\s*(.+\.png)\s*$", definition, re.M))
    if not named:
        fail("no image is referenced by the theme, which is not what a Mori "
             "splash looks like")
    for image in sorted(named):
        if not os.path.isfile(os.path.join(PLY, os.path.basename(image))):
            fail(f"theme references {image}, which is not in plymouth/mori-bloom/")


def check_grub_references():
    """GRUB resolves theme.txt image paths against the theme directory."""
    theme = os.path.join(GRUB, "theme.txt")
    if not os.path.isfile(theme):
        fail("grub/themes/mori/theme.txt is missing")
        return
    # Any `key = "something.png"`: desktop-image, item-icon,
    # item-highlight-image, the button images, and `frame` inside a box.
    named = set(re.findall(r'^\s*[-\w]+\s*=\s*"([^"]+\.png)"', read(theme), re.M))
    if not named:
        fail("theme.txt names no .png, which is not what a GRUB theme looks like")
    for name in sorted(named):
        if not os.path.isfile(os.path.join(GRUB, name)):
            fail(f"theme.txt refers to {name}, which is not in grub/themes/mori/")


def check_palette():
    """Artwork may only use the colours the specification names."""
    artwork = [os.path.join("artwork", "svg", n) for n in sorted(os.listdir(os.path.join(HERE, "svg")))]
    artwork += [os.path.relpath(os.path.join(PLY, n), ROOT)
                for n in ("mori-bloom.plymouth", "mori-bloom.script")]
    for relative in artwork:
        for colour in set(re.findall(r"#[0-9A-Fa-f]{6}\b", read(os.path.join(ROOT, relative)))):
            if colour.upper() not in PALETTE and colour.upper() != "#FFFFFF":
                fail(f"{relative}: {colour} is not in the palette in docs/IDENTITY.md")


if __name__ == "__main__":
    if not os.path.isdir(PLY):
        print("Run this from a checkout of the repository root.", file=sys.stderr)
        sys.exit(2)
    check_sizes()
    check_strays()
    check_plymouth_references()
    check_grub_references()
    check_palette()
    for problem in problems:
        print(f"FAIL {problem}", file=sys.stderr)
    if problems:
        sys.exit(1)
    print(f"ok: {len(SIZES)} bitmaps at their specified sizes, "
          "theme and GRUB references resolve, palette matches the specification")
