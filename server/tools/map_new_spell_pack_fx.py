#!/usr/bin/env python3
"""The new spells of O982 drawn with the purchased effect sets of one vendor already in the pair (O993).

Owner 2026-12-12 (pt-BR): "Use as artes do [vendor] pras magias" (the vendor of the purchased effect sets). The 189 new spells (docs/NOVAS_MAGIAS.md) named effects and
missiles that client/tools/sprites/gen_new_spell_fx.py draws by code (effects 9309-9756, missiles 364-419 of pair 121). This
tool gives every such name an effect of the purchased sets that pair 121 already holds and no other spell sends:
  m3 / m4 / mv   the O735 effects 5442-8316 (server/data/spells/more_pack_fx_catalog.csv, pair 82)
  sc3            the O896 effects 8458-9267 and missiles 256-363 (server/data/spells/spellcraft3_fx_catalog.csv, pair 106)
No art is read and none is imported: the choice is by the catalogs (family, shape, size, element tag) and the names. Pair 121
draws every id, so no new pair is needed.

    python3 -I server/tools/map_new_spell_pack_fx.py            # writes the table and the ids file
    python3 -I server/tools/map_new_spell_pack_fx.py --check    # CI: both current, every rule held

The rule, per name (its uses read from new_spells_*_config.lua and the spell scripts):
  role      nsshot -> missile; nswarn -> warn; an aura, buff, debuff or heal slot -> that slot; an attack by its shape: wave ->
            cone (a heading set of the m3 cones, sent once from the caster by the attack kit), line -> beam (a heading set of
            the m3 waves), around / circle -> area, single / dot / chain -> hit, every timeline shape (zone, delayed, cross,
            rain, dash, bend, phased) -> tile (sent on each tile: small art)
  pool      the families and sizes of ROLES; a heading set also takes a plain `alt` of the tile pool for a caller that has no
            heading
  element   the pack tag is the name's element or `any` (check_spell_fx.py's rule: a spell sends only its element or any);
            the same element scores higher
  look      words of the name and of its spell against the words of the pack name (WORDS), then the size the role likes
  once      every pack effect and missile is taken by one name only, and never one another spell or system sends (a
            m3_ / m4_ / mv_ / sc3_ name in server Lua outside the ids files), so every class line keeps its own look
  hand      server/data/spells/new_spell_pack_overrides.csv (name, pack, reason) wins over the rule; a row `NAME:alt` gives
            a cone's or beam's plain alt; it must still hold the element, role and once rules. Its `element` column (O1039),
            when set, is the element the pick must hold in place of the code art's (the spell's own element where the
            code art drew another, owner 2026-12-16 "Troque os efeitos das seis magias"). Every hand row came from a
            review of the rendered picks (O993 b): a pick that read as a floor square, a box, a UI piece or an object, or
            showed another element, was replaced
  place     PLACE: a plain effect the owner approved at another place than the catalog's (decision sheet of 2026-12-22)
  replaced  REPLACED: a figure the owner had taken off a spell is given to no other name, so a swap moves no other spell
  stock     a projectile of the original game (STOCK) is taken by a hand row only, never by the rule; old content sends it too
Out: server/data/spells/new_spell_pack_fx.csv (one row a name: line, spell, slot, field, role, pack name, id, element, reason)
and server/data/lib/chaos_new_spell_pack_ids.lua, read by data/lib/chaos_new_spell_fx.lua (the door: a mapped name sends the
pack id, an unmapped one the code art; a missile above 255 through ChaosWideMissiles with the row's one-byte fallback).
"""
import csv
import glob
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
SRV = os.path.join(ROOT, 'server', 'data')
NSF_IDS = os.path.join(SRV, 'lib', 'chaos_new_spell_fx_ids.lua')
MORE_IDS = os.path.join(SRV, 'lib', 'chaos_wst_more_fx_ids.lua')
SC3_IDS = os.path.join(SRV, 'lib', 'chaos_spellcraft3_fx_ids.lua')
MORE_CAT = os.path.join(SRV, 'spells', 'more_pack_fx_catalog.csv')
SC3_CAT = os.path.join(SRV, 'spells', 'spellcraft3_fx_catalog.csv')
TAGS = os.path.join(SRV, 'spells', 'spell_fx_elements.csv')
OVERRIDES = os.path.join(SRV, 'spells', 'new_spell_pack_overrides.csv')
TABLE = os.path.join(SRV, 'spells', 'new_spell_pack_fx.csv')
OUT_LUA = os.path.join(SRV, 'lib', 'chaos_new_spell_pack_ids.lua')
PAIR = 121
# projectile names that carry the send offset (dx, dy) of their art into the ids file, so the door flies them on their own line.
# Only a name listed here is moved: the other 3 x 3 projectiles of the table still go out without theirs, one tile up and left
SHIFTED = ('nsf_necromancer_bone_throw',)
# original one-byte missiles a hand row may give a spell: name -> (id, element, size in tiles, ms). No fallback: every client
# draws them
STOCK = {'stock_ethereal_spear': (28, 'any', (2, 2), 0)}             # CONST_ANI_ETHEREALSPEAR, Hallowed Spear (420)
# name -> (dx, dy) of its plain effect in tiles. Unwavering Focus: the swords up at the head, not over the chest
PLACE = {'nsf_thief_focus': (0, 0)}
# the figures the owner had replaced on 2026-12-22: Anvil Toss, Skeletal Volley, Hallowed Spear, Unwavering Focus, Still Mind,
# Mantra of Flowing Chi, Shadow Bind
REPLACED = {'sc3_steel_lob', 'sc3_sand_lob', 'sc3_radiant_ray', 'sc3_gale_skin', 'sc3_spirit_aureole', 'sc3_verdant_aureole',
            'sc3_grave_siphon'}
