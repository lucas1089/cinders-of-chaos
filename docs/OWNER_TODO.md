# Owner to-do for launch

These items need the owner: a decision, an account, a key or a text. Everything else is in `docs/LAUNCH.md`.
Never put keys, passwords or tokens in the repo. They go in the server's env files or in GitHub secrets.

## Decisions

Item 6 of 2026-10-14 ("Decida tudo sobre o item 6"): the developers decided every pure game or design question below;
each is under "Decided" with its reason. Left here: what needs the owner's own answer or a real-world action.

- [ ] **Automatic daily update (O767), off until you turn it on.** Install the new admin app first (Config > Atualização do
  app), then tap Painel > Atualização automática > Ligar. The builds start 3 hours before the server save, the install
  goes in at the save (one restart), red CI skips the day, a failure rolls back and the Discord bot tells you. Shell
  fallback: `chaos-ctl.sh auto-update on`. Pushing a new sprite pair to `windows-assets` stays yours.
- [ ] **Bot detection policy (O722, docs/BOT_DETECTION.md part 5).** The code only reports (nothing bans or kicks). Decided 2026-11-22: no cavebot allowed, any external tool forbidden (`rumo.policy` = "forbidden"). Still open: which known tools the Windows scan should look for (`tools.list`, hashes made by staff); the monitoring notice for the website rules (a draft is in the doc, not published); and, after real players and a test account with a cavebot have run, whether the thresholds hold. The server needs a rebuild with src-patch 0093 and the client with base patch 0207 before the reaction and tool signals exist.
- [ ] **Launch date: on hold (owner, 2026-11-10).** "Leave the launch of the game open for now. We will solve everything we
  need first. Then we review the launch." Nothing in the game, the website or the promo material starts on, or names, a
  launch date: it all says "Coming soon" ("Em breve"). To set the date, change one line, `launch = "open"` in
  `server/data/scripts/chaos/launch_config.lua`, and run the commands of docs/LAUNCH.md "Launch date: on hold". The admin app
  has no button for it (Painel > Atualizar servidor puts the file on the server). Then write the real day in this list.
- [x] **Dates.** Confirmed 2026-10-29 (below); both beta weekends are over; the launch day itself is on hold (above).
  - **Confirmed by the owner, 2026-10-29:** Season 1 and PvP Season 1 start with the launch; one full wipe before it.
  - Open betas on the weekends of 31 Oct and 7 Nov. The beta is open, with no keys.
  - We plan to run the open beta from Fri 29 Jan 2027 14:00 to Sun 28 Feb 2027 23:00 (Brasília time, owner 2026-12-22,
    docs/BETA.md section 1).
  - Season 1 runs 13 weeks from the launch; done in `season_config.lua`. PvP
    Season 1 starts at the launch too (`battleground_config.lua`). Season 2 is planned for the day after Season 1 ends.
    The Chronicle's goal sizes assume the launch start (server/README.md "The Ashen Chronicle", "Goal sizes").
  - Patch notes come out every Wednesday.
  - Wipe: one full wipe between the beta and the launch (all beta characters and items). After the launch, permanent
    characters are never wiped; seasons are optional separate characters. The wipe is a tool now
    (`server/deploy/launch_wipe.py`, docs/BETA.md section 9): a root shell step on the VPS, no button in the admin app
    by design (stop and update around it: Painel > Servidor, Painel > Atualizar servidor). Its dry run lists the owner
    decisions (bans, referral links, coin gifts, build slots, bot holds, account storage, the peak online number):
    each is kept until you say otherwise.
- [ ] **The beta plan.** Who joins, the wipe before launch, coins and donations in the beta, the Season 1 start and
  the staff schedule: every decision is in [docs/BETA.md](BETA.md) (draft), each marked "Owner decides" with a
  recommendation. The go / no-go list for the beta, with owner and dev items: [docs/BETA_READINESS.md](BETA_READINESS.md).
- [ ] **A lawyer must review the new clauses.** Donation Terms section 7 (Season Pass, creator codes, Character
  Bazaar): its numbers are filled in now (pass 600 coins, creator 10%, Bazaar 10%, 14 days each); left
  `[REGRAS DE DIVULGAÇÃO DO CRIADOR]` and the review itself (docs/legal/README.md "Placeholders" and "Check" item 17). It
  must be reviewed before the Bazaar and creator codes are switched on for players. The Terms' new helper sentence
  (section 6) and the pack prices go to the same review.
