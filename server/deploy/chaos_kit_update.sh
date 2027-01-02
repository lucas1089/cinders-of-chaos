#!/usr/bin/env bash
# shellcheck source=/dev/null disable=SC2015
# Cinders of Chaos: update the live server of the Linux kit layout (/opt/chaos-trial) from GitHub, for the admin app's
# "Atualizar servidor" (docs/ADMIN_APP.md) through chaos-ctl.sh update-check / update-apply / update-rollback.
# Run as root. The routine it automates: docs/LAUNCH.md "Updating the kit server (admin app)".
#
# usage: chaos_kit_update.sh check
#        chaos_kit_update.sh apply [--no-client] [--no-downloads] [--no-site] [--no-map] [--at-save] [--reinstall]
#        chaos_kit_update.sh downloads [--force]
#        chaos_kit_update.sh rollback
#
# check     key=value lines: branch, local_commit, remote_commit, behind, ahead, commit (one per new commit, newest
#           first, at most 15: short hash and subject), installed_release, latest_release, needs_engine, map_master,
#           installed_map, needs_map, published_client, needs_client, downloads_release, needs_downloads,
#           website_changed, update_available, rejected (yes: the branch head and the newest release are the ones a
#           rollback took away, by itself or by hand; the daily automatic update leaves them alone until a new commit or
#           release, an apply by hand installs them all the same), running, last_status, last_result, last_time,
#           runs_as_root (the unit runs the game server as root: chaos-ctl.sh server-user fix). Fetches the branch and
#           the map master's metadata (CHAOS_MAP_BRANCH); changes nothing else.
# apply     the update, in steps (each starts with a "STEP n/10 name" line; the last line is "RESULT status: text"):
#            1 check      lock, clean checkout not ahead of the branch, the newest winpkg-N release of CHAOS_RELEASE_REPO
#            2 download   when the release is newer than the installed one: CindersOfChaos-Server-Linux.tar.gz (https
#                         only, size against GitHub's, SHA-256 printed and compared with GitHub's digest), the engine
#                         taken out of it with a checked tar reader, ldd finds every library
#            3 map        the map master (server/README.md "Map master": the owner's edited map, world/ of the branch
#                         CHAOS_MAP_BRANCH, default windows-assets): when its version is newer than the installed map's
#                         (the marker data/world/<map>.otbm.master.json), its files are fetched (a shallow fetch without
#                         blobs; git takes only world/), every part checked against SHA256SUMS and the whole map
#                         decompressed and checked against MAP_MASTER.json. No branch or no master: skipped
#                         (--no-map skips it)
#            4 backup     server/tools/backup.sh with the server up (save first, waiting for the engine's "Saved in steps"
#                         line instead of a fixed 15 s; database dump, config.lua + data/)
#            5 install    the XP rates saved (chaos_config_rates.py), git checkout of the branch, then the install on a
#                         STAGING COPY of the server folder (SERVER.new, same file system, cp -a --reflink=auto; the
#                         game keeps running; install and copy run at low CPU / disk priority): the engine replaced in
#                         the copy (the old one kept as tfs.antes-N), the new map master in place of the copy's map
#                         (map_master.py install: the old map kept as CHAOS_MAP_BACKUP_DIR/<map>.otbm.<timestamp>, the
#                         newest 3 stay), install_all.py --no-sql (its map steps find their work in place; the plan
#                         compile cache lives in CHAOS_CACHE_DIR), the rates put back, the copy owned by the unit's user.
#                         A failure here ends with RESULT failed, the live server never stopped, the checkout put back.
#                         Without room for the copy (or CHAOS_STAGING=0, or SERVER a mount point, or no
#                         server/deploy/chaos_stage_sync.py in the checkout) the install runs as it did before: the
#                         server stopped first, in the live folder, a failure rolled back from the backup.
#            6 database   the server stopped (it saves everyone), what the running game changed in the live folder meanwhile
#                         carried into the copy (chaos_stage_sync.py: new, changed and removed files; a file the game and
#                         the install both changed refuses the swap: RESULT failed, the server started again, nothing
#                         changed; the XP rates set meanwhile are kept), the copy swapped in by two renames (the old
#                         folder stays as SERVER.old for the rollback; data/logs and data/reports move along), the kit's
#                         helper files (clientservices.py, helpai, start / stop scripts) brought up to date, the players'
#                         changelog (data/changelog/changelog.json, server/tools/gen_changelog.py; a shallow checkout
#                         gets about 100 days of history first; never fails the update; also run when nothing else
#                         changed and after a client update is published), the server folder owned by the unit's user,
#                         the server started (the kit's MariaDB runs inside the unit), the database waited for,
#                         install_all.py --only sql, then a restart so the engine starts on the new tables (and map)
#            7 verify     the unit active and "Server Online" in the log within CHAOS_BOOT_TIMEOUT seconds
#                         A failure in steps 6-7 rolls the server back: with a swap SERVER.old is renamed back (seconds;
#                         the new folder stays aside as SERVER.failed-<time> until the next update removes it), else
#                         engine, config.lua and data/ from the backup and the map from its backup; the previous commit,
#                         started and verified again (RESULT rolled-back). The database keeps the new tables (the SQL
#                         files only add; a full restore is the runbook's).
#            8 client     publish_client_update.sh winpkg-N when the release is newer than the live client update
#                         (--no-client skips it)
#            9 downloads  the release's Windows zip and Linux tar.gz into CHAOS_DL_DIR: temporary name, size and
#                         SHA-256 checked, the old file kept as NAME.prev, then renamed; NAME.sha256 and downloads.json
#                         (the downloads page shows release, date, size, checksum) (--no-downloads skips it); then the
#                         same files to Cloudflare R2 when CHAOS_R2_ENV (/etc/chaos/r2.env) has it on (r2_downloads.py)
#           10 site       website/install_site.sh when website/ changed since the site was last installed (state
#                         site_commit; else since this update's start) and CHAOS_SITE_ENV exists
#                         (--no-site skips it); then, when the Discord bot unit is installed, chaos-ctl.sh
#                         discord-bot install (the bot's code from the new checkout, restarted only when it changed); then
#                         chaos-ctl.sh revealmap-build (the beta's explored map of the installed world, O1254) and
#                         worldmap-build (the world map of the website, O1351)
#           Steps 8-10 never undo the server update: a failure there ends with RESULT warn.
#           --at-save (the automatic daily update, O767): the stop of step 6 (or of step 5 without staging) is the daily
#           server save instead of systemctl stop. The kit's start-server.sh restarts the engine after the save; the
#           file KIT/run/stop asks it not to, so the unit ends at the save (players got the save's own warnings).
#           The script waits at most CHAOS_SAVE_WAIT seconds (default 5400) for that stop; no save by then: the stop
#           file goes, nothing was changed (RESULT failed), the server keeps running. The stop file never outlives
#           the script. A unit already stopped is not waited for.
#           --reinstall: run the install (steps 4-7) even with no new code, engine or map: a client pair raised since
#           the last install (chaos-ctl.sh client-pair set after the client update shipped) installs its guarded items.
# downloads only step 9, on its own (no server restart, no code change): the newest release's Windows zip and Linux
#           tar.gz into CHAOS_DL_DIR, the same checks, NAME.prev, NAME.sha256 and downloads.json. For the case where the
#           signed client update was published (publish-update) but the site's download link still serves an older
#           package: a client from that older zip mounts the update over it. Nothing to do when the downloads are the
#           newest release's already (--force replaces them anyway). Exit: 0 ok, 1 failed.
# rollback  back to the state before the last apply: the folder the swap replaced (SERVER.old), or engine, config.lua and
#           data/, the map (when that apply replaced it); the previous commit, the download files (NAME.prev); started and
#           verified. The published client update stays, so the builds players have stay in clientGuardBuilds of the
#           config.lua that came back (chaos_guard_builds.py); the automatic rollback of apply does the same.
#
# Settings (environment; chaos-ctl.sh passes its /etc/chaos/ctl.conf keys of the same names):
#   CHAOS_REPO /opt/chaos/repo         CHAOS_UPDATE_BRANCH main         CHAOS_RELEASE_REPO lucas1089/cinders-of-chaos
#   CHAOS_KIT_DIR /opt/chaos-trial     CHAOS_SERVER_DIR $KIT/server     CHAOS_ENV $KIT/chaos.env (CHAOS_DB_*)
#   CHAOS_UNIT chaos-server            CHAOS_LOG $KIT/logs/server.log   CHAOS_MYSQL $KIT/mariadb/bin/mariadb
#   CHAOS_KIT_STATE /var/lib/chaos/kit-update   CHAOS_WORK_DIR /var/tmp   CHAOS_BOOT_TIMEOUT 900
#   CHAOS_STAGING 1 (0: install with the server stopped, as before)   CHAOS_CACHE_DIR $KIT_STATE/cache (install_all.py's
#   plan compile cache; set it to an empty folder name of your own to move it)
#   CHAOS_SITE_DIR /var/www/chaos      CHAOS_DL_DIR $SITE/dl            CHAOS_SITE_ENV /etc/chaos/site.env
#   CHAOS_MAP_BRANCH windows-assets    CHAOS_MAP_BACKUP_DIR $KIT/map-backups
#   CHAOS_SYSTEMD_DIR /etc/systemd/system (where the Discord bot unit is looked for)
#   CHAOS_SAVE_WAIT 5400, CHAOS_SAVE_POLL 10 (--at-save: the longest wait for the server save and the poll, seconds)
#   CHAOS_BACKUP_DIR (else the env file's, else /var/backups/chaos); publish_client_update.sh reads its own
#   (CHAOS_UPDATE_KEY, ...). Exit: 0 ok, 1 failed, 2 rolled back, 3 ok with warnings.
set -uo pipefail
umask 022

# run from a copy: the checkout this file lives in changes while it runs
if [ -z "${CHAOS_KIT_COPY:-}" ]; then
  copy=$(mktemp "${TMPDIR:-/tmp}/chaos_kit_update.XXXXXX") || exit 1
  cp "$0" "$copy"
  CHAOS_KIT_COPY=$copy CHAOS_DEPLOY_DIR=$(cd "$(dirname "$0")" && pwd) exec bash "$copy" "$@"
fi
trap 'rm -f "$CHAOS_KIT_COPY"' EXIT
# the one door to GitHub (O530): the repository is private, git, the releases API and the asset downloads use the token
# of the VPS (server/deploy/chaos_github.sh; never in the remote URL, a command line or this log)
# shellcheck source=/dev/null
. "${CHAOS_DEPLOY_DIR:?}/chaos_github.sh" || { echo "chaos_kit_update: no chaos_github.sh in $CHAOS_DEPLOY_DIR" >&2; exit 1; }

