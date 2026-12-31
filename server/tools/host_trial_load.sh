#!/usr/bin/env bash
# Host trial, part 2: the game server load test on the rented VPS itself (docs/HOST_TRIAL.md, server/README.md
# "Load test on the full map"). Bots and server run on the same box and talk over 127.0.0.1 only.
#
#   sudo bash server/tools/host_trial_load.sh --pkg DIR [--counts 300,400] [--duration 600] [--ramp 0.5]
#                                             [--classes] [--out DIR] [--keep] [--cleanup-only]
#
#   --pkg DIR      the extracted Linux server package (CindersOfChaos-Server-Linux.tar.gz of a winpkg-<n> release),
#                  started once with ./start-server.sh so that chaos.env and the database exist
#   --counts       bot counts, one run each (default 300,400)
#   --duration     seconds at full load per run, after the ramp (default 600)
#   --classes      bots with area classes and their spell rotations (server/README.md "Load test with area
#                  classes"); default: level 100 bots that walk, talk and fight (setup --spread, run --hunt)
#   --keep         leave the bots, the test scripts and the test config in place (default: clean up at the end)
#   --cleanup-only only the clean up of an earlier run
#
# For each count: a mark line in logs/server.log, server/tools/loadtest.py run (with the probe's game loop lag, the
# engine's CPU per thread and RSS), host_trial.py sample (whole machine CPU without the bots, steal, MemAvailable,
# swap) and host_trial.py load-report (verdict). Output in --out: loadtest_<n>.txt, samples_<n>.jsonl,
# host_trial_load_<n>.txt / .json, and host_trial_load_report.txt with all counts.
# Test changes, all undone by the clean up: the TEST ONLY scripts server/tools/loadtest_probe.lua and loadtest_hunt.lua
# as data/scripts/zz_loadtest_*.lua; config.lua with slowTaskLogMs = 100 and maxPlayers = the largest count + 10
# (a copy is kept as config.lua.host-trial.bak); the loadbot accounts in the package database. Never run it against
# a server with real players.
set -euo pipefail

HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
PKG=""
COUNTS="300,400"
DURATION=600
RAMP=0.5
CLASSES=0
OUT="$PWD/host_trial_load"
KEEP=0
ONLY_CLEAN=0
while [ $# -gt 0 ]; do
  case "$1" in
    --pkg) PKG=$(readlink -f "$2"); shift ;;
    --counts) COUNTS=$2; shift ;;
    --duration) DURATION=$2; shift ;;
    --ramp) RAMP=$2; shift ;;
    --classes) CLASSES=1 ;;
    --out) OUT=$(readlink -f "$2"); shift ;;
    --keep) KEEP=1 ;;
    --cleanup-only) ONLY_CLEAN=1 ;;
    -h|--help) sed -n '2,26p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

[ -n "$PKG" ] || { echo "--pkg DIR is required (the extracted Linux server package)" >&2; exit 2; }
SRV="$PKG/server"
LOG="$PKG/logs/server.log"
CFG="$SRV/config.lua"
for f in "$SRV/tfs" "$PKG/start-server.sh" "$PKG/stop-server.sh" "$CFG"; do
  [ -e "$f" ] || { echo "not a Linux server package folder: $f is missing" >&2; exit 2; }
done
[ -f "$PKG/chaos.env" ] || { echo "start the package once first (./start-server.sh), so that chaos.env exists" >&2; exit 2; }
[[ $COUNTS =~ ^[0-9]+(,[0-9]+)*$ ]] || { echo "--counts must be numbers separated by commas" >&2; exit 2; }
MAX=$(tr ',' '\n' <<<"$COUNTS" | sort -n | tail -1)
if [ $ONLY_CLEAN -eq 0 ] && [ $CLASSES -eq 0 ] && [ ! -f "$SRV/data/chaos_poi.lua" ]; then
  echo "host_trial_load: $SRV/data/chaos_poi.lua is missing (campaign-world packages do not ship the base map's chaos_poi.lua; rerun with --classes)" >&2
  exit 2
fi

set -a
# shellcheck disable=SC1091
. "$PKG/chaos.env"
set +a

# O1338: host_trial_load.sh is strictly for a Linux server package and its own local database.
if [ "${CHAOS_DB_HOST:-127.0.0.1}" != "127.0.0.1" ]; then
  echo "host_trial_load: refusing CHAOS_DB_HOST=${CHAOS_DB_HOST} (must be 127.0.0.1, the package's own database)" >&2
  exit 2
