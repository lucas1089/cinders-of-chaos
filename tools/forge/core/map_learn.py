"""What the Forge learns from maps: how caves, coasts, forests, mountains, dungeons, towns and buildings are shaped and dressed.

A map is read tile by tile into eight kinds of cell (`CELLS`) and cut into windows of 48 x 48. Each window belongs to one family
and one biome, and only adds to counters: which cell follows which neighbours, room and building sizes, doors, street widths,
decoration per 1000 cells beside a wall or in the open. No position, map name or window is kept, so a model cannot give a map back.
Models are counters, so two of them are merged by adding. Standard library only.
"""
from __future__ import annotations

import hashlib
import re
import struct
import zlib
from collections import Counter, defaultdict
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

VOID, BUILT, ROCK, WALL, DOOR, PAVE, LIQUID, NATURE = range(8)
CELLS = ("vazio", "piso", "rocha", "parede", "porta", "rua", "líquido", "natureza")
OPEN = (BUILT, DOOR, PAVE, NATURE)
W = 48  # window side
B = 3  # block side of the coarse picture
ORGANIC = ("caverna", "natureza", "costa", "montanha")
FAMILIES = ORGANIC + ("masmorra", "cidade", "estrutura")
BIOMES = ("floresta", "deserto", "gelo", "pantano", "lava", "caverna", "cripta", "pedra", "mar")
OLD_GROUNDS = {102: (NATURE, 0), 490: (LIQUID, 8), 491: (LIQUID, 8), 492: (LIQUID, 8), 493: (LIQUID, 8)}  # plain grass and sea of the oldest maps
STOCK_TOP = 26000  # ids past the stock items mean something else on every server
OWN = 1 << 20  # ids of another server's item list, moved out of the way of ours
VERSION = 1
KEEP = {"l1": 3000, "l0": 1500, "sizes": 160, "decor": 90}

_TOK = re.compile(rb"\xfd.|\xfe|\xff", re.S)
_UNESC = re.compile(rb"\xfd(.)", re.S)
_LIQUID = re.compile(r"\b(water|lava|swamp|tar|slime|blood|sea)\b", re.I)
_ROCK = re.compile(r"\b(earth|mountain|dirt wall|grotto|rock|rocks|ice wall|icy mountain|stalagmites?|earth pile|clay mountain|muddy mountain|jagged stones|coral stone|lava wall)\b", re.I)
_WALL = re.compile(r"\b(wall|window|palisade|hedge|archway|railing|fence|bars|pillar|buttress)\b", re.I)
_DOOR = re.compile(r"\b(door|gate)\b", re.I)
_PAVE = re.compile(r"\b(pavement|cobble\w*|cobbled|gravel|street|stone pebble floor|kerbstone)\b", re.I)
_NATURE = re.compile(r"\b(grass|sand|snow|ice|dirt|dirt floor|earth|mud|muddy floor|rock soil|rock|swamp|jungle grass|wasteland|forest floor|dry floor|dry earth|soil|"
                     r"ocean floor|sea floor|basalt|small lava cracks|flowers|leaves|shallow water|mossy floor|cracks|stony floor|organic structure|purple soil)\b", re.I)
_ROOF = re.compile(r"\broof\b", re.I)
_BIOME = (("lava", r"lava|basalt|sulphur|ash"), ("gelo", r"snow|\bice\b|icy|frozen|white fir"), ("deserto", r"\bsand|sandstone|dry (earth|floor)|wasteland|terracotta|dried"),
          ("pantano", r"mud|swamp|moss|slime|tar\b|organic"), ("mar", r"ocean|sea floor|coral"), ("floresta", r"grass|forest|flowers|jungle|leaves"),
          ("caverna", r"dirt|earth|rock|gravel|soil|stony"), ("cripta", r"black marble|stone floor|stone tile|crypt|tomb|bone|rift|obsidian|slate"),
          ("pedra", r"marble|wooden|tile|floor|pavement|cobble|flagstone|parquet"))
