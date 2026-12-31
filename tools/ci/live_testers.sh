#!/usr/bin/env bash
# The live tester run in CI (.github/workflows/live-testers.yml, server/README.md "Live tester run in CI"): the tester bots of server/tools/testers.py play
# the guided checklist of every system (O820, --guided) or their system checks (--checks) on the server that tools/ci/unity_live_check.sh --serve-only
# brought up with UL_TESTER_RUN=N (closed test mode, the TEST ONLY helper, the bots' characters and WORK/testers.env), then the artifact is written by
# tools/ci/live_testers_report.py: every row OK / FAIL / SKIP with its reason (Markdown and JSON), the server's Lua errors and tracebacks, the console
# tail, the testers' report and activity log and the last snapshot of the bots' live files, all with the secrets cut.
#
# usage: tools/ci/live_testers.sh TESTERS_ENV OUT_DIR
#   TESTERS_ENV  WORK/testers.env of unity_live_check.sh --serve-only (mode 600: the state folder, the key file, the database login of the run)
#   OUT_DIR      the artifact folder
#   LT_MODE      guided (default) | checks | worldwalk (O985: the bots walk every region of the installed campaign world, testers.py --worldwalk;
#                the server needs UL_WORLD=campaign)
#   LT_ONLY      optional comma list: guided rows or areas (tester_guided.select_rows), or check names (tester_checks.py)
#   LT_BOSS      optional boss name for the check boss_copy_walk (testers.py --boss, O981 b: an act boss such as caelith too)
#   LT_MINUTES   wall minutes of the bots (default 60, 5 to 300); a guided run ends sooner when every row has its verdict
#   LT_MAX_MINUTES the most LT_MINUTES may be (default 300; tools/ci/story_e2e.sh: a long local run)
#   LT_STORY_END optional last story act of a worldwalk with LT_ONLY=story (0 the prologue .. 6 Act VI; campaign-matrix.yml: the job's act)
#   LT_STORY_ACT the act the server's bots start in (campaign-matrix.yml). 1 with LT_ONLY=story: every bot must hold its first unique at its first
#                login, or the run stops at once with an error (O1303, testers.py --need-unique);
#                2 to 6: every bot must wear the whole set of its act and class (O1307, --need-kit; tester_helper_core.lua H.ACT_KITS)
#   LT_OWN_GOLD  1 with LT_STORY_ACT=1 (O1308): no test gold and no test potions, no Gambler; the bots start with what the prologue leaves a player
#                The first unique comes at its 150th kill, 60 counted for the prologue: a line "bot unique: ..." tells it, and a bot without it then stops the run;
#   LT_OWN_LOOT  1 with LT_OWN_GOLD=1: the bots set their loot filter to Autoloot for every item; without it the filter stays the game's default
#   LT_OWN_FLEE  with LT_OWN_GOLD=1: "act" (default) the last-resort flee goes to the temple and the bot does not count as passed on what a player has;
#                "note" it is written down and not done (O1311). The helper reads it too
#   LT_OWN_BOSS  with LT_OWN_GOLD=1: doses the bots leave the shop with for an act boss (O1326, testers.py --own-boss); without it the usual order
#   LT_STAGED    with LT_OWN_GOLD=1 and one Mystic (O1343): "poor", "stocked" or "geared", Act I staged with only the boss left; never in GitHub Actions, never a PASS
#   LT_REAL_CAP  with LT_STORY_ACT 2 to 6 (O1340): percent of the capacity a refill leaves free (usual 30): the bots have a player's capacity and buy the potions that fit;
#                the gold stays test gold. Without it the test capacity
#   LT_RAMP      optional seconds between two bot logins (testers.py --ramp, default 1; campaign-matrix.yml: 15 bots on one temple tile
#                queued at one NPC in run 50917783128)
#   LT_TESTERS   the testers.py to run (tools/ci/live_testers_test.py runs this script with a fake one)
#
# While the bots run the job log shows one line a bot, at its first login (O1303): name, class, level, weapon in the hand, the expected unique or not.
# FAIL rows are the findings, not an error: the exit code is 1 only when the bots could not run (testers.py refused or stopped with an error, no run.json)
# or a bot of Act I had no first unique.
set -euo pipefail