- [ ] **Beta Tester title (built 2026-10-29, a check).** `beta_tester.lua` records the accounts that log in during the
  two beta weekends and keeps them through the wipe (`chaos_beta_testers`, kept by the wipe policy of docs/BETA.md section
  9). At launch the accounts get the cosmetic title "Beta Tester" when the beta switch is off. Make sure the beta server
  has the commit from the first weekend (admin app: Painel > Atualizar servidor > Aplicar e reiniciar; shell fallback:
  `chaos_update.sh`). At launch set `beta_config.lua` `enabled = false` (docs/LAUNCH.md section 11; the admin app has no button for
  that file, the Modo beta card is another switch, the weekly limits). Then log in with a beta account and look at `!title`.
- [ ] **Creator applications (built 2026-10-29).** Creators apply on the site (page Creator Program, a form for a logged
  in account). Staff read them on the site, not in the admin app: Creator Codes page > Administration > Applications
  (Approve or Reject), then create the code in the form above it. Shell fallback:
  `SELECT id, character_name, platform, channel_url, hours_week, viewers_avg, followers, status FROM chaos_creator_applications WHERE status = 'new' ORDER BY id;`.
  The Discord link on that page shows when `CHAOS_DISCORD_URL` is set in `site.env` (the invite item below).
  The launch window pays 15% instead of 10% for 30 days from the launch: tell the lawyer (item above), Donation Terms
  section 7 names 10%.
- [ ] **Referral link.** Set `shareUrl` in `server/data/scripts/chaos/referral_config.lua` to
  `https://<site>/register.php?ref=` once the domain exists, so the client shows the link too.
- [ ] **Character Bazaar cron.** Add the cron line of `website/README.md` "Character Bazaar" on the live site.
- [ ] **Town scars of the Chronicle (a check, not a decision):** the decoration sets (`chronicle_config.lua`
  `town.sets`) go on free tiles around the capital's temple (Cinderhold, town 2, since 2026-10-15). Look at them in game after `/chronicle complete`
  on a test server, and the three portals in the temple's upper hall; set `town.anchor` if they land badly. Optional
  ground swaps (`swaps`) need ground ids of the map.
