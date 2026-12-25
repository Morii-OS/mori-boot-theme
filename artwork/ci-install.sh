#!/usr/bin/env bash
# What the artwork needs in a bare Debian container: a renderer, a pixel
# inspector and git, which the determinism checks diff against.
set -Eeuo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends \
  ca-certificates git python3 librsvg2-bin imagemagick
