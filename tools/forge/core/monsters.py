"""Unified monster repository, effective loot, validation, diff, save, undo, and create."""
from __future__ import annotations

import copy
import csv
import difflib
import hashlib
import importlib.util
import io
import os
import re
import statistics
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import closed_lists as cl
from . import monster_xml as mx
from .config import ForgeConfig, ensure_under
from .items_index import ItemsIndex
from .ownership import OwnershipMap
from .undo import put_back, seal, write_files

COIN_VALUE = {2148: 1, 2152: 100, 2160: 10000}


def _to_int(val: Any, default: int = 0) -> int:
    try:
        s = str(val).strip()
        return int(s) if s != "" else default
    except (TypeError, ValueError):
        return default


def _sha_lower(name: str) -> str:
    return hashlib.sha256(name.strip().lower().encode("utf-8")).hexdigest()


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return s or "new_monster"


def _make_article_desc(name: str) -> str:
    low = name.strip().lower()
    if not low:
        return ""
    if low[0] in "aeio":
        return f"an {low}"
    return f"a {low}"


def _diff_text(old: str, new: str, path_label: str) -> str:
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    return "".join(difflib.unified_diff(old_lines, new_lines, fromfile=f"a/{path_label}", tofile=f"b/{path_label}", n=3))


def _with_row(text: str, row: List[str]) -> Optional[str]:
    """a table of monsters (name first, sorted by it) with one more row at its place; None when the name has a row"""
    lines, low = text.splitlines(keepends=True), row[0].lower()
    names = [(next(csv.reader([line]), None) or [""])[0].lower() for line in lines]
    if low in names[1:]:
        return None
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerow(row)
    lines.insert(next((i for i, n in enumerate(names) if i and n > low), len(lines)), out.getvalue())
    return "".join(lines)


def _tables_of(repo: Path, table: str, text: str) -> Dict[Path, str]:
    """the Lua files the repository's own generators make from this table, so none is left stale"""
    tool = repo / "server" / "tools" / {"monster_families.csv": "gen_monster_families.py", "boss_names_pt.csv": "gen_boss_names.py"}[table]
    if not tool.is_file():
        return {}
    spec = importlib.util.spec_from_file_location("forge_" + tool.stem, tool)
    gen = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(gen)  # type: ignore[union-attr]
    rows = list(csv.DictReader(io.StringIO(text)))
    root = repo.resolve()
    made = {gen.LUA: gen.lua_text({r["name"].lower(): r for r in rows})} if table == "monster_families.csv" else {gen.SERVER_LUA: gen.render_server(rows), gen.CLIENT_LUA: gen.render_client(rows)}
    return {repo / Path(p).resolve().relative_to(root): t for p, t in made.items()}


LOOK_PARTS = ("head", "body", "legs", "feet", "addons")


def _look_parts(look: Dict[str, Any]) -> Dict[str, int]:
    """the colours and the item of a look, for its picture"""
    return dict({k: _to_int(look.get(k), 0) for k in LOOK_PARTS}, item=_to_int(look.get("typeex"), 0))


def _base_xml(text: str) -> Dict[str, Any]:
    """what the list shows of a monster file of the base (tags read one by one: some of these files are no clean XML)"""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)

    def tag(name: str) -> Dict[str, str]:
        m = re.search(rf"<{name}\b([^>]*)>", text, re.I)
        return {k.lower(): v for k, v in re.findall(r'([\w-]+)\s*=\s*"([^"]*)"', m[1])} if m else {}

    root, look, level = tag("monster"), tag("look"), tag("level")
    low = _to_int(level.get("min"), _to_int(level.get("max"), 0))
    return {
        "look_type": _to_int(look.get("type"), 0), "look": _look_parts(look), "health": _to_int(tag("health").get("max"), 0),
        "experience": _to_int(root.get("experience"), 0), "speed": _to_int(root.get("speed"), 0), "race": root.get("race", "").strip(),
        "level": round((low + _to_int(level.get("max"), low)) / 2),
    }


def _base_lua(text: str) -> Dict[str, Any]:
    text = re.sub(r"--[^\n]*", "", text)

    def num(key: str) -> int:
        m = re.search(rf"\b{key}\s*=\s*(\d+)", text)
        return int(m[1]) if m else 0

    race = re.search(r'\bmonster\.race\s*=\s*"([^"]+)"', text)
    return {
        "look_type": num("lookType"), "look": dict({k: num("look" + k.capitalize()) for k in LOOK_PARTS}, item=num("lookTypeEx")),
        "health": num(r"monster\.maxHealth") or num(r"monster\.health"), "experience": num(r"monster\.experience"), "speed": num(r"monster\.speed"),
        "race": race[1] if race else "", "level": 0,
    }


def read_base_monsters(base: Optional[Path], names: List[str]) -> Dict[str, Dict[str, Any]]:
    """name in lower case -> look, health, experience, speed, race and level out of the game's own files (monsters.xml, then lua/)"""
    mdir = base / "monster" if base else None
    if mdir is None or not (mdir / "monsters.xml").is_file():
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    want = {n.lower() for n in names}
    listed = re.sub(r"<!--.*?-->", "", (mdir / "monsters.xml").read_text(encoding="utf-8", errors="ignore"), flags=re.S)
    for row in re.findall(r"<monster\b([^>]*)>", listed):
        a = dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', row))
        name, rel = a.get("name", "").strip().lower(), a.get("file", "")
        if name in want and rel and ".." not in rel.split("/") and (mdir / rel).is_file():
            out[name] = _base_xml((mdir / rel).read_text(encoding="utf-8", errors="ignore"))
    if want - set(out) and (mdir / "lua").is_dir():
        for p in sorted((mdir / "lua").rglob("*.lua")):
            text = p.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"""createMonsterType\(\s*(["'])(.+?)\1""", text)
            name = m[2].strip().lower() if m else ""
            if name in want and name not in out:
                out[name] = _base_lua(text)
    return out


def _is_boss_model(model: Dict[str, Any], rel_path: str) -> bool:
    """what the server and gen_boss_names.py call a boss: the flag (a boss's helpers lie in the same folders without it)"""
    return any((f.get("key") or "").lower() == "isboss" and str(f.get("value")) == "1" for f in model.get("flags") or [])


