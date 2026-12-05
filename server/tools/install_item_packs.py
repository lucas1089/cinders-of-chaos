#!/usr/bin/env python3
"""Install the 535 item pack icons of client pair 100 (O866, O867) into a base server: items.otb, items.xml, the equip entries in
movements.xml and the weapon entries in weapons.xml.

usage: python3 -I install_item_packs.py DATA_DIR [--dry-run] [--table CSV] [--wire CSV] [--gear CSV]
       python3 -I install_item_packs.py --lua [--check]   (server/data/lib/chaos_item_packs_gear.lua)

The rows come from the table of client/tools/sprites/gen_item_packs.py (default client/tools/sprites/art_import/item_packs.csv; the
pictures are 21 purchased packs that are never in git): client ids 45497..46031, appended to pair 100 after the 45,496 items of pair
99, server id = client id + 4000 (49497..50031). Each row has an icon kind (sword, greatsword, axe, club, maul, bow, crossbow, staff,
spellbook, shield, helmet, hat, armor, robe, legs, boots, amulet, ring, container, tool, light); the kind gives the items.otb node
(KIND_OTB: the group and flags of the stock item whose dat flags the client entry copies: melee weapons and tools multi-use, the
packs group container, everything pickupable and moveable).

O867: the game numbers. server/tools/item_packs_gear.py writes server/data/items/item_packs_gear.csv (gear kind, fit, level,
element, loot tier, use). Every gear piece gets the equipment sets' numbers at its level (install_gear_sets.py `stats_of`, the same
curves as the sets, the relic sets and their weapon growth, O472: a piece is as strong as a set piece of its level; melee element
share 35%, the stock physical share of O673), the sets' class rules (`classes_of`: heavy armour the Warrior and Templar lines,
medium the Ranger, Thief and Monk lines, cloth the casters; shields, spellbooks, melee weapons, bows and crossbows as the sets; a
staff is a wand every caster wields, as the relic staffs) and their equip and weapon entries. A container gets the size of its use
column (8, 12, 20 or 24, as the stock bag and backpack), a tool or a light its weight only (the tools that share a stock action
are made usable by data/scripts/chaos/item_packs.lua).

1. items.otb: one node per row (install_pack_items.py's node rules; FLAG_ANIMATION on the 512 animated icons from
   server/data/items/item_wire_packs.csv, which must list exactly the animated rows).
2. items.xml: a block between two marker comments before </items> (article, name, weight, slot, weapon type, the numbers),
   rewritten when the table changed; an id with an entry outside the block, or a name a stock item already has (the engine finds
   a loot item by its name, O794), stops it.
3. movements.xml: an Equip / DeEquip pair per gear piece (slot, level, classes) in a marked block before </movements>. Run after
   the vocations step: the lists name the Chaos classes.
4. weapons.xml: a melee / distance / wand entry per weapon (level, classes; wands damage, mana and element) in a marked block.
Drops (monster, boss and Cursed Chest loot), the uniques and the tools: data/lib/chaos_item_packs.lua (reads the generated
data/lib/chaos_item_packs_gear.lua), data/scripts/chaos/item_packs.lua; the uniques are entries of chaos_unique_items.lua.

Client pair guard (server/README.md "Client pair guard"): the items need the pair 100 client (client_pair.PAIR_ITEM_PACKS). While
config.lua's chaosClientPair is lower than 100 or missing the step prints a warning and writes nothing; from 100 on it installs.
Idempotent.
"""
import csv
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client_pair  # noqa: E402
import install_gear_sets as GS  # noqa: E402
from install_pack_items import patch_otb, verify_otb  # noqa: E402
from install_dark_tiles import xml_escape  # noqa: E402
from install_fist_weapons import replace_block as _replace_block  # noqa: E402
from item_wire_table import adjust_rows, read_table as read_wire  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'item_packs.csv')
DEFAULT_WIRE = os.path.join(ROOT, 'server', 'data', 'items', 'item_wire_packs.csv')
DEFAULT_GEAR = os.path.join(ROOT, 'server', 'data', 'items', 'item_packs_gear.csv')
LUA_OUT = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_item_packs_gear.lua')
XML_BEGIN = '\t<!-- Chaos item packs of pair 100 (server/tools/install_item_packs.py, do not edit by hand) -->\n'
XML_NOTE = ('\t<!-- O867: the numbers of the equipment sets at each piece\'s level (server/data/items/item_packs_gear.csv,'
            ' server/tools/item_packs_gear.py) -->\n')
