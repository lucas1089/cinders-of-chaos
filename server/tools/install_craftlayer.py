#!/usr/bin/env python3
"""Install the essences and socket runes of the deterministic crafting layer into a base server (O870; README
"Deterministic crafting (O870)").

usage: python3 -I install_craftlayer.py DATA_DIR [--dry-run]

Everything is read from server/data/lib/chaos_craftlayer_config.lua, the file the Lua side uses (craftcube_core.lua,
chaos_gems.lua): `firstEssence`, `essences.tiers` (names), `essences.families` (key, name, sourceId), `firstRune`,
`runes.list` (key, name, sourceId, effect, value); a family has `sourceIds`, one per tier. Essence id = firstEssence +
(family - 1) x tiers + (tier - 1), rune id = firstRune + (rune - 1): 60001..60024 and 60031..60038.

0. The sources are checked first: no source may be one another system already copies (a sourceId / sourceIds field of the
   Lua under server/data or the install tools), and no source's stock look (its client id in this items.otb) may be one
   another system already shows (a clientId / clientIdHigh / oldClientId / stockClientId / stockLook / stock / look field).
   A clash stops the script; nothing is written (source_clashes, held by install_craftlayer_test.py on the repository).
1. data/items/items.otb: per item a copy of the stock node `sourceId` with the new server id. The client id stays the
   stock one (full-size stock crystals, gems, vials and orbs for the essences; stones, glyphs and emblems for the runes),
   so the client needs no new sprite. The stock node's
   stackable flag is KEPT: the client reads the count byte by the stock look's own flags, so a copy must agree with it.
   The nodes are appended at the end of the root; a node already there with the same bytes is left alone, one with other
   bytes (a changed config) is replaced, a node of ours on one of the first looks (OLD_LOOKS: the tiny stock gems and the
   spell rune sprites of the first version) moves to the new look, a server id that belongs to any other client id stops
   the script (nothing is written). A source node that is missing skips that item with a warning (the Lua side never drops an id without its
   node: craftcube_core.lua K.installed). items.otb.bak keeps the original the first time; the written file is parsed
   again and the nodes checked.
2. data/items/items.xml: the entries (article, name, plural, description, weight) between two marker comments before
   </items>, rewritten when the config changed. An id that already has an entry outside the block stops the script.

Idempotent: a second run changes nothing.
"""
import os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from install_gems import scan, escape, attr, xml_escape, START, END, A_SERVERID, FLAG_STACKABLE, FLAG_PICKUPABLE, FLAG_MOVEABLE, FLAG_USEABLE  # noqa: E402

SERVER = os.path.dirname(HERE)
CONFIG = os.path.join(SERVER, 'data', 'lib', 'chaos_craftlayer_config.lua')
XML_BEGIN = '\t<!-- Chaos crafting layer: essences and socket runes (server/tools/install_craftlayer.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos crafting layer -->\n'

EFFECT_TEXT = {
    'maxhealth': 'Maximum Health +%d', 'maxmana': 'Maximum Mana +%d', 'movespeed': 'Movement Speed +%d',
    'res_fire': 'Fire Resistance +%d%%', 'res_ice': 'Ice Resistance +%d%%', 'res_energy': 'Energy Resistance +%d%%',
    'res_death': 'Death Resistance +%d%%', 'dmg_physical': 'Physical Damage +%d%%',
}


def _section(text, name):
    m = re.search(r'\n\t%s = \{(.*?)\n\t\}' % name, text, re.S)
    assert m, 'chaos_craftlayer_config.lua: no %s section' % name
    return m.group(1)


def _num(text, key):
    return int(re.search(r'\b%s\s*=\s*(\d+)' % key, text).group(1))