REPO=${CHAOS_REPO:-/opt/chaos/repo}
BRANCH=${CHAOS_UPDATE_BRANCH:-main}
GHREPO=${CHAOS_RELEASE_REPO:-lucas1089/cinders-of-chaos}
KIT=${CHAOS_KIT_DIR:-/opt/chaos-trial}
SERVER=${CHAOS_SERVER_DIR:-$KIT/server}
ENVFILE=${CHAOS_ENV:-$KIT/chaos.env}
UNIT=${CHAOS_UNIT:-chaos-server}
SLOG=${CHAOS_LOG:-$KIT/logs/server.log}
MYSQL=${CHAOS_MYSQL:-$KIT/mariadb/bin/mariadb}
STATE_DIR=${CHAOS_KIT_STATE:-/var/lib/chaos/kit-update}
WORKBASE=${CHAOS_WORK_DIR:-/var/tmp}
BOOT_TIMEOUT=${CHAOS_BOOT_TIMEOUT:-900}
SYSD=${CHAOS_SYSTEMD_DIR:-/etc/systemd/system}
STAGING=${CHAOS_STAGING:-1}
SAVE_WAIT=${CHAOS_SAVE_WAIT:-5400}
SAVE_POLL=${CHAOS_SAVE_POLL:-10}
CACHE_DIR=${CHAOS_CACHE_DIR:-$STATE_DIR/cache}
SITE=${CHAOS_SITE_DIR:-/var/www/chaos}
DL=${CHAOS_DL_DIR:-$SITE/dl}
SITE_ENV=${CHAOS_SITE_ENV:-/etc/chaos/site.env}
R2_ENV=${CHAOS_R2_ENV:-/etc/chaos/r2.env}
MAP_BRANCH=${CHAOS_MAP_BRANCH:-windows-assets}
MAP_BACKUPS=${CHAOS_MAP_BACKUP_DIR:-$KIT/map-backups}
SERVER_ASSET=CindersOfChaos-Server-Linux.tar.gz
CLIENT_ASSETS="CindersOfChaos-Client-Windows.zip CindersOfChaos-Client-Linux.tar.gz"
STATE="$STATE_DIR/state"

say() { printf '%s\n' "$*"; }
log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*"; }
die() { printf 'chaos_kit_update: %s\n' "$*" >&2; exit 1; }

