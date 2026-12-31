#!/usr/bin/env bash
# Cinders of Chaos backup: a gzip'd mysqldump of the game database plus, when it changed, an archive of the server's
# config.lua and data/ (without the map .otbm files and logs). Keeps the last N days. Restore: restore.sh (docs/LAUNCH.md section 7).
#
# usage: server/tools/backup.sh [--dir DIR] [--keep-days N] [--server-dir DIR] [--db NAME]
#                               [--save-service UNIT | --save-pid PID] [--save-exe PATH] [--save-pid-file FILE]
#                               [--save-min-uptime SECS] [--save-log FILE] [--no-data] [--dry-run]
#
# Settings come from the environment (/etc/chaos/chaos.env, see server/deploy/chaos.env.example), options override them:
#   CHAOS_DB_HOST CHAOS_DB_PORT CHAOS_DB_USER CHAOS_DB_PASS CHAOS_DB_NAME   the database (password never on a command line:
#                                                                           a temporary option file, mode 0600)
#   CHAOS_DB_SOCKET: a Unix socket instead of host and port. mariadb-dump is used when there is no mysqldump.
#   CHAOS_BACKUP_DIR (default /var/backups/chaos), CHAOS_BACKUP_KEEP_DAYS (default 14), CHAOS_SERVER_DIR
#   Free-space reserve (O1335): requires max(5 GiB, 10% of volume, 3x newest intact copy) free before starting and
#   while streaming compressed chunks into a temporary file on the same volume before atomic rename.
# --save-service UNIT / --save-pid PID: send SIGUSR1 first ONLY after proving the target catches SIGUSR1 (SigCgt in
# /proc/PID/status), matches --save-exe (when given), has been up for --save-min-uptime seconds and logged "Server
# Online" (when --save-exe and --save-log are given), using PID+starttime and pidfd_send_signal to prevent PID reuse
# races. If unproven, logs why and dumps without signaling.
# --save-log FILE (the engine's console log): the wait ends as soon as the engine prints "> Saved in steps:" after the
# signal (polled twice a second), --save-wait stays the longest wait; without confirmation, logs "save não confirmado".
#
# Files: DIR/db/chaos-db-<name>-YYYYmmdd-HHMMSS.sql.gz and DIR/data/chaos-data-YYYYmmdd-HHMMSS.tar.gz (a data archive is
# only written when config.lua or data/ differ from the newest intact archive, compared by a checksum list). Every dump
# is checked with gzip -t, minimum size and must end with mysqldump's "Dump completed" line. Exit status != 0 on error.
set -euo pipefail
umask 077

DIR=${CHAOS_BACKUP_DIR:-/var/backups/chaos}
KEEP=${CHAOS_BACKUP_KEEP_DAYS:-14}
SERVER=${CHAOS_SERVER_DIR:-}
DB=${CHAOS_DB_NAME:-}
SAVE_SERVICE=""
SAVE_PID=""
SAVE_EXE=""
SAVE_PID_FILE=""
SAVE_MIN_UPTIME=${CHAOS_BACKUP_MIN_UPTIME_S:-0}
SAVE_WAIT=15
SAVE_LOG=""
DATA=1
DRY=0
MIN_DB_BYTES=${CHAOS_BACKUP_MIN_DB_BYTES:-20}
MIN_DATA_BYTES=${CHAOS_BACKUP_MIN_DATA_BYTES:-20}

die() { echo "backup: $*" >&2; exit 1; }
log() { echo "[$(date '+%F %T')] $*"; }

