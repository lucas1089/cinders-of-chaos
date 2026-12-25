#!/usr/bin/env bash
# The game through the WebSocket bridge of the Cloudflare tunnel, with the real client and a real server
# (O1136, .github/workflows/tunnel-live.yml, server/README.md "Cloudflare WebSocket tunnel (O826)").
#
# usage: tools/ci/tunnel_live.sh GAME_DIR ENV_FILE BRIDGE UL_WORK OUT_DIR
#   GAME_DIR  the assembled client with its program (chaos-client), sprite pair and tools/ci/tunnel_login.lua in place of
#             the loot tour. Its init.lua is pointed at the tunnel by client/tools/set_server_host.py, as a release does
#   ENV_FILE  client-chaos.env of `unity_live_check.sh --serve-only` run with UL_PROXY_TRUSTED=127.0.0.2, ports 7171 / 7172
#   BRIDGE    the built server/services/wsbridge-rs
#   UL_WORK   the work folder of that server (its database socket)
#   OUT_DIR   gets NAME.log per case (account, password, guard key cut out), bridge.log, edge.log and report.md
# tools/ci/tunnel_edge.py stands for Cloudflare: TLS with a certificate the machine trusts, CF-Connecting-IP.
# Cases: `direct` plain TCP, for the ping to compare; then 7171 and 7172 closed to 127.0.0.1 (the bridge comes from
# 127.0.0.2) and `tunnel` (login, game, teleport, ping, the player's address in the database), `cut` (the connection dies in the
# game and the client sees it), `back` (the same character right after), `far` (40 ms each way), `nobridge` (a message on the screen).
# Needs Xvfb, openssl, sudo (the certificate and the firewall rule of a throwaway machine: CI only, TL_CI=1).
set -euo pipefail

GAME=${1:?game dir} ENVF=${2:?env file} BRIDGE=${3:?bridge} UL=${4:?ul work} OUT=${5:?out dir}
[ "${TL_CI:-}" = 1 ] || { echo "it adds a trusted certificate and a firewall rule to this machine: only on a throwaway one (TL_CI=1)" >&2; exit 2; }
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
PLAYER_IP=203.0.113.7
DISPLAY_NUM=${TL_DISPLAY:-97}
if ! [ -x "$GAME/chaos-client" ] || ! [ -f "$GAME/init.lua" ]; then echo "no client in $GAME" >&2; exit 2; fi
if ! [ -f "$ENVF" ] || ! [ -x "$BRIDGE" ] || ! [ -d "$UL/run" ]; then echo "env file, bridge or server folder missing" >&2; exit 2; fi
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd) GAME=$(cd "$GAME" && pwd) BRIDGE=$(realpath "$BRIDGE")
WORK=$(mktemp -d)
PIDS=() CLOSED=0
RULE=(INPUT -s 127.0.0.1 -d 127.0.0.1 -p tcp -m multiport --dports "7171,7172" -m conntrack --ctstate NEW -j REJECT --reject-with tcp-reset)
cleanup() {
  local p
  for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done
  if [ "$CLOSED" = 1 ]; then sudo -n iptables -D "${RULE[@]}" || true; fi
}
trap cleanup EXIT

envvalue() {
  # shellcheck disable=SC1090
  ( . "$ENVF" && printf '%s' "${!1:-}" )
}
redact() {
  local s args=()
  for s in "$(envvalue CHAOS_LIVE_ACCOUNT)" "$(envvalue CHAOS_LIVE_PASSWORD)" "$(envvalue CHAOS_CLIENT_KEY)"; do
    if [[ "$s" =~ ^[A-Za-z0-9]{6,}$ ]]; then args+=(-e "s/$s/<removed>/g"); fi
  done
  if [ "${#args[@]}" -gt 0 ]; then sed "${args[@]}" "$1"; else cat "$1"; fi
}
# wait_line FILE REGEX SECONDS
wait_line() {
  local i
  for ((i = 0; i < $3 * 5; i++)); do
    if grep -qE "$2" "$1" 2>/dev/null; then return 0; fi
    sleep 0.2
  done
  return 1
}

export DISPLAY=":$DISPLAY_NUM"
Xvfb "$DISPLAY" -screen 0 1280x720x24 -nolisten tcp > "$WORK/xvfb.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 50); do
  if [ -S "/tmp/.X11-unix/X$DISPLAY_NUM" ]; then break; fi
  sleep 0.2