def read_config(path=CONFIG):
    """the items of the layer: [{key, id, sourceId, name, plural, description, weight, kind}]"""
    text = open(path, encoding='utf-8').read()
    first_ess, first_rune = _num(text, 'firstEssence'), _num(text, 'firstRune')
    ess = _section(text, 'essences')
    tiers = re.findall(r'\{name = "([^"]+)", rarity = (\d+), modTier = (\d+)', ess)
    families = re.findall(r'\{key = "(\w+)", name = "([^"]+)", sourceIds = \{([\d,\s]+)\}', ess)
    runes_text = _section(text, 'runes')
    runes = re.findall(r'\{key = "(\w+)", name = "([^"]+)", sourceId = (\d+), effect = "(\w+)", value = (\d+)\}', runes_text)
    assert len(tiers) >= 3 and len(families) >= 1 and len(runes) >= 1, 'chaos_craftlayer_config.lua: tiers, families or runes missing'
    out = []
    for fi, (fkey, fname, srcs) in enumerate(families):
        srcs = [int(x) for x in re.findall(r'\d+', srcs)]
        assert len(srcs) == len(tiers), 'chaos_craftlayer_config.lua: family %s needs one source per tier' % fkey
        for ti, (tname, rarity, mod_tier) in enumerate(tiers):
            rar = 'Rare' if int(rarity) >= 4 else 'Magic'
            out.append({'key': '%s_%d' % (fkey, ti + 1), 'kind': 'essence', 'id': first_ess + fi * len(tiers) + ti,
                        'sourceId': srcs[ti], 'name': '%s Essence of %s' % (tname, fname),
                        'plural': '%s Essences of %s' % (tname, fname), 'weight': 10,
                        'description': ('An essence of the Recipe Cube. In the cube with a piece of gear it makes the piece %s '
                                        'with a guaranteed %s modifier of tier %s at most (the item level caps it). Three '
                                        'of one kind make one of the next quality.' % (rar, fname, mod_tier))})
    for ri, (rkey, rname, src, effect, value) in enumerate(runes):
        effect_text = EFFECT_TEXT.get(effect, effect + ' +%d') % int(value)
        out.append({'key': 'rune_' + rkey, 'kind': 'rune', 'id': first_rune + ri, 'sourceId': int(src), 'name': rname,
                    'plural': re.sub(r'^Rune', 'Runes', rname), 'weight': 60,
                    'description': ('A socket rune: use it with a piece of gear that has a free socket. %s in every kind '
                                    'of gear. Socket runes do not combine.' % effect_text)})
    ids = [t['id'] for t in out]
    assert len(set(ids)) == len(ids), 'chaos_craftlayer_config.lua: item ids must differ'
    assert all(60001 <= i <= 60099 for i in ids), 'chaos_craftlayer_config.lua: ids outside 60001..60099'
    srcs = [t['sourceId'] for t in out]
    assert len(set(srcs)) == len(srcs), 'chaos_craftlayer_config.lua: every item needs its own source (its own look)'
    return out


# the fields by which another system names a stock node it copies (server ids) or a look it shows (client ids)
SOURCE_FIELD = re.compile(r'\bsourceIds?\s*[=:]\s*\{?\s*([\d,\s]+)')
LOOK_FIELD = re.compile(r'\b(?:clientId|clientid|clientIdHigh|oldClientId|stockClientId|stockLook|stock|look)\s*[=:]\s*(\d+)')


