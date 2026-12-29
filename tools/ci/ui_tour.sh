#!/usr/bin/env bash
# Take a picture of every window of the MAIN client (UI revamp, client/MANIFEST.md "UI tour (UI revamp)", .github/workflows/ui-tour.yml).
#
# usage: tools/ci/ui_tour.sh GAME_DIR ENV_FILE OUT_DIR
#   GAME_DIR  the assembled and built client (init.lua, data, modules with test_uitour, the executable as chaos-client), RSA key and
#             server host already set
#   ENV_FILE  exports CHAOS_LIVE_ACCOUNT, CHAOS_LIVE_PASSWORD and CHAOS_LIVE_CHARACTER (client-chaos.env of
#             `tools/ci/unity_live_check.sh --serve-only`, or a test account of a local server)
#   OUT_DIR   gets stills/VIEW/NAME.png (VIEW desktop 1280x720, mobile 960x540; NAME the module id of the window, or
#             screen_login, screen_charlist, screen_hud), index.json (every still: view, name, file, size, what the tour saw)
#             and client-log.txt (the account and the password cut out)
# Options (environment): UT_VIEWS (comma list, default every view), UT_ONLY (comma list of NAMEs, default every window),
# UT_SECONDS (the longest run, default 4500), UT_DISPLAY (default 97).
# UT_VIDEO=1: the video tour (test_uitour cfg.video): every window opens and closes, then the backpacks, then the city waypoint
# stone (UT_STONE x,y,z, and UT_START x,y,z of a zone start walked into first); the whole screen from "uitour: video start" to
# "uitour: video end" is recorded into OUT_DIR/tour.mp4 (H.264, 24 fps). The login is never recorded.
# Needs Xvfb and ffmpeg (x11grab). Software OpenGL, no sound device, the updater off (CHAOS_UPDATE_OFF).
#
# The client module test_uitour (armed by CHAOS_UITOUR=1, never for a player) writes "uitour: still VIEW/NAME WxH ..." once the
# window shows and has drawn, and holds it 2 s; this script grabs that rectangle of the virtual screen at 0,0 (one x11grab
# frame) as soon as it reads the line. The tour ends with "uitour: done ok" and the client exits.
set -euo pipefail

GAME=${1:?game dir}
ENVF=${2:?env file}
OUT=${3:?out dir}
W=1280   # the screen: the largest view of uitourlogic.lua VIEWS
H=720
SECS=${UT_SECONDS:-4500}
DISPLAY_NUM=${UT_DISPLAY:-97}

[ -x "$GAME/chaos-client" ] || { echo "no executable $GAME/chaos-client" >&2; exit 2; }
[ -f "$ENVF" ] || { echo "no env file $ENVF" >&2; exit 2; }
[ -f "$GAME/modules/test_uitour/uitour.lua" ] || { echo "no test_uitour module in $GAME/modules" >&2; exit 2; }
command -v Xvfb > /dev/null || { echo "Xvfb not found" >&2; exit 2; }
command -v ffmpeg > /dev/null || { echo "ffmpeg not found" >&2; exit 2; }
mkdir -p "$OUT/stills"
OUT=$(cd "$OUT" && pwd)
GAME=$(cd "$GAME" && pwd)
WORK=$(mktemp -d)
LOG="$WORK/client.log"
PIDS=()

cleanup() {
  local p
  for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done
  wait 2>/dev/null || true
  # Preserve the current attempt even when ffmpeg or a pipeline fails early.
  if [[ -f "$LOG" ]] && declare -F redact >/dev/null; then
    redact "$LOG" > "$OUT/client-log.txt"
  fi
  rm -rf "$WORK"
}
trap cleanup EXIT

export DISPLAY=":$DISPLAY_NUM"
Xvfb "$DISPLAY" -screen 0 "${W}x${H}x24" -nolisten tcp > "$WORK/xvfb.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 50); do
  [ -S "/tmp/.X11-unix/X$DISPLAY_NUM" ] && break
  sleep 0.2
done
[ -S "/tmp/.X11-unix/X$DISPLAY_NUM" ] || { cat "$WORK/xvfb.log"; echo "Xvfb did not start" >&2; exit 1; }

