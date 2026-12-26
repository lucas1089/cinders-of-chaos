#!/usr/bin/env python3
"""Guided tester run (O820, server/README.md "Guided tester run (O820)"): 4 bots walk a fixed checklist of every system.

The free walking run of O803 decides by needs; on 2026-12-01 its bots stood idle in a temple and the run told nothing. Until those
needs are tuned, `testers.py run --guided` is the run of a person with a test list: 4 bots (or N) share one checklist, each bot goes
down its quarter row by row, and the report says OK / FAIL / SKIP per row.

This module is the pure part (standard library only, seeded, unit tested by tester_guided_test.py):
  ROWS / build_checklist(table)   the checklist as data: one row per system, with its area, what the bot does, what proves OK, the closed
                                  mode need, the minimum level and the step that already does it (a check of tester_checks.py, a single
                                  action of the O804-O818 modules, the journey's walk, a helper probe, an opcode scenario of
                                  tester_scenarios.json). Systems with no way to test yet are rows of their own ("no test yet") with the reason
  assign(rows, bots)              the split: the rows in area order cut into N even slices, a class or level row handed to a bot that has
                                  it, the long rows last; pair rows name their partners (the next bots of the ring)
  GuidedHub                       the bots of the run: who is in a row, who is held as a partner (a pair row takes its partner only
                                  between two of the partner's rows, and only testers of this run)
  GuidedRun                       one bot's list: walk there, do it, prove it, one log line, the next row. A failed row is tried once
                                  more, then FAIL with the reason; never a loop, never a third try. A closed row with closed mode off is SKIP
                                  "closed mode off". A time limit per row (LIMITS, each with its reason). Supplies and a short hunt between
                                  rows only when the bot needs them or the row asks for it
  report_lines(d)                 the report section "Guided run (O820)": FAIL rows first, then a table area / row / bot / result /
                                  seconds / reason, the totals
The engine side (the bot, its walk, its packets) is testers.py: TesterBot.do_guided gives GuidedRun an io (see GuidedRun.run).
"""
import asyncio
import os
import random
import re

OK, FAIL, SKIP, NOTEST = 'ok', 'fail', 'skip', 'no test yet'
RESULTS = (OK, FAIL, SKIP, NOTEST)
AREAS = ('combat', 'classes and spells', 'loot and items', 'town and NPCs', 'economy', 'social', 'group content', 'endgame', 'cosmetics',
         'events and daily', 'UI windows by opcode')
KINDS = ('check', 'behaviour', 'walk', 'probe', 'opcode', 'none')
BOTS = 4                 # the bots of a guided run unless N is given
RETRIES = 1              # a failed row is tried once more, then FAIL
LONG = 900               # rows whose time limit is this or more go after the short ones of the same bot (more rows reach a verdict)

# time limit per row, seconds, with the reason (a row over it is a failed try: "time limit")
LIMITS = {
    'check': (420, 'a check of tester_checks.py: the walk there and back by the hall (WALK_BUDGET 150 s each way) and its own waits (ANSWER 6 s, SETTLE 3 s)'),
    'behaviour': (300, 'one errand of a walking bot (the O804-O818 step): the walk (150 s budget, then the helper fallback) and its window or talk'),
    'walk': (420, 'the journey route to a hunt (TE.COMMUTE_BUDGET) or the Town Portal back'),
    'probe': (30, 'one helper answer (HELPER_WAIT 15 s) and a second try'),
    'opcode': (240, 'the walk to the window\'s place (150 s) and the answers of one to three actions (pause 1.5 s each)'),
}
LIMIT_ROW = {
    'closed_raid': (1500, 'RAID_BUDGET 1200 s of play, RAID_LEAVE_WAIT 150 s and the walk to the entrance'),
    'closed_dungeon': (1260, 'DUNGEON_BUDGET 1000 s, DUNGEON_QUEUE_WAIT 90 s and the walk'),
    'dungeon_difficulty': (1260, 'the dungeon budget of closed_dungeon at a higher difficulty'),
    'weekly_challenge': (1260, 'the dungeon budget of closed_dungeon at the week\'s difficulty'),
    'closed_siege': (480, 'SIEGE_BUDGET 220 s, the gather of siege_config.lua tester and the walk'),
    'closed_guildboss': (720, 'GB_BUDGET 480 s, GB_ENTER_WAIT 30 s and the walk'),
    'rift': (600, 'a rift key and its tier played on the helper\'s spot (RIFT_BUDGET 420 s)'),
    'rift_walk': (960, 'RIFT_BUDGET_TWO 660 s of a rift of two floors and the walk to the temple'),
    'closed_altar': (120, 'a closed season fixture, two offers and the reward'),
    'closed_rift_atlas': (300, 'a tier-one key, a TEST ONLY seal and the Rift Atlas reply'),
    'greater_rift': (900, 'a Greater Rift Key opened, sealed and failed: two rift budgets'),
    'pinnacle_party': (2400, 'five bots geared, the Recommended tree, the fight (300-420 s by pinnacle_model.py) and the walks of all'),
    'pinnacle_walk': (1200, 'a pinnacle boss alone: 420 s by the model, twice for a weak bot, and the walk to the Keeper'),
    'tower_walk': (900, 'two floors of the Infinity Tower on foot (tower_model.py seconds per floor) and the walk'),
    'descent_walk': (900, 'two rooms of the Ember Descent (descent_model.py 8-60 s clear each) with the walks between'),
    'trial_walk': (900, 'the vocation\'s trial on foot: its stages and the walk'),
    'ascended_walk': (900, 'the Ascended arena on foot and the boss hurt'),
    'wandering_paths': (900, 'the walk to the Pathwarden, the gold options, PATHS_HUNT 240 s of a path, PATHS_END_WAIT and a second path left'),
    'omen_walk': (900, 'the omen arena on foot and the guardian hurt'),
    'vael_walk': (900, 'Vael Ashmourn: 150 s at level 500 by mainquest_boss_model.py, the door and the walk'),
    'boss_copy_walk': (900, 'a key boss copy: the walk, the marks dodged, the fight and the loot'),
    'bounty_walk': (900, 'a hunt contract: accept, walk, kill BOUNTY_NEED, read the counter'),
    'bounty_elite_walk': (900, 'an elite contract: the tier monster found and killed'),
    'bounty_boss_walk': (900, 'a boss contract: the walk to the lair and the fight'),
    'pocket_walk': (900, 'a pocket boss: 300 s alone by boss_length_model.py, the window and the walk'),
    'wsmap_walk': (900, 'a waystone map walked: the tier\'s monsters and the way out'),
    'mainquest_walk': (900, 'the first steps of the main quest: talk, walk, kill, bring'),
    'nemesis_walk': (600, 'a Nemesis born and fought'),
    'goblin_walk': (600, 'a treasure goblin chased and hit'),
    'invasion_walk': (600, 'the hits of a tester during an invasion read back'),
    'kill_task_kills': (900, 'a kill task hunted on foot until the counter moves'),
    'spell_quest': (900, 'the spell quest: 25 helper commands (QUEST_WAIT 12 s) and the walks'),
    'ascension_walk': (1200, 'the Oracle\'s Calling, Proof, Trial and Choice on foot'),
    'closed_arena_fight': (480, 'PVP_BUDGET arena 150 s, the queue (ARENA_WAIT 40 s) and the walks of both'),
    'closed_pvp_fight': (420, 'PVP_BUDGET zone 100 s and the walk of both into the Marches'),
    'closed_battleground_match': (600, 'PVP_BUDGET bg 200 s and the call of 10 testers'),
    'closed_pvp_optin': (180, 'three waits of 10 s plus the pads and the walk of both to the temple'),
    'closed_spell_ranks': (900, 'a hunt long enough for SP against the model\'s pace'),
    'closed_spell_use': (900, 'a real hunt with the signature cast'),
    'closed_spell_formgain': (720, 'six Form variants (FORM_VARIANTS) of FORM_CASTS casts each at the spell\'s own cooldown with the rotation paused, the fresh '
                                   'mobs and Forms of each variant (about 75 s a variant), the walk to the hunt (150 s)'),
    'closed_spell_seal_pinnacle': (1200, 'the death of a real pinnacle boss'),
    'grouprun': (1500, 'a dungeon or raid run of tester_groupcontent: the content\'s own budget (raid 1200 s) and the walk'),
    'hunt_short': (420, 'the walk to the hunt of its level and a short hunt (SHORT_HUNT)'),
}
PAIR_WAIT = (300, 'the partner ends its own row first: most rows end within 5 minutes; then SKIP "partner busy"')
SHORT_HUNT = (120, 'a short hunt between rows: the kills or loot a row needs, then back to the list')
SUPPLY_LIMIT = (240, 'the gear-up of O658: potions at the Apothecary and a basic piece at the Gambler, on foot')


