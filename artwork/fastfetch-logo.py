#!/usr/bin/env python3
"""Renders the Mori Bloom as a fastfetch / terminal logo.

Nothing is drawn from memory here: the petals come from the brand directory's
geometry.json - the same measurement the SVG masters are generated from - and the
shading comes from tone.json, which is the fold read off the developer's reference
sheet. Until 1.4 this script carried its own ellipse geometry and a radial teal-to-sage
gradient that the mark never had, so the terminal logo was a fifth version of a logo
that is supposed to be one.

A terminal cell is about twice as tall as it is wide, so the grid has twice as many
columns as rows, and the canvas is sampled at cell centres.

The colour indices follow the measured ink rather than a radius: the reference's dark
panel puts the mark's two diagonal petals at 0.20-0.32 coverage and the other two at
0.83-0.97, so the pairing that makes the Bloom recognisable is what the logo shows.
Index 1 is the dim pair, 3 the bright pair, 4 the outline; 2 and 5 are left free for a
caller that wants the wordmark in its own colour.

Run from the repository root:
    python3 artwork/fastfetch-logo.py [--brand DIR] [rows]

The result is written to stdout, to be copied into the ISO includes of
Morii-OS/mori-packaging; it is not committed here.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import brand

OUTLINE = "@"
# One glyph per measured weight, so the pairing survives a terminal's grid instead of
# being smeared into a gradient the reference does not have.
DIM_GLYPH, BRIGHT_GLYPH = "+", "#"
DIM, BRIGHT = 1, 3
OUTLINE_INDEX = 4


def sample(argv):
    """--brand DIR, then rows: the argument that is a plain integer is the row count."""
    rows, where = 16, None
    for i, argument in enumerate(argv):
        if argument == "--brand":
            where = argv[i + 1]
        elif argument.startswith("--brand="):
            where = argument.split("=", 1)[1]
        elif argument.isdigit():
            rows = int(argument)
    return (where or brand.directory([])), rows


def ink(x, y, petals, profiles):
    """(coverage, distance to the nearest petal outline) at one canvas point.

    A petal's coverage is the fold measured across its short axis, so the shading runs
    the way the reference's does - from the sharp outer corner towards the centre - and
    the two diagonal pairs stay two different weights.
    """
    best, nearest = 0.0, 1e9
    for index, (box, radii) in enumerate(petals):
        d = brand.rounded_rect_distance(x, y, box, radii)
        nearest = min(nearest, abs(d))
        if d <= 0.0:
            best = max(best, profiles[index % 2])
    return best, nearest


def render(rows, where):
    geometry = brand.geometry(where)
    tone = brand.tone(where)
    canvas, _, _, petals = brand.petal_boxes(geometry)
    # The two diagonal pairs, by their measured mean coverage on the dark panel - the
    # panel a terminal sits on.
    def mean(key, fallback):
        entry = tone.get(key)
        return entry["mean"] if entry else fallback
    bright = max(mean("B-dark", 0.899), mean("A-dark", 0.216))
    dim = min(mean("B-dark", 0.899), mean("A-dark", 0.216))
    # petal_boxes() returns top-left, top-right, bottom-right, bottom-left, and the
    # reference's dim pair is top-left with bottom-right: A-dark measures 0.216 mean
    # coverage against B-dark's 0.899 on the panel a terminal sits on.
    profiles = [dim, bright, dim, bright]

    cols = rows * 2
    cw, ch = canvas / cols, canvas / rows
    out = []
    for row in range(rows):
        line = []
        for col in range(cols):
            x, y = (col + 0.5) * cw, (row + 0.5) * ch
            coverage, edge = ink(x, y, petals, profiles)
            touches = edge <= max(cw, ch) * 0.75
            if coverage <= 0.0 and not touches:
                line.append((" ", 1))
                continue
            if touches and edge <= max(cw, ch) * 0.5:
                line.append((OUTLINE, OUTLINE_INDEX))
                continue
            heavy = coverage >= (bright + dim) / 2
            line.append((BRIGHT_GLYPH if heavy else DIM_GLYPH,
                         BRIGHT if heavy else DIM))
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
    where, rows = sample(sys.argv[1:])
    print(render(rows, where))