[[ $GHREPO =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "CHAOS_RELEASE_REPO must be OWNER/REPO"
[[ $BRANCH =~ ^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$ ]] && [[ $BRANCH != *..* ]] || die "bad CHAOS_UPDATE_BRANCH"
[[ $MAP_BRANCH =~ ^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$ ]] && [[ $MAP_BRANCH != *..* ]] || die "bad CHAOS_MAP_BRANCH"
[[ $BOOT_TIMEOUT =~ ^[0-9]+$ ]] || die "CHAOS_BOOT_TIMEOUT must be a number of seconds"
[[ $STAGING =~ ^[01]$ ]] || die "CHAOS_STAGING must be 0 or 1"
[[ $SAVE_WAIT =~ ^[0-9]{1,6}$ ]] && [[ $SAVE_POLL =~ ^[0-9]{1,4}$ ]] || die "CHAOS_SAVE_WAIT / CHAOS_SAVE_POLL must be seconds"
SERVER_REAL=$(readlink -f "$SERVER" 2>/dev/null || echo "$SERVER")
STAGE="$SERVER_REAL.new"      # the staging copy of the server folder (same file system: the swap is a rename)
OLD="$SERVER_REAL.old"        # the folder the swap replaced, kept for the rollback until the next update
g() { chaos_gh_git -C "$REPO" -c safe.directory="$REPO" "$@"; }
# a shallow checkout (docs/HOST_TRIAL.md: git clone --depth 1) can get the new commits of the branch cut off from the
# checkout's own commit: then origin/BRANCH..HEAD counts HEAD although GitHub has it (live 2026-11-29: HEAD 3bef98e6, the
# merge of #545, "not on origin/main"). Deepen the branch a few times until it reaches HEAD; never unshallow the whole
# history. Returns 0 when HEAD is in the branch after it.
join_shallow() {
  local d
  [ "$(g rev-list --count "origin/$BRANCH..HEAD" 2>/dev/null)" = 0 ] && return 0
  [ "$(g rev-parse --is-shallow-repository 2>/dev/null)" = true ] || return 1
  for d in 50 300 2000; do
    g fetch --quiet --deepen="$d" origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH" 2>/dev/null || return 1
    [ "$(g rev-list --count "origin/$BRANCH..HEAD" 2>/dev/null)" = 0 ] && return 0
  done
  return 1
}
# after a failed git command: why (private-repo, token-refused, no-access ...), from one probe of the repository
git_why() { chaos_gh_git_why "$GHREPO"; }
# the install on the staging copy runs beside the live game: low CPU and disk priority
LOWPRIO=""
if command -v nice >/dev/null; then
  LOWPRIO="nice -n 10"
  command -v ionice >/dev/null && LOWPRIO="ionice -c2 -n7 nice -n 10"
fi

state_get() { [ -f "$STATE" ] && sed -n "s/^$1=//p" "$STATE" | tail -n 1; }
# code_new CUR REMOTE: DEPLOYED = the commit last installed (state deployed_commit), CODE_NEW yes / no. New code is what
# the last install did not have, whatever the checkout's HEAD says: a checkout moved by hand (git pull, checkout) is not
# a deploy (O547). No deployed_commit (first run, an old state file) counts as new, unless HEAD is the remote and the
# state records an installed release.
code_new() {
  DEPLOYED=$(state_get deployed_commit)
  if [ -n "$DEPLOYED" ]; then
    if [ "$DEPLOYED" = "$2" ]; then CODE_NEW=no; else CODE_NEW=yes; fi
  elif [ "$1" = "$2" ] && [ -n "$(state_get installed_release)" ]; then
    CODE_NEW=no
  else
    CODE_NEW=yes
  fi
}
# state_set KEY=VALUE...: changes those keys, keeps the others
state_set() {
  mkdir -p "$STATE_DIR"
  local tmp="$STATE.tmp" kv
  [ -f "$STATE" ] && cp "$STATE" "$tmp" || : > "$tmp"
  for kv in "$@"; do
    grep -v "^${kv%%=*}=" "$tmp" > "$tmp.2" || true
    printf '%s\n' "$kv" >> "$tmp.2"
    mv "$tmp.2" "$tmp"
  done
  mv "$tmp" "$STATE"
}

# the GitHub releases: "latest=N" and "asset=NAME SIZE SHA256 ID" (SHA256 "-" when GitHub gives none, ID the asset's
# number for the download) of release N, in REL (empty on failure). The reason of a refusal (private-repo: no token
# saved ...) is in RELEASES_WHY. Not run in a subshell: the variables must stay.
REL="" RELEASES_WHY="" FETCH_SIZE="" FETCH_SHA256=""
releases() {
  local out=$1 code
  REL="" RELEASES_WHY="" FETCH_SIZE="" FETCH_SHA256=""
  code=$(chaos_gh_api GET "/repos/$GHREPO/releases?per_page=50" "$out")
  if [ "$code" != 200 ]; then
    RELEASES_WHY=$(chaos_gh_explain "$code" "$GHREPO")
    [ -n "$RELEASES_WHY" ] || RELEASES_WHY="github-unreachable: HTTP $code from api.github.com"
    return 1
  fi
  # a run that still builds, or that failed, already holds the server package: only a whole release counts (O1168)
  # shellcheck disable=SC2086
  REL=$(python3 -I - "$out" "$SERVER_ASSET" $CLIENT_ASSETS <<'PY'
import json, re, sys
PARTS = {'server.tar', 'server-exe.tar', 'client.tar'}   # deleted by the last job, which also writes the "Client build" line
data = json.load(open(sys.argv[1], encoding='utf-8'))
best = None
for r in data if isinstance(data, list) else []:
    m = re.fullmatch(r'winpkg-([0-9]{1,6})', str(r.get('tag_name', '')))
    if not m or r.get('draft'):
        continue
    names = {a.get('name') for a in r.get('assets') or []}
    if not names.issuperset(sys.argv[2:]) or names & PARTS and not re.search(r'^Client build [0-9]', str(r.get('body') or ''), re.M):
        continue
    n = int(m.group(1))
    if best is None or n > best[0]:
        best = (n, r)
if best is None:
    sys.exit('no whole winpkg-N release')
print('latest=%d' % best[0])
# O1126: the client build of the release (its text says "Client build N,"), for clientGuardBuilds
m = re.search(r'^Client build ([0-9]{1,5}),', str(best[1].get('body') or ''), re.M)
if m:
    print('client_build=%d' % int(m.group(1)))
for a in best[1].get('assets') or []:
    name = str(a.get('name', ''))
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,100}', name) or not isinstance(a.get('id'), int):
        continue
    d = str(a.get('digest') or '')
    sha = d[7:] if re.fullmatch(r'sha256:[0-9a-f]{64}', d) else '-'
    print('asset=%s %d %s %d' % (name, int(a.get('size') or 0), sha, a['id']))
PY
  ) || { REL=""; RELEASES_WHY="no-release: no winpkg-N release with the server package and both client packages in $GHREPO"; return 1; }
}
asset_info() { sed -n "s/^asset=$1 //p" <<< "$REL"; }

# the live client update's version (publish_client_update.sh's manifest), 0 when none
published_client() {
  python3 -I - "$SITE/updates/live/manifest.json" <<'PY' 2>/dev/null || echo 0
import json, sys
print(int(json.loads(json.load(open(sys.argv[1]))['payload'])['version']))
PY
}
dl_release() {
  python3 -I -c 'import json,sys; print(int(json.load(open(sys.argv[1]))["release"]))' "$DL/downloads.json" 2>/dev/null || echo 0
}

# download ASSET of release N into FILE: the API asset address (the repository is private; the token asks for a signed
# address, which is the one https download), size as GitHub says, sha256 printed and compared when known
fetch_asset() {
  local name=$1 file=$2 info size sha id got
  FETCH_SIZE=""
  FETCH_SHA256=""
  info=$(asset_info "$name")
  [ -n "$info" ] || { log "release winpkg-$LATEST has no $name"; return 1; }
  read -r size sha id <<< "$info"
  log "download $name of winpkg-$LATEST ($size bytes)"
  chaos_gh_download "$GHREPO" "$id" "$file" 8589934592 || { log "download failed: $CHAOS_GH_WHY"; return 1; }
  got=$(stat -c %s "$file")
  [ "$got" = "$size" ] || { log "size $got, GitHub says $size: refused"; return 1; }
  [ "$got" -ge 1048576 ] || { log "only $got bytes: refused (an error page?)"; return 1; }
  FETCH_SIZE=$got
  got=$(sha256sum "$file" | cut -d' ' -f1)
  log "sha256 $got"
  if [ "$sha" != - ] && [ "$sha" != "$got" ]; then log "GitHub's digest is $sha: refused"; return 1; fi
  FETCH_SHA256=$got
  return 0
}

# the engine out of the server package: every entry checked; CindersOfChaos-Server-Linux/server/tfs and its libraries
# (server/lib/: the engine's RUNPATH is $ORIGIN/lib) written under DEST (DEST/tfs, DEST/lib/); a link in lib/ may only
# name a file of lib/ itself
# the kit's helper files beside the engine, from this checkout (the same list as tools/linux/package_server.sh): a kit
# made from an older package lacks the newer ones (clientservices.py: the login-screen services; live log 2026-10-21)
# and keeps old start / stop scripts. Copied when missing or different; a source missing in the checkout is skipped.
# the players' changelog (server/README.md "Changelog"): server/tools/gen_changelog.py writes
# $SERVER/data/changelog/changelog.json from the history of this checkout; patchnotes.lua reads it again within a
# minute, so no restart is needed for it. The kit's checkout may be a shallow clone (docs/HOST_TRIAL.md: git clone
# --depth 1): then about 100 days of the branch and the winpkg-N tags are fetched first (one bounded fetch); a full
# checkout only gets the tags (never pruned here, so a version GitHub dropped stays known). Never fails the update:
# a problem is logged and the old file stays.
changelog() {
  local gen="$REPO/server/tools/gen_changelog.py" out="$SERVER/data/changelog/changelog.json" since pub
  [ -f "$gen" ] || { log "changelog: no server/tools/gen_changelog.py in this checkout: skipped"; return 0; }
  if [ "$(g rev-parse --is-shallow-repository 2>/dev/null)" = true ]; then
    since=$(date -d '-100 days' +%F 2>/dev/null || echo 2000-01-01)
    g fetch --quiet --shallow-since="$since" origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH" \
      '+refs/tags/winpkg-*:refs/tags/winpkg-*' 2>/dev/null || log "changelog: could not fetch more history (the list may be short)"
  else
    g fetch --quiet origin '+refs/tags/winpkg-*:refs/tags/winpkg-*' 2>/dev/null || log "changelog: could not fetch the winpkg tags"
  fi
  pub=$(published_client)
  if timeout 120 python3 -I "$gen" --repo "$REPO" --out "$out" --published-client "${pub:-0}" 2>&1 | tail -n 3 \
    && [ "${PIPESTATUS[0]}" = 0 ]; then
    return 0
  fi
  log "WARN: the changelog was not written (the old file stays)"
  return 0
}

sync_sidecars() {
  local pair src dst n=0
  for pair in \
    "server/tools/clientservices.py:$SERVER/tools/clientservices.py:0644" \
    "server/tools/helpai.py:$SERVER/tools/helpai.py:0644" \
    "server/tools/helpai_config.json:$SERVER/tools/helpai_config.json:0644" \
    "server/tools/rsa_key.py:$SERVER/tools/rsa_key.py:0644" \
    "server/tools/chaos_crashlog.sh:$SERVER/tools/chaos_crashlog.sh:0755" \
    "website/overlay/plugins/chaos/wiki/wiki_data.json:$SERVER/tools/wiki_data.json:0644" \
    "website/overlay/plugins/chaos/guide/guide_data.json:$SERVER/tools/guide_data.json:0644" \
    "tools/linux/server/start-server.sh:$KIT/start-server.sh:0755" \
    "tools/linux/server/stop-server.sh:$KIT/stop-server.sh:0755" \
    "tools/linux/server/add-account.sh:$KIT/add-account.sh:0755"; do
    src="$REPO/${pair%%:*}"; dst=${pair#*:}; dst=${dst%:*}
    [ -f "$src" ] || continue
    if ! cmp -s "$src" "$dst"; then
      mkdir -p "$(dirname "$dst")" && install -m "${pair##*:}" "$src" "$dst" && n=$((n + 1))
    fi
  done
  log "kit helper files: $n updated"
}

extract_tfs() {
  python3 -I - "$1" "$2" <<'PY'
import os, sys, tarfile
src, dest = sys.argv[1], sys.argv[2]
base = 'CindersOfChaos-Server-Linux/server/'
found = False
libs = 0
os.makedirs(os.path.join(dest, 'lib'))
with tarfile.open(src, 'r:gz') as t:
    for m in t:
        n = m.name
        if n.startswith('/') or '\0' in n or '..' in n.split('/'):
            sys.exit('refused entry %r: unsafe path' % n)
        n = n.lstrip('./')
        if n == base + 'tfs':
            target = os.path.join(dest, 'tfs')
        elif n.startswith(base + 'lib/') and '/' not in n[len(base) + 4:] and n != base + 'lib/':
            target = os.path.join(dest, 'lib', n[len(base) + 4:])
        else:
            continue
        if m.issym():
            if not n.startswith(base + 'lib/') or '/' in m.linkname or m.linkname in ('', '.', '..'):
                sys.exit('refused link %r -> %r' % (n, m.linkname))
            os.symlink(m.linkname, target)
            libs += 1
            continue
        if not m.isfile() or m.size > 512 * 1024 * 1024:
            sys.exit('%s is not a regular file of at most 512 MB' % n)
        f = t.extractfile(m)
        with open(target, 'xb') as out:
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                out.write(b)
        if target.endswith('/tfs'):
            os.chmod(target, 0o755)
            found = True
        else:
            os.chmod(target, 0o644)
            libs += 1
if not found:
    sys.exit('no %stfs in the package' % base)
print('engine: %stfs, %d librar%s' % (base, libs, 'y' if libs == 1 else 'ies'))
PY
}

# ------------------------------------------------------------------------------------------------ the map master
# MAP_STATE: "none" (no branch, or no world/MAP_MASTER.json on it), "error" (the fetch failed) or the master's version.
# The fetch is shallow and without blobs (git fetches a file's blob when it is read), so the large parts of the other
# files of the branch never come down; the checkout of CHAOS_UPDATE_BRANCH is not touched.
map_master_version() {
  local rc
  g ls-remote --exit-code --heads origin "refs/heads/$MAP_BRANCH" >/dev/null 2>&1; rc=$?
  if [ "$rc" = 2 ]; then MAP_STATE=none; return 0; fi
  [ "$rc" = 0 ] || { MAP_STATE=error; return 1; }
  g fetch --quiet --depth=1 --filter=blob:none origin "+refs/heads/$MAP_BRANCH:refs/remotes/origin/$MAP_BRANCH" 2>/dev/null \
    || { MAP_STATE=error; return 1; }
  if ! g cat-file -e "origin/$MAP_BRANCH:world/MAP_MASTER.json" 2>/dev/null; then MAP_STATE=none; return 0; fi
  MAP_STATE=$(g show "origin/$MAP_BRANCH:world/MAP_MASTER.json" 2>/dev/null | python3 -I -c \
    'import json, sys; v = json.load(sys.stdin)["version"]; assert isinstance(v, int) and v > 0; print(v)' 2>/dev/null) \
    || { MAP_STATE=error; return 1; }
}
# the version of the map master installed in the server folder (its marker next to the map of config.lua's mapName), 0
installed_map() {
  python3 -I - "$SERVER" <<'PY' 2>/dev/null || echo 0
import json, os, re, sys
cfg = open(os.path.join(sys.argv[1], 'config.lua'), encoding='latin-1').read()
name = re.search(r'^\s*mapName\s*=\s*"([A-Za-z0-9_.-]+)"', cfg, re.M).group(1)
v = json.load(open(os.path.join(sys.argv[1], 'data', 'world', name + '.otbm.master.json')))['version']
print(int(v))
PY
}
# the map path of config.lua's mapName
map_path() {
  python3 -I - "$SERVER" <<'PY'
import os, re, sys
cfg = open(os.path.join(sys.argv[1], 'config.lua'), encoding='latin-1').read()
name = re.search(r'^\s*mapName\s*=\s*"([A-Za-z0-9_.-]+)"', cfg, re.M).group(1)
print(os.path.join(sys.argv[1], 'data', 'world', name + '.otbm'))
PY
}
# world/ of the map branch into DEST (only plain file names), and the branch's map_master.py as DEST/../map_master.py
map_fetch_files() {
  local dest=$1 name base n=0
  mkdir -p "$dest" || return 1
  while IFS= read -r name; do
    base=${name#world/}
    [[ $base =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$ ]] || continue
    g cat-file blob "origin/$MAP_BRANCH:$name" > "$dest/$base" || return 1
    n=$((n + 1))
  done < <(g ls-tree --name-only "origin/$MAP_BRANCH" world/)
  log "map master: $n file(s) of $MAP_BRANCH:world/"
  g show "origin/$BRANCH:server/tools/map_master.py" > "$(dirname "$dest")/map_master.py" \
    || { log "origin/$BRANCH has no server/tools/map_master.py"; return 1; }
}

# ------------------------------------------------------------------------------------------------ check
cmd_check() {
  local cur remote work n why shortd
  [ -d "$REPO/.git" ] || g rev-parse --git-dir >/dev/null 2>&1 || die "no git checkout at $REPO (CHAOS_REPO)"
  say "branch=$BRANCH"
  if ! g fetch --quiet origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH" 2>/dev/null; then
    why=$(git_why) || why=""
    die "git fetch origin $BRANCH failed${why:+ ($why)}"
  fi
  join_shallow || true
  cur=$(g rev-parse HEAD) remote=$(g rev-parse "origin/$BRANCH")
  say "local_commit=$(g rev-parse --short HEAD)"
  say "remote_commit=$(g rev-parse --short "origin/$BRANCH")"
  say "behind=$(g rev-list --count "HEAD..origin/$BRANCH")"
  say "ahead=$(g rev-list --count "origin/$BRANCH..HEAD")"
  code_new "$cur" "$remote"
  shortd=none
  [ -n "$DEPLOYED" ] && { shortd=$(g rev-parse --short "$DEPLOYED" 2>/dev/null) || shortd=$DEPLOYED; }
  say "deployed_commit=$shortd"
  if [ "$CODE_NEW" = yes ] && [ "$cur" = "$remote" ]; then
    say "note=the checkout is ahead of what is deployed: $shortd is installed, $(g rev-parse --short HEAD) is not"
  fi
  g log --no-decorate --format='commit=%h %s' -n 15 "HEAD..origin/$BRANCH" | cut -c1-160
  work=$(mktemp -d "$WORKBASE/chaos-kit-check.XXXXXX") || die "no work folder in $WORKBASE"
  releases "$work/rel.json" || say "github_error=${RELEASES_WHY%%:*}"
  rm -rf "$work"
  LATEST=$(sed -n 's/^latest=//p' <<< "$REL")
  n=$(state_get installed_release)
  say "installed_release=${n:-unknown}"
  say "latest_release=${LATEST:-unknown}"
  if [ -z "$LATEST" ]; then say "needs_engine=unknown"
  elif [ -z "$n" ] || [ "$n" -lt "$LATEST" ]; then say "needs_engine=yes"
  else say "needs_engine=no"; fi
  local needs_map=no imap
  map_master_version || true
  imap=$(installed_map)
  case $MAP_STATE in
    none) say "map_master=none" ;;
    error) say "map_master=unknown"; needs_map=unknown ;;
    *) say "map_master=$MAP_STATE"; [ "$imap" -lt "$MAP_STATE" ] && needs_map=yes ;;
  esac
  say "installed_map=$imap"
  say "needs_map=$needs_map"
  n=$(published_client)
  say "published_client=$n"
  [ -n "$LATEST" ] && [ "$n" -lt "$LATEST" ] && [ -n "$(asset_info CindersOfChaos-Client-Windows.zip)" ] \
    && say "needs_client=yes" || say "needs_client=no"
  n=$(dl_release)
  say "downloads_release=$n"
  [ -n "$LATEST" ] && [ "$n" -lt "$LATEST" ] && [ -d "$DL" ] && say "needs_downloads=yes" || say "needs_downloads=no"
  # the site counts from the commit it was last installed from (a checkout moved by hand skips no site change)
  n=$(state_get site_commit); [ -n "$n" ] && g cat-file -e "$n^{commit}" 2>/dev/null || n=$cur
  if g diff --quiet "$n" "$remote" -- website/ 2>/dev/null; then say "website_changed=no"; else say "website_changed=yes"; fi
  if [ "$CODE_NEW" = yes ] || [ "$(state_get installed_release)" != "$LATEST" ] || [ "$needs_map" = yes ]; then
    say "update_available=yes"
  else
    say "update_available=no"
  fi
  n=$(state_get rejected_commit)
  if [ -n "$n" ] && [ "$n" = "$remote" ] && { [ -z "$LATEST" ] || [ "$(state_get rejected_release)" = "$LATEST" ]; }; then
    say "rejected=yes"
  else
    say "rejected=no"
  fi
  if [ -f "$STATE_DIR/.lock" ] && ! flock -n "$STATE_DIR/.lock" true; then say "running=yes"; else say "running=no"; fi
  say "last_status=$(state_get status)"
  say "last_result=$(state_get result)"
  say "last_time=$(state_get time)"
  if [ "$(unit_runs_as)" = root ]; then say "runs_as_root=yes"; else say "runs_as_root=no"; fi
}

