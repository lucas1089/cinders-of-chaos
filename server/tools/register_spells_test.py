#!/usr/bin/env python3
"""python3 -I server/tools/register_spells_test.py: the O982 gate of register_spells.py. The new spells of ids 256-444
(new_spells_config.lua) go into spells.xml only when config.lua says chaosWideSpellIds = true; an id over 255 outside
those blocks is refused; a run on a synthetic data folder registers the rest and copies every script.
O1000: the stock spells with ids over 255 (Headsman's Hurl 261, Hallowed Ground 268, Bewitching Hex 391, Arcane Ripple 394
...) do not block the O982 spells of those ids: patch_spell_ids.py runs first in the install, and register_spells.py counts
such a stock spell with its new id; a second run of both changes nothing."""
from contextlib import redirect_stdout
from io import StringIO
import os
import re
import shutil
from pathlib import Path
from unittest.mock import patch
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import register_spells as R  # noqa: E402

fails = 0


def ok(cond, what):
    global fails
    if not cond:
        print('FAIL', what)
        fails += 1


def register_fixture(data):
    """These XML fixtures predate the release selection and need all seven lines."""
    args = ['register_spells.py', data]
    out = StringIO()
    with patch.object(R.NS, 'disabled_lines', return_value=set()), patch.object(sys, 'argv', args), redirect_stdout(out):
        try:
            R.main()
        except SystemExit as exc:
            return subprocess.CompletedProcess(args, 1, out.getvalue(), str(exc))
    return subprocess.CompletedProcess(args, 0, out.getvalue(), '')


def inst(name, sid):
    return ('\t<instant group="attack" spellid="%d" name="%s" words="%s" level="1" mana="1" cooldown="1000" '
            'script="chaos/%s.lua">\n\t\t<vocation name="Warrior" />\n\t</instant>\n' % (sid, name, name.lower(), name.lower()))


FRAG = '<!-- Warrior line (O982 lot 1) -->\n' + inst('Old', 20) + inst('Haul', 256) + inst('Ward', 444)
out, held, refused = R.split_wide(FRAG, False)
ok(held == ['Haul', 'Ward'] and refused == [], 'off: the block spells wait: %s %s' % (held, refused))
ok('spellid="20"' in out and 'spellid="256"' not in out and 'waits for chaosWideSpellIds' in out, 'off: cut out, named in a comment')
out, held, refused = R.split_wide(FRAG, True)
ok(held == [] and out == FRAG, 'on: the fragment is kept as it is')
out, held, refused = R.split_wide(FRAG + inst('Stray', 445), True)
ok(refused == ['Stray'], 'an id over 255 outside the blocks is refused')
ok(R.split_wide('<!-- ' + inst('Gone', 300) + ' -->', False)[1] == [], 'a commented instant is left alone')

with tempfile.TemporaryDirectory() as tmp:
    data = os.path.join(tmp, 'data')
    chaos = os.path.join(data, 'spells', 'chaos')
    os.makedirs(chaos)
    for n in ('old', 'haul', 'ward'):
        open(os.path.join(chaos, n + '.lua'), 'w').write('-- %s\n' % n)
    open(os.path.join(chaos, 'spells_chaos.xml'), 'w').write(FRAG)
    xml = os.path.join(data, 'spells', 'spells.xml')
    open(xml, 'w').write('<?xml version="1.0"?>\n<spells>\n</spells>\n')
    r = register_fixture(data)
    text = open(xml).read()
    ok(r.returncode == 0 and '2 new spells wait for chaosWideSpellIds' in r.stdout, 'no config.lua: off: ' + r.stdout + r.stderr)
    ok('spellid="20"' in text and 'spellid="256"' not in text, 'off: only the old spell registered')
    ok(os.path.isfile(os.path.join(data, 'spells', 'scripts', 'chaos', 'haul.lua')), 'off: the scripts are copied all the same')
    ok(R.wide_ids_on(data) is False, 'no config.lua is off')
    open(os.path.join(tmp, 'config.lua'), 'w').write('chaosWideSpellIds = false\n')
    ok(R.wide_ids_on(data) is False, 'false is off')
    open(os.path.join(tmp, 'config.lua'), 'w').write('chaosWideSpellIds = true -- on\n')
    ok(R.wide_ids_on(data) is True, 'true is on')
    r = register_fixture(data)
    text = open(xml).read()
    ok(r.returncode == 0 and 'wait' not in r.stdout and 'spellid="256"' in text and 'spellid="444"' in text,
       'on: the block spells registered: ' + r.stdout + r.stderr)
    ok(text.count(R.BEGIN) == 1, 'one block after two runs')

