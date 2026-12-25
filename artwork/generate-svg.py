#!/usr/bin/env python3
"""Generates the Mori Bloom vector masters.

The symbol is the approved one: a minimal, symmetrical four-petal flower of
rounded leaf-shaped petals. Nothing here copies cutefishos/plymouth-theme's
artwork, which carries no licence text; this is Mori-original drawing of the
Mori Bloom form described in mori-os/README.md ("Brand identity: Mori Bloom")
and PROJECT_VISION.md ("Design direction").

Run from the repository root:  python3 artwork/generate-svg.py
"""

import os

# The Mori Bloom palette. These exact values are the ones recorded in
# docs/IDENTITY.md and are the only colours Mori artwork may hardcode;
# everything else goes through a theme ColorId role.
SAGE = "#9FB79A"
SAGE_DEEP = "#6F8A6C"
TEAL = "#4F8B86"
TEAL_DEEP = "#2F5B58"
CREAM = "#FFF3E2"
LAVENDER = "#CFC7E6"
INK = "#16211F"

SIZE = 512
C = SIZE / 2

# Clearspace kept inside the canvas, so a render never clips a petal tip.
MARGIN = 40

# One petal is an ellipse whose long axis points away from the centre, so four
# rotated copies overlap at the middle and read as a flower. Its outer tip lands
# exactly on the margin: reach = off + ry = C - MARGIN.
PETAL_RX = 62
PETAL_RY = 128
PETAL_OFF = C - MARGIN - PETAL_RY
PETAL_CY = C - PETAL_OFF
CENTER_R = 26

assert PETAL_OFF + PETAL_RY == C - MARGIN, "petal would be clipped"
assert PETAL_OFF < PETAL_RY, "petals must overlap through the centre"


def petal(rotation):
    return (
        f'<ellipse cx="{C:g}" cy="{PETAL_CY:g}" rx="{PETAL_RX}" ry="{PETAL_RY}" '
        f'transform="rotate({rotation} {C:g} {C:g})"/>'
    )


def bloom(fill, center=None):
    """The four petals plus the centre, as one <g>."""
    g = f'<g fill="{fill}">' + "".join(petal(a) for a in (0, 90, 180, 270)) + "</g>"
    if center:
        g += f'<circle cx="{C:g}" cy="{C:g}" r="{CENTER_R}" fill="{center}"/>'
    return g


def svg(body, width=SIZE, height=SIZE, defs="", background=None):
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">\n'
        + (f"  <defs>\n{defs}  </defs>\n" if defs else "")
        + (f'  <rect width="{width}" height="{height}" fill="{background}"/>\n'
           if background else "")
        + f"{body}\n</svg>\n"
    )


# Full colour: the four petals share one radial gradient centred on the flower,
# so the bloom deepens towards teal in the middle and opens to sage at the petal
# tips. A radial gradient is symmetric under the same 90-degree rotation as the
# petals, so nothing breaks the four-fold symmetry.
FULL_DEFS = f"""    <radialGradient id="bloom" cx="50%" cy="50%" r="50%">
      <stop offset="0%"  stop-color="{TEAL_DEEP}"/>
      <stop offset="45%" stop-color="{TEAL}"/>
      <stop offset="100%" stop-color="{SAGE}"/>
    </radialGradient>
"""

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "svg")
os.makedirs(OUT, exist_ok=True)

WRITTEN = []


def write(name, text):
    """Writes one master and records that this run wrote it.

    The report at the end lists what was written, not what the directory happens
    to contain. artwork/ci-masters.sh compares the two, and a leftover file must
    not be reported as a generated master.
    """
    with open(os.path.join(OUT, name), "w") as handle:
        handle.write(text)
    WRITTEN.append(name)


write("mori-bloom.svg",
      svg(bloom("url(#bloom)", center=CREAM), defs=FULL_DEFS))

# Monochrome marks. Light backgrounds take the dark flower, dark backgrounds a
# white one; both drop the centre dot so they stay legible at 16 px in a menu bar.
write("mori-bloom-symbolic-light.svg", svg(bloom(INK)))
write("mori-bloom-symbolic-dark.svg", svg(bloom("#FFFFFF")))

# A horizontal lockup for the organisation avatar and document front pages.
LOCK_W, LOCK_H = 1600, 480
icon = (
    f'<g transform="translate({(LOCK_H - SIZE) / 2:g} 0)">'
    + bloom("url(#bloom)", center=CREAM)
    + "</g>"
)
wordmark = (
    f'<text x="{LOCK_H + 60}" y="{LOCK_H / 2 + 52}" '
    f'font-family="Inter, Cantarell, Noto Sans, sans-serif" font-size="168" '
    f'font-weight="600" letter-spacing="8" fill="{INK}">Mori OS</text>'
)
write("mori-bloom-lockup.svg",
      svg(icon + "\n" + wordmark, width=LOCK_W, height=LOCK_H,
          defs=FULL_DEFS, background=CREAM))

for name in sorted(WRITTEN):
    print(name, os.path.getsize(os.path.join(OUT, name)))
