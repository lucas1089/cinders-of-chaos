"""What the map editor works out over the whole map for its aids (O1345): the open map beside another version of it, the way between two
points, ids nobody uses yet, and the faults that the first look of `_diagnose` does not cover. Each function takes the EditorStore."""
from __future__ import annotations

import heapq
import re
from collections import Counter, defaultdict
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

from . import editor_catalog as cat
from .otbm_edit import OtbmDoc, Pos, Tile, _read_tile, item_id

Tick = Callable[[int, int], None]
CELL = 16  # differences closer than this belong to one region
MOST_MARKS = 60000  # tiles marked on the page; every region keeps its true count
FIRST_ID = 1000  # lower unique ids are left to the engine and the base server
UID_RE = re.compile(r"\b(?:uid|uniqueid)\s*(?:\(|=)\s*\{?\s*([\d,\s]{1,400})", re.I)
AID_RE = re.compile(r"\b(?:aid|actionid)\s*(?:\(|=)\s*\{?\s*([\d,\s]{1,400})", re.I)
PILE = 10  # the client draws and lets a player reach ten things of a tile
DOWN, UP = "down", "up"


# ---------------------------------------------------------------- two versions of a map
def _who(spawns: Iterable[Dict[str, Any]]) -> Dict[Pos, List[Tuple[Any, ...]]]:
    out: Dict[Pos, List[Tuple[Any, ...]]] = defaultdict(list)
    for s in spawns:
        for m in s["m"]:
            out[(s["x"] + m[1], s["y"] + m[2], s["z"])].append((m[0], m[3], m[4]))
    return {p: sorted(v) for p, v in out.items()}


def changes(mine: OtbmDoc, other: OtbmDoc, spawns: List[Dict[str, Any]], theirs: List[Dict[str, Any]], tick: Tick) -> Dict[Pos, str]:
    """position -> new (only in the other map), gone (only in the open one), tile, creature"""
    out: Dict[Pos, str] = {}
    keys = sorted(set(mine.area_keys()) | set(other.area_keys()))
    edited: Dict[Pos, Set[Pos]] = defaultdict(set)
    for p in list(mine.edits):
        edited[(p[0] >> 8, p[1] >> 8, p[2])].add(p)
    for n, key in enumerate(keys):
        tick(n, len(keys))
        ra, rb = (b"".join(d.raw[s:e] for s, _p, e in d.areas.get(key, [])) for d in (mine, other))
        if ra == rb and key not in edited:
            continue  # the same bytes: nothing to decode
        cached = key in mine._spans
        a, b = mine._area(key), other._area(key)
        here = edited.get(key, set())
        for p in set(a) | set(b) | here:
            sa, sb = a.get(p), b.get(p)
            if p not in here and sa and sb and mine.raw[sa[1]:sa[3]] == other.raw[sb[1]:sb[3]]:
                continue
            ta, tb = mine.get(p), other.get(p)
            if ta != tb:
                out[p] = "new" if ta is None else "gone" if tb is None else "tile"
        other._spans.pop(key, None)
        if not cached:
            mine._spans.pop(key, None)
    wa, wb = _who(spawns), _who(theirs)
    for p in set(wa) | set(wb):
        if p not in out and wa.get(p) != wb.get(p):
            out[p] = "creature"
    return out