while [ $# -gt 0 ]; do
	case "$1" in
		--dir) DIR=${2:?}; shift 2 ;;
		--keep-days) KEEP=${2:?}; shift 2 ;;
		--server-dir) SERVER=${2:?}; shift 2 ;;
		--db) DB=${2:?}; shift 2 ;;
		--save-service) SAVE_SERVICE=${2:?}; shift 2 ;;
		--save-pid) SAVE_PID=${2:?}; shift 2 ;;
		--save-exe) SAVE_EXE=${2:?}; shift 2 ;;
		--save-pid-file) SAVE_PID_FILE=${2:?}; shift 2 ;;
		--save-min-uptime) SAVE_MIN_UPTIME=${2:?}; shift 2 ;;
		--save-wait) SAVE_WAIT=${2:?}; shift 2 ;;
		--save-log) SAVE_LOG=${2:?}; shift 2 ;;
		--no-data) DATA=0; shift ;;
		--dry-run) DRY=1; shift ;;
		-h|--help) sed -n '2,24p' "$0"; exit 0 ;;
		*) die "unknown option $1 (see --help)" ;;
	esac
done

[ -n "$DB" ] || die "no database: set CHAOS_DB_NAME or pass --db"
[[ "$KEEP" =~ ^[0-9]+$ ]] || die "--keep-days must be a number"
[[ "$SAVE_WAIT" =~ ^[0-9]+$ ]] || die "--save-wait must be a number"
[[ "$SAVE_MIN_UPTIME" =~ ^[0-9]+$ ]] || die "--save-min-uptime must be a number"
DUMP=mysqldump
command -v mysqldump >/dev/null || DUMP=mariadb-dump
command -v "$DUMP" >/dev/null || die "mysqldump (or mariadb-dump) not found"
if [ "$DATA" = 1 ] && [ -n "$SERVER" ]; then
	[ -f "$SERVER/config.lua" ] && [ -d "$SERVER/data" ] || die "$SERVER is not a server folder (config.lua, data/)"
fi

STAMP=$(date '+%Y%m%d-%H%M%S')
DBFILE="$DIR/db/chaos-db-$DB-$STAMP.sql.gz"
if [ "$DRY" = 1 ]; then
	log "dry run: would dump \`$DB\` to $DBFILE, keep $KEEP day(s)${SERVER:+, archive $SERVER when it changed}"
	exit 0
fi

command -v python3 >/dev/null || die "python3 is required for backup safety checks"
mkdir -p "$DIR/db" "$DIR/data"
exec 9>"$DIR/.lock"
flock -n 9 || die "another backup is running ($DIR/.lock)"

OPT=$(mktemp)
trap 'rm -f -- "$OPT" "$DBFILE.partial" "${TARTMP:-}"' EXIT
COMP=(gzip -1)
command -v pigz >/dev/null 2>&1 && COMP=(pigz -1)
COMP_STR="${COMP[*]}"
quote() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }
{
	echo "[client]"
	if [ -n "${CHAOS_DB_SOCKET:-}" ]; then
		echo "socket=\"$(quote "$CHAOS_DB_SOCKET")\""
	else
		if [ -n "${CHAOS_DB_HOST:-}" ]; then echo "host=\"$(quote "$CHAOS_DB_HOST")\""; fi
		if [ -n "${CHAOS_DB_PORT:-}" ]; then echo "port=$CHAOS_DB_PORT"; fi
	fi
	if [ -n "${CHAOS_DB_USER:-}" ]; then echo "user=\"$(quote "$CHAOS_DB_USER")\""; fi
	if [ -n "${CHAOS_DB_PASS:-}" ]; then echo "password=\"$(quote "$CHAOS_DB_PASS")\""; fi
} > "$OPT"

# O1335: integrity checks for DB dumps and data archives
valid_dump() {
	local f=$1 sz last
	[ -f "$f" ] && [ ! -L "$f" ] || return 1
	sz=$(stat -c %s "$f" 2>/dev/null || echo 0)
	[ "$sz" -ge "$MIN_DB_BYTES" ] || return 1
	gzip -t -- "$f" 2>/dev/null || return 1
	last=$(gzip -dc -- "$f" 2>/dev/null | tail -n 1 || true)
	[[ $last == "-- Dump completed"* ]]
}

valid_archive() {
	local f=$1 sz
	[ -f "$f" ] && [ ! -L "$f" ] || return 1
	sz=$(stat -c %s "$f" 2>/dev/null || echo 0)
	[ "$sz" -ge "$MIN_DATA_BYTES" ] || return 1
	gzip -t -- "$f" 2>/dev/null || return 1
	tar --force-local -tzf "$f" config.lua data >/dev/null 2>&1
}