- [ ] **Main city Cinderhold, the hub stalls and the temple's portal gallery (a check, not a decision):** after a
  restart, take the great purple teleport north of Cinderhold's temple (one since O386): the market of the teleport room holds the
  Oracle, the Keeper of Trials, Archivist Maelis, the faction NPC, the Loot Buyer, the Material Broker, the Gambler,
  Iselde Varrow, Osric and the five service NPCs in the stalls where the base NPCs stood (2026-10-22: the Halls of
  Services are gone). Along the temple's south wall, the portal gallery holds every portal of the old halls, each with
  its destination in orange letters. The Great Brazier moved to Cinderhold. server/README.md "Hub NPC booths" and
  "Temple portal gallery". A new character should leave the tutorial
  island in Cinderhold. Optional for existing characters: `server/tools/migrate_home_town.py` (server/README.md "Main
  city").

- [ ] **Stash prices (review, optional).** The depot is retired (O316, 2026-10-29): the Depot Tab categories left the
  store, and `pact_config.lua` `store.storage` marks the depot and extra stash tabs as retired. The store sells Stash
  Slot Expansion 50 (4 for 180), ten affinity tabs (Orbs and Gems 200; Supplies, Keys, Weapons, Armor, Jewellery,
  Materials and Creature Products 150; Collectibles 100) and Remote Stash Deposit 400. The table and reasons:
  docs/PRICES.md "Stash room (O316)". `cd server && luajit tools/store_model.lua --check` holds them. Nothing is open
  but the numbers, if you want other ones.

- [ ] **Conquest Tokens: review the prices and the income** (`server/data/scripts/chaos/conquest_config.lua`, server/README.md
  "Conquest Tokens, the Conquest vendor and bad-luck protection"). Target: a chosen item in 1-3 weeks of dedicated play
  (about 1,800 tokens a week), 3-6 weeks casual (about 360 a week). Now: monster uniques 600 + 1.5 x level, boss uniques
  1,000 + 3 x level, set pieces 900 + 1.2 x level, raid uniques 2,400 (Crown 3,600), Ascended uniques 4,200 (Signet 5,400);
  Omen Key of a chosen kind 150, attune 40, Ascended Shard 300; refinement 60 + 60 x the new rank, up to Legendary.
  Only the numbers are left for the owner; the design questions are under "Decided".

### Two beta switches (do not mix them up)

- `server/data/scripts/chaos/beta_config.lua` `enabled`: the **beta starter coins** (500 free coins per account) and
  the Beta Tester record. No admin app button. It is `true` today. **It must be `false` at launch**, before the first
  start. Check: `grep -n "enabled" data/scripts/chaos/beta_config.lua`. docs/LAUNCH.md section 11.
- `server/data/scripts/chaos/beta_mode_config.lua` `enabled`: **beta test mode**, which lifts the weekly and daily
  gameplay limits. Admin app: tab Comandos > Ações rápidas > Servidor > card Modo beta (testes) > Ver / Desligar (or Desligar e
  reiniciar). The repo copy is `false`. **It must be `false` at launch too.** Shell fallback: `chaos-ctl.sh beta-mode off`.

### Open owner decisions before launch

Claude does not change these. Each names the two places that disagree.

1. **maxPlayers.** 400 at launch in docs/LAUNCH.md (lines 97, 113, 575), docs/BETA.md section 2 and the "Decided" note
   below. docs/BETA_READINESS.md B6 and L5 say 400 failed the load test with packs on a 4 vCPU 2.1 GHz box and the cap is
   the owner's call. A run at 300 and 400 bots on the real host settles it.
2. **Creator share.** The Donation Terms section 7 (docs/legal/donations.en.md and donations.pt-BR.md) say 10 % and name no
   launch bonus. `creator_codes_config.lua` pays 15 % for 30 days from the launch (`launchBonusPct`). Section 8 of the same
   terms lets offers and coin prices change, but it does not mention creator shares. So the text does not cover the
   bonus: it is a real mismatch. Ask the lawyer to cover a temporary bonus, or set `launchBonusPct = 0`.
3. **Wipe after launch.** Terms of Use section 7 and Donation Terms section 8 allow a later full wipe with at least
   [PRAZO DE AVISO DE WIPE] days of notice. README.md and this file say permanent characters never wipe after the launch.
   Pick one: drop the clause, or keep it and soften the promise.
4. **Founder Pack.** Open in ROADMAP.md (O322) and docs/PRICES.md "Open questions for the owner": the Starter
   coin pack (R$ 14,90, 500 coins) buys the first pack of 499; four weeks (to 18 Dec 15:00, README.md "Datas") is a
   proposal; is half the pack price the right chargeback limit.

## Accounts and services

- [ ] **Domain.** The site address must be `https://...` (`CHAOS_SITE_URL`).
- [ ] **Hosting with DDoS protection** for the game server, the website and the database.
  - Researched options, prices and three setups (budget, recommended, premium): [HOSTING.md](HOSTING.md) (2026-10-12).
  - Required: the database (MariaDB) on a local NVMe or SSD of the game server's machine, not a network or shared
    disk (decided 2026-10-12; `innodb_flush_log_at_trx_commit` stays 1). Each autosave step's COMMIT waits for the
    disk flush on the game loop: a slow shared disk gave 0.3-0.8 s freezes. Steps: [LAUNCH.md](LAUNCH.md) section 2.
- [ ] **2 or 3 gateway VPS** with DDoS filtering in front of the game server, a DNS name with one A record per
  gateway, and a backend IP that was never public. Steps: [LAUNCH.md](LAUNCH.md) "Gateways and DDoS".
- [ ] **SMTP** for website mail: account recovery links and the website 2FA codes. Get an SMTP relay with TLS (port
  587) and fill in `site.env`: `CHAOS_SMTP_HOST`, `CHAOS_SMTP_USER`, `CHAOS_SMTP_PASSWORD` (in single quotes) and
  `CHAOS_MAIL_FROM` (e.g. `no-reply@<your domain>`). `CHAOS_SMTP_PORT=587`, `CHAOS_SMTP_TLS=starttls` and
  `CHAOS_MAIL_FROM_NAME` are already set. Add SPF, DKIM and DMARC for the From domain. Then run
  `website/install_site.sh` again. Steps: website/README.md "Mail".
- [ ] **reCAPTCHA keys:** `CHAOS_RECAPTCHA_SITE_KEY` and `CHAOS_RECAPTCHA_SECRET` in `site.env`.
- [ ] **Discord invite link** for the website and the client.
- [ ] **Discord webhooks** for the game's announcements (no bot, no token): in Discord, Server Settings > Integrations >
  Webhooks > New Webhook, create one per channel: records and realm firsts, bosses (world boss, Ascended, Cinderheart),
  players (levels 500 and 1000), announcements (season start and end), server status (up, daily restart, down), Character
  Bazaar; copy each URL. Then, in the admin app (nothing to type on the VPS): tab Comandos > Ações rápidas > Discord e pagamentos > card Discord
  (anúncios do jogo) > paste each URL > Salvar; then Ativar; then Testar (204 = ok). The URLs stay on the server in
  `/etc/chaos/discord.env`, never in the repository. Details and the shell fallback: docs/LAUNCH.md "Discord announcements".
  The invite link above (`CHAOS_DISCORD_URL`) also shows on the downloads page.
- [ ] **Payment accounts:** Mercado Pago (Pix, a Pix key in the account) and PayPal Business, each with an app and a
  webhook. Then, in the admin app (nothing to type on the VPS): tab Comandos > Ações rápidas > Discord e pagamentos > card Pagamentos (doações) >
  Estado (copy the two webhook URLs into the panels) > paste each key > Salvar > Ligar Pix / Ligar PayPal > Ativar worker >
  Testar. PayPal Sandbox first, then Live. Fill in the legal texts first. Step by step in Portuguese, with the test
  donation and its refund: [docs/PAYMENTS.md](PAYMENTS.md).

## Keys

- [x] **Signed updater key ceremony.** Done 2026-10-20 (docs/LAUNCH.md "Client updates"). Generate the Ed25519 key offline and keep the private key off the server. See `docs/LAUNCH.md` "Client updates".
- [ ] **Official client key.** Set the GitHub secret `CHAOS_CLIENT_KEY` and the matching server env value. See server/README.md "Client guard". The GitHub secret exists (the `winpkg-110` release notes: built with the official key); the server env value is not provable from the repo.

## Texts

- [ ] **Bot review privacy line:** a lawyer should review the new suspicion-score sentence (EN and PT) and its 30/90-day
  retention, with the other legal texts.
- [ ] **Legal texts:** terms of use, privacy policy and donation terms. Drafts in Portuguese and English are in
  [docs/legal/](legal/README.md) and on the website (footer, account creation checkbox, donation page). Left for the
  owner: fill in the placeholders (name, CPF or CNPJ, contact and DPO e-mail, city, providers, prices, notice periods,
  minimum age), have a lawyer review the texts and the "Check" list of docs/legal/README.md, then run
  `website/install_site.sh` again. Donations say they are voluntary before and after payment (the site sends no mail
  after a donation).
- [ ] **Moderation record period:** pick `[PRAZO DOS REGISTROS DE MODERAÇÃO]` (Privacy Policy section 4) and set the
  same number of days in `server/data/scripts/chaos/moderation_purge_config.lua` `days` (default 730 = 2 years). The
  daily purge is built (server/README.md "Moderation record purge").
- [ ] **Rules page on a site installed before 2026-10-14:** the installer adds the Rules page once and never
  overwrites it. Paste lines 2.2 and 7.4 (the helper, 2026-10-14) and, if installed before 2026-10-12, 7.9 (chargeback
  fraud) of `website/setup/rules.bbcode` in Admin Panel > Pages > Rules.

## On the live server

- [ ] Machine timezone `America/Sao_Paulo`. Admin app: Comandos > Ações rápidas > Sistema (VPS) > Saúde e espaço > Ver fuso horário, then Ajustar para São Paulo, then restart the game (Painel > Servidor): a running process keeps the old zone. Shell fallback: `chaos-ctl.sh timezone`, `chaos-ctl.sh timezone set` (O439). Weekly resets, events, Season 1, the Founder Pack, the creator launch bonus and the 06:00 save use server time.
- [ ] Before the first start of the launch server: admin app Comandos > Ações rápidas > Servidor > Conferir lançamento > Conferir (shell fallback: `chaos-ctl.sh launch-check`). No `FAIL` line (O440).
- [ ] Bugs and suggestions from players: update the VPS repository (admin app: Painel > Atualizar servidor), recompile the app once, then read them in Painel > Bugs e sugestões > Atualizar > Copiar tudo and paste the list to Claude (docs/ADMIN_APP.md; shell fallback: `chaos-ctl.sh feedback`).
- [ ] `expose_php = Off` in php.ini.
- [ ] The nginx server block, the `limit_req_zone` lines and `fastcgi_param HTTPS on` from website/README.md "Web server".
- [ ] No `mock` provider in `payments.env`.
- [ ] Behind a proxy, pass the real client address through to PHP. The register limit and the login lock use it.

- [ ] **Game server as the system user `chaos`, not root** (the server log of the tester run 2026-10-27 says "executed as
  root user"). Admin app: update the checkout first (Painel > Atualizar servidor > Aplicar e reiniciar), then Comandos >
  Ações rápidas > Sistema (VPS) > card "Servidor como usuário chaos" > Ver (it should show "roda como root"), > Corrigir (nothing restarts),
  then at a quiet moment "Corrigir e reiniciar (5 min)" (players are warned and disconnected; the server saves) or Painel >
  Reiniciar em... . After it: Ver shows "Tudo certo", the log has no "executed as root user" after the new start, log in
  with the client. The app needs recompiling once for the card. Shell fallback, as root on the VPS (the same commands, the
  paths of the live kit):
  `/opt/chaos/repo/server/deploy/chaos-ctl.sh server-user status`, then `... server-user fix` (or `... server-user fix
  --restart 300`), then `... server-user log`. To go back: `... server-user rollback` and `systemctl restart chaos-server`.
  Do not edit `User=` by hand to the owner of `/opt/chaos-trial` (that was the old step and is root). server/README.md
  "Server user (O271)".

## Decided

- Candlemarks (2026-10-15, server/README.md "Candlemarks"): the name stays Candlemarks (not "Vigil Coins": "Vigil" is
  the Vigils auras and the Vigil faction). Every online character earns 1 per 30 minutes, idle or not, into the
  account's balance; at most 2 characters per IP (the earliest logins). Prices as built, about 2.5x an active-only
  design because idle time counts (one character 4 hours a day: 56 a week; everything at the weekly caps: about 430):
  pocket boss charge 15 (3 a week), Orb of Grafting 30 (1, stays), Unmaking 12 (3), Tempering 8 (5), 2 Whetstones 8
  (5), Flawed gem 8 (5), Chipped gem 3 (10), 3 Awakening Orbs 5 (10), Ember Orb 10 (5), Crown Orb 25 (2), 10 Rune Shards 5 (5), supply
  bundles 3 / 5 / 8 (5 a week in all), and two cosmetics of our own, once per account: Candlelight
  Name 120, Tallow Labels 100. (Candle Seal, a kill effect, removed O723.) Purchases only next to Osric the Chandler at the temple (the window works anywhere). No
  daily cap. The idle kick is raised to 1440 minutes (`patch_base_idle_kick.py --minutes N`). The rested vial and the
  bounty / kill task reroll offers light up when those APIs exist.

- **Conquest Tokens (2026-10-15).** Tokens stay per character: alts already get the experience catch-up, and no mule can
  funnel tokens. Season characters keep their own (a season character is a character of its own). Bad-luck protection
  stays per group, not per item. No repair for items ruined by the old Orb of Ruin: no live server yet, so none exist.
  The cheap low-level unique prices stay (about 2 weeks for a casual, kept for new players). The world boss
  participation unique roll and the rift chest unique roll are now under bad-luck protection too.

- **Pocket bosses (2026-10-15, owner delegated to the developers; server/README.md "Pocket bosses").**
  - 60% experience and 60% loot in every pocket (world, island, raid), kept.
  - Level floors for the open-world bosses' pockets kept: island 250, raid 150, Moloveth 250 (world bosses: the event's 300).
  - Every one of the 25 random raid bosses keeps its pocket; the Boss Spawns window lists the raid bosses by pocket level,
    then name (`pocketboss_config.lua` `sortSpawns`), and shows "Pocket: level N+" on rows without a level of their own.
  - No Ashen Sepulchre pockets (open any time, its loot is the weekly lockout).
  - The one-hour no-stacking record is kept in `chaos_pocketboss.event_at`, so a restart keeps it.
  - Multi-client characters may open pockets; each spends its own charges.
  - Still to measure live: the island and raid bosses' health and damage scaling (guesses until then), the charges (3 a day),
    the tokens (3 / 2 / 1) and the time limits.

- **Time-friendly progression, store and dungeons (2026-10-15, standing rule "follow your recommendations").**
  - Class unlocks are no longer sold: the store's "Classes" category (500 coins each) is removed; the Necromancer, Monk
    and Templar unlock for the whole account at level 200. Nobody had bought one, so nothing to refund. No quest path was
    built (the code supports a `quest` method if wanted later).
  - Stamina is not sold: the Stamina Refill (40) and the Stamina Extension (8) are removed. The Novice Pack's 5 Stamina
    Extensions (40) became 100 Supreme Health Potions (30); the pack stays at 250 coins (worth 355). Owned extensions keep
    working; the level 100 kit still gives two.
  - Dungeons: a 5 minute cooldown after a failed run (`Chaos.dungeons.failCooldownSeconds`), 15 after a clear.

- **Decided 2026-10-14 (owner delegated, "Decida tudo sobre o item 6"):**
  - **The Ashen Chronicle, Season 1 text: approved after an edit**, because the draft had a few slips: ash that "melts",
    "colossi" for the Five (only Vharok is one), the "weekly raid" in the story, the city's wardens mixed with
    Varkhul's, "as cinzas se erguem" (rise) for "lift". Fixed in `chronicle_text.lua` (EN and pt-BR, more natural
    Brazilian Portuguese: "veio de brasas", "quantas vezes for preciso", "se dissipam", "se reergue"); the codex and the
    wiki are regenerated.
  - **The Chronicler is Archivist Maelis** (one name, not a second keeper), because she already keeps the realm's
    ledger in ink mixed with ash (lore_data.lua) and already answers "chronicle": the intro names her, pt-BR says "a
    Cronista", and she answers "cronista" too.
  - **Chronicle goal sizes** (`chronicle_config.lua` `chapters.s1`): I 250 characters to level 300 + 1,200 rifts of
    tiers 1-5; II 20 world bosses + 1,200 rifts of 6-10; III 180 Omens + 600 rifts of 11-14; IV 12 Sepulchre clears + 30
    Ascended; V 10 Cinderhearts + 80 characters to 600 + 6 invasions. Because pack combat and 100-300 online made the
    old ones hours (chapter I) or weeks (40 raids, 10 invasions): now each chapter takes days, the arc about 37 days at
    150 online, 50 at 100, 28 at 300. The arithmetic: server/README.md "The Ashen Chronicle", "Goal sizes".
  - **Chronicle areas placed by the install**, because nobody should edit the map by hand: install step `contentareas`
    places the Breach (14910, 15140, 7; moved 10 east of its cell to keep 10+ tiles from cinderglass_sanctum), the
    Ossuary Stair (15100, 15140, 9) and the Memorial plaza (14800, 14800, 7) at their plan origins, idempotent,
    refusing taken tiles; `at` is set to those origins (a test checks it). Tried on a copy of the base map: placed,
    and a second run changed nothing.
  - **Gates in the capital's temple** (Cinderhold, town 2, the main city since your request of 2026-10-15; they were
    in Mirewake's hall before), in its upper hall on floor 6 (the stairs of the temple's two side rooms lead there):
    Breach 32362, 32240, 6; Ossuary Stair 32358, 32240, 6. On 2026-10-16 both gates and the Memorial's portal moved to
    the Halls of Services' portal rooms, and on 2026-10-22 to the portal gallery at Cinderhold's temple (server/README.md "City portals"). The Chronicle's scars are around that temple, every new character's home town is
    the capital, and the hall is off every walking line (checked on the base map: plain floor, every other tile of
    the hall still reached from both stairs). The hunt teleport room is one step away: its great purple teleport stands 5
    tiles north of the temple (two until O386) (server/README.md "Main city"). Found in passing: the Memorial's action ids 47930-47933
    were the hunt teleports' block; moved to 47940-47944.
  - **Helper rule** (Rules 2.2 and 7.4, the Terms section 6 EN / pt-BR, the wiki's rules guide, docs/GM_HANDBOOK.md
    3a and 4): "The official client's helper (healing, spell rules, auto rotation, targeting) is allowed while you
    play. Leaving it running for hours with nobody at the keyboard counts as botting (7.4)." First time a warning, then
    the 7.4 ladder. A gamemaster counts a case only with an hour of unattended signals, a missed presence check and no
    answer to them within 5 minutes; no escalation needed below a 30-day ban. Because the proposal was sound and GMs
    had no rule to apply.
  - **Presence check failure stays "log"** (`antibot_config.lua` `failAction`), because a check is one signal and
    can fail for someone who stepped away for a minute; staff decide with the bot review (no automatic punishment).
  - **Prices:** the sheet and the reasons are [docs/PRICES.md](PRICES.md). Coin packs 100 / 250 / 525 / 1100 / 2875 /
    6000 coins for R$ 9,90 / 24,90 / 49,90 / 99,90 / 249,90 / 499,90 by Pix (US$ 1.98 ... 99.98 by PayPal,
    `brlPerUsd` 5), Starter 500 for R$ 14,90; one coin about R$ 0,10. Classes **free at level 200, not sold** (500 coins or level 500 until 2026-10-15)
    (the store is a shortcut, never the only way in). Season pass 600 (600 back by play since 2026-12-08, at most 150 a week), packs 500 / 1500 / 2500. Loot Bag
    250, Auto Seller 400, Rarity Autoloot 300, pouches 200 / 150, Everfull Ration 100 (per-character items, cheaper for
    alts). Bazaar fee 10%, creator share 10%, referral main reward at level 250. Cosmetics, the Pact, premium, boosts,
    supplies, runes and services kept. The Donation Terms tables (EN, PT) are filled in.

