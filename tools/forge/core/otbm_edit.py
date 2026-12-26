"""OTBM document for the Forge map editor (stdlib only).

An `OtbmDoc` keeps the file's bytes and an index of its tile areas. A tile is decoded only when somebody asks for it, an
edit lives beside the file, and `to_bytes()` writes an untouched area, tile, town or waypoint back byte for byte.

A tile is `[flags, house_id, items]`. An item is its id, or a dict when it carries anything more:
    i id · n count/charges byte · a action id · u unique id · t text · s description · to [x, y, z] · dp depot id
    dr house door id · ch charges (u16) · rc rune charges · c contents · r the attributes we do not read, as hex
"""
from __future__ import annotations

import re
import struct
import xml.etree.ElementTree as ET
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple
from xml.sax.saxutils import quoteattr

START, END, ESC = 0xFE, 0xFF, 0xFD
N_ROOT, N_DATA, N_AREA, N_TILE, N_ITEM, N_TOWNS, N_TOWN, N_HOUSETILE, N_WAYPOINTS, N_WAYPOINT = 0, 2, 4, 5, 6, 12, 13, 14, 15, 16
A_DESC, A_FLAGS, A_AID, A_UID, A_TEXT, A_IDESC, A_TELE, A_ITEM, A_DEPOT = 1, 3, 4, 5, 6, 7, 8, 9, 10
A_SPAWN, A_RUNE, A_HOUSE, A_DOOR, A_COUNT, A_CHARGES = 11, 12, 13, 14, 15, 22
FLAG_PZ, FLAG_NOPVP, FLAG_NOLOGOUT, FLAG_PVP = 1, 4, 8, 16

_TOK = re.compile(rb"\xfd.|\xfe|\xff", re.S)
_UNESC = re.compile(rb"\xfd(.)", re.S)
_ESC_CH = re.compile(rb"[\xfd\xfe\xff]")

Pos = Tuple[int, int, int]
Tile = List[Any]


class OtbmError(ValueError):
    pass


def unescape(b: bytes) -> bytes:
    return _UNESC.sub(rb"\1", b) if b"\xfd" in b else b


def escape(b: bytes) -> bytes:
    return _ESC_CH.sub(lambda m: b"\xfd" + m.group(), b)


def node(ntype: int, payload: bytes, children: bytes = b"") -> bytes:
    return b"\xfe" + escape(bytes([ntype]) + payload) + children + b"\xff"


def _s(text: str) -> bytes:
    raw = text.encode("latin-1", "replace")[:65535]
    return struct.pack("<H", len(raw)) + raw


def _props_end(d: bytes, p: int) -> int:
    """end of a node's own bytes: the next unescaped START or END"""
    for m in _TOK.finditer(d, p):
        if len(m.group()) == 1:
            return m.start()
    raise OtbmError("arquivo cortado no meio de um nó")


def children(d: bytes, start: int) -> Iterator[Tuple[int, int, int, int]]:
    """(type, start, props end, end past END) of each direct child of the node that begins at `start`"""
    depth, cs, pe = 0, -1, -1
    for m in _TOK.finditer(d, start):
        t = m.group()
        if len(t) == 2:
            continue
        p = m.start()
        if depth == 2 and pe < 0:
            pe = p
        if t == b"\xfe":
            depth += 1
            if depth == 2:
                cs, pe = p, -1
        else:
            if depth == 2:
                yield d[cs + 1], cs, pe, p + 1
            depth -= 1
            if depth == 0:
                return
    raise OtbmError("arquivo cortado: falta fechar um nó")