_BIOME_RE = tuple((k, re.compile(v, re.I)) for k, v in _BIOME)
_NO_DECOR = re.compile(r"\bfire\b|flame|poison|smoke|dustbin|dragon plates|vortex|spark|street lamp|wall|door|gate|window|roof|stairs|ladder|hole|ramp|portal|teleport|depot|locker|mailbox|lever|sign\b|blackboard|nothing special|item #|bridge|archway|"
                       r"pitfall|trapdoor|elevator|forcefield|energy|field|corpse|dead human|slain|remains of a|crafting|forge|railing|fence|ship|boat|mast|sail|hawser|counter|bed\b|cot\b|floor|carpet", re.I)

Facts = Callable[[int], Dict[str, Any]]


class Kinds:
    """item id -> what it does to its cell; learned once per id"""

    def __init__(self, facts: Facts, ours: bool = False) -> None:
        self.facts, self.ours, self._memo = facts, ours, {}
        self.swap: Dict[int, int] = {}  # ids of a map with an items.otb of its own -> our stock id, or OWN + id

    def with_otb(self, raw: bytes, from_client: Dict[int, int], by_client: bool = False) -> "Kinds":
        """for a map of a server with its own item list: `raw` is that list. An item our stock has too (same client picture, ground or
        not) counts as ours; of any other only what it does to its tile is known, by group, flags and map colour, and it is never a decoration.
        `by_client`: the map holds client ids although its version does not say so"""
        out, tints = Kinds(self.facts, self.ours), _tints()
        for sid, client, group, flags, colour in read_otb(raw):
            stock, sid = from_client.get(client), client if by_client else sid
            f = self.facts(stock) if stock is not None and stock < STOCK_TOP else {"unk": 1}
            if f and f.get("unk") != 1 and (f.get("o") == 0) == (group == 1):
                out.swap[sid] = stock
                continue
            out.swap[sid] = OWN + sid
            solid, tint = flags & 1, tints.get(colour)
            if group == 1:
                walk, shut, biome = tint or (NATURE, ROCK, BIOMES.index("caverna"))
                out._memo[OWN + sid] = ("g", shut if solid else walk, biome)
            elif solid and flags & 2 and (tint is None or tint[1] in (ROCK, WALL, BUILT)):
                out._memo[OWN + sid] = ("w", ROCK if tint and tint[1] == ROCK else WALL, 0)
            else:
                out._memo[OWN + sid] = ("-", 0, 0)
        if not out.swap:
            raise ValueError("Este items.otb não tem itens que a Forge leia.")
        return out

    def of(self, i: int) -> Tuple[str, int, int]:
        """(role, cell, biome): role g ground, w wall or rock or door on the tile, d decoration, - nothing, ? unknown"""
        hit = self._memo.get(i)
        if hit is None:
            hit = self._memo[i] = self._of(i)
        return hit

    def _of(self, i: int) -> Tuple[str, int, int]:
        f = self.facts(i) if self.ours or i < STOCK_TOP else {"unk": 1}
        if f.get("unk") == 1 or not f:
            return "?", 0, 0
        n, o, b = f.get("n") or "", f.get("o", 5), f.get("b")
        if i in OLD_GROUNDS:
            return ("g",) + OLD_GROUNDS[i]
        biome = next((BIOMES.index(k) for k, r in _BIOME_RE if r.search(n)), len(BIOMES) - 2)
        if o == 0:
            if re.search(r"void|gap|chasm|nothing special|strange colours|open sky", n):
                return "g", VOID, biome
            if _ROOF.search(n):
                return "g", VOID, biome
            if _LIQUID.search(n) and b:
                return "g", LIQUID, biome
            if b:
                return "g", WALL if _WALL.search(n) and not _ROCK.search(n) else ROCK, biome
            if _PAVE.search(n):
                return "g", PAVE, biome
            return "g", NATURE if _NATURE.search(n) and "tile" not in n and "wooden" not in n else BUILT, biome
        if _DOOR.search(n) and o != 1:
            return "w", DOOR, biome
        if o == 1:
            return "-", 0, 0
        if o in (2, 3, 5) and b and _WALL.search(n) and not _ROCK.search(n):
            return "w", WALL, biome
        if b and o == 2 and _ROCK.search(n):
            return "w", ROCK, biome
        if _ROOF.search(n):
            return "w", VOID, biome
        if o == 3 or f.get("pk") or f.get("fc") or f.get("hg") or f.get("unk") or not n or _NO_DECOR.search(n):
            return "-", 0, 0
        return "d", 0, 0


