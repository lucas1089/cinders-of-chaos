#!/usr/bin/env bash
# Cinders of Chaos restore: puts a dump of server/tools/backup.sh back. The dump is proven BEFORE the game's database is
# touched: a damaged, cut, empty or still encrypted file never costs the data that is there. docs/LAUNCH.md section 7.
#
# usage (root): server/tools/restore.sh --check DUMP          only looks at the file; no database, changes nothing
#               server/tools/restore.sh --into NAME DUMP      into a NEW database NAME (restore drill); the game's stays
#               server/tools/restore.sh --replace DUMP        over the game's database (CHAOS_DB_NAME); the game is stopped
#   --env-file FILE   the settings (default /etc/chaos/chaos.env, or KIT/chaos.env with --kit)
#   --service UNIT    the game's unit (default chaos-server): --replace refuses while it runs
#   --kit DIR         Linux kit folder (e.g. /opt/chaos-trial): uses its env file and MariaDB; starts MariaDB on a
#                     private socket with --skip-networking when stopped and shuts it down on exit
#
# DUMP is a plain chaos-db-*.sql.gz. An off-site copy (.age, .gpg) is decrypted first (docs/LAUNCH.md section 7).
# What --replace does, in order; it stops at the first failure:
#   1. the file: not empty, a whole gzip, mysqldump's "Dump completed" as its last line, the game's tables in it;
#   2. the accounts the triggers run as (DEFINER). One that this machine does not have (a new machine, another host part)
#      is replaced by the game's own account: MariaDB would refuse to delete a character or found a guild (error 1449);
#   3. loads it into a scratch database and compares its tables and triggers with the file. The game's data is untouched;
#   4. only now drops the game's database and loads the same file there. Should this fail, the scratch copy stays;
#   5. prints accounts, characters, items, houses and guilds, before and after.
# It needs free disk for a second copy of the database. It keeps backup.sh out while it runs (the same lock file).
# It does not save the state it replaces: run backup.sh first (docs/LAUNCH.md "Rollback to the last backup").
# Exit status 0 only when the restored database was compared with the dump.
set -euo pipefail
umask 077

MODE=""
TARGET=""
DUMP=""
ENV_FILE=/etc/chaos/chaos.env
ENV_SET=0
SERVICE=chaos-server
KIT=""
KIT_DB_PID=""
KIT_ADMIN=()
DB_OWNER=""
KEEP_WORK=0
SHUTDOWN_WAIT=${CHAOS_RESTORE_SHUTDOWN_WAIT:-180}

die() { echo "restore: $*" >&2; exit 1; }
log() { echo "[$(date '+%F %T')] restore: $*"; }
mode() { [ -z "$MODE" ] || die "one of --check, --into, --replace"; MODE=$1; }

while [ $# -gt 0 ]; do
	case "$1" in
		--check) mode check; shift ;;
		--into) mode into; TARGET=${2:?}; shift 2 ;;
		--replace) mode replace; shift ;;
		--env-file) ENV_FILE=${2:?}; ENV_SET=1; shift 2 ;;
		--service) SERVICE=${2:?}; shift 2 ;;
		--kit) KIT=${2:?}; shift 2 ;;
		-h|--help) sed -n '2,23p' "$0"; exit 0 ;;
		-*) die "unknown option $1 (see --help)" ;;
		*) [ -z "$DUMP" ] || die "one dump at a time"; DUMP=$1; shift ;;
	esac
done
[ -n "$MODE" ] || die "say what to do: --check, --into NAME or --replace (see --help)"
[ -n "$DUMP" ] || die "no dump file given (see --help)"

