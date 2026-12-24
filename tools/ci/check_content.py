#!/usr/bin/env python3
"""Server content consistency (no game data needed):
 - XML files parse (fragments such as spells_chaos.xml are checked wrapped in a root element)
 - spells: unique spellid, words and name; every script file exists under data/spells/chaos
 - removed spells (spell_names.csv "removed", the conjure spells of data/lib/chaos_rune_supply.lua: the runes and
   R.otherConjures): one csv row per removed script; no class kit names one (spells_chaos.xml, add_vocations.py LINE_STOCK_SPELLS, the tutorial's class
   spells in newplayer_config.lua)
 - monster spells: a Chaos monster's stock spell that the retire tools retire is kept for monsters (monster_spells.py)
 - throwing weapons (server/data/lib/chaos_throwables.lua): no Chaos monster loot (XML or Lua), new-player kit or
   hunt supply price names a stackable throwing weapon, and the shuriken constants list no star
 - items: unique ids in chaos_items.xml
 - monsters (monsters/chaos and its subfolders, e.g. world_bosses/): unique names; a lookType above MAX_OUTFIT must be
   listed in needs_sprites.txt; no loot id lists ("a;b"), monster spells, flags and element keys must be known to the
   base (server/tools/fix_monster_xml.py holds the lists and fixes most problems); experience > 0 needs a loot item
   unless the name is in LOOTLESS_OK
 - Lua monsters (monster/lua/chaos): every loot entry has a numeric `id =` (the base ignores `name =`), experience > 0
   needs a loot table unless the name is in LOOTLESS_OK
Monster rules (check_monster_rules; codes in brackets, allowlist ALLOW with a reason per entry; an entry that no
longer matches fails too):
 - names: no Chaos monster takes the name of a base type (data/monster/base_monster_hashes.txt, after the renames of
   base_monster_names.csv) [name.base-type]; XML and Lua names unique [name.duplicate]; "a"/"an" fits [name.article]
 - <monster> attributes and tags the base reads; health now/max present, now <= max, max > 0; race and skull known
 - look: a type (or typeex); lookType inside the client pair and not one of its blank outfits (PAIR_*); loot needs a
   corpse [corpse.none]; loot and corpse ids above BASE_MAX_ITEM in our item tables [item.unknown]
 - targetchange and voices: interval and chance present, chance <= 100; voices not empty
 - flags: staticattack <= 100, targetdistance >= 1, runonhealth below the health at the top level, no pushable with
   canpushcreatures, no summonable or convinceable [flag.tameable] (a Chaos monster is never a player summon)
 - elements and immunities: known keys, one attribute per node, one value per damage type (earth/poison), no element
   on an immune type, element percent <= 100
 - spells: name or script, chance present (non-melee) and <= 100, interval >= 1, range <= 20, |min| <= |max|, damage
   negative and healing positive, a speed spell with a change >= -1000, melee skill with attack, no value on a melee
   bleed (the base never reads it), one geometry key, known effect keys and names (fix_monster_xml.MAGIC_EFFECTS),
   a single hit of at most MAX_HIT [spell.big-hit]
 - summons: maxSummons (exact case) 1-100 with entries, chance <= 100, every name a monster type; outfit monster=
 - scripts: every <event name> a CreatureEvent of server/data/scripts (or BASE_EVENTS), script= files present
 - loot: chance 1-100000, countmax >= 1; speed 0-MAX_SPEED at the top level
 - Lua monsters: name, lookType, corpse and loot ids by the same rules
 - the rows of server/tools/tune_monsters.py are applied (names, experience, levels, loot of the lint follow-up)
 - hunt monsters (bounty_pool.lua): a look with an idle animation, or a row of data/monster/no_idle_allow.csv [look.idle] (O533)
Options (not used by CI): --base DATA_DIR also checks every loot and corpse id against that items.xml and that a
corpse is a container; --pair Tibia.dat recounts the outfits and blank outfits of a pair and compares PAIR_*.
Usage: python3 tools/ci/check_content.py [--base DATA_DIR] [--pair Tibia.dat]"""
import glob, os, re, subprocess, sys
import xml.dom.minidom as minidom

# the outfit count of the newest client pair: the pairs up to things_custom10b end at 2081; the monster looks
# (client/tools/sprites/monster_looks/picks.csv, imported at fixed ids with import_outfits.py --first-outfit) end the
# list since things_custom11 (things_custom12 only adds effects). Read from picks.csv so new looks need no edit here.
BASE_OUTFIT = 2081
def _max_outfit():
    import csv
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'client', 'tools', 'sprites',
                     'monster_looks', 'picks.csv')
    looks = [int(r['look']) for r in csv.DictReader(open(p, newline=''))] if os.path.exists(p) else []
    return max([BASE_OUTFIT] + looks)
MAX_OUTFIT = _max_outfit()  # 2311 with things_custom30 (the strip looks 2312-2384 are no monster looks; see server/data/monster/CUSTOM_MONSTERS.md)
bad = 0

def fail(msg):
    global bad
    print(msg); bad += 1

def parse(path):
    raw = open(path, encoding='utf-8').read()
    try:
        return minidom.parseString(raw.encode('utf-8'))
    except Exception:
        stripped = re.sub(r'^\s*<\?xml[^>]*\?>', '', raw)
        try:
            return minidom.parseString(('<root>' + stripped + '</root>').encode('utf-8'))
        except Exception as e:
            fail(f'{path}: not well-formed ({e})')
            return None

for f in subprocess.check_output(['git', 'ls-files', '-z', '*.xml'], text=True).split('\0'):
    if not f:
        continue
    parse(f)

# spells
sp = 'server/data/spells/chaos/spells_chaos.xml'
if os.path.exists(sp):
    doc = parse(sp)
    seen = {'spellid': {}, 'words': {}, 'name': {}}
    for el in (doc.getElementsByTagName('instant') if doc else []):
        for k in seen:
            v = el.getAttribute(k)
            if v in seen[k]:
                fail(f'{sp}: duplicate {k} {v!r}')
            seen[k][v] = 1
        script = el.getAttribute('script')
        if not os.path.exists(os.path.join('server/data/spells', script)):
            fail(f'{sp}: script {script} not found')

# rune supply (server/README.md "Rune supply"): the rune conjure spells are gone; no class kit may name one
def check_removed_spells():
    import csv
    names_csv, words_csv = 'server/data/spells/spell_names.csv', 'server/data/spells/spell_words.csv'
    cfg_path = 'server/data/lib/chaos_rune_supply.lua'
    if not (os.path.exists(names_csv) and os.path.exists(cfg_path)):
        return
    parts = {r['old']: r['new'] for r in csv.DictReader(open(words_csv, encoding='utf-8'))}
    rows = [r for r in csv.DictReader(open(names_csv, encoding='utf-8')) if r.get('removed')]
    cfg_text = open(cfg_path, encoding='utf-8').read()
    # script paths under data/spells/scripts: the runes' conjuring/<name>, and R.otherConjures as written
    paths = {'conjuring/' + s for s in re.findall(r'script = "([\w.]+\.lua)"', cfg_text)}
    paths |= set(re.findall(r'\{script = "([\w./]+\.lua)", name = ', cfg_text))
    if len(rows) != len(paths):
        fail(f'{names_csv}: {len(rows)} rows marked removed, {cfg_path} lists {len(paths)} removed conjure scripts')
    words, names = set(), set()
    for r in rows:
        words.add(r['words'])
        words.add(' '.join(parts.get(t, t) for t in r['words'].split()))
        names |= {r['old_name'].lower(), r['new_name'].lower()}
    # the Chaos spells (spells_chaos.xml): no conjure script, no words of a removed spell
    for m in re.finditer(r'<instant\b([^>]*)>', open(sp, encoding='utf-8').read() if os.path.exists(sp) else ''):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        if a.get('script', '') in paths or a.get('script', '').startswith('conjuring/'):
            fail(f'{sp}: {a.get("name")} uses the removed conjure script {a.get("script")}')
        if a.get('words') in words:
            fail(f'{sp}: {a.get("name")} has the words of a removed conjure spell ({a.get("words")})')
    # the stock spells each class line gets (add_vocations.py LINE_STOCK_SPELLS)
    import add_vocations
    for script, stock_words, _lines in add_vocations.LINE_STOCK_SPELLS:
        if script in paths or script.startswith('conjuring/') or stock_words in words:
            fail(f'server/tools/add_vocations.py: LINE_STOCK_SPELLS names the removed conjure spell {script}')
    # the new-player kits and the tutorial's class spells (newplayer_config.lua)
    npc_cfg = 'server/data/scripts/chaos/newplayer_config.lua'
    if os.path.exists(npc_cfg):
        t = open(npc_cfg, encoding='utf-8').read()
        for n, w in re.findall(r'\{name = "([^"]+)", words = "([^"]+)"', t):
            if w in words or n.lower() in names:
                fail(f'{npc_cfg}: the class spell {n!r} ({w}) is a removed conjure spell')

# stackable throwing weapons are out of the game (server/README.md "Throwing weapons")
def check_throwables():
    lib = 'server/data/lib/chaos_throwables.lua'
    if not os.path.exists(lib):
        return
    text = re.sub(r'--[^\n]*', '', open(lib, encoding='utf-8').read())
    m = re.search(r'T\.items\s*=\s*\{(.*?)\n\}', text, re.S)
    ids = {int(i) for i in re.findall(r'\[(\d+)\]\s*=\s*"', m.group(1))} if m else set()
    if not ids:
        fail(f'{lib}: no throwables listed')
        return
    for f in glob.glob('server/data/monster/monsters/chaos/**/*.xml', recursive=True):
        for i in re.findall(r'<item\b[^>]*?\bid="(\d+)"', open(f, encoding='utf-8').read()):
            if int(i) in ids:
                fail(f'{f}: loot names the throwing weapon {i} (data/lib/chaos_throwables.lua)')
    for f in glob.glob('server/data/monster/lua/chaos/**/*.lua', recursive=True):
        for i in re.findall(r'\bid\s*=\s*(\d+)', open(f, encoding='utf-8').read()):
            if int(i) in ids:
                fail(f'{f}: loot names the throwing weapon {i}')
    kit = 'server/data/scripts/chaos/newplayer_config.lua'
    if os.path.exists(kit):
        for i in re.findall(r'\{(?:slot = "\w+", )?id = (\d+)', re.sub(r'--[^\n]*', '', open(kit, encoding='utf-8').read())):
            if int(i) in ids:
                fail(f'{kit}: a kit gives the throwing weapon {i}')
    hs = 'server/data/scripts/chaos/hunt_supplies.lua'
    if os.path.exists(hs):
        for i in re.findall(r'\[(\d+)\]\s*=', open(hs, encoding='utf-8').read()):
            if int(i) in ids:
                fail(f'{hs}: a supply price for the throwing weapon {i}')
    if os.path.exists('server/data/scripts/chaos/chaos_constants.lua'):
        c = open('server/data/scripts/chaos/chaos_constants.lua', encoding='utf-8').read()
        if re.search(r'shuriken\s*=\s*\{[^}]*items\s*=', c):
            fail('server/data/scripts/chaos/chaos_constants.lua: shuriken lists items again (no star is needed)')