def _effective_level(model: Dict[str, Any], pool_level: Optional[float] = None) -> int:
    lv = model.get("level")
    if lv and (str(lv.get("min", "")).isdigit() or str(lv.get("max", "")).isdigit()):
        lo = _to_int(lv.get("min"), _to_int(lv.get("max"), 0))
        hi = _to_int(lv.get("max"), lo)
        return max(1, round((lo + hi) / 2))
    if pool_level and pool_level > 0:
        return max(1, round(pool_level))
    return 0


def _main_element(model: Dict[str, Any]) -> str:
    best_k, best_v = "", 0
    for el in model.get("elements") or []:
        v = _to_int(el.get("value"), 0)
        k = (el.get("key") or "").replace("Percent", "")
        if v > best_v:
            best_v = v
            best_k = k
    return best_k or ((model.get("root") or {}).get("race") or "physical")


def _max_hit(model: Dict[str, Any]) -> int:
    top = 0
    for sp in model.get("attacks") or []:
        nm = (sp.get("name") or "").strip().lower()
        if nm == "healing":
            continue
        mn = abs(_to_int(sp.get("min"), 0))
        mx_v = abs(_to_int(sp.get("max"), 0))
        top = max(top, mn, mx_v)
    return top


def _expected_gold_for_loot(loot: List[Dict[str, Any]], items: ItemsIndex, rate_loot: float = 1.0) -> float:
    total = 0.0
    for row in loot:
        raw_id = str(row.get("id") or "").strip()
        if not raw_id.isdigit():
            continue
        iid = int(raw_id)
        chance = _to_int(row.get("chance"), 0)
        if chance <= 0:
            continue
        prob = min(1.0, chance * max(0.0, rate_loot) / 100000.0)
        cmax = max(1, _to_int(row.get("countmax"), 1))
        cmin = max(1, min(cmax, _to_int(row.get("countmin"), 1)))
        avg_count = (cmin + cmax) / 2.0
        unit_val = COIN_VALUE.get(iid, items.price_of(iid))
        total += prob * avg_count * unit_val
    return round(total, 1)


def _in_game_text(model: Dict[str, Any], pt_name: str = "") -> Dict[str, str]:
    root = model.get("root") or {}
    name = (root.get("name") or "").strip()
    desc = (root.get("nameDescription") or "").strip() or _make_article_desc(name)
    look_line = f"You see {desc}."
    if pt_name and pt_name.lower() != name.lower():
        look_line_pt = f"Você vê {pt_name}."
    else:
        look_line_pt = f"Você vê {desc}."
    return {"en": look_line, "pt": look_line_pt, "pt_name": pt_name}


def _percentile(values: List[float], target: float) -> int:
    if not values:
        return 50
    below = sum(1 for v in values if v < target)
    equal = sum(1 for v in values if v == target)
    return round((below + 0.5 * equal) * 100.0 / len(values))


