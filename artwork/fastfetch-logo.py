#!/usr/bin/env python3
"""Renders the Mori Bloom as a fastfetch / terminal logo.

The geometry and palette are the ones in docs/IDENTITY.md and used by
generate-svg.py; nothing is redrawn here. A terminal cell is about twice as
tall as it is wide, so the grid has twice as many columns as rows.

The mark is drawn as line art: a cell whose centre sits within half a cell of a
petal edge becomes an outline cell, the rest of the flower is shaded by how far
it is from the centre, deepening towards the core. Overlapping petal outlines
are what make a small bloom read as a flower rather than as a cross. Colour
indices 1..5 follow the same radius bands as the radial gradient in the vector
masters, so the mark runs from teal-deep at the core to sage at the tips.

Run from the repository root:  python3 artwork/fastfetch-logo.py [rows]

The result is written to stdout, to be copied into the ISO includes of
Morii-OS/mori-packaging; it is not committed here.
"""

import math
import sys

SIZE = 512
C = SIZE / 2
MARGIN = 40
PETAL_RX = 62
PETAL_RY = 128
PETAL_OFF = C - MARGIN - PETAL_RY
CENTER_R = 26
REACH = C - MARGIN
ROTATIONS = (0, 90, 180, 270)

OUTLINE = "@"
FILL = " .:-=+*#"          # core to tip, densest at the core
CENTER_FILL = "%"


def petal_local(x, y, rotation):
    """Point in the frame of one petal, origin at that petal's own centre."""
    dx, dy = x - C, y - C
    a = math.radians(rotation)
    # Undo the SVG rotate(rotation 256 256): rotate the point back, then lift
    # by the petal offset, which sits along -y before the rotation.
    px = dx * math.cos(a) + dy * math.sin(a)
    py = -dx * math.sin(a) + dy * math.cos(a) + PETAL_OFF
    return px, py


def shape(x, y):
    """(inside, distance to the nearest outline) for a canvas point."""
    inside, nearest = False, 1e9
    for rotation in ROTATIONS:
        px, py = petal_local(x, y, rotation)
        # Distance to an ellipse, measured along the normalised radius and
        # scaled by the petal's narrow radius; exact on the wide axis, close
        # enough for line art.
        q = math.hypot(px / PETAL_RX, py / PETAL_RY)
        edge = abs(q - 1.0) * PETAL_RX
        if q <= 1.0:
            inside = True
        nearest = min(nearest, edge)
    # The centre disc adds its own ring to the outline.
    r = math.hypot(x - C, y - C)
    inside = inside or r <= CENTER_R
    nearest = min(nearest, abs(r - CENTER_R))
    return inside, nearest


def render(rows):
    cols = rows * 2
    cw, ch = SIZE / cols, SIZE / rows
    out = []
    for row in range(rows):
        line = []
        for col in range(cols):
            x = (col + 0.5) * cw
            y = (row + 0.5) * ch
            r = math.hypot(x - C, y - C)
            inside, edge = shape(x, y)
            # A cell touches the outline when a neighbour centre is on the other
            # side of it, which catches edges between cell centres.
            touches = edge <= max(cw, ch) * 0.75
            if not inside and not touches:
                line.append((" ", 1))
                continue
            band = min(5, 1 + int(r / REACH * 5))
            if touches and edge <= max(cw, ch) * 0.5:
                ch_, band = OUTLINE, min(band + 1, 5)
            elif r <= CENTER_R:
                ch_ = CENTER_FILL
            else:
                depth = min(len(FILL) - 1, int(r / REACH * (len(FILL) - 1)))
                ch_ = FILL[len(FILL) - 1 - depth]
            line.append((ch_, band))
        out.append(colorize(line))
    return "\n".join(out)


def colorize(cells):
    parts, last = [], None
    for shade, idx in cells:
        if idx != last:
            parts.append(f"${idx}")
            last = idx
        parts.append(shade)
    return "".join(parts)


if __name__ == "__main__":
    print(render(int(sys.argv[1]) if len(sys.argv) > 1 else 16))
