#!/usr/bin/env python3
"""Tests of patch_base_goblin_demon.py on a synthetic base data folder (O1048; no base server needed):
python3 -I server/tools/patch_base_goblin_demon_test.py
The base quest copy registered as "Demon (Goblin)" (demon_(goblin).xml, named "Demon" inside) becomes "Goblin Demon": after the step
no type but demon.xml shows the name Demon, the generators list "Goblin Demon" at level 8 and the level 137 Demon alone."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import patch_base_goblin_demon as P  # noqa: E402
import gen_bounty_pool as G  # noqa: E402
import gen_bestiary_spawns as B  # noqa: E402
import patch_base_looks as L  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def monster(name, desc, exp, hp):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<monster name="%s" nameDescription="%s" race="blood" experience="%d" '
            'speed="120">\n\t<health now="%d" max="%d" />\n\t<look type="35" corpse="6002" />\n\t<flags>\n'
            '\t\t<flag attackable="1" />\n\t\t<flag hostile="1" />\n\t</flags>\n</monster>\n' % (name, desc, exp, hp, hp))


REGISTRY = ('<?xml version="1.0" encoding="UTF-8"?>\r\n<monsters>\r\n'
            '\t<monster name="Demon (Goblin)" file="monsters/demon_(goblin).xml" />\r\n'
            '\t<monster name="Demon" file="monsters/demon.xml" />\r\n'
            '\t<monster name="Goblin" file="monsters/goblin.xml" />\r\n</monsters>\r\n')


def spawns(names):
    return ('<?xml version="1.0"?>\n<spawns>\n<spawn centerx="100" centery="100" centerz="7" radius="5">\n'
            + ''.join('\t<monster name="%s" x="%d" y="0" z="7" spawntime="60" />\n' % (n, i % 5) for i, n in enumerate(names))
            + '\t<npc name="Demon (Goblin)" x="0" y="0" z="7" spawntime="60" />\n</spawn>\n</spawns>\n')


def make(tmp):
    data = os.path.join(tmp, 'data')
    mdir = os.path.join(data, 'monster', 'monsters')
    os.makedirs(mdir)
    os.makedirs(os.path.join(data, 'world'))
    os.makedirs(os.path.join(data, 'raids'))
    files = {'demon.xml': monster('Demon', 'a demon', 6000, 8200), 'demon_(goblin).xml': monster('Demon', 'a demon', 25, 50),
             'goblin.xml': monster('Goblin', 'a goblin', 25, 50)}
    for f, text in files.items():
        with open(os.path.join(mdir, f), 'w', encoding='utf-8', newline='') as fh:
            fh.write(text)
    with open(os.path.join(data, 'monster', 'monsters.xml'), 'w', encoding='utf-8', newline='') as fh:
        fh.write(REGISTRY)
    with open(os.path.join(data, 'world', 'map-spawn.xml'), 'w', encoding='utf-8', newline='') as fh:
        fh.write(spawns(['Demon'] * 8 + ['Demon (Goblin)'] * 8 + ['demon (goblin)'] * 2 + ['Goblin'] * 8))
    with open(os.path.join(data, 'raids', 'goblins.xml'), 'w', encoding='utf-8', newline='') as fh:
        fh.write('<raid>\n\t<areaspawn delay="1000">\n\t\t<monster name="Demon (Goblin)" amount="3" />\n\t</areaspawn>\n</raid>\n')
    return data


def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8', newline='') as fh:
        return fh.read()


def snapshot(data):
    out = {}
    for dirpath, _, files in os.walk(data):
        for f in files:
            out[os.path.join(dirpath, f)] = read(dirpath, f)
    return out


def tool(data, *flags):
    proc = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'patch_base_goblin_demon.py'), data] + list(flags),
                          capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


tmp = tempfile.mkdtemp()
try:
    data = make(tmp)
    before = snapshot(data)
    # dry run: reports and writes nothing
    rc, out = tool(data, '--dry-run')
    check(rc == 0 and '4 file(s) would change' in out, 'dry run reports 4 files (registry, file, spawns, raid): ' + out)
    check(snapshot(data) == before, 'dry run writes nothing')

    # the run
    rc, out = tool(data)
    check(rc == 0 and 'WARNING' not in out, 'run ok without warnings: ' + out)
    reg = read(data, 'monster', 'monsters.xml')
    check('<monster name="Goblin Demon" file="monsters/demon_(goblin).xml" />\r\n' in reg, 'registered as Goblin Demon (CRLF kept)')
    check('<monster name="Demon" file="monsters/demon.xml" />' in reg, 'the Demon registration stays')
    check('Demon (Goblin)' not in reg, 'no Demon (Goblin) registration left')
    gd = read(data, 'monster', 'monsters', 'demon_(goblin).xml')
    check(gd == monster('Goblin Demon', 'a goblin demon', 25, 50), 'only the name and the description of the file change: ' + gd)
    check(read(data, 'monster', 'monsters', 'demon.xml') == monster('Demon', 'a demon', 6000, 8200), 'demon.xml untouched')
    sp = read(data, 'world', 'map-spawn.xml')
    check(sp.count('<monster name="Goblin Demon"') == 10 and not re.search(r'<monster name="demon \(goblin\)"', sp, re.I),
          'every spawn renamed, any case')
    check(sp.count('<monster name="Demon"') == 8, 'the Demon spawns stay')
    check('<npc name="Demon (Goblin)"' in sp, 'npc entries are not monsters')
    check('<monster name="Goblin Demon" amount="3" />' in read(data, 'raids', 'goblins.xml'), 'raids renamed')

    # idempotent: a second run changes nothing
    after = snapshot(data)
    rc, out = tool(data)
    check(rc == 0 and 'nothing to rename' in out, 'second run: nothing to rename: ' + out)
    check(snapshot(data) == after, 'second run writes nothing')

    # the types the engine registers: "Demon" is demon.xml alone, "Goblin Demon" is the copy
    mons = G.load_monsters(data)
    shown = sorted(k for k, m in mons.items() if m['name'].lower() == 'demon')
    check(shown == ['demon'], 'only the Demon type shows the name Demon: %s' % shown)
    check(mons.get('goblin demon', {}).get('name') == 'Goblin Demon' and mons['goblin demon']['exp'] == 25, 'the copy is its own type')

    # the pool: Goblin Demon at level 8 again, the Demon line is the level 137 type
    hunt, _, rows = G.build(data, os.path.join(data, 'world', 'map-spawn.xml'))
    by = {e['name']: e for e in hunt}
    check(by.get('Goblin Demon', {}).get('level') == 8 and by['Goblin Demon']['spawns'] == 10, 'Goblin Demon in the pool at level 8: %s'
          % by.get('Goblin Demon'))
    check([e['name'] for e in hunt].count('Demon') == 1 and by['Demon']['exp'] == 6000, 'one Demon line, the level 137 type')
    check(not [r for r in rows if r[-1].startswith('shows the name of the type')], 'no type left out for a borrowed name')

    # the bestiary spawns: the 10 copies are counted under their own name, not as Demon
    best = B.parse(read(data, 'world', 'map-spawn.xml'))
    check(best['demon']['count'] == 8 and best['goblin demon']['count'] == 10 and 'demon (goblin)' not in best, 'bestiary spawn counts')

    # a base Lua script that names the old registration: warned, not written; our own scripts are left out
    lua = make(os.path.join(tmp, 'lua'))
    os.makedirs(os.path.join(lua, 'actions', 'scripts'))
    os.makedirs(os.path.join(lua, 'scripts', 'chaos'))
    src = 'Game.createMonster("Demon (Goblin)", pos)\n'
    for parts in (('actions', 'scripts', 'quest.lua'), ('scripts', 'chaos', 'ours.lua')):
        with open(os.path.join(lua, *parts), 'w', encoding='utf-8', newline='') as fh:
            fh.write(src)
    rc, out = tool(lua)
    check(rc == 0 and 'WARNING: actions/scripts/quest.lua names "Demon (Goblin)"' in out and 'ours.lua' not in out, 'a base Lua name warned: ' + out)
    check(read(lua, 'actions', 'scripts', 'quest.lua') == src, 'the Lua file is not rewritten')
    # odd bases: no copy, a copy named otherwise, a second registration -> nothing written, a warning when unsure
    other = os.path.join(tmp, 'other')
    shutil.copytree(make(os.path.join(tmp, 'o')), other)
    os.remove(os.path.join(other, 'monster', 'monsters', 'demon_(goblin).xml'))
    rc, out = tool(other)
    check(rc == 0 and 'WARNING: monsters/demon_(goblin).xml (registered as "Goblin Demon") not found' in out, 'missing file warned: ' + out)
    odd = make(os.path.join(tmp, 'odd'))
    with open(os.path.join(odd, 'monster', 'monsters', 'demon_(goblin).xml'), 'w', encoding='utf-8', newline='') as fh:
        fh.write(monster('Imp', 'an imp', 25, 50))
    rc, out = tool(odd)
    check('WARNING: monsters/demon_(goblin).xml: named "Imp"' in out, 'a file named otherwise is left alone: ' + out)
    check(read(odd, 'monster', 'monsters', 'demon_(goblin).xml') == monster('Imp', 'an imp', 25, 50), 'and not written')
    twice = make(os.path.join(tmp, 'twice'))
    with open(os.path.join(twice, 'monster', 'monsters.xml'), 'w', encoding='utf-8', newline='') as fh:
        fh.write(REGISTRY.replace('</monsters>', '\t<monster name="Goblin Demon" file="monsters/goblin.xml" />\r\n</monsters>'))
    snap = snapshot(twice)
    rc, out = tool(twice)
    check('WARNING: monsters.xml:' in out and snapshot(twice) == snap, 'two registrations: warned, nothing written: ' + out)
    bare = os.path.join(tmp, 'bare')
    os.makedirs(os.path.join(bare, 'monster'))
    with open(os.path.join(bare, 'monster', 'monsters.xml'), 'w', encoding='utf-8') as fh:
        fh.write('<monsters>\n\t<monster name="Demon" file="monsters/demon.xml" />\n</monsters>\n')
    rc, out = tool(bare)
    check(rc == 0 and 'WARNING' not in out and 'nothing to rename' in out, 'a base without the copy: nothing to do: ' + out)
finally:
    shutil.rmtree(tmp)

# the look: patch_base_looks.py gives Goblin Demon the picks.csv row of Demon, as before the rename
want = L.wanted()
check('Demon' in want and want.get('Goblin Demon') == want['Demon'], 'Goblin Demon keeps the look of the Demon row')

# the install step: right after monsternames, before every reader of a monster name, warnings counted
src = open(os.path.join(HERE, 'install_all.py'), encoding='utf-8').read()
check('def step_goblindemon(' in src and "tool('patch_base_goblin_demon.py')" in src and 'tool_result_warn' in
      src.split('def step_goblindemon(')[1].split('\ndef ')[0], 'the step runs the tool, warnings counted')
sys.argv = ['install_all.py']
import install_all as I  # noqa: E402
check(I.STEPS.index('goblindemon') == I.STEPS.index('monsternames') + 1, 'goblindemon right after monsternames')
for later in ('lategame', 'monsters', 'spawns', 'basemonsters', 'baselooks'):
    check(I.STEPS.index('goblindemon') < I.STEPS.index(later), 'goblindemon before ' + later)
check('goblindemon  tools/patch_base_goblin_demon.py' in src, 'the step is in the usage text')

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('patch_base_goblin_demon_test: OK')
