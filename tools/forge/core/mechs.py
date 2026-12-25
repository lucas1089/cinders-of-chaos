"""Mechanisms of the open map (O1147, panel "Mecanismos"): kept beside the map in mechs.json, and turned into what the server reads when the map is
sent (core/send_map.py). The kinds and the rules are the server's own, server/tools/map_mechs.py; here is what needs the map open: which thing of
a tile is used, what closes a wall, which side of a door is the inside, and who can get where once the levers, chests and doors are counted."""
from __future__ import annotations

import json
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
