# Classes (design, agreed; phase 1, the Thief line, and phase 2a, the other three lines, implemented; the Necromancer, Monk and Templar built, phase A)

Seven class lines: four base classes plus the Necromancer, Monk and Templar (unlocked per account at level 200). At promotion each picks one of two ascended classes, like ARPG ascendancy classes.
The Necromancer, the Monk and the Templar are classes five to seven (tested in game, phase B: level 300 measured); they are
unlocked for the account once one of its characters reaches level 200 (see "Class lock").

| Base class | Plays as | Ascended choice A | Ascended choice B |
|---|---|---|---|
| **Warrior** | melee, heavy armour, most health | **Juggernaut**: tank. Taunts, damage reduction, shield block/reflect | **Berserker**: two-handed area damage. Cleave, rage that grows as health drops |
| **Ranger** | bows and crossbows | **Deadeye**: top single-target damage. Crossbow, marks, crit | **Beastmaster**: wolves that fight beside you and are most of its damage (pack spells that hit everything around the target), the bow is the support |
| **Mystic** | spells, wands and rods | **Elementalist**: top area damage. Fire/ice/energy combos | **Illusionist**: the best healer, plus party attack buffs. Mirror Mend, Lucid Reverie, weakens targets |
| **Thief** | fast light-weapon attacks, shurikens, stealth | **Ninja**: the line's burst single target. Dual-wields daggers, very fast hits, shadow step | **Samurai**: duelist off-tank. One katana-style sword, a counter stance that parries, guards and taunts |
| **Necromancer** | summoner: skeletons and spirits, curses, corpses | **Lich**: curses, damage over time, life drain, corpse explosion; one strong shade or none | **Bone Lord**: the army: more skeletons, the Bone Golem, an aura, sacrifices |
| **Monk** | unarmed (or a staff), chi / combo points, evasion | **Shadowfist**: single-target burst. Pressure Points, Flurry, crits from spent chi | **Iron Sage**: the second healer, a melee chi healer with some bruiser toughness. Kindled Breath on the most hurt ally, Mantra of Stone heals and shields the party, Chi Ward |
| **Templar** | holy melee: sword or mace and shield, heavy armour, a party defence aura | **Inquisitor**: holy area damage. Judgement, Purging Nova, Crusader's Sweep | **Sentinel**: tank-support. A stronger aura with regeneration, Rebuke (taunt), Aegis of Faith, Lay on Hands |

## Roles in a group

Agreed with the owner (2026-10, the role rebalance): the Iron Sage is the second healer, the Samurai a duelist off-tank.

- Tank: Juggernaut (the tankiest); Sentinel (tank-support: a little less tough, the party takes less damage); Samurai (duelist
  off-tank: parries, a guard while countering, taunts; below the Juggernaut and the Sentinel; since 2026-10-28 also a burst
  class on one target)
- Single target: Deadeye (the best at level 1000 only since O430, see "Balance target" below), Ninja, Lich, Shadowfist (the burst classes lead), Thief, Ranger, Inquisitor; the burst
  classes farm packs slowest
- Area damage: Elementalist (the best), Berserker, Bone Lord, Beastmaster (the pure area classes farm packs fastest and give up
  single target damage); the Mystic is the area base class
- Healer: Illusionist (the best healer, for one ally and for the party, plus party attack buffs; the lowest single target
  damage of the damage classes); Iron Sage (the second healer: a melee chi healer, below the Illusionist and above every
  non-healer); the Templar line's aura (all three: party damage reduction; the Sentinel's also heals, and Lay on Hands is the
  biggest emergency heal)
- Pets: Beastmaster, Bone Lord (the army)
- Support (the fourth role in the Party Finder, the group queue and the battleground, O445): the classes whose kit buffs the
  party, wraps it in an aura or curses the enemy. It names a place, it adds no spell. Illusionist (Shared Phantasm and Inspiring
  Illusion, party attack buffs); Iron Sage (Mantra of Stone, a party aura; Chi Ward on a party member); the Templar line
  (the party defence aura, all three; the Inquisitor's Judgement too); the Necromancer line (Withering Curse: the target takes
  more damage from everyone, +15%, the Lich +25%). Support always comes after the roles a class had and is never the main role.
  Every class keeps the roles it had. Banner Call and the Vigils do not count: every class has them. A group never has to ask
  for a support. Where a rule counts tanks and healers only (the battleground split) or has a damage slot, a support counts as
  damage. Support has no score of its own: the server measures no buff or debuff uptime, so a support is scored on its
  damage like a damage class.

Strength and weakness of every class: "Class identity (2026-10-28)" below.

Balance target since O430: every class within +-25% of the level median DPS on 1 and 5 targets at levels 100, 500 and 1000
(`server/tools/class_dps_model.py --check`); no class leads by rule. O444 made the boss, pack and tower models read that one source.
What its numbers say (computed from the measured table of 2026-11-06 moved by the balance round of O470 to O474 and re-fitted in O475, not re-measured): on one target nobody leads by more than +19% (the Ninja and Samurai at 100, the Thief and Necromancer +14% at 500, the Monk and Necromancer +16% at 1000). The Deadeye is +16% at 100 (4th), +1% at 500 and 0% at 1000; on 5 targets it is last at 500 and 1000 (-20%, the Ranger -20% at 1000) after the O475 extra target factors (Deadeye 4.3 at 1000, Ranger 2.0, Mystic 0.42 at 500: the weapon growth had put them at -38%, -30% and +33%). The Elementalist is not the best area damage class at any measured level (5 targets: +0%, +17%, +17%, ranks 11th, 6th, 2nd; the Iron Sage +22% at 100, the Illusionist +23% and the Inquisitor +22% at 500, the Mystic +21% at 1000). The Juggernaut the tankiest and a party with an Illusionist
out-damaging the same party without one are not touched by this.

## Class kits (first draft)