# ------------------------------------------------------------------------------------------------ the server
# the user the unit runs the game server as; systemd's default (no User=) is root
unit_runs_as() {
  local u
  u=$(systemctl show -p User --value "$UNIT" 2>/dev/null || true)
  case $u in ''|0) u=root ;; esac
  printf '%s' "$u"
}
# the engine warns "executed as root user" when the unit runs it as root; chaos-ctl.sh server-user fix is the repair
warn_root_unit() {
  [ "$(unit_runs_as)" = root ] || return 0
  log "WARNING: the unit $UNIT runs the game server as root (the engine says so in its log). Update is not affected; fix it with the admin app, Comandos > Saúde e espaço > Servidor como usuário chaos > Corrigir (chaos-ctl.sh server-user fix)"
}
active() { systemctl is-active --quiet "$UNIT"; }
log_size() { stat -c %s "$SLOG" 2>/dev/null || echo 0; }
# the unit active and "Server Online" in the log after byte FROM, within BOOT_TIMEOUT seconds
wait_online() {
  local from=$1 waited=0
  log "waiting for \"Server Online\" in $SLOG (at most ${BOOT_TIMEOUT}s; the map load takes a few minutes)"
  while :; do
    [ "$(log_size)" -ge "$from" ] || from=0
    # counted, not `grep -q`: that one leaves at the match, tail gets SIGPIPE on a busy log and pipefail says "no"
    if [ "$(tail -c +"$((from + 1))" "$SLOG" 2>/dev/null | grep -c 'Server Online')" -gt 0 ]; then
      if active; then log "ok: the server is online"; return 0; fi
    fi
    if ! active; then
      log "FAIL: $UNIT is not running ($(systemctl is-active "$UNIT" 2>/dev/null))"
      tail -c +"$((from + 1))" "$SLOG" 2>/dev/null | tail -n 15
      return 1
    fi
    if [ "$waited" -ge "$BOOT_TIMEOUT" ]; then
      log "FAIL: no \"Server Online\" after ${BOOT_TIMEOUT}s"
      tail -c +"$((from + 1))" "$SLOG" 2>/dev/null | tail -n 15
      return 1
    fi
    sleep 1
    waited=$((waited + 1))
  done
}
# --at-save (O767): the daily server save is the stop. KIT/run/stop asks start-server.sh not to start the engine again
# after the save; the unit then ends by itself. Returns 1 (stop file removed, nothing stopped) when no save came within
# SAVE_WAIT seconds or the request cannot be written.
STOPREQ="$KIT/run/stop"
STOPREQ_MINE=""
drop_stopreq() { if [ -n "$STOPREQ_MINE" ]; then rm -f "$STOPREQ"; STOPREQ_MINE=""; fi; }
wait_save() {
  local waited=0
  if ! active; then log "$UNIT is not running: no save to wait for"; return 0; fi
  if ! { [ -d "$KIT/run" ] && : > "$STOPREQ"; }; then
    log "FAIL: cannot write $STOPREQ (the kit's start-server.sh reads it)"
    return 1
  fi
  STOPREQ_MINE=1
  log "waiting for the daily server save to stop $UNIT (at most ${SAVE_WAIT}s); players get the save's own warnings"
  while active; do
    if [ "$waited" -ge "$SAVE_WAIT" ]; then
      drop_stopreq
      log "FAIL: no server save within ${SAVE_WAIT}s"
      return 1
    fi
    sleep "$SAVE_POLL"
    if [ "$SAVE_POLL" -gt 0 ]; then waited=$((waited + SAVE_POLL)); else waited=$((waited + 1)); fi
  done
  drop_stopreq
  log "$UNIT stopped at the server save"
  return 0
}
# the game database answers (the kit starts it inside the unit)
wait_db() {
  local cnf i
  cnf=$(mktemp) || return 1
  chmod 600 "$cnf"
  ( set -a; . "$ENVFILE"; set +a
    printf '[client]\nhost=%s\nport=%s\nuser=%s\npassword="%s"\n' "${CHAOS_DB_HOST:-127.0.0.1}" "${CHAOS_DB_PORT:-3306}" \
      "${CHAOS_DB_USER:-chaos}" "${CHAOS_DB_PASS:-}" ) > "$cnf"
  for i in $(seq 1 120); do
    if "$MYSQL" --defaults-extra-file="$cnf" -N -B -e 'SELECT 1' >/dev/null 2>&1; then
      rm -f "$cnf"; log "the database answers"; return 0
    fi
    active || break
    sleep 1
    : "$i"
  done
  rm -f "$cnf"
  log "FAIL: the database did not answer in 120 s"
  return 1
}
own_server() {  # [DIR]: the server folder owned by the unit's user (DIR default: the live folder)
  local dir=${1:-$SERVER} user group
  user=$(systemctl show -p User --value "$UNIT" 2>/dev/null || true)
  group=$(systemctl show -p Group --value "$UNIT" 2>/dev/null || true)
  [ -n "$user" ] && [ "$user" != root ] || return 0
  chown -R "$user:${group:-$user}" "$dir" && log "ownership of $dir: $user:${group:-$user}"
}
install_all() {  # DIR, then extra arguments for install_all.py; the database settings of the env file
  local dir=$1; shift
  ( set -a; . "$ENVFILE"; set +a
    export CHAOS_CACHE_DIR="$CACHE_DIR"
    $LOWPRIO python3 -I "$REPO/server/tools/install_all.py" "$dir" --mysql "$MYSQL" --quiet "$@" )
}