- Item prices (owner, 2026-10-14; server/README.md "Item prices"):
  - Kept as built: plain equipment at 31% of its old NPC price (the gear scale), rolled copies x1.5 to x24 by rarity (1, 1.5, 3, 6, 12, 24) and
    up to x1.75 by item level; Divine is the top tier; currency, keys, 25 base quest items
    (`server/data/items/item_price_rules.csv`), store items and the profession materials not sold to NPCs.
  - Wandering Merchant's Orb of Gilding: 250,000 (was 60,000; "Ok"). Every plain equipment price is capped at 30,252
    so neither Gilding nor his Orb of Fate on a plain copy pays off at item level 150 (tested).
  - Uniques are not sold to NPCs ("faça o que você recomendar"): reason "unique: salvage or market". The Auto Seller
    never sold them.
  - Crafted equipment: floor 20% of its materials (was 40%), at most an hour of hunting gold at its level band; the
    inferniarch weapons (14.9M before) are at the 30,252 cap now. Non-equipment crafts stay worth at least their
    materials.
  - The unspawned base staff NPC that sold gear for 1-720 gold has its buy prices raised to twice the sell price.

- Staff rules (2026-10-12): the recommendations of docs/GM_HANDBOOK.md, now its rules. Groups: gamemasters 4, one or
  two administrators 5, owner and lead developer 6. Staff give nothing to players; refunds through an administrator.
  The ladder (over 90 days) is on the Rules page; mutes at most 24 h, bans of 30 days or more and permanent bans by an
  administrator (enforced by the admin panel). Appeals on Discord to an administrator who did not give the penalty.
  Self-reported bugs never punished; rewards case by case. Escalation levels 1-4 as in the handbook.
