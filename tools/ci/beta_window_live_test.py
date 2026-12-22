#!/usr/bin/env python3
"""Tests of the live "Beta Tester" check (B11; server/README.md "Beta tester window in CI"): tools/ci/beta_window_live.py on a model of the server with
one defect at a time (each must turn the run red at its own check), the game client on a fake server that speaks the wire format, the report, the
probe script on the game's own beta_core.lua, and the rules of .github/workflows/beta-window-live.yml. No game server, no network but 127.0.0.1.
The class Probe runs Lua: CI only, skipped on Windows. Standard library only.

  python3 -I tools/ci/beta_window_live_test.py
"""
import asyncio
import contextlib
import datetime
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import beta_window_live as W  # noqa: E402

L, LQ = W.L, W.LQ
CHAOS = os.path.join(REPO, 'server', *W.LUA)
CONFIG = LQ.read(os.path.join(CHAOS, 'beta_config.lua'))
ZONE = LQ.read(os.path.join(CHAOS, 'timezone_config.lua'))


def quiet(fn, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        value = fn(*args)
    return value, out.getvalue()


class Facts(unittest.TestCase):
    def test_the_committed_config(self):
        f = W.beta_facts(CONFIG, ZONE)
        last = re.findall(r'\{from = "([^"]+)", to = "([^"]+)"\}', CONFIG)[-1]
        zone = datetime.timezone(datetime.timedelta(minutes=f['offset']))
        want = [int(datetime.datetime.strptime(t, '%Y-%m-%d %H:%M').replace(tzinfo=zone).timestamp()) for t in last]
        self.assertEqual([f['from'], f['to']], want)
        self.assertEqual(W.local(f['from'], f['offset'], '%Y-%m-%d %H:%M'), last[0])
        self.assertEqual(len(f['windows']), CONFIG.count('{from = '))
        self.assertGreater(f['to'] - f['from'], W.DAY)
        self.assertEqual((f['offset'], f['key'], f['title']), (-180, 'betatester', 'Beta Tester'))

    def test_a_comment_is_no_window(self):
        f = W.beta_facts(CONFIG.replace('\t\ttitle = {', '\t\t-- {from = "2030-01-01 00:00", to = "2030-01-02 00:00"}\n\t\ttitle = {'), ZONE)
        self.assertEqual(f['windows'], W.beta_facts(CONFIG, ZONE)['windows'])

    def test_a_config_of_another_shape_is_refused(self):
        for text in (CONFIG.replace('windows', 'dates').replace('{from', '{start'), CONFIG.replace('starterCoins', 'coins'), ''):
            with self.assertRaises(LQ.CheckError):
                W.beta_facts(text, ZONE)

    def test_the_switch(self):
        off = W.switch_off(CONFIG)
        self.assertFalse(W.beta_facts(off, ZONE)['enabled'])
        self.assertEqual(sum(a != b for a, b in zip(CONFIG.split('\n'), off.split('\n'))), 1, 'one line changes')
        with self.assertRaises(W.LiveError):
            W.switch_off(off)

    def test_the_lead_holds_the_minute_and_the_start(self):
        for boot in (1, 30, 120, 400):
            self.assertGreaterEqual(W.lead_of(boot) - W.MINUTE, boot)

    def test_the_opcodes_are_the_ones_of_the_game(self):
        text = LQ.read(os.path.join(CHAOS, 'chaos_constants.lua'))
        for name, code in (('nameplate', W.OP_PLATE), ('achievements', W.OP_TITLES)):
            self.assertRegex(text, r'\b%s\s*=\s*%d\b' % (name, code))


class Model:
    """the server, its database and its clock as the game's code has them; `bug` names one defect"""

    def __init__(self, facts, bug=''):
        self.f, self.bug = facts, bug
        self.boot_seconds, self.now, self.beta = 30, 0, True
        self.skew = 10 * 3600 if bug == 'clock not shifted' else 0      # the server's clock against the one the run asked for
        self.rows, self.balance, self.grants, self.last, self.choice = [], {}, {}, {}, {}
        self.starts, self.up, self.stops = [], False, 0
        self.people = {}
        for i, (key, account) in enumerate((('antes', 1), ('dentro', 2), ('dentro2', 2), ('limite', 3), ('depois', 4))):
            self.people[key] = {'label': key, 'account_id': account, 'player_id': 10 + i}
        if bug == 'dirty':
            self.rows.append((99, 1, 1))

    def clean(self, text):
        return text

    def installed_config(self):
        return self.bug != 'other config'

    def testers(self):
        return list(self.rows)

    def coins(self, who):
        return self.balance.get(who['account_id']), self.grants.get(who['account_id'], [])

    def beta_off(self):
        self.beta = self.bug == 'switch stays on'

    def inside(self, t):
        a, b = self.f['windows'][-1]
        if self.bug == 'open early':
            a -= 3600
        if self.bug == 'open late':
            b += 3600
        if self.bug == 'end excluded':
            b -= 1
        return a <= t <= b

    def start(self, run, begin):
        assert not self.up
        self.starts.append((run, begin))
        if self.bug == 'no start' or self.bug == 'no second start' and len(self.starts) == 2:
            raise W.LiveError('o tfs parou ao subir (exit 1)')
        self.up = True
        boot = 2000 if self.bug == 'slow' else 500 if self.bug == 'slow once' and len(self.starts) == 1 else 30
        self.now = begin + boot
        seen = self.now + self.skew
        a, b = self.f['windows'][-1]
        rec = {'now': seen, 'local': W.local(seen, -180), 'machine': 0 if self.bug == 'zone' else -180, 'beta': self.beta,
               'windows': self.f['windows'][:-1] + [[a, b + (60 if self.bug == 'other window' else 0)]],
               'edges': [self.inside(t) for t in (a - 1, a, b, b + 1)]}
        return {'probe': rec, 'boot': boot}

    def stop(self):
        self.up = False
        self.stops += 1

    def clock(self):
        return self.now

    def wait_until(self, t):
        self.now = max(self.now, t)

    def visit(self, who):
        assert self.up
        self.now += 1
        a, p, t = who['account_id'], who['player_id'], int(self.now) + self.skew
        self.now += 7
        if self.bug == 'login refused' or self.bug == 'late login refused' and who['label'] == 'depois':
            return {'error': 'login refused', 'login': None, 'lastlogin': 0}
        first = p not in self.last
        self.last[p] = t
        have = [r for r in self.rows if r[0] == a]
        if self.inside(t) and self.bug != 'never recorded':
            if not have or self.bug == 'duplicate':
                self.rows.append((a, t + (60 if self.bug == 'wrong time' else 0), p if self.bug != 'wrong player' else 77))
            elif self.bug == 'row rewritten':
                self.rows = [r if r[0] != a else (a, t, p) for r in self.rows]
        if self.beta and first and self.bug != 'no coins' and (a not in self.grants or self.bug == 'coins twice'):
            self.grants.setdefault(a, [self.f['coins']])
            self.balance[a] = self.balance.get(a, 0) + self.f['coins']
        rec = {'account': a, 'player': p, 'cid': 5, 'now': t, 'local': W.local(t, -180), 'inside': self.inside(t)}
        return {'arrived': self.bug != 'no character', 'stayed': self.bug != 'kicked', 'login': None if self.bug == 'no login event' else rec,
                'lastlogin': 0 if self.bug == 'not saved' else t}

    def titles(self, main, second, other, title):
        if self.bug == 'title crash':
            return {'held': [title], 'error': 'timeout'}
        known = {r[0] for r in self.rows}
        holds = {k: [title] if not self.beta and w['account_id'] in known and self.bug != 'no title' else []
                 for k, w in (('main', main), ('second', second), ('other', other))}
        if self.bug == 'title for all':
            holds = dict.fromkeys(holds, [title])
        on = title if holds['main'] and self.bug != 'listed only' else ''
        plate = [on, self.f['color'] if on else '']
        return {'held': holds['main'], 'none': title if self.bug == 'none ignored' else '', 'picked': on, 'choice': self.f['key'] if on else '',
                'plate_self': plate, 'plate_other': None if self.bug == 'plate not sent' else plate, 'again': '' if self.bug == 'lost at relog' else on,
                'again_plate': plate, 'other_held': holds['other'], 'other_picked': (holds['other'] or [''])[0], 'second_held': holds['second'],
                'logins': [('dentro', {'local': 'x', 'inside': False})]}


def rehearse(bug=''):
    f = W.beta_facts(CONFIG, ZONE)
    model, book = Model(f, bug), W.Book()
    quiet(W.Rehearsal(model, f, book).all)
    return model, book.data


class Cases(unittest.TestCase):
    def test_a_right_server_passes(self):
        model, run = rehearse()
        self.assertEqual(W.causes(run), [])
        self.assertEqual(set(run['checks']), {k for k, _ in W.CHECKS}, 'every check ran, none is unknown')
        f = model.f
        self.assertEqual([n for n, _ in model.starts], ['abertura', 'fechamento', 'lancamento'])
        for (_, begin), boundary in zip(model.starts, (f['from'], f['to'])):
            self.assertLess(begin, boundary - W.MINUTE)
        self.assertGreater(model.starts[2][1], f['to'])
        self.assertFalse(model.up)
        self.assertEqual(sorted(r[0] for r in model.rows), [1, 2, 3])

    def test_each_defect_turns_the_run_red_at_its_check(self):
        cases = {
            'dirty': '0.vazia', 'other config': '0.config', 'clock not shifted': '0.abertura', 'zone': '0.abertura', 'other window': '0.abertura',
            'end excluded': '0.limites', 'switch stays on': '0.lancamento',
            'open early': '1.linha', 'open late': '4.linha', 'never recorded': '1.controle',
            'login refused': '1.linha', 'late login refused': '4.linha', 'no character': '1.entrou', 'kicked': '4.entrou', 'no login event': '1.linha',
            'not saved': '4.linha',
            'wrong time': '2.linha', 'wrong player': '2.linha', 'duplicate': '3.volta', 'row rewritten': '3.segundo',
            'no title': '2.lista', 'listed only': '2.equipado', 'none ignored': '2.oculto', 'plate not sent': '2.placa', 'lost at relog': '2.volta',
            'title for all': '2.alheio', 'no coins': '5.credito', 'coins twice': '5.unica',
        }
        for bug, key in cases.items():
            with self.subTest(bug):
                _, run = rehearse(bug)
                self.assertFalse(run['checks'][key]['ok'], key)
                self.assertTrue(W.causes(run))

    def test_coins_alone(self):
        """a defect of the coins is told apart from the row and the title"""
        _, run = rehearse('coins twice')
        self.assertEqual([k for k, r in run['checks'].items() if not r['ok']], ['5.unica'])

    def test_a_slow_start_is_tried_again_and_then_named(self):
        model, run = rehearse('slow once')
        self.assertEqual(W.causes(run), [])
        self.assertEqual(len(model.starts), 4)
        _, run = rehearse('slow')
        self.assertIn('passou da hora do caso', W.causes(run)[0])

    def test_a_run_that_breaks_leaves_the_others(self):
        model, run = rehearse('no second start')
        self.assertIn('fechamento: o tfs parou', W.causes(run)[0])
        self.assertIn('4.linha', W.causes(run)[-1], 'a check that never ran is named')
        self.assertTrue(run['checks']['2.equipado']['ok'])
        self.assertGreaterEqual(model.stops, 3)
        _, run = rehearse('title crash')
        self.assertIn('lançamento: timeout', W.causes(run)[0])
        self.assertIn('2.equipado', W.causes(run)[-1])
        self.assertEqual(len(W.causes(rehearse('no start')[1])) > 3, True)


class FakeGame:
    """a login and a game server on 127.0.0.1 that speak the wire loadtest.py knows, in a thread of their own: the guard's challenge before the login
    packet, the title list in parts, a plate to everyone in game. `holders`: the characters whose account was recorded"""

    def __init__(self, holders=(), refuse=False):
        self.holders, self.refuse = holders, refuse
        self.answers, self.next_cid, self.online, self.choice, self.logins = 0, 41, {}, {}, []
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        self.servers = [asyncio.run_coroutine_threadsafe(asyncio.start_server(f, '127.0.0.1', 0), self.loop).result(5) for f in (self.login, self.game)]
        self.login_port, self.game_port = (s.sockets[0].getsockname()[1] for s in self.servers)

    def close(self):
        async def end():
            for s in self.servers:
                s.close()
            rest = [x for x in asyncio.all_tasks() if x is not asyncio.current_task()]
            for x in rest:
                x.cancel()
            await asyncio.gather(*rest, return_exceptions=True)
        asyncio.run_coroutine_threadsafe(end(), self.loop).result(5)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)
        self.loop.close()

    @staticmethod
    async def first(reader, writer, skip):
        """(the RSA block in the clear, the encrypted channel) of a login message"""
        msg = await reader.readexactly(struct.unpack('<H', await reader.readexactly(2))[0])
        rsa = msg[4 + skip:]
        c = L.Conn(reader, writer)
        c.key = list(struct.unpack('<4I', rsa[1:17]))
        return rsa, c

    async def login(self, reader, writer):
        _, c = await self.first(reader, writer, 1 + 8 + 12 + 1)
        if self.refuse:
            c.send(b'\x0B' + L.string('Account name or password is not correct.'))
        else:
            c.send(b'\x28' + L.string('sess') + b'\x64\x01\x00' + L.string('Fake') + L.string('127.0.0.1') + struct.pack('<H', self.game_port) + b'\x00')
        await writer.drain()
        writer.close()

    async def game(self, reader, writer):
        body = struct.pack('<IH', 0, 6) + b'\x1f' + struct.pack('<IB', 0, 0)
        writer.write(struct.pack('<H', len(body)) + body)
        rsa, c = await self.first(reader, writer, 1 + 8 + 1 + 2)
        _, i = L.read_string(rsa, 18)
        name, cid = L.read_string(rsa, i)[0], self.next_cid
        self.next_cid += 1
        self.online[cid] = (name, c)
        self.logins.append((name, cid))
        # the order of the engine (src-patch 0021): the opcode notice, the guard's challenge, then the login packet, in one message
        c.send(b'\x32\x00\x00\x00' + ext(L.GUARD_OPCODE, 'cg1:' + '0' * 32) + b'\x17' + struct.pack('<I', cid) + b'\x32\x00' + b'\x00' * 8)
        self.plate(cid)
        with contextlib.suppress(asyncio.IncompleteReadError, ConnectionError):
            while True:
                plain = c.decrypt(await c.read_message())
                self.answers += plain[:2] == bytes([0x32, L.GUARD_OPCODE])
                if plain[:1] == b'\x14':
                    break
                if plain[:2] == bytes([0x32, W.OP_TITLES]):
                    self.ask(cid, json.loads(L.read_string(plain, 2)[0]))
        self.online.pop(cid)
        writer.close()

    def active(self, name):
        return 'Beta Tester' if name in self.holders and self.choice.get(name) != 'none' else ''

    def plate(self, cid):
        active = self.active(self.online[cid][0])
        for _, c in list(self.online.values()):
            c.send(ext(W.OP_PLATE, '7|||Guilda|gold|p\n%d|%s|%s||' % (cid, active, '7FD6A8' if active else '')))

    def ask(self, cid, msg):
        name, c = self.online[cid]
        if msg['action'] == 'title':
            title = msg['data']['title']
            if title == 'none' or name in self.holders:
                self.choice[name] = 'none' if title == 'none' else 'betatester'
            return self.plate(cid)
        held = [{'text': 'Beta Tester'}] if name in self.holders else {}
        text = json.dumps({'action': 'state', 'data': {'activeTitle': self.active(name), 'heldTitles': held}})
        for part in ('{"action":"track","data":{}}', 'S' + text[:20], 'P' + text[20:40], 'E' + text[40:]):
            c.send(ext(W.OP_TITLES, part))


