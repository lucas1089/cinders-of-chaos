#!/usr/bin/env python3
"""Maps the owner drew, joined to the campaign world (O1145; server/README.md "Sent maps (O1145)").

usage: python3 -I server/tools/world_extras.py check [DIR]            every sent map of the folder keeps the rules (CI)
       python3 -I server/tools/world_extras.py audit WORLD_DIR SERVER   the built world against the server's own item tables:
                                                                      the refusals `install_world.py` would give (World release)

A sent map is a folder of server/tools/areaplan/world/extras/ written by the Forge (Mapa > Enviar mapa):
  <id>/<id>.json      schema chaos-extra-map/1: id, name, name_en, world, city, level, slot, offset, entry, exit, houses, spawns,
                      tiles, sha256 of the packed map; mechs, when it has any (map_mechs.py, O1147)
  <id>/<id>.otbm.xz   the tiles, at the owner's own coordinates
world_gen.py joins them to a campaign world after it is written and audited (`join`): each map goes to its slot, a square of 1024 x 1024
of a region nothing else uses, with a portal in the city, a sign beside it, and a portal back at the arrival. places.json keeps the slot, the
offset and the house numbers of every map ever sent: a house and an item on the floor stay where they are when the map is sent again, and a
map or a house taken out never leaves its place to another. Nothing of the campaign moves.
Python 3 standard library; `audit` needs numpy. Test: world_extras_test.py.
"""
import hashlib
import json
import lzma
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'forge'))

from core.otbm_edit import OtbmDoc, OtbmError, item_id, node, read_spawns, write_spawns, write_tile, N_AREA  # noqa: E402
import map_mechs as MM  # noqa: E402
from install_world import SENT_HOUSES, SENT_LOOK as LOOK, SENT_REGION, in_sent  # noqa: E402

SCHEMA = 'chaos-extra-map/1'
FOLDER = os.path.join(HERE, 'areaplan', 'world', 'extras')
PLACES = 'places.json'               # beside the maps' folders: the slot, the offset and the house numbers each map ever had
SPECS = os.path.join(HERE, 'areaplan', 'world', 'examples')
ID = re.compile(r'[a-z0-9][a-z0-9_-]{1,39}')
SIDE = 1024                         # a slot; a multiple of 256, the OTBM area
ORIGIN = SENT_REGION[:2]            # the region of the sent maps: 8 x 8 slots east of the campaign (it ends at x 44662)
COLS = ROWS = SENT_REGION[2] // SIDE
HOUSE_BASE, HOUSES = SENT_HOUSES, 200      # house ids of slot n: 5000 + 200 n .. (the campaign counts from 1)
MAX_XZ = 8 * 1024 * 1024
MAX_TILES = 600_000
PORTAL = 1387                       # the magic forcefield, hunt_teleports_config.lua items.portal
SIGN = 1438                         # world_continent.py ACT_SIGN


class ExtraError(ValueError):
    pass


