#!/usr/bin/env python3
"""Mechanisms of a map sent from the Forge (O1147; server/README.md "Mechanisms of a sent map (O1147)"): what one may be, the refusals, the move
to the map's place in the world, and the Lua file the server reads (data/lib/chaos_map_mechs.lua, written by install_world.py).

Used by world_extras.py (CI, World release), tools/forge/core/send_map.py (the Forge) and install_world.py (the VPS). Standard library only.
The kinds and their fields: data/scripts/chaos/map_mechs_core.lua. Test: map_mechs_test.py."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), 'data')
LUA = os.path.join('data', 'lib', 'chaos_map_mechs.lua')

KINDS = ('lever', 'wall', 'chest', 'door', 'passage', 'trap', 'ambush')
USED = ('lever', 'chest', 'door', 'passage')          # a thing on one tile the player uses
STEPPED = ('trap', 'ambush')
LABEL = dict(lever='Alavanca', wall='Parede que abre', chest='Baú', door='Porta trancada', passage='Passagem secreta', trap='Armadilha', ambush='Emboscada')
ELEMENTS = ('physical', 'fire', 'energy', 'earth', 'ice', 'holy', 'death')
MOST = 200                          # mechanisms of a map
CHESTS = 12                         # map_mechs_config.lua storage.perMap: one player storage each
CHEST_MINUTES = 30                  # a chest is worth at most this much hunting gold at the lowest level of the map
TILES = 60                          # tiles of a wall, a trap or an ambush
PEOPLE = 8                          # monsters of an ambush
AMBUSH_SECS = 300                   # never quicker: a hunt's packs, not a farm


# ------------------------------------------------------------------------------------------------ the tables of the game
_CACHE = {}


def _read(rel):
    with open(os.path.join(DATA, rel), encoding='utf-8') as f:
        return f.read()


def prices():
    """{item id: gold} of the items an NPC buys: what a chest may hold. Coins, keys, orbs, quest and store items have no price there"""
    if 'prices' not in _CACHE:
        text = _read('lib/chaos_item_prices_data.lua')
        body = text[re.search(r'\n\tprices = \{', text).end():]
        _CACHE['prices'] = {int(a): int(b) for a, b in re.findall(r'\[(\d+)\] = (\d+)', body[:body.index('\n\t}')])}
    return _CACHE['prices']


def hour_gold(level):
    """hunt_gold_config.lua `hunting` at a level, on the lines between its points"""
    if 'gold' not in _CACHE:
        code = re.sub(r'--[^\n]*', '', _read('scripts/chaos/hunt_gold_config.lua'))
        _CACHE['gold'] = [(int(a), int(b)) for a, b in re.findall(r'\{(\d+), (\d+)\}', code)]
    pts = _CACHE['gold']
    if level <= pts[0][0]:
        return pts[0][1]
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if level <= b:
            return x + (y - x) * (level - a) / (b - a)
    return pts[-1][1]


def chest_limit(level):
    return int(hour_gold(level) * CHEST_MINUTES / 60)


def chest_worth(m):
    p = prices()
    return m.get('gold', 0) + sum(p.get(i, 0) * n for i, n in m.get('items', []))


# ------------------------------------------------------------------------------------------------ the rules
def _int(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def _pos(v):
    return isinstance(v, list) and len(v) == 3 and _int(v[0], 0, 65535) and _int(v[1], 0, 65535) and _int(v[2], 0, 15)


def _pairs(v, most):
    return isinstance(v, list) and len(v) <= most and all(isinstance(q, list) and len(q) == 2 for q in v)


def _shape(m):
    """what is wrong with the fields of one mechanism, None when they are right"""
    k = m.get('k')
    if k in USED and not (_pos(m.get('at')) and _int(m.get('id'), 100, 65535)):
        return 'falta o objeto que se usa'
    if k in STEPPED or k == 'wall':
        t, wide = m.get('tiles'), 4 if k == 'wall' else 3
        if not (isinstance(t, list) and 1 <= len(t) <= TILES and all(isinstance(q, list) and len(q) == wide and _pos(q[:3]) for q in t)):
            return 'precisa de 1 a %d tiles' % TILES
        if k == 'wall' and not all(_int(q[3], 100, 65535) for q in t):
            return 'tem um tile sem nada que feche a passagem'
    if k == 'wall':
        lv = m.get('levers')
        if not (isinstance(lv, list) and 1 <= len(lv) <= 10 and all(_int(n, 1, 9999) for n in lv) and len(set(lv)) == len(lv)):
            return 'precisa de 1 a 10 alavancas'
        if not _int(m.get('secs'), 10, 3600):
            return 'fica aberta de 10 a 3600 segundos'
        if not isinstance(m.get('ordered'), bool):
            return 'não diz se a ordem vale'
    if k == 'chest':
        if not (_int(m.get('i'), 0, CHESTS - 1) and _int(m.get('u'), 1, 2 ** 31 - 1)):
            return 'sem número próprio'
        if not _int(m.get('level'), 1, 2500):
            return 'nível de 1 a 2500'
        if not (_int(m.get('gold'), 0, 10 ** 9) and _pairs(m.get('items'), 8) and all(_int(i, 100, 65535) and _int(n, 1, 100) for i, n in m['items'])):
            return 'até 8 itens, de 1 a 100 de cada'
        if not m['gold'] and not m['items']:
            return 'está vazio'
        odd = [i for i, _n in m['items'] if i not in prices()]
        if odd:
            return 'o item %d não pode ir em um baú: moedas, chaves, orbes, itens de missão, da loja e únicos ficam de fora' % odd[0]
    if k == 'door':
        need = m.get('need')
        if not (_pos(m.get('inside')) and _pos(m.get('outside'))):
            return 'não separa dois lados'
        if not isinstance(need, dict) or len([q for q in ('item', 'chest', 'level') if q in need]) != 1 or set(need) - {'item', 'take', 'chest', 'level'}:
            return 'escolha o que abre: um item, um baú ou um nível'
        if 'item' in need and not (_pairs([need['item']], 1) and _int(need['item'][0], 100, 65535) and _int(need['item'][1], 1, 100) and isinstance(need.get('take'), bool)):
            return 'item de 1 a 100 unidades'
        if 'chest' in need and not _int(need['chest'], 1, 9999) or 'level' in need and not _int(need['level'], 1, 2500):
            return 'escolha o que abre: um item, um baú ou um nível'
    if k == 'passage' and not _pos(m.get('to')):
        return 'falta a saída'
    if k == 'trap':
        if not _int(m.get('pct'), 1, 30):
            return 'tira de 1 a 30% da vida'
        if m.get('element') not in ELEMENTS:
            return 'escolha o elemento'
        if not _int(m.get('secs'), 1, 3600):
            return 'volta a funcionar de 1 a 3600 segundos depois'
    if k == 'ambush':
        who = m.get('m')
        if not (_pairs(who, PEOPLE) and who and all(isinstance(q[0], str) and 1 <= len(q[0]) <= 60 and q[0].isprintable() and _int(q[1], 1, PEOPLE) for q in who)
                and sum(q[1] for q in who) <= PEOPLE):
            return 'chama de 1 a %d criaturas' % PEOPLE
        if not _int(m.get('r'), 1, 5):
            return 'as criaturas surgem a até 5 tiles'
        if not _int(m.get('secs'), AMBUSH_SECS, 86400):
            return 'repete no mínimo a cada %d minutos' % (AMBUSH_SECS // 60)
    return None


FIELDS = dict(lever=('at', 'id'), wall=('tiles', 'levers', 'ordered', 'secs'), chest=('at', 'id', 'i', 'u', 'level', 'gold', 'items'),
              door=('at', 'id', 'inside', 'outside', 'need'), passage=('at', 'id', 'to'), trap=('tiles', 'pct', 'element', 'secs'),
              ambush=('tiles', 'm', 'r', 'secs'))


def first_tile(m):
    return list(m['at']) if _pos(m.get('at')) else list(m['tiles'][0][:3]) if isinstance(m.get('tiles'), list) and m['tiles'] and isinstance(m['tiles'][0], list) else None


def errors(mechs, tiles, level):
    """[(text, position or None)] of the mechanisms of a map; tiles {(x, y, z): [flags, house, items]}, level the lowest level of the map"""
    out = []
    if not isinstance(mechs, list) or any(not isinstance(m, dict) for m in mechs):
        return [('Mecanismos inválidos.', None)]
    if len(mechs) > MOST:
        return [('O mapa tem %d mecanismos. O limite é %d.' % (len(mechs), MOST), None)]
    good, used, by = [], {}, {}
    for m in mechs:
        name = '%s %s' % (LABEL.get(m.get('k'), 'Mecanismo'), m.get('n'))
        why = 'tipo desconhecido' if m.get('k') not in KINDS else 'sem número' if not _int(m.get('n'), 1, 9999) else 'número repetido' if m['n'] in by else _shape(m)
        if not why and set(m) != {'k', 'n', *FIELDS[m['k']]}:
            why = 'tem um campo que o servidor não conhece'
        if _int(m.get('n'), 1, 9999):
            by.setdefault(m['n'], m)      # a broken one is still there for the wall or the door that names it
        if why:
            out.append(('%s: %s.' % (name, why), first_tile(m)))
            continue
        good.append((name, m))
    marks, places = set(), set()
    for name, m in good:
        k, at = m['k'], first_tile(m)
        for t in ([m['at']] if 'at' in m else []) + [q[:3] for q in m.get('tiles', [])] + [m[f] for f in ('to', 'inside', 'outside') if f in m]:
            if not (tiles.get(tuple(t)) or [0, 0, []])[2]:
                out.append(('%s: um tile fica fora do mapa.' % name, t))
        way = 'step' if k in STEPPED else 'wall' if k == 'wall' else 'use'
        for t in [m['at']] if 'at' in m else [q[:3] for q in m['tiles']]:
            spot = (way, tuple(t))
            if spot in used:
                out.append(('%s e %s usam o mesmo tile.' % (used[spot], name), t))
            used[spot] = name
            if (tiles.get(tuple(t)) or [0, 0])[1]:
                out.append(('%s está dentro de uma casa.' % name, t))
        if k == 'wall':
            if any((by.get(n) or {}).get('k') != 'lever' for n in m['levers']):
                out.append(('%s: uma das alavancas não existe mais.' % name, at))
        if k == 'chest':
            if m['u'] in marks or m['i'] in places:
                out.append(('%s repete o número de outro baú.' % name, at))
            marks.add(m['u'])
            places.add(m['i'])
            if m['level'] < level:
                out.append(('%s: o nível mínimo não pode ficar abaixo de %d, o menor nível do mapa.' % (name, level), at))
            most, worth = chest_limit(level), chest_worth(m)
            if worth > most:
                out.append(('%s vale %d de ouro. O limite deste nível é %d, %d minutos de caçada.' % (name, worth, most, CHEST_MINUTES), at))
        if k == 'door' and 'chest' in m['need'] and (by.get(m['need']['chest']) or {}).get('k') != 'chest':
            out.append(('%s: o baú que abre não existe mais.' % name, at))
    pulled = {n for _q, m in good if m['k'] == 'wall' for n in m['levers']}
    out += [('%s não abre nada.' % name, m['at']) for name, m in good if m['k'] == 'lever' and m['n'] not in pulled]
    return out


MOVEABLE = 1 << 6                    # items.otb flag


def loose(mechs, flags_of):
    """[(text, position)] of the things a monster can push away or break (O1168): the server finds a lever, a chest, a door or a wall by its place.
    flags_of(id) -> items.otb flags or None"""
    out = []
    for m in mechs:
        for t, i in [(m['at'], m.get('id'))] if m.get('at') else [(q[:3], q[3]) for q in m.get('tiles') or [] if m.get('k') == 'wall' and len(q) > 3]:
            if i and (flags_of(i) or 0) & MOVEABLE:
                out.append(('%s %s: os monstros empurram este objeto (%d) e o mecanismo para de funcionar. Troque por um que não se move.'
                            % (LABEL.get(m.get('k'), 'Mecanismo'), m.get('n'), i), list(t)))
    return out


# ------------------------------------------------------------------------------------------------ into the world
def moved(mechs, dx, dy):
    """the same mechanisms with their tiles at the map's place in the world"""
    def go(t):
        return [t[0] + dx, t[1] + dy] + list(t[2:])
    out = []
    for m in mechs:
        m = dict(m)
        for f in ('at', 'to', 'inside', 'outside'):
            if f in m:
                m[f] = go(m[f])
        if 'tiles' in m:
            m['tiles'] = [go(t) for t in m['tiles']]
        out.append(m)
    return out


def data_of(world_id, manifest):
    """what the server reads, of a world's manifest; None when no map of it has a mechanism"""
    maps = [dict(id=r['id'], slot=r['slot'], level=r['level'][0], mechs=r['mechs']) for r in manifest.get('extras') or [] if r.get('mechs')]
    return dict(id=world_id, maps=maps) if maps else None