newest_intact_size() {
	local kind=$1 dir=$2 glob_pat=$3 f sz=0
	shopt -s nullglob
	local files=()
	# shellcheck disable=SC2206
	files=($dir/$glob_pat)
	shopt -u nullglob
	if [ "${#files[@]}" -eq 0 ]; then echo 0; return 0; fi
	while IFS= read -r f; do
		[ -n "$f" ] || continue
		if [ "$kind" = db ]; then
			if valid_dump "$f"; then sz=$(stat -c %s "$f" 2>/dev/null || echo 0); break; fi
		else
			if valid_archive "$f"; then sz=$(stat -c %s "$f" 2>/dev/null || echo 0); break; fi
		fi
	done < <(ls -1t -- "${files[@]}" 2>/dev/null || true)
	echo "$sz"
}

# O1335: free-space reserve = max(5 GiB, 10% of volume, 3x newest intact copy), checked before and during chunked write.
# (Chunked write pattern adapted from QA reference; reserve formula per operational policy.)
backup_space() {
	local mode=$1 path=$2 last_bytes=${3:-0}
	python3 -I - "$mode" "$path" "$last_bytes" <<'PY'
import os, shutil, sys

mode, path, last_bytes = sys.argv[1], sys.argv[2], int(sys.argv[3])
directory = os.path.dirname(path) if mode == 'write' else path
sim = os.environ.get('CHAOS_BACKUP_SIM_DISK', '').strip()
written = 0

def disk_stats():
    if sim:
        tot_s, free_s = sim.split(':', 1)
        return int(tot_s), max(0, int(free_s) - written)
    du = shutil.disk_usage(directory)
    return du.total, du.free

def check_free(extra=0):
    total, free = disk_stats()
    reserve = max(5 * 1024 * 1024 * 1024, int(total * 0.10), 3 * last_bytes)
    if free < reserve + extra:
        raise OSError(
            'insufficient free space in %s: free=%d B, need>=%d B (reserve max(5GiB, 10%%=%d B, 3x_last=%d B) + %d B)'
            % (directory, free, reserve + extra, int(total * 0.10), 3 * last_bytes, extra)
        )

try:
    check_free(0)
    if mode == 'write':
        with open(path, 'xb', buffering=0) as dest:
            for chunk in iter(lambda: sys.stdin.buffer.read(1024 * 1024), b''):
                check_free(len(chunk))
                if dest.write(chunk) != len(chunk):
                    raise OSError('short write to %s' % path)
                written += len(chunk)
            os.fsync(dest.fileno())
except OSError as e:
    sys.exit('backup: %s' % e)
PY
}