def regions(diff: Dict[Pos, str]) -> List[Dict[str, Any]]:
    """the differences that lie together on a floor, the biggest first"""
    cells: Dict[Pos, List[Pos]] = defaultdict(list)
    for p in diff:
        cells[(p[0] // CELL, p[1] // CELL, p[2])].append(p)
    left, out = set(cells), []
    while left:
        todo, mine = [left.pop()], []
        while todo:
            c = todo.pop()
            mine.extend(cells[c])
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    q = (c[0] + i, c[1] + j, c[2])
                    if q in left:
                        left.discard(q)
                        todo.append(q)
        xs, ys = [p[0] for p in mine], [p[1] for p in mine]
        out.append({"box": [min(xs), min(ys), max(xs), max(ys), mine[0][2]], "n": len(mine), "kinds": dict(Counter(diff[p] for p in mine)), "tiles": sorted(mine), "how": [diff[p] for p in sorted(mine)]})
    return sorted(out, key=lambda r: (-r["n"], r["box"][4], r["box"]))


def compare(store: Any, q: Dict[str, Any], tick: Tick) -> Dict[str, Any]:
    """q.name: a map of the editor, q.backup: a restore point of the open one; else the file just uploaded"""
    d = store._need()
    if q.get("backup"):
        folder = store._dir(store.name) / "backups"
        if str(q["backup"]) not in {b["id"] for b in store.backups(store.name)}:
            raise ValueError("Ponto de restauração não encontrado.")
        doc, spawns, houses = store._read_set(folder / str(q["backup"]) / f"{store.name}.otbm")
        store.other = (doc, spawns, houses, str(q.get("label") or "ponto de restauração"))
    elif q.get("name"):
        from .editor_store import clean_name
        n = clean_name(str(q["name"]))
        store.other = (*store._read_set(store._dir(n) / f"{n}.otbm"), n)
    if store.other is None:
        raise ValueError("Escolha antes o mapa para comparar.")
    doc, spawns, houses, label = store.other
    store.diff = regions(changes(d, doc, store.spawns, spawns, tick))
    left, rows = MOST_MARKS, []
    for i, r in enumerate(store.diff):
        show = r["tiles"][:left]
        left -= len(show)
        rows.append({"id": i, "box": r["box"], "n": r["n"], "kinds": r["kinds"], "at": [[*p, k] for p, k in zip(show, r["how"])]})
    return {"label": label, "regions": rows, "total": sum(r["n"] for r in rows), "houses": len(houses), "rev": store.rev}


def see(store: Any, n: int) -> Dict[str, Any]:
    """the tiles of one region as the other map has them, for a look before it is brought"""
    if store.other is None or not 0 <= n < len(store.diff):
        raise ValueError("Compare os mapas de novo.")
    tiles = store.diff[n]["tiles"]
    return {"tiles": [[*p, *(store.other[0].get(p) or [])] for p in tiles[:12000]], "more": max(0, len(tiles) - 12000)}


def take(store: Any, q: Dict[str, Any], tick: Tick) -> Dict[str, Any]:
    """brings the chosen regions of the other map into the open one: tiles, creatures, and the record of a house the open map lacks"""
    d = store._need()
    if store.other is None or not store.diff:
        raise ValueError("Compare os mapas de novo.")
    chosen = {int(i) for i in q.get("ids") or []}
    want: Set[Pos] = {p for i, r in enumerate(store.diff) if i in chosen for p in r["tiles"]}
    if not want:
        raise ValueError("Escolha ao menos uma região.")
    doc, theirs, houses, label = store.other
    after: Dict[Pos, Optional[Tile]] = {}
    for n, p in enumerate(sorted(want)):
        if not (p[0] < d.width and p[1] < d.height):
            raise ValueError(f"O outro mapa é maior que este: {', '.join(map(str, p))} fica fora.")
        if d.get(p) != doc.get(p):
            after[p] = doc.get(p)
        if not n % 2000:
            tick(n, len(want))

    def part(spawns: List[Dict[str, Any]], inside: bool) -> List[Dict[str, Any]]:
        out = []
        for s in spawns:
            m = [c for c in s["m"] if ((s["x"] + c[1], s["y"] + c[2], s["z"]) in want) == inside]
            if m or (not s["m"] and not inside):
                out.append({**s, "m": m})
        return out

    spawns = part(store.spawns, False) + part(theirs, True)
    used, have = {t[1] for t in after.values() if t and t[1]}, {h["id"] for h in store.houses}
    homes = [h for h in houses if h["id"] in used - have]
    return {**store._bulk(f"trazer de {label}", after, spawns, store.houses + homes if homes else None), "houses_new": len(homes)}


# ---------------------------------------------------------------- the way between two points
def graph(store: Any, tick: Tick) -> Tuple[Set[Pos], Set[Pos], Dict[Pos, List[Pos]], Set[Pos]]:
    """(tiles a player can stand on, the ones that may lead to another floor, teleports, doors); a door counts as open"""
    walk: Set[Pos] = set()
    change: Set[Pos] = set()
    doors: Set[Pos] = set()
    ways: Dict[Pos, List[Pos]] = {}
    door = {i for i, r in store.items.items.items() if "door" in (r.get("name") or "").lower()}
    d = store._need()
    seen: Dict[bytes, Tuple[bool, bool, bool, List[Pos]]] = {}  # tiles with the same bytes after their place say the same

    def read(t: Tile) -> Tuple[bool, bool, bool, List[Pos]]:
        ids = [item_id(i) for i in t[2]]
        ok, ch = store._walk_info([i for i in ids if i not in door])
        return ok, ch, any(i in door for i in ids), [tuple(i["to"]) for i in t[2] if isinstance(i, dict) and i.get("to") and any(i["to"])]  # type: ignore[misc]

    def keep(pos: Pos, of: Tuple[bool, bool, bool, List[Pos]]) -> None:
        if of[0]:
            walk.add(pos)
        if of[1]:
            change.add(pos)
        if of[2]:
            doors.add(pos)
        if of[3]:
            ways[pos] = list(of[3])

    keys = d.area_keys()
    edits = dict(d.edits)
    for n, key in enumerate(keys):
        cached = key in d._spans
        for pos, (kind, start, props, end) in list(d._area(key).items()):
            if pos in edits:
                continue
            raw = d.raw[start:end]
            cut = raw[:2] + raw[4:] if b"\xfd" not in raw[2:4] else raw  # its two bytes of place out; an escaped one is read alone
            of = seen.get(cut)
            if of is None:
                of = seen[cut] = read(_read_tile(d.raw, kind, start, props, end))
            keep(pos, of)
        if not cached:
            d._spans.pop(key, None)
        tick(n + 1, len(keys))
    for pos, t in edits.items():
        if t:
            keep(pos, read(t))
    return walk, change, ways, doors


def path(store: Any, q: Dict[str, Any], tick: Tick) -> Dict[str, Any]:
    """the quickest walk from a to b: a straight step costs 1, a diagonal 3 as in the game, a teleport or a change of floor 1"""
    ends = []
    walk, change, ways, doors = graph(store, lambda a, b: tick(a * 2, b * 3))
    for k, word in (("a", "de partida"), ("b", "de chegada")):
        x, y, z = (int(v) for v in q[k])
        near = [(max(abs(i), abs(j)), abs(i) + abs(j), (x + i, y + j, z)) for i in range(-3, 4) for j in range(-3, 4)]
        spot = next((p for _a, _b, p in sorted(near) if p in walk), None)
        if spot is None:
            raise ValueError(f"Ninguém pisa no ponto {word}, nem a 3 passos dele.")
        ends.append(spot)
    a, b = ends
    best: Dict[Pos, int] = {a: 0}
    came: Dict[Pos, Tuple[Pos, str]] = {}
    todo: List[Tuple[int, Pos]] = [(0, a)]
    done: Set[Pos] = set()
    while todo:
        cost, p = heapq.heappop(todo)
        if p in done:
            continue
        done.add(p)
        if p == b:
            break
        if not len(done) % 20000:
            tick(2 * len(walk) + len(done), 3 * len(walk))
        x, y, z = p
        steps = [((x + i, y + j, z), 3 if i and j else 1, "") for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]
        for s, _c, _how in list(steps) + [(p, 0, "")]:
            if s in change:
                steps += [((s[0] + i, s[1] + j, z + k), 2, "floor") for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 1)]
        steps += [(t, 1, "teleport") for t in ways.get(p, [])]
        for s, c, how in steps:
            if s in walk and s not in done and cost + c < best.get(s, 1 << 30):
                best[s] = cost + c
                came[s] = (p, how)
                heapq.heappush(todo, (cost + c, s))
    if b not in best or b not in done:
        return {"found": False, "a": list(a), "b": list(b), "reached": len(done)}
    way, links = [b], []
    while way[-1] != a:
        p, how = came[way[-1]]
        if how:
            links.append({"how": how, "at": list(p), "to": list(way[-1])})
        way.append(p)
    way.reverse()
    return {"found": True, "a": list(a), "b": list(b), "steps": len(way) - 1, "way": [list(p) for p in way], "links": links[::-1], "doors": sum(p in doors for p in way)}


# ---------------------------------------------------------------- ids nobody uses
def server_ids(store: Any, rx: "re.Pattern[str]") -> Set[int]:
    """the numbers the server's scripts give a unique or an action id"""
    out: Set[int] = set()
    data = store.repo / "server" / "data"
    for folder in (data / "scripts", data / "lib", data / "actions", data / "movements"):
        for p in sorted(folder.rglob("*")) if folder.is_dir() else []:
            if p.suffix in (".lua", ".xml"):
                for m in rx.finditer(p.read_text(encoding="utf-8", errors="replace")):
                    out |= {int(v) for v in re.findall(r"\d+", m.group(1)) if 0 < int(v) <= 65535}
    return out


def free_ids(store: Any, q: Dict[str, Any], tick: Tick) -> Dict[str, Any]:
    """the next `n` ids (kind u or a) that no item of the map, inside a chest too, and no script of the server uses"""
    from .editor_store import item_ids
    kind = "a" if q.get("of") == "a" else "u"
    used = server_ids(store, AID_RE if kind == "a" else UID_RE)
    if kind == "a":
        used |= set(range(47000, 48000))  # the block of our own scripts
    top = 0
    for _pos, t in store._need().tiles(tick):
        for it, _inside in item_ids(t[2]):
            if isinstance(it, dict) and it.get(kind):
                used.add(it[kind])
                top = max(top, it[kind])
    n, out, i = max(1, min(5000, int(q.get("n") or 1))), [], FIRST_ID
    while len(out) < n and i <= 65535:
        if i not in used:
            out.append(i)
        i += 1
    if len(out) < n:
        raise ValueError("Não sobraram ids livres para tantos itens.")
    return {"ids": out, "used": len(used), "top": top}


# ---------------------------------------------------------------- more faults
def faults(store: Any, issue: Callable[[str, Pos, str], None], tick: Tick) -> None:
    """houses nobody can enter, floors that lead nowhere, creatures the game does not know, depots without a town, piles too high"""
    d = store._need()
    door = {i for i, r in store.items.items.items() if "door" in (r.get("name") or "").lower()}
    lockers = set(cat.PIECES["lockers"])
    towns = {t["id"] for t in d.towns}
    with_door: Set[int] = set()
    door_ids: Dict[Tuple[int, int], Pos] = {}
    loops: Dict[Pos, Pos] = {}

    def stands(p: Pos) -> bool:
        t = d.get(p)
        return t is not None and store._walk_info([i for i in t[2] if item_id(i) not in door])[0]

    for pos, t in d.tiles(tick):
        if len(t[2]) > PILE:
            issue("pile", pos, f"{len(t[2])} coisas em um tile, o jogo mostra {PILE}")
        for it in t[2]:
            sid, e = item_id(it), it if isinstance(it, dict) else {}
            f = store.facts.get(sid)
            if t[1] and sid in door:
                with_door.add(t[1])
                if not e.get("dr"):
                    issue("housedoor", pos, f"porta da casa {t[1]} sem número")
                elif (t[1], e["dr"]) in door_ids:
                    issue("housedoor", pos, f"porta {e['dr']} da casa {t[1]} repetida")
                else:
                    door_ids[(t[1], e["dr"])] = pos
            if sid in lockers and (e.get("dp") or 0) not in towns:
                issue("depot", pos, f"depósito da cidade {e['dp']}, que não existe" if e.get("dp") else "depósito sem cidade")
            if e.get("to") and any(e["to"]):
                loops[pos] = tuple(e["to"])  # type: ignore[assignment]
            hole = sid == cat.PIECES["hole"]
            way = DOWN if hole or f.get("fc") == DOWN else UP if f.get("fc") or sid == cat.PIECES["ladder"] else ""
            if way:
                z = pos[2] + (1 if way == DOWN else -1)
                if not 0 <= z <= 15 or not any(stands((pos[0] + i, pos[1] + j, z)) for i in range(-2, 3) for j in range(-2, 3)):
                    issue("stairs", pos, f"{f['n'] or sid} leva ao andar {z}, sem chão por perto")
    for pos, to in loops.items():
        if loops.get(to) == pos:
            issue("teleloop", pos, f"cai em cima do teleporte que volta, em {', '.join(map(str, to))}")
    for h in store.houses:
        entry: Pos = tuple(h["entry"])  # type: ignore[assignment]
        if not any(entry):
            issue("housedoor", entry, f"{h['name']} sem saída marcada")
        elif not stands(entry):
            issue("housedoor", entry, f"a saída de {h['name']} é onde não se anda")
        elif (d.get(entry) or [0, 0])[1] == h["id"]:
            issue("housedoor", entry, f"a saída de {h['name']} fica dentro da própria casa")
        if h["id"] not in with_door:
            issue("housedoor", entry, f"{h['name']} não tem porta")
    for w in d.waypoints:
        if not stands(tuple(w["pos"])):  # type: ignore[arg-type]
            issue("waypoint", tuple(w["pos"]), f"ponto {w['name']} onde não se anda")  # type: ignore[arg-type]
    for name, n in Counter(w["name"] for w in d.waypoints).items():
        if n > 1:
            issue("waypoint", tuple(next(w["pos"] for w in d.waypoints if w["name"] == name)), f"{n} pontos com o nome {name}")  # type: ignore[arg-type]
    known = {str(c["name"]).lower() for c in store.catalog().get("creatures") or []}
    spots: Dict[Pos, str] = {}
    for s in store.spawns:
        if not s["m"]:
            issue("spawnempty", (s["x"], s["y"], s["z"]), "spawn sem criatura")
        for m in s["m"]:
            p = (s["x"] + m[1], s["y"] + m[2], s["z"])
            if known and m[0].lower() not in known:
                issue("creature", p, f"o servidor não conhece {m[0]}")
            if p in spots:
                issue("spawntwin", p, f"{m[0]} no mesmo tile de {spots[p]}")
            spots[p] = m[0]


WEIGHT = {"pile": 0.2, "housedoor": 2, "depot": 2, "teleloop": 3, "stairs": 2, "waypoint": 2, "creature": 3, "spawnempty": 0.5, "spawntwin": 0.5}
