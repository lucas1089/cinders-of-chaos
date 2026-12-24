#!/usr/bin/env bash
# Install apt packages on a CI runner, trying again when the mirror answers with nothing (2026-12-10: an update of
# under a second, then "Unable to locate package luajit"). usage: tools/ci/apt_install.sh PACKAGE...
set -euo pipefail
# The ubuntu-latest image can be 26.04, whose apt sources may come without the universe component (2026-12-10: luajit
# and python3-numpy "Unable to locate" there). Turn universe on in either source format before the first update.
src=/etc/apt/sources.list.d/ubuntu.sources
if [ -f "$src" ] && ! grep -q '^Components:.*universe' "$src"; then
  sudo sed -i -E 's/^(Components: .*main)( |$)/\1 universe\2/' "$src"
fi
if [ -f /etc/apt/sources.list ] && grep -qE '^deb .* main' /etc/apt/sources.list && ! grep -qE '^deb .* universe' /etc/apt/sources.list; then
  sudo sed -i -E '/^deb / s/ main( |$)/ main universe\1/' /etc/apt/sources.list
fi
# A mirror can also hang without an error (2026-12-24: seven silent minutes until the job's own limit). The network part is
# bounded and tried again, a download goes on where it stopped; the install itself has no limit, dpkg must not be cut off.
for i in 1 2 3 4; do
  if sudo timeout -k 10 90 apt-get update -qq; then
    if sudo timeout -k 10 150 apt-get install -y -qq --download-only "$@" && sudo apt-get install -y -qq "$@"; then
      exit 0
    fi
  fi
  echo "apt try $i failed, waiting" >&2
  sleep 20
done
echo "apt: could not install $*" >&2
grep -h '^\(deb\|URIs\|Suites\|Components\)' /etc/apt/sources.list /etc/apt/sources.list.d/* 2>/dev/null >&2 || true
apt-cache policy "$@" >&2 || true
exit 1
