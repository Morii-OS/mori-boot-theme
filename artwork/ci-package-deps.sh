#!/usr/bin/env bash
# Toolchain for building the theme package out of mori-packaging. The theme is
# Architecture: all and has no compiled content, so debhelper is all it takes,
# plus python3-apt because debian/build.sh reads the packaging with it.
set -Eeuo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends \
  ca-certificates curl git python3 python3-apt \
  dpkg-dev debhelper devscripts
