#!/usr/bin/env python3
"""Renders the Plymouth and GRUB bitmaps from the Mori Bloom vector masters.

Everything drawn here is Mori-original. The sizes are the ones recorded in
docs/IDENTITY.md; Plymouth composites at device pixels, so the splash art is
rendered at 2x and Plymouth scales it down, which keeps it crisp on a HiDPI
panel without a separate asset per scale.

Run from the repository root, after generate-svg.py:
    python3 artwork/render.py
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SVG = os.path.join(HERE, "svg")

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


def main():
    for d in (PLY, GRUB):
        os.makedirs(d, exist_ok=True)

    # --- Plymouth -----------------------------------------------------------
    # The splash mark. 576 px so a 288 px logical splash on a 2x panel is sharp.
    png(os.path.join(SVG, "mori-bloom.svg"), os.path.join(PLY, "logo.png"), 576, 576)
    # A white copy for the message and dialog states, where the colour bloom
    # would fight the text.
    png(os.path.join(SVG, "mori-bloom-symbolic-dark.svg"),
        os.path.join(PLY, "watermark.png"), 256, 256)

    # Password dialogue: a raised plate, a lock, an entry field, a bullet.
    asset("box.png", rounded(720, 168, 40, INK_RAISED, stroke="#31423E",
                             stroke_width=2), 720, 168, PLY)
    asset("entry.png", rounded(640, 64, 32, "#101817", stroke="#3A4E49",
                               stroke_width=2), 640, 64, PLY)
    asset("bullet.png", f'<circle cx="16" cy="16" r="7" fill="{CREAM}"/>',
          32, 32, PLY)
    # The lock is the bloom, not a padlock: Mori asks for its own passphrase in
    # its own language.
    png(os.path.join(SVG, "mori-bloom-symbolic-dark.svg"),
        os.path.join(PLY, "lock.png"), 56, 56)

    # Progress: a hairline track and a sage fill, scaled horizontally by the
    # script. One end cap each side so the bar never looks cut.
    asset("progress_box.png", rounded(960, 12, 6, "#2A3A37"), 960, 12, PLY)
    asset("progress_bar.png", rounded(960, 12, 6, SAGE), 960, 12, PLY)

    # --- GRUB ---------------------------------------------------------------
    # 1920x1080 covers the modes GRUB actually offers; it is scaled, not cropped,
    # because the aspect matches the common 16:9 panel. The mark is drawn from the
    # same ellipse geometry as the vector master rather than embedded, because a
    # nested <svg> does not survive every GRUB raster path.
    bloom = "".join(
        f'<ellipse cx="0" cy="-128" rx="62" ry="128" transform="rotate({a})"/>'
        for a in (0, 90, 180, 270))
    # The bloom reaches 256 units from its centre at scale 1, so the placement
    # below keeps 41 px clear of the bottom edge and 61 px clear of the right.
    body = (
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#1C2826"/><stop offset="1" stop-color="#101817"/>'
        f'</linearGradient></defs>\n'
        f'<rect width="1920" height="1080" fill="url(#bg)"/>\n'
        f'<g transform="translate(1700 880) scale(0.62)" opacity="0.45">'
        f'<g fill="{SAGE_DEEP}">{bloom}</g></g>\n'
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
    sys.exit(main())