def slot_origin(slot):
    return ORIGIN[0] + (slot % COLS) * SIDE, ORIGIN[1] + (slot // COLS) * SIDE


def box_of(tiles):
    xs, ys = [p[0] for p in tiles], [p[1] for p in tiles]
    return min(xs), min(ys), max(xs), max(ys)


def offset_for(box, slot):
    """what is added to the owner's x and y: the map in the middle of its slot"""
    ox, oy = slot_origin(slot)
    return [ox + (SIDE - (box[2] - box[0] + 1)) // 2 - box[0], oy + (SIDE - (box[3] - box[1] + 1)) // 2 - box[1]]


def fits(box, offset, slot):
    """the moved map lies inside its slot, 8 tiles off its edges"""
    ox, oy = slot_origin(slot)
    return (ox + 8 <= box[0] + offset[0] and box[2] + offset[0] < ox + SIDE - 8
            and oy + 8 <= box[1] + offset[1] and box[3] + offset[1] < oy + SIDE - 8)


def walk_items(items):
    """every item, the contents of containers too"""
    todo = list(items)
    while todo:
        it = todo.pop()
        yield it
        if isinstance(it, dict):
            todo += it.get('c') or []


# ------------------------------------------------------------------------------------------------ the rules
def content_errors(tiles, spawns, houses, entry, back, mechs=(), level=1):
    """[(text, position or None)]: what stops a map, read from its own files only"""
    out = []
    say = lambda text, pos=None: out.append((text, list(pos) if pos else None))
    if not tiles:
        return [('O mapa está vazio.', None)]
    b = box_of(tiles)
    if b[2] - b[0] >= SIDE - 40 or b[3] - b[1] >= SIDE - 40:
        say('O mapa tem %d x %d. O limite é %d x %d.' % (b[2] - b[0] + 1, b[3] - b[1] + 1, SIDE - 40, SIDE - 40))
    if len(tiles) > MAX_TILES:
        say('O mapa tem %d tiles. O limite é %d.' % (len(tiles), MAX_TILES))
    known = {h['id'] for h in houses}
    lost, seen = set(), {}
    for p, (_flags, house, items) in tiles.items():
        if house:
            seen[house] = seen.get(house, 0) + 1
            if house not in known:
                lost.add(house)
        for it in walk_items(items):
            if not isinstance(it, dict):
                continue
            if it.get('to') and tuple(it['to']) not in tiles:
                say('Teleporte para fora do mapa.', p)
            if it.get('a') or it.get('u'):
                say('Item com action id ou unique id: o servidor não tem essa ação.', p)
            if it.get('r'):
                say('Item com um dado que o servidor não conhece.', p)
    if lost:
        say('Tiles de casa sem cadastro: casa %s.' % ', '.join(map(str, sorted(lost)[:8])))
    if len(houses) > HOUSES:
        say('O mapa tem %d casas. O limite é %d.' % (len(houses), HOUSES))
    if len(known) != len(houses):
        say('Duas casas com o mesmo número.')
    for h in houses:
        if not str(h.get('name') or '').strip():
            say('Casa %d sem nome.' % h['id'], h['entry'])
        elif not str(h['name']).isprintable():
            say('Casa %d com um caractere que o arquivo de casas não aceita no nome.' % h['id'], h['entry'])
        if not seen.get(h['id']):
            say('Casa %d sem nenhum tile.' % h['id'], h['entry'])
        if tuple(h['entry']) not in tiles:
            say('A entrada da casa %d não está no mapa.' % h['id'], h['entry'])
    for s in spawns:
        for m in s['m']:
            at = (s['x'] + m[1], s['y'] + m[2], s['z'])
            if at not in tiles:
                say('%s fora do mapa.' % m[0], at)
    for pos, what in ((entry, 'A chegada'), (back, 'O portal de volta')):
        t = tiles.get(tuple(pos or ()))
        if not t or not t[2]:
            say('%s não está em um tile com chão.' % what, pos)
        elif t[1]:
            say('%s está dentro de uma casa.' % what, pos)
    if entry and back and tuple(entry) == tuple(back):
        say('A chegada e o portal de volta estão no mesmo tile.', entry)
    return out + MM.errors(list(mechs), tiles, level)


def cities_of(world):
    """[{id, name}] of a campaign spec, in its order"""
    with open(os.path.join(SPECS, world + '.json'), encoding='utf-8') as f:
        spec = json.load(f)
    return [dict(id=a['city']['id'], name=a['city']['name']) for cont in spec['campaign']['continents'] for a in cont['acts'] if a.get('city')]


def load(folder):
    """a sent map: (manifest, tiles). Refuses one that is not what its manifest says"""
    eid = os.path.basename(os.path.normpath(folder))
    if not ID.fullmatch(eid):
        raise ExtraError('%s: o nome da pasta usa letras minúsculas, números, _ e -' % eid)
    try:
        with open(os.path.join(folder, eid + '.json'), encoding='utf-8') as f:
            man = json.load(f)
        with open(os.path.join(folder, eid + '.otbm.xz'), 'rb') as f:
            packed = f.read(MAX_XZ + 1)
    except (OSError, ValueError) as e:
        raise ExtraError('%s: %s' % (eid, e))
    if man.get('schema') != SCHEMA or man.get('id') != eid:
        raise ExtraError('%s: o arquivo não é de um mapa enviado com esse nome' % eid)
    if len(packed) > MAX_XZ:
        raise ExtraError('%s: o mapa passa de %d MB' % (eid, MAX_XZ >> 20))
    if hashlib.sha256(packed).hexdigest() != man.get('sha256'):
        raise ExtraError('%s: o mapa mudou depois de enviado' % eid)
    try:
        un = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=256 << 20)
        raw = un.decompress(packed, max_length=256 << 20)
        if not un.eof:
            raise ExtraError('%s: o mapa aberto passa de 256 MB' % eid)
        tiles = dict(OtbmDoc(raw).tiles())
    except (lzma.LZMAError, OtbmError) as e:
        raise ExtraError('%s: %s' % (eid, e))
    return man, tiles


def errors_of(man, tiles):
    eid, out = man['id'], []
    if not isinstance(man.get('slot'), int) or not 0 <= man['slot'] < COLS * ROWS:
        return ['%s: lugar %r fora da região' % (eid, man.get('slot'))]
    off = man.get('offset')
    if tiles and not (isinstance(off, list) and len(off) == 2 and all(isinstance(v, int) for v in off) and fits(box_of(tiles), off, man['slot'])):
        out.append('%s: a posição não é a do lugar %d' % (eid, man['slot']))
    nums = [h.get('n') for h in man['houses']]
    if any(not isinstance(n, int) or not 0 <= n < HOUSES for n in nums) or len(set(nums)) != len(nums):
        out.append('%s: os números das casas no mundo estão errados' % eid)
    lv = man.get('level')
    if not (isinstance(lv, list) and len(lv) == 2 and all(isinstance(v, int) for v in lv) and 1 <= lv[0] <= lv[1] <= 2500):
        out.append('%s: nível %r' % (eid, lv))
    low = lv[0] if isinstance(lv, list) and lv and isinstance(lv[0], int) else 1
    for k in ('name', 'name_en'):
        if not isinstance(man.get(k), str) or not 3 <= len(man[k].strip()) <= 40 or not man[k].isprintable():
            out.append('%s: %s de 3 a 40 letras' % (eid, k))
    try:
        if man.get('city') not in [c['id'] for c in cities_of(str(man.get('world')))]:
            out.append('%s: a cidade %r não está no mundo %s' % (eid, man.get('city'), man.get('world')))
    except (OSError, KeyError):
        out.append('%s: não há o mundo %r' % (eid, man.get('world')))
    out += ['%s: %s %s' % (eid, t, ','.join(map(str, p)) if p else '') for t, p in
            content_errors(tiles, man['spawns'], man['houses'], man.get('entry'), man.get('exit'), man.get('mechs') or (), low)]
    return out


def folders(root=None):
    root = root or FOLDER
    return [os.path.join(root, n) for n in sorted(os.listdir(root)) if os.path.isdir(os.path.join(root, n))] if os.path.isdir(root) else []


def read_places(root=None):
    """{map: {slot, offset, next, houses {id in the editor: [number, name, entry]}}} of every map ever sent, the ones taken out too: the database keeps
    the owner of a house by its id and the items in it by their place, so neither may ever pass to another house (O1168)"""
    try:
        with open(os.path.join(root or FOLDER, PLACES), encoding='utf-8') as f:
            rows = json.load(f)
        if not all(isinstance(r['slot'], int) and isinstance(r['next'], int) and len(r['offset']) == 2 and isinstance(r['houses'], dict) for r in rows.values()):
            raise ValueError('a row is not whole')
        return rows
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise ExtraError('%s: %s' % (PLACES, e))


def places_errors(man, places):
    """the map is where the list of places says"""
    p = places.get(man['id'])
    if not p:
        return ['%s: falta em %s. Envie o mapa de novo.' % (man['id'], PLACES)]
    same = {str(h['id']): h.get('n') for h in man['houses']} == {k: v[0] for k, v in p['houses'].items()}
    return [] if (p['slot'], p['offset']) == (man.get('slot'), man.get('offset')) and same else ['%s: não está no lugar que %s guarda' % (man['id'], PLACES)]


def load_all(world=None, root=None):
    """every sent map (of one world), checked. ExtraError with every fault"""
    out, errs, slots, places = [], [], {}, read_places(root)
    given = [p['slot'] for p in places.values()]
    if len(set(given)) != len(given):
        errs.append('%s dá o mesmo lugar a dois mapas' % PLACES)
    for f in folders(root):
        try:
            man, tiles = load(f)
        except ExtraError as e:
            errs.append(str(e))
            continue
        errs += errors_of(man, tiles) or places_errors(man, places)
        if man.get('slot') in slots:
            errs.append('%s e %s usam o mesmo lugar %s' % (slots[man['slot']], man['id'], man['slot']))
        slots[man.get('slot')] = man['id']
        if world in (None, man.get('world')):
            out.append((man, tiles))
    if errs:
        raise ExtraError('\n'.join(errs))
    return out


# ------------------------------------------------------------------------------------------------ joining
def moved_tiles(man, tiles, back_to=None):
    """{position in the world: tile}: moved to the slot, house ids and teleports with it, the portal back on the exit tile"""
    dx, dy = man['offset']
    ids = {h['id']: HOUSE_BASE + HOUSES * man['slot'] + h['n'] for h in man['houses']}

    def item(it):
        if not isinstance(it, dict):
            return it
        it = dict(it)
        if it.get('to'):
            it['to'] = [it['to'][0] + dx, it['to'][1] + dy, it['to'][2]]
        if it.get('c'):
            it['c'] = [item(c) for c in it['c']]
        return it
    out = {}
    for (x, y, z), (flags, house, items) in tiles.items():
        out[(x + dx, y + dy, z)] = [flags, ids.get(house, 0), [item(i) for i in items]]
    if back_to:
        e = man['exit']
        out[(e[0] + dx, e[1] + dy, e[2])][2].append({'i': PORTAL, 'to': list(back_to)})
    return out, ids


def area_nodes(tiles):
    groups = {}
    for p in tiles:
        groups.setdefault((p[2], p[1] & 0xFF00, p[0] & 0xFF00), []).append(p)
    return b''.join(node(N_AREA, struct.pack('<HHB', k[2], k[1], k[0]),
                         b''.join(write_tile(p, tiles[p]) for p in sorted(groups[k], key=lambda p: (p[1], p[0])))) for k in sorted(groups))


def portal_spot(world, city, taken):
    """a tile for the portal of a sent map: walked from the city's arrival, everything round it open, clear of the other portals"""
    import world_campaign as WC
    import world_gen as WG
    walk, tiles, start = world['walk'], world['tiles'], tuple(city['landing'])
    busy = [tuple(p['at']) for p in city['tp_portals']] + list(taken) + [start, tuple(city['temple'])]
    # O1216: nor on the city's objects: the strips of the roulettes are open floor and may lie round the arrival
    cam = world.get('campaign') or {}
    busy += sorted(WC.object_tiles(cam.get('objects') or ()))
    # nor on the square with the bays of the tables, the portals and the roulettes
    square = next((WC.square_tiles(a['res']) for a in world['areas'] if a['id'] == city.get('area')), set())
    seen, line = {start}, [start]
    for t in line:
        clear = all(max(abs(t[0] - b[0]), abs(t[1] - b[1])) > 2 for b in busy if b[2] == t[2])
        if clear and t not in square and all((t[0] + i, t[1] + j, t[2]) in walk and WG.plain(tiles, (t[0] + i, t[1] + j, t[2]))
                         and (t[0] + i, t[1] + j, t[2]) not in world['house_of'] for i in (-1, 0, 1) for j in (-1, 0, 1)):
            return t
        for i, j in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            n = (t[0] + i, t[1] + j, t[2])
            if n in walk and n not in seen and max(abs(n[0] - start[0]), abs(n[1] - start[1])) <= 60:
                seen.add(n)
                line.append(n)
    raise ExtraError('%s não tem lugar livre para mais um portal' % city['name'])


def join(world, paths, root=None, log=print):
    """the sent maps of a campaign world put into the files world_gen.py wrote -> how many"""
    import world_gen as WG
    wid = world['spec']['id']
    extras = load_all(wid, root)
    if not extras:
        return 0
    cities = {c['id']: c for rec in world['conts'] for c in rec['cities']}
    if any(in_sent(p[0], p[1]) for p in world['tiles']):
        raise ExtraError('o mundo %s cresceu para dentro da região dos mapas enviados' % wid)
    if world['houses'] and max(h['id'] for h in world['houses']) >= HOUSE_BASE:
        raise ExtraError('o mundo %s usa os números de casa dos mapas enviados' % wid)
    taken, areas, spawns, houses, rows = [], [], [], [], []
    for man, tiles in extras:
        city = cities[man['city']]
        at = portal_spot(world, city, taken)
        taken.append(at)
        dx, dy = man['offset']
        entry = (man['entry'][0] + dx, man['entry'][1] + dy, man['entry'][2])
        world['tiles'][at]['items'].append((PORTAL, {'tele': entry}))
        lv = '%d-%d' % tuple(man['level'])
        world['tiles'][(at[0] + 1, at[1] - 1, at[2])]['items'].append(
            (SIGN, {'text': '%s\nNível %s\n\n%s\nLevel %s' % (man['name'], lv, man['name_en'], lv)}))
        moved, ids = moved_tiles(man, tiles, (at[0], at[1] + 1, at[2]))
        areas.append(area_nodes(moved))
        spawns += [dict(s, x=s['x'] + dx, y=s['y'] + dy) for s in man['spawns']]
        size = {}
        for t in moved.values():
            size[t[1]] = size.get(t[1], 0) + 1
        houses += [dict(id=ids[h['id']], name=h['name'], entry=(h['entry'][0] + dx, h['entry'][1] + dy, h['entry'][2]), rent=h['rent'],
                        town=city['town'], size=size[ids[h['id']]]) for h in sorted(man['houses'], key=lambda h: h['id'])]
        rows.append(dict(id=man['id'], name=man['name'], city=man['city'], level=man['level'], slot=man['slot'], portal=list(at), entry=list(entry),
                         tiles=len(moved), houses=len(ids), monsters=sum(len(s['m']) for s in man['spawns'])))
        if man.get('mechs'):
            rows[-1]['mechs'] = MM.moved(man['mechs'], dx, dy)
        log('sent map %s: %d tiles, %d houses, %d monsters, portal in %s at %d,%d,%d' % (
            man['id'], len(moved), len(ids), rows[-1]['monsters'], city['name'], *at))
    spawn_name, house_name = os.path.basename(paths['spawn']), os.path.basename(paths['house'])
    args = (world['towns'], 'Cinders of Chaos generated world: %s (seed %d)' % (world['spec']['name'], world['spec']['_seed']), spawn_name, house_name)
    data, empty = WG.world_otbm(world['tiles'], world['house_of'], world['doors'], *args), WG.world_otbm({}, {}, {}, *args)
    tail = empty[empty.index(b'\xfe' + bytes([WG.T_TOWNS])):]
    if not data.endswith(tail):
        raise ExtraError('o arquivo do mundo não termina na lista de cidades')
    with open(paths['otbm'], 'wb') as f:
        f.write(data[:-len(tail)])
        f.writelines(areas)
        f.write(tail)
    for path, close, add in ((paths['spawn'], '</spawns>', '\n'.join(write_spawns(spawns).decode('utf-8').splitlines()[2:-1])),
                             (paths['house'], '</houses>', '\n'.join(WG.house_xml(houses).splitlines()[2:-1]))):
        with open(path, encoding='utf-8') as f:
            text = f.read()
        cut = text.rindex(close)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text[:cut] + (add + '\n' if add else '') + text[cut:])
    with open(paths['manifest'], encoding='utf-8') as f:
        man = json.load(f)
    man['extras'] = rows
    with open(paths['manifest'], 'w', encoding='utf-8') as f:
        f.write(json.dumps(man, indent=1, sort_keys=True) + '\n')
    return len(rows)


