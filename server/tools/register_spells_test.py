#!/usr/bin/env python3
"""python3 -I server/tools/register_spells_test.py: the O982 gate of register_spells.py. The new spells of ids 256-444
(new_spells_config.lua) go into spells.xml only when config.lua says chaosWideSpellIds = true; an id over 255 outside
those blocks is refused; a run on a synthetic data folder registers the rest and copies every script.
O1000: the stock spells with ids over 255 (Headsman's Hurl 261, Hallowed Ground 268, Bewitching Hex 391, Arcane Ripple 394
...) do not block the O982 spells of those ids: patch_spell_ids.py runs first in the install, and register_spells.py counts
such a stock spell with its new id; a second run of both changes nothing."""
import os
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
    tool = os.path.join(HERE, 'register_spells.py')
    r = subprocess.run([sys.executable, '-I', tool, data], capture_output=True, text=True)
    text = open(xml).read()
    ok(r.returncode == 0 and '2 new spells wait for chaosWideSpellIds' in r.stdout, 'no config.lua: off: ' + r.stdout + r.stderr)
    ok('spellid="20"' in text and 'spellid="256"' not in text, 'off: only the old spell registered')
    ok(os.path.isfile(os.path.join(data, 'spells', 'scripts', 'chaos', 'haul.lua')), 'off: the scripts are copied all the same')
    ok(R.wide_ids_on(data) is False, 'no config.lua is off')
    open(os.path.join(tmp, 'config.lua'), 'w').write('chaosWideSpellIds = false\n')
    ok(R.wide_ids_on(data) is False, 'false is off')
    open(os.path.join(tmp, 'config.lua'), 'w').write('chaosWideSpellIds = true -- on\n')
    ok(R.wide_ids_on(data) is True, 'true is on')
    r = subprocess.run([sys.executable, '-I', tool, data], capture_output=True, text=True)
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

if fails:
    sys.exit(1)
print('register_spells_test: ok')
