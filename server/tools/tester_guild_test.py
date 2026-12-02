#!/usr/bin/env python3
"""Tests of tester_guild.py (O808, server/README.md "Bots in guilds and wars (O808)"): the numbers read from the server's configs, the guild
names, who founds and whom a leader invites, the rank rules, the run's guilds (found, invite, join, decline, leave, kick, ranks), the war
pairs and the declare rules, the fight targets (only enemy testers in the same PvP place, never a player), the kill verdict and the frag
book, the war's end and the surrender, the findings helpers, the needs, the guild lines, the SQL (exact keys, tester names only), the
report; then the wiring in testers.py on fake bots: a guild founded, the new login and the read-back, an invite answered, the guild
window against the bots' view, a guild line heard, a war declared, accepted, fought and given up, the staff map, the clean-up.

Run: python3 -I server/tools/tester_guild_test.py (standard library only; no server)."""
import asyncio
import os
import random
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', '..', 'tools', 'ci'))
import tester_guild as TG  # noqa: E402
import tester_social as SOC  # noqa: E402

try:
    import check_names as CN  # noqa: E402
except ImportError:   # the names check lives in tools/ci of the repository
    CN = None

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- the server's numbers
cfg = TG.rules()
eq(cfg['source'], 'guildwar_config.lua, guild_config.lua, guildboss_config.lua', 'the three configs are read')
w = cfg['war']
eq((w['rank'], w['stakeRank'], w['minLevel'], w['minMembers'], w['maxWars'], w['pairCooldownHours'], w['declareCooldown']),
   (2, 3, 50, 3, 3, 24, 60), 'guildwar_config.lua: ranks, level, members, wars, cooldowns')
eq((min(w['fragLimits']), min(w['durations'])), (10, 6), 'the smallest frag limit and the shortest war')
eq((w['kills']['minVictimLevel'], w['kills']['minLevelRatio'], w['kills']['sameVictimMinutes']), (100, 0.5, 30), 'the kill rules')
eq((cfg['bank']['minDeposit'], cfg['bank']['depositRank']), (1000, 1), 'guild_config.lua: the bank')
eq((cfg['hall']['origin'], cfg['hall']['columns'], cfg['hall']['stride'], cfg['hall']['maxSlots']), ((9216, 9216, 7), 8, 40, 64), 'the hall grid')
eq(cfg['boss']['minLevel'], 150, 'guildboss_config.lua: minLevel')
eq(TG.rules('/nonexistent')['source'], TG.STOCK['source'], 'no files: the stock numbers, named as such')

# ---------------------------------------------------------------- names, founders, invites
rng = random.Random(3)
n1 = TG.guild_name(rng, [])
ok(TG.is_run_guild(n1) and n1.startswith(TG.GUILD_MARK), 'a guild name of the run: "Tester Guild <word>"')
eq(TG.guild_name(rng, [TG.GUILD_MARK + x for x in TG.WORDS]), None, 'every word taken: none')
ok(not TG.is_run_guild('Tester Guild Alfa') and not TG.is_run_guild('Knights'), 'the closed checks\' guilds and a player guild are not the run\'s')
social = {'main': 'social', 'mix': {'social': 0.4}}
hunter = {'main': 'hunter', 'mix': {'social': 0.1}}
ok(TG.founder_score(social) > TG.founder_score(hunter), 'a social bot is more leader-minded')
eq([TG.founders_wanted(n, 0) for n in (3, 4, 8, 40)], [0, 1, 2, 4], 'one guild per 4 testers online, at most 4')
eq(TG.founders_wanted(8, 2), 0, 'two guilds already: none more for 8')
ok(TG.may_found(social, 0, 1) and not TG.may_found(social, 1, 1) and not TG.may_found(hunter, 0, 1), 'the most leader-minded founds')
cands = [{'name': 'Tester Ccc', 'level': 80, 'free': True}, {'name': 'Tester Ddd', 'level': 90, 'free': True},
         {'name': 'Tester Eee', 'level': 70, 'free': False}, {'name': 'Gandalf', 'level': 90, 'free': True}]
eq(TG.pick_invitee(cands, random.Random(1), friends=['Tester Ddd']), 'Tester Ddd', 'a friend of O804 first')
eq(TG.pick_invitee(cands, random.Random(1), met=['Tester Ccc']), 'Tester Ccc', 'then a tester it met')
eq(TG.pick_invitee([cands[2], cands[3]], random.Random(1)), None, 'a held tester and a player: never invited')
ok(sum(TG.wants_join(social, random.Random(i), True) for i in range(200)) > sum(TG.wants_join(hunter, random.Random(i)) for i in range(200)),
   'a social bot and a friend\'s invite: joins more often')