XML_END = '\t<!-- end of the Chaos item packs of pair 100 -->\n'
FIRST_CLIENT, LAST_CLIENT = 45497, 46031
SERVER_OFFSET = 4000
USEABLE, PICKUP, MOVE, ANIM = 16, 32, 64, 1 << 24
GROUP_CONTAINER = 2

# kind -> (otb group, otb flags): the stock item of import_art_things.OTB (melee weapons and multi-use tools useable)
KIND_OTB = {k: (0, USEABLE | PICKUP | MOVE) for k in ('sword', 'greatsword', 'axe', 'club', 'maul', 'tool')}
KIND_OTB.update({k: (0, PICKUP | MOVE) for k in ('bow', 'crossbow', 'staff', 'spellbook', 'shield', 'helmet', 'hat', 'armor',
                                                  'robe', 'legs', 'boots', 'amulet', 'ring', 'light')})
KIND_OTB['container'] = (GROUP_CONTAINER, PICKUP | MOVE)

# the weight (hundredths of an oz) of the items that are no gear; containers by size (the stock bag 8 / 800, backpack 20 / 1800)
KIND_WEIGHT = {'tool': 2000, 'light': 500}
CONTAINER_WEIGHT = {8: 800, 12: 1200, 20: 1800, 24: 2200}
PAIR_WORDS = ('boots', 'greaves', 'sabatons', 'slippers', 'sandals', 'clogs', 'wraps', 'shoes', 'tabi', 'legs', 'saddlebags')
GEAR_KINDS = ('helmet', 'armor', 'legs', 'boots', 'shield', 'spellbook', 'sword', 'axe', 'club', 'bow', 'crossbow', 'wand',
              'amulet', 'ring')
# element -> damage element, resisted element, weak element, wand missile, bow missile, crossbow missile (as the sets of that element)
ELEMENT_SET = {
    'fire': ('fire', 'fire', 'ice', 'fire', 'flammingarrow', 'infernalbolt'),
    'ice': ('ice', 'ice', 'fire', 'smallice', 'shiverarrow', 'prismaticbolt'),
    'energy': ('energy', 'energy', 'earth', 'energy', 'crystallinearrow', 'vortexbolt'),
    'earth': ('earth', 'earth', 'fire', 'smallearth', 'eartharrow', 'drillbolt'),
    'holy': ('holy', 'death', 'earth', 'smallholy', 'crystallinearrow', 'prismaticbolt'),
    'death': ('death', 'death', 'holy', 'suddendeath', 'onyxarrow', 'drillbolt'),
}
for _e, _s in ELEMENT_SET.items():   # one pseudo set per element for stats_of (it reads SET_BY_KEY: key, name, band, element ...)
    GS.SET_BY_KEY.setdefault('packs_' + _e, ('packs_' + _e, 'Pack', (8, 2400)) + _s)
STAFF_CLASSES = GS.MYSTIC + GS.NECRO
TIERS = ('hunt', 'boss', 'chest', 'unique')


