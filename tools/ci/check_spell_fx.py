#!/usr/bin/env python3
"""A spell does not show an effect of another element (O457).

The spell list of the client (client/overlay/modules/game_chaosspells/spelldata.lua) gives most spells an element.
Each effect id a spell can send has an element tag in server/data/spells/spell_fx_elements.csv (physical fire ice
energy earth holy death arcane, or `any` for dust, smoke, plain rings and other effects with no element). The rule: a
spell with element X sends only effects tagged X or `any`. The cases that are right by design are rows of
server/data/spells/spell_fx_allow.csv, each with its reason (a holy fire, a frost and lightning spell, a shadow mist).

O686 phase 4: the same run is made for every Form of every probed spell (server/data/spells/forms.csv: two Form I and two Form II, the
Form's storage set so the cast runs with it). A Form that converts the element (SHIFT:E, ASCEND:E) must send effects of E only, E
being what the cast shows: the effect names of the spell are swapped by the Form (data/lib/chaos_spell_forms.lua) and the Form's own
effects are sent after the cast. ASCEND:weakest is run six times, once per element it can pick. A Form that does not convert sends
the spell's own element, as before. What a Form may send beyond that is a row of server/data/spells/spell_fx_forms.csv with its reason.

O686 phase 7: the awakened version of every probed spell is run too (rank 20, both Forms picked, bit 9 of the packed state, the picks that do not
convert the element when the spell has such picks): the cast, the Forms' effects and the signature effects of server/data/spells/awakened.csv
(data/lib/chaos_spell_awakening.lua fxProbe) send effects of the element the cast shows, as for a Form (a Form that converts: the new element,
in the signature too). A row of spell_fx_allow.csv that the spell has is accepted, as it is for a Form that does not convert.

O711: the awakened casts are run again at client pair 76 (the probe's 8th argument; data/lib/chaos_awakened_look.lua), once with the picks that
keep the element and once with the Forms that convert it. The kit effects of data/lib/chaos_awakened_fx_ids.lua (ids 5354..5393, tagged `af_*`) go
through the same element rule, and every kit effect a cast sends is the kit of the element the cast shows (a conversion's, else the spell's own),
once a cast. A spell that sends effects below pair 76 must send a kit effect at it, unless it is a named row of NOKIT_ALLOWED (empty now; the list may only shrink).
The 8 spells of RICH_PROBE (cast-time, corpse, minion, free tile) run with the rich mock of the probe at pair 76.
O711 headings (client pair 77, effects 5394..5441): the awakened casts run at pair 77 facing east (the kit as at pair 76) and facing north, south
and west (the probe's 10th argument is the caster's direction). The element rule holds for the heading effects too, and a cast whose kit effect is a
line or a wave sends the same element and shape drawn in the heading it faces; every other kit effect is the east run's, unchanged.

What a spell sends is measured, not read from names: tools/ci/spell_fx_probe.lua runs the real script of every chaos
spell against a recording mock of the engine, once per vocation of the spell, with the real libraries (so the swap
layers of the effects pass, pair 29, pair 36 and the class effects decide the ids, as in the game). Spells whose cast
sends nothing in the mock (they need a corpse, a minion, a mine or a state) are counted in UNPROBED_MAX: the count may
only fall. The Monk finishers are given chi by the probe.

    python3 -I tools/ci/check_spell_fx.py            # the check (CI)
    python3 -I tools/ci/check_spell_fx.py --list     # also print what every spell sends, with names and tags
    python3 -I tools/ci/check_spell_fx.py --ids      # the effect ids sent by spells that the table does not know

Needs lua5.3 (CI has it). Deterministic; stdlib only.
"""
import concurrent.futures
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SPELLDATA = os.path.join(ROOT, 'client/overlay/modules/game_chaosspells/spelldata.lua')
SPELLS_XML = os.path.join(ROOT, 'server/data/spells/chaos/spells_chaos.xml')
TAGS = os.path.join(ROOT, 'server/data/spells/spell_fx_elements.csv')
ALLOW = os.path.join(ROOT, 'server/data/spells/spell_fx_allow.csv')
FORMS = os.path.join(ROOT, 'server/data/spells/forms.csv')
FORM_ALLOW = os.path.join(ROOT, 'server/data/spells/spell_fx_forms.csv')
AWAKENED = os.path.join(ROOT, 'server/data/spells/awakened.csv')
PROBE = os.path.join(ROOT, 'tools/ci/spell_fx_probe.lua')
CLIENT_PAIR = os.path.join(ROOT, 'server/tools/client_pair.py')
LIVE_OPEN = os.path.join(ROOT, 'server/data/spells/spell_fx_live_open.csv')