# ---------------------------------------------------------------- items
def _read_item(d: bytes, start: int, pend: int, end: int) -> Any:
    p = unescape(d[start + 2:pend])
    if len(p) < 2:
        raise OtbmError("item sem id")
    out: Dict[str, Any] = {"i": struct.unpack_from("<H", p, 0)[0]}
    k = 2
    while k < len(p):
        a, q = p[k], k + 1
        try:
            if a in (A_AID, A_UID, A_DEPOT, A_CHARGES):
                out[{A_AID: "a", A_UID: "u", A_DEPOT: "dp", A_CHARGES: "ch"}[a]] = struct.unpack_from("<H", p, q)[0]
                q += 2
            elif a in (A_TEXT, A_IDESC):
                n = struct.unpack_from("<H", p, q)[0]
                if q + 2 + n > len(p):
                    raise IndexError
                out["t" if a == A_TEXT else "s"] = p[q + 2:q + 2 + n].decode("latin-1")
                q += 2 + n
            elif a == A_TELE:
                out["to"] = list(struct.unpack_from("<HHB", p, q))
                q += 5
            elif a in (A_COUNT, A_DOOR, A_RUNE):
                out[{A_COUNT: "n", A_DOOR: "dr", A_RUNE: "rc"}[a]] = p[q]
                q += 1
            else:
                raise IndexError
        except (IndexError, struct.error):
            out["r"] = p[k:].hex()
            break
        k = q
    if end - pend > 1:
        c = [_read_item(d, *n[1:]) for n in children(d, start) if n[0] == N_ITEM]
        if c:
            out["c"] = c
    return out["i"] if len(out) == 1 else out


def item_id(it: Any) -> int:
    return it if isinstance(it, int) else int(it["i"])


def _u(v: Any, top: int) -> int:
    v = int(v)
    if not 0 <= v <= top:
        raise OtbmError(f"valor fora do limite: {v}")
    return v


def write_item(it: Any) -> bytes:
    if isinstance(it, int):
        return node(N_ITEM, struct.pack("<H", _u(it, 65535)))
    b = struct.pack("<H", _u(it["i"], 65535))
    if it.get("n") is not None:
        b += bytes([A_COUNT, _u(it["n"], 255)])
    for key, attr in (("a", A_AID), ("u", A_UID), ("dp", A_DEPOT), ("ch", A_CHARGES)):
        if it.get(key):
            b += bytes([attr]) + struct.pack("<H", _u(it[key], 65535))
    for key, attr in (("t", A_TEXT), ("s", A_IDESC)):
        if it.get(key):
            b += bytes([attr]) + _s(str(it[key]))
    if it.get("to"):
        x, y, z = it["to"]
        b += bytes([A_TELE]) + struct.pack("<HHB", _u(x, 65535), _u(y, 65535), _u(z, 15))
    for key, attr in (("dr", A_DOOR), ("rc", A_RUNE)):
        if it.get(key):
            b += bytes([attr, _u(it[key], 255)])
    if it.get("r"):
        b += bytes.fromhex(it["r"])
    return node(N_ITEM, b, b"".join(write_item(c) for c in it.get("c") or []))


# ---------------------------------------------------------------- tiles
def _read_tile(d: bytes, ntype: int, start: int, pend: int, end: int) -> Tile:
    p = unescape(d[start + 2:pend])
    k, house, flags = 2, 0, 0
    items: List[Any] = []
    if ntype == N_HOUSETILE:
        house = struct.unpack_from("<I", p, 2)[0]
        k = 6
    while k < len(p):
        if p[k] == A_FLAGS:
            flags = struct.unpack_from("<I", p, k + 1)[0]
            k += 5
        elif p[k] == A_ITEM:
            items.append(struct.unpack_from("<H", p, k + 1)[0])
            k += 3
        else:
            raise OtbmError(f"atributo de tile desconhecido: {p[k]}")
    if end - pend > 1:
        items += [_read_item(d, *n[1:]) for n in children(d, start) if n[0] == N_ITEM]
    return [flags, house, items]


