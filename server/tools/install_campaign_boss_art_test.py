#!/usr/bin/env python3
"""python3 -I server/tools/install_campaign_boss_art_test.py : install_campaign_boss_art.py (O966; install step `campaignbossart`) on the
shipped map and on a synthetic server folder: the map (the seven act bosses on the outfits 3766-3772 of gen_campaign_bosses.py, each old
look the stand-in its file of ours and campaign_bosses_config.lua give it; no earlier step), the client pair guard end to end (pair 119
or missing: nothing written and a WARNING line; pair 120: the seven files move, the world bosses on the same stand-in looks keep them),
idempotent, a file with another look stops the step, a missing file stops it, --dry-run writes nothing, the step runs right after
bananamonsters. No base server needed."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'client', 'tools', 'sprites'))
import client_pair as C  # noqa: E402
import install_campaign_boss_art as M  # noqa: E402
import gen_campaign_bosses as P  # noqa: E402

TOOL = os.path.join(HERE, 'install_campaign_boss_art.py')
TMP = tempfile.mkdtemp(prefix='campaignlooks_')
failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def run(tool, *args):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, tool)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True)
    return p.returncode, p.stdout


def xml(name, look):
    return '<?xml version="1.0"?>\n<monster name="%s" nameDescription="a %s" race="blood" experience="5" speed="100">\n' \
           '\t<health now="100" max="100"/>\n\t<look type="%d" head="10" body="20" corpse="6068"/>\n</monster>\n' % (name, name, look)


def lua(name, look):
    return 'local mType = Game.createMonsterType("%s")\nlocal monster = {}\nmonster.description = "a %s"\n' \
           'monster.outfit = {\n\tlookType = %d,\n\tlookHead = 10,\n\tlookAddons = 0,\n}\nmonster.health = 100\nmType:register(monster)\n' % (name, name, look)


def pool_text(rows_):
    return 'return {\n\thunt = {\n' + ''.join(
        '\t\t{name = "%s", level = 5, exp = 1, health = 9, spawns = 9, look = %d%s},\n' % r for r in rows_) + '\t},\n\tbosses = {\n\t},\n}\n'


def server(pair, base_xml, base_lua, ours, pool=None):
    d = tempfile.mkdtemp(dir=TMP)
    if pair is not None:
        open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = %d\n' % pair)
    mon = os.path.join(d, 'data', 'monster')
    for sub, items, make in (('monsters/misc', base_xml, xml), ('lua/misc', base_lua, lua), ('monsters/chaos', ours, xml)):
        os.makedirs(os.path.join(mon, sub))
        for name, look in items:
            open(os.path.join(mon, sub, re.sub(r'\W+', '_', name.lower()) + ('.lua' if make is lua else '.xml')), 'w').write(make(name, look))
    if pool is not None:
        os.makedirs(os.path.join(d, 'data', 'scripts', 'chaos'))
        open(os.path.join(d, 'data', 'scripts', 'chaos', 'bounty_pool.lua'), 'w').write(pool)
    return d


def snapshot(d):
    out = {}
    for dp, _dn, fs in os.walk(d):
        for f in fs:
            out[os.path.join(dp, f)] = open(os.path.join(dp, f), 'rb').read()
    return out


def looks(mon):
    out = {}
    for dp, _dn, fs in os.walk(mon):
        for f in fs:
            text = open(os.path.join(dp, f)).read()
            m = re.search(r'<look type="(\d+)"', text) or re.search(r'lookType = (\d+)', text)
            n = re.search(r'<monster name="([^"]+)"', text) or re.search(r'createMonsterType\("([^"]+)"', text)
            if m and n:
                out[n.group(1)] = int(m.group(1))
    return out


# ---- the shipped map
STAND = [('O Carniçal do Poço', 18), ('Grael', 1497), ('Velkara', 1534), ('Ithrael', 1538), ('Malchior', 1537), ('Thraxas', 1536),
         ('Caelith', 2126)]
rows = M.read_map()
check(rows == [(n, o, 3766 + i) for i, (n, o) in enumerate(STAND)], 'the map: %s' % rows)
check(C.PAIR_CAMPAIGN_BOSSES == 120 and P.PAIR == 120 and P.FIRST_NEW == 3766, 'the step needs pair 120, whose new outfits start at 3766')
check([int(r['new']) for r in P.rows()] == [r[2] for r in rows], 'the outfits are the table rows of gen_campaign_bosses.py')
check([r[0] for r in rows] == [m for _k, m, _f, _a in P.MONSTERS], 'the map follows MONSTERS of gen_campaign_bosses.py')
check(M.earlier_looks() == {}, 'no earlier step gave the act bosses a look')
cfg = P.config_looks()
for (name, old, _new), (_k, _m, f, _a) in zip(rows, P.MONSTERS):
    p = os.path.join(HERE, '..', 'data', 'monster', 'monsters', 'chaos', 'campaign_bosses', f)
    check(re.search(r'<look type="%d"' % old, open(p, encoding='utf-8').read()) is not None,
          'the repository file of %s keeps the stand-in %d' % (name, old))
    check(cfg.get(name) == old, '%s: campaign_bosses_config.lua names the same stand-in' % name)

# ---- the guard and the step end to end (synthetic server: the seven boss files of ours, the world bosses on the same stand-in looks)
BX = [('Skaldra', 1534), ('Kaelgor the Infernal Warlord', 1536)]
for pair in (None, 118, 119):
    d = server(pair, BX, [], STAND)
    before = snapshot(d)
    rc, out = run('install_campaign_boss_art.py', os.path.join(d, 'data'))
    check(rc == 0 and 'WARNING: campaignbossart skipped' in out and 'client pair 120' in out and snapshot(d) == before,
          'pair %s: warning, exit 0, nothing written (%s)' % (pair, out.strip()))
d = server(120, BX, [], STAND)
before = snapshot(d)
rc, out = run('install_campaign_boss_art.py', os.path.join(d, 'data'), '--dry-run')
check(rc == 0 and 'dry run' in out and snapshot(d) == before, 'pair 120 --dry-run writes nothing')
rc, out = run('install_campaign_boss_art.py', os.path.join(d, 'data'))
check(rc == 0 and '7 moved to their new look' in out, 'pair 120: the seven files move (%s)' % out.strip())
mon = os.path.join(d, 'data', 'monster')
want = {n: 3766 + i for i, (n, _o) in enumerate(STAND)}
want.update(dict(BX))
check(looks(mon) == want, 'the act bosses wear their new looks, the world bosses on the same stand-ins keep them: %s' % looks(mon))
after = snapshot(d)
rc, out = run('install_campaign_boss_art.py', os.path.join(d, 'data'))
check(rc == 0 and '0 moved to their new look, 7 already there' in out and snapshot(d) == after, 'a second run changes nothing')
d3 = server(120, BX, [], [('Grael', 777)] + [x for x in STAND if x[0] != 'Grael'])
b3 = snapshot(d3)
rc, out = run('install_campaign_boss_art.py', os.path.join(d3, 'data'))
check(rc == 1 and 'ERROR Grael' in out and 'has look 777' in out and snapshot(d3) == b3, 'a look that is none of the known ones stops the step')
rc, out = run('install_campaign_boss_art.py', os.path.join(server(120, BX, [], STAND[:1]), 'data'))
check(rc == 1 and 'ERROR Grael: no monster file' in out, 'a missing monster file stops the step')

# ---- the install step is wired after the O948 step
import install_all as A  # noqa: E402
check(A.STEPS.index('campaignbossart') == A.STEPS.index('bananamonsters') + 1, 'install_all: the step runs right after bananamonsters')
check(callable(getattr(A, 'step_campaignbossart', None)) and 'install_campaign_boss_art.py' in A.__doc__,
      'the step function exists, the docstring lists the step')

shutil.rmtree(TMP, ignore_errors=True)
print('install_campaign_boss_art_test: %s' % ('ok' if not failed else '%d failed' % failed))
sys.exit(1 if failed else 0)