def row(key, area, does, proof, via, closed=False, level=0, pair=0, classes=None, hunt=False, systems=(), last=False):
    """one row of the checklist. via: ('check', key) | ('behaviour', name, module) | ('walk', where) | ('probe', command, answer kind) |
    ('opcode', name) | ('none', reason). pair: the partners the row needs (testers of this run). systems: the tester_scenarios.json systems it
    covers besides its own key"""
    return {'key': key, 'area': area, 'does': does, 'proof': proof, 'via': tuple(via), 'closed': bool(closed), 'level': int(level),
            'pair': int(pair), 'classes': tuple(classes) if classes else None, 'hunt': bool(hunt), 'systems': tuple(systems), 'last': bool(last)}


def C(key, area, does, proof, **kw):
    """a row done by the check of tester_checks.py of the same key"""
    return row(key, area, does, proof, ('check', key), **kw)


def B(key, area, name, module, does, proof, **kw):
    """a row done by one action of an O804-O818 module (TesterBot.do_<name> of testers.py)"""
    return row(key, area, does, proof, ('behaviour', name, module), **kw)


A_COMBAT, A_SPELLS, A_LOOT, A_TOWN, A_ECON, A_SOCIAL, A_GROUP, A_END, A_COSM, A_DAILY, A_UI = AREAS