def ext(op, text):
    return b'\x32' + bytes([op]) + L.string(text)


class Wire(unittest.TestCase):
    """Client and the logins of Live on FakeGame; the database and the probe's lines come from the fake too"""

    def game(self, **kw):
        for name, value in (('BEAT', 0.1), ('STAY', 0.5)):
            self.addCleanup(setattr, W, name, getattr(W, name))
            setattr(W, name, value)
        rsa = L.rsa_block
        L.rsa_block = lambda payload, n: payload.ljust(128, b'\x00')   # the fake reads the block in the clear
        self.addCleanup(setattr, L, 'rsa_block', rsa)
        fake = FakeGame(**kw)
        self.addCleanup(fake.close)
        live = W.Live.__new__(W.Live)
        live.net, live.n_rsa, live.secrets, live.visits = W.Net(fake.login_port, b'k' * 32), 0, ['hidden-word'], 0
        live.net.no_source_ips = True     # Windows has one loopback address
        live.people = {k: {'label': k, 'name': n, 'account': 'acc', 'password': 'pw', 'account_id': a, 'player_id': i} for i, (k, n, a) in enumerate(
            (('dentro', 'Janela Dentro', 2), ('dentro2', 'Janela Segundo', 2), ('depois', 'Janela Depois', 4)))}
        ids = {p['name']: p for p in live.people.values()}
        live.probe = lambda kind: [{'account': ids[n]['account_id'], 'player': ids[n]['player_id'], 'cid': c, 'now': 1000, 'local': 'x', 'inside': True}
                                   for n, c in fake.logins]

        def sql(text):
            return [['betatester']] if 'title_key' in text and fake.choice.get('Janela Dentro') == 'betatester' else [['1000', '0']] if 'lastlogin' in text else []
        live.sql = sql
        return fake, live

    def test_a_visit(self):
        fake, live = self.game()
        visit = live.visit(live.people['dentro'])
        self.assertIsNone(W.entry_problem(visit, live.people['dentro']))
        self.assertEqual((visit['login']['cid'], fake.answers, fake.online), (41, 1, {}), 'the guard was answered and the character logged out')
        self.assertEqual(W.entry_problem(visit, live.people['depois']), 'o servidor viu outra conta ou outro personagem')
        fake.logins[:] = [('Janela Dentro', 99)]
        later = [[], live.probe('login')]      # the server saw a creature id the client never got
        live.probe = lambda kind: later.pop(0)
        self.assertEqual(W.entry_problem(live.visit(live.people['dentro']), live.people['dentro']), 'o cliente não recebeu o próprio personagem')

    def test_a_refused_visit(self):
        _, live = self.game(refuse=True)
        visit = live.visit(live.people['dentro'])
        self.assertIn('login refused', visit['error'])
        self.assertIn('não entrou no jogo', W.entry_problem(visit, live.people['dentro']))

    def test_the_title_session(self):
        fake, live = self.game(holders=('Janela Dentro', 'Janela Segundo'))
        who = live.people
        got = live.titles(who['dentro'], who['dentro2'], who['depois'], 'Beta Tester')
        plate = ['Beta Tester', '7fd6a8']
        logins = got.pop('logins')
        self.assertEqual(got, {'held': ['Beta Tester'], 'none': '', 'picked': 'Beta Tester', 'choice': 'betatester', 'plate_self': plate, 'plate_other': plate,
                               'other_held': [], 'other_picked': '', 'again': 'Beta Tester', 'again_plate': plate, 'second_held': ['Beta Tester']})
        self.assertEqual([n for n, _ in logins], ['depois', 'dentro', 'dentro', 'dentro2'])
        self.assertEqual(fake.online, {}, 'everyone logged out')

    def test_no_titles_is_no_list(self):
        self.assertEqual([W.held_titles(s) for s in ({}, {'heldTitles': {}}, {'heldTitles': []})], [[], [], []])