DIRS = ['n', 'ne', 'e', 'se', 's', 'sw', 'w', 'nw']
LINES = ['warrior', 'ranger', 'mystic', 'thief', 'necromancer', 'monk', 'templar']
TABLE_FIELDS = ['name', 'line', 'spell', 'slot', 'field', 'role', 'art', 'id', 'alt', 'alt_id', 'element', 'reason']

# role -> list of (pool, family, max tiles a side); sizes are the catalog's WxH of the art canvas. Left out after the review
# of the rendered picks (O993 b): the sc3 floors, vents, mines and markers (a hard-edged square or a pipe on every tile), the
# m4 sigils (a big UI disc), the m4 traps (objects) and the mv marker pings (UI pins)
ROLES = {
    'hit': [('more', 'mv:impact', 3), ('sc3', 'impact', 3)],
    'tile': [('more', 'm3:tile', 3), ('sc3', 'impact', 2), ('more', 'mv:impact', 3), ('sc3', 'burst', 3), ('more', 'mv:field', 2)],
    'warn': [('more', 'm4:telegraph', 3), ('more', 'mv:circle', 3), ('more', 'm4:feedback', 3), ('sc3', 'impact', 2)],
    'area': [('more', 'm3:area', 7), ('more', 'm4:blast', 6), ('more', 'mv:circle', 5), ('sc3', 'burst', 5), ('sc3', 'circle', 4)],
    'aura': [('more', 'mv:aura', 3), ('more', 'm4:aura', 3), ('sc3', 'aura', 3)],
    'buff': [('more', 'mv:status', 3), ('more', 'm4:status', 3), ('sc3', 'status', 3), ('more', 'm4:aura', 3), ('more', 'mv:aura', 3)],
    'debuff': [('sc3', 'status', 3), ('more', 'm4:status', 3), ('more', 'mv:status', 3), ('more', 'm4:feedback', 3)],
    'heal': [('more', 'mv:aura', 3), ('more', 'mv:status', 3), ('more', 'm4:aura', 3), ('sc3', 'status', 3)],
    'cone': [('more', 'm3:cone', 8)],
    'beam': [('more', 'm3:wave', 8)],
    'missile': [('sc3', 'missile', 3)],
}
# the size a role likes (tiles a side of the larger edge); nearer scores higher
LIKE = {'hit': 3, 'tile': 1, 'warn': 1, 'area': 5, 'aura': 3, 'buff': 3, 'debuff': 3, 'heal': 3, 'cone': 6, 'beam': 6,
        'missile': 3}
SHAPE_ROLE = {'wave': 'cone', 'line': 'beam', 'around': 'area', 'circle': 'area', 'single': 'hit', 'dot': 'hit',
              'chain': 'hit', None: 'hit'}
# words of the pack names that are not a spell look (game feel, places, cosmetics)
# a field piece that reads as a boxed object when laid on every tile of an area
OBJECT_WORDS = ('_mine', '_trap', '_totem', '_wall', '_pylon')

NOT_SPELL = ('env_', 'dance', 'melody', 'campfire', 'torch', 'fireflies', 'cauldron', 'npc_talk', 'move_click', 'objective',
             'ping_help', 'ping_gather', 'target_select', 'confused', 'lucky', 'charm', 'butterfly', 'carousel', 'clockwork',
             'gear', 'chrono', 'clock', 'checker', 'waygate', 'hourglass', 'shrine', 'event_horizon', 'stopped_second',
             'portal', 'lantern', 'flask', 'school', 'stealth', 'eagle_eye')