ROWS = [
    # ---------------------------------------------------------------- combat
    row('walk_to_hunt', A_COMBAT, 'walks the journey route from the temple to the hunt of its level', 'it stands at the hunt on foot (a helper teleport is a counted fallback)', ('walk', 'hunt')),
    B('hunt', A_COMBAT, 'hunt', 'testers', 'hunts at its spot with the class rotation', 'experience or loot within TC.HUNT_WINDOW (do_hunt)', hunt=True),
    row('town_portal', A_COMBAT, 'casts the Town Portal and steps in', 'it stands in the temple (go_town)', ('walk', 'town')),
    C('dual_fists', A_COMBAT, 'fights with two fist weapons (Monk line)', 'the off hand hits land (dual_problems)'),
    C('dual_blades', A_COMBAT, 'fights with two blades', 'the off hand hits land (dual_problems)'),
    C('dummy_train', A_COMBAT, 'trains on the nearest dummy with an exercise weapon', 'charges fall, skill tries rise'),
    C('boss_copy_walk', A_COMBAT, 'fights a copy of a key boss and steps off its marks', 'the boss hurt, the marks dodged, the loot'),
    C('nemesis_walk', A_COMBAT, 'a Nemesis born from a monster in sight, fought', 'the Nemesis answer and its fight'),
    C('kill_task_kills', A_COMBAT, 'hunts an accepted kill task on foot', 'the task counter and the bestiary entry rise'),
    C('closed_pvp', A_COMBAT, 'enters the Marches (PvP place) with a tester', 'only testers inside, the place answers', closed=True),
    C('closed_pvp_fight', A_COMBAT, 'fights another tester in the Marches', 'a foe hurt, only testers inside', closed=True, pair=1),
    C('closed_arena', A_COMBAT, 'queues for the arena with a tester', 'the match is made of the two testers', closed=True, pair=1),
    C('closed_arena_fight', A_COMBAT, 'fights a tester in an arena match', 'a foe hurt, no season row of a tester', closed=True, pair=1),
    C('closed_battleground', A_COMBAT, 'queues for the battleground', 'the queue answers (a match needs 10 testers)', closed=True),
    C('closed_battleground_match', A_COMBAT, 'plays a battleground match of testers', 'a match when 10 testers queue (SKIP with fewer)', closed=True),
    C('closed_pvp_optin', A_COMBAT, 'turns PvP by choice on and off beside another tester in the temple', 'the guard refuses until both are on, the 10 s wait, fight, cooldown and skull refusals (O986)', closed=True, pair=1),
    B('pvp', A_COMBAT, 'pvp', 'tester_pvp', 'one PvP step of O811: a duel invitation answered or sent, a match played', 'the match result against pvp_model.py, no finding', closed=True, pair=1),
    # ---------------------------------------------------------------- classes and spells
    C('beastmaster_wolf', A_SPELLS, 'summons the wolf and watches its target', 'the wolf never targets its owner or an ally', classes=('Beastmaster',)),
    C('necro_minions', A_SPELLS, 'raises the minions and watches their target', 'no minion targets its owner or an ally', classes=('Necromancer', 'Lich', 'Bone Lord')),
    C('auto_setup', A_SPELLS, 'opens Auto setup and reads the preset of its level', 'the list matches autorotation_data.lua'),
    C('spell_quest', A_SPELLS, 'does the spell quest of its level', 'the spell is learned, the gold reward in the bank'),
    C('spell_support', A_SPELLS, 'casts the support and healing spells of its class', 'each cast is taken; a quest-only spell is refused'),
    C('new_spells', A_SPELLS, 'casts the new spells of its class (O982, ids 256-444) by their words',
      'each cast is taken and proven (lot 9): the cast and hit of its id, the heal, the buff bar row, the own debuff icon, the party aura, the 16-bit 0xA4'),
    C('trial_walk', A_SPELLS, 'walks the trial of its vocation', 'the stages answer and end'),
    C('closed_spell_ranks', A_SPELLS, 'hunts and reads SP and ranks', 'SP against the model\'s pace, the state message', closed=True),
    C('closed_spell_forms', A_SPELLS, 'picks Forms on a TEST ONLY rank and fights', 'the price, the free window, the fight', closed=True),
    C('closed_spell_combos', A_SPELLS, 'casts the element reactions', 'procs inside the band, the repeat guard', closed=True),
    C('closed_spell_awaken', A_SPELLS, 'awakens a spell on TEST ONLY Seals', 'refusals, slot cost, +10%', closed=True, systems=('spell_awakening',)),
    C('closed_spell_pvp', A_SPELLS, 'two bots in the Marches with ranked spells', 'rank and awakening at the PvP half, no combo', closed=True, pair=1),
    C('closed_spell_dormant', A_SPELLS, 'changes class and back', 'the awakened spells the new class lacks go dormant', closed=True),
    C('closed_spell_signature', A_SPELLS, 'casts the signature kinds', 'each under the 25% cap', closed=True),
    C('closed_spell_seals', A_SPELLS, 'clears a waystone and a Greater Rift tier', 'the Seals credited by the config', closed=True),
    C('closed_spell_seal_pinnacle', A_SPELLS, 'kills a real pinnacle boss', 'the Pinnacle Seals at its death', closed=True),
    C('closed_spell_formgain', A_SPELLS, 'fights with Forms', 'the landed gain against the planner\'s', closed=True),
    C('closed_spell_wire', A_SPELLS, 'reads the opcode 168 messages', 'they hold what the client reads', closed=True),
    C('closed_spell_leech', A_SPELLS, 'casts a LEECH signature', 'it heals its share of the damage', closed=True),
    C('closed_spell_reflect', A_SPELLS, 'casts a REFLECT signature beside a party member', 'the member beside is healed', closed=True, pair=1),
    C('closed_spell_use', A_SPELLS, 'hunts with a signature', 'the share that lands (signature.use)', closed=True),
    C('ascension_walk', A_SPELLS, 'the Oracle\'s quest: Calling, Proof, Trial, Choice', 'the class lock; changes the class, so the last row of its bot', last=True),
    # ---------------------------------------------------------------- loot and items
    C('loot_explosion', A_LOOT, 'a loot bag of its own explodes', 'the items on the ground are owned; Loot all picks them up'),
    C('loot_stranger', A_LOOT, 'a stranger and a party member drag the loot', 'the stranger refused, the member takes it', pair=1),
    C('loot_explosion_pouch', A_LOOT, 'the Loot Bag and Rarity Autoloot on', 'the Legendary flies, the basics go to the pouch'),
    C('loot_burst', A_LOOT, 'reads the loot burst on the wire', 'explode message against landings, stock effects for a stranger', pair=1),
    C('reward_chest', A_LOOT, 'opens a reward chest', 'the rewards in the bag'),
    C('cursed_chest', A_LOOT, 'opens a cursed chest', 'the curse and the reward', systems=('cursedchest',)),
    C('unique_passive', A_LOOT, 'wears a unique and reads its passive', 'the passive within UNIQUE_TOLERANCE'),
    C('gear_chase', A_LOOT, 'wears the piece whose score knows sets, uniques, jewelry', 'the piece worn'),
    C('craft_found', A_LOOT, 'spends the orbs, gems and runes it dropped', 'the backpack pieces changed'),
    C('craft_orbs', A_LOOT, 'uses crafting orbs on a piece', 'the rarity and modifiers move as the orb says'),
    C('craft_whetstone', A_LOOT, 'uses a whetstone', 'the weapon quality rises'),
    C('craft_sockets', A_LOOT, 'opens sockets', 'the socket count moves'),
    C('craft_gems', A_LOOT, 'sockets a gem', 'the gem shows on the piece'),
    C('craft_supports', A_LOOT, 'puts a support rune in a spell', 'the support shows'),
    C('craft_charms', A_LOOT, 'puts a charm on', 'the charm shows'),
    C('craft_cards', A_LOOT, 'plays a card into the deck', 'the card shows in the deck'),
    C('chore_salvage', A_LOOT, 'breaks a rolled piece down at the bench', 'the materials in the bag'),
    C('stash_move', A_LOOT, 'drags a plain piece onto the stash and takes it out', 'Stash / Redeem by the item\'s place'),
    C('stash_window', A_LOOT, 'opens the stash window', 'tabs, items, the item search'),
    C('pouch_rules', A_LOOT, 'turns a Loot Pouch rule and back', 'the rule reads back'),
    C('autosell_rules', A_LOOT, 'opens the Auto Seller', 'locked without the unlock, else the switch turned and back'),
    B('craft', A_LOOT, 'craft', 'tester_craft', 'one craft visit of O810: a gather, a recipe, an orb, salvage or a fusion', 'the step read back, no finding', systems=('item_fusion', 'orbexchange', 'professions')),
    B('keep', A_LOOT, 'keep', 'testers', 'keeps the bag: wears a better piece, drops junk, sells', 'the bag look after it'),
    # ---------------------------------------------------------------- town and NPCs
    C('tales_read', A_TOWN, 'talks to Archivist Maelis and reads a tale', 'the list of tales, Read, the windows closed'),
    C('pinnacle_read', A_TOWN, 'talks to the Keeper of the Pinnacle', 'the window of the four bosses, Open refused without a set'),
    C('kill_task', A_TOWN, 'takes an offer of the kill task board and abandons it', 'the task is active, then gone'),
    C('gather_walk', A_TOWN, 'buys a pick or a sickle and walks to a ready node', 'the material in the bag'),
    C('flay_walk', A_TOWN, 'uses the knife on a fresh corpse of its kills', 'the Flaying experience rises'),
    C('angle_walk', A_TOWN, 'casts the rod at the nearest fishable water', 'Fishing tries and Angling experience rise'),
    C('chore_trade', A_TOWN, 'sells what it gathered to the Material Broker', 'the gold rises, the material goes'),
    C('chore_candlemarks', A_TOWN, 'buys the cheapest offer at Osric\'s shop', 'the offer in the bag, the candlemarks spent'),
    C('hideout', A_TOWN, 'enters its hideout, places a decoration, removes it, leaves', 'the decoration placed and gone'),
    C('mainquest_walk', A_TOWN, 'the first steps of the main quest: talk, walk, kill, bring', 'the step moves on'),
    B('quest', A_TOWN, 'quest', 'tester_quests', 'the next quest of its log played on foot (O806)', 'a step, a start or a turn-in read back'),
    B('npc', A_TOWN, 'npc', 'tester_quests', 'talks to an NPC no bot talked to yet', 'the NPC answers (silent is a finding)'),
    B('depot', A_TOWN, 'depot', 'tester_home', 'walks to the depot locker, stores loot, takes back what it needs (O807)', 'the locker opened, the stash read again'),
    B('bank', A_TOWN, 'bank', 'tester_home', 'walks to the banker: a deposit, withdrawal or transfer', 'the gold before and after'),
    B('house', A_TOWN, 'house', 'tester_home', 'buys a house at the broker, uses it, leaves it', 'the house rows read back'),
    B('shop', A_TOWN, 'shop', 'testers', 'walks to a shop of the hall (Loot Buyer, Apothecary): hi, trade, bye', 'the trade window opens'),
    B('shops', A_TOWN, 'shops', 'tester_shops', 'an NPC shop its wants name: buy and sell (O814)', 'price, gold and count proofs'),
    B('exchange', A_TOWN, 'exchange', 'tester_shops', 'Iselde Varrow\'s exchange or Veyra\'s flask upgrade', 'the window and the exchange read back'),
    B('explore', A_TOWN, 'explore', 'tester_explore', 'walks to a place no bot reached yet (O803)', 'it got there; what was wrong on the way is a finding'),
    # ---------------------------------------------------------------- economy
    C('chore_gamble', A_ECON, 'buys the cheapest sealed piece at the Gambler', 'the item in the bag, the gold spent'),
    C('gamble_reroll', A_ECON, 'pays for fresh crates at the Gambler', 'the count, the money and the stock move'),
    C('closed_market', A_ECON, 'lists, buys and cancels in the testers\' market book', 'fee and tax as market_config.lua', closed=True, pair=1, systems=('market_orders', 'market_history', 'market_notify')),
    C('closed_bazaar', A_ECON, 'a character listed on the bazaar is locked', 'the login probe refused while listed', closed=True),
    B('market', A_ECON, 'market', 'tester_trade', 'the market at the depot: browse, list, buy (O805)', 'gold and items moved once, the history', closed=True),
    B('trade', A_ECON, 'trade', 'tester_trade', 'a trade window with a tester near (O805)', 'both sides moved, nothing duplicated', pair=1),
    B('auction', A_ECON, 'auction', 'tester_auction', 'the Character Bazaar or the market deeper (O815)', 'the lock, bids, the settle, fee and coins', closed=True),
    B('wager', A_ECON, 'wager', 'tester_wager', 'a roulette spin or the Gambler (O816)', 'the price and the stock against the configs', closed=True),
    # ---------------------------------------------------------------- social
    C('party', A_SOCIAL, 'forms a party with a tester and leaves', 'both see the party, then none', pair=1),
    C('party_xp', A_SOCIAL, 'hunts in a party and reads the shared experience', 'the share as party_xp_core.lua', pair=1),
    C('closed_guards', A_SOCIAL, 'tries what a tester may never do with a player', 'every guard refuses', closed=True),
    C('closed_guild_war', A_SOCIAL, 'the two tester guilds at war', 'the war rows (two guilds of 3 need 6 testers: SKIP with fewer)', closed=True, systems=('guildwar',)),
    C('closed_groupqueue', A_SOCIAL, 'joins the group queue with a tester', 'a run of the group', closed=True, pair=1),
    C('closed_party_finder', A_SOCIAL, 'lists and joins in the Party Finder', 'the listing and the join', closed=True, pair=1),
    B('party_life', A_SOCIAL, 'party', 'tester_social', 'invites a tester near and hunts with it (O804)', 'the invite delivered, the join read back', pair=1),
    B('chat', A_SOCIAL, 'pm', 'tester_social', 'says a line that fits to a friend or a tester near (O804)', 'the line delivered'),
    B('guild', A_SOCIAL, 'guild', 'tester_guild', 'one step of guild life (O808): found, invite, rank, hall', 'the guild rows read back'),
    # ---------------------------------------------------------------- group content
    C('closed_dungeon', A_GROUP, 'plays a dungeon with a tester', 'the boss falls or the run ends by its rules', closed=True, pair=3),
    C('dungeon_difficulty', A_GROUP, 'plays difficulty 2 to 6 unlocked on its progress', 'the monsters scaled', closed=True, pair=3),
    C('weekly_challenge', A_GROUP, 'plays the Weekly Challenge', 'the fixed difficulty, no tester on its boards', closed=True, pair=3),
    C('closed_siege', A_GROUP, 'the two tester guilds play a siege', 'the obelisk contested (the two tester guilds need 6 testers: SKIP with fewer)', closed=True),
    C('closed_guildboss', A_GROUP, 'summons the guild boss', 'the boss hurt', closed=True),
    C('closed_raid', A_GROUP, 'plays the raid with a tester', 'packs and a boss fall', closed=True, pair=1),
    C('pinnacle_party', A_GROUP, 'five bots of different classes fight a pinnacle boss', 'the boss fought to its end', pair=3),
    B('grouprun', A_GROUP, 'grouprun', 'tester_groupcontent', 'a dungeon or raid as a player picks it (O809)', 'played to its end, the rewards read', pair=1),
    # ---------------------------------------------------------------- endgame
    C('rift', A_END, 'opens a rift of its tier', 'the rift answers, monsters fall'),
    C('rift_layout', A_END, 'reads the rift map', 'walkable tiles per monster as the layout model'),
    C('rift_walk', A_END, 'walks a rift on foot to its guardian', 'the guardian falls or the floor is reached'),
    C('greater_rift', A_END, 'opens, seals and fails a Greater Rift Key', 'the key climbs, then drops one'),
    C('closed_altar', A_DAILY, 'lights a test altar underfoot', 'the picked orb effect, its duration and chance', closed=True),
    C('closed_rift_atlas', A_END, 'seals tier one on a fresh level 100 tester (TEST ONLY)', 'new points in the Rift Atlas', closed=True),
    C('closed_greater', A_END, 'reads the Greater Rift boards', 'no tester bot on them', closed=True, systems=('greater_ladder',)),
    # O864 phase 7: the Realm War; while realmwar_config.lua enabled = false the check says SKIP "realm war off"
    C('closed_realmwar', A_END, 'credits one rift of tier 15 to its Realm War side', 'the war points as realm_war_model.py', closed=True),
    # O964: the Wandering Paths; while wandering_paths_config.lua enabled = false the check says SKIP "wandering paths off"
    C('wandering_paths', A_END, 'buys every gold option of a Wandering Path and walks it', 'prices, modifiers, timer and gold as the config and the model', closed=True),
    C('waystone', A_END, 'opens a waystone of its band', 'the atlas answer'),
    C('waystone_run', A_END, 'runs a waystone map', 'its tier\'s monsters, the clear'),
    C('content_rewards', A_END, 'reads the rewards of content it cleared', 'the rewards as the configs'),
    C('wsmap_walk', A_END, 'walks a waystone map from a free arrival tile', 'monsters of its tier fall'),
    C('wsendgame', A_END, 'reads the waystone endgame', 'band bosses, corruption pool, Void Orb loaded'),
    C('tower_walk', A_END, 'climbs two floors of the Infinity Tower', 'the floors end'),
    C('descent_walk', A_END, 'clears two rooms of the Ember Descent', 'the rooms end'),
    C('ascended_walk', A_END, 'the Ascended arena on foot with a sigil', 'the boss hurt'),
    C('omen_walk', A_END, 'the omen arena on foot with an Omen Key', 'the guardian hurt'),
    C('pinnacle_walk', A_END, 'opens a pinnacle boss at the Keeper and fights it', 'fought to its end', systems=('pinnacle',)),
    C('pocket_walk', A_END, 'a pocket boss through the Boss Spawns window', 'the boss falls, the charge spent, the boss point'),
    C('vael_walk', A_END, 'Vael Ashmourn through the TEST ONLY door', 'the boss fought'),
    C('bounty_walk', A_END, 'the smallest hunt contract', 'the counter moves'),
    C('bounty_elite_walk', A_END, 'an elite contract', 'the counter moves'),
    C('bounty_boss_walk', A_END, 'a boss contract at its lair', 'the boss fought when no player is near'),
    # ---------------------------------------------------------------- cosmetics
    C('pets', A_COSM, 'calls its pet and watches it rest', 'the pet follows, rests where the rule says'),
    C('mount_ride', A_COSM, 'a TEST ONLY mount on and off outside a protection zone', 'the speed rises and falls'),
    B('style', A_COSM, 'style', 'tester_style', 'the wardrobe and the Cosmetics window, a new look (O812)', 'the look read back after a relog'),
    # ---------------------------------------------------------------- events and daily
    C('daily_claim', A_DAILY, 'claims the daily reward', 'the reward in the bag, the streak'),
    C('chronicle_walk', A_DAILY, 'opens the Chronicle', 'no tester in the books'),
    C('chore_faction', A_DAILY, 'opens the reputation window and turns tokens in', 'ranks, contracts, tokens'),
    C('chore_pass', A_DAILY, 'claims what its season pass tier holds', 'a tester is on no season board'),
    C('chore_chests', A_DAILY, 'opens the Weekly Chest and the Ember Cache', 'the chest gives a tester nothing; the cache answers'),
    C('invasion_walk', A_DAILY, 'hits during an invasion', 'the hits of a tester are cancelled, no share'),
    C('goblin_walk', A_DAILY, 'chases a treasure goblin of its own', 'the goblin hit', systems=('treasure_goblin',)),
    B('daily', A_DAILY, 'daily', 'tester_daily', 'the daily window, the season pass, the bounty board (O818)', 'claims against its own streak and the config'),
    B('event', A_DAILY, 'event', 'tester_events', 'an event it heard: joined or the reason it stays out (O817)', 'the reward and the texts read'),
    B('weekly', A_DAILY, 'weekly', 'tester_events', 'the weekly windows: chest, class board, upcoming events', 'each reset time against its rule', systems=('weekly_class', 'weeklychest')),
    B('codex', A_DAILY, 'codex', 'tester_codex', 'reads Codex entries and a Bestiary entry (O813)', 'texts, links and pt-BR'),
    B('achieve', A_DAILY, 'achieve', 'tester_codex', 'reads its achievements and wears a title', 'its own counts, the unlocks'),
    # ---------------------------------------------------------------- UI windows by opcode (the opcode rows come from tester_scenarios.json)
    row('helper_info', A_UI, 'asks the TEST ONLY helper for its state', 'the answer holds its level and position', ('probe', 'info', 'info')),
]

