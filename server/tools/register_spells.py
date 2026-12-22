#!/usr/bin/env python3
"""Install the chaos spells into a TFS data folder (idempotent).

usage: python3 -I register_spells.py [DATA_DIR] [--dry-run]

DATA_DIR defaults to ../data next to this tool (server/data) and must contain spells/spells.xml.
Steps:
  1. copies   <DATA_DIR>/spells/chaos/**/*.lua  ->  <DATA_DIR>/spells/scripts/chaos/**/*.lua
     (the <instant script="chaos/..."> paths in the XML are relative to data/spells/scripts, and the
      scripts dofile('data/spells/scripts/chaos/_common.lua'), so this target path is mandatory)
  2. inserts  <DATA_DIR>/spells/chaos/spells_chaos.xml  into <DATA_DIR>/spells/spells.xml before </spells>,
     wrapped in marker comments; re-running replaces that block, it never duplicates.
Refuses (exit 1) if a chaos spellid, words or name is already used by a spell outside the marker block.
A base spell whose script is one of the ammunition conjure scripts (chaos_archery_config.lua conjureScripts: Arrow Call
176, Fletch Crystal Arrows 192, Fletch Wraith Bolts 193 ...) does not hold its spellid: the "archery" step
(patch_base_archery.py, right after this one) comments those spells out of spells.xml, so the ids are free for the
Chaos block: Raise Bone Warrior 192, Raise Bone Mage 176, Splinter Volley 193 (Raise Bone Archer until O254; the archer
is back on 40, a spare of the pool, since O350). Ids the retiring tools freed and no spell uses yet
are listed in data/scripts/chaos/spell_id_pool_config.lua (tests/spell_ids_test.lua checks them).
The same for the other conjure spells the "runes" step removes (chaos_rune_supply.lua R.otherConjures: Conjure Rations
42, Hallow Spear 110, Charge Staff 92; no rune carries their ids): Grave Nova uses 42.
O982 (docs/NOVAS_MAGIAS.md): the new spells of every class have ids 256-444 (data/scripts/chaos/new_spells_config.lua,
server/tools/new_spells.py). The engine holds such an id only with src-patch 0079 and the wire carries it only with
config.lua chaosWideSpellIds = true (patch_wide_spell_ids.py, install step widespellids). So while DATA_DIR/../config.lua
does not say true, those spells are left out of the block (named in the output: "N new spells wait for chaosWideSpellIds");
their scripts are copied all the same. An id over 255 outside the O982 blocks is refused.
O1000: the base server has stock spells with ids over 255 (Headsman's Hurl 261, Hallowed Ground 268, Bewitching Hex 391,
Arcane Ripple 394 ...) that patch_spell_ids.py moves below 256 (NEW_IDS, by script). The install runs that tool before this
one; a stock spell whose script is in NEW_IDS counts here with its new id all the same, so an O982 id never collides with
a stock id the renumbering frees, whatever order the tools run in.
"""
import os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import new_spells as NS  # noqa: E402
import patch_wide_spell_ids as WIDE  # noqa: E402
from patch_spell_ids import NEW_IDS as STOCK_NEW_IDS  # noqa: E402

BEGIN = '\t<!-- BEGIN chaos spells (tools/register_spells.py) -->\n'
END = '\t<!-- END chaos spells -->\n'
INSTANT = re.compile(r'<instant\b[^>]*?(?:/>|>.*?</instant>)', re.S)


def attrs(block):
    head = re.match(r'<instant\b([^>]*)', block, re.S).group(1)
    return dict(re.findall(r'(\w+)="([^"]*)"', head))


def ammo_conjure_scripts(data):
    """script file names of the conjure spells patch_base_archery.py switches off (chaos_archery_config.lua), read from
    the installed lib folder, else from this repository"""
    for p in (os.path.join(data, 'lib', 'chaos_archery_config.lua'),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'lib', 'chaos_archery_config.lua')):
        if os.path.isfile(p):
            m = re.search(r'\bconjureScripts\s*=\s*\{(.*?)\}', open(p, encoding='utf-8').read(), re.S)
            if m:
                return set(re.findall(r'"([^"]+)"', m.group(1)))
    return set()


def other_conjure_scripts(data):
    """script paths (relative to data/spells/scripts) of the non-rune conjure spells install_rune_supply.py removes (chaos_rune_supply.lua
    R.otherConjures), read from the installed lib folder, else from this repository"""
    for p in (os.path.join(data, 'lib', 'chaos_rune_supply.lua'),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'lib', 'chaos_rune_supply.lua')):
        if os.path.isfile(p):
            m = re.search(r'\botherConjures\s*=\s*\{(.*?)\n\}', open(p, encoding='utf-8').read(), re.S)
            if m:
                return set(re.findall(r'script\s*=\s*"([^"]+)"', m.group(1)))
    return set()