# ---------------------------------------------------------------- rank rules
ok(TG.can('invite', 2) and not TG.can('invite', 1), 'invite: leader or vice')
ok(TG.can('kick', 3, cfg, 2) and TG.can('kick', 2, cfg, 1) and not TG.can('kick', 2, cfg, 2), 'kick: only a lower rank')
ok(TG.can('promote', 3, cfg, 1) and not TG.can('promote', 2, cfg, 1), 'the leader names a vice')
ok(TG.can('leave', 1) and TG.can('leave', 2) and not TG.can('leave', 3), 'the leader does not leave')
ok(TG.can('declare', 2, cfg) and not TG.can('declare', 1, cfg) and not TG.can('stake', 2, cfg), 'declare by rank 2, a stake by rank 3')
ok(TG.can('deposit', 1, cfg) and not TG.can('withdraw', 2, cfg), 'deposit any member, withdraw the leader')

# ---------------------------------------------------------------- the run's guilds
st = TG.new_stats(cfg)
reg = TG.Guilds(st, random.Random(5), cfg)
gA = reg.founded('Tester Guild Brasa', 'Tester Aaa', 0.0)
eq((reg.rank_of('Tester Aaa'), reg.relog.get('Tester Aaa')), (3, 'founded Tester Guild Brasa'), 'the founder leads and logs in again')
ok(TG.SIZE[0] <= gA.goal <= TG.SIZE[1], 'the guild aims at 3 to 6 members')
ok(reg.invite('Tester Guild Brasa', 'Tester Bbb', 'Tester Aaa', 1.0) and not reg.invite('Tester Guild Brasa', 'Tester Bbb', 'Tester Aaa', 2.0),
   'one invite a tester')
eq(reg.invite_of('Tester Bbb', 2.0)[0], 'Tester Guild Brasa', 'the invite waits')
ok(reg.joined('Tester Bbb', 'Tester Guild Brasa', 3.0), 'B joins')
eq((reg.rank_of('Tester Bbb'), reg.relog.get('Tester Bbb')), (1, 'joined Tester Guild Brasa'), 'as a member, then a new login')
reg.invite('Tester Guild Brasa', 'Tester Ccc', 'Tester Aaa', 4.0)
eq(reg.invite_of('Tester Ccc', 4.0 + TG.INVITE_WAIT + 1), None, 'an invite that waited too long goes')
eq(st['guilds']['invites_expired'], 1, 'counted')
reg.invite('Tester Guild Brasa', 'Tester Ddd', 'Tester Aaa', 5.0)
reg.declined('Tester Ddd')
eq(st['guilds']['declined'], 1, 'a declined invite')
ok(reg.ranked('Tester Bbb', 2) and not reg.ranked('Tester Aaa', 2), 'B named vice; the leader keeps its rank')
eq(reg.relog['Tester Bbb'], 'rank vice', 'a new rank needs a new login')
ok(not reg.left('Tester Aaa') and reg.left('Tester Bbb', 'kick'), 'the leader does not leave; B is kicked')
eq((st['guilds']['kicks'], reg.guild_of('Tester Bbb')), (1, None), 'B is out')

# ---------------------------------------------------------------- war pairs and the declare rules
reg = TG.Guilds(TG.new_stats(cfg), random.Random(5), cfg)
reg.founded('Tester Guild Brasa', 'Tester Ann', 0.0)
reg.founded('Tester Guild Corvo', 'Tester Bob', 0.0)
reg.founded('Tester Guild Lobo', 'Tester Cam', 0.0)
for g, ms in (('Tester Guild Brasa', ('Tester Amy', 'Tester Ava')), ('Tester Guild Corvo', ('Tester Bea', 'Tester Bix')),
              ('Tester Guild Lobo', ('Tester Col', 'Tester Cid'))):
    for m in ms:
        reg.invite(g, m, 'x', 0.0)
        reg.joined(m, g, 0.0)
levels = {'Tester Ann': 100, 'Tester Amy': 100, 'Tester Ava': 100, 'Tester Bob': 110, 'Tester Bea': 90, 'Tester Bix': 120,
          'Tester Cam': 400, 'Tester Col': 400, 'Tester Cid': 400}