# O840: windows that answer only in a state the opcode row does not make (a running rift, a dummy session) or answer on another channel
# (a text line): no answer is the reason, not a FAIL. {opcode name: reason}
OPCODE_STATE = {
    'rift': 'answers query only inside a running rift (rift.lua sendHud); the row runs no rift (rift_walk does)',
    'npcTravel': 'answers travel with a text line or a cancel message, never on the opcode (npc_travel.lua)',
    'trainerMeter': 'watch and reset answer only while the bot trains on a dummy (trainer_meter.lua session); dummy_train does that',
    # live run 2026-12-10: four more windows that answer only in a state the row does not make
    'altar': 'pick answers only an offer of a lit altar the bot stepped on (altar.lua X.pending; the season mechanic, altar_config.lua enabled = false)',
    'slaughter': 'stop, take and leave answer only inside a run of the Slaughtering Grounds (slaughter.lua); the row starts none',
    'ashRite': 'deepen, claim, pedlar and buy answer only inside a running Ashen Rite or with its pedlar near (ashrite.lua; ashrite_config.lua enabled = false)',
    'sessionRecap': 'hello answers only once a login and only with a stored hunt session of an earlier login (2 min or more, away 60 s or more: '
                    'session_recap_config.lua minSeconds, minAwaySeconds)',
}
# live run 2026-12-10: the level a window answers from; a bot under it gets a SKIP with the level, not "no answer" ({opcode name: level}; the
# test holds each to its config)
OPCODE_LEVEL = {'waystoneAtlas': 1100}   # waystone_atlas_config.lua minLevel: below it nothing answers (O368)
# O984: windows a config switch turns off ({opcode name: config file in data/scripts/chaos}). While the file says `enabled = false` the
# server answers nothing on purpose (the January beta keeps one atlas, the Rift Atlas): the row is a SKIP with the switch, not a FAIL
OPCODE_SWITCH = {'waystoneAtlas': 'waystone_atlas_config.lua', 'emberAtlas': 'emberatlas_config.lua'}
SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos')


