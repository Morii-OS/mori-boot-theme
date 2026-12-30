#!/usr/bin/env python3
"""Checks the Mori Bloom assets without booting anything.

Five things can rot here without anyone noticing: a rendered bitmap can be
committed at the wrong size, a theme file can name an image that is not in the
package, the colours can drift away from the palette in docs/IDENTITY.md, and a
bitmap can sit in a theme directory that the specification has never heard of.
None of that needs a display - Plymouth needs a kernel-owned virtual terminal,
which a container does not have, so what CI can say has to be said from the
files themselves. The vector masters are not among those files any more: since 1.4
mori-toolkit owns the identity, and the fifth thing checked here is that the
masters this repository renders from are still the monochrome mark the identity is.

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

sys.path.insert(0, HERE)
import brand  # noqa: E402  - the same resolver render.py uses, for the masters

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
    # The boot splash's field, and the one ground that is allowed to be it. Section 3 of
    # docs/IDENTITY.md keeps every other surface above #101817.
    "#000000",
}

# The chrome tones, also named in section 2: hairlines, a plate, a track, GRUB's
# text. They are not brand colours and must not be used as such; they are listed
# rather than allowed silently because a colour that ships in artwork and appears
# in no list is a colour no reviewer can account for.
DERIVED = {
    "#31423E",  # the password plate's hairline
    "#3A4E49",  # the entry field's hairline
    "#2A3A37",  # the progress track
    "#141D1B",  # the GRUB frame's ground
    "#2F403C",  # the GRUB frame's hairline
    "#C9D6CB",  # GRUB message, item and entry text
    "#E8EFE7",  # GRUB's brighter entry text
}

# The two inks a master may draw with. The mark is monochrome on purpose, so a
# master picking up a third colour means someone has started redesigning it here.
INKS = {"#FFFFFF", "#000000"}

# Text files in this repository that carry colour into shipped artwork.
ART_FILES = (
    "plymouth/mori-bloom/mori-bloom.plymouth",
    "plymouth/mori-bloom/mori-bloom.script",
    "grub/themes/mori/theme.txt",
    "artwork/render.py",
    "artwork/fastfetch-logo.py",
)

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


def png_pixels(path):
    """[(r, g, b, a), ...] for an 8-bit non-interlaced RGBA/RGB/grey PNG.

    stdlib only, on purpose: the CI container has librsvg, ImageMagick and python3, and
    no imaging library a check can be written against. Sizes alone were not enough - the
    mark that shipped invisible through the whole of 1.4 was the right size, in the right
    file, referenced by the right name, and black.
    """
    import zlib

    with open(path, "rb") as handle:
        data = handle.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos, chunks, palette, interlace, depth, colour = 8, b"", None, 8, None, None
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, colour, compression, filtering, interlace = \
                struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"IDAT":
            chunks += body
        elif kind == b"IEND":
            break
        pos += 12 + length
    if depth != 8 or interlace != 0 or colour not in (0, 2, 3, 4, 6):
        return None
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    raw = zlib.decompress(chunks)
    stride = width * channels
    previous = bytearray(stride)
    out = []
    at = 0
    for _ in range(height):
        kind = raw[at]
        at += 1
        line = bytearray(raw[at:at + stride])
        at += stride
        for index in range(stride):
            left = line[index - channels] if index >= channels else 0
            up = previous[index]
            upper_left = previous[index - channels] if index >= channels else 0
            if kind == 1:
                line[index] = (line[index] + left) & 0xFF
            elif kind == 2:
                line[index] = (line[index] + up) & 0xFF
            elif kind == 3:
                line[index] = (line[index] + ((left + up) >> 1)) & 0xFF
            elif kind == 4:
                p_ = left + up - upper_left
                pa, pb, pc = abs(p_ - left), abs(p_ - up), abs(p_ - upper_left)
                predictor = left if (pa <= pb and pa <= pc) else (up if pb <= pc else upper_left)
                line[index] = (line[index] + predictor) & 0xFF
        previous = line
        for index in range(0, stride, channels):
            if colour == 6:
                out.append(tuple(line[index:index + 4]))
            elif colour == 2:
                out.append((line[index], line[index + 1], line[index + 2], 255))
            elif colour == 0:
                out.append((line[index],) * 3 + (255,))
            elif colour == 4:
                out.append((line[index],) * 3 + (line[index + 1],))
            else:
                pick = palette[line[index] * 3:line[index] * 3 + 3]
                out.append((pick[0], pick[1], pick[2], 255))
    return out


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


# What the rasters have to be made of, against the ground the script draws them on.
#
# The splash field is pure black, so every mark on it has to be light ink. `logo.png`
# was rendered from mori-toolkit's `-dark` master while that master's fold gradients
# still carried stop-opacity and no stop-color, and SVG's default stop colour is black:
# the file was the right size, in the right place, named correctly, and completely
# invisible. Size checks could not see that and did not.
INKS_LIGHT = ("plymouth/mori-bloom/logo.png",
              "plymouth/mori-bloom/watermark.png",
              "plymouth/mori-bloom/lock.png",
              "plymouth/mori-bloom/bullet.png")
# A plate is a ground, not a mark: it sits under light text and has to stay dark.
INKS_DARK = ("plymouth/mori-bloom/box.png", "plymouth/mori-bloom/entry.png")


def check_ink():
    """Light ink on the black field, dark ink for the plate. From the pixels."""
    for relative in INKS_LIGHT:
        path = os.path.join(ROOT, relative)
        pixels = png_pixels(path) if os.path.isfile(path) else None
        if pixels is None:
            fail(f"{relative}: pixels could not be read, so its ink is unknown")
            continue
        ink = [p for p in pixels if p[3] > 128]
        if not ink:
            fail(f"{relative}: fully transparent, and a splash with no mark in it is "
                 "not a splash")
            continue
        light = sum(0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b, _ in ink) / len(ink)
        if light < 180:
            fail(f"{relative}: its ink measures {light:.0f} of 255 on a pure-black "
                 "field - the mark is dark on dark, which is the splash going invisible")
        opaque = sum(1 for p in pixels if p[3] > 128) / len(pixels)
        if opaque > 0.92:
            fail(f"{relative}: covers {opaque:.0%} of its box, which is not the Bloom's "
                 "shape but a filled square")

    for relative in INKS_DARK:
        path = os.path.join(ROOT, relative)
        pixels = png_pixels(path) if os.path.isfile(path) else None
        if pixels is None:
            fail(f"{relative}: pixels could not be read, so its ground is unknown")
            continue
        solid = [p for p in pixels if p[3] > 200]
        if not solid:
            fail(f"{relative}: nothing opaque, so a prompt has no plate behind it")
            continue
        dark = sum(0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b, _ in solid) / len(solid)
        if dark > 96:
            fail(f"{relative}: its ground measures {dark:.0f} of 255, and a plate that "
                 "bright is not the splash's chrome")


def brand_directory():
    """The masters' directory, or None when this repository cannot see them.

    artwork/brand.py exits when it finds nothing, which is right for a renderer and
    wrong for a checker: a machine with no mori-toolkit installed still has four
    valid things to say about the bitmaps in this repository. So the same order is
    consulted here without the fatal exit, and the master check reports itself as
    skipped rather than passing quietly.
    """
    from_environ = os.environ.get("MORI_BRAND_DIR", "")
    candidates = [from_environ] if from_environ else []
    candidates += list(brand.CANDIDATES)
    candidates += [os.path.join(root, "data", "brand")
                   for root in ("../mori-toolkit", "../../mori-toolkit")]
    for candidate in candidates:
        if candidate and os.path.isfile(os.path.join(candidate, "geometry.json")):
            return candidate
    return None


def check_palette():
    """Shipped artwork may only use the colours the specification names.

    The vector masters are not in this repository any more - mori-toolkit owns them -
    so they are checked where they are found, and only for the two inks a monochrome
    mark is allowed to draw with. The chrome around them is still this repository's
    own and is held to the documented palette and derived-tone list.
    """
    for relative in ART_FILES:
        path = os.path.join(ROOT, relative)
        if not os.path.isfile(path):
            fail(f"{relative}: artwork that carries colour is missing")
            continue
        allowed = {c.upper() for c in PALETTE} | {c.upper() for c in DERIVED}
        for colour in sorted(set(re.findall(r"#[0-9A-Fa-f]{6}\b", read(path)))):
            if colour.upper() not in allowed:
                fail(f"{relative}: {colour} is in neither the palette nor the derived "
                     "tones in docs/IDENTITY.md")

    masters = brand_directory()
    if masters is None:
        print("note: no Mori Bloom masters reachable, so their inks were not checked")
        return
    for name in sorted(n for n in os.listdir(masters) if n.endswith(".svg")):
        for colour in sorted(set(re.findall(r"#[0-9A-Fa-f]{6}\b",
                                            read(os.path.join(masters, name))))):
            if colour.upper() not in INKS:
                fail(f"{name}: {colour} is not one of the mark's two inks - the Bloom "
                     "is monochrome, and the boot theme is not where a redesign belongs")


if __name__ == "__main__":
    if not os.path.isdir(PLY):
        print("Run this from a checkout of the repository root.", file=sys.stderr)
        sys.exit(2)
    check_sizes()
    check_strays()
    check_plymouth_references()
    check_grub_references()
    check_palette()
    check_ink()
    for problem in problems:
        print(f"FAIL {problem}", file=sys.stderr)
    if problems:
        sys.exit(1)
    print(f"ok: {len(SIZES)} bitmaps at their specified sizes, "
          "theme and GRUB references resolve, palette matches the specification, "
          "and the marks are light on the field they are drawn on")