ELEMENTS = ('physical', 'fire', 'ice', 'energy', 'earth', 'holy', 'death', 'arcane')
ANY = 'any'
VOC = {'Mystic': 1, 'Ranger': 3, 'Warrior': 4, 'Elementalist': 5, 'Deadeye': 7, 'Juggernaut': 8, 'Illusionist': 10,
       'Thief': 11, 'Ninja': 12, 'Samurai': 13, 'Berserker': 14, 'Beastmaster': 15, 'Monk': 17, 'Shadowfist': 18,
       'Iron Sage': 19, 'Necromancer': 20, 'Lich': 21, 'Bone Lord': 22, 'Templar': 23, 'Inquisitor': 24,
       'Sentinel': 25}
# spells with an element whose cast sends no effect in the mock (state dependent); may only fall
UNPROBED_MAX = 3
# O982: the dashes and leaps of the new spells land on a free tile, which the mock gives only with ground under it: these run with
# a plain floor on every tile (spell_fx_probe.lua CHAOS_PROBE_GROUND)
GROUND_PROBE = {'Shieldwall Charge', 'Backstab Rush', 'Hundred Shadows', 'Wind Path Blade'}


def spell_elements(path=SPELLDATA):
    """{spell id: (name, element)} of the spells of the client list that have an element"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    out = {}
    for m in re.finditer(r'\{ id = (\d+), name = "([^"]+)"[^\n]*?element = "(\w+)"', text):
        out[int(m.group(1))] = (m.group(2), m.group(3))
    return out


def chaos_spells(path=SPELLS_XML):
    """[{id, name, script, vocs}] of the instant spells of spells_chaos.xml"""
    with open(path, encoding='utf-8') as f:
        text = re.sub(r'<!--.*?-->', '', f.read(), flags=re.S)
    out = []
    for m in re.finditer(r'<instant\s([^>]*)>(.*?)</instant>', text, re.S):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        vocs = re.findall(r'vocation name="([^"]*)"', m.group(2))
        out.append({'id': int(a['spellid']), 'name': a['name'], 'script': a['script'], 'vocs': vocs})
    return out


def read_csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def load_tags(path=TAGS):
    """{effect id: (name, element)}"""
    out = {}
    for r in read_csv(path):
        out[int(r['id'])] = (r['name'], r['element'])
    return out


def load_allow(path=ALLOW):
    """{(spell id, effect id): reason}"""
    out = {}
    for r in read_csv(path):
        out[(int(r['spell_id']), int(r['effect_id']))] = r['reason']
    return out


def load_forms(path=FORMS):
    """{spell id: {(tier, pick): kind}} of server/data/spells/forms.csv (tier 1 or 2)"""
    out = {}
    for r in read_csv(path):
        out.setdefault(int(r['id']), {})[(1 if r['tier'] == 'I' else 2, int(r['pick']))] = r['kind']
    return out


def load_form_allow(path=FORM_ALLOW):
    """{(spell id, tier, pick, effect id): reason}"""
    out = {}
    for r in read_csv(path):
        out[(int(r['spell_id']), int(r['tier']), int(r['pick']), int(r['effect_id']))] = r['reason']
    return out


WEAKEST = ('fire', 'ice', 'energy', 'earth', 'holy', 'death')


def form_cases(kinds, tier, pick):
    """[(packed state, weakest element or '', expected element or None)] for one Form of a spell: the state is the rank of the tier and
    the picks that make exactly this Form the one that converts; expected None: the spell's own element"""
    if tier == 1:
        state, active = 10 + 32 * pick, [kinds[(1, pick)]]
    else:
        # a Form I pick that does not convert, so the conversion measured is this Form's
        f1 = next((p for p in (1, 2) if not kinds[(1, p)].startswith('SHIFT')), 1)
        state, active = 20 + 32 * f1 + 128 * pick, [kinds[(1, f1)], kinds[(2, pick)]]
    conv = None
    for k in active:
        if k.startswith('SHIFT:') or k.startswith('ASCEND:'):
            conv = k.split(':')[1]
    if conv == 'weakest':
        return [(state, el, el) for el in WEAKEST]
    return [(state, '', conv)]