class Report(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)

    def report(self, run):
        work, out, summary = (os.path.join(self.tmp, n) for n in ('ul', 'out', 'summary.md'))
        for d in (os.path.join(work, 'server'), out):
            os.makedirs(d, exist_ok=True)
        LQ.write(os.path.join(work, 'engine.txt'), 'release winpkg-173\n')
        LQ.write(os.path.join(work, 'server', 'config.lua'), 'mysqlPass = "dbword0123456789"\n')
        LQ.write(os.path.join(work, 'tfs-abertura.log'), 'Server Online dbword0123456789\naccount bwl1\n')
        if run is not None:
            LQ.write(os.path.join(out, W.RUN_FILE), json.dumps(run))
        old = os.environ.get('GITHUB_STEP_SUMMARY')
        os.environ['GITHUB_STEP_SUMMARY'] = summary
        try:
            code, text = quiet(W.main, ['report', '--work', work, '--out', out])
        finally:
            if old is None:
                del os.environ['GITHUB_STEP_SUMMARY']
            else:
                os.environ['GITHUB_STEP_SUMMARY'] = old
        tail = LQ.read(os.path.join(out, 'server-console-tail.txt'))
        self.assertIn('Server Online', tail)
        self.assertNotIn('dbword', tail)
        self.assertNotIn('bwl1', tail)
        self.assertEqual(LQ.read(summary), LQ.read(os.path.join(out, 'beta-window-live.md')))
        return code, LQ.read(summary), text

    def test_a_pass(self):
        code, md, _ = self.report(rehearse()[1])
        self.assertEqual(code, 0)
        f = W.beta_facts(CONFIG, ZONE)
        for words in ('**PASSOU**', 'winpkg-173', W.local(f['from'], f['offset']), W.local(f['to'], f['offset']), 'UTC-3 h', '| fechamento | depois |'):
            self.assertIn(words, md)
        self.assertNotIn('FALHOU', md)
        self.assertNotIn('não rodou', md)

    def test_a_failure_starts_with_its_cause(self):
        code, md, text = self.report(rehearse('open late')[1])
        self.assertEqual(code, 1)
        self.assertIn('**FALHOU**', md.split('\n')[2])
        self.assertIn('caso 4', md.split('\n')[2])
        self.assertTrue(text.startswith('::error::'))
        self.assertIn('## Caso 4. Entrada depois do fim da janela não registra a conta: FALHOU', md)
        self.assertIn('## Caso 1. Entrada um minuto antes da abertura não registra a conta: PASSOU', md)

    def test_no_run_is_a_failure(self):
        for run, words in ((None, 'o servidor não subiu'), (W.Book().data, 'não rodaram')):
            code, md, _ = self.report(run)
            self.assertEqual(code, 1)
            self.assertIn(words, md.split('\n')[2])
            os.remove(os.path.join(self.tmp, 'summary.md'))

    def test_the_results_are_saved_as_they_come(self):
        path = os.path.join(self.tmp, 'run.json')
        book = W.Book(path)
        quiet(book.check, '0.vazia', True, '0 linhas')
        self.assertTrue(LQ.load_json(path)['checks']['0.vazia']['ok'])

    def test_a_server_that_is_not_ready(self):
        run, _ = quiet(W.run_all, self.tmp, self.tmp)
        self.assertIn('não está pronto', W.causes(run)[0])

    def test_inputs(self):
        self.assertEqual([quiet(W.main, ['inputs', '--tag', t])[0] for t in ('', 'winpkg-172', '172', 'winpkg-1;x', 'winpkg-1\n')], [0, 0, 1, 1, 1])


