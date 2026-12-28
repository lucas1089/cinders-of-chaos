#!/usr/bin/env bash
# Backup and restore rehearsal (gate B13 of docs/BETA_READINESS.md; server/README.md "Backup and restore rehearsal in CI (B13)").
# Builds the production layout of docs/LAUNCH.md on a throwaway CI machine (/opt/chaos, /etc/chaos, the system's MariaDB, the real
# backup units), puts made-up data on the real schema, and runs the real backup.sh, backup_offsite.sh and restore.sh. The restore
# commands are the blocks of docs/LAUNCH.md marked "ops-restore", read from the file: a block that does not work turns the run red.
#
# usage: tools/ci/ops_restore.sh ASSETS OUT     ASSETS: checkout of windows-assets (server/); OUT: folder for report.md
# Only in GitHub Actions, only on a machine without /opt/chaos and /etc/chaos. It drops databases and writes system folders.
# Every password and key is made in the run. OUT never gets a dump, a key or a password.
# NOT covered: the game's engine (a stand-in runs in its unit), the owner's real target and key, ssh, gpg, the website.
# shellcheck disable=SC2016,SC2024,SC2317,SC2329  # SQL and awk in quotes; files of the runner; functions called through check
set -euo pipefail
trap 'echo "::error::ops_restore.sh parou na linha $LINENO"' ERR
ASSETS=$(realpath "${1:?assets folder}")
mkdir -p "${2:?report folder}"
OUT=$(realpath "$2")
cd "$(dirname "$0")/../.."

[ "${GITHUB_ACTIONS:-}" = true ] || { echo "only on a throwaway CI machine" >&2; exit 2; }
if [ -e /opt/chaos ] || [ -e /etc/chaos ]; then echo "refused: this machine has a Chaos server" >&2; exit 2; fi

SERVER=/opt/chaos/server
TOOLS=/opt/chaos/repo/server/tools
BACKUPS=/var/backups/chaos
ENVF=/etc/chaos/chaos.env
BLOG=/var/log/chaos/backup.log
OFF=/srv/offsite
WORK=$(mktemp -d)
REPORT=$OUT/report.md
BAD=0

title() { echo; echo "=== $*"; printf '\n## %s\n\n' "$*" >> "$REPORT"; }
note() { echo "      $*"; echo "- $*" >> "$REPORT"; }
good() { echo "OK    $*"; echo "- OK: $*" >> "$REPORT"; }
bad() { echo "::error::$*"; echo "- **FALHOU**: $*" >> "$REPORT"; BAD=$((BAD + 1)); }
check() { local what=$1; shift; if "$@"; then good "$what"; else bad "$what"; fi; }
no() { if "$@"; then return 1; fi; }
has() { grep -qF -- "$2" "$1"; }
root_sql() { sudo mysql --batch --skip-column-names --default-character-set=utf8mb4 "$@"; }
app_sql() { mysql --defaults-extra-file="$WORK/app.cnf" --batch --skip-column-names --default-character-set=utf8mb4 "$@"; }
exists() { [ "$(root_sql -e "SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='$1'")" = 1 ]; }
no_scratch() { [ "$(root_sql -e "SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME LIKE 'chaos\\_restore\\_%'")" = 0 ]; }
newest_dump() { sudo sh -c "ls -1t $BACKUPS/db/chaos-db-*.sql.gz | head -n 1"; }
set_env() { sudo sed -i "s|^$1=.*|$1=$2|" "$ENVF"; sudo grep -q "^$1=." "$ENVF"; }
finish() {
	title "Resultado"
	if [ "$BAD" = 0 ]; then echo "Todos os itens passaram." | tee -a "$REPORT"; exit 0; fi
	echo "$BAD item(ns) falharam." | tee -a "$REPORT"
	exit 1
}

