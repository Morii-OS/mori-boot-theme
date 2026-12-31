#!/usr/bin/env python3
"""Renders the Plymouth and GRUB bitmaps from the Mori Bloom masters.

The masters are not kept here. They are the eleven files mori-toolkit installs under
/usr/share/mori/brand, generated from the developer's approved reference sheet by
mori-toolkit's scripts/generate-identity.py, and this repository draws from them the
same way the menu bar, the About page and the login screen do. A second copy of the
mark here would be a second identity: until 1.4 this directory held its own flower -
four elliptical petals at 0, 90, 180 and 270 degrees, with a sage radial gradient -
and nothing checked that it still agreed with the mark everywhere else.

Where a surface cannot take an SVG (GRUB composites bitmaps it has rasterised at
build time, and its own bloom in the background is drawn as paths, not embedded), the
paths are built from the geometry recorded in the brand directory's geometry.json, so
the numbers still come from the reference rather than from an eye.

Sizes are the ones recorded in docs/IDENTITY.md. Plymouth composites at device pixels,
so the splash art is rendered at 2x and Plymouth scales it down, which keeps it crisp
on a HiDPI panel without a separate asset per scale.

Run from the repository root:
    python3 artwork/render.py [--brand /usr/share/mori/brand]
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import brand

SAGE = "#9FB79A"
SAGE_DEEP = "#6F8A6C"
TEAL = "#4F8B86"
TEAL_DEEP = "#2F5B58"
CREAM = "#FFF3E2"
LAVENDER = "#CFC7E6"
INK = "#16211F"
INK_RAISED = "#22302D"

# Plymouth theme directory inside the repository, which debian/install maps to
# /usr/share/plymouth/themes/mori-bloom.
PLY = os.path.join(ROOT, "plymouth", "mori-bloom")
GRUB = os.path.join(ROOT, "grub", "themes", "mori")


def write_svg(path, body, width, height):
    open(path, "w").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">\n{body}\n</svg>\n')


def png(source, out, width, height):
    subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height),
                    source, "-o", out], check=True)


def rounded(w, h, r, fill, stroke=None, stroke_width=0):
    body = (f'<rect x="{stroke_width / 2:g}" y="{stroke_width / 2:g}" '
            f'width="{w - stroke_width:g}" height="{h - stroke_width:g}" '
            f'rx="{r}" ry="{r}" fill="{fill}"')
    if stroke:
        body += f' stroke="{stroke}" stroke-width="{stroke_width}"'
    return body + "/>"


def asset(name, body, w, h, outdir):
    """Render one generated SVG to a PNG of exactly w x h device pixels."""
    tmp = os.path.join(HERE, "render", name + ".svg")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    write_svg(tmp, body, w, h)
    out = os.path.join(outdir, name)
    png(tmp, out, w, h)
    return out


def petal_paths(geometry, canvas):
    """The Bloom's four petals, as path data on the master's own canvas.

    Written from geometry.json, which is what the reference was measured into, so the
    GRUB background carries the mark rather than a recollection of it.
    """
    pw, ph = geometry["petalW"], geometry["petalH"]
    side, inner = geometry["sideRadius"], geometry["innerRadius"]
    x0, y0 = (canvas - geometry["markW"]) / 2.0, (canvas - geometry["markH"]) / 2.0
    x1 = x0 + pw + geometry["gutterX"]

    def one(x, y, radii):
        rtl, rtr, rbr, rbl = radii
        n = lambda v: f"{v:.2f}"
        d = [f"M{n(x + rtl)},{n(y)}", f"L{n(x + pw - rtr)},{n(y)}"]
        if rtr:
            d.append(f"A{n(rtr)},{n(rtr)} 0 0 1 {n(x + pw)},{n(y + rtr)}")
        d.append(f"L{n(x + pw)},{n(y + ph - rbr)}")
        if rbr:
            d.append(f"A{n(rbr)},{n(rbr)} 0 0 1 {n(x + pw - rbr)},{n(y + ph)}")
        d.append(f"L{n(x + rbl)},{n(y + ph)}")
        if rbl:
            d.append(f"A{n(rbl)},{n(rbl)} 0 0 1 {n(x)},{n(y + ph - rbl)}")
        d.append(f"L{n(x)},{n(y + rtl)}")
        if rtl:
            d.append(f"A{n(rtl)},{n(rtl)} 0 0 1 {n(x + rtl)},{n(y)}")
        return "".join(d) + "Z"

    left = one(x0, y0, [0.0, side, inner, side])
    right = one(x1, y0, [side, 0.0, side, inner])
    centre = canvas / 2.0
    return (f'<path d="{left}"/><path d="{right}"/>'
            f'<path d="{left}" transform="rotate(180 {centre:.2f} {centre:.2f})"/>'
            f'<path d="{right}" transform="rotate(180 {centre:.2f} {centre:.2f})"/>')


def main(argv):
    where = brand.directory(argv)
    geometry = brand.geometry(where)
    mark = lambda name: brand.mark(name, where)

    for d in (PLY, GRUB):
        os.makedirs(d, exist_ok=True)

    # --- Plymouth -----------------------------------------------------------
    # The splash mark: the tone master, rendered at the size the splash actually shows.
    # 192 device pixels is a 96 px logical mark on a 2x panel, which is a third of what
    # the splash used to draw. It is rendered from the master rather than downscaled by
    # Plymouth at runtime for the same reason the old one was rendered at 2x: the mark the
    # sequence ends on should be the artwork, not a resampling of it, and artwork's
    # check-boot-sequence.py compares the settled frame against this file pixel for pixel.
    png(mark("mori-bloom-dark.svg"), os.path.join(PLY, "logo.png"), 192, 192)
    # A light-ink mark for the message and dialog states, where a coloured bloom
    # would fight the text.
    png(mark("mori-bloom-symbolic-dark.svg"), os.path.join(PLY, "watermark.png"), 256, 256)

    # Password dialogue: a raised plate, a lock, an entry field, a bullet.
    asset("box.png", rounded(720, 168, 40, INK_RAISED, stroke="#31423E",
                             stroke_width=2), 720, 168, PLY)
    asset("entry.png", rounded(640, 64, 32, "#101817", stroke="#3A4E49",
                               stroke_width=2), 640, 64, PLY)
    asset("bullet.png", f'<circle cx="16" cy="16" r="7" fill="{CREAM}"/>',
          32, 32, PLY)
    # The lock is the bloom, not a padlock: Mori asks for its own passphrase in
    # its own language. Symbolic rather than tone: at 56 device pixels the fold has
    # too little room to read, and a prompt's mark should be one flat weight.
    png(mark("mori-bloom-symbolic-dark.svg"), os.path.join(PLY, "lock.png"), 56, 56)

    # There is no progress asset, and there must not be one. The splash is the mark on a
    # black field and nothing else: no bar, no percentage, no second indicator of any kind,
    # because a bar is a claim about boot progress that Plymouth's own fraction does not
    # support. artwork/check-boot-sequence.py fails the theme if a progress sprite comes
    # back.

    # --- GRUB ---------------------------------------------------------------
    # 1920x1080 covers the modes GRUB actually offers; it is scaled, not cropped,
    # because the aspect matches the common 16:9 panel. The mark is drawn from the
    # geometry the reference was measured into rather than embedded, because a nested
    # <svg> does not survive every GRUB raster path.
    canvas = geometry["canvas"]
    reach = geometry["markH"] / 2.0
    # The mark keeps the footprint the old ellipse bloom had: 512 units at scale 0.62,
    # so 317 px across. Centred on (1700, 880), that leaves 61 px clear of the right
    # edge and 41 px clear of the bottom, as before.
    cx, cy = 1700.0, 880.0
    scale = (512.0 * 0.62) / geometry["markH"]
    assert cx + reach * scale <= 1920 and cy + reach * scale <= 1080, "mark would be clipped"
    body = (
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#1C2826"/><stop offset="1" stop-color="#101817"/>'
        f'</linearGradient></defs>\n'
        f'<rect width="1920" height="1080" fill="url(#bg)"/>\n'
        f'<g transform="translate({cx - canvas / 2.0 * scale:.2f} {cy - canvas / 2.0 * scale:.2f}) '
        f'scale({scale})" opacity="0.45">'
        f'<g fill="{SAGE_DEEP}">{petal_paths(geometry, canvas)}</g></g>\n'
        f'<text x="120" y="150" font-family="Inter, DejaVu Sans, sans-serif" '
        f'font-size="72" font-weight="600" letter-spacing="6" fill="{CREAM}">Mori OS</text>'
    )
    asset("background.png", body, 1920, 1080, GRUB)
    asset("frame.png", rounded(1200, 480, 24, "#141D1B", stroke="#2F403C",
                               stroke_width=2), 1200, 480, GRUB)
    asset("selection.png", rounded(1120, 76, 18, TEAL_DEEP), 1120, 76, GRUB)
    asset("booticon.png", f'<circle cx="24" cy="24" r="10" fill="{SAGE}"/>',
          48, 48, GRUB)

    for d in (PLY, GRUB):
        for f in sorted(os.listdir(d)):
            p = os.path.join(d, f)
            info = subprocess.run(["identify", "-format", "%wx%h %b", p],
                                  capture_output=True, text=True).stdout
            print(f"{f:20} {info}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