# ------------------------------------------------------------------------------------------------ the staging copy
# The install (install_all.py, minutes) runs on a copy of the server folder while the game keeps running; the game is
# stopped only for the swap of the two folders, the database step and the boot. server/README.md "Updating the kit server".
STAGE_SYNC_REL=server/deploy/chaos_stage_sync.py
# what the spells step of install_all.py leaves for its sql step (RENAME_SQL): changed, it is an SQL change like server/sql/
RENAME_SQL_REL=data/chaos_rename_spells.sql
# can_stage: 0 when the install can run on a copy beside the folder (CHAOS_STAGING=1, the helper in this checkout, the
# folder on the same file system as its parent so the swap is a rename, room for a second copy); else the reason is
# logged and the install runs with the server stopped, as before
can_stage() {
  local par need free
  [ "$STAGING" = 1 ] || { log "staging copy off (CHAOS_STAGING=0): the install runs with the server stopped"; return 1; }
  [ -f "$REPO/$STAGE_SYNC_REL" ] || { log "no $STAGE_SYNC_REL in this checkout: the install runs with the server stopped"; return 1; }
  par=$(dirname "$SERVER_REAL")
  [ -w "$par" ] || { log "no staging copy: $par is not writable; the install runs with the server stopped"; return 1; }
  if [ "$(stat -c %d "$SERVER_REAL")" != "$(stat -c %d "$par")" ]; then
    log "no staging copy: $SERVER_REAL is a mount point; the install runs with the server stopped"; return 1
  fi
  need=$(du -sk --exclude=logs --exclude=reports "$SERVER_REAL" 2>/dev/null | cut -f1)
  free=$(df -Pk "$par" 2>/dev/null | awk 'NR==2 {print $4}')
  need=${need:-0} free=${free:-0}
  if [ "$free" -lt "$((need + need / 10 + 102400))" ] && [ -d "$OLD" ]; then
    log "freeing room: $OLD (the folder the last update replaced) goes"
    rm -rf "$OLD"
    free=$(df -Pk "$par" 2>/dev/null | awk 'NR==2 {print $4}'); free=${free:-0}
  fi
  if [ "$free" -lt "$((need + need / 10 + 102400))" ]; then
    log "no staging copy: $((free / 1024)) MB free in $par, about $((need / 1024)) MB needed; the install runs with the server stopped"
    return 1
  fi
  return 0
}
# stage_prepare: $STAGE is a copy of the live folder (without data/logs and data/reports, which the install does not
# read); $work/manifest.json says what the files were, so the swap can tell what the game changed meanwhile
stage_prepare() {
  rm -rf "$STAGE" "$OLD.gone" "$SERVER_REAL".failed-*
  python3 -I "$REPO/$STAGE_SYNC_REL" manifest "$SERVER_REAL" "$work/manifest.json" || return 1
  cp -p "$SERVER_REAL/config.lua" "$work/config0.lua" || return 1
  mkdir "$STAGE" || return 1
  # shellcheck disable=SC2086 # LOWPRIO is a command prefix of several words
  find "$SERVER_REAL" -mindepth 1 -maxdepth 1 ! -name data ! -name 'tfs.antes-*' -print0 \
    | xargs -0 -r $LOWPRIO cp -a --reflink=auto -t "$STAGE" || return 1
  mkdir "$STAGE/data" && chmod --reference="$SERVER_REAL/data" "$STAGE/data" \
    && chown --reference="$SERVER_REAL/data" "$STAGE/data" && touch -r "$SERVER_REAL/data" "$STAGE/data" || return 1
  # shellcheck disable=SC2086
  find "$SERVER_REAL/data" -mindepth 1 -maxdepth 1 ! -name logs ! -name reports ! -name world -print0 \
    | xargs -0 -r $LOWPRIO cp -a --reflink=auto -t "$STAGE/data" || return 1
  if [ -d "$SERVER_REAL/data/world" ]; then
    mkdir "$STAGE/data/world" && chmod --reference="$SERVER_REAL/data/world" "$STAGE/data/world" \
      && chown --reference="$SERVER_REAL/data/world" "$STAGE/data/world" && touch -r "$SERVER_REAL/data/world" "$STAGE/data/world" || return 1
    # shellcheck disable=SC2086
    find "$SERVER_REAL/data/world" -mindepth 1 -maxdepth 1 ! -name '*.otbm.bak' -print0 \
      | xargs -0 -r $LOWPRIO cp -a --reflink=auto -t "$STAGE/data/world" || return 1
    find "$SERVER_REAL/data/world" -mindepth 1 -maxdepth 1 -name '*.otbm.bak' -print0 \
      | xargs -0 -r cp -al -t "$STAGE/data/world" 2>/dev/null \
      || { # shellcheck disable=SC2086
           find "$SERVER_REAL/data/world" -mindepth 1 -maxdepth 1 -name '*.otbm.bak' -print0 \
             | xargs -0 -r $LOWPRIO cp -a --reflink=auto -t "$STAGE/data/world"; } || return 1
  fi
  log "staging copy: $STAGE ($(du -sh "$STAGE" 2>/dev/null | cut -f1))"
}
# install_into DIR: the engine, the map master and install_all.py (every step but sql) into the server folder DIR, then
# the saved XP rates back. Sets ENGINE_BK_REL (the old engine, relative to the folder) and MAP_BK (the old map's backup).
# Reads cmd_apply's variables: engine_new, map_new, work, LATEST, stamp, rates.
install_into() {
  local dir=$1 a mout bk
  if [ -n "$engine_new" ]; then
    bk="$dir/tfs.antes-$LATEST"
    [ -e "$bk" ] && bk="$bk.$stamp"
    if cp -p "$dir/tfs" "$bk" && { [ ! -d "$dir/lib" ] || cp -a "$dir/lib" "$bk.lib"; } \
      && install -m 0755 "$engine_new/tfs" "$dir/tfs" && rm -rf "$dir/lib.new" \
      && cp -a "$engine_new/lib" "$dir/lib.new" && rm -rf "${dir:?}/lib" && mv "$dir/lib.new" "$dir/lib"; then
      ENGINE_BK_REL=${bk#"$dir"/}
      log "engine of winpkg-$LATEST installed (the old one: $ENGINE_BK_REL)"
    else
      log "FAIL: could not replace the engine"; return 1
    fi
  fi
  if [ -n "$map_new" ]; then
    log "map master version $map_new in place of the map:"
    mout=$(python3 -I "$work/map/map_master.py" install "$work/map/world" "$dir" --backup-dir "$MAP_BACKUPS" \
      --stamp "$stamp" 2>&1); a=$?
    say "$mout" | tail -n 12
    MAP_BK=$(sed -n 's/^backup=//p' <<< "$mout" | tail -n 1)
    [ "$a" = 0 ] || { log "FAIL: the map master was not installed"; return 1; }
  fi
  log "install_all.py (every step but sql${STAGED:+; on the staging copy, the game keeps running}):"
  install_all "$dir" --no-sql 2>&1 | tail -n 60
  [ "${PIPESTATUS[0]}" = 0 ] || { log "FAIL: install_all.py failed"; return 1; }
  python3 -I "$REPO/server/deploy/chaos_config_rates.py" restore "$dir/config.lua" "$rates" || return 1
  # O1126: the server that starts now accepts the client of this release (published at step 8), whoever started its build
  local gb
  gb=$(sed -n 's/^client_build=//p' <<< "$REL")
  if [ -n "$gb" ] && [ "$client" = 1 ] && [ -f "$REPO/server/deploy/chaos_guard_builds.py" ]; then
    log "clientGuardBuilds: client build $gb: $(python3 -I "$REPO/server/deploy/chaos_guard_builds.py" add "$dir/config.lua" "$gb")"
  fi
}
# the checkout back where it was before this update (a failed staging install, a refused swap)
revert_checkout() {
  if [ -n "$orig_branch" ]; then g checkout --quiet -B "$orig_branch" "$cur"; else g checkout --quiet --detach "$cur"; fi
  log "checkout back at $(g rev-parse --short "$cur")"
}
# stage_abort REASON [restart]: nothing was changed in the live folder; the staging copy goes, the checkout goes back,
# the server is started again when it was stopped; ends the update with RESULT failed (the state of the update before is
# untouched: it is recorded only after the swap)
stage_abort() {
  local why=$1 from
  rm -rf "$STAGE"
  revert_checkout
  if [ "${2:-}" = restart ]; then
    from=$(log_size)
    systemctl start "$UNIT" || true
    wait_online "$from" || finish failed "$why; the server did not come back up: docs/LAUNCH.md \"Incident runbook\"" 1
  fi
  finish failed "$why: the live server folder was not changed and the server runs the previous version" 1
}
# config_changed BEFORE NOW: " (key, key)" for the config.lua keys whose line differs (a setting written while the
# install ran, as chaos-ctl.sh client-pair set); empty when no `key = value` line differs
config_changed() {
  python3 -I - "$1" "$2" <<'PY' 2>/dev/null || true
import re, sys
def keys(path):
    out = {}
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            m = re.match(r'\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$', line)
            if m:
                out[m.group(1)] = m.group(2)
    return out
a, b = keys(sys.argv[1]), keys(sys.argv[2])
changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
if changed:
    more = len(changed) - 6
    sys.stdout.write(' (%s%s)' % (', '.join(changed[:6]), ', %d more' % more if more > 0 else ''))
PY
}
# swap_in: the server is stopped. What the game changed in the live folder since the copy (chaos_stage_sync.py) goes
# into the copy, then the copy takes the folder's place and the folder stays as $OLD. 0 ok; 1: nothing swapped, the live
# folder is as it was
swap_in() {
  local out rc live_rates="$work/rates-live.json"
  out=$(python3 -I "$REPO/$STAGE_SYNC_REL" sync "$SERVER_REAL" "$STAGE" "$work/manifest.json" --ignore config.lua 2>&1); rc=$?
  say "$out" | tail -n 8
  [ "$rc" = 0 ] || { log "FAIL: the game changed files the install changed too (above) or the sync failed"; return 1; }
  # config.lua: the XP rates (chaos-ctl.sh xp-rate) may have changed since the copy; anything else is a conflict
  if ! cmp -s "$SERVER_REAL/config.lua" "$work/config0.lua"; then
    python3 -I "$REPO/server/deploy/chaos_config_rates.py" save "$SERVER_REAL/config.lua" "$live_rates" >/dev/null \
      && cp "$work/config0.lua" "$work/config1.lua" \
      && python3 -I "$REPO/server/deploy/chaos_config_rates.py" restore "$work/config1.lua" "$live_rates" >/dev/null \
      && cmp -s "$work/config1.lua" "$SERVER_REAL/config.lua" \
      || { log "FAIL: config.lua changed since the copy in more than the XP rates$(config_changed "$work/config0.lua" "$SERVER_REAL/config.lua"). Run the update again: it starts from the config.lua of now"; return 1; }
    python3 -I "$REPO/server/deploy/chaos_config_rates.py" restore "$STAGE/config.lua" "$live_rates" || return 1
  fi
  mv "$SERVER_REAL" "$OLD" || return 1
  if ! mv "$STAGE" "$SERVER_REAL"; then
    mv "$OLD" "$SERVER_REAL"; log "FAIL: could not move the staging copy into place"; return 1
  fi
  local d
  for d in logs reports; do
    if [ -d "$OLD/data/$d" ]; then rm -rf "${SERVER_REAL:?}/data/$d"; mv "$OLD/data/$d" "$SERVER_REAL/data/$d"; fi
  done
  log "the staging copy is the server folder now (the folder it replaced: $OLD)"
}
# swap_back OLDDIR: the rollback of a swapped update: the new folder aside ($SERVER_REAL.failed-STAMP, removed by the
# next update), OLDDIR in its place, the logs carried over; 0 ok
swap_back() {
  local old=$1 d aside
  aside="$SERVER_REAL.failed-$(date '+%Y%m%d-%H%M%S')"
  mv "$SERVER_REAL" "$aside" || return 1
  if ! mv "$old" "$SERVER_REAL"; then mv "$aside" "$SERVER_REAL"; return 1; fi
  for d in logs reports; do
    if [ -d "$aside/data/$d" ]; then rm -rf "${SERVER_REAL:?}/data/$d"; mv "$aside/data/$d" "$SERVER_REAL/data/$d"; fi
  done
  log "rollback: the folder before the update is back ($old -> $SERVER_REAL; the new one: $aside)"
}

# the server back to the recorded state before the update: engine, config.lua + data/, commit; started and verified
restore_server() {
  local prev engine_bk archive aside stamp from old swapped=0 guard gres
  prev=$(state_get prev_commit) engine_bk=$(state_get engine_backup) archive=$(state_get data_archive)
  old=$(state_get old_server)
  [ -f "$SERVER/config.lua" ] && [ -d "$SERVER/data" ] || { log "FAIL: $SERVER is not a server folder"; return 1; }
  stamp=$(date '+%Y%m%d-%H%M%S')
  # what goes away here is not installed again by the daily update (check: rejected); installed_at is the failsafe's
  # (chaos_failsafe.py: a crash loop within 2 hours of an update rolls it back)
  state_set "rejected_commit=$(state_get target_commit)" "rejected_release=$(state_get target_release)" "installed_at="
  # the client builds players have now: the client update stays published, so the old config.lua must accept them too
  guard=$(python3 -I "$REPO/server/deploy/chaos_guard_builds.py" in-use "$SERVER/config.lua" "$SITE/updates/live/manifest.json" 2>/dev/null) || guard=unknown
  log "rollback: stopping $UNIT"
  systemctl stop "$UNIT" || true
  # an update that swapped folders: the folder it replaced is renamed back (seconds, the archive is the fallback)
  if [ -n "$old" ] && [ -d "$old" ] && swap_back "$old"; then
    swapped=1
    state_set "old_server="
  fi
  if [ "$swapped" = 1 ]; then
    :
  elif [ -n "$engine_bk" ] && [ -f "$engine_bk" ]; then
    install -m 0755 "$engine_bk" "$SERVER/tfs" && log "engine put back from $engine_bk"
    if [ -d "$engine_bk.lib" ]; then
      rm -rf "${SERVER:?}/lib" && cp -a "$engine_bk.lib" "$SERVER/lib" && log "engine libraries put back from $engine_bk.lib"
    fi
  fi
  if [ "$swapped" = 1 ]; then
    :
  elif [ -n "$archive" ] && [ -f "$archive" ]; then
    aside="$SERVER/data.before-rollback-$stamp"
    mv "$SERVER/data" "$aside"
    cp -p "$SERVER/config.lua" "$SERVER/config.lua.before-rollback-$stamp"
    if tar -C "$SERVER" -xzf "$archive" config.lua data; then
      # the archive leaves out the maps, logs and reports: carry them over
      (cd "$aside" && find . -name '*.otbm' -type f -print0) | while IFS= read -r -d '' f; do
        mkdir -p "$SERVER/data/$(dirname "$f")"
        mv "$aside/$f" "$SERVER/data/$f"
      done
      for d in logs reports; do
        if [ -d "$aside/$d" ]; then rm -rf "${SERVER:?}/data/$d"; mv "$aside/$d" "$SERVER/data/$d"; fi
      done
      log "config.lua and data/ restored from $archive (the replaced folder: $aside)"
    else
      rm -rf "$SERVER/data"; mv "$aside" "$SERVER/data"
      cp -p "$SERVER/config.lua.before-rollback-$stamp" "$SERVER/config.lua"
      log "FAIL: could not unpack $archive: data/ left as it was"
    fi
  else
    log "no data archive recorded: config.lua and data/ stay"
  fi
  local map_bk target
  map_bk=$(state_get map_backup)
  if [ "$swapped" = 0 ] && [ -n "$map_bk" ] && [ -f "$map_bk" ] && target=$(map_path); then
    if cp -p "$map_bk" "$target.rollback-new" && mv -f "$target.rollback-new" "$target"; then
      log "map put back from $map_bk"
    else
      rm -f "$target.rollback-new"; log "FAIL: could not put the map back from $map_bk"
    fi
  fi
  # before the checkout goes back: the older one may not have this tool
  if [ "$guard" = unknown ]; then
    log "WARN: could not read the client builds in use: look at clientGuardBuilds in $SERVER/config.lua if players cannot log in"
  elif [ -n "$guard" ]; then
    # shellcheck disable=SC2086 # numbers with a space between
    gres=$(python3 -I "$REPO/server/deploy/chaos_guard_builds.py" add "$SERVER/config.lua" $guard) || gres="FAILED, put them in by hand"
    log "clientGuardBuilds: the client builds in use ($guard) in the config.lua of before: $gres"
  fi
  if [ -n "$prev" ]; then
    g checkout --quiet --detach "$prev" && log "checkout back at $(g rev-parse --short "$prev")"
  fi
  own_server
  from=$(log_size)
  systemctl start "$UNIT" || true
  if wait_online "$from"; then
    state_set "installed_release=$(state_get prev_release)" "deployed_commit=$prev"
    return 0
  fi
  return 1
}

finish() {  # STATUS TEXT EXIT
  state_set "status=$1" "result=$2" "time=$(date '+%F %T')"
  say ""
  say "RESULT $1: $2"
  exit "$3"
}

lock() {
  mkdir -p "$STATE_DIR"
  chmod 700 "$STATE_DIR"
  exec 8>"$STATE_DIR/.lock"
  flock -n 8 || die "another update or rollback is running"
}

# ------------------------------------------------------------------------------------------------ apply
cmd_apply() {
  local client=1 downloads=1 site=1 map=1 atsave=0 reinstall=0 a
  for a in "$@"; do
    case $a in
      --no-client) client=0 ;; --no-downloads) downloads=0 ;; --no-site) site=0 ;; --no-map) map=0 ;;
      --at-save) atsave=1 ;; --reinstall) reinstall=1 ;;
      *) die "apply [--no-client] [--no-downloads] [--no-site] [--no-map] [--at-save] [--reinstall]" ;;
    esac
  done
  lock
  local work warn="" cur remote installed prev_release engine_new="" map_new="" stamp from dirty rates orig_branch="" ok=1
  local want_changelog=0 PREFETCHED_WIN_ZIP="" PREFETCHED_WIN_SHA256="" PREFETCHED_WIN_SIZE=""
  stamp=$(date '+%Y%m%d-%H%M%S')
  state_set "status=running" "result=" "time=$(date '+%F %T')"
  say "STEP 1/10 check"
  warn_root_unit
  for tool in git python3 curl systemctl tar sha256sum ldd; do
    command -v "$tool" >/dev/null || finish failed "$tool is missing" 1
  done
  [ -f "$SERVER/config.lua" ] && [ -d "$SERVER/data" ] || finish failed "$SERVER is not a server folder" 1
  [ -r "$ENVFILE" ] || finish failed "cannot read $ENVFILE (CHAOS_ENV)" 1
  dirty=$(g status --porcelain --untracked-files=no 2>&1) || finish failed "$REPO is not a git checkout" 1
  [ -z "$dirty" ] || { say "$dirty" | head -n 10; finish failed "the checkout $REPO has changed files (above): nothing done" 1; }
  if ! g fetch --quiet origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"; then
    why=$(git_why) || why=""
    finish failed "git fetch origin $BRANCH failed${why:+ ($why)}" 1
  fi
  join_shallow || true
  cur=$(g rev-parse HEAD) remote=$(g rev-parse "origin/$BRANCH")
  [ "$(g rev-list --count "origin/$BRANCH..HEAD")" = 0 ] \
    || finish failed "the checkout has commits that are not on origin/$BRANCH: nothing done" 1
  code_new "$cur" "$remote"
  log "code: $(g rev-parse --short HEAD) -> $(g rev-parse --short "origin/$BRANCH") ($(g rev-list --count "HEAD..origin/$BRANCH") commit(s)); deployed: ${DEPLOYED:-none}"
  if [ "$CODE_NEW" = yes ] && [ "$cur" = "$remote" ]; then
    log "the checkout is at origin/$BRANCH, but that commit was never installed: it is new code"
  fi
  work=$(mktemp -d "$WORKBASE/chaos-kit-update.XXXXXX") || finish failed "no work folder in $WORKBASE" 1
  trap 'rm -rf "$work"; rm -f "$CHAOS_KIT_COPY"; drop_stopreq' EXIT
  releases "$work/rel.json" || finish failed "cannot read the releases of $GHREPO: $RELEASES_WHY" 1
  LATEST=$(sed -n 's/^latest=//p' <<< "$REL")
  installed=$(state_get installed_release)
  log "release: installed ${installed:-unknown}, newest winpkg-$LATEST"
  if [ "$CODE_NEW" = no ] && [ "$installed" = "$LATEST" ]; then
    log "the server is up to date"
  fi

  say "STEP 2/10 download"
  if [ -z "$installed" ] || [ "$installed" -lt "$LATEST" ]; then
    fetch_asset "$SERVER_ASSET" "$work/server.tar.gz" || finish failed "the server package of winpkg-$LATEST was refused: nothing changed" 1
    extract_tfs "$work/server.tar.gz" "$work/engine" || finish failed "no engine in the package: nothing changed" 1
    rm -f "$work/server.tar.gz"
    if ldd "$work/engine/tfs" 2>&1 | grep 'not found'; then
      finish failed "the new engine needs libraries this machine lacks (above; apt install them): nothing changed" 1
    fi
    if [ -f "$SERVER/tfs" ] && cmp -s "$work/engine/tfs" "$SERVER/tfs" && diff -rq "$work/engine/lib" "$SERVER/lib" >/dev/null 2>&1; then
      log "the installed engine is already the one of winpkg-$LATEST"
    else
      engine_new="$work/engine"
      log "new engine: sha256 $(sha256sum "$work/engine/tfs" | cut -d' ' -f1)"
    fi
  else
    log "the engine is current (winpkg-$installed)"
  fi

  say "STEP 3/10 map"
  local imap
  imap=$(installed_map)
  if [ "$map" = 0 ]; then
    log "skipped (--no-map)"
  elif ! map_master_version; then
    finish failed "cannot read the map master of $MAP_BRANCH: nothing changed" 1
  elif [ "$MAP_STATE" = none ]; then
    log "no map master ($MAP_BRANCH:world/MAP_MASTER.json): the map stays"
  elif [ "$imap" -ge "$MAP_STATE" ]; then
    log "the map is the map master's version $imap already"
  else
    log "map master: version $MAP_STATE (installed: ${imap/#0/none})"
    map_fetch_files "$work/map/world" || finish failed "could not fetch the map master: nothing changed" 1
    python3 -I "$work/map/map_master.py" verify "$work/map/world" --deep 2>&1 | tail -n 5
    [ "${PIPESTATUS[0]}" = 0 ] || finish failed "the map master was refused (above): nothing changed" 1
    map_new=$MAP_STATE
  fi

  if [ "$reinstall" = 1 ] && [ "$CODE_NEW" = no ] && [ -z "$engine_new" ] && [ -z "$map_new" ]; then
    log "--reinstall: nothing new, the install runs again (a raised client pair installs its items)"
  fi
  if [ "$CODE_NEW" = no ] && [ -z "$engine_new" ] && [ -z "$map_new" ] && [ "$reinstall" = 0 ]; then
    log "no new code, no new engine and no new map: the server is not restarted"
    want_changelog=1
    state_set "installed_release=$LATEST"
    [ -n "$DEPLOYED" ] || state_set "deployed_commit=$remote"
    prev_release=$installed
  else
    say "STEP 4/10 backup"
    [ -x "$REPO/server/tools/backup.sh" ] || finish failed "no $REPO/server/tools/backup.sh: nothing changed" 1
    # the target commit's backup.sh when it has one, so a backup fix works in the update that brings it
    local bscript="$REPO/server/tools/backup.sh"
    if g show "$remote:server/tools/backup.sh" > "$work/backup.sh" 2>/dev/null && [ -s "$work/backup.sh" ]; then
      chmod 700 "$work/backup.sh" && bscript="$work/backup.sh"
    fi
    local save=() bdir pid
    pid=$(head -c 20 "$KIT/run/server.pid" 2>/dev/null | tr -dc 0-9)
    if [ -n "$pid" ] && [ "$(cat "/proc/$pid/comm" 2>/dev/null)" = tfs ]; then
      save=(--save-pid "$pid")
      # the wait for the save ends at the engine's "Saved in steps" line (an older backup.sh waits the fixed 15 s)
      grep -q -- '--save-log' "$bscript" && save+=(--save-log "$SLOG")
    fi
    bdir=${CHAOS_BACKUP_DIR:-$( . "$ENVFILE" 2>/dev/null; echo "${CHAOS_BACKUP_DIR:-/var/backups/chaos}" )}
    ( set -a; . "$ENVFILE"; CHAOS_BACKUP_DIR=$bdir; set +a; PATH="$PATH:$KIT/mariadb/bin"
      "$bscript" "${save[@]}" --server-dir "$SERVER" 2>&1 | tail -n 15; exit "${PIPESTATUS[0]}" ) \
      || finish failed "the backup failed: nothing changed" 1
    local archive
    # shellcheck disable=SC2012 # plain backup names
    archive=$(ls -1t "$bdir"/data/chaos-data-*.tar.gz 2>/dev/null | head -n 1)
    [ -n "$archive" ] || finish failed "no data archive in $bdir/data after the backup: nothing changed" 1
    log "backup: $archive"

    say "STEP 5/10 install"
    local renames
    renames=$(sha256sum 2>/dev/null < "$SERVER/$RENAME_SQL_REL")
    rates="$STATE_DIR/rates-$stamp.json"
    python3 -I "$REPO/server/deploy/chaos_config_rates.py" save "$SERVER/config.lua" "$rates" \
      || finish failed "cannot read the rates of config.lua: nothing changed" 1
    prev_release=$installed
    orig_branch=$(g symbolic-ref -q --short HEAD 2>/dev/null || true)
    g checkout --quiet -B "$BRANCH" "origin/$BRANCH" || finish failed "git checkout $BRANCH failed: nothing changed" 1
    log "checkout at $(g rev-parse --short HEAD) ($BRANCH)"
    ENGINE_BK_REL="" MAP_BK="" STAGED=""
    # the rollback goes back to what was installed, not to where a hand-moved checkout stood
    local prevc=$cur
    if [ -n "$DEPLOYED" ] && g cat-file -e "$DEPLOYED^{commit}" 2>/dev/null; then prevc=$DEPLOYED; fi
    local record_state=(prev_commit="$prevc" prev_release="$installed" data_archive="$archive" engine_backup= target_commit="$remote"
      target_release="$LATEST" map_backup= old_server=)
    if can_stage; then
      STAGED=1
      log "installing on a copy of the server folder: the game keeps running until the copy is ready"
      stage_prepare || stage_abort "could not copy the server folder to $STAGE"
      install_into "$STAGE" || stage_abort "the install failed on the staging copy (above)"
      own_server "$STAGE"
      log "the staging copy is installed; the game is stopped only for the swap"
    else
      if [ "$atsave" = 1 ] && ! wait_save; then
        revert_checkout
        finish failed "the server save did not stop the server within ${SAVE_WAIT}s: nothing installed, the server runs the previous version" 1
      fi
      state_set "${record_state[@]}"
      log "stopping $UNIT (the game saves everyone; players are disconnected)"
      systemctl stop "$UNIT"
      install_into "$SERVER" || ok=0
      [ -n "$ENGINE_BK_REL" ] && state_set "engine_backup=$SERVER/$ENGINE_BK_REL"
      [ -n "$MAP_BK" ] && state_set "map_backup=$MAP_BK"
      if [ "$ok" = 1 ]; then
        sync_sidecars
        want_changelog=1
        own_server
      fi
    fi
    if [ "$ok" = 1 ]; then
      say "STEP 6/10 database"
      if [ -n "$STAGED" ]; then
        if [ "$atsave" = 1 ]; then
          wait_save || stage_abort "the server save did not stop the server within ${SAVE_WAIT}s"
        fi
        [ -d "$OLD" ] && mv "$OLD" "$OLD.gone"
        log "stopping $UNIT (the game saves everyone; players are disconnected)"
        systemctl stop "$UNIT"
        if ! swap_in; then
          [ -d "$OLD.gone" ] && mv "$OLD.gone" "$OLD"
          stage_abort "the swap was refused" restart
        fi
        # recorded only now: a refused swap leaves the state of the update before as it was
        state_set "${record_state[@]}" "old_server=$OLD"
        [ -n "$ENGINE_BK_REL" ] && state_set "engine_backup=$SERVER/$ENGINE_BK_REL"
        [ -n "$MAP_BK" ] && state_set "map_backup=$MAP_BK"
        sync_sidecars
        want_changelog=1
        [ -d "$SERVER/tools" ] && own_server "$SERVER/tools"
      fi
      local need_sql=1
      if [ "$reinstall" = 0 ] && [ -n "$DEPLOYED" ] && g cat-file -e "$DEPLOYED^{commit}" 2>/dev/null \
        && g diff --quiet "$DEPLOYED" "$remote" -- server/sql/ 2>/dev/null \
        && [ "$renames" = "$(sha256sum 2>/dev/null < "$SERVER/$RENAME_SQL_REL")" ]; then
        need_sql=0
      fi
      if [ "$need_sql" = 1 ]; then
        systemctl start "$UNIT" || true
        if wait_db; then
          log "install_all.py --only sql:"
          install_all "$SERVER" --only sql 2>&1 | tail -n 30
          [ "${PIPESTATUS[0]}" = 0 ] || { ok=0; log "FAIL: the sql step failed"; }
        else
          ok=0
        fi
        if [ "$ok" = 1 ]; then
          from=$(log_size)
          log "restart: the engine starts on the new tables"
          systemctl restart "$UNIT" || true
          say "STEP 7/10 verify"
          wait_online "$from" || ok=0
        fi
      else
        log "database: server/sql/ and the spell renames unchanged since $(g rev-parse --short "$DEPLOYED") (skipping --only sql and second restart)"
        from=$(log_size)
        systemctl start "$UNIT" || true
        say "STEP 7/10 verify"
        wait_online "$from" || ok=0
      fi
    fi
    if [ "$ok" = 0 ]; then
      say "STEP 7/10 rollback"
      if restore_server; then
        finish rolled-back "the update failed; the server is back on the previous version and online (the database keeps the new tables)" 2
      fi
      finish failed "the update failed and the rollback did not bring the server up: docs/LAUNCH.md \"Incident runbook\"" 1
    fi
    rm -rf "$OLD.gone"
    state_set "installed_release=$LATEST" "deployed_commit=$remote" "rejected_commit=" "rejected_release=" \
      "installed_at=$(date '+%F %T')"
    [ -n "$map_new" ] && state_set "map_version=$map_new"
    log "server updated: $(g rev-parse --short HEAD), winpkg-$LATEST${map_new:+, map master $map_new}"
  fi

  say "STEP 8/10 client"
  local pub
  pub=$(published_client)
  if [ "$client" = 0 ]; then
    log "skipped (--no-client)"
  elif [ "$pub" -ge "$LATEST" ]; then
    log "the live client update is version $pub: nothing newer"
  elif [ -z "$(asset_info CindersOfChaos-Client-Windows.zip)" ]; then
    log "winpkg-$LATEST has no client package"
  else
    log "publish_client_update.sh winpkg-$LATEST (live: $pub)"
    local win_asset="CindersOfChaos-Client-Windows.zip"
    if fetch_asset "$win_asset" "$work/win-client.zip"; then
      PREFETCHED_WIN_ZIP="$work/win-client.zip"
      PREFETCHED_WIN_SHA256=$FETCH_SHA256
      PREFETCHED_WIN_SIZE=$FETCH_SIZE
      if CHAOS_PREFETCHED_WIN_ZIP="$PREFETCHED_WIN_ZIP" CHAOS_PREFETCHED_WIN_SHA256="$PREFETCHED_WIN_SHA256" \
          "$REPO/server/deploy/publish_client_update.sh" -- "winpkg-$LATEST" 2>&1 | tail -n 25; [ "${PIPESTATUS[0]}" = 0 ]; then
        log "client update $LATEST published"
        want_changelog=1  # its client entries are no longer "next client update"
      else
        warn="$warn client"; log "WARN: the client update was not published (above)"
      fi
    else
      rm -f "$work/win-client.zip"
      warn="$warn client"; log "WARN: could not download $win_asset for the client update (above)"
    fi
  fi
  if [ "$want_changelog" = 1 ]; then
    changelog
    [ -d "$SERVER/data/changelog" ] && own_server "$SERVER/data/changelog"
  fi

  say "STEP 9/10 downloads"
  local have
  have=$(dl_release)
  if [ "$downloads" = 0 ]; then
    log "skipped (--no-downloads)"
  elif [ ! -d "$DL" ]; then
    log "no download folder $DL (CHAOS_DL_DIR): skipped"
  elif [ "$have" -ge "$LATEST" ]; then
    log "the site's downloads are release $have already"
  elif update_downloads; then
    log "downloads: release $LATEST"
  else
    warn="$warn downloads"; log "WARN: the downloads were not replaced (the old files stay)"
  fi

  say "STEP 10/10 site"
  local sitebase
  sitebase=$(state_get site_commit); [ -n "$sitebase" ] && g cat-file -e "$sitebase^{commit}" 2>/dev/null || sitebase=$cur
  if [ "$site" = 0 ]; then
    log "skipped (--no-site)"
  elif g diff --quiet "$sitebase" HEAD -- website/; then
    log "website/ did not change"
  elif [ ! -r "$SITE_ENV" ]; then
    log "website/ changed, but there is no $SITE_ENV (CHAOS_SITE_ENV): run website/install_site.sh by hand"
    warn="$warn site"
  elif "$REPO/website/install_site.sh" "$ENVFILE" "$SITE_ENV" 2>&1 | tail -n 25; [ "${PIPESTATUS[0]}" = 0 ]; then
    log "site installed again"
    state_set "site_commit=$(g rev-parse HEAD)"
  else
    warn="$warn site"; log "WARN: install_site.sh failed (above)"
  fi
  # the Discord bot follows the code (owner 2026-11-06: the bot ran old code after updates); install restarts it
  # only when its files changed
  if [ -f "$SYSD/chaos-discordbot.service" ]; then
    if "$REPO/server/deploy/chaos-ctl.sh" discord-bot install 2>&1 | tail -n 15; [ "${PIPESTATUS[0]}" = 0 ]; then
      log "discord bot: code up to date"
    else
      warn="$warn discord-bot"; log "WARN: discord-bot install failed (above)"
    fi
  fi
  # the beta's explored map follows the installed world (O1254): seconds when nothing changed
  if [ -d "$SITE" ] && [ -f "$SERVER/data/scripts/chaos/revealmap.lua" ]; then
    if CHAOS_SERVER_DIR="$SERVER" CHAOS_SITE_DIR="$SITE" "$REPO/server/deploy/chaos-ctl.sh" revealmap-build 2>&1 | tail -n 15; [ "${PIPESTATUS[0]}" = 0 ]; then
      log "revealed map: up to date"
    else
      warn="$warn revealmap"; log "WARN: revealmap-build failed (above); the players' maps stay as they are"
    fi
  fi
  # the world map of the website follows it too (O1351): seconds when nothing changed, two minutes for a new world or new map art
  if [ -d "$SITE" ] && [ -f "$REPO/server/tools/gen_public_map.py" ]; then
    if CHAOS_SERVER_DIR="$SERVER" CHAOS_SITE_DIR="$SITE" "$REPO/server/deploy/chaos-ctl.sh" worldmap-build 2>&1 | tail -n 15; [ "${PIPESTATUS[0]}" = 0 ]; then
      log "world map of the site: up to date"
    else
      warn="$warn worldmap"; log "WARN: worldmap-build failed (above); the map on the site stays as it is"
    fi
  fi
  # O1305: update prebuilt Rust services (wsbridge-rs, clientservices-rs) to winpkg-$LATEST only if already in use;
  # failures warn and keep the existing binary running without failing the server update
  sync_rust_services "$LATEST"

  # the commit that runs is the deployed one, never just the checkout's HEAD
  local ondep
  ondep=$(state_get deployed_commit)
  ondep=$(g rev-parse --short "$ondep" 2>/dev/null || echo "${ondep:-unknown}")
  if [ "$CODE_NEW" = no ]; then
    ondep="$ondep (no new code: nothing installed"
    [ "$(g rev-parse HEAD)" = "$(state_get deployed_commit)" ] || ondep="$ondep; the checkout at $(g rev-parse --short HEAD) is not what runs"
    ondep="$ondep)"
  fi
  if [ -n "$warn" ]; then
    finish warn "server on $ondep, winpkg-$LATEST; not done:$warn (see above)" 3
  fi
  finish ok "server on $ondep, winpkg-$LATEST${prev_release:+ (was $prev_release)}${map_new:+, map master $map_new}" 0
}