check_throwables()

# items
ip = 'server/data/items/chaos_items.xml'
if os.path.exists(ip):
    doc = parse(ip)
    ids = {}
    for el in (doc.getElementsByTagName('item') if doc else []):
        i = el.getAttribute('id')
        if i in ids:
            fail(f'{ip}: duplicate item id {i}')
        ids[i] = 1

# monsters
needs = set()
np_ = 'server/data/monster/needs_sprites.txt'
if os.path.exists(np_):
    needs = {l.split('\t')[0].lower() for l in open(np_, encoding='utf-8') if l.strip()}
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'server', 'tools'))
sys.dont_write_bytecode = True
import fix_monster_xml as fmx
import tune_monsters as tune
KNOWN_SPELLS, KNOWN_FLAGS, KNOWN_ELEMENTS = fmx.known_spells(), fmx.known_flags(), set(fmx.ELEMENTS)
check_removed_spells()

# monster spells (server/README.md "Monster spells"): a Chaos monster that attacks with a stock spell the retire tools
# take out (patch_spell_cap.py CAP, retire_cure_spells.py) must get the monster-only form from them, not the comment,
# or the engine reports "Unknown spell name" and the monster loses the attack
def check_monster_spells_kept():
    import monster_spells as ms, patch_spell_cap as cap, retire_cure_spells as cure
    refs = ms.references(os.devnull, extra_dirs=[d for d in ms.REPO_MONSTERS if os.path.isdir(d)])
    needed = ms.needed_names(os.devnull)
    retired = {name.lower(): script for script, (_, name, keep) in cap.CAP.items() if not keep}
    retired.update({name.lower(): script for script, (_, name) in list(cure.CURES.items()) + list(cure.OTHERS.items())})
    for name, files in sorted(refs.items()):
        script = retired.get(name)
        if not script:
            continue
        tag = '\t<instant name="%s" words="x" script="%s">\n\t\t<vocation name="Mystic" />\n\t</instant>\n' % (name, script)
        out = cure.patch(cap.patch('<spells>\n' + tag + '</spells>\n', needed)[0], needed)[0]
        if 'words="###chaos ' not in out or '<vocation' in out:
            fail(f'{files[0]}: monster spell {name!r} is retired and not kept for monsters (server/tools/monster_spells.py)')
check_monster_spells_kept()

def check_monster_body(f, t):
    """what the base server cannot load: loot id lists, unknown spells/flags/element keys, stray text in
    <attacks>/<defenses>. server/tools/fix_monster_xml.py fixes most of these."""
    doc = parse(f)
    if not doc:
        return
    for it in doc.getElementsByTagName('item'):
        if it.parentNode.nodeName in ('loot', 'inside', 'item') and not it.getAttribute('id').isdigit() \
                and not it.getAttribute('name'):
            fail(f'{f}: loot item id {it.getAttribute("id")!r} is not one number (split the list)')
    for block in doc.getElementsByTagName('attacks') + doc.getElementsByTagName('defenses'):
        for c in block.childNodes:
            if c.nodeType == c.TEXT_NODE and c.data.strip():
                fail(f'{f}: stray text {c.data.strip()!r} in <{block.nodeName}>')
            if c.nodeType == c.ELEMENT_NODE and not c.getAttribute('script') \
                    and c.getAttribute('name').lower() not in KNOWN_SPELLS:
                fail(f'{f}: unknown monster spell {c.getAttribute("name")!r}')
    for fl in doc.getElementsByTagName('flag'):
        for k in fl.attributes.keys():
            if k.lower() not in KNOWN_FLAGS:
                fail(f'{f}: unknown monster flag {k!r}')
    for el in doc.getElementsByTagName('element'):
        for k in el.attributes.keys():
            if k not in KNOWN_ELEMENTS:
                fail(f'{f}: unknown element key {k!r}')
    if fmx.fix_text(t, KNOWN_FLAGS) != t:
        fail(f'{f}: run server/tools/fix_monster_xml.py on it')
    # a level-scaled monster (engine x(1 + 0.0015 L) damage on top) with one attack far above its others: an import
    # slip (Elite Twisted Shaper's arc bolt hit 28000 next to a 1060 melee and one-shot level 1000 characters, beta
    # 2026-10-21). Its peers of levels 850-1150 top out about 1000-1400.
    if doc.getElementsByTagName('level'):
        tops = sorted(abs(int(a.getAttribute('max'))) for a in doc.getElementsByTagName('attack')
                      if a.parentNode.nodeName == 'attacks' and re.fullmatch(r'-?\d+', a.getAttribute('max') or ''))
        if len(tops) > 1 and tops[-1] > 3 * max(tops[-2], 1) and tops[-1] > 2000:
            fail(f'{f}: one attack hits {tops[-1]}, over 3x its next ({tops[-2]}): a level-scaled monster one-shots')
    rel = os.path.relpath(f, 'server/data/monster/monsters/chaos').replace(os.sep, '/')
    if rel in tune.TUNING and tune.apply(t, tune.TUNING[rel]) != t:
        fail(f'{f}: run server/tools/tune_monsters.py on it')

# no fire immunity (owner decision C7, server/tools/monster_fire_resist.py): Pyre Oath burns its owner every second
for f, fix in tune.fire_resist_files():
    if fix(open(f, encoding='utf-8', errors='ignore').read())[1]:
        fail(f'{f}: fire immunity; run server/tools/tune_monsters.py (a fire resistance of {tune.fire.FIRE_RESIST_PERCENT}% instead)')

# resistance caps (O462, server/tools/patch_monster_resists.py): a normal monster's element percent is at most 40, a boss's 75,
# no immunity to a damage type, the flat 30 on seven types thinned to three. tune_monsters.py applies it to these files.
for f, _ in tune.fire_resist_files():
    fix = tune.resists.xml if f.endswith('.xml') else tune.resists.lua
    if fix(open(f, encoding='utf-8', errors='ignore').read())[0] != open(f, encoding='utf-8', errors='ignore').read():
        fail(f'{f}: resistance above the cap (normal {tune.resists.CAP_NORMAL}, boss {tune.resists.CAP_BOSS}), an immunity or a flat 30 '
             f'on seven types; run server/tools/tune_monsters.py')

# flat armour and defence (O505, server/tools/patch_monster_flat_defence.py): the XML armor and defense of a monster (Lua monster.defenses)
# are at most the cap of its level, a bite of at most 10% (a boss 20%) of the median auto attack roll. tune_monsters.py applies it.
_flat_pool, _flat_cfg = tune.flat.Pool(tune.flat.POOL), tune.flat.read_config()
for f, _ in tune.fire_resist_files():
    _text = open(f, encoding='utf-8', errors='ignore').read()
    _fix = tune.flat.xml if f.endswith('.xml') else tune.flat.lua
    if _fix(_text, _flat_pool, _flat_cfg)[0] != _text:
        fail(f'{f}: armor or defense above the cap of its level (server/tools/patch_monster_flat_defence.py, README "Flat armour, weapon '
             f'spells and the Monk\'s fist (O505)"); run server/tools/tune_monsters.py')

# experience > 0 but no loot on purpose: adds and bosses whose system pays the rewards (uber.lua, guildboss.lua,
# raid.lua). Experience 0 (summons, pets, goblins, wardens) needs no entry. Every other monster needs a loot item.
LOOTLESS_OK = {'bloodmoon thrall', 'cinderspawn', 'hollow wraith', 'storm shard',      # uber.lua adds
               'banner wraith', 'gorvath the banner-eater',                            # guildboss.lua
               'cinder acolyte', 'hex effigy'}                                         # raid.lua adds

names = {}
for f in sorted(glob.glob('server/data/monster/monsters/chaos/**/*.xml', recursive=True)):
    t = open(f, encoding='utf-8', errors='ignore').read()
    m = re.search(r'<monster\s+name="([^"]+)"', t)
    if not m:
        fail(f'{f}: no <monster name>'); continue
    n = m.group(1).lower()
    if n in names:
        fail(f'{f}: duplicate monster name {m.group(1)!r} (also {names[n]})')
    names[n] = f
    look = re.search(r'<look\s+type="(\d+)"', t)
    if look and int(look.group(1)) > MAX_OUTFIT and n not in needs:
        fail(f'{f}: lookType {look.group(1)} above {MAX_OUTFIT} and not listed in needs_sprites.txt')
    check_monster_body(f, t)
    xp = re.search(r'<monster\s[^>]*\bexperience\s*=\s*"(\d+)"', t)
    loot = re.search(r'<loot>(.*?)</loot>', re.sub(r'<!--.*?-->', '', t, flags=re.S), re.S)
    if xp and int(xp.group(1)) > 0 and n not in LOOTLESS_OK and not (loot and '<item' in loot.group(1)):
        fail(f'{f}: experience {xp.group(1)} but no loot item (add a loot table or list it in LOOTLESS_OK)')
# Lua monsters (Game.createMonsterType): the base's registerMonsterType.loot only calls Loot():setId(loot.id), so an entry
# by name (or with no id) loads as nothing. Every entry, children too, needs an `id` that is one item id (1..65535).
def _lua_code(t):
    """the text with comments and string contents blanked (same length), so braces count right"""
    out, i, n = [], 0, len(t)
    while i < n:
        if t.startswith('--', i):
            m = re.match(r'--\[(=*)\[', t[i:i + 64])
            if m:
                e = t.find(']' + m.group(1) + ']', i + m.end())
                j = n if e < 0 else e + len(m.group(1)) + 2
            else:
                e = t.find('\n', i)
                j = n if e < 0 else e
            out.append(' ' * (j - i)); i = j
        elif t[i] in '"\'':
            q, j = t[i], i + 1
            while j < n and t[j] != q and t[j] != '\n':
                j += 2 if t[j] == '\\' else 1
            out.append(q + ' ' * (min(j, n) - i - 1) + (q if j < n else '')); i = j + 1
        else:
            out.append(t[i]); i += 1
    return ''.join(out)[:n]

def _closing(code, at):
    depth = 0
    for k in range(at, len(code)):
        depth += {'{': 1, '}': -1}.get(code[k], 0)
        if depth == 0:
            return k
    return -1