# O1335: prove SIGUSR1 handler (SigCgt), exe, uptime, online log and PID+starttime before sending SIGUSR1 via pidfd.
safe_signal_save() {
	local pid=$1 exe=$2 min_up=$3 logf=$4 pidfile=$5
	python3 -I - "$pid" "$exe" "$min_up" "$logf" "$pidfile" <<'PY'
import os, signal, sys

pid = int(sys.argv[1])
want_exe = sys.argv[2]
min_up = int(sys.argv[3])
log_path = sys.argv[4]
pid_file = sys.argv[5]
usr1_bit = 1 << (signal.SIGUSR1 - 1)

def read_starttime(p):
    raw = open(f'/proc/{p}/stat', encoding='utf-8', errors='replace').read()
    rp = raw.rfind(')')
    if rp < 0:
        raise ValueError('bad stat format')
    fields = raw[rp + 2:].split()
    return int(fields[19])

def catches_usr1(p):
    for line in open(f'/proc/{p}/status', encoding='utf-8', errors='replace'):
        if line.startswith('SigCgt:'):
            mask = int(line.split(':', 1)[1].strip(), 16)
            return (mask & usr1_bit) != 0, mask
    return False, 0

try:
    if pid_file:
        cur_pid = int(open(pid_file, encoding='utf-8').read().strip().splitlines()[0])
        if cur_pid != pid:
            sys.stderr.write(f'backup: skipping SIGUSR1: pid file changed ({pid} -> {cur_pid})\n')
            sys.exit(1)

    caught, mask = catches_usr1(pid)
    if not caught:
        sys.stderr.write(f'backup: skipping SIGUSR1: pid {pid} does not catch SIGUSR1 (SigCgt={mask:x})\n')
        sys.exit(1)

    if want_exe:
        actual_exe = os.path.realpath(f'/proc/{pid}/exe')
        expect_exe = os.path.realpath(want_exe)
        if actual_exe != expect_exe:
            sys.stderr.write(f'backup: skipping SIGUSR1: pid {pid} exe ({actual_exe}) != expected ({expect_exe})\n')
            sys.exit(1)

    start_ticks = read_starttime(pid)
    if min_up > 0:
        sys_up = float(open('/proc/uptime', encoding='utf-8').read().split()[0])
        clk = os.sysconf('SC_CLK_TCK')
        proc_up = sys_up - (start_ticks / float(clk))
        if proc_up < min_up:
            sys.stderr.write(f'backup: skipping SIGUSR1: pid {pid} uptime {proc_up:.1f}s < min {min_up}s\n')
            sys.exit(1)

    if want_exe and log_path:
        if not os.path.isfile(log_path):
            sys.stderr.write(f'backup: skipping SIGUSR1: server log missing ({log_path})\n')
            sys.exit(1)
        if 'Server Online' not in open(log_path, encoding='utf-8', errors='replace').read():
            sys.stderr.write(f'backup: skipping SIGUSR1: no "Server Online" in {log_path}\n')
            sys.exit(1)

    # Re-read PID file right before opening pidfd / signaling
    if pid_file:
        cur_pid = int(open(pid_file, encoding='utf-8').read().strip().splitlines()[0])
        if cur_pid != pid:
            sys.stderr.write(f'backup: skipping SIGUSR1: pid file changed before signal ({pid} -> {cur_pid})\n')
            sys.exit(1)

    if hasattr(os, 'pidfd_open') and hasattr(signal, 'pidfd_send_signal'):
        fd = os.pidfd_open(pid, 0)
        try:
            # Verify starttime and SigCgt again while holding pidfd (atomic against PID reuse)
            if read_starttime(pid) != start_ticks:
                sys.stderr.write(f'backup: skipping SIGUSR1: pid {pid} starttime changed before signal\n')
                sys.exit(1)
            caught2, mask2 = catches_usr1(pid)
            if not caught2:
                sys.stderr.write(f'backup: skipping SIGUSR1: pid {pid} SigCgt changed ({mask2:x})\n')
                sys.exit(1)
            signal.pidfd_send_signal(fd, signal.SIGUSR1)
        finally:
            os.close(fd)
    else:
        if read_starttime(pid) != start_ticks:
            sys.stderr.write(f'backup: skipping SIGUSR1: pid {pid} starttime changed before signal\n')
            sys.exit(1)
        os.kill(pid, signal.SIGUSR1)
except (OSError, ValueError) as e:
    sys.stderr.write(f'backup: skipping SIGUSR1: could not verify pid {pid} ({e})\n')
    sys.exit(1)
PY
}

