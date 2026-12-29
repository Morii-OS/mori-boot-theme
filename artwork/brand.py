#!/usr/bin/env python3
"""The Mori Bloom masters, as this repository reaches them.

One place decides where the mark comes from, so the Plymouth bitmaps, the GRUB
background and the terminal logo are all drawn from the same eleven files the menu bar,
the About page and the login screen use. mori-toolkit owns them; this repository only
renders from them.

The search order is the one src/ui/branding.cpp uses, and artwork/ci-brand.sh compares
the two lists so they cannot drift apart silently.
"""

import json
import os
import sys

# The installed locations, after $MORI_BRAND_DIR. The toolkit's own list also holds its
# build-tree directory, which only a checkout of the toolkit itself has.
CANDIDATES = ("/usr/local/share/mori/brand", "/usr/share/mori/brand")

# The files a brand directory has to hold for anything here to render.
MASTERS = (
    "geometry.json",
    "mori-bloom.svg", "mori-bloom-dark.svg", "mori-bloom-light.svg",
    "mori-bloom-symbolic.svg", "mori-bloom-symbolic-dark.svg", "mori-bloom-symbolic-light.svg",
    "mori-bloom-micro.svg", "mori-bloom-micro-dark.svg", "mori-bloom-micro-light.svg",
)


def directory(argv=None):
    """--brand DIR, then $MORI_BRAND_DIR, then the installed locations."""
    argv = list(sys.argv[1:] if argv is None else argv)
    for i, argument in enumerate(argv):
        if argument == "--brand":
            if i + 1 >= len(argv):
                sys.exit("--brand wants a directory")
            return argv[i + 1]
        if argument.startswith("--brand="):
            return argument.split("=", 1)[1]
    from_environ = os.environ.get("MORI_BRAND_DIR", "")
    if from_environ:
        return from_environ
    for candidate in CANDIDATES:
        if os.path.isfile(os.path.join(candidate, "geometry.json")):
            return candidate
    sys.exit("no Mori Bloom masters found. Install mori-toolkit, or pass --brand DIR, "
             "or set $MORI_BRAND_DIR.")


def geometry(where=None):
    with open(os.path.join(where or directory(), "geometry.json"), encoding="utf-8") as handle:
        return json.load(handle)


def tone(where=None):
    path = os.path.join(where or directory(), "tone.json")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def mark(name, where=None):
    return os.path.join(where or directory(), name)


def rounded_rect_distance(x, y, box, radii):
    """Signed distance to a rounded rectangle: negative inside, zero on the outline.

    The same four-independent-radii box the reference was fitted with, so a surface
    that cannot embed an SVG - a terminal cell, GRUB's raster path - still draws the
    mark that was measured rather than one eyeballed from it. The quadrant a point
    falls in is decided from the box's centre rather than from the corner's own arc
    start, which is exact for equal radii and errs by under a tenth of a percent of
    the mark's width where two corners of one edge disagree - against the master the
    whole mark measures 0.994 IoU at half scale.
    """
    bx, by, bw, bh = box
    centre = (bx + bw / 2.0, by + bh / 2.0)
    half = (bw / 2.0, bh / 2.0)
    dx, dy = x - centre[0], y - centre[1]
    # radii are ordered top-left, top-right, bottom-right, bottom-left.
    radius = radii[(3 if dy > 0 else 0) if dx < 0 else (1 if dy < 0 else 2)]
    px = abs(dx) - (half[0] - radius)
    py = abs(dy) - (half[1] - radius)
    outside = (max(px, 0.0) ** 2 + max(py, 0.0) ** 2) ** 0.5
    return outside + min(max(px, py), 0.0) - radius


def petal_boxes(geometry, gutter_scale=1.0):
    """The four petals, on the master's own canvas, in top-left / top-right /
    bottom-right / bottom-left order.

    The mark is 180-degree rotationally symmetric, so the bottom pair is the half turn
    of the top pair - which is how the generator fits it too - and the radii are laid
    out per corner so a caller can test containment without redrawing anything.
    """
    canvas = geometry["canvas"]
    pw, ph = geometry["petalW"], geometry["petalH"]
    gx = geometry["gutterX"] * gutter_scale
    gy = geometry["gutterY"] * gutter_scale
    mark_w, mark_h = 2 * pw + gx, 2 * ph + gy
    x0, y0 = (canvas - mark_w) / 2.0, (canvas - mark_h) / 2.0
    side, inner = geometry["sideRadius"], geometry["innerRadius"]
    return canvas, mark_w, mark_h, [
        # The top-left petal: sharp at its outer corner, the small radius at the centre.
        ((x0, y0, pw, ph), [0.0, side, inner, side]),
        ((x0 + pw + gx, y0, pw, ph), [side, 0.0, side, inner]),
        ((x0 + pw + gx, y0 + ph + gy, pw, ph), [inner, side, 0.0, side]),
        ((x0, y0 + ph + gy, pw, ph), [side, inner, side, 0.0]),
    ]