def check_lua_loot(f, t):
    code = _lua_code(t)
    m = re.search(r'\bmonster\.loot\s*=\s*\{', code)
    xp = re.search(r'\bmonster\.experience\s*=\s*(\d+)', code)
    name = re.search(r'createMonsterType\(\s*"([^"]+)"', t)
    if not m:
        if xp and int(xp.group(1)) > 0 and not (name and name.group(1).lower() in LOOTLESS_OK):
            fail(f'{f}: experience {xp.group(1)} but no monster.loot (add a loot table or list it in LOOTLESS_OK)')
        return
    end = _closing(code, m.end() - 1)
    if end < 0:
        fail(f'{f}: monster.loot is not closed'); return
    entries, k = 0, m.end()
    stack = [(m.end(), end)]
    while stack:
        lo, hi = stack.pop()
        k = lo
        while k < hi:
            if code[k] == '{':
                close = _closing(code, k)
                body = code[k + 1:close]
                # the entry's own fields: the body without its nested tables (child = {...})
                own = body
                for _ in range(10):
                    own2 = re.sub(r'\{[^{}]*\}', '', own)
                    if own2 == own:
                        break
                    own = own2
                entries += 1
                line = t.count('\n', 0, k) + 1
                iid = re.search(r'\bid\s*=\s*(\d+)\s*(?:,|$)', own.strip() + ',')
                if re.search(r'\bname\s*=', own):
                    fail(f'{f}:{line}: loot entry by name; the base loads only `id =` (look the id up in items.xml)')
                elif not iid or not 0 < int(iid.group(1)) < 65536:
                    fail(f'{f}:{line}: loot entry without a valid item id')
                child = re.search(r'\bchild\s*=\s*\{', code[k + 1:close])
                if child:
                    cs = k + 1 + child.end() - 1
                    stack.append((cs + 1, _closing(code, cs)))
                k = close + 1
            else:
                k += 1
    if entries == 0 and xp and int(xp.group(1)) > 0 and not (name and name.group(1).lower() in LOOTLESS_OK):
        fail(f'{f}: experience {xp.group(1)} but an empty monster.loot')

for f in sorted(glob.glob('server/data/monster/lua/chaos/**/*.lua', recursive=True)):
    check_lua_loot(f, open(f, encoding='utf-8', errors='ignore').read())

# ------------------------------------------------------------------------------------------------ monster rules
import hashlib, csv
import xml.etree.ElementTree as ET

def _opt(flag):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv[:-1] else None

# the client pair the monsters are drawn with: pair 102 (pair 100 plus slash effects, O878, and restored items, O879; no outfit), pair 100 (pair 99 plus items only, O866), pair 99 (the Realm War bosses 3759-3761 of O864 after the 3,758 of pair 96; pairs 97 and 98 added items only), pair 87 (pair 86 with the Dusk Moth 3523 fitted to its cell, V9), pair 86 (the O768 outfits 3744-3746 after the 3,743 of pairs 84 and 85), pair 74 (client/MANIFEST.md "Pair 74": Malgrath 3530 and the 24 PixelLab monsters 3531-3554, O637 / O640), pair 71 (client/MANIFEST.md "Pair 71": the 77 creature outfits 3434-3510 made from the purchased packs, O540; the
# monster files keep their old looks, install step `monsterwstlooks` moves 79 monsters), pair 70 (client/MANIFEST.md "Pair 70": the 28 polished creature outfits 3406-3433 of the donor client, O538; the
# monster files keep their old looks, install step `monsterdonorlooks` moves 28 monsters), pair 69 (client/MANIFEST.md "Pair 69": the 35 hue shifted monster outfits 3371-3405 after the
# 3370 of pair 68; the monster files keep their old looks, install step `monsterrecolour` moves them), pair 57 had 3370 outfits (pair 57 adds 3364-3370, pair 54 adds the
# AutoSprite looks 3361-3363; pairs 38-53 added outfits up to 3360 and pair 51 blanked unused things, the extra blank
# ranges from 1146 on); pair 37 had 2681 (it adds the moon outfits and costumes 2668-2681, no blank padding; pairs 34-36 added none); pair 33 had 2667 (it adds
# the wings 2385-2476, head accessories 2477-2568, capes 2569-2657 and the harvest kit looks 2658-2667, no blank
# padding; pairs 31 and 32 added none); things_custom30 had 2384 (pair 30 adds the
# 75 sheet looks 2237-2311 and the 73 strip looks 2312-2384, art_import/pack30_looks.csv and pack30_strips.csv, no
# blank padding; pair 29 added the Archmage 2235 / 2236); the blank ones have no sprite at all (stock gaps, 1562-1999 and 2082-2099 reserved, 2143-2160
# and 2194-2199 padding). --pair recounts both.
PAIR_NAME, PAIR_OUTFITS = 'pair 123', 3795
PAIR_BLANK = ('135 161-191 411 415 424 439-440 468-469 474-485 501 518-520 524-525 536 543 549 581-582 597 616 623 '
              '625 638-643 645-646 652-663 678 700-711 713 715 718-719 722-723 737 741-744 748 751-758 764-841 861 '
              '864-867 871-872 880 891-898 1146-1147 1193 1281 1285 1290 1292-1293 1295 1297 1369 1440 1442-1443 '
              '1447-1448 1451-1454 1460-1463 1535 1543 1546-1547 1562-1999 2058 2082-2099 2101-2102 2105-2106 '
              '2109-2110 2112-2113 2143-2160 2194-2199 2208-2212')
def _ranges(text):
    out = set()
    for part in text.split():
        a, _, b = part.partition('-')
        out.update(range(int(a), int(b or a) + 1))
    return out
BLANK_OUTFITS = _ranges(PAIR_BLANK)
BASE_MAX_ITEM = 29926         # highest server id of the base items.xml; above it every id is ours
MAX_HIT = 100000              # one spell hit; no player has this much health
MAX_SPEED = 2000              # at the top of the level range (speed x(1 + 0.0085 L))
LEVEL_HEALTH, LEVEL_SPEED = 0.0074, 0.0085   # engine level scaling, see areagen_core.lua and server/README.md
BASE_EVENTS = set()           # creature events of the base scripts a Chaos monster may name (none today)
RACES = {'venom', 'blood', 'undead', 'fire', 'energy'}
SKULLS = {'none', 'yellow', 'green', 'white', 'red', 'black', 'orange'}
ROOT_ATTRS = {'name', 'namedescription', 'race', 'experience', 'speed', 'manacost', 'skull', 'script'}
ROOT_TAGS = {'health', 'look', 'targetchange', 'flags', 'attacks', 'defenses', 'elements', 'immunities', 'summons',
             'voices', 'loot', 'script', 'level'}
IMMUNITIES = {'physical', 'energy', 'fire', 'poison', 'earth', 'drown', 'ice', 'holy', 'death', 'lifedrain',
              'manadrain', 'paralyze', 'outfit', 'drunk', 'invisible', 'invisibility', 'bleed', 'water', 'arcane'}
ELEMENT_TYPE = {e: e[:-7].lower() for e in fmx.ELEMENTS}
ELEMENT_TYPE['poisonPercent'] = 'earth'
IMMUNITY_TYPE = {'poison': 'earth'}
DAMAGE_SPELLS = fmx.DAMAGE_SPELLS

# (code, lower-case monster name) -> why it stays
ALLOW = {
    ('flag.runonhealth', 'treasure goblin'): 'flees from the first hit on purpose (runThreshold, treasure_goblin_config.lua)',
    ('flag.runonhealth', 'gem goblin'): 'goblin variant of treasure_goblin.lua, same flee trick',
    ('flag.runonhealth', 'shard goblin'): 'goblin variant of treasure_goblin.lua, same flee trick',
    ('name.base-type', 'blue butterfly'): 'Lua import meant to replace the base type of that name (createMonsterType refills it)',
    ('name.base-type', 'red butterfly'): 'Lua import meant to replace the base type of that name',
    ('name.base-type', 'yellow butterfly'): 'Lua import meant to replace the base type of that name',
    ('name.base-type', 'scar tribe warrior'): 'Lua import meant to replace the base type of that name',
    ('name.base-type', 'overcharged energy elemental'): 'Lua import meant to replace the base type of that name',
}
allow_used = set()

def rule(code, name, f, msg):
    key = (code, name.lower())
    if key in ALLOW:
        allow_used.add(key); return
    fail(f'{f}: [{code}] {msg}')

def _int(v, default=0):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return default

def _sha(name):
    return hashlib.sha256(name.strip().lower().encode('utf-8')).hexdigest()

def base_type_hashes():
    """hashes of the base monster types once install_all.py renamed them (base_monster_names.csv, kind monster)"""
    p = 'server/data/monster/base_monster_hashes.txt'
    hashes = {l.strip() for l in open(p, encoding='utf-8') if l.strip()} if os.path.exists(p) else set()
    renames = {}
    p = 'server/data/monster/base_monster_names.csv'
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding='utf-8', newline='')):
            if (r.get('kind') or 'monster') == 'monster':
                renames[r['sha256'].strip().lower()] = r['name'].strip()
    return {(_sha(renames[h]) if h in renames else h) for h in hashes}
BASE_TYPES = base_type_hashes()

def our_item_ids():
    ids = set()
    for p in glob.glob('server/data/items/*.csv'):
        for r in csv.DictReader(open(p, encoding='utf-8', newline='')):
            for k in ('server_id', 'id'):
                if (r.get(k) or '').isdigit():
                    ids.add(int(r[k]))
    if os.path.exists(ip):
        ids |= {int(x) for x in re.findall(r'<item\s[^>]*?\bid="(\d+)"', open(ip, encoding='utf-8').read())}
    return ids
OUR_ITEMS = our_item_ids()

BASE_ITEMS = None   # --base: {id: (name, is container)}
if _opt('--base'):
    BASE_ITEMS = {}
    for el in ET.parse(os.path.join(_opt('--base'), 'items', 'items.xml')).getroot().iter('item'):
        cont = any((a.get('key') or '').lower() == 'containersize' for a in el.iter('attribute'))
        first = _int(el.get('id') or el.get('fromid')); last = _int(el.get('id') or el.get('toid'))
        for i in range(first, last + 1):
            BASE_ITEMS[i] = (el.get('name', ''), cont)

if _opt('--pair'):
    sys.path.insert(0, os.path.join('client', 'tools', 'sprites'))
    from datspr import Dat
    d = Dat(_opt('--pair'))
    blank = {o.id for o in d.outfits if not any(o.sprites)}
    if d.counts[1] != PAIR_OUTFITS or blank != BLANK_OUTFITS:
        fail(f'{_opt("--pair")}: {d.counts[1]} outfits, {len(blank)} blank; PAIR_OUTFITS / PAIR_BLANK say '
             f'{PAIR_OUTFITS} / {len(BLANK_OUTFITS)} (update them with this pair\'s numbers)')