# our words -> the pack words that draw them (both sides are split on '_')
WORDS = {
    'iron': 'iron steel tungsten rivet', 'spark': 'spark sparkle glitter twinkle', 'sparks': 'spark sparkle glitter',
    'dust': 'dust sand gust drift', 'stone': 'stone rock boulder granite shale bedrock quarry', 'chip': 'shard splinter',
    'rubble': 'rubble boulder rockfall bedrock crushing', 'brand': 'brand mark marked sigil', 'banner': 'battle cry valor',
    'forge': 'forge anvil molten slag magma', 'sunder': 'rupture fissure breaker crack', 'dressing': 'regeneration renew mend',
    'anvil': 'anvil forge', 'wall': 'wall bastion colonnade', 'quake': 'quake tremor fissure upheaval stomp', 'glint': 'glint twinkle',
    'bulwark': 'bastion guard fortified protection', 'steel': 'steel iron blade', 'roar': 'cry shockwave sonic',
    'plates': 'iron skin fortified', 'whirl': 'whirl cyclone twister vortex gyre spiral', 'blood': 'blood crimson sanguine gore',
    'arc': 'arc crescent sweep', 'crater': 'crater impact stomp', 'maelstrom': 'maelstrom vortex whirlpool', 'rampage': 'berserk enrage fury',
    'drums': 'battle cry war', 'oath': 'oath vow seal', 'howl': 'wail shrill sonic', 'feast': 'drain siphon vampiric',
    'light': 'light radiant holy celestial', 'shards': 'shard crystal', 'dawn': 'dawn solar sun gold', 'sun': 'sun solar dawn',
    'sunflare': 'solar flare sun', 'lance': 'lance spear', 'feathers': 'feather wings seraph', 'pin': 'pin pierce impale',
    'beam': 'beam ray railbeam', 'air': 'gale gust zephyr wind', 'streak': 'streamer streak jet', 'reticle': 'reticle target marked',
    'mark': 'mark marked', 'heart': 'heart blood', 'execution': 'reap scythe', 'eye': 'eye gaze', 'calm': 'focus',
    'breath': 'breath exhalation fog', 'cracks': 'fissure fault crack', 'claw': 'claws claw', 'thorns': 'thorn bramble briar',
    'wolf': 'claws', 'wolves': 'claws', 'leaves': 'leaf verdant sylvan', 'spirit': 'spirit ethereal', 'paw': 'claws',
    'ember': 'ember cinder flame', 'frost': 'frost hoarfrost polar glacial', 'lattice': 'lattice crystal', 'static': 'static charged galvanic',
    'rune': 'rune runic glyph', 'blast': 'blast burst explosion nova', 'wind': 'gale gust wind zephyr cyclone', 'resonance': 'resonance',
    'surge': 'surge', 'unravel': 'binding', 'mend': 'mend healing renew', 'magma': 'magma molten lava volcanic', 'hail': 'hail sleet',
    'cage': 'prison cage binding', 'meteor': 'meteor comet', 'convergence': 'converge implosion', 'attunement': 'focus mana',
    'overflow': 'surge mana', 'brittle': 'frozen', 'cocoon': 'shield', 'needle': 'needle', 'swirl': 'swirl spiral vortex',
    'kaleido': 'prismatic prism', 'reflection': 'mirror mirage', 'haven': 'ward protection', 'muse': 'inspired',
    'fog': 'fog miasma murk', 'prism': 'prism prismatic', 'drip': 'venom poison drop', 'smoke': 'smoke', 'caltrops': 'spikes spike',
    'shadow': 'shadow umbral dusk', 'cloak': 'veil shroud', 'powder': 'dust sand', 'tonic': 'healing', 'clone': 'mirror mirage',
    'serpent': 'serpent viper', 'moon': 'moon crescent', 'petals': 'petal sakura blossom', 'seal': 'seal sealing',
    'bow': 'bow', 'circle': 'circle ring', 'focus': 'focus', 'grave': 'grave crypt bone', 'bone': 'bone ossuary skull',
    'chain': 'chain chains shackles', 'chains': 'chains shackles binding', 'plague': 'plague miasma blight', 'soul': 'soul spirit wraith',
    'requiem': 'requiem wail', 'mist': 'mist fog', 'pact': 'pact', 'enfeeble': 'exhausted', 'corpse': 'grave', 'wraith': 'wraith ghoul',
    'tether': 'tether link', 'withering': 'blight wither', 'phylactery': 'lich', 'winter': 'polar glacial frost', 'harvest': 'reap scythe',
    'skull': 'skull', 'spikes': 'spikes spike impale', 'calcify': 'petrified', 'palm': 'palm knuckle', 'kick': 'kick',
    'lotus': 'lotus blossom bloom', 'fire': 'fire flame', 'void': 'void abyssal', 'implode': 'implosion collapsing',
    'orbit': 'orbit orbital', 'lock': 'binding lock', 'mountain': 'mountain stone', 'chi': 'spirit', 'gleam': 'gleam radiant',
    'censer': 'censer pyre', 'pillar': 'pillar column', 'pyre': 'pyre', 'prayer': 'prayer blessed', 'wheel': 'wheel',
    'wrath': 'smite', 'judgment': 'smite', 'wings': 'wings seraph', 'aegis': 'aegis guard', 'ring': 'ring circle halo',
    'purify': 'blessed sacred', 'flame': 'flame fire', 'shock': 'shock thunder', 'hawk': 'hawk', 'dart': 'dart arrow',
    'kunai': 'dagger', 'tourniquet': 'renew mend', 'bolt': 'arrow bolt', 'arrow': 'arrow', 'spear': 'javelin', 'throw': 'lob', 'spin': 'disc',
}
# the element a pack word shows; an `any` effect whose words show another element than the spell's loses (HINT_COST)
HINTS = [
    ('fire', 'fire flame flames hellfire magma lava inferno ember embers burn burning blaze ash pyre phoenix cinder volcanic '
             'molten slag lavaflow wildfire searing scorch ruby'),
    ('ice', 'ice frost freeze frozen crystal water snow glacier glacial tide tidal aqua ocean hail sleet hoarfrost polar icebound '
            'brine riptide seafoam flood deluge torrent geyser spout spring bubble froth sapphire'),
    ('energy', 'lightning storm thunder thunderhead shock electric spark sparks volt energy plasma static tesla galvanic charged ion'),
    ('earth', 'earth nature poison toxic acid venom leaf leaves vine vines thorn thorns thornbloom root roots mud plague sakura '
              'petal petals moss spore spores verdant sylvan bramble briar ivy blight noxious caustic miasma fester bloom garden emerald'),
    ('holy', 'holy light radiant celestial divine sacred gold golden angel angelic heal healing sun solar dawn blessed seraph '
             'halo choral'),
    ('death', 'shadow void dark necro necrotic blood bone bones abyss abyssal death curse cursed soul ghost doom skull umbral '
              'nightfall murk eclipse grave crypt wraith ghoul lich banshee bloodmoon crimson sanguine vampiric gore dusk '
              'hemorrhage scarlet'),
    ('arcane', 'arcane lavender spirit mana magic astral cosmic rune runes runic mystic ethereal psychic eldritch star starlit '
               'constellation mirage glyph amethyst sorcerous prismatic lavender singularity graviton gravity collapsing booming '
               'twinkle'),
    ('physical', 'steel wind physical slash pierce blunt dust iron blade sword cleave sand gale gust zephyr bronze tungsten rivet '
                 'stone rock boulder granite shale bedrock quarry dune khamsin'),
]
HINT = {w: el for el, ws in HINTS for w in ws.split()}
HINT_COST = 6
# words every name of a role draws with
ROLE_WORDS = {'heal': 'heal healing renew regeneration mend', 'aura': 'aura ward', 'buff': 'skin guard might',
              'debuff': 'cursed marked binding siphon', 'warn': 'marker trap', 'missile': '', 'hit': 'impact hit strike',
              'tile': 'floor', 'area': 'nova blast', 'cone': '', 'beam': ''}