eq(TG.war_pairs(reg, levels, 0.0), [('Tester Guild Brasa', 'Tester Guild Corvo')], 'close strength only: Lobo is far stronger')
info = TG.declare_info(reg, 'Tester Guild Brasa', 'Tester Guild Corvo', 0.0, 3, 100)
eq(TG.declare_error(info, cfg), None, 'the leader of a guild of 3 may declare on a guild of 3')
eq(TG.declare_error(dict(info, rank=1), cfg), 'rank', 'a member may not')
eq(TG.declare_error(dict(info, targetMembers=2), cfg), 'members', 'a guild of 2 may not be declared on')
eq(TG.declare_error(dict(info, sinceLastDeclare=10), cfg), 'declare cooldown', 'the declare cooldown')
eq(TG.declare_error(dict(info, level=40), cfg), 'level', 'below the war level')
eq(TG.war_terms(cfg), {'fragLimit': 10, 'hours': 6, 'stake': 0}, 'the terms: smallest limit, shortest war, no stake')
war = reg.offered(7, 'Tester Guild Brasa', 'Tester Guild Corvo', 0.0, 10, 6)
ok(reg.busy_pair('Tester Guild Corvo', 'Tester Guild Brasa') and TG.war_pairs(reg, levels, 0.0) == [], 'an offer: the pair is busy')
ok(TG.WAR_SESSION[0] <= war.session <= TG.WAR_SESSION[1], 'a war lasts 8 to 20 minutes of the run')
ok(reg.accepted(7, 10.0, 10.0 + 6 * 3600) and reg.war_of('Tester Guild Corvo') is war, 'accepted: the war is on')

# ---------------------------------------------------------------- the fight
enemies = ['Tester Bob', 'Tester Bea', 'Tester Bix']
foes = [{'name': 'Tester Bea', 'x': 105, 'y': 100, 'z': 7, 'place': 'zone', 'tester': True},
        {'name': 'Tester Bob', 'x': 101, 'y': 100, 'z': 7, 'place': 'zone', 'tester': True},
        {'name': 'Tester Zed', 'x': 101, 'y': 101, 'z': 7, 'place': 'zone', 'tester': True},
        {'name': 'Gandalf', 'x': 100, 'y': 101, 'z': 7, 'place': 'zone', 'tester': False},
        {'name': 'Tester Bix', 'x': 100, 'y': 102, 'z': 7, 'place': 'arena', 'tester': True}]
got = TG.fight_targets({'pos': (100, 100, 7), 'place': 'zone'}, foes, enemies, True)
eq([f['name'] for f in got], ['Tester Bob', 'Tester Bea'], 'only enemy testers in the same place, nearest first')
eq(TG.fight_targets({'pos': (100, 100, 7), 'place': 'zone'}, foes, enemies, False), [], 'the closed switch off: nobody')
eq(TG.fight_targets({'pos': (100, 100, 7), 'place': 'zone'}, foes, ['Gandalf'], True), [], 'a player is never a target, even if listed')
eq([TG.pvp_refusal(True, False, True, 'zone', 'zone'), TG.pvp_refusal(True, True, False, 'zone', 'zone'),
    TG.pvp_refusal(True, True, True, 'zone', 'arena'), TG.pvp_refusal(True, True, True, 'zone', 'zone')],
   ['mixed', 'closed-off', 'no-place', None], 'testers_core.lua K.pvpRefusal')
ok(not TG.war_kill_expected('zone') and not TG.war_kill_expected('arena') and TG.war_kill_expected('field'),
   'a PvP place cancels the lethal hit: no war kill there')
k = {'killerGuild': 'Tester Guild Brasa', 'victimGuild': 'Tester Guild Corvo', 'killerLevel': 150, 'victimLevel': 140, 'at': 20.0,
     'killerIp': '127.0.0.2', 'victimIp': '127.0.0.3'}
eq(TG.kill_verdict(k, war, cfg), (True, 'ok'), 'a fair kill counts')
eq(TG.kill_verdict(dict(k, victimLevel=60), war, cfg), (False, 'low level'), 'a victim under the level rule')
eq(TG.kill_verdict(dict(k, victimIp='127.0.0.2'), war, cfg), (False, 'same IP'), 'the same address')
eq(TG.kill_verdict(dict(k, lastCounted=0.0), war, cfg), (False, 'repeat'), 'the same victim within 30 minutes')
book = TG.FragBook()
eq(book.kill(war, 'Tester Guild Brasa', 'Tester Bob', k, cfg), (True, 'ok'), 'the book takes a counted kill')
eq(book.kill(war, 'Tester Guild Brasa', 'Tester Bob', dict(k, at=30.0), cfg), (False, 'repeat'), 'and refuses the repeat')
eq(book.check(war, 'Tester Guild Brasa', 1), None, 'the score shows the counted kill')
eq(book.check(war, 'Tester Guild Brasa', 0)[0], 'war frags not counted', 'a counted kill missing from the score')
eq(book.check(war, 'Tester Guild Corvo', 2)[0], 'war frags counted twice or without a kill', 'a score with no kill behind it')

# ---------------------------------------------------------------- the war window, the end, the surrender
data = {'wars': {'active': [{'id': 7, 'status': 'active', 'enemy': 'Tester Guild Corvo', 'side': 1, 'fragLimit': 10, 'hours': 6,
                             'ownKills': 0, 'enemyKills': 0, 'left': 3600}], 'pending': [], 'history': []}}