WORK=$(mktemp -d)
SCRATCH=""          # a database this run made and drops again when it stops early
SQL=()
stop_kit_db() {
	if [ -z "$KIT_DB_PID" ]; then return 0; fi
	if ! kill -0 "$KIT_DB_PID" 2>/dev/null; then
		KIT_DB_PID=""
		return 0
	fi
	log "stopping the temporary kit database"
	"${KIT_ADMIN[@]}" --no-defaults --socket="$SOCKET" -u "$DB_OWNER" shutdown >/dev/null 2>&1 \
		|| kill -TERM "$KIT_DB_PID" 2>/dev/null || true
	for _ in $(seq 1 "$SHUTDOWN_WAIT"); do
		if ! kill -0 "$KIT_DB_PID" 2>/dev/null; then
			KIT_DB_PID=""
			return 0
		fi
		sleep 1
	done
	KEEP_WORK=1
	echo "restore: ERROR: temporary kit database (pid $KIT_DB_PID) did not stop within ${SHUTDOWN_WAIT}s; keeping $WORK. Do NOT start $SERVICE until pid $KIT_DB_PID has stopped." >&2
	return 1
}

cleanup() {
	if [ -n "$SCRATCH" ]; then "${SQL[@]}" -e "DROP DATABASE IF EXISTS \`$SCRATCH\`" || true; fi
	stop_kit_db || true
	if [ "$KEEP_WORK" = 0 ]; then rm -rf "$WORK"; fi
}
trap cleanup EXIT

# ---------------------------------------------------------------- 1. the file
[ -f "$DUMP" ] || die "no such file: $DUMP"
[ -s "$DUMP" ] || die "refused: $DUMP is empty"
gzip -t -- "$DUMP" 2>/dev/null || die "refused: $DUMP is not a whole gzip file (cut, damaged, or still encrypted)"
gzip -dc -- "$DUMP" | tail -n 1 > "$WORK/last"
grep -aq '^-- Dump completed' "$WORK/last" || die "refused: $DUMP is incomplete (its last line is not mysqldump's 'Dump completed')"
# the lines that make things: a row never starts a line with CREATE or /*!50 (mysqldump escapes the line breaks in it)
gzip -dc -- "$DUMP" | { LC_ALL=C grep -aE '^(CREATE |/\*!50)' || true; } > "$WORK/made"
TABLES=$(grep -ac '^CREATE TABLE `' "$WORK/made" || true)
TRIGGERS=$(grep -acE '^/\*!50003 CREATE\*/ .*TRIGGER ' "$WORK/made" || true)
for t in accounts players player_items houses guilds; do
	grep -aq "^CREATE TABLE \`$t\`" "$WORK/made" || die "refused: $DUMP has no table \`$t\`: not a dump of the game's database"
done
log "the file is whole: $TABLES tables, $TRIGGERS triggers ($DUMP)"
if [ "$MODE" = check ]; then exit 0; fi

# ---------------------------------------------------------------- settings and the database
if [ -n "$KIT" ]; then
	[ -d "$KIT" ] || die "no such kit folder: $KIT"
	KIT=$(readlink -f "$KIT")
	for f in "$KIT/mariadb/bin/mariadbd" "$KIT/mariadb/bin/mariadb" "$KIT/mariadb/bin/mariadb-admin"; do
		[ -x "$f" ] || die "not a Linux kit folder ($f missing)"
	done
	[ -d "$KIT/database/mysql" ] || die "kit database not initialized ($KIT/database/mysql missing)"
	if [ "$ENV_SET" = 0 ]; then ENV_FILE="$KIT/chaos.env"; fi
fi

setting() {   # setting KEY: the environment, else the last KEY= line of the env file
	local v=${!1:-}
	if [ -z "$v" ] && [ -r "$ENV_FILE" ]; then
		v=$(sed -n "s/^$1=//p" "$ENV_FILE" | tail -n 1)
		v=${v%$'\r'}
		case "$v" in \"*\") v=${v#\"}; v=${v%\"} ;; \'*\') v=${v#\'}; v=${v%\'} ;; esac
	fi
	printf '%s' "$v"
}
[ -r "$ENV_FILE" ] || log "note: cannot read $ENV_FILE, only the environment counts"
DB=$(setting CHAOS_DB_NAME)
DB_USER=$(setting CHAOS_DB_USER)
SOCKET=$(setting CHAOS_DB_SOCKET)
BACKUPS=$(setting CHAOS_BACKUP_DIR)
BACKUPS=${BACKUPS:-/var/backups/chaos}
[[ "$DB" =~ ^[A-Za-z0-9_]+$ ]] || die "no database name: CHAOS_DB_NAME in $ENV_FILE (run as root)"
if [ "$MODE" = into ]; then
	[[ "$TARGET" =~ ^[A-Za-z0-9_]{1,64}$ ]] || die "--into takes letters, digits and _ only"
	[ "$TARGET" != "$DB" ] || die "\`$DB\` is the game's database: --into takes a new name"
