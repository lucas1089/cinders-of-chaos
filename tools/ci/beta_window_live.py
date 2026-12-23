#!/usr/bin/env python3
"""The live "Beta Tester" check in CI (B11; .github/workflows/beta-window-live.yml, server/README.md "Beta tester window in CI").

  inputs   check the workflow input before anything is downloaded (exit 1 and an ::error:: line)
             beta_window_live.py inputs --tag TAG
  run      the cases on the server that unity_live_check.sh --serve-only left ready; writes DIR/beta-window-run.json as it goes
             beta_window_live.py run --work UL_WORK --out DIR
  report   the verdict and its cause: DIR/beta-window-live.md / .json, the job summary, exit 1 unless every check passed
             beta_window_live.py report --work UL_WORK --out DIR

The window. It is read from the server of the run: the last row of `tester.windows` in the installed beta_config.lua, in the zone of the installed
timezone_config.lua. No date of it is written here, so this check follows the config and cannot tell a wrong date from a right one: the job summary
shows the window it read, for the person who started the run to compare with the owner's decision. A window that is missing or makes no sense is a
failure with its cause.

The clock. The dates of the game are not changed. tfs runs under libfaketime (LD_PRELOAD, rate 1, zone America/Sao_Paulo, as launch_rehearsal.sh does), started a few minutes before a
boundary, and the boundary is crossed by waiting. Every time that counts here is of the tfs process: Lua's os.time (the window and `first_at`) and the
engine's time() (`players.lastlogin`). MariaDB stays on the real clock: no query of this path asks it for the time. The TEST ONLY script
beta_window_probe.lua writes the time the server saw at its start and at each login; the checks judge by that time, never by this script's own clock.

The runs, each one a new tfs on the same database:
  abertura     across `from`: cases 1, 2 (the row), 3 and 5
  fechamento   across `to`: case 4
  lancamento   a day after `to`, with `enabled = false` in the run's copy of beta_config.lua, the step docs/LAUNCH.md orders: the title is held
               back while that switch is on (beta_core.lua B.testerTitle), so it can only be worn here

The four sides. One login in the last minute before each boundary and one in the first minute after it. The config counts in minutes, so a boundary
that is one minute off, either way, puts one of the four on the wrong side.

A login counts when the server's own login event wrote it, the client got the game's login packet with that creature id and stayed in game, and
players.lastlogin holds that time.

Standard library only; no shell is started, so the tests run on Windows too (beta_window_live_test.py).
"""
import argparse
import asyncio
import calendar
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))

import boss_video_report as BV  # noqa: E402
import loadtest as L  # noqa: E402
import login_queue_live as LQ  # noqa: E402

ZONE = 'America/Sao_Paulo'
LUA = ('data', 'scripts', 'chaos')
PROBE = 'beta_window_probe.lua'
PROBE_AT = ('data', 'scripts', 'zz_beta_window_probe.lua')
PROBE_LINES = ('data', 'beta_window_probe.jsonl')
FAKETIME_DIRS = ('/usr/lib/x86_64-linux-gnu/faketime', '/usr/lib/faketime', '/usr/lib/aarch64-linux-gnu/faketime')
RUN_FILE = 'beta-window-run.json'
OP_PLATE, OP_TITLES = 248, 250     # chaos_constants.lua ChaosOpcodes.nameplate / .achievements (held by the test)
MINUTE = 60
DAY = 86400
SHORTEST = 15 * MINUTE     # the cases after the opening and the start before the end need this much window
WEEKDAYS = ('segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo')
STAY = 6           # s in game before a login counts
AGAIN = 8          # s to wait for a name plate
BEAT = 1.0         # s between two steps of a player in the title session
SAME = 5           # s: two times of one login (Lua, the row, players.lastlogin); under STAY, so never two logins. Which side of the window
                   # a login is on is judged by the server's own times, without this slack
BOOT_LIMIT = 420   # s for tfs to come up
TITLE_LINE = re.compile(r'(\d+)\|([^|]*)\|([0-9a-fA-F]{6}|)\|([^|]*)\|([^|]*)(\|p)?')

CASES = (
    ('0', 'Preparação: relógio, janela e banco'),
    ('1', 'Entrada antes da abertura não registra a conta; depois dela, registra'),
    ('2', 'Entrada dentro da janela registra a conta uma vez, e o título pode ser usado'),
    ('3', 'Segundo personagem da conta e nova entrada não duplicam a linha'),
    ('4', 'Entrada antes do fim da janela registra a conta; depois dele, não registra'),
    ('5', 'As moedas de teste chegam uma única vez por conta'),
)
# every check of a passing run, in the order of the report. One that never ran is a failure
CHECKS = (
    ('0.config', 'O beta_config.lua instalado, de onde saiu a janela, é o deste commit e tem a chave do beta ligada'),
    ('0.vazia', 'A tabela chaos_beta_testers começa vazia'),
    ('0.abertura', 'O servidor subiu na hora pedida e leu a mesma janela (abertura)'),
    ('0.limites', 'O servidor conta o primeiro e o último segundo da janela, e não os vizinhos'),
    ('0.fechamento', 'O servidor subiu na hora pedida e leu a mesma janela (fechamento)'),
    ('0.lancamento', 'O servidor subiu na hora pedida com a chave do beta desligada (lançamento)'),
    ('1.entrou', 'A conta entrou no jogo antes da abertura'),
    ('1.hora', 'O servidor viu essa entrada no último minuto antes da abertura'),
    ('1.linha', 'Nenhuma linha para a conta'),
    ('1.controle', 'O mesmo personagem entra no primeiro minuto da janela, e aí a linha aparece'),
    ('2.entrou', 'Uma conta nova entrou dentro da janela'),
    ('2.linha', 'Uma linha, com a hora que o servidor viu e o personagem que entrou'),
    ('2.antes', 'Durante o beta, com a chave ligada, a conta registrada ainda não tem o título'),
    ('2.lista', 'No lançamento, o servidor lista o título para a conta'),
    ('2.oculto', 'Escolher "none" tira o título ativo'),
    ('2.equipado', 'Escolher o título o torna ativo e grava a escolha'),
    ('2.placa', 'O próprio jogador e outro jogador recebem a placa com o título e a cor'),
    ('2.volta', 'O título continua ativo na entrada seguinte'),
    ('2.alheio', 'Uma conta que não foi registrada não tem o título e não consegue escolhê-lo'),
    ('3.segundo', 'O segundo personagem entrou, e a linha não mudou'),
    ('3.volta', 'O primeiro personagem entrou de novo, e a linha não mudou'),
    ('3.titulo', 'No lançamento, o segundo personagem da conta também tem o título'),
    ('3.tabela', 'No fim, a tabela tem só as contas que entraram na janela, uma linha cada'),
    ('4.controle', 'Uma conta entra no último minuto da janela e é registrada'),
    ('4.entrou', 'Outra conta entrou no jogo depois do fim'),
    ('4.hora', 'O servidor viu essa entrada no primeiro minuto depois do fim'),
    ('4.linha', 'Nenhuma linha para a conta'),
    ('5.credito', 'A primeira entrada credita o valor de beta_config.lua'),
    ('5.unica', 'Segundo personagem e nova entrada não creditam de novo'),
)
NOT_COVERED = (
    'Se a data da janela é a que o dono decidiu. O teste segue a configuração instalada; confira a janela no começo deste resumo.',
    'O mapa é o da base, não o da campanha: a gravação não lê o mapa.',
    'O wipe entre o beta e o lançamento não roda aqui. Quem guarda a tabela é o launch_wipe.py, com teste próprio.',
    'O cliente é um robô que fala o protocolo do jogo. A placa é conferida nos dados que o servidor manda, não na tela.',
)
RELEASE_TAG = re.compile(r'winpkg-[0-9]{1,6}')


