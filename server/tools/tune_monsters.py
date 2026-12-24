#!/usr/bin/env python3
"""Balance and naming pass over the Chaos monster XML files (idempotent).

usage: python3 -I tune_monsters.py [--check] [--table]      (run from anywhere)

Every change of the monster lint follow-up (server/README.md "Monster lint", owner approval 2026-10-13) is a row of
TUNING below, keyed by the file under data/monster/monsters/chaos. A row sets values; scaling rows scale to a target
(the strongest hit becomes exactly the target, the other values follow by the same factor, rounded to 10), so a second
run changes nothing.

Row keys:
  name, desc        <monster name>, nameDescription
  experience, speed <monster> attributes
  health            <health now max> (both)
  level             (min, max) of <level> (added after <look> when missing)
  flags             {flag: value} (existing <flag> lines)
  elements          [(key, value)]: the whole <elements> block (added after </defenses> when missing)
  attack            {n: {attr: value}}: attributes of the n-th <attack> (0-based)
  drop_melee        attributes removed from the melee <attack>
  attacks_xml       the whole <attacks> block (role templates of the pirates)
  summons_xml       the whole <summons> block (added before <voices> / <loot> when missing)
  hit               the strongest damage value of <attacks> (min/max) becomes this; the others scale with it
  heal              the same for the healing <defense> spells
  heal_spell        {attr: value} on every healing <defense> (interval, chance, min, max)
  armor             armor and defense of <defenses>
  coins             platinum countmax: the coin lines become COIN_BLOCK with it (the late-game set's gold, ~899 at 25)
  loot              the whole <loot> block (LOOT_*)
  look              {head, body, legs, feet}: colour indices of the <look> (O529, only for an outfit with a colour mask: two
                    hunt monsters of one lookType get their own colours; audit: tools/audit_shared_looks.py)

The 32 dormant donor imports (DORMANT) are clamped to levels 650-1300 by their old rank and get the late-game curves
(late_targets): health, experience per health and speed at the level as the 18 spawned late-game monsters have them,
the strongest hit 800 + 0.8 per level above 650 and heals at 10% of the base health. Computed, not measured.
--check changes nothing and exits 1 when a file is not up to date. --table prints the before/after of the scaled rows.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(HERE), 'data', 'monster', 'monsters', 'chaos')
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from fix_monster_xml import DAMAGE_SPELLS, _set_attr, _num
import monster_fire_resist as fire
import patch_monster_resists as resists
import patch_monster_flat_defence as flat

LATE_ELEMENTS = [('physicalPercent', -15), ('holyPercent', -15), ('firePercent', 20), ('energyPercent', 20),
                 ('icePercent', 20), ('earthPercent', 20), ('deathPercent', 10)]
COIN_IDS = ('2148', '2152', '2160')
WORLD_BOSS_HEAL = {'interval': '2000', 'chance': '8', 'min': '20000', 'max': '40000'}


def coin_block(platinum, indent):
    rows = [('2148', 90, 43750, 'gold coin'), ('2148', 80, 43750, 'gold coin'), ('2148', 75, 43750, 'gold coin'),
            ('2152', platinum, 65000, 'platinum coin')]
    return ''.join('%s<item id="%s" countmax="%d" chance="%d"/><!-- %s -->\n' % (indent, i, c, ch, n) for i, c, ch, n in rows)


# the equipment pool of the tier 1 late-game monsters (Orclops Ravager, Shaper Matriarch)
LOOT_LATE_TIER1 = '''	<loot>
''' + coin_block(25, '\t\t') + '''		<item id="11302" chance="375"/><!-- equipment pool of the tier 1 late-game monsters -->
		<item id="11301" chance="375"/>
		<item id="11304" chance="375"/>
		<item id="11303" chance="375"/>
		<item id="8891" chance="375"/>
		<item id="9931" chance="375"/>
		<item id="11356" chance="375"/>
		<item id="2645" chance="375"/>
		<item id="8889" chance="562"/>
		<item id="8887" chance="562"/>
		<item id="12607" chance="562"/>
		<item id="8880" chance="562"/>
		<item id="2522" chance="562"/>
		<item id="2520" chance="562"/>
		<item id="11117" chance="562"/>
		<item id="5741" chance="562"/>
	</loot>'''

# the four pirates were one file under four names; each gets a role of about the same expected damage per second
# (chance x average / interval; ~2,000-2,500 before the level scaling) before `hit` scales them alike
PIRATE_BRUISER = '''	<attacks>
		<attack name="melee" interval="2000" min="0" max="-7000"/>
		<attack name="physical" interval="2000" chance="30" length="4" spread="2" min="-3500" max="-6500">
			<attribute key="areaEffect" value="blackspark"/>
		</attack>
		<attack name="bleedcondition" interval="2000" chance="15" range="1" target="1" min="-2000" max="-3000" tick="2000">
			<attribute key="areaEffect" value="redspark"/>
		</attack>
	</attacks>'''
PIRATE_RANGED = '''	<attacks>
		<attack name="physical" interval="2000" chance="100" range="7" min="-2500" max="-5000">
			<attribute key="shootEffect" value="spear"/>
		</attack>
		<attack name="physical" interval="2000" chance="20" range="7" radius="1" target="1" min="-3500" max="-7000">
			<attribute key="shootEffect" value="explosion"/>
			<attribute key="areaEffect" value="explosionarea"/>
		</attack>
	</attacks>'''
PIRATE_CASTER = '''	<attacks>
		<attack name="melee" interval="2000" min="0" max="-3000"/>
		<attack name="energy" interval="2000" chance="30" length="6" spread="0" min="-3000" max="-7000">
			<attribute key="areaEffect" value="energyarea"/>
		</attack>
		<attack name="ice" interval="2000" chance="35" range="7" radius="3" target="1" min="-3000" max="-6000">
			<attribute key="shootEffect" value="smallice"/>
			<attribute key="areaEffect" value="icearea"/>
		</attack>
		<attack name="speed" interval="2000" chance="12" range="7" target="1" speedchange="-600" duration="4000">
			<attribute key="shootEffect" value="snowball"/>
			<attribute key="areaEffect" value="iceattack"/>
		</attack>
	</attacks>'''
PIRATE_SUMMONER = '''	<attacks>
		<attack name="melee" interval="2000" min="0" max="-5000"/>
		<attack name="physical" interval="2000" chance="35" range="4" min="-3000" max="-6000">
			<attribute key="shootEffect" value="throwingknife"/>
		</attack>
	</attacks>'''
PIRATE_SUMMONS = '''	<summons maxSummons="3">
		<summon name="Pirate Skeleton" interval="2000" chance="15"/>
	</summons>'''

# dormant donor imports (they spawn nowhere): old rank -> level 650-1300
DORMANT = ['cunning_hyaena', 'mercenary', 'mercenary_ranger', 'elite_spider', 'cursed_ape', 'webbound_crawler',
           'black_stag', 'captain_bloodbeard', 'dark_sorcerer', 'ironhook_corsair', 'scourgejaw', 'stormy_seadevil',
           'nexweaver', 'acid_hydra', 'mutated_visco', 'elite_tidecrest_serpent', 'elite_twisted_shaper', 'ice_lich',
           'scaleborn', 'spirit_of_purity', 'twisted_shaper', 'celestial_wyrm', 'vorkhaz', 'jungle_warrior',
           'black_vixen', 'golden_dragon', 'spiky_carnivor', 'vyrm', 'winterstride', 'silicron', 'thal', 'facetis']


def late_targets(L):
    """the 18 spawned late-game monsters at level L (fit over levels 670-980, extended to 1300)"""
    hp_at = 75000 + 345 * (L - 670)                  # health at the level
    ratio = 1.15 + 0.0039 * (L - 670)                # experience per health point at the level
    health = round(hp_at / (1 + 0.0074 * L) / 100) * 100
    exp = round(ratio * health * (1 + 0.0074 * L) / (0.03 * L) / 50) * 50
    speed = round((380 + (L - 650) * 100 / 650) / (1 + 0.0085 * L))
    hit = round((800 + 0.8 * (L - 650)) / 10) * 10
    heal = round(health * 0.10 / 10) * 10
    return {'health': health, 'experience': exp, 'speed': speed, 'hit': hit, 'heal': heal}


TUNING = {
    # 1. names the base Lua monsters of the same name no longer overwrite
    'wildwood/gloomtusk_boar.xml': {'name': 'Gloomtusk Boar', 'desc': 'a gloomtusk boar'},
    'wildwood/blightwing_hornet.xml': {'name': 'Blightwing Hornet', 'desc': 'a blightwing hornet'},
    # 2. donor bosses: experience in the world boss band (16-22M for 15-24M health), by health and difficulty
    #    and since the solo kill times pass (README "Solo kill times") their health, heals, armor and hits too: health
    #    one per experience point like the world bosses, the world bosses' heal (20-40k at chance 8 every 2 s, ~1.2k/s),
    #    armor 80-150 and the strongest hit 8-10k. They stay dormant (no spawn) until a lair gives one a room.
    #    O791: Ormathulak's lair is the Molten Altar (bosslair_config.lua), so it walks at 280 like Talath (800 was the donor's)
    'ormathulak.xml': {'experience': 22000000, 'health': 22000000, 'armor': 150, 'heal_spell': WORLD_BOSS_HEAL, 'hit': 10000, 'speed': 280},
    # speed 800 was the donor's number, three times our bosses' (world bosses 200-320, raid bosses 200-260): with its lair
    # (O616, bosslair_config.lua) Talath walks as Skaldra the Rime Queen, the ice world boss of its scale
    'talath.xml': {'experience': 21000000, 'health': 21000000, 'armor': 140, 'heal_spell': WORLD_BOSS_HEAL, 'hit': 10000, 'speed': 280},
    # (Gloomfire's 2,005,500 earth hit became 36-42k on 2026-10-13; `hit` now scales it with the rest)
    'gloomfire.xml': {'experience': 20000000, 'health': 20000000, 'armor': 90, 'heal_spell': WORLD_BOSS_HEAL, 'hit': 9000},
    'saga.xml': {'experience': 18000000, 'health': 18000000, 'armor': 80, 'heal_spell': WORLD_BOSS_HEAL, 'hit': 9000},
    # a solo boss: ~1M health (7.7 min at the level 1000 median 2,600 per second, less its 450 heal per second)
    'legendary_warrior.xml': {'experience': 1000000, 'health': 1000000, 'hit': 2500},
    'world_bosses/vharok_the_blood_colossus.xml': {'drop_melee': ['bleed']},
    # 3. the late-game gold for its level (~1.25 gold per level: ~250)
    'orcaruz.xml': {'coins': 5, 'hit': 650},
    # 4. the late-game set
    # (Lady bug has no earthPercent on purpose: it is immune to earth, which beats the +20)
    'azure_dragon.xml': {'elements': LATE_ELEMENTS, 'coins': 25},
    'blazebringer.xml': {'coins': 25},
    'frost_maiden.xml': {'coins': 25},
    'tundra_troll.xml': {'coins': 25},
    'garack.xml': {'loot': LOOT_LATE_TIER1},
    # 5. experience per health like the levels around them (1.0 at 225, 1.05 at 350); Fenmaw's speed at level 250
    'fenmaw.xml': {'experience': 4750, 'speed': 190},
    'plagueroot.xml': {'experience': 9700},
    # 6. strongest hit 15% of the health, like the other wildwood bosses
    'wildwood/mushroom_king.xml': {'hit': 900},
    # 7. pirate roles (levels and numbers from DORMANT below)
    'scourgejaw.xml': {'attacks_xml': PIRATE_BRUISER},
    'ironhook_corsair.xml': {'attacks_xml': PIRATE_RANGED, 'flags': {'targetdistance': '4'}},
    'stormy_seadevil.xml': {'attacks_xml': PIRATE_CASTER, 'flags': {'targetdistance': '3'}},
    'captain_bloodbeard.xml': {'attacks_xml': PIRATE_SUMMONER, 'summons_xml': PIRATE_SUMMONS},
    # 8. pack 30: ten hunting monsters of levels 420-660 below the Cunning Hyaena (650), the template scaled by L/650
    #    (health x L/650, experience x (L/650)^2, hits x L/650; client/tools/sprites/art_import/pack30_looks.csv looks).
    #    XML only, no spawns (area planning is a later step); server/README.md "Pack 30 art".
    'pack30/gibbet_fledgling.xml': {'name': 'Gallows Fledgling', 'health': 8340, 'experience': 1900, 'speed': 70, 'level': (420, 440)},
    'pack30/doomcrow_flock.xml': {'name': 'Doomcrow Flock', 'health': 8720, 'experience': 2050, 'speed': 62, 'level': (440, 460)},
    'pack30/mound_haunt.xml': {'name': 'Barrow Haunt', 'health': 9110, 'experience': 2250, 'speed': 48, 'level': (460, 480)},
    'pack30/gibbetwing.xml': {'name': 'Gibbetwing', 'health': 9890, 'experience': 2650, 'speed': 66, 'level': (500, 520)},
    'pack30/ashmaw_raider.xml': {'name': 'Ashmaw Raider', 'health': 10660, 'experience': 3100, 'speed': 55, 'level': (540, 560)},
    'pack30/ashmaw_bonecaller.xml': {'name': 'Ashmaw Bonecaller', 'health': 11050, 'experience': 3300, 'speed': 50, 'level': (560, 580)},
    'pack30/mange_hound.xml': {'name': 'Mange Hound', 'health': 11440, 'experience': 3550, 'speed': 70, 'level': (580, 600)},
    'pack30/ashmaw_warlord.xml': {'name': 'Ashmaw Warlord', 'health': 12210, 'experience': 4050, 'speed': 58, 'level': (620, 640)},
    'pack30/slagborer.xml': {'name': 'Slagborer', 'health': 11820, 'experience': 3800, 'speed': 52, 'level': (600, 620)},
    'pack30/slagborer_queen.xml': {'name': 'Slagborer Queen', 'health': 12600, 'experience': 4300, 'speed': 48, 'level': (640, 660)},
}
for _i, _f in enumerate(DORMANT):
    _L = round((670 + _i * (1280 - 670) / (len(DORMANT) - 1)) / 10) * 10
    _row = TUNING.setdefault(_f + '.xml', {})
    _row.update(late_targets(_L))
    _row['level'] = (_L - 20, _L + 20)

# F47 (O773): the Death Mage spawns nowhere (no spawn in the world map, not in the bounty pool), but a staff spawn of one at
# level 1018 killed a level 1500 tester in about 4 s: no <level>, its donor numbers (melee 2,300-4,800 a second, 250k
# health) gave 5,800 damage a second at the player, 6.6 times the mean monster of the 1000 hunt band of
# tools/survival_model.py (887 a second, the strongest 1,110) and a whole pack of 7 (6,210). It takes the late-game curves
# of its level as the dormant imports do; its five attacks a turn (most monsters of the band have two or three) take the
# strongest hit to 900 instead of the curve's 1,100: 1,090 a second, under the band's strongest.
TUNING['death_mage.xml'] = dict(late_targets(1020), level=(1000, 1040), hit=900)

# our own hunting monsters of levels 1300-2000 (2026-10-14, owner approved): the same late-game curves carried on
# from Facetis (1280) to 2000, one every 100 levels (server/README.md "Late game", The 1300-2000 set). The speed of
# each is the curve's plus its own step (a fast hunter, a slow juggernaut); attacks and elements are in the files.
HIGH_BAND = [('gloamfang_ravager', 1300, 4), ('rimeshroud_revenant', 1400, 0), ('cinderskull_reaver', 1500, 1),
             ('bloodantler_fiend', 1600, 0), ('cinderhorn_juggernaut', 1700, -4), ('wraithbone_stalker', 1800, 3),
             ('mirecoil_wyrm', 1900, 0), ('pyrewing_tyrant', 2000, 0)]
for _f, _L, _dspeed in HIGH_BAND:
    _row = TUNING.setdefault(_f + '.xml', {})
    _row.update(late_targets(_L))
    _row['speed'] += _dspeed
    _row['level'] = (_L - 20, _L + 20)


# O763 (owner 2026-11-24): ten hunting monsters of levels 2100-2500, two per 100 levels, for the six O759 hall hunts of floor 5
# (server/README.md "Hunt monsters above level 2000 (O763)"). The same late-game curves carried on from the 2000 set to the level
# cap 2500; the speed step as HIGH_BAND (a fast hunter, a slow juggernaut). Their looks are outfits 3734-3743 of client pair 84
# (client/tools/sprites/gen_apex_monsters.py); they spawn only through the install step `apexhunts` (pair 84).
APEX_BAND = [('rimehide_mauler', 2100, 2), ('sorrowmere_weeper', 2100, 0), ('rimewrath_lancer', 2200, 3), ('bogwake_mourner', 2200, -3),
             ('ashfall_penitent', 2300, 0), ('soot_hangman', 2300, 2), ('emberlode_behemoth', 2400, -4), ('gravelight_warden', 2400, 0),
             ('ossuary_matriarch', 2500, -1), ('umbral_devourer', 2500, 3)]
for _f, _L, _dspeed in APEX_BAND:
    _row = TUNING.setdefault(_f + '.xml', {})
    _row.update(late_targets(_L))
    _row['speed'] += _dspeed
    _row['level'] = (_L - 20, _L + 20)


# O841 (owner 2026-12-02 "Arte nossa"): the Ghoul Shaman, the owner's own drawing, a caster of the barrows at level 1450, between the
# Rimeshroud Revenant (1400) and the 1500 set of Hushbone Barrows (server/README.md "Ghoul Shaman (O841)"). The same late-game curves as
# HIGH_BAND; its look is outfit 3747 of client pair 94 (client/tools/sprites/gen_owner_monsters.py); it spawns only through the install
# step `ownermonsters` (pair 94).
OWNER_BAND = [('ghoul_shaman', 1450, -2)]
for _f, _L, _dspeed in OWNER_BAND:
    _row = TUNING.setdefault(_f + '.xml', {})
    _row.update(late_targets(_L))
    _row['speed'] += _dspeed
    _row['level'] = (_L - 20, _L + 20)


# O909 (owner 2026-12-07): two hunt monsters from two purchased top-down creature packs, in the gaps of the 1300-2000 set: the
# Riftshard Golem at 1650 (between Hollowhorn 1600 and the 1700 set, the Siege Behemoth packs of Dreadcoffer Vaults 1625-1775) and
# the Hollowgaze Horror at 1850 (between the 1800 and the 1900 set, the Ironmask Warbreaker packs of Worldscar Abyss 1850-2000;
# server/README.md "Pack monsters (O909)"). The same late-game curves as HIGH_BAND, a slow juggernaut and a quick hoverer; their looks
# are outfits 3762-3763 of client pair 109 (client/tools/sprites/gen_pack_monsters.py); they spawn only through the install step
# `packmonsters` (pair 109).
PACK_BAND = [('riftshard_golem', 1650, -4), ('hollowgaze_horror', 1850, 2)]
for _f, _L, _dspeed in PACK_BAND:
    _row = TUNING.setdefault(_f + '.xml', {})
    _row.update(late_targets(_L))
    _row['speed'] += _dspeed
    _row['level'] = (_L - 20, _L + 20)


# O948 (owner 2026-12-09 "Coloca o Crimson Lich e o Stormguard no jogo"): two hunt monsters of our own art (outfits 3764-3765 of client
# pair 118, client/tools/sprites/gen_banana_monsters.py): the Crimson Lich at 1050, a caster of the tombs, takes the Acid Hydra packs
# of Shroudhallow Tomb (900-1100), and the Stormguard at 1240, a slow armoured sentry, the Wan Sentry packs of Vespergloom Halls
# (1150-1300; server/README.md "Crimson Lich and Stormguard (O948)"). The late-game curves of their level (the dormant set's rule);
# they spawn only through the install step `bananamonsters` (pair 118).
BANANA_BAND = [('crimson_lich', 1050, -2), ('stormguard', 1240, -4)]
for _f, _L, _dspeed in BANANA_BAND:
    _row = TUNING.setdefault(_f + '.xml', {})
    _row.update(late_targets(_L))
    _row['speed'] += _dspeed
    _row['level'] = (_L - 20, _L + 20)


# O966: the seven act bosses of the campaign world (server/README.md "Act bosses of the campaign (O966)"). One level each, the top
# of its zone band, so the engine's level factors (src-patch 0082: health x (1 + 0.0074 L), damage x (1 + 0.0015 L)) are exact. The
# health is the file value of tools/boss_length_model.py CAMPAIGN_BOSSES (150 s for the median class alone at that level, 0.85 of the
# time on the boss); the experience is the file health; the strongest hit (file value) stays inside the hunt hits of the level.
# Columns: file, level, file health, speed, strongest hit.
# O989: the strongest hit of five of them lowered so the median class's biggest plain hit at the boss's level (after the engine's level
# bonus, the physical boost and the boss's own multipliers; the pack pace never reaches a boss) is at most 25% of its health
# (tools/campaign_boss_model.py --check; before: Grael 490, Velkara 630, Malchior 900, Thraxas 1030, Caelith 1130).
CAMPAIGN_BAND = [('the_well_ghoul', 15, 4861, 200, 80), ('grael', 80, 19258, 140, 370), ('velkara', 180, 31798, 95, 520),
                 ('ithrael', 240, 35992, 80, 740), ('malchior', 300, 39371, 70, 580), ('thraxas', 365, 43770, 62, 800),
                 ('caelith', 400, 45868, 60, 1040)]
for _f, _L, _hp, _sp, _hit in CAMPAIGN_BAND:
    TUNING['campaign_bosses/' + _f + '.xml'] = dict(health=_hp, experience=_hp, speed=_sp, level=(_L, _L), hit=_hit)

# O1083: the chapter bosses of the Reaches (the post-campaign, chapters II to V): the act bosses' rules at levels 1000 to 2500 (health of
# boss_length_model.py, the strongest hit at most 25% of the median class's health, campaign_boss_model.py). The experience is three times a
# hunt monster's of the level (late_targets), so a chapter boss is worth its walk.
REACHES_BAND = [('orvhast_the_moonless', 1000, 79719, 46, 1800), ('serravine_the_shattered_pane', 1500, 80098, 40, 2100),
                ('threnmaw_the_endless', 2000, 88022, 36, 1560), ('noctivar_the_last_horizon', 2500, 88503, 34, 2450)]
for _f, _L, _hp, _sp, _hit in REACHES_BAND:
    TUNING['campaign_bosses/' + _f + '.xml'] = dict(health=_hp, experience=3 * late_targets(_L)['experience'], speed=_sp,
                                                    level=(_L, _L), hit=_hit)


def pack30_targets(L):
    """a hunting monster under level 650 on the pack 30 template: the Cunning Hyaena (650: health 12,600, experience 4,300,
    strongest hit 820) scaled by L / 650 (health and hit x L/650, experience x (L/650)^2), as the ten pack 30 monsters above"""
    health = round(12600 * L / 650 / 10) * 10
    return {'health': health, 'experience': round(4300 * (L / 650) ** 2 / 50) * 50, 'hit': round(820 * L / 650 / 10) * 10,
            'heal': round(health * 0.10 / 10) * 10}


# seven hunting monsters of the free AI Sprite Studio looks (2026-10-30, owner request "turn the 7 monsters into new
# monsters"; server/README.md "AI Sprite Studio monsters (pair 57)"): level, speed (None: the late curve's plus the step)
AISS_BAND = [('bogtusk_cleaver', 400, 58), ('wickstaff_hexmage', 630, 50), ('coralcrown_brinecaller', 930, 0),
             ('gloamgeode_shellback', 1150, -8), ('marshlight_hollowseer', 1350, 1), ('redmane_anvilbreaker', 1550, 2),
             ('gravecrown_oathbreaker', 1850, 0)]
for _f, _L, _sp in AISS_BAND:
    _row = TUNING.setdefault(_f + '.xml', {})
    if _L < 650:
        _row.update(pack30_targets(_L))
        _row['speed'] = _sp
        _row['level'] = (_L - 10, _L + 10)
    else:
        _row.update(late_targets(_L))
        _row['speed'] += _sp
        _row['level'] = (_L - 20, _L + 20)


# O1106 (owner 2026-12-23 "pode fazer os três nessa ordem"): the fourteen old donor monsters that spawned nowhere and had no level get one
# and a place in the campaign world (campaign_world.json `monsters`; server/README.md "Fourteen old monsters (O1106)"). The curves of the
# others: pack30_targets under 650, late_targets above; the badger of the mines is its own low row (the Clay Guardian's band, 24-48).
# O1109: the Barrowcrown King (Grandpa Lord before) joined them.
# Columns: file, level, speed step (under 650: the speed).
RETURN_BAND = [('serpent_pride', 540, 56), ('giant_asura', 730, 0), ('ancient_fungus', 780, -4), ('barrowcrown_king', 830, -2), ('infectanus', 920, 0),
               ('ward_barbarian', 970, 3), ('slagheart_golem', 1040, -4), ('reliquary_zealot', 1180, 0), ('mortal_illusion', 1250, 2),
               ('frostglass_seraph', 1440, 0), ('vorathrax', 1620, 3), ('arcane_energizer', 1800, -4), ('drowned_shade', 2060, -2), ('tarrasque', 2240, -4)]
TUNING['jadefen_badger.xml'] = dict(health=520, experience=330, speed=150, level=(33, 37), hit=110)
for _f, _L, _sp in RETURN_BAND:
    _row = TUNING.setdefault(_f + '.xml', {})
    _row.update(late_targets(_L) if _L >= 650 else pack30_targets(_L))
    _row['speed'] = _row['speed'] + _sp if _L >= 650 else _sp
    _row['level'] = (_L - 20, _L + 20) if _L >= 650 else (_L - 10, _L + 10)


# O529: two hunt monsters on one lookType with a colour mask get their own colours (outfit colour table: index = row * 19 + hue
# step, row 4 = full colour, 5 = darker, 2 = pale; 133 = no tint). The first monster of each look keeps its colours.
# O533: Grave Lantern, Blightcrown Matron, Limb Hoarder and Rustguard took idle looks (no colour mask), their rows are gone.
def _col(row, step):
    c = row * 19 + step
    return {'head': c, 'body': c, 'legs': c, 'feet': c}


for _f, _c in (('pack30/nailcrown_regent.xml', _col(5, 1)),      # nails: rust red
               ('pack30/bloom_husk.xml', _col(4, 5)),            # bloom: green
               ('pack30/leechwing.xml', _col(4, 18))):           # leech: blood red (look 1501 has no colours before)
    TUNING.setdefault(_f, {})['look'] = _c


# ------------------------------------------------------------------------------------------------ text operations
def _root(t, key, value):
    m = re.search(r'<monster\s[^>]*>', t)
    return t[:m.start()] + _set_attr(m.group(0), key, str(value)) + t[m.end():]


def _tag(t, rx, attrs):
    m = re.search(rx, t)
    if not m:
        raise SystemExit('no %s' % rx)
    tag = m.group(0)
    for k, v in attrs.items():
        tag = _set_attr(tag, k, str(v))
    return t[:m.start()] + tag + t[m.end():]


def _block(t, name):
    m = re.search(r'([ \t]*)<%s\b[^>]*>.*?</%s>' % (name, name), t, re.S)
    return m


def _replace_block(t, name, text, before=()):
    m = _block(t, name)
    if m:
        return t[:m.start()] + text + t[m.end():]
    for b in before:
        n = re.search(r'\n([ \t]*)<%s\b' % b, t)
        if n:
            return t[:n.start() + 1] + text + '\n' + t[n.start() + 1:]
    raise SystemExit('no place for <%s>' % name)


def _scale(t, block, pick, target):
    m = _block(t, block)
    if not m:
        return t
    body = m.group(0)
    tags = [x for x in re.finditer(r'<(?:attack|defense)\s[^>]*>', body) if pick(x.group(0))]
    vals = [abs(_num(x.group(0), k)) for x in tags for k in ('min', 'max') if _num(x.group(0), k)]
    if not vals:
        return t
    top = max(vals)
    out, last = [], 0
    for x in tags:
        tag = x.group(0)
        for k in ('min', 'max'):
            v = _num(tag, k)
            if not v:
                continue
            nv = target if abs(v) == top else round(abs(v) * target / top / 10) * 10
            tag = _set_attr(tag, k, str(nv if v > 0 else -nv))
        out.append(body[last:x.start()] + tag)
        last = x.end()
    out.append(body[last:])
    return t[:m.start()] + ''.join(out) + t[m.end():]


def _is_damage(tag):
    n = re.search(r'\sname="([^"]+)"', tag)
    n = n.group(1).lower() if n else ''
    return (n in DAMAGE_SPELLS or n.endswith('condition')) and not re.search(r'\s(?:skill|attack)="', tag)


def _is_heal(tag):
    return bool(re.search(r'\sname="healing"', tag, re.I))


def _heal_attrs(tag, attrs):
    if not _is_heal(tag):
        return tag
    for k, v in attrs.items():
        if k == 'interval' and re.search(r'\sspeed="', tag) and not re.search(r'\sinterval="', tag):
            k = 'speed'
        tag = _set_attr(tag, k, v)
    return tag


def apply(t, row):
    for k in ('name', 'experience', 'speed'):
        if k in row:
            t = _root(t, k, row[k])
    if 'desc' in row:
        t = _root(t, 'nameDescription', row['desc'])
    if 'look' in row:
        t = _tag(t, r'<look\s[^>]*>', row['look'])
    if 'health' in row:
        t = _tag(t, r'<health\s[^>]*>', {'now': row['health'], 'max': row['health']})
    if 'level' in row:
        if not re.search(r'<level\s[^>]*>', t):
            # a file without <level> (the Death Mage, F47): the tag goes after <look> (engine patch 0082 reads it)
            m = re.search(r'\n([ \t]*)<look\b[^>]*>', t)
            if not m:
                raise SystemExit('no <look> to put <level> after')
            t = t[:m.end()] + '\n%s<level min="0" max="0"/>' % m.group(1) + t[m.end():]
        t = _tag(t, r'<level\s[^>]*>', {'min': row['level'][0], 'max': row['level'][1]})
    for flag, v in row.get('flags', {}).items():
        t = re.sub(r'(<flag\s+%s\s*=\s*")[^"]*(")' % flag, r'\g<1>%s\2' % v, t, flags=re.I)
    if 'elements' in row:
        body = '\t<elements>\n' + ''.join('\t\t<element %s="%d"/>\n' % kv for kv in row['elements']) + '\t</elements>'
        t = _replace_block(t, 'elements', body, before=('immunities', 'summons', 'voices', 'loot'))
    if 'attacks_xml' in row:
        t = _replace_block(t, 'attacks', row['attacks_xml'])
    if 'summons_xml' in row:
        t = _replace_block(t, 'summons', row['summons_xml'], before=('voices', 'loot'))
    for n, attrs in row.get('attack', {}).items():
        m = _block(t, 'attacks')
        tags = list(re.finditer(r'<attack\s[^>]*>', m.group(0)))
        x = tags[n]
        tag = x.group(0)
        for k, v in attrs.items():
            tag = _set_attr(tag, k, v)
        s = m.start() + x.start()
        t = t[:s] + tag + t[s + len(x.group(0)):]
    for k in row.get('drop_melee', ()):
        t = re.sub(r'(<attack\s+name="melee"[^>]*?)\s+%s="[^"]*"' % k, r'\1', t)
    if 'hit' in row:
        t = _scale(t, 'attacks', _is_damage, row['hit'])
    if 'armor' in row:
        # O505: the row is a ceiling now, never a floor: the flat rule (patch_monster_flat_defence.py, applied after the rows) lowers
        # armor and defense to the cap of the monster's level, and a row that set them again would undo it at every run
        m = re.search(r'<defenses\s[^>]*>', t)
        a = re.search(r'\barmor="(\d+)"', m.group(0)) if m else None
        d = re.search(r'\bdefense="(\d+)"', m.group(0)) if m else None
        t = _tag(t, r'<defenses\s[^>]*>', {'armor': min(row['armor'], int(a.group(1))) if a else row['armor'],
                                           'defense': min(row['armor'], int(d.group(1))) if d else row['armor']})
    if 'heal_spell' in row:
        t = re.sub(r'<defense\s[^>]*>', lambda m: _heal_attrs(m.group(0), row['heal_spell']), t)
    if 'heal' in row:
        t = _scale(t, 'defenses', _is_heal, row['heal'])
    if 'coins' in row:
        m = _block(t, 'loot')
        body = m.group(0)
        indent = re.search(r'\n([ \t]*)<item', body).group(1)
        body = re.sub(r'\n[ \t]*<item\s+id="(?:%s)"[^>]*/>[ \t]*(?:<!--.*?-->)?[ \t]*(?=\n)' % '|'.join(COIN_IDS), '', body)
        head = re.match(r'[ \t]*<loot>[ \t]*\n', body)
        body = body[:head.end()] + coin_block(row['coins'], indent) + body[head.end():]
        t = t[:m.start()] + body + t[m.end():]
    if 'loot' in row:
        t = _replace_block(t, 'loot', row['loot'])
    return t


def stats(t):
    def a(k):
        m = re.search(r'<monster\s[^>]*\s%s="([^"]*)"' % k, t)
        return m.group(1) if m else ''
    lv = re.search(r'<level\s+min="(\d+)"\s+max="(\d+)"', t)
    hp = re.search(r'<health\s[^>]*max="(\d+)"', t)
    dm = _block(t, 'attacks')
    hits = [abs(_num(x.group(0), k) or 0) for x in re.finditer(r'<attack\s[^>]*>', dm.group(0) if dm else '')
            if _is_damage(x.group(0)) for k in ('min', 'max')]
    return {'level': '%s-%s' % lv.groups() if lv else '', 'health': hp.group(1) if hp else '',
            'exp': a('experience'), 'speed': a('speed'), 'hit': max(hits) if hits else 0}


LUA_ROOT = os.path.join(os.path.dirname(HERE), 'data', 'monster', 'lua', 'chaos')
PETS = 'pets'  # allies of the player: never a target of Pyre Oath, they keep their fire immunity


def fire_resist_files():
    """(path, fix function) of every monster file of ours that must hold no fire immunity (monster_fire_resist.py,
    owner decision C7: a formerly immune monster has FIRE_RESIST_PERCENT); the pets are left out"""
    out = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d != PETS)
        out += [(os.path.join(folder, f), fire.xml) for f in sorted(files) if f.endswith('.xml')]
    for folder, dirs, files in os.walk(LUA_ROOT):
        dirs.sort()
        out += [(os.path.join(folder, f), fire.lua) for f in sorted(files) if f.endswith('.lua')]
    return out


def main(argv):
    check, table = '--check' in argv, '--table' in argv
    bad = 0
    for p, fix in fire_resist_files():
        t = open(p, encoding='utf-8', errors='surrogateescape', newline='').read()
        new, immune = fix(t)
        if immune:
            bad += 1
            rel = os.path.relpath(p, os.path.dirname(HERE)).replace(os.sep, '/')
            if check:
                print('not up to date (fire immunity -> %d%% resistance):' % fire.FIRE_RESIST_PERCENT, rel)
            elif not table:
                open(p, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new)
                print('fire resistance %d%%:' % fire.FIRE_RESIST_PERCENT, rel)
    for rel, row in sorted(TUNING.items()):
        p = os.path.join(ROOT, rel)
        t = open(p, encoding='utf-8').read()
        new = apply(t, row)
        if apply(new, row) != new:
            raise SystemExit('%s: not idempotent' % rel)
        if table:
            b, a = stats(t), stats(new)
            print('| %s | %s | %s |' % (rel, ' / '.join(str(b[k]) for k in ('level', 'health', 'exp', 'speed', 'hit')),
                                       ' / '.join(str(a[k]) for k in ('level', 'health', 'exp', 'speed', 'hit'))))
        if new != t:
            bad += 1
            if check:
                print('not up to date:', rel)
            elif not table:
                open(p, 'w', encoding='utf-8', newline='').write(new)
                print('tuned', rel)
    # O462: the resistance caps of every monster file of ours (40 a normal monster, 75 a boss, the flat 30 on seven types
    # thinned to three): patch_monster_resists.py holds the rule, the install step `monsterresists` applies it to the
    # base server's monsters. After the rows above: the rule has the last word.
    for p, _ in fire_resist_files():
        t = open(p, encoding='utf-8', errors='surrogateescape', newline='').read()
        new, counts, notes = (resists.xml if p.endswith('.xml') else resists.lua)(t)
        if new != t:
            bad += 1
            rel = os.path.relpath(p, os.path.dirname(HERE)).replace(os.sep, '/')
            if check:
                print('not up to date (resistance caps %d / %d):' % (resists.CAP_NORMAL, resists.CAP_BOSS), rel)
            elif not table:
                open(p, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new)
                print('resistances:', rel + ':', '; '.join(notes))
    # O505: the flat armour and defence of every monster file of ours are capped by the level rule (patch_monster_flat_defence.py holds it,
    # the install step `monsterflat` applies it to the base server's monsters). Last: it reads each file's level, experience and health,
    # and the TUNING rows above may have set them (and the `armor` of the world bosses)
    pool, flat_cfg = flat.Pool(flat.POOL), flat.read_config()
    for p, _ in fire_resist_files():
        t = open(p, encoding='utf-8', errors='surrogateescape', newline='').read()
        new, counts, notes = (flat.xml if p.endswith('.xml') else flat.lua)(t, pool, flat_cfg)
        if new != t:
            bad += 1
            rel = os.path.relpath(p, os.path.dirname(HERE)).replace(os.sep, '/')
            if check:
                print('not up to date (flat armour and defence cap):', rel)
            elif not table:
                open(p, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new)
                print('flat defence:', rel + ':', '; '.join(notes))
    if check:
        print('monster tuning:', 'up to date' if not bad else '%d file(s) to tune' % bad)
        return 1 if bad else 0
    if not table:
        print('%d file(s) changed' % bad)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
