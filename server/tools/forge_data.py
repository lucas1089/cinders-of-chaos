#!/usr/bin/env python3
"""Player data for the Forge (O1149, server/README.md "Player data for the Forge (O1149)"): chaos-ctl.sh forge-data.

One read-only look at the balance telemetry, packed into one line of text the owner copies from the admin app and pastes into the
Forge (window "Jogadores"): where characters die and hunt on the map, the hunts and how much they are used, the bosses that appear,
fall and kill, the spells cast by each class and the gold won and spent (O1153). Sums only: no name, account, id, IP or number of characters is read.

  forge_data.py --sql [--days N] [--now T]                         the SELECT script (one mysql call, every row tagged)
  forge_data.py [--days N] [--now T] [--server DIR] [--text] < rows     the line, or a short summary in pt-BR
  forge_data.py --error CODE [--text]
The line: FORGE1:CRC32:BASE64(zlib(JSON)): with the last colon, so words round it in a copied text do no harm. unpack() reads it back (the Forge imports this file). Run with python3 -I."""
import base64
import binascii
import json
import os
import re
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_health as gh  # noqa: E402
import newplayer_report as npr  # noqa: E402

DEFAULT_DAYS = 30
MAX_DAYS = gh.MAX_DAYS
MARK = 'FORGE1'
SQUARES = 5000          # squares of the map in one line; the rest is left out and counted (the admin app copies at most 100,000 letters)
MOST = 8 * 1024 * 1024  # a line that unpacks to more than this is refused
T = 'chaos_telemetry_'


def build_sql(days, now):
    """Every number comes from this file or is a checked integer; no text from outside."""
    days, now = gh.check_days(days), int(now)
    since, day = gh.since_of(days, now), (now // 86400 - days + 1) * 86400
    parts = [
        "SELECT 'pl', `cx`, `cy`, `z`, SUM(`deaths`) AS `d`, SUM(`hunt_seconds`) AS `s` FROM `%splace` WHERE `at` >= %d GROUP BY `cx`, `cy`, `z` "
        "ORDER BY `d` DESC, `s` DESC LIMIT %d" % (T, day, SQUARES),
        "SELECT 'pn', COUNT(*) FROM (SELECT 1 FROM `%splace` WHERE `at` >= %d GROUP BY `cx`, `cy`, `z`) `q`" % (T, day),
        "SELECT 'hu', `area`, SUM(`hunt_seconds`), SUM(`kills`) FROM `%sarea` WHERE `at` >= %d GROUP BY `area`" % (T, since),
        "SELECT 'da', `area`, SUM(`deaths`) FROM `%sdeaths` WHERE `at` >= %d GROUP BY `area`" % (T, since),
        "SELECT 'ki', `killer`, SUM(`deaths`) AS `d` FROM `%sdeaths` WHERE `at` >= %d GROUP BY `killer` ORDER BY `d` DESC LIMIT 300" % (T, since),
        "SELECT 'fi', `boss`, SUM(`seen`), SUM(`kills`), SUM(`fallen`) FROM `%sfight` WHERE `at` >= %d GROUP BY `boss`" % (T, day),
        "SELECT 'ca', `voc`, `spell`, SUM(`casts`) FROM `%scasts` WHERE `at` >= %d GROUP BY `voc`, `spell`" % (T, since),
        # one sample stands for 5 minutes of every character online (telemetry_config.lua sampleSeconds)
        "SELECT 'on', `band`, `voc`, SUM(`online_sum`) * 300 FROM `%sonline` WHERE `at` >= %d AND `band` <> 'all' GROUP BY `band`, `voc`" % (T, since),
        # O1153, the economy simulator: gold in and out by source and level band
        "SELECT 'go', `flow`, `source`, `band`, SUM(`gold`) FROM `%seconomy` WHERE `at` >= %d GROUP BY `flow`, `source`, `band`" % (T, since),
    ]
    return ';\n'.join(parts) + ';'


def parse(lines):
    out = {k: [] for k in ('pl', 'pn', 'hu', 'da', 'ki', 'fi', 'ca', 'on', 'go')}
    for line in lines:
        p = line.rstrip('\r\n').split('\t')
        if len(p) > 1 and p[0] in out:
            out[p[0]].append([npr.unescape_mysql(q) for q in p[1:]])
    return out


def marks(path):
    """name -> [x, y, z] of the hunts of data/chaos_poi.lua"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return {}
    out = {}
    for m in re.finditer(r'\{k = "hunt",([^\n]*?)\bn = "((?:[^"\\]|\\.)*)"', text):
        at = [re.search(r'\b%s = (\d+)' % c, m.group(1)) for c in 'xyz']
        if all(at):
            out.setdefault(gh.clip(m.group(2).replace('\\"', '"').replace('\\\\', '\\')), [int(q.group(1)) for q in at])
    return out


def world_of(server):
    """the world in play: the record install_world.py writes, else the map's name"""
    out = {'name': '', 'map': '', 'sha': ''}
    try:
        with open(os.path.join(server, 'data', 'world', 'chaos_world.json'), encoding='utf-8') as f:
            d = json.load(f)
        out['name'], out['sha'] = str(d.get('name') or '')[:80], str(d.get('map_sha256') or '')[:64]
    except (OSError, ValueError, AttributeError):
        pass
    try:
        with open(os.path.join(server, 'config.lua'), encoding='utf-8', errors='replace') as f:
            m = re.search(r'^\s*mapName\s*=\s*"([^"]{1,80})"', f.read(), re.M)
        out['map'] = m.group(1) if m else ''
    except OSError:
        pass
    return out


def cell_of(server):
    try:
        with open(os.path.join(server, 'data', 'scripts', 'chaos', 'telemetry_config.lua'), encoding='utf-8') as f:
            m = re.search(r'^\s*placeCell = (\d{1,3})\b', f.read(), re.M)
        return max(1, int(m.group(1))) if m else 8
    except OSError:
        return 8


def report(rows, days, now, server=''):
    n = gh.num
    dead = {r[0]: n(r[1]) for r in rows['da'] if len(r) > 1}
    known = marks(os.path.join(server, 'data', 'chaos_poi.lua'))
    hunts = {k: [k, 0, 0, dead.get(k, 0), at] for k, at in known.items()}
    for r in rows['hu']:
        if len(r) > 2:
            hunts[r[0]] = [r[0], n(r[1]), n(r[2]), dead.get(r[0], 0), known.get(r[0])]
    return {
        'v': 1, 'days': int(days), 'now': int(now), 'cell': cell_of(server), 'world': world_of(server),
        'squares': [[n(q) for q in r[:5]] for r in rows['pl'] if len(r) > 4], 'allSquares': n(rows['pn'][0][0]) if rows['pn'] else 0,
        'hunts': sorted(hunts.values(), key=lambda h: (-h[1], h[0])),
        'killers': [[r[0], n(r[1])] for r in rows['ki'] if len(r) > 1],
        'bosses': [[r[0], n(r[1]), n(r[2]), n(r[3])] for r in rows['fi'] if len(r) > 3],
        'casts': [[n(r[0]), r[1], n(r[2])] for r in rows['ca'] if len(r) > 2],
        'economy': [[r[0], r[1], r[2], n(r[3])] for r in rows['go'] if len(r) > 3],
        'played': [[r[0], n(r[1]), n(r[2])] for r in rows['on'] if len(r) > 2],
    }


def pack(d):
    raw = zlib.compress(json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), 9)
    return '%s:%08x:%s:' % (MARK, zlib.crc32(raw) & 0xffffffff, base64.b64encode(raw).decode('ascii'))