- Moderation records (2026-10-12): purged daily after a configurable period (`moderation_purge_config.lua`); records
  behind an open report, an active ban or a ban that ended less than 30 days ago (appeals) are kept.
- Existing accounts and the terms (2026-10-12): the website asks every account without an acceptance of the current
  texts at its next login (the same checkbox and row as sign-up, no IP); the game shows such an account a notice with
  the link at login (the client login is not held).
- Pact experience and season characters (owner, 2026-10-13: "Ok"): season characters get no Pact experience, as
  with World Experience (`pact_perks.lua`).
- Auto Seller rarities (owner, 2026-10-13: "Deixe o jogador configurar o autosell por raridade"): each character ticks
  the rarities the Auto Seller sells: Common, Uncommon, Magic, Rare, Legendary, Divine (seven rarities since 2026-10-18,
  item 87). Default Common and Uncommon on, the rest off. Uniques never.
- Auto Seller commands (owner, 2026-10-13: "Tire os comandos do autosell e coloque no topmenu"): no `!autosell` and no
  Info & Services page; the Auto Seller window is in the top menu (Economy > Auto Seller): Sell all with its 30 s
  countdown, the last sale, the rarity checkboxes, the corpse list.
- Chargeback fraud (2026-10-12): coins taken back, what they bought removed, the account locked until the dispute is
  settled; fraud again: permanent, by an administrator (GM handbook ladder, Rules 7.9, Donation Terms section 6).