eq(TG.sync_wars(reg, 'Tester Guild Brasa', data, 20.0), [], 'an active war it knows: no event')
eq(war.ends, 3620.0, 'the time left read from the window')
ok(TG.war_end_due(war, 100.0) is None, 'not over')
war.kills['Tester Guild Brasa'] = 10
eq(TG.war_end_due(war, 100.0), 'limit', 'the limit reached: the server should end it')
war.kills['Tester Guild Brasa'] = 0
eq(TG.war_end_due(war, 4000.0), 'time', 'the time over')
ok(not TG.surrender_due(war, 'Tester Guild Brasa', 20.0, 3000.0), 'early in its session: no surrender')
war.defeats = {'Tester Guild Brasa': 1, 'Tester Guild Corvo': 3}
ok(TG.surrender_due(war, 'Tester Guild Brasa', 10.0 + war.session + 1, 3000.0)
   and not TG.surrender_due(war, 'Tester Guild Corvo', 10.0 + war.session + 1, 3000.0), 'after its session the side that beat fewer gives up')
ok(TG.surrender_due(war, 'Tester Guild Brasa', 30.0, 60.0), 'the run ends soon: give up now')
data['wars'] = {'active': [], 'pending': [], 'history': [{'id': 7, 'status': 'ended', 'enemy': 'Tester Guild Corvo', 'reason': 'surrender',
                                                          'ownKills': 0, 'enemyKills': 0}]}
eq([e for e, _ in TG.sync_wars(reg, 'Tester Guild Brasa', data, 40.0)], ['ended'], 'the window shows the end')
eq((war.status, war.reason, reg.stats['wars']['ended']), ('ended', 'surrender', {'surrender': 1}), 'ended by surrender, counted')
data['wars'] = {'pending': [{'id': 8, 'status': 'pending', 'enemy': 'Tester Guild Lobo', 'incoming': True, 'fragLimit': 10, 'hours': 6}],
                'active': [], 'history': []}
ev = TG.sync_wars(reg, 'Tester Guild Brasa', data, 50.0)
eq([(e, x.a, x.b) for e, x in ev], [('offer', 'Tester Guild Lobo', 'Tester Guild Brasa')], 'an offer to the guild')

# ---------------------------------------------------------------- findings helpers
eq(TG.members_diff({'Tester Aaa': 3, 'Tester Bbb': 1}, [{'name': 'Tester Aaa', 'rankLevel': 3}, {'name': 'Tester Bbb', 'rankLevel': 1}]), '',
   'the window and the bots agree')
eq(TG.members_diff({'Tester Aaa': 3, 'Tester Bbb': 2}, [{'name': 'Tester Aaa', 'rankLevel': 3}, {'name': 'Tester Ccc', 'rankLevel': 1}]),
   'missing Tester Bbb; more Tester Ccc', 'a member missing and one more')
eq(TG.members_diff({'Tester Bbb': 2}, [{'name': 'Tester Bbb', 'rankLevel': 1}]), 'rank of Tester Bbb member (own vice)', 'a rank differs')
eq(TG.helper_diff('Tester Guild Brasa', 3, {'guild': {'name': 'Tester Guild Brasa', 'level': 3, 'side': 'tester'}}), '', 'the helper agrees')
eq(TG.helper_diff('Tester Guild Brasa', 1, {'guild': None}), 'in no guild (expected Tester Guild Brasa)', 'a join the server did not take')
eq(TG.helper_diff(None, None, {'guild': {'name': 'Tester Guild Brasa'}}), 'still in Tester Guild Brasa', 'a leave it did not take')
eq(TG.helper_diff('Tester Guild Brasa', 2, {'guild': {'name': 'Tester Guild Brasa', 'level': 1, 'side': 'tester'}}),
   'rank member (expected vice)', 'a rank it did not take')
eq([TG.refusal_kind('Slow down.'), TG.refusal_kind('These guilds fought recently: a new war in 3h.'), TG.refusal_kind('Nope.')],
   ['expected', 'expected', 'refused'], 'refusals the rules explain are no finding')
eq(TG.bank_moved(1000, 3000, 2000, True), '', 'a deposit went in')
ok(TG.bank_moved(1000, 1000, 2000, True), 'a deposit said yes and went nowhere')
ok(TG.bank_moved(1000, 500, 2000, False), 'a refused deposit took gold')
ok(TG.stake_paid(5000, 4000, False) and not TG.stake_paid(5000, 4000, True), 'a refused declare that took gold')
ok(TG.in_hall_area((9220, 9230, 7), cfg) and not TG.in_hall_area((9220, 9230, 6), cfg) and not TG.in_hall_area((100, 100, 7), cfg),
   'the hall grid')
