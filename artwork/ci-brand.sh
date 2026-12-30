#!/usr/bin/env bash
# The masters this repository renders from must be mori-toolkit's, and complete.
#
# This is what replaced ci-masters.sh. Until 1.4 the boot theme kept its own SVG masters
# in artwork/svg and a generator that wrote them, and the check was that the committed
# files matched that generator. That proved the wrong thing: it could not notice that the
# mark here - four elliptical petals at 0, 90, 180 and 270 degrees under a sage radial
# gradient - was not the mark the developer approved, which is a 2x2 of rounded-square
# petals with a diagonal tone pairing. The artwork was reproducible and wrong.
#
# So the masters moved to mori-toolkit, which owns the identity, and what is checked here
# is that this repository is rendering from them: the directory resolves, every file
# render.py and fastfetch-logo.py name is there, the geometry record carries the numbers
# the renderer reads, and the search order in artwork/brand.py still matches the one in
# the toolkit's resolver - because a splash that finds a different directory from the one
# the running desktop finds is the old bug with a new shape.
#
# Like the other ci- scripts this avoids git: the container checks the repository out by
# tarball, so there is no index to diff against.
set -Eeuo pipefail

cd "$(dirname "$0")/.."

masters=${MORI_BRAND_DIR:-}
if [ -z "$masters" ]; then
  for candidate in /usr/local/share/mori/brand /usr/share/mori/brand \
                   ../mori-toolkit/data/brand ../../mori-toolkit/data/brand; do
    if [ -f "$candidate/geometry.json" ]; then masters=$candidate; break; fi
  done
fi
if [ -z "$masters" ]; then
  echo "no Mori Bloom masters: set MORI_BRAND_DIR, install mori-toolkit, or check out" \
       "Morii-OS/mori-toolkit beside this repository" >&2
  exit 1
fi
echo "brand directory: $masters"

failed=0
for name in geometry.json tone.json \
            mori-bloom.svg mori-bloom-dark.svg mori-bloom-light.svg \
            mori-bloom-symbolic.svg mori-bloom-symbolic-dark.svg mori-bloom-symbolic-light.svg \
            mori-bloom-micro.svg mori-bloom-micro-dark.svg mori-bloom-micro-light.svg; do
  if [ ! -s "$masters/$name" ]; then
    echo "$masters/$name is missing or empty" >&2
    failed=1
  fi
done

# The numbers render.py reads, and the ink each master promises its name.
python3 - "$masters" <<'PY' || failed=1
import json, os, re, sys

where = sys.argv[1]
geometry = json.load(open(os.path.join(where, "geometry.json")))
TONE_MASTERS = ("mori-bloom.svg", "mori-bloom-dark.svg", "mori-bloom-light.svg")
missing = [key for key in ("canvas", "petalW", "petalH", "gutterX", "gutterY",
                           "sideRadius", "innerRadius", "markW", "markH")
           if key not in geometry]
if missing:
    sys.exit("geometry.json has no " + ", ".join(missing))
for name, ink in (("mori-bloom-dark.svg", "#FFFFFF"), ("mori-bloom-light.svg", "#000000"),
                  ("mori-bloom-symbolic-dark.svg", "#FFFFFF"),
                  ("mori-bloom-symbolic-light.svg", "#000000"),
                  ("mori-bloom-micro-dark.svg", "#FFFFFF"),
                  ("mori-bloom-micro-light.svg", "#000000")):
    body = open(os.path.join(where, name), encoding="utf-8").read()
    if f'fill="{ink}"' not in body:
        sys.exit(f"{name}: no fill=\"{ink}\", so its name does not say what it draws with")
    # A group fill is a promise; a gradient stop is what actually paints. SVG's default
    # stop colour is black, so a fold that names only stop-opacity rasterises black and
    # the light-ink master this repository renders logo.png from becomes invisible on the
    # splash's black field. mori-toolkit's check-identity.py says the same thing where the
    # masters live; saying it here is what stops the boot theme learning about it last.
    stops = re.findall(r"<stop\b[^>]*/?>", body)
    if name in TONE_MASTERS:
        want = "currentColor" if name == "mori-bloom.svg" else ink
        if not stops:
            sys.exit(f"{name}: a tone master with no fold is not the measured mark")
        if any(f'stop-color="{want}"' not in stop for stop in stops):
            sys.exit(f"{name}: a fold stop with no stop-color=\"{want}\" paints black")
    elif stops:
        sys.exit(f"{name}: a flat master carries no fold gradient at panel size")

# artwork/brand.py's search order against the toolkit's resolver, when the toolkit is
# beside this checkout. Nothing here fails if it is not: the installed paths above are
# the ones a build host actually has.
resolver = None
for candidate in ("../mori-toolkit", "../../mori-toolkit", os.environ.get("TOOLKIT_DIR", ".")):
    path = os.path.join(candidate, "src", "ui", "branding.cpp")
    if os.path.isfile(path):
        resolver = path
        break
if resolver:
    import re

    source = open(resolver, encoding="utf-8").read()
    installed = [d for d in re.findall(r'out\.push_back\("(/[^"]+)"\)', source)
                 if "/mori/brand" in d]
    sys.path.insert(0, "artwork")
    import brand

    missing = [d for d in installed if d not in brand.CANDIDATES]
    if missing:
        sys.exit("the toolkit resolves " + ", ".join(missing)
                 + ", which artwork/brand.py does not look in")
    print(f"ok: artwork/brand.py covers every installed location in {resolver}")
else:
    print("note: no mori-toolkit checkout beside this one, so the search orders were not compared")
PY

[ "$failed" -eq 0 ] || exit 1
echo "ok: the Mori Bloom masters resolve, are complete, and carry the geometry and ink the renderers read"
