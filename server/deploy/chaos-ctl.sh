#!/usr/bin/env bash
# Cinders of Chaos: one command for the live server, for the admin app (android/) and for you over ssh.
# The routine: docs/ADMIN_APP.md. Layout assumed: docs/LAUNCH.md (systemd unit chaos-server, /opt/chaos, /etc/chaos/chaos.env).
#
# usage: chaos-ctl.sh COMMAND [args]       (as root, or as a user that may sudo it: it asks sudo -n itself)
#
#   status                      key=value lines: unit, unit_state, service, since, pid, players, load, mem, disk,
#                               backup, errors (error lines since the last server start)
#   start | stop | save         systemctl start / stop (the engine saves first) / SIGUSR1 (save without stopping)
#   restart [SECONDS]           at once, or after a countdown: players are told, then restart (runs in the background)
#   backup                      server/tools/backup.sh with a save first (on the Linux kit without a running engine PID,
#                               dumps without sending any signal; propagates backup.sh exit status, O1335)
#   backup-timer [status | on | off | check-stale]
#                               installs and manages chaos-backup.service/.timer with the kit's real paths (no manual
#                               drop-in), scheduled outside the 05:00-08:10 auto-update window (02,09,15,21:15), and
#                               alerts the owner via Discord DM if the newest DB dump is older than 24 h (at most once
#                               a day, O1335)
#   logs [N]                    the last N (default 60, at most 500) lines of the engine console
#   errors [N] [all]            error lines since the last server start, identical ones counted once ("56x ...");
#                               a Lua error with its next two lines (script, message). One "@run DATE [current]" line
#                               per server start (DATE "unknown" when the log has none), at most N (40) entries per run.
#                               all: every start in the last 20000 log lines; else "@older K" says how many earlier
#                               starts had errors. Only lines after the newest "errors clear" count
#   errors clear                the error list starts empty from now on: a marker line goes into the log (nothing in
#                               the log is deleted; logs and the update log still show everything)
#   players                     online characters: name, level, class name (tab separated)
#   vocations                   id=class name, one per line
#   botcheck-top [N]            bot detection (O722, server/README.md "Bot detection events and scores (O722)"), read-only: the N (20,
#                               1 to 100) highest scores of the last 24 hours, one line per character with the six heuristic
#                               numbers; the table chaos_botdet_scores that botdet.lua fills every hour. Never bans or kicks
#   metrics [--json]            anonymous progress counters (server/README.md "Progress metrics (O253)"), read-only: churn by level
#                               band, the 10 areas and monsters with the most deaths, first session length, median time to
#                               level 10 / 25 / 50 / 100 / 200, and (O437) the return rates per creation day: back on day 1,
#                               days 2-7, days 8-30, any of 1-7 / 1-30. Reads the aggregate table chaos_progress_metrics (no names,
#                               accounts or IPs) through server/tools/progress_metrics.py; text, or one JSON line with --json
#                               ({"ok": false, "error": "no-table" | "database"} and exit 1 when it cannot be read)
#   newplayer-funnel [--days N] [--json] [--pt]
#                               new player funnel (server/README.md "New player funnel and survey (O374)"), read-only: of
#                               the characters whose first login was in the last N days (default 30, 1 to 3650), how many
#                               reached level 10 / 20 / 30 / 50 / 100 and played 1 / 5 / 10 hours; of those with no login
#                               for 7+ days, the level band, played minutes and last system where they stopped. One
#                               grouped query on players / player_storage (no names, accounts or IPs), built and printed by
#                               server/tools/newplayer_report.py; --pt writes the text in Portuguese (the admin apps)
#   survey [--days N] [--json] [--pt] [--texts N]
#                               the in-game survey of level 20 / 50 (chaos_survey), read-only: answered / skipped, the
#                               fun score 1-5, would recommend, the "what confused you" texts newest first (--texts N of
#                               them in the text, default 50); no account id or name is read
#   game-health [--days N] [--kv | --json] [--pt]
#                               the game health panel (server/README.md "Game health panel (O397)"), read-only: characters
#                               online per hour of the last N days (default 7, 1 to 90: mean and peak), deaths per hour,
#                               the most and least used hunts (hunting samples per hunt; every hunt marker of
#                               data/chaos_poi.lua listed), gold in and out, the new player funnel of the last 30 days
#                               (newplayer-funnel). One script of aggregate telemetry SELECTs built by
#                               server/tools/game_health.py; counts of 1 to 4 characters are "<5". --kv: key=value lines
#                               for the admin apps, --json one line, else text (--pt Portuguese)
#   balance-report [--days N | --season ID|current] [--pt] [--json] [--save] [--dm]
#                               the season balance report (server/README.md "Season balance report (O398)"): classes
#                               compared per level band over the last N days (default 30, 1 to 730) or a season (its
#                               dates, the /season start|end overrides winning): minutes per level, deaths per hunting
#                               hour, damage per hour and share, most used spells, and every class outside the thresholds
#                               of server/tools/balance_report_config.json with a suggested change. --save writes
#                               CHAOS_BALANCE_DIR (/var/lib/chaos/balance) NAME.md / NAME.json / latest.md; --dm also puts
#                               it into the Discord bot's outbox (CHAOS_BOT_DATA/outbox: the bot DMs the owner)
#   balance-report last         the newest saved report (latest.md)
#   balance-report auto         (chaos-balance.timer, daily) a season that ended in the last 14 days with no saved report:
#                               save season-ID.md (Portuguese) and DM it
#                               The same run sends the gold alert (O1313) by DM while it is high, at most once a day
#   balance-report timer on|off|status
#                               installs (from the repo) and enables chaos-balance.service / .timer, disables it, or
#                               key=value lines (timer_installed, timer_enabled, timer_active, dir) and "@saved" names
#   season-builds [--pt] [--json] [--notes]
#                               the bottom-up season balance of builds (O873, server/README.md "Build diversity (O873)"):
#                               keystones under 5% of their line in the newest build snapshot with a +10..+20% suggestion,
#                               the most played ones (touched only above +25% in tools/keystone_model.py), attack spells
#                               no named rotation uses, builds per line; --notes adds a patch notes draft. Read-only
#   forge-data [--days N] [--text]
#                               player data for the Forge (O1149, server/README.md "Player data for the Forge (O1149)"): deaths
#                               and hunting time per square of the map, hunts, bosses and spells of the last N days (default 30,
#                               1 to 90) as one line to paste into the Forge; --text a short summary. Sums only. Read-only
#   broadcast TEXT              a message to everyone online     (remote.cmd, server/README.md "Remote admin commands")
#   kick NAME | open | close    kick one character / let players log in / close the server for login
#   catalog ACTOR               the admin panel's catalog (all actions and their parameters) for the admin character ACTOR
#   panel ACTOR ACTION JSON     run one admin panel action as ACTOR (an admin character, online or not); prints the answer line (JSON)
#   reload-files                the config tables that can be reloaded one by one (O312): the names of the
#                               data/scripts/chaos/*_config.lua files of the server folder, one per line (disk only)
#   reload-file ACTOR [CONFIG]  reload ONE config table into the running game, no /reload (server/README.md "Reload one
#                               config table (O312)"): the panel action server.reload_file as ACTOR (group 6, like the system
#                               reload). CONFIG is a bare name like pace_config (a-z, 0-9, _), anything else is refused here
#                               and again in the game; a script file is refused with the way to reload it. No CONFIG: lists
#                               the tables the game can reload now. Prints the panel's answer line (JSON)
#   spectate NAME               the app's live view of a character (server/README.md "Live spectator"): queues "spectate
#                               NAME" (again after 5 s; the engine keeps a watch 20 s and writes remote.spectate every
#                               second), waits up to 8 s for a fresh snapshot of NAME and prints the one JSON line of
#                               server/tools/spectate_render.py (the 15 x 11 view drawn with the client pair as a base64
#                               PNG, name, level, health, mana, position; or ok false and an error). One at a time
#                               (busy: exit 75), at most one view every 0.8 s, the drawing stopped after 25 s
#   cast NAME                   the app's live view in real time (server/README.md "Live spectator", phase 2): queues
#                               "cast NAME" (the engine's cast port, src-patch 0064, mirrors that player), then runs
#                               server/tools/cast_relay.py in the foreground: JSON lines on stdout until stdin closes
#                               (the app's channel), stdout breaks or 30 minutes pass; "caststop" is queued at the end.
#                               One at a time (busy: exit 75). Needs castPort in config.lua (install_all.py step
#                               castport) or CHAOS_CAST_PORT, and the client pair of spectate
#   spectate-pair [status | fetch | fetch-now | log [N]]
#                               the client pair spectate draws with (CHAOS_SPECTATE_PAIR, default CHAOS_ROOT/pair, the same
#                               folder as the site's CHAOS_SPRITE_PAIR): status key=value lines; fetch takes the pair
#                               archive of CHAOS_PAIR_BRANCH (windows-assets: things/things-1098.tar.xz.part*, checked
#                               against SHA256SUMS.parts) in the background (fetch-now: in the foreground), unpacks only
#                               Tibia.dat and Tibia.spr into a new folder and swaps it in; log: the fetch log
#   update TAG now|at-save      chaos_update.sh --ref TAG (--now | --at-save) --yes, in the background (update-log)
#   rollback now|at-save        chaos_update.sh --rollback, in the background
#   update-log [N]              the last N lines of the update log
#   update-check                the Linux kit (CHAOS_KIT_DIR): what an update would bring, key=value lines (commits behind
#                               with their subjects, installed and newest winpkg-N release, client update, downloads, site)
#   update-apply [--no-client] [--no-downloads] [--no-site] [--no-map]
#                               the kit: chaos_kit_update.sh apply in the background (update-log): the branch
#                               CHAOS_UPDATE_BRANCH, the newest release's engine, the newest map master (CHAOS_MAP_BRANCH,
#                               server/README.md "Map master"), install_all.py, restart, checks, rollback on failure; then
#                               the client update, the site's download files and the site itself
#   update-downloads [--force]  the kit: only the site's client downloads (CHAOS_DL_DIR) from the newest release, in the
#                               background (update-log): no restart, no code change (chaos_kit_update.sh downloads).
#                               For a site whose download link still serves an older package than the published client
#                               update; nothing changes when the downloads are the newest release's (--force replaces)
#   update-status               the kit: running, status, result and time of the last update-apply / update-rollback
#   update-rollback             the kit: chaos_kit_update.sh rollback in the background (update-log); --foreground waits for
#                               it (the failsafe's automatic rollback)
#   engine-build [status | start [--client-build N | --new-client] | log [N]]
#                               rebuilds the server engine in GitHub Actions (O436): start dispatches windows-package.yml
#                               on CHAOS_UPDATE_BRANCH through the GitHub API (token of github-token-set) with
#                               client_build = the live client update's min_package (a lower number is refused; the
#                               same number only while client/base-patches, client/overlay/src and launcher are unchanged
#                               since the live client's commit, else client-changed; --new-client uses live+1 and puts it into
#                               clientGuardBuilds of config.lua, old builds stay; --client-build N names another new number)
#                               and allow_dev_key false, refuses while a run is queued or in progress, waits up to 30 s
#                               for the run. status: key=value lines (token yes|no, state none|queued|in_progress|success|
#                               failure|unknown, run_id, run_number, started, finished, elapsed_s, commit, step, jobs_done,
#                               failed_job, failed_step, release_tag, release_ready, installed_release, release_newer,
#                               client_build, url); release_newer=yes means update-apply installs a newer engine.
#                               client_next (live build + 1) and client_changed yes|no|unknown (not while a build runs) log: the
#                               jobs and failed steps of the run, then the start history. The game keeps running.
#   github-token-set            the one GitHub token of the VPS (O530: the repository is private; a fine-grained token of
#                               this repository only: Contents read, Metadata read, Actions read and write) on stdin, one
#                               line, empty removes it: checked against GitHub (Contents refused = not saved), kept in
#                               CHAOS_GITHUB_TOKEN_FILE (/etc/chaos/github.token, mode 600; CHAOS_ENGINE_TOKEN_FILE and an
#                               old /etc/chaos/engine-build.token are still honoured), never printed, never on a command
#                               line. git fetch, the releases API and the asset downloads of the update scripts use it
#                               (server/deploy/chaos_github.sh)
#   github-token-status         key=value lines: token yes|no, file, repo, private yes|no|unknown (asked without the
#                               token), contents ok|refused|no-access|unknown|none, actions (same), ready yes|no, error
#                               (private-repo: no token saved ...; token-refused; no-access)
#   engine-build-token-set      the same command under its name of before O530 (it checks Actions instead of Contents)
#   pair-key-install N [FILE] [--replace]
#                               the key of client sprite pair N (O827, server/README.md "Sprite key on the server (O827)"):
#                               64 hex digits on stdin (one line) or the uploaded key file FILE (64 hex digits or 32 raw
#                               bytes; the file is left where it is, delete it after), written to CHAOS_PAIR_KEY_DIR/N
#                               (/etc/chaos/pair_keys, mode 600, the config.lua pairKeyDir) in one step; prints only the
#                               fingerprint (16 hex digits, the same as client/tools/encrypt_pair.py fingerprint). A
#                               different key already there is kept unless --replace (players of that pair would need a
#                               new client). The login server reads it at the next login, no restart
#   pair-key-status             key=value lines: dir, count, then pair=N fingerprint=F mode=M per key file; never a key
#   hardening-status [FILE]     key=value lines (O828, server/README.md "Raising the cost of a memory dump (O828)"): what
#                               the published client build says about its protections (FILE, default
#                               CHAOS_SITE_DIR/updates/live/hardening.json, written by publish_client_update.sh from the
#                               package's chaos_hardening.json): client_build, release_id (the pair watermark), pair_key,
#                               pair_watermark, key_masked, anti_debug, process_lock, obfuscate, play_integrity on|off;
#                               then the server's Play Integrity switch (playintegrity_config.lua enabled, mode,
#                               verifier set yes|no) and whether the Google key file is there (never its content);
#                               protected_* (O1142): the logins of clients with the runtime protection in the guard log of
#                               the last 14 days: logins, characters, days, builds, verdicts, lock steps that failed; no name
#   admin-desktop-releases      the JSON list of the admin-desktop-v* releases of the repository (tag_name, draft, assets
#                               with name and size) for the desktop admin app's self-update (O530: the app has no token)
#   admin-desktop-asset-url TAG NAME
#                               the short-lived signed https address of one cinders-admin file of that release (the app
#                               downloads it with curl and checks the signature itself)
#   auto-update [status | on | off | time HH:MM|game | run-prep | run-save [--now] | log [N]]
#                               one automatic update a day at the server save (O767, the Linux kit; server/README.md
#                               "Automatic daily update (O767)"). on installs chaos-autoupdate-prep.service / .timer and
#                               chaos-autoupdate.service / .timer from the repo (times from the save time) and enables
#                               them; off disables them (default off). time sets the save time the timers follow (game:
#                               the serversave.lua time of globalevents.xml again). The prep (3 h before the save, at most
#                               once a day, the CI of the branch head green): engine-build start (--new-client when the
#                               client program or the Android inputs changed) when the Windows package inputs or the pair
#                               changed since the newest winpkg-N release; android-client.yml (client_build = the new
#                               number, publish_release, server_host = config.lua ip, site_url = CHAOS_SITE_URL) with a new
#                               number; admin-app.yml when android/ changed since the newest adminapp-N. The save run (45
#                               min before the save): when anything is new (code, engine release, map, client update,
#                               downloads, a pair raised since the last install, an APK of the live build) and the CI of
#                               the head is green, chaos_kit_update.sh apply --at-save (the daily save is the restart;
#                               the newest finished release, the previous one when today's build is not done), then
#                               client-pair set to the pair of the published client update when higher (its items at the
#                               next save, --reinstall) and publish-apk of the APK whose build is the live client's. A
#                               failure is rolled back by the kit update; the unit is started when it is down; the owner
#                               gets a DM (Discord bot outbox). run-prep / run-save start a run in the background
#                               (run-save waits for the next save; --now restarts at once, as update-apply); status:
#                               key=value lines (installed, enabled, save_time, game_save_time, prep_at, save_run_at,
#                               next_prep, next_save, running, prep_*, save_*, applied_*, client_pair, stop_request);
#                               log: the run history. State: CHAOS_AUTOUPDATE_STATE /var/lib/chaos/autoupdate
#   xp-rate [show | set N | reset] [restart]
#                               the XP multiplier of config.lua (experienceStages = the release's stages x N, N 1..100);
#                               set / reset keep a backup and apply at the next restart, or at once with "restart".
#                               update-apply keeps it.
#   client-pair [show | set N] the client sprite pair the SHIPPED client is on (config.lua chaosClientPair, server/README.md
#                               "Client pair guard"): install_all.py installs the items of a newer pair (pickups: 55; fist
#                               weapons and the weapons above level 800: 56) only once this is N or more. set N after the
#                               client update with pair N is published, then update-apply (or install_all.py) installs them;
#                               a lower N is refused. Applies at the next install, no restart. show prints chaosClientPair=N|missing
#   widespellids-status        the 16-bit spell ids switch of config.lua (chaosWideSpellIds, engine src-patch 0079,
#                               server/README.md "Wide spell ids"): prints chaosWideSpellIds=true|false|missing
#   widespellids-on [restart] | widespellids-off [restart]
#                               set it (server/tools/patch_wide_spell_ids.py --on / --off). The new spells of every class
#                               (O982, ids 256-444) are cast only with it on; turn it on once the engine with 0079 and the
#                               client that asks for it are live. Applies at the next restart, or at once with "restart".
#                               Waits for a running update (the update would refuse its swap, O486).
#   beta-mode [status | on | off] [restart]
#                               beta test mode (server/README.md "Beta test mode"): the `enabled = ...` line of
#                               SERVER/data/scripts/chaos/beta_mode_config.lua (sed --follow-symlinks, backup .before-beta,
#                               checked afterwards). It lifts the weekly / daily gameplay limits (raid and guild boss
#                               lockouts, kill tasks, Candlemarks and faction weekly offers, honor and community caps,
#                               the dungeon cooldown); the store's weekly limits (real money) stay. Read at the start of the
#                               scripts: applies at the next restart, or at once with "restart"; "/reload scripts" as a god
#                               also works. update-apply keeps the switch. status prints beta_mode=on|off
#   clientservices-impl [status | rust | python]
#                               which program serves the login-screen services (chaos-clientservices, port 8090;
#                               server/README.md "Rust services (O153)"). python (default): server/tools/clientservices.py.
#                               rust: builds server/services/clientservices-rs with cargo (--locked, a temporary target
#                               folder) into CHAOS_ROOT/bin/clientservices-rs, adds the systemd drop-in 10-rust.conf and
#                               restarts the unit; a failed build changes nothing, a unit that does not stay up is put
#                               back on python. python: removes the drop-in and restarts. update-apply / chaos_update.sh
#                               rebuild the binary while the switch is on. status prints clientservices_impl=rust|python,
#                               binary=present|missing, unit=ACTIVE
#   wsbridge [status | start | stop | build]
#                               the WebSocket bridge of the Cloudflare tunnel (O826, server/README.md "Cloudflare
#                               WebSocket tunnel (O826)"): build compiles server/services/wsbridge-rs into
#                               CHAOS_ROOT/bin/wsbridge-rs (cargo, --locked); start builds it when missing, installs
#                               chaos-wsbridge.service, adds 127.0.0.2 (its source) to proxyProtocolTrusted of config.lua
#                               (backup .before-wsbridge; applies at the next game restart), starts it and checks
#                               http://127.0.0.1:8099/healthz; stop disables it. status prints wsbridge=, binary=,
#                               health=, proxy_trusted=yes|no
#   cf-tunnel-setup HOSTNAME    the tunnel token on stdin (one line, eyJ...; an empty line keeps the saved one): installs
#                               cloudflared from Cloudflare's package repository when missing, writes the token to
#                               CHAOS_CF_ENV (/etc/chaos/cloudflared.env, mode 600, TUNNEL_TOKEN=; never on a command
#                               line or in any output), keeps HOSTNAME in CHAOS_CF_STATE, runs wsbridge start, installs
#                               and starts chaos-cloudflared.service. In Cloudflare the tunnel's Public Hostname
#                               HOSTNAME points at http://127.0.0.1:8099
#   cf-tunnel-status            cloudflared=, token=saved|missing, host=, cf_tunnel=, wsbridge=, health=, proxy_trusted=,
#                               firewall=open|gateways|tunnel-only, edge=ok (https://HOST/login answers the bridge's 426)
#   cf-tunnel-firewall [status | on]
#                               on: with no backend firewall yet (firewall=open), runs
#                               firewall/setup_backend_firewall.sh none: 7171 / 7172 closed to the internet (loopback, so
#                               the tunnel, always passes), SSH open to everyone rate limited (the admin app), the
#                               website ports CHAOS_CF_WEB_PORTS (80,443) and 8090 open; with a firewall already there
#                               (gateways) nothing changes: the game ports already take only the gateways and loopback
#   site-cloudflare [status | on | off]
#                               the website behind Cloudflare's proxy (O1137). on: tools/linux/harden_vps.sh
#                               --site-cloudflare on: Apache takes the visitor's address from CF-Connecting-IP, from
#                               Cloudflare's published ranges only, so the login limits count per visitor; safe before
#                               the orange cloud is on, again = fetch the ranges again; off undoes it. status: web=apache|
#                               nginx|none, setting=on|off, ranges=, host= (CHAOS_SITE_URL), proxied=yes|no|no answer
#   r2-set ACCOUNT BUCKET ADDRESS
#                               the site's two client packages on Cloudflare R2 (O1138, r2_downloads.py): the Access Key
#                               ID and the Secret Access Key on stdin (two lines, or one with a space; empty keeps the
#                               saved ones), tried on the bucket, then into CHAOS_R2_ENV (/etc/chaos/r2.env, mode 600)
#   r2-status                   r2=on|off, bucket=, address=, access=ok|why, release=, links=N/2
#   r2-push                     sends the packages of the download folder, checks them at the public address, then the
#                               downloads page links there; on from then: every update sends the new release
#   r2-off                      the page links to the files of this machine again (they always stay there)
#   r2-game-push                the big files of the published client update (launcher and in-game updater, O1139) to
#                               the same bucket; the site then sends a request for one of them on to R2. On from then:
#                               every publish sends the new version. r2-status: game=, game_version=, game_files=N/M
#   r2-game-off                 the site sends those files itself again
#   backups                     the newest database dumps and data archives (date, size, path)
#   site-install                website/install_site.sh CHAOS_ENV CHAOS_SITE_ENV in the background (site-log)
#   areas-publish [--pictures] [--rotate]
#                               the map inbox (docs/MAP_GUIDE.md "Map inbox"): builds the editor files (.otbm, spawn xml,
#                               manifest) of every pending and approved entry of server/tools/areaplan/inbox/ with
#                               server/tools/area_inbox.py into CHAOS_DL_DIR/areas-TOKEN/ (list.txt and one folder per
#                               area) and prints url=... for the Windows fetch-areas.bat. TOKEN is 32 random hex digits
#                               kept in CHAOS_AREAS_STATE (mode 600): the folder is only reachable by that address (the
#                               site has no login for static files; map pieces hold no secret). --pictures adds the
#                               previews (needs numpy, Pillow and the sprite pair). --rotate makes a new TOKEN and
#                               deletes the old folder. The repo (CHAOS_REPO) must hold the entries: update-apply first
#   site-log [N]                the last N lines of the site install log
#   health                      key=value lines: the unit, the engine, the database, the web server units, disk,
#                               memory and what "cleanup" would remove
#   cleanup [--yes]             lists (or with --yes removes) leftovers: old work folders of updates and publishes in
#                               CHAOS_WORK_DIR (a day old), srvNN folders there, engine backups tfs.antes-* beyond the
#                               newest 2, config.lua.before-* beyond the newest 5
#   timezone                    the machine's clock zone against the one the game needs (O439, server/README.md "Timezone guard
#                               (O439)"): key=value lines zone, local_time, utc_offset, expected_zone, expected_offset,
#                               result=OK|WRONG and detail; exit 1 when WRONG. The game reads LOCAL time (Founder Pack, Season 1,
#                               creator launch bonus, weekend ritual, 06:00 save): America/Sao_Paulo (UTC-3), or CHAOS_TIMEZONE of
#                               the env file. The zone is read three ways (timedatectl, /etc/timezone, the /etc/localtime link)
#                               and the UTC offset now must match too (server/tools/chaos_timezone.py)
#   timezone set                timedatectl set-timezone to the expected zone (root), then the same lines, restart_needed=yes and
#                               a note: the running game server keeps the old zone until it restarts. Never restarts by itself
#   failsafe-status             the failsafe of the watchdog (O830, server/README.md "Failsafe (O830)"), read-only: key=value
#                               lines of server/tools/chaos_failsafe.py: the switches (db, companions, crashLoop, autoRollback,
#                               boot, disk), crashes in the window, a recent update, the last automatic rollback, the database
#                               unit and its last SELECT 1, held_for_db, the companion units, free disk, the watchdog timer,
#                               the last run and boot check, action_1..10 (newest first); on the Linux kit kit=DIR (its crash
#                               lines count) and kit_paths=installed|missing (missing: failsafe-install)
#   failsafe-set KEY VALUE      one line of CHAOS_FAILSAFE_CONF (/etc/chaos/failsafe.conf): autoRollback on|off (on by
#                               default), db / companions / crashLoop / boot / disk on|off, crashLoopCount 2-50,
#                               crashLoopMinutes 5-240, diskMinFreeMB 100-1000000. The watchdog reads it at its next run
#   failsafe-install            the watchdog unit and timer from the repo (only when they differ), on the Linux kit the drop-in
#                               chaos-watchdog.service.d/chaos-kit.conf (the kit's folders, env file and update state), the
#                               database drop-in chaos-db-failsafe.conf (Restart=on-failure, RestartSec=5) for mariadb / mysql
#                               when installed,
#                               daemon-reload when something changed, chaos-watchdog.timer enabled and started. Idempotent;
#                               restarts nothing. Lines installed=, database_units=, changed=yes|no, watchdog_timer=
#   house-fix [--write]         the house fixer (O742, O758; server/README.md "House fixer (O742)") on the world map of the
#                               server folder: server/tools/fix_houses.py of the repo. No flag: the dry run, the plan (the
#                               tile flag fixes PZ_ADD / PVP_CLEAR, the findings for a human), nothing written, the server
#                               keeps running. --write: stops the server (it saves), copies the map to
#                               <map>.house-fix-YYYYmmdd-HHMMSS, runs fix_houses.py --write (through map_write_guard.py:
#                               only the planned tiles may differ), gives the new map the old owner and mode, starts the
#                               server again whatever the fixer said, and prints the result. key=value lines first:
#                               house_fix=dry-run|written|nothing|refused, map=, backup= (--write), server=started|start-failed
#                               (--write); then the fixer's own lines. Exit 1 when the fixer refused (the map is unchanged) or
#                               the server did not start again
#   launch-wipe [--write]       the launch wipe of docs/LAUNCH.md section 7 (server/deploy/launch_wipe.py of the repo, its
#                               table policy launch_wipe_tables.json): every character and its progress go, the accounts
#                               stay (premium and coins to 0, payments, bans and links kept). No flag: the dry run, nothing
#                               written. --write: a backup (backup), the server stopped, the wipe with that dump as its
#                               backup, then the server started again when it ran (a world just installed stays stopped).
#                               key=value lines: launch_wipe=dry-run|done|failed, backup=FILE, server=started|left-stopped|
#                               start-failed; then the tool's lines. Exit 1 when the wipe refuses or a check fails
#   house-store-check [--rescue [--write]]
#                               the house item store check (O953, server/README.md "House item store check (O953)"):
#                               server/tools/house_store_check.py of the repo on the server folder and the database of the
#                               env file. No flag: the rows of tile_store whose house or house tile the installed map no
#                               longer has (HOUSE_GONE, TILE_GONE, OTHER_HOUSE, UNREADABLE) with house, owner and item
#                               counts; read only, the server keeps running. --rescue: the plan of moving those items to
#                               the owner's mailbox, nothing written. --rescue --write: stops the server when it runs, moves
#                               them in one transaction (each row deleted only together with its items placed), starts the
#                               server again when it was running. key=value lines first: house_store=clean|orphans|
#                               rescue-plan|rescued|refused, rows=, orphans=, orphan_items=, owners=, rescue_rows= (--rescue),
#                               server=started|start-failed|left-stopped (--write); then one ORPHAN line per row. Exit 1 only
#                               on a refusal or a failed start. Run it after a new map is in place and before the first start
#   world-status                the generated world of the server folder (O963, server/README.md "Installing a generated
#                               world (new map phase 1) (O963)"), read only: world= (empty: no world installed), map=
#                               (config.lua mapName), worlds_dir= (CHAOS_WORLDS_DIR, default CHAOS_ROOT/worlds), then one
#                               available=NAME line per folder of it that holds a world manifest (NAME.json)
#   world-fetch NAME            a generated world from GitHub (owner 2026-12-17 "já pode colocar ele no live"): the asset
#                               NAME.tar.gz of the release world-NAME of CHAOS_RELEASE_REPO through chaos_github.sh, at most
#                               2 GB, unpacked into CHAOS_WORLDS_DIR/NAME (regular files only, no path out of the folder; a
#                               folder already there is replaced only after the new one unpacked). key=value lines:
#                               world_fetch=fetched|refused, world=, files=, bytes=, commit=, otbm_sha256=, tar_sha256=,
#                               then why= on a refusal (O1292). Then world-install
#   world-install NAME [--write]
#                               a world of world_gen.py in place of the base map: server/tools/install_world.py of the repo.
#                               NAME is a folder of CHAOS_WORLDS_DIR (letters, digits, . _ -) or an absolute path. No flag:
#                               the dry run, every check (manifest, map scan, header names, instance grids, map tile and
#                               house audits), nothing written, the server keeps running. --write: stops the server when it
#                               runs, copies the world (backups in SERVER/world-backups/), sets config.lua mapName, turns off
#                               the base global events and raids that name base map positions (server/tools/patch_world_base_scripts.py
#                               --off, and patch_base_spawns.py --registry-only, as install_all.py step worldscripts; also
#                               when the world was installed already) and leaves the server stopped: run house-store-check
#                               and the launch wipe first, then start. key=value lines first: world_install=dry-run|installed|
#                               nothing|refused, world=, world_scripts=dry-run|off|failed (not after a refusal), server=
#                               stopped|left-stopped (--write); then the tools' lines. Exit 1 on a refusal or a failed step
#   world-revert [--write]      config.lua mapName back to the map before the world (the marker's previous_map); the world's
#                               files stay; the base global events and raids come back (patch_world_base_scripts.py --on). No flag:
#                               the dry run. --write: stops the server when it runs, reverts, starts it again when it was
#                               running. key=value lines first: world_revert=dry-run|reverted|refused, world_scripts=dry-run|
#                               on|failed, server=started|start-failed|left-stopped (--write); then the tools' lines
#   realmwar-swap [--write]     the weekly Frontier swap of the Realm War (O864; server/README.md "Realm War (O864)"):
#                               server/tools/install_realm_frontier.py of the repo with --swap on SERVER/data. Refused
#                               (realmwar_swap=off, exit 1) unless SERVER/data/scripts/chaos/realmwar_config.lua says
#                               enabled = true. No flag: the dry run, the zones whose owner changed, nothing written.
#                               --write: when a zone has to change, stops the server (it saves), copies the map to
#                               <map>.realmwar-swap-YYYYmmdd-HHMMSS, runs the tool with --swap --write (map_write_guard.py:
#                               only the zone tiles may differ), gives the map the old owner and mode and starts the server
#                               again; with nothing to swap the server keeps running. key=value lines first:
#                               realmwar_swap=off|skipped|dry-run|written|nothing|refused, zones= (zones to swap), map=,
#                               backup= and server=started|start-failed (--write after a stop); then the tool's own lines
#   spawn-data [--write]        the spawn data of the map that is really loaded (O765, server/README.md "Spawn data from the
#                               loaded map (O765)"): the bounty pool (server/tools/gen_bounty_pool.py) and the bestiary spawns
#                               (gen_bestiary_spawns.py) of the repo, made from SERVER/data; then the map markers (gen_poi.py).
#                               The step the docs ask after a map or spawn change. No flag: the dry run (made in a temp
#                               folder, compared with the installed copies, nothing written). --write: the installed copies
#                               of data/scripts/chaos replaced (the old one kept as FILE.before-spawn-data), gen_poi.py run.
#                               key=value lines: bounty_pool / bestiary_spawns =same|changed|new, NAME_repo_copy=same|differs
#                               (update-apply copies the repo copy back), NAME_lines, poi= (--write), spawn_data=dry-run|
#                               nothing|written|failed, restart_needed=yes|no (--write; the scripts read them at a start)
#   launch-check [--beta] [--json] [--max-players N] [--launch "YYYY-MM-DD HH:MM"]
#                               the launch list against the INSTALLED server (O440, server/README.md "Launch check (O440)"),
#                               read-only: one line per check, OK, WARN or FAIL, a name and one sentence, then a summary line;
#                               exit 1 when any is FAIL. beta_config and beta_mode switches off, no beta coins cron, payments
#                               (no mock, a live provider), no zz_* / ztest* file, timezone, maxPlayers (--max-players N makes a
#                               different value FAIL), the launch date itself (launch_config.lua, O463: "open" is a WARN that says
#                               no launch date is set; --launch overrides it), the dates of Season 1, the PvP season, the Founder
#                               Pack and the creator bonus against it (open: they wait, OK), client guard key and mode (presence
#                               only, the key is never printed), the launch patch notes (skipped while open), counts of players /
#                               accounts / coins in the database,
#                               the newest backup, its copy off this machine, the checkout. --json: one JSON line. Changes nothing
#                               (server/deploy/launch_check.py)
#   gm-logs [N] [PLAYER]        staff logs: "@staff" (names with a log), "@files" (SERVER/data/logs), "@commands PLAYER"
#                               (the newest N lines of the base server's "<PLAYER> commands.log", newest first) and
#                               "@panel" (the newest N rows of the admin panel's audit table chaos_admin_log, all staff
#                               or PLAYER's)
#   account-create NAME         a game account; the password is read from stdin (one line, 6-64 characters), stored
#                               as a PBKDF2 hash (never on a command line or in a log)
#   account-password NAME       a new password for an account, read from stdin the same way
#   gm-set NAME GROUP           staff rights: the character's group (1 player, 2 tutor, 3 senior tutor, 4 gamemaster,
#                               5 community manager, 6 god) and its account's type to the same number. The character must
#                               be offline (the server writes the group back when it saves); it holds at the next login.
#   publish-update TAG [--version N] [--min-package N]
#                               publish_client_update.sh TAG in the background (publish-log): the release's client zip
#                               becomes the signed client update on the site (docs/LAUNCH.md "Publishing a client
#                               update"). Release tags only, never a local file.
#   publish-apk APKTAG [--min-version-code N] | --remove | --min-version-code N
#                               the Android app update (O313 step 8) in the background (publish-log): the release APKTAG
#                               (android-31) of android-client.yml becomes the manifest's "android_apk" entry, same
#                               version and game files, signed again; --remove drops it; alone, --min-version-code only
#                               changes the number below which a phone cannot play (docs/ANDROID_CLIENT.md section 4).
#   publish-unity TAG [--version N]
#                               the Unity client channel (O433 phase 16) in the background (publish-log):
#                               publish_client_update.sh --unity TAG signs the Unity player zip of that release
#                               (CindersOfChaos-Unity-Windows.zip, the artifact of the workflow unity-prototype.yml attached to
#                               a release by hand) as updates/unity. The launcher then offers "Unity client (beta)". The
#                               main client's update is not touched. Release tags only (docs/LAUNCH.md).
#   publish-log [N]             the last N lines of the publish log
#   install-admin [--full] KEYFILE|-
#                               creates the user "chaosadmin" and adds that ssh public key (a file, or - for stdin; keys
#                               already there stay: one per device) and the
#                               right to run this script as root; --full also gives it passwordless sudo for everything
#   testers start [N] [MINUTES] [--restart SECONDS] [--keystones] [--checks] [--closed] [--journey [--level L]] [--guided] [--counted]
#                               tester bots (server/README.md "Tester bots"): N characters "Tester Xxx" (default 100, at
#                               most 150) play for MINUTES (default 60, at most 1440), then stop by themselves. Copies the
#                               TEST ONLY helper into data/scripts; it loads at a server start, so without one since the
#                               copy the start is refused unless --restart SECONDS (restart with that countdown; the bots
#                               start 30 s after it). Never with clientGuardAllowDevKey = true; the client key comes only
#                               from CHAOS_TESTER_KEY (/etc/chaos/tester-client-key, root only, 0600). --keystones: every bot
#                               first tests the passive tree keystones and masteries of its class (O249: allocates them as
#                               a player does, checks the effect shows, says "not observable" where a client cannot see it,
#                               resets the tree; the per-node result is a section of testers report)
#                               --checks: every bot then runs the system checks of its class once (O110: summons and pets,
#                               party, rift, waystone atlas, reward and cursed chest, Auto setup list; a failure is a BUG
#                               line in testers report)
#                               --closed: closed test mode (needs `testers closed on` first): two tester guilds are made, the bots
#                               run the closed checks (arena, battleground, the Marches, guild war, market, bazaar lock, the raid) among
#                               themselves; the guilds, wars, tester market book and arena records go when the run ends
#                               --journey [--level L]: the levelling journey on foot (O654, server/README.md "The levelling journey on foot
#                               (O654)"): the bots begin in the temple of Cinderhold at level L (default 8; fresh characters: the setup
#                               of the last run must be cleaned up first) and level like a person: walk to the temple teleport, the hall's
#                               stairs and the hunt of their level, hunt, move on, town portal back, sell, buy and open the depot on a trip,
#                               die and go on. testers report: minutes per level against the model, every helper teleport counted. A run of
#                               its own: not with --keystones, --checks or --closed
#                               --guided: the guided run (O820, server/README.md "Guided tester run (O820)"): 4 bots (N when given)
#                               walk one checklist of every system, split by area, row after row: OK / FAIL / SKIP per row in testers
#                               report ("Guided run (O820)"), a failed row tried once more; with closed test mode on the closed rows run
#                               too (--closed is added), else they are SKIP "closed mode off". Not with --journey, --keystones or --checks
#                               --counted: the testers count as players for the run (O797, `testers counted`): the switch ends at the
#                               run's end plus 15 minutes (MINUTES at most 720, the switch lasts at most 12 h), and the run's stop
#                               (by itself or testers stop) turns it off
#   testers closed on|off|status  closed test mode (O582, server/README.md "Closed test mode"): the switch file data/chaos_testers_closed
#                               ("on" or "off"; off, or no file, is the default). On: the bots may play PvP, arena, battleground,
#                               guild, guild war, market, the bazaar lock and the raid, only among themselves; a player is never matched, attacked,
#                               traded with or shown a tester order, on or off. The server reads the file within 5 seconds, no restart
#   testers counted on [HOURS]|off|status
#                               testers count as players (O797, server/README.md "Tester bots"): a timed switch, off by default. on
#                               writes data/chaos_testers_counted = the Unix time it ends, HOURS from now (default 4, 1 to 12); off
#                               removes it; status prints counted=on|off, counted_until, counted_left_min and a line in pt-BR. While on,
#                               the engine (src-patch 0097) counts the testers online like players: status protocol, online list,
#                               players_online (website, status, online, the admin app), the client's players online. Never the players
#                               record, the waiting list, metrics, retention or the season ladders. It ends by itself; read within 5 s
#   testers stop                ends the bots (they log out) and removes the helper from data/scripts
#   testers status              key=value lines: running, pid, started, bots, minutes, online (bots in game now),
#                               online_peak, logins, deaths, online_server (the helper's last console count), helper,
#                               helper_loaded
#   testers report              the bug report of the last run (server log since the run started, what the bots saw)
#   testers log [N]             the last N lines (default 200, at most 5000) of the newest run's activity log: every action
#                               of every tester, its outcome and every error, one line each ($TSTATE/runs/run-*.log;
#                               the run also writes its report next to it, run-*-report.txt; the 20 newest runs are kept)
#   testers cleanup [--yes]     lists (or with --yes deletes) the tester accounts, characters and every row of them;
#                               stops the bots first and waits 2 minutes after a stop (a character in a fight stays in game)
#   journey start [N] [MINUTES] [--level L]
#                               journey bots (O542, server/README.md "Journey bots (O542)"): N fresh level 1 characters
#                               "Tester Xxx" (default 3: Warrior, Ranger, Mystic; at most 10) play like a player for MINUTES
#                               (default 180, at most 1440) or until level L (default 25): they walk (no teleport, no staff
#                               command, no helper file), pick hunts by level, fight, loot, sell and buy at NPCs, explore, talk
#                               to NPCs, open game systems. TESTER rules enforced by the server (marker storage + name, src-patch
#                               0059, testers.lua): never counted online, no combat, trade, party, market or mail with a player.
#                               Needs the client key file (CHAOS_TESTER_KEY) and the bot program (CHAOS_JOURNEY_DLL, built from the
#                               repo with dotnet when missing). No server restart.
#   journey stop                ends the bots (they log out and write their numbers)
#   journey status              key=value lines: running, pids, bots, then one line per bot (name, class, level, minutes,
#                               kills, deaths, stuck): read from the numbers each bot writes every minute
#   journey report              the report: minutes per level against server/tools/progression_model.lua, deaths, stuck
#                               positions, kills / xp / gold per hour, the coverage table of systems, opcodes, towns, areas
#   journey cleanup [--yes]     lists (or with --yes deletes) the journey accounts, characters and every row of them
#   botmap-build [--levels N] [--floors A,B] [--rotate] [--dry-run]
#                               the staff's live bot map (O727, server/README.md "Bot live map (O727)"): draws the installed world
#                               map, floor by floor, from the HD minimap swatches into a tile pyramid under the site, in a folder
#                               named botmap-TOKEN (32 random hex digits kept in CHAOS_BOTMAP_STATE/token, mode 600; the world map
#                               is not a public file), and writes the pointer data/chaos_botmap.json the staff page reads (the
#                               folder, the geometry, the towns). A map change needs a new build; the tiles stay until then. Needs
#                               python3 with numpy and Pillow (areas-publish --pictures has the same need). --rotate makes a new
#                               token and deletes the old folder. --dry-run counts the tiles and the megabytes, writes nothing
#   botmap-status               key=value lines: bots (entries in data/chaos_botlive, live and stale), stale, map (yes|no), built,
#                               floors, size_mb, folder, page (the staff page's address from CHAOS_SITE_URL; the admin app opens it).
#                               Read only
#   revealmap-build [--force]   the whole map explored in the beta (O1254, server/README.md "Map revealed in the beta (O1254)"): makes
#                               the installed world into one explored minimap file, CHAOS_SITE_DIR/revealmap/<hash>.otmm, and
#                               writes data/chaos_revealmap.json, which the running server reads within a minute (no restart). The
#                               same world makes nothing again (--force does). With beta_config.lua `enabled` or `revealMap` off it
#                               deletes both instead. chaos_update.sh, the update of the Linux kit and world-install / world-revert
#                               run it by themselves. First line revealmap=built|current|off; needs python3 with numpy
#   revealmap-status            key=value lines: switch (on|off, beta_config.lua), file (yes|no), name, size_mb, tiles, built. Read only
#   minievent-status            the scheduled mini-events (O829) as key=value lines from data/chaos_minievents.json (the server
#                               writes it every minute): file, fresh (written in the last 3 minutes), age_s, enabled, now, running
#                               (kind or none; then name, phase, ends, participants, staff), next and next_1..next_6 (when, kind,
#                               name in Brasilia time). Read only; start / stop / next are the in-game staff command /minievent
#   discord-set CHANNEL         a Discord webhook URL of CHANNEL (records, bosses, players, announce, status, bazaar, drops,
#                               default) into /etc/chaos/discord.env (CHAOS_DISCORD_ENV; mode 600, owner www-data). The URL
#                               is read from stdin (one line), never from the command line, checked against
#                               https://discord.com/api/webhooks/ID/TOKEN (also discordapp.com, canary., ptb.) and never
#                               printed (only the last 4 digits of the id). Empty input removes the channel. Adds
#                               CHAOS_SITE_URL from CHAOS_SITE_ENV when the file has none
#   discord-enable | discord-disable
#                               installs chaos-discord.service / .timer (and the logrotate file) from the repo when they
#                               are missing or differ, daemon-reload, enable --now (disable --now) chaos-discord.timer
#   discord-test [CHANNEL|all]  posts "Cinders of Chaos: teste do webhook CHANNEL" to each saved webhook (curl, the URL on
#                               its stdin) and prints CHANNEL=HTTP-code ok|fail (204 = ok); exit 1 when one fails
#   discord-status              key=value lines: channel_NAME=yes id_end=NNNN | no (never the URL), off_kinds, site_url,
#                               env_file (mode owner), timer_installed / _enabled / _active; "@log" the last worker log
#                               lines, "@queue" the last 10 rows of chaos_discord_queue (id kind status attempts error)
#   pay-status                  donations (Pix / PayPal, docs/PAYMENTS.md; O413), key=value lines: pix_provider,
#                               paypal_provider, paypal_env, paypal_category, mp_token (live | test | no), set_NAME=yes|no
#                               for each setting (never a value), env_file (mode owner) and env_ok, site_url, the two
#                               webhook URLs to paste in the Mercado Pago and PayPal panels (webhook_mercadopago,
#                               webhook_paypal; from CHAOS_PAY_SITE_URL, else CHAOS_SITE_URL of CHAOS_SITE_ENV),
#                               site_installed, worker_installed / _enabled / _active, mock; "@log" the last lines of
#                               CHAOS_PAY_LOG, "@worker" of the worker log (ids and amounts; e-mails and tokens masked)
#   pay-set NAME                saves one setting into /etc/chaos/payments.env (CHAOS_PAY_ENV; mode 640 root:www-data,
#                               created from website/payments.env.example when missing), the value on stdin (one line,
#                               checked per NAME, never printed, never on a command line). NAME: CHAOS_PAY_PIX_PROVIDER
#                               (mercadopago|off) CHAOS_PAY_PAYPAL_PROVIDER (paypal|off) CHAOS_PAY_SITE_URL (https)
#                               CHAOS_PAY_PAYER_EMAIL CHAOS_MP_ACCESS_TOKEN CHAOS_MP_WEBHOOK_SECRET CHAOS_PAYPAL_CLIENT_ID
#                               CHAOS_PAYPAL_CLIENT_SECRET CHAOS_PAYPAL_WEBHOOK_ID CHAOS_PAYPAL_ENV (sandbox|live)
#                               CHAOS_PAYPAL_CATEGORY (DONATION|DIGITAL_GOODS). Empty input empties the value. The payer
#                               salt (CHAOS_PAY_PAYER_SALT) is made once, at random, when it is empty. A running
#                               chaos-payworker restarts. A provider (PIX / PAYPAL) also shows or hides the site's Donate
#                               menu entry (the site's plugins/chaos/pay/menu_sync_cli.php; a warning when no site yet)
#   pay-test                    read-only checks with the saved credentials: Mercado Pago GET /users/me (pix=CODE ok|fail,
#                               site, token kind), PayPal OAuth token of CHAOS_PAYPAL_ENV's host (paypal=CODE ok|fail,
#                               env), and for each method that is on an unsigned POST to its webhook URL (401 = ok: the
#                               page is there and refuses it). Secrets go to curl on its stdin; exit 1 when one fails
#   pay-enable | pay-disable    installs chaos-payworker.service (and the logrotate file) from the repo when missing or
#                               different, daemon-reload, enable --now (disable --now) chaos-payworker
#   pay-find [QUERY]            the donation orders of an order id, an account number, a character name or a provider
#                               payment id (O918; QUERY on stdin when not given: the app sends it there). Runs the site's
#                               plugins/chaos/pay/refund_cli.php: "found=N", then one line per order (newest first, 20 at
#                               most): order date account provider method pack amount_cents currency status coins taken
#                               refunded_cents reversal balance holds (the account still holds the coins to take back:
#                               yes|no) psp_id. Ids and values only: no e-mail, no payer data, no secret
#   pay-refund ORDER_ID [AMOUNT_CENTS] [--already CENTS] --yes
#                               gives a donation back through the provider (O918; docs/PAYMENTS.md "Reembolso em um
#                               toque"): Mercado Pago POST /v1/payments/{id}/refunds, PayPal POST /v2/payments/captures/{id}/
#                               refund; no amount = all that is left. The keys come from $CHAOS_PAY_ENV only. A part names
#                               what was refunded when it was confirmed (--already, refunded_cents of pay-find) and is
#                               refused when that moved (already-changed), or without --already once something was refunded:
#                               a repeated call never pays twice. Refused (exit 1, "refund=refused reason=CODE"):
#                               already-changed, refund-pending, unknown-order, not-paid, no-charge, charged-back,
#                               fully-refunded, bad-amount, amount-too-high, mock-live, no-provider, provider-error, provider-refused, mismatch. Then the
#                               order is checked again at once: the game server takes the unspent coins back within seconds
#   oauth-status                login with Google or Discord (O903; server/README.md "Login with Google or Discord (O903)"),
#                               key=value lines: google=on|off, discord=on|off, set_google_id / set_google_secret /
#                               set_discord_id / set_discord_secret=yes|no (never a value), site_url, redirect_uri (the
#                               one address to paste in both consoles: SITE/chaos_oauth.php), google_origin, env_file (mode
#                               owner), env_ok, site_installed
#   oauth-set PROVIDER          PROVIDER google | discord: the client id and the client secret on stdin, one line "ID SECRET"
#                               or two lines (id, then secret), checked per provider, never printed, never on a command line;
#                               an empty line empties both. PROVIDER site: the site's https address (CHAOS_OAUTH_SITE_URL;
#                               empty: CHAOS_SITE_URL of the site settings). Into /etc/chaos/oauth.env (CHAOS_OAUTH_ENV;
#                               mode 640 root:www-data, the web server reads it; created when missing)
#   oauth-test                  for each provider with keys: its token endpoint with a made-up code (the secret to curl on
#                               stdin): invalid_grant = the id and the secret are right (google=ok | fail invalid_client),
#                               then GET SITE/chaos_oauth.php?a=providers (site=200 ok providers=...); exit 1 when one fails
#   help-ai [status]            Ember, the AI of the Help channel (server/README.md "Help channel assistant"): key=value
#                               lines (runs, key_set=yes|no, never the key, unit state, state on|budget|off|silent from
#                               helpai.alive, questions and usd of the month), "@log" the last lines
#   help-ai on                  idempotent: the key (its own file, else copied from the Discord bot's settings, else
#                               no-key), a venv with the pinned SDK, chaos-helpai.service with the real paths, started and
#                               enabled with the game's unit; again after a change of the unit file
#   help-ai off                 stops and disables it; the key stays
#   help-ai set-key             the Anthropic API key on stdin (one line, never printed, never on a command line) into
#                               /etc/chaos/helpai.env (mode 600, root); empty removes it. A running Ember restarts
#   help-ai logs [N]            the last N (default 60, at most 500) lines of its log, keys masked
#   discord-bot [status]        the Discord bot for bug reports and patch notes (server/deploy/discord_bot/, README.md pt-BR;
#                               server/README.md "Discord bot"): key=value lines (installed, user, unit state, env_file mode,
#                               set_NAME=yes|no for each required setting, never a value, db size), "@log" the last lines
#   discord-bot install         idempotent: system user chaosbot, venv + pinned requirements in CHAOS_BOT_DIR (/opt/chaos/
#                               discord-bot), the code copied from the repo checkout, /etc/chaos/discord-bot.env (mode 600,
#                               root) from .env.example, data dir /var/lib/chaos/discord-bot, chaos-discordbot.service
#                               (enabled, not started), logrotate. Restarts the bot when it runs and the code changed.
#                               Also chaos-discordbot-sync.service / .timer (root, every 5 min, enabled and started):
#                               the game's changes for the patch notes (BOTDATA/changes.json from git log of the repo
#                               checkout, only when the installed commit moved; discord_bot/changes_export.py) and the copy of new
#                               patch note files into SERVER/data/patchnotes; the first run happens during the install
#   discord-bot set NAME        saves one setting into the env file, the value on stdin (one line, checked per NAME, never
#                               printed, never on a command line). NAME: DISCORD_TOKEN ANTHROPIC_API_KEY DISCORD_OWNER_ID
#                               DISCORD_BUGS_CHANNEL_ID DISCORD_PATCH_CHANNEL_ID DISCORD_GUILD_ID DISCORD_ADMIN_ROLE_ID
#                               DISCORD_SUGGESTIONS_CHANNEL_ID (O1096; empty: the id in bot_core.py)
#                               DISCORD_BOT_MODEL DISCORD_BOT_PATCH_AUTO (preview|publish|off: the patch notes after a
#                               server update, default publish). Empty input removes the line. A running bot restarts
#   discord-bot start | stop | restart
#                               start refuses with config-missing (names only) until the five required settings are set
#   discord-bot logs [N]        the last N (default 60, at most 500) lines of the bot log, tokens and keys masked
#   discord-bot patchnotes      copies the patch note files the bot wrote (/var/lib/chaos/discord-bot/patchnotes) that the game
#                               does not have yet into SERVER/data/patchnotes (never overwrites); the game lists the folder
#                               at least every 60 s. Also refreshes the game's changes (changes.json). The sync timer
#                               does both every 5 minutes, so this is only for right now
#   feedback [--days N] [--all] [--category C] [--names]
#                               the players' bug reports and suggestions (chaos_reports, reason bug) as plain text to paste
#                               into a chat, newest first (max 200): "#id | date UTC | category | open | pos x,y,z | lvl N
#                               class", the text indented below. Default: open ones of the last 30 days (--days 1 to 3650);
#                               --all adds closed ones (with the staff note); --category map|typo|technical|other|
#                               suggestion|all. Never prints account ids, IPs or e-mails; the character name only with
#                               --names. Control characters stripped, text capped (server/tools/feedback_format.py)
#   feedback-close ID [NOTE]    marks the open report ID closed with a staff note (200 characters; the note reaches the SQL
#                               as a hex literal); exit 1 "feedback-not-found" when it is not open
#   vps [info]                  key=value lines: host, os, kernel, uptime, load, cpus, mem_total_mb, mem_used_mb,
#                               disk_total_gb, disk_used_gb, disk_free_gb (of /), upgrades (packages, -1 unknown),
#                               php_upgrades (of them php*), php (the php*-fpm or libapache2-mod-php* package and its version),
#                               reboot_required, reboot_at (a planned reboot, empty when none)
#   vps upgrade                 apt-get update and upgrade in the background (config files kept),
#                               log CHAOS_VPS_LOG /var/log/chaos/vps-upgrade.log
#   vps upgrade-log [N]         the last N lines (default 60, at most 500) of that log
#   vps reboot MINUTES          reboots the machine in MINUTES (1 to 60): players are warned and the game is saved first
#   vps reboot-cancel           cancels a planned reboot
#   server-user [status]        key=value lines: the user the engine runs as (the unit's User= and the live process),
#                               runs_as_root, whether the chaos user, the folder owners and the database admin are ready,
#                               needs_fix, restart_needed. Changes nothing
#   server-user fix [--restart SECONDS]
#                               runs the game server as the system user chaos instead of root (the engine warns "executed
#                               as root user"): creates the user when missing, chowns only the writable server folders
#                               (kit: server/, database/, run/, logs/, crashes/ and chaos.env; repo layout: the server
#                               folder; never the repo checkout, which must stay root-owned), gives the kit's database
#                               its socket admin chaos, installs the unit of the layout the installed one has (the old unit is
#                               kept in CHAOS_SERVER_USER_STATE), systemd-analyze verify, daemon-reload, and puts the old unit
#                               back when a step fails. The engine keeps running as root until the unit restarts: --restart
#                               SECONDS (30 to 900) warns the players, stops, chowns again, starts and checks the new user
#                               (the old unit is back if it fails); without it, restart yourself (restart SECONDS)
#   server-user rollback        puts the newest kept unit back and daemon-reload (no restart)
#   server-user log [N]         the last N lines (default 60, at most 500) of the log of fix --restart
#   services                    every chaos-* unit, one per line: NAME ACTIVE ENABLED (timers too)
#   service NAME start|stop|restart
#                               a chaos-* unit (NAME like chaos-helpai or chaos-backup.timer); the game server too
#   service-log NAME [N]        the last N lines (default 60, at most 500) of that unit's log file (its
#                               StandardOutput=append: file) or of the journal
#
# Settings, defaults for the standard layout: CHAOS_UNIT chaos-server, CHAOS_ROOT /opt/chaos,
# CHAOS_SERVER_DIR $CHAOS_ROOT/server, CHAOS_REPO $CHAOS_ROOT/repo, CHAOS_ENV /etc/chaos/chaos.env,
# CHAOS_LOG /var/log/chaos/server.log, CHAOS_UPDATE_LOG /var/log/chaos/update.log, CHAOS_ADMIN_USER chaosadmin,
# CHAOS_PID_FILE $CHAOS_ROOT/run/server.pid (the engine's pid, written by the Linux kit's start-server.sh),
# CHAOS_DB_SOCKET (empty: TCP host/port of the env file), CHAOS_MYSQL (the client: mysql, mariadb or the kit's own),
# CHAOS_BACKUP_DIR (else the env file's, else /var/backups/chaos). For server-user: CHAOS_SERVER_USER_STATE
# /var/lib/chaos/server-user (the kept units), CHAOS_SERVER_USER_LOG /var/log/chaos/server-user.log. For publish-update: CHAOS_PUBLISH_LOG
# /var/log/chaos/publish-update.log and, passed on to publish_client_update.sh (its defaults when unset), CHAOS_SITE_DIR,
# CHAOS_UPDATE_KEY, CHAOS_UPDATE_PUBLIC, CHAOS_UPDATE_REPO, CHAOS_UPDATE_URL, CHAOS_WORK_DIR, and CHAOS_ENV (the update blobs are
# encrypted with its CHAOS_CLIENT_KEY, which publish_client_update.sh reads from there). For the kit's update-*:
# CHAOS_KIT_DIR (else CHAOS_ROOT when it holds start-server.sh), CHAOS_UPDATE_BRANCH main, CHAOS_RELEASE_REPO
# lucas1089/cinders-of-chaos, CHAOS_KIT_STATE /var/lib/chaos/kit-update, CHAOS_BOOT_TIMEOUT 900, CHAOS_STAGING 1 (0: the
# update installs with the server stopped), CHAOS_CACHE_DIR $CHAOS_KIT_STATE/cache (install_all.py's plan compile cache), CHAOS_DL_DIR
# $CHAOS_SITE_DIR/dl, CHAOS_SITE_ENV /etc/chaos/site.env; CHAOS_SITE_LOG /var/log/chaos/site-install.log. For areas-publish:
# CHAOS_AREAS_STATE /var/lib/chaos/areas (the token file), CHAOS_DL_DIR, CHAOS_SITE_ENV (CHAOS_SITE_URL). For engine-build:
# CHAOS_GITHUB_TOKEN_FILE /etc/chaos/github.token (root only; the token of every GitHub access, O530; CHAOS_ENGINE_TOKEN_FILE
# is its name of before, used when that one is not set), CHAOS_RELEASE_REPO, CHAOS_UPDATE_BRANCH, CHAOS_SITE_DIR (the live
# manifest), CHAOS_KIT_STATE. For testers:
# CHAOS_TESTER_KEY /etc/chaos/tester-client-key, CHAOS_TESTER_STATE /var/lib/chaos/testers, CHAOS_TESTER_LOG
# /var/log/chaos/testers.log. For balance-report: CHAOS_BALANCE_DIR /var/lib/chaos/balance. For vps: CHAOS_VPS_LOG
# /var/log/chaos/vps-upgrade.log. For spectate: CHAOS_SPECTATE_PAIR
# $CHAOS_ROOT/pair, CHAOS_SPECTATE_STATE /var/lib/chaos/spectate (lock, renewal time, the dat index), CHAOS_PAIR_BRANCH
# windows-assets, CHAOS_SPECTATE_LOG /var/log/chaos/spectate-pair.log. For cast: CHAOS_CAST_PORT (else castPort of
# the server's config.lua). For clientservices-impl: CHAOS_SYSTEMD_DIR /etc/systemd/system. For the Cloudflare tunnel
# (O826): CHAOS_CF_ENV /etc/chaos/cloudflared.env, CHAOS_CF_STATE /var/lib/chaos/cftunnel, CHAOS_CF_WEB_PORTS 80,443,
# CHAOS_SYSTEMD_DIR.
# For the failsafe (O830): CHAOS_FAILSAFE_CONF /etc/chaos/failsafe.conf, CHAOS_WATCHDOG_STATE /var/lib/chaos/watchdog.json,
# CHAOS_DEPLOY_STATE /var/lib/chaos/deploy/state (chaos_update.sh; on the Linux kit CHAOS_KIT_STATE/state), CHAOS_SYSTEMD_DIR.
# For the bot map (O727): CHAOS_BOTLIVE_DIR $CHAOS_SERVER_DIR/data/chaos_botlive (the bots' state files the site reads),
# CHAOS_BOTMAP_STATE /var/lib/chaos/botmap (the token of the tile folder), CHAOS_SITE_DIR, CHAOS_SITE_ENV.
# For help-ai: CHAOS_HELPAI_ENV /etc/chaos/helpai.env, CHAOS_HELPAI_VENV $CHAOS_ROOT/helpai-venv, CHAOS_HELPAI_LOG
# /var/log/chaos/helpai.log, CHAOS_BOT_ENV, CHAOS_BOT_PYTHON.
# For revealmap-* (O1254): CHAOS_SITE_DIR.
# For oauth-*: CHAOS_OAUTH_ENV /etc/chaos/oauth.env, CHAOS_OAUTH_USER root, CHAOS_OAUTH_GROUP www-data, CHAOS_SITE_ENV.
# For pay-*: CHAOS_PAY_ENV /etc/chaos/payments.env, CHAOS_PAY_USER root, CHAOS_PAY_GROUP www-data (the file's owner and
# group), CHAOS_PAYWORKER_LOG /var/log/chaos/payworker.log, CHAOS_SITE_DIR /var/www/chaos, CHAOS_SITE_ENV.
# They come from /etc/chaos/ctl.conf (server/deploy/ctl.conf.example): simple KEY=VALUE lines, only those keys, read
# only when the file is owned by root (or by the user running the script) and not writable by group or others. It is
# never sourced. The environment wins over the file, but sudo drops the environment, so the app (which runs this through
# sudo -n) only ever sees the file. CHAOS_CTL_CONF names another file, honoured only outside sudo.
# shellcheck source=/dev/null
set -uo pipefail

SELF=$(readlink -f "$0")

die() { echo "chaos-ctl: $*" >&2; exit 1; }

# root is needed for systemctl, the log and the database password; a user in sudoers for this script gets it by sudo -n
if [ "$(id -u)" -ne 0 ] && [ -z "${CHAOS_CTL_NO_SUDO:-}" ]; then
  exec sudo -n "$SELF" "$@"
fi

CONF=/etc/chaos/ctl.conf
[ -z "${SUDO_USER:-}" ] && [ -n "${CHAOS_CTL_CONF:-}" ] && CONF=$CHAOS_CTL_CONF
CONF_KEYS=" CHAOS_UNIT CHAOS_ROOT CHAOS_SERVER_DIR CHAOS_REPO CHAOS_ENV CHAOS_LOG CHAOS_UPDATE_LOG CHAOS_ADMIN_USER \
CHAOS_PID_FILE CHAOS_DB_SOCKET CHAOS_MYSQL CHAOS_BACKUP_DIR CHAOS_PUBLISH_LOG CHAOS_SITE_DIR CHAOS_UPDATE_KEY \
CHAOS_UPDATE_PUBLIC CHAOS_UPDATE_REPO CHAOS_UPDATE_URL CHAOS_WORK_DIR CHAOS_KIT_DIR CHAOS_UPDATE_BRANCH \
CHAOS_RELEASE_REPO CHAOS_KIT_STATE CHAOS_BOOT_TIMEOUT CHAOS_DL_DIR CHAOS_SITE_ENV CHAOS_SITE_LOG CHAOS_TESTER_KEY \
CHAOS_TESTER_STATE CHAOS_TESTER_LOG CHAOS_VPS_LOG CHAOS_SPECTATE_PAIR CHAOS_SPECTATE_STATE CHAOS_PAIR_BRANCH \
CHAOS_SPECTATE_LOG CHAOS_CAST_PORT CHAOS_SYSTEMD_DIR CHAOS_AREAS_STATE CHAOS_STAGING CHAOS_CACHE_DIR \
CHAOS_DISCORD_ENV CHAOS_DISCORD_LOG CHAOS_DISCORD_USER CHAOS_DISCORD_GROUP CHAOS_LOGROTATE_FILE \
CHAOS_SERVER_USER_STATE CHAOS_SERVER_USER_LOG CHAOS_BOT_USER CHAOS_BOT_ENV CHAOS_BOT_DIR CHAOS_BOT_DATA CHAOS_BOT_LOG \
CHAOS_BOT_PYTHON CHAOS_BALANCE_DIR CHAOS_PAY_ENV CHAOS_PAY_USER CHAOS_PAY_GROUP CHAOS_PAYWORKER_LOG \
CHAOS_ENGINE_TOKEN_FILE CHAOS_GITHUB_TOKEN_FILE CHAOS_BOTLIVE_DIR CHAOS_BOTMAP_STATE CHAOS_AUTOUPDATE_STATE \
CHAOS_CF_ENV CHAOS_CF_STATE CHAOS_CF_WEB_PORTS CHAOS_FAILSAFE_CONF CHAOS_WATCHDOG_STATE CHAOS_DEPLOY_STATE \
CHAOS_OAUTH_ENV CHAOS_OAUTH_USER CHAOS_OAUTH_GROUP CHAOS_WORLDS_DIR CHAOS_R2_ENV \
CHAOS_HELPAI_ENV CHAOS_HELPAI_VENV CHAOS_HELPAI_LOG "
declare -A CFG=()
# KEY=VALUE, optional "" or '' around the value, # comments; a value is a path or a unit name (no spaces, no $ or `)
read_conf() {
  local f=$1 meta n=0 line key val
  [ -e "$f" ] || return 0
  if [ ! -f "$f" ] || [ -L "$f" ]; then echo "chaos-ctl: warning: $f is not a plain file, ignored" >&2; return 0; fi
  meta=$(stat -c '%u %a' "$f" 2>/dev/null) || return 0
  local owner=${meta% *} mode=${meta#* }
  if [ "$owner" != 0 ] && [ "$owner" != "$(id -u)" ]; then
    echo "chaos-ctl: warning: $f is not owned by root, ignored" >&2; return 0
  fi
  if (( (8#$mode & 8#022) != 0 )); then
    echo "chaos-ctl: warning: $f is writable by group or others (chmod 644), ignored" >&2; return 0
  fi
  while IFS= read -r line || [ -n "$line" ]; do
    n=$((n + 1))
    line=${line%$'\r'}
    [[ $line =~ ^[[:space:]]*(#.*)?$ ]] && continue
    if [[ $line =~ ^[[:space:]]*([A-Z_]+)=(.*)$ ]]; then
      key=${BASH_REMATCH[1]}
      val=${BASH_REMATCH[2]}
      val=${val%"${val##*[![:space:]]}"}
      if [[ $val =~ ^\"(.*)\"$ ]] || [[ $val =~ ^\'(.*)\'$ ]]; then val=${BASH_REMATCH[1]}; fi
      if [[ $CONF_KEYS == *" $key "* ]] && [[ $val =~ ^[A-Za-z0-9._/@:+-]*$ ]]; then
        CFG[$key]=$val
        continue
      fi
    fi
    echo "chaos-ctl: warning: $f line $n ignored (unknown key or unsafe value)" >&2
  done < "$f"
}
read_conf "$CONF"
# the environment first, then the file, then the default
setting() { local v=${!1:-}; [ -n "$v" ] || v=${CFG[$1]:-}; printf '%s' "${v:-$2}"; }

UNIT=$(setting CHAOS_UNIT chaos-server)
# The repository is private (O530): every GitHub access of this script and of the scripts it starts goes through
# chaos_github.sh and the one token file of the VPS (github-token-set). The settings reach the library as variables.
CHAOS_GITHUB_TOKEN_FILE=$(setting CHAOS_GITHUB_TOKEN_FILE "")
CHAOS_ENGINE_TOKEN_FILE=$(setting CHAOS_ENGINE_TOKEN_FILE "")
export CHAOS_GITHUB_TOKEN_FILE CHAOS_ENGINE_TOKEN_FILE
GHLIB="$(dirname "$SELF")/chaos_github.sh"
# shellcheck source=/dev/null
[ -r "$GHLIB" ] && . "$GHLIB"
# a chaos-ctl.sh copied alone has no library: plain git as before, and the commands that ask GitHub refuse
if ! declare -F chaos_gh_api >/dev/null; then
  chaos_gh_git() { git "$@"; }
  chaos_gh_git_why() { :; }
fi
need_gh() { declare -F chaos_gh_api >/dev/null || die "no chaos_github.sh next to $SELF (the whole server/deploy folder of the repository is needed)"; }
GH_REPO=$(setting CHAOS_RELEASE_REPO lucas1089/cinders-of-chaos)
# O1304/O1305: prebuilt Linux x86_64 Rust services (wsbridge-rs, clientservices-rs) from the installed winpkg-*
# release (CHAOS_KIT_STATE/state installed_release, or newest winpkg-* when unknown), checked against their .sha256
# asset; local cargo build remains a fallback when no prebuilt asset is available.
CHAOS_PREBUILT_TAG="" CHAOS_PREBUILT_BIN_ID="" CHAOS_PREBUILT_SHA_ID="" CHAOS_PREBUILT_LOCAL="" CHAOS_PREBUILT_WHY=""
chaos_has_cargo() {
  if [ -n "${CHAOS_CARGO_BIN:-}" ]; then [ -x "$CHAOS_CARGO_BIN" ]; return $?; fi
  if command -v cargo >/dev/null 2>&1; then return 0; fi
  local c
  for c in "$HOME/.cargo/bin/cargo" /root/.cargo/bin/cargo; do
    [ -x "$c" ] && return 0
  done
  return 1
}
chaos_installed_release() {
  if [ -n "${CHAOS_INSTALLED_RELEASE:-}" ]; then
    printf '%s' "$CHAOS_INSTALLED_RELEASE"
    return 0
  fi
  local st="${KSTATE:-${CHAOS_KIT_STATE:-/var/lib/chaos/kit-update}}/state"
  [ -r "$st" ] || return 0
  sed -n 's/^installed_release=//p' "$st" | tail -n 1 | tr -d '\r\n'
}
# O1305: chaos_kit_update.sh writes bare numbers (e.g. installed_release=186); accept both "186" and "winpkg-186",
# normalize to "winpkg-186", and return 1 on any non-empty unknown format so callers refuse to guess newest.
chaos_normalize_release_tag() {
  local raw=${1:-}
  if [ -z "$raw" ]; then
    return 0
  elif [[ $raw =~ ^[0-9]+$ ]]; then
    printf 'winpkg-%s' "$raw"
    return 0
  elif [[ $raw =~ ^winpkg-[0-9]+$ ]]; then
    printf '%s' "$raw"
    return 0
  fi
  return 1
}
chaos_find_prebuilt_rs() {
  local name=$1 raw_tag want_tag="" aname sname body code found
  CHAOS_PREBUILT_TAG="" CHAOS_PREBUILT_BIN_ID="" CHAOS_PREBUILT_SHA_ID="" CHAOS_PREBUILT_LOCAL="" CHAOS_PREBUILT_WHY=""
  aname="${name}-linux-x86_64"
  sname="${aname}.sha256"
  raw_tag=$(chaos_installed_release)
  if [ -n "$raw_tag" ]; then
    if ! want_tag=$(chaos_normalize_release_tag "$raw_tag"); then
      CHAOS_PREBUILT_WHY="installed_release has unknown format ($raw_tag); refusing to guess newest release"
      return 1
    fi
  fi
  if [ -n "${CHAOS_PREBUILT_DIR:-}" ] && [ -f "$CHAOS_PREBUILT_DIR/$aname" ] && [ -f "$CHAOS_PREBUILT_DIR/$sname" ]; then
    CHAOS_PREBUILT_LOCAL=1
    CHAOS_PREBUILT_TAG="${want_tag:-local}"
    return 0
  fi
  if ! declare -F chaos_gh_api >/dev/null; then
    CHAOS_PREBUILT_WHY="chaos_github.sh not available"
    return 1
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    CHAOS_PREBUILT_WHY="python3 not found"
    return 1
  fi
  body=$(mktemp) || { CHAOS_PREBUILT_WHY="no temporary file"; return 1; }
  if [ -n "$want_tag" ]; then
    # O1305: match the exact installed winpkg-* release instead of blindly pulling a newer one
    code=$(chaos_gh_api GET "/repos/$GH_REPO/releases/tags/$want_tag" "$body")
    if [ "$code" != 200 ]; then
      CHAOS_PREBUILT_WHY=$(chaos_gh_explain "$code" "$GH_REPO")
      [ -n "$CHAOS_PREBUILT_WHY" ] || CHAOS_PREBUILT_WHY="installed release $want_tag not found (HTTP $code)"
      rm -f "$body"
      return 1
    fi
    found=$(python3 -I - "$body" "$aname" "$sname" "$want_tag" <<'PY' 2>/dev/null
import json, sys
try:
    rel = json.load(open(sys.argv[1], encoding='utf-8'))
except Exception:
    sys.exit(0)
if not isinstance(rel, dict):
    sys.exit(0)
aname, sname, tag = sys.argv[2], sys.argv[3], sys.argv[4]
assets = {a.get('name'): a.get('id') for a in (rel.get('assets') or []) if isinstance(a, dict)}
bid, sid = assets.get(aname), assets.get(sname)
if isinstance(bid, int) and isinstance(sid, int):
    print('%s %d %d' % (tag, bid, sid))
PY
    )
    rm -f "$body"
    if [ -z "$found" ]; then
      CHAOS_PREBUILT_WHY="installed release $want_tag in $GH_REPO does not carry $aname and $sname"
      return 1
    fi
    read -r CHAOS_PREBUILT_TAG CHAOS_PREBUILT_BIN_ID CHAOS_PREBUILT_SHA_ID <<< "$found"
    return 0
  fi
  code=$(chaos_gh_api GET "/repos/$GH_REPO/releases?per_page=20" "$body")
  if [ "$code" != 200 ]; then
    CHAOS_PREBUILT_WHY=$(chaos_gh_explain "$code" "$GH_REPO")
    [ -n "$CHAOS_PREBUILT_WHY" ] || CHAOS_PREBUILT_WHY="HTTP $code from GitHub releases API"
    rm -f "$body"
    return 1
  fi
  found=$(python3 -I - "$body" "$aname" "$sname" <<'PY' 2>/dev/null
import json, sys
try:
    rels = json.load(open(sys.argv[1], encoding='utf-8'))
except Exception:
    sys.exit(0)
if not isinstance(rels, list):
    sys.exit(0)
aname, sname = sys.argv[2], sys.argv[3]
for rel in rels:
    if not isinstance(rel, dict):
        continue
    tag = rel.get('tag_name') or ''
    if not tag.startswith('winpkg-'):
        continue
    assets = {a.get('name'): a.get('id') for a in (rel.get('assets') or []) if isinstance(a, dict)}
    bid, sid = assets.get(aname), assets.get(sname)
    if isinstance(bid, int) and isinstance(sid, int):
        print('%s %d %d' % (tag, bid, sid))
        break
PY
  )
  rm -f "$body"
  if [ -z "$found" ]; then
    CHAOS_PREBUILT_WHY="no winpkg-* release in $GH_REPO carries $aname and $sname"
    return 1
  fi
  read -r CHAOS_PREBUILT_TAG CHAOS_PREBUILT_BIN_ID CHAOS_PREBUILT_SHA_ID <<< "$found"
  return 0
}
# Downloads (or copies from CHAOS_PREBUILT_DIR), verifies SHA-256, and atomically installs DEST.
# Records DEST.prebuilt (release= and sha256=). Never modifies an existing DEST on failure.
# Return: 0 installed, 1 unavailable (caller may fall back to cargo), 2 SHA-256 mismatch (hard refusal).
chaos_fetch_prebuilt_rs() {
  local name=$1 dest=$2 aname sname ptmp got rc=0
  aname="${name}-linux-x86_64"
  sname="${aname}.sha256"
  chaos_find_prebuilt_rs "$name" || return 1
  ptmp=$(mktemp -d) || { CHAOS_PREBUILT_WHY="no temporary folder"; return 1; }
  if [ "$CHAOS_PREBUILT_LOCAL" = 1 ]; then
    if ! cp -f "$CHAOS_PREBUILT_DIR/$aname" "$ptmp/bin" || ! cp -f "$CHAOS_PREBUILT_DIR/$sname" "$ptmp/sha"; then
      rm -rf "$ptmp"
      CHAOS_PREBUILT_WHY="cannot read local prebuilt files in $CHAOS_PREBUILT_DIR"
      return 1
    fi
  else
    if ! chaos_gh_download "$GH_REPO" "$CHAOS_PREBUILT_BIN_ID" "$ptmp/bin" 67108864; then
      CHAOS_PREBUILT_WHY=${CHAOS_GH_WHY:-download-failed}
      rm -rf "$ptmp"
      return 1
    fi
    if ! chaos_gh_download "$GH_REPO" "$CHAOS_PREBUILT_SHA_ID" "$ptmp/sha" 65536; then
      CHAOS_PREBUILT_WHY=${CHAOS_GH_WHY:-sha256-download-failed}
      rm -rf "$ptmp"
      return 1
    fi
  fi
  got=$(python3 -I - "$ptmp/bin" "$ptmp/sha" 2>&1 <<'PY'
import hashlib, re, sys
bin_p, sha_p = sys.argv[1], sys.argv[2]
raw = open(sha_p, encoding='utf-8', errors='replace').read()
m = re.search(r'\b([0-9a-fA-F]{64})\b', raw)
if not m:
    sys.exit('bad-sha256-file: no 64-hex digest found')
want = m.group(1).lower()
h = hashlib.sha256()
with open(bin_p, 'rb') as f:
    while True:
        b = f.read(1 << 20)
        if not b:
            break
        h.update(b)
got = h.hexdigest()
if got != want:
    sys.exit('sha256-mismatch: expected %s got %s' % (want, got))
print(got)
PY
  ) || rc=$?
  if [ "$rc" -ne 0 ]; then
    CHAOS_PREBUILT_WHY="prebuilt $name ($CHAOS_PREBUILT_TAG) verification failed: $got"
    rm -rf "$ptmp"
    return 2
  fi
  if ! { mkdir -p "$(dirname "$dest")" && install -m 0755 "$ptmp/bin" "$dest.new" && mv -f "$dest.new" "$dest"; }; then
    CHAOS_PREBUILT_WHY="cannot install $dest"
    rm -rf "$ptmp"
    return 1
  fi
  if printf 'release=%s\nsha256=%s\n' "$CHAOS_PREBUILT_TAG" "$got" > "$dest.prebuilt.new" 2>/dev/null &&
    mv -f "$dest.prebuilt.new" "$dest.prebuilt" 2>/dev/null; then
    :
  else
    rm -f "$dest.prebuilt.new"
  fi
  rm -rf "$ptmp"
  echo "binary_source=prebuilt"
  echo "prebuilt_release=$CHAOS_PREBUILT_TAG"
  echo "prebuilt_sha256=$got"
  return 0
}
# the Linux kit: CHAOS_KIT_DIR is also the root (server/, chaos.env, logs/, run/) unless those are set themselves
KIT=$(setting CHAOS_KIT_DIR "")
ROOT=$(setting CHAOS_ROOT "${KIT:-/opt/chaos}")
[ -z "$KIT" ] && [ -x "$ROOT/start-server.sh" ] && KIT=$ROOT
SERVER=$(setting CHAOS_SERVER_DIR "$ROOT/server")
REPO=$(setting CHAOS_REPO "$ROOT/repo")
if [ -n "$KIT" ]; then
  ENVFILE=$(setting CHAOS_ENV "$KIT/chaos.env")
  LOG=$(setting CHAOS_LOG "$KIT/logs/server.log")
else
  ENVFILE=$(setting CHAOS_ENV /etc/chaos/chaos.env)
  LOG=$(setting CHAOS_LOG /var/log/chaos/server.log)
fi
ULOG=$(setting CHAOS_UPDATE_LOG /var/log/chaos/update.log)
ADMIN=$(setting CHAOS_ADMIN_USER chaosadmin)
PIDFILE=$(setting CHAOS_PID_FILE "$ROOT/run/server.pid")
DBSOCK=$(setting CHAOS_DB_SOCKET "")
MYSQL=$(setting CHAOS_MYSQL "")
BACKUPDIR=$(setting CHAOS_BACKUP_DIR "")
PLOG=$(setting CHAOS_PUBLISH_LOG /var/log/chaos/publish-update.log)
SITELOG=$(setting CHAOS_SITE_LOG /var/log/chaos/site-install.log)
KSTATE=$(setting CHAOS_KIT_STATE /var/lib/chaos/kit-update)
WORKDIR=$(setting CHAOS_WORK_DIR /var/tmp)
TKEY=$(setting CHAOS_TESTER_KEY /etc/chaos/tester-client-key)
TSTATE=$(setting CHAOS_TESTER_STATE /var/lib/chaos/testers)
TLOG=$(setting CHAOS_TESTER_LOG /var/log/chaos/testers.log)
JSTATE=$(setting CHAOS_JOURNEY_STATE /var/lib/chaos/journey)
BLIVE=$(setting CHAOS_BOTLIVE_DIR "$SERVER/data/chaos_botlive")
BMSTATE=$(setting CHAOS_BOTMAP_STATE /var/lib/chaos/botmap)
JDLL=$(setting CHAOS_JOURNEY_DLL /var/lib/chaos/journey-bin/Core.LiveCheck.dll)
VLOG=$(setting CHAOS_VPS_LOG /var/log/chaos/vps-upgrade.log)
SPPAIR=$(setting CHAOS_SPECTATE_PAIR "$ROOT/pair")
SPSTATE=$(setting CHAOS_SPECTATE_STATE /var/lib/chaos/spectate)
SPBRANCH=$(setting CHAOS_PAIR_BRANCH windows-assets)
SPLOG=$(setting CHAOS_SPECTATE_LOG /var/log/chaos/spectate-pair.log)
SYSD=$(setting CHAOS_SYSTEMD_DIR /etc/systemd/system)
SUSTATE=$(setting CHAOS_SERVER_USER_STATE /var/lib/chaos/server-user)
SULOG=$(setting CHAOS_SERVER_USER_LOG /var/log/chaos/server-user.log)
BALDIR=$(setting CHAOS_BALANCE_DIR /var/lib/chaos/balance)
FSCONF=$(setting CHAOS_FAILSAFE_CONF /etc/chaos/failsafe.conf)
FSSTATE=$(setting CHAOS_WATCHDOG_STATE /var/lib/chaos/watchdog.json)
FSDEPLOY=$(setting CHAOS_DEPLOY_STATE "$([ -n "$KIT" ] && echo "$KSTATE/state" || echo /var/lib/chaos/deploy/state)")
if [ -z "$MYSQL" ]; then
  for c in mysql mariadb "$ROOT/mariadb/bin/mariadb"; do
    command -v "$c" >/dev/null 2>&1 && { MYSQL=$c; break; }
  done
  MYSQL=${MYSQL:-mysql}
fi

# the unit's state as systemd knows it: loaded, not-found (no such unit: CHAOS_UNIT names another one), masked, ...
unit_state() { systemctl show "$UNIT" -p LoadState --value 2>/dev/null || echo unknown; }
kit_db_started=0
kit_db_sock=""
kit_db_user=""
kit_db_start() {
  [ -n "$KIT" ] || return 0
  local mdb="$ROOT/mariadb" data="$ROOT/database" run="$ROOT/run" logs="$ROOT/logs"
  [ -x "$mdb/bin/mariadbd" ] && [ -x "$mdb/bin/mariadb-admin" ] || return 0
  local dbuser
  dbuser=$(stat -c %U "$data" 2>/dev/null || echo "$SUSER")
  [ -n "$dbuser" ] || dbuser=$(id -un)
  local sock="$run/mariadb.sock"
  [ "$(printf %s "$sock" | wc -c)" -le 100 ] || sock="/tmp/chaos-mariadb-$(id -u "$dbuser" 2>/dev/null || id -u)-$(printf '%s' "$ROOT" | cksum | cut -d' ' -f1).sock"
  if "$mdb/bin/mariadb-admin" --no-defaults --socket="$sock" -u "$dbuser" ping >/dev/null 2>&1; then
    return 0
  fi
  local as_user=()
  if [ "$(id -u)" -eq 0 ]; then
    as_user=(--user="$dbuser")
  fi
  "$mdb/bin/mariadbd" --no-defaults "${as_user[@]}" --basedir="$mdb" --datadir="$data" \
    --plugin-dir="$mdb/lib/plugin" --lc-messages-dir="$mdb/share" --socket="$sock" --pid-file="$run/mariadb.pid" \
    --port=3307 --bind-address=127.0.0.1 --skip-name-resolve --log-error="$logs/mariadb.err" \
    --innodb-buffer-pool-size=256M --max-allowed-packet=64M &
  kit_db_started=1
  kit_db_sock="$sock"
  kit_db_user="$dbuser"
  for _ in $(seq 1 60); do
    "$mdb/bin/mariadb-admin" --no-defaults --socket="$sock" -u "$dbuser" ping >/dev/null 2>&1 && return 0
    sleep 1
  done
  return 1
}
kit_db_stop() {
  if [ "${kit_db_started:-0}" -eq 1 ]; then
    "$ROOT/mariadb/bin/mariadb-admin" --no-defaults --socket="$kit_db_sock" -u "$kit_db_user" shutdown >/dev/null 2>&1 || true
    for _ in $(seq 1 20); do
      "$ROOT/mariadb/bin/mariadb-admin" --no-defaults --socket="$kit_db_sock" -u "$kit_db_user" ping >/dev/null 2>&1 || break
      sleep 1
    done
    kit_db_started=0
  fi
}

# the failsafe starts a kit server that gave up after its crashes; a stop, or a command that works on the server, holds it
# (server/tools/chaos_failsafe.py held_at). Newer crashes count again, so nothing clears the file
hold_failsafe() {
  [ -n "$KIT" ] || return 0
  mkdir -p "$(dirname "$FSSTATE")" 2>/dev/null || return 0
  touch "$(dirname "$FSSTATE")/failsafe.hold" 2>/dev/null || return 0
}
need_unit() {
  local st
  st=$(unit_state)
  if [ "$st" = not-found ]; then
    echo "chaos-ctl: unit-not-found: the systemd unit $UNIT does not exist on this machine. Install it" \
      "(server/deploy/chaos-server.service, or chaos-trial-server.service for the Linux kit) or set CHAOS_UNIT in $CONF." >&2
    exit 5
  fi
}
# the engine's pid from CHAOS_PID_FILE, when that process is alive and is the engine (tfs)
engine_pid() {
  local p
  [ -r "$PIDFILE" ] || return 1
  p=$(head -c 20 "$PIDFILE" | tr -dc 0-9)
  [ -n "$p" ] && [ -d "/proc/$p" ] || return 1
  [ "$(cat "/proc/$p/comm" 2>/dev/null)" = tfs ] || return 1
  echo "$p"
}

num() { case ${1:-} in ''|*[!0-9]*) return 1 ;; esac; }

# ---- server-user: the game server runs as the system user chaos, not root (the engine warns about root)
# the environment may name another user (tests); sudo drops it, so the app always gets chaos
SUSER=${CHAOS_SERVER_USER:-chaos}
if ! [[ $SUSER =~ ^[a-z_][a-z0-9_-]{0,30}$ ]] || [ "$SUSER" = root ]; then die "bad CHAOS_SERVER_USER"; fi
unit_prop() { systemctl show "$UNIT" -p "$1" --value 2>/dev/null || true; }
# systemd runs a unit without User= as root; a numeric 0 is root as well
unit_user() { local u; u=$(unit_prop User); case $u in ''|0) u=root ;; esac; printf '%s' "$u"; }
# milliseconds since the epoch from bash itself: date's %N is not in every coreutils
epoch_ms() {
  local t=${EPOCHREALTIME:-}
  t=${t/[.,]/}
  if [ ${#t} -gt 3 ]; then printf '%s\n' "${t%???}"; else printf '%s000\n' "$(date +%s)"; fi
}
proc_user() { ps -o user:32= -p "$1" 2>/dev/null | tr -d ' ' || true; }
# the engine's pid, else the unit's main process
run_pid() {
  local p
  if p=$(engine_pid); then echo "$p"; return 0; fi
  p=$(unit_prop MainPID)
  num "$p" && [ "$p" != 0 ] && [ -d "/proc/$p" ] || return 1
  echo "$p"
}
sulog() { printf '[%s] %s\n' "$(date '+%F %T')" "$*"; }
# the unit file as installed; the layout it belongs to (kit: starts start-server.sh; repo: starts tfs itself)
su_layout_of() { if grep -q 'start-server\.sh' "$1" 2>/dev/null; then echo kit; else echo repo; fi; }
# the unit of the repository for this layout with User= and Group= set to chaos (and the kit folder if not /opt/chaos-trial)
su_render() {
  local src
  if [ -n "$KIT" ]; then src="$REPO/server/deploy/chaos-trial-server.service"; else src="$REPO/server/deploy/chaos-server.service"; fi
  [ -f "$src" ] || return 1
  if [ -n "$KIT" ]; then
    sed -e "s|/opt/chaos-trial|${KIT%/}|g" -e "s|^User=.*|User=$SUSER|" -e "s|^Group=.*|Group=$SUSER|" "$src"
  else
    sed -e "s|^User=.*|User=$SUSER|" -e "s|^Group=.*|Group=$SUSER|" "$src"
  fi
}
# the folders the service writes: everything else (the checkout, the binaries) stays root-owned
su_targets() {
  local d
  [ -d "$SERVER" ] && echo "$SERVER"
  if [ -n "$KIT" ]; then
    for d in database run logs crashes; do [ -d "${KIT%/}/$d" ] && echo "${KIT%/}/$d"; done
  fi
  return 0
}
# the RSA login keys the engine reads at start (CHAOS_RSA_KEY_FILE in the env file, comma separated, relative to the server
# folder): a key the service user cannot read stops the start ("Missing file"). The files, and a folder that holds only
# .pem files (rsa_key.py gen makes one, mode 700), belong to it too. Never a folder with anything else in it.
su_keyfiles() {
  local line f
  local -a v
  [ -f "$ENVFILE" ] || return 0
  line=$(sed -n -E 's/^CHAOS_RSA_KEY_FILE=["'\'']?([^"'\'']*)["'\'']?[[:space:]]*$/\1/p' "$ENVFILE" | tail -n 1)
  IFS=',' read -r -a v <<< "$line"
  for f in "${v[@]}"; do
    f=$(printf '%s' "$f" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')
    [ -n "$f" ] || continue
    case $f in /*) ;; *) f="$SERVER/$f" ;; esac
    { [ -f "$f" ] && [ ! -L "$f" ]; } && echo "$f"
  done
  return 0
}
su_keytargets() {
  local f d seen=""
  while IFS= read -r f; do
    echo "$f"
    d=$(dirname -- "$f")
    case " $seen " in *" $d "*) continue ;; esac
    seen="$seen $d"
    [ ! -L "$d" ] || continue
    if [ -z "$(find "$d" -mindepth 1 -maxdepth 1 ! \( -type f -name '*.pem' \) -print -quit 2>/dev/null)" ]; then echo "$d"; fi
  done < <(su_keyfiles)
  return 0
}
su_envfile() { if [ -n "$KIT" ] && [ -f "$ENVFILE" ] && [ "$(dirname -- "$ENVFILE")" = "${KIT%/}" ]; then echo "$ENVFILE"; fi; return 0; }
# the checkout must stay root-owned: not owned by chaos, no write for group or others (the ExecStopPost guard of chaos-server.service)
su_repo_ok() {
  local p u g m
  for p in "$REPO" "$REPO/server" "$REPO/server/tools" "$REPO/server/deploy"; do
    [ -d "$p" ] || return 1
    read -r u g m < <(stat -L -c '%U %G %a' "$p") || return 1
    [ "$u" != "$SUSER" ] && [ "$g" != "$SUSER" ] && (( (8#$m & 8#022) == 0 )) || return 1
  done
  return 0
}
# 0 when the checkout and one of the folders to chown contain each other
su_overlap() {
  local r t
  r=$(readlink -f -- "$REPO")
  while IFS= read -r t; do
    t=$(readlink -f -- "$t")
    case "$r/" in "$t"/*) return 0 ;; esac
    case "$t/" in "$r"/*) return 0 ;; esac
  done
  return 1
}
su_foreign() {  # number of entries of the writable folders not owned by chaos (-1: the user does not exist yet)
  local t n=0 c
  getent passwd "$SUSER" >/dev/null 2>&1 || { echo -1; return 0; }
  while IFS= read -r t; do
    c=$(find "$t" -printf '%u\n' 2>/dev/null | grep -v -x -c -- "$SUSER" || true)
    n=$((n + c))
  done < <(su_targets)
  while IFS= read -r t; do
    [ "$(stat -c %U "$t" 2>/dev/null)" = "$SUSER" ] || n=$((n + 1))
  done < <(su_keytargets)
  echo "$n"
}
su_chown() {
  local t f
  while IFS= read -r t; do
    chown -R -h "$SUSER:$SUSER" -- "$t" || return 1
  done < <(su_targets)
  f=$(su_envfile)
  [ -z "$f" ] || chown -h "$SUSER" -- "$f" || return 1
  while IFS= read -r t; do
    chown -h "$SUSER:$SUSER" -- "$t" || return 1
  done < <(su_keytargets)
  return 0
}
su_db_sock() {
  local s=""
  [ -r "$KIT/run/socket.txt" ] && s=$(head -n 1 "$KIT/run/socket.txt" | tr -d '\r')
  printf '%s' "${s:-$KIT/run/mariadb.sock}"
}
# the database admin is the system user that first started the kit (the owner of database/, root for a root unit), over the
# socket (unix_socket authentication): run as that user
su_db_q() {
  local o
  o=$(stat -c %U "$KIT/database" 2>/dev/null) || return 1
  if [ "$o" = root ]; then
    "$MYSQL" --no-defaults --socket="$(su_db_sock)" -u root -N -B -e "$1"
  else
    runuser -u "$o" -- "$MYSQL" --no-defaults --socket="$(su_db_sock)" -u "$o" -N -B -e "$1"
  fi
}
# kit only: yes, no, unknown (database down) or n/a. The kit's start-server.sh is its own database admin over the socket.
su_db_admin() {
  local n
  [ -n "$KIT" ] || { echo n/a; return 0; }
  [ "$(stat -c %U "$KIT/database" 2>/dev/null)" = "$SUSER" ] && { echo yes; return 0; }
  n=$(su_db_q "SELECT COUNT(*) FROM mysql.user WHERE user='$SUSER' AND host='localhost' AND plugin='unix_socket'" 2>/dev/null) \
    || { echo unknown; return 0; }
  [ "$n" = 0 ] && echo no || echo yes
}
su_backups() { find "$SUSTATE" -maxdepth 1 -name "$UNIT.service.before-*" 2>/dev/null | sort; }
su_status() {
  local uuser ugroup p euser who ufile layout unitcur foreign owner repo db needs restart user_ok backup
  ufile="$SYSD/$UNIT.service"
  uuser=$(unit_user)
  ugroup=$(unit_prop Group)
  p=$(run_pid) || p=""
  euser=""
  [ -z "$p" ] || euser=$(proc_user "$p")
  who=${euser:-$uuser}
  layout=repo; [ -n "$KIT" ] && layout=kit
  unitcur=unknown
  if [ -f "$ufile" ] && su_render >/dev/null 2>&1; then
    if cmp -s "$ufile" <(su_render); then unitcur=yes; else unitcur=no; fi
  fi
  getent passwd "$SUSER" >/dev/null 2>&1 && user_ok=yes || user_ok=no
  foreign=$(su_foreign)
  owner=$(stat -c %U "$SERVER" 2>/dev/null || echo "")
  su_repo_ok && repo=yes || repo=no
  db=$(su_db_admin)
  backup=no; [ -n "$(su_backups)" ] && backup=yes
  needs=no
  { [ "$uuser" != "$SUSER" ] || [ "$user_ok" = no ] || [ "$foreign" != 0 ] || [ "$db" = no ]; } && needs=yes
  restart=no
  [ -n "$p" ] && [ "$euser" != "$SUSER" ] && restart=yes
  echo "unit=$UNIT"
  echo "layout=$layout"
  echo "unit_file=$ufile"
  echo "unit_user=$uuser"
  echo "unit_group=${ugroup:-root}"
  echo "unit_current=$unitcur"
  echo "engine_pid=$p"
  echo "engine_user=$euser"
  echo "runs_as_root=$([ "$who" = root ] && echo yes || echo no)"
  echo "target_user=$SUSER"
  echo "user_exists=$user_ok"
  echo "server_dir=$SERVER"
  echo "server_owner=$owner"
  echo "foreign_files=$foreign"
  echo "login_keys=$(su_keyfiles | wc -l)"
  echo "repo_root_owned=$repo"
  echo "db_admin=$db"
  echo "unit_backup=$backup"
  echo "needs_fix=$needs"
  echo "restart_needed=$restart"
}
# put the newest kept unit back (or the one named); the caller reloads
su_restore() {
  local ufile="$SYSD/$UNIT.service" b=${1:-}
  [ -n "$b" ] || b=$(su_backups | tail -n 1)
  [ -n "$b" ] && [ -f "$b" ] || return 1
  cp -p -- "$b" "$ufile.restore.$$" && mv -f -- "$ufile.restore.$$" "$ufile"
}
# fix --restart: the detached part. Warn, stop (the engine saves), chown again (files the root engine wrote meanwhile), start,
# check the new user; the old unit goes back if the engine does not come up as chaos.
su_restart_impl() {
  local secs=$1 b ok=0 p
  b=$(cat "$SUSTATE/pending-backup" 2>/dev/null || true)
  sulog "restart as $SUSER in $secs s (old unit kept as ${b:-none})"
  if [ "$secs" -gt 60 ]; then
    CHAOS_CTL_NO_SUDO=1 "$SELF" broadcast "The server restarts in $secs seconds. Please log out." >/dev/null 2>&1 || true
    sleep $((secs - 30))
    CHAOS_CTL_NO_SUDO=1 "$SELF" broadcast "The server restarts in 30 seconds. Please log out." >/dev/null 2>&1 || true
    sleep 30
  else
    CHAOS_CTL_NO_SUDO=1 "$SELF" broadcast "The server restarts in $secs seconds. Please log out." >/dev/null 2>&1 || true
    sleep "$secs"
  fi
  systemctl stop "$UNIT" || sulog "stop returned an error"
  if ! su_chown; then
    sulog "FAIL: chown after the stop failed; starting the old unit"
    su_restore "$b" && systemctl daemon-reload
    systemctl start "$UNIT"
    sulog "RESULT rolled-back: chown failed"
    return 1
  fi
  systemctl start "$UNIT" || sulog "start returned an error"
  for _ in $(seq 1 60); do
    if systemctl is-active --quiet "$UNIT" && p=$(run_pid) && [ "$(proc_user "$p")" = "$SUSER" ]; then ok=1; break; fi
    sleep 5
  done
  if [ "$ok" = 1 ]; then
    sulog "the server runs as $SUSER (pid $p)"
    sulog "RESULT ok: the server runs as $SUSER"
    return 0
  fi
  sulog "FAIL: the server did not come up as $SUSER in 300 s (systemctl status $UNIT; journalctl -u $UNIT -n 50)"
  if su_restore "$b"; then
    systemctl daemon-reload
    systemctl restart "$UNIT"
    sulog "RESULT rolled-back: the old unit is back and started (the server runs as root again)"
  else
    sulog "RESULT failed: no kept unit to put back"
  fi
  return 1
}
lines_arg() {
  local n=${1:-60}
  num "$n" || die "N must be a number"
  [ "$n" -le 500 ] || n=500
  [ "$n" -ge 1 ] || n=1
  echo "$n"
}

# the last N lines of one of the update logs (update-log, publish-log, site-log; admin app Logs > Updates, O591).
# show_log FILE N WORD MISSING: a missing file or an empty one is a plain sentence and exit 0 (an update that was never run
# is not an error); a log that ends in a GitHub 404 / curl 22 without a reason word gets the private repository hint: the
# update truncates its log at every start, so a failed run leaves only that line (O530: chaos-ctl.sh github-token-status).
show_log() {
  local file=$1 n=$2 word=$3 missing=$4 text
  if [ ! -f "$file" ]; then
    echo "no $word log yet ($file): $missing"
    return 0
  fi
  if [ ! -s "$file" ]; then
    echo "the $word log is empty ($file): a run has just started, or nothing was written yet"
    return 0
  fi
  text=$(tail -n "$n" "$file" 2>&1) || { printf '%s\n' "$text"; return 1; }
  printf '%s\n' "$text"
  case $text in
    *private-repo:*|*token-refused:*|*no-access:*|*no-release:*) return 0 ;;
  esac
  # a 404 only as an HTTP answer (curl 22, "error: 404", "HTTP/2 404", "404 Not Found"), never a number that holds 404
  if printf '%s\n' "$text" | grep -qE 'exit code: 22|curl: \(22\)|error: 404([^0-9]|$)|HTTP/[0-9.]+ 404([^0-9]|$)|(^|[^0-9])404 Not Found'; then
    echo "--"
    echo "hint: GitHub answered 404. If the repository is private, save the token with chaos-ctl.sh github-token-set (admin app: Definir token do GitHub), check it with github-token-status, then run the update again. If it is public, the release or file named above is missing."
  fi
}

# one remote.cmd line; the text is one line of printable characters (the engine checks it again)
spool() {
  local file="$SERVER/remote.cmd" line=$1 max=${2:-300}
  [ -d "$SERVER" ] || die "no server folder $SERVER"
  case $line in *$'\n'*|*$'\r'*) die "one line only" ;; esac
  [ "${#line}" -le "$max" ] || die "too long"
  printf '%s\n' "$line" >> "$file" || die "cannot write $file"
  chown "$(stat -c %U "$SERVER" 2>/dev/null || echo root)" "$file" 2>/dev/null || true
  chmod 0664 "$file" 2>/dev/null || true
  echo "queued: the server runs it within a few seconds (see: chaos-ctl.sh logs)"
}

# one query against the game database ("-": read from stdin); the password goes through a temporary option
# file, never a command line
mysql_q() {
  [ -r "$ENVFILE" ] || die "cannot read $ENVFILE"
  command -v "$MYSQL" >/dev/null 2>&1 || {
    echo "chaos-ctl: mysql-not-found: no database client $MYSQL (set CHAOS_MYSQL in $CONF)" >&2; exit 127; }
  local cnf db rc
  cnf=$(mktemp) || die "no temp file"
  chmod 0600 "$cnf"
  db=$( set -a; . "$ENVFILE"; set +a
    sock=${DBSOCK:-${CHAOS_DB_SOCKET:-}}
    { echo '[client]'
      if [ -n "$sock" ]; then printf 'socket=%s\n' "$sock"
      else printf 'host=%s\nport=%s\n' "${CHAOS_DB_HOST:-127.0.0.1}" "${CHAOS_DB_PORT:-3306}"; fi
      printf 'user=%s\npassword="%s"\n' "${CHAOS_DB_USER:-chaos}" "${CHAOS_DB_PASS:-}"; } > "$cnf"
    echo "${CHAOS_DB_NAME:-chaos}" )
  if [ "$1" = - ]; then "$MYSQL" --defaults-extra-file="$cnf" -N -B "$db"
  else "$MYSQL" --defaults-extra-file="$cnf" -N -B "$db" -e "$1"; fi
  rc=$?
  rm -f "$cnf"
  return $rc
}

# vocation id -> class name, kept in sync with docs/CLASSES.md and server/data/XML/chaos_vocations*.xml (chaos_ctl_test.py
# checks it). 2, 6 and 9 are retired ids (their characters were migrated).
VOCATIONS=(0:None 1:Mystic 3:Ranger 4:Warrior 5:Elementalist 7:Deadeye 8:Juggernaut 10:Illusionist 11:Thief 12:Ninja
  13:Samurai 14:Berserker 15:Beastmaster 17:Monk 18:Shadowfist "19:Iron Sage" 20:Necromancer 21:Lich "22:Bone Lord"
  23:Templar 24:Inquisitor 25:Sentinel)
voc_case() {
  local v sql="CASE $1"
  for v in "${VOCATIONS[@]}"; do sql+=" WHEN ${v%%:*} THEN '${v#*:}'"; done
  printf '%s' "$sql ELSE CONCAT('vocation ', $1) END"
}

# the error report of "errors": runs split at a server start (the Linux kit's "Starting the game server (DATE)" line,
# else the engine's "Loading config" line), Lua errors joined with their next two lines (three when the second ends in
# "called from:", a timer event's error; never past "stack traceback:"), identical entries counted
# the line "errors clear" appends to the log; the error list counts only what comes after it (no word the error
# filters match)
CLEAR_MARK="[chaos-ctl] list cleared by the owner"
error_report() {  # MODE (current|all) MAX SINCE (the unit's start time, the date of the newest run when its line has none)
  tail -n 20000 "$LOG" 2>/dev/null | awk -v mode="$1" -v max="$2" -v since="$3" -v MARK="$CLEAR_MARK" '
    function newrun(label) { nr++; lab[nr] = label; n[nr] = 0 }
    function add(e,   st, k) {
      st = ""
      if (match(e, /^\[?[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9][ T][0-9][0-9]:[0-9][0-9]:[0-9][0-9][^ ]*\]?[ :-]*/)) {
        st = substr(e, RSTART, RLENGTH); e = substr(e, RSTART + RLENGTH)
        gsub(/^\[|[] :-]+$/, "", st)
      }
      k = nr SUBSEP e
      if (!(k in cnt)) { n[nr]++; ord[nr, n[nr]] = e }
      cnt[k]++
      if (st != "") last[k] = st
    }
    function flush() { if (cur != "") add(cur); cur = ""; join = 0 }
    function clear(   i, k) {
      for (i = 1; i <= n[nr]; i++) { k = nr SUBSEP ord[nr, i]; delete cnt[k]; delete last[k] }
      n[nr] = 0; clr = nr
    }
    # whole words only: a boss named deep terror or Terror Bird is no error
    function iserr(l) { return l ~ /Lua Script Error/ || tolower(l) ~ /(^|[^a-z])(errors?|exceptions?|segfault)([^a-z]|$)/ }
    BEGIN { nr = 0; newrun("?"); cur = ""; join = 0; pend = 0; clr = 1 }
    {
      line = $0; sub(/\r$/, "", line)
      if (index(line, MARK) == 1) { flush(); clear(); next }
      if (match(line, /Starting the game server \([0-9][0-9-]* [0-9:]*\)/)) {
        flush(); newrun(substr(line, RSTART + 26, RLENGTH - 27)); pend = 50; next
      }
      if (line ~ /Loading config/) { flush(); if (pend > 0) pend = 0; else newrun("?"); next }
      if (pend > 0) pend--
      if (join > 0) {
        if (line ~ /^[[:space:]]*$/ || line ~ /^[[:space:]]*stack traceback:/ || iserr(line)) flush()
        else {
          # a timer or callback error names its caller first ("in a timer event called from:", "(Unknown
          # scriptfile)"): one more line, so the message itself is kept
          if (line ~ /called from:[[:space:]]*$/) join++
          cur = cur " | " line; join--; if (join == 0) flush(); next
        }
      }
      if (line ~ /Lua Script Error/) { cur = line; join = 2; next }
      if (iserr(line)) add(line)
    }
    END {
      flush()
      first = (mode == "all") ? clr : nr
      older = 0
      for (r = clr; r < nr; r++) if (n[r] > 0) older++
      for (r = first; r <= nr; r++) {
        if (r == first && r < nr && n[r] == 0) continue
        l = lab[r]
        if (r == nr && r > 1 && l == "?" && since != "") l = since
        if (l == "?") l = "unknown"
        printf "@run %s%s\n", l, (r == nr ? " current" : "")
        i = (n[r] > max) ? n[r] - max + 1 : 1
        for (; i <= n[r]; i++) {
          e = ord[r, i]; k = r SUBSEP e
          printf "%dx %s%s\n", cnt[k], e, ((k in last) ? " [" last[k] "]" : "")
        }
      }
      if (mode != "all") printf "@older %d\n", older
    }'
}

# a chaos-* unit name, as the owner may name it (chaos-helpai, chaos-backup.timer); the configured game unit too
# the chaos-* units, the game unit, and the web server units (restart after a PHP update)
WEB_UNITS='apache2 nginx'
unit_ok() {
  [[ $1 =~ ^chaos-[a-z0-9-]{1,40}(\.service|\.timer)?$ ]] || [ "$1" = "$UNIT" ] \
    || [[ $1 =~ ^(apache2|nginx|php[0-9.]{1,6}-fpm)(\.service)?$ ]]
}

# ---- Discord bot for bug reports and patch notes (discord-bot command; server/deploy/discord_bot/)
BOTUSER=$(setting CHAOS_BOT_USER chaosbot)
BOTENV=$(setting CHAOS_BOT_ENV /etc/chaos/discord-bot.env)
BOTDIR=$(setting CHAOS_BOT_DIR "$ROOT/discord-bot")
BOTDATA=$(setting CHAOS_BOT_DATA /var/lib/chaos/discord-bot)
BOTLOG=$(setting CHAOS_BOT_LOG /var/log/chaos/discord-bot.log)
BOTPY=$(setting CHAOS_BOT_PYTHON python3)
BOTUNIT=chaos-discordbot
BOT_REQUIRED="DISCORD_TOKEN ANTHROPIC_API_KEY DISCORD_OWNER_ID DISCORD_BUGS_CHANNEL_ID DISCORD_PATCH_CHANNEL_ID"
BOT_KEYS="$BOT_REQUIRED DISCORD_SUGGESTIONS_CHANNEL_ID DISCORD_GUILD_ID DISCORD_ADMIN_ROLE_ID DISCORD_BOT_MODEL DISCORD_BOT_PATCH_AUTO DISCORD_BOT_SITE_URL"
BOTSYNC=chaos-discordbot-sync
# whether KEY has a non-empty value in the bot's env file (the value is never printed)
bot_has() { grep -q -- "^$1=[^[:space:]]" "$BOTENV" 2>/dev/null; }
# tokens and API keys in a line of output are masked
bot_redact() {
  sed -E 's#[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{25,}#***#g; s#sk-ant-[A-Za-z0-9_-]+#sk-ant-***#g'
}
# feedback_discord.py on the bot's store (chaos-ctl.sh feedback / feedback-close): the script goes on stdin, so the
# bot's user needs no read access to the repository; as root it runs as that user, so the WAL files keep their owner
bot_feedback() {
  local fd="$REPO/server/tools/feedback_discord.py"
  [ -r "$fd" ] || { echo "no $fd" >&2; return 2; }
  if [ "$(id -u)" = 0 ] && id "$BOTUSER" >/dev/null 2>&1; then
    runuser -u "$BOTUSER" -- python3 -I - "$@" < "$fd"
  else
    python3 -I - "$@" < "$fd"
  fi
}
# the value on stdin fits the setting NAME (a pattern per name)
bot_value_ok() {
  case $1 in
    DISCORD_TOKEN) [[ $2 =~ ^[A-Za-z0-9._-]{20,200}$ ]] ;;
    ANTHROPIC_API_KEY) [[ $2 =~ ^sk-ant-[A-Za-z0-9_-]{20,300}$ ]] ;;
    DISCORD_BOT_MODEL) [[ $2 =~ ^[A-Za-z0-9._-]{3,60}$ ]] ;;
    DISCORD_BOT_PATCH_AUTO) [[ $2 =~ ^(preview|publish|off)$ ]] ;;
    DISCORD_BOT_SITE_URL) [ ${#2} -le 200 ] && [[ $2 =~ ^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$ ]] ;;
    *) [[ $2 =~ ^[0-9]{5,25}$ ]] ;;
  esac
}
bot_unit_text() {
  sed -e "s#/opt/chaos/discord-bot#$BOTDIR#g; s#/var/lib/chaos/discord-bot#$BOTDATA#g; s#/etc/chaos/discord-bot.env#$BOTENV#g" \
      -e "s#/var/log/chaos/discord-bot.log#$BOTLOG#g; s#^User=chaosbot#User=$BOTUSER#; s#^Group=chaosbot#Group=$BOTGROUP#" \
      "$REPO/server/deploy/$BOTUNIT.service"
}
# the root side of the bot (O385): unit or timer text with the real paths
bot_sync_text() {
  sed -e "s#/opt/chaos/discord-bot#$BOTDIR#g; s#/var/lib/chaos/discord-bot#$BOTDATA#g; s#/opt/chaos/repo#$REPO#g" \
      -e "s#/opt/chaos/server/data#$SERVER/data#g; s#/var/log/chaos#$(dirname "$BOTLOG")#g" \
      -e "s#/var/www/chaos#$(setting CHAOS_SITE_DIR /var/www/chaos)#g; s#/var/lib/chaos/kit-update/state#$FSDEPLOY#g" \
      "$REPO/server/deploy/$BOTSYNC.$1"
}
# changes.json and the patch note copy, now (the timer does it every 5 minutes); prints its lines
bot_sync_now() {
  local sd=() bsite
  [ -d "$SERVER/data" ] && sd=(--server-data "$SERVER/data")
  # O552: the launcher pictures of the patch notes into the site's assets/launcher (when the site is installed)
  bsite=$(setting CHAOS_SITE_DIR /var/www/chaos)
  [ -d "$bsite/plugins/chaos/assets" ] && sd+=(--site-launcher "$bsite/plugins/chaos/assets/launcher")
  python3 -I "$BOTDIR/app/changes_export.py" sync --repo "$REPO" --data "$BOTDATA" "${sd[@]}" --state "$FSDEPLOY"
}

# Queue a Discord DM in $BOTDATA/outbox and return 0 ONLY when the file is actually installed there.
# Usage: bot_dm_checked PREFIX TITLE BODY [TMPDIR]
bot_dm_checked() {
  local pref=$1 title=$2 body=$3 tdir=${4:-} box="$BOTDATA/outbox" grp f dst
  if [ ! -d "$BOTDATA" ]; then
    echo "bot_dm_checked: outbox parent missing ($BOTDATA)" >&2
    return 1
  fi
  if ! id "$BOTUSER" >/dev/null 2>&1; then
    echo "bot_dm_checked: bot user missing ($BOTUSER)" >&2
    return 1
  fi
  grp=$(id -gn "$BOTUSER" 2>/dev/null) || { echo "bot_dm_checked: cannot resolve group for $BOTUSER" >&2; return 1; }
  if ! install -d -m 0750 -o "$BOTUSER" -g "$grp" "$box" 2>/dev/null; then
    echo "bot_dm_checked: cannot prepare outbox ($box)" >&2
    return 1
  fi
  if [ -n "$tdir" ] && [ -d "$tdir" ]; then
    f=$(mktemp "$tdir/dm.XXXXXX" 2>/dev/null) || { echo "bot_dm_checked: cannot create temp file in $tdir" >&2; return 1; }
  else
    f=$(mktemp 2>/dev/null) || { echo "bot_dm_checked: cannot create temp file" >&2; return 1; }
  fi
  if ! printf '**%s**\n%s\n' "$title" "$body" > "$f" 2>/dev/null; then
    rm -f "$f"
    echo "bot_dm_checked: cannot write message temp file" >&2
    return 1
  fi
  dst="$box/${pref}-$(date +%Y%m%d-%H%M%S)-$$-$RANDOM.md"
  if ! install -m 0640 -o "$BOTUSER" -g "$grp" "$f" "$dst" 2>/dev/null; then
    rm -f "$f"
    echo "bot_dm_checked: cannot write to outbox ($dst)" >&2
    return 1
  fi
  rm -f "$f"
  return 0
}

# ---- Ember, the AI of the Help channel (help-ai commands; server/tools/helpai.py)
HAUNIT=chaos-helpai
HAENV=$(setting CHAOS_HELPAI_ENV /etc/chaos/helpai.env)
HAVENV=$(setting CHAOS_HELPAI_VENV "$ROOT/helpai-venv")
HALOG=$(setting CHAOS_HELPAI_LOG /var/log/chaos/helpai.log)
helpai_has_key() { grep -q '^CHAOS_ANTHROPIC_API_KEY=[^[:space:]]' "$HAENV" 2>/dev/null; }
# the kit's start-server.sh runs Ember itself when chaos.env has the key: a second one would take its questions
helpai_kit_key() { [ -n "$KIT" ] && grep -Eq '^[[:space:]]*(export[[:space:]]+)?CHAOS_ANTHROPIC_API_KEY=[^[:space:]]' "$ENVFILE" 2>/dev/null; }
# the key ($1, empty removes it) into $HAENV; the other lines stay; mode 600; the key is on no command line
helpai_write_key() {
  local tmp
  install -d -m 0755 "$(dirname "$HAENV")" || return 1
  tmp=$(mktemp "$HAENV.XXXXXX") || return 1
  chmod 0600 "$tmp" || { rm -f "$tmp"; return 1; }
  if ! { grep -v '^CHAOS_ANTHROPIC_API_KEY=' "$HAENV" 2>/dev/null || true
         [ -z "$1" ] || printf 'CHAOS_ANTHROPIC_API_KEY=%s\n' "$1"; } > "$tmp"; then rm -f "$tmp"; return 1; fi
  mv -f -- "$tmp" "$HAENV" || { rm -f "$tmp"; return 1; }
}
# the unit with the real paths, the server's user and the game's unit name; helpai_unit_text USER GROUP TOOLS_DIR
helpai_unit_text() {
  sed -e "s#/opt/chaos/helpai-venv#$HAVENV#g; s#/opt/chaos/repo/server/tools#$3#g; s#/opt/chaos/server#$SERVER#g" \
      -e "s#/etc/chaos/helpai.env#$HAENV#g; s#/var/log/chaos/helpai.log#$HALOG#g; s#chaos-server\.service#${UNIT%.service}.service#g" \
      -e "s#^User=chaos\$#User=$1#; s#^Group=chaos\$#Group=$2#" "$REPO/server/deploy/$HAUNIT.service"
}
helpai_json() { sed -n "s/.*\"$2\": *\"\{0,1\}\([A-Za-z0-9.-]*\).*/\1/p" "$SERVER/$1" 2>/dev/null | head -n 1; }

# ---- Discord announcements (discord-* commands): CHAOS_DISCORD_WEBHOOK_<CHANNEL> lines of $DENV, mode 600
DENV=$(setting CHAOS_DISCORD_ENV /etc/chaos/discord.env)
DLOG=$(setting CHAOS_DISCORD_LOG /var/log/chaos/discord.log)
DUSER=$(setting CHAOS_DISCORD_USER www-data)
DGROUP=$(setting CHAOS_DISCORD_GROUP "$DUSER")
DLROT=$(setting CHAOS_LOGROTATE_FILE /etc/logrotate.d/chaos)
DISCORD_CHANNELS="records bosses players announce status bazaar drops default"
DISCORD_RE='^https://(discord\.com|discordapp\.com|canary\.discord\.com|ptb\.discord\.com)/api/webhooks/[0-9]{5,25}/[A-Za-z0-9_-]{20,100}$'
discord_channel_ok() { local c; for c in $DISCORD_CHANNELS; do [ "$c" = "$1" ] && return 0; done; return 1; }
# the URL of one channel from $DENV, only when it passes the same check as discord-set; else nothing
discord_url() {
  local up u
  up=$(printf '%s' "$1" | tr '[:lower:]' '[:upper:]')
  u=$(sed -n "s/^CHAOS_DISCORD_WEBHOOK_$up=//p" "$DENV" 2>/dev/null | head -n 1)
  u=${u%$'\r'}
  [[ $u =~ $DISCORD_RE ]] && printf '%s' "$u"
  return 0
}
discord_configured() { local c; for c in $DISCORD_CHANNELS; do [ -z "$(discord_url "$c")" ] || echo "$c"; done; }
# a webhook URL in a line of output shows its id only: the token is masked
discord_redact() { sed -E 's#(/api/webhooks/[0-9]+/)[A-Za-z0-9_-]+#\1***#g'; }
# $DENV exists (mode 600, owner www-data) and has CHAOS_SITE_URL (from the site's own setting) when it can
discord_prepare_env() {
  local real site senv
  real=$(readlink -m -- "$DENV") || return 1
  if [ ! -e "$real" ]; then
    install -d -m 0755 "$(dirname "$real")" || return 1
    install -m 600 -o "$DUSER" -g "$DGROUP" /dev/null "$real" || return 1
  fi
  chmod 0600 "$real" 2>/dev/null || true
  if ! grep -q '^CHAOS_SITE_URL=' "$real" 2>/dev/null; then
    senv=$(setting CHAOS_SITE_ENV /etc/chaos/site.env)
    site=$(sed -n 's/^CHAOS_SITE_URL=\([^ #]*\).*/\1/p' "$senv" 2>/dev/null | head -n 1)
    site=${site%/}
    if [[ $site =~ ^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?$ ]]; then
      # a hand-edited file may end without a newline: never glue the line onto the last webhook
      if [ -s "$real" ] && [ -n "$(tail -c 1 "$real")" ]; then echo >> "$real" || return 1; fi
      printf 'CHAOS_SITE_URL=%s\n' "$site" >> "$real" || return 1
    fi
  fi
  return 0
}

# ---- Donations (pay-* commands, O413; docs/PAYMENTS.md, website/README.md "Donations"): the settings in $PENV, mode 640
# root:www-data (the web server reads them for the webhook, the worker through its unit). Values come in on stdin only.
PENV=$(setting CHAOS_PAY_ENV /etc/chaos/payments.env)
PUSER=$(setting CHAOS_PAY_USER root)
PGROUP=$(setting CHAOS_PAY_GROUP www-data)
PWLOG=$(setting CHAOS_PAYWORKER_LOG /var/log/chaos/payworker.log)
PUNIT=chaos-payworker
# the settings pay-set writes; the payer salt is made by pay-set itself, once, and never typed
PAY_KEYS="CHAOS_PAY_PIX_PROVIDER CHAOS_PAY_PAYPAL_PROVIDER CHAOS_PAY_SITE_URL CHAOS_PAY_PAYER_EMAIL CHAOS_MP_ACCESS_TOKEN \
CHAOS_MP_WEBHOOK_SECRET CHAOS_PAYPAL_CLIENT_ID CHAOS_PAYPAL_CLIENT_SECRET CHAOS_PAYPAL_WEBHOOK_ID CHAOS_PAYPAL_ENV \
CHAOS_PAYPAL_CATEGORY"
# the value on stdin fits the setting NAME (the Android card checks the same patterns: PayInfo.java)
pay_value_ok() {
  case $1 in
    CHAOS_PAY_PIX_PROVIDER) [[ $2 =~ ^(mercadopago|off)$ ]] ;;
    CHAOS_PAY_PAYPAL_PROVIDER) [[ $2 =~ ^(paypal|off)$ ]] ;;
    CHAOS_PAY_SITE_URL) [[ $2 =~ ^https://[A-Za-z0-9]([A-Za-z0-9.-]{0,250}[A-Za-z0-9])?(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]{0,200})?$ ]] ;;
    CHAOS_PAY_PAYER_EMAIL) [[ $2 =~ ^[A-Za-z0-9._%+{}-]{1,64}@[A-Za-z0-9-]{1,63}(\.[A-Za-z0-9-]{1,63}){0,8}\.[A-Za-z]{2,24}$ ]] ;;
    CHAOS_MP_ACCESS_TOKEN) [[ $2 =~ ^(APP_USR|TEST)-[A-Za-z0-9-]{20,250}$ ]] ;;
    CHAOS_MP_WEBHOOK_SECRET) [[ $2 =~ ^[A-Za-z0-9_-]{16,200}$ ]] ;;
    CHAOS_PAYPAL_CLIENT_ID|CHAOS_PAYPAL_CLIENT_SECRET) [[ $2 =~ ^[A-Za-z0-9_-]{20,200}$ ]] ;;
    CHAOS_PAYPAL_WEBHOOK_ID) [[ $2 =~ ^[A-Za-z0-9]{8,40}$ ]] ;;
    CHAOS_PAYPAL_ENV) [[ $2 =~ ^(sandbox|live)$ ]] ;;
    CHAOS_PAYPAL_CATEGORY) [[ $2 =~ ^(DONATION|DIGITAL_GOODS)$ ]] ;;
    *) return 1 ;;
  esac
}
# the value of KEY in $PENV (the last line wins, as in the PHP reader; quotes around it removed). Only ever kept in a
# variable of this script, never printed
pay_get() {
  local v
  v=$(sed -n "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*//p" "$PENV" 2>/dev/null | tail -n 1)
  v=${v%$'\r'}
  v=${v%"${v##*[![:space:]]}"}
  if [[ $v =~ ^\"(.*)\"$ ]] || [[ $v =~ ^\'(.*)\'$ ]]; then v=${BASH_REMATCH[1]}; else v=${v%%[[:space:]]#*}; fi
  printf '%s' "$v"
}
pay_has() { [ -n "$(pay_get "$1")" ]; }
# the site's public address (CHAOS_PAY_SITE_URL, else CHAOS_SITE_URL of the site settings), without the last /
pay_site() {
  local s senv
  s=$(pay_get CHAOS_PAY_SITE_URL)
  if [ -z "$s" ]; then
    senv=$(setting CHAOS_SITE_ENV /etc/chaos/site.env)
    s=$(sed -n 's/^CHAOS_SITE_URL=\([^ #]*\).*/\1/p' "$senv" 2>/dev/null | tail -n 1)
  fi
  s=${s%$'\r'}
  s=${s%/}
  [[ $s =~ ^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$ ]] && printf '%s' "$s"
  return 0
}
# e-mails, Mercado Pago tokens, bearer tokens and long ids in a log line are masked
pay_redact() {
  sed -E 's#(APP_USR|TEST)-[A-Za-z0-9-]+#\1-***#g; s#[A-Za-z0-9._%+{}-]+@[A-Za-z0-9.-]+#***@***#g' \
    | sed -E 's#(Bearer|Basic) [A-Za-z0-9._~+/=-]+#\1 ***#g; s#[A-Za-z0-9_-]{40,}#***#g'
}
# KEY=VALUE replaces the first KEY= line of $PENV in place (comments and order kept), later KEY= lines go, or it is
# appended. The value stays in this shell (printf is a builtin): never on a command line.
pay_write() {
  local key=$1 val=$2 real tmp line seen=0
  real=$(readlink -m -- "$PENV") || return 1
  tmp=$(mktemp "$real.XXXXXX") || return 1
  chmod 0640 "$tmp"
  {
    while IFS= read -r line || [ -n "$line" ]; do
      if [[ $line == "$key="* ]]; then
        [ "$seen" -eq 1 ] || printf '%s=%s\n' "$key" "$val"
        seen=1
      else
        printf '%s\n' "$line"
      fi
    done < "$real"
    [ "$seen" -eq 1 ] || printf '%s=%s\n' "$key" "$val"
  } > "$tmp" || { rm -f "$tmp"; return 1; }
  chown "$PUSER:$PGROUP" -- "$tmp" 2>/dev/null || chown --reference="$real" -- "$tmp" 2>/dev/null || true
  mv -f -- "$tmp" "$real" || { rm -f "$tmp"; return 1; }
}
# $PENV exists (from the example when missing), mode 640, owner $PUSER:$PGROUP, and has a payer salt (made here, once)
pay_prepare_env() {
  local real ex salt
  real=$(readlink -m -- "$PENV") || return 1
  if [ ! -e "$real" ]; then
    install -d -m 0755 "$(dirname "$real")" || return 1
    install -m 640 -o "$PUSER" -g "$PGROUP" /dev/null "$real" || return 1
    ex="$REPO/website/payments.env.example"
    if [ -f "$ex" ]; then
      cat "$ex" > "$real" || return 1
    else
      printf 'CHAOS_PAY_PIX_PROVIDER=off\nCHAOS_PAY_PAYPAL_PROVIDER=off\nCHAOS_PAYPAL_ENV=sandbox\n' > "$real" || return 1
    fi
    echo "settings file: created $PENV (mode 640 $PUSER:$PGROUP)"
  fi
  chmod 0640 "$real" 2>/dev/null || return 1
  chown "$PUSER:$PGROUP" -- "$real" 2>/dev/null || true
  if ! pay_has CHAOS_PAY_PAYER_SALT; then
    salt=$(head -c 36 /dev/urandom | base64 | tr '+/' '-_' | tr -d '\n=')
    [ "${#salt}" -ge 40 ] || return 1
    pay_write CHAOS_PAY_PAYER_SALT "$salt" || return 1
    unset salt
    echo "payer salt: made once at random (CHAOS_PAY_PAYER_SALT; keep it)"
  fi
  return 0
}
# the worker unit with the real paths (site folder, settings file, log)
pay_unit_text() {
  local site
  site=$(setting CHAOS_SITE_DIR /var/www/chaos)
  sed -e "s#/var/www/chaos#$site#g; s#/etc/chaos/payments.env#$PENV#g; s#/var/log/chaos/payworker.log#$PWLOG#g" \
      -e "s#^ReadWritePaths=/var/log/chaos\$#ReadWritePaths=$(dirname "$PWLOG")#" \
      "$REPO/server/deploy/$PUNIT.service"
}

# ---- Login with Google or Discord (oauth-* commands, O903; server/README.md "Login with Google or Discord (O903)"):
# the client ids and secrets in $OENV, mode 640 root:www-data (the website reads them; never the repository, the web root
# or the game client). Values come in on stdin only and are never printed.
OENV=$(setting CHAOS_OAUTH_ENV /etc/chaos/oauth.env)
OUSER=$(setting CHAOS_OAUTH_USER root)
OGROUP=$(setting CHAOS_OAUTH_GROUP www-data)
# the patterns of the website (plugins/chaos/oauth_lib.php chaos_oauth_meta) and of the admin app (OAuthInfo.java)
oauth_value_ok() {
  case $1 in
    CHAOS_OAUTH_GOOGLE_CLIENT_ID) [[ $2 =~ ^[0-9]{4,30}-[a-z0-9]{8,64}\.apps\.googleusercontent\.com$ ]] ;;
    CHAOS_OAUTH_GOOGLE_CLIENT_SECRET) [[ $2 =~ ^[A-Za-z0-9_-]{20,100}$ ]] ;;
    CHAOS_OAUTH_DISCORD_CLIENT_ID) [[ $2 =~ ^[0-9]{15,22}$ ]] ;;
    CHAOS_OAUTH_DISCORD_CLIENT_SECRET) [[ $2 =~ ^[A-Za-z0-9_-]{24,64}$ ]] ;;
    CHAOS_OAUTH_SITE_URL) [[ $2 =~ ^https://[A-Za-z0-9]([A-Za-z0-9.-]{0,250}[A-Za-z0-9])?(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]{0,200})?$ ]] ;;
    *) return 1 ;;
  esac
}
# the value of KEY in $OENV (the last line wins; quotes removed); only ever kept in a variable, never printed
oauth_get() {
  local v
  v=$(sed -n "s/^[[:space:]]*\(export[[:space:]]\+\)\?$1[[:space:]]*=[[:space:]]*//p" "$OENV" 2>/dev/null | tail -n 1)
  v=${v%$'\r'}
  v=${v%"${v##*[![:space:]]}"}
  if [[ $v =~ ^\"(.*)\"$ ]] || [[ $v =~ ^\'(.*)\'$ ]]; then v=${BASH_REMATCH[1]}; else v=${v%%[[:space:]]#*}; fi
  printf '%s' "$v"
}
oauth_has() { [ -n "$(oauth_get "$1")" ]; }
# the site's public address (CHAOS_OAUTH_SITE_URL, else CHAOS_SITE_URL of the site settings), without the last /
oauth_site() {
  local s senv
  s=$(oauth_get CHAOS_OAUTH_SITE_URL)
  if [ -z "$s" ]; then
    senv=$(setting CHAOS_SITE_ENV /etc/chaos/site.env)
    s=$(sed -n 's/^CHAOS_SITE_URL=\([^ #]*\).*/\1/p' "$senv" 2>/dev/null | tail -n 1)
  fi
  s=${s%$'\r'}
  s=${s%/}
  [[ $s =~ ^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$ ]] && printf '%s' "$s"
  return 0
}
# KEY=VALUE replaces the first KEY= line of $OENV in place, later KEY= lines go, or it is appended (printf is a
# builtin: the value is never on a command line)
oauth_write() {
  local key=$1 val=$2 real tmp line seen=0
  real=$(readlink -m -- "$OENV") || return 1
  tmp=$(mktemp "$real.XXXXXX") || return 1
  chmod 0640 "$tmp"
  {
    while IFS= read -r line || [ -n "$line" ]; do
      if [[ $line == "$key="* ]]; then
        [ "$seen" -eq 1 ] || printf '%s=%s\n' "$key" "$val"
        seen=1
      else
        printf '%s\n' "$line"
      fi
    done < "$real"
    [ "$seen" -eq 1 ] || printf '%s=%s\n' "$key" "$val"
  } > "$tmp" || { rm -f "$tmp"; return 1; }
  chown "$OUSER:$OGROUP" -- "$tmp" 2>/dev/null || chown --reference="$real" -- "$tmp" 2>/dev/null || true
  mv -f -- "$tmp" "$real" || { rm -f "$tmp"; return 1; }
}
# $OENV exists, mode 640, owner $OUSER:$OGROUP
oauth_prepare_env() {
  local real
  real=$(readlink -m -- "$OENV") || return 1
  if [ ! -e "$real" ]; then
    install -d -m 0755 "$(dirname "$real")" || return 1
    install -m 640 -o "$OUSER" -g "$OGROUP" /dev/null "$real" 2>/dev/null || install -m 640 /dev/null "$real" || return 1
    printf '# Login with Google or Discord (O903): written by chaos-ctl.sh oauth-set; mode 640 root:www-data.\n' > "$real" || return 1
    echo "settings file: created $OENV (mode 640 $OUSER:$OGROUP)"
  fi
  chmod 0640 "$real" 2>/dev/null || return 1
  chown "$OUSER:$OGROUP" -- "$real" 2>/dev/null || true
  return 0
}

# ---- tester bots (server/README.md "Tester bots")
HELPER_FILES=(zz_tester_helper.lua zz_tester_helper_core.lua)
testers_pid() {
  local p
  [ -r "$TSTATE/run.pid" ] || return 1
  p=$(head -c 20 "$TSTATE/run.pid" | tr -dc 0-9)
  [ -n "$p" ] && kill -0 "$p" 2>/dev/null || return 1
  echo "$p"
}
# the version of the helper file in the repo (HELPER_VERSION in tester_helper.lua)
helper_version() {
  sed -n 's/^HELPER_VERSION = \([0-9][0-9]*\).*/\1/p' "$REPO/server/tools/tester_helper.lua" 2>/dev/null | head -n 1
}
# the helper of the repo's version printed "[tester-helper] running vN" after the newest server start in the log
# (an older copy prints no version, so a server that still runs it counts as not loaded)
helper_loaded() {
  local want
  want=$(helper_version)
  tail -n 50000 "$LOG" 2>/dev/null | awk -v want="$want" '
    /Starting the game server \(|Loading config/ { start = NR }
    index($0, "[tester-helper] running v" want " ") { run = NR }
    END { exit !(run > start) }'
}
dev_key_on() {
  [ -r "$SERVER/config.lua" ] && sed 's/--.*//' "$SERVER/config.lua" \
    | grep -Eqi '^[[:space:]]*clientGuardAllowDevKey[[:space:]]*=[[:space:]]*true'
}
# the client key file: a plain file of root (or the user running this), no rights for group or others
key_file_ok() {
  local meta
  if [ ! -f "$TKEY" ] || [ -L "$TKEY" ]; then
    # shellcheck disable=SC2016
    die "no client key file $TKEY. Create it as root (server/README.md \"Tester bots\"):" \
      'sudo bash -c '"'"'umask 077; read -rsp "client key: " K; echo; printf "%s\n" "$K" > '"$TKEY'"
  fi
  meta=$(stat -c '%u %a' "$TKEY") || die "cannot read $TKEY"
  [ "${meta% *}" = 0 ] || [ "${meta% *}" = "$(id -u)" ] || die "$TKEY is not owned by root"
  (( (8#${meta#* } & 8#077) == 0 )) || die "$TKEY is readable by group or others (chmod 600 $TKEY)"
}
remove_helper() {
  local f
  for f in "${HELPER_FILES[@]}"; do rm -f "$SERVER/data/scripts/$f"; done
}
# testers count as players (O797, server/README.md "Tester bots"): the switch file holds the Unix time it ends. The engine
# (src-patch 0097) and testers_core.lua read it within 5 seconds; no file, a time past or one more than 13 h ahead is off.
COUNTED_MAX_S=$((13 * 3600))
counted_file() { echo "$SERVER/data/chaos_testers_counted"; }
# the end time while the switch is on, else nothing (exit 1)
counted_until() {
  local f u now
  f=$(counted_file)
  [ -r "$f" ] || return 1
  u=$(head -c 64 "$f" | tr -d '[:space:]')
  [[ "$u" =~ ^[0-9]{1,12}$ ]] || return 1
  now=$(date +%s)
  { [ "$u" -gt "$now" ] && [ $((u - now)) -le "$COUNTED_MAX_S" ]; } || return 1
  echo "$u"
}
# writes the end time (now + SECONDS)
counted_write() {
  local f own
  f=$(counted_file)
  [ -d "$SERVER/data" ] || die "no $SERVER/data"
  own=$(stat -c %U "$SERVER" 2>/dev/null || echo root)
  printf '%s\n' "$(( $(date +%s) + $1 ))" > "$f.tmp" || die "cannot write $f"
  chmod 0644 "$f.tmp"; chown "$own" "$f.tmp" 2>/dev/null || true
  mv -f "$f.tmp" "$f" || die "cannot write $f"
}
counted_clear() { rm -f "$(counted_file)" "$TSTATE/counted_by_run"; }
# key=value lines and one line in pt-BR for the owner
counted_status() {
  local u left
  if u=$(counted_until); then
    left=$(( u - $(date +%s) ))
    echo counted=on
    echo "counted_until=$(date -d "@$u" '+%F %T' 2>/dev/null)"
    echo "counted_left_min=$(( (left + 59) / 60 ))"
    echo "Contar como jogadores: LIGADO, faltam $(( left / 3600 )) h $(( (left % 3600 + 59) / 60 )) min (até $(date -d "@$u" '+%d/%m %H:%M' 2>/dev/null)). Os testers contam como jogadores online; o recorde, a fila e as métricas nunca."
  else
    echo counted=off
    echo "Contar como jogadores: desligado (os testers não contam como jogadores online)."
  fi
}
# testers.py with the database settings of the env file (never on a command line)
testers_py() {
  local py="$REPO/server/tools/testers.py"
  [ -r "$py" ] || die "no $py"
  ( set -a; . "$ENVFILE"
    [ -n "$DBSOCK" ] && CHAOS_DB_SOCKET=$DBSOCK
    CHAOS_MYSQL=$MYSQL
    set +a; exec python3 -I "$py" "$@" )
}

# ---- the live state of the bots, for the staff's bot map (server/README.md "Bot live map (O727)")
# the folder of the bots' state files (data/chaos_botlive): made readable for the web server
live_dir_ready() {
  mkdir -p "$BLIVE" && chmod 0755 "$BLIVE"
}
# the files of one kind of bot (src py: tester bots, src cs: journey bots) leave with the bots; a file the bots could not remove goes stale
# on the page by itself (2 minutes grey, 10 minutes dropped)
live_dir_clear() {
  local f
  [ -d "$BLIVE" ] || return 0
  for f in "$BLIVE"/tester-*.json; do
    if [ ! -f "$f" ] || [ -L "$f" ]; then continue; fi
    grep -q "\"src\":\"$1\"" "$f" 2>/dev/null && rm -f "$f"
  done
  return 0
}

# ---- journey bots (server/README.md "Journey bots (O542)")
journey_pids() {
  local f p ok=1
  for f in "$JSTATE"/bot-*.pid; do
    [ -r "$f" ] || continue
    p=$(head -c 20 "$f" | tr -dc 0-9)
    if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then echo "$p"; ok=0; fi
  done
  return $ok
}
journey_py() {
  ( set -a; . "$ENVFILE"
    [ -n "$DBSOCK" ] && CHAOS_DB_SOCKET=$DBSOCK
    CHAOS_MYSQL=$MYSQL
    set +a; exec python3 -I "$REPO/server/tools/journey_setup.py" "$@" )
}
# the bot program: a published Core.LiveCheck (CHAOS_JOURNEY_DLL); built from the repo with dotnet when it is missing
journey_dll() {
  [ -r "$JDLL" ] && return 0
  command -v dotnet >/dev/null 2>&1 || die "journey-binary-missing: no $JDLL and no dotnet to build it (dotnet publish -c Release -o $(dirname "$JDLL") $REPO/unity/Core.LiveCheck)"
  echo "building the journey bot program (dotnet publish)"
  dotnet publish -c Release -o "$(dirname "$JDLL")" "$REPO/unity/Core.LiveCheck" >/dev/null 2>&1 || die "journey-build-failed: dotnet publish of $REPO/unity/Core.LiveCheck"
  [ -r "$JDLL" ] || die "journey-build-failed: no $JDLL after the build"
}

# ---- live spectator (server/README.md "Live spectator")
SPTOOL="$REPO/server/tools/spectate_render.py"
# one JSON answer line for the app, then exit
sp_fail() { printf '{"ok":false,"error":"%s","message":"%s"}\n' "$1" "$2"; exit "${3:-1}"; }
sp_log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*"; }
spg() { chaos_gh_git -C "$REPO" -c safe.directory="$REPO" "$@"; }
# the state folder (lock, renewal time, the dat index), root only
sp_state() { { mkdir -p "$SPSTATE" && chmod 0700 "$SPSTATE"; } || die "cannot create $SPSTATE"; }
# the cast port: CHAOS_CAST_PORT, else the last castPort line of the server's config.lua (digits only)
cast_port() {
  local p
  p=$(setting CHAOS_CAST_PORT "")
  if [ -z "$p" ] && [ -r "$SERVER/config.lua" ]; then
    p=$(sed -n 's/^[[:space:]]*castPort[[:space:]]*=[[:space:]]*\([0-9]\{1,5\}\)[[:space:]]*\(--.*\)\{0,1\}$/\1/p' \
      "$SERVER/config.lua" | tail -n 1)
  fi
  printf '%s' "$p"
}
# the pair archive of SPBRANCH into SPPAIR (fetch-now; the background fetch runs this too)
pair_fetch() {
  local work p parts=()
  { [[ $SPBRANCH =~ ^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$ ]] && [[ $SPBRANCH != *..* ]]; } || die "bad CHAOS_PAIR_BRANCH"
  [ -r "$SPTOOL" ] || die "no $SPTOOL (CHAOS_REPO)"
  spg rev-parse --git-dir >/dev/null 2>&1 || die "no git checkout at $REPO (CHAOS_REPO)"
  sp_state
  exec 8> "$SPSTATE/fetch.lock"
  flock -n 8 || die "a pair fetch is running (chaos-ctl.sh spectate-pair log)"
  sp_log "fetching $SPBRANCH (shallow, without the contents of its other files)"
  if ! spg fetch --quiet --depth=1 --filter=blob:none origin "+refs/heads/$SPBRANCH:refs/remotes/origin/$SPBRANCH"; then
    spwhy=$(chaos_gh_git_why "$GH_REPO") || spwhy=""
    die "git fetch of $SPBRANCH failed${spwhy:+ ($spwhy)} (does the checkout's origin reach it?)"
  fi
  work=$(mktemp -d "$WORKDIR/chaos-pair.XXXXXX") || die "no work folder in $WORKDIR"
  spg cat-file blob "origin/$SPBRANCH:SHA256SUMS.parts" > "$work/SHA256SUMS.parts" \
    || { rm -rf "$work"; die "$SPBRANCH has no SHA256SUMS.parts"; }
  while IFS= read -r p; do
    [[ $p =~ ^things/things-1098\.tar\.xz\.part[A-Za-z0-9]{1,8}$ ]] || continue
    spg cat-file blob "origin/$SPBRANCH:$p" > "$work/${p#things/}" || { rm -rf "$work"; die "cannot read $p"; }
    parts+=("$work/${p#things/}")
  done < <(spg ls-tree --name-only "origin/$SPBRANCH" things/)
  [ ${#parts[@]} -gt 0 ] || { rm -rf "$work"; die "no things/things-1098.tar.xz.part* on $SPBRANCH"; }
  sp_log "${#parts[@]} part(s); checking the sums and unpacking Tibia.dat and Tibia.spr"
  rm -rf "$SPPAIR.new"
  if ! python3 -I "$SPTOOL" unpack-pair --sums "$work/SHA256SUMS.parts" --out "$SPPAIR.new" "${parts[@]}"; then
    rm -rf "$work" "$SPPAIR.new"; die "the pair archive was refused: nothing changed"
  fi
  rm -rf "$work" "$SPPAIR.old"
  if [ -d "$SPPAIR" ]; then mv "$SPPAIR" "$SPPAIR.old" || die "cannot move the old pair"; fi
  mv "$SPPAIR.new" "$SPPAIR" || die "cannot move the new pair into $SPPAIR"
  rm -rf "$SPPAIR.old"
  sp_log "the pair is in $SPPAIR; building the sprite index"
  python3 -I "$SPTOOL" index --dat "$SPPAIR/Tibia.dat" --cache-dir "$SPSTATE" || die "the index could not be built"
  sp_log "RESULT ok"
}

cmd=${1:-}
[ $# -gt 0 ] && shift
case $cmd in
  status)
    echo "unit=$UNIT"
    echo "unit_state=$(unit_state)"
    echo "service=$(systemctl is-active "$UNIT" 2>/dev/null || true)"
    # in UTC: in the zone the game needs systemd writes "-03", which the installed apps misread
    echo "since=$(TZ=UTC systemctl show "$UNIT" -p ActiveEnterTimestamp --value 2>/dev/null || true)"
    echo "pid=$(engine_pid || true)"
    ep=""; if p=$(run_pid); then ep=$(proc_user "$p"); fi
    echo "engine_user=$ep"
    echo "players=$( (mysql_q 'SELECT COUNT(*) FROM players_online') 2>/dev/null || echo '?')"
    echo "load=$(cut -d' ' -f1-3 /proc/loadavg)"
    echo "mem=$(free -m | awk '/^Mem:/ {printf "%d/%d MB", $3, $2}')"
    echo "disk=$(df -h / | awk 'NR==2 {print $3 "/" $2 " (" $5 ")"}')"
    bdir=${BACKUPDIR:-$( . "$ENVFILE" 2>/dev/null; echo "${CHAOS_BACKUP_DIR:-/var/backups/chaos}" )}
    last=$(find "$bdir/db" -name '*.sql.gz' -printf '%TY-%Tm-%Td %TH:%TM\n' 2>/dev/null | sort | tail -1)
    echo "backup=${last:-none}"
    echo "errors=$(error_report current 100000 "" | awk '/^[0-9]+x / { s += $1 } END { print s + 0 }')"
    ;;
  start|stop)
    need_unit
    [ "$cmd" = start ] || hold_failsafe
    systemctl "$cmd" "$UNIT" && echo "$cmd: done ($(systemctl is-active "$UNIT" 2>/dev/null))"
    ;;
  save)
    # SIGUSR1 to the engine only: under the kit's unit the main process is start-server.sh, which SIGUSR1 would end
    if p=$(engine_pid); then
      kill -USR1 "$p" && echo "save requested (players are saved in small steps)"
    else
      need_unit
      systemctl kill -s SIGUSR1 --kill-who=main "$UNIT" && echo "save requested (players are saved in small steps)"
    fi
    ;;
  restart)
    secs=${1:-0}
    num "$secs" || die "SECONDS must be a number"
    [ "$secs" -le 900 ] || die "at most 900 seconds"
    need_unit
    if [ "$secs" -eq 0 ]; then
      systemctl restart "$UNIT" && echo "restarted ($(systemctl is-active "$UNIT" 2>/dev/null))"
    else
      CHAOS_CTL_NO_SUDO=1 "$SELF" broadcast "The server restarts in $secs seconds. Please log out." >/dev/null
      # detached, so the connection can close; the restart saves everyone (SIGTERM)
      # shellcheck disable=SC2016
      setsid bash -c 'sleep "$1"; systemctl restart "$2"' _ "$secs" "$UNIT" >/dev/null 2>&1 < /dev/null &
      echo "restart in $secs seconds"
    fi
    ;;
  backup)
    [ -x "$REPO/server/tools/backup.sh" ] || die "no $REPO/server/tools/backup.sh"
    if p=$(engine_pid); then
      save=(--save-pid "$p" --save-exe "$SERVER/tfs" --save-min-uptime "${CHAOS_BACKUP_MIN_UPTIME_S:-120}" --save-log "$LOG")
      [ -f "$PIDFILE" ] && save+=(--save-pid-file "$PIDFILE")
    elif [ -n "$KIT" ]; then
      # O1335: on the Linux kit the unit's main process is start-server.sh; SIGUSR1 would kill it.
      # Without a running engine PID (starting up or stopped), dump without sending any signal.
      save=()
    else
      save=(--save-service "$UNIT" --save-exe "$SERVER/tfs" --save-min-uptime "${CHAOS_BACKUP_MIN_UPTIME_S:-120}" --save-log "$LOG")
    fi
    # the kit's own database client and dump tool, when the system has none
    [ -d "$ROOT/mariadb/bin" ] && PATH="$PATH:$ROOT/mariadb/bin"
    ( set -o pipefail
      set -a; . "$ENVFILE"
      # shellcheck disable=SC2030 # for backup.sh in this subshell only
      [ -n "$BACKUPDIR" ] && CHAOS_BACKUP_DIR=$BACKUPDIR
      [ -n "$DBSOCK" ] && CHAOS_DB_SOCKET=$DBSOCK
      set +a; "$REPO/server/tools/backup.sh" "${save[@]}" 2>&1 | tail -n 30 )
    ;;
  backup-timer)
    # O1335: manage chaos-backup.service/.timer for both Linux kit (/opt/chaos-trial) and standard layouts without a
    # manual drop-in, scheduled outside the 05:00-08:10 auto-update window, with 24 h stale/failed-backup Discord DM alerts.
    bsub=${1:-status}
    [ $# -le 1 ] || die "backup-timer [status | on | off | check-stale]"
    bt_dir="${BACKUPDIR:-/var/backups/chaos}"
    bt_newest() {
      python3 -I - "$bt_dir/db" "${CHAOS_BACKUP_MIN_DB_BYTES:-20}" <<'PY' 2>/dev/null || echo "- -1 0"
import glob, gzip, os, sys, time

db_dir, min_bytes = sys.argv[1], int(sys.argv[2])
files = [p for p in glob.glob(os.path.join(db_dir, 'chaos-db-*.sql.gz')) if os.path.isfile(p) and not os.path.islink(p)]
files.sort(key=lambda p: os.path.getmtime(p), reverse=True)

def intact_dump(path):
    try:
        if os.path.getsize(path) < min_bytes:
            return False
        last = b''
        with gzip.open(path, 'rb') as gz:
            for chunk in iter(lambda: gz.read(65536), b''):
                if not chunk:
                    break
                lines = (last + chunk).splitlines()
                if lines:
                    last = lines[-1]
        return last.startswith(b'-- Dump completed')
    except Exception:
        return False

corrupt = 0
for p in files:
    if intact_dump(p):
        age = max(0, int(time.time() - os.path.getmtime(p)))
        print('%s %d %d' % (os.path.basename(p), age, corrupt))
        sys.exit(0)
    corrupt += 1
print('- -1 %d' % corrupt)
PY
    }
    case $bsub in
      status)
        if [ -f "$SYSD/chaos-backup.service" ] && [ -f "$SYSD/chaos-backup.timer" ]; then
          echo "installed=yes"
        else
          echo "installed=no"
        fi
        ben=$(systemctl is-enabled chaos-backup.timer 2>/dev/null | head -n 1)
        if [ "$ben" = enabled ]; then echo "enabled=yes"; else echo "enabled=no"; fi
        echo "active=$(systemctl is-active chaos-backup.timer 2>/dev/null | head -n 1 || true)"
        bsched=$(sed -n 's/^OnCalendar=//p' "$SYSD/chaos-backup.timer" 2>/dev/null | head -n 1)
        echo "schedule=${bsched:-none}"
        bnext=$(systemctl show chaos-backup.timer -p NextElapseUSecRealtime --value 2>/dev/null | head -n 1)
        echo "next=${bnext:-none}"
        read -r bfile bage bcorrupt <<< "$(bt_newest)"
        echo "newest_backup=$bfile"
        echo "corrupt_backups=${bcorrupt:-0}"
        if [ "${bage:-"-1"}" -lt 0 ] 2>/dev/null; then
          echo "newest_age_h=missing"
          echo "stale=yes"
        else
          echo "newest_age_h=$((bage / 3600))"
          if [ "$bage" -gt 86400 ]; then echo "stale=yes"; else echo "stale=no"; fi
        fi
        ;;
      on)
        [ -f "$REPO/server/deploy/chaos-backup.service" ] || die "missing $REPO/server/deploy/chaos-backup.service"
        [ -f "$REPO/server/deploy/chaos-backup.timer" ] || die "missing $REPO/server/deploy/chaos-backup.timer"
        mkdir -p "$SYSD" || die "cannot create $SYSD"
        if [ "$SYSD" = /etc/systemd/system ]; then
          mkdir -p /var/log/chaos 2>/dev/null || true
        fi
        # Rewrite paths for the real layout (kit or standard); no manual drop-in needed
        bsvc=$(sed \
          -e "s#^EnvironmentFile=.*#EnvironmentFile=$ENVFILE#" \
          -e "s#^ExecStart=.*/server/tools/backup\\.sh.*#ExecStart=$REPO/server/deploy/chaos-ctl.sh backup#" \
          -e "s#/opt/chaos/repo/server/tools/backup_offsite\\.sh#$REPO/server/tools/backup_offsite.sh#g" \
          "$REPO/server/deploy/chaos-backup.service")
        bsvc=$(awk -v stop="ExecStopPost=-$REPO/server/deploy/chaos-ctl.sh backup-timer check-stale" '
          /^\[Install\]/ && !done { print stop; done=1 }
          { print }
          END { if (!done) print stop }
        ' <<< "$bsvc")
        printf '%s\n' "$bsvc" > "$SYSD/chaos-backup.service.new" || die "cannot write $SYSD/chaos-backup.service"
        chmod 0644 "$SYSD/chaos-backup.service.new" && mv -f "$SYSD/chaos-backup.service.new" "$SYSD/chaos-backup.service"
        # Schedule outside the 05:00-08:10 auto-update window (every 6 h: 02:15, 09:15, 15:15, 21:15);
        # Persistent=false on the kit so a reboot catch-up does not spike I/O during server startup
        btmr=$(sed -e 's#^OnCalendar=.*#OnCalendar=*-*-* 02,09,15,21:15:00#' "$REPO/server/deploy/chaos-backup.timer")
        if [ -n "$KIT" ]; then
          # shellcheck disable=SC2001
          btmr=$(sed -e 's#^Persistent=.*#Persistent=false#' <<< "$btmr")
        fi
        printf '%s\n' "$btmr" > "$SYSD/chaos-backup.timer.new" || die "cannot write $SYSD/chaos-backup.timer"
        chmod 0644 "$SYSD/chaos-backup.timer.new" && mv -f "$SYSD/chaos-backup.timer.new" "$SYSD/chaos-backup.timer"
        systemctl daemon-reload || die "systemctl daemon-reload failed"
        systemctl enable --now chaos-backup.timer || die "could not enable chaos-backup.timer"
        echo "backup_timer=on"
        echo "schedule=*-*-* 02,09,15,21:15:00"
        ;;
      off)
        systemctl disable --now chaos-backup.timer >/dev/null 2>&1 || true
        echo "backup_timer=off"
        ;;
      check-stale)
        read -r bfile bage bcorrupt <<< "$(bt_newest)"
        btoday=$(date +%F)
        bstamp="$bt_dir/.stale-alert.day"
        bfstamp="$bt_dir/.fail-alert.day"
        bsres="${SERVICE_RESULT:-success}"
        bexit="${EXIT_STATUS:-}"
        run_failed=0
        if [ "$bsres" != "success" ]; then
          run_failed=1
        fi
        is_stale=0
        if [ "${bage:-"-1"}" -lt 0 ] 2>/dev/null || [ "$bage" -gt 86400 ]; then
          is_stale=1
        fi
        echo "newest_backup=$bfile"
        echo "corrupt_backups=${bcorrupt:-0}"
        if [ "$is_stale" -eq 0 ] && [ "$run_failed" -eq 0 ]; then
          rm -f "$bstamp" "$bfstamp" 2>/dev/null || true
          echo "stale=no"
          echo "last_run=ok"
          echo "newest_age_h=$((bage / 3600))"
          exit 0
        fi
        if [ "$is_stale" -eq 1 ]; then echo "stale=yes"; else echo "stale=no"; fi
        if [ "$run_failed" -eq 1 ]; then echo "last_run=failed"; else echo "last_run=ok"; fi
        # Choose alert stamp and message: failed run alerts even when a recent intact dump exists
        if [ "$run_failed" -eq 1 ] && [ "$is_stale" -eq 0 ]; then
          use_stamp="$bfstamp"
          btitle="Falha no backup (O1335)"
          bmsg="A última execução do chaos-backup falhou (SERVICE_RESULT=$bsres${bexit:+, EXIT_STATUS=$bexit}), embora exista cópia íntegra recente ($bfile, $((bage / 3600)) h). Confira: journalctl -u chaos-backup."
        else
          use_stamp="$bstamp"
          btitle="Backup atrasado (O1335)"
          if [ "${bage:-"-1"}" -lt 0 ] 2>/dev/null; then
            bmsg="Nenhum backup íntegro do banco encontrado em $bt_dir/db (corrompidos ignorados: ${bcorrupt:-0})."
          else
            bh=$((bage / 3600))
            bmsg="O backup íntegro mais recente do banco ($bfile) tem ${bh} h (limite: 24 h; corrompidos ignorados: ${bcorrupt:-0})."
          fi
          if [ "$run_failed" -eq 1 ]; then
            bmsg="$bmsg A última execução também falhou (SERVICE_RESULT=$bsres${bexit:+, EXIT_STATUS=$bexit})."
          fi
          bmsg="$bmsg Confira: chaos-ctl.sh backup-timer status e journalctl -u chaos-backup."
        fi
        bprev=$(head -n 1 "$use_stamp" 2>/dev/null || true)
        if [ "$bprev" = "$btoday" ]; then
          echo "alert=already-sent-today"
          exit 0
        fi
        # Mark the day ONLY after the DM is actually queued in the bot's outbox
        if bot_dm_checked backup-stale "$btitle" "$bmsg"; then
          mkdir -p "$bt_dir" 2>/dev/null || true
          btmp=$(mktemp "$bt_dir/.alert-day.XXXXXX" 2>/dev/null || true)
          if [ -n "$btmp" ] && printf '%s\n' "$btoday" > "$btmp" 2>/dev/null; then
            mv -f "$btmp" "$use_stamp" 2>/dev/null || rm -f "$btmp"
          else
            rm -f "${btmp:-}"
          fi
          echo "alert=sent"
        else
          echo "alert=failed"
          exit 1
        fi
        ;;
      *) die "backup-timer [status | on | off | check-stale]" ;;
    esac
    ;;
  logs)
    tail -n "$(lines_arg "${1:-60}")" "$LOG" 2>&1
    ;;
  errors)
    if [ "${1:-}" = clear ]; then
      [ $# -eq 1 ] || die "errors clear"
      [ -w "$LOG" ] || die "cannot write the log $LOG"
      echo "$CLEAR_MARK $(date '+%F %T')" >> "$LOG"
      echo "error list cleared: errors shows only what comes after now (the log itself is kept)"
      exit 0
    fi
    max=40 mode=current
    for a in "$@"; do
      case $a in all) mode=all ;; *) max=$(lines_arg "$a") || exit 1 ;; esac
    done
    [ -r "$LOG" ] || die "cannot read the log $LOG (set CHAOS_LOG in $CONF)"
    since=""
    [ "$(systemctl is-active "$UNIT" 2>/dev/null)" = active ] \
      && since=$(date -d "$(systemctl show "$UNIT" -p ActiveEnterTimestamp --value 2>/dev/null)" '+%F %T' 2>/dev/null)
    error_report "$mode" "$max" "$since"
    ;;
  players)
    mysql_q "SELECT p.name, p.level, $(voc_case p.vocation) FROM players p JOIN players_online o ON o.player_id = p.id ORDER BY p.name"
    ;;
  metrics)
    # read-only: fixed query, no argument reaches the shell or the SQL
    mjson=()
    case "${1:-}" in '') ;; --json) mjson=(--json) ;; *) die "metrics [--json]" ;; esac
    [ $# -le 1 ] || die "metrics [--json]"
    mpy="$REPO/server/tools/progress_metrics.py"
    [ -r "$mpy" ] || die "no $mpy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    mrc=0
    mrows=$(mysql_q "SELECT kind, k1, k2, n FROM chaos_progress_metrics ORDER BY kind, k1, k2" 2>&1) || mrc=$?
    if [ "$mrc" -ne 0 ]; then
      case $mrows in *"doesn't exist"*) merr=no-table ;; *) merr=database ;; esac
      python3 -I "$mpy" ${mjson[@]+"${mjson[@]}"} --error "$merr"
      exit 1
    fi
    printf '%s\n' "$mrows" | python3 -I "$mpy" ${mjson[@]+"${mjson[@]}"}
    ;;
  botcheck-top)
    # read-only (O722): the highest bot detection score of each character in the last 24 hours (the table the game server
    # writes every hour, server/README.md "Bot detection events and scores (O722)"). A fixed query; the one argument is a
    # number checked here. Nothing here bans or kicks: the list is for staff to read, with /botcheck NAME in the game for the numbers.
    bn=20
    if [ $# -gt 0 ]; then
      { num "$1" && [ "${#1}" -le 3 ] && [ "$((10#$1))" -ge 1 ] && [ "$((10#$1))" -le 100 ]; } || die "botcheck-top [N] (1 to 100)"
      bn=$((10#$1))
      shift
    fi
    [ $# -eq 0 ] || die "botcheck-top [N] (1 to 100)"
    brc=0
    # ties and the several hours of one character are cut below, so the query asks for more rows than N
    brows=$(mysql_q "SELECT player_name, total, flagged, route, regularity, reaction, heal, session, bonus, FROM_UNIXTIME(hour_ts) FROM chaos_botdet_scores WHERE hour_ts >= UNIX_TIMESTAMP() - 86400 ORDER BY total DESC, hour_ts DESC LIMIT $((bn * 12))" 2>&1) || brc=$?
    if [ "$brc" -ne 0 ]; then
      case $brows in
        *"doesn't exist"*) die "no-table: chaos_botdet_scores does not exist yet (the game server creates it when it starts with the bot detection)" ;;
        *) die "database: $brows" ;;
      esac
    fi
    echo "botcheck-top: the highest hour of each character in the last 24 hours (flag above 70; staff decide, nothing is done automatically)"
    if [ -z "$brows" ]; then
      echo "no scores in the last 24 hours"
    else
      printf '%s\n' "$brows" | awk -F '\t' -v n="$bn" '!($1 in seen) && c < n { seen[$1] = 1; c++
        printf "%2d. %-20s total %3d%s  route %d rhythm %d reaction %d heal %d session %d bonus %d  at %s\n", c, $1, $2, ($3 == 1 ? " FLAG" : "     "), $4, $5, $6, $7, $8, $9, $10 }'
    fi
    ;;
  newplayer-funnel|survey)
    # read-only: the SELECT comes from newplayer_report.py, built from fixed numbers and a checked day count; no argument
    # reaches the shell or the SQL as text
    nmode=funnel
    [ "$cmd" = survey ] && nmode=survey
    ndays=30 nargs=()
    while [ $# -gt 0 ]; do
      case $1 in
        --days) shift; { num "${1:-}" && [ "${#1}" -le 4 ] && [ "$((10#$1))" -ge 1 ] && [ "$((10#$1))" -le 3650 ]; } \
          || die "$cmd --days N (1 to 3650)"
          ndays=$((10#$1)) ;;
        --json) nargs+=(--json) ;;
        --pt) nargs+=(--pt) ;;
        --texts) [ "$nmode" = survey ] || die "newplayer-funnel [--days N] [--json] [--pt]"
          shift; { num "${1:-}" && [ "${#1}" -le 3 ] && [ "$((10#$1))" -le 500 ]; } || die "survey --texts N (0 to 500)"
          nargs+=(--texts "$((10#$1))") ;;
        *) if [ "$nmode" = survey ]; then die "survey [--days N] [--json] [--pt] [--texts N]"; fi
          die "newplayer-funnel [--days N] [--json] [--pt]" ;;
      esac
      shift
    done
    npy="$REPO/server/tools/newplayer_report.py"
    [ -r "$npy" ] || die "no $npy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    nsql=$(python3 -I "$npy" "$nmode" --sql --days "$ndays") || die "the query could not be built"
    nrc=0
    nrows=$(mysql_q "$nsql" 2>&1) || nrc=$?
    if [ "$nrc" -ne 0 ]; then
      case $nrows in *"doesn't exist"*) nerr=no-table ;; *) nerr=database ;; esac
      python3 -I "$npy" "$nmode" ${nargs[@]+"${nargs[@]}"} --error "$nerr"
      exit 1
    fi
    printf '%s\n' "$nrows" | python3 -I "$npy" "$nmode" --days "$ndays" ${nargs[@]+"${nargs[@]}"}
    ;;
  game-health)
    # read-only (O397): the SELECT script comes from game_health.py, built from fixed numbers and a checked day count;
    # no argument reaches the shell or the SQL as text. Aggregate telemetry rows only (no names, accounts or IPs)
    gdays=7 gargs=()
    while [ $# -gt 0 ]; do
      case $1 in
        --days) shift; { num "${1:-}" && [ "${#1}" -le 2 ] && [ "$((10#$1))" -ge 1 ] && [ "$((10#$1))" -le 90 ]; } \
          || die "game-health --days N (1 to 90)"
          gdays=$((10#$1)) ;;
        --kv) gargs+=(--kv) ;;
        --json) gargs+=(--json) ;;
        --pt) gargs+=(--pt) ;;
        --notice) gargs+=(--notice) ;;  # for balance-report auto: the gold alert's text, empty unless it is high
        *) die "game-health [--days N] [--kv | --json] [--pt]" ;;
      esac
      shift
    done
    gpy="$REPO/server/tools/game_health.py"
    [ -r "$gpy" ] || die "no $gpy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    gnow=$(date +%s)
    gsql=$(python3 -I "$gpy" --sql --days "$gdays" --now "$gnow") || die "the query could not be built"
    grc=0
    grows=$(mysql_q - <<< "$gsql" 2>&1) || grc=$?
    if [ "$grc" -ne 0 ]; then
      case $grows in *"doesn't exist"*) gerr=no-table ;; *) gerr=database ;; esac
      python3 -I "$gpy" ${gargs[@]+"${gargs[@]}"} --error "$gerr"
      exit 1
    fi
    printf '%s\n' "$grows" | python3 -I "$gpy" --days "$gdays" --now "$gnow" --poi "$SERVER/data/chaos_poi.lua" \
      --vocations "$(IFS=,; printf '%s' "${VOCATIONS[*]}")" ${gargs[@]+"${gargs[@]}"}
    ;;
  balance-report)
    # the season balance report (O398): classes compared over a season or the last N days from the balance telemetry,
    # with suggested changes (server/tools/balance_report.py). Read-only on the database; --save writes $BALDIR, --dm
    # also drops the report into the Discord bot's outbox (the bot DMs the owner). Every SQL comes from
    # balance_report.py, built from checked numbers; no argument reaches the shell or the SQL as text.
    bpy="$REPO/server/tools/balance_report.py"
    [ -r "$bpy" ] || die "no $bpy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    bseasons="$SERVER/data/scripts/chaos/season_config.lua"
    [ -r "$bseasons" ] || bseasons="$REPO/server/data/scripts/chaos/season_config.lua"
    bvocs=$(IFS=,; printf '%s' "${VOCATIONS[*]}")
    bnow=$(date +%s)
    BARGS=()
    # the window of a season: "SINCE UNTIL ID NAME" (the /season start|end overrides of server_config win)
    bal_window() {
      local wsql wrows
      wsql=$(python3 -I "$bpy" windows-sql --seasons "$bseasons") || return 2
      wrows=$(mysql_q - <<< "$wsql" 2>/dev/null) || return 4
      printf '%s\n' "$wrows" | python3 -I "$bpy" window --season "$1" --seasons "$bseasons" --now "$bnow"
    }
    # the report of SINCE UNTIL TITLE [SAVE-NAME]; extra python arguments in BARGS
    bal_run() {
      local rsql rrows rrc=0 rsave=() berr
      rsql=$(python3 -I "$bpy" sql --since "$1" --until "$2") || die "the query could not be built"
      rrows=$(mysql_q - <<< "$rsql" 2>&1) || rrc=$?
      if [ "$rrc" -ne 0 ]; then
        case $rrows in *"doesn't exist"*) berr=no-table ;; *) berr=database ;; esac
        python3 -I "$bpy" report ${BARGS[@]+"${BARGS[@]}"} --error "$berr"
        exit 1
      fi
      if [ -n "${4:-}" ]; then
        install -d -m 0750 "$BALDIR" || die "cannot create $BALDIR"
        rsave=(--save "$BALDIR" --name "$4")
      fi
      printf '%s\n' "$rrows" | python3 -I "$bpy" report --since "$1" --until "$2" --title "$3" --vocations "$bvocs" \
        --now "$bnow" ${rsave[@]+"${rsave[@]}"} ${BARGS[@]+"${BARGS[@]}"}
    }
    # a saved report into the bot's outbox: the bot sends it to the owner as DMs within a minute
    bal_dm() {
      local box="$BOTDATA/outbox" bgrp
      if [ ! -d "$BOTDATA" ] || ! id "$BOTUSER" >/dev/null 2>&1; then
        echo "dm=no-bot (discord-bot install first)"
        return 0
      fi
      bgrp=$(id -gn "$BOTUSER") || return 1
      install -d -m 0750 -o "$BOTUSER" -g "$bgrp" "$box" || return 1
      install -m 0640 -o "$BOTUSER" -g "$bgrp" "$1" "$box/$(basename "$1")" || return 1
      echo "dm=queued"
    }
    # the gold alert (O1313) by DM: only while game-health says high, at most one a day, one file a day in the bot's outbox. In order:
    # the text is saved as gold-alert-DAY.wait, goes to the outbox under a hidden name (the bot skips it), the .wait goes, the day is
    # marked, the file gets its real name. A run cut short at any point after the .wait is there is finished by the next run, whatever the
    # rate is then: a notice is neither sent twice nor lost. Its last line says the text is whole. One run at a time.
    # Returns 1 when a notice may be missing; the season report runs all the same
    gold_dm() {
      install -d -m 0750 "$BALDIR" || { echo "gold: FAILED, cannot create $BALDIR"; return 1; }
      (
        flock -w 120 6 || { echo "gold: FAILED, another run holds the lock"; exit 1; }
        gold_dm_locked
      ) 6> "$BALDIR/gold-alert.lock"
    }
    gold_mark() { # DAY: the last day with a notice, whole or not at all
      printf '%s\n' "$1" > "$BALDIR/gold-alert.day.new" && mv -fT "$BALDIR/gold-alert.day.new" "$BALDIR/gold-alert.day"
    }
    gold_marked() { # sets gmark to the last day with a notice, empty before the first; 1 when it is there and cannot be read
      gmark=""
      [ ! -e "$BALDIR/gold-alert.day" ] || gmark=$(cat "$BALDIR/gold-alert.day") || { echo "gold: FAILED, the marked day could not be read"; return 1; }
    }
    gold_send() { # DAY: marks the day (unless it is), then shows the waiting file to the bot
      local gmark
      gold_marked || return 1
      if [[ "$1" > "$gmark" ]]; then
        gold_mark "$1" || { echo "gold: FAILED, the day could not be marked; the notice of $1 waits for the next run"; return 1; }
      fi
      mv -fT "$BOTDATA/outbox/.gold-alert-$1" "$BOTDATA/outbox/gold-alert-$1.txt" \
        || { echo "gold: FAILED, the notice of $1 waits for the next run"; return 1; }
      echo "gold: high, dm=queued ($1)"
    }
    gold_stage() { # DAY: gold-alert-DAY.wait into the outbox under the hidden name; a cut text (it was high: only then is there a file) is told as such
      local gwait="$BALDIR/gold-alert-$1.wait" gbox="$BOTDATA/outbox" ggrp gsay
      gsay=$(cat "$gwait") || { echo "gold: FAILED, the notice of $1 could not be read; it waits for the next run"; return 1; }
      if [ "${gsay##*$'\n'}" = "$GOLD_END" ]; then
        gsay=${gsay%$'\n'*}
      else
        gsay="Alerta de ouro de $1: ALTO. O texto com os números se perdeu; rode game-health para ver os de agora."
      fi
      ggrp=$(id -gn "$BOTUSER") && install -d -m 0750 -o "$BOTUSER" -g "$ggrp" "$gbox" \
        && printf '%s\n' "$gsay" > "$BALDIR/gold-alert.txt" \
        && install -T -m 0640 -o "$BOTUSER" -g "$ggrp" "$BALDIR/gold-alert.txt" "$gbox/.new-gold-alert" \
        && mv -fT "$gbox/.new-gold-alert" "$gbox/.gold-alert-$1" && rm -f "$gwait" && return 0
      echo "gold: FAILED, high but the notice of $1 could not be put in the outbox; it waits for the next run"
      return 1
    }
    gold_dm_locked() {
      local gtext gday gfile gmark gbox="$BOTDATA/outbox" gbot=1 GOLD_END='-- end of the notice --'
      gday=$(date +%F)
      if [ ! -d "$BOTDATA" ] || ! id "$BOTUSER" >/dev/null 2>&1; then gbot=0; fi
      for gfile in "$BALDIR"/gold-alert-????-??-??.wait; do
        if [ "$gbot" = 0 ] || [ ! -f "$gfile" ]; then continue; fi
        gfile=${gfile##*/gold-alert-}
        gold_stage "${gfile%.wait}" || return 1
      done
      for gfile in "$gbox"/.gold-alert-????-??-??; do
        [ -f "$gfile" ] || continue
        gold_send "${gfile##*/.gold-alert-}" || return 1
      done
      gold_marked || return 1
      [[ "$gday" > "$gmark" ]] || { echo "gold: already sent today"; return 0; }
      gtext=$(bash "$SELF" game-health --pt --notice 6>&-) || { echo "gold: FAILED, could not be read"; return 1; }
      [ -n "$gtext" ] || { echo "gold: nothing to say"; return 0; }
      if [ "$gbot" = 0 ]; then
        echo "gold: high, dm=no-bot (discord-bot install first)"
        return 0
      fi
      if ! printf '%s\n%s\n' "$gtext" "$GOLD_END" > "$BALDIR/gold-alert-$gday.wait"; then
        echo "gold: FAILED, high but the notice could not be saved"
        return 1
      fi
      gold_stage "$gday" || return 1
      gold_send "$gday"
    }
    case ${1:-} in
      last)
        [ $# -eq 1 ] || die "balance-report last"
        if [ -r "$BALDIR/latest.md" ]; then cat "$BALDIR/latest.md"; else echo "no-report: no saved report yet"; exit 1; fi
        ;;
      auto)
        # the timer (chaos-balance.timer, daily): every season that ended in the last autoDays days and has no saved
        # report gets one (season-ID.md, Portuguese) and a DM
        [ $# -eq 1 ] || die "balance-report auto"
        grc=0
        gold_dm || grc=1   # the unit fails (journal, systemctl) when a notice may be missing
        bwsql=$(python3 -I "$bpy" windows-sql --seasons "$bseasons") || die "no season list"
        bwrows=$(mysql_q - <<< "$bwsql") || die "database-down: the season windows could not be read"
        bdue=$(printf '%s\n' "$bwrows" | python3 -I "$bpy" due --seasons "$bseasons" --dir "$BALDIR" --now "$bnow") \
          || die "the due check failed"
        [ -n "$bdue" ] || { echo "auto: nothing due"; exit "$grc"; }
        for bid in $bdue; do
          num "$bid" || continue
          bw=$(printf '%s\n' "$bwrows" | python3 -I "$bpy" window --season "$bid" --seasons "$bseasons" --now "$bnow") \
            || continue
          read -r bs bu _ bname <<< "$bw"
          BARGS=(--pt)
          bal_run "$bs" "$bu" "$bname" "season-$bid" >/dev/null
          echo "auto: season $bid report saved ($BALDIR/season-$bid.md)"
          bal_dm "$BALDIR/season-$bid.md" || echo "dm=failed"
        done
        exit "$grc"
        ;;
      timer)
        [ $# -eq 2 ] || die "balance-report timer on|off|status"
        case $2 in
          on)
            [ -d "$REPO/server/deploy" ] || die "no repository checkout at $REPO (update-apply first)"
            bchanged=0
            for bkind in service timer; do
              bsrc="$REPO/server/deploy/chaos-balance.$bkind"
              [ -f "$bsrc" ] || die "missing $bsrc"
              btxt=$(sed -e "s#/opt/chaos/repo#$REPO#g" "$bsrc")
              if [ "$btxt" != "$(cat "$SYSD/chaos-balance.$bkind" 2>/dev/null)" ]; then
                printf '%s\n' "$btxt" > "$SYSD/chaos-balance.$bkind" || die "cannot install chaos-balance.$bkind"
                chmod 0644 "$SYSD/chaos-balance.$bkind"
                bchanged=1
              fi
            done
            [ "$bchanged" -eq 0 ] || systemctl daemon-reload || die "daemon-reload failed"
            systemctl enable --now chaos-balance.timer >/dev/null 2>&1 || die "could not enable chaos-balance.timer"
            echo "balance-report timer: on (daily; a season that just ended gets its report and a DM; the gold alert by DM while it is high)"
            ;;
          off)
            systemctl disable --now chaos-balance.timer >/dev/null 2>&1 || die "could not disable chaos-balance.timer"
            echo "balance-report timer: off"
            ;;
          status)
            if [ -f "$SYSD/chaos-balance.timer" ]; then echo timer_installed=yes; else echo timer_installed=no; fi
            echo "timer_enabled=$(systemctl is-enabled chaos-balance.timer 2>/dev/null || echo disabled)"
            echo "timer_active=$(systemctl is-active chaos-balance.timer 2>/dev/null || echo inactive)"
            echo "dir=$BALDIR"
            echo "@saved"
            find "$BALDIR" -maxdepth 1 -type f \( -name 'season-*.md' -o -name 'balance-*.md' \) -printf '%f\n' 2>/dev/null \
              | sort -r | head -n 10
            ;;
          *) die "balance-report timer on|off|status" ;;
        esac
        ;;
      *)
        bdays="" bseason="" bsave=0 bdm=0
        while [ $# -gt 0 ]; do
          case $1 in
            --days) shift; { num "${1:-}" && [ "${#1}" -le 3 ] && [ "$((10#$1))" -ge 1 ] && [ "$((10#$1))" -le 730 ]; } \
              || die "balance-report --days N (1 to 730)"
              bdays=$((10#$1)) ;;
            --season) shift; { [ "${1:-}" = current ] || { num "${1:-}" && [ "${#1}" -le 4 ]; }; } \
              || die "balance-report --season ID|current"
              bseason=$1 ;;
            --pt) BARGS+=(--pt) ;;
            --json) BARGS+=(--json) ;;
            --save) bsave=1 ;;
            --dm) bsave=1 bdm=1 ;;
            *) die "balance-report [--days N | --season ID|current] [--pt] [--json] [--save] [--dm] | last | auto | timer on|off|status" ;;
          esac
          shift
        done
        [ -z "$bdays" ] || [ -z "$bseason" ] || die "balance-report: --days or --season, not both"
        if [ -n "$bseason" ]; then
          bw=$(bal_window "$bseason") || die "no-season: season $bseason not found or not started (or the database is down)"
          read -r bs bu bid bname <<< "$bw"
          bfile="season-$bid"
        else
          bs=$((bnow - ${bdays:-30} * 86400)) bu=$bnow bname="" bfile="balance-$(date +%Y%m%d-%H%M%S)"
        fi
        if [ "$bsave" -eq 1 ]; then
          bal_run "$bs" "$bu" "$bname" "$bfile"
          echo "saved=$BALDIR/$bfile.md"
          if [ "$bdm" -eq 1 ]; then bal_dm "$BALDIR/$bfile.md" || echo "dm=failed"; fi
        else
          bal_run "$bs" "$bu" "$bname"
        fi
        ;;
    esac
    ;;
  season-builds)
    # the bottom-up season balance of builds (O873 item 8, server/tools/season_balance_report.py): keystones under 5% of
    # their line (the newest chaos_build_trends snapshot) with a +10..+20% suggestion, the most played ones (touched only
    # above +25% in the keystone model), the attack spells no named rotation uses, the diversity per line. Read-only on
    # the database: the SQL comes from the script and holds no argument; counts and shares only.
    spy="$REPO/server/tools/season_balance_report.py"
    [ -r "$spy" ] || die "no $spy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    SARGS=()
    while [ $# -gt 0 ]; do
      case $1 in
        --pt) SARGS+=(--pt) ;;
        --json) SARGS+=(--json) ;;
        --notes) SARGS+=(--notes) ;;
        *) die "season-builds [--pt] [--json] [--notes]" ;;
      esac
      shift
    done
    ssql=$(python3 -I "$spy" sql) || die "the query could not be built"
    sbrc=0
    srows=$(mysql_q - <<< "$ssql" 2>&1) || sbrc=$?
    if [ "$sbrc" -ne 0 ]; then
      case $srows in *"doesn't exist"*) serr=no-table ;; *) serr=database ;; esac
      python3 -I "$spy" report ${SARGS[@]+"${SARGS[@]}"} --error "$serr"
      exit 1
    fi
    printf '%s\n' "$srows" | python3 -I "$spy" report ${SARGS[@]+"${SARGS[@]}"}
    ;;
  forge-data)
    # read-only (O1149): the SELECT script comes from forge_data.py, built from fixed numbers and a checked day count; no
    # argument reaches the shell or the SQL as text. Sums of the telemetry only (no names, accounts, IPs or head counts)
    fdays=30 fargs=()
    while [ $# -gt 0 ]; do
      case $1 in
        --days) shift; { num "${1:-}" && [ "${#1}" -le 2 ] && [ "$((10#$1))" -ge 1 ] && [ "$((10#$1))" -le 90 ]; } \
          || die "forge-data --days N (1 to 90)"
          fdays=$((10#$1)) ;;
        --text) fargs+=(--text) ;;
        *) die "forge-data [--days N] [--text]" ;;
      esac
      shift
    done
    fpy="$REPO/server/tools/forge_data.py"
    [ -r "$fpy" ] || die "no $fpy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    fnow=$(date +%s)
    fsql=$(python3 -I "$fpy" --sql --days "$fdays" --now "$fnow") || die "the query could not be built"
    frc=0
    frows=$(mysql_q - <<< "$fsql" 2>&1) || frc=$?
    if [ "$frc" -ne 0 ]; then
      case $frows in *"doesn't exist"*) ferr=no-table ;; *) ferr=database ;; esac
      python3 -I "$fpy" --error "$ferr"
      exit 1
    fi
    printf '%s\n' "$frows" | python3 -I "$fpy" --days "$fdays" --now "$fnow" --server "$SERVER" ${fargs[@]+"${fargs[@]}"}
    ;;
  feedback)
    # players' bug reports and suggestions (chaos_reports, reason bug) as plain text for the owner and for Claude.
    # Read-only. The SQL holds only checked numbers and one fixed category word; no account id, IP or e-mail is read, and
    # the character name only with --names. server/tools/feedback_format.py strips control characters and caps lengths.
    fdays=30 fall=0 fcat="" fnames=0
    while [ $# -gt 0 ]; do
      case $1 in
        --days) shift; { num "${1:-}" && [ "$1" -ge 1 ] && [ "$1" -le 3650 ]; } || die "feedback --days N (1 to 3650)"
          fdays=$((10#$1)) ;;
        --all) fall=1 ;;
        --names) fnames=1 ;;
        --category) shift
          case ${1:-} in map|typo|technical|other|suggestion) fcat=$1 ;; all) fcat="" ;;
            *) die "feedback --category map|typo|technical|other|suggestion|all" ;; esac ;;
        *) die "feedback [--days N] [--all] [--category C] [--names]" ;;
      esac
      shift
    done
    fpy="$REPO/server/tools/feedback_format.py"
    [ -r "$fpy" ] || die "no $fpy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    fwho="''"
    fnarg=()
    if [ "$fnames" = 1 ]; then fwho="reporter_name"; fnarg=(--names); fi
    fwhere="reason = 'bug' AND created_at >= UNIX_TIMESTAMP() - $fdays * 86400"
    [ "$fall" = 1 ] || fwhere="$fwhere AND status = 'open'"
    [ -z "$fcat" ] || fwhere="$fwhere AND note LIKE '[$fcat] %'"
    frows=$(mysql_q "SELECT id, created_at, note, pos_x, pos_y, pos_z, chat, status, staff_note, $fwho FROM chaos_reports WHERE $fwhere ORDER BY id DESC LIMIT 200") \
      || die "database-down: the reports could not be read (is the database up?)"
    # the bugs players reported on Discord live in the bot's own store; they come after the in-game reports (no
    # --category: a Discord bug has none). The bot's suggestions follow (also with --category suggestion, O1162). Read as
    # the bot's user, so the stores' WAL files keep their owner.
    fextra=() fdargs=(--days "$fdays")
    [ "$fall" = 1 ] && fdargs+=(--all)
    if [ -d "$BOTDATA" ] && { [ -z "$fcat" ] || [ "$fcat" = suggestion ]; }; then
      fdtmp=$(mktemp) || die "no temp file"
      trap 'rm -f "$fdtmp"' EXIT
      if [ -z "$fcat" ] && [ -f "$BOTDATA/bugs.sqlite3" ]; then
        bot_feedback list "$BOTDATA/bugs.sqlite3" "${fdargs[@]}" > "$fdtmp" || true
      fi
      if [ -f "$BOTDATA/suggestions.sqlite3" ]; then
        bot_feedback ideas "$BOTDATA/suggestions.sqlite3" "${fdargs[@]}" >> "$fdtmp" || true
      fi
      fextra=(--extra "$fdtmp")
    fi
    printf '%s\n' "$frows" | python3 -I "$fpy" ${fnarg[@]+"${fnarg[@]}"} ${fextra[@]+"${fextra[@]}"}
    ;;
  feedback-close)
    # marks one bug report or suggestion closed with a staff note. The id is a checked number; the note reaches the SQL
    # only as a hex literal made from sanitised text, so no quote or backslash of it can matter.
    fid=${1:-}
    { num "$fid" && [ "${#fid}" -le 9 ]; } || die "feedback-close ID [NOTE]"
    shift
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    fhex=$(printf '%s' "$*" | python3 -I -c '
import sys, unicodedata
s = sys.stdin.buffer.read().decode("utf-8", "replace")
s = "".join(c if c not in "\r\n\t" else " " for c in s)
s = "".join(c for c in s if unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Cn"))
print(s.strip()[:200].encode("utf-8").hex())') || die "could not read the note"
    [[ $fhex =~ ^[0-9a-f]*$ ]] || die "bad note"
    if [ "$((10#$fid))" -gt 800000000 ] && [ "$((10#$fid))" -le 900000000 ]; then
      # a Discord suggestion (O1162): the players read the decision, so it is taken in the bot's message
      die "feedback-suggestion: decide this suggestion in the bot's message on Discord (Entra / Não entra), or with /sugestoes there"
    fi
    if [ "$((10#$fid))" -gt 900000000 ]; then
      # a Discord bug (feedback_discord.py: 900000000 + the bot's id): marked Corrigido in the bot's store
      [ -f "$BOTDATA/bugs.sqlite3" ] || die "feedback-not-found: no Discord bug store ($BOTDATA)"
      bot_feedback close "$BOTDATA/bugs.sqlite3" "$((10#$fid))" ${fhex:+"$fhex"} || exit $?
      exit 0
    fi
    fnote="''"
    [ -z "$fhex" ] || fnote="CONVERT(0x$fhex USING utf8mb4)"
    fres=$(mysql_q - <<< "UPDATE chaos_reports SET status = 'closed', closed_at = UNIX_TIMESTAMP(), closed_by = 'chaos-ctl', staff_note = $fnote WHERE id = $((10#$fid)) AND reason = 'bug' AND status = 'open'; SELECT ROW_COUNT();") \
      || die "database-down: the report could not be closed"
    [ "$fres" = 1 ] || die "feedback-not-found: no open bug report or suggestion #$((10#$fid))"
    echo "closed #$((10#$fid))"
    ;;
  vocations)
    for v in "${VOCATIONS[@]}"; do echo "${v%%:*}=${v#*:}"; done
    ;;
  broadcast)
    [ $# -ge 1 ] || die "broadcast TEXT"
    spool "broadcast $*"
    ;;
  kick)
    [ $# -ge 1 ] || die "kick NAME"
    spool "kick $*"
    ;;
  open|close)
    spool "$cmd"
    ;;
  catalog|panel)
    actor=${1:-}
    [[ $actor =~ ^[A-Za-z][A-Za-z\ \'-]{2,28}$ ]] || die "$cmd ACTOR: the name of an admin character"
    out="$SERVER/remote.catalog"
    if [ "$cmd" = catalog ]; then
      [ $# -eq 1 ] || die "catalog ACTOR"
      rm -f "$out"
      spool "catalog $actor" >/dev/null
      for _ in $(seq 1 30); do
        [ -s "$out" ] && { cat "$out"; exit 0; }
        sleep 0.5
      done
      die "no answer in 15 s: is $actor an admin character, and is the server running the remote command script?"
    fi
    action=${2:-}
    json=${3:-}
    [[ $action =~ ^[A-Za-z0-9_.]{1,64}$ ]] || die "panel ACTOR ACTION JSON (ACTION like players.kick)"
    [ -n "$json" ] || json='{}'
    [[ $json == "{"*"}" ]] || die "JSON must be one object"
    [ "${#json}" -le 900 ] || die "JSON too long (900 characters at most)"
    rid=$(( (RANDOM * 32768 + RANDOM) % 900000000 + 100000000 ))
    res="$SERVER/remote.result"
    spool "panel $rid $action|$actor|$json" 1400 >/dev/null
    for _ in $(seq 1 30); do
      if [ -r "$res" ]; then
        hit=$(grep -E "\"rid\": ?$rid([^0-9]|$)" "$res" | tail -n 1)
        [ -z "$hit" ] || { echo "$hit"; exit 0; }
      fi
      sleep 0.5
    done
    die "no answer in 15 s: is $actor an admin character, and is the server running the remote command script?"
    ;;
  reload-files)
    [ $# -eq 0 ] || die "reload-files"
    cdir="$SERVER/data/scripts/chaos"
    [ -d "$cdir" ] || die "no $cdir (CHAOS_SERVER_DIR; run install_all.py)"
    for f in "$cdir"/*_config.lua; do
      f=${f##*/}
      if [[ $f =~ ^[a-z][a-z0-9_]{0,63}_config\.lua$ ]]; then printf '%s\n' "${f%.lua}"; fi
    done | LC_ALL=C sort
    ;;
  reload-file)
    actor=${1:-}
    file=${2:-}
    { [ $# -ge 1 ] && [ $# -le 2 ]; } || die "reload-file ACTOR [CONFIG]"
    [[ $actor =~ ^[A-Za-z][A-Za-z\ \'-]{2,28}$ ]] || die "reload-file ACTOR [CONFIG]: ACTOR is the name of an admin character"
    [[ -z $file || $file =~ ^[a-z][a-z0-9_]{0,63}$ ]] || die "CONFIG is a bare config name like pace_config (a-z, 0-9, _)"
    CHAOS_CTL_NO_SUDO=1 exec "$SELF" panel "$actor" server.reload_file "{\"file\":\"$file\"}"
    ;;
  spectate)
    [ $# -eq 1 ] || die "spectate NAME"
    name=$1
    if ! [[ $name =~ ^[A-Za-z][A-Za-z\ \'-]{2,28}$ ]] || [[ $name == *' ' ]] || [[ $name == *'  '* ]]; then
      die "spectate NAME: a character name (letters, spaces, ' and -, 3 to 29 characters)"
    fi
    [ -d "$SERVER" ] || die "no server folder $SERVER"
    [ -r "$SPTOOL" ] || die "no $SPTOOL (CHAOS_REPO)"
    sp_state
    exec 9> "$SPSTATE/lock"
    flock -n 9 || sp_fail busy "another view is being drawn" 75
    # at most one view every 0.8 s
    last=$(head -c 20 "$SPSTATE/last" 2>/dev/null | tr -dc 0-9)
    now_ms=$(epoch_ms)
    if [ -n "$last" ] && [ $((now_ms - last)) -ge 0 ] && [ $((now_ms - last)) -lt 800 ]; then
      sleep "0.$(printf '%03d' $((800 - (now_ms - last))))"
    fi
    epoch_ms > "$SPSTATE/last"
    # the watch: a new line for a new name, else every 5 s (the engine keeps it 20 s)
    now=$(date +%s)
    prev=$(head -c 100 "$SPSTATE/watch" 2>/dev/null)
    pt=${prev%% *} pn=${prev#* }
    if ! num "$pt" || [ "$pn" != "$name" ] || [ $((now - pt)) -ge 5 ] || [ $((now - pt)) -lt 0 ]; then
      spool "spectate $name" >/dev/null
      printf '%s %s' "$now" "$name" > "$SPSTATE/watch"
    fi
    snap="$SERVER/remote.spectate"
    got=0
    for _ in $(seq 1 32); do
      if [ -r "$snap" ] && [ "$(stat -c %Y "$snap" 2>/dev/null || echo 0)" -ge $((now - 2)) ] \
          && grep -qF "\"watch\":\"$name\"" "$snap"; then
        got=1; break
      fi
      sleep 0.25
    done
    if [ "$got" = 0 ]; then
      rm -f "$SPSTATE/watch"
      sp_fail no-answer "no view in 8 s: is the server running (and spectate.lua loaded)?"
    fi
    timeout 25 python3 -I "$SPTOOL" render --dat "$SPPAIR/Tibia.dat" --spr "$SPPAIR/Tibia.spr" --snapshot "$snap" \
      --watch "$name" --max-age 5 --cache-dir "$SPSTATE"
    rc=$?
    [ "$rc" = 124 ] && sp_fail timeout "the drawing took over 25 s (the first one builds the sprite index: try again)"
    exit "$rc"
    ;;
  cast)
    [ $# -eq 1 ] || die "cast NAME"
    name=$1
    if ! [[ $name =~ ^[A-Za-z][A-Za-z\ \'-]{2,28}$ ]] || [[ $name == *' ' ]] || [[ $name == *'  '* ]]; then
      die "cast NAME: a character name (letters, spaces, ' and -, 3 to 29 characters)"
    fi
    [ -d "$SERVER" ] || die "no server folder $SERVER"
    CTOOL="$REPO/server/tools/cast_relay.py"
    [ -r "$CTOOL" ] || sp_fail no-tool "no $CTOOL (CHAOS_REPO)"
    port=$(cast_port)
    if ! num "$port" || [ "$port" -lt 1 ] || [ "$port" -gt 65535 ]; then
      sp_fail cast-off "the cast port is off: castPort in config.lua (install_all.py step castport), then a restart"
    fi
    { [ -r "$SPPAIR/Tibia.dat" ] && [ -r "$SPPAIR/Tibia.spr" ]; } || sp_fail no-pair "no client pair in $SPPAIR (spectate-pair fetch)"
    sp_state
    exec 7> "$SPSTATE/cast.lock"
    flock -n 7 || sp_fail busy "another live view is running" 75
    spool "cast $name" >/dev/null
    trap '( spool caststop ) >/dev/null 2>&1 || true' EXIT
    trap 'exit 143' TERM HUP INT
    otb=()
    [ -r "$SERVER/data/items/items.otb" ] && otb=(--otb "$SERVER/data/items/items.otb")
    timeout 1830 python3 -I "$CTOOL" --port "$port" --dat "$SPPAIR/Tibia.dat" --spr "$SPPAIR/Tibia.spr" "${otb[@]}" \
      --name "$name" --max-seconds 1800
    exit $?
    ;;
  spectate-pair)
    sub=${1:-status}
    case $sub in
      status)
        [ $# -le 1 ] || die "spectate-pair status"
        [ -r "$SPTOOL" ] || die "no $SPTOOL (CHAOS_REPO)"
        echo "branch=$SPBRANCH"
        if [ -f "$SPSTATE/fetch.lock" ] && ! flock -n "$SPSTATE/fetch.lock" true; then echo "fetching=yes"; else echo "fetching=no"; fi
        python3 -I "$SPTOOL" info --dat "$SPPAIR/Tibia.dat" --spr "$SPPAIR/Tibia.spr" --cache-dir "$SPSTATE"
        ;;
      fetch)
        [ $# -eq 1 ] || die "spectate-pair fetch"
        [ -r "$SPTOOL" ] || die "no $SPTOOL (CHAOS_REPO)"
        if [ -f "$SPSTATE/fetch.lock" ] && ! flock -n "$SPSTATE/fetch.lock" true; then
          die "a pair fetch is running (chaos-ctl.sh spectate-pair log)"
        fi
        mkdir -p "$(dirname "$SPLOG")"
        : > "$SPLOG"
        setsid "$SELF" spectate-pair fetch-now >> "$SPLOG" 2>&1 < /dev/null &
        echo "started (the client pair of $SPBRANCH into $SPPAIR); follow it with: chaos-ctl.sh spectate-pair log"
        ;;
      fetch-now)
        [ $# -eq 1 ] || die "spectate-pair fetch-now"
        pair_fetch
        ;;
      log)
        [ $# -le 2 ] || die "spectate-pair log [N]"
        tail -n "$(lines_arg "${2:-60}")" "$SPLOG" 2>&1
        ;;
      *) die "spectate-pair [status | fetch | fetch-now | log [N]]" ;;
    esac
    ;;
  update|rollback)
    # the Linux kit updates from its branch and the newest release (update-apply); its rollback is update-rollback
    if [ -n "$KIT" ] && [ -x "$REPO/server/deploy/chaos_kit_update.sh" ]; then
      [ "$cmd" = update ] && die "kit-layout: the Linux kit updates with update-check and update-apply, not by tag"
      [ "${1:-}" = now ] || die "kit-layout: rollback now (the kit has no at-save)"
      exec "$SELF" update-rollback
    fi
    if [ "$cmd" = update ]; then
      tag=${1:-}
      mode=${2:-}
      [[ $tag =~ ^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$ ]] || die "update TAG now|at-save (TAG: a release tag)"
      [[ $tag != *..* ]] || die "bad tag"
      args=(--ref "$tag")
    else
      mode=${1:-}
      args=(--rollback)
    fi
    case $mode in now) args+=(--now) ;; at-save) args+=(--at-save) ;; *) die "now or at-save" ;; esac
    [ -x "$REPO/server/deploy/chaos_update.sh" ] || die "no $REPO/server/deploy/chaos_update.sh"
    mkdir -p "$(dirname "$ULOG")"
    : > "$ULOG"
    CHAOS_WORK_DIR=$WORKDIR setsid "$REPO/server/deploy/chaos_update.sh" "${args[@]}" --yes >> "$ULOG" 2>&1 < /dev/null &
    echo "started ($cmd ${args[*]}); follow it with: chaos-ctl.sh update-log"
    ;;
  update-log)
    show_log "$ULOG" "$(lines_arg "${1:-60}")" update "no update was run"
    ;;
  publish-update)
    tag=${1:-}
    if ! [[ $tag =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || [[ $tag == *..* ]]; then
      die "publish-update TAG [--version N] [--min-package N] (TAG: a release tag like winpkg-46)"
    fi
    shift
    args=()
    while [ $# -gt 0 ]; do
      case $1 in
        --version|--min-package) { num "${2:-}" && [ "${#2}" -le 9 ]; } || die "$1 N"; args+=("$1" "$2"); shift 2 ;;
        *) die "publish-update TAG [--version N] [--min-package N]" ;;
      esac
    done
    pub="$REPO/server/deploy/publish_client_update.sh"
    [ -x "$pub" ] || die "no $pub"
    penv=()
    for k in CHAOS_SITE_DIR CHAOS_UPDATE_KEY CHAOS_UPDATE_PUBLIC CHAOS_UPDATE_REPO CHAOS_UPDATE_URL CHAOS_WORK_DIR; do
      v=$(setting "$k" "")
      [ -z "$v" ] || penv+=("$k=$v")
    done
    penv+=("CHAOS_R2_ENV=$(setting CHAOS_R2_ENV /etc/chaos/r2.env)")  # O1139
    penv+=("CHAOS_SERVER_DIR=$SERVER" "CHAOS_PAIR_KEY_DIR=${CHAOS_PAIR_KEY_DIR:-/etc/chaos/pair_keys}")  # O1126
    penv+=("CHAOS_ENV=$ENVFILE")  # publish_client_update.sh reads CHAOS_CLIENT_KEY from it (the blob key)
    mkdir -p "$(dirname "$PLOG")"
    : > "$PLOG"
    setsid env "${penv[@]}" "$pub" "${args[@]}" -- "$tag" >> "$PLOG" 2>&1 < /dev/null &
    echo "started (publish-update $tag ${args[*]}); follow it with: chaos-ctl.sh publish-log"
    ;;
  publish-apk)
    atag="" args=()
    while [ $# -gt 0 ]; do
      case $1 in
        --min-version-code) { num "${2:-}" && [ "${#2}" -le 9 ]; } || die "--min-version-code N"; args+=(--apk-min-version-code "$2"); shift 2 ;;
        --remove) args+=(--no-apk); shift ;;
        -*) die "publish-apk APKTAG [--min-version-code N] | --remove | --min-version-code N" ;;
        *) [ -z "$atag" ] || die "publish-apk: one release tag"; atag=$1; shift ;;
      esac
    done
    if [ -n "$atag" ]; then
      if ! [[ $atag =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || [[ $atag == *..* ]]; then
        die "publish-apk APKTAG (a release tag like android-31)"
      fi
      args=(--apk "$atag" "${args[@]}")
    fi
    [ "${#args[@]}" -gt 0 ] || die "publish-apk APKTAG [--min-version-code N] | --remove | --min-version-code N"
    pub="$REPO/server/deploy/publish_client_update.sh"
    [ -x "$pub" ] || die "no $pub"
    penv=()
    for k in CHAOS_SITE_DIR CHAOS_UPDATE_KEY CHAOS_UPDATE_PUBLIC CHAOS_UPDATE_REPO CHAOS_UPDATE_URL CHAOS_WORK_DIR; do
      v=$(setting "$k" "")
      [ -z "$v" ] || penv+=("$k=$v")
    done
    mkdir -p "$(dirname "$PLOG")"
    : > "$PLOG"
    setsid env "${penv[@]}" "$pub" "${args[@]}" >> "$PLOG" 2>&1 < /dev/null &
    echo "started (publish-apk ${args[*]}); follow it with: chaos-ctl.sh publish-log"
    ;;
  publish-unity)
    utag=${1:-}
    if ! [[ $utag =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || [[ $utag == *..* ]]; then
      die "publish-unity TAG [--version N] (TAG: a release tag like unity-3)"
    fi
    shift
    args=()
    while [ $# -gt 0 ]; do
      case $1 in
        --version) { num "${2:-}" && [ "${#2}" -le 9 ]; } || die "--version N"; args+=("$1" "$2"); shift 2 ;;
        *) die "publish-unity TAG [--version N]" ;;
      esac
    done
    pub="$REPO/server/deploy/publish_client_update.sh"
    [ -x "$pub" ] || die "no $pub"
    penv=()
    for k in CHAOS_SITE_DIR CHAOS_UPDATE_KEY CHAOS_UPDATE_PUBLIC CHAOS_UPDATE_REPO CHAOS_UPDATE_URL CHAOS_WORK_DIR; do
      v=$(setting "$k" "")
      [ -z "$v" ] || penv+=("$k=$v")
    done
    mkdir -p "$(dirname "$PLOG")"
    : > "$PLOG"
    setsid env "${penv[@]}" "$pub" --unity "${args[@]}" -- "$utag" >> "$PLOG" 2>&1 < /dev/null &
    echo "started (publish-unity $utag ${args[*]}); follow it with: chaos-ctl.sh publish-log"
    ;;
  publish-log)
    show_log "$PLOG" "$(lines_arg "${1:-60}")" publish "nothing was published"
    ;;
  update-check|update-apply|update-rollback|update-downloads)
    [ -n "$KIT" ] || die "kit-not-found: update-check / update-apply are for the Linux kit (set CHAOS_KIT_DIR in $CONF)"
    kup="$REPO/server/deploy/chaos_kit_update.sh"
    [ -x "$kup" ] || die "no $kup (CHAOS_REPO)"
    kargs=()
    if [ "$cmd" = update-apply ]; then
      for a in "$@"; do
        case $a in
          --no-client|--no-downloads|--no-site|--no-map) kargs+=("$a") ;;
          *) die "update-apply [--no-client] [--no-downloads] [--no-site] [--no-map]" ;;
        esac
      done
    elif [ "$cmd" = update-downloads ]; then
      for a in "$@"; do
        case $a in
          --force) kargs+=("$a") ;;
          *) die "update-downloads [--force]" ;;
        esac
      done
    else
      ufg=0
      if [ "$cmd" = update-rollback ] && [ "${1:-}" = --foreground ]; then ufg=1; shift; fi
      [ $# -eq 0 ] || die "$cmd takes no arguments"
    fi
    kenv=("CHAOS_REPO=$REPO" "CHAOS_KIT_DIR=$KIT" "CHAOS_SERVER_DIR=$SERVER" "CHAOS_ENV=$ENVFILE" "CHAOS_UNIT=$UNIT"
      "CHAOS_LOG=$LOG" "CHAOS_MYSQL=$MYSQL" "CHAOS_KIT_STATE=$KSTATE" "CHAOS_WORK_DIR=$WORKDIR")
    for k in CHAOS_UPDATE_BRANCH CHAOS_RELEASE_REPO CHAOS_BOOT_TIMEOUT CHAOS_SITE_DIR CHAOS_DL_DIR CHAOS_SITE_ENV \
      CHAOS_MAP_BRANCH CHAOS_MAP_BACKUP_DIR CHAOS_STAGING CHAOS_CACHE_DIR CHAOS_SYSTEMD_DIR \
      CHAOS_UPDATE_KEY CHAOS_UPDATE_PUBLIC CHAOS_UPDATE_REPO CHAOS_UPDATE_URL CHAOS_R2_ENV; do
      v=$(setting "$k" "")
      [ -z "$v" ] || kenv+=("$k=$v")
    done
    [ -z "$BACKUPDIR" ] || kenv+=("CHAOS_BACKUP_DIR=$BACKUPDIR")
    if [ "$cmd" = update-check ]; then
      env "${kenv[@]}" "$kup" check
      exit $?
    fi
    if [ -f "$KSTATE/.lock" ] && ! flock -n "$KSTATE/.lock" true; then
      die "update-running: an update or rollback is running (chaos-ctl.sh update-log)"
    fi
    mkdir -p "$(dirname "$ULOG")"
    : > "$ULOG"
    sub=apply
    [ "$cmd" = update-rollback ] && sub=rollback
    [ "$cmd" = update-downloads ] && sub=downloads
    if [ "${ufg:-0}" = 1 ]; then
      # a systemd-run unit ends (and takes the rollback down) with this script, so it waits
      env "${kenv[@]}" "$kup" "$sub" >> "$ULOG" 2>&1 < /dev/null
      exit $?
    fi
    setsid env "${kenv[@]}" "$kup" "$sub" "${kargs[@]}" >> "$ULOG" 2>&1 < /dev/null &
    if [ "$cmd" = update-apply ] && [ "$(unit_user)" = root ]; then
      echo "warning: the unit $UNIT runs the server as root (the engine warns about it): chaos-ctl.sh server-user fix" >&2
    fi
    echo "started ($cmd ${kargs[*]}); follow it with: chaos-ctl.sh update-log"
    ;;
  update-status)
    st="$KSTATE/state"
    if [ -f "$KSTATE/.lock" ] && ! flock -n "$KSTATE/.lock" true; then echo "running=yes"; else echo "running=no"; fi
    for k in status result time installed_release deployed_commit dl_release; do
      echo "$k=$( [ -f "$st" ] && sed -n "s/^$k=//p" "$st" | tail -n 1)"
    done
    ;;
  admin-desktop-releases|admin-desktop-asset-url)
    # The desktop admin app updates itself from the releases of this private repository without a token of its own
    # (O530): it asks the VPS. admin-desktop-releases prints the JSON list of the admin-desktop-v* releases (tag, draft,
    # asset names and sizes); admin-desktop-asset-url TAG NAME prints the short-lived signed address of one asset
    # (the app downloads it with curl; the signature check in the app stays the gate). The token never leaves the VPS.
    need_gh
    command -v curl >/dev/null 2>&1 || die "curl-not-found: install curl"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found: install python3"
    [[ $GH_REPO =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "CHAOS_RELEASE_REPO must be OWNER/REPO"
    if [ "$cmd" = admin-desktop-releases ]; then
      [ $# -eq 0 ] || die "admin-desktop-releases (no arguments)"
      adbody=$(mktemp) || die "mktemp failed"
      trap 'rm -f "$adbody"' EXIT
      adcode=$(chaos_gh_api GET "/repos/$GH_REPO/releases?per_page=30" "$adbody")
      if [ "$adcode" != 200 ]; then
        adwhy=$(chaos_gh_explain "$adcode" "$GH_REPO")
        die "${adwhy:-github-unreachable: HTTP $adcode from api.github.com}"
      fi
      python3 -I - "$adbody" <<'PY' || die "bad-answer: GitHub's answer was not understood"
import json, re, sys
data = json.load(open(sys.argv[1], encoding='utf-8'))
out = []
for r in data if isinstance(data, list) else []:
    tag = str(r.get('tag_name', ''))
    if not re.fullmatch(r'admin-desktop-v[0-9][0-9A-Za-z.+-]{0,30}', tag):
        continue
    assets = []
    for a in r.get('assets') or []:
        name = str(a.get('name', ''))
        if re.fullmatch(r'cinders-admin[A-Za-z0-9._-]{0,40}', name):
            assets.append({'name': name, 'size': int(a.get('size') or 0)})
    out.append({'tag_name': tag, 'draft': bool(r.get('draft')), 'assets': assets})
print(json.dumps(out, separators=(',', ':')))
PY
    else
      [ $# -eq 2 ] || die "admin-desktop-asset-url TAG NAME"
      adtag=$1 adname=$2
      [[ $adtag =~ ^admin-desktop-v[0-9][0-9A-Za-z.+-]{0,30}$ ]] || die "admin-desktop-asset-url: TAG is an admin-desktop-v release tag"
      [[ $adname =~ ^cinders-admin[A-Za-z0-9._-]{0,40}$ ]] || die "admin-desktop-asset-url: NAME is a cinders-admin file of the release"
      chaos_gh_asset_id "$GH_REPO" "$adtag" "$adname" || die "${CHAOS_GH_WHY:-no-asset: $adname}"
      read -r adcode adurl _ <<< "$(chaos_gh_asset_url "$GH_REPO" "$CHAOS_GH_ID")"
      if [ "$adcode" != 302 ] || [[ ${adurl:-} != https://* ]] || [[ $adurl == *[[:space:]\"\']* ]]; then
        adwhy=$(chaos_gh_explain "${adcode:-000}" "$GH_REPO")
        die "${adwhy:-download-failed: GitHub gave no address for $adname (HTTP ${adcode:-000})}"
      fi
      printf '%s\n' "$adurl"
    fi
    ;;
  engine-build|engine-build-token-set|github-token-set|github-token-status)
    # Rebuild the server engine in GitHub Actions (windows-package.yml, manual) from the admin app, O436, and the one
    # GitHub token of the VPS (O530). The token (a fine-grained GitHub token for this repository only: Contents read,
    # Metadata read, Actions read and write) lives in a root-only file, comes in on stdin, is never printed, and reaches
    # curl as a config line on its stdin: it never shows in ps. engine-build-token-set is the name of before O530.
    need_gh
    EB_STATE="$KSTATE/engine-build"
    EB_TOKEN=$(chaos_gh_token_file)
    EB_REPO=$GH_REPO
    EB_BRANCH=$(setting CHAOS_UPDATE_BRANCH main)
    EB_SITE=$(setting CHAOS_SITE_DIR /var/www/chaos)
    EB_WF=windows-package.yml
    EB_BODY=""
    [[ $EB_REPO =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "CHAOS_RELEASE_REPO must be OWNER/REPO"
    { [[ $EB_BRANCH =~ ^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$ ]] && [[ $EB_BRANCH != *..* ]]; } || die "bad CHAOS_UPDATE_BRANCH"
    command -v curl >/dev/null 2>&1 || die "curl-not-found: install curl"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found: install python3"
    EB_TOKEN_RE=$CHAOS_GH_TOKEN_RE
    # the token from its file, or nothing when the file is missing or holds no token
    eb_token() { chaos_gh_token; }
    # eb_api METHOD PATH [JSON]: prints the HTTP code, the answer is in the file $EB_BODY. The config line with the token
    # goes to curl on stdin (printf is a builtin: no process shows it); the JSON body holds no secret.
    eb_api() { chaos_gh_api "$1" "$2" "$EB_BODY" "${3:-}"; }
    # eb_py runs|jobs|release FILE [all]: reads GitHub's JSON, prints tab separated fields made only of safe characters
    eb_py() {
      python3 -I - "$@" <<'PY'
import json, re, sys, time
from datetime import datetime, timezone
kind, path = sys.argv[1], sys.argv[2]
try:
    data = json.load(open(path, encoding='utf-8'))
except Exception:
    sys.exit(2)
def clean(s, n=80):
    return re.sub(r'[^A-Za-z0-9 ._:()/+-]', '', str(s))[:n]
def ts(s):
    try:
        return datetime.strptime(str(s), '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp()
    except Exception:
        return None
if kind == 'runs':
    runs = [r for r in data.get('workflow_runs') or [] if isinstance(r.get('id'), int)]
    if not runs:
        print('none')
        sys.exit(0)
    r = max(runs, key=lambda x: x['id'])
    status, concl = str(r.get('status')), str(r.get('conclusion') or '')
    if status == 'completed':
        state = 'success' if concl == 'success' else 'failure'
    elif status == 'in_progress':
        state = 'in_progress'
    else:
        state = 'queued'
    done = state in ('success', 'failure')
    created, updated = str(r.get('created_at') or ''), str(r.get('updated_at') or '')
    a = ts(created)
    b = ts(updated) if done else time.time()
    elapsed = int(max(0, b - a)) if a and b else 0
    sha = re.sub(r'[^0-9a-f]', '', str(r.get('head_sha') or ''))[:7]
    url = str(r.get('html_url') or '')
    if not re.fullmatch(r'https://github\.com/[A-Za-z0-9_./-]{1,200}', url):
        url = ''
    print('\t'.join([state, str(r['id']), str(int(r.get('run_number') or 0)), clean(created, 30) or '-',
                     (clean(updated, 30) if done else '') or '-', concl or '-', sha or '-', str(elapsed), url or '-']))
elif kind == 'jobs':
    jobs = data.get('jobs') or []
    total = len(jobs)
    done = sum(1 for j in jobs if j.get('status') == 'completed')
    cur = next((j for j in jobs if j.get('status') == 'in_progress'), None)
    cur_step = ''
    if cur:
        st = next((s for s in cur.get('steps') or [] if s.get('status') == 'in_progress'), None)
        cur_step = clean(st.get('name')) if st else ''
    bad = next((j for j in jobs if j.get('status') == 'completed' and j.get('conclusion') in ('failure', 'cancelled', 'timed_out')), None)
    bad_step = ''
    if bad:
        st = next((s for s in bad.get('steps') or [] if s.get('conclusion') in ('failure', 'cancelled', 'timed_out')), None)
        bad_step = clean(st.get('name')) if st else ''
    print('\t'.join([clean(cur.get('name')) if cur else '-', cur_step or '-', '%d/%d' % (done, total),
                     clean(bad.get('name')) if bad else '-', bad_step or '-']))
    if len(sys.argv) > 3 and sys.argv[3] == 'all':
        for j in jobs:
            print('J\t%s\t%s' % (clean(j.get('name')), clean(j.get('conclusion') or j.get('status'))))
            for s in j.get('steps') or []:
                if s.get('conclusion') not in (None, 'success', 'skipped'):
                    print('S\t%s\t%s' % (clean(s.get('name')), clean(s.get('conclusion') or s.get('status'))))
elif kind == 'release':
    names = {a.get('name') for a in data.get('assets') or []}
    print('yes' if 'CindersOfChaos-Server-Linux.tar.gz' in names else 'no')
PY
    }
    # the newest run of the workflow on the branch: sets EB_* (EB_STATE_NOW none|queued|in_progress|success|failure|unknown)
    eb_load() {
      local code line
      EB_ERR="" EB_RUN="" EB_NUM="" EB_STARTED="" EB_FINISHED="" EB_CONCL="" EB_SHA="" EB_ELAPSED=0 EB_URL=""
      code=$(eb_api GET "/repos/$EB_REPO/actions/workflows/$EB_WF/runs?event=workflow_dispatch&branch=$EB_BRANCH&per_page=10")
      # a private repository and no token saved: the same answer as every other GitHub access (O530)
      if [ -z "$(eb_token)" ]; then
        case $code in 401|403|404) EB_STATE_NOW=unknown; EB_ERR=$(chaos_gh_explain "$code" "$EB_REPO"); return 1 ;; esac
      fi
      case $code in
        200) ;;
        401) EB_STATE_NOW=unknown; EB_ERR="token-refused: GitHub refused the token (401): save a new one with github-token-set"; return 1 ;;
        403|404) EB_STATE_NOW=unknown; EB_ERR="no-access: GitHub says $code: the token needs Actions read and write on $EB_REPO (github-token-set)"; return 1 ;;
        *) EB_STATE_NOW=unknown; EB_ERR="github-unreachable: HTTP $code from api.github.com"; return 1 ;;
      esac
      line=$(eb_py runs "$EB_BODY") || { EB_STATE_NOW=unknown; EB_ERR="bad-answer: GitHub's answer was not understood"; return 1; }
      if [ "$line" = none ]; then EB_STATE_NOW=none; return 0; fi
      IFS=$'\t' read -r EB_STATE_NOW EB_RUN EB_NUM EB_STARTED EB_FINISHED EB_CONCL EB_SHA EB_ELAPSED EB_URL <<< "$line"
      [ "$EB_FINISHED" != - ] || EB_FINISHED=""
      return 0
    }
    # the client build of the live client update (min_package of the signed manifest), empty when none
    eb_live_client() {
      python3 -I - "$EB_SITE/updates/live/manifest.json" <<'PY' 2>/dev/null
import json, sys
n = int(json.loads(json.load(open(sys.argv[1]))['payload'])['min_package'])
print(n if 1 <= n <= 65535 else '')
PY
    }
    eb_kit_state() { [ -f "$KSTATE/state" ] && sed -n "s/^$1=//p" "$KSTATE/state" | tail -n 1; }
    eb_git() { chaos_gh_git -C "$REPO" -c safe.directory="$REPO" "$@"; }
    # Is the client program changed since the live client's commit? Needs $live (the live min_package, may be empty).
    # Sets EB_CC no|yes|unknown, EB_CC_WHY (an error word and text when unknown), EB_HEAD (the branch head), EB_BASE.
    eb_client_check() {
      EB_CC=unknown EB_CC_WHY="" EB_HEAD="" EB_BASE=""
      command -v git >/dev/null 2>&1 || { EB_CC_WHY="git-not-found: install git"; return 0; }
      { [ -d "$REPO/.git" ] || [ -f "$REPO/.git" ]; } || { EB_CC_WHY="no repository checkout at $REPO (update-apply first)"; return 0; }
      if ! eb_git fetch -q origin "$EB_BRANCH" 2>/dev/null; then
        local fw
        fw=$(chaos_gh_git_why "$EB_REPO") || fw=""
        EB_CC_WHY="fetch-failed: cannot fetch $EB_BRANCH from origin in $REPO${fw:+ ($fw)}"
        return 0
      fi
      EB_HEAD=$(eb_git rev-parse FETCH_HEAD 2>/dev/null) || { EB_CC_WHY="fetch-failed: no FETCH_HEAD"; return 0; }
      # a number published after an earlier engine-build with a new number: its commit is now the baseline
      if [ -f "$EB_STATE/pending_client" ]; then
        local pn pc
        read -r pn pc < "$EB_STATE/pending_client" || true
        if num "${pn:-}" && [ -n "$live" ] && [ "$live" -ge "$pn" ] && [[ ${pc:-} =~ ^[0-9a-f]{40}$ ]]; then
          printf '%s\n' "$pc" > "$EB_STATE/client_exe_commit"
          rm -f "$EB_STATE/pending_client"
        fi
      fi
      [ -f "$EB_STATE/client_exe_commit" ] && EB_BASE=$(head -c 40 "$EB_STATE/client_exe_commit" | tr -dc 0-9a-f)
      [ -n "$EB_BASE" ] || EB_BASE=$(eb_kit_state deployed_commit | tr -dc 0-9a-f)
      [ -n "$EB_BASE" ] || { EB_CC_WHY="client-check-failed: no commit to compare the client program with (run update-apply once, or use --new-client)"; return 0; }
      eb_git cat-file -e "$EB_BASE^{commit}" 2>/dev/null \
        || { EB_CC_WHY="client-check-failed: commit ${EB_BASE:0:7} is not in the checkout $REPO; use --new-client if the client program changed"; return 0; }
      eb_git diff --quiet "$EB_BASE" "$EB_HEAD" -- client/base-patches client/overlay/src client/tools/chaos_hardening.cmake launcher
      case $? in
        0) EB_CC=no ;;
        1) EB_CC=yes ;;
        *) EB_CC_WHY="client-check-failed: git diff failed" ;;
      esac
      return 0
    }
    # O1126: the pair key of the VPS decides whether a build ships its sprites encrypted. eb_encrypt sets EB_ENC yes|no
    # (yes: the key of the branch's pair is installed), EB_LIVE_ENC (the live client is encrypted) and EB_PAIR. Going from
    # one to the other changes the client program (CHAOS_REQUIRE_PAIR_KEY), so it needs a new client number.
    eb_encrypt() {
      EB_ENC=no EB_LIVE_ENC=no EB_PAIR=""
      EB_PAIR=$(eb_git show "$EB_HEAD:server/tools/client_pair.py" 2>/dev/null | sed -n 's/^PAIR_ASSETS *= *\([0-9]\{1,5\}\).*/\1/p' | head -n 1)
      if [ -n "$EB_PAIR" ] && [ -s "${CHAOS_PAIR_KEY_DIR:-/etc/chaos/pair_keys}/$EB_PAIR" ]; then EB_ENC=yes; fi
      if python3 -I -c 'import json, sys
sys.exit(0 if json.load(open(sys.argv[1]))["protections"]["pair_key"] is True else 1)' "$EB_SITE/updates/live/hardening.json" 2>/dev/null; then
        EB_LIVE_ENC=yes
      fi
      if [ "$EB_ENC" != "$EB_LIVE_ENC" ] && [ "$EB_CC" = no ]; then EB_CC=yes; fi
    }
    # eb_guard_add N: puts build N into clientGuardBuilds of config.lua (old builds stay). Prints added | present | any
    # (the list is empty: every build is accepted) | missing (no file or no such line). A backup is kept when it changes.
    eb_guard_add() {
      python3 -I "$(dirname -- "$SELF")/chaos_guard_builds.py" add "$SERVER/config.lua" "$1"
    }
    case $cmd in
      engine-build-token-set|github-token-set)
        [ $# -eq 0 ] || die "$cmd (no arguments; the GitHub token on stdin, one line, empty removes it)"
        etok=""
        IFS= read -r -t 30 -n 400 etok; erc=$?
        [ "$erc" -le 128 ] || die "no token on stdin (timed out)"
        etok=${etok%$'\r'}
        ex=""
        if IFS= read -r -t 2 -n 1 ex && [ -n "$ex" ]; then unset etok; die "one line only on stdin; nothing changed"; fi
        etok=${etok#"${etok%%[![:space:]]*}"}
        etok=${etok%"${etok##*[![:space:]]}"}
        if [ -z "$etok" ]; then
          while IFS= read -r ef; do rm -f -- "$ef"; done < <(chaos_gh_token_files)
          echo "$cmd: token removed (the VPS cannot reach the private repository until a new token is saved)"
          exit 0
        fi
        if ! [[ $etok =~ $EB_TOKEN_RE ]]; then
          unset etok
          die "that is not a GitHub token (github_pat_... of a fine-grained token); nothing changed"
        fi
        EB_BODY=$(mktemp) || die "mktemp failed"
        trap 'rm -f "$EB_BODY"' EXIT
        # eb_probe PATH: the HTTP code of one GET with the new token (its config line goes to curl on stdin)
        eb_probe() {
          local pc
          pc=$(printf 'url = "https://api.github.com%s"\nheader = "Accept: application/vnd.github+json"\nheader = "User-Agent: chaos-ctl"\nheader = "Authorization: Bearer %s"\n' \
            "$1" "$etok" | curl -K - -sS --proto '=https' -o "$EB_BODY" -w '%{http_code}' --max-time 30 2>/dev/null) || pc=${pc:-000}
          printf '%s' "${pc:-000}"
        }
        # the token is checked against GitHub before it is kept: a refused one is never saved
        if [ "$cmd" = github-token-set ]; then
          # Contents and Metadata read (the branch of the update), then Actions (engine-build only)
          ecode=$(eb_probe "/repos/$EB_REPO/branches/$EB_BRANCH")
          case $ecode in
            200) emsg="Contents: ok" ;;
            401) unset etok; die "token-refused: GitHub refused the token (401); nothing changed" ;;
            403|404) unset etok; die "no-access: GitHub says $ecode: the token does not reach $EB_REPO (repository access: only this repository; Contents read, Metadata read); nothing changed" ;;
            *) emsg="Contents: not checked (HTTP ${ecode:-000})" ;;
          esac
          acode=$(eb_probe "/repos/$EB_REPO/actions/workflows/$EB_WF")
          case $acode in
            200) emsg="$emsg. Actions: ok (write access is only proven by the first Recompilar)" ;;
            403|404) emsg="$emsg. Actions: no access (updates work; Recompilar engine needs Actions read and write)" ;;
            *) emsg="$emsg. Actions: not checked (HTTP ${acode:-000})" ;;
          esac
        else
          ecode=$(eb_probe "/repos/$EB_REPO/actions/workflows/$EB_WF")
          case $ecode in
            200) emsg="GitHub accepted it (read access to $EB_REPO; write access is only proven by the first Recompilar)" ;;
            401) unset etok; die "token-refused: GitHub refused the token (401); nothing changed" ;;
            403|404) unset etok; die "no-access: GitHub says $ecode: the token does not reach $EB_REPO (repository access, Actions read and write); nothing changed" ;;
            *) emsg="GitHub could not be asked (HTTP ${ecode:-000}); the token was kept without a check" ;;
          esac
        fi
        install -d -m 0755 "$(dirname -- "$EB_TOKEN")" || die "cannot create $(dirname -- "$EB_TOKEN")"
        ereal=$(readlink -m -- "$EB_TOKEN")
        etmp=$(mktemp "$ereal.XXXXXX") || die "cannot write next to $EB_TOKEN"
        chmod 0600 "$etmp"
        printf '%s\n' "$etok" > "$etmp" || { rm -f "$etmp"; die "cannot write $EB_TOKEN"; }
        unset etok
        mv -f -- "$etmp" "$ereal" || { rm -f "$etmp"; die "cannot replace $EB_TOKEN"; }
        echo "$cmd: saved in $EB_TOKEN (mode 600). $emsg"
        ;;
      github-token-status)
        # one question to GitHub without the token (is the repository public?) and two with it; key=value lines
        [ $# -eq 0 ] || die "github-token-status (no arguments)"
        EB_BODY=$(mktemp) || die "mktemp failed"
        trap 'rm -f "$EB_BODY"' EXIT
        have=no
        [ -z "$(eb_token)" ] || have=yes
        echo "token=$have"
        echo "file=$EB_TOKEN"
        echo "repo=$EB_REPO"
        pcode=$(CHAOS_GH_NOAUTH=1 eb_api GET "/repos/$EB_REPO")
        case $pcode in
          200) priv=no ;;
          401|403|404) priv=yes ;;
          *) priv=unknown ;;
        esac
        echo "private=$priv"
        contents=none actions=none why=""
        if [ "$have" = yes ]; then
          ccode=$(eb_api GET "/repos/$EB_REPO/branches/$EB_BRANCH")
          case $ccode in
            200) contents=ok ;;
            401) contents=refused ;;
            403|404) contents=no-access ;;
            *) contents=unknown ;;
          esac
          acode=$(eb_api GET "/repos/$EB_REPO/actions/workflows/$EB_WF")
          case $acode in
            200) actions=ok ;;
            401) actions=refused ;;
            403|404) actions=no-access ;;
            *) actions=unknown ;;
          esac
          [ "$contents" = ok ] || why=$(chaos_gh_explain "$ccode" "$EB_REPO")
        elif [ "$priv" = yes ]; then
          why=$(chaos_gh_explain "$pcode" "$EB_REPO")
        fi
        echo "contents=$contents"
        echo "actions=$actions"
        if [ "$contents" = ok ] || { [ "$have" = no ] && [ "$priv" = no ]; }; then echo "ready=yes"; else echo "ready=no"; fi
        [ -z "$why" ] || echo "error=$why"
        ;;
      engine-build)
        sub=${1:-status}
        [ $# -eq 0 ] || shift
        EB_BODY=$(mktemp) || die "mktemp failed"
        trap 'rm -f "$EB_BODY"' EXIT
        mkdir -p "$EB_STATE" || die "cannot create $EB_STATE"
        case $sub in
          status|log)
            if [ "$sub" = status ]; then [ $# -eq 0 ] || die "engine-build status"; fi
            if [ "$sub" = log ]; then [ $# -le 1 ] || die "engine-build log [N]"; fi
            if [ -n "$(eb_token)" ]; then echo "token=yes"; else echo "token=no"; fi
            echo "repo=$EB_REPO"
            echo "branch=$EB_BRANCH"
            if ! eb_load; then
              echo "state=unknown"
              echo "error=$EB_ERR"
              exit 1
            fi
            echo "state=$EB_STATE_NOW"
            lc=$(eb_live_client)
            echo "client_build=${lc:-unknown}"
            inst=$(eb_kit_state installed_release)
            num "$inst" || inst=unknown
            echo "installed_release=$inst"
            if [ -n "$lc" ]; then
              echo "client_next=$((lc + 1))"
              # the check fetches the branch: not while a build runs (the app asks every 20 s then)
              if [ "$EB_STATE_NOW" = queued ] || [ "$EB_STATE_NOW" = in_progress ]; then :; else
                live=$lc
                eb_client_check
                eb_encrypt
                echo "client_changed=$EB_CC"
                echo "encrypt_pair=$EB_ENC"
              fi
            fi
            jline=""
            if [ "$EB_STATE_NOW" = none ]; then
              echo "release_newer=no"
            else
              echo "run_id=$EB_RUN"
              echo "run_number=$EB_NUM"
              echo "started=$EB_STARTED"
              echo "finished=$EB_FINISHED"
              echo "elapsed_s=$EB_ELAPSED"
              echo "commit=$EB_SHA"
              echo "conclusion=$EB_CONCL"
              echo "url=$EB_URL"
              ready=unknown
              newer=no
              if [ "$EB_STATE_NOW" = success ]; then
                echo "release_tag=winpkg-$EB_NUM"
                rcode=$(eb_api GET "/repos/$EB_REPO/releases/tags/winpkg-$EB_NUM")
                if [ "$rcode" = 200 ]; then ready=$(eb_py release "$EB_BODY" || echo unknown)
                elif [ "$rcode" = 404 ]; then ready=no; fi
                if [ "$ready" = yes ] && { [ "$inst" = unknown ] || [ "$EB_NUM" -gt "$inst" ]; }; then newer=yes; fi
                echo "release_ready=$ready"
              fi
              echo "release_newer=$newer"
              if [ "$EB_STATE_NOW" != queued ]; then
                jall=""; [ "$sub" = log ] && jall=all
                jcode=$(eb_api GET "/repos/$EB_REPO/actions/runs/$EB_RUN/jobs?per_page=100")
                [ "$jcode" = 200 ] && jline=$(eb_py jobs "$EB_BODY" "$jall")
              fi
              if [ -n "$jline" ]; then
                IFS=$'\t' read -r jcur jstep jdone jbad jbadstep <<< "$(head -n 1 <<< "$jline")"
                echo "job=$jcur"
                echo "step=$jstep"
                echo "jobs_done=$jdone"
                echo "failed_job=$jbad"
                echo "failed_step=$jbadstep"
              fi
            fi
            if [ "$sub" = log ]; then
              echo "@jobs"
              if [ -n "$jline" ]; then
                tail -n +2 <<< "$jline" | while IFS=$'\t' read -r jk jn jv; do
                  if [ "$jk" = J ]; then echo "$jn: $jv"; else echo "  step $jn: $jv"; fi
                done
              else
                echo "(no jobs yet)"
              fi
              echo "@history"
              if [ -f "$EB_STATE/log" ]; then tail -n "$(lines_arg "${1:-20}")" "$EB_STATE/log"; else echo "(no engine-build start yet)"; fi
            fi
            ;;
          start)
            ecb="" enew=0
            while [ $# -gt 0 ]; do
              case $1 in
                --client-build) num "${2:-}" || die "engine-build start [--client-build N | --new-client]"; ecb=$((10#$2)); shift 2 ;;
                --new-client) enew=1; shift ;;
                *) die "engine-build start [--client-build N | --new-client]" ;;
              esac
            done
            [ -n "$(eb_token)" ] || die "token-missing: no GitHub token saved ($EB_TOKEN); save one first: github-token-set (admin app: Definir token do GitHub)"
            command -v git >/dev/null 2>&1 || die "git-not-found: install git"
            { [ -d "$REPO/.git" ] || [ -f "$REPO/.git" ]; } || die "no repository checkout at $REPO (update-apply first)"
            exec 8>"$EB_STATE/.lock"
            flock -n 8 || die "build-running: another engine-build start is running; try again in a moment"
            eb_load || die "${EB_ERR:-cannot read the runs}"
            case $EB_STATE_NOW in
              queued|in_progress) die "build-running: run $EB_RUN is $EB_STATE_NOW on GitHub (engine-build status); wait for it" ;;
            esac
            before=${EB_RUN:-0}
            # the client build rule (docs/ADMIN_APP.md "Recompilar engine"): never below the live client update's
            # min_package, and the live number only while the client program is unchanged
            live=$(eb_live_client)
            if [ "$enew" = 1 ]; then
              [ -n "$live" ] || die "client-build-unknown: no live client update ($EB_SITE/updates/live/manifest.json) to count from; give the number: engine-build start --client-build N"
              [ -z "$ecb" ] || die "engine-build start takes --client-build N or --new-client, not both"
              cb=$((live + 1))
            elif [ -z "$live" ]; then
              [ -n "$ecb" ] || die "client-build-unknown: no live client update ($EB_SITE/updates/live/manifest.json); give the number: engine-build start --client-build N"
              cb=$ecb
            else
              cb=${ecb:-$live}
              [ "$cb" -ge "$live" ] || die "client-build-backwards: $cb is below the live client build $live; a build never goes backwards"
            fi
            { [ "$cb" -ge 1 ] && [ "$cb" -le 65535 ]; } || die "client-build must be 1..65535"
            eb_client_check
            eb_encrypt
            # never from an encrypted client back to an open one by accident: a new pair needs its key first
            if [ "$EB_LIVE_ENC" = yes ] && [ "$EB_ENC" = no ]; then
              die "pair-key-missing: the live client is encrypted and this server has no key for sprite pair ${EB_PAIR:-unknown}; save it first: pair-key-install ${EB_PAIR:-N} (admin app: Chave das sprites > Gravar chave), the same key as the GitHub secret CHAOS_PAIR_KEY"
            fi
            newnum=0
            if [ -n "$live" ] && [ "$cb" -gt "$live" ]; then newnum=1; fi
            if [ "$newnum" = 1 ]; then
              # a new number: only the branch head is needed; the guard list is edited with the kit update stopped
              [ -n "$EB_HEAD" ] || die "${EB_CC_WHY:-fetch-failed}"
              if [ -f "$KSTATE/.lock" ] && ! flock -n "$KSTATE/.lock" true; then
                die "update-running: an update or rollback is running (chaos-ctl.sh update-log); start the build when it ends"
              fi
            else
              [ "$EB_CC" != unknown ] || die "${EB_CC_WHY:-client-check-failed}"
              [ "$EB_CC" = no ] || die "client-changed: the client program (client/base-patches, client/overlay/src, launcher, or its sprite encryption) changed since ${EB_BASE:0:7}; build number $cb would name two different exes. Use a new client number: engine-build start --new-client (build $((${live:-$cb} + 1)); the app has the button Recompilar com client novo)"
            fi
            head=$EB_HEAD
            encin=""
            [ "$EB_ENC" = no ] || encin=',"encrypt_pair":"true","obfuscate":"true"'
            body=$(printf '{"ref":"%s","inputs":{"client_build":"%s","allow_dev_key":"false"%s}}' "$EB_BRANCH" "$cb" "$encin")
            dcode=$(eb_api POST "/repos/$EB_REPO/actions/workflows/$EB_WF/dispatches" "$body")
            case $dcode in
              204) ;;
              401) die "token-refused: GitHub refused the token (401); save a new one with github-token-set" ;;
              403|404) die "no-access: GitHub says $dcode: the token needs Actions read and write on $EB_REPO (and the workflow must exist on $EB_BRANCH)" ;;
              422) die "workflow-refused: GitHub says 422: the workflow $EB_WF has no workflow_dispatch on $EB_BRANCH, or an input was refused" ;;
              *) die "dispatch-failed: HTTP ${dcode:-000} from api.github.com" ;;
            esac
            guard=""
            if [ "$newnum" = 1 ]; then
              printf '%s %s\n' "$cb" "$head" > "$EB_STATE/pending_client"
              guard=$(eb_guard_add "$cb")
            fi
            # the dispatch answers 204 without the run: look for the one newer than before (about 30 s at most)
            nrun=""
            for _ in 1 2 3 4 5 6 7 8 9 10; do
              sleep "${CHAOS_EB_WAIT:-3}"
              if eb_load && [ "${EB_RUN:-0}" -gt "$before" ] 2>/dev/null; then nrun=$EB_RUN; break; fi
            done
            printf '[%s] start branch=%s commit=%s client_build=%s run=%s\n' "$(date '+%F %T')" "$EB_BRANCH" "${head:0:7}" "$cb" "${nrun:-unknown}" >> "$EB_STATE/log"
            echo "started=yes"
            echo "run_id=${nrun:-unknown}"
            echo "branch=$EB_BRANCH"
            echo "commit=${head:0:7}"
            echo "client_build=$cb"
            echo "encrypt_pair=$EB_ENC"
            if [ "$newnum" = 1 ]; then
              echo "new_client=yes"
              echo "guard=$guard"
              case $guard in
                added) echo "note: build $cb added to clientGuardBuilds of $SERVER/config.lua (older builds stay; the engine reads it at its next start, which update-apply does)" ;;
                present) echo "note: build $cb was already in clientGuardBuilds" ;;
                any) echo "note: clientGuardBuilds is empty, so every build is accepted; nothing to add" ;;
                *) echo "note: could not edit clientGuardBuilds in $SERVER/config.lua: add $cb to it by hand before update-apply" ;;
              esac
              echo "note: players get the new client (build $cb) through the updater after update-apply; build and publish an Android APK of code $cb (android-client.yml) so the phones can play"
            fi
            echo "next: chaos-ctl.sh engine-build status; when it says success, update-apply installs the new engine"
            ;;
          *) die "engine-build [status | start [--client-build N | --new-client] | log [N]]" ;;
        esac
        ;;
    esac
    ;;
  auto-update)
    # One automatic update a day at the server save (O767, server/README.md "Automatic daily update (O767)"). Two
    # timers, off until the owner turns them on: chaos-autoupdate-prep.timer (3 h before the save: starts the builds
    # whose inputs changed, at most once a day) and chaos-autoupdate.timer (45 min before the save: the kit update with
    # --at-save, so the daily save is the one restart, then the client pair and the Android APK). Every GitHub call goes
    # through chaos_github.sh (O530). Nothing of a run reaches a command line as text: commits, tags and numbers are
    # checked before use.
    need_gh
    AUSTATE=$(setting CHAOS_AUTOUPDATE_STATE /var/lib/chaos/autoupdate)
    AUST="$AUSTATE/state"
    AULOG="$AUSTATE/log"
    AUBRANCH=$(setting CHAOS_UPDATE_BRANCH main)
    { [[ $AUBRANCH =~ ^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$ ]] && [[ $AUBRANCH != *..* ]]; } || die "bad CHAOS_UPDATE_BRANCH"
    [[ $GH_REPO =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "CHAOS_RELEASE_REPO must be OWNER/REPO"
    AUSITE=$(setting CHAOS_SITE_DIR /var/www/chaos)
    # the lead times (minutes before the save): the prep covers the slowest Windows package of the last runs (75 min,
    # a cold vcpkg cache) twice; the save run leaves the staging install (backup, download, install_all on a copy) time
    # to finish before the save
    AU_PREP_LEAD=180
    AU_SAVE_LEAD=45
    # paths whose change needs a new build: the Windows package (engine, client, launcher, the pair number), the
    # Android game client, the admin app
    AU_WIN_PATHS=(server/src-patches client launcher crates tools/windows tools/linux .github/workflows/windows-package.yml)
    AU_APK_PATHS=(client/android client/base-patches client/overlay/src client/tools/chaos_hardening.cmake
      .github/workflows/android-client.yml)
    AU_ADMIN_PATHS=(android .github/workflows/admin-app.yml)
    { mkdir -p "$AUSTATE" && chmod 0700 "$AUSTATE"; } || die "cannot create $AUSTATE"
    au_get() { [ -f "$AUST" ] && sed -n "s/^$1=//p" "$AUST" | tail -n 1; return 0; }
    # au_set KEY=VALUE...: one line each, values made of plain characters only (unique temp files avoid concurrent mv races)
    au_set() {
      local tmp tmp2 kv v
      tmp=$(mktemp "$AUST.tmp.XXXXXX") || return 1
      if [ -f "$AUST" ]; then cp "$AUST" "$tmp"; else : > "$tmp"; fi
      for kv in "$@"; do
        v=$(printf '%s' "${kv#*=}" | tr -d '\r\n' | tr -c 'A-Za-z0-9 ._:,;()/+=@#>-' '_' | cut -c1-300)
        tmp2=$(mktemp "$AUST.tmp.XXXXXX") || { rm -f "$tmp"; return 1; }
        grep -v "^${kv%%=*}=" "$tmp" > "$tmp2" || true
        printf '%s=%s\n' "${kv%%=*}" "$v" >> "$tmp2"
        mv -f "$tmp2" "$tmp"
      done
      mv -f "$tmp" "$AUST"
    }
    au_log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*" >> "$AULOG"; }
    # the owner hears about it in the Discord bot's DMs (the outbox of O398); no bot: the log and the status only
    au_dm() {
      local box="$BOTDATA/outbox" grp f
      [ -d "$BOTDATA" ] && id "$BOTUSER" >/dev/null 2>&1 || return 0
      grp=$(id -gn "$BOTUSER") || return 0
      install -d -m 0750 -o "$BOTUSER" -g "$grp" "$box" 2>/dev/null || return 0
      f=$(mktemp "$AUSTATE/dm.XXXXXX") || return 0
      printf '**Atualização automática (O767)**\n%s\n' "$1" > "$f"
      install -m 0640 -o "$BOTUSER" -g "$grp" "$f" "$box/autoupdate-$(date +%Y%m%d-%H%M%S)-$RANDOM.md" 2>/dev/null || true
      rm -f "$f"
    }
    au_kv() { sed -n "s/^$1=//p" <<< "$2" | head -n 1; }
    # the game's daily save: HH:MM of the serversave.lua line of globalevents.xml that is not commented out
    au_game_time() {
      local line
      line=$(grep -F 'serversave.lua' "$SERVER/data/globalevents/globalevents.xml" 2>/dev/null | grep -vF '<!--' | head -n 1)
      [[ $line =~ time=\"([0-9]{1,2}):([0-9]{2}) ]] || return 0
      printf '%02d:%s' "$((10#${BASH_REMATCH[1]}))" "${BASH_REMATCH[2]}"
    }
    au_valid_time() { [[ ${1:-} =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]]; }
    # the save time the timers follow: the one set with "time", else the game's, else 06:00
    au_save_time() {
      local t
      t=$(au_get save_time)
      au_valid_time "$t" || t=$(au_game_time)
      au_valid_time "$t" || t=06:00
      printf '%s' "$t"
    }
    au_minus() {  # HH:MM minus N minutes, over midnight
      local h=$((10#${1%:*})) m=$((10#${1#*:})) n
      n=$(( ((h * 60 + m - $2) % 1440 + 1440) % 1440 ))
      printf '%02d:%02d' $((n / 60)) $((n % 60))
    }
    # seconds from now to the next HH:MM (local time)
    au_until() {
      local now tgt
      now=$(date +%s)
      tgt=$(date -d "today $1" +%s 2>/dev/null) || { echo 0; return 0; }
      [ "$tgt" -gt "$now" ] || tgt=$((tgt + 86400))
      echo $((tgt - now))
    }
    au_g() { chaos_gh_git -C "$REPO" -c safe.directory="$REPO" "$@"; }
    au_git_ok() { command -v git >/dev/null 2>&1 && { [ -d "$REPO/.git" ] || [ -f "$REPO/.git" ]; }; }
    # the PAIR_ASSETS of server/tools/client_pair.py at a commit (empty when unknown)
    au_pair_at() {
      au_g show "$1:server/tools/client_pair.py" 2>/dev/null | sed -n 's/^PAIR_ASSETS *= *\([0-9]\{1,3\}\).*/\1/p' | head -n 1
    }
    # does any of the paths differ between two commits? yes | no | unknown (a commit not in the checkout: fetched once)
    au_changed() {
      local a=$1 b=$2
      shift 2
      [[ $a =~ ^[0-9a-f]{40}$ ]] || { echo unknown; return 0; }
      if ! au_g cat-file -e "$a^{commit}" 2>/dev/null; then
        au_g fetch -q origin "$a" 2>/dev/null || true
        au_g cat-file -e "$a^{commit}" 2>/dev/null || { echo unknown; return 0; }
      fi
      au_g diff --quiet "$a" "$b" -- "$@" 2>/dev/null
      case $? in 0) echo no ;; 1) echo yes ;; *) echo unknown ;; esac
    }
    AUBODY=""
    au_api() { chaos_gh_api "$1" "$2" "$AUBODY" "${3:-}"; }
    # the CI of a commit on the branch (ci.yml, push): success | failure | pending | unknown
    au_ci() {
      local code
      code=$(au_api GET "/repos/$GH_REPO/actions/workflows/ci.yml/runs?head_sha=$1&per_page=20")
      [ "$code" = 200 ] || { echo unknown; return 0; }
      python3 -I - "$AUBODY" <<'PY' 2>/dev/null || echo unknown
import json, sys
runs = [r for r in json.load(open(sys.argv[1], encoding='utf-8')).get('workflow_runs') or [] if isinstance(r.get('id'), int)]
runs = [r for r in runs if r.get('event') in (None, 'push')]
if not runs:
    print('pending')
    sys.exit(0)
r = max(runs, key=lambda x: x['id'])
if r.get('status') != 'completed':
    print('pending')
else:
    print('success' if r.get('conclusion') == 'success' else 'failure')
PY
    }
    # the releases: one line per release "KIND N SHA" (winpkg with the server package, android-N with the APK, adminapp-N
    # with the admin APK; SHA "-" when the release names no commit), newest first
    AUREL=""
    au_releases() {
      local code
      AUREL=""
      code=$(au_api GET "/repos/$GH_REPO/releases?per_page=100")
      [ "$code" = 200 ] || return 1
      AUREL=$(python3 -I - "$AUBODY" <<'PY'
import json, re, sys
data = json.load(open(sys.argv[1], encoding='utf-8'))
out = []
for r in data if isinstance(data, list) else []:
    if r.get('draft'):
        continue
    tag = str(r.get('tag_name', ''))
    names = {str(a.get('name')) for a in r.get('assets') or []}
    sha = str(r.get('target_commitish') or '')
    sha = sha if re.fullmatch(r'[0-9a-f]{40}', sha) else '-'
    for kind, pat, need in (('winpkg', r'winpkg-([0-9]{1,6})', 'CindersOfChaos-Server-Linux.tar.gz'),
                            ('android', r'android-([0-9]{1,5})', 'CindersOfChaos-Android.apk'),
                            ('admin', r'adminapp-([0-9]{1,6})', 'CindersAdmin.apk')):
        m = re.fullmatch(pat, tag)
        # a run that still builds, or that failed, already holds the server package: only a whole release counts (O1168,
        # the same rule as releases() of chaos_kit_update.sh)
        if m and kind == 'winpkg' and (not names.issuperset(('CindersOfChaos-Client-Windows.zip', 'CindersOfChaos-Client-Linux.tar.gz'))
                                       or names & {'server.tar', 'server-exe.tar', 'client.tar'}
                                       and not re.search(r'^Client build [0-9]', str(r.get('body') or ''), re.M)):
            continue
        if m and need in names:
            out.append((kind, int(m.group(1)), sha))
out.sort(key=lambda x: -x[1])
for kind, n, sha in out:
    print('%s %d %s' % (kind, n, sha))
PY
      ) || return 1
      return 0
    }
    au_newest() { awk -v k="$1" '$1 == k { print $2, $3; exit }' <<< "$AUREL"; }
    au_rel_sha() { awk -v k="$1" -v n="$2" '$1 == k && $2 == n { print $3; exit }' <<< "$AUREL"; }
    # the live client update: "VERSION MIN_PACKAGE APK_VERSION_CODE" (0 when missing)
    au_live() {
      python3 -I - "$AUSITE/updates/live/manifest.json" <<'PY' 2>/dev/null || echo "0 0 0"
import json, sys
p = json.loads(json.load(open(sys.argv[1]))['payload'])
apk = p.get('android_apk') or {}
print(int(p.get('version') or 0), int(p.get('min_package') or 0), int(apk.get('version_code') or 0))
PY
    }
    au_pair_now() { python3 -I "$REPO/server/tools/client_pair.py" show "$SERVER" 2>/dev/null | sed -n 's/^chaosClientPair=\([0-9]\{1,3\}\)$/\1/p'; }
    # the address the phones connect to (config.lua ip) and the site; empty when not a public one
    au_host() {
      local ip
      ip=$(sed -n 's/^[[:space:]]*ip[[:space:]]*=[[:space:]]*"\([A-Za-z0-9.-]\{1,100\}\)".*/\1/p' "$SERVER/config.lua" 2>/dev/null | head -n 1)
      case $ip in ''|127.*|localhost|0.0.0.0) return 0 ;; esac
      printf '%s' "$ip"
    }
    au_site_url() {
      local s
      s=$(sed -n 's/^CHAOS_SITE_URL=\([^ #]*\).*/\1/p' "$(setting CHAOS_SITE_ENV /etc/chaos/site.env)" 2>/dev/null | tail -n 1)
      s=${s%$'\r'}
      s=${s%/}
      [[ $s =~ ^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$ ]] && printf '%s' "$s"
      return 0
    }
    # dispatch WORKFLOW JSON: 204 or the refusal word
    au_dispatch() {
      local code
      code=$(au_api POST "/repos/$GH_REPO/actions/workflows/$1/dispatches" "$2")
      case $code in
        204) echo ok ;;
        401) echo token-refused ;;
        403|404) echo no-access ;;
        422) echo workflow-refused ;;
        *) echo "dispatch-failed-$code" ;;
      esac
    }
    au_units_installed() { [ -f "$SYSD/chaos-autoupdate.timer" ] && [ -f "$SYSD/chaos-autoupdate-prep.timer" ]; }
    # the units from the repository with the real paths and the times of now; prints changed when a file was written
    au_install_units() {
      local st pt kind u txt changed=0
      st=$(au_minus "$(au_save_time)" "$AU_SAVE_LEAD")
      pt=$(au_minus "$(au_save_time)" "$AU_PREP_LEAD")
      for u in chaos-autoupdate chaos-autoupdate-prep; do
        for kind in service timer; do
          [ -f "$REPO/server/deploy/$u.$kind" ] || die "missing $REPO/server/deploy/$u.$kind (update-apply first)"
          txt=$(sed -e "s#/opt/chaos/repo#$REPO#g" "$REPO/server/deploy/$u.$kind")
          if [ "$kind" = timer ]; then
            local at=$pt
            [ "$u" = chaos-autoupdate ] && at=$st
            # shellcheck disable=SC2001 # a whole line of a multi-line text
            txt=$(sed -e "s#^OnCalendar=.*#OnCalendar=*-*-* $at:00#" <<< "$txt")
          fi
          if [ "$txt" != "$(cat "$SYSD/$u.$kind" 2>/dev/null)" ]; then
            printf '%s\n' "$txt" > "$SYSD/$u.$kind" || die "cannot write $SYSD/$u.$kind"
            chmod 0644 "$SYSD/$u.$kind"
            changed=1
          fi
        done
      done
      if [ "$changed" = 1 ]; then systemctl daemon-reload || die "daemon-reload failed"; echo changed; fi
      return 0
    }
    au_lock() {
      exec 7>"$AUSTATE/.lock"
      flock -w "${1:-0}" 7 || die "autoupdate-running: an automatic update run is going on (auto-update log)"
    }
    # a run in the background for the app's Rodar agora: the same command with --foreground, its output in the log
    au_background() {
      : >> "$AULOG"
      setsid "$SELF" auto-update "$@" --foreground >> "$AULOG" 2>&1 < /dev/null &
      echo "started (auto-update $*); follow it with: chaos-ctl.sh auto-update log"
    }

    # ---- prep: the builds whose inputs changed, at most once a day
    au_prep() {
      local today head ci win wsha wn eng apk asha an adm dsha dn st cc lc newc=0 eout cb host site body r
      today=$(date +%F)
      au_lock 0
      au_set "prep_time=$(date '+%F %T')"
      if [ "$(au_get prep_day)" = "$today" ]; then
        au_set "prep_result=skipped" "prep_text=already dispatched today: $(au_get prep_text)"
        au_log "prep: builds were already started today; nothing more (at most once a day)"
        return 0
      fi
      [ -n "$(chaos_gh_token)" ] || { au_set "prep_result=failed" "prep_text=token-missing: github-token-set first"
        au_log "prep: token-missing: save the GitHub token first (github-token-set)"; return 1; }
      au_git_ok || { au_set "prep_result=failed" "prep_text=no repository checkout at $REPO"; au_log "prep: no checkout at $REPO"; return 1; }
      if ! au_g fetch -q origin "+refs/heads/$AUBRANCH:refs/remotes/origin/$AUBRANCH" 2>/dev/null; then
        r=$(chaos_gh_git_why "$GH_REPO") || r=""
        au_set "prep_result=failed" "prep_text=fetch-failed ${r:-}"
        au_log "prep: git fetch of $AUBRANCH failed${r:+ ($r)}"
        return 1
      fi
      head=$(au_g rev-parse "origin/$AUBRANCH") || return 1
      ci=$(au_ci "$head")
      au_log "prep: $AUBRANCH at ${head:0:7}, CI $ci"
      if [ "$ci" != success ]; then
        au_set "prep_result=skipped" "prep_text=ci-$ci on ${head:0:7}: no build started" "prep_commit=${head:0:7}"
        au_log "prep: the CI of ${head:0:7} is $ci: no build is started (the next prep tries again)"
        [ "$ci" = failure ] && au_dm "Preparo: o CI do commit ${head:0:7} está vermelho; nenhuma build foi disparada hoje."
        return 0
      fi
      au_releases || { au_set "prep_result=failed" "prep_text=cannot read the releases"; au_log "prep: cannot read the releases of $GH_REPO"; return 1; }
      # the Windows package: the engine, client and launcher inputs, or a pair on windows-assets newer than the release's
      read -r wn wsha <<< "$(au_newest winpkg)"
      win=yes
      if [ -n "${wn:-}" ]; then
        win=$(au_changed "$wsha" "$head" "${AU_WIN_PATHS[@]}")
        local ph pr
        ph=$(au_pair_at "$head")
        pr=$(au_pair_at "$wsha")
        if num "${ph:-}" && num "${pr:-}" && [ "$ph" -gt "$pr" ]; then win=yes; fi
        [ "$win" != unknown ] || win=yes
      fi
      # the Android game client: only where an android-N release was ever made (the phones are set up)
      read -r an asha <<< "$(au_newest android)"
      apk=none
      if [ -n "${an:-}" ]; then
        apk=$(au_changed "$asha" "$head" "${AU_APK_PATHS[@]}")
        [ "$apk" != unknown ] || apk=yes
      fi
      read -r dn dsha <<< "$(au_newest admin)"
      adm=yes
      if [ -n "${dn:-}" ]; then
        adm=$(au_changed "$dsha" "$head" "${AU_ADMIN_PATHS[@]}")
        [ "$adm" != unknown ] || adm=yes
      fi
      au_log "prep: changed since the newest releases: windows package ${win} (winpkg-${wn:-none}), android ${apk} (android-${an:-none}), admin app ${adm} (adminapp-${dn:-none})"
      # the engine build's own view: a run going on, the client program changed since the live client
      st=$("$SELF" engine-build status 2>&1) || true
      cc=$(au_kv client_changed "$st")
      lc=$(au_kv client_build "$st")
      eng=current
      case $(au_kv state "$st") in
        queued|in_progress) eng="running (a build started earlier)"; win=no; [ "$apk" = none ] || apk=no ;;
        *)
          # a new client number: the client program changed, or a new APK is due (its version code is the client build)
          if [ "$cc" = yes ] || [ "$apk" = yes ]; then newc=1; win=yes; fi ;;
      esac
      if [ "$win" = yes ]; then
        if [ "$newc" = 1 ]; then eout=$("$SELF" engine-build start --new-client 2>&1); else eout=$("$SELF" engine-build start 2>&1); fi
        r=$?
        printf '%s\n' "$eout" | sed 's/^/  engine-build: /' >> "$AULOG"
        if [ "$r" = 0 ]; then
          cb=$(au_kv client_build "$eout")
          eng="dispatched run $(au_kv run_id "$eout") client build ${cb:-?}$([ "$newc" = 1 ] && echo ' (new client number)')"
        else
          eng="refused: $(printf '%s' "$eout" | tail -n 1 | sed 's/^chaos-ctl: //' | cut -c1-160)"
          newc=0
        fi
      fi
      # the APK goes with a new client number only (its version code is published once)
      local andr=current
      if [ "$apk" = none ]; then
        andr="none (no android-N release yet)"
      elif [ "$newc" = 1 ] && num "${cb:-}"; then
        host=$(au_host)
        site=$(au_site_url)
        if [ -z "$host" ] || [ -z "$site" ]; then
          andr="skipped: no public ip in config.lua or no https CHAOS_SITE_URL in the site settings"
        else
          body=$(printf '{"ref":"%s","inputs":{"client_build":"%s","publish_release":"true","server_host":"%s","site_url":"%s"}}' \
            "$AUBRANCH" "$cb" "$host" "$site")
          r=$(au_dispatch android-client.yml "$body")
          if [ "$r" = ok ]; then andr="dispatched android-$cb"; else andr="refused: $r"; fi
        fi
      elif [ "$apk" = yes ]; then
        andr="waits for a new client number"
      fi
      local admr=current
      if [ "$adm" = yes ]; then
        r=$(au_dispatch admin-app.yml "$(printf '{"ref":"%s"}' "$AUBRANCH")")
        if [ "$r" = ok ]; then admr=dispatched; else admr="refused: $r"; fi
      fi
      au_log "prep: engine $eng; android $andr; admin app $admr"
      au_set "prep_commit=${head:0:7}" "prep_engine=$eng" "prep_android=$andr" "prep_admin=$admr"
      case "$eng $andr $admr" in
        *dispatched*)
          au_set "prep_day=$today" "prep_dispatch_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)" "prep_result=dispatched" "prep_text=engine $eng; android $andr; admin $admr"
          au_dm "Preparo (${head:0:7}): engine $eng; Android $andr; app admin $admr. A instalação vem no próximo server save." ;;
        *refused*)
          au_set "prep_day=$today" "prep_dispatch_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)" "prep_result=failed" "prep_text=engine $eng; android $andr; admin $admr"
          au_dm "Preparo (${head:0:7}) com recusa: engine $eng; Android $andr; app admin $admr." ;;
        *) au_set "prep_result=nothing" "prep_text=no build needed" ;;
      esac
      return 0
    }

    # ---- O1320: check workflows dispatched in prep AFTER au_save, in an isolated bounded step (never blocks/alters apply)
    au_wf_latest() {
      local wf=$1 since=${2:-} commit=${3:-} code
      code=$(au_api GET "/repos/$GH_REPO/actions/workflows/$wf/runs?per_page=10&branch=$AUBRANCH")
      if [ "$code" != 200 ]; then
        echo "unknown 0 - -"
        return 0
      fi
      python3 -I - "$AUBODY" "$since" "$commit" <<'PY' 2>/dev/null || echo "unknown 0 - -"
from datetime import datetime, timedelta, timezone
import json, re, sys

def parse_iso(s):
    if not s:
        return None
    try:
        return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError:
        return None

data = json.load(open(sys.argv[1], encoding='utf-8'))
since = parse_iso(sys.argv[2])
commit = (sys.argv[3] or '').strip().lower()
cutoff = since - timedelta(seconds=60) if since else None
runs = [r for r in (data.get('workflow_runs') or []) if isinstance(r, dict)]
cands = []
for r in runs:
    created = parse_iso(r.get('created_at') or '')
    if cutoff and created and created < cutoff:
        continue
    cands.append(r)
picked = None
if commit and re.fullmatch(r'[0-9a-f]{7,40}', commit):
    for r in cands:
        if str(r.get('head_sha') or '').lower().startswith(commit):
            picked = r
            break
if picked is None and cands:
    picked = cands[0]
if picked is None:
    print('missing 0 - -')
    sys.exit(0)
rid = picked.get('id') or 0
status = str(picked.get('status') or '')
conc = str(picked.get('conclusion') or '-')
url = str(picked.get('html_url') or '').strip()
if not re.fullmatch(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/actions/runs/[0-9]+', url):
    url = 'link-indisponivel'
if status != 'completed':
    print('running %s %s %s' % (rid, conc, url))
elif conc == 'success':
    print('ok %s %s %s' % (rid, conc, url))
else:
    print('failed %s %s %s' % (rid, conc, url))
PY
    }

    au_check_prep_builds() {
      local today pday pat pcommit stamp spec key label wf rkind rpref pkey pval last_n last_good st conc url
      local alerts="" msg all_ok=1 any_active=0 tmpday
      today=$(date +%F)
      pday=$(au_get prep_day)
      pat=$(au_get prep_dispatch_at)
      pcommit=$(au_get prep_commit)
      [ -n "$pday" ] || return 0
      stamp="$AUSTATE/prep-alert.day"
      # At most one prep alert per day, even if a new run ID fails later the same day
      if [ "$(head -n 1 "$stamp" 2>/dev/null || true)" = "$today" ]; then
        return 0
      fi
      au_releases || AUREL=""
      # Active prep workflows only (Android game client is paused per AGENTS.md)
      for spec in \
        "win|Pacote Windows/Linux|windows-package.yml|winpkg|winpkg-|prep_engine" \
        "admin|App admin|admin-app.yml|admin|adminapp-|prep_admin"; do
        IFS='|' read -r key label wf rkind rpref pkey <<< "$spec"
        pval=$(au_get "$pkey")
        case $pval in
          dispatched*|refused:*) any_active=1 ;;
          *) continue ;;
        esac
        read -r last_n _ <<< "$(au_newest "$rkind")"
        if [ -n "${last_n:-}" ]; then last_good="${rpref}${last_n}"; else last_good="nenhum"; fi
        msg=""
        if [[ $pval == refused:* ]]; then
          all_ok=0
          msg="$label nem começou (${pval#refused: }; último build bom: $last_good)"
        else
          read -r st _ conc url <<< "$(au_wf_latest "$wf" "$pat" "$pcommit")"
          case $st in
            ok) continue ;;
            running|unknown) all_ok=0; continue ;;
            missing)
              all_ok=0
              msg="$label nem começou após o preparo (último build bom: $last_good)" ;;
            failed)
              all_ok=0
              msg="$label falhou ($conc): $url (último build bom: $last_good)" ;;
          esac
        fi
        [ -n "$msg" ] || continue
        au_log "save: prep alert ($key): $msg" 2>/dev/null || true
        alerts="${alerts:+$alerts; }$msg"
      done
      if [ -n "$alerts" ]; then
        # Mark the day ONLY after the DM is actually queued in the bot's outbox (shared bot_dm_checked)
        if bot_dm_checked autoupdate "Atualização automática (O767)" "Alerta de preparo (auto-update): $alerts. A atualização do servidor não foi bloqueada." "$AUSTATE"; then
          tmpday=$(mktemp "$AUSTATE/prep-alert.XXXXXX" 2>/dev/null) || return 0
          if printf '%s\n' "$today" > "$tmpday" 2>/dev/null; then
            mv -f "$tmpday" "$stamp" 2>/dev/null || rm -f "$tmpday"
          else
            rm -f "$tmpday"
          fi
        fi
      elif [ "$any_active" = 1 ] && [ "$all_ok" = 1 ]; then
        rm -f "$stamp" 2>/dev/null || true
      fi
      return 0
    }

    # Runs au_check_prep_builds with a hard total time budget (default 60 s) and never fails the caller.
    au_check_prep_builds_safe() {
      local budget=${CHAOS_AU_ALERT_TIMEOUT:-60}
      if command -v timeout >/dev/null 2>&1; then
        ( set +e; au_check_prep_builds ) &
        local apid=$! elapsed=0
        while kill -0 "$apid" 2>/dev/null; do
          if [ "$elapsed" -ge "$budget" ]; then
            kill -TERM "$apid" 2>/dev/null || true
            sleep 1
            kill -KILL "$apid" 2>/dev/null || true
            break
          fi
          sleep 1
          elapsed=$((elapsed + 1))
        done
        wait "$apid" 2>/dev/null || true
      else
        ( set +e; au_check_prep_builds ) || true
      fi
      return 0
    }

    # ---- save: what is new goes in at the daily save (the kit update with --at-save), then the pair and the APK
    au_save() {
      local now=$1 ck head ci new=0 why="" pairnow pairinst reinstall=0 eb est kargs kr res txt live v m vc pr psha p an asha
      au_lock 900
      au_set "save_time_run=$(date '+%F %T')"
      [ -n "$KIT" ] || { au_set "save_result=failed" "save_text=kit-not-found: the automatic update is for the Linux kit"
        au_log "save: kit-not-found (CHAOS_KIT_DIR)"; return 1; }
      kup="$REPO/server/deploy/chaos_kit_update.sh"
      [ -x "$kup" ] || { au_set "save_result=failed" "save_text=no $kup"; au_log "save: no $kup"; return 1; }
      if [ -f "$KSTATE/.lock" ] && ! flock -n "$KSTATE/.lock" true; then
        au_set "save_result=skipped" "save_text=update-running: an update was already running"
        au_log "save: an update or rollback is running: skipped"
        return 0
      fi
      kenv=("CHAOS_REPO=$REPO" "CHAOS_KIT_DIR=$KIT" "CHAOS_SERVER_DIR=$SERVER" "CHAOS_ENV=$ENVFILE" "CHAOS_UNIT=$UNIT"
        "CHAOS_LOG=$LOG" "CHAOS_MYSQL=$MYSQL" "CHAOS_KIT_STATE=$KSTATE" "CHAOS_WORK_DIR=$WORKDIR")
      for k in CHAOS_UPDATE_BRANCH CHAOS_RELEASE_REPO CHAOS_BOOT_TIMEOUT CHAOS_SITE_DIR CHAOS_DL_DIR CHAOS_SITE_ENV \
        CHAOS_MAP_BRANCH CHAOS_MAP_BACKUP_DIR CHAOS_STAGING CHAOS_CACHE_DIR CHAOS_SYSTEMD_DIR \
        CHAOS_UPDATE_KEY CHAOS_UPDATE_PUBLIC CHAOS_UPDATE_REPO CHAOS_UPDATE_URL CHAOS_SAVE_POLL; do
        v=$(setting "$k" "")
        [ -z "$v" ] || kenv+=("$k=$v")
      done
      [ -z "$BACKUPDIR" ] || kenv+=("CHAOS_BACKUP_DIR=$BACKUPDIR")
      ck=$(env "${kenv[@]}" "$kup" check 2>&1) || { au_set "save_result=failed" "save_text=check failed: $(tail -n 1 <<< "$ck" | cut -c1-160)"
        au_log "save: the update check failed: $(tail -n 1 <<< "$ck")"; au_dm "Server save: a verificação da atualização falhou ($(tail -n 1 <<< "$ck" | cut -c1-160)). Nada mudou."; return 1; }
      [ "$(au_kv update_available "$ck")" = yes ] && { new=1; why="$why code/engine/map"; }
      # a rollback took this very version away: never by itself again (every day the same crash); a new commit or release is
      # installed, and so is this one with Atualizar servidor
      if [ "$new" = 1 ] && [ "$(au_kv rejected "$ck")" = yes ]; then
        txt="$(au_kv remote_commit "$ck"), winpkg-$(au_kv latest_release "$ck")"
        au_set "save_result=skipped" "save_text=rolled back before: $txt is not installed again by itself"
        au_log "save: $txt was rolled back: nothing is installed until a new commit or release (update-apply installs it by hand)"
        au_dm "Server save: a versão nova ($txt) já foi desfeita antes, então não foi instalada de novo. O servidor segue na versão de antes. Uma correção nova entra sozinha; para instalar esta mesmo assim: Atualizar servidor."
        return 0
      fi
      [ "$(au_kv needs_client "$ck")" = yes ] && { new=1; why="$why client"; }
      [ "$(au_kv needs_downloads "$ck")" = yes ] && { new=1; why="$why downloads"; }
      # a pair raised after the last install: its guarded items need an install (--reinstall)
      pairnow=$(au_pair_now)
      pairinst=$(au_get pair_installed)
      if num "${pairnow:-}" && ! num "${pairinst:-}"; then au_set "pair_installed=$pairnow"; pairinst=$pairnow; fi
      if num "${pairnow:-}" && [ "$pairnow" -gt "$pairinst" ]; then new=1; reinstall=1; why="$why pair-$pairnow"; fi
      # a newer APK whose build is the live client's
      au_releases || AUREL=""
      read -r v m vc <<< "$(au_live)"
      read -r an asha <<< "$(au_newest android)"
      if num "${an:-}" && [ "$an" -gt "${vc:-0}" ] && [ "$an" = "$m" ]; then new=1; why="$why apk"; fi
      # the branch as GitHub has it now (the pair of a release commit and the CI of the head are read from it)
      au_git_ok && { au_g fetch -q origin "+refs/heads/$AUBRANCH:refs/remotes/origin/$AUBRANCH" 2>/dev/null || true; }
      head=$(au_g rev-parse "origin/$AUBRANCH" 2>/dev/null)
      if [ "$new" = 0 ]; then
        au_set "save_result=nothing" "save_text=nothing new (${head:0:7}, winpkg-$(au_kv installed_release "$ck"))"
        au_log "save: nothing new"
        return 0
      fi
      ci=unknown
      [[ ${head:-} =~ ^[0-9a-f]{40}$ ]] && ci=$(au_ci "$head")
      au_log "save: new:$why; $AUBRANCH at ${head:0:7}, CI $ci"
      if [ "$ci" != success ]; then
        au_set "save_result=skipped" "save_text=ci-$ci on ${head:0:7}: nothing installed"
        au_log "save: the CI of ${head:0:7} is $ci: nothing is installed today"
        au_dm "Server save: o CI do commit ${head:0:7} está $ci; a atualização de hoje foi pulada. O servidor segue na versão de antes."
        return 0
      fi
      eb=""
      if [ "$(au_get prep_day)" = "$(date +%F)" ] && [[ $(au_get prep_engine) == dispatched* ]]; then
        est=$("$SELF" engine-build status 2>&1) || true
        case $(au_kv state "$est") in
          success) ;;
          *) eb="the engine build of today is $(au_kv state "$est"): going on with winpkg-$(au_kv latest_release "$ck")" ;;
        esac
        [ -z "$eb" ] || au_log "save: $eb"
      fi
      kargs=()
      [ "$now" = 1 ] || kargs+=(--at-save)
      [ "$reinstall" = 0 ] || kargs+=(--reinstall)
      local wait
      wait=$(( $(au_until "$(au_save_time)") + 1800 ))
      mkdir -p "$(dirname "$ULOG")"
      : > "$ULOG"
      au_log "save: chaos_kit_update.sh apply ${kargs[*]} (output: update-log)"
      env "${kenv[@]}" "CHAOS_SAVE_WAIT=$wait" "$kup" apply "${kargs[@]}" >> "$ULOG" 2>&1 < /dev/null
      kr=$?
      # a stop request must never outlive the run, and the server must never stay down
      rm -f "$KIT/run/stop"
      if ! systemctl is-active --quiet "$UNIT"; then
        au_log "save: $UNIT was not running after the update: starting it"
        systemctl start "$UNIT" || true
      fi
      res=$(sed -n 's/^status=//p' "$KSTATE/state" 2>/dev/null | tail -n 1)
      txt=$(sed -n 's/^result=//p' "$KSTATE/state" 2>/dev/null | tail -n 1)
      case $kr:$res in
        0:ok|3:warn) ;;
        *)
          au_set "save_result=${res:-failed}" "save_text=${txt:-the kit update ended with exit $kr}"
          au_log "save: the update ended ${res:-failed} (exit $kr): $txt"
          au_dm "Server save: a atualização terminou como ${res:-failed}: ${txt:-saída $kr}. O servidor está no ar na versão de antes (update-log tem os detalhes)."
          return 1 ;;
      esac
      [ "$reinstall" = 1 ] && au_set "pair_installed=$pairnow"
      # the pair of the published client: raised only when that client carries it (never a pair no shipped client has)
      read -r v m vc <<< "$(au_live)"
      psha=$(au_rel_sha winpkg "$v")
      p=""
      [[ ${psha:-} =~ ^[0-9a-f]{40}$ ]] && p=$(au_pair_at "$psha")
      pr=$(au_pair_now)
      local pairtxt="pair ${pr:-?}"
      if num "${p:-}" && num "${pr:-}" && [ "$p" -gt "$pr" ]; then
        if python3 -I "$REPO/server/tools/client_pair.py" set "$SERVER" "$p" >> "$AULOG" 2>&1; then
          pairtxt="pair $pr -> $p (its items install at the next save)"
          au_log "save: client pair $pr -> $p: the published client update $v carries it"
        else
          pairtxt="pair $pr (raising to $p failed)"
        fi
      fi
      # the APK of the live client build (its version code is the build)
      local apktxt=""
      read -r an asha <<< "$(au_newest android)"
      if num "${an:-}" && [ "$an" -gt "${vc:-0}" ] && [ "$an" = "$m" ]; then
        pub="$REPO/server/deploy/publish_client_update.sh"
        penv=()
        for k in CHAOS_SITE_DIR CHAOS_UPDATE_KEY CHAOS_UPDATE_PUBLIC CHAOS_UPDATE_REPO CHAOS_UPDATE_URL CHAOS_WORK_DIR; do
          v=$(setting "$k" "")
          [ -z "$v" ] || penv+=("$k=$v")
        done
        if env "${penv[@]}" "$pub" --apk "android-$an" >> "$PLOG" 2>&1 < /dev/null; then
          apktxt="; apk android-$an published"
        else
          apktxt="; apk android-$an NOT published (publish-log)"
        fi
        au_log "save: publish-apk android-$an:${apktxt#*android-"$an"}"
      fi
      read -r v m vc <<< "$(au_live)"
      local ir dc
      ir=$(sed -n 's/^installed_release=//p' "$KSTATE/state" 2>/dev/null | tail -n 1)
      dc=$(sed -n 's/^deployed_commit=//p' "$KSTATE/state" 2>/dev/null | tail -n 1)
      au_set "save_result=$res" "save_text=${txt}${eb:+; $eb}" "applied_commit=${dc:0:7}" "applied_release=winpkg-${ir:-?}" \
        "applied_pair=$pairtxt" "applied_client=$v" "applied_apk=$vc" "applied_time=$(date '+%F %T')"
      au_log "save: done ($res): commit ${dc:0:7}, winpkg-${ir:-?}, $pairtxt, client $v, apk $vc$apktxt"
      au_dm "Server save: atualizado ($res). Commit ${dc:0:7}, engine winpkg-${ir:-?}, $pairtxt, client $v, APK $vc${eb:+. $eb}."
      return 0
    }

    AUBODY=$(mktemp) || die "mktemp failed"
    trap 'rm -f "$AUBODY"' EXIT
    sub=${1:-status}
    [ $# -eq 0 ] || shift
    case $sub in
      status)
        [ $# -eq 0 ] || die "auto-update status"
        if au_units_installed; then echo "installed=yes"; else echo "installed=no"; fi
        aen=$(systemctl is-enabled chaos-autoupdate.timer 2>/dev/null | head -n 1)
        if [ "$aen" = enabled ]; then echo "enabled=yes"; else echo "enabled=no"; fi
        echo "save_time=$(au_save_time)"
        gt=$(au_game_time)
        echo "game_save_time=${gt:-unknown}"
        if au_valid_time "$(au_get save_time)"; then echo "save_time_source=set"; else echo "save_time_source=game"; fi
        echo "prep_at=$(au_minus "$(au_save_time)" "$AU_PREP_LEAD")"
        echo "save_run_at=$(au_minus "$(au_save_time)" "$AU_SAVE_LEAD")"
        if [ "$aen" = enabled ]; then
          echo "next_prep=$(systemctl show chaos-autoupdate-prep.timer -p NextElapseUSecRealtime --value 2>/dev/null | head -n 1)"
          echo "next_save=$(systemctl show chaos-autoupdate.timer -p NextElapseUSecRealtime --value 2>/dev/null | head -n 1)"
        fi
        if [ -f "$AUSTATE/.lock" ] && ! flock -n "$AUSTATE/.lock" true; then echo "running=yes"; else echo "running=no"; fi
        for k in prep_time prep_result prep_text prep_commit prep_engine prep_android prep_admin save_time_run save_result \
          save_text applied_time applied_commit applied_release applied_pair applied_client applied_apk; do
          echo "$k=$(au_get "$k")"
        done
        echo "client_pair=$(au_pair_now)"
        if [ -n "$KIT" ] && [ -e "$KIT/run/stop" ]; then echo "stop_request=yes"; else echo "stop_request=no"; fi
        ;;
      on)
        [ $# -eq 0 ] || die "auto-update on"
        [ -n "$KIT" ] || die "kit-not-found: the automatic update is for the Linux kit (set CHAOS_KIT_DIR in $CONF)"
        [ -d "$REPO/server/deploy" ] || die "no repository checkout at $REPO (update-apply first)"
        au_install_units >/dev/null
        systemctl enable --now chaos-autoupdate-prep.timer chaos-autoupdate.timer >/dev/null 2>&1 \
          || die "could not enable the chaos-autoupdate timers"
        au_log "on: prep at $(au_minus "$(au_save_time)" "$AU_PREP_LEAD"), save run at $(au_minus "$(au_save_time)" "$AU_SAVE_LEAD") (server save $(au_save_time))" >/dev/null
        echo "auto-update: on (builds at $(au_minus "$(au_save_time)" "$AU_PREP_LEAD"), the update at the server save $(au_save_time))"
        ;;
      off)
        [ $# -eq 0 ] || die "auto-update off"
        systemctl disable --now chaos-autoupdate-prep.timer chaos-autoupdate.timer >/dev/null 2>&1 \
          || die "could not disable the chaos-autoupdate timers"
        au_log "off" >/dev/null
        echo "auto-update: off (update-apply and engine-build stay by hand)"
        ;;
      time)
        [ $# -eq 1 ] || die "auto-update time HH:MM | game"
        if [ "$1" = game ]; then
          au_set "save_time="
        else
          au_valid_time "$1" || die "auto-update time HH:MM (00:00 to 23:59) | game"
          au_set "save_time=$1"
        fi
        if au_units_installed; then au_install_units >/dev/null; fi
        echo "save_time=$(au_save_time)"
        gt=$(au_game_time)
        if [ -n "$gt" ] && [ "$gt" != "$(au_save_time)" ]; then
          echo "note: the game's server save is at $gt (globalevents.xml): the update waits for a save that comes at $(au_save_time) only if the game saves then"
        fi
        ;;
      run-prep)
        fg=0
        case $#:${1:-} in 0:) ;; 1:--foreground) fg=1 ;; *) die "auto-update run-prep" ;; esac
        if [ "$fg" = 0 ]; then au_background run-prep; exit 0; fi
        au_prep
        exit $?
        ;;
      run-save)
        fg=0 anow=0
        for a in "$@"; do
          case $a in --foreground) fg=1 ;; --now) anow=1 ;; *) die "auto-update run-save [--now]" ;; esac
        done
        if [ "$fg" = 0 ]; then
          if [ "$anow" = 1 ]; then au_background run-save --now; else au_background run-save; fi
          exit 0
        fi
        aurc=0
        au_save "$anow" || aurc=$?
        # O1320: prep failure alert runs AFTER au_save, bounded to 60 s, never altering au_save's outcome
        au_check_prep_builds_safe
        exit "$aurc"
        ;;
      log)
        [ $# -le 1 ] || die "auto-update log [N]"
        show_log "$AULOG" "$(lines_arg "${1:-60}")" auto-update "the automatic update never ran"
        ;;
      *) die "auto-update [status | on | off | time HH:MM|game | run-prep | run-save [--now] | log [N]]" ;;
    esac
    ;;
  xp-rate)
    tool="$REPO/server/deploy/chaos_config_rates.py"
    [ -f "$tool" ] || die "no $tool (CHAOS_REPO)"
    [ -f "$SERVER/config.lua" ] || die "no $SERVER/config.lua (CHAOS_SERVER_DIR)"
    sub=${1:-show}
    again=0
    case $sub in
      show)
        [ $# -le 1 ] || die "xp-rate show"
        python3 -I "$tool" show "$SERVER/config.lua"
        exit $?
        ;;
      set)
        n=${2:-}
        { num "$n" && [ "${#n}" -le 3 ] && [ "$n" -ge 1 ] && [ "$n" -le 100 ]; } || die "xp-rate set N (1..100) [restart]"
        case $#:${3:-} in 2:) ;; 3:restart) again=1 ;; *) die "xp-rate set N [restart]" ;; esac
        python3 -I "$tool" set "$SERVER/config.lua" "$n" || exit 1
        ;;
      reset)
        case $#:${2:-} in 1:) ;; 2:restart) again=1 ;; *) die "xp-rate reset [restart]" ;; esac
        python3 -I "$tool" reset "$SERVER/config.lua" || exit 1
        ;;
      *) die "xp-rate [show | set N | reset] [restart]" ;;
    esac
    if [ "$again" = 1 ]; then
      need_unit
      systemctl restart "$UNIT" && echo "restarted ($(systemctl is-active "$UNIT" 2>/dev/null))"
    else
      echo "applies at the next restart"
    fi
    ;;
  client-pair)
    tool="$REPO/server/tools/client_pair.py"
    [ -f "$tool" ] || die "no $tool (CHAOS_REPO)"
    [ -f "$SERVER/config.lua" ] || die "no $SERVER/config.lua (CHAOS_SERVER_DIR)"
    case ${1:-show}:$# in
      show:0|show:1) exec python3 -I "$tool" show "$SERVER" ;;
      set:2) { num "$2" && [ "${#2}" -le 3 ]; } || die "client-pair set N (the pair number, 1..999)"
             # a running update installs on a copy made with the pair of before and refuses the swap when config.lua
             # changed meanwhile (O486: ten minutes of install lost)
             if [ -f "$KSTATE/.lock" ] && ! flock -n "$KSTATE/.lock" true; then
               die "update-running: an update or rollback is running (chaos-ctl.sh update-log); set the pair when it ends"
             fi
             exec python3 -I "$tool" set "$SERVER" "$2" ;;
      *) die "client-pair [show | set N]" ;;
    esac
    ;;
  widespellids-status|widespellids-on|widespellids-off)
    tool="$REPO/server/tools/patch_wide_spell_ids.py"
    [ -f "$tool" ] || die "no $tool (CHAOS_REPO)"
    [ -f "$SERVER/config.lua" ] || die "no $SERVER/config.lua (CHAOS_SERVER_DIR)"
    if [ "$cmd" = widespellids-status ]; then
      [ $# -eq 0 ] || die "widespellids-status"
      exec python3 -I "$tool" "$SERVER" --status
    fi
    again=0
    case $#:${1:-} in 0:) ;; 1:restart) again=1 ;; *) die "$cmd [restart]" ;; esac
    if [ -f "$KSTATE/.lock" ] && ! flock -n "$KSTATE/.lock" true; then
      die "update-running: an update or rollback is running (chaos-ctl.sh update-log); set it when it ends"
    fi
    flag=--on
    [ "$cmd" = widespellids-on ] || flag=--off
    python3 -I "$tool" "$SERVER" "$flag" || die "patch_wide_spell_ids.py failed"
    python3 -I "$tool" "$SERVER" --status
    if [ "$again" = 1 ]; then
      need_unit
      systemctl restart "$UNIT" && echo "restarted ($(systemctl is-active "$UNIT" 2>/dev/null))"
    else
      echo "applies at the next restart"
    fi
    ;;
  beta-mode)
    bcfg="$SERVER/data/scripts/chaos/beta_mode_config.lua"
    [ -f "$bcfg" ] || die "no $bcfg (CHAOS_SERVER_DIR; run install_all.py)"
    bpat='^([[:space:]]*enabled[[:space:]]*=[[:space:]]*)(true|false)'
    beta_now() {
      sed -n -E "s/$bpat.*/\2/p" "$bcfg" | head -n 1
    }
    sub=${1:-status}
    again=0
    case $sub in
      status)
        [ $# -le 1 ] || die "beta-mode status"
        cur=$(beta_now)
        [ -n "$cur" ] || die "no 'enabled = true|false' line in $bcfg"
        if [ "$cur" = true ]; then echo "beta_mode=on"; else echo "beta_mode=off"; fi
        echo "file=$bcfg"
        exit 0
        ;;
      on|off)
        case $#:${2:-} in 1:) ;; 2:restart) again=1 ;; *) die "beta-mode on|off [restart]" ;; esac
        want=true
        [ "$sub" = on ] || want=false
        cur=$(beta_now)
        [ -n "$cur" ] || die "no 'enabled = true|false' line in $bcfg"
        if [ "$cur" = "$want" ]; then
          echo "beta_mode=$sub (unchanged)"
        else
          cp -p "$bcfg" "$bcfg.before-beta" || die "cannot back up $bcfg"
          sed --follow-symlinks -i -E "0,/$bpat/s//\1$want/" "$bcfg" || die "sed failed on $bcfg"
          if [ "$(beta_now)" != "$want" ]; then
            cp -p "$bcfg.before-beta" "$bcfg"
            die "the edit did not take; $bcfg restored"
          fi
          echo "beta_mode=$sub"
        fi
        ;;
      *) die "beta-mode [status | on | off] [restart]" ;;
    esac
    if [ "$again" = 1 ]; then
      need_unit
      systemctl restart "$UNIT" && echo "restarted ($(systemctl is-active "$UNIT" 2>/dev/null))"
    else
      echo "applies at the next restart (or /reload scripts as a god)"
    fi
    ;;
  clientservices-impl)
    csunit=chaos-clientservices
    csdrop="$SYSD/$csunit.service.d/10-rust.conf"
    csbin="$ROOT/bin/clientservices-rs"
    csbuild="$REPO/server/services/clientservices-rs/build.sh"
    cs_restart() {
      systemctl daemon-reload && systemctl restart "$csunit"
    }
    cs_back() {  # remove the drop-in, back on python
      rm -f "$csdrop"
      rmdir "$SYSD/$csunit.service.d" 2>/dev/null || true
    }
    sub=${1:-status}
    [ $# -le 1 ] || die "clientservices-impl [status | rust | python]"
    case $sub in
      status)
        if [ -f "$csdrop" ]; then echo "clientservices_impl=rust"; else echo "clientservices_impl=python"; fi
        if [ -x "$csbin" ]; then echo "binary=present"; else echo "binary=missing"; fi
        echo "unit=$(systemctl is-active "$csunit" 2>/dev/null || true)"
        exit 0
        ;;
      rust|rebuild)
        [ "$(systemctl show "$csunit" -p LoadState --value 2>/dev/null)" = loaded ] ||
          die "unit-not-found: $csunit is not installed (server/deploy/chaos-clientservices.service)"
        [ -f "$csbuild" ] || die "no $csbuild (CHAOS_REPO; the checkout must be at a release with the Rust crate)"
        if [ "$sub" = rebuild ]; then
          [ -f "$csdrop" ] || { echo "clientservices_impl=python (nothing to rebuild)"; exit 0; }
        fi
        # O1304/O1305: prefer prebuilt Linux binary from the installed winpkg-* release (SHA-256 verified);
        # local cargo build is fallback. On failure the existing binary is untouched.
        cfrc=0
        chaos_fetch_prebuilt_rs clientservices-rs "$csbin" || cfrc=$?
        if [ "$cfrc" -eq 2 ]; then
          die "$CHAOS_PREBUILT_WHY; existing binary kept"
        elif [ "$cfrc" -ne 0 ]; then
          bash "$csbuild" "$csbin" || die "the Rust build failed (no prebuilt binary in $GH_REPO winpkg-* and cargo needed on this machine); existing binary kept"
          rm -f "$csbin.prebuilt"
        fi
        if [ ! -f "$csdrop" ]; then
          mkdir -p "$SYSD/$csunit.service.d" || die "cannot create $SYSD/$csunit.service.d"
          if ! printf '%s\n' \
            "# written by chaos-ctl.sh clientservices-impl rust; clientservices-impl python removes it" \
            "[Service]" "ExecStart=" \
            "ExecStart=$csbin $SERVER/data/chaos_clientservices.json --host 0.0.0.0 --port 8090" > "$csdrop.new"; then
            die "cannot write $csdrop"
          fi
          mv -f "$csdrop.new" "$csdrop" || die "cannot write $csdrop"
        fi
        cs_restart || { cs_back; cs_restart || true; die "the unit did not restart on the Rust binary; back on python"; }
        sleep "${CHAOS_CS_SETTLE:-2}"
        if ! systemctl is-active --quiet "$csunit"; then
          cs_back
          cs_restart || true
          die "the Rust binary did not stay up; back on python (see: chaos-ctl.sh service-log $csunit)"
        fi
        echo "clientservices_impl=rust"
        ;;
      python)
        if [ -f "$csdrop" ]; then
          cs_back
          if [ "$(systemctl show "$csunit" -p LoadState --value 2>/dev/null)" = loaded ]; then cs_restart || die "restart failed"; fi
        fi
        echo "clientservices_impl=python"
        ;;
      *) die "clientservices-impl [status | rust | python]" ;;
    esac
    ;;
  wsbridge|cf-tunnel-setup|cf-tunnel-status|cf-tunnel-firewall)
    # The game through Cloudflare over a WebSocket (O826; server/README.md "Cloudflare WebSocket tunnel (O826)").
    wbunit=chaos-wsbridge
    cfunit=chaos-cloudflared
    wbbin="$ROOT/bin/wsbridge-rs"
    wbbuild="$REPO/server/services/wsbridge-rs/build.sh"
    wbhealth="http://127.0.0.1:8099/healthz"
    cfenv=$(setting CHAOS_CF_ENV /etc/chaos/cloudflared.env)
    cfstate=$(setting CHAOS_CF_STATE /var/lib/chaos/cftunnel)
    nftfile=${CHAOS_NFT_FILE:-/etc/nftables.d/chaos-backend.nft}
    fwscript="$REPO/server/deploy/firewall/setup_backend_firewall.sh"
    # the bridge's source address: the engine (patch 0025) takes a PROXY header from it, 127.0.0.1 stays direct
    wbsrc=127.0.0.2
    # unit_install NAME: the unit file of the checkout into SYSD when it differs; daemon-reload after
    unit_install() {
      local src="$REPO/server/deploy/$1.service" dst="$SYSD/$1.service"
      [ -f "$src" ] || die "no $src (CHAOS_REPO; the checkout must be at a release with O826)"
      if ! cmp -s "$src" "$dst" 2>/dev/null; then
        mkdir -p "$SYSD" || die "cannot write $dst"
        install -m 0644 "$src" "$dst" || die "cannot write $dst"
      fi
      systemctl daemon-reload || die "systemctl daemon-reload failed"
    }
    # proxy_trusted: yes when config.lua's proxyProtocolTrusted names the bridge's source
    proxy_trusted() {
      local line
      line=$(grep -E '^[[:space:]]*proxyProtocolTrusted[[:space:]]*=' "$SERVER/config.lua" 2>/dev/null | tail -n 1)
      printf '%s\n' "$line" | grep -qE "[\"', ]${wbsrc//./\\.}([\"', ]|\$)"
    }
    # trust_bridge: add the bridge's source to proxyProtocolTrusted (keeps the gateways; applies at the next restart)
    trust_bridge() {
      local cfg="$SERVER/config.lua" real
      [ -f "$cfg" ] || die "no $cfg"
      proxy_trusted && { echo "proxy_trusted=yes"; return 0; }
      real=$(readlink -f "$cfg")
      cp -p "$real" "$real.before-wsbridge" || die "cannot back up $cfg"
      python3 -I - "$real" "$wbsrc" <<'PY' || die "cannot write proxyProtocolTrusted in $cfg"
import os, re, sys
path, src = sys.argv[1], sys.argv[2]
text = open(path, encoding='utf-8', newline='').read()
pat = re.compile(r'^([ \t]*proxyProtocolTrusted[ \t]*=[ \t]*)(["\'])(.*?)\2', re.M)
m = None
for m in pat.finditer(text):
    pass
if m:
    items = [x for x in re.split(r'[\s,;]+', m.group(3)) if x]
    if src not in items:
        items.append(src)
    text = text[:m.start()] + m.group(1) + '"' + ','.join(items) + '"' + text[m.end():]
else:
    nl = '\r\n' if '\r\n' in text else '\n'
    if text and not text.endswith('\n'):
        text += nl
    text += '-- the Cloudflare tunnel bridge (chaos-ctl.sh wsbridge start, O826)' + nl + 'proxyProtocolTrusted = "' + src + '"' + nl
tmp = path + '.wsbridge.new'
with open(tmp, 'w', encoding='utf-8', newline='') as f:
    f.write(text)
os.chmod(tmp, os.stat(path).st_mode & 0o7777)
os.replace(tmp, path)
PY
      proxy_trusted || die "proxyProtocolTrusted still lacks $wbsrc in $cfg"
      echo "proxy_trusted=added (applies at the next restart of the game server, or /reload config)"
    }
    cf_partial=""
    wb_health() { curl -sS --max-time 5 "$wbhealth" 2>/dev/null | head -n 1; }
    wb_build() {
      if [ ! -f "$wbbuild" ]; then
        if [ -n "$cf_partial" ]; then
          die "no $wbbuild (CHAOS_REPO; $cf_partial)"
        fi
        die "no $wbbuild (CHAOS_REPO; the checkout must be at a release with O826)"
      fi
      if ! bash "$wbbuild" "$wbbin"; then
        if [ -n "$cf_partial" ]; then
          die "the Rust build failed (cargo needed on this machine; $cf_partial)"
        fi
        die "the Rust build failed (cargo needed on this machine); nothing changed"
      fi
      rm -f "$wbbin.prebuilt"
    }
    wb_ensure_bin() {
      local frc=0 cur_rel="" cur_sha=""
      if [ -x "$wbbin" ]; then
        # O1305: if a newer/matching prebuilt binary is available for the installed release, update it;
        # any download or verification failure keeps the existing working binary running.
        cur_rel=$(sed -n 's/^release=//p' "$wbbin.prebuilt" 2>/dev/null | head -n 1)
        cur_sha=$(sed -n 's/^sha256=//p' "$wbbin.prebuilt" 2>/dev/null | head -n 1)
        if chaos_find_prebuilt_rs wsbridge-rs; then
          if [ "$CHAOS_PREBUILT_LOCAL" = 1 ] || [ "$cur_rel" != "$CHAOS_PREBUILT_TAG" ] || [ -z "$cur_sha" ]; then
            chaos_fetch_prebuilt_rs wsbridge-rs "$wbbin" || frc=$?
            if [ "$frc" -ne 0 ]; then
              echo "warning: keeping existing $wbbin ($CHAOS_PREBUILT_WHY)" >&2
            fi
          fi
        elif [[ $CHAOS_PREBUILT_WHY == *"unknown format"* ]]; then
          echo "warning: keeping existing $wbbin ($CHAOS_PREBUILT_WHY)" >&2
        fi
        return 0
      fi
      # O1304: prefer prebuilt Linux binary from winpkg-* (SHA-256 verified); local cargo build is fallback
      chaos_fetch_prebuilt_rs wsbridge-rs "$wbbin" || frc=$?
      if [ "$frc" -eq 0 ]; then
        return 0
      elif [ "$frc" -eq 2 ]; then
        if [ -n "$cf_partial" ]; then
          die "$CHAOS_PREBUILT_WHY ($cf_partial)"
        fi
        die "$CHAOS_PREBUILT_WHY; nothing changed"
      fi
      wb_build
    }
    wb_rebuild_bin() {
      # O1305: wsbridge build|rebuild tries prebuilt from the installed winpkg-* first, cargo fallback;
      # existing binary stays untouched on failure.
      local frc=0
      chaos_fetch_prebuilt_rs wsbridge-rs "$wbbin" || frc=$?
      if [ "$frc" -eq 0 ]; then
        return 0
      elif [ "$frc" -eq 2 ]; then
        die "$CHAOS_PREBUILT_WHY; existing binary kept"
      fi
      wb_build
    }
    # O1305: chaos-wsbridge.service hardcodes /opt/chaos/bin/wsbridge-rs and runs as User=chaos; on the Linux kit
    # (/opt/chaos-trial) write a drop-in with the real $wbbin path and ensure $ROOT/bin is traversable (0755).
    wb_unit_dropin() {
      local ddir="$SYSD/$wbunit.service.d" dfile="$SYSD/$wbunit.service.d/10-path.conf"
      chmod 0755 "$(dirname "$wbbin")" 2>/dev/null || true
      chmod 0755 "$wbbin" 2>/dev/null || true
      if [ "$SYSD" = /etc/systemd/system ]; then
        mkdir -p /var/log/chaos 2>/dev/null || true
      fi
      if [ "$wbbin" != "/opt/chaos/bin/wsbridge-rs" ]; then
        mkdir -p "$ddir" || die "cannot create $ddir"
        if ! printf '%s\n' \
          "# written by chaos-ctl.sh wsbridge start (O1305)" \
          "[Service]" "ExecStart=" \
          "ExecStart=$wbbin --listen 127.0.0.1:8099 --route /login=127.0.0.1:7171 --route /game=127.0.0.1:7172 --source $wbsrc" > "$dfile.new"; then
          die "cannot write $dfile"
        fi
        mv -f "$dfile.new" "$dfile" || die "cannot write $dfile"
        systemctl daemon-reload || die "systemctl daemon-reload failed"
      elif [ -f "$dfile" ]; then
        rm -f "$dfile"
        rmdir "$ddir" 2>/dev/null || true
        systemctl daemon-reload || die "systemctl daemon-reload failed"
      fi
    }
    cf_unit_dropin() {
      local ddir="$SYSD/$cfunit.service.d" dfile="$SYSD/$cfunit.service.d/10-env.conf"
      if [ "$cfenv" != "/etc/chaos/cloudflared.env" ]; then
        mkdir -p "$ddir" || die "cannot create $ddir"
        if ! printf '%s\n' \
          "# written by chaos-ctl.sh cf-tunnel-setup (O1305)" \
          "[Service]" "EnvironmentFile=" \
          "EnvironmentFile=$cfenv" > "$dfile.new"; then
          die "cannot write $dfile"
        fi
        mv -f "$dfile.new" "$dfile" || die "cannot write $dfile"
        systemctl daemon-reload || die "systemctl daemon-reload failed"
      elif [ -f "$dfile" ]; then
        rm -f "$dfile"
        rmdir "$ddir" 2>/dev/null || true
        systemctl daemon-reload || die "systemctl daemon-reload failed"
      fi
    }
    wb_start() {
      wb_ensure_bin
      unit_install "$wbunit"
      wb_unit_dropin
      trust_bridge
      systemctl enable "$wbunit" >/dev/null 2>&1 || true
      systemctl restart "$wbunit" || die "the bridge did not start (chaos-ctl.sh service-log $wbunit)${cf_partial:+ ($cf_partial)}"
      sleep "${CHAOS_WB_SETTLE:-2}"
      systemctl is-active --quiet "$wbunit" || die "the bridge did not stay up (chaos-ctl.sh service-log $wbunit)${cf_partial:+ ($cf_partial)}"
      local h
      h=$(wb_health)
      [[ $h == ok* ]] || die "the bridge is up but $wbhealth does not answer ok (${h:-no answer})${cf_partial:+ ($cf_partial)}"
      echo "wsbridge=active"
      echo "health=$h"
    }
    cf_host() { head -n 1 "$cfstate/hostname" 2>/dev/null; }
    # the Debian / Ubuntu package from Cloudflare's own repository (https://pkg.cloudflare.com), its signing key first
    cf_install() {
      command -v cloudflared >/dev/null 2>&1 && return 0
      echo "installing cloudflared from pkg.cloudflare.com"
      { mkdir -p /usr/share/keyrings && chmod 0755 /usr/share/keyrings; } || return 1
      curl -fsSL --proto '=https' --max-time 60 https://pkg.cloudflare.com/cloudflare-main.gpg \
        -o /usr/share/keyrings/cloudflare-main.gpg || return 1
      printf 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main\n' \
        > /etc/apt/sources.list.d/cloudflared.list || return 1
      DEBIAN_FRONTEND=noninteractive apt-get update -q || return 1
      DEBIAN_FRONTEND=noninteractive apt-get install -y -q cloudflared || return 1
      command -v cloudflared >/dev/null 2>&1
    }
    fw_mode() {
      if [ ! -f "$nftfile" ]; then echo open
      elif grep -q 'none: the game through the Cloudflare tunnel' "$nftfile"; then echo tunnel-only
      else echo gateways; fi
    }
    case $cmd in
      wsbridge)
        sub=${1:-status}
        [ $# -le 1 ] || die "wsbridge [status | start | stop | build | rebuild]"
        case $sub in
          status)
            echo "wsbridge=$(systemctl is-active "$wbunit" 2>/dev/null || true)"
            if [ -x "$wbbin" ]; then echo "binary=present"; else echo "binary=missing"; fi
            h=$(wb_health)
            echo "health=${h:-no answer}"
            if proxy_trusted; then echo "proxy_trusted=yes"; else echo "proxy_trusted=no"; fi
            ;;
          build|rebuild)
            wb_rebuild_bin
            if systemctl is-active --quiet "$wbunit" 2>/dev/null; then
              systemctl restart "$wbunit" || die "restart failed"
              echo "wsbridge=restarted (players on the tunnel log in again)"
            fi
            ;;
          start) wb_start ;;
          stop)
            systemctl disable --now "$wbunit" >/dev/null 2>&1 || systemctl stop "$wbunit" || true
            echo "wsbridge=$(systemctl is-active "$wbunit" 2>/dev/null || true) (players on the tunnel cannot log in until wsbridge start)"
            ;;
          *) die "wsbridge [status | start | stop | build | rebuild]" ;;
        esac
        ;;
      cf-tunnel-setup)
        # cf-tunnel-setup HOSTNAME, the tunnel token on stdin (one line; an empty line keeps the saved one)
        [ $# -eq 1 ] || die "cf-tunnel-setup HOSTNAME (e.g. play.example.org; the tunnel token on stdin, one line)"
        cfhost=${1,,}
        if ! { [[ $cfhost =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$ ]] && [ ${#cfhost} -le 253 ]; }; then
          die "not a host name: use the Public Hostname of the tunnel, e.g. play.example.org"
        fi
        ctok=""
        IFS= read -r -t 30 -n 4100 ctok; crc=$?
        [ "$crc" -le 128 ] || die "no token on stdin (timed out)"
        ctok=${ctok%$'\r'}
        cx=""
        if IFS= read -r -t 2 -n 1 cx && [ -n "$cx" ]; then unset ctok; die "one line only on stdin; nothing changed"; fi
        ctok=${ctok#"${ctok%%[![:space:]]*}"}
        ctok=${ctok%"${ctok##*[![:space:]]}"}
        if [ -z "$ctok" ]; then
          [ -s "$cfenv" ] || die "token-missing: paste the tunnel token (Cloudflare: Zero Trust > Networks > Tunnels > the tunnel > install, the long eyJ... text)"
        elif ! [[ $ctok =~ ^eyJ[A-Za-z0-9_=+/-]{40,4000}$ ]]; then
          unset ctok
          die "that is not a tunnel token (the long text that starts with eyJ); nothing changed"
        fi
        # O1304: check that wsbridge-rs is available (installed, prebuilt in winpkg-*, or cargo fallback) BEFORE
        # installing cloudflared or writing the token, so a missing cargo leaves the VPS untouched.
        if [ ! -x "$wbbin" ]; then
          if ! chaos_find_prebuilt_rs wsbridge-rs; then
            if ! { [ -f "$wbbuild" ] && chaos_has_cargo; }; then
              unset ctok
              die "wsbridge-rs unavailable: no prebuilt binary in $GH_REPO winpkg-* (${CHAOS_PREBUILT_WHY:-not found}) and cargo not found; nothing changed"
            fi
          fi
        fi
        cf_had_bin=0
        command -v cloudflared >/dev/null 2>&1 && cf_had_bin=1
        cf_applied=""
        cf_install || { unset ctok; die "cloudflared-install-failed: could not install cloudflared from pkg.cloudflare.com; nothing else changed"; }
        [ "$cf_had_bin" -eq 0 ] && cf_applied="cloudflared installed"
        if [ -n "$ctok" ]; then
          mkdir -p "$(dirname "$cfenv")" || { unset ctok; die "cannot create $(dirname "$cfenv")${cf_applied:+ (already applied: $cf_applied)}"; }
          (umask 077; printf '# Cloudflare tunnel token (chaos-ctl.sh cf-tunnel-setup); root only\nTUNNEL_TOKEN=%s\n' "$ctok" > "$cfenv.new") ||
            { unset ctok; die "cannot write $cfenv${cf_applied:+ (already applied: $cf_applied)}"; }
          unset ctok
          { chmod 600 "$cfenv.new" && mv -f "$cfenv.new" "$cfenv"; } || die "cannot write $cfenv${cf_applied:+ (already applied: $cf_applied)}"
          cf_applied="${cf_applied:+$cf_applied, }token saved to $cfenv"
          echo "token=saved"
        else
          echo "token=kept"
        fi
        { mkdir -p "$cfstate" && printf '%s\n' "$cfhost" > "$cfstate/hostname"; } || die "cannot write $cfstate/hostname${cf_applied:+ (already applied: $cf_applied)}"
        cf_applied="${cf_applied:+$cf_applied, }hostname saved"
        cf_partial="already applied: $cf_applied; services not started"
        wb_start
        unit_install "$cfunit"
        cf_unit_dropin
        systemctl enable "$cfunit" >/dev/null 2>&1 || true
        systemctl restart "$cfunit" || die "the tunnel did not start (chaos-ctl.sh service-log $cfunit) ($cf_partial)"
        sleep "${CHAOS_CF_SETTLE:-3}"
        systemctl is-active --quiet "$cfunit" || die "the tunnel did not stay up: check the token (chaos-ctl.sh service-log $cfunit) ($cf_partial)"
        echo "cf_tunnel=active"
        echo "host=$cfhost"
        echo "next: in Cloudflare, the tunnel's Public Hostname $cfhost -> http://127.0.0.1:8099; then cf-tunnel-status (edge=ok), then cf-tunnel-firewall on"
        ;;
      cf-tunnel-status)
        [ $# -eq 0 ] || die "cf-tunnel-status takes no arguments"
        if command -v cloudflared >/dev/null 2>&1; then
          echo "cloudflared=$(cloudflared --version 2>/dev/null | head -n 1 | tr -cd 'A-Za-z0-9 ._()-' | cut -c1-80)"
        else
          echo "cloudflared=missing"
        fi
        if [ -s "$cfenv" ]; then echo "token=saved"; else echo "token=missing"; fi
        cfhost=$(cf_host)
        echo "host=${cfhost:-none}"
        echo "cf_tunnel=$(systemctl is-active "$cfunit" 2>/dev/null || true)"
        echo "wsbridge=$(systemctl is-active "$wbunit" 2>/dev/null || true)"
        h=$(wb_health)
        echo "health=${h:-no answer}"
        if proxy_trusted; then echo "proxy_trusted=yes"; else echo "proxy_trusted=no"; fi
        echo "firewall=$(fw_mode)"
        # through Cloudflare: a plain GET of /login is refused by the bridge with 426 and its mark
        if [ -n "$cfhost" ]; then
          ehead=$(curl -sS --proto '=https' --max-time 15 -o /dev/null -D - "https://$cfhost/login" 2>/dev/null | tr -d '\r')
          ecode=$(printf '%s\n' "$ehead" | sed -n '1s/^HTTP\/[0-9.]* \([0-9]*\).*/\1/p')
          if [ "$ecode" = 426 ] && printf '%s\n' "$ehead" | grep -qi '^x-chaos-bridge: wsbridge'; then
            echo "edge=ok"
          elif [ -z "$ecode" ]; then
            echo "edge=no answer (DNS of $cfhost, or the tunnel is down)"
          else
            echo "edge=HTTP $ecode (not the bridge: check the Public Hostname -> http://127.0.0.1:8099)"
          fi
        else
          echo "edge=not checked (no host: cf-tunnel-setup HOSTNAME)"
        fi
        ;;
      cf-tunnel-firewall)
        sub=${1:-status}
        [ $# -le 1 ] || die "cf-tunnel-firewall [status | on]"
        case $sub in
          status) echo "firewall=$(fw_mode)" ;;
          on)
            mode=$(fw_mode)
            if [ "$mode" != open ]; then
              echo "firewall=$mode (already closed: 7171 / 7172 take only the gateways and loopback; nothing changed)"
              exit 0
            fi
            [ -f "$fwscript" ] || die "no $fwscript (CHAOS_REPO)"
            # SSH stays open to everyone (rate limited): the admin app comes from changing addresses
            sshp=$(sshd -T 2>/dev/null | awk '$1 == "port" {print $2; exit}')
            num "$sshp" || sshp=22
            webp=$(setting CHAOS_CF_WEB_PORTS 80,443)
            [[ $webp =~ ^[0-9,]*$ ]] || die "CHAOS_CF_WEB_PORTS: ports, comma separated"
            bash "$fwscript" none --admin-ips any --ssh-port "$sshp" --web-ports "$webp" --services any --force ||
              die "the firewall script failed; nothing changed"
            echo "firewall=$(fw_mode)"
            ;;
          *) die "cf-tunnel-firewall [status | on]" ;;
        esac
        ;;
    esac
    ;;
  site-cloudflare)
    sub=${1:-status}
    [ $# -le 1 ] || die "site-cloudflare [status | on | off]"
    apdir=${CHAOS_APACHE_DIR:-/etc/apache2}
    apconf="$apdir/conf-enabled/chaos-cloudflare.conf"
    if [ -d "$apdir" ]; then web=apache; elif [ -d "${CHAOS_NGINX_DIR:-/etc/nginx}" ]; then web=nginx; else web=none; fi
    case $sub in
      status) ;;
      on|off)
        harden="$REPO/tools/linux/harden_vps.sh"
        [ -f "$harden" ] || die "no $harden (CHAOS_REPO; update the server first)"
        [ "$web" = apache ] || die "this command sets Apache only, and the web server here is: $web. Nothing changed"
        bash "$harden" --site-cloudflare "$sub" || die "the website setting was not changed (the reason is above)"
        ;;
      *) die "site-cloudflare [status | on | off]" ;;
    esac
    echo "web=$web"
    if [ -e "$apconf" ]; then
      echo "setting=on"
      echo "ranges=$(grep -c '^RemoteIPTrustedProxy ' "$apconf")"
    else
      echo "setting=off"
    fi
    sfile=$(setting CHAOS_SITE_ENV /etc/chaos/site.env)
    shost=$(sed -n 's/^CHAOS_SITE_URL=["'"'"']\{0,1\}https\{0,1\}:\/\/\([A-Za-z0-9.-]*\).*/\1/p' "$sfile" 2>/dev/null | head -n 1)
    echo "host=${shost:-none}"
    if [ -n "$shost" ]; then
      shead=$(curl -sS --proto '=https' --max-time 15 -o /dev/null -D - "https://$shost/" 2>/dev/null | tr -d '\r')
      if [ -z "$shead" ]; then echo "proxied=no answer"
      elif printf '%s\n' "$shead" | grep -qi '^cf-ray:'; then echo "proxied=yes"
      else echo "proxied=no"; fi
    fi
    ;;
  r2-set|r2-status|r2-push|r2-off|r2-game-push|r2-game-off)
    r2py="$REPO/server/deploy/r2_downloads.py"
    [ -f "$r2py" ] || die "no $r2py (CHAOS_REPO; update the server first)"
    r2dl=$(setting CHAOS_DL_DIR "$(setting CHAOS_SITE_DIR /var/www/chaos)/dl")
    r2site=$(setting CHAOS_SITE_DIR /var/www/chaos)
    r2args=(--env "$(setting CHAOS_R2_ENV /etc/chaos/r2.env)" --dl "$r2dl" --live "$r2site/updates/live")
    if [ "$cmd" = r2-game-push ]; then
      r2url=$(setting CHAOS_UPDATE_URL "")
      if [ -z "$r2url" ]; then
        r2host=$(sed -n 's/^CHAOS_SITE_URL=["'"'"']\{0,1\}https\{0,1\}:\/\/\([A-Za-z0-9.-]*\).*/\1/p' "$(setting CHAOS_SITE_ENV /etc/chaos/site.env)" 2>/dev/null | head -n 1)
        [ -z "$r2host" ] || r2url="https://$r2host/updates/live/manifest.json"
      fi
      r2args+=(--url "$r2url")
    fi
    r2args+=("${cmd#r2-}")
    if [ "$cmd" = r2-set ]; then
      [ $# -eq 3 ] || die "r2-set ACCOUNT BUCKET ADDRESS (the Access Key ID and the Secret Access Key on stdin)"
      timeout 90 python3 -I "$r2py" "${r2args[@]}" -- "$@" || die "R2 was not set (the reason is above)"
      exit 0
    fi
    [ $# -eq 0 ] || die "$cmd takes no arguments"
    if [ "$cmd" != r2-status ]; then
      # an update writes the same list of downloads
      exec 7>>"$r2dl/.r2.lock" || die "no download folder $r2dl (CHAOS_DL_DIR)"
      flock -n 7 || die "another r2 command is running; try again"
      if [ -f "$KSTATE/.lock" ] && ! flock -n "$KSTATE/.lock" true; then
        die "update-running: an update or rollback is running (chaos-ctl.sh update-log)"
      fi
    fi
    case $cmd in r2-game-*)
      exec 9>>"$r2site/updates/.publish.lock" || die "no client update folder $r2site/updates (CHAOS_SITE_DIR)"
      flock -n 9 || die "publish-running: a client update is being published (chaos-ctl.sh publish-log)"
      python3 -I "$r2py" "${r2args[@]}" < /dev/null || die "$cmd failed: the site goes on sending the files R2 has not confirmed (the reason is above)"
      exit 0 ;;
    esac
    python3 -I "$r2py" "${r2args[@]}" < /dev/null || die "$cmd failed: the downloads page is as before (the reason is above)"
    ;;
  backups)
    [ $# -eq 0 ] || die "backups takes no arguments"
    # shellcheck disable=SC2031 # read in this subshell on purpose (the env file's value)
    bdir=${BACKUPDIR:-$( . "$ENVFILE" 2>/dev/null; echo "${CHAOS_BACKUP_DIR:-/var/backups/chaos}" )}
    echo "dir=$bdir"
    for kind in db data; do
      find "$bdir/$kind" -maxdepth 1 -type f \( -name '*.sql.gz' -o -name '*.tar.gz' \) \
        -printf "$kind\t%TY-%Tm-%Td %TH:%TM\t%s\t%p\n" 2>/dev/null | sort -t$'\t' -k2,2r | head -n 15 || true
    done
    ;;
  site-install)
    [ $# -eq 0 ] || die "site-install takes no arguments"
    inst="$REPO/website/install_site.sh"
    [ -x "$inst" ] || die "no $inst"
    senv=$(setting CHAOS_SITE_ENV /etc/chaos/site.env)
    [ -r "$senv" ] || die "no site settings file $senv (CHAOS_SITE_ENV; website/site.env.example)"
    mkdir -p "$(dirname "$SITELOG")"
    : > "$SITELOG"
    setsid "$inst" "$ENVFILE" "$senv" >> "$SITELOG" 2>&1 < /dev/null &
    echo "started (site-install); follow it with: chaos-ctl.sh site-log"
    ;;
  areas-publish)
    apics=0 arot=0
    for a in "$@"; do
      case $a in
        --pictures) apics=1 ;;
        --rotate) arot=1 ;;
        *) die "areas-publish [--pictures] [--rotate]" ;;
      esac
    done
    atool="$REPO/server/tools/area_inbox.py"
    [ -f "$atool" ] || die "no $atool (CHAOS_REPO): update the server's repo first (update-apply)"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    adl=$(setting CHAOS_DL_DIR "$(setting CHAOS_SITE_DIR /var/www/chaos)/dl")
    [ -d "$adl" ] || die "no download folder $adl (CHAOS_DL_DIR)"
    astate=$(setting CHAOS_AREAS_STATE /var/lib/chaos/areas)
    mkdir -p "$astate" || die "cannot create $astate"
    chmod 0700 "$astate" 2>/dev/null || true
    atok=""
    [ -r "$astate/token" ] && atok=$(tr -dc 'a-f0-9' < "$astate/token" | head -c 32)
    aold=$atok
    if [ "${#atok}" -ne 32 ] || [ "$arot" -eq 1 ]; then
      atok=$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')
      [ "${#atok}" -eq 32 ] || die "no random bytes for the token"
      ( umask 077; printf '%s\n' "$atok" > "$astate/token" ) || die "cannot write $astate/token"
    fi
    atmp=$(mktemp -d "$adl/.areas-new.XXXXXX") || die "cannot write in $adl"
    aargs=()
    if [ "$apics" -eq 1 ]; then
      aass=$(mktemp -d "$WORKDIR/chaos-areas-assets.XXXXXX") || die "no work folder $WORKDIR"
      for f in items.otb items.xml; do ln -s "$SERVER/data/items/$f" "$aass/$f"; done
      for f in Tibia.dat Tibia.spr; do ln -s "$SPPAIR/$f" "$aass/$f"; done
      aargs+=(--assets "$aass")
    fi
    aout=$(python3 -I "$atool" publish "$atmp" "${aargs[@]}" 2>&1); arc=$?
    [ -z "${aass:-}" ] || rm -rf "$aass"
    printf '%s\n' "$aout"
    if [ "$arc" -ne 0 ]; then
      rm -rf "$atmp"
      die "areas-publish: area_inbox.py failed (exit $arc); the published folder is unchanged"
    fi
    chmod 0755 "$atmp"
    find "$atmp" -type d -exec chmod 0755 {} + 2>/dev/null
    find "$atmp" -type f -exec chmod 0644 {} + 2>/dev/null
    adest="$adl/areas-$atok"
    if [ -d "$adest" ]; then mv "$adest" "$atmp.old" && rm -rf "$atmp.old"; fi
    mv "$atmp" "$adest" || die "cannot move the folder into place"
    if [ "$arot" -eq 1 ] && [ "${#aold}" -eq 32 ] && [ "$aold" != "$atok" ]; then rm -rf "$adl/areas-$aold"; fi
    asite=""
    asenv=$(setting CHAOS_SITE_ENV /etc/chaos/site.env)
    [ -r "$asenv" ] && asite=$(sed -n 's/^CHAOS_SITE_URL=\([^ #]*\).*/\1/p' "$asenv" | head -n 1)
    echo "areas-published: $(grep -c . "$adest/list.txt" 2>/dev/null || echo 0) area(s)"
    if [ -n "$asite" ]; then
      echo "url=${asite%/}/dl/areas-$atok/"
    else
      echo "url=(CHAOS_SITE_URL is not in $asenv) the folder is $adest: the site's address + /dl/areas-$atok/"
    fi
    ;;
  site-log)
    if [ ! -f "$SITELOG" ]; then
      # update-apply installs the site in its own log (step 10); this one is for site-install alone
      echo "no site install log yet ($SITELOG): site-install was never run alone; update-apply logs the site in update-log"
      exit 0
    fi
    tail -n "$(lines_arg "${1:-60}")" "$SITELOG" 2>&1
    ;;
  health|cleanup)
    # the leftovers: work folders of updates and publishes (a day old), srvNN folders, old engine and config backups
    leftovers() {
      find "$WORKDIR" -maxdepth 1 -mindepth 1 ! -type l -mtime +0 \( -name 'chaos-kit-update.*' \
        -o -name 'chaos-kit-check.*' -o -name 'chaos-publish.*' \) -print 2>/dev/null
      find "$WORKDIR" -maxdepth 1 -mindepth 1 -type d -regex '.*/srv[0-9]+' -print 2>/dev/null
      # shellcheck disable=SC2012 # plain backup names
      ls -1t "$SERVER"/tfs.antes-* 2>/dev/null | tail -n +3
      # shellcheck disable=SC2012
      ls -1td "$SERVER"/config.lua.before-* 2>/dev/null | tail -n +6
    }
    mapfile -t junk < <(leftovers)
    if [ "$cmd" = health ]; then
      [ $# -eq 0 ] || die "health takes no arguments"
      echo "unit=$UNIT"
      echo "service=$(systemctl is-active "$UNIT" 2>/dev/null || true)"
      echo "engine_pid=$(engine_pid || true)"
      if (mysql_q 'SELECT 1') >/dev/null 2>&1; then echo "database=ok"; else echo "database=down"; fi
      web=""
      fpm=$(systemctl list-units --type=service --all --no-legend 'php*-fpm*' 2>/dev/null | awk '{print $1}' | sed 's/\.service$//')
      for u in nginx apache2 httpd caddy $fpm; do
        [ "$(systemctl show "$u" -p LoadState --value 2>/dev/null)" = loaded ] || continue
        web+="${web:+ }$u:$(systemctl is-active "$u" 2>/dev/null || true)"
      done
      echo "web=${web:-none}"
      echo "disk=$(df -h / | awk 'NR==2 {print $3 "/" $2 " (" $5 ")"}')"
      echo "disk_free=$(df -h "$WORKDIR" 2>/dev/null | awk 'NR==2 {print $4}')"
      echo "mem=$(free -m | awk '/^Mem:/ {printf "%d/%d MB", $3, $2}')"
      size=0
      [ "${#junk[@]}" -eq 0 ] || size=$(du -scb "${junk[@]}" 2>/dev/null | tail -n 1 | cut -f1)
      echo "cleanup=${#junk[@]} item(s), $((size / 1048576)) MB"
      exit 0
    fi
    yes=0
    case $#:${1:-} in 0:) ;; 1:--yes) yes=1 ;; *) die "cleanup [--yes]" ;; esac
    [ "${#junk[@]}" -gt 0 ] || { echo "nothing to clean up"; exit 0; }
    total=0
    for j in "${junk[@]}"; do
      sz=$(du -sb "$j" 2>/dev/null | cut -f1)
      total=$((total + ${sz:-0}))
      if [ "$yes" = 1 ]; then
        rm -rf -- "$j" && echo "removed $j ($(( ${sz:-0} / 1048576 )) MB)"
      else
        echo "would remove $j ($(( ${sz:-0} / 1048576 )) MB)"
      fi
    done
    if [ "$yes" = 1 ]; then echo "freed $((total / 1048576)) MB"
    else echo "total $((total / 1048576)) MB (cleanup --yes removes them)"; fi
    ;;
  timezone)
    # O439: the machine's clock zone against the one the game needs. The decision is server/tools/chaos_timezone.py (the same
    # as the health check "timezone" and launch-check); only `set` changes anything, and it never restarts the game.
    tzpy="$REPO/server/tools/chaos_timezone.py"
    [ -r "$tzpy" ] || die "no $tzpy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    case ${1:-} in
      '')
        [ $# -eq 0 ] || die "timezone [set]"
        python3 -I "$tzpy" status --env-file "$ENVFILE"
        exit $?
        ;;
      set)
        [ $# -eq 1 ] || die "timezone [set]"
        command -v timedatectl >/dev/null 2>&1 || die "timedatectl-not-found: this machine has no timedatectl (set the zone by hand: ln -sf /usr/share/zoneinfo/ZONE /etc/localtime)"
        tzwant=$(python3 -I "$tzpy" expected --env-file "$ENVFILE") || die "cannot read the expected zone"
        [[ $tzwant =~ ^[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+){0,2}$ ]] || die "bad zone name"
        timedatectl set-timezone "$tzwant" || die "timedatectl set-timezone $tzwant failed"
        echo "timezone_set=$tzwant"
        tzrc=0
        python3 -I "$tzpy" status --env-file "$ENVFILE" || tzrc=$?
        echo "restart_needed=yes"
        echo "note=the running game server keeps the old zone until it restarts: restart it now (chaos-ctl.sh restart, admin app Painel > Servidor). Nothing was restarted."
        exit "$tzrc"
        ;;
      *) die "timezone [set]" ;;
    esac
    ;;
  failsafe-status|failsafe-set)
    # O830: the failsafe of the watchdog (server/tools/chaos_failsafe.py); status reads, set writes one line of the settings
    fspy="$REPO/server/tools/chaos_failsafe.py"
    [ -r "$fspy" ] || die "no $fspy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    if [ "$cmd" = failsafe-status ]; then
      [ $# -eq 0 ] || die "failsafe-status takes no arguments"
      python3 -I "$fspy" status --conf "$FSCONF" --state "$FSSTATE" --update-state "$FSDEPLOY" --server "$SERVER" \
        --log-dir "$(dirname "$LOG")" --backup-dir "${BACKUPDIR:-/var/backups/chaos}" --unit "$UNIT" --kit "$KIT"
      fsrc=$?
      # on the kit the watchdog knows its folders only through the drop-in of failsafe-install
      if [ -n "$KIT" ]; then
        if grep -qs -- "^Environment=CHAOS_FAILSAFE_KIT=$KIT " "$SYSD/chaos-watchdog.service.d/chaos-kit.conf"; then echo "kit_paths=installed"
        else
          echo "kit_paths=missing"
          echo "note=the watchdog does not watch the kit's crashes yet: failsafe-install"
        fi
      fi
      exit "$fsrc"
    fi
    [ $# -eq 2 ] || die "failsafe-set KEY VALUE (autoRollback on|off; db, companions, crashLoop, boot, disk on|off; crashLoopCount, crashLoopMinutes, diskMinFreeMB a number)"
    [[ $1 =~ ^(autoRollback|db|companions|crashLoop|boot|disk|crashLoopCount|crashLoopMinutes|diskMinFreeMB)$ ]] || die "failsafe-set: unknown setting"
    [[ $2 =~ ^(on|off|[0-9]{1,7})$ ]] || die "failsafe-set: VALUE is on, off or a number"
    python3 -I "$fspy" set "$1" "$2" --conf "$FSCONF" || die "failsafe-set: refused (see above)"
    echo "note=the watchdog reads it at its next run (within a minute); nothing was restarted"
    ;;
  failsafe-install)
    # O830: the watchdog unit and timer from the repository (only when they differ), on the Linux kit a drop-in with the
    # kit's folders, env file and update state, the database drop-in (Restart=on-failure) for mariadb / mysql when
    # installed, daemon-reload when something changed, the timer enabled and started. Idempotent; never restarts the game
    # or the database.
    [ $# -eq 0 ] || die "failsafe-install takes no arguments"
    fschanged=0
    for f in chaos-watchdog.service chaos-watchdog.timer; do
      [ -f "$REPO/server/deploy/$f" ] || die "no $REPO/server/deploy/$f"
      if ! cmp -s "$REPO/server/deploy/$f" "$SYSD/$f"; then
        install -m 0644 "$REPO/server/deploy/$f" "$SYSD/$f" || die "cannot install $SYSD/$f"
        echo "installed=$SYSD/$f"
        fschanged=1
      fi
    done
    # the unit file has the paths of the other layout (/opt/chaos/server, chaos_crashlog.sh, chaos_update.sh)
    fskit="$SYSD/chaos-watchdog.service.d/chaos-kit.conf"
    if [ -n "$KIT" ]; then
      for f in "$KIT" "$SERVER" "$REPO" "$FSDEPLOY" "$ENVFILE" "$UNIT"; do
        [[ $f =~ ^[A-Za-z0-9_./@-]+$ ]] || die "failsafe-install: a path systemd would misread: $f"
      done
      fsnew=$(mktemp) || die "mktemp failed"
      printf '%s\n' "# Cinders of Chaos: the hang watchdog and failsafe on the Linux kit (written by chaos-ctl.sh failsafe-install)" \
        "[Service]" "EnvironmentFile=-$ENVFILE" "Environment=CHAOS_FAILSAFE_KIT=$KIT CHAOS_FAILSAFE_UPDATE_STATE=$FSDEPLOY" "ExecStart=" \
        "ExecStart=/usr/bin/python3 -I $REPO/server/tools/chaos_watchdog.py --unit $UNIT --port 7171 --repo $REPO --server $SERVER" \
        > "$fsnew"
      if ! cmp -s "$fsnew" "$fskit"; then
        if ! install -d -m 0755 "$(dirname "$fskit")" || ! install -m 0644 "$fsnew" "$fskit"; then
          rm -f "$fsnew"
          die "cannot install $fskit"
        fi
        echo "installed=$fskit"
        fschanged=1
      fi
      rm -f "$fsnew"
    elif [ -f "$fskit" ]; then
      rm -f "$fskit" || die "cannot remove $fskit"
      echo "removed=$fskit"
      fschanged=1
    fi
    fsdrop="$REPO/server/deploy/chaos-db-failsafe.conf"
    [ -f "$fsdrop" ] || die "no $fsdrop"
    fsdb=""
    for db in mariadb mysql; do
      [ "$(systemctl show "$db" -p LoadState --value 2>/dev/null)" = loaded ] || continue
      fsdb="$fsdb $db"
      if ! cmp -s "$fsdrop" "$SYSD/$db.service.d/chaos-failsafe.conf"; then
        install -d -m 0755 "$SYSD/$db.service.d" || die "cannot create $SYSD/$db.service.d"
        install -m 0644 "$fsdrop" "$SYSD/$db.service.d/chaos-failsafe.conf" || die "cannot install the $db drop-in"
        echo "installed=$SYSD/$db.service.d/chaos-failsafe.conf"
        fschanged=1
      fi
    done
    [ "$fschanged" = 0 ] || systemctl daemon-reload || die "systemctl daemon-reload failed"
    systemctl enable --now chaos-watchdog.timer || die "cannot enable chaos-watchdog.timer"
    echo "database_units=${fsdb# }"
    echo "changed=$([ "$fschanged" = 1 ] && echo yes || echo no)"
    echo "watchdog_timer=$(systemctl is-enabled chaos-watchdog.timer 2>/dev/null),$(systemctl is-active chaos-watchdog.timer 2>/dev/null)"
    ;;
  house-fix)
    # O758 (owner 2026-11-24 "Corretor de casas: pode fazer"): the house fixer of O742 as a button. The dry run reads the map
    # only; --write needs the server stopped (the fixer replaces the map file), keeps a dated copy and starts the server again.
    hwrite=0
    for a in "$@"; do
      case $a in
        --write) hwrite=1 ;;
        *) die "house-fix [--write]" ;;
      esac
    done
    [ -d "$REPO" ] || die "no repo $REPO (CHAOS_REPO)"
    htool="$REPO/server/tools/fix_houses.py"
    [ -f "$htool" ] || die "no $htool (CHAOS_REPO): update the server's repo first (update-apply)"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    # the world map as fix_houses.py finds it (audit_map_tiles.py map_path): config.lua mapName, else the one .otbm of data/world
    hmap=""
    hname=$(sed -n -E 's/^[[:space:]]*mapName[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' "$SERVER/config.lua" 2>/dev/null | head -n 1)
    if [ -n "$hname" ] && [ -f "$SERVER/data/world/$hname.otbm" ]; then
      hmap="$SERVER/data/world/$hname.otbm"
    else
      hmaps=$(find "$SERVER/data/world" -maxdepth 1 -name '*.otbm' 2>/dev/null)
      [ -n "$hmaps" ] && [ "$(printf '%s\n' "$hmaps" | wc -l)" -eq 1 ] && hmap=$hmaps
    fi
    [ -n "$hmap" ] || die "house-fix: no world map in $SERVER/data/world (config.lua mapName)"
    if [ "$hwrite" -eq 0 ]; then
      hrc=0
      hout=$(python3 -I "$htool" "$SERVER" --dry-run 2>&1) || hrc=$?
      if [ "$hrc" -ne 0 ]; then
        echo "house_fix=refused"
      elif printf '%s\n' "$hout" | grep -q '^house fixer: nothing to fix'; then
        echo "house_fix=nothing"
      else
        echo "house_fix=dry-run"
      fi
      echo "map=$hmap"
      printf '%s\n' "$hout"
      exit "$hrc"
    fi
    need_unit
    hold_failsafe
    systemctl stop "$UNIT" || die "house-fix: the server did not stop; nothing changed"
    hbak="$hmap.house-fix-$(date +%Y%m%d-%H%M%S)"
    if ! cp -p "$hmap" "$hbak"; then
      systemctl start "$UNIT" || true
      die "house-fix: cannot copy the map to $hbak; nothing changed, the server was started again"
    fi
    hrc=0
    hout=$(python3 -I "$htool" "$SERVER" --write 2>&1) || hrc=$?
    # the fixer writes the new map as this user (root): the engine's user keeps it
    chown --reference="$hbak" "$hmap" 2>/dev/null || true
    chmod --reference="$hbak" "$hmap" 2>/dev/null || true
    hsrv=started
    systemctl start "$UNIT" || hsrv=start-failed
    if [ "$hrc" -ne 0 ]; then
      echo "house_fix=refused"
    elif printf '%s\n' "$hout" | grep -q '^house fixer: nothing to fix'; then
      echo "house_fix=nothing"
    else
      echo "house_fix=written"
    fi
    echo "map=$hmap"
    echo "backup=$hbak"
    echo "server=$hsrv"
    printf '%s\n' "$hout"
    if [ "$hsrv" != started ] && [ "$hrc" -eq 0 ]; then hrc=1; fi
    exit "$hrc"
    ;;
  launch-wipe)
    lwwrite=0
    for a in "$@"; do
      case $a in
        --write) lwwrite=1 ;;
        *) die "launch-wipe [--write]" ;;
      esac
    done
    [ -d "$REPO" ] || die "no repo $REPO (CHAOS_REPO)"
    lwtool="$REPO/server/deploy/launch_wipe.py"
    [ -f "$lwtool" ] || die "no $lwtool (CHAOS_REPO): update the server's repo first (update-apply)"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    [ -d "$ROOT/mariadb/bin" ] && PATH="$PATH:$ROOT/mariadb/bin"
    # shellcheck disable=SC2031
    IFS=$'\t' read -r lwdb lwenv_bdir <<EOF
$( set -a; . "$ENVFILE"; set +a; printf '%s\t%s\n' "${CHAOS_DB_NAME:-chaos}" "${CHAOS_BACKUP_DIR:-/var/backups/chaos}" )
EOF
    if [ "$lwwrite" -eq 0 ]; then
      echo "launch_wipe=dry-run"
      lwrc=0
      python3 -I "$lwtool" --env-file "$ENVFILE" 2>&1 || lwrc=$?
      [ "$lwrc" -eq 0 ] || exit 1
      exit 0
    fi
    need_unit
    lwbdir=${BACKUPDIR:-$lwenv_bdir}
    lwstart=$(date +%s)
    CHAOS_CTL_NO_SUDO=1 "$SELF" backup || die "launch-wipe: the backup failed; nothing changed"
    lwdump=""
    for f in "$lwbdir"/db/chaos-db-"$lwdb"-*.sql.gz; do
      [ -s "$f" ] || continue
      [ "$(stat -c %Y "$f")" -ge "$lwstart" ] || continue
      lwdump=$f
    done
    [ -n "$lwdump" ] || die "launch-wipe: no new dump in $lwbdir/db; nothing changed"
    echo "backup=$lwdump"
    hold_failsafe
    lwwas=$(systemctl is-active "$UNIT" 2>/dev/null || true)
    if [ "$lwwas" = active ] || [ "$lwwas" = activating ] || [ "$lwwas" = deactivating ]; then # stopping: it still saves the players
      systemctl stop "$UNIT" || die "launch-wipe: the server did not stop; nothing changed"
    fi
    lwrc=0
    if kit_db_start; then
      lwout=$(python3 -I "$lwtool" --env-file "$ENVFILE" --execute --confirm "WIPE $lwdb" --backup "$lwdump" 2>&1) || lwrc=$?
    else
      lwrc=1
      lwout="launch-wipe: kit database did not start; nothing changed"
    fi
    kit_db_stop
    if [ "$lwrc" -eq 0 ]; then echo "launch_wipe=done"; else echo "launch_wipe=failed"; fi
    printf '%s\n' "$lwout"
    if [ "$lwwas" = active ] || [ "$lwwas" = activating ]; then
      if systemctl start "$UNIT"; then echo "server=started"; else echo "server=start-failed"; exit 1; fi
    else
      echo "server=left-stopped"
    fi
    [ "$lwrc" -eq 0 ] || exit 1
    exit 0
    ;;
  house-store-check)
    # O953: the house item store (tile_store) against the installed map. Read only unless --rescue --write; the rescue needs
    # the server stopped (the engine keeps houses and mailboxes in memory), so this stops it and starts it again only when
    # it was running before (a map swap in progress stays stopped).
    hsrescue=0
    hswrite=0
    for a in "$@"; do
      case $a in
        --rescue) hsrescue=1 ;;
        --write) hswrite=1 ;;
        *) die "house-store-check [--rescue [--write]]" ;;
      esac
    done
    [ "$hswrite" -eq 0 ] || [ "$hsrescue" -eq 1 ] || die "house-store-check: --write goes with --rescue"
    [ -d "$REPO" ] || die "no repo $REPO (CHAOS_REPO)"
    hstool="$REPO/server/tools/house_store_check.py"
    [ -f "$hstool" ] || die "no $hstool (CHAOS_REPO): update the server's repo first (update-apply)"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    [ -d "$ROOT/mariadb/bin" ] && PATH="$PATH:$ROOT/mariadb/bin"
    hsargs=("$SERVER" --env-file "$ENVFILE")
    [ "$hsrescue" -eq 0 ] || hsargs+=(--rescue)
    hswas=""
    if [ "$hswrite" -eq 1 ]; then
      hsargs+=(--write)
      need_unit
      hold_failsafe
      hswas=$(systemctl is-active "$UNIT" 2>/dev/null || true)
      if [ "$hswas" = active ] || [ "$hswas" = activating ] || [ "$hswas" = deactivating ]; then # stopping: it still saves the players
        systemctl stop "$UNIT" || die "house-store-check: the server did not stop; nothing changed"
      fi
    fi
    hsrc=0
    if [ "$hswrite" -eq 1 ] && ! kit_db_start; then
      hsrc=1
      hsout="house-store-check: kit database did not start; nothing changed"
    else
      hsout=$(python3 -I "$hstool" "${hsargs[@]}" 2>&1) || hsrc=$?
    fi
    [ "$hswrite" -eq 0 ] || kit_db_stop
    printf '%s\n' "$hsout"
    if [ "$hswrite" -eq 1 ]; then
      if [ "$hswas" = active ] || [ "$hswas" = activating ]; then
        if systemctl start "$UNIT"; then echo "server=started"; else echo "server=start-failed"; exit 1; fi
      else
        echo "server=left-stopped"
      fi
    fi
    if printf '%s\n' "$hsout" | grep -q '^house_store=refused'; then exit 1; fi
    printf '%s\n' "$hsout" | grep -q '^house_store=' || exit 1
    [ "$hsrc" -le 1 ] || exit 1
    exit 0
    ;;
  world-fetch)
    [ "$#" -eq 1 ] || die "world-fetch NAME"
    fname=$1
    [[ $fname =~ ^[A-Za-z0-9_][A-Za-z0-9._-]*$ ]] || die "world-fetch: NAME is letters, digits, . _ -"
    need_gh
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    fdir=$(setting CHAOS_WORLDS_DIR "$ROOT/worlds")
    mkdir -p "$fdir" || die "world-fetch: cannot make $fdir"
    ftmp=$(mktemp -d "$fdir/.fetch-XXXXXX") || die "world-fetch: no temp folder in $fdir"
    trap 'rm -rf "$ftmp"' EXIT
    if ! chaos_gh_release_asset "$GH_REPO" "world-$fname" "$fname.tar.gz" "$ftmp/w.tar.gz" 2147483648; then
      echo "world_fetch=refused"
      echo "world=$fname"
      echo "why=${CHAOS_GH_WHY:-download-failed}"
      exit 1
    fi
    frc=0
    fout=$(python3 -I - "$ftmp/w.tar.gz" "$ftmp/out" "$fname" 2>&1 <<'PY'
import hashlib, os, sys, tarfile
src, out, fname = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out)

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

tar_sha = sha256_file(src)
n = size = 0
with tarfile.open(src, 'r:gz') as t:
    for m in t.getmembers():
        raw = m.name
        name = raw[2:] if raw.startswith('./') else raw
        if m.isdir() and not raw.startswith('/') and '..' not in raw.split('/'):
            continue
        if not name or not m.isfile() or raw.startswith('/') or '..' in raw.split('/'):
            sys.exit('refused: %s is not a plain file inside the folder' % m.name)
        dst = os.path.join(out, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with t.extractfile(m) as f, open(dst, 'wb') as w:
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                w.write(b)
        n += 1
        size += m.size
top = os.listdir(out)
if not any(f.endswith('.json') for f in top):
    sys.exit('refused: no world manifest (NAME.json) at the top of the archive')
commit = 'unknown'
info_path = os.path.join(out, 'RELEASE_INFO.txt')
if os.path.isfile(info_path):
    with open(info_path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            if line.startswith('commit='):
                val = line.split('=', 1)[1].strip()
                if val:
                    commit = val
                break
otbm_path = os.path.join(out, fname + '.otbm')
if not os.path.isfile(otbm_path):
    otbms = [f for f in sorted(top) if f.endswith('.otbm') and os.path.isfile(os.path.join(out, f))]
    otbm_path = os.path.join(out, otbms[0]) if len(otbms) == 1 else ''
otbm_sha = sha256_file(otbm_path) if otbm_path and os.path.isfile(otbm_path) else 'unknown'
print('files=%d' % n)
print('bytes=%d' % size)
print('commit=%s' % commit)
print('otbm_sha256=%s' % otbm_sha)
print('tar_sha256=%s' % tar_sha)
PY
) || frc=$?
    if [ "$frc" -ne 0 ]; then
      echo "world_fetch=refused"
      echo "world=$fname"
      echo "why=$(printf '%s' "$fout" | tail -n 1)"
      exit 1
    fi
    rm -rf "$fdir/$fname.old"
    [ ! -e "$fdir/$fname" ] || mv "$fdir/$fname" "$fdir/$fname.old"
    mv "$ftmp/out" "$fdir/$fname"
    rm -rf "$fdir/$fname.old"
    echo "world_fetch=fetched"
    echo "world=$fname"
    printf '%s\n' "$fout"
    exit 0
    ;;
  world-status|world-install|world-revert)
    # O963: a generated world (world_gen.py) in place of the base map, through server/tools/install_world.py of the repo.
    # The engine loads the map at start only, so --write stops the server; a new world stays stopped (the house item store
    # and the launch wipe come before the first start), a revert starts it again when it was running.
    wcmd=$cmd
    [ -d "$REPO" ] || die "no repo $REPO (CHAOS_REPO)"
    wtool="$REPO/server/tools/install_world.py"
    [ -f "$wtool" ] || die "no $wtool (CHAOS_REPO): update the server's repo first (update-apply)"
    # O988: the base global events that name base map positions (yasir.lua, the spy holes, ...) go off on a generated world
    # and come back on a revert, like install_all.py step worldscripts (install_world.py leaves globalevents.xml alone); the
    # base raids that spawn at base map positions too (raids.xml, O1059)
    wgev="$REPO/server/tools/patch_world_base_scripts.py"
    wreg="$REPO/server/tools/patch_base_spawns.py"
    for f in "$wgev" "$wreg"; do
      [ -f "$f" ] || die "no $f (CHAOS_REPO): update the server's repo first (update-apply)"
    done
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    wdir=$(setting CHAOS_WORLDS_DIR "$ROOT/worlds")
    if [ "$wcmd" = world-status ]; then
      [ "$#" -eq 0 ] || die "world-status"
      wrc=0
      wout=$(python3 -I "$wtool" "$SERVER" --status 2>&1) || wrc=$?
      if [ "$wrc" -ne 0 ]; then printf '%s\n' "$wout"; exit 1; fi
      printf '%s\n' "$wout" | tr ' ' '\n' | grep -E '^(world|map)='
      echo "worlds_dir=$wdir"
      if [ -d "$wdir" ]; then
        for d in "$wdir"/*/; do
          [ -d "$d" ] || continue
          n=$(basename "$d")
          [[ $n =~ ^[A-Za-z0-9_][A-Za-z0-9._-]*$ ]] || continue
          ls "$d"*.json >/dev/null 2>&1 && echo "available=$n"
        done
      fi
      exit 0
    fi
    wname=""
    wwrite=0
    for a in "$@"; do
      case $a in
        --write) wwrite=1 ;;
        -*) die "$wcmd: unknown option $a" ;;
        *)
          if [ "$wcmd" != world-install ] || [ -n "$wname" ]; then die "world-install NAME [--write] | world-revert [--write]"; fi
          wname=$a ;;
      esac
    done
    wargs=("$SERVER")
    if [ "$wcmd" = world-install ]; then
      [ -n "$wname" ] || die "world-install NAME [--write]"
      if [[ $wname =~ ^[A-Za-z0-9_][A-Za-z0-9._-]*$ ]]; then
        wpath="$wdir/$wname"
      elif [[ $wname =~ ^/[A-Za-z0-9._/-]+$ ]] && [[ $wname != *..* ]]; then
        wpath=$wname
      else
        die "world-install: NAME is a folder of $wdir (letters, digits, . _ -) or an absolute path"
      fi
      [ -d "$wpath" ] || die "world-install: no folder $wpath"
      wargs+=(--world "$wpath")
    else
      wargs+=(--revert)
    fi
    key="world_${wcmd#world-}"
    wsflag=--off
    [ "$wcmd" = world-install ] || wsflag=--on
    wsrc=0
    wsout=""
    world_scripts() {
      # $1: --dry-run or nothing. Sets wsrc and wsout; on a generated world monsters.xml also loses its dead wrong-case
      # first lines (patch_base_spawns.py --registry-only), as in the install_all.py step
      local more
      wsout=$(python3 -I "$wgev" "$SERVER/data" "$wsflag" ${1:+"$1"} 2>&1) || wsrc=$?
      if [ "$wsrc" -eq 0 ] && [ "$wsflag" = --off ]; then
        more=$(python3 -I "$wreg" "$SERVER/data" --config "$SERVER/config.lua" --registry-only ${1:+"$1"} 2>&1) || wsrc=$?
        wsout=$(printf '%s\n%s' "$wsout" "$more")
      fi
    }
    if [ "$wwrite" -eq 0 ]; then
      wrc=0
      wout=$(python3 -I "$wtool" "${wargs[@]}" --dry-run 2>&1) || wrc=$?
      if [ "$wrc" -ne 0 ]; then
        echo "$key=refused"
      elif printf '%s\n' "$wout" | grep -q 'is installed already: nothing to do'; then
        echo "$key=nothing"
      else
        echo "$key=dry-run"
      fi
      [ -z "$wname" ] || echo "world=$wname"
      if [ "$wrc" -eq 0 ]; then
        world_scripts --dry-run
        if [ "$wsrc" -eq 0 ]; then echo "world_scripts=dry-run"; else echo "world_scripts=failed"; fi
      fi
      printf '%s\n' "$wout"
      [ -z "$wsout" ] || printf '%s\n' "$wsout"
      [ "$wrc" -eq 0 ] && [ "$wsrc" -eq 0 ] || exit 1
      exit 0
    fi
    need_unit
    # the files the tool writes keep the owner of the server folder (the engine may run as its own user, server-user)
    wown=$(stat -c '%u:%g' "$SERVER/config.lua" 2>/dev/null || true)
    wmode=$(stat -c '%a' "$SERVER/config.lua" 2>/dev/null || true)
    hold_failsafe
    wwas=$(systemctl is-active "$UNIT" 2>/dev/null || true)
    if [ "$wwas" = active ] || [ "$wwas" = activating ] || [ "$wwas" = deactivating ]; then # stopping: it still saves the players
      systemctl stop "$UNIT" || die "$wcmd: the server did not stop; nothing changed"
    fi
    wstamp=$(mktemp)
    wrc=0
    wout=$(python3 -I "$wtool" "${wargs[@]}" 2>&1) || wrc=$?
    # also after "nothing to do": a world installed before this step came keeps the base events until it runs
    [ "$wrc" -ne 0 ] || world_scripts
    if [ -n "$wown" ] && [ "$wown" != "0:0" ]; then
      chown "$wown" "$SERVER/config.lua" 2>/dev/null || true
      find "$SERVER/data/world" "$SERVER/data/npc" "$SERVER/data/scripts/chaos_world" "$SERVER/data/globalevents" "$SERVER/data/raids" "$SERVER/data/scripts/customs" \
        "$SERVER/data/monster" -newer "$wstamp" -user 0 -exec chown "$wown" {} + 2>/dev/null || true
    fi
    [ -z "$wmode" ] || chmod "$wmode" "$SERVER/config.lua" 2>/dev/null || true
    rm -f "$wstamp"
    if [ "$wrc" -ne 0 ]; then
      echo "$key=refused"
    elif [ "$wcmd" = world-revert ]; then
      echo "$key=reverted"
    elif printf '%s\n' "$wout" | grep -q 'is installed already: nothing to do'; then
      echo "$key=nothing"
    else
      echo "$key=installed"
    fi
    [ -z "$wname" ] || echo "world=$wname"
    if [ "$wrc" -eq 0 ]; then
      if [ "$wsrc" -ne 0 ]; then echo "world_scripts=failed"; elif [ "$wsflag" = --off ]; then echo "world_scripts=off"; else echo "world_scripts=on"; fi
    fi
    wsrv="left-stopped"
    if [ "$wwas" = active ] || [ "$wwas" = activating ]; then
      if [ "$wcmd" = world-revert ] || [ "$wrc" -ne 0 ]; then
        # a revert, or a refused install (nothing changed): the server comes back as it was
        if systemctl start "$UNIT"; then wsrv=started; else wsrv=start-failed; fi
      else
        wsrv=stopped
      fi
    fi
    echo "server=$wsrv"
    printf '%s\n' "$wout"
    [ -z "$wsout" ] || printf '%s\n' "$wsout"
    [ "$wrc" -eq 0 ] && [ "$wsrc" -eq 0 ] || exit 1
    # the beta's explored map follows the installed world (O1254); a failure is named and changes nothing else
    if [ "$wrc" -eq 0 ] && [ -d "$(setting CHAOS_SITE_DIR /var/www/chaos)" ]; then
      CHAOS_CTL_NO_SUDO=1 "$SELF" revealmap-build 2>&1 || echo "revealmap=failed"
    fi
    [ "$wsrv" != start-failed ] || exit 1
    exit 0
    ;;
  realmwar-swap)
    # O864: the Realm War Frontier zones follow their owners. The server writes data/chaos_realmwar_frontier.json at the
    # week turn (only while realmwar_config.lua says enabled = true); this swaps the zones whose owner changed. The map
    # file is replaced, so --write stops the server first, keeps a dated copy and starts it again.
    rwrite=0
    for a in "$@"; do
      case $a in
        --write) rwrite=1 ;;
        *) die "realmwar-swap [--write]" ;;
      esac
    done
    [ -d "$REPO" ] || die "no repo $REPO (CHAOS_REPO)"
    rtool="$REPO/server/tools/install_realm_frontier.py"
    [ -f "$rtool" ] || die "no $rtool (CHAOS_REPO): update the server's repo first (update-apply)"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    rcfg="$SERVER/data/scripts/chaos/realmwar_config.lua"
    if ! grep -q -E '^[[:space:]]*enabled[[:space:]]*=[[:space:]]*true\b' "$rcfg" 2>/dev/null; then
      echo "realmwar_swap=off"
      echo "chaos-ctl: realmwar-swap: the Realm War is off ($rcfg does not say enabled = true); nothing done" >&2
      exit 1
    fi
    # the map as the tool finds it (install_content_areas default_map): config.lua mapName, else the one .otbm of data/world
    rmap=""
    rname=$(sed -n -E 's/^[[:space:]]*mapName[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' "$SERVER/config.lua" 2>/dev/null | head -n 1)
    if [ -n "$rname" ] && [ -f "$SERVER/data/world/$rname.otbm" ]; then
      rmap="$SERVER/data/world/$rname.otbm"
    else
      rmaps=$(find "$SERVER/data/world" -maxdepth 1 -name '*.otbm' 2>/dev/null)
      [ -n "$rmaps" ] && [ "$(printf '%s\n' "$rmaps" | wc -l)" -eq 1 ] && rmap=$rmaps
    fi
    [ -n "$rmap" ] || die "realmwar-swap: no world map in $SERVER/data/world (config.lua mapName)"
    rrc=0
    rout=$(python3 -I "$rtool" "$SERVER/data" --swap 2>&1) || rrc=$?
    rzones=$(printf '%s\n' "$rout" | grep -c -E '^[a-z0-9_]+: swap ' || true)
    if [ "$rrc" -ne 0 ]; then
      rstate=refused
    elif printf '%s\n' "$rout" | grep -q '^realmfrontier: skipped'; then
      rstate=skipped
    elif [ "$rzones" -eq 0 ]; then
      rstate=nothing
    else
      rstate=dry-run
    fi
    if [ "$rwrite" -eq 0 ] || [ "$rstate" != dry-run ]; then
      echo "realmwar_swap=$rstate"
      echo "zones=$rzones"
      echo "map=$rmap"
      printf '%s\n' "$rout"
      exit "$rrc"
    fi
    need_unit
    hold_failsafe
    systemctl stop "$UNIT" || die "realmwar-swap: the server did not stop; nothing changed"
    rbak="$rmap.realmwar-swap-$(date +%Y%m%d-%H%M%S)"
    if ! cp -p "$rmap" "$rbak"; then
      systemctl start "$UNIT" || true
      die "realmwar-swap: cannot copy the map to $rbak; nothing changed, the server was started again"
    fi
    rrc=0
    rout=$(python3 -I "$rtool" "$SERVER/data" --swap --write 2>&1) || rrc=$?
    chown --reference="$rbak" "$rmap" 2>/dev/null || true
    chmod --reference="$rbak" "$rmap" 2>/dev/null || true
    rsrv=started
    systemctl start "$UNIT" || rsrv=start-failed
    if [ "$rrc" -ne 0 ]; then echo "realmwar_swap=refused"; else echo "realmwar_swap=written"; fi
    echo "zones=$rzones"
    echo "map=$rmap"
    echo "backup=$rbak"
    echo "server=$rsrv"
    printf '%s\n' "$rout"
    if [ "$rsrv" != started ] && [ "$rrc" -eq 0 ]; then rrc=1; fi
    exit "$rrc"
    ;;
  spawn-data)
    # O765 (owner 2026-11-25: the VPS steps of the docs get a button): the spawn data generated from the map that is really
    # loaded, the step server/README.md and docs/MAP_GUIDE.md "Content plans" ask after a map or spawn change: the bounty
    # pool (gen_bounty_pool.py), the bestiary spawns (gen_bestiary_spawns.py), then the map markers (gen_poi.py, which reads
    # both). No flag: the dry run (both made in a temp folder and compared, nothing written). --write: the installed copies
    # of SERVER/data/scripts/chaos are replaced (the old one kept as FILE.before-spawn-data, owner and mode kept), then
    # gen_poi.py rewrites data/chaos_poi.lua. The scripts read them at a start: restart_needed=yes when one changed. The
    # files step of update-apply / install_all.py copies the repo's bounty_pool.lua and bestiary_spawns.lua back:
    # NAME_repo_copy=differs says the repo copy is behind (run this again after an update until the repo has the new files).
    swrite=0
    for a in "$@"; do
      case $a in
        --write) swrite=1 ;;
        *) die "spawn-data [--write]" ;;
      esac
    done
    [ -d "$REPO" ] || die "no repo $REPO (CHAOS_REPO)"
    for t in gen_bounty_pool.py gen_bestiary_spawns.py gen_poi.py; do
      [ -f "$REPO/server/tools/$t" ] || die "no $REPO/server/tools/$t (CHAOS_REPO): update the server's repo first (update-apply)"
    done
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    sdir="$SERVER/data/scripts/chaos"
    [ -d "$sdir" ] || die "no $sdir (CHAOS_SERVER_DIR; run install_all.py)"
    stmp=$(mktemp -d) || die "spawn-data: no temp folder"
    trap 'rm -rf "$stmp"' EXIT
    src=0
    sout=""
    for f in bounty_pool bestiary_spawns; do
      o=$(python3 -I "$REPO/server/tools/gen_$f.py" "$SERVER/data" "$stmp/$f.lua" 2>&1) || src=$?
      sout+="$o"$'\n'
      [ "$src" -eq 0 ] || break
    done
    if [ "$src" -ne 0 ]; then
      echo "spawn_data=failed"
      printf '%s' "$sout"
      exit 1
    fi
    schanged=0
    for f in bounty_pool bestiary_spawns; do
      if [ ! -f "$sdir/$f.lua" ]; then
        s=new
        schanged=1
      elif cmp -s "$stmp/$f.lua" "$sdir/$f.lua"; then
        s=same
      else
        s=changed
        schanged=1
      fi
      if cmp -s "$stmp/$f.lua" "$REPO/server/data/scripts/chaos/$f.lua"; then r=same; else r=differs; fi
      echo "$f=$s"
      echo "${f}_repo_copy=$r"
      echo "${f}_lines=$(wc -l < "$stmp/$f.lua")"
    done
    if [ "$swrite" -eq 0 ]; then
      if [ "$schanged" -eq 1 ]; then echo "spawn_data=dry-run"; else echo "spawn_data=nothing"; fi
      printf '%s' "$sout"
      exit 0
    fi
    for f in bounty_pool bestiary_spawns; do
      t="$sdir/$f.lua"
      if cmp -s "$stmp/$f.lua" "$t" 2>/dev/null; then continue; fi
      if [ -f "$t" ]; then
        cp -p "$t" "$t.before-spawn-data" || die "spawn-data: cannot keep $t.before-spawn-data; nothing more written"
      fi
      cp --remove-destination "$stmp/$f.lua" "$t" || die "spawn-data: cannot write $t"
      if [ -f "$t.before-spawn-data" ]; then
        chown --reference="$t.before-spawn-data" "$t" 2>/dev/null || true
        chmod --reference="$t.before-spawn-data" "$t" 2>/dev/null || true
      fi
    done
    ppoi="$SERVER/data/chaos_poi.lua"
    if [ -f "$ppoi" ]; then cp -p "$ppoi" "$stmp/poi.before"; fi
    prc=0
    pout=$(python3 -I "$REPO/server/tools/gen_poi.py" "$SERVER" 2>&1) || prc=$?
    if [ "$prc" -ne 0 ]; then
      pstate=failed
    elif [ -f "$stmp/poi.before" ] && cmp -s "$stmp/poi.before" "$ppoi"; then
      pstate=same
    else
      pstate=changed
      schanged=1
    fi
    if [ -f "$stmp/poi.before" ] && [ -f "$ppoi" ]; then
      chown --reference="$stmp/poi.before" "$ppoi" 2>/dev/null || true
      chmod --reference="$stmp/poi.before" "$ppoi" 2>/dev/null || true
    fi
    echo "poi=$pstate"
    if [ "$schanged" -eq 1 ]; then
      echo "spawn_data=written"
      echo "restart_needed=yes"
    else
      echo "spawn_data=nothing"
      echo "restart_needed=no"
    fi
    printf '%s' "$sout"
    printf '%s\n' "$pout"
    [ "$prc" -eq 0 ] || exit 1
    exit 0
    ;;
  launch-check)
    # read-only (O440): launch_check.py reads the installed server, the env file, the backup folder and the checkout. The counts
    # of the database and the payments status need root, so they come from here, on its stdin. Arguments are checked here and
    # never reach the SQL or the shell as text.
    lcargs=()
    while [ $# -gt 0 ]; do
      case $1 in
        --json|--beta) lcargs+=("$1") ;;
        --max-players) shift; { num "${1:-}" && [ "${#1}" -le 5 ] && [ "$((10#$1))" -ge 1 ]; } || die "launch-check --max-players N"
          lcargs+=(--max-players "$((10#$1))") ;;
        --launch) shift; [[ ${1:-} =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}\ [0-9]{2}:[0-9]{2}$ ]] || die "launch-check --launch \"YYYY-MM-DD HH:MM\""
          lcargs+=(--launch "$1") ;;
        *) die "launch-check [--beta] [--json] [--max-players N] [--launch \"YYYY-MM-DD HH:MM\"]" ;;
      esac
      shift
    done
    lpy="$REPO/server/deploy/launch_check.py"
    [ -r "$lpy" ] || die "no $lpy"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    # shellcheck disable=SC2031 # read in this subshell on purpose (the env file's value)
    lbdir=${BACKUPDIR:-$( . "$ENVFILE" 2>/dev/null; echo "${CHAOS_BACKUP_DIR:-/var/backups/chaos}" )}
    launch_facts() {
      local spec name sql v rc
      # one query per count: a table that is missing fails only its own line
      for spec in "players|SELECT COUNT(*) FROM players" "accounts|SELECT COUNT(*) FROM accounts" \
        "accounts_with_coins|SELECT COUNT(*) FROM chaos_shop_coins WHERE coins > 0" \
        "players_online|SELECT COUNT(*) FROM players_online" "beta_testers|SELECT COUNT(*) FROM chaos_beta_testers"; do
        name=${spec%%|*}
        sql=${spec#*|}
        rc=0
        v=$(mysql_q "$sql" 2>&1) || rc=$?
        if [ "$rc" -eq 0 ] && [[ $v =~ ^[0-9]{1,12}$ ]]; then
          printf 'db\t%s\t%s\n' "$name" "$v"
        else
          case $v in
            *"doesn't exist"*) printf 'db\t%s\tERR:no-table\n' "$name" ;;
            *) printf 'db\t%s\tERR:database\n' "$name" ;;
          esac
        fi
      done
      # the payments decision is pay-status's own: provider names, the mock flag and the kind of Mercado Pago token, never a value
      CHAOS_CTL_NO_SUDO=1 "$SELF" pay-status 2>/dev/null | sed -n -E 's/^(pix_provider|paypal_provider|mock|mp_token)=(.*)$/pay\t\1\t\2/p'
      return 0
    }
    lfacts=$(launch_facts)
    lrc=0
    printf '%s\n' "$lfacts" | python3 -I "$lpy" --server "$SERVER" --env-file "$ENVFILE" --backup-dir "$lbdir" --repo "$REPO" \
      --cron-file "$(setting CHAOS_BETA_CRON /etc/cron.d/chaos-beta-coins)" ${lcargs[@]+"${lcargs[@]}"} || lrc=$?
    exit "$lrc"
    ;;
  gm-logs)
    # staff logs: the base server's command logs (data/logs/<name> commands.log) and the admin panel's audit table
    n=60 who=""
    for a in "$@"; do
      if num "$a"; then n=$(lines_arg "$a")
      elif [ -z "$who" ] && [[ $a =~ ^[A-Za-z][A-Za-z\ \'-]{1,28}$ ]]; then who=$a
      else die "gm-logs [N] [PLAYER]"; fi
    done
    gdir="$SERVER/data/logs"
    echo "@staff"
    { find "$gdir" -maxdepth 1 -type f -name '* commands.log' -printf '%f\n' 2>/dev/null | sed 's/ commands\.log$//'
      mysql_q "SELECT DISTINCT player_name FROM chaos_admin_log WHERE player_name <> '' ORDER BY player_name" 2>/dev/null
    } | grep -E "^[A-Za-z][A-Za-z '-]{1,28}$" | LC_ALL=C sort -u || true
    echo "@files"
    find "$gdir" -maxdepth 1 -type f \( -name '*.log' -o -name '*.txt' \) -printf '%TY-%Tm-%Td %TH:%TM\t%s\t%f\n' 2>/dev/null \
      | sort -r | head -n 40 || true
    if [ -n "$who" ]; then
      f="$gdir/$who commands.log"
      echo "@commands $who"
      if [ -f "$f" ] && [ ! -L "$f" ] && [ "$(dirname "$(readlink -f "$f")")" = "$(readlink -f "$gdir")" ]; then
        tail -n "$n" "$f" | tac
      fi
      where="WHERE player_name = '${who//\'/\'\'}'"
    else
      where=""
    fi
    echo "@panel"
    mysql_q "SELECT FROM_UNIXTIME(created_at, '%Y-%m-%d %H:%i'), player_name, action, target, status, message FROM chaos_admin_log $where ORDER BY id DESC LIMIT $n" \
      2>/dev/null || echo "(the admin panel log could not be read: is the database up?)"
    ;;
  account-create|account-password)
    name=${1:-}
    { [ $# -eq 1 ] && [[ $name =~ ^[A-Za-z0-9]{3,32}$ ]]; } || die "$cmd NAME (3-32 letters or digits; the password on stdin)"
    IFS= read -r -t 30 pass || [ -n "${pass:-}" ] || die "no password on stdin"
    pass=${pass%$'\r'}
    { [ "${#pass}" -ge 6 ] && [ "${#pass}" -le 64 ]; } || die "the password must have 6 to 64 characters"
    if [[ $pass =~ [[:cntrl:]] ]]; then die "the password must be one line of printable characters"; fi
    iters=$(sed -nE 's/^[[:space:]]*passwordHashIterations[[:space:]]*=[[:space:]]*([0-9]{1,7}).*/\1/p' \
      "$SERVER/config.lua" 2>/dev/null | head -n 1)
    { num "${iters:-}" && [ "$iters" -ge 1000 ]; } || iters=120000
    # PBKDF2-SHA256 as the website and the engine write it (server/README.md "Account passwords")
    hash=$(printf '%s' "$pass" | python3 -I -c '
import base64, hashlib, os, sys
pw = sys.stdin.buffer.read(); n = int(sys.argv[1]); salt = os.urandom(16)
key = hashlib.pbkdf2_hmac("sha256", pw, salt, n, 32)
print("pbkdf2-sha256$%d$%s$%s" % (n, base64.b64encode(salt).decode(), base64.b64encode(key).decode()))' "$iters") \
      || die "could not hash the password"
    unset pass
    [[ $hash =~ ^pbkdf2-sha256\$[0-9]+\$[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]+$ ]] || die "bad hash"
    have=$(mysql_q "SELECT COUNT(*) FROM accounts WHERE name = '$name'") \
      || die "database-down: the database did not answer"
    if [ "$cmd" = account-create ]; then
      [ "$have" = 0 ] || die "account-exists: the account $name exists already"
      sql="INSERT INTO accounts (name, password, type, creation) VALUES ('$name', '$hash', 1, UNIX_TIMESTAMP())"
    else
      [ "$have" = 1 ] || die "account-not-found: no account $name"
      sql="UPDATE accounts SET password = '$hash' WHERE name = '$name'"
    fi
    # the hash reaches the database client on stdin, not on its command line
    mysql_q - <<< "$sql;" || die "the database refused the change"
    if [ "$cmd" = account-create ]; then
      echo "account $name created (its character is made in the client or on the website)"
    else
      # made by the Google or Discord login: it has its own password now (oauth_lib.php; no such table before the site)
      mysql_q "UPDATE chaos_account_oauth SET password_set = 1 WHERE account_id = (SELECT id FROM accounts WHERE name = '$name')" \
        >/dev/null 2>&1 || true
      echo "password of $name changed"
    fi
    ;;
  gm-set)
    [ $# -eq 2 ] || die "gm-set NAME GROUP (1 player, 2 tutor, 3 senior tutor, 4 gamemaster, 5 community manager, 6 god)"
    name=$1; grp=$2
    if ! [[ $name =~ ^[A-Za-z][A-Za-z\ \'-]{2,28}$ ]] || [[ $name == *' ' ]] || [[ $name == *'  '* ]]; then
      die "gm-set NAME: a character name (letters, spaces, ' and -, 3 to 29 characters)"
    fi
    [[ $grp =~ ^[1-6]$ ]] || die "gm-set GROUP: 1 to 6"
    q=${name//\'/\'\'}
    pid=$(mysql_q "SELECT id FROM players WHERE name = '$q'") || die "database-down: the database did not answer"
    num "${pid:-}" || die "character-not-found: no character $name"
    on=$(mysql_q "SELECT COUNT(*) FROM players_online WHERE player_id = $pid") || die "database-down: the database did not answer"
    [ "$on" = 0 ] || die "online: $name is logged in; log out first (the server writes the group back when it saves)"
    mysql_q "UPDATE players SET group_id = $grp WHERE id = $pid; UPDATE accounts a JOIN players p ON p.account_id = a.id SET a.type = $grp WHERE p.id = $pid" \
      || die "the database refused the change"
    echo "$name: group $grp, account type $grp (from the next login)"
    ;;
  install-admin)
    full=0
    if [ "${1:-}" = "--full" ]; then full=1; shift; fi
    keysrc=${1:-}
    [ -n "$keysrc" ] || die "install-admin [--full] KEYFILE|-"
    if [ "$keysrc" = "-" ]; then key=$(head -c 2000); else key=$(head -c 2000 "$keysrc"); fi
    [[ $key =~ ^(ssh-rsa|ssh-ed25519|ecdsa-sha2-nistp256)\ [A-Za-z0-9+/=]+(\ [^[:cntrl:]]*)?$ ]] \
      || die "not one ssh public key line"
    [[ $ADMIN =~ ^[a-z][a-z0-9_-]{1,30}$ ]] || die "bad CHAOS_ADMIN_USER"
    id "$ADMIN" >/dev/null 2>&1 \
      || adduser --disabled-password --gecos "Cinders of Chaos admin" "$ADMIN" >/dev/null || die "adduser failed"
    home=$(getent passwd "$ADMIN" | cut -d: -f6)
    install -d -m 0700 -o "$ADMIN" -g "$ADMIN" "$home/.ssh"
    # add the key, keep the others (the phone and the Windows admin app each have one); the same key twice stays once
    ak="$home/.ssh/authorized_keys"
    touch "$ak"
    grep -qxF -- "$key" "$ak" || printf '%s\n' "$key" >> "$ak"
    chown "$ADMIN:$ADMIN" "$home/.ssh/authorized_keys"
    chmod 0600 "$home/.ssh/authorized_keys"
    tmp=$(mktemp)
    if [ "$full" -eq 1 ]; then
      echo "$ADMIN ALL=(ALL) NOPASSWD: ALL" > "$tmp"
    else
      echo "$ADMIN ALL=(root) NOPASSWD: $SELF" > "$tmp"
    fi
    chmod 0440 "$tmp"
    visudo -cf "$tmp" >/dev/null || { rm -f "$tmp"; die "sudoers check failed"; }
    install -m 0440 "$tmp" /etc/sudoers.d/chaos-admin
    rm -f "$tmp"
    echo "user $ADMIN ready ($([ "$full" -eq 1 ] && echo 'full sudo' || echo 'sudo for chaos-ctl.sh only')); key installed"
    ;;
  discord-set|discord-enable|discord-disable|discord-test|discord-status)
    # Discord announcements (docs/LAUNCH.md "Discord announcements"). The webhook URLs live only in $DENV (mode 600,
    # owner www-data). They are read from stdin, never put on a command line, never printed (not even in an error).
    case $cmd in
      discord-set)
        dch=${1:-}
        { [ $# -eq 1 ] && discord_channel_ok "$dch"; } \
          || die "discord-set CHANNEL (one of: $DISCORD_CHANNELS; the webhook URL on stdin, empty removes it)"
        durl=""
        IFS= read -r -t 30 -n 400 durl; drc=$?
        [ "$drc" -le 128 ] || die "no webhook URL on stdin (timed out)"
        durl=${durl%$'\r'}
        # one line only: more text after it is refused, so nothing else can ride along
        dx=""
        if IFS= read -r -t 2 -n 1 dx && [ -n "$dx" ]; then unset durl; die "one line only on stdin; nothing changed"; fi
        durl=${durl#"${durl%%[![:space:]]*}"}
        durl=${durl%"${durl##*[![:space:]]}"}
        if [ -n "$durl" ] && ! [[ $durl =~ $DISCORD_RE ]]; then
          if [[ $durl =~ ^[0-9]{15,22}$ ]]; then
            unset durl
            die "that is a Discord channel ID, not a webhook URL. A bot channel ID goes to discord-bot set DISCORD_BUGS_CHANNEL_ID or DISCORD_PATCH_CHANNEL_ID (app: Bot do Discord > Guardar ajuste); nothing changed"
          fi
          unset durl
          die "that is not a Discord webhook URL (https://discord.com/api/webhooks/ID/TOKEN); nothing changed"
        fi
        discord_prepare_env || die "cannot prepare $DENV"
        # one writer at a time: two quick saves of different channels must not drop each other's line
        exec 9<"$(dirname -- "$(readlink -m -- "$DENV")")" || die "cannot lock $DENV"
        flock -w 10 9 || die "another discord-set is running; try again"
        dkey="CHAOS_DISCORD_WEBHOOK_$(printf '%s' "$dch" | tr '[:lower:]' '[:upper:]')"
        dreal=$(readlink -m -- "$DENV")
        dtmp=$(mktemp "$dreal.XXXXXX") || die "cannot write next to $DENV"
        chmod 0600 "$dtmp"
        { grep -v -- "^$dkey=" "$dreal" 2>/dev/null || true
          if [ -n "$durl" ]; then printf '%s=%s\n' "$dkey" "$durl"; fi; } > "$dtmp" \
          || { rm -f "$dtmp"; die "cannot write $DENV"; }
        chown --reference="$dreal" -- "$dtmp" 2>/dev/null || chown "$DUSER:$DGROUP" -- "$dtmp" 2>/dev/null || true
        mv -f -- "$dtmp" "$dreal" || { rm -f "$dtmp"; die "cannot replace $DENV"; }
        if [ -n "$durl" ]; then
          did=${durl#*/api/webhooks/}; did=${did%%/*}
          unset durl
          echo "discord-set: $dch saved (webhook id ending ${did: -4}); the timer posts within a minute once it is enabled"
        else
          echo "discord-set: $dch removed"
        fi
        ;;
      discord-enable|discord-disable)
        [ $# -eq 0 ] || die "$cmd (no arguments)"
        if [ "$cmd" = discord-disable ]; then
          systemctl disable --now chaos-discord.timer >/dev/null 2>&1 || die "could not disable chaos-discord.timer"
          echo "discord-disable: chaos-discord.timer is off (the webhooks stay saved; the game keeps queueing)"
          exit 0
        fi
        dsite=$(setting CHAOS_SITE_DIR /var/www/chaos)
        [ -f "$dsite/plugins/chaos/discord_worker.php" ] \
          || die "site-not-installed: $dsite/plugins/chaos/discord_worker.php is missing (run site-install first)"
        [ -d "$REPO/server/deploy" ] || die "no repository checkout at $REPO (update-apply first)"
        discord_prepare_env || die "cannot prepare $DENV"
        install -d -m 0755 "$(dirname "$DLOG")" || die "cannot create $(dirname "$DLOG")"
        dchanged=0
        for dsrc in chaos-discord.service chaos-discord.timer; do
          [ -f "$REPO/server/deploy/$dsrc" ] || die "missing $REPO/server/deploy/$dsrc"
          if ! cmp -s "$REPO/server/deploy/$dsrc" "$SYSD/$dsrc"; then
            install -m 0644 "$REPO/server/deploy/$dsrc" "$SYSD/$dsrc" || die "cannot install $dsrc"
            dchanged=1
          fi
        done
        # the logrotate file also rotates discord.log (docs/LAUNCH.md)
        if [ -f "$REPO/server/deploy/chaos.logrotate" ] && ! cmp -s "$REPO/server/deploy/chaos.logrotate" "$DLROT"; then
          install -m 0644 "$REPO/server/deploy/chaos.logrotate" "$DLROT" || die "cannot install $DLROT"
        fi
        [ "$dchanged" -eq 0 ] || systemctl daemon-reload || die "daemon-reload failed"
        systemctl enable --now chaos-discord.timer >/dev/null 2>&1 || die "could not enable chaos-discord.timer"
        dn=$(discord_configured | wc -l)
        echo "discord-enable: chaos-discord.timer is on (units installed: $([ "$dchanged" -eq 1 ] && echo updated || echo already), channels with a webhook: $dn)"
        [ "$dn" -gt 0 ] || echo "note: no webhook saved yet (discord-set CHANNEL); the queue waits until there is one"
        ;;
      discord-test)
        dwant=${1:-all}
        { [ $# -le 1 ] && { [ "$dwant" = all ] || discord_channel_ok "$dwant"; }; } \
          || die "discord-test [CHANNEL|all] (CHANNEL: $DISCORD_CHANNELS)"
        command -v curl >/dev/null 2>&1 || die "curl-not-found: install curl"
        dfail=0; dsent=0
        for dch in $DISCORD_CHANNELS; do
          [ "$dwant" = all ] || [ "$dwant" = "$dch" ] || continue
          durl=$(discord_url "$dch")
          if [ -z "$durl" ]; then
            [ "$dwant" = all ] || { echo "$dch=not-configured"; dfail=1; }
            continue
          fi
          [ "$dsent" -eq 0 ] || sleep 1
          dsent=$((dsent + 1))
          # the URL goes to curl on stdin as a config line: it never shows in ps
          dcode=$(printf 'url = "%s"\n' "$durl" | curl -K - -sS -o /dev/null -w '%{http_code}' --max-time 15 \
            -H 'Content-Type: application/json' \
            -d "{\"content\":\"Cinders of Chaos: teste do webhook $dch\"}" 2>/dev/null) || dcode=${dcode:-000}
          unset durl
          if [ "$dcode" = 204 ]; then echo "$dch=204 ok"; else echo "$dch=${dcode:-000} fail"; dfail=1; fi
        done
        [ "$dsent" -gt 0 ] || { echo "no webhook saved (discord-set CHANNEL)"; exit 1; }
        [ "$dfail" -eq 0 ] || exit 1
        ;;
      discord-status)
        [ $# -eq 0 ] || die "discord-status (no arguments)"
        for dch in $DISCORD_CHANNELS; do
          durl=$(discord_url "$dch")
          if [ -n "$durl" ]; then
            did=${durl#*/api/webhooks/}; did=${did%%/*}
            echo "channel_$dch=yes id_end=${did: -4}"
          else
            echo "channel_$dch=no"
          fi
        done
        unset durl
        doff=$(sed -n 's/^CHAOS_DISCORD_OFF=\([A-Za-z0-9_,]\{0,200\}\)[[:space:]]*$/\1/p' "$DENV" 2>/dev/null | head -n 1)
        echo "off_kinds=$doff"
        dsu=$(sed -n 's/^CHAOS_SITE_URL=\([^ #]*\).*/\1/p' "$DENV" 2>/dev/null | head -n 1)
        echo "site_url=$dsu"
        if [ -e "$DENV" ]; then echo "env_file=$(stat -c '%a %U:%G' "$DENV" 2>/dev/null)"; else echo "env_file=missing"; fi
        if [ -f "$SYSD/chaos-discord.timer" ]; then echo timer_installed=yes; else echo timer_installed=no; fi
        echo "timer_enabled=$(systemctl is-enabled chaos-discord.timer 2>/dev/null || echo disabled)"
        echo "timer_active=$(systemctl is-active chaos-discord.timer 2>/dev/null || echo inactive)"
        echo "@log"
        if [ -r "$DLOG" ]; then tail -n 8 "$DLOG" 2>/dev/null | discord_redact; else echo "(no $DLOG yet)"; fi
        echo "@queue"
        if dq=$(mysql_q "SELECT id, kind, status, attempts, LEFT(error, 120) FROM chaos_discord_queue ORDER BY id DESC LIMIT 10" 2>/dev/null); then
          printf '%s\n' "$dq" | discord_redact
        else
          echo "(the queue could not be read: is the database up?)"
        fi
        ;;
    esac
    ;;
  pay-status|pay-set|pay-test|pay-enable|pay-disable|pay-find|pay-refund)
    # Donations (O413, docs/PAYMENTS.md). The credentials live only in $PENV (mode 640, root:www-data). They come in on
    # stdin (pay-set), are never put on a command line and never printed (status says yes/no, logs are masked).
    case $cmd in
      pay-status)
        [ $# -eq 0 ] || die "pay-status (no arguments)"
        for pk in CHAOS_PAY_PIX_PROVIDER CHAOS_PAY_PAYPAL_PROVIDER; do
          pv=$(pay_get "$pk")
          [[ $pv =~ ^[a-z]{1,20}$ ]] || pv=${pv:+invalid}
          if [ "$pk" = CHAOS_PAY_PIX_PROVIDER ]; then echo "pix_provider=${pv:-off}"; else echo "paypal_provider=${pv:-off}"; fi
        done
        pv=$(pay_get CHAOS_PAYPAL_ENV)
        [ "$pv" = live ] || pv=sandbox
        echo "paypal_env=$pv"
        pv=$(pay_get CHAOS_PAYPAL_CATEGORY)
        [[ $pv =~ ^(DONATION|DIGITAL_GOODS)$ ]] || pv=DONATION
        echo "paypal_category=$pv"
        pv=$(pay_get CHAOS_MP_ACCESS_TOKEN)
        case $pv in APP_USR-*) echo "mp_token=live" ;; TEST-*) echo "mp_token=test" ;; '') echo "mp_token=no" ;; *) echo "mp_token=invalid" ;; esac
        unset pv
        for pk in $PAY_KEYS CHAOS_PAY_PAYER_SALT; do
          if pay_has "$pk"; then echo "set_$pk=yes"; else echo "set_$pk=no"; fi
        done
        if [ -e "$PENV" ]; then
          pmeta=$(stat -L -c '%a %U:%G' "$PENV" 2>/dev/null)
          echo "env_file=$pmeta"
          if [ "$pmeta" = "640 $PUSER:$PGROUP" ]; then echo env_ok=yes; else echo env_ok=no; fi
        else
          echo "env_file=missing"
          echo "env_ok=no"
        fi
        psite=$(pay_site)
        echo "site_url=$psite"
        if [ -n "$psite" ]; then
          echo "webhook_mercadopago=$psite/chaos_pay_webhook.php?psp=mercadopago"
          echo "webhook_paypal=$psite/chaos_pay_webhook.php?psp=paypal"
        else
          echo "webhook_mercadopago="
          echo "webhook_paypal="
        fi
        psd=$(setting CHAOS_SITE_DIR /var/www/chaos)
        if [ -f "$psd/plugins/chaos/pay/worker.php" ]; then echo site_installed=yes; else echo site_installed=no; fi
        if [ -f "$SYSD/$PUNIT.service" ]; then echo worker_installed=yes; else echo worker_installed=no; fi
        echo "worker_enabled=$(systemctl is-enabled "$PUNIT" 2>/dev/null | head -n 1 || true)"
        echo "worker_active=$(systemctl is-active "$PUNIT" 2>/dev/null | head -n 1 || true)"
        if [ "$(pay_get CHAOS_PAY_PIX_PROVIDER)" = mock ] || [ "$(pay_get CHAOS_PAY_PAYPAL_PROVIDER)" = mock ]; then
          echo mock=yes
        else
          echo mock=no
        fi
        echo "@log"
        plog=$(pay_get CHAOS_PAY_LOG)
        if [ -z "$plog" ]; then
          echo "(CHAOS_PAY_LOG is empty: the worker's lines are in its log below, the webhook's in the PHP error log)"
        elif ! [[ $plog =~ ^/var/log/[A-Za-z0-9._/-]{1,200}$ ]] || [[ $plog == *..* ]]; then
          echo "(CHAOS_PAY_LOG is not a file under /var/log: not shown)"
        elif [ -r "$plog" ] && [ ! -L "$plog" ]; then
          tail -n 10 "$plog" 2>/dev/null | pay_redact
        else
          echo "(no $plog yet)"
        fi
        echo "@worker"
        if [ -r "$PWLOG" ]; then tail -n 6 "$PWLOG" 2>/dev/null | pay_redact; else echo "(no $PWLOG yet)"; fi
        ;;
      pay-set)
        pname=${1:-}
        { [ $# -eq 1 ] && [[ " $PAY_KEYS " == *" $pname "* ]]; } \
          || die "pay-set NAME (NAME: $PAY_KEYS; the value on stdin, empty empties it)"
        pval=""
        IFS= read -r -t 30 -n 400 pval; prc=$?
        [ "$prc" -le 128 ] || die "no value on stdin (timed out)"
        pval=${pval%$'\r'}
        # one line only: more text after it is refused, so nothing else can ride along
        px=""
        if IFS= read -r -t 2 -n 1 px && [ -n "$px" ]; then unset pval; die "one line only on stdin; nothing changed"; fi
        pval=${pval#"${pval%%[![:space:]]*}"}
        pval=${pval%"${pval##*[![:space:]]}"}
        if [ -n "$pval" ] && ! pay_value_ok "$pname" "$pval"; then
          unset pval
          die "that value does not look like $pname; nothing changed"
        fi
        pay_prepare_env || die "cannot prepare $PENV"
        # one writer at a time: two quick saves must not drop each other's line
        exec 9<"$(dirname -- "$(readlink -m -- "$PENV")")" || die "cannot lock $PENV"
        flock -w 10 9 || die "another pay-set is running; try again"
        pay_write "$pname" "$pval" || { unset pval; die "cannot write $PENV"; }
        if [ -n "$pval" ]; then echo "pay-set: $pname saved (${#pval} characters)"; else echo "pay-set: $pname emptied"; fi
        unset pval
        # B9 / L8: a provider switch shows or hides the site's Donate menu entry now, not at the next site-install
        case $pname in
          CHAOS_PAY_PIX_PROVIDER|CHAOS_PAY_PAYPAL_PROVIDER)
            psd=$(setting CHAOS_SITE_DIR /var/www/chaos)
            pcli="$psd/plugins/chaos/pay/menu_sync_cli.php"
            if [ ! -f "$pcli" ]; then
              echo "warning: site not installed ($pcli missing): the Donate menu follows at the next site-install" >&2
            elif ! command -v php >/dev/null 2>&1; then
              echo "warning: php-not-found: the Donate menu follows at the next site-install" >&2
            elif pout=$(CHAOS_PAY_ENV="$PENV" php "$pcli" --site "$psd" 2>&1); then
              printf 'pay-set: %s\n' "$pout" | pay_redact
            else
              printf 'warning: the Donate menu could not be updated: %s\n' "$pout" | pay_redact >&2
            fi
            ;;
        esac
        # the worker reads the file only at start; the webhook reads it on each call
        if [ "$(systemctl is-active "$PUNIT" 2>/dev/null | head -n 1)" = active ]; then
          if systemctl restart "$PUNIT"; then echo "$PUNIT was running: restarted with the new setting"
          else echo "warning: restart of $PUNIT failed; use service $PUNIT restart" >&2; fi
        else
          echo "$PUNIT is not running: pay-enable starts it"
        fi
        ;;
      pay-test)
        [ $# -eq 0 ] || die "pay-test (no arguments)"
        command -v curl >/dev/null 2>&1 || die "curl-not-found: install curl"
        [ -r "$PENV" ] || die "no settings file $PENV (pay-set NAME creates it)"
        pfail=0; pdone=0
        pbody=$(mktemp) || die "mktemp failed"
        ptok=$(pay_get CHAOS_MP_ACCESS_TOKEN)
        if [ -n "$ptok" ]; then
          pdone=$((pdone + 1))
          # the token goes to curl on stdin as a config line: it never shows in ps
          pcode=$(printf 'url = "https://api.mercadopago.com/users/me"\nheader = "Authorization: Bearer %s"\n' "$ptok" \
            | curl -K - -sS -o "$pbody" -w '%{http_code}' --max-time 20 2>/dev/null) || pcode=${pcode:-000}
          case $ptok in TEST-*) pkind="test" ;; *) pkind="live" ;; esac
          unset ptok
          psite=$(grep -o '"site_id"[[:space:]]*:[[:space:]]*"[A-Z]\{3\}"' "$pbody" 2>/dev/null | head -n 1 | grep -o '[A-Z]\{3\}"$' | tr -d '"')
          if [ "$pcode" = 200 ]; then echo "pix=200 ok site=${psite:-?} token=$pkind"; else echo "pix=${pcode:-000} fail token=$pkind"; pfail=1; fi
        else
          unset ptok
          echo "pix=not-configured (CHAOS_MP_ACCESS_TOKEN)"
        fi
        pcid=$(pay_get CHAOS_PAYPAL_CLIENT_ID)
        psec=$(pay_get CHAOS_PAYPAL_CLIENT_SECRET)
        ppenv=$(pay_get CHAOS_PAYPAL_ENV)
        [ "$ppenv" = live ] || ppenv=sandbox
        if [ -n "$pcid" ] && [ -n "$psec" ]; then
          pdone=$((pdone + 1))
          if [ "$ppenv" = live ]; then phost=https://api-m.paypal.com; else phost=https://api-m.sandbox.paypal.com; fi
          pcode=$(printf 'url = "%s/v1/oauth2/token"\nuser = "%s:%s"\n' "$phost" "$pcid" "$psec" \
            | curl -K - -sS -o /dev/null -w '%{http_code}' --max-time 20 -H 'Accept: application/json' \
              -d 'grant_type=client_credentials' 2>/dev/null) || pcode=${pcode:-000}
          unset psec
          if [ "$pcode" = 200 ]; then echo "paypal=200 ok env=$ppenv"; else echo "paypal=${pcode:-000} fail env=$ppenv"; pfail=1; fi
        else
          unset psec
          echo "paypal=not-configured (CHAOS_PAYPAL_CLIENT_ID, CHAOS_PAYPAL_CLIENT_SECRET)"
        fi
        rm -f "$pbody"
        # the webhook page of each method that is on: an unsigned call must come back 401 (there, and refusing it)
        psite=$(pay_site)
        for pm in pix paypal; do
          if [ "$pm" = pix ]; then ppsp=mercadopago; pon=$(pay_get CHAOS_PAY_PIX_PROVIDER)
          else ppsp=paypal; pon=$(pay_get CHAOS_PAY_PAYPAL_PROVIDER); fi
          if [ "$pon" != "$ppsp" ]; then echo "webhook_$pm=skipped (provider off)"; continue; fi
          if [ -z "$psite" ]; then echo "webhook_$pm=no-site-url fail"; pfail=1; continue; fi
          pdone=$((pdone + 1))
          pcode=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 20 -H 'Content-Type: application/json' -d '{}' \
            "$psite/chaos_pay_webhook.php?psp=$ppsp" 2>/dev/null) || pcode=${pcode:-000}
          case $pcode in
            401) echo "webhook_$pm=401 ok" ;;
            503) echo "webhook_$pm=503 fail (secret or webhook id missing)"; pfail=1 ;;
            404) echo "webhook_$pm=404 fail (page missing, or the site sees the provider off)"; pfail=1 ;;
            *) echo "webhook_$pm=${pcode:-000} fail"; pfail=1 ;;
          esac
        done
        [ "$pdone" -gt 0 ] || { echo "nothing to test: no credentials saved (pay-set NAME)"; exit 1; }
        [ "$pfail" -eq 0 ] || exit 1
        ;;
      pay-enable|pay-disable)
        [ $# -eq 0 ] || die "$cmd (no arguments)"
        if [ "$cmd" = pay-disable ]; then
          systemctl disable --now "$PUNIT" >/dev/null 2>&1 || die "could not disable $PUNIT"
          echo "pay-disable: $PUNIT is off (the settings stay; new donations wait for their charge until it is on again)"
          exit 0
        fi
        psd=$(setting CHAOS_SITE_DIR /var/www/chaos)
        [ -f "$psd/plugins/chaos/pay/worker.php" ] \
          || die "site-not-installed: $psd/plugins/chaos/pay/worker.php is missing (run site-install first)"
        [ -f "$REPO/server/deploy/$PUNIT.service" ] || die "no $REPO/server/deploy/$PUNIT.service (update-apply first)"
        pay_prepare_env || die "cannot prepare $PENV"
        install -d -m 0755 "$(dirname "$PWLOG")" || die "cannot create $(dirname "$PWLOG")"
        ptmp=$(mktemp) || die "mktemp failed"
        pay_unit_text > "$ptmp" || { rm -f "$ptmp"; die "cannot build the unit"; }
        pchanged=0
        if ! cmp -s "$ptmp" "$SYSD/$PUNIT.service"; then
          install -m 0644 "$ptmp" "$SYSD/$PUNIT.service" || { rm -f "$ptmp"; die "cannot install $PUNIT.service"; }
          pchanged=1
        fi
        rm -f "$ptmp"
        # the logrotate file also rotates payworker.log (docs/LAUNCH.md)
        if [ -f "$REPO/server/deploy/chaos.logrotate" ] && ! cmp -s "$REPO/server/deploy/chaos.logrotate" "$DLROT"; then
          install -m 0644 "$REPO/server/deploy/chaos.logrotate" "$DLROT" || die "cannot install $DLROT"
        fi
        [ "$pchanged" -eq 0 ] || systemctl daemon-reload || die "daemon-reload failed"
        systemctl enable --now "$PUNIT" >/dev/null 2>&1 || die "could not enable $PUNIT"
        if [ "$pchanged" -eq 1 ]; then systemctl restart "$PUNIT" >/dev/null 2>&1 || die "could not restart $PUNIT"; fi
        pon=""
        [ "$(pay_get CHAOS_PAY_PIX_PROVIDER)" = mercadopago ] && pon="pix"
        [ "$(pay_get CHAOS_PAY_PAYPAL_PROVIDER)" = paypal ] && pon="${pon:+$pon }paypal"
        echo "pay-enable: $PUNIT is on (unit installed: $([ "$pchanged" -eq 1 ] && echo updated || echo already), methods on: ${pon:-none})"
        [ -n "$pon" ] || echo "note: no method on yet (pay-set CHAOS_PAY_PIX_PROVIDER mercadopago, CHAOS_PAY_PAYPAL_PROVIDER paypal)"
        ;;
      pay-find|pay-refund)
        # O918: the site's refund_cli.php does the work (the provider classes, the database, Refund.php). The keys stay in
        # $PENV, which the PHP reads itself (CHAOS_PAY_ENV); nothing secret is on a command line or in the output
        psd=$(setting CHAOS_SITE_DIR /var/www/chaos)
        pcli="$psd/plugins/chaos/pay/refund_cli.php"
        [ -f "$pcli" ] || die "site-not-installed: $pcli is missing (Reinstalar o site: site-install)"
        command -v php >/dev/null 2>&1 || die "php-not-found: install php-cli"
        if [ "$cmd" = pay-find ]; then
          [ $# -le 1 ] || die "pay-find [QUERY] (QUERY on stdin when not given; a name with spaces in quotes)"
          if [ $# -eq 1 ]; then
            pq=$1
          else
            pq=""
            IFS= read -r -t 30 -n 100 pq
            pq=${pq%$'\r'}
          fi
          pq=${pq#"${pq%%[![:space:]]*}"}
          pq=${pq%"${pq##*[![:space:]]}"}
          [[ $pq =~ ^[A-Za-z0-9][A-Za-z0-9\ ._-]{0,63}$ ]] \
            || die "pay-find: QUERY is an order id, an account number, a character name or a provider payment id (letters, digits, space . _ -)"
          pargs=(--find "$pq")
        else
          pord=""; pcents=""; pyes=0; palready=""
          while [ $# -gt 0 ]; do
            case $1 in
              --yes) pyes=1 ;;
              --already)
                [[ ${2:-} =~ ^[0-9]{1,9}$ ]] || die "pay-refund: --already CENTS (what was refunded before, refunded_cents of pay-find; 0 for nothing)"
                palready=$2
                shift ;;
              *)
                if [ -z "$pord" ]; then pord=$1
                elif [ -z "$pcents" ]; then pcents=$1
                else die "pay-refund ORDER_ID [AMOUNT_CENTS] [--already CENTS] --yes"; fi ;;
            esac
            shift
          done
          [[ $pord =~ ^[1-9][0-9]{0,9}$ ]] || die "pay-refund ORDER_ID [AMOUNT_CENTS] [--already CENTS] --yes (ORDER_ID: the order number of pay-find)"
          [ -z "$pcents" ] || [[ $pcents =~ ^[1-9][0-9]{0,8}$ ]] \
            || die "pay-refund: AMOUNT_CENTS is a whole number of cents above 0 (R\$ 9,90 = 990); empty refunds all that is left"
          [ "$pyes" -eq 1 ] || die "pay-refund gives money back: add --yes (the app asks first)"
          # a site from before --already pays a repeated part twice
          if [ -n "$pcents$palready" ] && ! grep -q "'already:'" "$pcli"; then
            die "site-outdated: o site instalado não confere o que já foi devolvido. Nada foi devolvido. Atualize o site (Reinstalar o site: site-install) e tente de novo"
          fi
          pargs=(--refund "$pord")
          [ -z "$pcents" ] || pargs+=(--cents "$pcents")
          [ -z "$palready" ] || pargs+=(--already "$palready")
          pargs+=(--yes)
        fi
        # a private temp folder: the PayPal token cache of a root run never lands in the shared /tmp of the web server
        ptmpd=$(mktemp -d) || die "mktemp failed"
        pout=$(CHAOS_PAY_ENV="$PENV" TMPDIR="$ptmpd" php "$pcli" --site "$psd" "${pargs[@]}" 2>&1); prc=$?
        rm -rf "$ptmpd"
        printf '%s\n' "$pout" | pay_redact
        exit "$prc"
        ;;
    esac
    ;;
  oauth-status|oauth-set|oauth-test)
    # Login with Google or Discord (O903). The client ids and secrets live only in $OENV (mode 640, root:www-data); they
    # come in on stdin (oauth-set), are never put on a command line and never printed (status says yes/no).
    case $cmd in
      oauth-status)
        [ $# -eq 0 ] || die "oauth-status (no arguments)"
        for op in google discord; do
          OP=${op^^}
          oid=$(oauth_get "CHAOS_OAUTH_${OP}_CLIENT_ID")
          osec=$(oauth_get "CHAOS_OAUTH_${OP}_CLIENT_SECRET")
          if oauth_value_ok "CHAOS_OAUTH_${OP}_CLIENT_ID" "$oid" && oauth_value_ok "CHAOS_OAUTH_${OP}_CLIENT_SECRET" "$osec"; then
            echo "$op=on"
          else
            echo "$op=off"
          fi
          if [ -n "$oid" ]; then echo "set_${op}_id=yes"; else echo "set_${op}_id=no"; fi
          if [ -n "$osec" ]; then echo "set_${op}_secret=yes"; else echo "set_${op}_secret=no"; fi
          unset oid osec
        done
        osite=$(oauth_site)
        echo "site_url=$osite"
        if [[ $osite == https://* ]]; then
          echo "redirect_uri=$osite/chaos_oauth.php"
          echo "google_origin=$(printf '%s' "$osite" | sed -E 's#^(https://[^/]+).*#\1#')"
        else
          echo "redirect_uri="
          echo "google_origin="
          echo "note=the site address must be https (oauth-set site, or CHAOS_SITE_URL of the site settings)"
        fi
        if [ -e "$OENV" ]; then
          ometa=$(stat -L -c '%a %U:%G' "$OENV" 2>/dev/null)
          echo "env_file=$ometa"
          if [ "$ometa" = "640 $OUSER:$OGROUP" ]; then echo env_ok=yes; else echo env_ok=no; fi
        else
          echo "env_file=missing"
          echo "env_ok=no"
        fi
        osd=$(setting CHAOS_SITE_DIR /var/www/chaos)
        if [ -f "$osd/chaos_oauth.php" ] && [ -f "$osd/plugins/chaos/oauth_lib.php" ]; then echo site_installed=yes; else echo site_installed=no; fi
        ;;
      oauth-set)
        oprov=${1:-}
        { [ $# -eq 1 ] && [[ $oprov =~ ^(google|discord|site)$ ]]; } \
          || die "oauth-set PROVIDER (google | discord: \"ID SECRET\" or two lines on stdin; site: the https address; empty empties)"
        oa=""
        IFS= read -r -t 30 -n 400 oa; orc=$?
        [ "$orc" -le 128 ] || die "no value on stdin (timed out)"
        oa=${oa%$'\r'}
        oa=${oa#"${oa%%[![:space:]]*}"}
        oa=${oa%"${oa##*[![:space:]]}"}
        ob=""
        if [ "$oprov" != site ] && [ -n "$oa" ] && [[ $oa != *[[:space:]]* ]]; then
          # the secret on a second line
          IFS= read -r -t 5 -n 400 ob || true
          ob=${ob%$'\r'}
          ob=${ob#"${ob%%[![:space:]]*}"}
          ob=${ob%"${ob##*[![:space:]]}"}
        elif [[ $oa == *[[:space:]]* ]]; then
          read -r oa ob ox <<< "$oa"
          [ -z "${ox:-}" ] || { unset oa ob ox; die "two values only (ID SECRET); nothing changed"; }
        fi
        # nothing more: no third line can ride along
        ox=""
        if IFS= read -r -t 1 -n 1 ox && [ -n "$ox" ]; then unset oa ob; die "too many lines on stdin; nothing changed"; fi
        if [ "$oprov" = site ]; then
          if [ -n "$oa" ] && ! oauth_value_ok CHAOS_OAUTH_SITE_URL "$oa"; then die "that is not an https site address; nothing changed"; fi
          oauth_prepare_env || die "cannot prepare $OENV"
          exec 9<"$(dirname -- "$(readlink -m -- "$OENV")")" || die "cannot lock $OENV"
          flock -w 10 9 || die "another oauth-set is running; try again"
          oauth_write CHAOS_OAUTH_SITE_URL "${oa%/}" || die "cannot write $OENV"
          if [ -n "$oa" ]; then echo "oauth-set: site address saved"; else echo "oauth-set: site address emptied (CHAOS_SITE_URL is used)"; fi
          exit 0
        fi
        OP=${oprov^^}
        if [ -n "$oa" ]; then
          if ! oauth_value_ok "CHAOS_OAUTH_${OP}_CLIENT_ID" "$oa"; then unset oa ob; die "that client id does not look like a $oprov client id; nothing changed"; fi
          if ! oauth_value_ok "CHAOS_OAUTH_${OP}_CLIENT_SECRET" "$ob"; then unset oa ob; die "that client secret does not look like a $oprov client secret; nothing changed"; fi
        fi
        oauth_prepare_env || die "cannot prepare $OENV"
        exec 9<"$(dirname -- "$(readlink -m -- "$OENV")")" || die "cannot lock $OENV"
        flock -w 10 9 || die "another oauth-set is running; try again"
        oauth_write "CHAOS_OAUTH_${OP}_CLIENT_ID" "$oa" || { unset oa ob; die "cannot write $OENV"; }
        oauth_write "CHAOS_OAUTH_${OP}_CLIENT_SECRET" "$ob" || { unset oa ob; die "cannot write $OENV"; }
        if [ -n "$oa" ]; then
          echo "oauth-set: $oprov saved (id ${#oa} characters, secret ${#ob} characters); the site reads it on the next request"
        else
          echo "oauth-set: $oprov emptied (its button is hidden now)"
        fi
        unset oa ob
        ;;
      oauth-test)
        [ $# -eq 0 ] || die "oauth-test (no arguments)"
        command -v curl >/dev/null 2>&1 || die "curl-not-found: install curl"
        [ -r "$OENV" ] || die "no settings file $OENV (oauth-set PROVIDER creates it)"
        osite=$(oauth_site)
        [[ $osite == https://* ]] || die "no https site address (oauth-set site, or CHAOS_SITE_URL of the site settings)"
        ofail=0; odone=0; oon=""
        obody=$(mktemp) || die "mktemp failed"
        for op in google discord; do
          OP=${op^^}
          oid=$(oauth_get "CHAOS_OAUTH_${OP}_CLIENT_ID")
          osec=$(oauth_get "CHAOS_OAUTH_${OP}_CLIENT_SECRET")
          if ! oauth_value_ok "CHAOS_OAUTH_${OP}_CLIENT_ID" "$oid" || ! oauth_value_ok "CHAOS_OAUTH_${OP}_CLIENT_SECRET" "$osec"; then
            unset osec
            echo "$op=not-configured"
            continue
          fi
          odone=$((odone + 1))
          oon="${oon:+$oon,}$op"
          if [ "$op" = google ]; then ourl=https://oauth2.googleapis.com/token; else ourl=https://discord.com/api/oauth2/token; fi
          # a made-up code: the provider answers invalid_grant when it knows the client and its secret, invalid_client
          # when not. The secret goes to curl on stdin (a config file), never on a command line
          : > "$obody"
          ocode=$(printf 'url = "%s"\ndata = "grant_type=authorization_code&code=chaos-ctl-test"\ndata-urlencode = "redirect_uri=%s/chaos_oauth.php"\ndata = "client_id=%s"\ndata = "client_secret=%s"\n' \
              "$ourl" "$osite" "$oid" "$osec" \
            | curl -K - -sS -o "$obody" -w '%{http_code}' --max-time 20 -H 'Accept: application/json' 2>/dev/null) || ocode=${ocode:-000}
          unset osec
          if grep -q 'invalid_grant' "$obody" 2>/dev/null; then
            echo "$op=$ocode ok (the id and the secret are known)"
          elif grep -q 'invalid_client\|unauthorized_client' "$obody" 2>/dev/null; then
            echo "$op=$ocode fail invalid_client (wrong id or secret)"; ofail=1
          else
            echo "$op=${ocode:-000} fail"; ofail=1
          fi
        done
        rm -f "$obody"
        [ "$odone" -gt 0 ] || { echo "nothing to test: no keys saved (oauth-set google | discord)"; exit 1; }
        ores=$(curl -sS --max-time 20 "$osite/chaos_oauth.php?a=providers" 2>/dev/null) || ores=""
        olist=$(printf '%s' "$ores" | grep -o '"key":"[a-z]*"' | sed 's/"key":"\([a-z]*\)"/\1/' | paste -sd, -)
        if [ -n "$ores" ] && [ "$olist" = "$oon" ]; then
          echo "site=ok providers=$olist"
        else
          echo "site=fail providers=${olist:-none} (expected $oon: is the site updated, and can the web server read $OENV?)"; ofail=1
        fi
        [ "$ofail" -eq 0 ] || exit 1
        ;;
    esac
    ;;
  help-ai)
    # Ember, the AI of the Help channel. The key lives only in $HAENV (mode 600, root): it comes in on stdin or is copied
    # from the Discord bot's settings, is never put on a command line and never printed.
    sub=${1:-status}
    [ $# -eq 0 ] || shift
    case $sub in
      status)
        [ $# -eq 0 ] || die "help-ai status (no arguments)"
        if helpai_kit_key; then echo "runs=kit"; elif [ -f "$SYSD/$HAUNIT.service" ]; then echo "runs=unit"; else echo "runs=no"; fi
        if helpai_has_key || helpai_kit_key; then echo key_set=yes; else echo key_set=no; fi
        if bot_has ANTHROPIC_API_KEY; then echo bot_key=yes; else echo bot_key=no; fi
        echo "unit_enabled=$(systemctl is-enabled "$HAUNIT" 2>/dev/null | head -n 1 || true)"
        echo "unit_active=$(systemctl is-active "$HAUNIT" 2>/dev/null | head -n 1 || true)"
        hat=$(helpai_json helpai.alive t); hast=$(helpai_json helpai.alive state)
        if [[ $hat =~ ^[0-9]{1,12}$ ]] && [ $(($(date +%s) - hat)) -le 30 ]; then echo "state=${hast:-silent}"; else echo "state=silent"; fi
        echo "month=$(helpai_json helpai.usage.json month)"
        echo "questions=$(helpai_json helpai.usage.json questions)"
        echo "usd=$(helpai_json helpai.usage.json usd)"
        echo "@log"
        if [ -r "$HALOG" ]; then tail -n 8 "$HALOG" | bot_redact; else echo "(no $HALOG yet)"; fi
        ;;
      on)
        [ $# -eq 0 ] || die "help-ai on (no arguments)"
        helpai_kit_key && die "kit-key: $ENVFILE has CHAOS_ANTHROPIC_API_KEY, so start-server.sh runs Ember already; take that line out and restart the server to use this command"
        [ -d "$SERVER" ] || die "no server folder $SERVER"
        hareq="$REPO/server/deploy/discord_bot/requirements.txt"
        { [ -f "$REPO/server/deploy/$HAUNIT.service" ] && [ -f "$hareq" ]; } || die "no $HAUNIT.service or requirements.txt in $REPO (update the repository checkout first: update-apply)"
        # the kit has its copy beside the server, brought up to date by every server update
        hatools="$SERVER/tools"
        [ -f "$hatools/helpai.py" ] || hatools="$REPO/server/tools"
        [ -f "$hatools/helpai.py" ] || die "no helpai.py in $SERVER/tools or $REPO/server/tools"
        for hp in "$SERVER" "$HAVENV" "$HAENV" "$HALOG" "$hatools"; do
          [[ $hp =~ ^/[A-Za-z0-9._/@+-]+$ ]] || die "a path with unusual characters: $hp"
        done
        if ! helpai_has_key; then
          hakey=$(sed -n 's/^ANTHROPIC_API_KEY=\([^[:space:]]*\)[[:space:]]*$/\1/p' "$BOTENV" 2>/dev/null | tail -n 1)
          if [ -z "$hakey" ] || ! bot_value_ok ANTHROPIC_API_KEY "$hakey"; then
            unset hakey
            die "no-key: no Anthropic API key here nor in the Discord bot's settings. Save one with help-ai set-key"
          fi
          helpai_write_key "$hakey" || { unset hakey; die "cannot write $HAENV"; }
          unset hakey
          echo "key: copied from the Discord bot's settings"
        else
          echo "key: already saved"
        fi
        hauser=$(systemctl show "$UNIT" -p User --value 2>/dev/null | head -n 1)
        [ -n "$hauser" ] || hauser=$(stat -c %U "$SERVER" 2>/dev/null)
        { [[ $hauser =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] && id "$hauser" >/dev/null 2>&1; } || die "no user for Ember (the owner of $SERVER)"
        hagroup=$(id -gn "$hauser") || die "no group for $hauser"
        command -v "$BOTPY" >/dev/null 2>&1 || die "python3-not-found"
        # the SDK at the versions pinned for the Discord bot; made again when they change
        if [ ! -x "$HAVENV/bin/python3" ] || ! cmp -s "$hareq" "$HAVENV/requirements.installed"; then
          if ! "$BOTPY" -c 'import venv, ensurepip' >/dev/null 2>&1; then
            if command -v apt-get >/dev/null 2>&1; then
              echo "installing python3-venv (apt-get)"
              DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-venv >/dev/null 2>&1 || true
            fi
            "$BOTPY" -c 'import venv, ensurepip' >/dev/null 2>&1 || die "python3-venv-missing: apt-get install python3-venv"
          fi
          "$BOTPY" -m venv "$HAVENV" || die "could not create the virtualenv in $HAVENV"
          "$HAVENV/bin/pip" install --disable-pip-version-check --quiet -c "$hareq" anthropic || die "pip install failed (is the VPS online?)"
          install -m 0644 "$hareq" "$HAVENV/requirements.installed" || die "cannot record the requirements"
          echo "library: installed"
        else
          echo "library: already installed"
        fi
        install -d -m 0755 "$(dirname "$HALOG")" || die "cannot create the log folder"
        hatmp=$(mktemp) || die "mktemp failed"
        helpai_unit_text "$hauser" "$hagroup" "$hatools" > "$hatmp" || { rm -f "$hatmp"; die "cannot build the unit"; }
        if ! cmp -s "$hatmp" "$SYSD/$HAUNIT.service"; then
          install -m 0644 "$hatmp" "$SYSD/$HAUNIT.service" || { rm -f "$hatmp"; die "cannot install the unit"; }
          systemctl daemon-reload || { rm -f "$hatmp"; die "daemon-reload failed"; }
          echo "unit: installed (user $hauser)"
        else
          echo "unit: already installed"
        fi
        rm -f "$hatmp"
        systemctl reenable "$HAUNIT" >/dev/null 2>&1 || die "could not enable $HAUNIT"
        systemctl restart "$HAUNIT" || die "Ember did not start (help-ai logs)"
        sleep "${CHAOS_HELPAI_WAIT:-4}"
        if [ "$(systemctl is-active "$HAUNIT" 2>/dev/null | head -n 1)" != active ]; then
          echo "@log"
          tail -n 8 "$HALOG" 2>/dev/null | bot_redact
          die "Ember stopped right after the start (the log above says why)"
        fi
        echo "help-ai on: ok. Ask in the Help channel to test, for example: ?como faço a ascensão"
        ;;
      off)
        [ $# -eq 0 ] || die "help-ai off (no arguments)"
        helpai_kit_key && die "kit-key: start-server.sh runs Ember with the key in $ENVFILE; put CHAOS_HELPAI=0 there and restart the server"
        [ -f "$SYSD/$HAUNIT.service" ] || { echo "help-ai off: it was not installed"; exit 0; }
        systemctl disable --now "$HAUNIT" >/dev/null 2>&1 || die "could not stop $HAUNIT"
        echo "help-ai off: ok (the Help channel works without the AI; the key stays saved)"
        ;;
      set-key)
        [ $# -eq 0 ] || die "help-ai set-key (the key on stdin, empty removes it)"
        haval=""
        IFS= read -r -t 30 -n 400 haval; harc=$?
        [ "$harc" -le 128 ] || die "no value on stdin (timed out)"
        haval=${haval%$'\r'}
        hax=""
        if IFS= read -r -t 2 -n 1 hax && [ -n "$hax" ]; then unset haval; die "one line only on stdin; nothing changed"; fi
        haval=${haval#"${haval%%[![:space:]]*}"}
        haval=${haval%"${haval##*[![:space:]]}"}
        if [ -n "$haval" ] && ! bot_value_ok ANTHROPIC_API_KEY "$haval"; then
          unset haval
          die "that value does not look like an Anthropic API key (sk-ant-...); nothing changed"
        fi
        if [ -z "$haval" ]; then haword=removed; else haword=saved; fi
        helpai_write_key "$haval" || { unset haval; die "cannot write $HAENV"; }
        unset haval
        echo "key: $haword"
        if [ "$(systemctl is-active "$HAUNIT" 2>/dev/null | head -n 1)" = active ]; then
          systemctl restart "$HAUNIT" || die "restart failed"
          echo "Ember was running: restarted"
        fi
        ;;
      logs)
        [ $# -le 1 ] || die "help-ai logs [N]"
        n=$(lines_arg "${1:-60}") || exit 1
        if [ -r "$HALOG" ]; then tail -n "$n" "$HALOG" | bot_redact; else echo "(no $HALOG yet)"; fi
        ;;
      *) die "help-ai status | on | off | set-key (stdin) | logs [N]" ;;
    esac
    ;;
  discord-bot)
    # the Discord bot for bug reports and patch notes. Secrets live only in $BOTENV (mode 600, root); they come in on
    # stdin (set), are never put on a command line and never printed (status shows yes/no, logs mask tokens and keys).
    sub=${1:-status}
    [ $# -eq 0 ] || shift
    case $sub in
      status)
        [ $# -eq 0 ] || die "discord-bot status (no arguments)"
        if [ -x "$BOTDIR/venv/bin/python3" ] && [ -f "$BOTDIR/app/bot.py" ]; then echo installed=yes; else echo installed=no; fi
        if id "$BOTUSER" >/dev/null 2>&1; then echo "user=$BOTUSER"; else echo "user=missing"; fi
        if [ -f "$SYSD/$BOTUNIT.service" ]; then echo unit_installed=yes; else echo unit_installed=no; fi
        echo "unit_enabled=$(systemctl is-enabled "$BOTUNIT" 2>/dev/null | head -n 1 || true)"
        echo "unit_active=$(systemctl is-active "$BOTUNIT" 2>/dev/null | head -n 1 || true)"
        echo "since=$(TZ=UTC systemctl show "$BOTUNIT" -p ActiveEnterTimestamp --value 2>/dev/null | head -n 1)"
        if [ -e "$BOTENV" ]; then echo "env_file=$(stat -c '%a %U:%G' "$BOTENV" 2>/dev/null)"; else echo "env_file=missing"; fi
        for bk in $BOT_KEYS; do
          if bot_has "$bk"; then echo "set_$bk=yes"; else echo "set_$bk=no"; fi
        done
        bmodel=$(sed -n 's/^DISCORD_BOT_MODEL=\([A-Za-z0-9._-]\{3,60\}\)[[:space:]]*$/\1/p' "$BOTENV" 2>/dev/null | head -n 1)
        echo "model=${bmodel:-claude-sonnet-5-5}"
        echo "data_dir=$BOTDATA"
        if [ -f "$BOTDATA/bugs.sqlite3" ]; then echo "db_bytes=$(stat -c %s "$BOTDATA/bugs.sqlite3" 2>/dev/null)"; else echo "db_bytes=0"; fi
        bauto=$(sed -n 's/^DISCORD_BOT_PATCH_AUTO=\(preview\|publish\|off\)[[:space:]]*$/\1/p' "$BOTENV" 2>/dev/null | head -n 1)
        echo "patch_auto=${bauto:-publish}"
        bsite=$(sed -n 's#^DISCORD_BOT_SITE_URL=\(https://[A-Za-z0-9._~/:-]\{1,200\}\)[[:space:]]*$#\1#p' "$BOTENV" 2>/dev/null | head -n 1)
        echo "site_url=$bsite"
        echo "sync_timer=$(systemctl is-active "$BOTSYNC.timer" 2>/dev/null | head -n 1 || true)"
        if [ -f "$BOTDATA/changes.json" ]; then echo "changes_file=$(date -u -r "$BOTDATA/changes.json" '+%F %H:%M UTC' 2>/dev/null)"; else echo "changes_file=missing"; fi
        echo "@log"
        if [ -r "$BOTLOG" ]; then tail -n 8 "$BOTLOG" 2>/dev/null | bot_redact; else echo "(no $BOTLOG yet)"; fi
        ;;
      install)
        [ $# -eq 0 ] || die "discord-bot install (no arguments)"
        bsrc="$REPO/server/deploy/discord_bot"
        for bf in bot.py bot_core.py suggest_core.py announce_core.py announcements.json claude_client.py changes_export.py requirements.txt .env.example; do
          [ -f "$bsrc/$bf" ] || die "no $bsrc/$bf (update the repository checkout first: update-apply)"
        done
        bcards=()  # the pictures of the scheduled posts (O1202)
        for bf in "$bsrc"/cards/*.jpg "$bsrc"/cards/*.png; do
          if [ -f "$bf" ]; then bcards+=("cards/${bf##*/}"); fi
        done
        [ "${#bcards[@]}" -gt 0 ] || die "no $bsrc/cards (update the repository checkout first: update-apply)"
        [ -f "$REPO/server/deploy/$BOTUNIT.service" ] || die "no $REPO/server/deploy/$BOTUNIT.service"
        [[ $BOTUSER =~ ^[a-z][a-z0-9_-]{1,30}$ ]] || die "bad CHAOS_BOT_USER"
        command -v "$BOTPY" >/dev/null 2>&1 || die "python3-not-found"
        if ! "$BOTPY" -c 'import venv, ensurepip' >/dev/null 2>&1; then
          # owner 2026-10-30: the admin app's install stopped here; the package is put in once, as for the server's own
          if command -v apt-get >/dev/null 2>&1; then
            echo "installing python3-venv (apt-get)"
            DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-venv >/dev/null 2>&1 \
              || DEBIAN_FRONTEND=noninteractive apt-get install -y -q "python3.$("$BOTPY" -c 'import sys; print(sys.version_info[1])' 2>/dev/null)-venv" >/dev/null 2>&1 \
              || true
          fi
          "$BOTPY" -c 'import venv, ensurepip' >/dev/null 2>&1 || die "python3-venv-missing: apt-get install python3-venv"
        fi
        if ! id "$BOTUSER" >/dev/null 2>&1; then
          adduser --system --group --no-create-home --home "$BOTDATA" --shell /usr/sbin/nologin "$BOTUSER" >/dev/null \
            || die "adduser $BOTUSER failed"
        fi
        BOTGROUP=$(id -gn "$BOTUSER") || die "no group for $BOTUSER"
        install -d -m 0755 "$BOTDIR" "$BOTDIR/app" || die "cannot create $BOTDIR"
        install -d -m 0750 -o "$BOTUSER" -g "$BOTGROUP" "$BOTDATA" || die "cannot create $BOTDATA"
        install -d -m 0755 "$(dirname "$BOTLOG")" "$(dirname "$BOTENV")" || die "cannot create the log or settings folder"
        bchanged=0
        install -d -m 0755 "$BOTDIR/app/cards" || die "cannot create $BOTDIR/app/cards"
        for bf in bot.py bot_core.py suggest_core.py announce_core.py announcements.json claude_client.py changes_export.py "${bcards[@]}"; do
          if ! cmp -s "$bsrc/$bf" "$BOTDIR/app/$bf"; then
            install -m 0644 "$bsrc/$bf" "$BOTDIR/app/$bf" || die "cannot install $bf"
            bchanged=1
          fi
        done
        # the venv and the pinned requirements: made again only when the requirements changed (or the venv is gone)
        if [ ! -x "$BOTDIR/venv/bin/pip" ] || ! cmp -s "$bsrc/requirements.txt" "$BOTDIR/requirements.installed"; then
          rm -f "$BOTDIR/requirements.installed"
          "$BOTPY" -m venv "$BOTDIR/venv" || die "could not create the virtualenv in $BOTDIR/venv"
          "$BOTDIR/venv/bin/pip" install --disable-pip-version-check --quiet -r "$bsrc/requirements.txt" \
            || die "pip install failed (is the VPS online?)"
          install -m 0644 "$bsrc/requirements.txt" "$BOTDIR/requirements.installed" || die "cannot record the requirements"
          bchanged=1
          echo "requirements: installed"
        else
          echo "requirements: already installed"
        fi
        if [ ! -e "$BOTENV" ]; then
          install -m 600 /dev/null "$BOTENV" || die "cannot create $BOTENV"
          cat "$bsrc/.env.example" > "$BOTENV" || die "cannot write $BOTENV"
          echo "settings file: created $BOTENV (mode 600)"
        fi
        chmod 0600 "$BOTENV"
        # O951: the patch notes post links the site's news page and shows its logo; the address comes from the site
        # settings once (CHAOS_SITE_URL of CHAOS_SITE_ENV, https, not the example placeholder); discord-bot set changes it
        if ! bot_has DISCORD_BOT_SITE_URL; then
          bsite=$(sed -n 's/^CHAOS_SITE_URL=\([^ #]*\).*/\1/p' "$(setting CHAOS_SITE_ENV /etc/chaos/site.env)" 2>/dev/null | tail -n 1)
          bsite=${bsite%$'\r'}
          bsite=${bsite%/}
          if [ -n "$bsite" ] && [[ $bsite != *example.org* ]] && bot_value_ok DISCORD_BOT_SITE_URL "$bsite"; then
            breal=$(readlink -m -- "$BOTENV")
            if ! { { grep -v -- '^DISCORD_BOT_SITE_URL=' "$breal" || true; printf 'DISCORD_BOT_SITE_URL=%s\n' "$bsite"; } > "$breal.new" \
                   && chmod 0600 "$breal.new" && mv -f -- "$breal.new" "$breal"; }; then
              die "cannot write $BOTENV"
            fi
            bchanged=1
            echo "site link: $bsite (from the site settings; the patch notes post links its news page)"
          fi
        fi
        btmp=$(mktemp) || die "mktemp failed"
        bot_unit_text > "$btmp" || { rm -f "$btmp"; die "cannot build the unit"; }
        if ! cmp -s "$btmp" "$SYSD/$BOTUNIT.service"; then
          install -m 0644 "$btmp" "$SYSD/$BOTUNIT.service" || { rm -f "$btmp"; die "cannot install the unit"; }
          systemctl daemon-reload || die "daemon-reload failed"
          echo "unit: installed"
        else
          echo "unit: already installed"
        fi
        rm -f "$btmp"
        if [ -f "$REPO/server/deploy/chaos.logrotate" ] && ! cmp -s "$REPO/server/deploy/chaos.logrotate" "$DLROT"; then
          install -m 0644 "$REPO/server/deploy/chaos.logrotate" "$DLROT" || die "cannot install $DLROT"
        fi
        systemctl enable "$BOTUNIT" >/dev/null 2>&1 || die "could not enable $BOTUNIT"
        # the root side (O385): the game's changes for the patch notes and the copy of the notes into the game
        if [ -d "$SERVER/data" ] && [ ! -d "$SERVER/data/patchnotes" ]; then
          bown=$(stat -c '%u:%g' "$SERVER/data" 2>/dev/null) || die "cannot read $SERVER/data"
          install -d -m 0755 -o "${bown%:*}" -g "${bown#*:}" "$SERVER/data/patchnotes" || die "cannot create $SERVER/data/patchnotes"
        fi
        bsync=0
        for bx in service timer; do
          btmp=$(mktemp) || die "mktemp failed"
          bot_sync_text "$bx" > "$btmp" || { rm -f "$btmp"; die "cannot build $BOTSYNC.$bx"; }
          if ! cmp -s "$btmp" "$SYSD/$BOTSYNC.$bx"; then
            install -m 0644 "$btmp" "$SYSD/$BOTSYNC.$bx" || { rm -f "$btmp"; die "cannot install $BOTSYNC.$bx"; }
            bsync=1
          fi
          rm -f "$btmp"
        done
        if [ "$bsync" -eq 1 ]; then systemctl daemon-reload || die "daemon-reload failed"; fi
        systemctl enable --now "$BOTSYNC.timer" >/dev/null 2>&1 || die "could not enable $BOTSYNC.timer"
        echo "sync timer: $([ "$bsync" -eq 1 ] && echo installed || echo already installed) (game changes and patch note files every 5 minutes)"
        bot_sync_now || echo "warning: the first sync failed (above); the timer tries again in 5 minutes" >&2
        if [ "$bchanged" -eq 1 ] && [ "$(systemctl is-active "$BOTUNIT" 2>/dev/null | head -n 1)" = active ]; then
          systemctl restart "$BOTUNIT" || die "restart failed"
          echo "the bot was running: restarted with the new code"
        fi
        bmiss=""
        for bk in $BOT_REQUIRED; do bot_has "$bk" || bmiss="$bmiss $bk"; done
        echo "discord-bot install: ok (user $BOTUSER, code in $BOTDIR/app, data in $BOTDATA)"
        if [ -n "$bmiss" ]; then echo "missing settings:$bmiss (discord-bot set NAME, then discord-bot start)"; else echo "all settings present: discord-bot start"; fi
        ;;
      set)
        bname=${1:-}
        { [ $# -eq 1 ] && [[ " $BOT_KEYS " == *" $bname "* ]]; } || die "discord-bot set NAME (NAME: $BOT_KEYS; the value on stdin, empty removes it)"
        [ -d "$BOTDIR/app" ] || die "not-installed: run discord-bot install first"
        bval=""
        IFS= read -r -t 30 -n 400 bval; brc=$?
        [ "$brc" -le 128 ] || die "no value on stdin (timed out)"
        bval=${bval%$'\r'}
        bx=""
        if IFS= read -r -t 2 -n 1 bx && [ -n "$bx" ]; then unset bval; die "one line only on stdin; nothing changed"; fi
        bval=${bval#"${bval%%[![:space:]]*}"}
        bval=${bval%"${bval##*[![:space:]]}"}
        if [ -n "$bval" ] && ! bot_value_ok "$bname" "$bval"; then
          unset bval
          die "that value does not look like $bname; nothing changed"
        fi
        breal=$(readlink -m -- "$BOTENV")
        [ -e "$breal" ] || { install -m 600 /dev/null "$breal" || die "cannot create $BOTENV"; }
        btmp=$(mktemp "$breal.XXXXXX") || die "cannot write next to $BOTENV"
        chmod 0600 "$btmp"
        { grep -v -- "^$bname=" "$breal" 2>/dev/null || true
          if [ -n "$bval" ]; then printf '%s=%s\n' "$bname" "$bval"; fi; } > "$btmp" \
          || { rm -f "$btmp"; die "cannot write $BOTENV"; }
        chown --reference="$breal" -- "$btmp" 2>/dev/null || true
        mv -f -- "$btmp" "$breal" || { rm -f "$btmp"; die "cannot replace $BOTENV"; }
        if [ -n "$bval" ]; then echo "discord-bot set: $bname saved (${#bval} characters)"; unset bval
        else echo "discord-bot set: $bname removed"; fi
        # the bot reads its settings only at start: a running bot restarts now (owner 2026-11-03: a saved channel id
        # did nothing until a restart nobody did)
        if [ "$(systemctl is-active "$BOTUNIT" 2>/dev/null | head -n 1)" = active ]; then
          if systemctl restart "$BOTUNIT"; then echo "the bot was running: restarted with the new setting"
          else echo "warning: restart failed; use discord-bot restart" >&2; fi
        else
          echo "the bot is not running: discord-bot start uses the new setting"
        fi
        ;;
      start|stop|restart)
        [ $# -eq 0 ] || die "discord-bot $sub (no arguments)"
        [ -f "$SYSD/$BOTUNIT.service" ] || die "not-installed: run discord-bot install first"
        if [ "$sub" != stop ]; then
          bmiss=""
          for bk in $BOT_REQUIRED; do bot_has "$bk" || bmiss="$bmiss $bk"; done
          [ -z "$bmiss" ] || die "config-missing:$bmiss (discord-bot set NAME)"
        fi
        systemctl "$sub" "$BOTUNIT" || die "$sub $BOTUNIT failed"
        if [ "$sub" != stop ]; then
          sleep "${CHAOS_BOT_WAIT:-3}"
          bst=$(systemctl is-active "$BOTUNIT" 2>/dev/null | head -n 1)
          echo "discord-bot $sub: $BOTUNIT is ${bst:-unknown}"
          if [ "$bst" != active ]; then
            [ -r "$BOTLOG" ] && tail -n 6 "$BOTLOG" 2>/dev/null | bot_redact
            exit 1
          fi
        else
          echo "discord-bot stop: $BOTUNIT stopped"
        fi
        ;;
      logs)
        { [ $# -le 1 ]; } || die "discord-bot logs [N]"
        bn=$(lines_arg "${1:-60}")
        if [ -r "$BOTLOG" ]; then
          echo "== $BOTLOG"
          tail -n "$bn" "$BOTLOG" | bot_redact
        else
          echo "== journal of $BOTUNIT"
          journalctl -u "$BOTUNIT" -n "$bn" --no-pager 2>&1 | bot_redact
        fi
        ;;
      patchnotes)
        [ $# -eq 0 ] || die "discord-bot patchnotes (no arguments)"
        [ -f "$BOTDIR/app/bot_core.py" ] || die "not-installed: run discord-bot install first"
        command -v python3 >/dev/null 2>&1 || die "python3-not-found"
        bdst="$SERVER/data/patchnotes"
        [ -d "$SERVER/data" ] || die "no $SERVER/data (CHAOS_SERVER_DIR)"
        [ -f "$BOTDIR/app/changes_export.py" ] || die "not-installed: run discord-bot install again (new files)"
        [ -d "$bdst" ] || { bown=$(stat -c '%u:%g' "$SERVER/data" 2>/dev/null) && install -d -m 0755 -o "${bown%:*}" -g "${bown#*:}" "$bdst"; } \
          || die "cannot create $bdst"
        bot_sync_now || die "could not copy the patch notes or refresh the game changes (above)"
        echo "folder: $bdst (the game reads it at least every 60 seconds; commit the files to server/data/patchnotes too)"
        ;;
      *) die "discord-bot status | install | set NAME | start | stop | restart | logs [N] | patchnotes" ;;
    esac
    ;;
  server-user)
    sub=${1:-status}
    [ $# -gt 0 ] && shift
    case $sub in
      status)
        [ $# -eq 0 ] || die "server-user status"
        need_unit
        su_status
        ;;
      log)
        [ $# -le 1 ] || die "server-user log [N]"
        [ -f "$SULOG" ] || { echo "(no log yet: $SULOG)"; exit 0; }
        tail -n "$(lines_arg "${1:-60}")" "$SULOG" 2>&1
        ;;
      rollback)
        [ $# -eq 0 ] || die "server-user rollback"
        need_unit
        su_restore || die "no-backup: no kept unit in $SUSTATE"
        systemctl daemon-reload
        echo "the old unit is back ($(su_backups | tail -n 1)); the server keeps its user until the next restart"
        echo "RESULT ok: restart the server to run it as before (restart SECONDS)"
        ;;
      fix)
        again=0
        case $#:${1:-} in
          0:) ;;
          2:--restart)
            again=$2
            { num "$again" && [ "${#again}" -le 3 ] && [ "$again" -ge 30 ] && [ "$again" -le 900 ]; } \
              || die "server-user fix --restart SECONDS (30 to 900)"
            ;;
          *) die "server-user fix [--restart SECONDS]" ;;
        esac
        need_unit
        ufile="$SYSD/$UNIT.service"
        { [ -f "$ufile" ] && [ ! -L "$ufile" ]; } || die "unit-file-not-found: $ufile is not a plain file (CHAOS_SYSTEMD_DIR, CHAOS_UNIT)"
        mkdir -p "$SUSTATE" || die "cannot create $SUSTATE"
        chmod 0700 "$SUSTATE"
        exec 8>"$SUSTATE/.lock"
        flock -n 8 || die "server-user-running: another server-user fix is running"
        # the layout is the installed unit's: the wrong unit stops the server, so a settings mismatch stops here
        have=$(su_layout_of "$ufile"); want=repo; [ -n "$KIT" ] && want=kit
        [ "$have" = "$want" ] \
          || die "layout-mismatch: $ufile starts the $have layout, the settings (CHAOS_KIT_DIR / CHAOS_ROOT in $CONF) say $want; nothing changed"
        if [ "$want" = repo ] && [ "${ROOT%/}" != /opt/chaos ]; then
          die "layout-unsupported: the repo unit is written for /opt/chaos, not $ROOT; install it by hand (server/README.md, Server user)"
        fi
        su_render >/dev/null || die "no-unit-template: $REPO/server/deploy has no unit for the $want layout (CHAOS_REPO)"
        su_repo_ok || die "repo-not-root-owned: $REPO, server/, server/tools or server/deploy is owned by $SUSER or writable by group or others; fix that first (chown root:root, chmod go-w). Nothing changed"
        [ -d "$SERVER" ] || die "no server folder $SERVER"
        while IFS= read -r t; do
          [ ! -L "$t" ] || die "a symbolic link in the way: $t; nothing changed"
        done < <(su_targets)
        if su_targets | su_overlap; then die "the checkout $REPO and a folder to chown contain each other; nothing changed"; fi
        if [ "$want" = kit ]; then
          km=$(stat -c %a "$KIT" 2>/dev/null || echo 0)
          (( (8#$km & 1) != 0 )) || die "kit-not-traversable: $KIT is mode $km; $SUSER cannot enter it (chmod o+x $KIT)"
        fi
        uuser=$(unit_user)
        changed=no
        # 0. the new unit, rendered and verified before anything is touched
        vdir=$(mktemp -d "$SUSTATE/verify.XXXXXX") || die "cannot create a folder in $SUSTATE"
        trap 'rm -rf "$vdir"' EXIT
        tmpu="$vdir/$UNIT.service"
        su_render > "$tmpu" || die "cannot render the unit"
        if command -v systemd-analyze >/dev/null 2>&1; then
          vout=$(systemd-analyze verify "$tmpu" 2>&1); vrc=$?
          vout=$(printf '%s\n' "$vout" | grep -v -E 'Failed to create|Access denied|^$' || true)
          if [ "$vrc" -ne 0 ] && [ -n "$vout" ]; then
            printf '%s\n' "$vout" | head -n 5 >&2
            die "unit-verify-failed: systemd-analyze verify refused the new unit; nothing changed"
          fi
        else
          echo "unit: systemd-analyze is not installed, the new unit is not verified" >&2
        fi
        # 1. the system user
        if getent passwd "$SUSER" >/dev/null 2>&1; then
          [ "$(id -u "$SUSER" 2>/dev/null || echo 1)" != 0 ] || die "user $SUSER has uid 0; refused"
          echo "user: $SUSER exists"
        else
          getent group "$SUSER" >/dev/null 2>&1 && gopt=(--gid "$SUSER") || gopt=(--user-group)
          useradd --system "${gopt[@]}" --home-dir /var/lib/chaos --no-create-home --shell /usr/sbin/nologin "$SUSER" \
            || die "cannot create the user $SUSER; nothing else changed"
          echo "user: $SUSER created"
          changed=yes
        fi
        # 2. the kit's database: its admin is the system user the server runs as (start-server.sh, unix_socket)
        if [ "$want" = kit ]; then
          dbs=$(su_db_admin)
          case $dbs in
            yes) echo "database: socket admin $SUSER already there" ;;
            unknown)
              command -v "$MYSQL" >/dev/null 2>&1 || die "mysql-not-found: no database client $MYSQL (set CHAOS_MYSQL in $CONF); nothing changed"
              die "database-down: the kit's database does not answer on its socket $(su_db_sock); start the server first (it runs as the old user now). Nothing changed" ;;
            *)
              su_db_q "CREATE USER IF NOT EXISTS '$SUSER'@'localhost' IDENTIFIED VIA unix_socket;
                ALTER USER '$SUSER'@'localhost' IDENTIFIED VIA unix_socket;
                GRANT ALL PRIVILEGES ON *.* TO '$SUSER'@'localhost' WITH GRANT OPTION;" >/dev/null \
                || die "cannot give the database admin to $SUSER; nothing else changed"
              echo "database: socket admin $SUSER ready"
              changed=yes ;;
          esac
        fi
        # 3. the writable folders
        foreign=$(su_foreign)
        if [ "$foreign" != 0 ] || [ "$uuser" != "$SUSER" ]; then
          su_chown || die "chown failed; nothing else changed (root can still run the server)"
          echo "folders owned by $SUSER: $(su_targets | tr '\n' ' ')$(su_envfile)"
          k=$(su_keytargets | tr '\n' ' ')
          [ -z "$k" ] || echo "login keys owned by $SUSER: $k"
          changed=yes
        else
          echo "folders: already owned by $SUSER"
        fi
        # 4. the unit
        if [ "$uuser" = "$SUSER" ]; then
          echo "unit: User=$SUSER already, left as it is"
          rm -f "$SUSTATE/pending-backup"
        else
          bak="$SUSTATE/$UNIT.service.before-$(date +%Y%m%d-%H%M%S)"
          cp -p -- "$ufile" "$bak" || die "cannot keep the old unit in $SUSTATE"
          printf '%s\n' "$bak" > "$SUSTATE/pending-backup"
          if ! cp -- "$tmpu" "$ufile.new.$$" || ! chmod 0644 "$ufile.new.$$" || ! mv -f -- "$ufile.new.$$" "$ufile"; then
            rm -f "$ufile.new.$$"; die "cannot write $ufile; the old unit is untouched"
          fi
          systemctl daemon-reload
          if [ "$(unit_user)" != "$SUSER" ]; then
            su_restore "$bak" && systemctl daemon-reload
            die "unit-user-not-applied: systemd still reports User=$(unit_user) (a drop-in in $ufile.d?); the old unit is back"
          fi
          echo "unit: installed $ufile with User=$SUSER (the old one: $bak)"
          changed=yes
          # keep the newest 5 old units
          su_backups | head -n -5 | while IFS= read -r o; do rm -f -- "$o"; done
        fi
        # 5. the restart
        p=$(run_pid) || p=""
        if [ -z "$p" ]; then
          echo "restart: the server is not running; it starts as $SUSER"
        elif [ "$(proc_user "$p")" = "$SUSER" ]; then
          echo "restart: not needed (the server runs as $SUSER)"
        elif [ "$again" != 0 ]; then
          : >> "$SULOG" 2>/dev/null || mkdir -p "$(dirname "$SULOG")"
          exec 8>&-
          setsid "$SELF" server-user-impl "$again" >> "$SULOG" 2>&1 < /dev/null &
          echo "restart: in $again seconds, as $SUSER (follow it with: chaos-ctl.sh server-user log)"
        else
          echo "restart: needed. The engine runs as $(proc_user "$p") until the unit restarts (the daily save restarts only the engine, not the unit): chaos-ctl.sh restart 300"
        fi
        if [ "$changed" = yes ]; then echo "RESULT ok: prepared"; else echo "RESULT ok: nothing to change"; fi
        ;;
      *) die "server-user [status | fix [--restart SECONDS] | rollback | log [N]]" ;;
    esac
    ;;
  server-user-impl)
    # the detached part of server-user fix --restart SECONDS
    { num "${1:-}" && [ "$1" -ge 30 ] && [ "$1" -le 900 ]; } || die "server-user-impl SECONDS (30 to 900)"
    mkdir -p "$SUSTATE"
    exec 8>"$SUSTATE/.lock"
    flock -w 5 8 || die "server-user-running"
    su_restart_impl "$1"
    exit $?
    ;;
  vps)
    sub=${1:-info}
    [ $# -gt 0 ] && shift
    case $sub in
      info)
        [ $# -eq 0 ] || die "vps info"
        echo "host=$(hostname 2>/dev/null)"
        os=""
        [ -r /etc/os-release ] && os=$(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-}")
        echo "os=$os"
        echo "kernel=$(uname -r)"
        echo "uptime=$(uptime -p 2>/dev/null | sed 's/^up //')"
        echo "load=$(cut -d' ' -f1-3 /proc/loadavg 2>/dev/null)"
        echo "cpus=$(nproc 2>/dev/null)"
        free -m 2>/dev/null | awk '/^Mem:/ { print "mem_total_mb=" $2; print "mem_used_mb=" $3 }'
        df -BG -P / 2>/dev/null | awk 'NR == 2 { gsub(/G/, ""); print "disk_total_gb=" $2; print "disk_used_gb=" $3; print "disk_free_gb=" $4 }'
        up=-1 phpup=-1
        if command -v apt-get >/dev/null 2>&1; then
          sim=$(timeout 60 apt-get -s -o Debug::NoLocking=1 upgrade 2>/dev/null) || sim=""
          if [ -n "$sim" ]; then
            up=$(printf '%s\n' "$sim" | grep -c '^Inst ')
            phpup=$(printf '%s\n' "$sim" | grep -c '^Inst php')
          fi
        fi
        echo "upgrades=$up"
        echo "php_upgrades=$phpup"
        # the installed PHP package that serves the site (php-fpm or Apache mod_php), with the distribution's version
        echo "php=$(dpkg-query -W -f '${Package} ${Version}\n' 'php*-fpm' 'libapache2-mod-php*' 2>/dev/null \
          | grep -Ev '^(php-fpm|libapache2-mod-php) ' | awk 'NF == 2' | head -n 1)"
        if [ -e /run/reboot-required ]; then echo reboot_required=yes; else echo reboot_required=no; fi
        at=""
        [ -r /run/systemd/shutdown/scheduled ] && at=$(sed -n 's/^USEC=//p' /run/systemd/shutdown/scheduled 2>/dev/null \
          | head -n 1 | awk '{ printf "%d", $1 / 1000000 }')
        [ -n "$at" ] && at=$(date -d "@$at" '+%F %T' 2>/dev/null)
        echo "reboot_at=$at"
        ;;
      upgrade)
        [ $# -eq 0 ] || die "vps upgrade"
        command -v apt-get >/dev/null 2>&1 || die "no apt-get on this machine"
        if [ -r "$VLOG.pid" ] && p=$(head -c 20 "$VLOG.pid" | tr -dc 0-9) && [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then
          die "an upgrade is already running (pid $p): chaos-ctl.sh vps upgrade-log"
        fi
        mkdir -p "$(dirname "$VLOG")"
        vlog=$VLOG  # the inner bash gets the path as $1 (its pid file), the outer one appends to it
        echo "== $(date '+%F %T') vps upgrade" > "$vlog"
        chmod 0640 "$VLOG" 2>/dev/null || true
        # shellcheck disable=SC2016 # expanded by the inner bash
        setsid bash -c 'echo $$ > "$1.pid"
          export DEBIAN_FRONTEND=noninteractive
          apt-get update && apt-get -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold upgrade
          rc=$?; echo "== $(date "+%F %T") done (exit $rc)"; [ -e /run/reboot-required ] && echo "== a reboot is needed"
          rm -f "$1.pid"' _ "$VLOG" >> "$vlog" 2>&1 < /dev/null &
        echo "started (apt-get update and upgrade); follow it with: chaos-ctl.sh vps upgrade-log"
        ;;
      upgrade-log)
        tail -n "$(lines_arg "${1:-60}")" "$VLOG" 2>&1
        ;;
      reboot)
        m=${1:-}
        { num "$m" && [ "$m" -ge 1 ] && [ "$m" -le 60 ]; } || die "vps reboot MINUTES (1 to 60)"
        [ $# -eq 1 ] || die "vps reboot MINUTES"
        if [ -d "$SERVER" ]; then
          spool "broadcast The server machine restarts in $m minute(s). Please log out in a safe place." >/dev/null || true
        fi
        if p=$(engine_pid); then kill -USR1 "$p" 2>/dev/null || true; fi
        shutdown -r "+$m" "chaos-ctl: reboot in $m minute(s)" 2>&1 || die "shutdown failed"
        echo "reboot planned in $m minute(s); players warned, game saved. Cancel: chaos-ctl.sh vps reboot-cancel"
        ;;
      reboot-cancel)
        [ $# -eq 0 ] || die "vps reboot-cancel"
        shutdown -c 2>&1 || die "shutdown -c failed"
        if [ -d "$SERVER" ]; then spool "broadcast The machine restart was cancelled." >/dev/null || true; fi
        echo "planned reboot cancelled"
        ;;
      *) die "vps [info] | upgrade | upgrade-log [N] | reboot MINUTES | reboot-cancel" ;;
    esac
    ;;
  services)
    [ $# -eq 0 ] || die "services"
    # shellcheck disable=SC2086 # WEB_UNITS is a fixed word list
    systemctl list-unit-files --no-legend --no-pager 'chaos-*' "$UNIT.service" 'php*-fpm.service' $WEB_UNITS 2>/dev/null \
      | awk '{ print $1, $2 }' | sort -u | while read -r u en; do
        [ -n "$u" ] || continue
        case $u in *@*) continue ;; esac
        unit_ok "$u" || continue
        printf '%s %s %s\n' "$u" "$(systemctl is-active "$u" 2>/dev/null | head -n 1)" "$en"
      done
    ;;
  service)
    name=${1:-} act=${2:-}
    { [ $# -eq 2 ] && unit_ok "$name"; } || die "service NAME start|stop|restart (NAME: a chaos-* or web server unit, see services)"
    case $act in start|stop|restart) ;; *) die "service NAME start|stop|restart" ;; esac
    [ "$(systemctl show "$name" -p LoadState --value 2>/dev/null)" = loaded ] || die "no such unit: $name (see services)"
    systemctl "$act" "$name" || die "$act $name failed"
    echo "$name: $act done ($(systemctl is-active "$name" 2>/dev/null | head -n 1))"
    ;;
  service-log)
    name=${1:-}
    unit_ok "$name" || die "service-log NAME [N] (NAME: a chaos-* or web server unit, see services)"
    n=$(lines_arg "${2:-60}")
    f=$(systemctl show "$name" -p StandardOutput --value 2>/dev/null | sed -n 's/^append://p; s/^file://p' | head -n 1)
    if [ -n "$f" ] && [ -r "$f" ]; then
      echo "== $f"
      tail -n "$n" "$f"
    else
      echo "== journal of $name"
      journalctl -u "$name" -n "$n" --no-pager 2>&1
    fi
    ;;
  testers)
    sub=${1:-status}
    [ $# -gt 0 ] && shift
    case $sub in
      closed)
        cf="$SERVER/data/chaos_testers_closed"
        case ${1:-status} in
          on|off)
            [ -d "$SERVER/data" ] || die "no $SERVER/data"
            own=$(stat -c %U "$SERVER" 2>/dev/null || echo root)
            printf '%s\n' "$1" > "$cf.tmp" || die "cannot write $cf"
            chmod 0644 "$cf.tmp"; chown "$own" "$cf.tmp" 2>/dev/null || true
            mv -f "$cf.tmp" "$cf" || die "cannot write $cf"
            if [ "$1" = on ]; then
              echo "closed=on (the bots play arena, battleground, PvP, guild, guild war, market, the bazaar lock and the raid among themselves; never with players)"
            else
              echo "closed=off (the testers play none of those; the server reads the switch within 5 seconds)"
            fi
            ;;
          status)
            if [ -r "$cf" ] && [ "$(tr -d '[:space:]' < "$cf" | tr '[:upper:]' '[:lower:]')" = on ]; then echo closed=on; else echo closed=off; fi
            ;;
          *) die "testers closed on | off | status" ;;
        esac
        ;;
      counted)
        case ${1:-status} in
          on)
            hours=${2:-4}
            num "$hours" || die "testers counted on [HOURS] (1 to 12, default 4)"
            { [ "$hours" -ge 1 ] && [ "$hours" -le 12 ]; } || die "testers counted on HOURS: 1 to 12"
            [ $# -le 2 ] || die "testers counted on [HOURS]"
            counted_write $((hours * 3600))
            rm -f "$TSTATE/counted_by_run"
            counted_status
            ;;
          off)
            [ $# -le 1 ] || die "testers counted off"
            counted_clear
            counted_status
            ;;
          status)
            counted_status
            ;;
          *) die "testers counted on [HOURS] | off | status" ;;
        esac
        ;;
      start)
        n=100 minutes=60 rsecs="" pos=0 keyarg="" checkarg="" closedarg="" journeyarg="" jlevel=8 countedarg="" guidedarg=""
        while [ $# -gt 0 ]; do
          case $1 in
            --keystones) keyarg=--keystones; shift ;;
            --checks) checkarg=--checks; shift ;;
            --closed) closedarg=--closed; shift ;;
            --journey) journeyarg=--journey; shift ;;
            --counted) countedarg=1; shift ;;
            --guided) guidedarg=--guided; shift ;;
            --level)
              jlevel=${2:-}
              num "$jlevel" || die "--level L (a number: the level the journey characters begin at)"
              { [ "$jlevel" -ge 1 ] && [ "$jlevel" -le 2200 ]; } || die "--level: 1 to 2200"
              shift 2 ;;
            --restart)
              rsecs=${2:-}
              num "$rsecs" || die "--restart SECONDS"
              [ "$rsecs" -le 900 ] || die "at most 900 seconds"
              shift 2 ;;
            *)
              num "$1" || die "testers start [N] [MINUTES] [--restart SECONDS] [--keystones] [--checks] [--closed] [--journey [--level L]] [--guided] [--counted]"
              [ $pos -lt 2 ] || die "testers start [N] [MINUTES] [--restart SECONDS] [--keystones] [--checks] [--closed] [--journey [--level L]] [--guided] [--counted]"
              if [ $pos -eq 0 ]; then n=$1; else minutes=$1; fi
              pos=$((pos + 1)); shift ;;
          esac
        done
        if [ "$n" -lt 1 ] || [ "$n" -gt 150 ]; then die "N: 1 to 150 tester bots"; fi
        if [ "$minutes" -lt 1 ] || [ "$minutes" -gt 1440 ]; then die "MINUTES: 1 to 1440"; fi
        if [ -n "$journeyarg" ] && [ -n "$keyarg$checkarg$closedarg$guidedarg" ]; then die "--journey is a run of its own: not with --keystones, --checks, --closed or --guided"; fi
        if [ -n "$guidedarg" ] && [ -n "$keyarg$checkarg" ]; then die "--guided is a run of its own: not with --keystones or --checks (it plays the checks as rows)"; fi
        # O820: the guided run is 4 bots unless N is given; with closed test mode on its closed rows run too
        if [ -n "$guidedarg" ] && [ "$pos" -eq 0 ]; then n=4; fi
        if [ -n "$guidedarg" ] && [ -z "$closedarg" ] && [ "$(CHAOS_CTL_NO_SUDO=1 "$SELF" testers closed status)" = closed=on ]; then closedarg=--closed; fi
        if [ -n "$countedarg" ] && [ "$minutes" -gt 720 ]; then die "--counted: MINUTES at most 720 (the switch lasts at most 12 h)"; fi
        p=$(testers_pid) && die "tester bots already running (pid $p): chaos-ctl.sh testers stop"
        dev_key_on && die "config.lua has clientGuardAllowDevKey = true: the tester bots never run with the development key"
        if [ -n "$closedarg" ]; then
          [ "$(CHAOS_CTL_NO_SUDO=1 "$SELF" testers closed status)" = closed=on ] || die "closed test mode is off: chaos-ctl.sh testers closed on"
        fi
        key_file_ok
        [ -d "$SERVER/data/scripts" ] || die "no $SERVER/data/scripts"
        install -d -m 0700 "$TSTATE" || die "cannot create $TSTATE"
        own=$(stat -c %U "$SERVER" 2>/dev/null || echo root)
        if ! cp "$REPO/server/tools/tester_helper.lua" "$SERVER/data/scripts/zz_tester_helper.lua" \
          || ! cp "$REPO/server/tools/tester_helper_core.lua" "$SERVER/data/scripts/zz_tester_helper_core.lua"; then
          remove_helper; die "cannot copy the helper into $SERVER/data/scripts"
        fi
        for f in "${HELPER_FILES[@]}"; do
          chmod 0644 "$SERVER/data/scripts/$f"; chown "$own" "$SERVER/data/scripts/$f" 2>/dev/null || true
        done
        delay=0
        if ! helper_loaded; then
          if [ -z "$rsecs" ]; then
            remove_helper
            die "helper-not-loaded: the TEST ONLY helper loads at a server start. Run: chaos-ctl.sh testers start $n $minutes --restart 300"
          fi
          CHAOS_CTL_NO_SUDO=1 "$SELF" restart "$rsecs" >/dev/null || { remove_helper; die "restart failed"; }
          delay=$((rsecs + 30))
        fi
        have=$( (testers_py status --state "$TSTATE") 2>/dev/null | sed -n 's/^bots=//p')
        have=${have:-0}
        if [ "$have" -lt "$n" ]; then
          [ "$have" -eq 0 ] || { remove_helper; die "the last setup made $have testers, fewer than $n: chaos-ctl.sh testers cleanup --yes first"; }
          # --journey: fresh characters in the temple of Cinderhold at level L, the journey walks them to the hunts (O654)
          testers_py setup --count "$n" --server-dir "$SERVER" --state "$TSTATE" ${journeyarg:+--journey --levels "$jlevel"} || { remove_helper; die "setup failed"; }
        fi
        mkdir -p "$(dirname "$TLOG")"
        # the bots publish their state here for the staff's live map (O727): one JSON file a bot, readable by the web server
        live_dir_ready || die "cannot create $BLIVE"
        echo "== $(date '+%F %T') testers start $n $minutes" >> "$TLOG"
        # detached, in its own process group (stop ends the whole group); when the run is over by itself the helper
        # goes too (testers stop --finished)
        # shellcheck disable=SC2034 # exported by set -a, for testers.py
        ( set -a; . "$ENVFILE"; [ -n "$DBSOCK" ] && CHAOS_DB_SOCKET=$DBSOCK; CHAOS_MYSQL=$MYSQL; set +a
          # shellcheck disable=SC2016
          exec setsid bash -c 'sleep "$1"; python3 -I "$2" run --key-file "$3" --server-dir "$4" --state "$5" \
            --minutes "$6" --count "$7" --log "$8" --scenarios "${10}" ${11:+"${11}"} ${12:+"${12}"} ${13:+"${13}"} ${14:+"${14}"} --live-dir "${15}" ${16:+"${16}"}; CHAOS_CTL_NO_SUDO=1 "$9" testers stop --finished' _ \
            "$delay" "$REPO/server/tools/testers.py" "$TKEY" "$SERVER" "$TSTATE" "$minutes" "$n" "$LOG" "$SELF" \
            "$REPO/server/tools/tester_scenarios.json" "$keyarg" "$checkarg" "$closedarg" "$journeyarg" "$BLIVE" "$guidedarg" \
            >> "$TLOG" 2>&1 < /dev/null ) &
        echo $! > "$TSTATE/run.pid"
        date +%s > "$TSTATE/started"
        rm -f "$TSTATE/stopped"
        # O797: the testers count as players for the run, plus 15 minutes; the run's stop turns it off (counted_by_run)
        if [ -n "$countedarg" ]; then
          counted_write $((delay + (minutes + 15) * 60))
          touch "$TSTATE/counted_by_run"
        fi
        if [ "$delay" -gt 0 ]; then
          echo "tester bots: $n for $minutes minutes${keyarg:+, keystones and masteries first}${checkarg:+, system checks}${closedarg:+, closed test mode}${journeyarg:+, levelling journey on foot from level $jlevel}${guidedarg:+, guided run (the checklist of every system, row by row)}${countedarg:+, counted as players}, starting in $delay s, after the restart (log $TLOG)"
        else
          echo "tester bots: $n for $minutes minutes${keyarg:+, keystones and masteries first}${checkarg:+, system checks}${closedarg:+, closed test mode}${journeyarg:+, levelling journey on foot from level $jlevel}${guidedarg:+, guided run (the checklist of every system, row by row)}${countedarg:+, counted as players} (log $TLOG)"
        fi
        ;;
      stop)
        if p=$(testers_pid); then
          if [ "${1:-}" != --finished ]; then
            kill -TERM -- "-$p" 2>/dev/null || kill -TERM "$p" 2>/dev/null
            for _ in $(seq 1 30); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
            kill -KILL -- "-$p" 2>/dev/null || true
          fi
        fi
        rm -f "$TSTATE/run.pid"
        remove_helper
        live_dir_clear py
        # O797: a run started with --counted turns the switch off when it stops (a switch the owner set by hand stays)
        if [ -e "$TSTATE/counted_by_run" ]; then
          counted_clear
          echo "testers count as players: off (the run that turned it on stopped)"
        fi
        date +%s > "$TSTATE/stopped" 2>/dev/null || true
        [ "${1:-}" = --finished ] && echo "== $(date '+%F %T') run over" >> "$TLOG"
        echo "tester bots stopped; helper removed from data/scripts (its loop ends within seconds, the rest at the next restart)"
        ;;
      status)
        if p=$(testers_pid); then echo running=yes; echo "pid=$p"; else echo running=no; echo pid=; fi
        started=""
        [ -r "$TSTATE/started" ] && started=$(date -d "@$(tr -dc 0-9 < "$TSTATE/started")" '+%F %T' 2>/dev/null)
        echo "started=$started"
        (testers_py status --state "$TSTATE") 2>/dev/null | grep -E '^(bots|minutes|online|online_peak|logins|deaths)='
        # the helper's own count (once a minute on the server console), while the bots run
        srv=""
        if [ -n "${p:-}" ] && [ -r "$LOG" ]; then
          srv=$(tail -n 20000 "$LOG" 2>/dev/null | grep -o 'testers online: [0-9]*' | tail -n 1 | tr -dc 0-9)
        fi
        echo "online_server=$srv"
        if [ -r "$SERVER/data/chaos_testers_closed" ] && [ "$(tr -d '[:space:]' < "$SERVER/data/chaos_testers_closed" | tr '[:upper:]' '[:lower:]')" = on ]; then echo closed=on; else echo closed=off; fi
        if u=$(counted_until); then echo counted=on; echo "counted_left_min=$(( (u - $(date +%s) + 59) / 60 ))"; else echo counted=off; fi
        if [ -e "$SERVER/data/scripts/zz_tester_helper.lua" ]; then echo helper=copied; else echo helper=absent; fi
        if helper_loaded; then echo helper_loaded=yes; else echo helper_loaded=no; fi
        ;;
      report)
        testers_py report --state "$TSTATE" --log "$LOG"
        ;;
      log)
        n=${1:-200}
        num "$n" || die "testers log [N]"
        { [ "$n" -ge 1 ] && [ "$n" -le 5000 ]; } || die "testers log N: 1 to 5000"
        f=""
        for r in "$TSTATE"/runs/run-*.log; do [ -e "$r" ] && f=$r; done  # the glob sorts: the newest is last
        [ -n "$f" ] || die "no activity log yet (it is written from the next testers start on)"
        echo "== $f ($(wc -l < "$f") lines)"
        tail -n "$n" "$f"
        ;;
      cleanup)
        yes=0
        case "$*" in '') ;; --yes) yes=1 ;; *) die "testers cleanup [--yes]" ;; esac
        if testers_pid >/dev/null; then CHAOS_CTL_NO_SUDO=1 "$SELF" testers stop; fi
        remove_helper
        if [ -r "$TSTATE/stopped" ]; then
          ago=$(( $(date +%s) - $(tr -dc 0-9 < "$TSTATE/stopped") ))
          # a character in a fight stays in game up to 2 minutes after the bots stop: wait it out here (the admin
          # app's Apagar stops running bots and deletes in one tap; it allows 240 s)
          # CHAOS_TESTERS_STOP_WAIT: the wait in seconds (tests set it short)
          wait_s=${CHAOS_TESTERS_STOP_WAIT:-120}
          num "$wait_s" || wait_s=120
          if [ "$ago" -lt "$wait_s" ]; then
            echo "the bots stopped $ago s ago: waiting $((wait_s - ago)) s (a character in a fight stays in game)"
            sleep $((wait_s - ago))
          fi
        fi
        if [ $yes -eq 1 ]; then
          testers_py cleanup --state "$TSTATE" --server-dir "$SERVER"
        else
          testers_py cleanup --state "$TSTATE" --dry-run
          echo "(nothing deleted: chaos-ctl.sh testers cleanup --yes)"
        fi
        ;;
      *) die "testers start [N] [MINUTES] [--restart SECONDS] [--keystones] [--checks] [--closed] [--journey [--level L]] [--guided] | closed on|off|status | counted on [HOURS]|off|status | stop | status | report | log [N] | cleanup [--yes]" ;;
    esac
    ;;
  botmap-build)
    bmlevels=5 bmfloors="" bmrot=0 bmdry=0
    while [ $# -gt 0 ]; do
      case $1 in
        --levels)
          bmlevels=${2:-}
          if ! num "$bmlevels" || [ "$bmlevels" -lt 1 ] || [ "$bmlevels" -gt 8 ]; then die "--levels N (1 to 8)"; fi
          shift 2 ;;
        --floors)
          bmfloors=${2:-}
          [[ $bmfloors =~ ^[0-9]{1,2}(,[0-9]{1,2}){0,15}$ ]] || die "--floors A,B (floor numbers, 0 to 15)"
          shift 2 ;;
        --rotate) bmrot=1; shift ;;
        --dry-run) bmdry=1; shift ;;
        *) die "botmap-build [--levels N] [--floors A,B] [--rotate] [--dry-run]" ;;
      esac
    done
    bmtool="$REPO/server/tools/gen_bot_map_tiles.py"
    [ -f "$bmtool" ] || die "no $bmtool (CHAOS_REPO): update the server's repo first (update-apply)"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    python3 -I -c 'import numpy, PIL' 2>/dev/null || die "botmap-needs-pillow: the map tiles need python3 with numpy and Pillow (apt install python3-numpy python3-pil)"
    bmargs=(--levels "$bmlevels")
    [ -z "$bmfloors" ] || bmargs+=(--floors "$bmfloors")
    if [ "$bmdry" -eq 1 ]; then
      python3 -I "$bmtool" "$SERVER" --out "$BMSTATE/dry-run-unused" "${bmargs[@]}" --dry-run || die "botmap-build: the dry run failed"
      exit 0
    fi
    bmsite=$(setting CHAOS_SITE_DIR /var/www/chaos)
    [ -d "$bmsite" ] || die "no site folder $bmsite (CHAOS_SITE_DIR)"
    mkdir -p "$BMSTATE" || die "cannot create $BMSTATE"
    chmod 0700 "$BMSTATE" || die "cannot protect $BMSTATE"
    bmtok=""
    [ -r "$BMSTATE/token" ] && bmtok=$(tr -dc 'a-f0-9' < "$BMSTATE/token" | head -c 32)
    bmold=$bmtok
    if [ "${#bmtok}" -ne 32 ] || [ "$bmrot" -eq 1 ]; then
      bmtok=$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')
      [ "${#bmtok}" -eq 32 ] || die "no random bytes for the token"
      ( umask 077; printf '%s\n' "$bmtok" > "$BMSTATE/token" ) || die "cannot write $BMSTATE/token"
    fi
    bmtmp=$(mktemp -d "$bmsite/.botmap-new.XXXXXX") || die "cannot write in $bmsite"
    rm -f "$BMSTATE/pointer.new"
    bmout=$(python3 -I "$bmtool" "$SERVER" --out "$bmtmp" "${bmargs[@]}" --pointer "$BMSTATE/pointer.new" --url "botmap-$bmtok" 2>&1); bmrc=$?
    printf '%s\n' "$bmout"
    if [ "$bmrc" -ne 0 ] || [ ! -s "$BMSTATE/pointer.new" ]; then
      rm -rf "$bmtmp"
      die "botmap-build: gen_bot_map_tiles.py failed (exit $bmrc); the map in use is unchanged"
    fi
    chmod 0755 "$bmtmp"
    find "$bmtmp" -type d -exec chmod 0755 {} + 2>/dev/null
    find "$bmtmp" -type f -exec chmod 0644 {} + 2>/dev/null
    bmdest="$bmsite/botmap-$bmtok"
    if [ -d "$bmdest" ]; then mv "$bmdest" "$bmtmp.old" && rm -rf "$bmtmp.old"; fi
    mv "$bmtmp" "$bmdest" || die "cannot move the tiles into place"
    if [ "$bmrot" -eq 1 ] && [ "${#bmold}" -eq 32 ] && [ "$bmold" != "$bmtok" ]; then rm -rf "$bmsite/botmap-$bmold"; fi
    # the pointer the staff page reads (the game server's data folder, not a public file): the new folder is in place first
    bmptr="$SERVER/data/chaos_botmap.json"
    cp "$BMSTATE/pointer.new" "$bmptr.tmp" || die "cannot write $bmptr"
    chmod 0644 "$bmptr.tmp"
    mv "$bmptr.tmp" "$bmptr" || die "cannot write $bmptr"
    chown "$(stat -c %U "$SERVER" 2>/dev/null || echo root)" "$bmptr" 2>/dev/null || true
    rm -f "$BMSTATE/pointer.new"
    echo "botmap-built: $bmdest"
    CHAOS_CTL_NO_SUDO=1 "$SELF" botmap-status | grep -E '^page=' || true
    ;;
  revealmap-build|revealmap-status)
    rmsite=$(setting CHAOS_SITE_DIR /var/www/chaos)
    rmout="$rmsite/revealmap" rmptr="$SERVER/data/chaos_revealmap.json" rmcfg="$SERVER/data/scripts/chaos/beta_config.lua"
    rmswitch=off
    if grep -qE '^[[:space:]]*enabled = true' "$rmcfg" 2>/dev/null && grep -qE '^[[:space:]]*revealMap = true' "$rmcfg" 2>/dev/null; then rmswitch=on; fi
    if [ "$cmd" = revealmap-status ]; then
      [ $# -eq 0 ] || die "revealmap-status takes no arguments"
      echo "switch=$rmswitch"
      python3 -I - "$rmptr" "$rmout" <<'PY'
import json, os, re, sys, time
try:
    d = json.load(open(sys.argv[1]))
    name = d['name'] if re.fullmatch(r'[0-9a-f]{32}\.otmm', d['name']) else ''
    there = bool(name) and os.path.getsize(os.path.join(sys.argv[2], name)) == d['size']
    row = (name, '%.1f' % (d['size'] / 1e6), d['tiles'], time.strftime('%F %T', time.localtime(int(d['built']))))
except (OSError, ValueError, TypeError, KeyError):
    there, row = False, ('', '', '', '')
print('file=%s\nname=%s\nsize_mb=%s\ntiles=%s\nbuilt=%s' % (('yes' if there else 'no',) + row))
PY
      exit 0
    fi
    rmargs=()
    case "${1:-}" in
      "") ;;
      --force) rmargs=(--force); shift ;;
    esac
    [ $# -eq 0 ] || die "revealmap-build [--force]"
    if [ "$rmswitch" = off ]; then
      rm -f "$rmptr"
      if [ -d "$rmout" ]; then
        find "$rmout" -maxdepth 1 -type f -name '*.otmm' -delete
        rmdir "$rmout" 2>/dev/null || true
      fi
      echo "revealmap=off"
      exit 0
    fi
    rmtool="$REPO/server/tools/gen_revealed_map.py"
    [ -f "$rmtool" ] || die "no $rmtool (CHAOS_REPO): update the server's repo first (update-apply)"
    [ -d "$rmsite" ] || die "no site folder $rmsite (CHAOS_SITE_DIR)"
    command -v python3 >/dev/null 2>&1 || die "python3-not-found"
    python3 -I -c 'import numpy' 2>/dev/null || die "revealmap-needs-numpy: the map file needs python3 with numpy (apt install python3-numpy)"
    mkdir -p "$rmout" || die "cannot create $rmout"
    chmod 0755 "$rmout"
    python3 -I "$rmtool" "$SERVER" --out "$rmout" --pointer "$rmptr" ${rmargs[@]+"${rmargs[@]}"} ||
      die "revealmap-build: gen_revealed_map.py failed; the file in use is unchanged"
    chown "$(stat -c %U "$SERVER" 2>/dev/null || echo root)" "$rmptr" 2>/dev/null || true
    ;;
  minievent-status)
    [ $# -eq 0 ] || die "minievent-status takes no arguments"
    [ -f "$REPO/server/tools/minievent_status.py" ] || die "no $REPO/server/tools/minievent_status.py (update the repository)"
    command -v python3 >/dev/null 2>&1 || die "python3 is not installed"
    python3 -I "$REPO/server/tools/minievent_status.py" "$SERVER/data/chaos_minievents.json"
    ;;
  botmap-status)
    [ $# -eq 0 ] || die "botmap-status takes no arguments"
    bmbots=0 bmstale=0
    if [ -d "$BLIVE" ] && [ -f "$REPO/server/tools/bot_live.py" ] && command -v python3 >/dev/null 2>&1; then
      bmshow=$(python3 -I "$REPO/server/tools/bot_live.py" show "$BLIVE" 2>/dev/null)
      bmbots=$(printf '%s\n' "$bmshow" | sed -n 's/^bots=//p' | head -n 1)
      bmstale=$(printf '%s\n' "$bmshow" | sed -n 's/^stale=//p' | head -n 1)
    fi
    echo "bots=${bmbots:-0}"
    echo "stale=${bmstale:-0}"
    bmptr="$SERVER/data/chaos_botmap.json"
    bmmap=no bmbuilt="" bmfloors=0 bmurl="" bmsize=""
    if [ -r "$bmptr" ] && command -v python3 >/dev/null 2>&1; then
      bmj=$(python3 -I - "$bmptr" <<'PY'
import json, sys, time
try:
    d = json.load(open(sys.argv[1]))
    print('%s;%d;%s' % (time.strftime('%F %T', time.localtime(int(d.get('built', 0)))), len(d.get('floors', [])), d.get('url', '')))
except (OSError, ValueError, TypeError):
    pass
PY
)
      if [ -n "$bmj" ]; then
        IFS=';' read -r bmbuilt bmfloors bmurl <<< "$bmj"
        [[ $bmurl =~ ^[A-Za-z0-9._-]{1,100}$ ]] || bmurl=""
        bmsite=$(setting CHAOS_SITE_DIR /var/www/chaos)
        if [ -n "$bmurl" ] && [ -d "$bmsite/$bmurl" ]; then
          bmmap=yes
          bmsize=$(du -sm "$bmsite/$bmurl" 2>/dev/null | cut -f1)
        fi
      fi
    fi
    echo "map=$bmmap"
    echo "built=$bmbuilt"
    echo "floors=$bmfloors"
    echo "size_mb=$bmsize"
    echo "folder=$bmurl"
    bmenv=$(setting CHAOS_SITE_ENV /etc/chaos/site.env)
    bmsurl=""
    [ -r "$bmenv" ] && bmsurl=$(sed -n 's/^CHAOS_SITE_URL=\([^ #]*\).*/\1/p' "$bmenv" | head -n 1)
    bmsurl=${bmsurl%$'\r'}
    bmsurl=${bmsurl%/}
    if [[ $bmsurl =~ ^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$ ]]; then
      echo "page=$bmsurl/page?plugin=chaos&p=botmap"
    else
      echo "page="
    fi
    ;;
  journey)
    sub=${1:-status}
    [ $# -gt 0 ] && shift
    case $sub in
      start)
        n=3 minutes=180 level=25 pos=0
        while [ $# -gt 0 ]; do
          case $1 in
            --level)
              level=${2:-}
              num "$level" || die "--level L"
              { [ "$level" -ge 2 ] && [ "$level" -le 2000 ]; } || die "--level: 2 to 2000"
              shift 2 ;;
            *)
              num "$1" || die "journey start [N] [MINUTES] [--level L]"
              [ $pos -lt 2 ] || die "journey start [N] [MINUTES] [--level L]"
              if [ $pos -eq 0 ]; then n=$1; else minutes=$1; fi
              pos=$((pos + 1)); shift ;;
          esac
        done
        if [ "$n" -lt 1 ] || [ "$n" -gt 10 ]; then die "N: 1 to 10 journey bots"; fi
        if [ "$minutes" -lt 1 ] || [ "$minutes" -gt 1440 ]; then die "MINUTES: 1 to 1440"; fi
        journey_pids >/dev/null && die "journey bots already running: chaos-ctl.sh journey stop"
        dev_key_on && die "config.lua has clientGuardAllowDevKey = true: the journey bots never run with the development key"
        key_file_ok
        [ -r "$SERVER/data/chaos_poi.lua" ] || die "no $SERVER/data/chaos_poi.lua (install step poi)"
        journey_dll
        live_dir_ready || die "cannot create $BLIVE"
        have=$( (journey_py list --state "$JSTATE") 2>/dev/null | sed -n 's/^bots=//p')
        if [ -n "$have" ] && [ "$have" -ne 0 ]; then die "the last setup left $have journey characters: chaos-ctl.sh journey cleanup --yes first"; fi
        mkdir -p "$JSTATE" && chmod 700 "$JSTATE"
        rm -f "$JSTATE"/bot-*.json "$JSTATE"/bot-*.txt "$JSTATE"/bot-*.pid "$JSTATE"/bot-*.log
        journey_py setup --count "$n" --server-dir "$SERVER" --state "$JSTATE" || die "setup failed"
        echo "== $(date '+%F %T') journey start $n $minutes level $level" >> "$TLOG"
        i=0
        while [ "$i" -lt "$n" ]; do
          # one process per bot; the account, password and the guard key reach it by the environment of a subshell, never a command line
          (
            eval "$(journey_py env --state "$JSTATE" --index "$i")"
            CHAOS_CLIENT_KEY=$(tr -dc 0-9a-fA-F < "$TKEY")
            export CHAOS_CLIENT_KEY
            # one source address per bot (the server allows one connection per address)
            export CHAOS_LIVE_BIND="127.1.0.$((i + 1))"
            exec setsid nohup dotnet "$JDLL" 127.0.0.1 7171 "$CHAOS_LIVE_ACCOUNT" "$JOURNEY_CHARACTER" --identity chaos --journey \
              --otb "$SERVER/data/items/items.otb" --poi "$SERVER/data/chaos_poi.lua" --journey-minutes "$minutes" --journey-level "$level" \
              --journey-out "$JSTATE/bot-$i.json" --live-dir "$BLIVE" --seed "$((i + 1))" --class "$JOURNEY_CLASS" > "$JSTATE/bot-$i.log" 2>&1 &
            echo $! > "$JSTATE/bot-$i.pid"
          )
          i=$((i + 1))
          sleep 2
        done
        echo "journey bots started: $n for $minutes min or level $level"
        ;;
      stop)
        pids=$(journey_pids) || { echo "no journey bots running"; exit 0; }
        for p in $pids; do kill -TERM "$p" 2>/dev/null; done
        for _ in $(seq 1 20); do journey_pids >/dev/null || break; sleep 1; done
        for p in $(journey_pids); do kill -KILL "$p" 2>/dev/null; done
        live_dir_clear cs
        echo "journey bots stopped"
        ;;
      status)
        if pids=$(journey_pids); then echo running=yes; echo "pids=$(echo "$pids" | tr '\n' ' ' | sed 's/ $//')"; else echo running=no; echo pids=; fi
        (journey_py list --state "$JSTATE") 2>/dev/null | grep -E '^bots='
        for f in "$JSTATE"/bot-*.json; do
          [ -r "$f" ] || continue
          python3 -I - "$f" <<'PY'
import json, sys
try:
    b = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit(0)
print("bot=%s;%s;level=%s;minutes=%s;kills=%s;deaths=%d;stuck=%d" % (b.get("name"), b.get("class"), b.get("level"), b.get("minutes"), b.get("kills"), len(b.get("deaths", [])), len(b.get("stuck", []))))
PY
        done
        ;;
      report)
        ls "$JSTATE"/bot-*.json >/dev/null 2>&1 || die "no journey numbers yet (journey start first)"
        python3 -I "$REPO/server/tools/journey_report.py" "$JSTATE"/bot-*.json --model-dir "$REPO/server"
        ;;
      cleanup)
        yes=0
        case "$*" in '') ;; --yes) yes=1 ;; *) die "journey cleanup [--yes]" ;; esac
        if journey_pids >/dev/null; then CHAOS_CTL_NO_SUDO=1 "$SELF" journey stop; fi
        wait_s=${CHAOS_TESTERS_STOP_WAIT:-120}
        num "$wait_s" || wait_s=120
        if [ $yes -eq 1 ] && [ "$wait_s" -gt 0 ]; then echo "waiting $wait_s s (a character in a fight stays in game)"; sleep "$wait_s"; fi
        if [ $yes -eq 1 ]; then
          testers_py cleanup --state "$JSTATE" --server-dir "$SERVER"
        else
          testers_py cleanup --state "$JSTATE" --dry-run
          echo "(nothing deleted: chaos-ctl.sh journey cleanup --yes)"
        fi
        ;;
      *) die "journey start [N] [MINUTES] [--level L] | stop | status | report | cleanup [--yes]" ;;
    esac
    ;;
  pair-key-install|pair-key-status)
    # O827: the sprite pair keys of the login server (engine src-patch 0098). The key is never printed nor put on a
    # command line: the fingerprint is computed by python3 reading the file
    PKDIR=${CHAOS_PAIR_KEY_DIR:-/etc/chaos/pair_keys}
    pk_fp() {
      python3 -I -c '
import hashlib, hmac, sys
t = open(sys.argv[1], "rb").read()
hexish = all(chr(c) in "0123456789abcdefABCDEF" for c in t)
k = t if len(t) == 32 and not hexish else bytes.fromhex(t.decode("ascii").strip())
assert len(k) == 32
print(hmac.new(k, b"chaos-pair-fingerprint/v1", hashlib.sha256).hexdigest()[:16])' "$1" 2>/dev/null
    }
    case $cmd in
      pair-key-install)
        pkn="" pkf="" pkrep=0
        for a in "$@"; do
          case $a in
            --replace) pkrep=1 ;;
            *) if [ -z "$pkn" ]; then pkn=$a; elif [ -z "$pkf" ]; then pkf=$a; else die "pair-key-install N [FILE] [--replace]"; fi ;;
          esac
        done
        { [[ $pkn =~ ^[0-9]{1,5}$ ]] && [ "$((10#$pkn))" -ge 1 ] && [ "$((10#$pkn))" -le 65535 ]; } ||
          die "pair-key-install N [FILE] [--replace]: N is the pair number (1-65535)"
        pkn=$((10#$pkn))
        install -d -m 0700 "$PKDIR" || die "cannot create $PKDIR"
        chmod 0700 "$PKDIR" 2>/dev/null || true
        pktmp=$(mktemp "$PKDIR/.new.XXXXXX") || die "cannot write in $PKDIR"
        trap 'rm -f "$pktmp"' EXIT
        chmod 0600 "$pktmp"
        if [ -n "$pkf" ]; then
          [ -f "$pkf" ] || die "no file $pkf"
          pksz=$(stat -c %s -- "$pkf" 2>/dev/null || echo 0)
          [ "$pksz" -le 200 ] || die "$pkf is not a key file (too large); nothing changed"
          cat -- "$pkf" > "$pktmp" || die "cannot read $pkf"
        else
          pkline=""
          IFS= read -r -t 30 -n 200 pkline || [ -n "$pkline" ] || die "no key on stdin (64 hex digits, one line)"
          pkline=${pkline%$'\r'}
          pkline=${pkline//[[:space:]]/}
          [[ $pkline =~ ^[0-9a-fA-F]{64}$ ]] || { unset pkline; die "that is not a pair key (64 hex digits); nothing changed"; }
          printf '%s\n' "${pkline,,}" > "$pktmp" || die "cannot write $PKDIR"
          unset pkline
        fi
        pkfp=$(pk_fp "$pktmp") || pkfp=""
        [ -n "$pkfp" ] || die "that is not a pair key (64 hex digits or 32 raw bytes); nothing changed"
        if [ -f "$PKDIR/$pkn" ]; then
          pkold=$(pk_fp "$PKDIR/$pkn") || pkold=""
          if [ "$pkold" = "$pkfp" ]; then
            echo "pair-key-install: pair $pkn already has this key (fingerprint $pkfp); nothing changed"
            exit 0
          fi
          [ $pkrep -eq 1 ] || die "pair $pkn already has another key (fingerprint ${pkold:-unreadable}); a client of that pair opens only with its own key. Use --replace to change it; nothing changed"
        fi
        mv -f -- "$pktmp" "$PKDIR/$pkn" || die "cannot replace $PKDIR/$pkn"
        trap - EXIT
        echo "pair-key-install: pair $pkn saved in $PKDIR/$pkn (mode 600), fingerprint $pkfp. The login server sends it from the next login (pairKeyDir in config.lua: $PKDIR)"
        ;;
      pair-key-status)
        [ $# -eq 0 ] || die "pair-key-status (no arguments)"
        echo "dir=$PKDIR"
        pkc=0 pklines=""
        if [ -d "$PKDIR" ]; then
          while IFS= read -r f; do
            b=${f##*/}
            [[ $b =~ ^[0-9]+$ ]] || continue
            pkc=$((pkc + 1))
            fp=$(pk_fp "$f") || fp=""
            pklines+="pair=$b fingerprint=${fp:-unreadable} mode=$(stat -c %a -- "$f" 2>/dev/null)"$'\n'
          done < <(find "$PKDIR" -maxdepth 1 -type f | sort -V)
        fi
        echo "count=$pkc"
        printf '%s' "$pklines"
        ;;
    esac
    ;;
  hardening-status)
    # O828: read only. The client build's own claims (a public file of the site) and the server's Play Integrity switch
    [ $# -le 1 ] || die "hardening-status [FILE]"
    hsfile=${1:-$(setting CHAOS_SITE_DIR /var/www/chaos)/updates/live/hardening.json}
    hskey=${CHAOS_PLAY_INTEGRITY_KEY:-/etc/chaos/play_integrity.json}
    python3 -I - "$hsfile" "$SERVER/data/scripts/chaos/playintegrity_config.lua" "$hskey" "$SERVER/data/logs/clientguard.log" <<'PY'
import json, os, re, sys
path, cfg, key, logfile = sys.argv[1:5]
print("file=" + path)
measures = ("pair_key", "pair_watermark", "key_masked", "anti_debug", "process_lock", "obfuscate", "play_integrity")
try:
    doc = json.load(open(path, encoding="utf-8"))
    assert isinstance(doc, dict) and doc.get("format") == 1 and isinstance(doc.get("protections"), dict)
except FileNotFoundError:
    doc = None
    print("published=no (no hardening.json: the live package was built before O828, or nothing is published)")
except Exception:
    doc = None
    print("published=unreadable")
if doc is not None:
    rid = int(doc.get("release_id") or 0)
    print("published=yes")
    print("client_build=%s" % doc.get("client_build"))
    print("platform=%s" % doc.get("platform"))
    print("release_id=%d" % rid)
    if rid:
        print("release=build %d run %d" % (rid >> 32, rid & 0xFFFFFFFF))
    for m in measures:
        print("%s=%s" % (m, "on" if doc["protections"].get(m) else "off"))
try:
    text = open(cfg, encoding="utf-8").read()
    def val(name):
        m = re.search(r"^\s*" + name + r"\s*=\s*([^,\n]+)", text, re.M)
        return m.group(1).strip() if m else ""
    print("server_play_integrity=%s" % ("on" if val("enabled") == "true" else "off"))
    print("server_play_integrity_mode=%s" % val("mode").strip('"'))
    print("server_play_integrity_verifier=%s" % ("yes" if val("verifier").strip('"') else "no"))
except OSError:
    print("server_play_integrity=unknown (no playintegrity_config.lua in the server folder)")
# O1142: the logins of clients with the runtime protection, from the guard log (14 days; clientguard.lua logProtected)
import glob, gzip
line = re.compile(r"^\[ClientGuard\] (\d{4}-\d\d-\d\d) [\d:]+ protected character=(.+?) build=(\d+) platform=(\w+) now=(\S+) worst=(\S+) lock=(\S+)$")
rows = []
for f in sorted(glob.glob(glob.escape(logfile) + "*")):
    try:
        with (gzip.open if f.endswith(".gz") else open)(f, "rt", encoding="utf-8", errors="replace") as fh:
            rows += [m.groups() for m in map(line.match, (l.rstrip("\n") for l in fh)) if m]
    except (OSError, EOFError):
        print("protected_unreadable=" + os.path.basename(f))
print("protected_logins=%d" % len(rows))
if rows:
    count = lambda word: sum(1 for r in rows if r[5].split(":")[0] == word)
    print("protected_characters=%d" % len({r[1] for r in rows}))
    print("protected_days=%d" % len({r[0] for r in rows}))
    print("protected_last=%s" % max(r[0] for r in rows))
    print("protected_builds=%s" % ",".join(sorted({"%s:%s" % (r[3], r[2]) for r in rows})))
    for word in ("clean", "suspect", "debugger"):
        print("protected_%s=%d" % (word, count(word)))
    failed = sorted({s[:-1] for r in rows for s in r[6].split(",") if s.endswith("-")})
    print("protected_lock_failed=%d%s" % (sum(1 for r in rows if "-" in r[6]), " (%s)" % ",".join(failed) if failed else ""))
print("play_integrity_key=%s" % ("yes mode=%o" % (os.stat(key).st_mode & 0o777) if os.path.isfile(key) else "no"))
PY
    ;;
  ''|help|-h|--help)
    sed -n '2,/^set -uo/p' "$SELF" | sed '$d' | sed 's/^# \{0,1\}//'
    ;;
  *)
    die "unknown command: $cmd (chaos-ctl.sh help)"
    ;;
esac
