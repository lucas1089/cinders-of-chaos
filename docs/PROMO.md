# Promotion plan and material (beta and launch)

For the owner. What is ready, what to record, what to post where, and when. Times: UTC-3.
Ready-to-paste post texts are in pt-BR and en. Related: docs/BETA.md (the beta itself), docs/LAUNCH.md, website/README.md
"Promo kit", "Streamer kit" and "Media kit".

## 1. What is ready

| What | Where | Made by |
|---|---|---|
| Beta and launch square posts, beta story, 7 class cards, forum banner and signature | `website/overlay/plugins/chaos/assets/promo/`; the media kit zip, folder `social/` | `website/tools/gen_promo_kit.py` |
| OBS overlays, Twitch panels, social banner 1500x500, offline screen, YouTube thumbnail template, Discord icon | `.../assets/streamer/`; media kit `streamer/` | `gen_streamer_kit.py` |
| Server list banners, social share image, class and feature images | `.../assets/img/`; media kit `art/` | `gen_site_art.py` |
| Media kit zip with a fact sheet (pt-BR, en) | `<site>/press/`, linked from the Creators page | `gen_media_kit.py` at install |
| Web trailer (1280x720), 3 shorts (720x1280) and 8 screenshots for the front page, pt-BR and en | `.../assets/media/`; shown on the front page, `og:video` in link previews (O425) | `gen_site_media.py --build` from the montages and clips |
| 10 looping mechanics clips (960x540, muted, 7 to 8 s) with posters for the front page section "The game in action" | `.../assets/media/clip-<id>.mp4` (planned, O687: not recorded yet) | `tools/ci/clip_tour.sh` records them, `gen_site_media.py --build-clips` encodes them (website/README.md "Mechanics clips (O687)") |
| News page "Novidades" (the changes by week, pt-BR and en) | `page?plugin=chaos&p=news`, a block on the front page (O687) | `gen_changelog.py` from the patch notes and `website/tools/changelog_source.json` |
| Creator program, creator codes, referral link | site Creators page; game | O320, referral |
| Trailer 60 s (16:9 and 9:16), class short, world short (pt-BR, en) | built on demand, not committed (too big); see below | `website/tools/gen_promo_video.py` |

The `dates` field in `website/tools/promo_source.json` supplies the poster dates.
Its `beta_label` adds "Data prevista" / "Planned date" over the beta date while it is not final.
Since 2026-12-14, the beta posters have shown the planned start time of 29/01/2027 15:00 (Brasília).
The owner moved the opening to 14:00 on 2026-12-22, so the posters need a new build with the new time.
The launch date line follows `launch_config.lua` and reads "Em breve" while the launch is open.

Not in the repo: gameplay footage and screenshots. They need the real client. Sections 3 to 5 say what to capture.

The videos are drawn from the real map with the game's own sprites, not recorded: the Cinderhold area, dense hunts, an
underground floor, a boss lair with a party of the seven classes and a player clash, with a camera pan, embers, rain, captions in
the poster font and the game's own music, cut on the beat. Regenerate (about 10 minutes, needs ffmpeg, an installed server
folder and the sprite pair; the map is read once for a minute):

    python3 -I website/tools/gen_promo_video.py --server SERVER_DIR --pair PAIR_DIR --out OUT_DIR [--stills DIR] [--only TEXT]

It writes `trailer-1920x1080.{pt-BR,en}.mp4`, `trailer-1080x1920.pt-BR.mp4`, `short-classes-1080x1920.{pt-BR,en}.mp4` and
`short-world-1080x1920.pt-BR.mp4`, each under 40 MB. Scenes are chosen automatically; `--list-scenes` prints them and
`--scenes FILE.json` moves any of them. These cuts have no spell effects, no fights and no animation (creatures stand still), so
the gameplay cuts of sections 3 and 4 (spells, combos, loot beams, the passive tree, a Rift run, the Infinity Tower, a raid, Arena)
still want real recorded footage. Replace the matching shots with it when it exists.

Recorded gameplay (2026-11-05): a 64 s reel and nine raw clips (1920x1080, 30 fps) from the real Linux client on a local test
server: title screen, character list, Cinderhold temple, Mystic, Warrior and Thief hunts with their spells, a Ranger against a
lair boss, the top menu, the passive tree and the spellbook. Not committed (size). How: the release's server package with
`CHAOS_TEST_ACCOUNTS=1`, a client built as client/LINUX.md says (public dev keys, so it logs in to a local server), Xvfb at
1920x1080 and `ffmpeg -f x11grab`; spells on the action bar F4 to F8, a GM character teleports and summons packs.