def switched_off(opname, root=None):
    """the config file of an opcode's switch when that file says enabled = false (the first `enabled =` line), else None"""
    f = OPCODE_SWITCH.get(opname)
    if not f:
        return None
    try:
        with open(os.path.join(root or SCRIPTS, f), encoding='utf-8') as h:
            m = re.search(r'^\s*enabled\s*=\s*(true|false)\s*,', h.read(), re.M)
    except OSError:
        return None
    return f if m and m.group(1) == 'false' else None


# live run 2026-12-10: what a row does before its requests ({opcode name: step}): 'bag' opens the backpack as container 0 (the peek names an
# open container), 'hunt' a short hunt first and a fresh `!tester info` (the query names a monster in view: tester_scenarios.py "$monster")
OPCODE_PREP = {'containerTidy': 'bag', 'monsterbar': 'hunt'}
# O840: the actions a row sends in place of a random pick: the one that always answers (cards.lua answers sync with the cards; seen, toggle
# and open push only when the deck changed)
OPCODE_ACTS = {'cardDeck': ('sync',)}

# the tester_scenarios.json opcodes the static rows already cover by their own step (not a second opcode row for the same window)
OPCODE_SKIP = ()


def scenario_place(table, opname):
    """the place of the system whose opcode this is (systems[..].place), or None"""
    for name, s in sorted((table or {}).get('systems', {}).items()):
        if opname in (s.get('opcodes') or []) and s.get('place') and s.get('kind') not in ('out', 'staff', 'closed'):
            return s['place']
    return None