def awaken_case(kinds):
    """(packed state, weakest element or '', expected element or None) of the awakened spell: rank 20, both Forms picked (the ones that do not
    convert the element when there are such), bit 9 (512); expected None: the spell's own element"""
    def conv(k):
        return k.split(':')[1] if k.startswith(('SHIFT:', 'ASCEND:')) else None
    f1 = next((p for p in (1, 2) if conv(kinds[(1, p)]) is None), 1)
    f2 = next((p for p in (1, 2) if conv(kinds[(2, p)]) is None), 1)
    c = conv(kinds[(2, f2)]) or conv(kinds[(1, f1)])
    weak = ''
    if c == 'weakest':
        weak, c = 'fire', 'fire'
    return 20 + 32 * f1 + 128 * f2 + 512, weak, c


def element_ok(spell_element, effect_element):
    return effect_element == ANY or effect_element == spell_element


def violations(sent, spells, tags, allow):
    """sent: {spell id: set of effect ids}. Returns (errors, used allow keys). An id without a tag is an error too."""
    errors, used = [], set()
    for sid in sorted(sent):
        if sid not in spells:
            continue
        name, element = spells[sid]
        for eid in sorted(sent[sid]):
            tag = tags.get(eid)
            if tag is None:
                errors.append('%s (%d, %s): effect %d has no element tag in spell_fx_elements.csv' % (name, sid, element, eid))
            elif not element_ok(element, tag[1]):
                if (sid, eid) in allow:
                    used.add((sid, eid))
                else:
                    errors.append('%s (%d, %s) sends %s (%d, %s): another element; pick an effect of its own element or add '
                                  'a reason row to spell_fx_allow.csv' % (name, sid, element, tag[0], eid, tag[1]))
    return errors, used


def live_pair(path=CLIENT_PAIR):
    """PAIR_ASSETS of server/tools/client_pair.py: the pair the shipped client has (O1033)"""
    with open(path, encoding='utf-8') as f:
        m = re.search(r'^PAIR_ASSETS = (\d+)', f.read(), re.M)
    return int(m.group(1))


def load_live_open(path=LIVE_OPEN):
    """{(spell id, effect id): reason} of spell_fx_live_open.csv: flags of the live pair runs that are open (O1033), counted, not
    failed; the list may only shrink (a row no run needs fails)"""
    if not os.path.exists(path):
        return {}
    return {(int(r['spell_id']), int(r['effect_id'])): r['reason'] for r in read_csv(path)}


ERR_KEY = re.compile(r'^.*?\((\d+)(?:, \w+)?\).*? sends \w+ \((\d+), \w+\)')


def split_open(errors, open_rows):
    """(errors not open, open keys used): an error line is open when its (spell id, effect id) is a row of spell_fx_live_open.csv"""
    left, used = [], set()
    for e in errors:
        m = ERR_KEY.match(e)
        key = (int(m.group(1)), int(m.group(2))) if m else None
        if key in open_rows:
            used.add(key)
        else:
            left.append(e)
    return left, used