done
[ -S "/tmp/.X11-unix/X$DISPLAY_NUM" ] || { cat "$WORK/xvfb.log"; echo "Xvfb did not start" >&2; exit 1; }

# the certificate of play.localtest, from an authority made for this run and trusted by this machine only
NAME=play.localtest
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=Tunnel test authority" -keyout "$WORK/ca.key" -out "$WORK/ca.crt" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN=$NAME" -keyout "$WORK/edge.key" -out "$WORK/edge.csr" 2>/dev/null
printf 'subjectAltName=DNS:%s\n' "$NAME" > "$WORK/san"
openssl x509 -req -days 2 -in "$WORK/edge.csr" -CA "$WORK/ca.crt" -CAkey "$WORK/ca.key" -CAcreateserial -extfile "$WORK/san" -out "$WORK/edge.crt" 2>/dev/null
sudo -n install -m 0644 "$WORK/ca.crt" /usr/local/share/ca-certificates/tunnel-test.crt
sudo -n update-ca-certificates > /dev/null 2>&1
echo "127.0.0.1 $NAME" | sudo -n tee -a /etc/hosts > /dev/null

start_bridge() {
  # the command line of the unit the owner runs, only the folder of the program differs
  local line
  line=$(sed -n 's/^ExecStart=[^ ]* //p' "$REPO/server/deploy/chaos-wsbridge.service")
  # shellcheck disable=SC2086
  "$BRIDGE" $line >> "$WORK/bridge.log" 2>&1 &
  BRIDGE_PID=$!
  PIDS+=("$BRIDGE_PID")
  for _ in $(seq 1 50); do
    if curl -fsS --max-time 2 http://127.0.0.1:8099/healthz > /dev/null 2>&1; then return 0; fi
    sleep 0.2
  done
  cat "$WORK/bridge.log" >&2
  echo "the bridge did not start" >&2
  exit 1
}
start_edge() {
  : > "$WORK/edge.now"
  python3 -I "$HERE/tunnel_edge.py" --listen 127.0.0.1:8443 --to 127.0.0.1:8099 --cert "$WORK/edge.crt" --key "$WORK/edge.key" \
    --ip "$PLAYER_IP" --delay-ms "$1" > "$WORK/edge.now" 2>&1 &
  EDGE_PID=$!
  PIDS+=("$EDGE_PID")
  wait_line "$WORK/edge.now" '^edge: listening' 10 || { cat "$WORK/edge.now" >&2; echo "the edge did not start" >&2; exit 1; }
}
stop_edge() {
  kill "$EDGE_PID" 2>/dev/null || true
  wait "$EDGE_PID" 2>/dev/null || true
  cat "$WORK/edge.now" >> "$WORK/edge.log"
}
sql() {
  local sock
  sock=$(cat "$UL/run/mariadb.sockpath")
  mariadb --no-defaults --socket="$sock" -uroot -N chaos -e "$1"
}
# the address the server saved with the character when it logged out (0.0.0.0: none in 15 s)
last_ip() {
  local name ip=0.0.0.0
  name=$(envvalue CHAOS_LIVE_CHARACTER)
  for _ in $(seq 1 15); do
    # the engine keeps the address in network order, the first part in the lowest byte
    ip=$(sql "SELECT CONCAT_WS('.', lastip & 255, (lastip >> 8) & 255, (lastip >> 16) & 255, (lastip >> 24) & 255) FROM players WHERE name = '$name'")
    if [ "$ip" != 0.0.0.0 ]; then break; fi
    sleep 1
  done
  printf '%s\n' "$ip"
}

BAD=0
printf '# The game through the WebSocket bridge\n\n| Case | Verdict | Ping: samples, median, 95%% | What the client said |\n|---|---|---|---|\n' > "$OUT/report.md"