# O1000: a synthetic base spells.xml with every stock spell patch_spell_ids.py moves, at its stock id (the base server's ids)
import patch_spell_ids as PSI  # noqa: E402
STOCK_OLD = {'attack/divine_grenade.lua': 258, 'attack/grand_death_beam.lua': 260, 'attack/executioners_throw.lua': 261,
             'attack/ice_burst.lua': 262, 'attack/terra_burst.lua': 263, 'support/divine_empowerment.lua': 268,
             'custom/illusionist_class/evasion.lua': 389, 'custom/illusionist_class/cruz.lua': 390,
             'custom/illusionist_class/bewitched_curse.lua': 391, 'custom/illusionist_class/fear.lua': 393,
             'custom/illusionist_class/arcane_wave.lua': 394, 'custom/illusionist_class/adento_grav.lua': 396,
             'custom/illusionist_class/arcane_strike.lua': 397, 'attack/expose_weakness.lua': 106}
ok(set(STOCK_OLD) == set(PSI.NEW_IDS), 'the test names every script of patch_spell_ids.NEW_IDS')
STOCK_XML = '<?xml version="1.0"?>\n<spells>\n' + ''.join(
    '\t<instant group="attack" spellid="%d" name="Stock %d" words="stock %d" level="1" mana="1" script="%s" />\n'
    % (sid, i, i, script) for i, (script, sid) in enumerate(sorted(STOCK_OLD.items()))) + '</spells>\n'
CLASH = inst('Banner', 261) + inst('Rebound', 268) + inst('Palm', 391) + inst('Seven', 394)


def wide_data(tmp, frag, stock):
    data = os.path.join(tmp, 'data')
    chaos = os.path.join(data, 'spells', 'chaos')
    os.makedirs(chaos)
    for n in ('banner', 'rebound', 'palm', 'seven', 'stray'):
        open(os.path.join(chaos, n + '.lua'), 'w').write('-- %s\n' % n)
    open(os.path.join(chaos, 'spells_chaos.xml'), 'w').write(frag)
    open(os.path.join(data, 'spells', 'spells.xml'), 'w').write(stock)
    open(os.path.join(tmp, 'config.lua'), 'w').write('chaosWideSpellIds = true\n')
    return data


def run(tool, data):
    if tool == 'register_spells.py':
        return register_fixture(data)
    return subprocess.run([sys.executable, '-I', os.path.join(HERE, tool), data], capture_output=True, text=True)


with tempfile.TemporaryDirectory() as tmp:
    data = wide_data(tmp, CLASH, STOCK_XML)
    r = run('register_spells.py', data)
    ok(r.returncode == 0, 'register alone: a stock id patch_spell_ids.py moves is no clash: ' + r.stdout + r.stderr)
with tempfile.TemporaryDirectory() as tmp:
    data = wide_data(tmp, CLASH, STOCK_XML)
    xml = os.path.join(data, 'spells', 'spells.xml')
    for tool in ('patch_spell_ids.py', 'register_spells.py'):
        r = run(tool, data)
        ok(r.returncode == 0, 'install order, first run, %s: %s' % (tool, r.stdout + r.stderr))
    first = open(xml).read()
    for sid in (261, 268, 391, 394):
        ok(first.count('spellid="%d"' % sid) == 1, 'id %d once: the Chaos spell' % sid)
    ok('script="attack/executioners_throw.lua"' in first and 'spellid="37"' in first, 'the stock spell moved to 37')
    for tool in ('patch_spell_ids.py', 'register_spells.py'):
        r = run(tool, data)
        ok(r.returncode == 0, 'second run, %s: %s' % (tool, r.stdout + r.stderr))
    ok(open(xml).read() == first, 'a second run changes nothing')
