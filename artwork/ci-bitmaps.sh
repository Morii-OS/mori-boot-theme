#!/usr/bin/env bash
# Renders the committed bitmaps again and checks the result against the sizes in
# docs/IDENTITY.md.
#
# Byte equality is deliberately not required: rsvg-convert's anti-aliasing and
# text metrics change with librsvg, and a check that fails on every Debian
# point release is a check that gets deleted. What has to hold is that the
# renderer runs, writes every expected file, and writes it at the specified
# size - which is what artwork/check-assets.py measures next.
set -Eeuo pipefail

cd "$(dirname "$0")/.."
python3 artwork/render.py
git add -A -- plymouth grub
if git diff --cached --quiet -- plymouth grub; then
  echo "ok: the committed bitmaps are byte-identical to a fresh render"
else
  echo "rendered again with a different librsvg; pixel differences, sizes checked:"
  git --no-pager diff --cached --stat -- plymouth grub
fi
git reset -q -- plymouth grub
git checkout -q -- plymouth grub
python3 artwork/check-assets.py
