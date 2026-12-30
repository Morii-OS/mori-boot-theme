#!/usr/bin/env python3
"""Proves boot-frames.py measures a panel, using panels that never existed.

The boot capture is the one check in this repository CI cannot run: it needs a guest. Without
a test, the checker that reads the capture is also the one thing nobody verifies, and a checker
that always says "ok" is worse than no checker, because it is what a claim rests on. So each
case below is a synthetic capture - PPM frames written onto a black field at the exact geometry
`mori-bloom.script` uses, with the timestamps a 50 Hz renderer would have produced - and the
verdict boot-frames.py reaches is compared with the one the case was built to deserve.

Eleven cases. The first is the sequence as specified and must pass. The rest each break exactly
one thing, and must fail on that thing and not on some accident of the harness:

  the sequence as specified                   ok
  a lit pixel outside the mark                FIELD
  a mark that dims during the rise            RISE
  a mark turned fifteen degrees               SHAPE
  a mark seen in a mirror                     SHAPE
  a panel that only ever showed text          NOTHING
  a rise that finishes in half a second       SEQUENCE
  a settled mark that does not hold           SEQUENCE
  a mark left at the 0.45 a prompt dims to    MASTER
  a mark with a blue cast                     MASTER
  a mark whose alpha is curved, not scaled    MASTER

Usage: boot-frames-selftest.py [MASTER_PNG]      (default: plymouth/mori-bloom/logo.png)
Exits non-zero if the panel checker disagreed with the panel it was given.
"""

import math
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pngio import png_pixels, png_size  # noqa: E402
import importlib  # noqa: E402

boot_frames = importlib.import_module("boot-frames")

PANEL = 1100                                        # tall enough that the mark is drawn 1:1


def write_ppm(path, width, height, rows):
    with open(path, "wb") as handle:
        handle.write(b"P6\n%d %d\n255\n" % (width, height))
        for row in rows:
            handle.write(row)


def black_field(width, height):
    return [bytearray(width * 3) for _ in range(height)]


