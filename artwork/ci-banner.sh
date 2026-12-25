#!/usr/bin/env bash
# The fastfetch banner is generated, not typed, so CI regenerates it and checks
# it is stable and non-empty. The committed copy lives in mori-packaging's ISO
# includes; this is the same output, and the sizes below are the grid the
# renderer is asked for.
set -Eeuo pipefail

cd "$(dirname "$0")/.."
python3 artwork/fastfetch-logo.py 16 > /tmp/banner-a.txt
python3 artwork/fastfetch-logo.py 16 > /tmp/banner-b.txt
cmp /tmp/banner-a.txt /tmp/banner-b.txt
lines=$(wc -l < /tmp/banner-a.txt)
# Width of what the terminal draws, not of the file: $1..$5 are colour codes
# that consume no column.
columns=$(sed 's/\$[0-9]//g' /tmp/banner-a.txt | awk '{ print length($0) }' | sort -n | tail -1)
if [[ "$lines" -ne 16 || "$columns" -gt 32 ]]; then
  echo "banner is ${lines}x${columns}, expected 16 rows no wider than 32" >&2
  exit 1
fi
if ! grep -q "@" /tmp/banner-a.txt; then
  echo "banner has no outline: the bloom did not render" >&2
  exit 1
fi
echo "ok: banner renders deterministically, ${lines} rows x ${columns} columns"
