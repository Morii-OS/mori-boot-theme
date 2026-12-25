#!/usr/bin/env bash
# The committed SVG masters must be exactly what generate-svg.py writes.
#
# This is a byte comparison, and it is safe as one: the masters are plain
# Python string formatting, so no library version is involved. The PNGs are not
# checked this way, because rsvg's output does move between releases.
set -Eeuo pipefail

cd "$(dirname "$0")/.."
python3 artwork/generate-svg.py
if ! git diff --exit-code -- artwork/svg; then
  echo "artwork/svg is not what artwork/generate-svg.py produces." >&2
  echo "Run: python3 artwork/generate-svg.py   and commit the result." >&2
  git --no-pager diff --stat -- artwork/svg >&2
  exit 1
fi
echo "ok: $(git ls-files artwork/svg | wc -l) vector masters regenerate identically"