- Sprite pair 16 (mount rider seats): approved and pushed to `windows-assets` (1cae7c3).
- Sprite pair 17 (achievement wings): approved and pushed to `windows-assets` (854d34c).
- Sprite pair 24 (themed sets, rift rank variants, pack and large effects, bigger guardians): approved and pushed to
  `windows-assets` (407ad9b6, 2026-10-13). Its switches are on since 2026-10-13 (pair 24 at 407ad9b6; owner: "pode
  ligar todos os switches"): `ChaosThemeArt.PAIR24`, `ChaosPackFx.PACK_FX`, `ChaosBigFx.BIG_FX`, rift
  `looks.variantsOn` and `looks.bigGuardiansOn`. The 18 themed transmog sets: 12 in the store's weekly rotation, 6
  prestige achievement rewards (2026-10-13, prices above).
- Rift atlas: the orb nodes stay cut about 3x (a full Hall atlas with Lone Ember lands at about 10.6x hunting orbs).
- Lone Ember and Fleeting Sanctum raise gold and item rolls, not orbs: kept.
- Guild boss orbs (3 Upheaval + 1 Fate per participant): kept.

- Crafting: when a removal fails partway, the craft gives back what that attempt took, and gives no item. This is already implemented, see server/README.md "Base crafting script".
- Rift density (2026-10-12): orbs per hour stay as they come out of the new density (tier 15: 4-5 runs an hour, up
  to +34% orbs for very fast runs). The chest orb rates are not cut.
- Instance limits (2026-10-12, server/README.md "Instance limits"): kept as built. The raid's 150 minute session, the
  Infinity Tower's 60 minute run (raised to 120 minutes on 2026-11-11, O507), the 30 minute cap of the base lever boss rooms, and the 1 hour dungeon cooldown for
  a relog inside a dungeon.
- Class looks pair 19 (2026-10-12): approved and pushed to `windows-assets` (b36204f2); the six new class looks go live
  with the switch in `class_looks_core.lua`.
- maxPlayers (2026-10-12): 300 for the beta (`prod_config.py --max-players 300`), 400 at launch (the default). Open again: see "Open owner decisions before launch".
- Database disk (2026-10-12): MariaDB on a local NVMe, not `innodb_flush_log_at_trx_commit = 2`. Hosting requirement
  in [LAUNCH.md](LAUNCH.md) section 2.
- Base upgrade-slot check (2026-10-12): once a second per player in 12 groups, and at once on an equip or unequip
  move, instead of every 100 ms (server/README.md "Game loop stalls").
- Owner outfits pair 37 (2026-10-22): on `windows-assets` (1020d51c), switch on (client/MANIFEST.md "Owner outfits
  (pair 37)"). Left: PLACEHOLDER prices (750 a moon outfit, 300 a costume, `server/data/lib/chaos_pack37_looks.lua`);
  say where the outfits came from if you know (credited as "source pack unnamed"); no pizza outfit was on the Drive, so
  send it if you have one; the folders "obd_all_in_one_folder" and "OBD_o/outfits" were not opened; look at the moon
  set in game (it floats about 10 px when standing, by design of the art).
- Owner art pair 26 (2026-10-15): pair approved and on `windows-assets` (50645056), switch on (client/MANIFEST.md
  "Owner art"). Left: the store wings carry PLACEHOLDER prices of 250 each (`server/data/lib/chaos_owner_art.lua`); check
  the mapping of the looks in game (server/README.md "Owner art (pair 26)"), Ossivane's in particular; send again the small files the
  download could not save (fire medusa sheet, outfit sheets 2852 / 2719 / 2727, fifth_1, the two filth sheets).
