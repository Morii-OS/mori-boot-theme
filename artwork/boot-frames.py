#!/usr/bin/env python3
"""Measures a captured Mori boot splash against the four-second specification.

The input is what `artwork/ci-boot-sequence.sh` leaves behind: PPM frames dumped off a
booting guest's own console by QEMU, and `stamps.txt`, which says how long after the start
of the capture each one was taken. Nothing here draws, composites or simulates a splash. It
only says what was on the panel, and when.

Six things are measured, and they are verdicts rather than numbers:

  FIELD     every pixel outside the mark's box is #000000 in every frame of the sequence.
            The splash is specified to be the mark alone on a black field, so a single lit
            pixel out there means something else was being drawn and the sequence did not
            end on the logo.
  GEOMETRY  the lit region of the settled frame sits where the theme's size and placement
            rule says it must, which is the only proof that the rule in mori-bloom.script
            is the rule the renderer followed.
  RISE      the mark's ink rises without ever falling, then stops and stays stopped. A mark
            that keeps breathing never settles, and a mark that dims and brightens is not
            the opacity-only fade the specification describes.
  SEQUENCE  how long the panel held each stage, so the four seconds are the ones the theme
            asked for rather than the ones its refresh count implies.
  TIMING    the theme's own smoothstep fitted to the observed ink, which recovers the panel's
            real refresh rate and the moment the intro started, so the stretched or squeezed
            four seconds are a measurement and not an assumption.
  MASTER    the settled frame is the shipped artwork. Each pixel of the mark is compared against
            the composited master after the one brightness factor the renderer's colour path
            applies, which is fitted and reported rather than assumed; the mark is checked to be
            monochrome and at full strength; and its orientation is measured, so "upright" is a
            number and not an opinion.

A capture spans the whole boot, so it contains panel modes the splash never used: the
firmware's 640x480, the kernel's 720x400 text, and the text console that returns when
Plymouth releases the panel. Frames are therefore grouped by the size QEMU reported and
only the group the mark was actually drawn in is analysed; every frame in the capture is
still classified and printed, because an unexamined frame is an unmade claim.

Usage: boot-frames.py FRAMEDIR MASTER_PNG [--tolerance=N] [--geometry=WxH] [--table]
Exits non-zero if a verdict failed.
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pngio import png_pixels, png_size  # noqa: E402  - the shared stdlib decoder

# The theme's own constants, from plymouth/mori-bloom/mori-bloom.script. Duplicated here on
# purpose: a checker that read the values out of the script it is checking would agree with
# the script whatever it said.
MARK_CENTRE = 0.352
BLACK, OPEN, HOLD, RATE = 15, 130, 55, 50
RISE_SECONDS = (BLACK + OPEN) / float(RATE)          # 2.90 s to full opacity
HOLD_SECONDS = HOLD / float(RATE)                    # 1.10 s held at full opacity


def read_ppm_header(path):
    """(width, height) of a binary PPM, without reading its pixels."""
    with open(path, "rb") as handle:
        if handle.readline().strip() != b"P6":
            raise SystemExit("%s: not a binary PPM" % path)
        line = handle.readline()
        while line.startswith(b"#"):
            line = handle.readline()
        width, height = (int(part) for part in line.split())
    return width, height


def read_ppm(path):
    """(width, height, [rows of bytes]) for a binary P6 PPM."""
    with open(path, "rb") as handle:
        magic = handle.readline().strip()
        if magic != b"P6":
            raise SystemExit("%s: not a binary PPM" % path)
        line = handle.readline()
        while line.startswith(b"#"):
            line = handle.readline()
        width, height = (int(part) for part in line.split())
        handle.readline()                                     # maxval
        data = handle.read(width * height * 3)
    if len(data) != width * height * 3:
        raise SystemExit("%s: truncated (%d of %d bytes)" % (path, len(data), width * height * 3))
    stride = width * 3
    return width, height, [data[y * stride:(y + 1) * stride] for y in range(height)]


def read_stamps(path, count):
    """({index: seconds}, capture length in seconds).

    The harness writes one line per frame that differed from the frame before it, and a final
    comment carrying the number of polls and the moment the capture stopped; frames that were
    identical are absent, which is how a held frame is recognised.
    """
    stamps, end = {}, 0.0
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("#"):
                    for part in line.split():
                        if part.startswith("end="):
                            end = float(part[4:])
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    stamps[int(parts[0])] = float(parts[1])
    if not stamps:
        stamps = {index: index * 0.2 for index in range(count)}
        end = max(stamps.values()) if stamps else 0.0
    elif end <= max(stamps.values()):
        end = max(stamps.values()) + 1.0
    return stamps, end


def mark_box(width, height, native):
    """Where mori-bloom.script puts the mark, reproducing its size rule exactly.

    size = min(native, int(H * 0.55), int(W * 0.55)) floored at 64; centred horizontally;
    its centre at 0.352 of the panel height. Math.Int() truncates, so int() truncates here.
    """
    size = min(native, int(height * 0.55), int(width * 0.55))
    if size < 64:
        size = 64
    left = width // 2 - size // 2
    top = int(height * MARK_CENTRE - size / 2)
    return left, top, size


def sweep(path, box):
    """(panel ink, mark ink, outside-mark lit pixels) for one frame, without a pixel loop."""
    width, height, rows = read_ppm(path)
    left, top, size = box
    x0, x1 = left * 3, (left + size) * 3
    panel = 0
    outside = 0
    mark = 0
    for y, row in enumerate(rows):
        panel += sum(row)
        if y < top or y >= top + size:
            outside += len(row) - row.count(0)
            continue
        head, body, tail = row[:x0], row[x0:x1], row[x1:]
        mark += sum(body)
        outside += (len(head) - head.count(0)) + (len(tail) - tail.count(0))
    return panel, mark, outside, (width, height)


def lit_columns(rows, left=0, top=0, right=None, bottom=None):
    """The bounding box of anything non-black, in panel coordinates.

    Bounded so the master's own ink extent can be measured the same way as the panel's, which
    is what makes the geometry check a comparison rather than an assumption: the Bloom does not
    fill its square, so the lit box is smaller than the sprite box by the artwork's own margins.
    """
    height = len(rows)
    width = len(rows[0]) // 3
    right = width if right is None else right
    bottom = height if bottom is None else bottom
    ys = [y for y in range(top, min(bottom, height))
          if rows[y][left * 3:right * 3].count(0) != (right - left) * 3]
    if not ys:
        return None
    xs = []
    for x in range(left, min(right, width)):
        at = x * 3
        for y in range(ys[0], ys[-1] + 1):
            row = rows[y]
            if row[at] or row[at + 1] or row[at + 2]:
                xs.append(x)
                break
    return (xs[0], ys[0], xs[-1] - xs[0] + 1, ys[-1] - ys[0] + 1)


def smoothstep(x):
    return x * x * (3.0 - 2.0 * x)


def opacity(frame):
    """intro_opacity() from the theme, as a function of the refresh index."""
    if frame <= BLACK:
        return 0.0
    if frame >= BLACK + OPEN:
        return 1.0
    return smoothstep((frame - BLACK) / float(OPEN))


def fit_timeline(samples):
    """(rate, start, peak, residual) for observed (seconds, mark ink) pairs.

    The theme counts refreshes, so the wall-clock length of the sequence is however fast the
    renderer actually refreshed. Both the rate and the moment the intro began are unknown, so
    they are searched rather than assumed: for a candidate rate the model says what every
    sample should be, the brightest samples fix the peak, and the residual says how well it
    fitted. The best-fitting rate is the measured refresh rate.

    `samples` are (seconds, mark ink) with the first inked frame at zero, which is what the
    caller hands over. The intro's black stage runs before that frame, so the fitted start is
    expected to come out negative by about BLACK/rate seconds; a fit that lands on the edge of
    this window has not found the curve at all.
    """
    best = None
    for rate in range(2, 201):
        for hundredths in range(-300, 101):
            start = hundredths / 100.0
            # The peak is the settled ink level, taken from the samples the model puts at
            # full opacity; without any of them there is nothing to fit.
            settled = [ink for at, ink in samples if (at - start) * rate >= BLACK + OPEN]
            if not settled or len(samples) < 6:
                continue
            peak = sum(settled) / float(len(settled))
            if peak <= 0:
                continue
            residual = 0.0
            for at, ink in samples:
                model = peak * opacity((at - start) * rate)
                residual += (ink - model) ** 2
            residual /= float(len(samples))
            if best is None or residual < best[3]:
                best = (rate, start, peak, residual)
    return best


def harmonics(patch, size):
    """The mark's 4th angular harmonic, as (magnitude, phase).

    The Bloom is four petals, so the picture turns into itself under a 90-degree rotation and a
    plain comparison against the master cannot tell one quarter-turn from the next except
    through this term: it carries a phase of 4*theta, so a mark turned by d degrees moves it by
    4d and a mark seen in a mirror flips its sign. Measuring it is what lets "upright" be a
    number rather than a reading of a thumbnail.
    """
    cx = cy = (size - 1) / 2.0
    real = imag = 0.0
    for y in range(size):
        row = patch[y]
        dy = y - cy
        for x in range(size):
            value = row[x * 3]
            if not value:
                continue
            dx = x - cx
            r2 = dx * dx + dy * dy
            if r2 == 0:
                continue
            # (dx + i*dy)^4 / r^8 == e^(i*4*theta), scale-free.
            z_re, z_im = dx, dy
            for _ in range(3):
                z_re, z_im = z_re * dx - z_im * dy, z_re * dy + z_im * dx
            r4 = r2 * r2
            real += value * z_re / r4
            imag += value * z_im / r4
    return math.hypot(real, imag), math.atan2(imag, real)


def patch_of(rows, box):
    left, top, size = box
    x0, x1 = left * 3, (left + size) * 3
    return [rows[y][x0:x1] for y in range(top, top + size)]


def master_over_black(path, size):
    """The master as Plymouth would composite it onto #000000 at full opacity."""
    pixels = png_pixels(path)
    if pixels is None:
        raise SystemExit("%s: not a PNG this checker can read" % path)
    native = png_size(path)[0]
    if not native:
        raise SystemExit("%s: not a square PNG this checker can read" % path)
    rows = []
    for y in range(size):
        # Nearest source row/column. Exact at 1:1, which is the only case the pixel comparison
        # uses; a resampled panel is checked for shape, not for individual pixels.
        source_y = (y * native) // size
        row = bytearray(size * 3)
        for x in range(size):
            red, green, blue, alpha = pixels[source_y * native + (x * native) // size]
            row[x * 3] = red * alpha // 255
            row[x * 3 + 1] = green * alpha // 255
            row[x * 3 + 2] = blue * alpha // 255
        rows.append(bytes(row))
    return rows


def transfer(patch, master_rows, size, tolerance=1):
    """Comparing a captured mark against the composited master, allowing for the renderer's brightness.

    Returns (worst, outside, k, fitted_worst, fitted_outside, spread). The first two are the raw
    comparison against the file. `k` is the single multiplier that best explains the panel in terms
    of the master. The next two are the comparison after that multiplier, and `spread` is the widest
    gap between two channels of any one pixel, which is how "monochrome" is measured rather than
    asserted.

    The multiplier is not a fudge. Plymouth's DRM renderer composites the sprite through its own
    colour path, and on a real panel every pixel came out 0.987 times what the file says with
    nothing else changed - the shape, the position and the greys are untouched. Artwork that had
    been resampled, recoloured, re-centred, or left at the 0.45 a prompt dims the mark to does not
    fit one number, and the residual says so. That is the claim this check makes; the raw difference
    is printed beside it so the size of the renderer's path is on the record rather than hidden.
    """
    num = 0.0
    den = 0.0
    worst = 0
    outside = 0
    for y in range(size):
        a, b = master_rows[y], patch[y]
        for i in range(size * 3):
            num += a[i] * b[i]
            den += a[i] * a[i]
            delta = abs(a[i] - b[i])
            if delta > worst:
                worst = delta
            if delta > tolerance:
                outside += 1
    k = num / den if den else 0.0
    fitted_worst = 0
    fitted_outside = 0
    spread = 0
    for y in range(size):
        a, b = master_rows[y], patch[y]
        for x in range(size):
            channels = b[x * 3:x * 3 + 3]
            gap = max(channels) - min(channels)
            if gap > spread:
                spread = gap
            for i in range(3):
                delta = abs(int(round(k * a[x * 3 + i])) - channels[i])
                if delta > fitted_worst:
                    fitted_worst = delta
                if delta > tolerance:
                    fitted_outside += 1
    return worst, outside, k, fitted_worst, fitted_outside, spread


def main(argv):
    positional = [arg for arg in argv if not arg.startswith("--")]
    if len(positional) < 2:
        raise SystemExit(__doc__)
    frames_dir, master_path = positional[0], positional[1]
    tolerance = 1
    want_geometry = None
    show_table = "--table" in argv
    for arg in argv:
        if arg.startswith("--tolerance="):
            tolerance = int(arg.split("=", 1)[1])
        elif arg.startswith("--geometry="):
            want_geometry = tuple(int(v) for v in arg.split("=", 1)[1].lower().split("x"))

    names = sorted(name for name in os.listdir(frames_dir) if name.endswith(".ppm"))
    if not names:
        raise SystemExit("%s: no frames" % frames_dir)
    stamps, end = read_stamps(os.path.join(frames_dir, "stamps.txt"), len(names))

    master_width, master_height = png_size(master_path)
    if not master_width:
        raise SystemExit("%s: not a PNG this checker can read" % master_path)

    # Group by the mode the guest panel was actually in.
    groups = {}
    for index, name in enumerate(names):
        size = read_ppm_header(os.path.join(frames_dir, name))
        groups.setdefault(size, []).append((index, name))

    print("artwork %dx%d; %d changed frames between t=0.00 s and t=%.2f s"
          % (master_width, master_height, len(names), end))
    print()

    def peak_mark(size):
        """The most ink the mark ever reached at this panel size, counting only the frames where
        the mark is the subject of the picture. See classify() and DRAWN."""
        return max((r["mark"] for r in measured[size][1] if classify(r) in DRAWN), default=0)

    measured = {}
    for size, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        box = mark_box(size[0], size[1], master_width)
        rows = []
        for index, name in items:
            panel, mark, outside, _ = sweep(os.path.join(frames_dir, name), box)
            rows.append({"index": index, "name": name, "mark": mark, "outside": outside,
                         "panel": panel, "t": stamps.get(index, 0.0)})
        measured[size] = (box, rows)
        kinds = {"black": 0, "mark": 0, "subject": 0, "other": 0}
        for row in rows:
            kinds[classify(row)] += 1
        print("  panel %dx%d: %d frames, mark box %d,%d %d px; black %d, mark alone %d, "
              "mark with something else %d, no mark %d (mark ink up to %d)"
              % (size[0], size[1], len(rows), box[0], box[1], box[2],
                 kinds["black"], kinds["mark"], kinds["subject"], kinds["other"],
                 peak_mark(size)))

    # The splash geometry is the one the mark was drawn in, and the one it was drawn largest in.
    # A splash is drawn over many refreshes, so a mode with one or two frames of plausible ink
    # is not a splash: that is what a firmware banner or a blinking cursor looks like, and a
    # checker that accepted it would be measuring the boot instead of the animation.
    drawn = [size for size in measured
             if peak_mark(size) and sum(1 for r in measured[size][1] if classify(r) in DRAWN) >= 3]
    if not drawn:
        print()
        print("no frame in the capture shows the mark: at every panel size either most of the "
              "light was outside the box the theme draws in, which is what a text console looks "
              "like, or too few frames had ink in it to be an animation")
        return report(["NOTHING: the splash was never drawn on this panel. Check the guest's "
                       "probe output for the renderer plymouthd chose - if it is the text "
                       "plugin there is no DRM card for it, and no amount of measuring the "
                       "panel will produce a sequence (see artwork/boot-vm-prepare.sh)"])
    splash = max(drawn, key=lambda size: (peak_mark(size), size[0] * size[1]))
    box, rows = measured[splash]
    if want_geometry and want_geometry != splash:
        raise SystemExit("--geometry=%dxh but the mark was drawn at %dx%d"
                         % (want_geometry[0], want_geometry[1], splash[0], splash[1]))
    left, top, size = box
    one_to_one = size == master_width
    print()
    print("analysed panel %dx%d: mark box %d,%d %d px, drawn 1:1 %s"
          % (splash[0], splash[1], left, top, size,
             "yes" if one_to_one else "no (the panel resamples the artwork)"))
    if not one_to_one:
        print("         (a panel this size cannot show the shipped mark 1:1; boot-frames.py only "
              "asserts MASTER and exact GEOMETRY on one that can)")

    peak = peak_mark(splash)
    if show_table:
        print()
        print("    t (s)   kind   mark ink    outside ink   held (s)   frame")
        for i, row in enumerate(rows):
            held = (rows[i + 1]["t"] if i + 1 < len(rows) else end) - row["t"]
            print("  %7.2f   %-6s %11d %13d %10.2f   %s"
                  % (row["t"], classify(row), row["mark"], row["outside"], held, row["name"]))
    print()

    fails = []
    # The sequence is the contiguous run of frames in which the panel was showing the mark,
    # ending on the frame where the mark is complete. Nothing in that definition refers to what
    # this checker then goes on to assert about the run, so a mark that dims, or a second piece
    # of artwork drawn beside it, is a failure rather than a frame that gets left out.
    settled = max(range(len(rows)), key=lambda i: (rows[i]["mark"] == peak, -i))
    start = settled
    while start > 0 and classify(rows[start - 1]) in DRAWN:
        start -= 1
    window = rows[start:settled + 1]
    outside_window = rows[:start] + rows[settled + 1:]

    # FIELD
    stray = [row for row in window if row["outside"]]
    if stray:
        fails.append("FIELD: %d frames of the sequence drew lit pixels outside the mark's box "
                     "(at t=%s)" % (len(stray), ", ".join("%.2f" % r["t"] for r in stray[:6])))
        print("FIELD   FAIL  lit pixels outside the mark at t=%s"
              % ", ".join("%.2f" % r["t"] for r in stray[:6]))
    else:
        print("FIELD   ok    in all %d frames of the sequence every pixel outside the mark was "
              "#000000; the %d frames at this size outside the sequence are the kernel and the "
              "console, listed above" % (len(window), len(outside_window)))

    # RISE
    ink = [row["mark"] for row in window]
    dips = [(window[i]["t"], ink[i - 1], ink[i]) for i in range(1, len(ink)) if ink[i] < ink[i - 1]]
    held = (rows[settled + 1]["t"] if settled + 1 < len(rows) else end) - rows[settled]["t"]
    if dips:
        fails.append("RISE: the mark dimmed %d times, so it is not an opacity-only fade" % len(dips))
        print("RISE    FAIL  dimmed at t=%s" % ", ".join("%.2f" % d[0] for d in dips[:6]))
    else:
        print("RISE    ok    ink rose monotonically from the first drawn frame to the settled one "
              "and the settled frame then held the panel for %.2f s" % held)

    # SEQUENCE
    rise_seconds = rows[settled]["t"] - window[0]["t"]
    first_ink = next((row["t"] for row in window if row["mark"]), rows[settled]["t"])
    print("SEQUENCE first mark ink at t=%.2f s, complete at t=%.2f s (%.2f s of rise), held to "
          "t=%.2f s; the theme asks for %.2f s of rise and %.2f s held"
          % (first_ink, rows[settled]["t"], rise_seconds, rows[settled]["t"] + held,
             RISE_SECONDS, HOLD_SECONDS))
    if rise_seconds < RISE_SECONDS * 0.6:
        fails.append("SEQUENCE: the mark reached full ink in %.2f s, not the %.2f s the theme's "
                     "curve needs at %.0f refreshes/s" % (rise_seconds, RISE_SECONDS, RATE))
    if held < HOLD_SECONDS * 0.6:
        fails.append("SEQUENCE: the settled mark held for only %.2f s, less than the %.2f s the "
                     "theme's final stage runs" % (held, HOLD_SECONDS))

    # TIMING
    # Re-based on the first inked frame: the capture clock starts at power-on and the splash
    # begins whenever the boot reached it, and neither has anything to do with the theme's own
    # 200 refreshes.
    drawn = [(row["t"], row["mark"]) for row in window if row["mark"]]
    samples = [(at - drawn[0][0], ink) for at, ink in drawn] if drawn else []
    fit = fit_timeline(samples)
    if fit:
        rate, start_at, fitted_peak, residual = fit
        total = (BLACK + OPEN + HOLD) / float(rate)
        print("TIMING  the theme's own curve fitted: %.1f refreshes/s from t=%.2f s, residual "
              "%.3f%% of peak" % (rate, start_at, 100.0 * residual ** 0.5 / fitted_peak))
        print("        so the theme's %d refreshes ran %.2f s on this panel (200 refreshes at "
              "the nominal %.0f/s is 4.00 s)" % (BLACK + OPEN + HOLD, total, RATE))
        if abs(rate - RATE) > RATE * 0.25:
            print("        note: Plymouth's nominal %d/s was not met here; the theme counts "
                  "refreshes, so a renderer this slow stretches the sequence" % RATE)
    else:
        fails.append("TIMING: too few frames in the rise to fit the theme's curve")
        print("TIMING  FAIL  too few samples in the rise to fit a refresh rate")

    # The settled frame is the last frame of the sequence, which is the claim being tested.
    settle_name = rows[settled]["name"]
    _, _, panel_rows = read_ppm(os.path.join(frames_dir, settle_name))
    master_rows = master_over_black(master_path, size)
    master_ink = lit_columns(master_rows, right=size, bottom=size)

    # GEOMETRY
    lit = lit_columns(panel_rows, left=0, top=0, right=splash[0], bottom=splash[1])
    want = (left + master_ink[0], top + master_ink[1], master_ink[2], master_ink[3])
    if lit is None:
        fails.append("GEOMETRY: the settled frame shows nothing")
        print("GEOMETRY FAIL  the settled frame is empty")
    elif not one_to_one:
        print("GEOMETRY not asserted: the mark was resampled to %d px, which moves its ink edge "
              "by more than the checker can attribute to the theme's rule" % size)
    else:
        near = all(abs(a - b) <= 1 for a, b in zip(lit, want))
        print("GEOMETRY %s  lit ink region %d,%d %dx%d; the theme's rule and the artwork's own "
              "extent give %d,%d %dx%d" % ("ok   " if near else "FAIL", lit[0], lit[1], lit[2],
                                           lit[3], want[0], want[1], want[2], want[3]))
        print("        the sprite box is %d,%d %d px, and the master's ink occupies "
              "%d,%d %dx%d of it" % (left, top, size, *master_ink))
        if not near:
            fails.append("GEOMETRY: the mark was drawn at %d,%d %dx%d, not at %d,%d %dx%d "
                         "where the theme's rule and the artwork put it" % (*lit, *want))

    # MASTER, and the orientation measurement that goes with it.
    frame_patch = patch_of(panel_rows, box)
    if one_to_one:
        worst, outside, k, fitted_worst, fitted_outside, spread = transfer(
            frame_patch, master_rows, size, tolerance)
        full_strength = 0.95 <= k <= 1.05
        exact = fitted_outside == 0 and spread == 0 and full_strength
        print("MASTER  %s  the settled mark is the shipped artwork times one number, %.4f, and "
              "after that %d of %d pixels still differ by more than +/- %d (worst %d)"
              % ("ok   " if exact else "FAIL", k, fitted_outside, size * size, tolerance,
                 fitted_worst))
        print("        against the file as it stands: worst channel difference %d, %d pixels "
              "outside +/- %d - that is the renderer's colour path, uniform over the mark"
              % (worst, outside, tolerance))
        print("        monochrome: the widest gap between two channels of one pixel is %d" % spread)
        print("        full strength: %.1f%% of the master, not the %.0f%% a prompt dims the mark to"
              % (100.0 * k, 45.0))
        if fitted_outside:
            fails.append("MASTER: %d pixels of the settled mark are not the artwork even after the "
                         "renderer's single brightness factor (%.4f)" % (fitted_outside, k))
        if spread:
            fails.append("MASTER: the mark is not monochrome - two channels of one pixel differ by "
                         "%d" % spread)
        if not full_strength:
            fails.append("MASTER: the settled mark is at %.1f%% of the artwork's brightness, so it "
                         "is not the mark at full strength" % (100.0 * k))
    else:
        print("MASTER  not comparable pixel for pixel: the panel takes the mark at %d px from a "
              "%d px master, so only its shape is checked here" % (size, master_width))

    magnitude, phase = harmonics(frame_patch, size)
    reference = harmonics(master_rows, size)
    print("SHAPE   mark's 4th harmonic: phase %+0.3f rad, magnitude %.3g; the master's phase "
          "%+0.3f rad, magnitude %.3g" % (phase, magnitude, reference[1], reference[0]))
    delta = (phase - reference[1] + math.pi) % (2 * math.pi) - math.pi
    degrees = math.degrees(delta) / 4.0
    print("        the settled mark is %+.2f degrees off the master's upright, and a mirrored "
          "mark would put the phase at %+.3f rad instead" % (degrees, -reference[1]))
    if abs(degrees) > 1.5 or magnitude < 0.5 * reference[0]:
        fails.append("SHAPE: the settled mark is rotated %+.1f degrees from the master, or its "
                     "four-fold symmetry has been broken (magnitude %.3g against %.3g)"
                     % (degrees, magnitude, reference[0]))

    return report(fails)


def classify(row):
    """What a frame shows, by where its light is.

    "mark" is the splash as specified: everything lit is inside the mark's box. "subject" is a
    frame where the mark is still the subject - most of the panel's light is in its box - but
    something else is being drawn too, which is exactly what a progress hairline or a message
    looks like. "other" is a frame the mark is not in, which is what a text console looks like.
    The distinction is a property of the frame, not of the theme, and it is what stops the
    kernel's own screen from being measured as if it were the splash.
    """
    if row["panel"] == 0:
        return "black"
    if row["outside"] == 0:
        return "mark"
    if row["mark"] * 2 >= row["panel"]:
        return "subject"
    return "other"


DRAWN = ("mark", "subject")


def report(fails):
    print()
    if fails:
        for problem in fails:
            print("FAIL %s" % problem)
        return 1
    print("ok: the captured boot splash is the mark, alone on black, rising for the theme's own "
          "curve and holding, upright, and it is the shipped artwork")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