EVENTS = set(BASE_EVENTS)
for p in glob.glob('server/data/scripts/**/*.lua', recursive=True):
    EVENTS |= set(re.findall(r'CreatureEvent\(\s*"([^"]+)"', open(p, encoding='utf-8', errors='ignore').read()))

def check_item_id(f, name, iid, what):
    if iid <= 0:
        return
    if iid > BASE_MAX_ITEM and iid not in OUR_ITEMS:
        rule('item.unknown', name, f, f'{what} {iid} is above the base ids and in none of server/data/items')
    elif BASE_ITEMS is not None and iid not in BASE_ITEMS and iid not in OUR_ITEMS:
        rule('item.unknown', name, f, f'{what} {iid} is not in {_opt("--base")}/items/items.xml')

def check_look(f, name, look):
    if look > PAIR_OUTFITS:
        rule('look.pair', name, f, f'lookType {look} is above the {PAIR_OUTFITS} outfits of {PAIR_NAME}')
    elif look in BLANK_OUTFITS:
        rule('look.pair', name, f, f'lookType {look} is a blank outfit of {PAIR_NAME} (nothing is drawn)')

def check_loot_items(f, name, parent):
    for it in parent.findall('item'):
        iid = _int(it.get('id'), None) if it.get('id', '').isdigit() else None
        ch = it.get('chance', it.get('chance1'))
        if ch is not None and not 0 < _int(ch) <= 100000:
            rule('loot.chance', name, f, f'loot item {it.get("id")} chance {ch} (1-100000)')
        if it.get('countmax') is not None and _int(it.get('countmax')) < 1:
            rule('loot.countmax', name, f, f'loot item {it.get("id")} countmax {it.get("countmax")} (the base reads 1)')
        if iid is not None:
            check_item_id(f, name, iid, 'loot item')
            if BASE_ITEMS is not None and (it.findall('item') or it.find('inside') is not None) \
                    and iid in BASE_ITEMS and not BASE_ITEMS[iid][1]:
                rule('loot.not-container', name, f, f'loot item {iid} has child items but is no container')
        for child in [it] + ([it.find('inside')] if it.find('inside') is not None else []):
            if child is not it or it.findall('item'):
                check_loot_items(f, name, child)

def check_spell(f, name, s, block, imm):
    sn = (s.get('name') or '').strip().lower()
    tag = f'<{s.tag} name="{s.get("name") or s.get("script")}">'
    if not sn and not s.get('script'):
        rule('spell.name', name, f, f'{block}: a spell with neither name nor script (dropped)'); return
    if s.get('script') and not os.path.exists(os.path.join('server/data/monster/scripts', s.get('script'))):
        rule('spell.script', name, f, f'{tag}: script {s.get("script")} is not in server/data/monster/scripts')
    if sn != 'melee' and s.get('chance') is None and not s.get('script'):
        rule('spell.chance', name, f, f'{tag}: no chance (the base warns and uses 100)')
    if _int(s.get('chance')) > 100:
        rule('spell.chance', name, f, f'{tag}: chance {s.get("chance")} above 100')
    iv = s.get('interval', s.get('speed'))
    if iv is not None and _int(iv) < 1:
        rule('spell.interval', name, f, f'{tag}: interval {iv} below 1')
    if _int(s.get('range')) > 20:
        rule('spell.range', name, f, f'{tag}: range {s.get("range")} above 20 (clamped)')
    mn, mx = _int(s.get('min')), _int(s.get('max'))
    if abs(mn) > abs(mx):
        rule('spell.min-max', name, f, f'{tag}: |min| {mn} above |max| {mx} (the base swaps them)')
    if sn in DAMAGE_SPELLS and (mn > 0 or mx > 0):
        rule('spell.sign', name, f, f'{tag}: positive min/max heals the target')
    if sn == 'healing' and (mn < 0 or mx < 0):
        rule('spell.sign', name, f, f'{tag}: negative healing damages the monster')
    if sn != 'healing' and max(abs(mn), abs(mx)) > MAX_HIT:
        rule('spell.big-hit', name, f, f'{tag}: one hit of {max(abs(mn), abs(mx))} (above {MAX_HIT})')
    if sn == 'speed':
        if s.get('speedchange') is None and not _int(s.get('minspeedchange')) and s.get('maxspeedchange') is None:
            rule('spell.speed', name, f, f'{tag}: no speedchange (the base drops the spell)')
        for k in ('speedchange', 'minspeedchange', 'maxspeedchange'):
            if s.get(k) is not None and _int(s.get(k)) < -1000:
                rule('spell.speed', name, f, f'{tag}: {k} {s.get(k)} below -1000 (clamped)')
    if sn == 'melee':
        if s.get('skill') is not None and s.get('attack') is None:
            rule('spell.melee', name, f, f'{tag}: skill without attack (min/max are used)')
        for k in ('bleed', 'physical'):
            if _int(s.get(k)) != 0:
                rule('spell.melee-bleed', name, f, f'{tag}: {k}="{s.get(k)}" is never read (a 0 damage bleed)')
    geo = [k for k in ('length', 'radius', 'ring') if s.get(k) is not None]
    if len(geo) > 1:
        rule('spell.geometry', name, f, f'{tag}: {", ".join(geo)} together (only the last counts)')
    for a in s.findall('attribute'):
        k, v = (a.get('key') or '').lower(), a.get('value') or ''
        if k not in ('areaeffect', 'shooteffect'):
            rule('spell.effect', name, f, f'{tag}: effect key {a.get("key")!r} does not exist')
        elif not fmx.known_effect('area' if k == 'areaeffect' else 'shoot', v):
            rule('spell.effect', name, f, f'{tag}: {a.get("key")} {v!r} is not a base effect (shows nothing)')
    if s.get('monster') and _sha(s.get('monster')) not in ALL_TYPES:
        rule('outfit.monster', name, f, f'{tag}: outfit monster {s.get("monster")!r} is no monster type')

def check_monster_rules(f, r):
    name = r.get('name', '')
    if not name.strip():
        fail(f'{f}: [name.missing] no name'); return
    nd = r.get('nameDescription', '')
    m = re.match(r'(an?) ([A-Za-z])', nd)
    if m and m.group(2).lower() != 'u' and (m.group(1) == 'an') != (m.group(2).lower() in 'aeio'):
        rule('name.article', name, f, f'nameDescription {nd!r}: wrong article')
    for k in r.attrib:
        if k.lower() not in ROOT_ATTRS:
            rule('root.attr', name, f, f'<monster {k}=...> is never read by the base')
    for c in r:
        if c.tag.lower() not in ROOT_TAGS:
            rule('root.tag', name, f, f'<{c.tag}> is never read by the base')
    if r.get('race') and r.get('race').lower() not in RACES:
        rule('race', name, f, f'race {r.get("race")!r} unknown (the base keeps blood)')
    if r.get('skull') and r.get('skull').lower() not in SKULLS:
        rule('skull', name, f, f'skull {r.get("skull")!r} unknown')
    lv = r.find('level')
    top = _int(lv.get('max')) if lv is not None else 0
    h = r.find('health')
    hmax = 0
    if h is None or h.get('now') is None or h.get('max') is None:
        rule('health', name, f, '<health now max> incomplete (the base uses 100)')
    else:
        hmax = _int(h.get('max'))
        if _int(h.get('now')) > hmax or hmax <= 0:
            rule('health', name, f, f'health now {h.get("now")} max {h.get("max")}')
    spd = _int(r.get('speed'))
    if spd < 0 or spd * (1 + LEVEL_SPEED * top) > MAX_SPEED:
        rule('speed', name, f, f'speed {spd} (at level {top}: {spd * (1 + LEVEL_SPEED * top):.0f}; 0-{MAX_SPEED})')
    look = r.find('look')
    if look is None or (look.get('type') is None and look.get('typeex') is None):
        rule('look.missing', name, f, 'no look type (the monster is invisible)')
    else:
        if look.get('type') is not None:
            check_look(f, name, _int(look.get('type')))
        corpse = _int(look.get('corpse'))
        loot = r.find('loot')
        if not corpse and loot is not None and loot.find('item') is not None:
            rule('corpse.none', name, f, 'loot but no corpse (the loot has nowhere to go)')
        if corpse:
            check_item_id(f, name, corpse, 'corpse')
            if BASE_ITEMS is not None and corpse in BASE_ITEMS and not BASE_ITEMS[corpse][1]:
                rule('corpse.container', name, f, f'corpse {corpse} {BASE_ITEMS[corpse][0]!r} is no container')
    for node in ('targetchange', 'voices'):
        n = r.find(node)
        if n is None:
            continue
        if n.get('interval') is None and n.get('speed') is None:
            rule(node, name, f, f'<{node}> without interval')
        if n.get('chance') is None or _int(n.get('chance')) > 100:
            rule(node, name, f, f'<{node}> chance {n.get("chance")} (needed, at most 100)')
    for v in (r.find('voices') if r.find('voices') is not None else []):
        if v.tag == 'voice' and not (v.get('sentence') or '').strip():
            rule('voices', name, f, 'an empty voice sentence')
    flags = {}
    for n in (r.find('flags') if r.find('flags') is not None else []):
        if len(n.attrib) > 1:
            rule('flag.node', name, f, f'<flag> with {len(n.attrib)} attributes (only the first is read)')
        for k, v in list(n.attrib.items())[:1]:
            flags[k.lower()] = v
    if _int(flags.get('staticattack')) > 100:
        rule('flag.range', name, f, f'staticattack {flags["staticattack"]} above 100')
    if 'targetdistance' in flags and _int(flags['targetdistance']) < 1:
        rule('flag.range', name, f, f'targetdistance {flags["targetdistance"]} below 1')
    if hmax and _int(flags.get('runonhealth')) >= hmax * (1 + LEVEL_HEALTH * top):
        rule('flag.runonhealth', name, f, f'runonhealth {flags["runonhealth"]} at or above the health '
             f'{hmax * (1 + LEVEL_HEALTH * top):.0f} (it always flees)')
    if flags.get('canpushcreatures') == '1' and flags.get('pushable') == '1':
        rule('flag.pushable', name, f, 'pushable="1" with canpushcreatures="1" (the base forces 0)')
    for k in ('summonable', 'convinceable'):
        if flags.get(k) == '1':
            rule('flag.tameable', name, f, f'{k}="1": players could summon or convince it')
    imm = set()
    for n in (r.find('immunities') if r.find('immunities') is not None else []):
        if len(n.attrib) > 1:
            rule('immunity.node', name, f, f'<immunity> with {len(n.attrib)} attributes (only the first is read)')
        for k, v in list(n.attrib.items())[:1]:
            key = (v if k == 'name' else k).lower()
            if key not in IMMUNITIES:
                rule('immunity.unknown', name, f, f'immunity {key!r} unknown')
            elif k == 'name' or v == '1':
                imm.add(IMMUNITY_TYPE.get(key, key))
    seen = {}
    for n in (r.find('elements') if r.find('elements') is not None else []):
        if len(n.attrib) > 1:
            rule('element.node', name, f, f'<element> with {len(n.attrib)} attributes (only the first is read)')
        for k, v in list(n.attrib.items())[:1]:
            typ = ELEMENT_TYPE.get(k)
            if typ in seen:
                rule('element.twice', name, f, f'{k}="{v}" after {seen[typ]} (one damage type; the last wins)')
            seen[typ] = f'{k}="{v}"'
            if typ in imm:
                rule('element.immune', name, f, f'{k}="{v}" on an immune type (the immunity wins)')
            if _int(v) > 100:
                rule('element.range', name, f, f'{k}="{v}" above 100')
    for block in ('attacks', 'defenses'):
        for s in (r.find(block) if r.find(block) is not None else []):
            check_spell(f, name, s, block, imm)
    su = r.find('summons')
    if su is not None:
        entries = su.findall('summon')
        ms = su.get('maxSummons')
        if entries and (ms is None or not 0 < _int(ms) <= 100):
            rule('summons', name, f, f'maxSummons {ms!r} with {len(entries)} summons (exact case, 1-100)')
        for e in entries:
            if not (e.get('name') or '').strip() or _sha(e.get('name')) not in ALL_TYPES:
                rule('summon.monster', name, f, f'summon {e.get("name")!r} is no monster type')
            if _int(e.get('chance')) > 100:
                rule('summons', name, f, f'summon chance {e.get("chance")} above 100')
    sc = r.find('script')
    for e in (sc if sc is not None else []):
        if e.get('name') not in EVENTS:
            rule('event', name, f, f'event {e.get("name")!r} is no CreatureEvent here (one warning per spawn)')
    if r.get('script') and not os.path.exists(os.path.join('server/data/monster/scripts', r.get('script'))):
        rule('script', name, f, f'script {r.get("script")} is not in server/data/monster/scripts')
    loot = r.find('loot')
    if loot is not None:
        check_loot_items(f, name, loot)