class MonsterStore:
    def __init__(self, cfg: ForgeConfig, items: ItemsIndex, ownership: OwnershipMap, lists: Dict[str, Any]) -> None:
        self.cfg = cfg
        self.items = items
        self.ownership = ownership
        self.lists = lists
        self._lock = threading.Lock()
        self.entries: Dict[str, Dict[str, Any]] = {}
        self.families: Dict[str, str] = {}
        self.boss_names_pt: Dict[str, str] = {}
        self.pool_info: Dict[str, Dict[str, Any]] = {}
        self.added_loot: Dict[str, List[Dict[str, Any]]] = {}
        self.base_types_sha: set[str] = set()
        self.rate_loot: float = 1.0
        self.undo_stack: List[Dict[str, Any]] = []
        self.reload()

    def reload(self) -> None:
        repo = self.cfg.resolved_repo_dir()
        base = self.cfg.resolved_base_dir()
        mdir = repo / "server" / "data" / "monster"

        self.rate_loot = self._read_rate_loot(base)
        self.families = self._load_families(mdir / "monster_families.csv")
        self.boss_names_pt = self._load_boss_names_pt(mdir / "boss_names_pt.csv")
        self.pool_info = self._load_bounty_pool(repo / "server" / "data" / "scripts" / "chaos" / "bounty_pool.lua")
        self.base_types_sha = self._load_base_hashes(mdir)
        self.added_loot = self._load_added_loot(repo / "server")

        new_entries: Dict[str, Dict[str, Any]] = {}

        # 1. Editable Chaos XML monsters (318)
        xml_root = mdir / "monsters" / "chaos"
        if xml_root.is_dir():
            for p in sorted(xml_root.rglob("*.xml")):
                rel = str(p.relative_to(xml_root)).replace(os.sep, "/")
                mid = f"xml:{rel}"
                info = mx.read_monster_file(p)
                model = mx.parse_monster_xml(info["raw_text"])
                name = (model["root"].get("name") or p.stem).strip()
                pool = self.pool_info.get(name.lower())
                is_boss = _is_boss_model(model, rel)
                eff_lv = _effective_level(model, pool["level"] if pool else None)
                category = "boss" if is_boss else ("pet" if rel.startswith("pets/") else ("hunt" if pool else "other"))
                added = self.added_loot.get(name.lower(), [])
                gold = _expected_gold_for_loot(model.get("loot") or [], self.items, self.rate_loot)
                if added:
                    gold = round(
                        gold + sum(
                            min(1.0, r["chance"] * self.rate_loot / 100000.0) * r["price"]
                            for r in added
                        ),
                        1,
                    )
                new_entries[mid] = {
                    "id": mid,
                    "source": "xml",
                    "editable": True,
                    "rel_path": rel,
                    "file_path": str(p),
                    "repo_rel": str(p.relative_to(repo)).replace(os.sep, "/"),
                    "encoding": info["encoding"],
                    "name": name,
                    "pt_name": self.boss_names_pt.get(name.lower(), ""),
                    "family": self.families.get(name.lower(), ""),
                    "category": category,
                    "is_boss": is_boss,
                    "level": eff_lv,
                    "health": _to_int((model.get("health") or {}).get("max"), 0),
                    "experience": _to_int((model.get("root") or {}).get("experience"), 0),
                    "speed": _to_int((model.get("root") or {}).get("speed"), 0),
                    "max_hit": _max_hit(model),
                    "expected_gold": gold,
                    "race": (model["root"].get("race") or "").strip(),
                    "element": _main_element(model),
                    "look_type": _to_int((model.get("look") or {}).get("type"), 0),
                    "look": _look_parts(model.get("look") or {}),
                    "spawns": pool["spawns"] if pool else 0,
                    "locked_count": len(self.ownership.locked_fields(rel, name)),
                }

        # 2. Read-only Chaos Lua monsters (5)
        lua_root = mdir / "lua" / "chaos"
        if lua_root.is_dir():
            for p in sorted(lua_root.rglob("*.lua")):
                txt = p.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r'createMonsterType\(\s*"([^"]+)"', txt)
                if not m:
                    continue
                name = m.group(1).strip()
                rel = str(p.relative_to(lua_root)).replace(os.sep, "/")
                mid = f"lua:{rel}"
                hp = re.search(r"\bmonster\.maxHealth\s*=\s*(\d+)", txt)
                xp = re.search(r"\bmonster\.experience\s*=\s*(\d+)", txt)
                spd = re.search(r"\bmonster\.speed\s*=\s*(\d+)", txt)
                look = re.search(r"\blookType\s*=\s*(\d+)", txt)
                race = re.search(r'\bmonster\.race\s*=\s*"([^"]+)"', txt)
                pool = self.pool_info.get(name.lower())
                new_entries[mid] = {
                    "id": mid,
                    "source": "lua",
                    "editable": False,
                    "rel_path": rel,
                    "file_path": str(p),
                    "repo_rel": str(p.relative_to(repo)).replace(os.sep, "/"),
                    "encoding": "utf-8",
                    "name": name,
                    "pt_name": self.boss_names_pt.get(name.lower(), ""),
                    "family": self.families.get(name.lower(), ""),
                    "category": "hunt" if pool else "other",
                    "is_boss": False,
                    "level": round(pool["level"]) if pool and pool["level"] else 1,
                    "health": int(hp.group(1)) if hp else 0,
                    "experience": int(xp.group(1)) if xp else 0,
                    "speed": int(spd.group(1)) if spd else 0,
                    "max_hit": 0,
                    "expected_gold": 0.0,
                    "race": race.group(1) if race else "",
                    "element": race.group(1) if race else "physical",
                    "look_type": int(look.group(1)) if look else 0,
                    "look": _base_lua(txt)["look"],
                    "spawns": pool["spawns"] if pool else 0,
                    "locked_count": 0,
                }

        # 3. Read-only base monsters (names from CSV, optional details if base_dir is set)
        base_csv = mdir / "base_monster_names.csv"
        if base_csv.is_file():
            with base_csv.open(encoding="utf-8", errors="ignore", newline="") as fh:
                rows = list(csv.DictReader(fh))
                found = read_base_monsters(base, [(r.get("name") or "").strip() for r in rows if (r.get("kind") or "monster").strip() == "monster"])
                for row in rows:
                    if (row.get("kind") or "monster").strip() != "monster":
                        continue
                    nm = (row.get("name") or "").strip()
                    if not nm:
                        continue
                    slug = _slugify(nm)
                    mid = f"base:{slug}"
                    if mid in new_entries:
                        continue
                    pool = self.pool_info.get(nm.lower())
                    file = found.get(nm.lower()) or {}
                    new_entries[mid] = {
                        "id": mid,
                        "source": "base",
                        "editable": False,
                        "rel_path": slug,
                        "file_path": "",
                        "repo_rel": "server/data/monster/base_monster_names.csv",
                        "encoding": "utf-8",
                        "name": nm,
                        "pt_name": self.boss_names_pt.get(nm.lower(), ""),
                        "family": self.families.get(nm.lower(), ""),
                        "category": "hunt" if pool else "other",
                        "is_boss": False,
                        "level": round(pool["level"]) if pool and pool["level"] else file.get("level", 0),
                        "health": file.get("health") or (int(pool["health"]) if pool else 0),
                        "experience": file.get("experience") or (int(pool["exp"]) if pool else 0),
                        "speed": file.get("speed", 0),
                        "max_hit": 0,
                        "expected_gold": 0.0,
                        "race": file.get("race", ""),
                        "element": "",
                        "look_type": file["look_type"] if file else (int(pool["look"]) if pool else 0),  # the installed file: the looks the install steps gave
                        "look": file.get("look") or _look_parts({}),
                        "spawns": pool["spawns"] if pool else 0,
                        "locked_count": 0,
                    }

        with self._lock:
            self.entries = new_entries

    @staticmethod
    def _read_rate_loot(base_dir: Optional[Path]) -> float:
        if base_dir is None:
            return 1.0
        cfg_lua = base_dir.parent / "config.lua"
        if not cfg_lua.is_file():
            return 1.0
        txt = cfg_lua.read_text(encoding="utf-8-sig", errors="replace")
        m = re.search(r"^\s*rateLoot\s*=\s*([\d.]+)", txt, re.M)
        return float(m.group(1)) if m else 1.0

    @staticmethod
    def _load_families(path: Path) -> Dict[str, str]:
        out: Dict[str, str] = {}
        if path.is_file():
            with path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    nm = (row.get("name") or "").strip().lower()
                    fam = (row.get("family") or "").strip()
                    if nm and fam:
                        out[nm] = fam
        return out

    @staticmethod
    def _load_boss_names_pt(path: Path) -> Dict[str, str]:
        out: Dict[str, str] = {}
        if path.is_file():
            with path.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    nm = (row.get("name") or "").strip().lower()
                    pt = (row.get("pt") or "").strip()
                    if nm and pt:
                        out[nm] = pt
        return out

    @staticmethod
    def _load_bounty_pool(path: Path) -> Dict[str, Dict[str, Any]]:
        out: Dict[str, Dict[str, Any]] = {}
        if not path.is_file():
            return out
        txt = path.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"\{([^{}]*\bname\s*=\s*\"([^\"]+)\"[^{}]*)\}", txt):
            body, name = m.group(1), m.group(2)
            def _num(key: str) -> float:
                km = re.search(rf"\b{key}\s*=\s*([\d.]+)", body)
                return float(km.group(1)) if km else 0.0
            out[name.lower()] = {
                "level": _num("level"),
                "spawns": int(_num("spawns")),
                "health": int(_num("health")),
                "exp": int(_num("exp")),
                "look": int(_num("look")),
            }
        return out

    @staticmethod
    def _load_base_hashes(mdir: Path) -> set[str]:
        hashes: set[str] = set()
        hp = mdir / "base_monster_hashes.txt"
        if hp.is_file():
            hashes = {ln.strip() for ln in hp.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()}
        renames: Dict[str, str] = {}
        rp = mdir / "base_monster_names.csv"
        if rp.is_file():
            with rp.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    if (row.get("kind") or "monster").strip() == "monster":
                        renames[(row.get("sha256") or "").strip().lower()] = (row.get("name") or "").strip()
        return {_sha_lower(renames[h]) if h in renames else h for h in hashes}

    def _load_added_loot(self, server_dir: Path) -> Dict[str, List[Dict[str, Any]]]:
        script = server_dir / "tools" / "audit_monster_loot_rows.lua"
        if not script.is_file():
            return {}
        try:
            res = subprocess.run(
                ["luajit", str(script)],
                cwd=str(server_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            if res.returncode != 0:
                return {}
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return {}
        out: Dict[str, List[Dict[str, Any]]] = {}
        for line in res.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) == 5 and parts[0] == "row":
                src, mname, raw_id, raw_ch = parts[1], parts[2].lower(), parts[3], parts[4]
                if not raw_id.isdigit():
                    continue
                iid = int(raw_id)
                chance = int(float(raw_ch))
                out.setdefault(mname, []).append({
                    "source": src,
                    "id": iid,
                    "name": self.items.name_of(iid),
                    "chance": chance,
                    "price": self.items.price_of(iid),
                })
        return out

    def counts(self) -> Dict[str, int]:
        with self._lock:
            vals = list(self.entries.values())
        return {
            "total": len(vals),
            "xml_monsters": sum(1 for r in vals if r["source"] == "xml"),
            "lua_monsters": sum(1 for r in vals if r["source"] == "lua"),
            "base_monsters": sum(1 for r in vals if r["source"] == "base"),
            "bosses": sum(1 for r in vals if r["is_boss"]),
            "hunts": sum(1 for r in vals if r["category"] == "hunt"),
        }

    def list_summary(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = [dict(r) for r in self.entries.values()]
        rows.sort(key=lambda r: (0 if r["source"] == "xml" else (1 if r["source"] == "lua" else 2), r["name"].lower()))
        return rows

    def _neighbors_for(self, monster_id: str, level: int, is_boss: bool, health: int, max_hit: int, exp: int, gold: float) -> Dict[str, Any]:
        with self._lock:
            if level > 0:
                mode = "level"
                band = max(15, round(level * 0.20))
                peers = [
                    r for r in self.entries.values()
                    if r["source"] == "xml"
                    and r["id"] != monster_id
                    and r["is_boss"] == is_boss
                    and r["level"] > 0
                    and abs(r["level"] - level) <= band
                ]
                lv_min, lv_max = max(1, level - band), level + band
            else:
                mode = "hp"
                lo_hp = max(1.0, health * 0.5)
                hi_hp = max(lo_hp, health * 2.0)
                peers = [
                    r for r in self.entries.values()
                    if r["source"] == "xml"
                    and r["id"] != monster_id
                    and r["level"] == 0
                    and lo_hp <= float(r["health"]) <= hi_hp
                ]
                lv_min, lv_max = 0, 0
        metrics = {}
        for key, val in (("health", float(health)), ("max_hit", float(max_hit)), ("experience", float(exp)), ("expected_gold", float(gold))):
            pvals = [float(p[key]) for p in peers if p.get(key) is not None]
            med = round(statistics.median(pvals), 1) if pvals else val
            metrics[key] = {
                "value": val,
                "median": med,
                "percentile": _percentile(pvals, val),
            }
        return {"mode": mode, "count": len(peers), "level_min": lv_min, "level_max": lv_max, "metrics": metrics}

    def _prices(self, ids: List[str]) -> Dict[int, List[Any]]:
        """item id -> name and what an NPC pays, for the loot simulator of the page"""
        return {int(i): [self.items.name_of(int(i)), self.items.price_of(int(i))] for i in ids if i.isdigit()}

    def detail(self, monster_id: str) -> Dict[str, Any]:
        with self._lock:
            meta = self.entries.get(monster_id)
        if not meta:
            raise KeyError(f"Monster not found: {monster_id}")
        if meta["source"] == "xml":
            p = Path(meta["file_path"])
            info = mx.read_monster_file(p)
            model = mx.parse_monster_xml(info["raw_text"])
            locks = self.ownership.locked_fields(meta["rel_path"], meta["name"])
            added = self.added_loot.get(meta["name"].lower(), [])
            validation = self.validate_monster(monster_id, model, orig_model=model)
            neighbors = self._neighbors_for(
                monster_id,
                meta["level"],
                meta["is_boss"],
                meta["health"],
                meta["max_hit"],
                meta["experience"],
                meta["expected_gold"],
            )
            return {
                "meta": dict(meta),
                "editable": True,
                "model": model,
                "raw_xml": info["raw_text"],
                "locked_fields": locks,
                "look_idle": self.ownership.idle_info(meta["look_type"], meta["name"]),
                "added_loot": added,
                "rate_loot": self.rate_loot,
                "prices": self._prices([str(r.get("id") or "") for r in model.get("loot") or []] + [str(r["id"]) for r in added]),
                "neighbors": neighbors,
                "validation": validation,
                "in_game_text": _in_game_text(model, meta.get("pt_name", "")),
                "resist_caps": {
                    "normal": self.ownership.resist_cap_normal,
                    "boss": self.ownership.resist_cap_boss,
                    "fire_resist_percent": self.ownership.fire_resist_percent,
                },
            }

        # Read-only Lua / base monster view
        raw_text = ""
        if meta["source"] == "lua" and meta["file_path"]:
            raw_text = Path(meta["file_path"]).read_text(encoding="utf-8", errors="ignore")
        return {
            "meta": dict(meta),
            "editable": False,
            "model": {
                "root": {"name": meta["name"], "nameDescription": _make_article_desc(meta["name"]), "race": meta["race"], "experience": str(meta["experience"]), "speed": str(meta["speed"])},
                "health": {"now": str(meta["health"]), "max": str(meta["health"])},
                "look": dict({k: str(meta["look"][k]) for k in LOOK_PARTS}, type=str(meta["look_type"] or ""), typeex=str(meta["look"]["item"] or "")),
                "flags": [],
                "attacks": [],
                "defenses": {"armor": "", "defense": "", "spells": []},
                "elements": [],
                "immunities": [],
                "events": [],
                "loot": [],
            },
            "raw_xml": raw_text,
            "locked_fields": [],
            "look_idle": self.ownership.idle_info(meta["look_type"], meta["name"]),
            "added_loot": self.added_loot.get(meta["name"].lower(), []),
            "rate_loot": self.rate_loot,
            "neighbors": None,
            "validation": {"ok": True, "errors": [], "warnings": []},
            "in_game_text": _in_game_text({"root": {"name": meta["name"]}}, meta.get("pt_name", "")),
            "resist_caps": {
                "normal": self.ownership.resist_cap_normal,
                "boss": self.ownership.resist_cap_boss,
                "fire_resist_percent": self.ownership.fire_resist_percent,
            },
        }

    def picture_of(self, monster: str) -> Optional[Dict[str, int]]:
        """what draws a monster, by its id or its name: {type, head, body, legs, feet, addons, item}"""
        with self._lock:
            e = self.entries.get(monster) or next((r for r in self.entries.values() if r["name"].lower() == monster.lower()), None)
        return dict(e["look"], type=e["look_type"]) if e else None

    def validate_monster(self, monster_id: str, model: Dict[str, Any], orig_model: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        errors: List[Dict[str, str]] = []
        warnings: List[Dict[str, str]] = []

        def err(field: str, code: str, message: str) -> None:
            errors.append({"field": field, "code": code, "message": message})

        def warn(field: str, code: str, message: str) -> None:
            warnings.append({"field": field, "code": code, "message": message})

        root = model.get("root") or {}
        name = (root.get("name") or "").strip()
        if not name:
            err("root.name", "name.missing", "Nome do monstro é obrigatório.")
        else:
            low = name.lower()
            with self._lock:
                for other_id, other in self.entries.items():
                    if other_id != monster_id and other["source"] in ("xml", "lua") and other["name"].lower() == low:
                        err("root.name", "name.duplicate", f"Nome já usado por {other['rel_path']}.")
                        break
            if _sha_lower(name) in self.base_types_sha and monster_id != f"lua:{name.lower()}.lua":
                err("root.name", "name.base-type", "Nome conflita com um monstro da base.")

        nd = (root.get("nameDescription") or "").strip()
        m_art = re.match(r"(an?) ([A-Za-z])", nd)
        if m_art and m_art.group(2).lower() != "u":
            if (m_art.group(1) == "an") != (m_art.group(2).lower() in "aeio"):
                warn("root.nameDescription", "name.article", f"Artigo incorreto em '{nd}'.")

        race = (root.get("race") or "").strip().lower()
        if race and race not in self.lists["races"]:
            err("root.race", "race", f"Raça inválida: {race!r}.")
        skull = (root.get("skull") or "").strip().lower()
        if skull and skull not in self.lists["skulls"]:
            err("root.skull", "skull", f"Skull inválida: {skull!r}.")

        h = model.get("health") or {}
        hnow, hmax = _to_int(h.get("now"), -1), _to_int(h.get("max"), -1)
        if hmax <= 0 or hnow < 0 or hnow > hmax:
            err("health.max", "health", f"Vida inválida: now={hnow}, max={hmax} (exige 0 <= now <= max e max > 0).")

        lv = model.get("level")
        top_lv = _to_int((lv or {}).get("max"), 0)
        spd = _to_int(root.get("speed"), 0)
        max_spd = self.lists["max_speed"]
        scaled_spd = spd * (1 + cl.LEVEL_SPEED * top_lv)
        if spd < 0 or scaled_spd > max_spd:
            err("root.speed", "speed", f"Velocidade {spd} (escalada {scaled_spd:.0f}) fora do limite 0..{max_spd}.")

        look = model.get("look") or {}
        ltype = _to_int(look.get("type"), 0)
        ltypeex = _to_int(look.get("typeex"), 0)
        blank_set = set(self.lists["blank_outfits"])
        if ltype <= 0 and ltypeex <= 0:
            err("look.type", "look.missing", "Informe look type ou typeex.")
        elif ltype > 0:
            if ltype > self.lists["pair_outfits"]:
                err("look.type", "look.pair", f"lookType {ltype} acima do limite {self.lists['pair_outfits']} ({self.lists['pair_name']}).")
            elif ltype in blank_set:
                err("look.type", "look.pair", f"lookType {ltype} está vazio no {self.lists['pair_name']}.")

        loot = model.get("loot") or []
        corpse = _to_int(look.get("corpse"), 0)
        if loot and corpse <= 0:
            err("look.corpse", "corpse.none", "Monstro com loot precisa de corpse > 0.")

        tc = model.get("targetchange")
        if tc and (str(tc.get("interval", "")) != "" or str(tc.get("chance", "")) != ""):
            if _to_int(tc.get("chance"), -1) > 100 or _to_int(tc.get("chance"), -1) < 0:
                err("targetchange.chance", "targetchange", "Chance de targetchange deve ficar entre 0 e 100.")

        vo = model.get("voices")
        if vo and (vo.get("entries") or []):
            if _to_int(vo.get("chance"), -1) > 100 or _to_int(vo.get("chance"), -1) < 0:
                err("voices.chance", "voices", "Chance de falas deve ficar entre 0 e 100.")
            for v in vo["entries"]:
                if not (v.get("sentence") or "").strip():
                    err("voices", "voices", "Fala vazia não permitida.")

        known_flags = {f.lower() for f in self.lists["flags"]}
        flags_map: Dict[str, str] = {}
        for fl in model.get("flags") or []:
            fk = (fl.get("key") or "").strip().lower()
            fv = str(fl.get("value") if fl.get("value") is not None else "")
            if fk not in known_flags:
                err(f"flags.{fk}", "flag.unknown", f"Flag desconhecida: {fk!r}.")
            flags_map[fk] = fv
        if _to_int(flags_map.get("staticattack"), 0) > 100:
            err("flags.staticattack", "flag.range", "staticattack deve ser <= 100.")
        if "targetdistance" in flags_map and _to_int(flags_map["targetdistance"], 1) < 1:
            err("flags.targetdistance", "flag.range", "targetdistance deve ser >= 1.")
        if hmax > 0 and _to_int(flags_map.get("runonhealth"), 0) >= hmax * (1 + cl.LEVEL_HEALTH * top_lv):
            if name.lower() not in {"treasure goblin", "gem goblin", "shard goblin"}:
                err("flags.runonhealth", "flag.runonhealth", "runonhealth >= vida máxima (o monstro sempre foge).")
        if flags_map.get("canpushcreatures") == "1" and flags_map.get("pushable") == "1":
            err("flags.pushable", "flag.pushable", "pushable=1 não combina com canpushcreatures=1.")
        for k in ("summonable", "convinceable"):
            if flags_map.get(k) == "1":
                err(f"flags.{k}", "flag.tameable", f"{k}=1 proibido: monstros Chaos não são invocados por jogador.")

        is_boss = flags_map.get("isboss") == "1"
        res_cap = self.ownership.resist_cap_boss if is_boss else self.ownership.resist_cap_normal
        imm_set = set()
        known_imm = set(self.lists["immunities"])
        still = any((f.get("key") or "") == "attackable" and str(f.get("value")) == "0" for f in model.get("flags") or [] if isinstance(f, dict)) if isinstance(model.get("flags"), list) else str((model.get("flags") or {}).get("attackable", "1")) == "0"
        for im in model.get("immunities") or []:
            ik = (im.get("key") or "").strip().lower()
            iv = str(im.get("value", "1"))
            if ik not in known_imm:
                err("immunities", "immunity.unknown", f"Imunidade desconhecida: {ik!r}.")
            elif iv == "1" or im.get("style") == "name":
                if ik == "fire" and not still:  # a pet nobody can attack may have it, as in check_content.py
                    err("immunities", "immunity.fire", f"Imunidade a fogo proibida (use firePercent={self.ownership.fire_resist_percent}).")
                imm_set.add(cl.IMMUNITY_TYPE.get(ik, ik))

        known_elems = set(self.lists["elements"])
        seen_types: Dict[str, str] = {}
        for el in model.get("elements") or []:
            ek = (el.get("key") or "").strip()
            ev = _to_int(el.get("value"), 0)
            if ek not in known_elems:
                err("elements", "element.unknown", f"Elemento desconhecido: {ek!r}.")
                continue
            typ = cl.ELEMENT_TYPE.get(ek, ek)
            if typ in seen_types:
                err("elements", "element.twice", f"{ek} duplica o tipo {typ} (já em {seen_types[typ]}).")
            seen_types[typ] = ek
            if typ in imm_set:
                err("elements", "element.immune", f"{ek} definido junto com imunidade a {typ}.")
            if ev > res_cap:
                err("elements", "element.cap", f"{ek}={ev} acima do teto ({res_cap}% para {'boss' if is_boss else 'normal'}).")

        known_spells = {s.lower() for s in self.lists["spells"]}
        dmg_spells = {s.lower() for s in self.lists["damage_spells"]}
        magic_fx = set(self.lists["magic_effects"])
        hashed = set(self.lists.get("effect_hashes") or [])  # names the base takes that are kept as digests (fix_monster_xml.py)

        def by_digest(v: str) -> bool:
            return hashlib.sha256(v.encode("utf-8")).hexdigest() in hashed

        shoot_fx = set(self.lists["shoot_effects"])
        for block_name, sp_list in (("attacks", model.get("attacks") or []), ("defenses", (model.get("defenses") or {}).get("spells") or [])):
            for idx, sp in enumerate(sp_list):
                sn = (sp.get("name") or "").strip().lower()
                sc = (sp.get("script") or "").strip()
                if not sn and not sc:
                    err(block_name, "spell.name", f"{block_name}[{idx}]: informe name ou script.")
                    continue
                if sn and not sc and sn not in known_spells:
                    err(block_name, "spell.unknown", f"{block_name}[{idx}]: magia desconhecida {sn!r}.")
                if sn != "melee" and not sc and str(sp.get("chance", "")).strip() == "":
                    err(block_name, "spell.chance", f"{block_name}[{idx}] ({sn}): informe chance (1..100).")
                if str(sp.get("chance", "")).strip() != "" and _to_int(sp.get("chance"), 0) > 100:
                    err(block_name, "spell.chance", f"{block_name}[{idx}] ({sn}): chance acima de 100.")
                mn, mx_v = _to_int(sp.get("min"), 0), _to_int(sp.get("max"), 0)
                if abs(mn) > abs(mx_v):
                    err(block_name, "spell.min-max", f"{block_name}[{idx}] ({sn}): |min| ({mn}) > |max| ({mx_v}).")
                if sn in dmg_spells and (mn > 0 or mx_v > 0):
                    err(block_name, "spell.sign", f"{block_name}[{idx}] ({sn}): dano precisa ser negativo.")
                if sn == "healing" and (mn < 0 or mx_v < 0):
                    err(block_name, "spell.sign", f"{block_name}[{idx}] (healing): cura precisa ser positiva.")
                if sn != "healing" and max(abs(mn), abs(mx_v)) > self.lists["max_hit"]:
                    err(block_name, "spell.big-hit", f"{block_name}[{idx}] ({sn}): golpe acima de {self.lists['max_hit']}.")
                afx = (sp.get("areaEffect") or "").strip().lower()
                if afx and afx not in magic_fx and not by_digest(afx):
                    err(block_name, "spell.effect", f"{block_name}[{idx}]: areaEffect {afx!r} inválido.")
                sfx = (sp.get("shootEffect") or "").strip().lower()
                if sfx and sfx not in shoot_fx and not by_digest(sfx):
                    err(block_name, "spell.effect", f"{block_name}[{idx}]: shootEffect {sfx!r} inválido.")

        throwables = set(self.lists["throwable_ids"])
        bag_ids = set(self.lists["bag_ids"])
        xp = _to_int(root.get("experience"), 0)
        if xp > 0 and not loot and name.lower() not in set(self.lists["lootless_ok"]):
            err("loot", "loot.empty", "Monstro com XP > 0 precisa de ao menos 1 item no loot.")
        for idx, it in enumerate(loot):
            raw_id = str(it.get("id") or "").strip()
            if not raw_id.isdigit():
                err("loot", "loot.id", f"loot[{idx}]: informe um item id numérico.")
                continue
            iid = int(raw_id)
            if iid in throwables:
                err("loot", "loot.throwable", f"loot[{idx}]: arma de arremesso {iid} é proibida no jogo.")
            if iid in bag_ids:
                warn("loot", "loot.bag", f"loot[{idx}]: id {iid} é bolsa/corpo (evitar no loot).")
            if iid > self.lists["base_max_item"] and iid not in self.items.our_ids:
                err("loot", "item.unknown", f"loot[{idx}]: item {iid} acima da base e ausente em server/data/items.")
            ch = _to_int(it.get("chance"), 0)
            if ch < 1 or ch > 100000:
                err("loot", "loot.chance", f"loot[{idx}]: chance {ch} fora de 1..100000.")
            cm = str(it.get("countmax") or "").strip()
            if cm != "" and _to_int(cm, 0) < 1:
                err("loot", "loot.countmax", f"loot[{idx}]: countmax precisa ser >= 1.")

        # Idle look check (warning)
        idle = self.ownership.idle_info(ltype, name)
        if ltype > 0 and idle["known"] and not idle["idle"] and not idle["allow_reason"]:
            warn("look.type", "look.idle", f"lookType {ltype} não tem animação idle registrada.")

        # Warn if editing a field locked by tune_monsters.py / look CSVs
        with self._lock:
            meta = self.entries.get(monster_id)
        if meta and orig_model is not None and meta["source"] == "xml":
            locks = self.ownership.locked_fields(meta["rel_path"], meta["name"])
            for lk in locks:
                if self._field_changed(orig_model, model, lk["field"]):
                    warn(
                        lk["field"],
                        "owner.locked",
                        f"Campo controlado por {lk['owner_file']} ({lk['key']}). Edição direta será desfeita ao rodar o script.",
                    )

        return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}

    @staticmethod
    def _field_changed(orig: Dict[str, Any], new: Dict[str, Any], field: str) -> bool:
        if field.startswith("root."):
            k = field.split(".", 1)[1]
            return str((orig.get("root") or {}).get(k, "")) != str((new.get("root") or {}).get(k, ""))
        if field.startswith("health."):
            k = field.split(".", 1)[1]
            return str((orig.get("health") or {}).get(k, "")) != str((new.get("health") or {}).get(k, ""))
        if field.startswith("level."):
            k = field.split(".", 1)[1]
            return str((orig.get("level") or {}).get(k, "")) != str((new.get("level") or {}).get(k, ""))
        if field.startswith("look."):
            k = field.split(".", 1)[1]
            return str((orig.get("look") or {}).get(k, "")) != str((new.get("look") or {}).get(k, ""))
        if field.startswith("flags."):
            fk = field.split(".", 1)[1].lower()
            ov = next((str(x.get("value", "")) for x in (orig.get("flags") or []) if (x.get("key") or "").lower() == fk), "")
            nv = next((str(x.get("value", "")) for x in (new.get("flags") or []) if (x.get("key") or "").lower() == fk), "")
            return ov != nv
        if field.startswith("defenses."):
            sub = field.split(".", 1)[1]
            return (orig.get("defenses") or {}).get(sub) != (new.get("defenses") or {}).get(sub)
        return orig.get(field) != new.get(field)

    def preview_diff(self, monster_id: str, new_model: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            meta = self.entries.get(monster_id)
        if not meta or not meta["editable"]:
            raise ValueError("Monster is read-only or not found.")
        p = Path(meta["file_path"])
        info = mx.read_monster_file(p)
        orig_model = mx.parse_monster_xml(info["raw_text"])
        new_xml = mx.apply_edits(info["raw_text"], orig_model, new_model)
        validation = self.validate_monster(monster_id, new_model, orig_model=orig_model)
        diff = _diff_text(info["raw_text"], new_xml, meta["repo_rel"])
        is_boss = _is_boss_model(new_model, meta["rel_path"])
        lv = _effective_level(new_model, (self.pool_info.get(meta["name"].lower()) or {}).get("level"))
        hp = _to_int((new_model.get("health") or {}).get("max"), 0)
        xp = _to_int((new_model.get("root") or {}).get("experience"), 0)
        hit = _max_hit(new_model)
        gold = _expected_gold_for_loot(new_model.get("loot") or [], self.items, self.rate_loot)
        return {
            "changed": new_xml != info["raw_text"],
            "diff": diff,
            "validation": validation,
            "new_xml": new_xml,
            "in_game_text": _in_game_text(new_model, meta.get("pt_name", "")),
            "neighbors": self._neighbors_for(monster_id, lv, is_boss, hp, hit, xp, gold),
            "expected_gold": gold,
        }

    def save_monster(self, monster_id: str, new_model: Dict[str, Any]) -> Dict[str, Any]:
        preview = self.preview_diff(monster_id, new_model)
        if not preview["validation"]["ok"]:
            return {"ok": False, "error": "Corrija os erros de validação antes de gravar.", **preview}
        if not preview["changed"]:
            return {"ok": True, "changed": False, "message": "Nenhuma alteração para gravar.", **preview}

        with self._lock:
            meta = self.entries[monster_id]
        target = ensure_under(Path(meta["file_path"]), self.cfg.monster_root())
        old_bytes = target.read_bytes()
        enc = meta["encoding"]
        new_bytes = preview["new_xml"].encode(enc)

        bdir = self.cfg.backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        slug = _slugify(meta["rel_path"].replace("/", "_"))
        backup_path = bdir / f"{stamp}_{slug}.bak"
        backup_path.write_bytes(old_bytes)

        tmp = target.with_suffix(target.suffix + ".forge.tmp")
        tmp.write_bytes(new_bytes)
        os.replace(tmp, target)

        undo_entry = seal({
            "kind": "save",
            "monster_id": monster_id,
            "name": meta["name"],
            "files": [{"path": str(target), "old_bytes": old_bytes, "existed": True}],
            "backup": str(backup_path),
            "timestamp": stamp,
        })
        self.undo_stack.append(undo_entry)
        self.reload()
        return {"ok": True, "changed": True, "backup": str(backup_path), "undo_entry": undo_entry, "undo_count": len(self.undo_stack), **preview}

    def create_monster(
        self,
        *,
        name: str,
        name_description: str = "",
        folder: str = "",
        copy_from: str = "",
        family: str = "",
        pt_name: str = "",
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Nome do novo monstro é obrigatório.")
        slug = _slugify(clean_name)
        rel_folder = (folder or "").strip().strip("/").replace("\\", "/")
        if rel_folder and not re.fullmatch(r"[a-z0-9_]+(?:/[a-z0-9_]+)*", rel_folder):
            raise ValueError("Pasta inválida.")
        rel_path = f"{rel_folder}/{slug}.xml" if rel_folder else f"{slug}.xml"
        chaos_root = self.cfg.monster_root() / "monsters" / "chaos"
        target = ensure_under(chaos_root / rel_path, chaos_root)
        if target.exists():
            raise ValueError(f"Arquivo já existe: {rel_path}")

        if copy_from:
            with self._lock:
                src_meta = self.entries.get(copy_from)
            if not src_meta or src_meta["source"] != "xml":
                raise ValueError(f"Monstro origem inválido: {copy_from}")
            src_info = mx.read_monster_file(Path(src_meta["file_path"]))
            model = copy.deepcopy(mx.parse_monster_xml(src_info["raw_text"]))
            encoding = src_info["encoding"].upper()
        else:
            encoding = "UTF-8"
            model = {
                "root": {"name": clean_name, "nameDescription": "", "race": "blood", "experience": "100", "speed": "180", "manacost": "0", "skull": "", "script": ""},
                "health": {"now": "200", "max": "200"},
                "level": {"min": "10", "max": "20"},
                "look": {"type": "129", "corpse": "6068"},
                "targetchange": {"attr_name": "interval", "interval": "4000", "chance": "10"},
                "flags": [
                    {"key": "summonable", "value": "0"},
                    {"key": "attackable", "value": "1"},
                    {"key": "hostile", "value": "1"},
                    {"key": "illusionable", "value": "0"},
                    {"key": "convinceable", "value": "0"},
                    {"key": "pushable", "value": "0"},
                    {"key": "canpushitems", "value": "1"},
                    {"key": "canpushcreatures", "value": "1"},
                    {"key": "targetdistance", "value": "1"},
                    {"key": "staticattack", "value": "90"},
                    {"key": "runonhealth", "value": "0"},
                ],
                "attacks": [
                    {"name": "melee", "interval": "2000", "min": "0", "max": "-40"},
                ],
                "defenses": {"armor": "10", "defense": "10", "spells": []},
                "elements": [],
                "immunities": [],
                "summons": None,
                "voices": None,
                "events": [],
                "loot": [
                    {"id": "2148", "countmax": "20", "chance": "50000", "comment": "gold coin"},
                ],
            }

        model["root"]["name"] = clean_name
        model["root"]["nameDescription"] = (name_description or "").strip() or _make_article_desc(clean_name)
        new_id = f"xml:{rel_path}"
        validation = self.validate_monster(new_id, model)
        new_xml = mx.render_new_monster_xml(model, encoding="UTF-8" if encoding.lower().startswith("utf") else "ISO-8859-1")
        repo = self.cfg.resolved_repo_dir()
        repo_rel = str(target.relative_to(repo)).replace(os.sep, "/")
        diffs = [_diff_text("", new_xml, repo_rel)]
        writes: Dict[str, Tuple[Optional[bytes], Optional[bytes]]] = {repo_rel: (None, new_xml.encode("utf-8" if encoding.lower().startswith("utf") else "iso-8859-1"))}
        if pt_name.strip() and not _is_boss_model(model, rel_path):
            raise ValueError("O nome em português é só para chefes, e este monstro não tem a marca de chefe. Apague o nome em português ou copie de um chefe.")
        for table, row in (("monster_families.csv", [clean_name, family.strip(), "forge"]), ("boss_names_pt.csv", [clean_name, pt_name.strip(), "created in Cinders Forge"])):
            path = self.cfg.monster_root() / table
            if not row[1] or not path.is_file():
                continue
            old = path.read_bytes()
            new = _with_row(old.decode("utf-8"), row)
            if new is None:
                continue
            changed = {path: new, **_tables_of(repo, table, new)}
            for file, text in changed.items():
                rel, was = file.relative_to(repo).as_posix(), file.read_bytes() if file.is_file() else None
                if was != text.encode("utf-8"):
                    diffs.append(_diff_text((was or b"").decode("utf-8"), text, rel))
                    writes[rel] = (was, text.encode("utf-8"))

        combined_diff = "\n".join(d for d in diffs if d)
        if dry_run or not validation["ok"]:
            return {
                "ok": validation["ok"],
                "dry_run": dry_run,
                "monster_id": new_id,
                "rel_path": rel_path,
                "diff": combined_diff,
                "validation": validation,
            }

        stamp = time.strftime("%Y%m%d_%H%M%S")
        undo_files = write_files(repo, writes, self.cfg.backups_dir(), stamp)
        undo_entry = seal({
            "kind": "create",
            "monster_id": new_id,
            "name": clean_name,
            "files": undo_files,
            "timestamp": stamp,
        })
        self.undo_stack.append(undo_entry)
        self.reload()
        return {
            "ok": True,
            "dry_run": False,
            "monster_id": new_id,
            "rel_path": rel_path,
            "diff": combined_diff,
            "validation": validation,
            "undo_entry": undo_entry,
            "undo_count": len(self.undo_stack),
        }

    def undo_last(self) -> Dict[str, Any]:
        if not self.undo_stack:
            return {"ok": False, "error": "Nada para desfazer."}
        res = self.restore_undo_entry(self.undo_stack[-1])
        self.undo_stack.pop()
        return {**res, "undo_count": len(self.undo_stack)}

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        restored = put_back(entry["files"], self.cfg.resolved_repo_dir())
        self.reload()
        return {
            "ok": True,
            "kind": entry["kind"],
            "monster_id": entry["monster_id"],
            "name": entry["name"],
            "restored": restored,
        }