ok(TG.skull_finding(4, 'zone', True) and not TG.skull_finding(0, 'zone', True) and not TG.skull_finding(4, None, True), 'a skull after a fight')
eq(TG.parse_skull(b'xx\x90' + struct.pack('<I', 77) + b'\x03yy', 77), 3, '0x90: the skull of the bot')
eq(TG.parse_skull(b'\x90' + struct.pack('<I', 78) + b'\x03', 77), None, 'another creature\'s skull')

# ---------------------------------------------------------------- needs
eq(TG.needs({'on': False, 'guild': 'x'}, social), {}, 'the switch off: no guild need')
eq(TG.needs({'on': True, 'since': 5.0, 'guild': 'x'}, social), {}, 'paced by GUILD_GAP')
eq(round(TG.needs({'on': True, 'since': 5.0, 'relog': 'joined x'}, social)['guild'][0]), 88, 'a new login first')
eq(round(TG.needs({'on': True, 'since': 5.0, 'verify': 'joined x'}, social)['guild'][0]), 86, 'then the read-back')
eq(round(TG.needs({'on': True, 'invite': 'x'}, social)['guild'][0]), 84, 'an invite is answered')
eq(round(TG.needs({'on': True, 'guild': 'x', 'offer': 'y'}, social)['guild'][0]), 82, 'a war offer is answered')
ok(TG.needs({'on': True, 'guild': 'x', 'war': 'y'}, social)['guild'][0] > TG.needs({'on': True, 'guild': 'x'}, social)['guild'][0],
   'a war weighs more than a look')
ok('founds' in TG.needs({'on': True, 'may_found': True}, social)['guild'][1], 'a founder founds')
ok('Portal' in TG.needs({'on': True, 'door': True}, hunter)['guild'][1], 'a guildless bot tries the hall portal')

# ---------------------------------------------------------------- the guild lines
t = SOC.Talker('Tester Aaa', 0, social)
t.next_ok = 0.0
line = TG.guild_line(t, 'war', 1.0, None, guild='Tester Guild Corvo')
ok(line and t.next_ok > 1.0, 'a war line, then the pace')
eq(TG.guild_line(t, 'war', 1.0, None, guild='x'), None, 'not again before the pace allows')
allw = [x for k_ in TG.LINES.values() for lang in k_.values() for x in lang]
if CN is not None:
    eq([x for x in allw if CN.name_hit(x)], [], 'no line names another game or server (check_names.py)')
ok(all(len(x) <= 40 for x in allw), 'short lines')
ok(all(x.encode('latin-1', 'replace').decode('latin-1') == x for x in allw), 'every line fits the protocol (latin-1)')

# ---------------------------------------------------------------- SQL
fs = TG.found_statements('Tester Guild Brasa', 'Tester Aaa')
eq(len(fs), 5, 'guild, three ranks, the leader\'s membership')
ok(all("'Tester Guild Brasa'" in s for s in fs) and "NOT EXISTS" in fs[0], 'exact names, once only')
for bad in (('Knights', 'Tester Aaa'), ('Tester Guild Brasa', 'Gandalf'), ("Tester Guild Brasa'; DROP", 'Tester Aaa')):
    try:
        TG.found_statements(*bad)
        FAILS.append('found_statements took %r' % (bad,))
    except AssertionError:
        pass
    CHECKS[0] += 1
eq(TG.invite_statements('Tester Guild Brasa', 'Tester Bbb', {'guilds'}), [], 'no guild_invites table: no invite row')
ok('`r`.`level` = 1' in TG.join_statements('Tester Guild Brasa', 'Tester Bbb', set())[-1], 'a join as a member')
ok('`r`.`level` = 2' in TG.rank_statements('Tester Guild Brasa', 'Tester Bbb', 2)[0], 'a vice-leader')
cl = TG.clean_statements({'guilds', 'guild_ranks', 'guild_membership', 'guild_invites', 'guild_wars', 'chaos_guildwar', 'chaos_guildwar_kills'},
                         [5, 3])
ok(all('`ownerid` IN (3,5)' in s for s in cl), 'the clean-up: only guilds owned by testers')
ok(all("'Tester Guild Alfa'" not in s for s in cl) and "'Tester Guild Sombra'" in cl[-1], 'only the walking run\'s names')
eq(cl[-1][:19], 'DELETE FROM `guilds', 'the guilds go last')
eq(TG.clean_statements(set(), [1]), [], 'no guilds table: nothing')

# ---------------------------------------------------------------- the report
rep = TG.report_lines(dict(TG.new_stats(cfg), on=False, off_why='the closed switch is off'))
eq(rep, ['== Guilds and wars (O808)', '  skipped: the closed switch is off'], 'skipped with its reason')
rep = '\n'.join(TG.report_lines(reg.stats))
ok('== Guilds and wars (O808)' in rep and 'surrender 1' in rep and 'ends by surrender or time' in rep, 'the section')
eq(TG.live_words(reg, 'Tester Amy'), 'in Tester Guild Brasa (member)', 'the staff map words')
eq(TG.live_words(reg, 'Tester Nobody'), '', 'no guild: nothing')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402