**Thief** (base): fights with a dagger in each hand (dual wield since 2026-10-23: the kit is two daggers, one in each hand; the
off-hand dagger adds a second strike on each hit) and attacks as fast as the Monk (1000 ms since O429, 1500 before); shuriken spells with a shuriken spells with a
short range (no stars to carry); **Shadow Veil** stealth (monsters lose track of you, broken by attacking; the first hit out of
stealth crits); poison blades (a poison tick is 30% of the hit a second, the Ninja's 18%, 2026-10-17); evasion (dodge chance); Blade Flurry (a spin that strikes every monster next to you,
the line's area strike, 2026-10-15).
- **Ninja**: dual wield (as the Thief since 2026-10-23), where the off-hand dagger adds a second, weaker strike on each attack (scripted:
  the engine has no dual wield); Shadow Step (teleport behind the target); smoke bomb (area blind); a
  shuriken barrage that hits several targets.
- **Samurai** (duelist off-tank): one sword; Iaijutsu (charged draw strike, big single hit); Counter Stance (3 s: parry the
  next melee hit and strike back, every other hit taken 30% smaller, the monsters within 3 sqm turn on the Samurai);
  Bushido focus (crit stacks while not taking damage); Iaido Sweep (a wide draw cut: the target and every monster in
  the 3 x 2 tiles in front, 2026-10-15).

**Warrior** (base): today's Knight kit. The line's guard buff is Ironhold (level 55, +40% shielding for 12 s); the stock
Protector (the spell named Bulwark) it replaced was retired on 2026-10-20 because it pacified the caster for 10 s
(server/README.md "Bulwark and Windrunner retired, Ironhold and Wildstride").
- **Juggernaut**: Iron Will, Bulwark (block/reflect), taunts.
- **Berserker**: Cleaving Arc (two-handed hits strike everything adjacent), rage.

**Ranger** (base): today's Paladin kit. Bows and crossbows fire without ammunition; the off-hand holds a quiver beside the
bow or crossbow (engine src-patch 0023; bows stay two-handed, so no shield; gear with implicit and rolled modifiers that work only while a bow or crossbow is held: distance fighting, attack speed,
critical strike, extra projectiles, elemental shares; server/README.md "Infinite arrows and quivers"). The new-player kit has
the bow and no arrows. Only the Ranger, Deadeye and Beastmaster may wear quivers (the launchers' vocations). Monsters drop
bows, crossbows and quivers for them from level 1 on (server/README.md "Gear coverage"; casters get wands, rods and
spellbooks the same way), and eight Ranger-line quiver uniques fill levels 6 to 1900. Every class
wears one ring and one badge: the badge slot took the place of the second ring slot (server/README.md "Badge slot"). The line's fight buff is
Tautstring (level 60, +25% distance skill for 12 s); the stock Sharpshooter / Hawkeye it replaced was retired on 2026-10-20
because its slow kept the bow from firing (server/README.md "Hawkeye retired, Tautstring"). Its run buff Wildstride
(level 55, +50% speed for 12 s on top of Haste), which replaced the stock Swift Foot / Windrunner (retired the same day: it
pacified the caster for 10 s), became the attack spell Gale Volley in O254 (below).
- **Deadeye**: crossbow, Final Verdict, marks.
- **Beastmaster**: a wolf companion (two from level 400) that scales with level, a bow with arrow splash, Ricochet. O332 (2026-10-29,
  tester: "a necromancer, but with wolves"): the wolves are the main damage when invested in. Every wolf hit (the companion's bite and
  the spells' mauls) takes the **wolf factor**: Pack Alpha (+35%, now on every wolf spell) times the Vocation Trials' minion damage
  (Alpha Bond +25%, Apex Predator +40%, which never reached a wolf before). Four wolf spells, all cast by every companion at once:
  Feral Command (110, one target), **Pack Howl** (220, `drai ferh ulv`: every monster within 2 sqm of the target, 3 mauls each, 7 s),
  **Rending Pounce** (240, `kah ferh rax`: every monster within 1 sqm of the target, 2.5 mauls each, 6 s) and Pack Frenzy (320, one
  target, 8 s). Pack Howl and Rending Pounce took the places of Arrowstorm and Gale Volley, which the Beastmaster no longer has (the
  Ranger and Deadeye keep them; 13 attack spells per class). Computed shares of the damage that are wolves (bites and wolf
  spells, Auto setup rotation, level 750): 47% with neither keystone nor Trials, 54% with Pack Alpha, 66% with Pack Alpha and both
  Trials nodes (Ranger's Hail of Dawn is 69% of the Ranger's spells, the Necromancer's minions 48%). A plain Beastmaster stays a bow
  class (0.86 of the tree build); the class stays in its pack and boss bands. Server/README.md "Wolves as the main damage (O332)".
  The companion (Wild Bond) and every other player summon is an ally of its owner and party: it never hits them, they never
  take it as a target, Feral Command goes at the nearest enemy when its target is an ally (server/README.md "Player summons are
  allies"). Wild Bond and Feral Command show in the action bar's and hotkeys' Assign Spell lists (client base patch 0079).
  A class change (Vocation Change, ascension) refreshes the Spellbook and takes the old class's rules out of the Helper.

**Mystic** (base): the shared caster kit.
- **Elementalist**: today's Sorcerer area spells, plus Arcane Echo.
- **Illusionist**: the best healer, plus party attack buffs (Inspiring Illusion, Shared Phantasm: party members also heal
  for 4% of what they deal to a marked enemy), target debuffs. Heals: Weaver's Grace (passive: +16% on heals on other
  players), Mirror Mend (the most hurt ally, a mirror heals the next), Lucid Reverie (party heal over time), and the
  Druid-style heals (Purifying Wellspring, Verdant Sanctuary). See "Illusionist healer pass" below.

**Necromancer** (base): Raise Dead (skeletons from empty corpses, or one from nothing for twice the mana), Bone Spear
(the filler; pierces to the creature behind), Withering Curse (the target takes +15% damage and rots: 10 ticks 0.25 s apart since O474), Grave Nova
(level 50, the Necromancer only: death damage on every enemy within 3 sqm of the caster, 2026-10-22). Minions hit as
their owner, so their damage counts for it. Every minion has two spells, one single target and one area (beta
2026-10-22; table in server/README.md "Necromancer summons"), and the summoned Risen Warrior taunts like the golem.
Monsters hit a minion as they hit its owner (the pace damage curve), and minions regenerate, slowly in a fight and fast
after it (2026-10-24, server/README.md "Necromancer summons"). The Necromancer minion hit factor is 0.92.
- **Lich**: Soul Rot (6 ticks 0.4 s apart, the first at once, 50% heavier per tick since O474; what is left jumps to a nearby monster when the host dies, as the rest of the damage over time spells do), Life Siphon (heals half the damage), Corpse Explosion; the
  curse is stronger (+25%) and spreads to 2 more. One Lich Shade (ranged death bolts) instead of skeletons, and Soul Hoard:
  +25% spell damage while the shade slot is empty.
- **Bone Lord**: 5-6 skeletons whose hits splash onto the enemies next to the target, the Bone Golem (slams, taunts),
  Banner of Bones (minion aura), Bone Offering (a skeleton bursts; a bone shield for the Bone Lord).

**Monk** (base): fights unarmed (or with a staff), builds chi with basic strikes (max 5) and spends it on finishers that
grow with the chi spent; evasion; light armour.
- **Shadowfist**: Pressure Points (a stacking debuff: the target takes more from Monks), Shadowfist Flurry (2 + 1 hit per chi),
  focus: after a finisher, crit chance 2.5% per chi spent for 4 s (12.5% at 5 chi).
- **Iron Sage** (the second healer): Kindled Breath heals the most hurt party member (level x 2 + fist x 24.5 at 5 chi, +60%
  over 6 s), Mantra of Stone (party aura: -8% damage taken, and every 2 s a heal of level + fist x 26 on the party), Chi Ward
  (an absorb shield on a party member or itself), Iron Palm (a stun); more health and armour.

**Templar** (base): holy melee with a one-handed sword or mace and a shield; a party defence aura and Radiant Strikes (each
melee hit adds a holy strike). Radiant Smite, Consecration, Vow of Mending.
- **Inquisitor**: Judgement (the target takes +20% holy damage), Purging Nova (holy area that heals a little), Crusader's
  Sweep (a holy wave; it took the id of Zealotry in O254).
- **Sentinel**: a stronger aura with regeneration, Rebuke (taunt), Aegis of Faith (-40% damage taken with a shield), Lay on Hands.
- **The aura on screen (O315).** The client draws a slow sigil under the feet of every Templar-line player, in the line's tint (gold, white and ember, steel and blue). In a party, the Templar and its party members also see a faint square frame on the floor over the aura's range: radius 4 (Templar), 3 (Inquisitor), 5 (Sentinel), more with the passive tree. The old effect every 4 s is gone. Server/README.md "Templar aura on the client (O315)".

**Runes (2026-10-13, owner: "Tire as spells de fazer runa. Deixa as runas serem de vendedores e craft.")**: no class
conjures runes any more. The stock kits of the Mystic, Elementalist, Illusionist and Ranger lose the 36 rune conjure
spells and the blank rune spell (they came from the Sorcerer, Druid, Illusionist and Paladin lists of spells.xml, which
`add_vocations.py` converts); every class still uses runes at their own level and magic level. Runes come from NPC
vendors (Raloth in Mirewake, Isora in Cinderhold, and every base rune seller) and the general crafting tables
(server/README.md "Rune supply"). No Chaos class spell, `LINE_STOCK_SPELLS` entry or tutorial class spell was a conjure
spell; `tools/ci/check_content.py` keeps it so. The other conjure spells went too (owner: "Pode tirar, já que as ammos
são infinitas"): Conjure Rations (the casters' food spell; food stays on sale at the food vendors) and the Ranger's Hallow
Spear and Charge Staff. No class conjures anything now.

**Rotations (2026-10-14, owner: "Faça todas as classes terem até 5 magias na rotação e nunca ficarem 2s sem uma")**:
every class has an attack rotation of at most 5 spells, cast as a priority list (first ready spell first), that never
leaves a window over 2 s with nothing ready (`server/tools/rotation_sim.py`; numbers in `server/data/spells/README.md`
"Rotations"). The Templar line's Radiant Smite went from 4 s to 2 s (its damage scaled down per class) and Sunder Guard's
12 s attack group lock to 2 s. Second pass: the rule holds from level 15 up (below it exempt; a class with no attack
spell yet has no rotation). The snares (Snare Trap, Seeker Mine) are in no preset: players cast them by hand.
Bonebreaker went from 6 s to 2 s (the Warrior line's only attack spell at levels 16-27, a 6 s gap), Shuriken Toss from
3 s to 2 s (damage scaled per class: Thief 1.33, Ninja 1.33 / 1.62 from level 180, Samurai 1.33 / 1.5 from level 120).
The helper's Auto rotation button sets these (client/MANIFEST.md "Helper auto rotation"); a band left out has the set
of the band before. Early (since 2026-10-17 every line starts at level 8, "Level 8 spells" below): Warrior line 8: Bonebreaker, 30:
Reaping Gyre > Bonebreaker; Thief line 8: Shuriken Toss; Ranger line 8: Phantom Javelin, 30: Dawnpiercer > Phantom Javelin. At levels 100 / 300 / 1000:
- **Warrior**: 100: Butcher's Gyre > Earthbreaker > Reaping Gyre > Scything Arc > Bonebreaker; 300: Colossus Fall >
  Earthbreaker > Scything Arc > Headsman's Hurl > Vaulting Cleave; 1000: Colossus Fall > Earthbreaker > Reaping Gyre >
  Scything Arc > Headsman's Hurl.
- **Juggernaut**: 100: Butcher's Gyre > Earthbreaker > Reaping Gyre > Scything Arc > Bonebreaker; 300: Colossus Fall >
  Earthbreaker > Reaping Gyre > Scything Arc > Headsman's Hurl; 1000: Colossus Fall > Anvil Fall > Earthbreaker >
  Scything Arc > Headsman's Hurl.
- **Berserker**: 100: Butcher's Gyre > Skyfall Cleave > Earthbreaker > Scything Arc > Bonebreaker; 300: Colossus Fall >
  Skyfall Cleave > Earthbreaker > Scything Arc > Headsman's Hurl; 1000: Colossus Fall > Rampage Leap > Earthbreaker >
  Scything Arc > Headsman's Hurl.
- **Ranger**: 100: Blessed Earth > Sanctum Burst > Skewering Line > Dawnpiercer > Phantom Javelin; 300: Radiant Shard >
  Sanctum Burst > Hail of Dawn > Skewering Line > Dawnpiercer.
- **Deadeye**: 100: Blessed Earth > Sanctum Burst > Skewering Line > Dawnpiercer > Phantom Javelin; 300: Blessed Earth >
  Hail of Dawn > Final Verdict > Skewering Line > Dawnpiercer; 1000: Blessed Earth > Hail of Dawn > Twin Verdict > Final
  Verdict > Dawnpiercer.
- **Beastmaster**: 100: Blessed Earth > Sanctum Burst > Dawnpiercer > Phantom Javelin; 300: Blessed Earth > Sanctum Burst >
  Pack Howl > Sunspear > Dawnpiercer; 1000: Blessed Earth > Pack Howl > Sanctum Burst > Rending Pounce > Sunspear (O332; was
  Blessed Earth > Sanctum Burst > Pack Frenzy > Dawnpiercer > Feral Command).
- **Mystic**: 100: Blightswarm > Arcane Ripple > Bewitching Hex; 300: Falling Pyre > Briar Prison > Blightswarm > Arcane
  Ripple > Bewitching Hex; 1000: Falling Pyre > Briar Prison > Blightswarm > Arcane Ripple > Shattered Psyche.
- **Elementalist**: 100: Tempest Fan > Forked Storm > Rime Bloom > Pyre Torrent; 300: Doomtide > Frozen Crypt > Falling
  Pyre > Rime Bloom > Pyre Torrent; 1000: Glacial Doom > Doomtide > Frozen Crypt > Rime Bloom > Pyre Torrent.
- **Illusionist**: 100: Arcane Ripple > Bewitching Hex > Kindling Spark; 300: Tear in the Weave > Nightburst >
  Primordial Squall > Arcane Ripple > Shattered Psyche.
- **Thief**: 100: Blade Flurry > Fan of Knives > Shuriken Toss.
- **Ninja**: 100: Blade Flurry > Shadow Step > Shuriken Toss; 300: Blade Flurry > Shuriken Barrage > Shadow Step >
  Shuriken Toss; 1000: Shuriken Tempest > Blade Flurry > Shuriken Barrage > Shadow Step > Shuriken Toss.
- **Samurai**: 100: Blade Flurry > Shuriken Toss; 300: Blade Flurry > Iaido Sweep > Iaijutsu > Shuriken Toss.
- **Necromancer**: 100: Withering Curse > Bone Shrapnel.
- **Lich**: 100: Withering Curse > Soul Rot > Bone Spear; 300: Withering Curse > Soul Rot > Life Siphon.
- **Bone Lord**: 100: Withering Curse > Bone Spear; 300: Withering Curse > Bone Offering > Bone Spear.
- **Monk**: 100: Whirling Heel > Palm Shockwave > Sundering Palm > Ashen Fist.
- **Shadowfist**: 100: Pressure Points > Whirling Heel > Palm Shockwave > Sundering Palm; 300: Pressure Points > Shadow
  Ricochet > Whirling Heel > Palm Shockwave; 1000: Pressure Points > Shadow Ricochet > Palm Shockwave > Shadowfist
  Flurry > Sundering Palm.
- **Iron Sage**: 100: Whirling Heel > Palm Shockwave > Sundering Palm > Ashen Fist; 300: Whirling Heel > Iron Chain >
  Palm Shockwave.
- **Templar**: 100: Consecration > Sanctified Ground > Radiant Smite.
- **Inquisitor**: 100: Judgement > Consecration > Radiant Smite; 300: Judgement > Consecration > Purging Nova.
- **Sentinel**: 100: Consecration > Radiant Smite; 300: Consecration > Shield Wave > Radiant Smite.

**Cooldown ladder (2026-10-20, owner: "faça todas as magias de ataque terem 2s de diferença, começando pela primeira
delas. assim elas ficam com 2s, 4s, 6s de cooldown, da mais fraca pra mais forte")**: every class's attack spells have
the cooldowns 2, 4, 6 s ... in a ladder: the first spell (the lowest level, the class's level 8 spell, so a 2 s spell is
there from the start) is 2 s, then the others from the weakest to the strongest by the damage of one cast on one target
at level 300 (`server/data/spells/rotation_model.csv` with the class's stats; an area spell by its main-target hit, a
damage over time by its total). Group cooldown 2 s on every attack spell. A spell several classes share has one
cooldown: the rung most of them give it, a tie the lower (listed below). The snares, Feral Command and Corpse Explosion
are attack spells and take their rung too; the cast-time spells (Colossus Fall, Doomtide, Glacial Doom, Primordial
Squall, Tear in the Weave, Hail of Dawn) as well. `server/tools/rotation_sim.py --ladder [--check]` computes it and CI
checks it. Damage per cast unchanged; what it does to the damage per second: server/data/spells/README.md "Cooldown
ladder".

**Shorter cooldowns for the strongest spells (O176, 2026-10-24, owner: "lower the cooldown of the strongest spells, to
raise the DPS of every class")**: the ladder is now 2, 4, 6, 7, 8, 9, 10, 11, 12, 13 s for rung 1 to 10 (it was 2 s per
rung, up to 20 s). The first three rungs are unchanged, the top rungs lose 25 to 35%. Group cooldown 2 s, no rung below
it. Damage per second of every class rises by about 19% from level 300 (class spell factor curves keep the classes
level with each other): server/data/spells/README.md "Shorter cooldowns for the strongest spells (O176)". The ladders
below are the current ones ("rung n": the class's own rung when a shared spell took another). They are the output of
`rotation_sim.py --ladder`, copied again on 2026-11-26 (V18: the lines still had the 10 spells of before O455).

**Even cooldowns (O1198, 2026-12-27, a player's request, owner: yes)**: an attack locks the others for 2 s, so a cooldown of 7, 9, 11
or 13 s ended in the middle of a lock. Those are 8, 10, 12 and 14 s now, and the ladder is 2, 4, 6, 8, 8, 10, 10, 12, 12, 14 s. The
moved spells hit as much harder as they wait longer, for the same mana, and every class keeps its strength:
server/data/spells/README.md "Even cooldowns (O1198)".
- **Warrior**: Bonebreaker 2 s < Scything Arc 4 s < Reaping Gyre 6 s < Vaulting Cleave 8 s < Earthbreaker 8 s (rung 5) <
  Butcher's Gyre 10 s < Colossus Fall 10 s < Rift Cleaver 12 s < Gorehook 12 s < Bastion Cry 14 s < Headsman's Hurl 14 s
  < Keepfall 14 s.
- **Juggernaut**: Bonebreaker 2 s < Scything Arc 4 s < Reaping Gyre 6 s < Earthbreaker 8 s < Butcher's Gyre 10 s (rung 5)
  < Anvil Fall 10 s < Colossus Fall 10 s < Rift Cleaver 12 s < Gorehook 12 s < Bastion Cry 14 s < Headsman's Hurl 14 s <
  Keepfall 14 s.
- **Berserker**: Bonebreaker 2 s < Scything Arc 4 s < Reaping Gyre 6 s < Earthbreaker 8 s < Skyfall Cleave 8 s <
  Butcher's Gyre 10 s < Rampage Leap 10 s < Colossus Fall 10 s (rung 8) < Gorehook 12 s < Bastion Cry 14 s < Headsman's
  Hurl 14 s < Keepfall 14 s.
- **Ranger**: Phantom Javelin 2 s < Snare Trap 4 s < Dawnpiercer 6 s < Sanctum Burst 8 s < Skewering Line 8 s < Seeker
  Mine 6 s (rung 6) < Arrowstorm 10 s < Blessed Earth 10 s (rung 8) < Sunspear 10 s (rung 9) < Gale Volley 12 s (rung 10)
  < Hail of Dawn 14 s < Moonshard Rain 14 s.
- **Deadeye**: Phantom Javelin 2 s < Snare Trap 4 s < Dawnpiercer 6 s < Sanctum Burst 8 s < Seeker Mine 6 s (rung 5) <
  Blessed Earth 10 s < Sunspear 10 s < Gale Volley 12 s < Final Verdict 12 s < Twin Verdict 14 s < Hail of Dawn 14 s <
  Moonshard Rain 14 s.
- **Beastmaster**: Phantom Javelin 2 s < Feral Command 4 s < Rending Pounce 6 s < Pack Howl 8 s < Pack Frenzy 8 s <
  Snare Trap 4 s (rung 6) < Dawnpiercer 6 s (rung 7) < Sanctum Burst 8 s (rung 8) < Packhunter's Dart 12 s < Seeker Mine
  6 s (rung 10) < Blessed Earth 10 s (rung 11) < Sunspear 10 s (rung 12) < Moonshard Rain 14 s (O332: the wolf spells hit
  for the least per cast, so they take the short rungs; Pack Frenzy was 6 s, Packhunter's Dart 10 s).
- **Mystic**: Kindling Spark 2 s < Rime Bloom 4 s < Blightswarm 6 s < Witchfire Bolt 8 s < Briar Prison 8 s < Arcane
  Ripple 4 s (rung 6) < Umbral Stride 10 s < Bewitching Hex 6 s (rung 8) < Shattered Psyche 10 s (rung 9) < Falling Pyre
  10 s (rung 10) < Crimson Covenant 10 s (rung 11) < Prismatic Rupture 14 s.
- **Elementalist**: Kindling Spark 2 s < Pyre Torrent 4 s < Rime Bloom 4 s (rung 3) < Forked Storm 8 s < Witchfire Bolt
  8 s (rung 5) < Tempest Fan 10 s < Falling Pyre 10 s < Crimson Covenant 10 s (rung 8) < Frozen Crypt 12 s < Doomtide 14
  s < Glacial Doom 14 s < Prismatic Rupture 14 s.
- **Illusionist**: Kindling Spark 2 s < Arcane Ripple 4 s < Bewitching Hex 6 s < Primordial Squall 8 s < Nightburst 8 s
  < Shattered Psyche 10 s < Crimson Covenant 10 s < Phantom Needles 12 s < Mirror Shards 12 s < Tear in the Weave 14 s <
  Dreamrot 14 s < Prismatic Rupture 14 s.
- **Thief**: Shuriken Toss 2 s < Snare Trap 4 s < Seeker Mine 6 s < Gutting Slash 8 s < Razor Rain 8 s < Blade Flurry 10
  s < Fan of Knives 10 s < Crescent Cut 10 s (rung 8) < Venom Spiral 10 s (rung 9) < Smoke Bomb 12 s (rung 10) < Last
  Breath 14 s < Eclipse Edge 14 s.
- **Ninja**: Shuriken Toss 2 s < Snare Trap 4 s < Seeker Mine 6 s < Shuriken Barrage 8 s < Razor Rain 8 s < Blade Flurry
  10 s < Venom Spiral 10 s < Gutting Slash 8 s (rung 8) < Smoke Bomb 12 s < Shadow Step 14 s < Shuriken Tempest 14 s <
  Eclipse Edge 14 s.
- **Samurai**: Shuriken Toss 2 s < Snare Trap 4 s < Seeker Mine 6 s < Gutting Slash 8 s < Razor Rain 8 s < Crescent Cut
  10 s < Iaido Sweep 10 s < Blade Flurry 10 s (rung 8) < Smoke Bomb 12 s < Last Breath 14 s < Iaijutsu 14 s < Eclipse Edge
  14 s.
- **Necromancer**: Bone Spear 2 s < Bone Shrapnel 4 s < Grave Nova 6 s < Marrow Bolt 8 s < Wraithwind 8 s < Withering
  Curse 8 s (rung 6) < Gravewail 8 s (rung 7) < Soulrend Beam 10 s (rung 8) < Blightbrand 12 s < Crypt Collapse 14 s <
  Splinter Volley 14 s < Soulflay Wave 14 s.
- **Lich**: Bone Spear 2 s < Corpse Explosion 4 s < Life Siphon 6 s < Marrow Bolt 8 s < Wraithwind 8 s < Gravewail 8 s
  (rung 6) < Soulrend Beam 10 s (rung 7) < Soul Rot 12 s < Withering Curse 8 s (rung 9) < Blightbrand 12 s (rung 10) <
  Splinter Volley 14 s < Soulflay Wave 14 s.
- **Bone Lord**: Bone Spear 2 s < Marrow Bolt 8 s (rung 2) < Wraithwind 8 s (rung 3) < Withering Curse 8 s < Gravewail 8
  s < Soulrend Beam 10 s < Bone Offering 10 s < Ossuary Surge 12 s < Blightbrand 12 s < Crypt Collapse 14 s < Splinter
  Volley 14 s < Soulflay Wave 14 s.
- **Monk**: Ashen Fist 2 s < Palm Shockwave 4 s < Hollow Knuckle 6 s < Quaking Stomp 8 s < Cleaving Heel 8 s < Tidal
  Palm 10 s < Whirling Heel 10 s (rung 7) < Chi Lance 10 s (rung 8) < Sundering Palm 12 s (rung 9) < Mistborne Strike 12 s
  (rung 10) < Skysplitter Fist 14 s < Thousand-Echo Palm 14 s.
- **Shadowfist**: Ashen Fist 2 s < Palm Shockwave 4 s < Shadow Ricochet 6 s < Pressure Points 8 s < Hollow Knuckle 6 s
  (rung 5) < Whirling Heel 10 s < Chi Lance 10 s < Sundering Palm 12 s < Mistborne Strike 12 s < Shadowfist Flurry 14 s <
  Skysplitter Fist 14 s < Thousand-Echo Palm 14 s.
- **Iron Sage**: Ashen Fist 2 s < Palm Shockwave 4 s < Iron Chain 6 s < Hollow Knuckle 6 s (rung 4) < Quaking Stomp 8 s
  (rung 5) < Cleaving Heel 8 s (rung 6) < Tidal Palm 10 s (rung 7) < Whirling Heel 10 s (rung 8) < Iron Palm 12 s <
  Sundering Palm 12 s (rung 10) < Mistborne Strike 12 s (rung 11) < Thousand-Echo Palm 14 s.
- **Templar**: Radiant Smite 2 s < Sanctified Ground 4 s < Censer Swing 6 s < Hallowed Cut 8 s < Penitent Lash 8 s <
  Bell of Reckoning 10 s < Martyr's Pyre 10 s < Lance of Vigil 12 s < Consecration 12 s < Crusader's Sweep 14 s < Sanctum
  Verdict 14 s < Pyre of Absolution 14 s.
- **Inquisitor**: Radiant Smite 2 s < Judgement 4 s < Purging Nova 6 s < Hallowed Cut 8 s < Penitent Lash 8 s < Bell of
  Reckoning 10 s < Zealot's Wrath 10 s < Lance of Vigil 12 s < Consecration 12 s < Heretic's Brand 14 s < Crusader's
  Sweep 14 s < Pyre of Absolution 14 s.
- **Sentinel**: Radiant Smite 2 s < Shield Wave 4 s < Censer Swing 6 s < Hallowed Cut 8 s < Bulwark Slam 8 s < Bell of
  Reckoning 10 s < Rampart Quake 10 s < Martyr's Pyre 10 s (rung 8) < Consecration 12 s < Crusader's Sweep 14 s < Sanctum
  Verdict 14 s < Pyre of Absolution 14 s.

**Class spell factor (2026-10-20, the owner's decision on the ladder's proposals)**: the ladder raised the damage per
second of the classes built on long-cooldown spells; one factor on all of a class's spell damage brings them back
without changing the ladder's order: Templar and Sentinel x0.6, Inquisitor, Elementalist, Illusionist, Lich, Bone Lord
and Shadowfist x0.7, Necromancer x0.8, Beastmaster x1.25 (it lost most to the ladder). Table:
`server/data/scripts/chaos/spell_factor_config.lua`; spell hits only (not weapon hits, healing, minions, the Templar
line's holy strike on a weapon hit, conditions); numbers: server/data/spells/README.md "Class spell factor". The
balance targets held then: the Deadeye the best single target, the Elementalist the best area damage (not since O430, see "Balance target" near the top).
Since 2026-10-24 (C2 / C3 close-out) the Thief, Ninja and Samurai have a curve too (end values 0.91 / 1.09 / 1.05), applied to
their spell strikes inside `ChaosSpell.weaponStrike` (auto attacks stay unscaled), so every one of the 21 classes keeps its
best-set spell score within about 1% of its value before the attack kit at levels 100-1000 (the Thief line was +12% to -11%
off); numbers: server/data/spells/README.md "Thief line curve and C2 / C3 close-out".

Shared spells, one cooldown (the rung per class -> the rung taken):
Arcane Ripple Illusionist 2, Mystic 6 -> rung 2 (4 s); Bewitching Hex Illusionist 3, Mystic 8 -> rung 3 (6 s); Blade
Flurry Ninja 5, Samurai 5, Thief 4 -> rung 5 (10 s); Blessed Earth Beastmaster 7, Deadeye 6, Ranger 7 -> rung 7 (14 s);
Butcher's Gyre Berserker 6, Juggernaut 5, Warrior 6 -> rung 6 (12 s); Colossus Fall Berserker 8, Juggernaut 7, Warrior 7
-> rung 7 (14 s); Consecration Inquisitor 4, Sentinel 3, Templar 3 -> rung 3 (6 s); Dawnpiercer Beastmaster 5, Deadeye
3, Ranger 3 -> rung 3 (6 s); Earthbreaker Berserker 4, Juggernaut 4, Warrior 5 -> rung 4 (8 s); Falling Pyre
Elementalist 7, Mystic 10 -> rung 7 (14 s); Hail of Dawn Deadeye 9, Ranger 8 -> rung 8 (16 s); Headsman's Hurl Berserker
9, Juggernaut 8, Warrior 8 -> rung 8 (16 s); Rime Bloom Elementalist 3, Mystic 2 -> rung 2 (4 s); Sanctum Burst
Beastmaster 6, Deadeye 4, Ranger 4 -> rung 4 (8 s); Shattered Psyche Illusionist 6, Mystic 9 -> rung 6 (12 s); Snare
Trap Beastmaster 4, Deadeye 2, Ninja 2, Ranger 2, Samurai 2, Thief 2 -> rung 2 (4 s); Sundering Palm Iron Sage 6, Monk
4, Shadowfist 6 -> rung 6 (12 s); Whirling Heel Iron Sage 4, Monk 3, Shadowfist 5 -> rung 3 (6 s); Witchfire Bolt
Elementalist 5, Mystic 4 -> rung 4 (8 s); Withering Curse Bone Lord 2, Lich 5, Necromancer 4 -> rung 2 (4 s).

## Spell cap

**Raised to 20 on 2026-10-23** (owner: "veja quantas magias de ataque cada classe tem. devem ter a mesma quantidade"): the
attack kit gave every class and ascension **10 attack spells** (37 new spells, 77 class slots; since O254 **11**, see below; list, levels and balance:
server/data/spells/README.md "Attack spell parity"; CI: `tools/ci/check_attack_counts.py`). The Bone Lord reaches 20, so
`MAX_SPELLS` is 20. The per-class counts in the tables below are from before the kit (15 cap): add the new spells.
Combat pass (O136, 2026-10-23): **Galeborne Stride is retired** (Fleetfoot and Vigil of Haste are universal), so every
class row below that lists it has one support less (Mystic, Elementalist, Thief, Ninja, Samurai, Monk, Shadowfist, Iron Sage,
Necromancer, Lich, Bone Lord); `patch_spell_cap.py` retires 69 stock spells. Class spell damage follows a level curve
(`spell_factor_config.lua` `byLevel`), see `server/data/spells/README.md` "Combat pass (O136)".
Attack spells per class now: Warrior, Juggernaut, Berserker, Ranger, Deadeye, Beastmaster, Mystic, Elementalist,
Illusionist, Thief, Ninja, Samurai, Monk, Shadowfist, Iron Sage, Necromancer, Lich, Bone Lord, Templar, Inquisitor and
Sentinel: 10 each (before: 8, 8, 9, 8, 9, 7, 10, 10, 7, 5, 7, 6, 4, 7, 6, 4, 5, 3, 3, 4, 3). The cooldown ladder now has
ten rungs per class (2 to 20 s), so some older spells moved; Headsman's Hurl is 20 s.

**Support to attack (O254, 2026-10-26; owner request: faster, more fluid fights, more attack spells, fewer support spells)**:
seven weak support spells became attack spells and kept their ids and icon cells, so every class and ascension has
**11 attack spells** (`ATTACK_SPELLS` in `tools/ci/check_attack_counts.py`). A converted spell is learned by the whole
line of its old owner, so the Warrior, Berserker, Mystic, Illusionist, Thief, Samurai, Templar and Sentinel
have one spell more (pinned in `server/tools/patch_spell_cap_test.py`; the most is the Bone Lord's 19, under the 20 cap):

| Old support (id) | Now (attack kit key) | Line | Level | Shape |
|---|---|---|---|---|
| Bastion Cry (29), a taunt and a heal | Bastion Cry (`bastioncry`) | Warrior, Juggernaut, Berserker | 340 | wave 3 sqm |
| Wildstride (134), a 12 s haste | Gale Volley (`galevolley`) | Ranger, Deadeye (the Beastmaster until O332: Rending Pounce has its place) | 240 | arrow line 6 sqm |
| Crimson Covenant (203), health for magic level | Crimson Covenant (`crimsoncovenant`) | Mystic, Elementalist, Illusionist | 200 | death damage over 6 s |
| Smoke Bomb (241), a blinding cloud | Smoke Bomb (`smokebomb`) | Thief, Ninja, Samurai | 200 | burst around the caster |
| Raise Bone Archer (193), a third minion | Splinter Volley (`splintervolley`) | Necromancer, Lich, Bone Lord | 270 | bone circle, radius 1 |
| Mistborne Step (67), a dodge dash | Mistborne Strike (`mistbornestrike`) | Monk, Shadowfist, Iron Sage | 190 | mist wave 3 sqm, chi finisher |
| Zealotry (250), a stacking damage buff | Crusader's Sweep (`crusaderssweep`) | Templar, Inquisitor, Sentinel | 250 | holy wave 3 sqm |

Kept: every heal, the tank and party auras (Ironhold, Rebuke, Aegis of Faith, Hall of Mirrors, Banner Call, Soulward) and
the Necromancer's two other summons. The Necromancer line summoned Raise Bone Warrior and Raise Bone Mage then (the
Risen Archer was gone; the best build was two warriors and a mage). Numbers, balance and the retune:
server/data/spells/README.md "Support to attack (O254)".

**Raise Bone Archer back (O350, 2026-10-31; owner: "de volta o minion archer também")**: the archer is a summon spell
again, id 40, `vael oss vex`, level 12, 35 mana, 4 s, the whole Necromancer line. Splinter Volley keeps id 193 and its
words, so the attack counts stay (a summon is no attack spell). The trio is warrior, archer, mage again. Spells per
class: Necromancer 21, Lich 21, Bone Lord 23 (cap 24). Numbers: server/data/spells/README.md "Raise Bone Archer back (O350)".

**Line spell quests, phase 4 (2026-10-28)**: the level 800 buff of each line, taught by the quest, shared by the base class and both
ascensions. A support spell (support group, cooldown 90 s, group cooldown 2 s), not an attack: the attack count stays 13, it takes no
slot in a rotation of 5 and the helper keeps it up in fights from its Timer section. Numbers: server/data/spells/README.md "Line spell
quests, level 800 buffs".

| Line | Buff (id) | Time | Effect |
|---|---|---|---|
| Warrior | Ironbound Oath (143) | 20 s | melee skill +20%, shielding +25% |
| Ranger | Unblinking Gaze (150) | 20 s | distance skill +25%, critical chance +10 points |
| Mystic | Veil of Whispers (153) | 20 s | magic level +15%, 1% of the maximum mana back every second |
| Thief | Shroud of Knives (156) | 15 s | melee and distance skill +20%, evasion +10 points |
| Necromancer | Dirge of the Legion (159) | 20 s | minion hits +25%, death spell damage +10% |
| Monk | Lotus Stance (173) | 15 s | +1 chi on a weapon or fist hit, evasion +10 points |
| Templar | Mantle of Dawn (178) | 20 s | damage taken -15%, the holy strike after a melee hit +20% |

**Line spell quests, phase 3 (2026-10-28)**: the level 1200 ultimate of each line, taught by the quest, shared by the base class and
both ascensions. Every class and ascension has **13 attack spells** now (`ATTACK_SPELLS` 13; the Beastmaster 14 since O455, the one named exception). Cooldown 35 to 50 s, group cooldown 2 s,
mana 3 x the reference spell, off the cooldown ladder, and **not one of the 5 spells of a rotation**: the helper casts it when it is ready
on top of the 5. Each adds about 9% of the best set's score at level 1200 (the level 500 attack about 4.5%, so a full quester is about 13 to 15% stronger; a character without the quests is unchanged) (boss bursts for the Thief, Monk and Ranger lines, area for
the Mystic and Necromancer, mixed for the Warrior and Templar). Numbers: server/data/spells/README.md "Line spell quests, level 1200
ultimates".

| Line | Spell (id) | Reference | Shape | Cooldown |
|---|---|---|---|---|
| Warrior | Judgment of Iron (148) | Colossus Fall | around, radius 3 | 45 s |
| Ranger | Dawnbreaker Shot (151) | Sunspear | piercing line of 8 | 40 s |
| Mystic | Eclipse of Ruin (154) | Glacial Doom | circle radius 5, range 7 | 50 s |
| Thief | Death Between Heartbeats (157) | Last Breath | single, melee, critical on a target above half health | 35 s |
| Necromancer | Funeral of Kings (160) | Splinter Volley | circle radius 5, range 6 | 50 s |
| Monk | Heaven's Ninth Gate (174) | Skysplitter Fist | single, melee, chi finisher | 40 s |
| Templar | Hammer of Ember Dawn (237) | Sanctum Verdict | heavy hit on the target, a circle of radius 2 | 45 s |

**Line spell quests, phase 2 (2026-10-28)**: the level 500 attack of each line, taught by the quest (`needlearn="1"`, never by the
level), shared by the base class and both ascensions. Every class and ascension has **12 attack spells** now
(`ATTACK_SPELLS` 12; 13 with the level 1200 ultimates, below). The cap `MAX_SPELLS` is 24 (the Bone Lord has 20, 22 with its
three quest spells; 23 since Raise Bone Archer came back, O350). Cooldown 14 s, group cooldown 2 s, mana 1.2 x the reference spell, coefficients 1.25 x it. The quest
attacks are not ranked by the cooldown ladder: they are the last rung of their classes at 14 s (`rotation_sim.py`
`QUEST_COOLDOWN`).

| Line | Spell (id) | Reference | Shape | Mana |
|---|---|---|---|---|
| Warrior, Juggernaut, Berserker | Keepfall (142) | Headsman's Hurl | circle 2 sqm, range 3 | 30 |
| Ranger, Deadeye, Beastmaster | Moonshard Rain (149) | one volley of Hail of Dawn | circle 3 sqm, range 7 | 576 |
| Mystic, Elementalist, Illusionist | Prismatic Rupture (152) | Falling Pyre | circle 2 sqm, range 7 | 840 |
| Thief, Ninja, Samurai | Eclipse Edge (155) | Last Breath | line 5 sqm | 180 |
| Necromancer, Lich, Bone Lord | Soulflay Wave (158) | Crypt Collapse | wave 4 deep, 5 wide | 498 |
| Monk, Shadowfist, Iron Sage | Thousand-Echo Palm (172) | Skysplitter Fist | wave 3 deep, 5 wide, chi finisher | 264 |
| Templar, Inquisitor, Sentinel | Pyre of Absolution (177) | Sanctum Verdict | circle 2 sqm, range 5 | 174 |

**15 spells per class (2026-10-20, owner: "mysthic tem magias demais. abaixe pra 15. faça isso pra todas as classes")**:
every class and ascension can learn and cast at most 15 spells of its own: attack, healing and support, the stock spells
it kept and the Chaos spells. An ascension's 15 include the base spells it keeps (an ascension may drop a base spell).
Not counted: the 12 spells every character shares (Bloodtrail, Ghost Rope, Wraith Step, Fleetfoot, Town Portal,
Flickerdash, Hunter's Instinct, Vigil of Clarity / Haste / Iron / Wrath, Banner Call) and the two mana shields (below). They are the
same for everyone or for a whole kind of class, so they say nothing about a kit. The three light spells (Lantern, Greater Lantern,
Radiant Lantern) were retired for every class on 2026-10-28 (owner: "Tire também as magias de luz, já que são inúteis"); torches and
light items stay.
Runes are items, not spells. How the kits were cut: a filler single-target spell, one or two area spells, the big
cooldowns, the heals, the class's signature spells, a haste where the class had one, and every spell the helper's Auto
rotation presets used; out went the near-duplicate elemental variants (the stock strike, wave, beam and supreme
families), overlapping buffs and the weak stock spells. A spell other classes keep only loses this class's line. Every
Chaos spell still has a class; 68 stock spells no class keeps are retired. Server: `server/tools/patch_spell_cap.py`
(install step `spells`, after the cure retirement), counted by `server/tools/patch_spell_cap_test.py`; the Chaos spells'
lists are in `spells_chaos.xml` (Briar Prison moved from the Illusionist to the Mystic, so no Chaos spell lost its
last class). Client: `ChaosCappedSpells` (spelldata.lua) cuts the stock entries' class lists and hides the retired
ones. A character that learned a dropped spell keeps the learned row; the server refuses the cast and the spellbook no
longer lists it.

**Who may be offered what (O329, 2026-10-29)**: a class is offered exactly the spells its server lists (spell XML and
`stock_spells.csv`, exact vocation ids); the client no longer folds sibling classes onto one id, so a Beastmaster is not shown
Hail of Dawn, Twin Verdict, Final Verdict or Skewering Line, a Berserker not Anvil Fall, a Mystic not Glacial Doom. Weapons: a class
list must hold every class that uses the family (`weapon_coverage.lua --access`); the Beastmaster wields bows, not crossbows.
Checks: `tools/ci/check_class_access.py`, `spellbook_access_test.lua`. server/README.md "Class access audit".

Counts before (stock and Chaos spells the class could learn, without the shared ones) and after; levels after the names:

| Class | Before | After | Attack | Healing | Support |
|---|---|---|---|---|---|
| Warrior | 27 | 15 | Bonebreaker 8, Reaping Gyre 14, Earthbreaker 20, Scything Arc 70, Butcher's Gyre 90, Vaulting Cleave 170, Colossus Fall 260, Headsman's Hurl 300 | Salve of Scars 1, Battle Salve 8, Iron Salve 300 | Ironhold 55, Bloodlust 60, Red Frenzy 100, Iron Bellow 120 |
| Juggernaut | 30 | 15 | Bonebreaker 8, Reaping Gyre 14, Earthbreaker 20, Scything Arc 70, Butcher's Gyre 90, Colossus Fall 260, Headsman's Hurl 300, Anvil Fall 380 | Salve of Scars 1, Battle Salve 8, Iron Salve 300 | Taunt of Iron 20, Ironhold 55, Iron Bellow 120, Bastion Cry 340 |
| Berserker | 30 | 15 | Bonebreaker 8, Reaping Gyre 14, Earthbreaker 20, Scything Arc 70, Butcher's Gyre 90, Skyfall Cleave 190, Colossus Fall 260, Headsman's Hurl 300, Rampage Leap 380 | Salve of Scars 1, Battle Salve 8, Iron Salve 300 | Bloodlust 60, Red Frenzy 100, Bloodrage 120 |
| Ranger | 26 | 15 | Phantom Javelin 8, Dawnpiercer 12, Snare Trap 14, Sanctum Burst 20, Seeker Mine 60, Skewering Line 60, Blessed Earth 100, Hail of Dawn 280 | Minor Mending 8, Dawn's Mending 35, Lightbearer's Grace 60 | Ward of the Mind 14*, Wildstride 55, Tautstring 60, Detonate Mines 60, Lightward 140, Hallowed Ground 300 |
| Deadeye | 28 | 15 | Phantom Javelin 8, Dawnpiercer 12, Snare Trap 14, Sanctum Burst 20, Seeker Mine 60, Blessed Earth 100, Final Verdict 200, Hail of Dawn 280, Twin Verdict 400 | Minor Mending 8, Dawn's Mending 35, Lightbearer's Grace 60 | Ward of the Mind 14*, Wildstride 55, Tautstring 60, Detonate Mines 60, Lightward 140 |
| Beastmaster | 28 | 14 | Phantom Javelin 8, Dawnpiercer 12, Snare Trap 14, Sanctum Burst 20, Blessed Earth 100, Feral Command 110, Pack Howl 220, Seeker Mine 60, Rending Pounce 240, Pack Frenzy 320 | Minor Mending 8, Dawn's Mending 35, Lightbearer's Grace 60 | Ward of the Mind 14*, Wildstride 55, Tautstring 60, Detonate Mines 60, Wild Bond 100, Lightward 140 |
| Mystic | 74 | 15 | Kindling Spark 8, Rime Bloom 14, Arcane Ripple 14, Blightswarm 25, Witchfire Bolt 20, Bewitching Hex 60, Briar Prison 70, Umbral Stride 70, Shattered Psyche 110, Falling Pyre 150 | Minor Mending 8, Grand Mending 30, Purifying Wellspring 20 | Ward of the Mind 14*, Galeborne Stride 20, Ironbark Hide 60 |
| Elementalist | 45 | 14 | Kindling Spark 8, Rime Bloom 14, Witchfire Bolt 20, Pyre Torrent 38, Tempest Fan 38, Forked Storm 50, Falling Pyre 150, Frozen Crypt 220, Doomtide 300, Glacial Doom 420 | Minor Mending 8, Grand Mending 30 | Ward of the Mind 14*, Galeborne Stride 20, Crimson Covenant 90 |
| Illusionist | 57 | 15 | Kindling Spark 8, Arcane Ripple 14, Bewitching Hex 60, Shattered Psyche 110, Nightburst 210, Primordial Squall 250, Tear in the Weave 280 | Minor Mending 8, Purifying Wellspring 20, Mirror Mend 60, Lucid Reverie 120, Verdant Sanctuary 180 | Ward of the Mind 14*, Hall of Mirrors 40, Moonfang Pack 120, Wraithshroud 150 |
| Thief | 10 | 10 | Shuriken Toss 8, Snare Trap 14, Blade Flurry 20, Seeker Mine 60, Fan of Knives 80 | Shadow Mend 25 | Galeborne Stride 20, Shadow Veil 40, Detonate Mines 60, Poison Blades 60 |
| Ninja | 13 | 13 | Shuriken Toss 8, Snare Trap 14, Blade Flurry 20, Seeker Mine 60, Shadow Step 100, Shuriken Barrage 180, Shuriken Tempest 270 | Shadow Mend 25 | Galeborne Stride 20, Shadow Veil 40, Detonate Mines 60, Poison Blades 60, Smoke Bomb 130 |
| Samurai | 13 | 13 | Shuriken Toss 8, Snare Trap 14, Blade Flurry 20, Seeker Mine 60, Iaijutsu 120, Iaido Sweep 200 | Shadow Mend 25 | Galeborne Stride 20, Shadow Veil 40, Detonate Mines 60, Poison Blades 60, Counter Stance 100, Bushido Focus 150 |
| Monk | 7 | 7 | Ashen Fist 8, Sundering Palm 14, Palm Shockwave 20, Whirling Heel 50 | Kindled Breath 40 | Galeborne Stride 20, Mistborne Step 35 |
| Shadowfist | 10 | 10 | Ashen Fist 8, Sundering Palm 14, Palm Shockwave 20, Whirling Heel 50, Pressure Points 100, Shadow Ricochet 150, Shadowfist Flurry 150 | Kindled Breath 40 | Galeborne Stride 20, Mistborne Step 35 |
| Iron Sage | 11 | 11 | Ashen Fist 8, Sundering Palm 14, Palm Shockwave 20, Whirling Heel 50, Iron Palm 120, Iron Chain 150 | Kindled Breath 40 | Galeborne Stride 20, Mistborne Step 35, Chi Ward 100, Mantra of Stone 150 |
| Necromancer | 21 | 12 | Bone Spear 8, Withering Curse 40, Grave Nova 50, Bone Shrapnel 60 | Minor Mending 8, Grand Mending 30, Rebirth of Flesh 300 | Ward of the Mind 14*, Raise Bone Warrior 8, Raise Bone Archer 12, Raise Bone Mage 16, Galeborne Stride 20, Raise Dead 20 |
| Lich | 23 | 13 | Bone Spear 8, Withering Curse 40, Soul Rot 100, Life Siphon 130, Corpse Explosion 160 | Minor Mending 8, Grand Mending 30, Rebirth of Flesh 300 | Ward of the Mind 14*, Raise Bone Warrior 8, Raise Bone Archer 12, Raise Bone Mage 16, Galeborne Stride 20, Raise Dead 20 |
| Bone Lord | 23 | 13 | Bone Spear 8, Withering Curse 40, Bone Offering 150 | Minor Mending 8, Grand Mending 30, Rebirth of Flesh 300 | Ward of the Mind 14*, Raise Bone Warrior 8, Raise Bone Archer 12, Raise Bone Mage 16, Galeborne Stride 20, Raise Dead 20, Bone Golem 100, Banner of Bones 120 |
| Templar | 4 | 4 | Radiant Smite 8, Consecration 14, Sanctified Ground 60 | Vow of Mending 20 |  |
| Inquisitor | 6 | 6 | Radiant Smite 8, Consecration 14, Judgement 100, Purging Nova 120 | Vow of Mending 20 | Zealotry 150 |
| Sentinel | 7 | 7 | Radiant Smite 8, Consecration 14, Shield Wave 150 | Vow of Mending 20, Lay on Hands 150 | Rebuke 100, Aegis of Faith 120 |

Ranger line mines (O455, 2026-11-09, owner: "Ranger pode ter minas"): the Ranger and the Deadeye hold Seeker Mine and Detonate Mines again.
Seeker Mine is an attack spell, so each of them traded one attack spell out and keeps 13. The Ranger gave up Radiant Shard
(retired, no class keeps it; it sat in no Auto rotation). The Deadeye gave up Skewering Line (the Ranger keeps it). Detonate Mines is
a support spell: the cap is 24 spells, not the 15 of the counts above, so nobody traded for it (own spells now: Ranger 21, Deadeye 20,
pinned in `patch_spell_cap_test.py`). The Beastmaster (owner 2026-11-10, "Beastmaster b, minas troca") holds both mines as extra
spells with no trade (22 own spells): no attack spell could leave it within the model checks, see server/data/spells/README.md
"Ranger line mines (O455)". It is the one named exception of the attack count rule: **14** attack spells, every other class 13
(`EXCEPTIONS` in `tools/ci/check_attack_counts.py`, with its reason). The Count columns of this table are from before the later spells
and the 24 cap and are stale.

* Ward of the Mind (stock Magic Shield, the classic one: the mana takes a hit first, the health only the rest) is
  outside the 15 (`patch_spell_cap.py` `OUTSIDE_CAP`, owner 2026-10-21: "somente pra mages e rangers", the
  Necromancer counted as a mage): the Mystic, Necromancer and Ranger lines have it, no other class. Soulward (level 80, 15 s, with mana
  regeneration) is the short mana shield of the magic and hybrid lines only (owner 2026-10-28: "Deixe o mana shield somente pra classes de magia e híbridas"): the
  Mystic and Necromancer lines (magic), the Ranger line (an archer with spells) and the Templar line (holy melee with spells), ascensions included.
  The Warrior, Thief and Monk lines have no mana shield at all. The Templar line does not get Ward of the Mind. Both shields are outside the 24 (`patch_spell_cap.py` `OUTSIDE_CAP`).

Dropped, per line (each spell left the classes named; "retired" = no class keeps it):
- Warrior line: Minor Mending, Warhorse Rush, Cyclone Hurl, Martial Communion, Earthrend, Reaver's Spin, Rending Mark,
  Second Wind, Warlord's Resolve, Greater Second Wind, Ruinous Cleave, Duelist's Oath (all retired but Minor Mending);
  the Juggernaut also Bloodlust, Red Frenzy, Vaulting Cleave; the Berserker also Taunt of Iron, Ironhold, Vaulting Cleave.
- Ranger line: Arcane Stitch, Deep Mending, Unveil, Shielding Communion, Dawnbolt, Second Wind, Greater Second Wind,
  Glare of Dawn, Greater Phantom Javelin (retired), Radiant Shard (retired since O455, traded for Seeker Mine); the
  Deadeye and Beastmaster also Hallowed Ground, the Deadeye also Skewering Line (O455), the Beastmaster also Skewering Line.
  Seeker Mine and Detonate Mines are back in the Ranger and Deadeye kits since O455 (the Beastmaster holds them as extras, 14 attack spells, the one exception to the count of 13).
- Mystic line: the level 1 spells (Bog Splatter, Rime Breath, Searing Gust, Static Sting), the strike families (Arc
  Bolt, Riftbolt, Thornlash, Ember Lash, Frostbite, Gravetouch, Hammerfall Palm and their Greater and Supreme ranks),
  the waves and beams (Cinder Fan, Glacier Fan, Greater Glacier Fan, Bramble Fan, Stormlance, Thunder Lance, Lance of the
  Grave), the old area ultimates (Storm Crown's Wrath, Wildwood Ruin, Endless Rime, Infernal Heart, Quakeburst,
  Shatterfrost), the marks and hexes (Smoulder Brand, Galvanic Mark, Blackroot Venom, Hex of Withering, Skyfang, Crossfire
  Hex, Dread, Fading Step, Gravity Snare, Sunder Guard), Arcane Stitch, Deep Mending, Kindred Mend, Circle of Mending,
  Heartwood Embrace, Skinchanger's Guise, Call Thrall, Shroud of Shadows and the communions (all retired); Rebirth of
  Flesh (the Necromancer line keeps it). Ward of the Mind left the Mystic and the Illusionist on 2026-10-20 and
  came back outside the cap on 2026-10-21 (*).
  Between the three classes: the Mystic left Forked Storm, Crimson Covenant, Pyre Torrent, Tempest Fan (Elementalist),
  Hall of Mirrors, Wraithshroud (Illusionist); the Illusionist left Grand Mending, Galeborne Stride, Blightswarm, Ironbark
  Hide, Umbral Stride, Briar Prison (Mystic).
- Necromancer line: Arcane Stitch, Kindred Mend, Deep Mending, Circle of Mending, Heartwood Embrace,
  Skinchanger's Guise, Shroud of Shadows, Arcane Communion, Mending Communion. Ward of the Mind left on 2026-10-20 and
  came back outside the cap on 2026-10-21 (*).
- Thief, Monk and Templar lines: nothing (10-13, 7-11 and 4-7 spells).

## Skills and weapons (owner debug items 46 and 47, 2026-10-17)

The skills of the game are **Melee, Ranged, Magic (wands and rods use the magic level) and Shielding**; Fist Fighting is the Monk
line's bare-hands skill. The engine still stores sword, club and axe, but a hit, a melee spell and the training use the best of
the three (one melee skill: server/README.md "One melee skill"), the three train at the same speed in every vocation, and the
skills window shows one "Melee" row (client `game_simpleskills`); the level-up messages say "melee" and "ranged" too (src-patch 0065, "Skill names in messages"). **Melee items serve every melee class**: any sword, axe or club,
one- or two-handed, is open to the Warrior, Thief, Monk and Templar lines (the Berserker keeps two-handed weapons only, as its
class rule); armour, shields, launchers, wands and rods keep their lists. Of the same tier, a two-handed melee weapon deals 1.07x the
damage per second of one hand + shield at every level (it was +28% at level 8 and +13% from level 75); launchers and the Monk's
early fists are still ahead (server/data/spells/README.md "Weapon damage per second": owner decision).
**Weapon families (O454):** sword, axe and club are not the same weapon for the Warrior, Thief and Templar lines (the Monk line keeps its
fists). Sword: tempo, each hit on one target speeds up the swing (up to +20%) and is lighter by the same share, a little more damage at full
stacks (+2%); best on one target. Axe: cleave, 14% of each hit is split among the monsters next to the target, 2.5% less damage on one
target; best in packs. Club: impact, a 25% chance on a hit to daze a monster so it cannot attack for 0.7 s, then 3 s of rest, 2.5% less
damage; a boss is only slowed. Against players the axe and the club change nothing and the sword has half the stacks. Class damage does not
move (server/README.md "Weapon families (O454)").
**Training weapons (owner, 2026-10-23)**: the exercise weapons on a training dummy: one **melee** weapon (the sword and club
ones are the same item now) for the Warrior, Thief and Templar lines, which trains the melee skill; a **fist** weapon for the Monk
line only (owner 2026-10-28: "monk também não tem training weapon"), which trains fist fighting; a bow for the Ranger and Thief lines (distance); a rod and a wand for the Mystic, Necromancer and Templar lines
(magic level); a shield for every class (shielding). Server/README.md "Training weapons".
**Weapon coverage (owner, 2026-10-23, "veja se todas as classes tem armas o suficiente")**: every class has at least three
weapons it can wield and obtain in each of the nine level bands (1-20, 20-50, 50-100, 100-200, 200-400, 400-700, 700-1000,
1000-1500, 1500-2400+), and the best of them is at least 80% of the tier (the gear set attack curve). A check in CI keeps it
(`server/tools/weapon_coverage.lua --check`; the table and the thresholds: server/README.md "Weapon coverage"). Gaps found:
the Berserker (two-handed melee only) had nothing at 1500+, the Elementalist and Illusionist one weapon, the Beastmaster
(bows only) two bows at 20-50 and at 700-1000, the Ranger line, Mystic and Necromancer line two weapons at 1500+. Filled with
seven uniques (Berserker: Hollow Throne Claymore 1550, Emberhowl Greataxe 1950, Bellringer of the Last Vigil 2200; Ranger
line: Hoarfen Bow 40, Moonlit Gallows Bow 900, Gravetide Arbalest 1800, Wake-Heron Longbow 2100) and by making the level 2000
Gildcrown pieces droppable (wands and rods got their third piece by moving the set to 1250-2000).
**Weapons above level 800 (owner 2026-10-28, "pode criar mais armas pros levels acima de 800")**: 34 more weapons so every class has at
least six in every band from 700 up (Ranger and Deadeye 9 / 13 / 12 / 13 in the bands 700-1000 / 1000-1300 / 1300-1700 / 1700-2400+,
Beastmaster 6 / 8 / 8 / 8, Mystic and the Necromancer line 12 / 17 / 16 / 18, Elementalist and Illusionist 6 / 9 / 8 / 9, the Berserker
7 / 12 / 7 / 9): nine bows (Ranger, Deadeye, Beastmaster), four crossbows (Ranger, Deadeye), nine wands (Mystic, Elementalist and the
Necromancer line), nine rods (Mystic, Illusionist and the Necromancer line) and a two-handed sword, axe and maul (every melee class,
the Berserker included), levels 820-2150, each on the equipment sets' curve of its level. They drop from the class loot families and
from high monsters, not from the sets' level gear. server/README.md "Weapons above level 800".
Every auto attack scales with its skill (owner, 2026-10-20): swords, axes, clubs, distance weapons and fists by the engine's
formula (the skill is 79-94% of the hit), wands and rods by the magic level since 2026-10-20 (before: a flat roll whatever the
magic level; at the typical magic level of a level the hit is the same as before). server/README.md "Weapon damage scales
with skills".

## Starting stats

New characters start at level 8 (4200 experience) in the temple of Cinderhold, wearing their full kit (owner design
2026-10-16: no tutorial island). Every class has its own level 1 health, mana, capacity (oz) and soul and its gains per
level in `server/data/scripts/chaos/start_stats.lua` (the one source of every creation path: the website and the client,
`add-account.sh`, the test accounts, and the game's one-time login correction of characters below them); the start is
the level 1 row plus 7 levels of gains. The level 1 values follow the vocation gains: more health per level, more health
at level 1, and so on. Ascended classes start like their base class. The class look is worn in the class's start colours
(`class_looks_core.lua` `L.startColors`). The owner approved these stats and start colours on 2026-10-16.

| Class | Level 8 health / mana / capacity | Start colours (head, body, legs, feet) |
|---|---|---|
| Warrior | 290 / 70 / 645 | 57, 113, 114, 116 (grey, crimson, black, brown) |
| Ranger | 235 / 165 / 580 | 116, 120, 116, 115 (browns, forest green) |
| Mystic | 185 / 300 / 470 | 57, 107, 126, 114 (grey, deep blue, navy, black) |
| Thief | 259 / 115 / 609 | 95, 114, 95, 114 (dark grey, black) |
| Monk | 259 / 115 / 609 | 97, 97, 116, 116 (ochre, brown) |
| Necromancer | 211 / 262 / 501 | 114, 128, 114, 114 (black, dark purple) |
| Templar | 278 / 96 / 640 | 79, 0, 79, 57 (gold, white) |

**Level 8 spells (owner debug item 44, 2026-10-17: "A maioria das classes não tem magia no level 8")**: every class and
ascension has an attack spell it can cast at the start level (`needlearn="0"`: no teaching; the spellbook, the action bar and
the Helper's Auto setup list it at the first login). Warrior, Juggernaut, Berserker: Bonebreaker (was level 16); Ranger,
Deadeye, Beastmaster: Phantom Javelin (was 23); Thief, Ninja, Samurai: Shuriken Toss (was 20); Necromancer, Lich, Bone Lord:
Bone Spear (was 15); Monk, Shadowfist, Iron Sage: Ashen Fist (was 15); Templar, Inquisitor, Sentinel: Radiant Smite (was
20); Mystic, Elementalist, Illusionist: Kindling Spark (already). Their mana costs were lowered to what the level 8 pool
sustains: a mana runway of at least 15 s for every class at levels 8-300 (`server/tools/rotation_sim.py --mana`;
server/data/spells/README.md "Mana runway"). Raise Dead, the Necromancer's signature, stays at level 20.
Every spell of every class costs one fixed number of mana at every level (owner 2026-10-21; the client shows the same
number, mana is not in the display scale): the cost table per line and the runway up to level 1000 are in
server/data/spells/README.md "Fixed spell costs".

Level 1 rows:

| Class | Health | Mana | Capacity |
|---|---|---|---|
| Warrior (4, 8, 14) | 185 | 35 | 470 |
| Ranger (3, 7, 15) | 165 | 60 | 440 |
| Mystic (1, 5, 10) | 150 | 90 | 400 |
| Thief (11, 12, 13) | 175 | 45 | 455 |
| Monk (17, 18, 19) | 175 | 45 | 455 |
| Necromancer (20, 21, 22) | 155 | 80 | 410 |
| Templar (23, 24, 25) | 180 | 40 | 465 |

## How existing characters move over

| Today | Becomes |
|---|---|
| Knight / Elite Knight | Warrior / Juggernaut, with a free switch to Berserker |
| Paladin / Royal Paladin | Ranger / Deadeye, with a free switch to Beastmaster |
| Sorcerer / Master Sorcerer | Mystic / Elementalist |
| Druid / Elder Druid | Mystic / Illusionist |
| Illusionist / Arch Illusionist | Mystic / Illusionist |

The store's vocation change token and Character > Services must learn the new names. Passive trees reset once,
for free, at the migration.

## Technical plan

- **Vocations** (`data/XML/vocations.xml`):
  - 4 base + 8 ascended (+ the Necromancer later).
  - The engine supports one promotion per vocation, so the A/B choice is made by script at an ascension NPC
    or shrine.
  - The client gets the names through `client/base-patches/0016-chaos-vocation-ids.patch`.
- **Engine gaps, all scripted:**
  - dual wield: off-hand strike on weapon hits, through the existing `weapon_styles.lua` hook
  - stealth: a condition, plus a monster target-drop when the player is in stealth; broken on attack or when
    hit
  - shurikens: a throwing weapon in `items.xml`, using generated sprites
  - pets and summons: capped summons; their damage counts for the owner
  - counter/parry: an `onHealthChange` window after the stance spell
- **Content per class:**
  - spells (`server/data/spells/chaos/<class>/`)
  - a passive tree (`game_passivetree`, `passivetree_data.lua`)
  - generated spell icons and effects (class signature effects: one look per line, server/README.md "Class signature
    effects"; pair things_custom22, behind `ChaosClassFx.PAIR22_FX`)
  - outfits: a class look per class, male and female (October 2026: donor library art and free looks of the pair, look types
    2039-2081 of things_custom10b, no stock art; list in `class_looks_core.lua`, sources in
    `client/tools/outfit_art/class_looks_sources.csv`, client/MANIFEST.md "Class looks pair"). Worn with both addons
    (addons 3); the character owns both addons of each class look it is given, and no other outfit's addons. Six looks
    changed with the pair 19 switch (`ChaosClassLooks.PAIR19_LOOKS`, on since 2026-10-12: things_custom19 is live)
    and six more with the pair 20 switch (`ChaosClassLooks.PAIR20_LOOKS`, on since 2026-10-12: things_custom20 is live
    at windows-assets 77b9cc9b; server/README.md "Class looks"). Looks per class (male / female look type; "before" =
    things_custom18, "pair 19 / 20" = live now):

    | Line | Class (id) | Before | Pair 19 / 20 (live) |
    |---|---|---|---|
    | Warrior | Warrior (4) | 2073 / 2074 | kept |
    | | Juggernaut (8) | 2039 / 2040 | 2161 / 2162: gilded plate, tower shield (donor D 997 / 998) |
    | | Berserker (14) | 2075 / 2076 | kept |
    | Ranger | Ranger (3) | 2078 / 2079 | 2163 / 2164: hooded archer (donor H 246 / 247) |
    | | Deadeye (7) | 2045 / 2046 | kept |
    | | Beastmaster (15) | 2047 / 2048 | 2165 / 2166: fur cloak (donor D 166 / 167) |
    | Mystic | Mystic (1) | 2060 / 2061 | kept |
    | | Elementalist (5) | 2062 / 2063 | kept |
    | | Illusionist (10) | 2049 / 2050 | kept |
    | Thief | Thief (11) | 2051 / 2052 | 2175 / 2176: hooded rogue, twin daggers (pair 20, donor D 521 / 522) |
    | | Ninja (12) | 2069 / 2070 | 2177 / 2178: black shinobi, katana (pair 20, donor D 789 / 790) |
    | | Samurai (13) | 2071 / 2072 | kept |
    | Monk | Monk (17) | 2080 / 2081 | kept |
    | | Shadowfist (18) | 2053 / 2054 | 2169 / 2170: claws, violet glow (donor D 1057 / 1058) |
    | | Iron Sage (19) | 2055 / 2056 | kept |
    | Necromancer | Necromancer (20) | 2044 / 2064 | 2183 / 2184: blood hood or witch hat, blood orb, skull (pair 20, D 856 / 857, composed) |
    | | Lich (21) | 2059 (one look) | 2173 / 2174: skeletal lord, skull cape, bone sceptre (pair 20, donor D 219 / 220) |
    | | Bone Lord (22) | 2065 / 2066 | 2167 / 2168: bone wings, skull rack (donor D 508 / 509) |
    | Templar | Templar (23) | 2067 / 2068 | 2179 / 2180: gilded holy knight, kite shield (pair 20, donor D 609 / 610) |
    | | Inquisitor (24) | 2077 (one look) | 2181 / 2182: witch-hunter hat, rapier, holy sceptre (pair 20, D 419 / 420, composed) |
    | | Sentinel (25) | 2042 / 2041 | 2171 / 2172: holy orbs, tower shield (donor D 992 / 993) |

    A replaced look stays owned and wearable as "<class> Class (old)". A character wearing one gets the new look at its
    next login.

    The Lich and the Inquisitor now have a look per sex; a character in the old one look gets the new look of its sex.
  - starting gear and a new-player kit: done in `newplayer_config.lua`, keyed by these class ids. A new class adds a row there or
    calls `ChaosNewPlayer.setKit(name, def, {ids})`; `ChaosNewPlayer.kitFor(vocationId)` returns a class's kit (own row, then its
    base class, then `default`). See server/README.md "New players".
- **Balance:** measure every class with the dummy harness at levels 300 and 1000, like the current tables in
  `server/data/spells/README.md`.

## Implementation status

### Phase 1 (done): class framework and the Thief line

- **Vocations** (`server/data/XML/chaos_vocations.xml`, installed by `server/tools/add_vocations.py DATA_DIR [--dry-run]`):

  | id | Name | from | client byte | hp / mana / cap per level | attackspeed | base speed | melee / dist damage |
  |---|---|---|---|---|---|---|---|
  | 11 | Thief | 11 | 6 | 12 / 10 / 22 | 1000 (O429; 1500, 1600) | 230 | 1.2 |
  | 12 | Ninja | 11 | 16 | 12 / 10 / 22 | 900 (O429; 1300, 1400) | 232 | 1.2 |
  | 13 | Samurai | 11 | 26 | 13 / 9 / 24 (defense / armor 1.1) | 1150 (O429; 1700, 1800) | 230 | 1.3 |

  Attack speed since 2026-10-23 (owner: the Thief attacks faster than the other classes, tied with the Monk): Thief = Monk,
  Ninja = Shadowfist, Samurai = Iron Sage. **O429 (owner 2026-11-06, lower the base intervals): Shadowfist and Ninja 900 ms, Monk
  and Thief 1000, Iron Sage and Samurai 1150, every other class 1300 (was 1300 / 1500 / 1700 / 2000); a typical build swings
  1.3 - 1.9 times a second, a min-maxed one reaches the 3 per second floor in every class; the hit keeps its full damage, so the
  auto attack's damage per second rises (server/README.md "Attack speed cap" has the table); skill training is held at its old
  speed (`attack_pace.lua`).** The weapon hits of the three are cut by a fixed ratio (`Chaos.classes.attackSpeed`, now / was of
  the 2026-10-23 tie: 15/16, 13/14, 17/18).
  A Thief with a dagger in each hand also gives up the share the off-hand strike adds (main hit x 1 / 1.5 with equal daggers).
  The Thief's starting kit is two daggers (main hand and shield hand); a Thief made before gets the second dagger once at login
  (`Chaos.storage.offhandGranted`, 7100204). Daggers by band: server/README.md "Thief daggers".

  Skills: the three melee skills (sword, club, axe) 1.1 (like the Knight's swords; one melee skill since 2026-10-17), distance 1.2, magic level 2.0. The tool also adds the line to the
  vocation lists of one-handed swords and throwing weapons (`weapons.xml`, hand equip in `movements.xml`) and to everything else the
  Paladin may wear. `server/src-patches/0002` scales a weapon's own attack speed by the vocation's (x attackspeed / 2000), so the line
  stays fast with high-level weapons, and lets a Ninja hold a one-handed sword in the shield hand.
- **Ascension** (`server/data/scripts/chaos/ascension.lua`, rules in `classes.lua`, numbers in `Chaos.classes.ascension`):
  the Ascendant Oracle, level 100+, in a protection zone, out of combat. It sets the vocation directly (the engine's single
  promotion per vocation is not used), recounts health / mana / capacity and resends the vocation to the client (no relog). Final:
  the Ascendant Oracle refuses an ascended character; only the store's Vocation Change (`Character > Services ninja|samurai`) changes it. The table
  `Chaos.classes.ascension.choices` is keyed by base vocation, so the other base classes are added there in phase 2.
- **Client** (`client/base-patches/0016-chaos-vocation-ids.patch`): bytes 6 / 16 / 26 become server ids 11 / 12 / 13; Thief, Ninja and
  Samurai are named wherever the client names vocations; the helper treats the line as its class 6.
- **Kit**: 13 spells (ids 236, 238-245, 98 Shadow Mend, the self heal of phase 2b, the area strikes 192 Blade Flurry
  and 193 Iaido Sweep of 2026-10-15, `_blades.lua`, and the Thief's Fan of Knives 136, `_packtools.lua`; `server/data/spells/chaos/thief|ninja|samurai`), evasion, stealth, Poison Blades, scripted dual
  wield, counter stance, Bushido stacks (`server/data/scripts/chaos/thief_combat.lua`). Spells, numbers and the balance measurement
  are in `server/data/spells/README.md` ("Thief line"). The shuriken spells need no star: stackable throwing weapons left the game (owner 2026-10-20, server/README.md "Throwing weapons"),
  the spells use a default attack of 50 (a one-handed distance weapon in hand raises it).
- **Ninja guard** (O367, 2026-11-02): a monster's hit that lands on a Ninja is cut by 10% at level 100, 30% at 300 and 40%
  from 650 (`Chaos.classes.guard`). The Ninja's tree lanes have almost no vitality or physical absorb, so it lived about a
  third of the median class's time in a pack of its hunt. PvE only. server/README.md "Hunt survival by class (O367)".
- **Ranger guard** (O996, 2026-12-12): a monster's hit that lands on a Ranger is cut by 18% at every level
  (`Chaos.classes.guard` `byVocation[3]`). With no shield and no block it healed under the pack's damage at hunts 200, 670
  and 1000 (0.87-0.89) and died in the live tester runs; now 1.06-1.09 there, still under the median class. The Deadeye and
  the Beastmaster are not listed; the Ranger's damage is the same. PvE only. server/README.md "Ranger guard (O996)".
- **Outfits** (look types 1505-1510, from a third donor sprite set, see `server/data/monster/CUSTOM_MONSTERS.md`): Ninja gets
  Shadow Ninja, Crimson Ninja and Masked Ninja (colourable); Samurai gets Oni Samurai, Ronin and Dark Samurai. Ascending gives the
  class's three (since phase 2b the class's stock look is put on instead, see "Class looks"); characters already in the class get them at their next login (look unchanged). They stay
  after a class change. List in `Chaos.classes.outfits` (`chaos_constants.lua`), code in `ascension.lua`
  (`giveClassOutfits`), outfits.xml entries for both sexes by `server/tools/install_outfits.py` (install step `outfits`).
  The Mystic line's donor art outfit 1559 "Archmage" was retired on 2026-10-16. It is not given any more; owners keep it
  as "Archmage (old)", and it is never sold. Its replacement is the pair 29 Archmage (2235 male / 2236 female, our own
  art, both addons given), behind `Chaos.classes.outfitReplacement` (off until pair 29 is live).
  See server/README.md "Class looks".

Limits of phase 1:
- Stealth is scripted: monsters drop the player and cannot attack it while it lasts, but area attacks aimed at someone else still hit
  (and end it). A monster that sees invisible creatures is handled the same way.
- Dual wield needs the engine patch; without it a Ninja fights with one blade and gets no off-hand strike. Both blades' item bonuses
  count. A character that stops being a Ninja keeps a sword already in the shield hand until it moves it (it then cannot put it back).
- The line had no healing spell of its own until Shadow Mend (phase 2b; 2026-10 to 2026-10-21 it cost 2% of the maximum
  mana; since 2026-10-21 a flat 40 mana at every level like every spell, server/README.md "Fixed spell costs": about 28 / 57
  healed per mana at level 300 / 1000; since 2026-10-20 level x 0.5 + magic level x 20 + 5% every 1.5 s, 751 / 1527 per second, server/data/spells/README.md "Healing"). Potions: since the class pass of 2026-10 `add_vocations.py` adds the line (11-13) to
  the Royal Paladin's potion lists (the line wears what the Paladin wears; see "Item, spell and potion lists"); before, the
  strongest potions refused it. The shared Chaos spells (Flickerdash, Banner Call, Soulward, Hunter's
  Instinct) and the stock spells did not list the line either in phase 1; both do now (stock utility spells: see "Item, spell and
  potion lists").
- Spell strikes had a level factor (`Chaos.classes.spellLevelScale`) that stood in for the missing passive tree; dropped with
  the class trees (phase 2b).

### Phase 2a (done): Warrior, Ranger and Mystic on the framework, the migration, Berserker and Beastmaster

- **Vocation ids** (`server/data/XML/chaos_vocations.xml`, installed by `server/tools/add_vocations.py`). Ids that map 1:1 keep their
  number, so items, spells, NPCs, potions and the database keep working; 2, 6 and 9 are retired (gone from `vocations.xml`, their
  characters moved by the migration below). The client byte is the base slot + 10 for the first ascended class, + 20 for the second.

  | id | Class | base (fromvoc) | was | client byte | hp / mana / cap per level | weapon hits | keystone variant |
  |---|---|---|---|---|---|---|---|
  | 4 | Warrior | 4 | Knight | 1 | 15 / 5 / 25 | 1.0 | knight |
  | 8 | Juggernaut | 4 | Elite Knight | 11 | 15 / 5 / 25 | 1.0 | knight |
  | 14 | Berserker | 4 | (new) | 21 | 14 / 6 / 25, defense / armor 0.9 | melee 1.05 | knight |
  | 3 | Ranger | 3 | Paladin | 2 | 10 / 15 / 20 | 1.0 | paladin |
  | 7 | Deadeye | 3 | Royal Paladin | 12 | 10 / 15 / 20 | 1.0 | paladin |
  | 15 | Beastmaster | 3 | (new) | 22 | 11 / 14 / 21 | distance 0.9 | paladin |
  | 1 | Mystic | 1 | Sorcerer | 3 | 5 / 30 / 10 | 1.0 | sorcerer |
  | 5 | Elementalist | 1 | Master Sorcerer | 13 | 5 / 30 / 10 | 1.0 | sorcerer |
  | 10 | Illusionist | 1 | Arch Illusionist | 23 | 6 / 27 / 12 | 1.0 | illusionist |
  | 11 / 12 / 13 | Thief / Ninja / Samurai | 11 | (phase 1) | 6 / 16 / 26 | see phase 1 | | none yet |
  | 2, 6, 9 | retired (Druid, Elder Druid, Illusionist) | | | | | | |

  Not used by the class rework (reserved for parallel work): vocation ids 17-25, client byte slots 7, 8 and 9, spell ids 63-74,
  180-191, 198-199 and 250-253.
- **Item, spell and potion lists** (`add_vocations.py`, once, marked by a comment after the root tag): every `<vocation>` list of the
  stock `spells.xml`, `weapons.xml` and `movements.xml` is rewritten: Knight -> Warrior, Juggernaut, Berserker; Elite Knight ->
  Juggernaut, Berserker; Paladin -> Ranger, Deadeye, Beastmaster; Royal Paladin -> Deadeye, Beastmaster; Sorcerer -> Mystic,
  Elementalist; Master Sorcerer -> Elementalist; Druid -> Mystic, Illusionist; Elder Druid -> Illusionist; Illusionist (old 9) ->
  Mystic, Illusionist; Arch Illusionist -> Illusionist. The Berserker is only added to two-handed swords, axes and clubs among the
  weapons and hand items and never to shields; the Beastmaster only to bows and arrows among weapons, hand items and ammunition.
  (Since "Infinite arrows and quivers", server/README.md, launchers have no ammo type: the tool counts a two-handed distance
  weapon as a bow or crossbow by its missile, and arrows and bolts are gone.)
  Since O175 (2026-10-24) every class drinks every health, mana and spirit potion: `patch_open_potions.py` (install step
  `openpotions`, after this one) removes their vocation lists; only the level gates stay. The berserk and mastermind potions
  keep the lists below. Before O175, in
  `potions.lua`: a potion of the Elite Knight (8) also lists the Berserker (14), one of the Royal Paladin (7) the Beastmaster (15),
  the Thief line (11-13) and the Monk line (17-19), one of either the Templar line (23-25), one of the Elementalist (5) the
  Necromancer line (20-22); the refusal texts name our classes ("Only Warriors and Templars of level 80 or above may drink this
  fluid."). The mastermind potion (`strengthening_potions.lua`, `Player.isMage`: Sorcerer and Druid ids only) also takes the
  Illusionist and the Necromancer line ("Only Mystics and Necromancers ..."). Unit test `server/tests/potions_patch_test.lua`;
  in game: a Ninja, a Necromancer and a Templar drink theirs and are refused the others;
  `lib/core/player.lua`: `Player.isKnight` / `isPaladin` count them too. Weapons without a vocation list stay open to everyone.
  Stock utility spells (`LINE_STOCK_SPELLS`, since 2026-10): the Thief, Monk and Templar lines get what every other class has
  (Lantern, Greater Lantern, Fleetfoot, Bloodtrail, Wraith Step, Ghost Rope, Purge Venom, Wash Taint, Break Glamour); the Thief
  and Monk lines also Galeborne Stride (strong haste), the Monk and Templar lines Staunch Blood (as the Warrior), the Templar
  line Lift Hex (as the Ranger). The Necromancer line already had them all. NPC teachers and the spellbook follow `spells.xml`;
  the client's spell list gets the same ids from `ChaosStockSpellLines` (spelldata.lua). Unit test
  `server/tests/stock_spells_patch_test.lua`; in game a Thief, a Monk and a Templar cast each one (and are refused the others).
- **Ascension**: the Ascendant Oracle (Warrior), `deadeye|beastmaster` (Ranger), `elementalist|illusionist` (Mystic),
  `ninja|samurai` (Thief); level 100, protection zone, out of combat, final. The store's Character > Services takes the new words
  (`warrior|juggernaut|berserker|ranger|deadeye|beastmaster|mystic|elementalist|illusionist|thief|ninja|samurai`; the base word asks
  an ascended character to name the ascended class). The passive tree's keystone variant follows the line
  (`ChaosClasses.keystoneKey`): Warrior line knight, Ranger line paladin, Mystic / Elementalist sorcerer, Illusionist illusionist;
  the druid variants (Overgrowth, Thorns) belonged to no class until 2026-10-12, when they went to the Iron Sage and the Sentinel
  (Phase 2b below). Since phase 2b the Juggernaut, Berserker, Deadeye and Beastmaster have their own variants.
- **Migration** (`server/data/scripts/chaos/class_migration.lua`, rules in `classes.lua`, numbers in `Chaos.classes.migration`):
  at startup, once (server_config `chaos_class_migration` = 1), before anyone can log in, it runs `ChaosClasses.migrationSql`:
  1. `player_storage` 7100202 = the old vocation, for every character of vocations 1-10;
  2. `player_storage` 7100203 = 14 for old Elite Knights, 15 for old Royal Paladins (the free switch);
  3. their passive tree presets are emptied (free reset);
  4. `UPDATE players SET vocation = 1 WHERE vocation = 2`, `= 10 WHERE vocation = 6`, `= 1 WHERE vocation = 9`.
  At the next login health, mana and capacity are recounted from the new gains when they changed (old Druid / Illusionist gains are in
  `oldGains`), and the player gets a message and a popup: what the vocation became, that the tree was reset, the free switch
  (the Ascendant Oracle / the Ascendant Oracle, once, any level, protection zone, out of combat) or, for a base class, the ascension
  words. The store's vocation change spends the free switch. Old Knights / Paladins (unascended) simply choose at the Ascendant Oracle.
- **Kits**: see `server/data/spells/README.md` ("Classes"). New: Berserker Rage (passive), Skyfall Cleave (246), Bloodrage (247);
  Beastmaster companion (War Wolf, else Wolf), Wild Bond (248), Feral Command (249).
- **Client** (`client/base-patches/0016-chaos-vocation-ids.patch`): the class byte maps to the server ids (1/11/21 -> 4/8/14, 2/12/22 ->
  3/7/15, 3/13/23 -> 1/5/10, 6/16/26 -> 11/12/13; the retired druid / illusionist bytes read as Mystic / Illusionist); the names, the
  item / market / wheel mappings, `Creature:isKnight/isPaladin/isSorcerer/isDruid`, and the helper (its class 1 is the Warrior line, 2
  the Ranger line, 3 Mystic / Elementalist, 4 the Illusionist with the druid's heals, 6 the Thief line). `game_chaosspells` adds the
  Mystic / Illusionist / Berserker / Beastmaster to the client's stock spell entries (druid spells -> Mystic, Illusionist; knight
  spells -> Berserker; paladin spells -> Beastmaster) so the spell list matches the server.

Tested on the test server: the migration on 12 characters of the old vocations 1-10 (SQL result checked, storages, trees, the retired
ids), the login popup of an old Elite Knight and of an old (level 150) Illusionist (health 895 / mana 4350 recounted from the Mystic's
gains), the free switch (refused outside a protection zone, refused for another line's class, then Juggernaut -> Berserker), casting
Wild Bond by its words, and the level 1000 sanity measurement in `server/data/spells/README.md`.

### Necromancer (C5, phase B: tested in game)

- **Vocations** (`server/data/XML/chaos_vocations_necro.xml`, installed with the other classes by
  `server/tools/add_vocations.py DATA_DIR`): 20 Necromancer (client byte 7; hp 8 / mana 26 / cap 13), 21 Lich (17; 7 / 28 / 12),
  22 Bone Lord (27; 9 / 24 / 15, defense / armor 1.05). Skills and magic level like the Mystic; the casters' wands, rods,
  gear, stock heals and mana potions (`add_vocations.py`). Locked behind the account's class unlock at level 200 (`class_unlocks.lua`,
  key "necromancer").
- **Ascension**: the Ascendant Oracle (`Chaos.classes.ascension.choices[20]`).
- **Kit**: 13 spells (ids 180-188, the Necromancer's Bone Shrapnel 197 of 2026-10-15 and the three summon spells Raise Bone Warrior 192 / Archer 40 (193 until O254, back on 40 since O350) / Mage 176 of 2026-10-18, `_packtools.lua`; `server/data/spells/chaos/necromancer|lich|bonelord`, helpers `_necro.lua`);
  minions `necro_minions.lua`, curse and bone shield `necromancer_combat.lua`, engine helpers `necro_lib.lua`, pure
  rules `necro_core.lua` (tests `server/tests/necro_test.lua`), numbers `necro_config.lua`; minion monsters
  `server/data/monster/monsters/chaos/necro_*.xml` (looks: skeleton 33, ghost 48, demon skeleton 37). New-player kit: the
  Mystic's (`newplayer_config.lua`).
- **Summon spells** (2026-10-18, support group, all three classes, 4 s cooldown): Raise Bone Warrior (192, `vael oss brak`, level 8, 50 mana; a sturdy melee minion, range 1, physical), Raise Bone Archer (40, `vael oss vex`, level 12, 35 mana; range 5, physical arrows, fragile; **left in O254**, when its id 193 and words `vael oss sag` became the attack spell Splinter Volley; **back since O350** on id 40 with new words) and Raise Bone Mage (176, `vael oss mynd`, level 16, 70 mana; range 4, energy, fragile). Each creates ONE minion next to the caster. **Total cap** (all kinds together: skeletons, shades, the golem and these three): Necromancer 3, Lich 1, Bone Lord 6 (7 from level 400), the passive tree's Legion adds to it. At the cap the next summon of any spell dismisses the OLDEST minion first (a puff, no corpse, no loot), then the new one appears. Raise Dead's own per-kind caps stay; the total wins. Numbers: `necro_config.lua` `minions`.
- **Summons**: capped per class and level, scale with the owner's level and magic level, follow (brought back past
  7 sqm or across floors), rest in protection zones and rise outside, go at logout and death, pushable. They show
  their owner's level after the name and follow a level up while out (the level shown and the maximum health, the
  same share of it kept; hits always use the owner's current numbers). The owner walks through its own minions
  (engine patch 0055; other players and the party are still blocked). The owner and its party never target them:
  the helper drops such a lock and attack next skips them (client base patch 0112). No experience, no loot.
  (server/README.md "Summons: targets, walk-through, levels", 2026-10-21.) Their hits are
  dealt as the owner (full experience, the Chaos loot layer, bounty / leaderboard / hunt credit through the owner);
  the engine alone would credit a summon's share at half experience and skip the rarity loot when a summon lands the
  last hit (`Creature::onGainExperience`, `Monster::dropLoot`).
- **Balance**: planned numbers in `server/data/spells/README.md` ("Necromancer line"); measured in phase B.

Open for the Necromancer:
- Passive tree: done in phase 2b (the class section, keystones Hoarded Souls and Bone Colossus); `levelScale` dropped.
- Effects (our own art, client/MANIFEST.md "Fist weapons and bone effects"): Bone Spear flies as the `bone_spear` missile and
  splinters on the target (`bone_spear` effect), Corpse Explosion and Bone Offering burst with `bone_burst`, Banner of Bones
  (each minion) and Bone Offering (the caster) show `bone_aura`. Ids in `data/lib/chaos_vfx_art.lua`; without that file or
  the new pair the spells fall back to the stock effects as before.
- Minions in the arena, the guild siege and rifts follow those modes' summon rules (not checked).

### Monk (C6, phase B: tested in game)

- **Vocations** (`server/data/XML/chaos_vocations_monk.xml`, installed by `add_vocations.py`):

  | id | Name | from | client byte | hp / mana / cap per level | attackspeed | base speed | fist hits |
  |---|---|---|---|---|---|---|---|
  | 17 | Monk | 17 | 8 | 12 / 10 / 22 | 1000 (O429; 1500) | 230 | x1.2 |
  | 18 | Shadowfist | 17 | 18 | 12 / 10 / 22 | 900 (O429; 1300) | 232 | x1.2 |
  | 19 | Iron Sage | 17 | 28 | 14 / 9 / 25 (defense / armor 1.15) | 1150 (O429; 1700) | 228 | x1.1 |

  Skills: fist fighting and the three melee skills (club, sword, axe) 1.1, distance 1.3, shielding 1.2 (Iron Sage 1.1), magic level 2.0. the Ascendant Oracle
  at level 100. All ids (vocations, client bytes, spells 63-72, storages 7100800-7100809, condition sub ids 71030-71044, opcode 247) are in
  `ChaosMonk.ids` (`server/data/scripts/chaos/monk_chi_core.lua`). Equipment (`add_vocations.py`): every sword, axe and club (staves too) and
  whatever the Ranger may wear, and the fist weapons; the Royal Paladin's potions. New-player kit: light armour and a pair of splinter claws (fist weapon, level 1).
- **Unarmed combat on this engine**: without a weapon the engine hits with fists (`Weapon::useFist`): fist fighting skill, a fixed attack
  value of 7, the vocation's attackspeed (minus the dexterity stat), the usual weapon formula and the fight mode factor, but **not** the
  vocation's meleeDamage multiplier, and there is no "fist" weapon type in the item types. So the Monk's unarmed damage is scripted on the
  weapon hook, without an engine patch: `monk_combat.lua` scales a Monk's fist hit (melee origin, nothing in the hands) by (formula with
  the Monk's fist attack x meleeDamage) / (formula with attack 7). The fist attack grows with level: 40 + level x 0.025, at most 60
  (level 300: 47.5), times the weapon growth a(level) of O472 (x1.31 at 300, x2.41 at 1000, x2.88 from 2000: 62.0 at 300, 144.7 at 1000;
  server/README.md "Weapon growth (O472)"). Fist weapons (`ChaosMonk.cfg.unarmed.fistWeapons`, server/README.md "Fist weapons"): twenty-two hand items of weaponType
  "shield" with an attack, worn in the shield hand by the Monk line only, from level 1 to 2200; their attack replaces the level
  value when higher. Plain tiers (the attack before O472; the installed attack is it times a(level), 46 -> 50 at 150, 65 at 300, 82 at 500, 152 at 1000):
  splinter claws 41 / level 1 (the starter kit), charred hand wraps 42 / 8, rustiron claws 43 / 35,
  ashbound cestus 44 / 60, ashen steel claws 45 / 100, ember knuckles 46 / 150, ossuary gauntlet 50 / 300, cinderforged talons 55 /
  500, gravetooth cestus 61 / 750, emberhide claws 62 / 800, hollowfang katars 63 / 950, voidglass claws 63 / 1000, wardenplate
  gauntlet 64 / 1150, stormforged claws 64 / 1250, wyrmbone claws 65 / 1500, gravewrought claws
  66 / 1800, last-dawn claws 67 / 2200. Uniques: Vigil-Knot Wraps 43 / 14 and Chapel-Iron Knuckles 44 / 26 (leveling, magic), Grasp
  of the Pyre Saint 64 / 650 (legendary), Gravewind Talons 68 / 1400 and Dawnless Gauntlets 70 / 2000 (endgame, rare or better,
  strong monsters), each with Chaos modifiers built in. A plain tier is x1.00 .. x1.12 damage over bare fists (cap 60) at its
  level; the auto attack stays at 53-62% of the Monk's rotation. The fist skill scales the hit like the melee skill does for the
  other classes (`(skill / typical)^0.5`, 0.7 .. 1.0 since O707, was 1.6; 1 at the typical skill). The Monk's attack speed is not changed.
  Staves are
  ordinary weapons (club skill, the two-handed factor of `weapon_styles.lua`, the attack speed patch 0002).
- **Chi**: a player storage (shared by the spells' and the scripts' Lua states) with the time of its last change; gone after 12 s untouched.
  +1 per melee hit (at most one per 2 s), +2 Ashen Fist, +1 Pressure Points; a finisher needs 1 chi and spends all of it, x(0.30 + 0.14 per
  chi) of its 5-chi value. HUD: client module `game_monkchi` (5 pips; extended opcode 247).
- **Kit**: 13 spells (ids 63-72 and the pack strikes of 2026-10-15, `_packtools.lua`: Palm Shockwave 194 for all three, Shadow Ricochet 195, Iron Chain 196; `server/data/spells/chaos/monk|shadowfist|ironsage`, helpers `_monk.lua`), evasion (6% / 8% / 4%, +25% for
  2 s after Mistborne Step), the Shadowfist focus crit, Pressure Points, Chi Ward, Mantra of Stone and the Iron Palm stun in
  `monk_combat.lua`. Spells, numbers and the estimate are in `server/data/spells/README.md` ("Monk line"). Unit tests: `server/tests/monk_test.lua`,
  `server/tests/monk_pvp_stun_test.lua`, `client/overlay/modules/game_monkchi/chimath_test.lua`.
- **Iron Palm on players** (since 2026-10; server/README.md "Iron Palm stun on players"): when the strike's damage lands
  (so every PvP rule applies: zones, party, secure mode, multi-client, arena, siege; the hit fight-locks the Monk and puts
  both in PvP combat, where heals are -30%), the player cannot move, auto attack or cast attack spells and runes for 0.5 s
  + 0.1 s per chi (0.6-1 s); healing and potions still work, a cast-time spell is interrupted. Then 6 s of immunity, and a
  stun within 15 s of the last one lasts half as long, so there are no chain-stuns. Engine features only (movement block,
  no-move, `CONDITION_PACIFIED`), no source patch. Shown as "Stunned!" over the victim, a message to both and the
  **Stunned** / **Stun Immunity** rows of the buff bar and party frames. Tested in game with two characters.

Open for the Monk:
- Balance: measured at level 300 (`server/data/spells/README.md` "Monk line"): the Shadowfist was ~26% above the Ninja on one
  target (the focus crit, 8% per chi, on the auto attack); with 2.5% per chi it is 1078 against the Ninja's 1001 (+8%, a
  burst class's lead). Level 1000 by formula only (~3060 against the Ninja's 2837), not measured yet.
- Passive tree: done in phase 2b (keystones Hundred Hands and, after the role rebalance, Flowing Mercy for the Iron Sage
  healer instead of the proposed Stone Body); the level factor dropped. Since 2026-10-12 the Iron Sage may also take
  Overgrowth on the main tree's Wrath keystone (621; "Phase 2b" below).
- A stun on players: done (see "Iron Palm on players" above).

### Templar (C7, phase B: tested in game)

Holy melee with a party defence aura; the tank-support alternative to the Juggernaut. Ascension with the Ascendant Oracle
at level 100+ (the same rules as the other classes).

(O464, every class: the defence is the player defence layer's, `server/README.md` "Player defence (O464)": four resistances,
armour by hit size, dodge and block for attack hits, spell suppression for spells. The `armor` multiplier of a vocation
(0.9 to 1.15, `vocations.xml`) is not readable from Lua and is not in the armour the layer uses; the class evasion of the
Thief, Ninja, Samurai and Monk lines is one of the dodge sources.)

| id | Name | client byte | hp / mana / cap per level | weapon hits | defense / armor |
|---|---|---|---|---|---|
| 23 | Templar | 9 | 14 / 8 / 25 | 1.0 | 1.05 |
| 24 | Inquisitor | 19 | 13 / 10 / 24 | 1.0 | 1.0 |
| 25 | Sentinel | 29 | 14 / 7 / 25 | 0.9 | 1.15 |

Skills: the three melee skills (sword, club, axe) 1.1 (as the Warrior), fist 1.2, distance 1.4, shielding 1.1, magic level 2.5. Equipment
(`server/data/XML/chaos_vocations_templar.xml`, installed by `add_vocations.py`): one-handed swords and clubs, shields,
everything the Warrior wears; potions of the Elite Knight and the Royal Paladin. New-player kit: the Warrior's.

**Kit** (11 spells, ids 189-191, 198, 199, 250-253 and the pack spells of 2026-10-15, Sanctified Ground 108 for the Templar and Shield Wave 109 for the Sentinel, `_packtools.lua`; numbers in `server/data/spells/README.md`, "Templar line"):
- Passive, all three: **Defence aura**. Every second each Templar-line player covers itself and its party members on its floor
  within range: Templar 4 sqm, -6% damage taken; Inquisitor 3 sqm, -4%; Sentinel 5 sqm, -12% and 0.4% of the maximum health
  regenerated per second. Auras do not stack (the strongest counts). **Radiant Strikes**: every melee weapon hit is followed by a
  holy strike for 15% of it (Inquisitor 25%, Sentinel 10%); monster holy resistances apply.
- Templar (all three): Radiant Smite (holy strike, range 3), Consecration (holy ground for 6 s, heals allies in it), Vow of
  Mending (self heal).
- Inquisitor: Judgement (holy strike; the target takes +20% holy damage from everyone for 8 s), Purging Nova (holy circle of
  3 sqm, heals 10% of the damage dealt, at most 5% max health per cast), Zealotry (20 s: each melee hit adds a stack, +4%
  damage per stack up to +40%, gone 3 s after the last hit; **no spell casts it since O254**, Crusader's Sweep took its id).
- Sentinel: Rebuke (taunt within 4 sqm, 25% slow), Aegis of Faith (with a shield: -40% damage taken for 5 s), Lay on Hands
  (a party member or itself within 5 sqm: 35% of its maximum health + level x 0.3 + magic level x 5; 60 s cooldown), Shield Wave (a
  Radiant Smite on the target and 2x it on everything in the 3 x 3 tiles in front, 2026-10-15).
- Templar only: Sanctified Ground (3 holy pulses around the cast tile: the target a third of a Radiant Smite each, the
  rest of the pack 2.5x it, 2026-10-15).

Files: `templar_aura_core.lua` (every id and number, and the rules: aura, strikes, Judgement, Zealotry, heals; tested in
`server/tests/templar_test.lua`), `templar_combat.lua` (the aura check, onHealthChange), the spells in
`server/data/spells/chaos/templar|inquisitor|sentinel` with `_templar.lua`.

Open for the Templar:
- Passive tree: done in phase 2b (keystones Divine Verdict and Bastion); the level factor dropped. Since 2026-10-12 the
  Sentinel may also take Thorns on the main tree's Resolve keystone (624; "Phase 2b" below).
- Aura status icon: done. A covered player has the buff **"<Templar>'s Aura"** (own aura: "Your Sentinel Aura") on the buff bar
  and under its party frame: stacks = the damage reduction in percent, the tooltip names the Templar, its class, the
  reduction, the Sentinel's regeneration per second and Bastion; the party frame's tooltip lists it by name. Sent only when it
  starts, changes (another Templar's aura, other numbers) or ends (server/README.md "Buff bar"). Tested in game in a party.

### Illusionist healer pass

The owner's call: the Illusionist is the best healer class, plus party attack buffs. Done by adding to its kit, not by cutting
other classes' heals (numbers and the measurement: `server/data/spells/README.md`, "Healing"):
- **Weaver's Grace** (passive): heals the Illusionist casts on another player +16% (+5% until the role rebalance of
  2026-10, which made the Iron Sage the second healer: it keeps the Illusionist at least 12% ahead).
- **Mirror Mend** (spell 96, `saen spek ["Name"]`): the most hurt party member within 7 sqm, and a mirror heal for 25% on the
  next most hurt. **Lucid Reverie** (spell 97, `reth vas spek`): a party heal over time (5 pulses in 10 s).
- **Shared Phantasm** (keystone): party members also heal for 4% of what they deal to the marked enemy; the +12% stays.
- **PvP**: every heal on a player in PvP combat (player damage either way in the last 10 s, a fight lock, an arena match, the
  siege arena) is -30%, for every class, so healers do not make fights endless.
- Measured lead: party healing +32% / +41% (level 300 / 1000) over the next class (the base Mystic) and +58% / +66% over the
  next ascended one (the Lich), single target on another player +22% / +33%. The Sentinel keeps the biggest emergency heal
  (Lay on Hands) and stays a tank-support. Since the role rebalance the Iron Sage is the second healer (1765 / 2525 per second on an
  ally, +20% / +24% over the Mystic; the Illusionist 1985 / 3007, at least 12% ahead of it).
- Open: the Necromancer line has the Mystic's stock heals (Circle of Mending, Kindred Mend, Heartwood Embrace) and is the
  second healer through them; worth a look when that line is balanced.

### Class lock (C8: the account unlock)

The Necromancer, the Monk and the Templar can only be played on an account that has unlocked them. For now the unlock is
free for the account once one of its characters reaches level 200 (since 2026-10-15; before, 500 Chaos Coins in the
store or level 500; the classes are no longer sold, docs/PRICES.md). The owner may change the method
later; it is one table, `ChaosClassUnlocksCore.config` in `server/data/scripts/chaos/class_unlocks_core.lua`:
per class key the vocation ids, `locked`, and the unlock methods (`store`, `level`, `quest`, `achievement`, or a new kind
registered with `registerMethod`), without touching the gate code.

- Unlocks are per account (every character), in the table `chaos_class_unlocks` (`server/sql/chaos_class_unlocks.sql`, also
  created at startup). The engine's account storage was not used: it is kept in memory and written only at server save,
  so a paid unlock could be lost by a crash.
- API (`class_unlocks.lua`, stable): `isUnlocked(player or accountId, classKey)`, `classOfVocation(vocId)`,
  `canUseVocation(player, vocId)` -> ok, message; also `grant`, `revoke`, `isRestricted`, `storeUnlock`.
- Gates: the store's Character > Services and the Ascendant Oracle refuse a locked class (the vocation change token is kept);
  the login check covers everything else (characters made on the website, staff tools): a character on a locked vocation
  logs in, goes to its temple, cannot attack and gains no experience or skills, and a window says how to unlock; the store
  works in that state; the unlock ends the restriction at once. (`login.mode = "kick"` logs it out instead.)
  Staff (group 4+, or account type 5+) is never locked.
- Characters are created on the website: the base server has no account manager and no in-game character creation (the
  engine never inserts into `players`; its login only reads the character list). The website should offer the three classes
  only to accounts with a row in `chaos_class_unlocks`; the login check holds even if it does not.
- Character > Character Info shows the account's state; staff: `/classunlock <character>, <class>[, revoke]`.

### Ascension quest (C9, done)

Ascension is earned through a quest, not claimed with a command. The stock promotion is off: King Ormund and every other
promotion NPC of the base server used to promote premium accounts at level 20 to `Vocation:getPromotion()`, which skipped the
class system and picked one of the two ascended classes more or less at random. `server/tools/patch_promotion.py` (run by
`install_class_ascension.py`) makes them refuse with a line that points to the quest (server/README.md, install step 4b).

Decided defaults (numbers in `server/data/scripts/chaos/ascension_quest_config.lua`):

- **Who**: every base class with ascension choices, at `Chaos.classes.ascension.minLevel` (100). The lines and their two ascended
  classes are read at run time from `Chaos.classes.ascension.choices`, so Warrior, Ranger, Mystic, Thief, Monk, Necromancer and
  Templar all have it, and a new line works without code changes (it gets the default guardian until it has its own entry).
- **The Ascendant Oracle**, an NPC in a stall of the market of the teleport room of the main city (Cinderhold, town 2; `npc.townIds`, `npc_booths_config.lua`), starts and ends it.
  1. **The Calling**: talk to the Oracle ("ascension", "quest"); it describes the two paths of your class.
  2. **Proof of Strength**: 10 points from rare (1) and legendary (3) monsters at your level: the monster's hunting level
     (as the bounty pool estimates it) must be at least 0.6 x your level (a Hydra, 73, counts at level 100; a Dragon, 42, does not).
     Magic monsters, bosses and normal monsters do not count. Progress: Character > Character Info or the Oracle.
  3. **The Trial**: alone in a runtime-built room against your class's guardian, an existing monster look scaled to levels
     100-130 (6000 health at 100, x1.3 at 130 and above; its hits scale the same way), 180 seconds. The guardians and their
     mechanics: Warden of Iron (Warrior: punishes standing still, enrages), Warden of the Hunt (Ranger: hounds, punishes
     standing still), Warden of the Veil (Mystic: marked burning tiles, phantasms), Warden of Shadows (Thief: marked tiles,
     punishes standing still), Warden of the Still Fist (Monk: standing still, marked tiles), Warden of Bones (Necromancer:
     raises skeletons, marked tiles), Warden of Dawn (Templar: marked tiles, enrages). A lethal hit is caught: nobody dies in
     the Trial and nothing is lost. Death, the time limit, leaving or logging out fail the attempt; retry after 10 minutes.
  4. **The Choice**: back at the Oracle, a window lists the two ascended classes with their descriptions, then asks for a
     confirmation. The ascension is `ChaosAscension.ascend` (ascension_quest.lua): the class lock first
     (`ChaosClassUnlocks.canUseVocation`), then the existing vocation change of ascension.lua (health, mana and capacity
     recounted, the vocation resent to the client, dual wield synced). Rewards: the name plate title "Ascended <class>"
     (titles.lua), a toast and a broadcast.
- **the Ascendant Oracle** is staff-only now; players are told to speak with the Ascendant Oracle in the temple. The one free switch of
  migrated Elite Knights / Royal Paladins (the Ascendant Oracle) still works. The store's Vocation Change is unchanged
  (a character it takes back to a base class may choose again at the Oracle).
- **Existing characters**: ascended characters keep their class (and get the title). Staff can restore a character the old
  login bug demoted with `/ascendset <player>, <ascended class>` (same line only; the class lock still applies).
- Tests: `server/tests/ascension_quest_test.lua`. Tested in game: see server/README.md "Ascension quest". The guardian's numbers
  are first estimates, not yet measured against geared characters.

### Phase 2b (done): per-class passive trees (C4)

- **Keystone cap (O447, owner 2026-11-09).** Every keystone below (the 621 / 624 pair, the class section and line keystones,
  the archetype keystones of docs/BUILDS.md) counts toward one limit: a character holds at most 3 keystones. Before this a
  class could take all of its keystones from about level 500. Rules and checks: docs/BUILDS.md "Keystone cap (O447)".
- **Per-class keystone variants** on the two keystone nodes 621 (Wrath) and 624 (Resolve), for the Warrior, Ranger and Mystic lines
  (`ChaosClasses.keystoneKey`): the base classes keep the old pair; each ascended class of the Warrior and Ranger lines swaps the
  keystone that does not fit it:

  | Class | Wrath (621) | Resolve (624) |
  |---|---|---|
  | Warrior | Cleaving Arc | Bulwark |
  | Juggernaut | **Immovable**: 8% less damage taken, 16% below 50% health | Bulwark |
  | Berserker | Cleaving Arc | **Undying Rage**: melee weapon hits heal 4% of the damage, 8% below 50% health |
  | Ranger | Ricochet | Deadeye |
  | Deadeye | **Hunter's Focus**: bow / crossbow hits on one target +4% each, up to +20% | Deadeye |
  | Beastmaster | Ricochet | **Pack Alpha**: companion bites and wolf spells +35% (O332; was bites and Feral Command), companions take 20% less |
  | Mystic, Elementalist | Arcane Echo | Elemental Overload |
  | Illusionist | Shared Phantasm | Inspiring Illusion |
  | Iron Sage (since 2026-10-12) | **Overgrowth**: heals on others heal 10% more over 6 s (3 pulses) | **Piercing Palm** (since 2026-10-20) |
  | Sentinel (since 2026-10-12) | **Radiant Rebuke** (since 2026-10-20) | **Thorns**: melee and ranged attackers take 30% of their hit + 2 x magic level as earth damage |
  | Thief, Ninja, Samurai (2026-10-20) | **Shadow Twin**: weapon hits, 30% for the shadow to strike again 0.3 s later for 60%; you take 6% more damage | **Viper's Verdict**: weapon hits on a poisoned target, 20% for x2; on a target that is not poisoned x0.85 |
  | Necromancer, Lich, Bone Lord (2026-10-20) | **Corpse Detonation**: a monster you or your minions kill explodes for 12% of its maximum health (at most 15 x level) as death on up to 6 within 2 sqm; your and your minions' hits x0.92 | **Reaper's Toll**: your and your minions' hits on a monster at 40% health or less x2, above x0.92 |
  | Monk, Shadowfist (2026-10-20) | **Seventh Palm**: every 5th melee hit (fists or weapon, 4 s) x2.2 and a 50% shockwave on up to 4 next to the target; the other melee hits x0.90 | **Piercing Palm**: melee hits pass through, 70% to the enemy behind the target, 40% to the next; the hit x0.95 |
  | Templar, Inquisitor (2026-10-20) | **Radiant Rebuke**: with a shield, 20% to block a melee/ranged hit; a block sends a holy nova (blocked hit + 4 x magic level, 2 sqm, once a second); weapon hits x0.90 | **Dawnchain**: melee weapon hits chain holy light to 2 more enemies (3 sqm) for 55% and 30%; spells x0.90 |

  Since 2026-10-20 every class may take 621 / 624 (owner: "excellent nodes like Ricochet and Deadeye for all classes";
  server/README.md "Passive tree keystones", numbers `class_keystones_config.lua`, balance `server/data/spells/README.md`
  "Signature keystones of the Thief, Necromancer, Monk and Templar lines"). Before, only the classes above the 2026-10-20
  rows could. The old druid pair (no class's since the class rework) went to the classes it fits (the owner
  approved, 2026-10-12): Overgrowth to the Iron Sage, the second healer, and Thorns to the Sentinel, the tank-support, next to
  the Juggernaut's Bulwark. Each takes only the node of its keystone, in the existing slot: no new node, no tree layout change,
  so the build code format stays, and no character held them before (nothing to refund). Overgrowth is 10% for the Iron Sage
  (30% for the old druid): at 30% the Iron Sage would pass the Illusionist in a group at level 1000. Its pulses are plain
  health, so the healer's bonuses count once (in game they counted again on each pulse: 41% instead of 30%). Computed, not
  measured: `server/data/spells/README.md` "Overgrowth and Thorns for the Iron Sage and the Sentinel".
- **Class sections** for the Thief, Necromancer, Monk and Templar lines (nodes 625-664, top left of the tree; the four lines
  share the place, each player sees only its line's section): a start node of the line, three line nodes (for the base class
  and both ascended classes) and two ascended paths, two notables and a keystone each. A base class sees both paths locked
  ("Requires: Ninja"); after the ascension it may take its own. Six points reach a keystone.

  | Ascended | Notables | Keystone |
  |---|---|---|
  | Ninja | Twin Fangs (the off-hand strike 65% instead of 50%), Fleet Shadow (evasion +4%) | **Living Shadow**: a dodge, or the first hit out of Shadow Veil, opens 4 s of +25% weapon hits and strikes |
  | Samurai (off-tank) | Steel Discipline (health, physical absorb), Iron Parry (Counter Stance answers +50%, the stance +1 s) | **Way of the Blade**: Counter Stance parries every melee hit while it lasts; a hit keeps half of the Bushido stacks |
  | Lich | Spreading Blight (the curse spreads to one more), Lingering Rot (Soul Rot +25%) | **Hoarded Souls**: Soul Hoard +40% per empty shade slot, +15% with the shade out |
  | Bone Lord | Legion (one more skeleton), Banner Bearer (Banner of Bones +45% instead of +30%) | **Bone Colossus**: the Bone Golem hits 60% harder, +50% health |
  | Shadowfist | Precise Strikes (crit), Nerve Strike (Pressure Points 6% a stack) | **Hundred Hands**: focus crits also give a chi (one per second) |
  | Iron Sage (healer) | Healing Hands (healing +8%, health), Deep Mantra (Mantra of Stone -11%) | **Flowing Mercy**: Kindled Breath also heals the next most hurt party member for 40% |
  | Inquisitor | Sacred Fire (holy damage, magic level), Burning Zeal (Radiant Strikes 30%) | **Divine Verdict**: Radiant Strikes judge their target 20% of the time |
  | Sentinel | Steadfast (absorbs), Sanctuary (aura regeneration 0.5%/s) | **Bastion**: aura -16% and 6 sqm; Aegis of Faith covers the party under the aura at half strength (-20%) |

  Line nodes: Thief Light Feet, Venom Craft, Shadow-born; Necromancer Grave Lore, Bone Craft, Dark Pact; Monk Iron Fist, Centered,
  Flowing Chi; Templar Holy Vigor, Shield of Faith, Righteous Arm (plain tree stats).
- **Mastery nodes** (2026-10, nodes 665-668): each class section has one more node above its third line node, for every class
  of the line. It costs a point like any node; the player picks one effect when planning it (free) and can change it later
  for the single-node refund price. Each effect is ordinary tree stats, about one notable's worth:

  | Line | Mastery | Effects |
  |---|---|---|
  | Thief | Shadow Discipline | Keen Edge (crit chance +2, crit amount +5), Light Step (dexterity +3, speed +20), Tough Hide (vitality +4, physical absorb +2), Venom Glands (earth +6, physical +3) |
  | Necromancer | Grave Mastery | Withering Touch (death +6, magic level +1), Ossified Hide (physical absorb +3, vitality +3), Soul Well (spirit +5, death absorb +2) |
  | Monk | Inner Discipline | Iron Knuckles (physical +6, strength +2), Swift Palm (crit chance +2, crit amount +4), Still Water (healing +6, spirit +3), Stone Body (vitality +4, physical absorb +2) |
  | Templar | Sacred Oath | Oath of Flame (holy +6, strength +2), Oath of the Wall (shielding +2, physical absorb +2, all elements absorb +1), Oath of Mercy (healing +6, vitality +3) |

  Since O449 (2026-11-10) the Warrior, Ranger and Mystic lines have a section and a mastery too (nodes 673-705, below).
  Since O451 (2026-11-10) each mastery also offers two or three **spell modifier** effects, appended after the ones above
  (position 5 to 7, or 4 to 6 for the Necromancer and Templar). A spell modifier gives one spell that the three classes of the
  line cast a free support effect, a Common rune a little weaker, no socket (docs/BUILDS.md "Spell modifier masteries (O451)").
  Effect ids: Warrior (703) Gore Fork, Echoing Slam, Wide Cry; Ranger (704) Splintering Spear, Hallowed Ground, Hunter's Mark;
  Mystic (705) Crimson Fork, Storm Rupture; Thief (665) Twin Toss, Wide Smoke, Echoing Flurry; Necromancer (666) Cursed Marrow,
  Grave Wail, Splintered Rot; Monk (667) Wide Mist, Splitting Palm, Quick Heel; Templar (668) Echoing Ground, Marked Cut, Bell of Dawn.
  Rules and saved data: server/README.md "Passive tree planner and mastery nodes". Measured 2026-10-12 (`server/data/spells/README.md` "Line keystones,
  masteries and weapons measured in game"): each damage choice adds 2-4% to its own damage type (Venom Glands earth
  +5.3%, Withering Touch death +3.9%, Iron Knuckles physical +3.9%, Oath of Flame holy +3.8%; the crit choices about +1%),
  a build 1-3%, below the spread of a rotation run. Light Step's dexterity was over the cap of a typical Thief build at
  level 300 (only its speed counted there); since the attribute caps went up (2026-10-22: dexterity cap 80, the points past
  20 at 1/15 of an old point) it adds about 0.2% to weapon hits there.
- **Class sections for every line (O449, 2026-11-10): 21 of 21 classes.** The Warrior, Ranger and Mystic lines had none; nine
  classes (Warrior, Juggernaut, Berserker, Ranger, Deadeye, Beastmaster, Mystic, Elementalist, Illusionist) had no start node, no
  ascension path and no mastery. Now each line has what the four others have, in the same place and shape: a start node (nodes
  673, 683, 693), three line nodes, two ascended paths of two notables and a keystone each, one mastery (703, 704, 705). Six
  keystones, each with a price; the notables, line nodes and masteries are plain tree stats, at or below the median of the
  nodes of the same kind in the four older sections (line nodes 7, plain notables 8, mastery effects 7, the sum of the stat
  values). The base class sees both paths locked and takes its own after the ascension. Mystic and Elementalist share the main
  tree stats (one variant key); they differ in their sections: the Elementalist has a path, the Mystic none.

  | Ascended | Notables | Keystone |
  |---|---|---|
  | Juggernaut | Anvil of Patience (vitality +5, physical absorb +2), Rampart (shielding +3, all absorb +1) | **Unbroken Line**: with a shield, melee and ranged hits taken deal 2% less for each enemy next to you (4 at most, 8%); your weapon hits deal 5% less |
  | Berserker | Rending Strikes (physical +6, strength +2), Ragged Edge (crit chance +1, crit amount +6) | **Open Veins**: two-handed melee weapon hits make the target bleed for 50% of the hit over 4 s; those hits deal 8% less |
  | Deadeye | Long Sight (distance +3, dexterity +2), Dead Aim (crit chance +2, crit amount +6) | **Lone Mark**: bow and crossbow hits on a target with no other enemy within 2 sqm deal 12% more, with another enemy there 8% less |
  | Beastmaster | Pack Instinct (vitality +4, spirit +3), Alpha's Bite (physical +6, spirit +2) | **Wolfbond**: the companions' bites and the wolf spells deal 20% more (with Pack Alpha's 35%: x1.62); your own bow and crossbow hits deal 8% less |
  | Elementalist | Prismatic Mind (all elements +3, magic level +2), Tempest Veins (crit chance +1, crit amount +6) | **Convergence**: elemental spell hits on a target with 2 or more other enemies within 2 sqm deal 12% more, on a target with none 7% less |
  | Illusionist | Veilweaver (healing +6, spirit +2), Mirror Mind (intelligence +3, magic level +2) | **Phantom Double**: a spell hit has a 20% chance to be struck again 0.4 s later by your double for 60% of the hit (once a second); your spell hits deal 5% less |

  Line nodes: Warrior Hardened Sinew, Battle-Scarred, Ironbound Grip; Ranger Lightfoot Stride, Seasoned Shafts, Hawk's Patience;
  Mystic Arcane Study, Prismatic Veins, Quiet Reservoir (plain tree stats). Masteries:

  | Line | Mastery | Effects |
  |---|---|---|
  | Warrior | Warbound Discipline (703) | Hammerfall (physical +6, strength +1), Tempered Hide (vitality +4, physical absorb +2), Cruel Edge (crit chance +2, crit amount +4), Shield Drill (shielding +2, physical absorb +2) |
  | Ranger | Hunter's Discipline (704) | Steady Aim (crit chance +2, crit amount +5), Fleet Foot (dexterity +3, speed +20), Forest Hide (vitality +4, physical absorb +2), Hard Tips (physical +5, dexterity +2) |
  | Mystic | Arcane Discipline (705) | Pyre Touch (fire +6, magic level +1), Frost Touch (ice +6, magic level +1), Storm Touch (energy +6, magic level +1), Still Mind (healing +5, spirit +2) |

  Every keystone is a thin combination of hooks that exist: a damage factor that depends on what stands near the target or the
  player (Immovable, Hunter's Focus), Barbed Quiver's bleed, Shadow Twin's second strike, Pack Alpha's wolf factor. They count
  toward the cap of 3 keystones (44 keystones in the tree after O449, 14 of them in class sections; 47 since O450, which
  added three more that belong to no section: Momentum for the Ranger, Thief and Monk lines, Attunement for the Mystic,
  Necromancer and Templar lines, Open Wounds for the Monk and Templar lines, docs/BUILDS.md "Round 4 keystones (O450)"). No node, keystone or number that
  existed changed and no id was reused, so no saved tree or build code is touched. Numbers: `section_keystones_config.lua`
  (Wolfbond: `class_tree.lua`), computed, not measured in game: `server/data/spells/README.md` "Class sections of the Warrior,
  Ranger and Mystic lines (O449)". Rules, tests and what the models read: server/README.md "Passive tree: class sections of the
  Warrior, Ranger and Mystic lines (O449)".
- **Line keystones** (2026-10): the Thief, Necromancer, Monk and Templar lines had one keystone per ascended class (in the
  section) and none for the base class, the other three lines two. Each of these lines now has a second keystone for
  another play style, for the base class and both ascended classes, on a converted mythic leaf of the main tree (18-21
  nodes from the start). Each has a price:

  | Line | Keystone (node) | Play style | Gain | Price |
  |---|---|---|---|---|
  | Thief | **Blackblood Creed** (383) | poisoner | every attack poisons, auto attacks and spells (Poison Blades without the buff), the poison +30% (+60% until 2026-10-12) | evasion halved |
  | Necromancer | **Covenant of the Grave** (369) | minion master | minions +50% damage (Bone Lord +20% since 2026-10-12) and +50% health | the own spells -25% |
  | Monk | **Scarred Discipline** (390) | brawler who takes the hits | a hit taken gives a chi (one every 2 s); -10% damage taken at 3+ chi | no evasion at all |
  | Templar | **Penitent's Wrath** (376) | retaliation | a melee / ranged hit taken is answered with a holy strike: 40% of it + 4 x magic level (one every 0.5 s) | the defence aura's reduction halved, for the party too |

  The nodes were wisdom +10, spirit +10, healing +5% and life leech 5 / 7; a character that held one gets it refunded once,
  for free, at the next login. Numbers: `server/data/spells/README.md` "Line keystones and the path notables" (computed)
  and "Line keystones, masteries and weapons measured in game" (measured 2026-10-12, level 300 / 1000, on one build with
  and without the keystone, 1 target):

  | Keystone | Class | Computed | Measured | Note |
  |---|---|---|---|---|
  | Blackblood Creed | Thief | +6% / +6% | poison +8.9% / +14.5% (total +3.7% / +7.1%) | level 1000 over the computed value |
  | | Ninja | +5% / +5% | poison +5.3% / +11.2% (total -0.8% / +11.8%) | level 1000: 4566, level with the Deadeye |
  | | Samurai | +5% / +5% | poison +7.2% / +11.9% (total +8.5% / +5.2%) | |
  | Covenant of the Grave | Necromancer | +8% / +11% | +13% / +15% (5 targets +1% / +8%) | level 300: 1246, level with the Deadeye |
  | | Lich | -10% / -8% | -12% / -10% (5 targets -18% / -20%) | as intended: not a Lich keystone |
  | | Bone Lord | +2.5% / +8% (5 targets +18%) | **+20% / +23%** (5 targets +17% / +23%) | ahead of the Deadeye (1603 / 5113); area within 6% of the Elementalist |
  | Scarred Discipline | Monk line | unchanged on dummies | -1% / +8% (spread) | in game: a chi every 2 s of hits, -10% taken at 3+ chi, no dodge |
  | Penitent's Wrath | Templar line | unchanged on dummies | +5% / +1% (spread) | in game: 600 holy per 922 taken (magic level 30), own aura 4% -> 2% |

  Done 2026-10-12 (owner approved; computed, not measured in game; `server/data/spells/README.md` "Class order fixes"):
  Covenant minion hits +20% for the Bone Lord (Necromancer and Lich +50%), Blackblood Creed's poison +60% -> +30%, and
  the level 300 class factor of the Necromancer 1.0 -> 0.93 and the Bone Lord 0.75 -> 0.63. The keystone alone could
  not fix level 300: the path build to Covenant, without it, was already level with the Deadeye. After (computed,
  level 300 / 1000, 1 target):

  | Keystone | Class | Before (measured) | After (computed) | Deadeye ahead (after) | After, measured in game 2026-10-13 (two samples where near a limit) |
  |---|---|---|---|---|---|
  | Blackblood Creed | Thief | poison +8.9% / +14.5% | poison +5.8% / +8.9% (914 / 2873) | | 891 / 2578 (**flag**: -10.3% at 1000; Deadeye +43% / +81%) |
  | | Ninja | poison +5.3% / +11.2% (1107 / 4566) | poison +3.4% / +7.1% (1154 / 4374) | +9.0% / +8.2% | 1083, 1123 / 4327, 3948 (Deadeye +15% / +13%) |
  | | Samurai | poison +7.2% / +11.9% | poison +4.8% / +7.2% (701 / 2601) | | 654 / 2218 (**flag**: -14.7% at 1000; Deadeye +94% / +111%) |
  | Covenant of the Grave | Necromancer | 1246 / 3105 | 1156 / 3103 | +8.8% / +52% | 1158, 1150 / 2970, 2952 (Deadeye +10% / +58%) |
  | | Bone Lord | 1603 / 5113 (5 targets 3186 / 10287) | 1147 / 4327 (5 targets 2295 / 8705) | +9.6% / +9.4% (Elementalist +47% / +25%) | 1162, 1177 / 4190, 4227 (5 targets 2318 / 8303, 8159; Deadeye +8.6% / +11%, Elementalist +51% / +34%) |

  Measured in game 2026-10-13 (`server/data/spells/README.md` "Class order fixes", the end of the section): every row
  within 10% of the computed one but the Thief and the Samurai with the Creed at level 1000, below it; the class order
  holds. Proposed for the two flags: no number change (far behind the Deadeye); the measured values become their
  reference. The Mystic at level 1000 with the fixed kit: 2455 / 2605 (C4 table 2439).

  The Mystic at level 1000 (1701-1824 measured against 2439) was the test kit: the character had lost levels and the
  kit picked the level 300 wand. No game change; the C4 numbers stand.
- **Path notables** (2026-10): 27 small nodes in runs of three or more along the paths became notables with their own name
  (old stats plus a modest premium, same ids and links): server/README.md "Passive tree notables on the paths".
- **Points** are unchanged (1 per 4 levels: 73 at level 300, 248 at level 1000); every class can hold more than 600 nodes, so
  the tree still cannot be completed. The Paragon track and the Vocation Trials nodes are separate bonus channels and unchanged.
- **Save data**: no node id changed (the new nodes are 625-664). At login every preset loses, for free and with a message, the
  nodes the class may not hold (another line's section, 621 / 624 for the four new lines but the Iron Sage's 621 and the
  Sentinel's 624), unknown ids and the nodes only connected
  through them (`ChaosClassTree.sanitize`). Build codes refuse nodes of another class. Nodes whose meaning changed (the four
  line keystones of 2026-10) are refunded once for every character (`passivetree_config.lua` `reworked`); build codes made
  before them (versions 1 and 2) leave them out.
- **Code**: numbers and flags in `server/data/scripts/chaos/class_tree.lua` (a storage bit per flag, read by the scripts and the
  spells); effects in `passivetree_keystones.lua` (Juggernaut, Berserker, Deadeye), `beastmaster.lua` / `classes.lua` (Pack
  Alpha), `thief_combat.lua` / `classes.lua`, `necro_core.lua` / `necro_lib.lua` / `necro_minions.lua` and the Lich spells,
  `monk_combat.lua` / `monk_chi_core.lua` and the Iron Sage spells, `templar_combat.lua` / `templar_aura_core.lua`. Client:
  `game_passivetree` (class sections, locked nodes, the class texts of "Info & Bonuses" per class), icons by
  `client/tools/gen_keystone_icons.py`. Tests: `server/tests/class_tree_test.lua`. server/README.md "Passive tree: class sections".
- **Balance**: see "Balance with the trees" below.
- **Role rebalance** (2026-10-10, the owner): the Iron Sage path became a healer path (Healing Hands, Deep Mantra, Flowing Mercy) and
  the Samurai path a duelist off-tank path (Steel Discipline, Iron Parry, Way of the Blade: the stance parries every melee hit).

### Build archetypes (2026-10-12)

The owner asked for the genre's most played build styles, at least two per class line. Twelve keystones on converted
small leaves of the main tree (refunded once), twelve uniques that push them, two summons. The guide per line is
docs/BUILDS.md; rules server/README.md "Build archetypes"; computed numbers server/data/spells/README.md "Build
archetypes" (not measured in game). Each line now has at least two archetypes, each playable with the base class:

| Line | Archetypes (new in bold) |
|---|---|
| Warrior | **Pyre Walker** (Pyre Oath, Juggernaut), **Bloodsworn Reaver** (Sanguine Covenant, Berserker), **Iron Bastion** (Thornbound Oath, Juggernaut), two-handed cleaver |
| Ranger | **Stormquiver** (Stormstring, Deadeye), marked crossbow, pack hunter |
| Mystic | **Rime Orb** (Winter's Lattice), **Effigy Caller** (Effigy Covenant), **Ember Brand** (Sigil of Cinders; all Elementalist), healer and support |
| Thief | **Plaguebearer** (Contagion Rite with Blackblood Creed), **Twin-Fang Cascade** (Cascade Edge, Ninja), duelist |
| Necromancer | bone army, **Grave Effigies** (Effigy Covenant or Winter's Lattice), rot curser |
| Monk | **Storm Palm** (Aether Edge, Shadowfist), **Hundred-Fist Cascade** (Cascade Edge), chi healer |
| Templar | **Reliquary Keeper** (Reliquary Vow, Sentinel), **Ember Brand** (Sigil of Cinders, Inquisitor), **Iron Pilgrim** (Open Hand Creed), holy area |

The role order holds: the Deadeye stays the best single target, the Elementalist the best area (its own archetypes
add at most +10%), the Juggernaut the tankiest.

### Build archetypes, second round (2026-10-12)

The three families left out at first: snares (traps and mines), vigils (auras that reserve mana) and a life on the
energy shield alone. Four more keystones on the ends of the four other elemental clusters (96, 99, 102, 105; refunded
once, build code format 5), six uniques, seven spells (Snare Trap, Seeker Mine, Detonate Mines for the Ranger and
Thief lines; four vigils for every class). The mines left the Ranger line in the spell cap and came back to the Ranger and
Deadeye on 2026-11-09 (O455); the measured mine numbers of the Mine-layer rows predate the cap. Guide docs/BUILDS.md; rules server/README.md "Build archetypes", "Snares",
"Vigils"; computed numbers server/data/spells/README.md "Snares, vigils and Hollow Vessel", measured in game
2026-10-13 in "Snares, vigils and Hollow Vessel measured in game".

| Line | New options |
|---|---|
| Warrior | **Tithebound** (Iron Tithe: vigils on health, Berserker) |
| Ranger | **Trapper** and **Mine-layer** (Snarewright's Creed, Deadeye) |
| Mystic | **Choir Herald** (Covenant of Vigils, Illusionist), **Hollow Caster** (Hollow Vessel, Elementalist) |
| Thief | **Mine-layer** (Snarewright's Creed, Ninja), Trapper |
| Necromancer | **Choir Herald** (Bone Lord), **Hollow Caster** (Lich) |
| Monk | **Hollow Palm** (Hollow Vessel with Aether Edge, Shadowfist), **Tithebound** |
| Templar | **Choir Herald** (Sentinel), **Tithebound** (Inquisitor), Hollow Vessel |

The role order holds: the Deadeye and the Elementalist stay the leaders, the Illusionist and the Iron Sage stay the
healers. Measured in game (2026-10-13) the snares passed the Elementalist in area, so the snare hit was halved; the
snare rows are computed again (the best, a Mine-layer Deadeye, now -43% in area on the computed rows and about -3% /
-18% at level 300 / 1000 when the halving is applied to the measured snare share; measured again after the halving:
the Mine-layer Deadeye 3372 in area at level 300, the Mine-layer Ranger 10536 at level 1000, just under the
Elementalist's 3496 / 10837-11275). **Owner decision 2026-11-09: the Hollow Palm stays as it is.** Measured: the Hollow Palm with the Aetherbound Plate deals
5342 on one target at level 1000, 14% over the Deadeye's 4670-4685 (computed 4367). O452 changed Aether Edge only
for a holder without Hollow Vessel. The vigils, Iron Tithe and Hollow
Vessel's shield, recharge and immunities measured as written.

### Balance with the trees

Every class measured the same way at levels 300 and 1000 with a tree build (`server/data/spells/README.md` "Classes with the
passive trees"). The level factors that stood in for the tree are dropped; the four new lines' damage is scaled by a per-class
factor (`ChaosClassTree.classDamage`, level 300 to 1000). The owner's targets (2026-10-11): the Deadeye and the Elementalist at
least 8-10% ahead of the next class, met by trimming the classes right behind (Ninja 0.45 / 0.57, Shadowfist 0.49 / 0.69, Lich
0.50 / 0.57, Bone Lord 0.75 / 0.61, Inquisitor 0.65 / 0.58, Berserker 0.78 / 1.0, Ranger and Beastmaster 1.0 / 0.95; level 300 /
1000), not by raising the leaders. 2026-10-12, after the keystone check: Necromancer 1.0 -> 0.93 and Bone Lord 0.75 -> 0.63
at level 300 (Covenant path builds; "Line keystones" above). Result (level 300 / 1000): Deadeye the best single target (1312 / 4571; Shadowfist -10% / -19%,
Lich -11% / -12%, Bone Lord -12% / -10%, Ninja -15% / -22%); Elementalist the best area (3442 / 11004; Berserker -15% / -25%,
Beastmaster -44% / -16%); Illusionist the best healer (1985 / 3007 per second on an ally), Iron Sage the second (1765 / 2525,
+20% / +24% over the Mystic's 1473 / 2039; group +20% / +22%); Samurai a bit under the Juggernaut's damage with off-tank toughness
(about 15.4 effective health per level, Sentinel 17.3, Juggernaut 19.6). Table: `server/data/spells/README.md` "Classes with the
passive trees"; the harness spread is about +-5% per run, so the leads are on means of several runs.
The factors above are the state of 2026-10-12; the class identity pass of 2026-10-28 moved most of them ("Class identity (2026-10-28)" below).

### Pack cleave (2026-10-14, pack combat)

Owner request: players kill packs, not one monster at a time, and the classes stay within reason. The classes with
little area damage (C4 area share under ~30%) get a PvE cleave (`pace_config.lua` `cleave`; server/README.md "Pack combat
(pace)"): a direct hit on a hunting monster also hits the nearest monsters within 1 sqm of it for a share. Thief, Samurai,
Necromancer 25% to 3 monsters; Monk, Iron Sage 20% to 3; Deadeye, Shadowfist 20% to 2; Ninja 15% to 2. Never bosses,
players or summons, no cleave from a cleave, not in the instanced modes (rifts, tower, Descent, arena). Experience per
hour against the median class (pack model, 300 / 800 / 1000): the slowest classes now 0.78-0.90 (were 0.36-0.50); the
strongest area classes (Elementalist, Mystic, Berserker, Beastmaster) stay at 1.3-1.6 (open: owner decision).

Second pass (2026-10-15, owner: every class must farm packs comfortably; RNG and min-maxing decide the top; the top
pack class keeps what it has, every other class is raised to about 0.92 of it; the classes that needed a large cleave
get pack tools of their lore instead): the Thief line's area strikes Blade Flurry (all three, every monster within 2 sqm)
and Iaido Sweep (Samurai), and the pack tools (`_packtools.lua`): Fan of Knives (Thief), Palm Shockwave (Monk line),
Shadow Ricochet (Shadowfist), Iron Chain (Iron Sage), Bone Shrapnel (Necromancer), Sanctified Ground (Templar), Shield
Wave (Sentinel). Each hits its target like the filler it replaces (a boss takes no more) and the rest of the pack 1-2.5x
that; players never take the pack share. Every class but the Elementalist cleaves to 4 monsters, the share growing from
level 300 to 1000: Juggernaut 15-26%, Deadeye 28-21%, Ranger 23-20%, Samurai 17-19%, Illusionist 12-17%, Shadowfist 16%,
Templar 3-16%, Sentinel 6-16%, Iron Sage 11-15%, Necromancer 2-14%, Inquisitor 8-13%, Monk 6-12%, Thief 10-11%, Warrior
6-11%, Ninja 12-6%, Lich 10-7%, Bone Lord 6%, Beastmaster 9-0%, Berserker 0-3%, Mystic 0-2%; a summon's hits cleave by
its master's class. Experience per hour in packs (`server/tools/pack_model.py`): every class 0.93-0.96 of the
Elementalist at 300, 800 and 1000 (was 0.47-1.00); leveling 1-1000 of the median class 169 h -> 132 h. Single-target and
PvP damage unchanged (the cleave never hits a boss or a player; the new spells hit a lone target like the filler).
Table: `server/data/spells/README.md` "Pack farming for every class".
The cleave shares above are the state of 2026-10-15; the class identity pass (2026-10-28) changed every one of them: "Class
identity (2026-10-28)" below.

### Class DPS balance (O430, 2026-11-06)

The measured DPS of all 21 classes (levels 100, 500, 1000) put classes from -77% (Sentinel) to +188% (Deadeye) of the level median, so
the identity pass below no longer holds as written: the strengths stay (area casters on a pack, the Deadeye and the Ranger on one
target, the Beastmaster's wolves, the Necromancer's minions) but inside +-25% of the median, on 1 target and on 5 targets. The
helper casts every spell of its rotation on a boss, `classDamage` and the new extra target factor were retuned per class, the
Beastmaster's bite follows its owner's level. `server/data/spells/README.md` "Class DPS balance (O430)" has the cause and the numbers
of each class, `server/tools/class_dps_model.py --check` holds the band. Not measured after the change.

O444 (2026-11-09): `boss_model.py`, `pack_model.py` and `tower_model.py` took their class damage from a table of their own (the C4
measurement of 2026-10-11 times the class identity pass below), which put the Sentinel at 1.80 of the Deadeye on a boss while
`class_dps_model.py` has it at -14% of the median on 1 target. They read `class_dps_model.py` now. The identity bands below (boss damage
against the Deadeye, kills per hour against the median class of before the pass, the Deadeye and the Elementalist 8% ahead) are gone:
`boss_balance_config.lua` holds every class within +-25% of the level median on a boss and on packs. The final table below is the
identity pass as it was, in the C4 frame (`pack_model.py --frames` prints that frame next to today's numbers).

### Class identity (2026-10-28)

Owner approved: every class has a clear strength and a real weakness. Until now every class farmed packs at about 1.00 of the
median class (the Elementalist 1.07) while the boss ratios against the Deadeye ran from 0.43 to 1.00, so a burst class paid
twice: the slowest on a boss and no faster in a pack. Now the pack rate and the boss damage trade against each other by role.
Computed, not measured in game: `server/tools/pack_model.py` and `server/tools/boss_model.py`, limits in
`server/data/scripts/chaos/boss_balance_config.lua` (`--check` of both is in CI).

Bands. The pack ratio is kills per hour in packs against the median class before the pass (the fixed reference of
`pack_model.py`, so a band does not move when the classes around the median do). The boss ratio is damage per second on one boss
against the Deadeye. Level 800 lies between the measured 300 and 1000 and 1200 is extrapolated, so both have a window
(`bossWindows`, `packWindows`).

| Role | Classes | Pack | Boss |
|---|---|---|---|
| Pure area | Elementalist, Berserker, Bone Lord, Beastmaster | 1.00-1.10 | 0.64-0.80 |
| Area caster base | Mystic | 0.95-1.05 | 0.55-0.68 |
| Mixed | Warrior, Ranger, Necromancer, Monk, Inquisitor | 0.88-0.95 (Necromancer to 0.96) | 0.62-0.78 (Ranger 0.78-0.90, Inquisitor 0.76-0.88) |
| Burst | Deadeye, Ninja, Shadowfist, Lich, Thief | 0.80-0.86 (Ninja to 0.88) | 0.75-1.0 |
| Burst duelist | Samurai | 0.80-0.86 | 0.68-0.80 |
| Tank | Juggernaut, Sentinel, Templar | 0.88-0.95 | 0.55-0.70 |
| Healer | Illusionist, Iron Sage | 0.85-0.93 | 0.55-0.65, 0.58-0.68 |

Why these. Tanks pull packs safely, so they farm like mixed classes and give up single target damage. The Illusionist is the
best healer and gets the lowest boss band of all damage classes. The Bone Lord was 0.88-0.91 of the Deadeye on a boss and is a
pure area class now (0.75). The Samurai stays the duelist off-tank and now also hits like a burst class on one target; its
toughness is unchanged. Deadeye stays the best single target and the Elementalist the best area class, each at least 8% ahead
of the next class at 300, 800, 1000 and 1200 (checked).

Levers, smallest first.
- Pack cleave share (`pace_config.lua` `cleave`): every class changed. The burst classes keep 0-18%, the mixed, tank and healer
  classes 0-20%, the Berserker none, the Bone Lord 10-12% (the minions' hits too). It never touches a boss.
- Pack tool multiples: Fan of Knives (Thief) 1.0 to 0.5 and Iaido Sweep (Samurai) 1.5 to 0.9 on the rest of the pack. The
  target takes what it took. Both rows of `rotation_model.csv` follow (1 + 4 x pack).
- Class damage factor knots (`class_tree.lua` `classDamage`, all damage of the class, level 300, 800 and 1000, a point at 250
  with the old level 300 value so the levels under 250 play as before): the Warrior, Juggernaut, Mystic, Elementalist and
  Illusionist have entries now (a class entry wins over its line's). Used instead of `spell_factor_config.lua` because it
  scales the minions, the auto attacks and the pets too, and because it leaves the rotation simulator's best sets (and so the
  helper's Auto setup data) where they were. A class that rises on one target rises on a pack too, so the cleave and the tools
  take the pack rate back down.

Final table, pack ratio against the reference and boss ratio against the Deadeye (computed). The "was" columns are the state
before the pass.

| Class | Pack 300 | Pack 1000 | Pack 1200 | Boss 300 | Boss 1000 | Boss 1200 | Was pack 1000 | Was boss 1000 |
|---|---|---|---|---|---|---|---|---|
| Elementalist | 1.07 | 1.08 | 1.08 | 0.70 | 0.65 | 0.68 | 1.08 | 0.65 |
| Berserker | 1.03 | 1.03 | 1.02 | 0.74 | 0.70 | 0.73 | 1.01 | 0.58 |
| Bone Lord | 1.01 | 1.02 | 1.00 | 0.76 | 0.75 | 0.77 | 1.00 | 0.90 |
| Beastmaster | 1.03 | 1.01 | 1.00 | 0.72 | 0.71 | 0.74 | 0.99 | 0.71 |
| Mystic | 1.01 | 1.04 | 1.03 | 0.61 | 0.61 | 0.65 | 1.00 | 0.53 |
| Warrior | 0.94 | 0.94 | 0.93 | 0.68 | 0.68 | 0.71 | 1.00 | 0.51 |
| Ranger | 0.93 | 0.94 | 0.92 | 0.82 | 0.80 | 0.82 | 1.00 | 0.80 |
| Necromancer | 0.96 | 0.94 | 0.92 | 0.74 | 0.71 | 0.74 | 0.99 | 0.57 |
| Monk | 0.93 | 0.93 | 0.92 | 0.69 | 0.69 | 0.72 | 0.99 | 0.51 |
| Inquisitor | 0.93 | 0.94 | 0.92 | 0.83 | 0.78 | 0.80 | 1.00 | 0.78 |
| Juggernaut | 0.94 | 0.94 | 0.93 | 0.60 | 0.56 | 0.60 | 1.00 | 0.56 |
| Sentinel | 0.94 | 0.94 | 0.93 | 0.59 | 0.60 | 0.64 | 1.00 | 0.43 |
| Templar | 0.94 | 0.93 | 0.92 | 0.62 | 0.60 | 0.64 | 1.00 | 0.46 |
| Illusionist | 0.91 | 0.91 | 0.91 | 0.60 | 0.60 | 0.64 | 1.00 | 0.44 |
| Iron Sage | 0.91 | 0.92 | 0.91 | 0.63 | 0.63 | 0.67 | 1.00 | 0.45 |
| Deadeye | 0.83 | 0.83 | 0.80 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Lich | 0.84 | 0.85 | 0.83 | 0.89 | 0.84 | 0.85 | 1.01 | 0.88 |
| Shadowfist | 0.84 | 0.85 | 0.82 | 0.90 | 0.81 | 0.82 | 1.00 | 0.81 |
| Ninja | 0.86 | 0.87 | 0.85 | 0.86 | 0.76 | 0.78 | 1.00 | 0.79 |
| Thief | 0.85 | 0.85 | 0.83 | 0.77 | 0.77 | 0.79 | 1.00 | 0.52 |
| Samurai | 0.85 | 0.85 | 0.83 | 0.72 | 0.72 | 0.75 | 1.00 | 0.44 |

Side effects. The classes that rose hit harder in PvP and in the arena by the same factor (the Warrior line and the
Illusionist most, the Thief and Samurai a lot). The Bone Lord and the Necromancer are lower. Infinity Tower health was re-derived
(`tower_model.py --derive`, about 9% less: the classes in the middle of the field have a smaller cleave on a pack now), the
minion model's level 50 floor on 5 targets went from 0.85 to 0.84 (the median class rose), and the quest spell factors moved:
"Line spell quests" in `server/data/spells/README.md`.

### Class weaknesses (measured) (2026-10-28)

Step 3 of the class identity plan. Steps 1 and 2 measure the strengths, `server/tools/weakness_model.py` measures the price: mana
pressure, ramp-up and exposure per class at levels 300, 800, 1000 and 1200. Computed from existing models, not measured in game.
Method, per-class table and findings: `server/data/spells/README.md` "Class weaknesses (measured)". Inputs and the pinned facts:
`server/data/scripts/chaos/weakness_config.lua` (`--check` and the test are in CI).

The first measurement found four intended weaknesses that did not hold. The owner asked to apply the recommended changes (2026-10-28), so
all of them hold now. Line means at levels 300 and 1000:

| Line | Runway s 300 / 1000 | Ramp s 300 / 1000 | Far share 300 / 1000 (spells alone) | Health per level |
|---|---|---|---|---|
| Warrior | 91 / 222 | 0.0 / 0.0 | 18% / 21% (27% / 33%) | 16.2 |
| Ranger | 64 / 164 | 3.3 / 2.7 | 94% / 91% (91% / 87%) | 10.3 |
| Mystic | 43 / 138 | 1.8 / 0.0 | 100% / 100% | 5.3 |
| Thief | 60 / 220 | 0.0 / 0.0 | 27% / 42% (42% / 64%) | 13.1 |
| Necromancer | 84 / 282 | 6.2 / 7.7 | 94% / 94% (94% / 93%) | 8.0 |
| Monk | 62 / 207 | 7.3 / 7.3 | 24% / 23% (37% / 36%) | 12.7 |
| Templar | 69 / 231 | 0.0 / 0.0 | 17% / 17% (27% / 26%) | 14.8 |

What holds, and what changed to make it hold (before, in brackets):
- Mana: the Mystic line has the shortest mana runway of the seven lines at every level (56 s at 300 and 176 s at 1000, third and fourth
  shortest before). The big area spells of the line cost more (Falling Pyre 420 to 700, Doomtide 900 to 1150, Glacial Doom 1320 to 1650,
  Frozen Crypt 540 to 650, Crimson Covenant 350 to 450, Briar Prison 145 to 200, Arcane Ripple 105 to 150, Blightswarm 65 to 90). The Warrior
  line spells cost 40% and the Templar line spells 50% of what they did (Colossus Fall 240 to 95, Bastion Cry 200 to 80, Sanctum Verdict 290 to 145,
  Crusader's Sweep 230 to 115, Lance of Vigil 185 to 90 and the rest of the best sets), so their runway is 91 s and 69 s at level 300 (35 s and 34 s, the
  two shortest) and neither is among the three shortest lines at any level. The level 500 and 1200 quest spells follow their references (1.2 x and 3 x).
  No class runs under 30 s at level 300 (the Illusionist 34 s). The mana gain and the regeneration are untouched.
- Health: the Mystic line has the least, 5.3 per level; the Illusionist now has 6 (7), below every class outside the line (Lich 7,
  Necromancer 8). The tanks have the most: Juggernaut 19.6, Sentinel 17.3, Samurai 15.4.
- Range: the spells of the Warrior and Templar lines deal 26-31% of their damage from reach 3 or more (57-68% before), 17-21% with the weapon. Rift Cleaver
  cast range 4 to 2 (its line 4 to 3 tiles), Crusader's Sweep 3 to 2, Sanctum Verdict 3 to 2, Colossus Fall area 7x7 to 5x5, Lance of Vigil 5 to 3 as the Templar's one reach
  tool. Bastion Cry is a wave of 3 in front of the caster, not a self nova, and keeps range 3. The Mystic, Necromancer and Ranger lines
  deal 91-100% of their damage from reach 3 or more.
- Ramp-up: a freshly raised minion waits before its first hit (`necro_config.lua` `minions.firstStrikeMs`: Necromancer 2 s, Lich 4 s, Bone Lord 0),
  so the Necromancer reaches 80% of its steady damage after 4-8 s (0 s before). The Lich shade strikes 5 s after the raise, but its ramp stays 0 s (one shade, 27-30% of its damage, covered by its opening); a longer wait of 6 s gave 8 s and the owner asked for less. The Bone Lord 15 s and the
  Shadowfist 14 s are still the slowest classes, the Monk line 7.3 s. The steady damage is unchanged.

### Late spells, levels 340-460 (C6, 2026-10-20)

(The mana and cooldown columns are the C6 values. The spells' current costs are in `spells_chaos.xml`; the cost changes of 2026-10-28 are in "Class weaknesses (measured)" below.)

(O254: Bastion Cry is an attack spell now, level 340, a wave of 3 sqm; the taunt, the slow and the heal are gone.)

Report: ascended classes had no new spell above level 300. The cure (status-cleanse) spells were retired for all classes
(`server/tools/retire_cure_spells.py`) and their 7 ids reused. Numbers are computed (rotation sim), not measured in game.

| Class | Spell | Words | Level | Mana | Cooldown | Effect |
|---|---|---|---|---|---|---|
| Juggernaut | Bastion Cry (29) | vok gal rhov kor | 340 | 500 | 40 s | Taunt radius 6, 35% slow 6 s, Iron Will 12 s, heals 10% max health |
| Juggernaut | Anvil Fall (58) | kah gal brak thun | 380 | 450 | 20 s | 5x5 blow, about 0.8 of Colossus Fall, 90% slow 2.5 s |
| Deadeye | Twin Verdict (144) | kah gal sol judh vael | 400 | 900 | 24 s | Two strikes of 1.3 x Final Verdict, 0.6 s apart |
| Berserker | Rampage Leap (145) | drai skai hrun vas | 380 | 400 | 18 s | Skyfall variant, 5x5, about 1.6x damage, 50% slow 2.5 s |
| Elementalist | Glacial Doom (146) | drai hyr infr doma | 420 | 2200 | 60 s | Doomtide variant, ice/energy/ice, x1.9, 2 s cast |
| Beastmaster | Pack Frenzy (147) | kah ferh vas | 320 | 450 | 20 s | 2.2x the bites of Feral Command |
| Ninja | Shuriken Tempest (164) | kah sai vas hyr | 270 | 600 | 30 s | Target and 8 within 4 sqm, 2 waves of 1.1x |

Not covered, no free id: Illusionist, Samurai, Lich, Bone Lord, Shadowfist, Iron Sage, Inquisitor, Sentinel. Max 15 own spells
per ascension. Pinned by `server/tests/class_spell_progression_test.lua`.

### Phase 2b (open)

- Healing for the Thief line (a spell; the potions are done: the Royal Paladin's), starting gear for every class,
  outfits, the classes in `admin/testkit.lua` (other work).
- Base server scripts that test vocation ids by number (e.g. the familiar system, `firstitems.lua`, NPCs with `isDruid`) were not
  reviewed (other work).

### Spell path milestones (O752)

No class waits more than 150 levels for something new between 190 and 2500. The spells keep their levels; Form tiers, awakening slots and the awakening of a spell open by level (docs/SPELL_UPGRADES.md 2.6). Per class: `cd server && luajit tools/progression_model.lua --spells --detail`.

### Spell Forms (O686 phase 4, switched off)

Every attack and healing spell of every class has two Form I (rank 10) and two Form II (rank 20) in `server/data/spells/forms.csv`, once for a spell that classes share (149 spells, 596 rows; the Elementalist, Illusionist, Deadeye, Berserker, Ninja, Iron Sage and Lich tables of `docs/SPELL_UPGRADES.md` 2.5 are in it word for word, the other classes follow the same template). A Form changes how the spell plays, not how strong it is: each sits inside -5% to +8% on one enemy and -5% to +12% on five (`spell_upgrade_model.py --forms`). Rows per class (spells x 4): Warrior line 64, Ranger 64, Deadeye 64, Beastmaster 68, Mystic 64, Elementalist 60, Illusionist 72, Thief line 56, Necromancer line 64, Monk line 56, Templar and Inquisitor 56, Sentinel 60. Nothing is in play while the ranks are switched off (server/README.md "Spell Forms (O686 phase 4)").

## More class ideas for later

- **Warlock / Hexblade**: curses and damage over time, life drain; melee caster.
- **Shaman**: totems that pulse buffs, heals or damage in an area; a stationary support.
- **Blood Knight**: spells cost health instead of mana; huge life leech; high risk, high reward.
- **Chronomancer**: slows, hastes and rewinds (restore health and position from 3 seconds ago).
- **Engineer / Gunslinger**: turrets, traps and a heavy ranged weapon (needs new art).
- **Spellblade**: melee hits charge spell power, and spells empower the next weapon hits.

### Build archetypes, third round (2026-10-20)

Eight keystones for the lines with the fewest: Warrior, Juggernaut, Berserker (Executioner's Verdict, Earthbreaker,
Rampage, Last Stand) and Ranger, Deadeye, Beastmaster (Longshot, Barbed Quiver, Opening Shot, Hobbling Shot). Refunded
once (build code format 6). Rules server/README.md "Build archetypes"; guide docs/BUILDS.md.