def foreign_sources(server_dir=SERVER):
    """({server id: file} copied by another system, {client id: file} shown by another system): every sourceId / sourceIds
    and clientId / clientIdHigh / oldClientId / stockClientId / stockLook / stock / look field of the Lua under data/ and the
    install tools, this layer's config and tools left out"""
    sids, cids = {}, {}
    files = []
    for dp, _dn, fn in os.walk(os.path.join(server_dir, 'data')):
        files += [os.path.join(dp, f) for f in fn if f.endswith('.lua') and f != 'chaos_craftlayer_config.lua']
    tools = os.path.join(server_dir, 'tools')
    files += [os.path.join(tools, f) for f in os.listdir(tools)
              if f.endswith('.py') and not f.endswith('_test.py') and not f.startswith('install_craftlayer')]
    for p in sorted(files):
        try:
            text = open(p, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        rel = os.path.relpath(p, server_dir)
        for m in SOURCE_FIELD.finditer(text):
            for n in re.findall(r'\d+', m.group(1)):
                sids.setdefault(int(n), rel)
        for m in LOOK_FIELD.finditer(text):
            cids.setdefault(int(m.group(1)), rel)
    return sids, cids


def source_clashes(items, kids=None, server_dir=SERVER):
    """lines naming each source that another system already copies, or whose stock look (client id, from `kids`, the
    scanned items.otb) another system already shows; empty when every source is free"""
    sids, cids = foreign_sources(server_dir)
    by_sid = {k[2]: k for k in (kids or [])}
    out = []
    for cfg in items:
        if cfg['sourceId'] in sids:
            out.append('%s: source %d is already a source in %s' % (cfg['name'], cfg['sourceId'], sids[cfg['sourceId']]))
        k = by_sid.get(cfg['sourceId'])
        if k is not None and k[3] in cids:
            out.append('%s: look %d (source %d) is already shown by %s' % (cfg['name'], k[3], cfg['sourceId'], cids[k[3]]))
    return out


# the looks of the first O870 sources (tiny stock gems, stock spell rune sprites): a node of ours that still carries one is
# replaced by the new source's copy, any other client id at one of our ids stops the script
OLD_LOOKS = {675, 676, 677, 678, 3037, 3039, 3152, 3177, 3156, 3188, 3158, 3164, 3203, 3197}


def node(stock, cfg):
    """a copy of the stock node (group, flags, every attribute) with the new server id; the stackable flag is the stock one"""
    _s, _e, _sid, _cid, group, flags, attrs = stock
    flags |= FLAG_PICKUPABLE | FLAG_MOVEABLE
    if cfg['kind'] == 'rune':
        flags |= FLAG_USEABLE  # used with a piece of gear (gems.lua)
    body = struct.pack('<I', flags)
    for k, v in attrs:
        if k == A_SERVERID:
            v = struct.pack('<H', cfg['id'])
        body += attr(k, v)
    return bytes([START]) + escape(bytes([group])) + escape(body) + bytes([END])


def patch_otb(data, items):
    """returns the new bytes, notes, {key: (node bytes, client id)} of the items written, the items skipped"""
    notes, wanted, skipped = [], {}, []
    out = bytes(data)
    for cfg in items:
        kids, root_end = scan(out)
        by_sid = {k[2]: k for k in kids}
        stock = by_sid.get(cfg['sourceId'])
        if stock is None:
            notes.append('WARNING: items.otb: no stock node %d (source of %s %d); the item is skipped and never drops'
                         % (cfg['sourceId'], cfg['name'], cfg['id']))
            skipped.append(cfg['id'])
            continue
        want = node(stock, cfg)
        k = by_sid.get(cfg['id'])
        buf = bytearray(out)
        if k is None:
            buf[root_end:root_end] = want
            notes.append('items.otb: %s node added (server id %d, client id %d)' % (cfg['name'], cfg['id'], stock[3]))
        elif k[3] != stock[3] and k[3] in OLD_LOOKS:
            buf[k[0]:k[1]] = want
            notes.append('items.otb: %s node moved from the old look %d to %d' % (cfg['name'], k[3], stock[3]))
        elif k[3] != stock[3]:
            raise SystemExit('items.otb: server id %d already belongs to client id %s, not %d; nothing written'
                             % (cfg['id'], k[3], stock[3]))
        elif out[k[0]:k[1]] != want:
            buf[k[0]:k[1]] = want
            notes.append('items.otb: %s node updated' % cfg['name'])
        else:
            notes.append('items.otb: %s node present' % cfg['name'])
        out = bytes(buf)
        wanted[cfg['key']] = (want, stock[3], bool(stock[5] & FLAG_STACKABLE))
    return out, notes, wanted, skipped


def verify_otb(data, items, wanted):
    kids, _ = scan(data)
    by_sid = {k[2]: k for k in kids}
    for cfg in items:
        if cfg['key'] not in wanted:
            continue
        want, cid, stackable = wanted[cfg['key']]
        k = by_sid.get(cfg['id'])
        assert k and k[3] == cid, '%s node %d' % (cfg['name'], cfg['id'])
        assert bool(k[5] & FLAG_STACKABLE) == stackable, '%s keeps the stock stackable flag' % cfg['name']
        assert data[k[0]:k[1]] == want, '%s node bytes' % cfg['name']
    sids = [k[2] for k in kids]
    assert len(sids) == len(set(sids)), 'duplicate server ids in items.otb'
    return len(kids)


def xml_block(items):
    body = ''
    for cfg in items:
        body += ('\t<item id="%d" article="a" name="%s" plural="%s">\n'
                 '\t\t<attribute key="description" value="%s" />\n'
                 '\t\t<attribute key="weight" value="%d" />\n'
                 '\t</item>\n' % (cfg['id'], xml_escape(cfg['name']), xml_escape(cfg['plural']),
                                  xml_escape(cfg['description']), cfg['weight']))
    return XML_BEGIN + body + XML_END


def patch_xml(text, items):
    block = xml_block(items)
    s = text.find(XML_BEGIN)
    if s >= 0:
        e = text.find(XML_END, s)
        if e < 0:
            raise SystemExit('items.xml: crafting layer start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    for cfg in items:
        sid = cfg['id']
        if re.search(r'<item\s+id="%d"' % sid, outside) or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the crafting layer block; nothing written' % sid)
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: crafting layer block up to date'
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: crafting layer block rewritten'
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: crafting layer block added (%d items)' % len(items)


def run(data_dir, dry=False, items=None):
    items = items or read_config()
    otb = os.path.join(data_dir, 'items', 'items.otb')
    xml = os.path.join(data_dir, 'items', 'items.xml')
    if not os.path.exists(otb) or not os.path.exists(xml):
        print('items.otb / items.xml not found in', os.path.join(data_dir, 'items'))
        return 1
    raw = open(otb, 'rb').read()
    clashes = source_clashes(items, scan(raw)[0])
    if clashes:
        for line in clashes:
            print('items.otb: ' + line)
        raise SystemExit('items.otb: a crafting layer source is taken by another system; nothing written')
    new, notes, wanted, skipped = patch_otb(raw, items)
    n = verify_otb(new, items, wanted)
    for note in notes:
        print(note)
    print('items.otb: verified (%d item nodes; crafting layer %d items, %d skipped)' % (n, len(wanted), len(skipped)))
    kept = [t for t in items if t['id'] not in skipped]
    text = open(xml, encoding='utf-8', errors='surrogateescape').read()
    new_text, xnote = patch_xml(text, kept)
    print(xnote)
    if dry:
        print('dry run: nothing written')
        return 0
    if new != raw:
        if not os.path.exists(otb + '.bak'):
            open(otb + '.bak', 'wb').write(raw)
        open(otb, 'wb').write(new)
    if new_text != text:
        open(xml, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new_text)
    return 0


def main():
    args = sys.argv[1:]
    dry = '--dry-run' in args
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    return run(args[0], dry)


if __name__ == '__main__':
    sys.exit(main())