def check_lua_rules(f, t):
    code = _lua_code(t)
    m = re.search(r'createMonsterType\(\s*"([^"]+)"', t)
    if not m:
        return
    name = m.group(1)
    look = re.search(r'\blookType\s*=\s*(\d+)', code)
    if look:
        check_look(f, name, int(look.group(1)))
    corpse = re.search(r'\bmonster\.corpse\s*=\s*(\d+)', code)
    if corpse:
        check_item_id(f, name, int(corpse.group(1)), 'corpse')
    lm = re.search(r'\bmonster\.loot\s*=\s*\{', code)
    if lm:
        for iid in re.findall(r'\bid\s*=\s*(\d+)', code[lm.end():_closing(code, lm.end() - 1)]):
            check_item_id(f, name, int(iid), 'loot item')
    hp = re.search(r'\bmonster\.health\s*=\s*(\d+)', code)
    hm = re.search(r'\bmonster\.maxHealth\s*=\s*(\d+)', code)
    if hp and hm and int(hp.group(1)) > int(hm.group(1)):
        rule('health', name, f, f'health {hp.group(1)} above maxHealth {hm.group(1)}')
    sm = re.search(r'\bmonster\.summons\s*=\s*\{', code)
    if sm:
        for s in re.findall(r'\bname\s*=\s*"([^"]+)"', t[sm.end():_closing(code, sm.end() - 1)]):
            if _sha(s) not in ALL_TYPES:
                rule('summon.monster', name, f, f'summon {s!r} is no monster type')

XML_DOCS = []
for f in sorted(glob.glob('server/data/monster/monsters/chaos/**/*.xml', recursive=True)):
    try:
        XML_DOCS.append((f, ET.parse(f).getroot()))
    except ET.ParseError:
        pass   # reported above
LUA_DOCS = []
for f in sorted(glob.glob('server/data/monster/lua/chaos/**/*.lua', recursive=True)):
    t = open(f, encoding='utf-8', errors='ignore').read()
    m = re.search(r'createMonsterType\(\s*"([^"]+)"', t)
    if m:
        LUA_DOCS.append((f, m.group(1), t))
OURS = {}
for f, n in [(f, r.get('name', '')) for f, r in XML_DOCS] + [(f, n) for f, n, _t in LUA_DOCS]:
    if n.lower() in OURS and f.endswith('.lua'):
        rule('name.duplicate', n, f, f'name {n!r} also in {OURS[n.lower()]}')
    OURS.setdefault(n.lower(), f)
    if _sha(n) in BASE_TYPES:
        rule('name.base-type', n, f, f'{n!r} is also a base monster type (ours is skipped or overwritten at load)')
ALL_TYPES = BASE_TYPES | {_sha(n) for n in OURS}
for f, r in XML_DOCS:
    check_monster_rules(f, r)
for f, _n, t in LUA_DOCS:
    check_lua_rules(f, t)
# rift monsters wear looks set at runtime (rift_config.lua looks); one the pair leaves blank is an invisible monster (O309)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rift_looks
RIFT_CFG = 'server/data/scripts/chaos/rift_config.lua'
for msg in rift_looks.problems(open(RIFT_CFG, encoding='utf-8').read(), BLANK_OUTFITS, PAIR_OUTFITS):
    fail(f'{RIFT_CFG}: [look.rift] {msg}')
# no two different hunt monsters wear one look (O529): the bounty pool hunt list (>= 6 spawn points), grouped by lookType; a shared
# look must be a row of server/data/monster/shared_looks_allow.csv with its reason (rank variants, stock pairs), or a look with a
# colour mask (look_masks.csv) whose monsters have colours that tell them apart (the pool carries the colours), or one the hue shifted
# copies of pair 69 separate (O531, server/data/monster/monster_recolour_looks.csv). Read both ways: at pair 69 the monsters of the map
# wear their copies and no group is left; below it a group the map will separate waits (the monster files keep the old looks until
# the install step `monsterrecolour` runs on a server whose config.lua says chaosClientPair 69 or more).
# The installed-server run with the dat: server/tools/audit_shared_looks.py (README "No two hunt monsters share a look")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'server', 'tools'))
import audit_shared_looks
import client_pair
for _pair in (client_pair.PAIR_RECOLOUR - 1, client_pair.PAIR_RECOLOUR, client_pair.PAIR_DONOR, client_pair.PAIR_PURCHASED, client_pair.PAIR_CREATURE,
              client_pair.PAIR_PIXELLAB, client_pair.PAIR_DRIVE_MONSTERS, client_pair.PAIR_RELOOK_MONSTERS,
              client_pair.PAIR_OBLIQUE_MONSTERS - 1, client_pair.PAIR_OBLIQUE_MONSTERS, client_pair.PAIR_DONOR2, client_pair.PAIR_REDRAW):
    for msg in audit_shared_looks.check_pool(pair=_pair):
        fail(f'server/data/monster/shared_looks_allow.csv: [look.shared] at client pair {_pair}: {msg}')
# the recolour map: one row per monster, the copies are consecutive outfits right after pair 68's 3370 and inside the pair, never blank,
# and the old look is the one the monster's file has (the repository files are the pair 68 state)
_rmap = audit_shared_looks.load_recolour()
_own = {}
for _dp, _dn, _fs in os.walk('server/data/monster/monsters/chaos'):
    for _f in _fs:
        if _f.endswith('.xml'):
            _t = open(os.path.join(_dp, _f), encoding='utf-8').read()
            _m, _l = re.search(r'<monster\s[^>]*name="([^"]+)"', _t), re.search(r'<look\s+type="(\d+)"', _t)
            if _m and _l:
                _own[_m.group(1)] = int(_l.group(1))
_news = sorted(n for _o, n in _rmap.values())
if _news != list(range(3371, 3371 + len(_rmap))) or _news and _news[-1] > PAIR_OUTFITS:
    fail('server/data/monster/monster_recolour_looks.csv: the new looks must be 3371.. in a row and inside the pair (PAIR_OUTFITS)')
for _n, (_o, _nl) in sorted(_rmap.items()):
    if _own.get(_n) != _o:
        fail(f'server/data/monster/monster_recolour_looks.csv: {_n}: the map says look {_o}, the monster file says {_own.get(_n)}')
    if _nl in BLANK_OUTFITS:
        fail(f'server/data/monster/monster_recolour_looks.csv: {_n}: look {_nl} is a blank outfit')
# the donor map (O538, server/data/monster/monster_donor_looks.csv, client pair 70): one row per monster, the new looks are the outfits 3406.. in a row
# inside the pair and never blank, each monster wears the old look in the committed pool (and in its file when it is ours), no monster of the
# recolour map is in it (its copy would be a second new look)
_dmap = audit_shared_looks.load_donor()
_dnews = sorted(n for _o, n in _dmap.values())
if _dnews != list(range(3406, 3406 + len(_dmap))) or _dnews and _dnews[-1] > PAIR_OUTFITS:
    fail('server/data/monster/monster_donor_looks.csv: the new looks must be 3406.. in a row and inside the pair (PAIR_OUTFITS)')
_prow = {r['name']: r['look'] for r in audit_shared_looks.pool_rows()}
for _n, (_o, _nl) in sorted(_dmap.items()):
    if _prow.get(_n) != _o:
        fail(f'server/data/monster/monster_donor_looks.csv: {_n}: the map says look {_o}, the committed bounty pool says {_prow.get(_n)}')
    if _n in _own and _own[_n] != _o:
        fail(f'server/data/monster/monster_donor_looks.csv: {_n}: the map says look {_o}, the monster file says {_own[_n]}')
    if _nl in BLANK_OUTFITS:
        fail(f'server/data/monster/monster_donor_looks.csv: {_n}: look {_nl} is a blank outfit')
    if _n in _rmap:
        fail(f'server/data/monster/monster_donor_looks.csv: {_n} is in monster_recolour_looks.csv as well')