def make_root():
    root = tempfile.mkdtemp(prefix='spellfx_')
    for sub in ('data/scripts', 'data/spells/scripts'):
        os.makedirs(os.path.join(root, sub))
    os.symlink(FORMS, os.path.join(root, 'data/spells/forms.csv'))
    os.symlink(AWAKENED, os.path.join(root, 'data/spells/awakened.csv'))
    os.symlink(os.path.join(ROOT, 'server/data/lib'), os.path.join(root, 'data/lib'))
    os.symlink(os.path.join(ROOT, 'server/data/scripts/chaos'), os.path.join(root, 'data/scripts/chaos'))
    os.symlink(os.path.join(ROOT, 'server/data/spells/chaos'), os.path.join(root, 'data/spells/scripts/chaos'))
    return root


def parse_probe(lines):
    """the effect ids of the ME lines; a puff after a CANCEL line is the cancel puff, not a cast effect"""
    ids = []
    cancel = False
    for line in lines:
        p = line.split('\t')
        if p[0] == 'CANCEL':
            cancel = True
        elif p[0] == 'ME' and len(p) > 1 and p[1].isdigit():
            if cancel and p[1] == '3':
                continue
            ids.append(int(p[1]))
    return ids


def run_probe(root, spell, voc, dx, state=0, weakest='', pair=0, rich=False, direction=None):
    cmd = ['lua5.3', PROBE, str(VOC[voc]), str(spell['id']), spell['script'], '300', str(dx)]
    if state or pair:
        cmd += [str(state), weakest]
        if pair or rich:
            cmd += [str(pair)]
        if rich or direction is not None:
            cmd += ['rich' if rich else 'plain']
        if direction is not None:
            cmd += [str(direction)]
    env = dict(os.environ, CHAOS_PROBE_GROUND='1') if spell['name'] in GROUND_PROBE else None
    p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=60, env=env)
    return p.stdout.strip().split('\n') if p.stdout.strip() else []


def probe_spell(root, spell, state=0, weakest='', pair=0, rich=False, direction=None):
    """effect ids over every vocation of the spell (the class swaps differ by vocation); a target out of reach is
    tried again close. state / weakest: the Form of the cast; pair: the client pair of the run (spell_fx_probe.lua)"""
    ids = set()
    for voc in spell['vocs']:
        if voc not in VOC:
            continue
        lines = run_probe(root, spell, voc, 5, state, weakest, pair, rich, direction)
        if any(l.startswith('CANCEL') for l in lines):
            more = run_probe(root, spell, voc, 1, state, weakest, pair, rich, direction)
            if len(parse_probe(more)) > len(parse_probe(lines)):
                lines = more
        ids.update(parse_probe(lines))
    return ids


def probe_forms(spells, wanted, forms, pair=0):
    """{(spell id, tier, pick, weakest element, expected element): effect ids} for every Form of the wanted spells"""
    root = make_root()
    try:
        jobs = []
        for s in spells:
            if s['id'] in wanted and s['id'] in forms:
                for (tier, pick) in sorted(forms[s['id']]):
                    for state, weak, want in form_cases(forms[s['id']], tier, pick):
                        jobs.append((s, tier, pick, state, weak, want))
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(lambda j: probe_spell(root, j[0], j[3], j[4], pair), jobs))
        return {(j[0]['id'], j[1], j[2], j[4], j[5]): r for j, r in zip(jobs, results)}
    finally:
        shutil.rmtree(root, ignore_errors=True)


def load_awakened(path=AWAKENED):
    """{spell id: kind} of server/data/spells/awakened.csv"""
    return {int(r['id']): r['kind'] for r in read_csv(path)}


def awaken_conv_case(kinds):
    """like awaken_case, but the picks that convert the element (SHIFT / ASCEND, the last one acts): None when the spell has no such Form.
    The awakened cast must show the kit of the NEW element (O711)"""
    def conv(k):
        return k.split(':')[1] if k.startswith(('SHIFT:', 'ASCEND:')) else None
    f1s = [p for p in (1, 2) if conv(kinds[(1, p)])]
    f2s = [p for p in (1, 2) if conv(kinds[(2, p)])]
    if not f1s and not f2s:
        return None
    f1 = f1s[0] if f1s else 1
    f2 = f2s[0] if f2s else 1
    c = conv(kinds[(2, f2)]) if f2s else conv(kinds[(1, f1)])
    weak = ''
    if c == 'weakest':
        weak, c = 'fire', 'fire'
    return 20 + 32 * f1 + 128 * f2 + 512, weak, c