class LiveError(Exception):
    """the run could not go on (not: a check failed)"""


# ------------------------------------------------------------------------------------------------ the facts of the code
def no_comments(text):
    return re.sub(r'--[^\n]*', '', text)


def window_rows(text):
    """the (from, to) texts of `windows = {...}`; a row this check cannot read is an error, never skipped: the last row is the open beta"""
    m = re.search(r'\bwindows\s*=\s*\{', text)
    if not m:
        raise LQ.CheckError('janela ausente: beta_config.lua não tem tester.windows')
    depth, end = 1, m.end()
    while depth and end < len(text):
        depth += {'{': 1, '}': -1}.get(text[end], 0)
        end += 1
    row = r'\{\s*from\s*=\s*"([^"]*)"\s*,\s*to\s*=\s*"([^"]*)"\s*,?\s*\}'
    body = text[m.end():end - 1]
    rest = re.sub(r'[\s,]+', ' ', re.sub(row, '', body)).strip()
    if rest:
        raise LQ.CheckError('janela inválida: tester.windows de beta_config.lua tem uma linha sem from e to: %s' % rest[:80])
    rows = re.findall(row, body)
    if not rows:
        raise LQ.CheckError('janela ausente: tester.windows de beta_config.lua está vazia')
    return rows


def window_time(text, offset):
    """as beta_core.lua B.parseTime, and a day that does not exist is refused"""
    try:
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}', text):
            raise ValueError
        return calendar.timegm(time.strptime(text, '%Y-%m-%d %H:%M')) - offset * 60
    except ValueError:
        raise LQ.CheckError('janela inválida: "%s" em beta_config.lua não é uma data AAAA-MM-DD HH:MM' % text)


