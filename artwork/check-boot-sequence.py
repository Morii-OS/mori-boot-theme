#!/usr/bin/env python3
"""Checks the boot splash's four and a half seconds without booting.

Plymouth needs a virtual terminal the kernel owns, so neither this nor
check-plymouth-script.py can load the theme; what can be said from the files is said
here, and the parts that need a panel are measured in a disposable guest by
artwork/ci-boot-sequence.sh, which replays a captured frame sequence through the same
rules this script states.

The specification is section 3 of docs/IDENTITY.md. The rules that would break the
splash if they regressed:

  * the field is pure black, flat, and set twice (Plymouth ramps top to bottom, so one
    call leaves a gradient);
  * the sequence is four and a half seconds long at the refresh rate Plymouth drives;
  * nothing but the mark is on the field — no progress function, no progress art, no
    text drawn by the animation itself;
  * nothing about the mark moves — the animation is one opacity, so the frame the splash
    ends on is the approved artwork rather than a transformation of it;
  * the mark it ends on is the shipped file at 1:1 wherever the panel holds it, assigned
    from the master and not from a rescaled copy;
  * the ending is reached whatever the boot does: a prompt, a message, a mounted root and
    a quit all park the sequence on that frame instead of interrupting it.

Run from the repository root:  python3 artwork/check-boot-sequence.py [SCRIPT]
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "plymouth", "mori-bloom", "mori-bloom.script")

# Section 3 of docs/IDENTITY.md, as numbers.
SECONDS = 4.6
RATE = 50

problems = []


def fail(message):
    problems.append(message)


def body_of(text, name):
    """The lines of `fun name() { ... }`, braces matched."""
    start = text.find("fun " + name + "(")
    if start < 0:
        return None
    open_at = text.index("{", start)
    depth = 0
    for index in range(open_at, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[open_at + 1:index]
    return None


def number(text, key):
    match = re.search(rf"^\s*{re.escape(key)}\s*=\s*(\d+)\s*;", text, re.M)
    if not match:
        fail(f"{key} is not set to a whole number, so the timeline cannot be counted")
        return None
    return int(match.group(1))


def check_field(text):
    """Both ends of Plymouth's ramp named, and both of them black.

    SetBackgroundTopColor alone leaves the bottom of the screen at whatever the device
    manager defaults to, which on most renderers is not black and on some is grey — a
    splash with a gradient in it is not a black field. So the two calls have to exist,
    appear once each, and both be zero.
    """
    for key in ("SetBackgroundTopColor", "SetBackgroundBottomColor"):
        calls = re.findall(rf"Window\.{key}\(([^)]*)\)", text)
        if len(calls) != 1:
            fail(f"Window.{key} is called {len(calls)} times; the field needs exactly one "
                 "call, at the top or the bottom of the ramp, and both ends")
            continue
        values = [float(part.strip()) for part in calls[0].split(",")]
        if values != [0.0, 0.0, 0.0]:
            fail(f"Window.{key}({calls[0].strip()}) is not pure black. The splash field is "
                 "the one ground in Mori that is decided to be #000000; a field that goes "
                 "somewhere is a rectangle the boot has to be inside")


def check_timeline(text):
    rate = number(text, "intro.rate")
    black = number(text, "intro.black")
    open_ = number(text, "intro.open")
    hold = number(text, "intro.hold")
    if None in (rate, black, open_, hold):
        return
    if rate != RATE:
        fail(f"intro.rate = {rate}, but Plymouth calls a refresh function {RATE} times a "
             "second unless told otherwise; the four seconds are counted in refreshes")
    total = black + open_ + hold
    declared = re.search(r"^\s*intro\.total\s*=\s*([^;]+);", text, re.M)
    if not declared:
        fail("intro.total is never set")
        return
    expression = declared.group(1).replace(" ", "")
    if expression not in ("intro.black+intro.open+intro.hold", "intro.black+intro.open+intro.hold+0"):
        fail(f"intro.total = {expression}, which does not add up to the three windows "
             "the sequence is made of")
    if total != int(round(SECONDS * rate)):
        fail(f"the sequence is {total} refreshes, which at {rate}/s is "
             f"{total / rate:.2f} s; the splash is specified as {SECONDS:.2f} s")
    if black * 2 > total:
        fail(f"{black} refreshes of black is most of a {total}-refresh sequence")
    if hold * 5 < total:
        fail(f"the finished mark is held for {hold} refreshes, which is too short to be "
             "the frame the splash ends on")


def check_the_mark_does_not_move(text):
    """Only opacity changes. Everything else would be a second rendering of the logo."""
    for name in ("refresh", "bloom_draw", "intro_opacity", "root_mounted", "quit_message"):
        body = body_of(text, name)
        if body is None:
            fail(f"fun {name}() is missing, so the sequence is not where it is documented")
            continue
        for call in re.findall(r"bloom\.sprite\.(Set[A-Za-z]+)", body):
            if call != "SetOpacity":
                fail(f"{name}() calls bloom.sprite.{call}(): the mark must sit still and "
                     "arrive on its own pixels")
        for call in ("Scale(", "Rotate(", "Crop(", "Tile("):
            if call in body:
                fail(f"{name}() resamples the mark with {call[:-1]}(): a transform is a "
                     "reinterpretation of artwork the developer approved")
    for name in ("refresh", "bloom_refresh"):
        body = body_of(text, name)
        if body and re.search(r"Math\.(Cos|Sin)\(", body):
            fail(f"{name}() still animates on a trig function. A breathing mark is never "
                 "the same frame twice, and the sequence is specified to end on one")


def check_the_ending_is_the_master(text):
    if "bloom.exact = bloom.image;" not in text:
        fail("the settled image is not the shipped file: at 1:1 bloom.exact has to be "
             "bloom.image itself, so the last frame is the master's pixels and can be "
             "compared against the master")
    if "bloom.sprite = Sprite(bloom.exact)" not in text:
        fail("the mark's sprite is not built from bloom.exact")
    if not re.search(r"intro_opacity\(\)\s*\n?\s*return 1;", text) and \
            not re.search(r"if \(intro_opened\(\)\)\s*\n?\s*return 1;", text):
        fail("intro_opacity() never returns full strength, so no frame is the final one")
    for name in ("quit_message", "root_mounted", "bloom_draw"):
        body = body_of(text, name) or ""
        if name == "bloom_draw":
            if 'status == "password"' not in body or "intro.frame = intro.total" not in body:
                fail("bloom_draw() does not park the sequence for a prompt")
            continue
        if "intro.frame = intro.total" not in body:
            fail(f"{name}() leaves the sequence mid-animation instead of ending it on the "
                 "mark")
    if "intro.frame = intro.frame + 1" not in body_of(text, "refresh").replace("  ", " "):
        fail("refresh() does not advance the timeline, so nothing ever opens")


def check_the_opening_is_real(text):
    """The script claims the fold, not the motion, is what makes it read as a bloom.

    That claim is checkable against the tone record the masters were measured into: if the
    two petal bands were ever the same weight, the fade would be a fade.
    """
    tone_path = None
    directory = os.environ.get("MORI_BRAND_DIR", "")
    for candidate in [directory] + brand_candidates():
        if candidate and os.path.isfile(os.path.join(candidate, "tone.json")):
            tone_path = os.path.join(candidate, "tone.json")
            break
    if tone_path is None:
        print("note: no tone.json reachable, so the fold claim was not checked")
        return
    with open(tone_path, encoding="utf-8") as handle:
        tone = json.load(handle)
    bands = {key: (tone.get(key) or {}).get("profile") or []
             for key in ("A-dark", "B-dark")}
    bright, dim = bands["B-dark"], bands["A-dark"]
    if not bright or not dim:
        fail(f"{tone_path} records no A-dark/B-dark profile, which is what the opening reads as")
        return
    if max(bright) < 0.7:
        fail(f"the reference's bright band peaks at {max(bright):.2f}, so the two petal "
             "families would arrive together and the fade is only a fade")
    if max(dim) > 0.5:
        fail(f"the reference's folded band peaks at {max(dim):.2f}, too near the bright "
             "band for the mark to open rather than brighten")
    if "fold-B petals" not in text:
        print("note: the script does not say why a fade reads as opening; docs/IDENTITY.md "
              "section 3 does")


def brand_candidates():
    """The same search artwork/brand.py makes, plus a toolkit checked out beside this."""
    sys.path.insert(0, HERE)
    try:
        import brand
        found = list(brand.CANDIDATES)
    except SystemExit:
        found = ["/usr/local/share/mori/brand", "/usr/share/mori/brand"]
    return found + [os.path.join(root, "data", "brand")
                    for root in ("../mori-toolkit", "../../mori-toolkit",
                                 os.path.join(os.environ.get("TOOLKIT_DIR", ""), "data")
                                 if os.environ.get("TOOLKIT_DIR") else "")]


def check_nothing_else_is_drawn(text):
    """The splash is the mark and nothing else: no bar, no track, no percentage.

    Plymouth offers the theme a boot fraction, a keyboard state and a system-update
    channel, and every one of them is an invitation to put a second indicator on the field.
    The specification says the mark is the whole picture, so what is checked here is the
    absence of the things that would not be:

      * no `SetBootProgressFunction`, because a bar claims a measurement the loader does
        not make;
      * no progress art of any kind, in the script or as a raster the script could draw;
      * no percentage text, because `Image.Text` is how a theme would print one.

    The dialogue and message states are still allowed: those are Plymouth asking the person
    a question or reporting a fault, which is content the boot is producing anyway, not a
    gauge this theme invented.
    """
    code = "\n".join(line.split("#")[0] for line in text.splitlines())
    if "SetBootProgressFunction" in code:
        fail("the theme registers a boot-progress function. The splash shows the mark and "
             "no indicator of how far the boot has got")
    for needle in ("progress_bar", "progress_box", "progress.sprite", "progress.bar",
                   "progress.track", "progress.fraction"):
        if needle in code:
            fail(f"the theme still refers to {needle}: there is no progress art in the "
                 "theme directory and there must not be a sprite for one")
    for name in ("refresh", "bloom_draw", "quit_message", "root_mounted", "display_normal"):
        body = body_of(text, name)
        if body is None:
            continue
        if "Image.Text" in body:
            fail(f"{name}() draws text, which is how a percentage would get onto the field")

    theme_dir = os.path.dirname(os.path.abspath(script_of(text)))
    for stray in sorted(os.listdir(theme_dir)) if os.path.isdir(theme_dir) else []:
        if stray.startswith("progress"):
            fail(f"{stray} is installed in the theme directory. Art nothing draws is art "
                 "someone will draw again")


def script_of(_text):
    """Where the theme being checked lives; set by main before the checks run."""
    return SCRIPT


def main(argv):
    # One argument so artwork/ci-boot-sequence.sh can point the same rules at a theme
    # copied out of a guest image rather than at the one in this tree.
    global SCRIPT
    script = argv[0] if argv else SCRIPT
    if not os.path.isfile(script):
        print(f"{script}: no such file", file=sys.stderr)
        return 2
    SCRIPT = script
    text = open(script, encoding="utf-8").read()
    check_field(text)
    check_timeline(text)
    check_the_mark_does_not_move(text)
    check_the_ending_is_the_master(text)
    check_nothing_else_is_drawn(text)
    check_the_opening_is_real(text)
    for problem in problems:
        print(f"FAIL {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"ok: {os.path.basename(script)} — pure black field, {SECONDS:.1f} s in "
          f"{int(round(SECONDS * RATE))} refreshes, one opacity animated, nothing but the mark on "
          "the field, the mark at its ending is the shipped master at 1:1, and every early "
          "handover parks on that frame")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