# the client: its environment holds the account and the password, nothing else of this script does
(
  set -a
  # shellcheck disable=SC1090
  . "$ENVF"
  if [[ "${UT_PROFILE:-}" == new ]]; then
    export CHAOS_LIVE_ACCOUNT=${CHAOS_LIVE_NEW_ACCOUNT:?}
    export CHAOS_LIVE_PASSWORD=${CHAOS_LIVE_NEW_PASSWORD:?}
    export CHAOS_LIVE_CHARACTER=${CHAOS_LIVE_NEW_CHARACTER:?}
  fi
  set +a
  export CHAOS_UITOUR=1 CHAOS_UPDATE_OFF=1 LIBGL_ALWAYS_SOFTWARE=1 ALSOFT_DRIVERS=null HOME="$WORK/home"
  export CHAOS_UITOUR_VIEWS="${UT_VIEWS:-}" CHAOS_UITOUR_ONLY="${UT_ONLY:-}"
  export CHAOS_UITOUR_VIDEO="${UT_VIDEO:-}" CHAOS_UITOUR_STONE="${UT_STONE:-}" CHAOS_UITOUR_START="${UT_START:-}"
  mkdir -p "$HOME"
  cd "$GAME"
  exec ./chaos-client
) > "$LOG" 2>&1 &
CLIENT=$!
PIDS+=("$CLIENT")

envvalue() {
  # shellcheck disable=SC1090
  ( . "$ENVF" && printf '%s' "${!1:-}" )
}
redact() {
  local args=() s
  for s in "$(envvalue CHAOS_LIVE_ACCOUNT)" "$(envvalue CHAOS_LIVE_PASSWORD)" "$(envvalue CHAOS_LIVE_NEW_ACCOUNT)" "$(envvalue CHAOS_LIVE_NEW_PASSWORD)"; do
    if [[ "$s" =~ ^[A-Za-z0-9]{6,}$ ]]; then args+=(-e "s/$s/<removed>/g"); fi
  done
  if [ "${#args[@]}" -gt 0 ]; then sed "${args[@]}" "$1"; else cat "$1"; fi
}

# one frame of the screen rectangle WxH at 0,0
grab() {
  ffmpeg -nostdin -loglevel error -y -f x11grab -draw_mouse 0 -video_size "$3x$4" -i "$DISPLAY.0+0,0" -frames:v 1 "$OUT/stills/$1/$2.png"
}

ROWS="$WORK/rows.tsv"
: > "$ROWS"
recorder=
duration=21
if [[ ",${UT_ONLY:-}," == *,pouches_preview,* ]]; then duration=43; fi
done_lines=0
start=$(date +%s)
kit_inputs=0
while kill -0 "$CLIENT" 2>/dev/null; do
  if [[ ",${UT_ONLY:-}," == *,kit_review,* || ",${UT_ONLY:-}," == *,kit_keyboard,* ]]; then
    mapfile -t inputs < <(sed -nE 's/.*uitour: kit ((pointer|click) [0-9]+ [0-9]+|keyboard Down)$/\1/p' "$LOG")
    while [ "$kit_inputs" -lt "${#inputs[@]}" ]; do
      read -r kind arg1 arg2 <<< "${inputs[$kit_inputs]}"
      kit_inputs=$((kit_inputs + 1))
      if [[ "$kind" == pointer ]]; then
        xdotool mousemove "$arg1" "$arg2" || echo "could not move the pointer"
      elif [[ "$kind" == click ]]; then
        xdotool mousemove "$arg1" "$arg2" click 1 || echo "could not focus the search box"
      else
        xdotool key --clearmodifiers Down || echo "could not send the Down key"
      fi
    done
  fi
  mapfile -t lines < <(grep -a 'uitour: still ' "$LOG" | sed -nE 's/.*uitour: still ([a-z]+)\/([a-z0-9_]+) ([0-9]+)x([0-9]+)( (.*))?$/\1 \2 \3 \4/p')
  while [ "$done_lines" -lt "${#lines[@]}" ]; do
    read -r view name sw sh <<< "${lines[$done_lines]}"
    done_lines=$((done_lines + 1))
    mkdir -p "$OUT/stills/$view"
    # Opt-in motion proof, only after the HUD appears. Never record login.
    if [[ "$view/$name" == desktop/screen_hud && ",${UT_ONLY:-}," == *,orb_preview,* && -z "$recorder" ]]; then
      ffmpeg -nostdin -loglevel error -y -f x11grab -draw_mouse 0 -framerate 24 -video_size "${sw}x${sh}" \
        -i "$DISPLAY.0+0,0" -t "$duration" -c:v libx264 -preset ultrafast -crf 16 -threads 2 -pix_fmt yuv420p \
        "$WORK/orbs.mp4" &
      recorder=$!
      PIDS+=("$recorder")
    fi
    if grab "$view" "$name" "$sw" "$sh"; then
      printf '%s\t%s\t%s\t%s\n' "$view" "$name" "$sw" "$sh" >> "$ROWS"
      echo "still $view/$name ${sw}x${sh}"
    else
      echo "could not grab $view/$name" >&2
      if [[ "${UT_ONLY:-}" == menu_audit ]]; then exit 1; fi
    fi
  done
  if [[ "${UT_VIDEO:-}" == 1 && -z "${video:-}" ]] && grep -aq 'uitour: video start' "$LOG"; then
    ffmpeg -nostdin -loglevel error -y -f x11grab -draw_mouse 0 -framerate 24 -video_size "${W}x${H}" -i "$DISPLAY.0+0,0" \
      -c:v libx264 -preset veryfast -crf 23 -threads 2 -pix_fmt yuv420p "$WORK/tour.mp4" &
    video=$!
    PIDS+=("$video")
    echo "recording the video tour"
  fi
  if [[ -n "${video:-}" && -z "${video_done:-}" ]] && grep -aq 'uitour: video end' "$LOG"; then
    kill -INT "$video" 2>/dev/null || true
    wait "$video" || true
    video_done=1
    mv "$WORK/tour.mp4" "$OUT/tour.mp4"
    echo "video: $OUT/tour.mp4"
  fi
  if grep -aq 'uitour: done ' "$LOG" 2>/dev/null; then sleep 3; break; fi
  if [ $(($(date +%s) - start)) -gt "$SECS" ]; then echo "the tour ran over $SECS s" >&2; break; fi
  sleep 0.1
