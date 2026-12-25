#!/usr/bin/env bash
# Log in with a client whose sprite pair is encrypted, against a real server (O1126, .github/workflows/pair-key-live.yml).
#
# usage: tools/ci/pair_login.sh CLIENT_DIR ENV_FILE KEY_DIR PAIR KEY_FILE OUT_DIR [SERVER_LOG GUARD_LOG]
#   CLIENT_DIR  the packed client as players get it (chaos-client, chaos.pack, chaos_things_NN.pack), built with
#               CHAOS_REQUIRE_PAIR_KEY=ON and tools/ci/pair_login.lua in place of the loot tour
#   ENV_FILE    client-chaos.env of `tools/ci/unity_live_check.sh --serve-only` (UL_PAIR_KEY_DIR=KEY_DIR)
#   KEY_DIR     pairKeyDir of the running server, empty at the start; the script puts a key in and changes it (the server
#               reads it at each login)
#   KEY_FILE    the throwaway key the pair was encrypted with
#   OUT_DIR     gets, per case, NAME.log (account, password and keys cut out) and NAME.png, report.md, and with the last two
#               the end of the server console and of the client guard log (cut the same way)
# Cases: `nokey` and `wrongkey` are refused with a message on the screen and never get in; `key` and `again` enter the game and
# draw the map, `again` with no restart after the wrong key. `relog1` to `relog6`
# log the same character in again. The client has the runtime protection (O1142): each start must log its lock and keep its
# memory closed to another program of this user; `traced` starts it under a tracer: refused with a message, no key asked for.
# Needs Xvfb, ffmpeg, strace; not as root (root may read any process).
set -euo pipefail

CLIENT=${1:?client dir} ENVF=${2:?env file} KEYDIR=${3:?key dir} PAIR=${4:?pair} KEYFILE=${5:?key file} OUT=${6:?out dir}
SERVER_LOG=${7:-} GUARD_LOG=${8:-}
W=1280 H=720 DISPLAY_NUM=${PL_DISPLAY:-98}
if ! [ -x "$CLIENT/chaos-client" ] || ! [ -f "$CLIENT/chaos.pack" ]; then echo "no packed client in $CLIENT" >&2; exit 2; fi
if ! [ -f "$ENVF" ] || ! [ -f "$KEYFILE" ] || ! [ -d "$KEYDIR" ]; then echo "env file, key file or key folder missing" >&2; exit 2; fi
if [ -e "$KEYDIR/$PAIR" ]; then echo "the key folder must be empty at the start" >&2; exit 2; fi
if [ "$(id -u)" = 0 ]; then echo "not as root: root may read any process" >&2; exit 2; fi
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd) CLIENT=$(cd "$CLIENT" && pwd)
WORK=$(mktemp -d)
PIDS=()
cleanup() {
  local p
  for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done
}
trap cleanup EXIT

export DISPLAY=":$DISPLAY_NUM"
Xvfb "$DISPLAY" -screen 0 "${W}x${H}x24" -nolisten tcp > "$WORK/xvfb.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 50); do
  if [ -S "/tmp/.X11-unix/X$DISPLAY_NUM" ]; then break; fi
  sleep 0.2
done
[ -S "/tmp/.X11-unix/X$DISPLAY_NUM" ] || { cat "$WORK/xvfb.log"; echo "Xvfb did not start" >&2; exit 1; }

envvalue() {
  # shellcheck disable=SC1090
  ( . "$ENVF" && printf '%s' "${!1:-}" )
}
# the log without the account, the password, the guard key and the pair key
redact() {
  local s args=()
  for s in "$(envvalue CHAOS_LIVE_ACCOUNT)" "$(envvalue CHAOS_LIVE_PASSWORD)" "$(envvalue CHAOS_CLIENT_KEY)" "$(tr -d '[:space:]' < "$KEYFILE")"; do
    if [[ "$s" =~ ^[A-Za-z0-9]{6,}$ ]]; then args+=(-e "s/$s/<removed>/g"); fi
  done
  if [ "${#args[@]}" -gt 0 ]; then sed "${args[@]}" "$1"; else cat "$1"; fi
}

BAD=0
START=()   # what the client is started through (the tracer of `traced`)
printf '# Login with an encrypted sprite pair\n\n| Case | Verdict | What the client said |\n|---|---|---|\n' > "$OUT/report.md"

