"""Mechanisms of the open map (O1147, panel "Mecanismos"): kept beside the map in mechs.json, and turned into what the server reads when the map is
sent (core/send_map.py). The kinds and the rules are the server's own, server/tools/map_mechs.py; here is what needs the map open: which thing of
a tile is used, what closes a wall, which side of a door is the inside, and who can get where once the levers, chests and doors are counted."""
from __future__ import annotations

import json
import random
import re
from typing import Any, Dict, List, Set, Tuple

from .otbm_edit import FLAG_PZ, item_id

Pos = Tuple[int, int, int]
SIDES = ((0, -1), (0, 1), (-1, 0), (1, 0))


def read(ed: Any) -> List[Dict[str, Any]]:
    return ed._side(ed._dir(ed.name) / "mechs.json", []) if ed.name else []


def write(ed: Any, mechs: Any, atomic: Any) -> Dict[str, Any]:
    ed._need()
    if not isinstance(mechs, list) or len(mechs) > 500 or any(not isinstance(m, dict) for m in mechs):
        raise ValueError("Mecanismos inválidos.")
    folder = ed._dir(ed.name)
    folder.mkdir(parents=True, exist_ok=True)
    atomic(folder / "mechs.json", json.dumps(mechs, ensure_ascii=False, indent=1).encode("utf-8"))
    return {"ok": True}


def rules(ed: Any) -> Dict[str, Any]:
    """what the panel checks a chest against"""
    from . import send_map
    MM = send_map._tools(ed.repo).MM
    MM.hour_gold(1)
    return {"prices": MM.prices(), "gold": MM._CACHE["gold"], "minutes": MM.CHEST_MINUTES, "chests": MM.CHESTS}


def _top(ed: Any, t: Any) -> int:
    """the thing of a tile a player uses: the last one that is no ground and no edge"""
    return next((item_id(i) for i in reversed(t[2]) if ed.facts.get(item_id(i))["o"] > 1), 0)


def _shut(ed: Any, t: Any) -> int:
    """what closes a tile"""
    return next((item_id(i) for i in t[2] if ed.facts.get(item_id(i))["o"] > 0 and ed.facts.get(item_id(i)).get("b")), 0)


def server_form(ed: Any, mechs: List[Dict[str, Any]], tiles: Dict[Pos, Any]) -> List[Dict[str, Any]]:
    """the mechanisms with the things of the map in them; what is missing stays 0 or None and map_mechs.errors says so"""
    out = []
    for m in mechs:
        m = json.loads(json.dumps({k: v for k, v in m.items() if k not in ("inside", "outside", "id")}))
        if m.get("k") in ("lever", "chest", "door", "passage"):
            m["id"] = _top(ed, tiles.get(tuple(m.get("at") or ()), [0, 0, []])) or None
        if m.get("k") == "wall":
            m["tiles"] = [[*q[:3], _shut(ed, tiles.get(tuple(q[:3]), [0, 0, []]))] for q in m.get("tiles") or []]
        out.append(m)
    return out


def _spread(starts: List[Pos], walk: Set[Pos], seen: Set[Pos], ways: Dict[Pos, List[Pos]], change: Set[Pos]) -> None:
    todo = [p for p in starts if p in walk and p not in seen]
    seen.update(todo)
    while todo:
        x, y, z = todo.pop()
        near = [(x + i, y + j, z) for i in (-1, 0, 1) for j in (-1, 0, 1)] + ways.get((x, y, z), [])
        for p in list(near):
            if p in change:
                near += [(p[0] + i, p[1] + j, z + k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 1)]
        for p in near:
            if p in walk and p not in seen:
                seen.add(p)
                todo.append(p)