def rows_of(path=DEFAULT_TABLE, wire=DEFAULT_WIRE, first=FIRST_CLIENT, last=LAST_CLIENT):
    """the rows of the table in install_pack_items' manifest shape, with the wire table applied"""
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            kind = r['kind']
            assert kind in KIND_OTB, '%s: kind %r' % (r['key'], kind)
            group, flags = KIND_OTB[kind]
            rows.append(dict(client_id=int(r['client_id']), server_id=int(r['server_id']), key=r['key'], kind=kind, mode='new',
                             name=r['name'], category=r['category'], otb_group=group, otb_flags=flags, top_order=0, speed=0,
                             light_level=0, light_color=0, phases=int(r['frames'])))
    assert len(rows) == last - first + 1, 'the item pack table holds %d rows, want %d' % (len(rows), last - first + 1)
    for k, r in enumerate(rows):
        assert r['client_id'] == first + k, '%s: client ids %d.. in order' % (r['key'], first)
        assert r['server_id'] == r['client_id'] + SERVER_OFFSET, '%s: server id must be client id + %d' % (r['key'], SERVER_OFFSET)
        assert r['name'] and r['name'][0].isupper() and '"' not in r['name'], '%s: a title case name' % r['key']
    assert len({r['key'] for r in rows}) == len(rows), 'duplicate keys'
    assert len({r['name'].lower() for r in rows}) == len(rows), 'duplicate names'
    table = read_wire(wire)
    animated = {r['server_id'] for r in rows if r['phases'] > 1}
    listed = {sid for sid, (cid, anim, grp) in table.items() if anim == 1 and grp is None}
    assert listed == animated, 'item_wire_packs.csv must list exactly the animated rows (%d listed, %d animated)' % (
        len(listed), len(animated))
    adjust_rows(rows, table)
    for r in rows:
        assert bool(r['otb_flags'] & ANIM) == (r['phases'] > 1), '%s: FLAG_ANIMATION exactly when animated' % r['key']
    return rows


def gear_rows(path=DEFAULT_TABLE, gear=DEFAULT_GEAR):
    """every icon with its game numbers: gear kind, fit, level, element, tier, use, classes, stats ([(items.xml key, value)],
    `wand` = (min, max, mana, element) for staffs) and xml_head (weaponType / slotType)"""
    with open(path, encoding='utf-8', newline='') as f:
        icons = {r['key']: r for r in csv.DictReader(f)}
    with open(gear, encoding='utf-8', newline='') as f:
        grows = list(csv.DictReader(f))
    assert [g['key'] for g in grows] == list(icons), 'item_packs_gear.csv must list the icons of item_packs.csv in order'
    out = []
    for g in grows:
        icon = icons[g['key']]
        r = {'key': g['key'], 'server_id': int(g['server_id']), 'name': icon['name'], 'icon': icon['kind'], 'kind': g['gear'],
             'level': int(g['level']), 'element': g['element'], 'tier': g['tier'], 'use': g['use'],
             'ex': {'fit': g['fit'], 'set': 'packs_' + g['element'] if g['element'] else ''}, 'classes': [], 'stats': [],
             'xml_head': []}
        assert r['server_id'] == int(icon['server_id']), g['key']
        assert r['tier'] in TIERS, '%s: tier %r' % (g['key'], r['tier'])
        assert 8 <= r['level'] <= 2500, '%s: level %d' % (g['key'], r['level'])
        if r['kind'] in GEAR_KINDS:
            k = r['kind']
            r['classes'] = STAFF_CLASSES if k == 'wand' else GS.classes_of(r)
            r['stats'] = GS.stats_of(r)
            if GS.weapon_type(k):
                r['xml_head'].append(('weaponType', GS.weapon_type(k)))
            if k in GS.SLOT:
                r['xml_head'].append(('slotType', GS.SLOT[k] if k != 'armor' else 'body'))
            if k in ('bow', 'crossbow') or r['ex']['fit'] == '2':
                r['xml_head'].append(('slotType', 'two-handed'))   # no ammoType: the launchers of the sets (archery step)
        elif r['use'].startswith('container:'):
            size = int(r['use'].split(':')[1])
            assert size in CONTAINER_WEIGHT, '%s: container size %d' % (g['key'], size)
            r['stats'] = [('containerSize', size)]
            r['xml_head'] = [('slotType', 'backpack')]
        else:
            assert r['kind'] in ('tool', 'light') and (r['use'] == 'decor' or r['use'].startswith('tool:')), g['key']
        out.append(r)
    return out