# words that draw the opposite of a role: a heal or a buff never wears a curse, a hit never wears a heal (AVOID_COST)
BAD_WORDS = 'bleeding burning cursed marked poisoned rooted frozen sleep silenced slowed petrified enrage enraged exhausted ' \
            'fear blind confused shackled stasis siphon drain'
GOOD_WORDS = 'renew regeneration healing heal mend blessed inspired valor might unstoppable riposte rhythm fortified'
ROLE_AVOID = {'heal': BAD_WORDS, 'buff': BAD_WORDS, 'aura': BAD_WORDS, 'debuff': GOOD_WORDS, 'hit': GOOD_WORDS,
              'tile': GOOD_WORDS, 'warn': GOOD_WORDS, 'area': GOOD_WORDS, 'cone': GOOD_WORDS, 'beam': GOOD_WORDS,
              'missile': ''}
AVOID_COST = 8
GENERIC = {'nsf', 'the', 'of', 'a', 'and', 'warn', 'hit', 'shot', 'n', 'ne', 'e', 'se', 's', 'sw', 'w', 'nw'} | set(LINES)


# ----------------------------------------------------------------------------------------------------- reading
def nsf_rows(path=NSF_IDS):
    """{name: {'kind': effect|missile, 'id', 'el', 'line'}} of the code art ids file"""
    text = open(path, encoding='utf-8').read()
    out = {}
    kind = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('effects = {'):
            kind = 'effect'
        elif s.startswith('missiles = {'):
            kind = 'missile'
        m = re.match(r'(nsf_[a-z0-9_]+) = \{id = (\d+),.*el = "([a-z]+)", line = "([A-Za-z]+)"', s)
        if m and kind:
            out[m.group(1)] = {'kind': kind, 'id': int(m.group(2)), 'el': m.group(3), 'line': m.group(4)}
    return out