# ---------------------------------------------------------------- reading
def read_otb(raw: bytes) -> List[Tuple[int, int, int, int, int]]:
    """(server id, client id, group, flags, map colour) of each item of an items.otb"""
    out = []
    for m in re.finditer(rb"\xfe((?:\xfd.|[^\xfd\xfe\xff])*)", raw[4:], re.S):
        d = _UNESC.sub(rb"\1", m.group(1))
        if len(d) < 5 or d[0] > 20:
            continue
        got, q = {}, 5
        while q + 3 <= len(d):
            size = d[q + 1] | d[q + 2] << 8
            if size == 2 and q + 5 <= len(d):
                got[d[q]] = d[q + 3] | d[q + 4] << 8
            q += 3 + size
        if 0x10 in got and 0x11 in got:
            out.append((got[0x10], got[0x11], d[0], struct.unpack_from("<I", d, 1)[0], got.get(0x21, -1)))
    return out


class Window:
    __slots__ = ("cell", "biome", "house", "items", "seen", "unknown", "plain")

    def __init__(self) -> None:
        self.cell, self.biome, self.house = bytearray(W * W), bytearray(W * W), 0
        self.items: List[Tuple[int, int]] = []
        self.seen = self.unknown = 0
        self.plain = False  # from a minimap: only the lie of the land


