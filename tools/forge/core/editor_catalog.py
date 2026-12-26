"""What the Forge map editor paints with: brushes, walls, decoration, scenario words and creatures, read from the repository.

Sources: mapeditor/data/1098/cinders/*.json (our grounds, border sets, scenario concepts), areagen_config.lua (the stock ground
families, their edges and the wall sets), server/tools/areaplan/decor_kits.json (decoration) and bounty_pool.lua (creatures).
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

SLOTS = ("n", "e", "s", "w", "cnw", "cne", "csw", "cse", "dnw", "dne", "dse", "dsw")
# stock pieces the generators place (areaplan_build.lua, areagen_config.lua, decor_kits.json)
PIECES = {
    "stairs_up_n": 3687, "stairs_up_w": 3688, "stairs_top": 411, "hole": 8972, "ladder": 1386,
    "door_h": 1213, "door_v": 1210, "teleport": 1387, "lockers": [2589, 2590, 2591, 2592],
    "counter_h": 1617, "counter_v": 1618, "shelf_h": 6368, "shelf_v": 6369, "sign": 1429, "chest": 1740,
}
_TOK = re.compile(r'--\[\[.*?\]\]|--[^\n]*|"(?:\\.|[^"\\])*"|[A-Za-z_]\w*|-?\d+(?:\.\d+)?|[{}\[\]=,;]|\S', re.S)


def lua_literal(text: str, start: int) -> Any:
    """the table literal that opens at text[start]; a value that is no literal reads as None"""
    toks: List[str] = []
    depth = 0
    for m in _TOK.finditer(text, start):
        t = m.group()
        if t.startswith("--"):
            continue
        toks.append(t)
        depth += (t == "{") - (t == "}")
        if depth == 0:
            break
    i = 0

    def value() -> Any:
        nonlocal i
        t = toks[i]
        if t == "{":
            i += 1
            out: Dict[Any, Any] = {}
            arr: List[Any] = []
            while toks[i] != "}":
                if toks[i] == "[":
                    i += 1
                    key = value()
                    i += 2  # ] =
                    out[key] = value()
                elif i + 1 < len(toks) and toks[i + 1] == "=":
                    key = toks[i]
                    i += 2
                    out[key] = value()
                else:
                    arr.append(value())
                while toks[i] not in (",", ";", "}"):
                    i += 1
                if toks[i] != "}":
                    i += 1
            i += 1
            return out if out else arr
        i += 1
        if t[0] == '"':
            return t[1:-1]
        if t in ("true", "false"):
            return t == "true"
        if re.fullmatch(r"-?\d+(\.\d+)?", t):
            return float(t) if "." in t else int(t)
        return None

    return value()


def _lua_blocks(text: str, name: str) -> List[Any]:
    out = []
    for m in re.finditer(r"(?m)^\t+%s = (?=\{)" % re.escape(name), text):
        try:
            out.append(lua_literal(text, m.end()))
        except IndexError:
            continue
    return out


def _weights(rows: Any) -> List[List[int]]:
    return [[r[0], int(r[1])] for r in rows or [] if isinstance(r, list) and len(r) >= 2 and isinstance(r[0], int)]


def _piece(v: Any) -> Any:
    """a border slot: 0, an id, or [[id, weight], ...] where the set has variants"""
    if isinstance(v, dict):
        v = v.get("variants") or 0
    if isinstance(v, list):
        rows = [[r, 1] if isinstance(r, int) else [int(r[0]), int(r[1])] for r in v]
        return rows[0][0] if len(rows) == 1 else rows
    return int(v or 0)


def _json(path: Path) -> Dict[str, Any]:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def build_catalog(repo: Path) -> Dict[str, Any]:
    ed = repo / "mapeditor" / "data" / "1098" / "cinders"
    src = _json(ed / "cinders_brushes.json")
    borders: Dict[str, List[Any]] = {}
    for key, v in src.get("borders", {}).items():
        if isinstance(v, list) and len(v) >= 13:
            borders[key] = [_piece(x) for x in v[1:13]]
    grounds: Dict[str, Dict[str, Any]] = {}
    for name, g in src.get("grounds", {}).items():
        grounds[name] = {"items": g["items"], "z": g.get("zorder", 0), "group": "Cinders", "friends": g.get("friends", []),
                         "borders": [{"align": b.get("align", "outer"), "border": b["border"], "to": b.get("to", "*")}
                                     for b in g.get("borders", []) if b.get("border") in borders]}
    walls: Dict[str, Dict[str, Any]] = {}
    cfg = repo / "server" / "data" / "scripts" / "chaos" / "areagen_config.lua"
    text = cfg.read_text(encoding="utf-8") if cfg.is_file() else ""
    owned = {i for g in grounds.values() for i, _w in g["items"]}
    for block in _lua_blocks(text, "pieces"):
        if isinstance(block, dict):
            for name, p in block.items():
                if isinstance(p, dict) and all(isinstance(v, int) for v in p.values()):
                    borders.setdefault(name, [p.get(s, 0) for s in SLOTS])
    fams: Dict[str, Any] = {}
    for block in _lua_blocks(text, "families"):
        if isinstance(block, dict):
            for name, f in block.items():
                if isinstance(f, dict) and _weights(f.get("grounds")):
                    fams.setdefault(name, f)
    for name, f in fams.items():
        rows = [r for r in _weights(f["grounds"]) if r[0] not in owned]
        if rows:
            grounds["pedra " + name if name in grounds else name] = {
                "items": rows, "z": f.get("z", 0), "group": "Base", "friends": [], "borders": [], "solid": f.get("walk") is False}
    falls = _json(ed / "cinders_waterfalls.json")  # the waterfall sets of pair 116; each pool is a water ground of its own
    pools = {"classic": "azul", "curtain": "da cortina", "jade": "jade", "night": "noturno"}
    known = {i for g in grounds.values() for i, _w in g["items"]}
    for s in falls.get("sets", []):
        if s["pool"] not in known:
            known.add(s["pool"])
            grounds["lago " + pools.get(s["key"], s["key"])] = {"items": [[s["pool"], 1]], "z": 0, "group": "Cachoeiras", "friends": [], "borders": [],
                                                               "solid": not s["poolWalk"]}
    for block in _lua_blocks(text, "borders"):
        if not isinstance(block, dict):
            continue
        for over, rule in block.items():
            if over not in grounds or grounds[over]["group"] != "Base":
                continue
            rules = {"*": rule} if isinstance(rule, str) else rule
            for under, border in sorted((rules or {}).items(), key=lambda kv: kv[0] == "*"):
                if border in borders and (under == "*" or under in grounds):
                    row = {"align": "outer", "border": border, "to": under}
                    if row not in grounds[over]["borders"]:
                        grounds[over]["borders"].append(row)
    for block in _lua_blocks(text, "walls"):
        if isinstance(block, dict):
            for name, w in block.items():
                if isinstance(w, dict) and w.get("horizontal"):
                    walls[name] = {k: _weights(w.get(k)) for k in ("horizontal", "vertical", "corner", "pole")}
    walls["pedra clara"] = {"horizontal": [[1050, 1]], "vertical": [[1049, 1]], "corner": [[1053, 1]], "pole": [[1051, 1]]}
    for w in walls.values():
        w["door"] = {"h": PIECES["door_h"], "v": PIECES["door_v"]}
    kits = _json(repo / "server" / "tools" / "areaplan" / "decor_kits.json")
    doodads = {k: {"items": [[i, 1] for i in g["ids"]], "block": bool(g.get("block")), "light": bool(g.get("light")),
                   "size": g.get("size", 1), "name": g.get("name", k)} for k, g in kits.get("groups", {}).items()}
    kit_sets = dict(kits.get("kits", {}))
    for theme, kit, groups in realm_kits(repo, text):  # the realms drawn by code (O1121, O1170): their decoration by the area generator's weights
        kit_sets[theme] = kit
        doodads.update(groups)
    scen = _json(ed / "cinders_scenarios.json")
    tilesets = _json(ed / "cinders_tilesets.json")
    palettes: Dict[str, List[int]] = {}
    for kind in ("terrain", "raw", "doodad"):
        for name, ids in (tilesets.get(kind) or {}).items():
            if isinstance(ids, list):
                palettes[name] = [i for i in ids if isinstance(i, int)]
    carpets: Dict[str, Any] = {}
    return {
        "slots": list(SLOTS), "borders": borders, "grounds": grounds, "walls": walls, "doodads": doodads, "carpets": carpets,
        "concepts": scen.get("concepts", []), "stopwords": scen.get("stopwords", []), "hunts": scen.get("hunts", {}),
        "shore": scen.get("shore", {}), "palettes": palettes, "pieces": PIECES, "falls": falls,
        "kits": kit_sets, "creatures": creatures(repo),
    }


def realm_kits(repo: Path, text: str) -> List[Tuple[str, Dict[str, Any], Dict[str, Any]]]:
    """[(theme, kit, doodad groups)] of areagen_config.lua `tworealms` and `rotrealms`: one group a piece, named by the object table"""
    path = repo / "server" / "data" / "items" / "forge_objects.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        rows = {int(r["server_id"]): r for r in csv.DictReader(f)}
    out = []
    for block in _lua_blocks(text, "themes"):
        for theme, t in block.items() if isinstance(block, dict) else ():
            if theme not in ("burning_abyss", "astral_heaven", "rot_land", "blight_crypt") or not isinstance(t, dict):
                continue
            lists = {"floor": t["decor"]["scatter"], "centre": t["obstacles"]["items"], "wall_side": t["lights"]["items"] + t["obstacles"]["items"],
                     "rare": t["props"]["items"]}
            kit: Dict[str, Any] = {}
            groups: Dict[str, Any] = {}
            for part, items in lists.items():
                for i, w in _weights(items):
                    r = rows.get(i)
                    if r is None:
                        continue
                    kit.setdefault(part, []).append([r["key"], w])
                    groups[r["key"]] = {"items": [[i, 1]], "block": r["kind"] in ("solid", "tall"), "light": int(r["light_level"]) > 0, "size": 1, "name": r["name"]}
            out.append((theme, kit, groups))
    return out


def creatures(repo: Path) -> List[Dict[str, Any]]:
    path = repo / "server" / "data" / "scripts" / "chaos" / "bounty_pool.lua"
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    out, seen = [], set()
    for kind in ("hunt", "bosses"):
        for block in _lua_blocks(text, kind)[:1]:
            for m in block if isinstance(block, list) else []:
                if m.get("name") and m["name"] not in seen:
                    seen.add(m["name"])
                    out.append({"name": m["name"], "level": m.get("level", 0), "boss": kind == "bosses", "exp": m.get("exp", 0),
                                "look": [m.get(k, -1 if k != "addons" else 0) for k in ("look", "head", "body", "legs", "feet", "addons")]})
    return out + own_creatures(repo, {n.lower() for n in seen})


def own_creatures(repo: Path, seen: Set[str]) -> List[Dict[str, Any]]:
    """our monster files the bounty pool leaves out: every boss with marked attacks, the invasion factions, any file with a level.
    The look is the one the install steps give the monster in the end (server/data/monster/*_looks.csv)."""
    root = repo / "server" / "data" / "monster"
    moves: List[Tuple[str, str, str]] = []
    for path in sorted(root.glob("monster_*_looks.csv")):
        with path.open(encoding="utf-8", newline="") as f:
            moves += [(r["monster"].lower(), r["look"], r["new_look"]) for r in csv.DictReader(f) if r.get("new_look") and r.get("look") and r.get("monster")]
    level, boss, mech = {}, set(), Path(__file__).resolve().parent.parent / "data" / "mechanics.json"
    if mech.is_file():
        data = json.loads(mech.read_text(encoding="utf-8"))
        for b in data["bosses"]:
            level[b["key"]] = b.get("level") or b["refLevel"]
            boss.add(b["key"])
        for f in data["factions"].values():
            for m in f["monsters"] + f["bosses"]:
                level.setdefault(m[0].lower(), m[1])
            boss |= {m[0].lower() for m in f["bosses"]}
    out = []
    for path in sorted((root / "monsters").rglob("*.xml")):
        text = path.read_text(encoding="utf-8", errors="replace")
        head, look, lv = re.search(r"<monster\s([^>]*)>", text), re.search(r"<look\s([^>]*)/?>", text), re.search(r'<level\s+min="(\d+)"\s+max="(\d+)"', text)
        at, lk = (dict(re.findall(r'(\w+)="([^"]*)"', m.group(1))) if m else {} for m in (head, look))
        name = at.get("name", "")
        key = name.lower()
        own = (int(lv.group(1)) + int(lv.group(2))) // 2 if lv else level.get(key)
        if not name or key in seen or not own or not lk.get("type", "").isdigit():
            continue
        seen.add(key)
        kind, left = lk["type"], [(a, b) for n, a, b in moves if n == key]
        while any(a == kind for a, _ in left):
            step = next(q for q in left if q[0] == kind)
            left.remove(step)
            kind = step[1]
        out.append({"name": name, "level": own, "boss": key in boss, "exp": int(at.get("experience") or 0),
                    "look": [int(kind)] + [int(lk.get(k, -1)) for k in ("head", "body", "legs", "feet")] + [int(lk.get("addons", 0))]})
    return out


def swatches(repo: Path) -> Dict[int, int]:
    """client id -> minimap colour, the drawing without a sprite pair"""
    out: Dict[int, int] = {}
    path = repo / "client" / "overlay" / "data" / "minimap_hd" / "index.txt"
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines()[2:]:
            p = line.split()
            if len(p) >= 4 and p[0].isdigit():
                out[int(p[0])] = int(p[3])
    return out


def floor_changes(base_dir: Optional[Path]) -> Dict[int, str]:
    """server id -> floorchange word of the base items.xml"""
    out: Dict[int, str] = {}
    path = base_dir / "items" / "items.xml" if base_dir else None
    if path is None or not path.is_file():
        return out
    cur: List[int] = []
    for m in re.finditer(r'<item\s([^>]*)>|key="floorchange"\s+value="([^"]+)"', path.read_text(encoding="utf-8", errors="replace"), re.I):
        if m.group(2):
            for i in cur:
                out[i] = m.group(2).lower()
        else:
            a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
            if a.get("id", "").isdigit():
                cur = [int(a["id"])]
            elif a.get("fromid", "").isdigit() and a.get("toid", "").isdigit():
                cur = list(range(int(a["fromid"]), int(a["toid"]) + 1))
    return out