def reach(ed: Any, mechs: List[Dict[str, Any]], tiles: Dict[Pos, Any], entry: Pos) -> Tuple[Set[Pos], Set[Pos], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(every free tile, the ones a player gets to from the arrival, problems, warnings). Goes round until nothing more opens: a lever that is reached
    opens its walls, a reached chest its doors. Sets `inside` and `outside` of every door"""
    doors = {tuple(m["at"]) for m in mechs if m["k"] == "door" and m.get("at")}
    names = {i for i, r in ed.items.items.items() if "door" in (r.get("name") or "").lower()}
    walk, change, ways = set(), set(), {}  # type: Set[Pos], Set[Pos], Dict[Pos, List[Pos]]
    for p, t in tiles.items():
        ok, ch = ed._walk_info([i for i in t[2] if item_id(i) not in names])
        if ok and p not in doors:
            walk.add(p)
        if ch:
            change.add(p)
        for it in t[2]:
            if isinstance(it, dict) and it.get("to"):
                ways.setdefault(p, []).append(tuple(it["to"]))  # type: ignore[arg-type]
    seen: Set[Pos] = set()
    _spread([entry], walk, seen, ways, change)
    beside = lambda p, s: any((p[0] + i, p[1] + j, p[2]) in s for i in (-1, 0, 1) for j in (-1, 0, 1))
    done: Set[int] = set()
    side: Dict[int, Tuple[Pos, Pos]] = {}
    moved = True
    while moved:
        moved = False
        for m in mechs:
            n, k = m["n"], m["k"]
            if n in done:
                continue
            start: List[Pos] = []
            if k in ("lever", "chest") and beside(tuple(m["at"]), seen):
                done.add(n)
                moved = True
            elif k == "wall" and all(q in done for q in m["levers"]):
                open_ = [tuple(q[:3]) for q in m["tiles"]]
                if any(beside(q, seen) for q in open_):
                    walk.update(open_)  # type: ignore[arg-type]
                    start = open_  # type: ignore[assignment]
                    done.add(n)
            elif k == "passage" and beside(tuple(m["at"]), seen):
                start = [tuple(m["to"])]
                done.add(n)
            elif k == "door" and m["need"].get("chest") in (None, *done):
                x, y, z = m["at"]
                pairs = [((x - a, y - b, z), (x + a, y + b, z)) for a, b in SIDES]
                hit = next(((i, o) for i, o in pairs if o in seen and i in walk and i not in seen), None)
                if hit:
                    side[n] = hit
                    start = [hit[0]]
                    done.add(n)
            if start:
                _spread(start, walk, seen, ways, change)
                moved = True
    bad, warn = [], []  # type: List[Dict[str, Any]], List[Dict[str, Any]]
    from . import send_map
    label = send_map._tools(ed.repo).MM.LABEL
    for m in mechs:
        n, k, name = m["n"], m["k"], f"{label[m['k']]} {m['n']}"
        at = list(m.get("at") or m["tiles"][0][:3])
        if k == "door":
            if n in side:
                m["inside"], m["outside"] = list(side[n][0]), list(side[n][1])
            else:
                x, y, z = m["at"]
                near = [(x + a, y + b, z) for a, b in SIDES]
                shut = m["need"].get("chest") and m["need"]["chest"] not in done
                bad.append({"pos": at, "text": f"{name}: ninguém chega no baú que a abre." if shut else f"{name}: ninguém chega nela." if not any(q in seen for q in near)
                            else f"{name} não fecha nada: já se anda dos dois lados, ou falta chão livre atrás."})
        elif k in ("lever", "chest", "passage") and not beside(tuple(m["at"]), seen):
            bad.append({"pos": at, "text": f"{name}: ninguém chega perto."})
        elif k == "wall" and n not in done:
            bad.append({"pos": at, "text": f"{name}: ninguém consegue abrir."})
        elif k in ("trap", "ambush"):
            lost = [q for q in m["tiles"] if tuple(q[:3]) not in seen]
            if len(lost) == len(m["tiles"]):
                warn.append({"pos": at, "text": f"{name}: ninguém pisa nela."})
            if any(tiles[tuple(q[:3])][0] & FLAG_PZ for q in m["tiles"] if tuple(q[:3]) in tiles):
                bad.append({"pos": at, "text": f"{name} em zona de proteção."})
    return walk, seen, bad, warn


def piece(ed: Any, box: Tuple[int, int, int, int], entry: Pos) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(the mechanisms that lie whole inside the box x1, y1, x2, y2, as the server reads them, what was left out and why): for the test server, where a
    piece of the map is laid. The marks of the chests are new each time, so a chest opens in every test"""
    mine = read(ed) if getattr(ed, "name", None) else []
    if not mine:
        return [], []
    from . import send_map
    MM = send_map._tools(ed.repo).MM
    x1, y1, x2, y2 = box
    tiles: Dict[Pos, Any] = {}
    for z in range(16):
        for cy in range(y1 >> 5, (y2 >> 5) + 1):
            for cx in range(x1 >> 5, (x2 >> 5) + 1):
                for row in ed._need().chunk(cx, cy, z):
                    x, y = cx * 32 + row[0] % 32, cy * 32 + row[0] // 32
                    if x1 <= x <= x2 and y1 <= y <= y2 and row[3]:
                        tiles[(x, y, z)] = [row[1], row[2], row[3]]
    good, out = [], []  # type: List[Dict[str, Any]], List[Dict[str, Any]]
    for m in server_form(ed, mine, tiles):
        spots = [m["at"]] if m.get("at") else m.get("tiles") or []
        spots = spots + ([m["to"]] if m.get("to") else [])
        held = [tuple(q[:3]) in tiles for q in spots if isinstance(q, list)]
        if not any(held):
            continue
        name = f"{MM.LABEL.get(m.get('k'), 'Mecanismo')} {m.get('n')}"
        why = MM._shape({**m, "inside": list(entry), "outside": list(entry)} if m.get("k") == "door" else m) if m.get("k") in MM.KINDS else "tipo desconhecido"
        if why or not all(held):
            out.append({"pos": list(spots[0][:3]), "text": f"{name}: {why or 'uma parte fica fora do trecho testado'}."})
            continue
        good.append(m)
    while True:  # a wall without one of its levers and a door without its chest cannot be tried
        have = {m["n"] for m in good}
        lost = [m for m in good if set(m.get("levers") or []) - have or (m.get("need") or {}).get("chest", next(iter(have))) not in have]
        if not lost:
            break
        out += [{"pos": first(m), "text": f"{MM.LABEL[m['k']]} {m['n']}: o que abre fica fora do trecho testado."} for m in lost]
        good = [m for m in good if m not in lost]
    if good:
        bad = reach(ed, good, tiles, entry)[2]
        for m in [m for m in good if m["k"] == "door" and not m.get("inside")]:
            out += [b for b in bad if b["pos"] == list(m["at"])][:1]
            good.remove(m)
    for m in good:
        if m["k"] == "chest":
            m["u"] = random.randrange(1, 2 ** 31 - 1)
    return good, out


def first(m: Dict[str, Any]) -> List[int]:
    return list((m.get("at") or m["tiles"][0])[:3])


def bosses(ed: Any) -> Set[str]:
    """in lower case: an ambush of a boss would be a boss with no wait between two fights"""
    out = set()
    for root in (ed.repo / "server" / "data" / "monster", ed.base_dir / "monster"):
        for p in root.rglob("*.xml") if root.is_dir() else []:
            text = p.read_text(encoding="utf-8", errors="replace")
            hit = re.search(r'isboss\s*=\s*"1"', text, re.I) and re.search(r'<monster\s+name="([^"]+)"', text)
            if hit:
                out.add(hit.group(1).lower())
    return out
