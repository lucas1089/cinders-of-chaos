#!/usr/bin/env python3
"""The system checks of the tester bots (O110; server/README.md "Tester bots", System checks).

testers.py run --checks: each bot, once per run, takes the checks that apply to its class and asserts something about a
system the coverage layer (tester_scenarios.py: requests and places) only touches: summons and pets, the Necromancer's
minions, the Beastmaster's wolf, party play and its shared experience, rifts and their layouts, waystone runs (tier and
modifiers), the content rewards of both, waystones, the cursed chest, reward chests, and the Auto setup spell
list of the class, and the line spell quest (O263: hunt, fragments, the trial at Archivist Odrenna, the spell in the class's spell
and Auto setup data). A check that fails prints one line, "BUG <check>: <what> (<bot>, <class>)", in the report, in
run.json ("checks") and in the log. A check that cannot run (no spell yet, no partner, no pet, the system is not in the
server) is SKIP with the reason: nothing is faked.

O86 (the Beastmaster wolf and its owner took each other for enemies; the cause was never seen): the summon checks watch
the summons of a bot for 20 seconds and fail on a summon that targets its owner, a party member or their summons, on an
owner that holds a summon as target, and on allies left in the engine target list of a summon (the helper counts them,
`!tester summons`). The same rules run in the helper's loop for every tester with a summon, all the time
("[tester-anomaly] summon_targets_owner" ...).

No god command, no development key: the checks use the helper's `!tester` commands (a TEST ONLY script that acts only on
"Tester Xxx" characters with the tester storage), spell words, party packets and the requests a client window sends.

The pure flow lives here and talks to the game through an `io` object (testers.py CheckIO): async helper(command, kind,
wait) -> the helper's answer dict or None; async say(text); async sleep(seconds); alive(); async request(opname, action,
data, expect, timeout) -> the answer or None ("*" in expect: any action); async party(action, other) with action
"form" | "share" | "unshare" | "leave" (True when both packets could be sent); async partner() -> the name of another bot in game or None;
go(place) -> True ('town' / 'hunt' through the helper); autosetup() -> the rotation table (load_table) or None; spells() ->
{id: {level, vocations, name}} of the server. The tests (tester_checks_test.py) give it a
mocked server. Standard library only.
"""
import asyncio
import json
import math
import os
import re
import time

import tester_fight as FT

PASS, FAIL, SKIP = 'pass', 'fail', 'skip'
STATUSES = (FAIL, PASS, SKIP)
NPC_CHANNEL = 12   # TALKTYPE_PRIVATE_PN: what a player says to the NPC it has greeted goes in the NPC channel (npchandler.lua ignores a plain say from a focused player)

WATCH = 20.0        # seconds a summon is watched for a wrong target
LOOK = 2.0          # seconds between two looks
SETTLE = 3.0        # seconds after a cast, a teleport or a party change before the first look (the server's purge runs at 0.5 s)
ANSWER = 6.0
QUEST_WAIT = 12.0   # one answer of `!tester spellquest`: the quest check sends 25 commands, the first live run of 100 bots lost 4 % of
                    # all helper commands to a busy server (O579), and a quest is no fault of the game for a late answer
CROWD_TRIES = 3     # `enter npc` finds no free tile round the NPC (the other testers crowd her stall): asked again this often
CROWD_WAIT = 4.0    # seconds between the asks
QUEST_LEVEL = 500   # the level of the first line spell quest (spellquest_config.lua quests[1].level)
QUEST_LEVELS = (500, 800, 1200)  # spellquest_config.lua quests[n].level, in order
QUEST_GOLD = 2000   # gold per level to the bank when a spell quest is done (spellquest_config.lua reward.goldPerLevel)

# class (vocation name of vocations.xml) -> the summon spell words (spells_chaos.xml) and the check that owns it
SUMMONERS = {
    'Beastmaster': ('vael ferh', 'beastmaster_wolf', 2),   # Wild Bond: a war wolf, 2 from level 400
    'Necromancer': ('vael oss', 'necro_minions', 5),       # Raise Dead
    'Lich': ('vael oss', 'necro_minions', 5),
    'Bone Lord': ('vael oss', 'necro_minions', 5),
}
SIDES_BAD = ('owner', 'ally', 'summon')   # what a summon must never have as its target


def class_key(name):
    return ''.join(ch for ch in str(name or '').lower() if ch.isalnum())


def snapshot_problems(snap):
    """[text] for one `!tester summons` answer: every wrong side in it"""
    out = []
    if not isinstance(snap, dict):
        return out
    for s in snap.get('summons') or []:
        if s.get('target') in SIDES_BAD:
            out.append('%s #%s targets %s' % (s.get('name', 'summon'), s.get('id', '?'),
                                              'its owner' if s['target'] == 'owner' else 'an ally (%s)' % s['target']))
        if int(s.get('listedAllies') or 0) > 0:
            out.append('%s #%s has %d allies in its engine target list' % (
                s.get('name', 'summon'), s.get('id', '?'), int(s['listedAllies'])))
    if snap.get('ownerTarget') == 'summon':
        out.append('the owner holds its own or a party member\'s summon as target')
    return out


class Result:
    def __init__(self, check, bot, cls, status, detail='', fallbacks=None):
        self.check, self.bot, self.cls, self.status, self.detail = check, bot, cls, status, detail
        self.fallbacks = list(fallbacks or [])   # helper teleports used in place of walking (O589), counted by the report

    def bug_line(self):
        return 'BUG %s: %s (%s, %s)' % (self.check, self.detail, self.bot, self.cls) if self.status == FAIL else None

    def as_dict(self):
        d = {'check': self.check, 'bot': self.bot, 'class': self.cls, 'status': self.status, 'detail': self.detail}
        if self.fallbacks:
            d['fallbacks'] = list(self.fallbacks)
        return d


# ------------------------------------------------------------------------------------------------ the checks
async def watch_summons(io, seconds):
    """looks at the summons of the bot every LOOK seconds; (problems, last snapshot)"""
    problems, last = [], None
    waited = 0.0
    while waited <= seconds and io.alive():
        snap = await io.helper('summons', 'summons', ANSWER)
        if isinstance(snap, dict) and not snap.get('err'):
            last = snap
            for p in snapshot_problems(snap):
                if p not in problems:
                    problems.append(p)
        await io.sleep(LOOK)
        waited += LOOK
    return problems, last


def not_at_hunt(io):
    """the skip text when io.go('hunt') failed, with the helper's own reason (a spot too high, no answer)"""
    why = getattr(io, 'go_err', None)
    return 'the helper did not bring the bot to its hunt spot' + (' (%s)' % str(why)[:80] if why else '')


async def check_summons(io, name, cls, level):
    """the class's own summon: cast it, watch it, then teleport (the leash and the portal paths) and watch again"""
    words, check, cap = SUMMONERS[cls]
    if not await io.go('hunt'):
        return Result(check, name, cls, SKIP, not_at_hunt(io))
    await io.say(words)
    await io.sleep(SETTLE)
    snap = await io.helper('summons', 'summons', ANSWER)
    if not isinstance(snap, dict) or snap.get('err'):
        return Result(check, name, cls, SKIP, 'no answer to !tester summons')
    count = int(snap.get('count') or 0)
    if count == 0:
        return Result(check, name, cls, SKIP, 'no summon after "%s" (level %s: not learned, no mana or on cooldown)' % (words, level))
    if count > cap + 1:
        return Result(check, name, cls, FAIL, '%d summons after one cast, the cap is %d' % (count, cap))
    problems, _ = await watch_summons(io, WATCH)
    if problems:
        return Result(check, name, cls, FAIL, '; '.join(problems[:3]))
    # teleport away and back (town portal, leash): the engine lists everybody in sight again
    if await io.go('town'):
        await io.sleep(SETTLE)
        await io.go('hunt')
        await io.sleep(SETTLE)
        problems, last = await watch_summons(io, 6.0)
        if problems:
            return Result(check, name, cls, FAIL, 'after a teleport: ' + '; '.join(problems[:3]))
    return Result(check, name, cls, PASS, '%d summon(s), no wrong target in %d s and after a teleport' % (count, int(WATCH)))


PET_REST = {'pz': 'a protection zone', 'zone': 'a zone without pets', 'summons': 'the bot has other summons'}


def pet_rest_text(live):
    """why the helper's !tester pet answer shows no live pet: a rest rule, a cooldown, or none known"""
    if live.get('rest'):
        return 'rests: ' + PET_REST.get(live['rest'], str(live['rest']))
    if int(live.get('deathLeft') or 0) > 0:
        return 'death cooldown %s s' % live['deathLeft']
    if int(live.get('summonLeft') or 0) > 0 and not live.get('live'):
        return 'call cooldown %s s' % live['summonLeft']
    if not live:
        return 'no answer to !tester pet'
    return 'no rule of the game says why'


async def check_pets(io, name, cls, level):
    """call out a pet the character owns, it is a summon of the bot and never targets it; dismiss it"""
    state = await io.request('pets', 'get', {}, ['state'], ANSWER)
    if not state:
        return Result('pets', name, cls, SKIP, 'no answer from the pets window (below its level gate or not installed)')
    data = state.get('data') or {}
    owned = [p.get('species') or p.get('key') for p in data.get('pets') or [] if isinstance(p, dict)]
    owned = [o for o in owned if o]
    if not owned:
        # a pet of the helper (ChaosPets.grant): before, every bot read "owns no pet" and the check never ran
        g = await io.helper('pet', 'pet', ANSWER)
        if g and g.get('owns'):
            state = await io.request('pets', 'get', {}, ['state'], ANSWER) or {}
            owned = [p.get('species') or p.get('key') for p in (state.get('data') or {}).get('pets') or [] if isinstance(p, dict)]
            owned = [o for o in owned if o] or [g.get('key')]
    if not owned:
        return Result('pets', name, cls, SKIP, 'the bot owns no pet')
    if not await io.go('hunt'):
        return Result('pets', name, cls, SKIP, not_at_hunt(io))
    await io.request('pets', 'summon', {'species': owned[0]}, ['state'], ANSWER)
    await io.sleep(SETTLE)
    live = await io.helper('pet', 'pet', ANSWER) or {}
    cid = live.get('cid')
    if not cid:
        why = pet_rest_text(live)
        return Result('pets', name, cls, SKIP, 'the pet did not come out (%s)' % why)
    snap = await io.helper('summons', 'summons', ANSWER)
    if not snap or snap.get('err'):
        return Result('pets', name, cls, SKIP, 'no answer to !tester summons')
    if not any(s.get('id') == cid for s in snap.get('summons') or []):
        await io.request('pets', 'dismiss', {}, ['state'], ANSWER)
        return Result('pets', name, cls, FAIL, 'the pet (creature %s) is out but not a summon of the bot' % cid)
    problems, _ = await watch_summons(io, 10.0)
    await io.request('pets', 'dismiss', {}, ['state'], ANSWER)
    await io.sleep(1.5)
    after = await io.helper('summons', 'summons', ANSWER)
    if problems:
        return Result('pets', name, cls, FAIL, '; '.join(problems[:3]))
    # the pet by its creature id: a Necromancer's minions stay out after the pet's dismiss (before: the first summon by name)
    if after and any(s.get('id') == cid for s in after.get('summons') or []):
        return Result('pets', name, cls, FAIL, 'the pet is still out after dismiss')
    return Result('pets', name, cls, PASS, 'pet %s: out, no wrong target, gone after dismiss' % owned[0])


PARTNER_GONE = 'this bot or its partner died or logged in again during the check (no party to read)'


def partner_kept(io, other):
    """io.partner_kept(other): both bots still in game with the creature ids of the form (True for an io without it)"""
    f = getattr(io, 'partner_kept', None)
    return True if f is None else bool(f(other))


async def check_party(io, name, cls, level):
    """two bots form a party and leave it: the helper sees the size; a bot with a summon keeps its sides in the party"""
    other = await io.partner()
    if not other:
        return Result('party', name, cls, SKIP, 'no free bot in game (none online, or all in another party check)')
    if not await io.party('form', other):
        return Result('party', name, cls, SKIP, 'the invite could not be sent')
    await io.sleep(SETTLE)
    p = await io.helper('party', 'party', ANSWER)
    if not p or p.get('err'):
        await io.party('leave', other)
        return Result('party', name, cls, SKIP, 'no answer to !tester party')
    if int(p.get('size') or 0) < 2:
        await io.party('leave', other)
        if not partner_kept(io, other):
            return Result('party', name, cls, SKIP, PARTNER_GONE)
        return Result('party', name, cls, FAIL, 'invited %s, joined, the party has %s member(s)' % (other, p.get('size')))
    detail = 'party of %s' % p.get('size')
    if cls in SUMMONERS:
        words = SUMMONERS[cls][0]
        await io.say(words)
        await io.sleep(SETTLE)
        problems, last = await watch_summons(io, 12.0)
        if problems:
            await io.party('leave', other)
            return Result('party', name, cls, FAIL, 'in a party: ' + '; '.join(problems[:3]))
        detail += ', summons keep their sides'
    await io.party('leave', other)
    await io.sleep(SETTLE)
    p = await io.helper('party', 'party', ANSWER)
    if p and not p.get('err') and int(p.get('size') or 0) >= 2:
        if not partner_kept(io, other):
            return Result('party', name, cls, SKIP, PARTNER_GONE)
        return Result('party', name, cls, FAIL, 'left the party, the helper still sees %s members' % p.get('size'))
    return Result('party', name, cls, PASS, detail + ', and gone after leaving')


async def check_rift(io, name, cls, level):
    """the helper gives a rift key and enters; the answer must say so, then back to the hunt"""
    r = await io.helper('enter rift 1', 'enter', 8.0)
    await io.go('hunt')
    if not r:
        return Result('rift', name, cls, SKIP, 'no answer to !tester enter rift')
    if r.get('err'):
        return Result('rift', name, cls, FAIL, 'enter rift: %s' % str(r['err'])[:80])
    # the rift window answers a query only inside a run (rift.lua ChaosRiftExtended); the run itself is check rift_layout
    if r.get('held') is False and r.get('bagFull'):
        return Result('rift', name, cls, SKIP, 'the bag is full: the tier %s key went to the inbox or the ground (by design)' % r.get('tier'))
    if r.get('held') is False:
        return Result('rift', name, cls, FAIL, 'a rift key of tier %s was given, the backpack holds none' % r.get('tier'))
    if r.get('held') is None:
        return Result('rift', name, cls, SKIP, 'key given; the helper does not read it back (old helper file)')
    return Result('rift', name, cls, PASS, 'a tier %s key reached the backpack' % r.get('tier'))


async def check_opcode(io, name, cls, level, check, opname, action, data=None):
    q = await io.request(opname, action, data or {}, ['*'], ANSWER)
    if q is None:
        return Result(check, name, cls, SKIP, '%s %s: no answer (level gate, or not installed)' % (opname, action))
    if (q.get('data') or {}).get('err'):
        return Result(check, name, cls, FAIL, '%s %s answered an error: %s' % (opname, action, str(q['data']['err'])[:80]))
    return Result(check, name, cls, PASS, '%s %s answered' % (opname, action))


async def check_waystone(io, name, cls, level):
    r = await check_opcode(io, name, cls, level, 'waystone', 'waystoneAtlas', 'open')
    if r.status == SKIP:   # O984: the Waystone Atlas is switched off for the beta: no answer is the switch, said by name
        import tester_guided as TGD
        off = TGD.switched_off('waystoneAtlas')
        if off:
            r.detail = 'the Waystone Atlas is switched off (%s enabled = false, O984)' % off
    return r


# ------------------------------------------------------------------------------------------ O110: runs and rewards
WAYSTONE_TIERS = (2, 8, 14)   # one tier per band of waystone_tiers_config.lua (low 1-5, mid 6-10, high 11-15)
LOOT_TIER = 8
HELPER_WAIT = 15.0


def tier_level(tier):
    """the level of a waystone run: 1100 at tier I, 100 more per tier up to 2500 (owner 2026-10-23; waystone_tiers_config.lua)"""
    return 1000 + 100 * tier


def bonus_percent(lines):
    """the party frames' bonus in percent for n class lines (party_xp_core.lua bonusPercent); the stock 20 % for none"""
    if lines < 1:
        return 20
    if lines == 1:
        return 20
    n = min(lines, 5)
    return n * (5 * (n - 1) + 10)


def share_expected(lines, size, exp=1000):
    """what Party:onShareExperience pays one member for `exp`: ceil(exp x (100 + bonus) / 100 / members)"""
    return -(-(exp * (100 + bonus_percent(lines))) // (100 * max(1, size)))


def party_share_problems(p):
    """[text] for one `!tester party` answer of a party whose leader switched shared experience on"""
    out = []
    if not p.get('shareActive'):
        out.append('the leader switched shared experience on, the party says it is off')
    lines, size = int(p.get('lines') or 0), int(p.get('size') or 0)
    if p.get('shareOf1000') is not None and lines >= 1:
        want = share_expected(lines, size)
        if int(p['shareOf1000']) != want:
            out.append('1000 experience pays %s to a member, the rule (%d class line(s), %d members, +%d%%) gives %d' % (
                p['shareOf1000'], lines, size, bonus_percent(lines), want))
    hard = [x for x in p.get('problems') or [] if x.get('kind') in ('level', 'range')]
    if p.get('shareEnabled') and hard:
        out.append('shared experience works while %s %s' % (hard[0].get('name', '?'), 'is below two thirds of the highest level'
                                                             if hard[0].get('kind') == 'level' else 'is out of range'))
    # off with no problem the helper sees is no failure: the engine also needs an attack or a heal of each member since
    # it joined (Party ticksMap); the helper only sees the fight condition (live run 2026-10-31)
    return out


def party_gone(p, name):
    """True when a `!tester party` answer shows no party of two or more with this bot as the leader"""
    return int(p.get('size') or 0) < 2 or p.get('leader') != name


def party_state(p):
    """the facts behind a party_xp verdict, for the failure text: size, leader, where the leader stood"""
    return 'party of %s, leader %s, leader in a fight outside a protection zone: %s, in a protection zone: %s' % (
        p.get('size', 0), p.get('leader'), bool(p.get('leaderBlocked')), bool(p.get('leaderPz')))


KILL_TOLERANCE = 0.05


def shared_kill_problems(kill, share_of_1000):
    """(skip text or None, [problems]) for the "kill" part of `!tester party kill`: a real kill with the share as the
    leader set it, then a solo kill. Working share: both gain, the leader's gain against the solo kill is what
    Party:onShareExperience pays (share_of_1000 / 1000, within KILL_TOLERANCE). Share off: the partner gains nothing.
    A solo kill never pays the partner."""
    if not kill:
        return 'no answer to !tester party kill (an old helper file, or the bot died)', []
    if kill.get('err'):
        return 'no shared kill: %s' % kill['err'], []
    sh, so = kill.get('shared') or {}, kill.get('solo') or {}
    for k in (sh, so):
        if k.get('err'):
            return 'no shared kill: %s' % k['err'], []
        if not k.get('dead'):
            return 'the %s did not die in the kill (health %s -> %s%s%s)' % (
                kill.get('monster', 'monster'), k.get('hp'), k.get('hpLeft'), ', leader in a protection zone' if k.get('pz')
                else '', ', ' + k['hitErr'] if k.get('hitErr') else ''), []
    if int(so.get('leader') or 0) <= 0:
        return 'the solo kill paid the leader nothing (no experience from this monster here)', []
    out = []
    if int(so.get('partner') or 0) != 0 and not so.get('partnerHit'):
        out.append('a solo kill of the leader paid the partner %s experience' % so['partner'])
    if sh.get('enabled'):
        if int(sh.get('partner') or 0) <= 0:
            out.append('a kill with the share working paid the partner nothing')
        if share_of_1000:
            got = int(sh.get('leader') or 0) / float(so['leader'])
            want = int(share_of_1000) / 1000.0
            if abs(got / want - 1) > KILL_TOLERANCE:
                out.append('the leader got %.0f%% of a solo kill with the share working, Party:onShareExperience pays %.0f%%' % (
                    got * 100, want * 100))
    elif int(sh.get('partner') or 0) > 0 and not sh.get('partnerHit'):
        # a partner that hit the monster earns its damage share without the share (engine rule, no failure)
        out.append('the partner got %s experience from a kill with the share not working' % sh['partner'])
    return None, out


async def check_party_xp(io, name, cls, level):
    """party XP sharing: two bots form a party, the leader (this bot) switches shared experience on (packet 0xA8); the helper
    reads the party: the switch took, what the game's Party:onShareExperience pays for 1000 experience is
    ceil(1000 x (1 + class line bonus) / members), and the engine's verdict agrees with the rules (nobody below two
    thirds of the highest level, within 30 tiles and 1 floor, in a fight): not working while a member fails level or
    range (off with no problem seen is no failure: the engine also needs each member's attack or heal since the join). A
    verdict seen in two looks 3 s apart. Left again at the end."""
    other = await io.partner()
    if not other:
        return Result('party_xp', name, cls, SKIP, 'no free bot in game (none online, or all in another party check)')
    if not await io.party('form', other):
        return Result('party_xp', name, cls, SKIP, 'the invite could not be sent')
    await io.sleep(SETTLE)
    try:
        p = await io.helper('party', 'party', ANSWER)
        if not p or p.get('err'):
            return Result('party_xp', name, cls, SKIP, 'no answer to !tester party')
        if int(p.get('size') or 0) < 2:
            return Result('party_xp', name, cls, SKIP, 'the party was not formed (%s member(s))' % p.get('size'))
        if p.get('leader') != name:
            return Result('party_xp', name, cls, SKIP, 'this bot is not the leader (%s is)' % p.get('leader'))
        if 'shareActive' not in p:
            return Result('party_xp', name, cls, SKIP, 'the helper does not report the shared experience (old helper file)')
        # the engine takes the switch in a fight only in a protection zone (Game::playerEnableSharedPartyExperience),
        # and a hunting bot is in one: the leader switches in the temple (live run 2026-11-01: 2 "says it is off")
        await io.go('town')
        await io.party('share', other)
        await io.sleep(SETTLE)
        first = await io.helper('party', 'party', ANSWER)
        if first and not first.get('err') and not first.get('shareActive') and not first.get('leaderBlocked'):
            # one more switch: 1 of 14 leaders read off once with no rule against it (live run 2026-11-01); an engine
            # that never takes it still fails below
            await io.party('share', other)
            await io.sleep(SETTLE)
            first = await io.helper('party', 'party', ANSWER)
        await io.sleep(3.0)
        second = await io.helper('party', 'party', ANSWER)
        if not first or not second or first.get('err') or second.get('err'):
            return Result('party_xp', name, cls, SKIP, 'no answer to !tester party after the switch')
        if not first.get('shareActive') and not second.get('shareActive') and first.get('leaderBlocked'):
            return Result('party_xp', name, cls, SKIP, 'the engine refused the switch: the leader is in a fight outside a '
                                                       'protection zone (the temple teleport did not take)')
        a, b = party_share_problems(first), party_share_problems(second)
        bad = [x for x in a if x in b]    # the engine's own update lags a tick: only what both looks saw
        if bad and not partner_kept(io, other):
            return Result('party_xp', name, cls, SKIP, PARTNER_GONE)
        # O580 (live run 2026-11-15: 1 "the party says it is off" in 68): the engine drops the switch of a leader with no
        # party (Game::playerEnableSharedPartyExperience) and a party that broke up and formed again starts with the
        # switch off. Nobody died or logged in (partner_kept), but a random invite, a join or a leave of either bot, or the
        # hold of PARTY_BUSY running out, can still end the party between the first look and the switch: no party of two
        # with this bot as the leader in a look is no verdict on the shared experience
        if bad and (party_gone(first, name) or party_gone(second, name)):
            return Result('party_xp', name, cls, SKIP, 'the party broke up before the switch could be read (%s)' % party_state(
                second if party_gone(second, name) else first))
        if bad:
            return Result('party_xp', name, cls, FAIL, '; '.join(bad[:3]) + ' (%s)' % party_state(second))
        verdict = 'working' if second.get('shareEnabled') else 'off: %s' % (
            ', '.join('%s %s' % (x.get('name'), x.get('kind')) for x in second.get('problems') or [])[:60] or 'none')
        pays = second.get('shareOf1000')
        # a real kill: the leader back at its hunt (no kill in a protection zone), one kill shared, one solo
        await io.go('hunt')
        k = await io.helper('party kill', 'partykill', ANSWER + 6.0)   # two kills, each read 1.5 s later
        skip, kbad = shared_kill_problems(k, pays)
        if kbad and not partner_kept(io, other):
            return Result('party_xp', name, cls, SKIP, PARTNER_GONE)
        if kbad:
            sh, so = (k or {}).get('shared') or {}, (k or {}).get('solo') or {}
            nums = 'leader/partner xp: shared %s/%s, solo %s/%s%s' % (
                sh.get('leader'), sh.get('partner'), so.get('leader'), so.get('partner'),
                '' if so.get('fromMonster') else ', whole change (old helper file)')
            return Result('party_xp', name, cls, FAIL, '; '.join(kbad[:3]) + ' (' + nums + ')')
        sh, so = (k or {}).get('shared') or {}, (k or {}).get('solo') or {}
        kill = skip or 'kill %s: leader %s / partner %s xp (share %s), solo %s' % (
            'shared' if sh.get('enabled') else 'not shared', sh.get('leader'), sh.get('partner'),
            'working' if sh.get('enabled') else 'off', so.get('leader'))
        return Result('party_xp', name, cls, PASS, 'switch took, 1000 xp pays %s (%s class line(s), %s members), engine %s; %s' % (
            'not read (old helper file)' if pays is None else pays, second.get('lines'), second.get('size'), verdict, kill))
    finally:
        await io.party('unshare', other)
        await io.party('leave', other)
        await io.sleep(1.0)
        await io.go('hunt')


def waystone_problems(a):
    """[text] for one `!tester waystone <tier>` answer (a run of that tier, read back)"""
    out = []
    t = int(a.get('tier') or 0)
    if int(a.get('tierLevel') or 0) != tier_level(t):
        out.append('tier %d runs at level %s, expected %d' % (t, a.get('tierLevel'), tier_level(t)))
    held, take, run = a.get('held') or {}, a.get('take') or {}, a.get('run') or {}
    n = int(a.get('nrolled') or 0)
    if held.get('tier') != t or int(held.get('mods') or 0) != n:
        out.append('the waystone written with %d modifiers reads back as tier %s with %s' % (n, held.get('tier'), held.get('mods')))
    if held.get('rarity') != 'Rare' or held.get('expectRarity') != 'Rare':
        out.append('a waystone with %d modifiers is %s, expected Rare' % (n, held.get('rarity')))
    if not take.get('ok'):
        out.append('the device could not take the waystone it was given')
    else:
        if int(take.get('before') or 0) - int(take.get('after') or 0) != 1:
            out.append('taking one waystone changed the count %s -> %s' % (take.get('before'), take.get('after')))
        if int(take.get('mods') or 0) != n:
            out.append('the take returned %s modifiers, the waystone has %d' % (take.get('mods'), n))
    if take.get('ok'):
        if not run.get('live'):
            out.append('the run with %d modifiers is not registered' % n)
        else:
            if run.get('tier') != t or int(run.get('mods') or 0) != n:
                out.append('the run is tier %s with %s modifiers, expected %d with %d' % (run.get('tier'), run.get('mods'), t, n))
            if not 0 < int(run.get('seconds') or 0) <= 3600:
                out.append('the run lasts %s s' % run.get('seconds'))
        if run.get('active') != t:
            out.append('the map counts at tier %s during the run, expected %d' % (run.get('active'), t))
    for m in a.get('monsters') or []:
        if m.get('level') != tier_level(t) or m.get('expectLevel') != tier_level(t):
            out.append('%s is level %s (rule %s) in a tier %d run, expected %d' % (
                m.get('name'), m.get('level'), m.get('expectLevel'), t, tier_level(t)))
            break
    for m in a.get('monsters') or []:
        r, e = m.get('ratio'), m.get('expectRatio')
        if r and e and abs(r / e - 1) > 0.03:
            out.append('%s health x%.3f in the run, the level and modifiers give x%.3f' % (m.get('name'), r, e))
            break
    return out


def waystone_loot_problems(loot):
    out = []
    if not loot.get('paid'):
        out.append('the run\'s boss kill paid nothing through the content rewards')
        return out
    if int(loot.get('pieces') or 0) < int(loot.get('minPieces') or 0):
        out.append('boss table: %s gear piece(s) of Legendary or better, the config guarantees %s' % (loot.get('pieces'), loot.get('minPieces')))
    if int(loot.get('badRarity') or 0) > 0:
        out.append('boss table: %s piece(s) below Legendary' % loot['badRarity'])
    for o in loot.get('orbs') or []:
        if int(o.get('count') or 0) < int(o.get('min') or 0):
            out.append('boss table: %s x%s, the config guarantees at least %s' % (o.get('name'), o.get('count'), o.get('min')))
    if int(loot.get('waystones') or 0) < int(loot.get('minWaystones') or 0):
        out.append('boss table: %s waystone(s) of the run\'s tier, the config guarantees %s' % (loot.get('waystones'), loot.get('minWaystones')))
    return out


async def check_waystone_run(io, name, cls, level):
    """waystone tiers and modifiers in a run, on the game's own code (the helper does what the device does: writes a Rare
    waystone, takes it, starts the run on a map of the band): for one tier of each band the waystone reads back with its
    tier and modifiers, the device takes exactly one, the run is registered with the tier and the modifiers, and the map's
    monsters in range are at the tier's level (1100 + 100 a tier) with health following the level and modifiers. The pads
    and the teleport (base code) are not walked."""
    seen, notes = 0, []
    for t in WAYSTONE_TIERS:
        a = await io.helper('waystone %d' % t, 'waystone', HELPER_WAIT)
        if not isinstance(a, dict):
            return Result('waystone_run', name, cls, SKIP, 'no answer to !tester waystone %d' % t)
        err = str(a.get('err') or '')
        if err.startswith('startRun'):
            return Result('waystone_run', name, cls, FAIL, 'tier %d: ChaosWaystoneTiers.%s' % (t, err[:90]))
        if err:
            if err == 'no waystone system':
                return Result('waystone_run', name, cls, SKIP, err)
            notes.append('tier %d: %s' % (t, err[:40]))
            continue
        bad = waystone_problems(a)
        if bad:
            return Result('waystone_run', name, cls, FAIL, 'tier %d: %s' % (t, '; '.join(bad[:3])))
        seen += 1
        notes.append('tier %d: %d mods, %d monster(s) sampled' % (t, int(a.get('nrolled') or 0), len(a.get('monsters') or [])))
    if not seen:
        return Result('waystone_run', name, cls, SKIP, '; '.join(notes) or 'no run could start')
    return Result('waystone_run', name, cls, PASS, '; '.join(notes))


async def check_rift_layout(io, name, cls, level):
    """the layout of a real rift run (the helper opens one as a player does, in the temple, with a key of the highest tier the
    character may open): its theme, kind and floors are in the config of the theme, the size band is the tier's, the walkable
    cells are inside the band's limits, the arrival, the guardian's spot and the arena's mouth are walkable cells, the bot
    stands on one, 40 cells spread over the map have a ground and do not block, and the run closes with the slot freed."""
    a = await io.helper('riftrun layout', 'riftrun', 20.0)
    if not isinstance(a, dict):
        return Result('rift_layout', name, cls, SKIP, 'no answer to !tester riftrun')
    err = str(a.get('err') or '')
    if err and not a.get('theme'):
        return Result('rift_layout', name, cls, SKIP, err[:80])
    bad = rift_layout_problems(a)
    if bad:
        return Result('rift_layout', name, cls, FAIL, '; '.join(bad[:3]))
    return Result('rift_layout', name, cls, PASS, 'tier %s %s (%s), band %s, %s walkable, route %s, %s sampled tiles on the ground' % (
        a.get('tier'), a.get('theme'), a.get('kind'), a.get('band'), a.get('walkable'), a.get('route'), (a.get('sample') or {}).get('n')))


def rift_layout_problems(a):
    out = []
    if a.get('err'):
        out.append(str(a['err'])[:80])
    if a.get('kind') not in (a.get('kinds') or []):
        out.append('%s has the layout kind %s, its config allows %s' % (a.get('theme'), a.get('kind'), '/'.join(a.get('kinds') or [])))
    if a.get('floors') not in (a.get('floorCounts') or []):
        out.append('%s has %s floor(s), its config allows %s' % (a.get('theme'), a.get('floors'), a.get('floorCounts')))
    if a.get('band') != a.get('bandExpected') and a.get('readyOfBand') != 0:
        # no ready slot of the band: the pool hands out another band by design (rift.lua RF.findReady)
        out.append('tier %s made a band %s layout, the config says band %s' % (a.get('tier'), a.get('band'), a.get('bandExpected')))
    lim = a.get('limits') or {}
    w = int(a.get('walkable') or 0)
    if lim and not (lim.get('walkableMin', 0) <= w <= lim.get('walkableMax', 10 ** 9)):
        out.append('%d walkable tiles, the band holds %s to %s' % (w, lim.get('walkableMin'), lim.get('walkableMax')))
    if not int(a.get('route') or 0) > 0:
        out.append('no walking route from the arrival to the guardian (%s)' % a.get('route'))
    for key, what in (('startWalk', 'the arrival'), ('bossWalk', 'the guardian\'s spot'), ('mouthWalk', 'the arena\'s mouth'),
                      ('playerWalk', 'the bot after entering')):
        if a.get(key) is not True:
            out.append('%s is not a walkable cell of the layout' % what)
    s = a.get('sample') or {}
    if int(s.get('bare') or 0) or int(s.get('blocked') or 0):
        out.append('of %s walkable cells sampled %s have no ground and %s block' % (s.get('n'), s.get('bare'), s.get('blocked')))
    after = a.get('after') or {}
    if after.get('inRun') or after.get('slotFree') is False:
        out.append('the run did not close (bot inside: %s, slot free: %s)' % (after.get('inRun'), after.get('slotFree')))
    return out


async def check_content_rewards(io, name, cls, level):
    """the passive rewards (content_rewards.lua: no window, the kill pays): a boss kill of a waystone run of tier VIII and the
    guardian's kill of a rift, each through ChaosContentRewards.onKill with a stand-in monster (nothing is spawned): the
    corpse holds what the config guarantees (Legendary or better gear pieces, the sure orbs and a waystone of the run's
    tier; the guardian's orbs). The first unique and the pity of retention_loot.lua are not checked: they skip testers by rule."""
    parts, ran = [], 0
    a = await io.helper('waystone %d loot' % LOOT_TIER, 'waystone', HELPER_WAIT)
    if not isinstance(a, dict):
        return Result('content_rewards', name, cls, SKIP, 'no answer to !tester waystone %d loot' % LOOT_TIER)
    loot = a.get('loot')
    if a.get('err') or not loot:
        parts.append('waystone boss not checked: %s' % str(a.get('err') or 'no loot answer')[:50])
    elif loot.get('err'):
        parts.append('waystone boss not checked: %s' % str(loot['err'])[:50])
    else:
        bad = waystone_loot_problems(loot)
        if bad:
            return Result('content_rewards', name, cls, FAIL, 'waystone boss: ' + '; '.join(bad[:3]))
        ran += 1
        parts.append('waystone boss: %s piece(s), %s sure orb kinds, %s waystone(s)' % (loot.get('pieces'), len(loot.get('orbs') or []), loot.get('waystones')))
    r = await io.helper('riftrun loot', 'riftrun', 20.0)
    rl = r.get('loot') if isinstance(r, dict) else None
    if not isinstance(r, dict) or not rl or rl.get('err'):
        why = (r or {}).get('err') or (rl or {}).get('err') or 'no answer'
        parts.append('rift guardian not checked: %s' % str(why)[:50])
    else:
        if not rl.get('paid') or int(rl.get('orbs') or 0) < int(rl.get('minOrbs') or 0):
            return Result('content_rewards', name, cls, FAIL, 'rift guardian: %s orb(s) (paid %s), the config guarantees %s (run tier %s, quantity %s)' % (
                rl.get('orbs'), rl.get('paid'), rl.get('minOrbs'), rl.get('runTier'), rl.get('quantity')))
        ran += 1
        parts.append('rift guardian: %s orbs' % rl.get('orbs'))
    if not ran:
        return Result('content_rewards', name, cls, SKIP, '; '.join(parts))
    return Result('content_rewards', name, cls, PASS, '; '.join(parts))


async def check_reward_chest(io, name, cls, level):
    r = await check_opcode(io, name, cls, level, 'reward_chest', 'weeklyChest', 'open')
    await io.request('weeklyChest', 'close', {}, [], ANSWER)
    return r


async def check_cursed_chest(io, name, cls, level):
    """a chest next to the bot: spawn, use (the horde starts), abort; nothing may be left"""
    await io.go('hunt')   # the rift and spell quest checks leave the bot in the temple: no chest in a protection zone
    a = await io.helper('chest spawn', 'chest', ANSWER)
    if not a:
        return Result('cursed_chest', name, cls, SKIP, 'no answer to !tester chest')
    if a.get('err'):
        return Result('cursed_chest', name, cls, SKIP, str(a['err'])[:80])
    if a.get('state') != 'idle':
        await io.helper('chest abort', 'chest', ANSWER)
        return Result('cursed_chest', name, cls, FAIL, 'spawned chest is %r, expected idle' % a.get('state'))
    u = await io.helper('chest use', 'chest', ANSWER)
    if u is None:
        # no answer (a busy server, a bot cut off): the chest is taken away again; the system was not looked at
        await io.helper('chest abort', 'chest', ANSWER)
        return Result('cursed_chest', name, cls, SKIP, 'no answer to !tester chest use (the server did not answer in time)')
    await io.sleep(SETTLE)
    s = await io.helper('chest state', 'chest', ANSWER)
    bad = []
    if not u or u.get('state') not in ('running', 'idle'):
        bad.append('after use the chest is %r' % (u or {}).get('state'))
    if s and s.get('state') == 'running' and int(s.get('monsters') or 0) < 1 and int(s.get('horde') or 0) > 0 \
            and int(s.get('made') if s.get('made') is not None else 0) < 1:
        # a horde the bots killed at once is fine: only a horde that made no monster is a failure
        bad.append('horde %s came with no monster' % s.get('horde'))
    z = await io.helper('chest abort', 'chest', ANSWER)
    await io.sleep(1.0)
    z = await io.helper('chest state', 'chest', ANSWER) or z
    if z and (z.get('state') not in ('none', 'gone') or int(z.get('left') or 0) > 0):
        bad.append('after abort the chest is still %r (left %s)' % (z.get('state'), z.get('left')))
    if bad:
        return Result('cursed_chest', name, cls, FAIL, '; '.join(bad))
    return Result('cursed_chest', name, cls, PASS, 'spawn, use, abort: the chest and its monsters are gone')


async def check_auto_setup(io, name, cls, level):
    """Auto setup lists (O186): the spells the client's preset holds for this class and level are all castable. Done
    offline against the data (auto_setup_problems); here the bot's own list is looked up in the table given to the run."""
    table = io.autosetup()
    if not table:
        return Result('auto_setup', name, cls, SKIP, 'no rotation table (autorotation_data.lua) was given')
    bad = auto_setup_problems(table, cls, level, io.spells())
    if bad is None:
        return Result('auto_setup', name, cls, SKIP, 'the class is not in the rotation table')
    if bad:
        return Result('auto_setup', name, cls, FAIL, '; '.join(bad[:3]))
    return Result('auto_setup', name, cls, PASS, 'the preset of level %s is castable' % level)


def load_timer_ids(path):
    """the spell ids Auto setup keeps up as buffs (game_helpersupport/supportspells.lua: `[id] = { auto = 'timer'` or, since
    O366, a fight buff of the Support list `[id] = { auto = 'support', fight = true`)"""
    import re
    with open(path, encoding='utf-8') as f:
        return {int(m.group(1)) for m in re.finditer(
            r"\[(\d+)\]\s*=\s*\{\s*auto\s*=\s*(?:'timer'|'support',\s*fight\s*=\s*true)", f.read())}


def quest_spell_problems(spell, cls, level, spells, table, timers=None):
    """[text] for the quest spell a bot learned: it must be in the server's spell list (by name), open to the class, not gated
    above the level, and in the class's Auto setup data (a preset, the extras or the ultimate; a level 800 quest buff: the
    timer buffs of `timers`, load_timer_ids, as Auto setup keeps a buff up and never casts it in a rotation). spells / table may be empty:
    that part is left out (the caller says so); returns None when the spell is not on the server at all"""
    found = [(sid, s) for sid, s in spells.items() if str(s.get('name', '')).lower() == str(spell).lower()]
    if spells and not found:
        return None
    out = []
    row = (table or {}).get(cls)
    for sid, s in found:
        if s.get('vocations') and row and row.get('voc') not in s['vocations']:
            out.append('%s (%d) is not open to %s' % (spell, sid, cls))
        if s.get('level', 0) > level:
            out.append('%s (%d) needs level %s' % (spell, sid, s['level']))
        if row:
            ids = {x for p in row['presets'] for x in p['spells']} | set(row.get('extras') or []) | (
                {row['ultimate']} if row.get('ultimate') else set()) | set(row.get('ultimates') or [])
            if timers is not None and sid in timers:
                continue
            if sid not in ids:
                out.append('%s (%d) is in no preset or extras of the Auto setup of %s%s' % (
                    spell, sid, cls, '' if timers is None else ' and no timer buff of it'))
    return out


class NoAnswer(Exception):
    """the helper did not answer a command in time: the server was busy or the bot was cut off, no fault of the system the
    check looks at (the live run of 2026-11-15 failed 33 of 60 spell quest checks for it)"""


async def quest_answer(io, command, want):
    """quest_step, but a missing answer raises NoAnswer (the check is then a skip, not a bug)"""
    a, bad = await quest_step(io, command, want)
    if a is None:
        raise NoAnswer(bad)
    return a, bad


async def quest_step(io, command, want):
    """one !tester spellquest command; (answer, problem): the problem names the first wrong field of `want`
    ({field: value}, a callable(answer) -> bool for a rule); (None, 'no answer ...') when nothing came in QUEST_WAIT seconds"""
    a = await io.helper('spellquest ' + command, 'spellquest', QUEST_WAIT)
    if not isinstance(a, dict):
        return None, 'no answer to !tester spellquest %s' % command
    if a.get('err'):
        return a, 'spellquest %s: %s' % (command, str(a['err'])[:80])
    for key, val in want.items():
        if callable(val):
            if not val(a):
                return a, 'spellquest %s: %s is %r' % (command, key, a.get(key))
        elif a.get(key) != val:
            return a, 'spellquest %s: %s is %r, expected %r' % (command, key, a.get(key), val)
    return a, None


async def check_spell_quest(io, name, cls, level):
    """the line spell quest, end to end on the game's own code (the helper's `!tester spellquest`): set the hunt step, kills
    count (3, then 45 more: the pity of 40 forces a fragment, then a boss for 25), the trial step fills the counters, at
    Archivist Odrenna the trial opens (and is left again), the reward teaches the spell and pays 2000 gold a level, and the
    spell is on the server for the class and in its Auto setup data. The quest is reset at the end."""
    if level < QUEST_LEVEL:
        return Result('spell_quest', name, cls, SKIP, 'the first quest opens at level %d (the bot is level %s)' % (QUEST_LEVEL, level))
    check = 'spell_quest'
    a, bad = await quest_step(io, 'reset', {})
    if bad:
        if a is None or 'no spell quest system' in bad or 'no class line' in bad:
            return Result(check, name, cls, SKIP, bad)
        return Result(check, name, cls, FAIL, bad)
    level = int(a.get('level') or level)   # the game's level now: a death since the setup may have lowered it
    if level < QUEST_LEVEL:
        return Result(check, name, cls, SKIP, 'the first quest opens at level %d (the bot is level %s now)' % (QUEST_LEVEL, level))
    try:
        return await _spell_quest_run(io, name, cls, level)
    finally:
        await io.helper('spellquest reset', 'spellquest', QUEST_WAIT)
        await io.go('hunt')


async def _spell_quest_run(io, name, cls, level):
    """every quest the level opens, in order (500, 800, 1200): before, only the first one ran live (O302)"""
    check = 'spell_quest'
    done, fallbacks = [], []
    for n, qlevel in enumerate(QUEST_LEVELS, 1):
        if level < qlevel:
            break
        r = await _one_spell_quest(io, name, cls, level, n)
        if r.status != PASS:
            if done and r.status == SKIP:
                break
            r.fallbacks = fallbacks + r.fallbacks
            return r
        done.append(r.detail)
        fallbacks += r.fallbacks
    later = [lv for lv in QUEST_LEVELS[len(done):]]
    tail = '; quests at level %s not reached (level %s)' % (', '.join(map(str, later)), level) if later else ''
    return Result(check, name, cls, PASS, ' | '.join(done) + tail, fallbacks)


async def _one_spell_quest(io, name, cls, level, n):
    try:
        return await _one_spell_quest_run(io, name, cls, level, n)
    except NoAnswer as e:
        return Result('spell_quest', name, cls, SKIP, 'quest %d: %s (the server did not answer in time: no fault of the quest)' % (n, e))


async def _one_spell_quest_run(io, name, cls, level, n):
    check = 'spell_quest'
    fallbacks = []   # helper teleports used in place of walking (O589)

    def fail(text):
        return Result(check, name, cls, FAIL, 'quest %d: %s' % (n, text), fallbacks)

    a, bad = await quest_answer(io, 'state', {'quest': n, 'code': 'ok', 'step': 0})
    if bad:
        return fail('level %s, %s: %s' % (level, 'fresh' if n == 1 else 'after quest %d' % (n - 1), bad))
    spell = a.get('spell')
    need = a.get('need') or {}
    if not spell or not need.get('kills'):
        return fail('the state names no spell or hunt: %s' % json.dumps(a)[:100])
    a, bad = await quest_answer(io, 'set %d 1 0 0' % n, {'step': 1, 'kills': 0, 'fragments': 0})
    if bad:
        return fail(bad)
    a, bad = await quest_answer(io, 'kill 3', {'counted': 3, 'kills': 3})
    if bad:
        return fail('kills do not count: ' + bad)
    a, bad = await quest_answer(io, 'kill 45', {'counted': 45, 'kills': 48, 'fragments': lambda r: int(r.get('fragments') or 0) >= 1})
    if bad:
        return fail('no fragment within 41 counted kills (pity): ' + bad)
    a, bad = await quest_answer(io, 'kill boss', {'weight': 25, 'kills': 73})
    if bad:
        return fail('a boss kill does not count 25: ' + bad)
    a, bad = await quest_answer(io, 'set %d 2' % n, {'step': 2, 'kills': need['kills'], 'fragments': need['fragments']})
    if bad:
        return fail('the trial step: ' + bad)
    # Archivist Odrenna must stand in the world (placed at startup in her stall); the helper takes the bot to her
    # a person walks to her by the engine path (O589); the helper's teleport only when there is no path, and the result names it
    at = None
    how, got = await walk_by_path(io, {'name': name, 'lead': True}, 'path npc Archivist Odrenna', 'path', 1)
    if how == 'foot':
        at = {'npc': 'Archivist Odrenna', 'walked': True}
    else:
        fallbacks.append(fallback_note('enter npc Archivist Odrenna', (got or {}).get('err') or 'the walk did not arrive'))
        for attempt in range(CROWD_TRIES):
            at = await io.helper('enter npc Archivist Odrenna', 'enter', 8.0)
            if not at or not (at.get('err') and at.get('crowd')):
                break
            await io.sleep(CROWD_WAIT)   # the other testers stand round her stall: they move on
    if not at:
        return Result(check, name, cls, SKIP, 'quest %d: no answer to !tester enter npc Archivist Odrenna' % n, fallbacks)
    if at.get('err') and at.get('crowd'):
        return Result(check, name, cls, SKIP, 'quest %d: no free tile within 4 of Archivist Odrenna after %d tries (the testers crowd '
                      'her stall: no fault of the quest)' % (n, CROWD_TRIES), fallbacks)
    if at.get('err'):
        return fail('Archivist Odrenna is not in the game (%s): placement at startup failed or her XML did not load' % str(at['err'])[:60])
    a, bad = await quest_answer(io, 'trial', {'near': True, 'entered': True, 'running': True})
    if bad:
        return fail('the trial does not open at Odrenna (%s): %s' % (str((a or {}).get('text'))[:60], bad))
    a, bad = await quest_answer(io, 'leave', {'left': True, 'running': False})
    if bad:
        return fail('the trial run could not be left: ' + bad)
    a, bad = await quest_answer(io, 'complete', {'completed': n, 'taught': spell, 'taughtKnown': True,
                                               'gold': lambda r: int(r.get('gold') or 0) == QUEST_GOLD * level})
    if bad:
        return fail('the reward: ' + bad)
    spells, table = io.spells(), io.autosetup()
    timers = io.timers() if hasattr(io, 'timers') else None
    problems = quest_spell_problems(spell, cls, level, spells, table, timers)
    if problems is None:
        return fail('%s is learned but not in the server\'s spell list' % spell)
    if problems:
        return fail('; '.join(problems[:3]))
    parts = ['%d kills, fragment, boss 25' % 48, 'trial opened at Odrenna', '%s learned' % spell]
    if n > 1:
        parts = ['quest %d (level %d): %s learned' % (n, QUEST_LEVELS[n - 1], spell)]
    if spells:
        parts.append('in the spell list')
    if table and cls in table:
        parts.append('in the Auto setup data')
    return Result(check, name, cls, PASS, ', '.join(parts), fallbacks)


def preset_for(presets, level):
    """the last preset whose level the character has reached (the client takes the best rotation from its level on)"""
    best = None
    for p in presets:
        if p['level'] <= level:
            best = p
    return best


def auto_setup_problems(table, cls, level, spells):
    """table: {class name: {'presets': [{'level', 'spells': [id]}]}}; spells: {id: {'level', 'vocations': [ids], 'name'}} of
    the server. [] when every spell of the class's preset at `level` exists, is open to the class and is not gated higher;
    None when the class has no row"""
    row = table.get(cls)
    if not row:
        return None
    voc = row.get('voc')
    p = preset_for(row['presets'], level)
    if not p:
        return []
    out = []
    for sid in p['spells']:
        s = spells.get(sid)
        if not s:
            out.append('spell %d is not on the server' % sid)
            continue
        if s.get('vocations') and voc not in s['vocations']:
            out.append('%s (%d) is not open to %s' % (s.get('name', sid), sid, cls))
        if s.get('level', 0) > level:
            out.append('%s (%d) needs level %s' % (s.get('name', sid), sid, s['level']))
    return out


# the checks in the order they run; (key, function, applies(cls) -> bool)
def _summoner(cls):
    return cls in SUMMONERS


UNIQUE_TOLERANCE = 0.03


def unique_problems(u):
    """[text] for one `!tester unique` answer: the worn unique's passive is active and the hit after it is worn lost
    the monster `m` times the health of the hit before (within UNIQUE_TOLERANCE)"""
    out = []
    fam = u.get('family')
    if fam not in (u.get('active') or []):
        out.append('a worn %s unique (item %s) leaves its passive asleep (active: %s)' % (
            fam, u.get('id'), ', '.join(u.get('active') or []) or 'none'))
        return out
    m = u.get('m')
    if m is None:
        out.append('a hit with the %s unique worn never reached the passive\'s damage rule' % fam)
        return out
    before, after = int(u.get('lostBefore') or 0), int(u.get('lostAfter') or 0)
    if before > 0:
        got = after / float(before)
        if abs(got / float(m) - 1) > UNIQUE_TOLERANCE:
            out.append('with the %s unique worn a hit took x%.3f of the health, its rule says x%.3f' % (fam, got, m))
    return out


async def check_unique_passive(io, name, cls, level):
    """unique passives (O278): the helper wears a real unique copy of an item whose passive is a plain damage
    multiplier (critrule, opener, lowlife, overflow) for this bot's class line, hits a fresh monster before and after,
    and catches the multiplier the game's own rule returned. The passive must be active and the second hit must take
    that multiple of the first."""
    u = await io.helper('unique', 'unique', ANSWER)
    if not u:
        return Result('unique_passive', name, cls, SKIP, 'no answer to !tester unique (an old helper file, or the bot died)')
    if u.get('err'):
        return Result('unique_passive', name, cls, SKIP, u['err'])
    if not u.get('lostBefore'):
        return Result('unique_passive', name, cls, SKIP, 'the hit before the unique was worn took no health')
    bad = unique_problems(u)
    if bad:
        return Result('unique_passive', name, cls, FAIL, '; '.join(bad))
    return Result('unique_passive', name, cls, PASS, '%s (item %s, %s line): hit %s -> %s, rule x%.3f%s' % (
        u.get('family'), u.get('id'), u.get('line'), u.get('lostBefore'), u.get('lostAfter'), float(u.get('m')),
        ' (critical)' if u.get('crit') else ''))


MONK_LINE = ('Monk', 'Shadowfist', 'Iron Sage')
# the helper watches the fight for 10 s (tester_helper.lua FIST_WATCH_MS) before it answers
FIST_ANSWER = 16.0


def dual_problems(f, kind):
    """[text] for one `!tester fists` / `!tester blades` answer. able (the class may hold both: the Monk line for fist
    weapons, Thief and Ninja for daggers): both are worn (codes 0) and every melee hit of the main hand is followed by
    an off-hand strike. Not able: fists, the fist weapon is refused; blades, the dagger is refused in the shield hand."""
    out = []
    what = 'fist weapon' if kind == 'fists' else 'dagger'
    if not f.get('able'):
        if kind == 'fists' and f.get('left') == 0:
            out.append('a class outside the Monk line could wear a fist weapon')
        if kind == 'blades' and f.get('right') == 0:
            out.append('a class that does not dual wield could hold a dagger in the shield hand')
        return out
    if f.get('left') != 0 or f.get('right') != 0:
        out.append('could not wear a %s in each hand (weapon hand code %s, shield hand code %s)' % (
            what, f.get('left'), f.get('right')))
        return out
    melee, off = int(f.get('melee') or 0), int(f.get('off') or 0)
    if melee == 0:
        return out
    if off == 0:
        out.append('%d melee hits with a %s in each hand and no off-hand strike' % (melee, what))
        return out
    # a hit may bring no strike by rule (O580, live run 2026-11-15: "14 melee hits but 11 off-hand strikes"): the one that
    # landed in the last 150 ms of the watch (the strike follows after delayMs), the strikes the attack rate gate refused
    # (ChaosAttackRate limits offhand / fistOffhand, 1.5 a second a player: the helper counts them) and the hits too small
    # for a strike of at least 1 (the helper counts those too). Anything beyond that is a hit without its strike.
    gated, small = int(f.get('gated') or 0), int(f.get('small') or 0)
    if off < melee - 1 - gated - small or off > melee:
        out.append('%d melee hits but %d off-hand strikes (one each%s)' % (
            melee, off, '; %d refused by the attack rate gate, %d hits too small' % (gated, small) if gated or small
            else ''))
    return out


async def check_dual(io, name, cls, level, kind):
    check = 'dual_fists' if kind == 'fists' else 'dual_blades'
    f = await io.helper(kind, kind, FIST_ANSWER)
    if not f:
        return Result(check, name, cls, SKIP, 'no answer to !tester %s (an old helper file, or the bot died)' % kind)
    if f.get('err'):
        return Result(check, name, cls, SKIP, f['err'])
    bad = dual_problems(f, kind)
    if bad:
        return Result(check, name, cls, FAIL, '; '.join(bad))
    if not f.get('able'):
        if kind == 'fists':
            return Result(check, name, cls, PASS, 'a fist weapon is refused outside the Monk line (code %s)' % f.get('left'))
        return Result(check, name, cls, PASS, 'a dagger is refused in the shield hand (code %s)' % f.get('right'))
    if not int(f.get('melee') or 0):
        return Result(check, name, cls, SKIP, 'both worn, but no melee hit landed in the watch')
    # offSum: the strikes as the script deals them (before armour); the share itself is covered by the unit tests
    return Result(check, name, cls, PASS, 'both worn; %s melee hits, %s off-hand strikes (%s damage)' % (
        f.get('melee'), f.get('off'), f.get('offSum')))


async def check_dual_fists(io, name, cls, level):
    """fist weapons in either hand (engine patch 0087, O360): a Monk-line bot puts a fist weapon in each hand through the
    engine's slot rule and hits a Demon; every fist hit must bring an off-hand strike. Another class must be refused."""
    return await check_dual(io, name, cls, level, 'fists')


async def check_dual_blades(io, name, cls, level):
    """the Thief and Ninja dual wield (src-patch 0002, thief_combat.lua; owner 2026-11-01 "faça os mesmos testes com o
    thief"): a dagger in each hand, every melee hit of the main hand brings an off-hand strike. Every other class, the
    Samurai too, must be refused the dagger in the shield hand."""
    return await check_dual(io, name, cls, level, 'blades')


# ------------------------------------------------------------------------------------------------ crafting and upgrades (O584 item 3)
# The bots held no orb, gem, rune, charm or card, so the crafting window got ANS at best and no modifier change was ever seen.
# The helper's `!tester give` puts one of each into the backpack (a plain kit weapon with no rarity for the orbs); the checks use
# them the way a player does (the crafting window's requests, the use-with packet) and read the item's modifiers from its TOOLTIP
# before and after, next to the bench's own view of the item: the two must agree, and the change must be the one the orb promises.
RARITY_RANK = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 10: 6}
BACKPACK_POS = 0x40  # the y of a position inside container 0 (the backpack the check opened)


class Held:
    """where the things the helper gave sit in the backpack: a new stack goes in front and moves the others one slot back
    (Container:addItem). The answer of a give names the slot at that moment; the index here follows the later ones"""

    def __init__(self):
        self.items = {}   # name -> {'index', 'id', 'clientId', 'path', 'bagClientId', ...}

    def add(self, name, ans):
        merged = any(i['id'] == ans.get('id') and i['index'] == 0 for i in self.items.values())  # into a stack that was in front
        if int(ans.get('index', 0)) == 0 and not merged:
            for it in self.items.values():
                it['index'] += 1
        item = dict(ans)
        self.items[name] = item
        return item

    def __getitem__(self, name):
        return self.items[name]


def rarity_rank(r):
    return RARITY_RANK.get(int(r or 0), int(r or 0))


def item_view(tip, state_item):
    """what a check compares: the rarity and modifier keys of the tooltip (tip.rarity, tip.mods[].k), the bench's own view of
    the same item (state item: mods[].key, quality, sockets.count and list)"""
    tip = tip if isinstance(tip, dict) else {}
    st = state_item if isinstance(state_item, dict) else {}
    socks = st.get('sockets') if isinstance(st.get('sockets'), dict) else {}
    return {
        'rarity': int(tip.get('rarity') if tip.get('rarity') is not None else st.get('rarity') or 0),
        'mods': [str(m.get('k')) for m in (tip.get('mods') or []) if isinstance(m, dict)],
        'bench_mods': [str(m.get('key') or m.get('group')) for m in (st.get('mods') or []) if isinstance(m, dict)],
        'quality': int(st.get('quality') or 0),
        'sockets': int(socks.get('count') or 0),
        'sockets_max': int(socks.get('max') or 0),
        'socketed': sum(1 for g in (socks.get('list') or []) if not isinstance(g, dict) or g.get('id')),   # O660: the list names every socket: an empty one has no gem id
        'tip': json.dumps(tip, sort_keys=True),
    }


def orb_problems(orb, b, a):
    """[text] for one orb applied to an item: the effect the orb's text promises, read from the views before and after, and
    the agreement of the tooltip with the bench"""
    out = []
    nb, na = len(b['mods']), len(a['mods'])
    if orb == 'transmutation':
        if a['rarity'] not in (1, 2) or na < 1:
            out.append('a normal item became rarity %s with %d modifiers, expected Common or Uncommon with at least 1' % (a['rarity'], na))
    elif orb == 'alchemy':
        if a['rarity'] not in (3, 4, 5) or na < 1:
            out.append('a normal item became rarity %s with %d modifiers, expected Magic, Rare or Legendary with modifiers' % (a['rarity'], na))
    elif orb == 'exalted':
        if na != nb + 1 or a['rarity'] != b['rarity']:
            out.append('modifiers %d -> %d, rarity %s -> %s: expected one more and the same rarity' % (nb, na, b['rarity'], a['rarity']))
    elif orb == 'annulment':
        if na != nb - 1:
            out.append('modifiers %d -> %d: expected one less' % (nb, na))
    elif orb == 'scouring':
        if a['rarity'] != 0 or na != 0:
            out.append('rarity %s with %d modifiers after the Orb of Erasure: expected a normal item' % (a['rarity'], na))
    elif orb == 'chaos':
        if a['rarity'] != b['rarity'] or na != nb:
            out.append('rarity %s -> %s, modifiers %d -> %d: a reroll keeps both' % (b['rarity'], a['rarity'], nb, na))
    elif orb == 'divine':
        if rarity_rank(a['rarity']) <= rarity_rank(b['rarity']) or na < 1:
            out.append('rarity %s -> %s with %d modifiers: expected one step up' % (b['rarity'], a['rarity'], na))
    elif orb == 'whetstone':
        if a['quality'] != b['quality'] + 1:
            out.append('quality %d -> %d: expected +1' % (b['quality'], a['quality']))
    elif orb == 'sockets':
        if a['sockets'] > a['sockets_max'] or a['sockets'] < 0:
            out.append('%d sockets of a maximum of %d' % (a['sockets'], a['sockets_max']))
    if a['mods'] and a['bench_mods'] and len(a['mods']) != len(a['bench_mods']):
        out.append('the tooltip lists %d modifiers, the bench %d' % (len(a['mods']), len(a['bench_mods'])))
    return out


class Bench:
    """the crafting window and the tooltip, as a check uses them"""

    def __init__(self, io, name, cls, check):
        self.io, self.name, self.cls, self.check = io, name, cls, check
        self.held = Held()
        self.counts = {}

    def skip(self, why):
        return Result(self.check, self.name, self.cls, SKIP, why)

    def fail(self, why):
        return Result(self.check, self.name, self.cls, FAIL, why)

    async def give(self, name, what):
        """`!tester give <what>`; the helper's answer, or None with self.err set"""
        ans = await self.io.helper('give ' + what, 'give', ANSWER)
        self.err = None
        if not isinstance(ans, dict) or ans.get('err'):
            self.err = (ans or {}).get('err') if isinstance(ans, dict) else 'no answer to !tester give'
            return None
        return self.held.add(name, ans)

    async def tooltip(self, item):
        ans = await self.io.request('itemTooltip', 'get', {'items': [{'pos': {'x': 0xFFFF, 'y': BACKPACK_POS, 'z': item['index']},
                                                                      'cid': item['clientId']}]}, ('tips',), ANSWER)
        rows = ((ans or {}).get('data') or {}).get('items') or []
        return rows[0].get('tip') if rows and isinstance(rows[0], dict) else None

    async def select(self, item):
        ans = await self.io.request('crafting', 'select', {'path': str(item['index']), 'id': item['id']}, ('state',), ANSWER)
        data = (ans or {}).get('data') or {}
        if isinstance(data.get('counts'), dict):
            self.counts = data['counts']
        return data.get('item') if isinstance(data.get('item'), dict) else None

    async def view(self, item):
        """(view, the bench's item) or (None, None) when the tooltip or the bench did not answer"""
        st = await self.select(item)
        tip = await self.tooltip(item)
        if st is None or tip is None:
            return None, st
        return item_view(tip, st), st

    async def apply(self, orb, item, st):
        """the orb on the item; the result message or None"""
        ans = await self.io.request('crafting', 'apply', {'orb': orb, 'path': str(item['index']), 'id': item['id'],
                                                         'sig': (st or {}).get('sig')}, ('result',), ANSWER)
        await self.io.sleep(0.5)
        return (ans or {}).get('data') if isinstance(ans, dict) else None


async def bench_with_item(io, name, cls, check, orbs):
    """a Bench with the orbs given first and a plain item last (so it sits in slot 0), the backpack open as container 0;
    (bench, item) or (None, a SKIP Result)"""
    bench = Bench(io, name, cls, check)
    if not await io.go('town'):   # O660: the bench is a window: no need to stand in a hunt of a bot with no gear
        return None, bench.skip(not_at_hunt(io))
    for orb, n in orbs:
        if not await bench.give('orb:' + orb, 'orb %s %d' % (orb, n)):
            return None, bench.skip('no %s orb from the helper (%s)' % (orb, bench.err))
    item = await bench.give('item', 'item')
    if not item:
        return None, bench.skip('no plain item from the helper (%s)' % bench.err)
    await io.open_bag(item.get('bagClientId'))
    await io.sleep(1.0)
    return bench, item


async def orb_chain(io, name, cls, check, steps, start_rarity_zero=True):
    """apply each orb of steps in order on one plain item and check what it did; steps = [(orb key, label)]"""
    bench, item = await bench_with_item(io, name, cls, check, [(o, 1) for o, _ in steps])
    if bench is None:
        return item
    before, st = await bench.view(item)
    if before is None:
        return bench.skip('no tooltip or bench answer for the given item')
    if start_rarity_zero and (before['rarity'] != 0 or before['mods']):
        return bench.skip('the given item is not a normal one (rarity %s, %d modifiers)' % (before['rarity'], len(before['mods'])))
    done, notes = [], []
    for orb, label in steps:
        res = await bench.apply(orb, item, st)
        if res is None:
            return bench.skip('no answer to the %s' % label)
        if not res.get('ok'):
            notes.append('%s refused: %s' % (label, str(res.get('text'))[:50]))
            continue
        after, st2 = await bench.view(item)
        if after is None:
            return bench.skip('no tooltip or bench answer after the %s' % label)
        problems = orb_problems(orb, before, after)
        if orb != 'sockets' and after['tip'] == before['tip']:
            problems.append('the tooltip did not change')
        if upheaval_count_only(orb, before, after, problems):   # O660: a rule the owner decides, said in the text; the chain goes on
            notes.append(upheaval_note(before, after))
            problems = [p for p in problems if 'a reroll keeps both' not in p]
        if problems:
            return bench.fail('%s: %s' % (label, '; '.join(problems[:3])))
        done.append(label)
        before, st = after, st2
    if not done:
        return bench.skip('every orb was refused (%s)' % '; '.join(notes[:2]))
    return Result(check, name, cls, PASS, '%s changed the item as promised, tooltip and bench agree%s' % (
        ', '.join(done), ' (%s)' % '; '.join(notes[:2]) if notes else ''))


async def check_craft_orbs(io, name, cls, level):
    """Awakening, Grafting, Upheaval, Unmaking, Fate, Erasure, Gilding on one plain item"""
    steps = [('transmutation', 'Orb of Awakening'), ('exalted', 'Orb of Grafting'), ('chaos', 'Orb of Upheaval'),
             ('annulment', 'Orb of Unmaking'), ('divine', 'Orb of Fate'), ('scouring', 'Orb of Erasure'),
             ('alchemy', 'Orb of Gilding')]
    return await orb_chain(io, name, cls, 'craft_orbs', steps)


async def check_craft_whetstone(io, name, cls, level):
    """a rarity from Gilding, then the Whetstone: +1 quality, and the tooltip shows it"""
    return await orb_chain(io, name, cls, 'craft_whetstone', [('alchemy', 'Orb of Gilding'), ('whetstone', 'Whetstone')])


async def check_craft_sockets(io, name, cls, level):
    """the Orb of Sockets rolls sockets for a plain piece (never more than its maximum); up to five tries"""
    bench, item = await bench_with_item(io, name, cls, 'craft_sockets', [('sockets', 5)])
    if bench is None:
        return item
    before, st = await bench.view(item)
    if before is None:
        return bench.skip('no tooltip or bench answer for the given item')
    if before['sockets_max'] < 1:
        return bench.skip('this item cannot have sockets (maximum %d)' % before['sockets_max'])
    for n in range(1, 6):
        res = await bench.apply('sockets', item, st)
        if res is None:
            return bench.skip('no answer to the Orb of Sockets')
        if not res.get('ok'):
            return bench.skip('the Orb of Sockets was refused: %s' % str(res.get('text'))[:60])
        after, st = await bench.view(item)
        if after is None:
            return bench.skip('no tooltip or bench answer after the Orb of Sockets')
        problems = orb_problems('sockets', before, after)
        if problems:
            return bench.fail('; '.join(problems))
        if after['sockets'] >= 1:
            return Result('craft_sockets', name, cls, PASS, '%d socket(s) of %d after %d orb(s)' % (
                after['sockets'], after['sockets_max'], n))
        before = after
    return bench.fail('five Orbs of Sockets and no socket on an item that may have %d' % before['sockets_max'])


async def check_craft_gems(io, name, cls, level):
    """sockets, a gem, the use-with packet: the gem sits in the socket (the bench's list), the tooltip changed"""
    bench, item = await bench_with_item(io, name, cls, 'craft_gems', [('sockets', 5)])
    if bench is None:
        return item
    # the gem goes in after the sockets orbs and the item: it sits in front, the item one slot back
    gem = await bench.give('gem', 'gem')
    if not gem:
        return bench.skip('no gem from the helper (%s)' % bench.err)
    item = bench.held['item']
    await io.open_bag(item.get('bagClientId'))
    before, st = await bench.view(item)
    if before is None:
        return bench.skip('no tooltip or bench answer for the given item')
    for _ in range(5):
        if before['sockets'] >= 1:
            break
        res = await bench.apply('sockets', item, st)
        if not res or not res.get('ok'):
            return bench.skip('no socket: %s' % (str((res or {}).get('text'))[:60] if res else 'no answer to the Orb of Sockets'))
        before, st = await bench.view(item)
        if before is None:
            return bench.skip('no tooltip or bench answer after the Orb of Sockets')
    if before['sockets'] < 1:
        return bench.fail('five Orbs of Sockets and no socket')
    await io.use_with(gem['index'], gem['clientId'], item['index'], item['clientId'])
    await io.sleep(1.5)
    item = slot_after_use(gem, item, gem.get('count'))   # O660: a gem used up leaves its slot: the item behind it moves one slot forward
    after, st2 = await bench.view(item)
    if after is None:
        return bench.skip('no tooltip or bench answer after the gem')
    if after['socketed'] != before['socketed'] + 1:
        return bench.fail('gems in the sockets %d -> %d after the use-with: expected one more (item slot %s, gem slot %s; before %s, after %s)' % (
            before['socketed'], after['socketed'], item.get('index'), gem.get('index'), sock_names(st), sock_names(st2)))   # O660: what the bench listed
    if after['tip'] == before['tip']:
        return bench.fail('the gem sits in the socket but the tooltip did not change')
    return Result('craft_gems', name, cls, PASS, 'a gem socketed by use-with (%d of %d sockets), the tooltip shows it' % (
        after['socketed'], after['sockets']))


async def check_craft_supports(io, name, cls, level):
    """a support rune into a spell of the class through the support window: the spell lists it afterwards"""
    bench = Bench(io, name, cls, 'craft_supports')
    if not await io.go('town'):   # O660: a window: no hunt for a bot with no gear
        return bench.skip(not_at_hunt(io))
    ans = await io.request('supports', 'open', {}, ('state',), ANSWER)
    spells = [s for s in (((ans or {}).get('data') or {}).get('spells') or []) if isinstance(s, dict)]
    if not spells:
        return bench.skip('no state or no spell in the support window')
    free = [s for s in spells if spell_has_room(s)]
    if not free:
        return bench.skip('every spell has its sockets full')
    rune = await bench.give('rune', 'rune')
    if not rune:
        return bench.skip('no rune from the helper (%s)' % bench.err)
    spell, res, data, tried = None, None, {}, 0
    for cand in free[:SUPPORT_TRIES]:   # O660: a rune fits some spells only (single target, area ...): the bot tries the next spell, as a person does
        tried += 1
        res = await io.request('supports', 'socket', {'spell': cand['id'], 'rune': rune['id']}, ('result',), ANSWER)
        data = (res or {}).get('data') or {}
        if res is None or data.get('ok') or 'does not fit' not in str(data.get('text')):
            spell = cand
            break
        await io.sleep(SUPPORT_GAP)
    else:
        return bench.skip('the rune fits none of the %d spell(s) tried: %s' % (tried, str(data.get('text'))[:60]))
    if res is None:
        return bench.skip('no answer to the rune')
    if not data.get('ok'):
        return bench.skip('the rune was refused: %s' % str(data.get('text'))[:60])
    ans = await io.request('supports', 'open', {}, ('state',), ANSWER)
    now = next((s for s in (((ans or {}).get('data') or {}).get('spells') or []) if isinstance(s, dict) and s.get('id') == spell['id']), None)
    if now is None:
        return bench.skip('no state after the rune')
    if spell_runes(now) != spell_runes(spell) + 1:   # O660: `count` is the sockets the spell has open, `runes` the runes inside
        return bench.fail('spell %s holds %s runes after the socket, expected %d' % (
            spell.get('name') or spell['id'], spell_runes(now), spell_runes(spell) + 1))
    return Result('craft_supports', name, cls, PASS, 'a rune socketed into %s: %s runes now' % (spell.get('name') or spell['id'], spell_runes(now)))


async def check_craft_charms(io, name, cls, level):
    """a charm into the grid and out again: the bag, the grid and the totals move one by one"""
    bench = Bench(io, name, cls, 'craft_charms')
    if not await io.go('town'):   # O660: a window: no hunt for a bot with no gear
        return bench.skip(not_at_hunt(io))
    charm = await bench.give('charm', 'charm')
    if not charm:
        return bench.skip('no charm from the helper (%s)' % bench.err)
    ans = await io.request('charms', 'open', {}, ('state',), ANSWER)
    st = (ans or {}).get('data') or {}
    if not st:
        return bench.skip('no state in the charm window')
    bag, cells = st.get('bag') or [], [c for c in (st.get('cells') or []) if c.get('open')]
    if not bag:
        return bench.skip('the given charm is not in the charm bag list')
    if not cells:
        return bench.skip('no open cell in the grid')
    b0 = bag[0]
    placed_before = len(st.get('placed') or [])
    for cell in cells:
        res = await io.request('charms', 'place', {'ref': b0.get('ref'), 'sid': b0.get('sid'), 'iid': b0.get('iid'),
                                                   'x': cell['x'], 'y': cell['y']}, ('result',), ANSWER)
        data = (res or {}).get('data') or {}
        if res is None:
            return bench.skip('no answer to the charm')
        if data.get('ok'):
            break
    else:
        return bench.skip('no cell took the charm: %s' % str(data.get('text'))[:60])
    ans = await io.request('charms', 'open', {}, ('state',), ANSWER)
    st2 = (ans or {}).get('data') or {}
    if len(st2.get('placed') or []) != placed_before + 1 or len(st2.get('bag') or []) != len(bag) - 1:
        return bench.fail('placed %d -> %d, bag %d -> %d after the charm was placed: expected one more and one less' % (
            placed_before, len(st2.get('placed') or []), len(bag), len(st2.get('bag') or [])))
    mine = (st2.get('placed') or [])[-1]
    res = await io.request('charms', 'take', {'id': mine.get('id')}, ('result',), ANSWER)
    if res is None or not ((res.get('data') or {}).get('ok')):
        return bench.fail('the charm could not be taken out again: %s' % str(((res or {}).get('data') or {}).get('text'))[:60])
    ans = await io.request('charms', 'open', {}, ('state',), ANSWER)
    st3 = (ans or {}).get('data') or {}
    if len(st3.get('placed') or []) != placed_before or len(st3.get('bag') or []) != len(bag):
        return bench.fail('after taking it out the grid holds %d and the bag %d, expected %d and %d' % (
            len(st3.get('placed') or []), len(st3.get('bag') or []), placed_before, len(bag)))
    return Result('craft_charms', name, cls, PASS, 'a charm placed (grid %d -> %d, bag %d -> %d) and taken out again' % (
        placed_before, placed_before + 1, len(bag), len(bag) - 1))


async def check_craft_cards(io, name, cls, level):
    """a card in the backpack: its tooltip names it and carries its description (what it gives, the set, how to use it)"""
    bench = Bench(io, name, cls, 'craft_cards')
    if not await io.go('hunt'):
        return bench.skip(not_at_hunt(io))
    card = await bench.give('card', 'card')
    if not card:
        return bench.skip('no card from the helper (%s)' % bench.err)
    await io.open_bag(card.get('bagClientId'))
    await io.sleep(1.0)
    tip = await bench.tooltip(card)
    if tip is None:
        return bench.skip('no tooltip answer for the card')
    if not tip.get('name'):
        return bench.fail('the card tooltip has no name')
    if not str(tip.get('desc') or '').strip():
        return bench.fail('the tooltip of the card %s has no description' % tip.get('name'))
    return Result('craft_cards', name, cls, PASS, 'the tooltip of %s carries its description' % tip.get('name'))

# ------------------------------------------------------------------------------------------------ closed test mode (O582)
# testers.py run --closed (switch: chaos-ctl.sh testers closed on): arena, battleground, the Marches, guild and guild war, market,
# the bazaar lock and the raid (O588, below) among the bots only. Extra io (testers.py CheckIO): io.closed_plan() -> {'guild', 'leader', 'rival',
# 'rival_leader'} of this bot or None; async io.helper_of / request_of / go_of(other, ...) the same as io.helper / request / go for
# another bot; io.online(name) -> the name when that bot is in game; io.sql(statements) the closed-mode rows of the bazaar check.
CLOSED_SYSTEMS = ('arena', 'battleground', 'bazaar', 'dungeon', 'groupqueue', 'guild', 'guildboss', 'guildwar', 'market', 'partyfinder', 'pvp', 'raid',
                  'siege')  # testers_core.lua K.CLOSED_SYSTEMS
ARENA_WAIT = 40.0   # seconds two queued testers wait for their match
FEE_GOLD = 100      # the gold price of the market check's offer


def guild_empty(guild):
    """O840: a guild row with no name and no id (0): nothing to read a side from (the helper before v56 lost the name)"""
    return isinstance(guild, dict) and not guild.get('name') and not guild.get('id')


def guild_unread(guild):
    """O840: a guild row the side cannot be judged by: no name (the side is read from the name's prefix)"""
    return isinstance(guild, dict) and not guild.get('name')


def closed_problems(c):
    """[text] for one `!tester closed` answer: whatever says a tester could meet a player, or the mode is not what the run needs"""
    if not isinstance(c, dict):
        return ['no answer']
    out = []
    if not c.get('loaded'):
        return ['the server has no testers_core.lua rules']
    if not c.get('on'):
        out.append('the switch reads off while the bots run in closed mode (data/chaos_testers_closed)')
    guards = c.get('guards') or {}
    for system in CLOSED_SYSTEMS:
        g = guards.get(system)
        if not isinstance(g, dict):
            out.append('%s: no guard reported (an old rules file)' % system)
            continue
        if not g.get('mixed'):
            out.append('%s: the rules let a tester meet a player' % system)
        if not g.get('off'):
            out.append('%s: testers are matched with the mode off' % system)
        if not g.get('together'):
            out.append('%s: testers are refused with the mode on' % system)
    guild = c.get('guild')
    if isinstance(guild, dict) and not guild_empty(guild) and guild.get('side') != 'tester':
        out.append('guild %s is not a tester guild (side %s)' % (guild.get('name'), guild.get('side')))
    return out


async def check_closed_guards(io, name, cls, level):
    """the rules the server runs: a tester against a player is refused in every closed system, the mode off refuses testers"""
    c = await io.helper('closed', 'closed', ANSWER)
    if not c or c.get('err'):
        return Result('closed_guards', name, cls, SKIP, 'no answer to !tester closed (old helper file)')
    guild = c.get('guild')
    if guild_unread(guild):   # O840: an empty guild row: the guards are read, the guild side cannot be
        c = dict(c, guild=None)
    problems = closed_problems(c)
    if problems:
        return Result('closed_guards', name, cls, FAIL, '; '.join(problems[:4]))
    if guild_unread(guild):
        return Result('closed_guards', name, cls, SKIP, 'every closed system refuses a tester against a player; the guild row is empty (id %s, no name):'
                      ' its side is not read' % guild.get('id'))
    return Result('closed_guards', name, cls, PASS, 'every closed system refuses a tester against a player; guild %s' % (
        (c.get('guild') or {}).get('name') or 'none'))


async def check_closed_arena(io, name, cls, level):
    """two testers queue for a 1v1 in the arena and are matched with each other"""
    other = await io.partner()
    if not other:
        return Result('closed_arena', name, cls, SKIP, 'no free bot in game')
    if not await io.go('town') or not await io.go_of(other, 'town'):
        return Result('closed_arena', name, cls, SKIP, 'the helper did not bring both bots to the temple')
    await io.sleep(SETTLE)
    a = await io.request('arena', 'queue', {'mode': '1v1'}, ['state'], ANSWER)
    b = await io.request_of(other, 'arena', 'queue', {'mode': '1v1'}, ['state'], ANSWER)
    if a is None or b is None:
        return Result('closed_arena', name, cls, SKIP, 'no answer from the arena window (not installed)')
    waited = 0.0
    while waited <= ARENA_WAIT and io.alive():
        ca = await io.helper('closed', 'closed', ANSWER)
        cb = await io.helper_of(other, 'closed', 'closed', ANSWER)
        sa, sb = (ca or {}).get('arena') or {}, (cb or {}).get('arena') or {}
        if sa.get('inMatch') and sb.get('inMatch'):
            return Result('closed_arena', name, cls, PASS, 'matched with %s, both inside' % other)
        if waited >= 6 and not (sa.get('queued') or sa.get('inMatch')) and not (sb.get('queued') or sb.get('inMatch')):
            return Result('closed_arena', name, cls, SKIP, 'neither bot is in the queue after the request (level, zone or cooldown)')
        await io.sleep(LOOK * 2)
        waited += LOOK * 2
    await io.request('arena', 'leave', {}, ['state'], ANSWER)
    await io.request_of(other, 'arena', 'leave', {}, ['state'], ANSWER)
    return Result('closed_arena', name, cls, FAIL, 'two queued testers were not matched in %d seconds' % int(ARENA_WAIT))


async def check_closed_battleground(io, name, cls, level):
    """a tester queues for the battleground (its own realm) and leaves the queue; the match needs the whole roster"""
    await io.go('town')
    await io.sleep(SETTLE)
    q = await io.request('battleground', 'queue', {}, ['state'], ANSWER)
    if q is None:
        return Result('closed_battleground', name, cls, SKIP, 'no answer from the battleground window (not installed)')
    await io.sleep(SETTLE)
    c = await io.helper('closed', 'closed', ANSWER)
    queued = bool(((c or {}).get('battleground') or {}).get('queued'))
    inside = bool(((c or {}).get('battleground') or {}).get('inMatch'))
    await io.request('battleground', 'leave', {}, ['state'], ANSWER)
    if not queued and not inside:
        return Result('closed_battleground', name, cls, SKIP, 'the queue refused the bot (level, zone, deserter)')
    return Result('closed_battleground', name, cls, PASS, 'queued among testers, then left (a match needs a full roster)')


async def check_closed_pvp(io, name, cls, level):
    """a tester enters the Marches: its own instance, never a player's"""
    await io.go('town')
    await io.sleep(SETTLE)
    r = await io.request('pvpZone', 'enter', {'accept': True}, ['*'], ANSWER)
    if r is None:
        return Result('closed_pvp', name, cls, SKIP, 'no answer from the Marches window (not installed)')
    await io.sleep(SETTLE)
    c = await io.helper('closed', 'closed', ANSWER)
    inside = bool(((c or {}).get('pvp') or {}).get('inside'))
    if not inside:
        return Result('closed_pvp', name, cls, SKIP, 'the Marches refused the bot: %s' % str(((r or {}).get('data') or {}).get('text', ''))[:80])
    return Result('closed_pvp', name, cls, PASS, 'inside the testers\' own Marches instance')


async def check_closed_guild(io, name, cls, level):
    """the leader of a tester guild declares a war on the other tester guild, its leader accepts, the war is active, the
    declarer surrenders"""
    plan = io.closed_plan()
    if not plan:
        return Result('closed_guild_war', name, cls, SKIP, 'this bot has no tester guild (too few bots for two guilds)')
    if not plan.get('leader'):
        return Result('closed_guild_war', name, cls, SKIP, 'not the leader of its guild')
    rival = io.online(plan.get('rival_leader'))
    if not rival:
        return Result('closed_guild_war', name, cls, SKIP, 'the leader of %s is not in game' % plan.get('rival'))
    c = await io.helper('closed', 'closed', ANSWER)
    g = (c or {}).get('guild') or {}
    if g.get('name') != plan.get('guild') or g.get('side') != 'tester':
        return Result('closed_guild_war', name, cls, FAIL, 'the bot has guild %s (side %s), expected %s as a tester guild' % (
            g.get('name'), g.get('side'), plan.get('guild')))
    d = await io.request('guildWar', 'declare', {'target': plan['rival'], 'fragLimit': 10, 'hours': 6, 'stake': 0}, ['message'], ANSWER)
    if d is None:
        return Result('closed_guild_war', name, cls, SKIP, 'no answer from the guild war window (not installed)')
    data = d.get('data') or {}
    if not data.get('ok'):
        return Result('closed_guild_war', name, cls, SKIP, 'declare refused: %s' % str(data.get('text', ''))[:90])
    await io.sleep(SETTLE)
    state = await io.request_of(rival, 'guildWar', 'refresh', {'tab': 'wars'}, ['state'], ANSWER)
    pending = (((state or {}).get('data') or {}).get('wars') or {}).get('pending') or []
    offer = next((w for w in pending if w.get('id')), None)
    if not offer:
        return Result('closed_guild_war', name, cls, FAIL, 'the other tester guild sees no war offer')
    acc = await io.request_of(rival, 'guildWar', 'accept', {'id': offer['id']}, ['message'], ANSWER)
    if acc is None or not (acc.get('data') or {}).get('ok'):
        return Result('closed_guild_war', name, cls, FAIL, 'accept refused: %s' % str(((acc or {}).get('data') or {}).get('text', ''))[:90])
    await io.sleep(SETTLE)
    mine = await io.request('guildWar', 'refresh', {'tab': 'wars'}, ['state'], ANSWER)
    active = (((mine or {}).get('data') or {}).get('wars') or {}).get('active') or []
    await io.request('guildWar', 'surrender', {'id': offer['id']}, ['message'], ANSWER)
    if not any(w.get('id') == offer['id'] for w in active):
        return Result('closed_guild_war', name, cls, FAIL, 'the accepted war %s is not active' % offer['id'])
    return Result('closed_guild_war', name, cls, PASS, 'war %s between %s and %s: declared, accepted, active, surrendered' % (
        offer['id'], plan.get('guild'), plan.get('rival')))


async def check_closed_market(io, name, cls, level):
    """a tester lists an item for gold, another tester sees it in the tester book and buys it"""
    other = await io.partner()
    if not other:
        return Result('closed_market', name, cls, SKIP, 'no free bot in game')
    s = await io.request('market', 'sellable', {}, ['sellable'], ANSWER)
    if s is None:
        return Result('closed_market', name, cls, SKIP, 'no answer from the market (not installed)')
    items = [i for i in ((s.get('data') or {}).get('items') or []) if i.get('ref') and not i.get('why')]
    if not items:
        return Result('closed_market', name, cls, SKIP, 'nothing sellable in the backpack')
    item = items[0]
    r = await io.request('market', 'list', {'ref': item['ref'], 'count': 1, 'gold': FEE_GOLD, 'coins': 0, 'days': 1}, ['done', 'error'], ANSWER)
    if r is None or r.get('action') == 'error' or (r.get('data') or {}).get('what') != 'list':
        return Result('closed_market', name, cls, SKIP, 'the offer was not listed: %s' % str(((r or {}).get('data') or {}).get('text', ''))[:90])
    offer_id = (r.get('data') or {}).get('id')
    page = await io.request_of(other, 'market', 'browse', {}, ['page'], ANSWER)
    rows = ((page or {}).get('data') or {}).get('rows') or []
    seen = any(row.get('id') == offer_id for row in rows)
    b = await io.request_of(other, 'market', 'buy', {'id': offer_id, 'cur': 'gold'}, ['done', 'error'], ANSWER)
    bought = b is not None and b.get('action') != 'error' and (b.get('data') or {}).get('what') == 'buy'
    if not bought:
        await io.request('market', 'cancel', {'id': offer_id}, ['done', 'error'], ANSWER)
        return Result('closed_market', name, cls, FAIL, 'offer %s: %s could not buy it (%s); seen in browse: %s' % (
            offer_id, other, str(((b or {}).get('data') or {}).get('text', ''))[:70], seen))
    return Result('closed_market', name, cls, PASS, 'offer %s listed for %d gold, bought by %s%s' % (
        offer_id, FEE_GOLD, other, '' if seen else ' (not in its first browse page)'))


def bazaar_problem(before, during, after):
    """the three `!tester closed` bazaar facts (locked before listing, while listed, after release) -> text or None"""
    if before:
        return 'locked before it was listed'
    if not during:
        return 'a listed tester is not locked: it could log in during its own sale'
    if after:
        return 'still locked after the listing was cancelled'
    return None


async def check_closed_bazaar(io, name, cls, level):
    """a listing of a tester locks the character like any listing (login refused); the website never shows or sells it"""
    import tester_closed as TCL
    c0 = await io.helper('closed', 'closed', ANSWER)
    if not c0 or c0.get('err') or 'bazaar' not in c0:
        return Result('closed_bazaar', name, cls, SKIP, 'the helper does not report the bazaar lock (old helper file)')
    if not io.sql(TCL.bazaar_statements(name)):
        return Result('closed_bazaar', name, cls, SKIP, 'the listing could not be written (no database access)')
    try:
        await io.sleep(1.0)
        c1 = await io.helper('closed', 'closed', ANSWER)
    finally:
        io.sql(TCL.bazaar_release_statements(name))
    await io.sleep(1.0)
    c2 = await io.helper('closed', 'closed', ANSWER)
    problem = bazaar_problem(bool((c0.get('bazaar') or {}).get('locked')), bool(((c1 or {}).get('bazaar') or {}).get('locked')),
                             bool(((c2 or {}).get('bazaar') or {}).get('locked')))
    if problem:
        return Result('closed_bazaar', name, cls, FAIL, problem)
    return Result('closed_bazaar', name, cls, PASS, 'listed: locked; cancelled: free (no Chaos Coins, no bid, not on the site)')


# ------------------------------------------------------------------------------------------------ the raid, played (O588)
# The Ashen Sepulchre in closed test mode: a party of testers forms, waits for its members at the entrance, steps into the portal,
# starts the raid from its window, walks hall, corridors and boss rooms a step at a time, fights each pack and each boss (the bot
# casts its rotation and drinks by itself; the helper targets what is within 5 tiles), takes the loot, and leaves by the exit
# portal or the Leave button. The helper only reads (`!tester raid`: what a person sees on the screen, and the step next to the
# entrance, like `enter` for an NPC) and closes the empty run so the next one finds the slot free. No teleport inside the raid.
# Extra io for this check: io.partner(min_level=N), async io.step(dx, dy) / io.step_of(name, dx, dy) (one walk step: north (0, -1),
# east (1, 0), south (0, 1), west (-1, 0)), async io.loot(), io.raid_mode(names, on) (no flight to the temple while inside).
RAID_BUDGET = 1200.0    # seconds a party plays at most (the whole raid takes an hour; the check judges what it reached)
RAID_LOOK = 1.0         # seconds between two looks at the screen
RAID_STEP = 0.3         # seconds between two steps of a walk
RAID_STEPS = 3          # steps between two looks
RAID_PARTY = 2          # a party of this many bots at most (the leader and one member)
RAID_PARTY_WAIT = 20.0  # seconds the leader waits for its member at the entrance
RAID_ENTER_WAIT = 12.0  # seconds from `start` to standing inside
RAID_FIGHT_MIN = 180.0  # seconds at a pack or a boss without a kill that make a failure (damage, targets or the monsters)
RAID_LEAVE_WAIT = 150.0  # seconds after the budget for a fight to end before the run is closed by the helper
RAID_STUCK = 30.0       # seconds on one tile with a goal elsewhere: the walk is blocked there
RAID_MISSES = 6         # looks without an answer in a row
RAID_TURN = {'by': None, 'done': None}   # the testers have ONE raid slot: one party at a time, once in a run
RAID_MEMBERS = {}       # member name -> leader name, while a party plays (a member's own check starts no second raid)


def reset_raid_turn():
    RAID_TURN.update(by=None, done=None)
    RAID_MEMBERS.clear()


def raid_refusal(a, level=0):
    """(status, text) when this bot must not start the raid check, else None: from its `!tester raid` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester raid (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if not a.get('on'):
        return SKIP, 'the closed mode switch reads off'
    if a.get('enabled') is False:
        return SKIP, 'the raid is sealed (raid_config.lua enabled)'
    have, need = int(a.get('level') or level or 0), int(a.get('minLevel') or 0)
    if have < need:
        return SKIP, 'level %d: the raid needs level %d' % (have, need)
    if a.get('inside'):
        return SKIP, 'the bot is inside a raid already'
    if not isinstance(a.get('portal'), dict):
        return SKIP, 'no entrance portal known'
    return None


def raid_plan(pos, goal, n):
    """up to n steps [(dx, dy)] from pos to goal, the longer axis first, walked in the head (so a look every few steps is
    enough); [] on another floor or when there"""
    if not isinstance(pos, dict) or not isinstance(goal, dict) or pos.get('z') != goal.get('z'):
        return []
    x, y = pos['x'], pos['y']
    out = []
    while len(out) < n and (x, y) != (goal['x'], goal['y']):
        dx, dy = goal['x'] - x, goal['y'] - y
        step = ((1 if dx > 0 else -1), 0) if abs(dx) >= abs(dy) else (0, (1 if dy > 0 else -1))
        out.append(step)
        x, y = x + step[0], y + step[1]
    return out


# the directions of the engine (north 0, east 1, south 2, west 3, southwest 4, southeast 5, northwest 6, northeast 7) as walk steps; a
# diagonal is two steps (the longer part of it first is not needed: x then y)
RAID_DIRS = {0: [(0, -1)], 1: [(1, 0)], 2: [(0, 1)], 3: [(-1, 0)], 4: [(-1, 0), (0, 1)], 5: [(1, 0), (0, 1)], 6: [(-1, 0), (0, -1)],
             7: [(1, 0), (0, -1)]}


DIAG_DIRS = {4: [(-1, 1)], 5: [(1, 1)], 6: [(-1, -1)], 7: [(1, -1)]}


def raid_path_steps(path, diagonal=False):
    """the walk steps of a path of engine directions (`!tester raid path`); [] for anything that is not a list of directions.
    O1008: `diagonal` keeps a diagonal of the engine's path one diagonal step (testers.py STEP_BYTES 0x6A-0x6D). The engine takes a
    diagonal (cost 25) only where neither L of two straight steps (20) is free, so the two straight steps ran into the blocked corner:
    807 "a blind step into an obstacle" of live run 49117697622, and the offline replica of its walks stuck at 40194,40776 by the
    Poço de Brenmoor, where that run's row ended"""
    out = []
    if not isinstance(path, list):
        return out
    for d in path[:120]:
        if not isinstance(d, int) or isinstance(d, bool):
            continue
        out.extend((DIAG_DIRS.get(d) if diagonal else None) or RAID_DIRS.get(d, []))
    return out


def raid_near(pos, goal, d):
    return isinstance(pos, dict) and isinstance(goal, dict) and pos.get('z') == goal.get('z') \
        and abs(pos['x'] - goal['x']) <= d and abs(pos['y'] - goal['y']) <= d


class RaidWalker:
    """what a person does when the way is blocked (a creature, a pillar, a door that is not open yet): the steps did not move the
    bot, so it goes round, one tile to the side, alternating the side, then on. `stuck(now)`: seconds without moving"""

    def __init__(self):
        self.pos = None
        self.sent = 0
        self.blocked = 0
        self.since = None

    def steps(self, pos, goal, n, now):
        p = (pos['x'], pos['y'], pos['z'])
        if p == self.pos and self.sent:
            self.blocked += 1
        else:
            self.blocked = 0
            self.since = now
        if self.since is None:
            self.since = now
        self.pos = p
        plan = raid_plan(pos, goal, n)
        if self.blocked and plan:
            dx, dy = plan[0]
            sign = 1 if self.blocked % 2 else -1   # the other side every time the way is blocked again
            side = (0, sign) if dx else (sign, 0)  # across the blocked direction; the next look walks on from the new tile
            plan = [side] * (1 + self.blocked // 2)
        self.sent = len(plan)
        return plan

    def stuck(self, now):
        return 0.0 if self.since is None else now - self.since


def raid_problems(a, slot=None):
    """[text] for one inside-the-raid answer: whatever says the run is not the testers' own"""
    out = []
    r = a.get('run') if isinstance(a, dict) else None
    if not isinstance(r, dict):
        return out
    if r.get('side') != 'tester':
        out.append('a tester is in a %s raid (it must be the testers\' own)' % r.get('side'))
    if slot is not None and r.get('slot') != slot:
        out.append('the testers\' raid runs in slot %s, not the testers\' slot %s' % (r.get('slot'), slot))
    if int(r.get('players') or 0) > RAID_PARTY:
        out.append('%s players in the testers\' raid, the party is %d bots at most (a player may be in it)' % (r.get('players'), RAID_PARTY))
    return out


def raid_verdict(t):
    """(status, text) from the trace of a played raid: entered, faults, killed (bosses), trash (corridors cleared), reached (set of
    places), fought (seconds at a pack or a boss), stuck (position or None), steps, secs, left, members"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    done = 'came %s, entered by the portal with %d bot(s), %d step(s), corridors cleared %d, bosses slain %d of %d in %d s, left by %s' % (
        'on foot from the temple' if t.get('came') == 'foot' else 'next to the portal by the helper', t.get('members', 1), t.get('steps', 0),
        t.get('trash', 0), t.get('killed', 0), t.get('bosses', 0), t.get('secs', 0), t.get('left', '?'))
    if t.get('killed') or t.get('trash') or t.get('kills'):
        return PASS, done
    reached = sorted(t.get('reached') or [])
    if t.get('fought', 0) >= RAID_FIGHT_MIN:
        return FAIL, 'fought %d s at the first pack and killed nothing (damage, targets or the pack); reached %s' % (t['fought'], ', '.join(reached))
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s; reached %s' % (t['stuck'][0], t['stuck'][1], RAID_STUCK, ', '.join(reached) or 'the hall')
    return SKIP, 'no pack was killed in %d s (reached %s)' % (t.get('secs', 0), ', '.join(reached) or 'the hall')


def raid_start_refusal(text):
    """(status, text) of a start the raid window refused: the mode on and a closed-mode text is a bug, the rest is the state of the world"""
    text = str(text or '')[:90]
    if 'Closed test mode is off' in text or 'never mixed' in text:
        return FAIL, 'the raid refused a tester with the mode on: %s' % text
    return SKIP, 'the raid did not open: %s' % text


async def raid_look(io, r):
    if r['lead']:
        return await io.helper('raid state', 'raid', ANSWER)
    return await io.helper_of(r['name'], 'raid state', 'raid', ANSWER)


async def raid_walk(io, r, step):
    if r['lead']:
        await io.step(step[0], step[1])
    else:
        await io.step_of(r['name'], step[0], step[1])


async def raid_to_portal(io, r, portal):
    """'foot' when the bot walked from the temple to the entrance by its path, 'helper' when the helper had to put it next to the
    portal, else the reason it could not be there"""
    ask = (lambda c: io.helper(c, 'raid', HELPER_WAIT)) if r['lead'] else (lambda c: io.helper_of(r['name'], c, 'raid', HELPER_WAIT))
    if not (await io.go('town') if r['lead'] else await io.go_of(r['name'], 'town')):
        return 'the helper did not bring the bot to the temple'
    await io.sleep(SETTLE)
    got = await ask('raid path')
    steps = raid_path_steps((got or {}).get('path') if isinstance(got, dict) else None)
    for step in steps:
        await raid_walk(io, r, step)
        await io.sleep(RAID_STEP)
    if steps:
        await io.sleep(RAID_STEP)
        here = await raid_look(io, r)
        if isinstance(here, dict) and raid_near(here.get('pos'), portal, 1):
            return 'foot'
    got = await ask('raid portal')
    if not isinstance(got, dict) or got.get('err'):
        return str((got or {}).get('err') if isinstance(got, dict) else 'no answer')[:80] or 'no answer'
    return 'helper'


async def raid_release(io, partners):
    for p in list(partners):
        RAID_MEMBERS.pop(p, None)
        await io.party('leave', p)


async def check_closed_raid(io, name, cls, level):
    """a party of testers plays the raid like people: forms, waits for its members, enters by the portal, walks, fights, loots, leaves"""
    key = 'closed_raid'
    if name in RAID_MEMBERS:
        return Result(key, name, cls, SKIP, 'played as the member of the party of %s (its result is the party\'s)' % RAID_MEMBERS[name])
    a = await io.helper('raid state', 'raid', ANSWER)
    no = raid_refusal(a, level)
    if no:
        return Result(key, name, cls, no[0], no[1])
    if RAID_TURN['done']:
        return Result(key, name, cls, SKIP, 'the testers have one raid slot and %s played it in this run' % RAID_TURN['done'])
    if RAID_TURN['by'] not in (None, name):
        return Result(key, name, cls, SKIP, 'the testers have one raid slot: %s is in it' % RAID_TURN['by'])
    RAID_TURN['by'] = name
    partners = []
    try:
        r = await raid_play(io, name, cls, a, partners)
    finally:
        RAID_TURN['by'] = None
        await raid_release(io, partners)
        io.raid_mode([name] + partners, False)
    return r


async def raid_play(io, name, cls, a, partners):
    key = 'closed_raid'
    need = int(a.get('minPlayers') or 1)
    if need > RAID_PARTY:
        return Result(key, name, cls, SKIP, 'the raid needs %d players: a run of the bots forms %d at most' % (need, RAID_PARTY))
    # the party: one member when a free bot of the raid's level is in game (the raid opens for one alone, minPlayers 1)
    want = max(need, RAID_PARTY)
    min_level = int(a.get('minLevel') or 0)
    while len(partners) + 1 < want:
        other = await io.partner(min_level=min_level)
        if not other:
            break
        RAID_MEMBERS[other] = name
        partners.append(other)
    if len(partners) + 1 < need:
        return Result(key, name, cls, SKIP, 'the raid needs %d players and %d bot(s) of level %d are free' % (need, len(partners) + 1, min_level))
    squad = [{'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}]
    for p in list(partners):
        m = await io.helper_of(p, 'raid state', 'raid', ANSWER)
        if raid_refusal(m, 0) is not None:
            await raid_release(io, [p])
            partners.remove(p)
            continue
        squad.append({'name': p, 'lead': False, 'walker': RaidWalker(), 'inside': False})
    if len(squad) < need:
        return Result(key, name, cls, SKIP, 'the raid needs %d players and %d bot(s) can play it' % (need, len(squad)))
    # to the shop first, like a person: the potions topped up
    for r in squad:
        if r['lead']:
            await io.helper('bag', 'bag', HELPER_WAIT)
        else:
            await io.helper_of(r['name'], 'bag', 'bag', HELPER_WAIT)
    # to the entrance: from the temple on foot, by the path the server's own pathfinding gives (a player's auto walk); the helper
    # puts the bot next to the portal only when that path fails (the way `enter` takes a bot to an NPC). The leader then invites,
    # the member joins
    portal = a['portal']
    came = {}
    for r in squad:
        how = await raid_to_portal(io, r, portal)
        if how not in ('foot', 'helper'):
            return Result(key, name, cls, SKIP, 'to the raid portal: %s' % how)
        came[r['name']] = how
    if len(squad) > 1:
        await io.party('form', squad[1]['name'])
        waited = 0.0
        while waited < RAID_PARTY_WAIT and io.alive():
            there = []
            for r in squad:
                there.append(raid_near(((await raid_look(io, r)) or {}).get('pos'), portal, 3))
            if all(there):
                break
            await io.sleep(LOOK)
            waited += LOOK
        else:
            if io.alive():
                return Result(key, name, cls, SKIP, 'the member of the party did not come to the entrance in %d s' % int(RAID_PARTY_WAIT))
    await io.sleep(SETTLE)
    io.raid_mode([r['name'] for r in squad], True)
    # the first step into the portal opens the raid window; the start request is the window's button
    me = await raid_look(io, squad[0])
    for step in raid_plan((me or {}).get('pos'), portal, 1):
        await io.step(step[0], step[1])
    await io.sleep(1.0)
    window = await io.request('raid', 'open', {}, ['info'], ANSWER)
    if window is None:
        return Result(key, name, cls, SKIP, 'no answer from the raid window (not installed)')
    start = await io.request('raid', 'start', {}, ['closeInfo', 'msg', 'hud'], ANSWER)
    if start is not None and start.get('action') == 'msg':
        no = raid_start_refusal((start.get('data') or {}).get('text'))
        return Result(key, name, cls, no[0], no[1])
    trace = {'faults': [], 'reached': set(), 'steps': 0, 'killed': 0, 'trash': 0, 'kills': 0, 'fought': 0.0, 'stuck': None,
             'secs': 0, 'left': '?', 'members': 0, 'bosses': int(a.get('bosses') or 0),
             'came': 'foot' if all(h == 'foot' for h in came.values()) else 'helper',
             'fallbacks': [fallback_note('raid portal', 'no path, or the walk did not arrive') for h in came.values() if h != 'foot']}
    waited, state = 0.0, None
    while waited <= RAID_ENTER_WAIT and io.alive():
        state = await raid_look(io, squad[0])
        if isinstance(state, dict) and state.get('inside'):
            break
        await io.sleep(1.0)
        waited += 1.0
    if not (isinstance(state, dict) and state.get('inside')):
        return Result(key, name, cls, SKIP, 'the start did not bring the bot into the raid (%s)' % str(((start or {}).get('data') or {}).get('text') or 'no answer')[:70])
    RAID_TURN['done'] = name   # a raid is played in this run: the other bots do not start a second one (one slot)
    for r in squad:
        s = state if r['lead'] else await raid_look(io, r)
        r['inside'] = bool(isinstance(s, dict) and s.get('inside'))
    trace['members'] = sum(1 for r in squad if r['inside'])
    return await raid_walk_all(io, name, cls, a, squad, trace)


async def raid_walk_all(io, name, cls, a, squad, trace):
    """the play loop: look, then each bot walks, waits or fights by what the screen says, until the raid is over or the time is"""
    key = 'closed_raid'
    slot = a.get('slot')
    elapsed, misses = 0.0, 0
    leaving, leave_at = False, None
    fight_since, progress = None, None
    home = home_rule(key, name, cls, (a or {}).get('level'))   # O659: the way home of a second retreat
    keep_trace(io, trace)   # O809
    while io.alive():
        looks = {}
        for r in squad:
            looks[r['name']] = await raid_look(io, r) if r['inside'] else None
        lead = looks.get(squad[0]['name'])
        if not isinstance(lead, dict):
            misses += 1
            if misses >= RAID_MISSES:
                trace['left'] = 'no answer from the helper'
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        if not lead.get('inside'):
            trace['left'] = 'the exit' if trace['killed'] >= trace['bosses'] and trace['bosses'] else 'the run ended (time or an exit)'
            break
        trace['faults'] += [p for p in raid_problems(lead, slot) if p not in trace['faults']]
        if trace['faults']:
            break
        run = lead.get('run') or {}
        guide = lead.get('guide') or {}
        spent = await retreat_or_home(io, squad[0], lead, trace, guide, home) if not leaving else 0.0   # O659: the retreat of the raid loop
        if trace.get('gone'):
            trace['left'] = 'retreated home'
            break
        if spent:
            elapsed += spent
            continue
        trace['reached'].add(str(guide.get('where') or 'hall'))
        if run.get('killed', 0) > trace['killed']:
            trace['killed'] = int(run['killed'])
            await io.loot()
        trace['trash'] = max(trace['trash'], int(run.get('trash') or 0))
        trace['kills'] = max(trace['kills'], int(run.get('kills') or 0))
        # progress: a pack or a boss losing health, or a corridor cleared, resets the clock of a fight with nothing to show
        mark = (run.get('killed'), run.get('trash'), run.get('trashLeft'), run.get('bossHp'), run.get('monsters'))
        if mark != progress:
            progress, fight_since = mark, None
        mode = guide.get('mode')
        if mode == 'fight':
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        else:
            fight_since = None if mode != 'wait' else fight_since
        if elapsed >= RAID_BUDGET and not leaving:
            leaving, leave_at = True, elapsed
        if leaving:
            for r in squad:
                if not r['inside'] or not (looks.get(r['name']) or {}).get('inside'):
                    continue
                reply = await (io.request('raid', 'leave', {}, ['end', 'msg'], ANSWER) if r['lead']
                               else io.request_of(r['name'], 'raid', 'leave', {}, ['end', 'msg'], ANSWER))
                if reply is not None and reply.get('action') == 'end':
                    r['inside'] = False
            if not any(r['inside'] for r in squad):
                trace['left'] = 'the Leave button'
                break
            if elapsed - leave_at >= RAID_LEAVE_WAIT:
                trace['left'] = 'a close by the helper (a fight did not end in %d s)' % int(RAID_LEAVE_WAIT)
                break
        else:
            sent = {}
            for r in squad:
                s = looks.get(r['name'])
                g = (s or {}).get('guide') or {}
                if not r['inside'] or not isinstance(s, dict) or not s.get('inside'):
                    r['inside'] = False
                    continue
                if g.get('mode') in ('walk', 'exit') and isinstance(g.get('goal'), dict) and not (
                        g.get('mode') == 'walk' and raid_near(s.get('pos'), g['goal'], 1)):
                    sent[r['name']] = r['walker'].steps(s['pos'], g['goal'], RAID_STEPS, elapsed)
                    if r['lead'] and r['walker'].stuck(elapsed) >= RAID_STUCK:
                        trace['stuck'] = (s['pos']['x'], s['pos']['y'])
                elif g.get('mode') == 'dodge' and isinstance(g.get('goal'), dict) and isinstance(s.get('pos'), dict):
                    trace['dodged'] = trace.get('dodged', 0) + 1   # O809: a telegraph the guide names: the O652 / O684 dodge steps to its safe tile
                    sent[r['name']] = dodge_route(s, g['goal'])
            for i in range(max([RAID_STEPS] + [len(v) for v in sent.values()])):   # O809: a dodge may take more steps than a walk
                moved = False
                for r in squad:
                    plan = sent.get(r['name']) or []
                    if i < len(plan):
                        await raid_walk(io, r, plan[i])
                        trace['steps'] += 1
                        moved = True
                if not moved:
                    break
                await io.sleep(RAID_STEP)
                elapsed += RAID_STEP
        await io.sleep(RAID_LOOK)
        elapsed += RAID_LOOK
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    # out: the empty run is closed so the slot is free for the next one (the idle close would do it after minutes)
    closed = await io.helper('raid close', 'raid', ANSWER)
    after = await io.helper('raid state', 'raid', ANSWER)
    if isinstance(after, dict) and after.get('inside'):
        trace['faults'].append('the bot is still inside the raid after the close')
    if trace['left'] == '?' and isinstance(closed, dict) and closed.get('closed'):
        trace['left'] = 'a close by the helper'
    status, text = raid_verdict(trace)
    status, text = home_verdict(trace, status, text)   # O659
    return Result(key, name, cls, status, text, trace.get('fallbacks'))


# ------------------------------------------------------------------------------------------------ walking like a person (O589)
# The helper's `enter` puts a bot at a place by a teleport; a person walks. `walk_by_path` walks the engine's own path of a helper
# command (`path <kind>`, `dungeon path`): the answer carries the directions, the bot takes them step by step and asks again until it
# is there. A teleport stays only as the fallback when there is no path (a wall, another floor, the engine's search limit); the check
# names it in its result and the report counts it (Result.fallbacks, "Helper teleports in place of walking").
PATH_ROUNDS = 8         # asks for a path at most this many times for one walk (each answer holds up to 80 steps)
PATH_STALL = 2          # rounds in a row that left the bot no nearer: the walk is blocked


def keep_trace(io, trace):
    """O809: the trace of the run being played, for the walking run's own report (tester_groupcontent.py): the run reads it while and after the loop
    plays (the dict is the loop's own, filled in place). Nothing in the checks reads it"""
    try:
        io.run_trace = trace
    except AttributeError:
        pass


def fallback_note(what, why):
    """the line a result carries for a teleport it used because the walk was not possible: `what` is the helper command"""
    return '%s (%s)' % (what, str(why or 'no reason')[:60])


async def hcmd(io, r, command, kind, wait=None):
    """a helper command of the leader (r['lead']) or of the squad member r['name']"""
    wait = ANSWER if wait is None else wait
    if r['lead']:
        return await io.helper(command, kind, wait)
    return await io.helper_of(r['name'], command, kind, wait)


async def floor_change(io, r, via):
    """O840: what a person does at the floor change of a path answer (`via`): steps onto a stair or a hole (`last`), uses a ladder or a grate,
    uses the rope on a rope spot. -> True when something was sent"""
    how = via.get('how')
    if how == 'step':
        steps = raid_path_steps([via.get('last')]) if via.get('last') is not None else []
        for step in steps:
            await raid_walk(io, r, step)
            await io.sleep(RAID_STEP)
        return bool(steps)
    if not r['lead']:   # a squad member has no use packet of its own here
        return False
    pos = {'x': via.get('x'), 'y': via.get('y'), 'z': via.get('z')}
    if how == 'use' and via.get('clientId'):
        await io.use_at(pos, via['clientId'], via.get('stack') or 1)
        return True
    if how == 'rope' and via.get('tool') and via.get('clientId'):
        await io.use_item_with(via['tool'], pos, via['clientId'], via.get('stack') or 0)
        return True
    return False


FLOOR_CHANGES = 6       # O840: floor changes one walk takes at most (they do not count as rounds)
FLOOR_MISSES = 2        # O840: a floor change that left the bot on its floor this often: the walk is blocked there


def path_position(reply):
    pos = reply.get('pos')
    if isinstance(pos, dict):
        pos = [pos.get(k) for k in 'xyz']
    if isinstance(pos, (tuple, list)) and len(pos) == 3 and all(type(n) is int for n in pos):
        return tuple(pos)
    return None


class PathProgress:
    """One bounded path request sequence. New tiles around walls count even at constant distance."""
    def __init__(self):
        self.seen = set()
        self.best = None
        self.repeats = 0

    def stalled(self, here, distance, limit=PATH_STALL):
        if here is not None:
            advanced = here not in self.seen
            self.seen.add(here)
        else:
            # Older helpers report only the remaining distance.
            advanced = distance is not None and (self.best is None or distance < self.best)
        if distance is not None and (self.best is None or distance < self.best):
            self.best = distance
        self.repeats = 0 if advanced else self.repeats + 1
        return self.repeats >= limit


def path_via(got):
    """O840: the floor change a path answer names (`via` with `how`: step, use or rope), else None. A `toward` leg's own `via` is the
    end tile of the leg (no `how`): not a floor change"""
    via = got.get('via') if isinstance(got, dict) else None
    return via if isinstance(via, dict) and via.get('how') in ('step', 'use', 'rope') else None


def path_left(got):
    """the distance a path answer has left: `dist` on the goal's floor, else `flat` (O840 follow-up, helper v58: a `toward` leg on
    another floor, the distance on the map); None when the answer has neither"""
    if not isinstance(got, dict):
        return None
    return got.get('dist') if got.get('dist') is not None else got.get('flat')


def floor_action(via):
    """what a person does at a floor change (`via` of a path answer) as one plain action: ('step', [(dx, dy), ...]) onto a stair or a hole,
    ('use', pos, client id, stack) for a ladder or a grate, ('rope', tool, pos, client id, stack) for a rope spot; None when the
    answer lacks what the action needs"""
    if not isinstance(via, dict):
        return None
    how = via.get('how')
    pos = {'x': via.get('x'), 'y': via.get('y'), 'z': via.get('z')}
    if how == 'step':
        steps = raid_path_steps([via.get('last')], diagonal=True) if via.get('last') is not None else []
        return ('step', steps) if steps else None
    if any(v is None for v in pos.values()):
        return None
    if how == 'use' and via.get('clientId'):
        return 'use', pos, via['clientId'], via.get('stack') or 1
    if how == 'rope' and via.get('tool') and via.get('clientId'):
        return 'rope', via['tool'], pos, via['clientId'], via.get('stack') or 0
    return None


async def walk_by_path(io, r, command, kind, near=1, rounds=PATH_ROUNDS):
    """walks the engine path of a helper command until the answer says the bot is there (`here`, or `dist` at most `near`).
    O840: a goal on another floor: the answer names the floor change on the way (`via`: a stair or a hole stepped on, a ladder or a grate used,
    a rope spot), the bot walks to it, takes it and asks again on the new floor.
    -> (how, got): how is 'foot' (arrived: got is the last answer, with pos and dest), 'err' (got['err'] says why: no path, another
    floor, no answer) or 'far' (still on the way after `rounds` asks, or blocked)"""
    progress, floors, misses, taken = PathProgress(), 0, 0, None
    done, got = 0, None
    while done < rounds:
        if not io.alive():
            return 'err', {'err': 'the bot is gone'}
        got = await hcmd(io, r, command, kind)
        if not isinstance(got, dict):
            return 'err', {'err': 'no answer to !tester %s' % command}
        if got.get('err'):
            return 'err', got
        here = path_position(got)
        z = here[2] if here else None
        if taken is not None:
            if z == taken[0]:
                misses += 1
                if misses >= FLOOR_MISSES:
                    return 'err', dict(got, err='the %s at %s did not take the bot to another floor' % (taken[1], taken[2]))
            else:
                misses = 0
            taken = None
        via = got.get('via')
        if isinstance(via, dict) and via.get('how'):
            floors += 1
            if floors > FLOOR_CHANGES:
                return 'far', got
            for step in raid_path_steps(got.get('path')):
                await raid_walk(io, r, step)
                await io.sleep(RAID_STEP)
            if not await floor_change(io, r, via):
                return 'err', dict(got, err='no way to take the %s at %s,%s,%s' % (via.get('how'), via.get('x'), via.get('y'), via.get('z')))
            taken = (z, {'step': 'stair', 'use': 'ladder or grate', 'rope': 'rope spot'}.get(via.get('how'), 'floor change'),
                     '%s,%s,%s' % (via.get('x'), via.get('y'), via.get('z')))
            progress = PathProgress()
            await io.sleep(RAID_STEP * 2)
            continue
        done += 1
        dist = got.get('dist')
        if got.get('here') or (dist is not None and dist <= near):
            return 'foot', got
        steps = raid_path_steps(got.get('path'))
        if not steps:
            return 'err', dict(got, err='an empty path')
        if progress.stalled(here, dist):
            return 'far', got
        for step in steps:
            await raid_walk(io, r, step)
            await io.sleep(RAID_STEP)
        await io.sleep(RAID_STEP)
    return 'far', got


async def walk_to_place(io, r, kind, n=None, near=1):
    """a person's way to a map place: on foot by `!tester path <kind>`; when that fails the helper's `enter` puts the bot next to it.
    -> (how, got, fallback): 'foot' / 'helper' (or the failure text), the last path answer, the note of the teleport or None"""
    place = kind if n is None else '%s %d' % (kind, n)
    how, got = await walk_by_path(io, r, 'path ' + place, 'path', near)
    if how == 'foot':
        return 'foot', got, None
    why = (got or {}).get('err') or 'the walk did not arrive'
    moved = await hcmd(io, r, 'enter ' + place, 'enter', HELPER_WAIT)
    for _ in range(2 if video_on() else 0):   # O689 (video run): no answer (the bot died, the server was busy) or a refusal: asked again, the bot is in the temple
        if isinstance(moved, dict) and not moved.get('err'):
            break
        await io.sleep(3.0)
        moved = await hcmd(io, r, 'enter ' + place, 'enter', HELPER_WAIT)
    if not isinstance(moved, dict) or moved.get('err'):
        return 'no way to %s: %s; the teleport: %s' % (place, why, str((moved or {}).get('err') or 'no answer')[:50]), got, None
    again = await hcmd(io, r, 'path ' + place, 'path')
    return 'helper', again if isinstance(again, dict) else got, fallback_note('enter ' + place, why)


# ------------------------------------------------------------------------------------------------ the dungeons, played (O589)
# A dungeon in closed test mode: the bots go to a dungeon entrance on foot, step on it (the window), queue, and play the run like a
# person: the monsters nearest first until the boss is unlocked, then the boss, loot, and out by the exit teleport the server gives
# after a clear. The helper only reads (`!tester dungeon`: what a person sees on the screen) and gives the engine path to the next
# goal; the walk, the fights (the class's own rotation and potions) and the loot are the bot's own. No teleport inside the run.
DUNGEON_BUDGET = 1000.0   # seconds a run is played at most (the server's own limit is 15 minutes)
DUNGEON_STEPS = 6         # steps between two looks
DUNGEON_QUEUE_WAIT = 90.0 # seconds a queued bot waits for its run (a player's run may be ahead of it)
DUNGEON_START_WAIT = 20.0 # seconds from the start of the run to the first look inside
DUNGEON_FIGHT_MIN = 180.0 # seconds at a monster or the boss without any progress that make a failure (damage, targets, the monsters)
DUNGEON_STUCK = 30.0      # seconds on one tile with a goal elsewhere: the walk is blocked there
DUNGEON_MISSES = 6        # looks without an answer in a row
DUNGEON_BUSY = {}         # dungeon id -> bot name, while a bot plays it
DUNGEON_DONE = {}         # dungeon id -> bot name, once a bot played it in this run (one play of each dungeon is the coverage)
DUNGEON_MEMBERS = {}      # member name -> leader name, while a party plays


def reset_dungeon_turn():
    DUNGEON_DIFF_DONE.clear()
    DUNGEON_BUSY.clear()
    DUNGEON_DONE.clear()
    DUNGEON_MEMBERS.clear()


def dungeon_refusal(a, level=0):
    """(status, text) when this bot must not start the dungeon check, else None: from its `!tester dungeon` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester dungeon (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if not a.get('on'):
        return SKIP, 'the closed mode switch reads off'
    if a.get('inside'):
        return SKIP, 'the bot is inside a dungeon already'
    if a.get('queued'):
        return SKIP, 'the bot is queued for a dungeon already'
    if not a.get('list'):
        return SKIP, 'no dungeon list'
    return None


def dungeon_pick(a, level=0):
    """the dungeon this bot plays: the highest of its level not played or being played by another bot in this run.
    -> (dungeon dict, None) or (None, the skip text)"""
    have = int(a.get('level') or level or 0)
    ok = [d for d in a.get('list') or [] if isinstance(d, dict) and isinstance(d.get('id'), int) and not d.get('weekly')]   # the Weekly Challenge: its own check (O651)
    fit = [d for d in ok if int(d.get('level') or 0) <= have]
    if not fit:
        low = min([int(d.get('level') or 0) for d in ok] or [0])
        return None, 'level %d: the lowest dungeon needs level %d' % (have, low)
    free = [d for d in fit if d['id'] not in DUNGEON_BUSY and d['id'] not in DUNGEON_DONE]
    if not free:
        names = sorted(set(list(DUNGEON_DONE.values()) + list(DUNGEON_BUSY.values())))
        return None, 'every dungeon of level %d was played in this run (by %s)' % (have, ', '.join(names) or 'another bot')
    return max(free, key=lambda d: (int(d.get('level') or 0), -d['id'])), None


def dungeon_problems(a, size=None):
    """[text] for one inside-a-run answer: whatever says the run is not the testers' own"""
    out = []
    r = a.get('run') if isinstance(a, dict) else None
    if not isinstance(r, dict):
        return out
    if r.get('side') != 'tester':
        out.append('a tester is in a %s dungeon run (it must be the testers\' own)' % r.get('side'))
    if size is not None and int(r.get('members') or 0) > size:
        out.append('%s players in the testers\' dungeon run, the party is %d bots at most (a player may be in it)' % (r.get('members'), size))
    return out


def difficulty_problems(a, trace):
    """[text] for one inside-a-run answer (O651): the run's difficulty is the one the check expects (the queue's request, or the fixed one of the
    Weekly Challenge), and the difficulty is on the monsters (`scaled`: monsters of the run that carry it). Keeps the most scaled in the trace"""
    out = []
    r = a.get('run') if isinstance(a, dict) else None
    if not isinstance(r, dict):
        return out
    want = trace.get('difficulty')
    if want is not None and r.get('difficulty') is not None and int(r['difficulty']) != int(want):
        out.append('the run is at difficulty %s, the check expects %s (queued for %s)' % (r['difficulty'], want, trace.get('asked')))
    if isinstance(r.get('scaled'), int):
        trace['scaled'] = max(trace.get('scaled', 0), r['scaled'])
        trace['monsters'] = max(trace.get('monsters', 0), int(r.get('left') or 0))
    return out


def dungeon_verdict(t):
    """(status, text) from the trace of a played run: faults, kills (percent reached), won (boss down after the unlock), unlocked,
    fought (seconds at a monster or the boss without progress), stuck, steps, secs, left, members, title"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = 'came %s, %d bot(s), %d step(s), %d%% of the monsters dead%s%s in %d s, left by %s' % (
        'on foot from the temple' if t.get('came') == 'foot' else 'by a helper teleport next to the entrance', t.get('members', 1),
        t.get('steps', 0), t.get('percent', 0), ', boss unlocked' if t.get('unlocked') else '', ', boss slain' if t.get('won') else '',
        t.get('secs', 0), t.get('left', '?'))
    if t.get('fallbacks'):
        how += '; teleport in place of walking: ' + ', '.join(t['fallbacks'])
    if t.get('asked', 1) > 1 or t.get('difficulty', 1) > 1:
        how += '; difficulty %s%s, %d of %d monster(s) scaled' % (t.get('difficulty'), ' (asked for %s)' % t['asked'] if t.get('asked') != t.get('difficulty') else '',
                                                                t.get('scaled', 0), t.get('monsters', 0))
    m = t.get('mech')
    if m:   # O1182: the mechanism on the way to the boss
        how += '; mechanism %s %s of %s, %d use(s)%s%s' % (m.get('kind'), m.get('done'), m.get('need'), t.get('used', 0),
                                                         ' (optional)' if m.get('optional') else '',
                                                         ', THE GATE GAVE WAY before it was done' if m.get('gaveWay') else '')
    if t.get('won') or t.get('percent', 0) > 0:
        return PASS, '%s: %s' % (t.get('title') or 'dungeon', how)
    if t.get('fought', 0) >= DUNGEON_FIGHT_MIN:
        return FAIL, 'fought %d s at the first monsters and killed none (damage, targets or the monsters)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s' % (t['stuck'][0], t['stuck'][1], DUNGEON_STUCK)
    if t.get('died'):
        return SKIP, 'the bot died before it killed a monster (level %s against the dungeon)' % t.get('level', '?')
    return SKIP, 'no monster was killed in %d s' % t.get('secs', 0)


async def dungeon_look(io, r):
    return await hcmd(io, r, 'dungeon state', 'dungeon')


async def check_closed_dungeon(io, name, cls, level):
    """a bot (and a partner when the dungeon takes two) walks to a dungeon entrance, queues and plays the run: monsters, boss, loot, out"""
    key = 'closed_dungeon'
    if name in DUNGEON_MEMBERS:
        return Result(key, name, cls, SKIP, 'played as the member of the party of %s (its result is the party\'s)' % DUNGEON_MEMBERS[name])
    a = await io.helper('dungeon state', 'dungeon', ANSWER)
    no = dungeon_refusal(a, level)
    if no:
        return Result(key, name, cls, no[0], no[1])
    dg, why = dungeon_pick(a, level)
    if dg is None:
        return Result(key, name, cls, SKIP, why)
    DUNGEON_BUSY[dg['id']] = name
    partners = []
    result = None
    try:
        result = await dungeon_play(io, name, cls, a, dg, partners)
    finally:
        DUNGEON_BUSY.pop(dg['id'], None)
        if result is not None and result.status == PASS:
            DUNGEON_DONE[dg['id']] = name
        for p in list(partners):
            DUNGEON_MEMBERS.pop(p, None)
            await io.party('leave', p)
        io.raid_mode([name] + partners, False)
    return result


async def dungeon_play(io, name, cls, a, dg, partners, key='closed_dungeon', difficulty=1, title=None):
    """one run of dungeon dg at `difficulty` (O651: 2 to 6 and the Weekly Challenge, whose fixed difficulty wins over the request). A difficulty
    above the one unlocked is unlocked on the bot's own progress first (the helper's TEST ONLY `dungeon unlock`: a person earns it with one clear
    of each difficulty before)"""
    size = max(1, int(dg.get('size') or 1))
    expect = int(dg.get('fixed') or difficulty)
    while len(partners) + 1 < size:
        other = await io.partner(min_level=int(dg.get('level') or 0))
        if not other:
            break
        DUNGEON_MEMBERS[other] = name
        partners.append(other)
    squad = [{'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}]
    for p in list(partners):
        m = await io.helper_of(p, 'dungeon state', 'dungeon', ANSWER)
        if dungeon_refusal(m, 0) is not None:
            DUNGEON_MEMBERS.pop(p, None)
            partners.remove(p)
            continue
        squad.append({'name': p, 'lead': False, 'walker': RaidWalker(), 'inside': False})
    # the potions topped up, then the temple and the way to an entrance on foot (the helper only when there is no path)
    for r in squad:
        await hcmd(io, r, 'bag', 'bag', HELPER_WAIT)
    fallbacks, came = [], {}
    for r in squad:
        if not (await io.go('town') if r['lead'] else await io.go_of(r['name'], 'town')):
            return Result(key, name, cls, SKIP, 'the helper did not bring the bot to the temple')
        await io.sleep(SETTLE)
        how, got, note = await walk_to_place(io, r, 'dungeon')
        if how not in ('foot', 'helper'):
            return Result(key, name, cls, SKIP, how[:110])
        came[r['name']] = how
        if note:
            fallbacks.append(note)
        # the last step is onto the entrance tile: that opens the window, as for a player
        here, dest = (got or {}).get('pos'), (got or {}).get('dest')
        for step in raid_plan(here, dest, 1):
            await raid_walk(io, r, step)
        await io.sleep(1.0)
    if len(squad) > 1:
        await io.party('form', squad[1]['name'])
    io.raid_mode([r['name'] for r in squad], True, keep_flee=True)
    window = await io.request('dungeons', 'fetch', {}, ['list', 'dungeon'], ANSWER)
    if window is None:
        return Result(key, name, cls, SKIP, 'no answer from the dungeons window (not installed)', fallbacks)
    if difficulty > int(dg.get('max') or 1) and not dg.get('fixed'):
        for r in squad:
            got = await hcmd(io, r, 'dungeon unlock %d %d' % (dg['id'], difficulty), 'dungeon', HELPER_WAIT)
            if not isinstance(got, dict) or got.get('err') or int(got.get('unlocked') or 0) < difficulty:
                return Result(key, name, cls, SKIP, 'difficulty %d could not be unlocked: %s' % (
                    difficulty, str((got or {}).get('err') or 'no answer')[:60]), fallbacks)
    # queue, each bot from its own window; the run starts when the group is full or the solo wait is over
    for r in squad:
        data = {'id': dg['id'], 'difficulty': difficulty}
        reply, _calm = await queue_dungeon_calm(io, r, data)   # O661: a bot in a fight waits at the door and asks again
        if reply is not None and (reply.get('data') or {}).get('joined') is False and r['lead']:
            said = str((reply.get('data') or {}).get('text') or (reply.get('data') or {}).get('why') or '') or recent_text(io, 2)   # O660: the server's own words
            return Result(key, name, cls, SKIP, 'the queue refused the bot (level, a cooldown, a fight or the dungeon\'s own rule)%s' % (
                ': ' + said[:90] if said else ''), fallbacks)
    waited, state = 0.0, None
    while waited <= DUNGEON_QUEUE_WAIT and io.alive():
        state = await dungeon_look(io, squad[0])
        if isinstance(state, dict) and state.get('inside'):
            break
        if isinstance(state, dict) and not state.get('queued') and waited >= 4.0:
            return Result(key, name, cls, SKIP, 'the bot is not in the queue after the request (level, a cooldown or a fight)', fallbacks)
        await io.sleep(2.0)
        waited += 2.0
    if not (isinstance(state, dict) and state.get('inside')):
        for r in squad:   # a queue entry is left by sending the request again (the window's one button)
            await (io.request('dungeons', 'queue', {'id': dg['id'], 'difficulty': difficulty}, ['queue'], ANSWER) if r['lead']
                   else io.request_of(r['name'], 'dungeons', 'queue', {'id': dg['id'], 'difficulty': difficulty}, ['queue'], ANSWER))
        return Result(key, name, cls, SKIP, 'the dungeon did not start in %d s (a run of players is ahead of the testers)' % int(DUNGEON_QUEUE_WAIT), fallbacks)
    for r in squad:
        s = state if r['lead'] else await dungeon_look(io, r)
        r['inside'] = bool(isinstance(s, dict) and s.get('inside'))
    trace = {'faults': [], 'steps': 0, 'percent': 0, 'unlocked': False, 'won': False, 'fought': 0.0, 'stuck': None, 'secs': 0,
             'left': '?', 'members': sum(1 for r in squad if r['inside']), 'title': dg.get('title'), 'died': False,
             'level': a.get('level'), 'came': 'foot' if all(h == 'foot' for h in came.values()) else 'helper',
             'size': size, 'fallbacks': fallbacks, 'key': key, 'difficulty': expect, 'asked': difficulty, 'scaled': 0, 'monsters': 0}
    if title:
        trace['title'] = title
    res = await dungeon_walk_all(io, name, cls, squad, trace)
    return res


async def dungeon_walk_all(io, name, cls, squad, trace):
    """the play loop: look, then each bot walks, waits or fights by what the screen says, until the run is over or the time is"""
    key = trace.get('key', 'closed_dungeon')
    elapsed, misses = 0.0, 0
    fight_since, progress, boss_seen, looted = None, None, False, 0.0
    home = home_rule(key, name, cls, trace.get('level'))   # O659: the way home of a second retreat
    keep_trace(io, trace)   # O809
    while io.alive():
        looks = {}
        for r in squad:
            looks[r['name']] = await dungeon_look(io, r) if r['inside'] else None
        lead = looks.get(squad[0]['name'])
        if not isinstance(lead, dict):
            misses += 1
            if misses >= DUNGEON_MISSES:
                trace['left'] = 'no answer from the helper'
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        if not lead.get('inside'):
            trace['left'] = 'the exit teleport' if trace['won'] else 'the run ended (time, death or the exit)'
            trace['died'] = not trace['won'] and elapsed < DUNGEON_BUDGET and not trace['unlocked']
            break
        trace['faults'] += [p for p in dungeon_problems(lead, trace['size']) + difficulty_problems(lead, trace) if p not in trace['faults']]
        if trace['faults']:
            break
        run = lead.get('run') or {}
        guide = lead.get('guide') or {}
        spent = await retreat_or_home(io, squad[0], lead, trace, guide, home)   # O659: the retreat of the dungeon loop; a second one goes home
        if trace.get('gone'):
            trace['left'] = 'retreated home'
            break
        if spent:
            elapsed += spent
            continue
        pct = int(run.get('percent') or 0)
        if pct > trace['percent']:
            trace['percent'] = pct
            if elapsed - looted >= 3.0:   # the corpses of the pack: the bot takes the loot as it does anywhere
                await io.loot()
                looted = elapsed
        trace['unlocked'] = trace['unlocked'] or bool(run.get('unlocked'))
        if run.get('bossHp') is not None:
            boss_seen = True
        if run.get('unlocked') and boss_seen and run.get('bossHp') is None:
            trace['won'] = True
            await io.loot()
        if isinstance(run.get('mech'), dict):
            trace['mech'] = run['mech']
        mark = (run.get('percent'), run.get('left'), run.get('bossHp'), run.get('unlocked'), (run.get('mech') or {}).get('done'))
        if mark != progress:
            progress, fight_since = mark, None
        mode = guide.get('mode')
        if mode == 'use' and isinstance(guide.get('goal'), dict) and guide.get('clientId') and not run.get('unlocked'):
            await io.use_at(guide['goal'], guide['clientId'], guide.get('stack') or 1)   # O1182: a lever, a brazier, a valve, the flame, an altar
            trace['used'] = trace.get('used', 0) + 1
            elapsed += 1.5   # the wait of use_at
        if mode == 'fight':
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        elif mode != 'wait':
            fight_since = None
        if elapsed >= DUNGEON_BUDGET:
            trace['left'] = 'a close by the helper (the time of the check)'
            break
        sent = {}
        for r in squad:
            s = looks.get(r['name'])
            g = (s or {}).get('guide') or {}
            if not r['inside'] or not isinstance(s, dict) or not s.get('inside'):
                r['inside'] = False
                continue
            if g.get('mode') == 'walk' and isinstance(g.get('goal'), dict):
                plan = r['walker'].steps(s['pos'], g['goal'], DUNGEON_STEPS, elapsed)
                if not r['walker'].blocked:   # the engine's path first (walls, doors); the side step only when the way is blocked
                    got = await hcmd(io, r, 'dungeon path', 'dungeon')
                    steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
                    plan = steps[:DUNGEON_STEPS] or plan
                sent[r['name']] = plan
                if r['lead'] and r['walker'].stuck(elapsed) >= DUNGEON_STUCK:
                    trace['stuck'] = (s['pos']['x'], s['pos']['y'])
            elif g.get('mode') == 'dodge' and isinstance(g.get('goal'), dict) and isinstance(s.get('pos'), dict):
                trace['dodged'] = trace.get('dodged', 0) + 1   # O809: a telegraph the guide names: the O652 / O684 dodge steps to its safe tile
                sent[r['name']] = dodge_route(s, g['goal'])
        for i in range(max([DUNGEON_STEPS] + [len(v) for v in sent.values()])):   # O809: a dodge may take more steps than a walk
            moved = False
            for r in squad:
                plan = sent.get(r['name']) or []
                if i < len(plan):
                    await raid_walk(io, r, plan[i])
                    trace['steps'] += 1
                    moved = True
            if not moved:
                break
            await io.sleep(RAID_STEP)
            elapsed += RAID_STEP
        await io.sleep(RAID_LOOK)
        elapsed += RAID_LOOK
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    # out: the run of the testers is closed so the dungeon is free for the next one
    closed = await io.helper('dungeon close', 'dungeon', ANSWER)
    after = await io.helper('dungeon state', 'dungeon', ANSWER)
    if isinstance(after, dict) and after.get('inside'):
        trace['faults'].append('the bot is still inside the dungeon after the close')
    if trace['left'] == '?' and isinstance(closed, dict) and closed.get('closed'):
        trace['left'] = 'a close by the helper'
    status, text = dungeon_verdict(trace)
    status, text = home_verdict(trace, status, text)   # O659
    return Result(key, name, cls, status, text, trace.get('fallbacks'))


# ------------------------------------------------------------------------------------------------ dungeon difficulties 2 to 6 and the Weekly Challenge (O651)
# The same walk and fights as closed_dungeon (a closed check: the run is the testers' own, never ranked or recorded) at a higher difficulty or in the
# Weekly Challenge's dungeon. The difficulty a person unlocks by clearing the one before is written to the bot's own progress by the helper (TEST ONLY
# `dungeon unlock`), the queue asks for it like the window's button, and the run must carry it: `run.difficulty` and the monsters scaled (health and
# damage x the table of dungeons_difficulty.lua). The Weekly Challenge has one difficulty for every run: the bot asks for another and the run must
# be at the fixed one; its board (challenge_solo, challenge_party) must list no tester before and after.
DUNGEON_DIFFS = (2, 3, 4, 5, 6)
DUNGEON_DIFF_DONE = {}   # difficulty -> bot name, once a bot played it in this run
DUNGEON_DIFF_MARGIN = {2: 1.0, 3: 1.3, 4: 1.7, 5: 2.2, 6: 3.0}   # the level over the dungeon's own a bot needs for the difficulty (health x2 to x13, damage x1.3 to x6)
WEEKLY_ASK = 3           # the difficulty the bot asks the Weekly Challenge for (its own rule ignores it)


def reset_difficulty_turn():
    DUNGEON_DIFF_DONE.clear()


def dungeon_difficulty_pick(a, level=0):
    """(dungeon, difficulty, None) this bot plays: the highest difficulty not played yet in this run that the bot's level carries on a dungeon no bot is
    in (solo dungeons first, then the lowest level), else (None, None, the skip text)"""
    have = int(a.get('level') or level or 0)
    top = int(a.get('maxDifficulty') or 6)
    plain = [d for d in a.get('list') or [] if isinstance(d, dict) and isinstance(d.get('id'), int) and not d.get('fixed') and not d.get('weekly')]
    free = [d for d in plain if d['id'] not in DUNGEON_BUSY]
    todo = [d for d in DUNGEON_DIFFS if d <= top and d not in DUNGEON_DIFF_DONE]
    if not todo:
        return None, None, 'every difficulty of 2 to %d was played in this run (by %s)' % (top, ', '.join(sorted(set(DUNGEON_DIFF_DONE.values()))) or 'other bots')
    for d in sorted(todo, reverse=True):
        fit = [g for g in free if have >= int(int(g.get('level') or 0) * DUNGEON_DIFF_MARGIN[d])]
        if fit:
            return min(fit, key=lambda g: (int(g.get('size') or 1), int(g.get('level') or 0), g['id'])), d, None
    low = min([int(g.get('level') or 0) for g in plain] or [0])
    return None, None, 'level %d: no free dungeon carries difficulty %d (the lowest dungeon needs level %d, x%.1f)' % (have, min(todo), low, DUNGEON_DIFF_MARGIN[min(todo)])


async def check_dungeon_difficulty(io, name, cls, level):
    """a dungeon at difficulty 2 to 6: unlock it on the bot's progress, queue for it, play the run, the run must carry it"""
    key = 'dungeon_difficulty'
    if name in DUNGEON_MEMBERS:
        return Result(key, name, cls, SKIP, 'played as the member of the party of %s (its result is the party\'s)' % DUNGEON_MEMBERS[name])
    a = await io.helper('dungeon state', 'dungeon', ANSWER)
    no = dungeon_refusal(a, level)
    if no:
        return Result(key, name, cls, no[0], no[1])
    dg, diff, why = dungeon_difficulty_pick(a, level)
    if dg is None:
        return Result(key, name, cls, SKIP, why)
    DUNGEON_BUSY[dg['id']] = name
    partners = []
    result = None
    try:
        result = await dungeon_play(io, name, cls, a, dg, partners, key=key, difficulty=diff, title='%s at difficulty %d' % (dg.get('title') or 'dungeon', diff))
    finally:
        DUNGEON_BUSY.pop(dg['id'], None)
        if result is not None and result.status == PASS:
            DUNGEON_DIFF_DONE[diff] = name
        for p in list(partners):
            DUNGEON_MEMBERS.pop(p, None)
            await io.party('leave', p)
        io.raid_mode([name] + partners, False)
    return result


def weekly_board_problem(w, when):
    """the text of a Weekly Challenge board that lists a tester, else None: w is the `weekly` part of `!tester dungeon weekly`"""
    if isinstance(w, dict) and int(w.get('testersListed') or 0) > 0:
        return 'the Weekly Challenge boards list %s tester(s) %s (a tester run is never ranked)' % (w['testersListed'], when)
    return None


async def check_weekly_challenge(io, name, cls, level):
    """the Weekly Challenge dungeon: asks for another difficulty, the run is at the fixed one, a tester is on neither board before or after"""
    key = 'weekly_challenge'
    if name in DUNGEON_MEMBERS:
        return Result(key, name, cls, SKIP, 'played as the member of the party of %s (its result is the party\'s)' % DUNGEON_MEMBERS[name])
    a = await io.helper('dungeon state', 'dungeon', ANSWER)
    no = dungeon_refusal(a, level)
    if no:
        return Result(key, name, cls, no[0], no[1])
    dg = next((d for d in a.get('list') or [] if isinstance(d, dict) and d.get('weekly') and isinstance(d.get('id'), int)), None)
    if dg is None:
        return Result(key, name, cls, SKIP, 'no Weekly Challenge in the dungeon list (not built this week)')
    have = int(a.get('level') or level or 0)
    if have < int(dg.get('level') or 0):
        return Result(key, name, cls, SKIP, 'level %d: the Weekly Challenge needs level %s' % (have, dg.get('level')))
    if dg['id'] in DUNGEON_BUSY:
        return Result(key, name, cls, SKIP, 'another bot plays the Weekly Challenge now (%s)' % DUNGEON_BUSY[dg['id']])
    w0 = await io.helper('dungeon weekly', 'dungeon', ANSWER)
    w = (w0 or {}).get('weekly') if isinstance(w0, dict) else None
    if not isinstance(w, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester dungeon weekly (old helper file)')
    if not w.get('current'):
        return Result(key, name, cls, SKIP, 'the Weekly Challenge layout is not this week\'s (built %s)' % w.get('built'))
    bad = weekly_board_problem(w, 'before the run')
    if bad:
        return Result(key, name, cls, FAIL, bad)
    DUNGEON_BUSY[dg['id']] = name
    partners = []
    result = None
    try:
        result = await dungeon_play(io, name, cls, a, dg, partners, key=key, difficulty=WEEKLY_ASK, title='Weekly Challenge %s (%s)' % (w.get('built'), w.get('theme')))
    finally:
        DUNGEON_BUSY.pop(dg['id'], None)
        for p in list(partners):
            DUNGEON_MEMBERS.pop(p, None)
            await io.party('leave', p)
        io.raid_mode([name] + partners, False)
    if result is not None and result.status != SKIP:
        w1 = await io.helper('dungeon weekly', 'dungeon', ANSWER)
        bad = weekly_board_problem((w1 or {}).get('weekly') if isinstance(w1, dict) else None, 'after the run')
        if bad:
            return Result(key, name, cls, FAIL, bad, result.fallbacks)
    return result


# ------------------------------------------------------------------------------------------------ the group queue and the party finder (O589)
# Two checks of closed mode, both with two bots that form a group the way people do: through the windows. The server keeps them apart
# from the players (a group or a listing has a side, the modes pair by side); the live rules are asked by closed_guards.
GQ_WAIT = 45.0     # seconds from the join to a run of the group (a ready check and the dungeon's next tick)
GQ_LOOK = 1.0      # seconds between two looks
PF_ROLES = ('tank', 'healer', 'dps', 'support')


def groupqueue_pick(listing, have, taken):
    """the dungeon of a group of two: the highest one both bots may enter that no bot plays now. -> dict or None"""
    sized = [d for d in listing or [] if isinstance(d, dict) and isinstance(d.get('id'), int) and int(d.get('size') or 1) >= 2
             and int(d.get('level') or 0) <= have and d['id'] not in taken]
    return max(sized, key=lambda d: (int(d.get('level') or 0), -d['id'])) if sized else None


def groupqueue_text(reply):
    return str(((reply or {}).get('data') or {}).get('text') or '')[:90]


def groupqueue_refusal(text):
    """(status, text) of a join the Group Queue refused: a closed-mode text with the mode on is a bug, the rest is the state of the world"""
    if 'Closed test mode is off' in text or 'never mixed' in text:
        return FAIL, 'the Group Queue refused a party of testers with the mode on: %s' % text
    return SKIP, 'the Group Queue did not take the party: %s' % (text or 'no reason')


async def check_closed_groupqueue(io, name, cls, level):
    """two testers form a party, join a dungeon through the Group Queue, both accept the ready check, and the run of the testers starts"""
    key = 'closed_groupqueue'
    a = await io.helper('dungeon state', 'dungeon', ANSWER)
    no = dungeon_refusal(a, level)
    if no:
        return Result(key, name, cls, no[0], no[1])
    two = [int(d.get('level') or 0) for d in a['list'] if isinstance(d, dict) and int(d.get('size') or 1) >= 2]
    if not two:
        return Result(key, name, cls, SKIP, 'no dungeon takes a group of two')
    if int(a.get('level') or level or 0) < min(two):
        return Result(key, name, cls, SKIP, 'level %d: the lowest dungeon for two needs level %d' % (int(a.get('level') or level or 0), min(two)))
    other = await io.partner(min_level=min(two))
    if not other:
        return Result(key, name, cls, SKIP, 'no free bot of level %d in game' % min(two))
    try:
        return await groupqueue_play(io, name, cls, a, other)
    finally:
        await io.party('leave', other)


async def groupqueue_play(io, name, cls, a, other):
    key = 'closed_groupqueue'
    b = await io.helper_of(other, 'dungeon state', 'dungeon', ANSWER)
    no = dungeon_refusal(b, 0)
    if no:
        return Result(key, name, cls, SKIP, 'the partner %s: %s' % (other, no[1]))
    have = min(int(a.get('level') or 0), int(b.get('level') or 0))
    dg = groupqueue_pick(a['list'], have, set(DUNGEON_BUSY))
    if dg is None:
        return Result(key, name, cls, SKIP, 'no dungeon for two at level %d that no bot plays now' % have)
    DUNGEON_BUSY[dg['id']] = name
    try:
        if not await io.go('town') or not await io.go_of(other, 'town'):
            return Result(key, name, cls, SKIP, 'the helper did not bring both bots to the temple')
        await io.sleep(SETTLE)
        if not await io.party('form', other):
            return Result(key, name, cls, SKIP, 'the invite could not be sent')
        await io.sleep(SETTLE)
        window = await io.request('groupQueue', 'open', {}, ['state'], ANSWER)
        if window is None:
            return Result(key, name, cls, SKIP, 'no answer from the Group Queue window (not installed)')
        join = await io.request('groupQueue', 'join', {'dungeon': {'id': dg['id'], 'difficulty': 1}}, ['state', 'msg'], ANSWER)
        if join is not None and join.get('action') == 'msg':
            no = groupqueue_refusal(groupqueue_text(join))
            return Result(key, name, cls, no[0], no[1])
        saw_check, answered, run, waited = False, set(), None, 0.0
        while waited <= GQ_WAIT and io.alive():
            st = await io.request('groupQueue', 'query', {}, ['state'], ANSWER)
            group = ((st or {}).get('data') or {}).get('group') or {}
            check = group.get('check')
            if isinstance(check, dict):
                saw_check = True
                for who in (name, other):
                    if who in answered:
                        continue
                    answered.add(who)
                    await (io.request('groupQueue', 'accept', {}, ['state', 'checkEnd'], ANSWER) if who == name
                           else io.request_of(other, 'groupQueue', 'accept', {}, ['state', 'checkEnd'], ANSWER))
            la = await io.helper('dungeon state', 'dungeon', ANSWER)
            if isinstance(la, dict) and la.get('inside'):
                run = la
                break
            await io.sleep(GQ_LOOK)
            waited += GQ_LOOK
        if run is None:
            await io.request('groupQueue', 'leave', {}, ['state', 'msg'], ANSWER)
            why = 'the ready check was accepted by both' if len(answered) == 2 else 'no ready check came'
            return Result(key, name, cls, SKIP, 'no run in %d s (%s; a run of players ahead of the testers?)' % (int(GQ_WAIT), why))
        lb = await io.helper_of(other, 'dungeon state', 'dungeon', ANSWER)
        r = (run.get('run') or {})
        problems = dungeon_problems(run, 2)
        if int(r.get('members') or 0) < 2 or not (isinstance(lb, dict) and lb.get('inside')):
            problems.append('the party of two started with %s member(s) inside' % r.get('members'))
        if not saw_check:
            problems.append('the party was started without a ready check')
        await io.helper('dungeon close', 'dungeon', ANSWER)
        after = await io.helper('dungeon state', 'dungeon', ANSWER)
        if isinstance(after, dict) and after.get('inside'):
            problems.append('the bot is still inside the dungeon after the close')
        if problems:
            return Result(key, name, cls, FAIL, '; '.join(problems[:3]))
        return Result(key, name, cls, PASS, 'party of 2 in the Group Queue for %s: ready check accepted by both, a run of the testers started (%d s)'
                      % (dg.get('title') or dg['id'], int(waited)))
    finally:
        DUNGEON_BUSY.pop(dg['id'], None)


def pf_pick_activity(init):
    """(activity dict, None) the listing is made for: the first activity that needs no title; else the first. (None, text) when none"""
    acts = [x for x in ((init or {}).get('acts') or []) if isinstance(x, dict) and x.get('k')]
    if not acts:
        return None, 'the window lists no activity'
    plain = [x for x in acts if not x.get('title')]
    return (plain or acts)[0], None


def pf_listing(act, role, want, init):
    """the data of a `post` request for one wanted slot of `want`"""
    d = {'a': act['k'], 'want': {want: 1}, 'minLevel': 1, 'role': role, 'exp': int((init or {}).get('defExp') or 30), 'nk': 0}
    if isinstance(act.get('range'), dict):
        d['lo'] = d['hi'] = int(act['range'].get('min') or 1)
    if act.get('targets'):
        d['t'] = 1
    if act.get('title'):
        d['title'] = 'Tester group'
    return d


def pf_roles(init):
    return [r for r in ((init or {}).get('my') or []) if r in PF_ROLES]


async def check_closed_party_finder(io, name, cls, level):
    """a tester lists a group in the Party Finder, another tester finds it, applies, is accepted by the leader and joins the party"""
    key = 'closed_party_finder'
    other = await io.partner()
    if not other:
        return Result(key, name, cls, SKIP, 'no free bot in game')
    listed = None
    try:
        init = await io.request('partyFinder', 'open', {}, ['init'], ANSWER)
        init_b = await io.request_of(other, 'partyFinder', 'open', {}, ['init'], ANSWER)
        if init is None or init_b is None:
            return Result(key, name, cls, SKIP, 'no answer from the Party Finder window (not installed)')
        a_init, b_init = init.get('data') or {}, init_b.get('data') or {}
        mine, theirs = pf_roles(a_init), pf_roles(b_init)
        if not mine or not theirs:
            return Result(key, name, cls, SKIP, 'no role either bot can fill')
        act, why = pf_pick_activity(a_init)
        if act is None:
            return Result(key, name, cls, SKIP, why)
        post = await io.request('partyFinder', 'post', pf_listing(act, mine[0], theirs[0], a_init), ['list', 'notice'], ANSWER)
        text = str(((post or {}).get('data') or {}).get('text') or '')
        if post is None:
            return Result(key, name, cls, SKIP, 'no answer to the listing')
        if post.get('action') == 'notice':
            if 'Closed test mode is off' in text or 'never mixed' in text:
                return Result(key, name, cls, FAIL, 'the Party Finder refused a tester with the mode on: %s' % text[:80])
            return Result(key, name, cls, SKIP, 'the listing was refused: %s' % text[:80])
        mine_row = (post.get('data') or {}).get('mine') or {}
        listed = mine_row.get('id')
        if listed is None:
            return Result(key, name, cls, SKIP, 'the answer to the listing holds no listing of the bot')
        seen = await io.request_of(other, 'partyFinder', 'refresh', {}, ['list'], ANSWER)
        rows = ((seen or {}).get('data') or {}).get('rows') or []
        row = next((r for r in rows if isinstance(r, dict) and r.get('id') == listed), None)
        if row is None:
            return Result(key, name, cls, FAIL, 'a tester\'s listing is not in another tester\'s Party Finder (%d rows)' % len(rows))
        await io.request_of(other, 'partyFinder', 'apply', {'id': listed, 'role': theirs[0]}, ['notice', 'list'], ANSWER)
        look = await io.request('partyFinder', 'refresh', {}, ['list'], ANSWER)
        apps = (((look or {}).get('data') or {}).get('mine') or {}).get('apps') or []
        app = next((x for x in apps if isinstance(x, dict) and x.get('n') == other), None)
        if app is None:
            return Result(key, name, cls, FAIL, '%s applied to the listing, the leader sees %d application(s) and not it' % (other, len(apps)))
        await io.request('partyFinder', 'accept', {'id': listed, 'g': app.get('g')}, ['list', 'notice'], ANSWER)
        await io.sleep(SETTLE)
        if not await io.party('join', other):
            return Result(key, name, cls, SKIP, 'the bots could not join the party of the invite')
        await io.sleep(SETTLE)
        p = await io.helper('party', 'party', ANSWER)
        if not p or p.get('err'):
            return Result(key, name, cls, SKIP, 'no answer to !tester party')
        if int(p.get('size') or 0) < 2:
            if not partner_kept(io, other):
                return Result(key, name, cls, SKIP, PARTNER_GONE)
            return Result(key, name, cls, FAIL, 'the leader accepted %s through the finder, the party has %s member(s)' % (other, p.get('size')))
        return Result(key, name, cls, PASS, 'listed (%s), found by %s, applied, accepted, joined: party of %s among testers' % (
            act.get('n') or act['k'], other, p.get('size')))
    finally:
        if listed is not None:
            await io.request('partyFinder', 'unlist', {'id': listed}, ['list', 'notice'], ANSWER)
        await io.party('leave', other)


# ------------------------------------------------------------------------------------------------ the siege and the guild boss, played (O592)
# Two checks of closed mode that play content the way a person does. The server keeps the testers' own side apart from the players (the
# siege has a side of its own, the guild boss a tester guild with a free hall and a small stone, the boards hide tester guilds); the helper
# only reads (`!tester siege`, `!tester guildboss`: what a person sees on the screen) and gives the engine path to the next goal, the
# walk, the donation, the summon and the fights are the bot's own.
SIEGE_BUDGET = 220.0      # seconds a siege is played at most (the testers' siege lasts a gather and a match: siege_config.lua `tester`)
SIEGE_STEPS = 6           # steps between two looks
SIEGE_HOLD_FIRST = 3      # points the first guild holds the obelisk alone before the rival walks to it: then the point must be contested
SIEGE_CONTEST_LOOKS = 4   # looks with both guilds on the point in which the server must call it contested
SIEGE_STUCK = 30.0        # seconds on one tile with a goal elsewhere: the walk is blocked there
SIEGE_MISSES = 6          # looks without an answer in a row
SIEGE_IN_WAIT = 4.0       # seconds from the step onto the portal to the look inside
SIEGE_TURN = {'by': None, 'members': {}}   # one siege check at a time: the leader that runs it and the rival leader it plays with


def reset_siege_turn():
    SIEGE_TURN['by'] = None
    SIEGE_TURN['members'].clear()


def siege_refusal(a, who='the bot'):
    """(status, text) when this bot must not play the siege, else None: from its `!tester siege` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester siege (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if not a.get('on'):
        return SKIP, 'the closed mode switch reads off'
    if a.get('running'):
        return SKIP, 'a siege is running already'
    if a.get('inside'):
        return SKIP, '%s is inside a siege already' % who
    if not a.get('guild'):
        return SKIP, '%s is in no tester guild' % who
    if int(a.get('level') or 0) < int(a.get('minLevel') or 0):
        return SKIP, '%s is level %s, the siege needs %s' % (who, a.get('level'), a.get('minLevel'))
    return None


def siege_problems(a):
    """[text] for one inside-the-siege answer: whatever says it is not the testers' own"""
    if not isinstance(a, dict) or not a.get('inside'):
        return []
    if a.get('side') != 'tester':
        return ['a tester is inside a %s siege (it must be the testers\' own)' % a.get('side')]
    return []


def siege_verdict(t):
    """(status, text) from the trace of a played siege: faults, both (both bots inside at once), score (the runner guild's best), held
    (looks the runner held the point alone), contested (the server called a tie contested), contest_looks, came, secs, fallbacks, stuck,
    left, guild, rival"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    if not t.get('both'):
        return SKIP, 'the two bots were never inside the siege together'
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s' % (t['stuck'][0], t['stuck'][1], SIEGE_STUCK)
    how = '%s on foot, %d step(s) in %d s' % ('came' if t.get('came') == 'foot' else 'came by a helper teleport next to the portal, then',
                                             t.get('steps', 0), t.get('secs', 0))
    if t.get('fallbacks'):
        how += '; teleport in place of walking: ' + ', '.join(t['fallbacks'])
    if t.get('score', 0) > 0 and t.get('contested'):
        return PASS, '%s held the Chaos Obelisk for %d point(s); with %s on it too the server called it contested; closed (%s)' % (
            t.get('guild'), t['score'], t.get('rival'), how)
    if t.get('held', 0) >= 8 and t.get('score', 0) <= 0:
        return FAIL, 'held the obelisk alone for %d looks and the guild scored 0' % t['held']
    if t.get('score', 0) > 0:
        return SKIP, 'the guild scored %d but the rival never stood on the obelisk with it (%s)' % (t['score'], how)
    return SKIP, 'the bots never reached the obelisk in %d s (%s)' % (t.get('secs', 0), how)


async def check_closed_siege(io, name, cls, level):
    """the leader of one tester guild and the leader of the other: the helper starts the testers' own siege, both walk to the portal,
    through the base's gate to the obelisk; the first holds it alone (it scores), the second comes and the point is contested"""
    key = 'closed_siege'
    if name in SIEGE_TURN['members']:
        return Result(key, name, cls, SKIP, 'played as the rival leader of %s (its result is the siege\'s)' % SIEGE_TURN['members'][name])
    plan = io.closed_plan()
    if not plan:
        return Result(key, name, cls, SKIP, 'this bot has no tester guild (too few bots for two guilds)')
    if not plan.get('leader'):
        return Result(key, name, cls, SKIP, 'not the leader of its guild')
    rival = io.online(plan.get('rival_leader'))
    if not rival:
        return Result(key, name, cls, SKIP, 'the leader of %s is not in game' % plan.get('rival'))
    if SIEGE_TURN['by'] not in (None, name):
        return Result(key, name, cls, SKIP, 'the siege is played by %s' % SIEGE_TURN['by'])
    SIEGE_TURN['by'] = name
    SIEGE_TURN['members'][rival] = name
    try:
        return await siege_play(io, name, cls, rival, plan)
    finally:
        io.raid_mode([name, rival], False)


async def siege_play(io, name, cls, rival, plan):
    key = 'closed_siege'
    squad = [{'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False},
             {'name': rival, 'lead': False, 'walker': RaidWalker(), 'inside': False}]
    a = await io.helper('siege state', 'siege', ANSWER)
    no = siege_refusal(a)
    if no:
        return Result(key, name, cls, no[0], no[1])
    b = await io.helper_of(rival, 'siege state', 'siege', ANSWER)
    no = siege_refusal(b, 'the rival leader')
    if no:
        return Result(key, name, cls, no[0], no[1])
    io.raid_mode([name, rival], True)
    for r in squad:
        if not (await io.go('town') if r['lead'] else await io.go_of(r['name'], 'town')):
            return Result(key, name, cls, SKIP, 'the helper did not bring the bot to the temple')
    await io.sleep(SETTLE)
    started = await io.helper('siege start', 'siege', HELPER_WAIT)
    if not isinstance(started, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester siege start')
    if started.get('err') or not started.get('started'):
        return Result(key, name, cls, SKIP, 'the testers\' siege did not start: %s' % str(started.get('why') or started.get('err'))[:90])
    fallbacks, came = [], {}
    trace = {'faults': [], 'steps': 0, 'both': False, 'inside': 0, 'score': 0, 'held': 0, 'contested': False, 'contest_looks': 0,
             'stuck': None, 'secs': 0, 'left': '?', 'guild': plan.get('guild'), 'rival': plan.get('rival'), 'fallbacks': fallbacks,
             'came': 'foot'}
    try:
        for r in squad:
            how, got = await walk_by_path(io, r, 'siege path', 'siege', near=1)
            came[r['name']] = how
            if how != 'foot':
                why = (got or {}).get('err') or 'the walk did not arrive'
                moved = await hcmd(io, r, 'siege portal', 'siege', HELPER_WAIT)
                if not isinstance(moved, dict) or moved.get('err'):
                    return Result(key, name, cls, SKIP, 'no way to the siege portal: %s; the teleport: %s' % (
                        str(why)[:50], str((moved or {}).get('err') or 'no answer')[:40]), fallbacks)
                fallbacks.append(fallback_note('siege portal', why))
                trace['came'] = 'helper'
                got = await hcmd(io, r, 'siege path', 'siege')
            for attempt in range(2):   # the last step is onto the portal tile, as a person's
                here, dest = (got or {}).get('pos'), (got or {}).get('dest')
                for step in raid_plan(here, dest, 1):
                    await raid_walk(io, r, step)
                await io.sleep(SIEGE_IN_WAIT)
                look = await hcmd(io, r, 'siege state', 'siege')
                r['inside'] = bool(isinstance(look, dict) and look.get('inside'))
                if r['inside']:
                    break
                got = await hcmd(io, r, 'siege path', 'siege')
            if not r['inside']:
                trace['faults'].append('the siege portal did not take %s, a member of the tester guild it was started for' % r['name'])
                return Result(key, name, cls, FAIL, trace['faults'][0], fallbacks)
        trace['inside'] = 2
        return await siege_walk_all(io, name, cls, squad, trace)
    finally:
        closed = await io.helper('siege close', 'siege', ANSWER)   # standings and rewards of the testers, nothing stored
        trace['closed'] = bool(isinstance(closed, dict) and closed.get('closed'))


async def siege_walk_all(io, name, cls, squad, trace):
    key = 'closed_siege'
    rival = squad[1]['name']
    elapsed, misses = 0.0, 0
    while io.alive() and elapsed < SIEGE_BUDGET:
        looks = {}
        for r in squad:
            looks[r['name']] = await hcmd(io, r, 'siege state', 'siege')
        lead, riv = looks.get(name), looks.get(rival)
        if not isinstance(lead, dict):
            misses += 1
            if misses >= SIEGE_MISSES:
                trace['left'] = 'no answer from the helper'
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        for s in (lead, riv):
            for p in siege_problems(s):
                if p not in trace['faults']:
                    trace['faults'].append(p)
        if trace['faults']:
            break
        if not lead.get('running') or not lead.get('inside'):
            trace['left'] = 'the siege ended by itself'
            break
        trace['both'] = trace['both'] or bool(isinstance(riv, dict) and riv.get('inside'))
        team = lead.get('team') or {}
        trace['score'] = max(trace['score'], int(team.get('score') or 0))
        riv_on = bool(isinstance(riv, dict) and riv.get('onPoint'))
        if lead.get('onPoint') and not riv_on:
            trace['held'] += 1
        if lead.get('onPoint') and riv_on:
            trace['contest_looks'] += 1
            if lead.get('contested'):
                trace['contested'] = True
            if trace['contest_looks'] >= SIEGE_CONTEST_LOOKS and not trace['contested']:
                trace['faults'].append('both guilds stood on the obelisk for %d looks and the server never called it contested' %
                                       trace['contest_looks'])
                break
        if trace['contested'] and trace['score'] > 0 and trace['contest_looks'] >= SIEGE_CONTEST_LOOKS:
            trace['left'] = 'closed by the check (the point was contested)'
            break
        sent = {}
        for r in squad:
            s = looks.get(r['name'])
            if not isinstance(s, dict) or not s.get('inside'):
                continue
            g = s.get('guide') or {}
            # the second guild waits in its base until the first one scored: then it comes and the point must be contested
            waits = (not r['lead']) and not (trace['score'] >= SIEGE_HOLD_FIRST or elapsed > SIEGE_BUDGET * 0.55)
            if g.get('mode') == 'walk' and isinstance(g.get('goal'), dict) and not (waits and g.get('area') == 'obelisk'):
                plan = r['walker'].steps(s['pos'], g['goal'], SIEGE_STEPS, elapsed)
                if not r['walker'].blocked:   # the engine's path first (walls, the gate); the side step only when the way is blocked
                    got = await hcmd(io, r, 'siege path', 'siege')
                    steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
                    plan = steps[:SIEGE_STEPS] or plan
                sent[r['name']] = plan
                if r['lead'] and r['walker'].stuck(elapsed) >= SIEGE_STUCK:
                    trace['stuck'] = (s['pos']['x'], s['pos']['y'])
        if trace['stuck']:
            break
        for i in range(SIEGE_STEPS):
            moved = False
            for r in squad:
                plan = sent.get(r['name']) or []
                if i < len(plan):
                    await raid_walk(io, r, plan[i])
                    trace['steps'] += 1
                    moved = True
            if not moved:
                break
            await io.sleep(RAID_STEP)
            elapsed += RAID_STEP
        await io.sleep(RAID_LOOK)
        elapsed += RAID_LOOK
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    status, text = siege_verdict(trace)
    return Result(key, name, cls, status, text, trace.get('fallbacks'))


GB_BUDGET = 480.0       # seconds a guild boss run is played at most (the boss's own limit is 13 minutes)
GB_BOSS_WAIT = 45.0     # seconds from the summon to the boss
GB_ENTER_WAIT = 30.0    # seconds from the summon to standing in the arena
GB_FIGHT_MIN = 150.0    # seconds at the boss without taking any of its health: damage, targets or the boss
GB_STUCK = 30.0
GB_STEPS = 6
GB_MISSES = 6
GB_ACT_GAP = 1.3        # seconds between two requests of the stone (guildboss.lua rate limit: one a second)

def guildboss_refusal(a):
    """(status, text) when this bot must not play the guild boss, else None: from its `!tester guildboss` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester guildboss (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if not a.get('on'):
        return SKIP, 'the closed mode switch reads off'
    if a.get('inside'):
        return SKIP, 'the bot is inside a guild boss arena already'
    if not a.get('guild'):
        return SKIP, 'the bot is in no tester guild'
    if int(a.get('rank') or 0) < 2:
        return SKIP, 'not a leader or vice-leader of its guild'
    if int(a.get('level') or 0) < int(a.get('minLevel') or 0):
        return SKIP, 'level %s, the guild boss needs %s' % (a.get('level'), a.get('minLevel'))
    if a.get('killed'):
        return SKIP, 'the guild slew the guild boss this week already'
    if a.get('running'):
        return SKIP, 'the guild is fighting the guild boss already'
    return None


def guildboss_problems(a):
    """[text] for one `!tester guildboss` answer: whatever says a tester meets players' content"""
    out = []
    if not isinstance(a, dict):
        return out
    if a.get('guild') and a.get('side') not in (None, 'tester'):
        out.append('the tester\'s guild %s has side %s' % (a.get('guild'), a.get('side')))
    for g in a.get('board') or []:
        if not str(g).startswith('Tester '):
            out.append('the board a tester sees lists the guild %s (a guild of players)' % str(g)[:40])
    r = a.get('run')
    if isinstance(r, dict) and r.get('tester') is False:
        out.append('a tester is in a guild boss run of players')
    return out


def guildboss_verdict(t):
    """(status, text) from the trace of a played run: faults, boss_seen, hp (lowest health percent of the boss seen), won, stuck, died,
    fought (seconds at the boss without damage), secs, fuel, need, came, fallbacks, left"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = 'free hall, %s of %s embers from an Orb of Upheaval, summoned' % (t.get('fuel'), t.get('need'))
    if t.get('came') != 'foot':
        how += ' (the hall by the portal\'s own entry)'
    if t.get('fallbacks'):
        how += '; teleport in place of walking: ' + ', '.join(t['fallbacks'])
    if not t.get('boss_seen'):
        if t.get('died') or t.get('left') in ('the run ended', 'the arena closed'):
            return SKIP, 'the run ended before the boss came (%s)' % how
        return FAIL, 'the guild boss did not appear in %d s after the summon (%s)' % (int(GB_BOSS_WAIT), how)
    if t.get('won') or (t.get('hp') is not None and t['hp'] < 100):
        return PASS, 'Gorvath at %s%% health after %d s, %d step(s), left by %s (%s)' % (
            'down: 0' if t.get('won') else t.get('hp'), t.get('secs', 0), t.get('steps', 0), t.get('left', '?'), how)
    if t.get('fought', 0) >= GB_FIGHT_MIN:
        return FAIL, 'fought %d s at the guild boss and took none of its health (damage, targets or the boss)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s' % (t['stuck'][0], t['stuck'][1], GB_STUCK)
    if t.get('died'):
        return SKIP, 'the bot died before it hurt the boss (level %s against Gorvath)' % t.get('level', '?')
    return SKIP, 'the boss was not hurt in %d s' % t.get('secs', 0)


async def check_closed_guildboss(io, name, cls, level):
    """the leader of a tester guild buys its free hall (the guild window), walks into it by the portal, feeds the Summoning Stone one Orb of
    Upheaval, summons Gorvath and walks into the arena and fights him; the board it reads shows tester guilds only; the run is closed"""
    key = 'closed_guildboss'
    a = await io.helper('guildboss state', 'guildboss', ANSWER)
    no = guildboss_refusal(a)
    if no:
        return Result(key, name, cls, no[0], no[1])
    bad = guildboss_problems(a)
    if bad:
        return Result(key, name, cls, FAIL, '; '.join(bad[:3]))
    io.raid_mode([name], True)
    try:
        return await guildboss_play(io, name, cls, a)
    finally:
        await io.helper('guildboss close', 'guildboss', ANSWER)
        io.raid_mode([name], False)


def window_text(reply):
    d = (reply or {}).get('data') if isinstance(reply, dict) else None
    return str((d or {}).get('text') or '')[:90]


async def guildboss_play(io, name, cls, a):
    key = 'closed_guildboss'
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'boss_seen': False, 'hp': None, 'won': False, 'stuck': None, 'died': False, 'fought': 0.0, 'secs': 0,
             'left': '?', 'fuel': a.get('fuel'), 'need': a.get('need'), 'came': 'foot', 'fallbacks': fallbacks, 'level': a.get('level')}
    # 1. the hall: free for a tester guild, bought from the guild window like a player's
    if not a.get('hasHall'):
        reply = await io.request('guild', 'buyHall', {'from': 'bank'}, ['message'], ANSWER)
        if reply is None:
            return Result(key, name, cls, SKIP, 'no answer from the guild window (not installed)')
        await io.sleep(SETTLE)
        a = await io.helper('guildboss state', 'guildboss', ANSWER)
        if not (isinstance(a, dict) and a.get('hasHall')):
            return Result(key, name, cls, FAIL, 'the leader of a tester guild could not buy its free hall: %s' % (window_text(reply) or 'no text'))
    # 2. on foot from the temple to the Guild Hall Portal, and in (the portal's own entry is the counted fallback)
    if not a.get('inHall'):
        if not await io.go('town'):
            return Result(key, name, cls, SKIP, 'the helper did not bring the bot to the temple')
        await io.sleep(SETTLE)
        how, got = await walk_by_path(io, r, 'guildboss path', 'guildboss', near=1)
        if how == 'foot':
            here, dest = (got or {}).get('pos'), (got or {}).get('dest')
            for step in raid_plan(here, dest, 1):
                await raid_walk(io, r, step)
            await io.sleep(SIEGE_IN_WAIT)
        look = await io.helper('guildboss state', 'guildboss', ANSWER)
        if not (isinstance(look, dict) and look.get('inHall')):
            why = (got or {}).get('err') or 'the walk did not arrive'
            moved = await io.helper('guildboss hall', 'guildboss', HELPER_WAIT)
            if not isinstance(moved, dict) or moved.get('err') or not moved.get('inHall'):
                return Result(key, name, cls, SKIP, 'no way into the guild hall: %s; the portal\'s entry: %s' % (
                    str(why)[:50], str((moved or {}).get('err') or 'not in the hall')[:40]), fallbacks)
            fallbacks.append(fallback_note('guildboss hall', why))
            trace['came'] = 'helper'
    # 3. to the stone, the window, the stone's fuel
    how, _ = await walk_by_path(io, r, 'guildboss path', 'guildboss', near=1)
    await io.request('guildWar', 'open', {'tab': 'boss'}, ['state'], ANSWER)
    a = await io.helper('guildboss state', 'guildboss', ANSWER)
    if not isinstance(a, dict) or a.get('err'):
        return Result(key, name, cls, SKIP, 'no state in the hall: %s' % str((a or {}).get('err') or 'no answer')[:60], fallbacks)
    need = int(a.get('need') or 0)
    if int(a.get('fuel') or 0) < need:
        g = await io.helper('give orb chaos 1', 'give', HELPER_WAIT)
        if not isinstance(g, dict) or g.get('err'):
            return Result(key, name, cls, SKIP, 'the helper could not give an Orb of Upheaval: %s' % str((g or {}).get('err') or 'no answer')[:60], fallbacks)
        await io.sleep(GB_ACT_GAP)
        reply = await io.request('guildWar', 'bossItem', {'key': 'upheaval'}, ['message'], ANSWER)
        await io.sleep(GB_ACT_GAP)
        a = await io.helper('guildboss state', 'guildboss', ANSWER)
        if not isinstance(a, dict) or int(a.get('fuel') or 0) < need:
            return Result(key, name, cls, FAIL, 'fed the stone an Orb of Upheaval (5 embers) and it holds %s of %s: %s' % (
                (a or {}).get('fuel'), need, window_text(reply) or 'no text'), fallbacks)
    trace['fuel'], trace['need'] = a.get('fuel'), a.get('need')
    bad = guildboss_problems(a)
    if bad:
        return Result(key, name, cls, FAIL, '; '.join(bad[:3]), fallbacks)
    if not a.get('canSummon'):
        why = str(a.get('reason') or 'no reason')[:80]
        return Result(key, name, cls, FAIL if 'embers' in why else SKIP, 'the stone is full and the summon is not open: %s' % why, fallbacks)
    # 4. the summon and into the arena
    await io.sleep(GB_ACT_GAP)
    reply = await io.request('guildWar', 'bossSummon', {}, ['message'], ANSWER)
    waited, state = 0.0, None
    while waited <= GB_ENTER_WAIT and io.alive():
        state = await io.helper('guildboss state', 'guildboss', ANSWER)
        if isinstance(state, dict) and state.get('inside'):
            break
        await io.sleep(1.0)
        waited += 1.0
    if not (isinstance(state, dict) and state.get('inside')):
        text = window_text(reply)
        if 'kept for the players' in text or 'Closed test mode' in text:
            return Result(key, name, cls, SKIP, 'the summon was refused: %s' % text, fallbacks)
        return Result(key, name, cls, FAIL, 'the summon with a full stone put nobody in the arena in %d s: %s' % (int(GB_ENTER_WAIT), text or 'no text'),
                      fallbacks)
    r['inside'] = True
    return await guildboss_walk(io, name, cls, r, trace)


async def guildboss_walk(io, name, cls, r, trace):
    key = 'closed_guildboss'
    elapsed, misses, since_summon, fight_since, last_hp = 0.0, 0, 0.0, None, None
    while io.alive():
        s = await io.helper('guildboss state', 'guildboss', ANSWER)
        if not isinstance(s, dict):
            misses += 1
            if misses >= GB_MISSES:
                trace['left'] = 'no answer from the helper'
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        for p in guildboss_problems(s):
            if p not in trace['faults']:
                trace['faults'].append(p)
        if trace['faults']:
            break
        run = s.get('run') or {}
        if not s.get('inside') or run.get('state') not in (None, 'running'):
            trace['left'] = 'the run ended' if not run.get('state') or run.get('state') == 'failed' else 'the kill'
            trace['died'] = not trace['won'] and run.get('state') == 'failed' and not trace['boss_seen']
            break
        if run.get('boss') == 'alive':
            trace['boss_seen'] = True
            hp = run.get('bossHp')
            if hp is not None:
                trace['hp'] = hp if trace['hp'] is None else min(trace['hp'], hp)
        elif run.get('boss') == 'dead':
            trace['won'] = True
            trace['left'] = 'the kill'
            await io.loot()
            break
        if not trace['boss_seen'] and since_summon >= GB_BOSS_WAIT:
            break
        g = s.get('guide') or {}
        hp_now = run.get('bossHp')
        if hp_now != last_hp:
            last_hp, fight_since = hp_now, None
        if g.get('mode') == 'fight':
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        elif g.get('mode') != 'wait':
            fight_since = None
        if elapsed >= GB_BUDGET:
            trace['left'] = 'a close by the helper (the time of the check)'
            break
        plan = []
        if g.get('mode') == 'walk' and isinstance(g.get('goal'), dict):
            plan = r['walker'].steps(s['pos'], g['goal'], GB_STEPS, elapsed)
            if not r['walker'].blocked:   # the engine's path first; the side step only when the way is blocked
                got = await hcmd(io, r, 'guildboss path', 'guildboss')
                steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
                plan = steps[:GB_STEPS] or plan
            if r['walker'].stuck(elapsed) >= GB_STUCK:
                trace['stuck'] = (s['pos']['x'], s['pos']['y'])
                break
        for step in plan:
            await raid_walk(io, r, step)
            trace['steps'] += 1
            await io.sleep(RAID_STEP)
            elapsed += RAID_STEP
            since_summon += RAID_STEP
        await io.sleep(RAID_LOOK)
        elapsed += RAID_LOOK
        since_summon += RAID_LOOK
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    after = await io.helper('guildboss close', 'guildboss', ANSWER)
    again = await io.helper('guildboss state', 'guildboss', ANSWER)
    if isinstance(again, dict) and again.get('inside'):
        trace['faults'].append('the bot is still inside the guild boss arena after the close')
    status, text = guildboss_verdict(trace)
    return Result(key, name, cls, status, text, trace.get('fallbacks'))


# ------------------------------------------------------------------------------------------------ the rift, walked (O592)
# The bot walks from where it stands to the temple (a rift is opened in a protection zone), takes a key, uses it and plays the rift like a
# person: the guardian when it is up, else the nearest pack monster of its floor, by the engine's own path. The helper only gives the key
# (`!tester rift key`), reads the screen (`rift state`), gives the path (`rift path`) and closes the run; nothing teleports the bot inside.
RIFT_BUDGET = 420.0       # seconds a rift is played at most
RIFT_BUDGET_TWO = 660.0   # a rift of two floors (O651): the guardian is on the last floor, the way there goes through a hole
RIFT_STAIR_LOOKS = 6      # looks next to the hole (or ladder) with the floor unchanged: the stairs do not take the bot (O651)
RIFT_STEPS = 6
RIFT_OPEN_WAIT = 12.0     # seconds from the key to standing in the rift (the hotkey is sent again twice)
RIFT_FIGHT_MIN = 150.0    # seconds at a monster without a kill
RIFT_STUCK = 30.0
RIFT_MISSES = 6


# ------------------------------------------------------------------------------------------------ the Greater Rift, opened sealed and failed (O671)
GREATER_MIN_LEVEL = 1025      # rift_config.lua greater.key.minLevel: the level of the tier 15 key
GREATER_G = 2                 # the key the helper gives: Greater tier 2 = shown tier 17
GREATER_OUT_WAIT = 60.0       # seconds from the end of a run to the bot out of it with the next key in its backpack


def greater_rift_verdict(t):
    """(status, text) for the Greater Rift as a bot plays it (O671). t: g, opened (the run's own greater number), sealed (the run ended 'success'),
    secs, key_sealed (the shown tier of the key after the seal), key_failed (after the failed one), fault list. The seal climbs the key 1 to 3 tiers
    (the clock), a failure drops it one."""
    shown = 15 + int(t.get('g') or 0)
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    if not t.get('opened'):
        return SKIP, t.get('why') or 'the Greater Rift did not open'
    if t.get('opened') != t.get('g'):
        return FAIL, 'a Greater tier %s key opened a run of Greater %s' % (shown, t.get('opened'))
    if not t.get('sealed'):
        return SKIP, 'the run was not sealed in %d s (the bot struck every monster of it; a slot was busy or the guardian did not come)' % int(t.get('secs') or 0)
    k = t.get('key_sealed')
    if k is None:
        return SKIP, 'sealed in %s s; the key left behind was not read (the bag was full: it goes to the inbox)' % t.get('secs')
    if not shown < int(k) <= shown + 3:
        return FAIL, 'a sealed tier %s run left a key of tier %s (it must climb 1 to 3)' % (shown, k)
    text = 'tier %s sealed in %s s, the key climbed to %s' % (shown, t.get('secs'), k)
    kf = t.get('key_failed')
    if kf is None:
        return PASS, text + '; the failed run was not read'
    if int(kf) != int(k) - 1:
        return FAIL, text + '; a failed tier %s run left a key of tier %s (it must fall one)' % (k, kf)
    return PASS, text + ', a failed run at %s dropped it to %s' % (k, kf)


async def greater_open(io, trace, command):
    """the helper gives a key (`command`), the bot uses it, waits to stand inside; the run's Greater number or None, the key reply"""
    k = await io.helper(command, 'rift', HELPER_WAIT)
    if not isinstance(k, dict) or k.get('err'):
        trace['why'] = '%s: %s' % (command, str((k or {}).get('err') or 'no answer')[:80])
        return None, k
    if k.get('held') is False:
        trace['why'] = 'the bag is full: the key went to the inbox (by design)' if k.get('bagFull') else 'a key was given, the backpack holds none'
        return None, k
    opened, waited = None, 0.0
    while waited <= RIFT_OPEN_WAIT and io.alive():
        if waited in (0.0, 5.0, 9.0):
            await io.use_item(k.get('keyClientId'))
        await io.sleep(1.0)
        waited += 1.0
        opened = await io.helper('rift state', 'rift', ANSWER)
        if isinstance(opened, dict) and opened.get('inside'):
            break
    if not (isinstance(opened, dict) and opened.get('inside')):
        trace['why'] = 'the rift did not open in %d s (a slot is busy or being built, or the bot is in a fight)' % int(RIFT_OPEN_WAIT)
        return None, k
    return int(((opened.get('run') or {}).get('greater')) or 0), k


async def greater_wait_out(io, limit):
    """waits for the bot to stand outside every run; the last `rift state`"""
    s, waited = None, 0.0
    while waited < limit and io.alive():
        s = await io.helper('rift state', 'rift', ANSWER)
        if isinstance(s, dict) and not s.get('inside'):
            return s
        await io.sleep(3.0)
        waited += 3.0 + 0.2
    return s


async def check_closed_altar(io, name, cls, level):
    """F3: test-only kill and season fixture. The pickup, packet, choice and effect use the live game."""
    def result(status, text):
        return Result('closed_altar', name, cls, status, text)

    if level < 20:
        return result(SKIP, 'the altar requires level 20')
    io.raid_mode([name], True, keep_flee=True)
    try:
        if not await io.go('hunt'):
            return result(SKIP, not_at_hunt(io))
        before = await io.helper('altar light', 'altar', ANSWER)
        if not before:
            return result(FAIL, 'no altar fixture response')
        if before.get('err'):
            return result(SKIP if before['err'] in ('no pack', 'altar disabled', 'need a fresh tester') else FAIL, before['err'])
        offer = io.last_message('altar', 'offer') or {}
        choices = offer.get('c') or []
        if not before.get('pending') or len(choices) != 2 or choices[0].get('k') == choices[1].get('k'):
            return result(FAIL, 'no pending altar with two distinct offers')
        chosen = choices[0]
        chance, seconds = int(chosen.get('ch') or 0), 60 * int(chosen.get('m') or 0)
        if not chosen.get('k') or chosen.get('kind') != 'orbs' or min(chance, seconds) <= 0:
            return result(FAIL, 'the orb offer has no chance or duration')
        msg = await io.request('altar', 'pick', {'k': chosen['k']}, ['close'], ANSWER)
        after = await io.helper('altar state', 'altar', ANSWER) or {}
        if not msg or after.get('pending') is not False or after.get('key') != chosen['k'] or (after.get('count') or 0) < 2:
            return result(FAIL, 'the selected pack was not activated')
        if after.get('chance') != chance or not seconds - 15 <= (after.get('seconds') or 0) <= seconds:
            return result(FAIL, 'the reward does not match the offer')
        return result(PASS, 'TEST ONLY season and kill, two offers, %s: %d monsters, %d/10000 for %ds' %
                      (chosen['k'], after['count'], chance, seconds))
    finally:
        io.raid_mode([name], False)


RIFT_COMBAT = 'rift_combat'
RIFT_COMBAT_LEVELS = (100, 180)   # the level of gate F5, and the solo level the game recommends for tier 1 (rift_config.lua warn.levels)


COMBAT_STEPS = 2        # steps between two looks with a monster in view: a person sees the pack before walking into it
COMBAT_STEPS_FREE = 6   # steps between two looks with no monster in view
COMBAT_LOOK = 0.3       # seconds between the last step and the next look: a person looks while walking
COMBAT_BACK = 3         # steps back at a time
COMBAT_BACK_MAX = 12    # steps back without a kill, then it stands and fights
COMBAT_QUIET = 4.0      # seconds next to a monster that does not come (a wall between), then it walks round to it
COMBAT_HOLD = 20.0      # seconds it lets a pack come without a kill, then it walks on
COMBAT_LOW = 45         # percent of the pool (health, or the mana behind a mana shield)
COMBAT_REST = 70        # percent of the pool wanted before the next pack
COMBAT_REST_MAX = 20.0  # seconds of one rest


class CombatTrail:
    """The tiles walked since the last jump, loops cut out. The way back is the last tile but one."""

    def __init__(self):
        self.tiles, self.way, self.z = [], [], None

    def see(self, pos):
        p = (pos['x'], pos['y'])
        if not self.tiles or pos.get('z') != self.z:
            self.tiles, self.way, self.z = [p], [], pos.get('z')
            return
        for q in self.way[:self.way.index(p) + 1] if p in self.way else [p]:
            if q in self.tiles:
                del self.tiles[self.tiles.index(q) + 1:]
            elif FT.cheb(q, self.tiles[-1]) == 1:
                self.tiles.append(q)
            else:   # thrown, revived or a step lost
                self.tiles = [q]
        self.way = []

    def sent(self, steps):
        x, y = self.tiles[-1]
        self.way = []
        for dx, dy in steps:
            x, y = x + dx, y + dy
            self.way.append((x, y))

    def back(self, foes, n):
        """up to n steps back over free tiles"""
        taken, out = {(f['x'], f['y']) for f in foes}, []
        for a, b in zip(reversed(self.tiles), reversed(self.tiles[:-1])):
            if len(out) >= n or b in taken:
                break
            out.append((b[0] - a[0], b[1] - a[1]))
        return out


def combat_pool(io):
    """the lower of health and the mana behind a mana shield, in percent"""
    shield = getattr(io.bot, 'shield_mana_pct', None)
    known = [v for v in (getattr(io, 'health', None), shield() if shield else None) if v is not None]
    return min(known) if known else 100


def combat_move(cls, foes, pool, back):
    """'pack', 'low' or 'kite' (step back), 'hold' (let them come), 'rest' or None (walk on)"""
    on = [f for f in foes if f.get('onMe')]
    if back < COMBAT_BACK_MAX:
        if len(on) > FT.LURE_MAX:
            return 'pack'
        if on and pool < COMBAT_LOW:
            return 'low'
        if cls in FT.KITE_CLASSES and any(f['dist'] <= 1 for f in on):
            return 'kite'
    if on:
        return 'hold'
    return 'rest' if pool < COMBAT_REST else None


def combat_clock(trace, doing):
    """the real seconds since the last call go to what the bot was doing, for the result row"""
    now, spent = time.monotonic(), trace.setdefault('spent', {})
    if trace.get('doing'):
        spent[trace['doing']] = spent.get(trace['doing'], 0.0) + now - trace['clock']
    trace['doing'], trace['clock'] = doing, now


async def combat_tactics(io, cls, r, trace, s, now):
    """F5. One look of the fight: steps back, waits or rests like a person. False when the bot walks on."""
    m = r.setdefault('combat', dict(trail=CombatTrail(), back=0, kills=None, hold=None, rest=None))
    pos, kills = s.get('pos'), (s.get('run') or {}).get('killed')
    if not isinstance(pos, dict):
        return False
    m['trail'].see(pos)
    if kills != m['kills']:
        m.update(kills=kills, back=0, hold=None)
    got = await io.helper('foes', 'foes', ANSWER)
    foes = [f for f in (got or {}).get('foes') or () if isinstance(f, dict) and f.get('x') is not None and f.get('dist') is not None]
    boss = (s.get('run') or {}).get('bossPos')
    if isinstance(boss, dict):   # the guardian by its tile: the bot hits it before the pack round it
        for f in foes:
            if (f['x'], f['y']) == (boss.get('x'), boss.get('y')):
                trace['boss_name'] = f.get('name')
    trace['scene'] = dict(at=(pos['x'], pos['y'], pos.get('z')), kills=kills, near=len(foes), on=sum(1 for f in foes if f.get('onMe')))
    pool = trace['pool'] = combat_pool(io)
    move = combat_move(cls, foes, pool, m['back'])
    if move in ('pack', 'low', 'kite'):
        steps = m['trail'].back(foes, 1 if move == 'kite' else COMBAT_BACK)
        if steps:
            trace.setdefault('moves', {})
            trace['moves'][move] = trace['moves'].get(move, 0) + 1
            combat_clock(trace, 'back')
            m['back'] += len(steps)
            m['trail'].sent(steps)
            for step in steps:
                await raid_walk(io, r, step)
                trace['steps'] += 1
                await io.sleep(RAID_STEP)
            r['walker'] = RaidWalker()   # its own steps back are no blocked way
            return True
        move = 'hold'
    if move == 'hold':
        combat_clock(trace, 'hold')
        m['rest'] = None
        m['hold'] = now if m['hold'] is None else m['hold']
        return now - m['hold'] < COMBAT_HOLD
    m['hold'] = None
    if move == 'rest':
        combat_clock(trace, 'rest')
        m['rest'] = now if m['rest'] is None else m['rest']
        return now - m['rest'] < COMBAT_REST_MAX
    m['rest'] = None
    return False


def combat_death(io, trace):
    """where and by what the bot died, for the result row"""
    import tester_core as TC
    s = trace.get('scene') or {}
    return 'at %s with %s killed, %s on it of %s near, pool %d%%, %s' % (
        ','.join(str(v) for v in s.get('at') or ()) or '?', s.get('kills'), s.get('on'), s.get('near'), trace.get('pool', 100),
        TC.hit_summary(getattr(io.bot, 'hits', None), time.monotonic()))


async def combat_atlas(io):
    msg = await io.request('riftAtlas', 'open', {}, ['state'], ANSWER)
    return (msg or {}).get('data') or {}


async def check_rift_combat(io, name, cls, level):
    """F5. One key across all the server's revives."""
    def fail(why):
        return Result(RIFT_COMBAT, name, cls, FAIL, why)

    bot, still = io.bot, False
    trace = getattr(bot, 'rift_attempt', None)
    io.raid_mode([name], True)  # no emergency teleport
    try:
        if not trace:
            state = await io.helper('rift state', 'rift', ANSWER) or {}
            if (level not in RIFT_COMBAT_LEVELS or state.get('level') != level or state.get('inside') is not False
                    or not state.get('pz') or state.get('held') is not False):
                return fail('need level %s in town outside a rift with no key' % ' or '.join(map(str, RIFT_COMBAT_LEVELS)))
            before = await combat_atlas(io)
            if before.get('earned') != 0 or before.get('points') != 0:
                return fail('need a fresh Atlas with zero earned and free points')
            found, why = await found_look(io)
            weapon = hand_weapon((found or {}).get('hands'))
            armor = [w['id'] for w in (found or {}).get('worn') or [] if w.get('s') in GEAR_SLOTS]
            stock = (await io.helper('bag', 'bag', ANSWER) or {}).get('potions') or {}
            spells = [sp['name'] for sp in bot.rotation if sp.get('group') == 'attack']
            kit = 'weapon %s armor %s potions HP/MP %s/%s rotation %s' % (
                (weapon or {}).get('id'), armor, stock.get('health'), stock.get('mana'), ', '.join(spells))
            power = weapon_power_fn(io, cls)
            value = power(weapon) if weapon and power else None
            if not value or value <= 0:
                return fail('need positive weapon power for %s before using the key (power %s): %s' % (cls, value, kit))
            if (why or not equip_fitter(io, cls, level)(weapon) or not armor or not spells
                    or not all(0 < stock.get(k, 0) <= POTION_WANT for k in ('health', 'mana'))):
                return fail('incomplete loadout: ' + kit)
            trace = dict(faults=[], steps=0, kills=0, boss_seen=False, hp=None, fought=0, stuck=None, floor=False,
                         level=level, theme=None, kit=kit, started=time.monotonic(), moved=False, deaths=0)
            greater, key = await greater_open(io, trace, 'rift key 1')
            if greater != 0 or key.get('tier') != 1 or not key.get('held'):
                return fail(trace.get('why', 'expected a held tier-one key'))
            state = await io.helper('rift state', 'rift', ANSWER) or {}
            run = state.get('run') or {}
            if state.get('level') != level or not run.get('id') or run.get('state') != 'running' or not state.get('pos'):
                return fail('could not confirm level %d inside the new run' % level)
            proof = state.get('combat') or {}
            if not proof.get('limit'):
                return fail('need mode=checks world=campaign only=rift_combat and the matching tester helper')
            trace.update(run_id=run['id'], start=state['pos'], limit=proof['limit'], last=run, proof=proof)
            reason = combat_sample(trace, state)
            if reason:
                return fail(reason)
            bot.rift_attempt = trace
        r = {'name': name, 'lead': True, 'walker': RaidWalker()}
        if cls in FT.KITE_CLASSES:
            still = True
            await io.chase(False)   # the login turns the chase on: it walked the archer and the casters into the pack they step back from
        trace.setdefault('tally', dict(getattr(bot, 'tally', None) or {}))
        return await rift_walk_play(io, name, cls, r, trace, combat=True)
    finally:
        if io.alive():
            if still:
                await io.chase(True)
            bot.rift_attempt = None
            io.raid_mode([name], False)


def combat_sample(trace, state):
    run = state.get('run') or {}
    proof = state.get('combat') or {}
    if not state.get('inside'):
        if trace.get('reviving'):
            return 'death without return to the same run'
        return 'time expired' if trace.get('last', {}).get('left', 0) <= 5 else 'unexpected exit'
    if (run.get('id') != trace['run_id'] or run.get('tier') != 1 or run.get('players') != 1
            or run.get('greater') or proof.get('seal') or not trace['limit'] or proof.get('limit') != trace['limit']):
        return 'invalid solo tier-one run or test seal'
    trace['last'], trace['proof'] = run, proof
    if trace['steps'] and state.get('pos') and state['pos'] != trace['start'] and not trace.get('reviving'):
        trace['moved'] = True
    if trace.pop('reviving', False):
        trace['start'] = state.get('pos')
    if (not 0 < run.get('lives', 0) <= proof.get('livesMax', 0) or proof.get('deaths') != trace['deaths']
            or run['lives'] + trace['deaths'] != proof['livesMax']):
        return 'death or invalid lives'
    if run.get('state') == 'success':
        # R.onBossKilled checks the deadline. R.timeLeft is zero after every success.
        return 'success'
    if run.get('state') != 'running' or run.get('left', 0) <= 0:
        return 'time or failed run'
    return None


async def combat_result(io, name, cls, t, reason):
    run, proof = t.get('last', {}), t.get('proof', {})
    hits = proof.get('hits') or {}
    damage = [hits.get(k, 0) for k in ('packWeapon', 'packSpell', 'bossWeapon', 'bossSpell')]
    seconds = round(time.monotonic() - t['started'])
    status = FAIL
    if reason == 'success':
        atlas = await combat_atlas(io)
        earned = atlas.get('earned')
        if run.get('boss') != 'dead' or not 0 < run.get('bossAt', 0) <= run.get('killed', 0):
            reason = 'missing pack or guardian kills'
        elif not t['moved'] or not all(n > 0 for n in damage):
            reason = 'missing movement or direct combat evidence'
        elif type(earned) is not int or earned < 1 or atlas.get('points') != earned:
            reason = 'no Atlas credit (earned %s, free %s)' % (earned, atlas.get('points'))
        else:
            status, reason = PASS, 'sealed in combat, Atlas earned 0 to %d, free %d' % (earned, earned)
    if not reason:
        if getattr(io.bot, 'died', False):
            reason = 'death'
        elif t['stuck'] or t['floor'] or t['faults']:
            reason = 'path blocked'
        else:
            reason = 'time or interrupted'
    detail = ('%s, L%d T1 run %s, %ds/%ss, deaths %d/%s, steps %d stuck %s, kills %s/%s, boss HP %s%%, '
              'damage weapon/spell pack %s/%s boss %s/%s, longest fight %ds, %s') % (
        reason, t['level'], t['run_id'], seconds, t['limit'], t['deaths'], proof.get('livesMax'), t['steps'], t['stuck'] or t['faults'],
        run.get('killed'), run.get('bossAt'), t['hp'], *damage, t['fought'], t['kit'])
    if t.get('spent'):
        detail += ', seconds ' + ' '.join('%s %d' % (k, v) for k, v in sorted(t['spent'].items()))
    casts = {k: n - (t.get('tally') or {}).get(k, 0) for k, n in (getattr(io.bot, 'tally', None) or {}).items()
             if k.startswith(('cast:', 'beat:', 'potion:', 'target:'))}
    if any(casts.values()):
        detail += ', did ' + ' '.join('%s %d' % kv for kv in sorted(casts.items()) if kv[1])
    if t.get('boss_after') is not None:
        detail += ', guardian after %ds' % t['boss_after']
    if t.get('no_path'):
        detail += ', no path %d' % t['no_path']
    if t.get('moves'):
        detail += ', stepped back ' + ' '.join('%s %d' % kv for kv in sorted(t['moves'].items()))
    for i, scene in enumerate(t.get('scenes') or (), 1):
        detail += ', death %d %s' % (i, scene)
    if status == FAIL and t['fought'] >= RIFT_FIGHT_MIN:
        detail += ', possible low damage'
    return Result(RIFT_COMBAT, name, cls, status, detail)


async def check_closed_rift_atlas(io, name, cls, level):
    """Beta F5. A fresh level-100 character opens a tier-one rift and reads the real Atlas after a TEST ONLY seal."""
    def result(status, text):
        return Result('closed_rift_atlas', name, cls, status, text)

    async def atlas():
        msg = await io.request('riftAtlas', 'open', {}, ['state'], ANSWER)
        return (msg or {}).get('data') or {}

    if level != 100:
        return result(SKIP, 'the beta threshold check needs a fresh level 100 character')
    initial = await io.helper('rift state', 'rift', ANSWER)
    if not initial or initial.get('inside') or initial.get('level') != 100:
        return result(SKIP, 'need a level 100 tester outside a rift')
    io.raid_mode([name], True, keep_flee=True)
    opened = False
    try:
        if not initial.get('pz') and not await io.go('town'):
            return result(SKIP, 'could not reach the temple')
        before = await atlas()
        if not isinstance(before.get('earned'), int):
            return result(FAIL, 'Rift Atlas did not return earned points at level 100')
        if before['earned'] != 0:
            return result(SKIP, 'the tester already has Rift Atlas credit')
        trace = {}
        greater, key = await greater_open(io, trace, 'rift key 1')
        if greater is None:
            return result(SKIP, trace.get('why', 'could not open a tier-one rift'))
        opened = True
        probe = await io.helper('rift state', 'rift', ANSWER) or {}
        run = probe.get('run') or {}
        if greater or key.get('tier') != 1 or run.get('tier') != 1 or probe.get('level') != 100:
            return result(FAIL, 'expected level 100 inside a tier-one rift')
        seal = await io.helper('rift seal', 'rift', ANSWER) or {}
        if not seal.get('sealing'):
            return result(FAIL, 'rift seal refused: %s' % seal.get('err', 'no answer'))
        for _ in range(65):   # testerSeal works for at most three minutes
            await io.sleep(3.0)
            if not io.alive():
                return result(SKIP, 'interrupted during the test seal')
            state = await io.helper('rift state', 'rift', ANSWER) or {}
            if (state.get('run') or {}).get('state') == 'success':
                break
            if state.get('inside') is False:
                return result(FAIL, 'left the rift before confirming the seal')
        else:
            return result(FAIL, 'tier-one seal timed out')
        after = await atlas()
        if not isinstance(after.get('earned'), int) or after['earned'] < 1 or after.get('points') != after['earned']:
            return result(FAIL, 'sealed tier one but Atlas earned %s, free %s' % (after.get('earned'), after.get('points')))
        return result(PASS, 'level 100, tier 1 sealed (TEST ONLY), Atlas earned 0 to %d, free %d' % (after['earned'], after['points']))
    finally:
        if opened:
            await io.helper('rift close', 'rift', ANSWER)
        io.raid_mode([name], False)


async def check_greater_rift(io, name, cls, level):
    """a Greater Rift Key of tier 17 (TEST ONLY, `rift greater 2`) opened like any key, sealed (`rift seal`: every monster struck through the real death
    events), the key it leaves climbs; then that key opened and the run failed (`rift fail`): the key drops one tier (rift_config.lua `greater`, O668)"""
    key = 'greater_rift'
    a = await io.helper('rift state', 'rift', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester rift (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if int(a.get('level') or 0) < GREATER_MIN_LEVEL:
        return Result(key, name, cls, SKIP, 'level %s: a Greater Rift Key needs level %d' % (a.get('level'), GREATER_MIN_LEVEL))
    if a.get('inside'):
        await io.helper('rift close', 'rift', ANSWER)
        await io.sleep(1.5)
        a = await io.helper('rift state', 'rift', ANSWER) or a
        if a.get('inside'):
            return Result(key, name, cls, SKIP, 'the bot is inside a rift already')
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    trace = {'faults': [], 'g': GREATER_G, 'secs': 0}
    fallbacks = []
    await io.helper('bag wipe', 'bag', 8.0)   # room for the key (a full backpack sends it to the inbox: the bots' bags are full most of the time)
    io.raid_mode([name], True, keep_flee=True)
    try:
        if not a.get('pz'):
            how, got, note = await walk_to_place(io, r, 'temple')
            if how not in ('foot', 'helper'):
                return Result(key, name, cls, SKIP, how[:110])
            if note:
                fallbacks.append(note)
            await io.sleep(SETTLE)
            a = await io.helper('rift state', 'rift', ANSWER)
            if not (isinstance(a, dict) and a.get('pz')):
                return Result(key, name, cls, SKIP, 'the bot stands at the temple but not in a protection zone: a rift cannot be opened there', fallbacks)
        g, k = await greater_open(io, trace, 'rift greater %d' % GREATER_G)
        if g is None:
            return Result(key, name, cls, *greater_rift_verdict(trace), fallbacks)
        trace['opened'] = g
        if int(k.get('tier') or 0) != 15 + GREATER_G:
            trace['faults'].append('the helper gave a key of tier %s for Greater %d (tier %d expected)' % (k.get('tier'), GREATER_G, 15 + GREATER_G))
        sealing = await io.helper('rift seal', 'rift', ANSWER)
        if not isinstance(sealing, dict) or sealing.get('err'):
            return Result(key, name, cls, SKIP, 'rift seal: %s' % str((sealing or {}).get('err') or 'no answer')[:80], fallbacks)
        waited = 0.0
        while waited < RIFT_BUDGET and io.alive():
            await io.sleep(3.0)
            waited += 3.2
            s = await io.helper('rift state', 'rift', ANSWER)
            run = (s or {}).get('run') or {}
            if isinstance(s, dict) and (run.get('state') == 'success' or not s.get('inside')):
                trace['sealed'] = run.get('state') == 'success' or bool(s.get('held'))
                break
        trace['secs'] = int(waited)
        s = await greater_wait_out(io, GREATER_OUT_WAIT)   # the exit delay, then the temple with the next key
        trace['key_sealed'] = (s or {}).get('keyShown') if isinstance(s, dict) and not s.get('bagFull') else None
        if not trace.get('sealed'):
            return Result(key, name, cls, *greater_rift_verdict(trace), fallbacks)
        if trace['key_sealed']:
            await io.sleep(SETTLE)
            g2, _ = await greater_open(io, {}, 'rift state')   # the key the seal left is used as it lies in the bag
            if g2 is not None:
                await io.helper('rift fail', 'rift', ANSWER)
                await io.sleep(SETTLE)
                s2 = await greater_wait_out(io, GREATER_OUT_WAIT)
                trace['key_failed'] = (s2 or {}).get('keyShown') if isinstance(s2, dict) else None
        return Result(key, name, cls, *greater_rift_verdict(trace), fallbacks)
    finally:
        await io.helper('rift close', 'rift', ANSWER)   # the keys left in the backpack go
        io.raid_mode([name], False)
        await io.go('hunt')


def rift_walk_verdict(t):
    """(status, text) from the trace of a walked rift: faults, kills (kills made), boss_seen, hp (the guardian's lowest health percent), came
    ('foot' / 'helper'), steps, secs, fought, stuck, floor (a goal on another floor: the stairs are not walked), died, tier, theme, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = 'tier %s %s, %s the temple, %d step(s) in %d s' % (t.get('tier'), t.get('theme') or '?',
                                                           'walked to' if t.get('came') == 'foot' else 'the helper put the bot at', t.get('steps', 0), t.get('secs', 0))
    if t.get('floors', 1) > 1:
        how += ', %d floors, %d floor change(s) (%d down, %d up, %d ladder use(s))' % (t['floors'], t.get('stairs', 0), t.get('down', 0), t.get('up', 0), t.get('uses', 0))
    if t.get('fallbacks'):
        how += '; teleport in place of walking: ' + ', '.join(t['fallbacks'])
    if t.get('floors', 1) > 1 and t.get('links') and not t.get('stairs') and (t.get('kills', 0) > 0 or (t.get('hp') is not None and t['hp'] < 100)):
        return SKIP, 'killed %d in the first floor of a rift of %d floors and the stairs were not walked in %d s (%s)' % (t.get('kills', 0), t['floors'], t.get('secs', 0), how)
    if t.get('kills', 0) > 0 or (t.get('hp') is not None and t['hp'] < 100):
        what = '%d kill(s)' % t.get('kills', 0)
        if t.get('boss_seen'):
            what += ', the guardian at %s%%' % t.get('hp')
        return PASS, '%s (%s)' % (what, how)
    if t.get('fought', 0) >= RIFT_FIGHT_MIN:
        return FAIL, 'fought %d s in the rift and killed none (damage, targets or the monsters)' % t['fought']
    if t.get('floor'):
        return SKIP, 'the next goal is on another floor of the rift and the layout names no stairs towards it (%s)' % how
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], RIFT_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot died before it killed a monster (level %s against the rift)' % t.get('level', '?')
    return SKIP, 'no monster was killed in %d s (%s)' % (t.get('secs', 0), how)


async def check_rift_walk(io, name, cls, level):
    """walks to the temple, takes a key, opens a rift, walks through it fighting by the engine's path, closes it"""
    key = 'rift_walk'
    a = await io.helper('rift state', 'rift', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester rift (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if a.get('inside'):
        # O656: the coverage layer (`!tester enter rift`) leaves a bot inside a rift of its own; a person walks out of one he does not play:
        # the bot closes its own run (the helper ends only the asker's run) and looks again
        await io.helper('rift close', 'rift', ANSWER)
        await io.sleep(1.5)
        a = await io.helper('rift state', 'rift', ANSWER) or a
        if a.get('inside'):
            return Result(key, name, cls, SKIP, 'the bot is inside a rift already')
    if not a.get('tier'):
        return Result(key, name, cls, SKIP, 'level %s opens no rift' % a.get('level'))
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'kills': 0, 'boss_seen': False, 'hp': None, 'fought': 0.0, 'stuck': None, 'floor': False, 'died': False,
             'secs': 0, 'came': 'foot', 'tier': a.get('tier'), 'theme': None, 'fallbacks': fallbacks, 'level': a.get('level')}
    io.raid_mode([name], True, keep_flee=True)   # no walk back to the hunt, but the bot may still flee like a person
    try:
        if not a.get('pz'):
            how, got, note = await walk_to_place(io, r, 'temple')
            if how not in ('foot', 'helper'):
                return Result(key, name, cls, SKIP, how[:110])
            if note:
                fallbacks.append(note)
                trace['came'] = 'helper'
            await io.sleep(SETTLE)
            a = await io.helper('rift state', 'rift', ANSWER)
            if not (isinstance(a, dict) and a.get('pz')):
                return Result(key, name, cls, SKIP, 'the bot stands at the temple but not in a protection zone: a rift cannot be opened there', fallbacks)
        k = await io.helper(rift_key_command(a.get('level')), 'rift', HELPER_WAIT)   # O661: the tier the level warning allows, as a person picks it
        if not isinstance(k, dict):
            return Result(key, name, cls, SKIP, 'no answer to !tester rift key', fallbacks)
        if k.get('err'):
            return Result(key, name, cls, SKIP, 'rift key: %s' % str(k['err'])[:80], fallbacks)
        if k.get('held') is False:
            if k.get('bagFull'):
                return Result(key, name, cls, SKIP, 'the bag is full: the key went to the inbox (by design)', fallbacks)
            return Result(key, name, cls, FAIL, 'a rift key of tier %s was given, the backpack holds none' % k.get('tier'), fallbacks)
        trace['tier'] = k.get('tier') or trace['tier']
        # the key is used like a hotkey; sent again when nothing happens (the first use may meet an exhaust or a slot being built)
        opened, waited = None, 0.0
        while waited <= RIFT_OPEN_WAIT and io.alive():
            if waited in (0.0, 5.0, 9.0):
                await io.use_item(k.get('keyClientId'))
            await io.sleep(1.0)
            waited += 1.0
            opened = await io.helper('rift state', 'rift', ANSWER)
            if isinstance(opened, dict) and opened.get('inside'):
                break
        if not (isinstance(opened, dict) and opened.get('inside')):
            return Result(key, name, cls, SKIP, 'the rift did not open in %d s (a slot is busy or being built, or the bot is in a fight)' % int(RIFT_OPEN_WAIT),
                          fallbacks)
        return await rift_walk_play(io, name, cls, r, trace)
    finally:
        await io.helper('rift close', 'rift', ANSWER)   # the run closes, a refunded key is taken out of the backpack again
        io.raid_mode([name], False)
        await io.go('hunt')


async def rift_walk_play(io, name, cls, r, trace, combat=False):
    reason = None
    key = 'rift_walk'
    elapsed, misses, fight_since, last_kills, looted = 0.0, 0, None, None, 0.0
    first_kills = None
    budget = trace['limit'] + 5 if combat else RIFT_BUDGET
    walk_time = 0.0  # the rift clock keeps running during fights, the blocked-step clock does not
    home = home_rule('rift_walk', name, cls, trace.get('level'))   # O659: the way home of a second retreat
    keep_trace(io, trace)   # O809
    while io.alive() and elapsed < budget:
        s = await io.helper('rift state', 'rift', ANSWER)
        if not isinstance(s, dict):
            misses += 1
            if misses >= RIFT_MISSES:
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        run = s.get('run') or {}
        if combat:
            reason = combat_sample(trace, s)
            if reason:
                break
        if not s.get('inside') or run.get('state') not in (None, 'running'):
            trace['died'] = not trace['kills'] and elapsed < budget and not trace['boss_seen']
            break
        trace['theme'] = run.get('theme') or trace['theme']
        trace['floors'] = int(run.get('floors') or 1)
        if not combat and trace['floors'] > 1:
            budget = RIFT_BUDGET_TWO
        trace['links'] = int(run.get('links') or 0)
        z = (s.get('pos') or {}).get('z')
        if trace.get('z') is not None and z is not None and z != trace['z']:   # the hole took the bot down, the ladder up (O651)
            trace['stairs'] = trace.get('stairs', 0) + 1
            trace['down' if z > trace['z'] else 'up'] = trace.get('down' if z > trace['z'] else 'up', 0) + 1
            trace['at_stairs'] = 0
        trace['z'] = z
        killed = int(run.get('killed') or 0)
        first_kills = killed if first_kills is None else first_kills
        trace['kills'] = max(trace['kills'], killed - first_kills)
        if killed != last_kills:
            last_kills, fight_since = killed, None
            if not combat and elapsed - looted >= 3.0:   # the corpses of the pack: the bot takes the loot as it does anywhere
                await io.loot()
                looted = elapsed
        if run.get('boss') == 'alive':
            trace['boss_seen'] = True
            hp = run.get('bossHp')
            if hp is not None:
                trace['hp'] = hp if trace['hp'] is None else min(trace['hp'], hp)
        g = s.get('guide') or {}
        spent = 0 if combat else await retreat_or_home(io, r, s, trace, g, home)   # O659: the retreat of the rift loop; a second one goes home
        if trace.get('gone'):
            break
        if spent:
            elapsed += spent
            continue
        if g.get('mode') == 'fight':
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        elif g.get('mode') != 'wait':
            fight_since = None
        if combat and trace['boss_seen']:
            trace.setdefault('boss_after', round(time.monotonic() - trace['started']))
        if combat and g.get('mode') != 'use' and await combat_tactics(io, cls, r, trace, s, elapsed):
            look = COMBAT_LOOK if trace.get('doing') == 'back' else RAID_LOOK
            await io.sleep(look)
            elapsed += look
            continue
        if not combat and trace['kills'] > 0 and trace['boss_seen'] and trace['hp'] is not None and trace['hp'] < 100:
            break   # a pack monster killed and the guardian hurt: the run has been walked through
        if g.get('area') == 'stairs' and isinstance(g.get('goal'), dict) and raid_near(s.get('pos'), g['goal'], 1):
            trace['at_stairs'] = trace.get('at_stairs', 0) + 1
            if trace['at_stairs'] >= RIFT_STAIR_LOOKS:
                trace['faults'].append('stood next to the %s %d looks and the floor did not change (the stairs do not take the bot)' % (
                    'hole' if g.get('via') == 'hole' else 'ladder', trace['at_stairs']))
                break
        elif g.get('area') != 'stairs':
            trace['at_stairs'] = 0
        if combat:
            if g.get('mode') == 'fight' and not (trace.get('scene') or {}).get('on') and elapsed - fight_since >= COMBAT_QUIET:
                g = dict(g, mode='walk')
            combat_clock(trace, str(g.get('mode') or 'wait'))
        plan = []
        if g.get('mode') == 'use' and isinstance(g.get('use'), dict):   # the ladder is used like a click on it, from the tile next to it
            u = g['use']
            await io.use_at((u['x'], u['y'], u['z']), u.get('clientId'), u.get('stack', 1))
            trace['uses'] = trace.get('uses', 0) + 1
        elif g.get('mode') == 'walk' and isinstance(g.get('goal'), dict):
            most = RIFT_STEPS
            if combat:
                most = COMBAT_STEPS if (trace.get('scene') or {}).get('near') else COMBAT_STEPS_FREE
            plan = r['walker'].steps(s['pos'], g['goal'], most, walk_time)
            if not r['walker'].blocked:   # the engine's path first (walls, doors); the side step only when the way is blocked
                got = await hcmd(io, r, 'rift path', 'rift')
                if combat and isinstance(got, dict) and got.get('err'):
                    trace['no_path'] = trace.get('no_path', 0) + 1
                if isinstance(got, dict) and str(got.get('err')) == 'another floor':
                    trace['floor'] = True
                    break
                steps = raid_path_steps((got or {}).get('path'), diagonal=combat) if isinstance(got, dict) and not got.get('err') else []
                plan = steps[:most] or plan
            if r['walker'].stuck(walk_time) >= RIFT_STUCK:
                trace['stuck'] = (s['pos']['x'], s['pos']['y'])
                break
        elif g.get('mode') == 'wait' and g.get('area') == 'pack' and not trace['kills']:
            trace['floor'] = True   # the monsters left are on another floor
            break
        look = COMBAT_LOOK if combat and plan else RAID_LOOK
        if plan:
            walk_time += len(plan) * RAID_STEP + look
            if combat:
                r['combat']['trail'].sent(plan)
        for step in plan:
            await raid_walk(io, r, step)
            trace['steps'] += 1
            pause = RAID_STEP * (3 if combat and step[0] and step[1] else 1)   # the engine takes three times as long for a diagonal
            await io.sleep(pause)
            elapsed += pause
        await io.sleep(look)
        elapsed += look
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    if combat:
        combat_clock(trace, None)
        if getattr(io.bot, 'died', False):
            trace.setdefault('scenes', []).append(combat_death(io, trace))
        return await combat_result(io, name, cls, trace, reason)
    status, text = rift_walk_verdict(trace)
    status, text = home_verdict(trace, status, text)   # O659
    return Result(key, name, cls, status, text, trace.get('fallbacks'))


# ------------------------------------------------------------------------------------------------ the Infinity Tower and the Ember Descent, played (O595)
# Solo content, so they are open checks (CHECKS: no closed mode needed): the bot goes to the temple on foot, opens the window's own door
# (`enter` of the tower, `start` of the descent, which pays with the free run of the day or an Ember Sigil the helper gives), and plays the
# run like a person: the nearest monster by the engine's path, its own rotation, loot, the boon choices (the first card), Continue in a room
# of rest, "Next floor now" between floors. The helper reads the screen (`!tester tower | descent state`), gives the path (`path`) and
# closes the bot's own run; nothing teleports the bot inside. A tester run is refused while the halls are the players' (the reserve) and
# is never mixed with a player; no record, board, season chest, title or broadcast is a tester's (server/README.md "Infinity Tower, Ember
# Descent and the trials for the bots (O595)").
TOWER_BUDGET = 540.0      # seconds a tower run is played at most
TOWER_FLOORS = 2          # floors cleared that make a pass (the gold of the second proves the pause and the skip)
DESCENT_BUDGET = 720.0    # seconds a descent is played at most
DESCENT_ROOMS = 2         # rooms cleared that make a pass (a boon choice answered after each)
SOLO_ENTER_WAIT = 14.0    # seconds from the window's request to standing inside (asked again once)
SOLO_STEPS = 6
SOLO_FIGHT_MIN = 150.0    # seconds in reach of a monster with nothing to show
SOLO_STUCK = 30.0
SOLO_MISSES = 6
SOLO_PICK_TRIES = 3       # answers to one boon choice before it counts as refused


def tower_problems(s, trace):
    """[text] for one inside-the-tower answer: a player in the run, a cleared floor whose gold did not reach the bank. Keeps the
    last floor and bank in the trace"""
    out = []
    run = s.get('run') or {}
    if run.get('players') is not None and run.get('testers') is not None and run['players'] != run['testers']:
        out.append('a player is in the tower run of the testers (%s of %s are testers)' % (run['testers'], run['players']))
    cleared, bank, gold = run.get('cleared'), s.get('bank'), s.get('floorGold')
    prev, was = trace.get('cleared_prev'), trace.get('bank_prev')
    if all(isinstance(v, int) for v in (cleared, bank, gold)) and prev is not None and was is not None and cleared > prev:
        want = gold * sum(range(prev + 1, cleared + 1))
        if bank - was < want:
            out.append('floor %d was cleared and the bank rose by %d, the floor gold is %d' % (cleared, bank - was, want))
    if isinstance(cleared, int):
        trace['cleared_prev'] = cleared
        trace['cleared'] = max(trace.get('cleared', 0), cleared)
    if isinstance(bank, int):
        trace['bank_prev'] = bank
    return out


def descent_problems(s, trace):
    out = []
    run = s.get('run') or {}
    if run.get('players') is not None and run.get('testers') is not None and run['players'] != run['testers']:
        out.append('a player is in the descent run of the testers (%s of %s are testers)' % (run['testers'], run['players']))
    if isinstance(run.get('depth'), int):
        trace['depth'] = max(trace.get('depth', 0), run['depth'])
    return out


def solo_text(t, what):
    return 'level %s, %s the temple, %d step(s) in %d s%s' % (
        t.get('level'), 'walked to' if t.get('came') == 'foot' else 'the helper put the bot at', t.get('steps', 0), t.get('secs', 0),
        ('; teleport in place of walking: ' + ', '.join(t['fallbacks'])) if t.get('fallbacks') else '')


def tower_walk_verdict(t):
    """(status, text) from the trace of a walked tower: faults, cleared (floors), skips, fought, stuck, died, came, steps, secs, level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = solo_text(t, 'tower')
    if t.get('cleared', 0) >= 1:
        return PASS, '%d floor(s) cleared%s (%s)' % (t['cleared'], ', the next floor called %d time(s)' % t['skips'] if t.get('skips') else '', how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in the tower and cleared no floor (damage, targets or the monsters)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot fell before a floor was cleared (level %s against floor 1)' % t.get('level', '?')
    return SKIP, 'no floor was cleared in %d s (%s)' % (t.get('secs', 0), how)


def descent_walk_verdict(t):
    """(status, text) from the trace of a walked descent: faults, depth (rooms cleared), picks, rests, fought, stuck, died, came, steps, secs"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = solo_text(t, 'descent')
    if t.get('depth', 0) >= 1:
        extra = []
        if t.get('picks'):
            extra.append('%d boon choice(s) answered' % t['picks'])
        if t.get('rests'):
            extra.append('%d room(s) of rest left' % t['rests'])
        return PASS, 'room %d cleared%s (%s)' % (t['depth'], (', ' + ', '.join(extra)) if extra else '', how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in the descent and cleared no room (damage, targets or the monsters)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot fell before a room was cleared (level %s against room 1)' % t.get('level', '?')
    return SKIP, 'no room was cleared in %d s (%s)' % (t.get('secs', 0), how)


def solo_refusal(a, system, what, level=0):
    """(status, text) when this bot must not play the check, else None: from its `!tester tower | descent` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester %s (old helper file)' % system
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    have, need = int(a.get('level') or level or 0), int(a.get('minLevel') or 0)
    if have < need:
        return SKIP, 'level %d: the %s needs level %d' % (have, what, need)
    if a.get('inside'):
        return SKIP, 'the bot is inside the %s already' % what
    if a.get('free') is not None and a.get('reserve') is not None and int(a['free']) - 1 < int(a['reserve']):
        return SKIP, 'the halls are kept for the players (%s free, %s reserved)' % (a['free'], a['reserve'])
    return None


async def solo_enter(io, r, trace, system, opname, action, data, reply_expect):
    """sends the window's own request, asked again once, until the helper says the bot is inside; -> the last look or None"""
    s, waited = None, 0.0
    while waited <= SOLO_ENTER_WAIT and io.alive():
        if waited in (0.0, 7.0):
            await io.request(opname, action, data, reply_expect, ANSWER)
        await io.sleep(1.0)
        waited += 1.0
        s = await io.helper('%s state' % system, system, ANSWER)
        if isinstance(s, dict) and s.get('inside'):
            return s
    return s


async def solo_play(io, r, trace, c):
    """the play loop of both checks: look every second; answer a boon choice or a room of rest (descent), call the next floor between
    floors (tower), else walk by the engine path to the nearest monster and fight within reach with the bot's own rotation.
    c: system, budget, done(trace), problems(s, trace), mark(s) (what changes while the bot makes progress), sample(s, trace) (optional, awaited before done)"""
    system = c['system']
    elapsed, misses, fight_since, mark, last_skip, tries = 0.0, 0, None, None, -99.0, {}
    keep_trace(io, trace)   # O809
    while io.alive() and elapsed < c['budget']:
        s = await io.helper('%s state' % system, system, ANSWER)
        if not isinstance(s, dict):
            misses += 1
            if misses >= SOLO_MISSES:
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        if not (c['inside'](s) if c.get('inside') else s.get('inside')):
            trace['died'] = not c['made'](trace) and elapsed < c['budget']
            break
        for p in c['problems'](s, trace):
            if p not in trace['faults']:
                trace['faults'].append(p)
        if c.get('sample'):
            await c['sample'](s, trace)
        if trace['faults'] or c['done'](trace) or (c.get('stop') and c['stop'](s, trace)):
            break
        g = s.get('guide') or {}
        if c.get('dodge'):
            await raid_chase(io, r, not mark_pending(s))   # O683: no chase to the monster while a mark is pending
        # O658: under 30 % health the bot heals and steps back before it goes on. Not in a boss fight with marks (O683): the step back went into a
        # mark and the wait for health stood still through the next one; the helper's loop heals at 75 / 55 % there (TesterBot.heal_at)
        spent = 0.0 if c.get('dodge') else await retreat_check(io, r, s, trace, g)
        if spent:
            elapsed += spent
            continue
        m = c['mark'](s)
        if m != mark:
            mark, fight_since = m, None
            if mark is not None:
                await io.loot()   # a corpse of the room: the bot takes the loot as it does anywhere
        mode = g.get('mode')
        if mode == 'fight':
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        elif mode != 'wait':
            fight_since = None
        if mode == 'dodge' and c.get('dodge') and isinstance(g.get('goal'), dict) and isinstance(s.get('pos'), dict):
            trace['dodged'] = trace.get('dodged', 0) + 1   # O681: a mark of the boss on the bot's tile: the steps to the safe tile at once, a quick look after
            elapsed += await dodge_walk(io, r, s['pos'], g['goal'], trace, elapsed, dodge_route(s, g['goal']))
            trace['secs'] = int(elapsed)
            continue
        if mode == 'pick':   # the descent's boon choice: the first card, as when the time runs out
            oid = g.get('offer')
            tries[oid] = tries.get(oid, 0) + 1
            if tries[oid] > SOLO_PICK_TRIES:
                trace['faults'].append('the boon choice %s stayed open after %d answers' % (oid, SOLO_PICK_TRIES))
                break
            await io.request('descent', 'pick', {'offer': oid, 'card': g.get('card') or 1, 'curse': False}, ['hud', 'closeOffer'], ANSWER)
            trace['picks'] = trace.get('picks', 0) + 1
        elif mode == 'ready':   # a room of rest: Continue
            await io.request('descent', 'ready', {}, ['hud'], ANSWER)
            trace['rests'] = trace.get('rests', 0) + 1
        elif mode == 'wait' and g.get('skip') and c.get('skip') and elapsed - last_skip >= 3.0 and trace.get('cleared', 0) >= 1:
            last_skip = elapsed   # "Next floor now": the pause between floors is skipped, as a person presses it
            await io.request('infinitytower', 'skip', {}, ['state'], ANSWER)
            trace['skips'] = trace.get('skips', 0) + 1
        plan = []
        if mode == 'hold':   # O683: a mark lies between the bot and its goal: it stays where it is (fighting) until the hit, as a person does
            trace['held'] = trace.get('held', 0) + 1
        if mode == 'walk' and isinstance(g.get('goal'), dict):
            plan = r['walker'].steps(s['pos'], g['goal'], SOLO_STEPS, elapsed)
            if not r['walker'].blocked:   # the engine's path first (walls, pillars); the side step only when the way is blocked
                got = await hcmd(io, r, '%s path' % system, system)
                steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
                if isinstance(got, dict) and got.get('err'):   # O973: what the path search said, for the verdict of a blocked walk
                    errs = trace.setdefault('path_errs', {})
                    k = str(got['err'])[:40]
                    errs[k] = errs.get(k, 0) + 1
                elif isinstance(got, dict) and (got.get('retarget') or got.get('leg')):
                    trace['detours'] = trace.get('detours', 0) + 1
                plan = steps[:SOLO_STEPS] or plan
            if r['walker'].stuck(elapsed) >= SOLO_STUCK:
                trace['stuck'] = (s['pos']['x'], s['pos']['y'])
                break
        for step in plan:
            await raid_walk(io, r, step)
            trace['steps'] += 1
            await io.sleep(RAID_STEP)
            elapsed += RAID_STEP
        look = c.get('look') or RAID_LOOK
        await io.sleep(look)
        elapsed += look
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)


async def solo_to_temple(io, r, trace, fallbacks, need_pz=False, system=None):
    """on foot to the temple (the helper's teleport is the counted fallback); -> None, or the reason the check cannot go on"""
    how, got, note = await walk_to_place(io, r, 'temple')
    if how not in ('foot', 'helper'):
        return how[:110]
    if note:
        fallbacks.append(note)
        trace['came'] = 'helper'
    await io.sleep(SETTLE)
    if need_pz:
        a = await io.helper('%s state' % system, system, ANSWER)
        if not (isinstance(a, dict) and a.get('pz')):
            return 'the bot stands at the temple but not in a protection zone: the descent cannot be entered there'
    return None


# ------------------------------------------------------------------------------------------------ the hideout, lived in (O595)
# The window's own requests, as a person uses Hero > Hideout: open, Enter (the room is built for the bot), place a decoration of the
# catalogue on a tile the room accepts, take it away again, Leave. The server's rules are the proof: a decoration the bot owns is accepted on
# some free tile, it is listed afterwards (`placed`, the count of the hideout), it goes when removed, and Leave brings the bot out. The side
# rule (a tester never visits a player's hideout, a player never a tester's) is in tests/hideout_test.lua: a bot knows no player to ask.
HIDEOUT_TRIES = 30        # tiles tried for the first decoration
HIDEOUT_WAIT = 6.0


def hideout_text(reply):
    d = (reply or {}).get('data') if isinstance(reply, dict) else None
    return str((d or {}).get('text') or '')[:90]


def hideout_candidates(layout, tries=HIDEOUT_TRIES):
    """tiles [(x, y)] of the room the check tries for a decoration: the floor of the inner room away from the reserved tiles (fixtures,
    the arrival), the middle first, then the rest in rows"""
    w, h = int((layout or {}).get('w') or 0), int((layout or {}).get('h') or 0)
    reserved = {(int(t[0]), int(t[1])) for t in (layout or {}).get('reserved') or [] if isinstance(t, (list, tuple)) and len(t) >= 2}
    arrival = (layout or {}).get('arrival')
    if isinstance(arrival, (list, tuple)) and len(arrival) >= 2:
        reserved.add((int(arrival[0]), int(arrival[1])))
    cells = [(x, y) for y in range(1, h) for x in range(1, w) if (x, y) not in reserved]
    cx, cy = w // 2, h // 2
    cells.sort(key=lambda c: (abs(c[0] - cx) + abs(c[1] - cy), c))
    return cells[:tries]


def hideout_pick(catalogue):
    """the first floor decoration the character owns and may place once more, or None"""
    for d in catalogue or []:
        if isinstance(d, dict) and d.get('owned') and d.get('layer') != 'wall' and (d.get('max') or 0) > (d.get('placed') or 0):
            return d
    return None


async def hideout_state(io, action):
    reply = await io.request('hideout', action, {}, ['state', 'result'], ANSWER)
    if isinstance(reply, dict) and reply.get('action') == 'state':
        return reply.get('data') or {}, reply
    return None, reply


async def check_hideout(io, name, cls, level):
    """opens the hideout window, enters the bot's own room, places a decoration on a tile the room accepts, removes it, leaves"""
    key = 'hideout'
    st, reply = await hideout_state(io, 'open')
    if st is None:
        text = hideout_text(reply)
        if reply is None:
            return Result(key, name, cls, SKIP, 'no answer from the hideout window (not installed)')
        return Result(key, name, cls, SKIP, text or 'the hideout window sent no state')
    if st.get('inside'):
        return Result(key, name, cls, SKIP, 'the bot is inside a hideout already')
    deco = hideout_pick(st.get('catalogue'))
    if deco is None:
        return Result(key, name, cls, SKIP, 'no decoration of the catalogue is owned and free to place')
    cells = hideout_candidates(st.get('layout'))
    if not cells:
        return Result(key, name, cls, SKIP, 'the layout of the room names no free tile')
    inside_room = False
    try:
        io.raid_mode([name], True, keep_flee=True)   # no walk back to the hunt while the bot is in its room
        entered, reply = await hideout_state(io, 'enter')
        await io.sleep(1.0)
        if entered is None or not (entered.get('inside') or {}).get('isOwner'):
            st2, _ = await hideout_state(io, 'get')
            if not isinstance(st2, dict) or not (st2.get('inside') or {}).get('isOwner'):
                return Result(key, name, cls, SKIP, 'the room did not open: %s' % (hideout_text(reply) or 'no text'))
        inside_room = True
        count0 = int(((entered or st).get('hideout') or {}).get('count') or 0)
        # O660: a hideout that was never entered has no decoration in the catalogue's count: the room is built (with its two Ashen Thrones) when the
        # bot enters. The pick is made again from the state of the room, as a person reads the window that is open in front of him.
        await io.sleep(HIDEOUT_LIST_GAP)   # the answer to Enter still carries the catalogue of before the room was built: read the room again
        inside_state, _ = await hideout_state(io, 'get')
        again_deco = hideout_pick((inside_state or {}).get('catalogue')) if isinstance(inside_state, dict) and inside_state.get('catalogue') else deco
        if again_deco is None:
            return Result(key, name, cls, SKIP, 'every decoration of the catalogue is placed to its limit in the new room')
        deco = again_deco
        await io.sleep(HIDEOUT_EDIT_GAP)
        placed, tile, last, lost = None, None, None, False
        refusals = []   # O660: the distinct words of the refusals, in order
        ids0 = {p.get('id') for p in ((inside_state or {}).get('placed') or []) if isinstance(p, dict)}
        for (x, y) in cells:
            last = await io.request('hideout', 'place', {'key': deco['key'], 'x': x, 'y': y, 'r': 0}, ['result'], ANSWER)
            if isinstance(last, dict) and (last.get('data') or {}).get('ok'):
                placed, tile = last, (x, y)
                break
            if last is None:   # O660: no answer at all: the live run saw the window place a decoration and the answer never come; the room says
                await io.sleep(HIDEOUT_LIST_GAP)
                now, _ = await hideout_state(io, 'get')
                new = [p for p in ((now or {}).get('placed') or []) if isinstance(p, dict) and p.get('key') == deco['key'] and p.get('id') not in ids0]
                if new:
                    placed, tile, lost = {'data': {'ok': True, 'text': 'the answer was lost'}}, (new[0].get('x'), new[0].get('y')), True
                    break
            if hideout_text(last) not in refusals:
                refusals.append(hideout_text(last))
            await io.sleep(HIDEOUT_EDIT_GAP)   # O660: the window answers one edit in 250 ms; the next try came at once and was dropped unanswered
        if placed is None:
            return Result(key, name, cls, FAIL, 'no tile of the room took %s in %d tries: %s (the catalogue said %s of %s placed)' % (
                deco.get('name') or deco['key'], len(cells), ' | '.join(r or 'no answer' for r in refusals[:4]) or 'no answer', deco.get('placed'), deco.get('max')))
        await io.sleep(HIDEOUT_LIST_GAP)   # O660: `get` answers once a second (cfg.requestMs.list)
        after, _ = await hideout_state(io, 'get')
        rows = [p for p in ((after or {}).get('placed') or []) if isinstance(p, dict) and p.get('key') == deco['key'] and (p.get('x'), p.get('y')) == tile]
        count1 = int((((after or {}).get('hideout')) or {}).get('count') or 0)
        if not rows or count1 != count0 + 1:
            return Result(key, name, cls, FAIL, '%s was placed at %s and the room lists %d such decoration(s), the count went %s to %s' % (
                deco['key'], tile, len(rows), count0, count1))
        gone = await io.request('hideout', 'remove', {'id': rows[0].get('id')}, ['result'], ANSWER)
        await io.sleep(HIDEOUT_LIST_GAP)
        again, _ = await hideout_state(io, 'get')
        count2 = int((((again or {}).get('hideout')) or {}).get('count') or 0)
        if not (isinstance(gone, dict) and (gone.get('data') or {}).get('ok')) or count2 != count0:
            return Result(key, name, cls, FAIL, 'the decoration was removed and the room counts %s, it counted %s before: %s' % (count2, count0, hideout_text(gone) or 'no text'))
        await io.request('hideout', 'leave', {}, ['state', 'result'], ANSWER)
        await io.sleep(HIDEOUT_LIST_GAP)
        outside, _ = await hideout_state(io, 'get')
        inside_room = bool(isinstance(outside, dict) and outside.get('inside'))
        if inside_room:
            return Result(key, name, cls, FAIL, 'Leave did not bring the bot out of its hideout')
        return Result(key, name, cls, PASS, '%s placed at %s, listed, removed; the room was entered and left%s' % (
            deco.get('name') or deco['key'], tile, ' (the answer to the place never came: the room listed it)' if lost else ''))
    finally:
        if inside_room:
            await io.request('hideout', 'leave', {}, ['state', 'result'], ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


TRIAL_BUDGET = 480.0      # seconds a trial is played at most (the first tier lasts 8 minutes)


def trial_problems(s, trace):
    """[text] for one inside-a-trial answer; keeps the kills and the guardian's lowest health in the trace"""
    run = s.get('run') or {}
    if isinstance(run.get('killed'), int):
        trace['killed'] = max(trace.get('killed', 0), run['killed'])
    if isinstance(run.get('bossHp'), int):
        trace['boss_seen'] = True
        trace['hp'] = run['bossHp'] if trace.get('hp') is None else min(trace['hp'], run['bossHp'])
    if run.get('lives') is not None:
        trace['lives'] = run['lives']
    return []


def trial_stop(s, trace):
    """a stage the bots cannot play (seals, marks): the check stops there"""
    if ((s.get('guide') or {}).get('area')) == 'puzzle':
        trace['puzzle'] = (s.get('run') or {}).get('stage')
        return True
    return False


def trial_left_text(t, where):
    """O840: why a bot was out of a trial before a kill: its lives ran out (0 left), or it left with lives in hand (a flight, a teleport)"""
    lives = t.get('lives')
    if isinstance(lives, int) and lives > 0:
        return 'the bot was out of %s with %d lives left (it left; no lethal hit took them)' % (where, lives)
    if lives == 0:
        return "the bot's lives ran out in %s" % where
    return 'the bot was out of %s (lives unknown)' % where


def trial_walk_verdict(t):
    """(status, text) from the trace of a walked trial: faults, killed (kills), boss_seen, hp (the guardian's lowest health percent), tier, family, puzzle,
    fought, stuck, died, came, steps, secs, level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = solo_text(t, 'trial')
    what = 'tier %s of %s' % (t.get('tier'), t.get('family') or '?')
    if t.get('killed', 0) >= 1:
        text = '%d kill(s)' % t['killed']
        if t.get('boss_seen'):
            text += ', the guardian at %s%%' % t.get('hp')
        return PASS, '%s: %s (%s)' % (what, text, how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in the trial and killed none (damage, targets or the monsters; %s)' % (t['fought'], what)
    if t.get('puzzle'):
        return SKIP, 'the %s stage is a puzzle the bots do not play (%s)' % (t['puzzle'], what)
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, '%s before a thrall died (level %s against %s)' % (trial_left_text(t, 'the trial'), t.get('level', '?'), what)
    return SKIP, 'no monster was killed in %d s (%s)' % (t.get('secs', 0), how)


async def check_trial_walk(io, name, cls, level):
    """walks to the temple, enters the vocation's trial from the tree window, fights its waves and the guardian by the engine's path, leaves"""
    key = 'trial_walk'
    a = await io.helper('trial state', 'trial', ANSWER)
    refused = solo_refusal(a, 'trial', 'trial', level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    if not a.get('family'):
        return Result(key, name, cls, SKIP, 'the vocation of the bot has no trial')
    if a.get('puzzle'):
        return Result(key, name, cls, SKIP, 'the trial of %s has a seals or marks stage: a puzzle the bots do not play' % (a.get('familyName') or a.get('family')))
    if a.get('problem'):
        return Result(key, name, cls, SKIP, str(a['problem'])[:90])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'killed': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks,
             'level': a.get('level'), 'tier': a.get('tier'), 'family': a.get('family'), 'boss_seen': False, 'hp': None}
    io.raid_mode([name], True, keep_flee=False)   # O840: no flight to the temple: the trial takes a life for a lethal hit; a flight at 20 % health ended the run with every life left (the Ranger at Vael in O834)
    try:
        why = await solo_to_temple(io, r, trace, fallbacks, need_pz=True, system='trial')
        if why:
            return Result(key, name, cls, SKIP, why.replace('the descent', 'the trial'), fallbacks)
        s = await solo_enter(io, r, trace, 'trial', 'passivetree', 'trialEnter', {'tier': a.get('tier')}, ['trialState', 'sendMessage'])
        if not (isinstance(s, dict) and s.get('inside')):
            return Result(key, name, cls, SKIP, 'the trial did not open in %d s (a fight, the cooldown or the chambers kept for the players)' % int(SOLO_ENTER_WAIT),
                          fallbacks)
        await solo_play(io, r, trace, {
            'system': 'trial', 'budget': TRIAL_BUDGET, 'problems': trial_problems, 'stop': trial_stop,
            'done': lambda t: t.get('killed', 0) >= 1 and t.get('boss_seen') and t.get('hp') is not None and t['hp'] < 100,
            'made': lambda t: t.get('killed', 0) > 0,
            'mark': lambda s: ((s.get('run') or {}).get('stageIdx'), (s.get('run') or {}).get('killed'), (s.get('run') or {}).get('monsters'))})
        await io.helper('trial close', 'trial', ANSWER)
        again = await io.helper('trial state', 'trial', ANSWER)
        if isinstance(again, dict) and again.get('inside'):
            trace['faults'].append('the bot is still inside the trial after the close')
        status, text = trial_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('trial close', 'trial', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


async def check_tower_walk(io, name, cls, level):
    """walks to the temple, opens the tower from its window, plays floors by the engine's path, calls the next floor, leaves"""
    key = 'tower_walk'
    a = await io.helper('tower state', 'tower', ANSWER)
    refused = solo_refusal(a, 'tower', 'Infinity Tower', level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    if a.get('canEnter') is False:
        return Result(key, name, cls, SKIP, 'the bot has to wait before it may try the tower again (the try cooldown)')
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'cleared': 0, 'skips': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot',
             'fallbacks': fallbacks, 'level': a.get('level')}
    io.raid_mode([name], True, keep_flee=True)   # no walk back to the hunt, but the bot may still flee like a person
    try:
        why = await solo_to_temple(io, r, trace, fallbacks)
        if why:
            return Result(key, name, cls, SKIP, why)
        s = await solo_enter(io, r, trace, 'tower', 'infinitytower', 'enter', {}, ['state'])
        if not (isinstance(s, dict) and s.get('inside')):
            return Result(key, name, cls, SKIP, 'the tower did not take the bot in %d s (a fight, a busy hall or the reserve)' % int(SOLO_ENTER_WAIT), fallbacks)
        await solo_play(io, r, trace, {
            'system': 'tower', 'budget': TOWER_BUDGET, 'skip': True, 'problems': tower_problems,
            'done': lambda t: t.get('cleared', 0) >= TOWER_FLOORS, 'made': lambda t: t.get('cleared', 0) > 0,
            'mark': lambda s: ((s.get('run') or {}).get('floor'), (s.get('run') or {}).get('remaining'))})
        after = await io.helper('tower close', 'tower', ANSWER)
        again = await io.helper('tower state', 'tower', ANSWER)
        if isinstance(again, dict) and again.get('inside'):
            trace['faults'].append('the bot is still inside the tower after the close')
        status, text = tower_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('tower close', 'tower', ANSWER)   # a bot that is still inside leaves (the Leave button, no countdown)
        io.raid_mode([name], False)
        await io.go('hunt')


async def check_descent_walk(io, name, cls, level):
    """walks to the temple, starts the descent from its window (the free run or a sigil), plays rooms by the engine's path, answers the
    boon choices, leaves rooms of rest, leaves"""
    key = 'descent_walk'
    a = await io.helper('descent state', 'descent', ANSWER)
    refused = solo_refusal(a, 'descent', 'Ember Descent', level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    if not a.get('pay'):   # the free run of the day is used: the helper gives a sigil, as a player who forged one has it
        g = await io.helper('descent sigil', 'descent', HELPER_WAIT)
        if not isinstance(g, dict) or g.get('err') or not g.get('given'):
            return Result(key, name, cls, SKIP, 'no free descent today and no sigil: %s' % str((g or {}).get('err') or 'no answer')[:60])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'depth': 0, 'picks': 0, 'rests': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot',
             'fallbacks': fallbacks, 'level': a.get('level')}
    io.raid_mode([name], True, keep_flee=True)
    try:
        why = await solo_to_temple(io, r, trace, fallbacks, need_pz=True, system='descent')
        if why:
            return Result(key, name, cls, SKIP, why, fallbacks)
        reply = None
        s, waited = None, 0.0
        while waited <= SOLO_ENTER_WAIT and io.alive():
            if waited in (0.0, 7.0):
                reply = await io.request('descent', 'start', {'weekly': False}, ['closeInfo', 'msg', 'hud'], ANSWER)
            await io.sleep(1.0)
            waited += 1.0
            s = await io.helper('descent state', 'descent', ANSWER)
            if isinstance(s, dict) and s.get('inside'):
                break
        if not (isinstance(s, dict) and s.get('inside')):
            text = window_text(reply)
            return Result(key, name, cls, SKIP, 'the descent did not start in %d s: %s' % (int(SOLO_ENTER_WAIT), text or 'no text'), fallbacks)
        await solo_play(io, r, trace, {
            'system': 'descent', 'budget': DESCENT_BUDGET, 'problems': descent_problems,
            'done': lambda t: t.get('depth', 0) >= DESCENT_ROOMS, 'made': lambda t: t.get('depth', 0) > 0,
            'mark': lambda s: ((s.get('run') or {}).get('room'), (s.get('run') or {}).get('monsters'), (s.get('run') or {}).get('state'))})
        await io.helper('descent close', 'descent', ANSWER)
        again = await io.helper('descent state', 'descent', ANSWER)
        if isinstance(again, dict) and again.get('inside'):
            trace['faults'].append('the bot is still inside the descent after the close')
        status, text = descent_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('descent close', 'descent', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# ------------------------------------------------------------------------------------------------ the Ascended and Omen arenas, played (O599)
# Boss arenas of the recipe of the guild boss: the bot walks to the temple (a protection zone), gets a sigil or an Omen Key from the TEST ONLY
# grant of the helper (`!tester ascended sigil`, `!tester omen key`: a tester only, logged; the shards and fragments are many Omen kills a
# check cannot repeat), uses it like a hotkey and fights the boss by the engine's path until it is hurt. The helper closes the run after. A
# tester takes an arena only while one stays free for the players and is never in a run with a player; no board row, broadcast or first-kill
# record is a tester's (server/README.md "Tester bots", step 8).
ASC_BUDGET = 420.0        # seconds a boss arena is played at most (the boss comes a few seconds after the arrival)
ASC_OPEN_WAIT = 12.0      # seconds from the use of the sigil / key to standing inside (the hotkey is sent again twice)
BOSS_STOP_HP = 100        # the boss health percent under which it is hurt


def boss_problems(s, trace):
    """[text] for one inside-an-arena answer: a player in the testers' run, a run not marked as the testers'. Keeps the boss's lowest
    health, the phase and the lives in the trace"""
    out = []
    run = s.get('run') or {}
    if run.get('players') is not None and run.get('testers') is not None and run['players'] != run['testers']:
        out.append('a player is in the arena run of the testers (%s of %s are testers)' % (run['testers'], run['players']))
    if 'tester' in run and not run['tester'] and run.get('omen') is None and trace.get('system') == 'ascended':
        out.append('the run of a tester is not marked as the testers\' (a board row or a broadcast would follow)')
    if run.get('boss') == 'alive' or isinstance(run.get('bossHp'), int):
        if isinstance(run.get('bossHp'), int):
            trace['boss_seen'] = True
            trace['hp'] = run['bossHp'] if trace.get('hp') is None else min(trace['hp'], run['bossHp'])
    if run.get('phase') is not None:
        trace['phase'] = max(trace.get('phase') or 0, run['phase'])
    if run.get('lives') is not None:
        trace['lives'] = run['lives']
    return out


def boss_walk_verdict(t, what):
    """(status, text) from the trace of a walked boss arena: faults, boss_seen, hp (the boss's lowest health percent), kind, phase, fought, stuck,
    died, came, steps, secs, level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = solo_text(t, what)
    if t.get('boss_seen') and t.get('hp') is not None and t['hp'] < BOSS_STOP_HP:
        return PASS, '%s hurt to %s%%%s (%s)' % (t.get('boss') or 'the boss', t['hp'], ', phase %s' % t['phase'] if t.get('phase') else '', how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s at the boss of the %s and took none of its health (damage, targets or the boss)' % (t['fought'], what)
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot fell before the boss was hurt (level %s against the %s)' % (t.get('level', '?'), what)
    if not t.get('boss_seen'):
        return SKIP, 'the boss did not come in %d s (%s)' % (t.get('secs', 0), how)
    return SKIP, 'the boss was not hurt in %d s (%s)' % (t.get('secs', 0), how)


def ascended_walk_verdict(t):
    return boss_walk_verdict(t, 'Ascended arena')


def omen_walk_verdict(t):
    return boss_walk_verdict(t, 'omen arena')


def ascended_refusal(a, level=0):
    """(status, text) when this bot must not play the check, else None: from its `!tester ascended` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester ascended (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if a.get('enabled') is False:
        return SKIP, 'the Ascended arenas are closed'
    levels = [int(k.get('minLevel') or 0) for k in a.get('kinds') or []]
    have = int(a.get('level') or level or 0)
    if not levels:
        return SKIP, 'the server lists no Ascended Omen'
    if have < min(levels):
        return SKIP, 'level %d: the Ascended arenas need level %d' % (have, min(levels))
    if a.get('inside'):
        return SKIP, 'the bot is inside an Ascended arena already'
    if a.get('free') is not None and a.get('reserve') is not None and int(a['free']) - 1 < int(a['reserve']):
        return SKIP, 'the arenas are kept for the players (%s free, %s reserved)' % (a['free'], a['reserve'])
    return None


async def boss_use_item(io, system, client_id):
    """uses the sigil / key like a hotkey, again after 5 and 9 s, until the helper says the bot is inside; -> the last look"""
    opened, waited = None, 0.0
    while waited <= ASC_OPEN_WAIT and io.alive():
        if waited in (0.0, 5.0, 9.0):
            await io.use_item(client_id)
        await io.sleep(1.0)
        waited += 1.0
        opened = await io.helper('%s state' % system, system, ANSWER)
        if isinstance(opened, dict) and opened.get('inside'):
            break
    return opened


def boss_play_config(system, trace):
    trace['system'] = system
    return {'system': system, 'budget': ASC_BUDGET, 'problems': boss_problems,
            'done': lambda t: t.get('boss_seen') and t.get('hp') is not None and t['hp'] < BOSS_STOP_HP,
            'made': lambda t: bool(t.get('boss_seen')),
            'mark': lambda s: ((s.get('run') or {}).get('bossHp'), (s.get('run') or {}).get('phase'), (s.get('run') or {}).get('adds'))}


async def check_ascended_walk(io, name, cls, level):
    """walks to the temple, takes the helper's sigil, uses it, walks to the Ascended boss and fights it until it is hurt, closes the run"""
    key = 'ascended_walk'
    a = await io.helper('ascended state', 'ascended', ANSWER)
    refused = ascended_refusal(a, level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks,
             'level': a.get('level'), 'boss_seen': False, 'hp': None}
    io.raid_mode([name], True, keep_flee=True)
    try:
        why = await solo_to_temple(io, r, trace, fallbacks, need_pz=True, system='ascended')
        if why:
            return Result(key, name, cls, SKIP, why.replace('the descent', 'an Ascended arena'), fallbacks)
        g = await io.helper('ascended sigil', 'ascended', HELPER_WAIT)
        if not isinstance(g, dict):
            return Result(key, name, cls, SKIP, 'no answer to !tester ascended sigil', fallbacks)
        if g.get('err'):
            return Result(key, name, cls, SKIP, 'ascended sigil: %s' % str(g['err'])[:80], fallbacks)
        if not g.get('held'):
            if g.get('bagFull'):
                return Result(key, name, cls, SKIP, 'the bag is full: the sigil went to the inbox (by design)', fallbacks)
            return Result(key, name, cls, FAIL, 'a sigil of %s was given, the backpack holds none' % g.get('kind'), fallbacks)
        trace['boss'] = g.get('kind')
        s = await boss_use_item(io, 'ascended', g.get('sigilClientId'))
        if not (isinstance(s, dict) and s.get('inside')):
            return Result(key, name, cls, SKIP, 'the arena did not open in %d s (a slot is busy, or the bot is in a fight)' % int(ASC_OPEN_WAIT), fallbacks)
        trace['boss'] = ((s.get('run') or {}).get('kind') or trace['boss'])
        await solo_play(io, r, trace, boss_play_config('ascended', trace))
        await io.helper('ascended close', 'ascended', ANSWER)
        again = await io.helper('ascended state', 'ascended', ANSWER)
        if isinstance(again, dict) and again.get('inside'):
            trace['faults'].append('the bot is still inside the Ascended arena after the close')
        status, text = ascended_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('ascended close', 'ascended', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


async def check_omen_walk(io, name, cls, level):
    """walks to the temple, takes the helper's Omen Key, uses it, walks to the omen guardian and fights it until it is hurt, closes the run"""
    key = 'omen_walk'
    a = await io.helper('omen state', 'omen', ANSWER)
    refused = solo_refusal(a, 'omen', 'omen arena', level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks,
             'level': a.get('level'), 'boss_seen': False, 'hp': None}
    io.raid_mode([name], True, keep_flee=True)
    try:
        why = await solo_to_temple(io, r, trace, fallbacks, need_pz=True, system='omen')
        if why:
            return Result(key, name, cls, SKIP, why.replace('the descent', 'an omen arena'), fallbacks)
        k = await io.helper('omen key', 'omen', HELPER_WAIT)
        if not isinstance(k, dict):
            return Result(key, name, cls, SKIP, 'no answer to !tester omen key', fallbacks)
        if k.get('err'):
            return Result(key, name, cls, SKIP, 'omen key: %s' % str(k['err'])[:80], fallbacks)
        if not k.get('held'):
            if k.get('bagFull'):
                return Result(key, name, cls, SKIP, 'the bag is full: the key went to the inbox (by design)', fallbacks)
            return Result(key, name, cls, FAIL, 'an omen key (%s) was given, the backpack holds none' % k.get('kind'), fallbacks)
        trace['boss'] = k.get('kind')
        s = await boss_use_item(io, 'omen', k.get('keyClientId'))
        if not (isinstance(s, dict) and s.get('inside')):
            return Result(key, name, cls, SKIP, 'the omen arena did not open in %d s (a slot is busy, or the bot is in a fight)' % int(ASC_OPEN_WAIT), fallbacks)
        await solo_play(io, r, trace, boss_play_config('omen', trace))
        await io.helper('omen close', 'omen', ANSWER)
        again = await io.helper('omen state', 'omen', ANSWER)
        if isinstance(again, dict) and again.get('inside'):
            trace['faults'].append('the bot is still inside the omen arena after the close')
        status, text = omen_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('omen close', 'omen', ANSWER)   # the run closes, a refunded key is taken out of the backpack again
        io.raid_mode([name], False)
        await io.go('hunt')


# ------------------------------------------------------------------------------------------------ the pinnacle bosses, fought (O678)
# The four Ascended bosses (O667) opened at the Keeper of the Pinnacle: the bot gets a whole set of fragments from the TEST ONLY grant of the helper
# (`!tester pinnacle set [boss]`: the top content that drops them is hours of play), walks to the Keeper, says hi and pinnacle and presses Open on the
# boss, then fights it by the engine's path with its own rotation until the boss falls, the bot is carried out (a lethal hit is caught) or the clock
# of the fight (20 minutes) ends. Unlike the other boss checks the fight is played to the end: the trace is the measurement (seconds from the boss's
# arrival to its death, its health at each look, the falls).
PINNACLE_BUDGET = 1500.0    # seconds the fight is played at most (the clock of the fight is 1,200 s after the boss comes)
PINNACLE_OPEN_WAIT = 12.0   # seconds from Open to standing inside
PINNACLE_SERIES_EVERY = 15  # seconds between two points of the boss health series kept in the trace


def pinnacle_problems(s, trace):
    """[text] for one inside-the-arena answer: a player in the testers' run. Keeps the boss's health series, the falls and the clock in the trace"""
    out = []
    run = s.get('run') or {}
    if run.get('players') is not None and run.get('testers') is not None and run['players'] != run['testers']:
        out.append('a player is in the pinnacle fight of the testers (%s of %s are testers)' % (run['testers'], run['players']))
    if run.get('boss') == 'alive' and isinstance(run.get('bossHp'), int):
        trace['boss_seen'] = True
        trace['hp'] = run['bossHp'] if trace.get('hp') is None else min(trace['hp'], run['bossHp'])
        since = run.get('sinceBoss')
        if isinstance(since, int):
            trace['since'] = since
            series = trace.setdefault('series', [])
            if not series or since - series[-1][0] >= PINNACLE_SERIES_EVERY:
                series.append((since, run['bossHp'], run.get('bossHealth')))
        if run.get('bossMax'):
            trace['boss_max'] = run['bossMax']
    if run.get('boss') == 'dead' or run.get('state') == 'success':
        trace['killed'] = True
        if isinstance(run.get('sinceBoss'), int):
            trace['kill_secs'] = trace.get('kill_secs') or run['sinceBoss']
    if isinstance(run.get('falls'), int):
        trace['falls'] = run['falls']
    if run.get('size') is not None:
        trace['size'] = run['size']
    if run.get('kind') is not None:
        trace['boss'] = run['kind']
    if isinstance(s.get('tally'), dict):
        trace['tally'] = s['tally']   # O683: the telegraphs so far: fired, exposed (players a mark could hit), taken (standing on it at the hit)
    return out


def tally_text(t):
    """O683: 'marks taken 3 of 20 (15%)' from the trace's tally, '' without one; the model's `marksTaken` is 35%"""
    y = t.get('tally')
    if not isinstance(y, dict) or not y.get('exposed'):
        return ''
    text = 'marks taken %d of %d (%d%%)' % (y.get('taken', 0), y['exposed'], round(100.0 * y.get('taken', 0) / y['exposed']))
    by = y.get('by') or {}
    if by:
        text += ' [%s]' % ', '.join('%s %d/%d' % (k, v.get('taken', 0), v.get('exposed', 0)) for k, v in sorted(by.items()))
    return text


def pinnacle_walk_verdict(t):
    """(status, text) from the trace of a fought pinnacle boss: faults, killed, kill_secs (seconds from the boss's arrival to its death), hp (its lowest
    health percent), falls (players carried out), size, boss, series, fought, stuck, died, came, steps, secs, level, fallbacks. FAIL: a player in the run,
    a boss fought 150 s in reach with none of its health taken. PASS: the boss fell, or was hurt"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = solo_text(t, 'pinnacle')
    if t.get('dodged'):
        how += ', %d dodge(s)' % t['dodged']   # O681
    if t.get('held'):
        how += ', held %d look(s) at a mark' % t['held']   # O683
    if tally_text(t):
        how += ', ' + tally_text(t)   # O683
    if t.get('ally_heals') or t.get('spread') or t.get('healer_steps'):   # O684: what the party roles did
        how += ', roles: %d ally heal(s), %d healer step(s), %d spread step(s)' % (t.get('ally_heals', 0), t.get('healer_steps', 0), t.get('spread', 0))
    if t.get('buffs'):
        how += ', %d class buff cast(s)' % t['buffs']   # O693
    if t.get('gear'):
        how += '; ' + t['gear']   # O681: the gear the fight was played with
    if t.get('food'):
        how += '; food: ' + t['food']   # O693: the ration each bot ate before the window opened
    if t.get('killed'):
        return PASS, '%s down in %s s, %d fall(s), %d player(s), level %s, %s' % (
            t.get('boss') or 'the boss', t.get('kill_secs', '?'), int(t.get('falls') or 0), int(t.get('size') or 1), t.get('level'), how)
    if t.get('boss_seen') and t.get('hp') is not None and t['hp'] < BOSS_STOP_HP:
        return PASS, '%s hurt to %s%% in %s s, not down (%d fall(s), level %s, %s)' % (
            t.get('boss') or 'the boss', t['hp'], t.get('since', '?'), int(t.get('falls') or 0), t.get('level'), how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s at the pinnacle boss and took none of its health (damage, targets or the boss)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot fell before the boss was hurt (level %s)' % t.get('level', '?')
    if not t.get('boss_seen'):
        return SKIP, 'the boss did not come in %d s (%s)' % (t.get('secs', 0), how)
    return SKIP, 'the boss was not hurt in %d s (%s)' % (t.get('secs', 0), how)


def pinnacle_refusal(a, level=0):
    """(status, text) when this bot must not play the check, else None: from its `!tester pinnacle` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester pinnacle (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if a.get('enabled') is False:
        return SKIP, 'the pinnacle bosses are closed'
    have = int(a.get('level') or level or 0)
    levels = [int(b.get('minLevel') or 0) for b in a.get('bosses') or []]
    if not levels:
        return SKIP, 'the server lists no pinnacle boss'
    if have < min(levels):
        return SKIP, 'level %d: the pinnacle bosses need level %d' % (have, min(levels))
    if a.get('inside'):
        return SKIP, 'the bot is inside a pinnacle fight already'
    if a.get('free') is not None and a.get('reserve') is not None and int(a['free']) - 1 < int(a['reserve']):
        return SKIP, 'the arenas are kept for the players (%s free, %s reserved)' % (a['free'], a['reserve'])
    return None


def pinnacle_choice(listing, index):
    """the choice id of the Keeper's window for the boss at place `index` (1-4): the window's choices are the bosses in order (their ids are the places)"""
    rows = (listing or {}).get('choices') or []
    for cid, _ in rows:
        if int(cid) == int(index):
            return int(cid)
    return int(rows[index - 1][0]) if 0 < index <= len(rows) else None


async def pinnacle_gear(io, r, fallbacks):
    """O681: the TEST ONLY grant of the level's set gear (`!tester gear set`: helmet, armour, legs, weapon of the equipment sets that fit the class and
    level, a Rare piece of item level = the level each, worn at once). The model's median class wears the level's set gear (survival_model.py,
    install_gear_sets.py CURVES) and a bot's own drops and the Gambler's stock do not reach it at level 1900 to 2500. -> the text for the result;
    a grant is a named fallback of the result"""
    g = await hcmd(io, r, 'gear set %d' % PINNACLE_RARITY if PINNACLE_COMPLETE[0] else 'gear set', 'gear', HELPER_WAIT)   # O685: Divine pieces for the complete characters
    if not isinstance(g, dict):
        return 'no answer to !tester gear set (old helper file)'
    if g.get('err'):
        return 'gear set: %s' % str(g['err'])[:60]
    given = [str(s) for s in g.get('given') or []]
    if given:
        fallbacks.append(fallback_note('gear set', 'TEST ONLY: set gear (%s)' % ', '.join(given)))
    text = 'set gear: %s' % (', '.join(given) or 'none')
    pots = g.get('potions')
    if isinstance(pots, dict) and pots.get('health'):
        setter = getattr(io, 'set_potions', None)
        if setter is not None:
            setter(pots.get('health'), pots.get('mana'))   # the heal rule drinks the flask of the model's tier (everfull, 12 % of the pool and a roll)
        text += ', tier 4 potions'
    elif g.get('flaskWhy'):
        text += ', no tier 4 potions (%s)' % str(g['flaskWhy'])[:90]
    refused = ['%s %s' % (x.get('slot'), x.get('why')) for x in g.get('refused') or [] if isinstance(x, dict)]
    if refused:
        text += ' (refused: %s)' % '; '.join(refused[:3])
    return text


async def pinnacle_open(io, index):
    """at the Keeper (the bot stands next to him): hi, pinnacle, the window, Open on the boss at place `index`, then wait until the bot reads inside.
    -> None when it is inside, else (status, text) for the result"""
    await asc_greet(io, PINNACLE_NPC)
    listing, heard = await io.say_modal('pinnacle', (PINNACLE_MODAL,), 5.0, NPC_CHANNEL)
    await npc_talk_end(io)
    if listing is None:
        return SKIP, 'the Keeper opened no window (%s)' % (' | '.join(str(h)[:60] for h in heard[:3]) if heard else 'he said nothing')
    choice = pinnacle_choice(listing, index)
    if choice is None:
        return FAIL, "the Keeper's window has no choice for boss %d" % index
    opened = next((b for b, t in listing.get('buttons') or [] if 'open' in str(t).lower() or 'abrir' in str(t).lower()), listing.get('enter') or 1)
    _, lines = await io.modal_answer(PINNACLE_MODAL, opened, choice, 2.0)
    s, waited = None, 0.0
    while waited <= PINNACLE_OPEN_WAIT and io.alive():
        s = await io.helper('pinnacle state', 'pinnacle', ANSWER)
        if isinstance(s, dict) and s.get('inside'):
            break
        await io.sleep(1.0)
        waited += 1.0
    if not (isinstance(s, dict) and s.get('inside')):
        return SKIP, 'the fight did not open in %d s (the Keeper said: %s)' % (
            int(PINNACLE_OPEN_WAIT), ' | '.join(str(l)[:70] for l in lines[:3]) or 'nothing')
    return None


async def check_pinnacle_walk(io, name, cls, level):
    """walks to the Keeper of the Pinnacle with a whole set of fragments (TEST ONLY grant), opens the fight of the highest boss the level opens, fights it by the
    engine's path until it falls or the bot is carried out, leaves. The seconds to the kill and the health series are the model's measurement"""
    key = 'pinnacle_walk'
    a = await io.helper('pinnacle state', 'pinnacle', ANSWER)
    refused = pinnacle_refusal(a, level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks,
             'level': a.get('level'), 'boss_seen': False, 'hp': None}
    io.raid_mode([name], True)   # the pinnacle catches a lethal hit as the raid does (the player is carried out, no death): no flight to the temple at low health
    try:
        complete = ''
        if PINNACLE_COMPLETE[0]:   # O685: the complete character: ascended, the trials, the node picks, the Recommended build
            ASC_WANT.update(plan_ascensions([(name, cls)]))
            cls, complete = await complete_character(io, name, cls, level, fallbacks)
            if io.alive() and recommended_build(cls):
                held = {'notes': []}
                await gear_tree_recommended(io, held, recommended_build(cls))
                complete += ', ' + (held.get('tree') or 'passive tree: ' + '; '.join(held['notes'])[:80])
        if PINNACLE_COMPLETE[0] and io.alive():
            complete += ', ' + await pinnacle_loadout(io, name, cls, fallbacks)
        trace['gear'] = await pinnacle_gear(io, r, fallbacks)   # O681: the level's set gear (TEST ONLY), as the model's median class wears it
        if complete:
            trace['gear'] = '%s: %s; %s' % (cls, complete, trace['gear'])
        g = await io.helper('pinnacle set', 'pinnacle', HELPER_WAIT)
        if not isinstance(g, dict):
            return Result(key, name, cls, SKIP, 'no answer to !tester pinnacle set', fallbacks)
        if g.get('err'):
            return Result(key, name, cls, SKIP, 'pinnacle set: %s' % str(g['err'])[:80], fallbacks)
        trace['boss'] = g.get('kind')
        keys = [str(b.get('key')) for b in g.get('bosses') or []]
        if g.get('kind') not in keys:
            return Result(key, name, cls, SKIP, 'the helper named a boss the window does not list (%s)' % g.get('kind'), fallbacks)
        index = keys.index(g['kind']) + 1
        why = await solo_to_temple(io, r, trace, fallbacks, need_pz=True, system='pinnacle')
        if why:
            return Result(key, name, cls, SKIP, why.replace('the descent', 'the Keeper'), fallbacks)
        why, more = await chore_walk(io, name, PINNACLE_NPC, 1)
        if why:
            return Result(key, name, cls, SKIP, why, fallbacks)
        fallbacks.extend(more)
        opened = await pinnacle_open(io, index)
        if opened is not None:
            return Result(key, name, cls, opened[0], opened[1], fallbacks)
        if hasattr(io, 'heal_earlier'):
            io.heal_earlier([name], True, *PINNACLE_HEAL_AT)   # O681: a person heals earlier against a boss whose hit is a third of his health
        trace['shields'] = 1 if await pinnacle_shield(io) else 0   # O681: and casts the mana shield of his class before the boss comes
        await solo_play(io, r, trace, {
            'system': 'pinnacle', 'budget': PINNACLE_BUDGET, 'problems': pinnacle_problems, 'dodge': True, 'look': PINNACLE_LOOK,
            'done': lambda t: bool(t.get('killed')), 'made': lambda t: bool(t.get('boss_seen')),
            'mark': lambda s: ((s.get('run') or {}).get('boss'), (s.get('run') or {}).get('falls'))})
        await io.helper('pinnacle close', 'pinnacle', ANSWER)
        again = await io.helper('pinnacle state', 'pinnacle', ANSWER)
        if isinstance(again, dict) and again.get('inside'):
            trace['faults'].append('the bot is still inside the pinnacle fight after the close')
        status, text = pinnacle_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        if hasattr(io, 'heal_earlier'):
            io.heal_earlier([name], False)
        await io.helper('pinnacle close', 'pinnacle', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# ------------------------------------------------------------------------------------------------ complete characters for the pinnacle fights (O685)
# O684's party was Mystic, Ranger, Warrior (base classes that never ascended at level 1900), Juggernaut and Samurai: no vocation trial nodes, the tree spent
# by the Defense focus build then the damage build. The model's median character (pinnacle_model.py, survival_model.py, class_dps_model.py) is an ASCENDED
# class with its tree. So the bots of a pinnacle fight are complete characters: the class ascended through the Oracle (the real quest of check_ascension_walk;
# the Proof of Strength credit is its TEST ONLY step), the three tiers of the vocation's trial played on foot (TEST ONLY `!tester trial clear` only for the
# families whose trial is a puzzle the bots do not play: seals, marks), one node of each pair held (TRIAL_PICKS), the Recommended build of the class.
ASC_LINES = {'Mystic': ('Elementalist', 'Illusionist'), 'Warrior': ('Juggernaut', 'Berserker'), 'Ranger': ('Deadeye', 'Beastmaster'),
             'Thief': ('Ninja', 'Samurai'), 'Necromancer': ('Lich', 'Bone Lord'), 'Monk': ('Shadowfist', 'Iron Sage'),
             'Templar': ('Inquisitor', 'Sentinel')}   # docs/CLASSES.md: the two ascended classes of a base class
PINNACLE_PLAN = ('Illusionist', 'Juggernaut', 'Deadeye', 'Elementalist', 'Samurai')   # O685: the party: a healer, a tank, a single target, an area caster, an off-tank
ASC_WANT = {}   # bot name -> the class the Oracle's Choice takes (plan_ascensions); a bot with no entry takes the first open class
TRIAL_TRIES = 2         # runs of one tier before the rest is granted
TRIAL_FAIL_WAIT = 65.0  # seconds after a failed run (trials_config.lua enter.failCooldownSeconds is 60)

# The node of each pair a pinnacle bot holds (side 1 = the A node, 2 = the B node; trials_nodes.lua). The boss's untelegraphed hits are 40 to 82% of the
# maximum health (O684), the party lives by health, healing and defence, then by damage; the picks follow the role of the class:
TRIAL_PICKS = {
    # tank: less damage taken, more health, a survived lethal hit. Bulwark of Ages (-10% damage taken) / Steelblood (vitality) / Immortal Stand (last stand)
    'Juggernaut': (1, 2, 1),
    # single target: crit, an echo of a shot, the execute. Dead Center / Hair Trigger (18% echo of 60%; Marksman's Patience only counts above 90% boss health) /
    # Final Verdict (+40% under 30%; Ghost Quiver heals on kills, a boss fight has few)
    'Deadeye': (1, 2, 1),
    # area caster: damage only (its survival is the mana shield): Pyromania, Stormcaller (energy) and Cataclysm (+25% spells)
    'Elementalist': (1, 1, 1),
    # healer: Mender's Gift (+20% healing out), Warding Veil (-10% damage taken), Grand Illusion (survives a lethal hit: a dead healer heals nobody)
    'Illusionist': (1, 1, 2),
    # off-tank duelist: Way of the Counter (reflect), Parry Master (evade 12%), Heavenly Strike (+28% melee)
    'Samurai': (2, 2, 1),
}


def trial_pick_sides(cls):
    return TRIAL_PICKS.get(cls, (1, 1, 1))


# the first Recommended build of each class (passive_builds_config.lua roles; the id is `<class key>_<role id>`, the build the Auto build list offers first and
# the website's Starter Builds name first). tester_checks_test.py reads the config and holds this table to it.
RECOMMENDED_BUILDS = {
    'Warrior': 'warrior_slayer', 'Juggernaut': 'juggernaut_unbreakable', 'Berserker': 'berserker_rage_engine',
    'Ranger': 'ranger_sharpshooter', 'Deadeye': 'deadeye_marked_target', 'Beastmaster': 'beastmaster_pack_leader',
    'Mystic': 'mystic_arcanist', 'Elementalist': 'elementalist_overloaded', 'Illusionist': 'illusionist_support_weaver',
    'Thief': 'thief_venomblade', 'Ninja': 'ninja_twin_fangs', 'Samurai': 'samurai_duelist',
    'Necromancer': 'necromancer_grave_caller', 'Lich': 'lich_rot_curser', 'Bone Lord': 'bonelord_bone_army',
    'Monk': 'monk_iron_body', 'Shadowfist': 'shadowfist_hundred_fists', 'Iron Sage': 'ironsage_chi_healer',
    'Templar': 'templar_zealot', 'Inquisitor': 'inquisitor_judge', 'Sentinel': 'sentinel_bastion',
}
TREE_RESET_COST = 10 ** 9   # the price the bot accepts for "Reset and apply" (the window's own cost check: a reset that costs more than the preview showed is refused)


def recommended_build(cls):
    return RECOMMENDED_BUILDS.get(cls)


def plan_ascensions(bots, plan=PINNACLE_PLAN):
    """{bot name: the class of `plan` its Oracle's Choice takes} for the bots of base classes: [(name, class)] in order, a class of the plan that is a bot's
    own already is taken, and each base class takes the first class of the plan its line offers that no other bot has (two Mystics: the first becomes
    the plan's first Mystic class, the second the next one). A base class whose line offers none is not in the answer"""
    taken = {c: n for n, c in bots if c in plan}
    out = {}
    for name, cls in bots:
        if cls in plan:
            continue
        for c in plan:
            if c in ASC_LINES.get(cls, ()) and c not in taken:
                out[name] = c
                taken[c] = name
                break
    return out


def asc_choice_order(allowed, want):
    """the open classes of the Oracle's window with the wanted one first (the others keep their order)"""
    return sorted(allowed or [], key=lambda c: 0 if want and c.get('name') == want else 1)


async def trial_look(io):
    a = await io.helper('trial state', 'trial', ANSWER)
    return a if isinstance(a, dict) and not a.get('err') else None


async def trial_tier_run(io, name, a, fallbacks):
    """one run of the next tier of the bot's trial as check_trial_walk plays it (temple, the tree window's Enter, the waves and the guardian by the engine's path),
    but played to its end: the win, the loss or the clock, not the first hurt guardian. -> None, or the reason the run did not play"""
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    trace = {'faults': [], 'steps': 0, 'killed': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks,
             'level': a.get('level'), 'tier': a.get('tier'), 'family': a.get('family'), 'boss_seen': False, 'hp': None}
    io.raid_mode([name], True, keep_flee=False)   # O840: no flight to the temple: the trial takes a life for a lethal hit; a flight at 20 % health ended the run with every life left (the Ranger at Vael in O834)
    try:
        why = await solo_to_temple(io, r, trace, fallbacks, need_pz=True, system='trial')
        if why:
            return why.replace('the descent', 'the trial')
        s = await solo_enter(io, r, trace, 'trial', 'passivetree', 'trialEnter', {'tier': a.get('tier')}, ['trialState', 'sendMessage'])
        if not (isinstance(s, dict) and s.get('inside')):
            return 'the trial did not open in %d s (a fight, the cooldown or the chambers kept for the players)' % int(SOLO_ENTER_WAIT)
        await solo_play(io, r, trace, {
            'system': 'trial', 'budget': TRIAL_BUDGET, 'problems': trial_problems, 'stop': trial_stop, 'done': lambda t: False,
            'made': lambda t: t.get('killed', 0) > 0,
            'mark': lambda s: ((s.get('run') or {}).get('stageIdx'), (s.get('run') or {}).get('killed'), (s.get('run') or {}).get('monsters'))})
        await io.helper('trial close', 'trial', ANSWER)   # a bot still inside leaves (nothing after a win: the run is over)
        return None
    finally:
        io.raid_mode([name], True)


async def trial_complete(io, name, cls, fallbacks):
    """the three tiers of the trial of the bot's class: played on foot (each tier twice at most), a family whose trial is a puzzle (seals, marks) or a tier the bot
    could not clear granted with the TEST ONLY `!tester trial clear` (a counted fallback). -> the text for the report"""
    a = await trial_look(io)
    if a is None:
        return 'trials: no answer'
    if not a.get('family'):
        return 'trials: %s has no trial' % cls
    top = int(a.get('maxTier') or 3)
    start, played, tries, why = int(a.get('cleared') or 0), [], 0, None
    while io.alive() and int(a.get('cleared') or 0) < top:
        cleared = int(a.get('cleared') or 0)
        if a.get('puzzle') or tries >= TRIAL_TRIES * (top - start) or video_on():
            kinds = '/'.join(sorted(set(k for k in a.get('kinds') or [] if k in ('seals', 'marks')))) or 'seals or marks'
            reason = ('%s puzzle: the bots do not play it' % kinds if a.get('puzzle') else 'the boss video run plays no trial: a lost one costs the bot a death and levels'
                      if video_on() and tries < TRIAL_TRIES * (top - start) else '%d runs failed: %s' % (tries, str(why or 'no reason')[:40]))
            g = await io.helper('trial clear %d' % top, 'trial', HELPER_WAIT)
            ok = isinstance(g, dict) and not g.get('err')
            fallbacks.append('grant trial clear (TEST ONLY %s tiers %d-%d: %s%s)' % (cls, cleared + 1, top, reason, '' if ok else ', REFUSED: %s' % str((g or {}).get('err') or 'no answer')[:30]))
            b = await trial_look(io)
            if not ok or b is None or int(b.get('cleared') or 0) <= cleared:
                return 'trials: %d of %d cleared; the grant failed' % (cleared, top)
            a = b
            break
        why = await trial_tier_run(io, name, a, fallbacks)
        tries += 1
        b = await trial_look(io)
        if b is not None and int(b.get('cleared') or 0) > cleared:
            played.append(int(b['cleared']))
            a = b
            continue
        if b is not None:
            a = b
        why = why or 'the guardian was not broken'
        if io.alive():
            await io.sleep(TRIAL_FAIL_WAIT)
    got = int(a.get('cleared') or 0)
    text = 'trials %d/%d' % (got, top)
    if played:
        text += ' played tier(s) %s' % ','.join(str(t) for t in played)
    if got > start + len(played):
        text += ' TEST ONLY grant'
    return text


async def trial_pick(io, name, cls):
    """one node of each cleared pair, by TRIAL_PICKS (the first pick of a pair is free): the tree window's own request. A pair that holds the other node is kept
    (changing it costs 10 Conquest Tokens and gold, O871 phase 2). -> the text for the report"""
    a = await trial_look(io)
    if a is None or not a.get('family'):
        return 'node picks: no trial'
    sides = trial_pick_sides(cls)
    picks = list(a.get('picks') or [0, 0, 0])
    b = a
    for attempt in range(4):   # a bot that has just won leaves the room 6 s later, and no node is chosen inside a trial: it asks again after it is out
        for pair in range(1, min(3, int(b.get('cleared') or 0)) + 1):
            if picks[pair - 1] == 0:
                await io.request('passivetree', 'trialChoose', {'pair': pair, 'side': sides[pair - 1]}, ['trialState'], ANSWER)
                await io.sleep(0.6)   # the window answers a choice once in 400 ms
        b = await trial_look(io) or b
        picks = list(b.get('picks') or [0, 0, 0])
        if all(picks[i] != 0 for i in range(min(3, int(b.get('cleared') or 0)))) or not io.alive():
            break
        await io.sleep(6.0)
    held = list(b.get('picks') or [0, 0, 0])
    return 'nodes %s (wanted %s)' % ('/'.join(str(h) for h in held), '/'.join(str(x) for x in sides))


async def asc_complete(io, name, cls, level, fallbacks):
    """the Oracle's quest to the class ASC_WANT names (check_ascension_walk, twice at most: a trial that was lost has a cooldown); the helper's Proof of Strength credit
    is a named fallback. -> the text for the report; the class the bot is now is io.class_of(name) (the `info` answer carries its vocation)"""
    parts = []
    for attempt in range(2):
        a = await io.helper('ascend state', 'ascend', ANSWER)
        if not isinstance(a, dict) or a.get('err') or a.get('ascended') or not a.get('eligible'):
            break
        r = await check_ascension_walk(io, name, io.class_of(name) or cls, level)
        fallbacks.extend(r.fallbacks or [])
        if 'proof' in r.detail:
            fallbacks.append(fallback_note('grant ascend proof', 'TEST ONLY: the Proof of Strength credit, a rare monster does not come on demand'))
        parts.append('ascension %s: %s' % (r.status, r.detail[:90]))
        io.raid_mode([name], True)
        await io.helper('info', 'info', ANSWER)   # the class it is now
        a = await io.helper('ascend state', 'ascend', ANSWER)
        if not isinstance(a, dict) or a.get('ascended') or not io.alive():
            break
        wait = int((a or {}).get('wait') or 0)
        if attempt == 0 and wait > 0:
            await io.sleep(min(wait + 2.0, 200.0))
    return '; '.join(parts) or 'ascended already (%s)' % (io.class_of(name) or cls)


# What a well-built player of the level carries besides class, nodes and tree (owner, O685): the cards of the class's best set, the support runes on the
# spells it casts most, the best gear rarity a player can reach. The table is per class and says why. Cards: card_set_model.py's best set of the class
# (`python3 -I server/tools/card_set_model.py`: Juggernaut earth, Deadeye fire, Elementalist holy, Illusionist and Samurai death), three or more cards of
# the element on (cards_config.lua sets.need 3, 5 slots). Supports: Mythic runes (the highest of the five levels); two sockets a spell (the third opens
# with an Orb of Sockets: not spent). A single-target boss fight: Keen Edge (crit) and Echo (a second strike) on a damage spell, the brand of the set's element
# where the set has one (earth has no brand); the healer's heals get Quickening and Thrift (cooldown and mana). Masteries and the tree's keystones are the
# Recommended build's own (passive_builds_config.lua `masteries`, `targets`).
PINNACLE_RARITY = 10   # Divine (stored id 10): the best a craft or a drop gives (Legendary 5 is under it); a TEST ONLY grant, a counted fallback
PINNACLE_LOADOUT = {
    'Juggernaut': ('Earth', ('keenedge', 'echo'), 'rotation'),     # slams and one target; the Earth set is its best (+8.4%, no earth brand)
    'Deadeye': ('Fire', ('emberbrand', 'keenedge'), 'rotation'),   # the Fire set (+10.3%), an Emberbrand for the same element
    'Elementalist': ('Holy', ('dawnbrand', 'echo'), 'rotation'),   # the Holy set (+14.1%, the class's best), Dawnbrand
    'Illusionist': ('Holy', ('quickening', 'thrift'), 'heals'),    # the healer: O689 the Holy set (the best set per class by the owner's list; was Death), its heals cast sooner and cheaper
    'Samurai': ('Holy', ('keenedge', 'echo'), 'rotation'),         # O689 the Holy set (was Death, Gravebrand)
}
PINNACLE_LOADOUT_DEFAULT = ('Fire', ('keenedge', 'echo'), 'rotation')
# O689: the best card set of every class (the helper now picks a convert line by ChaosCardsConfig.lineClasses, so the Frostfall Rune line every class casts counts;
# O691 added Phantom Needles to Rime Bloom and Razor Rain to Frozen Crypt): Earth for the Warrior line and the Beastmaster, Holy for the Elementalist, Illusionist and the
# Thief line, Fire for the rest
PINNACLE_CARD_ELEMENT = {
    **{c: 'Earth' for c in ('Warrior', 'Juggernaut', 'Berserker', 'Beastmaster')},
    **{c: 'Fire' for c in ('Ranger', 'Deadeye', 'Mystic', 'Necromancer', 'Lich', 'Bone Lord', 'Monk', 'Shadowfist', 'Iron Sage', 'Templar', 'Inquisitor', 'Sentinel')},
    **{c: 'Holy' for c in ('Elementalist', 'Illusionist', 'Thief', 'Ninja', 'Samurai')},
}
PINNACLE_HEAL_WORDS = ('saen spek', 'reth vas spek', 'saen qhal')   # Mirror Mend, Lucid Reverie, Kindled Breath: PINNACLE_HEAL_SPELLS


def loadout_row(cls):
    row = PINNACLE_LOADOUT.get(cls, PINNACLE_LOADOUT_DEFAULT)
    el = PINNACLE_CARD_ELEMENT.get(cls)
    return (el,) + tuple(row[1:]) if el else row


async def pinnacle_loadout(io, name, cls, fallbacks):
    """cards of the class's best set (the Deck's own toggle) and Mythic support runes on its main spells (the supports window's own socket): both through the
    helper's TEST ONLY `!tester loadout`, named grants. -> the text for the report: what is on, real or fallback"""
    element, keys, which = loadout_row(cls)
    parts = []
    c = await io.helper('loadout cards %s' % element, 'loadout', HELPER_WAIT)
    if not isinstance(c, dict) or c.get('err'):
        parts.append('cards: %s' % str((c or {}).get('err') or 'no answer (old helper file)')[:60])
    else:
        on = [x for x in c.get('cards') or [] if isinstance(x, dict)]
        fallbacks.append('grant cards (TEST ONLY: %d %s cards of the class\'s best set, turned on by the Deck\'s own toggle)' % (len(on), element))
        parts.append('cards %s x%d%s (%s)' % (element, len(on), ' set' if c.get('set') else ' no set', ', '.join(str(x.get('spell')) for x in on)[:80]))
    words = list(PINNACLE_HEAL_WORDS) if which == 'heals' else list(io.rotation_words(3) if hasattr(io, 'rotation_words') else [])
    if words:
        sp = await io.helper('loadout support %s %s' % (','.join(keys), ';'.join(words)), 'loadout', HELPER_WAIT)
        if not isinstance(sp, dict) or sp.get('err'):
            parts.append('supports: %s' % str((sp or {}).get('err') or 'no answer (old helper file)')[:60])
        else:
            rows = [x for x in sp.get('supports') or [] if isinstance(x, dict) and x.get('put')]
            put = sum(len(x['put']) for x in rows)
            if put:
                fallbacks.append('grant support runes (TEST ONLY: %d Mythic runes, %s)' % (put, '/'.join(keys)))
            parts.append('supports %s on %s' % ('/'.join(keys), ', '.join('%s %s' % (x.get('name'), '+'.join(x['put'])) for x in rows)[:120] or 'none (all refused)'))
    return ', '.join(parts)


async def complete_character(io, name, cls, level, fallbacks):
    """O685: ascension, the three trials, the node picks of the class. Each step is idempotent (a character that has it does nothing). -> (the class now, the text)"""
    parts = [await asc_complete(io, name, cls, level, fallbacks)]
    now = io.class_of(name) or cls
    if io.alive():
        parts.append(await trial_complete(io, name, now, fallbacks))
        io.raid_mode([name], True)
    if io.alive():
        parts.append(await trial_pick(io, name, now))
    return now, ', '.join(parts)


# ------------------------------------------------------------------------------------------------ the pinnacle bosses, fought by a party of five (O681)
# O678 walked one bot in and the bot fell in 3 to 29 s: the gear of its old level, no party. The party check plays the fight the model plans
# (pinnacle_model.py: the median class kills a boss in 420 s alone and 300 s with five): five bots of different classes at the boss's level, each
# through the gear-up of the other fight checks (potions, the passive tree, a weapon of the band, the basic pieces from the Gambler) and then the
# level's set gear (`!tester gear set`, TEST ONLY), one party, the opener's whole set of fragments (`!tester pinnacle set`, TEST ONLY), the Keeper's
# Open with the four others next to the opener, then the fight played to its end: the boss falls (seconds from its arrival to its death are the
# measurement), every bot is carried out, or the clock of the fight ends. The lead's result is the party's; the others wait as members.
PINNACLE_PARTY = 5          # bots in the party (pinnacle_config.lua party.max)
PINNACLE_MEMBERS = {}       # member name -> leader name, while a party plays
PINNACLE_TURN = {'by': None}   # one fight of bots at a time (the arenas the testers may take are few: tester.reserve)
PINNACLE_GATHER_NEAR = 3    # tiles from the opener a member stops at (party.range is 8)
PINNACLE_MEMBER_WAIT = 2400.0   # seconds a member waits for its leader at most
# O689 (the second video run): the boss video run (`testers.py --video --prep-minutes N`, tools/ci/boss_video.sh) has no hunting, no free activities, a gather that is tried
# again and a prep that survives a death. The first run ended at the gather: a member waited 40 minutes (PINNACLE_MEMBER_WAIT), then it was released to the free
# activity loop, hunted at level 1900 and died; the leader found a dead member at the Keeper and its SKIP ended the check for good. The normal closed audit is unchanged.
PINNACLE_VIDEO = {'on': False, 'prep_s': 7200.0}
PINNACLE_TRIES = 8              # video: tries of the gather (walk to the Keeper, party, Open) inside prep_s
PINNACLE_RETRY_PAUSE = 20.0     # video: seconds in the temple between two tries
PINNACLE_ALIVE_WAIT = 600.0     # video: seconds a member may be dead or logging in again before a try is given up
PINNACLE_PREP_TRIES = 3         # video: runs of one bot's prep (a death in it ends the run; the prep is idempotent, the bot waits for its next login and goes on)
VIDEO_CUT_MAX = 12              # video: deaths of the leader inside the check before it is given up (CUT_MAX is 3)


def set_video(on, prep_minutes=0):
    """O689: the run of the boss video (testers.py --video): the retry, the wait for members, the prep that survives a death, no hunt. prep_minutes is the longest
    the whole preparation may take (tools/ci/boss_video.sh gives PREP / 60); 0 = 120"""
    PINNACLE_VIDEO['on'] = bool(on)
    PINNACLE_VIDEO['prep_s'] = float(prep_minutes) * 60.0 if prep_minutes and prep_minutes > 0 else 7200.0


def video_on():
    return bool(PINNACLE_VIDEO['on'])


def member_wait_limit():
    """seconds a member waits for its leader: the preparation, the fight and a quarter of an hour in the video run, PINNACLE_MEMBER_WAIT otherwise"""
    return PINNACLE_VIDEO['prep_s'] + PINNACLE_BUDGET + 900.0 if video_on() else PINNACLE_MEMBER_WAIT


def video_note(io, text):
    """one line of the activity log (`RETRY`) from a check: what the video run tries again and why. Nothing for an io with no `note`"""
    note = getattr(io, 'note', None)
    if note is not None:
        note(text)
PINNACLE_HEAL_AT = (90, 80, 40)   # O683: health percent under which the heal spell is cast / the potion drunk in a pinnacle fight (O681: 75 / 55: a burst of 25k came on 31k);
#                                  O684: and under which a bot casts no attack while its heal or its potion is ready (a person at 40% stops hitting and heals)
PINNACLE_HEALERS = frozenset(['Illusionist', 'Iron Sage'])   # O685: the classes that play the party's healer (O684 had the Mystic's Wellspring: the model's healers are the two healer classes)
# the heals of a healer class, in the order they are cast: (spell words, reach in tiles, health percent under which a member in reach makes it cast). Mirror Mend
# heals the most hurt party member within 7 sqm (2 s), Lucid Reverie the caster and every party member within 7 sqm for 5 pulses (20 s), Kindled Breath the most
# hurt party member within 5 sqm (8 s); data/spells/README.md. A class of PINNACLE_HEALERS with no row casts the bot's own heal spell (the Mystic's Wellspring)
PINNACLE_HEAL_SPELLS = {
    'Illusionist': (('saen spek', 7, 70), ('reth vas spek', 7, 85)),
    'Iron Sage': (('saen qhal', 5, 70),),
}
PINNACLE_ALLY_HEAL_AT = 70     # O684: health percent under which a member is the healer's patient (the lowest one first)
PINNACLE_HEAL_NEAR = 2         # O684: tiles from the patient the healer walks to (the heal reaches 3)
PINNACLE_HEAL_REACH = 3        # O684: tiles from the patient the healer casts from
PINNACLE_HEALER_KEEPS = 4      # O684: tiles from the boss the healer keeps while nobody needs it
PINNACLE_ROLE_EVERY = 3.0      # O684: seconds between two role steps of the healer (a step interrupts a cast-time spell: the first run lost most of its damage)
PINNACLE_SPREAD_EVERY = 8.0    # O684: seconds between two spread steps of a melee bot (three or more next to each other, never a dance)
PINNACLE_FIGHT_REACH = 5       # O684: the guide's fight reach (PN.probe: the bot fights from 5 tiles)
PINNACLE_BOSS_SIZE = 2         # O684: the footprint of a pinnacle boss (tiles up and left of its position are its body)
PINNACLE_MELEE = frozenset(['Warrior', 'Juggernaut', 'Berserker', 'Samurai', 'Ninja', 'Thief', 'Monk', 'Shadowfist', 'Iron Sage', 'Templar', 'Inquisitor',
                            'Sentinel'])   # O684: the classes that fight at the boss's feet: they do not stack on one tile
PINNACLE_STEPS = 3          # steps of one bot between two looks (O683: was 6 = 1.8 s without a look, most of a 2.5 s warning)
PINNACLE_SHIELD_WORDS = 'tor ael'   # Ward of the Mind, the mana shield of the Mystic, Ranger and Necromancer lines (manashield_config.lua): the survival model counts it
PINNACLE_SHIELD_EVERY = 100.0       # seconds between two casts of it (a cast on a bot that still holds the shield costs a few mana)


def pinnacle_target(a, level):
    """(the boss row of a `!tester pinnacle` answer, its place 1-4 in the window) for a character of `level`: the highest boss its level opens"""
    best, place = None, 0
    for i, b in enumerate((a or {}).get('bosses') or [], 1):
        if isinstance(b, dict) and int(b.get('minLevel') or 0) <= int(level or 0):
            best, place = b, i
    return best, place


def pinnacle_party_verdict(t):
    """(status, text) of a party fight: pinnacle_walk_verdict of the trace, with the party's own facts: the classes, who was carried out when"""
    fallbacks = t.get('fallbacks') or []
    status, text = pinnacle_walk_verdict(dict(t, fallbacks=[]))   # five bots name dozens of teleports and grants: the result lists them (`fallbacks`), the text counts them
    if fallbacks:
        text += '; %d teleport/grant fallback(s) named in the result' % len(fallbacks)
    out = t.get('out') or []
    if out:
        text += '; carried out: %s' % ', '.join('%s at %d s' % (n, s) for n, s in out[:5])
    if t.get('classes'):
        text += '; party: %s' % ', '.join(t['classes'])
    return status, text


def _cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _sign(v):
    return (v > 0) - (v < 0)


def _xy(p):
    return (p['x'], p['y']) if isinstance(p, dict) and isinstance(p.get('x'), int) and isinstance(p.get('y'), int) else None


def _in_body(t, boss, size=PINNACLE_BOSS_SIZE):
    return boss is not None and boss[0] - (size - 1) <= t[0] <= boss[0] and boss[1] - (size - 1) <= t[1] <= boss[1]


_NEIGHBOURS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


def spread_step(pos, mates, boss, reach=PINNACLE_FIGHT_REACH, crowd=1):
    """O684: (dx, dy) of a melee bot that stands next to another bot: the free neighbour tile with the fewest bots next to it (then the nearest to the boss),
    inside the fight reach and not under the boss; None when fewer than `crowd` bots are next to it or no neighbour is less crowded. One tile a bot: five bots on the same
    spot at the boss's feet blocked each other's steps (O684)"""
    here = sum(1 for m in mates if _cheb(pos, m) <= 1)
    if here < crowd:
        return None
    best = None
    for dx, dy in _NEIGHBOURS:
        t = (pos[0] + dx, pos[1] + dy)
        if t in mates or _in_body(t, boss):
            continue
        if boss is not None and _cheb(t, boss) > reach:
            continue
        near = sum(1 for m in mates if _cheb(t, m) <= 1)
        score = (near, _cheb(t, boss) if boss is not None else 0, dx, dy)
        if best is None or score < best[0]:
            best = (score, (dx, dy))
    return best[1] if best and best[0][0] < here else None


def healer_ranges(cls):
    """(near, reach) of a healer class: how close it walks to its patient and how far its heals reach (the shortest of its spells; near keeps two tiles inside it)"""
    rows = PINNACLE_HEAL_SPELLS.get(cls)
    if not rows:
        return PINNACLE_HEAL_NEAR, PINNACLE_HEAL_REACH
    reach = min(r for _, r, _ in rows)
    return max(2, reach - 2), reach


def healer_casts(cls, pos, members):
    """[words] a healer class casts now, in order: members = [(position, health percent or None)], the healer's own tile among them. A spell is cast when a member
    within its reach is under its percent (PINNACLE_HEAL_SPELLS)"""
    out = []
    for words, reach, under in PINNACLE_HEAL_SPELLS.get(cls, ()):
        if any(h is not None and h < under and p is not None and _cheb(pos, p) <= reach for p, h in members):
            out.append(words)
    return out


def healer_step(pos, boss, patient, near=PINNACLE_HEAL_NEAR, reach=PINNACLE_HEAL_REACH, keeps=PINNACLE_HEALER_KEEPS):
    """O684: (step, cast) of the party's healer. With a patient (the lowest member under the heal threshold): a step toward him until he is `near` tiles away
    (never onto the boss's body), and a cast when he is within `reach` (the Wellspring heals the party within 3 tiles). Without one: a step away from
    the boss while it is nearer than `keeps` tiles, no cast. Either may be None / False"""
    if patient is not None:
        d = _cheb(pos, patient)
        step = None
        if d > near:
            step = (_sign(patient[0] - pos[0]), _sign(patient[1] - pos[1]))
            if _in_body((pos[0] + step[0], pos[1] + step[1]), boss):
                step = None
        return step, d <= reach
    if boss is not None and _cheb(pos, boss) < keeps:
        step = (_sign(pos[0] - boss[0]) or 0, _sign(pos[1] - boss[1]) or 1)
        return step, False
    return None, False


def bot_casting(r):
    """O695: True while the bot of `r` has a cast-time spell on its cast bar (its io says so; an io that cannot say: False)"""
    f = getattr(r.get('io'), 'casting', None)
    try:
        return bool(f()) if callable(f) else False
    except Exception:   # noqa: BLE001 - a fake io or a bot that left: nothing is held back
        return False


def fight_row(trace, name):
    """O695: the per bot row of a fight trace: looks by guide mode, dodge / walk / role steps, the last damage tally the helper answered"""
    return trace.setdefault('bots', {}).setdefault(name, {'modes': {}, 'dodge': 0, 'walk': 0, 'role': 0})


TALLY_SHOW = (('cast:attack', 'attack cast'), ('cast:heal', 'heal cast'), ('cast:support', 'support cast'))


def pinnacle_shares(table, total):
    """O700: 'spell 62%, ranged 21%, dot 14%' from {name: damage} against `total` (largest first, shares under 1% left out); '' for no table or no total"""
    if not isinstance(table, dict) or total <= 0:
        return ''
    rows = sorted(((str(k), float(v)) for k, v in table.items() if isinstance(v, (int, float)) and v > 0), key=lambda kv: (-kv[1], kv[0]))
    return ', '.join('%s %d%%' % (k, round(v * 100.0 / total)) for k, v in rows if v * 100.0 / total >= 1)


def pinnacle_hits(damage, counts):
    """O706: 'ranged 141 (mean 31,200), spell 160 (mean 9,000)' from {origin: final damage} and {origin: hits}, the most hits first; '' when either is missing"""
    if not isinstance(damage, dict) or not isinstance(counts, dict):
        return ''
    rows = sorted(((str(k), int(v)) for k, v in counts.items() if isinstance(v, (int, float)) and v >= 1), key=lambda kv: (-kv[1], kv[0]))
    out = []
    for name, n in rows:
        total = damage.get(name)
        mean = int(round(float(total) / n)) if isinstance(total, (int, float)) and total > 0 else 0
        out.append('%s %d (mean %s)' % (name, n, format(mean, ',')))
    return ', '.join(out)


def dealt_delta(now, before):
    """O700 fix: the tally since the fight opened, key by key; a nested table (lateSrc, lateElem of helper v41) is taken apart the same way"""
    out = {}
    for k, v in now.items():
        b = before.get(k) if isinstance(before, dict) else None
        if isinstance(v, dict):
            out[k] = dealt_delta(v, b if isinstance(b, dict) else {})
        elif isinstance(v, (int, float)):
            out[k] = max(0, int(v) - int(b if isinstance(b, (int, float)) else 0))
        else:
            out[k] = v
    return out


def pinnacle_bot_line(name, cls, row, boss_secs):
    """O695: one line of the fight report for one bot: the damage the server counted on the boss (the helper's tally, TEST ONLY), what the bot cast and what the
    server refused, potions, beats given to a heal or with no spell it could pay, the lowest mana, the looks by guide mode and the steps. Plain numbers
    ('damage_boss=...'), the report reads the line back"""
    d = row.get('dealt') if isinstance(row.get('dealt'), dict) else {}
    t = row.get('tally') if isinstance(row.get('tally'), dict) else {}
    boss = int(d.get('boss') or 0)
    secs = max(1, int(boss_secs or 0))
    parts = ['damage_boss=%d (%d a second over %d s, %d hit(s))' % (boss, boss // secs, secs, int(d.get('bossHits') or 0)) if d else 'damage_boss=unknown (no tally from the helper)']
    if d:
        parts.append('damage_other=%d' % int(d.get('other') or 0))
        if 'late' in d:   # O697: the same tally at the boss's last event, after the events that scale a hit (the first reads before them)
            parts.append('damage_final=%d (%d a second, %d hit(s); of it summons %d, dots %d)' % (
                int(d.get('late') or 0), int(d.get('late') or 0) // secs, int(d.get('lateHits') or 0), int(d.get('lateSummon') or 0), int(d.get('lateDot') or 0)))
        # O700 (helper v41): where the final damage came from, by the hit's origin and by damage type, as shares of damage_final
        for key, label in (('lateSrc', 'final by origin'), ('lateElem', 'final by type')):
            shares = pinnacle_shares(d.get(key), int(d.get('late') or 0))
            if shares:
                parts.append('%s: %s' % (label, shares))
        # O706 (helper v42): the hits of each origin and the mean final hit of it (the swing rate and the size of an auto attack against a spell)
        hits = pinnacle_hits(d.get('lateSrc'), d.get('lateSrcN'))
        if hits:
            parts.append('final hits by origin: %s' % hits)
    parts.append('casts: ' + ', '.join('%d %s' % (int(t.get(k) or 0), label) for k, label in TALLY_SHOW))
    refused = sorted(((k[len('refused:'):], v) for k, v in t.items() if str(k).startswith('refused:') and v), key=lambda kv: (-kv[1], kv[0]))
    parts.append('refused: ' + (', '.join('%s %d' % kv for kv in refused) if refused else 'none'))
    parts.append('potions: health %d, mana %d' % (int(t.get('potion:health') or 0), int(t.get('potion:mana') or 0)))
    parts.append('beats: held for a heal %d, no spell to pay %d' % (int(t.get('beat:held') or 0), int(t.get('beat:no_spell') or 0)))
    if t.get('mana_low') is not None:
        parts.append('mana low %d%%' % int(t['mana_low']))
    modes = row.get('modes') or {}
    parts.append('looks: ' + (', '.join('%s %d' % kv for kv in sorted(modes.items(), key=lambda kv: (-kv[1], str(kv[0])))) or 'none'))
    parts.append('steps: dodge %d, walk %d, role %d' % (row.get('dodge', 0), row.get('walk', 0), row.get('role', 0)))
    return 'pinnacle_party bot %s (%s): %s' % (str(name)[-3:], cls or '?', '; '.join(parts))


def pinnacle_series_line(trace):
    """O695: the boss health series of the fight (seconds in the fight: percent, health) for the report, '' without one; the net damage per 15 s window follows
    from it (it is the damage minus what the boss heals)"""
    series = trace.get('series') or []
    if not series:
        return ''
    return 'pinnacle_party boss series (seconds: percent / health): ' + ', '.join(
        '%d: %s%%%s' % (s, p, ' / %d' % h if isinstance(h, int) else '') for s, p, h in series[:40])


def pinnacle_ledger_line(trace, rows):
    """O697: the boss's health fall against what the tallies counted, '' without a ledger (an old helper). `rows` are the per bot rows of the fight (`dealt` of
    each, the baseline of earlier fights already taken off). `first` is the sum of the first tally (before the events a hit's first attacker registers on the
    boss: the damage pool of the tree, gems, supports, charms), `final` the sum at the boss's last event (after them), `events` what that last event saw from
    anyone (testers, summons, dots, and from the boss itself, no attacker or a stranger), `lost` the fall of the boss's own health. lost - events is what no
    event saw; events - final is what no tester owns. The O689 party video: lost 10.13M, first 4.25M"""
    led = trace.get('ledger') if isinstance(trace.get('ledger'), dict) else None
    if not led:
        return ''
    first = sum(int((r.get('dealt') or {}).get('boss') or 0) for r in rows)
    final = sum(int((r.get('dealt') or {}).get('late') or 0) for r in rows)
    lost = int(led.get('lost') or 0)
    seen = int(led.get('seen') or 0)

    def pct(v):
        return '%d%%' % (100 * v // lost) if lost > 0 else '-'
    return ('pinnacle_party boss ledger: lost %d, first tally %d (%s), final tally %d (%s), last event saw %d (%s; testers %d, no attacker %d, the boss itself %d, '
            'strangers %d), no event %d, healed %d' % (lost, first, pct(first), final, pct(final), seen, pct(seen), int(led.get('own') or 0), int(led.get('none') or 0),
                                                         int(led.get('reflect') or 0), int(led.get('other') or 0), max(0, lost - seen), int(led.get('healed') or 0)))


async def pinnacle_fight_finish(io, squad, trace):
    """O695: after the fight: each bot's tally (reset at the start), its row, one report line each (the activity log, kind RETRY) and the boss series line"""
    secs = trace.get('since') if isinstance(trace.get('since'), int) else int(trace.get('secs') or 0)
    for r in squad:
        row = fight_row(trace, r['name'])
        f = getattr(r.get('io'), 'fight_tally', None)
        if callable(f):
            try:
                row['tally'] = f()
            except Exception:   # noqa: BLE001 - a bot that left the game has no tally
                row['tally'] = {}
        if isinstance(row.get('dealt'), dict):
            d0 = row.get('dealt0') or {}
            row['dealt'] = dealt_delta(row['dealt'], d0)
        cls = io.class_of(r['name']) if hasattr(io, 'class_of') else ''
        row['cls'] = cls
        video_note(io, pinnacle_bot_line(r['name'], cls, row, secs))
    line = pinnacle_series_line(trace)
    if line:
        video_note(io, line)
    line = pinnacle_ledger_line(trace, [fight_row(trace, r['name']) for r in squad])
    if line:
        video_note(io, line)


async def pinnacle_roles(io, squad, inside, trace, elapsed=0.0):
    """O684: what the roles of a party add to the fight, once per look: the healer (the Mystic) walks to the lowest member under PINNACLE_ALLY_HEAL_AT and
    casts its heal there, else keeps PINNACLE_HEALER_KEEPS tiles from the boss; melee bots next to another bot spread to a tile of their own. Never while a
    mark is pending (a step could enter it) and never for a bot the guide sends elsewhere. -> the names that took a step (the walk loop leaves them)"""
    names = [r['name'] for r in squad if r['name'] in inside]
    pos = {n: _xy(inside[n].get('pos')) for n in names}
    ref = next(iter(inside.values()), {})
    boss = _xy((ref.get('run') or {}).get('bossPos'))
    health = {n: (io.health_of(n) if hasattr(io, 'health_of') else None) for n in names}
    classes = {n: (io.class_of(n) if hasattr(io, 'class_of') else '') for n in names}
    moves = {}
    for r in squad:
        n = r['name']
        if n not in names or pos.get(n) is None:
            continue
        mode = (inside[n].get('guide') or {}).get('mode')
        pending = mark_pending(inside[n])
        if classes.get(n) in PINNACLE_HEALERS:
            weak = [(health[m], m) for m in names if m != n and health.get(m) is not None and health[m] < PINNACLE_ALLY_HEAL_AT and pos.get(m) is not None]
            patient = pos[min(weak)[1]] if weak else None
            near, reach = healer_ranges(classes.get(n))
            step, cast = healer_step(pos[n], boss, patient, near, reach)
            if classes.get(n) in PINNACLE_HEAL_SPELLS:   # O685: the heal spells of the class (Mirror Mend, Lucid Reverie, Kindled Breath), by who is hurt and in reach
                members = [(pos[m], health.get(m)) for m in names if pos.get(m) is not None]
                for words in healer_casts(classes.get(n), pos[n], members):
                    if hasattr(io, 'cast_words_of') and await io.cast_words_of(n, words):
                        trace['ally_heals'] = trace.get('ally_heals', 0) + 1
            elif cast and patient is not None and hasattr(io, 'heal_spell_of') and await io.heal_spell_of(n):
                trace['ally_heals'] = trace.get('ally_heals', 0) + 1
            if step and not pending and mode in ('fight', 'walk', 'wait', 'hold', None) and elapsed - r.get('healer_at', -99.0) >= PINNACLE_ROLE_EVERY \
                    and not bot_casting(r):   # O695: a person does not step off his own cast-time spell (the step cancels it, the cast is lost)
                r['healer_at'] = elapsed
                moves[n] = (r, step)
                trace['healer_steps'] = trace.get('healer_steps', 0) + 1
        elif classes.get(n) in PINNACLE_MELEE and mode == 'fight' and not pending:
            mates = set(pos[m] for m in names if m != n and pos.get(m) is not None)
            step = spread_step(pos[n], mates, boss, crowd=2) if elapsed - r.get('spread_at', -99.0) >= PINNACLE_SPREAD_EVERY and not bot_casting(r) else None
            if step:
                r['spread_at'] = elapsed
                moves[n] = (r, step)
                trace['spread'] = trace.get('spread', 0) + 1
    for n, (r, step) in moves.items():
        await raid_walk(io, r, step)
        trace['steps'] += 1
    return set(moves)


async def pinnacle_member_wait(io, name):
    """a bot taken into a party waits for its leader (its own check list goes on after the fight, never into it)"""
    waited = 0.0
    limit = member_wait_limit()
    while name in PINNACLE_MEMBERS and io.alive() and waited < limit:
        hold = getattr(io, 'hold_party', None)
        if hold is not None:
            hold([name])
        await io.sleep(2.0)
        waited += 2.0


async def pinnacle_shield(io):
    """the mana shield of the bot's class (Ward of the Mind), cast by its words as a person casts it before a boss hits: -> True when the class has it"""
    spells = io.class_spells() if hasattr(io, 'class_spells') else []
    spell = next((s for s in spells or [] if s.get('words') == PINNACLE_SHIELD_WORDS and not s.get('needlearn')), None)
    if spell is None:
        return False
    await io.say(PINNACLE_SHIELD_WORDS)
    return True


# ------------------------------------------------------------------------------------------------ O693 the rest of the gear, food and the buff
# O685 gave the bots the four set pieces, the cards, the supports and a flask. O693 adds what a geared player of the level also has, each step the game's own function
# on a piece or a spell, called by the TEST ONLY helper (v37, `!tester gear extras | growth | orbs | gems`, `food`, `buffs learn`) and named as a fallback of the result:
#   extras  boots, amulet, ring, the off hand (the Juggernaut's shield with a one-handed weapon, a caster's spellbook, an archer's quiver) and the bow, crossbow, wand or
#           rod of the classes `gear set` has no weapon for, from the same lists of the equipment sets and the archery config, at the rarity and item level of `gear set 10`
#   growth  the weapon touch the game gives a weapon on every read (ChaosCrafting.upgradeItem), once (the mark)
#   orbs    a geared character's bench results, not a perfect roll: Whetstones to quality 20, one Orb of Tempering on every piece, an Ember Orb on the weapon and the armour
#   gems    the sockets of every piece and Perfect gems (the best tier of the level): the element of the class's rotation as damage on the weapon, max health on the armour,
#           the class's damage or ice resistance on the jewellery (H.gemPlan in tester_helper_core.lua gives the reasons)
#   food    the store's Everfull Ration and its bite (12 minutes of regeneration), just before the Keeper's window opens
#   buffs   the level 800 buff of the class's line (quest 2 of the line spell quests; 20 s, cooldown 90 s): the spell is taught (the quest is long), cast by its words when the
#           fight opens and again each time the cooldown is over
PINNACLE_BUFF_EVERY = 90.0   # seconds between two casts of the class buff (its cooldown is 90,000 ms: quest_buffs_config.lua cooldownMs)
PINNACLE_BUFFS = {}          # bot name -> the name of the buff spell the helper taught it (`buffs learn`)


async def pinnacle_gear_more(io, name, cls, fallbacks):
    """the extras, the weapon touch, the bench results and the gems of one bot, one helper step each (TEST ONLY, each a named fallback when it did something).
    -> the text for the report; an old helper or a refusal is named in it and nothing is granted"""
    r = {'name': name, 'lead': True}
    element, keys, which = loadout_row(cls)
    words = list(io.rotation_words(3)) if which == 'rotation' and hasattr(io, 'rotation_words') else []
    parts = []
    e = await hcmd(io, r, 'gear extras %d' % PINNACLE_RARITY, 'gear', HELPER_WAIT)
    if not isinstance(e, dict) or e.get('err'):
        parts.append('extras: %s' % str((e or {}).get('err') or 'no answer (old helper file)')[:60])
    else:
        given = [str(s) for s in e.get('given') or []]
        if given:
            fallbacks.append(fallback_note('gear extras', 'TEST ONLY: %s' % ', '.join(given)))
        refused = ['%s %s' % (x.get('slot'), x.get('why')) for x in e.get('refused') or [] if isinstance(x, dict)]
        parts.append('extras %s%s' % (','.join(given) or 'none', ' (refused: %s)' % '; '.join(refused[:2]) if refused else ''))
    g = await hcmd(io, r, 'gear growth', 'gear', HELPER_WAIT)
    if not isinstance(g, dict) or g.get('err'):
        parts.append('growth: %s' % str((g or {}).get('err') or 'no answer (old helper file)')[:60])
    else:
        ws = [w for w in g.get('weapons') or [] if isinstance(w, dict)]
        marked = sum(1 for w in ws if w.get('grown'))
        fallbacks.append(fallback_note('gear growth', 'TEST ONLY: the weapon touch of %d weapon(s)' % len(ws)))
        parts.append('growth %d/%d marked' % (marked, len(ws)))
    o = await hcmd(io, r, 'gear orbs', 'gear', HELPER_WAIT)
    if not isinstance(o, dict) or o.get('err'):
        parts.append('orbs: %s' % str((o or {}).get('err') or 'no answer (old helper file)')[:60])
    else:
        ap = o.get('applied') if isinstance(o.get('applied'), dict) else {}
        fallbacks.append(fallback_note('gear orbs', 'TEST ONLY: %s whetstones, %s tempering, %s ember' % (ap.get('whetstone', 0), ap.get('tempering', 0), ap.get('ember', 0))))
        qs = [int(p.get('quality') or 0) for p in o.get('pieces') or [] if isinstance(p, dict)]
        parts.append('orbs q%d x%d (w%s t%s e%s)' % (min(qs) if qs else 0, len(qs), ap.get('whetstone', 0), ap.get('tempering', 0), ap.get('ember', 0)))
    m = await hcmd(io, r, 'gear gems %s' % ';'.join(words) if words else 'gear gems', 'gear', HELPER_WAIT)
    if not isinstance(m, dict) or m.get('err'):
        parts.append('gems: %s' % str((m or {}).get('err') or 'no answer (old helper file)')[:60])
    else:
        n = int(m.get('socketed') or 0)
        pcs = [p for p in m.get('pieces') or [] if isinstance(p, dict)]
        total = sum(len(p.get('gems') or []) for p in pcs)
        if n:
            fallbacks.append(fallback_note('gear gems', 'TEST ONLY: %d gems of tier %s, element %s' % (n, m.get('tier'), m.get('element'))))
        bad = ['%s' % x for x in m.get('refused') or []][:2]
        parts.append('gems %s T%s x%d in %d pieces%s' % (m.get('element') or 'no element', m.get('tier'), total, len(pcs), ' (refused: %s)' % '; '.join(bad) if bad else ''))
    return ', '.join(parts)


async def pinnacle_buff_learn(io, name, fallbacks):
    """the class's level 800 buff: `buffs learn` teaches the spell (a TEST ONLY grant, named) and the bot remembers its name for the casts. -> the text"""
    b = await io.helper('buffs learn', 'buffs', HELPER_WAIT)
    if not isinstance(b, dict) or b.get('err'):
        return 'buff: %s' % str((b or {}).get('err') or 'no answer (old helper file)')[:60]
    spell = str(b.get('spell') or '')
    if not b.get('learned') or not spell:
        return 'buff: %s not learned' % (spell or 'none')
    PINNACLE_BUFFS[name] = spell
    fallbacks.append(fallback_note('grant buff spell', 'TEST ONLY: %s taught, the line quest is long' % spell))
    return 'buff %s' % spell


async def pinnacle_buff(io, spell):
    """the class buff cast by its words: -> True when the bot's class lists the spell and the words were said"""
    spells = io.class_spells() if hasattr(io, 'class_spells') else []
    found = next((s for s in spells or [] if s.get('name') == spell and s.get('words')), None)
    if found is None:
        return False
    await io.say(found['words'])
    return True


async def pinnacle_food(io, r, fallbacks):
    """`food`: the store's Everfull Ration (given when the bot has none) and its bites until full, a counted TEST ONLY step. -> the text"""
    f = await hcmd(io, r, 'food', 'food', HELPER_WAIT)
    if not isinstance(f, dict) or f.get('err'):
        return 'food: %s' % str((f or {}).get('err') or 'no answer (old helper file)')[:60]
    fallbacks.append(fallback_note('food', 'TEST ONLY: the Everfull Ration, %s s of regeneration' % f.get('seconds')))
    return 'food %s s' % f.get('seconds')


PINNACLE_COMPLETE = [True]   # O685: the bots of a pinnacle fight are complete characters (complete_character); False = the O684 bots (the class as it is, the focus builds)


async def pinnacle_prep(io, name, cls, level, fallbacks):
    """one bot of the party before the fight: O685 the complete character (ascension, trials, node picks), then the gear-up of the fight checks with the class's
    Recommended build, the set gear, potions. -> the text for the report"""
    parts = []
    if PINNACLE_COMPLETE[0]:
        # a weapon first: the trials of the Oracle and of the vocation are fought, and a bot with bare fists breaks no guardian (the first run: "need weapon",
        # a lost trial and its cooldown). The tree is left alone in this first gear-up: the Recommended build of the class it becomes is the one it takes
        first = await gear_up(io, name, cls, level, tree=False)
        fallbacks.extend(first.fallbacks or [])
        parts.append('gear-up %s' % first.status)
        if io.alive():
            parts.append('first ' + await pinnacle_gear(io, {'name': name, 'lead': True}, fallbacks))   # a melee class's weapon is the set's (the Gambler's gold is not enough at this level)
        cls, text = await complete_character(io, name, cls, level, fallbacks)
        parts.append(text)
    r = await gear_up(io, name, cls, level, tree=recommended_build(cls) if PINNACLE_COMPLETE[0] else None)
    parts.append('gear-up %s' % r.status)
    if r.detail and PINNACLE_COMPLETE[0]:
        parts.append(r.detail[:120])
    if PINNACLE_COMPLETE[0] and io.alive():
        parts.append(await pinnacle_loadout(io, name, cls, fallbacks))   # O685: the cards and the supports
    fallbacks.extend(r.fallbacks or [])
    if io.alive():
        parts.append(await pinnacle_gear(io, {'name': name, 'lead': True}, fallbacks))
    if PINNACLE_COMPLETE[0] and io.alive():
        parts.append(await pinnacle_gear_more(io, name, cls, fallbacks))   # O693: boots, jewellery, off hand, the weapon touch, the bench results, the gems
    if PINNACLE_COMPLETE[0] and io.alive():
        parts.append(await pinnacle_buff_learn(io, name, fallbacks))   # O693: the class's level 800 buff, cast when the fight opens
    if io.alive():
        await io.helper('bag', 'bag', HELPER_WAIT)
    return '%s: %s' % (name[-3:], ', '.join(parts))


async def pinnacle_fight(io, squad, trace, budget):
    """the play loop of the party: one look at every bot, then up to PINNACLE_STEPS steps each by the engine's path to the goal the guide names. The
    fight itself is each bot's own (its rotation, its heals). Ends when the boss falls, a fault, every bot is out, or the budget"""
    elapsed, misses, fight_since, mark = 0.0, 0, None, None
    was_in, shielded, buffed = {}, -PINNACLE_SHIELD_EVERY, -PINNACLE_BUFF_EVERY
    for r in squad:   # O695: the casts and refusals of each bot are counted from here
        fight_row(trace, r['name'])
        f = getattr(r.get('io'), 'fight_tally', None)
        if callable(f):
            f(reset=True)
    while io.alive() and elapsed < budget:
        if elapsed - buffed >= PINNACLE_BUFF_EVERY and PINNACLE_BUFFS:   # O693: the class buff when the fight opens (the boss comes after startDelay) and each time its cooldown is over
            buffed = elapsed
            for r in squad:
                spell = PINNACLE_BUFFS.get(r['name'])
                if spell and r.get('io') is not None and (was_in.get(r['name']) is not False):
                    trace['buffs'] = trace.get('buffs', 0) + (1 if await pinnacle_buff(r['io'], spell) else 0)
        if elapsed - shielded >= PINNACLE_SHIELD_EVERY:
            shielded = elapsed
            for r in squad:
                if r.get('io') is not None and (was_in.get(r['name']) is not False):
                    trace['shields'] = trace.get('shields', 0) + (1 if await pinnacle_shield(r['io']) else 0)
        hold = getattr(io, 'hold_party', None)
        if hold is not None:
            hold([r['name'] for r in squad])
        # one look at every bot at once (each on its own connection): a mark gives 1.5 to 3 s, five looks one after the other were too slow to dodge it
        answers = await asyncio.gather(*[hcmd(io, r, 'pinnacle state', 'pinnacle') for r in squad])
        looks = {r['name']: a for r, a in zip(squad, answers)}
        good = {n: s for n, s in looks.items() if isinstance(s, dict) and not s.get('err')}
        if not good:
            misses += 1
            if misses >= SOLO_MISSES:
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        inside = {n: s for n, s in good.items() if s.get('inside')}
        for n, s in inside.items():   # O695: what each bot was told to do this look (guide mode), and the damage the helper counted for it so far
            row = fight_row(trace, n)
            mode = str((s.get('guide') or {}).get('mode') or 'none')
            row['modes'][mode] = row['modes'].get(mode, 0) + 1
            if isinstance(s.get('dealt'), dict):
                if 'dealt0' not in row:
                    row['dealt0'] = dict(s['dealt'])   # the tally of an earlier fight of this bot is taken off at the end
                row['dealt'] = s['dealt']
            if isinstance(s.get('ledger'), dict):
                trace['ledger'] = s['ledger']   # O697: boss wide, every bot reads the same one
        for n, s in good.items():
            if was_in.get(n) and not s.get('inside') and n not in [o[0] for o in trace.setdefault('out', [])]:
                trace['out'].append((n, int(elapsed)))   # the lethal hit was caught: the bot is out, healed, a fall
            was_in[n] = was_in.get(n) or bool(s.get('inside'))
        if not inside:
            trace['all_out'] = True
            trace['died'] = not trace.get('boss_seen')
            break
        for r in squad:
            if r['name'] in inside:
                await raid_chase(io, r, not mark_pending(inside[r['name']]))   # O683
        ref = inside.get(squad[0]['name']) or next(iter(inside.values()))
        for p in pinnacle_problems(ref, trace):
            if p not in trace['faults']:
                trace['faults'].append(p)
        if trace['faults'] or trace.get('killed'):
            break
        run_ = ref.get('run') or {}
        if isinstance(run_.get('sinceBoss'), int) and run_['sinceBoss'] > 1210:
            break   # the clock of the fight (20 minutes) is over: the server ends the run
        m = (run_.get('boss'), run_.get('falls'))
        if m != mark:
            mark, fight_since = m, None
        modes = [(inside[r['name']].get('guide') or {}).get('mode') for r in squad if r['name'] in inside]
        if 'fight' in modes:
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        elif 'wait' not in modes:
            fight_since = None
        if 'hold' in modes:   # O683: a bot waits for a mark to pass
            trace['held'] = trace.get('held', 0) + modes.count('hold')
        dodge = {}
        for r in squad:   # O681: a mark on a bot's tile: the steps to the safe tile at once, before anything else, and a quick look after
            s = inside.get(r['name'])
            gr = (s or {}).get('guide') or {}
            if s is not None and gr.get('mode') == 'dodge' and isinstance(gr.get('goal'), dict) and isinstance(s.get('pos'), dict):
                dodge[r['name']] = dodge_route(s, gr['goal'], BOSS_DODGE_STEPS)   # O684: the way the server planned for this bot
        if dodge:
            trace['dodged'] = trace.get('dodged', 0) + len(dodge)
            for n_, plan_ in dodge.items():
                fight_row(trace, n_)['dodge'] += len(plan_ or [])   # O695
            for i in range(BOSS_DODGE_STEPS):
                moved = False
                for r in squad:
                    plan = dodge.get(r['name']) or []
                    if i < len(plan):
                        await raid_walk(io, r, plan[i])
                        trace['steps'] += 1
                        moved = True
                if not moved:
                    break
                await io.sleep(BOSS_DODGE_PACE)
                elapsed += BOSS_DODGE_PACE
            await io.sleep(BOSS_DODGE_LOOK)
            elapsed += BOSS_DODGE_LOOK
            trace['secs'] = int(elapsed)
            continue
        roled = await pinnacle_roles(io, squad, inside, trace, elapsed)   # O684: the healer's walk and cast, the melee bots' own tiles
        for n_ in roled:
            fight_row(trace, n_)['role'] += 1   # O695
        walkers = []
        for r in squad:
            s = inside.get(r['name'])
            gr = (s or {}).get('guide') or {}
            if s is not None and r['name'] not in roled and gr.get('mode') == 'walk' and isinstance(gr.get('goal'), dict) and isinstance(s.get('pos'), dict):
                walkers.append((r, s, gr))
        for r, s, gr in walkers:
            r['plan'] = r['walker'].steps(s['pos'], gr['goal'], PINNACLE_STEPS, elapsed)
            if r['lead'] and r['walker'].stuck(elapsed) >= SOLO_STUCK:
                trace['stuck'] = (s['pos']['x'], s['pos']['y'])
        asking = [(r, s) for r, s, gr in walkers if not r['walker'].blocked]   # the engine's path first (walls, pillars); the side step only when blocked
        paths = await asyncio.gather(*[hcmd(io, r, 'pinnacle path', 'pinnacle') for r, s in asking])
        for (r, s), got in zip(asking, paths):
            steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
            r['plan'] = steps[:PINNACLE_STEPS] or r['plan']
        if trace.get('stuck'):
            break
        sent = {r['name']: r['plan'] for r, s, gr in walkers}
        for n_, plan_ in sent.items():
            fight_row(trace, n_)['walk'] += len(plan_ or [])   # O695
        for i in range(PINNACLE_STEPS):
            moved = False
            for r in squad:
                plan = sent.get(r['name']) or []
                if i < len(plan):
                    await raid_walk(io, r, plan[i])
                    trace['steps'] += 1
                    moved = True
            if not moved:
                break
            await io.sleep(RAID_STEP)
            elapsed += RAID_STEP
        await io.sleep(PINNACLE_LOOK)
        elapsed += PINNACLE_LOOK
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    await pinnacle_fight_finish(io, squad, trace)   # O695


async def check_pinnacle_party(io, name, cls, level):
    """five bots of different classes at the level of a pinnacle boss: each geared (gear-up, then the level's set gear, TEST ONLY), one party, the
    opener's set of fragments (TEST ONLY), the Keeper's Open, the fight played until the boss falls or the bots are carried out. The seconds to the
    kill and the health series are the model's measurement (300 s with five)"""
    key = 'pinnacle_party'
    if name in PINNACLE_MEMBERS:
        leader = PINNACLE_MEMBERS[name]
        await pinnacle_member_wait(io, name)
        return Result(key, name, cls, SKIP, 'played as a member of the party of %s (its result is the party\'s)' % leader)
    a = await io.helper('pinnacle state', 'pinnacle', ANSWER)
    if name in PINNACLE_MEMBERS:   # the leader of another party took this bot while the answer was on its way
        leader = PINNACLE_MEMBERS[name]
        await pinnacle_member_wait(io, name)
        return Result(key, name, cls, SKIP, 'played as a member of the party of %s (its result is the party\'s)' % leader)
    refused = pinnacle_refusal(a, level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    boss, place = pinnacle_target(a, a.get('level') or level)
    if boss is None:
        return Result(key, name, cls, SKIP, 'level %s opens no pinnacle boss' % (a.get('level') or level))
    if PINNACLE_TURN['by'] not in (None, name):
        return Result(key, name, cls, SKIP, 'one party fights at a time: %s is in the arena' % PINNACLE_TURN['by'])
    PINNACLE_TURN['by'] = name
    partners = []
    try:
        return await pinnacle_party_play(io, name, cls, level, a, boss, place, partners)
    finally:
        PINNACLE_TURN['by'] = None
        for p in list(partners):
            PINNACLE_MEMBERS.pop(p, None)
            r = getattr(io, 'release_partner', None)
            if r is not None:
                r(name, p)
        io.raid_mode([name] + partners, False)


def login_of(mio):
    """the creature id of the bot's login (None for an io with no bot): it changes when the bot died and came back"""
    return getattr(getattr(mio, 'bot', None), 'cid', None)


async def pinnacle_wait_alive(io, r):
    """O689 (video run): waits until the squad member `r` is alive in the game (a dead bot wakes in the temple, logs in again; its own loop does that) and
    takes its new io into r['io']. -> True when it is there, False after PINNACLE_ALIVE_WAIT seconds or when the leader is gone"""
    waited = 0.0
    while io.alive():
        mio = io if r['lead'] else io.io_of(r['name'])
        if mio is not None and mio.alive():
            r['io'] = mio
            if waited:
                await io.sleep(3.0)   # a bot that has just logged in has no creature id for a moment (the `info` answer)
            return True
        if waited >= PINNACLE_ALIVE_WAIT:
            return False
        await io.sleep(5.0)
        waited += 5.0
    return False


async def pinnacle_regroup(io, squad):
    """O689 (video run): before a try of the gather every bot of the squad is alive and in the temple (`!tester town`: a protection zone, nothing there attacks
    it). -> (True, '') or (False, why)"""
    for r in squad:
        if not await pinnacle_wait_alive(io, r):
            return False, 'the member %s is not alive in the game after %d s' % (r['name'][-3:], PINNACLE_ALIVE_WAIT)
    for r in squad:
        mio = r['io']
        if mio is not None and hasattr(mio, 'go'):
            await mio.go('town')
    await io.sleep(SETTLE)
    return True, ''


async def pinnacle_prep_run(io, r, cls, level, fallbacks):
    """pinnacle_prep of one bot. The video run: a member that dies in it waits for its next login and its prep goes on (every step is idempotent), at most
    PINNACLE_PREP_TRIES runs; the leader's own death ends the check as before (the CheckRun does it again after the login)"""
    mio = r['io']
    cid = login_of(mio)
    text = await pinnacle_prep(mio, r['name'], cls, level, fallbacks)
    if not video_on() or r['lead']:
        return text
    for run_no in range(2, PINNACLE_PREP_TRIES + 1):
        if not io.alive() or (mio.alive() and login_of(mio) == cid):
            return text
        video_note(io, 'the prep of %s was cut by its death: waits for its next login, run %d of %d' % (r['name'][-3:], run_no, PINNACLE_PREP_TRIES))
        if not await pinnacle_wait_alive(io, r):
            return text + ' (not back in time)'
        mio = r['io']
        cid = login_of(mio)
        cls = io.class_of(r['name']) or cls
        text = await pinnacle_prep(mio, r['name'], cls, level, fallbacks)
    return text


async def pinnacle_party_play(io, name, cls, level, a, boss, place, partners):
    key = 'pinnacle_party'
    fallbacks = []
    t0 = time.monotonic()
    min_level = int(boss.get('minLevel') or 0)
    for other in await io.partners(PINNACLE_PARTY - 1, min_level=min_level):
        PINNACLE_MEMBERS[other] = name
        partners.append(other)
    if len(partners) + 1 < PINNACLE_PARTY:
        return Result(key, name, cls, SKIP, 'a party of %d needs %d bots of level %d and %d are free' % (
            PINNACLE_PARTY, PINNACLE_PARTY, min_level, len(partners) + 1))
    squad = [{'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False, 'io': io}]
    for p in list(partners):
        m = await io.helper_of(p, 'pinnacle state', 'pinnacle', ANSWER)
        no = pinnacle_refusal(m, 0)
        if no is not None or int((m or {}).get('level') or 0) < min_level:
            return Result(key, name, cls, SKIP, 'the party member %s cannot play: %s' % (p[-3:], no[1] if no else 'level under %d' % min_level))
        squad.append({'name': p, 'lead': False, 'walker': RaidWalker(), 'inside': False, 'io': io.io_of(p)})
    names = [r['name'] for r in squad]
    classes = [cls] + [io.class_of(p) or '?' for p in partners]
    if PINNACLE_COMPLETE[0]:
        ASC_WANT.update(plan_ascensions(list(zip(names, classes))))   # O685: who becomes which class of the plan
    io.hold_party(names)
    io.raid_mode(names, True)
    # the gear: every bot through the gear-up and the set gear at once (each on its own bot)
    for r in squad:
        if r['io'] is None and video_on() and not await pinnacle_wait_alive(io, r):   # O689: a member that died since the party was taken comes back first
            return Result(key, name, cls, SKIP, 'the member %s is not alive in the game after %d s' % (r['name'][-3:], PINNACLE_ALIVE_WAIT))
        if r['io'] is None:
            return Result(key, name, cls, SKIP, 'the bot %s left the game before the fight' % r['name'][-3:])
    jobs = []
    for r in squad:
        mio = r['io']
        jobs.append(pinnacle_prep_run(io, r, io.class_of(r['name']) or cls, int((await hcmd(io, r, 'pinnacle state', 'pinnacle') or {}).get('level') or level),
                                      fallbacks))
    prepped = await asyncio.gather(*jobs, return_exceptions=True)
    prep_text = [str(p)[:700] for p in prepped]   # O693: the gear steps lengthened the line of a bot
    if not io.alive():
        return Result(key, name, cls, SKIP, 'the leader left the game while the party geared up')
    classes = [io.class_of(r['name']) or c for r, c in zip(squad, classes)]   # O685: the classes the bots are now (an ascension in the prep)
    cls = classes[0]
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks,
             'level': a.get('level'), 'boss_seen': False, 'hp': None, 'classes': classes, 'gear': '; '.join(prep_text)[:3600]}
    # to the Keeper: the opener on foot, the others on foot to the opener
    lead = squad[0]
    g = await io.helper('pinnacle set %s' % boss.get('key'), 'pinnacle', HELPER_WAIT)
    if not isinstance(g, dict) or g.get('err'):
        return Result(key, name, cls, SKIP, 'pinnacle set: %s' % (str((g or {}).get('err') or 'no answer')[:80]), fallbacks)
    trace['boss'] = g.get('kind')
    state = {'opened': False}

    async def gather():
        """one try: the leader to the Keeper, the members to it, the party, Open, the fight. A SKIP before the fight opened can be tried again (the video run)"""
        why = await solo_to_temple(io, lead, trace, fallbacks, need_pz=True, system='pinnacle')
        if why:
            return Result(key, name, cls, SKIP, why.replace('the descent', 'the Keeper'), fallbacks)
        why, more = await chore_walk(io, name, PINNACLE_NPC, 1)
        if why:
            return Result(key, name, cls, SKIP, why, fallbacks)
        fallbacks.extend(more)
        for r in squad[1:]:   # the members stand within PINNACLE_GATHER_NEAR tiles of the Keeper too (party.range is 8 from the opener): on foot, else the helper's `enter npc`
            how, got, note = await walk_to_place(io, r, 'npc ' + PINNACLE_NPC, None, PINNACLE_GATHER_NEAR)
            if how not in ('foot', 'helper'):
                return Result(key, name, cls, SKIP, 'the member %s did not come to the Keeper: %s' % (r['name'][-3:], how[:90]), fallbacks)
            if note:
                fallbacks.append(note)
        if not await io.party_group(partners):
            return Result(key, name, cls, SKIP, 'the party could not be formed (a bot left the game)', fallbacks)
        await io.sleep(SETTLE)
        p = await io.helper('party', 'party', ANSWER)
        if not isinstance(p, dict) or int(p.get('size') or 0) < PINNACLE_PARTY:
            return Result(key, name, cls, SKIP, 'the party has %s member(s), %d are asked' % ((p or {}).get('size'), PINNACLE_PARTY), fallbacks)
        if PINNACLE_COMPLETE[0]:   # O693: the bots eat just before the window opens (the ration's regeneration lasts 20 minutes at most)
            fed = await asyncio.gather(*[pinnacle_food(io, r, fallbacks) for r in squad], return_exceptions=True)
            trace['food'] = '; '.join('%s %s' % (r['name'][-3:], str(f)[:30]) for r, f in zip(squad, fed))[:240]
        opened = await pinnacle_open(io, place)
        if opened is not None:
            return Result(key, name, cls, opened[0], opened[1], fallbacks)
        state['opened'] = True
        for r in squad:   # the members that came along
            s = await hcmd(io, r, 'pinnacle state', 'pinnacle')
            r['inside'] = bool(isinstance(s, dict) and s.get('inside'))
        trace['members_in'] = sum(1 for r in squad if r['inside'])
        if hasattr(io, 'heal_earlier'):
            io.heal_earlier(names, True, *PINNACLE_HEAL_AT)
        await pinnacle_fight(io, [r for r in squad if r['inside']] or [lead], trace, PINNACLE_BUDGET)
        status, text = pinnacle_party_verdict(trace)
        if trace['members_in'] < PINNACLE_PARTY:
            text += '; only %d of %d came along' % (trace['members_in'], PINNACLE_PARTY)
        return Result(key, name, cls, status, text, fallbacks)

    try:
        tries = PINNACLE_TRIES if video_on() else 1
        last, attempt = None, 0
        while attempt < tries:
            attempt += 1
            res = None
            if video_on():   # O689: every bot alive and in the temple before a try: a member that died waits for its next login
                ok, why = await pinnacle_regroup(io, squad)
                if not ok:
                    res = Result(key, name, cls, SKIP, why, fallbacks)
            if res is None:
                res = await gather()
            if not video_on() or res.status != SKIP or state['opened'] or not io.alive():
                return res
            last = res
            if attempt >= tries or time.monotonic() - t0 + PINNACLE_RETRY_PAUSE > PINNACLE_VIDEO['prep_s']:
                break
            video_note(io, 'pinnacle_party try %d of %d did not open the fight (%s): the bots wait in the temple, then it is tried again' % (attempt, tries, res.detail[:150]))
            await io.sleep(PINNACLE_RETRY_PAUSE)
        last.detail = 'after %d of %d tries: %s' % (attempt, tries, last.detail)
        return last
    finally:
        if hasattr(io, 'heal_earlier'):
            io.heal_earlier(names, False)
        for r in squad:
            await hcmd(io, r, 'pinnacle close', 'pinnacle')
        await io.party_group_leave(partners)
        await io.go('town' if video_on() else 'hunt')   # O689: the video run never sends a bot to a hunt (the first run's bots died there, level 1900 on the base map)


# ------------------------------------------------------------------------------------------------ the bounty board, hunted (O599)
# The bot reads the board with `!tester bounty` (the hunt contracts of its band that a hunt mark lists: "where does monster X spawn" comes from the
# marks of the map, bounty_core.lua B.spawnMarks), accepts the smallest through the window's own `accept`, walks to the hunt by the engine's
# path, kills monsters of that name with its own rotation and proves the counter moved (BOUNTY_KILLS, not the 50-400 of the contract). The
# contract is abandoned after. Nothing of a tester is on a public board (leaderboard.lua skips testers); its rows are its own.
BOUNTY_BUDGET = 480.0     # seconds the hunt is played at most
BOUNTY_KILLS = 3          # kills the counter must show for a pass
BOUNTY_SPAWN_WAIT = 120.0 # seconds at the hunt with no monster of the contract in sight
BOUNTY_ACCEPT_WAIT = 6.0  # seconds from `accept` to the contract in the list
BOUNTY_BOSS_WAIT = 40.0   # seconds at a boss lair with no boss in sight (a boss comes back every few hours: it is not there most of the time)
BOUNTY_CROWD_WAIT = 20.0  # seconds a bot waits while a player is near the boss, then it leaves: the boss is the players'
BOUNTY_NEED = {'hunt': 3, 'elite': 1, 'boss': 1}   # kills the counter must show for a pass (O650: one elite kill, the boss)


def bounty_walk_verdict(t):
    """(status, text) from the trace of a hunted contract: faults, name, key, base (progress at the accept), progress, required, fought (seconds in
    reach of a monster of it with the counter not moving), waited, stuck, died, came, steps, secs, level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = 'level %s, %d step(s) in %d s%s' % (t.get('level'), t.get('steps', 0), t.get('secs', 0),
                                              ('; teleport in place of walking: ' + ', '.join(t['fallbacks'])) if t.get('fallbacks') else '')
    if t.get('waypoints'):
        how += '; by the waypoint ' + ', '.join(t['waypoints'])   # O662
    moved = (t.get('progress') or 0) - (t.get('base') or 0)
    if t.get('no_way') and moved < t.get('need', BOUNTY_KILLS):   # O661: the hunt is far and no teleport leads there: the reason, not a bug
        return SKIP, 'the hunt of %s is far from the bot and has no way there: %s (%s)' % (t.get('name'), t['no_way'], how)
    kind = t.get('kind') or 'hunt'
    if moved >= t.get('need', BOUNTY_KILLS):
        return PASS, '%s: the counter went from %s to %s of %s (%s)' % (t.get('name'), t.get('base'), t.get('progress'), t.get('required'), how)
    if t.get('crowd', 0) >= BOUNTY_CROWD_WAIT:
        return SKIP, 'a player is near %s: the bot left it to the players (%s)' % (t.get('name'), how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        if kind == 'boss':   # a boss of a level 100 bot is a long fight: no kill in 150 s is no bug
            return SKIP, 'fought %s for %d s and it did not fall (%s)' % (t.get('name'), t['fought'], how)
        return FAIL, 'fought %d s in reach of %s and the contract counter moved %d (kills, credit or the target)' % (t['fought'], t.get('name'), moved)
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot died at the hunt of %s (%s)' % (t.get('name'), how)
    if t.get('waited', 0) >= (BOUNTY_BOSS_WAIT if kind == 'boss' else BOUNTY_SPAWN_WAIT):
        return SKIP, 'no %s in sight at its %s for %d s (%s)' % (t.get('name'), 'lair' if kind == 'boss' else 'hunt', t['waited'], how)
    return SKIP, 'the counter of %s moved %d in %d s (%s)' % (t.get('name'), moved, t.get('secs', 0), how)


def bounty_pick(a, kind='hunt'):
    """(row, accepted) the contract to hunt from a `!tester bounty` answer: one of the kind held and not done (already accepted), else the first
    candidate of the kind (hunt, elite or boss: O650); (None, text) when there is none"""
    for row in a.get('active') or []:
        if row.get('status') == 0 and row.get('required') and (row.get('type') or 'hunt') == kind:
            return row, True
    cands = (a.get('candidates') if kind == 'hunt' else a.get(kind)) or []
    if not cands:
        if kind == 'boss':
            return None, "no boss contract of today's board for level %s has an open boss mark (a lair or an island: a raid boss comes with a raid)" % a.get('level')
        return None, "no %s contract of today's board for level %s has a hunt mark that lists its monster" % (kind, a.get('level'))
    if a.get('maxActive') is not None and len(a.get('active') or []) >= int(a['maxActive']):
        return None, 'the bot holds %d contracts already' % len(a['active'])
    return cands[0], False


async def check_bounty_walk(io, name, cls, level):
    """reads the board, accepts the smallest hunt contract with a known hunt, walks there, kills monsters of it and checks the counter moved"""
    return await bounty_play(io, name, cls, level, 'bounty_walk', 'hunt')


async def check_bounty_elite_walk(io, name, cls, level):
    """O650: an elite contract (a monster of a tier, magic or better): the same walk to the hunt of the monster, the bot kills the type until a tier
    monster falls and the counter moves by one"""
    return await bounty_play(io, name, cls, level, 'bounty_elite_walk', 'elite')


async def check_bounty_boss_walk(io, name, cls, level):
    """O650: a boss contract: the bot walks to the boss's lair or island and fights the boss when it is there and no player is near it (the boss is the
    players': a player near it and the bot leaves); the counter moves when the boss falls"""
    return await bounty_play(io, name, cls, level, 'bounty_boss_walk', 'boss')


async def bounty_play(io, name, cls, level, key, kind):
    a = await io.helper('bounty state', 'bounty', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester bounty (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    row, held = bounty_pick(a, kind)
    if row is None:
        return Result(key, name, cls, SKIP, held)
    if kind == 'hunt' and not held and bounty_far(a.get('pos'), (row.get('mark') or {})):   # O661: the contract whose hunt a teleport leads to
        near_row, why = await bounty_near_row(io, a)
        if near_row is None:
            return Result(key, name, cls, SKIP, why)
        row = near_row
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'waited': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks,
             'level': a.get('level'), 'name': row.get('name'), 'key': row.get('key'), 'base': row.get('progress') or 0, 'progress': row.get('progress') or 0,
             'required': row.get('required') or row.get('count'), 'kind': kind, 'need': BOUNTY_NEED[kind], 'crowd': 0.0, 'via': row.get('via')}
    spawn_limit = BOUNTY_BOSS_WAIT if kind == 'boss' else BOUNTY_SPAWN_WAIT
    accepted_here = False
    io.raid_mode([name], True, keep_flee=True)
    try:
        if not held:
            reply = await io.request('bounty', 'accept', {'key': row['key']}, ['board', 'progress'], ANSWER)
            waited, listed = 0.0, None
            while waited <= BOUNTY_ACCEPT_WAIT and io.alive():
                await io.sleep(1.0)
                waited += 1.0
                listed = await io.helper('bounty state', 'bounty', ANSWER)
                if isinstance(listed, dict) and any(x.get('key') == row['key'] for x in listed.get('active') or []):
                    break
            if not (isinstance(listed, dict) and any(x.get('key') == row['key'] for x in listed.get('active') or [])):
                return Result(key, name, cls, SKIP, 'the contract %s was not accepted: %s' % (row.get('name'), window_text(reply) or 'no text'))
            accepted_here = True
        trace['base'] = next((x.get('progress') or 0 for x in (listed if accepted_here else a).get('active') or [] if x.get('key') == row['key']), trace['base'])
        trace['progress'] = trace['base']
        elapsed, misses, fight_since, wait_since = 0.0, 0, None, None
        while io.alive() and elapsed < BOUNTY_BUDGET:
            s = await io.helper('bounty state', 'bounty', ANSWER)
            if not isinstance(s, dict):
                misses += 1
                if misses >= SOLO_MISSES:
                    break
                await io.sleep(RAID_LOOK)
                elapsed += RAID_LOOK
                continue
            misses = 0
            mine = next((x for x in s.get('active') or [] if x.get('key') == row['key']), None)
            if mine is None:
                trace['faults'].append('the accepted contract %s left the list' % row.get('name'))
                break
            if (mine.get('progress') or 0) > trace['progress']:
                trace['progress'] = mine['progress']
                fight_since = None
                await io.loot()
            if trace['progress'] - trace['base'] >= trace['need'] or mine.get('status') == 1:
                break
            g = s.get('guide') or {}
            spent = await retreat_check(io, r, s, trace, g)   # O658: under 30 % health the bot heals and steps back before it goes on
            if spent:
                elapsed += spent
                continue
            mode = g.get('mode')
            if mode == 'walk' and trace.get('travel') is None and bounty_far(s.get('pos'), g.get('goal')):   # O661: a hunt far away: the journey's legs
                elapsed += await bounty_travel(io, r, g['goal'], trace, fallbacks)   # O662: by the journey's legs or a waypoint
                if trace.get('travel') != 'foot':
                    break
                continue
            if mode == 'fight':
                fight_since = elapsed if fight_since is None else fight_since
                trace['fought'] = max(trace['fought'], elapsed - fight_since)
            else:
                fight_since = None
            if mode == 'wait' and g.get('area') == 'crowd':   # a player is near the boss: it is theirs, the bot leaves after a while
                trace['crowd'] += RAID_LOOK
                if trace['crowd'] >= BOUNTY_CROWD_WAIT:
                    break
            if mode == 'wait' and g.get('area') == 'spawn':
                wait_since = elapsed if wait_since is None else wait_since
                trace['waited'] = max(trace['waited'], elapsed - wait_since)
                if trace['waited'] >= spawn_limit:
                    break
            else:
                wait_since = None
            plan = []
            if mode == 'walk' and isinstance(g.get('goal'), dict) and isinstance(s.get('pos'), dict):
                plan = r['walker'].steps(s['pos'], g['goal'], SOLO_STEPS, elapsed)
                if not r['walker'].blocked:
                    got = await hcmd(io, r, 'bounty path', 'bounty')
                    steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
                    plan = steps[:SOLO_STEPS] or plan
                if r['walker'].stuck(elapsed) >= SOLO_STUCK:
                    trace['stuck'] = (s['pos']['x'], s['pos']['y'])
                    break
            for step in plan:
                await raid_walk(io, r, step)
                trace['steps'] += 1
                await io.sleep(RAID_STEP)
                elapsed += RAID_STEP
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            trace['secs'] = int(elapsed)
        trace['secs'] = int(elapsed)
        trace['died'] = not io.alive()
        status, text = bounty_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        if accepted_here:   # the contract goes back: the bot's own row is deleted with its character
            await io.request('bounty', 'abandon', {'key': row['key']}, ['board'], ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# ------------------------------------------------------------------------------------------------ the main quest, played (O599)
# The first steps of "The Ember Oath" the way a new character plays them: the bot reads the open step (`!tester mainquest`: its condition, where to
# go, what a bot can play: helper | talk | visit | kill | skip; O761: the first step is the Helper's Auto setup, reported as the client does), walks there on foot (`path npc NAME`, `path pos X Y Z`), talks to Warden Ysolde, stands on the
# place of a visit step, kills the named monsters of a kill step, and the quest must credit each step (the step number rises, or the kill counter).
# A step the bots do not play (a spell, a window, a stat, a flag, the boss: Vael Ashmourn is the spell trial of the trials engine and no testers'
# instance of it is built) ends the check, named. Rewards are the tester's own; nothing of the quest is on a public board.
MQ_STEPS = 6              # steps played at most (O840: a kill step and the bring step after it fit)
MQ_STEP_WAIT = 14.0       # seconds the quest has to credit a talk or a visit (its think sweep runs every few seconds)
MQ_KILL_BUDGET = 300.0    # seconds a kill step is played at most
MQ_KILL_LOOK = 2.0
MQ_KILL_TOTAL = 1800.0    # O840: seconds a kill step is played at most in all (the count of the step is killed out; MQ_KILL_BUDGET is the stall)
MQ_KILLS = 3              # kills that prove the counter when the state names no count (an old helper file)
MQ_CAST_WAIT = 60.0       # seconds a spell step waits for the bot's own rotation to cast at a monster (O650)
MQ_HUNT_BUDGET = 300.0    # seconds a tier-kill stat (a magic or a rare monster) is hunted at most (O650)


def mainquest_verdict(t):
    """(status, text) from the trace of the quest check: faults, first (the step it began at), step (the open step at the end), counted (kills the
    counter moved in a kill step that did not finish), why (the reason it stopped: a step not played, a refused walk), level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    adv = (t.get('step') or 0) - (t.get('first') or 0)
    note = ('; teleport in place of walking: ' + ', '.join(t['fallbacks'])) if t.get('fallbacks') else ''
    if adv >= 1 or t.get('counted', 0) >= 1:
        text = 'steps %s to %s' % (t.get('first'), t.get('step')) if adv >= 1 else 'step %s: the kill counter moved %d' % (t.get('step'), t['counted'])
        if t.get('why'):
            text += ' (stopped: %s)' % t['why']
        return PASS, text + note
    return SKIP, '%s (step %s, level %s)%s' % (t.get('why') or 'no step was credited', t.get('first'), t.get('level'), note)


async def mq_look(io):
    a = await io.helper('mainquest state', 'mainquest', ANSWER)
    return a if isinstance(a, dict) and not a.get('err') else None


async def mq_wait_step(io, step, progress=None, limit=None, loot=False):
    """polls until the quest is past `step` or the progress of the step rose above `progress` (a step of several conditions: one more holds), at most
    `limit` seconds (MQ_STEP_WAIT); -> the last look"""
    waited, a, limit = 0.0, None, (MQ_STEP_WAIT if limit is None else limit)
    while waited <= limit and io.alive():
        a = await mq_look(io)
        if a is None or a.get('step') != step or not a.get('active'):
            return a
        if progress is not None and (a.get('progress') or 0) > progress:
            return a
        if loot:
            await io.loot()
        await io.sleep(1.0)
        waited += 1.0
    return a


def mq_kill_need(a):
    """O840: the count a kill step needs, from the quest state (target, the plan's or the condition's), 0 when the state names none"""
    for v in (a.get('target'), (a.get('plan') or {}).get('target'), (a.get('cond') or {}).get('target')):
        try:
            if v is not None and int(v) > 0:
                return int(v)
        except (TypeError, ValueError):
            continue
    return 0


def mq_open(after, here, progress=None):
    """True while the step is still open after a wait: the same step, and no more conditions hold than before"""
    return after is not None and bool(after.get('active')) and after.get('step') == here and (progress is None or (after.get('progress') or 0) <= progress)


async def check_mainquest_walk(io, name, cls, level):
    """plays up to MQ_STEPS of the first steps of the main quest: talk to Warden Ysolde, walk to a place, kill the named monsters"""
    key = 'mainquest_walk'
    a = await io.helper('mainquest state', 'mainquest', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester mainquest (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if not a.get('enabled'):
        return Result(key, name, cls, SKIP, 'the main quest is switched off')
    if a.get('staff'):
        return Result(key, name, cls, SKIP, 'staff walk no quest')
    if not a.get('active'):
        return Result(key, name, cls, SKIP, 'the main quest is %s for this bot (state %s)' % ('finished' if a.get('done') else 'not running', a.get('state')))
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'first': a.get('step'), 'step': a.get('step'), 'counted': 0, 'why': None, 'level': a.get('level'), 'fallbacks': fallbacks}
    io.raid_mode([name], True, keep_flee=True)
    try:
        for _ in range(MQ_STEPS):
            a = await mq_look(io)
            if a is None or not a.get('active'):
                break
            trace['step'] = a.get('step')
            plan = a.get('plan') or {}
            if not a.get('running'):
                trace['why'] = 'level %s: step %s needs level %s' % (a.get('level'), a.get('key'), a.get('stepLevel'))
                break
            action, here = plan.get('action'), a.get('step')
            if action in ('talk', 'bring'):
                how, got, note = await walk_to_place(io, r, 'npc %s' % plan.get('label'))
                if how not in ('foot', 'helper'):
                    trace['why'] = how[:100]
                    break
                if note:
                    fallbacks.append(note)
                await io.sleep(SETTLE)
                await io.say('hi')
                await io.sleep(1.0)
                await io.say('oath', NPC_CHANNEL)   # O840: after hi the words go in the NPC channel (a plain say is ignored)
                after = await mq_wait_step(io, here)
                if mq_open(after, here):
                    if action == 'bring' and not trace.get('killed_step'):   # the drops were not collected in this run: the NPC may take none
                        trace['why'] = 'step %s: the drops of the kill step before it are not in the bag (the NPC takes none)' % a.get('key')
                    else:
                        trace['faults'].append('step %s (%s): the bot said the words next to %s and the quest did not move' % (here, a.get('key'), plan.get('label')))
                    break
            elif action == 'visit':
                c = a.get('cond') or {}
                p = c.get('pos') or {}
                if not p:
                    trace['why'] = 'the visit step %s has no place' % a.get('key')
                    break
                how, got = await walk_by_path(io, r, 'path pos %d %d %d' % (p['x'], p['y'], p['z']), 'path', max(1, int(c.get('radius') or 6) - 2))
                if how != 'foot':
                    trace['why'] = 'no way on foot to %s: %s' % (c.get('label') or 'the place', str((got or {}).get('err') or 'far')[:50])
                    break
                after = await mq_wait_step(io, here)
                if after is not None and after.get('active') and after.get('step') == here:
                    trace['faults'].append('step %s (%s): the bot stands at %s and the quest did not move' % (here, a.get('key'), c.get('label') or 'the place'))
                    break
            elif action == 'kill':
                w = (a.get('where') or {}).get('pos') or {}
                if not w:
                    trace['why'] = 'the kill step %s has no place' % a.get('key')
                    break
                how, got = await walk_by_path(io, r, 'path pos %d %d %d' % (w['x'], w['y'], w['z']), 'path', 6)
                if how != 'foot':
                    trace['why'] = 'no way on foot to the %s: %s' % (plan.get('label') or 'hunt', str((got or {}).get('err') or 'far')[:50])
                    break
                # O840: the step's own count (mainquest_config.lua conds[].target, read back in the state) is killed out: the step ends and the
                # bring step after it finds the drops in the bag. A count that stands still for MQ_KILL_BUDGET s, or MQ_KILL_TOTAL s in all, ends it.
                need = mq_kill_need(a)
                base, waited, still, last = a.get('progress') or 0, 0.0, 0.0, a.get('progress') or 0
                moved_step = False
                while still < MQ_KILL_BUDGET and waited < MQ_KILL_TOTAL and io.alive():
                    await io.sleep(MQ_KILL_LOOK)
                    waited += MQ_KILL_LOOK
                    still += MQ_KILL_LOOK
                    b = await mq_look(io)
                    if b is None or not b.get('active') or b.get('step') != here:
                        moved_step = True
                        break
                    now = b.get('progress') or 0
                    if now > last:
                        last, still = now, 0.0
                    trace['counted'] = max(trace['counted'], now - base)
                    if not need and trace['counted'] >= MQ_KILLS:
                        break   # no count in the state (an old helper file): the counter is proved
                    await io.loot()
                if not moved_step:
                    if trace['counted'] < 1:
                        trace['why'] = 'no %s died at the place in %d s' % (plan.get('label') or 'monster', int(waited))
                    elif need:
                        trace['why'] = 'step %s: the count stood at %s/%s after %d s' % (a.get('key'), last, need, int(waited))
                    break   # the step is not over
                trace['killed_step'] = True   # the drops of this step are in the bag: the bring step after it takes them
            elif action == 'go':   # O650: a window to see, an info page to read: the Go button of the tracker, the goals window's own request
                await io.request('goals', 'mqGo', {'step': a.get('key')}, ['welcome', 'mq'], ANSWER)
                after = await mq_wait_step(io, here, a.get('progress') or 0)
                if mq_open(after, here, a.get('progress') or 0):
                    trace['faults'].append('step %s (%s): the Go button was pressed for %s and the quest did not move' % (here, a.get('key'), plan.get('flag')))
                    break
            elif action == 'helper':   # O761: the first step, the Helper's Auto setup: the client sends mqHelper on the goals channel
                await io.request('goals', 'mqHelper', {}, ['welcome', 'mq'], ANSWER)
                after = await mq_wait_step(io, here, a.get('progress') or 0)
                if mq_open(after, here, a.get('progress') or 0):
                    trace['faults'].append('step %s (%s): Auto setup was reported and the quest did not move' % (here, a.get('key')))
                    break
            elif action == 'daily':   # O650: the daily reward claimed in its window
                outcome, text = await daily_claim_do(io)
                if outcome == 'taken':
                    trace['why'] = "step %s: %s (the flag comes with a claim)" % (a.get('key'), text)
                    break
                if outcome == 'skip':
                    trace['why'] = 'step %s: %s' % (a.get('key'), text)
                    break
                if outcome == 'fail':
                    trace['faults'].append('step %s (%s): %s' % (here, a.get('key'), text))
                    break
                after = await mq_wait_step(io, here, a.get('progress') or 0)
                if mq_open(after, here, a.get('progress') or 0):
                    trace['faults'].append('step %s (%s): the daily was claimed and the quest did not move' % (here, a.get('key')))
                    break
            elif action in ('cast', 'hunt'):   # O650: a spell cast / a monster of a tier killed: the bot hunts at the place of the step, its own rotation does it
                w = (a.get('where') or {}).get('pos') or {}
                if w:
                    how, got = await walk_by_path(io, r, 'path pos %d %d %d' % (w['x'], w['y'], w['z']), 'path', 6)
                    if how != 'foot':
                        trace['why'] = 'no way on foot to the hunt of step %s: %s' % (a.get('key'), str((got or {}).get('err') or 'far')[:50])
                        break
                limit = MQ_CAST_WAIT if action == 'cast' else MQ_HUNT_BUDGET
                after = await mq_wait_step(io, here, a.get('progress') or 0, limit, loot=True)
                if mq_open(after, here, a.get('progress') or 0):
                    trace['why'] = 'step %s: %s in %d s' % (a.get('key'), 'no spell was cast' if action == 'cast' else 'no %s monster died' % (plan.get('stat') or 'tier'), int(limit))
                    break
            elif action == 'vael':
                trace['why'] = 'step %s: Vael Ashmourn has his own check (vael_walk)' % a.get('key')
                break
            elif action == 'elsewhere':   # O750: a Chapter 8 step names an endgame system; the check that plays it must exist
                check = plan.get('check') or ''
                if check not in KEYS + CLOSED_KEYS:
                    trace['faults'].append('step %s (%s): the quest names the bot check %r, which does not exist' % (here, a.get('key'), check))
                else:
                    trace['why'] = 'step %s (Chapter 8): %s is played by its own check (%s), progress %s/%s' % (
                        a.get('key'), plan.get('stat'), check, a.get('progress'), a.get('target'))
                break
            else:
                trace['why'] = 'step %s: %s' % (a.get('key'), plan.get('reason') or 'not played')
                break
        a = await mq_look(io)
        if a is not None:
            trace['step'] = a.get('step') if a.get('active') else (trace['step'] or 0) + 1
        status, text = mainquest_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        io.raid_mode([name], False)
        await io.go('hunt')



# ------------------------------------------------------------------------------------------------ the daily reward, claimed (O650)
# The Daily window as a person uses it: open, claim the slot of the day with the number the window sends for it (the helper reads the account's daily
# and tells it: `!tester daily`), and the day must be taken, the reward in the backpack and the streak one up. The row is the bot's own account's
# (`testers cleanup` deletes it); a milestone title's broadcast naming a tester is dropped by the server. The random request `daily_claim_sets_day`
# proves the taken flag only; this proves the reward and the streak.
def daily_verdict(a, b, reply=None):
    """(status, text) from the daily state before (a) and after (b) a claim; reply: the window's answer to the claim"""
    rw, rw2 = a.get('reward') or {}, (b or {}).get('reward') or {}
    if not isinstance(b, dict) or b.get('err'):
        return SKIP, 'no answer to !tester daily after the claim'
    shown = (((reply or {}).get('data') or {}).get('TakenReward')) if isinstance(reply, dict) else None
    if not b.get('taken'):
        return FAIL, 'the claim of day %s (the window sent %s) left the day open%s' % (a.get('slot'), a.get('value'), ' (the window said TakenReward %s)' % shown if shown is not None else '')
    if rw.get('itemId') and rw2.get('itemId') == rw.get('itemId') and (rw2.get('held') or 0) < (rw.get('held') or 0) + (rw.get('count') or 0):
        return FAIL, 'day %s was taken and %sx %s did not arrive (held %s, now %s)' % (a.get('slot'), rw.get('count'), rw.get('name') or rw.get('itemId'),
                                                                                     rw.get('held'), rw2.get('held'))
    if a.get('next') is not None and b.get('streak') != a.get('next'):
        return FAIL, 'day %s was taken and the streak is %s, it should be %s' % (a.get('slot'), b.get('streak'), a.get('next'))
    return PASS, 'day %s claimed: %sx %s arrived, streak %s' % (a.get('slot'), rw.get('count'), rw.get('name') or rw.get('itemId'), b.get('streak'))


async def daily_claim_do(io):
    """opens the Daily window and claims the day; -> ('claimed', text) | ('taken', text) | ('fail', text) | ('skip', text)"""
    a = await io.helper('daily state', 'daily', ANSWER)
    if not isinstance(a, dict):
        return 'skip', 'no answer to !tester daily (old helper file)'
    if a.get('err'):
        return 'skip', str(a['err'])[:80]
    if a.get('taken'):
        return 'taken', "the account's daily is taken today (day %s, streak %s)" % (a.get('slot'), a.get('streak'))
    await io.request('daily', 'open', {}, ['OpenDailyWindow'], ANSWER)
    reply = await io.request('daily', 'calim', a.get('value'), ['OpenDailyWindow'], ANSWER)
    await io.sleep(1.0)
    b = await io.helper('daily state', 'daily', ANSWER)
    status, text = daily_verdict(a, b, reply)
    if status == FAIL and no_room_said(io):   # O660: the reward did not fit the backpack: the server said so, no bug of the claim
        status, text = SKIP, 'the reward of day %s did not fit the backpack or the capacity (the server said so)' % a.get('slot')
    return {PASS: 'claimed', FAIL: 'fail', SKIP: 'skip'}[status], text


async def check_daily_claim(io, name, cls, level):
    key = 'daily_claim'
    outcome, text = await daily_claim_do(io)
    return Result(key, name, cls, {'claimed': PASS, 'fail': FAIL}.get(outcome, SKIP), text)


# ------------------------------------------------------------------------------------------------ the Ashen Chronicle, opened (O650)
# The Chronicle is the realm's story: a season of chapters that advance with what the players do. A tester's events never enter it (chronicle.lua
# memberList drops a tester) and no tester stands in a book, a top list or a season record. The bot opens the window like a person and the proof
# is the helper's read of the server (`!tester chronicle`: `counted` false, `testersListed` 0, no points of the bot) and the window's own lists.
def chronicle_verdict(a, reply):
    """(status, text) from the probe a and the window's state reply"""
    if not a.get('running'):
        return SKIP, 'no Chronicle season runs'
    names = []
    data = (reply or {}).get('data') if isinstance(reply, dict) else None
    for c in (data or {}).get('chapters') or []:
        names.extend(str(e.get('n') or '') for e in (c.get('top') or []) if isinstance(e, dict))
    for sn in (data or {}).get('record') or []:
        for c in (sn.get('chapters') or []):
            names.extend(str(e.get('n') or '') for e in (c.get('top') or []) if isinstance(e, dict))
    listed = [n for n in names if n.startswith('Tester ')]
    if a.get('counted'):
        return FAIL, 'an event of a tester would enter the chapter (counted)'
    if a.get('testersListed'):
        return FAIL, '%s tester row(s) stand in the books of the season' % a['testersListed']
    if a.get('mine'):
        return FAIL, 'the bot has %s point(s) in the Chronicle' % a['mine']
    if listed:
        return FAIL, 'the window lists a tester: %s' % listed[0][:40]
    seen = 'the window listed %d name(s)' % len(names) if data is not None else 'the window sent no state'
    return PASS, 'season %s, chapter %s of %s: the bot is not counted, no tester in the books (%s)' % (a.get('season'), a.get('chapter'), a.get('chapters'), seen)


async def check_chronicle_walk(io, name, cls, level):
    key = 'chronicle_walk'
    a = await io.helper('chronicle state', 'chronicle', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester chronicle (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if not a.get('enabled'):
        return Result(key, name, cls, SKIP, 'the Chronicle is switched off')
    try:
        reply = await io.request('chronicle', 'open', {}, ['state'], ANSWER)
        await io.sleep(1.0)
        a = await io.helper('chronicle state', 'chronicle', ANSWER) or a
    finally:
        await io.request('chronicle', 'close', {}, [], ANSWER)
    status, text = chronicle_verdict(a, reply)
    return Result(key, name, cls, status, text)


# ------------------------------------------------------------------------------------------------ the chase: the Nemesis, a goblin, an invasion (O650)
# One loop for the three: a look every second (`!tester <system>`), the engine path to the guide's goal, the fight is the bot's own (its target and
# its rotation). c: cmd, budget, look(s, trace) -> True to stop
async def chase_play(io, r, trace, c):
    cmd = c['cmd']
    elapsed, misses, fight_since = 0.0, 0, None
    while io.alive() and elapsed < c['budget']:
        s = await io.helper('%s state' % cmd, cmd, ANSWER)
        if not isinstance(s, dict) or s.get('err'):
            misses += 1
            if misses >= SOLO_MISSES:
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        if c['look'](s, trace):
            break
        g = s.get('guide') or {}
        spent = await retreat_check(io, r, s, trace, g)   # O658: under 30 % health the bot heals and steps back before it goes on
        if spent:
            elapsed += spent
            continue
        mode = g.get('mode')
        if mode == 'fight':
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        else:
            fight_since = None
        plan = []
        if mode == 'walk' and isinstance(g.get('goal'), dict) and isinstance(s.get('pos'), dict):
            plan = r['walker'].steps(s['pos'], g['goal'], SOLO_STEPS, elapsed)
            if not r['walker'].blocked:   # the engine's path first (walls, pillars); the side step only when the way is blocked
                got = await hcmd(io, r, '%s path' % cmd, cmd)
                steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
                plan = steps[:SOLO_STEPS] or plan
            if r['walker'].stuck(elapsed) >= SOLO_STUCK:
                trace['stuck'] = (s['pos']['x'], s['pos']['y'])
                break
        for step in plan:
            await raid_walk(io, r, step)
            trace['steps'] += 1
            await io.sleep(RAID_STEP)
            elapsed += RAID_STEP
        await io.loot()
        await io.sleep(RAID_LOOK)
        elapsed += RAID_LOOK
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    trace['died'] = trace.get('died') or not io.alive()


def chase_text(t):
    return 'level %s, %d step(s) in %d s%s' % (t.get('level'), t.get('steps', 0), t.get('secs', 0),
                                              ('; teleport in place of walking: ' + ', '.join(t['fallbacks'])) if t.get('fallbacks') else '')


def new_trace(a, fallbacks, **extra):
    t = {'faults': [], 'steps': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'fallbacks': fallbacks, 'level': a.get('level')}
    t.update(extra)
    return t


# ---- the Nemesis
NEMESIS_BUDGET = 240.0        # seconds the fight is played at most
NEMESIS_SIGHT_WAIT = 60.0     # seconds the bot hunts for a regular monster in sight (the TEST ONLY birth takes its type)
NEMESIS_ARRIVE_WAIT = 12.0    # seconds from the call to the Nemesis in the world (the warning, then the arrival)


def nemesis_look(s, t):
    t['avenged'] = s.get('avenged') if s.get('avenged') is not None else t.get('avenged')
    w = s.get('world')
    if isinstance(w, dict):
        t['seen'] = True
        t['hp'] = w['hp'] if t.get('hp') is None else min(t['hp'], w['hp'])
    if (t.get('avenged') or 0) > (t.get('base') or 0):
        t['killed'] = True
        if s.get('has'):
            t['faults'].append('the Nemesis fell and its record is still there')
        return True
    if t.get('seen') and not isinstance(w, dict) and s.get('has'):
        t['faded'] = True   # it vanished (its lifetime, a floor change): it comes back another time
        return True
    return False


def nemesis_walk_verdict(t):
    """(status, text) from the trace: faults, killed, avenged, base, hp (its lowest health percent), seen, faded, fought, stuck, died, steps, secs, level, name"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = chase_text(t)
    if t.get('killed'):
        return PASS, '%s slain, avenged %s (the trophy and the title are its own) (%s)' % (t.get('name') or 'its Nemesis', t.get('avenged'), how)
    if t.get('hp') is not None and t['hp'] < 100:
        return PASS, '%s hurt to %s%% (%s)' % (t.get('name') or 'its Nemesis', t['hp'], how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in reach of its Nemesis and its health did not move (damage, targets or the guard)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot fell to its Nemesis before it was hurt (level %s) (%s)' % (t.get('level'), how)
    if t.get('faded'):
        return SKIP, 'the Nemesis faded back into the shadows (%s)' % how
    return SKIP, 'its Nemesis was not hurt in %d s (%s)' % (t.get('secs', 0), how)


async def check_nemesis_walk(io, name, cls, level):
    """the TEST ONLY birth of a Nemesis from a regular monster in sight, the call that makes it appear, then the fight like a person's"""
    key = 'nemesis_walk'
    a = await io.helper('nemesis state', 'nemesis', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester nemesis (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if not a.get('enabled'):
        return Result(key, name, cls, SKIP, 'the Nemesis is switched off')
    if int(a.get('level') or level or 0) < int(a.get('minLevel') or 0):
        return Result(key, name, cls, SKIP, 'level %s: a Nemesis is born from level %s' % (a.get('level'), a.get('minLevel')))
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = new_trace(a, fallbacks, base=a.get('avenged') or 0, avenged=a.get('avenged') or 0, seen=False, hp=None)
    io.raid_mode([name], True, keep_flee=True)
    try:
        if a.get('has'):   # a record left by an earlier run is the bot's own: it goes
            await io.helper('nemesis close', 'nemesis', ANSWER)
            a = await io.helper('nemesis state', 'nemesis', ANSWER) or a
        waited, sight = 0.0, a.get('sight')
        while not sight and waited < NEMESIS_SIGHT_WAIT and io.alive():
            await io.sleep(3.0)
            waited += 3.0
            s = await io.helper('nemesis state', 'nemesis', ANSWER)
            sight = s.get('sight') if isinstance(s, dict) else None
        if not sight:
            return Result(key, name, cls, SKIP, 'no regular monster in sight at the hunt in %d s' % int(waited))
        born = await io.helper('nemesis born', 'nemesis', HELPER_WAIT)
        if not isinstance(born, dict) or born.get('err') or not born.get('born'):
            return Result(key, name, cls, SKIP, 'the Nemesis was not born: %s' % str((born or {}).get('err') or 'no answer')[:70])
        if born.get('avenged') is not None:   # O832: the count when this record began, not the one of the first state (older: a kill since, a late answer)
            trace['base'] = trace['avenged'] = int(born['avenged'])
        called = await io.helper('nemesis appear', 'nemesis', HELPER_WAIT)
        if not isinstance(called, dict) or called.get('err') or not called.get('appear'):
            return Result(key, name, cls, SKIP, 'it was not called: %s' % str((called or {}).get('err') or 'no answer')[:70])
        waited, s = 0.0, None
        while waited <= NEMESIS_ARRIVE_WAIT and io.alive():
            await io.sleep(1.0)
            waited += 1.0
            s = await io.helper('nemesis state', 'nemesis', ANSWER)
            if isinstance(s, dict) and isinstance(s.get('world'), dict):
                break
        if not (isinstance(s, dict) and isinstance(s.get('world'), dict)):
            return Result(key, name, cls, SKIP, 'its Nemesis did not arrive in %d s' % int(NEMESIS_ARRIVE_WAIT))
        trace['name'] = ((s.get('nemesis') or {}).get('name')) or 'its Nemesis'
        await chase_play(io, r, trace, {'cmd': 'nemesis', 'budget': NEMESIS_BUDGET, 'look': nemesis_look})
        status, text = nemesis_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('nemesis close', 'nemesis', ANSWER)   # the world and the record go: the next run is born again
        io.raid_mode([name], False)
        await io.go('hunt')


# ---- the treasure goblin
GOBLIN_BUDGET = 180.0         # seconds the goblin is chased at most (it escapes 30 s after the first hit)


def goblin_look(s, t):
    t['killed'] = max(t.get('killed', 0), (s.get('killed') or 0) - t.get('killed0', 0))
    g = s.get('goblin')
    if isinstance(g, dict):
        t['seen'] = True
        t['hit'] = bool(t.get('hit') or g.get('hit'))
    if t['killed'] > 0:
        return True
    if t.get('seen') and not isinstance(g, dict):
        t['gone'] = True   # it escaped (30 s after the first hit) or its time ran out
        return True
    return False


def goblin_walk_verdict(t):
    """(status, text): faults, killed, hit, seen, gone, fought, stuck, died, steps, secs, level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = chase_text(t)
    if t.get('killed'):
        return PASS, 'killed the goblin of its own, its hoard is its own corpse (%s)' % how
    if t.get('hit'):
        return PASS, 'hit the goblin of its own, it escaped (%s)' % how
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in reach of the goblin and did not hit it (damage, targets or the guard)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot died before it hit the goblin (%s)' % how
    return SKIP, 'the goblin was not hit in %d s (%s)' % (t.get('secs', 0), how)


async def check_goblin_walk(io, name, cls, level):
    """a treasure goblin of the bot's own (TEST ONLY, only while no player is near): it flees and blinks, the bot chases it by the engine path and hits it"""
    key = 'goblin_walk'
    a = await io.helper('goblin state', 'goblin', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester goblin (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = new_trace(a, fallbacks, killed0=a.get('killed') or 0, killed=0, hit=False, seen=False)
    io.raid_mode([name], True, keep_flee=True)
    try:
        if a.get('goblin'):
            await io.helper('goblin close', 'goblin', ANSWER)
        made = await io.helper('goblin spawn', 'goblin', HELPER_WAIT)
        if not isinstance(made, dict) or made.get('err') or not made.get('spawned'):
            return Result(key, name, cls, SKIP, 'no goblin of its own: %s' % str((made or {}).get('err') or 'no answer')[:70])
        await io.sleep(SETTLE)
        await chase_play(io, r, trace, {'cmd': 'goblin', 'budget': GOBLIN_BUDGET, 'look': goblin_look})
        status, text = goblin_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('goblin close', 'goblin', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# ---- an invasion
INVASION_BUDGET = 150.0       # seconds the bot walks and fights at an invasion at most


def invasion_look(s, t):
    t['cancelled'] = s.get('cancelled') or 0
    t['invader'] = t.get('invader') or isinstance(s.get('invader'), dict)
    if s.get('credited'):
        t['faults'].append('a tester stands in the contribution book of the invasion (it would take a share of the players)')
        return True
    return t['cancelled'] >= 1 or not s.get('running')


def invasion_walk_verdict(t):
    """(status, text): faults, cancelled, invader, fought, stuck, died, steps, secs, level"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = chase_text(t)
    if t.get('cancelled', 0) >= 1:
        return PASS, '%d hit(s) of the bot on invaders were cancelled, it is in no contribution book (%s)' % (t['cancelled'], how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in reach of an invader and no hit was cancelled (the hits landed: the rule did not hold)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot died at the invasion (%s)' % how
    return SKIP, 'no hit of the bot reached an invader in %d s (%s)' % (t.get('secs', 0), how)


async def check_invasion_walk(io, name, cls, level):
    """while an invasion runs: the bot walks to it by the engine path and fights the invaders; the invasion is the players', so its hits are cancelled
    and it stands in no contribution book (it takes no share of the reward)"""
    key = 'invasion_walk'
    a = await io.helper('invasion state', 'invasion', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester invasion (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if not a.get('running'):
        return Result(key, name, cls, SKIP, 'no invasion is running (phase %s)' % a.get('phase'))
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = new_trace(a, fallbacks, cancelled=a.get('cancelled') or 0)
    io.raid_mode([name], True, keep_flee=True)
    try:
        await chase_play(io, r, trace, {'cmd': 'invasion', 'budget': INVASION_BUDGET, 'look': invasion_look})
        status, text = invasion_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        io.raid_mode([name], False)
        await io.go('hunt')


# ---- Vael Ashmourn
VAEL_BUDGET = 330.0           # seconds Vael's chamber is played at most (the trial's own clock is longer)


def vael_walk_verdict(t):
    """(status, text): faults, killed (thralls), boss_seen, hp (Vael's lowest health percent), fought, stuck, died, steps, secs, level, came, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = solo_text(t, 'chamber')
    if t.get('boss_seen') and t.get('hp') is not None and t['hp'] < 100:
        return PASS, "Vael hurt to %s%% (%d thrall(s) killed) (%s)" % (t['hp'], t.get('killed', 0), how)
    if t.get('killed', 0) >= 1:
        return PASS, '%d thrall(s) killed in Vael\'s chamber (%s)' % (t['killed'], how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in Vael\'s chamber and killed none (damage, targets or the monsters)' % t['fought']
    if t.get('puzzle'):
        return SKIP, 'the %s stage is a puzzle the bots do not play' % t['puzzle']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, '%s before a thrall died (level %s) (%s)' % (trial_left_text(t, "Vael's chamber"), t.get('level'), how)
    return SKIP, 'nothing was killed in %d s (%s)' % (t.get('secs', 0), how)


async def check_vael_walk(io, name, cls, level):
    """the boss of the main quest through the TEST ONLY door (a tester from level 500; the quest step and the resistances left out): the temple on
    foot, the chamber, the thralls and Vael by the engine path, the bot's own rotation, the Leave button"""
    key = 'vael_walk'
    a = await io.helper('vael state', 'vael', ANSWER)
    refused = solo_refusal(a, 'vael', "Vael's chamber", level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    if not a.get('family'):
        return Result(key, name, cls, SKIP, 'the vocation of the bot has no trial family')
    if a.get('puzzle'):
        return Result(key, name, cls, SKIP, 'the first stage of the trial of %s is a seals or marks puzzle the bots do not play' % a.get('family'))
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'killed': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks,
             'level': a.get('level'), 'boss_seen': False, 'hp': None}
    io.raid_mode([name], True, keep_flee=False)   # O840: no flight to the temple: the trial takes a life for a lethal hit; a flight at 20 % health ended the run with every life left (the Ranger at Vael in O834)
    try:
        why = await solo_to_temple(io, r, trace, fallbacks, need_pz=True, system='vael')
        if why:
            return Result(key, name, cls, SKIP, why.replace('the descent', "Vael's door"), fallbacks)
        entered = await io.helper('vael enter', 'vael', HELPER_WAIT)
        if not isinstance(entered, dict) or entered.get('err') or not entered.get('entered'):
            return Result(key, name, cls, SKIP, "Vael's door stayed shut: %s" % str((entered or {}).get('err') or 'no answer')[:70], fallbacks)
        await io.sleep(SETTLE)
        await solo_play(io, r, trace, {
            'system': 'vael', 'budget': VAEL_BUDGET, 'problems': trial_problems, 'stop': trial_stop,
            'done': lambda t: t.get('killed', 0) >= 1 and t.get('boss_seen') and t.get('hp') is not None and t['hp'] < 100,
            'made': lambda t: t.get('killed', 0) > 0,
            'mark': lambda s: ((s.get('run') or {}).get('stageIdx'), (s.get('run') or {}).get('killed'), (s.get('run') or {}).get('monsters'))})
        await io.helper('vael close', 'vael', ANSWER)
        again = await io.helper('vael state', 'vael', ANSWER)
        if isinstance(again, dict) and again.get('inside'):
            trace['faults'].append("the bot is still inside Vael's chamber after the close")
        status, text = vael_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('vael close', 'vael', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# ------------------------------------------------------------------------------------------------ economy, crafting and progression chores (O653)
# What a person does with what the game gave it, played with the windows' own requests and read back from the windows' own answers: no helper grant of
# an item (`!tester found` only READS the backpack and the worn gear). The server side is closed so that a tester never shares a board or a reward
# pool with a player (season ladders skip testers, the weekly chest gives a tester nothing); the checks prove the rest by play.
FOUND_PIECES = 3      # backpack pieces the bot spends its orbs on at most
FOUND_ORBS = 8        # orbs spent on one piece at most
CHORE_NEAR = 3        # tiles from an NPC the walk may end (the shop windows need the NPC near)


def found_next_orb(st, counts):
    """the orb a person spends next on the piece the bench shows (st: the bench's item) from the orbs it holds (counts: orb key -> number):
    (orb key, label) or None. A normal piece gets Gilding or Awakening, a piece with room gets Grafting, then the Whetstone up to the quality cap,
    then Sockets up to the maximum. A unique, a ruined or a corrupted piece gets nothing."""
    if not isinstance(st, dict) or st.get('unique') or st.get('corrupted') or st.get('ruined'):
        return None
    counts = counts if isinstance(counts, dict) else {}

    def have(k):
        return int(counts.get(k) or 0) > 0
    rarity = int(st.get('rarity') or 0)
    mods, room = len(st.get('mods') or []), int(st.get('maxMods') or 0)
    if rarity == 0:
        if have('alchemy'):
            return 'alchemy', 'Orb of Gilding'
        if have('transmutation'):
            return 'transmutation', 'Orb of Awakening'
    elif 0 < rarity <= 2 and mods < room and have('exalted'):
        return 'exalted', 'Orb of Grafting'
    if int(st.get('quality') or 0) < int(st.get('qualityCap') or 0) and have('whetstone'):
        return 'whetstone', 'Whetstone'
    socks = st.get('sockets') if isinstance(st.get('sockets'), dict) else {}
    if int(socks.get('count') or 0) < int(socks.get('max') or 0) and have('sockets'):
        return 'sockets', 'Orb of Sockets'
    return None


def found_totals(rep):
    """(orbs {key: n}, gems, runes) the bot holds, from the answer of `!tester found`"""
    orbs = {str(k): int(v or 0) for k, v in ((rep or {}).get('orbs') or {}).items()}
    gems = sum(int(d.get('n') or 1) for d in (rep or {}).get('drops') or [] if d.get('k') == 'gem')
    runes = sum(int(d.get('n') or 1) for d in (rep or {}).get('drops') or [] if d.get('k') == 'rune')
    return orbs, gems, runes


async def found_look(io):
    """`!tester found`: (answer, None) or (None, the reason)"""
    a = await io.helper('found', 'found', HELPER_WAIT)
    if not isinstance(a, dict):
        return None, 'no answer to !tester found (old helper file)'
    if a.get('err'):
        return None, str(a['err'])[:80]
    return a, None


def craft_found_verdict(t):
    """(status, text) from the trace {'faults', 'orbs' [label], 'gems', 'runes', 'notes', 'had'}"""
    if t['faults']:
        return FAIL, '; '.join(t['faults'][:3])
    if t['orbs'] or t['gems'] or t['runes']:
        parts = []
        if t['orbs']:
            parts.append('%d orb(s) (%s)' % (len(t['orbs']), ', '.join(sorted(set(t['orbs'])))))
        if t['gems']:
            parts.append('%d gem(s) socketed' % t['gems'])
        if t['runes']:
            parts.append('%d rune(s) into a spell' % t['runes'])
        return PASS, 'spent what it found: %s; the tooltip and the bench agree, every orb used was counted off%s' % (
            ', '.join(parts), ' (%s)' % '; '.join(t['notes'][:2]) if t['notes'] else '')
    return SKIP, 'nothing could be spent: %s' % ('; '.join(t['notes'][:3]) or 'no piece in the backpack takes what the bot holds')


async def check_craft_found(io, name, cls, level):
    """the orbs, gems and runes the bot dropped, spent on pieces in its backpack by the windows' own requests (the bench takes no worn piece:
    a person takes the piece off, crafts it and wears it again; gear_chase wears it). SKIP while the bot has dropped nothing to spend."""
    key = 'craft_found'
    bench = Bench(io, name, cls, key)
    rep, why = await found_look(io)
    if rep is None:
        return bench.skip(why)
    orbs, gems, runes = found_totals(rep)
    t = {'faults': [], 'orbs': [], 'gems': 0, 'runes': 0, 'notes': [], 'had': (orbs, gems, runes)}
    if not (sum(orbs.values()) or gems or runes):
        return bench.skip('the bot has dropped no orbs, gems or runes yet (it is given none: the check spends only what it found)')
    pieces = sorted((p for p in rep.get('pieces') or [] if not p.get('unique')), key=lambda p: -int(p.get('chase') or 0))[:FOUND_PIECES]
    await io.open_bag(rep.get('bagClientId'))
    await io.sleep(1.0)
    for p in pieces if sum(orbs.values()) else []:
        item = {'index': p['i'], 'id': p['id'], 'clientId': p['cid']}
        before, st = await bench.view(item)
        if before is None:
            t['notes'].append('no tooltip or bench answer for the piece in slot %s' % p['i'])
            continue
        for _ in range(FOUND_ORBS):
            step = found_next_orb(st, bench.counts)
            if not step:
                break
            orb, label = step
            held = int(bench.counts.get(orb) or 0)
            res = await bench.apply(orb, item, st)
            if res is None:
                t['notes'].append('no answer to the %s' % label)
                break
            if not res.get('ok'):
                t['notes'].append('%s refused: %s' % (label, str(res.get('text'))[:50]))
                break
            after, st2 = await bench.view(item)
            if after is None:
                t['notes'].append('no tooltip or bench answer after the %s' % label)
                break
            problems = orb_problems(orb, before, after)
            if orb != 'sockets' and after['tip'] == before['tip']:
                problems.append('the tooltip did not change')
            if int(bench.counts.get(orb) or 0) != held - 1:
                problems.append('the bench counts %s %s after one was spent, it held %d' % (bench.counts.get(orb), orb, held))
            if problems:
                t['faults'].append('%s: %s' % (label, '; '.join(problems[:3])))
                return Result(key, name, cls, *craft_found_verdict(t))
            t['orbs'].append(label)
            before, st = after, st2
    if gems:
        again, _ = await found_look(io)
        gem = next((d for d in (again or {}).get('drops') or [] if d.get('k') == 'gem'), None)
        ranked = sorted((again or {}).get('pieces') or [], key=lambda p: -int(p.get('chase') or 0))[:FOUND_PIECES] if gem else []
        for p in ranked:
            item = {'index': p['i'], 'id': p['id'], 'clientId': p['cid']}
            before, st = await bench.view(item)
            if before is None or before['sockets'] <= before['socketed']:
                continue
            await io.use_with(gem['i'], gem['cid'], p['i'], p['cid'])
            await io.sleep(1.5)
            item = slot_after_use({'index': gem['i']}, item, gem.get('n'))   # O660: see check_craft_gems
            after, _ = await bench.view(item)
            if after is None:
                t['notes'].append('no tooltip or bench answer after the gem')
            elif after['socketed'] != before['socketed'] + 1:
                t['faults'].append('gems in the sockets %d -> %d after the use-with: expected one more' % (before['socketed'], after['socketed']))
            elif after['tip'] == before['tip']:
                t['faults'].append('the gem sits in the socket but the tooltip did not change')
            else:
                t['gems'] += 1
            break
        else:
            t['notes'].append('no gem drop met a piece with a free socket')
    if runes:
        ans = await io.request('supports', 'open', {}, ('state',), ANSWER)
        spells = [s for s in (((ans or {}).get('data') or {}).get('spells') or []) if isinstance(s, dict)]
        spell = next((s for s in spells if spell_has_room(s)), None)
        rune = next((d for d in rep.get('drops') or [] if d.get('k') == 'rune'), None)
        if spell and rune:
            res = await io.request('supports', 'socket', {'spell': spell['id'], 'rune': rune['id']}, ('result',), ANSWER)
            data = (res or {}).get('data') or {}
            if res is None:
                t['notes'].append('no answer to the rune')
            elif not data.get('ok'):
                t['notes'].append('the rune was refused: %s' % str(data.get('text'))[:50])
            else:
                ans = await io.request('supports', 'open', {}, ('state',), ANSWER)
                now = next((s for s in (((ans or {}).get('data') or {}).get('spells') or []) if isinstance(s, dict) and s.get('id') == spell['id']), None)
                if now is not None and spell_runes(now) != spell_runes(spell) + 1:
                    t['faults'].append('spell %s holds %s runes after the socket, expected %d' % (
                        spell.get('name') or spell['id'], spell_runes(now), spell_runes(spell) + 1))
                else:
                    t['runes'] += 1
        else:
            t['notes'].append('no spell with a free support socket')
    return Result(key, name, cls, *craft_found_verdict(t))


def chase_pick(rep):
    """the piece `!tester found` ranks first: the row of `pieces` that is the answer's `best` (the chase score knows sets, uniques and jewelry),
    or None when nothing beats what is worn"""
    best = (rep or {}).get('best')
    return next((p for p in (rep or {}).get('pieces') or [] if p.get('i') == best), None) if best is not None else None


def chase_kind(p):
    return 'a set piece (%s)' % p['set'] if p.get('set') else 'a unique' if p.get('unique') else 'a jewel' if p.get('jewelry') else 'a better piece'


def gear_chase_verdict(p, a, b):
    """(status, text) for the wear of piece p: a / b the answers of `!tester found` before and after"""
    if not isinstance(b, dict):
        return SKIP, 'no answer to !tester found after the wear'
    slot = p.get('s')
    wn = next((w for w in b.get('worn') or [] if w.get('s') == slot), None)
    wb = next((w for w in a.get('worn') or [] if w.get('s') == slot), None)
    still = next((q for q in b.get('pieces') or [] if q.get('id') == p.get('id') and q.get('i') == p.get('i')), None)
    if still is not None and wn == wb:
        return SKIP, 'the server kept %s in the bag (a level or class rule: not a fault)' % chase_kind(p)
    if wn is None:
        return FAIL, 'the slot %s is empty after %s was moved there' % (slot, chase_kind(p))
    if p.get('set') and (b.get('sets') or {}).get(p['set'], 0) < (a.get('sets') or {}).get(p['set'], 0):
        return FAIL, 'the worn pieces of the set %s fell from %s to %s after one was worn' % (
            p['set'], (a.get('sets') or {}).get(p['set'], 0), (b.get('sets') or {}).get(p['set'], 0))
    return PASS, 'wore %s (chase %s, score %s over %s)%s' % (
        chase_kind(p), p.get('chase'), p.get('sc'), (wb or {}).get('sc', 0),
        ', the set counts %s' % (b.get('sets') or {}).get(p['set']) if p.get('set') else '')


async def check_gear_chase(io, name, cls, level):
    """the piece whose score knows sets, uniques and jewelry beats the worn one: wear it as a person drags it onto the paper doll"""
    key = 'gear_chase'
    a, why = await found_look(io)
    if a is None:
        return Result(key, name, cls, SKIP, why)
    p = chase_pick(a)
    if p is None:
        return Result(key, name, cls, SKIP, 'no piece in the backpack beats what the bot wears (%d piece(s) looked at)' % len(a.get('pieces') or []))
    await io.wear(p['i'], p['cid'], p['s'])
    await io.sleep(1.5)
    b, _ = await found_look(io)
    status, text = gear_chase_verdict(p, a, b)
    return Result(key, name, cls, status, text)


# the daily chores of a character, each played in its window to a result the window shows. A tester is on no season board and gets no chest from the
# pool (the server's rules, tested in Lua); here is the bot's own side: what its windows show and what its requests do.
def faction_rep_min(path=None):
    """the lowest reputation a faction can show: factions_config.lua `rep.min` (O832: reputation below 0 is a rank of the design, Hostile and
    Wary, reached by the rivalry loss of a gain of the rival faction down to rivalry.floor), -6000 when the file cannot be read"""
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos', 'factions_config.lua')
    try:
        with open(path, encoding='utf-8') as fh:
            m = re.search(r'\brep\s*=\s*\{[^}]*\bmin\s*=\s*(-?\d+)', fh.read())
    except OSError:
        m = None
    return int(m.group(1)) if m else -6000


FACTION_REP_MIN = faction_rep_min()


def faction_verdict(a, b, turned):
    """(status, text) from the faction windows before (a) and after (b) a turn-in of `turned` = (faction key, tokens held) or None"""
    fa = (a or {}).get('factions') or []
    if not fa:
        return SKIP, 'the faction window listed no faction'
    contracts = (a or {}).get('contracts') or []
    for f in fa:
        if f.get('rep') is not None and int(f['rep']) < FACTION_REP_MIN:
            return FAIL, 'faction %s shows %s reputation, below the floor %d of factions_config.lua' % (f.get('k'), f['rep'], FACTION_REP_MIN)
    for c in contracts:
        if int(c.get('p') or 0) > int(c.get('n') or 0) > 0:
            return FAIL, 'contract %s shows %s of %s' % (c.get('key'), c.get('p'), c.get('n'))
    if turned:
        k, held = turned
        fb = next((f for f in (b or {}).get('factions') or [] if f.get('k') == k), None)
        fo = next((f for f in fa if f.get('k') == k), None)
        if fb is None or fo is None:
            return SKIP, 'no answer after the turn-in'
        if int(fb.get('tok') or 0) >= held:
            return FAIL, 'the %s tokens were not taken by the turn-in (%s held before, %s after)' % (k, held, fb.get('tok'))
        if int(fb.get('rep') or 0) <= int(fo.get('rep') or 0) and int(fb.get('wk') or 0) < int(fb.get('wc') or 0):
            return FAIL, 'the turn-in of %s tokens to %s gave no reputation (%s -> %s)' % (held, k, fo.get('rep'), fb.get('rep'))
        return PASS, '%s tokens of %s turned in: reputation %s -> %s, rank %s; %d contract(s) listed' % (
            held, k, fo.get('rep'), fb.get('rep'), fb.get('rn'), len(contracts))
    return PASS, 'the faction window lists %d factions and %d contract(s); nothing to turn in yet' % (len(fa), len(contracts))


async def check_chore_faction(io, name, cls, level):
    """the reputation window: factions, ranks, contracts; the tokens the bot holds are turned in and the reputation must rise"""
    key = 'chore_faction'
    reply = await io.request('factions', 'open', {}, ('state',), ANSWER)
    a = (reply or {}).get('data') if isinstance(reply, dict) else None
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no state in the faction window (not open at this level, or no answer)')
    turned = next(((f['k'], int(f['tok'])) for f in a.get('factions') or [] if int(f.get('tok') or 0) > 0 and f.get('k')), None)
    b = a
    try:
        if turned:
            await io.request('factions', 'turnin', {'f': turned[0]}, ('state',), ANSWER)
            await io.sleep(1.0)
            again = await io.request('factions', 'open', {'f': turned[0]}, ('state',), ANSWER)
            b = (again or {}).get('data') if isinstance(again, dict) else None
    finally:
        await io.request('factions', 'close', {}, [], ANSWER)
    status, text = faction_verdict(a, b, turned)
    return Result(key, name, cls, status, text)


def pass_claimable(st):
    """the free tiers a character has reached and not claimed, from the season pass state: [tier]"""
    if not isinstance(st, dict) or not (st.get('season') or {}).get('id'):
        return []
    claimed = (st.get('claimed') or ['', ''])[0] or ''
    return [t for t in range(1, int(st.get('tier') or 0) + 1) if t <= len(claimed) and claimed[t - 1] == '0']


def chore_pass_verdict(a, b):
    """(status, text) from the season pass state before (a) and after (b) a claimAll"""
    if not isinstance(a, dict) or not (a.get('season') or {}).get('id'):
        return SKIP, 'no season pass runs (or the character is under its level)'
    todo = pass_claimable(a)
    if not todo:
        return PASS, 'tier %s reached, every free tier claimed (the window answered, nothing to claim yet)' % a.get('tier')
    if not isinstance(b, dict) or not (b.get('season') or {}).get('id'):
        return SKIP, 'no state after the claim'
    left = pass_claimable(b)
    if len(left) >= len(todo):
        return FAIL, 'claimAll left %d of %d reachable free tier(s) unclaimed' % (len(left), len(todo))
    return PASS, 'claimed %d free tier(s) of %d reachable (tier %s)' % (len(todo) - len(left), len(todo), a.get('tier'))


async def check_chore_pass(io, name, cls, level):
    """the season pass: open, claim what the tier reached holds, read it back; the seasonal journey is a season character's (a tester walks none)"""
    key = 'chore_pass'
    reply = await io.request('seasonPass', 'open', {}, ('state',), ANSWER)
    a = (reply or {}).get('data') if isinstance(reply, dict) else None
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no state in the season pass window (below its level, or no answer)')
    b = a
    if pass_claimable(a):
        await io.request('seasonPass', 'claimAll', {}, ('state',), ANSWER)
        await io.sleep(1.0)
        again = await io.request('seasonPass', 'open', {}, ('state',), ANSWER)
        b = (again or {}).get('data') if isinstance(again, dict) else None
    status, text = chore_pass_verdict(a, b)
    return Result(key, name, cls, status, text)


def explode_verdict(run, mid, end, answer):
    """(status, text) for the loot explosion (O669, loot_explosion.lua). run = the `!tester explode run` answer, mid = `explode state` after the loot
    landed, end = `explode state` after Loot all (opcode 230), answer = the `lootall` answer {n, f, s}. FAIL: loot stuck in the bag, past ring 2, owned by
    another, a stranger not refused, Loot all leaving loot of the bot's behind (when it all fitted). SKIP: the helper or the rule is off or refused"""
    if not isinstance(run, dict):
        return SKIP, 'no answer to !tester explode (old helper file)'
    if run.get('err'):
        return SKIP, str(run['err'])[:100]
    if not isinstance(mid, dict) or not isinstance(end, dict):
        return SKIP, 'no state after the explosion'
    if int(mid.get('loose') or 0) < 1:
        return FAIL, 'the loot of a kill did not land on the ground: %s items, none loose, %s left in the bag' % (run.get('items'), mid.get('bagItems'))
    # O869 (the lean loot chain): what the loot filter does not send flying stays in the bag; the run says how many (`stays`, live run 2026-12-10: the
    # gold and the potions of the test bag, 4 of 6)
    stays = int(run.get('stays') or 0)
    if int(mid.get('bagItems') or 0) > stays:
        return FAIL, '%s items stayed in the bag after the flight, the loot filter keeps %d (a cap of 14 and a free place: the rest must lie around)' % (
            mid.get('bagItems'), stays)
    if int(mid.get('maxRing') or 0) > 2:
        return FAIL, 'loot landed %s tiles from the death tile (the radius is 2)' % mid.get('maxRing')
    if int(mid.get('foreign') or 0) > 0:
        return FAIL, '%s loose items belong to another player than the killer' % mid.get('foreign')
    if int(mid.get('mine') or 0) != int(mid.get('loose') or 0):
        return FAIL, 'only %s of %s loose items are the killer\'s' % (mid.get('mine'), mid.get('loose'))
    if mid.get('strangerRefused') is not True:
        return FAIL, 'a stranger may take the killer\'s loot before the owner time ran out'
    if mid.get('ownerAllowed') is not True:
        return FAIL, 'the killer may not take their own loot'
    if int(mid.get('strict') or 0) > int(mid.get('loose') or 0):
        return FAIL, 'more strict items than loose ones'
    if not isinstance(answer, dict) or not isinstance(answer.get('data'), dict):
        return SKIP, 'the loot landed (%s items on %s tiles); no answer to Loot all' % (mid.get('loose'), mid.get('tiles'))
    got = answer['data']
    if int(got.get('f') or 0) > 0:
        return SKIP, 'the loot landed; Loot all took %s, %s did not fit (a full backpack)' % (got.get('n'), got.get('f'))
    if int(got.get('n') or 0) < 1:
        return FAIL, 'Loot all took nothing of %s loose items of the killer\'s' % mid.get('loose')
    if int(end.get('mine') or 0) > 0:
        return FAIL, 'Loot all took %s but %s items of the bot\'s lie there still' % (got.get('n'), end.get('mine'))
    return PASS, '%s items on %s tiles (ring %s at most), owned by the killer, a stranger refused; Loot all took %s' % (
        mid.get('loose'), mid.get('tiles'), mid.get('maxRing'), got.get('n'))


async def explode_run(io):
    """`!tester explode run`; a bot that stands in a protection zone (the temple, where the closed checks leave it) has no free tile for the loot: the rule
    keeps the loot out of a protection zone, so the bot goes to its hunt first and asks again (live run O671: 3 of 3 bots were in the temple)"""
    await io.helper('bag wipe', 'bag', 8.0)   # room in the backpack: Loot all and a drag onto it need some (the bots' bags are full most of the time)
    await io.helper('town', 'town', 6.0)      # the temple: no fight, no autoloot of its own; the run steps out of the protection zone onto open ground
    await io.sleep(1.5)
    run = await io.helper('explode run', 'explode', ANSWER)
    if isinstance(run, dict) and 'not exploded' in str(run.get('err') or ''):
        await io.go('hunt')
        for _ in range(3):   # the walk or the teleport to the hunt takes a few seconds: ask again until the bot stands in the open
            await io.sleep(SETTLE)
            run = await io.helper('explode run', 'explode', ANSWER)
            if not (isinstance(run, dict) and 'not exploded' in str(run.get('err') or '')):
                break
    return run


async def check_loot_explosion(io, name, cls, level):
    """the loot of a kill flies out onto the ground around it, owned by the killer; Loot all picks it up (O669). A loot bag of the bot's own (TEST ONLY)"""
    key = 'loot_explosion'
    run = await explode_run(io)
    if not isinstance(run, dict) or run.get('err'):
        return Result(key, name, cls, *explode_verdict(run, None, None, None))
    await io.sleep(3.0)   # the last item leaves after 14 x 80 ms and flies at most 200 ms
    mid = await io.helper('explode state', 'explode', ANSWER)
    answer = await io.request('groundLoot', 'lootall', {}, ('lootall',), ANSWER)
    await io.sleep(1.0)
    end = await io.helper('explode state', 'explode', ANSWER)
    return Result(key, name, cls, *explode_verdict(run, mid, end, answer))


TAKEN = ('pouch', 'backpack')


def loot_pouch_verdict(pouch, rarity):
    """(status, text) for O749 (owner 2026-11-24, "Híbrido") and O869 (the lean loot chain): the autoloot takes only the basics, the best drops always fly.
    pouch / rarity = the answers of `!tester explode pouch` (a real kill with a Loot Bag carried, default rules and routes: Rare explodes) and
    `!tester explode rarity` (the loot filter's Rare row set to Autoloot): {leg, rare, com: 'ground' | 'pouch' | 'backpack' | 'bag' | 'ground_other' |
    None, pouch, pouchFree, bpFree, rareRoute, err}.
    FAIL: the Legendary was taken by an auto step (pouch or backpack), the Loot Bag left the Common while it had room, the default routes did not let the
    Rare fly, the Rare row on Autoloot left the Rare while the backpack had room. SKIP: a helper or kill problem, the Legendary still in the bag (a cap)"""
    parts = []
    for label, a in (('pouch', pouch), ('rarity', rarity)):
        if not isinstance(a, dict):
            return SKIP, 'no answer to !tester explode %s (helper before v45)' % label
        if a.get('err'):
            return SKIP, '%s: %s' % (label, str(a['err'])[:100])
        if a.get('leg') in TAKEN:
            return FAIL, '%s: the Legendary went into the %s: an auto step took a drop that must fly (O749)' % (label, a['leg'])
        if a.get('leg') != 'ground':
            return SKIP, '%s: the Legendary did not fly (%s: a cap, an instance or no free tile kept it)' % (label, a.get('leg') or 'not found')
    if not pouch.get('pouch'):
        return SKIP, 'pouch: the bot carried no Loot Bag during the kill'
    if pouch.get('com') not in TAKEN:
        if int(pouch.get('pouchFree') or 0) > 0:
            return FAIL, 'pouch: the Loot Bag (default rules, %s slots free) left the Common sword (%s)' % (pouch.get('pouchFree'), pouch.get('com') or 'not found')
        return SKIP, 'pouch: the Loot Bag is full'
    parts.append('Loot Bag carried: the Legendary flew, the Common went to the %s' % pouch['com'])
    if pouch.get('rareRoute') == 'explode' and pouch.get('rare') in TAKEN:
        return FAIL, 'pouch: the default routes say the Rare explodes, but it went into the %s (O869)' % pouch['rare']
    if rarity.get('rareRoute') not in (None, 'loot'):
        return SKIP, 'rarity: the Rare row was not on Autoloot during the kill (%s)' % rarity.get('rareRoute')
    if rarity.get('rare') not in TAKEN:
        if int(rarity.get('bpFree') or 0) > 0:
            return FAIL, 'rarity: the Rare row on Autoloot left the Rare sword (%s) with room in the backpack' % (rarity.get('rare') or 'not found')
        return SKIP, 'rarity: the backpack is full'
    parts.append('Rare row on Autoloot: the Legendary flew, the Rare went to the %s' % rarity['rare'])
    return PASS, '; '.join(parts)


async def check_loot_explosion_pouch(io, name, cls, level):
    """O749: a real kill with three marked swords (TEST ONLY helper): with the Loot Bag carried and with the Rarity Autoloot on, the Legendary flies with the
    explosion and the basics go to the pouch or the backpack"""
    key = 'loot_explosion_pouch'
    await io.helper('bag wipe', 'bag', 8.0)   # room in the backpack for the Rarity Autoloot's Rare and the Loot Bag the helper makes
    await io.go('hunt')                       # open ground: the explosion keeps loot out of a protection zone
    await io.sleep(SETTLE)
    pouch = await io.helper('explode pouch', 'explode', 15.0)   # the kill, then 3.5 s of flight: the answer comes 5-10 s later
    await io.sleep(1.0)
    rarity = await io.helper('explode rarity', 'explode', 15.0)
    return Result(key, name, cls, *loot_pouch_verdict(pouch, rarity))


LOOT_REFUSAL = 'belongs to someone else'   # the words of loot_explosion.lua `onMoveItem`: "That loot belongs to someone else for 42 more seconds."


def loot_stranger_verdict(t):
    """(status, text) for the loot explosion's ownership with two bots (O671). t: items (the owner's loose items after the flight), refusal (the server's
    line to the stranger's drag, or None), stranger_lines / owner_lines / party_lines (the text lines after each drag), stranger_after / owner_after /
    party_after (loose items of the owner left after each drag), party (a party of the two formed). FAIL only on what the loot rule did: the stranger took
    the loot, the owner or a party member was told it is someone else's. A drag that did nothing and heard nothing of the rule (a path blocked, a
    monster in the way, a full backpack) is a SKIP with what the server said."""
    if not t.get('items'):
        return SKIP, t.get('why') or 'no loot lay on the ground to drag'
    n = int(t['items'])

    def said(key):
        return ' | '.join(str(l)[:60] for l in (t.get(key) or [])[:3]) or 'nothing'

    def refused(key):
        return any(LOOT_REFUSAL in str(l) for l in t.get(key) or [])
    after = t.get('stranger_after')
    if after is None:
        return SKIP, 'no state after the stranger\'s drag'
    if int(after) < n:
        return FAIL, 'a stranger dragged the owner\'s loot into its backpack before the owner time ran out (%s of %s items left)' % (after, n)
    if not t.get('refusal'):
        return SKIP, 'the stranger\'s drag did not reach the rule (no "%s" line; the server said: %s)' % (LOOT_REFUSAL, said('stranger_lines'))
    owner = t.get('owner_after')
    if owner is None:
        return SKIP, 'the stranger was refused (%s); no state after the owner\'s drag' % t['refusal'][:60]
    if int(owner) >= int(after):
        if refused('owner_lines'):
            return FAIL, 'the owner was told its own loot belongs to someone else (%s)' % said('owner_lines')
        return SKIP, 'the stranger was refused; the owner\'s drag took nothing (%s items before, %s after; the server said: %s)' % (after, owner, said('owner_lines'))
    text = 'stranger refused ("%s"), owner took 1 of %s' % (t['refusal'][:60], n)
    if t.get('party'):
        pa = t.get('party_after')
        if pa is None:
            return SKIP, text + '; no state after the party member\'s drag'
        if int(pa) >= int(owner):
            if refused('party_lines'):
                return FAIL, 'a member of the owner\'s party was told the loot belongs to someone else (%s)' % said('party_lines')
            return SKIP, text + '; the party member\'s drag took nothing (the server said: %s)' % said('party_lines')
        text += ', a party member took 1'
    else:
        text += '; no party formed (the party rule was not read)'
    return PASS, text


async def loot_stranger_open_bags(io, name, other):
    """both bots have their backpack open as container 0, the target of a drag onto the first slot (a drag onto a container that is not open is dropped by the
    server with no word). `found` says whether it is open (`bagOpen`, O662): up to three tries each"""
    for who in (name, other):
        for _ in range(3):
            f = await (io.helper('found', 'found', ANSWER) if who == name else io.helper_of(who, 'found', 'found', ANSWER))
            if not isinstance(f, dict) or f.get('bagOpen'):
                break
            await (io.open_bag(f.get('bagClientId')) if who == name else io.open_bag_of(who, f.get('bagClientId')))
            await io.sleep(1.0)


def loot_rows(state, near=None):
    """the owner's loose items a drag can name: tile, client id, place in the tile's stack, count. `near` (x, y): the ones beside that tile first (a bot
    that has no way to an item the server cannot walk to says "There is no way.": the item next to it needs no walk)"""
    rows = [r for r in (state or {}).get('list') or [] if r.get('mine') and r.get('cid')]
    if near:
        rows.sort(key=lambda r: max(abs(int(r['x']) - int(near[0])), abs(int(r['y']) - int(near[1]))))
    return rows


async def check_loot_stranger(io, name, cls, level):
    """the loot explosion with two bots (O671): the owner's loot is dragged by a stranger (refused, with the server's words), by the owner and by a party
    member (taken), the packets a client sends. The second bot is moved next to the loot by the helper (`explode join`): TEST ONLY, testers only"""
    key = 'loot_stranger'
    other = await io.partner()
    if not other:
        return Result(key, name, cls, SKIP, 'no free bot in game (none online, or all in another party check)')
    t = {'items': 0, 'refusal': None, 'party': False}
    io.raid_mode([name, other], True, keep_flee=True)   # both stand still: a bot that wanders off walks the loot out of its own reach
    try:
        run = await explode_run(io)
        if not isinstance(run, dict) or run.get('err'):
            return Result(key, name, cls, SKIP, str((run or {}).get('err') or 'no answer to !tester explode')[:100])
        await io.sleep(3.0)
        mid = await io.helper('explode state', 'explode', ANSWER)
        rows = loot_rows(mid)
        if not rows or int((mid or {}).get('mine') or 0) < 3:
            t['why'] = 'the loot did not land (%s of the owner\'s items on the ground)' % ((mid or {}).get('mine'),)
            return Result(key, name, cls, *loot_stranger_verdict(t))
        t['items'] = int(mid.get('mine') or 0)
        joined = await io.helper_of(other, 'explode join %s' % name, 'explode', ANSWER)
        if not isinstance(joined, dict) or joined.get('err'):
            return Result(key, name, cls, SKIP, 'the second bot could not stand beside the loot: %s' % str((joined or {}).get('err') or 'no answer')[:80])
        await loot_stranger_open_bags(io, name, other)
        rows = loot_rows(mid, (joined.get('x'), joined.get('y')))
        r1 = rows[0]
        lines = await io.drag_of(other, (r1['x'], r1['y'], r1['z']), r1['cid'], r1['sp'], count=int(r1.get('n') or 1), wait=6.0, until_text=LOOT_REFUSAL)
        t['refusal'] = next((l for l in lines or [] if LOOT_REFUSAL in str(l)), None)
        t['stranger_lines'] = list(lines or [])
        state = await io.helper('explode state', 'explode', ANSWER)
        t['stranger_after'] = int((state or {}).get('mine') or 0)
        at = ((state or {}).get('at') or {})
        rows = loot_rows(state, (at.get('x'), at.get('y')) if at else None)
        if rows:
            r2 = rows[0]
            got = await io.drag_of(name, (r2['x'], r2['y'], r2['z']), r2['cid'], r2['sp'], count=int(r2.get('n') or 1), wait=3.0, until_text=LOOT_REFUSAL)
            state = await io.helper('explode state', 'explode', ANSWER)
            t['owner_after'] = int((state or {}).get('mine') or 0)
            t['owner_lines'] = list(got or [])
        if t.get('owner_after') is not None and t['owner_after'] < t['stranger_after']:
            if await io.party('form', other):
                await io.sleep(SETTLE)
                p = await io.helper('party', 'party', ANSWER)
                t['party'] = bool(isinstance(p, dict) and int(p.get('size') or 0) >= 2)
                rows = loot_rows(state, (joined.get('x'), joined.get('y')))
                if t['party'] and rows:
                    r3 = rows[0]
                    t['party_lines'] = list(await io.drag_of(other, (r3['x'], r3['y'], r3['z']), r3['cid'], r3['sp'], count=int(r3.get('n') or 1), wait=3.0, until_text=LOOT_REFUSAL) or [])
                    t['party_after'] = int(((await io.helper('explode state', 'explode', ANSWER)) or {}).get('mine') or 0)
                await io.party('leave', other)
        return Result(key, name, cls, *loot_stranger_verdict(t))
    finally:
        await io.request('groundLoot', 'lootall', {}, ('lootall',), ANSWER)   # what is left of the owner's loot
        io.raid_mode([name, other], False)
        free = getattr(io, 'release_partner', None)   # the two names are free for the next party check
        if free is not None:
            free(name, other)


# ------------------------------------------------------------------------------------------------ the loot burst on the wire (O678)
# O677 gave the loot explosion a client animation: a client that says `burst {on = 1}` (opcode 230) gets ONE `explode` message per kill with every flight
# (client id, count, landing tile, start delay, flight, beam group) and none of the stock effects; every other player who sees the tile keeps the stock
# distance effects, the landing sparkles and the poff. The check proves it against the packets of a real server: two bots (the owner and a stranger that
# stands beside it), the owner's `explode run` three times (capability on, capability off, and with a set piece lying among the loot / in the bag).
BURST_BOX_X = 11          # the tap's box: a little over the view of the client (9 tiles each way, 7 up and down)
BURST_BOX_Y = 9
BURST_TOL = 0.10          # seconds: a landing or a launch within this of the message's own numbers (start delay + flight)
BURST_LAG_MAX = 0.5       # seconds: the largest common lag of the landings (O832: with 150 bots in one process the bot reads a message late and a busy
                          # dispatcher runs the landing events late; the flights keep their spacing, so the rows are held to the message's numbers
                          # plus one lag common to the burst, a row on its own off by more than BURST_TOL is still a bug)
BURST_MAX_ROWS = 14       # loot_explosion_config.lua maxItems
BURST_POFF = 3            # CONST_ME_POFF (loot_explosion_config.lua burst = "ME_POFF")
BURST_ANIS = (4, 5, 10)   # the stock loot missiles: CONST_ANI_FIRE, CONST_ANI_ENERGY, CONST_ANI_SMALLSTONE (loot_explosion_config.lua missiles); a bot's own arrows
                          # and spell shots fly from the death tile too (the owner stands on it)


def burst_rows(msg):
    """the flight rows of an explode message payload, or []"""
    rows = (msg or {}).get('f') if isinstance(msg, dict) else None
    return [r for r in rows or [] if isinstance(r, dict) and isinstance(r.get('to'), (list, tuple)) and len(r['to']) == 3]


def burst_lag(rows, t0, events, origin):
    """the lag common to the landings of one burst in seconds, 0 to BURST_LAG_MAX: the median over the rows of the nearest item packet on the row's
    tile (or the death tile) from BURST_TOL before its due time to BURST_LAG_MAX after it, minus the due time (O832)"""
    offs = []
    for r in rows:
        due = t0 + (int(r.get('d') or 0) + int(r.get('fl') or 0)) / 1000.0
        tiles = {tuple(int(v) for v in r['to']), tuple(int(v) for v in origin)}
        near = [e[0] - due for e in events if e[1] == 'item' and tuple(e[2]) in tiles and -BURST_TOL <= e[0] - due <= BURST_LAG_MAX + BURST_TOL]
        if near:
            offs.append(min(near, key=abs))
    if not offs:
        return 0.0
    offs.sort()
    mid = offs[len(offs) // 2] if len(offs) % 2 else (offs[len(offs) // 2 - 1] + offs[len(offs) // 2]) / 2.0
    return min(max(mid, 0.0), BURST_LAG_MAX)


def burst_landings(rows, t0, events, origin):
    """the rows of one explode message (read at the monotonic time t0) against the item packets the bot read: -> (matched, missing, ids, worst, lag)
    with lag = burst_lag, matched = rows that have an item packet on their landing tile (or the death tile: a landing falls back to it) within
    BURST_TOL of t0 + lag + (start delay + flight) / 1000, missing = the client ids of the rows with none, ids = matched rows whose client id was in no
    packet of that window, worst = the largest deviation in seconds of the nearest packet of a matched row"""
    matched, missing, ids, worst = 0, [], 0, 0.0
    lag = burst_lag(rows, t0, events, origin)
    for r in rows:
        due = t0 + lag + (int(r.get('d') or 0) + int(r.get('fl') or 0)) / 1000.0
        tiles = {tuple(int(v) for v in r['to']), tuple(int(v) for v in origin)}
        near = [e for e in events if e[1] == 'item' and tuple(e[2]) in tiles and abs(e[0] - due) <= BURST_TOL]
        if not near:
            missing.append(r.get('id'))
            continue
        matched += 1
        worst = max(worst, min(abs(e[0] - due) for e in near))
        if not any(e[3] == int(r.get('id') or 0) for e in near):
            ids += 1
    return matched, missing, ids, worst, lag


def burst_near(a, b, slack=1):
    return max(abs(int(a[0]) - int(b[0])), abs(int(a[1]) - int(b[1]))) <= slack and int(a[2]) == int(b[2])


def burst_flights(events, origin, t0=None):
    """the stock distance effects of the death tile: the 0x85 packets of the loot missiles (BURST_ANIS) whose start lies within one tile of it (the engine's effect centring, src-patch 0060,
    moves the start and the end of some missiles by a tile: the live run of O678 read the stone of a gold or plain item one tile off the death tile), and
    with `t0` those from 0.1 s before to 1.8 s after it (the loot of the next kill of a hunting bot is not this burst's)"""
    out = [e for e in events if e[1] == 'distance' and burst_near(e[2], origin) and e[3][1] in BURST_ANIS]
    if t0 is not None:
        out = [e for e in out if t0 - 0.1 <= e[0] <= t0 + 1.8]
    return sorted(out, key=lambda e: e[0])


def burst_launches(rows, t0, events, origin):
    """the stock distance effects a bystander read against the rows: -> (count, matched, worst). count = the flights of the death tile (burst_flights);
    a row is matched by the first unused flight within BURST_TOL of t0 + the row's start delay / 1000 that ends within one tile of the row's tile. A
    place that other bots' bursts share (the helper puts every bot on the open ground nearest to the temple) has flights of its own, so only the
    pairing with the rows tells this burst's flights apart"""
    flights = burst_flights(events, origin, t0)
    used, matched, worst = set(), 0, 0.0
    for r in sorted(rows, key=lambda r: int(r.get('d') or 0)):
        due = t0 + int(r.get('d') or 0) / 1000.0
        for i, e in enumerate(flights):
            if i not in used and abs(e[0] - due) <= BURST_TOL and burst_near(e[3][0], r['to']):
                used.add(i)
                matched += 1
                worst = max(worst, abs(e[0] - due))
                break
    return len(flights), matched, worst


def burst_set_rows(tiles_msgs):
    """from the `tiles` answers of groundloot.lua: (ground item rows read, ground rows with st, corpse rows read, corpse rows listing a set piece)"""
    items = st_items = corpses = st_corpses = 0
    for data in tiles_msgs:
        for tile in (data or {}).get('t') or []:
            for row in tile.get('i') or []:
                if not isinstance(row, dict):
                    continue
                if row.get('k'):
                    corpses += 1
                    st_corpses += 1 if any(isinstance(i, dict) and i.get('st') for i in row.get('i') or []) else 0
                else:
                    items += 1
                    st_items += 1 if row.get('st') else 0
    return items, st_items, corpses, st_corpses


def loot_burst_verdict(t):
    """(status, text) for the loot burst on a real server. t: origin (x, y, z), on = {msgs [(t0, payload)], a (events of the owner), b (events of the
    stranger or None), b_msgs (explode messages of the stranger or None), ran}, off = {msgs, a, b}, ground = (items, with st, corpses, with st) or None,
    corpse = the same for the bag or None. FAIL: not one message with the capability on, a stock effect for the owner while it is on, a message with
    it off or without it, no stock effect then, rows that do not match the landings or the launches within 100 ms, a set piece with no `st`"""
    on, off = t.get('on') or {}, t.get('off') or {}
    origin = on.get('origin') or t.get('origin')
    if not on.get('msgs') and on.get('ran') is False:
        return SKIP, t.get('why') or 'the loot of the test bag did not fly (a cap, an instance, no free tile)'
    if len(on.get('msgs') or []) != 1:
        return FAIL, 'with burst on the owner read %d explode messages, one per kill is the rule' % len(on.get('msgs') or [])
    t0, payload = on['msgs'][0]
    rows = burst_rows(payload)
    if not rows or len(rows) > BURST_MAX_ROWS:
        return FAIL, 'the explode message has %d flight rows (1 to %d)' % (len(rows), BURST_MAX_ROWS)
    if origin and list(payload.get('o') or []) != list(origin):
        return FAIL, 'the explode message names the death tile %s, the owner stood on %s' % (payload.get('o'), list(origin))
    far = [r for r in rows if max(abs(int(r['to'][0]) - origin[0]), abs(int(r['to'][1]) - origin[1])) > 2 or int(r['to'][2]) != origin[2]]
    if far:
        return FAIL, '%d flight(s) land more than 2 tiles from the death tile' % len(far)
    n_a, hit_a, _ = burst_launches(rows, t0, on.get('a') or [], origin)
    if hit_a * 2 >= len(rows):   # a neighbour's flight can pair with one row by chance; the stock effects of this burst would pair with most of them
        return FAIL, 'the owner draws the burst itself and still read %d stock distance effects of its %d flights' % (hit_a, len(rows))
    if any(e[1] == 'magic' and e[3] == BURST_POFF and tuple(e[2]) == tuple(origin) and abs(e[0] - t0) <= BURST_TOL for e in on.get('a') or []):
        return FAIL, 'the owner draws the burst itself and still read the stock poff on the death tile'
    matched, missing, ids, worst, lag = burst_landings(rows, t0, on.get('a') or [], origin)
    if missing:
        return FAIL, '%d of %d flights have no item landing on their tile within %d ms of start + flight (common lag %d ms, at most %d; ids %s)' % (
            len(missing), len(rows), int(BURST_TOL * 1000), int(round(lag * 1000)), int(BURST_LAG_MAX * 1000), ','.join(str(m) for m in missing[:4]))
    if ids:
        return FAIL, '%d landings carry another client id than the explode row' % ids
    parts = ['one explode message, %d rows, every landing within %d ms (worst %d, common lag %d)' % (
        len(rows), int(BURST_TOL * 1000), int(round(worst * 1000)), int(round(lag * 1000)))]
    if on.get('b') is not None:
        if on.get('b_msgs'):
            return FAIL, 'a stranger who never sent the capability read %d explode messages' % on['b_msgs']
        n, hit, bw = burst_launches(rows, t0, on['b'], origin)
        if hit != len(rows):
            return FAIL, "only %d of %d stock launches fell within %d ms of the row's start delay" % (hit, len(rows), int(BURST_TOL * 1000))
        if not any(e[1] == 'magic' and tuple(e[2]) == tuple(origin) and e[3] == BURST_POFF and abs(e[0] - t0) <= BURST_TOL for e in on['b']):
            return FAIL, 'a stranger read no poff on the death tile'
        parts.append('the stranger got %d stock flights for the %d rows (launch worst %d ms) and the poff, no message' % (n, len(rows), int(bw * 1000)))
    if off:
        if off.get('msgs'):
            return FAIL, 'with burst off the owner read %d explode messages' % len(off['msgs'])
        stock = burst_flights(off.get('a') or [], off.get('origin') or origin, off.get('t0'))
        if len(stock) < len(rows):
            return FAIL, 'with burst off the owner read %d stock distance effects for a burst of %d flights: the loot flew unseen' % (len(stock), len(rows))
        parts.append('burst off: %d stock flights, no message' % len(stock))
    for key, label in (('ground', 'ground'), ('corpse', 'corpse')):
        got = t.get(key)
        if got is None:
            parts.append('no %s rows read' % label)
            continue
        seen, st = (got[0], got[1]) if key == 'ground' else (got[2], got[3])
        if seen < 1:
            parts.append('no %s row read' % label)
        elif st < 1:
            return FAIL, 'a set piece lay among the loot and no %s row carries st (%d rows read)' % (label, seen)
        else:
            parts.append('%s rows: set piece st = 1' % label)
    return PASS, '; '.join(parts)


async def burst_phase(io, name, other, on, origin):
    """the capability set, the taps on, one `explode run` of the owner, the taps off: -> {msgs, a, b, b_msgs, ran, run}"""
    await io.request('groundLoot', 'burst', {'on': 1 if on else 0}, (), ANSWER)
    await io.sleep(0.6)
    box = (origin[0] - BURST_BOX_X, origin[1] - BURST_BOX_Y, origin[0] + BURST_BOX_X, origin[1] + BURST_BOX_Y, origin[2])
    io.tap_of(name, box)
    if other:
        io.tap_of(other, box)
    since = time.monotonic()
    run = await io.helper('explode run', 'explode', ANSWER)
    await io.sleep(4.0)   # the last item leaves after 14 x 80 ms and flies at most 1.5 s
    ran = isinstance(run, dict) and not run.get('err')
    if ran and all(isinstance(run.get(k), int) for k in 'xyz'):
        origin = (run['x'], run['y'], run['z'])   # the tile of the bag: another bot's `explode join` or a step may have moved the owner since the state was read
    out = {'run': run, 'ran': ran, 'a': io.tap_of(name) or [], 't0': since, 'origin': tuple(origin)}
    out['b'] = (io.tap_of(other) or []) if other else None
    # a hunting bot kills on while the check runs: its next kill's message names another death tile, it is not this burst's
    here = list(origin)
    out['msgs'] = [(t, d) for t, d in io.msgs_of(name, 'groundLoot', 'explode', since) if isinstance(d, dict) and list(d.get('o') or []) == here]
    out['b_msgs'] = len([1 for _, d in io.msgs_of(other, 'groundLoot', 'explode', since) if isinstance(d, dict) and list(d.get('o') or []) == here]) if other else None
    return out


async def burst_rows_read(io, name, origin, mode):
    """`explode set` (the set piece among the flying loot) or `explode bag` (it stays in the bag), then a `look` at the tiles round the death tile:
    -> burst_set_rows of the answers, or None when the helper refused"""
    run = await io.helper('explode %s' % mode, 'explode', ANSWER)
    if not isinstance(run, dict) or run.get('err'):
        return None
    if all(isinstance(run.get(k), int) for k in 'xyz'):
        origin = (run['x'], run['y'], run['z'])   # the tile of the bag, wherever the owner was moved to since
    await io.sleep(4.0)
    since = time.monotonic()
    ring = 0 if mode == 'bag' else 2
    tiles = [[origin[0] + dx, origin[1] + dy, origin[2]] for dx in range(-ring, ring + 1) for dy in range(-ring, ring + 1)]
    await io.request('groundLoot', 'look', {'t': tiles}, ('tiles',), ANSWER)
    await io.sleep(1.5)
    return burst_set_rows([d for _, d in io.msgs_of(name, 'groundLoot', 'tiles', since)])


async def check_loot_burst(io, name, cls, level):
    """the loot burst of O677 on the wire: the owner with `burst {on = 1}` reads one explode message whose rows are the landings and no stock effect, a
    stranger beside it reads the stock flights and the poff and no message, the owner with `burst {on = 0}` reads the stock flights; a set piece among the
    loot and in the bag reaches the ground and corpse rows with st (TEST ONLY loot of `!tester explode`)"""
    key = 'loot_burst'
    other = await io.partner()
    names = [name] + ([other] if other else [])
    io.raid_mode(names, True, keep_flee=True)   # both stand still: a bot that wanders off walks out of the tap's box
    t = {}
    try:
        run = await explode_run(io)   # the owner on open ground outside the protection zone
        if not isinstance(run, dict) or run.get('err'):
            return Result(key, name, cls, SKIP, str((run or {}).get('err') or 'no answer to !tester explode')[:100])
        await io.request('groundLoot', 'lootall', {}, ('lootall',), ANSWER)
        state = await io.helper('explode state', 'explode', ANSWER)
        at = (state or {}).get('at') or {}
        if not at:
            return Result(key, name, cls, SKIP, 'no position in the answer of !tester explode state')
        origin = (int(at['x']), int(at['y']), int(at['z']))
        t['origin'] = origin
        if other:
            joined = await io.helper_of(other, 'explode join %s' % name, 'explode', ANSWER)
            if not isinstance(joined, dict) or joined.get('err'):
                other = None   # no stranger beside the loot: the owner's phases still run
        await io.sleep(1.0)
        t['on'] = await burst_phase(io, name, other, True, origin)
        if not t['on']['ran']:
            t['why'] = str((t['on'].get('run') or {}).get('err') or 'no answer')[:100]
        await io.request('groundLoot', 'lootall', {}, ('lootall',), ANSWER)
        t['off'] = await burst_phase(io, name, other, False, origin)
        await io.request('groundLoot', 'lootall', {}, ('lootall',), ANSWER)
        t['ground'] = await burst_rows_read(io, name, origin, 'set')
        await io.request('groundLoot', 'lootall', {}, ('lootall',), ANSWER)
        t['corpse'] = await burst_rows_read(io, name, origin, 'bag')
        status, text = loot_burst_verdict(t)
        return Result(key, name, cls, status, text + ('' if other else '; no stranger beside: the stock flights of a bystander were not read'))
    finally:
        await io.request('groundLoot', 'burst', {'on': 0}, (), ANSWER)
        await io.request('groundLoot', 'lootall', {}, ('lootall',), ANSWER)
        for n in names:
            io.tap_of(n)
        io.raid_mode(names, False)
        free = getattr(io, 'release_partner', None)
        if free is not None and len(names) == 2:
            free(names[0], names[1])


def chests_verdict(week, cache):
    """(status, text) from the Weekly Chest state and the Ember Cache state. A tester never gets the Weekly Chest (the pool is the players'): the
    window opens and shows nothing given and no chest count; the Ember Cache is the bot's own and its book must answer"""
    if not isinstance(week, dict):
        return SKIP, 'no state in the Weekly Chest window'
    if (week.get('chest') or {}).get('given') or int(week.get('chests') or 0) > 0:
        return FAIL, "a tester has a Weekly Chest (given %s, %s opened): the reward pool is the players'" % (
            (week.get('chest') or {}).get('given'), week.get('chests'))
    if int(week.get('got') or 0) > 0:
        return FAIL, 'a tester has %s activities marked in the Weekly Chest' % week.get('got')
    if not isinstance(cache, dict):
        return SKIP, 'the Weekly Chest gave a tester nothing, as it must; no state in the Ember Cache window'
    return PASS, 'Weekly Chest: nothing for a tester (0 of %s activities); Ember Cache window answered (week %s)' % (week.get('need'), cache.get('week'))


async def check_chore_chests(io, name, cls, level):
    key = 'chore_chests'
    try:
        w = await io.request('weeklyChest', 'open', {}, ('state',), ANSWER)
        c = await io.request('emberCache', 'open', {}, ('state',), ANSWER)
    finally:
        await io.request('weeklyChest', 'close', {}, [], ANSWER)
        await io.request('emberCache', 'close', {}, [], ANSWER)
    status, text = chests_verdict((w or {}).get('data') if isinstance(w, dict) else None, (c or {}).get('data') if isinstance(c, dict) else None)
    return Result(key, name, cls, status, text)


def candle_pick(st, level):
    """the offer a person buys with its candlemarks: the cheapest item offer it can pay, has the level for, and has not used up this week"""
    if not isinstance(st, dict):
        return None
    bal = int(st.get('balance') or 0)
    cands = [o for o in st.get('offers') or [] if o.get('kind') == 'item' and not o.get('own') and 0 < int(o.get('p') or 0) <= bal
             and int(o.get('l') or 0) <= int(level or 0) and (int(o.get('w') or 0) == 0 or int(o.get('u') or 0) < int(o.get('w') or 0))]
    cands.sort(key=lambda o: (int(o['p']), str(o.get('k'))))
    return cands[0] if cands else None


def candle_verdict(offer, a, b, res):
    """(status, text) for a purchase: the balance must fall by the price and the window says it worked"""
    d = (res or {}).get('data') if isinstance(res, dict) else None
    if res is None:
        return SKIP, 'no answer to the Candlemarks purchase'
    if isinstance(d, dict) and d.get('ok') is False:
        return SKIP, 'the shop refused %s: %s' % (offer.get('k'), str(d.get('text'))[:60])
    if not isinstance(b, dict):
        return SKIP, 'no state after the purchase'
    spent = int(a.get('balance') or 0) - int(b.get('balance') or 0)
    if spent != int(offer['p']):
        return FAIL, 'bought %s for %s candlemarks and the balance fell by %s (%s -> %s)' % (offer.get('k'), offer['p'], spent, a.get('balance'), b.get('balance'))
    return PASS, 'bought %s for %s candlemarks, balance %s -> %s' % (offer.get('k'), offer['p'], a.get('balance'), b.get('balance'))


async def chore_walk(io, name, npc, near=CHORE_NEAR):
    """on foot to an NPC for a shop window; (None, fallbacks) or (the reason, [])
    O656: a talk (hi, a keyword, a trade by words) needs `near` 1: in the hub the nearest NPC answers a greeting (chaos_npc_focus.lua), and 3 tiles
    away it was Mordecai or Cassian, not the Oracle, the Archivist or the Broker"""
    how, got, note = await walk_to_place(io, {'name': name, 'lead': True}, 'npc ' + npc, None, near)
    if how not in ('foot', 'helper'):
        return how[:110], []
    return None, [note] if note else []


async def check_chore_candlemarks(io, name, cls, level):
    """Osric the Chandler: the window, the cheapest item offer the bot can pay (the candlemarks come from time online: a new bot may have none)"""
    key = 'chore_candlemarks'
    why, fallbacks = await chore_walk(io, name, 'Osric the Chandler')
    if why:
        return Result(key, name, cls, SKIP, why)
    try:
        reply = await io.request('candlemarks', 'open', {}, ('state',), ANSWER)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(a, dict):
            return Result(key, name, cls, SKIP, 'no state in the Candlemarks window', fallbacks)
        offer = candle_pick(a, level)
        if offer is None:
            return Result(key, name, cls, PASS if a.get('offers') else SKIP,
                          'the shop lists %d offer(s); the balance of %s buys none (the marks come with time online)' % (
                              len(a.get('offers') or []), a.get('balance')), fallbacks)
        res = await io.request('candlemarks', 'buy', {'k': offer['k']}, ('result',), ANSWER)
        await io.sleep(1.0)
        again = await io.request('candlemarks', 'open', {}, ('state',), ANSWER)
        status, text = candle_verdict(offer, a, (again or {}).get('data') if isinstance(again, dict) else None, res)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.request('candlemarks', 'close', {}, [], ANSWER)


def gamble_pick(st):
    """the cheapest unsold piece of the Gambler's stock the bot can pay: the row of `items`, or None"""
    if not isinstance(st, dict):
        return None
    money = int(st.get('money') or 0)
    rows = [e for e in st.get('items') or [] if not e.get('sold') and 0 < int(e.get('p') or 0) <= money]
    rows.sort(key=lambda e: (int(e['p']), int(e.get('i') or 0)))
    return rows[0] if rows else None


def gamble_held(reply, iid):
    """the copies of server item iid a `!tester count ID` answer reports (worn and in every bag the character carries), or None"""
    if not isinstance(reply, dict) or reply.get('err') or iid is None:
        return None
    for e in reply.get('n') or []:
        if isinstance(e, dict) and str(e.get('id')) == str(iid):
            return int(e.get('n') or 0)
    return None


INBOX_WORDS = ('inbox', 'caixa de entrada')


def gamble_inbox(reply):
    """true when the Gambler's `result` says the piece went to the inbox (a full backpack or no capacity)"""
    d = (reply or {}).get('data') if isinstance(reply, dict) else None
    text = str((d or {}).get('text') or '').lower() if isinstance(d, dict) else ''
    return any(w in text for w in INBOX_WORDS)


async def gamble_count(io, row):
    """O821: the copies of the stock row's item the character holds (`!tester count ID`), or None"""
    iid = row.get('id')
    if iid is None:
        return None
    return gamble_held(await io.helper('count %s' % iid, 'count', HELPER_WAIT), iid)


def gamble_verdict(row, a, b, held_before, held_after, bought=None):
    """(status, text) for a purchase: the money falls by the price, the row is marked sold, the character holds one more copy of the
    item (O821: counted by its server id, worn or in any bag; the backpack's used slots proved nothing: the gold paid leaves coin
    stacks, an empty slot of the body takes the piece, and `!tester bag` tops up the supplies) or the Gambler said it went to the inbox"""
    if not isinstance(b, dict):
        return SKIP, 'no state after the purchase'
    spent = int(a.get('money') or 0) - int(b.get('money') or 0)
    if spent != int(row['p']):
        return FAIL, 'bought stock %s for %s gold and the money fell by %s (%s -> %s)' % (row.get('i'), row['p'], spent, a.get('money'), b.get('money'))
    now = next((e for e in b.get('items') or [] if e.get('i') == row.get('i')), None)
    if now is not None and not now.get('sold'):
        return FAIL, 'stock %s was paid for and is not marked sold' % row.get('i')
    if gamble_inbox(bought):
        return PASS, 'bought %s (%s) for %s gold: marked sold, it went to the inbox' % (row.get('n'), row.get('sn'), row['p'])
    if held_before is not None and held_after is not None and held_after <= held_before:
        return FAIL, 'stock %s (%s) was paid for and the character holds no new copy of item %s (%s -> %s) and no inbox was named' % (
            row.get('i'), row.get('n'), row.get('id'), held_before, held_after)
    return PASS, 'bought %s (%s) for %s gold: marked sold, the character holds it' % (row.get('n'), row.get('sn'), row['p'])


async def check_chore_gamble(io, name, cls, level):
    """Mordecai Ashwager, the Gambler: the cheapest sealed piece the bot can pay, bought through the window; the item must be in the bag"""
    key = 'chore_gamble'
    why, fallbacks = await chore_walk(io, name, 'Mordecai Ashwager')
    if why:
        return Result(key, name, cls, SKIP, why)
    try:
        reply = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(a, dict):
            return Result(key, name, cls, SKIP, 'no state in the Gambler window (under its level, or no answer)', fallbacks)
        row = gamble_pick(a)
        if row is None:
            return Result(key, name, cls, SKIP, 'the Gambler has %d piece(s); the bot has %s gold for none' % (len(a.get('items') or []), a.get('money')), fallbacks)
        held0 = await gamble_count(io, row)
        await io.sleep(GAMBLE_GAP)   # O660: the window answers one request in 300 ms (cfg.requestMs): a buy right after the open is dropped, unanswered
        bought = await io.request('gamble', 'buy', {'i': row['i'], 'w': a.get('w'), 'id': row.get('id')}, ('state', 'result'), ANSWER)
        await io.sleep(1.0)
        again = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        held1 = await gamble_count(io, row)
        status, text = gamble_verdict(row, a, (again or {}).get('data') if isinstance(again, dict) else None, held0, held1, bought)
        if status == FAIL and gamble_refused(bought):   # O660: the server said no and charged nothing: a refusal, not a free purchase
            status, text = SKIP, 'the Gambler refused the purchase: %s' % gamble_refusal(bought, None)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.request('gamble', 'close', {}, [], ANSWER)


def trade_verdict(a, b, res):
    """(status, text) from the Professions state before (a) and after (b) `sellAll` at a Material Broker; res: the window's result"""
    if not isinstance(a, dict):
        return SKIP, 'no state in the Professions window'
    held = sum(int(r.get('h') or 0) for r in a.get('demand') or [])
    if held <= 0:
        return SKIP, 'the bot holds no gathered material to sell (the gathering with a pick, sickle, knife or rod is not played: README O653)'
    left = sum(int(r.get('h') or 0) for r in (b or {}).get('demand') or []) if isinstance(b, dict) else None
    d = (res or {}).get('data') if isinstance(res, dict) else None
    if isinstance(d, dict) and d.get('ok') is False:
        return FAIL, 'the Material Broker refused %s material(s): %s' % (held, str(d.get('text'))[:60])
    if left is None:
        return SKIP, 'no state after the sale'
    if left >= held:
        return FAIL, 'sellAll left all %s material(s) unsold' % held
    return PASS, 'sold %s of %s gathered material(s) to the Material Broker' % (held - left, held)


async def check_chore_trade(io, name, cls, level):
    """the Material Broker: sell what the bot gathered (sellAll); the held count of the window must fall"""
    key = 'chore_trade'
    why, fallbacks = await chore_walk(io, name, 'Material Broker')
    if why:
        return Result(key, name, cls, SKIP, why)
    try:
        reply = await io.request('professions', 'open', {}, ('state',), ANSWER)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        res, b = None, None
        if isinstance(a, dict) and sum(int(r.get('h') or 0) for r in a.get('demand') or []) > 0:
            res = await io.request('professions', 'sellAll', {}, ('result',), ANSWER)
            await io.sleep(1.0)
            again = await io.request('professions', 'open', {}, ('state',), ANSWER)
            b = (again or {}).get('data') if isinstance(again, dict) else None
        status, text = trade_verdict(a, b, res)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.request('professions', 'close', {}, [], ANSWER)


def salvage_pick(rep, items):
    """a rolled piece of no use to the bot, from the bench's list: no better than what it wears (chase 0 or less in `!tester found`), not a unique, not
    locked, with a rarity; the first one listed, or None"""
    useless = {str(p['i']) for p in (rep or {}).get('pieces') or [] if int(p.get('chase') or 0) <= 0 and not p.get('unique')}
    for it in items or []:
        if str(it.get('path')) in useless and int(it.get('rarity') or 0) >= 1 and not it.get('unique') and not it.get('locked'):
            return it
    return None


def salvage_verdict(item, a, b, res):
    """(status, text) from the bench state before (a) and after (b) the salvage of `item`; res: the window's result"""
    d = (res or {}).get('data') if isinstance(res, dict) else None
    if res is None:
        return SKIP, 'no answer to the salvage'
    if isinstance(d, dict) and d.get('ok') is False:
        return SKIP, 'the bench refused %s: %s' % (item.get('name'), str(d.get('text'))[:60])
    if not isinstance(b, dict):
        return SKIP, 'no bench state after the salvage'
    n0, n1 = len(a.get('items') or []), len(b.get('items') or [])
    s0, s1 = int((a.get('salvage') or {}).get('shards') or 0), int((b.get('salvage') or {}).get('shards') or 0)
    if n1 != n0 - 1:
        return FAIL, 'salvaged %s and the bench lists %d items, it listed %d before: expected one less' % (item.get('name'), n1, n0)
    if s1 < s0:
        return FAIL, 'salvaged %s and the Rune Shards fell from %d to %d' % (item.get('name'), s0, s1)
    return PASS, 'salvaged %s (rarity %s): the list shrank by one, shards %d -> %d' % (item.get('name'), item.get('rarityName') or item.get('rarity'), s0, s1)


async def check_chore_salvage(io, name, cls, level):
    """what a person does with a rolled piece it will not wear: break it down at the bench (Salvage) for Rune Shards; the item is the bot's own drop"""
    key = 'chore_salvage'
    rep, why = await found_look(io)
    if rep is None:
        return Result(key, name, cls, SKIP, why)
    await io.open_bag(rep.get('bagClientId'))
    reply = await io.request('crafting', 'open', {}, ('state',), ANSWER)
    a = (reply or {}).get('data') if isinstance(reply, dict) else None
    if not isinstance(a, dict) or not (a.get('salvage') or {}).get('installed', True):
        return Result(key, name, cls, SKIP, 'no bench state with a Salvage mode')
    item = salvage_pick(rep, a.get('items'))
    if item is None:
        return Result(key, name, cls, SKIP, 'no rolled piece in the backpack that the bot would not wear (%d piece(s) looked at)' % len(rep.get('pieces') or []))
    sel = await io.request('crafting', 'select', {'path': str(item['path']), 'id': item['id']}, ('state',), ANSWER)
    sig = (((sel or {}).get('data') or {}).get('item') or {}).get('sig')
    res = await io.request('crafting', 'salvage', {'path': str(item['path']), 'id': item['id'], 'sig': sig}, ('result',), ANSWER)
    await io.sleep(1.0)
    again = await io.request('crafting', 'open', {}, ('state',), ANSWER)
    status, text = salvage_verdict(item, a, (again or {}).get('data') if isinstance(again, dict) else None, res)
    return Result(key, name, cls, status, text)
# ---- PvP among the testers (O652)
# The bots fight each other, only inside a PvP place the rules allow (an arena match, a battleground match, the Marches), only another tester: the
# helper's loop aims at a foe the server names (`!tester pvp`, ChaosTesters.pvpFoe) and the server cancels every other hit (testers.lua). The
# checks play it like people: queue, wait for the match, walk to the foe by the engine path, fight with the bot's own rotation, and read what
# the server holds afterwards: no player in the roster, no tester row in the season ratings.
PVP_BUDGET = {'arena': 150.0, 'zone': 100.0, 'bg': 200.0}   # seconds each fight is played at most
PVP_FIGHT_MIN = 45.0     # seconds within reach of a foe with no foe hurt and the match going on: the hits do not land (damage, targets or the guard)
PVP_STEPS = 6
PVP_STUCK = 30.0
PVP_MISSES = 6
PVP_SECTION = {'arena': 'arena', 'bg': 'battleground', 'zone': 'zone'}
BG_QUEUE_WAIT = 150.0    # seconds a bot waits in the battleground queue for a match of testers (10 at least, level 100 and up)
BG_START_WAIT = 90.0     # seconds from the match to the open fight (the 30 s of preparation, the gates)


def pvp_bot(name, lead):
    return {'name': name, 'lead': lead, 'walker': RaidWalker(), 'inside': False}


def pvp_sec(s, kind):
    sec = s.get(PVP_SECTION[kind]) if isinstance(s, dict) else None
    return sec if isinstance(sec, dict) else {}


def pvp_inside(s, kind):
    sec = pvp_sec(s, kind)
    return bool(sec.get('inside') if kind == 'zone' else sec.get('inMatch'))


def pvp_problems(s, kind):
    """[text] for one `!tester pvp` answer: whatever says the fight is not the testers' own, or a tester entered a ranking"""
    out = []
    sec = pvp_sec(s, kind)
    if pvp_inside(s, kind) and int(sec.get('others') or 0) > 0:
        out.append('%s player(s) are in the testers\' %s (it must hold testers only)' % (sec.get('others'), PVP_SECTION[kind]))
    if int(s.get('seasonListed') or 0) > 0:
        out.append('%s tester row(s) in the season ratings (a tester result never enters a season board)' % s.get('seasonListed'))
    if s.get('place') and pvp_inside(s, kind) and s.get('closed') is False:
        out.append('the bots fight inside a PvP place with the closed switch off')
    return out


def pvp_hurt(s, kind):
    """the lowest health percent among the foes the bot sees (None when it sees none)"""
    sec = pvp_sec(s, kind)
    hps = [f.get('hp') for f in (sec.get('foes') or []) if isinstance(f, dict) and isinstance(f.get('hp'), (int, float))]
    foe = s.get('foe')
    if isinstance(foe, dict) and isinstance(foe.get('hp'), (int, float)):
        hps.append(foe['hp'])
    return min(hps) if hps else None


async def pvp_play(io, squad, kind, trace, budget, stop=None):
    """the bots walk to their foes by the engine path and fight with their own rotation (the helper aims at the foe the rules allow); one
    look per bot, then up to PVP_STEPS steps each. Ends at the budget, a fault, a block, when the server put the bots out (the match is over),
    or when `stop(trace)` says so"""
    elapsed, misses, fight_since = 0.0, 0, None
    while io.alive() and elapsed < budget:
        looks = {}
        for r in squad:
            looks[r['name']] = await hcmd(io, r, 'pvp state', 'pvp')
        lead = looks.get(squad[0]['name'])
        if not isinstance(lead, dict) or lead.get('err'):
            misses += 1
            if misses >= PVP_MISSES:
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        got = [s for s in looks.values() if isinstance(s, dict) and not s.get('err')]
        for s in got:
            for p in pvp_problems(s, kind):
                if p not in trace['faults']:
                    trace['faults'].append(p)
        if trace['faults']:
            break
        inside = [pvp_inside(s, kind) for s in got]
        if trace.get('was_in') and not any(inside):
            trace['ended'] = True   # the match is over: the server put the bots back where they stood
            break
        trace['was_in'] = trace.get('was_in') or any(inside)
        trace['both'] = trace.get('both') or (len(squad) > 1 and all(inside))
        phase = pvp_sec(lead, kind).get('phase')
        trace['phase'] = phase or trace.get('phase')
        trace['cancelled_player'] = max(trace.get('cancelled_player', 0), int(lead.get('cancelledPlayer') or 0))
        for s in got:
            hp = pvp_hurt(s, kind)
            if hp is not None:
                trace['foe_hp'] = hp if trace.get('foe_hp') is None else min(trace['foe_hp'], hp)
        g = lead.get('guide') or {}
        if g.get('mode') == 'fight' and phase in (None, 'fight'):
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        else:
            fight_since = None
        if stop and stop(trace):
            break
        sent = {}
        for r in squad:
            s = looks.get(r['name'])
            if not isinstance(s, dict) or s.get('err') or not pvp_inside(s, kind):
                continue
            gr = s.get('guide') or {}
            pos = s.get('pos')
            if gr.get('mode') == 'walk' and isinstance(gr.get('goal'), dict) and isinstance(pos, dict):
                plan = r['walker'].steps(pos, gr['goal'], PVP_STEPS, elapsed)
                if not r['walker'].blocked:   # the engine's path first (walls, pillars); the side step only when the way is blocked
                    pg = await hcmd(io, r, 'pvp path', 'pvp')
                    steps = raid_path_steps((pg or {}).get('path')) if isinstance(pg, dict) and not pg.get('err') else []
                    plan = steps[:PVP_STEPS] or plan
                sent[r['name']] = plan
                if r['lead'] and r['walker'].stuck(elapsed) >= PVP_STUCK:
                    trace['stuck'] = (pos['x'], pos['y'])
        if trace.get('stuck'):
            break
        for i in range(PVP_STEPS):
            moved = False
            for r in squad:
                plan = sent.get(r['name']) or []
                if i < len(plan):
                    await raid_walk(io, r, plan[i])
                    trace['steps'] += 1
                    moved = True
            if not moved:
                break
            await io.sleep(RAID_STEP)
            elapsed += RAID_STEP
        await io.sleep(RAID_LOOK)
        elapsed += RAID_LOOK
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    trace['died'] = trace.get('died') or not io.alive()


def pvp_fight_verdict(t, what):
    """(status, text) from the trace: faults, was_in, both, ended, foe_hp, fought, stuck, died, steps, secs, phase, cancelled_player, level"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = 'level %s, %d step(s) in %d s' % (t.get('level'), t.get('steps', 0), t.get('secs', 0))
    if t.get('cancelled_player'):
        how += '; %d hit(s) on a player were cancelled' % t['cancelled_player']
    hurt = t.get('foe_hp') is not None and t['foe_hp'] < 100
    if t.get('ended') and (hurt or t.get('fought', 0) > 0):
        return PASS, 'the %s was played to its end between testers only (a foe hurt to %s%%), no tester row in the season ratings (%s)' % (
            what, t.get('foe_hp', '?'), how)
    if hurt:
        return PASS, 'a foe tester hurt to %s%% in the %s, the roster held testers only (%s)' % (t['foe_hp'], what, how)
    if t.get('fought', 0) >= PVP_FIGHT_MIN:
        return FAIL, 'fought %d s within reach of a foe tester in the %s and hurt none (damage, targets or the helper\'s aim)' % (t['fought'], what)
    if not t.get('was_in'):
        return SKIP, 'the bot never stood inside the %s' % what
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], PVP_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot died before it met a foe (%s)' % how
    return SKIP, 'no foe was hurt in %d s (%s)' % (t.get('secs', 0), how)


async def pvp_wait_inside(io, squad, kind, wait):
    """True when every bot of the squad reads inside within `wait` seconds"""
    waited = 0.0
    while waited <= wait and io.alive():
        looks = [await hcmd(io, r, 'pvp state', 'pvp') for r in squad]
        if all(isinstance(s, dict) and pvp_inside(s, kind) for s in looks):
            return True
        await io.sleep(LOOK)
        waited += LOOK
    return False


ARENA_LEVEL = (0.8, 20)   # O997: arena_config.lua `level` (ratio, slack): the lowest level of a match at least ratio x the highest, or within slack
ARENA_MIN_LEVEL = 50      # arena_config.lua minLevel


def arena_partner_levels(level, rule=ARENA_LEVEL):
    """O997: (lowest, highest) level of a partner the arena's level rule pairs with a bot of `level` (arena_core.lua): live run 49016013793
    took the lowest free bot of any level, a bot of 1000 queued with one of 500, and the two waited 40 s for a match the rule never makes"""
    ratio, slack = rule
    level = int(level or 0)
    lo = max(ARENA_MIN_LEVEL, min(int(math.ceil(ratio * level)), level - slack))
    hi = max(int(math.floor(level / ratio)), level + slack)
    return lo, hi


async def check_closed_arena_fight(io, name, cls, level):
    """two testers queue a 1v1, meet in the arena and fight: the fight is theirs only, nothing of it enters a ranking or a season board"""
    key = 'closed_arena_fight'
    lo, hi = arena_partner_levels(level)
    other = await io.partner(lo, max_level=hi)
    if not other:
        return Result(key, name, cls, SKIP, 'no free bot in game of level %d-%d (the arena pairs those with level %d)' % (lo, hi, level))
    if not await io.go('town') or not await io.go_of(other, 'town'):
        return Result(key, name, cls, SKIP, 'the helper did not bring both bots to the temple')
    await io.sleep(SETTLE)
    a = await io.request('arena', 'queue', {'mode': '1v1'}, ['state'], ANSWER)
    b = await io.request_of(other, 'arena', 'queue', {'mode': '1v1'}, ['state'], ANSWER)
    if a is None or b is None:
        return Result(key, name, cls, SKIP, 'no answer from the arena window (not installed)')
    squad = [pvp_bot(name, True), pvp_bot(other, False)]
    trace = new_trace({'level': level}, [], was_in=False, both=False, ended=False, foe_hp=None)
    io.raid_mode([name, other], True)
    try:
        if not await pvp_wait_inside(io, squad, 'arena', ARENA_WAIT):
            qa = ((a or {}).get('data') or {}).get('queue') if isinstance(a, dict) else None   # O656: what the window said: in the queue or not
            qb = ((b or {}).get('data') or {}).get('queue') if isinstance(b, dict) else None
            return Result(key, name, cls, SKIP, 'the two queued bots were not in a match in %d seconds (the closed_arena check holds that; queue state: %s / %s)' % (
                int(ARENA_WAIT), 'queued' if qa else 'not queued', 'queued' if qb else 'not queued'))
        await pvp_play(io, squad, 'arena', trace, PVP_BUDGET['arena'], stop=lambda t: t.get('foe_hp') is not None and t['foe_hp'] < 100 and t['fought'] >= PVP_FIGHT_MIN)
        status, text = pvp_fight_verdict(trace, 'arena match')
        return Result(key, name, cls, status, text)
    finally:
        await io.request('arena', 'leave', {}, ['state'], ANSWER)
        await io.request_of(other, 'arena', 'leave', {}, ['state'], ANSWER)
        io.raid_mode([name, other], False)


async def check_closed_pvp_fight(io, name, cls, level):
    """two testers enter the Marches (their own instance) and fight: the kills and defeats are theirs, never a player's"""
    key = 'closed_pvp_fight'
    other = await io.partner()
    if not other:
        return Result(key, name, cls, SKIP, 'no free bot in game')
    if not await io.go('town') or not await io.go_of(other, 'town'):
        return Result(key, name, cls, SKIP, 'the helper did not bring both bots to the temple')
    await io.sleep(SETTLE)
    a = await io.request('pvpZone', 'enter', {'accept': True}, ['*'], ANSWER)
    b = await io.request_of(other, 'pvpZone', 'enter', {'accept': True}, ['*'], ANSWER)
    if a is None or b is None:
        return Result(key, name, cls, SKIP, 'no answer from the Marches window (not installed)')
    squad = [pvp_bot(name, True), pvp_bot(other, False)]
    trace = new_trace({'level': level}, [], was_in=False, both=False, ended=False, foe_hp=None)
    io.raid_mode([name, other], True)
    try:
        if not await pvp_wait_inside(io, squad, 'zone', SETTLE * 3):
            text = str(((a or {}).get('data') or {}).get('text', '') or ((b or {}).get('data') or {}).get('text', ''))[:80]
            return Result(key, name, cls, SKIP, 'both bots were not inside the Marches: %s' % (text or 'no text'))
        await pvp_play(io, squad, 'zone', trace, PVP_BUDGET['zone'], stop=lambda t: t.get('foe_hp') is not None and t['foe_hp'] < 100)
        status, text = pvp_fight_verdict(trace, 'Marches')
        return Result(key, name, cls, status, text)
    finally:
        await io.go('town')   # out the way the helper allows (the carried embers are the tester's own)
        await io.go_of(other, 'town')
        io.raid_mode([name, other], False)


async def check_closed_battleground_match(io, name, cls, level):
    """the bot queues for the battleground and stays: with enough testers queued (10, a roster of 5v5) a match of testers only starts, and it
    plays it (the braziers and the foes); players are never matched with testers (the testers' own realm)"""
    key = 'closed_battleground_match'
    await io.go('town')
    await io.sleep(SETTLE)
    q = await io.request('battleground', 'queue', {}, ['state'], ANSWER)
    if q is None:
        return Result(key, name, cls, SKIP, 'no answer from the battleground window (not installed)')
    r = pvp_bot(name, True)
    trace = new_trace({'level': level}, [], was_in=False, both=False, ended=False, foe_hp=None)
    last = {}
    io.raid_mode([name], True)
    try:
        waited = 0.0
        inside = False
        while waited <= BG_QUEUE_WAIT and io.alive():
            s = await io.helper('pvp state', 'pvp', ANSWER)
            if isinstance(s, dict) and not s.get('err'):
                last = pvp_sec(s, 'bg')
                if pvp_inside(s, 'bg'):
                    inside = True
                    break
                if waited >= 6 and not last.get('queued'):
                    return Result(key, name, cls, SKIP, 'the queue refused the bot (level, zone, deserter)')
            await io.sleep(LOOK * 2)
            waited += LOOK * 2
        if not inside:
            # O997: the server counts the bot's own level bracket (a match forms per bracket) and the whole testers' queue apart
            where = ' in its level bracket %s' % last['bracket'] if last.get('bracket') else ''
            if last.get('realmMembers') is not None and last.get('realmMembers') != last.get('queueMembers'):
                where += ' (%s in the testers\' queue of every bracket: battleground_config.lua brackets)' % last['realmMembers']
            return Result(key, name, cls, SKIP, 'no match in %d s: %s of the %s testers a match needs were queued%s' % (
                int(BG_QUEUE_WAIT), last.get('queueMembers', '?'), last.get('need', '?'), where))
        await pvp_play(io, [r], 'bg', trace, BG_START_WAIT + PVP_BUDGET['bg'], stop=lambda t: t.get('foe_hp') is not None and t['foe_hp'] < 100)
        status, text = pvp_fight_verdict(trace, 'battleground match')
        return Result(key, name, cls, status, text)
    finally:
        await io.request('battleground', 'leave', {}, ['state'], ANSWER)
        io.raid_mode([name], False)


# ---- PvP by choice (O986): the switch itself outside a PvP place
# Two testers in the temple (no PvP place: the switch decides there). The flips that wait are the bots' own (opcode 105 `set`, the PvP button's
# request); the rule of an attack is the guard's own function, asked both ways by `!tester optin probe NAME` (helper v68, pvp_optin.lua X.guard,
# quiet). No hit is thrown: the testers' own guard (testers.lua) keeps every tester hit outside a PvP place off, so a real hit could not tell the
# two guards apart. TEST ONLY, closed test mode only: `optin fight` (the in-fight condition), `optin skull` (a white skull), `optin clear`,
# `optin reset` (the flag off, no cooldown) before and after.
OPTIN_OFF = 'pvp optin off'
OPTIN_PAD = 3.0      # seconds past the 10 s wait before the bot reads the flag (the switch's think runs every second)
OPTIN_FIGHT = 4      # seconds of the TEST ONLY in-fight condition that cancels a waiting change
OPTIN_PAIR_WAIT = 240.0   # O986 b: seconds a bot whose partner() found none waits while another bot's check holds it as the partner
OPTIN_HELD = {}      # O986 b: bot name -> the bot whose closed_pvp_optin holds it as the partner now (the second direction runs after it)
OPTIN_WAITS = {}     # O986 c: bot name -> the bot whose check it waits for (it runs its own direction with that bot next)
OPTIN_CALM_WAIT = 75.0   # O986 c: seconds the check waits in the temple for both bots to be out of a real fight (the engine's in-fight
#                          condition lasts 60 s after the last hit; the bots log in at their hunt spot and walk to the temple with it)
OPTIN_CALM_STEP = 3.0


def optin_state(r):
    """the bot's switch facts of a `!tester optin` answer ({} when none)"""
    return (r or {}).get('state') or {} if isinstance(r, dict) else {}


def optin_probe_problem(p, allowed, why=None, back_why=None):
    """'' when the probe answer `p` matches (the hit allowed or not, the refusal keys both ways), else what differs"""
    if not isinstance(p, dict):
        return 'no answer to optin probe'
    if p.get('err'):
        return 'optin probe: %s' % p.get('err')
    if bool(p.get('allowed')) != allowed:
        return 'the guard %s the hit' % ('let through' if p.get('allowed') else 'refused')
    if why and p.get('why') != why:
        return 'the refusal is %s, not %s' % (p.get('why'), why)
    if back_why and p.get('backWhy') != back_why:
        return 'the refusal back is %s, not %s' % (p.get('backWhy'), back_why)
    if allowed and not p.get('back'):
        return 'allowed one way only (back: %s)' % p.get('backWhy')
    return ''


async def check_closed_pvp_optin(io, name, cls, level):
    """PvP by choice outside a PvP place (O986): both off refused, one on refused both ways, the 10 s wait through opcode 105, refused in a fight,
    a fight cancels a waiting change, both on allowed both ways, the cooldown, no off with a skull; the switches reset before and after"""
    key = 'closed_pvp_optin'
    s = await io.helper('optin state', 'optin', ANSWER)
    if not isinstance(s, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester optin (old helper file)')
    if s.get('err') == OPTIN_OFF:
        return Result(key, name, cls, SKIP, 'PvP by choice off (pvp_optin_config.lua enabled = false: the open world)')
    if not s.get('closed'):
        return Result(key, name, cls, SKIP, 'closed test mode is off')
    other = await io.partner()
    holder = None
    if not other and OPTIN_HELD.get(name):
        # O986 b (live run 2026-12-12): with two bots both run this check at once; the first takes the other as its partner and the second
        # found none. It waits while it is the partner of that check and then runs its own, the other direction (the roles swapped)
        holder = OPTIN_HELD.get(name)
        OPTIN_WAITS[name] = holder   # O986 c: the first check keeps itself for this one when it ends (below)
        waited = 0.0
        try:
            while OPTIN_HELD.get(name) and waited < OPTIN_PAIR_WAIT and io.alive():
                await io.sleep(2.0)
                waited += 2.0
        finally:
            if OPTIN_WAITS.get(name) == holder:
                OPTIN_WAITS.pop(name, None)
        other = await io.partner()
    if holder and other != holder and OPTIN_HELD.get(holder) == name:
        OPTIN_HELD.pop(holder, None)   # O986 c: another bot (or none) became the partner: the first bot's keep for this check ends
    if not other:
        return Result(key, name, cls, SKIP, 'no free bot in game')
    OPTIN_HELD[other] = name
    keep = False
    try:
        return await optin_pair(io, key, name, cls, other)
    finally:
        if OPTIN_WAITS.get(other) == name:
            # O986 c (live run 48933149863): the partner waits to run its own direction with this bot. Before, this bot's checks ended here and it
            # went off to its shop and its hunt while the partner's direction asked its switch; now it stays held until that direction is over
            OPTIN_HELD[name] = other
            keep = True
        if OPTIN_HELD.get(other) == name:
            OPTIN_HELD.pop(other, None)
        free = getattr(io, 'release_partner', None)   # O986 b: both names free again (the second bot's own check takes this one next)
        if free is not None:
            free(name, other)
        if keep:
            await optin_kept(io, name, other)


async def optin_kept(io, name, other):
    """O986 c: `name` stays in its check (in the temple, no errand, no hunt) while `other` runs its direction with it as the partner, or until that
    check gives up (it drops the hold) or OPTIN_PAIR_WAIT plus a check's length passes"""
    waited, budget = 0.0, OPTIN_PAIR_WAIT + OPTIN_CALM_WAIT + 120.0
    try:
        while OPTIN_HELD.get(name) == other and waited < budget and io.alive():
            await io.sleep(2.0)
            waited += 2.0
    finally:
        if OPTIN_HELD.get(name) == other:
            OPTIN_HELD.pop(name, None)


async def optin_calm(io, asks):
    """O986 c: '' once no bot of `asks` [(ask, name)] is in a fight (the server's in-fight condition, as pvp_optin.lua reads it), else which
    bot still is after OPTIN_CALM_WAIT seconds. The live run 48933149863: the Mystic logged in at its hunt spot, was hit, walked to the
    temple and turned its PvP on 20 s later; the server refused it rightly ("fight": the state came back without a waiting change) and the
    check read that as a broken switch. The partner's real fight had been taken away by the check's own TEST ONLY `clear`, so only the bot
    that ran first failed"""
    waited = 0.0
    while True:
        busy = []
        for ask, who in asks:
            st = optin_state(await ask('state'))
            if st.get('inFight'):
                busy.append(who)
        if not busy:
            return ''
        if waited >= OPTIN_CALM_WAIT or not io.alive():
            return '%s still in a fight %d s in the temple (the switch rightly refuses a change during a fight)' % (
                ' and '.join(busy), waited)
        await io.sleep(OPTIN_CALM_STEP)
        waited += OPTIN_CALM_STEP


async def optin_pair(io, key, name, cls, other):
    """closed_pvp_optin with its partner taken: `name` flips first, `other` is the one in the fight and with the skull"""
    if not await io.go('town') or not await io.go_of(other, 'town'):
        return Result(key, name, cls, SKIP, 'the helper did not bring both bots to the temple')
    await io.sleep(SETTLE)
    s = await io.helper('optin state', 'optin', ANSWER)

    async def mine(cmd):
        return await io.helper('optin ' + cmd, 'optin', ANSWER)

    async def theirs(cmd):
        return await io.helper_of(other, 'optin ' + cmd, 'optin', ANSWER)

    fb = ['optin fight / skull / clear / reset (TEST ONLY, closed test mode: the in-fight condition, a white skull, the flag off before and after)']
    bad, seen = [], []
    try:
        for f, who in ((mine, name), (theirs, other)):
            r = await f('reset')
            if not isinstance(r, dict) or r.get('err'):
                return Result(key, name, cls, SKIP, 'optin reset of %s: %s' % (who, (r or {}).get('err') or 'no answer'))
            if optin_state(r).get('place'):
                return Result(key, name, cls, SKIP, '%s stands in a PvP place (%s): the switch has no say there' % (who, optin_state(r)['place']))
        delay = float(optin_state(s).get('delay') or 10)
        # 0. O986 c: no flip while either bot is still in the fight it brought from its hunt (the server refuses it: K.request "fight")
        calm = await optin_calm(io, ((mine, name), (theirs, other)))
        if calm:
            return Result(key, name, cls, SKIP, calm)
        # 1. both off: refused both ways, the attacker's own switch named
        why = optin_probe_problem(await mine('probe ' + other), False, 'self_off', 'self_off')
        (bad.append('both off: ' + why) if why else seen.append('both off refused'))
        # 2. on through the button's request: a waiting change, still refused while it waits, on after the wait
        await io.request('pvpOptIn', 'hello', {}, ['state'], ANSWER)
        a = await io.request('pvpOptIn', 'set', {'on': True}, ['state'], ANSWER)
        d = (a or {}).get('data') or {} if isinstance(a, dict) else {}
        if not d:
            bad.append('no state on opcode 105 after set on')
        elif d.get('p') != 1 or not (delay - 2 <= float(d.get('left') or 0) <= delay):
            now = optin_state(await mine('state'))   # O986 c: what the server saw (a refusal names no key on opcode 105)
            bad.append('set on: no waiting change of %d s (p %s, left %s; on %s, in a fight %s, cooldown %s)' % (
                delay, d.get('p'), d.get('left'), now.get('on'), now.get('inFight'), now.get('cd')))
        why = optin_probe_problem(await mine('probe ' + other), False, 'self_off')
        if why:
            bad.append('while the change waits: ' + why)
        await io.sleep(delay + OPTIN_PAD)
        st = optin_state(await mine('state'))
        if not st.get('on'):
            bad.append('not on %d s after set on (pending %s)' % (delay + OPTIN_PAD, st.get('pending')))
        else:
            seen.append('on after the %d s wait' % delay)
            if not st.get('shows'):
                bad.append('on but no PvP mark on the plate')
        why = optin_probe_problem(await mine('probe ' + other), False, 'target_off', 'self_off')
        (bad.append('one on: ' + why) if why else seen.append('one on refused both ways'))
        # 3. refused during a fight; 4. a fight cancels a waiting change
        f = await theirs('fight %d' % OPTIN_FIGHT)
        if not optin_state(f).get('inFight'):
            # O986 b: the helper's fight must be one the server sees (hasCondition(CONDITION_INFIGHT), as pvp_optin.lua reads it)
            bad.append('optin fight: %s not in a fight after it (%s)' % (other, (f or {}).get('err') if isinstance(f, dict) else 'no answer'))
        r = await theirs('ask on')
        if not isinstance(r, dict) or r.get('ok') or r.get('key') != 'fight':
            bad.append('on during a fight: %s' % ((r or {}).get('key') or (r or {}).get('err') or 'no answer'))
        else:
            seen.append('refused in a fight')
        await theirs('clear')
        r = await theirs('ask on')
        if not isinstance(r, dict) or r.get('key') != 'pending_on':
            bad.append('on out of the fight: %s' % ((r or {}).get('key') or (r or {}).get('err') or 'no answer'))
        else:
            await theirs('fight %d' % OPTIN_FIGHT)
            await io.sleep(OPTIN_PAD)
            st = optin_state(await theirs('state'))
            if st.get('pending') or st.get('on'):
                bad.append('a fight did not cancel the waiting change (pending %s, on %s)' % (st.get('pending'), st.get('on')))
            else:
                seen.append('a fight cancelled the wait')
        await theirs('clear')
        # 5. both on: allowed both ways
        await io.request_of(other, 'pvpOptIn', 'set', {'on': True}, ['state'], ANSWER)
        await io.sleep(delay + OPTIN_PAD)
        why = optin_probe_problem(await mine('probe ' + other), True)
        (bad.append('both on: ' + why) if why else seen.append('both on allowed both ways'))
        # 6. the cooldown: off within a minute of the change
        r = await mine('ask off')
        if not isinstance(r, dict) or r.get('ok') or r.get('key') != 'cooldown':
            bad.append('off within the cooldown: %s' % ((r or {}).get('key') or (r or {}).get('err') or 'no answer'))
        else:
            seen.append('cooldown held (%s s left)' % optin_state(r).get('cd'))
        # 7. no off with a skull
        k = await theirs('skull')
        if isinstance(k, dict) and not k.get('err'):
            r = await theirs('ask off')
            if not isinstance(r, dict) or r.get('ok') or r.get('key') != 'skull':
                bad.append('off with a white skull: %s' % ((r or {}).get('key') or (r or {}).get('err') or 'no answer'))
            else:
                seen.append('no off with a skull')
        else:
            bad.append('optin skull: %s' % ((k or {}).get('err') or 'no answer'))
    finally:
        for f in (mine, theirs):
            await f('clear')
            await f('reset')
    if bad:
        return Result(key, name, cls, FAIL, '; '.join(bad[:4]), fb)
    return Result(key, name, cls, PASS, '; '.join(seen), fb)


# ---- the tester copy of a key boss (O652)
# A world boss, a lair boss and an island boss are the players' content: the bots do not take their shares, loot, kill rows or boards. They play the
# fight on a copy made for one bot (`!tester boss spawn`, TEST ONLY, only while no player is near): its telegraphs, its adds, its enrage are the boss's
# own. The bot walks to it, fights with its own rotation, and when a mark is on its tile it steps to the safe tile the server names (guide `dodge`).
BOSS_BUDGET = 330.0      # seconds the copy is played at most (its own life is 480 s)
BOSS_ACT_BUDGET = 420.0  # O981 c: seconds a named act boss copy is played at most: to its kill or its last phase (testers_boss_config.lua
#                          actHealthShare: about 62 s to the kill for the median class at level 500, about 120 s for a bot under it; life 480 s)
BOSS_STEPS = 6
BOSS_FAR = 40             # O992: tiles (or another floor) from its copy past which the bot is off the fight (a flee to the temple, a
                          # death): `!tester boss back` once it has rested. The copy is made 7 tiles off the bot (spotDistance); 40 is
                          # testers_boss_config.lua clearRadius, so a walk that strays to the edge of the arena is not taken for a flee
BOSS_BACKS = 6            # returns to the copy a check makes at most
BOSS_DODGE_STEPS = 8     # steps of one dodge at most (O683: a mark of radius 2 needs 3 diagonal steps, a ring or a far safe tile more; was 3 axis steps)
BOSS_DODGE_LOOK = 0.25
BOSS_DODGE_PACE = 0.2    # seconds between two steps of a dodge (O683: a step of a fast character takes 0.1 to 0.14 s; the walk's 0.3 s wasted a second of 2.5)
PINNACLE_LOOK = 0.35     # O683: seconds between two looks while a pinnacle boss is fought (was RAID_LOOK, 1 s: a mark was often seen 1 s into its 2.5 s)


def dodge_plan(pos, goal, n=BOSS_DODGE_STEPS):
    """up to n steps [(dx, dy)] from pos to goal, a diagonal step while both axes are left (a person runs off a mark in a straight line; three
    diagonal steps clear a radius of 2, six axis steps did not fit the warning); [] on another floor or when there (O683)"""
    if not isinstance(pos, dict) or not isinstance(goal, dict) or pos.get('z') != goal.get('z'):
        return []
    x, y = pos['x'], pos['y']
    out = []
    while len(out) < n and (x, y) != (goal['x'], goal['y']):
        dx, dy = goal['x'] - x, goal['y'] - y
        step = ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
        out.append(step)
        x, y = x + step[0], y + step[1]
    return out


def dodge_route(s, goal, n=BOSS_DODGE_STEPS):
    """O684: the steps [(dx, dy)] of a dodge: the way the server planned (`danger.steps` of a pinnacle answer: the party's bots get goals and ways that
    do not meet), at most n; else the straight diagonal-first plan of dodge_plan to the goal"""
    d = (s or {}).get('danger') if isinstance(s, dict) else None
    raw = d.get('steps') if isinstance(d, dict) else None
    if isinstance(raw, list) and raw:
        out = []
        for st in raw[:n]:
            if isinstance(st, (list, tuple)) and len(st) == 2 and all(isinstance(v, int) and not isinstance(v, bool) and abs(v) <= 1 for v in st) \
                    and (st[0] or st[1]):
                out.append((st[0], st[1]))
            else:
                out = []
                break
        if out:
            return out
    return dodge_plan((s or {}).get('pos'), goal, n)


async def raid_chase(io, r, on):
    """O683: the chase switch of the fight mode of one bot, only when it changes (chase walks the bot back into the mark it just left)"""
    if bool(r.get('chase', True)) == bool(on):
        return
    r['chase'] = bool(on)
    f = getattr(io, 'chase', None) if r['lead'] else getattr(io, 'chase_of', None)
    if f is not None:
        await (f(on) if r['lead'] else f(r['name'], on))


def mark_pending(s):
    """O683: True when a telegraph is pending in a pinnacle answer (the bot keeps its place until the hit)"""
    d = (s or {}).get('danger') if isinstance(s, dict) else None
    return bool(isinstance(d, dict) and (d.get('count') or d.get('labels')))


async def dodge_walk(io, r, pos, goal, trace, elapsed, steps=None):
    """the steps of a dodge to the safe tile the server named, sent at once (BOSS_DODGE_PACE apart), then a short look. -> the seconds it took
    (O684: `steps` the server planned, else the straight plan to the goal)"""
    spent = 0.0
    for step in (steps or dodge_plan(pos, goal)):
        await raid_walk(io, r, step)
        trace['steps'] += 1
        await io.sleep(BOSS_DODGE_PACE)
        spent += BOSS_DODGE_PACE
    await io.sleep(BOSS_DODGE_LOOK)
    return spent + BOSS_DODGE_LOOK


BOSS_ASK = [None]   # O981 b: the boss boss_copy_walk asks for by name (testers.py --boss NAME), None: the highest key boss of the level


def set_boss(name):
    """testers.py --boss NAME: boss_copy_walk asks the helper for the copy of that boss (a part of its name, an act boss too)"""
    name = str(name or '').strip()
    if name and (len(name) > 40 or not re.match(r"^[\w\s',-]+$", name)):
        raise ValueError('--boss: a boss name of letters, spaces and , \' - (at most 40)')
    BOSS_ASK[0] = name or None


def boss_layer_look(s, t):
    """O981 b: the effect layer of an act boss copy in an answer (`layer`: phase, shader now, want, wants, pair, log of "phase:id" the server
    set): kept in the trace. The log is the server's own note of every swap, so a phase the bot did not look at is still there"""
    ly = s.get('layer')
    if not isinstance(ly, dict):
        return
    t['layer_seen'] = True
    if isinstance(ly.get('pair'), int):
        t['layer_pair'] = ly['pair']
    if isinstance(ly.get('wants'), list):
        t['layer_wants'] = [w for w in ly['wants'] if isinstance(w, int)]
    got = t.setdefault('layer_set', {})   # phase -> the shader ids set in it (each once; the log is the server's whole list every look)
    for n in ly.get('log') or []:
        m = re.match(r'^(\d+):(\d+)$', str(n))
        if m:
            ids = got.setdefault(int(m.group(1)), [])
            if int(m.group(2)) not in ids:
                ids.append(int(m.group(2)))
    if isinstance(ly.get('phases'), int) and ly['phases'] >= 1:
        t['layer_phases'] = ly['phases']   # O981 c: the fight's phase count (the last one the bot must reach)
    ph, sh, want = ly.get('phase'), ly.get('shader'), ly.get('want')
    if isinstance(ph, int):
        t['layer_phase'] = max(t.get('layer_phase', 1), ph)
        if want and sh != want and ph in got:
            t['layer_bad'] = t.get('layer_bad', 0) + 1   # set for the phase, yet the outfit carries another shader now
            if t['layer_bad'] >= 2:
                t['layer_lost'] = (ph, sh, want)
        else:
            t['layer_bad'] = 0


def boss_layer_problems(t):
    """(faults, text) of the act boss layer of a trace: each phase the fight reached has the shader of its phase, set by the server once a
    phase (the log), and the outfit kept it. No layer for another boss; a pair under the layers' pair is a note, not a fault"""
    if not t.get('layer_seen'):
        return [], ''
    wants = t.get('layer_wants') or []
    if not wants:
        return [], 'no effect layer: client pair %s is under the act boss pair' % t.get('layer_pair')
    got = t.get('layer_set') or {}
    reached = max([t.get('layer_phase', 1)] + list(got))
    faults = []
    for p in range(1, reached + 1):
        want = wants[min(p, len(wants)) - 1]
        ids = got.get(p)
        if not ids:
            faults.append('phase %d: no effect layer set (wants shader %d)' % (p, want))
        elif ids and any(i != want for i in ids):
            faults.append('phase %d: shader %s set, wants %d' % (p, ','.join(str(i) for i in ids), want))
    if t.get('killed') and len(wants) > 1 and reached < len(wants):
        faults.append('killed in phase %d: the layers of phases %d-%d never set' % (reached, reached + 1, len(wants)))
    if t.get('layer_lost'):
        ph, sh, want = t['layer_lost']
        faults.append('phase %d: the outfit carries shader %s, the server set %d' % (ph, sh, want))
    seen = ', '.join('phase %d shader %s' % (p, '/'.join(str(i) for i in got[p])) for p in sorted(got))
    return faults, 'layer: %s' % (seen or 'none set')


def boss_act_last(t):
    """O981 c: the last fight phase of an act boss copy (the server's `phases`, else one a shader in `wants`), None for another boss"""
    if not t.get('layer_seen'):
        return None
    return t.get('layer_phases') or len(t.get('layer_wants') or []) or None


def boss_act_reached(t):
    """O981 c: the highest fight phase of an act boss copy the trace knows (the answers' phase and the server's notes)"""
    return max([t.get('layer_phase', 1)] + list(t.get('layer_set') or {}))


def boss_act_short(t):
    """O981 c: the text of a named act boss copy that did not reach its last phase (died, its life ran out, the budget), else None"""
    last = boss_act_last(t)
    if not last or t.get('killed'):
        return None
    reached = boss_act_reached(t)
    if reached >= last:
        return None
    why = 'the bot died' if t.get('died') else ('the walk was blocked' if t.get('stuck') else (
        'the copy\'s life ran out' if t.get('gone') else 'the budget of %d s ran out' % int(t.get('budget') or BOSS_ACT_BUDGET)))
    hp = ('at %s%%' % t['hp']) if t.get('hp') is not None else 'unhurt'
    return 'the copy of %s reached phase %d of %d (%s) in %d s: %s' % (t.get('name') or 'the act boss', reached, last, hp, t.get('secs', 0), why)


def boss_copy_look(s, t):
    boss_layer_look(s, t)
    t['killed'] = max(t.get('killed', 0), (s.get('killed') or 0) - t.get('killed0', 0))
    t['points'] = s.get('points') if s.get('points') is not None else t.get('points')
    if s.get('listed'):
        t['faults'].append('%s tester name(s) in a boss board (a copy writes no kill row, no share)' % s['listed'])
    b = s.get('boss')
    if isinstance(b, dict):
        t['seen'] = True
        t['name'] = b.get('name') or t.get('name')
        if isinstance(b.get('hp'), int):
            t['hp'] = b['hp'] if t.get('hp') is None else min(t['hp'], b['hp'])
    d = s.get('danger')
    if isinstance(d, dict):
        labels = tuple(d.get('labels') or ())
        if labels and labels != t.get('last_marks'):
            t['marks'] = t.get('marks', 0) + 1   # a new mark pulse: a person sees the warning
        t['last_marks'] = labels
        if d.get('here'):
            t['stood'] = t.get('stood', 0) + 1
    else:
        t['last_marks'] = None
    if t['killed'] > 0:
        return True
    if t.get('seen') and not isinstance(b, dict) and s.get('killed') is not None:
        t['gone'] = True   # its life ran out
        return True
    return False


def boss_copy_far(s):
    """O992: True when the bot is off its copy's fight: another floor or more than BOSS_FAR tiles from the copy"""
    b, p = s.get('boss'), s.get('pos')
    if not (isinstance(b, dict) and isinstance(b.get('pos'), dict) and isinstance(p, dict)):
        return False
    q = b['pos']
    try:
        if q.get('z') != p.get('z'):
            return True
        return max(abs(q['x'] - p['x']), abs(q['y'] - p['y'])) > BOSS_FAR
    except (KeyError, TypeError):
        return False


async def boss_copy_play(io, r, trace, budget):
    """like chase_play, plus the dodge: when the guide says `dodge` the bot steps to the safe tile at once and looks again quickly"""
    elapsed, misses, fight_since = 0.0, 0, None
    while io.alive() and elapsed < budget:
        s = await io.helper('boss state', 'boss', ANSWER)
        if not isinstance(s, dict) or s.get('err'):
            misses += 1
            if misses >= SOLO_MISSES:
                break
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            continue
        misses = 0
        if boss_copy_look(s, trace):
            break
        if boss_copy_far(s) and trace.get('backs', 0) < BOSS_BACKS:
            # O992: fled to the temple (or died): the walk cannot reach the copy from there; back once rested, as the free play goes
            # back to its hunt (live run 48955050691: the Ranger's copy was 16 steps in 343 s, the bot sent off to another hunt)
            rested = getattr(io, 'rested', None)
            if rested is None or rested():
                got = await io.helper('boss back', 'boss', ANSWER)
                trace['backs'] = trace.get('backs', 0) + 1
                if isinstance(got, dict) and got.get('back'):
                    over = getattr(io, 'rest_over', None)
                    if over is not None:
                        over()
                    r['walker'] = RaidWalker()
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            trace['secs'] = int(elapsed)
            continue
        g = s.get('guide') or {}
        spent = await retreat_check(io, r, s, trace, g)   # O658: under 30 % health the bot heals and steps back before it goes on
        if spent:
            elapsed += spent
            continue
        mode = g.get('mode')
        if mode == 'fight':
            fight_since = elapsed if fight_since is None else fight_since
            trace['fought'] = max(trace['fought'], elapsed - fight_since)
        else:
            fight_since = None
        if mode == 'dodge' and isinstance(g.get('goal'), dict) and isinstance(s.get('pos'), dict):
            trace['dodged'] = trace.get('dodged', 0) + 1
            elapsed += await dodge_walk(io, r, s['pos'], g['goal'], trace, elapsed, dodge_route(s, g['goal']))
            trace['secs'] = int(elapsed)
            continue
        plan = []
        if mode == 'walk' and isinstance(g.get('goal'), dict) and isinstance(s.get('pos'), dict):
            plan = r['walker'].steps(s['pos'], g['goal'], BOSS_STEPS, elapsed)
            if not r['walker'].blocked:
                got = await hcmd(io, r, 'boss path', 'boss')
                steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
                plan = steps[:BOSS_STEPS] or plan
            if r['walker'].stuck(elapsed) >= SOLO_STUCK:
                trace['stuck'] = (s['pos']['x'], s['pos']['y'])
                break
        for step in plan:
            await raid_walk(io, r, step)
            trace['steps'] += 1
            await io.sleep(RAID_STEP)
            elapsed += RAID_STEP
        await io.loot()
        await io.sleep(RAID_LOOK)
        elapsed += RAID_LOOK
        trace['secs'] = int(elapsed)
    trace['secs'] = int(elapsed)
    trace['died'] = trace.get('died') or not io.alive()


def boss_copy_verdict(t):
    """(status, text): faults, killed, hp (the copy's lowest health percent), seen, gone, marks (warnings seen), dodged, stood, points, fought, stuck, died, steps, secs, level, name"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = chase_text(t)
    mech = '%d warning(s) seen, %d dodge(s)' % (t.get('marks', 0), t.get('dodged', 0))
    if t.get('backs'):
        mech += ', %d return(s) to the copy' % t['backs']   # O992
    pts = ''
    if t.get('points0') is not None and t.get('points') is not None and t['points'] != t['points0']:
        pts = ', boss passive points %s -> %s' % (t['points0'], t['points'])
    _f, layer = boss_layer_problems(t)
    mech = mech + ('; ' + layer if layer else '')
    short = boss_act_short(t)   # O981 c: a named act boss copy is fought through every phase, or it is a bug
    if short:
        return FAIL, '%s (%s; %s)' % (short, mech, how)
    if t.get('killed'):
        return PASS, 'killed the copy of %s, its loot and kill are the bot\'s own%s (%s; %s)' % (t.get('name') or 'a boss', pts, mech, how)
    if t.get('hp') is not None and t['hp'] < 100:
        return PASS, 'hurt the copy of %s to %s%% (%s; %s)' % (t.get('name') or 'a boss', t['hp'], mech, how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in reach of the boss copy and did not hurt it (damage, targets or the guard)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot died before it hurt the copy (%s; %s)' % (mech, how)
    return SKIP, 'the copy was not hurt in %d s (%s)' % (t.get('secs', 0), how)


async def check_boss_copy_walk(io, name, cls, level):
    """a copy of a key boss for the bot (TEST ONLY, only while no player is near): it walks to it, fights with its own rotation, steps off the
    telegraph marks the server sends, loots; the copy is the testers' own, so no share, board or kill row names a tester. O981 b: with
    testers.py --boss NAME the copy of that boss (an act boss too); an act boss copy's effect layer is checked in every phase it reaches
    (boss_layer_problems: the shader the server set in each phase, from its own notes, and the outfit kept it)"""
    key = 'boss_copy_walk'
    ask = BOSS_ASK[0]   # O981 b: a boss by name (an act boss too), else the highest key boss of the level
    a = await io.helper('boss state %s' % ask if ask else 'boss state', 'boss', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester boss (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if not a.get('next'):
        if ask:
            return Result(key, name, cls, SKIP, 'no boss "%s" for level %s' % (ask, a.get('level')))
        return Result(key, name, cls, SKIP, 'level %s is under the lowest boss copy' % a.get('level'))
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = new_trace(a, fallbacks, killed0=a.get('killed') or 0, killed=0, hp=None, seen=False, marks=0, dodged=0, stood=0, points0=a.get('points'),
                      points=a.get('points'))
    io.raid_mode([name], True, keep_flee=True)
    try:
        if a.get('boss'):
            await io.helper('boss close', 'boss', ANSWER)
        spawn = 'boss spawn %s' % ask if ask else 'boss spawn'
        made = await io.helper(spawn, 'boss', HELPER_WAIT)
        if isinstance(made, dict) and 'protection zone' in str(made.get('err') or ''):
            await io.go('hunt')   # a copy is not made in a protection zone: out to the hunt, like a person
            await io.sleep(SETTLE)
            made = await io.helper(spawn, 'boss', HELPER_WAIT)
        if not isinstance(made, dict) or made.get('err') or not made.get('spawned'):
            return Result(key, name, cls, SKIP, 'no copy of its own: %s' % str((made or {}).get('err') or 'no answer')[:70])
        await io.sleep(SETTLE)
        if ask and isinstance(made.get('boss'), dict) and ask.lower() not in str(made['boss'].get('name') or '').lower():
            return Result(key, name, cls, FAIL, 'asked for %s, the copy is %s' % (ask, made['boss'].get('name')))
        boss_layer_look(made, trace)
        trace['budget'] = BOSS_ACT_BUDGET if trace.get('layer_seen') else BOSS_BUDGET   # O981 c: an act boss copy to its kill or last phase
        await boss_copy_play(io, r, trace, trace['budget'])
        trace['faults'].extend(boss_layer_problems(trace)[0])
        status, text = boss_copy_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('boss close', 'boss', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# ------------------------------------------------------------------------------------------------ pocket bosses and boss passive points (O651)
# The Boss Spawns window's Pocket button, as a person uses it: the bot walks to the temple (a pocket opens in a protection zone), opens the window,
# asks for the pocket of a boss that gives a boss passive point it does not hold (else the lowest one its level opens), plays the private arena
# like a person (to the boss by the engine's path, its own rotation, the loot of the corpse) and checks the daily charge was spent and the boss
# point came. The arenas are one grid the players share: a tester takes one only while `reserve` stay free (the server's rule, read from
# `!tester pocket`), the run is never mixed with a player, and nothing of it is public (server/README.md "The rest of the closed audit (O589)", step 10).
POCKET_BUDGET = 720.0     # seconds a pocket is played at most (the pocket's own limit is 10 to 15 minutes after the boss comes)


def pocket_refusal(a, level=0):
    """(status, text) when this bot must not play the check, else None: from its `!tester pocket` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester pocket (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if a.get('enabled') is False:
        return SKIP, 'the pocket bosses are closed'
    if a.get('inside'):
        return SKIP, 'the bot is inside a pocket already'
    if a.get('free') is not None and a.get('reserve') is not None and int(a['free']) - 1 < int(a['reserve']):
        return SKIP, 'the pocket arenas are kept for the players (%s free, %s reserved)' % (a['free'], a['reserve'])
    if not a.get('bosses'):
        return SKIP, 'level %s opens no pocket with a charge left today' % (a.get('level') or level)
    return None


def pocket_pick(a):
    """the pocket this bot opens: the first row of the answer (a boss with a passive point the bot lacks first, then by level)"""
    rows = [b for b in a.get('bosses') or [] if isinstance(b, dict) and isinstance(b.get('key'), str)]
    return rows[0] if rows else None


def pocket_problems(s, trace):
    """[text] for one inside-a-pocket answer: a player in the testers' pocket. Keeps the boss, its lowest health and the kill in the trace"""
    out = []
    run = s.get('run') or {}
    if run.get('players') is not None and run.get('testers') is not None and run['players'] != run['testers']:
        out.append('a player is in the pocket of the testers (%s of %s are testers)' % (run['testers'], run['players']))
    if run.get('boss') == 'alive' or isinstance(run.get('bossHp'), int):
        trace['boss_seen'] = True
        if isinstance(run.get('bossHp'), int):
            trace['hp'] = run['bossHp'] if trace.get('hp') is None else min(trace['hp'], run['bossHp'])
            series = trace.setdefault('series', [])   # O661: the boss's health at each look, to tell a fight that was lost from a boss that heals
            if len(series) < 60:
                series.append(run['bossHp'])
                trace.setdefault('series_t', []).append(time.monotonic())   # O662: and when, for the bot's damage a second
            if isinstance(run.get('bossMax'), int):
                trace['boss_max'] = run['bossMax']
            if isinstance(run.get('bossNow'), int) and len(trace.setdefault('series_abs', [])) < 60:
                trace['series_abs'].append(run['bossNow'])   # the exact health: a percent is 1 % of 16 million
    if run.get('boss') == 'dead' or run.get('state') == 'success':
        trace['won'] = True
        trace['hp'] = 0
    return out


def pocket_walk_verdict(t):
    """(status, text) from the trace of a played pocket: faults, boss, won, hp (the boss's lowest health percent), boss_seen, point (the boss point before:
    {id, got} or None), point_gain (the points held after minus before), fought, stuck, died, came, steps, secs, level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = solo_text(t, 'pocket')
    if t.get('won'):
        pt = t.get('point')
        extra = ''
        if pt and not pt.get('got'):
            extra = ', the boss point came (+%s)' % t.get('point_gain')
        elif pt:
            extra = ', the boss point was held already'
        return PASS, '%s fell in %d s%s (%s)%s' % (t.get('boss') or 'the boss', t.get('secs', 0), extra, how, pocket_dps_text(t))
    if t.get('boss_seen') and t.get('hp') is not None and t['hp'] < 100:
        return SKIP, '%s was hurt to %s%% and did not fall in %d s (%s)%s' % (t.get('boss') or 'the boss', t['hp'], t.get('secs', 0), how,
                                                                             (' [boss health per look: %s]' % ','.join(str(v) for v in t['series'][:30])) if t.get('series') else '') + pocket_dps_text(t)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s at the boss of the pocket and took none of its health (damage, targets or the boss)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot was carried out before the boss was hurt (level %s against %s)' % (t.get('level', '?'), t.get('boss') or 'the boss')
    if not t.get('boss_seen'):
        return SKIP, 'the boss did not come in %d s (%s)' % (t.get('secs', 0), how)
    return SKIP, 'the boss was not hurt in %d s (%s)' % (t.get('secs', 0), how)


def pocket_error_text(reply):
    d = (reply or {}).get('data') if isinstance(reply, dict) and reply.get('action') == 'pocketError' else None
    return str((d or {}).get('text') or '')[:90] if d is not None else None


async def check_pocket_walk(io, name, cls, level):
    """walks to the temple, opens the Boss Spawns window, asks for a pocket, plays the private arena to the boss's death, checks the charge and the point"""
    key = 'pocket_walk'
    a = await io.helper('pocket state', 'pocket', ANSWER)
    refused = pocket_refusal(a, level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    pick = pocket_pick(a)
    unfit = pocket_unfit(pick, a.get('level') or level)   # O661: a boss above the bot's level is not played
    if unfit:
        return Result(key, name, cls, SKIP, unfit)
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks, 'level': a.get('level'),
             'boss_seen': False, 'hp': None, 'won': False, 'boss': pick.get('name'), 'point': pick.get('point')}
    points0 = (a.get('points') or {}).get('got')
    io.raid_mode([name], True, keep_flee=True)
    try:
        why = await solo_to_temple(io, r, trace, fallbacks, need_pz=True, system='pocket')
        if why:
            return Result(key, name, cls, SKIP, why.replace('the descent', 'a pocket'), fallbacks)
        await io.request('bossSpawns', 'open', {}, ['list', 'pocket'], ANSWER)   # the window, as a person opens it
        s, waited, refusal = None, 0.0, None
        while waited <= SOLO_ENTER_WAIT and io.alive():
            if waited in (0.0, 7.0):
                reply = await io.request('bossSpawns', 'pocketEnter', {'k': pick['key']}, ['pocketError', 'pocket'], ANSWER)
                refusal = pocket_error_text(reply) or refusal
                if refusal and waited == 0.0 and refusal:
                    break
            await io.sleep(1.0)
            waited += 1.0
            s = await io.helper('pocket state', 'pocket', ANSWER)
            if isinstance(s, dict) and s.get('inside'):
                break
        if not (isinstance(s, dict) and s.get('inside')):
            if refusal and ('never mixed' in refusal or 'Closed test mode' in refusal):
                return Result(key, name, cls, FAIL, 'the pocket refused a lone tester: %s' % refusal, fallbacks)
            return Result(key, name, cls, SKIP, 'the pocket of %s did not open in %d s: %s' % (pick.get('name'), int(SOLO_ENTER_WAIT), refusal or 'no text'), fallbacks)
        await solo_play(io, r, trace, {
            'system': 'pocket', 'budget': POCKET_BUDGET, 'problems': pocket_problems, 'done': lambda t: t.get('won'),
            'made': lambda t: bool(t.get('boss_seen')),
            'mark': lambda s: ((s.get('run') or {}).get('bossHp'), (s.get('run') or {}).get('state'), (s.get('run') or {}).get('boss'))})
        if trace['won']:
            await io.loot()   # the corpse of the boss: the loot is taken as anywhere
            await io.sleep(2.0)
        await io.helper('pocket close', 'pocket', ANSWER)
        after = await io.helper('pocket state', 'pocket', ANSWER)
        if isinstance(after, dict) and after.get('inside'):
            trace['faults'].append('the bot is still inside the pocket after the close')
        if isinstance(after, dict) and not trace['faults']:
            row = next((b for b in after.get('bosses') or [] if isinstance(b, dict) and b.get('key') == pick['key']), None)
            if row is not None and pick.get('left') is not None and row.get('left') is not None and int(row['left']) >= int(pick['left']):
                trace['faults'].append('the pocket of %s was opened and the charges left went %s to %s (a charge is spent when it opens)' % (
                    pick.get('name'), pick['left'], row['left']))
            gained = None
            if points0 is not None and isinstance(after.get('points'), dict) and after['points'].get('got') is not None:
                gained = int(after['points']['got']) - int(points0)
            trace['point_gain'] = gained
            if trace['won'] and pick.get('point') and not pick['point'].get('got') and gained is not None and gained < 1:
                trace['faults'].append('%s fell in a pocket and the first kill gave no boss passive point (%s of %s held)' % (
                    pick.get('name'), after['points'].get('got'), after['points'].get('total')))
        status, text = pocket_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('pocket close', 'pocket', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# ------------------------------------------------------------------------------------------------ a waystone map walked (O651)
# After the take, the use and the run (`waystone_run`, on the game's own code) one map is walked: the bot walks to the temple, the helper's TEST ONLY
# `wsmap enter` stands for the device's pads and teleport (base code, not in the repository) and puts it on the arrival tile of a free map with a plain
# run of the first tier, and the bot clears monsters like a person (the engine's path, its own rotation, the loot). The maps are the shared base map: the
# server lets a tester in only while nobody is in the rectangle and sends it out the moment a player steps in (players first); the check proves the run's
# tier is on the monsters (their level against the tier) and that no player is in the testers' run. The boss lever, the boss and the exit teleport are
# base code and are left (server/README.md step 10).
WSMAP_BUDGET = 420.0      # seconds a map is walked at most
WSMAP_NEED = 3            # monsters of the map that fall (the count of monsters on the map falls by this much)
WSMAP_LEVEL_SLACK = 100   # levels a bot may be under the monsters of the map's tier


def wsmap_refusal(a, level=0):
    """(status, text) when this bot must not play the check, else None: from its `!tester wsmap` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester wsmap (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if a.get('enabled') is False:
        return SKIP, 'the waystone tiers are off'
    have = int(a.get('level') or level or 0)
    if a.get('minLevel') is not None and have < int(a['minLevel']):
        return SKIP, 'level %d: the waystone maps need level %s' % (have, a['minLevel'])
    if a.get('inside'):
        return SKIP, 'the bot is inside a waystone map already'
    if not a.get('arrivals'):
        return SKIP, 'no arrival tile of a waystone map is known (waystone_tiers_config.lua arrivals: audit_waystone_maps.py BASE --arrivals prints them)'
    if a.get('free') is False:
        return SKIP, 'no waystone map is free for the testers: %s' % (a.get('why') or 'in use')
    if a.get('freeTierLevel') is not None and have + WSMAP_LEVEL_SLACK < int(a['freeTierLevel']):
        return SKIP, 'level %d: the free waystone map is tier %s (level %s)' % (have, a.get('freeTier'), a['freeTierLevel'])
    return None


def wsmap_problems(s, trace):
    """[text] for one inside-a-map answer: a player in the testers' map, a monster of the map not at the level of the run's tier. Keeps the fall of the
    monster count (the kills) in the trace"""
    out = []
    run = s.get('run') or {}
    if int(run.get('players') or 0) > 0:
        out.append('%s player(s) are in the waystone map of the testers' % run['players'])
    if run.get('monsterLevel') is not None and run.get('tierLevel') is not None and int(run['monsterLevel']) != int(run['tierLevel']):
        out.append('a monster of the map is level %s, the run is tier %s (level %s)' % (run['monsterLevel'], run.get('tier'), run['tierLevel']))
    if isinstance(run.get('monsters'), int):
        trace['mon0'] = run['monsters'] if trace.get('mon0') is None else trace['mon0']
        trace['kills'] = max(trace.get('kills', 0), trace['mon0'] - run['monsters'])
        trace['tier'], trace['tier_level'] = run.get('tier'), run.get('tierLevel')
        trace['map'] = run.get('map')
    return out


def wsmap_walk_verdict(t):
    """(status, text) from the trace of a walked map: faults, kills, tier, tier_level, map, fought, stuck, died, came, steps, secs, level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    how = solo_text(t, 'map')
    if t.get('kills', 0) >= WSMAP_NEED:
        return PASS, '%d monster(s) of map %s fell at tier %s (level %s) (%s)' % (t['kills'], t.get('map'), t.get('tier'), t.get('tier_level'), how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in the waystone map and killed none (damage, targets or the monsters)' % t['fought']
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot was out of the map before it killed a monster: a fall (level %s against tier %s), or the server\'s guard sent it out (a player came)' % (
            t.get('level', '?'), t.get('tier', '?'))
    return SKIP, 'only %d of %d monster(s) fell in %d s (%s)' % (t.get('kills', 0), WSMAP_NEED, t.get('secs', 0), how)


def wsendgame_verdict(a):
    """(status, text) from the answer of `!tester wsendgame` (O666, closed mode): 25 tiers in 4 bands, the four band bosses' monster types loaded
    by the engine, the corruption pool known to the waystone modifiers, the Void Orb registered, the onRunCleared hook there"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester wsendgame'
    if a.get('err'):
        return SKIP, 'wsendgame: %s' % str(a['err'])[:80]
    faults = []
    if a.get('tiers') != 25 or a.get('bands') != 4:
        faults.append('%s tiers in %s bands (want 25 in 4)' % (a.get('tiers'), a.get('bands')))
    bosses = a.get('bossTypes') or []
    missing = [b.get('name') for b in bosses if not b.get('loaded')]
    if len(bosses) != 4 or missing:
        faults.append('band boss monster types not loaded: %s' % (', '.join(str(m) for m in missing) or 'none listed'))
    c = a.get('corrupt') or {}
    if not c.get('pool') or c.get('known') != c.get('pool'):
        faults.append('corruption pool: %s of %s keys known to the waystone modifiers' % (c.get('known'), c.get('pool')))
    if not c.get('orbLoaded'):
        faults.append('the Void Orb is not a crafting orb')
    if not a.get('hook'):
        faults.append('ChaosWaystoneTiers.onRunCleared is missing')
    if faults:
        return FAIL, '; '.join(faults[:3])
    at = a.get('atlas') or {}
    return PASS, '25 tiers, 4 band bosses loaded, %d corruption keys, Void Orb, hook (atlas: %s points, %s free)' % (c.get('pool', 0), at.get('points'), at.get('free'))


async def check_wsendgame(io, name, cls, level):
    """O666, closed mode: asks the helper what the waystone endgame holds (reads only; nothing is walked or changed)"""
    a = await io.helper('wsendgame', 'wsendgame', ANSWER)
    status, text = wsendgame_verdict(a)
    return Result('wsendgame', name, cls, status, text)


async def check_wsmap_walk(io, name, cls, level):
    """walks to the temple, enters a free waystone map (the TEST ONLY stand-in of the pads), clears monsters by the engine's path, leaves"""
    key = 'wsmap_walk'
    a = await io.helper('wsmap state', 'wsmap', ANSWER)
    refused = wsmap_refusal(a, level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'came': 'foot', 'fallbacks': fallbacks, 'level': a.get('level'),
             'kills': 0}
    io.raid_mode([name], True, keep_flee=True)
    try:
        why = await solo_to_temple(io, r, trace, fallbacks)
        if why:
            return Result(key, name, cls, SKIP, why, fallbacks)
        e = await io.helper('wsmap enter %d' % int(a.get('freeTier') or 1), 'wsmap', HELPER_WAIT)
        if not isinstance(e, dict):
            return Result(key, name, cls, SKIP, 'no answer to !tester wsmap enter', fallbacks)
        if e.get('err'):
            return Result(key, name, cls, SKIP, 'wsmap enter: %s' % str(e['err'])[:80], fallbacks)
        fallbacks.append('teleport: the waystone device\'s pads and teleport are base code')
        trace['came'] = 'helper'
        await io.sleep(SETTLE)
        await solo_play(io, r, trace, {
            'system': 'wsmap', 'budget': WSMAP_BUDGET, 'problems': wsmap_problems, 'done': lambda t: t.get('kills', 0) >= WSMAP_NEED,
            'made': lambda t: t.get('kills', 0) > 0,
            'mark': lambda s: ((s.get('run') or {}).get('monsters'), (s.get('run') or {}).get('nearestHp'))})
        await io.helper('wsmap close', 'wsmap', ANSWER)
        again = await io.helper('wsmap state', 'wsmap', ANSWER)
        if isinstance(again, dict) and again.get('inside'):
            trace['faults'].append('the bot is still inside the waystone map after the close')
        status, text = wsmap_walk_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('wsmap close', 'wsmap', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')




# ------------------------------------------------------------------------------------------------ O655: ascension, spells, tales, tasks, gathering, settings
# The Ascendant Oracle's quest on foot (the Calling, the Proof of Strength, the Trial, the Choice), the support spells of the class, Archivist Maelis's
# tales, the kill task board, gathering with a pick or a sickle, and the settings windows (pouch rules, the Auto Seller, the stash, the Gambler's reroll).
# The windows are the bot's own requests; the modal windows of the Oracle and of the Archivist are answered by id (testers.py parse_modal,
# modal_answer: the 0xFA window the server sends and the 0xF9 answer a person's button press makes). Helper v20: `!tester ascend`, `!tester gather`.
ASC_ORACLE = 'Ascendant Oracle'
ASC_TRIAL_MODAL = 7101      # ascension_quest_config.lua modal
ASC_CHOICE_MODAL = 7102
ASC_CONFIRM_BASE = 7110     # + the vocation id
ASC_ENTER_WAIT = 10.0       # seconds from the press of Enter to standing inside the trial
ASC_TRIAL_BUDGET = 240.0    # seconds the trial is played at most (its own limit is 180 s)
ASC_BACK_WAIT = 16.0        # seconds from the win to the Oracle again (the exit comes after 6 s)
ASC_STEPS = ('calling', 'proof', 'trial', 'locked', 'choice')


def ascension_refusal(a, level=0):
    """(status, text) when this bot must not play the check, else None: from its `!tester ascend` answer"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester ascend (old helper file)'
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    if a.get('enabled') is False:
        return SKIP, 'the ascension quest is closed'
    if a.get('ascended'):
        return SKIP, '%s is an ascended class already' % (a.get('vocName') or 'the class')
    if not a.get('eligible'):
        if a.get('why') == 'level':
            return SKIP, 'level %s: the ascension needs level %s' % (a.get('level') or level, a.get('minLevel'))
        return SKIP, 'the class has no ascension (%s)' % (a.get('why') or 'no line')
    if int(a.get('stage') or 0) >= 4:
        return SKIP, 'the quest is done already (stage %s)' % a.get('stage')
    if a.get('inside'):
        return SKIP, 'the bot is inside a trial already'
    return None


def asc_choice_plan(choices):
    """(locked, allowed): the choices of the Oracle's window the account may not use (the class lock: they must be refused) and the ones it may (the
    first of them is taken), each as the probe lists it ({i, word, id, name, allowed})"""
    rows = [c for c in choices or [] if isinstance(c, dict) and isinstance(c.get('id'), int) and isinstance(c.get('i'), int)]
    return [c for c in rows if not c.get('allowed')], [c for c in rows if c.get('allowed')]


def ascension_verdict(t):
    """(status, text) from the trace: faults, done (the stages that passed, in order), why (where it stopped), refused (the locked classes the Oracle
    refused), from / to (the class before and after), fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    note = ('; teleport in place of walking: ' + ', '.join(t['fallbacks'])) if t.get('fallbacks') else ''
    done = t.get('done') or []
    if not done:
        return SKIP, '%s%s' % (t.get('why') or 'no step of the ascension was played', note)
    text = 'steps: %s' % ', '.join(done)
    if t.get('refused'):
        text += '; the class lock refused %s' % ', '.join(t['refused'])
    if t.get('to'):
        text += '; %s became %s' % (t.get('from'), t['to'])
    if t.get('why'):
        text += ' (stopped: %s)' % t['why']
    return PASS, text + note


async def asc_look(io):
    a = await io.helper('ascend state', 'ascend', ANSWER)
    return a if isinstance(a, dict) and not a.get('err') else None


NPC_TALK = {}   # O656: npc name -> the asyncio.Lock of the bot that is talking to it (one focus at a time in the base NPC library)


async def npc_talk_begin(io, npc):
    """O656: one bot talks to one NPC at a time: ten bots said "hi" at the same Archivist in the same seconds and the NPC kept the first focus,
    answered the second with "Another page left blank." (the walk-away line) and the rest with nothing. A person waits for the one before"""
    lock = NPC_TALK.setdefault(npc, asyncio.Lock())
    await lock.acquire()
    held = getattr(io, 'npc_held', None)
    if held is None:
        held = []
        try:
            io.npc_held = held
        except AttributeError:
            pass
    held.append(lock)


async def npc_talk_end(io, bye=True):
    """O656: says bye (the NPC drops its focus) and lets the next bot at the NPC talk"""
    held = list(getattr(io, 'npc_held', None) or [])
    if not held:
        return
    if bye:
        try:
            if io.alive():
                await io.say('bye', NPC_CHANNEL)   # O840: a greeted NPC hears its words in the NPC channel only
                await io.sleep(1.2)
        except Exception:   # noqa: BLE001 - the lock must go even when the bot is gone
            pass
    io.npc_held[:] = []
    for lock in held:
        if lock.locked():
            lock.release()


async def asc_greet(io, npc=None):
    if npc:
        await npc_talk_begin(io, npc)
    # O656: the talk of a player is limited to one line a second or so ("You are exhausted."): the greeting waits for the NPC's answer, then a pause
    said = getattr(io, 'said_and_heard', None)
    if said is None:
        await io.say('hi')
        await io.sleep(1.0)
        return []
    heard = await said('hi', 2.0)
    await io.sleep(1.5)
    return heard


async def check_ascension_walk(io, name, cls, level):
    """the class ascension as a person plays it: the Calling (words to the Oracle), the Proof of Strength (the TEST ONLY credit: a rare monster does not
    come on demand), the Trial (the modal window answered, the guardian fought), the Choice (a class the account has locked is refused, then an open one)"""
    key = 'ascension_walk'
    a = await io.helper('ascend state', 'ascend', ANSWER)
    refused = ascension_refusal(a, level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'done': [], 'why': None, 'refused': [], 'from': a.get('vocName'), 'to': None, 'fallbacks': fallbacks, 'steps': 0, 'fought': 0.0,
             'stuck': None, 'died': False, 'secs': 0, 'level': a.get('level'), 'boss_seen': False, 'hp': None, 'system': 'ascend'}
    io.raid_mode([name], True, keep_flee=True)
    try:
        why, notes = await chore_walk(io, name, ASC_ORACLE, 1)
        fallbacks.extend(notes)
        if why:
            return Result(key, name, cls, SKIP, why, fallbacks)
        await io.sleep(SETTLE)
        # 1 the Calling
        if int(a.get('stage') or 0) == 0:
            hi = await asc_greet(io, ASC_ORACLE)
            said = await io.said_and_heard('ascension', 2.5, NPC_CHANNEL)
            b = await asc_look(io)
            await npc_talk_end(io)
            if b is None or int(b.get('stage') or 0) != 1:
                trace['faults'].append('the bot asked the %s about its ascension and the quest is at stage %s, not the Proof of Strength (heard: %s)' % (
                    ASC_ORACLE, (b or {}).get('stage'), ' | '.join(str(h)[:60] for h in (list(hi or []) + list(said or []))[:5]) or 'nothing'))
                return Result(key, name, cls, FAIL, '; '.join(trace['faults']), fallbacks)
            trace['done'].append('calling')
            a = b
        # 2 the Proof of Strength
        if int(a.get('stage') or 0) == 1:
            g = await io.helper('ascend proof', 'ascend', HELPER_WAIT)
            if not isinstance(g, dict) or g.get('err'):
                trace['why'] = 'proof of strength: %s' % str((g or {}).get('err') or 'no answer')[:70]
            elif int(g.get('stage') or 0) != 2:
                trace['faults'].append('the proof of strength was credited (%s of %s) and the quest stays at stage %s' % (g.get('proof'), g.get('needed'), g.get('stage')))
            else:
                trace['done'].append('proof')
                a = g
        if trace['faults'] or int(a.get('stage') or 0) < 2:
            status, text = ascension_verdict(trace)
            return Result(key, name, cls, status, text, fallbacks)
        # 3 the Trial
        if int(a.get('stage') or 0) == 2:
            if int(a.get('wait') or 0) > 0:
                trace['why'] = 'the trial is closed for %s s after the last attempt' % a.get('wait')
            elif int(a.get('free') or 0) - 1 < int(a.get('reserve') or 0) and a.get('tester', True):
                trace['why'] = 'the trial chambers are kept for the players (%s free, %s reserved)' % (a.get('free'), a.get('reserve'))
            else:
                await asc_greet(io, ASC_ORACLE)
                win, heard = await io.say_modal('trial', (ASC_TRIAL_MODAL,), 5.0, NPC_CHANNEL)
                await npc_talk_end(io)
                if win is None:
                    trace['why'] = 'the Oracle opened no trial window (%s)' % (heard[0][:60] if heard else 'it said nothing')
                else:
                    _, heard = await io.modal_answer(ASC_TRIAL_MODAL, 1, 0, 1.0)
                    s, waited = None, 0.0
                    while waited <= ASC_ENTER_WAIT and io.alive():
                        s = await asc_look(io)
                        if isinstance(s, dict) and s.get('inside'):
                            break
                        await io.sleep(1.0)
                        waited += 1.0
                    if not (isinstance(s, dict) and s.get('inside')):
                        trace['why'] = 'Enter was pressed and the trial did not open (%s)' % (heard[0][:60] if heard else 'no message')
                    else:
                        await solo_play(io, r, trace, asc_play_config(trace))
                        await io.helper('ascend close', 'ascend', ANSWER)
                        waited = 0.0
                        while waited <= ASC_BACK_WAIT and io.alive():
                            a = await asc_look(io) or a
                            if not a.get('inside'):
                                break
                            await io.sleep(1.0)
                            waited += 1.0
                        a = await asc_look(io) or a
                        if int(a.get('stage') or 0) >= 3:
                            trace['done'].append('trial')
                        elif trace.get('died'):
                            trace['why'] = 'the bot fell in the trial (level %s)' % trace.get('level')
                        else:
                            trace['why'] = 'the guardian was not broken in %d s (stage %s, cooldown %s s)' % (trace.get('secs', 0), a.get('stage'), a.get('wait'))
        if trace['faults'] or int(a.get('stage') or 0) < 3:
            status, text = ascension_verdict(trace)
            return Result(key, name, cls, status, text, fallbacks)
        # 4 the Choice: the classes the account has locked are refused first, then the first open one is taken
        locked, allowed = asc_choice_plan(a.get('choices'))
        allowed = asc_choice_order(allowed, ASC_WANT.get(name))   # O685: a pinnacle bot takes the class of the plan
        await asc_look(io)
        for kind, c in [('locked', x) for x in locked[:1]] + [('allowed', x) for x in allowed[:1]]:
            why, notes = await chore_walk(io, name, ASC_ORACLE, 1)
            fallbacks.extend(notes)
            if why:
                trace['why'] = why
                break
            await asc_greet(io, ASC_ORACLE)
            win, heard = await io.say_modal('choice', (ASC_CHOICE_MODAL,), 5.0, NPC_CHANNEL)
            await npc_talk_end(io)
            if win is None:
                trace['why'] = 'the Oracle opened no choice window (%s)' % (heard[0][:60] if heard else 'it said nothing')
                break
            if len(win.get('choices') or []) != len(a.get('choices') or []):
                trace['faults'].append('the choice window lists %d classes, the quest has %d' % (len(win.get('choices') or []), len(a.get('choices') or [])))
                break
            conf, heard = await io.modal_answer(ASC_CHOICE_MODAL, 1, c['i'], 3.0, (ASC_CONFIRM_BASE + c['id'],))
            if conf is None:
                trace['faults'].append('%s was chosen in the Oracle\'s window and no confirmation came (%s)' % (c.get('name'), heard[0][:60] if heard else 'no message'))
                break
            _, heard = await io.modal_answer(conf['id'], 1, 0, 3.0)
            b = await asc_look(io)
            if b is None:
                trace['why'] = 'no look after the choice'
                break
            if kind == 'locked':
                if int(b.get('voc') or 0) == c['id'] or b.get('ascended'):
                    trace['faults'].append('%s is locked for the account and the Oracle ascended the bot to it' % c.get('name'))
                    break
                trace['refused'].append('%s (%s)' % (c.get('name'), (heard[0][:50] if heard else 'no text')))
                trace['done'].append('locked')
                a = b
            else:
                if not b.get('ascended') or int(b.get('voc') or 0) != c['id'] or int(b.get('stage') or 0) != 4:
                    trace['faults'].append('%s was confirmed and the bot is %s at stage %s' % (c.get('name'), b.get('vocName'), b.get('stage')))
                    break
                trace['done'].append('choice')
                trace['to'] = b.get('vocName')
        if not allowed and not trace['faults']:
            trace['why'] = 'every class of the line is locked for the account (the refusal was proved)'
        status, text = ascension_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.helper('ascend close', 'ascend', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


def asc_play_config(trace):
    trace['system'] = 'ascend'
    return {'system': 'ascend', 'budget': ASC_TRIAL_BUDGET, 'problems': boss_problems, 'done': lambda t: False,
            'stop': lambda s, t: int(s.get('stage') or 0) >= 3, 'made': lambda t: bool(t.get('boss_seen')),
            'mark': lambda s: ((s.get('run') or {}).get('bossHp'), (s.get('run') or {}).get('adds'))}


# the support spells of the class, cast (loadtest.rotation_for skips them: the attack rotation is all a bot casts), and the learned-spell rule
SPELL_CASTS = 6        # support / healing spells cast at most
SPELL_LEARN_CASTS = 2  # needlearn spells tried at most
SPELL_GAP = 2.7        # seconds between two casts (the group cooldown of a support spell is 2 s)
# the exact refusal lines of the engine (tester_core.FAILURES holds the same texts): a bare word such as "soul" also matched the bot's own
# speech and the server's other lines (Soul Harvest, id 379, read as refused in live run 50880851331)
SPELL_REFUSALS = (('unknown', ('you need to learn this spell first', 'you must learn this spell', 'not learned')),
                  ('vocation', ('your vocation cannot use this spell',)), ('premium', ('you need a premium account',)),
                  ('level', ('you do not have enough level', 'you do not have enough magic level')),
                  ('mana', ('you do not have enough mana',)), ('exhausted', ('you are exhausted',)),
                  ('soul', ('you do not have enough soul',)), ('not possible', ('sorry, not possible',)),
                  ('no target', ('you can only use it on creatures', 'you can only use this rune on creatures', 'a target is required',
                                 'target lost')),
                  # live run 51024520874: a targeted cast refused with an engine text outside this list read as "no refusal"
                  ('too far', ('too far away', 'destination is out of range', 'destination is out of reach', 'creature is not reachable',
                               'there is no way')),
                  ('weapon', ('you need to equip a weapon', 'you need a weapon', 'you need a shield for')),
                  ('companion', ('you have no companion out',)), ('room', ('there is not enough room',)),
                  ('blocked', ('you may not attack this player', 'you may not attack this creature', 'you cannot throw there',
                               'you can not throw there', 'you cannot use this object', 'you are not allowed to attack', 'you cannot attack')),
                  ('chi', ('you have no chi',)), ('pz', ('not permitted in a protection zone',)),
                  ('muted', ('you are still muted', 'you are muted')),
                  ('party', ('heals only you or a member of your party',)))
SPELL_BAD = ('unknown', 'vocation', 'premium')   # a refusal of a spell the class lists: a bug; every other kind only holds the cast back


def spell_refusal(texts):
    """the kind of refusal (SPELL_REFUSALS) the server's text lines of a cast hold, or None when no refusal was recognized"""
    for t in texts or []:
        low = str(t).lower()
        for kind, words in SPELL_REFUSALS:
            if any(w in low for w in words):
                return kind
    return None


def spell_support_pick(spells, level, count=SPELL_CASTS):
    """the support and healing spells of the class a person casts by hand: not an attack, no parameter, no target, no learning, at the level; one row
    per words, the higher level first"""
    out, seen = [], set()
    for s in sorted(spells or [], key=lambda s: (-int(s.get('level') or 0), str(s.get('words')))):
        if s.get('group') in ('attack', '', None) or s.get('needlearn') or s.get('params') or s.get('needtarget'):
            continue
        if int(s.get('level') or 0) > int(level or 0) or s.get('words') in seen:
            continue
        seen.add(s['words'])
        out.append(s)
        if len(out) >= count:
            break
    return out


def spell_learn_pick(spells, level, count=SPELL_LEARN_CASTS):
    """the spells only a quest teaches (needlearn), at the level: the bot has not learned them and the server must say so"""
    out = [s for s in spells or [] if s.get('needlearn') and not s.get('params') and int(s.get('level') or 0) <= int(level or 0)]
    out.sort(key=lambda s: (int(s.get('level') or 0), str(s.get('words'))))
    return out[:count]


def spell_support_verdict(cast, learn):
    """(status, text): cast: [(spell, kind of refusal or None)] of the support spells, learn: the same for the needlearn ones. A spell the class lists that the
    server calls unknown, of another vocation or premium is a bug; a needlearn spell that is not refused as unlearned is a note (silence is not proof)"""
    if not cast and not learn:
        return SKIP, 'the class lists no support spell and no learned spell at its level'
    bad = [(s, k) for s, k in cast if k in SPELL_BAD]
    if bad:
        return FAIL, 'the server refuses a spell the class lists: %s' % ', '.join('%s (%s)' % (s.get('words'), k) for s, k in bad)
    done = [s for s, k in cast if k is None]
    held = [s for s, k in cast if k is not None]
    taught = [s for s, k in learn if k == 'unknown']
    quiet = [s for s, k in learn if k is None]
    parts = []
    if cast:
        parts.append('%d of %d support spell(s) cast with no refusal (%s)' % (len(done), len(cast), ', '.join(str(s.get('words')) for s in done[:4]) or 'none'))
    if held:
        parts.append('%d held back by %s' % (len(held), '/'.join(sorted({k for s, k in cast if k is not None}))))
    if learn:
        parts.append('%d of %d learned-spell(s) refused until the quest teaches them%s' % (len(taught), len(learn), (', %d cast without a word' % len(quiet)) if quiet else ''))
    if not done and not taught:
        return SKIP, '; '.join(parts) or 'no cast went through'
    return PASS, '; '.join(parts)


async def check_spell_support(io, name, cls, level):
    """casts the support and healing spells of the class by their words, as a person on the hotbar, and the spells only a quest teaches"""
    key = 'spell_support'
    spells = io.class_spells()
    if not spells:
        return Result(key, name, cls, SKIP, 'no spell list for the class')
    cast, learn = [], []
    for s in spell_support_pick(spells, level):
        heard = await io.said_and_heard(s['words'], SPELL_GAP)
        cast.append((s, spell_refusal(heard)))
    for s in spell_learn_pick(spells, level):
        heard = await io.said_and_heard(s['words'], SPELL_GAP)
        learn.append((s, spell_refusal(heard)))
    status, text = spell_support_verdict(cast, learn)
    return Result(key, name, cls, status, text)


# O982 (docs/NOVAS_MAGIAS.md 10.1 and 11): the new spells of every class, ids 256-444, nine a class (server/tools/new_spells.py). Lot 0 holds
# the outline: the bot casts each new spell of its class at its level by the words, on a monster when it needs a target, and the server must take
# it. Lot 9 adds what the live run proves beyond the words: the cooldown packet with the 16-bit id, the hit with the id's context, the heal,
# the buff bar row, the debuff icon of opcode 185, the aura in the party. No new spell at the level: SKIP.
# O998: with config.lua chaosWideSpellIds = false (the install default) register_spells.py leaves the new spells out of spells.xml as comments
# "NAME (id N) waits for chaosWideSpellIds"; the check reads those comments and names the switch instead of a bare "none". The live tester run
# turns the switch on in its run copy before install_all.py (unity_live_check.sh UL_WIDE_SPELL_IDS=1, set by live-testers.yml switch_on).
NEW_SPELL_FIRST, NEW_SPELL_LAST = 256, 444
HELD_NEW_SPELL = re.compile(r'<!--\s*(.*?) \(id (\d+)\) waits for chaosWideSpellIds')


def held_new_spells(text):
    """the ids of the new spells register_spells.py kept out of a spells.xml text while chaosWideSpellIds was false, sorted"""
    return sorted({int(i) for _, i in HELD_NEW_SPELL.findall(text or '') if NEW_SPELL_FIRST <= int(i) <= NEW_SPELL_LAST})


def new_spells_pick(spells, level):
    """the new spells of the class (an id in the O982 blocks) at the level, one row per words, in id order (the slot order A1 .. heal)"""
    out, seen = [], set()
    for s in sorted(spells or [], key=lambda s: (int(s.get('id') or 0), str(s.get('words')))):
        sid = s.get('id')
        if not isinstance(sid, int) or not NEW_SPELL_FIRST <= sid <= NEW_SPELL_LAST:
            continue
        # Guardian's Embrace (444) accepts the caster's own name. Never
        # invent a target for other parameterized spells.
        if (s.get('params') and sid != 444) or int(s.get('level') or 0) > int(level or 0) or s.get('words') in seen:
            continue
        seen.add(s.get('words'))
        out.append(s)
    return out


def new_spells_verdict(cast, held=()):
    """(status, text): cast = [(spell, kind of refusal or None)], held = the new spell ids spells.xml keeps as comments (held_new_spells). A
    listed new spell the server calls unknown, of another vocation or premium is a bug (the line is missing); mana and cooldown hold a cast back;
    none at the level is a SKIP, with the switch named when the install held them back (O998)"""
    if not cast and held:
        return SKIP, ('%d new spell(s) (ids %d-%d) are out of spells.xml: config.lua chaosWideSpellIds is false, so register_spells.py kept them '
                      'as comments (the live run sets it with UL_WIDE_SPELL_IDS=1, live-testers.yml switch_on; the VPS: widespellids-on, then the '
                      'install step spells)' % (len(held), min(held), max(held)))
    if not cast:
        return SKIP, 'no new spell (ids %d-%d, O982) of the class at its level in spells.xml' % (NEW_SPELL_FIRST, NEW_SPELL_LAST)
    bad = [(s, k) for s, k in cast if k in SPELL_BAD]
    if bad:
        return FAIL, 'the server refuses a new spell the class lists (is chaosWideSpellIds on?): %s' % ', '.join(
            '%s %s (%s)' % (s.get('id'), s.get('words'), k) for s, k in bad)
    done = [s for s, k in cast if k is None]
    held = sorted({k for s, k in cast if k is not None})
    text = '%d of %d new spell(s) cast with no refusal (%s)' % (len(done), len(cast), ', '.join(str(s.get('id')) for s in done) or 'none')
    if held:
        text += '; held back by %s' % '/'.join(held)
        text += '; refusals ' + ', '.join('%s=%s' % (s['id'], k) for s, k in cast if k)
    return (PASS if not held else SKIP), text


async def check_new_spells(io, name, cls, level):
    """Keep background casts out of the spell observation window, including the initial group cooldown."""
    bot = getattr(io, 'bot', None)
    if bot is None:
        return await probe_new_spells(io, name, cls, level)
    # probing_spells also holds the bot's own heal spell and health potion above TC.DRAG_HOLD_HEALTH (testers.py keep_alive): each shares the
    # healing group or the next action with a probed cast; drag_quiet holds the mana potion and the shield the same way
    previous = getattr(bot, 'rotation_paused', False), getattr(bot, 'probing_spells', False), getattr(bot, 'drag_quiet', False)
    bot.rotation_paused, bot.probing_spells, bot.drag_quiet = True, True, True
    held = hasattr(io, 'raid_mode')
    if held:   # F2: held at the hunt (no walk away, flee only as the last resort), as the other checks that stand and cast
        io.raid_mode([name], True, keep_flee=True)
    try:
        await io.sleep(SPELL_GAP)
        return await probe_new_spells(io, name, cls, level)
    finally:
        bot.rotation_paused, bot.probing_spells, bot.drag_quiet = previous
        if held:
            io.raid_mode([name], False)


NEW_SPELL_HURT = 75        # percent of health the TEST ONLY `spellup hurt` leaves before a new heal: above TC.HEAL_AT 70, so the bot's own heal stays off
NEW_SPELL_NO_BOX = (0, 0, -1, -1, 255)   # a tap box with no tile: the tap keeps only the 0xA4 cooldown packets (tester_core.WorldTap)
NEW_SPELL_ATTACKS = ('A1', 'A2', 'A3', 'A4', 'A5')
NEW_SPELL_SLOTS = None     # {id: (slot, key)} of the line configs, read once (new_spells_slots)


def new_spells_slots():
    """{spell id: (slot, spell key)} of the new spells from the line configs (server/tools/new_spells.py); {} when they cannot be read"""
    global NEW_SPELL_SLOTS
    if NEW_SPELL_SLOTS is None:
        try:
            import new_spells as NS
            NEW_SPELL_SLOTS = {i: (NS.class_of(i)[1], k) for k, i in NS.specs().items()}
        except (ImportError, OSError, ValueError):
            NEW_SPELL_SLOTS = {}
    return NEW_SPELL_SLOTS


def buff_bar_keys(msg):
    """the keys of the rows of a buff bar `full` answer (io.request's {action, data = {list = [{k, ...}]}}, buffbar.lua), None when no list came"""
    data = msg.get('data') if isinstance(msg, dict) and 'action' in msg else msg
    if not isinstance(data, dict) or not isinstance(data.get('list'), list):
        return None
    return {str(e.get('k')) for e in data['list'] if isinstance(e, dict)}


def debuff_own(data):
    """True when a debuff icon message `d` (opcode 185, debuff_icons_core.lua: l = {monster id, {kind, ms, stacks, own, ...}, ...}) names a
    debuff of the watcher itself (own = 1) on some monster"""
    rows = data.get('l') if isinstance(data, dict) else None
    for p in (rows or [])[1::2]:
        if isinstance(p, list) and any(p[i] == 1 for i in range(3, len(p), 4)):
            return True
    return False


def debuff_merge(book, data):
    """book {monster id: payload}: a debuff icon message `d` (opcode 185) laid over it; a message names only the monsters whose icons changed,
    an empty payload ({} or []) is a monster with no icon any more"""
    rows = data.get('l') if isinstance(data, dict) else None
    rows = rows if isinstance(rows, list) else []
    for i in range(0, len(rows) - 1, 2):
        book[rows[i]] = rows[i + 1] if isinstance(rows[i + 1], list) else []
    return book


def debuff_own_rows(book):
    """{(monster id, kind): ms left} of the watcher's own icons (own = 1) of a merged book (debuff_merge); ms 0 is no known end"""
    out = {}
    for mid, p in book.items():
        for i in range(0, len(p) - 3, 4):
            if p[i + 3] == 1:
                out[(mid, p[i])] = int(p[i + 1] or 0)
    return out


def debuff_new_own(before, after):
    """True when `after` (debuff_own_rows) holds an own icon `before` did not, or one whose time left grew (the cast refreshed it: a held icon
    only counts down between the two reads)"""
    return any(k not in (before or {}) or (ms and ms > (before or {})[k]) for k, ms in (after or {}).items())


NEW_SPELL_ICON_POLLS = 6   # reads of the debuff icons 0.25 s apart after a resync: the server scans every 500 ms (debuff_icons_config.lua scanMs)


async def debuff_snapshot(io):
    """the watcher's own debuff icons now (debuff_own_rows), None when the bot reads no message. The hello `on` makes the server forget what it
    told the bot (debuff_icons.lua), so its next scan sends every monster in view with icons; the messages of the window are merged. Only the
    newest message was read before, and a later one for another monster (or none: K.changes sends nothing for an unchanged icon) hid the own
    icon of the cast"""
    if not hasattr(io, 'last_message'):
        return None
    seen = io.last_message('debuffIcons', 'd')
    await io.request('debuffIcons', 'hello', {'on': 1}, ('cfg',), ANSWER)
    book = {}
    for _ in range(NEW_SPELL_ICON_POLLS):
        await io.sleep(0.25)
        d = io.last_message('debuffIcons', 'd')
        if d is not seen:
            seen = d
            debuff_merge(book, d)
    return debuff_own_rows(book)


def new_spells_proofs(rows, casts, hits, cooldowns, asked=False):
    # cooldowns: {spell id: ms}; only the ids this check cast whose time is near their cooldown count (cooldown_matches), so stray bytes of
    # another packet never turn `wide` on
    """(bad, notes, unread, done) of the lot 9 proofs (unread: a proof asked and not read, a SKIP). rows: [{s, slot, refusal, heal (before %, after %), bar, icon, ally}] (a key missing: not asked,
    None: asked and not read); casts / hits: {spell id: n} of `spellup log` (the cast event of engine patch 0008 and the hits ChaosCombatLog
    credits to the id); cooldowns: the ids of the 16-bit 0xA4 packets the bot read. A spell said with no refusal the server did not run, an
    attack with no hit of its id, a heal that healed nothing, a buff or aura with no bar row, a debuff with no own icon, an aura the party member
    does not hold is a bug; a 0xA4 is a bug only when the connection read 16-bit ones for other ids (else the login asked no wide ids)"""
    bad, notes, done = [], [], {'cast': 0, 'hit': 0, 'heal': 0, 'bar': 0, 'icon': 0, 'ally': 0, 'cooldown': 0}
    unread = []
    seen = cooldown_matches(rows, cooldowns)
    # asked: the bot's login set capability bit 6 on a server with chaosWideSpellIds on, so every cast must bring its 16-bit 0xA4 (an id above
    # 255); else two cast ids with their own time show the login read 16-bit packets
    wide = asked or len(seen) >= 2
    for r in rows:
        if r.get('contradiction'):
            bad.append('%s refused "%s" with the bot off a protection zone and Rats beside it (heard: %s)' % (
                r['s'].get('id'), r['contradiction'], ' | '.join(r.get('heard') or []) or 'nothing'))
        if r.get('refusal') is not None:
            continue
        sid, slot = r['s'].get('id'), r.get('slot')
        if not casts.get(sid) and sid not in seen:   # F1: a 0xA4 of the id with its own time proves the cast the counter missed
            bad.append('%s said with no refusal and the server ran no cast of the id (heard: %s)' % (
                sid, ' | '.join(r.get('heard') or []) or 'nothing'))
            continue
        if not casts.get(sid):
            notes.append('%s: no cast event counted, its 0xA4 proves the cast' % sid)
        done['cast'] += 1
        sample = r.get('sample') or {}
        if 'missed' in r:
            m = r['missed']
            notes.append('%s missed once: target from %s to %s, cast again' % (sid, m.get('pos'), m.get('readPos')))
        if sid in (257, 364):
            p, q = sample.get('bot'), sample.get('pos')
            distance = max(abs(p[0] - q[0]), abs(p[1] - q[1])) if p and q and p[2] == q[2] else None
            notes.append('%s precast bot=%s dir=%s target=%s pos=%s distance=%s accepted=%s target damage=%s id hits=%s' % (
                sid, p, sample.get('dir'), sample.get('target'), q, distance, sample.get('accepted'),
                sample.get('damage'), hits.get(sid, 0)))
            notes.append('%s read bot=%s pos=%s' % (sid, sample.get('readBot'), sample.get('readPos')))
            if not hits.get(sid):
                bad.append('%s (%s) hit nothing with its id' % (sid, slot))
            elif not sample.get('accepted') or not sample.get('target') or distance is None:
                unread.append('%s: no accepted cast with a located target' % sid)
            elif sample.get('damage', 0) <= 0:
                bad.append('%s: no damage to the precast target' % sid)
            elif sid == 257 and (q[0] - p[0], q[1] - p[1]) != {0: (0, -1), 1: (1, 0), 2: (0, 1), 3: (-1, 0)}.get(sample.get('dir')):
                unread.append('257: target off axis at precast')
            else:
                done['hit'] += 1
        elif slot in NEW_SPELL_ATTACKS:
            if hits.get(sid):
                done['hit'] += 1
            elif r.get('target'):   # the test's own precondition failed (no Rat beside the bot, a protection zone): not proven, no bug
                unread.append('%s (%s): %s' % (sid, slot, r['target']))
            else:
                bad.append('%s (%s) hit nothing with its id' % (sid, slot))
        if 'heal' in r:
            h0, h1 = r['heal'][:2]
            rise = r['heal'][2] if len(r['heal']) > 2 else 0
            healed = r.get('healed')   # F4: the health the server's heal gave (helper v80 `spellup log` heals), None from an older helper
            hmax = r.get('hmax')
            floor = max(2, (int(hmax) * NEW_SPELL_HEAL_FLOOR + 99) // 100) if hmax else 2
            hp, maximum = sample.get('hp'), sample.get('max')
            restored = sample.get('restored')
            notes.append('%s hurt=%s%% precast=%s/%s self heal=%s' % (sid, h0, hp, maximum, restored))
            if h0 is None or h0 >= 100 or not sample.get('accepted') or not maximum or hp is None:
                unread.append('%s: missing wound or accepted precast sample' % sid)
            elif not 0 < hp < maximum:
                bad.append('%s: not wounded at precast (%s/%s)' % (sid, hp, maximum))
            elif healed is None or restored is None:
                unread.append('%s: effective server heal not read' % sid)
            elif min(healed, restored) <= 0:
                bad.append('%s healed nothing (%s%% -> %s%%, biggest rise %s), server heal total %s, self %s' % (
                    sid, h0, h1, rise, healed, restored))
            elif min(healed, restored) < floor:   # F4: a heal that gave a point or two is a broken heal, not a proof
                bad.append('%s healed only %d health on the server, under %d (%d%% of maximum %s)' % (
                    sid, min(healed, restored), floor, NEW_SPELL_HEAL_FLOOR, hmax if hmax else 'unknown'))
            else:
                done['heal'] += 1
                notes.append('%s healed %d health on the server (%s)' % (
                    sid, healed, '%d%% of maximum %d' % (healed * 100 // int(hmax), int(hmax)) if hmax else 'maximum unknown'))
        if slot == 'aura':
            notes.append('%s ally=%s class=%s distance=%s bot bar=%s ally bar=%s' % (
                sid, r.get('partner'), r.get('partner_class'), r.get('distance'), r.get('own_keys'), r.get('ally_keys')))
            if r.get('before') or r.get('after'):
                notes.append('%s ally timers before=%s after missing row=%s' % (sid, r.get('before'), r.get('after')))
            for side, field in (('bar', 'own_keys'), ('ally', 'ally_keys')):
                covered = [i for key, i in r.get('rivals', {}).items() if key in (r.get(field) or [])]
                if covered and r.get(side) is False:
                    unread.append('%s: %s covered by competing aura %s' % (sid, side, covered))
                    # The absent row still fails below.
        for k, what in (('bar', 'no buff bar row'), ('icon', 'no debuff icon of its own on opcode 185'), ('ally', 'the party member holds no aura row')):
            if k not in r:
                continue
            if k == 'icon' and r[k] is False and r.get('target'):
                unread.append('%s: %s' % (sid, r['target']))
                continue
            if r[k] is True:
                done[k] += 1
            elif r[k] is False:
                bad.append('%s: %s' % (sid, what))
            else:
                unread.append('%s: %s' % (sid, r[k] or (k + ' not read')))
        if sid in seen:
            done['cooldown'] += 1
        elif wide:
            bad.append('%s: no 16-bit 0xA4 cooldown packet' % sid)
    if not wide and done['cast'] > done['cooldown']:
        unread.append('no 16-bit 0xA4 cooldown read: the bot login asks no wide spell ids (src-patch 0079 sends none above 255 to it)')
    elif asked and done['cast']:
        notes.append('the login asked 16-bit spell ids (capability bit 6): %d of %d cast(s) brought a 0xA4 above id 255' % (done['cooldown'], done['cast']))
    return bad, notes, unread, done


def cooldown_matches(rows, cooldowns):
    """the ids of `rows` cast with no refusal whose 0xA4 time is within half of the spell's cooldown (spells.xml `cooldown`; any time when unknown)"""
    out = set()
    for r in rows:
        sid, want = r['s'].get('id'), int(r['s'].get('cooldown') or 0)
        got = cooldowns.get(sid)
        if r.get('refusal') is None and got and (not want or abs(got - want) <= want / 2):
            out.add(sid)
    return out


NEW_SPELL_ALLY_POOL = 5   # bots asked for when the first partner holds a competing aura (run 51434296857: 2 left four auras unproven)
NEW_SPELL_ALLY_BAND = (0.75, 1.34)   # F2: the partner's level as a share of the bot's: `spellup ally` takes the bot to the partner's hunt


async def new_spell_partner(io, name, level, aura_ids, kinds):
    """Reserve a clean source for all casts. Only ask for alternatives on a conflict."""
    lo, hi = NEW_SPELL_ALLY_BAND
    low, high = int(level * lo), int(level * hi) if level else None
    first = await io.partner(low, high) if hasattr(io, 'partner') else None
    if not first:
        return None, 'no partner in game for the aura'
    reason = 'partner aura timers not read'
    pool = [first]
    for attempt in range(2):
        chosen = None
        try:
            for other in pool:
                if high and hasattr(io, 'level_of') and io.level_of(other) > high:
                    continue
                state = await io.helper('spellup auras ' + other, 'spellup', ANSWER) or {}
                kinds.update(state.get('kinds') or {})
                if 'active' not in state or not all(str(i) in kinds for i in aura_ids):
                    continue
                wanted = {kinds[str(i)] for i in aura_ids}
                conflict = [i for i in state['active'] if kinds.get(str(i)) in wanted]
                peer = io.io_of(other) if hasattr(io, 'io_of') else None
                if getattr(getattr(peer, 'bot', None), 'probing_spells', False):
                    # partners() may return bots still casting their own spells.
                    conflict.extend(s['id'] for s in peer.class_spells() or []
                                    if kinds.get(str(s.get('id'))) in wanted)
                if not conflict:
                    chosen = other
                    return other, ''
                reason = '%s has active or pending competing aura %s' % (other, conflict)
        finally:
            if hasattr(io, 'release_partner'):
                for other in pool:
                    if other != chosen:
                        # release_partner discards both names. Keep the caster reserved with the chosen partner.
                        io.release_partner(other if chosen else name, other)
        if attempt or not hasattr(io, 'partners'):
            break
        pool = await io.partners(NEW_SPELL_ALLY_POOL, low)
    return None, reason


async def new_spell_ally(io, name, level, aura_ids, kinds):
    """a party member beside the bot for the aura: (its name or None, why). The bot joins it with the helper's `spellup ally` (TEST ONLY)"""
    other, reason = await new_spell_partner(io, name, level, aura_ids, kinds)
    if not other:
        return None, reason
    if not (hasattr(io, 'party_group') and await io.party_group([other])):
        if hasattr(io, 'release_partner'):
            io.release_partner(name, other)
        return None, 'the party could not be formed'
    await io.helper('spellup ally %s' % other, 'spellup', ANSWER)
    await io.sleep(SETTLE)
    return other, ''


NEW_SPELL_AURA_REACH = 4    # tiles: the radius of all 21 auras of the line configs; beside the bot within it and no row stays a FAIL


def health_now(io):
    hp = getattr(io, 'health', None)   # CheckIO.health is a property
    return hp() if callable(hp) else hp


async def new_spell_off_pz(io):
    """Require an explicit server reading, even after a successful teleport."""
    for attempt in range(3):
        a = await io.helper('mount state', 'mount', ANSWER)
        if isinstance(a, dict) and a.get('pz') is False:
            return True, ''
        if attempt == 0:
            await io.go('hunt')
        elif attempt == 1:
            await io.helper('spellup lane', 'spellup', ANSWER)
    return False, ('the bot stands in a protection zone at its hunt' if isinstance(a, dict) and a.get('pz')
                   else 'no confirmed protection zone state')


NEW_SPELL_HOP = 2.2          # seconds: the engine pacifies a player for its stair-hop delay (2 s) after a teleport; an attack spell said in it reads "exhausted"
NEW_SPELL_CD_WAIT = 61       # seconds at most waited for a spell's own cooldown before the one retry of an exhausted cast (the auras: 60 s)
NEW_SPELL_ALLY_POLLS = 8     # reads of the party member's bar 0.5 s apart after an aura (the aura think covers the party once a second)


async def new_spell_target(io, sid=None):
    """'' when a fresh TEST ONLY Rat stands beside the bot on an open lane off a protection zone (its target, pinned to its tile; a rain spell `sid`
    gets pinned Rats round it), else why not. A teleport to the lane waits out the stair-hop pacify first"""
    await io.helper('spellup mob clear', 'spellup', ANSWER)
    a = await io.helper('spellup lane rat' + (' %d' % sid if sid else ''), 'spellup', ANSWER)
    if not isinstance(a, dict) or a.get('ready') is not True or a.get('mob') != 1:
        return 'no verified adjacent Rat on an open lane' + (' (%s)' % str(a['err'])[:40] if isinstance(a, dict) and a.get('err') else '')
    if a.get('moved'):
        await io.sleep(NEW_SPELL_HOP)
    return ''


NEW_SPELL_TRIES = 6           # casts of one spell at most: the first and one recovery of each kind new_spell_recovery names
NEW_SPELL_LATE = (359, 364)   # one late strike on one tile (Final Bow, Grave Hand): a miss is cast once more, a second miss is a FAIL (live run 51434296857)
NEW_SPELL_HEAL_FLOOR = 2      # percent of the bot's maximum health the server's heal total must reach (F4: 1 health point is no heal)


def new_spell_recovery(refusal, proofs, targeted, used):
    """F1 / F5: what one more cast of a new spell recovers from after `refusal` (None: no refusal heard), or None to keep the result,
    or 'contradiction' (a pz / no target refusal again after the spot was made right). Each recovery once: `used` holds those done"""
    kind = {'exhausted': 'exhausted', 'muted': 'muted', 'chi': 'chi', 'too far': 'retarget', 'not possible': 'retarget',
            'blocked': 'retarget', 'room': 'retarget', 'pz': 'spot', 'no target': 'spot'}.get(refusal)
    if refusal is None:
        kind = 'silent' if proofs else None   # a self-cast too: 314, 335, 393, 411 were silent in live run 51024520874
    if kind is None or not proofs and kind not in ('exhausted', 'muted'):
        return None
    if refusal == 'not possible' and not targeted:
        kind = 'self'
    if kind in ('retarget', 'spot') and not targeted:
        return None
    if kind in used:
        return 'contradiction' if kind == 'spot' else None
    return kind


MUTED_RE = re.compile(r'muted for (\d+) second')


def muted_wait(heard):
    """seconds to wait out a mute: the time the server's line names (+0.5 s), else 5 s; capped"""
    for t in reversed(heard or []):
        m = MUTED_RE.search(str(t).lower())
        if m:
            return min(int(m.group(1)) + 0.5, NEW_SPELL_CD_WAIT)
    return 5.0


async def new_spell_hurt(io):
    """the Rats gone and the bot's health set to NEW_SPELL_HURT percent (TEST ONLY) before a heal: (health percent or None, maximum or None)"""
    await io.helper('spellup mob clear', 'spellup', ANSWER)   # the Rats hit the bot during the heal
    h = await io.helper('spellup hurt %d' % NEW_SPELL_HURT, 'spellup', ANSWER) or {}
    if h.get('hurt', 0) and h['hurt'] > 0 and h.get('max', 0) > 0:
        return int(h['hurt']) * 100 // int(h['max']), int(h['max'])
    return None, None


def new_spell_wait(s):
    """Wait out both cooldowns before retrying, less the gap already observed, capped."""
    cooldown = max(int(s.get('cooldown') or 0), int(s.get('groupcooldown') or 0))
    return max(0.0, min(cooldown / 1000.0 + 0.3, NEW_SPELL_CD_WAIT) - SPELL_GAP)


def heard_tail(heard, n=3):
    """the last `n` server lines of a cast, cut short, for the Result (the activity log keeps only the last 20000 lines of a run)"""
    return [str(t)[:90] for t in (heard or [])[-n:]]


def tap_drain(io, name, cds):
    """the 0xA4 cooldowns the tap read so far merged into `cds` {spell id: ms}; the tap is started again for the rest of the probe"""
    if not hasattr(io, 'tap_of'):
        return cds
    for e in io.tap_of(name) or []:
        if len(e) >= 4 and e[1] == 'cooldown':
            cds[e[2]] = e[3]
    io.tap_of(name, NEW_SPELL_NO_BOX)
    return cds


def new_spell_hits(lg):
    return {int(r[0]): int(r[8]) for r in lg.get('log') or [] if isinstance(r, (list, tuple)) and len(r) >= 9}


async def new_spell_ran(io, name, s, cds):
    """True when the server ran the cast of `s`: its 0xA4 cooldown came, or `spellup log` counts a cast of the id"""
    sid = s.get('id')
    if cooldown_matches([{'s': s, 'refusal': None}], tap_drain(io, name, cds)):
        return True
    lg = await io.helper('spellup log', 'spellup', ANSWER) or {}
    return any(isinstance(r, (list, tuple)) and len(r) >= 2 and int(r[0]) == sid and int(r[1]) > 0 for r in lg.get('casts') or [])


async def new_spell_stray(io, name, s, slot, heard, cds):
    """True when "Target lost." is no answer to the cast: the engine says it whenever the attacked creature leaves, and the server ran the cast
    (live run 51447509021: the self-cast 288 read as refused for no target). An attack must have hit too, else it is cast again"""
    if any(w in str(t).lower() for t in heard or [] for w in ('you can only use', 'a target is required')):
        return False
    if not await new_spell_ran(io, name, s, cds):
        return False
    if slot not in NEW_SPELL_ATTACKS:
        return True
    return bool(new_spell_hits(await io.helper('spellup log', 'spellup', ANSWER) or {}).get(s['id']))


async def say_debuff(io, words):
    """Bone Cage lasts 2 s. Sample during the 2.7 s group gap, before the icon expires."""
    seen = io.last_message('debuffIcons', 'd') if hasattr(io, 'last_message') else None
    early = {}
    task = asyncio.ensure_future(io.said_and_heard(words, SPELL_GAP))
    try:
        while not task.done():
            await asyncio.wait([task], timeout=0.15)
            if hasattr(io, 'last_message'):
                d = io.last_message('debuffIcons', 'd')
                if d is not seen:
                    seen = d
                    early.update(debuff_own_rows(debuff_merge({}, d)))
        return task.result(), early
    finally:
        task.cancel()


async def new_spell_beside(io, ally, row):
    """'' when the party member stands within NEW_SPELL_AURA_REACH of the bot on its floor (the bot steps beside it again first), else why not"""
    a = await io.helper('spellup ally %s' % ally, 'spellup', ANSWER)
    if not isinstance(a, dict):
        return ''
    row['distance'] = a.get('dist')
    if a.get('err'):
        return 'party member: %s' % str(a['err'])[:60]
    if a.get('sameFloor') is False or int(a.get('dist') or 0) > NEW_SPELL_AURA_REACH:
        return 'the party member stands %s tile(s) away%s, out of the aura' % (a.get('dist'), '' if a.get('sameFloor') is not False else ' on another floor')
    return ''


async def said_with_rise(io, words, gap):
    """(heard, biggest rise): the words said while the bot's health is read every 0.2 s; the biggest step up of one read over the one before. A
    rise is diagnostic only. Regeneration can also raise HP and combat can hide a heal."""
    reads = [hp for hp in (health_now(io),) if hp is not None]

    async def watch():
        while True:
            hp = health_now(io)
            if hp is not None:
                reads.append(hp)
            await asyncio.sleep(0.2)
    task = asyncio.ensure_future(watch())
    try:
        heard = await io.said_and_heard(words, gap)
    finally:
        task.cancel()
    hp = health_now(io)
    if hp is not None:
        reads.append(hp)
    return heard, max([b - a for a, b in zip(reads, reads[1:])] + [0])


async def new_spell_heal(io, words, row):
    """Hold even emergency casts through the controlled health sample, never through a long retry."""
    bot = getattr(io, 'bot', None)
    previous = getattr(bot, 'probing_heal', False)
    if bot is not None:
        bot.probing_heal = True
    try:
        ready = getattr(bot, 'ready', {}).get('healing', 0)
        delay = ready - time.monotonic()
        if delay > 0:
            await io.sleep(min(delay, NEW_SPELL_CD_WAIT))
        h0, hmax = await new_spell_hurt(io)
        if h0 is None or h0 >= 100:
            return [], 0, h0, None
        row['hmax'] = hmax
        heard, rise = await said_with_rise(io, words, SPELL_GAP)
        return heard, rise, h0, health_now(io)
    finally:
        if bot is not None:
            bot.probing_heal = previous


async def probe_new_spells(io, name, cls, level):
    """casts every new spell of the class (O982) by its words, as a person on the hotbar, and proves (lot 9, docs/NOVAS_MAGIAS.md 11) what the
    server did with it: the cast it ran and the hit credited to the id (`spellup log`), the heal, the buff bar row, the own debuff icon of opcode
    185, the aura row of a party member, the 16-bit 0xA4 cooldown packet. Without the `spellup` probe a cast with no refusal is a SKIP"""
    key = 'new_spells'
    spells = io.class_spells()
    if not spells:
        return Result(key, name, cls, SKIP, 'no spell list for the class')
    picks = new_spells_pick(spells, level)
    above = sorted({s['id'] for s in spells if isinstance(s.get('id'), int) and NEW_SPELL_FIRST <= s['id'] <= NEW_SPELL_LAST
                    and int(s.get('level') or 0) > int(level or 0)})
    slots = new_spells_slots()
    proofs, why, fb = False, 'no new spell at the level', []
    if picks:
        a = await io.helper('spellup state', 'spellup', ANSWER)
        proofs, why = spellup_on(a)
    if proofs and any(s['id'] not in slots for s in picks):
        return Result(key, name, cls, SKIP, 'missing new spell slots, cannot verify effects')
    if proofs and not await io.go('hunt'):   # out of the protection zone: the attacks and the Rats need it
        return Result(key, name, cls, SKIP, 'lot 9 proofs not run: ' + not_at_hunt(io))
    if proofs:   # live run 50925580758: the Berserker and the Deadeye cast at their hunt on a protection zone tile (10 and 12 held by pz)
        proofs, why = await new_spell_off_pz(io)
        if not proofs:
            return Result(key, name, cls, SKIP, 'lot 9 proofs not run: ' + why)
    if proofs:
        # the debuffs first, on fresh Rats (no damage over time of an attack shows an icon for them); the auras last: the party member
        # stands elsewhere, the attacks need the Rats beside the bot
        order = {'debuff': 0, 'aura': 2}
        picks.sort(key=lambda s: order.get(slots.get(s['id'], ('',))[0], 1))
        cleared = await io.helper('spellup log clear', 'spellup', ANSWER)
        if not cleared or cleared.get('cleared') is not True:
            return Result(key, name, cls, SKIP, 'spellup log clear not confirmed, stale evidence possible')
        await io.helper('spellup mob clear', 'spellup', ANSWER)
        await io.request('debuffIcons', 'hello', {'on': 1}, ('cfg',), ANSWER)
        if hasattr(io, 'tap_of'):
            io.tap_of(name, NEW_SPELL_NO_BOX)
        fb = ['spellup lane rat (TEST ONLY: open lane outside protection, one adjacent Rat)',
              'spellup mana / health / hurt (TEST ONLY: mana to the top before each cast, health to the top before the others and to %d%% before a heal)' % NEW_SPELL_HURT,
              'spellup chi (TEST ONLY: the Monk line\'s chi to the top when a finisher is refused for no chi)']
    cast, rows, ally, ally_why = [], [], None, None

    def interrupted(detail):
        status, text = new_spells_verdict(cast)
        if status == FAIL:
            return Result(key, name, cls, FAIL, text, fb)
        return Result(key, name, cls, SKIP, detail, fb)

    casts, hits, cds = {}, {}, {}
    aura_ids = [s['id'] for s in picks if slots.get(s['id'], (None,))[0] == 'aura']
    kinds = {}
    bonded, ally_held = False, False
    if proofs and hasattr(io, 'probing'):
        io.probing(True)
    try:
        for s in picks:
            # CheckIO returns an empty reply when disconnected. Silence in that
            # case says nothing about acceptance, even after earlier good casts.
            if not io.alive():
                return interrupted('tester offline before spell %s' % s['id'])
            slot, skey = slots.get(s['id'], (None, None))
            row = {'s': s, 'slot': slot}
            h0, before, rise = None, None, 0
            targeted = slot in NEW_SPELL_ATTACKS or slot == 'debuff' or bool(s.get('needtarget'))
            if proofs:
                await io.helper('spellup mana', 'spellup', ANSWER)
                if slot != 'heal':   # the bot stands still at its hunt with its heals held: health to the top (live run 50880851331: L737 / L741 died here)
                    await io.helper('spellup health', 'spellup', ANSWER)
                if s['id'] in (301, 303) and not bonded:
                    await io.helper('spellup mob clear', 'spellup', ANSWER)
                    bond = spell_refusal(await io.said_and_heard('vael ferh', SPELL_GAP))
                    fb.append('248 Wild Bond: ' + (bond or 'requested'))
                    bonded = bond is None
                    await io.helper('spellup mana', 'spellup', ANSWER)
                if slot == 'debuff':
                    before = await debuff_snapshot(io)
                if targeted:   # live run 50925580758: 23 attacks hit nothing and debuffs showed no icon with no creature beside the bot
                    miss = await new_spell_target(io, s['id'])
                    if miss:
                        cast.append((s, 'setup: ' + miss))
                        continue
                if slot == 'aura':
                    if ally is None and ally_why is None:   # one party member for every aura (an advanced class holds two)
                        ally, ally_why = await new_spell_ally(io, name, int(level or 0), aura_ids, kinds)
                        if ally and hasattr(io, 'hold_take'):   # F3: the party member held where it stands (no walk, no hunt) for the aura proofs
                            ally_held = io.hold_take(ally, name)
                    row['partner'] = ally
                    row['partner_class'] = io.class_of(ally) if ally and hasattr(io, 'class_of') else ''
                    row['rivals'] = {'ns_' + key: i for i, (role, key) in slots.items()
                                     if role == 'aura' and i != s['id'] and kinds.get(str(i))
                                     and kinds[str(i)] == kinds.get(str(s['id']))}
                    if not ally:
                        row['ally'] = ally_why
                    else:   # live run 50925580758: 8 auras missed a party member who had walked off
                        far = await new_spell_beside(io, ally, row)
                        if far:
                            row['ally'] = far
            words = s['words'] + (' "%s"' % name if s.get('params') else '')
            used = set()   # F1 / F5: each recovery once per spell (exhausted, muted, chi, retarget, spot, silent): an exhausted then a chi refusal both recover
            for again in range(NEW_SPELL_TRIES):
                if again and proofs:   # a retry after a wait: mana, and the heal's health, as before the first try
                    await io.helper('spellup mana', 'spellup', ANSWER)
                    if slot != 'heal':   # up to 61 s at the hunt: health to the top again (live run 50880851331: deaths standing still)
                        await io.helper('spellup health', 'spellup', ANSWER)
                if proofs and slot == 'aura' and ally:
                    timers = await io.helper('spellup auras ' + ally, 'spellup', ANSWER) or {}
                    row['before'] = timers.get('active')
                if proofs and s['id'] == 257:
                    # Recheck after the hop wait and every recovery, just before saying the words.
                    for attempt in range(2):
                        line = await io.helper('spellup line', 'spellup', ANSWER) or {}
                        if line.get('aligned') is True:
                            break
                        if attempt or await new_spell_target(io, 257):
                            if not again:
                                refusal = 'setup: Rat off axis before 257'
                            break
                    if line.get('aligned') is not True:
                        break
                if proofs and slot == 'debuff':
                    heard, early = await say_debuff(io, words)
                elif proofs and slot == 'heal':
                    heard, rise, h0, h1 = await new_spell_heal(io, words, row)
                    if h0 is None or h0 >= 100:
                        refusal = 'setup: wound not proven (HP %s%%), no cast' % h0
                        break
                else:
                    heard = await io.said_and_heard(words, SPELL_GAP)
                if not io.alive():
                    return interrupted('tester disconnected during spell %s' % s['id'])
                refusal = spell_refusal(heard)
                row['heard'] = heard_tail(heard)
                if 'impact' in used and refusal not in SPELL_BAD:
                    # The first cast ran. A refused retry cannot downgrade a missing hit to SKIP.
                    refusal = None
                    break
                if proofs and ((refusal == 'not possible' and not targeted) or (refusal == 'exhausted' and slot == 'heal')) \
                        and await new_spell_ran(io, name, s, cds):
                    refusal = None   # unrelated text: still require every effect of this id below
                    break
                if proofs and refusal == 'no target' and await new_spell_stray(io, name, s, slot, heard, cds):
                    refusal = None   # still require every effect of this id below
                    break
                step = new_spell_recovery(refusal, proofs, targeted, used)
                if proofs and refusal is None and await new_spell_ran(io, name, s, cds):
                    if s['id'] not in NEW_SPELL_LATE:
                        break
                    # One strike on one tile 0.5 to 1 s after the cast. The gap has elapsed, but the Rat can be off the tile.
                    lg = await io.helper('spellup log', 'spellup', ANSWER) or {}
                    if new_spell_hits(lg).get(s['id']):
                        break
                    if 'impact' not in used:
                        row['missed'] = (lg.get('samples') or {}).get(str(s['id'])) or {}
                    step = 'impact'
                if step is None:
                    break
                if step == 'contradiction':   # off the zone and Rats beside the bot, and the server still refuses: no spot to blame
                    row['contradiction'] = refusal
                    break
                if step == 'silent':
                    row['silent'] = row['heard']
                used.add(step)
                if step in ('exhausted', 'impact'):
                    await io.sleep(new_spell_wait(s))
                elif step == 'self':
                    await io.sleep(SPELL_GAP)
                elif step == 'muted':   # F1: the server muted the bot: wait the seconds it names
                    await io.sleep(muted_wait(heard))
                elif step == 'chi':   # F5: a finisher (394) with no chi: the chi to the top (TEST ONLY)
                    await io.helper('spellup chi', 'spellup', ANSWER)
                if targeted and proofs:   # a fresh pinned Rat for every retry of a targeted cast
                    miss = await new_spell_target(io, s['id'])
                    if miss:
                        if step != 'impact':
                            row['target'] = miss
                        break
                    if step == 'spot':
                        row.pop('target', None)
            cast.append((s, refusal))
            row['refusal'] = refusal
            if refusal == 'companion':
                bonded = False
            if proofs and refusal is None:
                if s['id'] in (257, 364):
                    # Freeze the first post-cast positions before a later lane clears the Rat.
                    await io.helper('spellup log', 'spellup', ANSWER)
                if slot == 'heal':
                    row['heal'] = (h0, h1, rise)
                if slot in ('buff', 'aura'):
                    keys = buff_bar_keys(await io.request('buffs', 'sync', {}, ('full',), ANSWER))
                    row['bar'] = None if keys is None else ('ns_%s' % skey) in keys
                    row['own_keys'] = sorted(keys) if keys is not None else None
                if slot == 'debuff':
                    after = await debuff_snapshot(io)
                    row['icon'] = debuff_new_own(before, early) or (None if after is None else debuff_new_own(before, after))
                if slot == 'aura' and ally and 'ally' not in row:
                    other = io.io_of(ally) if hasattr(io, 'io_of') else None
                    row['ally'] = None
                    if other:
                        for poll in range(NEW_SPELL_ALLY_POLLS):
                            if poll:
                                if poll % 2 == 0:   # F3: the party member moved on (a flee): the bot steps beside it again
                                    far = await new_spell_beside(io, ally, row)
                                    if far:
                                        row['ally'] = far
                                        break
                                await io.sleep(0.5)
                            keys = buff_bar_keys(await other.request('buffs', 'sync', {}, ('full',), ANSWER))
                            if keys is not None:
                                row['ally_keys'] = sorted(keys)
                                row['ally'] = ('ns_%s' % skey) in keys
                                if row['ally']:
                                    break
                if slot == 'aura' and ally and (not row['bar'] or row['ally'] is False):
                    timers = await io.helper('spellup auras ' + ally, 'spellup', ANSWER) or {}
                    row['after'] = timers.get('active')
            rows.append(row)
        if proofs:
            lg = await io.helper('spellup log', 'spellup', ANSWER) or {}
            casts = {int(r[0]): int(r[1]) for r in lg.get('casts') or [] if isinstance(r, (list, tuple)) and len(r) >= 2}
            hits = new_spell_hits(lg)
            for r in rows:
                r['sample'] = (lg.get('samples') or {}).get(str(r['s']['id']))
            if isinstance(lg.get('heals'), list):   # F4: the health each heal gave on the server (helper v80)
                heals = {int(r[0]): int(r[2]) for r in lg['heals'] if isinstance(r, (list, tuple)) and len(r) >= 3}
                for r in rows:
                    if 'heal' in r:
                        r['healed'] = heals.get(r['s'].get('id'), 0)
    finally:
        if proofs:
            if hasattr(io, 'tap_of'):
                for e in io.tap_of(name) or []:
                    if len(e) >= 4 and e[1] == 'cooldown':
                        cds[e[2]] = e[3]
            if ally_held:   # F3: only this probe's hold ends; a hold the partner's own check set meanwhile stays
                io.hold_release(ally, name)
            if hasattr(io, 'probing'):
                io.probing(False)
            if ally:
                other = io.io_of(ally) if hasattr(io, 'io_of') else None
                if other is not None:
                    await other.request('buffs', 'off', {}, (), ANSWER)
                if hasattr(io, 'party_group_leave'):
                    await io.party_group_leave([ally])
            if io.alive():
                await io.helper('spellup mob clear', 'spellup', ANSWER)
                await io.request('buffs', 'off', {}, (), ANSWER)   # the bars a person never opened: no traffic left behind
                await io.request('debuffIcons', 'hello', {'on': 0}, (), ANSWER)
    held = io.held_new_spells() if hasattr(io, 'held_new_spells') else ()
    status, text = new_spells_verdict(cast, held)
    if above:
        text += '; above level %s: %s' % (level, ', '.join(map(str, above)))
    if not cast or (status == FAIL and not proofs):
        return Result(key, name, cls, status, text, fb)
    if not proofs:
        return Result(key, name, cls, SKIP, '%s; lot 9 proofs not run: %s' % (text, why), fb)
    bad, notes, unread, done = new_spells_proofs(rows, casts, hits, cds, io.wide_spell_ids() if hasattr(io, 'wide_spell_ids') else False)
    text += '; proofs: server ran %(cast)d, hits %(hit)d, heals %(heal)d, bar rows %(bar)d, debuff icons %(icon)d, party auras %(ally)d, 0xA4 %(cooldown)d' % done
    if notes:
        text += '; ' + '; '.join(notes)
    if bad:
        status, text = FAIL, text + '; ' + '; '.join(bad)
    if unread:
        text += '; not proven: ' + '; '.join(unread)
        if status != FAIL:
            status = SKIP
    return Result(key, name, cls, status, text, fb)


# Archivist Maelis's tales: the list window (7170), one tale (7171), by the buttons a person presses
TALES_NPC = 'Archivist Maelis'
TALES_LIST_MODAL = 7170
TALES_TALE_MODAL = 7171


def tales_verdict(listing, tale, heard):
    """(status, text) from the list window (a parse_modal dict or None), the tale window after Read (or None) and the text lines of the talk"""
    if listing is None:
        return SKIP, 'the Archivist opened no list of tales (%s)' % (' | '.join(str(h)[:70] for h in heard[:4]) if heard else 'she said nothing')   # O656: every line heard, not the first
    names = [str(t).lower() for _, t in listing.get('buttons') or []]
    if not listing.get('title'):
        return FAIL, 'the list of tales has no title'
    if not any('read' in n for n in names) or not any('close' in n for n in names):
        return FAIL, 'the list of tales has the buttons %s, not Read and Close' % ', '.join(names) if names else 'the list of tales has no buttons'
    if not listing.get('choices'):
        return PASS, 'the list of tales opened with no tale open at this level (Read and Close)'
    if tale is None:
        return FAIL, 'Read was pressed on %s and no tale window came' % str(listing['choices'][0][1])[:40]
    if not tale.get('title') or not tale.get('message'):
        return FAIL, 'the tale window has no title or no text'
    return PASS, 'the list shows %d tale(s); Read opened "%s" (%d characters)' % (len(listing['choices']), str(tale.get('title'))[:40], len(tale.get('message') or ''))


async def check_tales_read(io, name, cls, level):
    """walks to Archivist Maelis, says hi and tales, presses Read on the first tale and closes the window"""
    key = 'tales_read'
    why, fallbacks = await chore_walk(io, name, TALES_NPC, 1)
    if why:
        return Result(key, name, cls, SKIP, why)
    await asc_greet(io, TALES_NPC)
    listing, heard = await io.say_modal('tales', (TALES_LIST_MODAL,), 5.0, NPC_CHANNEL)
    await npc_talk_end(io)
    tale = None
    if listing is not None and listing.get('choices'):
        read = next((b for b, t in listing.get('buttons') or [] if 'read' in str(t).lower()), listing.get('enter') or 1)
        tale, _ = await io.modal_answer(TALES_LIST_MODAL, read, listing['choices'][0][0], 3.0, (TALES_TALE_MODAL,))
        if tale is not None:
            await io.modal_answer(TALES_TALE_MODAL, tale.get('escape') or 0, 255, 1.0)
        await io.modal_answer(TALES_LIST_MODAL, listing.get('escape') or 2, 255, 0.5)
    elif listing is not None:
        await io.modal_answer(TALES_LIST_MODAL, listing.get('escape') or 2, 255, 0.5)
    status, text = tales_verdict(listing, tale, heard)
    return Result(key, name, cls, status, text, fallbacks)


# the Keeper of the Pinnacle (O667): the window of the four Ascended bosses (7490, pinnacle_config.lua modal.list), Open without a whole set, Close
PINNACLE_NPC = 'Keeper of the Pinnacle'
PINNACLE_MODAL = 7490
PINNACLE_REFUSALS = ('not whole', 'opens from level', 'protection zone', 'cannot open', 'closed for now', 'Wait ')


def pinnacle_verdict(listing, refusal, heard):
    """(status, text) from the Keeper's window (a parse_modal dict or None), the text lines after Open was pressed with no set (or None when it was not pressed)
    and the lines heard at the greeting"""
    if listing is None:
        return SKIP, 'the Keeper opened no window (%s)' % (' | '.join(str(h)[:70] for h in heard[:4]) if heard else 'he said nothing')
    names = [str(t).lower() for _, t in listing.get('buttons') or []]
    if not listing.get('title'):
        return FAIL, 'the pinnacle window has no title'
    if not (any('open' in n or 'abrir' in n for n in names) and any('focus' in n or 'foco' in n for n in names) and any('close' in n or 'fechar' in n for n in names)):
        return FAIL, 'the pinnacle window has the buttons %s, not Open, Focus and Close' % ', '.join(names) if names else 'the pinnacle window has no buttons'
    if len(listing.get('choices') or []) != 4:
        return FAIL, 'the pinnacle window lists %d boss(es), four are asked' % len(listing.get('choices') or [])
    if not listing.get('message'):
        return FAIL, 'the pinnacle window has no text'
    if refusal is None:
        return PASS, 'the Keeper lists four bosses with Open, Focus and Close'
    text = ' | '.join(str(r) for r in refusal)
    if not any(w.lower() in text.lower() for w in PINNACLE_REFUSALS):
        return SKIP if not refusal else FAIL, ('Open was pressed with no set and the server said nothing' if not refusal else
                                              'Open was pressed with no set and the answer is no refusal: %s' % text[:90])
    return PASS, 'the Keeper lists four bosses; Open with no whole set is refused (%s)' % text[:70]


async def check_pinnacle_read(io, name, cls, level):
    """walks to the Keeper of the Pinnacle, says hi and pinnacle, reads the window of the four bosses, presses Open on the first (a tester holds no set: it is
    refused with a reason) and closes the window"""
    key = 'pinnacle_read'
    why, fallbacks = await chore_walk(io, name, PINNACLE_NPC, 1)
    if why:
        return Result(key, name, cls, SKIP, why)
    await asc_greet(io, PINNACLE_NPC)
    listing, heard = await io.say_modal('pinnacle', (PINNACLE_MODAL,), 5.0, NPC_CHANNEL)
    await npc_talk_end(io)
    refusal = None
    if listing is not None and listing.get('choices'):
        opened = next((b for b, t in listing.get('buttons') or [] if 'open' in str(t).lower() or 'abrir' in str(t).lower()), listing.get('enter') or 1)
        _, refusal = await io.modal_answer(PINNACLE_MODAL, opened, listing['choices'][0][0], 2.0)
    if listing is not None:
        await io.modal_answer(PINNACLE_MODAL, listing.get('escape') or 3, 255, 0.5)
    status, text = pinnacle_verdict(listing, refusal, heard)
    return Result(key, name, cls, status, text, fallbacks)


# the kill task board of the Bestiary: accept the first open offer, see it in the active list and the tracker, abandon it
def kill_task_pick(board, level):
    """the offer a person takes: an open one (not held, not done), the level window of a family task round the bot's level first, then the fewest kills"""
    rows = [o for o in (board or {}).get('offers') or [] if isinstance(o, dict) and o.get('key') and o.get('state') == 'open']
    def fits(o):
        lo, hi = int(o.get('lo') or 0), int(o.get('hi') or 0)
        return 0 if (hi and lo <= int(level or 0) <= hi) or not hi else 1
    rows.sort(key=lambda o: (fits(o), int(o.get('required') or 0), str(o.get('key'))))
    return rows[0] if rows else None


def kill_task_verdict(offer, after, gone):
    """(status, text) from the board after the accept (`after`) and after the abandon (`gone`)"""
    if not isinstance(after, dict):
        return SKIP, 'no board after the accept'
    mine = next((t for t in after.get('tasks') or [] if t.get('key') == offer.get('key')), None)
    row = next((o for o in after.get('offers') or [] if o.get('key') == offer.get('key')), None)
    if mine is None:
        return FAIL, 'accepted the kill task %s and it is not in the active list' % offer.get('key')
    if int(mine.get('progress') or 0) != 0 or int(mine.get('required') or 0) != int(offer.get('required') or 0):
        return FAIL, 'the accepted task %s shows %s of %s, the offer asked %s' % (offer.get('key'), mine.get('progress'), mine.get('required'), offer.get('required'))
    if row is not None and row.get('state') != 'active':
        return FAIL, 'the offer %s is "%s" after the accept, not active' % (offer.get('key'), row.get('state'))
    if not isinstance(gone, dict):
        return SKIP, 'no board after the abandon'
    if any(t.get('key') == offer.get('key') for t in gone.get('tasks') or []):
        return FAIL, 'abandoned the kill task %s and it is still in the active list' % offer.get('key')
    return PASS, 'kill task %s (%s x%s): accepted, listed active, abandoned' % (offer.get('key'), str(offer.get('label'))[:30], offer.get('required'))


async def check_kill_task(io, name, cls, level):
    """the kill task board: open, accept an offer of the day, it is active, abandon it (the kills come with the bot's own hunts)"""
    key = 'kill_task'
    reply = await io.request('bestiary', 'board', {}, ('board',), ANSWER)
    board = (reply or {}).get('data') if isinstance(reply, dict) else None
    if not isinstance(board, dict):
        return Result(key, name, cls, SKIP, 'no answer from the Bestiary board')
    offer = kill_task_pick(board, level)
    if offer is None:
        return Result(key, name, cls, SKIP, 'no open kill task on the board (%d offer(s), %d held)' % (len(board.get('offers') or []), len(board.get('tasks') or [])))
    try:
        reply = await io.request('bestiary', 'accept', {'key': offer['key']}, ('board',), ANSWER)
        after = (reply or {}).get('data') if isinstance(reply, dict) else None
        if isinstance(after, dict) and not any(t.get('key') == offer['key'] for t in after.get('tasks') or []):
            return Result(key, name, cls, SKIP, 'the board did not take %s (a limit of tasks held, or the level)' % offer['key'])
    finally:
        reply2 = await io.request('bestiary', 'abandon', {'key': offer['key']}, ('board',), ANSWER)
    gone = (reply2 or {}).get('data') if isinstance(reply2, dict) else None
    status, text = kill_task_verdict(offer, after, gone)
    return Result(key, name, cls, status, text)


# gathering with a pick or a sickle: buy a tool when the bot has none, walk to the nearest node that is ready for it, use it, wait for the channel
GATHER_TOOL_IDS = (2405, 2553)   # sickle, pick (professions_config.lua broker.tools)
GATHER_CHANNEL_WAIT = 10.0       # seconds from the use of the node to the material (the channel is 3 s)


def gather_tool_pick(a):
    """the tool a person buys first: the cheapest pick or sickle of the broker's list that the bot can pay; (row, why)"""
    rows = [t for t in (a or {}).get('buy') or [] if t.get('id') in GATHER_TOOL_IDS and t.get('clientId')]
    rows.sort(key=lambda t: int(t.get('price') or 0))
    if not rows:
        return None, 'the broker lists no pick or sickle'
    bank = a.get('bank')
    if bank is not None and int(bank) < int(rows[0].get('price') or 0):
        return None, 'the bot has %s gold in the bank, a %s costs %s' % (bank, rows[0]['id'], rows[0].get('price'))
    return rows[0], None


def gather_verdict(a, b, channel, texts):
    """(status, text): a = the probe before the use (node, held), b = after, channel = a look showed `gathering`, texts = the server's lines after the use"""
    node = (a or {}).get('node') or {}
    if not isinstance(b, dict):
        return SKIP, 'no look after the use of the node'
    gained = int(b.get('held') or 0) - int(a.get('held') or 0)
    if gained > 0:
        return PASS, 'gathered %d material(s) from a %s node of tier %s' % (gained, node.get('prof'), node.get('tier'))
    low = ' '.join(str(t) for t in texts or []).lower()
    if channel:
        return SKIP, 'the channel started and no material came (interrupted: a monster, a step)'
    if low:
        return SKIP, 'the node said: %s' % str(texts[0])[:70]
    return FAIL, 'the bot stood next to a %s node, used it and no gather started and no word came' % node.get('prof')


async def check_gather_walk(io, name, cls, level):
    """gathering: a pick or a sickle from the Material Broker, the nearest ready node on foot, the use, the material in the bag"""
    key = 'gather_walk'
    a = await io.helper('gather state', 'gather', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester gather (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if not a.get('enabled') or not a.get('levelOk'):
        return Result(key, name, cls, SKIP, 'level %s: the professions open at level %s' % (a.get('level') or level, a.get('minLevel')))
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    io.raid_mode([name], True, keep_flee=True)
    try:
        if not (a.get('tools') or {}).get('delving') and not (a.get('tools') or {}).get('wortcunning'):
            tool, why = gather_tool_pick(a)
            if tool is None:
                return Result(key, name, cls, SKIP, why)
            why = await room_for_weight(io, tool.get('w'), a.get('cap'))   # O840: the broker refused the pick for capacity in O834
            if why:
                return Result(key, name, cls, SKIP, why)
            why, notes = await chore_walk(io, name, 'Material Broker', 1)
            fallbacks.extend(notes)
            if why:
                return Result(key, name, cls, SKIP, why, fallbacks)
            await npc_talk_begin(io, 'Material Broker')
            items = await io.shop_window('Material Broker')
            io.shop_close()
            if not items or not any(i.get('id') == tool['clientId'] for i in items):
                return Result(key, name, cls, SKIP, 'the Material Broker\'s window does not list the tool (%s)' % ('no window' if not items else 'item %s' % tool['clientId']), fallbacks)
            bought = await io.buy(tool['clientId'])
            await npc_talk_end(io)
            await io.sleep(1.5)
            a = await io.helper('gather state', 'gather', ANSWER) or a
            if not (a.get('tools') or {}).get('delving') and not (a.get('tools') or {}).get('wortcunning'):
                return Result(key, name, cls, FAIL, 'bought item %s (%s gold) from the Material Broker and the backpack holds no pick or sickle (heard: %s)' % (
                    tool['id'], tool.get('price'), ' | '.join(str(h)[:60] for h in (bought or [])[:4]) or 'nothing'), fallbacks)
        node = a.get('node')
        if not node:
            return Result(key, name, cls, SKIP, str((a.get('guide') or {}).get('why') or 'no node ready for the bot')[:90], fallbacks)
        how, got = await walk_by_path(io, r, 'gather path', 'gather', 1)
        if how != 'foot':
            return Result(key, name, cls, SKIP, 'no way on foot to the %s node: %s' % (node.get('prof'), str((got or {}).get('err') or 'far')[:60]), fallbacks)
        await io.sleep(SETTLE)
        a = await io.helper('gather state', 'gather', ANSWER) or a
        node = a.get('node') or node
        dist = node.get('d')
        if dist is None or int(dist) > 1:
            return Result(key, name, cls, SKIP, 'the walk ended %s tiles from the node' % dist, fallbacks)
        before = a
        texts = await io.use_at(node['pos'], node['clientId'], node.get('stackpos') or 1)
        channel, waited, after = False, 0.0, None
        while waited <= GATHER_CHANNEL_WAIT and io.alive():
            await io.sleep(1.0)
            waited += 1.0
            after = await io.helper('gather state', 'gather', ANSWER)
            if isinstance(after, dict):
                channel = channel or bool(after.get('gathering'))
                if int(after.get('held') or 0) > int(before.get('held') or 0):
                    break
        status, text = gather_verdict(before, after, channel, texts)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await npc_talk_end(io)   # O840: a return between the greeting and the bye (no window, no tool listed) kept the broker locked for every bot after it
        io.raid_mode([name], False)
        await io.go('hunt')


# ------------------------------------------------------------------------------------------------ O657: what O655 left
# The stash moved by the item-position packet, the exercise dummy, the mount, the knife on a corpse, the rod on water and the kill counts of a base
# kill task. Each is a thing a person does with an item or a tool: the bot sends the packets the client sends (an item dragged onto the stash window
# is the window's own `Stash` request with the item's place in the backpack, a tool used on a thing on the map is the use-with packet 0x83 from the
# hotkey place, the mount button is 0xD4) and reads what the server shows. TEST ONLY grants (an exercise weapon, a mount) go through the helper and
# are taken back. A check that cannot play a step says why (SKIP): a corpse is only there after a kill, water only near some hunts.
TOOL_KNIFE, TOOL_ROD = 5908, 2580   # professions_config.lua broker.tools: the obsidian knife, the fishing rod
STASH_WAIT = 2.5       # seconds a stash request collects its answers
DUMMY_RUN = 6.0        # seconds the weapon trains on the dummy (a charge every 0.75 s) before the look
MOUNT_WAIT = 2.5       # seconds from the mount toggle to the look (the server answers within a tick)
FLAY_WAIT = 90.0       # seconds the bot waits at its hunt for a fresh corpse of its own kills
FLAY_CHANNEL = 8.0     # seconds from the use of the knife to the experience (the channel is 2.5 s)
ANGLE_CASTS = 6        # casts of the rod at most (the Angling roll is once every 3 s)
ANGLE_PAUSE = 3.3      # seconds between two casts
TASK_BUDGET = 420.0    # seconds a kill task is hunted at most
TASK_KILLS = 3         # kills of the task's monster the counters must show for a pass
TASK_TRIES = 3         # offers tried until one has a hunt that is known


async def to_temple(io, r, fallbacks):
    """on foot to the temple (the helper's teleport is the counted fallback); None, or the reason the check cannot go on"""
    how, got, note = await walk_to_place(io, r, 'temple')
    if how not in ('foot', 'helper'):
        return how[:110]
    if note:
        fallbacks.append(note)
    await io.sleep(SETTLE)
    return None


# ---- the stash: an item dragged onto the window and taken out again
def stash_items(msgs):
    """the entries of every `addItems` message of the stash window ({'make': 'addItems', 'items': [{id, count, row?, sprite ...}]})"""
    out = []
    for m in msgs or []:
        d = m.get('data') if isinstance(m, dict) else None
        if isinstance(d, dict) and d.get('make') == 'addItems':
            out.extend(i for i in d.get('items') or [] if isinstance(i, dict))
    return out


def stash_units(msgs, item_id):
    """(units, rows) of one item type in a list the window sent: the sum of the counts, and the row ids of the stored whole items; None when the
    window sent no list at all"""
    if not any(isinstance(m, dict) and isinstance(m.get('data'), dict) and m['data'].get('make') == 'addItems' for m in msgs or []):
        return None, []
    ents = [i for i in stash_items(msgs) if i.get('id') == item_id]
    return sum(int(i.get('count') or 0) for i in ents), [i['row'] for i in ents if i.get('row') is not None]


def stash_closed(msgs):
    """the reason the window gave for refusing a deposit (`access`, or the tab list's canDeposit / depositWhy), or None"""
    for m in msgs or []:
        d = m.get('data') if isinstance(m, dict) else None
        if not isinstance(d, dict):
            continue
        if d.get('make') == 'access' and d.get('canDeposit') is False:
            return 'the window sent access canDeposit false'
        if d.get('make') == 'tabs' and d.get('canDeposit') is False:
            return 'deposits are closed here (%s)' % (d.get('depositWhy') or 'no reason given')
    return None


def stash_move_verdict(t):
    """(status, text) from the trace {'name', 'units0', 'units1', 'units2' (stash units of the item before, after the deposit, after the withdrawal;
    None: no list), 'closed' (the window's reason for refusing), 'back' (True / False / None: the backpack holds it again), 'row' (stored whole item)}"""
    if t.get('units0') is None or t.get('units1') is None:
        return SKIP, 'the stash sent no item list (%s)' % t.get('closed') if t.get('closed') else 'the stash sent no item list'
    if t['units1'] != t['units0'] + 1:
        if t.get('closed'):
            return SKIP, 'the stash takes no deposit here: %s' % t['closed']
        return FAIL, 'dragged %s from the backpack onto the stash and it lists %s unit(s), it listed %s before: expected one more' % (
            t.get('name'), t['units1'], t['units0'])
    if t.get('units2') is None:
        return FAIL, 'asked for %s back and the stash sent no list: it stays in the stash' % t.get('name')
    if t['units2'] != t['units0']:
        return FAIL, 'took %s out of the stash and it lists %s unit(s), it listed %s before the deposit' % (t.get('name'), t['units2'], t['units0'])
    if t.get('back') is False:
        return FAIL, 'took %s out of the stash and the backpack does not hold it: the stash lost it' % t.get('name')
    how = 'a stored item' if t.get('row') is not None else 'a stack'
    return PASS, 'deposited %s (%s) and took it out again: the stash went %s -> %s -> %s%s' % (
        t.get('name'), how, t['units0'], t['units1'], t['units2'], ', the backpack holds it' if t.get('back') else '')


async def stash_read(io):
    return await io.collect('stash', 'Stash', [{'make': 'SendItems'}], STASH_WAIT)


async def check_stash_move(io, name, cls, level):
    """a plain piece of the class kit (a TEST ONLY grant of the helper that goes back where it came from) dragged from the backpack onto the stash in
    the temple and taken out again: the stash lists one more, then one less; the backpack holds it again"""
    key = 'stash_move'
    gave = await io.helper('give item', 'give', HELPER_WAIT)
    if not isinstance(gave, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester give (old helper file)')
    if gave.get('err'):
        return Result(key, name, cls, SKIP, str(gave['err'])[:80])
    item_id, cid, index = gave.get('id'), gave.get('clientId'), gave.get('index')
    if not (item_id and cid and index is not None):
        return Result(key, name, cls, SKIP, 'the helper named no item or slot')
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    t = {'name': 'item %s' % item_id, 'units0': None, 'units1': None, 'units2': None, 'closed': None, 'back': None, 'row': None}
    io.raid_mode([name], True, keep_flee=True)
    try:
        why = await to_temple(io, r, fallbacks)
        if why:
            return Result(key, name, cls, SKIP, why, fallbacks)
        await io.open_bag(gave.get('bagClientId'))
        await io.sleep(1.0)
        t['units0'], rows0 = stash_units(await stash_read(io), item_id)
        dep = await io.collect('stash', 'Stash', [{'make': 'Stash', 'Pos': {'x': 65535, 'y': 64, 'z': int(index), 'stackpos': int(index)},
                                                   'ItemId': int(cid), 'Count': 1, 'UpdateList': True}], STASH_WAIT)
        t['closed'] = stash_closed(dep)
        t['units1'], rows1 = stash_units(await stash_read(io), item_id)
        new = [x for x in rows1 if x not in rows0]
        t['row'] = new[0] if new else None
        if t['units0'] is None or t['units1'] != t['units0'] + 1:
            status, text = stash_move_verdict(t)
            if status == FAIL:   # O660: what the server said to the drag (a slot that holds another item, a full tab ...)
                text += ' (server lines: %s; bag slot %s of item %s)' % (recent_text(io) or 'none', index, item_id)
            return Result(key, name, cls, status, text, fallbacks)
        ask = {'make': 'Redeem', 'row': new[0]} if new else {'make': 'Redeem', 'item': int(item_id), 'count': 1}
        await io.collect('stash', 'Stash', [ask], STASH_WAIT)
        t['units2'], _ = stash_units(await stash_read(io), item_id)
        bag = await io.helper('bag', 'bag', ANSWER)
        if isinstance(bag, dict) and not bag.get('err'):
            rows = bag.get('rows') or []
            if any(x.get('id') == item_id for x in rows):
                t['back'] = True
            elif len(rows) >= int(bag.get('used') or 0):   # the report holds every row: the item is not there
                t['back'] = False
        status, text = stash_move_verdict(t)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        io.raid_mode([name], False)
        await io.go('hunt')


# ---- the exercise dummy: the weapon on the dummy, the skill tries rise
def dummy_verdict(a, b):
    """(status, text) from the state before (a) and after (b) the use of the exercise weapon on the dummy"""
    if not isinstance(b, dict):
        return SKIP, 'no look after the use of the weapon'
    w0, w1 = a.get('weapon') or {}, b.get('weapon') or {}
    s0, s1 = a.get('skill') or {}, b.get('skill') or {}
    spent = int(w0.get('charges') or 0) - (int(w1.get('charges') or 0) if w1 else 0)
    rose = (int(s1.get('level') or 0), int(s1.get('tries') or 0)) > (int(s0.get('level') or 0), int(s0.get('tries') or 0))
    skill = s0.get('skill') or 'the skill'
    if spent > 0 and rose:
        return PASS, 'the %s weapon on a %s dummy: %d charge(s) spent, %s level %s tries %s -> level %s tries %s' % (
            w0.get('kind'), (a.get('dummy') or {}).get('kind'), spent, skill, s0.get('level'), s0.get('tries'), s1.get('level'), s1.get('tries'))
    if spent > 0:
        return FAIL, 'the exercise weapon spent %d charge(s) on the dummy and %s did not rise (level %s, tries %s)' % (spent, skill, s1.get('level'), s1.get('tries'))
    if rose:
        return FAIL, '%s rose (tries %s -> %s) and the weapon spent no charge' % (skill, s0.get('tries'), s1.get('tries'))
    return SKIP, 'the use of the weapon on the dummy started no training (the chain %s)' % ('runs' if b.get('training') else 'did not start')


async def check_dummy_train(io, name, cls, level):
    """the exercise weapon (a TEST ONLY grant of the class's lowest one) used on the nearest training dummy in a protection zone: charges fall, the skill tries rise"""
    key = 'dummy_train'
    a = await io.helper('dummy state', 'dummy', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester dummy (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if a.get('locked'):
        return Result(key, name, cls, SKIP, 'the class is locked: nothing is trained')
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    granted = used = False
    io.raid_mode([name], True, keep_flee=True)
    try:
        if not a.get('weapon'):
            g = await io.helper('dummy give', 'dummy', ANSWER)
            if not isinstance(g, dict) or g.get('err') or not g.get('weapon'):
                return Result(key, name, cls, SKIP, 'no exercise weapon for this bot: %s' % str((g or {}).get('err') or 'no answer')[:60])
            granted, a = True, g
        if not a.get('dummy'):
            return Result(key, name, cls, SKIP, str((a.get('guide') or {}).get('why') or 'no training dummy near')[:90])
        if (a.get('guide') or {}).get('mode') == 'walk':
            how, got = await walk_by_path(io, r, 'dummy path', 'dummy', 1)
            if how != 'foot':
                return Result(key, name, cls, SKIP, 'no way on foot to the dummy: %s' % str((got or {}).get('err') or 'far')[:60])
            await io.sleep(SETTLE)
            a = await io.helper('dummy state', 'dummy', ANSWER) or a
        if not a.get('pz'):
            return Result(key, name, cls, SKIP, 'the dummy stands outside a protection zone: nothing is trained there')
        if (a.get('guide') or {}).get('mode') != 'use':
            return Result(key, name, cls, SKIP, str((a.get('guide') or {}).get('why') or 'not within reach of the dummy')[:90])
        w, d = a['weapon'], a['dummy']
        used = True
        await io.use_item_with(w['clientId'], d['pos'], d['clientId'], d.get('stackpos') or 0)
        await io.sleep(DUMMY_RUN)
        b = await io.helper('dummy state', 'dummy', ANSWER)
        status, text = dummy_verdict(a, b)
        return Result(key, name, cls, status, text)
    finally:
        if used:
            await io.step(1, 0)   # a step away ends the chain, as a person walks off the dummy
        if granted:
            await io.helper('dummy clear', 'dummy', ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# ---- the mount: on, off, the speed
def mount_verdict(t):
    """(status, text) from the trace {'before', 'on', 'off' (mount states), 'texts_on' (the server's lines after the toggle on)}"""
    b, on, off = t.get('before') or {}, t.get('on'), t.get('off')
    if not isinstance(on, dict):
        return SKIP, 'no look after the mount toggle'
    said = ' '.join(str(x) for x in t.get('texts_on') or [])
    if not on.get('mounted'):
        if said:
            return SKIP, 'the server refused the mount: %s' % said[:70]
        if on.get('pz'):
            return SKIP, 'the bot stands in a protection zone: a mount is refused there'
        return FAIL, 'the mount (id %s, the current one %s) was toggled outside a protection zone and the bot is not mounted, and no word came' % (b.get('granted'), on.get('current'))
    if int(on.get('speed') or 0) < int(b.get('speed') or 0):
        return FAIL, 'mounted and slower: speed %s -> %s' % (b.get('speed'), on.get('speed'))
    if not isinstance(off, dict):
        return SKIP, 'no look after the dismount'
    if off.get('mounted'):
        return FAIL, 'toggled the mount off and the bot is still mounted (look mount %s)' % off.get('lookMount')
    gain = int(on.get('speed') or 0) - int(b.get('speed') or 0)
    if gain > 0 and int(off.get('speed') or 0) >= int(on.get('speed') or 0):
        return FAIL, 'dismounted and the mount speed stays: %s on foot, %s mounted, %s now' % (b.get('speed'), on.get('speed'), off.get('speed'))
    return PASS, 'mounted (speed %s -> %s) and dismounted (%s)' % (b.get('speed'), on.get('speed'), off.get('speed'))


async def check_mount_ride(io, name, cls, level):
    """a TEST ONLY mount from the helper, put on and off with the mount button's packet outside a protection zone: the outfit's mount, the speed"""
    key = 'mount_ride'
    a = await io.helper('mount state', 'mount', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester mount (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    io.raid_mode([name], True, keep_flee=True)
    try:
        g = await io.helper('mount give', 'mount', ANSWER)
        if not isinstance(g, dict) or g.get('err'):
            return Result(key, name, cls, SKIP, 'no mount for this bot: %s' % str((g or {}).get('err') or 'no answer')[:70])
        before = await io.helper('mount state', 'mount', ANSWER)
        if isinstance(before, dict) and before.get('pz'):   # a mount is refused in a protection zone: out to the hunt spot first
            await io.go('hunt')
            await io.sleep(SETTLE)
            before = await io.helper('mount state', 'mount', ANSWER)
        if not isinstance(before, dict) or before.get('err'):
            return Result(key, name, cls, SKIP, 'no look at the mount before the toggle')
        if before.get('pz'):
            return Result(key, name, cls, SKIP, 'the hunt spot is a protection zone: a mount is refused there')
        t = {'before': before}
        t['texts_on'] = await io.toggle_mount(True, MOUNT_WAIT)
        t['on'] = await io.helper('mount state', 'mount', ANSWER)
        if isinstance(t['on'], dict) and t['on'].get('mounted'):
            await io.toggle_mount(False, MOUNT_WAIT)
            t['off'] = await io.helper('mount state', 'mount', ANSWER)
        status, text = mount_verdict(t)
        return Result(key, name, cls, status, text)
    finally:
        await io.helper('mount clear', 'mount', ANSWER)
        io.raid_mode([name], False)


# ---- the knife on a fresh corpse and the rod on water
CAP_ROUNDS = 6         # O840: loot dropped one piece a round (the heaviest) until a tool fits the free capacity
CAP_DROP_KINDS = ('junk', 'sell', 'locked')   # what a person throws away for room: loot, never supplies, coins or a bag


def oz(units):
    """the engine's capacity unit (1/100 oz) as a person reads it"""
    return '%.2f oz' % (int(units or 0) / 100.0)


async def room_for_weight(io, weight, cap=None):
    """O840: room in the capacity for a purchase of `weight` (the engine's unit): the heaviest loot in the backpack is dropped on the bot's tile
    one piece a round until it fits, as a person clears a bag. None (room, or nothing known: the purchase is tried) or the reason it cannot fit"""
    if not weight:
        return None
    weight = int(weight)
    if cap is not None and int(cap) >= weight:
        return None
    dropped = 0
    for _ in range(CAP_ROUNDS):
        rep = await io.helper('bag', 'bag', HELPER_WAIT)
        if not isinstance(rep, dict) or rep.get('free') is None:
            return None
        free = int(rep['free'])
        if free >= weight:
            return None
        rows = [x for x in rep.get('rows') or [] if x.get('k') in CAP_DROP_KINDS and x.get('w') and x.get('cid') is not None and x.get('i') is not None]
        if not rows:
            return 'free capacity %s, the tool weighs %s and the backpack holds no loot to drop (%d dropped)' % (oz(free), oz(weight), dropped)
        rows.sort(key=lambda x: (-int(x['w']), x['i']))
        if not await io.drop(rows[0], rep):
            return 'free capacity %s, the tool weighs %s and the bot could not drop its loot' % (oz(free), oz(weight))
        dropped += 1
    return 'free capacity still under the tool\'s %s after %d pieces of loot were dropped' % (oz(weight), dropped)


def tool_row(a, tool_id):
    """the Material Broker's row of a tool in a `!tester gather` answer: {'id', 'clientId', 'price'} or None"""
    return next((t for t in (a or {}).get('buy') or [] if t.get('id') == tool_id and t.get('clientId')), None)


async def buy_tool(io, name, a, tool_id, fallbacks):
    """the tool from the Material Broker when the bot has none; (the new `!tester gather` answer, None) or (None, the reason)"""
    row = tool_row(a, tool_id)
    if row is None:
        return None, 'the broker lists no tool %s' % tool_id
    bank = a.get('bank')
    if bank is not None and int(bank) < int(row.get('price') or 0):
        return None, 'the bot has %s gold in the bank, tool %s costs %s' % (bank, tool_id, row.get('price'))
    why = await room_for_weight(io, row.get('w'), a.get('cap'))   # O840: "You do not have enough capacity." in O834
    if why:
        return None, why
    why, notes = await chore_walk(io, name, 'Material Broker')
    fallbacks.extend(notes)
    if why:
        return None, why
    why, rep = await room_for_one(io, fallbacks)
    if why:
        return None, why
    items = await io.shop_window('Material Broker')
    io.shop_close()
    if not items or not any(i.get('id') == row['clientId'] for i in items):
        return None, 'the Material Broker\'s window does not list tool %s (%s)' % (tool_id, 'no window' if not items else 'item %s' % row['clientId'])
    texts = await io.buy(row['clientId']) or []
    await io.sleep(1.5)
    a2 = await io.helper('gather state', 'gather', ANSWER)
    if not isinstance(a2, dict) or tool_bought(a2, tool_id):
        return a2, None
    # live run 2026-12-10: "bought the fishing rod ... and the backpack holds none" with a full backpack: no sale happened. Gold that moved (bank or
    # carried) is a sale; a refusal line of the NPC with no gold moved is the reason the sale did not happen, not a lost tool
    rep2 = await io.helper('bag', 'bag', HELPER_WAIT) if isinstance(rep, dict) else None
    paid = gold_moved(a, a2, rep, rep2)
    said = next((str(t) for t in texts if any(w in str(t).lower() for w in BUY_REFUSALS)), None)
    if not paid and said:
        return None, 'the Material Broker did not sell tool %s: %s' % (tool_id, said[:80])
    return dict(a2, buyNote='gold moved' if paid else 'no gold moved and no word of the NPC (%s)' % ('; '.join(str(t)[:40] for t in texts[:2]) or 'no text')), None


BUY_REFUSALS = ('not have enough', 'no room', 'capacity', 'not possible', 'cannot carry', "don't have", 'do not have')


def tool_bought(a, tool_id):
    """the `!tester gather` answer holds the profession tool of `tool_id` (the knife: flaying, the rod: angling)"""
    prof = {TOOL_KNIFE: 'flaying', TOOL_ROD: 'angling'}.get(tool_id)
    return bool(prof and ((a or {}).get('tools') or {}).get(prof))


def gold_moved(a, a2, rep, rep2):
    """True when the bank (gather answers) or the carried gold (bag reports) went down between the two"""
    for x, y in (((a or {}).get('bank'), (a2 or {}).get('bank')), ((rep or {}).get('gold'), (rep2 or {}).get('gold'))):
        if isinstance(x, (int, float)) and isinstance(y, (int, float)) and y < x:
            return True
    return False


async def room_for_one(io, fallbacks):
    """live run 2026-12-10: a free place in the backpack for a bought tool (the Material Broker's sale needs one; the bot's bag was full and its drops
    were refused). A loot piece is dropped, as a person makes room; when that fails, the TEST ONLY `bag wipe` (a counted fallback).
    -> (None or the reason it cannot fit, the bag report or None)"""
    rep = await io.helper('bag', 'bag', HELPER_WAIT)
    if not isinstance(rep, dict) or not isinstance(rep.get('used'), int) or not isinstance(rep.get('size'), int) or rep['used'] < rep['size']:
        return None, rep if isinstance(rep, dict) else None
    rows = [x for x in rep.get('rows') or [] if x.get('k') in CAP_DROP_KINDS and x.get('cid') is not None and x.get('i') is not None]
    if rows and await io.drop(rows[0], rep):
        rep2 = await io.helper('bag', 'bag', HELPER_WAIT)
        if isinstance(rep2, dict) and isinstance(rep2.get('used'), int) and rep2['used'] < rep['size']:
            return None, rep2
    w = await io.helper('bag wipe', 'bag', 8.0)
    if not isinstance(w, dict) or w.get('err'):
        return 'the backpack is full (%d of %d) and the bot could not drop its loot' % (rep['used'], rep['size']), rep
    fallbacks.append('bag wipe (TEST ONLY: the backpack was full and the bot could not drop its loot)')
    rep2 = await io.helper('bag', 'bag', HELPER_WAIT)
    return None, rep2 if isinstance(rep2, dict) else rep


def prof_mark(a, prof):
    """(level, experience) of a profession in a `!tester gather` answer: a gather that worked raises the pair"""
    p = ((a or {}).get('prof') or {}).get(prof) or {}
    return int(p.get('level') or 0), int(p.get('xp') or 0)


def flay_verdict(a, b, channel, texts):
    """(status, text): a = the look before the use of the knife, b = after, channel = a look showed `gathering`, texts = the server's lines after the use"""
    if not isinstance(b, dict):
        return SKIP, 'no look after the use of the knife'
    corpse = a.get('corpse') or {}
    if prof_mark(b, 'flaying') > prof_mark(a, 'flaying') or int(b.get('held') or 0) > int(a.get('held') or 0):
        return PASS, 'flayed a tier %s corpse: flaying %s -> %s, %d material(s) more' % (
            corpse.get('tier'), '/'.join(str(x) for x in prof_mark(a, 'flaying')), '/'.join(str(x) for x in prof_mark(b, 'flaying')),
            int(b.get('held') or 0) - int(a.get('held') or 0))
    low = ' '.join(str(t) for t in texts or []).lower()
    if channel:
        return SKIP, 'the channel started and nothing came (interrupted: a monster, a step)'
    if low:
        return SKIP, 'the corpse said: %s' % str(texts[0])[:70]
    if b.get('corpse') is None:
        return SKIP, 'the corpse was gone after the use (decayed, or taken by a hand)'
    return FAIL, 'the bot stood next to a fresh corpse, used the knife on it and no flaying started and no word came'


async def check_flay_walk(io, name, cls, level):
    """flaying: the bot waits at its hunt for a fresh corpse of its own kills, takes a knife from the Material Broker when it has none, walks to the corpse
    and uses the knife on it: the Flaying experience or the materials rise"""
    key = 'flay_walk'
    a = await io.helper('gather state', 'gather', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester gather (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if not a.get('enabled') or not a.get('levelOk'):
        return Result(key, name, cls, SKIP, 'level %s: the professions open at level %s' % (a.get('level') or level, a.get('minLevel')))
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    io.raid_mode([name], True, keep_flee=True)
    try:
        waited = 0.0
        while not a.get('corpse') and waited < FLAY_WAIT and io.alive():
            await io.sleep(3.0)
            waited += 3.0
            a = await io.helper('gather state', 'gather', ANSWER) or a
        if not a.get('corpse'):
            return Result(key, name, cls, SKIP, str((a.get('flayGuide') or {}).get('why') or 'no fresh corpse')[:90], fallbacks)
        if not (a.get('tools') or {}).get('flaying'):
            a2, why = await buy_tool(io, name, a, TOOL_KNIFE, fallbacks)
            if why:
                return Result(key, name, cls, SKIP, why, fallbacks)
            a = a2 or a
            if not (a.get('tools') or {}).get('flaying'):
                return Result(key, name, cls, FAIL, 'bought the obsidian knife from the Material Broker and the backpack holds none (%s)' % a.get('buyNote', '?'), fallbacks)
        knife = tool_row(a, TOOL_KNIFE)
        if knife is None:
            return Result(key, name, cls, SKIP, 'the broker lists no obsidian knife: its client id is unknown', fallbacks)
        a = await io.helper('gather state', 'gather', ANSWER) or a
        if not a.get('corpse'):
            return Result(key, name, cls, SKIP, 'the corpse was gone when the bot came back from the broker', fallbacks)
        if (a.get('flayGuide') or {}).get('mode') == 'walk':
            how, got = await walk_by_path(io, r, 'gather corpse', 'gather', 1)
            if how != 'foot':
                return Result(key, name, cls, SKIP, 'no way on foot to the corpse: %s' % str((got or {}).get('err') or 'far')[:60], fallbacks)
            await io.sleep(1.0)
            a = await io.helper('gather state', 'gather', ANSWER) or a
        corpse = a.get('corpse')
        if not corpse or int(corpse.get('d') or 0) > 1:
            return Result(key, name, cls, SKIP, 'the corpse is gone or %s tiles away after the walk' % (corpse or {}).get('d'), fallbacks)
        before = a
        texts = await io.use_item_with(knife['clientId'], corpse['pos'], corpse['clientId'], corpse.get('stackpos') or 0, 1.5)
        channel, after, waited = False, None, 0.0
        while waited <= FLAY_CHANNEL and io.alive():
            await io.sleep(1.0)
            waited += 1.0
            after = await io.helper('gather state', 'gather', ANSWER)
            if isinstance(after, dict):
                channel = channel or bool(after.get('gathering'))
                if prof_mark(after, 'flaying') > prof_mark(before, 'flaying'):
                    break
        status, text = flay_verdict(before, after, channel, texts)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        io.raid_mode([name], False)
        await io.go('hunt')


def angle_verdict(a, b, casts, texts):
    """(status, text): a = the look before the first cast of the rod, b = after the last, casts = how many were made, texts = the server's lines meanwhile"""
    if not isinstance(b, dict):
        return SKIP, 'no look after the cast'
    f0, f1 = a.get('fishing') or {}, b.get('fishing') or {}
    skill = (int(f1.get('level') or 0), int(f1.get('tries') or 0)) > (int(f0.get('level') or 0), int(f0.get('tries') or 0))
    xp = prof_mark(b, 'angling') > prof_mark(a, 'angling')
    held = int(b.get('held') or 0) - int(a.get('held') or 0)
    if held > 0 and not xp:
        return FAIL, 'the line brought %d material(s) and the Angling experience did not rise' % held
    if skill or xp or held > 0:
        return PASS, 'angling after %d cast(s): Fishing tries %s -> %s, Angling %s -> %s, %d material(s)' % (
            casts, f0.get('tries'), f1.get('tries'), '/'.join(str(x) for x in prof_mark(a, 'angling')), '/'.join(str(x) for x in prof_mark(b, 'angling')), max(0, held))
    low = ' '.join(str(t) for t in texts or [])
    if low:
        return SKIP, 'the cast said: %s' % low[:70]
    return SKIP, '%d cast(s) of the rod gave no Fishing try and no word (the rod needs bait, or the water is not fishable)' % casts


async def check_angle_walk(io, name, cls, level):
    """angling: the nearest fishable water on foot, a rod from the Material Broker when the bot has none, the rod cast at the water a few times: the
    Fishing skill tries, the Angling experience or the materials rise"""
    key = 'angle_walk'
    a = await io.helper('gather state', 'gather', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester gather (old helper file)')
    if a.get('err'):
        return Result(key, name, cls, SKIP, str(a['err'])[:80])
    if not a.get('enabled') or not a.get('levelOk'):
        return Result(key, name, cls, SKIP, 'level %s: the professions open at level %s' % (a.get('level') or level, a.get('minLevel')))
    if not a.get('water'):
        return Result(key, name, cls, SKIP, str((a.get('angleGuide') or {}).get('why') or 'no fishable water near')[:90])
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    io.raid_mode([name], True, keep_flee=True)
    try:
        if not (a.get('tools') or {}).get('angling'):
            a2, why = await buy_tool(io, name, a, TOOL_ROD, fallbacks)
            if why:
                return Result(key, name, cls, SKIP, why, fallbacks)
            a = a2 or a
            if not (a.get('tools') or {}).get('angling'):
                return Result(key, name, cls, FAIL, 'bought the fishing rod from the Material Broker and the backpack holds none (%s)' % a.get('buyNote', '?'), fallbacks)
        rod = tool_row(a, TOOL_ROD)
        if rod is None:
            return Result(key, name, cls, SKIP, 'the broker lists no fishing rod: its client id is unknown', fallbacks)
        a = await io.helper('gather state', 'gather', ANSWER) or a
        if not a.get('water'):
            return Result(key, name, cls, SKIP, 'no fishable water near after the broker', fallbacks)
        if (a.get('angleGuide') or {}).get('mode') == 'walk':
            how, got = await walk_by_path(io, r, 'gather water', 'gather', 2)
            if how != 'foot':
                return Result(key, name, cls, SKIP, 'no way on foot to the water: %s' % str((got or {}).get('err') or 'far')[:60], fallbacks)
            await io.sleep(1.0)
            a = await io.helper('gather state', 'gather', ANSWER) or a
        water = a.get('water')
        if not water or int(water.get('d') or 0) > 2:
            return Result(key, name, cls, SKIP, 'the walk ended %s tiles from the water' % (water or {}).get('d'), fallbacks)
        before, after, texts, casts = a, None, [], 0
        while casts < ANGLE_CASTS and io.alive():
            texts += await io.use_item_with(rod['clientId'], water['pos'], water['clientId'], water.get('stackpos') or 0, 1.0)
            casts += 1
            await io.sleep(ANGLE_PAUSE)
            after = await io.helper('gather state', 'gather', ANSWER)
            if isinstance(after, dict) and angle_verdict(before, after, casts, [])[0] != SKIP:
                break
        status, text = angle_verdict(before, after, casts, texts)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        io.raid_mode([name], False)
        await io.go('hunt')


# ---- the kill counts of a base kill task: hunt the monster of an accepted task, its counter and the bestiary entry rise
def task_hunt_pick(board, level, skip=()):
    """the offer to hunt: an open one of a single monster (kind hunt: the task names the monster) first, the fewest kills first, then a family task;
    an offer of `skip` (no hunt known for its monster) is left out"""
    rows = [o for o in (board or {}).get('offers') or [] if isinstance(o, dict) and o.get('key') and o.get('state') == 'open' and o.get('key') not in skip]
    rows.sort(key=lambda o: (0 if o.get('kind') == 'hunt' else 1, int(o.get('required') or 0), str(o.get('key'))))
    return rows[0] if rows else None


def task_kills_verdict(t):
    """(status, text) from the trace: faults, name (the monster), key, base (progress at the accept), progress, required, kills0 / kills (the bestiary entry
    before and after), fought, waited, stuck, died, steps, secs, level, fallbacks"""
    if t.get('faults'):
        return FAIL, '; '.join(t['faults'][:3])
    moved = int(t.get('progress') or 0) - int(t.get('base') or 0)
    how = 'level %s, %d step(s) in %d s' % (t.get('level'), t.get('steps', 0), t.get('secs', 0))
    if moved >= TASK_KILLS:
        k0, k1 = t.get('kills0'), t.get('kills')
        if k0 is not None and k1 is not None and int(k1) <= int(k0):
            return FAIL, 'the task %s counted %d kill(s) and the bestiary entry of %s stays at %s kills' % (t.get('key'), moved, t.get('name'), k1)
        return PASS, '%s: the task counter went from %s to %s of %s, the bestiary entry from %s to %s kills (%s)' % (
            t.get('name'), t.get('base'), t.get('progress'), t.get('required'), k0, k1, how)
    if t.get('fought', 0) >= SOLO_FIGHT_MIN:
        return FAIL, 'fought %d s in reach of %s and the kill task counter moved %d (kills, credit or the target)' % (t['fought'], t.get('name'), moved)
    if t.get('stuck'):
        return SKIP, 'the walk was blocked at (%d, %d) for %d s (%s)' % (t['stuck'][0], t['stuck'][1], SOLO_STUCK, how)
    if t.get('died'):
        return SKIP, 'the bot died at the hunt of %s (%s)' % (t.get('name'), how)
    if t.get('waited', 0) >= BOUNTY_SPAWN_WAIT:
        return SKIP, 'no %s in sight at its hunt for %d s (%s)' % (t.get('name'), t['waited'], how)
    return SKIP, 'the task counter of %s moved %d in %d s (%s)' % (t.get('name'), moved, t.get('secs', 0), how)


async def task_accept(io, offer):
    """accepts the offer through the Bestiary window; the board after it, or None when the task is not in the active list"""
    reply = await io.request('bestiary', 'accept', {'key': offer['key']}, ('board',), ANSWER)
    after = (reply or {}).get('data') if isinstance(reply, dict) else None
    if isinstance(after, dict) and any(t.get('key') == offer['key'] for t in after.get('tasks') or []):
        return after
    return None


async def check_kill_task_kills(io, name, cls, level):
    """a kill task of the Bestiary board accepted and hunted: the bot walks to the hunt that lists the monster (the bounty board's marks), fights it with
    its own rotation and the task counter and the bestiary entry rise (the `kill` message of the window). The task is abandoned after"""
    key = 'kill_task_kills'
    reply = await io.request('bestiary', 'board', {}, ('board',), ANSWER)
    board = (reply or {}).get('data') if isinstance(reply, dict) else None
    if not isinstance(board, dict):
        return Result(key, name, cls, SKIP, 'no answer from the Bestiary board')
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    fallbacks = []
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'waited': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'level': level, 'fallbacks': fallbacks}
    held, skip, offer, probe = None, set(), None, None
    io.raid_mode([name], True, keep_flee=True)
    try:
        for _ in range(TASK_TRIES):
            offer = task_hunt_pick(board, level, skip)
            if offer is None:
                break
            after = await task_accept(io, offer)
            if after is None:
                skip.add(offer['key'])
                continue
            held = offer['key']
            probe = await io.helper('task state', 'task', ANSWER)
            mine = next((x for x in (probe or {}).get('active') or [] if x.get('key') == held), None) if isinstance(probe, dict) else None
            g = (probe or {}).get('guide') or {} if isinstance(probe, dict) else {}
            if mine is not None and mine.get('monster') and not (g.get('mode') == 'wait' and 'no hunt lists' in str(g.get('why'))):
                break
            await io.request('bestiary', 'abandon', {'key': held}, ('board',), ANSWER)   # no hunt is known for its monster: the next offer
            skip.add(held)
            held, mine = None, None
            board = ((await io.request('bestiary', 'board', {}, ('board',), ANSWER)) or {}).get('data') or board
        if held is None:
            return Result(key, name, cls, SKIP, 'no open kill task with a monster that a hunt mark lists (%d offer(s) tried)' % len(skip))
        trace.update({'name': mine.get('monster'), 'key': held, 'base': mine.get('progress') or 0, 'progress': mine.get('progress') or 0,
                      'required': mine.get('required'), 'kills0': mine.get('kills'), 'kills': mine.get('kills')})
        elapsed, misses, fight_since, wait_since = 0.0, 0, None, None
        while io.alive() and elapsed < TASK_BUDGET:
            s = await io.helper('task state', 'task', ANSWER)
            if not isinstance(s, dict) or s.get('err'):
                misses += 1
                if misses >= SOLO_MISSES:
                    break
                await io.sleep(RAID_LOOK)
                elapsed += RAID_LOOK
                continue
            misses = 0
            mine = next((x for x in s.get('active') or [] if x.get('key') == held), None)
            if mine is None:
                if trace['progress'] - trace['base'] < TASK_KILLS:
                    trace['faults'].append('the accepted kill task %s left the list before the bot had killed enough' % held)
                break
            if (mine.get('progress') or 0) > trace['progress']:
                trace['progress'] = mine['progress']
                trace['kills'] = mine.get('kills')
                fight_since = None
                await io.loot()
            if trace['progress'] - trace['base'] >= TASK_KILLS:
                break
            g = s.get('guide') or {}
            mode = g.get('mode')
            if mode == 'fight':
                fight_since = elapsed if fight_since is None else fight_since
                trace['fought'] = max(trace['fought'], elapsed - fight_since)
            else:
                fight_since = None
            if mode == 'wait' and g.get('area') == 'spawn':
                wait_since = elapsed if wait_since is None else wait_since
                trace['waited'] = max(trace['waited'], elapsed - wait_since)
                if trace['waited'] >= BOUNTY_SPAWN_WAIT:
                    break
            else:
                wait_since = None
            plan = []
            if mode == 'walk' and isinstance(g.get('goal'), dict) and isinstance(s.get('pos'), dict):
                plan = r['walker'].steps(s['pos'], g['goal'], SOLO_STEPS, elapsed)
                if not r['walker'].blocked:
                    got = await hcmd(io, r, 'task path', 'task')
                    steps = raid_path_steps((got or {}).get('path')) if isinstance(got, dict) and not got.get('err') else []
                    plan = steps[:SOLO_STEPS] or plan
                if r['walker'].stuck(elapsed) >= SOLO_STUCK:
                    trace['stuck'] = (s['pos']['x'], s['pos']['y'])
                    break
            for step in plan:
                await raid_walk(io, r, step)
                trace['steps'] += 1
                await io.sleep(RAID_STEP)
                elapsed += RAID_STEP
            await io.sleep(RAID_LOOK)
            elapsed += RAID_LOOK
            trace['secs'] = int(elapsed)
        trace['secs'] = int(elapsed)
        trace['died'] = not io.alive()
        status, text = task_kills_verdict(trace)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        if held:   # the task goes back: its rows are the bot's own
            await io.request('bestiary', 'abandon', {'key': held}, ('board',), ANSWER)
        io.raid_mode([name], False)
        await io.go('hunt')


# settings windows: the pouch loot rules, the Auto Seller, the stash window, the Gambler's reroll
def rules_flags(rules):
    return sorted(k for k, v in (rules or {}).items() if isinstance(v, bool))


def pouch_rules_verdict(before, flipped, restored, flag):
    """(status, text): the rule `flag` was turned over and back through the window"""
    if not isinstance(before, dict) or not rules_flags(before):
        return SKIP, 'no loot rules in the pouches window'
    if not isinstance(flipped, dict):
        return SKIP, 'no answer to the change of the rule %s' % flag
    if flipped.get(flag) != (not before[flag]):
        return FAIL, 'the rule %s was turned from %s and the window shows %s' % (flag, before[flag], flipped.get(flag))
    others = [k for k in before if k != flag and flipped.get(k) != before[k]]
    if others:
        return FAIL, 'turning %s changed %s as well' % (flag, ', '.join(sorted(others)))
    if not isinstance(restored, dict) or any(restored.get(k) != v for k, v in before.items()):
        return FAIL, 'the rules were put back and the window shows %s' % (restored,)
    return PASS, 'rule %s turned %s and back; %d other rule(s) kept' % (flag, before[flag], len(before) - 1)


async def check_pouch_rules(io, name, cls, level):
    """the Loot Pouch rules window: open, turn one rule, read it back, put it back"""
    key = 'pouch_rules'
    reply = await io.request('pouches', 'open', {}, ('settings',), ANSWER)
    st = (reply or {}).get('data') if isinstance(reply, dict) else None
    rules = (st or {}).get('rules') if isinstance(st, dict) else None
    if not isinstance(rules, dict) or not rules_flags(rules):
        return Result(key, name, cls, SKIP, 'no rules in the pouches window')
    flag = rules_flags(rules)[0]
    new = dict(rules)
    new[flag] = not rules[flag]
    flipped = restored = None
    try:
        r2 = await io.request('pouches', 'set', {'rules': new}, ('settings',), ANSWER)
        flipped = ((r2 or {}).get('data') or {}).get('rules') if isinstance(r2, dict) else None
    finally:
        await io.sleep(0.5)   # O656: the server answers one 'set' in 200 ms at most (ChaosRateLimit pouches.set): the put-back came at once and got no answer
        r3 = await io.request('pouches', 'set', {'rules': rules}, ('settings',), ANSWER)
        restored = ((r3 or {}).get('data') or {}).get('rules') if isinstance(r3, dict) else None
    status, text = pouch_rules_verdict(rules, flipped, restored, flag)
    return Result(key, name, cls, status, text)


def autosell_verdict(st, after, back):
    """(status, text): st = the window state, after = after the pause switch, back = after the switch is put back"""
    if not isinstance(st, dict):
        return SKIP, 'no answer from the Auto Seller window'
    if not st.get('unlocked'):
        if not isinstance(after, dict):
            return SKIP, 'the Auto Seller is locked and no answer to the switch'
        if bool(after.get('paused')) != bool(st.get('paused')):
            return FAIL, 'the Auto Seller is locked for the bot and its pause switch moved'
        if not after.get('notice'):
            return FAIL, 'the Auto Seller is locked and the refusal says nothing'
        return PASS, 'the Auto Seller is locked for the bot (store item): the switch was refused with "%s"' % str(after['notice'])[:50]
    if not isinstance(after, dict):
        return SKIP, 'no answer to the pause switch'
    if bool(after.get('paused')) == bool(st.get('paused')):
        return FAIL, 'the pause switch of the Auto Seller did not move (paused %s)' % st.get('paused')
    if not isinstance(back, dict) or bool(back.get('paused')) != bool(st.get('paused')):
        return FAIL, 'the pause switch was put back and the window shows paused %s' % (back or {}).get('paused')
    return PASS, 'Auto Seller: corpse selling switched %s and back' % ('on' if st.get('paused') else 'off')


async def check_autosell_rules(io, name, cls, level):
    """the Auto Seller window: its state; a bot without the store unlock is refused, one with it turns the corpse selling over and back"""
    key = 'autosell_rules'
    reply = await io.request('pouches', 'as_open', {}, ('autoseller',), ANSWER)
    st = (reply or {}).get('data') if isinstance(reply, dict) else None
    if not isinstance(st, dict):
        return Result(key, name, cls, SKIP, 'no answer from the Auto Seller window')
    on = bool(st.get('paused'))   # `on` = corpse selling on: the opposite of paused
    await io.sleep(0.5)   # O656: the pouches.autosell limit is 250 ms: the switch right after the open got no answer
    r2 = await io.request('pouches', 'aspause', {'on': on}, ('autoseller',), ANSWER)
    after = (r2 or {}).get('data') if isinstance(r2, dict) else None
    back = None
    if isinstance(after, dict) and st.get('unlocked'):
        await io.sleep(0.5)
        r3 = await io.request('pouches', 'aspause', {'on': not on}, ('autoseller',), ANSWER)
        back = (r3 or {}).get('data') if isinstance(r3, dict) else None
    status, text = autosell_verdict(st, after, back)
    return Result(key, name, cls, status, text)


def stash_verdict(msgs):
    """(status, text) from the stash messages ({'action': 'Stash', 'data': {'make': ...}}) the window got after SendCategories, SendItems and Find"""
    datas = [m.get('data') for m in msgs or [] if isinstance(m, dict) and isinstance(m.get('data'), dict)]
    tabs = next((d for d in datas if d.get('make') == 'tabs'), None)
    if tabs is None:
        return SKIP, 'the stash sent no tab list (%d message(s))' % len(datas)
    rows = [t for t in tabs.get('tabs') or [] if isinstance(t, dict)]
    if not rows:
        return FAIL, 'the stash lists no tab'
    for t in rows:
        if t.get('size') is not None and t.get('used') is not None and int(t['used']) > int(t['size']):
            return FAIL, 'stash tab %s holds %s of %s' % (t.get('name'), t.get('used'), t.get('size'))
    found = next((d for d in datas if d.get('make') == 'found'), None)
    text = 'stash: %d tab(s), withdraw %s, deposit %s' % (len(rows), tabs.get('canWithdraw'), tabs.get('canDeposit'))
    if found is None:
        return PASS, text + '; no answer to the item search'
    if found.get('error') not in (None, 'short', 'long'):
        return FAIL, 'the item search answered with the error %s' % found.get('error')
    return PASS, text + '; the item search found %s' % found.get('total')


async def check_stash_window(io, name, cls, level):
    """the stash window as a person opens it: the tabs, the items, the item search"""
    key = 'stash_window'
    msgs = await io.collect('stash', 'Stash', [{'make': 'SendCategories', 'sendBlocks': True}, {'make': 'SendItems'}, {'make': 'Find', 'q': 'potion', 'page': 1}], 4.0)
    status, text = stash_verdict(msgs)
    return Result(key, name, cls, status, text)


def gamble_reroll_verdict(a, b, res):
    """(status, text): the Gambler's window before (a) and after (b) the reroll for gold; res = the window's result"""
    d = (res or {}).get('data') if isinstance(res, dict) else None
    if res is None:
        return SKIP, 'no answer to the reroll'
    if isinstance(d, dict) and d.get('ok') is False:
        return SKIP, 'the Gambler refused the reroll: %s' % str(d.get('text'))[:60]
    if not isinstance(b, dict):
        return SKIP, 'no state after the reroll'
    if int(b.get('rerolls') or 0) != int(a.get('rerolls') or 0) + 1:
        return FAIL, 'rerolled and the count went %s -> %s' % (a.get('rerolls'), b.get('rerolls'))
    paid = int(a.get('money') or 0) - int(b.get('money') or 0)
    if paid <= 0:
        return FAIL, 'rerolled the stock and the money did not fall (%s -> %s)' % (a.get('money'), b.get('money'))
    first = [(e.get('i'), e.get('id')) for e in a.get('items') or []]
    now = [(e.get('i'), e.get('id')) for e in b.get('items') or []]
    if first and first == now:
        return FAIL, 'rerolled for %s gold and the stock is the same' % paid
    return PASS, 'rerolled the Gambler\'s stock for %s gold: %d piece(s), rerolls %s -> %s' % (paid, len(now), a.get('rerolls'), b.get('rerolls'))


async def check_gamble_reroll(io, name, cls, level):
    """the Gambler's reroll: fresh crates for gold; the count, the money and the stock must move (the bot keeps the gold for supplies: never below 5000)"""
    key = 'gamble_reroll'
    why, fallbacks = await chore_walk(io, name, 'Mordecai Ashwager')
    if why:
        return Result(key, name, cls, SKIP, why)
    try:
        reply = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(a, dict):
            return Result(key, name, cls, SKIP, 'no state in the Gambler window', fallbacks)
        price = a.get('reroll')
        if price is None:
            return Result(key, name, cls, SKIP, 'no more fresh crates before the next stock (%s rerolls used)' % a.get('rerolls'), fallbacks)
        if int(a.get('money') or 0) - int(price) < 5000:
            return Result(key, name, cls, SKIP, 'the reroll costs %s gold and the bot has %s: it keeps 5000 for supplies' % (price, a.get('money')), fallbacks)
        await io.sleep(GAMBLE_GAP)   # O660: see gear_pieces
        res = await io.request('gamble', 'reroll', {'w': a.get('w')}, ('result',), ANSWER)
        await io.sleep(1.0)
        again = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        status, text = gamble_reroll_verdict(a, (again or {}).get('data') if isinstance(again, dict) else None, res)
        return Result(key, name, cls, status, text, fallbacks)
    finally:
        await io.request('gamble', 'close', {}, [], ANSWER)



# ------------------------------------------------------------------------------------------------ the Greater Rift ladder (O668)
# The Greater Rift (rift tier 16 and up, rift_config.lua `greater`) has a ladder per class, season and mode (greater_ladder.lua) and two weekly
# boards in the Leaderboards window (greater_solo, greater_party). A tester bot is on no ladder: greater_ladder.lua G.record skips a tester guid and the
# ladder query leaves a tester out (Chaos.notTesterSql), the weekly record skips one too (leaderboard.lua). The closed check reads the two boards
# the way a player does and holds that to it: both boards exist, no row carries a tester's name. The run itself (a Greater key from the helper,
# the climb) is for the live run: the helper has no `rift greater` command yet.
GREATER_BOARDS = ('greater_solo', 'greater_party')


def greater_boards_verdict(meta, boards, bot):
    """(status, text) from the Leaderboards meta answer (its `boards` list) and the answers of the two boards ({key: data}): both boards
    listed, no row with the name of the bot or of any tester (a name that starts with 'Tester ')"""
    listed = [b.get('key') for b in (meta or {}).get('boards') or [] if isinstance(b, dict)]
    missing = [k for k in GREATER_BOARDS if k not in listed]
    if missing:
        return SKIP, 'the Leaderboards window lists no %s (the Greater Rift is not installed on this server)' % ' / '.join(missing)
    rows_seen = 0
    for key in GREATER_BOARDS:
        data = boards.get(key)
        if not isinstance(data, dict):
            return SKIP, 'no answer for the %s board' % key
        for row in data.get('rows') or []:
            if not isinstance(row, dict):
                continue
            rows_seen += 1
            who = str(row.get('name') or '')
            if who == bot or who.startswith('Tester '):
                return FAIL, 'a tester bot (%s) is on the %s board: a tester never ranks' % (who, key)
    return PASS, 'both Greater Rift boards answer (%d row(s) of players, no tester on them)' % rows_seen


async def check_closed_greater(io, name, cls, level):
    """the Greater Rift boards of the Leaderboards window exist and hold no tester bot (closed mode: a tester is on no ladder)"""
    key = 'closed_greater'
    meta = await io.request('leaderboard', 'open', {}, ['meta'], ANSWER)
    if meta is None:
        return Result(key, name, cls, SKIP, 'no answer from the Leaderboards window')
    answers = {}
    for board in GREATER_BOARDS:
        reply = await io.request('leaderboard', 'get', {'board': board}, ['board'], ANSWER)
        answers[board] = (reply or {}).get('data') if isinstance(reply, dict) else None
    status, text = greater_boards_verdict((meta or {}).get('data'), answers, name)
    return Result(key, name, cls, status, text)


# ------------------------------------------------------------------------------------------------ the Realm War (O864 phase 7)
# closed_realmwar: one content source credited to the bot (TEST ONLY `!tester realmwar source`, the call the content itself makes:
# ChaosRealmWar.onSource) gains exactly what realm_war_model.py says from the bot's war week before it: the source's points by its level,
# the daily falloff on the war day's activity, the carry, the weekly cap. The bot's row is a tester row (never in the score). While
# realmwar_config.lua enabled = false every answer is "realm war off" and the check says SKIP with that reason.
REALMWAR_OFF = 'realm war off'
REALMWAR_SOURCE = ('rift', 15)   # a rift of tier 15: the top of points.rift, a source every war level plays


def realmwar_model_cfg():
    """the config numbers of realm_war_model.py (luajit or lua5.3 through realm_war_numbers.lua), or None"""
    import importlib
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        M = importlib.import_module('realm_war_model')
        return M, M.load()['cfg']
    except (SystemExit, Exception):   # no interpreter, an old copy: the check cannot compare
        return None, None


def realmwar_gain_verdict(a, M, cfg):
    """(status, text) of one `!tester realmwar source` answer against realm_war_model.expected_gain"""
    if not isinstance(a, dict):
        return SKIP, 'no answer to !tester realmwar (old helper file)'
    if a.get('err') == REALMWAR_OFF or a.get('on') is False:
        return SKIP, REALMWAR_OFF
    if a.get('err'):
        return SKIP, str(a['err'])[:80]
    before, after, now = a.get('before') or {}, a.get('state') or {}, a.get('now') or {}
    if before.get('side') not in ('sky', 'hell'):
        return SKIP, 'the bot has no war side (it picks one in the Realm War window first)'
    if now.get('frozen'):
        return SKIP, 'the week is frozen for its result (Sunday night): no source pays'
    if a.get('multiClient'):
        return SKIP, 'a multi-client character earns contract points only'
    if M is None or cfg is None:
        return SKIP, 'realm_war_model.py could not run here (luajit or lua5.3)'
    want = M.expected_gain(cfg, str(a.get('kind')), float(a.get('arg') or 0), int(a.get('level') or 0), before, now)
    got = int(a.get('gained') or 0)
    moved = int(after.get('points') or 0) - int(before.get('points') or 0)
    if got != want:
        return FAIL, '%s %s gained %d war points, realm_war_model.py says %d (activity %s, carry %s, under the cap %s)' % (
            a.get('kind'), a.get('arg'), got, want, before.get('dayAct'), before.get('carry'), before.get('capPts'))
    if moved < got:
        return FAIL, 'the source said +%d but the week holds +%d points' % (got, moved)
    return PASS, '%s %s: +%d war points as realm_war_model.py says (activity %s, under the cap %s)' % (
        a.get('kind'), a.get('arg'), got, before.get('dayAct'), before.get('capPts'))


async def check_closed_realmwar(io, name, cls, level):
    """one content source's war points against realm_war_model.py (closed mode; SKIP "realm war off" while the war is off)"""
    key = 'closed_realmwar'
    a = await io.helper('realmwar state', 'realmwar', ANSWER)
    if not isinstance(a, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester realmwar (old helper file)')
    if a.get('err') == REALMWAR_OFF or a.get('on') is False:
        return Result(key, name, cls, SKIP, REALMWAR_OFF)
    need = int(a.get('minContentLevel') or 0)
    if int(a.get('level') or level or 0) < need:
        return Result(key, name, cls, SKIP, 'level %d: a content source counts from level %d' % (int(a.get('level') or level or 0), need))
    if (a.get('state') or {}).get('side') not in ('sky', 'hell'):
        await io.request('realmWar', 'chooseSide', {'side': 'sky' if sum(map(ord, name)) % 2 == 0 else 'hell'}, ['msg'], ANSWER)
        await io.sleep(0.5)
    fb = ['realmwar source (TEST ONLY: ChaosRealmWar.onSource, the call the content makes; the bot\'s row is a tester row)']
    r = await io.helper('realmwar source %s %d' % REALMWAR_SOURCE, 'realmwar', ANSWER)
    M, cfg = realmwar_model_cfg()
    status, text = realmwar_gain_verdict(r, M, cfg)
    return Result(key, name, cls, status, text, fb)


# ------------------------------------------------------------------------------------------------ the spell upgrades, live (O686 phase 8)
# The live pass of the ranks, Forms, combos and awakening (docs/SPELL_UPGRADES.md, server/README.md "Spell upgrades live pass (O686 phase 8)"):
# four closed checks that run on a server whose installed spell_ranks_config.lua has `enabled = true`, `track = true` and `testersEarn = true`
# (the run's own copy: the repository stays off; with the switch off every one of them says SKIP). They talk to the game the way the Spellbook
# window does (opcode 168: open, pick, awaken) and read the rest through the TEST ONLY helper command `!tester spellup` (helper v40): the rank
# state of the bot, a rank or Seals granted (counted as fallbacks), the monster health factor H on two fresh copies of a monster, and the log of the
# factors the hooks of ChaosPassiveDealt applied to the bot's hits (rank, combo, awakening) with the combo rows that fired.
SPELLUP_HUNT = 600.0      # seconds closed_spell_ranks hunts (the live pass: 10 to 15 minutes; testers.py --spellup-minutes sets it)
SPELLUP_LOOK = 30.0       # seconds between two looks while the bot hunts
SPELLUP_GAP = 0.7         # seconds between two pick or awaken requests: the server drops one inside 500 ms of the last (ChaosRateLimit spellforms / spellawaken)
SPELLUP_CAST_RUN = 120.0  # seconds the forms and awakening checks let the bot fight with the upgrade on
RANK_PACE_BASIS = 0.16    # SP an hour of on-level hunting the main spell earns at the typical share (spell_upgrade_model.py)
RANK_PACE_BAND = (0.2, 4.0)   # the main spell's SP an hour of hunting, as a multiple of the basis: outside it is a bug, inside it is reported
RANK_TOTAL_MAX = 2.1      # all SP of the kills over the kills' value: at most 1, the catch-up doubles a low spell (rank_core catchUp.mult 2)
H_TOL = 0.003             # the live health factor against Chaos.healthFactor, plus the rounding of the health
FORM_MIN_PRICE, FORM_PER_LEVEL, FORM_FREE_RANK = 10000, 150, (10, 20)   # spell_ranks_config.lua forms: the price of a paid change, the ranks of Form I and II
COMBO_BAND = (1.10 - 1e-6, 1.20 + 1e-6)   # spell_combos_config.lua band: every combo is +10% to +20% of the first hit
COMBO_REPEAT_MS, COMBO_GLOBAL_MS = 6000, 1200   # spell_combos_config.lua limits
AWAKE_BONUS = 1.10        # spell_awakening_config.lua bonus: +10% on the hit
AWAKE_MARK_MAX = 1.5      # a spent mark (awakened.csv MARK.pct 0.5) multiplies the hit once more
SEAL_COSTS = (92, 156, 229)   # spell_awakening_config.lua slots: the Seals of slot 1, 2, 3 (O871 phase 2: one counter, the hours of the design kept)
# the six element reactions and what a bot needs to cast one: (row id, element of the first spell, element of the second)
COMBO_REACTIONS = (('steam_burst', 'ice', 'fire'), ('thermal_shock', 'fire', 'ice'), ('overload', 'energy', 'fire'),
                   ('pyre_of_the_dead', 'death', 'fire'), ('mudslide', 'earth', 'ice'), ('consecrated_ash', 'fire', 'holy'))
# the signature combos (spell_combos_config.lua rows of kind class and heal): (row id, spell ids of the first cast, spell ids of the second); both spells must be at rank 5
COMBO_CLASS_ROWS = (('pinned_shot', (99, 100), (218, 144, 19)), ('meat_grinder', (2,), (220, 105, 221)), ('anvil_chain', (196,), (84,)),
                    ('backstab', (240,), (45, 157)), ('rotting_curse', (182,), (183, 113, 185)), ('psychic_shatter', (53,), (228, 43)),
                    ('echoing_mend', (96,), (97,)))
COMBO_CLASS_RANK = 5


def spellup_on(a):
    """(ok, why) from a `!tester spellup` answer: the probe is there and the switch is on"""
    if not isinstance(a, dict):
        return False, 'no answer to !tester spellup (old helper file)'
    if a.get('err'):
        return False, str(a['err'])[:80]
    if not a.get('on'):
        return False, 'the spell ranks switch is off on this server (the live pass turns it on in the run\'s copy of spell_ranks_config.lua)'
    return True, ''


def spell_sp_by_id(state):
    """{spell id: (rank, SP)} from a state answer's `spells` rows [id, rank, SP]"""
    out = {}
    for row in (state or {}).get('spells') or []:
        if isinstance(row, (list, tuple)) and len(row) >= 3:
            out[int(row[0])] = (int(row[1]), float(row[2]))
    return out


def spell_ranks_verdict(a, b, seconds, health=None, wire=None):
    """(status, text) of the hunt of closed_spell_ranks. a, b: the state answers before and after `seconds` of hunting; health: the `spellup h` answer;
    wire: the data of the opcode 168 `state` message after it. The SP the kills gave against the kills' value (the experience gained over the model's
    experience an hour, ranks config refXpPerHour), the main spell's SP an hour of hunting against RANK_PACE_BASIS, the wire state against the
    helper's, the live H against Chaos.healthFactor"""
    ok, why = spellup_on(b)
    if not ok:
        return SKIP, why
    if not isinstance(a, dict) or not a.get('loaded') or not b.get('loaded'):
        return SKIP, 'the spell ranks of the bot are not loaded'
    if not b.get('track') or not b.get('earn'):
        return SKIP, 'the live pass needs track and testersEarn on (a tester earns no SP otherwise)'
    ref = float(b.get('ref') or 0)
    d_exp = int(b.get('exp') or 0) - int(a.get('exp') or 0)
    if ref <= 0 or d_exp <= 0:
        return SKIP, 'the bot gained no experience in %d s (no kill to rank by)' % seconds
    hours = d_exp / ref   # hours of on-level hunting the kills are worth
    before, after = spell_sp_by_id(a), spell_sp_by_id(b)
    gains = {sid: sp - before.get(sid, (0, 0.0))[1] for sid, (rank, sp) in after.items()}
    gains = {sid: g for sid, g in gains.items() if g > 1e-9}
    total = sum(gains.values())
    problems, notes = [], []
    if total <= 0:
        return FAIL, 'no SP in %d s although the bot gained %d experience (%.3f hours of hunting by the model)' % (seconds, d_exp, hours)
    if total / hours > RANK_TOTAL_MAX:
        problems.append('the kills gave %.2f SP for %.3f hours of hunting (%.2f a hour, at most %.1f)' % (total, hours, total / hours, RANK_TOTAL_MAX))
    main_sid = max(gains, key=lambda k: gains[k])
    main_rate = gains[main_sid] / hours
    lo, hi = RANK_PACE_BAND
    if not RANK_PACE_BASIS * lo <= main_rate <= RANK_PACE_BASIS * hi:
        problems.append('the main spell (%d) earned %.3f SP a hour of hunting, the model basis is %.2f (band %.2f to %.2f)' % (
            main_sid, main_rate, RANK_PACE_BASIS, RANK_PACE_BASIS * lo, RANK_PACE_BASIS * hi))
    ups = sorted(sid for sid, (rank, sp) in after.items() if rank > before.get(sid, (0, 0.0))[0])
    if isinstance(wire, dict):
        rows = {int(r[0]): int(r[1]) for r in (wire.get('s') or []) if isinstance(r, (list, tuple)) and len(r) >= 2}
        if wire.get('on') is not True:
            problems.append('the opcode 168 state says on=%s with the switch on' % wire.get('on'))
        bad = sorted(sid for sid, (rank, sp) in after.items() if sid in rows and rows[sid] != rank)
        if bad:
            problems.append('the state message and the server disagree on the rank of spell(s) %s' % bad[:4])
        if not rows:
            problems.append('the state message lists no spell although %d have SP' % len(after))
    else:
        notes.append('no state message')
    if isinstance(health, dict) and not health.get('err'):
        off, on, hf = health.get('off'), health.get('on'), float(health.get('hf') or 1)
        if off and on:
            ratio = on / off
            if abs(ratio - hf) > H_TOL + 1.0 / off:
                problems.append('the live monster health factor is %.4f (%s on, %s off), Chaos.healthFactor says %.4f at level %s' % (
                    ratio, on, off, hf, health.get('level')))
            else:
                notes.append('H %.4f live vs %.4f (%s health %s off, %s on)' % (ratio, hf, health.get('name'), off, on))
    elif isinstance(health, dict):
        notes.append('H not measured: %s' % str(health.get('err'))[:50])
    top = ' '.join('%d:%.3f/h' % (sid, gains[sid] / hours) for sid in sorted(gains, key=lambda k: -gains[k])[:4])
    text = 'SP +%.4f in %d s (%d spells, %.3f a hunting hour of %.3f, main spell %d %.3f a hour vs basis %.2f; by spell %s), %d rank-up(s)%s%s' % (
        total, seconds, len(gains), total / hours, hours, main_sid, main_rate, RANK_PACE_BASIS, top, len(ups), (' ' + str(ups[:4])) if ups else '',
        ('; ' + '; '.join(notes)) if notes else '')
    if problems:
        return FAIL, '; '.join(problems) + ' | ' + text
    return PASS, text


async def check_closed_spell_ranks(io, name, cls, level):
    """the bot hunts SPELLUP_HUNT seconds with the spell ranks on: SP and ranks against the model's pace, the opcode 168 state, the monster health factor"""
    key = 'closed_spell_ranks'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    if not await io.go('hunt'):
        return Result(key, name, cls, SKIP, not_at_hunt(io))
    await io.helper('spellup clear', 'spellup', ANSWER)   # a rank, Seals or an awakening an earlier check granted is not the pace of the kills
    await io.sleep(SETTLE)
    a = await io.helper('spellup state', 'spellup', ANSWER) or a
    spent = 0.0
    health = None
    pushed = None   # the spell put just under its next rank by the helper (TEST ONLY), once a kill has paid some SP: the rank-up and its message are seen live
    while spent < SPELLUP_HUNT and io.alive():
        await io.sleep(SPELLUP_LOOK)
        spent += SPELLUP_LOOK
        if pushed is None:
            seen = await io.helper('spellup state', 'spellup', ANSWER)
            rows = [r for r in ((seen or {}).get('spells') or []) if int(r[1]) < 20]   # the spell with the most SP that has a next rank
            if rows:
                near = await io.helper('spellup near %d' % int(rows[0][0]), 'spellup', ANSWER)
                if isinstance(near, dict) and not near.get('err'):
                    pushed = near.get('near')
                    a = await io.helper('spellup state', 'spellup', ANSWER) or a   # the SP the kills pay from here, not the push
                    spent = 0.0   # the hunt measured is the one after the push
        if health is None or health.get('err') or not health.get('off'):   # until a monster stood near at a look
            probe = await io.helper('spellup h', 'spellup', ANSWER)
            if isinstance(probe, dict):
                health = probe
    if not io.alive():
        return Result(key, name, cls, SKIP, 'the bot died or left in the hunt after %d s' % spent)
    b = await io.helper('spellup state', 'spellup', ANSWER)
    opened = await io.request('spellRanks', 'open', {}, ('state',), ANSWER)
    wire = (opened or {}).get('data') if isinstance(opened, dict) else None
    status, text = spell_ranks_verdict(a, b, int(spent), health, wire)
    fb = []
    if pushed:
        fb.append('spellup near (TEST ONLY: the SP of spell %s put just under its next rank, rank %s)' % (pushed[0], pushed[1]))
        up = spell_sp_by_id(b).get(int(pushed[0]), (0, 0.0))[0]
        text += '; push on spell %s from rank %s: %s' % (pushed[0], pushed[1], ('rank %d after the next kills' % up) if up > int(pushed[1]) else 'no rank-up in the rest of the hunt')
        if status == PASS and up <= int(pushed[1]) and spent >= SPELLUP_LOOK * 2:
            status, text = FAIL, 'a spell at 0.0005 SP under its next rank gained no rank in %d s of kills | %s' % (int(spent), text)
    return Result(key, name, cls, status, text, fb)


def form_expectations(level, bank_before=None, bank_after=None):
    """the price of a paid Form change at `level` (spell_ranks_config.lua forms: max(minPrice, perLevel x level))"""
    return max(FORM_MIN_PRICE, FORM_PER_LEVEL * int(level))


def level_gate_skip(steps, what):
    """O752 (spell_milestones_config.lua): a step the server refused because the bot is under the level gate of a Form tier, an awakening slot
    or the spell's awakening. The rules then cannot be walked at this level: (SKIP, text) or None"""
    for label, want, got in steps or []:
        if isinstance(got, dict) and not got.get('ok') and got.get('why') in ('level', 'slotlevel') and want.get('why') != got.get('why'):
            need = got.get('need') or got.get('level') or '?'
            return SKIP, '%s: %s waits for level %s (O752 spell path milestones), the bot is under it' % (what, label, need)
    return None


def spell_forms_verdict(t):
    """(status, text) from the trace of closed_spell_forms: {'level', 'spell': [id, name], 'kinds', 'steps': [(label, want, got)], 'bank': [before, after],
    'log': the `spellup log` row of the spell after the fight, 'picks': the Forms held at the end}. A step is expected to answer
    {ok, why, price} as `want` says (the keys of want must all equal the answer's)."""
    steps = t.get('steps') or []
    if not steps:
        return SKIP, 'no Form step ran'
    gate = level_gate_skip(steps, 'Forms')
    if gate:
        return gate
    bad = []
    for label, want, got in steps:
        if not isinstance(got, dict):
            bad.append('%s: no answer' % label)
            continue
        miss = ['%s=%s (wanted %s)' % (k, got.get(k), v) for k, v in want.items() if got.get(k) != v]
        if miss:
            bad.append('%s: %s' % (label, ', '.join(miss)))
    bank = t.get('bank') or [None, None]
    price = form_expectations(t.get('level') or 0)
    if bank[0] is not None and bank[1] is not None and bank[0] - bank[1] != price:
        bad.append('the paid change took %s gold from the bank, the price is %s' % (bank[0] - bank[1], price))
    log = t.get('log') or []
    hit_note = 'no hit of the spell seen with the Forms on'
    if len(log) >= 11 and log[8]:
        hit_note = '%d hit(s) of the spell with the Forms on, mean %d, best %d, rank factor %.3f' % (log[8], log[9] / max(1, log[8]), log[10], log[2])
    if bad:
        return FAIL, '; '.join(bad[:4]) + ' | ' + hit_note
    kinds = '/'.join(str(k) for k in (t.get('kinds') or [])[:4])
    return PASS, '%s (id %s): %d Form steps answered as the rules say (rank gate, first pick free, window, form1 gate, paid change %d gold, refusals); kinds %s; %s' % (
        (t.get('spell') or ['?', '?'])[1], (t.get('spell') or ['?'])[0], len(steps), price, kinds, hit_note)


async def check_closed_spell_forms(io, name, cls, level):
    """Forms on a TEST ONLY rank: Form I at rank 10 and II at 20, the first pick free, the free window, a paid change, the refusals, then a fight with them on"""
    key = 'closed_spell_forms'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    fb = ['spellup rank (TEST ONLY rank grant)', 'gold to N (TEST ONLY bank top-up)']
    f = await io.helper('spellup forms', 'spellup', ANSWER)
    rows = [r for r in ((f or {}).get('forms') or []) if isinstance(r, (list, tuple)) and len(r) >= 4 and not r[2]]
    if not rows:
        return Result(key, name, cls, SKIP, 'the bot has no learned attack spell with Forms (level %s)' % level)
    rot = getattr(io, 'rotation_names', lambda: [])()
    row = next((r for r in rows if str(r[1]).lower() in rot), rows[0])
    sid, sname, kinds = int(row[0]), str(row[1]), row[3]
    steps = []

    async def pick(tier, which, sp=sid):
        await io.sleep(SPELLUP_GAP)
        reply = await io.request('spellRanks', 'pick', {'spell': sp, 'tier': tier, 'pick': which}, ('pick',), ANSWER)
        return (reply or {}).get('data') if isinstance(reply, dict) else None

    async def grant(rank):
        g = await io.helper('spellup rank %d %d' % (sid, rank), 'spellup', ANSWER)
        return isinstance(g, dict) and not g.get('err')

    await io.helper('spellup clear', 'spellup', ANSWER)
    if not await grant(5):
        return Result(key, name, cls, SKIP, 'the rank grant was refused', fb)
    steps.append(('Form I at rank 5', {'ok': False, 'why': 'rank'}, await pick(1, 1)))
    await grant(10)
    steps.append(('first Form I pick', {'ok': True, 'why': 'first', 'price': 0, 'f1': 1}, await pick(1, 1)))
    steps.append(('Form II at rank 10', {'ok': False, 'why': 'rank'}, await pick(2, 1)))
    steps.append(('the other Form I inside the free window', {'ok': True, 'why': 'window', 'price': 0, 'f1': 2}, await pick(1, 2)))
    steps.append(('the same pick again', {'ok': True, 'why': 'same', 'noop': True}, await pick(1, 2)))
    steps.append(('a pick that does not exist', {'ok': False, 'why': 'spell'}, await pick(1, 3)))
    steps.append(('a spell with no Forms', {'ok': False, 'why': 'spell'}, await pick(1, 1, 499)))
    await grant(20)
    steps.append(('first Form II pick', {'ok': True, 'why': 'first', 'price': 0, 'f2': 1}, await pick(2, 1)))
    lvl = int(getattr(getattr(io, 'bot', None), 'level', 0) or level)
    price = form_expectations(lvl)
    await io.helper('gold to %d' % (price + 20000), 'gold', ANSWER)
    g0 = await io.helper('gold', 'gold', ANSWER)
    steps.append(('a paid change of Form I (not the last pick)', {'ok': True, 'why': 'paid', 'price': price, 'f1': 1}, await pick(1, 1)))
    g1 = await io.helper('gold', 'gold', ANSWER)
    bank = [(g0 or {}).get('bank'), (g1 or {}).get('bank')]
    await io.helper('spellup log clear', 'spellup', ANSWER)
    if await io.go('hunt'):
        await io.sleep(SPELLUP_CAST_RUN)
    lg = await io.helper('spellup log', 'spellup', ANSWER)
    row_log = next((r for r in ((lg or {}).get('log') or []) if r and int(r[0]) == sid), [])
    picks = ((await io.helper('spellup state', 'spellup', ANSWER)) or {}).get('forms')
    await io.helper('spellup clear', 'spellup', ANSWER)
    status, text = spell_forms_verdict({'level': lvl, 'spell': [sid, sname], 'kinds': kinds, 'steps': steps, 'bank': bank, 'log': row_log, 'picks': picks})
    return Result(key, name, cls, status, text, fb)


def spell_combos_verdict(log, fires, tried, state=''):
    """(status, text) from the `spellup log` rows and fires after the casts of closed_spell_combos. Every proc a factor inside COMBO_BAND, no row twice on
    one target inside COMBO_REPEAT_MS, no two combos of the bot inside COMBO_GLOBAL_MS; `tried`: the pairs cast [(row id, spell 1, spell 2)]"""
    procs = sum(int(r[3]) for r in log or [] if len(r) >= 6)
    bad = []
    for r in log or []:
        if len(r) >= 6 and int(r[3]) and not COMBO_BAND[0] <= float(r[5]) <= COMBO_BAND[1]:
            bad.append('spell %s: a combo factor %.3f (best) outside +10%% to +20%%' % (r[0], float(r[5])))
        if len(r) >= 6 and int(r[3]) and not COMBO_BAND[0] <= float(r[4]) <= COMBO_BAND[1]:
            bad.append('spell %s: a combo factor %.3f (mean) outside +10%% to +20%%' % (r[0], float(r[4])))
    last_by = {}
    prev = None
    for f in sorted((x for x in fires or [] if len(x) >= 3), key=lambda x: x[2]):
        row, tid, ms = f[0], f[1], f[2]
        if (row, tid) in last_by and ms - last_by[(row, tid)] < COMBO_REPEAT_MS:
            bad.append('combo %s fired on the same target twice in %d ms (the repeat guard is %d)' % (row, ms - last_by[(row, tid)], COMBO_REPEAT_MS))
        if prev is not None and ms - prev < COMBO_GLOBAL_MS and ms != prev:
            bad.append('two combos %d ms apart (the pause is %d)' % (ms - prev, COMBO_GLOBAL_MS))
        last_by[(row, tid)] = ms
        prev = ms
    rows = sorted({str(f[0]) for f in fires or [] if f})
    if bad:
        return FAIL, '; '.join(bad[:3])
    if not tried:
        return SKIP, 'the bot has no pair of spells for an element reaction (rows tried: none)'
    if not procs:
        return SKIP, 'no combo proc in the casts of %d pair(s) %s (a miss, a dead target or a cooldown)%s' % (len(tried), [t[0] for t in tried][:3], state)
    return PASS, '%d combo proc(s) of rows %s, every factor inside +10%% to +20%%, repeat guard %d ms and pause %d ms held; pairs cast %s' % (
        procs, rows, COMBO_REPEAT_MS, COMBO_GLOBAL_MS, [t[0] for t in tried][:6])


async def check_closed_spell_combos(io, name, cls, level):
    """the element reactions the bot's spells make: cast the first spell, then the second inside the window, count the procs and their factors; the repeat
    and the pause are held by the log of the fires"""
    key = 'closed_spell_combos'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    f = await io.helper('spellup combos', 'spellup', ANSWER)
    by_el, by_id = {}, {}
    pause = getattr(io, 'pause_rotation', None)   # the bot's rotation is paused while the check casts a pair
    for r in (f or {}).get('spells') or []:
        if isinstance(r, (list, tuple)) and len(r) >= 3:
            by_id[int(r[0])] = str(r[1])
            if r[2] and not (len(r) > 3 and r[3]):
                by_el.setdefault(str(r[2]), []).append((int(r[0]), str(r[1])))
    if not by_id:
        return Result(key, name, cls, SKIP, 'no spell with ranks in the bot\'s book')
    fb = []
    if not await io.go('hunt'):
        return Result(key, name, cls, SKIP, not_at_hunt(io))
    await io.sleep(SETTLE)
    await io.helper('spellup log clear', 'spellup', ANSWER)
    words = {str(s.get('name')): s.get('words') for s in (io.class_spells() if hasattr(io, 'class_spells') else [])}
    tried = []
    for rid, e1, e2 in COMBO_REACTIONS:
        if e1 not in by_el or e2 not in by_el or not io.alive():
            continue
        s1, s2 = by_el[e1][0], by_el[e2][0]
        w1, w2 = words.get(s1[1]), words.get(s2[1])
        if not w1 or not w2:
            continue
        for _ in range(2):   # the second round is inside the repeat guard of the first: it must not fire again on the same target
            await io.helper('spellup mob', 'spellup', ANSWER)   # monsters beside the bot: the cast needs a target (TEST ONLY, counted below)
            if pause:
                pause(name, True)
            try:
                if not await io.cast_words_of(name, w1):
                    await io.sleep(2.2)
                    await io.cast_words_of(name, w1)
                await io.sleep(2.2)
                await io.cast_words_of(name, w2)
                await io.sleep(1.0)
            finally:
                if pause:
                    pause(name, False)
            await io.sleep(1.5)
        tried.append((rid, s1[1], s2[1]))
    async def when_ready(w1, w2, limit=60.0):
        """wait (at most `limit` s) until both spells of a pair are off cooldown: a signature combo's second spell is often a long cooldown one"""
        ready_in = getattr(io, 'ready_in', None)
        waited = 0.0
        while ready_in and io.alive() and waited < limit and max(ready_in(name, w1) or 0.0, ready_in(name, w2) or 0.0) > 0:
            await io.sleep(1.0)
            waited += 1.0
        return waited

    for rid, firsts, seconds in COMBO_CLASS_ROWS:   # a signature combo of the bot's class: both spells at rank 5 (a TEST ONLY grant), the first, then the second
        first = next((x for x in firsts if x in by_id), None)
        second = next((x for x in seconds if x in by_id), None)
        w1, w2 = words.get(by_id.get(first)), words.get(by_id.get(second))
        if first is None or second is None or not w1 or not w2 or not io.alive():
            continue
        for sid in (first, second):
            await io.helper('spellup rank %d %d' % (sid, COMBO_CLASS_RANK), 'spellup', ANSWER)
        fb.append('spellup rank (TEST ONLY: rank %d for %s)' % (COMBO_CLASS_RANK, rid))
        for _ in range(2):
            await when_ready(w1, w2)
            await io.helper('spellup mob', 'spellup', ANSWER)
            if pause:
                pause(name, True)   # the rotation would take the attack group between the two casts
            try:
                if not await io.cast_words_of(name, w1):
                    await io.sleep(2.2)
                    await io.cast_words_of(name, w1)
                await io.sleep(2.1)
                await io.cast_words_of(name, w2)
                await io.sleep(1.0)
            finally:
                if pause:
                    pause(name, False)
            await io.sleep(1.5)
        tried.append((rid, by_id[first], by_id[second]))
    if io.alive():   # then the bot's own rotation fights on: its casts make reactions too (the bot's rotation and the forced casts share the attack group)
        await io.sleep(SPELLUP_CAST_RUN)
    lg = await io.helper('spellup log', 'spellup', ANSWER)
    c = await io.helper('spellup combos', 'spellup', ANSWER) or {}
    state = ' [combos on %s, ring %s, cast events live %s]' % (c.get('combos'), c.get('ring'), c.get('events'))
    status, text = spell_combos_verdict((lg or {}).get('log'), (lg or {}).get('fires'), tried, state)
    if tried:
        fb.append('spellup mob (TEST ONLY: three sturdy Rats beside the bot, the first its target, for the casts)')
    return Result(key, name, cls, status, text, fb)


def spell_awaken_verdict(t):
    """(status, text) from the trace of closed_spell_awaken: {'steps': [(label, want, got)], 'log': the log row of the awakened spell, 'seals': [before, after],
    'cost': the Seals the first slot took}. The refusals (rank, forms, seals, unknown spell, a slot that is taken or not there), the first awakening, the
    cost of its slot, the +10% on the hit"""
    steps = t.get('steps') or []
    if not steps:
        return SKIP, 'no awakening step ran'
    gate = level_gate_skip(steps, 'awakening')
    if gate:
        return gate
    bad = []
    for label, want, got in steps:
        if not isinstance(got, dict):
            bad.append('%s: no answer' % label)
            continue
        miss = ['%s=%s (wanted %s)' % (k, got.get(k), v) for k, v in want.items() if got.get(k) != v]
        if miss:
            bad.append('%s: %s' % (label, ', '.join(miss)))
    s0, s1 = (list(t.get('seals') or []) + [None, None])[:2]
    s0, s1 = seal_count(s0), seal_count(s1)
    if s0 is not None and s1 is not None and s0 - s1 != SEAL_COSTS[0]:
        bad.append('slot 1 took %d Seals, the cost is %d' % (s0 - s1, SEAL_COSTS[0]))
    log = t.get('log') or []
    note = 'no hit of the awakened spell seen'
    if len(log) >= 8 and log[6]:
        mean = float(log[7])
        low, high = (float(log[11]), float(log[12])) if len(log) >= 13 else (mean, mean)
        note = '%d awakened hit(s), factor %.3f to %.3f (mean %.3f), %s hit(s) of the spell in all' % (log[6], low, high, mean, log[8] if len(log) > 8 else '?')
        # the +10% on every hit; a MARK signature spends a mark on the next single target hit once: +50% on that hit (awakened.csv MARK.pct)
        if abs(low - AWAKE_BONUS) > 0.0011:
            bad.append('the lowest awakened hit factor is %.3f, the bonus is %.2f' % (low, AWAKE_BONUS))
        if high > AWAKE_BONUS * AWAKE_MARK_MAX + 0.0011:
            bad.append('the highest awakened hit factor is %.3f, a bonus and a spent mark make at most %.3f' % (high, AWAKE_BONUS * AWAKE_MARK_MAX))
    if t.get('dormant') is False:
        bad.append('a spell the bot no longer knew kept its awakening slot at login')
    if bad:
        return FAIL, '; '.join(bad[:4]) + ' | ' + note
    return PASS, '%s awakened (slot 1 for %d Seals), %d step(s) answered as the rules say; %s' % (t.get('spell') or '?', SEAL_COSTS[0], len(steps), note)


async def check_closed_spell_awaken(io, name, cls, level):
    """awakening on TEST ONLY Seals and a TEST ONLY rank 20 with both Forms: the refusals, one awakening, its slot cost, the +10% on the hits"""
    key = 'closed_spell_awaken'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    fb = ['spellup rank (TEST ONLY rank grant)', 'spellup seals (TEST ONLY Seals)', 'gold to N (TEST ONLY bank top-up)']
    kept = [x for x in (a.get('slots') or []) if x]   # an awakening a run before left (the check does not clear it): it must have survived this login (dormant sync)
    f = await io.helper('spellup forms', 'spellup', ANSWER)
    rows = [r for r in ((f or {}).get('forms') or []) if isinstance(r, (list, tuple)) and len(r) >= 4 and not r[2]]
    if not rows:
        return Result(key, name, cls, SKIP, 'the bot has no learned attack spell with Forms (level %s)' % level)
    rot = getattr(io, 'rotation_names', lambda: [])()
    row = next((r for r in rows if str(r[1]).lower() in rot), rows[0])
    sid, sname = int(row[0]), str(row[1])
    other = next((int(r[0]) for r in rows if int(r[0]) != sid), None)
    steps = []

    async def awaken(spell, slot=None):
        data = {'spell': spell}
        if slot is not None:
            data['slot'] = slot
        await io.sleep(SPELLUP_GAP)
        reply = await io.request('spellRanks', 'awaken', data, ('awaken',), ANSWER)
        return (reply or {}).get('data') if isinstance(reply, dict) else None

    async def pick(tier, which, spell):
        await io.sleep(SPELLUP_GAP)
        reply = await io.request('spellRanks', 'pick', {'spell': spell, 'tier': tier, 'pick': which}, ('pick',), ANSWER)
        return (reply or {}).get('data') if isinstance(reply, dict) else None

    async def forms(spell):
        """both Forms of the spell by the window's own pick; a pick the server refuses (live run 2026-12-10: why=level, the O752 Form gate of a bot
        under the spell's Form level) is written by the TEST ONLY helper, so the awakening's own rules are still walked"""
        got = [await pick(1, 1, spell), await pick(2, 1, spell)]
        bad = [g for g in got if not (isinstance(g, dict) and g.get('ok'))]
        if bad:
            await io.helper('spellup pick %d 1 1' % spell, 'spellup', ANSWER)
            why = (bad[0] or {}).get('why') if isinstance(bad[0], dict) else 'no answer'
            fb.append('spellup pick (TEST ONLY Forms: the window\'s pick of spell %d answered %s)' % (spell, why))

    await io.helper('spellup clear', 'spellup', ANSWER)
    await io.helper('spellup rank %d 19' % sid, 'spellup', ANSWER)
    steps.append(('awaken below rank 20', {'ok': False, 'why': 'rank'}, await awaken(sid)))
    await io.helper('spellup rank %d 20' % sid, 'spellup', ANSWER)
    steps.append(('awaken with no Forms picked', {'ok': False, 'why': 'forms'}, await awaken(sid)))
    await forms(sid)
    steps.append(('awaken with no Seals', {'ok': False, 'why': 'seals'}, await awaken(sid)))
    steps.append(('awaken a spell with no awakening row', {'ok': False, 'why': 'spell'}, await awaken(499)))
    s0 = (await io.helper('spellup seals %d' % SEAL_COSTS[0], 'spellup', ANSWER) or {}).get('seals')
    steps.append(('awaken into a slot that does not exist', {'ok': False, 'why': 'slot'}, await awaken(sid, 11)))
    first = await awaken(sid, 1)
    steps.append(('the first awakening, slot 1', {'ok': True, 'slot': 1}, first))
    s1 = ((await io.helper('spellup state', 'spellup', ANSWER)) or {}).get('seals')
    steps.append(('awaken the same spell again', {'ok': False, 'why': 'already'}, await awaken(sid)))
    if other is not None:
        steps.append(('a second spell below rank 20', {'ok': False, 'why': 'rank'}, await awaken(other)))
        await io.helper('spellup rank %d 20' % other, 'spellup', ANSWER)
        await forms(other)
        steps.append(('a second awakening with the Seals of slot 1 spent: slot 2 asks for more', {'ok': False, 'why': 'seals', 'slot': 2}, await awaken(other)))
    await io.helper('spellup log clear', 'spellup', ANSWER)
    if await io.go('hunt'):
        await io.sleep(SPELLUP_CAST_RUN)
    lg = await io.helper('spellup log', 'spellup', ANSWER)
    row_log = next((r for r in ((lg or {}).get('log') or []) if r and int(r[0]) == sid), [])
    await io.helper('spellup log clear', 'spellup', ANSWER)   # the awakening itself stays: the next login must keep it (the first look of the next run)
    status, text = spell_awaken_verdict({'steps': steps, 'seals': [s0, s1], 'log': row_log, 'spell': sname})
    if kept:
        text += '; at this login the slots %s of an earlier run were kept' % kept
    return Result(key, name, cls, status, text, fb)


# ------------------------------------------------------------------------------------------------ the spell upgrades, live pass part 2 (O686 phase 8b)
# What the phase 8 pass left open (server/README.md "Spell upgrades live pass, part 2 (O686 phase 8b)"): the PvP half rule with the combos, a dormant
# awakening after a class change, the nine signature kinds, the Seal sources, the Forms' hit gain, the wire state. Helper v42 (`spellup sig | fstat |
# pick | awk | class | source`, the PvP cell of the log). Every grant is TEST ONLY and a named fallback of the result.
SPELLUP_PVP_FIGHT = 150.0   # seconds the two bots fight in the Marches after the combo pairs
SPELLUP_PVP_MEET = 240.0   # seconds the two bots walk to each other in the Marches before the casts (phase 8c)
SPELLUP_PVP_CASTS = 5   # casts of its awakened spell a bot aims at the foe in the Marches (phase 8c)
PVP_ENTER_TRIES, PVP_ENTER_WAIT = 4, 25.0   # tries to enter the Marches, seconds between two (a bot just out of combat is refused)
PINNACLE_SEAL_WAIT = 240.0   # seconds the Pinnacle Seal check waits for the arena to open and the boss to come
RANK_POWER_PCT = 0.9        # spell_ranks_config.lua effects.damage.power: percent a rank adds to a damage hit
PVP_RANK_SHARE = 0.5        # spell_ranks_config.lua pvp.rank: the share of a rank's power that counts against a player (design 5.2)
AWAKE_BONUS_PCT = 0.10      # spell_awakening_config.lua bonus
AWAKE_PVP = 1.0 + AWAKE_BONUS_PCT * PVP_RANK_SHARE   # the awakened hit on a player: the bonus at the PvP half
SIG_CAP_SHARE = 0.25        # spell_awakening_config.lua signature.capShare: a cast's signature deals at most this share of the cast's own damage
SIG_CAP_TOL = 0.02          # slack on the cap (rounding of the per-hit amounts)
SIG_OPS = {'PULSE': 'pulse', 'LINE': 'line', 'MARK': 'mark', 'RINGS': 'rings', 'ECHO': 'echo', 'SHIELD': 'shield', 'CDCUT': 'cdcut', 'LEECH': 'leech',
           'REFLECT': 'reflect'}   # the kind of awakened.csv -> the action name of spell_awakening_core.lua A.plan
SIG_KINDS = tuple(SIG_OPS)
SIG_BATCH, SIG_BATCHES, SIG_CASTS, SIG_WAIT = 3, 4, 2, 9.0   # spells awakened at once (3 slots), batches, casts of each spell, seconds the pulses of a cast run
SEAL_SOURCES = {'waystone': {'minTier': 16, 'perClear': 1, 'firstClear': 1}, 'rift': {'minTier': 16, 'perRun': 1, 'climb': 1}, 'pinnacle': {'perKill': 2}}
SEAL_ALL = sum(SEAL_COSTS)   # the Seals of the three slots together (spell_awakening_config.lua slots)
FORM_GAIN_TOL, FORM_GAIN_BAD = 0.20, 0.30   # the live gain against the planned one: a note beyond the first, a failure beyond the second
FORM_CASTS, FORM_SPELLS, FORM_READY = 6, 1, 40.0   # casts of each variant, spells sampled, seconds to wait for a cooldown
FORM_VARIANTS = (('none', 0, 0), ('I-1', 1, 0), ('I-2', 2, 0), ('I-1+II-1', 1, 1), ('I-1+II-2', 1, 2), ('none-2', 0, 0))   # (label, Form I pick, Form II pick); the Form-less variant is cast again at the end
DORMANT_FAMILY = ('Warrior', 'Juggernaut', 'Berserker', 'Beastmaster')   # a class of these changes to a Mystic, any other to a Warrior


async def su_cmd(io, who, command):
    """a `!tester spellup` command of the check's own bot (who None) or of another bot"""
    if who is None:
        return await io.helper(command, 'spellup', ANSWER)
    return await io.helper_of(who, command, 'spellup', ANSWER)


async def su_request(io, who, action, data, expect):
    if who is None:
        reply = await io.request('spellRanks', action, data, expect, ANSWER)
    else:
        reply = await io.request_of(who, 'spellRanks', action, data, expect, ANSWER)
    return (reply or {}).get('data') if isinstance(reply, dict) else None


async def su_book(io, who=None):
    """({spell id: name}, {element: [(id, name)]}, {heal ids}) of the bot's book, from `spellup combos`"""
    f = await su_cmd(io, who, 'spellup combos')
    by_id, by_el, heal = {}, {}, set()
    for r in (f or {}).get('spells') or []:
        if isinstance(r, (list, tuple)) and len(r) >= 3:
            sid = int(r[0])
            by_id[sid] = str(r[1])
            if len(r) > 3 and r[3]:
                heal.add(sid)
            elif r[2]:
                by_el.setdefault(str(r[2]), []).append((sid, str(r[1])))
    return by_id, by_el, heal


async def su_forms_rows(io, who=None):
    """the rows [id, name, heal, kinds, signature kinds] of the spells of the bot with Forms"""
    f = await su_cmd(io, who, 'spellup forms')
    return [r for r in ((f or {}).get('forms') or []) if isinstance(r, (list, tuple)) and len(r) >= 4]


async def su_awaken(io, who, sid):
    """TEST ONLY: rank 20 and both Forms written for the spell, then the awaken request (the bot's own, as the window sends it) -> the answer"""
    await su_cmd(io, who, 'spellup rank %d 20' % sid)
    await su_cmd(io, who, 'spellup pick %d 1 1' % sid)
    await io.sleep(SPELLUP_GAP)
    return await su_request(io, who, 'awaken', {'spell': sid}, ('awaken',))


async def su_when_ready(io, name, words, limit=FORM_READY):
    """waits (at most `limit` s) until the spell of `words` is off cooldown; -> seconds waited"""
    ready_in = getattr(io, 'ready_in', None)
    waited = 0.0
    while ready_in and io.alive() and waited < limit and (ready_in(name, words) or 0.0) > 0:
        await io.sleep(1.0)
        waited += 1.0
    return waited


def su_words(io):
    return {str(s.get('name')): s.get('words') for s in (io.class_spells() if hasattr(io, 'class_spells') else [])}


# ---- 1. combos and awakening in PvP
def spell_pvp_verdict(bots, tried):
    """(status, text). bots: [{'name', 'log': the `spellup log` rows, 'sig': the `spellup sig` rows, 'awake': [spell ids], 'ranks': {spell id: rank}}]; tried: the combo
    pairs cast at the foe [(row id, spell 1, spell 2)]. A PvP row of the log has a negative spell id: the half rule says the rank gives rank x 0.9% x 0.5, an
    awakened hit +5%, no combo fires, the signature never runs (design 5.2: owner 2026-11-20)"""
    problems, hits, ranked, awake_n = [], 0, [], 0
    awake_f = []
    for b in bots:
        for r in b.get('log') or []:
            if len(r) < 13 or int(r[0]) >= 0:
                continue
            sid = -int(r[0])
            hits += max(int(r[8]), int(r[1]))   # the combat log does not credit a hit on a player to the spell: the rank factor calls count it
            rank = int((b.get('ranks') or {}).get(sid, 0))
            want = 1.0 + rank * RANK_POWER_PCT / 100.0 * PVP_RANK_SHARE
            if int(r[1]):
                ranked.append(float(r[2]))
                if abs(float(r[2]) - want) > 0.002:
                    problems.append('%s spell %d: the rank factor on a player is %.3f, rank %d at the PvP half is %.3f' % (b['name'][-3:], sid, float(r[2]), rank, want))
            if int(r[3]):
                problems.append('%s spell %d: %d combo proc(s) on a player (combos are off in PvP)' % (b['name'][-3:], sid, int(r[3])))
            if sid in (b.get('awake') or []):
                if int(r[6]):
                    awake_n += int(r[6])
                    awake_f.append(float(r[7]))
                    if abs(float(r[7]) - AWAKE_PVP) > 0.002 or float(r[12]) > AWAKE_PVP + 0.001:
                        problems.append('%s spell %d: the awakened hit on a player is %.3f (best %.3f), the PvP half of +10%% is %.3f' % (
                            b['name'][-3:], sid, float(r[7]), float(r[12]), AWAKE_PVP))
            elif int(r[6]):
                problems.append('%s spell %d: an awakening factor on a spell that is not awakened' % (b['name'][-3:], sid))
        for r in b.get('sig') or []:
            if len(r) >= 13 and (int(r[11]) or int(r[12])):
                problems.append('%s spell %d: the signature ran in PvP (%d action(s), %d damage)' % (b['name'][-3:], int(r[0]), int(r[11]), int(r[12])))
    if problems:
        return FAIL, '; '.join(problems[:4])
    if not hits:
        return SKIP, 'no spell hit of a bot on the foe tester was logged'
    if not tried:
        return SKIP, '%d PvP hit(s) logged but no combo pair could be cast at the foe (the bot\'s book has no reaction pair)' % hits
    if not awake_f:
        return SKIP, '%d PvP hit(s) logged (rank factor %s) but no awakened spell hit the foe' % (hits, ('%.3f' % (sum(ranked) / len(ranked))) if ranked else 'none')
    ids = {str(n): int(sid) for sid, n in ((bots[0].get('by_id') or {}) if bots else {}).items()}
    pvp_ids = {-int(r[0]) for r in (bots[0].get('log') or []) if len(r) >= 13 and int(r[0]) < 0 and int(r[1])} if bots else set()
    landed = [t for t in tried if ids.get(str(t[2])) in pvp_ids] if ids else list(tried)   # a pair counts when its second spell hit the foe (a PvP row of the log)
    if ids and not landed:
        return SKIP, '%d PvP hit(s) logged but the second spell of no combo pair %s hit the foe' % (hits, [t[0] for t in tried][:4])
    casts = sum(int(r[10]) for b in bots for r in (b.get('sig') or []) if len(r) >= 13)
    rank_txt = 'rank factor %.3f' % (sum(ranked) / len(ranked)) if ranked else 'no ranked hit'
    awake_txt = 'awakened hit %.3f over %d hit(s) (want %.3f)' % (sum(awake_f) / len(awake_f), awake_n, AWAKE_PVP)
    return PASS, '%d PvP hit(s) of %d bot(s): %s at the half rule, %s, 0 combo procs after %d pair(s) cast at the foe (%d landed their second spell on it) %s, signature never ran (%d awakened cast(s) in PvP)' % (
        hits, len(bots), rank_txt, awake_txt, len(tried), len(landed), [t[0] for t in landed][:4], casts)


async def check_closed_spell_pvp(io, name, cls, level):
    """two testers fight in the Marches with every attack spell at rank 20, one spell each awakened: the rank factor and the awakened hit on a player are the PvP
    half, a combo pair cast at the foe makes no combo, the signature does not run"""
    key = 'closed_spell_pvp'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    other = await io.partner()
    if not other:
        return Result(key, name, cls, SKIP, 'no free bot in game')
    fb = ['spellup rank (TEST ONLY rank grants)', 'spellup pick (TEST ONLY Forms)', 'spellup seals (TEST ONLY Seals)', 'spellup mana (TEST ONLY mana top-up)', 'pvp aim (the foe as the target)']
    bots, pair_words = [], {}
    for who in (None, other):
        nm = name if who is None else other
        await su_cmd(io, who, 'spellup clear')
        by_id, by_el, heal = await su_book(io, who)
        attack = sorted(sid for sid in by_id if sid not in heal)
        for sid in attack:
            await su_cmd(io, who, 'spellup rank %d 20' % sid)
        forms = [r for r in await su_forms_rows(io, who) if not r[2]]
        rot = getattr(io, 'rotation_names', lambda: [])() if who is None else []
        pick = next((r for r in forms if str(r[1]).lower() in rot), forms[0] if forms else None)
        leech = [r for r in forms if 'LEECH' in sig_kinds_of(r[4] if len(r) > 4 else '')]   # phase 8d: a LEECH signature must not heal in PvP either
        if leech:
            pick = leech[0]
        awake = []
        if pick is not None:
            await su_cmd(io, who, 'spellup seals %d' % SEAL_COSTS[0])
            got = await su_awaken(io, who, int(pick[0]))
            if isinstance(got, dict) and got.get('ok'):
                awake.append(int(pick[0]))
        bots.append({'name': nm, 'ranks': {sid: 20 for sid in attack}, 'awake': awake, 'by_el': by_el, 'by_id': by_id, 'log': None, 'sig': None, 'who': who})
        await su_cmd(io, who, 'spellup log clear')
        await su_cmd(io, who, 'spellup sig clear')
    if not any(b['awake'] for b in bots):
        return Result(key, name, cls, SKIP, 'no spell of the bots could be awakened (no spell with Forms in the book)', fb)
    if not await io.go('town') or not await io.go_of(other, 'town'):
        return Result(key, name, cls, SKIP, 'the helper did not bring both bots to the temple', fb)
    await io.sleep(SETTLE)
    squad = [pvp_bot(name, True), pvp_bot(other, False)]
    trace = new_trace({'level': level}, [], was_in=False, both=False, ended=False, foe_hp=None)
    tried = []
    io.raid_mode([name, other], True)
    try:
        text = ''
        for attempt in range(PVP_ENTER_TRIES):   # the Marches refuse a bot that is in combat (the lock is about a minute after the last hunt): wait it out in the temple
            a1 = await io.request('pvpZone', 'enter', {'accept': True}, ['*'], ANSWER)
            b1 = await io.request_of(other, 'pvpZone', 'enter', {'accept': True}, ['*'], ANSWER)
            if a1 is None or b1 is None:
                return Result(key, name, cls, SKIP, 'no answer from the Marches window (not installed)', fb)
            if await pvp_wait_inside(io, squad, 'zone', SETTLE * 3):
                text = ''
                break
            text = str(((a1 or {}).get('data') or {}).get('text', '') or ((b1 or {}).get('data') or {}).get('text', ''))[:80]
            await io.sleep(PVP_ENTER_WAIT)
        else:
            return Result(key, name, cls, SKIP, 'both bots were not inside the Marches after %d tries: %s' % (PVP_ENTER_TRIES, text or 'no text'), fb)
        # phase 8c: both rotations stay paused from here to the end of the casts (two level 500 bots kill each other in a few seconds with their own spells, and the zone then puts
        # them out: the casts below must come first and be the only ones). The bots walk until the lead stands within reach of the foe (the guide says fight), not until a foe
        # reads below 100% (a bot at 61% of its health is not a hurt foe)
        words = su_words(io)
        me = bots[0]
        pause = getattr(io, 'pause_rotation', None)
        if pause:
            pause(name, True)
            pause(other, True)
        await pvp_play(io, squad, 'zone', trace, SPELLUP_PVP_MEET, stop=lambda t: t['fought'] >= 3)
        # the awakened spell of each bot is cast at the foe on purpose: `pvp aim` takes the foe tester as the target (the Marches hold monsters), mana to the top, SPELLUP_PVP_CASTS
        # casts a bot; the hit on the foe is the awakened +5% on top of the rank at the half, and the signature does not run
        for r, b in zip(squad, bots):
            nm, sids = b['name'], [sid for sid in b['awake'] if words.get(str(b['by_id'].get(sid)))]
            b['aimlog'] = []
            if not sids or not io.alive():
                b['aimlog'].append('no words for the awakened spell' if b['awake'] else 'no awakened spell')
                continue
            w = words[str(b['by_id'][sids[0]])]
            for _ in range(SPELLUP_PVP_CASTS):
                if not io.alive():
                    break
                await su_when_ready(io, nm, w, 30.0)
                await su_cmd(io, b['who'], 'spellup mana')
                aim = await hcmd(io, r, 'pvp aim', 'pvp')
                foe = (aim or {}).get('foe') if isinstance(aim, dict) else None
                note = 'aim %s place %s foe %s' % ((aim or {}).get('aimed') if isinstance(aim, dict) else 'no answer', (aim or {}).get('place') if isinstance(aim, dict) else None,
                                                    ('%s tiles%s' % (foe.get('dist'), '' if foe.get('seen') else ' unseen')) if isinstance(foe, dict) else 'none')
                if isinstance(aim, dict) and aim.get('aimed') is False:
                    b['aimlog'].append(note)
                    await io.sleep(2.0)
                    continue
                cast = await io.cast_words_of(nm, w)
                if cast:
                    b['aimed'] = b.get('aimed', 0) + 1
                b['aimlog'].append('%s, cast %s' % (note, cast))
                await io.sleep(1.2)
        for rid, e1, e2 in COMBO_REACTIONS:   # the lead casts the pairs at the foe: first spell, 2.2 s, the second
            if e1 not in me['by_el'] or e2 not in me['by_el'] or not io.alive() or len(tried) >= 3:
                continue
            s1, s2 = me['by_el'][e1][0], me['by_el'][e2][0]
            w1, w2 = words.get(s1[1]), words.get(s2[1])
            if not w1 or not w2:
                continue
            await su_when_ready(io, name, w1, 30.0)
            await su_when_ready(io, name, w2, 30.0)
            await su_cmd(io, None, 'spellup mana')
            await hcmd(io, squad[0], 'pvp aim', 'pvp')   # the foe tester is the target, not a monster of the zone
            if await io.cast_words_of(name, w1):
                await io.sleep(2.2)
                await hcmd(io, squad[0], 'pvp aim', 'pvp')
                if await io.cast_words_of(name, w2):
                    tried.append((rid, s1[1], s2[1]))
                await io.sleep(1.0)
        if pause:
            pause(name, False)
            pause(other, False)
        trace['stuck'] = None
        await pvp_play(io, squad, 'zone', trace, SPELLUP_PVP_FIGHT)
        for b in bots:
            lg = await su_cmd(io, b['who'], 'spellup log')
            sg = await su_cmd(io, b['who'], 'spellup sig')
            b['log'], b['sig'] = (lg or {}).get('log'), (sg or {}).get('sig')
        status, text = spell_pvp_verdict(bots, tried)
        if trace.get('faults'):
            status, text = FAIL, '; '.join(trace['faults'][:3])
        if status == SKIP:
            text += ' [foe health %s%%, fought %d s of %d, both inside %s, awakened casts aimed at the foe %s; log rows (spell, hits, rank calls) %s]' % (
                trace.get('foe_hp'), int(trace.get('fought') or 0), int(trace.get('secs') or 0), trace.get('both'),
                ['%d (%s)' % (b.get('aimed', 0), '; '.join(sorted(set(b.get('aimlog') or []))[:3])) for b in bots],
                [[b['name'][-3:], [(r[0], r[8], r[1]) for r in (b['log'] or [])[:6]]] for b in bots])
        return Result(key, name, cls, status, text, fb)
    finally:
        pause_end = getattr(io, 'pause_rotation', None)
        if pause_end:
            pause_end(name, False)
            pause_end(other, False)
        await io.go('town')
        await io.go_of(other, 'town')
        io.raid_mode([name, other], False)
        for b in bots:
            await su_cmd(io, b['who'], 'spellup clear')


# ---- 2. a dormant awakening after a class change
def seal_count(v):
    """the Seals as one number (O871 phase 2: one counter); a list or a {waystone, rift, pinnacle} table of an older server is summed; None for no value"""
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, dict):
        return sum(int(v.get(k, 0) or 0) for k in ('waystone', 'rift', 'pinnacle'))
    if isinstance(v, (list, tuple)):
        return sum(int(x or 0) for x in v)
    return None


def spell_dormant_verdict(t):
    """(status, text). t: {'before': awk rows [id, name, rank, f1, f2, bit, known, server rank] of the awakened spells, 'after': the same after the class change,
    'back': the same after the change back, 'seals': [before, after the change, after the change back], 'slots': [before, after the change],
    'reawaken': the answer of an awaken request for a freed spell, 'class': [from, to], 'cost': the Seals the slot of that request costs}.
    Design 1.6: a spell the new class does not know is dormant, its slot is free at once, rank and Forms stay, the Seals are not given back; shared
    spells keep everything; back in the old class rank and Forms are there, the awakening is not, a new awakening costs the Seals of its slot again"""
    before = {int(r[0]): r for r in t.get('before') or []}
    after = {int(r[0]): r for r in t.get('after') or []}
    back = {int(r[0]): r for r in t.get('back') or []}
    if not before:
        return SKIP, 'no spell could be awakened'
    bad, dormant, kept = [], [], []
    slots_after = [int(x) for x in (t.get('slots') or [[], []])[1] if x]
    for sid, r in after.items():
        old = before.get(sid)
        if old is None:
            continue
        if list(map(int, r[2:5])) != list(map(int, old[2:5])):
            bad.append('spell %d lost its rank or Forms in the class change (%s to %s)' % (sid, list(old[2:5]), list(r[2:5])))
        if int(r[6]) == 0:
            dormant.append(sid)
            if int(r[5]) or sid in slots_after:
                bad.append('spell %d (%s) is not known by the new class but keeps its awakening slot (design 1.6: freed at once)' % (sid, r[1]))
        else:
            kept.append(sid)
            if not int(r[5]) or sid not in slots_after:
                bad.append('spell %d (%s) is known by both classes but lost its awakening' % (sid, r[1]))
    s = [seal_count(x) for x in (t.get('seals') or [])]
    if len(s) >= 3 and None not in s[:3] and (s[1] != s[0] or s[2] != s[0]):
        bad.append('the Seals changed with the class (%s, %s, %s): they are not given back and not taken' % (s[0], s[1], s[2]))
    for sid, r in back.items():
        old = before.get(sid)
        if old is not None and list(map(int, r[2:5])) != list(map(int, old[2:5])):
            bad.append('spell %d: rank and Forms are not back after the change back (%s to %s)' % (sid, list(old[2:5]), list(r[2:5])))
        if int(r[6]) == 0 and sid in dormant:
            bad.append('spell %d is not known again after the change back' % sid)
    re_ = t.get('reawaken')
    if dormant and isinstance(re_, dict):
        if not re_.get('ok'):
            bad.append('a new awakening of the freed spell is refused: %s' % re_.get('why'))
        elif t.get('cost') and seal_count(re_.get('cost')) != seal_count(t['cost']):
            bad.append('the new awakening costs %s, the slot %s costs %s' % (re_.get('cost'), re_.get('slot'), t['cost']))
    if bad:
        return FAIL, '; '.join(bad[:4])
    if not dormant:
        return SKIP, 'the class change to %s left every awakened spell known (%d kept): no dormant case' % ((t.get('class') or ['?', '?'])[1], len(kept))
    return PASS, 'class %s to %s: %d dormant spell(s) %s freed their slot at once, rank and Forms kept, %d shared spell(s) kept the awakening; Seals unchanged %s; back: rank and Forms there, a new awakening %s' % (
        (t.get('class') or ['?', '?'])[0], (t.get('class') or ['?', '?'])[1], len(dormant), dormant[:3], len(kept), (s[0] if s else '?'),
        ('costs %s as slot %s does' % (seal_count((re_ or {}).get('cost')), (re_ or {}).get('slot'))) if isinstance(re_, dict) and re_.get('ok') else 'not tried')


async def check_closed_spell_dormant(io, name, cls, level):
    """three spells awakened on TEST ONLY Seals, then a class change (the game's own path) to a class of another family and back: the slots of the spells the new class
    does not know are free at once, the rank and Forms stay, the Seals stay spent; shared spells keep their awakening"""
    key = 'closed_spell_dormant'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    fb = ['spellup rank (TEST ONLY rank grants)', 'spellup pick (TEST ONLY Forms)', 'spellup seals (TEST ONLY Seals)', 'spellup class (TEST ONLY class change, changed back)']
    rows = [r for r in await su_forms_rows(io) if not r[2]]
    if len(rows) < 2:
        return Result(key, name, cls, SKIP, 'the bot has fewer than two attack spells with Forms')
    rot = getattr(io, 'rotation_names', lambda: [])()
    rows.sort(key=lambda r: (0 if str(r[1]).lower() in rot else 1, int(r[0])))
    await su_cmd(io, None, 'spellup clear')
    await su_cmd(io, None, 'spellup seals %d' % SEAL_ALL)
    awakened = []
    for r in rows[:3]:
        got = await su_awaken(io, None, int(r[0]))
        if isinstance(got, dict) and got.get('ok'):
            awakened.append(int(r[0]))
    if not awakened:
        return Result(key, name, cls, SKIP, 'no awakening was accepted', fb)
    s0 = await su_cmd(io, None, 'spellup awk')
    t = {'before': (s0 or {}).get('awk'), 'slots': [(s0 or {}).get('slots') or []], 'seals': [(s0 or {}).get('seals')]}
    home = str((s0 or {}).get('vocName') or cls)
    target = 'Mystic' if home in DORMANT_FAMILY else 'Warrior'
    changed = await su_cmd(io, None, 'spellup class %s' % target)
    if not isinstance(changed, dict) or changed.get('err') or not changed.get('ok'):
        return Result(key, name, cls, SKIP, 'the class change was refused: %s' % str((changed or {}).get('err'))[:80], fb)
    try:
        t['class'] = [home, target]
        s1 = await su_cmd(io, None, 'spellup awk')
        t['slots'].append((s1 or {}).get('slots') or [])
        t['seals'].append((s1 or {}).get('seals'))
        after = []
        for sid in awakened:
            r = await su_cmd(io, None, 'spellup awk %d' % sid)
            after.extend((r or {}).get('awk') or [])
        t['after'] = after
    finally:
        await su_cmd(io, None, 'spellup class %s' % home)
    s2 = await su_cmd(io, None, 'spellup awk')
    t['seals'].append((s2 or {}).get('seals'))
    back = []
    for sid in awakened:
        r = await su_cmd(io, None, 'spellup awk %d' % sid)
        back.extend((r or {}).get('awk') or [])
    t['back'] = back
    free = next((int(r[0]) for r in t['after'] or [] if int(r[6]) == 0), None)
    if free is not None:
        await su_cmd(io, None, 'spellup seals %d' % SEAL_COSTS[-1])   # the Seals of the first awakenings are spent: the new one is paid again (TEST ONLY top-up)
        await io.sleep(SPELLUP_GAP)
        t['reawaken'] = await su_request(io, None, 'awaken', {'spell': free}, ('awaken',))
        slot = int((t['reawaken'] or {}).get('slot') or 0)
        if 1 <= slot <= len(SEAL_COSTS):
            t['cost'] = SEAL_COSTS[slot - 1]
    status, text = spell_dormant_verdict(t)
    await su_cmd(io, None, 'spellup clear')
    return Result(key, name, cls, status, text, fb)


# ---- 3. the nine signature kinds
def sig_kinds_of(text):
    return [k for k in str(text or '').split('+') if k in SIG_OPS]


def sig_pick(rows, covered, size=SIG_BATCH):
    """up to `size` spells of the `spellup forms` rows (the 5th element: the signature kinds) that cover the most kinds not in `covered` (none when all
    are covered) -> [(id, name, heal, kinds)]"""
    cands = [(int(r[0]), str(r[1]), bool(r[2]), sig_kinds_of(r[4]) if len(r) > 4 else []) for r in rows]
    cands = [c for c in cands if c[3]]
    out, seen = [], set(covered)
    while cands and len(out) < size:
        cands.sort(key=lambda c: (-len(set(c[3]) - seen), c[0]))
        best = cands.pop(0)
        if not set(best[3]) - seen:
            break
        out.append(best)
        seen |= set(best[3])
    return out


def sig_row_seen(row, kinds, windows=0, marks=0):
    """the kinds of a spell's signature the engine ran: the action names of the row [id, casts, own, planned, cap, damage, heal, shield, hits, "op=n,..", ...]"""
    ops = {}
    for part in str(row[9] if len(row) > 9 else '').split(','):
        if '=' in part:
            k, v = part.split('=', 1)
            ops[k] = int(v)
    seen = [k for k in kinds if ops.get(SIG_OPS[k])]
    if 'CDCUT' in kinds and windows and 'CDCUT' not in seen:
        seen.append('CDCUT')
    if 'MARK' in kinds and marks and 'MARK' not in seen:
        seen.append('MARK')
    return seen, ops


def spell_signature_verdict(t):
    """(status, text). t: {'spells': [{'sid', 'name', 'kinds', 'row': the `spellup sig` row, 'windows', 'marks'}]}. Every awakened spell cast live: its signature actions ran
    (by kind), the damage the signature dealt stays inside the cap of 25% of the cast's own damage, nothing ran in PvP"""
    bad, seen_all, lines, shares = [], set(), [], []
    spells = t.get('spells') or []
    if not spells:
        return SKIP, 'no awakened spell was cast'
    for s in spells:
        row = s.get('row') or []
        if len(row) < 15 or not int(row[1]):
            lines.append('%s: not cast' % s['name'])
            continue
        casts, own, planned, limit, dmg, heal, shield = int(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5]), float(row[6]), float(row[7])
        seen, ops = sig_row_seen(row, s['kinds'], s.get('windows', 0), s.get('marks', 0))
        seen_all |= set(seen)
        share = dmg / own if own > 0 else 0.0
        if own > 0 and share > SIG_CAP_SHARE + SIG_CAP_TOL:
            bad.append('%s: the signature dealt %.1f%% of the cast\'s own damage in %d cast(s) (%d of %d), the cap is %d%%' % (
                s['name'], share * 100, casts, dmg, own, int(SIG_CAP_SHARE * 100)))
        if int(row[11]) or int(row[12]):
            bad.append('%s: the signature ran in PvP' % s['name'])
        if own > 0 and (dmg or heal):
            shares.append(share)
        lines.append('%s %s: %d cast(s), ran %s, own %d, signature damage %d (%.1f%%) heal %d shield %d, planned %d cap %d' % (
            s['name'], '+'.join(s['kinds']), casts, ','.join('%s=%d' % kv for kv in sorted(ops.items())) or 'nothing', own, dmg, share * 100, heal, shield, planned, limit))
    if bad:
        return FAIL, '; '.join(bad[:3]) + ' | ' + '; '.join(lines[:3])
    if not seen_all:
        return SKIP, 'no signature action ran in the casts: %s' % '; '.join(lines[:3])
    return PASS, 'signature kinds run live: %s; every cast inside the %d%% cap (mean share %s); %s' % (
        ','.join(k for k in SIG_KINDS if k in seen_all), int(SIG_CAP_SHARE * 100), ('%.1f%%' % (100 * sum(shares) / len(shares))) if shares else 'n/a', '; '.join(lines[:12]))


async def check_closed_spell_signature(io, name, cls, level):
    """batches of three awakened spells chosen to cover the signature kinds of the bot's book: each cast at three sturdy Rats, the actions the engine ran and the damage
    they asked for against the cap of the cast's own damage"""
    key = 'closed_spell_signature'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    fb = ['spellup rank (TEST ONLY rank grants)', 'spellup pick (TEST ONLY Forms)', 'spellup seals (TEST ONLY Seals)', 'spellup mob (TEST ONLY Rats, the cast target)']
    rows = await su_forms_rows(io)
    if not any(len(r) > 4 and r[4] for r in rows):
        return Result(key, name, cls, SKIP, 'the bot has no spell with an awakening row (an old helper or no Forms)')
    if not await io.go('hunt'):
        return Result(key, name, cls, SKIP, not_at_hunt(io))
    words = su_words(io)
    pause = getattr(io, 'pause_rotation', None)
    covered, results = set(), []
    for batch in range(SIG_BATCHES):
        picks = sig_pick(rows, covered)
        if not picks or not io.alive():
            break
        await su_cmd(io, None, 'spellup clear')
        await su_cmd(io, None, 'spellup seals %d' % SEAL_ALL)
        live = []
        for sid, sname, heal, kinds in picks:
            got = await su_awaken(io, None, sid)
            if isinstance(got, dict) and got.get('ok'):
                live.append((sid, sname, heal, kinds))
            else:
                covered |= set(kinds)   # a spell that does not awaken is not tried again
        await su_cmd(io, None, 'spellup sig clear')
        for sid, sname, heal, kinds in live:
            w = words.get(sname)
            if not w:
                continue
            for _ in range(SIG_CASTS):
                if not io.alive():
                    break
                await su_when_ready(io, name, w)
                await su_cmd(io, None, 'spellup mob')
                if pause:
                    pause(name, True)
                try:
                    await io.cast_words_of(name, w)
                finally:
                    if pause:
                        pause(name, False)
                await io.sleep(SIG_WAIT)
        sg = await su_cmd(io, None, 'spellup sig')
        by_sid = {int(r[0]): r for r in (sg or {}).get('sig') or [] if len(r) >= 15}
        for sid, sname, heal, kinds in live:
            row = by_sid.get(sid) or []
            seen, _ = sig_row_seen(row, kinds, (sg or {}).get('windows', 0), (sg or {}).get('marks', 0)) if row else ([], {})
            covered |= set(seen) | (set(kinds) if not row else set())
            results.append({'sid': sid, 'name': sname, 'kinds': kinds, 'row': row, 'windows': (sg or {}).get('windows', 0), 'marks': (sg or {}).get('marks', 0)})
    await su_cmd(io, None, 'spellup clear')
    if not io.alive():
        return Result(key, name, cls, SKIP, 'the bot died or left during the casts', fb)
    status, text = spell_signature_verdict({'spells': results})
    return Result(key, name, cls, status, text, fb)


# ---- 4. the Seal sources
SEAL_EARN_OFF = 'tester characters earn no Seals (spell_awakening_config.lua testersEarn = false)'


def seal_expect(source, arg, ans):
    """the Seals one credit gives by the config (O871 phase 2: into the one counter): waystone tiers from 16, +1 for the first clear of the tier; a Greater Rift
    run that ends at the shown tier 16 or more, +1 when it is sealed; 2 for a pinnacle kill"""
    c = SEAL_SOURCES[source]
    if source == 'waystone':
        if int(arg) < c['minTier']:
            return 0
        return c['perClear'] + (c['firstClear'] if (ans or {}).get('firstPaid') else 0)
    if source == 'rift':
        if int((ans or {}).get('shown') or 0) < c['minTier']:
            return 0
        return c['perRun'] + (c['climb'] if (ans or {}).get('ok') else 0)
    return c['perKill']


def spell_seals_verdict(steps):
    """(status, text). steps: [(label, source, arg, answer of `spellup source`)]: after minus before of every answer is what the config says"""
    if not steps:
        return SKIP, 'no Seal source ran'
    bad, lines = [], []
    for label, source, arg, ans in steps:
        if not isinstance(ans, dict) or ans.get('err'):
            bad.append('%s: %s' % (label, (ans or {}).get('err', 'no answer') if isinstance(ans, dict) else 'no answer'))
            continue
        got = (seal_count(ans.get('after')) or 0) - (seal_count(ans.get('before')) or 0)
        want = seal_expect(source, arg, ans)
        lines.append('%s +%d' % (label, got))
        if got != want:
            bad.append('%s gave %d Seals, the config says %d' % (label, got, want))
    if bad:
        return FAIL, '; '.join(bad[:3]) + ' | ' + '; '.join(lines)
    return PASS, 'Seals by the config at every source: %s' % '; '.join(lines)


async def check_closed_spell_seals(io, name, cls, level):
    """each content's own credit of Seals, the bot the only player (TEST ONLY: no map, run or fight is played): a waystone tier below and above 16, the first clear, a Greater
    Rift run that fails and one that is sealed, with the deltas read against the config"""
    key = 'closed_spell_seals'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    if isinstance(a, dict) and a.get('sealEarn') is False:   # O840: no Seal can rise, every delta would read as a fault of the sources
        return Result(key, name, cls, SKIP, SEAL_EARN_OFF)
    fb = ['spellup source (TEST ONLY: the content\'s own credit function, the bot as the only player)']
    await su_cmd(io, None, 'spellup clear')
    plan = (('waystone tier 15', 'waystone', 15, 'spellup source waystone 15'),
            ('waystone tier 16, first clear', 'waystone', 16, 'spellup source waystone 16 first'),
            ('waystone tier 16 again', 'waystone', 16, 'spellup source waystone 16 first'),
            ('waystone tier 25', 'waystone', 25, 'spellup source waystone 25'),
            ('Greater Rift tier 16 failed', 'rift', 1, 'spellup source rift 1 fail'),
            ('Greater Rift tier 18 sealed', 'rift', 3, 'spellup source rift 3'))
    steps = []
    for label, source, arg, cmd in plan:
        steps.append((label, source, arg, await su_cmd(io, None, cmd)))
        await io.sleep(0.5)
    status, text = spell_seals_verdict(steps)
    await su_cmd(io, None, 'spellup clear')
    return Result(key, name, cls, status, text, fb)


async def check_closed_spell_seal_pinnacle(io, name, cls, level):
    """the Pinnacle Seals at a real kill: the bot opens a pinnacle fight at the Keeper (a TEST ONLY set of fragments), the boss is killed by the helper through the real death
    event, every member gets the Seals of the config"""
    key = 'closed_spell_seal_pinnacle'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    if isinstance(a, dict) and a.get('sealEarn') is False:   # O840: no Seal can rise, every delta would read as a fault of the sources
        return Result(key, name, cls, SKIP, SEAL_EARN_OFF)
    pa = await io.helper('pinnacle state', 'pinnacle', ANSWER)
    refused = pinnacle_refusal(pa, level)
    if refused:
        return Result(key, name, cls, refused[0], refused[1])
    fb = ['spellup source (TEST ONLY: a whole set of fragments, the Keeper\'s own Open call, the boss killed through its real death event)']
    await su_cmd(io, None, 'spellup clear')
    io.raid_mode([name], True)
    try:
        if not await io.go('town'):
            return Result(key, name, cls, SKIP, 'the helper did not bring the bot to the temple', fb)
        await io.sleep(SETTLE)
        before = ((await su_cmd(io, None, 'spellup state')) or {}).get('seals') or 0
        ans, waited, last = None, 0.0, ''
        while waited <= PINNACLE_SEAL_WAIT and io.alive():
            ans = await su_cmd(io, None, 'spellup source pinnacle')
            if isinstance(ans, dict) and ans.get('hit'):
                break
            if isinstance(ans, dict) and ans.get('waiting'):   # inside the arena: the boss comes after the start delay
                await io.sleep(3.0)
                waited += 3.0
                continue
            last = str((ans or {}).get('err', 'no answer') if isinstance(ans, dict) else 'no answer')
            if 'combat' in last or 'cooldown' in last.lower() or 'wait' in last.lower():   # a bot just out of a fight is refused for a while: wait it out in the temple
                await io.sleep(PVP_ENTER_WAIT)
                waited += PVP_ENTER_WAIT
                continue
            break
        if not isinstance(ans, dict) or not ans.get('hit'):
            return Result(key, name, cls, SKIP, 'no pinnacle boss was killed in %d s: %s' % (int(waited), last[:90] or 'no answer'), fb)
        await io.sleep(6.0)
        after = ((await su_cmd(io, None, 'spellup state')) or {}).get('seals') or 0
        ans = dict(ans, before=before, after=after)
        status, text = spell_seals_verdict([('pinnacle boss killed (%s)' % ans.get('boss'), 'pinnacle', 0, ans)])
        return Result(key, name, cls, status, text, fb)
    finally:
        await io.helper('pinnacle close', 'pinnacle', ANSWER)
        io.raid_mode([name], False)
        await su_cmd(io, None, 'spellup clear')
        await io.go('hunt')


# ---- 5. the Forms' hit gain against the plan of forms.csv
def form_gain_rows(variants):
    """[(label, kinds, casts, landed per cast, planned gain, live gain)] from the variants [{'label', 'row': the `spellup fstat` row}]: the planned gain is what the planner
    of the Forms made of the real casts (the hits with the Forms' main factors, plus the extra hits, dots, bursts and grounds at the uptime of the kind) over the hits before
    the Forms; the live one is the landed damage per cast over the mean of the Form-less variants (phase 8c: one before and one after the Forms, the two bracket the drift of
    the Rats' places and of the damage rolls; a variant with the kinds 'none' is such a base)"""
    parsed = []
    for v in variants:
        row = v.get('row') or []
        if len(row) < 8:
            continue
        done = max(1, int(v.get('ran') or v.get('casts') or 0))   # the casts the server ran when the helper counted them, else the ones the bot said
        parsed.append((v, row, done, float(row[7]) / done))
    bases = [p[3] for p in parsed if str(p[1][5]) == 'none']
    base = sum(bases) / len(bases) if bases else 0.0
    out = []
    for v, row, done, per_cast in parsed:
        if str(row[5]) == 'none':
            out.append((v['label'], 'none', done, per_cast, 1.0, per_cast / base if base > 0 else None, 1.0))
            continue
        orig, adj, extra = float(row[2]), float(row[3]), float(row[4])
        plan = (adj + extra) / orig if orig > 0 else None
        full = (adj + float(row[8])) / orig if orig > 0 and len(row) > 8 else plan   # the plan at an uptime of 1 (the Rats of the check never die or move away)
        out.append((v['label'], str(row[5]), done, per_cast, plan, per_cast / base if base > 0 else None, full))
    return out


def spell_formgain_verdict(samples):
    """(status, text). samples: [{'spell': name, 'variants': [{'label', 'casts', 'row'}]}]; a variant with no Form (kinds 'none') is a base, the first and the last of a
    spell's variants. A variant whose live gain is more than FORM_GAIN_BAD under its planned one lost hits (the Form plans extras that do not land)"""
    bad, notes, lines = [], [], []
    n = 0
    for s in samples:
        rows = form_gain_rows(s.get('variants') or [])
        forms = [r for r in rows if r[1] != 'none']
        bases = [r for r in rows if r[1] == 'none']
        if not forms or not bases:
            continue
        base_txt = ' and '.join('%d' % b[3] for b in bases)
        spread = (max(b[3] for b in bases) - min(b[3] for b in bases)) / (sum(b[3] for b in bases) / len(bases)) if len(bases) > 1 and sum(b[3] for b in bases) > 0 else 0.0
        for label, kinds, casts, per_cast, plan, live, full in forms:
            if plan is None or live is None:
                continue
            n += 1
            lines.append('%s %s [%s]: plan %.2f live %.2f (plan at uptime 1: %.2f; %d cast(s), %d per cast, Form-less %s per cast, spread %d%%)' % (
                s['spell'], label, kinds, plan, live, full, casts, per_cast, base_txt, int(spread * 100)))
            if live < plan - FORM_GAIN_BAD:
                bad.append('%s %s [%s]: plan %.2f, landed %.2f of the Form-less cast' % (s['spell'], label, kinds, plan, live))
            elif live < plan - FORM_GAIN_TOL or live > max(plan, full) + FORM_GAIN_TOL:   # the planner discounts for a pack that dies or moves (uptime); the Rats do neither
                notes.append('%s %s %.2f vs %.2f to %.2f' % (s['spell'], label, live, plan, full))
    if bad:
        return FAIL, '; '.join(bad[:3]) + ' | ' + '; '.join(lines[:4])
    if not n:
        return SKIP, 'no Form variant was cast with a planned gain [%s]' % '; '.join(
            '%s %s: %s' % (s['spell'], v['label'], 'said %s ran %s (server casts %s) row %s' % (v.get('casts'), v.get('ran'), v.get('all'), v.get('row'))) for s in samples for v in (s.get('variants') or [])[:6])
    return PASS, '%d Form variant(s), the landed gain of the combat log against the planned one: %s%s' % (
        n, '; '.join(lines[:8]), ('; outside the plan (by more than %d%%, plan to plan at uptime 1): %s' % (int(FORM_GAIN_TOL * 100), ', '.join(notes[:4]))) if notes else '')


async def check_closed_spell_formgain(io, name, cls, level):
    """one attack spell of the bot at rank 20 cast FORM_CASTS times at three sturdy Rats (5,000,000 health, new ones for each variant) with no Form, each Form I, then Form II
    on one, and with no Form again: the landed damage per cast of the combat log, over the mean of the two Form-less variants, against the gain the Forms' planner made of the
    real casts"""
    key = 'closed_spell_formgain'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    fb = ['spellup rank (TEST ONLY rank grants)', 'spellup pick (TEST ONLY Forms written)', 'spellup mob (TEST ONLY Rats, the cast target)', 'spellup mana (TEST ONLY mana top-up)']
    rows = [r for r in await su_forms_rows(io) if not r[2]]
    if not rows:
        return Result(key, name, cls, SKIP, 'the bot has no attack spell with Forms')
    rot = getattr(io, 'rotation_names', lambda: [])()
    words = su_words(io)
    rows = [r for r in rows if words.get(str(r[1]))]
    # live run 2026-12-10: a spell the bot cannot cast at its level (ready_in None: not among its own spells) said nothing in six variants
    ready_in = getattr(io, 'ready_in', None)
    if ready_in:
        rows = [r for r in rows if ready_in(name, words[str(r[1])]) is not None]
    rows.sort(key=lambda r: (0 if str(r[1]).lower() in rot else 1, int(r[0])))
    if not rows:
        return Result(key, name, cls, SKIP, 'no spell with Forms the bot can cast at its level has words to cast')
    if not await io.go('hunt'):
        return Result(key, name, cls, SKIP, not_at_hunt(io))
    pause = getattr(io, 'pause_rotation', None)
    await su_cmd(io, None, 'spellup clear')
    samples = []
    for r in rows[:FORM_SPELLS]:
        sid, sname = int(r[0]), str(r[1])
        w = words[sname]
        await su_cmd(io, None, 'spellup rank %d 20' % sid)
        variants = []
        for label, f1, f2 in FORM_VARIANTS:
            if not io.alive():
                break
            await su_cmd(io, None, 'spellup pick %d %d %d' % (sid, f1, f2))
            await su_cmd(io, None, 'spellup mob clear')   # phase 8c: fresh Rats of 5,000,000 health for every variant (the old ones died in the second variant)
            await su_cmd(io, None, 'spellup mob')
            await su_cmd(io, None, 'spellup fstat clear')
            done = 0
            # live run 2026-12-10: the rotation is paused for the whole variant, not only around the cast: between two casts the rotation cast the same spell
            # the moment it was ready (ran 11-12, said 1 of 6), and each of the six casts waited FORM_READY for a cooldown the rotation kept taking: two tries
            # of 420 s ran out
            if pause:
                pause(name, True)
            try:
                for _ in range(FORM_CASTS):
                    if not io.alive():
                        break
                    await su_when_ready(io, name, w)
                    await su_cmd(io, None, 'spellup mana')   # phase 8c: a cast the server refuses for mana leaves no trace (4 casts said, none run)
                    if await io.cast_words_of(name, w):
                        done += 1
                    await io.sleep(1.0)
                await io.sleep(5.0)   # the dots and the delayed hits of the last cast land
            finally:
                if pause:
                    pause(name, False)
            fs = await su_cmd(io, None, 'spellup fstat')
            lg = await su_cmd(io, None, 'spellup log')
            ran = sum(int(x[1]) for x in ((fs or {}).get('casts') or []) if int(x[0]) == sid)   # the casts the server ran (the bot only knows it said the words)
            row = next((x for x in (fs or {}).get('fstat') or [] if int(x[0]) == sid), None)
            if row is None:   # no Form acted (the first variant): the landed damage of the combat log is the base
                hit = next((x for x in (lg or {}).get('log') or [] if int(x[0]) == sid), None)
                row = [sid, done, 0, 0, 0, 'none', int(hit[8]) if hit else 0, float(hit[9]) if hit else 0.0]
            variants.append({'label': label, 'casts': done, 'ran': ran, 'row': row, 'all': (fs or {}).get('casts')})
        samples.append({'spell': sname, 'variants': variants})
    await su_cmd(io, None, 'spellup clear')
    status, text = spell_formgain_verdict(samples)
    return Result(key, name, cls, status, text, fb)


# ---- 6. the wire state the client reads (opcode 168; game_spellranks ranklogic.lua cleanState / cleanForms / awakelogic.lua)
def wire_state_problems(wire):
    """[text] for the opcode 168 messages {'state', 'forms', 'awakened'} against the fields the client logic reads: state {on, s: [[id > 0, rank 0-20, into >= 0, cost >= 0]]},
    forms {f: [[id, f1 0-2, f2 0-2]]}, awakened {on, seals: a number, slots: [ids], costs: [a number x slots], held, bonus}"""
    out = []
    st, fm, aw = (wire or {}).get('state'), (wire or {}).get('forms'), (wire or {}).get('awakened')
    if not isinstance(st, dict) or st.get('on') is not True or not isinstance(st.get('s'), list):
        out.append('state: on / s missing')
    else:
        for row in st['s'][:200]:
            if not (isinstance(row, list) and len(row) >= 4 and int(row[0]) > 0 and 0 <= int(row[1]) <= 20 and float(row[2]) >= 0 and float(row[3]) >= 0):
                out.append('state row %s is not [id, rank, into, cost]' % (row,))
                break
    if not isinstance(fm, dict) or not isinstance(fm.get('f'), list):
        out.append('forms: f missing')
    else:
        for row in fm['f'][:200]:
            if not (isinstance(row, list) and len(row) >= 3 and int(row[0]) > 0 and 0 <= int(row[1]) <= 2 and 0 <= int(row[2]) <= 2):
                out.append('forms row %s is not [id, f1, f2]' % (row,))
                break
    if not isinstance(aw, dict) or aw.get('on') is not True:
        out.append('awakened: on missing')
    else:
        seals, slots, costs = aw.get('seals'), aw.get('slots'), aw.get('costs')
        if isinstance(seals, bool) or not isinstance(seals, (int, float)) or seals < 0:
            out.append('awakened: seals is not a number')
        if not (isinstance(slots, list) and len(slots) == len(SEAL_COSTS)):
            out.append('awakened: slots is not a list of %d' % len(SEAL_COSTS))
        if not (isinstance(costs, list) and list(costs) == list(SEAL_COSTS)):
            out.append('awakened: costs %s are not the slot costs %s' % (costs, list(SEAL_COSTS)))
        if not isinstance(aw.get('bonus'), (int, float)) or abs(float(aw['bonus']) - AWAKE_BONUS_PCT) > 1e-6:
            out.append('awakened: bonus %s is not %s' % (aw.get('bonus'), AWAKE_BONUS_PCT))
    return out


async def check_closed_spell_wire(io, name, cls, level):
    """the three opcode 168 messages the window reads (state, forms, awakened) after a TEST ONLY rank, Forms and awakening: every field of the client logic is there and
    in range, and the awakened state names the spell in its slot; the answers are saved to $CHAOS_WIRE_DUMP when it is set (the live pass runs the client's Lua over them)"""
    key = 'closed_spell_wire'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    rows = [r for r in await su_forms_rows(io) if not r[2]]
    if not rows:
        return Result(key, name, cls, SKIP, 'the bot has no attack spell with Forms')
    fb = ['spellup rank (TEST ONLY rank grant)', 'spellup pick (TEST ONLY Forms)', 'spellup seals (TEST ONLY Seals)']
    await su_cmd(io, None, 'spellup clear')
    await su_cmd(io, None, 'spellup seals %d' % SEAL_COSTS[0])
    sid = int(rows[0][0])
    got = await su_awaken(io, None, sid)
    # phase 8d: the window shows more than one awakened spell: ranks with SP into the rank, a Form that waits for its pick, a heal spell, a Form picked on the wire
    every = await su_forms_rows(io)
    others = [r for r in every if int(r[0]) != sid and not r[2]][:2] + [r for r in every if r[2]][:1]
    for r, (rank, pct) in zip(others, ((14, 40), (5, 60), (12, 10))):
        await su_cmd(io, None, 'spellup rank %d %d %d' % (int(r[0]), rank, pct))
    pick_answer = None
    if others:
        await io.sleep(SPELLUP_GAP)
        pick_answer = await su_request(io, None, 'pick', {'spell': int(others[0][0]), 'tier': 1, 'pick': 2}, ('pick',))
        await io.sleep(SPELLUP_GAP)
    wire = {'state': await su_request(io, None, 'open', {}, ('state',))}   # one `open` answers with state, forms and awakened: the first is the reply, the others are read from the bot
    await io.sleep(0.8)
    last = getattr(io, 'last_message', None)
    wire['forms'] = last('spellRanks', 'forms') if last else None
    wire['awakened'] = last('spellRanks', 'awakened') if last else None
    wire['awaken'] = got if isinstance(got, dict) else None
    wire['pick'] = pick_answer if isinstance(pick_answer, dict) else None
    problems = wire_state_problems(wire)
    slots = (wire.get('awakened') or {}).get('slots') if isinstance(wire.get('awakened'), dict) else None
    if isinstance(got, dict) and got.get('ok') and isinstance(slots, list) and sid not in [int(x) for x in slots if x]:
        problems.append('the awakened state does not name spell %d in a slot after it awakened' % sid)
    dump = os.environ.get('CHAOS_WIRE_DUMP')
    if dump:
        try:
            with open(dump, 'w') as f:
                json.dump(wire, f)
        except OSError:
            pass
    await su_cmd(io, None, 'spellup clear')
    if problems:
        return Result(key, name, cls, FAIL, '; '.join(problems[:3]), fb)
    return Result(key, name, cls, PASS, 'state (%d spell row(s)), forms (%d row(s)) and awakened (seals, %d slots, costs, bonus) hold every field the client logic reads; spell %d in its slot' % (
        len((wire['state'] or {}).get('s') or []), len((wire['forms'] or {}).get('f') or []), len(SEAL_COSTS), sid), fb)



# ---- 7. LEECH, REFLECT and the share of a signature that lands (O686 phase 8d; docs/SPELL_UPGRADES.md 3.3)
CAST_TRIES, CAST_GAP = 12, 0.5   # su_cast: a refused cast is tried again for CAST_TRIES x CAST_GAP seconds
LEECH_PCT = 0.04            # awakened.csv: LEECH.pct of every row that has one (the leech heals this share of the cast's own damage)
LEECH_CASTS, LEECH_WAIT = 3, 5.0   # casts of each spell; seconds the echo (1.5 s) and the pulses of a cast run
REFLECT_CASTS, REFLECT_WAIT = 3, 2.5
USE_MODEL = 0.20            # spell_awakening_config.lua signature.use: the share of a signature's output that lands on a live target of a hunt pack
USE_SPELLS, USE_CASTS, USE_PACK, USE_WAIT = 3, 4, 6, 8.0   # awakened spells, casts of each at a fresh pack, monsters of a pack, seconds the echo and the pulses of a cast run
SIG_ROW = {'id': 0, 'casts': 1, 'own': 2, 'planned': 3, 'cap': 4, 'dmg': 5, 'heal': 6, 'shield': 7, 'hits': 8, 'ops': 9, 'pvpCasts': 10, 'pvpRuns': 11, 'pvpAmt': 12,
           'scale': 13, 'pulses': 14, 'land': 15, 'leechPlan': 16, 'leechAsk': 17, 'leechLand': 18, 'reflPlan': 19, 'reflAsk': 20, 'reflLand': 21, 'reflN': 22, 'dead': 23}


def sig_cols(row):
    """a `spellup sig` row of helper v44 as a dict by SIG_ROW (0 for a column an older helper does not send)"""
    out = {k: (row[i] if len(row) > i else 0) for k, i in SIG_ROW.items() if k != 'ops'}
    out['ops'] = row[9] if len(row) > 9 else ''
    return out


async def su_cast(io, name, words, tries=CAST_TRIES, gap=CAST_GAP):
    """the bot says the words of a spell: tried again (every `gap` s, up to `tries` times) while the bot refuses it, because its own rotation or heal rule cast a spell of the same group
    a moment ago (the group cooldown is the bot's own book-keeping) -> True when said"""
    for _ in range(tries):
        if not io.alive():
            return False
        if await io.cast_words_of(name, words):
            return True
        await io.sleep(gap)
    return False


def spell_leech_verdict(t):
    """(status, text). t: {'spells': [{'name', 'kinds', 'row': the `spellup sig` row of helper v44}]}. A LEECH signature heals the caster this share of the cast's own damage
    (awakened.csv LEECH.pct 0.04, never scaled by the cap): the leech ran each cast, the plan equals what was asked of the engine, the asked heal is LEECH_PCT of the damage of
    the casts (a floor a cast), part of it landed on a wounded caster, the signature's damage stays inside the 25% cap, nothing ran in PvP"""
    bad, lines, shares, landed = [], [], [], []
    spells = t.get('spells') or []
    if not spells:
        return SKIP, 'no spell with a LEECH signature was cast'
    ran = 0
    for s in spells:
        row = s.get('row') or []
        if len(row) < len(SIG_ROW) or not int(row[1]):
            lines.append('%s: not cast' % s['name'])
            continue
        c = sig_cols(row)
        casts, own = int(c['casts']), float(c['own'])
        _, ops = sig_row_seen(row, s['kinds'])
        n_leech = ops.get('leech', 0)
        if not n_leech:
            lines.append('%s: %d cast(s), the leech did not run (ran %s)' % (s['name'], casts, ','.join('%s=%d' % kv for kv in sorted(ops.items())) or 'nothing'))
            continue
        ran += 1
        ask, plan, land = float(c['leechAsk']), float(c['leechPlan']), float(c['leechLand'])
        share = ask / own if own > 0 else 0.0
        sig_dmg = float(c['dmg']) / own if own > 0 else 0.0
        if abs(ask - plan) > casts:
            bad.append('%s: the leech planned %d and asked %d of the engine' % (s['name'], plan, ask))
        if own > 0 and abs(ask - LEECH_PCT * own) > casts + 1:
            bad.append('%s: the leech asked %d of %d damage in %d cast(s) (%.2f%%), the row says %d%%' % (s['name'], ask, own, casts, share * 100, round(LEECH_PCT * 100)))
        if own > 0 and sig_dmg > SIG_CAP_SHARE + SIG_CAP_TOL:
            bad.append('%s: the signature dealt %.1f%% of the cast\'s own damage, the cap is %d%%' % (s['name'], sig_dmg * 100, int(SIG_CAP_SHARE * 100)))
        if int(c['pvpRuns']):
            bad.append('%s: the signature ran in PvP' % s['name'])
        if ask > 0 and land <= 0:
            bad.append('%s: the leech asked %d of the engine and the caster (hurt before the cast) got nothing' % (s['name'], ask))
        if land > ask + casts:
            bad.append('%s: the caster got %d from a leech of %d' % (s['name'], land, ask))
        shares.append(share)
        landed.append(land / ask if ask > 0 else 0.0)
        lines.append('%s %s: %d cast(s), %d leech run(s), own %d, leech planned %d asked %d landed %d (%.2f%% of the damage, %.0f%% landed), signature damage %.1f%%' % (
            s['name'], '+'.join(s['kinds']), casts, n_leech, own, plan, ask, land, share * 100, landed[-1] * 100, sig_dmg * 100))
    if bad:
        return FAIL, '; '.join(bad[:3]) + ' | ' + '; '.join(lines[:3])
    if not ran:
        return SKIP, 'the leech did not run in the casts: %s' % '; '.join(lines[:3])
    return PASS, 'LEECH by the row at %s of the cast\'s damage (mean %.2f%%), landed %.0f%% on a wounded caster, inside the %d%% cap, none in PvP: %s' % (
        'the planned share' if shares else '?', 100 * sum(shares) / len(shares), 100 * sum(landed) / len(landed), int(SIG_CAP_SHARE * 100), '; '.join(lines[:6]))


def spell_reflect_verdict(t):
    """(status, text). t: {'party': members of the party the helper sees, 'dist': tiles between the two bots, 'spells': [{'name', 'kinds', 'row'}]}. A REFLECT signature heals
    every party member within radius sqm of the healed one for pct of the heal: a cast with an ally near ran it, the amount asked is the row's share of the heal (a rounding a cast),
    all inside the 25% cap of the cast's own heal, part landed on the wounded ally, none in PvP"""
    bad, lines = [], []
    spells = t.get('spells') or []
    if not spells:
        return SKIP, 'no healing spell with a REFLECT signature was cast'
    if int(t.get('party') or 0) < 2:
        return SKIP, 'the party of the two bots was not formed (the helper sees %s member(s))' % t.get('party')
    ran = 0
    shares, landed = [], []
    for s in spells:
        row = s.get('row') or []
        if len(row) < len(SIG_ROW) or not int(row[1]):
            lines.append('%s: not cast' % s['name'])
            continue
        c = sig_cols(row)
        casts, own = int(c['casts']), float(c['own'])
        _, ops = sig_row_seen(row, s['kinds'])
        n = ops.get('reflect', 0)
        near = [d for d in (s.get('dists') or []) if d is not None]
        if not n:
            lines.append('%s: %d cast(s), the reflect did not run (ran %s), ally distances %s' % (s['name'], casts, ','.join('%s=%d' % kv for kv in sorted(ops.items())) or 'nothing', near))
            if near and max(near) <= REFLECT_RADIUS and own > 0:
                bad.append('%s: the ally stood within %d sqm in a party and the reflect did not run' % (s['name'], REFLECT_RADIUS))
            continue
        ran += 1
        ask, plan, land, healed = float(c['reflAsk']), float(c['reflPlan']), float(c['reflLand']), int(c['reflN'])
        share = ask / own if own > 0 else 0.0
        if abs(ask - plan) > healed:
            bad.append('%s: the reflect planned %d and asked %d of the engine' % (s['name'], plan, ask))
        if own > 0 and share > SIG_CAP_SHARE + SIG_CAP_TOL:
            bad.append('%s: the reflect asked %.1f%% of the cast\'s own heal, the cap is %d%%' % (s['name'], share * 100, int(SIG_CAP_SHARE * 100)))
        if int(c['pvpRuns']):
            bad.append('%s: the signature ran in PvP' % s['name'])
        if ask > 0 and land <= 0:
            bad.append('%s: the reflect asked %d for %d ally(ies) and the wounded ally got nothing' % (s['name'], ask, healed))
        if land > ask + healed:
            bad.append('%s: the ally got %d from a reflect of %d' % (s['name'], land, ask))
        shares.append(share)
        landed.append(land / ask if ask > 0 else 0.0)
        lines.append('%s %s: %d cast(s), %d reflect run(s) on %d ally heal(s), own heal %d, reflect planned %d asked %d landed %d (%.1f%% of the heal), min scale %s' % (
            s['name'], '+'.join(s['kinds']), casts, n, healed, own, plan, ask, land, share * 100, c['scale']))
    if bad:
        return FAIL, '; '.join(bad[:3]) + ' | ' + '; '.join(lines[:3])
    if not ran:
        return SKIP, 'the reflect did not run: %s' % '; '.join(lines[:3])
    return PASS, 'REFLECT heals the party member beside the healed one, %.1f%% of the cast\'s heal (cap %d%%), landed %.0f%%, none in PvP: %s' % (
        100 * sum(shares) / len(shares), int(SIG_CAP_SHARE * 100), 100 * sum(landed) / len(landed), '; '.join(lines[:6]))


REFLECT_RADIUS = 4      # awakened.csv REFLECT.radius


def spell_use_verdict(t):
    """(status, text). t: {'seconds', 'spells': [{'name', 'kinds'}], 'rows': the `spellup sig` rows of the bot, 'kills': monsters killed}. The share of a signature's output that
    lands on a live target of a hunt pack (spell_awakening_config.lua signature.use, 0.20 in the value model): over all rows, the damage the signature asked of the engine
    (of a living target), what the target lost (`land`), against the plan the engine made at the casts (capped). Never a failure of the config: the numbers are told,
    a failure is a signature past the 25% cap, one that ran in PvP, or damage asked of dead targets in more than half of the asks"""
    rows = [sig_cols(r) for r in (t.get('rows') or []) if len(r) >= len(SIG_ROW)]
    cast_rows = [c for c in rows if int(c['casts'])]
    if not cast_rows:
        return SKIP, 'no awakened spell was cast at a pack'
    casts = sum(int(c['casts']) for c in cast_rows)
    own = sum(float(c['own']) for c in cast_rows)
    plan = sum(min(float(c['planned']), float(c['cap'])) if float(c['cap']) else float(c['planned']) for c in cast_rows)
    raw = sum(float(c['planned']) for c in cast_rows)
    ask = sum(float(c['dmg']) for c in rows)
    land = sum(float(c['land']) for c in rows)
    dead = sum(float(c['dead']) for c in rows)
    bad = []
    if own > 0 and ask / own > SIG_CAP_SHARE + SIG_CAP_TOL:
        bad.append('the signatures asked %.1f%% of the casts\' own damage, the cap is %d%%' % (100 * ask / own, int(SIG_CAP_SHARE * 100)))
    if any(int(c['pvpRuns']) for c in rows):
        bad.append('a signature ran in PvP')
    if ask > 0 and dead > 0.5 * ask:
        bad.append('%.0f%% of the damage asked was for a target already dead' % (100 * dead / ask))
    use = land / plan if plan > 0 else 0.0
    reach = ask / plan if plan > 0 else 0.0
    text = ('%d cast(s) of %d awakened spell(s) at %d pack(s) of %s monster(s) (health %s): own damage %d, the engine planned %d (%.1f%% of it; %d before the cap), asked %d of a living target (%.0f%% of the plan), '
            'the targets lost %d = %.0f%% of the plan (model use %.0f%%), %d asked of a dead target; %s' % (
                casts, len(cast_rows), len(t.get('packs') or []), USE_PACK, t.get('hp', '?'), own, plan, 100 * plan / own if own else 0, raw, ask, 100 * reach, land, 100 * use, 100 * USE_MODEL, dead,
                '; '.join('%s %s' % (s['name'], '+'.join(s['kinds'])) for s in (t.get('spells') or [])[:3])))
    if bad:
        return FAIL, '; '.join(bad[:3]) + ' | ' + text
    return PASS, text


def sig_pick_kind(rows, want, heal=None, size=SIG_BATCH, prefer=()):
    """up to `size` spells of the `spellup forms` rows whose signature has the kind `want` (a string or a set), a heal spell when `heal` is True, an attack spell when False, the
    spells of `prefer` (names in lower case) first -> [(id, name, heal, kinds)]"""
    kinds_wanted = {want} if isinstance(want, str) else set(want)
    out = []
    for r in rows:
        kinds = sig_kinds_of(r[4]) if len(r) > 4 else []
        if not (kinds_wanted & set(kinds)):
            continue
        if heal is not None and bool(r[2]) != heal:
            continue
        out.append((int(r[0]), str(r[1]), bool(r[2]), kinds))
    out.sort(key=lambda c: (str(c[1]).lower() not in prefer, c[0]))
    return out[:size]


async def check_closed_spell_leech(io, name, cls, level):
    """a bot whose book has a spell with a LEECH signature awakens up to three of them and casts each at sturdy Rats while hurt: the leech ran, asked LEECH_PCT of the cast's damage
    of the engine, landed on the wounded caster, inside the cap of the cast's own damage"""
    key = 'closed_spell_leech'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    fb = ['spellup rank (TEST ONLY rank grants)', 'spellup pick (TEST ONLY Forms)', 'spellup seals (TEST ONLY Seals)', 'spellup mob (TEST ONLY Rats, the cast target)',
          'spellup hurt (TEST ONLY: health down so the leech has something to heal)', 'spellup mana (TEST ONLY mana top-up)']
    rows = await su_forms_rows(io)
    picks = sig_pick_kind(rows, 'LEECH', False)
    if not picks:
        return Result(key, name, cls, SKIP, 'the bot has no attack spell with a LEECH signature in its book')
    if not await io.go('hunt'):
        return Result(key, name, cls, SKIP, not_at_hunt(io))
    words = su_words(io)
    pause = getattr(io, 'pause_rotation', None)
    await su_cmd(io, None, 'spellup clear')
    await su_cmd(io, None, 'spellup seals %d' % SEAL_ALL)
    live = []
    for sid, sname, heal, kinds in picks:
        got = await su_awaken(io, None, sid)
        if isinstance(got, dict) and got.get('ok'):
            live.append((sid, sname, heal, kinds))
    await su_cmd(io, None, 'spellup sig clear')
    await su_cmd(io, None, 'spellup mob clear')
    said = []
    for sid, sname, heal, kinds in live:
        w = words.get(sname)
        if not w:
            said.append('%s: no words' % sname)
            continue
        for _ in range(LEECH_CASTS):
            if not io.alive():
                break
            await su_when_ready(io, name, w, 30.0)
            await su_cmd(io, None, 'spellup mob')
            await su_cmd(io, None, 'spellup mana')
            if pause:
                pause(name, True)
            try:
                await su_cmd(io, None, 'spellup hurt 40')
                said.append('%s: %s' % (sname, 'said' if await su_cast(io, name, w) else 'refused by the bot (cooldown, group or not learned)'))
            finally:
                if pause:
                    pause(name, False)
            await io.sleep(LEECH_WAIT)
    sg = await su_cmd(io, None, 'spellup sig')
    ran = await su_cmd(io, None, 'spellup log')   # the casts the server ran (the cast event), whatever the bot said
    await su_cmd(io, None, 'spellup mob clear')
    await su_cmd(io, None, 'spellup clear')
    if not io.alive():
        return Result(key, name, cls, SKIP, 'the bot died or left during the casts', fb)
    by_sid = {int(r[0]): r for r in (sg or {}).get('sig') or [] if len(r) >= 15}
    t = {'spells': [{'sid': sid, 'name': sname, 'kinds': kinds, 'row': by_sid.get(sid) or []} for sid, sname, heal, kinds in live]}
    status, text = spell_leech_verdict(t)
    if status != PASS:
        text += ' | casts: %s; the server ran %s; rows of the helper: %s' % ('; '.join(said[:8]) or 'none', (ran or {}).get('casts'), sorted(by_sid))
    return Result(key, name, cls, status, text, fb)


async def check_closed_spell_reflect(io, name, cls, level):
    """two bots in a party at the temple: the one with a healing spell that has a REFLECT signature awakens it and heals itself beside the other, both hurt: the reflect heals the
    other, the amount is the row's share of the heal, inside the cap"""
    key = 'closed_spell_reflect'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    rows = await su_forms_rows(io)
    picks = sig_pick_kind(rows, 'REFLECT', True)
    if not picks:
        return Result(key, name, cls, SKIP, 'the bot has no healing spell with a REFLECT signature in its book')
    other = await io.partner()
    if not other:
        return Result(key, name, cls, SKIP, 'no free bot in game')
    fb = ['spellup rank (TEST ONLY rank grants)', 'spellup pick (TEST ONLY Forms)', 'spellup seals (TEST ONLY Seals)', 'spellup hurt (TEST ONLY: health down so the heal has something to heal)',
          'spellup ally (TEST ONLY: the bot stands beside its partner)', 'spellup mana (TEST ONLY mana top-up)']
    words = su_words(io)
    pause = getattr(io, 'pause_rotation', None)
    if not await io.go('town') or not await io.go_of(other, 'town'):
        return Result(key, name, cls, SKIP, 'the helper did not bring both bots to the temple', fb)
    await io.sleep(SETTLE)
    if not await io.party('form', other):
        return Result(key, name, cls, SKIP, 'the invite could not be sent', fb)
    await io.sleep(SETTLE)
    p = await io.helper('party', 'party', ANSWER)
    size = int((p or {}).get('size') or 0) if isinstance(p, dict) else 0
    await su_cmd(io, None, 'spellup clear')
    await su_cmd(io, None, 'spellup seals %d' % SEAL_ALL)
    live = []
    for sid, sname, heal, kinds in picks:
        got = await su_awaken(io, None, sid)
        if isinstance(got, dict) and got.get('ok'):
            live.append({'sid': sid, 'name': sname, 'kinds': kinds, 'dists': []})
    await su_cmd(io, None, 'spellup sig clear')
    said = []
    for s in live:
        w = words.get(s['name'])
        if not w:
            said.append('%s: no words' % s['name'])
            continue
        for _ in range(REFLECT_CASTS):
            if not io.alive():
                break
            await su_when_ready(io, name, w, 30.0)
            near = await su_cmd(io, None, 'spellup ally %s' % other)
            s['dists'].append(int(near['dist']) if isinstance(near, dict) and near.get('dist') is not None else None)
            await su_cmd(io, None, 'spellup mana')
            if pause:
                pause(name, True)
            try:
                await su_cmd(io, None, 'spellup hurt 40')
                await su_cmd(io, other, 'spellup hurt 40')
                said.append('%s: %s' % (s['name'], 'said' if await su_cast(io, name, w) else 'refused by the bot (cooldown, group or not learned)'))
            finally:
                if pause:
                    pause(name, False)
            await io.sleep(REFLECT_WAIT)
    sg = await su_cmd(io, None, 'spellup sig')
    p = await io.helper('party', 'party', ANSWER)
    size = max(size, int((p or {}).get('size') or 0) if isinstance(p, dict) else 0)
    await io.party('leave', other)
    await su_cmd(io, None, 'spellup clear')
    if not io.alive():
        return Result(key, name, cls, SKIP, 'the bot died or left during the casts', fb)
    by_sid = {int(r[0]): r for r in (sg or {}).get('sig') or [] if len(r) >= 15}
    for s in live:
        s['row'] = by_sid.get(s['sid']) or []
    status, text = spell_reflect_verdict({'party': size, 'spells': live})
    if status != PASS:
        text += ' | casts: %s; party %s; rows of the helper: %s' % ('; '.join(said[:8]) or 'none', size, sorted(by_sid))
    return Result(key, name, cls, status, text, fb)


async def check_closed_spell_use(io, name, cls, level):
    """what share of a signature lands on a pack that dies (`signature.use` of spell_awakening_config.lua, 0.20): the bot awakens up to USE_SPELLS attack spells with a damage
    signature (the ones of its own rotation first) and casts each USE_CASTS times at a fresh pack of USE_PACK monsters of the hunt it stands at (`spellup pack`: the health the game
    gives them, they die to the cast and its signature, they do not stand like the Rats); the rows of `spellup sig` tell what the engine planned, asked of a living target and what the
    targets lost"""
    key = 'closed_spell_use'
    a = await io.helper('spellup state', 'spellup', ANSWER)
    ok, why = spellup_on(a)
    if not ok:
        return Result(key, name, cls, SKIP, why)
    fb = ['spellup rank (TEST ONLY rank grants)', 'spellup pick (TEST ONLY Forms)', 'spellup seals (TEST ONLY Seals)', 'spellup pack (TEST ONLY: the pack the cast hits)',
          'spellup mana (TEST ONLY mana top-up)']
    rows = await su_forms_rows(io)
    rot = [str(n).lower() for n in (getattr(io, 'rotation_names', lambda: [])() or [])]
    picks = sig_pick_kind(rows, {'PULSE', 'LINE', 'RINGS', 'ECHO'}, False, USE_SPELLS, rot)
    if not picks:
        return Result(key, name, cls, SKIP, 'the bot has no attack spell with a damage signature in its book')
    if not await io.go('hunt'):
        return Result(key, name, cls, SKIP, not_at_hunt(io))
    words = su_words(io)
    pause = getattr(io, 'pause_rotation', None)
    await su_cmd(io, None, 'spellup clear')
    await su_cmd(io, None, 'spellup seals %d' % SEAL_ALL)
    live = []
    for sid, sname, heal, kinds in picks:
        got = await su_awaken(io, None, sid)
        if isinstance(got, dict) and got.get('ok'):
            live.append({'sid': sid, 'name': sname, 'kinds': kinds})
    if not live:
        await su_cmd(io, None, 'spellup clear')
        return Result(key, name, cls, SKIP, 'no spell could be awakened', fb)
    await su_cmd(io, None, 'spellup sig clear')
    await su_cmd(io, None, 'spellup mob clear')
    packs, said, hp = [], [], None
    for s in live:
        w = words.get(s['name'])
        if not w:
            said.append('%s: no words' % s['name'])
            continue
        for _ in range(USE_CASTS):
            if not io.alive():
                break
            await su_when_ready(io, name, w, 30.0)
            await su_cmd(io, None, 'spellup mana')
            if pause:
                pause(name, True)
            try:
                pk = await su_cmd(io, None, 'spellup pack %d' % USE_PACK)
                if not (isinstance(pk, dict) and pk.get('pack')):
                    said.append('%s: no pack (%s)' % (s['name'], (pk or {}).get('err') if isinstance(pk, dict) else 'no answer'))
                    continue
                hp = pk.get('hp')
                packs.append(int(pk['pack']))
                said.append('%s: %s' % (s['name'], 'said' if await su_cast(io, name, w) else 'refused by the bot'))
                await io.sleep(USE_WAIT)
            finally:
                if pause:
                    pause(name, False)
            await su_cmd(io, None, 'spellup mob clear')
    sg = await su_cmd(io, None, 'spellup sig')
    await su_cmd(io, None, 'spellup mob clear')
    await su_cmd(io, None, 'spellup clear')
    if not io.alive():
        return Result(key, name, cls, SKIP, 'the bot died or left during the casts', fb)
    status, text = spell_use_verdict({'seconds': len(packs) * USE_WAIT, 'spells': live, 'rows': (sg or {}).get('sig') or [], 'packs': packs, 'hp': hp})
    if status != PASS:
        text += ' | casts: %s' % ('; '.join(said[:8]) or 'none')
    return Result(key, name, cls, status, text, fb)


# ------------------------------------------------------------------------------------------------ the Wandering Paths (O964)
# wandering_paths (closed mode): the Sendas Errantes played end to end as a person plays them, on foot to the Pathwarden and through its own
# window (opcode 100: offer, buy, enter, leave), the rest read through `!tester paths` (helper v60, v61, v63). The offer (level band, tier, modifiers,
# the listed prices against the config's minutes of the curve), each gold option bought once (raise, add a modifier, harder: the gold taken is
# the price the config gives), five rerolls (each x1.5 of the one before) and the sixth refused, the "not enough gold" refusal (the bot's gold
# parked by `paths hold`), the path entered (its length the config's 30 minutes, Waning aside; the active storage), the refusals while it runs,
# a hunt in the path's area by the bot's own rotation (the kills, the health multiplier on the path's monsters), the rewards (bonuses within
# the caps, the experience multiplier, the gold an hour within gold_faucets_balance_config.lua `limit` x the curve), the end at its time
# (`paths expire path`: the 30 minutes are not waited out) with the monsters' health given back, a second roll, the offer's lapse
# (`paths expire offer`: an expired offer is never sold, a new one is rolled) and a second path left by the window's Leave. While
# wandering_paths_config.lua enabled = false (the shipped state) every answer is "wandering paths off" and the check says SKIP with it; the
# live tester run switches it on in its server copy (tools/ci/live_switches.py `wanderingpaths`).
# Proof (live run 2026-12-11 passed on 0 kills: the bot died to one hit of a path elite and the path ended with it): a PASS needs
# PATHS_PROOF_KILLS kills on the path, one of its monsters read with the path's health multiplier and read again after the end; a path that
# ends during the hunt (a death, the area left) is a FAIL; SKIP only when no monster of the path came in sight. Helper v61: out of the area
# the guide leads back to the path's arrival, the hunt only targets monsters inside the area. O973 (third live run 2026-12-11): helper v64's
# `paths path` goes round a monster with no way to it (the next monsters, a leg toward it); a blocked walk is named in the verdict; after the
# path the bot walks back to the Pathwarden before the second roll (the window answers "Speak to the Pathwarden first." elsewhere: the design).
# O977 (fifth live run 2026-12-11): the bot fled at 9 % health by the `town` teleport, out of the area for leaveSeconds the path ended; while
# the path runs the flee is helper v66's `paths camp` (the path's arrival, inside its area), a temple flee is named in the verdict.
PATHS_OFF = 'wandering paths off'
PATHS_NPC = 'Pathwarden'
PATHS_OPTS = ('raise', 'addmod', 'harder')
PATHS_HUNT = 240.0       # seconds the bot hunts on the first path at most
PATHS_KILLS = 8          # kills that end the hunt sooner, once the gold can be judged and monsters of the path stand in sight
PATHS_PAIR = 2           # monsters of the path in sight the hunt stops with (one may die before it is read again); one is enough from PATHS_LATE on
PATHS_LATE = 180.0
PATHS_END_WAIT = 10.0    # seconds for the path to end after `paths expire path` (the tick is 1 s)
PATHS_GOLD_MIN_S = 120   # seconds of hunting under which the gold an hour is only reported, not judged (one coin pile is most of a minute)
PATHS_HUNT_MIN = 125.0   # O1134: seconds the hunt lasts at least, so the gold is judged (live run 2026-12-25: 8 kills in 15 to 42 s, no gold judged)
PATHS_LOOT = ('autoloot', 'autosell')   # the scripts that pay a hunt's coins and sold loot (the ledger of helper v91)
PATHS_LEFT_TOL = 5       # seconds the HUD's time left may lag the session's end
PATHS_PROOF_KILLS = 5    # kills on the path a PASS needs (live run 2026-12-11 passed on 0 kills: the bot had died at once)
PATHS_MON_WAIT = 20.0    # seconds the check looks for a monster of the path round the bot (its health multiplier read) before it gives up
PATHS_MON_LOOK = 2.0
PATHS_FLEE = 'paths camp'   # O977: the flee of a bot that holds a path (helper v66): to the path's arrival, inside its area


def paths_flee_to(io, name, command):
    """O977: the helper command the bot's flee says (testers.py CheckIO.flee_to; an io without it keeps its flee)"""
    f = getattr(io, 'flee_to', None)
    if callable(f):
        f([name], command)


def paths_flees(io, name):
    f = getattr(io, 'flees', None)
    return list(f(name) or []) if callable(f) else []


def paths_left_why(trace):
    """why a path ended in the hunt with the bot alive: a flee to the temple names itself (the fifth live run said only "left its area")"""
    town = [(hp, cmd) for _t, hp, cmd in trace.get('flees') or [] if cmd != PATHS_FLEE]
    if town:
        return 'the bot fled to the temple at %d %% health (%s): out of the area for leaveSeconds the path ends' % (town[0][0], town[0][1])
    return 'the bot left its area (%d look(s) out of it)' % trace.get('drifts', 0)


def paths_price(curve, minutes, step, grow=1.0, n=0):
    """wandering_paths_core.lua P.price again: the curve's gold an hour x the minutes (x grow^n for the n-th reroll), rounded to `step`, at least `step`"""
    step = int(step or 100)
    v = float(curve) * float(minutes) * (float(grow) ** int(n)) / 60.0
    return max(step, int(math.floor(v / step + 0.5)) * step)


def paths_want(st, key, n=0):
    """the price the config gives for an option at the offer's level (st: a `paths state` answer)"""
    c = (st or {}).get('cfg') or {}
    o = (c.get('opts') or {}).get(key) or {}
    if key == 'reroll':
        return paths_price(st.get('curve') or 0, o.get('minutes') or 0, c.get('round'), o.get('grow') or 1, n)
    return paths_price(st.get('curve') or 0, o.get('minutes') or 0, c.get('round'))


def paths_need(st, bits=0, rerolls=0):
    """the gold the options still to buy cost: the risk options not bought and the rerolls left (a sixth is refused)"""
    c = (st or {}).get('cfg') or {}
    total = sum(paths_want(st, k) for i, k in enumerate(PATHS_OPTS) if not int(bits) & (1 << i))
    top = int(((c.get('opts') or {}).get('reroll') or {}).get('max') or 5)
    return total + sum(paths_want(st, 'reroll', n) for n in range(int(rerolls), top))


def paths_opt(offer, key):
    return next((o for o in (offer or {}).get('o') or [] if isinstance(o, dict) and o.get('k') == key), None)


def paths_offer_problems(offer, st, level):
    """[fault] of an offer payload against the state: the hunt inside its own band, the tier of the level, 1 to maxMods modifiers, every listed
    price the config's, the gold shown the bot's; (faults, notes)"""
    faults, notes = [], []
    if not isinstance(offer, dict) or not isinstance(st, dict):
        return ['no offer or no state'], notes
    c = st.get('cfg') or {}
    lv, lo, hi = int(offer.get('lv') or 0), int(offer.get('lo') or 0), int(offer.get('hi') or 0)
    if not offer.get('h'):
        faults.append('the offer names no hunt')
    if lo and hi and not lo <= lv <= hi:
        faults.append('the hunt level %d is outside its own band %d-%d' % (lv, lo, hi))
    if lv < int(c.get('minHuntLevel') or 0):
        faults.append('the hunt level %d is under the paths\' floor %s' % (lv, c.get('minHuntLevel')))
    L = int((st.get('store') or {}).get('level') or level or 0)
    w = c.get('window') or [0.85, 1.15]
    wide = float(c.get('widenStep') or 0.05) * int(c.get('widenMax') or 4)
    shift = 0.05 if int((st.get('store') or {}).get('bits') or 0) & 1 else 0.0
    if L and not L * (float(w[0]) + shift - wide) - 1 <= lv <= L * (float(w[1]) + shift + wide) + 1:
        notes.append('hunt %d is the nearest one, outside the widened window of level %d' % (lv, L))
    tier = max(1, min(15, 1 + (L - 400) // 150)) if L else None
    if tier is not None and int(offer.get('t') or 0) != tier:
        faults.append('the offer\'s tier is %s, level %d gives %d' % (offer.get('t'), L, tier))
    mods = offer.get('m') or []
    if not 1 <= len(mods) <= int(c.get('maxMods') or 4):
        faults.append('the offer has %d modifiers (1 to %s)' % (len(mods), c.get('maxMods')))
    rerolls = int((st.get('store') or {}).get('rerolls') or 0)
    for key in PATHS_OPTS + ('reroll',):
        o = paths_opt(offer, key)
        if o is None:
            faults.append('the offer lists no %s option' % key)
            continue
        want = paths_want(st, key, rerolls)
        if int(o.get('p') or 0) != want:
            faults.append('%s is listed at %s gold, the config gives %d (%s min of %s an hour)' % (
                key, o.get('p'), want, ((c.get('opts') or {}).get(key) or {}).get('minutes'), st.get('curve')))
    if offer.get('g') is not None and int(offer['g']) != int(st.get('money') or 0):
        notes.append('the window shows %s gold, the bot holds %s' % (offer.get('g'), st.get('money')))
    return faults, notes


def paths_buy_problems(key, n, a, b, offer_a, offer_b, act):
    """[fault] of one bought option: a / b the states before and after, offer_a / offer_b the payloads, act the answer's action, n the reroll's count"""
    faults = []
    if act != 'offer' or not isinstance(b, dict):
        return ['buying %s answered %s, not the new offer' % (key, act or 'nothing')]
    want = paths_want(a, key, n)
    paid = int(a.get('money') or 0) - int(b.get('money') or 0)
    if paid != want:
        faults.append('%s took %d gold, the config price is %d' % (key, paid, want))
    sa, sb = a.get('store') or {}, b.get('store') or {}
    if key == 'reroll':
        if int(sb.get('rerolls') or 0) != int(sa.get('rerolls') or 0) + 1:
            faults.append('reroll %d: the count went %s -> %s' % (n + 1, sa.get('rerolls'), sb.get('rerolls')))
        if int(sb.get('bits') or 0) != int(sa.get('bits') or 0):
            faults.append('reroll %d dropped the bought options (bits %s -> %s)' % (n + 1, sa.get('bits'), sb.get('bits')))
        return faults
    bit = 1 << PATHS_OPTS.index(key)
    if not int(sb.get('bits') or 0) & bit:
        faults.append('%s bought and its bit is not set (bits %s)' % (key, sb.get('bits')))
    o = paths_opt(offer_b, key)
    if o is not None and (o.get('ok') or o.get('why') != 'bought'):
        faults.append('%s still on sale after it was bought (%s)' % (key, o.get('why')))
    ma, mb = (offer_a or {}).get('m') or [], (offer_b or {}).get('m') or []
    if key == 'addmod' and len(mb) != len(ma) + 1:
        faults.append('one more modifier bought: %d -> %d' % (len(ma), len(mb)))
    if key == 'addmod' and any(m.get('s') == 'b' for m in mb) and not any(m.get('s') == 'b' for m in ma):
        faults.append('the bought modifier is a boon (only harder gives one)')
    if key == 'harder':
        va = {m.get('k'): int(m.get('v') or 0) for m in ma if m.get('s') != 'b'}
        vb = {m.get('k'): int(m.get('v') or 0) for m in mb if m.get('s') != 'b'}
        lower = [k for k in va if k in vb and vb[k] < va[k]]
        if lower:
            faults.append('harder lowered %s' % ', '.join(sorted(lower)))
        if va and not any(vb.get(k, 0) > v for k, v in va.items() if k != 'waning'):
            faults.append('harder raised no modifier value (%s)' % va)
        if not any(m.get('s') == 'b' for m in mb):
            faults.append('harder brought no boon (boonChance 100)')
    return faults


def paths_timer_problems(st, offer, hud):
    """[fault] of a path just entered: its length the config's minutes (less with Waning), the active storage its end, the HUD's time left"""
    s = (st or {}).get('session')
    if not isinstance(s, dict):
        return ['entered and no path runs']
    faults = []
    c = st.get('cfg') or {}
    full = int(c.get('minutes') or 30) * 60
    length = int(s.get('endsAt') or 0) - int(s.get('startedAt') or 0)
    if length != int(s.get('want') or -1):
        faults.append('the path lasts %d s, P.seconds says %s' % (length, s.get('want')))
    waning = any(m.get('k') == 'waning' for m in (offer or {}).get('m') or [])
    if waning and not 0 < length < full:
        faults.append('Waning Veil and the path lasts %d s (under %d)' % (length, full))
    if not waning and length != full:
        faults.append('the path lasts %d s, the config says %d minutes' % (length, full // 60))
    if int((st.get('store') or {}).get('active') or 0) != int(s.get('endsAt') or 0):
        faults.append('the active storage holds %s, the path ends at %s' % ((st.get('store') or {}).get('active'), s.get('endsAt')))
    if isinstance(hud, dict) and hud.get('left') is not None:
        left = int(s.get('endsAt') or 0) - int(st.get('now') or 0)
        if abs(int(hud['left']) - left) > PATHS_LEFT_TOL:
            faults.append('the HUD says %s s left, the path has %d' % (hud.get('left'), left))
    return faults


def paths_health_problems(during, after, session):
    """[fault] of the path's monsters: during (the `paths mon` rows while it ran), after (once it ended); each monster of the path carries
    the path's health multiplier (x boss for an elite), relative; after the end the same monster is untagged with its health given back"""
    faults, sid = [], (session or {}).get('id')
    health, boss = float((session or {}).get('health') or 1), float((session or {}).get('boss') or 1)
    mine = [r for r in during or [] if isinstance(r, dict) and r.get('sid') == sid]
    for r in mine:
        want = health * (boss if r.get('elite') else 1)
        if r.get('hp') is not None and abs(float(r['hp']) - want) > 1e-6:
            faults.append('%s carries x%.3f, the path gives x%.3f' % (r.get('name'), float(r['hp']), want))
    later = {r.get('id'): r for r in after or [] if isinstance(r, dict)}
    for r in mine:
        a = later.get(r.get('id'))
        if a is None:
            continue
        if a.get('sid') is not None and a.get('sid') == sid:
            faults.append('%s is still the path\'s after it ended' % r.get('name'))
            continue
        hp = float(r.get('hp') or 1)
        # O1134: two paths can share a hunt. A monster this path gave back may be the other path's a second later, with that path's health
        again = float(a.get('hp') or 1) if a.get('sid') is not None else 1.0
        base = int(math.floor(float(r.get('max') or 0) / hp + 0.5))
        back = base if again == 1.0 else int(math.floor(base * again + 0.5))
        if abs(int(a.get('max') or 0) - back) > max(1, math.ceil(again)):
            faults.append('%s has %s maximum health after the path, %d before it (x%.3f undone)' % (r.get('name'), a.get('max'), back, hp))
    return faults, len(mine), sum(1 for r in mine if r.get('id') in later)


def paths_ledger(answer):
    """(rows, goblin) of a `paths ledger off` answer, (None, 0) from a helper before v91"""
    led = (answer or {}).get('ledger') if isinstance(answer, dict) else None
    if not isinstance(led, dict) or 'goblin' not in led:
        return None, 0
    rows = led.get('rows')
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else [], int(led.get('goblin') or 0)


def paths_ledger_text(rows, goblin, gained, kills, seconds):
    """where the gold of the hunt came from and went, the largest first; `carried` what no script moved (coins picked up)"""
    parts = ['%s %+d%s' % (r.get('s'), int(r.get('gain') or 0) - int(r.get('loss') or 0), ' in %d' % int(r.get('n') or 0)) for r in rows[:6]]
    rest = gained - sum(int(r.get('gain') or 0) - int(r.get('loss') or 0) for r in rows)
    if rest:
        parts.append('carried %+d' % rest)
    if goblin:
        parts.append('a treasure goblin held %d of it' % goblin)
    return 'gold %+d in %d s, %d kill(s): %s' % (gained, seconds, kills, ', '.join(parts) or 'none moved')


def paths_reward_problems(st_in, st_hunt, st_end, seconds, ledger=None):
    """[fault] of the rewards: the bonuses within the caps, the experience multiplier 1 + e%, the gold an hour of the path within limit x the
    curve (the coffer's coins taken out when one came); (faults, notes). ledger: (rows, goblin) of paths_ledger (O1134): the gold of the
    hunt is then what the loot paid (PATHS_LOOT, coins picked up), without the goblin's hoard, which comes once in a path of 30 minutes and
    which wandering_paths_model.py counts over them; a purchase or a one-off reward of another system neither hides nor makes a fault"""
    faults, notes = [], []
    s = (st_hunt or {}).get('session') or {}
    c = (st_hunt or {}).get('cfg') or {}
    caps, b = c.get('caps') or {}, s.get('bonus') or {}
    for k, name in (('q', 'quantity'), ('r', 'rarity'), ('e', 'experience')):
        if b.get(k) is not None and caps.get(k) is not None and float(b[k]) > float(caps[k]) + 1e-9:
            faults.append('the %s bonus is %s%%, over its cap %s%%' % (name, b[k], caps[k]))
    if s.get('expMult') is not None and abs(float(s['expMult']) - (1 + float(b.get('e') or 0) / 100.0)) > 1e-6:
        faults.append('a kill\'s experience x%s, the path\'s bonus is +%s%%' % (s.get('expMult'), b.get('e')))
    gained = int((st_end or {}).get('money') or 0) - int((st_in or {}).get('money') or 0)
    if s.get('coffer') and s.get('cofferAt') is None:
        gained -= int(s.get('cofferGold') or 0)
    rows, goblin = ledger or (None, 0)
    if rows is not None:
        gained -= sum(int(r.get('gain') or 0) - int(r.get('loss') or 0) for r in rows)   # what no script moved: coins picked up
        gained += sum(int(r.get('gain') or 0) for r in rows if r.get('s') in PATHS_LOOT) - goblin
    curve, limit = float((st_hunt or {}).get('curveNow') or 0), float(c.get('limit') or 1.5)
    if seconds <= 0 or curve <= 0:
        return faults, notes + ['no gold rate (no hunt time)']
    rate = gained * 3600.0 / seconds
    notes.append('%d gold in %d s (%.0f an hour, limit %.0f)' % (gained, seconds, rate, limit * curve))
    event = float((st_hunt or {}).get('lootEvent') or 1)
    if event > 1:
        # O1134: Loot Frenzy (Friday) gives every monster of the game one more loot roll, so any hunt pays above the curve that day
        notes.append('a loot event runs (x%g): the gold an hour is not judged' % event)
    elif seconds >= PATHS_GOLD_MIN_S and rate > limit * curve:
        faults.append('the path paid %.0f gold an hour, over %.1f x the curve (%.0f)' % (rate, limit, limit * curve))
    return faults, notes


async def paths_state(io):
    return await io.helper('paths state', 'paths', ANSWER)


async def paths_ask(io, action, data=None):
    """a request of the path window; -> (the answer's action, its data)"""
    r = await io.request('wanderingPaths', action, data or {}, ('offer', 'error', 'hud', 'end'), ANSWER)
    if not isinstance(r, dict):
        return None, None
    return r.get('action'), r.get('data') if isinstance(r.get('data'), dict) else {}


async def paths_sample(io, sid, rows=None, limit=PATHS_MON_WAIT):
    """the `paths mon` rows round the bot by monster id (rows: the ones already read), read until one carries the path `sid` or `limit`
    seconds passed; -> (rows by id, the last answer's list)"""
    rows = dict(rows or {})
    last, waited = [], 0.0
    while io.alive():
        mon = await io.helper('paths mon', 'paths', ANSWER)
        last = (mon or {}).get('mon') or [] if isinstance(mon, dict) else []
        for r in last:
            if isinstance(r, dict) and r.get('id') is not None and (r.get('sid') is not None or r.get('id') not in rows):
                rows[r.get('id')] = r
        if any(r.get('sid') == sid for r in rows.values()) or waited >= limit or not (isinstance(mon, dict) and mon.get('session')):
            break
        await io.sleep(PATHS_MON_LOOK)
        waited += PATHS_MON_LOOK
    return rows, last


def paths_proof(kills, tagged, seen, saw, seconds, area=None):
    """the proof a PASS needs: (status or None, the reason). At least PATHS_PROOF_KILLS kills on the path, one of its monsters read with the
    path's health multiplier and one read again after its end. area: the most monsters of the path's area one look counted (helper v63; None
    from an older helper). O971: no monster reached while the area held some is a FAIL (live run 2026-12-11: the bot stood 240 s in the hunt's
    camp and the check called the spawn empty); SKIP only when the area held none on the bot's floor, with what the helper counted"""
    if not kills and not tagged and not saw:
        if area is None:
            return SKIP, 'no monster of the path came in sight in %d s (helper before v63: the area round the camp was not searched)' % seconds
        if area.get('floor'):
            return FAIL, 'the bot reached no monster of the path in %d s: %d on its floor of the area' % (seconds, area['floor'])
        if area.get('area'):
            return SKIP, 'no monster of the path on the arrival floor in %d s (%d on other floors of its area)' % (seconds, area['area'])
        return SKIP, 'no monster in the path\'s area in %d s (the server checked its spawns at startup: all dead or away)' % seconds
    missing = []
    if kills < PATHS_PROOF_KILLS:
        missing.append('%d kill(s) on the path in %d s (%d needed)' % (kills, seconds, PATHS_PROOF_KILLS))
    if tagged < 1:
        missing.append('no monster of the path read with its health multiplier')
    elif seen < 1:
        missing.append('no monster of the path read again after its end (the reset unchecked)')
    if missing:
        return FAIL, 'no proof of the hunt: ' + '; '.join(missing)
    return None, ''


async def paths_wait_end(io, limit=PATHS_END_WAIT):
    """the state once no path runs, or the last one after `limit` seconds"""
    st, waited = None, 0.0
    while waited <= limit and io.alive():
        st = await paths_state(io)
        if isinstance(st, dict) and not st.get('session'):
            return st
        await io.sleep(1.0)
        waited += 1.0
    return st


async def check_wandering_paths(io, name, cls, level):
    """the Wandering Paths end to end (closed mode; SKIP "wandering paths off" while the switch is off)"""
    key = 'wandering_paths'
    st = await paths_state(io)
    if not isinstance(st, dict):
        return Result(key, name, cls, SKIP, 'no answer to !tester paths (old helper file)')
    if st.get('err') == PATHS_OFF or st.get('on') is False:
        return Result(key, name, cls, SKIP, PATHS_OFF)
    if st.get('err'):
        return Result(key, name, cls, SKIP, str(st['err'])[:80])
    if not st.get('closed'):
        return Result(key, name, cls, SKIP, 'closed test mode is off (the check pays and expires paths)')
    if int(st.get('level') or level or 0) < int(st.get('minLevel') or 0):
        return Result(key, name, cls, SKIP, 'level %s: the paths open at %s' % (st.get('level') or level, st.get('minLevel')))
    faults, notes, fb = [], [], []
    if st.get('session'):
        await paths_ask(io, 'leave')
        st = await paths_wait_end(io, 3.0)
    why, walked = await chore_walk(io, name, PATHS_NPC)
    if why:
        return Result(key, name, cls, SKIP, why)
    fb += walked
    # O1134: the campaign map's hunts of level 400+ open boss by boss, and the Pathwarden offers a sealed one to nobody: the bot has
    # what a character of its level that played on has (no campaign: the helper says so and nothing changes)
    camp = await io.helper('campaign reach', 'campaign', ANSWER)
    if isinstance(camp, dict) and camp.get('did') == 'reach':
        fb.append('campaign reach (TEST ONLY: the chapters under level %s done)' % (st.get('level') or level))
    io.raid_mode([name], True, keep_flee=True)
    try:
        return await paths_play(io, name, cls, level, faults, notes, fb)
    finally:
        paths_flee_to(io, name, None)   # O977: the temple flee again once the check is over
        io.raid_mode([name], False)
        await io.helper('paths release', 'paths', ANSWER)   # a parked purse never stays parked


async def paths_play(io, name, cls, level, faults, notes, fb):
    key = 'wandering_paths'
    act, offer = await paths_ask(io, 'offer')
    if act == 'error':
        return Result(key, name, cls, SKIP, 'the Pathwarden refused the offer: %s' % str((offer or {}).get('msg'))[:80], fb)
    if act != 'offer':
        return Result(key, name, cls, SKIP, 'no offer from the Pathwarden (%s)' % (act or 'no answer'), fb)
    st = await paths_state(io)
    if not isinstance(st, dict) or st.get('err'):
        return Result(key, name, cls, SKIP, 'no path state after the offer', fb)
    f, n = paths_offer_problems(offer, st, level)
    faults += f
    notes += n
    store = st.get('store') or {}
    span = int(store.get('offerUntil') or 0) - int(st.get('now') or 0)
    if not 0 < span <= int((st.get('cfg') or {}).get('offerMinutes') or 20) * 60:
        faults.append('the offer lapses in %d s (at most %s minutes)' % (span, (st.get('cfg') or {}).get('offerMinutes')))
    if int(store.get('bits') or 0) or int(store.get('rerolls') or 0):
        notes.append('the offer already had options (bits %s, rerolls %s)' % (store.get('bits'), store.get('rerolls')))
    need = paths_need(st, store.get('bits') or 0, store.get('rerolls') or 0)
    if int(st.get('money') or 0) < need + paths_want(st, 'raise'):
        g = await io.helper('gold to %d' % int((need + paths_want(st, 'raise')) * 1.3), 'gold', ANSWER)
        fb.append('gold to %d (TEST ONLY: the options cost %d)' % (int((need + paths_want(st, 'raise')) * 1.3), need))
        if not isinstance(g, dict) or g.get('refused'):
            notes.append('the gold top-up was refused: %s' % str((g or {}).get('refused'))[:40])
        st = await paths_state(io)
    # not enough gold: the purse parked, raise refused, nothing bought, the purse back
    held = await io.helper('paths hold', 'paths', ANSWER)
    fb.append('paths hold / release (TEST ONLY: the "not enough gold" refusal)')
    if isinstance(held, dict) and int(held.get('parked') or 0) > 0:
        act, data = await paths_ask(io, 'buy', {'k': 'raise'})
        poor = await paths_state(io)
        if act != 'error' or 'gold' not in str((data or {}).get('msg')):
            faults.append('with no gold raise answered %s (%s)' % (act, str((data or {}).get('msg'))[:50]))
        if isinstance(poor, dict) and int((poor.get('store') or {}).get('bits') or 0) != int((st.get('store') or {}).get('bits') or 0):
            faults.append('with no gold the bits went %s -> %s' % ((st.get('store') or {}).get('bits'), (poor.get('store') or {}).get('bits')))
        back = await io.helper('paths release', 'paths', ANSWER)
        if not isinstance(back, dict) or int(back.get('released') or 0) != int(held['parked']):
            faults.append('parked %s gold and %s came back' % (held.get('parked'), (back or {}).get('released')))
    else:
        notes.append('no gold to park: the refusal was not tried')
    st = await paths_state(io)
    bought = []
    for k in PATHS_OPTS:
        o = paths_opt(offer, k)
        if o is not None and not o.get('ok') and o.get('why') in ('bought', 'full'):
            notes.append('%s not on sale (%s)' % (k, o.get('why')))
            continue
        act, nxt = await paths_ask(io, 'buy', {'k': k})
        after = await paths_state(io)
        faults += paths_buy_problems(k, 0, st, after, offer, nxt, act)
        bought.append(k)
        if act == 'offer' and isinstance(after, dict):
            st, offer = after, nxt
    rerolls = int((st.get('store') or {}).get('rerolls') or 0)
    top = int((((st.get('cfg') or {}).get('opts') or {}).get('reroll') or {}).get('max') or 5)
    prices = []
    for i in range(rerolls, top):
        act, nxt = await paths_ask(io, 'buy', {'k': 'reroll'})
        after = await paths_state(io)
        faults += paths_buy_problems('reroll', i, st, after, offer, nxt, act)
        prices.append(paths_want(st, 'reroll', i))
        if act == 'offer' and isinstance(after, dict):
            st, offer = after, nxt
    for a, b in zip(prices, prices[1:]):
        if not 1.4 <= b / float(a) <= 1.6:
            faults.append('a reroll costs %d after %d (x1.5 each)' % (b, a))
    act, data = await paths_ask(io, 'buy', {'k': 'reroll'})
    after = await paths_state(io)
    if act != 'error':
        faults.append('a reroll past the %d of an offer answered %s' % (top, act))
    if isinstance(after, dict) and int(after.get('money') or 0) != int(st.get('money') or 0):
        faults.append('the refused reroll took %d gold' % (int(st.get('money') or 0) - int(after.get('money') or 0)))
    # the path
    walked = int((st.get('store') or {}).get('walked') or 0)
    await io.helper('paths ledger on', 'paths', ANSWER)   # O1134: every move of gold from here on named by its script
    act, hud = await paths_ask(io, 'enter')
    st_in = await paths_state(io)
    if act != 'hud' or not isinstance(st_in, dict) or not st_in.get('session'):
        faults.append('enter answered %s (%s) and no path runs' % (act, str((hud or {}).get('msg'))[:50]))
        return paths_result(key, name, cls, faults, notes, fb, bought, prices, None)
    faults += paths_timer_problems(st_in, offer, hud)
    if int((st_in.get('store') or {}).get('walked') or 0) != walked + 1:
        faults.append('paths walked %d -> %s' % (walked, (st_in.get('store') or {}).get('walked')))
    for action, data in (('buy', {'k': 'raise'}), ('enter', {})):
        act, ans = await paths_ask(io, action, data)
        if act != 'error' or 'already' not in str((ans or {}).get('msg')):
            faults.append('%s while a path runs answered %s (%s)' % (action, act, str((ans or {}).get('msg'))[:50]))
    act, _ = await paths_ask(io, 'offer')
    if act != 'hud':
        faults.append('the offer while a path runs answered %s, not the HUD' % act)
    # the hunt: the bot's own rotation in the path's area
    session = st_in['session']
    r = {'name': name, 'lead': True, 'walker': RaidWalker(), 'inside': False}
    trace = {'faults': [], 'steps': 0, 'fought': 0.0, 'waited': 0.0, 'stuck': None, 'died': False, 'secs': 0, 'level': level, 'fallbacks': fb,
             'kills': 0, 'mon': []}
    t0 = io_clock(io)

    def inside(s):
        # helper v61: out of the area with the path still running the guide leads back to its arrival (leaveSeconds before the server
        # ends the path for the bot); the loop walks back instead of giving the hunt up
        return bool(s.get('inside')) or bool(s.get('session') and (s.get('guide') or {}).get('area') == 'entry')

    def problems(s, tr):
        tr['kills'] = int(((s or {}).get('session') or {}).get('kills') or tr['kills'])
        ss = (s or {}).get('session') or {}
        if ss.get('areaMon') is not None:   # helper v63 (O971): the monsters of the path's area, every floor and the bot's
            a = tr.setdefault('area', {'area': 0, 'floor': 0})
            a['area'] = max(a['area'], int(ss.get('areaMon') or 0))
            a['floor'] = max(a['floor'], int(ss.get('floorMon') or 0))
        g = (s or {}).get('guide') or {}
        if g.get('area') == 'entry':
            tr['drifts'] = tr.get('drifts', 0) + 1
        elif g.get('mode') in ('fight', 'walk') and g.get('area') == 'pack':
            tr['saw'] = tr.get('saw', 0) + 1
        return []

    async def sample(s, tr):
        # O1134 (live run 2026-12-25): a Mystic killed eight in 15 s and none was left to read. Once the kills and the time are there the hunt
        # goes on until monsters of the path stand in sight, and it stops with them
        spent = io_clock(io) - t0
        if tr['kills'] >= PATHS_KILLS and spent >= PATHS_HUNT_MIN:
            mon = await io.helper('paths mon', 'paths', ANSWER)
            rows = (mon or {}).get('mon') or [] if isinstance(mon, dict) else []
            sight = sum(1 for m in rows if isinstance(m, dict) and m.get('sid') == session.get('id'))
            tr['enough'] = sight >= (1 if spent >= PATHS_LATE else PATHS_PAIR)

    c = {'system': 'paths', 'budget': PATHS_HUNT, 'done': lambda tr: bool(tr.get('enough')), 'sample': sample, 'problems': problems, 'inside': inside,
         'mark': lambda s: ((s or {}).get('session') or {}).get('kills'), 'made': lambda tr: tr['kills'] > 0}
    # O977 (fifth live run 2026-12-11): a flee at low health was the helper's `town` teleport; the server ended the path for the area left
    # 20 s later and the check said "the bot left its area". While the path runs the bot retreats to the path's camp instead (`paths camp`)
    fled0 = len(paths_flees(io, name))
    paths_flee_to(io, name, PATHS_FLEE)
    try:
        await solo_play(io, r, trace, c)
    finally:
        paths_flee_to(io, name, None)
    trace['flees'] = paths_flees(io, name)[fled0:]
    for _t, hp, cmd in trace['flees']:
        fb.append('%s at %d %% health (TEST ONLY: the retreat to the path\'s arrival)' % (cmd, hp) if cmd == PATHS_FLEE
                  else '%s at %d %% health (the flee to the temple)' % (cmd, hp))
    trace['died'] = not io.alive()
    seen_rows, _ = await paths_sample(io, session.get('id'))
    during = list(seen_rows.values())
    st_hunt = await paths_state(io)
    seconds = max(int(io_clock(io) - t0), int(trace.get('secs') or 0))
    if trace.get('drifts'):
        notes.append('walked back into the path\'s area %d time(s)' % trace['drifts'])
    camps = sum(1 for _t, _hp, cmd in trace.get('flees') or [] if cmd == PATHS_FLEE)
    if camps:
        notes.append('retreated to the path\'s camp %d time(s) at low health' % camps)
    if trace['died'] or not isinstance(st_hunt, dict) or not st_hunt.get('session'):
        why = 'the bot died on it' if trace['died'] else paths_left_why(trace)
        faults.append('the path ended during the hunt after %d kill(s) in %d s: %s; no proof of the hunt' % (trace['kills'], seconds, why))
        return paths_result(key, name, cls, faults, notes, fb, bought, prices, trace)
    session = st_hunt['session']
    pause = getattr(io, 'pause_rotation', None)   # O1134: a Ranger killed all eight monsters read before the look after the end
    if pause:
        pause(name, True)
    try:
        return await paths_end(io, name, cls, level, faults, notes, fb, bought, prices, trace, st_in, st_hunt, during, seconds, session, pause)
    finally:
        if pause:
            pause(name, False)


async def paths_end(io, name, cls, level, faults, notes, fb, bought, prices, trace, st_in, st_hunt, during, seconds, session, pause):
    """the end of the path, its proofs and the walk back; the attack spells pause until the monsters are read again"""
    key = 'wandering_paths'
    # the end at its time: the 30 minutes not waited out
    await io.helper('paths expire path', 'paths', ANSWER)
    fb.append('paths expire path (TEST ONLY: the 30 minutes not waited out)')
    st_end = await paths_wait_end(io)
    if not isinstance(st_end, dict) or st_end.get('session'):
        faults.append('the path did not end after its time')
    elif int((st_end.get('store') or {}).get('active') or 0) != 0:
        faults.append('the path ended and the active storage holds %s' % (st_end.get('store') or {}).get('active'))
    mon = await io.helper('paths mon', 'paths', ANSWER)
    if pause:
        pause(name, False)
    later = (mon or {}).get('mon') or [] if isinstance(mon, dict) else []
    ledger = paths_ledger(await io.helper('paths ledger off', 'paths', ANSWER))
    if ledger[0] is not None:
        gained = int((st_end or {}).get('money') or 0) - int(st_in.get('money') or 0)
        trace['gold'] = paths_ledger_text(ledger[0], ledger[1], gained, trace['kills'], seconds)
    hf, tagged, seen = paths_health_problems(during, later, session)
    faults += hf
    trace['tagged'], trace['seen'] = tagged, seen
    proof, why = paths_proof(trace['kills'], tagged, seen, trace.get('saw', 0), seconds, trace.get('area'))
    walk = paths_walk_note(trace)
    if proof is not None and walk:
        why += '; ' + walk
    if proof == SKIP and not faults:
        return Result(key, name, cls, SKIP, why + ' | ' + paths_head(bought, prices, trace), fb)
    if proof is not None:
        faults.append(why)
    elif trace.get('detours'):
        notes.append('%d detour(s) round a monster with no way to it' % trace['detours'])
    rf, rn = paths_reward_problems(st_in, st_hunt, st_end, seconds, ledger)
    faults += rf
    notes += rn
    # a second roll, the offer's lapse, a path left by the window. O973: the path ends where it was walked; the window answers only next to
    # the Pathwarden ("Speak to the Pathwarden first.", wandering_paths.lua refuse: the design), so the bot walks back to him first, as a
    # person does (live run 2026-12-11: the three asks from the hunt answered that error)
    why, walked = await chore_walk(io, name, PATHS_NPC)
    if why:
        faults.append('no way back to the Pathwarden after the path: %s' % why)
        return paths_result(key, name, cls, faults, notes, fb, bought, prices, trace)
    fb += walked
    old_seed = int((st_end or st_in).get('store', {}).get('seed') or 0)
    act, offer2 = await paths_ask(io, 'offer')
    st2 = await paths_state(io)
    s2 = (st2 or {}).get('store') or {}
    if act != 'offer':
        faults.append('a second roll answered %s%s' % (act, paths_said(offer2)))
    elif int(s2.get('seed') or 0) == old_seed or int(s2.get('bits') or 0) or int(s2.get('rerolls') or 0):
        faults.append('the offer after a path is not new (seed %s -> %s, bits %s, rerolls %s)' % (old_seed, s2.get('seed'), s2.get('bits'), s2.get('rerolls')))
    await io.helper('paths expire offer', 'paths', ANSWER)
    fb.append('paths expire offer (TEST ONLY: the 20 minutes not waited out)')
    # the purse right before the buy: coins of the hunt may still come in after the second roll (local run 2026-12-25, 716 gold)
    before = await paths_state(io)
    purse = before if isinstance(before, dict) and before.get('money') is not None else st2
    act, nxt = await paths_ask(io, 'buy', {'k': 'raise'})
    st3 = await paths_state(io)
    s3 = (st3 or {}).get('store') or {}
    if act != 'offer':
        faults.append('raise on a lapsed offer answered %s%s' % (act, paths_said(nxt)))
    elif int(s3.get('seed') or 0) == int(s2.get('seed') or 0) or int(s3.get('bits') or 0) != 1 or int(s3.get('rerolls') or 0):
        faults.append('a lapsed offer was sold (seed %s -> %s, bits %s, rerolls %s): a new one must be rolled first' % (
            s2.get('seed'), s3.get('seed'), s3.get('bits'), s3.get('rerolls')))
    elif isinstance(purse, dict) and int(purse.get('money') or 0) - int(st3.get('money') or 0) != paths_want(st3, 'raise'):
        faults.append('raise on the new offer took %d gold, the config price is %d' % (
            int(purse.get('money') or 0) - int(st3.get('money') or 0), paths_want(st3, 'raise')))
    act, hud = await paths_ask(io, 'enter')
    st4 = await paths_state(io)
    if act != 'hud' or not (st4 or {}).get('session'):
        faults.append('the second path did not open (%s%s)' % (act, paths_said(hud)))
    else:
        faults += paths_timer_problems(st4, nxt, hud)
        act, ans = await paths_ask(io, 'leave')
        st5 = await paths_wait_end(io, 3.0)
        if act != 'end' or (ans or {}).get('why') != 'left':
            faults.append('Leave answered %s %s' % (act, ans))
        if not isinstance(st5, dict) or st5.get('session') or int((st5.get('store') or {}).get('active') or 0):
            faults.append('the path still runs after Leave')
    return paths_result(key, name, cls, faults, notes, fb, bought, prices, trace)


def paths_said(data):
    """': <the error text>' of a window answer, or ''"""
    m = (data or {}).get('msg') if isinstance(data, dict) else None
    return (': %s' % str(m)[:60]) if m else ''


def paths_walk_note(trace):
    """O973: why the hunt reached no monster, from the walk: blocked (the walker's stuck tile) and what `paths path` answered; '' when the walk
    went"""
    if not trace or not trace.get('stuck'):
        return ''
    errs = trace.get('path_errs') or {}
    said = ', '.join('%s x%d' % (k, n) for k, n in sorted(errs.items(), key=lambda kv: -kv[1])[:3])
    return 'the walk was blocked at (%d, %d) for %d s%s' % (trace['stuck'][0], trace['stuck'][1], SOLO_STUCK,
                                                           (' (paths path: %s)' % said) if said else '')


def io_clock(io):
    """the check's own clock: the fake game's time in the tests, the monotonic clock live"""
    t = getattr(io, 't', None)
    return float(t) if isinstance(t, (int, float)) else time.monotonic()


def paths_head(bought, prices, trace):
    head = 'bought %s, %d reroll(s)%s' % ('/'.join(bought) or 'nothing', len(prices), (' at %s' % '/'.join(str(p) for p in prices)) if prices else '')
    if trace is not None:
        head += '; %d kill(s) in %d s, %s monster(s) of the path checked, %s after its end' % (
            trace.get('kills', 0), trace.get('secs', 0), trace.get('tagged', 0), trace.get('seen', 0))
        if trace.get('gold'):
            head += '; ' + trace['gold']
    return head


def paths_result(key, name, cls, faults, notes, fb, bought, prices, trace):
    head = paths_head(bought, prices, trace)
    if faults:
        return Result(key, name, cls, FAIL, '; '.join(faults[:6]) + ' | ' + head, fb)
    return Result(key, name, cls, PASS, head + ('; ' + '; '.join(notes[:4]) if notes else ''), fb)


# the checks of closed mode, run only with --closed: (key, function, applies to the class)
CLOSED_CHECKS = [
    ('closed_guards', check_closed_guards, lambda c: True),
    ('closed_arena', check_closed_arena, lambda c: True),
    ('closed_battleground', check_closed_battleground, lambda c: True),
    ('closed_pvp', check_closed_pvp, lambda c: True),
    ('closed_guild_war', check_closed_guild, lambda c: True),
    ('closed_market', check_closed_market, lambda c: True),
    ('closed_bazaar', check_closed_bazaar, lambda c: True),
    ('closed_groupqueue', check_closed_groupqueue, lambda c: True),   # O589
    ('closed_party_finder', check_closed_party_finder, lambda c: True),   # O589
    ('closed_dungeon', check_closed_dungeon, lambda c: True),   # O589
    ('dungeon_difficulty', check_dungeon_difficulty, lambda c: True),   # O651: difficulty 2 to 6, unlocked on the bot's own progress, the monsters scaled
    ('weekly_challenge', check_weekly_challenge, lambda c: True),   # O651: the Weekly Challenge: the fixed difficulty, no tester on its boards
    ('closed_siege', check_closed_siege, lambda c: True),   # O592
    ('closed_guildboss', check_closed_guildboss, lambda c: True),   # O592
    ('closed_arena_fight', check_closed_arena_fight, lambda c: True),   # O652: two testers fight in the arena, a foe hurt, no season row
    ('closed_pvp_fight', check_closed_pvp_fight, lambda c: True),   # O652: two testers fight in the Marches, only testers inside
    ('closed_battleground_match', check_closed_battleground_match, lambda c: True),   # O652: a match of testers only when 10 queue
    ('closed_pvp_optin', check_closed_pvp_optin, lambda c: True),   # O986: PvP by choice outside a PvP place, two testers, no hit
    ('closed_altar', check_closed_altar, lambda c: True),
    ('closed_rift_atlas', check_closed_rift_atlas, lambda c: True),
    ('closed_greater', check_closed_greater, lambda c: True),   # O668: the Greater Rift boards exist and hold no tester bot
    ('closed_realmwar', check_closed_realmwar, lambda c: True),   # O864 phase 7: one source's war points against realm_war_model.py; SKIP "realm war off"
    ('closed_spell_ranks', check_closed_spell_ranks, lambda c: True),   # O686 phase 8: SP and ranks of a hunt against the model's pace, the state message, H live
    ('closed_spell_forms', check_closed_spell_forms, lambda c: True),   # O686 phase 8: Form picks on a TEST ONLY rank, the price and the free window, a fight with them
    ('closed_spell_combos', check_closed_spell_combos, lambda c: True),   # O686 phase 8: the element reactions cast, the procs, the band, the repeat guard
    ('closed_spell_awaken', check_closed_spell_awaken, lambda c: True),   # O686 phase 8: an awakening on TEST ONLY Seals: refusals, slot cost, +10%
    ('closed_spell_pvp', check_closed_spell_pvp, lambda c: True),   # O686 phase 8b: two bots in the Marches, rank and awakening at the PvP half, no combo, no signature
    ('closed_spell_dormant', check_closed_spell_dormant, lambda c: True),   # O686 phase 8b: a class change (and back): the awakened spells the new class lacks go dormant
    ('closed_spell_signature', check_closed_spell_signature, lambda c: True),   # O686 phase 8b: the signature kinds cast live against the 25% cap
    ('closed_spell_seals', check_closed_spell_seals, lambda c: True),   # O686 phase 8b: the Seals of the waystone and Greater Rift credits by the config
    ('closed_spell_seal_pinnacle', check_closed_spell_seal_pinnacle, lambda c: True),   # O686 phase 8b: the Pinnacle Seals at the death of a real pinnacle boss
    ('closed_spell_formgain', check_closed_spell_formgain, lambda c: True),   # O686 phase 8b: the Forms' landed gain against the planner's
    ('closed_spell_wire', check_closed_spell_wire, lambda c: True),   # O686 phase 8b: the opcode 168 messages hold what the client reads
    ('closed_spell_leech', check_closed_spell_leech, lambda c: True),   # O686 phase 8d: a LEECH signature heals its share of the cast's damage
    ('closed_spell_reflect', check_closed_spell_reflect, lambda c: True),   # O686 phase 8d: a REFLECT signature heals the party member beside the healed one
    ('closed_spell_use', check_closed_spell_use, lambda c: True),   # O686 phase 8d: the share of a signature that lands in a real hunt (signature.use)
    ('wandering_paths', check_wandering_paths, lambda c: True),   # O964: the Sendas Errantes end to end; SKIP "wandering paths off" while off
    ('closed_raid', check_closed_raid, lambda c: True),   # the longest: last (O588)
]
CLOSED_KEYS = tuple(k for k, _, _ in CLOSED_CHECKS)


CHECKS = [
    ('beastmaster_wolf', check_summons, lambda c: c == 'Beastmaster'),
    ('necro_minions', check_summons, lambda c: c in ('Necromancer', 'Lich', 'Bone Lord')),
    ('pets', check_pets, lambda c: True),
    ('party', check_party, lambda c: True),
    ('rift', check_rift, lambda c: True),
    ('rift_layout', check_rift_layout, lambda c: True),
    ('waystone_run', check_waystone_run, lambda c: True),
    ('content_rewards', check_content_rewards, lambda c: True),
    ('party_xp', check_party_xp, lambda c: True),
    ('unique_passive', check_unique_passive, lambda c: True),
    ('dual_fists', check_dual_fists, lambda c: True),
    ('dual_blades', check_dual_blades, lambda c: True),
    ('waystone', check_waystone, lambda c: True),
    ('reward_chest', check_reward_chest, lambda c: True),
    ('cursed_chest', check_cursed_chest, lambda c: True),
    ('auto_setup', check_auto_setup, lambda c: True),
    ('spell_quest', check_spell_quest, lambda c: True),
    ('craft_orbs', check_craft_orbs, lambda c: True),
    ('craft_whetstone', check_craft_whetstone, lambda c: True),
    ('craft_sockets', check_craft_sockets, lambda c: True),
    ('craft_gems', check_craft_gems, lambda c: True),
    ('craft_supports', check_craft_supports, lambda c: True),
    ('craft_charms', check_craft_charms, lambda c: True),
    ('craft_cards', check_craft_cards, lambda c: True),
    ('tower_walk', check_tower_walk, lambda c: True),   # O595: the Infinity Tower on foot, two floors
    ('descent_walk', check_descent_walk, lambda c: True),   # O595: the Ember Descent on foot, two rooms
    ('trial_walk', check_trial_walk, lambda c: True),   # O595: the vocation's trial on foot (the families with no puzzle stage)
    ('hideout', check_hideout, lambda c: True),   # O595: the own hideout: enter, place a decoration, remove it, leave
    ('ascended_walk', check_ascended_walk, lambda c: True),   # O599: the Ascended arena on foot, a sigil from the helper, the boss hurt
    ('omen_walk', check_omen_walk, lambda c: True),   # O599: the omen arena on foot, an Omen Key from the helper, the guardian hurt
    ('pinnacle_party', check_pinnacle_party, lambda c: True),   # O681: five bots of different classes, the level's set gear (TEST ONLY), one party, the boss fought to its end
    ('pinnacle_walk', check_pinnacle_walk, lambda c: True),   # O678: a pinnacle boss opened at the Keeper (TEST ONLY set of fragments), fought to its end by the engine's path
    ('bounty_walk', check_bounty_walk, lambda c: True),   # O599: the smallest hunt contract with a known hunt: accept, walk, kill, the counter moves
    ('mainquest_walk', check_mainquest_walk, lambda c: True),   # O599: the first steps of the main quest: talk, walk, kill; O650: the later steps (bring, Go, daily, cast, hunt)
    ('bounty_elite_walk', check_bounty_elite_walk, lambda c: True),   # O650: an elite contract: a tier monster of the type falls, the counter moves
    ('bounty_boss_walk', check_bounty_boss_walk, lambda c: True),   # O650: a boss contract: to the boss's lair, the fight when no player is near
    ('daily_claim', check_daily_claim, lambda c: True),   # O650: the daily window: the claim, the reward in the bag, the streak
    ('chronicle_walk', check_chronicle_walk, lambda c: True),   # O650: the Chronicle: the window opened, no tester in the books
    ('nemesis_walk', check_nemesis_walk, lambda c: True),   # O650: a Nemesis born from a monster in sight (TEST ONLY), the fight
    ('pocket_walk', check_pocket_walk, lambda c: True),   # O651: a pocket boss through the Boss Spawns window: the boss falls, the charge is spent, the boss point comes
    ('wsmap_walk', check_wsmap_walk, lambda c: True),   # O651: a waystone map on a free arrival tile: monsters of the run's tier fall, a player sends the tester out
    ('wsendgame', check_wsendgame, lambda c: True),   # O666: closed mode: the waystone endgame's band bosses, corruption pool, Void Orb and hook are loaded
    ('goblin_walk', check_goblin_walk, lambda c: True),   # O650: a treasure goblin of the bot's own (TEST ONLY), chased and hit
    ('vael_walk', check_vael_walk, lambda c: True),   # O650: Vael Ashmourn through the TEST ONLY door, from level 500
    ('invasion_walk', check_invasion_walk, lambda c: True),   # O650: while an invasion runs: the hits of a tester are cancelled, no share
    ('craft_found', check_craft_found, lambda c: True),   # O653: the orbs, gems and runes the bot dropped, spent on backpack pieces (no helper grant)
    ('gear_chase', check_gear_chase, lambda c: True),   # O653: wears the piece whose score knows sets, uniques and jewelry
    ('chore_faction', check_chore_faction, lambda c: True),   # O653: the reputation window: ranks, contracts, tokens turned in
    ('chore_pass', check_chore_pass, lambda c: True),   # O653: the season pass: claim what the tier holds (a tester is on no season board)
    ('loot_explosion', check_loot_explosion, lambda c: True),
    ('loot_stranger', check_loot_stranger, lambda c: True),   # O671: the loot of a kill dragged by a stranger (refused), the owner and a party member (taken): two bots   # O669: a loot bag of the bot's own explodes onto the ground, owned; Loot all picks it up
    ('loot_explosion_pouch', check_loot_explosion_pouch, lambda c: True),   # O749: with the Loot Bag carried and the Rarity Autoloot on, the Legendary still flies, the basics go to the pouch / backpack
    ('loot_burst', check_loot_burst, lambda c: True),   # O678: the loot burst on the wire: explode message vs landings, stock effects for a stranger and with burst off, st rows
    ('chore_chests', check_chore_chests, lambda c: True),   # O653: the Weekly Chest gives a tester nothing; the Ember Cache answers
    ('chore_candlemarks', check_chore_candlemarks, lambda c: True),   # O653: Osric's shop: the cheapest offer the bot can pay
    ('chore_gamble', check_chore_gamble, lambda c: True),   # O653: the Gambler: the cheapest sealed piece, the item in the bag
    ('chore_trade', check_chore_trade, lambda c: True),   # O653: the Material Broker: sell what was gathered
    ('stash_move', check_stash_move, lambda c: True),   # O657: a plain piece dragged onto the stash in the temple and taken out again (Stash / Redeem by the item's place)
    ('dummy_train', check_dummy_train, lambda c: True),   # O657: the exercise weapon (TEST ONLY grant) on the nearest dummy in a protection zone: charges fall, skill tries rise
    ('mount_ride', check_mount_ride, lambda c: True),   # O657: a TEST ONLY mount on and off with the mount button's packet outside a protection zone, the speed
    ('flay_walk', check_flay_walk, lambda c: True),   # O657: the knife on a fresh corpse of the bot's own kills: the Flaying experience rises
    ('angle_walk', check_angle_walk, lambda c: True),   # O657: the rod cast at the nearest fishable water: Fishing tries and Angling experience rise
    ('kill_task_kills', check_kill_task_kills, lambda c: True),   # O657: an accepted kill task hunted on foot: the task counter and the bestiary entry rise
    ('chore_salvage', check_chore_salvage, lambda c: True),   # O653: a rolled piece the bot will not wear, broken down at the bench
    ('boss_copy_walk', check_boss_copy_walk, lambda c: True),   # O652: a copy of a key boss of its own: walk, fight, step off the marks, loot
    ('spell_support', check_spell_support, lambda c: True),   # O655: the support and healing spells of the class cast by their words; the spells only a quest teaches are refused
    ('new_spells', check_new_spells, lambda c: True),   # O982: the new spells of the class (ids 256-444) cast by their words; lot 9 fills the live proofs
    ('tales_read', check_tales_read, lambda c: True),   # O655: Archivist Maelis: the list of tales, Read on one, the windows closed
    ('pinnacle_read', check_pinnacle_read, lambda c: True),   # O667: the Keeper of the Pinnacle: the window of the four Ascended bosses, Open refused without a set, Close
    ('kill_task', check_kill_task, lambda c: True),   # O655: the kill task board: accept an offer, it is active, abandon it
    ('gather_walk', check_gather_walk, lambda c: True),   # O655: a pick or a sickle from the Material Broker, the nearest ready node on foot, the material in the bag
    ('pouch_rules', check_pouch_rules, lambda c: True),   # O655: the Loot Pouch rules window: one rule turned and back
    ('autosell_rules', check_autosell_rules, lambda c: True),   # O655: the Auto Seller window: locked without the store unlock, else the corpse switch turned and back
    ('stash_window', check_stash_window, lambda c: True),   # O655: the stash window: tabs, items, the item search
    ('gamble_reroll', check_gamble_reroll, lambda c: True),   # O655: the Gambler's fresh crates for gold: the count, the money and the stock move
    ('greater_rift', check_greater_rift, lambda c: True),   # O671: a Greater Rift Key opened, sealed (TEST ONLY strike) and failed: the key climbs, then drops one
    ('rift_walk', check_rift_walk, lambda c: True),   # O592: the rift on foot, the longest of the open checks: last
    ('ascension_walk', check_ascension_walk, lambda c: True),   # O655: the Oracle's quest on foot: the Calling, the Proof (TEST ONLY credit), the Trial, the Choice and the class lock; changes the class: after every other check
]
KEYS = tuple(k for k, _, _ in CHECKS)


# ------------------------------------------------------------------------------------------------ gear up, level gates, retreat (O658)
# The O656 live run: a bot made at level 100 to 2000 with the kit weapon and nothing else died within seconds of every hard check, so the
# fights, the Trial, the pocket bosses and the rifts SKIPped ("died before a kill") and the level gates fell away with the deaths. A person
# gears up before a hard fight: wears the best piece he owns, buys potions at the Apothecary and a missing basic piece at the Gambler, and
# leaves a fight that goes badly. The bot does the same, before the checks of FIGHT_KEYS:
#   gear_up      wear the best pieces of the backpack (`!tester found`, the chase score); buy health and mana potions at Veyra the Apothecary
#                (on foot, the trade window, the Buy packet) when the backpack holds fewer than POTION_BUY_BELOW; buy a piece for each empty basic
#                slot (helmet, armor, legs, boots) at the Gambler (on foot, its window); wear them. One `gear_up` result per login in the report.
#   gold         the purchases pay from the bank. A bot that cannot pay is topped up by the helper (`!tester gold to N`, TEST ONLY, never a player):
#                every grant is a named fallback of the result and has its own line in the report.
#   level gates  LEVEL_GATES: a check whose content opens above the bot's level says SKIP "level" before it walks or gears up.
#   retreat      retreat_check in the play loops: under RETREAT_AT percent health the bot drinks or casts a heal (CheckIO.heal_now), steps back
#                the way it came and waits until it is over RETREAT_BACK percent (at most RETREAT_WAIT seconds), RETREAT_MAX times a loop.
#                A death still ends the check as a SKIP that says the bot died (and what the gear-up did).
FIGHT_KEYS = frozenset([
    'closed_dungeon', 'dungeon_difficulty', 'weekly_challenge', 'closed_siege', 'closed_guildboss', 'closed_raid',
    'closed_arena_fight', 'closed_pvp_fight', 'closed_battleground_match',
    'closed_altar', 'closed_rift_atlas', 'rift_walk', 'tower_walk', 'descent_walk', 'trial_walk', 'ascended_walk', 'omen_walk', 'pinnacle_walk', 'bounty_walk', 'bounty_elite_walk',
    'bounty_boss_walk', 'mainquest_walk', 'nemesis_walk', 'pocket_walk', 'wsmap_walk', 'goblin_walk', 'vael_walk', 'boss_copy_walk',
    'kill_task_kills', 'ascension_walk', 'new_spells', 'closed_spell_ranks', 'closed_spell_forms', 'closed_spell_combos', 'closed_spell_awaken', 'closed_spell_pvp',
    'closed_spell_dormant', 'closed_spell_signature', 'closed_spell_seals', 'closed_spell_seal_pinnacle', 'closed_spell_formgain', 'closed_spell_wire',
    'closed_spell_leech', 'closed_spell_reflect', 'closed_spell_use', 'wandering_paths',
])
# the level each content opens at (a floor: the helper's own `minLevel` answers still apply after it). Read from the configs by
# tester_checks_test.py (`test_level_gates_hold_the_configs`): a number that drifts fails the test, not a live run.
LEVEL_GATES = {
    'closed_dungeon': 150,       # the first base dungeon (bossspawns_config.lua dungeons[1].level)
    'dungeon_difficulty': 150,
    'weekly_challenge': 800,     # weekly_challenge_config.lua minLevel
    'closed_siege': 100,         # siege_config.lua minLevel
    'closed_guildboss': 150,     # guildboss_config.lua minLevel
    'closed_raid': 800,          # raid_config.lua minLevel
    'closed_altar': 20,
    'closed_rift_atlas': 100,
    'rift_walk': 100,            # rift_config.lua tiers[1].minLevel
    'tower_walk': 100,           # weeklychest_config.lua activities: the Infinity Tower run minLevel
    'descent_walk': 100,         # descent_config.lua minLevel
    'trial_walk': 100,           # trials_config.lua normal minLevel
    'nemesis_walk': 50,          # nemesis_config.lua minLevel
    'pocket_walk': 150,          # pocketboss_config.lua raid minLevel (the lowest boss a pocket opens)
    'wsmap_walk': 1000,          # waystone_tiers_config.lua tester.minLevel
    'vael_walk': 500,            # the Oath Chamber (trials_config.lua mq minLevel)
    'pinnacle_walk': 1800,       # pinnacle_config.lua bosses[1].minLevel (Ascended Malgrath)
    'closed_spell_seal_pinnacle': 1800,   # the same boss
    'ascension_walk': 100,       # Chaos.classes.ascension.minLevel
    'wandering_paths': 400,      # wandering_paths_config.lua minLevel
}
GEAR_SLOTS = {1: 'Helmet', 4: 'Armor', 7: 'Legs', 8: 'Boots'}   # CONST_SLOT_* of the basic pieces -> the Gambler's slot name
GEAR_WEAR_MAX = 8            # pieces worn in one gear-up
POTION_WANT = 100            # the stock the helper keeps (SUPPLIES of tester_helper.lua)
POTION_BUY_BELOW = 90        # the bot walks to the Apothecary when it holds fewer health potions than this
POTION_PRICE_CAP = 100       # gold: the health potion of the stock costs 45; a bot never pays more for one
GAMBLE_MIN = 40              # gamble_config.lua minLevel
GEAR_GRANT_CAP = 8000000     # gold the helper may add to the bank in one gear-up (O660: 3M paid two basic pieces at level 1000; four cost 6M)
GEAR_PIECE_CAP = 4000000     # gold for one piece at the Gambler: a dearer piece is left (the bot keeps what it wears; O660: 1.5M left every armor of a level 900+ bot out)
GEAR_RESERVE = 5000          # gold kept in the bank after the purchases
RETREAT_AT = 30              # percent health: under it the bot heals and steps back
RETREAT_BACK = 50            # percent health the bot waits for before it goes on
RETREAT_WAIT = 12.0          # seconds a retreat waits for the health at most
RETREAT_MAX = 6              # retreats of one play loop
RETREAT_TRAIL = 12           # positions of the loop kept to step back along


def level_gate(key, level):
    """the SKIP text when the check's content opens above `level`, else None (nothing is walked, nothing is bought)"""
    need = LEVEL_GATES.get(key)
    if need is not None and int(level or 0) < need:
        return 'level %d: %s opens at level %d (not walked: a person does not walk to a door he cannot open)' % (int(level or 0), key, need)
    return None


def slot_gaps(found):
    """the basic slots {slot: Gambler name} with no worn piece in the `!tester found` answer"""
    worn = {int(w.get('s')) for w in (found or {}).get('worn') or [] if isinstance(w, dict) and w.get('s') is not None}
    return {slot: name for slot, name in GEAR_SLOTS.items() if slot not in worn}


def gear_pieces_for(rows, names, cap=GEAR_PIECE_CAP):
    """from the Gambler's stock the piece to buy for each name of `names` (a set of slot names): the cheapest unsold one under `cap` gold;
    -> [row] by price"""
    out = []
    for name in sorted(names):
        cands = [e for e in rows or [] if isinstance(e, dict) and not e.get('sold') and e.get('sn') == name and 0 < int(e.get('p') or 0) <= cap]
        cands.sort(key=lambda e: (int(e['p']), int(e.get('i') or 0)))
        if cands:
            out.append(cands[0])
    out.sort(key=lambda e: (int(e['p']), int(e.get('i') or 0)))
    return out


def potion_plan(report):
    """(health to buy, mana to buy) from the `!tester bag` answer's `potions`; (0, 0) when the answer has none"""
    p = (report or {}).get('potions') if isinstance(report, dict) else None
    if not isinstance(p, dict):
        return 0, 0
    h, m = int(p.get('health') or 0), int(p.get('mana') or 0)
    return (POTION_WANT - h if h < POTION_BUY_BELOW else 0), (POTION_WANT - m if m < POTION_BUY_BELOW else 0)


def potion_rows(shop):
    """the rows of Veyra's window that are the stock health and mana potion (by name): (health row, mana row)"""
    hp = mp = None
    for i in shop or []:
        n = str(i.get('name') or '').lower()
        if int(i.get('buy') or 0) <= 0:
            continue
        if n == 'health potion':
            hp = i
        elif n == 'mana potion':
            mp = i
    return hp, mp


async def gold_bank(io):
    """the bank balance of `!tester gold`, or None"""
    a = await io.helper('gold', 'gold', HELPER_WAIT)
    return int(a['bank']) if isinstance(a, dict) and not a.get('err') and a.get('bank') is not None else None


async def gold_enough(io, g, need, why):
    """True when the bank holds `need` gold: a bot that is short is topped up by the helper (`!tester gold to N`, TEST ONLY: the named
    fallback of the gear-up, counted in the result and in the report); False when it cannot be had"""
    bank = await gold_bank(io)
    if bank is None:
        g['notes'].append('no answer to !tester gold (old helper file)')
        return False
    if bank >= need:
        return True
    if g['granted'] + (need - bank) > GEAR_GRANT_CAP:
        g['notes'].append('%s: %d gold needed, the bank holds %d and the grant limit of a gear-up is used up' % (why, need, bank))
        return False
    a = await io.helper('gold to %d' % need, 'gold', HELPER_WAIT)
    given = int((a or {}).get('granted') or 0) if isinstance(a, dict) else 0
    if given > 0:
        g['granted'] += given
        g['fallbacks'].append('grant %d gold (%s; the bank held %d)' % (given, why, bank))
    if given <= 0 and not (isinstance(a, dict) and int(a.get('bank') or 0) >= need):
        g['notes'].append('%s: no gold (%s)' % (why, str((a or {}).get('refused') or (a or {}).get('err') or 'no answer')[:60]))
        return False
    return True


async def gear_wear(io, g, refused, initial=None):
    """wears the best piece of the backpack, again and again until none beats what is worn (a person drags it onto the paper doll; the server's
    class and level rules decide: a piece it keeps in the bag is not worn twice). -> the last `!tester found` answer, None when it gave none"""
    for _ in range(GEAR_WEAR_MAX):
        if not io.alive():
            return None
        a, why = initial if initial is not None else await found_look(io)
        initial = None
        if a is None:
            g['notes'].append(why)
            return None
        p = chase_pick(a)
        if p is None or (p.get('id'), p.get('i')) in refused:
            return a
        # O1050: drag from the container the backpack is open under (bag_container, as wear_weapon of O983). Live run 49992616245:
        # two Gambler pieces dragged from container 0 answered "Sorry, not possible." and stayed in the bag
        cid = bag_container(a)
        if cid is not None and cid < 0 and a.get('bagClientId'):
            await io.open_bag(a['bagClientId'])
            await io.sleep(1.0)
            again, _ = await found_look(io)
            if isinstance(again, dict):
                a = again
                p = next((q for q in a.get('pieces') or [] if q.get('id') == p.get('id')), p)
                cid = bag_container(a)
        if cid is not None and cid > 0:
            await io.wear(p['i'], p['cid'], p['s'], container=cid)
        else:
            await io.wear(p['i'], p['cid'], p['s'])
        await io.sleep(1.2)
        b, _ = await found_look(io)
        status, text = gear_chase_verdict(p, a, b)
        refused.add((p.get('id'), p.get('i')))
        if status == PASS:
            g['worn'] += 1
            g['pieces'].append(chase_kind(p))
        else:
            g['notes'].append(text + ('; %s' % wear_fact_piece(a, cid) if status != PASS else ''))
    return None


def wear_fact_piece(a, cid):
    """O1050: where the backpack was open at a piece's drag that did not take"""
    return 'backpack not open' if cid is not None and cid < 0 else ('backpack open as container %d' % cid if cid is not None else 'backpack state unknown')


async def gear_potions(io, name, g):
    """potions at Veyra the Apothecary: on foot, the trade window, the Buy packet; the backpack count must rise"""
    bag = await io.helper('bag', 'bag', HELPER_WAIT)
    want_h, want_m = potion_plan(bag)
    if not (want_h or want_m):
        if isinstance(bag, dict) and isinstance(bag.get('potions'), dict):
            g['potions'] = 'held (%s health, %s mana)' % (bag['potions'].get('health'), bag['potions'].get('mana'))
        return
    npc = 'Veyra the Apothecary'
    why, falls = await chore_walk(io, name, npc)
    g['fallbacks'].extend(falls)
    if why:
        g['notes'].append('no walk to %s: %s' % (npc, why))
        return
    await npc_talk_begin(io, npc)
    try:
        shop = await io.shop_window(npc)
        hp, mp = potion_rows(shop)
        if not (hp or mp):
            g['notes'].append('%s: no trade window or no potions in it' % npc)
            return
        for row, n, label in ((hp, want_h, 'health'), (mp, want_m, 'mana')):
            if row is None or n <= 0:
                continue
            if int(row['buy']) > POTION_PRICE_CAP:
                g['notes'].append('the %s potion costs %s gold: not bought' % (label, row['buy']))
                continue
            if not await gold_enough(io, g, n * int(row['buy']) + GEAR_RESERVE, 'potions'):
                continue
            await io.buy(row['id'], n)
            g['bought'].append('%d %s potion(s)' % (n, label))
    finally:
        if hasattr(io, 'shop_close'):
            io.shop_close()
        await npc_talk_end(io)
    after = await io.helper('bag', 'bag', HELPER_WAIT)
    if isinstance(after, dict) and isinstance(after.get('potions'), dict) and isinstance(bag, dict) and isinstance(bag.get('potions'), dict):
        g['potions'] = 'health %s -> %s, mana %s -> %s' % (bag['potions'].get('health'), after['potions'].get('health'),
                                                             bag['potions'].get('mana'), after['potions'].get('mana'))


async def gear_pieces(io, name, g, found, level):
    """a piece for each empty basic slot at the Gambler (Mordecai Ashwager): on foot, the window's Buy; wearing it is the next gear_wear"""
    gaps = slot_gaps(found)
    if not gaps:
        return
    if int(level or 0) < GAMBLE_MIN:
        g['notes'].append('level %d: the Gambler opens at level %d' % (int(level or 0), GAMBLE_MIN))
        g['gap_why'].update({n: 'the Gambler opens at level %d' % GAMBLE_MIN for n in gaps.values()})   # O659
        return
    npc = 'Mordecai Ashwager'
    why, falls = await chore_walk(io, name, npc)
    g['fallbacks'].extend(falls)
    if why:
        g['notes'].append('no walk to %s: %s' % (npc, why))
        return
    try:
        reply = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(a, dict):
            g['notes'].append('no state in the Gambler window')
            return
        for n in sorted(set(gaps.values())):   # O659: the slots the stock cannot fill, with the reason
            w = gear_gap_why(a.get('items'), n, level, g.get('cls'))
            if w:
                g['gap_why'][n] = w
        for row in gear_pieces_for(a.get('items'), set(gaps.values()), GEAR_PIECE_CAP):
            if not io.alive():
                break
            if not await gold_enough(io, g, int(row['p']) + GEAR_RESERVE, 'a %s of the Gambler' % row.get('sn')):
                continue
            await io.sleep(GAMBLE_GAP)   # O660: the Gambler's window drops a request that follows another within 300 ms
            bought = await io.request('gamble', 'buy', {'i': row['i'], 'w': a.get('w'), 'id': row.get('id')}, ('state', 'result'), ANSWER)
            await io.sleep(1.0)
            again = await io.request('gamble', 'open', {}, ('state',), ANSWER)
            b = (again or {}).get('data') if isinstance(again, dict) else None
            now = next((e for e in (b or {}).get('items') or [] if e.get('i') == row.get('i')), None) if isinstance(b, dict) else None
            if now is not None and now.get('sold'):
                g['bought'].append('%s for %d gold' % (row.get('sn'), int(row['p'])))
                a = b
            else:
                g['notes'].append('the %s of the Gambler was not sold (%s)' % (row.get('sn'), gamble_refusal(bought, b)))   # O660: the server's own words
    finally:
        await io.request('gamble', 'close', {}, [], ANSWER)


async def heal_rule_ready(io, g):
    """the heal rule of the bot (keep_alive) drinks the stock health potion by its client id from `!tester info`: make sure it is known"""
    bot = getattr(io, 'bot', None)
    have = (((getattr(bot, 'helper', None) or {}).get('info') or {}).get('potions') or {}).get('health') if bot is not None else None
    if not have:
        a = await io.helper('info', 'info', HELPER_WAIT)
        have = ((a or {}).get('potions') or {}).get('health') if isinstance(a, dict) else None
    g['heal'] = 'health potion %s on the heal rule' % have if have else None
    if not have:
        g['notes'].append('the heal rule knows no potion id')


RIFT_COMBAT_RARITY = 3   # the stored id of a Magic piece (data/lib/chaos_rarity.lua)


async def rift_combat_gear(io, g):
    """F5 (owner 2026-12-23): TEST ONLY set gear of the level, Magic, before the Gambler. His stock left the bots of run 51315144082 with a weapon of
    item level 41 to 44 at level 180 and empty slots. No flask and no gem comes with it. What was given or refused goes in the gear_up row"""
    given = []
    for step in ('set', 'extras'):
        a = await io.helper('gear %s %d' % (step, RIFT_COMBAT_RARITY), 'gear', HELPER_WAIT)
        if not isinstance(a, dict) or a.get('err'):
            g['notes'].append('gear %s: %s' % (step, str((a or {}).get('err') or 'no answer')[:60]))
            continue
        given += [str(s) for s in a.get('given') or []]
        for x in a.get('refused') or []:
            g['notes'].append('gear %s refused %s %s' % (step, x.get('slot'), x.get('why')))
    if given:
        g['set_gear'] = 'TEST ONLY Magic set gear: ' + ', '.join(given)
        g['fallbacks'].append(fallback_note('gear set', g['set_gear']))


async def gear_up(io, name, cls, level, tree=None, *, rift_combat=False):
    """the gear-up before a hard check: -> the Result 'gear_up' (PASS: what was done, or nothing was needed; SKIP: a step that could not be done,
    with its reason) with the fallbacks (walks by the helper, gold grants) named. `tree` (O685, a pinnacle bot): the id of the class's Recommended build, applied
    with "Reset and apply" in place of the Defense and damage focus builds (those stay the fallback when it is refused); tree=False takes no tree step at all"""
    key = 'gear_up'
    g = {'worn': 0, 'pieces': [], 'bought': [], 'potions': None, 'granted': 0, 'notes': [], 'fallbacks': [], 'heal': None,
         'cls': cls, 'gap_why': {}, 'after': None, 'rift_combat': rift_combat}
    refused = set()
    free = await make_room(io, 'gear_up')   # O660: a purchase that finds the backpack full goes to the inbox (gamble.lua deliver), and a piece there is never worn
    if free is not None and free < ROOM_NEED:
        g['notes'].append('the backpack has %d free slot(s): a piece bought now may go to the inbox' % free)
    if rift_combat:
        await rift_combat_gear(io, g)
    found = await gear_wear(io, g, refused)
    if io.alive():
        await gear_potions(io, name, g)
    placed = tree is False   # O685: False = no tree this time (a gear-up before the class is complete)
    if io.alive() and tree:
        placed = await gear_tree_recommended(io, g, tree)   # O685: the Recommended build of the class, as the Auto build window's Reset and apply
    if io.alive() and not placed:
        await gear_tree(io, g)   # O661: the free passive points on the Defense build, as a person does
    if io.alive() and not placed:
        await gear_tree_rest(io, g)   # O662: what is left of the points goes on the damage build
    if io.alive() and found is not None:
        found, _ = await found_look(io)
        if found is not None:
            await gear_pieces(io, name, g, found, level)
            if io.alive():
                await gear_weapon_tidy(io, g, level)   # O663: a slot first: a crate bought into a full backpack goes to the inbox and is never worn
            if io.alive():
                await gear_weapon(io, name, g, found, level)   # O662: the weapon of the bot's class and level band, from the Gambler
            if io.alive():
                await gear_weapon_tidy(io, g, level)   # O663: the weapons it cannot wear leave the backpack
            if io.alive():
                g['after'] = await gear_wear(io, g, refused)
    if io.alive():
        await heal_rule_ready(io, g)
    parts = [g['set_gear']] if g.get('set_gear') else []
    if g['pieces']:
        parts.append('wore %d piece(s) (%s)' % (g['worn'], ', '.join(g['pieces'][:3])))
    if g['bought']:
        parts.append('bought ' + ', '.join(g['bought']))
    if g['potions']:
        parts.append('potions ' + g['potions'])
    if g['heal']:
        parts.append(g['heal'])
    if g.get('tree'):
        parts.append(g['tree'])
    if g.get('tree_rest'):
        parts.append(g['tree_rest'])
    if g.get('weapon'):
        parts.append(g['weapon'])
    if g.get('dropped_weapons'):
        parts.append('dropped %d weapon(s) it cannot use' % g['dropped_weapons'])   # O663
    if not parts:
        parts.append('nothing to wear or buy')
    text = '; '.join(parts)
    if g['granted']:
        text += '; TEST ONLY gold grant %d' % g['granted']
    gap = gear_gap_text(g, g['after'])   # O659: the slots no piece fits, named; no gear is ever granted
    if gap:
        text += '; ' + gap
    if g['notes']:
        text += '; open: ' + '; '.join(dict.fromkeys(g['notes']))[:200]
    status = SKIP if g['notes'] and not (g['worn'] or g['bought']) else PASS
    return Result(key, name, cls, status, text, g['fallbacks'])


def retreat_step(trail, pos, goal=None):
    """one walk step (dx, dy) away from the danger: back toward a position of the trail a few looks ago, else away from the guide's goal; None
    when neither says"""
    if not isinstance(pos, dict):
        return None
    old = next((t for t in reversed(trail[:-1]) if (t[0], t[1]) != (pos['x'], pos['y'])), None) if len(trail) >= 2 else None
    dx = dy = 0
    if old is not None:
        dx, dy = old[0] - pos['x'], old[1] - pos['y']
    elif isinstance(goal, dict):
        dx, dy = pos['x'] - goal['x'], pos['y'] - goal['y']
    if abs(dx) >= abs(dy) and dx:
        return (1 if dx > 0 else -1, 0)
    if dy:
        return (0, 1 if dy > 0 else -1)
    return None


async def retreat_check(io, r, s, trace, g=None):
    """O658: under RETREAT_AT percent health the bot drinks or casts a heal, steps back and waits for RETREAT_BACK percent; -> the seconds
    spent (0.0 when it did not retreat). The trail of looks lives in `r`; a loop retreats at most RETREAT_MAX times"""
    pos = s.get('pos') if isinstance(s, dict) else None
    trail = r.setdefault('trail', [])
    if isinstance(pos, dict) and 'x' in pos and 'y' in pos:
        if not trail or (trail[-1][0], trail[-1][1]) != (pos['x'], pos['y']):
            trail.append((pos['x'], pos['y']))
            del trail[:-RETREAT_TRAIL]
    hp = getattr(io, 'health', None)
    heal = getattr(io, 'heal_now', None)
    if hp is None or heal is None or hp >= retreat_at() or not io.alive() or trace.get('retreats', 0) >= RETREAT_MAX:
        return 0.0
    trace['retreats'] = trace.get('retreats', 0) + 1
    io.retreats = getattr(io, 'retreats', 0) + 1
    spent = 0.0
    how = await heal()
    step = retreat_step(trail, pos, (g or {}).get('goal'))
    if step is not None:
        await raid_walk(io, r, step)
        trace['steps'] = trace.get('steps', 0) + 1
        await io.sleep(RAID_STEP)
        spent += RAID_STEP
    trace.setdefault('retreat_heals', []).append(how or 'none')
    while io.alive() and spent < RETREAT_WAIT and (getattr(io, 'health', None) or 100) < RETREAT_BACK:
        await io.sleep(1.0)
        spent += 1.0
        await heal()
    return max(spent, 1.0)


class CheckRun:
    """the checks of one bot; results go on after a death (a check cut off by it is done again) like the keystone scenario"""

    def __init__(self, name, cls, level, only=None, closed=False, gear=True):
        self.name, self.cls, self.level = name, cls, level
        self.gear = gear       # O658: gear up before the checks of FIGHT_KEYS (once per login)
        self.geared = False    # the creature id of the login that was geared up (None for an io with no bot)
        self.only = set(only) if only else None
        self.table = CHECKS + (CLOSED_CHECKS if closed else [])   # the closed-mode checks only in a --closed run (O582)
        if self.only == {RIFT_COMBAT}:
            self.table = [(RIFT_COMBAT, check_rift_combat, lambda c: True)]
        self.done = set()
        self.results = []
        self.resets = []
        self.live = None       # O727: a function (key, keys still to run) the TesterBot sets: the staff's live map shows the check under way

    def todo(self):
        return [k for k, _, ok in self.table if ok(self.cls) and k not in self.done and (not self.only or k in self.only)]

    async def run(self, io):
        """True when no check failed; stops early when the bot is gone"""
        for key, fn, ok in self.table:
            if key in self.done or not ok(self.cls) or (self.only and key not in self.only):
                continue
            if not io.alive():
                return False
            lvl = int(getattr(getattr(io, 'bot', None), 'level', 0) or 0) or self.level   # O658: the level now (a death takes some)
            resuming = key == RIFT_COMBAT and getattr(io.bot, 'rift_attempt', None)
            gated = level_gate(key, lvl)
            if gated:   # O658: the content opens above the bot's level: no walk, no gear-up, no death to find it out
                self.results.append(Result(key, self.name, self.cls, SKIP, gated))
                self.done.add(key)
                continue
            if self.gear and (key in FIGHT_KEYS or key == RIFT_COMBAT) and not resuming and self.gear_due(io):
                await self.gear_once(io, lvl)
                if not io.alive():
                    return False
            if self.live is not None:
                self.live(key, self.todo())
            if key != RIFT_COMBAT:
                await settle_in_town(io, key)   # O660: the bot waits in the temple between the checks
            if key in ROOM_KEYS:   # O660: room in the backpack before the helper hands items out
                await make_room(io, key)
            try:
                r = await fn(io, self.name, self.cls, lvl)
            except Exception as e:  # noqa: BLE001 - a check that breaks is a result, not a crash of the run
                r = Result(key, self.name, self.cls, FAIL if key == RIFT_COMBAT else SKIP, 'the check broke: %s' % e)
            if r.status == SKIP and key in FIGHT_KEYS and getattr(io, 'retreats', 0) and 'retreated home' not in r.detail:
                r.detail += ' (the bot retreated %d time(s) to heal)' % io.retreats
            await npc_talk_end(io, bye=False)   # O656: a check that ended with the NPC's focus held lets go of it
            if not io.alive() and r.status != PASS:
                if key == RIFT_COMBAT:
                    attempt = getattr(io.bot, 'rift_attempt', None)
                    if attempt and getattr(io.bot, 'died', False):
                        attempt['deaths'] += 1
                        if attempt['deaths'] < attempt.get('proof', {}).get('livesMax', 0):
                            attempt['reviving'] = True
                            return False  # server revive only, same key, no gear-up
                        r = await combat_result(io, self.name, self.cls, attempt, 'death: no lives left')
                    self.results.append(r)
                    self.done.add(key)
                    io.bot.rift_attempt = None
                    return False
                give_up = cut_verdict(self, key, io, r)   # O660: the same check killed the bot CUT_MAX times: SKIP with the count, go on
                if give_up is not None:
                    self.results.append(give_up)
                    self.done.add(key)
                return False   # cut off by the bot's own death: not a result, done again after the next login
            self.results.append(r)
            self.done.add(key)
        return not any(r.status == FAIL for r in self.results)

    def gear_due(self, io):
        """O658: true until this login (the creature id of the bot) has been geared up"""
        return not (self.geared is not False and self.geared == getattr(getattr(io, 'bot', None), 'cid', None))

    async def gear_once(self, io, level):
        """O658: the gear-up of this login, its result in the list (a gear-up cut off by the bot's death is done again after the next login)"""
        try:
            if self.only == {RIFT_COMBAT}:
                r = await gear_up(io, self.name, self.cls, level, rift_combat=True)
            else:
                r = await gear_up(io, self.name, self.cls, level)
        except Exception as e:  # noqa: BLE001 - a gear-up that breaks is a result, not a crash of the run
            r = Result('gear_up', self.name, self.cls, SKIP, 'the gear-up broke: %s' % e)
        if io.alive():
            self.geared = getattr(getattr(io, 'bot', None), 'cid', None)
            self.results.append(r)

    @property
    def finished(self):
        return not self.todo()


def report_lines(results):
    """results: list of Result.as_dict(); the report section"""
    if not results:
        return []
    by = {}
    for r in results:
        by.setdefault(r['check'], {PASS: 0, FAIL: 0, SKIP: 0})[r['status']] += 1
    L = ['== System checks (%d results; pass / fail / skip per check)' % len(results)]
    for key in sorted(by):
        c = by[key]
        L.append('  %-18s %4d %4d %4d' % (key, c[PASS], c[FAIL], c[SKIP]))
    bugs = [r for r in results if r['status'] == FAIL]
    for r in bugs:
        L.append('  BUG %s: %s (%s, %s)' % (r['check'], r['detail'], r['bot'], r['class']))
    skips = {}
    for r in results:
        if r['status'] == SKIP:
            skips.setdefault((r['check'], r['detail']), 0)
            skips[(r['check'], r['detail'])] += 1
    for (key, why), n in sorted(skips.items()):
        L.append('  skip %-14s %3dx %s' % (key, n, why[:100]))
    tele, grants = {}, {}
    for r in results:
        for f in r.get('fallbacks') or []:
            into = grants if f.startswith('grant ') else tele   # O658: a gold grant of the gear-up is not a teleport
            into[(r['check'], f)] = into.get((r['check'], f), 0) + 1
    if grants:
        L.append('  gold granted by the helper (TEST ONLY fallback of gear_up: the bank was short): %d grant(s)' % sum(grants.values()))
        for (key, f), n in sorted(grants.items()):
            L.append('    %-18s %3dx %s' % (key, n, f[:100]))
    if tele:
        L.append('  helper teleports in place of walking: %d (a person walks; the path failed or did not arrive)' % sum(tele.values()))
        for (key, f), n in sorted(tele.items()):
            L.append('    %-18s %3dx %s' % (key, n, f[:100]))
    return L


def load_table(path):
    """the rotation table for check_auto_setup from autorotation_data.lua: {class name: {'voc', 'presets'}}"""
    import re
    with open(path, encoding='utf-8') as f:
        text = f.read()
    head, _, _ = text.partition('  spells = {')
    out = {}
    for m in re.finditer(r'\[(\d+)\] = \{ name = "([^"]+)", presets = \{(.*?)\}, (?:extras = \{ ([\d, ]*) \}, )?(?:ultimate = (\d+), )?(?:ultimates = \{ ([\d, ]*) \}, )?heals', head, re.S):
        presets = []
        for p in re.finditer(r'\{ level = (\d+), gap = [\d.]+, spells = \{ ([\d, ]+) \}', m.group(3)):
            presets.append({'level': int(p.group(1)), 'spells': [int(x) for x in p.group(2).split(',')]})
        out[m.group(2)] = {'voc': int(m.group(1)), 'presets': presets,
                           'extras': [int(x) for x in (m.group(4) or '').split(',') if x.strip()],
                           'ultimate': int(m.group(5)) if m.group(5) else None,
                           # O982: a class with a new A5 lists every ultimate (the helper casts the first one it knows)
                           'ultimates': [int(x) for x in (m.group(6) or '').split(',') if x.strip()]}
    return out


# ------------------------------------------------------------------------------------------------ retreat in every fight loop, home, empty slots (O659)
# O658 gave four play loops the retreat (a bot under 30 % health heals and steps back). O659 adds it to the rift loop, the dungeon loops
# (closed_dungeon, dungeon_difficulty, weekly_challenge) and the raid loop, and a second step: a bot that must retreat a second time in one loop
# goes home like a person who has had enough. The way home is the one the journey takes (tester_journey.py leave): the Town Portal spell
# (the portal beside the bot is walked into). The server refuses that spell inside a rift, a dungeon and an instance (townportal_core.lua), so in
# these three contents the cast is the probe and the content's own door is the way out: the raid has a Leave button (`raid leave`, refused in the
# middle of a boss fight); a rift and a dungeon have none (the exit teleport comes after the boss), so the content holds the bot: the answer is
# named in the result and the plain retreat goes on. A bot that got out restocks with the gear-up of O658 (wear, potions, a piece for an empty
# slot; a gold grant is a named TEST ONLY fallback) and walks back when the content has a way back (`back` of HOME_RULES: none of the three has
# one: a run the bot left is closed for it); else the check ends as SKIP "retreated home" with the count. Nothing is granted but gold for the
# purchases, never a piece of gear.
HOME_AT = 2                 # the retreat of one loop that goes home (the second)
HOME_MAX = 2                # trips home of one loop (a content with a way back)
HOME_WORDS = 'ash domh'     # the Town Portal words (spells_chaos.xml), every class from level 1 (tester_journey.TOWN_WORDS)
HOME_CAST = 3.6             # seconds of the channel (tester_journey.PORTAL_CAST)
HOME_LOOKS = 3              # looks at the portal beside the bot after the cast


async def home_look_rift(io, r):
    return await hcmd(io, r, 'rift state', 'rift')


async def home_leave_raid(io, r):
    """the raid's Leave button (a person's way out): (True, None) when the server ended the bot's raid, else (False, its text)"""
    reply = await (io.request('raid', 'leave', {}, ['end', 'msg'], ANSWER) if r['lead']
                   else io.request_of(r['name'], 'raid', 'leave', {}, ['end', 'msg'], ANSWER))
    if isinstance(reply, dict) and reply.get('action') == 'end':
        return True, None
    text = ((reply or {}).get('data') or {}).get('text') if isinstance(reply, dict) else None
    return False, str(text or 'no answer to the Leave button')[:60]


# what each content allows: `look` the state ({inside}), `leave` the content's own door (None when it has none), `back` the walk back into the
# content after a trip home (None: the run the bot left is closed for it), `why` the reason for the README and the result
HOME_RULES = {
    'rift_walk': {'look': home_look_rift, 'leave': None, 'back': None,
                  'why': 'a rift has no Leave button and the Town Portal is refused inside; a run left is closed and needs a new key'},
    'closed_dungeon': {'look': dungeon_look, 'leave': None, 'back': None,
                       'why': 'a dungeon has no Leave button and the Town Portal is refused inside; the exit teleport comes after the boss'},
    'closed_raid': {'look': raid_look, 'leave': home_leave_raid, 'back': None,
                    'why': 'the raid has a Leave button (not in a boss fight); a raid the bot left is its own run no more'},
}
HOME_RULES['dungeon_difficulty'] = HOME_RULES['weekly_challenge'] = HOME_RULES['closed_dungeon']


def home_rule(key, name, cls, level):
    """the way home of content `key` for this bot, or None (no retreat home: only the plain retreat)"""
    rule = HOME_RULES.get(key)
    if rule is None:
        return None
    return dict(rule, key=key, name=name, cls=cls, level=level)


async def home_inside(home, io, r):
    """True / False from the content's state, None when it gave no answer"""
    s = await home['look'](io, r)
    return bool(s.get('inside')) if isinstance(s, dict) else None


async def home_portal(io, r, s, home):
    """the Town Portal: cast, walk into the portal beside the bot; -> (out, seconds, why): out is True when the bot left the content"""
    spent = 0.0
    await io.say(HOME_WORDS)
    await io.sleep(HOME_CAST)
    spent += HOME_CAST
    for _ in range(HOME_LOOKS):
        a = await io.helper('journey', 'journey', ANSWER)
        portal = a.get('portal') if isinstance(a, dict) else None
        if not isinstance(portal, dict):
            return False, spent, 'the Town Portal opened no portal (the content holds the bot)'
        for step in raid_plan((a or {}).get('pos') or (s or {}).get('pos'), portal, 8):
            await raid_walk(io, r, step)
            await io.sleep(RAID_STEP)
            spent += RAID_STEP
        await io.sleep(1.0)
        spent += 1.0
        if await home_inside(home, io, r) is False:
            return True, spent, None
    return False, spent, 'the portal beside the bot did not take it'


async def retreat_home(io, r, s, trace, home):
    """O659: the second retreat of a loop goes home. -> the seconds spent (0.0 when nothing was tried); sets trace['gone'] when the bot is out
    and stays out, trace['home_log'] (one row per trip: how, the gear-up text, whether it came back), trace['home_refused'] (why not)"""
    heal = getattr(io, 'heal_now', None)
    if heal is not None:
        await heal()   # a person heals before he casts a channel of 3 seconds
    out, spent, why = await home_portal(io, r, s, home)
    how = 'the Town Portal'
    if not out and home.get('leave') is not None and io.alive():
        out, text = await home['leave'](io, r)
        how = "the raid's Leave button"
        why = None if out else '%s; %s' % (why, text)
    if not out:
        trace['home_refused'] = why or 'no way out'
        return spent
    trace['retreats'] = trace.get('retreats', 0) + 1
    io.retreats = getattr(io, 'retreats', 0) + 1
    row = {'how': how, 'gear': None, 'back': None}
    trace.setdefault('home_log', []).append(row)
    if io.alive():
        lvl = int(getattr(getattr(io, 'bot', None), 'level', 0) or 0) or int(home.get('level') or 0)
        try:
            res = await gear_up(io, home['name'], home['cls'], lvl)
            row['gear'] = '%s: %s' % (res.status, res.detail[:160])
            if isinstance(trace.get('fallbacks'), list):
                trace['fallbacks'].extend(res.fallbacks or [])
        except Exception as e:  # noqa: BLE001 - a restock that breaks is a line of the result, not a crash
            row['gear'] = 'the gear-up broke: %s' % e
    if io.alive() and home.get('back') is not None:
        row['back'] = bool(await home['back'](io, r, home, trace))
    trace['gone'] = not row['back']
    return spent + 1.0


async def retreat_or_home(io, r, s, trace, g=None, home=None):
    """O659: the retreat of a fight loop: the plain one (retreat_check) for the first, the way home for the second; a content that holds the
    bot is asked once a loop, then the plain retreat goes on. -> the seconds spent (0.0 when the bot did not retreat)"""
    hp = getattr(io, 'health', None)
    spent = 0.0
    if (home is not None and r.get('lead') and hp is not None and hp < retreat_at() and io.alive() and trace.get('retreats', 0) >= HOME_AT - 1
            and not trace.get('home_refused') and len(trace.get('home_log') or []) < HOME_MAX):
        trips = len(trace.get('home_log') or [])
        spent = await retreat_home(io, r, s, trace, home)
        if len(trace.get('home_log') or []) > trips:   # the bot was out (and came back, or stays out): the look of this round is stale
            return spent
    return spent + await retreat_check(io, r, s, trace, g or None)


def home_verdict(trace, status, text):
    """O659: the result of a loop that went home or was held: a bot that is out and stays out ends as SKIP "retreated home" with the count (a FAIL
    stays); a bot that came back says so; a content that held it says so on a SKIP"""
    log = trace.get('home_log') or []
    n = trace.get('retreats', 0)
    if trace.get('gone') and log and status != FAIL:
        return SKIP, 'retreated home (%d retreat(s) under %d %% health, out by %s; restock: %s; the content allows no return)' % (
            n, retreat_at(), log[-1]['how'], log[-1]['gear'] or 'none')
    if log and status != FAIL:
        text += '; went home %d time(s) and came back (%d retreat(s))' % (len(log), n)
    if trace.get('home_refused') and status == SKIP:
        text += ' (the bot tried to go home after %d retreat(s): %s)' % (n, trace['home_refused'][:100])
    return status, text


def gear_gap_why(rows, name, level, cls, cap=GEAR_PIECE_CAP):
    """O659: why no piece of the Gambler's stock can fill the empty slot `name` for this class and level, or None when one can. The window lists
    only what the character may wear (class and level rule), so an empty list is the gap; nothing is granted"""
    mine = [e for e in rows or [] if isinstance(e, dict) and e.get('sn') == name]
    if not mine:
        return "no %s in the Gambler's stock for a level %d %s" % (name, int(level or 0), cls or 'bot')
    free = [e for e in mine if not e.get('sold')]
    if not free:
        return 'every %s of the stock is sold' % name
    cheapest = min(int(e.get('p') or 0) for e in free)
    if cheapest > cap:
        return 'the cheapest %s costs %d gold (limit %d)' % (name, cheapest, cap)
    return None


def gear_gap_text(g, final):
    """O659: the empty basic slots left after the gear-up, with the reason known for each: -> the text, or None when none is empty.
    `final` is the last `!tester found` answer (None: unknown, nothing is said)"""
    if final is None:
        return None
    left = slot_gaps(final)
    if not left:
        return None
    why = g.get('gap_why') or {}
    return '%d basic slot(s) stay empty: %s' % (len(left), ', '.join('%s (%s)' % (n, why.get(n) or 'not bought, see open') for n in sorted(left.values())))


if __name__ == '__main__':
    print(json.dumps({'checks': list(KEYS)}))


# ------------------------------------------------------------------------------------------------ live run fixes (O660)
# The first live run with the gear-up (README step 19) showed what a person would never do: the checks ran at the hunt spot of a bot with
# no gear (a pack killed it within seconds, 511 deaths in 515 logins), the backpack filled with the plain items the helper hands out for
# each retry ("no room for the item" in 60 checks), and a refused purchase was read as "the money did not fall".
#   gamble_refused / gamble_refusal   the server's own words of a refused Gambler purchase (the `result` of the window)
#   make_room                         before a check that is given items (or whose reward needs the bag), the bot clears the bag as a person does:
#                                     sell at the Loot Buyer, wear what is better, drop junk (`Bot.do_keep`), at most ROOM_ROUNDS times
ROOM_KEYS = frozenset([
    'craft_orbs', 'craft_whetstone', 'craft_sockets', 'craft_gems', 'craft_supports', 'craft_charms', 'craft_cards', 'craft_found',
    'stash_move', 'dummy_train', 'ascended_walk', 'omen_walk', 'chore_gamble', 'daily_claim', 'chore_salvage', 'gear_chase', 'angle_walk', 'mount_ride',
    'gear_up',   # not a check of the list: gear_up asks for the room itself, before it buys
])
ROOM_NEED = 4       # free backpack slots a check of ROOM_KEYS wants before it asks the helper for items
ROOM_ROUNDS = 2     # keep rounds (sell, wear, drop) the bot makes to get them


def gamble_refused(reply):
    """true when the Gambler's `result` message of a buy says ok = false"""
    d = (reply or {}).get('data') if isinstance(reply, dict) else None
    return isinstance(d, dict) and d.get('ok') is False


def gamble_refusal(reply, state):
    """the words of a refused purchase: the server's text, else what the window state shows"""
    d = (reply or {}).get('data') if isinstance(reply, dict) else None
    if isinstance(d, dict) and d.get('text'):
        return 'refused: %s' % str(d.get('text'))[:80]
    if reply is None:
        return 'no answer' if state is None else 'no answer to the buy, the stock row is not marked sold'
    return 'refused'


def bag_free(report):
    """free backpack slots from a `!tester bag` answer; None when it has no size"""
    if not isinstance(report, dict) or not report.get('size'):
        return None
    return int(report.get('size') or 0) - int(report.get('used') or 0)


async def make_room(io, key):
    """O660: before a check of ROOM_KEYS the bot clears its backpack like a person (`Bot.do_keep`: the Loot Buyer, a better piece worn, junk
    dropped) until ROOM_NEED slots are free, at most ROOM_ROUNDS rounds; -> the free slots at the end (None: no bag report, nothing to do).
    A bag it cannot clear is left to the check, which says SKIP "no room"."""
    if key not in ROOM_KEYS or not io.alive():
        return None
    keep = getattr(getattr(io, 'bot', None), 'do_keep', None)
    free = None
    for n in range(ROOM_ROUNDS + 1):
        rep = await io.helper('bag', 'bag', HELPER_WAIT)
        free = bag_free(rep)
        if free is None or free >= ROOM_NEED or n >= ROOM_ROUNDS or keep is None or not io.alive():
            break
        await keep(getattr(io, 'clock', None))
    return free


async def settle_in_town(io, key):
    """O660: between two checks the bot waits in the temple (a protection zone), the way a person waits for the next errand; the checks that
    need the hunt ask for it themselves. Nothing for an io with no `go`"""
    go = getattr(io, 'go', None)
    if go is None or not io.alive() or key in FIGHT_KEYS:
        return False
    return bool(await go('town'))


def no_room_said(io):
    """true when one of the last server lines the bot read says the backpack or the capacity could not take something"""
    lines = getattr(getattr(io, 'bot', None), 'recent', None) or []
    return any(('room or capacity' in str(l)) or ('enough room' in str(l)) or ('Your backpack is full' in str(l)) for l in list(lines)[-8:])


GAMBLE_GAP = 0.4          # seconds between two requests to the Gambler's window (gamble_config.lua requestMs = 300: the next one is dropped)
HIDEOUT_EDIT_GAP = 0.3    # seconds between two edits of the hideout window (hideout_config.lua requestMs.edit = 250 ms; a faster one is dropped)
HIDEOUT_LIST_GAP = 1.1    # seconds between two `get` / `open` of it (requestMs.list = 1000 ms)
SUPPORT_TRIES = 6         # spells the rune of the helper is tried on (it fits some by their shape only)
SUPPORT_GAP = 0.5         # seconds between two tries (the window answers a request every few hundred ms)
CUT_MAX = 3         # deaths inside one check before it is given up (SKIP with the count): a person does not walk into the same pack for ever


def cut_verdict(run, key, io, r):
    """O660: a check the bot's death cut off is done again after the next login; the CUT_MAX-th death in the same check ends it: -> the SKIP
    Result (what it was doing, the deaths, the level now), else None. The counts live on the CheckRun"""
    cuts = run.__dict__.setdefault('cuts', {})
    cuts[key] = cuts.get(key, 0) + 1
    if cuts[key] < (VIDEO_CUT_MAX if video_on() and key == 'pinnacle_party' else CUT_MAX):
        return None
    lvl = int(getattr(getattr(io, 'bot', None), 'level', 0) or 0) or run.level
    why = str(getattr(r, 'detail', '') or '')[:100]
    return Result(key, run.name, run.cls, SKIP, 'the bot died %d times in this check (level %d, %s)%s' % (
        cuts[key], lvl, 'geared up' if getattr(run, 'geared', False) not in (False, None) else 'no gear-up', ('; last: ' + why) if why else ''))


def upheaval_count_only(orb, before, after, problems):
    """O660 asked the owner whether the Orb of Upheaval may drop the Grafting extra modifier. Decision 2026-11-19 (O672): it keeps it
    (data/lib/chaos_crafting.lua C.apply "chaos" rolls the extra one again). A lost modifier is a bug now, so this exception never applies"""
    return False


def upheaval_note(before, after):
    return 'Upheaval rolled the rarity\'s own count: modifiers %d -> %d, the Grafting extra is lost (owner question)' % (
        len(before.get('mods') or []), len(after.get('mods') or []))


def sock_names(st):
    """the gems the bench lists in an item's sockets: 'name, name' or 'none' (a diagnostic of the failure text)"""
    socks = (st or {}).get('sockets') if isinstance(st, dict) else None
    rows = (socks or {}).get('list') if isinstance(socks, dict) else None
    names = [str(g.get('name') or g.get('id') or sorted(g)[:3]) if isinstance(g, dict) else repr(g)[:30] for g in (rows or [])]   # a row that is no object is shown as it is
    return ', '.join(names[:3]) or 'none'


def recent_text(io, n=3):
    """the last `n` server text lines the bot read, joined (a diagnostic for a failure text); '' for an io with no bot"""
    lines = getattr(getattr(io, 'bot', None), 'recent', None) or []
    return ' | '.join(str(l)[:80] for l in list(lines)[-n:])


def spell_runes(s):
    """the runes inside a spell of the Supports window (`runes`: one row per socketed rune)"""
    return len((s or {}).get('runes') or [])


def spell_has_room(s):
    """true when a spell of the Supports window has a free open socket: `count` is the number of sockets the spell has open for the character's
    level (supports.lua spellView), `runes` what sits in them. O660: the checks read `count` as the runes inside and compared it to `max`: a spell
    with all its open sockets full still looked free, and a rune that went in did not move the count the check watched"""
    return spell_runes(s) < int((s or {}).get('count') or 0)


def slot_after_use(used, item, count):
    """O660: the backpack slot of `item` after one unit of the stack `used` was used on it: a stack of one leaves its slot, so everything behind
    it moves one slot forward. The live run read the gem's socket from the old slot (the bench said "no sockets" there) and FAILed craft_gems on
    every bot. -> a copy of item with the new index"""
    out = dict(item)
    if int(count or 1) <= 1 and int(used.get('index', 0)) < int(item.get('index', 0)):
        out['index'] = int(item['index']) - 1
        out['path'] = str(out['index'])
    return out


# ------------------------------------------------------------------------------------------------ the passive tree, spent (O661)
# A person who dies in a pack of his level opens the passive tree window and presses Auto build, Defense. The bots never did: a character made
# at level 1400 held its points and had 0 resistance to every element (the death recap: `res r 0`, 12 hits in 1.5 s), while the survival model
# (survival_model.py) reads the tank role of the tree. The gear-up spends the free points on the Defense focus build (`autobuildApply`, mode
# `add`: free, takes nothing back, a build is cut to the points the character owns).
TREE_BUILD = 'focus_defense'
TREE_DONE = ('autobuildApplied', 'autobuildError')


def tree_build_text(ans, build=TREE_BUILD):
    """-> (done, text) from the answer of autobuildApply: done is True when nodes were taken, text names the server's words"""
    if not isinstance(ans, dict):
        return False, 'passive tree: no answer'
    d = ans.get('data') if isinstance(ans.get('data'), dict) else {}
    if ans.get('action') == 'autobuildApplied':
        return True, 'passive tree %s: %s' % (build, str(d.get('message') or 'applied')[:80])
    return False, 'passive tree %s: %s' % (build, str(d.get('message') or 'refused')[:80])


async def gear_tree(io, g, build=TREE_BUILD):
    """spend the free passive points on the Defense build once per gear-up; the result text goes in g['tree'], a refusal in g['notes'] only when it is
    not "nothing would change" (no free point is not a fault)"""
    ans = await io.request('passivetree', 'autobuildApply', {'build': build, 'mode': 'add', 'cost': 0}, TREE_DONE, ANSWER)
    done, text = tree_build_text(ans, build)
    g['tree'] = text if done else None
    if not done and 'Nothing would change' not in text and 'no answer' not in text:
        g['notes'].append(text)
    return done


# ------------------------------------------------------------------------------------------------ the rift tier a person picks (O661)
# The rift key the helper gives is of the highest tier the level OPENS (rift_config.lua `tiers` minLevel), and the game warns a solo player below
# the RECOMMENDED level of that tier (`warn.levels`: the guardian's biggest hit stays under 60 % of the pool from there). A level 700 character
# opens tier 8 and is told to be 760. A person reads the warning and takes a lower key; the bot does the same: the highest tier whose
# recommended level it has reached, tier 1 when none.
RIFT_WARN_LEVELS = (180, 230, 260, 420, 520, 640, 735, 760, 860, 990, 990, 990, 990, 1000, 1025)


def rift_tier_for(level):
    """-> the highest tier whose recommended solo level (RIFT_WARN_LEVELS) is at most `level`; 1 when the level is below all of them"""
    try:
        lv = int(level)
    except (TypeError, ValueError):
        return None
    tier = 1
    for t, need in enumerate(RIFT_WARN_LEVELS, 1):
        if lv >= need:
            tier = t
    return tier


def rift_key_command(level):
    """the helper command for the rift key: `rift key N` for the tier the level warning allows, the plain `rift key` when the level is unknown"""
    tier = rift_tier_for(level)
    return 'rift key' if tier is None else 'rift key %d' % tier


# ------------------------------------------------------------------------------------------------ a dungeon queue out of a fight (O661)
# O660 left closed_dungeon at 1 of 10: the queue refused 9 bots. The server's words (carried by the SKIP since O659) were "You cannot enter a
# dungeon while you are in a fight." (dungeons.lua: the run teleports from wherever the player stands, so a fight cannot be left by queueing; Chaos.inCombat:
# a pz lock, or the fight condition outside a protection zone). The bots come to the entrance straight from a hunt, a pocket or a trial. A person
# waits at the door until the fight is over and asks again; the bot does the same: the refusal is asked again every DUNGEON_CALM_GAP seconds until it
# says something else, at most DUNGEON_CALM_WAIT (the condition lasts 60 s).
DUNGEON_CALM_WAIT = 75.0
DUNGEON_CALM_GAP = 5.0
DUNGEON_CALM_TEMPLE = 10.0   # seconds of refusals before the bot walks back to the temple (a protection zone) and asks from there
IN_A_FIGHT = 'while you are in a fight'
IN_THE_BOX = 'from inside the dungeon'   # O662: dungeons.lua inBox: the entrance tile the helper's `enter dungeon` leaves the bot on


def queue_refusal(reply):
    """-> the server's refusal text of a dungeon queue answer ('' when the bot joined, or there is no answer)"""
    d = (reply or {}).get('data') if isinstance(reply, dict) else None
    if isinstance(d, dict) and d.get('joined') is False:
        return str(d.get('text') or d.get('why') or '')
    return ''


async def queue_dungeon_calm(io, r, data):
    """the dungeon queue request of the squad member `r`; a refusal because the bot is in a fight is asked again after a pause (the bot stands still).
    -> (reply, waited seconds)"""
    waited, at_temple = 0.0, False
    while True:
        reply = await (io.request('dungeons', 'queue', data, ['queue'], ANSWER) if r['lead']
                       else io.request_of(r['name'], 'dungeons', 'queue', data, ['queue'], ANSWER))
        # the queue answer is {id, joined: false}: the words come as the cancel message of the server (dungeons.lua), the last lines the bot read
        said = queue_refusal(reply) or (recent_text(io, 3) if isinstance(reply, dict) and (reply.get('data') or {}).get('joined') is False else '')
        if IN_THE_BOX in said and not at_temple and io.alive():   # O662: the helper put the bot inside the dungeon's own box: leave it, ask from the temple
            at_temple = True
            await walk_to_place(io, r, 'temple')
            continue
        if (IN_A_FIGHT not in said and IN_THE_BOX not in said) or waited >= DUNGEON_CALM_WAIT or not io.alive():
            return reply, waited
        if not at_temple and waited >= DUNGEON_CALM_TEMPLE:
            # the bot at the door goes on fighting what is near it (its rotation, the helper's target): the fight condition never runs out there. A person
            # steps back into the temple, where a fight does not count (Chaos.inCombat: a protection zone), and asks from there
            at_temple = True
            await walk_to_place(io, r, 'temple')
        await io.sleep(DUNGEON_CALM_GAP)
        waited += DUNGEON_CALM_GAP


# ------------------------------------------------------------------------------------------------ the pocket boss of the bot's own level (O661)
def pocket_unfit(pick, level):
    """O661: the SKIP text when the pocket the helper sorted first has a boss above the bot's level (`bl`: the level the boss is spawned with; the
    helper puts the bosses at or under the level first, so this means none fits), else None. A pocket of the raid category opens at level 150 whatever
    the boss: Ul'thazmor (level 2400) carried a level 600 bot out by a lethal hit within 10 s, the boss at 99 %"""
    try:
        bl, lv = int(pick.get('bl')), int(level)
    except (TypeError, ValueError, AttributeError):
        return None
    if bl > lv:
        return 'no pocket boss at or under level %d is open today (the lowest is %s, level %d): a person does not walk into it' % (lv, pick.get('name'), bl)
    return None


# ------------------------------------------------------------------------------------------------ the way to a bounty hunt (O661)
# O660: the contract's hunt is about 1300 tiles from the temple (`!tester bounty state`: mark at x 33007, y 33360, the temple at x 32957, y 32076): the
# engine's path search is bounded ("no path"), the bot walked 0 steps in 480 s and the loop had no jump. A hunt of the map is reached through the
# temple's great teleport, the hall and the hunt's own teleport (the levelling journey does exactly that). The bounty loop does the same now: when the
# guide's goal is far, the bot goes by the journey's legs to the hunt whose arrival is nearest to the goal (`!tester journey near X Y Z`, the hunts the
# level may enter), the helper's jump only as the journey's own counted fallback; a hunt no teleport leads to is a SKIP with the reason.
BOUNTY_NEAR = 150          # tiles: a goal farther than this is no walk on foot (the engine path search is bounded)
BOUNTY_TRAVEL_BUDGET = 240.0   # seconds the legs to the hunt may take
BOUNTY_TRAVEL_MAX = 120    # tiles from the hunt's arrival (or a waypoint) to the goal that are walked on foot (O662: 25 before; the engine path search covers BOUNTY_NEAR)


def bounty_far(pos, goal):
    """True when the goal is too far for a walk on foot (the larger axis, or another floor with a long way: > BOUNTY_NEAR)"""
    if not (isinstance(pos, dict) and isinstance(goal, dict)):
        return False
    try:
        return max(abs(int(pos['x']) - int(goal['x'])), abs(int(pos['y']) - int(goal['y']))) > BOUNTY_NEAR
    except (KeyError, TypeError, ValueError):
        return False


def travel_command(goal):
    """-> `journey near X Y Z` for the goal {x, y, z}"""
    return 'journey near %d %d %d' % (int(goal['x']), int(goal['y']), int(goal['z']))


class _Clocked:
    """an io with a clock (`now`), for the journey's legs inside a check: everything else is the check's own io"""

    def __init__(self, io):
        self._io = io

    def now(self):
        return time.monotonic()

    def __getattr__(self, name):
        return getattr(self._io, name)


async def bounty_travel_leg(io, r, goal, trace, fallbacks):
    """the journey's legs from where the bot stands to the hunt nearest to `goal`: the temple first (on foot, the helper's teleport is a counted
    fallback), then the temple teleport, the hall and the hunt's teleport. Sets trace['travel'] to 'foot' (arrived) or 'no way' (trace['no_way'] says why)
    -> seconds spent"""
    import tester_journey as TJ   # lazily: tester_journey imports this module
    t0 = time.monotonic()
    cio = _Clocked(io)
    near = (int(goal['x']), int(goal['y']), int(goal['z']))

    class Travel(TJ.Journey):
        async def look(self, io_):
            s = await io_.helper(travel_command(goal), 'journey', TJ.ANSWER)
            if not isinstance(s, dict) or s.get('err') or TJ.pos_of(s.get('pos')) is None:
                self.misses += 1
                if self.misses >= TJ.MISSES:
                    self.note('no answer of the helper to `journey near`: %s' % ((s or {}).get('err', 'none') if isinstance(s, dict) else 'none'))
                    return False
                await io_.sleep(TJ.LOOK)
                return None
            self.misses = 0
            now = io_.now()
            self.seen(now)
            self.arrive(s, now)
            return s

    j = Travel(r['name'], 'bounty', int(trace.get('level') or 0))
    trace['travel'] = None
    while io.alive() and time.monotonic() - t0 < BOUNTY_TRAVEL_BUDGET:
        s = await j.look(cio)
        if s is False:
            trace['travel'], trace['no_way'] = 'no way', 'the helper gave no answer to `journey near` (an old helper file)'
            break
        if s is None:
            continue
        pick = s.get('pick') if isinstance(s.get('pick'), dict) else None
        if pick is None or not pick.get('t'):
            trace['travel'], trace['no_way'] = 'no way', 'no hunt of the teleport room is open to level %s' % trace.get('level')
            break
        arrival = pick.get('a')
        if isinstance(arrival, dict) and max(abs(arrival['x'] - near[0]), abs(arrival['y'] - near[1])) > BOUNTY_TRAVEL_MAX and not j.hunt:
            trace['travel'], trace['no_way'] = 'no way', 'no hunt teleport leads to (%d, %d): the nearest, %s, arrives %d tiles away' % (
                near[0], near[1], pick.get('n'), max(abs(arrival['x'] - near[0]), abs(arrival['y'] - near[1])))
            break
        if s.get('zone') == 'other' and j.hunt:
            trace['travel'] = 'foot'
            break
        if s.get('zone') == 'other' and not j.hunt:
            # standing somewhere else already (a street, a hunt): the way to the temple first, as a person does
            how, _got, note = await walk_to_place(io, r, 'temple')
            if note:
                fallbacks.append(note)
            if how not in ('foot', 'helper'):
                trace['travel'], trace['no_way'] = 'no way', 'no way to the temple: %s' % how[:60]
                break
            continue
        await j.act(cio, s)
    if trace.get('travel') is None:
        trace['travel'], trace['no_way'] = 'no way', 'the legs to the hunt took more than %d s' % int(BOUNTY_TRAVEL_BUDGET)
    trace['steps'] = trace.get('steps', 0) + j.steps
    for f in j.fallbacks:
        fallbacks.append(f)
    return time.monotonic() - t0


async def bounty_near_row(io, a):
    """O661: of the hunt contracts a board lists (`candidates`, each with the mark of the hunt that lists its monster), the one whose mark is nearest to
    the arrival of a hunt teleport the bot's level may enter (`journey near X Y Z` answers that hunt and its arrival): a person takes the contract he can
    walk to. -> (row, None) with row['arrival'] the tiles from the arrival to the mark, or (None, text) when no mark is within BOUNTY_TRAVEL_MAX of an
    arrival (the text names the nearest)"""
    best, near_text, seen = None, None, 0
    for c in a.get('candidates') or []:
        m = c.get('mark') if isinstance(c, dict) else None
        if not (isinstance(m, dict) and all(isinstance(m.get(k), int) for k in ('x', 'y', 'z'))):
            continue
        got = await io.helper(travel_command(m), 'journey', ANSWER)
        pick = got.get('pick') if isinstance(got, dict) else None
        arr = pick.get('a') if isinstance(pick, dict) else None
        if not isinstance(arr, dict):
            wp = waypoint_for(m)   # O662: no hunt teleport is open to the level: the waypoint may still lead there
            if wp is not None and wp[4] <= BOUNTY_TRAVEL_MAX and (best is None or wp[4] < best['arrival']):
                best = dict(c, arrival=wp[4], via='waypoint')
            continue
        seen += 1
        d = max(abs(arr['x'] - m['x']), abs(arr['y'] - m['y'])) + (1000 if arr.get('z') != m['z'] else 0)
        via, town = 'teleport', '%s arrives' % pick.get('n')
        wp = waypoint_for(m)   # O662: the waypoint portal of a town near the mark, the other way a person travels
        if wp is not None and wp[4] < d:
            d, via, town = wp[4], 'waypoint', 'the waypoint of %s is' % wp[0]
        if near_text is None or d < near_text[0]:
            near_text = (d, c.get('name'), town)
        if d <= BOUNTY_TRAVEL_MAX and (best is None or d < best['arrival']):
            best = dict(c, arrival=d, via=via)
    if best is not None:
        return best, None
    if not seen:
        return None, 'no hunt teleport is open to level %s, or an old helper file' % a.get('level')
    return None, 'none of the %d hunt contract(s) has a hunt a teleport leads to (the nearest: %s, %s %d tiles from its hunt)' % (
        seen, near_text[1], near_text[2], near_text[0])


# ------------------------------------------------------------------------------------------------ the weapon and the tree of the bot's level (O662)
# O661 left the bots with the kit weapon: the pocket boss lost about 0.1 % a second and Ember Descent room 1 killed them. A player of the level
# carries a weapon of the level band; the Gambler (Mordecai Ashwager, from level 40) sells exactly that: the stock window lists only what the
# class and the level may wear (the base of the highest level band, an item level of the gate of the level). So the gear-up buys the best weapon
# of the stock for the gold of the bank (the TEST ONLY gold top-up of O658 is the only grant, never an item: `gold_enough`), drags it onto the weapon
# hand like any piece, and the old weapon goes to the bag. Whatever is left of the passive points after the Defense build goes on the damage build.
GEAR_WEAPON_CAP = 6000000      # gold for one weapon (a piece costs at most GEAR_PIECE_CAP; the weapon is the one piece that decides the damage)
WEAPON_TRIES = (6, 6, 5)       # the slots a weapon is dragged to, in turn, until it is in a hand (6 CONST_SLOT_LEFT, 5 CONST_SLOT_RIGHT)
HAND_SLOT = 6                  # CONST_SLOT_LEFT: the weapon hand (the kit weapon sits there; a bow too, the quiver in the other hand)
TREE_GAP = 1.3                 # seconds between two Auto build requests (passive_builds.lua rateMs 1000: the next one is refused "Too fast")
TREE_REST = 'focus_damage'     # the build that takes what the Defense build left (a build is cut to the points the character owns)


def hand_weapon(hands):
    """the worn weapon row of the `hands` of `!tester found` (the one in the weapon hand), or None"""
    worn = [w for w in (hands or {}).get('worn') or [] if isinstance(w, dict)]
    return next((w for w in worn if w.get('s') == HAND_SLOT), None) or (worn[0] if worn else None)


def weapon_pick(rows, worn_il, cap=GEAR_WEAPON_CAP, fits=None, power=None, worn_power=None):
    """from the Gambler's stock the weapon to buy: the unsold 'Weapon' row of the highest item level above the worn weapon's, under `cap` gold
    (the cheaper on a tie); None when none is better. The window lists only what the class and the level may wear; `fits` (O663: equip_fitter) is
    the bot's own second look at that rule, so a weapon the class may not wear is never paid for. O665: `power(row)` and `worn_power` (weapon_power_fn)
    rank by what the class's spells read (the attack plus the element damage, the wand's damage), the item level only for a row whose power is not known"""
    cands = [e for e in rows or [] if isinstance(e, dict) and not e.get('sold') and e.get('sn') == 'Weapon'
             and 0 < int(e.get('p') or 0) <= cap and weapon_better(e, worn_il, power, worn_power, 'l') and (fits is None or fits(e))]
    cands.sort(key=lambda e: (-(power(e) or 0) if power is not None else 0, -int(e.get('l') or 0), int(e['p']), int(e.get('i') or 0)))
    return cands[0] if cands else None


def weapon_in_bag(hands, item_id):
    """the backpack weapon row of `hands` with the server item id `item_id` (the best score when several), or None"""
    rows = [w for w in (hands or {}).get('bag') or [] if isinstance(w, dict) and w.get('id') == item_id]
    rows.sort(key=lambda w: -int(w.get('sc') or 0))
    return rows[0] if rows else None


def weapon_worn_text(before, after, row):
    """(worn, text): did the weapon move into the hand; `before` / `after` the worn weapon rows"""
    if isinstance(after, dict) and after.get('id') == row.get('id') and (before or {}).get('id') != row.get('id'):
        return True, 'wore a weapon (item level %s over %s)' % (row.get('l'), (before or {}).get('il', 0))
    return False, 'the weapon stayed in the bag (a level, class or two-handed rule: not a fault)'


def weapon_held(hands, worn_il, skip=(), fits=None, power=None, worn_power=None):
    """the best weapon the backpack holds already (an earlier login's purchase, a drop) that is above the worn weapon's item level, or None; `skip`
    holds the (id, index) of rows already tried; `fits` (O663) leaves out a weapon the class or the level may not wear; `power` / `worn_power` (O665)
    judge by what the class's spells read, as `weapon_pick` does"""
    rows = [w for w in (hands or {}).get('bag') or [] if isinstance(w, dict) and weapon_better(w, worn_il, power, worn_power, 'il') and (w.get('id'), w.get('i')) not in skip
            and (fits is None or fits(w))]
    rows.sort(key=lambda w: (-(power(w) or 0) if power is not None else 0, -int(w.get('il') or 0), -int(w.get('sc') or 0), int(w.get('i') or 0)))
    return rows[0] if rows else None


def bag_container(after):
    """O983: the container id the backpack is open under, from `!tester found` (helper v70 `bagCid`: the engine's search, -1 open nowhere);
    an older helper says only `bagOpen` (container 0 or not): 0 / -1 then, None when it says neither"""
    if not isinstance(after, dict):
        return None
    cid = after.get('bagCid')
    if isinstance(cid, int) and not isinstance(cid, bool):
        return cid
    if after.get('bagOpen') is True:
        return 0
    if after.get('bagOpen') is False:
        return -1
    return None


def wear_fact(after, mine, cid):
    """O983: what the server held at a drag that did not move the weapon: where the backpack was open and what lay in the slot dragged from"""
    where = 'backpack not open' if cid is not None and cid < 0 else ('backpack open as container %d' % cid if cid is not None else 'backpack state unknown')
    rows = (((after or {}).get('hands') or {}).get('bag')) or []
    at = next((w for w in rows if isinstance(w, dict) and w.get('i') == mine.get('i')), None)
    held = ('slot %s held %s' % (mine.get('i'), at.get('id'))) if at else ('slot %s held no weapon' % mine.get('i'))
    return '%s, %s' % (where, held)


async def wear_weapon(io, g, mine, worn, row=None, room=True):
    """drags the backpack weapon `mine` onto a hand, again (and onto the other hand) when it did not move, after the backpack has a free slot for the
    weapon that is taken off (a full backpack answers "Sorry, not possible."). -> True when it is in a hand; the text goes in g['weapon'], a failure in g['notes'].
    O983: before every drag the bot reads `!tester found` again (the slot of the weapon after make_room, where the backpack is open) and drags from the
    container the backpack is open under; it opens the backpack only when it is open nowhere (the use of a backpack open under another id closes it).
    `room` False: no make_room (a story bot: `!tester bag` tops its potions up, a test grant its walk must not have)"""
    if room:
        await make_room(io, 'gear_up')
    row = row or mine
    ok, text, after, tried = False, '', None, []
    heard, facts = [], []   # O983: the server's lines of the 1.5 s after each drag, and what the server held at each refused drag
    bot = getattr(io, 'bot', None)
    pause = getattr(io, 'pause_rotation', None)
    name = getattr(bot, 'name', None)
    was = bool(getattr(bot, 'rotation_paused', False))
    if pause is not None and name:
        pause(name, True)   # O983: the rotation's attack spells in the temple answer "not permitted in a protection zone" and hid the drag's own answer
    quiet0 = getattr(bot, 'drag_quiet', False) if bot is not None else False
    if bot is not None:
        bot.drag_quiet = True   # O990: no mana potion or shield cast while the bot opens its backpack and drags (they took the engine's next action)
    try:
        for slot in WEAPON_TRIES:   # a person drags again when the weapon did not move: the same hand, later, then the other hand
            after, _ = await found_look(io)
            mine = weapon_in_bag((after or {}).get('hands'), mine.get('id')) or mine   # O983: the slot now, not the one before make_room
            cid = bag_container(after)
            n0 = getattr(bot, 'recent_n', None)   # before the open: its refusal is an answer too
            if cid is not None and cid < 0 and isinstance(after, dict) and after.get('bagClientId'):
                await io.open_bag(after['bagClientId'])   # open nowhere: the bot opens it as a person does, as container 0
                await io.sleep(1.0)
                again, _ = await found_look(io)
                if isinstance(again, dict):
                    after = again
                    mine = weapon_in_bag(after.get('hands'), mine.get('id')) or mine
                    cid = bag_container(after)
            if cid is not None and cid > 0:
                await io.wear(mine['i'], mine['cid'], slot, container=cid)
            else:
                await io.wear(mine['i'], mine['cid'], slot)
            await io.sleep(1.5)
            heard.extend(wear_answers(bot, n0))
            seen, _ = await found_look(io)
            in_hand = next((w for w in ((seen or {}).get('hands') or {}).get('worn') or [] if isinstance(w, dict) and w.get('id') == mine.get('id')), None)
            ok, text = weapon_worn_text(worn, in_hand, dict(row, id=mine.get('id'), l=mine.get('il', row.get('l'))))
            tried.append(slot)
            if ok:
                break
            facts.append(wear_fact(after, mine, cid))
    finally:
        if pause is not None and name:
            pause(name, was)
        if bot is not None:
            bot.drag_quiet = quiet0
    if ok:
        g['weapon'] = text
        g['worn'] += 1
        g['pieces'].append('a weapon')
        if len(tried) > 1:
            g['notes'].append('the weapon moved at try %d (slot %s)' % (len(tried), tried[-1]))
        return True
    said = ' | '.join(dict.fromkeys(l[:60] for l in heard))   # O983: what the server answered the drags, each line once
    g['notes'].append('weapon %s not worn after %d tries (%s; %s)' % (mine.get('id'), len(tried), said or 'no word from the server',
                                                                    ' / '.join(dict.fromkeys(facts)) or 'no fact'))
    return False


# O983: lines that are no answer to a drag: the helper's own, the bot's spells and potions and their refusals (live run 7: "This action is
# not permitted in a protection zone." of the rotation in the temple was read as the reason the weapon was not worn)
WEAR_NOISE = ('[tester-helper]', '{', 'You gained', 'You were healed', 'You are exhausted', 'This action is not permitted in a protection zone',
              'You need a target', 'You lose', 'You deal', 'You heal')


def wear_answers(bot, n0):
    """the server's text lines that came since the bot's line count `n0` (bot.recent_n), without WEAR_NOISE. O983 (live run 8): only a sentence
    is an answer ("Sorry, not possible."); a bare name of a creature or an NPC that came into view in the temple ("Tester Aaa", "Mordecai
    Ashwager", "Roulette") is not"""
    recent = list(getattr(bot, 'recent', None) or [])
    if n0 is None:
        return []
    new = min(max(0, int(getattr(bot, 'recent_n', 0) or 0) - n0), len(recent))
    return [str(l) for l in (recent[-new:] if new else []) if not str(l).startswith(WEAR_NOISE) and str(l).rstrip().endswith(('.', '!', '?'))
            and ' ' in str(l).strip()]


async def gear_weapon(io, name, g, found, level):
    """a weapon of the bot's class and level band: the best one the backpack holds above the worn one, else the best of the Gambler's stock for the
    gold of the bank, worn at once. The text goes in g['weapon'], a bought piece in g['bought'], what could not be done in g['notes']. Nothing is
    bought when the hand holds the best weapon there is for the bot"""
    hands = (found or {}).get('hands') if isinstance(found, dict) else None
    if not isinstance(hands, dict):
        return   # a helper file of before O662 reads no weapons: the kit weapon stays (the report's gear-up line has no weapon text)
    worn = hand_weapon(hands)
    have = int((worn or {}).get('il') or 0)
    fit = equip_fitter(io, g.get('cls'), level)   # O663: only a weapon the class and the level may wear is worn or bought
    power = weapon_power_fn(io, g.get('cls'))     # O665: what the class's spells read (the attack plus the element damage, the wand's damage), None: item level
    worn_power = power(worn) if power is not None and worn else None
    if g.get('rift_combat'):
        if power is None:
            g['notes'].append('cannot verify weapon power for the class')
            return
        # The empty hand has no power. Keep the normal paid rerolls and caps, but never
        # buy a wrong-class or unknown weapon on the item-level fallback.
        allowed = fit
        fit = lambda row: allowed(row) and (power(row) or 0) > 0
        worn_power = worn_power or 0
    held = weapon_held(hands, have, fits=fit, power=power, worn_power=worn_power)
    if held is not None and await wear_weapon(io, g, held, worn):
        return
    if int(level or 0) < GAMBLE_MIN or not io.alive():
        return
    free = bag_free(await io.helper('bag', 'bag', HELPER_WAIT))   # O663: no crate is paid for when the backpack has no slot (it would go to the inbox)
    if free is not None and free < 1:
        g['notes'].append('no free backpack slot: a weapon bought now would go to the inbox')
        return
    npc = 'Mordecai Ashwager'
    why, falls = await chore_walk(io, name, npc)
    g['fallbacks'].extend(falls)
    if why:
        g['notes'].append('no walk to %s: %s' % (npc, why))
        return
    row = None
    try:
        reply = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(a, dict):
            g['notes'].append('no state in the Gambler window')
            return
        row = weapon_pick(a.get('items'), have, fits=fit, power=power, worn_power=worn_power)
        if row is None and a.get('reroll') is not None and int(a.get('gate') or 0) > have:   # O663: no weapon of the stock fits and the hand is under the gate of the level: a player pays for fresh crates
            fresh = await weapon_reroll(io, g, a)
            if fresh is not None:
                a = fresh
                row = weapon_pick(a.get('items'), have, fits=fit, power=power, worn_power=worn_power)
        while row is None and power is not None and TW is not None and TW.power_short(worn_power, level, g.get('cls')) and a.get('reroll') is not None \
                and POWER_REROLLS.get(name, 0) < POWER_REROLL_MAX:   # O665: the hand is under half of what a set weapon of the level gives and the stock has none
            POWER_REROLLS[name] = POWER_REROLLS.get(name, 0) + 1
            fresh = await weapon_reroll(io, g, a)
            if fresh is None:
                break
            a = fresh
            row = weapon_pick(a.get('items'), have, fits=fit, power=power, worn_power=worn_power)
        if row is None:
            mine = [e for e in a.get('items') or [] if isinstance(e, dict) and e.get('sn') == 'Weapon']
            g['weapon'] = 'no better weapon in the Gambler\'s stock (%d weapon row(s), worn item level %d%s)' % (len(mine), have, weapon_rejects(mine, have, fit, power=power, worn_power=worn_power) + weapon_power_text(worn_power))
            return
        if not await gold_enough(io, g, int(row['p']) + GEAR_RESERVE, 'a weapon of the Gambler'):
            row = None
            return
        await io.sleep(GAMBLE_GAP)
        bought = await io.request('gamble', 'buy', {'i': row['i'], 'w': a.get('w'), 'id': row.get('id')}, ('state', 'result'), ANSWER)
        await io.sleep(1.0)
        again = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        b = (again or {}).get('data') if isinstance(again, dict) else None
        now = next((e for e in (b or {}).get('items') or [] if e.get('i') == row.get('i')), None) if isinstance(b, dict) else None
        if not (now is not None and now.get('sold')):
            g['notes'].append('the weapon of the Gambler was not sold (%s)' % gamble_refusal(bought, b))
            row = None
            return
        g['bought'].append('a weapon (item level %s%s) for %d gold' % (row.get('l'), weapon_power_text(power(row) if power is not None else None, ', power '), int(row['p'])))
    finally:
        await io.request('gamble', 'close', {}, [], ANSWER)
    if row is None or not io.alive():
        return
    seen, why = await found_look(io)
    mine = weapon_in_bag((seen or {}).get('hands'), row.get('id')) if seen else None
    if mine is None:
        g['notes'].append('the bought weapon is not in the backpack (%s)' % (why or 'it may lie in the inbox'))
        return
    await wear_weapon(io, g, mine, worn, row)


async def gear_tree_recommended(io, g, build):
    """O685: the Recommended build `build` of the class by the Auto build window's request: "Reset and apply" first (the bot accepts the price, TREE_RESET_COST),
    then "add" when the reset is refused (no gold). A tree that holds the build already answers "Nothing would change": done. -> True when the tree holds the
    build (nodes taken or nothing to change), False when both were refused (the caller takes the focus builds); the server's words go in g['tree']"""
    for mode, cost in (('reset', TREE_RESET_COST), ('add', 0)):
        ans = await io.request('passivetree', 'autobuildApply', {'build': build, 'mode': mode, 'cost': cost}, TREE_DONE, ANSWER)
        done, text = tree_build_text(ans, build)
        if done or 'Nothing would change' in text:
            g['tree'] = ('passive tree %s (%s): %s' % (build, mode, text.split(': ', 1)[-1])) if done else 'passive tree %s: already held' % build
            return True
        g['notes'].append('%s (%s)' % (text, mode))
        if io.alive():
            await io.sleep(TREE_GAP)
    return False


async def gear_tree_rest(io, g, build=TREE_REST):
    """what is left of the passive points after the Defense build: the damage build, mode add (free, nothing taken back, cut to the points owned).
    Nothing is asked when the Defense build said it needed more points than the character owns (there is nothing left)"""
    if 'need more points' in str(g.get('tree') or ''):
        return False
    await io.sleep(TREE_GAP)
    ans = await io.request('passivetree', 'autobuildApply', {'build': build, 'mode': 'add', 'cost': 0}, TREE_DONE, ANSWER)
    done, text = tree_build_text(ans, build)
    g['tree_rest'] = text if done else None
    if not done and 'Nothing would change' not in text and 'no answer' not in text:
        g['notes'].append(text)
    return done


# ------------------------------------------------------------------------------------------------ a retreat scenario (O662)
# The raid's Leave button and the Town Portal refusal inside a dungeon are the answers to a SECOND retreat of one loop. A bot with a weapon now
# lives through the loops, so no live run reached a second retreat. `testers.py run --retreat-at N` is the scenario that forces it: the bots
# retreat under N percent health instead of 30 (a timid player), so the second retreat comes at the first hits and the way home is asked.
RETREAT_AT_RUN = [None]


def retreat_at():
    """the percent health a bot retreats under: RETREAT_AT, or the scenario's `--retreat-at`"""
    return RETREAT_AT_RUN[0] if RETREAT_AT_RUN[0] is not None else RETREAT_AT


def set_retreat_at(value):
    RETREAT_AT_RUN[0] = int(value) if value else None


# ------------------------------------------------------------------------------------------------ the way to a hunt no teleport reaches (O662)
# O661: the marks of the bounty hunts were 47 and 584 tiles from the arrival of the nearest hunt teleport, so the bounty walk was a SKIP. A person
# has more ways than the hunt teleports: the last leg on foot (the engine path search covers 150 tiles: a mark within BOUNTY_TRAVEL_MAX of an
# arrival is walked, not skipped), and the waypoint portals of the 18 towns (every waypoint is open for everyone, waypoints_config.lua
# unlockAll): the portal beside the temple opens the window of the base script (customs/waypoints/waypoint.lua: modal 5000, a choice per town,
# button 110 Select), the town is picked, the walk goes on from there. The table is the base script's own (the base tree is not in git: the live
# run checks it, a bot that arrives elsewhere says so). A hunt no way leads to within the cap is a SKIP with the three distances.
WAYPOINTS = (
    ('Mirewake', 32954, 32074, 7), ('Cinderhold', 32372, 32233, 7), ('Anvildeep', 32654, 31923, 11), ('Thornmere', 32358, 31783, 7),
    ('Gloamroot', 32715, 31631, 7), ('Kindle Isle', 32096, 32219, 6), ('Saltgrave', 32319, 32824, 7), ('Fevergate', 32591, 32746, 7),
    ('Dunescar', 33197, 32846, 8), ('Scorchveil', 33211, 32451, 1), ('Bellwatch', 33216, 31816, 8), ('Rimeholt', 32214, 31131, 7),
    ('Hollowspire', 32788, 31265, 7), ('Slagdelve', 33028, 31522, 11), ('Ashstrand', 33449, 31322, 9), ('Nightwrack', 33519, 32367, 7),
    ('Brassgate', 33597, 31893, 6), ('Wyrmscar', 33656, 31663, 8),
)
WAYPOINT_MODAL = 5000     # the base script's window id
WAYPOINT_SELECT = 110     # its Select button
WAYPOINT_BESIDE = 40      # tiles: a waypoint portal this near the bot is the one beside its temple (each town's portal stands next to its temple)
WAYPOINT_WAIT = 3.0       # seconds the window may take to open after the step onto the portal
WAYPOINT_TRIES = 5        # steps onto the portal (a bot that stands on it blocks it for the others)


def waypoint_for(mark):
    """the waypoint town nearest to a mark {x, y, z}: (name, x, y, z, tiles, list index of the base script, 1 based), or None. Another floor does
    not count (a waypoint is on the ground of its town: a cave floor of the mark is a walk down from there, not a short one)"""
    if not (isinstance(mark, dict) and all(isinstance(mark.get(k), int) for k in ('x', 'y', 'z'))):
        return None
    best = None
    for i, (n, x, y, z) in enumerate(WAYPOINTS, 1):
        if z != mark['z']:
            continue
        d = max(abs(x - mark['x']), abs(y - mark['y']))
        if best is None or d < best[4]:
            best = (n, x, y, z, d, i)
    return best


def waypoint_beside(pos):
    """the waypoint (name, x, y, z) whose portal stands within WAYPOINT_BESIDE tiles of `pos` on the same floor (the nearest), or None"""
    if not (isinstance(pos, dict) and all(isinstance(pos.get(k), int) for k in ('x', 'y', 'z'))):
        return None
    best = None
    for n, x, y, z in WAYPOINTS:
        d = max(abs(x - pos['x']), abs(y - pos['y']))
        if z == pos['z'] and d <= WAYPOINT_BESIDE and (best is None or d < best[4]):
            best = (n, x, y, z, d)
    return best


def waypoint_choice(window, town):
    """the choice id of the town in the waypoint window dict of parse_modal ((id, text) choices), or None"""
    for cid, text in (window or {}).get('choices') or []:
        if str(text).strip().lower() == str(town).strip().lower():
            return cid
    return None


async def bounty_waypoint_leg(io, r, goal, trace, fallbacks):
    """the waypoint leg: the temple, the portal beside it (on foot, the engine path), the window, the town nearest to the goal, a look at where the
    bot stands. Sets trace['travel'] to 'foot' (arrived) or 'no way' (trace['no_way'] says why). -> seconds spent"""
    t0 = time.monotonic()
    wp = waypoint_for(goal)
    trace['travel'] = None
    if wp is None:
        trace['travel'], trace['no_way'] = 'no way', 'no waypoint on the floor of the goal'
        return time.monotonic() - t0
    how, _got, note = await walk_to_place(io, r, 'temple')
    if note:
        fallbacks.append(note)
    if how not in ('foot', 'helper'):
        trace['travel'], trace['no_way'] = 'no way', 'no way to the temple: %s' % how[:60]
        return time.monotonic() - t0
    await io.sleep(SETTLE)   # the helper's teleport to the temple (when the bot stood on another floor) is settled before the path is asked
    here = await io.helper('bounty state', 'bounty', ANSWER)
    home = waypoint_beside((here or {}).get('pos') if isinstance(here, dict) else None)   # the portal of the bot's own town, beside its temple
    if home is None:
        trace['travel'], trace['no_way'] = 'no way', 'no waypoint portal beside the temple the bot stands at (%s)' % (
            '%s,%s,%s' % tuple((here or {}).get('pos', {}).get(k) for k in 'xyz') if isinstance(here, dict) and isinstance((here or {}).get('pos'), dict) else 'no position')
        return time.monotonic() - t0
    if home[0] == wp[0]:
        trace['travel'] = 'foot'   # the temple of the bot's town is the town the hunt is nearest to: no portal needed
        return time.monotonic() - t0
    how, got = await walk_by_path(io, r, 'path pos %d %d %d' % home[1:4], 'path', 0)
    if how != 'foot' and (got or {}).get('err') and 'floor' in str((got or {}).get('err')):
        await io.sleep(SETTLE)
        how, got = await walk_by_path(io, r, 'path pos %d %d %d' % home[1:4], 'path', 0)
    if how != 'foot':
        trace['travel'], trace['no_way'] = 'no way', 'the walk to the waypoint of %s did not arrive: %s' % (home[0], str((got or {}).get('err') or how)[:60])
        return time.monotonic() - t0
    dest = {'x': home[1], 'y': home[2], 'z': home[3]}
    win = None
    for _ in range(WAYPOINT_TRIES):   # the portal is one tile: another bot may stand on it, the step is tried again after a pause
        a = await io.helper('bounty state', 'bounty', ANSWER)
        pos = (a or {}).get('pos') if isinstance(a, dict) else None
        if isinstance(pos, dict) and (pos.get('x'), pos.get('y')) != (dest['x'], dest['y']):
            for step in raid_plan(pos, dest, 1):   # the path answer says `here` one tile short: the last step is onto the portal, which opens the window
                await raid_walk(io, r, step)
            await io.sleep(1.0)
        end = time.monotonic() + WAYPOINT_WAIT
        while win is None and time.monotonic() < end and io.alive():
            win = next((w for w in reversed(list(getattr(getattr(io, 'bot', None), 'modals', []) or [])) if w.get('id') == WAYPOINT_MODAL), None)
            if win is None:
                await io.sleep(0.3)
        if win is not None or not io.alive():
            break
        await io.sleep(2.0)
    if win is None:
        trace['travel'], trace['no_way'] = 'no way', 'the portal of %s opened no window' % home[0]
        return time.monotonic() - t0
    choice = waypoint_choice(win, wp[0])
    if choice is None:
        trace['travel'], trace['no_way'] = 'no way', 'the waypoint window lists no %s' % wp[0]
        return time.monotonic() - t0
    await io.modal_answer(WAYPOINT_MODAL, WAYPOINT_SELECT, choice, 2.0)
    await io.sleep(1.5)
    a = await io.helper('bounty state', 'bounty', ANSWER)
    pos = (a or {}).get('pos') if isinstance(a, dict) else None
    if isinstance(pos, dict) and pos.get('z') == wp[3] and max(abs(pos['x'] - wp[1]), abs(pos['y'] - wp[2])) <= 6:
        trace['travel'] = 'foot'
        trace.setdefault('waypoints', []).append('%s -> %s' % (home[0], wp[0]))
    else:
        trace['travel'], trace['no_way'] = 'no way', 'the waypoint window did not take the bot to %s (it stands at %s)' % (
            wp[0], '%s,%s,%s' % (pos.get('x'), pos.get('y'), pos.get('z')) if isinstance(pos, dict) else 'an unknown place')
    return time.monotonic() - t0


async def bounty_travel(io, r, goal, trace, fallbacks):
    """the legs to a far hunt: by a waypoint when the contract was picked for one (trace['via']), else by the journey's legs"""
    if trace.get('via') == 'waypoint':
        return await bounty_waypoint_leg(io, r, goal, trace, fallbacks)
    return await bounty_travel_leg(io, r, goal, trace, fallbacks)


# ---- the bot's damage a second at the pocket boss (O662): the boss's health lost between the first and the last look, over the seconds between them
def pocket_dps(t):
    """-> (damage a second, seconds, health lost) of the pocket fight from the trace's health looks (`series` percent, `series_t` clock, `boss_max`
    the boss's health), or None when the boss did not lose health or the helper gave no maximum. Healing is not seen: it is a lower bound"""
    s, ts, mx = t.get('series') or [], t.get('series_t') or [], t.get('boss_max')
    if not mx or len(s) < 2 or len(ts) != len(s):
        return None
    ab = t.get('series_abs') or []
    if len(ab) == len(s):
        s, mx = ab, 100.0   # exact health: `lost` below is then the health itself
    top = max(range(len(s)), key=lambda i: (s[i], -i))
    low = min(range(top, len(s)), key=lambda i: (s[i], i))
    secs = ts[low] - ts[top]
    lost = (s[top] - s[low]) * mx / 100.0
    if secs < 5.0 or lost <= 0:
        return None
    return lost / secs, secs, lost


def pocket_dps_text(t):
    d = pocket_dps(t)
    return '' if d is None else ' [bot damage about %d a second: %d health in %d s]' % (round(d[0]), round(d[2]), round(d[1]))


# ------------------------------------------------------------------------------------------------ the weapon the class's spells read (O665)
# The pick below went by item level. A weapon spell reads the attack of the weapon in the hand (a melee weapon's element damage too since O679; a caster's, the
# wand's damage), and the melee sets from level 600 to 999 are mostly element (tester_weapons.py), so the bot ranks by that number where it knows it (items.xml and weapons.xml of the server)
# and by item level where it does not (a fist class, an item the files do not list).
try:
    import tester_weapons as TW
except ImportError:   # the tests of other tools load this file alone
    TW = None
WEAPON_STATS = [None]     # {item id: stats} of tester_weapons.load_weapon_stats (set_weapon_stats); None: no files, item level only
POWER_REROLL_MAX = 2      # fresh crates a bot pays for in one run to find a weapon its spells can use (the price of each is the window's own)
POWER_REROLLS = {}        # bot name -> rerolls paid for that reason in this run


def set_weapon_stats(stats):
    WEAPON_STATS[0] = stats


def weapon_numbers(io):
    """{item id: its numbers} of the server's weapon files (tester_weapons.load_weapon_stats), {} without them"""
    getter = getattr(io, 'weapon_stats', None)
    return (getter() if callable(getter) else None) or WEAPON_STATS[0] or {}


def weapon_power_fn(io, cls):
    """the function that says what a weapon row is worth to the class's spells (None for a row it cannot tell), or None when the bot has no weapon files
    or the class has no rule: the pick then goes by item level as before O665"""
    stats = None
    getter = getattr(io, 'weapon_stats', None)
    if callable(getter):
        stats = getter()
    stats = stats or WEAPON_STATS[0]
    if not stats or TW is None or cls not in TW.WEAPON_KIND:
        return None
    return lambda row: TW.weapon_power(stats, row.get('id'), cls, row.get('atk'))


def weapon_better(row, worn_il, power, worn_power, il_key):
    """True when the row is a better weapon than the one in the hand: by power when both are known (TW.WEAPON_MARGIN over it), else by item level
    (`il_key`: 'l' for a row of the Gambler, 'il' for a row of the backpack)"""
    if power is not None and TW is not None:
        verdict = TW.weapon_beats(power(row), worn_power)
        if verdict is not None:
            return verdict
    return int(row.get(il_key) or 0) > int(worn_il or 0)


def weapon_leftover(row, have, power, worn_power):
    """True when a weapon of the backpack is no use next to the worn one: not stronger by power where both are known (a weapon that is stronger is
    kept), else under the worn item level (the rule of O663)"""
    if power is not None and TW is not None:
        verdict = TW.weapon_beats(power(row), worn_power)
        if verdict is not None:
            return not verdict
    return int(row.get('il') or 0) < have


def weapon_power_text(value, prefix='; worn power '):
    """', power 85' style text of a weapon power, '' when it is not known"""
    return '' if value is None else '%s%d' % (prefix, round(value))


# ------------------------------------------------------------------------------------------------ the weapon the class can wear (O663)
# O662: "the melee bots deal 5 % of the median" and "unworn weapons pile up in the bag". The bag held kit weapons that a better one had replaced, the
# junk swords of the loot ("sickle" four times in a Deadeye's bag), drops above the level (a Samurai of 1,340 with two axes of level 1,750) and
# purchases that went to the inbox because the backpack was full. The server holds a rule for every weapon: data/lib/chaos_equip_rules.lua (the
# install step equiprules, the same table the tooltip names the classes from): the level and the class list of each item id. The bot reads it and
# a weapon the class or the level may not wear is never bought, never tried on, and leaves the backpack (dropped on the floor, as a player clears
# a bag: `Bot.drop`). The Gambler's window already filters by class and level when it opens; the bot's own look is the second guard (a stale
# window of before a death, a row the bot's level has fallen under).
WEAPON_DROPS = 3          # weapons dropped in one gear-up (a player drops a few things, not the whole bag)
EQUIP_RULES = [None]      # the parsed rules of the server (set_equip_rules); None: no file, every weapon fits


def parse_equip_rules(text):
    """{'sets': [[class names]], 'rule': {item id: (level, set index)}} of the text of data/lib/chaos_equip_rules.lua (set index 0: every class, else
    1-based into `sets`); None when the text holds neither table"""
    head, _, rest = str(text or '').partition('rules = {')
    if not rest or 'sets = {' not in head:
        return None
    sets = []
    for line in head.split('sets = {', 1)[1].splitlines():
        names = re.findall(r'"([^"]+)"', line)
        if names:
            sets.append(names)
    rule = {int(i): (int(lv), int(si)) for i, lv, si in re.findall(r'\[(\d+)\]\s*=\s*\{\s*(\d+)\s*,\s*(\d+)\s*\}', rest)}
    return {'sets': sets, 'rule': rule} if rule else None


def load_equip_rules(server_dir):
    """the parsed rules of `server_dir`/data/lib/chaos_equip_rules.lua, or None when the file is not there"""
    try:
        with open(os.path.join(server_dir, 'data', 'lib', 'chaos_equip_rules.lua'), encoding='latin-1') as f:
            return parse_equip_rules(f.read())
    except OSError:
        return None


def set_equip_rules(rules):
    EQUIP_RULES[0] = rules


def equip_fits(rules, item_id, cls, level):
    """True when the class at the level may wear the item, False when the rule says no (the level is higher, the class is not on the list), None
    when there is no rule for it (every class and level: a plain kit weapon, an item no file restricts)"""
    if not rules or item_id is None:
        return None
    r = (rules.get('rule') or {}).get(int(item_id))
    if r is None:
        return None
    lv, si = r
    if int(level or 0) < lv:
        return False
    if si > 0:
        sets = rules.get('sets') or []
        return bool(si <= len(sets) and cls in sets[si - 1])
    return True


def equip_fitter(io, cls, level):
    """the function the weapon rows go through: True unless the rule of the server says this class at this level may not wear the row's item"""
    rules = None
    getter = getattr(io, 'equip_rules', None)
    if callable(getter):
        rules = getter()
    rules = rules or EQUIP_RULES[0]
    return lambda row: equip_fits(rules, row.get('id'), cls, level) is not False


def weapon_leftovers(hands, worn, fits, cap=WEAPON_DROPS, power=None, worn_power=None):
    """the backpack weapon rows of `hands` that go: one the class or the level may not wear, or one that is no better than the weapon in the hand
    (the kit weapon a better one replaced, loot swords); the weakest first, at most `cap`. Nothing goes while the hand holds no weapon"""
    if worn is None:
        return []
    have = int(worn.get('il') or 0)
    rows = [w for w in (hands or {}).get('bag') or [] if isinstance(w, dict) and isinstance(w.get('i'), int) and w.get('cid')
            and (not fits(w) or weapon_leftover(w, have, power, worn_power))]
    rows.sort(key=lambda w: (int(w.get('il') or 0), int(w.get('i'))))
    return rows[:cap]


async def gear_weapon_tidy(io, g, level=0):
    """drops the weapons of the backpack the class cannot wear, or that the worn weapon has made useless (`weapon_leftovers`), on the floor of the
    bot's own tile like `Bot.drop` does for junk. The count goes in g['dropped_weapons'] and in the text of the gear-up"""
    drop = getattr(getattr(io, 'bot', None), 'drop', None)
    if drop is None or not io.alive():
        return 0
    found, _ = await found_look(io)
    hands = (found or {}).get('hands') if isinstance(found, dict) else None
    if not isinstance(hands, dict):
        return 0
    _power = weapon_power_fn(io, g.get('cls'))
    _worn = hand_weapon(hands)
    rows = weapon_leftovers(hands, _worn, equip_fitter(io, g.get('cls'), level), power=_power,
                            worn_power=_power(_worn) if _power is not None and _worn else None)
    if not rows:
        return 0
    bag = await io.helper('bag', 'bag', HELPER_WAIT)
    if not isinstance(bag, dict) or bag.get('err') or not isinstance(bag.get('pos'), dict):
        return 0
    gone = 0
    for row in sorted(rows, key=lambda w: -int(w['i'])):   # the highest slot first: the others keep their place
        if not io.alive():
            break
        if await drop({'i': row['i'], 'cid': row['cid'], 'id': row.get('id'), 'n': 1}, bag):
            gone += 1
    if gone:
        g['dropped_weapons'] = g.get('dropped_weapons', 0) + gone
    return gone


def weapon_rejects(rows, worn_il, fits, cap=GEAR_WEAPON_CAP, power=None, worn_power=None):
    """O663: why none of the Gambler's weapon rows was bought, in words: ', 2 sold, 1 over the gold cap, 2 the class or level may not wear, 1 not above
    the worn item level' (only the reasons that hold); '' when there is no row. A row counts under the first reason that holds"""
    n = {'sold': 0, 'dear': 0, 'unfit': 0, 'low': 0}
    unfit = []
    for e in rows or []:
        if not isinstance(e, dict):
            continue
        if e.get('sold'):
            n['sold'] += 1
        elif not 0 < int(e.get('p') or 0) <= cap:
            n['dear'] += 1
        elif fits is not None and not fits(e):
            n['unfit'] += 1
            unfit.append(str(e.get('id')))
        elif not weapon_better(e, worn_il, power, worn_power, 'l'):   # O665: by power where it is known
            n['low'] += 1
    words = (('sold', '%d sold'), ('dear', '%d over the gold cap'), ('unfit', '%d the class or level may not wear'),
             ('low', '%d not above the worn item level' if power is None or worn_power is None else '%d no stronger than the worn weapon'))
    parts = [w % n[k] for k, w in words if n[k]]
    if unfit:
        parts = [p + (' (item %s)' % ', '.join(unfit[:3]) if 'may not wear' in p else '') for p in parts]
    return (', ' + ', '.join(parts)) if parts else ''


async def weapon_reroll(io, g, a):
    """O663: the Gambler's reroll (fresh crates for gold, `reroll` of the window is the price, None when the stock has none left) when no weapon of the
    stock can be bought: the gold comes from the bank (the TEST ONLY top-up of the gear-up is the only grant). -> the new window state, or None"""
    price = int(a.get('reroll') or 0)
    if price <= 0 or not await gold_enough(io, g, price + GEAR_RESERVE, 'a reroll of the Gambler'):
        return None
    await io.sleep(GAMBLE_GAP)
    await io.request('gamble', 'reroll', {'w': a.get('w')}, ('result',), ANSWER)
    await io.sleep(1.0)
    again = await io.request('gamble', 'open', {}, ('state',), ANSWER)
    b = (again or {}).get('data') if isinstance(again, dict) else None
    if not (isinstance(b, dict) and b.get('items')):
        g['notes'].append('no state after the reroll of the Gambler')
        return None
    g['bought'].append('a reroll for %d gold' % price)
    return b