def weight(r):
    if r['kind'] in GEAR_KINDS:
        if r['kind'] == 'wand':
            return GS.WEIGHT['rod']
        return GS.weight_of(r)
    if r['use'].startswith('container:'):
        return CONTAINER_WEIGHT[int(r['use'].split(':')[1])]
    return KIND_WEIGHT[r['kind']]


def article(name, kind=None):
    last = name.split()[-1].lower()
    if last in PAIR_WORDS:
        return 'a pair of'
    return 'an' if name[0].lower() in 'aeiou' else 'a'


def xml_item(r):
    head = 'id="%d" article="%s" name="%s"' % (r['server_id'], article(r['name']), xml_escape(r['name']))
    attrs = [('weight', weight(r))] + r['xml_head'] + r['stats']
    body = ''.join('\t\t<attribute key="%s" value="%s" />\n' % (k, xml_escape(str(v))) for k, v in attrs)
    return '\t<item %s>\n%s\t</item>\n' % (head, body)


def patch_xml(text, rows):
    block = XML_BEGIN + XML_NOTE + ''.join(xml_item(r) for r in rows) + XML_END
    s = text.find(XML_BEGIN)
    if s >= 0:
        e = text.find(XML_END, s)
        if e < 0:
            raise SystemExit('items.xml: item packs start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    taken = {int(x) for x in re.findall(r'<item\s+id="(\d+)"', outside)}
    for r in rows:
        sid = r['server_id']
        if sid in taken or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the item packs block; nothing written' % sid)
    stock = {html.unescape(n).lower() for n in re.findall(r'<item\b[^>]*?\bname="([^"]*)"', outside)}
    clash = sorted({r['name'] for r in rows if r['name'].lower() in stock})
    if clash:
        raise SystemExit('items.xml: an item outside the block already has the name %s (gen_item_packs.py NAME_CLASH); nothing '
                         'written' % ', '.join(repr(n) for n in clash))
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: item packs block up to date (%d items)' % len(rows)
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: item packs block rewritten (%d items)' % len(rows)
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: item packs block added (%d items)' % len(rows)


def replace_block(text, block, root, ids, what):
    try:
        new, note = _replace_block(text, XML_BEGIN, XML_END, block, root, ids, what)
    except SystemExit as e:
        raise SystemExit(str(e).replace('fist weapon block', 'item packs block'))
    return new, note.replace('fist weapon block', 'item packs block')


def equip_rows(rows):
    return [r for r in rows if r['kind'] in GEAR_KINDS]


def patch_moves(text, rows):
    es = equip_rows(rows)
    block = XML_BEGIN + ''.join(GS.move_entries(r) for r in es) + XML_END
    return replace_block(text, block, '</movements>', [r['server_id'] for r in es], 'movements.xml')


def patch_weapons(text, rows):
    ws = GS.weapon_rows(equip_rows(rows))
    block = XML_BEGIN + ''.join(GS.weapon_entry(r) for r in ws) + XML_END
    return replace_block(text, block, '</weapons>', [r['server_id'] for r in ws], 'weapons.xml')


# ------------------------------------------------------------------------------------------------ Lua data
def lua_text(rows):
    L = ['-- The game numbers of the 535 item pack icons of client pair 100 (server/tools/install_item_packs.py --lua, from',
         '-- server/data/items/item_packs_gear.csv of tools/item_packs_gear.py). Generated; do not edit by hand. Read by',
         '-- data/lib/chaos_item_packs.lua (the pair 100 gate, the loot rows, the Cursed Chest pieces and the tools).',
         '-- pieces in id order: id, key, kind (gear kind, or container / tool / light), fit (H / M / C armour, 1 / 2 hands), level,',
         '-- element, tier (hunt, boss, chest, unique), use (container:N, tool:ACTION, decor), name, classes ({} = everyone), stats',
         '-- (the items.xml numbers; wandMin / wandMax / mana for staffs). The items exist only with the pair 100 client.',
         '', 'return {', '\tPAIR = 100,', '\tfirst = %d,' % (FIRST_CLIENT + SERVER_OFFSET),
         '\tlast = %d,' % (LAST_CLIENT + SERVER_OFFSET), '\tpieces = {']
    for r in rows:
        st = ', '.join('%s = %s' % (k, GS.lua_value(v)) for k, v in r['stats'])
        if r.get('wand'):
            st += (', ' if st else '') + 'wandMin = %d, wandMax = %d, mana = %d' % r['wand'][:3]
        L.append('\t\t{id = %d, key = "%s", kind = "%s", fit = "%s", level = %d, element = "%s", tier = "%s", use = "%s", name = "%s",'
                 % (r['server_id'], r['key'], r['kind'], r['ex']['fit'], r['level'], r['element'], r['tier'], r['use'],
                    r['name'].replace('"', '\\"')))
        L.append('\t\t\tclasses = {%s}, stats = {%s}},' % (', '.join('"%s"' % c for c in r['classes']), st))
    L += ['\t}', '}', '']
    return '\n'.join(L)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    opts = {'--table': DEFAULT_TABLE, '--wire': DEFAULT_WIRE, '--gear': DEFAULT_GEAR}
    for key in opts:
        if key in args:
            i = args.index(key)
            opts[key] = args[i + 1]
            del args[i:i + 2]
    if '--lua' in args:
        text = lua_text(gear_rows(opts['--table'], opts['--gear']))
        if '--check' in args:
            if not os.path.isfile(LUA_OUT) or open(LUA_OUT, encoding='utf-8').read() != text:
                print('%s is stale: run install_item_packs.py --lua' % LUA_OUT)
                return 1
            print('chaos_item_packs_gear.lua up to date')
            return 0
        open(LUA_OUT, 'w', encoding='utf-8', newline='').write(text)
        print('wrote', LUA_OUT)
        return 0
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    data_dir = args[0]
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_ITEM_PACKS, 'itempacks')
    print(why)
    if not ok:
        return 0
    rows = rows_of(opts['--table'], opts['--wire'])
    gear = gear_rows(opts['--table'], opts['--gear'])
    for r, g in zip(rows, gear):
        assert r['server_id'] == g['server_id'] and r['key'] == g['key']
    paths = {'otb': os.path.join(data_dir, 'items', 'items.otb'), 'xml': os.path.join(data_dir, 'items', 'items.xml'),
             'moves': os.path.join(data_dir, 'movements', 'movements.xml'),
             'weapons': os.path.join(data_dir, 'weapons', 'weapons.xml')}
    for key in ('otb', 'xml'):
        if not os.path.exists(paths[key]):
            print('items.otb / items.xml not found in', os.path.join(data_dir, 'items'))
            return 1
    for key in ('moves', 'weapons'):
        if not os.path.exists(paths[key]):
            print('not found:', paths[key])
            return 1
    raw = open(paths['otb'], 'rb').read()
    new, c = patch_otb(raw, rows)
    n = verify_otb(new, rows)
    print('items.otb: %d nodes added, %d updated; verified (%d item nodes)' % (c['new'], c['updated'], n))
    texts, news = {}, {}
    for key, fn in (('xml', patch_xml), ('moves', patch_moves), ('weapons', patch_weapons)):
        texts[key] = open(paths[key], encoding='utf-8', errors='surrogateescape').read()
        news[key], note = fn(texts[key], gear)
        print(note)
    if dry:
        print('dry run: nothing written')
        return 0
    if new != raw:
        if not os.path.exists(paths['otb'] + '.bak'):
            open(paths['otb'] + '.bak', 'wb').write(raw)
        open(paths['otb'], 'wb').write(new)
    for key in ('xml', 'moves', 'weapons'):
        if news[key] != texts[key]:
            open(paths[key], 'w', encoding='utf-8', errors='surrogateescape', newline='').write(news[key])
    return 0


if __name__ == '__main__':
    sys.exit(main())
