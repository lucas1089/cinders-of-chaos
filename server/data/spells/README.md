# Chaos spells (the base server, TFS 1.4.2 / protocol 10.98)

77 custom spells, dark-fantasy flavour: 7 sorcerer, 7 druid, 6 paladin, 6 knight, 6 illusionist, 4 shared utility spells, 9 for the
Thief line (Thief, Ninja, Samurai; see "Thief line" below), 4 for the Berserker and the Beastmaster (see "Classes" below), 9 for the
Necromancer line (Necromancer, Lich, Bone Lord; see "Necromancer line"), 10 for the Monk line (Monk, Shadowfist, Iron Sage; see
"Monk line") and 9 for the Templar line (Templar, Inquisitor, Sentinel; see "Templar line"). The last three lines were tested in game
on 2026-10-09/10 (phase B: every spell cast through the client, 60 s rotations at level 300; their sections below). Since the
class rework (docs/CLASSES.md) the old kits belong to the new classes; the folder names keep the old vocation names.
**Status: written and smoke-tested against a hand-written Lua mock only. Nothing has been run on a real TFS server.**

## Layout

```
server/data/spells/chaos/
  spells_chaos.xml            the 77 <instant> lines (script="chaos/<line>/<spell>.lua")
  _common.lua                 shared helpers (global table ChaosSpell)
  _fx_fallback.lua            20-line stub: defines Fx()/FxMissile() only if data/lib/chaos_fx.lua did not
  sorcerer/ druid/ paladin/ knight/ illusionist/ shared/   one .lua per spell
  thief/ ninja/ samurai/                                  the Thief line (classes, docs/CLASSES.md)
  necromancer/ lich/ bonelord/                            the Necromancer line (_necro.lua: its helpers)
  monk/ shadowfist/ ironsage/                             the Monk line (_monk.lua: its helpers)
  templar/ inquisitor/ sentinel/                          the Templar line (_templar.lua: its helpers)
server/tools/register_spells.py
```

## Install

```
python3 -I server/tools/register_spells.py [path/to/data]      # default: server/data next to the tool
python3 -I server/tools/register_spells.py path/to/data --dry-run
```

It (1) copies `data/spells/chaos/**/*.lua` to **`data/spells/scripts/chaos/**`** (required: the XML `script=` paths are relative to
`data/spells/scripts` and every spell does `dofile('data/spells/scripts/chaos/_common.lua')`), and (2) inserts the XML between
`<!-- BEGIN chaos spells -->` / `<!-- END chaos spells -->` markers before `</spells>` of `data/spells/spells.xml`.
Re-running replaces that block (idempotent). It exits with an error and changes nothing if a chaos spellid, words or name is already
used by another spell. Copy to a real server: run it with the server's data folder as argument (the `spells/chaos` source folder must exist there too),
or copy `spells/chaos` to `data/spells/scripts/chaos` and paste `spells_chaos.xml` by hand. Restart the server (or `/reload spells`).

## Effects

Spells call `Fx("fire_nova", CONST_ME_FIREAREA)` / `FxMissile("fire_bolt", CONST_ANI_FIRE)`. When `data/lib/chaos_fx.lua` (other task) defines
them, custom ids are used; otherwise `_fx_fallback.lua` returns the standard fallback shown in the call. Effect names used: fire_nova,
frost_burst, chain_lightning, blood_rune, shadow_smoke, poison_burst, holy_smite, arcane_circle, summon_portal, arcane_aura, heal_sparkle,
ground_slam (every name must be in ChaosFx: tests/spell_fx_names_test.lua); missiles fire_bolt, ice_shard, arcane_orb, shadow_bolt, holy_arrow, blood_spear, lightning_orb, poison_dart.
`chaos_fx.lua` must be loaded before spells (data/lib is, via lib.lua; add a `dofile` line there).

## Spells

Vocations (the classes, docs/CLASSES.md): W Warrior, J Juggernaut, B Berserker, R Ranger, D Deadeye, BM Beastmaster, M Mystic,
E Elementalist, I Illusionist (the old kits: sorcerer -> M, E; druid -> I, the first three also M; paladin -> R, D, BM; knight -> W, J,
B; illusionist -> M, I). The table below still names the old vocations in the section rows; the "Vocations" column is current.
All have `groupcooldown=2000`, `needlearn=0` (everyone of the vocation and level can cast, no scroll/NPC teaching), `premium=0`: every spell is free (owner decision 2026-10-16, server/README.md "Free spells").

| id | Name | Words | Vocations | Lvl | Mana | Cooldown | What it does |
|---|---|---|---|---|---|---|---|
| **sorcerer** | | | | | | | |
| 200 | Rime Bloom | `drai hyr rhim` | M, E | 14 | 120 | 4s | Ice burst (7x7 circle) around you; hit enemies are slowed 40% for 4s. |
| 201 | Witchfire Bolt | `kah pyr vesh` | M, E | 20 | 70 | 7s | Fire bolt at one target that also leaves it burning (4 ticks). |
| 202 | Forked Storm | `kah zhul zarn` | M, E | 50 | 200 | 7s | Energy bolt that jumps to up to 3 more monsters within 3 sqm (full damage on every jump since 2026-10-20; was 70% per jump). |
| 203 | Crimson Covenant | `tor nyx cruor` | M, E | 90 | 50 | 30s | Sacrifice 15% max health: restore 1.5x that as mana and +15% magic level for 12s. |
| 204 | Falling Pyre | `drai gal vas infr` | M, E | 150 | 700 | 10s | Marks the target position; 1.2s later a meteor hits a 5x5 area for heavy fire damage and ignites enemies. |
| 205 | Frozen Crypt | `drai gal vas hyr krypt` | E | 220 | 900 | 11s | Ice zone (5x5) on the target for 6 pulses over 5s; enemies inside are slowed 70%. |
| 206 | Doomtide | `drai zhul infr doma` | E | 300 | 1500 | 12s | **Cast time 1.5 s.** Three waves (fire, energy, fire) over a 13x13 circle around you. |
| **druid** | | | | | | | |
| 207 | Blightswarm | `drai vex kriv` | M, I | 25 | 110 | 6s | Poison cloud (7x7) around you: earth damage plus a poison condition. |
| 208 | Purifying Wellspring | `saen vas aquen` | M, I | 20 | 160 | 6s | Heals you, party members and your summons within 3 sqm and cures poison/fire/energy/bleeding/curse/freeze/dazzle/drown. |
| 209 | Ironbark Hide | `tor ael skar` | M, I | 60 | 140 | 25s | +20% max health and regeneration for 20s. |
| 210 | Briar Prison | `drai thral brin` | I | 70 | 240 | 8s | Thorns erupt around the target (3x3, 3 pulses) and root enemies (90% slow) for 5s. |
| 211 | Moonfang Pack | `vael luth wyrd` | I | 120 | 450 | 30s | Summons 2 wolves (3 from level 200) for 40s; max 4 summons. |
| 212 | Verdant Sanctuary | `saen gal vas vert` | I | 180 | 600 | 30s | Healing zone on your tile: 8 pulses (1/s) heal allies within 3 sqm. |
| 213 | Primordial Squall | `drai gal vas stoma` | I | 250 | 1200 | 7s | **Cast time 1.5 s.** Three waves (earth, ice, earth) over an 11x11 circle; the ice wave slows 50%. |
| **paladin** | | | | | | | |
| 214 | Dawnpiercer | `kah sol aurr` | R, D, BM | 12 | 50 | 6s | Holy bolt at one target, the paladin filler; scales mainly with distance skill. |
| 215 | Skewering Line | `kah sag lanc` | R, D, BM | 60 | 150 | 8s | 7 sqm line of spears in your facing direction; every target takes a Dawnpiercer hit since 2026-10-20 (distance skill x attack 0.042-0.065, magic level 1.0-1.6; was 0.0195-0.0325, no magic level). |
| 216 | Blessed Earth | `drai vas sol hal` | R, D, BM | 100 | 350 | 9s | Consecrates the ground around you for 6s and follows you (O466): holy damage to enemies within 2 sqm of where you stand each second, allies there are healed half as much. |
| 217 | Lightward | `tor sol ghar` | R, D, BM | 140 | 300 | 30s | Cleanses harmful conditions (incl. paralyze) and gives 8s of strong health/mana regeneration. |
| 218 | Final Verdict | `kah gal sol judh` | D | 200 | 450 | 11s | Heavy holy strike (distance skill); +50% damage against targets under 25% health. |
| 219 | Hail of Dawn | `drai gal vas sol volv` | R, D | 280 | 800 | 13s | **Cast time 1 s.** 3 volleys of 4 holy arrows, every arrow strikes the target (distance skill). |
| 135 | Tautstring | `vyr sag` | R, D, BM | 60 | 300 | 30s | +25% distance skill for 12s; nothing else (no slow, no lock). In place of the stock Hawkeye, retired 2026-10-20 ("Tautstring" below). |
| 134 | Wildstride | `ruan vert` | R, D, BM | 55 | 150 | 30s | Since O254 the attack spell Gale Volley ("Support to attack (O254)" below); it was +50% speed for 12s, in place of the stock Windrunner ("Ironhold and Wildstride" below). |
| **knight** | | | | | | | |
| 220 | Reaping Gyre | `kah spir` | W, J, B | 14 | 30 | 6s | Three spinning strikes (0/0.4/0.8s) against adjacent enemies; uses weapon attack and skill. |
| 221 | Earthbreaker | `kah grund krak` | W, J, B | 20 | 50 | 7s | Shockwave (5x5) with physical damage; staggers enemies (60% slow, 3s). |
| 222 | Red Frenzy | `vyr ira cruor` | W, J, B | 100 | 300 | 40s | +30% melee skill, -30% shield skill for 12s. |
| 132 | Ironhold | `tor brak` | W, J, B | 55 | 200 | 30s | +40% shielding for 12s; no pacify, no lock. In place of the stock Bulwark, retired 2026-10-20 ("Ironhold and Wildstride" below). |
| 223 | Iron Bellow | `vok vas rhov` | W, J | 120 | 200 | 20s | Taunts all monsters within 4 sqm and slows them 25% for 6s; Iron Will: you take 25% less damage and get +15% shielding for 8s. |
| 224 | Vaulting Cleave | `kah brak skai` | W, J, B | 170 | 250 | 7s | Jump next to the target and strike it with weapon attack and skill. |
| 225 | Colossus Fall | `kah gal vas tyr` | W, J, B | 260 | 400 | 10s | **Cast time 1 s** (wind-up). Two crushing blows (0/0.6s) in a 5x5 circle (7x7 before 2026-10-28); enemies slowed 70% for 4s. |
| **illusionist** | | | | | | | |
| 226 | Hall of Mirrors | `drai spek` | M, I | 40 | 250 | 30s | Up to 3 decoy clones in your outfit for 10s (needs the Clone monster). |
| 227 | Umbral Stride | `ruan nyx umh` | M, I | 70 | 120 | 10s | Teleport to the far side of the target and stab it for death damage. |
| 228 | Shattered Psyche | `kah mynd frak` | M, I | 110 | 200 | 9s | Death bolt plus cursing damage-over-time and a 30% slow for 2.5s. |
| 229 | Wraithshroud | `fen wrai` | M, I | 150 | 350 | 35s | 8s invisibility plus speed boost. |
| 230 | Nightburst | `drai gal vas umh` | I | 210 | 900 | 8s | After 0.9s shadows erupt in a 7x7 circle (death damage, 40% slow). |
| 231 | Tear in the Weave | `drai zhul riv` | I | 280 | 1300 | 12s | Pulls monsters within 5 sqm next to you, then two death implosions (0.6s, 1.2s). |
| 96 | Mirror Mend | `saen spek ["Name"]` | I | 60 | 180 | 2s | Heals the most hurt party member within 7 sqm (or the named one): level x 0.3 + ml x 11-17 + 40-80; a mirror heals the next most hurt (you included) for 25% of it. Healer pass, see "Healing". |
| 97 | Lucid Reverie | `reth vas spek` | I | 120 | 300 | 20s | You and every party member within 7 sqm: 5 heals, one every 2 s (level x 0.16 + ml x 0.9-1.3 + 10-20 each); follows them up to 10 sqm. Healer pass. |
| **shared** | | | | | | | |
| 232 | Flickerdash | `ash flik` | every class | 30 | 80 | 6s | Dash up to 4 sqm in your facing direction, stops at obstacles; 2.5s speed boost. |
| 233 | Banner Call | `tor vas vant` | every class | 60 | 250 | 35s | You and party members within 5 sqm: +10% melee/distance/magic and speed for 12s. |
| 234 | Soulward | `tor anh` | every class | 80 | 150 | 40s | Mana shield for 15s with mana regeneration (stock Magic Shield has none). Ward of the Mind, the stock Magic Shield (level 14, 50 mana, 200 s), is the Mystic, Necromancer and Ranger lines' only (server/README.md "Magic Shield"). |
| 235 | Hunter's Instinct | `ash senn` | every class | 25 | 40 | 10s | Marks monsters within 12 sqm (max 15) and tells the nearest one's direction. |
| **thief** (T Thief, N Ninja, Sa Samurai) | | | | | | | |
| 236 | Shuriken Toss | `kah shur` | T, N, Sa | 8 | 16 | 2s | Throws a shuriken (range 5): ranged weapon strike, the better of sword and distance skill x a default shuriken attack of 50 (a one-handed distance weapon in hand raises it; no stars, stackable throwing weapons left the game 2026-10-20). The Thief's filler. Cooldown 2 s since the second rotation pass (was 3 s at x2.0): damage x a class scale, Thief 1.33, Ninja 1.33 (1.62 from level 180), Samurai 1.33 (1.5 from level 120) ("Rotations"). |
| 238 | Shadow Veil | `fen umh` | T, N, Sa | 40 | 120 | 20s | 4 s stealth: monsters drop you and cannot pick you; dealing damage or taking a hit ends it; the first weapon hit out of it crits (x2). |
| 239 | Poison Blades | `vyr vex thyss` | T, N, Sa | 60 | 150 | 30s | 20 s: weapon hits and weapon strikes poison the target, 60% of the hit as earth damage over 4 s. |
| 73 | Blade Flurry | `drai vas kaen` | T, N, Sa | 20 | 120 | 9s | Spin: a melee weapon strike on every monster within 2 sqm of you (the 5x5 square; 3x3 in the first pass; players are never hit). On one target it hits like a Shuriken Toss of the class (`_blades.lua` class scale: Thief 1.33, Ninja 1.08 plus the off-hand strike, 0.89 below 180, Samurai 1.5, 1.33 below 120); its worth is the pack (2026-10-15, "Pack farming for every class"). |
| 240 | Shadow Step | `ash umh` | N | 100 | 150 | 12s | Teleport behind the target (range 5) and stab it: melee weapon strike, the off-hand follows. |
| 241 | Smoke Bomb | `drai nebh` | N | 130 | 300 | 20s | Smoke 5x5 around you: monsters lose their target and cannot pick a player for 3 s, slowed 30% (bosses only drop the target once). |
| 242 | Shuriken Barrage | `drai vas shur` | N | 180 | 400 | 7s | A shuriken at the target and up to 4 more monsters within 3 sqm of it. |
| 243 | Counter Stance | `tor ryx` | Sa | 100 | 100 | 8s | For 3 s the next melee hit taken is parried (no damage) and answered with 1.5x the parried hit; every other hit taken is 30% smaller; taunts the monsters within 3 sqm (the Samurai is the duelist off-tank). |
| 244 | Iaijutsu | `kah gal kaen` | Sa | 120 | 350 | 13s | 0.8 s charge, then one heavy melee weapon strike on the target if it is still within 2 sqm. |
| 245 | Bushido Focus | `vyr mynd` | Sa | 150 | 200 | 30s | 30 s: +3% crit chance per second without taking damage (3 at once, max 10 stacks = 30%), crits do x1.5; a hit taken resets the stacks. |
| 74 | Iaido Sweep | `drai gal kaen` | Sa | 200 | 450 | 10s | A wide draw cut towards the target (range 2), no charge, cooldown 8 s (12 s in the first pass): the target takes a melee weapon strike of (P x 0.10-0.16 + 30-60) x 0.8, about half an Iaijutsu, every monster in the 3 x 2 tiles in front of you (the 7 nearest of the quarter on a diagonal) 1.5x that. Other players only when they are the target, with the plain hit (2026-10-15). |
| 136 | Fan of Knives | `drai vas nyx shur` | T | 80 | 150 | 10s | The Thief only (range 4): a Shuriken Toss of the Thief (x1.33) on the target and on the nearest 5 monsters within 4 sqm of you, ranged weapon strikes (2026-10-15, `_packtools.lua`). |
| **berserker** (B) / **beastmaster** (BM) | | | | | | | |
| 246 | Skyfall Cleave | `drai skai hrun` | B | 190 | 100 | 8s | Leap next to the target (range 5) and slam a 3x3 square around it: (level/5 + skill x attack x 0.060..0.105 + 20..40) physical (x0.7 until 2026-10-20), 30% slow 2 s. Needs a weapon. |
| 247 | Bloodrage | `vyr sang khar` | B | 120 | 200 | 30s | Costs 10% of the current health; 12 s: Rage +10% and every melee weapon hit also strikes up to 4 other enemies next to you for 40% of it. |
| 248 | Wild Bond | `vael ferh` | BM | 100 | 300 | 10s | Calls the companion (a War Wolf; 2 from level 400): health 500 + 15 x level; companions already out come back to you and heal 50%. |
| 249 | Feral Command | `kah ferh` | BM | 110 | 200 | 4s | Every companion leaps to the target (range 7) and mauls it for 1.5 bites. |
| **necromancer** (N Necromancer, L Lich, BL Bone Lord; per-cast numbers: formula; rotations measured, see "Necromancer line") | | | | | | | |
| 180 | Raise Dead | `vael oss` | N, L, BL | 20 | 60 | 2s | Raises a minion from an empty corpse (never one with loot), else one from nothing for twice the mana; skeletons, the Lich's shade. |
| 192 | Raise Bone Warrior | `vael oss brak` | N, L, BL | 8 | 50 | 4s | Raises ONE Risen Warrior next to you: melee (range 1, physical), health x1.8 of a skeleton. The oldest minion dies when the total cap is reached. |
| 40 | Raise Bone Archer | `vael oss vex` | N, L, BL | 12 | 35 | 4s | Raises ONE Risen Archer: range 5, physical arrows, hit x1.25, health x0.85. Id 193 and `vael oss sag` until O254 (now Splinter Volley); back since O350. |
| 176 | Raise Bone Mage | `vael oss mynd` | N, L, BL | 16 | 70 | 4s | Raises ONE Risen Mage: range 4, energy bolts, hit x1.35, health x0.6. |
| 181 | Bone Spear | `kah oss lanc` | N, L, BL | 8 | 30 | 2s | The filler: a bone spear at the target (range 5) that pierces to the creature behind. |
| 182 | Withering Curse | `kah nyx maled` | N, L, BL | 40 | 120 | 7s | The target takes +15% damage from everyone and rots (Lich: +25%, spreads to 2 more; monsters only, players just rot). |
| 183 | Soul Rot | `kah nyx putr` | L | 100 | 220 | 11s | 6 ticks of death damage, one every 0.4 s from the cast (O474; was 1 s), 50% heavier per tick; the rest moves to a nearby monster when the target dies. |
| 184 | Life Siphon | `kah sang nyx` | L | 130 | 260 | 6s | Death damage to the target; heals the Lich for 50% of it. |
| 185 | Corpse Explosion | `drai kadh krak` | L | 160 | 400 | 4s | Corpses near the target burst (needs corpses). |
| 186 | Bone Golem | `vael gal oss` | BL | 100 | 500 | 30s | Raises the Bone Golem: slams everything next to it, taunts the monsters within 3 sqm. |
| 187 | Banner of Bones | `tor vas oss` | BL | 120 | 300 | 30s | 20 s: minions +30% damage, -25% damage taken, 3% regeneration per second. |
| 188 | Bone Offering | `drai sang oss` | BL | 150 | 250 | 10s | A skeleton bursts in 2 sqm; the Bone Lord takes 20% less damage for 6 s. |
| 42 | Grave Nova | `drai nyx oss` | N | 50 | 80 | 6s | The Necromancer only (no target): death damage on every enemy within 3 sqm of the caster (a circle), each (level / 5 + ML x 1.8..2.8 + 25..45); rung 3 of the ladder (2026-10-22, id 42 of the removed Conjure Rations). |
| 197 | Bone Shrapnel | `drai oss krak` | N | 60 | 100 | 4s | The Necromancer only (range 7): a Bone Spear's hit on the target, every monster within 1 sqm of it 2.5x that (2026-10-15, `_packtools.lua`). |
| **monk** (Mo Monk, SF Shadowfist, IS Iron Sage; finishers need 1 chi and spend all, "5 chi" values; rotations measured, see "Monk line") | | | | | | | |
| 63 | Ashen Fist | `kah dhun` | Mo, SF, IS | 8 | 15 | 2s | Quick strike at the target next to you; +2 chi. The builder. |
| 64 | Sundering Palm | `kah gal dhun` | Mo, SF, IS | 14 | 50 | 11s | Finisher: heavy palm strike, x(0.30 + 0.14 per chi). |
| 65 | Whirling Heel | `drai spir dhun` | Mo, SF, IS | 50 | 80 | 9s | Finisher: spinning kick on everything next to you (3x3), x chi scale. |
| 66 | Kindled Breath | `saen qhal` | Mo, SF, IS | 40 | 100 | 8s | Finisher: heals yourself (level x 2 + fist x 6) x chi scale. Iron Sage (the second healer): the most hurt party member within 5 sqm (you without a party) for fist x 33 x chi scale, and 60% more over 6 s. |
| 67 | Mistborne Step | `ash qhal` | Mo, SF, IS | 35 | 60 | 10s | Since O254 the attack spell Mistborne Strike ("Support to attack (O254)" below); it was a roll of up to 3 sqm with +25% dodge for 2 s. |
| 68 | Pressure Points | `kah mynd dhun` | SF | 100 | 120 | 7s | Strike + 1 chi + a stack on the target (max 5, 8 s): +5% damage taken from Monks per stack. |
| 69 | Shadowfist Flurry | `kah gal umh dhun` | SF | 150 | 300 | 12s | Finisher: 2 + 1 per chi hits, one every 0.2 s, while the target stays next to you. |
| 70 | Chi Ward | `tor qhal ["Name"]` | IS | 100 | 200 | 12s | Finisher: shield absorbing (level x 2.5 + fist x 8) x chi scale for 8 s on a party member within 5 sqm (the named one, or the most hurt; you without a party). |
| 71 | Iron Palm | `kah brak dhun` | IS | 120 | 200 | 12s | Finisher: strike x chi scale; stuns a monster 0.6 s + 0.4 s per chi (cannot move or attack), then 4 s immune; >50000 max health: only slowed 50%. A player (when the hit lands): 0.5 s + 0.1 s per chi (no moving, attacks or attack spells), then 6 s immune, half as long within 15 s (server/README.md "Iron Palm stun on players"). |
| 72 | Mantra of Stone | `tor vas qhal` | IS | 150 | 400 | 30s | 12 s aura: you and party members within 6 sqm take 8% less damage, and every 2 s each is healed for level + fist x 26. |
| 194 | Palm Shockwave | `drai gal dhun` | Mo, SF, IS | 20 | 70 | 4s | An Ashen Fist on the target next to you (+2 chi) and a shockwave through every monster within 2 sqm of the target for 2x that (2026-10-15, `_packtools.lua`). |
| 195 | Shadow Ricochet | `kah umh dhun` | SF | 150 | 300 | 6s | An Ashen Fist on the target (range 4, +2 chi) that jumps to 4 more monsters, each within 3 sqm of the last, for 2.5x that. |
| 196 | Iron Chain | `kah brak vinc` | IS | 150 | 300 | 6s | An Ashen Fist on the target (range 4, +2 chi) that links on to 4 more monsters, each within 2 sqm of the last, for 2x that. |
| **templar** (T Templar, I Inquisitor, Se Sentinel; P = weapon power, see "Templar line"; rotations measured there) | | | | | | | |
| 189 | Radiant Smite | `kah sol dyr` | T, I, Se | 8 | 15 | 2s | Holy strike on one target within 3 sqm: (P x 0.10-0.16 + ml x 1-1.5 + 30-60) x the class scale (Templar 0.56, Inquisitor 0.69, below level 120 0.55, Sentinel 0.56). The filler. Cooldown 4 s and no scale until the rotation pass ("Rotations"). |
| 190 | Consecration | `drai sol haln` | T, I, Se | 14 | 160 | 12s | Holy ground (circle 2) for 6 pulses: P x 0.025-0.04 + ml x 0.4-0.6 + 10-20 per pulse; allies in it healed 30% of a pulse. |
| 191 | Vow of Mending | `saen tor fidh` | T, I, Se | 20 | 150 | 8s | Self heal: 8% max health + level/5 + ml x 4 (±10%). |
| 198 | Judgement | `kah sol vehm` | I | 100 | 250 | 4s | Holy strike (range 5): P x 0.08-0.12 + ml x 1-1.5 + 20-40; the target takes +20% holy damage from everyone for 8 s. |
| 199 | Purging Nova | `drai gal sol orr` | I | 120 | 350 | 6s | Holy circle of 3 sqm: P x 0.08-0.13 + ml x 1-1.5 + 20-40; heals 10% of the damage, at most 5% max health. |
| 250 | Zealotry | `vyr sol zel` | I | 150 | 200 | 30s | Since O254 the attack spell Crusader's Sweep ("Support to attack (O254)" below); it was a 20 s stack buff (+4% damage per melee hit, max 10). |
| 251 | Rebuke | `vok sol kal` | Se | 100 | 150 | 12s | Taunts every monster within 4 sqm, 25% slow for 6 s. |
| 252 | Aegis of Faith | `tor gal sol aeg` | Se | 120 | 150 | 25s | With a shield: -40% damage taken for 5 s. |
| 253 | Lay on Hands | `saen gal manh "Name"` | Se | 150 | 400 | 60s | Party member (named, or the lowest health share) or itself within 5 sqm: 35% max health + ml x 10. |
| 137 | Sanctified Ground | `drai sol sanct` | T | 60 | 160 | 4s | The Templar only: 3 holy pulses a second apart within 2 sqm of the cast tile; the Templar's target takes a third of a Radiant Smite a pulse, every other creature 2.5x that (players the plain hit, the PvP rules; 2026-10-15, `_packtools.lua`). |
| 170 | Shield Wave | `drai sol aeg` | Se | 150 | 250 | 4s | A Radiant Smite of the Sentinel on the target (range 3) and a wave of holy force through the 3 x 3 tiles in front for 2x that (players the plain hit). |
| **build archetypes, second round** (2026-10-12; docs/BUILDS.md "Snares", "Vigils"; server/README.md "Snares", "Vigils"; Rl = the Ranger line R, D, BM; Tl = the Thief line T, N, S; all = every class) | | | | | | | |
| 99 | Snare Trap | `drai snar ["element"]` | Rl, Tl | 14 | 90 | 4s | A trap thrown up to 4 sqm (the target or ahead), armed after 0.6 s; a monster within 1 sqm sets it off: up to 8 enemies within 2 sqm take level x 0.4 + power x 0.09-0.135 + 20-40 (power: the best of bow, blade and shuriken). The element (fire, ice, energy, earth, death, holy, physical) is spoken, remembered, or the spell's brand rune. 3 at once, 20 s. |
| 100 | Seeker Mine | `kah snar ["element"]` | Rl, Tl | 60 | 110 | 6s | A mine thrown the same way, armed after 0.8 s, bursts for 1.15 x a trap at Detonate Mines or its 8 s fuse. 5 at once. |
| 104 | Detonate Mines | `vok snar` | Rl, Tl | 60 | 20 | 1s | Every armed mine of yours goes off, 0.1 s apart (support group, no attack cooldown). |
| 179 | Vigil of Wrath | `vigh vyr` | all | 60 | 0 | 2s | Switches the vigil: 35% of the maximum mana reserved; you and party members within 5 sqm deal +5%. |
| 255 | Vigil of Iron | `vigh tor` | all | 60 | 0 | 2s | Switches the vigil: 35% reserved; -6% damage taken (the Templar aura and it: the stronger counts). |
| 161 | Vigil of Haste | `vigh ruan` | all | 40 | 0 | 2s | Switches the vigil: 20% reserved; +15% speed. |
| 162 | Vigil of Clarity | `vigh lum` | all | 35 | 0 | 2s | Switches the vigil: 20% reserved; 1% of the maximum mana back a second (not under Parched Veins). |

Damage formulas follow the stock style: `level/5 + magicLevel*a + b` (min/max with different a, b); knight spells use the stock
skill*attack callback, paladin spells scale mainly with the distance skill (plus a little magic level).

### Cast times (2026-10-10)

Four heavy spells have a cast time (`data/lib/chaos_casting.lua`, server/README.md "Cast-time spells"; client `game_castbar`).
The mana and the cooldown are taken when the cast starts; moving, a new paralysis, casting another spell, opening a town portal,
dying, logging out or cancelling (click the bar) interrupts the cast and gives the mana, health cost and the spell's own cooldown back
(the 2 s group cooldown stays). When the time is up the effect fires; a targeted spell checks its target again (alive, attackable,
in range, in sight) and refunds when it fails. Damage taken does not interrupt. To make up for the wait each got more power:

| Spell | Cast time | Power before | Power now |
|---|---|---|---|
| Doomtide (206, Elementalist) | 1.5 s | x1.20 (`mlValues` scale) | x1.38 (+15%) |
| Primordial Squall (213, Illusionist) | 1.5 s | x0.85 | x0.98 (+15%) |
| Hail of Dawn (219, Ranger, Deadeye) | 1.0 s | x1.00 | x1.10 (+10%) |
| Colossus Fall (225, Warrior, Juggernaut, Berserker) | 1.0 s | x0.70 (skill formula) | x0.77 (+10%) |

Since 2026-10-20 ("Area damage is uniform" below) Primordial Squall and Colossus Fall are x1.0.

Mana, cooldowns and levels are unchanged (`spells_chaos.xml` and the client's `spelldata.lua` are the same). The per-cast numbers in
"Classes" and "PvP" below were measured before this change. Tested in game (Elementalist, Deadeye, Juggernaut, Illusionist):
completion, interrupt by moving / a new paralysis / another spell / death / cancel, target moved out of range at the end; every
interrupt gave the mana and cooldown back once.

### Classes (Berserker, Beastmaster; the class rework, docs/CLASSES.md)

- **Rage** (Berserker, passive, `data/scripts/chaos/berserker_combat.lua`): every damage the Berserker deals is x(1 + 0.30 x
  min(1, missing health / 70%)): nothing at full health, +15% at 65%, +30% at 30% health and below (`Chaos.classes.rage`). Bloodrage adds
  +10% on top. Keystone extra hits and the Bloodrage cleave get no Rage of their own.
- **Companion** (Beastmaster, `data/scripts/chaos/beastmaster.lua`, `Chaos.classes.companion`): a War Wolf (look type 3; the Wolf if the
  server has none), the player's summon, so the engine makes it follow the owner and attack the owner's target. Every 2 s it bites the
  owner's target when next to it: physical damage dealt as the owner, avg = 0.12 x level + 0.6 x distance skill, +-20% (level 1000,
  distance 154: ~212). Health 500 + 15 x level. 1 companion, 2 from level 400. It drops no loot, the owner's own hits (arrow splash,
  area spells) do not hurt it, it is brought back when more than 7 sqm away or on another floor, and it goes when the character stops
  being a Beastmaster. The base server's familiar (`!summonfamiliar`) refuses while a companion is out (one summon of any kind).
- The Berserker uses two-handed melee weapons (the knight's area spells, Skyfall Cleave, Bloodrage, and the Cleaving Arc keystone); the
  Beastmaster bows and arrows (arrow splash, the Ricochet keystone).

Sanity measurement at level 1000 (`ztest/classrot.lua` on the test server: 90 s, auto attack on the main dummy, spells on cooldown,
buffs kept up, the knight / paladin level 1000 equipment, melee skills 140 / distance 141, **no passive tree points**, so lower than the
tables above; both classes of a line measured with the same character and gear):

| Class | Weapon | Kit in the rotation | Total single target | Total 5 targets | Mana/min |
|---|---|---|---|---|---|
| Juggernaut | Dawnforged Longsword (2h) | Colossus Fall, Earthbreaker, Vaulting Cleave, Reaping Gyre, Red Frenzy | 743 | 1765 | 4610 |
| Berserker | same | + Skyfall Cleave, Bloodrage | 927 | 2456 | 6480 |
| Deadeye | crossbow + bolts | Hail of Dawn, Final Verdict, Dawnpiercer | 1130 | 1130 | 4950 |
| Beastmaster | bow + arrows | Wild Bond, Feral Command, Dawnpiercer (2 companions) | 1064 | 2262 | 2680 |

The Berserker does ~1.4x the Juggernaut's area damage and ~1.25x its single target with full health (Rage near 0; Bloodrage costs
health, so Rage was ~+10% late in the run); the Juggernaut keeps Iron Bellow / Iron Will, Bulwark and more defence. With the 2h
knight's level 1000 tree numbers (1957 / 3664) that puts the Berserker around 2400 / 5100, under the Elementalist's 6427 area damage.
The Beastmaster stays under the Deadeye in single target (its companions are ~230 of the 1064: measured alone 292 per second before the
last tuning, x0.8 since) and above it on packs (arrow splash). Rage alone, auto attack only (40 s): 413 per second at full health, 559 at
30% health (+35%; the formula is +30%, the auto attack varies by ~15%). Before tuning the first runs gave the Berserker 2507 on 5
targets (cleave 50%, weapon hits x1.1, Skyfall x0.8) and the Beastmaster 1338 single target (bites 0.30 x level + 1.5 x skill, 3 bites
per Feral Command, Hail of Dawn in the kit, and companions killed by the owner's own arrow splash).

## Names (all spells)

Every player spell has a Chaos name, the stock ones included: `spell_names.csv` (old name, new name, words, rune item) lists the stock spells and
runes; the Chaos spells are named in `chaos/spells_chaos.xml`. Their words change too (see Words below). On the server run once
`python3 -I server/tools/rename_spells.py <server>/data --sql rename_spells.sql` and apply the SQL to the game database: it renames the spells in
spells.xml, the rune items in items.xml (and every other item carrying an old rune name), monster attacks and loot that name them, the NPC spell
teachers and shop lists, and the spells players already learned. It is idempotent and lists any other place that still quotes an old name
(NPC keyword lists are left as they are). The client renames its own spell entries at runtime from the same csv (`ChaosSpellNames` in
`game_chaosspells/spelldata.lua`, generated by `client/tools/gen_spell_data.py`). Monster-only spells and house commands keep their names.

## Words (all spells)

Incantations use one Chaos spell language: every word part of the old words maps to one Chaos part (`spell_words.csv`,
with what each part means), so families stay recognisable: `kah` strikes one target, `drai` evokes an area, `saen` heals,
`puir` cures, `tor` wards, `ruan` hastens, `rhun`/`rhuv`/`rhus`... conjure runes; `gal` greater, `vas` mass, `zar` supreme,
`ti`/`tin` lesser; elements `pyr` fire, `hyr` ice, `zhul` energy, `gor` earth, `nyx` death, `sol` holy, `vex` poison,
`brak` physical, `sang` blood, `ael` life. For example `drai gal vas pyr` is the great fire area spell, `saen gal vas vert`
the druid's Verdant Sanctuary. `rename_spells.py` translates the stock spells' words on the server, `spells_chaos.xml` holds
the Chaos spells' words, and the client changes its own entries at runtime. Parameters work as before
(`saen kin "Name"`, `sekh "Name"`, `ash ul "up"`, `vael kal "creature"`).

## No rune conjuring (2026-10-13)

Owner: "Tire as spells de fazer runa. Deixa as runas serem de vendedores e craft." No spell conjures a rune any more: the
36 stock rune conjure spells and the unscribed (blank) rune spell (`rhun`, `rhuv`, `rhua`, `rhus`, `rhud`, `rhuk` and
`rhun nul` words) are commented out of the installed spells.xml by `server/tools/install_rune_supply.py`. Using a rune
is unchanged: the `<rune>` entries, their levels, magic levels and damage stay. The rows of these spells in
`spell_names.csv` carry `removed = conjure` (the rune items keep their Chaos names from the same rows); `spell_words.csv`
marks the six rune parts and `nul` as left from rune conjuring. Runes are bought from NPCs or crafted at the general
crafting tables; prices, recipes and the band table are in `server/README.md` "Rune supply" and
`data/lib/chaos_rune_supply.lua`.

Measured cost of a rune before and after (gold a rune; conjured = mana x 0.5 gold, the mana potion price of a mana point,
+ 10 a soul point + the blank rune, per rune made):

| Rune | Mana, soul / runes conjured | Conjured (gold value) | Old NPC price | Now: vendor | Now: crafted |
|---|---|---|---|---|---|
| Searing Orb Rune | 530, 3 / 4 | 76 | 45 | 84 | 46.3 |
| Reaper's Rune | 985, 5 / 3 | 184 | 50-108 | 220 | 121.3 |
| Grand Mending Rune | 400, 3 / 1 | 240 | 175 | 240 | 132.0 |
| Greater Hexdart Rune | 350, 2 / 10 | 20.5 | 12 | 23 | 12.7 |
| Shackle Rune | 1400, 3 / 1 | 740 | 700 | 890 | 490.0 |

The other conjure spells went the same way the same day (owner: "Pode tirar, já que as ammos são infinitas"): Conjure
Rations (`drai bren`; its foods stay on sale at the food vendors), Hallow Spear (`vok sag`) and Charge Staff (`vok zhul`),
also marked `removed = conjure` (`pan` in `spell_words.csv` too). The ammunition conjure spells were removed earlier
("Infinite arrows and quivers"). No conjure spell is left.

## Roles and balance

Roles as measured before the class rework (the old vocations; the classes that took the kits over are in docs/CLASSES.md):

| Vocation | Role | Tools |
|---|---|---|
| Sorcerer | area damage | Rime Bloom, Forked Storm, Falling Pyre, Frozen Crypt, Doomtide |
| Paladin | ranged single-target damage | Dawnpiercer filler, Final Verdict, Hail of Dawn (all arrows on the target); Skewering Line and Blessed Earth for packs |
| Knight | tank | most health, Iron Bellow taunt + Iron Will (-25% damage taken, +15% shielding), modest damage |
| Druid | healer | Purifying Wellspring (party burst heal + cleanse), Verdant Sanctuary (party heal zone), stock Mass Healing / Heal Friend |
| Illusionist | not decided yet | burst/control kit (Shattered Psyche, Umbral Stride, Hall of Mirrors, Wraithshroud, Tear in the Weave); numbers sit between the others |

Measured on a test server: every spell cast through its script against 5 stationary dummies, 2 casts per spell averaged, stats 20
(stat window maximum). Rotation DPS = 60s, 2s attack group cooldown, always the strongest ready spell, plus the weapon's auto attack
(measured over 30-90s; it hits one target, arrows also splash). Summons (Moonfang Pack) are not counted.

Level 300: 73 passive points; mages magic level 100 with a level 250 wand/rod; knight sword 110 / shielding 100 with a magic longsword;
paladin distance 110 / magic level 30 with a royal crossbow and infernal bolts.

| Vocation | Spells, single target | Weapon | Total single target | Total 5 targets | Mana/min |
|---|---|---|---|---|---|
| Paladin | 666 | 409 | **1074** | 1322 | 6320 |
| Illusionist | 731 | 124 | 855 | 1761 | 7820 |
| Sorcerer | 747 | 107 | 854 | **2815** | 9410 |
| Knight | 208 | 431 | 639 | 1157 | 4090 |
| Druid | 372 | 98 | 471 | 1963 | 4240 |

Level 1000: 248 passive points, the best level 1000 equipment of the server; mages magic level 140; knight sword 140 / shielding 130;
paladin distance 140 / magic level 40.

| Build | Spells, single target | Weapon | Total single target | Total 5 targets | Mana/min |
|---|---|---|---|---|---|
| Paladin, crossbow + bolts | 1404 | 1366 | **2770** | 3648 | 6320 |
| Sorcerer | 1758 | 372 | 2130 | **6427** | 9410 |
| Paladin, bow + arrows | 1231 | ~845 (+ splash) | ~2080 | ~4520 | 6320 |
| Knight, two-handed | 674 | 1283 | 1957 | 3664 | 3940 |
| Illusionist | 1364 | 400 | 1764 | 3257 | 8020 |
| Knight, one-handed + shield | 660 | 1090 | 1750 | 3166 | 4100 |
| Druid | 859 | 383 | 1242 | 4687 | 4240 |

Level 1000 tuning (from the first level 1000 run): knight spells x0.7, sorcerer spells x1.2, druid attack spells x0.85, illusionist
spells x1.4 (the `scale` argument of `ChaosSpell.mlValues` or a factor on the formula), and the passive tree's dexterity cap 40 -> 20
(weapon hits x1.25 instead of x1.67; at 40 knights out-damaged every other class). The bow's single-target weapon number is estimated:
its arrows splash half of each hit on the 4 other dummies, and the test cannot separate the two.

Weapons count twice for knights and paladins: the auto attack, and the spells (knight spells use the engine's skill x weapon attack callback;
paladin spells use distance skill x bow/crossbow + ammunition attack, `ChaosSpell.distanceAttack`). With a weak crossbow (attack 30 instead
of 77) the paladin's Final Verdict drops from ~1840 to ~860, Dawnpiercer from ~520 to ~310 and the auto attack from 185 to 111 per second.

Healing (formula averages, magic level 100, per target): Purifying Wellspring ~1800 every 6s to the whole party within 3 sqm, Verdant Sanctuary ~4800 over 8s
every 30s; for comparison stock Grand Mending ~1100 (self), Circle of Mending ~880.

### Healing (the Illusionist healer pass)

The Illusionist is the best healer, for one ally and for the party, and keeps its party attack buffs (docs/CLASSES.md). Rules and
numbers: `data/scripts/chaos/healing_rules_core.lua` (`ChaosHealing.cfg`), glue `healing_rules.lua`, tests
`server/tests/healing_rules_test.lua`.

- **Weaver's Grace** (Illusionist passive): heals it casts on another player are +16% (stock heals included; its self heals are not).
  It was +5% until the role rebalance (2026-10-10): raised so the Illusionist stays at least 12% above the Iron Sage.
- **Mirror Mend** (96) and **Lucid Reverie** (97): the table above. Ids 96 and 97 are free in the base server's spells.xml, the
  client's stock spell list and the Chaos block, and outside the class lines' reserved ranges.
- **Shared Phantasm** (keystone 621): party members also heal for 4% of the damage they deal to a marked enemy (healed by the
  Illusionist, collected per server tick); the +12% damage stays.
- **PvP healing reduction** (every class): a player in PvP combat receives 30% less healing (any heal that passes onHealthChange:
  spells, potions, Shared Phantasm; not regeneration conditions or auras). PvP combat = damaged by or damaging a player (or a
  player's summon) in the last 10 s, fight-locked by a player attack, in an arena match, or in the siege arena during a match.

Measured on the test server, every heal cast through its script by one character (intelligence 20, which the engine adds to
every non-physical value, so heals are x1.2 for every class), on itself and on a second player in its party: a same-level
Juggernaut (5562 health at level 300, 18162 at level 1000). Magic level 100 / 140 for the casters (Illusionist, Mystic, Lich),
Sentinel ml 25 / 40 and sword 110 / 140, Iron Sage fist 110 / 140, Ranger line ml 30 / 40, Warrior line ml 10 / 12; no passive
tree, no gear. 4 to 16 casts per spell (12-16 for the Illusionist's kit and the stock heals); Circle of Mending by its words in
the game client (its stock script finds no targets from the harness). Rotation model on those averages: 60 s, every spell on
its cooldown, one lock per spell group (healing / attack / support), always the ready spell with the most healing per second of
lock; mana not limited (Mana/min shows the cost). "Group" = 4 allies in range of every party heal (a party heal heals each
the same). Formula-only parts: the Sentinel aura (0.4% of the ally's max health per second, per ally), the Iron Sage's Kindled
Breath heal over time (+60%), Chi Ward (an absorb shield, counted as healing on the ally). Not in the numbers: potions (any class,
one per second; mages only have the weak health potions), Shared Phantasm (depends on the party's damage: ~4% of it), the
Beastmaster's Wild Bond (heals companions only) and the Bone Lord's banner (minions only).

| Level | Class | On another player /s | Heal per mana | Group, 4 allies /s | Mana/min (group) | Self /s | Biggest single cast on an ally |
|---|---|---|---|---|---|---|---|
| 300 | Illusionist (before) | 1570 | 10.1 | 3950 | 8280 | 1555 | 3140 |
| 300 | Illusionist (after, Weaver's Grace +5%) | 1797 | 10.3 | 4429 | 9320 | 1538 | 3261 |
| 300 | **Illusionist (Weaver's Grace +16%, 2026-10-11)** | 1985 | 11.4 | 4893 | 9320 | 1538 | 3602 |
| 300 | Mystic (base class) | 1473 | 10.2 | 3363 | 7660 | 1456 | 3140 |
| 300 | Lich (Necromancer line, same stock heals) | 1473 | 10.2 | 2811 | 8960 | 1547 | 3140 |
| 300 | Elementalist | 0 | 0.0 | 0 | 0 | 1456 | 0 |
| 300 | Sentinel (+ aura 0.4%/s) | 92 | 4.2 | 235 | 1000 | 150 | 2668 |
| 300 | Iron Sage (Chi Ward = absorb) | 136 | 8.2 | 136 | 1000 | 302 | 1630 |
| 300 | Iron Sage, the second healer (2026-10-10) | 1591 | | 3709 | 2550 | 1591 | 3744 |
| 300 | **Iron Sage, the second healer (2026-10-11)** | 1765 | | 4039 | 2550 | 1765 | 4356 |
| 300 | Ranger line | 0 | 0.0 | 0 | 0 | 798 | 0 |
| 300 | Thief line (Shadow Mend) | 0 | 12.9 | 0 | 0 | 466 | 0 |
| 300 | Warrior line | 0 | 0.0 | 0 | 0 | 359 | 0 |
| 1000 | Illusionist (before) | 2205 | 14.2 | 5738 | 8280 | 2222 | 4595 |
| 1000 | Illusionist (after, Weaver's Grace +5%) | 2722 | 15.7 | 6780 | 9290 | 2317 | 4736 |
| 1000 | **Illusionist (Weaver's Grace +16%, 2026-10-11)** | 3007 | 17.3 | 7490 | 9290 | 2317 | 5232 |
| 1000 | Mystic (base class) | 2039 | 14.1 | 4812 | 7660 | 2048 | 4595 |
| 1000 | Lich (Necromancer line, same stock heals) | 2039 | 14.1 | 4091 | 8960 | 2267 | 4595 |
| 1000 | Elementalist | 0 | 0.0 | 0 | 0 | 2048 | 0 |
| 1000 | Sentinel (+ aura 0.4%/s) | 309 | 14.2 | 825 | 1000 | 373 | 8218 |
| 1000 | Iron Sage (Chi Ward = absorb) | 302 | 18.1 | 302 | 1000 | 682 | 3620 |
| 1000 | Iron Sage, the second healer (2026-10-10) | 2375 | | 5513 | 2550 | 2375 | 5136 |
| 1000 | **Iron Sage, the second healer (2026-10-11)** | 2525 | | 5867 | 2550 | 2525 | 5544 |
| 1000 | Ranger line | 0 | 0.0 | 0 | 0 | 1180 | 0 |
| 1000 | Thief line (Shadow Mend) | 0 | 10.0 | 0 | 0 | 1201 | 0 |
| 1000 | Warrior line | 0 | 0.0 | 0 | 0 | 733 | 0 |

**Shadow Mend** (spell 98, `saen umh`, the Thief line's self heal; level 25, 40 mana (2% of the maximum mana until 2026-10-21), cooldown 1.5 s (2 s until 2026-10-20), healing group 1 s; Thief,
Ninja, Samurai): level x 0.5 + magic level x 20 + 5% of the maximum health (+-10%; it was level + magic level x 10 + 4%), x1.3 while Shadow Veil is up; healing does not
end the veil (`Chaos.classes.shadowMend`, `ChaosClasses.shadowMendRange`, script `chaos/thief/shadow_mend.lua`). Id 98 is free in
the base server's spells.xml, the client's stock spell list and the Chaos block. Measured on the test server by its words in the
game client (a male Thief, intelligence 20, no tree, no gear, hurt to 20% before each cast): level 300 magic level 30 (4485
health) 932 per cast (12 casts, 878-974), 1250 veiled (5 casts); level 1000 magic level 40 (42 with the stat bonus, 14565
health) 2401 (12 casts, 2271-2497), 3140 veiled (4 casts). Under the first formula (every 2 s) that was 466 / 1201 per second on itself: 42% under the Ranger
line's self heal (798 / 1180) at level 300 (see "Shadow Mend rebalance C5" below), well below the Illusionist (1538 / 2317 on itself, and the line heals nobody else). Potions stay
the Royal Paladin's. The cost is `manapercent="2"` (2% of the maximum mana; it was a flat 80 mana, 11.6 / 30.0 healed per mana,
far above every other class at level 1000): measured 72 mana at level 300 (3612 mana) and 240 at level 1000 (12012 mana), so
12.9 / 10.0 healed per mana, about the Mystic's stock heals (10.2 / 14.1). The client shows the current cost
(`game_chaosspells` keeps the entry's mana at 2% of the player's maximum mana; the spellbook shows "2%").
**Since 2026-10-21 the cost is a flat 40 mana** at every level ("Fixed spell costs" below: no spell costs a share of
the maximum mana any more): 28.1 / 57.2 healed per mana at level 300 / 1000 (`rotation_sim.py --heal`), 1600 mana a
minute on every cooldown, 14% of a level-25 Thief's pool of 285.

**Shadow Mend rebalance (C5, 2026-10-20).** Report: "the Thief's healing is too low". Measured with
`python3 -I server/tools/rotation_sim.py --heal` (the new mode: the formula of `chaos_constants.lua`, the cooldown and
`manapercent` of `spells_chaos.xml`, the base health and mana pool of the data, magic level 30 / 40, intelligence x1.2) against
the measured self heals above. Cause: the old formula grew 2.6x from level 300 to 1000 (Ranger line and Illusionist: 1.5x) and
was 42% under the Ranger line at level 300, the level where players judge it. Cheaper levels now come from the magic level
(20 per point, it hardly grows) and not from the level.

| Level | Formula / cooldown | Cast (avg) | Per second | Heal per mana | Mana/min | Ranger line | Illusionist |
|---|---|---|---|---|---|---|---|
| 300 | before: level + ml x 10 + 4%, 2 s | 901 | 450 | 14.8 | 1821 | 798 | 1538 |
| 300 | **after: level x 0.5 + ml x 20 + 5%, 1.5 s** | 1126 | **751** | 18.5 | 2428 | 798 | 1538 |
| 1000 | before | 2264 | 1132 | 11.3 | 6021 | 1180 | 2317 |
| 1000 | **after** | 2290 | **1527** | 11.4 | 8028 | 1180 | 2317 |

(The tool uses the base health and mana pool, so it is ~4% under the harness' 466 / 1201 before; the ratio is what counts.)
After: +67% at level 300, +35% at level 1000; level 300 within 6% of the Ranger line (the harness gap suggests ~780), level
1000 above it (+29%) and still 34% under the Illusionist (who also heals the party). The mana cost stays 2% of the pool: the
mana per minute rises with the faster cooldown, 2428 of a 3035 pool at level 300 (a Thief that only heals runs out after ~75 s,
and the attack rotation of `--mana` still runs 83 s). Test: `server/tests/class_kit_test.lua` (Ranger line floor, Illusionist
ceiling, cooldown 1500). Not re-measured in the game client after the change. (The cost columns above are the 2% of
that pass; since 2026-10-21 a cast costs 40 mana: "Fixed spell costs".)

Before -> after for the Illusionist: on another player +14% / +23% (level 300 / 1000), the party +12% / +18%, heal per mana up,
self heal unchanged. Lead after: on another player +22% / +33% over the next class (the Mystic and the Necromancer line share the
stock Kindred Mend), the party +32% / +41% over the base Mystic and +58% / +66% over the Lich (the next ascended class: the
Necromancer line has the Mystic's stock heals, Circle of Mending and Kindred Mend included). The biggest single cast on an ally
stays the Sentinel's Lay on Hands at level 1000 (35% of the ally's max health, every 60 s): its emergency heal and tank-support
identity; at level 300 Heartwood Embrace is bigger. The Sentinel (aura, Lay on Hands, Consecration) and the Iron Sage (Chi
Ward, Kindled Breath) stayed far behind as healers (a tank-support and a bruiser). Since the role rebalance (2026-10-10) the Iron
Sage is the second healer (rows in bold: Kindled Breath on the most hurt ally, Mantra of Stone heals the party; Chi Ward as before;
the model of this table, the per-cast heals checked in game), between the Mystic and the Illusionist.

Owner targets (2026-10-11): the Iron Sage about +20-25% over the Mystic, the Illusionist at least ~12% over the Iron Sage, one
ally and group, both levels. Kindled Breath on the Iron Sage is now fist x 33 (was level x 0.5 + fist x 27) and the Mantra of
Stone pulse level + fist x 26 (was x 24); Weaver's Grace +16% (was +5%; the Illusionist rows above are the +5% rows x 1.16/1.05,
the multiplier unit-tested in `healing_rules_test.lua`). Iron Sage over the Mystic: one ally +20% / +24% (level 300 / 1000),
group +20% / +22%. Illusionist over the Iron Sage: one ally +12% / +19%, group +21% / +28%.

PvP check (two clients, level 300): a real auto attack from the second player fight-locks it and puts both in PvP combat;
heals then land at x0.70 (a flat 1000 heal: 1200 -> 840 on the Illusionist, 1260 -> 882 with Weaver's Grace on the other
player), and are back to full 10 s after the last hit. So the Illusionist heals less in PvP than before this pass: about
1260 per second on a partner and 1080 on itself at level 300 (1570 / 1555 before), against the engine's halved player damage
(e.g. Hail of Dawn ~1830 per cast on a level 300 player): a focused Illusionist still dies; arena and siege rules unit-tested
(not run in a live match).

### Thief dual wield and attack speed (2026-10-23; owner: "thief ... dual wield de daggers ... atacar mais rápido ... empatado com o monk"; computed, not measured in game)

Attack interval (vocation `attackspeed`, ms; the weapon's own speed is scaled by it / 2000, src-patch 0002): Thief 1600 -> **1500**
(= Monk), Ninja 1400 -> **1300** (= Shadowfist), Samurai 1800 -> **1700** (= Iron Sage); every other class 2000. The Thief is the
fastest base class together with the Monk; the three ascended pairs tie. The Thief now dual wields as the Ninja did.

Damage per second stays where it was balanced above (the Thief 54-58% of its rotation in "Auto attack power", the measured Ninja and
Samurai totals): the weapon hits of the three are cut by new / old interval, and the Thief's main-hand hit by
1 / (1 + 0.5 x off-hand ratio) while it holds a dagger in each hand. Twin Fangs (Ninja tree) and the ratio of the two daggers' attacks
(clamped 0.5 - 1.25) are on top. Spells, poison (computed from the uncut hit) and the Ninja's own off-hand share are not cut.

| Class | Interval before -> now | Hits per second x | Main-hand hit x | Off-hand strike | Auto attack per second, equal daggers |
|---|---|---|---|---|---|
| Thief (two daggers) | 1600 -> 1500 | 1.067 | 1500/1600 x 2/3 = 0.625 | 0.5 x main = 0.3125 (of the old hit) | 1.067 x (0.625 + 0.3125) = **1.000** (before: 1.000, one dagger) |
| Thief (one dagger, nothing in the off hand) | 1600 -> 1500 | 1.067 | 0.9375 | none | **1.000** |
| Ninja | 1400 -> 1300 | 1.077 | 0.929 | 0.5 x main | 1.077 x 0.929 x 1.5 = **1.500** (before: 1.500) |
| Samurai | 1800 -> 1700 | 1.059 | 0.944 | none | **1.000** |

The Thief's total per swing is unchanged (a dagger swing used to be one hit; it is now two hits adding up to that), so the class
stays in its balance band and the Ninja (the one that always dual wielded) stays 50% above a single dagger as before. Attack speed
modifiers (item and gem `attackspeed`, dexterity) still work: they shorten the vocation's interval in the engine, and the cap
(src-patches 0011 and 0088, `minPlayerAttackInterval` 333 ms since O426, 1000 ms before) is far from the Ninja's 900 ms base (O429): its off-hand strike is limited to 1.5 per second
(`attack_rate_config.lua`) and a hit keeps its full damage at any rate, see server/README.md "Attack speed cap". The hit cut now / was above is a fixed ratio of this tie decision; the XML intervals of this table were all lowered by O429 (Ninja 900, Thief 1000, Samurai 1150).
Test: `tests/classes_test.lua` (the vocation XML against `Chaos.classes.attackSpeed`, the Thief tied with the Monk and faster than
every class outside the two lines, the damage per second of every entry, the neutral cut with equal and unequal daggers).

### Thief line (Thief, Ninja, Samurai)

Ascension at level 100 (the Ascendant Oracle, data/scripts/chaos/ascension.lua). The kit's mechanics are scripted in
`data/scripts/chaos/thief_combat.lua` (rules in `classes.lua`, numbers in `Chaos.classes`, chaos_constants.lua):

- **Evasion** (passive): 8% Thief, 12% Ninja, 5% Samurai chance to dodge a melee or ranged hit (monster attacks and player weapons),
  shown with `ChaosCombatFx.dodge`. Measured: 4 dodges in a 20 s fight against three Behemoths. Since O464 the evasion is one of the
  dodge sources of the player defence layer (gear, sets and the class evasion add up; ONE roll against the sum, at most 75, attack
  hits only; `server/README.md` "Player defence (O464)"): the numbers of the class do not change.
- **Weapon strikes**: the damaging spells deal their physical damage with a weapon origin (melee or ranged), so the weapon rules apply to
  them too: the stealth crit, Poison Blades, the Bushido crit, and the Ninja's off-hand strike after Shadow Step.
- **Area strikes** (2026-10-15, `chaos/_blades.lua`): Blade Flurry (all three, a weapon strike on every monster around
  the caster) and Iaido Sweep (Samurai, the target and the monsters in a 3 x 2 cut in front): "Pack farming for every
  class" below.
- **Dual wield** (Thief and Ninja since 2026-10-23, balance below): a one-handed sword in each hand (the shield hand takes it only with `server/src-patches/0002`); every melee hit of
  the main hand is followed 0.15 s later by an off-hand strike for 50% of it x (off-hand attack / main-hand attack, clamped 0.5-1.25).
- **Level factor**: dropped with the class trees (docs/CLASSES.md "Phase 2b"); see "Classes with the passive trees" below for the
  line's damage factor and the numbers measured with tree builds.

Measured on the dummies like the tables above, but as a timed rotation (`ztest/thiefrot.lua`: 90 s, auto attack on the main dummy,
spells on cooldown with the 2 s group cooldowns, buffs kept up) and **without any passive tree points**; auto attack alone over 60 s.
Level 300: sword 110, embersage sword (atk 55, 1800 ms) and for the Ninja a second one in the off hand. Level 1000: sword 140, the
level 1000 paladin armour set (the line wears what the Paladin wears) and the Dawnforged Blade (atk 65), two for the Ninja.

| Level | Class | Auto attack | Total single target | Total 5 targets | Mana/min | Max health |
|---|---|---|---|---|---|---|
| 300 | Ninja | 609 | **1050** | 1385 | 4600 | 4426 |
| 300 | Samurai | 309 | 968 | 968 | 3800 | 4777 |
| 300 | Thief | 321 | 728 | 728 | 1470 | 4426 |
| 1000 | Ninja | 1010 | **2837** | 3710 | 4600 | 14506 |
| 1000 | Samurai | 491 | 2376 | 2376 | 3800 | 15697 |
| 1000 | Thief | 588 | 1802 | 1802 | 1470 | 14506 |

Against the tables above: the Ninja is at the paladin's crossbow level (1074 / 2770), the Samurai a little below in sustained damage with
more health (Iaijutsu averages ~1700 at level 300 and ~5300 at level 1000 before crits, formula values; Counter Stance answers are not in these numbers: measured
7 parries of 8 stances against two Behemoths), and the Thief in the middle (between the knight and the illusionist at level 300).
The auto attack alone is noisy (a 30 s sample varies by ~15%).

### Necromancer line (Necromancer, Lich, Bone Lord)

**Tested in game (phase B); the measured rotation is after the formula table.**
Ascension at level 100 (the Ascendant Oracle), behind the store unlock of the Necromancer (`class_unlocks.lua`). Numbers:
`data/scripts/chaos/necro_config.lua`, rules: `necro_core.lua`, minions: `necro_minions.lua`, curse and bone shield:
`necromancer_combat.lua`.

- **Minions** are summons (Game.createMonster + setMaster) of three monster types without attacks of their own
  (`monster/monsters/chaos/necro_*.xml`): Risen Skeleton (Necromancer, Bone Lord; melee), Lich Shade (Lich; death bolts
  from 4 sqm), Bone Golem (Bone Lord; slams everything next to it and taunts the monsters within 3 sqm). Every 2 s
  (golem 2.5 s) a minion that reaches the owner's target hits it, and the hit is **dealt as the owner**: it counts like
  the owner's own damage for experience (the engine would give half for a summon's share), loot (the engine skips the
  rarity roll when a summon lands the last hit), corpse ownership, bounties, leaderboards, the hunt tracker and curses.
  Hit: (level x 0.24 + magic level x 0.5) x class factor (Necromancer 1, Lich shade 2.4, Bone Lord skeleton 0.6 + 75%
  splash on the enemies next to the target, golem 1.8); health: (200 + level x 9 + magic level x 6) x class factor
  (1 / 2.5 / 1.2 / golem 4). Caps: Necromancer 1 / 2 (level 40) / 3 (80) / 4 (200) skeletons; Lich 1 shade; Bone Lord
  5 / 6 (400) skeletons + the golem.
- **Summon spells and the total cap (2026-10-18)**: Raise Bone Warrior / Archer / Mage (levels 8 / 12 / 16, mana 50 / 60 / 70, 4 s)
  each create one minion; hit and health use the skeleton formula above with a per-kind factor (`necro_config.lua`
  `minions.warrior|archer|mage.mult`: warrior hit 1.0 / health 1.8, archer 1.25 / 0.6, mage 1.35 / 0.6) and then the class
  factor (a Lich's single minion is x2.4 / x2.5, a Bone Lord's x0.6 / x1.2). The warrior has the most health, the archer and the
  mage hit harder from a distance and break sooner. All minions of the line count together (skeletons, shade, golem and the
  three kinds) against the class's **total cap** (`minions.classes[].total`): Necromancer 3, Lich 1, Bone Lord 6 (7 from
  level 400); the passive tree's Legion (+skeletons) raises it by the same number. When the cap is reached, the next
  summon (any spell, Raise Dead and the Bone Golem included) first dismisses the OLDEST minion (a puff, no corpse, no loot)
  and then creates the new one (`necro_lib.lua` `M.raise`, pure rule `necro_core.lua` `N.makeRoom`; tested by
  `tests/necro_test.lua` and `tests/necro_summon_test.lua`). Raise Dead keeps its per-kind caps (they still stop it with
  "Your army is complete") but the total wins: a Necromancer's old skeleton cap of 4 is never reached, the Lich and the
  Bone Lord keep their old sums. The level 8 rule is untouched (Bone Spear 8; the summons are support spells, not in the
  rotation model, so `rotation_sim.py --mana --check` is unchanged). Mana: the three together cost 180, Raise Dead 60 (120
  from nothing); a Necromancer's pool at level 16 is over 400. Assumption: ids 176, 192, 193 are free on the installed server
  (they were ammunition conjure spells that the `archery` step switches off; `register_spells.py` skips them).
- **Raise Dead** uses empty corpses only (never destroys loot; yours, your party's or nobody's), else raises one from
  nothing for twice the mana. Minions follow and are brought back past 7 sqm or across floors, rest while the owner
  stands in a protection zone (monsters cannot enter one) and rise again outside, and go with the owner's logout or death.
- **Withering Curse** (+15% damage taken from everyone, the Lich's +25% and spread to 2 more; monsters only, players
  just rot), **Soul Rot** (6 s death DoT that jumps on death), **Life Siphon** (heals 50% of the damage),
  **Corpse Explosion** (needs corpses), **Banner of Bones** (+30% minion damage, -25% taken, 3% regen/s for 20 s),
  **Bone Offering** (a skeleton bursts in 2 sqm; -20% damage taken for 6 s).
- **Soul Hoard** (Lich): +25% spell damage while the shade slot is empty: the Lich plays with its shade or without.
- **Level factor**: dropped with the class trees; see "Classes with the passive trees" below.

Planned numbers (formula model, not measured yet): a 60 s rotation with the 2 s group cooldown, every spell on its
cooldown, the curse always up, minions hitting all the time, the wand's auto attack from the mage tables (110 / 380 per
second), no passive tree, magic level 100 at level 300 and 140 at level 1000. 5 targets: the five dummies side by side
(the minions' main target plus four neighbours). Corpse Explosion is not in the numbers (the dummies leave no corpses).

| Level | Class | Minions | Total single target | Total 5 targets | Mana/min | Max health (no gear) |
|---|---|---|---|---|---|---|
| 300 | Lich (with its shade) | 1 | **~1000** | ~1280 | ~5050 | 2229 |
| 300 | Lich (no shade, Soul Hoard) | 0 | ~990 | ~1360 | ~5050 | 2229 |
| 300 | Bone Lord | 5 + golem | ~830 | **~2110** | ~3850 | 2813 |
| 300 | Necromancer | 4 | ~640 | ~640 | ~1600 | 2521 |
| 1000 | Lich (with its shade) | 1 | **~2670** | ~3580 | ~5050 | 7129 |
| 1000 | Lich (no shade, Soul Hoard) | 0 | ~2640 | ~3830 | ~5050 | 7129 |
| 1000 | Bone Lord | 6 + golem | ~2330 | **~5780** | ~3850 | 9113 |
| 1000 | Necromancer | 4 | ~1760 | ~1720 | ~1600 | 8121 |

Against the tables above: the Lich sits in the single-target bracket (Ninja 1050 / 2837, Paladin 1074 / 2770); the Bone
Lord is second in area damage behind the Elementalist (2815 / 6427) and below the Lich on one target; the Necromancer
before its ascension is at the Thief's level (728 / 1802).

**Measured in game (phase B, 2026-10-09/10)**, the same way for the three lines: level 300 test characters without passive tree
points (stat window 20 in every stat, as for the tables above), every spell cast through the client (words, cooldowns and mana as
the table above; group cooldowns from the server), a 60 s window after a 12-24 s warm-up (minions raised, buffs up), damage =
health the dummies lost (5 000 000 health, so nothing died), auto attack on the main dummy. 1 target: one dummy; 5 targets: the
main dummy and four around it (east of the caster: (1,0), (1,-1), (1,1), (2,0), (2,-1)), the same rotation. Mana/min = the
spells' mana (a caster's wand costs 25 more per hit). Same harness, the Ninja at level 300 (sword 110, two embersage swords):
**1001** / 1323, mana 4400 (the table above: 1050 / 1385 / 4600), so these numbers sit next to the earlier ones.
Casters: magic level 100 (104 with the test gear), the gilded eldritch wand (level 250, 95-115 fire). Rotation: curse on cooldown,
Raise Dead while below the cap (from nothing when no corpse), the class spells, Bone Spear as the filler; Corpse Explosion is
left out (the dummies leave no corpses).

| Level | Class | Wand | Total single target | Total 5 targets | Mana/min | Max health (no gear) |
|---|---|---|---|---|---|---|
| 300 | Lich (with its shade) | 99 | **1113** | 1678 | 4780 | 2229 |
| 300 | Bone Lord (5 skeletons + golem, Bone Offering on cooldown) | 89 | 928 | **1940** | 4790 | 2813 |
| 300 | Necromancer (4 skeletons) | 92 | 706 | 735 | 1760 | 2521 |

Against the estimate (1000 / 1280, 830 / 2110, 640 / 640): within ~10% on one target; the Lich's 5-target number is higher (the
curse spreads to two more, Soul Rot jumps). The Lich is a little above the Ninja on one target (+11%), the Bone Lord below the
Elementalist's area numbers, the Necromancer at the Thief's level: no change. Single casts (level 400, magic level 109): Bone
Spear ~430 + ~250 on the creature behind, Withering Curse x1.15 on every later hit (minion hits included), Life Siphon ~1400
healing 585, Soul Rot ~2860 over 6 s, Corpse Explosion ~1900 + ~540 per neighbour (refused and no mana spent without corpses).
Seen in game: Raise Dead seals the corpse it used (the green circle) and never touches one with loot, raises from nothing for 120
mana, refuses past the cap (3 skeletons at level 100, 4 at level 300, the Bone Lord 6 + the golem at level 400); minions rest in a
protection zone and rise outside; a kill by a minion gives the owner the full experience and the loot.

### Monk line (Monk, Shadowfist, Iron Sage)

**Tested in game (phase B); the measured rotation is after the estimate table.**
Ascension at level 100 (the Ascendant Oracle), behind the store unlock of the Monk (`class_unlocks.lua`). Rules and every number:
`ChaosMonk` in `data/scripts/chaos/monk_chi_core.lua`; combat glue `data/scripts/chaos/monk_combat.lua`.

- **Unarmed**: the engine's fist hit (attack 7, no vocation multiplier) is rescaled for a Monk to a fist attack of 40 + level x 0.025 (max 60)
  x meleeDamage 1.2 (Iron Sage 1.1); about x5 at level 300. Attack speed: the vocation's (1500 / 1300 / 1700 ms) minus dexterity.
- **Chi** (max 5, gone after 12 s untouched): +1 per melee hit (at most one per 2 s), +2 Ashen Fist, +1 Pressure Points. Finishers spend all of
  it and do x(0.30 + 0.14 x chi) of their 5-chi value (0.44 at 1 chi). The kit's damage is ORIGIN_SPELL; physical, blocked like a spell.
- **Strike formula** (like the Thief line's): (level / 5 + power x a + b), power = fist skill x fist attack (a staff: club skill x
  its attack). The level factor (x2 at level 1000) was dropped with the class trees ("Classes with the passive trees" below).
- **Shadowfist**: a finisher opens a 4 s focus: weapon hits and strikes crit (x1.5) with 2.5% per chi spent (was 8%, see the
  measurement below). Pressure Points: +5% per stack.
- **Evasion**: 6% Monk, 8% Shadowfist, 4% Iron Sage against melee and ranged hits (the +25% window of Mistborne Step went with the spell, O254).

**Estimate, not measured, with the former focus crit (8% per chi)** (`ztest`-style rotation computed from the formulas: 90 s, the auto attack averaged from the formula, dexterity 20,
the 2 s group cooldown, best ready spell, finishers at 4+ chi, Pressure Points kept at 5 stacks; no passive tree; skill 110 at level 300, 140 at
level 1000; no armour on the target). The "5 targets" column is the area-first rotation (Whirling Heel before the single-target finishers).

| Level | Class | Auto attack | Total single target | Total 5 targets | Mana/min | Max health (est.) |
|---|---|---|---|---|---|---|
| 300 | Shadowfist | 414 | **~1020** | ~1340 | ~3400 | ~4430 |
| 300 | Monk | 255 | ~590 | ~880 | ~1700 | ~4430 |
| 300 | Iron Sage | 208 | ~530 | ~750 | ~2100 | ~5010 |
| 1000 | Shadowfist | 743 | **~2930** | ~4020 | ~3400 | ~14500 |
| 1000 | Monk | 458 | ~1600 | ~2590 | ~1700 | ~14500 |
| 1000 | Iron Sage | 374 | ~1490 | ~2220 | ~2100 | ~16490 |

Target: the Shadowfist in the single-target bracket with the Ninja (1050 / 2837) and the crossbow Deadeye (1074 / 2770); the Iron Sage tanky with
modest damage, below the knight (639 / 1957), paid back by Chi Ward (~1630 absorb at level 300, ~3620 at level 1000, every 12 s), Mantra of
Stone (-8% for the party) and the stun. The Shadowfist's area value at level 1000 (~4020, Whirling Heel with the focus crit) is above the
Ninja's 3710: watch it in phase B (lower `whirlingHeel` or exclude area strikes from the focus crit if it holds). With 2.5% per chi
the same estimate gives Shadowfist 383 / ~930 / ~1210 at level 300 and 687 / ~2660 / ~3620 at level 1000 (auto / one target /
5 targets): the area value is below the Ninja's 3710 now.

**Measured in game (phase B, 2026-10-09/10)**, the same way for the three lines: level 300 test characters without passive tree
points (stat window 20 in every stat, as for the tables above), every spell cast through the client (words, cooldowns and mana as
the table above; group cooldowns from the server), a 60 s window after a 12-24 s warm-up (minions raised, buffs up), damage =
health the dummies lost (5 000 000 health, so nothing died), auto attack on the main dummy. 1 target: one dummy; 5 targets: the
main dummy and four around it (east of the caster: (1,0), (1,-1), (1,1), (2,0), (2,-1)), the same rotation. Mana/min = the
spells' mana (a caster's wand costs 25 more per hit). Same harness, the Ninja at level 300 (sword 110, two embersage swords):
**1001** / 1323, mana 4400 (the table above: 1050 / 1385 / 4600), so these numbers sit next to the earlier ones.
Monks: fist 110, unarmed, magic level 15. Rotation: finishers at 4+ chi (Shadowfist Flurry, then Sundering Palm; Iron Palm
first for the Iron Sage; Whirling Heel first on 5 targets), Pressure Points on cooldown (Shadowfist), Ashen Fist as the builder.

| Level | Class | Auto attack | Total single target | Total 5 targets | Mana/min | Max health (no gear) |
|---|---|---|---|---|---|---|
| 300 | Shadowfist (focus crit 8% per chi, before) | 467 | 1258 | 1258 (area rotation 1228) | 3400 | 3689 |
| 300 | Shadowfist (2.5% per chi, now; see below) | 395 | **1076** | 1076 (area rotation 1023) | 3400 | 3689 |
| 300 | Monk | 282 | 708 | 802 | 1400 | 3689 |
| 300 | Iron Sage | 220 | 602 | 662 | 2170 | 4273 |

Against the estimate (1020 / 1340, 590 / 880, 530 / 750): every Monk deals ~15-25% more on one target than estimated, the area
numbers are lower (Whirling Heel only reaches the dummies next to the Monk: 3 of the 5). **The Shadowfist was above its bracket**:
1258 against the Ninja's 1001 in the same harness (+26%), most of it the focus crit on the auto attack (467 per second). Max health: the Monk's gain is the
Thief's (12 per level), 3689 at level 300 without gear, not the ~4430 the estimate assumed. Seen in game: the chi HUD under the
character (pips, tooltip "Chi n / 5"), chi +1 per melee hit (one per 2 s), +2 Ashen Fist, +1 Pressure Points, gone after 12 s on
the server and the HUD; finishers spend all of it; Chi Ward on a named party member (1630 at level 300, ~1630 estimated) or the
most hurt one, Mantra of Stone -8% on the party member, Iron Palm stops a Behemoth's attacks for the stun, Mistborne Step rolls
3 sqm, Kindled Breath ~1790 at 5 chi (level 400).

**Shadowfist focus crit lowered (2026-10-10)**: `ChaosMonk.cfg.focus.critPerChi` 0.08 -> 0.025 (12.5% at 5 chi instead of 40%),
the auto attack still in the window. The math, same harness (fresh test server, level 300, single-target rotation, 60 s):
- Crit-free total B0 (critPerChi set to 0 live): 1007, 1008 -> **B0 ~ 1008**.
- 0.08: 1253, 1172, 1173 here and 1258 above, mean 1214 = B0 x 1.20. Counted rolls: 123 hits in the focus window in 72 s, 45
  crits (37%), average chi spent 5.0, i.e. the window covers nearly every hit (a finisher every ~6 s, 4 s window, the
  flurry and the next strikes inside it). So total ~ B0 x (1 + 0.5 x 5 x critPerChi), and 0.08 gives +20%.
- Target: a small lead over the Ninja's 1001, ~1050-1100: critPerChi = (T / B0 - 1) / 2.5 = 0.017-0.037; 0.025 for ~1071.
- Measured with 0.025: 1061, 1114, 1062, 1075 (set live) and 1125, 1038, 1057 (the repo value after a restart): **mean 1076**
  (+8% over the Ninja; the run-to-run spread is +-40, the auto attack's random rolls). 0.03 measured 1103 (6 runs).
  Area rotation on 5 dummies: 1023 total (was 1228); the single-target rotation stays the best on 5 (~1076).
- Level 1000 (formula, not measured): the estimate above without crit gives 2535 on one target; scaled by the level 300
  measured / estimated ratio without crit (1008 / 887 = 1.14) that is ~2880, x 1.0625 for the crit = **~3060** against the
  Ninja's 2837 and the Deadeye's 2770 (+8% / +10%, the same lead as at level 300; with 8% it was ~3450, +22%). Area: ~3620
  estimated, below the Ninja's 3710.

### Templar line (Templar, Inquisitor, Sentinel)

**Tested in game (phase B); the measured rotation is after the estimate table.**
Ascension at level 100 (the Ascendant Oracle). Locked behind the store's class unlock (docs/CLASSES.md, "Class lock").
Mechanics in `data/scripts/chaos/templar_combat.lua`, ids, numbers and rules in `templar_aura_core.lua` (`ChaosTemplar.cfg`).
Power P = the best of sword, club and axe skill x the main-hand weapon's attack; strikes are
`(level/5 + P x a + magic level x b + c)` (the level factor, x2 at level 1000, stood in for the passive tree and was dropped with the
class trees; "Classes with the passive trees" below). The spells are in the table above.

Passives: the defence aura (Templar -6% within 4 sqm, Inquisitor -4% within 3, Sentinel -12% within 5 and 0.4% max health per
second; the strongest aura counts) and Radiant Strikes (a holy strike for 15% / 25% / 10% of each melee weapon hit).

Formula estimates, with the gear and skills of the Thief-line runs (level 300: sword 110, a one-handed blade of attack 55, magic
level ~25; level 1000: sword 140, attack 65, magic level ~40), no passive tree points, the auto attack scaled from the Thief's
measured one (attack speed 2000 instead of 1600, weapon hits x1.0) plus Radiant Strikes, a 90 s rotation with the 2 s group
cooldowns, Judgement and Zealotry at their uptime (2/3):

| Level | Class | Auto attack (+ Radiant) | Total single target | Total 5 targets | Mana/min | Base max health |
|---|---|---|---|---|---|---|
| 300 | Templar | ~245 | ~560 | ~900 | 1500 | 4273 |
| 300 | Inquisitor | ~270 | ~940 | ~1770 | 5800 | 3981 |
| 300 | Sentinel | ~210 | ~530 | ~870 | 1500 | 4273 |
| 1000 | Templar | ~450 | ~1510 | ~2780 | 1500 | 14073 |
| 1000 | Inquisitor | ~490 | ~2640 | ~5550 | 5800 | 13081 |
| 1000 | Sentinel | ~390 | ~1450 | ~2720 | 1500 | 14073 |

Toughness against weapon attacks (estimate): Juggernaut x0.765 damage taken (Iron Will -25% at 40% uptime, Bulwark 15% block),
15 hp per level -> 19.6 effective hp per level; Sentinel x0.81 (own aura -12%, Aegis of Faith -40% at 20% uptime) with 14 hp per
level -> 17.3, about 88% of the Juggernaut, plus 0.4% max health per second. A party member next to a Sentinel takes 12% less
damage and regenerates 0.4% per second (next to a Templar 6% less).

Targets for the measurement (phase B): the Inquisitor's 5-target total near the Berserker's, the Templar in the knight's range,
the Sentinel the lowest damage of the line; and the party test: the same level 300 Mystic among four Behemoths for 60 s without
healing, alone and with a Sentinel 3 sqm away (expected: ~12% less damage taken plus the regeneration).

**Measured in game (phase B, 2026-10-09/10)**, the same way for the three lines: level 300 test characters without passive tree
points (stat window 20 in every stat, as for the tables above), every spell cast through the client (words, cooldowns and mana as
the table above; group cooldowns from the server), a 60 s window after a 12-24 s warm-up (minions raised, buffs up), damage =
health the dummies lost (5 000 000 health, so nothing died), auto attack on the main dummy. 1 target: one dummy; 5 targets: the
main dummy and four around it (east of the caster: (1,0), (1,-1), (1,1), (2,0), (2,-1)), the same rotation. Mana/min = the
spells' mana (a caster's wand costs 25 more per hit). Same harness, the Ninja at level 300 (sword 110, two embersage swords):
**1001** / 1323, mana 4400 (the table above: 1050 / 1385 / 4600), so these numbers sit next to the earlier ones.
Templars: sword 110, embersage sword (attack 55) + blessed shield, magic level 25. Rotation: Zealotry, Judgement, Purging Nova,
Consecration, Radiant Smite (the ones the class has), all on cooldown.

| Level | Class | Auto attack (+ Radiant) | Total single target | Total 5 targets | Mana/min | Max health (no gear) |
|---|---|---|---|---|---|---|
| 300 | Inquisitor | 280 | **969** | **1765** | 4950 | 3981 |
| 300 | Templar | 231 | 652 | 1005 | 1500 | 4273 |
| 300 | Sentinel | 168 | 558 | 1001 | 1500 | 4273 |

Against the estimate (940 / 1770, 560 / 900, 530 / 870): the Inquisitor as estimated, the Templar and the Sentinel ~5-15%
higher; the Inquisitor's 5-target number is the Berserker's range, as targeted. No change. Party test (a Sentinel and a level 300
Elementalist in one party): a hit of 1000 on the Elementalist 2 sqm from the Sentinel took 880 (-12%), 8 sqm away 1000; under the
aura it regenerated 80 in 10 s (0.4% of 1974 per second), out of it 0, and nobody got a heal message for it; Lay on Hands on the
named member healed it (35% + magic level x 10 = 941, x1.2 by the stat window's intelligence 20, which every heal gets) while the
Sentinel itself was lower; Aegis of Faith took a hit of 854 to 512 (-40%); Rebuke slowed and taunted the monsters around.

### Classes with the passive trees (C4, measured 2026-10-11)

Since the class trees (docs/CLASSES.md "Phase 2b") every class is measured **the same way** (the earlier tables above used
different methods per line and must not be compared with this one):
- the test server, a character of the class at level 300 and 1000 (stat window 20 in every stat), skills: melee 110 / 140
  (shielding -10), distance 110 / 140, magic level 100 / 140 for casters, 10-40 for the others; Monks fist 110 / 140;
- gear: level 300 the earlier test sets (wand of inferno, magic longsword for the Warrior line, embersage sword(s) for the Thief line
  and the Templar line with a shield, royal crossbow + infernal bolts, composite hornbow + crystalline arrows for the
  Beastmaster, Monks unarmed); level 1000 the best level 1000 sets (`ztest/gear1000.lua`: mage, knight two-handed / one-handed,
  paladin bolts / arrows; the Thief line Dawnforged Blades, Monks unarmed in the paladin armour);
- **a tree build for every class**: all its points (73 / 248), grown greedily from the start by the best damage per point for
  the class (strength / intelligence / dexterity up to their caps, its damage types, skills, crit), the keystones it can reach
  valued, and the class's own section path first for the four new lines (the build script is test-only: `zz_c4.lua`).
  These runs used the old attribute caps (strength / intelligence 60, dexterity 20, vitality / spirit 50 points, 1 a point).
  From 2026-10-22 a two-tier curve (server/README.md "Passive tree effects"): 80% of the old maximum at the old cap, the
  rest up to 120 / 80 / 100 points. The same effect at the new cap, a little less below it (median level 300 build: a
  Juggernaut's physical x1.21 -> x1.16, a Ninja's weapon hits x1.25 -> x1.23; computed from the Auto builds, not
  measured). Not re-measured yet;
- the rotation harness: the client casts the class's attack spells by their words on cooldown (group cooldowns from the server,
  buffs kept up, minions raised in a 12-24 s warm-up, cast-time spells waited for), auto attack on the main dummy, 60 s, damage =
  health the dummies lost. 1 target: one dummy; 5 targets: the main dummy and four around it, the same rotation.
- healing per second on another player: the "Healing" table above (no tree, its own method), the Iron Sage measured per cast
  in game and put in the same rotation model (Kindled Breath 4356 at 5 chi, level 300, fist 110; in game 4921 in the first
  0.4 s, 3 casts: the cast plus the first heal-over-time tick, 436, and regeneration; the Illusionist with Weaver's
  Grace +16%). The Necromancer and the Bone Lord have the Lich's stock heals. Max health: the vocation's gain, no gear and no tree.
- every area hit gets the tree's damage bonuses and the class factor (the damage event is registered on every monster at spawn;
  before 2026-10-11 only on the attacked one, so the 5-target numbers of the four new lines missed them); procs and splashes that
  deal damage from inside a hit (the Bone Lord's splash, the arrow splash) do not get them twice (`ChaosKeystones.depth`);
- the Monk line's finishers are cast at 5 chi by the harness (earlier level 1000 runs of the Monk and the Iron Sage cast none);
- the spread run to run is about +-5% (up to 10% on one sample): the leads are on the mean of 2-6 samples (Deadeye 6 / 3,
  Elementalist 4 / 1, Berserker 2 / 1, the classes right behind 1-3).

**Class damage factor** (`ChaosClassTree.classDamage`, class_tree.lua): the four new lines were tuned without a tree (their kits matched
the other classes' numbers *with* tree points); with their trees they measured x2 to x3 too high (level 300: Ninja 2741, Samurai
2937, Lich 2371, Shadowfist 2389 against the Deadeye's 1351; level 1000: Ninja 7554, Lich 7408 against 4769). The level factors that
stood in for the tree (Thief / Monk / Templar spellLevelScale, x2 at level 1000; necro_config levelScale, x1.25) are dropped and every
damage of these classes is x a per-class factor, linear between level 300 and 1000 (Thief 0.48 / 0.53, Ninja 0.45 / 0.57, Samurai
0.30 / 0.37, Necromancer 1.0 / 0.64, Lich 0.50 / 0.57, Bone Lord 0.75 / 0.61, Monk 0.63 / 0.75, Shadowfist 0.49 / 0.69, Iron Sage
0.61 / 0.75, Templar 0.78 / 0.60, Inquisitor 0.65 / 0.58, Sentinel 0.73 / 0.60). The owner's targets (2026-10-11: the Deadeye and
the Elementalist at least 8-10% ahead, the classes right behind trimmed rather than the leaders raised) also set Berserker 0.78 /
1.0, Ranger and Beastmaster 1.0 / 0.95. Every number below is with these factors. Since 2026-10-12 the level 300 factors
of the Necromancer and the Bone Lord are 0.93 and 0.63 ("Class order fixes" below); their level 300 rows here are from
before (computed with the new factors: Necromancer 938 / 994, Bone Lord 973 / 1954).

**Pack cleave (2026-10-14, pack combat; server/README.md "Pack combat (pace)")**: PvE only and not in the table above (the
dummies are not paced monsters). A direct hit of these classes on a hunting monster also deals a share of it to the
nearest monsters within 1 sqm of it (`pace_config.lua` `cleave`): Thief, Samurai, Necromancer 25% to 3; Monk, Iron Sage
20% to 3; Deadeye, Shadowfist 20% to 2; Ninja 15% to 2. In the pack model it adds that share x the targets of the
one-target damage to the 5-target number: level 1000 Thief 2297 -> 4090, Samurai 2018 -> 3537, Necromancer
2622 -> 4570, Monk 2794 -> 4190, Iron Sage 2399 -> 3594, Deadeye 5385 -> 7213, Shadowfist 3948 -> 5421, Ninja
5101 -> 6170. Experience per hour against the median class after it: 0.78-1.59 (was 0.40-2.21), table in server/README.md. Second pass
(2026-10-15, the Thief line's area spells and the cleave of more classes): "Pack farming for every class" below.

Every number in this file is internal (health lost per second); a player sees it x the display scale of its level
(x5 at level 300, x1000 at level 1000: server/README.md "Display scale"), so the level 1000 median of about 2600 shows as
about 2.6M. The balance is measured and tuned on the internal numbers only.

| Class | Role | 300: 1 target | 300: 5 targets | 300: heal/s on an ally | 300: max health | 1000: 1 target | 1000: 5 targets | 1000: heal/s on an ally | 1000: max health |
|---|---|---|---|---|---|---|---|---|---|
| Warrior | area / melee | 886 | 2127 | 0 | 4565 | 2351 | 6280 | 0 | 15065 |
| Juggernaut | tank (tankiest) | 781 | 1623 | 0 | 4565 | 2569 | 4424 | 0 | 15065 |
| Berserker | area | 974 | 2932 | 0 | 4273 | 2634 | 8218 | 0 | 14073 |
| Ranger | ranged | 1075 | 1409 | 0 | 3105 | 3673 | 5305 | 0 | 10105 |
| Deadeye | single target (best) | 1312 | 1446 | 0 | 3105 | 4571 | 5385 | 0 | 10105 |
| Beastmaster | pets / single target | 832 | 1919 | 0 | 3397 | 3267 | 9255 | 0 | 11097 |
| Mystic | caster | 803 | 2692 | 1473 | 1645 | 2439 | 8354 | 2039 | 5145 |
| Elementalist | area (best) | 913 | 3442 | 0 | 1645 | 2954 | 11004 | 0 | 5145 |
| Illusionist | healer (best) / support | 765 | 1747 | 1985 | 2229 | 2014 | 5239 | 3007 | 7129 |
| Thief | melee | 870 | 870 | 0 | 3689 | 2391 | 2297 | 0 | 12089 |
| Ninja | single target (burst) | 1121 | 1424 | 0 | 3689 | 3565 | 5101 | 0 | 12089 |
| Samurai | duelist off-tank | 751 | 770 | 0 | 3981 | 2025 | 2018 | 0 | 13081 |
| Necromancer | summoner | 1009 | 1069 | 1473 | 2521 | 2598 | 2622 | 2039 | 8121 |
| Lich | single target | 1164 | 2057 | 1473 | 2229 | 4037 | 7696 | 2039 | 7129 |
| Bone Lord | area / pets | 1158 | 2326 | 1473 | 2813 | 4104 | 7883 | 2039 | 9113 |
| Monk | melee | 955 | 1122 | 0 | 3689 | 2326 | 2794 | 0 | 12089 |
| Shadowfist | single target (burst) | 1181 | 1262 | 0 | 3689 | 3683 | 3948 | 0 | 12089 |
| Iron Sage | healer (second) | 796 | 829 | 1765 | 4273 | 1992 | 2399 | 2525 | 14073 |
| Templar | holy melee / aura | 904 | 1422 | 0 | 4273 | 2103 | 3375 | 0 | 14073 |
| Inquisitor | area | 1086 | 2056 | 0 | 3981 | 3556 | 6192 | 0 | 13081 |
| Sentinel | tank-support | 743 | 1285 | 92 | 4273 | 1948 | 3429 | 309 | 14073 |

Roles (the owner's order): the Deadeye leads single target at both levels (level 300 / 1000: Shadowfist -10% / -19%, Lich
-11% / -12%, Bone Lord -12% / -10%, Ninja -15% / -22%; level 300 1312 on the mean of 6 runs, 1256-1371; level 1000 4571, 3 runs,
4419-4681), the Elementalist leads area (Berserker -15% / -25%, Mystic -22% / -24%, Beastmaster -44% / -16%; level 300 3442 on 4
runs, 3173-3685), the Illusionist is the best healer and the Iron Sage the second (on an ally +20% / +24% over the Mystic's stock
heals, the Illusionist +12% / +19% ahead of it; the group, 4 allies: 4039 / 5867 against the Illusionist's 4893 / 7490 and the
Mystic's 3363 / 4812; "Healing" above). The Samurai deals a bit less than the Juggernaut and is an off-tank: 13 health per level,
5% evasion, Counter Stance (3 s of every 8 s, 4 s with Iron Parry) parries a melee hit and takes 30% off every other hit (checked
in game: a hit of 727 -> 509) and taunts: about 15.4 effective health per level against the Sentinel's 17.3 and the Juggernaut's
19.6 (21.3 with Immovable) in the toughness model of "Templar line". The Iron Sage's damage is below the Warrior's.

### Boss damage per class (2026-10-28; computed, not measured in game)

O444 (2026-11-09): the method below is the C4 frame of 2026-10-28. `boss_model.py` reads `class_dps_model.py` now and the ratio is to the level median, not the Deadeye ("One truth for the balance models (O444)" below).

`server/tools/boss_model.py` (the mirror of `pack_model.py`; limits in `data/scripts/chaos/boss_balance_config.lua`).
Boss damage per second is the class's 1-target number of `pack_model.py` (C4 measurement plus the kit change, linear
between 300 and 1000, plus 2.41 a level above 1000, times the class identity pass: `class_tree.lua` `classDamage` now over then,
`pack_model.tuning`), so the tree, gear, spell factor and the Necromancer line's minions are in it. The pack cleave never hits a boss
and the pack tools hit a lone target like the filler. No existing model has boss uptime, so every class has full uptime. Ratio is to the
Deadeye. `--check` (CI) keeps each class inside its `limits` row at 300, 800, 1000 and 1200 (the window at 800 is 0.03 below) and the
Deadeye at least 8% ahead of every other class.

The state before the class identity pass (the final table is in docs/CLASSES.md "Class identity (2026-10-28)"):

| Class | Boss 300 | Boss 1000 | Pack 300 | Pack 1000 |
|---|---|---|---|---|
| Warrior | 0.68 | 0.51 | 1.00 | 1.00 |
| Juggernaut | 0.60 | 0.56 | 1.00 | 1.00 |
| Berserker | 0.74 | 0.58 | 1.03 | 1.01 |
| Ranger | 0.82 | 0.80 | 1.00 | 1.00 |
| Deadeye | 1.00 | 1.00 | 1.00 | 1.00 |
| Beastmaster | 0.63 | 0.71 | 1.00 | 0.99 |
| Mystic | 0.61 | 0.53 | 1.01 | 1.00 |
| Elementalist | 0.70 | 0.65 | 1.07 | 1.08 |
| Illusionist | 0.58 | 0.44 | 1.00 | 1.00 |
| Thief | 0.66 | 0.52 | 1.00 | 1.00 |
| Ninja | 0.86 | 0.79 | 1.01 | 1.00 |
| Samurai | 0.57 | 0.44 | 1.00 | 1.00 |
| Necromancer | 0.77 | 0.57 | 1.00 | 0.99 |
| Lich | 0.89 | 0.88 | 1.01 | 1.01 |
| Bone Lord | 0.88 | 0.90 | 1.01 | 1.00 |
| Monk | 0.73 | 0.51 | 1.00 | 0.99 |
| Shadowfist | 0.90 | 0.81 | 1.01 | 1.00 |
| Iron Sage | 0.63 | 0.45 | 1.00 | 1.00 |
| Templar | 0.69 | 0.46 | 1.00 | 1.00 |
| Inquisitor | 0.83 | 0.78 | 1.00 | 1.00 |
| Sentinel | 0.57 | 0.43 | 1.00 | 1.00 |

**Class identity pass (2026-10-28).** Boss and pack bands per role, levers and the final table: docs/CLASSES.md "Class identity
(2026-10-28)". The model gained two things here. `pack_model.tuning(class, level)` multiplies the C4 + KIT numbers by the class damage
factor now over then (`DAMAGE_BASE` holds the state before the pass) and the KIT area gain by the tool scale (`TOOL_WEIGHT`: Fan of
Knives holds 0.7 and Iaido Sweep 0.75 of its class's area gain, measured with `rotation_sim.py` by taking the tool's t5 to 1; a tool counts
from its level, 80 and 200). `pack_model.reference()` is the median class before the pass (untuned numbers, `BASE_CLEAVE`): the yardstick
of every pack band and of the base hunt pack (`pack_clear`), so the tower, the late sets and the pace curves stay where they were. A band
is `packLimits` of `boss_balance_config.lua`, a boss band `limits`; `pack_model.py --check` also keeps the Elementalist 8% ahead of every
class on a pack of 5 with the cleave.

### Class weaknesses (measured) (2026-10-28; computed, not measured in game)

`server/tools/weakness_model.py` (step 3 of the class identity plan; inputs and pins in `data/scripts/chaos/weakness_config.lua`,
`--check` and `weakness_model_test.py` are in CI). It measures what a class pays for its strength from models and data that exist,
and sets no balance number. Per class at 300, 800, 1000 and 1200 (`--levels` picks others, `--findings` prints the verdicts):

- Mana pressure. The best rotation of `rotation_sim.py` spends so much mana a minute. The vocation regenerates its own
  amount (`chaos_vocations*.xml`), the level mana flow (`mana_flow_config.lua`) comes on top. Runway is the pool
  (`start_stats.lua`) over the net drain, seconds from a full pool. "Runway own" is the number of `rotation_sim.py --mana`. No potion is
  assumed, as that check assumes none. "Pools a min" is mana spent a minute over the pool.
- Ramp-up. Seconds until the damage dealt since the pull stays at 80% or more of the damage of an average span of the same
  length in the steady fight. Cold start: no buff, no chi, no minion. Chi comes from `rotation_sim.simulate` (+1 per 2 s auto attack
  hit, a finisher waits for 4). The Necromancer line adds its minions from `minion_model.py`, raised in the best order by the support
  group (2 s) and each spell's cooldown, with no corpse around, 1 s to walk to the target and the class's first strike delay (`necro_config.lua` `minions.firstStrikeMs`). Damage buffs are cast before the pull in every
  balance model, so they stay out. "Minions out" is the second the last minion stands next to the caster.
- Exposure. Share of the damage on one target dealt from reach 1 (near) and 3 or more (far): the best rotation's hits by the reach of each
  spell, plus the weapon (35% of the damage for melee, fist and distance classes, 13% for a wand; reach 1 for the sword, fist and dagger,
  far for bow, crossbow and wand). A spell's reach is its `range` in `spells_chaos.xml`; a spell cast on the caster's tile has the
  radius of its area. Effective health per level is the vocation's health gain over the damage taken factor of the toughness model
  (Juggernaut 0.765, Sentinel 0.81, Samurai 0.844 from "Templar line" and "Classes with the passive trees"; every other class has no
  toughness number and counts 1.0). No gear, tree or evasion.

Table, base values of the class after the second identity pass (below; levels 300 and 1000, the model also prints 800 and 1200):

| Class | Runway s 300 / 1000 | Pools a min 300 / 1000 | Ramp s 300 / 1000 | Minions out s | Near / far 300 | Near / far 1000 | Health per level | Health 300 / 1000 |
|---|---|---|---|---|---|---|---|---|
| Warrior | 76 / 208 | 0.82 / 0.30 | 0.0 / 0.0 | - | 59% / 15% | 61% / 13% | 15.0 | 4670 / 15170 |
| Juggernaut | 83 / 201 | 0.82 / 0.33 | 0.0 / 0.0 | - | 59% / 15% | 50% / 25% | 19.6 | 6104 / 19830 |
| Berserker | 114 / 257 | 0.61 / 0.26 | 0.0 / 0.0 | - | 59% / 23% | 56% / 25% | 14.0 | 4371 / 14171 |
| Ranger | 63 / 180 | 0.97 / 0.34 | 5.0 / 5.0 | - | 0% / 100% | 0% / 94% | 10.0 | 3155 / 10155 |
| Deadeye | 49 / 122 | 1.28 / 0.51 | 5.0 / 3.0 | - | 0% / 94% | 0% / 95% | 10.0 | 3155 / 10155 |
| Beastmaster | 81 / 189 | 0.78 / 0.33 | 0.0 / 0.0 | - | 0% / 87% | 0% / 85% | 11.0 | 3454 / 11154 |
| Mystic | 58 / 191 | 1.05 / 0.32 | 0.0 / 0.0 | - | 0% / 100% | 0% / 100% | 5.0 | 1645 / 5145 |
| Elementalist | 37 / 110 | 1.63 / 0.55 | 0.0 / 0.0 | - | 0% / 100% | 0% / 100% | 5.0 | 1645 / 5145 |
| Illusionist | 34 / 112 | 1.81 / 0.55 | 5.5 / 0.0 | - | 0% / 100% | 0% / 100% | 6.0 | 1944 / 6144 |
| Thief | 66 / 256 | 0.94 / 0.24 | 0.0 / 0.0 | - | 79% / 10% | 47% / 41% | 12.0 | 3763 / 12163 |
| Ninja | 62 / 209 | 1.03 / 0.31 | 0.0 / 0.0 | - | 56% / 44% | 47% / 53% | 12.0 | 3763 / 12163 |
| Samurai | 54 / 195 | 1.19 / 0.33 | 0.0 / 0.0 | - | 47% / 28% | 60% / 30% | 15.4 | 4812 / 15594 |
| Necromancer | 87 / 288 | 0.70 / 0.21 | 4.0 / 8.0 | 7 | 0% / 100% | 0% / 100% | 8.0 | 2547 / 8147 |
| Lich | 88 / 292 | 0.72 / 0.22 | 0.0 / 0.0 | 5 | 0% / 100% | 0% / 100% | 7.0 | 2248 / 7148 |
| Bone Lord | 78 / 265 | 0.81 / 0.24 | 14.8 / 15.0 | 13 | 0% / 83% | 0% / 81% | 9.0 | 2846 / 9146 |
| Monk | 74 / 245 | 0.83 / 0.25 | 4.0 / 4.0 | - | 78% / 13% | 78% / 13% | 12.0 | 3763 / 12163 |
| Shadowfist | 54 / 188 | 1.17 / 0.34 | 14.0 / 14.0 | - | 75% / 25% | 76% / 24% | 12.0 | 3763 / 12163 |
| Iron Sage | 57 / 187 | 1.13 / 0.34 | 4.0 / 4.0 | - | 67% / 33% | 67% / 33% | 14.0 | 4361 / 14161 |
| Templar | 63 / 217 | 0.98 / 0.29 | 0.0 / 0.0 | - | 35% / 10% | 35% / 10% | 14.0 | 4366 / 14166 |
| Inquisitor | 91 / 301 | 0.73 / 0.22 | 0.0 / 0.0 | - | 35% / 35% | 35% / 33% | 13.0 | 4067 / 13167 |
| Sentinel | 53 / 175 | 1.20 / 0.36 | 0.0 / 0.0 | - | 50% / 7% | 49% / 7% | 17.3 | 5390 / 17488 |

Lines, the mean of the line's three classes (far share: weapon included, then the spells alone in brackets):

| Line | Runway s 300 / 1000 | Ramp s 300 / 1000 | Far share 300 / 1000 (spells alone) | Health per level |
|---|---|---|---|---|
| Warrior | 91 / 222 | 0.0 / 0.0 | 18% / 21% (27% / 33%) | 16.2 |
| Ranger | 64 / 164 | 3.3 / 2.7 | 94% / 91% (91% / 87%) | 10.3 |
| Mystic | 43 / 138 | 1.8 / 0.0 | 100% / 100% (100% / 100%) | 5.3 |
| Thief | 60 / 220 | 0.0 / 0.0 | 27% / 42% (42% / 64%) | 13.1 |
| Necromancer | 84 / 282 | 6.2 / 7.7 | 94% / 94% (94% / 93%) | 8.0 |
| Monk | 62 / 207 | 7.3 / 7.3 | 24% / 23% (37% / 36%) | 12.7 |
| Templar | 69 / 231 | 0.0 / 0.0 | 17% / 17% (27% / 26%) | 14.8 |

Line runway at 800 / 1200 (seconds): Warrior 185 / 266, Ranger 131 / 196, Mystic 110 / 165, Thief 171 / 263, Necromancer 224 / 338, Monk 166 / 248, Templar 185 / 277.

Intended weaknesses against the numbers, judged on the lines at all four levels. First measurement (2026-10-28, nothing applied) and now:

| Intended weakness | First measurement | Now |
|---|---|---|
| Mystic line: the most mana pressure | did not hold: runway 56 s at 300, third shortest, against the Templar line 34 s and the Warrior line 35 s; 176 s at 1000 against 113 s and 87 s | holds: shortest of the seven lines at all four levels, 43 / 110 / 138 / 165 s; the Warrior line 91 / 185 / 222 / 266 s and the Templar line 69 / 185 / 231 / 277 s are no longer among the three shortest |
| Mystic line: the least effective health | held: 5, 5 and 7 health per level, line mean 5.7 | holds: 5, 5 and 6, line mean 5.3; the Illusionist is below every class outside the line (Lich 7, Necromancer 8) |
| Ranger line: low effective health but ranged | held | holds: 10.3 health per level, third lowest line; 91-94% of the damage from reach 3 or more |
| Warrior and Templar lines: melee with little range | held only through the weapon; their spells reached 3 or more for 57-68% of the damage | holds: spells alone 26-31% (Warrior line) and 26-27% (Templar line) at reach 3 or more, with the weapon 17-21% |
| Monk and Necromancer lines: the slowest ramp-up | held on the Monk line (7.3 s) and the Bone Lord and Shadowfist; the Necromancer and the Lich did not ramp (0 s) | holds: Monk line 7.3 s, Necromancer line 6.2-7.7 s, the rest 3.3 s or less; the Necromancer 4 / 8 / 8 / 8 s; the Lich shade strikes 5 s after the raise but its ramp is 0 s (its spell opening pays for the one shade) |
| Thief line: low sustained mana efficiency | not checked, burst classes may be mana-light | not checked; the Thief line runs 60 s at 300 and 220 s at 1000 |

What was applied (owner 2026-10-28, "apply the recommended changes so gameplay is more fun and balanced"):

1. Mana identity. The Mystic line spells that fill its best sets cost more (Falling Pyre 420 to 700, Crimson Covenant 350 to 450, Briar Prison 145
   to 200, Arcane Ripple 105 to 150, Blightswarm 65 to 90, Frozen Crypt 540 to 650, Doomtide 900 to 1150, Glacial Doom 1320 to 1650). The
   Illusionist's sets are not touched (34 s at 300, the floor is 30 s). The Warrior line spells in its best sets cost 40% of what they did (Colossus Fall 240 to 95,
   Bastion Cry 200 to 80, Gorehook 115 to 45, Rift Cleaver 135 to 55, Vaulting Cleave 150 to 60, Anvil Fall 270 to 110, Rampage Leap 240 to 95,
   Skyfall Cleave 60 to 25, Headsman's Hurl 60 to 25, Scything Arc 35 to 15, Butcher's Gyre 60 to 25) and the Templar line spells 50%
   (Crusader's Sweep 230 to 115, Sanctum Verdict 290 to 145, Lance of Vigil 185 to 90, Martyr's Pyre 145 to 70, Consecration and Sanctified Ground 95 to 50,
   Judgement 150 to 75, Zealot's Wrath 170 to 85, Bell of Reckoning 165 to 80, Censer Swing 135 to 70, Shield Wave 150 to 75, Bulwark Slam 125 to 60,
   Rampart Quake 175 to 90, Hallowed Cut 115 to 60, Penitent Lash 145 to 70, Purging Nova 210 to 105, Heretic's Brand 175 to 90). The first pass was 50% and 55%; the owner
   asked for cheaper ("Pode baratear o templar") so that neither line is among the three shortest runways. The mana gain per level and the
   regeneration are untouched. `rotation_sim.py --mana --check`: no row under 15 s; no class under 30 s at level 300 (Illusionist 34 s the lowest).
   The Mystic base class gets 58 / 153 / 191 / 229 s, the Elementalist 37 / 88 / 110 / 132 s.
2. Ramp-up. A freshly raised minion waits `minions.firstStrikeMs` before its first hit: Necromancer 2000, Lich 4000, Bone Lord 0 (its army takes 13 s). A hunt
   pays it once, the minions persist between packs; a boss pull, a death or a rest in a protection zone pays it again. The steady damage and
   `minion_model.py` are unchanged. The Lich was 6000 first (ramp 8 s); the owner asked for a shorter wait ("Abaixe a espera do lich"). At 4000 the Lich ramp is 0 s (its one shade is 27-30% of its damage and its opening pays for it), so the Lich pin is on the seconds from the raise to the shade's first hit (5 s) and the 3 s ramp pin is the Necromancer's.
3. Range. Rift Cleaver cast range 4 to 2 (line 4 to 3 tiles), Crusader's Sweep 3 to 2, Sanctum Verdict 3 to 2, Lance of Vigil 5 to 3 (line 5 to 3 tiles), Colossus Fall area 7x7 to 5x5.
   Bastion Cry is a wave of 3 in front of the caster, not a self nova, and keeps range 3. Compensation where the area shrank: Lance of Vigil x1.1
   (`scale` 1.1 and the `*1.1` of its `rotation_model.csv` row). Rift Cleaver and Colossus Fall got none: a pack of 5 takes the same hits in the model (`t5` is an integer:
   2, 2, 5) and a raise would have reordered the damage per cast the cooldown ladder ranks by (`rotation_sim_test.py` failed with x1.1 on both). Pack, boss
   and quest bands hold with no other change.
4. Health. Illusionist 7 to 6 health per level (`start_stats.lua`, `chaos_vocations.xml`). A character already past its level keeps its health: the login
   correction (`newplayer_core.lua` `statsFix`) only raises a character below its class.

Findings that were not changed: the Ranger and the Deadeye show a 3-5 s ramp that is an artifact of the opening order, not a weakness. Do not tune it.

Limits of the model. The weapon share is one number per kind of stats, not a measurement per class. The stock spells of the Warrior, Ranger and
Mystic lines are not in the repo, their reach is a table in `weakness_config.lua`. A self-cast area counts at its radius, so a Mystic nova
of 6 is far. No fight length, no healing, no potion, no mana for replacing a dead minion. `--check` pins orders and four limits: the two base Mystic classes
the least health and the Illusionist third lowest, the Mystic line lowest and the Ranger line third lowest, the tanks the most, the Mystic, Necromancer and Ranger lines the three
most ranged, the Warrior, Templar, Monk and Thief lines the four least ranged, the Monk and Necromancer lines the two slowest ramp lines, the Bone
Lord and the Shadowfist the two slowest classes, the Mystic line the shortest runway with the Warrior and Templar lines outside the three shortest, the
Necromancer a ramp of at least 3 s, the Lich shade a first strike 4 s after the raise, the Warrior and Templar lines at most 45% of their spell damage from reach 3 or more.

### Pack farming for every class (2026-10-15; computed, not measured in game)

Superseded in part (2026-10-28, class identity pass): every class's cleave share changed, Fan of Knives is 0.5x and Iaido Sweep 0.9x on the
rest of the pack, and the goal of one rate for all classes is gone (bands per role: docs/CLASSES.md "Class identity (2026-10-28)"). The
model, the pack tools and the method below stand.

Owner goal: every class farms packs comfortably (the game is a grind: many monsters at once, with some danger); RNG and
min-maxing decide the top, not whether a class can farm. Owner decision (2026-10-15): the strongest pack classes keep
what they have (no nerfs) and every other class is raised to about 0.92 or more of the top class's experience per hour
in packs at levels 300, 800 and 1000, never by single-target boss damage or PvP damage, the class identities kept;
faster leveling is accepted (`pace_config.lua` `scale` untouched).

**The model** (`server/tools/pack_model.py`, new): the pack model of server/README.md "Pack combat (pace)" (until now a
script outside the repo) with the C4 table above, the pace health curves, the multikill steps and the cleave of
`pace_config.lua`, the bounty pool's monsters. Two refinements: the cleave adds its share of every hit on the pack, area
hits too (5 targets x (1 + percent x targets); the first model added it to the one-target damage only), and the pack
size is not rounded, the multikill bonus linear between its steps (pulls vary; the rounded model jumped 10-15% when a
class crossed a pack size). `--rounded` gives the first form. Before this pass the refined model gave 0.67-1.44 (the
first model 0.78-1.59).

**New spells.** First pass: the Thief line's area strikes (`chaos/_blades.lua`), Blade Flurry (73, all three, level 50,
8 s, a weapon strike on every monster within 2 sqm of the caster since the second pass) and Iaido Sweep (74, Samurai,
level 200, 8 s, the target and the 3 x 2 tiles in front). Second pass (owner: the classes that needed a cleave of more
than about 25% at level 1000 get pack tools of their lore and a cleave of at most about 20%), `chaos/_packtools.lua`:

| Spell | Class | Level, cooldown | What the pack takes | On the target |
|---|---|---|---|---|
| Fan of Knives (136) | Thief | 80, 6 s | the nearest 5 monsters within 4 sqm of the Thief, 1x (0.5x since 2026-10-28) | a Shuriken Toss of the Thief |
| Iaido Sweep (74, changed) | Samurai | 200, 8 s (was 12) | the 3 x 2 tiles in front, 1.5x (0.9x since 2026-10-28) | half an Iaijutsu |
| Blade Flurry (73, changed) | Thief, Ninja, Samurai | 50, 8 s | every monster within 2 sqm (was 1), 1x | a Shuriken Toss of the class |
| Palm Shockwave (194) | Monk, Shadowfist, Iron Sage | 50, 4 s | every monster within 2 sqm of the target, 2x | an Ashen Fist, +2 chi |
| Shadow Ricochet (195) | Shadowfist | 150, 8 s | 4 jumps, each within 3 sqm of the last, 2.5x | an Ashen Fist, +2 chi |
| Iron Chain (196) | Iron Sage | 150, 8 s | 4 links, each within 2 sqm of the last, 2x | an Ashen Fist, +2 chi |
| Bone Shrapnel (197) | Necromancer | 60, 4 s | every monster within 1 sqm of the target, 2.5x | a Bone Spear |
| Sanctified Ground (137) | Templar | 60, 8 s | 3 pulses within 2 sqm of the cast tile, 2.5x | a third of a Radiant Smite a pulse |
| Shield Wave (170) | Sentinel | 150, 8 s | the 3 x 3 tiles in front, 2x | a Radiant Smite of the Sentinel |

One rule for all of them: the spell's target takes what the filler it replaces in the rotation deals, so a lone target
(a boss) takes no more than before; the rest of the pack takes the multiple above. A player is hit only as the target or
by the area ones (Palm Shockwave hits monsters only; Sanctified Ground and Shield Wave keep the PvP rules), always with the
plain hit, never the pack share: no new PvP spike. They are weapon strikes (Thief line), Monk strikes, Necromancer or
Templar holy hits like the rest of each kit. Effects: Blade Flurry the pack's `whirlwind` (the Ninja's ink slash and the
Samurai's steel crescent as class effects), Iaido Sweep the directional `heavy_cleave`, Palm Shockwave `aura_burst_gold`,
Shadow Ricochet `shadow_bolt` jumps and `void_eye`, Iron Chain `lightning_orb` links and `stone_rise`, Bone Shrapnel the
bone spear and `bone_spear` burst, Sanctified Ground `holy_seal`, Shield Wave `dome_blast_holy`, Fan of Knives `razor_disc`
(the stock throwing knife without the pack); icons from `client/tools/gen_spell_icons.py` (cells 289-297; no painted
icon yet: the spellbook falls back to the sheet, the wiki to the kit drawing).

Single target (rotation_sim.py, the best rotation): unchanged for the Thief, Samurai (-0.2% / -1.0%), Ninja (+1.3%),
Necromancer, Templar, Sentinel, Shadowfist; the Monk and the Iron Sage stay under the single-target rotation they had
(Sundering Palm and Ashen Fist alone: 368 / 629 for both), their best mixed rotation +0% and +6%. The rotations' spell
damage on 5 targets (before -> after, 300 / 1000): Thief 321 -> 964 / 546 -> 1639, Ninja 587 -> 951 / 989 -> 1608,
Samurai 456 -> 1173 / 749 -> 1919, Monk 496 -> 1251 / 845 -> 2229, Shadowfist 384 -> 856 / 697 -> 1562, Iron Sage 496 ->
1235 / 845 -> 2220, Necromancer 291 -> 1003 / 607 -> 1851, Templar 659 -> 1305 / 1169 -> 2203, Sentinel 659 -> 1176 /
1169 -> 1996. Into the C4 totals (`pack_model.py` KIT): the change x the class's spell-to-total factor (300 / 1000):
Thief 1.60 / 3.64, Ninja 1.38 / 4.07, Samurai 1.08 / 2.58 (the mean of Shuriken Barrage's measured area gain and the
spell share of "Thief line"'s no-tree table), Monk 1.37 / 2.30 (the mean of its measured area gain and the spell share of
"Monk line"), Shadowfist 1.07 / 2.12 and Iron Sage 1.33 / 2.30 (the Monk's per class damage factor), Necromancer 2.0 /
2.5 (between its own small measured area and the Bone Lord's), Templar 1.52 / 2.0 and Sentinel 1.59 / 2.33 (their
measured Consecration gain). A factor 20% off moves a class about 0.02-0.04 at the cleave below; computed, not measured.

**Pack cleave** (`pace_config.lua` `cleave`, PvE only: a hit on a hunting monster, never on a boss, so boss damage and
PvP do not change). Every class but the Elementalist cleaves to 4 monsters within 1 sqm of the one it hit. The share
grows with the character's level, `percent` up to level 300 and linear to `high` at 1000 (`pace_core.lua`
`P.cleavePercent`; a flat share that fits level 1000 overshoots at 300 and makes a new top class), and a summon's hit
cleaves by its master's class and level (the Necromancer's and Bone Lord's minions, the Beastmaster's companion: their
damage is in the measured totals). Each share is the smallest whole percent that puts its class at 0.925 or more of the
Elementalist at 300 and 1000 and keeps it there at 800 (`pack_model.py`); the Berserker, Mystic and Beastmaster, under
0.92 at one level, get the little they need (a raise, not a nerf). With the pack tools the classes of the second pass
cleave 2-19% (first pass, before the tools: Iron Sage 53-66%, Necromancer 38-61%, Monk 34-54%, Thief 33-43%, Templar
22-40%, Sentinel 25-39%, Samurai 30-36%, Shadowfist 32-35%). Left above 20%: the Juggernaut (15-26%; its stock area
spells are in its auto rotation but not in the C4 measurement: rotation_sim's best set is +81% / +73% on 5 targets over
the measured kit), the Ranger (23-20%) and the Deadeye at 300 (28%), which were not part of the second pass.

Experience per hour in packs (`pack_model.py --top`: kills per hour, the same experience per kill for every class, and
the share of the top class; before = the kits and cleave of 2026-10-14 in the same model):

| Class | Cleave (300 -> 1000) | 300: kills/h (of the top) | 800 | 1000 (late set) | before (2026-10-14), of the top |
|---|---|---|---|---|---|
| Warrior | 6% -> 11% | 2,699 (0.93) | 2,228 (0.94) | 1,800 (0.93) | 0.84 / 0.83 / 0.78 |
| Juggernaut | 15% -> 26% | 2,701 (0.93) | 2,212 (0.93) | 1,791 (0.93) | 0.70 / 0.68 / 0.59 |
| Berserker | 0% -> 3% | 2,778 (0.95) | 2,243 (0.95) | 1,803 (0.94) | 0.95 / 0.92 / 0.89 |
| Ranger | 23% -> 20% | 2,695 (0.93) | 2,250 (0.95) | 1,795 (0.93) | 0.47 / 0.62 / 0.57 |
| Deadeye | 28% -> 21% | 2,694 (0.93) | 2,268 (0.96) | 1,793 (0.93) | 0.62 / 0.79 / 0.76 |
| Beastmaster | 9% -> 0% | 2,698 (0.93) | 2,284 (0.96) | 1,785 (0.93) | 0.80 / 0.93 / 0.93 |
| Mystic | 0% -> 2% | 2,729 (0.94) | 2,235 (0.94) | 1,795 (0.93) | 0.94 / 0.93 / 0.90 |
| Elementalist | none | 2,910 (1.00) | 2,368 (1.00) | 1,926 (1.00) | 1.00 / 1.00 / 1.00 |
| Illusionist | 12% -> 17% | 2,699 (0.93) | 2,224 (0.94) | 1,792 (0.93) | 0.77 / 0.77 / 0.71 |
| Thief | 10% -> 11% | 2,708 (0.93) | 2,241 (0.95) | 1,798 (0.93) | 0.61 / 0.63 / 0.55 |
| Ninja | 12% -> 6% | 2,735 (0.94) | 2,267 (0.96) | 1,789 (0.93) | 0.64 / 0.82 / 0.77 |
| Samurai | 17% -> 19% | 2,704 (0.93) | 2,238 (0.95) | 1,797 (0.93) | 0.59 / 0.61 / 0.52 |
| Necromancer | 2% -> 14% | 2,700 (0.93) | 2,197 (0.93) | 1,782 (0.93) | 0.69 / 0.70 / 0.62 |
| Lich | 10% -> 7% | 2,727 (0.94) | 2,268 (0.96) | 1,807 (0.94) | 0.69 / 0.86 / 0.83 |
| Bone Lord | 6% -> 6% | 2,737 (0.94) | 2,248 (0.95) | 1,798 (0.93) | 0.79 / 0.87 / 0.84 |
| Monk | 6% -> 12% | 2,701 (0.93) | 2,213 (0.93) | 1,784 (0.93) | 0.69 / 0.71 / 0.63 |
| Shadowfist | 16% -> 16% | 2,721 (0.93) | 2,240 (0.95) | 1,789 (0.93) | 0.58 / 0.66 / 0.61 |
| Iron Sage | 11% -> 15% | 2,699 (0.93) | 2,232 (0.94) | 1,798 (0.93) | 0.56 / 0.65 / 0.57 |
| Templar | 3% -> 16% | 2,715 (0.93) | 2,213 (0.93) | 1,799 (0.93) | 0.55 / 0.56 / 0.48 |
| Inquisitor | 8% -> 13% | 2,696 (0.93) | 2,217 (0.94) | 1,787 (0.93) | 0.73 / 0.78 / 0.72 |
| Sentinel | 6% -> 16% | 2,711 (0.93) | 2,213 (0.93) | 1,793 (0.93) | 0.56 / 0.60 / 0.51 |

Every class is at 0.93-0.96 of the top (the Elementalist, unchanged) at the three levels (was 0.47-1.00). Leveling time
from 1 to 1000 (the band hours of the Elementalist from server/README.md "Pack combat (pace)", 123 h, x each class's
kills per hour against it): the median class 169 h -> 132 h (-22%), the slowest class 246 h (Templar) -> 135 h
(Necromancer); the Elementalist 123 h unchanged; `pace_config.lua` `scale` unchanged. Limits: computed, not measured in
game; the C4 numbers carry their +-5%; the model's walk times decide how far the top leads (server/README.md "Pack
combat (pace)": a 2 s error moves kills per hour about 15%). To measure: the C4 harness with the new kits and the live
pack check with a Thief, a Samurai, a Monk, a Necromancer, a Templar and an Iron Sage.

Helper auto rotation (`rotation_sim.py --write`, the levels where a preset changes): Thief 50: Blade Flurry > Shuriken
Toss, 80: Blade Flurry > Fan of Knives > Shuriken Toss; Ninja 50: Blade Flurry > Shuriken Toss, 100: Blade Flurry > Shadow
Step > Shuriken Toss, 180: Blade Flurry > Shadow Step > Shuriken Barrage > Shuriken Toss; Samurai 50: Blade Flurry >
Shuriken Toss, 120: Iaijutsu > Blade Flurry > Shuriken Toss, 200: Iaijutsu > Iaido Sweep > Blade Flurry > Shuriken Toss;
Monk 50: Sundering Palm > Whirling Heel > Palm Shockwave > Ashen Fist; Shadowfist 100: Pressure Points > Sundering Palm >
Palm Shockwave, 150: Pressure Points > Shadowfist Flurry > Sundering Palm > Shadow Ricochet; Iron Sage 150: Sundering
Palm > Palm Shockwave > Iron Chain > Iron Palm; Necromancer 60: Withering Curse > Bone Shrapnel > Bone Spear; Templar 60:
Consecration > Sanctified Ground > Radiant Smite; Sentinel 150: Consecration > Shield Wave > Radiant Smite. Every one
casts every 2 s. Checked: `tests/blades_test.lua` (ranges, class scales against Shuriken Toss, the sweep's tiles and pack
share, who is hit on a mocked engine, both scripts, the entries, the model rows, the supports' kind, the class effects),
`tests/packtools_test.lua` (the seven pack tools: hits, jumps, the fan, every script on a mocked engine, players never
the pack share, the entries, the model rows = 1 + 4 x pack, the supports' kind, the Smite and Toss scales they copy),
`tests/pace_test.lua` (the cleave table, the share by level, the summons' cleave), `rotation_sim_test.py`.

### Line keystones, masteries and weapons measured in game (2026-10-12)

Measured the C4 way (above): the test server with src-patches 0001-0032 and `install_all.py` (the repository of
2026-10-12 15:05, before the build archetypes), level 300 / 1000 characters, stat window 20, the C4 gear and
`zz_c4.lua` tree builds, the client rotation, 60 s, damage = health the dummies lost per second (1 target / 5 targets).
A keystone or mastery is measured **on one build with and without it**: the build takes the path to it first, then
grows greedily; "without" is the same build minus that one node. So the difference is the node itself; the path's cost
against the plain C4 build is the "C4 build" row. One sample each; the spread was larger than the C4 estimate: +-5% at
level 300, up to +-10% at level 1000 (auto-attack rolls and crits; two runs of the same Monk 1k build: 2817 / 2669).

**Line keystones** (computed values: "Line keystones and the path notables" below):

| Keystone | Class | C4 build | Without | With | Change | Computed | Note |
|---|---|---|---|---|---|---|---|
| Blackblood Creed | Thief 300 | 892 | 864 | 896 | +3.7% (poison +77/s: +8.9%) | +6% | |
| | Ninja 300 | 1149 | 1116 | 1107 | -0.8% (poison +59/s: +5.3%) | +5% | |
| | Samurai 300 | 774 | 669 | 726 | +8.5% (poison +48/s: +7.2%) | +5% | |
| | Thief 1000 | 2525 | 2638 | 2824 | +7.1% (poison +383/s: +14.5%) | +6% (~2530) | **more than 10% over** |
| | Ninja 1000 | 4062 | 4083 | 4566 | +11.8% (poison +458/s: +11.2%) | +5% (~3740) | **more than 10% over; level with the Deadeye** |
| | Samurai 1000 | 2151 | 2426 | 2551 | +5.2% (poison +289/s: +11.9%) | +5% (~2130) | **more than 10% over** |
| Covenant of the Grave (1 / 5 targets) | Necromancer 300 | 982 / 1064 | 1100 / 1242 | 1246 / 1258 | +13% / +1% | +8% | |
| | Lich 300 | 1180 / 2083 | 1012 / 1767 | 889 / 1451 | -12% / -18% | -10% | |
| | Bone Lord 300 | 1143 / 2275 | 1337 / 2715 | 1603 / 3186 | **+20%** / +17% | +2.5% / +18% | **single target far over; ahead of the Deadeye** |
| | Necromancer 1000 | 2663 / 2918 | 2691 / 2744 | 3105 / 2963 | +15% / +8% | +11% | |
| | Lich 1000 | 4363 / 8063 | 4323 / 8258 | 3886 / 6616 | -10% / -20% | -8% | |
| | Bone Lord 1000 | 4316 / 8503 | 4153 / 8336 | 5113 / 10287 | **+23%** / +23% | +8% / +18% | **ahead of the Deadeye; area 5% under the Elementalist** |
| Scarred Discipline | Monk 300 / 1000 | 979 / 2535 | 871 / 2575 | 863 / 2772 | -1% / +8% | unchanged | the dummies do not hit back: within the spread |
| Penitent's Wrath | Templar 300 / 1000 | 922 / 2400 | 873 / 2328 | 917 / 2347 | +5% / +1% | unchanged | same |

The Creed's own gain is the poison (`cond/earth` of the harness; weapon hits roll +-10% between runs): about +5% to +9%
at level 300 as computed, but **+11% to +15% at level 1000**, twice the computed value (the poison scales with the bigger
weapon hits and the tree's earth bonuses; the computed value took the level 300 share). The Covenant's minion share is
larger than computed for the Bone Lord (64% of its damage from `1.5 m + 0.75 (1 - m) = 1.23`; Necromancer 51%).
In-game checks of the price halves (hits from a monster, level 300): Blackblood halves evasion (Ninja: 27 of 200 hits
dodged without, 10 with); Scarred Discipline gives a chi every 2 s of hits (1 -> 5 in 10 s), 693 taken at 3+ chi against
770 below (-10%) and no dodge (0 of 80, 10 of 80 without); Penitent's Wrath answers every hit taken (600 holy per 922
taken at magic level 30: 40% + 4 x magic level, x1.2 stat window) and the own aura falls 4% -> 2% (922 taken against
903); Covenant skeletons have 15375 health against 10250 (+50%).

**Class order** (the owner's rules above; the fixed numbers of "The combat log wrapper and the balance" below):
- The Deadeye leads single target: 1258 / 4733 (mean of 2, fixed wrapper). Broken by the **Bone Lord with Covenant**
  (1603 / 5113: +27% / +8% ahead of it), the **Necromancer with Covenant at 300** (1246, level) and the **Ninja with
  Blackblood at 1000** (4566, 3.5% behind instead of 8-10%). Without the keystones the Bone Lord's path build is also
  close (1337 / 4153).
- The Elementalist leads area (3378 / 10882 fixed): the **Bone Lord with Covenant** is 6% / 5.5% behind (3186 / 10287),
  not 8-10%.
- Proposed then: Covenant of the Grave per class (minions +20% for the Bone Lord, +50% for the Necromancer) and
  Blackblood Creed's poison +60% -> +30%. Approved by the owner and done 2026-10-12, with a level 300 class factor trim
  for the Necromancer and the Bone Lord: "Class order fixes" below (computed; measure again with two samples each).

**Mastery nodes** (one sample each; fixed hits of 1000 per damage type on a dummy, 40 each, give the exact effect of a
choice on the build, `min / mean` with crits): every damage choice adds 2-4% to its own damage type, so a build changes
by 1-3%, below the spread of a rotation run (no choice is out of line):

| Mastery | Choice | Fixed hit 300 (without -> with) | Rotation 300 / 1000 (1 target) |
|---|---|---|---|
| Shadow Discipline (Thief) | none | | 877 / 2445 |
| | Keen Edge | crit only: melee mean 1366 -> 1378 (+0.9%) | 897 / 2233 |
| | Light Step | no damage: dexterity 21 -> 24 is over the cap of 20 at level 300 | 885 / 2502 |
| | Tough Hide | no damage (absorb, vitality) | 870 / 2474 |
| | Venom Glands | melee 1361 -> 1388 (+2.0%), earth 639 -> 673 (+5.3%, the poison) | 949 / 2482 |
| Grave Mastery (Necromancer) | none | | 995 / 2668 |
| | Withering Touch | death 2257 -> 2345 (+3.9%), magic level +1 on top | 1006 / 2695 |
| | Ossified Hide | no damage | 1011 / 2785 |
| | Soul Well | no damage | 1013 / 2805 |
| Inner Discipline (Monk) | none | | 895 / 2817 |
| | Iron Knuckles | melee 1858 -> 1930 (+3.9%), physical spells +3.8% | 1020 / 2667 |
| | Swift Palm | crit only: +0.6% to +1.1% mean | 855 / 2504 |
| | Still Water | no damage; with the fixed wrapper the Iron Sage's Kindled Breath at 5 chi heals 5052 (tree healing 16%) against 4356 x 1.10 = 4792 without it (+5.5%) | 936 / 2675 |
| | Stone Body | no damage | 949 / 2669 |
| Sacred Oath (Templar) | none | | 921 / 2527 |
| | Oath of Flame | holy 1753 -> 1819 (+3.8%), melee +0.8% | 986 / 2660 |
| | Oath of the Wall | no damage | 874 / 2171 |
| | Oath of Mercy | no damage | 910 / 2240 |

Light Step's dexterity does nothing for a C4 Thief build (already at the cap); its speed is the whole effect. (Old cap 20.
Since 2026-10-22 the cap is 80 points and a level 300 Thief build has about 75, past the knee of 20, so Light Step's +3 counts
again at 1/15 of an old point each: weapon hits about +0.2%.)

**Weapon (auto attack) re-measured** (ROADMAP: the old harness set the target with `setTarget`, which skips
`onTargetCombat`, so the tree and the weapon styles never reached the dummies). Auto attack only, no spells, C4 tree and
gear, 60 s, the same characters: 1 target / 5 targets (5 targets: the main dummy and four around it; Cleaving Arc,
Ricochet and the arrow splash reach the others):

| Class (weapon) | Level 300 | Level 1000 | Old "Weapon" column (no tree) |
|---|---|---|---|
| Warrior (magic longsword / best two-handed, Cleaving Arc) | 500 / 1096 | 1524 / 2291 | knight 431 / two-handed 1283 |
| Templar (one-handed + shield) | 323 / 311 | 1075 / 1096 | knight one-handed 1090 (1000) |
| Ranger (royal crossbow / best crossbow, no bolts since the infinite arrows) | 464 / 539 | 2228 / 2513 | paladin crossbow 409 / 1366 |
| Beastmaster (composite hornbow / best bow, splash, Ricochet) | 244 / 846 | 1613 / 6831 | bow ~845 + splash (1000) |
| Mystic (wand of inferno / best wand) | 108 / 106 | 326 / 230 | sorcerer 107 / 372 |
| Thief (sword) | 414 / 404 | 1078 / 727 | |
| Ninja (two swords) | 719 / 755 | 2895 / 2662 | |
| Monk (unarmed) | 474 / 444 | 1366 / 1239 | |

The weapon now carries the tree (strength / dexterity / damage %), the class factor and the keystones, so the melee and
bow numbers are 15-75% over the old column; the wand stays where it was (the tree has no wand bonus). The 5-target value
of a single-target weapon is below its 1-target value by the spread only. The class tables of "Classes with the passive
trees" were measured with the client's own attack and so already carry this.

### Keystones verified in game

Level 300, two or three clients (screenshots in the session's scratchpad, `keystonecheck/`):
- **Ricochet** (Ranger, crossbow, 5 dummies, 254 shots): 83 chains (33%; config 30%), the first bounce 65% of the hit,
  the second 65% of the first (916 -> 595 on average); the bolt flies from dummy to dummy.
- **Deadeye**: 4 of 29 counted rolls hit (14%; config 15%), a golden cross and "CRIT!" on the target.
- **Bulwark** (Warrior, magic sword and blessed shield, 70 melee hits of 1000): 10 blocked (14%; config 15%) with the
  block effect and "DODGE"; every other hit reflected 270 (30% of the 750 taken) with the shockwave and the aegis.
- **Thorns** (the druid variant, forced on a test character: no class had it then; the Sentinel's since 2026-10-12): 292 earth back per 750
  taken (30% + 2 x magic level 9), an earth missile and the plant attack.
- **Overgrowth** (the druid variant, forced): a heal of 1626 left three pulses of 225 at 2, 4 and 6 s, with small plants.
  Each pulse is a new heal by the healer, so the healing rules apply again (Weaver's Grace +16% for an Illusionist):
  41% of the heal instead of 30%. Fixed 2026-10-12: the pulses are plain health, the bonuses count once; the Iron
  Sage's since then, at 10% ("Overgrowth and Thorns for the Iron Sage and the Sentinel" below; not measured).
- **Inspiring Illusion / Shared Phantasm** (Illusionist and Warrior in a party, fixed hits of the Warrior): 1200 without,
  1296 with Inspiring Illusion (+8%), 1440 on an enemy the Illusionist marked (+20%: the two add up); the Illusionist's
  own hits get nothing; two characters of one IP get nothing (the multi-client rule). The mark: a purple arcane circle;
  the Warrior's hits on it heal him (78 per 1440 hit: the 4% after the Illusionist's healing rules).
- Every proc is dealt by the player, so the base engine's stat window (+1% per point of strength for physical, of
  intelligence for the rest: +20% at 20) is in every number above; the passive tree's bonuses are not (by design).

### The combat log wrapper and the balance (fixed 2026-10-12)

`combatlog.lua` wraps `doTargetCombat` (server/README.md "DPS meter and combat log"). Since 2026-10-10 its wrapper
passed an origin the caller had left out as an explicit nil, which the engine reads as `ORIGIN_NONE`: those hits and heals
ran no health events at all. Every `ChaosSpell.damageTarget` / `healTarget` call leaves the origin out: Forked Storm, Final
Verdict, Hail of Dawn, Blessed Earth, Feral Command, both Consecrations, Purging Nova, Life Siphon, Umbral Stride and the
heals Kindled Breath, Mantra of Stone, Vow of Mending, Lay on Hands, Purifying Wellspring, Verdant Sanctuary, Mirror
Mend, Lucid Reverie, Shadow Mend. They lost the passive tree's bonuses, the class damage factor, the keystones (Arcane
Echo, Shared Phantasm marks, Overgrowth), Weaver's Grace and the PvP healing reduction. The C4 table above was measured
just before (2026-10-11, its harness server did not carry the wrapper yet), so it shows the intended numbers.

What a damageTarget hit of 1000 deals on a dummy, before -> after the fix (C4 builds; 300 / 1000): Deadeye holy x1.34 /
x2.35, Ranger and Beastmaster holy x1.65 / x2.0-2.2, Mystic and Elementalist energy x1.4 / x2.2, Lich death x0.96 / x1.22,
Templar holy x1.46 / x1.38, Inquisitor holy x1.26 / x1.32, Sentinel holy x1.35 / x1.25 (heals: the healer's tree healing
and intelligence, Weaver's Grace on others). The classes that cast them, 1 target / 5 targets:

| Class | C4 table 300 | Bug 300 | Fixed 300 | C4 table 1000 | Bug 1000 | Fixed 1000 |
|---|---|---|---|---|---|---|
| Ranger | 1075 / 1409 | 1104 / 1265 | 1174 / 1231 | 3673 / 5305 | 3430 / 5329 | 3859 / 5804 |
| Deadeye | 1312 / 1446 | 1058 (966-1209, 3 runs) / 1460 | 1258 (2 runs) / 1315 | 4571 / 5385 | 3537 (2 runs) / 5519 | 4733 (2 runs) / 5494 |
| Beastmaster | 832 / 1919 | 623 / 1322 | 659 / 1414 | 3267 / 9255 | 3130 / 8752 | 3312 / 9579 |
| Mystic | 803 / 2692 | 783 / 2640 | 804 / 2514 | 2439 / 8354 | 1701 / 6604 | 1824 / 6768 |
| Elementalist | 913 / 3442 | 885 / 3354 | 903 / 3378 | 2954 / 11004 | 2644 / 8982 | 2858 / 10882 |
| Lich | 1164 / 2057 | 1176 / 2130 | 1162 / 2031 | 4037 / 7696 | 4553 / 6900 | 4341 / 8043 |
| Templar | 904 / 1422 | 914 / 1467 | 925 / 1468 | 2103 / 3375 | 2407 / 3650 | 2399 / 3788 |
| Inquisitor | 1086 / 2056 | 1216 / 2276 | 1132 / 2276 | 3556 / 6192 | 3979 / 6846 | 3660 / 6864 |
| Sentinel | 743 / 1285 | 772 / 1271 | 750 / 1211 | 1948 / 3429 | 2286 / 3623 | 2034 / 3495 |

With the bug the Deadeye fell 20-25% (its Final Verdict, Hail of Dawn and Blessed Earth) and lost the single-target lead
to the Lich, the Ninja and the Bone Lord; fixed it is back on the C4 table (1258 / 4733 against 1312 / 4571). The
Elementalist's area lead came back at level 1000 (10882 against 8982). The others moved within the spread. Not explained
by the bug: the Mystic at level 1000 measured 1701 / 1824 against the C4 table's 2439. The cause was the test kit, not the
game ("Class order fixes" below, "The Mystic at level 1000").
Healers with the fix (computed from the C4 builds; no heal measured on an ally): the Illusionist's healTarget heals x1.53 at level 300 / x2.13 at
level 1000 (C4 build: tree healing 5% / 46%, intelligence 59 / 98, Weaver's Grace), the Iron Sage's x1.10 / x1.95
(tree healing 10% / 58%, intelligence 0 / 54; Still Water +6 points). The order holds (Illusionist best, Iron Sage
second); the Iron Sage gains most at level 1000: measure both on an ally before tuning.

### Class order fixes (2026-10-12, computed; measured in game 2026-10-13 at the end of this section)

The owner approved the proposals of "Line keystones, masteries and weapons measured in game" above. Changed in
`class_tree.lua`:
- **Covenant of the Grave**: minion hits +50% -> **+20% for the Bone Lord** (`fx.ksGraveCovenant.classMinionHit`,
  `ChaosNecro.covenant(fx, classKey)`). The Necromancer and the Lich keep +50%. Minion health +50% and own spells -25%
  stay for all three.
- **Class damage factor at level 300** (`classDamage`): **Necromancer 1.0 -> 0.93, Bone Lord 0.75 -> 0.63**. Level 1000
  is unchanged (0.64 / 0.61), linear in between. The keystone alone could not fix level 300. The path build to the
  keystone, without it, already measured 1337 for the Bone Lord (C4 build 1143) and 1100 for the Necromancer (982).
  The path takes about 40 more physical damage % (the minions' hits), which the C4 build weights skip.
- **Blackblood Creed**: poison **+60% -> +30%**.

Method (test-only; nothing run on the dummies): the measured with / without runs of the keystone check, split by damage
type. Covenant: the minions are part of `spell/phys`; their share is solved from the two runs (minions x1.5, own spells
x0.75). Then minions x(1 + new bonus), own spells x0.75, the wand unchanged, all x new factor / old factor. Check: the
model gives back the measured "with" runs within 0.5% (1244 / 1600 / 3103 / 5088 against 1246 / 1603 / 3105 / 5113).
Creed: the "with" run's poison / 1.6 x 1.3, added to the "without" run. Leaders: the fixed-wrapper means (Deadeye
1258 / 4733, Elementalist 3378 / 10882).

**Covenant of the Grave** (1 target / 5 targets; "before" measured, "after" computed):

| Class | Level | Minion share | Without, before | With, before | Without, after | With, after | Leader ahead (after) |
|---|---|---|---|---|---|---|---|
| Necromancer | 300 | 49% / 34% | 1100 / 1242 | 1246 / 1258 | 1023 / 1155 | **1156** / 1172 | Deadeye +8.8% |
| Necromancer | 1000 | 50% / 40% | 2691 / 2744 | 3105 / 2963 | unchanged | unchanged (3103 / 2944) | Deadeye +52% |
| Bone Lord | 300 | 58% / 56% | 1337 / 2715 | 1603 / 3186 | 1123 / 2281 | **1147** / **2295** | Deadeye +9.6%, Elementalist +47% |
| Bone Lord | 1000 | 61% / 63% | 4153 / 8336 | 5113 / 10287 | 4153 / 8336 | **4327** / **8705** | Deadeye +9.4%, Elementalist +25% |

The Bone Lord's keystone gain is now +2% / +4% on one target and +1% / +4% in area, plus +50% minion health. Its area
role holds. Level 300: 2295 is third behind the Berserker (2932) and the Mystic (2514), ahead of the Inquisitor (2276)
and the Lich (2031). Level 1000: 8705 is behind the Elementalist and the Beastmaster (9579), ahead of the Berserker
(8218) and the Lich (8043). The C4 builds at level 300: Necromancer 1009 / 1069 -> 938 / 994, Bone Lord 1158 / 2326 ->
973 / 1954. The Lich is unchanged.

**Blackblood Creed** (1 target; the poison is `cond/earth` of the harness):

| Class | Level | Without (measured) | With +60% (measured) | Poison gain +60% | Poison gain +30% (computed) | With +30% (computed) | Deadeye ahead |
|---|---|---|---|---|---|---|---|
| Thief | 300 | 864 | 896 | +77 / s (+8.9%) | +50 / s (+5.8%) | 914 | +38% |
| Ninja | 300 | 1116 | 1107 | +59 / s (+5.3%) | +38 / s (+3.4%) | 1154 | +9.0% |
| Samurai | 300 | 669 | 726 | +48 / s (+7.2%) | +32 / s (+4.8%) | 701 | +79% |
| Thief | 1000 | 2638 | 2824 | +383 / s (+14.5%) | +235 / s (+8.9%) | 2873 | +65% |
| Ninja | 1000 | 4083 | 4566 | +458 / s (+11.2%) | +291 / s (+7.1%) | **4374** | +8.2% |
| Samurai | 1000 | 2426 | 2551 | +289 / s (+11.9%) | +175 / s (+7.2%) | 2601 | +82% |

Against the computed gain (+6% / +5% / +5%): level 300 now +5.8% / +3.4% / +4.8%, level 1000 +8.9% / +7.1% / +7.2%.
That is 2-4 points over, no longer more than 10% over. The Ninja at level 1000 stays 8% behind the Deadeye: 4374, or 4399
from the "with" run's own weapon hits. That is the edge of the owner's 8-10%. Its build without the Creed already
measured 4083 (C4 build 4062 in the same session, C4 table 3565). Measure the Ninja first, two samples.

Rows of the computed archetype tables below that move (computed): Effigy Caller Necromancer level 300 649 / 933 (was
698 / 1003); Choir Herald Bone Lord level 300 876 / 1759 (was 1042 / 2093); Plaguebearer (Creed +30%) Thief ~830 /
~2290 and Ninja ~1070 / ~3410 on one target (was ~850 / ~2340 and ~1090 / ~3480). The leaders and the order are as
stated there.

**The Mystic at level 1000** (1701 / 1824 measured against the C4 table's 2439): **the test kit, not the game.** In
those runs the character had lost levels: 245 tree points instead of 248. The test kit (`zz_c4.lua` `C4.gear`,
test-only) chose the kit by the current level, so it put on the level 300 caster kit. Its wand of inferno hit 149-155 / s;
the level 1000 wand hits 326-339 / s (the same character's auto-attack-only run, and the C4 runs). The level 300 armour
came with it. The build was not the cause: the run log printed only some stats and left out fire, ice and energy. The
C4 planner run offline on the current tree data gives the Mystic and the Elementalist the same build (fire +55%, ice
+57-58%, energy +59%, Arcane Echo, Elemental Overload). The Elementalist measured 2858 with it, as in the C4 runs. The
wand has no regression. Fixed in the harness: the kit goes by the character's target level, the level is put back
first, and the log lists every damage stat. No game change. The C4 table's Mystic 2439 / 8354 stands (repeats 2350,
2242). Measure it again with the fixed kit.

**Measured in game (2026-10-13)** on a test server with the rebalance in (same harness and C4 builds as the keystone
check; the fixed test kit; the Necromancer, Monk and Templar unlocks granted to the test accounts). One target / five
targets; the Deadeye's and the Elementalist's C4 builds measured on the same server: Deadeye 1271 / 4670 and 4685,
Elementalist in area 3496 / 10837 and 11275.

| Build | Level | Computed | Measured (sample 1, sample 2) | Against computed | Deadeye ahead |
|---|---|---|---|---|---|
| Necromancer + Covenant | 300 | 1156 / 1172 | 1158, 1150 / 1135, 1135 | -0.2% / -3% | +10% |
| Necromancer + Covenant | 1000 | 3103 / 2944 | 2970, 2952 / 2923, 2763 | -4.6% / -3.4% | +58% |
| Bone Lord + Covenant | 300 | 1147 / 2295 | 1162, 1177 / 2318 (second sample broken) | +2% / +1% | +8.6% (Elementalist +51%) |
| Bone Lord + Covenant | 1000 | 4327 / 8705 | 4190, 4227 / 8303, 8159 | -2.7% / -5.4% | +11% (Elementalist +34%) |
| Thief + Blackblood Creed | 300 | 914 | 891 (without: 559, an outlier run) | -2.5% | +43% |
| Thief + Creed | 1000 | 2873 | 2578 (without 2291: poison +292 / s) | -10.3% | +81% |
| Ninja + Creed | 300 | 1154 | 1083, 1123 (without 1072) | -4.4% | +15% |
| Ninja + Creed | 1000 | 4374 | 4327, 3948 (without 3864) | -5.4% | +13% |
| Samurai + Creed | 300 | 701 | 654 (without 686) | -6.7% | +94% |
| Samurai + Creed | 1000 | 2601 | 2218 (without 2153) | -14.7% | +111% |
| Mystic, C4 build, fixed kit | 1000 | 2439 / 8354 (C4 table) | 2455, 2605 / 7883, 7419 | +3.7% / -8% | +85% |

- Every row is within 10% of its computed value but two. **Flag:** the Thief (-10.3%) and the Samurai (-14.7%) with
  the Creed at level 1000 are under their computed rows. Proposed fix: none to the numbers (both are far behind the
  Deadeye and the order holds); take the measured values as the reference for these two rows. The Creed's gain at level 1000
  is +12.5% (Thief), +7.1-12% (Ninja), +3% (Samurai) against the computed +8.9% / +7.1% / +7.2%: the runs spread too
  much to read it closer.
- The class order holds: the Deadeye leads one target (the Bone Lord 8.6% / 11% behind, the Ninja 13-15%, the
  Necromancer 10% at level 300), the Elementalist leads area (the Bone Lord 34-51% behind). The Mystic at level 1000
  with the fixed kit measures 2455 / 2605, as in the C4 table: the kit was the cause, as written above.
- Notes: the Shadowfist's C4 plan at level 1000 spends only 192-199 of its 248 points (the harness planner stops; the
  same as the keystone check); not a game issue.

### Blackblood Creed on every attack (O158 balance pass, 2026-10-26, computed, not measured in game)

O158 made the Creed poison every attack, spells included. This pass computes what that changed for the Thief, Ninja and
Samurai at levels 300 and 1000, one target and five, against the Deadeye (1258 / 4733) and the Elementalist (3378 / 10882).
**Result: nothing to tune. No number changed.**

**What is new.** Nearly every attack spell of the line is a weapon strike (`ChaosSpell.weaponStrike`, ORIGIN_MELEE or
ORIGIN_RANGED), and with the Creed those poisoned before O158 already. The hits O158 adds are the ORIGIN_SPELL ones:
**Venom Spiral** (Thief, Ninja: 5 ticks of 1 s, every tick is a hit) and **Smoke Bomb** (all three: 3 of the pack). The line
has no wand. So the change is small by construction.

**The rule** (`thief_combat.lua` `onOffence`, `classes.lua` `poisonTick`): one poison condition per target. Every
qualifying hit adds a new condition, which **replaces** the running one (4 ticks of 1 s from that hit, the tick clock runs
on). A tick is `hit x share x classScale x 1.3 / 4` (Thief and Samurai 0.39 of the last hit a second, Ninja 0.234). Sources
never stack. They only change which hit the next ticks copy. A weak Spiral tick (a fifth of a Spiral cast) replaces the
poison of a strong auto attack, so the new source can lower the poison as well as raise it. Only the C++ side decides
whether a weaker new condition replaces a stronger running one; the repo documents "replaces" (Thief poison above), so
that is the main column. The other reading (a weaker hit does not replace a stronger one) is the second.

**Method.** A time simulation, 120 s, per target: the harness rotation of `rotation_sim.py` (the C4 kit on cooldown, the
strongest ready first; the best set of 5 as a check), the auto attack at the class's swing (Thief 1.5 s, Ninja 1.3 s,
Samurai 1.7 s) with the uncut weapon hit of the "Thief line" table (no tree), the spell hits at their cast times (a Spiral as
5 ticks, an area spell on min(5, targets) with the 5-target total shared evenly, the Ninja's off-hand strike never
poisons so it is taken out of Gutting Slash, Blade Flurry and Last Breath), the poison condition as above. Five auto attack
phases averaged. It runs "before" (weapon hits and weapon strikes poison) and "after" (plus Spiral ticks and Smoke Bomb).
The model poison is scaled to the build with one number per class and level: the Creed's computed one target gain of
"Thief poison" (100 / 470 Thief, 46 / 349 Ninja, 64 / 350 Samurai at 300 / 1000) divided by the model's "before" poison
on one target. The same number scales the 5 target poison. The 5 target "without the Creed" rows are the C4 table plus
the kit of "Pack farming" (Thief 1898 / 6274, Ninja 1927 / 7621, Samurai 1544 / 5035), the last numbers that exist; the
10-24 spell factor fit kept their score, not their split, so read them to a few percent. The Creed was never measured on
five targets.

One target (total with the Creed, before O158 -> now; main reading, in brackets the other):

| Class | Level | Poison, model before -> after | Total before -> after | Deadeye ahead before -> after |
|---|---|---|---|---|
| Thief | 300 | 234 -> 214 | 964 -> 956 (-0.9%) [971] | +30.5% -> +31.7% |
| Ninja | 300 | 133 -> 130 | 1162 -> 1161 (-0.1%) [1165] | +8.3% -> +8.4% |
| Samurai | 300 | 279 -> 254 | 733 -> 727 (-0.8%) [735] | +71.6% -> +73.0% |
| Thief | 1000 | 403 -> 378 | 3108 -> 3079 (-0.9%) [3136] | +52.3% -> +53.7% |
| Ninja | 1000 | 226 -> 224 | 4432 -> 4429 (-0.1%) [4458] | +6.8% -> +6.9% [6.2%] |
| Samurai | 1000 | 446 -> 405 | 2776 -> 2744 (-1.2%) [2785] | +70.5% -> +72.5% |

Five targets (same reading; the Elementalist ahead is 3378 / 10882 over the total):

| Class | Level | Creed poison before -> after | Total before -> after | Elementalist ahead before -> after |
|---|---|---|---|---|
| Thief | 300 | 448 -> 494 | 2346 -> 2392 (+2.0%) [2200 -> 2239] | +44% -> +41% |
| Ninja | 300 | 296 -> 276 | 2223 -> 2203 (-0.9%) [2186 -> 2188] | +52% -> +53% |
| Samurai | 300 | 318 -> 346 | 1862 -> 1890 (+1.5%) [1769 -> 1774] | +81% -> +79% |
| Thief | 1000 | 1984 -> 2183 | 8258 -> 8457 (+2.4%) [7708 -> 7862] | +32% -> +29% |
| Ninja | 1000 | 2800 -> 2592 | 10421 -> 10213 (-2.0%) [9760 -> 9779] | **+4.4% -> +6.5%** [11.5% -> 11.3%] |
| Samurai | 1000 | 1776 -> 1927 | 6811 -> 6962 (+2.2%) [6277 -> 6416] | +60% -> +56% |

The best set of 5 instead of the harness kit gives the same picture (one target -0.8% to +0.8%, five targets -0.9% to +3.3%,
Ninja at level 1000 +9% / +10% behind the Elementalist in area, 6.8-7.1% behind the Deadeye on one target).

**Reading it.**
- O158 moves every total by under 1.3% on one target and under 3.3% on five, in both directions. The spread of a run is
  5-10%. No class passes the Deadeye (the Ninja at level 1000 stays 6.2-6.9% behind) and none passes the Elementalist.
  The Thief, the Samurai and the Ninja at 300 stay 30% or more behind their leader, as designed.
- Venom Spiral lowers the poison on one target for the Thief (a Spiral tick replaces a strong hit); Smoke Bomb, the
  Samurai's only new source, adds a hit on three more targets. In area the Thief and the Samurai gain 1.5-2.4%, the Ninja
  loses 0.9-2.0% (its small Spiral ticks replace its stronger strikes).
- **Open, not caused by O158:** the Creed's five target gain was never measured, and the model puts it at 12-26% of the
  line's area damage (a poison tick copies the last hit on each target, and the off targets get no auto attack to replace
  it). With the C4 kit the Ninja with the Creed at level 1000 is only 4.4-6.5% behind the Elementalist in area (11.5% under the
  other reading; the "without the Creed" row is the least certain input). That is under the owner's 8-10% lead, and
  the change of O158 moves it the other way. Measure it with the C4 harness on five targets (Ninja, two samples) before
  touching `poisonBonus` (class_tree.lua `ksBlackbloodCreed`, now 0.30): halving it to 0.15 would cost the Ninja about 3% in
  area and 1% on one target, the Thief 3% / 2%.
- No config number or code shape changed: `poisonBonus` 0.30, `evasionScale` 0.5, `poisonBlades.share` 1.2 and
  `classScale` stay.

### Overgrowth and Thorns for the Iron Sage and the Sentinel (2026-10-12, computed, not measured in game)

The old druid pair on the main tree's keystone nodes had no class since the class rework. The owner approved giving
them to the classes they fit (docs/CLASSES.md "Phase 2b"): **Overgrowth** to the Iron Sage (Wrath, 621) and **Thorns**
to the Sentinel (Resolve, 624), each only its own node (`c` and the `ironsage` / `sentinel` variants in
`passivetree_data.lua`). 621 is 26 points from the start (25 from the class start), 624 25.

**Overgrowth** (`passivetree_keystones.lua` `cfg.overgrowth`): heals the Iron Sage casts on another player (Kindled Breath,
Flowing Mercy, Mantra of Stone; not self heals, not the Kindled Breath heal over time) heal `percent` of the heal again in
3 pulses at 2, 4 and 6 s. Two changes:
- The pulses are plain health (`Chaos.heal`), so the healer's bonuses count once, in the heal that planted them. In game
  each pulse was a new heal and got them again: 1626 left 3 x 225 (41%) instead of 3 x 162 (30%).
- A new heal on the same player adds its share to what is left. Before, it replaced the running regrowth: with Mantra
  of Stone every 2 s most of each share was lost.

Model: the "Healing" table's Iron Sage per second on an ally (level 300 / 1000: Kindled Breath 544.5 / 693 direct and
326.7 / 415.8 heal over time, Mantra of Stone 758.4 / 1113.6 per ally, Chi Ward 136 / 302). Tree builds as in "The
combat log wrapper and the balance": the Iron Sage's spell heals x1.10 / x1.95, the Illusionist's x1.53 / x2.13 over
the no-tree, no-Weaver's-Grace heal, i.e. x1.32 / x1.84 on the table's rows that already have Weaver's Grace (the
smaller reading, so the Illusionist's lead is the low end). Group: 4 allies, Flowing Mercy on (Kindled Breath also on
a second ally for 40%). The path to 621 is not charged (it costs the Iron Sage about 25 healing or vitality points),
so the Iron Sage's numbers are the high end.

| Overgrowth | Level | Iron Sage, one ally /s | Illusionist ahead | Iron Sage, group /s | Illusionist ahead |
|---|---|---|---|---|---|
| none | 300 | 1896 | +38% (2618) | 4769 | +35% (6454) |
| none | 1000 | 4241 | +30% (5521) | 11462 | +20% (13753) |
| 30% (the druid's) | 300 | 2326 | +12.6% | 6022 | +7.2% |
| 30% | 1000 | 5298 | +4.2% | 14635 | **-6.0%** (the Iron Sage ahead) |
| **10% (set)** | 300 | 2039 (+7.6%) | +28% | 5186 (+8.8%) | +24% |
| **10% (set)** | 1000 | 4593 (+8.3%) | +20% | 12520 (+9.2%) | +9.9% |
| 8% | 1000 | 4522 | +22% | 12308 | +11.7% |

At 30% the Iron Sage would pass the Illusionist in a group at level 1000, so the Iron Sage gets 10%: +8-9% healing, the
Illusionist 10-28% ahead. The group at level 1000 is under the owner's ~12% by two points before the path cost (8%
would meet it everywhere). With the healer's bonuses on every pulse, 10% would be ~12-14%. The Iron Sage's damage is
unchanged (no damage on the node). Measure on an ally before tuning further.

**Thorns** (unchanged: 30% of the melee or ranged hit taken + 2 x magic level, earth, no cooldown; the engine's stat
window +20% at intelligence 20 is in it, the tree's bonuses and the class factor are not). The Sentinel at magic level
25 / 40: 330 back per 750 hit at level 300, 816 per 2000 hit at level 1000. It is the Sentinel's answer to the
Juggernaut's Bulwark (reflect 30% of melee, with a 15% block); no toughness, so the Juggernaut stays the tankiest.
Damage while it holds a pack (computed, one hit every 2 s per attacker): level 300 +165 / s per attacker (one: 750 ->
~915; five: 1211 -> ~2036, the Elementalist 3378), level 1000 +408 / s per attacker (one: 2034 -> ~2442, the Deadeye
4733; five: 3495 -> ~5535, the Elementalist 10882). On the dummies (they do not hit) it adds nothing. It stacks with
Penitent's Wrath (376: a holy answer, 40% + 4 x magic level, one every 0.5 s), which halves the Sentinel's own aura.

### Mastery nodes of the class sections (2026-10-12, not measured)

The four mastery nodes (665-668, server/README.md "Passive tree planner and mastery nodes") add one node to each class section;
the table above was measured before them and is unchanged. Each effect is sized against the notables and line nodes of its
section, never above them (for example Keen Edge crit chance +2 / amount +5 against Precise Strikes +2 / +6, Tough Hide
vitality +4 / physical absorb +2 against Steel Discipline +5 / +3, Iron Knuckles physical +6 / strength +2 against Iron Fist
+6 / +3, Oath of Flame holy +6 / strength +2 against Holy Vigor holy +6 / vitality +3). A build takes it in place of one
ordinary node (1-2 of a stat), so a tree build of 73 / 248 points changes by one notable at most. Measured 2026-10-12
("Line keystones, masteries and weapons measured in game" above): each damage choice +2-4% on its own damage type, a
build 1-3%, below the spread of a run; as sized.

### Class sections of the Warrior, Ranger and Mystic lines (O449, 2026-11-10, computed)

Nothing here was run on a server or measured. The notables, line nodes and mastery effects are plain tree stats at or below the
median of the older sections (line nodes 7, plain notables 8, mastery effects 7 by the sum of the stat values). The keystones are
sized under the signature keystones of the other lines; the sums use the rules in `section_keystones_config.lua`.

| Keystone | Class | Gain | Price | Net, computed |
|---|---|---|---|---|
| Unbroken Line | Juggernaut | damage taken -8% with 4 enemies next to a shield (-2% each); Immovable alone is -8% / -16% | weapon hits -5% | defensive: about 8% of the damage taken in a pack for 5% of the weapon damage |
| Open Veins | Berserker | a bleed of 50% of the hit over 4 s, one bleed at a time | two-handed hits -8% | a hit every 2 s: +25% of a hit, the hit x0.92: about +15% on a target that lives (Barbed Quiver: +30%, the hit x0.90: +17%) |
| Lone Mark | Deadeye | +12% on a target alone (Hunter's Focus up to +20%) | -8% in a crowd | single target +12%, a pack -8%; the class order of one target is not moved by the tree |
| Wolfbond | Beastmaster | the wolf factor x1.20, with Pack Alpha x1.62 | own bow hits -8% | with the wolves' share of the damage in `companion_model.py` (23% at 100, 53% at 1000 with the tree): -1.6% at 100, +6.8% at 1000 |
| Convergence | Elementalist | +12% on a target with 2 or more others within 2 sqm | -7% on a lone target | a pack +12%, a lone target -7% |
| Phantom Double | Illusionist | 20% x 60% = +12% of a spell hit | spells -5% | about +6% |

The two largest direct gains, Lone Mark and Convergence, are +12% in the case they were made for; Wolfbond's +20% is on the wolves
only (about +7% of the class total at level 1000). The class order of `class_dps_model.py` does not read the tree (the measured table
`class_dps_measured.csv` has no tree nodes), so no row moved; the Recommended builds that take the new line nodes moved
`survival_model.py` and `pvp_model.py` slightly (server/README.md "Passive tree: class sections of the Warrior, Ranger and Mystic
lines (O449)").

### Round 4 keystones (O450, 2026-11-10, computed)

Nothing here was run on a server or measured. The rules are in `round4_keystones_core.lua`, the numbers in
`round4_keystones_config.lua`; `tests/round4_keystones_test.lua` computes every figure below from them. Net = the factor on the
damage you deal in the keystone's own specialty, price included. The owner's rule is at most +40% over the class default in the
specialty; the worst stack is the keystone with two others of the median size (+12% each, Lone Mark and Convergence).

| Keystone | Class lines | Gain | Price | Net | Worst stack |
|---|---|---|---|---|---|
| Momentum | Ranger, Thief, Monk | +1% per 5% of speed above the base, 10% at most (the unique items' statscale rule) | damage taken x1.08 | x1.10 at the fastest legal speed | x1.380 |
| Attunement | Mystic, Necromancer, Templar | the favoured element x1.11 | the other elements x0.85 | x1.11 with one element; x0.915 with four in equal parts | x1.392 |
| Open Wounds | Monk, Templar | a bleed of 40% of the hit over 4 s, one bleed at a time | those hits x0.92 | a hit every 2 s: 0.92 x (1 + 0.40 x 2/4) = x1.104; every 333 ms: x0.95; every 10 s: x1.288 | x1.385 |

Momentum at the fastest legal speed (items 12%, Paragon 10%, Vigil of Haste 15%, the tree's 80 speed points, and with Banner Call 10%
and Ember of Haste 25%; the walk speed stops at `maxPlayerSpeed` 2600). The vocation base is 220; the Ninja's 232 changes the percent by less
than one point:

| Level | Base speed | Sustained above the base | Gain | With Banner Call and Ember | Gain |
|---|---|---|---|---|---|
| 100 | 517 | 52.5% | +10% | 87.5% | +10% |
| 500 | 1217 | 43.6% | +8% | 78.6% | +10% |
| 1000 | 1717 | 41.7% | +8% | 51.4% (top speed 2600) | +10% |

The gain is capped, so a mount, a future source of speed or any other addition cannot pass +10%; the keystone gives nothing on top of
a speed-scaling unique (Short Ways Home, Road of Blood, Down Never Back, Parting Undergrowth, Rooftop Run, Dust Never Settles, Endless
Road, Road Turns to Ash: +20% to +40%): the larger counts. The price is paid by the one who runs, in damage taken. Older keystones
can pass +40% together (Longshot +30% with Hobbling Shot +20% on a hobbled target) without these; that is not changed here.
No balance model reads the tree builds that changed (55 Focus builds; no Recommended role changed), so no model row moved.

### Line keystones and the path notables (2026-10-12, computed; the measured values are above)

The keystones were measured on 2026-10-12: "Line keystones, masteries and weapons measured in game" above (Blackblood
Creed and the Bone Lord's Covenant come out higher than computed at level 1000 and break the class order). The fixes of
that day: "Class order fixes" above (the Creed's poison +30%, Covenant +20% for the Bone Lord). The table below is
from before them.

Not run on the dummies: the C4 harness (`zz_c4.lua` and the client rotation, test-only) needs a live test server and was not
run for this change. Every number below is computed from the tables above and the formulas, and marked so; the
dummies do not hit back, so the defensive halves of the keystones (and Penitent's Wrath and Scarred Discipline as a
whole) would not show on them anyway. Measure with the C4 harness, and a monster hitting the character, at the next
class factor tuning.

**Line keystones** (server/README.md "Passive tree: class sections and per-class keystones"; the C4 table above is the
"before"):

| Keystone | Class | 300: 1 target | 1000: 1 target | Other | Price (computed) |
|---|---|---|---|---|---|
| Blackblood Creed | Thief | 870 -> ~920 (+6%) | 2391 -> ~2530 | the poison was ~11% of the Thief's damage (0.6 of a weapon hit over 4 s against a hit every 1.6 s, the 300 rotation) | evasion 8% -> 4%: weapon hits taken effectively +4% |
| | Ninja | 1121 -> ~1180 (+5%) | 3565 -> ~3740 | the off-hand strike never poisons; the Deadeye stays 10% / 18% ahead | 12% -> 6%: +6% |
| | Samurai | 751 -> ~790 (+5%) | 2025 -> ~2130 | | 5% -> 2.5%: +3% |
| Covenant of the Grave | Necromancer | 1009 -> ~1090 (+8%) | 2598 -> ~2880 (+11%) | minions 40% of its damage (4 skeletons x 61 / s with the curse, 300) | the own spells -25% |
| | Lich | 1164 -> ~1040 (-10%) | 4037 -> ~3710 (-8%) | the shade is 16% of its damage: a minion keystone does not suit the Lich (Hoarded Souls does) | |
| | Bone Lord | 1158 -> ~1190 (+2.5%), 5 targets 2326 -> ~2740 (+18%) | 4104 -> ~4430 (+8%), 5 targets 7883 -> ~9300 (+18%) | the skeletons' splash makes the area gain; the Elementalist stays ahead (3442 / 11004, +25% / +18%) | |
| Scarred Discipline | Monk line | unchanged on the dummies | unchanged | +1 chi per hit taken (one per 2 s): the chi income in melee doubles (0.5 / s from the auto attack plus 0.5 / s from hits) | no evasion (Monk 6%, Shadowfist 8%, Iron Sage 4%); -10% damage taken at 3+ chi, about even against weapon hits at 3+ chi half the time, better against spells |
| Penitent's Wrath | Templar line | unchanged on the dummies | unchanged | per hit taken: 40% + 4 x magic level (magic level 25 / 40: +100 / +160); a monster hitting 1000 every 2 s takes ~250 / s holy back (+28% on the Templar's 904 at level 300 while tanking it) | aura 6% -> 3% (Inquisitor 4 -> 2%, Sentinel 12 -> 6%, with Bastion 16 -> 8%): the party's effective health -3% / -6% |

**Path notables** (27 small nodes turned into notables, server/README.md "Passive tree notables on the paths"). The C4
build weights ("damage per point" of each archetype, test-only) and its greedy builder were run offline on the tree data
before and after (a copy of `zz_c4.lua C4.plan` reading `passivetree_data.lua`; value = the weighted stats of the build,
damage = (100 + value after) / (100 + value before)):

| Archetype (classes) | 73 points: tree value | damage | 248 points: tree value | damage |
|---|---|---|---|---|
| melee (Warrior line, Thief line) | +1.6% to +2.7% | +0.8% to +1.5% | +3.6% to +3.8% | +2.3% |
| ranger (Ranger line) | +0.0% to +1.7% | +0.0% to +0.7% | +3.9% to +4.0% | +2.4% |
| caster (Mystic, Elementalist) / Illusionist | +2.2% / +1.3% | +0.9% / +0.5% | +3.4% / +3.9% | +2.1% / +2.2% |
| necro (Necromancer line) | +1.8% to +2.2% | +0.7% to +0.9% | +2.9% | +1.6% |
| monk (Monk line) | +2.6% to +2.8% | +1.4% to +1.5% | +4.2% to +4.3% | +2.5% to +2.6% |
| templar (Templar line) | +1.6% to +1.8% | +0.7% | +3.8% to +3.9% | +2.3% |
| tank view (absorbs, health; Juggernaut, Sentinel) | +4.0% / +1.2% | | +4.4% / +4.3% | |

So a build gains about one notable's premium per 25-50 points: +0.5% to +1.5% damage at level 300 and +1.6% to +2.6% at
level 1000, the same for every class within a point, below the harness spread (+-5%); the leads of the C4 table keep.

### Build archetypes (2026-10-12, computed, not measured in game)

The twelve archetype keystones and their uniques (server/README.md "Build archetypes", docs/BUILDS.md). Not run on the
dummies: the C4 harness needs a live test server. Every number below is computed from the C4 table above ("Classes with
the passive trees") and the formulas, and marked so. The dummies never die and never hit back, so the spreads, the
shatter, the reflect and the leech would not show on them anyway. Measure with the C4 harness, a dying pack and a
hitting monster at the next class factor tuning.

Assumptions (the computation is test-only): maximum health with tree and gear x1.20 / x1.25 of the vocation's (level 300 /
1000); the archetype's own element nodes +10% / +20% on its own damage (aura, relic, Aether Edge); the class factors of
`ChaosClassTree.classDamage` on that own damage; weapon share of the Ranger line's damage 38% / 49% (the "Roles and
balance" tables); crit chance 15% / 25% (Shadowfist 30% / 40% with the focus), a crit x1.5; the Elementalist's spells
96% of its area damage, one area cast every 2 s; the Inquisitor half fire or holy, a branding hit 1500 / 4000; energy
shield 740 / 1500 (four T5 / T7 flat mods and a percent mod); a monster hitting 1000 / 3000 every 2 s, item reflect 15%;
an ice-weighted rotation x0.91 for Winter's Lattice and about +16% (+21% with the Shard) from shatters while a pack dies;
for Contagion Rite a kill every 6 / 9 s seeding 3 x 5 ticks of 24% of a weapon hit.

| Archetype (keystone) | Class | 300: 1 target | 300: 5 targets | 1000: 1 target | 1000: 5 targets | Against the leaders (300 / 1000) |
|---|---|---|---|---|---|---|
| Pyre Walker (Pyre Oath) | Juggernaut | 781 -> 827 | 1623 -> 2422 | 2569 -> 2831 | 4424 -> 7838 | 1T -37% / -38%, 5T -30% / -29% |
| Pyre Walker (Pyre Oath) | Warrior | 886 -> 906 | 2127 -> 2800 | 2351 -> 2667 | 6280 -> 9230 | 1T -31% / -42%, 5T -19% / -16% |
| Pyre Walker (Pyre Oath) | Berserker | 974 -> 906 | 2932 -> 3079 | 2634 -> 2820 | 8218 -> 10385 | 1T -31% / -38%, 5T -11% / -6% |
| Pyre Walker (Pyre Oath) | Templar | 904 -> 854 | 1422 -> 1946 | 2103 -> 2084 | 3375 -> 5064 | 1T -35% / -54%, 5T -43% / -54% |
| Pyre Walker (Pyre Oath) | Inquisitor | 1086 -> 951 | 2056 -> 2225 | 3556 -> 3122 | 6192 -> 6920 | 1T -28% / -32%, 5T -35% / -37% |
| Pyre Walker (Pyre Oath) | Sentinel | 743 -> 722 | 1285 -> 1787 | 1948 -> 1968 | 3429 -> 5105 | 1T -45% / -57%, 5T -48% / -54% |
| Bloodsworn Reaver (Sanguine Covenant) | Berserker | 974 -> 974 | 2932 -> 2932 | 2634 -> 2634 | 8218 -> 8218 | 1T -26% / -42%, 5T -15% / -25% |
| Bloodsworn Reaver (Sanguine Covenant) | Warrior | 886 -> 886 | 2127 -> 2127 | 2351 -> 2351 | 6280 -> 6280 | 1T -32% / -49%, 5T -38% / -43% |
| Iron Bastion (Thornbound Oath) | Juggernaut | 781 -> 878 | 1623 -> 2336 | 2569 -> 2837 | 4424 -> 6607 | 1T -33% / -38%, 5T -32% / -40% |
| Iron Bastion (Thornbound Oath) | Sentinel | 743 -> 844 | 1285 -> 2032 | 1948 -> 2278 | 3429 -> 5711 | 1T -36% / -50%, 5T -41% / -48% |
| Stormquiver (Stormstring) | Deadeye | 1312 -> 1262 | 1446 -> 1935 | 4571 -> 4347 | 5385 -> 7580 | 1T -4% / -5%, 5T -44% / -31% |
| Stormquiver (Stormstring) | Ranger | 1075 -> 1034 | 1409 -> 1809 | 3673 -> 3493 | 5305 -> 7069 | 1T -21% / -24%, 5T -47% / -36% |
| Cascade (Cascade Edge) | Ninja | 1121 -> 1077 | 1424 -> 1931 | 3565 -> 3446 | 5101 -> 7783 | 1T -18% / -25%, 5T -44% / -29% |
| Cascade (Cascade Edge) | Shadowfist | 1181 -> 1145 | 1262 -> 2333 | 3683 -> 3591 | 3948 -> 8269 | 1T -13% / -21%, 5T -32% / -25% |
| Cascade (Cascade Edge) | Deadeye | 1312 -> 1260 | 1446 -> 2048 | 4571 -> 4419 | 5385 -> 8862 | 1T -4% / -3%, 5T -40% / -19% |
| Effigy Caller (Effigy Covenant) | Elementalist | 913 -> 712 | 3442 -> 3805 | 2954 -> 2304 | 11004 -> 12166 | 1T -46% / -50%, 5T +11% / +11% |
| Effigy Caller (Effigy Covenant) + Idol | Elementalist | 913 -> 712 | 3442 -> 4400 | 2954 -> 2304 | 11004 -> 14067 | 1T -46% / -50%, 5T +28% / +28% |
| Effigy Caller (Effigy Covenant) | Mystic | 803 -> 626 | 2692 -> 2976 | 2439 -> 1902 | 8354 -> 9236 | 1T -52% / -58%, 5T -14% / -16% |
| Effigy Caller (Effigy Covenant) | Necromancer | 1009 -> 787 | 1069 -> 1182 | 2598 -> 2026 | 2622 -> 2899 | 1T -40% / -56%, 5T -66% / -74% |
| Rime Orb (Winter's Lattice) | Elementalist | 913 -> 831 | 3442 -> 3633 | 2954 -> 2688 | 11004 -> 11616 | 1T -37% / -41%, 5T +6% / +6% |
| Rime Orb (Winter's Lattice) + Shard | Elementalist | 913 -> 831 | 3442 -> 3790 | 2954 -> 2688 | 11004 -> 12117 | 1T -37% / -41%, 5T +10% / +10% |
| Ember Brand (Sigil of Cinders) | Inquisitor | 1086 -> 1142 | 2056 -> 2395 | 3556 -> 3694 | 6192 -> 7084 | 1T -13% / -19%, 5T -30% / -36% |
| Ember Brand (Sigil of Cinders) | Elementalist | 913 -> 897 | 3442 -> 3382 | 2954 -> 2902 | 11004 -> 10811 | 1T -32% / -37%, 5T -2% / -2% |
| Storm Palm (Aether Edge) | Shadowfist | 1181 -> 1203 | 1262 -> 1284 | 3683 -> 3758 | 3948 -> 4023 | 1T -8% / -18%, 5T -63% / -63% |
| Storm Palm (Aether Edge) | Inquisitor | 1086 -> 1102 | 2056 -> 2072 | 3556 -> 3594 | 6192 -> 6230 | 1T -16% / -21%, 5T -40% / -43% |
| Reliquary Keeper (Reliquary Vow) | Sentinel | 743 -> 771 | 1285 -> 1668 | 1948 -> 2012 | 3429 -> 4382 | 1T -41% / -56%, 5T -52% / -60% |
| Reliquary Keeper (Reliquary Vow) | Templar | 904 -> 923 | 1422 -> 1827 | 2103 -> 2152 | 3375 -> 4334 | 1T -30% / -53%, 5T -47% / -61% |
| Iron Pilgrim (Open Hand Creed) | Templar | 904 -> 872 | 1422 -> 1372 | 2103 -> 2177 | 3375 -> 3493 | 1T -34% / -52%, 5T -60% / -68% |
| Iron Pilgrim (Open Hand Creed) | Sentinel | 743 -> 717 | 1285 -> 1240 | 1948 -> 2016 | 3429 -> 3549 | 1T -45% / -56%, 5T -64% / -68% |
| Plaguebearer (Contagion Rite + Blackblood Creed) | Thief | 870 -> ~850 | 870 -> ~1500 while the pack dies | 2391 -> ~2340 | 2297 -> ~3500 while the pack dies | 1T -35% / -49%, 5T -56% / -68% |
| Plaguebearer | Ninja | 1121 -> ~1090 | 1424 -> ~2200 while the pack dies | 3565 -> ~3480 | 5101 -> ~6700 while the pack dies | 1T -17% / -24%, 5T -36% / -39% |

### Effigy rebalance (2026-10-18, computed)

Owner report: "the effigy lowers my DPS, make it hit harder". Cause, from the model the table above used: the price took
35% of the spell damage (`ownSpell` 0.65) and each pulse is a share of the already priced hit, so two effigies gave back
2 x 0.22 x 0.65 = 0.286 of a cast: a net loss in a pack (-6% for the Elementalist, -27% for the Mystic), -31% on one
target (no effigy there) and only +8% with the Idol's third effigy.

| | before | now |
|---|---|---|
| price (`ownSpell`) | spells x0.65 | spells x0.75 |
| pulse (`share`, of the priced average hit, per enemy, every 2 s) | 22% | 24% |
| back per cast, two effigies (2 x share x ownSpell) | 0.286 | 0.360 |
| net in a pack (2+ targets), Elementalist rotation (spells 96% of the area damage) | -6.1% | **+10.6%** |
| net in a pack with the Idol (three effigies) | +7.6% | **+27.8%** |
| net on one target (spells 88% of the damage; no effigy rises, the price stays) | -30.8% | **-22%** |

`ChaosArchetypesCore.effigyNetGain(unique, spellShare, castMs)` and `effigyNetSingle(spellShare)` compute those lines
(`archetypes_test.lua` pins them). One target remains a loss because no effigy rises there (`minTargets` 2) and a ranged
caster would stand out of the effigy's 3 sqm anyway: the keystone is an area one (docs/BUILDS.md says "single target is
poor"). Rows moved in the table above: Effigy Caller Elementalist 3231 -> 3805 (5 targets, level 300) and 10328 -> 12166
(level 1000), with the Idol 4400 / 14067; Mystic 2527 -> 2976 / 7841 -> 9236; Necromancer (the old row, before the
Covenant of the Grave change) 1003 -> 1182 / 2461 -> 2899. The Elementalist still leads area (3442 / 11004 without a
keystone); with the Idol it is +28% over that, in line with the other archetype gains in the table (Cascade Edge Deadeye
+42% / +65%, Pyre Oath Warrior +32% / +47% in a pack). **Not measured in game**: run the C4 harness with a dying pack (the
dummies never die) before the next tuning, and watch that a pulse of 24% of 750 = 180 per enemy every 2 s per effigy does
not outgrow a boss fight.

Leaders after the change (the owner's order kept): the Deadeye leads single target (1312 / 4571; its own archetypes
1262 / 4347 with Stormstring, 1260 / 4419 with Cascade Edge, both still first); the Elementalist leads area (3442 /
11004; Rime Orb 3633 / 11616, +6%; with the Shard of the Long Winter 3790 / 12117, +10%; Effigy Caller with the Idol
4400 / 14067, +28% after the 2026-10-18 rebalance, was 3703 / 11839, +8%); no other class passes either leader (the closest: a Pyre Oath Berserker at level 1000, 10385, -6%
in area; Ember Brand Inquisitor 1142 / 3694 on one target, -13% / -19%). The single-target order behind the Deadeye
keeps (Cascade Edge bursts only on the other enemies, so it adds area, not single target).

Survivability (the toughness model of "Templar line"): Pyre Oath burns 2.5% and heals 2% of the maximum health a
second: -0.5% a second with no fire absorb, +0.75% with 50%; the Juggernaut's 19.6 effective health per level is
unchanged. Sanguine Covenant in a pack: 146 / 410 health a second for a Berserker (2.9% / 2.3% of its health; the cap is
6%), healing received -30%. Aether Edge: maximum health x0.8 (a Shadowfist 12 per level becomes 9.6, plus the shield).
Reliquary Vow: 0.3% of the maximum health a second + magic level for every party member within 3 sqm (37 / 120 a
second on an ally of 4000 / 13000 health), far below the Iron Sage's 1765 / 2525; the +5% party damage is under
Inspiring Illusion's +8%.

### Snares, vigils and Hollow Vessel (2026-10-12, computed; measured in game: the next section)

The second round of build archetypes (docs/BUILDS.md; server/README.md "Build archetypes", "Snares", "Vigils"). Not
run on the dummies: the C4 harness needs a live test server. Every number below is computed from the C4 table above
and the formulas, and marked so. The dummies stand still, so a trap set off at once and mines detonated after every
throw are the dummies' best case; a moving pack loses some snares.

Assumptions (the computation is test-only, like the first round's): one snare cast every 2 s (the attack group
cooldown), no other attack spell; the weapon share of the damage 38% / 49% for the Ranger line (as before) and 50%
for the Thief line; power 110 x 45 / 140 x 90 (distance or sword skill x attack); the tree and the class factor on a
snare's hit x1.10 / x1.20 and `ChaosClassTree.classDamage` (Ranger line 1.0 / 0.95, Deadeye 1.0, Thief 0.48 / 0.53,
Ninja 0.45 / 0.57); every burst hits all 5 dummies (they stand within 2 sqm); a mine x1.15 and detonated at once.
Snare hit per target before the tree: 353 / 924 (level 300 / 1000).

**Snare rows recomputed on 2026-10-13, computed after the in-game measure.** The measure found the snare builds 40-90%
over the rows computed with the first hit (707 / 1848) on the dummies, passing the Elementalist in area, and 30-34%
under them against a moving pack that hits back. The snare hit was halved (`snares_config.lua` `damage`: 0.2 / 0.045 /
10 .. 0.2 / 0.0675 / 20) and the snare rows below are computed again with the same assumptions. They are computed, not
measured; the other rows are unchanged.

| Archetype (keystone, unique) | Class | 300: 1 target | 300: 5 targets | 1000: 1 target | 1000: 5 targets | Against the leaders (300 / 1000) |
|---|---|---|---|---|---|---|
| Trapper (Snarewright's Creed) | Ranger | 1075 -> 590 | 1409 -> 1562 | 3673 -> 2187 | 5305 -> 4820 | 1T -55% / -52%, 5T -55% / -56% |
| Trapper + Snarewalker Greaves | Ranger | 1075 -> 614 | 1409 -> 1683 | 3673 -> 2253 | 5305 -> 5149 | 1T -53% / -51%, 5T -51% / -53% |
| Trapper + Greaves | Deadeye | 1312 -> 691 | 1446 -> 1760 | 4571 -> 2665 | 5385 -> 5714 | 1T -47% / -42%, 5T -49% / -48% |
| Mine-layer + Fusewright's Charm | Deadeye | 1312 -> 731 | 1446 -> 1960 | 4571 -> 2780 | 5385 -> 6285 | 1T -44% / -39%, 5T -43% / -43% |
| Mine-layer + Charm | Ranger | 1075 -> 654 | 1409 -> 1884 | 3673 -> 2362 | 5305 -> 5692 | 1T -50% / -48%, 5T -45% / -48% |
| Trapper + Greaves (the pets apart) | Beastmaster | 832 -> 536 | 1919 -> 1605 | 3267 -> 2084 | 9255 -> 4980 | 1T -59% / -54%, 5T -53% / -55% |
| Mine-layer + Charm | Ninja | 1121 -> 614 | 1424 -> 1168 | 3565 -> 2014 | 5101 -> 4012 | 1T -53% / -56%, 5T -66% / -64% |
| Trapper + Greaves | Thief | 870 -> 498 | 870 -> 1011 | 2391 -> 1420 | 2297 -> 3035 | 1T -62% / -69%, 5T -71% / -72% |
| Snare Trap without the keystone | Ranger | 1075 -> 602 | 1409 -> 1380 | 3673 -> 2326 | 5305 -> 4432 | 1T -54% / -49%, 5T -60% / -60% |
| Tithebound (Iron Tithe: Wrath x1.5, +7.5%) | Berserker | 974 -> 1047 | 2932 -> 3151 | 2634 -> 2831 | 8218 -> 8834 | 1T -20% / -38%, 5T -8% / -20% |
| Tithebound | Shadowfist | 1181 -> 1269 | 1262 -> 1356 | 3683 -> 3959 | 3948 -> 4244 | 1T -3% / -13%, 5T -61% / -61% |
| Tithebound | Inquisitor | 1086 -> 1167 | 2056 -> 2210 | 3556 -> 3822 | 6192 -> 6656 | 1T -11% / -16%, 5T -36% / -40% |
| Choir Herald (Covenant of Vigils), own damage | Sentinel | 743 -> 668 | 1285 -> 1156 | 1948 -> 1753 | 3429 -> 3086 | 1T -49% / -62%, 5T -66% / -72% |
| Choir Herald, own damage | Bone Lord | 1158 -> 1042 | 2326 -> 2093 | 4104 -> 3693 | 7883 -> 7094 | 1T -21% / -19%, 5T -39% / -36% |
| Vigil of Wrath on mana (anyone) | Deadeye | 1312 -> 1377 | 1446 -> 1518 | 4571 -> 4799 | 5385 -> 5654 | the leader itself +5% |
| Vigil of Wrath on mana (anyone) | Elementalist | 913 -> 958 | 3442 -> 3614 | 2954 -> 3101 | 11004 -> 11554 | the leader itself +5% |
| Hollow Palm (Hollow Vessel + Aether Edge) | Shadowfist | 1181 -> 1266 | 1262 -> 1347 | 3683 -> 4094 | 3948 -> 4359 | 1T -4% / -10% |
| Hollow Palm + Aetherbound Plate | Shadowfist | 1181 -> 1323 | 1262 -> 1404 | 3683 -> 4367 | 3948 -> 4632 | 1T +1% / -4% |
| Hollow Palm + Plate + Hollowglass Diadem (wearable; the Robe is body armour like the Plate) | Shadowfist | 1181 -> 1323 | 1262 -> 1404 | 3683 -> 4367 | 3948 -> 4632 | 1T +1% / -4% (the Diadem adds recharge, no damage) |

Hollow Palm: Aether Edge's 6% (10% with the Plate) of a shield of 2,831 / 8,244 (the health after Aether Edge's x0.8),
at 0.5 / 0.83 hits a second (the rate the first round's Storm Palm row implies). The Plate and the Stillheart Robe are
both body armour, so the row "Hollow Palm + Plate + Stillheart Robe" (1337 / 4417, Robe shield 3,127 / 8,844) could not
be worn; it is replaced by the Plate with the Hollowglass Diadem (computed, 2026-10-13).

Leaders after the change (the owner's order kept): the Deadeye leads single target and the Elementalist leads area at
both levels. Closest: the Hollow Palm with the Plate, 1323 / 4367 on one target, +1% / -4% against the Deadeye's
1312 / 4571 (computed; measured 1392 / 5342, which passes the Deadeye at level 1000: flag in the measured section). With the halved hit the best snare row, the Mine-layer Deadeye, computes to 1960 / 6285 in area
(-43% against the Elementalist) and 731 / 2780 on one target (computed, after the measure). Since the computed rows
fell 40-90% short of the dummies, the same halving applied to the measured snare share (the measured section) is the
better guide: the Mine-layer Deadeye about 3350 / 9260 in area, under the Elementalist's 3442 computed / 11275
measured, and about 3700 on one target at level 1000, under the Deadeye's 4670 measured (measured after the halving:
3372 / 10536 in area, see the measured section). On the computed rows no archetype passes a leader by more than the
~10% the rule allows; measured, the Hollow Palm with the Plate does at level 1000 (+14%). The vigils lift everyone who runs them by the same 5%: compared with
the leaders running Vigil of Wrath too, the order is unchanged (Tithebound Berserker -13% / -24% in area, the
Herald's party +6% instead of +5%).

Toughness (computed): Hollow Vessel's pool and recharge against health + shield without it (items 740 / 1,500 of
shield, health x1.20 / x1.25 of the vocation's):

| Hollow Vessel | Class | 300: shield | 300: pool (change) | 300: recharge | 1000: shield | 1000: pool (change) | 1000: recharge |
|---|---|---|---|---|---|---|---|
| Hollow Caster | Elementalist | 2047 | 2147 (-21%) | 716 / s | 5415 | 5515 (-30%) | 1895 / s |
| Hollow Caster, Robe + Diadem | Elementalist | 2343 | 2443 (-10%) | 1054 / s | 6015 | 6115 (-23%) | 2707 / s |
| Hollow Lich | Lich | 2397 | 2497 (-27%) | 839 / s | 6655 | 6755 (-35%) | 2329 / s |
| Hollow Palm | Shadowfist | 2830 | 2930 (-32%) | 990 / s | 8244 | 8344 (-39%) | 2885 / s |
| Hollow Templar line | Inquisitor | 3448 | 3548 (-36%) | 1207 / s | 10375 | 10475 (-41%) | 3631 / s |

Without the keystone the shield recharges 148 / 300 a second (20% of 740 / 1,500), starting 2 s after a hit; with it
the pool is smaller but comes back about five times as fast, starting after 1 s, and poison and life drain do nothing.
The vigils: Iron Tithe's Wrath and Haste reserve a third of the health (21% + 12%); Vigil of Iron's -6% is about +6%
effective health for the party, nothing more under the Sentinel's 12% aura.

### Snares, vigils and Hollow Vessel measured in game (2026-10-13)

Measured on a test server (base + src-patches 0001-0032 + install_all, cropped map, private MariaDB) with the Linux
client (base patches through 0042, pair things_custom21) under Xvfb. Same harness as the keystone check: C4 builds with
the keystone forced (`KS.build`), the fixed test kit (gear by the target level), 60 s on the Chaos Dummies after a
warm-up, health the dummies lost per second (1 target / 5 targets). Snares thrown as ice (no extra damage), one snare
cast every 2 s and Detonate Mines as soon as a mine is armed, no other attack spell, auto attack on. Raw output and the
harness are test-only and not in the repo.

**Snares** (measured, computed in brackets; leaders measured on the same server: Deadeye 1271 / 4670-4685, Elementalist
3496 / 10837-11275 in area):

| Archetype | Class | 300: 1 target | 300: 5 targets | 1000: 1 target | 1000: 5 targets |
|---|---|---|---|---|---|
| Trapper (Snarewright's Creed) | Ranger | 1215 (833) | 4558 (2777) | 4176 (2846) | 13726 (8111) |
| Trapper + Snarewalker Greaves | Ranger | 1271 (881) | 4879 (3020) | 4282 (2977) | 15236 (8769) |
| Trapper + Greaves | Deadeye | 1407 (958) | 5538 (3096) | 3962 (3428) | 14900 (9524) |
| Mine-layer + Fusewright's Charm | Deadeye | 1568 (1038) | 6238 (3497) | 5271 (3656) | 16439 (10667) |
| Mine-layer + Charm | Ranger | 1462 (961) | 5691 (3421) | 4439 (3194) | 17353 (9855) |
| Trapper + Greaves (no pets out) | Beastmaster | 866 (803) | 3347 (2941) | 3643 (2808) | 16491 (8600) |
| Mine-layer + Charm | Ninja | 1050 (753) | 2545 (1859) | 3303 (2514) | 9463 (6510) |
| Trapper + Greaves | Thief | 709 (626) | 2109 (1652) | 1937 (1823) | 6165 (5055) |
| Snare Trap without the keystone (C4 build) | Ranger | 1217 (797) | 4133 (2352) | 4079 (2852) | 12845 (7065) |

- Every Ranger and Deadeye snare row is 40-90% over its computed value. In area all of them pass the Elementalist
  (+18% to +78% at level 300, +16% to +57% at level 1000), the plain Snare Trap without the keystone too. On one
  target the Mine-layer Deadeye passes the Deadeye's own build (1568 against 1271, 5271 against 4670-4685) and the
  Mine-layer Ranger passes the Deadeye at level 300 (1462). The Thief, Ninja and Beastmaster rows are near the
  computed ones (+6% to +45%), below the leaders. At level 1000 the Beastmaster run had its pets' hits in it
  (`spell/phys` 3813 a second), so its area number is not "the pets apart".
- Why: the computation assumed power 110 x 45 (4,950) and x1.10 / x1.20 from the tree on a snare's hit. Measured: power
  8,094-8,165 at level 300 (royal crossbow attack 71 with its band) and 12,714 at level 1000 (as assumed); a fixed ice
  spell hit of 1000 lands as 1262 at level 300 and 2079 at level 1000 on the Ranger's Snarewright build (crit chance,
  ice and spell increments, the class factor), not 1100 / 1140. One trap per target: 868-1252 before the tree at
  level 300 (computed 707 average).
- The table above was measured **before** the snare hit was halved. **Applied 2026-10-13 (owner approved):** the hit
  halved in `snares_config.lua` `damage` (min 0.2 per level, 0.045 per power, 10; max 0.2 per level, 0.0675 per power,
  20). Measured again after the change, same server and harness: Mine-layer + Charm Deadeye level 300 1046 / 3372
  (was 1568 / 6238; the Deadeye 1271, the Elementalist 3496 in the same session); Mine-layer + Charm Ranger level 1000
  3252 / 10536 (was 4439 / 17353; the Elementalist 10837-11275); Mine-layer + Charm Deadeye level 1000 9037 in area
  (was 16439; its one-target run lost half its casts, not counted). The snares now sit just under the Elementalist in
  area on the dummies' best case and under the Deadeye on one target. The other rows were not run again.
- Snare hits carry their spell's name in the DPS meter ("Snare Trap", "Detonate Mines" with their icons; a mine that
  goes off by its fuse is "Seeker Mine"). Screenshot `dps_snares.png`.

**Snares against a pack that walks and hits back** (before the halving; Ranger, five Chaos Walkers that walk at speed 220 and hit 300
every 2 s each, health lost per second by the five; "arriving": the pack walks 6 sqm to the player once and stays;
"moving": the player jumps 7 sqm every 6 s, so the pack walks after it nine times a minute):

| Archetype | Level | Dummies, 5 targets | Arriving pack | Moving pack |
|---|---|---|---|---|
| Trapper + Greaves | 300 | 4879 | 4750 (-3%) | 3287 (-33%) |
| Mine-layer + Charm | 300 | 5691 | 5417 (-5%) | 3850 (-32%) |
| Trapper + Greaves | 1000 | 15236 | 15175 (0%) | 10664 (-30%) |
| Mine-layer + Charm | 1000 | 17353 | 17768 (+2%) | 11427 (-34%) |

A moving pack costs about a third of the snares' damage, as the docs expect ("a moving pack loses some snares"). Even
then the Ranger's snares match or pass the Elementalist's area on the dummies (3,378 / 10,837).

**Vigils** (Mystic 300 as the holder, Ally Warrior 300 in its party; a fixed hit of 1000 dealt or taken):

| What | Measured | Docs |
|---|---|---|
| Reservation, one by one | Wrath 35.0%, + Iron 70.0%, + Haste 90.0%; Clarity refused ("would reserve more than all of your mana") | 35 / 35 / 20 / 20%, all four 110% do not fit |
| With Covenant of Vigils | 24.5%, 49%, 63%, 77% (all four) | 77% |
| Covenant + Choirmaster's Circlet | 65.4% (all four) | 65% |
| Iron Tithe (Berserker 300) | health 21.0%, + Haste 33.0%, + Iron 54.0%; mana untouched | 21% + 12% |
| Wrath on the holder | 1311 -> 1378 (+5.0%) | +5% |
| Wrath, Iron Tithe | 1786 -> 1921 (+7.6%) | +7.5% |
| Iron on the holder | 500 -> 470 taken (-6.0%) | -6% |
| Iron, Iron Tithe (Berserker) | 390 -> 354 taken (-9.2%) | -9% |
| Haste | speed +152 on a base of 1017 (+15.0%); Iron Tithe +228 (+22.4%) | +15% / +22.5% |
| Clarity | 53 mana a second = 1% of the reduced maximum (5,388) | 1% of the maximum |
| Covenant of Vigils, own damage | 1311 -> 1180 (-10.0%) | -10% |
| Party member, plain holder, 2 sqm | +5.0% dealt, +15% speed; none at 6 sqm | +5%, 5 sqm |
| Party member, Covenant holder | +6.0% dealt, -7.2% taken, +18.0% speed at 2 and 7 sqm; none at 9 sqm | +6%, +20% effects, 8 sqm |

The buff bar shows one row per vigil with its percent and whose it is ("Your own: it reserves 35% of your maximum mana"
on the holder, "From a party member's vigil" on the ally; screenshots `vigils_holder_crop.png`, `vigils_ally_crop.png`).

**Bug found (fixed 2026-10-13, owner approved, by another helper):** in game Vigil of Wrath does nothing for a holder or a party member who has no archetype
keystone and no archetype unique. The hit rule is in the creature event `ChaosArchetypesHit` on the monster.
`archetypes.lua` registers it in two ways: on attack (`onTargetCombat`) only for players with an archetype flag or
unique, and at spawn through `onSpawn`, which looks the monster up by `self:getId()` one tick later. The engine calls
`onSpawn` before it places the monster, so the id is still 0 (engine `game.cpp` gives the id in `placeCreature`;
`bossspawns_config.lua` notes the same). No spawned monster gets the event. The fixed hits above were measured with the
event registered on the dummy. Without it the Wrath hit stays 1311 (+0%). As a result, as the code stands, area hits
on monsters nobody targeted also miss every archetype hit rule (the Snarewright price, Covenant of Vigils' -10%,
Effigy, Sigil, Cascade Edge and the shatter and poison marks), and the archetypes' death event is missing on them.
The fix in `archetypes.lua`: `spawnCb.onSpawn` registers the two events on `self` at once, after the passive tree's
callback. Measured again after it (no registration by the harness): a vigil-only Mystic's fixed hit 1311 -> 1376
(+5.0%) with Wrath on. The rotation rows below were measured before the fix, with the dummies registered by the
harness as the fixed code does.

**Vigil, Iron Tithe, Covenant and Hollow Palm builds on the dummies** (measured, computed in brackets; 1 target / 5
targets; the dummies carried the archetypes' hit event as the fixed code gives it). The rotations spread about +-10%
from run to run (the Deadeye's C4 build: 1204-1271 at level 300, 4086-4685 at level 1000), so they cannot show a 5%
vigil; the fixed hits above can.

| Build | Class | 300 | 1000 |
|---|---|---|---|
| Tithebound (Iron Tithe, Wrath + Haste on health) | Berserker | 874 (1047) / 2884 (3151) | 2585 and 2536 (2831) / 9058 and 9091 (8834) |
| Tithebound | Shadowfist | 1283 (1269) / 1357 (1356) | 4477 (3959) / 4516 (4244) |
| Tithebound | Inquisitor | 1173 (1167) / 2266 (2210) | 4094 (3822) / 6676 (6656) |
| Choir Herald (Covenant of Vigils), own damage | Sentinel | 668 (668) / 1177 (1156) | 1945 (1753) / 3058 (3086) |
| Choir Herald, own damage | Bone Lord | 815 (876) / 1489 (1759) | 3695 (3693) / 7216 (7094) |
| Vigil of Wrath on mana | Deadeye | 1204 (1377) / 1321 (1518); C4 build 1271 / 1323 | 4086 (4799) / 5376 (5654); C4 build 4670 / 4922 |
| Vigil of Wrath on mana | Elementalist | 955 (958) / 3531 (3614); C4 build 933 / 3496 | 3050 (3101) / 10868 (11554); C4 build 2751 / 11275 |
| Hollow Palm (Hollow Vessel + Aether Edge) | Shadowfist | 1224 (1266) / 1356 (1347) | 4623 (4094) / 4642 (4359) |
| Hollow Palm + Aetherbound Plate | Shadowfist | 1392 (1323) / 1334 (1404) | 5342 (4367) / 5605 (4632) |

- Hollow Palm shields: 2,279 / 8,026 (computed 2,831 / 8,244; Aether Edge's -20% health). The Plate and the
  Stillheart Robe are both body armour, so the computed "Hollow Palm + Plate + Stillheart Robe" row cannot be worn;
  the wearable set is the Plate row (measured).
- Over 10% off the computed value: the Tithebound Berserker at level 300 (-17% on one target), the Tithebound
  Shadowfist at level 1000 (+13%), the Choir Herald Sentinel at level 1000 (+11%), the Choir Herald Bone Lord at
  level 300 in area (-15%), the Hollow Palm at level 1000 (+13%) and with the Plate (+22% / +21%). All but the
  Hollow Palm rows stay below every leader: no change proposed for them (flag noted, the measured values are the
  reference).
- **Class order: the Hollow Palm with the Plate at level 1000 (5,342) passes the Deadeye (4,670-4,685) by
  14%**; without the Plate it is level with it (4,623, -1%). The Tithebound Shadowfist at level 1000 (4,477) is 4%
  behind, inside the 8-10% the owner wants. Aether Edge's energy is 858 / 1,426 a second of it: it reads the whole
  shield, and Hollow Vessel's shield is mostly health given up. Owner decision 2026-11-09: the Hollow Palm stays as it is
  (the fix proposed here is dropped).

**Hollow Vessel** (keystone 96 forced, items' energy shield 740 at level 300 / 1,500 at level 1000; "without": the C4
build with the same items; pool = health + maximum shield):

| Class | Level | Shield (computed) | Pool with / without (change; computed) | Recharge to full after a break | Without the keystone |
|---|---|---|---|---|---|
| Elementalist | 300 | 2048 (2047) | 2148 / 2773 (-23%; -21%) | first gain at 1.25-1.5 s, full at 4.0-4.75 s | first gain 2.5 s, full 7.5 s |
| Lich | 300 | 2400 (2397) | 2500 / 3788 (-34%; -27%) | 2.0 s, full 4.25 s | 2.25 s, 7.25 s |
| Shadowfist (no Aether Edge) | 300 | 3274 | 3374 / 5387 (-37%) | 2.0 s, full 4.25 s | 3.0 s, 7.0 s |
| Inquisitor | 300 | 3450 (3448) | 3550 / 5660 (-37%; -36%) | 1.5 s, full 4.75 s | 2.5 s, 7.5 s |
| Elementalist | 1000 | 5293 (5415) | 5393 / 8476 (-36%; -30%) | 1.75 s, full 3.75 s | 2.5 s, 5.75 s |
| Elementalist + Stillheart Robe | 1000 | 5892 (Robe + Diadem 6015) | 5992 | 1.5 s, full 3.25 s | |
| Lich | 1000 | 6488 (6655) | 6588 / 13390 (-51%; -35%) | 1.5 s, full 3.5 s | 2.25 s, 5.25 s |
| Lich + Robe + Hollowglass Diadem | 1000 | 7088 | 7188 | recharge 45% a second, full 3.25 s | |
| Shadowfist (no Aether Edge) | 1000 | 9472 | 9572 / 21953 (-56%) | 2.0 s, full 3.75 s | 2.75 s, 5.75 s |
| Inquisitor | 1000 | 10063 (10375) | 10163 / 22063 (-54%; -41%) | 1.75 s, full 2.75 s | 2.75 s, 4.75 s |

- Maximum health 100, recharge 35% a second (45% with the Diadem), the first gain 1 s after the hit (the 1 s think
  rounds it to 1.25-2 s); the plain shield starts after 2 s and recharges 20%.
- Life drain of 400: nothing taken. Poison (5 x 100, a condition): nothing taken. An earth hit of 400 (not a
  condition): taken from the shield, as intended. Without the keystone the drain and the poison come off the shield.
- The rifts' percent hit (`ChaosRiftCore.percentHit(Chaos.percentBase(p), share)` with no attacker, as `rift.lua`
  deals Scorched Earth / Rimefloor; 10%): 10% of health + maximum shield (215 of 2,148, 1,016 of 10,163), all from the
  shield; without the keystone 10% of the health.
- A monster hitting back (Elementalist 300, Chaos Walkers of 300 per 2 s, no heals): one walker never gets through
  (the shield is back to full between hits: 1,772-1,778); the same character without the keystone dies after about
  19.5 s. Two walkers (a hit about every second): the shield never starts its recharge and the character dies after
  about 10 s, with or without the keystone.
- **Flag (pool, not applied):** at level 1000 the pool is 51-56% smaller for the Lich, the Shadowfist and the Inquisitor, more than
  the docs' "20-40%" (computed -35% / -41%): the C4 builds take 45-48% tree health at level 1000, and only half of the
  health given up comes back as shield. Proposed fix: `arHollowVessel.fromHealth` 0.5 -> 0.65 (the Inquisitor 1000
  then about -43%, the Lich about -40%), or keep it and change the docs to "20-55%".
- **Uniques, the base items' equip rules (found here; fixed 2026-10-13, owner approved, step `uniqueequip`,
  server/README.md "Unique equip rules"):** the Stillheart Robe (base item 27390) needs level 400 in
  `movements.xml` and only the Mystic and Necromancer lines may wear it (its text says level 300); the Hollowglass
  Diadem (27668) is refused to the Elementalist ("You don't have the required profession"; Mystic, Illusionist and the
  Necromancer line only), and the Monk and Templar lines may wear neither. The Elementalist at level 300 can wear
  neither, so the "Hollow Caster, Robe + Diadem, Elementalist" rows and "Hollow Palm + Plate + Stillheart Robe"
  (the Plate and the Robe are both body armour) cannot be built in game. The Choirmaster's Circlet (27667) is likewise
  limited to the Mystic and Necromancer lines, so a Sentinel Choir Herald cannot wear it, and the Snarewalker Greaves
  (28115) needed level 300 (text: 120). Measured again after the fix: the Elementalist at level 300 wears the Robe
  and the Diadem, shield 2,343 (computed 2,343), recharge 45% a second.

The aura check (Scarlet Glimmer, look 712) is in server/README.md "Exclusives".

### Weak keystones re-measured (O452, 2026-11-10)

O873 note: Sigil of Cinders now costs x0.85 on damage that is not fire or holy (x0.80 when measured here). The keystone model (`server/tools/keystone_model.py`, `keystone_model.csv`) reads these O452 rows as measured; the measured Elementalist Sigil row is left out there, it was taken at x0.80.

The build audit named five keystone choices that pay a price for no gain. Measured on the real local server, tuned where numbers or one rule could
do it. Goal: against the same class and level with its default Recommended build (the first role of `passive_builds_config.lua`), a keystone build
gains +8% to +25% in its specialty and keeps its price; never above +40%. Owner decisions of 2026-11-09 kept: the Hollow Palm stays as it is, a
specialised build may be up to +40%.

**Rig (test-only, not in the repo).** Characters of Elementalist, Shadowfist, Inquisitor, Templar, Sentinel, Lich, Monk (and Berserker, Thief for Open Hand)
at level 500 and 1000, made in a private database from level 8, skills 119 / 140, magic level of the casters 111 / 140, stat window 20, the gear plan of the
2026-11-06 DPS run. Energy shield of the items 960 / 1500 (the C4 assumption) on every character, the baseline too. The tree: the default Recommended build
with all the points of the level (123 / 248 nodes); a keystone build is the same list with the cheapest path to the keystone first, so the keystone costs the
last nodes of the default build (the cost of the path is inside every number). Rotation of the helper's Auto setup. Modes: one dummy, five dummies (they
never die) and a dying pack (five monsters of 4,400 / 16,600 health, a dead one put back at once; damage = health taken off, overkill not counted). Samples
of 60 s after a 15 s warm-up; all characters of a level run in the same minute, so every ratio is variant against baseline of the same sample; three samples
per cell, the bracket is the lowest and highest ratio. Load under 6. Survival: no healing, hunt monsters as `survival_model.py` (per monster 266 / 556 physical
and 94 / 331 fire damage a second before armour at level 500 / 1000), 2 or 4 next to the character, seconds until a hit would kill, at most 90 s. The
Hollowglass Diadem was not worn in the rig (it only adds recharge); the Knuckles of the Unbound were (a unique copy, made unique before it is equipped).

**Numbers and rules changed** (`archetypes_config.lua`, `archetypes_core.lua`, `archetypes.lua`):

| What | Old | New | Why |
|---|---|---|---|
| Aether Edge, share without Hollow Vessel (`aloneShare`) | 0.06 | 0.33 | +2% for 20% less health; the Hollow Palm keeps `share` 0.06 and the Plate +0.04 |
| Open Hand Creed `damage` | 1.10 | 1.36 | -3% to -12% for giving up the weapon |
| Open Hand Creed, the Knuckles alone (`uniqueBase`, new) | 0.8 x 1.10 | 0.8 x 1.10 | the unique keeps the factor it had; with the keystone it is x1.10 more of `damage` as before |
| Open Hand Creed, strike spells of the Thief line (`noStrikeVocations`, new) | fist attack x damage | base attack 20 | the keystone gave the Thief +114% to +159% |
| Winter's Lattice `share` | 0.06 | 0.05 | a dying pack +35% at level 1000, over the goal |
| Sigil of Cinders, pulse clock | restarted by every cast | kept while the bearer is the same | a caster pulsed once in three casts |
| Hollow Vessel, health given up (`aloneFromHealth`, new) | 0.5 of the health after the cut | 1.1 of the full health, tree percent included | the shield lost the tree's vitality percent |

**Aether Edge** (one target, variant against default, mean of 3, bracket; all measured):

| Class | Level | Typical (items' shield 960 / 1500) before | after | Most the items can give (2,400 with the Plate) |
|---|---|---|---|---|
| Shadowfist | 500 | +8% [+5..+10] | +11% [+7..+15] | +41% [+38..+45] |
| Shadowfist | 1000 | -6% [-10..-2] | +5% [-2..+12] | +19% [+18..+22] |
| Inquisitor | 500 | -6% [-10..-2] | +7% [+6..+9] | +19% [+17..+22] |
| Inquisitor | 1000 | +0% [-1..+2] | +16% [+13..+23] | +17% [+11..+21] |
| Templar | 500 | -6% [-7..-5] | +3% [+2..+4] | +14% [+13..+16] |
| Templar | 1000 | +1% [-2..+3] | +8% [+6..+9] | +11% [+6..+13] |
| Sentinel | 500 | -3% [-13..+3] | +12% [+9..+16] | +41% [+35..+45] |
| Sentinel | 1000 | -2% [-5..+2] | +15% [+12..+17] | +38% [+37..+39] |

Shield sources, from the code (`chaos_item_mods.lua`, `chaos_energy_shield.lua`): the only sources of maximum energy shield are the item modifiers
"Maximum Energy Shield" (flat, cap 1,500) and "+% Maximum Energy Shield" (cap 60), on helmet, body armour, shield and jewels (amulet, ring). No set, gem, card, tree
node or unique adds shield (grepped). At level 1000 (item level 150 with a boss and a rift bonus, tier 8: 360-480 a roll) five items reach the 1,500 cap, so 1,500 x 1.6 = 2,400. At level 500 (item
level at most 115, tier 6: 195-270 a roll) five items give at most 1,350 flat, x1.6 = 2,160. The Aetherbound Plate is body armour and holds one of the five slots.
The Stillheart Robe and Hollow Vessel are not available to this path. So the most is 2,160 (level 500) and 2,400 (level 1000), share 0.33 + 0.04 = 0.37 with the Plate. The rig used
2,400 and the Plate at both levels (a little over the level 500 reach), so the last column is a safe upper bound. At the first value, 0.50, the same case measured Shadowfist +63%, Sentinel +54% / +58%
(level 500 / 1000); the gain is linear in the shield (0.2 to 0.6 tried). A cap on the energy per hit as a share of the hit (`aloneCap`) was tried at 0.30 and 0.80 and does not bound it: at 0.30 it took
the typical gain to nothing, at 0.80 the Sentinel stayed at +48% to +55%, so no cap is in the rule; the share is the guard. At 0.33 the worst case is the Sentinel at level 1000, +38% (its default build is the
tank build). At level 500 the rig's 2,400 is 10% over the reach of 2,160: the two +41% rows scale to about +36% there. Typical rows under +8% are the price of that guard (Templar level 500, Shadowfist level 1000): the path to the keystone costs up to 10 nodes of the default build.

**Open Hand Creed** (one target, mean of 3):

| Class | Level | Keystone before (1.10) | Keystone after (1.36) | Keystone and Knuckles of the Unbound after |
|---|---|---|---|---|
| Inquisitor | 500 | -9% [-9..-8] | +10% / +16% (measured at 1.33 / 1.38; the level 500 baseline was re-rolled in the 1.36 pass, a weaker unique weapon) | +16% / +23% (1.33 / 1.38) |
| Inquisitor | 1000 | -7% [-9..-5] | +18% [+17..+19] | +29% [+24..+34] |
| Templar | 500 | -12% [-13..-10] | +10% [+5..+16] | +19% [+17..+21] |
| Templar | 1000 | -3% [-7..-2] | +19% [+17..+21] | +33% [+29..+40] |
| Sentinel | 500 | -6% [-11..-3] | +15% [+14..+16] | +30% [+25..+37] |
| Sentinel | 1000 | -2% [-5..+2] | +21% [+21..+22] | +33% [+29..+38] |

The code, said exactly: a fist hit and a strike spell of an empty hand use factor `damage` with the keystone alone, `uniqueBase` x `uniqueEnable` (1.10 x 0.80 = 0.88, as before O452) with
the Knuckles alone, `damage` x `1 + uniqueBonus` with both. Before the first O452 pass the unique alone would have become 0.8 x 1.40 = 1.12; it stays 0.88 on purpose, so the unique is no keystone in disguise. With both,
the factor is 1.36 x 1.10 = about 1.50. The worst row with both is +30% (Sentinel level 1000); `damage` was lowered from 1.40 (Templar level 1000 +38% with the unique, spread to +45%) until the worst measured row with the
unique was at most +35%. Not wanted and not done: the +40% for a class that loses a two-hander or an off-hand:

| Class | Level | Keystone, 1 target |
|---|---|---|
| Berserker | 500 | -51% [-55..-48] |
| Berserker | 1000 | -56% [-59..-52] |
| Thief | 500 | -8% [-15..-2] |
| Thief | 1000 | +10% [-14..+38] |

The Berserker loses its two-hander and the keystone is simply bad for it. The Thief line reads an empty hand as a blade of the fist attack in its strike spells: without the guard the Thief gained
+114% (level 1000) and +159% (level 500); with `noStrikeVocations` its spells keep the base attack 20 and it is neutral. The Ninja and the Samurai use the same blade code and the same guard (measured: the Thief only).
The Warrior and the Juggernaut were not measured (their one-hand weapon is the Templar's).

**Other rows** (dying pack, mean of 3, from the first O452 pass; the numbers of Lattice and Sigil did not change after it):

| Keystone | Class | Level | 1 target dummy before | after | 5 targets dummy before | after | dying pack of 5 before | after |
|---|---|---|---|---|---|---|---|---|
| Sigil of Cinders | Elementalist | 500 | -11% [-12..-9] | -11% [-13..-10] | -15% [-18..-12] | -9% [-12..-6] | -21% [-37..-12] | -14% [-25..-6] |
| Sigil of Cinders | Elementalist | 1000 | -16% [-20..-13] | -12% [-13..-11] | -13% [-14..-12] | -18% [-22..-13] | -13% [-24..-6] | -19% [-22..-16] |
| Winter's Lattice | Elementalist | 500 | -13% [-13..-12] | -14% [-14..-13] | -14% [-15..-13] | -12% [-14..-11] | +15% [+11..+18] | +6% [-0..+10] |
| Winter's Lattice | Elementalist | 1000 | -12% [-14..-10] | -8% [-10..-7] | -13% [-20..-6] | -12% [-16..-5] | +35% [+24..+48] | +16% [+7..+27] |

Lattice: `share` 0.06 -> 0.05. Sigil of Cinders on an Elementalist did not move beyond the spread after the clock fix (one target -11% / -12%, five dummies -9% / -18%, pack -14% / -19% at level 500 / 1000;
before -11% / -16%, -15% / -13%, -21% / -13%): the Elementalist's damage is almost all ice and energy, the x0.8 price costs 16-18%, the ignite adds under 3%, the pulses about 1%. With no price the build gains +2%.
It is an Inquisitor and Templar keystone and a poor pick for an Elementalist (BUILDS.md). It would need a pulse of about 120% a second, or a pulse that reads the whole cast: open.
The Inquisitor and Templar default builds hold Sigil of Cinders already (the path to their class nodes crosses node 106).

**Hollow Vessel** (96). Cause: the cut of the health is taken before the tree's vitality percent, so a build with 30% to 45% tree health lost that share (an Elementalist at level 500 counted 3,217 of 4,589).
Rule, for a holder without Aether Edge: the health given up counts the full health, the tree's percent included (`ChaosPassiveMaxPercent`), and 110% of it comes back as shield (`aloneFromHealth`).
A holder with Aether Edge, the Hollow Palm, takes the old formula in the same function (`hollowShield(..., aether = true)`): the items x1.5 + half the cut, a unit test pins 2,000 x 1.5 + 7,340 x 0.5. Price, said in the tooltip:
heals, potions and leech fill only the 100 health, and the shield only comes back by recharge. Pool (health + maximum shield) and seconds alive against the default build, mean of 3 (before = the old formula):

| Class | Level | Monsters | Pool before / default | Pool after | Change | Seconds alive before (change) | after (change) |
|---|---|---|---|---|---|---|---|
| Elementalist | 500 | 2 | 3098 / 5549 | 6495 | +17% | 6.6 s vs 9.7 s (-32%) | 11.8 s vs 9.9 s (+20%) |
| Shadowfist | 500 | 2 | 5210 / 11786 | 13390 | +15% | 12.9 s vs 26.5 s (-51%) | 31.5 s vs 22.7 s (+40%) |
| Inquisitor | 500 | 2 | 5506 / 11520 | 13069 | +14% | 14.8 s vs 30.2 s (-50%) | 28.5 s vs 26.4 s (+8%) |
| Templar | 500 | 2 | 5804 / 11966 | 13730 | +16% | 25.8 s vs 53.8 s (-52%) | 66.2 s vs 49.8 s (+33%) |
| Sentinel | 500 | 2 | 5816 / 14128 | 16052 | +14% | 42.0 s vs 51.6 s (-20%) | 49.4 s vs 53.6 s (-8%) |
| Lich | 500 | 2 | 3680 / 5547 | 6480 | +17% | 7.1 s vs 12.3 s (-38%) | 11.6 s vs 9.8 s (+19%) |
| Monk | 500 | 2 | 5208 / 11741 | 13062 | +11% | 29.6 s vs 50.5 s (-44%) | 49.2 s vs 47.6 s (+3%) |
| Elementalist | 500 | 4 | 3098 / 5549 | 6495 | +17% | 2.8 s vs 4.8 s (-41%) | 5.6 s vs 4.9 s (+15%) |
| Shadowfist | 500 | 4 | 5210 / 11786 | 13390 | +14% | 5.9 s vs 12.4 s (-52%) | 15.2 s vs 11.6 s (+33%) |
| Inquisitor | 500 | 4 | 5506 / 11520 | 13069 | +15% | 6.2 s vs 12.3 s (-49%) | 13.5 s vs 11.6 s (+17%) |
| Templar | 500 | 4 | 5804 / 11966 | 13730 | +16% | 12.7 s vs 21.5 s (-40%) | 27.5 s vs 21.9 s (+26%) |
| Sentinel | 500 | 4 | 5816 / 14128 | 16052 | +14% | 8.4 s vs 21.2 s (-61%) | 22.5 s vs 19.7 s (+15%) |
| Lich | 500 | 4 | 3680 / 5547 | 6480 | +17% | 3.5 s vs 4.9 s (-29%) | 5.6 s vs 4.7 s (+21%) |
| Monk | 500 | 4 | 5208 / 11741 | 13062 | +11% | 10.9 s vs 22.0 s (-50%) | 25.9 s vs 23.7 s (+9%) |
| Elementalist | 1000 | 2 | 5413 / 10889 | 12655 | +16% | 5.0 s vs 8.5 s (-41%) | 13.5 s vs 9.9 s (+36%) |
| Shadowfist | 1000 | 2 | 9622 / 23421 | 26436 | +13% | 13.3 s vs 32.9 s (-60%) | 41.6 s vs 31.8 s (+31%) |
| Inquisitor | 1000 | 2 | 10220 / 24315 | 26913 | +12% | 8.9 s vs 23.6 s (-62%) | 38.4 s vs 21.5 s (+82%) |
| Templar | 1000 | 2 | 10819 / 25706 | 28480 | +11% | 18.5 s vs 35.8 s (-48%) | 36.4 s vs 37.5 s (-3%) |
| Sentinel | 1000 | 2 | 10827 / 28018 | 31506 | +12% | 22.2 s vs 48.1 s (-53%) | 37.6 s vs 51.6 s (-26%) |
| Lich | 1000 | 2 | 6592 / 10831 | 12514 | +16% | 5.4 s vs 12.8 s (-50%) | 10.7 s vs 8.7 s (+27%) |
| Monk | 1000 | 2 | 9622 / 23450 | 26468 | +13% | 17.4 s vs 39.9 s (-56%) | 45.2 s vs 32.1 s (+45%) |
| Elementalist | 1000 | 4 | 5413 / 10889 | 12655 | +16% | 4.6 s vs 6.4 s (-35%) | 5.4 s vs 4.8 s (+14%) |
| Shadowfist | 1000 | 4 | 9622 / 23421 | 26436 | +13% | 10.6 s vs 18.5 s (-45%) | 17.5 s vs 16.0 s (+10%) |
| Inquisitor | 1000 | 4 | 10220 / 24315 | 26913 | +12% | 7.5 s vs 12.2 s (-41%) | 11.2 s vs 11.6 s (-3%) |
| Templar | 1000 | 4 | 10819 / 25706 | 28480 | +11% | 11.9 s vs 20.3 s (-43%) | 20.8 s vs 18.0 s (+15%) |
| Sentinel | 1000 | 4 | 10827 / 28018 | 31506 | +12% | 10.5 s vs 24.2 s (-58%) | 20.7 s vs 21.3 s (-3%) |
| Lich | 1000 | 4 | 6592 / 10831 | 12514 | +16% | 4.6 s vs 6.2 s (-33%) | 5.7 s vs 4.4 s (+31%) |
| Monk | 1000 | 4 | 9622 / 23450 | 26468 | +13% | 10.1 s vs 19.8 s (-51%) | 19.1 s vs 17.5 s (+9%) |

The pool is the number the rule moves (+11% to +17%); seconds alive follow it with large spread (the first sample of a level 1000 row runs long for both builds) and lose where a class heals or regenerates a lot
(Sentinel, Inquisitor at level 1000, four monsters), which is the price. The Lich was the risk: its build has no vitality nodes, so the old formula was nearly right for it; it lands at +16%.

**Hollow Palm, unchanged** (Shadowfist, Aether Edge and Hollow Vessel, Aetherbound Plate; measured without the Diadem): shield pool 4,371 (level 500) and 8,063 (level 1000), before and after the first O452 pass, read from the same setup line.
Damage per second, mean of 3, before -> after (default Shadowfist in brackets): level 500 one target 2,036 -> 1,983 (1,570 / 1,698), five dummies 3,784 -> 3,563, pack 1,924 -> 1,913; level 1000 one target 5,437 -> 5,669 (4,737 / 4,615),
five dummies 9,938 -> 9,885, pack 5,191 -> 5,039; all inside the spread. The formula is unchanged by computation (`aetherAmount(shield, plate, true)` 6% / 10%, `hollowShield(..., true)` 0.5 and 0.5; tests pin both).

**Doc check.** `docs/BUILDS.md` said the Hollow Vessel pool is "20-40% smaller"; measured -32% to -62%. A first reading in this section said the Hollowglass Diadem cannot be worn by the Monk line: wrong. A stock copy is refused,
a unique copy is worn (checked: a Shadowfist wears it once it is marked unique), so the Hollow Palm row naming the Plate and the Diadem stands.

### Keystone combinations measured (O460, 2026-11-10)

Measure and report. No balance number, config, spell or tree data was changed. The O460 audit computed, as a worst case with nothing measured in combination, that three keystones together often pass the owner's rule of 2026-11-09: a specialised build up to +40% over its class's default build in its specialty, with a visible price, at most 3 keystones. Six of the audit's top combinations were measured on the real local server. Test only, nothing of the rig is in the repo.

**Short answer.** No case is over +40% against the default build, at level 1000 or at level 500. At level 1000 the best is the Templar on a dying pack, +21% [+16..+25]. Three cases are under the default in most rows: the Beastmaster with Open Hand Creed loses 66% to 84%, the Berserker loses 10% to 30% on dummies, the Deadeye loses 3% to 17%. The audit's computed gains of +45% to +93% sustained are seen nowhere. The keystones alone, build B against build C, have no mean over +40% at level 1000; the largest are Ranger 6 sqm one target +39% [+25..+55] and Deadeye 6 sqm five targets +34% [+15..+53]. At level 500 the largest is the same Ranger row, +34% [+11..+57].

**Rig.** Local server, engine binary of 2026-11-09, data synced with `install_all.py` from the tree before the balance round (O470 to O475 are not in these numbers: the ratios between builds of one class are what was measured), client guard off for the run only. Characters made from level 8 by the rule of the O459 run: skills 119 / 140, magic level 19 / 40, Bone Lord 111 / 140, stat window 10 / 20 / 20, the gear plan of the 2026-11-06 DPS run, the same helper Auto setup rotation and support plan cast by a protocol bot. 21 characters of a level run in the same minute on separate sites, so every ratio is variant against baseline of the same sample. A sample is 60 s after a 15 s warm-up and the support plan, which puts wolves, golem, minions and Warden out. 4 samples a row at levels 1000 and 500, the hitters row of level 1000 has 5. The bracket is the lowest and highest ratio of the samples; the mean is the ratio of the mean damage per second. Health taken off the monsters, overkill not counted. Load read before every run; a run started only under 2.0 after waiting for 1.5; the machine ran other batteries and some runs finished under higher load, the load of each run is in the result file.

Builds, per case, on the same character, gear and skills:
- A: the first role of `passive_builds_config.lua` as the Auto build button applies it, all points of the level, 248 nodes at 1000 and 123 at 500.
- B: the keystones of the case on their cheapest path by shortest path where nodes that A holds count nothing, then A's order of nodes without any other keystone node, up to the same points. The keystone costs the last nodes of A.
- C: the nodes of B minus the keystone nodes. The three points stay unspent. The gain of the keystones alone is B against C.
- D, cases 1 to 3 only: C with empty hands. B against D is the gain of Open Hand Creed alone, with the same empty hands.
- Hands: B and D wear no weapon. A and C wear the plan's weapon. The Templar keeps its shield, the Bone Lord its book, the Beastmaster its quiver.

| Case | Class | Build id of A | Keystones of A | Keystones of B and C's path | Nodes only in B | Nodes only in A |
|---|---|---|---|---|---|---|
| 1 | Beastmaster | `beastmaster_pack_leader` | Stormstring, Pack Alpha | Open Hand Creed 109, Pack Alpha 624, Wolfbond 692 | 79, 109, 684, 685, 686, 690, 691, 692 | 82, 509, 513, 515, 525, 526, 527, 529 |
| 2 | Templar | `templar_zealot` | Dawnchain, Penitent's Wrath | Open Hand Creed 109, Reliquary Vow 253, Radiant Rebuke 621 | 45, 72, 79, 109, 253, 621 | 376, 416, 418, 420, 421, 624 |
| 3 | Bone Lord | `bonelord_bone_army` | Bone Colossus, Covenant of the Grave | Open Hand Creed 109, Bone Colossus 644, Covenant of the Grave 369 | 109 | 5 |
| 4 | Deadeye | `deadeye_marked_target` | Deadeye 624, Hunter's Focus 621, Longshot 561 | Barbed Quiver 542, Longshot 561, Hunter's Focus 621 | 536, 542 | 451, 624 |
| 5 | Berserker | `berserker_rage_engine` | Undying Rage 624, Cleaving Arc 621 | Executioner's Verdict 428, Rampage 466, Open Veins 682 | 425, 428, 462, 466, 681, 682 | 33, 40, 210, 214, 621, 624 |
| 6 | Ranger | `ranger_sharpshooter` | Deadeye 624, Longshot 561 | Longshot 561, Hobbling Shot 447 | 18 nodes: 352, 353, 363, 364, 366, 429 to 432, 435, 436, 437, 439, 441, 442, 443, 446, 447 | 18 nodes: 37, 84, 117, 119, 158, 162, 246, 300, 310, 312, 314, 316, 350, 404, 405, 407, 567, 624 |

The node lists of A, B and C, and the gear of each character, are in the session folder `SP/o460/builds/`. The default build of the Bone Lord already holds Bone Colossus and Covenant of the Grave, so B differs from A there by Open Hand Creed and one path node. The default builds of the Deadeye and the Ranger already hold Longshot.

**Conditions.** What could act, read from the tally of the combat log notes, from a probe on the hit factor of the keystones, and from the summons.
- Open Hand Creed: B and D wear no weapon. Every spell of the rotation still casts and hits with empty hands. The Beastmaster's spells read the bow: they land for hundreds a cast without it, the rotation of the Templar and the Bone Lord keeps its numbers. The fist attack acted, about 45 notes a minute.
- Pack Alpha, Wolfbond: 2 War Wolves out all run. They have no combat log label, so their gain is not seen apart from the class number.
- Bone Colossus, Covenant of the Grave: Bone Golem and 3 risen minions out, 4 to 7 summons on average.
- Reliquary Vow: the Warden is out and acted. Its party bonus needs a party and there is none here.
- Radiant Rebuke: needs hits on the character. In the hitters rig it blocked 5 times a minute against one hitter and 75 against five. Dummies never hit, so it does nothing there.
- Longshot: acted at both distances. 2 sqm measured at exactly 2.0, the x0.85 price. 7 sqm could not be built: at 7 tiles no bow or crossbow hit lands, the server says "Creature is not reachable" and the probe counts zero distance hits. The reach is 6. The far rows are at 6 sqm, Longshot +24%, not the +30% cap.
- Hobbling Shot: 20% to 25% of the distance hits were on a hobbled target. Barbed Quiver: acted on every hit, about 70 notes a minute. Hunter's Focus: acted, about 35 notes a minute, the dummy lives.
- Rampage: only in the dying pack, 5 stacks on average, hit factor 1.23. On a dummy nothing dies and it has no stack. Executioner's Verdict: the price acted on hits above 60% health in every mode; its kill gain only shows in the pack. Open Veins: acted, 52 notes a minute on a dummy.
- Hitters rig: one or five test monsters of 100,000,000 health, a fixed hit of 1,112 physical and 662 fire every 2 s at level 1000, 532 and 188 at level 500, the character healed to full every 200 ms. Dying pack: five monsters of 16,600 health, a dead one put back at once. Dummies: 2,000,000,000 health, one tile away for melee, 2 sqm for the bows, 6 sqm far; five targets are the main dummy and four beside it.

**Table, level 1000.** Mean [min-max] damage per second of k samples, then ratios of the means with the lowest and highest ratio of the samples. Bows at 2 sqm or 6 sqm as named. Targets 5: the main dummy and four beside it.

| Case | Class | Condition | Targets | k | A mean [min-max] | B | C | D (no hands, no keystones) | B vs A | B vs C | B vs D |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| 1 | Beastmaster | dummy, adjacent | 1 | 4 | 6447 [6086-6768] | 2217 [2139-2296] | 6341 [6213-6479] | 1018 [957-1070] | -66% [-68..-63] | -65% [-66..-64] | +118% [+100..+129] |
| 1 | Beastmaster | dummy, adjacent | 5 | 4 | 19561 [18982-20943] | 3109 [2913-3249] | 17715 [16795-18847] | 1781 [1583-1969] | -84% [-85..-83] | -82% [-84..-81] | +75% [+59..+105] |
| 1 | Beastmaster | dying pack | 5 | 4 | 9702 [8900-10247] | 2632 [2505-2751] | 8324 [7546-9301] | 1567 [1410-1721] | -73% [-76..-69] | -68% [-73..-64] | +68% [+56..+80] |
| 2 | Templar | dummy, adjacent | 1 | 4 | 6379 [6262-6714] | 6217 [6032-6380] | 6782 [6594-7248] | 2105 [2044-2210] | -3% [-5..+1] | -8% [-12..-3] | +195% [+189..+211] |
| 2 | Templar | dummy, adjacent | 5 | 4 | 17258 [17172-17392] | 18490 [18135-18980] | 15973 [15002-16423] | 6404 [6118-6566] | +7% [+5..+11] | +16% [+13..+21] | +189% [+183..+196] |
| 2 | Templar | dying pack | 5 | 4 | 12732 [12250-13243] | 15422 [14802-15835] | 12085 [11878-12322] | 5634 [5446-5941] | +21% [+16..+25] | +28% [+25..+31] | +174% [+158..+191] |
| 2 | Templar | hitters on the character | 1 | 4 | 6526 [6160-6929] | 5981 [5802-6180] | 6530 [6118-6813] | 2071 [2014-2157] | -8% [-16..+0] | -8% [-10..-5] | +189% [+176..+200] |
| 2 | Templar | hitters on the character | 5 | 5 | 17072 [16120-17474] | 18733 [18510-19002] | 15344 [15137-15767] | 6094 [5962-6224] | +10% [+6..+16] | +22% [+21..+24] | +207% [+200..+217] |
| 3 | Bone Lord | dummy, adjacent | 1 | 4 | 6480 [6300-6660] | 7055 [6878-7238] | 5592 [5514-5658] | 5019 [4948-5065] | +9% [+3..+13] | +26% [+24..+29] | +41% [+37..+43] |
| 3 | Bone Lord | dummy, adjacent | 5 | 4 | 11655 [11424-11792] | 12812 [11972-13651] | 11378 [10729-11723] | 10268 [9784-10648] | +10% [+2..+19] | +13% [+10..+16] | +25% [+21..+35] |
| 3 | Bone Lord | dying pack | 5 | 4 | 10862 [10045-11795] | 10137 [9222-11669] | 10313 [9473-11139] | 9510 [9226-9795] | -7% [-22..+4] | -2% [-17..+23] | +7% [-4..+23] |
| 4 | Deadeye | dummy, 2 sqm | 1 | 4 | 12675 [11222-13548] | 10590 [9953-11685] | 11183 [9165-12752] | - | -16% [-24..-7] | -5% [-10..+9] | - |
| 4 | Deadeye | dummy, 2 sqm | 5 | 4 | 12281 [11157-13570] | 11932 [11614-12315] | 12697 [12457-13020] | - | -3% [-14..+10] | -6% [-11..-4] | - |
| 4 | Deadeye | dummy, 6 sqm | 1 | 4 | 15480 [14054-16862] | 13921 [11226-15450] | 10717 [8952-11531] | - | -10% [-33..+4] | +30% [-3..+73] | - |
| 4 | Deadeye | dummy, 6 sqm | 5 | 4 | 16003 [13503-18146] | 13289 [12226-14335] | 9890 [8863-10628] | - | -17% [-26..+6] | +34% [+15..+53] | - |
| 4 | Deadeye | dying pack | 5 | 4 | 5983 [5203-6486] | 5407 [4678-5920] | 6488 [6046-7313] | - | -10% [-22..+14] | -17% [-27..-2] | - |
| 5 | Berserker | dummy, adjacent | 1 | 4 | 6302 [6016-6811] | 5671 [5505-6035] | 6004 [5898-6145] | - | -10% [-11..-7] | -6% [-9..+1] | - |
| 5 | Berserker | dummy, adjacent | 5 | 4 | 18002 [17608-18808] | 12524 [12151-12792] | 13904 [13463-14267] | - | -30% [-33..-27] | -10% [-12..-5] | - |
| 5 | Berserker | dying pack | 5 | 4 | 11814 [11004-12434] | 12140 [11488-13313] | 9948 [9491-10209] | - | +3% [-3..+13] | +22% [+14..+30] | - |
| 6 | Ranger | dummy, 2 sqm | 1 | 4 | 7570 [6950-8996] | 7839 [7088-8817] | 6704 [5591-7729] | - | +4% [-2..+12] | +17% [-1..+58] | - |
| 6 | Ranger | dummy, 2 sqm | 5 | 4 | 12062 [11421-13010] | 11663 [10256-12629] | 11605 [10745-12702] | - | -3% [-13..+9] | +0% [-19..+16] | - |
| 6 | Ranger | dummy, 6 sqm | 1 | 4 | 11072 [9246-12698] | 10055 [9403-11103] | 7240 [7095-7524] | - | -9% [-23..+2] | +39% [+25..+55] | - |
| 6 | Ranger | dummy, 6 sqm | 5 | 4 | 13783 [10962-16710] | 13052 [12256-13791] | 10025 [9339-11016] | - | -5% [-17..+19] | +30% [+25..+40] | - |
| 6 | Ranger | dying pack | 5 | 4 | 7124 [6652-7986] | 6816 [6528-7198] | 6330 [5418-7000] | - | -4% [-18..+4] | +8% [-7..+21] | - |


**Against the audit.** The audit computed each combination against the same class with none of its keystones, from single-keystone figures, as a product on the damage the keystones act on. Computed figures next to the measured ones, level 1000. Cells are the near dummy with one target, the near dummy with five targets, and the dying pack of five, build B against the default build A and against its own path C:

| Case | Combination | Audit sustained peak, bound peak, class total bound | B against A | B against C |
|---|---|---|---|---|
| 1 | Beastmaster, Open Hand Creed + Pack Alpha + Wolfbond | +93%, +96%, +64% | -66% / -84% / -73% | -65% / -82% / -68% |
| 2 | Templar, Open Hand Creed + Reliquary Vow + Radiant Rebuke | +89%, +87%, +86% | -3% / +7% / +21% | -8% / +16% / +28% |
| 3 | Bone Lord, Open Hand Creed + Bone Colossus + Covenant of the Grave | +83%, +138%, +104% | +9% / +10% / -7% | +26% / +13% / -2% |
| 4 | Deadeye, Barbed Quiver + Longshot + Hunter's Focus | +83%, +125%, +26% | -16% / -3% / -10% | -5% / -6% / -17% |
| 5 | Berserker, Executioner's Verdict + Rampage + Open Veins | +67%, +101%, +50% | -10% / -30% / +3% | -6% / -10% / +22% |
| 6 | Ranger, Longshot + Hobbling Shot | +45%, +56%, +10% | +4% / -3% / -4% | +17% / +0% / +8% |

The far rows at 6 sqm and the hitters rows are in the full table. Reading of the differences, from the tally and the probes above:
- Open Hand Creed. The audit gave it a fist stream of x1.36 that replaces the weapon stream. That holds for a class whose damage is its melee hit. The Beastmaster's damage is the bow's and its spells read the bow: with empty hands it keeps about a third of its damage. Open Hand Creed alone, B against D, is +118% / +75% / +68% on the Beastmaster, so the keystone works; it lifts a character that gave up its main source and cannot lift it above the default. The Templar and the Bone Lord keep their spells: B against A is -8% to +21% for the Templar and -7% to +10% for the Bone Lord, and B against D is +144% to +208% for the Templar.
- Baseline. The audit's baseline held none of these keystones. The default builds already hold Pack Alpha, Bone Colossus with Covenant of the Grave, and Longshot with Hunter's Focus, so a part of the audit's gain is in A already. At 2 sqm Longshot is a x0.85 price: the Deadeye and the Ranger lose against C there, which has no Longshot, and gain only at 6 sqm.
- Deadeye. Barbed Quiver with Longshot and Hunter's Focus against its path: +30% [-3..+73] on one target and +34% [+15..+53] on five at 6 sqm, -5% and -6% at 2 sqm, -17% in the pack. Against A, which holds the same Longshot and Hunter's Focus and the Deadeye keystone, it is -3% to -17%: Barbed Quiver replaces the Deadeye keystone and pays a x0.90 hit.
- Ranger. Hobbling Shot hobbled 20% to 25% of the distance hits; its price x0.92 acts on all the others. Longshot and Hobbling Shot against the path: +39% [+25..+55] at 6 sqm on one target, +30% on five, +17% [-1..+58] at 2 sqm. Against A, which already holds Longshot, it is -9% to +4%.
- Templar. Reliquary Vow with Radiant Rebuke and Open Hand Creed against the path: +16% to +28% in groups, -8% on one target. The Warden acted and Radiant Rebuke blocked, 75 times a minute against five hitters; against A, which holds Dawnchain and Penitent's Wrath, the net is +7% to +21% in groups and -3% to -8% on one target.
- Berserker. Rampage reaches 5 stacks and a hit factor of 1.23 only in the pack, and only after kills. In the pack the three keystones gain +22% [+14..+30] against the path and +3% [-3..+13] against A; on dummies they are a price, -6% and -10% against the path, and -10% and -30% against A, which holds Cleaving Arc.
- Reading of the audit's own figures, not measured: bleeds, slams and procs scale with slow hits; Barbed Quiver and Open Veins give most at a hit every 4 s or slower, the Auto setup rotation hits faster. The audit added independent sources, the Warden and the nova, at estimates; measured they are small against the class's own damage. The audit's peak is on the acted-on stream; a class's damage is spells, auto attack and minions together, so the total moves less.

**Not measured, or not as asked.**
- 7 sqm: the bows do not reach it. Level 100. Radiant Rebuke on a character under party buffs, and Reliquary Vow's party bonus. The wolves, the golem and the minions apart from the class total: they carry no combat log label. Auto setup as a player has it in the client: a protocol bot casts, as in O459. Gems, runes, orbs, uniques, potions, resistances and monster levels, as before. Other builds of the same classes: another build of one class moves damage by -44% to +83% in O459, so these rows are for the build ids above only.
- The first pass was thrown away. A test wrapper of the hit factor stopped the factors of Longshot, Barbed Quiver, Hobbling Shot, Rampage, Executioner's Verdict and Open Hand's fist hit from acting; the tally had no note for them. Its level 500 pass went with it. Every row here is from the second pass.
- The Templar's heal spell heals a hitter now and then. One sample of the one-hitter row at level 1000 had a negative reading and was dropped for all builds of that row; an extra sample was run, so that row has 4 samples and the five-hitter row 5.

**Smallest number change to bring a case back to +40%.** None is needed. By this measurement no case is over +40% against the default build, at level 1000 or 500, and no bracket reaches it except single samples. Proposal only, nothing applied, for a reading of the rule against build C, the keystones alone: the largest means are Ranger 6 sqm one target +39% at level 1000 and +34% at level 500, and Deadeye 6 sqm five targets +34% and +26%. Both are Longshot at 6 sqm with a second bow keystone. Longshot `perSqm` .06 to .05 would lower the bow hit at 6 sqm from x1.24 to x1.20, by arithmetic and not measured; `cap` does not act at 6 sqm.


**Level 500.** The same six cases, the same builds by id with 123 nodes, 4 samples a row, no hitters row of the Templar apart from the table. No case is over +40% against the default build: the best means are the Berserker pack +12% [+7..+20], the Bone Lord pack +8% [-4..+29] and the Deadeye pack +4% [-11..+33]. The Beastmaster loses 38% to 75%, the Templar 14% to 19% outside the pack, the Berserker 29% on five dummies. The keystones alone, B against C, are largest for the Ranger at 6 sqm on one target, +34% [+11..+57], and the Deadeye at 6 sqm, +29% [+2..+69] and +26% [+5..+50]; the Berserker pack +34% [+30..+38].

| Case | Class | Condition | Targets | k | A mean [min-max] | B | C | D (no hands, no keystones) | B vs A | B vs C | B vs D |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| 1 | Beastmaster | dummy, adjacent | 1 | 4 | 1890 [1797-1970] | 1168 [1063-1208] | 1997 [1921-2069] | 602 [595-608] | -38% [-46..-33] | -41% [-48..-37] | +94% [+76..+103] |
| 1 | Beastmaster | dummy, adjacent | 5 | 4 | 6932 [6502-7471] | 1751 [1660-1894] | 6607 [5716-7120] | 1053 [976-1107] | -75% [-78..-73] | -73% [-77..-67] | +66% [+50..+78] |
| 1 | Beastmaster | dying pack | 5 | 4 | 3606 [3346-3756] | 1405 [1354-1486] | 3108 [2975-3312] | 870 [822-926] | -61% [-64..-59] | -55% [-57..-50] | +61% [+47..+73] |
| 2 | Templar | dummy, adjacent | 1 | 4 | 3790 [3580-4009] | 3270 [3215-3317] | 3814 [3616-3981] | 1166 [1134-1193] | -14% [-19..-7] | -14% [-18..-8] | +181% [+170..+191] |
| 2 | Templar | dummy, adjacent | 5 | 4 | 10476 [10017-11069] | 8717 [8466-8963] | 9674 [9268-10059] | 3072 [2953-3266] | -17% [-19..-13] | -10% [-14..-6] | +184% [+174..+192] |
| 2 | Templar | dying pack | 5 | 4 | 6586 [6210-6952] | 6610 [6324-6836] | 6217 [6166-6276] | 2624 [2450-2779] | +0% [-5..+5] | +6% [+2..+10] | +152% [+143..+179] |
| 2 | Templar | hitters on the character | 1 | 4 | 3796 [3737-3905] | 3270 [3158-3389] | 3790 [3708-3871] | 1152 [1122-1203] | -14% [-16..-10] | -14% [-18..-11] | +184% [+163..+202] |
| 2 | Templar | hitters on the character | 5 | 4 | 11074 [10938-11304] | 8979 [8544-9543] | 9167 [8224-9670] | 3115 [3063-3207] | -19% [-22..-14] | -2% [-8..+16] | +188% [+179..+198] |
| 3 | Bone Lord | dummy, adjacent | 1 | 4 | 3118 [3063-3208] | 2960 [2897-3014] | 2787 [2731-2816] | 2165 [2118-2212] | -5% [-7..-2] | +6% [+5..+8] | +37% [+35..+40] |
| 3 | Bone Lord | dummy, adjacent | 5 | 4 | 5639 [5311-6328] | 5426 [5166-5779] | 5525 [5439-5573] | 4711 [4569-4784] | -4% [-15..+9] | -2% [-7..+6] | +15% [+12..+21] |
| 3 | Bone Lord | dying pack | 5 | 4 | 3917 [3590-4721] | 4229 [3606-4623] | 3827 [3646-4005] | 3701 [3362-4116] | +8% [-4..+29] | +11% [-2..+16] | +14% [+1..+27] |
| 4 | Deadeye | dummy, 2 sqm | 1 | 4 | 4363 [3769-4901] | 4162 [3809-4322] | 4235 [3998-4446] | - | -5% [-14..+13] | -2% [-12..+8] | - |
| 4 | Deadeye | dummy, 2 sqm | 5 | 4 | 7601 [7098-7915] | 6969 [6081-8110] | 6922 [6163-7444] | - | -8% [-23..+14] | +1% [-9..+11] | - |
| 4 | Deadeye | dummy, 6 sqm | 1 | 4 | 5557 [4611-6091] | 5359 [4648-6153] | 4160 [3643-4576] | - | -4% [-23..+27] | +29% [+2..+69] | - |
| 4 | Deadeye | dummy, 6 sqm | 5 | 4 | 8548 [7828-9976] | 7670 [7189-8311] | 6091 [5554-6851] | - | -10% [-17..-0] | +26% [+5..+50] | - |
| 4 | Deadeye | dying pack | 5 | 4 | 2583 [2025-3250] | 2684 [2390-2891] | 3010 [2715-3375] | - | +4% [-11..+33] | -11% [-20..+2] | - |
| 5 | Berserker | dummy, adjacent | 1 | 4 | 3264 [3069-3480] | 2842 [2709-2968] | 3133 [3001-3231] | - | -13% [-15..-10] | -9% [-14..-6] | - |
| 5 | Berserker | dummy, adjacent | 5 | 4 | 9993 [9788-10141] | 7045 [6920-7235] | 8099 [7818-8310] | - | -29% [-31..-27] | -13% [-15..-11] | - |
| 5 | Berserker | dying pack | 5 | 4 | 5393 [5081-5792] | 6017 [5735-6200] | 4501 [4152-4784] | - | +12% [+7..+20] | +34% [+30..+38] | - |
| 6 | Ranger | dummy, 2 sqm | 1 | 4 | 4233 [3544-5182] | 3473 [3163-3722] | 3974 [3419-4352] | - | -18% [-32..-7] | -13% [-27..+9] | - |
| 6 | Ranger | dummy, 2 sqm | 5 | 4 | 9224 [8694-10096] | 7168 [6621-7484] | 8668 [7704-9715] | - | -22% [-27..-18] | -17% [-23..-9] | - |
| 6 | Ranger | dummy, 6 sqm | 1 | 4 | 6153 [5438-6813] | 4579 [4099-4980] | 3418 [2990-4011] | - | -26% [-31..-19] | +34% [+11..+57] | - |
| 6 | Ranger | dummy, 6 sqm | 5 | 4 | 10471 [9705-11134] | 8771 [6900-9952] | 7778 [7168-8192] | - | -16% [-38..+3] | +13% [-14..+39] | - |
| 6 | Ranger | dying pack | 5 | 4 | 3334 [3206-3554] | 3447 [3105-4246] | 3761 [3304-4132] | - | +3% [-7..+19] | -8% [-22..+6] | - |

### Infinite arrows (bows and crossbows without ammunition, 2026-10-11)

Bows and crossbows fire without ammunition (server/README.md "Infinite arrows and quivers"). The install tool gives each
launcher the attack and hit chance of the ammunition of its level band (`data/lib/chaos_archery_config.lua` `bands`), so the
engine's sum (launcher attack + ammunition attack, ammunition hit chance + launcher hit bonus) is the same number as before.
Measured with the engine's formula (weapons.cpp: max = level / 5 + (skill / 4 + 1) x attack / 3 x 1.03, min = level / 5,
average = (min + max) / 2 x hit chance; the two-handed factor and armour apply alike before and after), a character of each
level band with the launcher of its band and the best ammunition an NPC sold for its own level
(`ARCHERY_REPORT=1 luajit tests/archery_test.lua` prints it; the test holds every row within 20% and the matching rows
equal):

| Level | Distance | Launcher (band level) | Ammunition before | Average hit before | Average hit after | Change |
|---|---|---|---|---|---|---|
| 8 | 30 | bow (0) | arrow 25 | 34.6 | 40.9 | +18.3% |
| 15 | 40 | bow (0) | arrow 25 | 45.5 | 53.9 | +18.5% |
| 25 | 50 | bow (0) | arrow 28 | 66.5 | 67.0 | +0.7% |
| 35 | 58 | bow (0) | arrow 33 | 89.3 | 78.1 | -12.5% |
| 45 | 62 | silkweaver bow (40) | arrow 38 | 113.0 | 113.0 | +0.0% |
| 65 | 70 | an old bow (60) | arrow 38 | 133.5 | 133.5 | +0.0% |
| 150 | 88 | umbral bow (150) | arrow 65 | 302.5 | 302.5 | +0.0% |
| 300 | 102 | talon bow (300) | arrow 65 | 387.5 | 387.5 | +0.0% |
| 600 | 115 | sanguine bow (600) | arrow 65 | 498.0 | 498.0 | +0.0% |
| 1000 | 125 | seraphic bleeder (1000) | arrow 65 | 593.0 | 593.0 | +0.0% |
| 8 | 30 | crossbow (0) | bolt 30 | 39.6 | 41.8 | +5.5% |
| 20 | 45 | crossbow (0) | bolt 30 | 58.3 | 62.2 | +6.7% |
| 35 | 58 | crossbow (0) | bolt 33 | 82.7 | 80.0 | -3.2% |
| 42 | 60 | crossbow (0) | bolt 36 | 95.7 | 84.0 | -12.2% |
| 50 | 62 | modified crossbow (45) | bolt 36 | 100.8 | 100.8 | +0.0% |
| 95 | 80 | crystal crossbow (90) | bolt 66 | 252.5 | 252.5 | +0.0% |
| 400 | 108 | soulpiercer (400) | bolt 66 | 422.9 | 422.9 | +0.0% |
| 1000 | 125 | seraphic piercer (1000) | bolt 66 | 587.8 | 587.8 | +0.0% |

- From level 40 (bows) and 45 (crossbows) a launcher of its band deals exactly what it did with that band's ammunition.
- The level 0 bow and crossbow are the only launchers below that. They carry the average of what levels 1-39 fired: arrows
  +29 (arrow 25 to level 19, sniper 28 to 29, tarsal 33 to 39), bolts +32 (bolt 30, piercing 33, vortex 36). Levels 1-19
  hit 18% harder, 20-29 the same, 30-39 12% softer until the level 40 bows; crossbows +6% to -12%.
- A launcher below the character's band loses what better ammunition gave (a level 300 character with a level 60 bow had
  crystalline arrows, 65, and gets the onyx band, 38). That is the weapon's level now, like every other weapon.
- The class tables above were measured with a royal crossbow and infernal bolts (72): its band is the prismatic bolt (66), so
  that setup is 6.6% softer at level 300 / distance 110 and 5.5% at 1000 / 140. Infernal bolts were not on sale at a real
  price (300,000 gold each), so the band follows the prismatic bolt. The bow rows (crystalline arrows) are unchanged.
- In game (level 650 Ranger, sanguine bow, attack 9 -> 74 with the band, empty ammunition slot, distance 114, a troll): 42
  hits, average 423 after the troll's armour, highest 686. A Legendary Haloed Quiver (distance +3, attack speed +4%, 19% ice)
  then gave 722 physical and 137 ice per hit (after the two-handed factor).
- The quiver modifiers are new damage on top (critical strike +50%, extra projectile 60%, elemental shares, distance
  fighting, attack speed), capped like every item modifier; a quiver works only while a bow or crossbow is held.
- Quiver in the off-hand (2026-10-11, engine src-patch 0023): bows and crossbows stay two-handed, so the two-handed
  factor of "Weapon styles", the keystones and the kits are unchanged and the table above stands. No number changed.

### Badge slot (replaces the second ring, 2026-10-21; computed, not measured in game)

*Since O461 (2026-11-10) the numbers of the gear modifiers named here are those of version 1; see "Equipment modifiers
version 2 (O461)" below for the table of today. The badge rolls the worn Attack Speed (T8 15-16), the two critical modifiers
and the leech modifiers of the Lua list; the stock badge attributes in the table below are unchanged.*

The badge slot (server/README.md "Badge slot") took the second ring slot's place: one ring and one badge. What a
character loses: the second ring's rolls and its stock ring (a second skill ring +4, a second time ring +60 speed). What
it gains: the badge's base stats, plus its own rarity rolls. A badge is gear of kind "other": it rolls the engine
modifier types (absorb, skill, critical, leech; T8 absorb 10-14, leech 7-10, critical 8-10, as a ring) and the Chaos
modifiers open to every kind, not the jewel-only ones. Those reach their cap at tier 8 with one ring anyway
(`tests/archery_test.lua`, the jewel budget), so at tier 8 no ceiling falls.

The strongest badge of each line (base items.xml; critical and leech chances at two thirds, `patch_base_events.py`):

| Badge | Armour | Absorb | Other |
|---|---|---|---|
| Blazing Exiled Spirit | 5 | death 8% | magic level +4, mana +150, mana leech 5% chance / 5% |
| Blazing Fury | 5 | energy 8% | sword, axe, club +4, health +150, life leech 5% / 5% |
| Eternal Moon | 5 | - | mining, woodcutting, herbalist, crafting +5 (engine skills; our professions do not read them); a container of 10 |
| Eternal Night Seeker | 5 | every element, life and mana drain 4% | health and mana +300, critical 10% chance / 15% |
| Blazing Earthshade | 5 | fire, energy, ice, holy 12% | - |
| Eternal Reborn | 5 | physical 18% | health and mana +300 |
| Blazing Chaosfiend | 5 | - | health +2800, mana +400 |
| Blazing Veins | 5 | fire 10% | distance +4, life leech 5% / 5% |
| Eternal Daybreak | 5 | - | life and mana leech 10% chance / 10%, critical 7% / 8% |

Against a second ring: the strongest absorb (Reborn, 18% physical) is below the might ring's 20% physical and magic
(one at a time). The Daybreak's leech and critical match one T8 roll of each. The Chaosfiend's 2800 health is the
largest single number; it weighs most at low level. Absorbs from the badge count
toward the 75 percent ceiling per type (src-patch 0049, `Player::blockHit` loops slots 1-13); leech and critical add to
the engine sums like any item. The base allows one badge (its storage 249578; one slot anyway). Decision: no change to
the base numbers; a badge is about one ring's rolls plus a tier's base stats, and the line choice is a build choice.

### Second ring (the ammunition slot as a second ring slot, 2026-10-11)

*Version 1 numbers (until O461, 2026-11-10): the table below is history. The caps it names are gone for most rows; see
"Equipment modifiers version 2 (O461)" below.*

Every character may wear two rings (server/README.md "Second ring slot"). The Chaos modifiers a ring may roll are summed
under the catalogue's caps. Ceiling of each such modifier from the slots that may roll it (tier 8 and tier 5 maximum per
item, every source rolling it; `tests/archery_test.lua` checks that the tier 8 ceiling needs no second ring):

| Modifier | Cap | T8 per item | T8 ceiling, one ring -> two | T5 per item | T5 ceiling, one ring -> two |
|---|---|---|---|---|---|
| Damage to Elites and Bosses | 30 | 16 | 30 -> 30 | 10 | 30 -> 30 |
| Physical / Elemental Penetration | 25 | 13 | 25 -> 25 | 7 | 21 -> 25 |
| Damage over Time | 60 | 28 | 60 -> 60 | 15 | 60 -> 60 |
| Health on Hit / Mana on Hit | 120 / 80 | 35 / 22 | 120 / 80 -> same | 13 / 8 | 65 / 40 -> 78 / 48 |
| Life / Mana on Kill | 300 / 200 | 150 / 100 | 300 / 200 -> same | 60 / 40 | 240 / 160 -> 300 / 200 |
| Health Regeneration | 120 | 40 | 120 -> 120 | 15 | 90 -> 105 |
| Energy Shield (flat) | 1500 | 480 | 1500 -> 1500 | 195 | 975 -> 1170 |
| Cooldown / Mana Cost Reduction, Healing Done, Experience, Gold Find | caps | | at the cap -> same | | at the cap -> same |
| Item / Rarity Find, Treasure Goblin Chance | 25 / 40 / 100 | 12 / 20 / 60 | at the cap -> same | 6 / 10 / 33 | 18 / 30 / 99 -> 24 / 40 / 100 |

Decision: the same budget on both rings, no change. At tier 8 (the end game the class targets are set for) no ceiling
rises; in the middle game the second ring lets the penetrations reach their cap of 25 a little earlier (21 -> 25 if
every source rolls them, about +4% damage against a resistant monster) and adds sustain. Item sets count a piece once
however many copies are worn, so two copies of one set ring give nothing extra; two copies of a unique are allowed.

Stock ring attributes stack too (the engine adds abilities per slot): two skill rings give +8 instead of +4 (about +3.8%
more weapon damage at skill 100, the formula above), two time rings +120 speed (measured in game: 1217 -> 1277 -> 1337),
two might rings would absorb 40% physical and magic damage instead of 20%. Owner decision: one might ring at a time.
`Player::queryAdd` (src-patch 0023) refuses a second one in either ring slot ("You can only wear one might ring at a
time."), and a character who wore two keeps the one in slot 9 (the other goes to the backpack or the inbox at login;
server/README.md "Second ring slot"). So the might ring stays at 20% absorbed; every other stock ring still stacks.

### Equipment modifiers version 2 (O461, 2026-11-10; computed with the method of `budget.py`, not measured in game)

Owner 2026-11-10: the modifier numbers follow new ladders and roll rules as closely as the engine allows, "forget our tests and the
caps we put, also the DPS tests and the class objectives, I want to see how everything ends up, then we rethink". Stage 1 is
done: offence, sustain, speed, utility, the roll rules, quality, new modifiers (server/README.md "Equipment modifiers version
2"). Stage 2 (the defence rows and the combat order) is not. **No model, class, monster, spell or tree number changed and no
model limit was edited. None of the models reads gear modifiers** (`survival_model.py` says "Not in it: gear modifiers and
gems"; `class_dps_model.py` measures the base set), so every `--check` stays green while real power moves. The table below
is the only place that shows how far.

**Method** (the same as the research that preceded O461; every constant is READ from the repository, COMPUTED from a model or
ASSUMED). Baseline: a median class at level 1000 with its tree build and no modifier on gear (class DPS 6,017 on one target and
13,731 on five, median health 17,004, mana 14,369, heal 4,313 a second, the pack of hunt 993). Best sets by greedy search over
the nine slots (weapon, shield, helmet, armor, legs, boots, amulet, ring, badge), three objectives (damage, toughness,
balanced), a class that fights with its auto attack (sword, 0.40 of its damage on one target) and one that casts (0.13).
"Today" is version 1 with its caps and the quality multiplier; "v2" is the table of the end of stage 1 with the stage 2 rows
as they were (their caps stay). Quality does nothing to modifiers in v2 and raises the base bonus (the attack, defence
and armour it adds; not counted here). Assumed: the Weapon Damage share of a hit (the weapon term of the hit formula
`level/5 + (skill/4+1)(attack/3)1.03` rises by the percent), a spell class's tree increment of 40 raw (Spell Damage goes through
the soft cap 150 / 60), the tree's points for the three attributes (76, 67, 54: the mean of the Recommended builds),
leech held at 20% of the maximum health a second. Not counted: the 12 legendary powers, gems, sets, charms, uniques, Paragon.

**Result** (damage is a multiplier on the baseline; effective health = health / damage taken in the hunt 993 pack):

| Set | 1 target | 5 targets | Boss | Effective health | Extra heal/s | Attack interval (ms) |
|---|---|---|---|---|---|---|
| Divine 6, T8 top, best damage, auto class | x6.5 -> x4.9 | x5.0 -> x3.6 | x8.5 -> x7.0 | x1.6 -> x1.6 | 789 -> 0 | 917 -> 683 |
| Divine 6, T8 top, best damage, spell class | x5.5 -> x4.5 | x5.8 -> x4.8 | x7.1 -> x6.4 | x1.6 -> x1.6 | 640 -> 0 | 917 -> 683 |
| Divine 6, T8 top, best toughness, auto class | x3.9 -> x1.1 | x3.1 -> x1.1 | x3.5 -> x1.1 | x5.7 -> x7.0 | 3223 -> 0 | 1112 -> 1242 |
| Divine 6, T8 top, balanced, auto class | x5.6 -> x4.2 | x4.3 -> x3.3 | x7.2 -> x6.1 | x4.9 -> x4.9 | 27761 -> 2091 | 930 -> 683 |
| Divine 6, T8 top, balanced, spell class | x4.8 -> x4.1 | x5.1 -> x4.6 | x6.1 -> x5.9 | x4.8 -> x4.9 | 29616 -> 2506 | 1242 -> 1242 |
| Legendary 5, T8 top, best damage, auto class | x5.8 -> x4.9 | x4.5 -> x3.6 | x7.5 -> x7.0 | x1.6 -> x1.4 | 686 -> 0 | 917 -> 683 |
| Legendary 5, T8 top, best damage, spell class | x5.0 -> x4.5 | x5.3 -> x4.8 | x6.5 -> x6.4 | x1.6 -> x1.6 | 567 -> 0 | 917 -> 683 |
| Legendary 5, T8 top, best toughness, auto class | x2.8 -> x1.1 | x2.4 -> x1.1 | x2.8 -> x1.1 | x5.3 -> x6.1 | 1939 -> 0 | 1138 -> 1242 |
| Legendary 5, T8 top, balanced, auto class | x4.1 -> x3.6 | x3.5 -> x2.9 | x5.2 -> x5.2 | x4.0 -> x4.3 | 13483 -> 2091 | 1242 -> 683 |
| Legendary 5, T8 top, balanced, spell class | x4.0 -> x3.8 | x4.3 -> x4.2 | x5.0 -> x5.5 | x3.8 -> x4.1 | 13077 -> 2426 | 1242 -> 1242 |
| Realistic Rare 4, T5-T6 mean, best damage, auto class | x2.5 -> x3.4 | x2.4 -> x2.8 | x3.2 -> x4.5 | x1.2 -> x1.1 | 211 -> 0 | 995 -> 826 |
| Realistic Rare 4, T5-T6 mean, best damage, spell class | x2.4 -> x3.1 | x2.6 -> x3.3 | x3.2 -> x4.0 | x1.2 -> x1.1 | 204 -> 0 | 995 -> 826 |
| Realistic Rare 4, T5-T6 mean, best toughness, auto class | x1.2 -> x1.0 | x1.2 -> x1.0 | x1.2 -> x1.0 | x2.5 -> x2.5 | 31 -> 0 | 1242 -> 1242 |
| Realistic Rare 4, T5-T6 mean, balanced, auto class | x1.8 -> x3.0 | x1.9 -> x2.5 | x2.3 -> x3.8 | x1.8 -> x1.8 | 2499 -> 684 | 1242 -> 826 |
| Realistic Rare 4, T5-T6 mean, balanced, spell class | x1.9 -> x2.9 | x2.1 -> x3.0 | x2.5 -> x3.7 | x1.7 -> x1.8 | 2759 -> 778 | 1242 -> 1242 |

How to read it:
- The best damage sets of the top gear fall (x6.5 -> x4.9 on one target, Divine, auto class; Legendary x5.8 -> x4.9). Most of
  it is the missing quality: version 1 multiplied every modifier by 1.3 (Divine, quality 30) or 1.2 (Legendary, quality 20),
  which is about the size of the fall. Critical Strike Damage per slot rose from 10 to 38, but only five slots carry it
  (the pair was on all nine) and the chance stays at 8 points a slot; attack speed rose (917 -> 683 ms); Execute 10, the
  ailment chances and the new attributes add. The best toughness set has no damage left (x1.1) and reaches x7.0
  effective health, mostly from Maximum Life (about +5,200) on top of the unchanged absorbs.
- The sustain of a balanced set falls from +27,800 to +2,100 health a second: the quadratic engine leech pair is gone and the
  Lua leech is held at 20% of the maximum a second.
- The realistic Rare set (four modifiers, T5-T6, no quality) moves up the most: balanced x1.8 -> x3.0 on one target, best damage
  x2.5 -> x3.4. The reason is the ladders: a T5 or T6 attack speed is 17-22 now (7-11 before), ailments 34-43 (11-18),
  Health Regeneration 153-313 (16-36). The distance between a normal hunt's gear and the best gear fell; a normal drop
  at level 1000 is T7 at most, a boss T8.

**Economy and utility maxima** (slots that can roll it x the T8 top; the module no longer holds a cap):

| Stat | Slots | Today (capped) | v2 |
|---|---|---|---|
| Experience | amulet, ring | +15 (cap) | +6 (jewels only, T8 3) |
| Rarity Find | helmet, amulet, ring, boots | +40 (cap) | +104 (4 x 26) |
| Gold Find, Item Find | none | +40, +25 | not rollable (sets, charms and uniques still add under the old caps; the tree's Item Find still counts under `itemFindMaxPercent` 300) |
| Movement Speed | boots | +12 | +35 (one slot; the engine's 2600 limit binds at about +57%) |
| Cooldown Reduction | helmet, amulet, ring, badge | 20 (cap) | 80 in the module; the supports cap 30 and the 1000 ms floor still hold |
| Attack speed | weapon, badge | 15 + 10 | 27 + 16 (tree 15: 58 of the engine's 76) |
| Critical Strike Chance (points) | weapon, quiver, amulet, ring, badge | pair: 8 slots x 7 | 5 x 8 = 40 (+ the tree's 11 on average) |
| Critical Strike Damage | the same five | 8 x 10 | 5 x 38 = 190 (+ the tree's 13 on average) |
| Ailment chances | weapon, badge | 30 (cap) each | 110 on two slots; the roll clamps at 100 |
| Life Leech | helmet, amulet, ring, badge + weapon | pair, quadratic | 4 x 1.2% + 4.5% = 9.3% of damage dealt, held at 20% of the maximum health a second |
| Maximum Life | armor, shield, helmet, legs, boots, amulet, ring | none | 7 x 748 = 5,236 (31% of the median level 1000 health; the owner's list expected about 35% to 40%: seven slots roll it, not nine; not retuned) |
| Maximum Mana | amulet, ring, helmet, armor | none | 4 x 747 = 2,988 (21% of the median mana) |
| Mana Regeneration | helmet, amulet, ring | none | 3 x 69 = +207% of the class's own regeneration |
| Strength, Dexterity, Intelligence | armor, helmet, legs, boots, amulet, ring, shield | none | 7 x 18 = 126 points of one stat on top of the tree's, through the tree's curve and soft cap |
| Spell Damage | wand or rod | none | +38% before the tree's soft cap on the sum |
| Weapon Damage | one weapon with an attack | none | +60% of that weapon's attack value |

**Health Regeneration** (T8 is 3.5% to 4.1% of the median level 1000 health, 17,004; every lower tier the same share of the
median health of the level where a normal drop first reaches the tier's item level; T8's level is the brief's 1000, a normal drop
reaches item level 130 at monster level 1200, a boss at 940):

| tier | item level | normal monster level | median health | range | share |
|---|---|---|---|---|---|
| T1 | 1 | 1 | 259 | 9-11 | 3.5% to 4.2% |
| T2 | 15 | 32 | 553 | 19-23 | 3.4% to 4.2% |
| T3 | 30 | 79 | 1,106 | 39-45 | 3.5% to 4.1% |
| T4 | 50 | 178 | 2,552 | 89-105 | 3.5% to 4.1% |
| T5 | 70 | 320 | 4,379 | 153-180 | 3.5% to 4.1% |
| T6 | 90 | 500 | 7,640 | 267-313 | 3.5% to 4.1% |
| T7 | 110 | 767 | 12,383 | 433-508 | 3.5% to 4.1% |
| T8 | 130 | 1000 | 17,004 | 595-697 | 3.5% to 4.1% |

Maximum Mana follows the same rule on the median mana with 4.9% to 5.2% at T8: 6, 18-19, 41-43, 97-103, 185-197, 301-319,
523-555, 704-747. The order of magnitude to keep in mind: a full set of T8 regeneration (three slots) gives 1,785 to 2,091 health
a second, 10% to 12% of the median health.

What to hold back, if the owner wants a limit later (the biggest moves, in order): Critical Strike Damage, attack speed, the
ailment chances, Maximum Life and the regeneration ladder. Nothing was held back in this round.

### PvP (tested with two characters on the test server)

- Damage to players is halved by the engine (spell and weapon alike); measured per cast against a level 300 knight with no armour, e.g.
  Hail of Dawn ~1830, Final Verdict ~1080, Frozen Crypt ~990, Doomtide ~1000, Colossus Fall ~620, Dawnpiercer ~260.
- Spells that deal damage from the script (Final Verdict, Hail of Dawn, Umbral Stride, Forked Storm, Vaulting Cleave) check the same rules as the
  engine before hitting a player (`ChaosSpell.canAttack`): no damage in or out of protection zones / no-PvP zones, below the protection level,
  inside the party or against a player in secure mode. On no-PvP worlds the caster and target must both stand on PvP tiles.
  The engine checks the arena teams and phase at hit time. The F4 lab verified scripted damage against an active enemy
  and zero damage during the countdown or after leaving the arena with the caster opted out.
- Iron Will reduces any damage the knight takes (players included) by 25%, after the engine's PvP halving.
- Loops that only pick monsters (Forked Storm jumps, Iron Bellow taunt/slow, Tear in the Weave pull, slows from area ticks) never touch players.

### Helper

The client's helper only offers spells from its own per-vocation id lists; `game_chaosspells` adds the Chaos spells to them at game start
(attack spells to the shooter, healing spells to the healing list, support spells to the support list). Tested: a druid's helper heals with
Purifying Wellspring at 80% health, and the shooter casts Rime Bloom / Blightswarm on cooldown without "You are exhausted" spam.
Since client base patch 0052 (client/BASE.md) the helper waits for the server's answer to each cast, backs off a spell the server
refuses, does not cut a cast-time spell off and knows each class's spells by the server's vocation ids; tested with five classes
(client/MANIFEST.md "Helper rotation").

### Rotations (2026-10-14; computed, the live check at the end of this section is measured)

Owner: "Faça todas as classes terem até 5 magias na rotação e nunca ficarem 2s sem uma." Every class and ascension has an
attack rotation of at most 5 spells that, cast as a priority list, never leaves a window over 2 s with nothing ready.

**The simulator** (`server/tools/rotation_sim.py`, test `rotation_sim_test.py`, both in CI; everything it reads is in the
repo): the Chaos spells from `chaos/spells_chaos.xml` (cast times from the `ChaosCasting.spell` scripts), the stock attack
and healing spells from `stock_spells.csv` (as the installed spells.xml has them, written by `rotation_sim.py --export-stock
SERVER_DIR`), and `rotation_model.csv`: the average damage of one cast on the main target as the script's formula at the
class's stats (the C4 stats: magic level 60 / 100 / 120 / 140 for casters, 10 / 25 / 32 / 40 for the others, weapon skill
80 / 110 / 125 / 140 at levels 100 / 300 / 600 / 1000; weapon attack 45-65, crossbow 45-77), the 5-dummy targets it hits
and flags (keep: a debuff the set always keeps up, Withering Curse, Judgement, Pressure Points; chi: a Monk finisher;
skip: no direct damage or a condition the dummies never meet, Sunder Guard and Corpse Explosion). A priority rotation
casts the first ready spell of its list whenever the attack group is free: the spell's cooldown, the cast spell's group
cooldown on the attack group, its secondary group, a cast time holding the next cast, the Monk line's chi (one per auto
attack hit, at most one per 2 s, so the 3 attacks per second floor of `minPlayerAttackInterval` (O426) changes nothing here; finishers at 4 chi). The gap is the longest time
between two casts over 120 s from a fresh start. The best set: every set of up to 5 among the class's strongest spells;
gap <= 2.0 s first, then one that keeps 95% of the measured kit's damage on one target and on five when one can (a
second pass over more spells when none does, then the closest), then one target + 0.25 x the 5-target total. Damage
is relative (no tree, no class factor, no auto attack, no minions): a class's spell damage change bounds its total
change.

**What failed**: the Templar, the Inquisitor and the Sentinel at every band (gap 4.0 s: Radiant Smite every 4 s was the
line's only short attack spell; the Templar and the Sentinel have two attack spells). A Mystic or Elementalist whose
rotation held Sunder Guard (stock, no damage, +5% damage taken for 16 s) had no attack spell for 12 s after each cast
(its attack group cooldown; the owner saw it). Every other class already had a set of at most 5 with a 2.0 s gap.

**Changed**:
- Radiant Smite (189): cooldown 4 s -> 2 s, damage x a class scale (`ChaosTemplar.cfg.radiantSmite`): Templar and
  Sentinel 0.56 (5 casts per 20 s became 9), Inquisitor 0.69 (0.55 below level 120, before Purging Nova). Spell damage
  of the line +0.2% to +0.6% (computed), the class factors unchanged.
- Sunder Guard (stock, `server/tools/patch_spell_timings.py` from `spell_timings.csv`, install step `spells`): attack
  group cooldown 12 s -> 2 s. No damage change (the debuff is the same; it is in no preset).
- Kept on purpose: the 4 s attack group cooldown of the supreme strikes, Ruinous Cleave and the big stock area spells
  (Infernal Heart, Endless Rime, Storm Crown's Wrath, Wildwood Ruin, Fading Step). At 2 s a Mystic casting every spell
  deals about 30% more (computed); the best sets of at most 5 leave those spells out, so the "every spell" column below
  keeps its 4 s for the casters and the Warrior line.

**Second pass (2026-10-14; the owner left both calls to the team)**:
- **The snares are out of the presets.** `rotation_model.csv` flags Snare Trap and Seeker Mine `utility` (the
  simulator's `NO_PRESET`): no best set and no Auto rotation preset takes them. They stay in the game and on the
  players' bars, cast by hand. This closes the first pass's flag (Seeker Mine every 2 s put the Ranger line's 5-target
  spell damage above the Elementalist's). The Ranger line still casts every 2 s without them (Dawnpiercer, Sanctum Burst,
  Phantom Javelin fill); no Ranger line spell changed. The Thief line had Shuriken Toss (3 s) as its only other attack
  spell: a 3 s gap at every level.
- **The 2.0 s rule from level 15.** The bands are 15 / 30 / 60 / 100 / 300 / 600 / 1000 for every class, and the test
  checks every band and every level where a class's preset changes from level 15 up (`GAP_FROM`). Below level 15 the rule
  is exempt: those are a new character's first levels, and a class may get its first spell on a longer cooldown there
  (today every preset below 15, the Mystic line's, already casts every 2 s). A class with no attack spell yet has no preset (until 2026-10-17 the Warrior line until 16, Thief and Templar
  lines until 20, Ranger line until 23; now every class has its first attack spell at the start level 8, "Level 8 spells"
  below); it fights with its weapon. A check of every level 15-200 found no other gap.
- **Bonebreaker** (stock, 61, Warrior line from level 16; `spell_timings.csv`, install step `spells`): cooldown 6 s ->
  2 s. It was the line's only attack spell at levels 16-27 (gap 6 s; 4 s at 28-29 with Cyclone Hurl). Damage unchanged
  (a stock script). A Warrior's spell damage per second at levels 16 / 20 / 25 / 28: 3.2 / 3.7 / 4.4 / 8.3 -> 9.6 / 11.1 /
  13.2 / 14.6 (computed; a Mystic deals 14.6 at 15 and 22.6 at 20, a Thief 39.6 at 20). From level 30 the presets keep
  their damage (+9.6% / +5.0% at level 30, where Bonebreaker fills the windows of Reaping Gyre; 0% from 60).
- **Shuriken Toss** (236, Thief line): cooldown 3 s -> 2 s, damage x a class scale in `chaos/thief/shuriken_toss.lua`
  (`SCALE`, `EARLY`; was x2.0 for all). Thief 1.33; Ninja 1.33 below level 180, 1.62 from Shuriken Barrage; Samurai 1.33
  below level 120, 1.5 from Iaijutsu. One scale for all three cannot hold the 5%: the Ninja and the Samurai share the
  attack group with their big strikes, so at 2 s x1.33 they lose 7-12%, and at x1.6 the Thief gains 20%. Spell damage of
  the line (every attack spell but the snares): -0.2% to -0.3%, Ninja from 180 -2.5% on one target / +3.9% on five,
  Samurai from 120 +0.0%.

**Rotations** (computed; the best set after the second pass in priority order; the gap of the best set before / after
and of a rotation of every attack spell the class has but the snares before / after; the best set's damage per second
before -> after; the change of the every-spell rotation, 1 target / 5 targets). "Before" is the first pass: its best
sets for the Ranger and Thief lines took Seeker Mine or Snare Trap, so their best set damage drops by the snare's share
(the snares still deal it when cast by hand). The helper's Auto rotation button uses these sets (client/MANIFEST.md
"Helper auto rotation").

| Class | Level | Best set after, priority order | Gap: best set before / after; every spell before / after | Best set before -> after: 1 / 5 targets | Every spell: 1 / 5 targets change |
|---|---|---|---|---|---|
| Warrior | 15 | no attack spell yet | - | - | - |
| Warrior | 30 | Reaping Gyre > Bonebreaker | 2.0 / 2.0; 2.0 / 2.0 s | 16 / 30 -> 18 / 32 | +9.6% / +5.0% |
| Warrior | 60 | Earthbreaker > Reaping Gyre > Reaver's Spin > Rending Mark > Earthrend | 2.0 / 2.0; 2.0 / 2.0 s | 44 / 154 -> 44 / 154 | +0.0% / +0.0% |
| Warrior | 100 | Butcher's Gyre > Scything Arc > Earthbreaker > Reaver's Spin | 2.0 / 2.0; 2.0 / 2.0 s | 132 / 476 -> 132 / 476 | +0.0% / +0.0% |
| Warrior | 300 | Headsman's Hurl > Colossus Fall > Butcher's Gyre > Scything Arc > Reaping Gyre | 2.0 / 2.0; 4.0 / 4.0 s | 310 / 862 -> 310 / 862 | +0.0% / +0.0% |
| Warrior | 600 | Headsman's Hurl > Colossus Fall > Butcher's Gyre > Scything Arc > Reaping Gyre | 2.0 / 2.0; 4.0 / 4.0 s | 411 / 1154 -> 411 / 1154 | +0.0% / +0.0% |
| Warrior | 1000 | Colossus Fall > Headsman's Hurl > Butcher's Gyre > Scything Arc > Reaping Gyre | 2.0 / 2.0; 4.0 / 4.0 s | 532 / 1505 -> 532 / 1505 | +0.0% / +0.0% |
| Juggernaut | 15 | no attack spell yet | - | - | - |
| Juggernaut | 30 | Reaping Gyre > Bonebreaker | 2.0 / 2.0; 2.0 / 2.0 s | 16 / 30 -> 18 / 32 | +9.6% / +5.0% |
| Juggernaut | 60 | Earthbreaker > Reaping Gyre > Reaver's Spin > Rending Mark > Earthrend | 2.0 / 2.0; 2.0 / 2.0 s | 44 / 154 -> 44 / 154 | +0.0% / +0.0% |
| Juggernaut | 100 | Butcher's Gyre > Scything Arc > Earthbreaker > Reaver's Spin | 2.0 / 2.0; 2.0 / 2.0 s | 132 / 476 -> 132 / 476 | +0.0% / +0.0% |
| Juggernaut | 300 | Headsman's Hurl > Colossus Fall > Butcher's Gyre > Scything Arc > Reaping Gyre | 2.0 / 2.0; 4.0 / 4.0 s | 310 / 862 -> 310 / 862 | +0.0% / +0.0% |
| Juggernaut | 600 | Headsman's Hurl > Colossus Fall > Butcher's Gyre > Scything Arc > Reaping Gyre | 2.0 / 2.0; 4.0 / 4.0 s | 411 / 1154 -> 411 / 1154 | +0.0% / +0.0% |
| Juggernaut | 1000 | Colossus Fall > Headsman's Hurl > Butcher's Gyre > Scything Arc > Reaping Gyre | 2.0 / 2.0; 4.0 / 4.0 s | 532 / 1505 -> 532 / 1505 | +0.0% / +0.0% |
| Berserker | 15 | no attack spell yet | - | - | - |
| Berserker | 30 | Reaping Gyre > Bonebreaker | 2.0 / 2.0; 2.0 / 2.0 s | 16 / 30 -> 18 / 32 | +9.6% / +5.0% |
| Berserker | 60 | Earthbreaker > Reaping Gyre > Reaver's Spin > Rending Mark > Earthrend | 2.0 / 2.0; 2.0 / 2.0 s | 44 / 154 -> 44 / 154 | +0.0% / +0.0% |
| Berserker | 100 | Butcher's Gyre > Skyfall Cleave > Scything Arc > Earthbreaker | 2.0 / 2.0; 2.0 / 2.0 s | 138 / 534 -> 138 / 534 | +0.0% / +0.0% |
| Berserker | 300 | Headsman's Hurl > Butcher's Gyre > Skyfall Cleave > Scything Arc > Earthbreaker | 2.0 / 2.0; 4.0 / 4.0 s | 303 / 906 -> 303 / 906 | +0.0% / +0.0% |
| Berserker | 600 | Headsman's Hurl > Colossus Fall > Butcher's Gyre > Scything Arc > Reaping Gyre | 2.0 / 2.0; 4.0 / 4.0 s | 411 / 1154 -> 411 / 1154 | +0.0% / +0.0% |
| Berserker | 1000 | Colossus Fall > Headsman's Hurl > Butcher's Gyre > Scything Arc > Reaping Gyre | 2.0 / 2.0; 2.0 / 2.0 s | 532 / 1505 -> 532 / 1505 | +0.0% / +0.0% |
| Ranger | 15 | no attack spell yet | - | - | - |
| Ranger | 30 | Dawnpiercer > Phantom Javelin | 2.0 / 2.0; 2.0 / 2.0 s | 27 / 27 -> 27 / 27 | +0.0% / +0.0% |
| Ranger | 60 | Sanctum Burst > Dawnpiercer | 2.0 / 2.0; 2.0 / 2.0 s | 67 / 336 -> 54 / 134 | +0.0% / +0.0% |
| Ranger | 100 | Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 138 / 691 -> 100 / 244 | +0.0% / +0.0% |
| Ranger | 300 | Hail of Dawn > Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 528 / 1495 -> 462 / 770 | +0.0% / +0.0% |
| Ranger | 600 | Hail of Dawn > Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 833 / 2219 -> 739 / 1202 | +0.0% / +0.0% |
| Ranger | 1000 | Hail of Dawn > Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 1203 / 3054 -> 1084 / 1743 | +0.0% / +0.0% |
| Deadeye | 15 | no attack spell yet | - | - | - |
| Deadeye | 30 | Dawnpiercer > Phantom Javelin | 2.0 / 2.0; 2.0 / 2.0 s | 27 / 27 -> 27 / 27 | +0.0% / +0.0% |
| Deadeye | 60 | Sanctum Burst > Dawnpiercer | 2.0 / 2.0; 2.0 / 2.0 s | 67 / 336 -> 54 / 134 | +0.0% / +0.0% |
| Deadeye | 100 | Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 138 / 691 -> 100 / 244 | +0.0% / +0.0% |
| Deadeye | 300 | Hail of Dawn > Final Verdict > Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 619 / 1432 -> 574 / 811 | +0.0% / +0.0% |
| Deadeye | 600 | Hail of Dawn > Final Verdict > Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 963 / 2134 -> 899 / 1262 | +0.0% / +0.0% |
| Deadeye | 1000 | Hail of Dawn > Final Verdict > Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 1377 / 2945 -> 1295 / 1817 | +0.0% / +0.0% |
| Beastmaster | 15 | no attack spell yet | - | - | - |
| Beastmaster | 30 | Dawnpiercer > Phantom Javelin | 2.0 / 2.0; 2.0 / 2.0 s | 27 / 27 -> 27 / 27 | +0.0% / +0.0% |
| Beastmaster | 60 | Sanctum Burst > Dawnpiercer | 2.0 / 2.0; 2.0 / 2.0 s | 67 / 336 -> 54 / 134 | +0.0% / +0.0% |
| Beastmaster | 100 | Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 138 / 691 -> 100 / 244 | +0.0% / +0.0% |
| Beastmaster | 300 | Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 263 / 1316 -> 196 / 504 | +0.0% / +0.0% |
| Beastmaster | 600 | Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 377 / 1883 -> 281 / 744 | +0.0% / +0.0% |
| Beastmaster | 1000 | Blessed Earth > Dawnpiercer > Sanctum Burst | 2.0 / 2.0; 2.0 / 2.0 s | 502 / 2511 -> 380 / 1039 | +0.0% / +0.0% |
| Mystic | 15 | Riftbolt | 2.0 / 2.0; 2.0 / 2.0 s | 15 / 15 -> 15 / 15 | +0.0% / +0.0% |
| Mystic | 30 | Blightswarm > Rime Bloom > Thunder Lance > Witchfire Bolt | 2.0 / 2.0; 2.0 / 2.0 s | 64 / 204 -> 64 / 204 | +0.0% / +0.0% |
| Mystic | 60 | Bewitching Hex > Arcane Ripple | 2.0 / 2.0; 4.0 / 4.0 s | 390 / 601 -> 390 / 601 | +0.0% / +0.0% |
| Mystic | 100 | Bewitching Hex > Arcane Ripple | 2.0 / 2.0; 4.0 / 4.0 s | 427 / 750 -> 427 / 750 | +0.0% / +0.0% |
| Mystic | 300 | Falling Pyre > Shattered Psyche > Bewitching Hex > Arcane Ripple | 2.0 / 2.0; 4.0 / 4.0 s | 586 / 1194 -> 586 / 1194 | +0.0% / +0.0% |
| Mystic | 600 | Falling Pyre > Shattered Psyche > Tempest Fan > Arcane Ripple > Bewitching Hex | 2.0 / 2.0; 4.0 / 4.0 s | 637 / 1648 -> 637 / 1648 | +0.0% / +0.0% |
| Mystic | 1000 | Falling Pyre > Shattered Psyche > Arcane Ripple > Bramble Fan | 2.0 / 2.0; 4.0 / 4.0 s | 722 / 2034 -> 722 / 2034 | +0.0% / +0.0% |
| Elementalist | 15 | Riftbolt | 2.0 / 2.0; 2.0 / 2.0 s | 15 / 15 -> 15 / 15 | +0.0% / +0.0% |
| Elementalist | 30 | Rime Bloom > Thunder Lance > Witchfire Bolt > Stormlance | 2.0 / 2.0; 2.0 / 2.0 s | 55 / 135 -> 55 / 135 | +0.0% / +0.0% |
| Elementalist | 60 | Tempest Fan > Rime Bloom > Forked Storm > Pyre Torrent | 2.0 / 2.0; 4.0 / 4.0 s | 106 / 444 -> 106 / 444 | +0.0% / +0.0% |
| Elementalist | 100 | Tempest Fan > Forked Storm > Pyre Torrent > Witchfire Bolt | 2.0 / 2.0; 4.0 / 4.0 s | 177 / 554 -> 177 / 554 | +0.0% / +0.0% |
| Elementalist | 300 | Doomtide > Frozen Crypt > Falling Pyre > Pyre Torrent > Witchfire Bolt | 2.0 / 2.0; 4.0 / 4.0 s | 431 / 1719 -> 431 / 1719 | +0.0% / +0.0% |
| Elementalist | 600 | Doomtide > Frozen Crypt > Falling Pyre > Pyre Torrent > Witchfire Bolt | 2.0 / 2.0; 4.0 / 4.0 s | 548 / 2184 -> 548 / 2184 | +0.0% / +0.0% |
| Elementalist | 1000 | Doomtide > Frozen Crypt > Falling Pyre > Pyre Torrent > Witchfire Bolt | 2.0 / 2.0; 4.0 / 4.0 s | 681 / 2716 -> 681 / 2716 | +0.0% / +0.0% |
| Illusionist | 15 | Riftbolt | 2.0 / 2.0; 2.0 / 2.0 s | 15 / 15 -> 15 / 15 | +0.0% / +0.0% |
| Illusionist | 30 | Blightswarm > Glacier Fan > Hammerfall Palm | 2.0 / 2.0; 2.0 / 2.0 s | 33 / 131 -> 33 / 131 | +0.0% / +0.0% |
| Illusionist | 60 | Bewitching Hex > Arcane Ripple | 2.0 / 2.0; 4.0 / 4.0 s | 390 / 601 -> 390 / 601 | +0.0% / +0.0% |
| Illusionist | 100 | Bewitching Hex > Arcane Ripple | 2.0 / 2.0; 4.0 / 4.0 s | 427 / 750 -> 427 / 750 | +0.0% / +0.0% |
| Illusionist | 300 | Tear in the Weave > Nightburst > Primordial Squall > Bewitching Hex > Arcane Ripple | 2.0 / 2.0; 4.0 / 4.0 s | 552 / 1520 -> 552 / 1520 | +0.0% / +0.0% |
| Illusionist | 600 | Nightburst > Primordial Squall > Shattered Psyche > Arcane Ripple > Bramble Fan | 2.0 / 2.0; 4.0 / 4.0 s | 624 / 1780 -> 624 / 1780 | +0.0% / +0.0% |
| Illusionist | 1000 | Nightburst > Primordial Squall > Shattered Psyche > Arcane Ripple > Bramble Fan | 2.0 / 2.0; 4.0 / 4.0 s | 758 / 2176 -> 758 / 2176 | +0.0% / +0.0% |
| Thief | 15 | no attack spell yet | - | - | - |
| Thief | 30 | Shuriken Toss | 3.0 / 2.0; 3.0 / 2.0 s | 51 / 51 -> 51 / 51 | -0.2% / -0.2% |
| Thief | 60 | Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 106 / 241 -> 97 / 97 | -0.3% / -0.3% |
| Thief | 100 | Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 210 / 483 -> 189 / 189 | -0.2% / -0.2% |
| Thief | 300 | Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 361 / 839 -> 321 / 321 | -0.2% / -0.2% |
| Thief | 600 | Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 479 / 1119 -> 424 / 424 | -0.2% / -0.2% |
| Thief | 1000 | Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 620 / 1456 -> 546 / 546 | -0.2% / -0.2% |
| Ninja | 15 | no attack spell yet | - | - | - |
| Ninja | 30 | Shuriken Toss | 3.0 / 2.0; 3.0 / 2.0 s | 51 / 51 -> 51 / 51 | -0.2% / -0.2% |
| Ninja | 60 | Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 106 / 241 -> 97 / 97 | -0.3% / -0.3% |
| Ninja | 100 | Shadow Step > Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 254 / 391 -> 220 / 220 | -0.2% / -0.2% |
| Ninja | 300 | Shadow Step > Shuriken Barrage > Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 432 / 672 -> 394 / 587 | -2.5% / +3.9% |
| Ninja | 600 | Shadow Step > Shuriken Barrage > Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 567 / 887 -> 516 / 771 | -2.5% / +3.9% |
| Ninja | 1000 | Shadow Step > Shuriken Barrage > Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 728 / 1145 -> 660 / 989 | -2.6% / +3.9% |
| Samurai | 15 | no attack spell yet | - | - | - |
| Samurai | 30 | Shuriken Toss | 3.0 / 2.0; 3.0 / 2.0 s | 51 / 51 -> 51 / 51 | -0.2% / -0.2% |
| Samurai | 60 | Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 106 / 241 -> 97 / 97 | -0.3% / -0.3% |
| Samurai | 100 | Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 210 / 483 -> 189 / 189 | -0.2% / -0.2% |
| Samurai | 300 | Iaijutsu > Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 455 / 837 -> 456 / 456 | +0.0% / +0.0% |
| Samurai | 600 | Iaijutsu > Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 592 / 1104 -> 591 / 591 | +0.0% / +0.0% |
| Samurai | 1000 | Iaijutsu > Shuriken Toss | 2.0 / 2.0; 3.0 / 2.0 s | 752 / 1421 -> 749 / 749 | +0.0% / +0.0% |
| Necromancer | 15 | Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 25 / 38 -> 25 / 38 | +0.0% / +0.0% |
| Necromancer | 30 | Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 36 / 55 -> 36 / 55 | +0.0% / +0.0% |
| Necromancer | 60 | Withering Curse > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 82 / 104 -> 82 / 104 | +0.0% / +0.0% |
| Necromancer | 100 | Withering Curse > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 123 / 156 -> 123 / 156 | +0.0% / +0.0% |
| Necromancer | 300 | Withering Curse > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 234 / 291 -> 234 / 291 | +0.0% / +0.0% |
| Necromancer | 600 | Withering Curse > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 355 / 430 -> 355 / 430 | +0.0% / +0.0% |
| Necromancer | 1000 | Withering Curse > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 508 / 607 -> 508 / 607 | +0.0% / +0.0% |
| Lich | 15 | Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 25 / 38 -> 25 / 38 | +0.0% / +0.0% |
| Lich | 30 | Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 36 / 55 -> 36 / 55 | +0.0% / +0.0% |
| Lich | 60 | Withering Curse > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 112 / 134 -> 112 / 134 | +0.0% / +0.0% |
| Lich | 100 | Withering Curse > Soul Rot > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 262 / 342 -> 262 / 342 | +0.0% / +0.0% |
| Lich | 300 | Withering Curse > Soul Rot > Life Siphon > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 552 / 670 -> 552 / 670 | +0.0% / +0.0% |
| Lich | 600 | Withering Curse > Soul Rot > Life Siphon > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 827 / 989 -> 827 / 989 | +0.0% / +0.0% |
| Lich | 1000 | Withering Curse > Soul Rot > Life Siphon > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 1175 / 1391 -> 1175 / 1391 | +0.0% / +0.0% |
| Bone Lord | 15 | Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 25 / 38 -> 25 / 38 | +0.0% / +0.0% |
| Bone Lord | 30 | Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 36 / 55 -> 36 / 55 | +0.0% / +0.0% |
| Bone Lord | 60 | Withering Curse > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 82 / 104 -> 82 / 104 | +0.0% / +0.0% |
| Bone Lord | 100 | Withering Curse > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 123 / 156 -> 123 / 156 | +0.0% / +0.0% |
| Bone Lord | 300 | Withering Curse > Bone Offering > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 323 / 820 -> 323 / 820 | +0.0% / +0.0% |
| Bone Lord | 600 | Withering Curse > Bone Offering > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 491 / 1229 -> 491 / 1229 | +0.0% / +0.0% |
| Bone Lord | 1000 | Withering Curse > Bone Offering > Bone Spear | 2.0 / 2.0; 2.0 / 2.0 s | 706 / 1748 -> 706 / 1748 | +0.0% / +0.0% |
| Monk | 15 | Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 39 / 39 -> 39 / 39 | +0.0% / +0.0% |
| Monk | 30 | Sundering Palm > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 103 / 103 -> 103 / 103 | +0.0% / +0.0% |
| Monk | 60 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 146 / 216 -> 146 / 216 | +0.0% / +0.0% |
| Monk | 100 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 218 / 323 -> 218 / 323 | +0.0% / +0.0% |
| Monk | 300 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 336 / 496 -> 336 / 496 | +0.0% / +0.0% |
| Monk | 600 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 454 / 669 -> 454 / 669 | +0.0% / +0.0% |
| Monk | 1000 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 574 / 845 -> 574 / 845 | +0.0% / +0.0% |
| Shadowfist | 15 | Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 39 / 39 -> 39 / 39 | +0.0% / +0.0% |
| Shadowfist | 30 | Sundering Palm > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 103 / 103 -> 103 / 103 | +0.0% / +0.0% |
| Shadowfist | 60 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 146 / 216 -> 146 / 216 | +0.0% / +0.0% |
| Shadowfist | 100 | Pressure Points > Sundering Palm > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 217 / 217 -> 217 / 217 | +0.0% / +0.0% |
| Shadowfist | 300 | Pressure Points > Shadowfist Flurry > Sundering Palm > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 384 / 384 -> 384 / 384 | +0.0% / +0.0% |
| Shadowfist | 600 | Pressure Points > Shadowfist Flurry > Sundering Palm > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 535 / 535 -> 535 / 535 | +0.0% / +0.0% |
| Shadowfist | 1000 | Pressure Points > Shadowfist Flurry > Sundering Palm > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 697 / 697 -> 697 / 697 | +0.0% / +0.0% |
| Iron Sage | 15 | Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 39 / 39 -> 39 / 39 | +0.0% / +0.0% |
| Iron Sage | 30 | Sundering Palm > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 103 / 103 -> 103 / 103 | +0.0% / +0.0% |
| Iron Sage | 60 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 146 / 216 -> 146 / 216 | +0.0% / +0.0% |
| Iron Sage | 100 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 218 / 323 -> 218 / 323 | +0.0% / +0.0% |
| Iron Sage | 300 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 336 / 496 -> 336 / 496 | +0.0% / +0.0% |
| Iron Sage | 600 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 454 / 669 -> 454 / 669 | +0.0% / +0.0% |
| Iron Sage | 1000 | Sundering Palm > Whirling Heel > Ashen Fist | 2.0 / 2.0; 2.0 / 2.0 s | 574 / 845 -> 574 / 845 | +0.0% / +0.0% |
| Templar | 15 | no attack spell yet | - | - | - |
| Templar | 30 | Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 38 / 38 -> 38 / 38 | +0.0% / +0.0% |
| Templar | 60 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 93 / 191 -> 93 / 191 | +0.0% / +0.0% |
| Templar | 100 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 185 / 373 -> 185 / 373 | +0.0% / +0.0% |
| Templar | 300 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 318 / 659 -> 318 / 659 | +0.0% / +0.0% |
| Templar | 600 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 416 / 889 -> 416 / 889 | +0.0% / +0.0% |
| Templar | 1000 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 532 / 1169 -> 532 / 1169 | +0.0% / +0.0% |
| Inquisitor | 15 | no attack spell yet | - | - | - |
| Inquisitor | 30 | Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 37 / 37 -> 37 / 37 | +0.0% / +0.0% |
| Inquisitor | 60 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 92 / 190 -> 92 / 190 | +0.0% / +0.0% |
| Inquisitor | 100 | Judgement > Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 192 / 381 -> 192 / 381 | +0.0% / +0.0% |
| Inquisitor | 300 | Judgement > Consecration > Purging Nova > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 391 / 1035 -> 391 / 1035 | +0.0% / +0.0% |
| Inquisitor | 600 | Judgement > Consecration > Purging Nova > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 512 / 1376 -> 512 / 1376 | +0.0% / +0.0% |
| Inquisitor | 1000 | Judgement > Consecration > Purging Nova > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 654 / 1785 -> 654 / 1785 | +0.0% / +0.0% |
| Sentinel | 15 | no attack spell yet | - | - | - |
| Sentinel | 30 | Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 38 / 38 -> 38 / 38 | +0.0% / +0.0% |
| Sentinel | 60 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 93 / 191 -> 93 / 191 | +0.0% / +0.0% |
| Sentinel | 100 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 185 / 373 -> 185 / 373 | +0.0% / +0.0% |
| Sentinel | 300 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 318 / 659 -> 318 / 659 | +0.0% / +0.0% |
| Sentinel | 600 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 416 / 889 -> 416 / 889 | +0.0% / +0.0% |
| Sentinel | 1000 | Consecration > Radiant Smite | 2.0 / 2.0; 2.0 / 2.0 s | 532 / 1169 -> 532 / 1169 | +0.0% / +0.0% |

Against the measured C4 kit (the harness cast the class's Chaos attack spells, without the stock spells and the snares):
the best set keeps at least 95% of the kit's spell damage on one target and on five at every band of every class but
the three flagged below; the Necromancer, Monk and Templar lines and the Elementalist from level 300 are within 2%
of it, the Thief line exactly (its kit is its best set). It is higher for the classes whose best set takes stock
spells the harness did not cast (the Warrior line +32% to +185%, the Ranger line on five targets +13% to +50% from level
100, the Mystic at levels 100-300, the Elementalist and the Illusionist at level 100): these spells were always
castable, but a helper that casts them deals more than the C4 tables say. The first pass's flag on Seeker Mine is
closed (second pass: the snares are in no preset); the Beastmaster at levels 600-1000 is -5% on one target, +41% on five.
**Flag**, below the kit: the Illusionist at level 600 (-6% on one target, -2% on five) and 1000 (-7% / -4%), the
Mystic at level 1000 (-5% on one target). Their kits hold 7 strong spells, and a set of 5 with a cast every 2 s needs
a filler; the search's second pass over more spells found nothing closer. A shorter cooldown at lower damage does not
close it (computed for the Illusionist: Nightburst 12.5 s x0.5, Tear in the Weave 20 s x0.5, Blightswarm 4 s x0.5 all
leave the best 5 further from the kit); a buff to the Illusionist's spells would raise its 7-spell rotation as much.
Left for the owner.
Below level 100 no level from 15 up has a longer gap since the second pass (the Warrior line at levels 16-29 had 6 s and
4 s).
The client had no entry for six base server spells the Mystic and the Illusionist have (Riftbolt, Crossfire Hex, Arcane
Ripple, Bewitching Hex, Fading Step, Gravity Snare), so the helper could not cast them; `game_chaosspells/spellfix.lua`
`F.EXTRA` adds them (the server's numbers, checked against `stock_spells.csv` by `spellfix_test.lua`).

**Live check (measured, 2026-10-14)**: a test server (base server, src-patches 0001-0038, every `install_all.py` step)
and the Linux client (base patches and overlay of this change), level 300 / 600 characters among 4 Bears with 3,000,000
health, the helper's Auto rotation clicked, its shooter on for 120 s; the casts the server accepted logged
(`ChaosSpellEvents` "cast"), the time between two attack casts measured on the server. 2.02-2.06 s is the 2 s group
cooldown plus the round trip.

| Class | Rotation (the button's) | Casts | Time between attack casts | Over 2.2 s |
|---|---|---|---|---|
| Templar 300, Radiant Smite 2 s | Consecration > Radiant Smite | 60 in 121 s | 2.02-2.06 s | 0 of 59 |
| Templar 300, the server set back to 4 s (before) | the same | 17 in 62 s | median 4.03 s, max 4.05 s | 13 of 16 |
| Mystic 600 | Falling Pyre > Shattered Psyche > Tempest Fan > Arcane Ripple > Bewitching Hex | 60 in 122 s | 2.03-2.06 s | 0 of 59 |
| Mystic 600, Sunder Guard put first (the owner's case) | Sunder Guard + the above | 31 in 62 s (Sunder Guard 6) | 2.02-2.06 s | 0 of 30 |
| Monk 300, first run | Sundering Palm > Whirling Heel > Ashen Fist | 59 in 121 s | max 2.31 s | 5 of 58 |
| Monk 300, finishers wait for chi | the same | 60 in 122 s | 2.01-2.06 s | 0 of 59 |
| Deadeye 300 | Hail of Dawn > Final Verdict > Blessed Earth > Seeker Mine (the first pass; since the second pass Dawnpiercer > Sanctum Burst take Seeker Mine's place, not measured) | 60 in 122 s | 2.01-2.21 s | 1 of 59 (2.21 s) |

The Monk's first run: the helper sent a finisher with no chi ("You have no chi", 14 times) and the refusal held the next
cast about 0.3 s. Since then the helper's `ChaosHelperRotation.castable` reads the chi of the HUD (`game_monkchi`
`currentChi`): an attack finisher waits for 4 chi (the simulated and measured rotation), Kindled Breath and Chi Ward for
1; 0 refusals in the second run. Seen too: the button at the top right of the Targeting & Spell Rules panel, the rules and
an empty healing tab filled (Templar: Vow of Mending at 45%), a question before replacing a changed rotation and before
replacing a filled healing tab, the box "Rotation set: Consecration > Radiant Smite (max gap 2.0 s)", and a level-up
(the Deadeye from 279 to 300) that changed the set without a click (Hail of Dawn added).

### Level 8 spells (2026-10-17; owner debug item 44: "A maioria das classes não tem magia no level 8")

New characters start at level 8 (docs/CLASSES.md "Starting stats"), but only the Mystic line had an attack spell there
(Kindling Spark). The first attack spell of every other line came at level 15 (Necromancer, Monk lines), 16 (Warrior), 20
(Thief, Templar) or 23 (Ranger): a Warrior, Ranger, Thief, Monk, Necromancer or Templar had nothing to cast for its first
7 to 15 levels. Every class and ascension now has its first attack spell at level 8 (spells spend mana as they were, see
"Mana runway"; `needlearn="0"`, so every character of the vocation and level can cast it: nothing to teach, the spellbook
(Alt+S), the action bar and the Helper's Auto setup list it from the first login):

| Line | Level 8 spell | Was | Mana (was) | Notes |
|---|---|---|---|---|
| Warrior, Juggernaut, Berserker | Bonebreaker (stock, `kah brak`) | 16 | 10 (30) | needs a weapon (the kit's jagged sword) |
| Ranger, Deadeye, Beastmaster | Phantom Javelin (stock, `kah sag`) | 23 | 20 (25) | range 7, no ammunition needed |
| Thief, Ninja, Samurai | Shuriken Toss (236, `kah shur`) | 20 | 16 (50) | the kit carries 30 throwing stars (a default star otherwise) |
| Necromancer, Lich, Bone Lord | Bone Spear (181, `kah oss lanc`) | 15 | 30 (40) | Raise Dead stays at level 20 |
| Monk, Shadowfist, Iron Sage | Ashen Fist (63, `kah dhun`) | 15 | 15 (30) | the chi builder, +2 chi |
| Templar, Inquisitor, Sentinel | Radiant Smite (189, `kah sol dyr`) | 20 | 15 (60) | holy filler, range 3 |

The Mystic, Elementalist and Illusionist keep Kindling Spark (stock, level 8, 6 mana). Damage of the moved spells is
unchanged: every formula is a level and skill expression (`(level / 5 + skill x attack x ... + 20..40)`), so at level 8 a
cast deals the flat part, about 20-40, with the class scale; the Helper presets of the six lines get their first entry at
level 8 (`autorotation_data.lua`: one spell, a lone 2 s filler, gap 2.0 s). The stock Bonebreaker and Phantom Javelin
change through `server/tools/patch_spell_timings.py` (`spell_timings.csv` now carries `level` and `mana` columns), the
others in `chaos/spells_chaos.xml`; the client's stock entries follow in `game_chaosspells/spellfix.lua`.
`rotation_sim_test.py` fails when a class has no attack spell at level 8.

### Mana runway (2026-10-17; owner debug item 45: "Magias com custo de mana muito alto, difíceis de manter"; computed)

**The check** (`python3 -I server/tools/rotation_sim.py --mana [--class NAME] [--check]`, run by `rotation_sim_test.py` in
CI): the **mana runway** of a class at a level is how long its best rotation (the Helper's Auto rotation set of at most 5
spells, "Rotations") can be cast without a pause from a **full mana pool** with the **vocation's own regeneration** only
(no potion, gear, passive tree or Mana Cost Reduction): `pool / (mana spent per second - regeneration)`.
- pool = level 1 mana + (level - 1) x mana per level (`start_stats.lua`, `chaos_vocations*.xml`): Warrior 70 at level 8,
  530 at 100; Ranger 165 / 1545; Thief and Monk 115 / 1035; Templar 96 / 832; Necromancer 262 / 2654; Mystic 300 / 3060.
- regeneration = `gainmanaamount / gainmanaticks` of the vocation: Warrior 0.83 a second, Ranger, Thief, Monk and Templar
  1.25, Mystic and Necromancer 1.67, Juggernaut, Berserker 2.5, Ninja, Samurai, Shadowfist, Iron Sage, Deadeye,
  Beastmaster, Inquisitor 3.33, Elementalist, Lich, Bone Lord 5.
- mana spent = the cast list of the 120 s simulation x each spell's mana.
- **The rule: a runway of at least 15 s** at every band (8 / 15 / 30 / 60 / 100 / 300) and every level where a class's
  preset changes, up to level 300. It is a floor, not a target: a hunt pull lasts about 10-20 s and potions and the
  tree come on top; the Mystic line was at 19-26 s at its worst level and is untouched.
- Only a spell that sits in a failing class's best set was touched, and only as far as the failing row needed (to 15-20 s).

**Before: 69 rows of 21 classes x 14-17 levels under 15 s**, the worst: the Warrior line (4.5 s at levels 90-100: a full
pool of 480-530 mana against Butcher's Gyre 340, Scything Arc 200, Earthbreaker 150, Reaver's Spin 115 on 4-6 s cooldowns,
107 mana a second; the Berserker 5.2 s), the Templar line (6.3-9.5 s at levels 20-60: Radiant Smite 60 mana every 2 s
against a pool of 173-272), the Thief line at 20-30 (9.9-14.1 s, Shuriken Toss 50), the Monk line at 15 and 50-60
(10-14.7 s), and four marginal rows (Ranger and Beastmaster 50: 14.4-14.8 s; the Illusionist 38-40: 13.7-14.3 s). **After:
none**. Costs changed (22 spells; level, mana before -> after; cooldowns and damage unchanged):

| Line | Spell | Mana |
|---|---|---|
| Warrior, Juggernaut, Berserker | Bonebreaker (stock, level 16 -> 8) | 30 -> 10 |
| | Reaping Gyre (220) | 80 -> 30 |
| | Earthrend (stock) | 160 -> 60 |
| | Reaver's Spin (stock) | 115 -> 40 |
| | Earthbreaker (221) | 150 -> 50 |
| | Scything Arc (stock) | 200 -> 55 |
| | Butcher's Gyre (stock) | 340 -> 100 |
| | Headsman's Hurl (stock) | 225 -> 100 |
| | Colossus Fall (225) | 650 -> 400 |
| Berserker | Skyfall Cleave (246) | 300 -> 100 |
| Ranger, Deadeye, Beastmaster | Phantom Javelin (stock, level 23 -> 8) | 25 -> 20 |
| | Dawnpiercer (214) | 60 -> 50 |
| Mystic, Illusionist | Bramble Fan (stock) | 210 -> 180 |
| Thief, Ninja, Samurai | Shuriken Toss (236, level 20 -> 8) | 50 -> 16 |
| Necromancer, Lich, Bone Lord | Bone Spear (181, level 15 -> 8) | 40 -> 30 |
| Monk, Shadowfist, Iron Sage | Ashen Fist (63, level 15 -> 8) | 30 -> 15 |
| | Sundering Palm (64) | 80 -> 50 |
| | Whirling Heel (65) | 120 -> 80 |
| | Palm Shockwave (194) | 120 -> 70 |
| Templar, Inquisitor, Sentinel | Radiant Smite (189, level 20 -> 8) | 60 -> 15 |
| | Consecration (190) | 200 -> 160 |
| Templar | Sanctified Ground (137) | 200 -> 160 |

**Runway in seconds of the best set** (before -> after; one number where nothing changed; "-" = no attack spell yet; the
row of the highest checked level at or below the column):

| Class | 8 | 15 | 30 | 60 | 100 | 300 |
|---|---|---|---|---|---|---|
| Warrior | - -> **17** | - -> **25** | 8 -> **24** | 7 -> **20** | 5 -> **17** | 12 -> **35** |
| Juggernaut | - -> **28** | - -> **42** | 9 -> **31** | 7 -> **22** | 5 -> **18** | 12 -> **36** |
| Berserker | - -> **31** | - -> **48** | 10 -> **36** | 9 -> **26** | 5 -> **18** | 14 -> **39** |
| Ranger | - -> **19** | - -> **31** | 25 -> **30** | 18 | 24 | 47 -> **48** |
| Deadeye | - -> **25** | - -> **40** | 28 -> **35** | 18 -> **19** | 24 -> **25** | 43 -> **44** |
| Beastmaster | - -> **24** | - -> **38** | 26 -> **33** | 17 -> **18** | 23 | 67 -> **69** |
| Mystic | 225 | 61 | 19 | 31 | 50 | 83 |
| Elementalist | inf | 102 | 26 | 20 | 34 | 66 |
| Illusionist | inf | 78 | 47 | 29 | 47 | 52 |
| Thief | - -> **17** | - -> **27** | 14 -> **50** | 20 -> **32** | 23 -> **28** | 67 -> **83** |
| Ninja | - -> **25** | - -> **40** | 16 -> **72** | 21 -> **36** | 24 -> **30** | 41 -> **45** |
| Samurai | - -> **23** | - -> **37** | 14 -> **66** | 19 -> **33** | 31 -> **53** | 26 -> **27** |
| Necromancer | - -> **20** | 24 -> **33** | 46 -> **62** | 37 -> **38** | 61 -> **63** | 181 -> **187** |
| Lich | - -> **28** | 32 -> **47** | 60 -> **89** | 69 -> **82** | 60 -> **63** | 113 -> **115** |
| Bone Lord | - -> **25** | 28 -> **42** | 52 -> **78** | 60 -> **70** | 98 -> **116** | 171 -> **183** |
| Monk | - -> **18** | 14 -> **30** | 15 -> **28** | 12 -> **20** | 19 -> **32** | 57 -> **94** |
| Shadowfist | - -> **28** | 16 -> **44** | 17 -> **34** | 12 -> **21** | 18 -> **23** | 38 -> **41** |
| Iron Sage | - -> **26** | 15 -> **41** | 15 -> **31** | 11 -> **19** | 18 -> **31** | 35 -> **44** |
| Templar | - -> **15** | - -> **24** | 10 -> **44** | 10 -> **16** | 16 -> **26** | 46 -> **77** |
| Inquisitor | - -> **26** | - -> **43** | 12 -> **79** | 19 -> **55** | 21 -> **33** | 39 -> **47** |
| Sentinel | - -> **18** | - -> **28** | 9 -> **49** | 13 -> **37** | 21 -> **60** | 37 -> **51** |

Notes: the Mystic line's Kindling Spark (6 mana) at level 8 runs for ever on the Elementalist and the Illusionist (3 mana
a second against 4-5 regeneration). The mana spent per second of the Warrior's best set at 100 went 107.5 -> 32.3, the
Templar's at 60 54.5 -> 32.9, the Monk's at 60 54.6 -> 36.0, the Thief's at 30 25 -> 8. Magic level training follows the
mana spent, so the cheaper spells train the magic level more slowly (a Warrior's level-100 rotation spends a third of
before); the Warrior line's magic level matters for little (its spells scale with level and weapon skill). No damage
changed, so every damage table in this file stands; the Warrior line, the Thief line and the Monk line now spend 20-70%
less mana for the same damage, which is the point (the owner's complaint). The runway is computed from the
simulator's pool and regeneration; potions (the Everfull mana potion restores 75-125 on a 1 s exhaust) and tree
regeneration were deliberately left out, so a real fight lasts longer. Needs the owner's call: whether 15 s is the right
floor (a floor of 20 s would cut the Warrior line again by about a quarter at levels 60-100).

### Thief poison (2026-10-17; owner debug item 49: "O poison do thief é muito fraco"; computed from the 2026-10-12 measurements)

Poison Blades (239) and the Blackblood Creed poison every weapon hit with a poison condition of `share` of the hit over
4 ticks of 1 s (`Chaos.classes.poisonBlades`, `classes.lua poisonTick`, applied in `thief_combat.lua`). A new hit
**replaces** the condition (the tick clock runs on), so a class that hits every 1-2 s takes one tick of its last hit a second:
the poison deals `share / ticks` of a hit per second however fast the weapon is. At `share 0.6` that is **15% of a hit a
second**, so a tick showed as a small green number and measured (the Creed runs of 2026-10-12, the poison is the `cond/earth`
share of the harness): at full uptime 48 / 37 / 30 per second at level 300 (Thief / Ninja / Samurai: 5.6% / 3.3% / 4.5% of
their damage) and 239 / 286 / 180 at level 1000 (9.1% / 7.0% / 7.4%), the weakest part of the kit; the line's Venom Glands
and Venom Craft nodes add 3-6% earth on it.

**Changed**: `share` 0.6 -> **1.2** (a tick is 30% of the hit, 4 ticks of 1 s), with `classScale` per vocation: Thief x1, Samurai
x1, **Ninja x0.6** (share 0.72, a tick of 18%, +20% over before). The Ninja's poison stays small because the Deadeye must
keep leading on one target: the Ninja with the Creed was 8.2% behind it at level 1000 (computed, "Class order fixes"), and
the full x2 would put it 1.4% behind (4665 against 4733). Blackblood Creed unchanged (+30% poison, evasion halved).

Computed from the measured poison gains of the Creed table above (the poison scales linearly with `share`; Creed runs,
1 target, damage per second; the Deadeye 1258 / 4733):

| Class | Level | Poison at full uptime, before -> after (share of the run without the Creed) | With the Creed, before -> after | Deadeye ahead, before -> after |
|---|---|---|---|---|
| Thief | 300 | 48 -> 96 (5.6% -> 11.1% of damage) | 914 -> 964 | +38% -> +30% |
| Thief | 1000 | 239 -> 478 (9.1% -> 18.1%) | 2873 -> 3108 | +65% -> +52% |
| Ninja | 300 | 37 -> 44 (3.3% -> 3.9%) | 1154 -> 1162 | +9.0% -> +8.3% |
| Ninja | 1000 | 286 -> 343 (7.0% -> 8.4%) | 4374 -> 4432 | +8.2% -> +6.8% |
| Samurai | 300 | 30 -> 60 (4.5% -> 9.0%) | 701 -> 733 | +79% -> +72% |
| Samurai | 1000 | 180 -> 360 (7.4% -> 14.8%) | 2601 -> 2776 | +82% -> +70% |

Without the keystone a Thief keeps Poison Blades up 20 s of every 30 (150 mana, level 60): about two thirds of the
"full uptime" column. The Thief is still the line's lowest single-target class (as designed: the Ninja is the burst
class); its poison is now 11-18% of its damage (the "without" run) instead of 6-9%. `tests/classes_test.lua` checks the ticks (Thief and
Samurai 30% of a hit, Ninja 18%, a plain vocation the base share). Needs the owner's call: the Ninja at x1.2 (the
Deadeye's lead kept at 6.8%, the 8-10% rule of "Class order fixes" is now 1.5 points under at level 1000); the
passive tree nodes (Venom Glands +6% earth, Venom Craft, the Plaguebearer build's poison spread) were not touched.

### Weapon damage per second (2026-10-17; owner debug item 47: "Fórmula de dano das armas muito inconsistente"; computed)

**The check** (`python3 -I server/tools/weapon_sim.py [--report | --check | --write | --audit DATA_DIR]`, `--check` run by CI,
`tests/weapon_balance_test.lua`): the engine's formula, `max hit = level / 5 + ((skill / 4 + 1) x (attack / 3) x 1.03) / stance
factor`, a bell curve over `min .. max` (min 0 for melee, a fifth of the level for a launcher), x the style factor of
`weapon_styles.lua`, x the hit chance, over the weapon's own attack interval (one-handed 2000 ms, two-handed and launchers
3000 ms, `two_handed.py`). One tier = the attack of the equipment sets at that level (`install_gear_sets.py` CURVES, which
were anchored to the stock gear: one-handed 16 at level 8, 40 at 50, 46 at 100, 51 at 300; launchers 31 / 38 / 68 / 72 with
the ammunition of their band built in, hit chance 90-96%); sword, axe and club of one tier have the same attack there. The
skill is the same for every style (10 + 0.4 per level above 8: 47 at level 100, 127 at 300), the stance offensive. DPS in the
table is against **one hand + shield = 1.00**.

| Level | Two-handed before | after | Bow before = after | Bow if aligned | Crossbow before = after | Crossbow if aligned | Widest melee gap before | after | Monk fists |
|---|---|---|---|---|---|---|---|---|---|
| 8 | 1.28 | **1.07** | 1.92 | 1.00 | 2.11 | 1.07 | 28% | **7%** | 2.45 |
| 15 | 1.20 | **1.07** | 1.57 | 1.00 | 1.72 | 1.07 | 20% | **7%** | 1.91 |
| 30 | 1.17 | **1.07** | 1.26 | 1.00 | 1.35 | 1.07 | 17% | **7%** | 1.39 |
| 50 | 1.14 | **1.07** | 1.03 | 1.00 | 1.09 | 1.07 | 14% | **7%** | 1.03 |
| 75 | 1.13 | **1.07** | 1.30 | 1.00 | 1.37 | 1.07 | 13% | **7%** | 0.98 |
| 100 | 1.13 | **1.07** | 1.55 | 1.00 | 1.60 | 1.07 | 13% | **7%** | 0.93 |
| 150 | 1.13 | **1.07** | 1.53 | 1.00 | 1.59 | 1.07 | 13% | **7%** | 0.93 |
| 200 | 1.12 | **1.07** | 1.52 | 1.00 | 1.58 | 1.07 | 12% | **7%** | 0.93 |
| 300 | 1.12 | **1.07** | 1.49 | 1.00 | 1.55 | 1.07 | 12% | **7%** | 0.94 |

What was inconsistent (all of it in the style factor and the item attacks, none in the engine formula itself):
- **Two-handed melee** hit x1.6 at 1.5x the interval (the design intent, `two_handed.py`: "about +7% over one hand + shield"),
  but with a bigger attack (+3) and the level term (`level / 5`, multiplied by the factor too) it came out +28% at level 8,
  +20% at 15, +13% from 75 on: the lower the level the more it paid to hold two hands. **Now the factor is a function of the
  level** (`data/scripts/chaos/weapon_balance_config.lua`, written by `weapon_sim.py --write`, read through
  `weapon_balance_core.lua`; linear between 23 anchor levels): 1.34 at level 8, 1.43 at 15, 1.46 at 30, 1.50 at 50, 1.52 from
  100 (flat 1.6 before), and a two-handed sword, axe or club of one tier deals **1.07 x one hand** at every level from 8 to 300,
  7% ahead as designed (at half or one and a half times the model's skill the gap stays within 12%). Sword, axe and club
  are the same by construction (one tier attack, one skill: "One melee skill" in server/README.md).
- **Launchers** are 49-60% ahead of one hand + shield from level 100 (bow attack 68 against 46 because the ammunition's attack is
  in the launcher: `chaos_archery_config.lua` bands) and 92-111% ahead at level 8, with bows' 50% splash on top. **Left as it
  is (flat x1.6)**: the class order of the Ranger line was measured with it ("Class order fixes": the Deadeye leads single target
  at 1258 / 4733 and its crossbow auto attack is 464 / 2228 of that, 37-47%). Aligning them (`RANGED_ALIGN = True` in
  `weapon_sim.py`, then `--write`; bows 0.83 .. 1.56 .. 1.07, crossbows 0.81 .. 1.56 .. 1.11 by level) takes about a third off the
  auto attacks of the Ranger, Deadeye and Beastmaster (computed: the Deadeye 1258 -> about 1100 at level 300, under the Ninja's
  1154), which then needs a class factor back (`distDamage` of the three, about 1.5 in `chaos_vocations.xml`; spells and
  throwing stars are not affected by the launcher factor). **Needs the owner's call**: align and compensate, or keep the
  ranged advantage as the Ranger line's class trait.
- **Monk fists** (attack 40 + 0.025 per level, `monk_chi_core.lua`) are 2.45x one hand at level 8, 1.39x at 30, level with it from
  50 (0.93-0.98 from 75; the class factor `meleeDamage` 1.1-1.2 is the Monk's, as the Thief's 1.2). The early fists are the
  Monk's kit (no weapon) and the fist weapons start at 42; left alone, the mid and late game is level. Needs the owner's call
  whether level 8 .. 30 should come down (`attackBase` 40 -> about 20).
- **Not weapon formula, left as class design**: `meleeDamage` / `distDamage` per vocation (Thief 1.2, Ninja 1.2, Samurai 1.3,
  Monk 1.2, Iron Sage 1.1, Berserker x1.05, Sentinel x0.9), the vocation attack speeds (Shadowfist 1300 .. Warrior 2000 ms),
  the Ninja's off-hand strike and every passive tree factor. A class's total differs from its weapon on purpose.
- **Stock item attacks by type** cannot be seen from the repository (the base `items.xml` is not committed). `weapon_sim.py
  --audit SERVER_DIR/data` prints the median attack of the installed one-handed and two-handed swords, axes, clubs and
  launchers per level band against the tier; a type that is off goes into `TYPE_FACTOR` (a multiplier per type in the
  generated config) and `--write`, the base items stay untouched. Not run: no base tree here (the audit is tested on a small
  synthetic items.xml and weapons.xml).

Effect on the class numbers above (computed from the shares measured in "Weapon (auto attack) re-measured", not measured in
game): one-handed users (Thief line, Templar line, Warrior with a shield) are unchanged; the two-handed melee auto attacks
(Berserker, Warrior and Juggernaut with two hands, the Monk with a staff) lose 5% from level 100 (1.6 -> 1.52), 9-16% below level
30 (the early game: 1.6 -> 1.34); with weapon hits 40-60% of those classes' damage, a class total drops 2-3% at level 300 and
a little more early. The Warrior's best two-handed at 300 goes 500 / 1096 -> about 475 / 1041 (1 / 5 targets). Measure again in
game with the next "Weapon (auto attack)" run; no keystone or spell number changed.

### Weapon damage and skills (2026-10-20; owner: "faça o dano das armas/auto attack escalar com as skills dos players"; computed)

**The audit** (server/README.md "Weapon damage scales with skills"): swords, axes, clubs, distance weapons and the fist already
scaled with their skill through the engine's `Weapons::getMaxWeaponDamage` (`level / 5 + (skill / 4 + 1) x attack / 3 x
1.03`; no src-patch changes it): at the typical skills below the skill term is 94% of the maximum hit at level 50, 89% at 300
and 79% at 1000, and +10 skill is +19% / +8% / +5% damage there. Wands and rods did not scale at all: a flat roll over the
weapons.xml `min .. max`. **Change:** a wand or rod hit x `(magic level + 20) / (typical magic level + 20)` (0.5 .. 2.0,
`weapon_skill_core.lua`, `weapon_skill_config.lua`); the physical weapons are unchanged.

**The table** (`python3 -I server/tools/weapon_sim.py --skills`): the mean hit of one auto attack, offensive stance, a
monster that does not defend, no class factor (`meleeDamage` / `distDamage`, passive tree and keystones multiply before and
after alike). Typical stats: skill 10 at level 1, 80 at 100, 110 at 300, 125 at 600, 140 at 1000; magic level 0 at level 8,
60 at 100, 100 at 300, 120 at 600, 140 at 1000 (the C4 measurement, `rotation_sim.py` ANCHORS). Attack: the gear sets'
tier (`install_gear_sets.py` CURVES; two-handed + 3 and the level's style factor, launchers x1.6 and their hit chance, the
Monk's fist 40 + 0.025 per level, wands the sets' mean wand damage).

| Weapon type (classes) | Level | Typical skill / magic level | Mean hit before | after | after at 0.8x the stat | after at 1.2x | before at 0.8x / 1.2x |
|---|---|---|---|---|---|---|---|
| one-handed melee (Warrior, Juggernaut, Thief line, Templar line) | 50 | 45 | 88 | 88 | 73 | 104 | 73 / 104 |
| one-handed melee (Warrior, Juggernaut, Thief line, Templar line) | 150 | 88 | 202 | 202 | 166 | 237 | 166 / 237 |
| one-handed melee (Warrior, Juggernaut, Thief line, Templar line) | 300 | 110 | 280 | 280 | 232 | 328 | 232 / 328 |
| one-handed melee (Warrior, Juggernaut, Thief line, Templar line) | 500 | 120 | 339 | 339 | 283 | 395 | 283 / 395 |
| one-handed melee (Warrior, Juggernaut, Thief line, Templar line) | 1000 | 140 | 477 | 477 | 404 | 550 | 404 / 550 |
| two-handed melee (Berserker (and any melee class with two hands)) | 50 | 45 | 143 | 143 | 118 | 167 | 118 / 167 |
| two-handed melee (Berserker (and any melee class with two hands)) | 150 | 88 | 324 | 324 | 267 | 381 | 267 / 381 |
| two-handed melee (Berserker (and any melee class with two hands)) | 300 | 110 | 448 | 448 | 371 | 526 | 371 / 526 |
| two-handed melee (Berserker (and any melee class with two hands)) | 500 | 120 | 543 | 543 | 452 | 633 | 452 / 633 |
| two-handed melee (Berserker (and any melee class with two hands)) | 1000 | 140 | 761 | 761 | 643 | 879 | 643 / 879 |
| bow / crossbow (Ranger line) | 50 | 45 | 133 | 133 | 112 | 155 | 112 / 155 |
| bow / crossbow (Ranger line) | 150 | 88 | 461 | 461 | 381 | 540 | 381 / 540 |
| bow / crossbow (Ranger line) | 300 | 110 | 630 | 630 | 526 | 733 | 526 / 733 |
| bow / crossbow (Ranger line) | 500 | 120 | 759 | 759 | 641 | 876 | 641 / 876 |
| bow / crossbow (Ranger line) | 1000 | 140 | 1068 | 1068 | 921 | 1215 | 921 / 1215 |
| fist (Monk line (no weapon)) | 50 | 45 | 91 | 91 | 76 | 107 | 76 / 107 |
| fist (Monk line (no weapon)) | 150 | 88 | 187 | 187 | 154 | 220 | 154 / 220 |
| fist (Monk line (no weapon)) | 300 | 110 | 262 | 262 | 218 | 307 | 218 / 307 |
| fist (Monk line (no weapon)) | 500 | 120 | 330 | 330 | 276 | 384 | 276 / 384 |
| fist (Monk line (no weapon)) | 1000 | 140 | 471 | 471 | 398 | 543 | 398 / 543 |
| wand / rod (Mystic line, Necromancer line) | 50 | 27 | 40 | 40 | 35 | 45 | 40 / 40 |
| wand / rod (Mystic line, Necromancer line) | 150 | 70 | 74 | 74 | 62 | 85 | 74 / 74 |
| wand / rod (Mystic line, Necromancer line) | 300 | 100 | 92 | 92 | 76 | 107 | 92 / 92 |
| wand / rod (Mystic line, Necromancer line) | 500 | 113 | 101 | 101 | 84 | 119 | 101 / 101 |
| wand / rod (Mystic line, Necromancer line) | 1000 | 140 | 118 | 118 | 97 | 139 | 118 / 118 |

At the typical stat every type deals what it dealt before (no balance jump, no class total changes); a character above the
typical skill or magic level of its level hits harder, one below it hits less, for every weapon type now. The wand rows were
flat before (the "before at 0.8x / 1.2x" column); now 0.8x the magic level is 12-18% less and 1.2x is 12-18% more, close to
the melee slope (15-18%). A Mystic or Necromancer at level 8 with magic level 0 (a new character) hits as before. Not
measured in game.

### Auto attack power (2026-10-23; owner: "auto attack nao esta escalando com a skill e lvl, esta muito fraco"; computed, not measured)

**What was wrong.** Auto attack damage per second against the single-target spell rotation of the same level
(`python3 -I server/tools/weapon_sim.py --power`; auto attack = the engine formula at the typical skill and the gear's tier
attack, style factor and hit chance, over the weapon's interval, no class factor, no tree, no crits, no armour; rotation =
`rotation_sim.py` best set of at most 5 spells, spell factors included). Melee was never weak; the launchers and the wands fall
behind from level 300 because skill and gear attack stop growing (skill 140 from level 1000, attack 65) while the spells grow
with the level.

| Kind (reference class) | Level | Auto attack per second | Rotation per second | Share before | Factor | Share after |
|---|---|---|---|---|---|---|
| melee, one hand (Warrior) | 50 | 44 | 34 | 129% | 1.00 | 129% |
| | 100 | 88 | 134 | 66% | 1.00 | 66% |
| | 300 | 140 | 336 | 42% | 1.00 | 42% |
| | 500 | 170 | 405 | 42% | 1.00 | 42% |
| | 1000 | 238 | 576 | 41% | 1.00 | 41% |
| | 2000 | 313 | 737 | 42% | 1.00 | 42% |
| bow / crossbow (Ranger) | 50 | 44 | 41 | 110% | 1.00 | 110% |
| | 100 | 134 | 117 | 115% | 1.00 | 115% |
| | 300 | 210 | 640 | 33% | 1.00 | 33% |
| | 500 | 253 | 899 | 28% | 1.07 | 30% |
| | 1000 | 356 | 1513 | 24% | 1.28 | 30% |
| | 2000 | 484 | 2581 | 19% | 1.60 | 30% |
| wand / rod (Mystic) | 50 | 20 | 105 | 19% | 1.00 | 19% |
| | 100 | 31 | 349 | 9% | 1.69 | 15% |
| | 300 | 46 | 437 | 10% | 1.69 | 18% |
| | 500 | 51 | 499 | 10% | 1.69 | 17% |
| | 1000 | 59 | 657 | 9% | 1.69 | 15% |
| | 2000 | 69 | 801 | 9% | 1.74 | 15% |
| fists and fist weapons (Monk) | 50 | 61 | 114 | 53% | 1.00 | 53% |
| | 100 | 109 | 193 | 56% | 1.00 | 56% |
| | 300 | 175 | 299 | 58% | 1.00 | 58% |
| | 500 | 220 | 370 | 59% | 1.00 | 59% |
| | 1000 | 314 | 518 | 61% | 1.00 | 61% |
| | 2000 | 381 | 614 | 62% | 1.00 | 62% |

Other classes at the same levels (unchanged): the two-handed Berserker 44-46% of its rotation (3 s swing); Thief
line 54-58% (1.6 s swing), Templar line about 50%, Monk line 58%. The factor never cuts, so below its share a kind is lifted and above
it stays as it is. Target used: **30%** (20% since O707) of the reference class's single-target rotation for the weapon classes (25-35%), **15%**
for a caster's wand (the measured tables above had the wand at 13-23% of a caster's total). The Deadeye (rotation 2168 at level
1000) ends at 21% and the Beastmaster (663; his companions are not in the model) at 69% with the Ranger's factor (54% before; 79% against 49% at
level 2000): a known side effect of one factor per weapon kind, to watch in game.

**O707 (2026-11-21, owner decision on O706, options A and B together; the tables of this section are the numbers of 2026-10-23).** The share of the weapon kinds is **20%** (was 30%: `POWER_KINDS` in `weapon_sim.py`; the Ranger's factor 1.63 -> 1.09 at 1000, 1.98 -> 1.32 at 2000, 1.00 up to 700; melee and fist were at 1.00 already and stay; the wand's 15% is unchanged) and the skill factor is clamped **0.7 .. 1.0** (was 0.7 .. 1.6): above the typical skill the engine's linear term is the whole gain (+10 skill at level 1000 is +5.6%), below it the factor still cuts. The numbers of the skill table below are the 2026-10-23 ones, with the old cap.

**The skill (2026-10-23, cap changed by O707).** `(skill / typical skill of the level) ^ 0.5`, clamped 0.7 .. 1.6, on top of the engine's linear term (melee and
launchers; a wand keeps the magic level factor). Effect at level 1000 (typical skill 140, melee, mean hit before: 477):

| Skill | Engine alone | With the skill factor |
|---|---|---|
| 110 (-21%) | -16.7% | -26.1% |
| 126 (-10%) | -7.8% | -12.5% |
| 140 (typical) | 0 | 0 |
| 150 (+7%) | +5.6% | +9.3% |
| 168 (+20%) | +15.7% | +26.7% |

Not measured in game; class factors, the passive tree, keystones and armour multiply or subtract on top as before.

### Area damage is uniform (2026-10-20; owner decision; computed with rotation_sim.py, not measured in game)

Owner: "o dano de skills AoE deve ser IGUAL em toda a area e igual ao dano single-target (sem queda por alvo/distancia);
AoE por volta do lvl 80 muito baixa vs single target." Rule: the hit of an area spell is the same on every target (no
falloff per target, per jump or by distance, no split between targets) and has no area discount (no factor below 1).
Mana, cooldowns, levels, areas and cast times unchanged. Test: `server/tests/aoe_uniform_test.lua` (failed 24 checks
before the change; scans the area scripts for factors below 1 and for a falloff, checks that Skewering Line is not under
Dawnpiercer at level 80 and that `rotation_model.csv` mirrors the scripts).

| Spell (id) | Class | Before | Now |
|---|---|---|---|
| Forked Storm (202) | Elementalist, Mystic | jumps x0.7, x0.49, x0.34 | every jump x1.0 (model 3.1 -> 4 targets) |
| Skewering Line (215) | Ranger line | 0.0195-0.0325 x power, no magic level (about half a Dawnpiercer at 80) | Dawnpiercer's hit: 0.042-0.065 x power + magic level 1.0-1.6 |
| Reaping Gyre (220) | Warrior line | x0.7 per spin | x1.0 |
| Earthbreaker (221) | Warrior line | x0.7 | x1.0 |
| Skyfall Cleave (246) | Berserker | x0.7 | x1.0 |
| Colossus Fall (225) | Warrior line | x0.77 | x1.0 |
| Briar Prison (210) | Illusionist | x0.85 | x1.0 |
| Blightswarm (207) | Mystic, Illusionist | x0.85 (the poison unchanged) | x1.0 |
| Primordial Squall (213) | Illusionist | x0.98 | x1.0 |

Base spells (`server/tools/patch_aoe_damage.py`, test `patch_aoe_damage_test.py` on LF and CRLF copies, step `spells` of
install_all.py after `patch_spell_timings.py`; formulas read from the base scripts, 2026-10-20): the area spells that were
under the single-target hit of their tier now deal that hit on every target.

| Spell (script) | Class | Before | Now (= single-target hit of the tier) |
|---|---|---|---|
| Glacier Fan (ice_wave) | Mystic, Illusionist | magic level 0.8 / 2, +5 / +12 | Frostbite: 1.4 / 2.2, +8 / +14 |
| Cinder Fan (fire_wave) | Mystic, Elementalist | 1.2 / 2, +7 / +12 | Ember Lash: 1.4 / 2.2, +8 / +14 |
| Rime Breath (chill_out), Searing Gust (scorch) | Mystic lines | 0.3 / 0.45, +2 / +3 | Bog Splatter / Static Sting: 0.4 / 0.8, +2 / +5 (level and magic level cap 20 kept) |
| Earthrend (groundshaker, 5 blocks) | Warrior line | skill x attack 0.02 / 0.03, +4 / +6 | Bonebreaker: 0.02 / 0.04, +4 / +9 |
| Sanctum Burst (divine_caldera, 5 blocks), Radiant Shard (divine_grenade) | Ranger line | magic level only (4-6.2 x ML) | never under Dawnpiercer (distance skill x attack 0.042 / 0.065, ML 1.0 / 1.6, +20 / +40), through `chaosAoeFloor` when ChaosSpell is loaded |

Vaulting Cleave (224, `knight/leaping_strike.lua`, the Knight line's single-target jump) lost its x0.7 too (owner,
2026-10-20), so the Knight line is x1.0 everywhere. Every other base area spell already dealt at least its tier's
single-target hit (Greater Glacier Fan, Tempest Fan, Pyre Torrent, Bramble Fan, the beams, Quakeburst, Shatterfrost,
Reaver's Spin, Scything Arc, Butcher's Gyre). The patch is checked against the base scripts; it refuses when a line is not
as expected.

`rotation_model.csv` and the helper's Auto rotation data (`autorotation_data.lua`, `rotation_sim.py --write`) follow.
`rotation_sim.py` got one rule (`mana_fit`): when the best set runs under the 15 s mana limit, the best set without one
of its spells that keeps the gap and the limit is taken (Skewering Line's 150 mana put the Ranger line's level 60 set at
14.8 s; mana costs unchanged). Computed, best set of at most 5 and every spell, damage per second 1 target / 5 targets,
before (HEAD) -> after (level 80 / 300 / 1000):

| Class | Level | Best set 1t | Best set 5t | Every spell 1t | Every spell 5t |
|---|---|---|---|---|---|
| Warrior | 80 | 74 -> 88 | 281 -> 338 | 34 -> 49 | 134 -> 192 |
| Warrior | 300 | 297 -> 304 | 823 -> 994 | 131 -> 184 | 476 -> 663 |
| Warrior | 1000 | 501 -> 540 | 1395 -> 1675 | 244 -> 342 | 869 -> 1212 |
| Berserker | 80 | 74 -> 88 | 281 -> 338 | 34 -> 49 | 134 -> 192 |
| Berserker | 300 | 283 -> 309 | 891 -> 1020 | 162 -> 228 | 650 -> 911 |
| Berserker | 1000 | 501 -> 547 | 1395 -> 1712 | 289 -> 407 | 1142 -> 1601 |
| Elementalist | 80 | 137 -> 137 | 590 -> 616 | 107 -> 107 | 307 -> 340 |
| Elementalist | 1000 | 681 -> 681 | 2716 -> 2716 | 673 -> 673 | 2674 -> 2773 |
| Illusionist | 80 | 409 -> 409 | 675 -> 675 | 121 -> 129 | 349 -> 385 |
| Illusionist | 300 | 537 -> 538 | 1558 -> 1562 | 500 -> 516 | 1509 -> 1586 |
| Illusionist | 1000 | 697 -> 722 | 2195 -> 2395 | 770 -> 797 | 2365 -> 2501 |
| Ranger | 80 | 71 -> 95 | 167 -> 309 | 61 -> 71 | 75 -> 95 |
| Ranger | 300 | 452 -> 512 | 799 -> 1139 | 446 -> 473 | 590 -> 644 |
| Ranger | 1000 | 1067 -> 1167 | 1803 -> 2374 | 1052 -> 1095 | 1393 -> 1480 |
| Deadeye | 300 | 559 -> 588 | 700 -> 1103 | 559 -> 583 | 700 -> 746 |
| Beastmaster | 80 | 71 -> 95 | 167 -> 309 | 61 -> 71 | 75 -> 95 |
| Beastmaster | 300 | 186 -> 246 | 533 -> 921 | 174 -> 200 | 318 -> 372 |
| Beastmaster | 1000 | 363 -> 463 | 1099 -> 1756 | 376 -> 420 | 717 -> 804 |

Where a best-set number drops (Mystic 1000 1t 718 -> 577) no spell got weaker: the kit the 95% rule measures against got
stronger, so the picker takes another set of 5. The "every spell" columns are the like-for-like numbers.

**Not changed**
- The pack tools (`_packtools.lua`, Iaido Sweep in `_blades.lua`) hit the spell's target with the class filler and the
  rest of the pack with 1.5-2.5x that: a deliberate pack-farming design (owner, 2026-10-20: stays), `blades_test.lua`
  asserts it. Fan of Knives and Blade Flurry are already uniform.
- Sanctified Ground, Consecration and the other pulse spells: the pulses add up to one hit; no split between targets.

### Tautstring (2026-10-20; owner decision after the beta report "the auto attack stops"; computed, not measured in game)

The stock Sharpshooter (Hawkeye, `utito tempo san` / `vyr ira sol`, id 135, level 60, 450 mana) is retired
(`tools/retire_cure_spells.py`, server/README.md "Hawkeye retired, Tautstring"): +50% distance skill for 10 s, cooldown 2 s,
support group 10 s and the healing group 10 s, and a 70% slow on the caster for the whole time. Kept up by the helper it
was +50% at all times, paid with no healing spells and the slow; the slow is the likely reason the bow stopped.

Tautstring (id 135, `vyr sag`, level 60, 300 mana, cooldown 30 s, support group 2 s): +25% distance skill
(`SKILL_DISTANCEPERCENT` 125) for 12 s. Measured against the other fight buffs:

| Buff | Class | Level | Mana | Effect | Uptime | Mean gain | Price |
|---|---|---|---|---|---|---|---|
| Red Frenzy | W, J, B | 100 | 300 | +30% melee skill, 12 s / 40 s | 30% | +9% melee skill | -30% shielding while it runs |
| Banner Call | all | 60 | 250 | +10% melee / distance / magic, 12 s / 35 s | 34% | +3.4% | - |
| Tautstring | R, D, BM | 60 | 300 | +25% distance skill, 12 s / 30 s | 40% | +10% distance skill | - |
| Hawkeye (retired) | R, D, BM | 60 | 450 | +50% distance skill, 10 s / 10 s | 100% | +50% | no healing spells, 70% slow |

Distance weapon damage grows about linearly with the skill (the level term is level / 5), so +25% skill is about +20-24%
weapon damage while it runs (Dawnpiercer and the other distance-skill spells gain the same share of their skill part),
about +9% over a fight: the same as Red Frenzy's mean for the Warrior line and without its shielding price. 300 mana is
a third of a level 60 Ranger's pool (about 900), 10 mana a second over its cooldown. The Banner Call stacks with it (own
sub ids 71003 / 71072). Not measured in game; `server/tests/tautstring_test.lua` checks the cast on a mocked player.

### Ironhold and Wildstride (2026-10-20; owner: "pode trocar essas duas também"; computed, not measured in game)

The stock Protector (Bulwark, `utamo tempo` / `tor ira`, id 132, Warrior line, level 55, 200 mana, cooldown 2 s) and Swift
Foot (Windrunner, `utamo tempo san` / `tor ira sol`, id 134, Ranger line, level 55, 400 mana, cooldown 2 s) are retired
(`tools/retire_cure_spells.py`, server/README.md "Bulwark and Windrunner retired, Ironhold and Wildstride"). Protector:
+120% shielding for 13 s; Swift Foot: haste 0.8 x speed - 64 for 10 s. Both add `CONDITION_PACIFIED` for 10 s (no auto
attack, no attack spell) and a 10 s attack group cooldown. Kept up by the helper (Protector was an Auto setup timer), the
Warrior had +120% shielding and no attacks at all.

Ironhold (id 132, `tor brak`, W / J / B, level 55, 200 mana, cooldown 30 s, support group 2 s): +40% shielding
(`SKILL_SHIELDPERCENT` 140) for 12 s, sub id 71073. Wildstride (id 134, `ruan vert`, R / D / BM, level 55, 150 mana,
cooldown 30 s, support group 2 s): haste 0.5 x speed - 40 for 12 s, sub id 71074, so it adds to the Haste the helper's
Tools tab keeps up (0.3 x speed - 24): together 0.8 x speed - 64, Swift Foot's number, for 12 s of every 30.

| Buff | Class | Level | Mana | Effect | Uptime | Mean gain | Price |
|---|---|---|---|---|---|---|---|
| Iron Will (Iron Bellow) | W, J | 120 | 200 | -25% damage taken, +15% shielding, 8 s / 20 s | 40% | -10% damage taken, +6% shielding | a taunt with it |
| Red Frenzy | W, J, B | 100 | 300 | +30% melee skill, -30% shielding, 12 s / 40 s | 30% | +9% melee skill | -9% shielding |
| Ironhold | W, J, B | 55 | 200 | +40% shielding, 12 s / 30 s | 40% | +16% shielding | - |
| Bulwark (retired) | W, J, B | 55 | 200 | +120% shielding, 13 s / 2 s | 100% | +120% shielding | no attacks while it ran |
| Wildstride | R, D, BM | 55 | 150 | +0.5 x speed, 12 s / 30 s | 40% | +0.2 x speed | - |
| Windrunner (retired) | R, D, BM | 55 | 400 | +0.8 x speed, 10 s / 2 s | 100% | +0.8 x speed | no attacks while it ran |

Shielding: the skill counts x1.4 while Ironhold runs (block chance and defence follow the skill). Red Frenzy's -30% runs
on top of it (own sub ids 71002 / 71073: +10% net), so the two can be cast together. Speed (engine base speed 220 + 2 per
level, 328 at level 55): Haste alone about 400, Haste and Wildstride about 525 for 12 s, Strong Haste (which the Ranger
line lacks) about 500, the retired Swift Foot 526 (it replaced the Haste). 150 mana is about a sixth of a level 55
Ranger's pool, 5 mana a second over its cooldown. Neither is measured in game;
`server/tests/ironhold_wildstride_test.lua` checks both casts on a mocked player.

### Spell cap (2026-10-20; owner: "mysthic tem magias demais. abaixe pra 15"; computed with rotation_sim.py, not measured in game)

Every class keeps at most 15 spells of its own (docs/CLASSES.md "Spell cap": kits, counts, what each class dropped;
server/README.md "Spell cap": the install tool). The best attack set of at most 5 (`rotation_sim.py --report`, 1 target
and the 5-dummy pack, damage per second of spells only) before and after, at levels 100 / 300 / 1000; every row not
listed is unchanged (Warrior, Juggernaut, Ranger, Deadeye, the Thief, Monk, Necromancer and Templar lines):

| Class | Level | 1 target before -> after | 5 targets before -> after | gap | set after |
|---|---|---|---|---|---|
| Berserker | 1000 | 527 -> 568 (+8%) | 1951 -> 1866 (-4%) | 2.0 -> 4.0 | Rampage Leap > Skyfall Cleave > Reaping Gyre > Butcher's Gyre > Headsman's Hurl |
| Beastmaster | 100 | 130 -> 130 (+0%) | 469 -> 437 (-7%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Dawnpiercer |
| Beastmaster | 300 | 246 -> 246 (+0%) | 921 -> 833 (-9%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Dawnpiercer |
| Beastmaster | 1000 | 483 -> 483 (+0%) | 1690 -> 1619 (-4%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Pack Frenzy > Dawnpiercer |
| Mystic | 300 | 516 -> 502 (-3%) | 1423 -> 1442 (+1%) | 2.0 -> 2.0 | Falling Pyre > Briar Prison > Arcane Ripple > Shattered Psyche > Bewitching Hex |
| Mystic | 1000 | 577 -> 682 (+18%) | 2413 -> 2506 (+4%) | 2.0 -> 2.0 | Falling Pyre > Briar Prison > Blightswarm > Arcane Ripple > Shattered Psyche |
| Elementalist | 100 | 168 -> 166 (-1%) | 752 -> 734 (-2%) | 4.0 -> 2.0 | Tempest Fan > Rime Bloom > Forked Storm > Pyre Torrent |
| Illusionist | 1000 | 722 -> 753 (+4%) | 2395 -> 2090 (-13%) | 4.0 -> 2.0 | Tear in the Weave > Nightburst > Arcane Ripple > Shattered Psyche > Bewitching Hex |

- Beastmaster: Radiant Shard and Skewering Line went (its 15 are the Ranger kit plus the companion spells): -4 to -9% on
  the pack, one target unchanged.
- Mystic at 1000: Briar Prison (from the Illusionist) and Blightswarm replace the retired Quakeburst and Bramble Fan:
  +18% on one target, +4% on the pack.
- Illusionist at 1000: Briar Prison moved to the Mystic; Bewitching Hex takes its place: -13% on the pack, +4% on one
  target, the gap 4 s -> 2 s. Its role is the healer.
- Berserker at 1000: with the retired stock spells out of the 10 candidates the search tries, it finds Skyfall Cleave
  and Headsman's Hurl in place of Colossus Fall and Scything Arc (score = 1 target + 0.25 x pack: 1015 -> 1034); the
  4 s gap is Headsman's Hurl's 4 s attack group lock, as the Warrior line already had at 300.
- Elementalist at 100: Infernal Heart (retired) left the set: -1 / -2%, the gap 4 s -> 2 s (its 4 s group lock is gone).
- Mana runway (`rotation_sim.py --mana --check`): every class still runs 15 s or more at levels 8-300.

### Cooldown ladder (2026-10-20; owner: "faça todas as magias de ataque terem 2s de diferença ... da mais fraca pra mais forte"; computed with rotation_sim.py, not measured in game)

The rule and the ladder of every class: docs/CLASSES.md "Cooldown ladder" (`rotation_sim.py --ladder`). Every attack
spell's cooldown was its rung x 2 s (since O176 the ladder is 2, 4, 6, 7 ... 13 s, see "Shorter cooldowns for the
strongest spells"); the group cooldown 2 s everywhere; damage per cast unchanged. 58 spells changed
(seconds, before -> after):

Primordial Squall 35 -> 8; Pack Frenzy 20 -> 6; Consecration 20 -> 6; Glacial Doom 60 -> 20; Judgement 12 -> 4; Tear in
the Weave 40 -> 14; Doomtide 45 -> 18; Nightburst 25 -> 10; Radiant Shard 26 -> 12; Colossus Fall 30 -> 14; Shuriken
Tempest 30 -> 14; Feral Command 8 -> 4; Rime Bloom 8 -> 4; Withering Curse 8 -> 4; Bone Offering 12 -> 6; Sanctified
Ground 8 -> 4; Shield Wave 8 -> 4; Frozen Crypt 30 -> 16; Blessed Earth 24 -> 14; Anvil Fall 20 -> 12; Scything Arc 6 ->
4; Vaulting Cleave 12 -> 8; Hail of Dawn 24 -> 16; Twin Verdict 24 -> 16; Corpse Explosion 6 -> 4; Falling Pyre 20 ->
14; Briar Prison 14 -> 10; Blightswarm 8 -> 6; Life Siphon 8 -> 6; Whirling Heel 8 -> 6; Shadow Ricochet 8 -> 6; Iron
Chain 8 -> 6; Purging Nova 8 -> 6; Rampage Leap 18 -> 14; Earthbreaker 10 -> 8; Shuriken Barrage 10 -> 8; Headsman's
Hurl 18 -> 16; Forked Storm 7 -> 8; Shadowfist Flurry 12 -> 14; Iaijutsu 10 -> 12; Skewering Line 8 -> 10; Blade Flurry
8 -> 10; Iron Palm 8 -> 10; Soul Rot 6 -> 8; Bewitching Hex 4 -> 6; Tempest Fan 8 -> 12; Shadow Step 8 -> 12; Fan of
Knives 6 -> 10; Umbral Stride 8 -> 14; Butcher's Gyre 6 -> 12; Snare Trap 2 -> 4; Dawnpiercer 3 -> 6; Sanctum Burst 4 ->
8; Witchfire Bolt 4 -> 8; Shattered Psyche 6 -> 12; Sundering Palm 6 -> 12; Pressure Points 4 -> 8; Seeker Mine 2 -> 6.

Two base scripts set their own cooldown condition after the cast (`patch_spell_timings.py` `SCRIPT_COOLDOWNS` now writes
the csv cooldown into them): Radiant Shard had 26 s hard-coded, Headsman's Hurl `(18000 * 1000)` ms, five hours, next to
its 18 s in `spells.xml` (the engine keeps the longer of two cooldown conditions of one spell, so the throw was most
likely once per five hours in game; not checked live).

The best set of at most 5 (`rotation_sim.py --report`: 1 target and the 5-dummy pack, spell damage per second) before
(after the 15-spell cap) and after the ladder:

| Class | Level | 1 target before -> after | 5 targets before -> after | gap | set after |
|---|---|---|---|---|---|
| Warrior | 100 | 144 -> 134 (-7%) | 534 -> 502 (-6%) | 2.0 -> 2.0 | Butcher's Gyre > Earthbreaker > Reaping Gyre > Scything Arc > Bonebreaker |
| Warrior | 300 | 304 -> 336 (+11%) | 994 -> 1197 (+20%) | 4.0 -> 2.0 | Colossus Fall > Earthbreaker > Scything Arc > Headsman's Hurl > Vaulting Cleave |
| Warrior | 1000 | 540 -> 576 (+7%) | 1674 -> 2066 (+23%) | 4.0 -> 4.0 | Colossus Fall > Earthbreaker > Reaping Gyre > Scything Arc > Headsman's Hurl |
| Juggernaut | 100 | 144 -> 134 (-7%) | 534 -> 502 (-6%) | 2.0 -> 2.0 | Butcher's Gyre > Earthbreaker > Reaping Gyre > Scything Arc > Bonebreaker |
| Juggernaut | 300 | 304 -> 329 (+8%) | 994 -> 1176 (+18%) | 4.0 -> 4.0 | Colossus Fall > Earthbreaker > Reaping Gyre > Scything Arc > Headsman's Hurl |
| Juggernaut | 1000 | 516 -> 567 (+10%) | 1887 -> 2292 (+21%) | 2.0 -> 4.0 | Colossus Fall > Anvil Fall > Earthbreaker > Scything Arc > Headsman's Hurl |
| Berserker | 100 | 149 -> 137 (-8%) | 605 -> 541 (-11%) | 2.0 -> 2.0 | Butcher's Gyre > Skyfall Cleave > Earthbreaker > Scything Arc > Bonebreaker |
| Berserker | 300 | 309 -> 326 (+5%) | 1020 -> 1302 (+28%) | 4.0 -> 4.0 | Colossus Fall > Skyfall Cleave > Earthbreaker > Scything Arc > Headsman's Hurl |
| Berserker | 1000 | 568 -> 575 (+1%) | 1866 -> 2335 (+25%) | 4.0 -> 4.0 | Colossus Fall > Rampage Leap > Earthbreaker > Scything Arc > Headsman's Hurl |
| Ranger | 100 | 130 -> 117 (-10%) | 469 -> 361 (-23%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Skewering Line > Dawnpiercer > Phantom Javelin |
| Ranger | 300 | 512 -> 640 (+25%) | 1139 -> 1076 (-6%) | 2.0 -> 4.0 | Radiant Shard > Sanctum Burst > Hail of Dawn > Skewering Line > Dawnpiercer |
| Ranger | 1000 | 1167 -> 1513 (+30%) | 2374 -> 2300 (-3%) | 2.0 -> 4.0 | Radiant Shard > Sanctum Burst > Hail of Dawn > Skewering Line > Dawnpiercer |
| Deadeye | 100 | 130 -> 117 (-10%) | 469 -> 361 (-23%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Skewering Line > Dawnpiercer > Phantom Javelin |
| Deadeye | 300 | 588 -> 711 (+21%) | 1103 -> 952 (-14%) | 2.0 -> 6.0 | Blessed Earth > Hail of Dawn > Final Verdict > Skewering Line > Dawnpiercer |
| Deadeye | 1000 | 1553 -> 2168 (+40%) | 2412 -> 2666 (+11%) | 2.0 -> 6.0 | Blessed Earth > Hail of Dawn > Twin Verdict > Final Verdict > Dawnpiercer |
| Beastmaster | 100 | 130 -> 102 (-22%) | 437 -> 322 (-26%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Dawnpiercer > Phantom Javelin |
| Beastmaster | 300 | 246 -> 194 (-21%) | 833 -> 633 (-24%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Dawnpiercer > Phantom Javelin |
| Beastmaster | 1000 | 483 -> 530 (+10%) | 1619 -> 1458 (-10%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Pack Frenzy > Dawnpiercer > Feral Command |
| Mystic | 100 | 427 -> 349 (-18%) | 750 -> 821 (+10%) | 2.0 -> 2.0 | Blightswarm > Arcane Ripple > Bewitching Hex |
| Mystic | 300 | 502 -> 436 (-13%) | 1442 -> 1760 (+22%) | 2.0 -> 2.0 | Falling Pyre > Briar Prison > Blightswarm > Arcane Ripple > Bewitching Hex |
| Mystic | 1000 | 682 -> 657 (-4%) | 2506 -> 2735 (+9%) | 2.0 -> 4.0 | Falling Pyre > Briar Prison > Blightswarm > Arcane Ripple > Shattered Psyche |
| Elementalist | 100 | 166 -> 161 (-3%) | 734 -> 727 (-1%) | 2.0 -> 2.0 | Tempest Fan > Forked Storm > Rime Bloom > Pyre Torrent |
| Elementalist | 300 | 431 -> 543 (+26%) | 1719 -> 2714 (+58%) | 2.0 -> 2.0 | Doomtide > Frozen Crypt > Falling Pyre > Rime Bloom > Pyre Torrent |
| Elementalist | 1000 | 709 -> 982 (+39%) | 2715 -> 4909 (+81%) | 2.0 -> 2.0 | Glacial Doom > Doomtide > Frozen Crypt > Rime Bloom > Pyre Torrent |
| Illusionist | 100 | 427 -> 269 (-37%) | 750 -> 591 (-21%) | 2.0 -> 2.0 | Arcane Ripple > Bewitching Hex > Kindling Spark |
| Illusionist | 300 | 538 -> 611 (+14%) | 1562 -> 2558 (+64%) | 2.0 -> 2.0 | Tear in the Weave > Nightburst > Primordial Squall > Arcane Ripple > Shattered Psyche |
| Illusionist | 1000 | 753 -> 925 (+23%) | 2090 -> 3890 (+86%) | 2.0 -> 2.0 | Tear in the Weave > Nightburst > Primordial Squall > Arcane Ripple > Shattered Psyche |
| Thief | 100 | 189 -> 189 (+0%) | 567 -> 491 (-13%) | 2.0 -> 2.0 | Blade Flurry > Fan of Knives > Shuriken Toss |
| Thief | 300 | 321 -> 321 (+0%) | 964 -> 836 (-13%) | 2.0 -> 2.0 | Blade Flurry > Fan of Knives > Shuriken Toss |
| Thief | 1000 | 546 -> 546 (+0%) | 1639 -> 1420 (-13%) | 2.0 -> 2.0 | Blade Flurry > Fan of Knives > Shuriken Toss |
| Ninja | 100 | 220 -> 210 (-5%) | 409 -> 361 (-12%) | 2.0 -> 2.0 | Blade Flurry > Shadow Step > Shuriken Toss |
| Ninja | 300 | 387 -> 381 (-2%) | 894 -> 887 (-1%) | 2.0 -> 2.0 | Blade Flurry > Shuriken Barrage > Shadow Step > Shuriken Toss |
| Ninja | 1000 | 667 -> 678 (+2%) | 2010 -> 2623 (+31%) | 2.0 -> 2.0 | Shuriken Tempest > Blade Flurry > Shuriken Barrage > Shadow Step > Shuriken Toss |
| Samurai | 100 | 189 -> 189 (+0%) | 378 -> 340 (-10%) | 2.0 -> 2.0 | Blade Flurry > Shuriken Toss |
| Samurai | 300 | 439 -> 432 (-2%) | 1336 -> 1150 (-14%) | 2.0 -> 2.0 | Blade Flurry > Iaido Sweep > Iaijutsu > Shuriken Toss |
| Samurai | 1000 | 716 -> 707 (-1%) | 2189 -> 1885 (-14%) | 2.0 -> 2.0 | Blade Flurry > Iaido Sweep > Iaijutsu > Shuriken Toss |
| Necromancer | 100 | 123 -> 158 (+28%) | 574 -> 598 (+4%) | 2.0 -> 2.0 | Withering Curse > Bone Shrapnel |
| Necromancer | 300 | 234 -> 319 (+36%) | 1003 -> 1069 (+7%) | 2.0 -> 2.0 | Withering Curse > Bone Shrapnel |
| Necromancer | 1000 | 508 -> 755 (+48%) | 1851 -> 2065 (+12%) | 2.0 -> 2.0 | Withering Curse > Bone Shrapnel |
| Lich | 100 | 262 -> 342 (+31%) | 342 -> 411 (+20%) | 2.0 -> 2.0 | Withering Curse > Soul Rot > Bone Spear |
| Lich | 300 | 552 -> 734 (+33%) | 670 -> 833 (+24%) | 2.0 -> 2.0 | Withering Curse > Soul Rot > Life Siphon |
| Lich | 1000 | 1175 -> 1671 (+42%) | 1392 -> 1855 (+33%) | 2.0 -> 2.0 | Withering Curse > Soul Rot > Life Siphon |
| Bone Lord | 100 | 123 -> 158 (+28%) | 156 -> 180 (+15%) | 2.0 -> 2.0 | Withering Curse > Bone Spear |
| Bone Lord | 300 | 323 -> 451 (+40%) | 820 -> 1150 (+40%) | 2.0 -> 2.0 | Withering Curse > Bone Offering > Bone Spear |
| Bone Lord | 1000 | 706 -> 1051 (+49%) | 1748 -> 2533 (+45%) | 2.0 -> 2.0 | Withering Curse > Bone Offering > Bone Spear |
| Monk | 100 | 214 -> 193 (-10%) | 802 -> 742 (-7%) | 2.0 -> 2.0 | Whirling Heel > Palm Shockwave > Sundering Palm > Ashen Fist |
| Monk | 300 | 330 -> 299 (-9%) | 1259 -> 1165 (-7%) | 2.0 -> 2.0 | Whirling Heel > Palm Shockwave > Sundering Palm > Ashen Fist |
| Monk | 1000 | 566 -> 518 (-8%) | 2243 -> 2075 (-7%) | 2.0 -> 2.0 | Whirling Heel > Palm Shockwave > Sundering Palm > Ashen Fist |
| Shadowfist | 100 | 163 -> 193 (+19%) | 530 -> 687 (+30%) | 2.0 -> 2.0 | Pressure Points > Whirling Heel > Palm Shockwave > Sundering Palm |
| Shadowfist | 300 | 254 -> 248 (-3%) | 926 -> 1297 (+40%) | 2.0 -> 2.0 | Pressure Points > Shadow Ricochet > Whirling Heel > Palm Shockwave |
| Shadowfist | 1000 | 450 -> 686 (+53%) | 1652 -> 2243 (+36%) | 2.0 -> 2.0 | Pressure Points > Shadow Ricochet > Palm Shockwave > Shadowfist Flurry > Sundering Palm |
| Iron Sage | 100 | 214 -> 193 (-10%) | 802 -> 742 (-7%) | 2.0 -> 2.0 | Whirling Heel > Palm Shockwave > Sundering Palm > Ashen Fist |
| Iron Sage | 300 | 241 -> 259 (+7%) | 1573 -> 1532 (-3%) | 2.0 -> 2.0 | Whirling Heel > Iron Chain > Palm Shockwave |
| Iron Sage | 1000 | 428 -> 456 (+6%) | 2842 -> 2752 (-3%) | 2.0 -> 2.0 | Whirling Heel > Iron Chain > Palm Shockwave |
| Templar | 100 | 185 -> 259 (+40%) | 755 -> 1396 (+85%) | 2.0 -> 2.0 | Consecration > Sanctified Ground > Radiant Smite |
| Templar | 300 | 318 -> 456 (+44%) | 1305 -> 2454 (+88%) | 2.0 -> 2.0 | Consecration > Sanctified Ground > Radiant Smite |
| Templar | 1000 | 532 -> 807 (+52%) | 2203 -> 4309 (+96%) | 2.0 -> 2.0 | Consecration > Sanctified Ground > Radiant Smite |
| Inquisitor | 100 | 192 -> 257 (+34%) | 381 -> 885 (+132%) | 2.0 -> 2.0 | Consecration > Radiant Smite |
| Inquisitor | 300 | 391 -> 489 (+25%) | 1035 -> 1720 (+66%) | 2.0 -> 2.0 | Judgement > Consecration > Purging Nova |
| Inquisitor | 1000 | 654 -> 850 (+30%) | 1785 -> 3060 (+71%) | 2.0 -> 2.0 | Judgement > Consecration > Purging Nova |
| Sentinel | 100 | 185 -> 259 (+40%) | 373 -> 887 (+138%) | 2.0 -> 2.0 | Consecration > Radiant Smite |
| Sentinel | 300 | 318 -> 456 (+44%) | 1176 -> 2282 (+94%) | 2.0 -> 2.0 | Consecration > Shield Wave > Radiant Smite |
| Sentinel | 1000 | 532 -> 807 (+52%) | 1996 -> 4033 (+102%) | 2.0 -> 2.0 | Consecration > Shield Wave > Radiant Smite |

Score (1 target + 0.25 x the pack, what the presets are chosen by) and the factor on the class's spell damage that would
bring it back to before the ladder:

| Class | score 300 before -> after | score 1000 before -> after | factor 300 / 1000 |
|---|---|---|---|
| Warrior | 552 -> 635 (+15%) | 958 -> 1092 (+14%) | x0.87 / x0.88 |
| Juggernaut | 552 -> 623 (+13%) | 988 -> 1140 (+15%) | x0.89 / x0.87 |
| Berserker | 564 -> 652 (+16%) | 1034 -> 1159 (+12%) | x0.87 / x0.89 |
| Ranger | 797 -> 909 (+14%) | 1760 -> 2088 (+19%) | x0.88 / x0.84 |
| Deadeye | 864 -> 949 (+10%) | 2156 -> 2834 (+31%) | x0.91 / x0.76 |
| Beastmaster | 454 -> 352 (-22%) | 888 -> 894 (+1%) | x1.29 / x0.99 |
| Mystic | 862 -> 876 (+2%) | 1308 -> 1341 (+2%) | x0.98 / x0.98 |
| Elementalist | 861 -> 1222 (+42%) | 1388 -> 2209 (+59%) | x0.70 / x0.63 |
| Illusionist | 928 -> 1250 (+35%) | 1276 -> 1898 (+49%) | x0.74 / x0.67 |
| Thief | 562 -> 530 (-6%) | 956 -> 901 (-6%) | x1.06 / x1.06 |
| Ninja | 610 -> 603 (-1%) | 1170 -> 1334 (+14%) | x1.01 / x0.88 |
| Samurai | 773 -> 720 (-7%) | 1263 -> 1178 (-7%) | x1.07 / x1.07 |
| Necromancer | 485 -> 586 (+21%) | 971 -> 1271 (+31%) | x0.83 / x0.76 |
| Lich | 720 -> 942 (+31%) | 1523 -> 2135 (+40%) | x0.76 / x0.71 |
| Bone Lord | 528 -> 738 (+40%) | 1143 -> 1684 (+47%) | x0.71 / x0.68 |
| Monk | 645 -> 590 (-8%) | 1127 -> 1037 (-8%) | x1.09 / x1.09 |
| Shadowfist | 486 -> 572 (+18%) | 863 -> 1247 (+44%) | x0.85 / x0.69 |
| Iron Sage | 634 -> 642 (+1%) | 1138 -> 1144 (+0%) | x0.99 / x1.00 |
| Templar | 644 -> 1070 (+66%) | 1083 -> 1884 (+74%) | x0.60 / x0.57 |
| Inquisitor | 650 -> 919 (+41%) | 1100 -> 1615 (+47%) | x0.71 / x0.68 |
| Sentinel | 612 -> 1026 (+68%) | 1031 -> 1815 (+76%) | x0.60 / x0.57 |

- The balance targets still hold at 1000: the Deadeye has the best single target (2168), the Elementalist the best pack
  damage (4909; the Templar 4309 next).
- Proposals (applied the same day by the owner's decision: "Class spell factor" below): the long ultimates got the
  biggest cut (Primordial Squall 35 -> 8 s, Glacial Doom 60 -> 20, Tear in the Weave 40 -> 14, Doomtide 45 -> 18, Consecration 20 -> 6, Judgement 12 -> 4), so the classes
  built on them gain most: the Templar line (+41 to +76%), the Elementalist and Illusionist (+35 to +59%), the
  Necromancer line (+21 to +47%), the Shadowfist at 1000 (+44%). A class-wide factor on spell damage keeps the ladder
  order (the order is by damage per cast): Templar and Sentinel x0.6, Inquisitor x0.7, Elementalist and Illusionist
  x0.65-0.7, Lich and Bone Lord x0.7, Necromancer x0.8, Shadowfist x0.7 from level 150; the Beastmaster (-22% at 300)
  x1.25. Scaling single spells by new / old cooldown instead would keep each spell's damage per second but turn the
  ladder upside down (a weaker cast with a longer cooldown).
- Gaps: the presets are not held to 2 s since 2026-10-17 (owner: "the 2 s rule is gone"); with the first spell at 2 s a
  2 s filler is always in the kit. Sets with a 4-6 s gap at 300-1000: Warrior 1000, Juggernaut 300 / 1000, Berserker
  300 / 1000, Ranger 300 / 1000, Deadeye 300 / 1000, Mystic 1000 (the search prefers more damage over the filler).
- Mana runway (`rotation_sim.py --mana --check`): every class still runs 15 s or more at levels 8-300.

### Class spell factor (2026-10-20; owner decision on the cooldown ladder proposals; computed with rotation_sim.py, not measured in game)

(Retuned 2026-10-23 with the attack kit: the table in "Attack spell parity" below replaces the numbers in this paragraph.)
A factor on every spell hit of a class (`data/scripts/chaos/spell_factor_config.lua`, by vocation id): Templar and
Sentinel x0.6, Inquisitor, Elementalist, Illusionist, Lich, Bone Lord and Shadowfist x0.7, Necromancer x0.8, Beastmaster
x1.25; every other class 1. The server applies it to damage with origin ORIGIN_SPELL (server/README.md "Class spell
factor": what it leaves alone); `rotation_sim.py` multiplies every spell of the class by the same table, so the presets,
`--report` and `--check` use it. One factor per class keeps the cooldown ladder's order. The presets did not change.

The best set of at most 5 (spell damage per second, 1 target and the 5-dummy pack) before and after the factor:

| Class | Level | 1 target before -> after | 5 targets before -> after | gap | set after |
|---|---|---|---|---|---|
| Warrior | 300 | 336 -> 336 (+0%) | 1197 -> 1197 (+0%) | 2.0 -> 2.0 | Colossus Fall > Earthbreaker > Scything Arc > Headsman's Hurl > Vaulting Cleave |
| Warrior | 1000 | 576 -> 576 (+0%) | 2066 -> 2066 (+0%) | 4.0 -> 4.0 | Colossus Fall > Earthbreaker > Reaping Gyre > Scything Arc > Headsman's Hurl |
| Juggernaut | 300 | 329 -> 329 (+0%) | 1176 -> 1176 (+0%) | 4.0 -> 4.0 | Colossus Fall > Earthbreaker > Reaping Gyre > Scything Arc > Headsman's Hurl |
| Juggernaut | 1000 | 567 -> 567 (+0%) | 2292 -> 2292 (+0%) | 4.0 -> 4.0 | Colossus Fall > Anvil Fall > Earthbreaker > Scything Arc > Headsman's Hurl |
| Berserker | 300 | 326 -> 326 (+0%) | 1302 -> 1302 (+0%) | 4.0 -> 4.0 | Colossus Fall > Skyfall Cleave > Earthbreaker > Scything Arc > Headsman's Hurl |
| Berserker | 1000 | 575 -> 575 (+0%) | 2335 -> 2335 (+0%) | 4.0 -> 4.0 | Colossus Fall > Rampage Leap > Earthbreaker > Scything Arc > Headsman's Hurl |
| Ranger | 300 | 640 -> 640 (+0%) | 1076 -> 1076 (+0%) | 4.0 -> 4.0 | Radiant Shard > Sanctum Burst > Hail of Dawn > Skewering Line > Dawnpiercer |
| Ranger | 1000 | 1513 -> 1513 (+0%) | 2300 -> 2300 (+0%) | 4.0 -> 4.0 | Radiant Shard > Sanctum Burst > Hail of Dawn > Skewering Line > Dawnpiercer |
| Deadeye | 300 | 711 -> 711 (+0%) | 952 -> 952 (+0%) | 6.0 -> 6.0 | Blessed Earth > Hail of Dawn > Final Verdict > Skewering Line > Dawnpiercer |
| Deadeye | 1000 | 2168 -> 2168 (+0%) | 2666 -> 2666 (+0%) | 6.0 -> 6.0 | Blessed Earth > Hail of Dawn > Twin Verdict > Final Verdict > Dawnpiercer |
| Beastmaster | 300 | 194 -> 242 (+25%) | 633 -> 791 (+25%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Dawnpiercer > Phantom Javelin |
| Beastmaster | 1000 | 530 -> 663 (+25%) | 1458 -> 1823 (+25%) | 2.0 -> 2.0 | Blessed Earth > Sanctum Burst > Pack Frenzy > Dawnpiercer > Feral Command |
| Mystic | 300 | 436 -> 436 (+0%) | 1760 -> 1760 (+0%) | 2.0 -> 2.0 | Falling Pyre > Briar Prison > Blightswarm > Arcane Ripple > Bewitching Hex |
| Mystic | 1000 | 657 -> 657 (+0%) | 2735 -> 2735 (+0%) | 4.0 -> 4.0 | Falling Pyre > Briar Prison > Blightswarm > Arcane Ripple > Shattered Psyche |
| Elementalist | 300 | 543 -> 380 (-30%) | 2714 -> 1900 (-30%) | 2.0 -> 2.0 | Doomtide > Frozen Crypt > Falling Pyre > Rime Bloom > Pyre Torrent |
| Elementalist | 1000 | 982 -> 687 (-30%) | 4909 -> 3436 (-30%) | 2.0 -> 2.0 | Glacial Doom > Doomtide > Frozen Crypt > Rime Bloom > Pyre Torrent |
| Illusionist | 300 | 611 -> 428 (-30%) | 2558 -> 1791 (-30%) | 2.0 -> 2.0 | Tear in the Weave > Nightburst > Primordial Squall > Arcane Ripple > Shattered Psyche |
| Illusionist | 1000 | 925 -> 648 (-30%) | 3890 -> 2723 (-30%) | 2.0 -> 2.0 | Tear in the Weave > Nightburst > Primordial Squall > Arcane Ripple > Shattered Psyche |
| Thief | 300 | 321 -> 321 (+0%) | 836 -> 836 (+0%) | 2.0 -> 2.0 | Blade Flurry > Fan of Knives > Shuriken Toss |
| Thief | 1000 | 546 -> 546 (+0%) | 1420 -> 1420 (+0%) | 2.0 -> 2.0 | Blade Flurry > Fan of Knives > Shuriken Toss |
| Ninja | 300 | 381 -> 381 (+0%) | 887 -> 887 (+0%) | 2.0 -> 2.0 | Blade Flurry > Shuriken Barrage > Shadow Step > Shuriken Toss |
| Ninja | 1000 | 678 -> 678 (+0%) | 2623 -> 2623 (+0%) | 2.0 -> 2.0 | Shuriken Tempest > Blade Flurry > Shuriken Barrage > Shadow Step > Shuriken Toss |
| Samurai | 300 | 432 -> 432 (+0%) | 1150 -> 1150 (+0%) | 2.0 -> 2.0 | Blade Flurry > Iaido Sweep > Iaijutsu > Shuriken Toss |
| Samurai | 1000 | 707 -> 707 (+0%) | 1885 -> 1885 (+0%) | 2.0 -> 2.0 | Blade Flurry > Iaido Sweep > Iaijutsu > Shuriken Toss |
| Necromancer | 300 | 319 -> 255 (-20%) | 1069 -> 855 (-20%) | 2.0 -> 2.0 | Withering Curse > Bone Shrapnel |
| Necromancer | 1000 | 755 -> 604 (-20%) | 2065 -> 1652 (-20%) | 2.0 -> 2.0 | Withering Curse > Bone Shrapnel |
| Lich | 300 | 734 -> 514 (-30%) | 833 -> 583 (-30%) | 2.0 -> 2.0 | Withering Curse > Soul Rot > Life Siphon |
| Lich | 1000 | 1671 -> 1170 (-30%) | 1855 -> 1298 (-30%) | 2.0 -> 2.0 | Withering Curse > Soul Rot > Life Siphon |
| Bone Lord | 300 | 451 -> 316 (-30%) | 1150 -> 805 (-30%) | 2.0 -> 2.0 | Withering Curse > Bone Offering > Bone Spear |
| Bone Lord | 1000 | 1051 -> 736 (-30%) | 2533 -> 1773 (-30%) | 2.0 -> 2.0 | Withering Curse > Bone Offering > Bone Spear |
| Monk | 300 | 299 -> 299 (+0%) | 1165 -> 1165 (+0%) | 2.0 -> 2.0 | Whirling Heel > Palm Shockwave > Sundering Palm > Ashen Fist |
| Monk | 1000 | 518 -> 518 (+0%) | 2075 -> 2075 (+0%) | 2.0 -> 2.0 | Whirling Heel > Palm Shockwave > Sundering Palm > Ashen Fist |
| Shadowfist | 300 | 248 -> 174 (-30%) | 1297 -> 908 (-30%) | 2.0 -> 2.0 | Pressure Points > Shadow Ricochet > Whirling Heel > Palm Shockwave |
| Shadowfist | 1000 | 686 -> 480 (-30%) | 2243 -> 1570 (-30%) | 2.0 -> 2.0 | Pressure Points > Shadow Ricochet > Palm Shockwave > Shadowfist Flurry > Sundering Palm |
| Iron Sage | 300 | 259 -> 259 (+0%) | 1532 -> 1532 (+0%) | 2.0 -> 2.0 | Whirling Heel > Iron Chain > Palm Shockwave |
| Iron Sage | 1000 | 456 -> 456 (+0%) | 2752 -> 2752 (+0%) | 2.0 -> 2.0 | Whirling Heel > Iron Chain > Palm Shockwave |
| Templar | 300 | 456 -> 274 (-40%) | 2454 -> 1473 (-40%) | 2.0 -> 2.0 | Consecration > Sanctified Ground > Radiant Smite |
| Templar | 1000 | 807 -> 484 (-40%) | 4309 -> 2586 (-40%) | 2.0 -> 2.0 | Consecration > Sanctified Ground > Radiant Smite |
| Inquisitor | 300 | 489 -> 342 (-30%) | 1720 -> 1204 (-30%) | 2.0 -> 2.0 | Judgement > Consecration > Purging Nova |
| Inquisitor | 1000 | 850 -> 595 (-30%) | 3060 -> 2142 (-30%) | 2.0 -> 2.0 | Judgement > Consecration > Purging Nova |
| Sentinel | 300 | 456 -> 274 (-40%) | 2282 -> 1369 (-40%) | 2.0 -> 2.0 | Consecration > Shield Wave > Radiant Smite |
| Sentinel | 1000 | 807 -> 484 (-40%) | 4033 -> 2420 (-40%) | 2.0 -> 2.0 | Consecration > Shield Wave > Radiant Smite |

- The balance targets hold. Single target: the Deadeye leads (711 at 300, 2168 at 1000; the Ranger 640 / 1513 next).
  Pack: the Elementalist leads (1900 at 300, 3436 at 1000; next at 1000 the Iron Sage 2752, the Illusionist 2723, the
  Ninja 2623; at 300 the Illusionist 1791 and the Mystic 1760).
- Against before the ladder (after the cap), the score (1 target + 0.25 x pack) of the factored classes at 300 / 1000:
  Templar 0 / +4%, Sentinel +1 / +6%, Inquisitor -1 / +3%, Elementalist -1 / +11%, Illusionist -6 / +4%, Necromancer
  -3 / +5%, Lich -8 / -2%, Bone Lord -2 / +3%, Shadowfist -18 / +1% (one factor for both levels: the ladder raised it
  +18% at 300 and +44% at 1000), Beastmaster -3 / +26%. The classes without a factor keep the ladder's changes
  ("Cooldown ladder" above).
- Not in the numbers: auto attacks, minions, the passive tree, conditions (burns, rots) and runes. On the server a rune a
  factored class uses takes the factor too (its hit is ORIGIN_SPELL); a burn or rot a spell leaves does not.

### Shorter cooldowns for the strongest spells (O176, 2026-10-24; owner: "lower the cooldown of the strongest spells, to raise the DPS of every class"; computed with rotation_sim.py, not measured in game)

The ladder of "Cooldown ladder" gave rung n a cooldown of 2n s, up to 20 s. The first three rungs stay, the rungs from the
fourth on get shorter: rung 1 to 10 are now 2, 4, 6, 7, 8, 9, 10, 11, 12, 13 s (`rotation_sim.py` `LADDER_COOLDOWNS`).
The top rungs lose 25 to 35%: the 20 s spells are 13 s, the 18 s spells 12 s, the 16 s spells 11 s. The group cooldown is
2 s everywhere and no rung is below the global attack cooldown. The damage per cast is unchanged. 79 of the 111 attack
spells change (before -> after, seconds; a spell several classes share has one cooldown). Five stock spells follow in
`spell_timings.csv` and `stock_spells.csv` (Butcher's Gyre 9, Headsman's Hurl 13, Sanctum Burst 7, Radiant Shard 9,
Tempest Fan 9).

- **Warrior**: Vaulting Cleave 8 -> 7; Earthbreaker 8 -> 7; Butcher's Gyre 12 -> 9; Colossus Fall 14 -> 10; Rift
  Cleaver 16 -> 11; Gorehook 18 -> 12; Headsman's Hurl 20 -> 13.
- **Juggernaut**: Earthbreaker 8 -> 7; Butcher's Gyre 12 -> 9; Anvil Fall 12 -> 9; Colossus Fall 14 -> 10; Rift
  Cleaver 16 -> 11; Gorehook 18 -> 12; Headsman's Hurl 20 -> 13.
- **Berserker**: Earthbreaker 8 -> 7; Skyfall Cleave 10 -> 8; Butcher's Gyre 12 -> 9; Rampage Leap 14 -> 10; Colossus
  Fall 14 -> 10; Gorehook 18 -> 12; Headsman's Hurl 20 -> 13.
- **Ranger**: Sanctum Burst 8 -> 7; Skewering Line 10 -> 8; Radiant Shard 12 -> 9; Arrowstorm 14 -> 10; Blessed Earth
  12 -> 9; Sunspear 14 -> 10; Hail of Dawn 20 -> 13.
- **Deadeye**: Sanctum Burst 8 -> 7; Skewering Line 10 -> 8; Blessed Earth 12 -> 9; Sunspear 14 -> 10; Final Verdict
  16 -> 11; Twin Verdict 18 -> 12; Hail of Dawn 20 -> 13.
- **Beastmaster**: Sanctum Burst 8 -> 7; Packhunter's Dart 14 -> 10; Arrowstorm 14 -> 10; Blessed Earth 12 -> 9;
  Sunspear 14 -> 10.
- **Mystic**: Witchfire Bolt 8 -> 7; Briar Prison 10 -> 8; Umbral Stride 14 -> 10; Shattered Psyche 12 -> 9; Falling
  Pyre 14 -> 10.
- **Elementalist**: Forked Storm 8 -> 7; Witchfire Bolt 8 -> 7; Tempest Fan 12 -> 9; Falling Pyre 14 -> 10; Frozen
  Crypt 16 -> 11; Doomtide 18 -> 12; Glacial Doom 20 -> 13.
- **Illusionist**: Primordial Squall 8 -> 7; Nightburst 10 -> 8; Shattered Psyche 12 -> 9; Phantom Needles 14 -> 10;
  Mirror Shards 16 -> 11; Tear in the Weave 18 -> 12; Dreamrot 20 -> 13.
- **Thief**: Gutting Slash 8 -> 7; Razor Rain 10 -> 8; Blade Flurry 12 -> 9; Fan of Knives 14 -> 10; Crescent Cut 12
  -> 9; Venom Spiral 14 -> 10; Last Breath 18 -> 12.
- **Ninja**: Shuriken Barrage 8 -> 7; Razor Rain 10 -> 8; Blade Flurry 12 -> 9; Venom Spiral 14 -> 10; Gutting Slash 8
  -> 7; Shadow Step 18 -> 12; Shuriken Tempest 20 -> 13.
- **Samurai**: Gutting Slash 8 -> 7; Razor Rain 10 -> 8; Crescent Cut 12 -> 9; Iaido Sweep 14 -> 10; Blade Flurry 12
  -> 9; Last Breath 18 -> 12; Iaijutsu 20 -> 13.
- **Necromancer**: Marrow Bolt 8 -> 7; Wraithwind 10 -> 8; Withering Curse 8 -> 7; Gravewail 10 -> 8; Soulrend Beam 12
  -> 9; Blightbrand 18 -> 12; Crypt Collapse 20 -> 13.
- **Lich**: Marrow Bolt 8 -> 7; Wraithwind 10 -> 8; Gravewail 10 -> 8; Soulrend Beam 12 -> 9; Soul Rot 16 -> 11;
  Withering Curse 8 -> 7; Blightbrand 18 -> 12.
- **Bone Lord**: Marrow Bolt 8 -> 7; Wraithwind 10 -> 8; Withering Curse 8 -> 7; Gravewail 10 -> 8; Soulrend Beam 12
  -> 9; Bone Offering 14 -> 10; Ossuary Surge 16 -> 11; Blightbrand 18 -> 12; Crypt Collapse 20 -> 13.
- **Monk**: Quaking Stomp 8 -> 7; Cleaving Heel 10 -> 8; Tidal Palm 12 -> 9; Whirling Heel 12 -> 9; Chi Lance 14 ->
  10; Sundering Palm 16 -> 11; Skysplitter Fist 20 -> 13.
- **Shadowfist**: Pressure Points 8 -> 7; Whirling Heel 12 -> 9; Chi Lance 14 -> 10; Sundering Palm 16 -> 11;
  Shadowfist Flurry 18 -> 12; Skysplitter Fist 20 -> 13.
- **Iron Sage**: Quaking Stomp 8 -> 7; Cleaving Heel 10 -> 8; Tidal Palm 12 -> 9; Whirling Heel 12 -> 9; Iron Palm 18
  -> 12; Sundering Palm 16 -> 11.
- **Templar**: Hallowed Cut 8 -> 7; Penitent Lash 10 -> 8; Bell of Reckoning 12 -> 9; Martyr's Pyre 14 -> 10; Lance of
  Vigil 16 -> 11; Consecration 18 -> 12; Sanctum Verdict 20 -> 13.
- **Inquisitor**: Hallowed Cut 8 -> 7; Penitent Lash 10 -> 8; Bell of Reckoning 12 -> 9; Zealot's Wrath 14 -> 10;
  Lance of Vigil 16 -> 11; Consecration 18 -> 12; Heretic's Brand 20 -> 13.
- **Sentinel**: Hallowed Cut 8 -> 7; Bulwark Slam 10 -> 8; Bell of Reckoning 12 -> 9; Rampart Quake 14 -> 10; Martyr's
  Pyre 14 -> 10; Consecration 18 -> 12; Sanctum Verdict 20 -> 13.

**Same gain for every class.** A raw cooldown cut would lift the classes built on long cooldown spells (the Ranger,
Deadeye, Elementalist, Thief lines) more than the others and push the minion and pack models off their limits. So the
gain is shared out through the class spell factor ("Class spell factor"): each class factor knot is its old value times
the median gain of all classes divided by the class's own raw gain, refit with a 3% tolerance. Nothing is renormalized
away: the factor curves only level the classes with each other, the median gain stays. Mystic (level 1) and Elementalist
(level 5) get their own curve knots. The rise is about +1% at level 100 (the top rungs are not in the best set yet, the
cooldown there is a level 300 matter) and about +19% from level 300 on. `weapon_sim.py --power` lifts the auto attack with
the spells (30% distance, 15% wand of the reference class's single-target rotation): `weapon_power_config.lua` is
regenerated.

Damage per second of the best rotation (at most 5 spells, `rotation_sim.py`; seconds of damage per second, one target and
five targets; gain = the rotation score, 1 target + 0.25 x 5 targets):

| Class | 100: 1 target | 5 targets | gain | 300: 1 target | 5 targets | gain | 1000: 1 target | 5 targets | gain |
|---|---|---|---|---|---|---|---|---|---|
| Warrior | 134 -> 138 | 502 -> 504 | +1.5% | 327 -> 450 | 1222 -> 1216 | +19.1% | 582 -> 781 | 2045 -> 2104 | +19.5% |
| Juggernaut | 134 -> 138 | 502 -> 504 | +1.5% | 321 -> 441 | 1199 -> 1192 | +19.0% | 597 -> 706 | 2161 -> 2583 | +18.8% |
| Berserker | 141 -> 144 | 527 -> 528 | +1.3% | 337 -> 422 | 1257 -> 1427 | +19.5% | 546 -> 637 | 2446 -> 2973 | +19.3% |
| Ranger | 116 -> 117 | 364 -> 369 | +0.9% | 630 -> 756 | 1124 -> 1312 | +18.9% | 1478 -> 1757 | 2428 -> 2922 | +19.3% |
| Deadeye | 116 -> 117 | 364 -> 369 | +0.9% | 703 -> 812 | 974 -> 1289 | +19.9% | 2127 -> 2487 | 2820 -> 3590 | +19.5% |
| Beastmaster | 127 -> 127 | 407 -> 415 | +1.1% | 238 -> 295 | 802 -> 911 | +19.3% | 694 -> 749 | 1687 -> 2327 | +19.3% |
| Mystic | 349 -> 353 | 821 -> 830 | +1.0% | 437 -> 543 | 1759 -> 2004 | +19.1% | 636 -> 810 | 2714 -> 3022 | +19.1% |
| Elementalist | 113 -> 114 | 509 -> 516 | +1.3% | 380 -> 453 | 1900 -> 2265 | +19.2% | 687 -> 815 | 3436 -> 4076 | +18.6% |
| Illusionist | 188 -> 191 | 414 -> 420 | +1.4% | 477 -> 547 | 1592 -> 1966 | +18.7% | 724 -> 833 | 2399 -> 3020 | +19.9% |
| Thief | 200 -> 190 | 442 -> 499 | +1.6% | 322 -> 331 | 827 -> 1190 | +18.8% | 549 -> 577 | 1420 -> 1990 | +18.9% |
| Ninja | 216 -> 214 | 340 -> 358 | +0.9% | 307 -> 330 | 1188 -> 1564 | +19.4% | 675 -> 728 | 2610 -> 3442 | +19.6% |
| Samurai | 194 -> 192 | 325 -> 348 | +1.6% | 423 -> 466 | 1187 -> 1580 | +19.6% | 692 -> 759 | 1936 -> 2577 | +19.3% |
| Necromancer | 135 -> 130 | 441 -> 473 | +1.1% | 236 -> 312 | 925 -> 964 | +18.4% | 538 -> 717 | 1904 -> 1986 | +19.6% |
| Lich | 226 -> 226 | 344 -> 353 | +1.0% | 441 -> 516 | 886 -> 1101 | +19.5% | 1036 -> 1213 | 1844 -> 2294 | +19.3% |
| Bone Lord | 101 -> 101 | 167 -> 171 | +1.0% | 268 -> 334 | 978 -> 1113 | +19.4% | 649 -> 787 | 2097 -> 2458 | +19.5% |
| Monk | 188 -> 199 | 762 -> 729 | +0.8% | 309 -> 409 | 1114 -> 1160 | +18.9% | 533 -> 709 | 1997 -> 2094 | +19.4% |
| Shadowfist | 140 -> 134 | 465 -> 495 | +0.6% | 203 -> 273 | 799 -> 825 | +19.0% | 434 -> 594 | 1771 -> 1824 | +19.8% |
| Iron Sage | 188 -> 199 | 762 -> 729 | +0.8% | 288 -> 354 | 1416 -> 1657 | +19.7% | 501 -> 613 | 2551 -> 2982 | +19.3% |
| Templar | 171 -> 173 | 774 -> 784 | +1.1% | 319 -> 399 | 1302 -> 1501 | +20.1% | 567 -> 683 | 2236 -> 2627 | +19.1% |
| Inquisitor | 219 -> 207 | 362 -> 417 | +0.7% | 358 -> 399 | 1134 -> 1465 | +19.3% | 626 -> 695 | 2001 -> 2570 | +18.8% |
| Sentinel | 178 -> 173 | 446 -> 484 | +1.6% | 298 -> 359 | 1278 -> 1487 | +18.4% | 523 -> 661 | 2261 -> 2531 | +18.8% |

Gain at level 100: mean 1.1%, min 0.6%, max 1.6%. Level 300: mean 19.2%, min 18.4% (Necromancer), max 20.1% (Templar).
Level 1000: mean 19.3%, min 18.6% (Elementalist), max 19.9% (Illusionist). Two classes lose single-target damage at level
100 (Thief 200 -> 190, Necromancer 135 -> 130) because the best set swaps a spell for an area one; their score still
rises and the five-target damage rises more. 41 best sets change at the three levels. The Thief best set no longer holds
Last Breath at level 230 and above (Crescent Cut and Venom Spiral take its place, the score is higher).

**Mana.** `rotation_sim.py --mana --check` passes with no change to a spell cost or the regeneration. A shorter cooldown
casts the same spell more often, so mana per second rises with the damage: -8% to +61% at level 300 (most classes
+20 to +50%), as the damage does. Mana per second of the best set, before -> after, and the runway (seconds a full pool lasts with the
vocation regeneration):

| Class | 100: mana/s | runway s | 300: mana/s | runway s | 1000: mana/s | runway s |
|---|---|---|---|---|---|---|
| Warrior | 16.0 -> 17.0 | 35 -> 33 | 32.0 -> 51.7 | 49 -> 30 | 35.4 -> 51.7 | 146 -> 99 |
| Juggernaut | 16.0 -> 17.0 | 39 -> 37 | 32.0 -> 51.7 | 52 -> 31 | 35.6 -> 67.8 | 152 -> 77 |
| Berserker | 16.0 -> 17.0 | 46 -> 43 | 32.0 -> 45.8 | 62 -> 42 | 46.0 -> 59.0 | 138 -> 107 |
| Ranger | 42.3 -> 44.5 | 38 -> 36 | 53.6 -> 75.7 | 87 -> 61 | 59.2 -> 75.7 | 259 -> 202 |
| Deadeye | 42.3 -> 44.5 | 40 -> 38 | 64.6 -> 97.0 | 74 -> 49 | 87.3 -> 127.5 | 179 -> 121 |
| Beastmaster | 36.5 -> 37.5 | 44 -> 42 | 43.6 -> 55.5 | 105 -> 81 | 71.7 -> 77.5 | 206 -> 189 |
| Mystic | 35.8 -> 35.8 | 90 -> 90 | 70.5 -> 85.5 | 132 -> 108 | 70.5 -> 85.5 | 437 -> 359 |
| Elementalist | 43.8 -> 43.0 | 79 -> 81 | 131.2 -> 172.5 | 72 -> 54 | 162.5 -> 226.2 | 191 -> 136 |
| Illusionist | 32.6 -> 32.6 | 97 -> 97 | 184.2 -> 255.4 | 45 -> 32 | 184.2 -> 255.4 | 150 -> 108 |
| Thief | 22.4 -> 25.2 | 49 -> 43 | 28.7 -> 40.5 | 110 -> 77 | 28.7 -> 40.5 | 365 -> 256 |
| Ninja | 21.6 -> 24.0 | 57 -> 50 | 53.3 -> 65.6 | 61 -> 49 | 53.3 -> 65.6 | 201 -> 161 |
| Samurai | 18.0 -> 17.8 | 64 -> 65 | 45.2 -> 53.6 | 65 -> 54 | 45.2 -> 53.6 | 216 -> 180 |
| Necromancer | 50.1 -> 48.8 | 55 -> 56 | 67.5 -> 102.0 | 119 -> 78 | 67.5 -> 102.0 | 396 -> 260 |
| Lich | 50.1 -> 58.0 | 63 -> 54 | 60.3 -> 84.5 | 153 -> 106 | 60.3 -> 84.5 | 507 -> 353 |
| Bone Lord | 42.8 -> 50.6 | 65 -> 54 | 75.5 -> 101.7 | 103 -> 75 | 66.6 -> 93.9 | 391 -> 271 |
| Monk | 20.0 -> 20.5 | 55 -> 54 | 34.0 -> 41.8 | 93 -> 75 | 34.0 -> 41.8 | 307 -> 247 |
| Shadowfist | 24.1 -> 24.4 | 50 -> 49 | 46.7 -> 61.4 | 70 -> 52 | 46.7 -> 61.4 | 231 -> 173 |
| Iron Sage | 20.0 -> 20.5 | 56 -> 55 | 47.1 -> 43.3 | 63 -> 68 | 47.1 -> 43.3 | 207 -> 226 |
| Templar | 51.3 -> 55.8 | 17 -> 15 | 71.9 -> 72.0 | 34 -> 34 | 70.2 -> 72.0 | 116 -> 114 |
| Inquisitor | 63.2 -> 65.6 | 17 -> 17 | 76.0 -> 73.3 | 42 -> 43 | 76.0 -> 73.3 | 138 -> 143 |
| Sentinel | 43.0 -> 42.5 | 18 -> 18 | 69.1 -> 79.1 | 32 -> 28 | 69.1 -> 69.6 | 106 -> 105 |

The shortest runway of all measured levels was 16.6 s (Sentinel level 150, Templar level 100) and is now 15.2 s (Templar
level 100). The Templar, Inquisitor and Sentinel have the shortest pools by design (the mana runway section above
sets their floor); the floor of the check holds.

**Models and limits.** No limit was changed. `pack_model.py`, `tower_model.py` and `minion_model.py` compare a class with
the median class and with a base hunt pack, so a rise shared by all classes leaves their ratios where they were. A first
try with the raw cooldown cut (no factor refit) broke `minion_model.py` at level 50 (5 targets 0.84 against the floor of
0.85); the factor refit fixed it. A rise added to `pack_model.py` `damage` (spell share 0.6) broke the Necromancer level 200
ratio (1.175 against the ceiling of 1.15) and was dropped: the pack models keep their old damage input, as the ratio is
what they check. `rotation_sim.py --ladder --check` follows the new ladder.

### Combat pass (O136, 2026-10-23; owner: "balanceie o jogo para o combate ser mais rápido e fluido, com mais magias de ataque e menos de suporte ... healing, dano e tudo"; computed with rotation_sim.py and pack_model.py, not measured in game)

Scope: combat only. Not touched (other agents): spell unlock levels, XP, stages, hunts, loot, items, uniques, gear sets.

**1. Fight pace (measured with the repo's models, nothing changed in monster health).** The median class's one-target damage
per second (`pack_model.py` C4 + kit: 91 at level 30, 304 at 100, 913 at 300, 2,598 at 1000) against the median paced
monster of the hunting band (`pack_model.py` median health x the `pace_config.lua` curve x the tier 1.11), a pack of
`P` (6-8) monsters (the model's lure rule) and the 5-target damage:

| Level | Monster health | Normal alone | Magic (x2) | Rare (x3.5) | Pack clear (P) | Class range alone |
|---|---|---|---|---|---|---|
| 30 | 147 | 1.6 s | 2.9 s | 5.1 s | 3.9 s (7) | 1.1-2.0 s |
| 100 | 500 | 1.6 s | 3.0 s | 5.2 s | 4.1 s (8) | 1.1-2.0 s |
| 200 | 1,121 | 1.8 s | 3.3 s | 5.8 s | 4.6 s (8) | 1.3-2.3 s |
| 300 | 1,911 | 2.1 s | 3.8 s | 6.6 s | 5.2 s (8) | 1.5-2.6 s |
| 500 | 3,916 | 2.7 s | 4.9 s | 8.5 s | 6.8 s (8) | 1.7-3.6 s |
| 800 | 6,527 | 3.0 s | 5.5 s | 9.6 s | 7.5 s (8) | 1.8-4.1 s |

The base hunts are already fast: a normal pack dies in 4-8 s and a rare in 5-10 s at every level. Bosses are sized by
their own models ("Solo kill times": dungeon bosses 2:30 solo, Ascended Omen 10 min). **The slog is the level-scaled late
sets** (hunting level 650 and up, the `scaled` curves of `pace_config.lua`: file health x the engine's 1 + 0.0074 L x the
curve): median class, `scratchpad` model of the same functions:

| Level | Monster health | Normal alone | Pack of 8 | Kills per hour (model) |
|---|---|---|---|---|
| 670 | 31,100 | 16.8 s | 41.7 s | 955 |
| 800 | 46,800 | 21.8 s | 53.9 s | 816 |
| 1000 | 83,100 | 32.0 s | 78.1 s | 617 |
| 1300 | 136,100 | 41.0 s | 102.2 s | 510 |

That is 4-8 times slower than a base hunt of the same level. **Not changed here** (it needs the experience, loot and kill
goal curves of the same set to move by the inverse of the kill-rate gain, and those belong to the XP agent). Proposal,
computed with `pack_model.py` (`kills_per_hour`): health x0.5 of the `scaled.health` curve gives a pack of 8 in 21 / 27 /
39 / 51 s at 670 / 800 / 1000 / 1300 and x1.53 / 1.59 / 1.65 / 1.70 kills per hour, so `scaled.xp`, `scaled.loot` and
`scaled.goal` must go x0.65 / 0.63 / 0.61 / 0.59 (linear in between) for the same experience, loot and goals per hour; health
x0.35 gives 15 / 19 / 27 / 36 s with x0.55 / 0.52 / 0.49 / 0.47.

**1b. Late sets faster (O138, 2026-10-23, applied; computed with `pack_model.py`, not measured in game).** The proposal above, with the
health points fitted so a pack of 8 dies in about 2.2 times a base hunt's pack (the owner's range x0.35-0.5 was not enough
from level 1000: x0.5 still gave 5 times). `pace_config.lua` `scaled`: health x0.40 / 0.31 / 0.20 / 0.16 / 0.15 / 0.14 of the
O108 curve at 650 / 800 / 1000 / 1300 / 1600 / 2000, experience and loot per kill divided by the kill rate gain, kill goals
multiplied by it (the README above wrote x0.5-0.65 for the goals; a goal counts kills, so it follows the kill rate up: with
x0.65 contracts would end 2.4 times faster at the same reward). Median class, `pack_model.py --check` (clear time of a pack of 8
at the model's lure rule, cleave included; the numbers differ from the table above, which is another class pick and no cleave):

| Hunting level | Base hunt pack | Late pack before | Late pack after | Kills per hour before -> after | Experience, gold, goals per hour |
|---|---|---|---|---|---|
| 670 | 5.1 s | 27.2 s (5.3x) | 10.5 s (2.1x) | 955 -> 1,661 (x1.72) | unchanged |
| 800 | 4.7 s | 33.9 s (7.2x) | 10.4 s (2.2x) | 815 -> 1,674 (x2.05) | unchanged |
| 1000 | 4.3 s | 47.6 s (11.1x) | 9.5 s (2.2x) | 617 -> 1,661 (x2.69) | unchanged |
| 1300 | 4.3 s | 60.5 s (14.1x) | 9.8 s (2.3x) | 509 -> 1,642 (x3.22) | unchanged |
| 1600 | 4.3 s | 67.4 s (15.8x) | 10.0 s (2.3x) | 465 -> 1,631 (x3.50) | unchanged |
| 2000 | 4.3 s | 73.6 s (17.2x) | 10.2 s (2.4x) | 432 -> 1,616 (x3.74) | unchanged |

Per kill, `scaled` at 650 / 1000 / 2000: health 0.35 / 0.40 / 0.42 -> 0.140 / 0.080 / 0.058, experience 0.086 / 0.087 / 0.087
-> 0.0499 / 0.0323 / 0.0233, loot 0.83 / 0.62 / 0.55 -> 0.482 / 0.230 / 0.147, goals 9.8 / 9.6 / 9.8 -> 16.9 / 25.8 / 36.6
(the 2026-10-14 model's 20-37 again). `spawn_tuning.json` `paceKillsPerHour.scaled` 485 / 412 / 323 / 254 / 232 / 211 -> 836 /
846 / 869 / 819 / 813 / 789 (base hunts 1,200). `progression_model.lua --check` and `loot_model.lua --check` pass unchanged
(gold per hour of the 800 band +1.5%, 1000 band +0.7%, as before). Monster damage is unchanged: a fight is 3-7 times
shorter, so a pack deals 3-7 times less damage to a player before it dies, at the same damage per second (no change to
healing needed; the burst is the same). If the late hunts turn out too easy in the beta, raise `pace_config.lua` `damage`
(0.40 at 1000) before the health. CI: `pack_model.py --check` holds the late pack at 3 times a base pack at most. Bosses,
rifts, waystones, invasions, the raid and the arena are not paced and are not affected (their fights stay as long as they
were; the rift health budget is its own model).

O470 (2026-11-10): the late health stood 2.2 times above the base set's at the seam (hunting level 657); the `scaled` points of
657 to 900 (health, experience, loot, goal, notable) and the plan `paceKillsPerHour.scaled` were refitted and the step is gone: a
pack of the median class dies in 2.8 s at 670 (5.8 s before), 3.1 s at 700, 4.2 s at 800, 5.2 s at 900, as before from 1000. The
figures above for 650 to 900 are the ones before; server/README.md "Monster health curve (O470)" has the new ones.

**2. Class curve (the early dips and the level 200 spikes).** One factor per class could not hold levels 30-200 and
300-1000 together. `spell_factor_config.lua` now has `byLevel[vocation]`: {level, factor} points (flat below the first,
linear between points, the last point's value above; `spell_factor_core.lua` `forVocation(voc, cfg, level)`, the event
passes the attacker's level). 16 classes have a curve; `byVocation` is its end value (level 1000 and up). The points were
fitted with `rotation_sim.py` so each class's best-set score (1 target + 0.25 x pack) equals its value before the attack
kit (commit 5cd77f1f) at the knot levels 15 / 30 / 40 / 60 / 70 / 80 / 90 / 100 / 120 / 150 / 180 / 200 / 230 / 260 / 300 /
450 / 600 / 1000; checked every 10 levels from 10 to 100 and at 120-1000 (largest error left 2%, Templar 10% at level 50 inside
a ramp). The Thief line (weapon strikes: the factor never touches them) and the Mystic and Elementalist (already at 0) keep
no curve. Best-set score against before the kit, before -> after (spells only; auto attacks and minions are not in it, so
the change of the whole class is smaller):

| Class | 30 | 60 | 100 | 150 | 200 | 300 | 600 | 1000 |
|---|---|---|---|---|---|---|---|---|
| Ranger | +6 -> 0 | +6 -> 0 | +8 -> 0 | +8 -> 0 | +27 -> 0 | +1 -> 0 | 0 | 0 |
| Warrior | 0 | 0 | 0 | +10 -> 0 | +7 -> 0 | +2 -> 0 | +2 -> 0 | 0 |
| Deadeye | +19 -> 0 | +19 -> 0 | +21 -> 0 | +22 -> 0 | +28 -> 0 | +8 -> 0 | -4 -> 0 | -4 -> 0 |
| Juggernaut | 0 | 0 | 0 | +10 -> 0 | +10 -> 0 | +4 -> 0 | -3 -> 0 | -2 -> 0 |
| Illusionist | +4 -> 0 | +4 -> 0 | +4 -> 0 | +17 -> +1 | +42 -> -1 | -1 -> 0 | -1 -> +1 | 0 |
| Berserker | 0 | 0 | 0 | +9 -> -1 | +10 -> 0 | -2 -> 0 | -2 -> 0 | -2 -> 0 |
| Beastmaster | -20 -> 0 | -20 -> 0 | -17 -> 0 | -10 -> 0 | +2 -> 0 | +14 -> 0 | -8 -> 0 | -9 -> 0 |
| Monk | -19 -> 0 | -17 -> 0 | -16 -> 0 | -7 -> 0 | -7 -> 0 | 0 | 0 | 0 |
| Shadowfist | -1 -> 0 | +1 -> 0 | -1 -> 0 | +15 -> +1 | +15 -> +1 | +15 -> +1 | -6 -> -1 | -7 -> 0 |
| Iron Sage | -7 -> 0 | -4 -> 0 | -3 -> 0 | +1 | +1 | +1 | +1 | +1 |
| Necromancer | -26 -> 0 | -36 -> 0 | -17 -> 0 | -2 -> 0 | +2 | +12 -> 0 | -1 -> +1 | -9 -> 0 |
| Lich | +17 -> 0 | -19 -> 0 | +4 -> 0 | +12 -> 0 | +12 -> 0 | +9 -> 0 | -1 -> +1 | -8 -> 0 |
| Bone Lord | -16 -> 0 | -33 -> 0 | +12 -> 0 | -3 -> 0 | -4 -> 0 | +12 -> -1 | 0 -> -1 | -11 -> -1 |
| Templar | 0 | -25 -> 0 | -6 -> 0 | 0 | +7 -> -1 | +5 -> 0 | +1 | -2 -> 0 |
| Inquisitor | +7 -> 0 | -36 -> 0 | -2 -> 0 | -9 -> -1 | +3 -> 0 | +2 -> 0 | 0 | -3 -> 0 |
| Sentinel | -5 -> 0 | -43 -> 0 | -8 -> 0 | -6 -> 0 | +3 -> -1 | +5 -> 0 | +1 | -3 -> 0 |
| Mystic, Elementalist | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 -> -2 (Mystic) |

Not fixed: the Thief line (weapon strikes; Thief +5 to +12% from level 150, Ninja -9% from 600, Samurai -5 to -11%). The
spells whose factor went up (Necromancer 0.59 -> 0.55-1.00 by level, Templar line 0.6 -> up to 1.0 at levels 40-70) are
the ones the cooldown ladder had cut; at the end of the curves: Ranger 1.12, Deadeye 1.25, Beastmaster 1.17, Necromancer
0.69, Lich 0.92, Bone Lord 0.71, Templar 0.63, Inquisitor 0.77, Sentinel 0.60, Shadowfist 0.80, Juggernaut 1.09, Berserker
1.08. The distance weapon row of `weapon_power_config.lua` (reference: the Ranger rotation) was regenerated
(`weapon_sim.py --power --write`): distance 1.05 / 1.11 / 1.15 / 1.20 / 1.25 at levels 500 / 600 / 700 / 850 / 1000
(1 / 1.06 / 1.10 / 1.14 / 1.18), the wand row 1.71 / 1.74 -> 1.69 at 1500 / 2000.

**3. No dead gaps in the helper's rotation.** The best set of 5 maximised the score and left 4-6 s gaps for Beastmaster,
Illusionist, Necromancer, Lich, Bone Lord, Templar, Sentinel and also Mystic, Ranger, Warrior, Deadeye, Juggernaut,
Berserker, Inquisitor at some levels. `rotation_sim.py` `search` now keeps the best set that casts on every attack group
cooldown (gap 2 s) and takes it when it has at least `GAP_FREE` = 90% of the best set's score. Before -> after, the
longest gap of the helper's set at levels 30 / 60 / 100 / 150 / 200 / 300 / 600 / 1000: every class is at 2 s at all of
them except the Warrior at 1000 (4 s; the gap-free set would cost more than 10%; since O1123 a gap-free set always wins, "Two
seconds between casts"). The score cost is at most 10%, and the
curve above was fitted after it. Mana runway (`--mana --check`, unchanged costs): 0 class/level rows under 15 s; the lowest
are the Templar line at levels 60-230 (17-27 s on a full pool), the pool covers 2-3 packs, then a mana potion.
`--ladder --check` passes. The client's `autorotation_data.lua` is regenerated.

**4. Fewer supports.** Retired: **Galeborne Stride** (the stock strong haste, a 22 s haste kept by 11 classes: Mystic,
Elementalist, Thief, Ninja, Samurai, Monk, Shadowfist, Iron Sage, Necromancer, Lich, Bone Lord). Every character has
Fleetfoot and Vigil of Haste (universal), so it was a third haste to juggle. `patch_spell_cap.py` `CAP` entry (39) has no
class now, so the cap retires it like the other 68 stock spells (69 retired); characters that learned it keep the row,
the engine refuses the cast, the spellbook and the client list drop it (`ChaosCappedSpells`). Kit sizes: minus one for those
11 classes (Mystic 14, Elementalist 13, Thief 14, Ninja 15, Samurai 16, Monk 12, Shadowfist 12, Iron Sage 14, Necromancer 17,
Lich 17, Bone Lord 19). Heals stay as they were. Candidates left alone (they carry class mechanics, ask first): Raise Bone
Warrior / Archer / Mage and Raise Dead (four minion casts per Necromancer line class), Wildstride (a speed buff next to
Vigil of Haste), Detonate Mines, Mistborne Step, Shadow Veil and Poison Blades (Thief line: five buffs for the Samurai).

**5. Healing, checked and unchanged.** Incoming damage per monster per second from `armor_sim.py` ("Percent armour": caster
120 / 208 / 830, tank 83 / 167 / 661 at levels 100 / 300 / 1000) x the pace damage curve (0.80 / 0.65 / 0.40) x 4 monsters in
contact: caster 380 / 540 / 1,330 per second, tank 270 / 430 / 1,060. Against it (README "Healing" and "Potions"): self
heals per second at 300 / 1000 Mystic 1,456 / 2,048, Ranger line 798 / 1,180, Thief 751 / 1,527, Warrior line 359 / 733,
Sentinel 150 / 373; potions 1 a second (the 900 ms wait) of the fixed roll + 3% to 10% of max health (10% from level 700:
1,800 per second on an 18,162 health Juggernaut). Every class can out-heal 4 monsters with spells and potions together at
300 (the Warrior line with potions: about 800 against 430) and at 1000 the potion alone covers the pack (about 1,900
against 1,060); a pack of 8 or a rare is what ends a fight, and mana and potion cost bound the rest (casters run
one pool of 17-60 s). Not immortal: a lone 20%-health hit every 30 s from a rare still kills a pulled pack's tank without
a heal. PvP: the 30% healing reduction is unchanged. No heal, potion or regeneration number was changed.

Tests: `spell_factor_test.lua` (curve rules, table end values, the event at level 300), `rotation_sim_test.py` (factor
curve read from the server's table), `patch_spell_cap_test.py` (pinned kit sizes, 69 retired).

### Thief line curve and C2 / C3 close-out (2026-10-24; owner direction: combat fast and fluid, more attack spells and fewer support ones, loot fair for every class; computed with rotation_sim.py and pack_model.py, not measured in game)

**What was left.** The C2 and C3 rows asked for the full rebalance of the Thief line (Thief, Ninja, Samurai) and of the
Juggernaut / Berserker, Deadeye / Beastmaster, Elementalist / Illusionist pairs. Everything but one hole was already in:
10 attack spells for all 21 classes, icons for all 148 spells in the 3 sheets, every attack spell in the helper's
rotation data, starting kits and test kits, the class looks, the starting gear (Samurai katana, Berserker two-handed),
loot fair by band (`weapon_coverage.lua`, `gear_coverage.lua`), the passive trees. The hole: the class spell factor of the
O136 pass (best-set score back to its value before the attack kit, commit 5cd77f1f) never reached the Thief line, because
its spells are weapon strikes (`ChaosSpell.weaponStrike`, ORIGIN_MELEE / ORIGIN_RANGED), which the damage event skips. Its
sets drifted away from the other 18 classes (best-set score, 1 target + 0.25 x 5 targets, against before the kit):

| Class | Level 100 | 150 | 200 | 300 | 450 | 600 | 1000 | Mean error, levels 10-1000 |
|---|---|---|---|---|---|---|---|---|
| Thief | -7.0% | +4.9% | +7.6% | +12.1% | +11.5% | +11.1% | +10.2% | 9.7% |
| Ninja | +2.4% | +10.0% | +1.0% | +19.3% | -8.7% | -8.7% | -8.6% | 8.2% |
| Samurai | -3.5% | -5.9% | -10.7% | -5.5% | -5.3% | -5.2% | -5.0% | 4.9% |

The other 18 classes were within 1.3% at the knots 150-1000 and the checked levels, except Berserker (-4.6% at level 100,
-3.5% at 150), Warrior (-3.1% at 800) and Mystic (-2.0% at 1000; both not in these rows).

**Fix.** `spell_factor_config.lua` lists vocations 11, 12 and 13 now (end values 0.91 / 1.09 / 1.05) with a level curve each,
fitted with the same loop as O136 (each knot level: factor x (score before the kit / score now), 12 rounds, so the
best set is re-chosen each time). The engine side is one line in `ChaosSpell.weaponStrike` (`spells/chaos/_common.lua`): a
spell's strike takes `ChaosSpellFactor.forVocation(voc, nil, level)` before it is dealt, unless the factor's guard is up.
Auto attacks (ORIGIN_MELEE and ORIGIN_RANGED outside a spell) stay unscaled, so the dual wield and attack speed work of
2026-10-23 is untouched. The Thief line's ORIGIN_SPELL hits (Venom Spiral's hit, pack tools) take the same curve through the
damage event. `rotation_sim.py` reads the same table, so its numbers match. The Berserker knots at levels 100-200 were
refitted too (the 4.6% dip). Thief knots: 1.00 up to level 40, 1.02-1.08 at 60-120, 0.95 at 150, 0.89 at 230-300, 0.91 at
1000. Ninja: 1.02 at 60-90, 0.98 at 100-120, 0.91 at 150, 0.99 at 180-260, 0.88 at 270 (Shuriken Tempest's unlock), 0.84 at
300-350, 1.10 at 360-600, 1.09 at 1000. Samurai: 1.02 at 60-90, 1.04-1.12 at 100-200, 1.06 at 230-600, 1.05 at 1000.

**After**, same table (best-set score against before the kit; 100 levels checked, every 10 from 10 to 1000):

| Class | Level 100 | 150 | 200 | 300 | 450 | 600 | 1000 | Mean error | Worst level |
|---|---|---|---|---|---|---|---|---|---|
| Thief | -0.5% | -0.4% | +0.1% | -0.2% | +0.4% | 0.0% | +0.3% | 0.3% | +4.9% at 130 |
| Ninja | +0.4% | +0.1% | 0.0% | +0.2% | +0.4% | +0.4% | -0.4% | 0.5% | +5.9% at 170 |
| Samurai | +0.4% | -0.3% | 0.0% | +0.2% | +0.3% | +0.5% | -0.2% | 0.5% | +6.2% at 190 |
| Berserker | +0.1% | -0.4% | -0.3% | 0.0% | 0.0% | +0.2% | -0.2% | 0.5% | +6.4% at 250 |

1 target / 5 targets of the best set of 5 (spells only: no auto attack, no tree, no minions), before the kit -> at the
head of this change -> now:

| Class | Level | Before the kit | Head | Now |
|---|---|---|---|---|
| Thief | 300 | 321 / 836 | 362 / 929 | 322 / 827 |
| Thief | 1000 | 546 / 1420 | 604 / 1561 | 549 / 1420 |
| Ninja | 300 | 381 / 887 | 366 / 1415 | 307 / 1188 |
| Ninja | 1000 | 678 / 2623 | 620 / 2395 | 675 / 2610 |
| Samurai | 300 | 432 / 1149 | 399 / 1119 | 423 / 1187 |
| Samurai | 1000 | 707 / 1885 | 659 / 1844 | 692 / 1936 |
| Berserker | 300 | 326 / 1302 | 337 / 1257 | 337 / 1257 |
| Berserker | 1000 | 575 / 2335 | 546 / 2446 | 546 / 2446 |
| Juggernaut | 300 | 329 / 1176 | 321 / 1199 | 321 / 1199 |
| Juggernaut | 1000 | 567 / 2292 | 597 / 2161 | 597 / 2161 |
| Deadeye | 300 | 711 / 952 | 703 / 974 | 703 / 974 |
| Deadeye | 1000 | 2168 / 2666 | 2127 / 2820 | 2127 / 2820 |
| Beastmaster | 300 | 242 / 791 | 238 / 802 | 238 / 802 |
| Beastmaster | 1000 | 663 / 1823 | 694 / 1687 | 694 / 1687 |
| Elementalist | 300 | 380 / 1900 | 380 / 1900 | 380 / 1900 |
| Elementalist | 1000 | 687 / 3436 | 687 / 3436 | 687 / 3436 |
| Illusionist | 300 | 427 / 1791 | 477 / 1592 | 477 / 1592 |
| Illusionist | 1000 | 648 / 2723 | 724 / 2399 | 724 / 2399 |

Reading it: the C3 classes were already inside 0.6% of their score before the kit at 300 and 1000 (Deadeye -0.3% / -0.1%,
Beastmaster -0.5% / -0.3%, Illusionist 0.0% / -0.3%, Juggernaut -0.3% / -0.2%, Elementalist 0.0%); their 1 target and 5
target splits moved with the new spells (Illusionist 300: 1 target +12%, 5 targets -11%, the same score). Roles hold in
the model: the Deadeye leads single target (level 300 / 1000: 703 / 2127 against the Ranger's 630 / 1478), the Elementalist leads
area (5 targets 1900 / 3436 against the Mystic's 1760 / 2714 and the Berserker's 1257 / 2446). **Known and accepted:** (1) the Ninja at
level 300 moved from 1 target 366 to 307 and 5 targets 1415 to 1188 (the score equals before the kit; the kit gave it
area spells, so the same score is more area and less single target than before). The Ninja stays the line's burst class
through its auto attack (the dual wield, 609 against the Samurai's 309 at level 300 in "Thief line"). The first live
check should look at the Ninja's single target at levels 300-350 against the Shadowfist (C4 1181) and the Lich (1164).
(2) Between knots the error is up to 6% at a spell's unlock level (the factor is linear between knots).

**Pack model.** `pack_model.py` is unchanged and still reads 0.98-1.08 of the median class in every row (Elementalist the
top at 1.06-1.08, as the owner wants): its Thief line KIT numbers were computed from the kit of 2026-10-15, which is the
state this fit restores. Not changed: monster health, XP, loot, potions, heals, mana costs, cooldowns.

**Not measured.** All numbers here are the rotation model's. The measured C4 table (2026-10-11, old attribute caps) is not
re-run: it needs the test server with the harness (`zz_c4.lua`) and a client. A live pass should re-measure the 9 classes
of C2 and C3 at levels 300 and 1000 (1 target, 5 targets) and update the C4 and KIT numbers of `pack_model.py` with them.

Tests: `spell_factor_test.lua` (the Thief line's end values, three curve points, auto attacks unscaled, the strike run on a
mocked engine: a level 300 Ninja strike x0.84, unscaled inside the guard), `rotation_sim_test.py` (the line's table).

### Necromancer minions (O160, 2026-10-24; owner report: "the Necromancer's minions are still weak"; computed with minion_model.py, not measured in game)

**Why they felt weak.** On a dummy the class was fine: the C4 table above puts it at 1.0 to 1.1 of the median class, and
the minions are about half of it. In a hunt two things took the minions away.
1. A monster hit a minion whole. A monster's damage to a player goes through the pace damage curve
   (`pace_config.lua damage`, 0.85 at level 50 down to 0.40 at 1000), but a minion is no player, so it took the raw hit:
   about 2.5 times what its owner took at level 1000, with 20 armour and no evasion or potions (`necro_minions.lua`, the
   guard, only handled the owner's Banner of Bones).
2. Nothing healed a minion outside the Bone Lord's banner. A minion went into each pack with what the last one left, and
   a dead one came back only by a new cast.
Also: the total cap fell from 4 to 3 on 2026-10-18, after the C4 run, so a build with spells has fewer bodies than the
table was measured with.

**Fix.** `necro_config.lua minions`:
- `incoming = {pace = true, factor = 1.0}`: a paced monster's hit on a minion is x its pace damage curve, like the hit on
  the owner (`N.minionTaken`, applied in the guard). Bosses, rift and tower monsters are not paced and hit as before.
- `regen = {combat = 0.005, idle = 0.10, idleAfterMs = 2000}`: share of maximum health per second. Idle once no monster
  hit a minion for 2 s and the owner has no target (`N.minionRegen`, `N.minionIdle`, `necro_minions.lua think`).
- Necromancer class hit 1.0 -> 0.92: the minions now live, so the nominal hit comes down to keep the class at the median.
  The Lich and the Bone Lord keep their class factors and gain the two rules above.

**Model.** `server/tools/minion_model.py` (inputs and limits `necro_balance_config.lua`, numbers from
`tools/minion_numbers.lua`, the real config and core). Total = k(level) x (owner spells + wand + tree x minion damage x
share alive). The spells come from `rotation_sim.py`, the wand is 15% of the Mystic rotation, the minions run their
real action cycle with the two minion spells. k is solved at the C4 anchors (levels 300 and 1000, linear from 1.0 at
level 1) and the minion tree factor is 1.1, fitted to the C4 share of 49% and 50%. The hunt: `pack_model.py` packs, 40
pack cycles, 70% of the monsters' attacks land on the minions (aggro weights: warrior 2.0, skeleton 1.5, shade 0.8,
archer and mage 0.6), a monster is alive 55% of the clear time, a dead minion is raised at the next pack, the rest heal
between packs. Monster damage per minion: `armor_sim.py` stock column, 116 / 228 / 983 per second at 100 / 300 / 1000.
Build: warrior, archer, mage (the three summon spells). Uncertainty is about +-20%: the aggro split and the alive share
are assumptions, no hunt was measured.

**Before and after, Necromancer, trio, vs the median class (pack_model.py damage).**

| Level | Alive before | Alive after | Deaths per pack before | After | Total 1 target before | After | 5 targets before | After | Exp/h before | After |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 | 98% | 100% | 0.30 | 0.00 | 1.03 | 1.00 | 0.69 | 0.66 | 0.66 | 0.64 |
| 50 | 82% | 100% | 0.75 | 0.00 | 1.04 | 1.10 | 0.82 | 0.86 | 0.78 | 0.78 |
| 200 | 96% | 100% | 0.75 | 0.00 | 1.13 | 1.14 | 1.24 | 1.24 | 1.00 | 1.00 |
| 500 | 71% | 100% | 1.05 | 0.00 | 0.88 | 1.04 | 1.10 | 1.22 | 0.99 | 1.02 |
| 1000 | 73% | 100% | 3.00 | 0.00 | 0.94 | 1.11 | 1.07 | 1.19 | 1.05 | 1.09 |

One minion now (class hit 0.92 included), damage per second with both spells on 1 / 5 targets:

| Level | Kind | Hit | Health | Plain dps | 1 target | 5 targets |
|---|---|---|---|---|---|---|
| 50 | warrior | 24 | 1490 | 12.0 | 16.1 | 27.0 |
| 200 | mage | 109 | 1488 | 54.5 | 73.5 | 123.2 |
| 500 | archer | 202 | 3227 | 101.2 | 136.7 | 221.1 |
| 1000 | mage | 385 | 6024 | 192.5 | 259.9 | 436.1 |

O285 (2026-10-28, hunting level = pool level; the base health curve was re-fitted, `minion_model.py` prints the same table
except the pack): a hunt pack at level 8 now deals 409 to the set (it was 148; the pack is a pool level 8 one, whose
health the curve leaves whole under level 10), the set survives 3.9 packs there (10.8), experience per hour 0.59 of the
median (0.64 above) and all the other levels within 0.02 of the table (pack damage on the set 751 / 1482 / 3873 against 642 /
1557 / 4186 at 50 / 200 / 500). `minion_model.py --check` passes with its limits unchanged.

The 5 target ratio sits
at 1.2 from level 200: the minion area spells. Level 50 on 5 targets (0.86) and level 8 are the known low gap: the
median class has its area spells and the Necromancer has not. A nominal raise would run ahead at 200.

**CI limits** (`necro_balance_config.lua limits`, `minion_model.py --check`, `minion_model_test.py`): trio alive at
least 90% of the fight, a full set survives 1.5 packs at 1000, minion share 35-60%, 1 target 0.95-1.15 of the median,
5 targets 0.85-1.25, experience per hour 0.75-1.15. Unit tests: `necro_test.lua` (`N.minionTaken`, `N.minionRegen`,
`N.minionIdle`).

**Live run (O345-O347, 2026-10-31, local server, level 347 Necromancer, no gear, four then eight Plagueroots of level 350).**
At `incoming.factor` 1.0 the trio melted: the mage (2.2k health) died in under 1 s, a warrior went from 6.7k to 0.5k in
2 s, about 1400 damage a second from each monster after the pace curve. The model's `monsterDps` said about 260 (its armour
estimate missed the area attacks, which hit every minion at once). Changes: `minionLive` 5.5 on `monsterDps` (the run; minion model only, the wolf model keeps `monsterDps`),
`incoming.factor` 0.25, the mage's health `mult` 0.6 -> 0.85. Same run after: four monsters take about 700 a second off a
warrior (it holds about 9 s under all four, regenerating when they turn away), eight still kill the trio in about 10 s.
`minion_model.py --check` passes (full set survives 2.4-4.8 packs, alive 100%). Seen in the run: the warrior casts
Sundering Cleave and Whirling Bones, the mage Static Nova and Arc Bolt. Arc Bolt now throws an energy ball with a purple
burst, so it reads apart from the plain hit. A minion whose owner's target is out of reach (or who has none) hits the
nearest enemy in reach (`N.minionTarget` `nearby`; a warrior in the pack stood still before), and the warrior's taunt fires
whenever monsters stand next to it, with a red flash (only a sound effect before, and only with an owner target).

**Raise Bone Archer back (O350, 2026-10-31; owner: "de volta o minion archer também"; computed, not measured in game).**
The archer is a summon spell again: id 40, `vael oss vex`, level 12, 35 mana, 4 s, the whole line. Splinter Volley keeps
id 193, so every class keeps 13 attack spells. Risen Archer: range 5, physical, hit x1.25 (the mage x1.35, the warrior
x1.0), health x0.85 (like the mage since O345; 0.6 before O254). Its spells: Piercing Shot x2.4, 8 s; Arrow Rain x1.2,
radius 2 at the target, 12 s. The model trio is warrior, archer, mage again (`necro_balance_config.lua`). `minion_model.py`
before (warrior, warrior, mage) and after, the trio rows:

| Level | Trio health before / after | Ratio 1 target before / after | Ratio 5 targets before / after | Exp/h ratio before / after |
|---|---|---|---|---|
| 50 | 3683 / 2896 | 1.02 / 1.05 | 0.85 / 0.87 | 0.77 / 0.77 |
| 200 | 11036 / 8680 | 1.06 / 1.09 | 1.07 / 1.09 | 0.94 / 0.94 |
| 500 | 23938 / 18827 | 0.99 / 1.03 | 1.22 / 1.24 | 1.08 / 1.08 |
| 1000 | 44678 / 35140 | 1.06 / 1.10 | 1.20 / 1.23 | 1.10 / 1.11 |

The archer hits harder than a second warrior and has less health; the trio stays alive 100% of the fight. Every limit
holds (ratio 1 target 0.95-1.15, 5 targets 0.84-1.25), so the class hit stays 1.0 (0.97 moved the ratios by 0.01: the C4
anchor takes most of the factor out). `pack_model.py`, `boss_model.py`, `companion_model.py` and `weakness_model.py` pass
unchanged (`weakness_model.py` knows the archer's 4 s cooldown).

### Attack spell parity (2026-10-23; owner: "veja quantas magias de ataque cada classe tem. devem ter a mesma quantidade"; computed, not measured in game)

**Counting rule.** An attack spell is an `<instant group="attack">` of `spells_chaos.xml`, or a `stock_spells.csv` row of
group attack, counted once per vocation. Snares, Feral Command, Corpse Explosion and the debuff strikes count. Minions,
supports and heals do not. `tools/ci/check_attack_counts.py` counts by class line and by ascension (`--table` prints it);
`check_attack_counts_test.py` tests the counter. Both run in CI ("Attack spell parity").

Before: Warrior 8, Juggernaut 8, Berserker 9, Ranger 8, Deadeye 9, Beastmaster 7, Mystic 10, Elementalist 10, Illusionist
7, Thief 5, Ninja 7, Samurai 6, Monk 4, Shadowfist 7, Iron Sage 6, Necromancer 4, Lich 5, Bone Lord 3, Templar 3,
Inquisitor 4, Sentinel 3. After: **10 for all 21** (11 after O254, below). The target is the highest count (Mystic and Elementalist). 37 new spells fill 77 class slots (Warrior 2, Juggernaut 2, Berserker 1, Ranger
2, Deadeye 1, Beastmaster 3, Illusionist 3, Thief 5, Ninja 3, Samurai 4, Monk 6, Shadowfist 3, Iron Sage 4,
Necromancer 6, Lich 5, Bone Lord 7, Templar 7, Inquisitor 6, Sentinel 7). Each fills a thin level band of its class, and
each line has single and area spells. Numbers: `attack_kit_config.lua` (fitted with `rotation_sim.py`), the XML and
`rotation_model.csv` (`tests/attack_kit_test.lua` checks that all three agree). The cast is data driven
(`data/spells/chaos/_attackkit.lua`, pure rules in `attack_kit_core.lua`). The hit uses the school of the class: melee,
distance and magic strikes, the Monk's chi, the Templar's holy strike, the Necromancer's death damage, the Thief's blade
and shuriken weapon strikes. Every one has a `kindOverride` in `chaos_supports_config.lua`, so none is listed as Support.

| Spell | Classes | Level | Shape | School | Mana |
|---|---|---|---|---|---|
| Gorehook | Warrior, Juggernaut, Berserker | 130 | dot | melee | 115 |
| Rift Cleaver | Warrior, Juggernaut | 220 | line | melee | 135 |
| Sunspear | Ranger, Deadeye, Beastmaster | 160 | single | distance | 115 |
| Arrowstorm | Ranger, Beastmaster | 220 | circle | distance | 85 |
| Packhunter's Dart | Beastmaster | 140 | single | distance | 50 |
| Phantom Needles | Illusionist | 130 | single | magic | 275 |
| Mirror Shards | Illusionist | 170 | around | magic | 345 |
| Dreamrot | Illusionist | 230 | dot | magic | 470 |
| Gutting Slash | Thief, Ninja, Samurai | 100 | single | blade | 60 |
| Razor Rain | Thief, Ninja, Samurai | 130 | circle | shuriken | 75 |
| Venom Spiral | Thief, Ninja | 150 | dot | spell | 85 |
| Crescent Cut | Thief, Samurai | 170 | wave | blade | 85 |
| Last Breath | Thief, Samurai | 230 | single | blade | 150 |
| Hollow Knuckle | Monk, Shadowfist, Iron Sage | 70 | single | monk | 45 |
| Quaking Stomp | Monk, Iron Sage | 90 | around | monk | 60 |
| Chi Lance | Monk, Shadowfist | 120 | line | monk | 145 |
| Cleaving Heel | Monk, Iron Sage | 150 | single | monk | 60 |
| Tidal Palm | Monk, Iron Sage | 190 | wave | monk | 75 |
| Skysplitter Fist | Monk, Shadowfist | 250 | single | monk | 220 |
| Marrow Bolt | Necromancer, Lich, Bone Lord | 70 | single | necro | 135 |
| Wraithwind | Necromancer, Lich, Bone Lord | 90 | wave | necro | 180 |
| Gravewail | Necromancer, Lich, Bone Lord | 110 | circle | necro | 200 |
| Blightbrand | Necromancer, Lich, Bone Lord | 135 | dot | necro | 310 |
| Soulrend Beam | Necromancer, Lich, Bone Lord | 170 | line | necro | 270 |
| Crypt Collapse | Necromancer, Bone Lord | 210 | circle | necro | 415 |
| Ossuary Surge | Bone Lord | 250 | around | necro | 365 |
| Hallowed Cut | Templar, Inquisitor, Sentinel | 80 | single | templar | 115 |
| Censer Swing | Templar, Sentinel | 100 | around | templar | 135 |
| Penitent Lash | Templar, Inquisitor | 120 | wave | templar | 145 |
| Martyr's Pyre | Templar, Sentinel | 140 | dot | templar | 145 |
| Bell of Reckoning | Templar, Inquisitor, Sentinel | 160 | circle | templar | 165 |
| Lance of Vigil | Templar, Inquisitor | 190 | line | templar | 185 |
| Sanctum Verdict | Templar, Sentinel | 230 | single | templar | 290 |
| Heretic's Brand | Inquisitor | 90 | single | templar | 175 |
| Zealot's Wrath | Inquisitor | 200 | around | templar | 170 |
| Bulwark Slam | Sentinel | 110 | single | templar | 125 |
| Rampart Quake | Sentinel | 210 | around | templar | 175 |

(Mana shown is the cost after the 0.6 mana cut.)

**Cooldowns.** The ladder ("Cooldown ladder") gives every class's attack spells 2, 4 ... 20 s by damage, so a class with
10 spells has all ten rungs and its older spells moved. Moved cooldowns: Headsman's Hurl 16 to 20 s (the only stock
change: `stock_spells.csv`, `spell_timings.csv`, client `spellfix.lua`). In `spells_chaos.xml` the ladder re-ranked the
Chaos attack spells of the lines with new spells; the diff of the file is the list. Examples: Withering Curse 4 to 8 s,
Consecration 6 to 18 s, Judgement 4 to 12 s, Rift Cleaver 14 to 16 s, Bewitching Hex 10 to 6 s, Colossus Fall, Palm
Shockwave, Pressure Points and Iron Chain.

**Spell cap.** The cap of 15 per class became **20** (`patch_spell_cap.py` `MAX_SPELLS`; the Bone Lord reaches 20).
The pinned kit sizes: Warrior 17, Juggernaut 17, Berserker 16, Ranger 17, Deadeye 16, Beastmaster 17, Mystic 15,
Elementalist 14, Illusionist 18, Thief 15, Ninja 16, Samurai 17, Monk 13, Shadowfist 13, Iron Sage 15, Necromancer 18,
Lich 18, Bone Lord 20, Templar 11, Inquisitor 12, Sentinel 14. The 37 ids are base ids the cap retired, free at install
(`spell_ids_test.lua` reads them from the cap table); in the client they are in `ChaosCappedSpells` and `spellfix.lua`
moves the stock entry to id + 1000.

**Class factor retune** (`spell_factor_config.lua`, "Class spell factor"): Deadeye 1.19, Ranger 1.06, Monk 0.87, Lich
0.82, Inquisitor 0.75, Shadowfist 0.74, Illusionist 0.73, Elementalist 0.7, Templar 0.6, Necromancer 0.59 (was 0.8),
Bone Lord 0.59 (was 0.7), Sentinel 0.57 (was 0.6). The Beastmaster lost its 1.25. The Thief line has none: its strikes
are weapon hits, so strength is set per spell.

**Balance.** Best-set score (1 target + 0.25 x pack, `rotation_sim.py`) against before the kit, at levels 300 / 600 /
1000 (positive is stronger):

| Class | 300 | 600 | 1000 |
|---|---|---|---|
| Warrior, Juggernaut, Berserker, Iron Sage, Mystic, Elementalist | within 4% | within 4% | within 4% |
| Ranger, Illusionist, Monk, Templar, Inquisitor, Sentinel | within 4% | within 4% | within 4% |
| Deadeye | +8% | -4% | -4% |
| Beastmaster | +14% | -8% | -9% |
| Thief | +12% | +11% | +10% |
| Ninja | +1% | -9% | -9% |
| Samurai | -5.5% | -5% | -5% |
| Necromancer | +12% | -1% | -10% |
| Lich | +9% | -1% | -8% |
| Bone Lord | +12% | 0% | -11% |
| Shadowfist | +14.5% | -6% | -7% |

Known gaps, accepted: (1) early levels 30 / 60 / 100 dip for Necromancer (-26 / -36 / -17%), Bone Lord (-16 / -33 /
+12%), Monk (-19 / -17 / -16%), Beastmaster (-20 / -20 / -17%), Templar (0 / -25 / -6%), Inquisitor (+7 / -36 / -2%),
Sentinel (-5 / -43 / -8%): the ladder rungs shift (Consecration 6 to 18 s) and one factor per class cannot fix low and
high levels together. (2) Level 200 spikes: Illusionist +42%, Ranger +27%, Deadeye +28%. (3) The Thief is +10 to 12%
(no factor). (4) The helper's best 5 of 10 keeps a 4 to 6 s gap at high levels for Beastmaster, Illusionist, Necromancer,
Lich, Bone Lord, Templar and Sentinel. `rotation_sim.py --ladder --check` and `--mana --check` pass. The
`weapon_power_config.lua` `distance` row fell at levels 500 and up when regenerated (`weapon_sim.py --power --write`):
its reference is the Ranger rotation, which changed.

### Line spell quests, level 500 attacks (phase 2, 2026-10-28; computed, not measured in game)

Seven attack spells, one per line, `needlearn="1"` and level 500: only the quest teaches them (server/README.md "Line spell quests").
Every class and ascension has 12 attack spells; cooldown 13 s, group cooldown 2 s, mana 1.2 x the reference spell (the costs in the table follow the references of 2026-10-28), coefficients 1.25 x it
(`attack_kit_config.lua`, `quest = 1`; `rotation_model.csv` has the matching rows; `attack_kit_test.lua` checks both). The reference
and the numbers:

| Spell (id) | Reference | Kit terms | Mana |
|---|---|---|---|
| Keepfall (142) | Headsman's Hurl | P 0.17-0.20, base 17-40, scale 1.6 (1.28 x 1.25) | 30 (72 before 2026-10-28) |
| Moonshard Rain (149) | one volley of Hail of Dawn (4 arrows x 1.1) | scale 27.5 (4 x 1.1 x 1.25 x 5: the kit's level term is level / 5), P 0.0042-0.0068, ML 0.1-0.16, base 3-6 | 576 |
| Prismatic Rupture (152) | Falling Pyre, without its burn | ML 6.6-10.8, base 145-265, scale 1.5 (1.2 x 1.25) | 840 (504) |
| Eclipse Edge (155) | Last Breath | P 0.1808-0.2893, base 20-40, scale 1.25 | 180 |
| Soulflay Wave (158) | Crypt Collapse | ML 15.325-24.52, base 20-40, scale 1.25 | 498 |
| Thousand-Echo Palm (172) | Skysplitter Fist | P 0.3086-0.4938, base 20-40, scale 1.25, finisher | 264 |
| Pyre of Absolution (177) | Sanctum Verdict | P 0.3565-0.5704, ML 0.5-0.8, base 20-40, scale 1.25 | 174 (348) |

Deviation: the spec says 1.25 x Hail of Dawn for the Ranger. Hail of Dawn is three volleys and already about 64% of the Ranger's
best set at level 300; 1.25 x the whole cast as a circle would raise that set by about 80% and the distance weapon power to 2.1 at
level 500. Moonshard Rain takes one volley (a third). (Phase 3 undid these side effects: the quest spells are measured apart from the baseline, `weapon_power_config.lua` and the factor knots are back to their pre-quest values.) Effect on the rest in phase 2, all regenerated then: the distance weapon power at level 500
1.25 -> 1.40, the wand 1.92 -> 2.07, melee 1.00 -> 1.01 (`weapon_power_config.lua`); one knot {500, 0.55} for the Necromancer in
`spell_factor_config.lua` (its 5-target total at level 500 was 1.26 of the median class, limit 1.25). Phase 3 trimmed these coefficients and added class factors (below, "Line spell quests, level 1200 ultimates"). The ladder does not rank these spells (`rotation_sim.py` `QUEST_COOLDOWN`).

### Line spell quests, level 1200 ultimates (phase 3, 2026-10-28; computed, not measured in game)

Seven ultimate attack spells, one per line, `needlearn="1"`, level 1200, `quest = 3` (`attack_kit_config.lua`, `rotation_model.csv` flag
`ultimate`, `attack_kit_test.lua` checks both). Every class and ascension has **13** attack spells. Cooldown 35 to 50 s, group
cooldown 2 s, mana 3 x the reference spell, off the cooldown ladder. The spec said 3.5 x the coefficients of the line's 13 s spell; the
owner then asked for class flavor (2026-10-28), so each scale is fitted to the line's role. Target: the ultimate adds about 9% of the
best set's score at level 1200 (score = 1 target + 0.25 x pack, `rotation_sim.py`).

| Spell (id) | Line, role | Reference (x 3.5 would add) | Kit terms | Shape | Cooldown | Mana |
|---|---|---|---|---|---|---|
| Judgment of Iron (148) | Warrior, mixed | Colossus Fall, two blows (15.5%) | P 0.052-0.093, base 20-40, scale 4.7 | around, radius 3 | 45 s | 285 (720) |
| Dawnbreaker Shot (151) | Ranger, boss burst | Sunspear (3.5%) | P 0.1235-0.1976, base 20-40, scale 6.6 | piercing line of 8 | 40 s | 345 |
| Eclipse of Ruin (154) | Mystic, area | Glacial Doom, three waves of x 1.9 (37%) | ML 3.5-6.5, base 80-160, scale 6.4 | circle radius 5, range 7 | 50 s | 4950 (3960) |
| Death Between Heartbeats (157) | Thief, boss burst | Last Breath (19%) | P 0.1808-0.2893, base 20-40, scale 1.2, critical x 1.75 | single, melee | 35 s | 450 |
| Funeral of Kings (160) | Necromancer, area | Splinter Volley (18%) | ML 15.85-25.36, base 20-40, scale 2 | circle radius 5, range 6 | 50 s | 1200 |
| Heaven's Ninth Gate (174) | Monk, boss burst | Skysplitter Fist (14.5%) | P 0.3086-0.4938, base 20-40, scale 2.5, finisher | single, melee | 40 s | 660 |
| Hammer of Ember Dawn (237) | Templar, mixed | Sanctum Verdict (19%) | P 0.3565-0.5704, ML 0.5-0.8, base 20-40, scale 1, main 2 | circle radius 2, range 3 | 45 s | 435 (870) |

Scales below 3.5 x overshot (measured as a fixed share of the best set, before the class factors) (the percentages in the table are what 3.5 x added to the line's mean); the Ranger line is the one that
needed more (the line's sets are the strongest of the game and Sunspear is a 10 s single hit).

**Shapes by role.** Boss bursts (Thief, Monk, Ranger): one heavy hit, little or no area. Area lines (Mystic, Necromancer): the biggest
radius (5) at a lower hit per target. Mixed (Warrior, Templar): a ring or a circle around a heavy centre. Mechanics, all in the
attack kit: Death Between Heartbeats hits x 1.75 (`critAbove = {hp = 50, mult = 1.75}`) a target above half health, with the crit
effect of `ChaosCombatFx`; Heaven's Ninth Gate is a chi finisher (the hit grows with the chi spent, `ChaosMonk.finisherScale`);
Hammer of Ember Dawn hits its target x 2 (`main = 2`) and every other enemy within 2 sqm once; Dawnbreaker Shot is a line that hits
every enemy in its 8 tiles. Effects: big 7x7 and 9x9 effects swap in by name (`chaos_big_fx.lua`, spells 148, 151, 154, 160, 237).

**Shape of the gain at level 1200, measured with the line coefficients before the class factors (best-set damage the ultimate adds, in percent of the set, mean of the line's three classes; the model counts
the cast as one attack group cooldown the set loses: gain = (hit - 2 s x set damage per second) / cooldown; a chi finisher at 4 chi).**

| Line | Role | 1 target | 5 targets | Score |
|---|---|---|---|---|
| Warrior | mixed | 7.1 | 10.9 | 8.9 |
| Ranger | boss burst | 11.4 | 6.0 | 8.8 |
| Mystic | area | 7.6 | 10.7 | 9.0 |
| Thief | boss burst | 16.8 | 0.6 | 9.2 |
| Necromancer | area | 6.0 | 12.5 | 8.7 |
| Monk | boss burst | 18.1 | 0.4 | 8.9 |
| Templar | mixed | 11.1 | 7.0 | 9.0 |

Single classes inside a line differ (the classes of one line share the spell and have different sets): Ranger 8.1 / Deadeye 5.9 /
Beastmaster 20.1 percent on one target, Mystic 10.5 / Elementalist 5.0 / Illusionist 7.2.

**The rotation cap.** The ultimate is not one of the 5 (owner 2026-10-28). `rotation_sim.py`: the flag `ultimate` keeps it out of
every pool, set and preset (`prepare(..., ultimates=True)` returns it), `with_ultimates` adds its gain on top of the best set
(`analyse()['best']`: `dps1` / `dps5` include it, `base1`, `ult1` ... are the parts), the data file lists it as `ultimate = id` per
class, and `--ladder --check` fails on an ultimate whose cooldown is not 35 to 50 s or whose level is not 1200. The client helper
(`autorotation.lua`) puts it first in the rules, one monster, when the character can cast it, and `MAX_SPELLS` stays 5.

**Quest gain, measured apart from the baseline (owner 2026-10-28).** A character without the quests must not pay for them, so the
class factor knots of `spell_factor_config.lua` are exactly what they were before the quest spells (commit 6ee032d5; the Necromancer
knot {500, 0.55} of phase 2 is gone, `minion_model.py` does not need it on the baseline). Every balance model (`rotation_sim.py`
default, `pack_model`, `minion_model`, `boss_model`, `weapon_sim --power`, `tower_model`, `progression_model`) measures a
character **without** quest spells: `analyse(..., quest=0)`, `weapon_power_config.lua` is back to its pre-quest values. The quest gain is
reported on its own: `python3 -I server/tools/rotation_sim.py --quest` prints per class the gain of the level 500 attack (Q1) at levels
500, 600, 800 and 1000 and of the ultimate (Q3) at 1200 over the baseline best-set score; `--check` fails when the mean of Q1 at 500,
600 and 800 is outside 3-6%, a single one of those levels outside 1.5-9%, or Q3 outside 6-12%. Q1 is a fixed swap into the baseline
set (the set search jumps between sets, so a new search made the gain noise); level 1000 was printed, not checked, because a 13 s
attack often finds no slot there that keeps the 2 s rhythm (checked since 2026-10-28, with a factor curve where one number cannot hold it).

**Trimmed Q1, class factors.** Q1 at 1.25 x the reference added 8 to 33% to the best set; the coefficients were cut to about a half
(Keepfall scale 1.6 -> 0.98, Moonshard Rain 27.5 -> 9.4, Prismatic Rupture 1.5 -> 1.18, Eclipse Edge 1.25 -> 1, Soulflay Wave 1.25 ->
1.1, Thousand-Echo Palm 1.25 -> 0.65, Pyre of Absolution 1.25 -> 0.62). A spell is shared by three classes whose sets differ, so one
coefficient added 0 to 12% inside a line; `quest_spell_scale_config.lua` holds a factor per class and spell (0.24 to 1.37; the attack
kit applies it, `A.classFactor`; the tool reads it). Q1 is fitted to about 4.5% of the class at levels 500-800, Q3 to about 9% at
1200 on top of Q1. The factor of the Beastmaster's Dawnbreaker Shot is 0.39 (its set is the weakest of the Ranger line), the
Shadowfist's Thousand-Echo Palm 0.25 (a finisher the small Shadowfist set uses very well). Gains (percent of the baseline best-set
score; the table is the state after the class identity pass of 2026-10-28, see below the table):

| Class | Q1 at 500 / 600 / 800 / 1000 | Q1 at 1200 | Q3 | Both |
|---|---|---|---|---|
| Warrior | 5.1% / 4.6% / 4.0% / 3.8% | +3.5% | +9.0% | +12.5% |
| Juggernaut | 4.8% / 4.5% / 4.0% / 5.8% | +5.5% | +9.0% | +14.6% |
| Berserker | 3.8% / 3.6% / 6.2% / 5.8% | +5.3% | +9.0% | +14.3% |
| Ranger | 3.2% / 3.7% / 4.7% / 5.2% | +6.1% | +7.5% | +13.7% |
| Deadeye | 4.4% / 4.5% / 4.7% / 4.8% | +4.9% | +9.0% | +13.9% |
| Beastmaster | 4.5% / 4.6% / 4.4% / 4.4% | +4.6% | +9.2% | +13.8% |
| Mystic | 5.9% / 5.4% / 4.7% / 4.1% | +3.4% | +10.2% | +13.6% |
| Elementalist | 4.8% / 4.5% / 4.1% / 3.8% | +3.5% | +9.0% | +12.4% |
| Illusionist | 3.8% / 4.4% / 5.2% / 5.9% | +6.1% | +7.6% | +13.6% |
| Thief | 6.1% / 5.8% / 5.2% / 4.8% | +4.1% | +9.7% | +13.8% |
| Ninja | 5.2% / 5.0% / 3.6% / 3.4% | +3.0% | +10.5% | +13.5% |
| Samurai | 5.2% / 5.0% / 4.6% / 3.0% | +2.7% | +10.4% | +13.1% |
| Necromancer | 4.5% / 4.5% / 4.5% / 4.6% | +4.5% | +8.7% | +13.3% |
| Lich | 4.9% / 4.7% / 4.2% / 3.9% | +3.4% | +9.0% | +12.4% |
| Bone Lord | 4.5% / 4.5% / 4.5% / 4.4% | +4.6% | +8.8% | +13.4% |
| Monk | 4.6% / 4.6% / 4.6% / 4.5% | +4.3% | +8.9% | +13.2% |
| Shadowfist | 4.6% / 4.6% / 4.6% / 4.6% | +4.6% | +9.1% | +13.6% |
| Iron Sage | 4.6% / 4.5% / 4.3% / 3.9% | +3.4% | +9.0% | +12.4% |
| Templar | 5.0% / 4.7% / 4.0% / 3.4% | +2.6% | +10.4% | +12.9% |
| Inquisitor | 5.0% / 4.7% / 4.2% / 3.8% | +3.2% | +9.0% | +12.2% |
| Sentinel | 4.7% / 4.6% / 4.3% / 4.1% | +3.8% | +9.1% | +12.9% |

A full quester is +12 to 15% at level 1200 for every class (the pass of 2026-10-28; before it the Beastmaster was +19%, the Necromancer and
the Bone Lord +9% with 0% from Q1 at 1000 and 1200: Soulflay Wave found no slot, and the Bone Lord's best set changes between levels 880
and 900). Cleave and pack targets were not touched in phase 3. The numbers above in this section for the ultimates' scales (4.7, 6.6, 6.4, 1.2, 2, 2.5, 1) are the line coefficients; the
class factor is on top (about 0.8 to 1.0 for most classes).

**Quest gains after the class identity pass (2026-10-28).** A factor in `quest_spell_scale_config.lua` is a number or a curve `{{level,
factor}, ...}` (flat below the first point, linear between points, the last point's value above it; `A.classFactor` and
`rotation_sim.py` `quest_factor`). One number could not hold a class whose best set drifts away from the spell as the level grows:
Soulflay Wave needs 0.29 / 0.44 / 0.53 / 0.65 for the Necromancer at levels 500 / 800 / 1000 / 1200 and 0.17 / 0.32 / 0.36 (at 880) /
1.26 (at 900) / 1.30 / 1.45 for the Bone Lord (Q1 about 4.5% at every level from 500 to 1200 now), Moonshard Rain 0.77 / 0.67 / 0.63 /
0.58 for the Beastmaster (it gained 3% at 500 and 10% at 1200). Flat changes: the Ranger Moonshard Rain 0.81 -> 0.77 and Dawnbreaker
Shot 0.87 -> 0.78, the Mystic Prismatic Rupture 0.85 -> 0.89 and Eclipse of Ruin 0.71 -> 0.78, the Illusionist Eclipse of Ruin 0.97 ->
0.87, the Ninja Death Between Heartbeats 0.81 -> 0.89, the Templar Hammer of Ember Dawn 0.88 -> 0.97. `rotation_sim.py --check` now
holds Q1 at 1.5-9% at levels 500, 600, 800, 1000 and 1200 (was 500-800), both quests at 12-15% at level 1200, Q3 at 6-12%. The Thief's
and the Samurai's gains moved a little with the pack tool change of the same pass.

### Line spell quests, level 800 buffs (phase 4, 2026-10-28; computed, not measured in game)

Seven buffs, one per line, `needlearn="1"`, level 800, support group, cooldown 90 s, group cooldown 2 s, no pacify and no lock on other
spells (`quest = 2` in `spellquest_config.lua`). They are no attack spells: the count of 13 stays, `rotation_model.csv` has no row (the
simulator reads attack spells only) and every balance model measures a character without quest spells, so no model moves. The
numbers are the spec's and live in `data/scripts/chaos/quest_buffs_config.lua`.

| Buff (id) | Line | Time | Mana | Effect |
|---|---|---|---|---|
| Ironbound Oath (143) | Warrior | 20 s | 150 | melee skill +20%, shielding +25% |
| Unblinking Gaze (150) | Ranger | 20 s | 300 | distance skill +25%, critical chance +10 points |
| Veil of Whispers (153) | Mystic | 20 s | 400 | magic level +15%, 1% of the maximum mana every second |
| Shroud of Knives (156) | Thief | 15 s | 200 | melee and distance skill +20%, evasion +10 points |
| Dirge of the Legion (159) | Necromancer | 20 s | 300 | minion hits +25%, death spell damage +10% |
| Lotus Stance (173) | Monk | 15 s | 200 | +1 chi on a weapon or fist hit, evasion +10 points |
| Mantle of Dawn (178) | Templar | 20 s | 250 | damage taken -15%, the holy strike after a melee hit +20% |

**How big.** Each buff is up 15 to 20 s of every 90 s, about a fifth of the time when the helper recasts it at the cooldown. The
percents are the spec's and were not cut; their effect on damage was not measured (the models do not see support spells). The skill
percents act through the skill level, the critical chance of the Gaze is +10 points on the x1.5 hit. The evasion is added to the line's
(Thief 8, Ninja 12, Samurai 5, Monk 6, Shadowfist 8, Iron Sage 4 percent). If play data says a buff is too strong, the knobs are the
numbers in `quest_buffs_config.lua`; a change needs no other file.

**Mechanics that were missing and their hooks.**
- Evasion on top of the line's: `ChaosClasses.dodges(voc, isWeapon, roll, extra, scale)` (the Thief line) already took `extra`; the
  caller adds `ChaosQuestBuffs.evadeBonus(player)`. `ChaosMonk.dodges(voc, isWeapon, roll, noDodge, extra)` gained `extra` (Scarred
  Discipline still removes the evasion, buff included).
- Chi: `monk_combat.lua` gives `perWeaponHit` plus Lotus Stance's 1 on a melee weapon or fist hit (the same interval rule).
  "Basic strikes" are the auto attack; the builder spell is as before.
- Minions: `ChaosNecro.hitBonus(player, banner)` is Banner of Bones' bonus plus Dirge's, passed to `ChaosNecroCore.minionHit`.
- Death spells: `ChaosPassiveDealt` (`passivetree_effects.lua`) multiplies the death part of an `ORIGIN_SPELL` hit of a caster under
  Dirge by 1.1, never inside the spell factor guard (minion hits) or a keystone proc. One condition lookup, only for death spell hits.
- Templar: `ChaosTemplar.damageTakenFactor(aura, aegis, share, extra)` and `radiantDamage(vocation, hit, isPlayer, share, mult)`.
  "Holy strike" is the Radiant Strike after a melee hit, not the line's holy spells.
- Veil of Whispers adds a regeneration condition (sub id 72077) beside the buff's own; the buff bar shows the buff only.

**Helper.** `game_helpersupport/supportspells.lua` `KINDS` lists the seven as `auto = 'timer'`: Auto setup writes a Timer rule for the
buff the character knows, first among the class buffs (the highest level), cooldown 91 s, cast in fights. The 5-spell attack rotation
is not touched.

### Support to attack (O254, 2026-10-26; owner: faster, more fluid fights, more attack spells and fewer support spells; computed, not measured in game)

**Counts.** One weak support per class line became an attack spell, so every class and ascension has **11** attack spells
(was 10; `check_attack_counts.py` `ATTACK_SPELLS = 11`). Own supports (not the 9 shared ones, not heals) before and after:
Warrior 3/3, Juggernaut 3/2, Berserker 2/2, Ranger 3/2, Deadeye 3/2, Beastmaster 4/3, Mystic 1/1, Elementalist 1/0,
Illusionist 3/3, Thief 3/3, Ninja 4/3, Samurai 5/5, Monk 1/0, Shadowfist 1/0, Iron Sage 3/2, Necromancer 4/3, Lich 4/3,
Bone Lord 6/5, Templar 0/0, Inquisitor 1/0, Sentinel 2/2. Attack spells in `spells_chaos.xml` per class: +1 each. No heal
was touched; every class keeps its only sustain heal; tank and party auras that define the support ascensions stay.

| Old support | New attack spell | Classes | Level | Shape | Why this one |
|---|---|---|---|---|---|
| Bastion Cry (taunt buff) | Bastion Cry | Warrior, Juggernaut, Berserker | 340 | wave | pure buff, the line keeps its guard spells |
| Wildstride (move buff) | Gale Volley | Ranger, Deadeye, Beastmaster | 240 | line | speed is the base speed already; the line lacked a 240 hit |
| Blood Pact (self cost buff) | Crimson Covenant | Mystic, Elementalist, Illusionist | 200 | dot, 6 ticks | trade hp for power slowed the rotation |
| Smoke Bomb (evade buff) | Smoke Bomb | Thief, Ninja, Samurai | 200 | around r1 | the trio kept 3 other utility spells |
| Raise Bone Archer (minion) | Splinter Volley | Necromancer, Lich, Bone Lord | 270 | circle r1 | weakest minion; the archer hit like the other two |
| Mistborne Step (dash buff) | Mistborne Strike | Monk, Shadowfist, Iron Sage | 190 | wave, finisher | dash is in the roll already |
| Zealotry (stack buff) | Crusader's Sweep | Templar, Inquisitor, Sentinel | 250 | wave | buff stack was never worth a slot |

Each new spell keeps the id of the support, so the icon cell, the buff-bar slot and the pt-BR key stay. The files
`wildstride.lua`, `blood_pact.lua`, `raise_archer.lua`, `mistborne_step.lua`, `zealotry.lua` and the monster
`necro_risen_archer.xml` are deleted; `bastion_cry.lua` and `smoke_bomb.lua` were rewritten; the others are
data driven (`attack_kit_config.lua`). Each has a `kindOverride` (`chaos_supports_config.lua`) and a row in
`rotation_model.csv`; icons are renamed in `gen_spell_icons.py` and `chaos_spell_icons.csv` at the same cell.

**Damage.** The coefficients are scaled from the comparable attack spell of the same class and level (same shape and
school, the nearest level), then the cooldown follows the ladder ("Cooldown ladder"). The ladder re-ranked the cooldowns
of the lines that gained a spell; the diff of `spells_chaos.xml` is the list.

**Class spell factor.** The new high-level spells moved the best sets (Ranger +13%, Iron Sage +22%, Monk +5%, Lich +19%
at 5 targets). Each knot from level 150 up of `spell_factor_config.lua` that moved by more than 2% (best-set score, 1
target + 0.25 x pack) was multiplied by before / after, twice; now none is off by 2%. `spell_factor_test.lua` has the new
numbers. Knots below 150 are untouched. `weapon_power_config.lua` was regenerated (`weapon_sim.py --power --write`).

**Necromancer minions.** Without the archer the trio is warrior, warrior, mage (`necro_config.lua`, `necro_core.lua`);
the Necromancer's own hit is 1.0 in `necro_balance_config.lua`. `minion_model.py --check` passes with its limits; the
legacy numbers test builds `mages`.

**Dead code removed (cleanup after O254).** The buff-bar rows `blood_pact`, `wildstride`, `roll` and `zealotry`
(`chaos_buffs.lua`) and their icons (`buffs/`, `buffs_painted/`, `gen_buff_icons.py`), the SUBIDs `blood_pact` and
`wildstride` (`ChaosSpell.SUBID`), the Zealotry stack mechanic (`templar_aura_core.lua` `zealotry` config, `zealHit`,
`zealStacks`, `zealMultiplier`, the damage factor in `templar_combat.lua`) and the Monk roll hooks (`monk_chi_core.lua`
`evasion.roll`, `rollMs`, `step`, the `rolling` argument of `dodgeChance` / `dodges`, the check in `monk_combat.lua`).
`ids.spell.zealotry` is now `crusadersSweep` and `mistborneStep` is `mistborneStrike` (same ids 250 and 67). The condition
sub ids **71001, 71033, 71051 and 71074 stay reserved and are never reused** (nothing sets them; a character online
during the update may still carry one until it runs out, the bar just does not show it). `raise_archer` had no buff row.

### Wolf spells (O332, 2026-10-29; tester: "a necromancer, but with wolves"; computed with rotation_sim.py and companion_model.py, not measured in game)

The Beastmaster's two arrow area spells, Arrowstorm (220) and Gale Volley (240), became Ranger and Deadeye spells only; the Beastmaster has
**Pack Howl** (id 35, `drai ferh ulv`, level 220, 7 s, 160 mana: every companion leaps to the target and bites every monster within 2 sqm of it,
3 mauls each) and **Rending Pounce** (id 39, `kah ferh rax`, level 240, 6 s, 200 mana: the monsters within 1 sqm, 2.5 mauls each) in their
places. A maul is the spell's bite (`0.12 x level + 0.6 x distance skill`, unchanged since O160) x the mauls x the wolf factor (Pack Alpha x
the Trials' minion damage, `ChaosClasses.wolfFactor`). Feral Command (1.5 mauls) and Pack Frenzy (3.3) keep their numbers and get the
wolf factor too. The kit count stays 13 per class (the Beastmaster has two kit spells fewer and two of its own more,
`tests/attack_kit_test.lua`); the cooldowns follow the ladder (`rotation_sim.py --ladder --check`), which moved Pack Frenzy 6 -> 8 s and
Packhunter's Dart 10 -> 12 s. Damage of one cast on one target with no wolf factor (rotation_sim.py units; two companions from level 400,
a class spell factor of the level in them), and the Ranger's Arrowstorm for comparison:

| Level | Feral Command | Pack Howl (x targets) | Rending Pounce (x targets) | Pack Frenzy | Ranger's Arrowstorm (x5) |
|---|---|---|---|---|---|
| 300 | 130 | 260 (5) | 217 (3) | not yet | 611 |
| 750 | 534 | 1068 (5) | 890 (3) | 1175 | 934 |
| 1000 | 655 | 1310 (5) | 1091 (3) | 1441 | 1086 |

The wolf spells hit for the least per cast, so they sit on the short ladder rungs and are cast the most. Auto setup (`autorotation_data.lua`,
`rotation_sim.py --write`): 220-399 Blessed Earth, Sanctum Burst, Pack Howl, Sunspear, Dawnpiercer; from 400 (the second companion is a rotation
breakpoint, `WOLF_LEVEL`) Blessed Earth, Pack Howl, Sanctum Burst, Rending Pounce, Sunspear. Best 5 against the measured kit
(`rotation_sim.py --report`): 1 target / 5 targets +1.2% / +18.9% at 600, +0.0% / +16.9% at 1000 (the old kit: -8.4% / +5.9% at 750).

Class balance (the numbers of server/README.md "Wolves as the main damage (O332)"): the share of the damage that is wolves (bites and wolf
spells) at 750 is 47% / 54% / 66% for a Beastmaster with neither keystone nor Trials / Pack Alpha / Pack Alpha and both Trials nodes; the class
total of the tree build, the state every band is about, is 2532 a second on one target at 750 (2711 before: the boss ratio 0.74 of the Deadeye,
band 0.67-0.80 at 800) and the same on a pack; `classDamage.beastmaster` was refitted (0.97 ... 0.73), the cleave `high` went 2 -> 0. Pack
bands at 300 / 800 / 1000 / 1200: 1.02 / 1.03 / 1.03 / 1.00 of the reference (band 1.00-1.10), the Elementalist stays 8% ahead on a pack.
The quest spell factors of the Beastmaster (Moonshard Rain 0.70 -> 0.54 by level, Dawnbreaker Shot 0.43) were refitted because the best set
changed: Q1 4.7 / 4.7 / 4.0 / 3.5% at 500 / 600 / 800 / 1000, Q3 +10.2% and both +13.4% at 1200.

### Mana cut (2026-10-22; owner: "custo de mana do ranger ainda está alto", "reveja o custo de mana das outras classes também"; computed with rotation_sim.py)

Every spell above 20 mana now costs **60%** of its cost before, rounded to 5 (at least 20): all 110 Chaos spells
(`spells_chaos.xml`), the stock attack and healing spells the classes keep (`stock_spells.csv`, new `spell_timings.csv`
rows patched by `patch_spell_timings.py`) and the Necromancer's raise spells (`necro_config.lua`: Raise Dead 35, Bone
Warrior / Archer / Mage 30 / 35 / 40). The 2 s level 8 fillers (6-20 mana) stay. Cooldowns and damage are unchanged.
The stock support spells the classes keep (Ward of the Mind and the like) keep their base numbers. The cost tables
below show the costs before the cut; each is now round(x 0.6 / 5) x 5. The Ranger line's best set at level 300 spends
62 mana a second instead of 104: with the level regeneration it is paid as it goes from about level 650.

### Fixed spell costs (2026-10-21; owner: "Mas o custo de mana das skills ainda tá escalando com o level do char"; computed with rotation_sim.py, not measured in game)

Reports: the owner (2026-10-21) and a beta tester (2026-10-20: "the mana cost scales too, it's not fixed per skill. One
of my skills is costing 400k mana"). **What scaled, and where:**
- **The shown cost (the 400k).** The display scale (server/README.md "Display scale") showed the own mana and max mana
  x the factor of the level (1 up to 100, 215 at 800, 1000 at 1000), so the spellbook (`spellbook.lua` through
  `DS.spellList`) and the client's action bar and spell list (`game_chaosscale` `applySpells` on `SpellInfo`) showed
  every flat cost x the same factor. Reproduced: **Colossus Fall** (Warrior, Juggernaut, Berserker; 400 mana) shows
  **400,000** at level 1000 (factor 1000) against a shown pool of 5.03M; at the tester's level 800 the Juggernaut's
  dearest spell (Bastion Cry, 500) showed 107,500. The engine took the flat 400 every time.
- **Shadow Mend** (Thief line) really scaled: `manapercent="2"`, 2% of the maximum mana (6 mana at level 25, 61 at 300,
  201 at 1000).
- **The cost cap** of `mana_flow` (2026-10-20): from level 100 no cast cost more than 25% of the maximum mana, so a few
  costs depended on the pool (Colossus Fall 332 at level 260, Bastion Cry, Banner Call, Red Frenzy, Lay on Hands ...).
- Not scaling, unchanged: every other Chaos spell (`spells_chaos.xml` `mana=`), the stock spells the classes keep
  (`stock_spells.csv`, `spell_timings.csv`, patched by `patch_spell_timings.py`), Raise Dead's extra cost from nothing
  (the spell's own 60 again), the runes (their own numbers, untouched). Percentages of the cost stay percentages: Thrift
  runes, Mana Cost Reduction on items and sets (cap 25-30%), the trial nodes Thrifty Weave and Lucid Mind. The vigils
  reserve a share of the maximum mana while they are up (an aura, not a cast cost; their cast costs 0): unchanged.

**The rule now: a spell costs one fixed number at every level, for every class** (the `mana` of its spells.xml entry),
and the client shows that number. Changes:
- Mana is out of the display scale: engine `src-patches/0052-mana-outside-display-scale.patch` (the own mana and max
  mana in the stats packet, and every mana drain / gain message, as they are), `display_scale_core.lua` (no spell list
  site; party frames keep the members' mana; item tooltips keep max mana, mana on hit / kill and mana gems),
  `spellbook.lua` (one list for every viewer), client `game_chaosscale` (no `SpellInfo` scaling). Health, damage,
  heals and the energy shield keep the scale.
- Shadow Mend: **40 mana** (`spells_chaos.xml`; "Healing" above). Its heal per mana is 28.1 at level 300 and 57.2 at
  1000 (`rotation_sim.py --heal`), 1600 mana a minute when cast on every cooldown; at level 25 (a Thief pool of
  285) a cast is 14% of the pool.
- The cost cap is gone (`mana_flow_config.lua` `cap`, `ChaosManaFlow.capCost` and its "cost" handler; a reloaded
  server drops the old handler). No cost is above any of its classes' whole pool at the spell's level
  (`rotation_sim.py --mana --check`, `cost_fits`); the dearest against its pool: Banner Call 250 at level 60 (Warrior
  330), Ironhold 200 at 55 (305), Vow of Mending 150 at 30 (Sentinel 243).
- The level regeneration of `mana_flow` stays the way mana keeps up at the high levels (100 -> 4, 300 -> 24, 600 -> 45,
  1000 -> 60 mana a second on top of the vocation's).

**How the numbers are set** (no change to any cost but Shadow Mend's): the costs are the ones of "Mana runway" above
(2026-10-17), set against the cooldown ladder. In practice an attack spell's cost follows its rung and its power: the 2 s
level 8 fillers 6-30, the 4-8 s spells 30-250, the 10-18 s finishers 100-1500 (the Mystic line's high spells 900-2200
against the largest pools); heals 10-600 by level; supports by duration (Hunter's Instinct 40, Banner Call 250, Bastion
Cry 500). Because the pool grows every level (5 a level for the Warrior, 30 for the Mystic) and the level regeneration
comes on top from level 100, a fixed cost is a shrinking share of the pool: the runway only grows past level 300.

**Mana runway** (`python3 -I server/tools/rotation_sim.py --mana --check`, now checked at every band and preset level
up to **1000**; the check is the vocation's own regeneration only, the last two columns add the level regeneration of
`mana_flow_config.lua`; seconds the best set of 5 runs from a full pool, "inf" = paid as it goes): **no row under 15 s**,
no cost above a pool.

| Class | Worst, levels 8-300 (level) | 600 | 1000 | 600 with level regen | 1000 with level regen |
|---|---|---|---|---|---|
| Warrior | 16 s (8) | 60 | 99 | 568 | inf |
| Juggernaut | 20 s (70) | 37 | 62 | 85 | 245 |
| Berserker | 22 s (100) | 47 | 78 | 114 | 360 |
| Ranger | 18 s (8) | 88 | 146 | 157 | 354 |
| Deadeye | 23 s (60) | 53 | 89 | 73 | 138 |
| Beastmaster | 23 s (8) | 73 | 122 | 121 | 257 |
| Mystic | 19 s (40) | 149 | 248 | 238 | 494 |
| Elementalist | 20 s (38) | 67 | 112 | 81 | 145 |
| Illusionist | 22 s (280) | 47 | 78 | 54 | 95 |
| Thief | 17 s (8) | 197 | 328 | inf | inf |
| Ninja | 24 s (8) | 56 | 93 | 96 | 212 |
| Samurai | 22 s (200) | 65 | 108 | 141 | 384 |
| Necromancer | 19 s (8) | 293 | 488 | 1878 | inf |
| Lich | 27 s (8) | 198 | 330 | 421 | 1122 |
| Bone Lord | 24 s (8) | 240 | 400 | 963 | inf |
| Monk | 18 s (50) | 203 | 337 | inf | inf |
| Shadowfist | 19 s (50) | 74 | 124 | 168 | 481 |
| Iron Sage | 17 s (50) | 75 | 126 | 203 | 774 |
| Templar | 15 s (100) | 88 | 147 | 504 | inf |
| Inquisitor | 15 s (40) | 49 | 81 | 77 | 159 |
| Sentinel | 15 s (60) | 61 | 102 | 181 | 844 |

The levels 8-300 are the same as before the change (the attack costs did not move). The tightest rows past 300 are the
Juggernaut (37 s at 600 on the vocation alone) and the Illusionist (47 s); with the level regeneration every class runs
at least 54 s at 600 and 95 s at 1000. Not in the numbers: potions, the passive tree, gear and Mana Cost Reduction (all
help), Shadow Mend and the other heals (a Thief that heals on every cooldown spends 1600 a minute on top).

**The cost of every spell** (Chaos spells and the stock attack and healing spells the classes keep; the stock support
spells keep their base numbers, all flat). "all" = the whole line; the mana is the same at every level:

| Line | Spell | Group | Level | Cooldown | Mana | Classes |
|---|---|---|---|---|---|---|
| Warrior line | Salve of Scars | healing | 1 | 1 s | 10 | all |
|  | Town Portal | support | 1 | 1 s | 0 | all |
|  | Battle Salve | healing | 8 | 1 s | 40 | all |
|  | Bonebreaker | attack | 8 | 2 s | 10 | all |
|  | Reaping Gyre | attack | 16 | 6 s | 30 | all |
|  | Hunter's Instinct | support | 25 | 10 s | 40 | all |
|  | Flickerdash | support | 30 | 6 s | 80 | all |
|  | Vigil of Clarity | support | 35 | 2 s | 0 | all |
|  | Vigil of Haste | support | 40 | 2 s | 0 | all |
|  | Ironhold | support | 55 | 30 s | 200 | Warrior, Juggernaut |
|  | Banner Call | support | 60 | 35 s | 250 | all |
|  | Earthbreaker | attack | 60 | 8 s | 50 | all |
|  | Vigil of Iron | support | 60 | 2 s | 0 | all |
|  | Vigil of Wrath | support | 60 | 2 s | 0 | all |
|  | Scything Arc | attack | 70 | 4 s | 55 | all |
|  | Soulward | support | 80 | 40 s | 150 | all |
|  | Butcher's Gyre | attack | 90 | 12 s | 100 | all |
|  | Red Frenzy | support | 100 | 40 s | 300 | Warrior, Berserker |
|  | Skyfall Cleave | attack | 190 | 10 s | 100 | Berserker |
|  | Bloodrage | support | 120 | 30 s | 200 | Berserker |
|  | Iron Bellow | support | 120 | 20 s | 200 | Warrior, Juggernaut |
|  | Vaulting Cleave | attack | 170 | 8 s | 250 | Warrior |
|  | Colossus Fall | attack | 260 | 14 s | 400 | all |
|  | Headsman's Hurl | attack | 300 | 16 s | 100 | all |
|  | Iron Salve | healing | 300 | 1 s | 90 | all |
|  | Bastion Cry | support | 340 | 40 s | 500 | Juggernaut |
|  | Rampage Leap | attack | 380 | 14 s | 400 | Berserker |
|  | Anvil Fall | attack | 380 | 12 s | 450 | Juggernaut |
| Ranger line | Town Portal | support | 1 | 1 s | 0 | all |
|  | Minor Mending | healing | 8 | 1 s | 20 | all |
|  | Phantom Javelin | attack | 8 | 2 s | 20 | all |
|  | Dawnpiercer | attack | 12 | 6 s | 50 | all |
|  | Snare Trap | attack | 16 | 4 s | 90 | all |
|  | Hunter's Instinct | support | 25 | 10 s | 40 | all |
|  | Dawn's Mending | healing | 35 | 1 s | 160 | all |
|  | Flickerdash | support | 30 | 6 s | 80 | all |
|  | Vigil of Clarity | support | 35 | 2 s | 0 | all |
|  | Vigil of Haste | support | 40 | 2 s | 0 | all |
|  | Sanctum Burst | attack | 20 | 8 s | 160 | all |
|  | Wildstride | support | 55 | 30 s | 150 | all |
|  | Banner Call | support | 60 | 35 s | 250 | all |
|  | Lightbearer's Grace | healing | 60 | 1 s | 210 | all |
|  | Skewering Line | attack | 60 | 10 s | 150 | Ranger, Deadeye |
|  | Tautstring | support | 60 | 30 s | 300 | all |
|  | Vigil of Iron | support | 60 | 2 s | 0 | all |
|  | Vigil of Wrath | support | 60 | 2 s | 0 | all |
|  | Soulward | support | 80 | 40 s | 150 | all |
|  | Blessed Earth | attack | 100 | 14 s | 350 | all |
|  | Wild Bond | support | 100 | 10 s | 300 | Beastmaster |
|  | Feral Command | attack | 110 | 4 s | 200 | Beastmaster |
|  | Lightward | support | 140 | 30 s | 300 | all |
|  | Final Verdict | attack | 200 | 14 s | 450 | Deadeye |
|  | Hail of Dawn | attack | 280 | 16 s | 800 | Ranger, Deadeye |
|  | Radiant Shard | attack | 300 | 12 s | 160 | Ranger |
|  | Pack Frenzy | attack | 320 | 6 s | 450 | Beastmaster |
|  | Twin Verdict | attack | 400 | 16 s | 900 | Deadeye |
| Mystic line | Town Portal | support | 1 | 1 s | 0 | all |
|  | Kindling Spark | attack | 8 | 2 s | 6 | all |
|  | Minor Mending | healing | 8 | 1 s | 20 | all |
|  | Rime Bloom | attack | 16 | 4 s | 120 | Mystic, Elementalist |
|  | Arcane Ripple | attack | 14 | 4 s | 175 | Mystic, Illusionist |
|  | Blightswarm | attack | 25 | 6 s | 110 | Mystic |
|  | Hunter's Instinct | support | 25 | 10 s | 40 | all |
|  | Grand Mending | healing | 30 | 1 s | 160 | Mystic, Elementalist |
|  | Witchfire Bolt | attack | 30 | 8 s | 70 | Mystic, Elementalist |
|  | Flickerdash | support | 30 | 6 s | 80 | all |
|  | Pyre Torrent | attack | 38 | 4 s | 120 | Elementalist |
|  | Tempest Fan | attack | 38 | 12 s | 170 | Elementalist |
|  | Hall of Mirrors | support | 40 | 30 s | 250 | Illusionist |
|  | Purifying Wellspring | healing | 40 | 6 s | 160 | Mystic, Illusionist |
|  | Vigil of Clarity | support | 35 | 2 s | 0 | all |
|  | Vigil of Haste | support | 40 | 2 s | 0 | all |
|  | Forked Storm | attack | 50 | 8 s | 200 | Elementalist |
|  | Banner Call | support | 60 | 35 s | 250 | all |
|  | Bewitching Hex | attack | 60 | 6 s | 75 | Mystic, Illusionist |
|  | Ironbark Hide | support | 60 | 25 s | 140 | Mystic |
|  | Mirror Mend | healing | 60 | 2 s | 180 | Illusionist |
|  | Vigil of Iron | support | 60 | 2 s | 0 | all |
|  | Vigil of Wrath | support | 60 | 2 s | 0 | all |
|  | Briar Prison | attack | 70 | 10 s | 240 | Mystic |
|  | Umbral Stride | attack | 70 | 14 s | 120 | Mystic |
|  | Soulward | support | 80 | 40 s | 150 | all |
|  | Crimson Covenant | support | 90 | 30 s | 50 | Elementalist |
|  | Shattered Psyche | attack | 110 | 12 s | 200 | Mystic, Illusionist |
|  | Lucid Reverie | healing | 120 | 20 s | 300 | Illusionist |
|  | Moonfang Pack | support | 120 | 30 s | 450 | Illusionist |
|  | Falling Pyre | attack | 150 | 14 s | 700 | Mystic, Elementalist |
|  | Wraithshroud | support | 150 | 35 s | 350 | Illusionist |
|  | Verdant Sanctuary | healing | 180 | 30 s | 600 | Illusionist |
|  | Nightburst | attack | 210 | 10 s | 900 | Illusionist |
|  | Frozen Crypt | attack | 220 | 16 s | 900 | Elementalist |
|  | Primordial Squall | attack | 250 | 8 s | 1200 | Illusionist |
|  | Tear in the Weave | attack | 280 | 14 s | 1300 | Illusionist |
|  | Doomtide | attack | 300 | 18 s | 1500 | Elementalist |
|  | Glacial Doom | attack | 420 | 20 s | 2200 | Elementalist |
| Thief line | Town Portal | support | 1 | 1 s | 0 | all |
|  | Shuriken Toss | attack | 8 | 2 s | 16 | all |
|  | Snare Trap | attack | 16 | 4 s | 90 | all |
|  | Hunter's Instinct | support | 25 | 10 s | 40 | all |
|  | Shadow Mend | healing | 25 | 1.5 s | 40 | all |
|  | Flickerdash | support | 30 | 6 s | 80 | all |
|  | Shadow Veil | support | 40 | 20 s | 120 | all |
|  | Vigil of Clarity | support | 35 | 2 s | 0 | all |
|  | Vigil of Haste | support | 40 | 2 s | 0 | all |
|  | Blade Flurry | attack | 50 | 10 s | 120 | all |
|  | Banner Call | support | 60 | 35 s | 250 | all |
|  | Detonate Mines | support | 60 | 1 s | 20 | all |
|  | Poison Blades | support | 60 | 30 s | 150 | all |
|  | Seeker Mine | attack | 60 | 6 s | 110 | all |
|  | Vigil of Iron | support | 60 | 2 s | 0 | all |
|  | Vigil of Wrath | support | 60 | 2 s | 0 | all |
|  | Fan of Knives | attack | 80 | 10 s | 150 | Thief |
|  | Soulward | support | 80 | 40 s | 150 | all |
|  | Counter Stance | support | 100 | 8 s | 100 | Samurai |
|  | Shadow Step | attack | 100 | 12 s | 150 | Ninja |
|  | Iaijutsu | attack | 120 | 12 s | 350 | Samurai |
|  | Smoke Bomb | support | 130 | 20 s | 300 | Ninja |
|  | Bushido Focus | support | 150 | 30 s | 200 | Samurai |
|  | Shuriken Barrage | attack | 180 | 8 s | 400 | Ninja |
|  | Iaido Sweep | attack | 200 | 8 s | 450 | Samurai |
|  | Shuriken Tempest | attack | 270 | 14 s | 600 | Ninja |
| Necromancer line | Town Portal | support | 1 | 1 s | 0 | all |
|  | Bone Spear | attack | 8 | 2 s | 30 | all |
|  | Minor Mending | healing | 8 | 1 s | 20 | all |
|  | Raise Bone Warrior | support | 8 | 4 s | 50 | all |
|  | Raise Bone Archer | support | 12 | 4 s | 60 | all |
|  | Raise Bone Mage | support | 16 | 4 s | 70 | all |
|  | Raise Dead | support | 20 | 2 s | 60 | all |
|  | Hunter's Instinct | support | 25 | 10 s | 40 | all |
|  | Grand Mending | healing | 30 | 1 s | 160 | all |
|  | Flickerdash | support | 30 | 6 s | 80 | all |
|  | Vigil of Clarity | support | 35 | 2 s | 0 | all |
|  | Vigil of Haste | support | 40 | 2 s | 0 | all |
|  | Withering Curse | attack | 40 | 4 s | 120 | all |
|  | Grave Nova | attack | 50 | 6 s | 80 | Necromancer |
|  | Banner Call | support | 60 | 35 s | 250 | all |
|  | Bone Shrapnel | attack | 60 | 4 s | 100 | Necromancer |
|  | Vigil of Iron | support | 60 | 2 s | 0 | all |
|  | Vigil of Wrath | support | 60 | 2 s | 0 | all |
|  | Soulward | support | 80 | 40 s | 150 | all |
|  | Bone Golem | support | 100 | 30 s | 500 | Bone Lord |
|  | Soul Rot | attack | 100 | 8 s | 220 | Lich |
|  | Banner of Bones | support | 120 | 30 s | 300 | Bone Lord |
|  | Life Siphon | attack | 130 | 6 s | 260 | Lich |
|  | Bone Offering | attack | 150 | 6 s | 250 | Bone Lord |
|  | Corpse Explosion | attack | 160 | 4 s | 400 | Lich |
|  | Rebirth of Flesh | healing | 300 | 6 s | 260 | all |
| Monk line | Town Portal | support | 1 | 1 s | 0 | all |
|  | Ashen Fist | attack | 8 | 2 s | 15 | all |
|  | Sundering Palm | attack | 16 | 12 s | 50 | all |
|  | Hunter's Instinct | support | 25 | 10 s | 40 | all |
|  | Flickerdash | support | 30 | 6 s | 80 | all |
|  | Mistborne Step | support | 35 | 10 s | 60 | all |
|  | Kindled Breath | healing | 40 | 8 s | 100 | all |
|  | Vigil of Clarity | support | 35 | 2 s | 0 | all |
|  | Vigil of Haste | support | 40 | 2 s | 0 | all |
|  | Palm Shockwave | attack | 50 | 4 s | 70 | all |
|  | Whirling Heel | attack | 50 | 6 s | 80 | all |
|  | Banner Call | support | 60 | 35 s | 250 | all |
|  | Vigil of Iron | support | 60 | 2 s | 0 | all |
|  | Vigil of Wrath | support | 60 | 2 s | 0 | all |
|  | Soulward | support | 80 | 40 s | 150 | all |
|  | Chi Ward | support | 100 | 12 s | 200 | Iron Sage |
|  | Pressure Points | attack | 100 | 8 s | 120 | Shadowfist |
|  | Iron Palm | attack | 120 | 10 s | 200 | Iron Sage |
|  | Iron Chain | attack | 150 | 6 s | 300 | Iron Sage |
|  | Mantra of Stone | support | 150 | 30 s | 400 | Iron Sage |
|  | Shadow Ricochet | attack | 150 | 6 s | 300 | Shadowfist |
|  | Shadowfist Flurry | attack | 150 | 14 s | 300 | Shadowfist |
| Templar line | Town Portal | support | 1 | 1 s | 0 | all |
|  | Radiant Smite | attack | 8 | 2 s | 15 | all |
|  | Consecration | attack | 16 | 6 s | 160 | all |
|  | Hunter's Instinct | support | 25 | 10 s | 40 | all |
|  | Vow of Mending | healing | 30 | 8 s | 150 | all |
|  | Flickerdash | support | 30 | 6 s | 80 | all |
|  | Vigil of Clarity | support | 35 | 2 s | 0 | all |
|  | Vigil of Haste | support | 40 | 2 s | 0 | all |
|  | Banner Call | support | 60 | 35 s | 250 | all |
|  | Sanctified Ground | attack | 60 | 4 s | 160 | Templar |
|  | Vigil of Iron | support | 60 | 2 s | 0 | all |
|  | Vigil of Wrath | support | 60 | 2 s | 0 | all |
|  | Soulward | support | 80 | 40 s | 150 | all |
|  | Judgement | attack | 100 | 4 s | 250 | Inquisitor |
|  | Rebuke | support | 100 | 12 s | 150 | Sentinel |
|  | Aegis of Faith | support | 120 | 25 s | 150 | Sentinel |
|  | Purging Nova | attack | 120 | 6 s | 350 | Inquisitor |
|  | Lay on Hands | healing | 150 | 60 s | 400 | Sentinel |
|  | Shield Wave | attack | 150 | 4 s | 250 | Sentinel |
|  | Zealotry | support | 150 | 30 s | 200 | Inquisitor |

### Class DPS balance (O430, owner 2026-11-06: "balance the classes that are far from the median DPS"; MODEL after the change, not measured)

**Measured (before).** A DPS test of all 21 classes at levels 100, 500 and 1000 on the local rig, 2026-11-06, before O429 (the faster
auto attacks): one character per class and level, the same gear rule, the passive tree build of the class (Auto build, damage
kind), the helper's Auto setup rotation cast by a protocol bot, 60 s on training dummies (1 target and 5 targets, the four others
beside the main one). The table is `server/data/spells/class_dps_measured.csv` (helper 1 target, every spell on 1 target, helper
5 targets). Outliers beyond +-25% of the level median: above, Beastmaster (all 9 checks, +180% on 5 targets at 1000, mostly the
wolves), Berserker (+98 to +148%), Deadeye (+188% on 1 target at 500), Ranger, Warrior (+79%), Necromancer (+53%); below, Sentinel
(all 9 checks, -73%), Inquisitor, Templar, Samurai, Mystic (1 target). The run to run spread was +-5% to +-15%.

**Cause per outlier.**

| Class | Cause |
|---|---|
| Beastmaster | wolves: 46-65% of its damage (companion_model.py), their area spells (Pack Howl, Rending Pounce) hit all five dummies, and the companion's own bite is dealt without an event, so `classDamage.beastmaster` never reached it |
| Berserker | `classDamage` rose to 1.21 at 1000 (identity pass), its tree build (rage engine) and the two-handed auto attack; the helper already cast every spell (no single-target spell in its rotation) |
| Deadeye | 4 of its 5 rules are single-target hits plus Hunters' Focus (+20% on one target): +188% on 1 target at 500; on 5 targets the weak area spell goes first and delays the strong single hits (-32% at 1000) |
| Ranger | the same single-target lean (a distance weapon auto attack is 30% of its 1 target damage), `classDamage` 0.95 |
| Warrior | `classDamage` 1.10 at 500 to 1.32 at 1000 (identity pass) and the slayer build |
| Necromancer | minions: their hits take `classDamage` too, but 0.80 held a +53% lead at level 500 |
| Sentinel, Inquisitor, Templar, Mystic | the helper's Auto rule: an area spell waited for 2 monsters, so on a lone target they cast one or two spells and fell back to the auto attack (every list spell cast on cooldown: Mystic 692 -> 1109 at 500, Sentinel 547 -> 707, Inquisitor 2344 -> 3094 at 1000); and low class factors (0.61-0.84) |
| Samurai, Iron Sage, Thief, Ninja, Shadowfist, Elementalist, Illusionist | smaller gaps: low class factors (Samurai 0.30 at 100 to 0.61 at 1000), a weak 5 target number (Thief, Ninja, Samurai, Shadowfist: blade and fist classes with 1 target spells), a weak 1 target number (Elementalist, Illusionist at 1000: area casters) |

**The helper fix.** `rotation_sim.py creatures()` and `ChaosAutoRotation.select` set the monster count of every rule to 1 (was 2 for
an area spell when the rotation had a single-target spell). An area spell hits a lone target too, so the Auto setup casts the best
spells it has on a boss; on a pack the area spells still go first (`areaFirst`), so the order is the same as before. The measured
"every list spell" column of the test is this behaviour on 1 target, and it is the 1 target base of the model below.

**The model** (`server/tools/class_dps_model.py`, `--check` in CI; `class_dps_model.py` docstring has the formulas): the measured
numbers moved by what changed since the test: the helper fix (every-spell column for 1 target), the auto attack gain of O429 (old
base interval / new, x1.44 - 1.54, on the auto attack's share of the measured damage: 10-55%, from `rotation_sim.py` spell damage
next to `weapon_sim.py` auto damage), the class damage factor now over then, and the extra target factor on the share of 5 target
damage that is a hit on a second target. Every weight is the model's guess: the tool says where a class lands, not what a player
sees; the measurement spread (+-5% to +-15%) is as large as the margin (the fit aims at +-15%, the check allows +-25%, +-30% at 100).

**The changes** (all numbers in config; no new engine mechanic except the extra target factor):

- `class_tree.lua classDamage`: every class got points at 60, 100, 500, 800 and 1000 (the other points scaled by the factor at their
  level, interpolated in the logarithm between 100 and 500 and between 500 and 1000); levels below 60 are untouched. The factor
  of each class over the old curve:

| Class | class damage x (100 / 500 / 1000) | extra target factor (100 / 500 / 1000) |
|---|---|---|
| Beastmaster | 0.88 / 0.56 / 0.50 | 1.00 / 0.85 / 0.55 |
| Berserker | 0.94 / 0.68 / 0.44 | 1 (none) |
| Bone Lord | 1.00 / 1.06 / 1.00 | 1 (none) |
| Deadeye | 0.54 / 0.62 / 0.80 | 1.60 / 1.50 / 2.50 |
| Elementalist | 1.00 / 1.14 / 1.22 | 1.00 / 0.55 / 0.75 |
| Illusionist | 1.00 / 1.12 / 1.04 | 1 (none) |
| Inquisitor | 1.90 / 1.38 / 1.46 | 1 (none) |
| Iron Sage | 1.26 / 1.68 / 1.00 | 1 (none) |
| Juggernaut | 1.00 / 1.00 / 0.86 | 1 (none) |
| Lich | 1.00 / 1.02 / 1.00 | 1 (none) |
| Monk | 1.00 / 1.06 / 0.86 | 1 (none) |
| Mystic | 0.88 / 2.08 / 1.26 | 0.75 / 0.50 / 0.70 |
| Necromancer | 0.82 / 0.80 / 0.88 | 1.00 / 1.15 / 1.00 |
| Ninja | 1.42 / 1.46 / 1.16 | 1.25 / 1.25 / 1.10 |
| Ranger | 0.48 / 0.76 / 0.66 | 1.70 / 1.00 / 1.60 |
| Samurai | 2.90 / 2.24 / 1.22 | 1 (none) |
| Sentinel | 2.00 / 3.22 / 2.42 | 1.00 / 0.75 / 1.00 |
| Shadowfist | 1.24 / 1.24 / 1.02 | 1.00 / 1.15 / 1.00 |
| Templar | 1.66 / 1.82 / 1.28 | 1.00 / 0.80 / 1.00 |
| Thief | 1.60 / 1.70 / 0.78 | 1.00 / 1.00 / 1.30 |
| Warrior | 0.96 / 0.60 / 0.62 | 1 (none) |

- `spell_factor_config.lua extra` (new, `spell_factor_core.lua F.extraFor / F.additionalTarget`, the event of `passivetree_effects.lua`):
  a spell's hits on the other targets of one cast (inside 25 ms, a creature other than the first hit) are x the factor. It is the one
  lever that moves a class's pack damage and its single target damage apart: a class far ahead on 1 target but not on a pack
  (Deadeye, Ranger, Thief, Ninja) gets a factor above 1, an area caster far ahead on a pack but behind on 1 target (Mystic,
  Elementalist, Beastmaster, Templar, Sentinel) one below 1. Points at 60 (1), 100, 500, 1000, linear between, flat above.
  `rotation_sim.py` leaves it out of the best sets (`extra_factor` is for `class_dps_model.py`), so the presets, the pack, boss and
  quest numbers of the other models are the class baseline.
- `chaos_constants.lua companion.autoByLevel` (new, `classes.lua companionAutoFactor`): the Beastmaster's own bite x 0.88 / 0.56 / 0.50
  at 100 / 500 / 1000 (the bite is dealt without an event; the wolf spells take `classDamage`).
- The helper (`autorotation.lua`, `autorotation_data.lua` regenerated by `rotation_sim.py --write`): see above.
- The models were re-anchored (each config says why): `boss_balance_config.lua` (the identity bands of 2026-10-28 rested on the
  C4 measurement; the rows now pin the state after O430, `lead` -1: no leader rule), `necro_balance_config.lua` (ratio1 >= 0.70,
  ratio5 >= 0.78), `companion_balance_config.lua` (drift against before O332 up to -70%), `infinitytower_balance_config.lua`
  (curves derived again, four limits moved a little).

**Model after (percent of the level median; before = measured, helper mode, before O429).** Level median in damage per second in the
last row.

| Class | 500: 1 target before | after | 500: 5 targets before | after | 1000: 1 target before | after | 1000: 5 targets before | after |
|---|---|---|---|---|---|---|---|---|
| Warrior | +79% | +13% | +64% | -8% | +38% | +14% | +48% | -3% |
| Juggernaut | -24% | +5% | +7% | +0% | -3% | +14% | +6% | -5% |
| Berserker | +97% | -11% | +81% | +14% | +129% | -7% | +148% | +13% |
| Ranger | +104% | +13% | +37% | +1% | +78% | +14% | -6% | -15% |
| Deadeye | +188% | +12% | +30% | -14% | +98% | +21% | -32% | -23% |
| Beastmaster | +101% | -15% | +130% | +14% | +108% | -12% | +180% | +12% |
| Mystic | -65% | -19% | +0% | +18% | -50% | -15% | +11% | +10% |
| Elementalist | +25% | -14% | +63% | +9% | -23% | -14% | +12% | +12% |
| Illusionist | -11% | -14% | +15% | +18% | -35% | -14% | +1% | +7% |
| Thief | -11% | +15% | -49% | -17% | +33% | +13% | -12% | -13% |
| Ninja | +0% | +14% | -47% | -15% | +6% | +13% | -33% | -14% |
| Samurai | -18% | +8% | -59% | -14% | -10% | +9% | -33% | -14% |
| Necromancer | +53% | +14% | +7% | -14% | +9% | +13% | +14% | +3% |
| Lich | -10% | -15% | +1% | -6% | +1% | +0% | +0% | +3% |
| Bone Lord | +4% | +7% | -11% | -13% | -17% | +0% | -11% | -9% |
| Monk | +2% | +0% | -17% | -15% | +0% | +15% | +8% | +0% |
| Shadowfist | +22% | +12% | -35% | -15% | +18% | +9% | -23% | -14% |
| Iron Sage | -37% | -14% | -34% | +4% | -14% | -8% | +4% | +10% |
| Templar | -51% | -14% | -21% | +15% | -54% | -14% | -18% | +9% |
| Inquisitor | -30% | -14% | -9% | +18% | -53% | -14% | -31% | +5% |
| Sentinel | -73% | -15% | -55% | +11% | -77% | -14% | -61% | -2% |
| median (dps) | 2004 | 3084 | 6919 | 7761 | 4956 | 6016 | 13711 | 13731 |

| Class | 100: 1 target before | after | 100: 5 targets before | after |
|---|---|---|---|---|
| Warrior | -2% | +0% | +21% | +19% |
| Juggernaut | -20% | -15% | +1% | +3% |
| Berserker | +0% | +12% | +25% | +20% |
| Ranger | +109% | +18% | +15% | -19% |
| Deadeye | +116% | +16% | +5% | -19% |
| Beastmaster | +48% | +11% | +25% | +19% |
| Mystic | +13% | -17% | +69% | +19% |
| Elementalist | -35% | -16% | +0% | +0% |
| Illusionist | +13% | +8% | +19% | +20% |
| Thief | -15% | +4% | -52% | -19% |
| Ninja | +0% | +20% | -50% | -19% |
| Samurai | -49% | +20% | -74% | -21% |
| Necromancer | +54% | +15% | +46% | +20% |
| Lich | +24% | +0% | +3% | +4% |
| Bone Lord | +9% | -2% | -10% | -4% |
| Monk | +1% | -15% | +0% | +3% |
| Shadowfist | -14% | -19% | -33% | -12% |
| Iron Sage | -20% | -20% | -5% | +23% |
| Templar | -55% | -19% | -44% | -7% |
| Inquisitor | -44% | +0% | -60% | -20% |
| Sentinel | -57% | -15% | -61% | -20% |
| median (dps) | 428 | 606 | 959 | 1007 |

**Limits.** Not measured on a live server after the change: the numbers are the measured table moved by a model. Levels between the
measured ones (the factors are interpolated between 100, 500 and 1000) and level 300 (the C4 harness of 2026-10-11 put the classes
nearer each other there) were not re-measured: a re-run of the same test after the next server install is the proof. The dummies
have no resistances or monster levels, the stat window and the tree are optimistic (20 in every stat, all points in one damage
build), no gems, runes, orbs or uniques. The extra target factor reaches the real hunt: a pack of monsters is the 5 target case.
The best sets and quest numbers of `rotation_sim.py` do not include it; since O444 `pack_model.py`, `boss_model.py` and `tower_model.py` read `class_dps_model.py`, which does (and, since O664, `descent_model.py`).

### One truth for the balance models (O444, 2026-11-09; computed, not measured)

`boss_model.py`, `pack_model.py` and `tower_model.py` carried their own class damage, the C4 measurement (2026-10-11) times the class identity
pass, older than O430; they put the Sentinel at 1.80 of the Deadeye on a boss and 1.29 on packs at level 1000 while `class_dps_model.py` has it at
-14% of the median on 1 target. They read `class_dps_model.dps()` now (README of the server: "One truth for the balance models (O444)"). The
two frames at level 1000, damage per second and the distance from the median of each frame; `python3 -I server/tools/pack_model.py --frames`
prints levels 100, 500 and 1000 (the medians: level 100: 1 target 318 against 607 (x1.91), 5 targets 761 against 1008 (x1.32); level 500: 1 target 1807 against 3084 (x1.71), 5 targets 3682 against 7761 (x2.11)).

| Class (level 1000) | 1 target: C4 frame | class_dps | vs median, C4 / class_dps | 5 targets: C4 frame | class_dps | vs median, C4 / class_dps |
|---|---:|---:|---|---:|---:|---|
| Warrior | 1923 | 6868 | -44% / +14% | 5137 | 13259 | -26% / -3% |
| Juggernaut | 2209 | 6837 | -36% / +14% | 3805 | 13088 | -46% / -5% |
| Berserker | 1401 | 5590 | -59% / -7% | 4372 | 15565 | -37% / +13% |
| Ranger | 2424 | 6853 | -29% / +14% | 3501 | 11704 | -50% / -15% |
| Deadeye | 3657 | 7252 | +7% / +21% | 4308 | 10628 | -38% / -23% |
| Beastmaster | 1766 | 5292 | -49% / -12% | 5028 | 15396 | -28% / +12% |
| Mystic | 3502 | 5123 | +2% / -15% | 11996 | 15091 | +72% / +10% |
| Elementalist | 3604 | 5179 | +5% / -14% | 13425 | 15330 | +92% / +12% |
| Illusionist | 2848 | 5189 | -17% / -14% | 7408 | 14706 | +6% / +7% |
| Thief | 2743 | 6771 | -20% / +13% | 5601 | 11888 | -20% / -13% |
| Ninja | 4029 | 6779 | +17% / +13% | 8530 | 11819 | +22% / -14% |
| Samurai | 4026 | 6552 | +17% / +9% | 8304 | 11784 | +19% / -14% |
| Necromancer | 2858 | 6800 | -17% / +13% | 6306 | 14178 | -10% / +3% |
| Lich | 3825 | 6017 | +11% / +0% | 7291 | 14110 | +4% / +3% |
| Bone Lord | 3431 | 6012 | +0% / -0% | 6591 | 12476 | -6% / -9% |
| Monk | 2720 | 6901 | -21% / +15% | 6989 | 13731 | +0% / +0% |
| Shadowfist | 3758 | 6574 | +10% / +9% | 5899 | 11784 | -16% / -14% |
| Iron Sage | 2890 | 5557 | -16% / -8% | 7784 | 15061 | +11% / +10% |
| Templar | 3498 | 5159 | +2% / -14% | 9057 | 14948 | +30% / +9% |
| Inquisitor | 5193 | 5146 | +51% / -14% | 9042 | 14382 | +29% / +5% |
| Sentinel | 6600 | 5156 | +92% / -14% | 18155 | 13429 | +160% / -2% |
| median | 3431 | 6017 | | 6989 | 13731 | |

### Class DPS measured again (O459, 2026-11-10)

Measure and report. No balance number, model or limit was changed. Question: does `class_dps_model.py`, the 2026-11-06 table moved by computed factors, match the game now? The factors are `classDamage`, the extra target factor, the O429 auto attack gain, and the kit changes of O454, O455 and O446 that the model leaves out.

**Short answer.** No, not row by row. The model is low at the median by 5% to 10% in all six columns. Of 126 rows, 66 differ by more than 10% and 26 by more than 25%. The measured table has 26 rows outside the band of the level median; the modelled table has none. The causes found are the tree builds, rows of the old table that were outliers, and a Thief row. The Deadeye at level 100 agrees with the model within the spread.

| Level | 1 target measured | modelled | 5 targets measured | modelled |
|---|---:|---:|---:|---:|
| 100 | 638 | 607 | 1082 | 1008 |
| 500 | 3397 | 3084 | 8507 | 7761 |
| 1000 | 6378 | 6017 | 14706 | 13731 |

Medians of the 21 classes in damage per second. Display scale is x1, so a player sees the same numbers.

**Rig.** Same method as the measurement of 2026-11-06 ("Class DPS balance (O430)" above; its report is not in git): 63 characters, one per class and level, 60 s windows on training dummies with 2,000,000,000 health, the main dummy one tile away, 5 targets are the main dummy and four beside it, the helper's Auto setup rotation cast by a protocol bot, all 21 characters of a level at once. 4 samples a row, 126 rows. Half range of the 4 samples: median 3.8% of the mean, mean 4.8%, 84 rows under 5%, 114 under 10%, largest 20.9% (Ranger 1000, 1 target), then Thief 500 (20.5%), Ranger 100 (15.8%), Ranger 500 (13.9%), Deadeye 1000 (13.0%), Samurai 500 (12.5%). Load before each run 0.03 to 1.3, never near 6. No character died or moved a dummy; Ninja teleports (Shadow Step) in 8 of 504 character runs, as before.

What differs from 2026-11-06, in order of weight:
- The 63 characters were gone with the rig database. They were rebuilt by the same rule: gear plan regenerated and identical (`gen_plan.lua`, byte for byte), skills 101 / 119 / 140, magic level 10 / 19 / 40 and 89 / 111 / 140 for the six casters, stat window 10 / 20 / 20, level by `addExperience`, the same build ids, no boots at level 100. Same account unlocks for the Monk, Necromancer and Templar lines.
- The build ids no longer name the same trees. O442 rewrote the Recommended builds (targets, fill, kind) and O449 to O451 added keystones and tags. Of the 19 role builds used, 15 hold other targets now (`slayer` 621 became 621 and 409, `ossuary_fury` 642 became 624 and 621, `zealot` 376 became 624 and 376, `retributor` became a retaliation build, and so on), 3 keep their targets and 1 is gone. The 2 Focus builds (Necromancer, Iron Sage) are theme builds. The Deadeye's `hunters_focus` is gone; `marked_target` (624, 621, 561) was used, the first Recommended role, with Hunter's Focus (621) as `hunters_focus` had. Rebuilding the old trees node by node was not possible: the old targets resolve against a changed tree.
- The helper rotation is now the "every list spell" mode of the old report: since O430 every rule has a monster count of 1 (checked in the rotation printed for each run). So the 1 target column is that mode and the old helper 1 target column no longer exists. The 5 target column is unchanged in kind. Item 4 of the task (the every list spell mode) is therefore the same measurement and was not run twice.
- Rotations and support spells are the same as 2026-11-06 for all classes except the Deadeye, whose Skewering Line is gone (4 spells at level 100). Seeker Mine is cast by hand and in no rotation.
- Server: engine binary of 2026-11-09 (not rebuilt, src-patches unchanged since 0089 of 2026-11-08), data synced with `install_all.py`, client guard set to `off` in the rig `config.lua` only. The old rig was a build of 2026-11-03. Src-patch 0088 (attack interval floor 1000 ms to 333 ms, speed bonus cap 40% to 76%, dated 2026-11-06 18:33) was not in the old rig and the model does not compute it.
- Rig faults found and fixed before the numbers below. A first pass of 5 samples was thrown away: a character that logs out in a fight stays in the arena, the next level's characters killed it (PvP world), and the death penalty took levels and skills. The harness now removes each character at the end of a run; the clean passes have no deaths. The Vigil of Clarity is a toggle that survives a logout, so every second run had it off; the harness switches it off before a run so the bot's one cast turns it on. The old report had the same toggle between its two final passes.

**Table.** Mean of 4 samples, [min-max], the value of `class_dps_model.dps()`, the gap measured over modelled, and each class against its level median, measured and modelled. A star on the gap means it is larger than the half range of the 4 samples. OUT means outside the band of the level median (+-30% at 100, +-25% at 500 and 1000). 28 of 126 gaps are inside the half range.

Level 100 (band +-30%). Median of the 21 classes, measured / modelled: 1 target 638 / 607, 5 targets 1082 / 1008.

| Class | 1 target measured (min-max) | modelled | gap | vs median, measured / modelled | 5 targets measured (min-max) | modelled | gap | vs median, measured / modelled |
|---|---:|---:|---:|---|---:|---:|---:|---|
| Warrior | 614 [598-625] | 605 | +1% | -4% / -0% | 1162 [1100-1232] | 1200 | -3% | +7% / +19% |
| Juggernaut | 547 [537-563] | 515 | +6% * | -14% / -15% | 1082 [1027-1126] | 1041 | +4% | +0% / +3% |
| Berserker | 678 [638-710] | 678 | -0% | +6% / +12% | 1383 [1350-1437] | 1206 | +15% * | +28% / +20% |
| Ranger | 659 [557-765] | 713 | -8% | +3% / +18% | 738 [646-802] | 817 | -10% | -32% OUT / -19% |
| Deadeye | 704 [615-774] | 704 | +0% | +10% / +16% | 761 [722-820] | 813 | -6% | -30% / -19% |
| Beastmaster | 699 [662-744] | 673 | +4% | +10% / +11% | 1466 [1441-1524] | 1196 | +23% * | +35% OUT / +19% |
| Mystic | 553 [546-557] | 504 | +10% * | -13% / -17% | 1292 [1280-1303] | 1202 | +8% * | +19% / +19% |
| Elementalist | 636 [630-640] | 511 | +24% * | -0% / -16% | 1283 [1258-1295] | 1008 | +27% * | +19% / +0% |
| Illusionist | 672 [656-688] | 655 | +3% * | +5% / +8% | 1310 [1289-1322] | 1209 | +8% * | +21% / +20% |
| Thief | 704 [668-748] | 631 | +12% * | +10% / +4% | 860 [806-903] | 812 | +6% * | -20% / -19% |
| Ninja | 597 [562-623] | 726 | -18% * | -6% / +20% | 710 [694-733] | 817 | -13% * | -34% OUT / -19% |
| Samurai | 795 [747-839] | 725 | +10% * | +25% / +20% | 871 [848-909] | 793 | +10% * | -20% / -21% |
| Necromancer | 727 [722-734] | 700 | +4% * | +14% / +15% | 1290 [1272-1304] | 1210 | +7% * | +19% / +20% |
| Lich | 649 [640-655] | 607 | +7% * | +2% / +0% | 1068 [1059-1080] | 1053 | +1% * | -1% / +4% |
| Bone Lord | 460 [453-467] | 592 | -22% * | -28% / -2% | 673 [639-703] | 972 | -31% * | -38% OUT / -4% |
| Monk | 476 [432-509] | 514 | -7% | -25% / -15% | 1025 [938-1061] | 1037 | -1% | -5% / +3% |
| Shadowfist | 455 [444-472] | 489 | -7% * | -29% / -19% | 850 [786-887] | 886 | -4% | -21% / -12% |
| Iron Sage | 530 [508-546] | 487 | +9% * | -17% / -20% | 1173 [1090-1226] | 1236 | -5% | +8% / +23% |
| Templar | 638 [616-677] | 489 | +31% * | +0% / -19% | 1432 [1346-1503] | 939 | +52% * | +32% OUT / -7% |
| Inquisitor | 900 [865-944] | 609 | +48% * | +41% OUT / +0% | 1110 [1054-1159] | 808 | +37% * | +3% / -20% |
| Sentinel | 630 [619-642] | 517 | +22% * | -1% / -15% | 893 [860-918] | 807 | +11% * | -17% / -20% |

Level 500 (band +-25%). Median of the 21 classes, measured / modelled: 1 target 3397 / 3084, 5 targets 8507 / 7761.

| Class | 1 target measured (min-max) | modelled | gap | vs median, measured / modelled | 5 targets measured (min-max) | modelled | gap | vs median, measured / modelled |
|---|---:|---:|---:|---|---:|---:|---:|---|
| Warrior | 3291 [3250-3387] | 3485 | -6% * | -3% / +13% | 7679 [7530-8109] | 7161 | +7% * | -10% / -8% |
| Juggernaut | 3489 [3373-3550] | 3225 | +8% * | +3% / +5% | 9048 [8723-9319] | 7761 | +17% * | +6% / +0% |
| Berserker | 3361 [3101-3532] | 2746 | +22% * | -1% / -11% | 10353 [10036-10756] | 8878 | +17% * | +22% / +14% |
| Ranger | 4199 [3581-4750] | 3484 | +21% * | +24% / +13% | 8932 [8595-9308] | 7868 | +14% * | +5% / +1% |
| Deadeye | 4648 [4250-5027] | 3441 | +35% * | +37% OUT / +12% | 7021 [6524-7499] | 6642 | +6% | -17% / -14% |
| Beastmaster | 2411 [2358-2538] | 2626 | -8% * | -29% OUT / -15% | 10315 [9682-11249] | 8852 | +17% * | +21% / +14% |
| Mystic | 5431 [5084-5685] | 2505 | +117% * | +60% OUT / -19% | 14951 [14584-15315] | 9148 | +63% * | +76% OUT / +18% |
| Elementalist | 3397 [3002-3597] | 2641 | +29% * | +0% / -14% | 8507 [7396-9130] | 8493 | +0% | +0% / +9% |
| Illusionist | 2632 [2503-2774] | 2641 | -0% | -23% / -14% | 8344 [8145-8506] | 9129 | -9% * | -2% / +18% |
| Thief | 4066 [3393-5059] | 3543 | +15% | +20% / +15% | 5625 [5072-6325] | 6437 | -13% * | -34% OUT / -17% |
| Ninja | 3017 [2862-3148] | 3517 | -14% * | -11% / +14% | 8251 [7572-8778] | 6610 | +25% * | -3% / -15% |
| Samurai | 5728 [5139-6569] | 3341 | +71% * | +69% OUT / +8% | 13958 [13368-14402] | 6639 | +110% * | +64% OUT / -14% |
| Necromancer | 3832 [3724-3976] | 3525 | +9% * | +13% / +14% | 6586 [6559-6636] | 6688 | -2% * | -23% / -14% |
| Lich | 3769 [3746-3801] | 2627 | +43% * | +11% / -15% | 8780 [8534-8972] | 7315 | +20% * | +3% / -6% |
| Bone Lord | 2595 [2491-2654] | 3300 | -21% * | -24% / +7% | 4859 [4201-5291] | 6725 | -28% * | -43% OUT / -13% |
| Monk | 3327 [3202-3453] | 3084 | +8% * | -2% / +0% | 6419 [6158-6604] | 6620 | -3% | -25% / -15% |
| Shadowfist | 3169 [3101-3270] | 3446 | -8% * | -7% / +12% | 6662 [6396-7031] | 6609 | +1% | -22% / -15% |
| Iron Sage | 2979 [2842-3136] | 2641 | +13% * | -12% / -14% | 7889 [7621-7997] | 8078 | -2% | -7% / +4% |
| Templar | 3860 [3823-3943] | 2645 | +46% * | +14% / -14% | 11050 [10881-11337] | 8898 | +24% * | +30% OUT / +15% |
| Inquisitor | 3472 [3389-3531] | 2644 | +31% * | +2% / -14% | 9192 [8844-9542] | 9129 | +1% | +8% / +18% |
| Sentinel | 3331 [3208-3445] | 2631 | +27% * | -2% / -15% | 9185 [9020-9565] | 8586 | +7% * | +8% / +11% |

Level 1000 (band +-25%). Median of the 21 classes, measured / modelled: 1 target 6378 / 6017, 5 targets 14706 / 13731.

| Class | 1 target measured (min-max) | modelled | gap | vs median, measured / modelled | 5 targets measured (min-max) | modelled | gap | vs median, measured / modelled |
|---|---:|---:|---:|---|---:|---:|---:|---|
| Warrior | 7242 [6980-7403] | 6868 | +5% * | +14% / +14% | 16586 [15778-17229] | 13259 | +25% * | +13% / -3% |
| Juggernaut | 6097 [5885-6320] | 6837 | -11% * | -4% / +14% | 15062 [14434-15564] | 13088 | +15% * | +2% / -5% |
| Berserker | 6712 [6532-7028] | 5590 | +20% * | +5% / -7% | 18408 [17424-18989] | 15565 | +18% * | +25% OUT / +13% |
| Ranger | 7815 [6238-9508] | 6853 | +14% | +23% / +14% | 12274 [11608-12674] | 11704 | +5% * | -17% / -15% |
| Deadeye | 11388 [9289-12245] | 7252 | +57% * | +79% OUT / +21% | 13571 [12206-15027] | 10628 | +28% * | -8% / -23% |
| Beastmaster | 6053 [5571-6551] | 5292 | +14% * | -5% / -12% | 23231 [21282-25029] | 15396 | +51% * | +58% OUT / +12% |
| Mystic | 5518 [5465-5577] | 5123 | +8% * | -13% / -15% | 16445 [15759-17034] | 15091 | +9% * | +12% / +10% |
| Elementalist | 5456 [4883-5791] | 5179 | +5% | -14% / -14% | 14706 [14324-15482] | 15330 | -4% * | +0% / +12% |
| Illusionist | 4716 [4686-4758] | 5189 | -9% * | -26% OUT / -14% | 12558 [12286-12731] | 14706 | -15% * | -15% / +7% |
| Thief | 3955 [3593-4353] | 6771 | -42% * | -38% OUT / +13% | 6212 [6050-6323] | 11888 | -48% * | -58% OUT / -13% |
| Ninja | 5778 [5463-6024] | 6779 | -15% * | -9% / +13% | 16331 [15842-17351] | 11819 | +38% * | +11% / -14% |
| Samurai | 7261 [6886-7769] | 6552 | +11% * | +14% / +9% | 19756 [19224-19983] | 11784 | +68% * | +34% OUT / -14% |
| Necromancer | 6571 [6532-6615] | 6800 | -3% * | +3% / +13% | 14048 [13379-14565] | 14178 | -1% | -4% / +3% |
| Lich | 7059 [6950-7266] | 6017 | +17% * | +11% / +0% | 16267 [15725-16718] | 14110 | +15% * | +11% / +3% |
| Bone Lord | 4613 [4427-4741] | 6012 | -23% * | -28% OUT / -0% | 9387 [9054-10104] | 12476 | -25% * | -36% OUT / -9% |
| Monk | 6933 [6470-7250] | 6901 | +0% | +9% / +15% | 14087 [13781-14367] | 13731 | +3% * | -4% / +0% |
| Shadowfist | 6415 [6005-7069] | 6574 | -2% | +1% / +9% | 12073 [11542-12659] | 11784 | +2% | -18% / -14% |
| Iron Sage | 5476 [5383-5550] | 5557 | -1% | -14% / -8% | 14679 [14253-14942] | 15061 | -3% * | -0% / +10% |
| Templar | 6378 [5980-6780] | 5159 | +24% * | +0% / -14% | 17207 [16567-17870] | 14948 | +15% * | +17% / +9% |
| Inquisitor | 6693 [6300-6898] | 5146 | +30% * | +5% / -14% | 15599 [14949-15903] | 14382 | +8% * | +6% / +5% |
| Sentinel | 4566 [4317-4752] | 5156 | -11% * | -28% OUT / -14% | 10629 [10488-10920] | 13429 | -21% * | -28% OUT / -2% |

**Outside the band, measured.** 26 rows, none of them in the modelled table. Level 100: Ranger 5 targets -32%, Beastmaster 5 targets +35%, Ninja 5 targets -34%, Bone Lord 5 targets -38%, Templar 5 targets +32%, Inquisitor 1 target +41%. Level 500: Deadeye 1 target +37%, Beastmaster 1 target -29%, Mystic +60% and +76%, Thief 5 targets -34%, Samurai +69% and +64%, Bone Lord 5 targets -43%, Templar 5 targets +30%. Level 1000: Berserker 5 targets +25%, Deadeye 1 target +79%, Beastmaster 5 targets +58%, Illusionist 1 target -26%, Thief -38% and -58%, Samurai 5 targets +34%, Bone Lord -28% and -36%, Sentinel -28% and -28%. The modelled value of each of these rows is in the table above (all inside the band).

**Deadeye and Ranger at level 100 on the new kit.** The model carries the old measurement of both classes, so the derived loss of the Deadeye's trade (Skewering Line for Seeker Mine, -14.1% on 1 target and -11.4% on 5 targets in `rotation_sim.py`) is not in its numbers. Measured against the model:

| | 1 target measured [min-max] | modelled | gap | 5 targets measured [min-max] | modelled | gap |
|---|---:|---:|---:|---:|---:|---:|
| Deadeye | 704 [615-774] | 704 | +0.1% | 761 [722-820] | 813 | -6.4% |
| Ranger | 659 [557-765] | 713 | -7.6% | 738 [646-802] | 817 | -9.7% |

Against the old table (every list spell for 1 target, helper for 5 targets): Deadeye 704 against 1012 and 761 against 1012, ratios 0.70 and 0.75; Ranger 659 against 1153 and 738 against 1101, ratios 0.57 and 0.67. The model's own ratios to the old table are 0.70 and 0.80 for the Deadeye and 0.62 and 0.74 for the Ranger (the `classDamage` 0.54 and 0.48 and the auto gain). So the Deadeye is at the model without any trade loss (1.00 and 0.94 of it) and the Ranger, whose set did not change, is at 0.92 and 0.90 of it. The Deadeye against the Ranger of the same line: +8% and +4%, not -14% and -11%. With the loss the model would say 605 and 720; the 1 target samples reach down to 615 and the 5 target samples to 722. Reading: the trade costs the Deadeye nothing visible at level 100. Caveat: both classes also changed build (`marked_target` holds 624, 621 and 561, the old `hunters_focus` only 621; `sharpshooter` gained 561), which raises both and is not separated here.

**Deadeye pin.** The measured Deadeye agrees with the model within the spread at 1 target (+0.1%, half range 11%) and at 5 targets (-6.4%, half range 6.5%), so the sentence "until the class is measured again" was replaced by this result (Ranger line mines section). The `Deadeye@100` exception in `pvp_balance_config.lua` stays: without it `pvp_model.py --check` fails with "Deadeye level 100, burst: 0.97 against the limit 0.90" and nothing else changes. The model reads the damage per second of the old kit and the opening share of the new set, whose average fell 14% in `rotation_sim.py`. The measurement says the average did not fall, so the opening share would be the old 0.83 and the row would not be needed. For the exception to go, `pvp_model.py` would have to take the opening to average ratio of the Deadeye's level 100 set from the old kit (0.83) or the set's average from a measured source; both are model changes, not made here. `Deadeye@1000` is untouched.

**Where model and measurement disagree by more than the spread, and why.** Evidence marks: measured (a run in this section), read (from code and config), inferred (not isolated).

- Whole table, +5% to +10% at the median (median gap 3.9 to 14.7% by column, level 500 1 target the highest): the model is low. Candidates: the auto gain of O429 is understated for builds that carry attack speed nodes, and src-patch 0088 (floor 333 ms, cap 76%) is not computed; neither was isolated. Auto attack only and spells only runs were tried and dropped: a spell without an attack target does nothing for the Lich, Monk, Shadowfist and Necromancer lines, and an auto only run is 20% to 150% above the model's auto term while the sum of the two parts is far from the full run, so the split cannot test the O429 term. (inferred)
- Tree builds, the largest single cause (measured). Another Recommended build of the same class and level moves the damage by -44% to +83%. Table below, 2 samples for the other build. Bone Lord: the old `ossuary_fury` took 642, which is `bone_army` now, and `bone_army` lands near the model (-2% at 500 and +10% at 1000 on 1 target) while the new `ossuary_fury` is 21% and 23% low. Lich 500: `soul_reaper` -6% of the model, `rot_curser` +43%. Templar: `pyre_walker` +3% at 500, `zealot` +46%. Deadeye 1000 1 target: `cascade_hunter` +1%, `marked_target` +57%. Sentinel: `retributor` is a retaliation build now and sits at -11% and -21% of the model at 1000, `bastion` at -2% and -9%. Beastmaster, Ranger and Ninja move 24% to 83% between their builds.
- Not a build matter, the model is off in both builds (measured): Mystic at 500 on 1 target (+117% with `arcanist`, +47% with `mana_weaver`), Samurai at 500 on 1 target (+71% with `iaido_striker`, +125% with `bloodblade`) and on 5 targets at 500 and 1000 (+110% and +68%), Inquisitor at 500 and 1000 on 1 target (+31% and +30%, +34% and +40% with `ember_brand`), Thief at 1000 on 1 target (-42% with `venomblade`, -41% with `cutthroat`). The old table has a low outlier at Mystic 500 (every list spell 512 at 100, 1109 at 500, 3737 at 1000: 2.2 times for the first step where most classes show 4 to 10 times) and the `classDamage` point of 2.08 at 500 was fitted to it; the new Mystic at 500 is 5431, as high as at 1000 (5518). The Samurai 5 target rows are 2 to 5 times the old values where the model multiplies by 1.22 to 2.24 (500: 2817 became 13958); cause not found, and both builds are far above the model. The Thief at 1000 is 3955 (4010 with `cutthroat`), the same as at 500 (4066), with the same gear as the Ninja and Samurai (identical weapon ids) who reach 5778 and 7261; the model has 6771. Cause not found; the old Thief row (7340, an outlier up in the old report) times `classDamage` 0.78 carries the error. (inferred for the Mystic point, measured for the Samurai and Thief rows, cause open)
- O429 (base attack intervals): no row points at it alone. The model gain of 1.44 to 1.54 is the biggest model term and the median offset is +5% to +10%, but nothing separates it from 0088 and the builds.
- O454 (weapon families): not visible. The weapon families are damage neutral by design; Thief, Ninja and Samurai wear the same sword at 1000 and differ by 1.5 to 1.8 times, which is a class matter, not a family one. (read)
- O455 and O446: the Deadeye result above. The default rotation sets did not change, as stated; the printed rotations match the old ones except the Deadeye. (measured)

**Build experiment** (measured, 2 samples for the other build, 1 and 5 targets, damage per second; default / other / modelled):

| Class | Level | Default build | Other build | 1 target: default / other / modelled | 5 targets: default / other / modelled |
|---|---:|---|---|---|---|
| Thief | 500 | venomblade | cutthroat | 4066 / 4085 / 3543 | 5625 / 9877 / 6437 |
| Ninja | 500 | twin_fangs | phantom | 3017 / 5511 / 3517 | 8251 / 9487 / 6610 |
| Samurai | 500 | iaido_striker | bloodblade | 5728 / 7530 / 3341 | 13958 / 13254 / 6639 |
| Sentinel | 500 | retributor | bastion | 3331 / 3895 / 2631 | 9185 / 10236 / 8586 |
| Inquisitor | 500 | judge | ember_brand | 3472 / 3553 / 2644 | 9192 / 9887 / 9129 |
| Templar | 500 | zealot | pyre_walker | 3860 / 2721 / 2645 | 11050 / 8198 / 8898 |
| Deadeye | 500 | marked_target | cascade_hunter | 4648 / 2705 / 3441 | 7021 / 6532 / 6642 |
| Beastmaster | 500 | wild_volley | pack_leader | 2411 / 1825 / 2626 | 10315 / 5739 / 8852 |
| Bone Lord | 500 | ossuary_fury | bone_army | 2595 / 3218 / 3300 | 4859 / 5540 / 6725 |
| Lich | 500 | rot_curser | soul_reaper | 3769 / 2461 / 2627 | 8780 / 5271 / 7315 |
| Ranger | 500 | sharpshooter | stormquiver | 4199 / 2414 / 3484 | 8932 / 7633 / 7868 |
| Mystic | 500 | arcanist | mana_weaver | 5431 / 3683 / 2505 | 14951 / 8714 / 9148 |
| Thief | 1000 | venomblade | cutthroat | 3955 / 4010 / 6771 | 6212 / 10076 / 11888 |
| Ninja | 1000 | twin_fangs | phantom | 5778 / 10591 / 6779 | 16331 / 17574 / 11819 |
| Samurai | 1000 | iaido_striker | bloodblade | 7261 / 9318 / 6552 | 19756 / 16907 / 11784 |
| Sentinel | 1000 | retributor | bastion | 4566 / 5034 / 5156 | 10629 / 12216 / 13429 |
| Inquisitor | 1000 | judge | ember_brand | 6693 / 7202 / 5146 | 15599 / 17713 / 14382 |
| Templar | 1000 | zealot | pyre_walker | 6378 / 4702 / 5159 | 17207 / 13436 / 14948 |
| Deadeye | 1000 | marked_target | cascade_hunter | 11388 / 7297 / 7252 | 13571 / 12768 / 10628 |
| Beastmaster | 1000 | wild_volley | pack_leader | 6053 / 6576 / 5292 | 23231 / 17866 / 15396 |
| Bone Lord | 1000 | ossuary_fury | bone_army | 4613 / 6594 / 6012 | 9387 / 12441 / 12476 |
| Lich | 1000 | rot_curser | soul_reaper | 7059 / 5495 / 6017 | 16267 / 11094 / 14110 |
| Ranger | 1000 | sharpshooter | stormquiver | 7815 / 4676 / 6853 | 12274 / 16483 / 11704 |
| Mystic | 1000 | arcanist | mana_weaver | 5518 / 4506 / 5123 | 16445 / 11080 / 15091 |

**Smallest change that brings the model back to the measurement (proposed, not applied).** Re-anchor the table instead of tuning factors: in `class_dps_measured.csv` put the 126 measured means into `every_spell_1t` and `helper_5t` (and `helper_1t` as the same number as `every_spell_1t`), set `auto_share_1t`, `auto_share_5t` and `extra_share_5t` to 0 and `class_damage_before` to the `classDamage` of today. Then `model()` returns the measurement and the O429 gain, the extra target factor and the class factors drop out of the formula until the next change. Consequences, because the measured table is not inside the band: `class_dps_model.py --check` fails for the 26 rows above, and `boss_model.py`, `pack_model.py`, `tower_model.py`, `survival_model.py`, `pvp_model.py` and the Infinity Tower curves read `dps()` and move with it. That is a balance decision for the owner, not a model repair. A smaller step that keeps the structure: correct only the rows that are off in both builds, that is `classDamage` of the Mystic at 500 (2.08 would be 1.2 to 1.3 to put it on the median), the Samurai 5 target rows, the Inquisitor on 1 target, and the Thief at 1000 on 1 target; the build rows (Bone Lord, Templar, Lich, Deadeye, Beastmaster, Sentinel) belong to the builds, not to the class factors. The honest limit stays: one build per class decides the table, and the builds move a class by up to +-80%.

**Not measured.** Levels between 100, 500 and 1000. The real client helper (a protocol bot casts, as in 2026-11-06). The every list spell mode as a second run, because it is the helper mode now (item 4 of the task); the whole run took about 3 hours, the faulty first pass and the build experiment included, so the 4 hour limit did not decide. Auto attack and spell parts apart (see above). The old trees node by node. Gems, runes, orbs, uniques, potions, resistances and monster levels, as before. Unity and the Android admin app were not involved. The harness and the raw results stay out of git.

### PvP model (O444, 2026-11-09; COMPUTED, not measured)

`server/tools/pvp_model.py --check` (limits and named exceptions: `data/scripts/chaos/pvp_balance_config.lua`; method and inputs: README of the
server "PvP model (O444)"). One duel per pair of classes at one level, class damage from `class_dps_model.py`, toughness from `survival_model.py`,
the engine's half damage between players, healing x0.70 in PvP combat. Burst is the share of the median class's pool dealt in the first 3 s; sustain
is the class's healing over what the median class deals to it (above 1.0 it cannot be killed by it); the duel columns are the damage race with no
healing (with healing nearly every duel is a draw). Duels decided of 210 pairs: 179 at level 100, 178 at level 500, 183 at level 1000.

| Class | burst 100 / 500 / 1000 | seconds to kill the median class (no healing) | seconds to die to it (no healing) | sustain | duels W/L/D at 100 | at 500 | at 1000 |
|---|---|---|---|---|---|---|---|
| Warrior | 0.72 / 0.70 / 0.64 | 7.0 / 7.5 / 8.0 | 7.6 / 13.3 / 20.3 | 4.37 / 2.55 / 2.86 | 6/10/4 | 13/2/5 | 18/1/1 |
| Juggernaut | 0.62 / 0.72 / 0.57 | 8.3 / 8.1 / 8.1 | 9.4 / 11.2 / 13.1 | 5.43 / 1.96 / 1.80 | 8/10/2 | 9/8/3 | 9/8/3 |
| Berserker | 0.81 / 0.56 / 0.52 | 6.3 / 9.6 / 9.9 | 6.1 / 8.7 / 11.5 | 4.13 / 1.61 / 1.62 | 6/11/3 | 2/15/3 | 3/13/4 |
| Ranger | 0.81 / 0.21 / 0.16 | 6.0 / 7.5 / 8.1 | 10.0 / 11.1 / 12.5 | 4.96 / 1.44 / 1.14 | 12/5/3 | 10/8/2 | 8/8/4 |
| Deadeye | 0.80 / 0.93 / 1.00 | 6.0 / 7.6 / 7.6 | 10.5 / 11.3 / 12.9 | 4.99 / 1.47 / 1.14 | 12/5/3 | 10/8/2 | 9/7/4 |
| Beastmaster | 0.89 / 0.40 / 0.41 | 6.3 / 10.0 / 10.4 | 12.2 / 17.6 / 22.1 | 5.39 / 1.88 / 1.78 | 14/1/5 | 13/2/5 | 14/3/3 |
| Mystic | 0.28 / 0.39 / 0.37 | 8.4 / 10.5 / 10.8 | 14.8 / 19.2 / 21.5 | 6.47 / 2.58 / 2.31 | 12/4/4 | 13/2/5 | 13/3/4 |
| Elementalist | 0.57 / 0.47 / 0.43 | 8.3 / 9.9 / 10.7 | 14.8 / 18.0 / 21.7 | 6.47 / 2.45 / 2.34 | 12/3/5 | 13/2/5 | 14/3/3 |
| Illusionist | 0.98 / 0.40 / 0.38 | 6.5 / 9.9 / 10.7 | 13.5 / 17.5 / 19.4 | 6.76 / 2.46 / 2.15 | 16/1/3 | 13/2/5 | 12/6/2 |
| Thief | 0.60 / 0.49 / 0.44 | 6.7 / 7.4 / 8.2 | 5.3 / 6.8 / 8.3 | 5.13 / 2.01 / 1.82 | 1/15/4 | 2/15/3 | 2/18/0 |
| Ninja | 0.77 / 0.66 / 0.54 | 5.9 / 7.5 / 8.2 | 6.0 / 7.9 / 9.9 | 5.85 / 2.39 / 2.12 | 6/11/3 | 4/12/4 | 3/13/4 |
| Samurai | 0.67 / 0.46 / 0.52 | 5.9 / 7.9 / 8.4 | 7.8 / 10.3 / 13.8 | 6.34 / 2.31 / 2.39 | 11/9/0 | 9/10/1 | 9/8/3 |
| Necromancer | 0.96 / 0.72 / 0.67 | 6.1 / 7.5 / 8.1 | 14.2 / 17.5 / 19.4 | 6.78 / 2.35 / 2.03 | 20/0/0 | 19/1/0 | 17/1/2 |
| Lich | 0.63 / 0.56 / 0.62 | 7.0 / 10.0 / 9.2 | 14.8 / 17.6 / 19.8 | 6.74 / 2.49 / 2.22 | 16/1/3 | 13/2/5 | 14/2/4 |
| Bone Lord | 0.66 / 0.62 / 0.49 | 7.2 / 8.0 / 9.2 | 14.2 / 22.1 / 27.5 | 7.05 / 2.82 / 2.82 | 15/1/4 | 20/0/0 | 20/0/0 |
| Monk | 0.31 / 0.26 / 0.29 | 8.3 / 8.5 / 8.0 | 5.8 / 8.2 / 11.6 | 4.47 / 1.81 / 1.79 | 0/17/3 | 2/14/4 | 8/11/1 |
| Shadowfist | 0.33 / 0.28 / 0.26 | 8.7 / 7.6 / 8.4 | 5.6 / 7.6 / 10.8 | 4.16 / 1.50 / 1.61 | 0/18/2 | 2/13/5 | 3/13/4 |
| Iron Sage | 0.30 / 0.21 / 0.22 | 8.7 / 9.9 / 9.9 | 6.2 / 7.6 / 8.6 | 7.80 / 2.27 / 1.75 | 0/17/3 | 0/19/1 | 1/19/0 |
| Templar | 0.62 / 0.52 / 0.49 | 8.7 / 9.9 / 10.7 | 6.9 / 10.8 / 12.5 | 3.82 / 1.91 / 1.65 | 3/15/2 | 5/12/3 | 3/13/4 |
| Inquisitor | 0.63 / 0.46 / 0.45 | 7.0 / 9.9 / 10.7 | 5.8 / 7.3 / 8.0 | 3.55 / 1.28 / 1.07 | 3/15/2 | 0/19/1 | 0/20/0 |
| Sentinel | 0.65 / 0.52 / 0.50 | 8.2 / 10.0 / 10.7 | 8.6 / 11.1 / 13.2 | 4.48 / 1.79 / 1.70 | 6/10/4 | 6/12/2 | 3/13/4 |

Medians: pool 1924 at 100, 10974 at 500, 21812 at 1000; damage per second 607, 3084, 6017; healing in PvP 1360, 1967, 3019 a second.
With the Recommended builds of O442 the median pool is 1842 at 100, 10968 at 500 and 22099 at 1000. The table above was made before them. Three level 100 bursts read higher against the smaller pool: Illusionist 1.01, Necromancer 0.99, Beastmaster 0.92. `pvp_balance_config.lua` pins them.

## Honest notes / limitations

- Tested on the base server (TFS 1.4 based, protocol 10.98) with the real client: every spell was cast through its script against dummies and
  against a second player, see "Roles and balance". Not tested: party rules (needs two clients in one party), very large crowds.
- spellid: 200-249 without 237 (the base server's Duelist's Oath has 237), a block no other stock spell of the server uses (the client's
  stock table had ten of these ids for spells the server does not have or has under another id; `game_chaosspells/spellfix.lua` moves
  them). Ids must stay below 256: the engine keeps a spell id in one byte and the 10.98 cooldown packet
  (`ProtocolGame::sendSpellCooldown`) sends it as one byte, so an id like 410 arrives as 154 and the engine and the client (action bar,
  helper) put the cooldown on the wrong spell. The base spells with ids 258-397 are renumbered below 256 by `tools/patch_spell_ids.py`
  (server/README.md "Spell ids below 256").
  The stock file also has a duplicate spellid (106) not related to this work.
  The new lines use ids that are free in the base server's spells.xml and in the client's stock spell list: 180-188 (the
  Necromancer line), 63-72 (the Monk line; 73, 74 kept free), 189-191, 198, 199 and 250-253 (the Templar line).
- Word prefixes: many words start with existing words (`kah ...` vs Reaver's Spin `kah`, `saen gal vas vert` vs `saen gal`, ...). TFS picks the longest match and none of the shorter spells takes parameters, so this
  should be fine. No chaos words start with the words of a parameterised spell (sekh, ash ul, vael kal, saen kin, alana sio).
- Manually looped spells (chain lightning jumps, warcry, pulls, ticks) only affect monsters that are not player summons; direct area combats follow the engine's normal PvP rules
  (see PvP above). Party protection could not be tested (needs two clients in one party). Slows/pulls can be used on bosses (Tear in the Weave skips monsters with more than 20000 max health; others rely on monster immunities).
- Moonfang Pack tries "Spirit Wolf", "Winter Wolf", "Wolf" in that order (summoning needs one of them to exist). Hall of Mirrors needs the "Clone" monster
  (reference: `data/monster/lua/clones/clone.lua`); both spells cancel with a message otherwise. Wolves/clones are removed after 40s/10s via addEvent.
- Iron Bellow has no damage-reduction debuff on monsters (vanilla conditions cannot lower a monster's damage); it taunts and slows, and the knight's own
  Iron Will is applied by `data/scripts/chaos/spell_guard.lua` (an onHealthChange event that checks the condition sub id 71009). Crimson Covenant/Banner Call/Red Frenzy use
  `CONDITION_ATTRIBUTES` with distinct sub ids so they stack with each other and with stock buffs.
- No stock `playSound` calls are made, so the spells are silent unless you add them.
- Ticking zones (Grove, Frozen Crypt) store the position at cast time and stop when the caster dies or logs out. Blessed Earth does not: since O466 each pulse is centred on the caster's position at that moment (`tests/blessed_earth_test.lua`).
- Knight spells need a wielded weapon (`needweapon=1`); Vaulting Cleave teleports through anything that is not a blocking tile, it does not path-check.

## Client side (not implemented)

The server only needs the files above. Spell list and action bar come from the client:
- OTClient: add entries for the 36 spells to the client's spell list data (in the stock OTClient `modules/gamelib/spells.lua`, `SpellInfo`/`SpellIcons` tables:
  name, words, spellid, icon, level, mana, group, vocations) and provide icons in the matching sprite/image folder, otherwise they show without icon. Exact files differ per client fork.
- Official Tibia 10.98 client: its spell list is built in and cannot be extended; the spells still work by typing the words or via hotkeys/text hotkeys.
Use the spellid column above as the id, and the words as the spell's words.

## Client side
The client side is done in `client/overlay/modules/game_chaosspells` (spell list, action bar, icons); regenerate its data with `python3 -I client/tools/gen_spell_data.py` after changing `spells_chaos.xml`. The icons (cells 201..277, drawn by `client/tools/gen_spell_icons.py`) live in the complete generated spell icon sheets in `client/overlay/data/images/game/spells/`; rebuild those with `client/tools/gen_all_spell_icons.py`. See `client/MANIFEST.md`.

### Warrior and Ranger line keystones (2026-10-20, computed, not measured in game)

Numbers are in `archetypes_config.lua`. Executioner's Verdict: hits x0.90 while the target is above 60% health, full
damage from 60% down, and a hit that would leave a monster at 15% or less kills it. Never on a boss.
Earthbreaker: 3 hits x0.90 and the 4th x1.50, plus a 60% slam on up to 6 monsters, so single target 1.05 per hit.
Rampage: 5 stacks give +30% damage and +20% damage taken. Last Stand: one lethal hit per 90 s, then 5 s of -40%.
Longshot: +30% at 7 sqm, x0.85 at 2 sqm or less. Barbed Quiver: hit x0.90 plus 60% bleed, 1.50 of a hit over 4 s.
Opening Shot: +80% on the first hit, x0.93 after. Hobbling Shot: 25% chance, hobbled targets take +20%, x0.92 else.

### Signature keystones of the Thief, Necromancer, Monk and Templar lines (2026-10-20, computed, not measured in game)

The 621 / 624 variants of those lines (`class_keystones_config.lua`; server/README.md "Passive tree keystones"). Sized
against the two keystones the owner named, read the way "Keystones verified in game" measured them: the damage of a fight
with the keystone over the same fight without it, on one enemy and on a pack of five standing together. The model is
`ChaosClassKeystones.model` (`class_keystones_core.lua`); `tests/class_keystones_test.lua` asserts that every damage
keystone's best case is at least Deadeye's +15% and at most 5% over Ricochet's pack, and that none gains more than
Shadow Twin's +18% or loses more than its price on one enemy.

| Keystone | Class line | One enemy | Pack of 5 | How |
|---|---|---|---|---|
| Ricochet (reference) | Ranger | 1.00 | 2.07 | 1 + 65% + 42% on the bounces |
| Deadeye (reference) | Ranger | 1.15 | 1.15 | 15% of the bolts x2 |
| Shadow Twin | Thief | 1.18 | 1.18 | 30% x 60%; price: 6% more damage taken |
| Viper's Verdict | Thief | 1.165 | 1.165 | 20% x2 on a poisoned target (1.20), x0.85 without poison; 90% of the hits on a poisoned target (Blackblood Creed or the Poison Blades buff poison every hit, the first hit lands before the poison) |
| Corpse Detonation | Necromancer | 0.92 | 1.21 | 5 monsters of one health: 4 + 3 + 2 + 1 explosions of 12% = 1.2 of a monster's health for free; 5 / (3.8 / 0.92) |
| Reaper's Toll | Necromancer | 1.17 | 1.17 | 60% of a monster's health at x0.92, the last 40% at x2: 1 / (0.6 / 0.92 + 0.4 / 2) |
| Seventh Palm | Monk | 1.16 | 2.04 | (4 x 0.90 + 2.2) / 5; + 2.2 x 50% x 4 neighbours / 5 |
| Piercing Palm | Monk | 0.95 | 2.00 | 0.95 x (1 + 70% + 40%) with two enemies behind the target in a line; a ring of monsters gives about half the gain |
| Dawnchain | Templar | 1.00 (spells x0.90) | 1.85 | 1 + 55% + 30% on melee weapon hits |
| Radiant Rebuke | Templar | 0.90 (weapon hits) | 0.90 + nova | defensive: 20% of melee / ranged hits blocked (Bulwark 15%) |

- Radiant Rebuke's nova, an estimate with the numbers of the Thorns check (server/README.md "Passive tree: class
  sections", level 300, magic level 25, monster hits of 568 after the defences): 4 monsters hitting every 2 s give 2 hits
  a second, 0.4 blocks a second and, with the 1 s internal cooldown, about 0.3 novas a second of 568 + 100 on up to 4 of
  them (x1.2 stat window): about 960 a second, near 40% of the Templar's computed 5-target damage at level 300 (C4 1422 +
  the kit's 982), while melee and ranged damage taken drops by 20%. One enemy: about a quarter of that. Weapon hits pay
  10%, so a Templar that fights mostly with spells keeps nearly all of it; the nova scales with what the pack hits for.
- The prices follow the existing keystones: a trade that every fight sees (Shadow Twin takes more damage, Viper's Verdict
  needs poison, Corpse Detonation and Reaper's Toll lose 8% outside their window, Seventh Palm and Piercing Palm lose on
  the plain hits, Dawnchain on the spells, Radiant Rebuke on the weapon hits and needs a shield).
- Not measured on the dummies or in game. The pack numbers assume every proc finds its targets, as the Ricochet row does.

## Attack speed to 3 per second (O426, owner 2026-11-06)

The floor of the auto attack moved from 1000 ms to 333 ms (src-patch 0088), the bonus cap from 40% to 76%, the weapon + gems
cap from 15 to 30, the tree from 8 to 15 and tree + worn pieces from 12 to 45 (server/README.md "Attack speed cap" has the
table of every source and what each class reaches). A hit under 1000 ms is cut to `(interval / 1000) ^ 0.63`: at 3 per second
a hit is 50% and the damage per second +50% against 1 per second (+16% at 1.5, +29% at 2, +40% at 2.5). The spell balance
numbers of this file are unaffected (spells never use the auto attack interval; the Monk's chi is one per 2 s at most), and so
are the weapon models: `weapon_sim.py` uses the weapons' own intervals (2000 ms and up), where the factor is 1. A min-maxed
build gains +41% to +56% auto attack damage per second over the old best build (1 swing per second), a typical build up to
1.45 - 1.73x of the same class without speed. Not measured on a live server.

## Ranger line mines (O455)

Owner, 2026-11-09: "Ranger pode ter minas". Seeker Mine (100) and Detonate Mines (104) are in the Ranger and Deadeye kits again
(the Thief line kept them). The Beastmaster holds them as extra spells, no trade (owner 2026-11-10): see "Beastmaster" below.

Rule: Seeker Mine is an attack spell, so a class that takes it trades one attack spell out (13 per class,
`tools/ci/check_attack_counts.py`; the one named exception is the Beastmaster, 14). The traded spell is picked by `rotation_sim.py` (best set of 5 per level, score = 1 target +
0.25 x 5 targets), not in an Auto preset or card, not an identity spell, and it must keep the cooldown ladder
(`rotation_sim.py --ladder --check`, no spell changes its cooldown) and the class DPS band (`class_dps_model.py --check`).
Detonate Mines is a support spell; the cap is 24, so there is no trade for it.

| Class | Traded out | Score loss, mean over levels (worst) | At 100 / 500 / 1000 | Other candidates |
|---|---|---|---|---|
| Ranger | Radiant Shard (level 300, retired) | 0.0% (0.0%) | 0 / 0 / 0 | Arrowstorm 2.4%, Skewering Line 6.2%, Blessed Earth 6.6% (band breach at 100), Sunspear 13.1% |
| Deadeye | Skewering Line (level 60) | 4.9% (17.3%) | 1 target -14% / 0 / 0, 5 targets -11% / 0 / 0 | Sunspear 4.9% but it moves Blessed Earth and Sunspear off the ladder, Gale Volley 1.8% breaks the band at 1000 (5 targets -26%) |

Beastmaster: Packhunter's Dart is the data minimum (0.5%) but only the Beastmaster has it, and taking it out moves the level 400
best set to Pack Frenzy, so `companion_model.py --check` fails (wolves 51% of the damage, limit 50%). Blessed Earth fails the
same check at 1000 (146%, limit 140%). Sunspear is outside the DPS band at 500 on 1 target (-25.3%). Sanctum Burst and
Dawnpiercer are named in card texts and fall off the ladder. Nothing could be traded within the rules, so the owner decided on
2026-11-10 ("Beastmaster b, minas troca"): the Beastmaster holds Seeker Mine and Detonate Mines as EXTRA spells, 14 attack spells, no
trade. The exception is data in `check_attack_counts.py` (`EXCEPTIONS`, with the reason). With the mines added the cooldown ladder
(`rotation_sim.py --ladder --check`) and `companion_model.py --check` pass unchanged: the mines are `utility` rows, in no preset, so
the Beastmaster's Auto setup data and its modelled DPS do not move. Mine damage is the Ranger line's: same formula (see below).

Derived, not measured: `class_dps_measured.csv` was measured on the old kit and is not changed. The mines are cast by hand and
in no Auto rotation, so they add nothing to the modelled DPS. The Deadeye row of the model is the old measurement; the
rotation_sim ratio of its new best set (1 target -14.1%, 5 targets -11.4% at level 100, no change at 500 and 1000) puts it at
+0% / -29% of the median at level 100 (band 30%), still inside. That ratio is a derived number. The live measure of 2026-11-10 is in "Class DPS measured again (O459)" and does not show it.
The PvP model reads the same sets: the Deadeye's level 100 opening share rises from 0.83 to 0.97 because the set's average
fell, not because the opening hits more. `pvp_balance_config.lua` names it (`Deadeye@100`, burst 0.98). Measured again on 2026-11-10 (O459, "Class DPS measured again"): the Deadeye at level 100 deals what the model says within the spread, 704 against 704 on 1 target and 761 against 813 on 5 targets, so the derived loss of the trade does not show. The row stays, because without it `pvp_model.py --check` fails at 0.97 against the limit 0.90.

Mine damage of a Ranger line character: `snares_config.lua` damage with power = the best of distance skill x distance attack,
blade and shuriken power (`_snares.lua` `M.power`), the same formula and the same input as Snare Trap, which the line already
casts; no class or weapon check. A mine is the trap hit x 1.15. At the same level and power it hits the same as a Thief's.

## Weapon families (O454, owner 2026-11-10; computed, not measured)

Sword, axe and club get a trait each on the basic melee attack (server/README.md "Weapon families (O454)"); the class damage the
balance models rest on does not move. `class_dps_measured.csv` does not record which melee family each class was measured with
(the text above names a magic longsword for the Warrior, a sword for the Thief, two swords for the Ninja, one-handed and shield
for the Templar), so every family stays within 3% of today on one target. `python3 -I server/tools/weapon_family_model.py --check`
(CI) holds it, `--table` prints the rows below. The share of a class's damage that is the basic attack is the measured
`auto_share` moved by the swing rate gain of O429, as `class_dps_model.py` does; the 1 target and 5 target numbers are the model's
`class_dps_model.py` rows times the family change. The test layout of 5 targets is the main dummy and four around it.

One target, against today: sword 1.020 (full stacks, edge included), axe 0.975, club 0.975; highest over lowest 1.046.
Five targets (main target and four around it): axe +11.2% of the basic attack; a pack of any size: at most +11.2%.
Daze: 25% a hit, 0.7 s without attacking, 3.0 s of rest: held at most 18.9% of the time; a boss: 15% a hit, a 25% slow for 1.0 s, then 8.0 s of rest.

Per class and level (1 target now = `class_dps_model` row; sword at full stacks; the axe on 5 targets with four neighbours):

| Class | Level | Basic attack share 1 / 5 targets | 1 target now | sword | axe | club | 5 targets now | axe, 5 targets |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Warrior | 100 | 48% / 19% | 605 | 611 (+1.0%) | 598 (-1.2%) | 598 (-1.2%) | 1200 | 1226 (+2.2%) |
| Warrior | 500 | 34% / 14% | 3485 | 3509 (+0.7%) | 3456 (-0.9%) | 3456 (-0.9%) | 7161 | 7273 (+1.6%) |
| Warrior | 1000 | 34% / 14% | 6868 | 6915 (+0.7%) | 6811 (-0.8%) | 6811 (-0.8%) | 13259 | 13464 (+1.6%) |
| Juggernaut | 100 | 48% / 19% | 515 | 520 (+1.0%) | 509 (-1.2%) | 509 (-1.2%) | 1041 | 1063 (+2.2%) |
| Juggernaut | 500 | 35% / 13% | 3225 | 3248 (+0.7%) | 3197 (-0.9%) | 3197 (-0.9%) | 7761 | 7870 (+1.4%) |
| Juggernaut | 1000 | 32% / 13% | 6837 | 6882 (+0.6%) | 6782 (-0.8%) | 6782 (-0.8%) | 13088 | 13281 (+1.5%) |
| Berserker | 100 | 47% / 19% | 678 | 684 (+0.9%) | 670 (-1.2%) | 670 (-1.2%) | 1206 | 1231 (+2.1%) |
| Berserker | 500 | 36% / 11% | 2746 | 2766 (+0.7%) | 2721 (-0.9%) | 2721 (-0.9%) | 8878 | 8985 (+1.2%) |
| Berserker | 1000 | 36% / 11% | 5590 | 5630 (+0.7%) | 5540 (-0.9%) | 5540 (-0.9%) | 15565 | 15762 (+1.3%) |
| Thief | 100 | 48% / 29% | 631 | 638 (+1.0%) | 624 (-1.2%) | 624 (-1.2%) | 812 | 838 (+3.3%) |
| Thief | 500 | 45% / 22% | 3543 | 3576 (+0.9%) | 3503 (-1.1%) | 3503 (-1.1%) | 6437 | 6594 (+2.4%) |
| Thief | 1000 | 47% / 23% | 6771 | 6834 (+0.9%) | 6692 (-1.2%) | 6692 (-1.2%) | 11888 | 12188 (+2.5%) |
| Ninja | 100 | 48% / 36% | 726 | 733 (+1.0%) | 717 (-1.2%) | 717 (-1.2%) | 817 | 849 (+4.0%) |
| Ninja | 500 | 39% / 13% | 3517 | 3545 (+0.8%) | 3482 (-1.0%) | 3482 (-1.0%) | 6610 | 6707 (+1.5%) |
| Ninja | 1000 | 40% / 14% | 6779 | 6834 (+0.8%) | 6710 (-1.0%) | 6710 (-1.0%) | 11819 | 11998 (+1.5%) |
| Samurai | 100 | 44% / 31% | 725 | 732 (+0.9%) | 717 (-1.1%) | 717 (-1.1%) | 793 | 820 (+3.4%) |
| Samurai | 500 | 35% / 15% | 3341 | 3364 (+0.7%) | 3312 (-0.9%) | 3312 (-0.9%) | 6639 | 6752 (+1.7%) |
| Samurai | 1000 | 38% / 16% | 6552 | 6602 (+0.8%) | 6490 (-1.0%) | 6490 (-1.0%) | 11784 | 11994 (+1.8%) |
| Templar | 100 | 44% / 15% | 489 | 493 (+0.9%) | 483 (-1.1%) | 483 (-1.1%) | 939 | 955 (+1.6%) |
| Templar | 500 | 37% / 12% | 2645 | 2665 (+0.7%) | 2621 (-0.9%) | 2621 (-0.9%) | 8898 | 9014 (+1.3%) |
| Templar | 1000 | 37% / 12% | 5159 | 5197 (+0.7%) | 5111 (-0.9%) | 5111 (-0.9%) | 14948 | 15140 (+1.3%) |
| Inquisitor | 100 | 40% / 24% | 609 | 614 (+0.8%) | 603 (-1.0%) | 603 (-1.0%) | 808 | 830 (+2.7%) |
| Inquisitor | 500 | 35% / 13% | 2644 | 2663 (+0.7%) | 2621 (-0.9%) | 2621 (-0.9%) | 9129 | 9258 (+1.4%) |
| Inquisitor | 1000 | 35% / 13% | 5146 | 5182 (+0.7%) | 5101 (-0.9%) | 5101 (-0.9%) | 14382 | 14582 (+1.4%) |
| Sentinel | 100 | 44% / 22% | 517 | 521 (+0.9%) | 511 (-1.1%) | 511 (-1.1%) | 807 | 827 (+2.4%) |
| Sentinel | 500 | 38% / 12% | 2631 | 2651 (+0.8%) | 2606 (-1.0%) | 2606 (-1.0%) | 8586 | 8697 (+1.3%) |
| Sentinel | 1000 | 38% / 12% | 5156 | 5194 (+0.8%) | 5107 (-0.9%) | 5107 (-0.9%) | 13429 | 13601 (+1.3%) |

Not in the table, not measured: what the sword's extra swings are worth (more rolls of on-hit effects, hit by hit; the damage per
second is the same by construction), the daze's effect on the damage a clubber takes (a stunned monster of a pack cannot attack for
0.7 s: at most 18.9% of its time; the real share is lower and not measured), and the cleave against a real pack (the share of the hit that
lands on a neighbour is the number above, every neighbour takes its share of the hit after the styles).


## Rotation variants (O446, owner 2026-11-09; computed, not measured)

The Auto rotation gets variants, so that a build can be played with low attention and not only with the default set. A variant is
another list of at most 5 attack spells of the same pool, found by `rotation_sim.py` and written next to the default in
`client/overlay/modules/game_helperrotation/autorotation_data.lua` (the `ChaosAutoRotationData.variants` block, after the default
block). Nothing was run live. Every number below is the simulator's: the standing dummies, no tree, no gear, no auto attack, the
data pool of the helper (line spell quest attacks in from their level). `class_dps_measured.csv` and every balance model read the
default sets only and did not move.

- **default**: today's set, byte for byte. `server/data/spells/rotation_default_digest.txt` holds the sha256 of the default block
  (`rotation_sim.py --check` fails when it moves; `--write-digest` writes it, only when the default rows are meant to move). The
  digest was written from the file as it was before the variants (`d4af8197...`): the default rows are identical, the variants
  block only adds lines after them.
- **single**: the best set on 1 target (a boss). **pack**: the best set on 5 targets. **mines**: only for the six classes that hold
  Seeker Mine (Ranger, Deadeye, Beastmaster, Thief, Ninja, Samurai), the best score (1 target + 0.25 x 5 targets) of a set that holds
  Seeker Mine. The search is exhaustive over every set of at most 5 spells of the pool, a debuff kept up always in it.
- **Rules.** A variant keeps the default's rules: spells the class holds at the level, a cast on every 2 s attack group cooldown
  (a few defaults hold a longer gap, see the findings; a variant never does), the mana runway of 15 s (or the default's own when it
  is shorter), the cooldown ladder (no spell changes). Owner rule: at most +40% over the default in its specialty, never above (the best
  set under the cap is the variant); flag above +25%. A single or pack variant gains at least 5% in its specialty and pays at
  least 3% on the other count. A variant that comes out as the default at a level is not listed there. The data keeps one entry
  per level breakpoint of the class, valid up to the next one (`upTo`).
- **Mines.** The simulator models a mine as place, wait, detonate from `snares_config.lua`: Seeker Mine is one attack cast (cooldown
  6 s, group 2 s, 65 mana), armed 0.8 s later, and goes off when Detonate Mines is cast (1 s, no group, 20 mana: it takes no attack
  slot) or, with nobody casting it, when its fuse ends, 8 s after it is armed: 8.8 s after the throw at the latest. At a throw per
  cooldown a mine lives that long, so two are out at once (the cap is 5) and a pack of five fits the burst (8 targets). The
  damage per second does not depend on when a mine goes off, only on how often it is thrown, so the model counts it like any spell
  of that cooldown and the helper needs no Detonate Mines rule: the fuse is the rhythm (a burst timed by hand gains position, not
  damage per second, and the model cannot price position). The price of a mine is outside the standing dummies: the burst comes
  up to 8.8 s late and a pack that keeps moving costs the snares a third (measured: README "Snares, vigils and Hollow Vessel measured in
  game", -32% and -34%). The table shows that third applied to the mine's own part of the 5-target damage (`moving`). The mines variant
  has no gain and no price filter: it differs from the default by the mine, and it is for the builds that lay mines (Snarewright's
  Creed +25%, Fusewright's Charm +10%: their bonuses are not in these numbers).
- **What the Deadeye gets back.** The default of the Deadeye at level 100 lost 14.1% on 1 target and 11.4% on 5 targets when it traded
  Skewering Line for the mines (section "Ranger line mines (O455)"). The mines variant at level 100 is +18.2% / +39.0% over that
  default (118.5 / 454.1 against 100.2 / 326.6): +1.5% / +23.2% over the default it had before the trade, so it gives all of it back
  and more. The same at level 60: +12.9% / +24.3%; 160: +11.9% / +32.6%; 200: +5.9% / +17.1%.

Per class at levels 100 / 500 / 1000, the variant against the default, 1 target / 5 targets (`rotation_sim.py --variants --table`; "none"
= the default at that level, "-" = no Seeker Mine; mines: the 5-target change on a moving pack in brackets; flag = over +25%):

| Class | Level | Default, 1 target / 5 targets | One target | Groups | Mines (moving pack, 5 targets) |
|---|---:|---:|---:|---:|---:|
| Warrior | 100 | 138 / 504 | none | none | - |
| Warrior | 500 | 499 / 1766 | +9% / -16% | -10% / +9% | - |
| Warrior | 1000 | 715 / 2497 | +8% / -17% | -12% / +8% | - |
| Juggernaut | 100 | 138 / 504 | none | none | - |
| Juggernaut | 500 | 478 / 1817 | +16% / -18% | -5% / +7% | - |
| Juggernaut | 1000 | 749 / 2604 | +8% / -17% | -12% / +8% | - |
| Berserker | 100 | 144 / 528 | none | none | - |
| Berserker | 500 | 461 / 2155 | +28% / -26% flag | none | - |
| Berserker | 1000 | 658 / 2866 | +26% / -22% flag | -5% / +6% | - |
| Ranger | 100 | 117 / 369 | none | none | +16% / +35% (+22%) flag |
| Ranger | 500 | 967 / 1910 | +6% / -25% | none | +1% / +4% (-4%) |
| Ranger | 1000 | 1672 / 3216 | none | none | +1% / +4% (-2%) |
| Deadeye | 100 | 100 / 327 | none | none | +18% / +39% (+25%) flag |
| Deadeye | 500 | 1539 / 2291 | none | none | -9% / -8% (-15%) |
| Deadeye | 1000 | 2290 / 3536 | +8% / -26% | none | +1% / -3% (-9%) |
| Beastmaster | 100 | 127 / 415 | none | none | +18% / +39% (+25%) flag |
| Beastmaster | 500 | 464 / 1590 | +6% / -14% | none | -0% / +8% (+1%) |
| Beastmaster | 1000 | 720 / 2541 | +7% / -12% | none | -1% / +7% (+0%) |
| Mystic | 100 | 353 / 830 | none | -46% / +8% | - |
| Mystic | 500 | 653 / 2542 | +27% / -40% flag | none | - |
| Mystic | 1000 | 830 / 3179 | +21% / -26% | none | - |
| Elementalist | 100 | 114 / 516 | +8% / -12% | none | - |
| Elementalist | 500 | 695 / 3476 | none | none | - |
| Elementalist | 1000 | 815 / 4076 | none | none | - |
| Illusionist | 100 | 191 / 420 | none | none | - |
| Illusionist | 500 | 671 / 2235 | none | -11% / +7% | - |
| Illusionist | 1000 | 864 / 2935 | none | -7% / +9% | - |
| Thief | 100 | 190 / 422 | none | none | -4% / +24% (+14%) |
| Thief | 500 | 511 / 1343 | +22% / -26% | none | +7% / -5% (-17%) |
| Thief | 1000 | 681 / 1792 | +23% / -26% | none | +7% / -5% (-17%) |
| Ninja | 100 | 210 / 354 | none | none | -7% / +40% (+22%) flag |
| Ninja | 500 | 599 / 2391 | +14% / -19% | none | -4% / +2% (-4%) |
| Ninja | 1000 | 811 / 3249 | +15% / -28% | none | -4% / +3% (-4%) |
| Samurai | 100 | 192 / 348 | none | none | -8% / +5% (-18%) |
| Samurai | 500 | 551 / 1650 | +38% / -33% flag | -12% / +8% | +11% / -13% (-24%) |
| Samurai | 1000 | 714 / 2329 | +38% / -50% flag | none | +16% / -15% (-26%) |
| Necromancer | 100 | 130 / 473 | +25% / -29% | none | - |
| Necromancer | 500 | 431 / 1278 | none | -27% / +9% | - |
| Necromancer | 1000 | 680 / 2142 | +6% / -19% | none | - |
| Lich | 100 | 226 / 353 | none | none | - |
| Lich | 500 | 678 / 1668 | none | none | - |
| Lich | 1000 | 1128 / 2665 | none | none | - |
| Bone Lord | 100 | 101 / 171 | none | none | - |
| Bone Lord | 500 | 448 / 1612 | +7% / -20% | none | - |
| Bone Lord | 1000 | 787 / 2865 | none | none | - |
| Monk | 100 | 199 / 729 | +6% / -50% | none | - |
| Monk | 500 | 483 / 1748 | none | none | - |
| Monk | 1000 | 673 / 2475 | none | none | - |
| Shadowfist | 100 | 134 / 495 | +14% / -57% | none | - |
| Shadowfist | 500 | 450 / 1210 | none | -32% / +15% | - |
| Shadowfist | 1000 | 647 / 1748 | none | -17% / +16% | - |
| Iron Sage | 100 | 199 / 729 | +6% / -50% | none | - |
| Iron Sage | 500 | 473 / 2127 | +6% / -8% | -10% / +5% | - |
| Iron Sage | 1000 | 660 / 3026 | +6% / -57% | -9% / +5% | - |
| Templar | 100 | 173 / 784 | none | none | - |
| Templar | 500 | 477 / 2008 | none | none | - |
| Templar | 1000 | 667 / 2837 | +7% / -20% | none | - |
| Inquisitor | 100 | 207 / 417 | none | none | - |
| Inquisitor | 500 | 489 / 1801 | +11% / -30% | none | - |
| Inquisitor | 1000 | 695 / 2570 | +10% / -30% | none | - |
| Sentinel | 100 | 173 / 484 | none | none | - |
| Sentinel | 500 | 417 / 1966 | +20% / -45% | none | - |
| Sentinel | 1000 | 611 / 2838 | +18% / -39% | none | - |

| Class | One target | Groups | Mines |
|---|---|---|---|
| Warrior | 4 of 18 levels, from 220 | 6 of 18 levels, from 260 | - |
| Juggernaut | 5 of 18 levels, from 220 | 6 of 18 levels, from 260 | - |
| Berserker | 5 of 18 levels, from 340 | 4 of 18 levels, from 190 | - |
| Ranger | 2 of 15 levels, from 500 | none | 10 of 15 levels, from 60 |
| Deadeye | 2 of 16 levels, from 200 | 1 of 16 levels, from 240 | 11 of 16 levels, from 60 |
| Beastmaster | 4 of 18 levels, from 400 | none | 13 of 18 levels, from 60 |
| Mystic | 6 of 16 levels, from 150 | 3 of 16 levels, from 100 | - |
| Elementalist | 4 of 17 levels, from 50 | none | - |
| Illusionist | 1 of 18 levels, from 250 | 8 of 18 levels, from 210 | - |
| Thief | 6 of 16 levels, from 200 | none | 12 of 16 levels, from 60 |
| Ninja | 8 of 15 levels, from 150 | 2 of 15 levels, from 270 | 11 of 15 levels, from 60 |
| Samurai | 8 of 15 levels, from 130 | 5 of 15 levels, from 200 | 11 of 15 levels, from 60 |
| Necromancer | 6 of 18 levels, from 90 | 5 of 18 levels, from 135 | - |
| Lich | none | none | - |
| Bone Lord | 6 of 19 levels, from 150 | 1 of 19 levels, from 250 | - |
| Monk | 5 of 18 levels, from 90 | 2 of 18 levels, from 250 | - |
| Shadowfist | 6 of 17 levels, from 100 | 4 of 17 levels, from 150 | - |
| Iron Sage | 9 of 17 levels, from 90 | 3 of 17 levels, from 500 | - |
| Templar | 6 of 17 levels, from 80 | 3 of 17 levels, from 160 | - |
| Inquisitor | 7 of 17 levels, from 120 | none | - |
| Sentinel | 7 of 18 levels, from 150 | 2 of 18 levels, from 250 | - |

The second table is where each class has a variant: levels with an entry out of the level breakpoints of the class (the levels where a preset
can change), and the first of them. In all, 107 single, 55 pack and 68 mines entries.

**Findings** (nothing was changed for them, owner rule):
- **A set better than the default on both counts.** At 16 level breakpoints a set with Seeker Mine beats the default on both counts by
  3% or more: Ranger 60 and 100, Deadeye 60, 100, 160, 200, 240, Beastmaster 60, 100, 110, 140, 160, 220, 240, 300, 320 (the Ranger
  at 60: +16.3% / +53.8%, over the cap, the variant takes the best set under it). The default holds no mine because
  `rotation_model.csv` flags the snares `utility` (a second pass decision of 2026-10-14), and the Deadeye's trade of Skewering Line
  for the mine (O455) left it four spells at level 100. By the owner rule the default is wrong there; it is not changed here. The
  mines variant is listed at those levels with its real numbers, so the price column shows none: its price is the late burst and the
  moving pack. Decide whether the default should hold the mine.
- **Defaults with a gap over 2 s** (the rule of 2 s was a preference until O1123, now no default has one): Ranger 280, 300 (5.00 s), Deadeye 280 to 600
  (5.00 s), Elementalist 300 (3.00), 500 and 600 (5.00), Illusionist 110 (3.00), Thief 230 and 300 (3.00), Bone Lord 270 to 1000 (5.00),
  Sentinel 230 (3.00). `rotation_sim.py --variants` prints them. A variant never has a gap over 2 s, so at these levels a variant can
  beat the default with a shorter gap (the Deadeye mines at level 500 is -9% / -8% against a default with a 5 s gap, for example).
- 23 variant entries are over +25% in their specialty (flag): Berserker single 500 and 1000, the mines of the Ranger line and Ninja and
  Samurai at levels 60 to 160, Mystic single 200 to 600, Samurai single 230 to 1000, Shadowfist single 250 and 300. None is over +40%
  (the Ninja mines at level 100 is +39.8%, the Samurai single +38%); `--check` fails on any.
- The Samurai mines variant at level 100 is the two-spell set Seeker Mine > Shuriken Toss: the four-spell set with Blade Flurry is
  +44.5% on 5 targets, over the cap.

## Spell modifier masteries (O451, owner 2026-11-10; computed, not measured)

Twenty mastery effects, each a free support effect for one spell of its class line (`chaos_spell_masteries_config.lua`; the player
view is docs/BUILDS.md "Spell modifier masteries (O451)", the rules server/README.md "Passive tree: spell modifier masteries (O451)").
Nothing here ran on a server. No tool measures supports (`rotation_sim.py` and `class_dps_model.py` do not read a rune), so
`server/tools/spell_mastery_model.py` computes the gain from the support's own numbers on the rotation simulator.

- **Free effect.** The Common rune of the support, the percent field cut to 75% (rounded down): Fork 1 enemy for 26%, Breadth 26%,
  Shatter 15%, Hex 2%, Echo 11% chance for 50%, Quickening 4%, the brands 15%. No support has a price, so the effect is reduced, and
  the tooltip says so.
- **O473 (2026-11-10): the brands are pool entries.** The four brand choices (Hallowed Ground, Storm Rupture, Grave Wail, Bell of
  Dawn) are no free support any more: while their spell is cast they add +3 raw to the one additive damage pool
  (`damage_pool_config.lua` `masteries`, at most 12; config `damage`). The model counts the effect as the brand did, the spell's
  damage +3% (the pool's soft cap only lowers it), so their rows below read +3% / +3% per spell and +0.4 to +1.1% of the class damage,
  down from +15% / +15% and +1.9 to +5.4%. `spell_mastery_model.py` CAP (15% of the class damage per choice) now counts raw pool
  percent for these rows; nothing was re-baselined, the rows fall far under it.
- **Spell gain** (one cast, a pack of 5 as in `rotation_model.csv`): a brand +15% on both counts, Echo +5.5%, Fork one more enemy for
  26% of the hit (a single target spell: +26% on the pack), Shatter 4 neighbours for 15% (+60% on the pack), Breadth the enemies the
  spell missed (+17% for a spell that hits 3 of 5), Hex and Quickening are not a change of one cast. Fork, Shatter and Breadth give
  nothing on one target.
- **Rotation gain.** Every legal set of at most 5 spells of the class's pool (`rotation_sim.variant_level`: a cast at least every 2 s,
  the mana runway) that holds the spell, with and without the effect. What the effect adds in the set, as a share of the damage of the
  default set. A set built round the spell is allowed, so the number is the best case of the choice on its own. The class gain is that
  times 1 minus the auto attack's share of the measured damage (`class_dps_measured.csv`, 1 and 5 targets). Hex adds +value% on the
  monsters the spell hit for 4 s, so it is the uptime (4 s over the seconds between two casts) times the share of the pack hit, on
  all damage.
- **Limit.** At most +15% of the class damage per choice on 1 and 5 targets; `spell_mastery_model.py --check` and
  `spell_mastery_model_test.py` stop on more. The owner cap is +40% in a specialty, and the keystones sit under it too.
- **Result** (worst of the three classes of the line, by level; the spell must be learnt: a choice is dead before the spell's level):

| Choice | Class gain at level 100 (1T / 5T) | Level 500 | Level 1000 | Default set holds the spell |
|---|---|---|---|---|
| Gore Fork | spell not yet cast | +0.0% / +1.6% | +0.0% / +1.8% | 3 of 6 |
| Echoing Slam | spell not yet cast | +1.2% / +1.8% | +1.2% / +1.8% | 6 of 6 |
| Wide Cry | spell not yet cast | +0.0% / +3.0% | +0.0% / +2.9% | 1 of 6 |
| Splintering Spear | spell not yet cast | +0.0% / +4.7% | +0.0% / +4.1% | 2 of 6 |
| Hallowed Ground | +0.5% / +1.1% | +0.4% / +0.8% | +0.4% / +0.9% | 9 of 9 |
| Hunter's Mark | +1.3% / +0.3% | +1.3% / +0.3% | +1.3% / +0.3% | 3 of 9 |
| Crimson Fork | spell not yet cast | +0.0% / +2.2% | +0.0% / +2.4% | 2 of 6 |
| Storm Rupture | spell not yet cast | +0.4% / +0.6% | +0.4% / +0.6% | 3 of 6 |
| Twin Toss | +0.0% / +11.2% | +0.0% / +7.2% | +0.0% / +7.0% | 9 of 9 |
| Wide Smoke | spell not yet cast | +0.0% / +3.2% | +0.0% / +3.0% | 2 of 6 |
| Echoing Flurry | +0.7% / +2.4% | +0.7% / +1.5% | +0.8% / +1.5% | 9 of 9 |
| Cursed Marrow | +1.0% / +0.2% | +1.0% / +0.2% | +1.0% / +0.2% | 2 of 9 |
| Grave Wail | spell not yet cast | +0.5% / +0.9% | +0.5% / +0.9% | 3 of 6 |
| Splintered Rot | spell not yet cast | +0.0% / +5.2% | +0.0% / +5.3% | 3 of 6 |
| Wide Mist | spell not yet cast | +0.0% / +4.1% | +0.0% / +3.9% | 6 of 6 |
| Splitting Palm | +0.0% / +5.5% | +0.0% / +4.6% | +0.0% / +4.3% | 5 of 9 |
| Quick Heel | +0.0% / +0.0% | +1.6% / +1.8% | +1.6% / +1.8% | 3 of 9 |
| Echoing Ground | +1.0% / +2.9% | +1.1% / +1.9% | +1.2% / +2.0% | 9 of 9 |
| Marked Cut | +1.0% / +0.2% | +1.0% / +0.2% | +1.0% / +0.2% | 3 of 9 |
| Bell of Dawn | spell not yet cast | +0.5% / +0.7% | +0.5% / +0.7% | 4 of 6 |

- **Reading.** The largest gain is Twin Toss on 5 targets at level 100 (+11.2%, a Thief with few spells, Shuriken Toss cast every
  2 s). From level 500 no choice is over +7.2%. Hex is about +1% on one target (4 s over a 7 to 10 s cooldown, 2%). Quickening
  moves a cast only when the cut crosses a group tick of 2 s, so 4% gains little (Quick Heel +1.6%, through the chi cooldowns).
  Breadth on Razor Rain and Palm Shockwave was dropped: both hit the whole pack of 5, nothing is left to reach (Smoke Bomb and
  Mistborne Strike hit 3 of 5). Spells open at their level: Dawnpiercer 12, Shuriken Toss 8, Sundering Palm 14, Consecration 14,
  Blade Flurry 20, Whirling Heel 50, Marrow Bolt 70, Hallowed Cut 80, Blessed Earth 100, Gravewail 110, Gorehook 130, Blightbrand
  135, Sunspear 160, Bell of Reckoning 160, Mistborne Strike 190, Crimson Covenant 200, Smoke Bomb 200, Colossus Fall 260, Bastion
  Cry 340, Prismatic Rupture 500.
- **Not modelled.** Resistances (a brand's element against a monster that resists it), crits, kills (nothing here depends on one),
  the mana a faster Quickening costs, the other spells that a set leaves out.

## Ceilings on critical hits, damage runes and penetration (O471, owner 2026-11-10; computed, not measured)

What this package moves in the numbers quoted on this page: a character counts at most 45 points of critical chance and 150%
extra critical damage (every source), at most 20 points of physical and of elemental penetration (the Sunder rune included in
the elemental), and a Mythic brand, Echo, Hex or Keen Edge rune counts at its Legendary value (brand 50, Echo 30, Hex 6, Keen
Edge 6). The measured class table `class_dps_measured.csv` and the models that read it (class DPS, weapon families, survival,
PvP, card sets) are unchanged: `rotation_sim.py` and `class_dps_model.py` read neither a rune nor a critical or penetration total.
`spell_mastery_model.py` reads a Common rune at the mastery tier, below the ceiling, so it does not move either. The only quoted number that depends on the item level curve is the
hunting-level to item-level pairs of the energy shield text above (item level 150 with a boss and a rift bonus at level 1000):
with the flatter curve a boss of level 1000 is item level 127, plus a rift 15, plus an Omen 15: 150 after the cap, so the
statement holds. The critical reach (`luajit tools/crit_reach.lua`): three slots, a dedicated build 71 -> 45 (the cap), the
damage ceiling 300 -> 150. server/README.md "Critical, rune and penetration ceilings, gear growth (O471)".

## Spell scaling (O468, owner 2026-11-10; computed, not measured)

Server side: `server/README.md` "Spell scaling (O468)". What this file adds is the shape of the formulas and the note on the
measured tables.

**The formula families (what a spell reads).** Level term `level / 5` in nearly every spell (a heal uses `level x 0.16..0.3`, the
Monk's fist attack also grows with level). Then:

| Family | Reads | Magic level share (O468) |
|---|---|---|
| `onGetFormulaValues(player, level, magicLevel)` and `ChaosSpell.mlValues` (Mystic, Elementalist, Illusionist lines) | level, magic level | none, it is the skill |
| `AttackKit` magic and necro schools (`ChaosNecro.values`) | level, magic level | none |
| `AttackKit` templar school, Templar line, Ranger holy spells | level, skill x attack, magic level | none, read already (1-9% of the spell) |
| `AttackKit` melee, distance, monk schools, the `spell` school with a weapon power | level, skill x attack | `(1 + ML / 300) / (1 + refML / 300)` |
| `AttackKit` blade and shuriken schools, `ChaosSpell.weaponStrike` (Thief line) | level, skill x attack | same, inside `weaponStrike` |
| SKILLVALUE callbacks (`ChaosSpell.weaponFormula`), `ChaosMonk` strikes (`MonkSpell.rawValues`) | level, skill x attack | same |
| Wolf mauls and the companion bite (`classes.lua`), snares and mines (at placement) | level, distance or blade power, owner | same |
| Heals: `ChaosHealing.values` and the caster heals | level, magic level | none |
| Monk and Iron Sage heals (Kindled Breath, Mantra of Stone) | level, fist skill | same |

The share is `spell_scaling_config.lua` `mlShare`: per 300, normalised by the typical weapon class magic level (`rotation_sim.py`
ANCHORS `ml_other`: 0, 10, 25, 32, 40 at levels 1, 100, 300, 600, 1000). It multiplies the whole base damage, the level term
included. Lay on Hands and the Iron Sage's Kindled Breath got a level term (their value at level 500 for a typical character
is within 1%); Kindling Spark and Bewitching Hex read level and magic level through `tools/patch_stock_spell_inputs.py`.

**The measured tables predate the change.** `class_dps_measured.csv`, `rotation_model.csv` and every balance model were taken
with the typical character of the anchors. The share is normalised to that character, so the numbers stay valid by design: a
typical character deals what it dealt before (Rift Cleaver 644 / 1286 / 1733, Sunspear 628 / 1414 / 1961, Anvil Fall 503 / 983 /
1329, Iaijutsu 1010 / 1940 / 2565, Shuriken Toss 412 / 691 / 911, Ashen Fist 237 / 477 / 692, Feral Command 90 / 197 / 305, Snare
Trap 299 / 650 / 944 at levels 100 / 500 / 1000, the same with the share off). A real character differs from typical by its
own magic level: each point is about 0.33% of a weapon spell. The models do not read the real magic level of a weapon class.

**Damage over time.** The four condition spells (Blightswarm, Witchfire Bolt, Falling Pyre, Shattered Psyche) tick as spell pulses
now. Their rows of `rotation_model.csv` added the old tick sums (8, 4, 4 and 5 ticks of the condition formula); the scripts dealt
8, 4, 5 and 5, one per 2 to 3 s. The class spell factor was divided out of each tick before the event puts it back, so the rows
held for a typical character without supports. **O474 (2026-11-10) replaced this:** see "Damage over time (O474)" below.

**Beastmaster bites.** The bite is dealt as the owner (ORIGIN_SPELL inside the spell factor guard) and takes `classDamage` and the
monster defence layer; `companion.autoByLevel` was re-fitted to keep the plain build's bite, and `tools/companion_model.py` multiplies
the bite by the same event factors (`event_factor`), so its plain numbers are the old ones and its tree and full numbers include
what the tree now gives the bite (server README "Spell scaling (O468)").

## Damage over time (O474)

Computed, not measured: the formulas of `rotation_model.csv` (the typical character of `rotation_sim.py`, the class spell factor in, the median
of the classes that have the spell) before and after, and the share of the dot that lands before its host dies (kill times of the
typical character, `SP/dmgcurve/killtime.tsv`, a model that predates the health curve of O470). Rules and numbers: server/README.md
"Damage over time (O474)", `data/scripts/chaos/dot_config.lua`.

Rows of `rotation_model.csv` that moved: Witchfire Bolt, Falling Pyre and Shattered Psyche are `hit x 1.3` (the hit and a dot of 0.30 x the
hit; they were the hit plus 4 or 5 old ticks), Soul Rot `x 1.725` (was 1.15), Blightbrand `x 1.25`, Martyr's Pyre `x 1.1`. Blightswarm, the
other kit dots and Withering Curse keep their row (their totals did not change; the timing is not in the model).

The dot of every dot spell, before / after, the median of the classes that have it (typical character):

| dot | level | own hit | dot before | dot after | dot / hit before | dot / hit after |
|---|---:|---:|---:|---:|---:|---:|
| Witchfire Bolt | 100 | 289 | 41 | 86 | 0.14 | 0.30 |
| Witchfire Bolt | 300 | 500 | 62 | 150 | 0.12 | 0.30 |
| Witchfire Bolt | 500 | 582 | 67 | 174 | 0.12 | 0.30 |
| Witchfire Bolt | 700 | 662 | 72 | 198 | 0.11 | 0.30 |
| Witchfire Bolt | 1000 | 765 | 78 | 229 | 0.10 | 0.30 |
| Witchfire Bolt | 2000 | 960 | 78 | 288 | 0.08 | 0.30 |
| Falling Pyre | 300 | 1178 | 86 | 353 | 0.07 | 0.30 |
| Falling Pyre | 500 | 1306 | 93 | 391 | 0.07 | 0.30 |
| Falling Pyre | 700 | 1433 | 100 | 429 | 0.07 | 0.30 |
| Falling Pyre | 1000 | 1587 | 107 | 476 | 0.07 | 0.30 |
| Falling Pyre | 2000 | 1782 | 107 | 534 | 0.06 | 0.30 |
| Shattered Psyche | 300 | 1124 | 150 | 337 | 0.13 | 0.30 |
| Shattered Psyche | 500 | 1303 | 168 | 391 | 0.13 | 0.30 |
| Shattered Psyche | 700 | 1459 | 183 | 437 | 0.13 | 0.30 |
| Shattered Psyche | 1000 | 1641 | 198 | 492 | 0.12 | 0.30 |
| Shattered Psyche | 2000 | 1883 | 198 | 565 | 0.11 | 0.30 |
| Blightswarm | 100 | 244 | 145 | 145 | 0.60 | 0.60 |
| Blightswarm | 300 | 436 | 237 | 237 | 0.54 | 0.54 |
| Blightswarm | 500 | 516 | 261 | 261 | 0.51 | 0.51 |
| Blightswarm | 700 | 584 | 279 | 279 | 0.48 | 0.48 |
| Blightswarm | 1000 | 675 | 300 | 300 | 0.45 | 0.45 |
| Blightswarm | 2000 | 873 | 300 | 300 | 0.34 | 0.34 |
| Gorehook | 300 | - | 1153 | 1153 | - | - |
| Gorehook | 500 | - | 1464 | 1464 | - | - |
| Gorehook | 700 | - | 1872 | 1872 | - | - |
| Gorehook | 1000 | - | 2347 | 2347 | - | - |
| Gorehook | 2000 | - | 3397 | 3397 | - | - |
| Dreamrot | 300 | - | 2088 | 2088 | - | - |
| Dreamrot | 500 | - | 2567 | 2567 | - | - |
| Dreamrot | 700 | - | 3027 | 3027 | - | - |
| Dreamrot | 1000 | - | 3541 | 3541 | - | - |
| Dreamrot | 2000 | - | 4429 | 4429 | - | - |
| Venom Spiral | 300 | - | 807 | 807 | - | - |
| Venom Spiral | 500 | - | 1220 | 1220 | - | - |
| Venom Spiral | 700 | - | 1510 | 1510 | - | - |
| Venom Spiral | 1000 | - | 1890 | 1890 | - | - |
| Venom Spiral | 2000 | - | 2930 | 2930 | - | - |
| Crimson Covenant | 300 | - | 1207 | 1207 | - | - |
| Crimson Covenant | 500 | - | 1539 | 1539 | - | - |
| Crimson Covenant | 700 | - | 1866 | 1866 | - | - |
| Crimson Covenant | 1000 | - | 2255 | 2255 | - | - |
| Crimson Covenant | 2000 | - | 3143 | 3143 | - | - |
| Martyr's Pyre | 300 | - | 829 | 912 | - | - |
| Martyr's Pyre | 500 | - | 1089 | 1198 | - | - |
| Martyr's Pyre | 700 | - | 1332 | 1465 | - | - |
| Martyr's Pyre | 1000 | - | 1670 | 1837 | - | - |
| Martyr's Pyre | 2000 | - | 2285 | 2514 | - | - |
| Blightbrand | 300 | - | 995 | 1244 | - | - |
| Blightbrand | 500 | - | 1388 | 1736 | - | - |
| Blightbrand | 700 | - | 1736 | 2170 | - | - |
| Blightbrand | 1000 | - | 2278 | 2847 | - | - |
| Blightbrand | 2000 | - | 3082 | 3852 | - | - |
| Withering Curse | 100 | - | 345 | 345 | - | - |
| Withering Curse | 300 | - | 497 | 497 | - | - |
| Withering Curse | 500 | - | 820 | 820 | - | - |
| Withering Curse | 700 | - | 1142 | 1142 | - | - |
| Withering Curse | 1000 | - | 1671 | 1671 | - | - |
| Withering Curse | 2000 | - | 3011 | 3011 | - | - |
| Soul Rot | 100 | - | 684 | 1026 | - | - |
| Soul Rot | 300 | - | 1095 | 1642 | - | - |
| Soul Rot | 500 | - | 1527 | 2290 | - | - |
| Soul Rot | 700 | - | 1952 | 2928 | - | - |
| Soul Rot | 1000 | - | 2586 | 3880 | - | - |
| Soul Rot | 2000 | - | 3801 | 5701 | - | - |

Share of the dot that lands before the host dies (typical character; hunt monster = one monster, pack = best case with the jump, rare, dungeon
boss, rift guardian), before -> after:

| dot | level | hunt monster | pack | rare | dungeon boss | rift guardian |
|---|---:|---|---|---|---|---|
| Witchfire Bolt | 100 | 0% -> 33% | 0% -> 100% | 25% -> 100% | 100% -> 100% | 100% -> 100% |
| Witchfire Bolt | 500 | 0% -> 50% | 0% -> 100% | 50% -> 100% | 100% -> 100% | 100% -> 100% |
| Witchfire Bolt | 1000 | 0% -> 83% | 0% -> 100% | 75% -> 100% | 100% -> 100% | 100% -> 100% |
| Falling Pyre | 100 | 0% -> 0% | 0% -> 33% | 0% -> 100% | 100% -> 100% | 100% -> 100% |
| Falling Pyre | 500 | 0% -> 0% | 0% -> 33% | 20% -> 100% | 100% -> 100% | 100% -> 100% |
| Falling Pyre | 1000 | 0% -> 17% | 0% -> 100% | 40% -> 100% | 100% -> 100% | 80% -> 100% |
| Shattered Psyche | 100 | 0% -> 33% | 0% -> 100% | 20% -> 100% | 100% -> 100% | 100% -> 100% |
| Shattered Psyche | 500 | 0% -> 50% | 0% -> 100% | 60% -> 100% | 100% -> 100% | 100% -> 100% |
| Shattered Psyche | 1000 | 0% -> 83% | 0% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Blightswarm | 100 | 0% -> 33% | 0% -> 100% | 12% -> 100% | 100% -> 100% | 100% -> 100% |
| Blightswarm | 500 | 0% -> 50% | 0% -> 100% | 38% -> 100% | 100% -> 100% | 100% -> 100% |
| Blightswarm | 1000 | 0% -> 83% | 6% -> 100% | 62% -> 100% | 100% -> 100% | 88% -> 100% |
| Gorehook | 100 | 20% -> 40% | 20% -> 100% | 80% -> 100% | 100% -> 100% | 100% -> 100% |
| Gorehook | 500 | 40% -> 60% | 40% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Gorehook | 1000 | 40% -> 100% | 40% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Dreamrot | 100 | 17% -> 33% | 17% -> 83% | 67% -> 100% | 100% -> 100% | 100% -> 100% |
| Dreamrot | 500 | 33% -> 50% | 33% -> 83% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Dreamrot | 1000 | 33% -> 83% | 33% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Venom Spiral | 100 | 20% -> 40% | 20% -> 100% | 80% -> 100% | 100% -> 100% | 100% -> 100% |
| Venom Spiral | 500 | 40% -> 60% | 40% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Venom Spiral | 1000 | 40% -> 100% | 40% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Crimson Covenant | 100 | 17% -> 33% | 17% -> 83% | 67% -> 100% | 100% -> 100% | 100% -> 100% |
| Crimson Covenant | 500 | 33% -> 50% | 33% -> 83% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Crimson Covenant | 1000 | 33% -> 83% | 33% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Martyr's Pyre | 100 | 20% -> 40% | 20% -> 100% | 80% -> 100% | 100% -> 100% | 100% -> 100% |
| Martyr's Pyre | 500 | 40% -> 60% | 40% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Martyr's Pyre | 1000 | 40% -> 100% | 40% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Blightbrand | 100 | 0% -> 33% | 0% -> 83% | 50% -> 100% | 100% -> 100% | 100% -> 100% |
| Blightbrand | 500 | 17% -> 50% | 17% -> 83% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Blightbrand | 1000 | 17% -> 83% | 17% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Withering Curse | 100 | 0% -> 30% | 0% -> 80% | 30% -> 100% | 100% -> 100% | 100% -> 100% |
| Withering Curse | 500 | 10% -> 50% | 10% -> 80% | 60% -> 100% | 100% -> 100% | 100% -> 100% |
| Withering Curse | 1000 | 10% -> 70% | 10% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Soul Rot | 100 | 0% -> 33% | 17% -> 83% | 50% -> 100% | 100% -> 100% | 100% -> 100% |
| Soul Rot | 500 | 17% -> 50% | 17% -> 83% | 100% -> 100% | 100% -> 100% | 100% -> 100% |
| Soul Rot | 1000 | 17% -> 83% | 50% -> 100% | 100% -> 100% | 100% -> 100% | 100% -> 100% |

**Cooldown ladder.** The ladder ranks every attack spell of a class by the damage of one cast (level 300). The rise of six spells would
have moved seven cooldowns (Witchfire Bolt 7 -> 9 s, Falling Pyre 10 -> 11, Soul Rot 11 -> 13, Blightbrand 12 -> 13, Briar Prison 8 ->
7, Tempest Fan 9 -> 8, Crypt Collapse 13 -> 12) and a longer wait would take back what the change is for. `rotation_sim.py`
`LADDER_HOLD` ranks those six by their damage of before (dated O474, 2026-11-10); no cooldown changed. Remove an entry to let the ladder
move that spell (then change `spells_chaos.xml`, `docs/CLASSES.md` "Cooldown ladder" and regenerate `spelldata.lua`).

The model (`class_dps_model.py`, `rotation_sim.py`) always counted a dot in full, so it never saw the loss on a hunt monster. After this change
what the model counts lands in a pack (33 to 100%, 100% from level 500 for most dots), on a rare, a boss and a guardian (100%), and 33 to 100% on one hunt
monster. Falling Pyre stays at 0% on a hunt monster below level 1000: its meteor lands at 1.2 s, it is a spell for rares, bosses and packs.

## Weapon growth (O472, owner 2026-11-10; computed, not measured)

The weapon values grow with the level (server README "Weapon growth (O472)"): W(level) 1.00 up to 100, 1.14 at 200, 1.26 at 300, 1.42
at 500, 1.55 at 700, 1.85 at 850, 2.20 at 1000, 2.35 at 1500, 2.60 at 2000; an attack grows by a = 1 + (W - 1) / 0.85 (x1.49 at 500,
x2.41 at 1000). A caster takes W as a factor on its spells with a wand or rod of its level band (1 + (W - 1) x min(1.2, wand / mean wand
of the level), 1 without a wand). The tables of this file are measured with the attack and the wand of before and are not rewritten:
they are the "before" of the numbers below until the model round re-fits them.

Typical character of `rotation_sim.py` ANCHORS on the probe engine (`tests/fixtures/spell_probe_engine.lua`), weapon attack x a, caster with a wand of the band:

| Spell | Level 500 | Level 1000 |
|---|---|---|
| Rift Cleaver (Warrior) | 1286 -> 1858 (x1.44) | 1733 -> 3856 (x2.23) |
| Sunspear (Ranger) | 1414 -> 2048 (x1.45) | 1960 -> 4403 (x2.25) |
| Hallowed Cut (Templar) | 1373 -> 1977 (x1.44) | 1846 -> 4093 (x2.22) |
| Gorehook (Warrior, scripted, level heavy) | 1462 -> 1910 (x1.31) | 2235 -> 3892 (x1.74) |
| Gutting Slash (Thief) | 725 -> 1020 (x1.41) | 1004 -> 2098 (x2.09) |
| Phantom Needles (Illusionist) | 1972 -> 2801 (x1.42) | 2506 -> 5514 (x2.20) |
| Marrow Bolt (Necromancer) | 1001 -> 1421 (x1.42) | 1306 -> 2873 (x2.20) |
| Rime Bloom (Mystic) | 610 -> 866 (x1.42) | 836 -> 1840 (x2.20) |
| Auto attack, melee max hit | 721 -> 1028 (x1.43) | 1003 -> 2138 (x2.13) |
| Auto attack, distance max hit | 810 -> 1160 (x1.43) | 1152 -> 2495 (x2.17) |
| Monk bare fist max hit | 659 -> 935 (x1.42) | 942 -> 1989 (x2.11) |

A weapon spell grows a little more than W (its level term is small and its weapon term carries a), a level heavy one less. The auto attack
lift of `weapon_power_config.lua` was regenerated with the reference rotation times W: distance 1.63 and wand 1.95 at level 1000 (was
1.49 and 2.14).

## Final re-fit of the balance round (O475, 2026-11-10; computed, not measured)

The measured table (`class_dps_measured.csv`, 2026-11-06) is the character BEFORE the round. `class_dps_model.py` moves it by four steps computed from the real files
(`--steps` prints them, `--round-before` the model before, `--spread` the pool part of the spread); the full tables and the limits that moved are in server/README.md
"Final re-fit of the balance round (O475)". The numbers below replace the ones of "Class DPS balance (O430)" for the model after the round.

The median class, 1 target / 5 targets, before -> after the round: 100: 607 / 1,008 -> 491 / 819; 500: 3,084 / 7,761 -> 3,138 / 7,547; 1000: 6,017 / 13,731 -> 8,882 / 20,212;
2000: 11,612 / 26,501 -> 17,824 / 41,750. The steps at level 1000 for a weapon class: weapon x2.0 (the attack grows by a(level), the spells by about x1.99 on the model's
formulas, the auto attack more), dots x1.00, gear x1.05, pool x0.67. A caster: weapon x2.20 (W), dots x1.00 to x1.04 (the Mystic 1.04), gear x1.02, pool x0.67.

Bands (+-25%, +-30% at 100) after the round and the O475 extra target factors (`spell_factor_config.lua` `extra`: Ranger 1000 1.6 -> 2.0, Deadeye 1000 2.5 -> 4.3, Mystic 500 0.5 -> 0.42):
1 target: the highest are the Ninja and Samurai +19% at 100, the Thief and Necromancer +14% at 500, the Monk and Necromancer +16% at 1000; the lowest the Shadowfist and Iron Sage -20% at 100,
the Beastmaster -17% at 500, the Inquisitor -14% at 1000. 5 targets: the highest the Iron Sage +22% at 100, the Illusionist +23% at 500, the Mystic +21% at 1000; the lowest the Samurai -22% at 100,
the Deadeye -20% at 500 and 1000 (the Ranger -20% at 1000). Without the extra factors three numbers were out: Ranger 1000 5 targets -30%, Deadeye 1000 5 targets -38%, Mystic 500 5 targets +33%.

The pool step is the least certain: the typical profile of `tools/damage_pool_table.lua` (one 30% unique power, a 12% gem, charms 3%, a tree supply of 25 raw at 100 to 170 at 2000) gives x0.81 at
100, x0.71 at 500, x0.67 at 1000 and the same for every class. A character with no extras (the measured test character) would not feel it. Measured builds should replace the profile.

Bosses for the typical character (`boss_length_model.py`): the damage on one boss is the median class x 0.60 (a boss lets half of the physical half and 70% of the elemental half through):
295 at 100, 994 at 300, 1,883 at 500, 3,993 at 850, 5,329 at 1000, 10,694 at 2000. A dungeon boss takes 150 s, a rift guardian 53-59 s, the Omen guardian 318 s at level 1000.

### Juggernaut live probe and the weapon element (O679, 2026-11-20; measured, not a model number)

`class_dps_model.py` and `class_dps_measured.csv` are not changed: both read the model's typical attack (a whole tier), and the engine now reads it too. Live, on
the local test server: an idle Demon of 10,000,000 health next to a bot of level 813 (damage = health lost a second, resists physical 25%), the Azure Vigil blade
(attack 71, element 39), the damage tree of 201 nodes, no armour, median of the level 6,065. Before the fix a melee weapon spell read the physical attack only
(71 of the tier 111): Juggernaut 3,985 (0.66), Warrior 3,453 (0.57), Mystic 362 control 1,910. After (`spell_scaling_config.lua` `weaponElement` 1): 4,571 (0.75),
3,869 (0.64), 1,898. Spells of the Juggernaut 2,060 to 2,580 a second. Without the Demon's 25% the Juggernaut is 6,095 against the median 6,065 and the model's 6,653.
Cause and method: server/README.md "Weapon element in the spell attack (O679)".

## Build diversity (O873, owner 2026-12-05; computed, not measured)

Owner: "Quero que a nossa tenha muitas builds, uma diversidade legal." Every number below is the simulator's (`rotation_sim.py`):
the standing dummies, no tree, no gear, no auto attack. Nothing was run live.

- **Viability** (`rotation_sim.py --spells`, `--spells --check` in CI). At 100 / 500 / 1000 each attack spell deals, on its own
  cooldown, at least 0.60 of the class's best spell on 1 target or on 5 targets, or `spell_viability.csv` tags it utility with a
  reason. A class holds 6+ such spells at 500 and 1000. Viable attack spells at 1000, all classes: 128 before, 209 after (the
  table per class: server/README.md "Build diversity (O873)").
- **The lift**: `spell_factor_config.lua` `bySpell[spell id][vocation]`, a level curve of factors 1.00 to 2.71 on 60 spells. The
  class curves `byLevel` were refit so each class keeps its best-set score. `class_dps_measured.csv` is not re-measured: the class
  model computes the round steps with the factors of before (`spell_factor_before_o873.lua`, `rotation_sim.pinned_class_factors`),
  so every balance model keeps its numbers.
- **Named rotations**: `rotation_named.csv` (`rotation_sim.py --write`, run twice after a factor change) holds per class at
  100 / 500 / 1000 the default, single, pack, alt and alt2 sets with their damage per second on 1 and 5 targets, the `best` set and
  the `before` snapshot. `class_dps_model.py` moves the spell part of the class's model number by rotation / default and holds each
  named rotation inside the band on its count (an alt at most 40% under the median on its weaker count).
- **The default rows moved**: the lifted spells change some default sets, so `rotation_default_digest.txt` was written again
  (`--write-digest`). The variant rules hold as before (`--variants --check`).

## Two seconds between casts, and the Thief (O1123, owner 2026-12-24; computed, not measured)

Owner: "A ideia é não ficar mais de 2s sem usar uma magia na rotação, independente do lvl ou classe". Before, 13 of the 21 classes had
levels whose default set of the Auto rotation left 3 to 5 s without a cast, because the set with the gap dealt over 10% more on paper.

- **The rule.** `rotation_sim.py` always takes the best set with no gap over 2 s. `--check` fails ("GAP RULE") when a class at any level
  breakpoint has a longer one, with and without the quest spells. All 473 rows of class and level are at 2.0 s. The variants hold it too.
- **A spell the player has not learned.** The helper (`autorotation.lua` `A.closeGap`) swaps a spell in when the ones left would wait
  over 2 s. What stays open is a character without the one 2 s spell its class has at that level (64 of 1,343 cases tried).
- **Yardsticks.** The kits of before the new spells (`quest_gain`, `weapon_sim.py` `reference_dps`) keep the rule they were measured with
  (`reference_gap_rule`), so the quest spells, the bows and the bosses did not move.
- **Damage given back.** Where the rule took the most, factors in `spell_factor_config.lua` `bySpell`: Samurai from level 170, Thief and
  Bone Lord. Set scores against before: Thief +6% to +19% at levels 12 to 75, +11% at 450, about +2% elsewhere; Samurai 0.94 to 1.07; Bone
  Lord 0.95 to 1.02; Templar and Sentinel 0.95 at some levels; Lich 0.83 to 0.89 at 150-260, 800 and 1000; Ranger, Deadeye, Beastmaster and
  Elementalist 0.83 to 0.90 at some levels. The last five stay at or above the median, so nothing was added to them. Every balance model passes.
- **Thief poison.** `poisonBlades.classScale` for the Thief 1 -> **1.5**: a tick is 45% of the hit (was 30%). Ninja and Samurai did not move.
  Venom Dart poisons for 60% of its hit (was 20%).
- **Poison spread.** Contagion, Venom Spiral and four uniques reach **5** tiles (was 2), so ranged monsters behind their summons get it.
- **No jump.** Backstab Rush is a cut of 3 tiles to the target: it hits what stands on the way and the caster stays. Shadow Step (Ninja)
  and Wind Path Blade (Samurai) still move the caster.

## Even cooldowns (O1198, a player's request, owner 2026-12-27; computed, not measured)

An attack locks the other attacks for 2 s. A cooldown of 7, 9, 11 or 13 s ended in the middle of a lock, so the spell always waited one
more second. Those four are **8, 10, 12 and 14 s** now, on 121 attack spells: 117 of `spells_chaos.xml` and 4 stock ones
(`spell_timings.csv`). The ladder is 2, 4, 6, 8, 8, 10, 10, 12, 12, 14 s, a quest attack waits 14 s, a new spell 4 / 8 / 10 / 12 s.

- **Why up and not down.** Three ways were computed. Rounding up keeps the best set of 471 of the 567 class and level cases, rounding
  down of 213, a mix of 314.
- **The spell.** It hits x new / old (`spell_factor_config.lua` `cooldown`: 1.143, 1.111, 1.091 or 1.077), so its damage a second stays.
  Its mana stays as it was: a dearer spell too made the casters drain up to 19% more a minute.
- **The class.** Cooldowns that end together let a class fit its strong spells better, which alone made the classes up to 24% stronger.
  `cooldownClass` holds one curve a class that takes it back: the score of the best set (1 target + 0.25 x 5 targets) is within 1% of before
  at all 567 cases.
- **Yardsticks.** The kit of before the new spells, which the quest spells and the auto attacks of bows and wands are sized against, is no
  player's kit: it keeps the cooldowns it was measured with (`rotation_sim.py` `before_even`), so neither moved.
- **The models.** `class_dps_model.py` does not read `cooldownClass`: with it a class stands where it stood. Three limits moved because a spell of a set changed place: the wolves' share of the Beastmaster at 750 (0.60 to 0.62), the far spells of
  the Warrior and Templar lines (0.50 to 0.52, 0.66 to 0.73, since the
  Sentinel's best set holds Sanctuary Quake, a blast of radius 3; owner to review). `hitCurve` was derived again (0.1%).
- **What to check.** The ladder test holds every rung to a multiple of 2 s; so does `server/tests/attack_kit_test.lua` for every attack.