def ids_rows(path):
    """{name: {id, dx, dy, ms, el, fb?, kind}} of a generated pack ids file"""
    out = {}
    kind = None
    for line in open(path, encoding='utf-8').read().splitlines():
        s = line.strip()
        if s.startswith('effects = {'):
            kind = 'effect'
        elif s.startswith('missiles = {'):
            kind = 'missile'
        m = re.match(r'([a-z0-9_]+) = \{id = (\d+), dx = (-?\d+), dy = (-?\d+), ms = (\d+), el = "([a-z]+)"(?:, fb = (\d+))?\}', s)
        if m and kind:
            out[m.group(1)] = {'kind': kind, 'id': int(m.group(2)), 'dx': int(m.group(3)), 'dy': int(m.group(4)),
                               'ms': int(m.group(5)), 'el': m.group(6), 'fb': int(m.group(7)) if m.group(7) else None}
    return out


def catalogs():
    """every pack effect / missile: name -> {pool, family, shape, size (w, h), el, id, kind, dx, dy, ms, fb}"""
    more_ids, sc3_ids = ids_rows(MORE_IDS), ids_rows(SC3_IDS)
    out = {}
    for r in csv.DictReader(open(MORE_CAT, encoding='utf-8')):
        e = dict(more_ids[r['name']])
        w, h = (int(v) for v in r['size'].split('x'))
        e.update(pool='more', family=r['family'], shape=r['shape'], size=(w, h), el=r['element'])
        out[r['name']] = e
    for r in csv.DictReader(open(SC3_CAT, encoding='utf-8')):
        e = dict(sc3_ids[r['name']])
        w, h = (int(v) for v in r['size'].split('x'))
        e.update(pool='sc3', family=r['family'], shape=r['shape'], size=(w, h), el=r['element'])
        out[r['name']] = e
    for name, (i, el, size, ms) in STOCK.items():               # the pool is in no role, so the rule never picks one
        out[name] = {'kind': 'missile', 'id': i, 'dx': 0, 'dy': 0, 'ms': ms, 'el': el, 'fb': None, 'pool': 'stock', 'family': 'missile',
                     'shape': '', 'size': size}
    return out


def tags(path=TAGS):
    return {int(r['id']): r['element'] for r in csv.DictReader(open(path, encoding='utf-8'))}


def spell_uses():
    """[(name, field, spell key, spell id, slot, shape)] from the line configs, plus the names a spell script builds"""
    uses = []
    for f in sorted(glob.glob(os.path.join(SRV, 'scripts', 'chaos', 'new_spells_*_config.lua'))):
        text = open(f, encoding='utf-8').read()
        for part in re.split(r'\n\t\["', text)[1:]:
            m = re.match(r'([a-z0-9_]+)"\]\s*=\s*\{id = (\d+), slot = "([^"]+)"', part)
            if not m:
                continue
            shape = re.search(r'\bshape = "([^"]+)"', part)
            for field in ('nsfx', 'nsshot', 'nswarn'):
                v = re.search(r'\b%s = "(nsf_[a-z0-9_]+)"' % field, part)
                if v:
                    uses.append((v.group(1), field, m.group(1), int(m.group(2)), m.group(3), shape.group(1) if shape else None))
    # the Ironsage's Five-Element Chain builds its names (nsf_monk_link_<element>): a hit on each target of the chain
    for f in glob.glob(os.path.join(SRV, 'spells', 'chaos', '*', '*.lua')):
        text = open(f, encoding='utf-8').read()
        for base in re.findall(r'"(nsf_[a-z0-9_]+_)"\s*\.\.', text):
            key = os.path.splitext(os.path.basename(f))[0]
            uses.append((base + '*', 'nsfx', key, 0, 'A', 'chain'))
    return uses


def taken_elsewhere():
    """the pack names another spell or system sends (named in server Lua outside the generated ids files)"""
    skip = {os.path.abspath(p) for p in (MORE_IDS, SC3_IDS, OUT_LUA)}
    out = set()
    for f in glob.glob(os.path.join(SRV, '**', '*.lua'), recursive=True):
        if os.path.abspath(f) in skip:
            continue
        for n in re.findall(r'\b((?:m3|m4|mv|sc3)_[a-z0-9_]+)', open(f, encoding='utf-8', errors='replace').read()):
            out.add(n)
    return out