drop_new_downloads() { local n; for n in $CLIENT_ASSETS; do rm -f "$1/.$n.new"; done; }

# the release's client packages into the download folder: all under temp names, checked, then NAME.prev and rename
update_downloads() {
  local real name tmp json="" first=1
  local -A sha=() size=()
  real=$(readlink -f "$DL") || return 1
  # every package is here and checked before the first one is replaced: the page, its checksums and what a rollback
  # brings back are always of one release (O1168)
  for name in $CLIENT_ASSETS; do
    tmp="$real/.$name.new"
    rm -f "$tmp"
    if [ "$name" = "CindersOfChaos-Client-Windows.zip" ] && [ -n "${PREFETCHED_WIN_ZIP:-}" ] \
      && [ -f "$PREFETCHED_WIN_ZIP" ] && [ -n "${PREFETCHED_WIN_SHA256:-}" ]; then
      if mv "$PREFETCHED_WIN_ZIP" "$tmp" 2>/dev/null || { cp -p "$PREFETCHED_WIN_ZIP" "$tmp" && rm -f "$PREFETCHED_WIN_ZIP"; }; then
        sha[$name]=$PREFETCHED_WIN_SHA256 size[$name]=$PREFETCHED_WIN_SIZE
        PREFETCHED_WIN_ZIP=""
        log "reuse $name of winpkg-$LATEST (${size[$name]} bytes, sha256 ${sha[$name]})"
      else
        drop_new_downloads "$real"; return 1
      fi
    else
      if ! fetch_asset "$name" "$tmp"; then drop_new_downloads "$real"; return 1; fi
      sha[$name]=$FETCH_SHA256 size[$name]=$FETCH_SIZE
    fi
    chmod 644 "$tmp"
  done
  for name in $CLIENT_ASSETS; do
    # the old file stays reachable all the time: a hard link as NAME.prev, then the rename replaces NAME at once
    if [ -f "$real/$name" ]; then ln -f "$real/$name" "$real/$name.prev" || cp -p "$real/$name" "$real/$name.prev"; fi
    if [ -f "$real/$name.sha256" ]; then cp -p "$real/$name.sha256" "$real/$name.sha256.prev"; fi
    mv -f "$real/.$name.new" "$real/$name"
    printf '%s  %s\n' "${sha[$name]}" "$name" > "$real/.$name.sha256.new"
    chmod 644 "$real/.$name.sha256.new"
    mv -f "$real/.$name.sha256.new" "$real/$name.sha256"
    [ "$first" = 1 ] || json+=","
    first=0
    json+="\"$name\":{\"size\":${size[$name]},\"sha256\":\"${sha[$name]}\"}"
    log "$name: release $LATEST in place (the old file: $name.prev)"
  done
  [ -f "$real/downloads.json" ] && cp -p "$real/downloads.json" "$real/downloads.json.prev"
  printf '{"release":%d,"tag":"winpkg-%d","updated":"%s","files":{%s}}\n' "$LATEST" "$LATEST" \
    "$(date -u '+%Y-%m-%d %H:%M UTC')" "$json" > "$real/.downloads.json.new"
  chmod 644 "$real/.downloads.json.new"
  mv -f "$real/.downloads.json.new" "$real/downloads.json"
  state_set "dl_release=$LATEST"
  # the same two files on Cloudflare R2 when it is on (O1138); a failure leaves the page on the files just written
  if grep -qx 'CHAOS_R2_ON=yes' "$R2_ENV" 2>/dev/null; then
    if python3 -I "$REPO/server/deploy/r2_downloads.py" --env "$R2_ENV" --dl "$real" push 2>&1 | tail -n 15; [ "${PIPESTATUS[0]}" = 0 ]; then
      log "downloads: on R2 too"
    else
      warn="${warn:-} r2"; log "WARN: R2 did not take the new files (above): the page links to the files of this machine"
    fi
  fi
  return 0
}