# the purchased map (O540, server/data/monster/monster_wst_looks.csv, client pair 71): one row per monster, the new looks are outfits 3434..3510 inside the
# pair and never blank, at most 2 monsters on one new look, each monster wears the old look in the committed pool (and in its file when it is ours),
# no monster of the recolour map is in it; a monster of the donor map (Bonepicker, Wan Sentry) leaves its donor look for the purchased one
_wmap = audit_shared_looks.load_purchased()
_wcount = {}
for _n, (_o, _nl) in sorted(_wmap.items()):
    _wcount[_nl] = _wcount.get(_nl, 0) + 1
    if not 3434 <= _nl <= PAIR_OUTFITS:
        fail(f'server/data/monster/monster_wst_looks.csv: {_n}: look {_nl} is not an outfit 3434..{PAIR_OUTFITS} of {PAIR_NAME}')
    if _prow.get(_n) != _o:
        fail(f'server/data/monster/monster_wst_looks.csv: {_n}: the map says look {_o}, the committed bounty pool says {_prow.get(_n)}')
    if _n in _own and _own[_n] != _o:
        fail(f'server/data/monster/monster_wst_looks.csv: {_n}: the map says look {_o}, the monster file says {_own[_n]}')
    if _nl in BLANK_OUTFITS:
        fail(f'server/data/monster/monster_wst_looks.csv: {_n}: look {_nl} is a blank outfit')
    if _n in _rmap:
        fail(f'server/data/monster/monster_wst_looks.csv: {_n} is in monster_recolour_looks.csv as well')
    if _n in _dmap and _dmap[_n][0] != _o:
        fail(f'server/data/monster/monster_wst_looks.csv: {_n}: the donor map has the old look {_dmap[_n][0]}, this one {_o}')
for _nl, _c in sorted(_wcount.items()):
    if _c > 2:
        fail(f'server/data/monster/monster_wst_looks.csv: look {_nl} is on {_c} monsters (at most 2, owner rule of O533)')
# the creature pack map (O608, after O605; server/data/monster/monster_creature_looks.csv, client pair 73, which is not built yet): one row per
# monster, the new looks are the outfits 3527..3529 right after the 3,526 of pair 72, every one worn, at most 2 monsters on one, each monster wears
# the old look in its file when it is ours and else in the committed bounty pool, no monster of the donor or the purchased map is in it, and
# bosses only (owner 2026-11-17): no monster of the pool hunt list is on one of the new looks
_cmap = audit_shared_looks.load_creature()
_ccount = {}
for _n, (_o, _nl) in sorted(_cmap.items()):
    _ccount.setdefault(_nl, []).append(_n)
    if _n in _own:
        if _own[_n] != _o:
            fail(f'server/data/monster/monster_creature_looks.csv: {_n}: the map says look {_o}, the monster file says {_own[_n]}')
    elif _prow.get(_n) != _o:
        fail(f'server/data/monster/monster_creature_looks.csv: {_n}: the map says look {_o}, the committed bounty pool says {_prow.get(_n)}')
    if _n in _dmap or _n in _wmap:
        fail(f'server/data/monster/monster_creature_looks.csv: {_n} is in the donor or the purchased map as well')
if sorted(_ccount) != list(range(3527, 3527 + len(_ccount))) or len(_ccount) != 3:
    fail('server/data/monster/monster_creature_looks.csv: the new looks must be the 3 outfits 3527..3529, every one worn')
for _nl, _ns in sorted(_ccount.items()):
    if len(_ns) > 2:
        fail(f'server/data/monster/monster_creature_looks.csv: look {_nl} is on {len(_ns)} monsters (at most 2)')
    for _n in _ns:
        if _n in _prow:
            fail(f'server/data/monster/monster_creature_looks.csv: {_n} (look {_nl}) is a hunt monster of the pool: the creature looks are boss looks (O608)')
# the swap map (O619, server/data/monster/monster_o619_looks.csv, client pair 73, no new outfit): one row per monster that leaves a look which fails the
# stock bar of the O610 look audit (o619_look_facts.csv holds the measures of every old and new look: an old look fails, a new one passes) for
# a look of pair 50 that no other monster, player or step wears: each monster wears the old look in its file when it is ours and in the committed
# pool when it is a hunt monster, no monster of the donor, the purchased or the creature map is in it (a monster of the recolour map leaves its
# copy for the new look), a new look is inside the pair, not blank, not a player look, not worn by a monster outside the map, not a new look of an
# earlier map, at most 2 monsters on one (owner rule of O533), and a hunt monster on it moves while it stands (checked above at pair 73)
import install_monster_swap_looks as swapmod
_smap = audit_shared_looks.load_swap()
_sfacts = swapmod.read_facts()
_splayer = {int(r[0]) for r in csv.reader(open('server/data/monster/player_looks.csv', encoding='utf-8'))
            if r[0].isdigit()}
_sworn = {}
for _n, _o_ in {**{r['name']: r['look'] for r in audit_shared_looks.pool_rows()}, **_own}.items():
    _sworn.setdefault(_o_, set()).add(_n)
_scount = {}
_earlier_news = ({n for _o, n in _rmap.values()} | {n for _o, n in _dmap.values()} | {n for _o, n in _wmap.values()}
                 | {n for _o, n in _cmap.values()})
for _n, (_o, _nl) in sorted(_smap.items()):
    _scount.setdefault(_nl, []).append(_n)
    if _n in _own and _own[_n] != _o:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: the map says look {_o}, the monster file says {_own[_n]}')
    if _n in _prow and _prow[_n] != _o:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: the map says look {_o}, the committed bounty pool says {_prow[_n]}')
    if _n not in _own and _n not in _prow:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n} is neither a monster file of ours nor a row of the pool')
    if _n in _dmap or _n in _wmap or _n in _cmap:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n} is in the donor, the purchased or the creature map as well')
    if _n in _rmap and _rmap[_n][0] != _o:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: the recolour map has the old look {_rmap[_n][0]}, this one {_o}')
    if _nl > PAIR_OUTFITS or _nl in BLANK_OUTFITS:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: look {_nl} is not an outfit the pair draws')
    if _nl in _splayer:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _nl in _earlier_news:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: look {_nl} is a new look of an earlier pair already')
    if _sworn.get(_nl, set()) - set(_smap):
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl] - set(_smap))} already')
    if _o not in _sfacts or _sfacts[_o]['role'] != 'old' or not _sfacts[_o]['reasons']:
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: the old look {_o} is no look of o619_look_facts.csv that fails the bar')
    if _nl not in _sfacts or _sfacts[_nl]['role'] != 'new':
        fail(f'server/data/monster/monster_o619_looks.csv: {_n}: the new look {_nl} has no row in o619_look_facts.csv')
    else:
        for _why in swapmod.bar_problems(_sfacts[_nl]):
            fail(f'server/data/monster/monster_o619_looks.csv: {_n}: the new look {_nl} fails the bar: {_why}')
for _nl, _ns in sorted(_scount.items()):
    if len(_ns) > 2:
        fail(f'server/data/monster/monster_o619_looks.csv: look {_nl} is on {len(_ns)} monsters (at most 2, owner rule of O533)')
for _l, _r in sorted(_sfacts.items()):
    if _r['role'] == 'old' and _l not in {o for o, _n in _smap.values()} or _r['role'] == 'new' and _l not in {n for _o, n in _smap.values()}:
        fail(f'server/data/monster/o619_look_facts.csv: look {_l} ({_r["role"]}) is no look of the swap map')
# the five donor mounts (O619, install_outfits.py MOUNTS): the mounts wear pair 50 looks that pass the same bar, which a player wears as a mount only
# (player_looks.csv) and no monster, and the five looks they left (o619_look_facts.csv old_mount) fail it and are worn by nobody
sys.path.insert(0, 'server/tools')
import install_outfits as _io
_mount_now = {m[1] for m in _io.MOUNTS}
_mount_new = {l for l, r in _sfacts.items() if r['role'] == 'mount'}
_mount_old = {l for l, r in _sfacts.items() if r['role'] == 'old_mount'}
if _mount_now != _mount_new or len(_io.MOUNTS) != len(_mount_now) or len(_mount_old) != len(_mount_new):
    fail('server/tools/install_outfits.py: MOUNTS wear looks %s, o619_look_facts.csv says %s' % (sorted(_mount_now), sorted(_mount_new)))
_pl_src = {}
for _r in csv.reader(open('server/data/monster/player_looks.csv', encoding='utf-8')):
    if _r[0].isdigit():
        _pl_src.setdefault(int(_r[0]), set()).add(_r[1])
for _l in sorted(_mount_new):
    for _why in swapmod.bar_problems(_sfacts[_l]):
        fail(f'server/data/monster/o619_look_facts.csv: mount look {_l} fails the bar: {_why}')
    if _pl_src.get(_l) != {'mounts.xml'}:
        fail(f'server/data/monster/player_looks.csv: mount look {_l} must be a look of mounts.xml only, it is {sorted(_pl_src.get(_l, []))}')
    if _l in _sworn or _l in {n for _o, n in _smap.values()}:
        fail(f'server/data/monster/o619_look_facts.csv: mount look {_l} is worn by a monster')
for _l in sorted(_mount_old):
    if not _sfacts[_l]['reasons']:
        fail(f'server/data/monster/o619_look_facts.csv: old mount look {_l} fails nothing')
    if _l in _pl_src:
        fail(f'server/data/monster/player_looks.csv: look {_l} is no mount any more (O619) but is a look of {sorted(_pl_src[_l])}')