fi
if [ ! -d "$PKG/database" ]; then
  echo "host_trial_load: package database folder is missing ($PKG/database)" >&2
  exit 2
fi
if [ -L "$PKG/database" ]; then
  echo "host_trial_load: refusing symlink package database ($PKG/database)" >&2
  exit 2
fi
PKG_REAL=$(python3 -I -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$PKG")
DB_REAL=$(python3 -I -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$PKG/database")
if [ "$DB_REAL" != "$PKG_REAL/database" ]; then
  echo "host_trial_load: refusing package database ($DB_REAL) outside package root ($PKG_REAL)" >&2
  exit 2
fi

# loadtest.py calls "mysql". Prefer the package's bundled MariaDB client when present and pass --skip-ssl
# only on local 127.0.0.1 connections (MariaDB 11.4+ defaults to TLS, while the package DB has no TLS cert)
# when the client supports --skip-ssl (O1338). Read --help into a variable instead of piping to grep -q so
# pipefail cannot fail with SIGPIPE when --help writes more than a pipe buffer. When no bundled client
# exists, the system "mysql" is used unchanged.
SHIM=""
NEED_CLEANUP=0
RESTART_ON_CLEANUP=0

cleanup_shim() {
  [ -n "$SHIM" ] || return 0
  if ! rm -rf "$SHIM"; then
    echo "host_trial_load: failed to remove temporary shim directory ($SHIM)" >&2
    return 1
  fi
  SHIM=""
  return 0
}

on_exit() {
  local orig_rc=$?
  trap - EXIT
  local clean_rc=0
  if [ "$NEED_CLEANUP" -eq 1 ] && [ "$KEEP" -eq 0 ]; then
    cleanup || clean_rc=$?
  else
    if [ "$NEED_CLEANUP" -eq 1 ] && [ "$KEEP" -eq 1 ] && [ "$orig_rc" -ne 0 ]; then
      echo "host_trial_load: --keep set; leaving partial test files and config in place after failure (rc=$orig_rc)" >&2
    fi
    cleanup_shim || clean_rc=$?
  fi
  if [ "$orig_rc" -ne 0 ]; then
    exit "$orig_rc"
  fi
  exit "$clean_rc"
}
trap on_exit EXIT

if [ -x "$PKG/mariadb/bin/mariadb" ]; then
  SHIM=$(mktemp -d)
  mdb_help=$("$PKG/mariadb/bin/mariadb" --help 2>&1 || true)
  {
    printf '#!/usr/bin/env bash\n'
    if [[ $mdb_help == *--skip-ssl* ]]; then
      # shellcheck disable=SC2016
      printf 'if [[ ${1:-} == --defaults-* || ${1:-} == --no-defaults ]]; then\n'
      # shellcheck disable=SC2016
      printf '  first=$1; shift\n'
      # shellcheck disable=SC2016
      printf '  exec %q "$first" --skip-ssl "$@"\n' "$PKG/mariadb/bin/mariadb"
      printf 'fi\n'
      printf 'exec %q --skip-ssl "$@"\n' "$PKG/mariadb/bin/mariadb"
    else
      printf 'exec %q "$@"\n' "$PKG/mariadb/bin/mariadb"
    fi
  } > "$SHIM/mysql"
  chmod 0755 "$SHIM/mysql"
  PATH="$SHIM:$PATH"
fi

LT=(python3 -I "$HERE/loadtest.py")
# shellcheck disable=SC2054  # the commas belong to the option values
CLASS_ARGS=(--classes "Elementalist:5,Berserker:4,Mystic:3,Beastmaster:3,Inquisitor:2,Bone Lord:2,Lich:1,Illusionist:1,Warrior:1,Deadeye:1,Thief:1,Monk:1,Samurai:1"
            --levels "100,300,600,1000" --server-data "$SRV")

running() { [ -f "$PKG/run/start.pid" ] && kill -0 "$(cat "$PKG/run/start.pid")" 2>/dev/null; }

restart_server() {
  if running; then
    echo "Stopping the game server (it saves) ..."
    (cd "$PKG" && ./stop-server.sh) || true
    for _ in $(seq 1 120); do running || break; sleep 1; done
  fi
  local offset
  offset=$(stat -c %s "$LOG" 2>/dev/null || echo 0)
  (cd "$PKG" && ./start-server.sh -d) || return 1
  echo "Waiting for \"Server Online\" (the map takes a few minutes) ..."
  for _ in $(seq 1 900); do
    # counted, not `grep -q`: that one leaves at the match, tail gets SIGPIPE on a busy log and pipefail says "no"
    if [ "$(tail -c +"$((offset + 1))" "$LOG" 2>/dev/null | grep -c "Server Online")" -gt 0 ]; then
      echo "Server online."
      return 0
    fi
    sleep 1
  done
  echo "The server did not come online within 15 minutes: see $LOG" >&2
  return 1
}

# O1338: prove via SELECT @@datadir that the running database is $PKG_REAL/database before any DELETE, setup or file edit.
verify_package_db() {
  python3 -I - "$PKG_REAL" "$DB_REAL" <<'PY' || return $?
import os, shutil, subprocess, sys, tempfile

pkg_real = os.path.realpath(sys.argv[1])
expected = os.path.realpath(sys.argv[2])
if expected != os.path.join(pkg_real, 'database'):
    sys.stderr.write('host_trial_load: refusing package database (%s) outside package root (%s)\n' % (expected, pkg_real))
    sys.exit(2)
fd, opt = tempfile.mkstemp(prefix='chaos_ht_db_', suffix='.cnf')
try:
    os.chmod(opt, 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write('[client]\n')
        for key, env in (('user', 'CHAOS_DB_USER'), ('password', 'CHAOS_DB_PASS'),
                         ('host', 'CHAOS_DB_HOST'), ('port', 'CHAOS_DB_PORT')):
            val = os.environ.get(env, '')
            if val:
                f.write('%s="%s"\n' % (key, val.replace('\\', '\\\\').replace('"', '\\"')))
    db = os.environ.get('CHAOS_DB_NAME', 'chaos')
    cmd = [shutil.which('mysql') or 'mysql', '--defaults-extra-file=' + opt, '--batch', '--skip-column-names', db]
    proc = subprocess.run(cmd, input=b'SELECT @@datadir;\n', stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = proc.stdout.decode(errors='replace').strip()
    if proc.returncode != 0 or not out:
        sys.stderr.write('host_trial_load: could not verify package database @@datadir (rc=%d): %s\n' % (proc.returncode, out))
        sys.exit(2)
    actual_raw = out.splitlines()[-1].strip()
    if not actual_raw:
        sys.stderr.write('host_trial_load: empty @@datadir from database; refusing to continue\n')
        sys.exit(2)
    actual = os.path.realpath(actual_raw)
    if actual != expected or os.path.commonpath([pkg_real, actual]) != pkg_real:
        sys.stderr.write('host_trial_load: refusing database whose @@datadir (%s) != package database (%s)\n' % (actual, expected))
        sys.exit(2)
finally:
    if os.path.exists(opt):
        os.unlink(opt)
PY
}

set_config() {
  [ -f "$CFG.host-trial.bak" ] || cp -p "$CFG" "$CFG.host-trial.bak"
  python3 -I - "$CFG" "$((MAX + 10))" <<'PY'
import re, sys
path, maxp = sys.argv[1], sys.argv[2]
text = open(path, encoding='utf-8', errors='surrogateescape').read()
for key, val in (('slowTaskLogMs', '100'), ('maxPlayers', maxp)):
    line = '%s = %s  -- host trial (server/tools/host_trial_load.sh); the clean up restores config.lua' % (key, val)
    text, n = re.subn(r'^[ \t]*%s[ \t]*=.*$' % key, lambda m: line, text, count=1, flags=re.M)
    if n == 0:
        text = text.rstrip('\n') + '\n' + line + '\n'
open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(text)
PY
}

cleanup() {
  set +e
  local clean_rc=0 lua_failed=0
  echo "Clean up: bots, test scripts, config.lua ..."
  if verify_package_db; then
    if ! "${LT[@]}" cleanup; then
      echo "loadtest.py cleanup failed: run it again with --cleanup-only" >&2
      clean_rc=1
    fi
  else
    echo "host_trial_load: skipping loadtest.py cleanup because package database could not be verified" >&2
    clean_rc=1
  fi
  for lua_f in "$SRV/data/scripts/zz_loadtest_probe.lua" "$SRV/data/scripts/zz_loadtest_hunt.lua"; do
    if [ -e "$lua_f" ] || [ -L "$lua_f" ]; then
      if ! rm -f "$lua_f"; then
        echo "host_trial_load: failed to remove $lua_f" >&2
        clean_rc=1
        lua_failed=1
      fi
    fi
  done
  if [ -f "$CFG.host-trial.bak" ]; then
    if ! mv -f "$CFG.host-trial.bak" "$CFG"; then
      echo "host_trial_load: failed to restore $CFG from $CFG.host-trial.bak" >&2
      clean_rc=1
    fi
  fi
  if [ "$lua_failed" -eq 1 ]; then
    echo "host_trial_load: test Lua script(s) could not be removed; leaving server stopped" >&2
    if running; then
      (cd "$PKG" && ./stop-server.sh) || true
    fi
  elif [ "$RESTART_ON_CLEANUP" -eq 1 ]; then
    if ! restart_server; then
      echo "host_trial_load: failed to restart server during cleanup" >&2
      clean_rc=1
    fi
  fi
  if ! cleanup_shim; then
    clean_rc=1
  fi
  return "$clean_rc"
}

if [ $ONLY_CLEAN -eq 1 ]; then
  running || restart_server
  verify_package_db
  RESTART_ON_CLEANUP=1
  NEED_CLEANUP=0
  rc=0
  cleanup || rc=$?
  exit "$rc"
fi

running || restart_server
verify_package_db

mkdir -p "$OUT"
NEED_CLEANUP=1
cp "$HERE/loadtest_probe.lua" "$SRV/data/scripts/zz_loadtest_probe.lua"
cp "$HERE/loadtest_hunt.lua" "$SRV/data/scripts/zz_loadtest_hunt.lua"
set_config
RESTART_ON_CLEANUP=1
restart_server
verify_package_db

echo "Creating $MAX bot characters ..."
"${LT[@]}" cleanup >/dev/null 2>&1 || true
verify_package_db
if [ $CLASSES -eq 1 ]; then
  "${LT[@]}" setup --count "$MAX" "${CLASS_ARGS[@]}" --power 1.6
else
  "${LT[@]}" setup --count "$MAX" --spread "$SRV/data/chaos_poi.lua"
fi

KEY=()
[ -f "$SRV/key.pem" ] && KEY=(--key "$SRV/key.pem")
: > "$OUT/host_trial_load_report.txt"
worst=0
for n in ${COUNTS//,/ }; do
  pid=$(cat "$PKG/run/server.pid")
  mark=$(date +%s)
  echo "[host-trial-mark $mark] load test with $n bots" >> "$LOG"
  echo "== $n bots: ramp $RAMP s apart, then $DURATION s at full load"
  run=(run --count "$n" --host 127.0.0.1 --port 7171 --duration "$DURATION" --ramp "$RAMP" --hunt
       --server-pid "$pid" --server-log "$LOG" "${KEY[@]}")
  [ $CLASSES -eq 0 ] || run+=("${CLASS_ARGS[@]}" --pull "8,6")
  "${LT[@]}" "${run[@]}" > "$OUT/loadtest_$n.txt" 2>&1 &
  ltpid=$!
  rm -f "$OUT/samples_$n.jsonl"
  python3 -I "$HERE/host_trial.py" sample "$OUT/samples_$n.jsonl" --step-s 5 --exclude-pid "$ltpid" &
  smppid=$!
  wait "$ltpid" || echo "loadtest.py ended with an error: see $OUT/loadtest_$n.txt"
  kill -TERM "$smppid" 2>/dev/null || true
  wait "$smppid" 2>/dev/null || true
  tail -n 25 "$OUT/loadtest_$n.txt"
  code=0
  python3 -I "$HERE/host_trial.py" load-report --count "$n" --loadtest-out "$OUT/loadtest_$n.txt" \
    --samples "$OUT/samples_$n.jsonl" --server-log "$LOG" --since "$mark" --out "$OUT" || code=$?
  [ $code -le 3 ] || { echo "load-report failed (exit $code)" >&2; exit $code; }
  [ $code -le $worst ] || worst=$code
  cat "$OUT/host_trial_load_$n.txt" >> "$OUT/host_trial_load_report.txt"
  echo "Cooling down for 60 s (the bots' logout saves) ..."
  sleep 60
done
echo "Load test done. Send $OUT/host_trial_load_report.txt (no IPs or passwords in it)."
exit $worst