# O1305: align in-use Rust services (wsbridge-rs, clientservices-rs) with a winpkg release number (apply or rollback).
# Never fails the server update or rollback: warns and keeps the existing working binary on any error.
sync_rust_services() {
  local target=${1:-} ctl="$REPO/server/deploy/chaos-ctl.sh"
  if [ -z "$target" ] || [ ! -f "$ctl" ]; then return 0; fi
  if [ -f "$SYSD/chaos-wsbridge.service" ] && { systemctl is-active --quiet chaos-wsbridge 2>/dev/null || [ -x "$KIT/bin/wsbridge-rs" ]; }; then
    if CHAOS_ROOT="$KIT" CHAOS_KIT_DIR="$KIT" CHAOS_SERVER_DIR="$SERVER" CHAOS_REPO="$REPO" \
        CHAOS_KIT_STATE="$STATE_DIR" CHAOS_SYSTEMD_DIR="$SYSD" CHAOS_INSTALLED_RELEASE="$target" \
        bash "$ctl" wsbridge rebuild 2>&1 | tail -n 15; [ "${PIPESTATUS[0]}" = 0 ]; then
      log "wsbridge-rs: synced to winpkg-$target"
    else
      warn="${warn:-} wsbridge"
      log "WARN: wsbridge-rs sync to winpkg-$target failed (above); existing binary kept"
    fi
  fi
  if [ -f "$SYSD/chaos-clientservices.service.d/10-rust.conf" ]; then
    if CHAOS_ROOT="$KIT" CHAOS_KIT_DIR="$KIT" CHAOS_SERVER_DIR="$SERVER" CHAOS_REPO="$REPO" \
        CHAOS_KIT_STATE="$STATE_DIR" CHAOS_SYSTEMD_DIR="$SYSD" CHAOS_INSTALLED_RELEASE="$target" \
        bash "$ctl" clientservices-impl rebuild 2>&1 | tail -n 15; [ "${PIPESTATUS[0]}" = 0 ]; then
      log "clientservices-rs: synced to winpkg-$target"
    else
      warn="${warn:-} clientservices-rs"
      log "WARN: clientservices-rs sync to winpkg-$target failed (above); existing binary kept"
    fi
  fi
  return 0
}