def probe_awakened(spells, wanted, forms, awakened, pair=0, case=awaken_case, direction=None):
    """{spell id: (weakest element, expected element, effect ids)} of the awakened version of the wanted spells; pair 76: the run has
    the awakened look kit (O711); case: awaken_case (picks that keep the element) or awaken_conv_case (picks that convert it)"""
    root = make_root()
    try:
        jobs = []
        for s in spells:
            if s['id'] in wanted and s['id'] in forms and s['id'] in awakened:
                got = case(forms[s['id']])
                if got is None:
                    continue
                state, weak, want = got
                jobs.append((s, state, weak, want))
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(lambda j: probe_spell(root, j[0], j[1], j[2], pair, pair >= KIT_PAIR and j[0]['name'] in RICH_PROBE, direction), jobs))
        return {j[0]['id']: (j[2], j[3], r) for j, r in zip(jobs, results)}
    finally:
        shutil.rmtree(root, ignore_errors=True)


KIT_IDS = os.path.join(ROOT, 'server/data/lib/chaos_awakened_fx_ids.lua')
KIT_PAIR = 76
# awakened spells whose cast sends effects below pair 76 but no kit effect at pair 76, each with its reason (the list may only shrink; empty since
# the rich mock below runs the 8 casts that the plain mock could not).
# the awakened casts that need more than the plain mock to run (O711): the awakened run of these gets the rich mock of spell_fx_probe.lua
# (a clock past the cast time for the cast-time spells, a corpse on every tile, a skeleton of the caster, ground on every tile, the hit
# effect of doTargetCombat recorded), in the runs at pair 76 only: there the look holds back the effects of the cast's own timers and rings, so
# what is left is the kit and what escaped it. Other spells and every plain, Form and pair 0 run keep the plain mock.
RICH_PROBE = {'Glacial Doom', 'Doomtide', 'Primordial Squall', 'Colossus Fall', 'Corpse Explosion', 'Bone Offering', 'Hail of Dawn',
              'Umbral Stride'}
HEADING_PAIR = 77                 # O711 follow-up: a line and a wave heading north, south and west (effects 5394..5441)
HEADING_DIRS = {'north': 0, 'south': 2, 'west': 3}    # the direction constants of the engine
NOKIT_ALLOWED = {
    # O1033: from client pair 73 the line of these two is one pack beam of data/lib/chaos_area_fx.lua (C.beams), sent to each
    # spectator (the mock has none), and the awakened cast keeps that beam instead of the kit line. Seen once the probe handed the
    # pair libraries the run's pair; open: route the beam through the awakened look or keep it by design (owner)
    'Lance of Vigil': 'pack beam of chaos_area_fx.lua from pair 73 (O1033, open)',
    'Soulrend Beam': 'pack beam of chaos_area_fx.lua from pair 73 (O1033, open)',
}


KIT_ROW = re.compile(r'af_\w+ = \{id = (\d+), dx = -?\d+, dy = -?\d+, ms = \d+, element = "(\w+)", shape = "(\w+)", heading = "(\w+)"\}')


def load_kit(path=KIT_IDS):
    """{effect id: (element, shape)} of the 88 kit effects of data/lib/chaos_awakened_fx_ids.lua (the 40 of pair 76 and the 48 headings of pair 77)"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    return {int(m.group(1)): (m.group(2), m.group(3)) for m in KIT_ROW.finditer(text)}


def load_kit_headings(path=KIT_IDS):
    """{effect id: heading} of the same rows: east for the 40 of pair 76, north / south / west for the 48 of pair 77"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    return {int(m.group(1)): m.group(4) for m in KIT_ROW.finditer(text)}