# run_case NAME enter|refuse [REGEX]: one start of the client; the refusal must match REGEX (English or pt-BR)
run_case() {
  local name=$1 want=$2 text=${3:-} log="$WORK/$1.log" pid still=0 why="" said colours=0 mem=unasked guard=clean
  (
    set -a
    # shellcheck disable=SC1090
    . "$ENVF"
    set +a
    unset CHAOS_CLIENT_KEY CHAOS_PAIR_KEY
    export CHAOS_LOOTTOUR=1 CHAOS_UPDATE_OFF=1 LIBGL_ALWAYS_SOFTWARE=1 ALSOFT_DRIVERS=null HOME="$WORK/home-$name"
    mkdir -p "$HOME"
    cd "$CLIENT"
    exec ${START[@]+"${START[@]}"} ./chaos-client
  ) > "$log" 2>&1 &
  pid=$!
  PIDS+=("$pid")
  for _ in $(seq 1 800); do
    if [ "$still" = 0 ] && grep -q 'pairlogin: still' "$log" 2>/dev/null; then
      ffmpeg -nostdin -loglevel error -y -f x11grab -draw_mouse 0 -video_size "${W}x${H}" -i "$DISPLAY.0" -frames:v 1 "$OUT/$name.png" || true
      # opening it is the question; nothing is read
      if { : < "/proc/$pid/mem"; } 2>/dev/null; then mem=open; elif [ -d "/proc/$pid" ]; then mem=closed; fi
      still=1
    fi
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.5
  done
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  redact "$log" > "$OUT/$name.log"
  said=$(grep -oE 'pairlogin: (refused|entered|done|error).*' "$OUT/$name.log" | head -n 3 | tr '\n' ' ' || true)
  grep -q "pairlogin: before pair $PAIR waiting true loaded false required true" "$log" \
    || why="$why; the client did not wait for the key of pair $PAIR"
  if [ "${#START[@]}" -gt 0 ]; then guard='debugger:tracer'; fi
  grep -q "Runtime guard: $guard (release build)" "$log" || why="$why; the runtime guard did not say $guard"
  grep -q 'Process lock: nodump+' "$log" || why="$why; the process lock was not taken"
  [ "$mem" = closed ] || why="$why; its memory is $mem to another program"
  if [ "$want" = enter ]; then
    grep -q 'pairlogin: entered .* loaded true' "$log" || why="$why; it did not enter the game"
    grep -q 'pairlogin: done ok' "$log" || why="$why; it did not end ok"
    # the map is drawn: the game view of the picture holds many colours, an undrawn one a handful
    if [ -f "$OUT/$name.png" ]; then
      colours=$(ffmpeg -nostdin -loglevel error -i "$OUT/$name.png" -vf "crop=480:352:300:100" -f rawvideo -pix_fmt rgb24 - \
        | python3 -I -c 'import sys; b = sys.stdin.buffer.read(); print(len({b[i:i + 3] for i in range(0, len(b), 3)}))')
    fi
    echo "$name: $colours colours in the game view"
    [ "$colours" -ge 200 ] || why="$why; the map is not drawn ($colours colours)"
  else
    if grep -qE 'pairlogin: (entered|character list)' "$log"; then why="$why; it got past the login without the key"; fi
    grep -qE "pairlogin: refused .*($text)" "$log" || why="$why; not the message of this case"
    grep -q 'pairlogin: box yes' "$log" || why="$why; the message is not on the screen"
    grep -q 'pairlogin: done refused' "$log" || why="$why; it did not end refused"
  fi
  if [ -z "$why" ]; then
    echo "OK   $name: $said"
    echo "| $name | OK | $said |" >> "$OUT/report.md"
  else
    BAD=$((BAD + 1))
    echo "FAIL $name$why" >&2
    echo "| $name | FAIL$why | $said |" >> "$OUT/report.md"
    tail -n 40 "$OUT/$name.log" >&2
  fi
}

run_case nokey refuse "has no key for sprite pair $PAIR|a chave do par de sprites $PAIR"
install -m 600 "$KEYFILE" "$KEYDIR/$PAIR"
run_case key enter
(umask 077; openssl rand -hex 32 > "$KEYDIR/$PAIR")
run_case wrongkey refuse "does not open sprite pair $PAIR|abre o par de sprites $PAIR"
install -m 600 "$KEYFILE" "$KEYDIR/$PAIR"
run_case again enter
# 3 of 7 logins in a row lost the connection to the server's packet limit (O1129): the same character comes back six more
# times, and the log names what ended a session
for i in 1 2 3 4 5 6; do run_case "relog$i" enter; done
# -D: the tracer is the one in the background, the client keeps the process id
START=(strace -D -qq -e trace=none -o /dev/null)
run_case traced refuse "A debugger is attached|depurador conectado"
START=()

if [ -f "$SERVER_LOG" ]; then redact "$SERVER_LOG" | tail -n 200 > "$OUT/server.log"; fi
if [ -f "$GUARD_LOG" ]; then redact "$GUARD_LOG" | tail -n 100 > "$OUT/clientguard.log"; fi
if [ "$BAD" != 0 ]; then tail -n 40 "$OUT/server.log" "$OUT/clientguard.log" >&2 || true; fi
cat "$OUT/report.md"
[ "$BAD" = 0 ] || { echo "$BAD case(s) failed" >&2; exit 1; }