def mark_patch(master_path, size, level=1.0, degrees=0.0, mirror=False, cast=0, gamma=1.0):
    """The artwork at `size`, at opacity `level`, optionally turned, mirrored, tinted or curved.

    `cast` adds that much blue wherever the mark is lit, which is what a coloured mark looks like
    to a checker that is told the mark is monochrome. `gamma` bends the alpha instead of scaling
    it, which is what artwork that is not this artwork looks like: still four petals, still
    upright, still in the right place, and not one number times the file.

    Drawn the way Plymouth draws it: the PNG's own alpha against the black field, one channel
    scaled by the animation's opacity. Nothing here invents a mark; the pixels come from the
    shipped file.
    """
    pixels = png_pixels(master_path)
    native = png_size(master_path)[0]
    cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    centre = (size - 1) / 2.0
    rows = []
    for y in range(size):
        row = bytearray(size * 3)
        for x in range(size):
            dx, dy = x - centre, y - centre
            if degrees:
                sx = dx * cos + dy * sin
                sy = -dx * sin + dy * cos
            else:
                sx, sy = dx, dy
            if mirror:
                sx = -sx
            u = int(round(sx + centre))
            v = int(round(sy + centre))
            if not (0 <= u < size and 0 <= v < size):
                continue
            red, green, blue, alpha = pixels[(v * native) // size * native + (u * native) // size]
            value = int(alpha * level)
            if gamma != 1.0:
                value = int(255.0 * (value / 255.0) ** gamma)
            row[x * 3] = red * value // 255
            row[x * 3 + 1] = green * value // 255
            row[x * 3 + 2] = min(255, blue * value // 255 + (cast if value else 0))
        rows.append(row)
    return rows


def capture(directory, master_path, frames, end, width=PANEL, height=PANEL, outside=0):
    """Writes one synthetic capture: frames is [(seconds, level, kwargs)].

    `frames` is what a screendump loop would have kept: only frames that differ, each stamped
    with when it was on the panel. The capture then runs for two more seconds, so a settled mark
    is seen to hold. `outside` lights that many pixels in the top-left corner of the field, which
    is what a progress bar, a message or a second piece of artwork looks like to this checker.
    """
    shutil.rmtree(directory, ignore_errors=True)
    os.makedirs(directory)
    left, top, size = boot_frames.mark_box(width, height, png_size(master_path)[0])
    stamps = []
    for index, (at, level, kwargs) in enumerate(frames):
        rows = black_field(width, height)
        patch = mark_patch(master_path, size, level=level, **kwargs)
        for y in range(size):
            rows[top + y][left * 3:(left + size) * 3] = patch[y]
        if outside and index:
            for x in range(outside):
                rows[4][x * 3] = 255
        write_ppm(os.path.join(directory, "f%04d.ppm" % index), width, height,
                  [bytes(r) for r in rows])
        stamps.append((index, at))
    with open(os.path.join(directory, "stamps.txt"), "w") as handle:
        for index, at in stamps:
            handle.write("%d %.3f\n" % (index, at))
        handle.write("# polls=%d kept=%d end=%.3f\n" % (len(stamps) * 3, len(stamps), end))
    return directory


def rise_frames(rate=boot_frames.RATE, hold=boot_frames.HOLD_SECONDS, samples=12, **kwargs):
    """The specified timeline at `rate` refreshes a second, and when the capture ended.

    Twelve samples across the rise is what a screendump loop keeps when the panel changes on
    every refresh; `rate` slower or faster than Plymouth's nominal 50 is what stretches or
    squeezes the four seconds, and `hold` is how long the settled mark stayed up.
    """
    frames = [(0.0, 0.0, {})]                        # Plymouth's black, before the mark
    for step in range(samples):
        refresh = boot_frames.BLACK + step * boot_frames.OPEN / float(samples - 1)
        frames.append((round(refresh / float(rate), 3), boot_frames.opacity(refresh), kwargs))
    settled = (boot_frames.BLACK + boot_frames.OPEN) / float(rate)
    return frames, round(settled + hold, 3)


def text_only(directory, master_path, width=800, height=500):
    """A capture in which the panel only ever showed a text console."""
    shutil.rmtree(directory, ignore_errors=True)
    os.makedirs(directory)
    rows = black_field(width, height)
    for y in range(8, 120):                          # glyph-like runs, never inside the box
        for x in range(0, 240 if y % 8 < 5 else 120):
            rows[y][x * 3] = 200
    write_ppm(os.path.join(directory, "f0000.ppm"), width, height, [bytes(r) for r in rows])
    with open(os.path.join(directory, "stamps.txt"), "w") as handle:
        handle.write("0 0.500\n1 1.500\n# polls=6 kept=2 end=2.500\n")
    return directory


def run(directory, master_path):
    """(exit status, captured stdout) from boot-frames.py on a synthetic capture."""
    script = os.path.join(HERE, "boot-frames.py")
    done = subprocess.run([sys.executable, script, directory, master_path],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return done.returncode, done.stdout.decode()


CASES = (
    ("the sequence as specified", "ok", None),
    ("a lit pixel outside the mark", "fail", "FIELD"),
    ("a mark that dims during the rise", "fail", "RISE"),
    ("a mark turned fifteen degrees", "fail", "SHAPE"),
    ("a mark seen in a mirror", "fail", "SHAPE"),
    ("a panel that only ever showed text", "fail", "NOTHING"),
    ("a rise that finishes in half a second", "fail", "SEQUENCE"),
    ("a settled mark that does not hold", "fail", "SEQUENCE"),
    ("a mark left at the 0.45 a prompt dims to", "fail", "MASTER"),
    ("a mark with a blue cast", "fail", "MASTER"),
    ("a mark whose alpha is curved, not scaled", "fail", "MASTER"),
)


def build(case, master_path, directory):
    if case == "the sequence as specified":
        return capture(directory, master_path, *rise_frames())
    if case == "a lit pixel outside the mark":
        return capture(directory, master_path, *rise_frames(), outside=6)
    if case == "a mark that dims during the rise":
        frames, end = rise_frames()
        frames[6] = (frames[6][0], frames[6][1] * 0.5, frames[6][2])
        return capture(directory, master_path, frames, end)
    if case == "a mark turned fifteen degrees":
        return capture(directory, master_path, *rise_frames(degrees=15.0))
    if case == "a mark seen in a mirror":
        return capture(directory, master_path, *rise_frames(mirror=True))
    if case == "a panel that only ever showed text":
        return text_only(directory, master_path)
    if case == "a rise that finishes in half a second":
        return capture(directory, master_path, *rise_frames(rate=250))
    if case == "a settled mark that does not hold":
        return capture(directory, master_path, *rise_frames(hold=0.05))
    if case == "a mark left at the 0.45 a prompt dims to":
        # The whole sequence at the opacity quit_message() and dialog_show() leave behind: the
        # rise is still the theme's rise and the mark still holds, so only the claim that the
        # panel is showing the artwork at full strength is false.
        frames, end = rise_frames()
        return capture(directory, master_path,
                       [(at, level * 0.45, kwargs) for at, level, kwargs in frames], end)
    if case == "a mark with a blue cast":
        return capture(directory, master_path, *rise_frames(cast=24))
    if case == "a mark whose alpha is curved, not scaled":
        return capture(directory, master_path, *rise_frames(gamma=1.15))
    raise AssertionError(case)


def main(argv):
    master_path = argv[0] if argv else os.path.join(HERE, "..", "plymouth", "mori-bloom", "logo.png")
    if not os.path.exists(master_path):
        print("SKIP: %s is not in this checkout" % master_path)
        return 0
    width, height = png_size(master_path)
    if boot_frames.mark_box(PANEL, PANEL, width)[2] != width:
        print("SKIP: a %d px mark needs a panel over %d px tall"
              % (width, math.ceil(width / 0.55)))
        return 0

    root = tempfile.mkdtemp(prefix="mori-boot-selftest-")
    bad = 0
    try:
        for case, want, needle in CASES:
            directory = build(case, master_path, os.path.join(root, "case"))
            code, output = run(directory, master_path)
            reached = "ok:" in output if want == "ok" else ("FAIL %s" % needle) in output
            status = "ok  " if reached else "WRONG"
            if not reached:
                bad += 1
            print("%s  %-38s expected %-13s got %s%s"
                  % (status, case, want + ("(%s)" % needle if needle else ""),
                     "pass" if code == 0 else "fail",
                     "" if reached else "\n" + "\n".join("        " + line for line in
                                                          output.splitlines() if "FAIL" in line
                                                          or "ok:" in line)))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print()
    if bad:
        print("FAIL: boot-frames.py disagreed with the synthetic panel in %d of %d cases"
              % (bad, len(CASES)))
        return 1
    print("ok: boot-frames.py judged all %d synthetic panels correctly" % len(CASES))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