done

if [[ -n "$recorder" ]] && grep -aq 'uitour: still desktop/cinders_inventory ' "$LOG"; then
  wait "$recorder"
  mv "$WORK/orbs.mp4" "$OUT/stills/desktop/orbs.mp4"
fi
if [[ -n "${video:-}" && -z "${video_done:-}" ]]; then
  kill -INT "$video" 2>/dev/null || true
  wait "$video" || true
  [ -f "$WORK/tour.mp4" ] && mv "$WORK/tour.mp4" "$OUT/tour.mp4"
fi
redact "$LOG" > "$OUT/client-log.txt"
grep -a 'uitour:' "$OUT/client-log.txt" | grep -av 'uitour: still ' || true

# index.json: one row per still, with the line the tour wrote for it (what showed); names are [a-z0-9_], views [a-z]
{
  echo '{'
  echo '  "views": {"desktop": [1280, 720], "mobile": [960, 540]},'
  echo '  "stills": ['
  first=1
  while IFS=$'\t' read -r view name sw sh; do
    what=$(grep -a "uitour: still $view/$name ${sw}x${sh}" "$OUT/client-log.txt" | head -n 1 | sed -E 's/.*uitour: still [^ ]+ [^ ]+ ?//' |
      tr -d '\000-\037' | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')
    [ "$first" = 1 ] || echo ','
    first=0
    printf '    {"view": "%s", "name": "%s", "file": "stills/%s/%s.png", "width": %s, "height": %s, "seen": "%s"}' \
      "$view" "$name" "$view" "$name" "$sw" "$sh" "$what"
  done < "$ROWS"
  echo
  echo '  ],'
  printf '  "skipped": %s\n' "$(grep -ac 'uitour: skip ' "$OUT/client-log.txt" || true)"
  echo '}'
} > "$OUT/index.json"

n=$(wc -l < "$ROWS")
echo "stills: $n"
if grep -aFq 'uitour: fail window ' "$OUT/client-log.txt"; then exit 1; fi
if [[ "${UT_ONLY:-}" == menu_audit ]]; then
  grep -aFq "uitour: done ok ($n stills, 0 skipped)" "$OUT/client-log.txt" || exit 1
  for view in ${UT_VIEWS//,/ }; do
    for prefix in menu_ whole_ menu_fav; do
      compgen -G "$OUT/stills/$view/$prefix*.png" >/dev/null || exit 1
    done
    for name in search_1 search_2 search_3 ranking_categories game_collectionlog game_questlog; do
      test -s "$OUT/stills/$view/$name.png" || exit 1
    done
  done
  if grep -aFq 'uitour: fail disabled system ' "$OUT/client-log.txt"; then exit 1; fi
fi
[ "$n" -gt 0 ] || { echo "no still was taken" >&2; exit 1; }
grep -aq 'uitour: done ok' "$OUT/client-log.txt" || { echo "the tour did not end ok" >&2; exit 1; }
