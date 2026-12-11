#!/usr/bin/env python3
"""python3 -I server/tools/register_spells_test.py: the O982 gate of register_spells.py. The new spells of ids 256-444
(new_spells_config.lua) go into spells.xml only when config.lua says chaosWideSpellIds = true; an id over 255 outside
those blocks is refused; a run on a synthetic data folder registers the rest and copies every script."""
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

if fails:
    sys.exit(1)
print('register_spells_test: ok')