# ------------------------------------------------------------------------------------------------ packing (the Forge)
def free_slot(eid, places):
    """the slot a map already has, else the first one no map ever had"""
    if eid in places:
        return places[eid]['slot']
    taken = {p['slot'] for p in places.values()}
    for n in range(COLS * ROWS):
        if n not in taken:
            return n
    raise ExtraError('Os %d lugares já foram usados.' % (COLS * ROWS))


def place_of(eid, tiles, houses, root=None):
    """the row of the map in places.json. A map sent again stays where it is and each house keeps its number; the number of a house that is gone is not
    given again. The editor may give a new house the id of a deleted one: it is the same house when the name, the entry or a tile is the same"""
    places = read_places(root)
    slot, old, box = free_slot(eid, places), places.get(eid), box_of(tiles)
    if old and fits(box, old['offset'], slot):
        offset = old['offset']
    elif old and old['houses']:
        raise ExtraError('O mapa cresceu para fora do lugar dele no mundo. Mudar de lugar perderia os itens guardados nas casas. '
                         'Deixe a parte nova menor, ou envie com outro nome curto.')
    else:
        offset = offset_for(box, slot)
    before, now = {}, {}
    if old and os.path.isdir(os.path.join(root or FOLDER, eid)):
        for p, t in load(os.path.join(root or FOLDER, eid))[1].items():
            if t[1]:
                before.setdefault(str(t[1]), set()).add(p)
    for p, t in tiles.items():
        if t[1]:
            now.setdefault(str(t[1]), set()).add(p)
    nxt, rows = old['next'] if old else 0, {}
    for h in sorted(houses, key=lambda h: h['id']):
        key, name, entry = str(h['id']), h['name'], list(h['entry'])
        was = old['houses'].get(key) if old else None
        if was and (was[1] == name or was[2] == entry or before.get(key, set()) & now.get(key, set())):
            rows[key] = [was[0], name, entry]
        else:
            rows[key], nxt = [nxt, name, entry], nxt + 1
    if nxt > HOUSES:
        raise ExtraError('Este mapa já teve %d casas, contando as apagadas. O limite é %d.' % (nxt, HOUSES))
    return dict(slot=slot, offset=offset, next=nxt, houses=rows)


