#!/usr/bin/env bash
# The long story walk on one machine (Item 16, server/README.md "Campaign matrix by act"): a live server with the campaign world of this
# checkout (tools/ci/unity_live_check.sh --serve-only, world campaign), N bots (E2E_CLASSES) set at act START (testers.py setup --worldwalk --story-act),
# their story walked on foot to act END without a stop (tools/ci/live_testers.sh, run --worldwalk --only story --story-end END), a progress line a
# bot every PROGRESS_EVERY seconds in OUT/progress.log, then the report of live_testers_report.py in OUT (server-errors.txt, deaths, stuck, rows).
# For WSL, a Linux box or a self-hosted runner: needs what unity_live_check.sh needs (MariaDB, luajit, lua5.3, python3-numpy, gh or UL_ENGINE_TAR).
#
# usage: tools/ci/story_e2e.sh ASSETS_DIR WORK_DIR OUT_DIR
#   ASSETS_DIR      a checkout of the branch windows-assets (server, world, SHA256SUMS.parts)
#   WORK_DIR        an empty folder outside the repository (several GB)
#   OUT_DIR         the report folder
#   E2E_BOTS        bots (default 1, at most 20)
#   E2E_CLASSES     their classes, shared out evenly: Mystic, Warrior, Ranger, separated by commas (default Mystic)
#   E2E_START       first story act (default 0, the prologue); E2E_END last story act (default 6, Act VI)
#   E2E_MINUTES     wall minutes of the bots (default 1440, at most 1440: testers.py --minutes); the run ends sooner when every bot is through
#   PROGRESS_EVERY  seconds between two progress looks (default 300)
set -euo pipefail

ASSETS=${1:?assets dir}
WORK=${2:?work dir}
OUT=${3:?out dir}
BOTS=${E2E_BOTS:-1}
CLASSES=${E2E_CLASSES:-Mystic}
START=${E2E_START:-0}
END=${E2E_END:-6}
MINUTES=${E2E_MINUTES:-1440}
EVERY=${PROGRESS_EVERY:-300}
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)

[[ "$START" =~ ^[0-6]$ && "$END" =~ ^[0-6]$ ]] || { echo "E2E_START and E2E_END: acts from 0 to 6" >&2; exit 2; }
[ "$START" -le "$END" ] || { echo "E2E_START is after E2E_END" >&2; exit 2; }
if ! [[ "$BOTS" =~ ^[0-9]+$ ]] || [ "$BOTS" -lt 1 ] || [ "$BOTS" -gt 20 ]; then
  echo "E2E_BOTS: 1 to 20" >&2
  exit 2
fi
if ! [[ "$CLASSES" =~ ^(Mystic|Warrior|Ranger)(,(Mystic|Warrior|Ranger))*$ ]]; then
  echo "E2E_CLASSES: Mystic, Warrior, Ranger separated by commas" >&2
  exit 2
fi
if ! [[ "$MINUTES" =~ ^[0-9]+$ ]] || [ "$MINUTES" -lt 5 ] || [ "$MINUTES" -gt 1440 ]; then
  echo "E2E_MINUTES: 5 to 1440" >&2
  exit 2
fi
if ! [[ "$EVERY" =~ ^[0-9]+$ ]] || [ "$EVERY" -lt 10 ]; then
  echo "PROGRESS_EVERY: at least 10" >&2
  exit 2
fi
mkdir -p "$WORK" "$OUT"
WORK=$(cd "$WORK" && pwd)
OUT=$(cd "$OUT" && pwd)

export UL_ASSETS="$ASSETS" UL_WORK="$WORK/ul" UL_IDENTITIES=chaos UL_CLIENT_PAIR=assets UL_WORLD=campaign
export UL_TESTER_RUN="$BOTS" UL_TESTER_CLASSES="$CLASSES" LT_MODE=worldwalk LT_STORY_ACT="$START"
UL_GUARD_KEY=${UL_GUARD_KEY:-$(openssl rand -hex 32)}
export UL_GUARD_KEY
mkdir -p "$UL_WORK"
PROGPID=""

# shellcheck disable=SC2317,SC2329 # run by the trap
stop() {
  if [ -n "$PROGPID" ]; then kill "$PROGPID" 2> /dev/null || true; fi
  bash "$REPO/tools/ci/unity_live_check.sh" --stop || true
}
trap stop EXIT

bash "$REPO/tools/ci/unity_live_check.sh" --serve-only
test -f "$UL_WORK/testers.env"
# shellcheck disable=SC1091 # made by unity_live_check.sh in this run
STATE=$( . "$UL_WORK/testers.env" && printf '%s' "$TESTERS_STATE" )

(
  while :; do
    sleep "$EVERY" &
    wait "$!"
    {
      date '+== %Y-%m-%d %H:%M:%S'
      python3 -I "$REPO/tools/ci/live_testers_report.py" progress --state "$STATE"
    } >> "$OUT/progress.log" 2>&1
    tail -n "$BOTS" "$OUT/progress.log"
  done
) &
PROGPID=$!

echo "== story walk: $BOTS bot(s) ($CLASSES), acts $START-$END, $MINUTES min; progress: $OUT/progress.log"
LT_ONLY=story LT_STORY_END="$END" LT_MINUTES="$MINUTES" LT_MAX_MINUTES=1440 bash "$REPO/tools/ci/live_testers.sh" "$UL_WORK/testers.env" "$OUT"