fi

if [ "$MODE" = replace ]; then
	if command -v systemctl >/dev/null; then
		case "$(systemctl show -p ActiveState --value "$SERVICE" 2>/dev/null || true)" in
			active|activating|reloading|deactivating)
				die "refused: $SERVICE is running and would save over the restored data (systemctl stop $SERVICE)" ;;
		esac
	fi
	if [ -n "$KIT" ]; then
		for pf in "$KIT/run/start.pid" "$KIT/run/server.pid"; do
			if [ -f "$pf" ]; then
				kpid=$(cat "$pf" 2>/dev/null || true)
				if [[ "$kpid" =~ ^[0-9]+$ ]] && kill -0 "$kpid" 2>/dev/null; then
					die "refused: kit process in $pf is running and would save over the restored data (stop the server first)"
				fi
			fi
		done
	fi
fi

# no backup of a half restored database, and no restore under a running backup
if [ -d "$BACKUPS" ]; then
	exec 9>"$BACKUPS/.lock"
	flock -n 9 || die "a backup is running ($BACKUPS/.lock): try again when it ends"
fi

if [ -n "$KIT" ]; then
	DB_OWNER=$(stat -c %U "$KIT/database")
	AS_OWNER=()
	if [ "$(id -u)" -eq 0 ] && [ "$DB_OWNER" != root ]; then
		if command -v runuser >/dev/null; then
			AS_OWNER=(runuser -u "$DB_OWNER" --)
		else
			AS_OWNER=(su -s /bin/sh "$DB_OWNER" -c 'exec "$@"' -- _)
		fi
	fi
	KIT_ADMIN=("${AS_OWNER[@]}" "$KIT/mariadb/bin/mariadb-admin")
	LIVE_SOCK=""
	if [ -f "$KIT/run/socket.txt" ]; then
		LIVE_SOCK=$(tr -d '\r\n' < "$KIT/run/socket.txt" 2>/dev/null || true)
	elif [ -S "$KIT/run/mariadb.sock" ]; then
		LIVE_SOCK="$KIT/run/mariadb.sock"
	fi
	if [ -n "$LIVE_SOCK" ] && "${KIT_ADMIN[@]}" --no-defaults --socket="$LIVE_SOCK" -u "$DB_OWNER" ping >/dev/null 2>&1; then
		SOCKET="$LIVE_SOCK"
	else
		KIT_RUN="$WORK/run"
		mkdir -p "$KIT_RUN"
		chmod 700 "$KIT_RUN"
		if [ "$(id -u)" -eq 0 ] && [ "$DB_OWNER" != root ]; then
			chmod 755 "$WORK"
			chown "$DB_OWNER" "$KIT_RUN"
		fi
		SOCKET="$KIT_RUN/mariadb.sock"
		MARIADBD_USER=()
		if [ "$(id -u)" -eq 0 ]; then MARIADBD_USER=("--user=$DB_OWNER"); fi
		log "starting the kit database temporarily (no networking)"
		"$KIT/mariadb/bin/mariadbd" --no-defaults "${MARIADBD_USER[@]}" \
			--basedir="$KIT/mariadb" --datadir="$KIT/database" \
			--plugin-dir="$KIT/mariadb/lib/plugin" --lc-messages-dir="$KIT/mariadb/share" \
			--socket="$SOCKET" --pid-file="$KIT_RUN/mariadb.pid" \
			--skip-networking --skip-name-resolve --log-error="$KIT_RUN/mariadb.err" \
			--innodb-buffer-pool-size=256M --max-allowed-packet=1G </dev/null >/dev/null 2>&1 9>&- &
		KIT_DB_PID=$!
		up=0
		for _ in $(seq 1 60); do
			if "${KIT_ADMIN[@]}" --no-defaults --socket="$SOCKET" -u "$DB_OWNER" ping >/dev/null 2>&1; then
				up=1
				break
			fi
			kill -0 "$KIT_DB_PID" 2>/dev/null || break
			sleep 1
		done
		if [ "$up" = 0 ]; then
			tail -n 20 "$KIT_RUN/mariadb.err" >&2 2>/dev/null || true
			die "the kit database did not start"
		fi
	fi
	SQL=("${AS_OWNER[@]}" "$KIT/mariadb/bin/mariadb" --no-defaults "--socket=$SOCKET" -u "$DB_OWNER")