# ---------------------------------------------------------------- what is compared
# one file per theme: every row with every column, binary fields in hex, sorted
THEMES="contas personagens itens casas itens_das_casas guildas gatilhos tudo"
rows() {   # rows DB TABLE...
	sudo mysqldump --no-create-info --skip-triggers --compact --skip-extended-insert --hex-blob --default-character-set=utf8mb4 "$@" \
		| LC_ALL=C sort
}
fingerprint() {   # fingerprint DB DIR
	local db=$1 dir=$2
	rm -rf "$dir"
	mkdir -p "$dir"
	rows "$db" accounts > "$dir/contas"
	rows "$db" players > "$dir/personagens"
	rows "$db" player_items player_depotitems player_inboxitems player_storeinboxitems chaos_stash chaos_stash_items > "$dir/itens"
	rows "$db" houses house_lists > "$dir/casas"
	rows "$db" tile_store > "$dir/itens_das_casas"
	rows "$db" guilds guild_ranks guild_membership guild_invites chaos_guild > "$dir/guildas"
	root_sql -e "SELECT TRIGGER_NAME, ACTION_TIMING, EVENT_MANIPULATION, EVENT_OBJECT_TABLE, SQL_MODE, ACTION_STATEMENT
		FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA='$db' ORDER BY 1" > "$dir/gatilhos"
	# every table of the schema, its definition, triggers with their DEFINER, routines, events, and the database's character set
	{
		root_sql -e "SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='$db'"
		sudo mysqldump --skip-comments --skip-extended-insert --hex-blob --routines --triggers --events \
			--default-character-set=utf8mb4 "$db" | LC_ALL=C sort
	} > "$dir/tudo"
}
same_data() {   # same_data DIR_A DIR_B: prints one line per theme, and the first differing rows
	local t rc=0
	DIFFERENT=""
	for t in $THEMES; do
		if cmp -s "$1/$t" "$2/$t"; then
			printf '      %-16s igual      %6s linhas  sha256 %s\n' "$t" "$(wc -l < "$1/$t")" "$(sha256sum "$1/$t" | cut -c1-16)"
		else
			rc=1
			DIFFERENT="$DIFFERENT $t"
			printf '      %-16s DIFERENTE\n' "$t"
			if [ "$t" != tudo ]; then { diff "$1/$t" "$2/$t" || true; } | cut -c1-200 > "$WORK/diff"; sed -n '1,4s/^/          /p' "$WORK/diff"; fi
		fi
	done
	DIFFERENT=${DIFFERENT# }
	return $rc
}
untouched() { fingerprint chaos "$WORK/now"; same_data "$WORK/live" "$WORK/now" > "$WORK/untouched.txt" || { cat "$WORK/untouched.txt"; return 1; }; }

# ---------------------------------------------------------------- the commands of the document
# doc NAME [SED...]: runs the block marked NAME of docs/LAUNCH.md. SED fills the placeholders. Stops at the first failing line.
block() {   # block NAME FILE [SED...]
	local name=$1 file=$2
	shift 2
	awk -v m="<!-- ops-restore: $name -->" '$0 == m {hit = 1; next} hit && /^```/ {if (inside) exit; inside = 1; next} hit && inside' \
		docs/LAUNCH.md > "$file"
	[ -s "$file" ] || { echo "docs/LAUNCH.md has no block $name" >&2; return 1; }
	local s
	for s in "$@"; do sed -i -E "$s" "$file"; done
	sed 's/^/    $ /' "$file"
}
doc() { local name=$1; shift; block "$name" "$WORK/doc-$name.sh" "$@" && bash -e "$WORK/doc-$name.sh"; }
as_root() {   # as_root FILE [bash options]: as the runbook says: sudo -i, then set -a; . /etc/chaos/chaos.env; set +a
	local f=$1
	shift
	sudo bash -c 'set -a; . /etc/chaos/chaos.env; set +a; f=$1; shift; exec bash "$@" "$f"' _ "$f" "$@"
}

# ================================================================ set-up
echo "# Ensaio de backup e restauração (B13)" > "$REPORT"
{ echo; echo "Commit \`$(git rev-parse HEAD)\`. Dados inventados, máquina descartável, motor do jogo substituído por um de mentira."; } >> "$REPORT"
title "Preparação: o layout de docs/LAUNCH.md com dados conhecidos"
PASS=$(openssl rand -hex 24)
echo "::add-mask::$PASS"
sudo useradd --system --home-dir /opt/chaos --shell /usr/sbin/nologin chaos
sudo install -d -m 755 /opt/chaos /opt/chaos/repo /etc/chaos /var/log/chaos
sudo cp -r server docs /opt/chaos/repo/
(cd "$ASSETS" && sha256sum --ignore-missing --quiet -c SHA256SUMS.parts)
mkdir "$WORK/base"
tar -xJf "$ASSETS/server/base-server.tar.xz" -C "$WORK/base"
sudo mv "$WORK"/base/*/ "$SERVER"
# the engine is not part of the rehearsal: a stand-in that saves on SIGUSR1 and stops on SIGTERM, in the real unit
cat > "$WORK/tfs" <<'EOF'
#!/bin/bash
trap 'echo "> Saved in steps: 0 players (stand-in engine)"' USR1
trap 'echo "stand-in engine: stopped"; exit 0' TERM
echo "stand-in engine: up"
while :; do sleep 1 & wait $!; done
EOF
sudo install -m 755 "$WORK/tfs" "$SERVER/tfs"
sudo chown -R chaos:chaos "$SERVER"
sudo install -m 600 server/deploy/chaos.env.example "$ENVF"
set_env CHAOS_DB_PASS "$PASS"
sudo cp server/deploy/chaos-{server,backup,health}.service server/deploy/chaos-{backup,health}.timer /etc/systemd/system/
sudo systemctl daemon-reload

root_sql -e "CREATE DATABASE chaos; GRANT ALL PRIVILEGES ON chaos.* TO 'chaos'@'localhost' IDENTIFIED BY '$PASS'"
(umask 077; printf '[client]\nhost=127.0.0.1\nport=3306\nuser=chaos\npassword=%s\n' "$PASS" > "$WORK/app.cnf")
for path in "$SERVER"/SQL_Server/{schema,schema_*,sql_*}.sql; do app_sql chaos < "$path"; done
CHAOS_DB_PASS=$PASS sudo --preserve-env=CHAOS_DB_PASS python3 -I server/tools/install_all.py "$SERVER" --only sql \
	--db chaos --db-host 127.0.0.1 --db-port 3306 --db-user chaos | tail -n 6
app_sql chaos < tools/ci/ops_seed.sql
note "$(root_sql -e 'SELECT VERSION()'), $(root_sql -e "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='chaos'") tabelas"
fingerprint chaos "$WORK/live"

# the data is what the comparison needs: nothing below may pass on an empty table
is() { local got; got=$(app_sql chaos -e "$1"); [ "$got" = "$2" ] && return 0; echo "      esperava $2, veio $got"; return 1; }
check "504 contas, 504 personagens" is "SELECT CONCAT((SELECT COUNT(*) FROM accounts WHERE id<5 OR id>1000), ' ', (SELECT COUNT(*) FROM players WHERE id<5 OR id>1000))" "504 504"
check "itens no corpo, no depósito, no baú e na casa" is "SELECT CONCAT((SELECT COUNT(*) FROM player_items), ' ', (SELECT COUNT(*) FROM player_depotitems), ' ', (SELECT COUNT(*) FROM chaos_stash), ' ', (SELECT COUNT(*) FROM tile_store))" "20006 3 2 3"
check "duas casas com dono e uma sem" is "SELECT GROUP_CONCAT(owner ORDER BY id) FROM houses WHERE id<4" "1,2,0"
check "os cargos das duas guildas vieram do gatilho, mais um feito à mão" is "SELECT CONCAT((SELECT COUNT(*) FROM guild_ranks), ' ', (SELECT COUNT(*) FROM guild_membership))" "7 4"
check "acentos gravados em UTF-8" is "SELECT HEX(name) FROM players WHERE id=1" "436F6E636569C3A7C3A36F20646F20456E7361696F"
check "campo binário com zero, aspas e quebra de linha" is "SELECT HEX(conditions) FROM players WHERE id=1" "00FF1A0D0A275C2200"
check "dois gatilhos, donos 'chaos'@'localhost'" is "SELECT CONCAT(COUNT(*), ' ', GROUP_CONCAT(DISTINCT DEFINER)) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA='chaos'" "2 chaos@localhost"

# ================================================================ 1. backup, no target
title "1. Backup sem destino externo: local sim, prova não"
launch_offsite() {
	{ sudo python3 -I /opt/chaos/repo/server/deploy/launch_check.py --server "$SERVER" --env-file "$ENVF" --backup-dir "$BACKUPS" --beta < /dev/null || true; } \
		| grep -E '^(OK|WARN|FAIL) +offsite ' | tee "$WORK/offsite.txt"
}
# the stand-in must have its signal traps before anything signals it
start_game() {
	local n i
	n=$(sudo grep -c 'stand-in engine: up' /var/log/chaos/server.log 2> /dev/null || true)
	sudo systemctl start chaos-server
	for i in {1..50}; do
		[ "$(sudo grep -c 'stand-in engine: up' /var/log/chaos/server.log || true)" -gt "${n:-0}" ] && return 0
		sleep 0.2
	done
	echo "the stand-in engine did not start ($i)" >&2
	return 1
}
backup() { sudo systemctl start chaos-backup.service; sudo cat "$BLOG" > "$WORK/backup.log"; }
start_game
backup
cat "$WORK/backup.log"
check "o dump local foi feito com o jogo ligado" has "$WORK/backup.log" 'database `chaos`: '
check "o backup pediu ao jogo para salvar, e o sinal chegou" sudo grep -q 'Saved in steps' /var/log/chaos/server.log
check "o log diz offsite: not configured" has "$WORK/backup.log" 'offsite: not configured'
check "o log não diz offsite: done" no has "$WORK/backup.log" 'offsite: done'
check "nenhum carimbo de envio" no sudo test -e "$BACKUPS/.offsite_last"
launch_offsite
check "launch-check --beta acusa a falta de envio" grep -q '^FAIL offsite .*no off-site copy' "$WORK/offsite.txt"

# ================================================================ 2. backup, encrypted off-site copy
title "2. Cópia externa, cifrada com chave feita na hora"
mkdir -m 700 "$WORK/keys"
age-keygen -o "$WORK/keys/chaos-backup.key" 2> /dev/null
age-keygen -o "$WORK/keys/another.key" 2> /dev/null
sudo install -d -m 700 "$OFF/chaos-backups" "$OFF-rsync"
printf '[b2]\ntype = alias\nremote = %s\n' "$OFF" > "$WORK/rclone.conf"
sudo install -m 600 "$WORK/rclone.conf" /etc/chaos/rclone.conf
set_env CHAOS_BACKUP_REMOTE b2:chaos-backups
set_env CHAOS_BACKUP_RSYNC "$OFF-rsync"
set_env CHAOS_BACKUP_AGE_RECIPIENT "$(age-keygen -y "$WORK/keys/chaos-backup.key")"
launch_offsite
check "com destino mas sem envio, launch-check --beta ainda falha" grep -q '^FAIL offsite .*no copy was ever sent' "$WORK/offsite.txt"
backup
grep 'offsite:' "$WORK/backup.log" | tail -n 5
check "o log diz offsite: done, dois arquivos, cifrados" grep -q 'offsite: done (2 file(s) sent, encryption age)$' "$WORK/backup.log"
launch_offsite
check "launch-check --beta aceita a cópia enviada" grep -q '^OK   offsite ' "$WORK/offsite.txt"
DUMP=$(newest_dump)
STAMP=$(basename "$DUMP" .sql.gz)
STAMP=${STAMP#chaos-db-chaos-}
DATA_STAMP=$(sudo sh -c "ls -1t $BACKUPS/data/chaos-data-*.tar.gz | head -n 1")
DATA_STAMP=$(basename "$DATA_STAMP" .tar.gz)
DATA_STAMP=${DATA_STAMP#chaos-data-}
sudo ls -l "$OFF/chaos-backups" "$OFF-rsync"
only_encrypted() {
	local f n=0
	while read -r f; do
		n=$((n + 1))
		[ "$(sudo head -c 21 "$f")" = 'age-encryption.org/v1' ] || return 1
	done < <(sudo find "$OFF" "$OFF-rsync" -type f)
	[ "$n" = 4 ]
}
check "nos dois destinos só há arquivos cifrados" only_encrypted
sudo cat "$DUMP" > "$WORK/good.sql.gz"
sudo cat "$OFF/chaos-backups/chaos-db-chaos-$STAMP.sql.gz.age" > "$WORK/good.sql.gz.age"
sudo cat "$OFF/chaos-backups/chaos-data-$DATA_STAMP.tar.gz.age" > "$WORK/data.age"
sudo cat "$BACKUPS/data/chaos-data-$DATA_STAMP.tar.gz" > "$WORK/data.tar.gz"
age -d -i "$WORK/keys/chaos-backup.key" -o "$WORK/data.back" "$WORK/data.age"
check "o arquivo de dados externo volta igual ao local" cmp "$WORK/data.back" "$WORK/data.tar.gz"
rm -f "$WORK/data.back" "$WORK/data.age"

# ================================================================ 3. negatives
title "3. Arquivos ruins: recusados, com o banco do jogo intacto"
sudo systemctl stop chaos-server
refused() {   # refused WHAT FILE MESSAGE [COMMAND...]: --replace FILE must fail with MESSAGE and leave the live database as it is
	local what=$1 file=$2 message=$3 rc=0
	shift 3
	"$@" sudo "$TOOLS/restore.sh" --replace "$file" > "$WORK/refused.txt" 2>&1 || rc=$?
	sed 's/^/      /' "$WORK/refused.txt" | tail -n 2
	if [ "$rc" = 0 ]; then bad "$what: foi aceito"; return; fi
	if ! has "$WORK/refused.txt" "$message"; then bad "$what: recusado por outro motivo"; return; fi
	if ! no_scratch; then bad "$what: sobrou um banco temporário"; return; fi
	if ! untouched; then bad "$what: o banco do jogo mudou"; return; fi
	good "$what: recusado (código $rc), banco intacto"
}
plain() { gzip -dc "$WORK/good.sql.gz"; }
B=$WORK/bad
mkdir "$B"
head -c "$(($(stat -c %s "$WORK/good.sql.gz") / 2))" "$WORK/good.sql.gz" > "$B/cut.sql.gz"
: > "$B/empty.sql.gz"
head -c 5000 /dev/urandom > "$B/notgzip.sql.gz"
gzip -c < /dev/null > "$B/gzip-of-nothing.sql.gz"
plain | sed '$d' | gzip > "$B/no-last-line.sql.gz"
# whole on the outside, wrong inside: a statement in the middle that the database refuses
plain | sed 's/^INSERT INTO `houses` /INSERTO INTO `houses` /' | gzip > "$B/broken-sql.sql.gz"
plain | awk '/^INSERT INTO `accounts` /{skip = 1} !skip {print} skip && /;$/ {skip = 0}' | gzip > "$B/no-account.sql.gz"
printf 'CREATE TABLE `x` (\n  `a` int\n);\n-- Dump completed on 2027-01-01\n' | gzip > "$B/other-database.sql.gz"
refused "dump cortado ao meio" "$B/cut.sql.gz" "is not a whole gzip file" env
refused "arquivo vazio" "$B/empty.sql.gz" "is empty" env
refused "arquivo que não é gzip" "$B/notgzip.sql.gz" "is not a whole gzip file" env
refused "gzip de nada" "$B/gzip-of-nothing.sql.gz" "is incomplete" env
refused "gzip sem a linha final do dump" "$B/no-last-line.sql.gz" "is incomplete" env
refused "cópia externa ainda cifrada" "$WORK/good.sql.gz.age" "still encrypted" env
refused "dump de outro banco" "$B/other-database.sql.gz" "not a dump of the game's database" env
refused "SQL quebrado no meio" "$B/broken-sql.sql.gz" "the dump does not load" env
refused "dump sem nenhuma conta" "$B/no-account.sql.gz" "holds no account" env
refused "backup em andamento" "$WORK/good.sql.gz" "a backup is running" sudo flock "$BACKUPS/.lock"
start_game
refused "jogo ligado" "$WORK/good.sql.gz" "chaos-server is running" env
sudo systemctl stop chaos-server

rc=0
age -d -i "$WORK/keys/another.key" -o "$B/wrong-key.sql.gz" "$WORK/good.sql.gz.age" > "$WORK/wrong-key.txt" 2>&1 || rc=$?
sed 's/^/      /' "$WORK/wrong-key.txt" | head -n 2
check "chave errada: o age falha (código $rc)" [ "$rc" != 0 ]
if [ ! -e "$B/wrong-key.sql.gz" ]; then : > "$B/wrong-key.sql.gz"; fi
refused "o que a chave errada deixou" "$B/wrong-key.sql.gz" "refused:" env

# the whole runbook, pasted by a tired person: no line stops the next one, and the dump is cut
sudo ufw allow 7171/tcp > /dev/null
sudo ufw allow 7172/tcp > /dev/null
sudo cp "$B/cut.sql.gz" "$BACKUPS/db/chaos-db-chaos-20270101-000000.sql.gz"
block rollback "$WORK/tired.sh" 's/YYYYmmdd-HHMMSS/20270101-000000/' 's/tail -f/tail -n 5/' > /dev/null
as_root "$WORK/tired.sh" > "$WORK/tired.txt" 2>&1 || true
grep -E 'restore:|refused' "$WORK/tired.txt" | sed 's/^/      /' || true
sudo systemctl stop chaos-server chaos-health.timer chaos-backup.timer
check "runbook colado inteiro com um dump cortado: a restauração recusa" has "$WORK/tired.txt" "is not a whole gzip file"
check "runbook colado inteiro com um dump cortado: banco intacto" untouched
sudo rm "$BACKUPS/db/chaos-db-chaos-20270101-000000.sql.gz"

# what the document said before: DROP first, then zcat | mysql. On a throwaway copy
root_sql -e "CREATE DATABASE chaos_old"
plain | sudo mysql chaos_old
tables_of() { root_sql -e "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='$1'"; }
before=$(tables_of chaos_old)
root_sql -e "DROP DATABASE chaos_old; CREATE DATABASE chaos_old"
bash -c 'zcat "$1" | sudo mysql chaos_old' _ "$B/cut.sql.gz" > "$WORK/old.txt" 2>&1 || true
after=$(tables_of chaos_old)
root_sql -e "DROP DATABASE chaos_old"
check "o procedimento antigo (DROP, depois zcat | mysql) perdia dados: de $before tabelas sobraram $after" [ "$after" -lt "$before" ]

# ================================================================ 4. drill from the off-site copy
title "4. Ensaio (drill) a partir da cópia externa, com o jogo ligado"
start_game
# the block reads chaos-backup.key from the folder it runs in
fetch() { block fetch "$WORK/doc-fetch.sh" "s/<db>-<timestamp>/chaos-$STAMP/g" && (cd "$WORK/keys" && bash -e "$WORK/doc-fetch.sh"); }
check "bloco 'fetch' do documento" fetch
check "a cópia externa decifrada é o dump local, byte a byte" sudo cmp "$DUMP" /root/chaos-restore/chaos-db.sql.gz
check "bloco 'drill' do documento" doc drill
fingerprint chaos_drill "$WORK/drill"
check "restaurado igual ao original, por conteúdo" same_data "$WORK/live" "$WORK/drill"
check "o banco do jogo não foi tocado" untouched
rc=0
sudo "$TOOLS/restore.sh" --into chaos_drill /root/chaos-restore/chaos-db.sql.gz > "$WORK/again.txt" 2>&1 || rc=$?
check "--into recusa um banco que já existe" has "$WORK/again.txt" "only fills a new one"

title "5. Sabotagem: a comparação tem de ficar vermelha"
sabotage() {   # sabotage WHAT THEMES SQL [UNDO]
	root_sql chaos_drill -e "$3"
	fingerprint chaos_drill "$WORK/drill"
	if same_data "$WORK/live" "$WORK/drill" > "$WORK/sabotage.txt"; then
		bad "$1: a comparação não viu"
	else
		grep -A 4 DIFERENTE "$WORK/sabotage.txt" | grep -v ' igual ' || true
		check "$1: vermelho em \"$DIFFERENT\"" [ "$DIFFERENT" = "$2" ]
	fi
	if [ -n "${4:-}" ]; then
		root_sql chaos_drill -e "$4"
		fingerprint chaos_drill "$WORK/drill"
		check "$1, desfeito: verde de novo" same_data "$WORK/live" "$WORK/drill"
	fi
}
sabotage "um item com outra quantidade" "itens tudo" "UPDATE player_items SET count=99 WHERE player_id=1 AND sid=103" \
	"UPDATE player_items SET count=100 WHERE player_id=1 AND sid=103"
sabotage "um acento perdido num nome" "personagens tudo" "UPDATE players SET name='Conceicao do Ensaio' WHERE id=1" \
	"UPDATE players SET name='Conceição do Ensaio' WHERE id=1"
sabotage "um byte num item de casa" "itens_das_casas tudo" "UPDATE tile_store SET data=X'EA03EB03060100000001' WHERE house_id=2" \
	"UPDATE tile_store SET data=X'EA03EB03060100000000' WHERE house_id=2"
sabotage "uma casa sem o dono" "casas tudo" "UPDATE houses SET owner=0 WHERE id=1" "UPDATE houses SET owner=1 WHERE id=1"
sabotage "um membro de guilda a menos" "guildas tudo" "DELETE FROM guild_membership WHERE player_id=3"
sabotage "um gatilho a menos" "guildas gatilhos tudo" "DROP TRIGGER ondelete_players"
check "bloco 'drill-end' do documento" doc drill-end
check "o banco do ensaio saiu" no exists chaos_drill
check "a pasta com o dump decifrado saiu" no sudo test -e /root/chaos-restore

# ================================================================ 6. everything lost
title "6. Banco apagado e backups locais perdidos: volta só com a cópia externa"
sudo systemctl stop chaos-server
sudo mv "$BACKUPS" "$BACKUPS-gone"
root_sql -e "DROP DATABASE chaos"
check "o banco do jogo não existe mais" no exists chaos
check "bloco 'fetch' do documento" fetch
check "bloco 'restore' do documento, com a cópia externa" \
	doc restore 's#/var/backups/chaos/db/chaos-db-<db>-<timestamp>.sql.gz#/root/chaos-restore/chaos-db.sql.gz#'
check "o jogo (de mentira) subiu de novo" systemctl is-active --quiet chaos-server
fingerprint chaos "$WORK/now"
check "contas, personagens, itens, casas, guildas e gatilhos iguais ao original" same_data "$WORK/live" "$WORK/now"
sudo rm -r /root/chaos-restore
sudo rm -rf "$BACKUPS"
sudo mv "$BACKUPS-gone" "$BACKUPS"

# the triggers do their work for the game's own account
triggers_work() {
	local got
	got=$(app_sql chaos -e "START TRANSACTION; DELETE FROM players WHERE id=1; SELECT owner FROM houses WHERE id=1; ROLLBACK;
		START TRANSACTION; INSERT INTO guilds (name, ownerid, creationdata, motd) VALUES ('Prova', 3, 1, '');
		SELECT COUNT(*) FROM guild_ranks WHERE guild_id=LAST_INSERT_ID(); ROLLBACK" 2>&1 | tr '\n' ' ') || true
	echo "      dono da casa depois de apagar o personagem, cargos da guilda nova: $got"
	[ "$got" = "0 3 " ]
}
check "os gatilhos funcionam no banco restaurado, com a conta do jogo" triggers_work

# ================================================================ 7. the runbook
title "7. Runbook: voltar ao último backup depois de um estrago"
backup
DUMP=$(newest_dump)
STAMP=$(basename "$DUMP" .sql.gz)
STAMP=${STAMP#chaos-db-chaos-}
fingerprint chaos "$WORK/live"
# 20 days old, older than CHAOS_BACKUP_KEEP_DAYS: the safety dump must not prune the dump the operator chose
sudo touch -d '20 days ago' "$DUMP"
app_sql chaos -e "DELETE FROM players WHERE id=2; UPDATE player_items SET count=1 WHERE player_id=1; DELETE FROM guilds WHERE id=2"
fingerprint chaos "$WORK/broken"
check "o estrago aparece na comparação" no same_data "$WORK/live" "$WORK/broken"
rollback() {
	block rollback "$WORK/doc-rollback.sh" "s/YYYYmmdd-HHMMSS/$STAMP/" 's/tail -f/tail -n 5/' && as_root "$WORK/doc-rollback.sh" -e
}
check "bloco 'rollback' do documento" rollback
sudo systemctl stop chaos-health.timer chaos-backup.timer
fingerprint chaos "$WORK/now"
check "o banco voltou ao estado do dump" same_data "$WORK/live" "$WORK/now"
check "o dump escolhido, de 20 dias, não foi apagado" sudo test -s "$DUMP"
SAFETY=$(newest_dump)
check "o runbook guardou o estado quebrado num dump novo" [ "$SAFETY" != "$DUMP" ]
sudo "$TOOLS/restore.sh" --into chaos_safety "$SAFETY" > "$WORK/safety.txt" 2>&1 || cat "$WORK/safety.txt"
fingerprint chaos_safety "$WORK/safety"
check "esse dump novo tem o estado quebrado, para investigar" same_data "$WORK/broken" "$WORK/safety"
root_sql -e "DROP DATABASE chaos_safety"
ports() { sudo ufw show added > "$WORK/ufw.txt"; [ "$(grep -cE "^ufw $1 717[12]/tcp" "$WORK/ufw.txt")" = 2 ] && [ "$(grep -c 717 "$WORK/ufw.txt")" = 2 ]; }
check "no fim, as portas do jogo estão abertas" ports allow
close=$(grep '^ufw deny' "$WORK/doc-rollback.sh")
sudo bash -ec "$close"
check "a linha do runbook que fecha as portas troca as duas regras" ports deny
sudo bash -ec "$(grep '^ufw allow' "$WORK/doc-rollback.sh")"
check "a linha que abre de novo também" ports allow

# ================================================================ 8. the server folder
title "8. Pasta do servidor: config.lua e data/ de volta"
sums() { (cd "$SERVER" && sudo find config.lua data -type f ! -name '*.otbm' ! -path 'data/logs/*' ! -path 'data/reports/*' -print0 | LC_ALL=C sort -z | sudo xargs -0 sha256sum); }
sudo systemctl stop chaos-server
sums > "$WORK/files"
sudo rm "$SERVER/config.lua"
sudo rm -r "$SERVER/data/scripts" "$SERVER/data/items"
check "bloco 'data' do documento" doc data "s/<timestamp>/$DATA_STAMP/"
sums > "$WORK/files.back"
check "$(wc -l < "$WORK/files") arquivos iguais, por sha256" cmp "$WORK/files" "$WORK/files.back"
check "tudo de volta com o usuário do jogo" [ -z "$(sudo find "$SERVER" ! -user chaos -print -quit)" ]

# ================================================================ 9. another machine
title "9. Máquina nova: a conta do banco tem outro endereço"
root_sql -e "DROP USER 'chaos'@'localhost'; CREATE USER 'chaos'@'127.0.0.1' IDENTIFIED BY '$PASS'; GRANT ALL PRIVILEGES ON chaos.* TO 'chaos'@'127.0.0.1';
	CREATE DATABASE chaos_raw"
sudo gzip -dc "$DUMP" | sudo mysql chaos_raw
root_sql chaos_raw -e "DELETE FROM players WHERE id=1" > "$WORK/raw.txt" 2>&1 || true
sed 's/^/      /' "$WORK/raw.txt"
check "com o zcat | mysql de antes, apagar um personagem dá erro 1449" has "$WORK/raw.txt" "ERROR 1449"
root_sql -e "DROP DATABASE chaos_raw"
check "restore.sh na máquina nova" sudo "$TOOLS/restore.sh" --replace "$DUMP"
fingerprint chaos "$WORK/now"
for d in live now; do sed -i -E 's/DEFINER=`[^`]*`@`[^`]*`/DEFINER=conta/' "$WORK/$d/tudo"; done
check "conteúdo igual, só o dono dos gatilhos muda" same_data "$WORK/live" "$WORK/now"
check "os gatilhos funcionam na máquina nova" triggers_work

# ================================================================ 10. Linux kit (/opt/chaos-trial) with real MariaDB
title "10. Kit Linux (/opt/chaos-trial): MariaDB portátil real, dono chaos, restore como root"
KIT=/opt/chaos-trial
KIT_BACKUPS=$WORK/kit-backups
sudo install -d -m 755 "$KIT" "$KIT/mariadb/bin" "$KIT/mariadb/sbin" "$KIT/mariadb/scripts" "$KIT/mariadb/lib" \
	"$KIT/server/sql-setup" "$KIT/logs" "$KIT_BACKUPS"
MDB_PLUGIN=$(mariadbd --verbose --help 2>/dev/null | awk '$1 == "plugin-dir" {print $2; exit}')
[ -n "$MDB_PLUGIN" ] && [ -d "$MDB_PLUGIN" ] || MDB_PLUGIN=/usr/lib/x86_64-linux-gnu/mariadb19/plugin
MDB_SHARE=""
for d in /usr/share/mariadb /usr/share/mysql; do
	if [ -f "$d/mysql_system_tables.sql" ]; then MDB_SHARE=$d; break; fi
done
[ -n "$MDB_SHARE" ] || MDB_SHARE=$(mariadbd --verbose --help 2>/dev/null | awk '$1 == "lc-messages-dir" {print $2; exit}')
sudo ln -s "$(command -v mariadbd)" "$KIT/mariadb/bin/mariadbd"
sudo ln -s "$(command -v mariadbd)" "$KIT/mariadb/sbin/mariadbd"
sudo ln -s "$(command -v mariadb)" "$KIT/mariadb/bin/mariadb"
sudo ln -s "$(command -v mariadb-admin)" "$KIT/mariadb/bin/mariadb-admin"
sudo ln -s "$(command -v mariadb-install-db)" "$KIT/mariadb/scripts/mariadb-install-db"
for aux in resolveip my_print_defaults; do
	if command -v "$aux" >/dev/null 2>&1; then sudo ln -s "$(command -v "$aux")" "$KIT/mariadb/bin/$aux"; fi
done
sudo ln -s "$MDB_PLUGIN" "$KIT/mariadb/lib/plugin"
sudo install -d -m 755 "$KIT/mariadb/share"
for item in "$MDB_SHARE"/*; do sudo ln -s "$item" "$KIT/mariadb/share/"; done
[ -e "$KIT/mariadb/share/mysql" ] || sudo ln -s "$MDB_SHARE" "$KIT/mariadb/share/mysql"
sudo install -m 755 tools/linux/server/start-server.sh "$KIT/start-server.sh"
sudo install -m 755 tools/linux/server/stop-server.sh "$KIT/stop-server.sh"
cat > "$WORK/kit-tfs" <<'EOF'
#!/bin/bash
trap 'echo "> Saved in steps: 0 players (kit stand-in)"' USR1
trap 'echo "kit stand-in: stopped"; exit 0' TERM
echo "Server Online"
while :; do sleep 1 & wait $!; done
EOF
sudo install -m 755 "$WORK/kit-tfs" "$KIT/server/tfs"
for path in "$SERVER"/SQL_Server/{schema,schema_*,sql_*}.sql; do sudo cp "$path" "$KIT/server/sql-setup/"; done
sudo chown -R chaos:chaos "$KIT"

wait_kit_online() {
	local n=$1 i
	for i in {1..90}; do
		[ "$(sudo grep -c 'Server Online' "$KIT/logs/server.log" 2>/dev/null || true)" -gt "$n" ] && return 0
		sleep 1
	done
	sudo tail -n 30 "$KIT/logs/server.log" "$KIT/logs/mariadb.err" "$KIT/logs/database-setup.log" 2>/dev/null || true
	return 1
}
kit_sock() { sudo sh -c 'tr -d "\r\n" < "$1"' _ "$KIT/run/socket.txt"; }
kit_sql() {
	local sock
	sock=$(kit_sock)
	sudo -u chaos "$KIT/mariadb/bin/mariadb" --no-defaults --socket="$sock" -u chaos --batch --skip-column-names --default-character-set=utf8mb4 "$@"
}
kit_rows() {
	local sock
	sock=$(kit_sock)
	sudo -u chaos mysqldump --no-defaults --socket="$sock" -u chaos --no-create-info --skip-triggers --compact --skip-extended-insert --hex-blob --default-character-set=utf8mb4 "$@" \
		| LC_ALL=C sort
}
kit_fingerprint() {
	local db=$1 dir=$2 sock
	sock=$(kit_sock)
	rm -rf "$dir"
	mkdir -p "$dir"
	kit_rows "$db" accounts > "$dir/contas"
	kit_rows "$db" players > "$dir/personagens"
	kit_rows "$db" player_items player_depotitems player_inboxitems player_storeinboxitems chaos_stash chaos_stash_items > "$dir/itens"
	kit_rows "$db" houses house_lists > "$dir/casas"
	kit_rows "$db" tile_store > "$dir/itens_das_casas"
	kit_rows "$db" guilds guild_ranks guild_membership guild_invites chaos_guild > "$dir/guildas"
	kit_sql -e "SELECT TRIGGER_NAME, ACTION_TIMING, EVENT_MANIPULATION, EVENT_OBJECT_TABLE, SQL_MODE, ACTION_STATEMENT
		FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA='$db' ORDER BY 1" > "$dir/gatilhos"
	{
		kit_sql -e "SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='$db'"
		sudo -u chaos mysqldump --no-defaults --socket="$sock" -u chaos --skip-comments --skip-extended-insert --hex-blob --routines --triggers --events \
			--default-character-set=utf8mb4 "$db" | LC_ALL=C sort
	} > "$dir/tudo"
}

sudo -u chaos "$KIT/start-server.sh" -d
check "kit: primeira partida como chaos (start-server.sh)" wait_kit_online 0
KIT_DB_PASS=$(sudo sed -n 's/^CHAOS_DB_PASS=//p' "$KIT/chaos.env")
CHAOS_DB_PASS=$KIT_DB_PASS sudo --preserve-env=CHAOS_DB_PASS python3 -I server/tools/install_all.py "$SERVER" --only sql \
	--db chaos --db-host 127.0.0.1 --db-port 3307 --db-user chaos | tail -n 6
kit_sql chaos -e "DELETE FROM players; DELETE FROM accounts;"
kit_sql chaos < tools/ci/ops_seed.sql
kit_fingerprint chaos "$WORK/kit-live"

sudo bash -c 'set -a; . "$1/chaos.env"; set +a; "$2/backup.sh" --dir "$3" --no-data --save-pid "$(cat "$1/run/server.pid")" --save-log "$1/logs/server.log"' \
	_ "$KIT" "$TOOLS" "$KIT_BACKUPS"
KIT_DUMP=$(sudo sh -c "ls -1t $KIT_BACKUPS/db/chaos-db-*.sql.gz | head -n 1")
check "kit: backup.sh com o chaos.env do kit gerou o dump" sudo test -s "$KIT_DUMP"

rc=0
sudo "$TOOLS/restore.sh" --kit "$KIT" --replace "$KIT_DUMP" > "$WORK/kit-running.txt" 2>&1 || rc=$?
check "kit: --kit --replace recusa com o servidor ligado" [ "$rc" != 0 ]

kit_sql chaos -e "DELETE FROM players WHERE id=2; UPDATE player_items SET count=1 WHERE player_id=1; DELETE FROM guilds WHERE id=2"
kit_fingerprint chaos "$WORK/kit-broken"
check "kit: o estrago no banco aparece na comparação" no same_data "$WORK/kit-live" "$WORK/kit-broken"

sudo -u chaos "$KIT/stop-server.sh"
check "kit: --kit --replace como root com database/ de chaos" sudo "$TOOLS/restore.sh" --kit "$KIT" --replace "$KIT_DUMP"
check "kit: nenhum arquivo fora do usuário chaos em database/" [ -z "$(sudo find "$KIT/database" ! -user chaos -print -quit)" ]

KIT_ON=$(sudo grep -c 'Server Online' "$KIT/logs/server.log" 2>/dev/null || echo 0)
sudo -u chaos "$KIT/start-server.sh" -d
check "kit: nova partida como chaos depois da restauração" wait_kit_online "$KIT_ON"
kit_fingerprint chaos "$WORK/kit-now"
check "kit: contas, personagens, itens, casas, guildas e gatilhos iguais ao original" same_data "$WORK/kit-live" "$WORK/kit-now"
sudo -u chaos "$KIT/stop-server.sh"

finish