class Args:
    host = '10.0.0.1'
    ops = {}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    server_dir = ''


class Conn:
    def __init__(self):
        self.out = []

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)


SQL = []


def fake_sql(statements):
    SQL.append(list(statements))
    return True


WINDOWS = {}   # (bot, opname, action) -> reply


async def fake_request(self, opname, action, data, expect, timeout):
    self.bot.sent_windows.append((opname, action, data))
    r = WINDOWS.get((self.bot.name, opname, action))
    return r(data) if callable(r) else r


async def _no_sleep(*a, **k):
    return None


_real = (asyncio.sleep, T.sql_try, T.sql_rows_try, T.KeyIO.request)
asyncio.sleep = _no_sleep
T.sql_try = fake_sql
T.sql_rows_try = lambda st: [['guilds'], ['guild_ranks'], ['guild_membership'], ['guild_invites'], ['chaos_guildwar']]
T.KeyIO.request = fake_request
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res = T.Results(4)

    def mk(i, name, level, pos, persona):
        b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': 'Ranger'}, Args(), 1, res,
                        {'rotation': [], 'heal': None})
        b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000000 + i, True, pos
        b.chan_open, b.chan_asked, b.chan_failed = set(), {}, set()
        b.persona = persona
        b.sent_windows = []
        T.ONLINE[b.cid] = b
        b.answers = {}
        b.cmds = []

        async def says(command, kind, wait=4.0):
            b.cmds.append(command)
            a = b.answers.get(command.split(' #')[0])
            return a(b) if callable(a) else a
        b.helper_says = says

        async def stroll(clock, seconds, why):
            return True
        b.stroll = stroll

        async def go_town(clock, why):
            b.towns = getattr(b, 'towns', 0) + 1
            return True
        b.go_town = go_town

        async def relog(clock):
            b.relogs = getattr(b, 'relogs', 0) + 1
            return True
        b.do_relog = relog
        return b

    A = mk(1, 'Tester Aaa', 120, (1000, 1000, 7), T.TE.personality(3))
    B = mk(2, 'Tester Bbb', 110, (1003, 1000, 7), T.TE.personality(7))
    C = mk(3, 'Tester Ccc', 115, (1004, 1000, 7), T.TE.personality(1))
    D = mk(4, 'Tester Ddd', 112, (1005, 1000, 7), T.TE.personality(2))
    H = A.ghub()
    ok(H is B.ghub(), 'one guild hub for the bots of a run')
    # the switch off: nothing, and the report says why
    eq(A.guild_state(time.monotonic()), {}, 'the closed switch is off: no guild life')
    eq(res.d['guilds']['on'], False, 'the report names the switch')
    ok('K.guildBlocked' in res.d['guilds']['off_why'], 'and the rule behind it')
    H.on_reader, H.switch_at = (lambda: True), -1e9
    now = time.monotonic()
    st_ = A.guild_state(now)
    ok(st_.get('on') and st_.get('may_found'), 'switch on: A (most leader-minded of 4) may found')
    ok(not B.guild_state(now).get('may_found'), 'one guild for 4 testers: B does not')
    for k in ('quest_state', 'home_state'):   # the other O80x needs held quiet: this check is about the guild need
        if hasattr(A, k):
            setattr(A, k, lambda now: {'busy': True})
    picks = [A.decide(now)[0] for _ in range(12)]   # O819: one of the best three with some randomness, the town errands of the login trip
    ok('guild' in picks, 'the act loop picks the guild need (%s)' % sorted(set(picks)))
    # A founds: the rows, a new login, the read-back
    ok(asyncio.run(A.do_guild({'stop': False})), 'A founds a guild')
    gname = H.reg.of.get('Tester Aaa')
    ok(TG.is_run_guild(gname) and any('INSERT INTO `guilds`' in s for s in SQL[-1]), 'the website rows of the guild')
    A.guild_step_at = None
    ok(asyncio.run(A.do_guild({'stop': False})) and A.relogs == 1, 'then a new login')
    A.guild_login()
    A.guild_login_at -= TG.RELOG_LOOK + 1
    A.guild_step_at = None
    A.answers['closed'] = {'guild': {'name': gname, 'level': 3, 'side': 'tester'}}
    ok(asyncio.run(A.do_guild({'stop': False})), 'the read-back: the server took it')
    ok(SOC.pkt_open_asked(TG.CHANNEL) in A.conn.out, 'A opens the guild channel (the channel list first, O832)')
    A.read(b'\xac\x00\x00\x05\x00Guild\x00\x00')
    ok(TG.CHANNEL in A.chan_open, '0xAC: the guild channel is open')
    # A invites (the window agrees), B joins
    WINDOWS[('Tester Aaa', 'guild', 'refresh')] = {'action': 'state', 'data': {'guild': {'name': gname, 'bank': 0},
                                                                               'members': [{'name': 'Tester Aaa', 'rankLevel': 3}]}}
    A.talker_of().friends.add('Tester Bbb')
    A.guild_step_at = None
    A.rng().seed(1)
    ok(asyncio.run(A.do_guild({'stop': False})), 'A looks at its guild and invites')
    eq(H.reg.invites.get('Tester Bbb', (None,))[0], gname, 'a friend of O804 first')
    ok(any('guild_invites' in s for s in SQL[-1]), 'the invite row')
    eq(B.guild_state(time.monotonic()).get('invite'), gname, 'B\'s needs see the invite')
    B.talker_of().rng = random.Random(1)   # 0.13: it joins
    B.guild_step_at = None
    ok(asyncio.run(B.do_guild({'stop': False})) and H.reg.of.get('Tester Bbb') == gname, 'B joins')
    eq(H.reg.relog.get('Tester Bbb'), 'joined %s' % gname, 'B logs in again for it')
    # the read-back that fails is a finding
    B.guild_step_at = None
    asyncio.run(B.do_guild({'stop': False}))
    B.guild_login()
    B.guild_login_at -= TG.RELOG_LOOK + 1
    B.guild_step_at = None
    B.answers['closed'] = {'guild': None}
    eq(asyncio.run(B.do_guild({'stop': False})), False, 'B\'s join is not shown after the login')
    ok('a guild change the server did not take at the login' in res.d['guilds']['findings'], 'a finding')
    # the window differs twice: a finding
    A.guild_mismatch = 0
    for _ in range(2):
        asyncio.run(A.guild_look({'stop': False}, H.reg.guild_of('Tester Aaa')))
    ok("the guild window's members differ from the bots' own view" in res.d['guilds']['findings'], 'B missing from the window twice')
    # a guild line heard
    B.chan_open.add(TG.CHANNEL)
    A.talker_of().next_ok = 0.0
    said = A.guild_say('hello')
    ok(said and SOC.pkt_channel(TG.CHANNEL, said) in A.conn.out, 'A says a line in the guild channel')
    eq(len(H.deliveries.pending), 1, 'B is waited for')
    hdr = b'\xaa' + struct.pack('<I', 1) + struct.pack('<H', len(b'Tester Aaa')) + b'Tester Aaa' + struct.pack('<H', 100)
    B.read(hdr + bytes([SOC.CHANNEL_Y]) + struct.pack('<H', 0) + struct.pack('<H', len(said)) + said.encode('latin-1'))
    eq((len(H.deliveries.pending), res.d['guilds']['heard']), (0, 1), 'B saw it')
    # a war: two guilds of three, close strength
    reg2 = H.reg
    gB = reg2.founded('Tester Guild Corvo', 'Tester Ccc', 0.0)
    for n, gg in (('Tester Ddd', 'Tester Guild Corvo'), ('Tester Eee', 'Tester Guild Corvo'), ('Tester Fff', gname)):
        reg2.invite(gg, n, 'x', 0.0)
        reg2.joined(n, gg, 0.0)
    reg2.relog.clear()
    levels = {'Tester Aaa': 120, 'Tester Bbb': 110, 'Tester Fff': 100, 'Tester Ccc': 115, 'Tester Ddd': 112, 'Tester Eee': 100}
    eq(TG.war_pairs(reg2, levels, 0.0), [tuple(sorted((gname, 'Tester Guild Corvo')))], 'a pair of close strength')
    WINDOWS[('Tester Aaa', 'guildWar', 'declare')] = {'action': 'message', 'data': {'ok': True, 'text': 'War declared.'}}
    WINDOWS[('Tester Aaa', 'guildWar', 'refresh')] = {'action': 'state', 'data': {'wars': {'pending': [
        {'id': 3, 'status': 'pending', 'enemy': 'Tester Guild Corvo', 'side': 1, 'fragLimit': 10, 'hours': 6}], 'active': [], 'history': []}}}
    ok(asyncio.run(A.guild_declare({'stop': False}, reg2.guild_of('Tester Aaa'), 'Tester Guild Corvo')), 'A declares')
    eq([d for o, a, d in A.sent_windows if a == 'declare'], [{'fragLimit': 10, 'hours': 6, 'stake': 0, 'target': 'Tester Guild Corvo'}],
       'the terms sent')
    eq(reg2.wars[3].status, 'pending', 'the offer is known')
    eq(C.guild_state(time.monotonic()).get('offer'), gname, 'the enemy leader sees the offer')
    WINDOWS[('Tester Ccc', 'guildWar', 'accept')] = {'action': 'message', 'data': {'ok': True, 'text': 'War accepted.'}}
    WINDOWS[('Tester Ccc', 'guildWar', 'refresh')] = {'action': 'state', 'data': {'wars': {'active': [
        {'id': 3, 'status': 'active', 'enemy': gname, 'side': 2, 'fragLimit': 10, 'hours': 6, 'ownKills': 0, 'enemyKills': 0, 'left': 21600}],
        'pending': [], 'history': []}}}
    ok(asyncio.run(C.guild_war_answer({'stop': False}, gB, gname)), 'C accepts')
    eq(reg2.wars[3].status, 'active', 'the war is on')
    # the fight in the Marches: only the enemy testers, never a player
    C.cid = 0x10000003
    zone = {'inside': True, 'kills': 0, 'others': 0, 'foes': [
        {'name': 'Gandalf', 'x': 1001, 'y': 1000, 'z': 7}, {'name': 'Tester Bbb', 'x': 1001, 'y': 1000, 'z': 7},
        {'name': 'Tester Ccc', 'x': 1002, 'y': 1000, 'z': 7}]}
    n_ = [0]

    def pvp(b):
        n_[0] += 1
        z = dict(zone, kills=1 if n_[0] > 1 else 0)
        return {'place': 'zone', 'closed': True, 'zone': z, 'cancelledPlayer': 0}
    A.answers['pvp state'] = pvp
    TG_FIGHT, TG.WAR_FIGHT = TG.WAR_FIGHT, 0.05
    try:
        ok(asyncio.run(A.guild_war_fight({'stop': False, 'until': time.monotonic() + 3600}, reg2.guild_of('Tester Aaa'), reg2.wars[3])),
           'A fights in the Marches')
    finally:
        TG.WAR_FIGHT = TG_FIGHT
    att = [p for p in A.conn.out if p[:1] == b'\xa1']
    ok(att and all(p[1:5] == struct.pack('<I', C.cid) for p in att), 'A attacks only C (an enemy tester), never B or a player')
    ok(('pvpZone', 'enter', {'accept': True}) in A.sent_windows, 'into the PvP place by its window')
    ok(res.d['guilds']['wars']['refused_targets'] >= 2, 'the player and the guild mate left alone')
    eq(reg2.wars[3].defeats[gname], 1, 'a foe beaten in the place: a defeat, no war kill')
    # the surrender ends it
    WINDOWS[('Tester Aaa', 'guildWar', 'surrender')] = {'action': 'message', 'data': {'ok': True, 'text': 'You surrendered.'}}
    ok(asyncio.run(A.guild_war_end({'stop': False}, reg2.guild_of('Tester Aaa'), reg2.wars[3])), 'A gives up')
    eq((reg2.wars[3].status, reg2.wars[3].reason), ('ended', 'surrender'), 'the war ended by surrender')
    # the staff map and the report
    v = T.BL.decision_view('guild', 'x', 50, guild=TG.live_words(reg2, 'Tester Aaa'))
    ok('in %s (leader)' % gname in v['why'] and v['goal'] == 'Guild', 'the staff map shows the guild')
    reg2.wars[4] = TG.War(4, gname, 'Tester Guild Corvo', 0.0, 10, 6, 600)
    reg2.wars[4].status = 'active'
    ok('at war with Tester Guild Corvo' in TG.live_words(reg2, 'Tester Bbb'), 'and the war')
    # a held bot is never touched
    T.PARTY_BUSY.update(['Tester Ddd'])
    eq((D.guild_state(time.monotonic()), asyncio.run(D.do_guild({'stop': False}))), ({}, None), 'a bot a check holds: no guild step')
    T.PARTY_BUSY.clear()
    # the --teleports run of before and the closed run: no guild life
    A.args.walk = False
    eq(A.guild_state(time.monotonic()), {}, '--teleports: no guild life')
    A.args.walk = True
    # the clean-up of the run
    called = []
    _sql, _tables = T.sql, T.closed_tables
    T.sql = lambda st: called.append(st) or ''
    T.closed_tables = lambda: {'guilds', 'guild_membership'}
    try:
        T.guild_finish(Args(), [{'player_id': 9}, {'player_id': 4}])
        ok(called and all('(4,9)' in s for s in called[0]), 'the run\'s end removes its guilds')
        called.clear()
        a2 = Args()
        a2.closed = True
        T.guild_finish(a2, [{'player_id': 9}])
        eq(called, [], 'a closed run keeps its own clean-up')
    finally:
        T.sql, T.closed_tables = _sql, _tables
finally:
    asyncio.sleep, T.sql_try, T.sql_rows_try, T.KeyIO.request = _real
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

print('tester_guild_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