def overrides(path=OVERRIDES):
    if not os.path.exists(path):
        return {}
    return {r['name']: (r['art'], r['reason'], (r.get('element') or '').strip())
            for r in csv.DictReader(open(path, encoding='utf-8'))}


# ----------------------------------------------------------------------------------------------------- choice
def head_base(name):
    m = re.match(r'(.+)_(n|ne|e|se|s|sw|w|nw)$', name)
    return m.group(1) if m else None


def words_of(*names):
    out = set()
    for n in names:
        for t in re.split(r'[_\W]+', (n or '').lower()):
            if t and t not in GENERIC:
                out.add(t)
                for w in WORDS.get(t, '').split():
                    out.add(w)
    return out


def role_of(uses):
    """the role of a name from its uses (the first use by a fixed priority)"""
    roles = []
    for _, field, _, _, slot, shape in uses:
        if field == 'nsshot':
            roles.append('missile')
        elif field == 'nswarn':
            roles.append('warn')
        elif slot in ('aura', 'buff', 'debuff', 'heal'):
            roles.append(slot)
        else:
            roles.append(SHAPE_ROLE.get(shape, 'tile'))
    for r in ('missile', 'cone', 'beam', 'area', 'aura', 'buff', 'debuff', 'heal', 'warn', 'hit', 'tile'):
        if r in roles:
            return r
    return 'hit'


def candidates(cat, role, taken):
    """[(name, entry)] the role may use: plain effects, or heading bases (cone, beam)"""
    out = []
    fams = ROLES[role]
    seen = set()
    for name in sorted(cat):
        e = cat[name]
        if name in taken or any(w in name for w in NOT_SPELL):
            continue
        if role == 'tile' and any(w in name for w in OBJECT_WORDS):
            continue
        for pool, fam, cap in fams:
            if e['pool'] != pool or e['family'] != fam:
                continue
            if role in ('cone', 'beam'):
                base = head_base(name)
                if not base or base in seen or base in taken:
                    continue
                heads = ['%s_%s' % (base, d) for d in DIRS]
                if not all(h in cat and h not in taken for h in heads):
                    continue
                seen.add(base)
                out.append((base, e))
            else:
                if head_base(name) and ':' in e['shape']:
                    continue                                    # a heading piece is not a plain effect
                if role == 'missile' and e['kind'] != 'missile':
                    continue
                if role != 'missile' and e['kind'] != 'effect':
                    continue
                if max(e['size']) > cap:
                    continue
                out.append((name, e))
            break
    return out


def element_ok(want, tag):
    return tag == want or tag == 'any'


def score(nsf_words, el, role, cand_name, e, fam_rank):
    s = 0.0
    if e['el'] == el:
        s += 4
    cw = words_of(re.sub(r'^(m3|m4|mv|sc3)_', '', cand_name))
    s += 2.5 * len(nsf_words & cw)
    if cw & set(ROLE_AVOID[role].split()):
        s -= AVOID_COST
    shown = {HINT[w] for w in cw if w in HINT}
    if el == 'earth' and 'physical' in shown:
        shown.discard('physical')                       # stone, rock and sand read as earth too
    if shown - {el}:
        s -= HINT_COST
    elif el in shown:
        s += 1.5
    s -= 0.6 * abs(max(e['size']) - LIKE[role])
    s -= 0.3 * fam_rank
    return s