else
	CLIENT=mysql
	command -v mysql >/dev/null || CLIENT=mariadb
	command -v "$CLIENT" >/dev/null || die "no mysql (or mariadb) client"
	SQL=("$CLIENT")
	if [ -n "$SOCKET" ]; then SQL+=("--socket=$SOCKET"); fi
fi
q() { "${SQL[@]}" --batch --skip-column-names -e "$1" </dev/null; }
q 'SELECT COUNT(*) FROM mysql.user' >/dev/null || die "cannot reach the database as its administrator: run this with sudo"
exists() { [ "$(q "SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='$1'")" = 1 ]; }

if [ "$MODE" = into ]; then
	if exists "$TARGET"; then die "the database \`$TARGET\` exists: --into only fills a new one"; fi
fi

# ---------------------------------------------------------------- 2. the accounts the triggers run as
DEFINER='^(/\*![0-9]+ (CREATE\*/ /\*![0-9]+ )?|CREATE )DEFINER='
: > "$WORK/definer.sed"
while read -r u h; do
	[ -n "$u" ] || continue
	[[ "$u$h" =~ ^[A-Za-z0-9_.%:-]+$ ]] || die "refused: a trigger runs as \`$u\`@\`$h\`, a name this script does not handle"
	[ "$(q "SELECT COUNT(*) FROM mysql.user WHERE User='$u' AND Host='$h'")" = 0 ] || continue
	[[ "$DB_USER" =~ ^[A-Za-z0-9_.-]+$ ]] || die "no database user: CHAOS_DB_USER in $ENV_FILE"
	nh=$(q "SELECT Host FROM mysql.user WHERE User='$DB_USER' ORDER BY Host='localhost' DESC, Host='127.0.0.1' DESC, Host LIMIT 1")
	[ -n "$nh" ] || die "refused: the database has no account '$DB_USER': make it first (docs/LAUNCH.md section 2)"
	printf '%s\n' "s#${DEFINER}\`${u//./\\.}\`@\`${h//./\\.}\`#\\1DEFINER=\`$DB_USER\`@\`$nh\`#" >> "$WORK/definer.sed"
	log "the triggers ran as '$u'@'$h', an account this database does not have: they get '$DB_USER'@'$nh'"
done < <(sed -nE "s#${DEFINER}\`([^\`]*)\`@\`([^\`]*)\`.*#\\3 \\4#p" "$WORK/made" | sort -u)