# wait_saved FROM: until the engine log, after byte FROM, has the "Saved in steps" line (the end of the save pass), at most
# SAVE_WAIT seconds; without confirmation, logs "save não confirmado" and proceeds with the dump
wait_saved() {
	local from=$1 i n=$((SAVE_WAIT * 2))
	if [ -z "$SAVE_LOG" ] || [ ! -r "$SAVE_LOG" ]; then
		sleep "$SAVE_WAIT"
		log "save não confirmado (no readable --save-log): dumping as it is"
		return 0
	fi
	for ((i = 0; i < n; i++)); do
		# counted, not `grep -q`: that one leaves at the match, tail gets SIGPIPE on a busy log and pipefail says "no"
		if [ "$(tail -c +"$((from + 1))" "$SAVE_LOG" 2>/dev/null | grep -c '> Saved in steps:')" -gt 0 ]; then
			log "the engine finished the save after about $((i / 2)) s"
			return 0
		fi
		sleep 0.5
	done
	log "save não confirmado (no 'Saved in steps' line in ${SAVE_WAIT}s): dumping as it is"
}
log_end() { if [ -n "$SAVE_LOG" ]; then stat -c %s "$SAVE_LOG" 2>/dev/null || echo 0; else echo 0; fi; }

# 0. Preflight disk reserve check BEFORE signaling or writing anything
LAST_DB_BYTES=${CHAOS_BACKUP_SIM_LAST_BYTES:-$(newest_intact_size db "$DIR/db" "chaos-db-$DB-*.sql.gz")}
backup_space check "$DIR/db" "$LAST_DB_BYTES"

# 1. ask the engine to save ONLY when target identity and SIGUSR1 handler are proven
if [ -n "$SAVE_SERVICE" ]; then
	if systemctl is-active --quiet "$SAVE_SERVICE"; then
		svc_pid=$(systemctl show -p MainPID --value "$SAVE_SERVICE" 2>/dev/null || echo 0)
		if [[ "$svc_pid" =~ ^[1-9][0-9]*$ ]]; then
			from=$(log_end)
			if safe_signal_save "$svc_pid" "$SAVE_EXE" "$SAVE_MIN_UPTIME" "$SAVE_LOG" ""; then
				log "asked $SAVE_SERVICE (pid $svc_pid) to save, waiting up to ${SAVE_WAIT}s"
				wait_saved "$from"
			else
				log "$SAVE_SERVICE (pid $svc_pid) not proven ready for SIGUSR1; dumping without save"
			fi
		else
			log "$SAVE_SERVICE has no MainPID; dumping without save"
		fi
	else
		log "$SAVE_SERVICE is not running, dumping as it is"
	fi
elif [ -n "$SAVE_PID" ]; then
	from=$(log_end)
	if safe_signal_save "$SAVE_PID" "$SAVE_EXE" "$SAVE_MIN_UPTIME" "$SAVE_LOG" "$SAVE_PID_FILE"; then
		log "asked pid $SAVE_PID to save, waiting up to ${SAVE_WAIT}s"
		wait_saved "$from"
	else
		log "pid $SAVE_PID not proven ready for SIGUSR1; dumping without save"
	fi
fi

# 2. the database: one consistent InnoDB snapshot, streamed with live disk-reserve enforcement into a temp file
if ! "$DUMP" --defaults-extra-file="$OPT" --single-transaction --quick --routines --triggers --events --hex-blob \
	--default-character-set=utf8mb4 "$DB" | "${COMP[@]}" | backup_space write "$DBFILE.partial" "$LAST_DB_BYTES"; then
	rm -f -- "$DBFILE.partial"
	die "database dump failed"
fi
valid_dump "$DBFILE.partial" || { rm -f -- "$DBFILE.partial"; die "the dump is incomplete or invalid (expected a valid gzip ending with 'Dump completed')"; }
mv -f -- "$DBFILE.partial" "$DBFILE"
log "database \`$DB\`: $DBFILE ($(du -h "$DBFILE" | cut -f1))"

# 3. the server's data, only when it changed since the last INTACT archive
shopt -s nullglob
newest_archive=""
for archive in "$DIR/data/chaos-data-"*.tar.gz; do
	[ -f "$archive" ] && [ ! -L "$archive" ] || continue
	if [[ -z "$newest_archive" || "$archive" -nt "$newest_archive" ]]; then
		newest_archive=$archive
	fi