def read_windows(text, offset):
    rows = window_rows(text)
    windows = [[window_time(t, offset) for t in row] for row in rows]
    for (a, b), row in zip(windows, rows):
        if b <= a:
            raise LQ.CheckError('janela inválida em beta_config.lua: o fim (%s) não vem depois da abertura (%s)' % (row[1], row[0]))
    if any(b >= windows[-1][0] for _, b in windows[:-1]):
        raise LQ.CheckError('janela inválida em beta_config.lua: a última linha (%s a %s) não começa depois das outras' % rows[-1])
    if windows[-1][1] - windows[-1][0] < SHORTEST:
        raise LQ.CheckError('janela inválida em beta_config.lua: %s a %s é curta demais para os casos (mínimo de %d minutos)' % (
            rows[-1] + (SHORTEST // MINUTE,)))
    return windows


def beta_facts(config_text, zone_text):
    """what beta_config.lua and timezone_config.lua say: the windows as unix times, the last one, the switch, the coins, the title"""
    text = no_comments(config_text)
    offset = re.search(r'\boffsetMinutes\s*=\s*(-?\d+)', no_comments(zone_text))
    enabled = re.search(r'^\tenabled\s*=\s*(true|false)\b', text, re.M)
    coins = re.search(r'^\tstarterCoins\s*=\s*(\d+)', text, re.M)
    title = re.search(r'\btitle\s*=\s*\{\s*key\s*=\s*"([^"]+)",\s*text\s*=\s*"([^"]+)",\s*color\s*=\s*"#([0-9a-fA-F]{6})"', text)
    if not offset:
        raise LQ.CheckError('timezone_config.lua mudou de forma: não deu para ler o fuso da janela')
    offset = int(offset.group(1))
    windows = read_windows(text, offset)
    if not (enabled and coins and title):
        raise LQ.CheckError('beta_config.lua mudou de forma: não deu para ler a chave, as moedas ou o título')
    return {'offset': offset, 'enabled': enabled.group(1) == 'true', 'coins': int(coins.group(1)), 'windows': windows, 'from': windows[-1][0],
            'to': windows[-1][1], 'key': title.group(1), 'title': title.group(2), 'color': title.group(3).lower()}


def installed_facts(work):
    """beta_facts of the server of the run: the files it was installed with, not the ones of the checkout"""
    texts = []
    for name in ('beta_config.lua', 'timezone_config.lua'):
        text = LQ.read(os.path.join(work, 'server', *LUA, name), '')
        if not text:
            raise LQ.CheckError('janela ausente: o servidor da run não tem %s' % name)
        texts.append(text)
    return beta_facts(*texts)


def local(epoch, offset, fmt='%d/%m/%Y %H:%M:%S'):
    return time.strftime(fmt, time.gmtime(epoch + offset * 60))


def day_text(epoch, offset):
    """'sexta, DD/MM/AAAA às HH:MM'"""
    return '%s, %s' % (WEEKDAYS[time.gmtime(epoch + offset * 60).tm_wday], local(epoch, offset, '%d/%m/%Y às %H:%M'))


def window_text(f):
    return 'abre %s; termina %s (horário de Brasília)' % (day_text(f['from'], f['offset']), day_text(f['to'], f['offset']))


def lead_of(boot):
    """seconds between the start of tfs and a boundary: the minute before it, twice the measured start and a reserve. No start may take longer than
    BOOT_LIMIT, so more than that and two minutes would only be waited out"""
    return int(min(BOOT_LIMIT + 2 * MINUTE, max(180, 2 * boot + 2 * MINUTE)))


def switch_off(text):
    """beta_config.lua with the beta switch off, as docs/LAUNCH.md orders for the launch"""
    out, n = re.subn(r'^(\tenabled\s*=\s*)true\b', r'\1false', text, flags=re.M)
    if n != 1:
        raise LiveError('beta_config.lua não tem uma única linha "enabled = true": a chave do beta não foi desligada')
    return out


# ------------------------------------------------------------------------------------------------ the cases
class Book:
    """the results, saved after each one, so a run cut in the middle still says how far it went"""

    def __init__(self, path=None):
        self.path = path
        self.data = {'checks': {}, 'logins': [], 'sides': [], 'errors': []}

    def save(self):
        if self.path:
            LQ.write(self.path, json.dumps(self.data, indent=1, ensure_ascii=False) + '\n')

    def check(self, key, ok, detail=''):
        self.data['checks'][key] = {'ok': bool(ok), 'detail': detail}
        self.save()
        print('   %s %s: %s' % ('ok  ' if ok else 'FAIL', key, detail), flush=True)

    def error(self, text):
        self.data['errors'].append(text)
        self.save()
        print('   ERROR ' + text, flush=True)

    def login(self, run, who, visit, offset):
        rec = visit.get('login') or {}
        self.data['logins'].append({'run': run, 'who': who, 'seen': rec.get('local') or 'não entrou', 'inside': rec.get('inside'),
                                    'lastlogin': local(visit['lastlogin'], offset) if visit.get('lastlogin') else None})
        self.save()


    def side(self, name, want, limit, seen, bad, rows):
        """one of the four sides of the window: when the server saw the login and what it left in the table"""
        self.data['sides'].append({'side': name, 'want': want, 'limit': limit, 'seen': seen or None, 'entered': not bad, 'rows': len(rows)})
        self.save()


def entry_problem(visit, who):
    """None when the login really happened, else what is missing"""
    rec = visit.get('login')
    if visit.get('error'):
        return 'não entrou no jogo: %s' % visit['error']
    if not visit.get('stayed'):
        return 'caiu do jogo em menos de %d s' % STAY
    if not rec:
        return 'o evento de login do servidor não viu a entrada'
    if not visit.get('arrived'):
        return 'o cliente não recebeu o próprio personagem'
    if (rec['account'], rec['player']) != (who['account_id'], who['player_id']):
        return 'o servidor viu outra conta ou outro personagem'
    if abs((visit.get('lastlogin') or 0) - rec['now']) > SAME:
        return 'players.lastlogin não tem a hora da entrada'
    return None


class Rehearsal:
    def __init__(self, live, facts, book):
        self.live, self.f, self.book = live, facts, book
        self.first = {}     # label -> the row a login of the window left

    # -------------------------------------------------------------- helpers
    def rows(self, who):
        return [r for r in self.live.testers() if r[0] == who['account_id']]

    def enter(self, run, who, titles=False):
        """(visit, problem); the login goes to the clock table"""
        visit = self.live.visit(who, titles)
        self.book.login(run, who['label'], visit, self.f['offset'])
        return visit, entry_problem(visit, who)

    def seen(self, visit):
        return (visit.get('login') or {}).get('now') or 0

    def recorded(self, visit, who):
        """'' when the account has one row and it is of this login, else what is wrong"""
        rows = self.rows(who)
        if len(rows) != 1:
            return '%s para a conta' % count(rows)
        if abs(rows[0][1] - self.seen(visit)) > SAME:
            return 'first_at é %s' % local(rows[0][1], self.f['offset'])
        if not self.f['from'] <= rows[0][1] <= self.f['to']:
            return 'first_at está fora da janela: %s' % local(rows[0][1], self.f['offset'])
        if rows[0][2] != who['player_id']:
            return 'player_id é de outro personagem'
        self.first[who['label']] = rows[0]
        return ''

    def when(self, visit):
        rec = visit.get('login')
        return 'entrada em %s, %s da janela' % (rec['local'], 'dentro' if rec['inside'] else 'fora') if rec else 'sem entrada'

    def boot(self, run, begin_of, target, beta):
        """starts tfs `lead` seconds before the target; once more with a longer lead when it came up too late"""
        lead = lead_of(self.live.boot_seconds)
        for last in (False, True):
            begin = begin_of(lead)
            up = self.live.start(run, begin)
            if self.live.clock() < target - 5:
                break
            if last:
                raise LiveError('o servidor levou %d s para subir e passou da hora do caso' % up['boot'])
            self.live.stop()
            lead = lead_of(up['boot'])
        rec, o = up['probe'], self.f['offset']
        bad = []
        if not begin <= rec['now'] <= begin + up['boot'] + 5:
            bad.append('o servidor viu %s, a run pediu %s' % (local(rec['now'], o), local(begin, o)))
        if rec['machine'] != o:
            bad.append('o fuso do processo é %s minutos, o jogo usa %d' % (rec['machine'], o))
        if rec['windows'] != self.f['windows']:
            bad.append('as janelas que o servidor leu não são as de beta_config.lua')
        if rec['beta'] != beta:
            bad.append('a chave do beta está %s' % ('ligada' if rec['beta'] else 'desligada'))
        self.book.check('0.' + run, not bad, '; '.join(bad) or 'relógio do servidor na partida: %s' % local(rec['now'], o))
        return rec

    # -------------------------------------------------------------- the runs
    def opening(self):
        f, live, book, people = self.f, self.live, self.book, self.live.people
        early, one, two = people['antes'], people['dentro'], people['dentro2']
        start = f['from']
        rec = self.boot('abertura', lambda lead: start - lead, start - MINUTE, True)
        book.check('0.limites', rec['edges'] == [False, True, True, False],
                   'um segundo antes, abertura, fim, um segundo depois: %s' % ', '.join('dentro' if e else 'fora' for e in rec['edges']))

        live.wait_until(start - MINUTE + 5)
        visit, bad = self.enter('abertura', early)
        book.check('1.entrou', not bad, bad or self.when(visit))
        book.check('1.hora', start - MINUTE <= self.seen(visit) < start and visit['login']['inside'] is False, self.when(visit))
        rows = self.rows(early)
        book.side('antes da abertura', 0, start, self.seen(visit), bad, rows)
        book.check('1.linha', not bad and not rows, '%s para a conta' % count(rows) if not bad else 'sem entrada provada, zero linhas não vale')
        live.wait_until(start + 3)
        visit, bad = self.enter('abertura', early)
        book.side('depois da abertura', 1, start, self.seen(visit), bad, self.rows(early))
        bad = bad or ('' if start <= self.seen(visit) <= start + MINUTE else 'fora do primeiro minuto: ' + self.when(visit)) or self.recorded(visit, early)
        book.check('1.controle', not bad, bad or self.when(visit))

        visit, bad = self.enter('abertura', one)
        inside = visit.get('login') and visit['login']['inside']
        book.check('2.entrou', not bad and inside, bad or self.when(visit))
        bad = bad or self.recorded(visit, one)
        book.check('2.linha', not bad, bad or 'first_at %s' % local(self.first[one['label']][1], f['offset']))
        coins, grants = live.coins(one)
        book.check('5.credito', coins == f['coins'] and grants == [f['coins']],
                   'saldo %s, concessões %s, esperado %d' % (coins, grants or 'nenhuma', f['coins']))

        for key, who in (('3.segundo', two), ('3.volta', one)):
            visit, bad = self.enter('abertura', who, who is one)
            rows = self.rows(one)
            same = one['label'] in self.first and rows == [self.first[one['label']]]
            book.check(key, not bad and same, bad or '%s; %s, %s' % (self.when(visit), count(rows), 'igual à primeira' if same else 'mudou'))
        held = visit.get('titles')      # of an account that has its row already
        book.check('2.antes', not bad and same and held is not None and f['title'] not in held, bad or (
            'o servidor não respondeu à janela de conquistas' if held is None else 'títulos da conta: %s' % names(held)))
        coins, grants = live.coins(one)
        book.check('5.unica', not bad and coins == f['coins'] and grants == [f['coins']],
                   'saldo %s, concessões %s, esperado %d' % (coins, grants or 'nenhuma', f['coins']))

    def closing(self):
        f, live, book, people = self.f, self.live, self.book, self.live.people
        edge, late = people['limite'], people['depois']
        end = f['to']
        self.boot('fechamento', lambda lead: end - lead, end - MINUTE, True)
        live.wait_until(end - MINUTE + 5)
        visit, bad = self.enter('fechamento', edge)
        book.side('antes do fim', 1, end, self.seen(visit), bad, self.rows(edge))
        bad = bad or ('' if end - MINUTE <= self.seen(visit) <= end else 'fora do último minuto: ' + self.when(visit)) or self.recorded(visit, edge)
        book.check('4.controle', not bad, bad or self.when(visit))
        live.wait_until(end + 5)
        visit, bad = self.enter('fechamento', late)
        book.check('4.entrou', not bad, bad or self.when(visit))
        book.check('4.hora', end < self.seen(visit) <= end + MINUTE and visit['login']['inside'] is False, self.when(visit))
        rows = self.rows(late)
        book.side('depois do fim', 0, end, self.seen(visit), bad, rows)
        book.check('4.linha', not bad and not rows, '%s para a conta' % count(rows) if not bad else 'sem entrada provada, zero linhas não vale')

    def launch(self):
        f, live, book, people = self.f, self.live, self.book, self.live.people
        main, second, other = people['dentro'], people['dentro2'], people['depois']
        live.beta_off()
        begin = f['to'] + DAY
        self.boot('lancamento', lambda lead: begin, begin + 900, False)
        t = live.titles(main, second, other, f['title'])
        for label, rec in t.get('logins', []):
            book.login('lancamento', label, {'login': rec}, f['offset'])
        if t.get('error'):
            book.error('lançamento: %s' % t['error'])
        title, plate = f['title'], [f['title'], f['color']]
        if 'held' in t:
            book.check('2.lista', title in t['held'], 'títulos da conta: %s' % names(t['held']))
        if 'none' in t:
            book.check('2.oculto', t['none'] == '', 'título ativo: %s' % (t['none'] or 'nenhum'))
        if 'picked' in t:
            book.check('2.equipado', t['picked'] == title and t['choice'] == f['key'],
                       'título ativo: %s; escolha gravada: %s' % (t['picked'] or 'nenhum', t['choice'] or 'nenhuma'))
            book.check('2.placa', t['plate_self'] == plate and t['plate_other'] == plate,
                       'placa para si: %s; para outro jogador: %s' % (plate_text(t['plate_self']), plate_text(t['plate_other'])))
        if 'again' in t:
            book.check('2.volta', t['again'] == title and t['again_plate'] == plate, 'título ativo: %s; placa para outro jogador: %s' % (
                t['again'] or 'nenhum', plate_text(t['again_plate'])))
        if 'other_held' in t:
            book.check('2.alheio', title not in t['other_held'] and t['other_picked'] != title,
                       'títulos: %s; ativo depois de pedir: %s' % (names(t['other_held']), t['other_picked'] or 'nenhum'))
        if 'second_held' in t:
            book.check('3.titulo', title in t['second_held'], 'títulos: %s' % names(t['second_held']))
        rows = live.testers()
        want = sorted(people[k]['account_id'] for k in ('antes', 'dentro', 'limite'))
        book.check('3.tabela', sorted(r[0] for r in rows) == want, '%s, esperadas %d' % (count(rows), len(want)))

    def all(self):
        """every run, also after one that broke: each one is evidence of its own"""
        f, book = self.f, self.book
        book.data['facts'] = f
        same = self.live.installed_config()
        book.check('0.config', same and f['enabled'], ('igual ao do commit' if same else 'o arquivo instalado é outro') +
                   ', chave ' + ('ligada' if f['enabled'] else 'desligada: sem ela os casos de moedas e de título não valem'))
        rows = self.live.testers()
        book.check('0.vazia', not rows, count(rows))
        for name, run in (('abertura', self.opening), ('fechamento', self.closing), ('lançamento', self.launch)):
            print('== ' + name, flush=True)
            try:
                run()
            except (LiveError, OSError, subprocess.SubprocessError) as e:
                book.error('%s: %s' % (name, self.live.clean(str(e) or type(e).__name__)))
            finally:
                self.live.stop()


# ------------------------------------------------------------------------------------------------ the game client
class Client(L.Bot):
    """one character in game (the login, the cipher and the guard answer of loadtest.py) that reads its titles and the name plates"""

    def __init__(self, index, net, n_rsa, who):
        super().__init__(index, net, n_rsa, {})
        self.account, self.password, self.name = who['account'], who['password'], who['name']
        self.abort_at = None
        self.online, self.task, self.goodbye = False, None, None
        self.states, self.plates, self.partial = [], {}, None
        self.start = b''      # the first bytes of the game: the login packet is in them

    async def open(self, port):
        conn = await super().open(port)
        plain_of = conn.decrypt

        def decrypt(body):
            plain = plain_of(body)
            self.feed(plain)
            return plain
        conn.decrypt = decrypt
        return conn

    def arrived(self, cid):
        """the game's login packet (0x17, creature id) came; behind the guard it is not the first thing in its message"""
        return b'\x17' + cid.to_bytes(4, 'little') in self.start

    def feed(self, plain):
        if len(self.start) < 200000:
            self.start += plain
        for op, take in ((OP_PLATE, self.plate), (OP_TITLES, self.state)):
            mark = bytes([0x32, op])
            i = plain.find(mark)
            while i >= 0:
                if i + 4 <= len(plain):
                    n = int.from_bytes(plain[i + 2:i + 4], 'little')
                    if i + 4 + n <= len(plain):
                        take(plain[i + 4:i + 4 + n])
                i = plain.find(mark, i + 1)

    def plate(self, body):
        for line in body.decode('latin-1').split('\n'):
            m = TITLE_LINE.fullmatch(line)
            if m:
                self.plates[int(m.group(1))] = [m.group(2), m.group(3).lower()]

    def state(self, body):
        """a JSON message, whole or in the parts of Chaos.sendChunked (S, P ..., E)"""
        head = body[:1]
        if head == b'S':
            self.partial = body[1:]
            return
        if head in (b'P', b'E') and self.partial is not None:
            self.partial += body[1:]
            if head == b'P':
                return
            body, self.partial = self.partial, None
        try:
            msg = json.loads(body.decode('utf-8', 'replace'))
        except ValueError:
            return
        if isinstance(msg, dict) and msg.get('action') == 'state' and isinstance(msg.get('data'), dict):
            self.states.append(msg['data'])

    async def enter(self):
        session, world = await self.login_server()
        self.conn = await self.enter_game(session, world)
        self.online = True
        self.task = asyncio.ensure_future(self.pump())

    async def pump(self):
        try:
            while True:
                body = await self.conn.read_message()
                try:
                    plain = self.conn.decrypt(body)
                except Exception:  # noqa: BLE001 - one unreadable message does not end the watch for the end of the connection
                    continue
                self.goodbye = L.disconnect_text(plain) or self.goodbye
                if self.guard_wait:
                    nonce = L.find_challenge(plain)
                    if nonce is not None:
                        self.send_guard_answer(self.conn, nonce)
        except (asyncio.IncompleteReadError, OSError):
            self.online = False

    async def stay(self, seconds, until=None):
        """in game for `seconds` (or until `until()` is true), answering for itself; True while the server keeps the connection"""
        end = time.monotonic() + seconds
        ping = 0
        while self.online and time.monotonic() < end and not (until and until()):
            if time.monotonic() >= ping:
                self.conn.send(b'\x1E')
                ping = time.monotonic() + 2
            await asyncio.sleep(0.1)
        return self.online

    async def ask(self, seconds=12):
        """the server's answer to the Achievements window: its titles and the active one"""
        self.states = []
        for _ in range(int(seconds / 3)):
            self.send_json('get', {})
            await self.stay(3, lambda: self.states)
            if self.states:
                break
        if not self.states:
            raise LiveError('o servidor não respondeu à janela de conquistas')
        return self.states[-1]

    def send_json(self, action, data):
        self.conn.send(b'\x32' + bytes([OP_TITLES]) + L.string(json.dumps({'action': action, 'data': data}, separators=(',', ':'))))

    async def pick(self, title):
        """asks for a title as the window's selector does; what is active afterwards"""
        await self.stay(BEAT)      # the selector takes one request each 500 ms
        self.send_json('title', {'title': title})
        await self.stay(BEAT)
        return (await self.ask()).get('activeTitle') or ''

    async def leave(self):
        if self.conn and self.online:
            self.conn.send(b'\x14')
            end = time.monotonic() + 8
            while self.online and time.monotonic() < end:
                await asyncio.sleep(0.1)
        if self.task:
            self.task.cancel()
        if self.conn:
            self.conn.w.close()


def held_titles(state):
    rows = state.get('heldTitles')
    return [str(t.get('text')) for t in rows if isinstance(t, dict)] if isinstance(rows, list) else []


class Net:
    """what loadtest.Bot reads of its arguments"""
    host, game_port, login_timeout, client_build = '127.0.0.1', 0, 30, 1
    client_id = (L.GUARD_TAG << 16) | 1
    no_source_ips = False      # an address of its own (127.0.x.y) for each character

    def __init__(self, port, guard):
        self.port, self.guard_key = port, guard


# ------------------------------------------------------------------------------------------------ the server of the run
def gone(pid):
    """the process ended (a zombie nobody collected has ended too)"""
    stat = LQ.read('/proc/%d/stat' % pid, '')
    return not stat or stat.rpartition(')')[2].split()[:1] == ['Z']


def port_open(port):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(('127.0.0.1', port)) == 0


class Live:
    """tfs under the shifted clock, its database and the clients. Only the server folder and the database of UL_WORK are touched"""

    def __init__(self, work, facts):
        self.work, self.f = work, facts
        self.server = os.path.join(work, 'server')
        try:
            srv = LQ.server_facts(work)
            config = LQ.read(os.path.join(self.server, 'config.lua'))
            self.ports = [int(LQ.config_value(config, k)) for k in ('loginProtocolPort', 'gameProtocolPort')]
            self.sock = LQ.read(os.path.join(work, 'run', 'mariadb.sockpath')).strip()
        except (LQ.CheckError, OSError) as e:
            raise LiveError('o servidor do teste não está pronto: %s' % e)
        self.lib = next((p for p in (os.path.join(d, 'libfaketime.so.1') for d in FAKETIME_DIRS) if os.path.exists(p)), None)
        if not self.lib:
            raise LiveError('libfaketime.so.1 não está instalada (apt-get install faketime)')
        guard = srv['env']['CHAOS_CLIENT_KEY']
        self.env = dict(os.environ, TZ=ZONE, CHAOS_CLIENT_KEY=guard, LD_PRELOAD=self.lib, FAKETIME_DONT_FAKE_MONOTONIC='1')
        self.net = Net(int(srv['port']), bytes.fromhex(guard))
        self.n_rsa = L.modulus_from_pem(srv['key'])
        self.secrets = [guard, srv['env']['CHAOS_DB_PASS']]
        mark = re.search(r'^tfs start\t(\d+)$', LQ.read(os.path.join(work, 'times.txt'), ''), re.M)
        self.boot_seconds = int(mark.group(1)) if mark else 60
        self.pid_file = os.path.join(work, 'run', 'tfs.pid')
        self.lines = os.path.join(self.server, *PROBE_LINES)
        self.proc = self.begin = self.born = None
        self.visits = 0
        self.people = {}

    def clean(self, text):
        return BV.redact(text, self.secrets)

    # -------------------------------------------------------------- the database
    def sql(self, statements):
        p = subprocess.run(['mariadb', '--no-defaults', '--socket=' + self.sock, '-uroot', '-N', '-B', 'chaos'], input=statements.encode(),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        if p.returncode:
            raise LiveError('o banco recusou uma consulta: %s' % self.clean(p.stderr.decode('utf-8', 'replace').strip()[-300:]))
        return [line.split('\t') for line in p.stdout.decode('utf-8', 'replace').splitlines()]

    def make_people(self):
        """four accounts, five characters, as the website makes them (new_newbie of unity_live_check.sh): never logged in"""
        tag = secrets.token_hex(4)
        for account, chars in (('a', (('antes', 'Conta 1', 'Janela Antes'),)),
                               ('d', (('dentro', 'Conta 2', 'Janela Dentro'), ('dentro2', 'Conta 2, segundo personagem', 'Janela Segundo'))),
                               ('l', (('limite', 'Conta 3', 'Janela Limite'),)), ('z', (('depois', 'Conta 4', 'Janela Depois'),))):
            name, password = 'bwl%s%s' % (account, tag), secrets.token_hex(12)
            self.secrets += [name, password]
            self.sql("INSERT INTO accounts (name, password, type, creation) VALUES ('%s', SHA1('%s'), 1, UNIX_TIMESTAMP());" % (name, password))
            for key, label, char in chars:
                self.sql("INSERT INTO players (name, group_id, account_id, vocation, level, experience, health, healthmax, mana, manamax, cap, soul, "
                         "sex, looktype, lookhead, lookbody, looklegs, lookfeet, lookaddons, town_id, posx, posy, posz, lastlogin) SELECT '%s', 1, id, "
                         "1, 1, 0, 150, 150, 0, 0, 400, 100, 1, 128, 78, 68, 58, 76, 3, 2, 0, 0, 0, 0 FROM accounts WHERE name = '%s';" % (char, name))
                ids = self.sql("SELECT account_id, id FROM players WHERE name = '%s';" % char)
                self.people[key] = {'label': label, 'account': name, 'password': password, 'name': char,
                                    'account_id': int(ids[0][0]), 'player_id': int(ids[0][1])}

    def testers(self):
        return [tuple(int(v) for v in row) for row in self.sql('SELECT account_id, first_at, player_id FROM chaos_beta_testers ORDER BY account_id;')]

    def coins(self, who):
        """(balance or None, the grants of the account)"""
        have = self.sql('SELECT coins FROM chaos_shop_coins WHERE account_id = %d;' % who['account_id'])
        grants = self.sql('SELECT coins FROM chaos_beta_grants WHERE account_id = %d;' % who['account_id'])
        return int(have[0][0]) if have else None, [int(r[0]) for r in grants]

    # -------------------------------------------------------------- tfs
    def installed_config(self):
        return LQ.read(os.path.join(self.server, *LUA, 'beta_config.lua'), '') == LQ.read(os.path.join(REPO, 'server', *LUA, 'beta_config.lua'))

    def beta_off(self):
        path = os.path.join(self.server, *LUA, 'beta_config.lua')
        LQ.write(path, switch_off(LQ.read(path)))

    def stop_base(self):
        """the tfs that unity_live_check.sh left running on the real clock goes down; nobody logged into it"""
        pid = LQ.read(self.pid_file, '').strip()
        if pid.isdigit() and not gone(int(pid)):
            os.kill(int(pid), signal.SIGTERM)
            end = time.monotonic() + 60
            while not gone(int(pid)):
                if time.monotonic() > end:
                    os.kill(int(pid), signal.SIGKILL)
                    break
                time.sleep(0.5)
        LQ.write(self.pid_file, '')

    def start(self, run, begin):
        """tfs with its clock at `begin` (unix time): {'probe': the server's own start line, 'boot': seconds}"""
        end = time.monotonic() + 30
        while any(port_open(p) for p in self.ports):
            if time.monotonic() > end:
                raise LiveError('a porta do jogo ainda está em uso: outro servidor está no ar')
            time.sleep(0.5)
        if os.path.exists(self.lines):
            os.remove(self.lines)
        log = os.path.join(self.work, 'tfs-%s.log' % run)
        env = dict(self.env, FAKETIME='@' + local(begin, self.f['offset'], '%Y-%m-%d %H:%M:%S'))
        with open(log, 'wb') as out:
            self.proc = subprocess.Popen(['./tfs'], cwd=self.server, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                         start_new_session=True)
        self.begin, self.born = begin, time.monotonic()
        LQ.write(self.pid_file, '%d\n' % self.proc.pid)      # unity_live_check.sh --stop ends this one if the step is cut
        while not ('Server Online' in LQ.read(log, '') and all(port_open(p) for p in self.ports) and self.probe('start')):
            if self.proc.poll() is not None:
                raise LiveError('o tfs parou ao subir (exit %s)' % self.proc.returncode)
            if time.monotonic() - self.born > BOOT_LIMIT:
                raise LiveError('o tfs não ficou no ar em %d s, ou a sonda Lua não carregou' % BOOT_LIMIT)
            time.sleep(1)
        self.boot_seconds = int(time.monotonic() - self.born) + 1
        return {'probe': self.probe('start')[0], 'boot': self.boot_seconds}

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(60)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(10)
        self.proc = None
        LQ.write(self.pid_file, '')

    def clock(self):
        """the server's clock as it should be; the checks use what the server wrote"""
        return self.begin + time.monotonic() - self.born

    def wait_until(self, epoch):
        while self.clock() < epoch:
            if self.proc.poll() is not None:
                raise LiveError('o tfs parou enquanto o teste esperava a hora (exit %s)' % self.proc.returncode)
            time.sleep(min(1, max(0.05, epoch - self.clock())))

    def probe(self, kind):
        out = []
        for line in LQ.read(self.lines, '').splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue       # the line being written now
            if rec.get('kind') == kind:
                out.append(rec)
        return out

    # -------------------------------------------------------------- logins
    def client(self, who):
        self.visits += 1
        return Client(self.visits, self.net, self.n_rsa, who)

    def reason(self, client, e):
        text = str(e) if isinstance(e, LiveError) else L.failure_reason(client.stage, e)
        return self.clean(text + (' (%s)' % client.goodbye if client.goodbye else ''))

    def visit(self, who, titles=False):
        """one login, STAY seconds in game, logout: {'stayed', 'login': the server's line, 'arrived', 'lastlogin', 'error'}, with `titles` also the
        titles the server lists for the character, None when it did not answer"""
        async def go(client):
            try:
                await client.enter()
                got = {'stayed': await client.stay(STAY)}
                if titles and got['stayed']:
                    try:
                        got['titles'] = held_titles(await client.ask())
                    except LiveError:
                        got['titles'] = None
                return got
            except Exception as e:  # noqa: BLE001 - every failure is a result of the test
                return {'error': self.reason(client, e)}
            finally:
                await client.leave()
        seen = len(self.probe('login'))
        for _ in range(3):
            client = self.client(who)
            out = asyncio.run(go(client))
            if not out.get('error'):
                break
            time.sleep(2 * BEAT)
        mine = [r for r in self.probe('login')[seen:] if r['player'] == who['player_id']]
        out['login'] = mine[-1] if mine else None
        out['arrived'] = bool(mine) and client.arrived(mine[-1]['cid'])
        out['lastlogin'] = self.last_login(who, out['login']['now'] if mine else 0)
        return out

    def last_login(self, who, want):
        """players.lastlogin once the logout saved it; want = 0: nobody saw a login, nothing to wait for"""
        for _ in range(20 if want else 1):
            row = self.sql('SELECT lastlogin, (SELECT COUNT(*) FROM players_online WHERE player_id = %d) FROM players WHERE id = %d;' % (
                who['player_id'], who['player_id']))[0]
            if row[1] == '0' and abs(int(row[0]) - want) <= SAME:
                break
            time.sleep(0.5)
        return int(row[0])

    def titles(self, main, second, other, title):
        """the title worn by `main` with `other` beside it; what each step saw, as far as it got"""
        out = {}

        async def enter(client, who):
            """in game, with the creature id the server gave: the name plates carry it"""
            await client.enter()
            await client.stay(3 * BEAT)
            mine = [r['cid'] for r in self.probe('login') if r['player'] == who['player_id']]
            if not mine or not client.arrived(mine[-1]):
                raise LiveError('%s não entrou no jogo' % who['label'])
            client.cid = mine[-1]

        async def go():
            watcher, first, again = self.client(other), self.client(main), self.client(main)
            alt, at = self.client(second), watcher
            try:
                await enter(watcher, other)
                at = first
                await enter(first, main)
                out['held'] = held_titles(await first.ask())
                out['none'] = await first.pick('none')
                first.plates, watcher.plates = {}, {}
                out['picked'] = await first.pick(title)
                await first.stay(AGAIN, lambda: first.cid in first.plates and first.cid in watcher.plates)
                out['plate_self'], out['plate_other'] = first.plates.get(first.cid), watcher.plates.get(first.cid)
                key = self.sql('SELECT title_key FROM chaos_player_titles WHERE player_id = %d;' % main['player_id'])
                out['choice'] = key[0][0] if key else ''
                await first.leave()
                at = watcher
                out['other_held'] = held_titles(await watcher.ask())
                out['other_picked'] = await watcher.pick(title)
                at = again
                watcher.plates = {}      # the creature id may be the one of the login before: only a plate sent from now on counts
                await enter(again, main)
                await again.stay(AGAIN, lambda: again.cid in watcher.plates)
                active = (await again.ask()).get('activeTitle') or ''
                out['again'], out['again_plate'] = active, watcher.plates.get(again.cid)
                await again.leave()
                at = alt
                await enter(alt, second)
                out['second_held'] = held_titles(await alt.ask())
            except Exception as e:  # noqa: BLE001 - every failure is a result of the test
                out['error'] = self.reason(at, e)
            finally:
                for c in (first, again, alt, watcher):
                    await c.leave()
        asyncio.run(go())
        labels = {p['player_id']: p['label'] for p in self.people.values()}
        out['logins'] = [(labels.get(r['player'], '?'), r) for r in self.probe('login')]
        return out


def run_all(work, out):
    book = Book(os.path.join(out, RUN_FILE))
    book.save()
    try:
        facts = book.data['facts'] = installed_facts(work)      # first of all: the summary shows the window whatever happens next
        book.save()
        print('== janela lida: ' + window_text(facts), flush=True)
        live = Live(work, facts)
        live.stop_base()
        shutil.copyfile(os.path.join(HERE, PROBE), os.path.join(live.server, *PROBE_AT))
        live.make_people()
        Rehearsal(live, facts, book).all()
    except (LiveError, LQ.CheckError, OSError, subprocess.SubprocessError) as e:
        book.error(str(e) or type(e).__name__)
    return book.data


# ------------------------------------------------------------------------------------------------ report
def causes(run):
    """why the run is red, the first cause first; [] when every check passed"""
    if run is None:
        return ['o servidor não subiu: nenhum caso rodou (veja o log do passo "Start the server")']
    done = run['checks']
    out = list(run['errors'])
    out += ['%s, não se confirmou: "%s" (%s)' % ('caso ' + key[0] if key[0] != '0' else 'preparação', text, done[key]['detail'])
            for key, text in CHECKS if key in done and not done[key]['ok']]
    missing = [key for key, _ in CHECKS if key not in done]
    if missing:
        out.append('%d conferência(s) não rodaram: %s' % (len(missing), ', '.join(missing)))
    return out


def names(held):
    return ', '.join(held) if held else 'nenhum'


def count(rows):
    return '1 linha' if len(rows) == 1 else '%d linhas' % len(rows)


def plate_text(plate):
    return '%s #%s' % tuple(plate) if plate and plate[0] else 'sem título' if plate else 'não veio'


def cell(text):
    return str(text).replace('|', '/').replace('\n', ' ')


def window_part(f):
    """the window this run followed, for the person who started it to compare with the owner's decision"""
    if not f:
        return ['## Janela lida da configuração instalada', '', '**Nenhuma: a janela não foi lida.** A causa está acima.', '']
    return ['## Janela lida da configuração instalada', '', '| Abre (Brasília) | Termina (Brasília) |', '|---|---|',
            '| **%s** | **%s** |' % (day_text(f['from'], f['offset']), day_text(f['to'], f['offset'])), '',
            '**Confira com a decisão do dono.** O teste segue a configuração: uma data errada nela não deixa a run vermelha. Os dois limites contam '
            'como dentro da janela.', '']


def sides_part(sides, offset):
    md = ['', '## Os quatro lados da janela', '', '| Entrada | Limite | Hora do servidor (Brasília) | Entrou | Linhas da conta | Esperado |',
          '|---|---|---|---|---|---|']
    for s in sides:
        gap = s['seen'] - s['limit'] if s['seen'] else 0
        md.append('| %s | %s | %s | %s | %d | %d |' % (
            s['side'], local(s['limit'], offset), '%s (%d s %s)' % (local(s['seen'], offset), abs(gap), 'antes' if gap < 0 else 'depois')
            if s['seen'] else 'não viu', 'sim' if s['entered'] else 'não', s['rows'], s['want']))
    return md if sides else md[:3] + ['Nenhum: a run parou antes.']


def build_report(run, engine, commit=''):
    bad = causes(run)
    done = (run or {}).get('checks', {})
    f = (run or {}).get('facts')
    md = ['# Título "Beta Tester" na janela do beta (B11)', '',
          '**PASSOU**: só quem entrou na janela foi registrado, uma vez por conta, e o título foi usado' if not bad else '**FALHOU**: ' + '; '.join(bad), '']
    md += window_part(f)
    md += ['- Pacote da engine: %s' % (engine.strip() or 'nenhum'), '- Commit do teste: %s' % (commit or 'não informado'),
           '- Relógio do servidor deslocado com libfaketime; as datas do jogo não mudaram',
           '- O título só aparece com a chave do beta desligada (regra de `beta_core.lua`). Por isso ele é testado na partida `lancamento`, um dia '
           'depois do fim, com a chave desligada só na cópia da run']
    md += sides_part((run or {}).get('sides') or [], f['offset'] if f else 0) + ['', '## Horas que o servidor viu em cada entrada', '']
    logins = (run or {}).get('logins')
    if logins:
        md += ['| Partida | Quem | Hora do servidor (Brasília) | Na janela | `players.lastlogin` |', '|---|---|---|---|---|']
        md += ['| %s | %s | %s | %s | %s |' % (r['run'], cell(r['who']), cell(r['seen']), {True: 'sim', False: 'não'}.get(r['inside'], '?'),
                                               r['lastlogin'] or 'não lido') for r in logins]
    else:
        md.append('Nenhuma entrada.')
    for number, title in CASES:
        rows = [(key, text) for key, text in CHECKS if key.startswith(number + '.')]
        good = all(done.get(key, {}).get('ok') for key, _ in rows)
        md += ['', '## %s%s: %s' % ('Caso %s. ' % number if number != '0' else '', title, 'PASSOU' if good else 'FALHOU'), '',
               '| Conferência | Resultado | O que o teste viu |', '|---|---|---|']
        for key, text in rows:
            r = done.get(key)
            md.append('| %s | %s | %s |' % (cell(text), 'não rodou' if not r else 'ok' if r['ok'] else '**FALHOU**', cell(r['detail']) if r else ''))
    md += ['', '## O que este teste não cobre', ''] + ['- ' + t for t in NOT_COVERED]
    return bad, '\n'.join(md) + '\n', {'ok': not bad, 'causes': bad, 'engine': engine.strip(), 'commit': commit, 'run': run}


def console_tail(work):
    """the last lines of each tfs of the run, secrets and lines with a sensitive word cut"""
    password = re.search(r'^mysqlPass\s*=\s*"([^"]+)"', LQ.read(os.path.join(work, 'server', 'config.lua'), ''), re.M)
    out = []
    for name in ('tfs.log', 'tfs-abertura.log', 'tfs-fechamento.log', 'tfs-lancamento.log'):
        log = LQ.read(os.path.join(work, name), '')
        if log:
            out.append('== %s\n%s' % (name, BV.scrub_console(log, [password.group(1)] if password else [], 150)))
    return '\n'.join(out)


def add_summary(text):
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8', newline='\n') as f:
            f.write(text)


# ------------------------------------------------------------------------------------------------ main
def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('inputs').add_argument('--tag', default='')
    for cmd in ('run', 'report'):
        q = sub.add_parser(cmd)
        q.add_argument('--work', required=True)
        q.add_argument('--out', required=True)
    a = p.parse_args(argv)

    if a.cmd == 'inputs':
        if a.tag and not RELEASE_TAG.fullmatch(a.tag):
            why = 'release_tag deve ser winpkg-N (vazio: o mais novo)'
            print(LQ.error_line(why))
            add_summary('# Título "Beta Tester" na janela do beta (B11)\n\n**FALHOU**: %s\n' % why)
            return 1
        return 0

    os.makedirs(a.out, exist_ok=True)
    if a.cmd == 'run':
        return 1 if causes(run_all(os.path.abspath(a.work), a.out)) else 0

    bad, md, data = build_report(LQ.load_json(os.path.join(a.out, RUN_FILE)), LQ.read(os.path.join(a.work, 'engine.txt'), ''), os.environ.get('GITHUB_SHA', ''))
    LQ.write(os.path.join(a.out, 'beta-window-live.md'), md)
    LQ.write(os.path.join(a.out, 'beta-window-live.json'), json.dumps(data, indent=1, ensure_ascii=False) + '\n')
    tail = console_tail(a.work)
    if tail:
        LQ.write(os.path.join(a.out, 'server-console-tail.txt'), tail)
    add_summary(md)
    print(LQ.error_line('; '.join(bad)) if bad else 'o B11 passou')
    facts = (data['run'] or {}).get('facts')
    if facts:      # on the run's page too, beside the verdict
        print('::notice::Janela lida, confira com a decisão do dono: ' + window_text(facts))
    return 1 if bad else 0


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
