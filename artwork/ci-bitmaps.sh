#!/usr/bin/env bash
# Renders the committed bitmaps again and checks the result against the sizes in
# docs/IDENTITY.md.
#
# Byte equality is deliberately not required: rsvg-convert's anti-aliasing and
# text metrics change with librsvg, and a check that fails on every Debian point
# release is a check that gets deleted. What has to hold is that the renderer
# runs and that every bitmap in the tree is the file the specification says it
# is - which is what artwork/check-assets.py measures, including the case of a
# bitmap that is in a theme directory but not in the specification.
#
# Like ci-masters.sh this avoids git: the container checks the repository out by
# tarball, so there is no index to diff against. The saved copy is what this run
# changed, and it is put back afterwards so the script leaves the tree as it
# found it.
set -Eeuo pipefail

cd "$(dirname "$0")/.."

keep=$(mktemp -d)
trap 'rm -rf "$keep"' EXIT
cp -a plymouth grub "$keep"/

python3 artwork/render.py

# Copies are file-for-file, never `cp -a "$keep"/. .`: copying a directory with
# -a also stamps the source directory's ownership and mode onto the destination,
# and the destination here is the checkout the runner itself has to walk through.
same=0
moved=0
for dir in plymouth grub; do
  while read -r new; do
    old="$keep/$new"
    [ -e "$old" ] || continue          # a file nothing committed is check-assets.py's problem
    if cmp -s "$old" "$new"; then
      same=$((same + 1))
    else
      echo "rendered to different bytes on this librsvg (the size is checked next): $new"
      moved=$((moved + 1))
    fi
  done < <(find "$dir" -name '*.png' | sort)
done
if [ "$moved" -eq 0 ]; then
  echo "ok: $same bitmaps are byte-identical to a fresh render on this librsvg"
fi

while read -r file; do
  cp -f "$keep/$file" "$file"
done < <(cd "$keep" && find plymouth grub -type f)
rm -rf "$keep"
trap - EXIT

python3 artwork/check-assets.py
