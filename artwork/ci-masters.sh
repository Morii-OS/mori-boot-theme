#!/usr/bin/env bash
# The committed SVG masters must be exactly what generate-svg.py writes.
#
# Compared with cmp rather than with git diff, on purpose. The job runs in a
# bare Debian container, and actions/checkout has no git on PATH there, so it
# fetches the repository as a tarball and leaves no .git behind - "To create a
# local Git repository instead, add Git 2.18 or higher to the PATH". A check
# built on git diff then dies with usage text (exit 129) instead of reporting on
# the artwork. Nothing about this check needs an index: the tree that was
# checked out *is* the committed state.
#
# The baseline is therefore the directory as found. The check still has teeth,
# because generate-svg.py prints the masters it wrote - a file sitting in
# artwork/svg that the generator does not write is reported, even though there is
# no index to call it untracked.
#
# Byte equality is safe for the masters because they are Python string formatting
# with no library in the path. The PNGs are not checked this way, in
# ci-bitmaps.sh, because rsvg's output does move between releases.
set -Eeuo pipefail

cd "$(dirname "$0")/.."

src=artwork/svg
keep=$(mktemp -d)
wrote=$(mktemp)
trap 'rm -rf "$keep" "$wrote"' EXIT
cp -a "$src"/. "$keep"/

python3 artwork/generate-svg.py | awk '{print $1}' | sort > "$wrote"

failed=0
while read -r name; do
  [ -e "$src/$name" ] || { echo "generate-svg.py did not write $src/$name" >&2; failed=1; }
done < "$wrote"
( cd "$src" && ls *.svg ) | sort > "$keep/listed"
while read -r name; do
  grep -qx "$name" "$wrote" || { echo "stray file in $src, not written by the generator: $name" >&2; failed=1; }
done < "$keep/listed"

count=0
for name in $(cat "$wrote"); do
  count=$((count + 1))
  cmp -s "$keep/$name" "$src/$name" || {
    echo "artwork/svg/$name is not what artwork/generate-svg.py produces" >&2
    failed=1
  }
done

if [ "$failed" -ne 0 ]; then
  echo "Regenerate and commit: python3 artwork/generate-svg.py" >&2
  exit 1
fi
echo "ok: $count vector masters regenerate byte-identically, and the generator is the only thing that wrote them"