ENVF=${1:?testers env file}
OUT=${2:?out dir}
MODE=${LT_MODE:-guided}
ONLY=${LT_ONLY:-}
BOSS=${LT_BOSS:-}
MINUTES=${LT_MINUTES:-60}
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
TESTERS=${LT_TESTERS:-$REPO/server/tools/testers.py}
REPORTER="$REPO/tools/ci/live_testers_report.py"

[ -f "$ENVF" ] || { echo "no env file $ENVF" >&2; exit 2; }
[ -f "$TESTERS" ] || { echo "no testers script $TESTERS" >&2; exit 2; }
case "$MODE" in
  guided | checks | worldwalk) ;;
  *)
    echo "LT_MODE must be guided, checks or worldwalk" >&2
    exit 2
    ;;
esac
MAX_MINUTES=${LT_MAX_MINUTES:-300}   # tools/ci/story_e2e.sh raises it for a local run; a CI job has 360 minutes
if ! [[ "$MAX_MINUTES" =~ ^[0-9]+$ ]] || ! [[ "$MINUTES" =~ ^[0-9]+$ ]] || [ "$MINUTES" -lt 5 ] || [ "$MINUTES" -gt "$MAX_MINUTES" ]; then
  echo "LT_MINUTES must be a number from 5 to $MAX_MINUTES" >&2
  exit 2
fi
if [ -n "$ONLY" ] && ! [[ "$ONLY" =~ ^[A-Za-z0-9_:\ ,-]+$ ]]; then
  echo "LT_ONLY: names of rows, areas, checks or world regions separated by commas" >&2
  exit 2
fi
RAMP=${LT_RAMP:-}
if [ -n "$RAMP" ] && ! [[ "$RAMP" =~ ^[0-9]{1,3}(\.[0-9]+)?$ ]]; then
  echo "LT_RAMP: seconds between two logins (a number)" >&2
  exit 2
fi
STORY_END=${LT_STORY_END:-}
if [ -n "$STORY_END" ] && ! [[ "$STORY_END" =~ ^[0-6]$ ]]; then
  echo "LT_STORY_END: an act from 0 (the prologue) to 6" >&2
  exit 2
