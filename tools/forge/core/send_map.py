"""Panel "Enviar mapa ao jogo" (O1145): the open map checked by the server's own rules and written into the repository as a sent map
(server/tools/world_extras.py), which the next World release joins to the campaign world. Nothing leaves the computer here."""
from __future__ import annotations

import csv
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from . import mechs as mech_core
from .otbm_edit import FLAG_PZ, OtbmDoc, item_id, write_houses, write_spawns

Pos = Tuple[int, int, int]
SHOW = 60
WHAT = {"NO_GROUND": "itens sem chão", "GROUND_NOT_FIRST": "chão fora da ordem", "DUP_ITEM": "item repetido no tile", "UNKNOWN_ID": "id que o servidor não conhece",
        "ORPHAN_BORDER": "borda sem chão do lado", "WALL_MISMATCH": "peça de parede que não combina com as vizinhas", "BLOCKED_DOOR": "porta sem passagem",
        "BLOCKED_ON_SPECIAL": "item bloqueando porta ou teleporte", "BLOCKED_TELEPORT": "teleporte para onde não se anda", "ROOF_NO_SUPPORT": "telhado sem nada embaixo",
        "TOO_MANY_ITEMS": "itens demais no tile", "MULTI_FLOOR": "casa em andares separados", "NO_DOOR": "casa sem porta", "DOOR_UNREACHABLE": "porta da casa sem acesso",
        "ENTRY_BLOCKED": "entrada da casa bloqueada", "HOUSE_FLAGS": "tile de casa sem zona de proteção", "SIZE": "tamanho da casa errado", "ROOF_SHARE": "casa quase sem telhado"}