# ---------------------------------------------------------------- 3. to 5.
# a new database gets the character set of the game's one (the dump does not name it)
CHARSET=$(q "SELECT CONCAT('CHARACTER SET ', DEFAULT_CHARACTER_SET_NAME, ' COLLATE ', DEFAULT_COLLATION_NAME)
	FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='$DB'")
load() {      # load NAME: the dump into the empty database NAME; a failure of any part of the pipe is a failure
	gzip -dc -- "$DUMP" | LC_ALL=C sed -E -f "$WORK/definer.sed" \
		| "${SQL[@]}" --default-character-set=utf8mb4 --max-allowed-packet=1G "$1"
}
same() {      # same NAME: the tables and triggers of the file are all there
	local t g
	t=$(q "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='$1' AND TABLE_TYPE='BASE TABLE'")
	g=$(q "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA='$1'")
	if [ "$t" = "$TABLES" ] && [ "$g" = "$TRIGGERS" ]; then return 0; fi
	log "\`$1\` has $t tables and $g triggers, the file $TABLES and $TRIGGERS"
	return 1
}
count() {     # count NAME LABEL TABLE [WHERE]
	local n=-
	if [ "$(q "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='$1' AND TABLE_NAME='$3'")" = 1 ]; then
		n=$(q "SELECT COUNT(*) FROM \`$1\`.\`$3\` ${4:-}")
	fi
	printf '%s\t%s\n' "$2" "$n"
}
counts() {
	count "$1" 'accounts' accounts
	count "$1" 'characters' players
	count "$1" 'items on characters' player_items
	count "$1" 'items in depots' player_depotitems
	count "$1" 'items in inboxes' player_inboxitems
	count "$1" 'items in store inboxes' player_storeinboxitems
	count "$1" 'stash: stacks' chaos_stash
	count "$1" 'stash: single items' chaos_stash_items
	count "$1" 'houses' houses
	count "$1" 'houses with an owner' houses 'WHERE owner <> 0'
	count "$1" 'house item rows' tile_store
	count "$1" 'guilds' guilds
	count "$1" 'guild ranks' guild_ranks
	count "$1" 'guild members' guild_membership
	printf 'triggers\t%s\n' "$(q "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA='$1'")"
	if exists "$1"; then
		printf 'last login\t%s\n' "$(q "SELECT IFNULL(FROM_UNIXTIME(MAX(lastlogin)), '-') FROM \`$1\`.players" 2>/dev/null || echo -)"
	else
		printf 'last login\t-\n'
	fi
}
table() {     # table HEAD1 HEAD2: the two count lists side by side
	printf '%-24s %20s %20s\n' '' "$1" "$2"
	paste "$WORK/a" "$WORK/b" | while IFS=$'\t' read -r label a _ b; do printf '%-24s %20s %20s\n' "$label" "$a" "$b"; done
}

if [ "$MODE" = into ]; then SCRATCH=$TARGET; else SCRATCH="${DB:0:40}_restore_$(date +%Y%m%d%H%M%S)"; fi
q "CREATE DATABASE \`$SCRATCH\` $CHARSET" || { SCRATCH=""; die "cannot create a database"; }
log "loading into the new database \`$SCRATCH\`; \`$DB\` is not touched"
load "$SCRATCH" || die "refused: the dump does not load. \`$DB\` was not touched"
same "$SCRATCH" || die "refused: the loaded copy is not what the file says. \`$DB\` was not touched"
counts "$DB" > "$WORK/a"

if [ "$MODE" = into ]; then
	counts "$SCRATCH" > "$WORK/b"
	SCRATCH=""
	table "$DB" "$TARGET"
	stop_kit_db || exit 1
	log "done in ${SECONDS}s: \`$TARGET\` holds the dump, \`$DB\` was not touched"
	exit 0
fi

[ "$(q "SELECT COUNT(*) FROM \`$SCRATCH\`.accounts")" -gt 0 ] || die "refused: the dump holds no account. \`$DB\` was not touched"
log "the dump is proven; replacing \`$DB\`"
PROVEN=$SCRATCH
SCRATCH=""    # from here on the scratch copy stays until the game's database is proven too
keep() { die "$1. The proven copy of the dump is in the database \`$PROVEN\`. Fix the cause (disk full?) and run this again"; }
q "DROP DATABASE IF EXISTS \`$DB\`; CREATE DATABASE \`$DB\` $CHARSET" || keep "cannot create \`$DB\` again"
load "$DB" || keep "loading into \`$DB\` failed"
same "$DB" || keep "\`$DB\` is not what the file says"
q "DROP DATABASE \`$PROVEN\`"
counts "$DB" > "$WORK/b"
table before restored
stop_kit_db || exit 1
log "done in ${SECONDS}s: \`$DB\` holds the dump. Start the game: systemctl start $SERVICE"