fi
if [ -n "$BOSS" ] && ! [[ "$BOSS" =~ ^[A-Za-z0-9\ \',-]{1,40}$ ]]; then
  echo "LT_BOSS: a boss name of letters, spaces and , ' - (at most 40)" >&2
  exit 2
fi
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
WORK=$(mktemp -d)
SECRETS="$WORK/secrets.txt"
SNAP="$WORK/botlive"
SNAPPID=""
LOGPID=""

envvalue() {
  # shellcheck disable=SC1090
  ( . "$ENVF" && printf '%s' "${!1:-}" )
}
STATE=$(envvalue TESTERS_STATE)
SERVER=$(envvalue TESTERS_SERVER_DIR)
KEYFILE=$(envvalue TESTERS_KEY_FILE)
TFS_LOG=$(envvalue TESTERS_TFS_LOG)
SWITCHES=$(envvalue TESTERS_SWITCHES)
XP_RATE=$(envvalue TESTERS_XP_RATE)   # O1190: the rate unity_live_check.sh gave this run's server
COUNT=$(envvalue TESTERS_COUNT)
HOST=$(envvalue TESTERS_HOST)
PORT=$(envvalue TESTERS_PORT)
if [ -z "$STATE" ] || [ -z "$SERVER" ] || [ -z "$KEYFILE" ] || [ -z "$COUNT" ]; then
  echo "the env file names no state folder, server, key file or count" >&2
  exit 2
fi
LIVE="$SERVER/data/chaos_botlive"

# the values a log must not show: the guard key and the database password (the bots' accounts and passwords come from state.json)
(
  umask 077
  {
    cat "$KEYFILE" 2> /dev/null || true
    echo
    envvalue CHAOS_DB_PASS
    echo
  } > "$SECRETS"
)

# shellcheck disable=SC2317,SC2329 # run by the trap
cleanup() {
  if [ -n "$SNAPPID" ]; then kill "$SNAPPID" 2> /dev/null || true; fi
  if [ -n "$LOGPID" ]; then kill "$LOGPID" 2> /dev/null || true; fi
  rm -rf "$WORK"
}
trap cleanup EXIT

# the bots' live files go when the run ends (O727): a copy every 20 s keeps the last state for the artifact
(
  nap=""
  # shellcheck disable=SC2317,SC2329 # run by the trap
  stop_nap() {
    if [ -n "$nap" ]; then kill "$nap" 2> /dev/null || true; fi
    exit 0
  }
  trap stop_nap TERM INT
  while :; do
    if [ -d "$LIVE" ] && [ -n "$(find "$LIVE" -maxdepth 1 -name '*.json' -print -quit 2> /dev/null)" ]; then
      rm -rf "$SNAP.new"
      mkdir -p "$SNAP.new"
      find "$LIVE" -maxdepth 1 -name '*.json' -exec cp -t "$SNAP.new" {} + 2> /dev/null || true
      rm -rf "$SNAP"
      mv "$SNAP.new" "$SNAP"
    fi
    sleep 20 &
    nap=$!
    wait "$nap" || true   # a TERM ends the wait at once; the trap kills the sleep so none is left behind
    nap=""   # the sleep is over: the trap must not kill a recycled PID (review of #826)
  done
) > /dev/null 2>&1 &
SNAPPID=$!

args=(run --key-file "$KEYFILE" --server-dir "$SERVER" --state "$STATE" --count "$COUNT" --minutes "$MINUTES" --live-dir "$LIVE"
  --scenarios "$REPO/server/tools/tester_scenarios.json" --closed)
case "$MODE" in
  guided) args+=(--guided) ;;
  worldwalk) args+=(--worldwalk) ;;
  *) args+=(--checks) ;;
esac
if [ -n "$TFS_LOG" ]; then args+=(--log "$TFS_LOG"); fi
# the login server of the run (unity_live_check.sh puts it on 17171): without this the bots knock on 7171 and every login is refused
if [ -n "$HOST" ]; then args+=(--host "$HOST"); fi
if [ -n "$PORT" ]; then args+=(--port "$PORT"); fi
if [ -n "$ONLY" ]; then args+=(--only "${ONLY// /}"); fi
if [ -n "$BOSS" ]; then args+=(--boss "$BOSS"); fi
if [ -n "$STORY_END" ]; then args+=(--story-end "$STORY_END"); fi
if [ -n "$RAMP" ]; then args+=(--ramp "$RAMP"); fi
if [ "$MODE" = worldwalk ] && [ "$ONLY" = story ] && [ "${LT_STORY_ACT:-}" = 1 ]; then args+=(--need-unique); fi
if [ "$MODE" = worldwalk ] && [ "$ONLY" = story ] && [[ "${LT_STORY_ACT:-}" =~ ^[2-6]$ ]]; then args+=(--need-kit); fi
if [ -n "${LT_STAGED:-}" ]; then args+=(--staged "$LT_STAGED"); fi
if [ -n "${LT_REAL_CAP:-}" ]; then args+=(--real-cap "$LT_REAL_CAP"); fi
if [ "${LT_OWN_GOLD:-}" = 1 ]; then args+=(--own-gold); if [ "${LT_OWN_LOOT:-}" = 1 ]; then args+=(--own-loot); fi; if [ -n "${LT_OWN_FLEE:-}" ]; then args+=(--own-flee "$LT_OWN_FLEE"); fi; if [ -n "${LT_OWN_BOSS:-}" ]; then args+=(--own-boss "$LT_OWN_BOSS"); fi; fi