def read_windows(d: bytes, kinds: Kinds, client_to_server: Optional[Dict[int, int]] = None,
                 tick: Optional[Callable[[int, int], None]] = None) -> Dict[Tuple[int, int, int], Window]:
    """an OTBM file as windows of cells; only ids and tile kinds are read, so every known file version works"""
    if len(d) < 16 or d[4] != 0xFE:
        raise ValueError("Isto não é um mapa OTBM.")
    head = _UNESC.sub(rb"\1", d[5:64])
    by_client = struct.unpack_from("<I", head, 1)[0] >= 4  # newer files carry client ids
    out: Dict[Tuple[int, int, int], Window] = {}
    of, size = kinds.of, len(d)
    ax = ay = az = 0
    win: Optional[Window] = None
    at, depth, tile_depth, start, esc, n = 0, 0, -1, -1, False, 0
    remap, swap = client_to_server or {}, kinds.swap

    def put(i: int) -> None:
        if by_client:
            i = remap.get(i, 65535)
        elif swap:
            i = swap.get(i, 65535)
        role, cell, biome = of(i)
        if role == "g":
            win.cell[at], win.biome[at] = cell, biome
        elif role == "w":
            old = win.cell[at]
            if cell == DOOR or old != DOOR:
                win.cell[at] = cell
        elif role == "d":
            win.items.append((at, i))
        elif role == "?":
            win.unknown += 1

    for m in _TOK.finditer(d):
        p = m.start()
        c = d[p]
        if c == 0xFD:
            esc = True
            continue
        if start >= 0:  # the bytes of the node that began at `start` end here
            raw = d[start + 1:p]
            if esc:
                raw = _UNESC.sub(rb"\1", raw)
            t = raw[0] if raw else -1
            if t == 6:
                if win is not None and depth == tile_depth + 1 and len(raw) > 2:
                    put(raw[1] | raw[2] << 8)
            elif t in (5, 14):
                win, tile_depth = None, depth
                if len(raw) >= 3:
                    x, y = ax + raw[1], ay + raw[2]
                    key = (az, x // W, y // W)
                    win = out.get(key)
                    if win is None:
                        win = out[key] = Window()
                    at = (y % W) * W + x % W
                    win.seen += 1
                    q = 3
                    if t == 14:
                        win.house += 1
                        q = 7
                    while q < len(raw):
                        if raw[q] == 3:
                            q += 5
                        elif raw[q] == 9 and q + 2 < len(raw):
                            put(raw[q + 1] | raw[q + 2] << 8)
                            q += 3
                        else:
                            break
            elif t == 4 and len(raw) >= 6:
                ax, ay, az = struct.unpack_from("<HHB", raw, 1)
                n += 1
                if tick and n % 256 == 0:
                    tick(p, size)
            esc = False
            start = -1
        if c == 0xFE:
            depth += 1
            start = p
        else:
            if depth == tile_depth:
                win = None
            depth -= 1
    return out


def _tints() -> Dict[int, Tuple[int, int, int]]:
    """map colour of a client minimap -> (cell one can walk on, cell one cannot, biome)"""
    b = BIOMES.index
    out = {24: (NATURE, NATURE, b("floresta")), 12: (NATURE, NATURE, b("floresta")), 121: (NATURE, ROCK, b("caverna")), 114: (NATURE, ROCK, b("caverna")),
           86: (NATURE, ROCK, b("caverna")), 207: (NATURE, ROCK, b("deserto")), 179: (NATURE, ROCK, b("gelo")), 30: (NATURE, LIQUID, b("pantano")),
           51: (NATURE, LIQUID, b("mar")), 192: (NATURE, LIQUID, b("lava")), 129: (BUILT, BUILT, b("pedra")), 215: (BUILT, BUILT, b("pedra")),
           210: (BUILT, BUILT, b("pedra")), 186: (BUILT, WALL, b("pedra")), 140: (NATURE, ROCK, b("pantano")), 0: (VOID, VOID, b("caverna"))}
    return out


def read_minimap(d: bytes) -> Dict[Tuple[int, int, int], Window]:
    """a client's saved minimap (.otmm) as windows: colour and walkable or not of each tile, so walls, water and rock but no item"""
    start, version = struct.unpack_from("<HH", d, 4) if len(d) > 12 else (0, 0)
    if d[:4] != b"OTMM" or version != 1 or not 12 <= start < len(d):
        raise ValueError("Este minimapa não é de um formato que a Forge lê.")
    out: Dict[Tuple[int, int, int], Window] = {}
    tints, pos = _tints(), start
    while pos + 7 <= len(d):
        bx, by, z, n = struct.unpack_from("<HHBH", d, pos)
        pos += 7
        if (bx, by, z) == (65535, 65535, 255) or n == 0:
            break
        try:
            z_ = zlib.decompressobj()
            raw = z_.decompress(d[pos:pos + n], 64 * 64 * 3)
        except zlib.error as e:
            raise ValueError("Minimapa com um pedaço estragado.") from e
        pos += n
        if len(raw) != 64 * 64 * 3:
            raise ValueError("Minimapa com um pedaço estragado.")
        for i in range(0, len(raw), 3):
            flags, colour = raw[i], raw[i + 1]
            if colour == 255 or not flags & 1:
                continue
            t = i // 3
            x, y = bx + t % 64, by + t // 64
            key = (z, x // W, y // W)
            win = out.get(key)
            if win is None:
                win = out[key] = Window()
                win.plain = True
            win.seen += 1
            tint = tints.get(colour)
            if tint is None:
                win.unknown += 1
                continue
            at = (y % W) * W + x % W
            win.cell[at], win.biome[at] = tint[1 if flags & 4 else 0], tint[2]
    return out


def windows_of(d: bytes, kinds: Kinds, remap: Optional[Dict[int, int]] = None,
               tick: Optional[Callable[[int, int], None]] = None) -> Dict[Tuple[int, int, int], Window]:
    return read_minimap(d) if d[:4] == b"OTMM" else read_windows(d, kinds, remap, tick)


def twins(a: bytes, b: bytes) -> bool:
    """two windows of the same place in two files: most of what either draws is open, shut or wet in both"""
    pairs = [(p, q) for p, q in zip(a.translate(SYM), b.translate(SYM)) if p != 1 or q != 1]
    return len(pairs) > 0 and sum(p == q for p, q in pairs) >= 0.6 * len(pairs)


# ---------------------------------------------------------------- learning
def new_model() -> Dict[str, Any]:
    return {"v": VERSION, "sources": {"maps": 0, "images": 0, "tiles": 0, "windows": 0}, "families": {}, "decor": {}}


def _family(m: Dict[str, Any], name: str) -> Dict[str, Any]:
    return m["families"].setdefault(name, {"windows": 0, "cells": [0] * 8, "biomes": {}, "mix": {}, "l1": {}, "l0": {}, "rooms": {}, "doors": {}, "corridors": {}, "buildings": {}, "parts": {}, "streets": {}})


def classify(cell: bytes, house: int, deep: bool) -> Optional[str]:
    n = Counter(cell)
    total = len(cell)
    opened = sum(n[c] for c in OPEN)
    if opened < total * 0.08:
        return None
    wall, rock, wet, wild, made = n[WALL] / total, (n[ROCK] + (n[VOID] if deep else 0)) / total, n[LIQUID] / total, n[NATURE] / total, (n[BUILT] + n[PAVE]) / total
    if deep:
        return "masmorra" if wall >= 0.05 and made > wild * 0.5 else "caverna" if wall < 0.05 and rock > 0.12 else None
    if house > total * 0.05 or (wall > 0.07 and n[PAVE] > total * 0.05):
        return "cidade"
    if wall > 0.05 and made > 0.08:
        return "estrutura"
    if 0.12 < wet < 0.92:
        return "costa"
    if rock > 0.15:
        return "montanha"
    return "natureza" if wild > 0.45 and wall < 0.03 else None


SYM = bytes([1, 0, 1, 1, 0, 0, 2, 0]) + bytes(248)  # the eight kinds as open 0, solid 1, liquid 2
RING = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))  # the eight neighbours, in the order of a key
FAR = ((0, -2), (-2, 0), (2, 0), (0, 2))