def assign(nsf=None, uses=None, cat=None, taken=None, hand=None):
    """[row dicts] of the table, in name order"""
    nsf = nsf_rows() if nsf is None else nsf
    uses = spell_uses() if uses is None else uses
    cat = catalogs() if cat is None else cat
    taken = taken_elsewhere() if taken is None else taken
    hand = overrides() if hand is None else hand
    by = {}
    for u in uses:
        if u[0].endswith('*'):
            for n in nsf:
                if n.startswith(u[0][:-1]):
                    by.setdefault(n, []).append(u)
        else:
            by.setdefault(u[0], []).append(u)
    used = {h[0] for h in hand.values()} | REPLACED    # a hand pick is never an earlier name's rule pick or alt
    rows = {}

    def fam_rank(role, e):
        for i, (pool, fam, _) in enumerate(ROLES[role]):
            if e['pool'] == pool and e['family'] == fam:
                return i
        return 9

    def best(name, role, el, extra_words, exclude):
        nw = words_of(name, *extra_words) | set(ROLE_WORDS[role].split())
        cands = [(n, e) for n, e in candidates(cat, role, taken) if n not in exclude and element_ok(el, e['el'])]
        if not cands:
            raise SystemExit('map_new_spell_pack_fx: no %s effect of element %s left for %s' % (role, el, name))
        cands.sort(key=lambda ne: (-score(nw, el, role, ne[0], ne[1], fam_rank(role, ne[1])), ne[0]))
        return cands[0][0]

    order = sorted(nsf, key=lambda n: (['missile', 'cone', 'beam', 'aura', 'area', 'buff', 'debuff', 'heal', 'warn', 'hit',
                                         'tile'].index(role_of(by.get(n, []))), LINES.index(nsf[n]['line'].lower())
                                        if nsf[n]['line'].lower() in LINES else 9, nsf[n]['id']))
    for name in order:
        info = nsf[name]
        us = by.get(name, [])
        role = role_of(us) if us else ('missile' if info['kind'] == 'missile' else 'hit')
        spells = sorted({u[2] for u in us})
        extra = spells
        reason = 'rule'
        el = info['el']
        if name in hand:
            pick, reason = hand[name][0], hand[name][1]
            el = hand[name][2] or el           # O1039: a hand row may name the spell's element the pick holds
        else:
            pick = best(name, role, info['el'], extra, used)
        used.add(pick)
        u0 = us[0] if us else (name, 'nsfx', '', 0, '', None)
        rows[name] = {'name': name, 'line': info['line'], 'spell': ' '.join(spells), 'slot': u0[4], 'field': u0[1],
                      'role': role, 'art': pick, 'alt': '', 'element': el, 'reason': reason}
    for name in order:                                  # the plain alts last, so they never take a hit or tile pick
        r = rows[name]
        if r['role'] in ('cone', 'beam'):
            if name + ':alt' in hand:                  # a hand row `NAME:alt` gives the plain alt
                r['alt'] = hand[name + ':alt'][0]
                r['reason'] = '%s; alt: %s' % (r['reason'], hand[name + ':alt'][1])
            else:
                r['alt'] = best(name, 'tile', r['element'], r['spell'].split(), used)
            used.add(r['alt'])
    for name, r in rows.items():
        if r['role'] in ('cone', 'beam'):
            r['id'] = cat['%s_e' % r['art']]['id']
            r['alt_id'] = cat[r['alt']]['id']
        else:
            r['id'] = cat[r['art']]['id']
            r['alt_id'] = ''
    return [rows[n] for n in sorted(rows)]


# ----------------------------------------------------------------------------------------------------- output
def table_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=TABLE_FIELDS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k: r[k] for k in TABLE_FIELDS})
    return buf.getvalue()


def _eff(e):
    return 'id = %d, dx = %d, dy = %d, ms = %d, el = "%s"' % (e['id'], e['dx'], e['dy'], e['ms'], e['el'])


def lua_text(rows, cat):
    out = ['-- GENERATED by server/tools/map_new_spell_pack_fx.py from server/data/spells/new_spell_pack_fx.csv (O993). Do not edit by hand.',
           '-- The new spells of O982 drawn with the purchased effect sets already in the pair (docs/CREDITS.md): every name of',
           '-- data/lib/chaos_new_spell_fx_ids.lua gets an effect (or a missile) of the O735 sets (ids 5442-8316) or of the O896 set',
           '-- (effects 8458-9267, missiles 256-363). effects: a plain effect, `src` the pack name. heads: a heading set (a cone or',
           '-- a wave), the eight entries by n ne e se s sw w nw, sent once from the caster; `alt` the plain effect of a caller without',
           '-- a heading. missiles: fb the one-byte missile of a client without 16-bit missiles (O737); dx, dy the send offset of a',
           '-- name in SHIFTED of the tool (the art of a 3 x 3 projectile stands one tile up and left of its line); no fb: an original',
           '-- one-byte missile (STOCK of the tool), drawn by every client. Read by',
           '-- data/lib/chaos_new_spell_fx.lua, which sends them only while config.lua chaosClientPair is %d or more.' % PAIR,
           'ChaosNewSpellPackIds = {',
           '\tpair = %d,' % PAIR,
           '\teffects = {']
    for r in rows:
        if r['role'] in ('missile',):
            continue
        src = r['alt'] if r['role'] in ('cone', 'beam') else r['art']
        e = cat[src]
        if r['name'] in PLACE:
            e = dict(e, dx=PLACE[r['name']][0], dy=PLACE[r['name']][1])
        out.append('\t\t%s = {%s, src = "%s"},' % (r['name'], _eff(e), src))
    out.append('\t},')
    out.append('\theads = {')
    for r in rows:
        if r['role'] not in ('cone', 'beam'):
            continue
        parts = ['%s = {%s}' % (d, _eff(cat['%s_%s' % (r['art'], d)])) for d in DIRS]
        out.append('\t\t%s = {src = "%s",' % (r['name'], r['art']))
        for p in parts:
            out.append('\t\t\t%s,' % p)
        out.append('\t\t},')
    out.append('\t},')
    out.append('\tmissiles = {')
    for r in rows:
        if r['role'] != 'missile':
            continue
        e = cat[r['art']]
        at = 'dx = %d, dy = %d, ' % (e['dx'], e['dy']) if r['name'] in SHIFTED else ''
        fb = 'fb = %d, ' % e['fb'] if e['fb'] else ''
        out.append('\t\t%s = {id = %d, %s%sel = "%s", src = "%s"},' % (r['name'], e['id'], at, fb, e['el'], r['art']))
    out.append('\t},')
    out.append('}')
    return '\n'.join(out) + '\n'


