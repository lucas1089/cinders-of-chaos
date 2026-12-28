#!/usr/bin/env python3
"""The new spells of O982 drawn with the effects of the purchased Vol. 4 set where they fit better (O1002, pair 122).

Owner 2026-12-13 (pt-BR): "Quanto as magias dos zips novos, use as que podem se encaixar". The picked effects and missiles
of client/tools/sprites/gen_spellcraft4_fx.py (effects 9757-10437, missiles 420-446, client pair 122) are
offered to every name of data/lib/chaos_new_spell_fx_ids.lua. A name takes a Vol. 4 effect only when it fits better than
its O993 pick (server/tools/map_new_spell_pack_fx.py): the same score of words, element and size, the Vol. 4 pick at least
MARGIN higher (a hand-reviewed O993 pick at least HAND_MARGIN higher) and at least MIN_SCORE, so a weak fit never
replaces a weak one. No art is read: the choice is by the catalog
server/data/spells/spellcraft4_fx_catalog.csv and the names.

    python3 -I server/tools/map_spellcraft4_fx.py            # writes the table and the ids file
    python3 -I server/tools/map_spellcraft4_fx.py --check    # CI: both current, every rule held

The rule, per name (role and element from the O993 table, so a name keeps its shape):
  pool      the Vol. 4 families of ROLES; a cone takes a cone set, a beam a wave set (8 headings, sent once from the
            caster); its plain `alt` stays the O993 alt
  element   the tag is the name's element or `any` (check_spell_fx.py's rule)
  once      every Vol. 4 effect and missile is taken by one name only; the melee sets stay for weapon hits
  hand      server/data/spells/spellcraft4_spell_overrides.csv (name, art, reason): art a Vol. 4 name wins over the rule,
            art `keep` keeps the O993 pick; every row came from a local review of the cut strips
Out: server/data/spells/spellcraft4_spell_fx.csv (the remapped names: role, the O993 pick, the Vol. 4 pick, scores, reason)
and server/data/lib/chaos_spellcraft4_spell_ids.lua (ChaosSpellcraft4SpellIds), read by data/lib/chaos_new_spell_fx.lua
only while config.lua chaosClientPair is 122 or more: below it every name sends what it sent before, byte for byte.
"""
import csv
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import map_new_spell_pack_fx as M  # noqa: E402

ROOT = M.ROOT
SRV = M.SRV
SC4_IDS = os.path.join(SRV, 'lib', 'chaos_spellcraft4_fx_ids.lua')
SC4_CAT = os.path.join(SRV, 'spells', 'spellcraft4_fx_catalog.csv')
OVERRIDES = os.path.join(SRV, 'spells', 'spellcraft4_spell_overrides.csv')
TABLE = os.path.join(SRV, 'spells', 'spellcraft4_spell_fx.csv')
OUT_LUA = os.path.join(SRV, 'lib', 'chaos_spellcraft4_spell_ids.lua')
PAIR = 122
MARGIN = 1.0
MIN_SCORE = 3.0
HAND_MARGIN = 3.0
# art the owner sent back on 2026-12-26 (Static Orb, Enfeeble, Censer Flare, Cloak of the Guild return to their O993 pick): the rule
# gives it to no other name, so no other spell changes with them
RETIRED = {'sc4_tesla_tri_orb', 'sc4_bat_cursed_mark', 'sc4_pyre_compass', 'sc4_bat_swarm_cloak'}
FIELDS = ['name', 'line', 'role', 'element', 'was', 'was_score', 'art', 'id', 'score', 'reason']
# role -> [(family, max tiles a side)] of the Vol. 4 catalog
ROLES = {
    'hit': [('impact', 3), ('burst', 3)],
    'tile': [('tile', 2), ('impact', 2)],
    'warn': [('circle', 3), ('tile', 2)],
    'area': [('area', 7), ('burst', 5), ('circle', 5)],
    'aura': [('aura', 3)],
    'buff': [('status', 3), ('aura', 3)],
    'debuff': [('status', 3)],
    'heal': [('aura', 3), ('status', 3)],
    'cone': [('cone', 8)],
    'beam': [('wave', 8)],
    'missile': [('missile', 3)],
}
# words of a Vol. 4 name that draw the opposite of a role (the local review, O1002): a heal, buff or aura never wears a
# plague, a taunt, a brand or quicksilver; an attack or a debuff never wears a healing bloom or a revive halo; a cone or
# a wave of a spell is never a weapon swing (the halberd set reads as a melee hit)
_KIND = ('plague', 'taunted', 'branded', 'cursed', 'quicksilver')
_HARM = ('mending', 'revive')
AVOID = {'heal': _KIND, 'buff': _KIND, 'aura': _KIND, 'debuff': _HARM, 'hit': _HARM, 'tile': _HARM, 'area': _HARM,
         'warn': _HARM, 'cone': _HARM + ('halberd',), 'beam': _HARM + ('halberd',), 'missile': ()}