echo "== tester bots: $MODE, $COUNT bots, $MINUTES min${ONLY:+, only $ONLY}${BOSS:+, boss $BOSS}"
# the login lines go to the job log as they are written, nothing else of the console does (its secrets are cut only at the end)
: > "$WORK/testers.out"
tail -n +1 -f "$WORK/testers.out" > >(grep --line-buffered -E '^bot (login|unique)( FAIL)?: ') 2> /dev/null &
LOGPID=$!
rc=0
(
  set -a
  # shellcheck disable=SC1090
  . "$ENVF"
  set +a
  # SIGTERM at the end of the minutes and ten more: the bots log out and write their report (testers.py stops on the signal)
  exec timeout --signal=TERM --kill-after=120 "$(((MINUTES + 10) * 60))" python3 -I "$TESTERS" "${args[@]}"
) >> "$WORK/testers.out" 2>&1 || rc=$?
sleep 1   # the last lines
kill "$LOGPID" 2> /dev/null || true
wait "$LOGPID" 2> /dev/null || true
LOGPID=""
python3 -I "$REPO/tools/ci/boss_video_report.py" redact --in "$WORK/testers.out" --secrets-file "$SECRETS" --state-json "$STATE/state.json" \
  --out "$OUT/testers-console.txt" || true
tail -n 40 "$OUT/testers-console.txt" || true
kill "$SNAPPID" 2> /dev/null || true
wait "$SNAPPID" 2> /dev/null || true
SNAPPID=""

brc=0
python3 -I "$REPORTER" build --state "$STATE" --mode "$MODE" --secrets-file "$SECRETS" --out "$OUT" --tfs-log "$TFS_LOG" --live-snapshot "$SNAP" \
  --switches "$SWITCHES" --minutes "$MINUTES" --xp-rate "${XP_RATE:-1}" --exit-code "$rc" || brc=$?
if [ -n "${GITHUB_STEP_SUMMARY:-}" ] && [ -f "$OUT/live-testers-report.md" ]; then cat "$OUT/live-testers-report.md" >> "$GITHUB_STEP_SUMMARY"; fi
head -n 12 "$OUT/live-testers-report.md" 2> /dev/null || true
# the check rows in the job log too: the reason of a FAIL without the artifact
if [ "$MODE" = checks ]; then grep -E '^\| (FAIL|SKIP|PASS) \|' "$OUT/live-testers-report.md" 2> /dev/null | head -n 60 || true; fi

if [ "$rc" = 124 ]; then
  echo "::warning::the bots were stopped at the time limit; the report holds what they got through"
  rc=0
fi
if [ "$rc" = 7 ]; then   # testers.py NO_UNIQUE_EXIT
  why="Act I: a bot does not hold its first unique"
  if [ "${LT_STORY_ACT:-}" != 1 ]; then why="Act ${LT_STORY_ACT:-?}: a bot does not wear the whole set of its act"; fi
  echo "::error::$why, so the run stopped early. $(grep -m 1 -E '^bot (login|unique) FAIL: ' "$WORK/testers.out" || true)"
  exit 1
fi
if [ "$rc" != 0 ]; then
  echo "::error::testers.py ended with exit $rc (the bots could not run: testers-console.txt)"
  exit 1
fi
if [ "$brc" != 0 ]; then
  echo "::error::no run.json: the bots did not run"
  exit 1
fi
if grep -q 'run over: 0 logins' "$WORK/testers.out" 2> /dev/null; then
  echo "::error::no bot logged in (testers-console.txt and activity-log.txt say why): the report has no row that ran"
  exit 1
fi
echo "== report: $OUT/live-testers-report.md"