def coarse(sym: bytes) -> bytearray:
    """one cell per 3 x 3 block: open when four of its nine are, else what most of the rest is"""
    s = W // B
    out = bytearray(s * s)
    for by in range(s):
        for bx in range(s):
            i = by * B * W + bx * B
            nine = sym[i:i + 3] + sym[i + W:i + W + 3] + sym[i + 2 * W:i + 2 * W + 3]
            out[by * s + bx] = 0 if nine.count(0) >= 4 else 2 if nine.count(2) > nine.count(1) else 1
    return out


def _add(table: Dict[str, List[int]], key: str, cell: int) -> None:
    row = table.get(key)
    if row is None:
        row = table[key] = [0, 0, 0]
    row[cell] += 1


def _shape(f: Dict[str, Any], cell: bytes) -> None:
    """what a cell is, given what lies all round it: on the coarse picture (l1) and inside its blocks (l0)"""
    s = W // B
    sym = cell.translate(SYM)
    big = coarse(sym)
    _inc(f["mix"], f"{10 * sym.count(0) // len(sym)}x{10 * sym.count(2) // len(sym)}")
    ch = "012"
    ring, far = [b * s + a for a, b in RING], [b * s + a for a, b in FAR]
    for y in range(2, s - 2):
        for x in range(2, s - 2):
            i = y * s + x
            k = "".join([ch[big[i + a]] for a in ring])
            _add(f["l1"], k, big[i])
            _add(f["l1"], k + "".join([ch[big[i + a]] for a in far]), big[i])
    ring, far = [b * W + a for a, b in RING], [b * W + a for a, b in FAR]
    for y in range(3, W - 3):
        for x in range(3, W - 3):
            i = y * W + x
            k = ch[big[(y // B) * s + x // B]] + "".join([ch[sym[i + a]] for a in ring])
            _add(f["l0"], k, sym[i])


def _parts(cell: bytes, take: Set[int], eight: bool) -> List[List[int]]:
    """connected groups of the kinds in `take` that do not touch the window's edge"""
    seen = bytearray(W * W)
    step = (1, -1, W, -W) + ((W + 1, W - 1, -W + 1, -W - 1) if eight else ())
    out = []
    for i in range(W * W):
        if seen[i] or cell[i] not in take:
            continue
        seen[i] = 1
        group, whole = [i], True
        for q in group:
            x, y = q % W, q // W
            if x in (0, W - 1) or y in (0, W - 1):
                whole = False
                continue
            for a in step:
                k = q + a
                if not seen[k] and cell[k] in take:
                    seen[k] = 1
                    group.append(k)
        if whole:
            out.append(group)
    return out


def _box(g: Iterable[int]) -> Tuple[int, int, int, int]:
    xs, ys = [i % W for i in g], [i // W for i in g]
    return min(xs), min(ys), max(xs), max(ys)


def _inc(d: Dict[str, int], key: Any, n: int = 1) -> None:
    d[str(key)] = d.get(str(key), 0) + n


def _built(f: Dict[str, Any], cell: bytes) -> None:
    """rooms, corridors, doors, whole buildings and the streets between them"""
    for g in _parts(cell, {BUILT, NATURE, PAVE}, False):
        if not 4 <= len(g) <= 500:
            continue
        x0, y0, x1, y1 = _box(g)
        w, h, inside = x1 - x0 + 1, y1 - y0 + 1, set(g)
        rim = Counter(cell[i + a] for i in g for a in (1, -1, W, -W) if i + a not in inside)
        if rim[WALL] + rim[DOOR] < 0.75 * sum(rim.values()) or max(w, h) > 24:
            continue
        if min(w, h) <= 3 and max(w, h) >= 3 * min(w, h) and max(w, h) >= 7:
            _inc(f["corridors"], f"{min(w, h)}x{max(w, h)}")
            continue
        if min(w, h) < 2:
            continue
        _inc(f["rooms"], f"{w}x{h}x{min(9, 10 * len(g) // (w * h))}")
        _inc(f["doors"], min(6, rim[DOOR]))
    for g in _parts(cell, {BUILT, WALL, DOOR}, True):
        x0, y0, x1, y1 = _box(g)
        w, h = x1 - x0 + 1, y1 - y0 + 1
        walls = sum(cell[i] == WALL for i in g)
        if min(w, h) >= 5 and max(w, h) <= 34 and walls >= 0.15 * len(g):
            _inc(f["buildings"], f"{w}x{h}")
            inner = sum(1 for r in _parts(cell, {BUILT}, False) if len(r) >= 4 and x0 <= r[0] % W <= x1 and y0 <= r[0] // W <= y1)
            _inc(f["parts"], min(9, inner))
    for line in range(2, W - 2, 3):
        for step, base in ((1, line * W), (W, line)):
            run = 0
            for k in range(W):
                if cell[base + k * step] == PAVE:
                    run += 1
                else:
                    if 1 < run <= 9:
                        _inc(f["streets"], run)
                    run = 0


def learn_window(m: Dict[str, Any], w: Window, z: int, known: Set[str]) -> Optional[str]:
    cell = bytes(w.cell)
    if w.seen < W * W * 0.1 or w.unknown > w.seen * 0.08:
        return None
    deep = z > 7
    fam = classify(cell, w.house, deep)
    if fam is None or (w.plain and fam not in ORGANIC):  # a minimap shows no door and no house
        return None
    mark = hashlib.blake2b(cell, digest_size=8).hexdigest()
    if mark in known:  # the same place in two copies of a map counts once
        return None
    known.add(mark)
    f = _family(m, fam)
    f["windows"] += 1
    m["sources"]["windows"] += 1
    m["sources"]["tiles"] += w.seen
    for c, n in Counter(cell).items():
        f["cells"][c] += n
    vote = Counter(w.biome[i] for i in range(W * W) if cell[i] in OPEN or (cell[i] == LIQUID and w.biome[i] == BIOMES.index("lava")))
    biome = BIOMES[vote.most_common(1)[0][0]]
    _inc(f["biomes"], biome)
    if fam in ORGANIC:
        if deep or (z == 7 and cell.count(VOID) < 0.1 * len(cell)):  # an upper floor is mostly air
            _shape(f, cell)
    else:
        _built(f, cell)
    if w.plain:
        return fam
    # decoration: how many of each per cell beside a wall and per cell in the open
    d = m["decor"].setdefault(biome, {"cells": [0, 0], "items": {}})
    shut = (WALL, ROCK, VOID)
    near = bytearray(W * W)
    for i in range(W + 1, W * W - W - 1):
        if cell[i] in (BUILT, NATURE, PAVE):
            near[i] = 1 if any(cell[i + a] in shut for a in (1, -1, W, -W)) else 2
            d["cells"][near[i] - 1] += 1
    here = defaultdict(set)
    for i, sid in w.items:
        here[i].add(sid)
    for i, ids in here.items():
        if near[i]:
            for sid in ids:
                row = d["items"].setdefault(str(sid), [0, 0, 0])
                row[near[i] - 1] += 1
                # a piece of something bigger has another piece of it beside it, and those have ids close together
                if any(0 < abs(other - sid) <= 12 for a in (1, W, -1, -W) for other in here.get(i + a, ())):
                    row[2] += 1
    return fam


def learn_map(m: Dict[str, Any], raw: bytes, kinds: Kinds, known: Set[str], remap: Optional[Dict[int, int]] = None,
              tick: Optional[Callable[[int, int], None]] = None) -> Counter:
    got: Counter = Counter()
    windows = windows_of(raw, kinds, remap, (lambda a, b: tick(a, 2 * b)) if tick else None)
    for n, ((z, _x, _y), w) in enumerate(sorted(windows.items(), key=lambda kv: kv[0])):
        fam = learn_window(m, w, z, known)
        if fam:
            got[fam] += 1
        if tick and n % 32 == 0:
            tick(len(windows) + n, 2 * len(windows))
    if got:
        m["sources"]["maps"] += 1
    return got


# ---------------------------------------------------------------- models
def merge(a: Dict[str, Any], b: Dict[str, Any], times: int = 1) -> Dict[str, Any]:
    """adds the counters of b to a; `times` makes a small lesson count more"""
    def add(p: Any, q: Any) -> Any:
        if isinstance(q, dict):
            p = p if isinstance(p, dict) else {}
            for k, v in q.items():
                p[k] = add(p.get(k), v)
            return p
        if isinstance(q, list):
            p = p if isinstance(p, list) else [0] * len(q)
            return [x + y * times for x, y in zip(p, q)]
        return (p or 0) + q * times
    if b.get("v") != VERSION:
        raise ValueError("Modelo de outra versão.")
    for k, v in b["sources"].items():
        a["sources"][k] = a["sources"].get(k, 0) + v
    add(a["families"], b["families"])
    add(a["decor"], b["decor"])
    return a


def prune(m: Dict[str, Any], keep: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
    """the parts of a model that carry weight; a rare context falls back to a shorter one when it is used"""
    k = keep or KEEP
    for f in m["families"].values():
        for t in ("l1", "l0"):
            rows = sorted(f[t].items(), key=lambda kv: (-sum(kv[1]), kv[0]))
            f[t] = {a: b for a, b in rows[:k[t]] if sum(b) >= 3}
        for t in ("rooms", "buildings", "corridors"):
            f[t] = dict(sorted(f[t].items(), key=lambda kv: (-kv[1], kv[0]))[:k["sizes"]])
    for d in m["decor"].values():
        good = [(i, v) for i, v in d["items"].items() if v[0] + v[1] >= 12 and v[2] < 0.7 * (v[0] + v[1])]
        d["items"] = dict(sorted(good, key=lambda kv: (-kv[1][0] - kv[1][1], int(kv[0])))[:k["decor"]])
    return m


def problems(m: Any) -> List[str]:
    """why a model file is not one of ours: counters only, known names only"""
    out: List[str] = []
    if not isinstance(m, dict) or m.get("v") != VERSION or set(m) - {"v", "sources", "families", "decor", "looks"}:
        return ["não é um modelo desta versão"]
    if set(m["families"]) - set(FAMILIES) or set(m["decor"]) - set(BIOMES):
        out.append("família ou bioma desconhecido")
    for f in m["families"].values():
        for t in ("l1", "l0"):
            if any(not re.fullmatch(r"[0-2]{8,12}", k) or len(v) != 3 for k, v in f[t].items()):
                out.append("contador de forma inválido")
        if any(not re.fullmatch(r"\d+(x\d+){1,2}", k) for t in ("rooms", "buildings", "corridors", "mix") for k in f[t]):
            out.append("tamanho inválido")
    return out