def catalog():
    ids = M.ids_rows(SC4_IDS)
    out = {}
    for r in csv.DictReader(open(SC4_CAT, encoding='utf-8')):
        e = dict(ids[r['name']])
        w, h = (int(v) for v in r['size'].split('x'))
        e.update(pool='sc4', family=r['family'], shape=r['shape'], size=(w, h), el=r['element'])
        out[r['name']] = e
    return out


def candidates(cat, role):
    """[(name, entry, family rank)] of the role: plain effects, or heading bases (cone, beam)"""
    out = []
    seen = set()
    for name in sorted(cat):
        e = cat[name]
        if any(w in name for w in AVOID[role]):
            continue
        for rank, (fam, cap) in enumerate(ROLES[role]):
            if e['family'] != fam:
                continue
            if role in ('cone', 'beam'):
                base = M.head_base(name)
                if not base or base in seen:
                    break
                if not all('%s_%s' % (base, d) in cat for d in M.DIRS):
                    break
                seen.add(base)
                out.append((base, cat['%s_e' % base], rank))
            else:
                if ':' in e['shape']:
                    break
                if (role == 'missile') != (e['kind'] == 'missile'):
                    break
                if max(e['size']) > cap:
                    break
                out.append((name, e, rank))
            break
    return out


def score_of(words, el, role, name, e, rank):
    return M.score(words, el, role, re.sub(r'^sc4_', 'sc3_', name), e, rank)


def overrides(path=OVERRIDES):
    if not os.path.exists(path):
        return {}
    return {r['name']: (r['art'], r['reason']) for r in csv.DictReader(open(path, encoding='utf-8'))}


def assign(base_rows=None, cat=None, old_cat=None, hand=None):
    """[row dicts] of the remapped names, in name order"""
    base_rows = list(csv.DictReader(open(M.TABLE, encoding='utf-8'))) if base_rows is None else base_rows
    cat = catalog() if cat is None else cat
    old_cat = M.catalogs() if old_cat is None else old_cat
    hand = overrides() if hand is None else hand
    old_hand = M.overrides()
    used = {a for a, _ in hand.values() if a != 'keep'} | RETIRED
    pools = {role: candidates(cat, role) for role in ROLES}
    scored = []
    for r in base_rows:
        name, role, el = r['name'], r['role'], r['element']
        words = M.words_of(name, *r['spell'].split()) | set(M.ROLE_WORDS[role].split())
        was = r['art']
        old_e = old_cat['%s_e' % was] if role in ('cone', 'beam') else old_cat[was]
        old_rank = next((i for i, (p, f, _) in enumerate(M.ROLES[role]) if p == old_e['pool'] and f == old_e['family']), 9)
        was_score = score_of(words, el, role, re.sub(r'^(m3|m4|mv|sc3)_', 'sc3_', was), old_e, old_rank)
        cands = []
        for n, e, rank in pools[role]:
            if not M.element_ok(el, e['el']):
                continue
            cands.append((score_of(words, el, role, n, e, rank), n))
        cands.sort(key=lambda sn: (-sn[0], sn[1]))
        need = MARGIN + (HAND_MARGIN - MARGIN if name in old_hand else 0)
        scored.append((r, was, was_score, cands, need))
    rows = {}
    # hand rows first, then the names with the largest gain, so the best fit wins a contested effect
    for r, was, was_score, cands, need in scored:
        if r['name'] in hand and hand[r['name']][0] != 'keep':
            art, why = hand[r['name']]
            s = next((sc for sc, n in cands if n == art), None)
            rows[r['name']] = dict(r, was=was, was_score=was_score, art=art, score=s, reason=why)
    order = sorted((t for t in scored if t[0]['name'] not in hand),
                   key=lambda t: (-((t[3][0][0] if t[3] else -99) - t[2]), t[0]['name']))
    for r, was, was_score, cands, need in order:
        for s, n in cands:
            if n in used:
                continue
            if s >= was_score + need and s >= MIN_SCORE:
                used.add(n)
                rows[r['name']] = dict(r, was=was, was_score=was_score, art=n, score=s, reason='rule')
            break
    for name, r in rows.items():
        r['id'] = cat['%s_e' % r['art']]['id'] if r['role'] in ('cone', 'beam') else cat[r['art']]['id']
    return [rows[n] for n in sorted(rows)]


def fmt(s):
    return '' if s is None else '%.1f' % s


def table_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({'name': r['name'], 'line': r['line'], 'role': r['role'], 'element': r['element'], 'was': r['was'],
                    'was_score': fmt(r['was_score']), 'art': r['art'], 'id': r['id'], 'score': fmt(r['score']),
                    'reason': r['reason']})
    return buf.getvalue()