def heading_violations(east_run, head_run, heading, kit, heads):
    """east_run / head_run: the awakened runs at pair 77 facing east / facing `heading` ({spell id: (weakest, expected element, effect ids)}).
    A cast whose kit effect is a line or a wave sends, facing `heading`, the same element and shape drawn in that heading; any other kit
    effect, and a cast with none, is the east run's, unchanged. Returns the errors"""
    errors = []
    for sid in sorted(east_run):
        sent_e = sorted(i for i in east_run[sid][2] if i in kit)
        sent_h = sorted(i for i in head_run.get(sid, (None, None, set()))[2] if i in kit)
        where = 'awakened spell %d facing %s at pair %d' % (sid, heading, HEADING_PAIR)
        if len(sent_e) != 1:
            if sent_h != sent_e:
                errors.append('%s: the kit effects %s differ from the east run %s' % (where, sent_h, sent_e))
            continue
        el, shape = kit[sent_e[0]]
        if shape not in ('line', 'wave'):
            if sent_h != sent_e:
                errors.append('%s: a %s has no heading, it sends %s, not %s' % (where, shape, sent_h, sent_e))
            continue
        if len(sent_h) != 1 or kit[sent_h[0]] != (el, shape) or heads.get(sent_h[0]) != heading:
            errors.append('%s: the %s %s should be drawn heading %s, it sends %s' % (where, el, shape, heading, sent_h))
    return errors


def kit_violations(plain, kit_run, spells, awakened, kit):
    """plain: the awakened runs below pair 76, kit_run: the same at pair 76 ({spell id: (weakest, expected element, effect ids)}). At pair 76
    every kit effect an awakened cast sends is the kit of the element it shows (a Form's conversion, else its own, `arcane` when the kit has
    none), the kit is sent once a cast, and a spell that sent effects below pair 76 sends a kit effect now.
    Returns (errors, names of the spells with no kit effect)"""
    errors, nokit = [], []
    for sid in sorted(kit_run):
        weak, want, ids = kit_run[sid]
        name, element = spells[sid]
        shown = want or element
        where = 'awakened %s (%d) %s at pair %d' % (name, sid, awakened[sid], KIT_PAIR)
        sent = sorted(i for i in ids if i in kit)
        for eid in sent:
            if kit[eid][0] != shown:
                errors.append('%s sends the kit %s %s (%d) but shows %s' % (where, kit[eid][0], kit[eid][1], eid, shown))
        if len(sent) > 1:
            errors.append('%s sends %d kit effects, a cast sends the kit once' % (where, len(sent)))
        if plain.get(sid) and plain[sid][2] and not sent:
            nokit.append(name)
    return errors, nokit


def awakened_violations(sent, spells, tags, awakened, base_allow=None):
    """sent: {spell id: (weakest, expected element, effect ids)}. The awakened spell sends the element it shows (a conversion's, else its own;
    a spell that does not convert also keeps the reasons of spell_fx_allow.csv). Returns the errors"""
    errors = []
    base_allow = base_allow or {}
    for sid in sorted(sent):
        weak, want, ids = sent[sid]
        name, element = spells[sid]
        shown = want or element
        for eid in sorted(ids):
            tag = tags.get(eid)
            where = 'awakened %s (%d) %s' % (name, sid, awakened[sid])
            if tag is None:
                errors.append('%s: effect %d has no element tag in spell_fx_elements.csv' % (where, eid))
            elif not element_ok(shown, tag[1]) and not (want is None and (sid, eid) in base_allow):
                errors.append('%s sends %s (%d, %s) but shows %s: its signature must use the effects of the spell\'s element' % (
                    where, tag[0], eid, tag[1], shown))
    return errors