def pack(eid, name, name_en, city, level, tiles, spawns, houses, entry, back, world='campaign_world', root=None, mechs=()):
    """{file name: bytes} of a sent map, for save()"""
    if not ID.fullmatch(eid or ''):
        raise ExtraError('O nome curto usa de 2 a 40 letras minúsculas, números, _ e -.')
    if not tiles:
        raise ExtraError('O mapa está vazio.')
    place = place_of(eid, tiles, houses, root)
    doc = OtbmDoc(None, 65000, 65000, name=eid)
    doc.edits = dict(tiles)
    packed = lzma.compress(doc.to_bytes(), format=lzma.FORMAT_XZ, preset=6)
    if len(packed) > MAX_XZ:
        raise ExtraError('O mapa compactado passa de %d MB.' % (MAX_XZ >> 20))
    man = dict(schema=SCHEMA, id=eid, name=name.strip(), name_en=name_en.strip(), world=world, city=city, level=[int(v) for v in level],
               slot=place['slot'], offset=place['offset'], entry=list(entry), exit=list(back),
               houses=[dict(id=h['id'], name=h['name'], entry=list(h['entry']), rent=int(h.get('rent') or 0), n=place['houses'][str(h['id'])][0]) for h in houses],
               spawns=read_spawns(write_spawns(spawns)), tiles=len(tiles), sha256=hashlib.sha256(packed).hexdigest())
    if mechs:
        man['mechs'] = list(mechs)
    errs = errors_of(man, tiles)
    if errs:
        raise ExtraError('\n'.join(errs[:20]))
    return {eid + '.json': (json.dumps(man, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8'), eid + '.otbm.xz': packed}


def save(eid, files, root=None):
    """the files of pack() in their folder, and the place of the map in places.json"""
    root = root or FOLDER
    man, places = json.loads(files[eid + '.json']), read_places(root)
    mine = {str(h['id']): [h['n'], h['name'], h['entry']] for h in man['houses']}
    used = [v[0] + 1 for v in mine.values()] + [places.get(eid, {}).get('next', 0)]
    places[eid] = dict(slot=man['slot'], offset=man['offset'], next=max(used), houses=mine)
    os.makedirs(os.path.join(root, eid), exist_ok=True)
    text = json.dumps(places, ensure_ascii=False, sort_keys=True, indent=1) + '\n'
    for path, raw in [(os.path.join(root, PLACES), text.encode('utf-8'))] + [(os.path.join(root, eid, n), b) for n, b in files.items()]:
        with open(path + '.tmp', 'wb') as f:
            f.write(raw)
        os.replace(path + '.tmp', path)


# ------------------------------------------------------------------------------------------------ command line
def item_names(tiles):
    return {item_id(i) for t in tiles.values() for i in walk_items(t[2])}


def main(argv):
    if argv[:1] == ['check'] and len(argv) <= 2:
        try:
            rows = load_all(root=argv[1] if len(argv) == 2 else None)
        except ExtraError as e:
            print('ERROR ' + str(e).replace('\n', '\nERROR '))
            return 1
        for man, tiles in rows:
            print('%s: %d tiles, slot %d, %s, level %d-%d' % (man['id'], len(tiles), man['slot'], man['city'], *man['level']))
        print('sent maps: ok (%d)' % len(rows))
        return 0
    if argv[:1] == ['audit'] and len(argv) == 3:
        import install_world as IW
        try:
            world = IW.find_world(argv[1])
        except IW.WorldError as e:
            print('ERROR %s' % e)
            return 1
        bad, keys = IW.check_map(world)
        bad += ['%d tiles in the instance grid %s' % (n, name) for name, n, _b in IW.grid_overlap(keys)]
        found, used = IW.run_audits(argv[2], world, print)
        if not used:
            print('ERROR no data/items/items.otb in %s' % argv[2])
            return 1
        bad += ['audit %s: %d finding(s)' % kv for kv in sorted(found.items())]
        print('\n'.join('ERROR ' + b for b in bad) or 'world audit: ok')
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