def stock_id(o):
    """the spellid a spell outside the block holds once patch_spell_ids.py ran (its NEW_IDS id by script, else its own)"""
    script = o.get('script', '').replace('\\', '/')
    return str(STOCK_NEW_IDS[script]) if script in STOCK_NEW_IDS else o['spellid']


def wide_ids_on(data):
    """config.lua next to DATA_DIR says chaosWideSpellIds = true"""
    path = os.path.join(data, '..', 'config.lua')
    if not os.path.isfile(path):
        return False
    return WIDE.parse(open(path, encoding='utf-8', errors='surrogateescape').read()) is True


def split_wide(frag, wide, disabled=()):
    """(fragment, held back names, refused names): with wide False the instants of the O982 blocks are cut out of the
    fragment; an id over 255 outside the blocks is refused either way"""
    held, refused = [], []

    def cut(m):
        a = attrs(m.group(0))
        try:
            sid = int(a.get('spellid', '0'))
        except ValueError:
            return m.group(0)
        if sid > 255 and not NS.is_new(sid):
            refused.append(a.get('name', '?'))
        elif sid in disabled:
            return ''
        elif NS.is_new(sid) and not wide:
            held.append(a.get('name', '?'))
            return '<!-- %s (id %d) waits for chaosWideSpellIds (register_spells.py) -->' % (
                a.get('name', '?').replace('--', '-'), sid)
        return m.group(0)
    parts = re.split(r'(<!--.*?-->)', frag, flags=re.S)
    out = ''.join(p if p.startswith('<!--') else INSTANT.sub(cut, p) for p in parts)
    return out, held, refused


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    here = os.path.dirname(os.path.abspath(__file__))
    data = os.path.abspath(args[0] if args else os.path.join(here, '..', 'data'))
    src = os.path.join(data, 'spells', 'chaos')
    frag_path = os.path.join(src, 'spells_chaos.xml')
    xml_path = os.path.join(data, 'spells', 'spells.xml')
    dst = os.path.join(data, 'spells', 'scripts', 'chaos')
    for p in (frag_path, xml_path):
        if not os.path.isfile(p):
            sys.exit(f'missing file: {p}')

    frag = open(frag_path, encoding='utf-8').read()
    disabled = NS.disabled_lines()
    if disabled:
        print('Disabled spell lines: ' + ', '.join(sorted(disabled)))
    frag, held, refused = split_wide(frag, wide_ids_on(data), NS.disabled_ids(disabled))
    if refused:
        sys.exit('refusing to register: a spellid over 255 outside the O982 blocks 256-444: ' + ', '.join(refused))
    blocks = INSTANT.findall(re.sub(r'<!--.*?-->', '', frag, flags=re.S))
    if not blocks:
        sys.exit('no <instant> found in fragment')

    text = open(xml_path, encoding='utf-8', errors='ignore').read()
    if BEGIN in text and END in text:
        a = text.index(BEGIN)
        b = text.index(END) + len(END)
        text = text[:a] + text[b:]
    others = [attrs(b) for b in INSTANT.findall(re.sub(r'<!--.*?-->', '', text, flags=re.S))]
    ammo = ammo_conjure_scripts(data)
    conj = other_conjure_scripts(data)
    used_id = {stock_id(o) for o in others
               if 'spellid' in o and os.path.basename(o.get('script', '')) not in ammo
               and o.get('script', '').replace('\\', '/') not in conj}
    used_words = {o['words'].lower() for o in others if 'words' in o}
    used_name = {o['name'].lower() for o in others if 'name' in o}

    errors, seen = [], set()
    for b in blocks:
        a = attrs(b)
        for key, pool in (('spellid', used_id), ('words', used_words), ('name', used_name)):
            v = a[key].lower() if key != 'spellid' else a[key]
            if v in pool or (key, v) in seen:
                errors.append(f'{a["name"]}: {key}="{a[key]}" already used')
            seen.add((key, v))
        script = os.path.join(src, a['script'].replace('chaos/', '', 1))
        if not os.path.isfile(script):
            errors.append(f'{a["name"]}: script source missing: {script}')
    if errors:
        sys.exit('refusing to register:\n  ' + '\n  '.join(errors))

    if '</spells>' not in text:
        sys.exit('no </spells> in spells.xml')
    new = text.replace('</spells>', BEGIN + frag.rstrip('\n') + '\n' + END + '</spells>', 1)

    n_files = 0
    for root, _, files in os.walk(src):
        for f in files:
            if f.endswith('.lua'):
                rel = os.path.relpath(os.path.join(root, f), src)
                n_files += 1
                if not dry:
                    os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
                    shutil.copyfile(os.path.join(root, f), os.path.join(dst, rel))
    if not dry:
        open(xml_path, 'w', encoding='utf-8').write(new)
    print(f'{"[dry-run] " if dry else ""}{len(blocks)} spells registered in {xml_path}; '
          f'{n_files} scripts copied to {dst}' +
          (f'; {len(held)} new spells wait for chaosWideSpellIds (O982)' if held else ''))


if __name__ == '__main__':
    main()