def form_violations(sent, spells, tags, allow, forms, base_allow=None):
    """sent: {(spell id, tier, pick, weakest, expected element): effect ids}. A Form sends the element it shows (the conversion's, else the
    spell's own; a Form that does not convert also keeps the reasons the spell itself has in spell_fx_allow.csv). Returns (errors, used
    allow keys)"""
    errors, used = [], set()
    base_allow = base_allow or {}
    for key in sorted(sent, key=lambda k: (k[0], k[1], k[2], k[3], k[4] or '')):
        sid, tier, pick, weak, want = key
        name, element = spells[sid]
        shown = want or element
        kind = forms[sid][(tier, pick)]
        for eid in sorted(sent[key]):
            tag = tags.get(eid)
            where = '%s (%d) Form %s%d %s%s' % (name, sid, 'I' if tier == 1 else 'II', pick, kind, ' [weakest %s]' % weak if weak else '')
            if tag is None:
                errors.append('%s: effect %d has no element tag in spell_fx_elements.csv' % (where, eid))
            elif not element_ok(shown, tag[1]):
                if (sid, tier, pick, eid) in allow:
                    used.add((sid, tier, pick, eid))
                elif want is None and (sid, eid) in base_allow:
                    pass
                else:
                    errors.append('%s sends %s (%d, %s) but shows %s: pick an effect of that element or add a reason row to '
                                  'spell_fx_forms.csv' % (where, tag[0], eid, tag[1], shown))
    return errors, used