# the PixelLab map (O640, server/data/monster/monster_pixellab_looks.csv, client pair 74, which is not built for real yet): 24 hunt monsters, one on each of
# the outfits 3531..3554 (client/tools/sprites/gen_pixellab_monsters.py; the rows are the `pixellab` rows of monster_looks/picks.csv, in the level band of
# the tier of the look, boss-like looks on monsters of level 500 and more). Each monster wears the old look in its file when it is ours and in the committed
# pool (it is a hunt monster of it), is in no map of an earlier pair, no new look is a player look or worn by a monster outside the map, and (checked
# above at pair 74) a hunt monster on one moves while it stands and no look is shared
sys.path.insert(0, 'client/tools/sprites')
import gen_pixellab_monsters as pixellab
_xmap = audit_shared_looks.load_pixellab()
_xcount = {}
_earlier_maps = (_rmap, _dmap, _wmap, _cmap, _smap)
for _n, (_o, _nl) in sorted(_xmap.items()):
    _xcount.setdefault(_nl, []).append(_n)
    if _n in _own and _own[_n] != _o:
        fail(f'server/data/monster/monster_pixellab_looks.csv: {_n}: the map says look {_o}, the monster file says {_own[_n]}')
    if _prow.get(_n) != _o:
        fail(f'server/data/monster/monster_pixellab_looks.csv: {_n}: the map says look {_o}, the committed bounty pool says {_prow.get(_n)}')
    if any(_n in _m for _m in _earlier_maps):
        fail(f'server/data/monster/monster_pixellab_looks.csv: {_n} is in the map of an earlier pair as well')
    if _nl in _splayer:
        fail(f'server/data/monster/monster_pixellab_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()):
        fail(f'server/data/monster/monster_pixellab_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl])} already')
if sorted(_xcount) != list(range(3531, 3531 + len(_xcount))) or len(_xcount) != 24:
    fail('server/data/monster/monster_pixellab_looks.csv: the new looks must be the 24 outfits 3531..3554, every one worn')
for _nl, _ns in sorted(_xcount.items()):
    if len(_ns) != 1:
        fail(f'server/data/monster/monster_pixellab_looks.csv: look {_nl} is on {len(_ns)} monsters ({", ".join(_ns)}): one hunt monster each (O529)')
for msg in pixellab.map_problems() + pixellab.write_map(check=True):
    fail(f'server/data/monster/monster_pixellab_looks.csv: {msg}')
# the Drive map (O726, server/data/monster/monster_drive_looks.csv, client pair 81, built in /dev/shm only): 28 hunt monsters, one on each of
# the outfits 3561..3588 (client/tools/sprites/gen_drive_monsters.py PICKS; O729 added 3572..3588). Each wears the old look in its file when it is
# ours and in the committed pool; a monster of an earlier pair's map (O729: Deepforge Fiend, Rootbound Pilgrim, Thornveil Wraith, Infernal Phantom)
# has the same committed look there, its earlier new look is replaced at pair 81; no new look is a player look or worn by a monster outside the map (checked above at pair 81: no shared look,
# moves while it stands, not crowded)
import gen_drive_monsters as drive
_vmap = audit_shared_looks.load_drive()
_vcount = {}
for _n, (_o, _nl) in sorted(_vmap.items()):
    _vcount.setdefault(_nl, []).append(_n)
    if _n in _own and _own[_n] != _o:
        fail(f'server/data/monster/monster_drive_looks.csv: {_n}: the map says look {_o}, the monster file says {_own[_n]}')
    if _prow.get(_n) != _o:
        fail(f'server/data/monster/monster_drive_looks.csv: {_n}: the map says look {_o}, the committed bounty pool says {_prow.get(_n)}')
    if any(_n in _m and _m[_n][0] != _o for _m in _earlier_maps + (_xmap,)):
        fail(f'server/data/monster/monster_drive_looks.csv: {_n} is in the map of an earlier pair with another committed look')
    if _nl in _splayer:
        fail(f'server/data/monster/monster_drive_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()):
        fail(f'server/data/monster/monster_drive_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl])} already')
if sorted(_vcount) != list(range(3561, 3561 + len(drive.ROWS))):
    fail('server/data/monster/monster_drive_looks.csv: the new looks must be the %d outfits 3561..%d, every one worn'
         % (len(drive.ROWS), 3560 + len(drive.ROWS)))
# a TEMPORARY row of no_idle_allow.csv (O726): the new look of a monster of this map whose redraw stands still for now (idle 1 phase in
# client/tools/sprites/art_import/drive_monsters.csv); it goes when the frames are in
import audit_idle_looks as _ail
_vstill = {int(r['new']) for r in drive.rows() if r['idle'] == '1'}
for (_n, _l), _why in sorted(_ail.load_temporary().items()):
    if _vmap.get(_n, (None, None))[1] != _l or _l not in _vstill:
        fail(f'server/data/monster/no_idle_allow.csv: TEMPORARY row {_n} / {_l} names no still look of monster_drive_looks.csv: remove it')
for _n, (_o, _nl) in sorted(_vmap.items()):
    if _nl in _vstill and (_n, _nl) not in _ail.load_temporary():
        fail(f'server/data/monster/no_idle_allow.csv: {_n} wears the still look {_nl} at pair 81 and has no TEMPORARY row')
for _nl, _ns in sorted(_vcount.items()):
    if len(_ns) != 1:
        fail(f'server/data/monster/monster_drive_looks.csv: look {_nl} is on {len(_ns)} monsters ({", ".join(_ns)}): one hunt monster each (O529)')
for msg in drive.problems() + drive.map_problems() + drive.write_map(check=True):
    fail(f'server/data/monster/monster_drive_looks.csv: {msg}')
# the O768 map (server/data/monster/monster_relook_looks.csv, client pair 86): Banshee, Werelion and Leaf Golem on the outfits 3744..3746
# (client/tools/sprites/gen_relook_monsters.py), White Lion on the stock look 1041 and Hellhound on 3280 (owner 2026-11-25), Wyrm on
# 3348 and Rustheap Golem on 3119 (O768b, owner 2026-12-18). Each old look
# is the committed pool's; a monster of an earlier pair's map has the same committed look there and its earlier new look is replaced at
# pair 86; no new look is a player look or worn by another monster (checked above at pair 86: no shared look, moves while it stands or
# walks in place, not crowded). O1101: eleven more hunt monsters on looks of the pair; a monster that an earlier pair's map took off a look
# leaves it free
import gen_relook_monsters as relook
_omap = audit_shared_looks.load_relook()
_oleft = {(_n, _m[_n][0]) for _m in _earlier_maps + (_xmap, _vmap) for _n in _m if _m[_n][1] != _m[_n][0]}
_ocount = {}
for _n, (_o, _nl) in sorted(_omap.items()):
    _ocount.setdefault(_nl, []).append(_n)
    if _prow.get(_n) != _o:
        fail(f'server/data/monster/monster_relook_looks.csv: {_n}: the map says look {_o}, the committed bounty pool says {_prow.get(_n)}')
    if any(_n in _m and _m[_n][0] != _o for _m in _earlier_maps + (_xmap, _vmap)):
        fail(f'server/data/monster/monster_relook_looks.csv: {_n} is in the map of an earlier pair with another committed look')
    if _nl in _splayer:
        fail(f'server/data/monster/monster_relook_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    _still = {_m for _m in _sworn.get(_nl, set()) - {_n} if (_m, _nl) not in _oleft}
    if _still:
        fail(f'server/data/monster/monster_relook_looks.csv: {_n}: look {_nl} is worn by {sorted(_still)} already')
if sorted(_nl for _nl in _ocount if _nl > relook.OUTFITS_BEFORE) != list(range(relook.FIRST_NEW, relook.FIRST_NEW + len(relook.ROWS))):
    fail('server/data/monster/monster_relook_looks.csv: the new outfits must be 3744..%d, every one worn' % (relook.FIRST_NEW + len(relook.ROWS) - 1))
for _nl, _ns in sorted(_ocount.items()):
    if len(_ns) != 1:
        fail(f'server/data/monster/monster_relook_looks.csv: look {_nl} is on {len(_ns)} monsters ({", ".join(_ns)}): one hunt monster each (O529)')
for msg in relook.problems() + relook.words_problems() + relook.monster_problems() + relook.write_map(check=True):
    fail(f'server/data/monster/monster_relook_looks.csv: {msg}')
# the O841 map (server/data/monster/monster_owner_looks.csv, client pair 94): the Ghoul Shaman, a monster file of ours that spawns
# nowhere below pair 94, on the owner's own art 3747 (client/tools/sprites/gen_owner_monsters.py). Its stand-in look is the one of its
# file; the new look is no player look, worn by no other monster and moves while it stands (look_idle.csv)
import gen_owner_monsters as owner
_wmap = owner.map_rows()
_widle = {int(_r['look']): _r['idle'] for _r in csv.DictReader(open(_ail.IDLE, newline='', encoding='utf-8'))}
for _n, _o, _nl in _wmap:
    if _nl in _splayer:
        fail(f'server/data/monster/monster_owner_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()) - {_n}:
        fail(f'server/data/monster/monster_owner_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl] - {_n})} already')
    if _widle.get(_nl) != 'yes':
        fail(f'server/data/monster/monster_owner_looks.csv: {_n}: look {_nl} has no idle row in look_idle.csv (audit_idle_looks.py --write-idle on pair 94)')
if sorted(_nl for _n, _o, _nl in _wmap) != list(range(owner.FIRST_NEW, owner.FIRST_NEW + len(owner.MONSTERS))):
    fail('server/data/monster/monster_owner_looks.csv: the new outfits must be %d..%d, every one worn' % (owner.FIRST_NEW, owner.FIRST_NEW + len(owner.MONSTERS) - 1))
for msg in owner.problems() + owner.sources_problems() + owner.monster_problems() + owner.write_map(check=True):
    fail(f'server/data/monster/monster_owner_looks.csv: {msg}')
# the O847 map (server/data/monster/monster_oblique_looks.csv, client pair 96): nine hunt monsters and two world bosses on the outfits
# 3748..3758 drawn at the game's angle (client/tools/sprites/gen_oblique_monsters.py, owner 2026-12-04). Each old look is the one of its
# file of ours, else the committed pool's; a monster of an earlier pair's map (recolour, look swap, the owner's) has the same committed
# look there and its earlier new look is replaced at pair 96; no new look is a player look, worn by another monster, and each moves
# while it stands (look_idle.csv; checked above at pair 96: no shared look, moves while it stands, not crowded)
import gen_oblique_monsters as oblique
_qmap = audit_shared_looks.load_oblique()
_qcount = {}
_qearlier = _earlier_maps + (_xmap, _vmap, _omap, audit_shared_looks.load_owner(),
                             audit_shared_looks.load_drive('server/data/monster/monster_apex_looks.csv'))
for _n, (_o, _nl) in sorted(_qmap.items()):
    _qcount.setdefault(_nl, []).append(_n)
    if _own.get(_n, _prow.get(_n)) != _o:
        fail(f'server/data/monster/monster_oblique_looks.csv: {_n}: the map says look {_o}, the repository says {_own.get(_n, _prow.get(_n))}')
    if any(_n in _m and _m[_n][0] != _o for _m in _qearlier):
        fail(f'server/data/monster/monster_oblique_looks.csv: {_n} is in the map of an earlier pair with another committed look')
    if _nl in _splayer:
        fail(f'server/data/monster/monster_oblique_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()) - {_n}:
        fail(f'server/data/monster/monster_oblique_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl] - {_n})} already')
    if _widle.get(_nl) != 'yes':
        fail(f'server/data/monster/monster_oblique_looks.csv: {_n}: look {_nl} has no idle row in look_idle.csv (audit_idle_looks.py --write-idle on pair 96)')
if sorted(_qcount) != list(range(oblique.FIRST_NEW, oblique.FIRST_NEW + len(oblique.MONSTERS))):
    fail('server/data/monster/monster_oblique_looks.csv: the new outfits must be %d..%d, every one worn'
         % (oblique.FIRST_NEW, oblique.FIRST_NEW + len(oblique.MONSTERS) - 1))
for _nl, _ns in sorted(_qcount.items()):
    if len(_ns) != 1:
        fail(f'server/data/monster/monster_oblique_looks.csv: look {_nl} is on {len(_ns)} monsters ({", ".join(_ns)}): one monster each (O529)')
for msg in oblique.problems() + oblique.words_problems() + oblique.monster_problems() + oblique.write_map(check=True):
    fail(f'server/data/monster/monster_oblique_looks.csv: {msg}')
# the O909 map (server/data/monster/monster_pack_looks.csv, client pair 109): the Riftshard Golem and the Hollowgaze Horror, monster files
# of ours that spawn nowhere below pair 109, on the outfits 3762-3763 cut from two purchased packs (client/tools/sprites/gen_pack_monsters.py,
# owner 2026-12-07, the named exception "low, floating body"). Their stand-in looks are the ones of their files; each new look is no
# player look, worn by no other monster and moves while it stands (look_idle.csv)
import gen_pack_monsters as packmon
_kmap = packmon.map_rows()
for _n, _o, _nl in _kmap:
    if _nl in _splayer:
        fail(f'server/data/monster/monster_pack_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()) - {_n}:
        fail(f'server/data/monster/monster_pack_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl] - {_n})} already')
    if _widle.get(_nl) != 'yes':
        fail(f'server/data/monster/monster_pack_looks.csv: {_n}: look {_nl} has no idle row in look_idle.csv (audit_idle_looks.py --write-idle on pair 109)')
if sorted(_nl for _n, _o, _nl in _kmap) != list(range(packmon.FIRST_NEW, packmon.FIRST_NEW + len(packmon.MONSTERS))):
    fail('server/data/monster/monster_pack_looks.csv: the new outfits must be %d..%d, every one worn'
         % (packmon.FIRST_NEW, packmon.FIRST_NEW + len(packmon.MONSTERS) - 1))
for msg in packmon.problems() + packmon.monster_problems() + packmon.write_map(check=True):
    fail(f'server/data/monster/monster_pack_looks.csv: {msg}')
# the O948 map (server/data/monster/monster_banana_looks.csv, client pair 118): the Crimson Lich and the Stormguard, monster files of ours
# that spawn nowhere below pair 118, on the outfits 3764-3765 redrawn from our own O847 art (client/tools/sprites/gen_banana_monsters.py,
# owner 2026-12-09). The same rules as the O909 map; their look_idle.csv rows are the idle group the build writes (4 phases), until
# audit_idle_looks.py --write-idle runs on pair 118
import gen_banana_monsters as bananamon
_bmap = bananamon.map_rows()
for _n, _o, _nl in _bmap:
    if _nl in _splayer:
        fail(f'server/data/monster/monster_banana_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()) - {_n}:
        fail(f'server/data/monster/monster_banana_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl] - {_n})} already')
    if _widle.get(_nl) != 'yes':
        fail(f'server/data/monster/monster_banana_looks.csv: {_n}: look {_nl} has no idle row in look_idle.csv (audit_idle_looks.py --write-idle on pair 118)')
if sorted(_nl for _n, _o, _nl in _bmap) != list(range(bananamon.FIRST_NEW, bananamon.FIRST_NEW + len(bananamon.MONSTERS))):
    fail('server/data/monster/monster_banana_looks.csv: the new outfits must be %d..%d, every one worn'
         % (bananamon.FIRST_NEW, bananamon.FIRST_NEW + len(bananamon.MONSTERS) - 1))
for msg in bananamon.problems() + bananamon.words_problems() + bananamon.monster_problems() + bananamon.write_map(check=True):
    fail(f'server/data/monster/monster_banana_looks.csv: {msg}')
# the O966 map (server/data/monster/monster_campaign_looks.csv, client pair 120): the seven act bosses of the campaign, in no hunt pool,
# on the outfits 3766-3772 of our PixelLab drawings (client/tools/sprites/gen_campaign_bosses.py). No player look, no look another monster
# file wears, an idle row (the build writes 4 phases), the ids in a row in act order
import gen_campaign_bosses as campaignmon
_cmap = campaignmon.map_rows()
for _n, _o, _nl in _cmap:
    if _nl in _splayer:
        fail(f'server/data/monster/monster_campaign_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()) - {_n}:
        fail(f'server/data/monster/monster_campaign_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl] - {_n})} already')
    if _widle.get(_nl) != 'yes':
        fail(f'server/data/monster/monster_campaign_looks.csv: {_n}: look {_nl} has no idle row in look_idle.csv (audit_idle_looks.py --write-idle on pair 120)')
if [_nl for _n, _o, _nl in _cmap] != list(range(campaignmon.FIRST_NEW, campaignmon.FIRST_NEW + len(campaignmon.MONSTERS))):
    fail('server/data/monster/monster_campaign_looks.csv: the new outfits must be %d..%d in act order, every one worn'
         % (campaignmon.FIRST_NEW, campaignmon.FIRST_NEW + len(campaignmon.MONSTERS) - 1))
for msg in campaignmon.problems() + campaignmon.words_problems() + campaignmon.monster_problems() + campaignmon.write_map(check=True):
    fail(f'server/data/monster/monster_campaign_looks.csv: {msg}')
# the O1062 map (server/data/monster/monster_donor2_looks.csv, client pair 122): seventeen hunt monsters of the pool on the recoloured
# outfits 3779-3795 of a second donated client (client/tools/sprites/gen_donor2_monsters.py, owner 2026-12-21). No player look, no look
# another monster wears, an idle row (the build writes 4 phases), the ids in a row in map order
import gen_donor2_monsters as donor2mon
_d2map = donor2mon.map_rows()
for _n, _o, _nl in _d2map:
    if _nl in _splayer:
        fail(f'server/data/monster/monster_donor2_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()) - {_n}:
        fail(f'server/data/monster/monster_donor2_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl] - {_n})} already')
    if _widle.get(_nl) != 'yes':
        fail(f'server/data/monster/monster_donor2_looks.csv: {_n}: look {_nl} has no idle row in look_idle.csv (audit_idle_looks.py --write-idle on pair 122)')
if [_nl for _n, _o, _nl in _d2map] != list(range(donor2mon.FIRST_NEW, donor2mon.FIRST_NEW + len(donor2mon.MONSTERS))):
    fail('server/data/monster/monster_donor2_looks.csv: the new outfits must be %d..%d in map order, every one worn'
         % (donor2mon.FIRST_NEW, donor2mon.FIRST_NEW + len(donor2mon.MONSTERS) - 1))
for msg in donor2mon.problems() + donor2mon.map_problems() + donor2mon.write_map(check=True):
    fail(f'server/data/monster/monster_donor2_looks.csv: {msg}')
# the O1129 map (server/data/monster/monster_redraw_looks.csv, client pair 124): the Slagborer, its Queen and Vharzul on the outfits of the
# lot 124 of the pair object assembler, in the lot's order. No player look, no look another monster wears, an idle row
import forge_objects
_rdlot = [(o['name'], i) for lot in forge_objects.read()['lots'] if lot['pair'] == client_pair.PAIR_REDRAW
          for o, i in forge_objects.with_ids(lot) if o['cat'] == 'outfit']
_rdmap = audit_shared_looks.load_redraw()
if [(n, nl) for n, (_o, nl) in _rdmap.items()] != _rdlot[:len(_rdmap)] or len(_rdmap) != 3:
    fail(f'server/data/monster/monster_redraw_looks.csv: the new looks are not the first outfits of the lot of pair {client_pair.PAIR_REDRAW}: {_rdlot}')
for _n, (_o, _nl) in _rdmap.items():
    if _nl in _splayer:
        fail(f'server/data/monster/monster_redraw_looks.csv: {_n}: look {_nl} is a look a player can wear (player_looks.csv)')
    if _sworn.get(_nl, set()) - {_n}:
        fail(f'server/data/monster/monster_redraw_looks.csv: {_n}: look {_nl} is worn by {sorted(_sworn[_nl] - {_n})} already')
    if _widle.get(_nl) != 'yes':
        fail(f'server/data/monster/monster_redraw_looks.csv: {_n}: look {_nl} has no idle row in look_idle.csv (audit_idle_looks.py --write-idle on pair 124)')
# a hunt monster moves while it stands (O533): the bounty pool hunt list, each look read in server/data/monster/look_idle.csv (written
# from the live dat by tools/audit_idle_looks.py --write-idle): an idle frame group with 2 or more phases, or animateAlways. A look
# without one needs a row of server/data/monster/no_idle_allow.csv with its reason; the list may only shrink.
import audit_idle_looks
for msg in (audit_idle_looks.check_pool() + audit_idle_looks.check_pool(pair=client_pair.PAIR_DONOR)
            + audit_idle_looks.check_pool(pair=client_pair.PAIR_PURCHASED) + audit_idle_looks.check_pool(pair=client_pair.PAIR_CREATURE)
            + audit_idle_looks.check_pool(pair=client_pair.PAIR_PIXELLAB) + audit_idle_looks.check_pool(pair=client_pair.PAIR_DRIVE_MONSTERS)
            + audit_idle_looks.check_pool(pair=client_pair.PAIR_RELOOK_MONSTERS)
            + audit_idle_looks.check_pool(pair=client_pair.PAIR_OBLIQUE_MONSTERS)
            + audit_idle_looks.check_pool(pair=client_pair.PAIR_DONOR2) + audit_idle_looks.check_pool(pair=client_pair.PAIR_REDRAW)):
    fail(f'server/data/scripts/chaos/bounty_pool.lua: [look.idle] {msg}')
# the walk in place list of game_bossanimate (O534): generated from look_idle.csv and player_looks.csv, up to date, and no look a
# player can wear (a mount or an outfit must not walk in place)
for msg in audit_idle_looks.check_walk():
    fail(f'client/overlay/modules/game_bossanimate/idle_walk_looks.lua: [look.walk] {msg}')
_player = audit_idle_looks.load_player()
if not _player:
    fail('server/data/monster/player_looks.csv: [look.walk] empty (run tools/audit_idle_looks.py --write-player-looks DATA_DIR)')
for _l in sorted(audit_idle_looks.load_walklist() & set(_player)):
    fail(f'client/overlay/modules/game_bossanimate/idle_walk_looks.lua: [look.walk] look {_l} is a player look ({_player[_l]})')
for _p in (None, client_pair.PAIR_DONOR, client_pair.PAIR_PURCHASED, client_pair.PAIR_CREATURE, client_pair.PAIR_PIXELLAB,
           client_pair.PAIR_DRIVE_MONSTERS, client_pair.PAIR_RELOOK_MONSTERS, client_pair.PAIR_OBLIQUE_MONSTERS, client_pair.PAIR_DONOR2, client_pair.PAIR_REDRAW):   # at most 2 hunt monsters on one look (owner 2026-11-12), as drawn below and at pairs 70, 71, 73, 74, 81, 86, 96, 122 and 124
    for msg in audit_idle_looks.check_crowded(pair=_p):
        fail(f'server/data/scripts/chaos/bounty_pool.lua: [look.crowded] {msg}')
for key in sorted(set(ALLOW) - allow_used):
    fail(f'tools/ci/check_content.py: ALLOW entry {key} matches nothing any more (remove it)')
print('content check:', 'OK' if not bad else f'{bad} problem(s)')
sys.exit(1 if bad else 0)
