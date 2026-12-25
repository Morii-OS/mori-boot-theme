#!/usr/bin/env bash
# Every file the workflow runs by path must be executable.
#
# This bit the artwork twice: a `.sh` in the Mori CI repository and
# check-plymouth-script.py here were committed 100644, and the step died with
# "Permission denied" and exit 126 in the container while passing on the laptop,
# where the file had been chmod'ed by hand and never committed. A step that fails
# for a reason unrelated to the artwork is a step whose result says nothing.
set -Eeuo pipefail

cd "$(dirname "$0")/.."

# Only the bare by-path invocations, in this repository's own directory names.
# `mori-packaging/...` is the other checkout; its modes are that repository's
# business. Multi-line `run: |` blocks are not invocations of a committed file.
paths=$(awk '$1 == "run:" {print $2}' .github/workflows/build.yml \
  | grep -E '^(mori-boot-theme/)?(artwork|scripts)/[A-Za-z0-9._-]+\.(sh|py)$' \
  | sed 's|^mori-boot-theme/||' | sort -u)

if [ -z "$paths" ]; then
  echo "ci-modes.sh found no scripts invoked by path in the workflow, which is not right" >&2
  exit 1
fi

failed=0
for path in $paths; do
  if [ ! -e "$path" ]; then
    echo "$path: the workflow runs this, but it is not in the repository" >&2
    failed=1
  elif [ ! -x "$path" ]; then
    echo "$path: mode $(stat -c %a "$path"), not executable, so the container step gets exit 126" >&2
    failed=1
  elif [ -z "$(head -1 "$path" | grep '^#!' || true)" ]; then
    echo "$path: executable but has no interpreter line" >&2
    failed=1
  fi
done
[ "$failed" -eq 0 ] || { echo "Fix with: git update-index --chmod=+x <file>" >&2; exit 1; }

echo "ok: the $(echo "$paths" | wc -l) scripts this workflow runs by path are executable and name an interpreter"
