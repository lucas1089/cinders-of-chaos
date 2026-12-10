#!/usr/bin/env bash
# Install apt packages on a CI runner, trying again when the mirror answers with nothing (2026-12-10: an update of
# under a second, then "Unable to locate package luajit"). usage: tools/ci/apt_install.sh PACKAGE...
set -euo pipefail
for i in 1 2 3 4; do
  if sudo apt-get update -qq; then
    if sudo apt-get install -y -qq "$@"; then
      exit 0
    fi
  fi
  echo "apt try $i failed, waiting" >&2
  sleep 20
done
echo "apt: could not install $*" >&2
exit 1
