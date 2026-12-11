# Open beta plan (partly decided)

Status: **partly decided.** **Launch date: on hold (owner, 2026-11-10).** The owner left the launch open for now; the
date, the wipe day and every date worked out from them wait (docs/LAUNCH.md "Launch date: on hold"). On 2026-10-29 the
owner confirmed: Season 1 and PvP Season 1 start with the launch; one full wipe between the beta and the launch (section 3); a "Beta Tester" title for
accounts that played; no beta keys (the beta stays open). The other choices are still marked **Owner decides**, with a
recommendation. All times are UTC-3 (`America/Sao_Paulo`, the server's
timezone; docs/OWNER_TODO.md "On the live server").

Related: docs/LAUNCH.md (install, backups, launch day), docs/GM_HANDBOOK.md (staff rules), ROADMAP.md (what is open),
server/README.md "Patch notes" (the notes players see).

## 1. Dates and times

**Decided 2026-10-29:** the open beta weekends. The launch day was decided too, then put on hold on 2026-11-10: the rows
below that depend on it are relative to the launch day (L), which has no date yet. The rest of the schedule is the
recommendation:

| When | What |
|---|---|
| Fri 30 Oct, 20:00 | Beta server up for staff only (`/closeserver` state or the admin panel's Server > Open / close). Smoke test: log in, store, crafting orb, bank, stash, a rift. |
| **Sat 31 Oct, 15:00** | **Beta weekend 1 opens.** The Open Beta patch note (`server/data/patchnotes/2026-10-31.md`) opens at every first login. |
| Sun 1 Nov, 06:00 | Daily server save and restart (as every day). |
| Sun 1 Nov, 23:00 | Weekend 1 closes (server closed for players, staff stay). |
| Mon 2 Nov to Fri 6 Nov | Fixes. A short patch note for weekend 2 (`2026-11-07.md`). Characters are kept between the weekends. |
| **Sat 7 Nov, 15:00** | **Beta weekend 2 opens.** |
| Sun 8 Nov, 23:00 | Weekend 2 closes. Final beta backup. |
| From Mon 9 Nov until the freeze (L-5) | Fixes, the release client package, load test on the full map. |
| L-2, a Wednesday | **Wipe** (section 9), then the launch install (docs/LAUNCH.md section 13). |
| L-1, a Thursday | Staff dress rehearsal on the wiped database: the launch-day checks of docs/LAUNCH.md section 13. |
| **L, a Friday, 15:00** | **Launch.** Launch patch note (`<launch date>.md`). Season 1 starts (section 5). |

Notes:
- Both beta weekends fall on Blood Moon days (Saturday and Sunday, +50% experience, `Chaos.events`). Leveling speed seen
  in the beta is about 1.5x a weekday. Owner decides: keep it (recommended: it is the real weekend game) or turn the
  event off on the beta server.
- Fixed weekend events to watch: the guild siege (Saturday 20:00), the world boss slots (03:00, 09:00, 15:00, 21:00;
  entry level 300+), the Sunday invasion (17:30), the weekly reset (Monday 06:00, after weekend 1 and weekend 2).

## 2. Who can join

**Decided 2026-10-29:** an **open beta**, no beta keys. Anyone makes an account on the website and plays with the official
client (the client guard is on, `clientGuardMode = "enforce"`, docs/LAUNCH.md section 3).
- `maxPlayers` 300: run `prod_config.py` with `--max-players 300` on the beta server (decided 2026-10-12; docs/LAUNCH.md
  section 3). The full-map load test (docs/LAUNCH.md section 9, server/README.md "Load test on the full map") filled the
  game loop at 500-600 bots; the beta keeps it under half busy. Launch: 400 (the `prod_config.py` default).
- The normal rules apply: two characters per IP (`multiclient.lua`), the Rules page, reports and bans (docs/GM_HANDBOOK.md).
- The website's register guard, reCAPTCHA keys and SMTP must be live (docs/OWNER_TODO.md "Accounts and services").
- Alternative: a closed beta with invitations. Nothing in the code issues invitations, so it would be a manual list of
  accounts, and the load test would see fewer players. Not recommended.

## 3. What is wiped at launch

**Decided 2026-10-29:** one full wipe between the beta and the launch. Every beta character and item is deleted.
Accounts are kept. The wipe happens once: after the launch, permanent characters are never wiped (seasons are optional
separate characters; `season_config.lua`). The table below is the scope; the ban history is still **Owner decides**.

| Wiped | Kept |
|---|---|
| every character and everything on it: level, skills, items, depot, inbox, storages, spells, deaths | accounts (name, password, e-mail) and the website's account rows (`znote_accounts`, store points set to 0) |
| houses (owners, rent, bids, items, access lists) | account bans, ban history and IP bans (**Owner decides**; the tool keeps them) |
| guilds, guild halls, guild banks, guild wars | the admin audit log (`chaos_admin_log`) |
| every `chaos_*` table with game progress: bank stars, stash, market, Orb Exchange, store coins and purchases, the Chaos Pact, cosmetics, transmog, exclusives, class unlocks, achievements, seasons, leaderboards, ratings, reports, ... | the patch notes "seen" state (`chaos_patchnotes`) and the beta testers (`chaos_beta_testers`, for the "Beta Tester" title) |
| premium time (the Chaos Pact grants premium days, bought with beta coins) and every coin balance | referral codes (`chaos_referral_codes`) and, **Owner decides**, the referral links, paid rewards, tier titles and log |
| the season, community, world buff and leaderboard state rows of `server_config`, and the cursors into wiped tables | the other `server_config` rows (one-time migrations and index builds, the peak online number) |
| queued Discord messages of beta events | the creator program (codes, applications, supporters, the share owed), the acceptance of the legal texts, the payment ledger (`chaos_coin_orders`, `chaos_coin_payments`, `chaos_pay_payers`, `chaos_coin_gifts`, `chaos_founder_revokes`), the Discord worker cursors, the website's client tokens, account recovery and registration records |

The full list is `server/deploy/launch_wipe_tables.json`: every table of the database has one action (wipe, keep or a
named partial rule) and a one-line reason, and the tool stops on a table the file does not name. Section 9 has the
procedure. Marked **owner decision** in the file and in the dry run: the table is kept until the owner says otherwise.

Why: beta coins and items were free or bought with free coins, and the beta found balance bugs; keeping them would
put beta players ahead at launch. Keeping accounts saves everyone a new sign-up.
- Account-wide unlocks bought with beta coins (class unlocks, cosmetics, depot tabs, Pact extras) are wiped too.
- Accounts made in the beta are older than the referral program's 7-day entry window at launch, so they cannot enter a
  referral code any more (server/README.md "Referral program").
- **Beta Tester title (decided 2026-10-29, built):** `beta_tester.lua` records every account that logs in during a beta
  window (`beta_config.lua` `tester.windows`: 31 Oct 15:00 to 1 Nov 23:00 and 7 Nov 15:00 to 8 Nov 23:00) in
  `chaos_beta_testers`. The wipe of section 9 keeps that table. At launch, with the beta switch off, those accounts hold
  the cosmetic name plate title "Beta Tester". Nothing else is given. Make sure the file is installed on the beta server
  from the first weekend, because only logins inside a window are recorded (the final beta backup can rebuild the list:
  `players.lastlogin` inside the windows).

## 4. Store and donations in the beta

**Owner decides.** Recommendation: **payments off, test coins from staff.**
- Website `/etc/chaos/payments.env`: `CHAOS_PAY_PIX_PROVIDER=off` and `CHAOS_PAY_PAYPAL_PROVIDER=off`. On the beta server's
  copy of `shop_coins_config.lua`, also `payments.methods.pix.enabled = false` and `paypal.enabled = false`: a method
  switched off there is hidden in the client and on the website. Never the `mock` provider on a public server: it
  approves every donation by itself.
- **Test coins (built, owner request 2026-10-15):** the beta switch `Chaos.beta` (`server/data/scripts/chaos/beta_config.lua`,
  `enabled = true`, `starterCoins = 5000`) gives every account 5,000 Chaos Coins **once**, at the first login of its first
  new character, with a line (English / pt-BR) saying they are beta test coins wiped at launch. Per account, not per
  character (alts get nothing), recorded in `chaos_beta_grants`, so restarts never give them twice (server/README.md
  "Beta starter coins"). Season characters: the coins are the account's; the season store rules apply. **Turn the switch
  off at launch** (docs/LAUNCH.md section 11). Announce it in the patch note and on Discord.
- **Unlimited coins for testers (beta only):** a cron job, `/etc/cron.d/chaos-beta-coins`, runs every minute
  `INSERT INTO chaos_shop_coins (account_id, coins) SELECT id, 100000000 FROM accounts ON DUPLICATE KEY UPDATE coins =
  GREATEST(coins, 100000000)`, so a balance never stays below 100,000,000 (the column is `int(11)`; do not go higher).
  **Before the wipe (section 9) and the launch: `rm /etc/cron.d/chaos-beta-coins`, and turn the beta switch off
  (`enabled = false` in `beta_config.lua`, docs/LAUNCH.md section 11), which also stops the 5,000 starter coins.**
  Otherwise the cron refills the wiped table every minute and new accounts still get the starter coins.
- Extra top-ups (optional, e.g. at the start of weekend 2): an administrator (group 5+) runs, with the server online:
  ```sql
  -- every account up to 5,000 Chaos Coins (never lowers a balance)
  INSERT INTO chaos_shop_coins (account_id, coins) SELECT id, 5000 FROM accounts
    ON DUPLICATE KEY UPDATE coins = GREATEST(coins, 5000);
  ```
  Single corrections: `/coins <character>, <amount>` (group 5+, written to the admin audit log) or the admin panel's
  Store > Give Chaos Coins. The amount (5,000) is **Owner decides**.
- Say it everywhere: beta coins are not real and are wiped at launch.
- The launch wipe tool (section 9) empties them (`chaos_coin_gifts` stays, as part of the payment record). If the owner keeps characters instead (section 3),
  reset only the beta coins and their purchases, with the server stopped (items already delivered stay on the characters;
  remove those by hand or wipe):
  ```sql
  -- beta coins, store purchase log, pending gifts and the beta grant flags (idempotent: run it twice, same result)
  DELETE FROM chaos_shop_coins;
  DELETE FROM chaos_shop_history;
  DELETE FROM chaos_shop_purchases;
  DELETE FROM chaos_shop_gifts;
  DELETE FROM chaos_coin_gifts;
  DELETE FROM chaos_beta_grants;
  ```
  Keep `chaos_coin_orders` / `chaos_coin_payments` (payments are off, so they are empty; with real donations, see below).
- Alternative: real donations in the beta. Then the coins of paid orders must survive the wipe (the tool sets every coin
  balance to 0 and keeps `chaos_coin_orders` and `chaos_coin_payments` as the record; keeping paid coins would need a
  new rule, an owner decision), the live payment setup must be
  done by 31 Oct (docs/LAUNCH.md "Donations"), and the prices are still placeholders. Not recommended.
- The sandbox run of docs/LAUNCH.md "Donations" step 6 can still be done on the beta server, with sandbox credentials,
  outside the beta hours.

## 5. Season 1 and the PvP seasons

**Decided 2026-10-29.** Season 1 (Season of Ash) starts **with the launch** and runs 13 weeks, 91 days (the season pass is
sized for 13 weeks, `seasonpass_config.lua`). Season 2 is planned for the day after it ends. While the launch date is open
(2026-11-10, `launch_config.lua`) Season 1 has no dates and does not start by itself. `season_config.lua` now says:

```lua
start = LC.ymd(0),   -- the launch day (launch_config.lua); nil while it is open
finish = LC.ymd(91), -- 13 weeks after the start
lengthDays = 91,     -- what a season started by hand (/season start) runs
hour = LC.hour(),    -- the launch hour; server local time (UTC-3)
```

- The dates are read at startup; `/season start [id] | end | status` (god accounts) overrides them in `server_config`
  (`chaos_season_1_start` / `_end`). To test season characters in the beta, start it by hand on weekend 2
  (`/season start 1`); the wipe deletes those rows and every season table, so Season 1 starts clean at launch.
- PvP Season 1 (arena and battleground, `battleground_config.lua` `season.epoch`) also starts **with the launch**:
  the epoch is the launch (`launch_core.lua` `parts(0)`; none while it is open, then season 1 has no end). Seasons are 8
  weeks, so PvP Season 1 runs 8 weeks from the launch. The epoch must not lie after the launch: before it, the season counts as Season 1, not started. The wipe deletes
  `chaos_pvp_season_done`, so the new server counts from there.
- **PvP by choice in the beta (O986, owner 2026-12-11).** Outside the PvP places a player attacks or is attacked by a
  player only when both turned their PvP on (the PvP button at the bottom left, or Info & Services > Services > PvP). The
  flag starts off, the change waits 10 s and not during a fight. The arena, the battleground, the siege, the Scorched
  Marches and guild wars keep their own rules. `pvp_optin_config.lua` `enabled = false` brings back the open world of
  before (PvP for everyone from level 50); decide before the launch whether it stays. server/README.md "PvP by choice (O986)".
- Infinity Tower seasons (`Chaos.tower` in `chaos_constants.lua`) are their own 30-day cycle, not the realm Season:
  points, milestones and the ranking reset every 30 days and the top 3 get their chests then, while a realm Season
  lasts 13 weeks, has gaps and can be started or ended by hand. The epoch was 1 Jan 2025 (the launch would have been
  Tower Season 22); it is now the launch (server time), so Tower Season 1 runs 30 days from the launch.
  Before the epoch, or with no launch date, everything counts as Season 1 (the beta), and the wipe empties `chaos_tower_players` and deletes
  `chaos_tower_season_done`. **Owner decides** if the launch moves: change `seasonEpoch` with it (only on a wiped
  database). `/towerseason` shows the season, its end and the last season paid out.
- Tests: `server/tests/season_test.lua` uses its own config, so these edits do not break it. Run it anyway.

## 6. Feedback channels

**Owner decides** the Discord layout. Recommendation:
- **In game:** System > Report a Bug (the base client's bug report) and right-click > Report Player / System > Report a
  Player (`chaos_reports`, staff see them at once; server/README.md "Anti-bot and player reports").
  - **Checked (12 Oct):** the base server's `Player:onReportBug` handed the report to its stock callback, which
    returned at once for a normal account (no message, nothing stored) and wrote text files under `data/reports/bugs/`
    for the others. The base client also lost the text: it sent the category digit instead (client base patch 0040
    fixes that). Now `server/tools/patch_base_events.py` step 12 (`install_all.py` step `events`) sends every report to
    `reports.lua`: a `chaos_reports` row (reason "bug") with the text, category, position, time and character, a
    confirmation for the player, `/reports list bugs`, the admin panel, the website staff page and the reports webhook
    (server/README.md "Bug reports"; GM handbook section 3). **Test on the beta server:** one bug report from a normal
    account with a client built with patch 0040. The beta patch note can still name Discord for screenshots.
- **Discord** (the link is still empty: docs/OWNER_TODO.md): `#beta-announcements` (read only), `#bug-reports` (one bug
  per message: what, where, when, character name, a screenshot), `#balance-feedback`, `#group-testing` (to find
  parties for the test list below), `#questions`. Set `CHAOS_REPORTS_WEBHOOK` to a staff-only channel for player
  reports and `CHAOS_ALERT_WEBHOOK` for crash alerts (docs/LAUNCH.md section 5).
- **After each weekend:** a short survey (class played, level reached, what felt bad, would you play at launch).
- Staff triage once a day: each bug gets a severity (crash or dupe, blocks play, wrong, cosmetic) and an owner.

## 7. Test focus per weekend

From ROADMAP.md: the systems not yet run with a real party, the keystones of "Open decisions and loose ends", and load.
Beta characters will not reach the endgame in two weekends, so the endgame tests need **prepared characters**.
**Owner decides.** Recommendation: on weekend 2, staff (group 5+) make level 300 and level 1000 test characters for
volunteers on separate test accounts, with the admin panel (Players > Set level, Set skill) and `/testkit` gear, and
the items the content needs (Rift Keys with `/rift key <tier>`, Ascended Sigils with Create item). Those accounts are
wiped like the rest. Their results are a balance test, not a leveling test.

Weekend 1 (31 Oct to 1 Nov): fresh characters, the real start, and load.

| What | How | ROADMAP |
|---|---|---|
| Load and spawn density | many real players at once on the full map; watch the game loop lag, CPU, RAM and the 300-600 hunting areas | #27 (bots: the game loop fills at 500-600; compare real players with it), #89 |
| New player flow | tutorial island, class kits, gifts at 20 / 50, website sign-up, the official client, the updater | #21, #22, #82 |
| Bounty and bestiary party credit | two or more players in a party on one contract / kill task; kills shared within 30 tiles | #10, #35 |
| Rifts with a real party | low tiers with 2-5 players: party scaling (+100% health and +10% damage per extra player), chest bonus per finisher, shared lives, logout and death in a party | #8 |
| The Ember Descent with friends | parties of 2-4, boons and curses per player, the merchant | #59 |
| Keystones | Overgrowth (an Iron Sage healing an ally), Thorns (a Sentinel holding a pack), arrow Ricochet; both Illusionist keystones in a party; the Bulwark / Thorns / Deadeye visuals | "Open decisions": keystones |
| Invasions and world events | the Sunday 17:30 invasion on the real map areas (proposed from the map file, never walked) | #29 |
| Guild siege | Saturday 20:00 with real guilds | #15 |
| Reports and the anti-bot | real false-positive rates in `chaos_antibot_log` | #56 |
| Instance limits | the warnings and the end of a rift, a trial, a tower run and a base lever boss room; every slot of one type busy (the wait and the "your turn" message); a lever room left empty and unlocked after 2 minutes; `/instances` and `/instances close` during the busy hours; the slow task log on while slots are built for the first time | #108 |

Weekend 2 (7 to 8 Nov): groups and the endgame, with prepared characters where needed.

| What | How | ROADMAP |
|---|---|---|
| The Ashen Sepulchre raid | a real group of 5-15: tank swap, soaks, spread, effigies, the hex; lockouts and saved raids | #61 |
| Ascended Omens and the Cinderheart | party fights (2-5) with health scaling, shared lives, phases; kill times against the model | #57 |
| Battleground 5v5 | Ember Wells with 10+ players: matchmaking by role and rating, respawn waves, AFK and deserter rules | #71 |
| Rifts, high tiers and Omens | tier 10-15 with a full party; Omen arenas; the Rift Atlas keystones | #8, #54 |
| Item sets in a group | Ashen Oath and Mirror Grace in a real group run | #68 |
| World boss | a real world boss with healers and tanks: role scores and rewards | #32 |
| Scorched Marches | two factions contesting the Cinder Shrine | #77 |
| Seasons | `/season start 1` (god): join, Self-Found and Hardcore, the journey, the pass; a Hardcore character at the 06:00 restart | #12, #62, #67 |
| Load again | the same measures with more players, if weekend 1 grew the community | #27 |

Each test: a staff member leads it, writes the result (worked / bug numbers) in the beta log, and ROADMAP.md gets the
status update afterwards.

## 8. Known issues to tell players

From ROADMAP.md and server/README.md; put the short list in the patch note or on Discord. Checked against the code
on 2026-10-14.
- The Necromancer line has no spell effect skins yet (BETA_READINESS.md L8).
- Rift monsters keep the corpse of their pool type (ROADMAP #8, open).
- Occupied towns do not raise NPC prices yet (invasions, ROADMAP #29 "Not done").
- Rift Keys cannot be stashed (they do not stack, ROADMAP #43). The store's Rift Key Pouch holds them.
- Class balance may move between the weekends: the owner keeps the strong area classes as they are through the beta
  and decides from its data (BETA_READINESS.md L7).
- The Discord link in the client is empty until the server is created (`ChaosTopBar.COMMUNITY_URL`).

Fixed since the first draft of this list (no longer to tell players):
- Base world old names: NPCs, dialogue, quests, houses and raid texts renamed (`4c440803`).
- Achievement wings (looks 2140-2142): pair things_custom17 is live on `windows-assets` (`2c9407d1`).
- The outfit window lists and wears owned shaders (`067590f0`).
- Dungeon difficulty scales monster health, damage, experience, gold and loot (`3b5a68af`; Hollow Vault and the
  generated dungeons have their own curves). The Infinity Tower season-end top 3 chests are paid since 12 Oct.
- The weapon (auto-attack) numbers were re-measured in game (`4a21429b`).

## 9. Wipe procedure

**Owner decides** what is kept (section 3). The procedure below follows the recommendation. Run it as root on the game
server, after weekend 2 and before the launch install. Read it to the end first.

**1. Close and stop.** Announce 30, 10 and 1 minutes before (the admin panel's Server > Shutdown has a countdown).

```
sudo systemctl stop chaos-server        # saves every player, ends rifts and other runs cleanly, then stops
```

**2. The final beta backup, kept for good.** `backup.sh` keeps 14 days (`CHAOS_BACKUP_KEEP_DAYS`); this one must outlive
that. The engine is stopped, so no `--save-service`.

```
sudo bash -c 'set -a; . /etc/chaos/chaos.env; set +a; /opt/chaos/repo/server/tools/backup.sh --server-dir /opt/chaos/server'
ls -t /var/backups/chaos/db | head -1                    # the dump just written
sudo install -d -m 0700 /var/backups/chaos-beta-final
sudo cp /var/backups/chaos/db/<that file> /var/backups/chaos/data/<newest archive> /var/backups/chaos-beta-final/
```

Copy it off the machine too: `backup_offsite.sh` sends the newest dump and data archive (docs/LAUNCH.md section 7
"Off-site copy"; it deletes remote copies after `CHAOS_BACKUP_REMOTE_KEEP` days, so keep one more copy outside that
target as well). Restore it into a scratch database once to prove it (docs/LAUNCH.md section 7 "Restore drill"). It
holds the beta's reports, anti-bot log and every character, for later questions and any tester reward.

**3. Dry run.** The tool is `server/deploy/launch_wipe.py`, policy `server/deploy/launch_wipe_tables.json`. It reads
`/etc/chaos/chaos.env` like `chaos-ctl.sh` and `backup.sh`. The admin app has no button for it, by design: it is a root
shell step on the VPS. The stop of step 1 and the update of step 7 are Painel > Servidor and Painel > Atualizar servidor.

```
sudo python3 -I /opt/chaos/repo/server/deploy/launch_wipe.py
```

Nothing is written. Per table it prints the action (wipe, keep, partial), the rows now, the rows that would go and the
reason; the last lines list the **owner decisions** and whether `--execute` would pass (server stopped, players_online
empty). Read it. A table of the database that the policy does not name stops the tool with exit code 2 and the list: add
the table to the JSON (wipe, keep or partial, with a reason, the test `launch_wipe_test.py` wants it too), then run again.
Do not edit the policy to make the tool pass without reading the table.

**4. The wipe.** Needs the backup of step 2 (a non-empty dump file made in the last 120 minutes: pass the path of the
dump just written), the server stopped and `players_online` empty. Any refusal prints one line and changes nothing.

```
sudo python3 -I /opt/chaos/repo/server/deploy/launch_wipe.py --execute \
  --confirm "WIPE $CHAOS_DB_NAME" --backup /var/backups/chaos-beta-final/<the dump>
```

`$CHAOS_DB_NAME` is the real database name (`set -a; . /etc/chaos/chaos.env; set +a` first). The wipe is one
transaction of `DELETE` and `UPDATE` statements with foreign key checks off: a failure rolls everything back and the
tool says so (exit 3). After the commit it resets `AUTO_INCREMENT` of the wiped tables (a failure there is a warning;
`players`, `chaos_bazaar_log` and `chaos_shop_purchases` keep their ids on purpose, the file says why). It saves the row
counts from before in `/var/lib/chaos/launch-wipe-<database>.json` (`--baseline FILE` for another place).

**5. What the tool does to the base tables** (the old step 5, now in the policy): characters and everything on them
(`players`, items, depot, inbox, storage, spells, deaths, name locks, VIP lists, guilds, wars, market), `players_online`,
the website's character rows (`znote_players`); houses stay with owner, rent paid, warnings and bids cleared and their
access lists and items deleted; `accounts` stays with premium time and coin columns set to 0 (only the columns this
schema has: `premium_ends_at`, `premdays`, `lastday`, `coins`, ...); `znote_accounts.points` set to 0;
`server_config` loses `chaos_season_%`, `chaos_worldbuff_%`, `chaos_community_override`, `chaos_leaderboard_reset`,
`chaos_pvp_season_done`, `chaos_tower_season_done` and `chaos_guild_siege_seen` (a cursor into a wiped table), and
`chaos_discord_season` is set to 0 (so the Season 1 start posts on Discord). Bans stay.

**6. Check.** The tool runs this itself at the end of `--execute` and exits 1 naming any mismatch. Run it again any time:

```
sudo python3 -I /opt/chaos/repo/server/deploy/launch_wipe.py --verify
```

It checks: 0 players, `players_online` empty, the accounts count and `chaos_beta_testers` count unchanged, every `keep`
and `partial` table at its row count from before the wipe (from the baseline file), every `wipe` table at 0, 0 coins
(`chaos_shop_coins` empty, coin columns of `accounts` and `znote_accounts.points` at 0), 0 owned houses, and the
`server_config` rows. Without the baseline file `--verify` skips the unchanged-count checks and says so. A second
`--execute` with a fresh backup is safe: same result. Then set `beta_config.lua` `enabled = false` (docs/LAUNCH.md
section 11).

Rehearse once on a restored copy before Wednesday: docs/LAUNCH.md section 7 "Wipe rehearsal" (the same tool with
`--db`, the game may keep running).

**7. Launch install.** Update the repository to the launch commit, set the Season 1 and PvP dates (section 5), put the
launch note into `server/data/patchnotes/`, run `install_all.py` (docs/LAUNCH.md section 4: dry run, real run, a second
run with 0 changes), remove every test-only file (docs/LAUNCH.md section 11, also any beta test characters' accounts),
start the server and read the log. Staff then make their characters on the website and set their group:

```
mysql "$CHAOS_DB_NAME" -e "UPDATE players SET group_id = 4 WHERE name = '<gamemaster character>';"
```

(group 5 or 6 the same way; god accounts also need `accounts.type = 5`, which the wipe kept). Then the dress rehearsal
of docs/LAUNCH.md section 13.

## 10. Staff schedule

**Owner decides** the names and hours. Recommendation: at least one gamemaster online whenever the beta is open, an
administrator reachable, and a developer on call for hotfixes. Roles are those of docs/GM_HANDBOOK.md.

| Slot (UTC-3) | Gamemaster (group 4) in game | Administrator (group 5) | Developer on call | Fixed events |
|---|---|---|---|---|
| Sat 15:00-19:00 | GM 1 | Admin 1 | Dev 1 | opening; world boss 15:00 |
| Sat 19:00-23:00 | GM 2 | Admin 1 | Dev 1 | guild siege 20:00; world boss 21:00 |
| Sat 23:00-03:00 | GM 3 | Admin 2 (reachable) | Dev 2 (reachable) | |
| Sun 03:00-09:00 | none in game; reports by webhook | Admin 2 (reachable) | Dev 2 checks the 06:00 restart log | world boss 03:00, 09:00; server save 06:00 |
| Sun 09:00-15:00 | GM 1 | Admin 1 | Dev 1 | |
| Sun 15:00-19:00 | GM 2 | Admin 1 | Dev 1 | world boss 15:00; invasion 17:30 |
| Sun 19:00-23:00 | GM 3 | Admin 2 | Dev 2 | world boss 21:00; closing at 23:00 |

The same grid for weekend 2. Group tests of section 7 are booked into these slots and announced on Discord a day ahead.
Every shift ends with a handover note: open reports, bugs found, players to watch.
