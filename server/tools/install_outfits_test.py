#!/usr/bin/env python3
"""Tests of install_outfits.py: the class outfits block and the replacement Archmage of pair 29.

    python3 -I server/tools/install_outfits_test.py

  - the shipped constants: the replacement outfit is read (male 2235, female 2236, "Archmage") with its switch off, and
    no outfits.xml line names it; the retired 1559 keeps its "(old)" line;
  - a copy of the constants with the switch on: one line per sex, type 1 the male look and type 0 the female look,
    both named "Archmage"; an outfit without `female` gets the same look for both sexes;
  - a run on a small base data folder writes the block and a second run changes nothing; the act boss shaders (O981) are in
    shaders.xml.
"""
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_outfits as IO  # noqa: E402

FAILS = []


def expect(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL', what)


SHIPPED_ON = True   # Chaos.classes.outfitReplacement.enabled as shipped (the pair 29 switch)


def test_shipped():
    text = open(IO.CONSTANTS, encoding='utf-8').read()
    rep = IO.replacement_outfit(text)
    expect(rep == (2235, 'Archmage', SHIPPED_ON, 2236), 'shipped replacement: %r' % (rep,))
    found = IO.class_outfits()
    looks = {t for m, f, _ in found for t in (m, f)}
    if SHIPPED_ON:
        expect((2235, 2236, 'Archmage') in found, 'switch on: the Archmage per sex')
    else:
        expect(2235 not in looks and 2236 not in looks, 'switch off: no Archmage line')
    expect((1559, 1559, 'Archmage (old)') in found, '1559 keeps its (old) line')


def test_switch_on(tmp):
    text = open(IO.CONSTANTS, encoding='utf-8').read()
    on = re.sub(r'(\n\toutfitReplacement = \{\n\t\tenabled = )(?:false|true)', r'\1true', text)
    expect(re.search(r'\n\toutfitReplacement = \{\n\t\tenabled = true,', on), 'the switch line was found')
    path = os.path.join(tmp, 'chaos_constants_on.lua')
    open(path, 'w', encoding='utf-8').write(on)
    found = IO.class_outfits(path)
    expect((2235, 2236, 'Archmage') in found, 'switch on: the Archmage per sex: %r' % found[-3:])
    one = on.replace('outfit = {lookType = 2235, female = 2236, name = "Archmage", addons = 3}',
                     'outfit = {lookType = 2999, name = "Archmage"}')
    open(path, 'w', encoding='utf-8').write(one)
    expect(IO.replacement_outfit(one) == (2999, 'Archmage', True, 2999), 'one look for both sexes')
    expect((2999, 2999, 'Archmage') in IO.class_outfits(path), 'one look: both sexes')


BASE = {
    'outfits.xml': '<?xml version="1.0"?>\n<outfits>\n\t<outfit type="0" looktype="136" name="Citizen" premium="no" '
                   'unlocked="yes" enabled="yes" />\n</outfits>\n',
    'mounts.xml': '<?xml version="1.0"?>\n<mounts>\n</mounts>\n',
    'wings.xml': '<?xml version="1.0"?>\n<wings>\n</wings>\n',
    'shaders.xml': '<?xml version="1.0"?>\n<shaders>\n</shaders>\n',
}


def test_install(tmp):
    data = os.path.join(tmp, 'data')
    os.makedirs(os.path.join(data, 'XML'))
    for name, text in BASE.items():
        open(os.path.join(data, 'XML', name), 'w').write(text)
    IO.main([data])
    xml = open(os.path.join(data, 'XML', 'outfits.xml')).read()
    expect(IO.BEGIN in xml and 'name="Archmage (old)"' in xml, 'the class outfits block with 1559 (old)')
    arch = ('\t<outfit type="1" looktype="2235" name="Archmage"' in xml and
            '\t<outfit type="0" looktype="2236" name="Archmage"' in xml)
    if SHIPPED_ON:
        expect(arch, 'switch on: type 1 2235 and type 0 2236 in outfits.xml')
    else:
        expect('looktype="2235"' not in xml and 'looktype="2236"' not in xml, 'switch off: no Archmage in outfits.xml')
    IO.main([data])
    expect(open(os.path.join(data, 'XML', 'outfits.xml')).read() == xml, 'a second run changes nothing')
    lines = [line for line in xml.splitlines() if 'looktype="1559"' in line]
    expect(len(lines) == 2 and 'type="0"' in lines[0] and 'type="1"' in lines[1], '1559: one line per sex')
    # the pair 37 outfits: one locked line per sex in their own block while the switch is on
    p37 = IO.pack37_outfits()
    if IO.pair37_on():
        expect(len(p37) == 10 and (2668, 2669, 'Starweaver') in p37 and (2681, 2681, 'Fry Box Costume') in p37,
               'pair 37: ten outfits read from chaos_pack37_looks.lua')
        expect(IO.P37BEGIN in xml and IO.P37END in xml, 'pair 37: the block is written')
        for m, f, n in p37:
            expect('<outfit type="1" looktype="%d" name="%s" premium="no" unlocked="no"' % (m, n) in xml and
                   '<outfit type="0" looktype="%d" name="%s" premium="no" unlocked="no"' % (f, n) in xml,
                   'pair 37: %s locked for both sexes' % n)
    else:
        expect(p37 == [] and IO.P37BEGIN not in xml, 'pair 37 off: no lines')
    # O981: the act boss effect layers join the Chaos shaders block, ids 27-35, after the season pass's
    boss = IO.campaign_boss_shaders()
    expect([i for i, _n in boss] == list(range(27, 36)), 'the act boss shaders are ids 27-35: %r' % boss)
    expect(boss[0] == (27, 'chaos_boss_carnical') and boss[-1] == (35, 'chaos_boss_caelith_p3'), 'first and last boss shader')
    sx = open(os.path.join(data, 'XML', 'shaders.xml')).read()
    for i, n in boss:
        expect('<shader id="%d" name="%s" premium="no" />' % (i, n) in sx, 'shaders.xml names boss shader %d %s' % (i, n))


def test_pair72(tmp):
    """the fun costumes (chaos_fun_costumes.lua): their lines come only while config.lua chaosClientPair is 72 or more (O566)"""
    srv = os.path.join(tmp, 'srv72')
    data = os.path.join(srv, 'data')
    os.makedirs(os.path.join(data, 'XML'))
    for name, text in BASE.items():
        open(os.path.join(data, 'XML', name), 'w').write(text)
    cfg = os.path.join(srv, 'config.lua')

    def run(pair):
        if pair is None:
            if os.path.exists(cfg):
                os.remove(cfg)
        else:
            open(cfg, 'w').write('chaosClientPair = %d\n' % pair)
        IO.main([data])
        return open(os.path.join(data, 'XML', 'outfits.xml')).read()
    xml = run(None)
    expect(IO.F72BEGIN not in xml and 'looktype="3511"' not in xml, 'no config.lua: no pair 72 outfit')
    xml = run(71)
    expect(IO.F72BEGIN not in xml and 'looktype="3511"' not in xml, 'pair 71: no pair 72 outfit')
    xml = run(72)
    f72 = IO.fun72_outfits(data)
    expect(len(f72) == 12 and f72[0] == (3511, 3511, 'Volt Fizz Can') and f72[-1] == (3522, 3522, 'Chicken Suit'), 'pair 72: twelve costumes read')
    expect(IO.F72BEGIN in xml and IO.F72END in xml, 'pair 72: the block is written')
    for m, f, n in f72:
        expect('<outfit type="1" looktype="%d" name="%s" premium="no" unlocked="no"' % (m, n) in xml and
               '<outfit type="0" looktype="%d" name="%s" premium="no" unlocked="no"' % (f, n) in xml, 'pair 72: %s locked for both sexes' % n)
    expect(run(72) == xml, 'pair 72: a second run changes nothing')
    expect(run(75) == xml, 'pair 75: the same block')
    xml = run(71)
    expect(IO.F72BEGIN not in xml and 'looktype="3511"' not in xml, 'back to pair 71: the block is gone again')
    # a look that outfits.xml already has outside the block stops the step
    open(os.path.join(data, 'XML', 'outfits.xml'), 'w').write(BASE['outfits.xml'].replace('</outfits>', '\t<outfit type="0" looktype="3511" name="X" premium="no" unlocked="yes" enabled="yes" />\n</outfits>\n'))
    open(cfg, 'w').write('chaosClientPair = 72\n')
    expect(IO.main([data]) == 1, 'a clashing look type stops the step')


def test_pair78(tmp):
    """the six code-drawn wings (chaos_drawn_wings_ids.lua): their wings.xml lines come only while config.lua chaosClientPair is 78 or more (O581 phase 2)"""
    srv = os.path.join(tmp, 'srv78')
    data = os.path.join(srv, 'data')
    os.makedirs(os.path.join(data, 'XML'))
    for name, text in BASE.items():
        open(os.path.join(data, 'XML', name), 'w').write(text)
    cfg = os.path.join(srv, 'config.lua')
    wings = os.path.join(data, 'XML', 'wings.xml')

    def run(pair):
        if pair is None:
            if os.path.exists(cfg):
                os.remove(cfg)
        else:
            open(cfg, 'w').write('chaosClientPair = %d\n' % pair)
        IO.main([data])
        return open(wings).read()
    six = [(122, 3555, 'Ember Pinions'), (123, 3556, 'Ossuary Wings'), (124, 3557, 'Void Orbit'), (125, 3558, 'Bladefan'),
           (126, 3559, 'Rimeshard'), (127, 3560, 'Grave Lanterns')]
    for pair in (None, 72, 77):
        xml = run(pair)
        expect('clientid="3555"' not in xml and 'id="122"' not in xml, 'pair %s: no drawn wings line' % pair)
    xml = run(78)
    expect(IO.drawn78_wings(data) == six, 'pair 78: the six wings read: %r' % (IO.drawn78_wings(data),))
    for i, lk, n in six:
        expect('<wing id="%d" clientid="%d" name="%s" speed="20" />' % (i, lk, n) in xml, 'pair 78: wings.xml line of %s' % n)
    expect(run(78) == xml, 'pair 78: a second run changes nothing')
    expect(run(80) == xml, 'pair 80: the same lines')
    expect('clientid="3589"' not in xml, 'pair 80: no pair 83 wing')
    # O747: the purchased wing of pair 83 (chaos_wst_wear_ids.lua) joins at 83, after the six drawn ones
    xml = run(83)
    expect(IO.wst83_wings(data) == [(128, 3589, 'Plasma Fly Wings')], 'pair 83: the new wing read: %r' % (IO.wst83_wings(data),))
    expect('<wing id="128" clientid="3589" name="Plasma Fly Wings" speed="20" />' in xml, 'pair 83: wings.xml line of the new wing')
    expect('clientid="3555"' in xml, 'pair 83: the drawn wings stay')
    expect(run(83) == xml, 'pair 83: a second run changes nothing')
    expect('clientid="3589"' not in run(82), 'back to pair 82: no pair 83 wing')
    xml = run(77)
    expect('clientid="3555"' not in xml, 'back to pair 77: no drawn wings line')
    # an id that wings.xml already has outside the block stops the step
    open(wings, 'w').write(BASE['wings.xml'].replace('</wings>', '\t<wing id="122" clientid="9999" name="X" speed="20" />\n</wings>\n'))
    open(cfg, 'w').write('chaosClientPair = 78\n')
    IO.main([data])
    expect('clientid="3555"' not in open(wings).read(), 'a clashing wings id writes nothing')


def test_pair122(tmp):
    """the six owner outfits (chaos_owner_outfits_ids.lua): their lines come only while config.lua chaosClientPair is 122 or more (O1024)"""
    srv = os.path.join(tmp, 'srv122')
    data = os.path.join(srv, 'data')
    os.makedirs(os.path.join(data, 'XML'))
    for name, text in BASE.items():
        open(os.path.join(data, 'XML', name), 'w').write(text)
    cfg = os.path.join(srv, 'config.lua')

    def run(pair):
        open(cfg, 'w').write('chaosClientPair = %d\n' % pair)
        IO.main([data])
        return open(os.path.join(data, 'XML', 'outfits.xml')).read()
    xml = run(121)
    expect(IO.O122BEGIN not in xml and 'looktype="3773"' not in xml, 'pair 121: no owner outfit')
    xml = run(122)
    o = IO.owner122_outfits(data)
    expect(len(o) == 6 and o[0] == (3773, 3773, 'Starlance Seer') and o[-1] == (3778, 3778, 'Grove Warden'), 'pair 122: six outfits read')
    expect(IO.O122BEGIN in xml and IO.O122END in xml, 'pair 122: the block is written')
    for m, f, n in o:
        expect('<outfit type="1" looktype="%d" name="%s" premium="no" unlocked="no"' % (m, n) in xml and
               '<outfit type="0" looktype="%d" name="%s" premium="no" unlocked="no"' % (f, n) in xml, 'pair 122: %s locked for both sexes' % n)
    expect(run(122) == xml, 'pair 122: a second run changes nothing')
    xml = run(121)
    expect(IO.O122BEGIN not in xml, 'back to pair 121: the block goes')


def main():
    test_shipped()
    tmp = tempfile.mkdtemp()
    try:
        test_switch_on(tmp)
        test_install(tmp)
        test_pair72(tmp)
        test_pair122(tmp)
        test_pair78(tmp)
    finally:
        shutil.rmtree(tmp)
    if FAILS:
        print('%d failures' % len(FAILS))
        sys.exit(1)
    print('install_outfits_test: OK')


if __name__ == '__main__':
    main()