def opcode_rows(table):
    """one row a window of tester_scenarios.json the bots may send (not `out`, with actions): open it, one to three of its actions"""
    out = []
    for name, e in sorted((table or {}).get('opcodes', {}).items()):
        if e.get('out') or not e.get('actions') or name in OPCODE_SKIP:
            continue
        acts = [a for a in e['actions'] if a not in (e.get('skip') or [])]
        out.append(row('op_' + name, A_UI, 'opens the %s window (opcode %s) and sends %s' % (name, e.get('opcode'), ', '.join(acts[:4]) or 'its actions'),
                       'the server answers an action (the coverage ok count of %s moves)' % ((e.get('systems') or [name])[0]),
                       ('opcode', name), systems=tuple(e.get('systems') or (name,)), level=OPCODE_LEVEL.get(name, 0),
                       hunt=OPCODE_PREP.get(name) == 'hunt'))
        out[-1]['place'] = scenario_place(table, name)
        if name in OPCODE_ACTS:
            out[-1]['acts'] = tuple(a for a in OPCODE_ACTS[name] if a in e['actions'])
        if name in OPCODE_STATE:
            out[-1]['quiet'] = OPCODE_STATE[name]
        off = switched_off(name)
        if off:
            out[-1]['quiet'] = 'switched off (%s enabled = false): the server answers nothing on purpose' % off
        if name in OPCODE_PREP:
            out[-1]['prep'] = OPCODE_PREP[name]
    return out


def covered_systems(rows):
    seen = set()
    for r in rows:
        seen.add(r['key'])
        seen.update(r['systems'])
        if r['via'][0] in ('check', 'behaviour'):
            seen.add(r['via'][1])
    return seen


# the area a "no test yet" row is listed under (default: UI windows by opcode)
NOTEST_AREA = {
    'arenalook': A_COMBAT, 'class_unlocks': A_SPELLS, 'treestats': A_SPELLS, 'build_trends': A_SPELLS,
    'item_codec': A_LOOT, 'item_fusion': A_LOOT, 'itemfinder': A_LOOT, 'chase_pity': A_LOOT, 'exclusives': A_LOOT,
    'store_delivery': A_ECON, 'creator_codes': A_ECON, 'referral': A_ECON, 'orbexchange': A_ECON,
    'community': A_SOCIAL, 'mentor': A_SOCIAL, 'discord': A_SOCIAL, 'reports': A_SOCIAL, 'shadow_mute': A_SOCIAL, 'spectate': A_SOCIAL,
    'instance_limits': A_GROUP, 'uber': A_END, 'harvest_event': A_DAILY, 'xmas_event': A_DAILY, 'xmas_decor': A_DAILY, 'weekend': A_DAILY,
    'newplayer': A_TOWN, 'rumours': A_TOWN,
}


def notest_rows(table, rows):
    """the systems of tester_scenarios.json no bot can test yet: kind `out` (a one-way or judged system) and `staff` (a staff command; testers are
    never staff), when no row covers them; the table's own `why` is the reason"""
    seen = covered_systems(rows)
    out = []
    for name, s in sorted((table or {}).get('systems', {}).items()):
        if s.get('kind') not in ('out', 'staff') or name in seen:
            continue
        why = s.get('why') or ('staff only: testers are never staff' if s.get('kind') == 'staff' else 'no opcode a bot may send')
        out.append(row('nt_' + name, NOTEST_AREA.get(name, A_UI), 'nothing yet', 'nothing yet', ('none', why)))
    return out


def passive_count(table):
    return len([1 for s in (table or {}).get('systems', {}).values() if s.get('kind') == 'passive'])


def build_checklist(table=None, gates=None, closed_keys=()):
    """the whole checklist: the static ROWS, a row per window of `table` (tester_scenarios.json), the "no test yet" rows. `gates`
    (tester_checks.LEVEL_GATES) sets the minimum level of a check row; `closed_keys` (tester_checks.CLOSED_KEYS) marks the closed ones"""
    rows = [dict(r) for r in ROWS]
    for r in rows:
        if r['via'][0] == 'check':
            r['level'] = max(r['level'], int((gates or {}).get(r['via'][1], 0)))
            if r['via'][1] in closed_keys:
                r['closed'] = True
    rows += opcode_rows(table)
    rows += notest_rows(table, rows)
    return rows


def limit_of(r):
    """(seconds, reason) of a row"""
    key = r['via'][1] if r['via'][0] in ('check', 'behaviour') else r['key']
    if key in LIMIT_ROW:
        return LIMIT_ROW[key]
    if r['hunt']:
        return LIMIT_ROW['hunt_short']
    return LIMITS.get(r['via'][0], LIMITS['check'])


def runnable(rows):
    return [r for r in rows if r['via'][0] != 'none']


def select_rows(rows, only):
    """--only a,b of a guided run (the live tester run in CI, server/README.md "Live tester run in CI"): the rows whose key or area is named,
    the "no test yet" rows of those areas too; an empty `only` keeps every row. A name that matches no row is returned in the second value"""
    names = [n.strip() for n in str(only or '').split(',') if n.strip()]
    if not names:
        return list(rows), []
    want = set(names)
    kept = [r for r in rows if r['key'] in want or r['area'] in want]
    seen = {r['key'] for r in rows} | {r['area'] for r in rows}
    return kept, [n for n in names if n not in seen]


# ------------------------------------------------------------------------------------------------ the split
def assign(rows, bots):
    """bots: [{'name', 'cls', 'level'}] in the run's order -> {name: [rows]}. The runnable rows, in area order, are cut into len(bots) slices
    as even as the count allows (each bot owns a part of the list, a quarter of 4). A row for a class (beastmaster_wolf) or above a level goes
    to a bot that has it when its owner has not; the long rows (limit >= LONG) and the `last` rows go to the end of each list. A pair row
    names its partners: the next bots of the ring (testers of this run only). Each row of the result is a copy with 'bot' and 'partners'"""
    names = [b['name'] for b in bots]
    if not names:
        return {}
    by = {b['name']: b for b in bots}
    order = {a: i for i, a in enumerate(AREAS)}
    todo = sorted(runnable(rows), key=lambda r: order.get(r['area'], len(AREAS)))
    n = len(names)
    out = {nm: [] for nm in names}
    start = 0
    for i, nm in enumerate(names):
        size = len(todo) // n + (1 if i < len(todo) % n else 0)
        for r in todo[start:start + size]:
            out[nm].append(dict(r, bot=nm))
        start += size
    for nm in names:
        for r in list(out[nm]):
            owner = by[nm]
            want = None
            if r['classes'] and owner.get('cls') not in r['classes']:
                want = next((b['name'] for b in bots if b.get('cls') in r['classes']), None)
            elif r['level'] and int(owner.get('level') or 0) < r['level']:
                fit = [b for b in bots if int(b.get('level') or 0) >= r['level']]
                want = fit[0]['name'] if fit else None
            if want and want != nm:
                out[nm].remove(r)
                out[want].append(dict(r, bot=want))
    for i, nm in enumerate(names):
        rs = out[nm]
        rs.sort(key=lambda r: (r['last'], limit_of(r)[0] >= LONG, order.get(r['area'], len(AREAS))))
        for r in rs:
            k = min(r['pair'], n - 1)
            j = names.index(nm)
            r['partners'] = [names[(j + 1 + m) % n] for m in range(k)]
    return out