def probe_all(spells, wanted, pair=0):
    """{spell id: effect ids} of the plain casts; pair: the client pair of the run (0: none, the probe folder has no config.lua)"""
    root = make_root()
    try:
        todo = [s for s in spells if s['id'] in wanted]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(lambda s: probe_spell(root, s, pair=pair), todo))
        return {s['id']: r for s, r in zip(todo, results)}
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main(argv):
    if shutil.which('lua5.3') is None:
        print('check_spell_fx: lua5.3 not found')
        return 1
    elements = spell_elements()
    spells = chaos_spells()
    tags = load_tags()
    allow = load_allow()
    problems = []
    for eid, (name, el) in tags.items():
        if el != ANY and el not in ELEMENTS:
            problems.append('tag of effect %d (%s): unknown element %s' % (eid, name, el))
    for (sid, eid), reason in allow.items():
        if sid not in elements:
            problems.append('allow row of spell %d: the spell has no element in spelldata' % sid)
        if eid not in tags:
            problems.append('allow row of effect %d: no tag' % eid)
        if not reason.strip():
            problems.append('allow row %d / %d: a reason is needed' % (sid, eid))
    forms = load_forms()
    form_allow = load_form_allow()
    for (sid, tier, pick, eid), reason in form_allow.items():
        if sid not in forms or (tier, pick) not in forms[sid]:
            problems.append('Form allow row of spell %d Form %d/%d: no such Form' % (sid, tier, pick))
        if eid not in tags:
            problems.append('Form allow row of effect %d: no tag' % eid)
        if not reason.strip():
            problems.append('Form allow row %d / %d / %d / %d: a reason is needed' % (sid, tier, pick, eid))
    sent = probe_all(spells, set(elements))
    unprobed = sorted(s for s in elements if not sent.get(s))
    if '--ids' in argv:
        unknown = sorted(set(i for ids in sent.values() for i in ids) - set(tags))
        print(' '.join(str(i) for i in unknown))
        return 0
    errors, used = violations(sent, elements, tags, allow)
    problems.extend(errors)
    form_sent = probe_forms(spells, set(elements), forms)
    form_errors, form_used = form_violations(form_sent, elements, tags, form_allow, forms, allow)
    problems.extend(form_errors)
    awakened = load_awakened()
    awake_sent = probe_awakened(spells, set(elements), forms, awakened)
    problems.extend(awakened_violations(awake_sent, elements, tags, awakened, allow))
    # O711: the same awakened casts at client pair 76: the kit effects of the element the cast shows, the element rule for the rest
    kit_sent = probe_awakened(spells, set(elements), forms, awakened, KIT_PAIR)
    problems.extend(awakened_violations(kit_sent, elements, tags, awakened, allow))
    kit_errors, nokit = kit_violations(awake_sent, kit_sent, elements, awakened, load_kit())
    problems.extend(kit_errors)
    # a Form that converts the element: the awakened cast shows the kit of the new element, and nothing of the old one
    conv_sent = probe_awakened(spells, set(elements), forms, awakened, KIT_PAIR, awaken_conv_case)
    problems.extend(awakened_violations(conv_sent, elements, tags, awakened, allow))
    conv_errors, _ = kit_violations({}, conv_sent, elements, awakened, load_kit())
    problems.extend(conv_errors)
    # O711 headings, pair 77: the same casts facing east (the kit as at pair 76) and facing north, south and west
    east77 = probe_awakened(spells, set(elements), forms, awakened, HEADING_PAIR)
    problems.extend(awakened_violations(east77, elements, tags, awakened, allow))
    problems.extend(heading_violations(kit_sent, east77, 'east', load_kit(), load_kit_headings()))
    for hname, hdir in sorted(HEADING_DIRS.items()):
        head_sent = probe_awakened(spells, set(elements), forms, awakened, HEADING_PAIR, awaken_case, hdir)
        problems.extend(awakened_violations(head_sent, elements, tags, awakened, allow))
        k_errors, _ = kit_violations({}, head_sent, elements, awakened, load_kit())
        problems.extend(k_errors)
        problems.extend(heading_violations(east77, head_sent, hname, load_kit(), load_kit_headings()))
    for name in sorted(set(nokit) - set(NOKIT_ALLOWED)):
        problems.append('awakened %s sends effects below pair %d but no kit effect at it: route its effects through Vfx / ChaosSpell.fx / '
                        'Combat or add a reason to NOKIT_ALLOWED' % (name, KIT_PAIR))
    for name in sorted(set(NOKIT_ALLOWED) - set(nokit)):
        problems.append('NOKIT_ALLOWED row %s is not needed any more: remove it' % name)
    for sid in sorted(set(forms) - set(awakened)):
        problems.append('spell %d has Forms but no row in awakened.csv' % sid)
    # O1033: the plain casts and the Forms again at the live pair (client_pair.py PAIR_ASSETS): the probe hands the libraries a
    # config.lua with that pair, so the pair gates (chaos_new_spell_fx.lua and the others) send what players get
    live = live_pair()
    live_open = load_live_open()
    live_sent = probe_all(spells, set(elements), live)
    live_errors, live_used_allow = violations(live_sent, elements, tags, allow)
    live_form = probe_forms(spells, set(elements), forms, live)
    live_form_errors, live_form_used = form_violations(live_form, elements, tags, form_allow, forms, allow)
    form_used |= live_form_used
    live_left, open_used = split_open(['at pair %d: %s' % (live, e) for e in live_errors + live_form_errors], live_open)
    problems.extend(live_left)
    for key in sorted(set(live_open) - open_used):
        problems.append('spell_fx_live_open.csv row %d / %d is not needed any more: remove it' % key)
    for (sid, eid), reason in sorted(live_open.items()):
        if not reason.strip():
            problems.append('spell_fx_live_open.csv row %d / %d: a reason is needed' % (sid, eid))
    for key in sorted(set(allow) - used - live_used_allow):
        problems.append('allow row %d / %d is not needed any more: remove it' % key)
    for key in sorted(set(form_allow) - form_used):
        problems.append('Form allow row %d / %d / %d / %d is not needed any more: remove it' % key)
    if len(unprobed) > UNPROBED_MAX:
        problems.append('%d spells send nothing in the probe, at most %d: %s' % (
            len(unprobed), UNPROBED_MAX, ', '.join(elements[s][0] for s in unprobed)))
    if '--list' in argv:
        for sid in sorted(sent):
            print('%d %s (%s): %s' % (sid, elements[sid][0], elements[sid][1], ', '.join(
                '%d %s %s' % (i, tags.get(i, ('?', '?'))[0], tags.get(i, ('?', '?'))[1]) for i in sorted(sent[sid]))))
    if problems:
        print('check_spell_fx FAILED:')
        for p in problems:
            print('  ' + p)
        return 1
    print('check_spell_fx: ok (%d spells with an element, %d probed, %d not probed, %d effect ids tagged, %d reasons; %d Form runs, '
          '%d Form reasons; %d awakened runs, %d at pair %d; live pair %d: %d plain and %d Form runs, %d open rows)' % (
              len(elements), len(elements) - len(unprobed), len(unprobed), len(tags), len(allow), len(form_sent), len(form_allow),
              len(awake_sent), len(kit_sent), KIT_PAIR, live, len(live_sent), len(live_form), len(live_open)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