# ------------------------------------------------------------------------------------------------ rollback
cmd_rollback() {
  lock
  local prev real name was warn=""
  prev=$(state_get prev_commit)
  was=$(state_get prev_release)
  [ -n "$prev" ] || die "nothing recorded to roll back to ($STATE)"
  state_set "status=running" "result=" "time=$(date '+%F %T')"
  say "STEP 1/2 server"
  log "rollback to $(g rev-parse --short "$prev" 2>/dev/null || echo "$prev"), release $(state_get prev_release)"
  if ! restore_server; then
    finish failed "the rollback did not bring the server up: docs/LAUNCH.md \"Incident runbook\"" 1
  fi
  state_set "prev_commit=" "engine_backup=" "map_backup="
  [ -n "$was" ] && sync_rust_services "$was"
  say "STEP 2/2 downloads"
  real=$(readlink -f "$DL" 2>/dev/null || true)
  if [[ "$was" =~ ^[0-9]+$ ]] && [ "$(dl_release)" -le "$was" ]; then
    # the .prev files are of an earlier update (O1168)
    log "this update did not change the downloads: they stay"
  elif [ -n "$real" ] && [ -f "$real/downloads.json.prev" ]; then
    for name in $CLIENT_ASSETS; do
      [ -f "$real/$name.prev" ] && mv -f "$real/$name.prev" "$real/$name"
      [ -f "$real/$name.sha256.prev" ] && mv -f "$real/$name.sha256.prev" "$real/$name.sha256"
    done
    mv -f "$real/downloads.json.prev" "$real/downloads.json"
    log "downloads back to the previous files"
  else
    log "no previous downloads"
  fi
  finish ok "rolled back; the server is online (the database and the client update were not changed${warn:+; warnings:$warn})" 0
}

# ------------------------------------------------------------------------------------------------ downloads
cmd_downloads() {
  local force=0 a work have
  for a in "$@"; do
    case $a in
      --force) force=1 ;;
      *) die "downloads [--force]" ;;
    esac
  done
  lock
  state_set "status=running" "result=" "time=$(date '+%F %T')"
  say "STEP 1/1 downloads"
  for tool in python3 curl sha256sum; do
    command -v "$tool" >/dev/null || finish failed "$tool is missing" 1
  done
  [ -d "$DL" ] || finish failed "no download folder $DL (CHAOS_DL_DIR)" 1
  work=$(mktemp -d "$WORKBASE/chaos-kit-update.XXXXXX") || finish failed "no work folder in $WORKBASE" 1
  trap 'rm -rf "$work"; rm -f "$CHAOS_KIT_COPY"' EXIT
  releases "$work/rel.json" || finish failed "cannot read the releases of $GHREPO: $RELEASES_WHY" 1
  LATEST=$(sed -n 's/^latest=//p' <<< "$REL")
  have=$(dl_release)
  log "downloads: the site has release $have, newest winpkg-$LATEST"
  if [ "$have" -ge "$LATEST" ] && [ "$force" = 0 ]; then
    finish ok "the site's downloads are release $have already (nothing changed; --force replaces them)" 0
  fi
  update_downloads || finish failed "the downloads were not replaced (the old files stay)" 1
  finish ok "the site's downloads are release $LATEST now" 0
}

case ${1:-} in
  check) shift; [ $# -eq 0 ] || die "check takes no arguments"; cmd_check ;;
  apply) shift; cmd_apply "$@" ;;
  downloads) shift; cmd_downloads "$@" ;;
  rollback) shift; [ $# -eq 0 ] || die "rollback takes no arguments"; cmd_rollback ;;
  -h|--help|'') sed -n '3,/^set -uo/p' "$0" | sed '$d; s/^# \{0,1\}//' ;;
  *) die "unknown command $1 (check, apply, downloads, rollback)" ;;
esac