# ------------------------------------------------------------------------------------------------ the bots of the run
class GuidedHub:
    """who is in a row ('row'), between two rows ('idle'), held as a partner ('held', by whom) or through its list ('done')"""

    def __init__(self, names=()):
        self.state = {n: 'idle' for n in names}
        self.by = {}

    def add(self, name):
        self.state.setdefault(name, 'idle')

    def begin(self, name):
        """the bot starts a row: False while another bot holds it as a partner"""
        if self.state.get(name) == 'held':
            return False
        self.state[name] = 'row'
        return True

    def end(self, name):
        if self.state.get(name) == 'row':
            self.state[name] = 'idle'

    def finish(self, name):
        """the bot is through its list; held as a partner it is 'done' again when the pair row lets it go"""
        if self.state.get(name) == 'held':
            self.by[name] = (self.by[name][0], 'done')
        else:
            self.state[name] = 'done'

    def held_by(self, name):
        return self.by.get(name) if self.state.get(name) == 'held' else None

    def claim(self, owner, partners):
        """every partner between two rows (or through its list) is held by `owner` at once -> True; else nothing is held"""
        if any(self.state.get(p) not in ('idle', 'done') for p in partners):
            return False
        for p in partners:
            self.by[p] = (owner, self.state[p])
            self.state[p] = 'held'
        return True

    def release(self, owner):
        for p, (o, was) in list(self.by.items()):
            if o == owner:
                self.state[p] = 'idle' if was == 'idle' else was
                del self.by[p]

    def free_for(self, name, asker):
        """io.partner of testers.py: a bot of the guided run is a partner only for the bot that holds it (its pair row claimed it); a bot
        that is not in the run is left to the old rules"""
        st = self.state.get(name)
        if st is None:
            return True
        return st == 'held' and self.by.get(name, (None,))[0] == asker

    def all_done(self):
        return all(s == 'done' for s in self.state.values())


# ------------------------------------------------------------------------------------------------ one bot's list
class GuidedRun:
    """the rows of one bot. run(io) goes on after a death and a new login (the attempts are kept). io (duck typed, testers.py GuidedIO):
      io.alive() -> bool                 the bot is in game
      io.closed_on() -> bool             closed test mode is on for this run (the --closed run and the server's switch)
      io.level() -> int, io.cls          the bot now
      io.online(name) -> bool            a partner is in game
      await io.attempt(row) -> (status, reason, fallbacks)   status OK / FAIL / SKIP, or 'died' (cut off by the bot's death)
      await io.timed_out(row)            clean-up after a try cut by its time limit (locks, paused rotation)
      io.supplies_low() -> bool, await io.restock() -> str   the gear-up of O658 when the potions run low
      await io.short_hunt(seconds) -> str                    a short hunt for a row that asks for it
      await io.sleep(s), io.now(), io.log(text), io.show(row, last, todo)
    """

    def __init__(self, name, rows, hub=None, seed=0, sink=None):
        self.name = name
        self.rows = list(rows)
        self.hub = hub or GuidedHub([name])
        self.hub.add(name)
        self.i = 0
        self.tries = {}        # row key -> attempts made
        self.notes = {}        # row key -> the reasons of its failed attempts
        self.results = []      # {'area', 'key', 'bot', 'result', 'seconds', 'reason', 'fallbacks', 'tries'}
        self.last = None
        self.rng = random.Random(7919 * (seed + 1))
        self.sink = sink       # the run's results: a function (dict) called once per row verdict
        self.supplies = 0
        self.hunts = 0
        self.spent = {}        # row key -> seconds of its attempts

    @property
    def finished(self):
        return self.i >= len(self.rows)

    def todo(self):
        return self.rows[self.i:]

    def verdict(self, r, result, reason, fallbacks=0):
        d = {'area': r['area'], 'key': r['key'], 'bot': self.name, 'result': result, 'seconds': int(round(self.spent.get(r['key'], 0.0))),
             'reason': str(reason or '')[:200], 'fallbacks': int(fallbacks or 0), 'tries': self.tries.get(r['key'], 0)}
        self.results.append(d)
        self.last = d
        self.i += 1
        if self.sink is not None:
            self.sink(d)
        return d

    def finish(self, why):
        """the rows it did not reach: SKIP with `why` (the run ended)"""
        while not self.finished:
            self.verdict(self.rows[self.i], SKIP, why)
        self.hub.finish(self.name)

    async def hold_while_held(self, io):
        """a partner of another bot's pair row waits for it (the guard fights and heals); not a stand of its own"""
        while self.hub.held_by(self.name) and io.alive():
            await io.sleep(1.0)

    async def claim(self, io, r):
        """the partners of a pair row held for it -> None, or the SKIP reason"""
        parts = list(r.get('partners') or [])
        if not parts:
            return None if not r['pair'] else 'no partner: the run has one bot (a pair row needs %d)' % r['pair']
        off = [p for p in parts if not io.online(p)]
        if off:
            return 'partner %s not in game' % ', '.join(off)
        t0 = io.now()
        while io.alive():
            await self.hold_while_held(io)
            if self.hub.claim(self.name, parts):
                return None
            if io.now() - t0 >= PAIR_WAIT[0]:
                return 'partner busy: %s did not end its row within %d s' % (', '.join(parts), PAIR_WAIT[0])
            await io.sleep(2.0)
        return 'the bot left the game while it waited for its partner'

    async def run(self, io):
        """True when the list is through; False when the bot left the game (the next login goes on)"""
        while not self.finished:
            if not io.alive():
                return False
            await self.hold_while_held(io)
            if not io.alive():
                return False
            r = self.rows[self.i]
            io.show(r, self.last, self.todo())
            why = self.precheck(io, r)
            if why:
                self.verdict(r, SKIP, why)
                io.log('SKIP %s: %s' % (r['key'], why))
                continue
            if io.supplies_low():
                self.supplies += 1
                try:
                    note = await asyncio.wait_for(io.restock(), SUPPLY_LIMIT[0])
                except asyncio.TimeoutError:
                    note = 'the restock took over %d s' % SUPPLY_LIMIT[0]
                io.log('supplies before %s: %s' % (r['key'], note))
                if not io.alive():
                    return False
            if r['hunt']:
                self.hunts += 1
                io.log('short hunt before %s: %s' % (r['key'], await io.short_hunt(SHORT_HUNT[0])))
                if not io.alive():
                    return False
            if r['pair']:
                why = await self.claim(io, r)
                if why:
                    self.verdict(r, SKIP, why)
                    io.log('SKIP %s: %s' % (r['key'], why))
                    continue
            done = await self.attempt(io, r)
            if r['pair']:
                self.hub.release(self.name)
            if not done:
                return False
            await io.sleep(0.3 + 1.7 * (self.rng.random() ** 2))   # a person's short pause before the next row
        self.hub.finish(self.name)
        return True

    def precheck(self, io, r):
        """the SKIP reason before any walk, or None"""
        if r['closed'] and not io.closed_on():
            return 'closed mode off'
        if r['classes'] and io.cls not in r['classes']:
            return 'class %s only (no bot of it in the run)' % ' / '.join(r['classes'])
        if r['level'] and int(io.level() or 0) < r['level']:
            return 'level %d: opens at level %d (no bot of the run has it)' % (int(io.level() or 0), r['level'])
        return None

    async def attempt(self, io, r):
        """one try of the row (and the retry after a failure) -> True when the row has its verdict, False when the bot left the game"""
        key = r['key']
        limit = limit_of(r)[0]
        while True:
            self.tries[key] = self.tries.get(key, 0) + 1
            self.hub.begin(self.name)
            t0 = io.now()
            try:
                status, reason, fb = await asyncio.wait_for(io.attempt(r), limit)
            except asyncio.TimeoutError:
                status, reason, fb = FAIL, 'time limit %d s (%s)' % (limit, limit_of(r)[1]), 0
                await io.timed_out(r)
            except Exception as e:  # noqa: BLE001 - a step that breaks is a failed try, not the end of the run
                status, reason, fb = FAIL, 'the step broke: %s' % e, 0
            finally:
                self.hub.end(self.name)
            self.spent[key] = self.spent.get(key, 0.0) + max(0.0, io.now() - t0)
            fbs = self.notes.setdefault('fb:' + key, [0])
            fbs[0] += int(fb or 0)
            if status in (OK, SKIP):
                d = self.verdict(r, status, reason, fbs[0])
                io.log('%s %s (%d s%s)%s' % (status.upper(), key, d['seconds'], ', %d helper teleport(s)' % fbs[0] if fbs[0] else '',
                                             ': ' + d['reason'] if d['reason'] else ''))
                return True
            first = self.tries[key] <= RETRIES
            self.notes.setdefault(key, []).append(reason if status != 'died' else 'the bot died in the row')
            if status == 'died':
                if first:
                    io.log('the bot died in %s: tried once more after the next login' % key)
                    return False
                d = self.verdict(r, SKIP, 'the bot died in both tries (%s)' % '; '.join(self.notes[key])[:180], fbs[0])
                io.log('SKIP %s: %s' % (key, d['reason']))
                return True
            if first:
                io.log('try %d of %s failed: %s; once more' % (self.tries[key], key, reason))
                if not io.alive():
                    return False
                continue
            d = self.verdict(r, FAIL, reason if len(set(self.notes[key])) == 1 else ' / '.join(self.notes[key]), fbs[0])
            io.log('FAIL %s (%d s): %s' % (key, d['seconds'], d['reason']))
            return True