# ----------------------------------------------------------------------------------------------------- rules
def problems(rows, cat, nsf, tagmap, taken):
    p = []
    names = {r['name'] for r in rows}
    plain = {r['name'] for r in rows if r['role'] not in ('cone', 'beam', 'missile')}
    p += ['%s: a place for a name that is no plain effect' % n for n in sorted(set(PLACE) - plain)]
    for n in sorted(set(nsf) - names):
        p.append('%s: no pack effect' % n)
    seen = {}
    for r in rows:
        role = r['role']
        picks = [r['art']] + ([r['alt']] if r['alt'] else [])
        for k in picks:
            if k in seen:
                p.append('%s: %s is taken by %s too' % (r['name'], k, seen[k]))
            seen[k] = r['name']
            if k in REPLACED:
                p.append('%s: the owner had %s replaced' % (r['name'], k))
            if k in taken:
                p.append('%s: %s is sent by another spell or system' % (r['name'], k))
        if role in ('cone', 'beam'):
            ids = []
            for d in DIRS:
                h = '%s_%s' % (r['art'], d)
                if h not in cat:
                    p.append('%s: heading %s missing' % (r['name'], h))
                    continue
                ids.append(cat[h]['id'])
            fam = ROLES[role][0][1]
            if cat.get('%s_e' % r['art'], {}).get('family') != fam:
                p.append('%s: %s is not a %s set' % (r['name'], r['art'], fam))
            ids.append(cat[r['alt']]['id'] if r['alt'] in cat else 0)
            if r['alt'] not in cat or cat[r['alt']]['kind'] != 'effect' or head_base(r['alt']):
                p.append('%s: alt %s is no plain pack effect' % (r['name'], r['alt']))
        else:
            if r['art'] not in cat:
                p.append('%s: %s is no pack effect' % (r['name'], r['art']))
                continue
            e = cat[r['art']]
            if role == 'missile' and e['kind'] != 'missile':
                p.append('%s: %s is not a missile' % (r['name'], r['art']))
            if role != 'missile' and e['kind'] != 'effect':
                p.append('%s: %s is not an effect' % (r['name'], r['art']))
            ids = [e['id']]
        if role != 'missile':
            for i in ids:
                tag = tagmap.get(i)
                if tag is None:
                    p.append('%s: effect %d has no row in spell_fx_elements.csv' % (r['name'], i))
                elif not element_ok(r['element'], tag):
                    p.append('%s: effect %d is tagged %s, the spell is %s' % (r['name'], i, tag, r['element']))
        else:
            if not element_ok(r['element'], cat[r['art']]['el']):
                p.append('%s: missile %s is %s, the spell is %s' % (r['name'], r['art'], cat[r['art']]['el'], r['element']))
    return p


def main(argv):
    check = '--check' in argv
    cat = catalogs()
    nsf = nsf_rows()
    taken = taken_elsewhere()
    rows = assign(nsf=nsf, cat=cat, taken=taken)
    errs = problems(rows, cat, nsf, tags(), taken)
    want = {TABLE: table_text(rows), OUT_LUA: lua_text(rows, cat)}
    if check:
        for path, text in want.items():
            cur = open(path, encoding='utf-8').read() if os.path.exists(path) else ''
            if cur != text:
                errs.append('%s is stale: run python3 -I server/tools/map_new_spell_pack_fx.py' % os.path.relpath(path, ROOT))
        for e in errs:
            print('map_new_spell_pack_fx:', e)
        if not errs:
            roles = {}
            for r in rows:
                roles[r['role']] = roles.get(r['role'], 0) + 1
            print('map_new_spell_pack_fx: ok, %d names (%s)' % (len(rows), ', '.join('%s %d' % kv for kv in sorted(roles.items()))))
        return 1 if errs else 0
    if errs:
        for e in errs:
            print('map_new_spell_pack_fx:', e)
        return 1
    for path, text in want.items():
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        print('wrote', os.path.relpath(path, ROOT))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