def lua_text(rows, cat):
    out = ['-- GENERATED by server/tools/map_spellcraft4_fx.py from server/data/spells/spellcraft4_spell_fx.csv (O1002). Do not edit by hand.',
           '-- The names of the new spells (O982) that fit an effect of the purchased Vol. 4 set better than their O993 pick',
           '-- (docs/CREDITS.md; effects 9757-10437, missiles 420-446 of client pair %d). effects: a plain effect, `src` the' % PAIR,
           '-- Vol. 4 name. heads: a cone or wave set, n ne e se s sw w nw, sent once from the caster (its plain alt stays the',
           '-- O993 one). missiles: fb the one-byte missile of a client without 16-bit missiles (O737). Read by',
           '-- data/lib/chaos_new_spell_fx.lua, which sends them only while config.lua chaosClientPair is %d or more.' % PAIR,
           'ChaosSpellcraft4SpellIds = {',
           '\tpair = %d,' % PAIR,
           '\teffects = {']
    for r in rows:
        if r['role'] in ('missile', 'cone', 'beam'):
            continue
        out.append('\t\t%s = {%s, src = "%s"},' % (r['name'], M._eff(cat[r['art']]), r['art']))
    out.append('\t},')
    out.append('\theads = {')
    for r in rows:
        if r['role'] not in ('cone', 'beam'):
            continue
        out.append('\t\t%s = {src = "%s",' % (r['name'], r['art']))
        for d in M.DIRS:
            out.append('\t\t\t%s = {%s},' % (d, M._eff(cat['%s_%s' % (r['art'], d)])))
        out.append('\t\t},')
    out.append('\t},')
    out.append('\tmissiles = {')
    for r in rows:
        if r['role'] != 'missile':
            continue
        e = cat[r['art']]
        out.append('\t\t%s = {id = %d, %sfb = %d, el = "%s", src = "%s"},' % (r['name'], e['id'], M.missile_at(e), e['fb'], e['el'], r['art']))
    out.append('\t},')
    out.append('}')
    return '\n'.join(out) + '\n'


def problems(rows, cat, base_rows, tagmap):
    p = []
    base = {r['name']: r for r in base_rows}
    seen = {}
    for r in rows:
        name, role = r['name'], r['role']
        if name not in base:
            p.append('%s: not a name of the O993 table' % name)
            continue
        if role != base[name]['role'] or r['element'] != base[name]['element']:
            p.append('%s: role or element differs from the O993 table' % name)
        k = r['art']
        if not k.startswith('sc4_'):
            p.append('%s: %s is not a Vol. 4 effect' % (name, k))
        if k in seen:
            p.append('%s: %s is taken by %s too' % (name, k, seen[k]))
        seen[k] = name
        fams = [f for f, _ in ROLES[role]]
        if role in ('cone', 'beam'):
            ids = []
            for d in M.DIRS:
                h = '%s_%s' % (k, d)
                if h not in cat or cat[h]['family'] not in fams:
                    p.append('%s: heading %s missing or not a %s set' % (name, h, fams[0]))
                    continue
                ids.append(cat[h]['id'])
        else:
            if k not in cat:
                p.append('%s: %s is no Vol. 4 effect' % (name, k))
                continue
            e = cat[k]
            if e['family'] not in fams:
                p.append('%s: %s is a %s, the role %s takes %s' % (name, k, e['family'], role, ' / '.join(fams)))
            ids = [e['id']]
        if role == 'missile':
            if not M.element_ok(r['element'], cat[k]['el']):
                p.append('%s: missile %s is %s, the spell is %s' % (name, k, cat[k]['el'], r['element']))
            continue
        for i in ids:
            tag = tagmap.get(i)
            if tag is None:
                p.append('%s: effect %d has no row in spell_fx_elements.csv' % (name, i))
            elif not M.element_ok(r['element'], tag):
                p.append('%s: effect %d is tagged %s, the spell is %s' % (name, i, tag, r['element']))
    return p


def main(argv):
    check = '--check' in argv
    cat = catalog()
    base_rows = list(csv.DictReader(open(M.TABLE, encoding='utf-8')))
    rows = assign(base_rows=base_rows, cat=cat)
    errs = problems(rows, cat, base_rows, M.tags())
    want = {TABLE: table_text(rows), OUT_LUA: lua_text(rows, cat)}
    if check:
        for path, text in want.items():
            cur = open(path, encoding='utf-8').read() if os.path.exists(path) else ''
            if cur != text:
                errs.append('%s is stale: run python3 -I server/tools/map_spellcraft4_fx.py' % os.path.relpath(path, ROOT))
    for e in errs:
        print('map_spellcraft4_fx:', e)
    if errs:
        return 1
    roles = {}
    for r in rows:
        roles[r['role']] = roles.get(r['role'], 0) + 1
    summary = 'map_spellcraft4_fx: %s, %d of %d names take a Vol. 4 effect (%s)' % (
        'ok' if check else 'wrote', len(rows), len(base_rows), ', '.join('%s %d' % kv for kv in sorted(roles.items())))
    if not check:
        for path, text in want.items():
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
    print(summary)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