FAKE_ENGINE = r'''
Chaos = {}
local starts, logins = {}, {}
local function event(list) return function() return {type = function() end, register = function(self) list[#list + 1] = self end} end end
GlobalEvent, CreatureEvent = event(starts), event(logins)
dofile("data/scripts/chaos/timezone_core.lua")
dofile("data/scripts/zz_beta_window_probe.lua")
local real = os.time
for _, t in ipairs({%s}) do
	os.time = function(f) return f and real(f) or t end
	starts[1].onStartup()
	assert(logins[1].onLogin({getAccountId = function() return 3 end, getGuid = function() return 9 end, getId = function() return 41 end}) == true)
end
assert(logins[1].onLogin({}) == true, "a probe error never stops a login")
'''


class Probe(unittest.TestCase):
    def test_syntax_rules(self):
        text = LQ.read(os.path.join(HERE, W.PROBE))
        self.assertIn('TEST ONLY', text)
        self.assertIn(W.PROBE_LINES[1], text)
        self.assertNotIn('db.', text, 'the probe reads and writes no table')

    @unittest.skipIf(os.name == 'nt', 'Lua runs in CI')
    def test_the_probe_on_the_games_own_core(self):
        f = W.beta_facts(CONFIG, ZONE)
        found = [lua for lua in ('luajit', 'lua5.3') if shutil.which(lua)]
        self.assertTrue(found, 'no luajit and no lua5.3 here')
        times = (f['from'] - 60, f['from'], f['to'], f['to'] + 1)
        for lua in found:
            with self.subTest(lua), tempfile.TemporaryDirectory() as d:
                chaos = os.path.join(d, *W.LUA)
                os.makedirs(chaos)
                for name in ('beta_config.lua', 'beta_core.lua', 'timezone_config.lua', 'timezone_core.lua'):
                    shutil.copy(os.path.join(CHAOS, name), chaos)
                shutil.copy(os.path.join(HERE, W.PROBE), os.path.join(d, *W.PROBE_AT))
                LQ.write(os.path.join(d, 'run.lua'), FAKE_ENGINE % ', '.join(map(str, times)))
                p = subprocess.run([lua, 'run.lua'], cwd=d, env=dict(os.environ, TZ=W.ZONE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                self.assertEqual(p.returncode, 0, p.stdout.decode())
                rows = [json.loads(line) for line in LQ.read(os.path.join(d, *W.PROBE_LINES)).splitlines()]
                starts, logins = ([r for r in rows if r['kind'] == k] for k in ('start', 'login'))
                self.assertEqual([r['inside'] for r in logins], [False, True, True, False])
                self.assertEqual([(r['account'], r['player'], r['cid'], r['now']) for r in logins], [(3, 9, 41, t) for t in times])
                self.assertEqual(starts[0]['windows'], f['windows'])
                self.assertEqual((starts[0]['edges'], starts[0]['beta'], starts[0]['machine']), ([False, True, True, False], f['enabled'], f['offset']))
                self.assertEqual(starts[1]['local'], W.local(f['from'], f['offset'], '%Y-%m-%d %H:%M:%S'))


class Wiring(unittest.TestCase):
    def setUp(self):
        self.flow = LQ.read(os.path.join(REPO, '.github', 'workflows', 'beta-window-live.yml'))

    def test_manual_and_secret_free(self):
        on = self.flow.split('\non:', 1)[1].split('\npermissions:', 1)[0]
        self.assertIn('workflow_dispatch:', on)
        for trigger in ('push:', 'pull_request', 'schedule:', 'workflow_run'):
            self.assertNotIn(trigger, on)
        self.assertNotIn('secrets.', self.flow)
        self.assertIn('permissions:\n  contents: read\n', self.flow)
        self.assertIn('::add-mask::$key', self.flow)
        for body in re.findall(r'run: [|>]-?\n((?: {10}.*\n|\n)+)', self.flow) + re.findall(r'run: ([^|>\n].*)', self.flow):
            self.assertNotIn('${{', body, 'an input reaches a script through its environment only')

    def test_order(self):
        steps = ['beta_window_live.py inputs', '--serve-only\n', 'beta_window_live.py run', '--stop', 'beta_window_live.py report', 'upload-artifact']
        at = [self.flow.rindex(s) for s in steps]
        self.assertEqual(at, sorted(at))
        for line in ('UL_CLIENT_PAIR: assets', 'UL_IDENTITIES: chaos', 'UL_ENGINE_TAG: ${{ inputs.release_tag }}', ' faketime\n'):
            self.assertIn(line, self.flow)
        for name in ('Stop the server', 'Verdict and report', 'Upload the report'):
            self.assertIn('if: always()', self.flow.split('- name: %s\n' % name, 1)[1].split('\n', 1)[0])

    def test_the_upload_names_its_files(self):
        upload = self.flow.split('- name: Upload the report', 1)[1].split('path: |', 1)[1]
        self.assertEqual(re.findall(r'beta-window-live/(\S+)', upload), ['beta-window-live.md', 'beta-window-live.json', 'server-console-tail.txt'])

    def test_what_the_check_reads_of_the_server_script(self):
        """the files and names unity_live_check.sh leaves for it"""
        script = LQ.read(os.path.join(HERE, 'unity_live_check.sh'))
        for words in ('start_tfs; mark "tfs start"', '"$RUN/tfs.pid"', '"$RUN/mariadb.sockpath"', 'TIMES="$WORK/times.txt"', "'%s\\t%s\\n'"):
            self.assertIn(words, script)

    def test_the_probe_is_never_installed(self):
        for root in ('server', 'tools/windows'):
            for d, _, names in os.walk(os.path.join(REPO, *root.split('/'))):
                self.assertNotIn(W.PROBE, names)
        self.assertNotIn(W.PROBE, LQ.read(os.path.join(REPO, 'server', 'tools', 'install_all.py')))


if __name__ == '__main__':
    unittest.main()