def write_tile(pos: Pos, tile: Tile) -> bytes:
    flags, house, items = tile
    b = bytes([pos[0] & 255, pos[1] & 255])
    if house:
        b += struct.pack("<I", int(house))
    if flags:
        b += bytes([A_FLAGS]) + struct.pack("<I", int(flags))
    rest = list(items)
    if rest and isinstance(rest[0], int):
        b += bytes([A_ITEM]) + struct.pack("<H", _u(rest.pop(0), 65535))
    return node(N_HOUSETILE if house else N_TILE, b, b"".join(write_item(i) for i in rest))


def check_tile(tile: Any) -> Tile:
    """a tile from the browser, checked before it reaches the document"""
    if not (isinstance(tile, list) and len(tile) == 3 and isinstance(tile[2], list) and len(tile[2]) <= 255):
        raise OtbmError("tile inválido")
    out: Tile = [_u(tile[0], 0xFFFFFFFF), _u(tile[1], 0xFFFFFFFF), tile[2]]
    try:
        write_tile((0, 0, 0), out)
    except (TypeError, KeyError, IndexError, AttributeError) as exc:
        raise OtbmError("tile inválido") from exc
    return out


class OtbmDoc:
    def __init__(self, raw: Optional[bytes] = None, width: int = 1024, height: int = 1024, version: int = 2,
                 items_major: int = 3, items_minor: int = 57, name: str = "mapa") -> None:
        self.areas: Dict[Pos, List[Tuple[int, int, int]]] = {}
        self._spans: Dict[Tuple[int, int, int], Dict[Pos, Tuple[int, int, int, int]]] = {}
        self.edits: Dict[Pos, Optional[Tile]] = {}
        self.towns: List[Dict[str, Any]] = []
        self.waypoints: List[Dict[str, Any]] = []
        self.meta_dirty = self.towns_dirty = self.waypoints_dirty = False
        if raw is None:
            raw = b"\0\0\0\0" + node(N_ROOT, struct.pack("<IHHII", version, width, height, items_major, items_minor), node(
                N_DATA, bytes([A_DESC]) + _s("Cinders Forge") + bytes([A_SPAWN]) + _s(f"{name}-spawn.xml")
                + bytes([A_HOUSE]) + _s(f"{name}-house.xml"), node(N_TOWNS, b"") + node(N_WAYPOINTS, b"")))
        self.raw = raw
        self._index()

    def _index(self) -> None:
        d = self.raw
        if len(d) < 24 or d[4] != START or d[5] not in (N_ROOT, 1):  # some older editors number the root node 1
            raise OtbmError("não é um arquivo OTBM")
        root_end = _props_end(d, 6)
        head = unescape(d[6:root_end])
        if len(head) < 16:
            raise OtbmError("cabeçalho OTBM curto")
        self.version, self.width, self.height, self.items_major, self.items_minor = struct.unpack_from("<IHHII", head, 0)
        if self.version == 0:
            raise OtbmError("OTBM versão 1 (contagem dentro do item) não é suportado; salve em versão 2 ou maior")
        if d[root_end] != START or d[root_end + 1] != N_DATA:
            raise OtbmError("OTBM sem dados de mapa")
        self._data = root_end
        self._data_props = _props_end(d, root_end + 2)
        p, k = unescape(d[root_end + 2:self._data_props]), 0
        self.descriptions: List[str] = []
        self.spawnfile = self.housefile = ""
        self._other_attrs = b""
        while k + 3 <= len(p):
            n = struct.unpack_from("<H", p, k + 1)[0]
            txt = p[k + 3:k + 3 + n].decode("latin-1")
            if p[k] == A_DESC:
                self.descriptions.append(txt)
            elif p[k] == A_SPAWN:
                self.spawnfile = txt
            elif p[k] == A_HOUSE:
                self.housefile = txt
            else:
                self._other_attrs = p[k:]
                break
            k += 3 + n
        self._other: List[Tuple[int, int, int]] = []
        for t, s, pe, e in children(d, root_end):
            if t == N_AREA:
                ax, ay, az = struct.unpack_from("<HHB", unescape(d[s + 2:pe]), 0)
                self.areas.setdefault((ax >> 8, ay >> 8, az), []).append((s, pe, e))
            else:
                self._other.append((t, s, e))
                if t == N_TOWNS:
                    for t2, s2, p2, _e2 in children(d, s):
                        if t2 == N_TOWN:
                            q = unescape(d[s2 + 2:p2])
                            n = struct.unpack_from("<H", q, 4)[0]
                            self.towns.append({"id": struct.unpack_from("<I", q, 0)[0], "name": q[6:6 + n].decode("latin-1"),
                                               "pos": list(struct.unpack_from("<HHB", q, 6 + n))})
                elif t == N_WAYPOINTS:
                    for t2, s2, p2, _e2 in children(d, s):
                        if t2 == N_WAYPOINT:
                            q = unescape(d[s2 + 2:p2])
                            n = struct.unpack_from("<H", q, 0)[0]
                            self.waypoints.append({"name": q[2:2 + n].decode("latin-1"),
                                                   "pos": list(struct.unpack_from("<HHB", q, 2 + n))})

    # ---- reading
    def _area(self, key: Pos) -> Dict[Pos, Tuple[int, int, int, int]]:
        hit = self._spans.get(key)
        if hit is not None:
            return hit
        d, out = self.raw, {}
        for s, pe, _e in self.areas.get(key, []):
            ax, ay, az = struct.unpack_from("<HHB", unescape(d[s + 2:pe]), 0)
            for t, ts, tp, te in children(d, s):
                if t in (N_TILE, N_HOUSETILE):
                    xy = unescape(d[ts + 2:ts + 6])
                    out[(ax + xy[0], ay + xy[1], az)] = (t, ts, tp, te)
        self._spans[key] = out
        return out

    def get(self, pos: Pos) -> Optional[Tile]:
        if pos in self.edits:
            return self.edits[pos]
        s = self._area((pos[0] >> 8, pos[1] >> 8, pos[2])).get(pos)
        return _read_tile(self.raw, *s) if s else None

    def set(self, pos: Pos, tile: Optional[Tile]) -> None:
        x, y, z = pos
        if not (0 <= x <= 65535 and 0 <= y <= 65535 and 0 <= z <= 15):
            raise OtbmError(f"posição fora do mapa: {pos}")
        self.edits[pos] = tile if tile and (tile[0] or tile[1] or tile[2]) else None

    def chunk(self, cx: int, cy: int, z: int, size: int = 32) -> List[List[Any]]:
        """[[index in the chunk, flags, house, items], ...] of one size x size block"""
        x0, y0 = cx * size, cy * size
        spans = self._area((x0 >> 8, y0 >> 8, z))
        out = []
        for j in range(size):
            for i in range(size):
                pos = (x0 + i, y0 + j, z)
                if pos in self.edits:
                    t = self.edits[pos]
                else:
                    s = spans.get(pos)
                    t = _read_tile(self.raw, *s) if s else None
                if t:
                    out.append([j * size + i] + t)
        return out

    def area_keys(self) -> List[Pos]:
        return sorted(set(self.areas) | {(x >> 8, y >> 8, z) for x, y, z in self.edits}, key=lambda k: (k[2], k[1], k[0]))

    def tiles(self, progress: Optional[Callable[[int, int], None]] = None) -> Iterator[Tuple[Pos, Tile]]:
        """every tile of the map, area by area (a decoded area is dropped again)"""
        keys = self.area_keys()
        by_area: Dict[Pos, List[Pos]] = {}
        for p in self.edits:
            by_area.setdefault((p[0] >> 8, p[1] >> 8, p[2]), []).append(p)
        for n, key in enumerate(keys):
            cached = key in self._spans
            for pos, s in list(self._area(key).items()):
                if pos not in self.edits:
                    yield pos, _read_tile(self.raw, *s)
            for pos in by_area.get(key, []):
                t = self.edits[pos]
                if t:
                    yield pos, t
            if not cached:
                self._spans.pop(key, None)
            if progress:
                progress(n + 1, len(keys))

    def bounds(self) -> Dict[str, Any]:
        """first look at the map: the box of its areas a floor, and a point to open the view on"""
        floors: Dict[int, List[int]] = {}
        for ax, ay, z in self.area_keys():
            b = floors.setdefault(z, [ax * 256, ay * 256, ax * 256 + 255, ay * 256 + 255])
            b[0], b[1] = min(b[0], ax * 256), min(b[1], ay * 256)
            b[2], b[3] = max(b[2], ax * 256 + 255), max(b[3], ay * 256 + 255)
        start: Optional[List[int]] = list(self.towns[0]["pos"]) if self.towns else None
        if start is None:
            for key in sorted(self.areas, key=lambda k: abs(k[2] - 7)):
                ps = list(self._area(key))
                if ps:
                    start = list(ps[len(ps) // 2])
                    break
        return {"floors": {str(z): b for z, b in floors.items()}, "start": start or [self.width // 2, self.height // 2, 7]}

    # ---- writing
    def to_bytes(self) -> bytes:
        d, out = self.raw, [self.raw[:4]]
        if self.meta_dirty:
            out.append(b"\xfe" + escape(bytes([N_ROOT]) + struct.pack(
                "<IHHII", self.version, self.width, self.height, self.items_major, self.items_minor)))
            p = b"".join(bytes([A_DESC]) + _s(x) for x in self.descriptions)
            if self.spawnfile:
                p += bytes([A_SPAWN]) + _s(self.spawnfile)
            if self.housefile:
                p += bytes([A_HOUSE]) + _s(self.housefile)
            out.append(b"\xfe" + escape(bytes([N_DATA]) + p + self._other_attrs))
        else:
            out.append(d[4:self._data_props])
        changed: Dict[Pos, Dict[Pos, Optional[Tile]]] = {}
        for pos, t in self.edits.items():
            changed.setdefault((pos[0] >> 8, pos[1] >> 8, pos[2]), {})[pos] = t
        spans = sorted((s, e, key) for key, lst in self.areas.items() for s, _p, e in lst)
        done = set()
        for s, e, key in spans:
            if key not in changed:
                out.append(d[s:e])
            elif key not in done:
                done.add(key)
                out.append(self._area_bytes(key, changed[key]))
        for key in sorted(set(changed) - done):
            out.append(self._area_bytes(key, changed[key]))
        towns = waypoints = False
        for t, s, e in self._other:
            if t == N_TOWNS and self.towns_dirty:
                out.append(self._towns_bytes())
                towns = True
            elif t == N_WAYPOINTS and self.waypoints_dirty:
                out.append(self._waypoints_bytes())
                waypoints = True
            else:
                out.append(d[s:e])
        if self.towns_dirty and not towns:
            out.append(self._towns_bytes())
        if self.waypoints_dirty and not waypoints:
            out.append(self._waypoints_bytes())
        out.append(b"\xff\xff")
        return b"".join(out)

    def _area_bytes(self, key: Pos, changed: Dict[Pos, Optional[Tile]]) -> bytes:
        body = [self.raw[s:e] for pos, (_t, s, _p, e) in self._area(key).items() if pos not in changed]
        body += [write_tile(pos, t) for pos, t in sorted(changed.items(), key=lambda kv: kv[0]) if t]
        if not body:
            return b""
        return node(N_AREA, struct.pack("<HHB", key[0] << 8, key[1] << 8, key[2]), b"".join(body))

    def _towns_bytes(self) -> bytes:
        return node(N_TOWNS, b"", b"".join(node(N_TOWN, struct.pack("<I", int(t["id"])) + _s(t["name"]) + struct.pack(
            "<HHB", *[int(v) for v in t["pos"]])) for t in self.towns))

    def _waypoints_bytes(self) -> bytes:
        return node(N_WAYPOINTS, b"", b"".join(node(N_WAYPOINT, _s(w["name"]) + struct.pack(
            "<HHB", *[int(v) for v in w["pos"]])) for w in self.waypoints))


# ---------------------------------------------------------------- the two XML files beside a map
def read_spawns(raw: bytes) -> List[Dict[str, Any]]:
    """[{x, y, z, r, m: [[name, dx, dy, seconds, npc, direction], ...]}]; a creature without a direction faces north (0), as on the server.
    Marks the install tools put on a tag (chaoshunt, chaoscontent ...) stay: `a` of the spawn, a seventh value of the creature"""
    out = []
    for sp in ET.fromstring(raw).findall("spawn"):
        g = sp.get
        rec = {"x": int(g("centerx") or 0), "y": int(g("centery") or 0), "z": int(g("centerz") or 7), "r": int(g("radius") or 1), "m": []}
        marks = {k: v for k, v in sp.attrib.items() if k not in ("centerx", "centery", "centerz", "radius")}
        if marks:
            rec["a"] = marks
        for m in sp:
            if m.tag in ("monster", "npc") and m.get("name"):
                rec["m"].append([m.get("name"), int(m.get("x") or 0), int(m.get("y") or 0), int(m.get("spawntime") or 60),
                                 1 if m.tag == "npc" else 0, int(m.get("direction") or 0)])
                marks = {k: v for k, v in m.attrib.items() if k not in ("name", "x", "y", "z", "spawntime", "direction")}
                if marks:
                    rec["m"][-1].append(marks)
        out.append(rec)
    return out


def _marks(rows: Dict[str, Any]) -> str:
    if not all(re.fullmatch(r"[A-Za-z_][\w.-]*", k) for k in rows):
        raise ValueError("Marca de spawn inválida.")
    return "".join(f" {k}={quoteattr(str(v))}" for k, v in rows.items())


def write_spawns(spawns: List[Dict[str, Any]]) -> bytes:
    o = ['<?xml version="1.0"?>', "<spawns>"]
    for s in spawns:
        o.append('\t<spawn centerx="%d" centery="%d" centerz="%d" radius="%d"%s>' % (s["x"], s["y"], s["z"], s["r"], _marks(s.get("a") or {})))
        for name, dx, dy, secs, npc, direction, *more in s["m"]:
            o.append('\t\t<%s name=%s x="%d" y="%d" z="%d" spawntime="%d"%s%s />' % (
                "npc" if npc else "monster", quoteattr(str(name)), dx, dy, s["z"], secs,
                "" if int(direction) == 0 else ' direction="%d"' % int(direction), _marks(more[0]) if more else ""))
        o.append("\t</spawn>")
    return ("\n".join(o + ["</spawns>", ""])).encode("utf-8")


def read_houses(raw: bytes) -> List[Dict[str, Any]]:
    out = []
    for h in ET.fromstring(raw).findall("house"):
        rec: Dict[str, Any] = {"id": int(h.get("houseid") or 0), "name": h.get("name") or "",
                               "entry": [int(h.get(k) or 0) for k in ("entryx", "entryy", "entryz")],
                               "rent": int(h.get("rent") or 0), "town": int(h.get("townid") or 0)}
        if (h.get("guildhall") or "").lower() in ("1", "true"):
            rec["guild"] = True
        out.append(rec)
    return out


def write_houses(houses: List[Dict[str, Any]], sizes: Optional[Dict[int, int]] = None) -> bytes:
    o = ['<?xml version="1.0"?>', "<houses>"]
    for h in houses:
        o.append('\t<house name=%s houseid="%d" entryx="%d" entryy="%d" entryz="%d" rent="%d" townid="%d" size="%d"%s />' % (
            quoteattr(str(h["name"])), h["id"], *h["entry"], h.get("rent") or 0, h.get("town") or 0,
            (sizes or {}).get(h["id"], 0), ' guildhall="true"' if h.get("guild") else ""))
    return ("\n".join(o + ["</houses>", ""])).encode("utf-8")