# run_case NAME enter|cut|refuse ws|tcp
run_case() {
  local name=$1 want=$2 way=$3 log="$WORK/$1.log" pid cut="" why="" said ping
  if [ "$want" = cut ]; then cut=1; fi
  sql "UPDATE players SET lastip = 0 WHERE name = '$(envvalue CHAOS_LIVE_CHARACTER)'"
  (
    set -a
    # shellcheck disable=SC1090
    . "$ENVF"
    set +a
    unset CHAOS_CLIENT_KEY
    export CHAOS_LOOTTOUR=1 CHAOS_TUNNEL_CUT="$cut" CHAOS_UPDATE_OFF=1 LIBGL_ALWAYS_SOFTWARE=1 ALSOFT_DRIVERS=null HOME="$WORK/home-$name"
    mkdir -p "$HOME"
    cd "$GAME"
    exec ./chaos-client
  ) > "$log" 2>&1 &
  pid=$!
  PIDS+=("$pid")
  for _ in $(seq 1 1000); do
    if [ "$cut" = 1 ] && grep -q 'tunnel: waiting for the cut' "$log" 2>/dev/null; then
      kill -USR1 "$EDGE_PID"
      cut="done"
    fi
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.5
  done
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  redact "$log" > "$OUT/$name.log"
  said=$(grep -oE 'tunnel: (refused|box|entered|moved|cut|done|error).*' "$OUT/$name.log" | sed 's/^tunnel: //' | paste -sd ';' || true)
  ping=$(sed -nE 's/.*tunnel: ping ([-0-9 ]+).*/\1/p' "$OUT/$name.log" | tail -n 1)
  if [ "$want" = refuse ]; then
    grep -q 'tunnel: refused ..*' "$log" || why="$why; no message"
    grep -q 'tunnel: box yes' "$log" || why="$why; the message is not on the screen"
    grep -q 'tunnel: done refused' "$log" || why="$why; it did not end refused"
  else
    grep -q 'tunnel: entered ' "$log" || why="$why; it did not enter the game"
    grep -q 'tunnel: moved ' "$log" || why="$why; the teleport did not arrive"
    [ "${ping%% *}" -ge 3 ] 2>/dev/null || why="$why; fewer than 3 pings"
    if [ "$want" = cut ]; then grep -q 'tunnel: done cut' "$log" || why="$why; the cut was not seen"
    else grep -q 'tunnel: done ok' "$log" || why="$why; it did not end ok"; fi
    local host='127\.0\.0\.1' ip
    [ "$way" = tcp ] || host="wss://$NAME:8443/game"
    grep -qE "tunnel: login host .*, game host $host" "$log" || why="$why; not the address of this case"
    if [ "$want" != cut ]; then   # a cut character stays in the game for a while: nothing saved yet
      ip=$(last_ip)
      echo "$name: the server saw $ip"
      if [ "$way" = tcp ]; then [ "$ip" = 127.0.0.1 ] || why="$why; the server saw $ip"
      else [ "$ip" = "$PLAYER_IP" ] || why="$why; the server saw $ip, not the player's $PLAYER_IP"; fi
    fi
  fi
  if [ -z "$why" ]; then
    echo "OK   $name: $said"
    echo "| $name | OK | $ping | $said |" >> "$OUT/report.md"
  else
    BAD=$((BAD + 1))
    echo "FAIL $name$why" >&2
    echo "| $name | FAIL$why | $ping | $said |" >> "$OUT/report.md"
    tail -n 40 "$OUT/$name.log" >&2
  fi
}

python3 -I "$REPO/client/tools/set_server_host.py" "$GAME" 127.0.0.1
run_case direct enter tcp

sudo -n iptables -I "${RULE[@]}"
CLOSED=1
for port in 7171 7172; do
  if timeout 5 bash -c "exec 3<> /dev/tcp/127.0.0.1/$port" 2>/dev/null; then echo "port $port is still open to 127.0.0.1" >&2; exit 1; fi
done
python3 -I "$REPO/client/tools/set_server_host.py" "$GAME" 127.0.0.1 --ws-url "wss://$NAME:8443"
start_bridge
start_edge 0
run_case tunnel enter ws
run_case cut cut ws
run_case back enter ws
stop_edge
start_edge 40
run_case far enter ws
health=$(curl -fsS --max-time 5 http://127.0.0.1:8099/healthz || true)
echo "bridge: $health"
printf '\nBridge: %s\n' "$health" >> "$OUT/report.md"
kill "$BRIDGE_PID"
wait "$BRIDGE_PID" 2>/dev/null || true
run_case nobridge refuse ws
stop_edge

redact "$WORK/bridge.log" > "$OUT/bridge.log"
redact "$WORK/edge.log" > "$OUT/edge.log"
cat "$OUT/report.md"
[ "$BAD" = 0 ] || { cat "$OUT/bridge.log" "$OUT/edge.log" >&2; echo "$BAD case(s) failed" >&2; exit 1; }
