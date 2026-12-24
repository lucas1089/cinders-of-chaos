#!/usr/bin/env bash
# CI only. Exercise the real fixture and capture driver without a live database or client.
set -euo pipefail
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
IDENTITIES=chaos LOGIN_PORT=7171 TEMPLE_AT=111,222,7 GUARD_KEY='' RSA_PUBLIC=''
PRIM_NAMES=(One Two Three)
rand_hex() { echo abcdef123456; }
log() { :; }
beside() { echo "$1"; }
new_chars() { PA=primary123 PN=Primary PP=primary456; }
dbq() { if [[ $# == 1 ]]; then cat > "$WORK/$UT_PROFILE.sql"; fi; }
# Load just the two fixture functions, never start the server installer.
source <(sed -n '/^new_newbie() {$/,/^}$/p; /^film_envs() {$/,/^}$/p; /^serve_clients() {$/,/^}$/p' tools/ci/unity_live_check.sh)
RUN_NO=0
UT_PROFILE=1500 serve_clients
export UT_PROFILE=new
serve_clients
for engine in luajit lua5.3; do
  (cd server && "$engine" ../tools/ci/ui_tour_login_test.lua "$WORK/1500.sql" "$WORK/new.sql")
done

mkdir -p "$WORK/modules/test_uitour"
touch "$WORK/modules/test_uitour/uitour.lua"
cat > "$WORK/chaos-client" <<'CLIENT'
#!/usr/bin/env bash
set -eu
[[ "$CHAOS_LIVE_ACCOUNT" == "$CHAOS_LIVE_NEW_ACCOUNT" && "$CHAOS_LIVE_CHARACTER" == "$CHAOS_LIVE_NEW_CHARACTER" ]]
echo "login $CHAOS_LIVE_ACCOUNT $CHAOS_LIVE_PASSWORD"
for view in desktop mobile; do
  size=1280x720
  if [[ "$view" == mobile ]]; then size=960x540; fi
  for name in menu_hero_1 whole_hero_1 menu_favourites_0 search_1 search_2 search_3 ranking_categories game_collectionlog game_questlog; do
    echo "uitour: still $view/$name $size fake"
  done
done
sleep 1  # let the polling driver read all stills before reporting completion
if [[ "$CASE" == no_window ]]; then echo 'uitour: fail window desktop/game_questlog'; fi
if [[ "$CASE" == leak ]]; then echo 'uitour: fail disabled system mobile test'; fi
echo 'uitour: done ok (18 stills, 0 skipped)'
exec sleep 15
CLIENT
cat > "$WORK/ffmpeg" <<'GRAB'
#!/usr/bin/env bash
if [[ "$CASE" == missing && "${!#}" == */mobile/search_2.png ]]; then exit 1; fi
echo fake > "${!#}"
GRAB
chmod +x "$WORK/chaos-client" "$WORK/ffmpeg"
export PATH="$WORK:$PATH" UT_DISPLAY=157 UT_VIEWS=desktop,mobile UT_SECONDS=20
for CASE in full audit leak missing no_window; do
  export CASE UT_ONLY=menu_audit
  if [[ "$CASE" == full || "$CASE" == no_window ]]; then UT_ONLY=''; fi
  if bash tools/ci/ui_tour.sh "$WORK" "$WORK/client-chaos.env" "$WORK/$CASE"; then
    [[ "$CASE" == full || "$CASE" == audit ]]
  else
    [[ "$CASE" == leak || "$CASE" == missing || "$CASE" == no_window ]]
  fi
  grep -Fq 'login <removed> <removed>' "$WORK/$CASE/client-log.txt"
  if grep -Fq abcdef123456 "$WORK/$CASE/client-log.txt"; then exit 1; fi
done