with tempfile.TemporaryDirectory() as tmp:
    stock = STOCK_XML.replace('</spells>', '\t<instant spellid="300" name="Other" words="other" script="x/other.lua" />\n</spells>')
    data = wide_data(tmp, inst('Stray', 300), stock)
    r = run('register_spells.py', data)
    ok(r.returncode == 1 and 'spellid="300" already used' in r.stdout + r.stderr, 'a stock id no tool moves still clashes')

# B4: exercise the shipped fragment and generated client catalogs, including an upgrade over old files.
import install_all as installer  # noqa: E402
client = Path(HERE).parents[1] / 'client'
sys.path.insert(0, str(client / 'tools'))
import filter_spell_lines as client_lines  # noqa: E402

with tempfile.TemporaryDirectory() as tmp, patch.object(R.NS, 'HERE', tmp):
    root = Path(tmp)
    manifest = root / 'disabled_spell_lines.txt'
    manifest.write_text('typo\n')
    try:
        R.NS.disabled_lines()
        ok(False, 'unknown line accepted')
    except ValueError:
        pass
    data = root / 'data'
    spells = data / 'spells'
    spells.mkdir(parents=True)
    xml = spells / 'spells.xml'
    xml.write_text('<spells>\n</spells>\n')
    (root / 'config.lua').write_text('chaosWideSpellIds = true\n')
    scripts = data / 'scripts' / 'chaos'
    modules = root / 'modules'
    source = client / 'overlay' / 'modules'
    keys = [line['key'] for line in R.NS.CFG['lines'].values()]
    for key in keys:
        ok(len(R.NS.disabled_ids({key})) == 27, '27 ids for ' + key)
    # Only the relevant parts of the files step, without a base engine or database.
    folders = [('scripts/chaos', lambda n: n.startswith('new_spells'), False),
               ('spells/chaos', None, True), ('spells', lambda n: n in ('forms.csv', 'awakened.csv'), False)]
    for off in [[key] for key in keys] + [[], ['warrior', 'monk'], ['warrior', 'monk'], keys, []]:
        manifest.write_text('\n'.join(off))
        hidden = R.NS.disabled_ids(set(off))
        with patch.object(installer, 'COPY', folders):
            success, lines, warnings = installer.step_files(tmp, str(data), {})
            ok(success and not warnings, 'files step: ' + str(warnings))
        with patch.object(sys, 'argv', ['register_spells.py', str(data)]):
            R.main()
        ids = {int(i) for i in re.findall(r'spellid="(\d+)"', xml.read_text(encoding='utf8'))}
        ok(ids & set(range(256, 445)) == set(range(256, 445)) - hidden and 200 in ids, 'XML: ' + str(off))
        for key in keys:
            config = scripts / ('new_spells_%s_config.lua' % key)
            ok(('ChaosNewSpells.register' in config.read_text(encoding='utf8')) == (key not in off), 'Lua: ' + key)
        ok(('shade_discipline' in (scripts / 'new_spells_monk.lua').read_text(encoding='utf8')) == ('monk' not in off),
           'Monk hook must not dereference a disabled spec')
        for table in ('forms.csv', 'awakened.csv'):
            rows = (spells / table).read_text(encoding='utf8').splitlines()[1:]
            actual = {int(row.split(',')[0]) for row in rows}
            ok(not actual & hidden and (256 in actual) == ('warrior' not in off), table + str(off))
        for name in client_lines.CATALOGS:
            (modules / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, modules / name)
        client_lines.apply(modules, hidden)
        for name in client_lines.CATALOGS:
            def records(base):
                return {int(m[1]) for row in (base / name).read_text(encoding='utf8').splitlines()
                        if (m := client_lines.ROW.match(row))}
            ok(256 in records(source) and records(modules) == records(source) - hidden, name + str(off))
        if 'warrior' in off:
            rotation = (modules / client_lines.CATALOGS[-1]).read_text(encoding='utf8')
            ok('spells = { 61 }, creatures = { 1 }' in rotation and '256, 61' not in rotation, 'paired presets')

if fails:
    sys.exit(1)
print('register_spells_test: ok')