def _tools(repo: Path) -> Any:
    for p in (repo / "tools" / "map", repo / "server" / "tools"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import world_extras
    return world_extras


def _root(ed: Any) -> Path:
    return Path(ed.repo) / "server" / "tools" / "areaplan" / "world" / "extras"


def state(ed: Any) -> Dict[str, Any]:
    X = _tools(ed.repo)
    sent = []
    for f in X.folders(str(_root(ed))):
        try:
            man, _tiles = X.load(f)
            sent.append({k: man[k] for k in ("id", "name", "name_en", "city", "level", "tiles", "entry", "exit")})
        except X.ExtraError as e:
            sent.append({"id": Path(f).name, "error": str(e)})
    return {"cities": X.cities_of("campaign_world"), "sent": sent, "missing": _missing(ed)}


def _missing(ed: Any) -> str:
    try:
        import numpy  # type: ignore  # noqa: F401
    except ImportError:
        return "Falta o numpy neste computador. Instale com: python -m pip install numpy"
    if ed.sprites._find_otb_path() is None or ed.base_dir is None or not (ed.base_dir / "items" / "items.xml").is_file():
        return "Falta a pasta do servidor. Escolha em Ajustes a pasta data dele, que tem items.otb e items.xml."
    return ""


def _names(ed: Any) -> Tuple[Set[str], Set[str]]:
    """the monsters and the NPCs the server has, in lower case"""
    mons = {m["name"].lower() for m in ed.catalog()["creatures"]}
    table = Path(ed.repo) / "server" / "data" / "monster" / "base_monster_names.csv"
    if table.is_file():
        with table.open(encoding="utf-8", newline="") as f:
            mons |= {row["name"].lower() for row in csv.DictReader(f)}
    npcs: Set[str] = set()
    for folder in (Path(ed.repo) / "server" / "data" / "npc", ed.base_dir / "npc"):
        npcs |= {p.stem.lower() for p in folder.glob("*.xml")} if folder.is_dir() else set()
    reg = ed.base_dir / "monster" / "monsters.xml"
    if reg.is_file():
        mons |= {n.lower() for n in re.findall(r'<monster\s+name="([^"]+)"', reg.read_text(encoding="utf-8", errors="replace"))}
    return mons, npcs


def _way_back(tiles: Dict[Pos, Any], seen: Set[Pos], entry: Pos) -> Optional[Pos]:
    """the nearest bare tile of the arrival's floor, two steps or more away, with open tiles round it"""
    near = sorted((p for p in seen if p[2] == entry[2] and 2 <= max(abs(p[0] - entry[0]), abs(p[1] - entry[1])) <= 12),
                  key=lambda p: (max(abs(p[0] - entry[0]), abs(p[1] - entry[1])), abs(p[0] - entry[0]) + abs(p[1] - entry[1]), p))
    for p in near:
        if len(tiles[p][2]) == 1 and not tiles[p][1] and all((p[0] + i, p[1] + j, p[2]) in seen for i in (-1, 0, 1) for j in (-1, 0, 1)):
            return p
    return None


def _audit(ed: Any, tiles: Dict[Pos, Any], houses: List[Dict[str, Any]], look: Any) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """the two audits install_world.py runs on the VPS, with the same item tables: (what refuses the map, what only looks odd)"""
    import audit_houses as AH  # type: ignore
    import audit_map_tiles as A  # type: ignore

    with tempfile.TemporaryDirectory() as tmp:
        doc, otbm, xml = OtbmDoc(None, 65000, 65000), Path(tmp) / "m.otbm", Path(tmp) / "h.xml"
        doc.edits = dict(tiles)
        otbm.write_bytes(doc.to_bytes())
        sizes: Dict[int, int] = {}
        for t in tiles.values():
            sizes[t[1]] = sizes.get(t[1], 0) + 1
        xml.write_bytes(write_houses(houses, sizes))
        world, teles = A.load_world(str(otbm), str(ed.sprites._find_otb_path()), str(ed.base_dir / "items" / "items.xml"), log=lambda *_a: None)
        found = A.audit(world, teles_found=teles)
        out: Tuple[List[Dict[str, Any]], List[Dict[str, Any]]] = ([], [])
        for c in A.CODES:
            out[c in look].extend({"pos": [int(x), int(y), int(z)], "text": WHAT.get(c, c)} for x, y, z, _t in found.rows(c))
        by_id = {h["id"]: h for h in houses}
        for hid, codes in sorted(AH.audit(world, AH.read_houses(str(xml)))[0].items()):
            for code, _detail in codes:
                h = by_id.get(int(hid)) or {}
                out[code in look].append({"pos": list(h.get("entry") or [0, 0, 7]), "text": f"{h.get('name') or hid}: {WHAT.get(code, code)}"})
    return out


def send(ed: Any, q: Dict[str, Any], tick: Callable[[int, int], None]) -> Dict[str, Any]:
    X = _tools(ed.repo)
    miss = _missing(ed)
    if miss:
        raise ValueError(miss)
    with ed.lock:
        d = ed._need()
        tiles = {p: t for p, t in d.tiles(lambda a, b: tick(3 * a, 10 * b)) if t[2]}
        spawns, houses = [s for s in ed.spawns if s["m"]], list(ed.houses)
        entry: Pos = tuple(int(v) for v in q.get("entry") or ())  # type: ignore[assignment]
        if len(entry) != 3 or entry not in tiles or not ed._walk_info(tiles[entry][2])[0]:
            raise ValueError("Escolha a chegada em um tile onde se anda.")
        mechs = mech_core.server_form(ed, mech_core.read(ed), tiles)
        level = q.get("level") or [1, 1]
        wrong = X.MM.errors([{**m, "inside": list(entry), "outside": list(entry)} if m.get("k") == "door" else m for m in mechs], tiles, int(level[0]))
        if wrong:  # who gets where is asked of mechanisms that are whole
            walk, seen = ed._reach(lambda _a, _b: None, [entry])
            shut, odd = [], []  # type: List[Dict[str, Any]], List[Dict[str, Any]]
        else:
            walk, seen, shut, odd = mech_core.reach(ed, mechs, tiles, entry)
    tick(5, 10)
    back = _way_back(tiles, seen, entry)
    if back is None:
        raise ValueError("Não há lugar livre perto da chegada para o portal de volta. Abra um espaço de 3 x 3 a até 12 tiles dela.")
    bad = [{"pos": p, "text": t} for t, p in X.content_errors(tiles, spawns, houses, entry, back) + wrong] + shut
    warn: List[Dict[str, Any]] = odd
    mons, npcs = _names(ed)
    called = [(m, who[0]) for m in mechs if m.get("k") == "ambush" for who in m.get("m") or []] if not wrong else []
    chiefs = mech_core.bosses(ed) if called else set()
    for m, who in called:
        if who.lower() not in mons or who.lower() in chiefs:
            bad.append({"pos": m["tiles"][0][:3], "text": f"Emboscada {m['n']}: {who} é um chefe" if who.lower() in chiefs else f"Emboscada {m['n']}: o servidor não tem {who}"})
    lost = 0
    for s in spawns:
        for m in s["m"]:
            at = (s["x"] + m[1], s["y"] + m[2], s["z"])
            if m[0].lower() not in (npcs if m[4] else mons):
                bad.append({"pos": list(at), "text": f"{m[0]}: o servidor não tem essa criatura"})
            elif at in tiles and not ed._walk_info(tiles[at][2])[0]:
                bad.append({"pos": list(at), "text": f"{m[0]} em tile bloqueado"})
            elif at in tiles and not m[4] and tiles[at][0] & FLAG_PZ:
                bad.append({"pos": list(at), "text": f"{m[0]} em zona de proteção"})
            elif not m[4] and at in walk and at not in seen:
                lost += 1
                if lost <= 5:
                    warn.append({"pos": list(at), "text": f"{m[0]} onde ninguém chega"})
    for h in houses:
        if tuple(h["entry"]) in walk and tuple(h["entry"]) not in seen:
            warn.append({"pos": list(h["entry"]), "text": f"{h['name']}: ninguém chega na entrada"})
    if not spawns:
        warn.append({"pos": None, "text": "O mapa não tem criaturas."})
    kept = {tuple(m["at"]) for m in mechs if m.get("at")}  # nobody carries these away
    pickable = [(p, item_id(i)) for p, t in tiles.items() if not t[1] and p not in kept for i in t[2] if ed.facts.get(item_id(i)).get("pk")]
    if pickable:
        warn.append({"pos": list(pickable[0][0]), "text": f"{len(pickable)} itens no chão que os jogadores podem pegar a cada vez que o servidor liga"})
    tick(6, 10)
    if not bad:
        bad, odd = _audit(ed, tiles, houses, X.LOOK)
        warn += odd
    tick(9, 10)
    out = {"errors": bad[:SHOW], "bad": len(bad), "warnings": warn[:SHOW], "warned": len(warn), "tiles": len(tiles), "reached": len(seen), "walk": len(walk), "houses": len(houses), "mechs": len(mechs),
           "monsters": sum(1 for s in spawns for m in s["m"] if not m[4]), "back": list(back), "written": False}
    if bad or not q.get("write"):
        return out
    files = X.pack(str(q.get("id") or ""), str(q.get("name") or ""), str(q.get("name_en") or ""), str(q.get("city") or ""), q.get("level") or [0, 0], tiles, spawns,
                   houses, entry, back, root=str(_root(ed)), mechs=mechs)
    folder = _root(ed) / str(q["id"])
    folder.mkdir(parents=True, exist_ok=True)
    for name, raw in files.items():
        tmp = folder / (name + ".tmp")
        tmp.write_bytes(raw)
        tmp.replace(folder / name)
    return {**out, "written": True, "id": q["id"], "size": sum(map(len, files.values()))}


def drop(ed: Any, eid: str) -> Dict[str, Any]:
    """a sent map taken out of the next world; the map of the editor stays"""
    X = _tools(ed.repo)
    folder = _root(ed) / eid
    if not X.ID.fullmatch(eid) or not folder.is_dir():
        raise ValueError("Esse mapa não está na lista.")
    extra = [p.name for p in folder.iterdir() if p.name not in (f"{eid}.json", f"{eid}.otbm.xz")]
    if extra:
        raise ValueError("A pasta tem outros arquivos: " + ", ".join(extra[:5]))
    shutil.rmtree(folder)
    return state(ed)