### Recorded montages (O418, 2026-11-06)

14 videos cut from real client recordings, pt-BR and en each: `trailer-1920x1080`, `trailer-1080x1920` (59 s) and the
shorts `short-classes` (all 7 classes, 25 s), `short-boss` (18 s), `short-rift` (20 s), `short-tower` (22 s),
`short-arena` (18 s), 1080x1920. Not committed (about 350 MB). Captions, logo burn and end card as above; music: the
region tracks of game_chaosmusic. The own name is hidden by streamer mode; the other characters on screen carry in-world
names, never "Test".

    python3 -I website/tools/gen_promo_montage.py --clips CLIP_DIR --out OUT_DIR [--only short-arena,...] [--check]

Clips it needs (1920x1080, 30 fps, character near the centre): `temple_s` (temple walk), `mystic_s`, `warrior_s`,
`thief_s`, `ranger_s`, `monk`, `necro`, `templar` (a hunt per class, spells F4 to F8), `09_ui_tour` (passive tree at
6.7 s), `rift_s` (a tier 5 Rift), `tower_s` (Infinity Tower), `boss_s` (a world boss), `arena_s` (a 1v1 from the queue,
fight from about 9 s). `--check` says when a segment runs past its clip. Picture crops: CROP and FULL in the tool.

## 2. Recording setup

- Client: Windows client, window 1920x1080, UI scale 100%, graphics options at the highest.
- Cinema mode hides every panel, the chat and the top bar. Streamer mode hides private messages and names (O411).
  Hotkeys: Ctrl+Shift+H cinema mode, Ctrl+Shift+S streamer mode.
- Use a GM or test character with gear of the scene's level. Never show real players' names without their consent.
- OBS: 1920x1080, 60 fps, CQP 18 to 20, MKV, remux to MP4 after. A second scene cropped 1080x1920 for vertical video
  (game at the centre, captions above and below).
- Sound: game sound on, music on (O408), no voice. Music for videos: only the game's own tracks (own work, see
  docs/CREDITS.md). No commercial music.
- Auto screenshots (O411) catch level ups, boss kills and legendary drops while recording.

## 3. Trailer, 60 seconds

| Time | Picture | Text on screen (pt-BR / en) |
|---|---|---|
| 0-4 | Black, embers rise, the logo burns in | |
| 4-10 | Slow pan over the first town at dusk, rain on | "O mundo não acabou. Ele quebrou." / "The world did not end. It broke." |
| 10-18 | Seven quick cuts, one per class, each casting its signature spell | "7 classes. 14 ascensões." / "7 classes. 14 ascensions." |
| 18-24 | The passive tree opening, a keystone taken | "Monte sua build." / "Make your build." |
| 24-32 | A big pack pulled and cleared, loot beams, a legendary drop | "Loot que importa." / "Loot that matters." |
| 32-40 | A Rift run, then the Infinity Tower floor counter climbing | "Rifts. Torre Infinita." / "Rifts. Infinity Tower." |
| 40-48 | A raid boss fight with a full party | "Raids e chefes de mundo." / "Raids and world bosses." |
| 48-54 | Arena 3v3 and a battleground clash | "PvP quando quiser." / "PvP when you want it." |
| 54-60 | Logo, "BETA ABERTO", site, PC | "Grátis. Para PC." / "Free. On PC." |

Cut on the beat of the boss track. Captions in the game's display font (the poster font). Export 16:9 and a 9:16 cut.

## 4. Short videos (15 to 30 s, 9:16)

One a day from 9 days before the beta. Hook in the first second, caption on screen, the site at the end.

1. "Escolha sua classe": seven classes in seven seconds each, the class card (classes/) at the end.
2. The Elementalist clearing a whole pack with one combo.
3. The Beastmaster: the wolves do the work.
4. The Necromancer Bone Lord army growing.
5. A legendary drop with the loot beam, slow motion.
6. The passive tree: from empty to a full build in 15 s (fast forward).
7. "Morri para isso": a world boss wipe and the comeback.
8. The Infinity Tower: floors 1 to 30 sped up.
9. A guild war or battleground clash, best moment.
10. Arena 1v1 best moment.