# ------------------------------------------------------------------------------------------------ the report
def new_state(rows, plan, table=None):
    """run.json `guided`: the plan (row -> bot) and the rows no bot can test yet"""
    return {'plan': {nm: [r['key'] for r in rs] for nm, rs in plan.items()},
            'notest': [{'area': r['area'], 'key': r['key'], 'reason': r['via'][1]} for r in rows if r['via'][0] == 'none'],
            'passive': passive_count(table), 'rows': [], 'supplies': 0, 'hunts': 0}


def report_lines(d):
    """the section "Guided run (O820)" of the report (d: run.json `guided`)"""
    if not d:
        return []
    rows = list(d.get('rows') or [])
    nt = list(d.get('notest') or [])
    tot = {k: 0 for k in RESULTS}
    for r in rows:
        tot[r.get('result')] = tot.get(r.get('result'), 0) + 1
    tot[NOTEST] += len(nt)
    planned = sum(len(v) for v in (d.get('plan') or {}).values())
    out = ['== Guided run (O820)',
           '  totals: OK %d, FAIL %d, SKIP %d, no test yet %d (%d rows planned for %d bots, %d with a verdict)' % (
               tot[OK], tot[FAIL], tot[SKIP], tot[NOTEST], planned, len(d.get('plan') or {}), len(rows)),
           '  supplies bought between rows: %d; short hunts: %d; helper teleports in place of walking: %d' % (
               int(d.get('supplies') or 0), int(d.get('hunts') or 0), sum(int(r.get('fallbacks') or 0) for r in rows))]
    order = {a: i for i, a in enumerate(AREAS)}
    rank = {FAIL: 0, SKIP: 1, OK: 2}
    rows.sort(key=lambda r: (rank.get(r.get('result'), 3), order.get(r.get('area'), 99), str(r.get('key'))))
    fails = [r for r in rows if r.get('result') == FAIL]
    if fails:
        out.append('  FAIL rows (%d):' % len(fails))
        for r in fails:
            out.append('    FAIL %s / %s (%s, %d s, %d tries): %s' % (r['area'], r['key'], r['bot'], r.get('seconds', 0), r.get('tries', 0), r.get('reason', '')))
    out.append('  %-20s %-28s %-11s %-11s %6s  %s' % ('area', 'row', 'bot', 'result', 'secs', 'reason'))
    for r in rows:
        out.append('  %-20s %-28s %-11s %-11s %6d  %s' % (str(r.get('area'))[:20], str(r.get('key'))[:28], str(r.get('bot'))[:11],
                                                         str(r.get('result')).upper(), int(r.get('seconds') or 0),
                                                         (str(r.get('reason') or '') + (' (%d helper teleport(s))' % r['fallbacks'] if r.get('fallbacks') else ''))[:120]))
    for r in sorted(nt, key=lambda r: (order.get(r.get('area'), 99), r.get('key'))):
        out.append('  %-20s %-28s %-11s %-11s %6s  %s' % (str(r.get('area'))[:20], str(r.get('key'))[:28], '-', 'NO TEST YET', '-', str(r.get('reason'))[:120]))
    if d.get('passive'):
        out.append('  passive systems: %d (no window of their own; the hunts and fights of the rows above exercise them)' % int(d['passive']))
    return out