def unpack(text):
    """the data of a pasted text; ValueError 'none' (no line in it), 'cut' (not whole), 'big'"""
    if MARK + ':' not in (text or ''):
        raise ValueError('none')
    m = re.search(r'%s:([0-9a-f]{8}):([A-Za-z0-9+/=\s]+):' % MARK, text or '')
    if not m:
        raise ValueError('cut')
    try:
        raw = base64.b64decode(re.sub(r'\s+', '', m.group(2)), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError('cut')
    if zlib.crc32(raw) & 0xffffffff != int(m.group(1), 16):
        raise ValueError('cut')
    z = zlib.decompressobj()
    body = z.decompress(raw, MOST)
    if z.unconsumed_tail:
        raise ValueError('big')
    d = json.loads(body.decode('utf-8'))
    if not isinstance(d, dict) or d.get('v') != 1:
        raise ValueError('none')
    return d


def summary(d):
    deaths, hours = sum(q[3] for q in d['squares']), sum(h[1] for h in d['hunts']) / 3600.0
    return '\n'.join([
        'Dados dos jogadores para o Forge: últimos %d dias, até %s' % (d['days'], time.strftime('%d/%m/%Y %H:%M', time.localtime(d['now']))),
        'Mortes no mapa: %d, em %d quadrados' % (deaths, d['allSquares']),
        'Caçadas: %d, %d sem ninguém, %.1f horas de caça' % (len(d['hunts']), sum(1 for h in d['hunts'] if not h[1]), hours),
        'Chefes que apareceram: %d, sem nenhuma vitória: %d' % (len(d['bosses']), sum(1 for b in d['bosses'] if not b[2])),
        'Magias usadas: %d' % len({c[1] for c in d['casts']})])


def main(argv):
    days, now, server, err, sql, text = DEFAULT_DAYS, int(time.time()), '', None, False, False
    i = 0
    try:
        while i < len(argv):
            a = argv[i]
            if a == '--sql':
                sql = True
            elif a == '--text':
                text = True
            elif a in ('--days', '--now', '--server', '--error') and i + 1 < len(argv):
                i += 1
                if a == '--days':
                    days = gh.check_days(argv[i])
                elif a == '--now':
                    now = int(argv[i])
                elif a == '--server':
                    server = argv[i]
                else:
                    err = ''.join(c for c in argv[i] if c.isalnum() or c in '-_')[:32] or 'error'
            else:
                raise ValueError('unknown argument ' + a)
            i += 1
    except ValueError as e:
        sys.stderr.write('forge_data: %s\n' % e)
        return 2
    if err:
        print('forge-data: %s' % err)
        return 1
    if sql:
        print(build_sql(days, now))
        return 0
    d = report(parse(sys.stdin.read().splitlines()), days, now, server)
    print(summary(d) if text else pack(d))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