Captions: pt-BR first. Hashtags: `#mmorpg #rpg #fantasiasombria #jogosonline #gamerbr #indiegame #pixelart`
(en: `#mmorpg #rpg #darkfantasy #indiegame #pixelart #freetoplay`).

## 5. Screenshots (15)

Capture at 1920x1080, cinema mode on. Each one needs a clear subject.
1-7: one per class, mid-spell, in its best-looking area. 8: the first town. 9: the passive tree window.
10: a world boss with a party. 11: a Rift. 12: the Infinity Tower. 13: the arena. 14: a legendary drop with the item
tooltip. 15: the crafting bench with a rolled item.
Put them in the media kit: ask Claude to add a `screenshots/` folder to `gen_media_kit.py`.

## 6. Where to post

| Where | What | Notes |
|---|---|---|
| Your Discord | Announcement, countdown, patch notes, events | The funnel. Every post links here |
| The big Open Tibia forums, "Advertising" boards | Thread with banner, features, class cards, links | Read each board's rules first. Bump only when allowed |
| Open Tibia server lists | Server page with the list banner (`assets/img/`) | Vote buttons on the site help the ranking |
| Reddit: the Open Tibia subreddit; r/MMORPG self-promo threads; r/indiegames | Short text + trailer | Follow each sub's self-promotion rule |
| Facebook groups of OT and MMORPG players (BR) | Square post + text | Many groups allow posts only on set days |
| TikTok, Instagram Reels, YouTube Shorts | The shorts of section 4 | Same video on all three |
| YouTube | Trailer, a 10 min "first hour" video | Thumbnail template in `streamer/banners/` |
| Small streamers (OT, retro MMORPG, BR) | Invite with the creator program | 10 to 20 invites, creator code each |
| WhatsApp groups of OT players | Story image + site | Ask the group admin first |

## 7. Post texts

### Discord announcement (pt-BR)

> **Cinders of Chaos: BETA ABERTO**
> RPG online de fantasia sombria. Grátis, sem chave, sem convite. Para PC.
> 7 classes e 14 ascensões, árvore passiva por classe, Rifts, Torre Infinita, raids, arena e battleground.
> Quem jogar o beta ganha o título **Beta Tester** no lançamento.
> Achou bug? Poste no canal de bugs: o bot registra e responde.
> Baixe em www.cindersofchaos.com

### Discord announcement (en)

> **Cinders of Chaos: OPEN BETA**
> A dark fantasy online RPG. Free, no key, no invite. On PC.
> 7 classes and 14 ascensions, a passive tree per class, Rifts, the Infinity Tower, raids, arena and battleground.
> Everyone who plays the beta gets the **Beta Tester** title at launch.
> Found a bug? Post it in the bugs channel: the bot logs it and answers.
> Download at www.cindersofchaos.com

### Forum thread (pt-BR and en, same layout)

Title: `[10.98] Cinders of Chaos | Beta aberto | Classes, árvore passiva, Rifts | PC`
1. Forum banner (`forum/banner-728x90`).
2. Two lines on the game (tag + beta_sub of promo_source.json).
3. Feature list: classes and ascensions, passive tree, loot rarity, Rifts, Infinity Tower, raids, PvP modes,
   no pay to win (link the "what the store never sells" page).
4. The 7 class cards.
5. Rates and dates, links (site, Discord, download), the trailer.

### Short video caption (pt-BR)

> 7 classes, 14 ascensões e uma árvore de passivas só sua. Beta aberto, grátis, no PC. Link na bio.

## 8. Calendar (D = first beta day)

| Day | Action |
|---|---|
| D-10 | Fill the dates in promo_source.json, regenerate. Trailer recorded |
| D-9 | Discord and site countdown. Forum threads and server lists up. Short 1 |
| D-9 to D-1 | One short a day. Invites to streamers. Facebook and WhatsApp posts on D-7 and D-2 |
| D-1 | Reminder on every channel. Staff schedule checked (docs/GM_HANDBOOK.md) |
| D | Announcement at the opening hour. A GM boss hunt event in the evening |
| D+1 | "Thanks + what we fixed" post with the first patch notes |
| Between weekends | Daily bug triage (bot), a patch mid-week, the shorts continue |
| Launch D-3 | Launch post (`post/launch-1080`), wipe reminder, Beta Tester title reminder |

## 9. What to measure

The admin app shows retention (O253 progress metrics): players back on day 2, time to level 50, deaths, quits.
Count new accounts per day against the post calendar to see which channel worked. Ask new players "where did you
hear about us" (the new player survey, O374).