done
shopt -u nullglob
if [ "$DATA" = 1 ] && [ -n "$SERVER" ]; then
	SUMS=$(cd "$SERVER" && find config.lua data -type f ! -name '*.otbm' ! -path 'data/logs/*' ! -path 'data/reports/*' \
		-print0 | sort -z | xargs -0 sha1sum | sha1sum | cut -d' ' -f1)
	if [ -f "$DIR/data/.last" ] && [ "$(cat "$DIR/data/.last")" = "$SUMS" ] && [ -n "$newest_archive" ] && valid_archive "$newest_archive"; then
		log "server data unchanged since the last intact archive"
	else
		LAST_DATA_BYTES=$(newest_intact_size data "$DIR/data" "chaos-data-*.tar.gz")
		backup_space check "$DIR/data" "$LAST_DATA_BYTES"
		TARTMP="$DIR/data/chaos-data-$STAMP.tar.gz.partial"
		try=1
		while :; do
			if tar -C "$SERVER" --exclude='*.otbm' --exclude='data/logs' --exclude='data/reports' -I "$COMP_STR" -cf - config.lua data | backup_space write "$TARTMP" "$LAST_DATA_BYTES"; then
				break
			else
				status=("${PIPESTATUS[@]}")
			fi
			[ "${status[1]}" = 0 ] || { rm -f -- "$TARTMP"; die "writing the data archive failed"; }
			rc=${status[0]}
			[ "$rc" = 1 ] || { rm -f -- "$TARTMP"; die "tar failed (status $rc)"; }
			[ "$try" -lt 3 ] || { rm -f -- "$TARTMP"; die "files changed while archiving data (3 tries); keeping previous archive"; }
			log "files under data/ changed while they were archived; try $((try + 1)) of 3 in 2 s"
			rm -f -- "$TARTMP"
			try=$((try + 1))
			sleep 2
		done
		valid_archive "$TARTMP" || { rm -f -- "$TARTMP"; die "the data archive is invalid"; }
		mv -f -- "$TARTMP" "$DIR/data/chaos-data-$STAMP.tar.gz"
		echo "$SUMS" > "$DIR/data/.last"
		log "server data: $DIR/data/chaos-data-$STAMP.tar.gz ($(du -h "$DIR/data/chaos-data-$STAMP.tar.gz" | cut -f1))"
	fi
fi

# 4. retention: NEVER delete the last intact copy; corrupt copies warn and do not count as good.
prune_set() {
	local kind=$1 dir=$2 glob_pat=$3 keep="" f
	shopt -s nullglob
	local files=()
	# shellcheck disable=SC2206
	files=($dir/$glob_pat)
	shopt -u nullglob
	[ "${#files[@]}" -gt 0 ] || return 0
	# Sort newest-first by mtime; find the newest INTACT copy
	local sorted=()
	while IFS= read -r f; do
		[ -n "$f" ] && sorted+=("$f")
	done < <(ls -1t -- "${files[@]}" 2>/dev/null || true)
	for f in "${sorted[@]}"; do
		if [ "$kind" = db ]; then
			if valid_dump "$f"; then
				[ -n "$keep" ] || keep="$f"
			else
				log "warning: corrupt DB backup ignored by retention: $f" >&2
			fi
		else
			if valid_archive "$f"; then
				[ -n "$keep" ] || keep="$f"
			else
				log "warning: corrupt data archive ignored by retention: $f" >&2
			fi
		fi
	done
	if [ -z "$keep" ]; then
		log "warning: no intact $kind backup found in $dir; skipping retention" >&2
		return 0
	fi
	# Delete expired files ONLY when strictly older than the newest intact copy (so the last intact copy is never removed)
	for f in "${sorted[@]}"; do
		[ "$f" = "$keep" ] && continue
		if [ "$keep" -nt "$f" ] && [ -n "$(find "$f" -maxdepth 0 -type f -mtime +"$KEEP" -print 2>/dev/null)" ]; then
			rm -f -- "$f" && log "removed $f (older than $KEEP days; intact copy kept: $keep)"
		fi
	done
}
prune_set db "$DIR/db" "chaos-db-$DB-*.sql.gz"
prune_set data "$DIR/data" "chaos-data-*.tar.gz"
log "done"
