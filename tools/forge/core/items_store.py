"""Unified Phase 2 Item Store: chaos_items.xml (unique), CSVs, base items, tooltips,
Cinders bonus conversions, equip rules, reverse used-in index, diff, save, create, undo.
"""
from __future__ import annotations

import csv
import difflib
import os
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from . import items_extra as ie
from . import items_xml as ix
from .config import ForgeConfig, ensure_under
from .items_index import ItemsIndex

CLASS_LINES: Dict[str, List[str]] = {
    "Warrior": ["Warrior", "Juggernaut", "Berserker"],
    "Ranger": ["Ranger", "Deadeye", "Beastmaster"],
    "Mystic": ["Mystic", "Elementalist", "Illusionist"],
    "Thief": ["Thief", "Ninja", "Samurai"],
    "Monk": ["Monk", "Shadowfist", "Iron Sage"],
    "Necromancer": ["Necromancer", "Lich", "Bone Lord"],
    "Templar": ["Templar", "Inquisitor", "Sentinel"],
}

KNOWN_ATTR_KEYS = sorted({
    "absorbPercentDeath",
    "absorbPercentDrown",
    "absorbPercentEarth",
    "absorbPercentEnergy",
    "absorbPercentFire",
    "absorbPercentHoly",
    "absorbPercentIce",
    "absorbPercentPhysical",
    "absorbPercentPoison",
    "ammoType",
    "archetype",
    "armor",
    "attack",
    "attackSpeed",
    "attackspeed",
    "charges",
    "containerSize",
    "criticalHitAmount",
    "criticalHitChance",
    "decayTo",
    "defense",
    "description",
    "duration",
    "elementDeath",
    "elementEarth",
    "elementEnergy",
    "elementFire",
    "elementHoly",
    "elementIce",
    "equipLevel",
    "equipLines",
    "extraDef",
    "extradef",
    "healthGain",
    "healthTicks",
    "hitChance",
    "lifeLeechAmount",
    "lifeLeechChance",
    "magicPoints",
    "magiclevelpoints",
    "manaGain",
    "manaLeechAmount",
    "manaLeechChance",
    "manaTicks",
    "maxHitChance",
    "maxHitPoints",
    "maxManaPoints",
    "mods",
    "range",
    "set",
    "shootType",
    "showattributes",
    "skillAxe",
    "skillClub",
    "skillDist",
    "skillFist",
    "skillShield",
    "skillSword",
    "slotType",
    "speed",
    "weaponType",
    "weight",
})

WEAPON_TYPES = ["sword", "axe", "club", "distance", "wand", "shield", "ammunition", "fist"]
SLOT_TYPES = ["head", "necklace", "backpack", "body", "right-hand", "left-hand", "two-handed", "legs", "feet", "ring", "ammo"]
SHOOT_TYPES = [
    "arcane", "arcanearrow", "arcanebolt", "arrow", "bolt", "burstarrow", "crystallinearrow",
    "death", "diamondarrow", "drillbolt", "earth", "eartharrow", "enchantedspear", "energy",
    "energyball", "envenomedarrow", "etherealspear", "explosion", "fire", "flammingarrow",
    "flasharrow", "greenstar", "holy", "huntingspear", "ice", "infernalbolt", "largerock",
    "leafstar", "onyxarrow", "piercingbolt", "poison", "poisonarrow", "powerbolt", "prismaticbolt",
    "redstar", "royalspear", "royalstar", "shiverarrow", "simplearrow", "smallearth", "smallholy",
    "smallice", "smallstone", "snowball", "spear", "spectralbolt", "suddendeath", "throwingknife",
    "throwingstar", "vortexbolt", "water", "waterarrow", "waterbolt",
]
AMMO_TYPES = ["arrow", "bolt"]

CINDERS_BONUS_KEYS = {
    "attackSpeed",
    "attackspeed",
    "criticalHitChance",
    "criticalHitAmount",
    "lifeLeechChance",
    "lifeLeechAmount",
    "manaLeechChance",
    "manaLeechAmount",
    "elementFire",
    "elementIce",
    "elementEnergy",
    "elementEarth",
    "elementHoly",
    "elementDeath",
    "absorbPercentPhysical",
    "absorbPercentFire",
    "absorbPercentIce",
    "absorbPercentEnergy",
    "absorbPercentEarth",
    "absorbPercentPoison",
    "absorbPercentHoly",
    "absorbPercentDeath",
    "absorbPercentDrown",
    "skillSword",
    "skillAxe",
    "skillClub",
    "skillDist",
    "skillFist",
    "skillShield",
    "magicPoints",
    "magiclevelpoints",
    "maxHitPoints",
    "maxManaPoints",
    "speed",
    "mods",
}

WEAPON_KINDS = {"weapon", "sword", "axe", "club", "bow", "crossbow", "wand", "rod", "staff", "fist", "spear", "quiver", "shield"}
ARMOR_KINDS = {"armor", "helmet", "legs", "boots", "gloves", "ring", "necklace", "amulet", "cape", "cloak"}
CONTAINER_KINDS = {"container", "backpack", "bag", "chest", "box", "crate"}
VALID_SOURCES = ("unique", "csv", "base")


def _to_int(v: Any, default: int = 0) -> int:
    try:
        s = str(v).strip()
        return int(s) if s else default
    except (TypeError, ValueError):
        return default


def _diff_text(old: str, new: str, path_label: str) -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"a/{path_label}",
            tofile=f"b/{path_label}",
            n=3,
        )
    )


def _attrs_map(attrs: List[Dict[str, Any]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for a in attrs or []:
        k = str(a.get("key") or "").strip()
        if k:
            out[k] = "" if a.get("value") is None else str(a.get("value"))
    return out


def format_bonus_conversion(key: str, value: str, mod_labels: Optional[Dict[str, str]] = None) -> str:
    """Human-readable effective game conversion shown beside a Cinders bonus field."""
    val_s = str(value or "").strip()
    if not val_s:
        return ""
    if key in ("attackSpeed", "attackspeed"):
        n = _to_int(val_s, 0)
        if n > 0:
            aps = round(1000.0 / n, 2) if n >= 100 else round(1 + n / 100.0, 2)
            return f"{aps} atk/s" if n >= 100 else f"+{n}% vel. ataque"
    if key == "criticalHitChance":
        return f"{val_s}% chance de crítico"
    if key == "criticalHitAmount":
        return f"+{val_s}% dano crítico extra"
    if key == "lifeLeechChance":
        return f"{val_s}% chance de roubar vida"
    if key == "lifeLeechAmount":
        return f"{val_s}% do dano vira HP"
    if key == "manaLeechChance":
        return f"{val_s}% chance de roubar mana"
    if key == "manaLeechAmount":
        return f"{val_s}% do dano vira MP"
    if key.startswith("absorbPercent"):
        elem = key[len("absorbPercent"):]
        n = _to_int(val_s, 0)
        return f"{'-' if n < 0 else ''}{abs(n)}% dano {elem.lower()} {'recebido' if n < 0 else 'reduzido'}"
    if key.startswith("element"):
        elem = key[len("element"):]
        return f"+{val_s} dano {elem.lower()}"
    if key.startswith("skill"):
        sk = key[len("skill"):]
        return f"+{val_s} skill {sk.lower()}"
    if key in ("magicPoints", "magiclevelpoints"):
        return f"+{val_s} magic level"
    if key == "maxHitPoints":
        return f"+{val_s} HP máx."
    if key == "maxManaPoints":
        return f"+{val_s} MP máx."
    if key == "speed":
        return f"+{val_s} velocidade"
    if key == "mods":
        parts = []
        for tok in val_s.split(","):
            t = tok.strip()
            if ":" not in t:
                continue
            mk, mv = t.split(":", 1)
            lbl = (mod_labels or {}).get(mk.strip(), mk.strip())
            parts.append(f"{lbl}: {mv.strip()}")
        return " · ".join(parts)
    return ""


def _parse_level_from_desc(desc: str) -> int:
    m = re.search(r"(?:Requires|Meant for) level (\d+)", desc or "", re.I)
    return int(m.group(1)) if m else 0


class ItemStore:
    def __init__(self, cfg: ForgeConfig, items_index: ItemsIndex, monster_store: Any = None) -> None:
        self.cfg = cfg
        self.items_index = items_index
        self.monster_store = monster_store
        self._lock = threading.RLock()  # detail() asks itself again under another source
        self.uniques: Dict[int, Dict[str, Any]] = {}
        self.csv_items: Dict[int, Dict[str, Any]] = {}
        self.base_items: Dict[int, Dict[str, Any]] = {}
        self.flavor_pt: Dict[int, str] = {}
        self.not_asked: Dict[int, Dict[str, Any]] = {}
        self.passives: Dict[int, Tuple[str, str]] = {}
        self.mod_keys: Dict[str, Dict[str, str]] = {}
        self.used_in: Dict[int, Dict[str, List[Dict[str, Any]]]] = {}
        self.price_rules: Dict[int, Dict[str, str]] = {}
        self.max_server_id = 0
        self.max_client_id = 0
        self.undo_stack: List[Dict[str, Any]] = []
        self.reload()

    def _chaos_xml_path(self) -> Path:
        return self.cfg.resolved_repo_dir() / "server" / "data" / "items" / "chaos_items.xml"

    def reload(self) -> None:
        repo = self.cfg.resolved_repo_dir()
        items_dir = repo / "server" / "data" / "items"

        flavor_pt = self._load_flavor_pt(items_dir / "unique_flavor_pt.tsv")
        not_asked = self._load_not_asked(items_dir / "unique_level_not_asked.csv")
        mod_keys = self._load_mod_keys(repo / "server" / "data" / "lib")
        passives = self._load_passives(repo / "server")
        price_rules = self._load_price_rules(items_dir / "item_price_rules.csv")

        uniques: Dict[int, Dict[str, Any]] = {}
        max_sid = 0
        max_cid = 0

        # 1. chaos_items.xml (273 editable uniques)
        cxml = items_dir / "chaos_items.xml"
        if cxml.is_file():
            info = ix.read_chaos_items_file(cxml)
            for e in ix.parse_chaos_items_xml(info["raw_text"]):
                iid = int(e["id"])
                max_sid = max(max_sid, iid)
                uniques[iid] = e

        # 2. CSV item tables
        csv_items: Dict[int, Dict[str, Any]] = {}
        if items_dir.is_dir():
            for p in sorted(items_dir.glob("*.csv")):
                if p.name in ("base_item_names.csv", "base_item_values.csv", "base_recipes.csv", "item_price_rules.csv", "unique_level_not_asked.csv"):
                    continue
                try:
                    with p.open(encoding="utf-8", errors="ignore", newline="") as fh:
                        for row in csv.DictReader(fh):
                            raw_sid = (row.get("server_id") or row.get("id") or "").strip()
                            raw_cid = (row.get("client_id") or "").strip()
                            if raw_cid.isdigit():
                                max_cid = max(max_cid, int(raw_cid))
                            if not raw_sid.isdigit():
                                continue
                            sid = int(raw_sid)
                            max_sid = max(max_sid, sid)
                            extra_raw = row.get("extra") or ""
                            extra_pairs = ie.parse_extra(extra_raw)
                            extra_dict = {k: v for k, v in extra_pairs}
                            cur = csv_items.get(sid)
                            if cur is None:
                                nm = (row.get("name") or row.get("label") or row.get("key") or f"item #{sid}").strip()
                                kind = (row.get("kind") or row.get("gear") or extra_dict.get("kind") or "").strip().lower()
                                csv_items[sid] = {
                                    "id": sid,
                                    "client_id": int(raw_cid) if raw_cid.isdigit() else 0,
                                    "name": nm,
                                    "key": (row.get("key") or "").strip(),
                                    "kind": kind,
                                    "mode": (row.get("mode") or "").strip(),
                                    "file": f"server/data/items/{p.name}",
                                    "extra_raw": extra_raw,
                                    "extra_pairs": [{"key": k, "value": v} for k, v in extra_pairs],
                                    "level": _to_int(row.get("level") or extra_dict.get("level"), 0),
                                    "set": (extra_dict.get("set") or "").strip(),
                                    "price": self.items_index.price_of(sid),
                                    "sources": [p.name],
                                }
                            elif p.name not in cur["sources"]:
                                cur["sources"].append(p.name)
                except OSError:
                    continue

        # 2b. The loot pictures of the pairs (O908, O914): they stand in generated Lua tables, not in a CSV
        for p in sorted((repo / "server" / "data" / "lib").glob("chaos_loot_icons*_ids.lua")):
            for key, sid_s, cat, nm in re.findall(r'\["([^"]+)"\] = \{id = (\d+), category = "([^"]+)",(?: kind = "[^"]+",)? name = "([^"]+)"', p.read_text(encoding="utf-8", errors="ignore")):
                sid = int(sid_s)
                max_sid = max(max_sid, sid)
                csv_items.setdefault(sid, {
                    "id": sid, "client_id": sid - 4000, "name": nm, "key": key, "kind": cat, "mode": "", "file": f"server/data/lib/{p.name}", "extra_raw": "",
                    "extra_pairs": [], "level": 0, "set": "", "price": self.items_index.price_of(sid), "sources": [p.name],
                })

        # 3. Base items (names + values)
        base_items: Dict[int, Dict[str, Any]] = {}
        for iid, rec in self.items_index.items.items():
            max_sid = max(max_sid, iid)
            if iid in uniques or iid in csv_items:
                continue
            base_items[iid] = {
                "id": iid,
                "name": rec.get("name") or f"item #{iid}",
                "article": rec.get("article") or "",
                "price": rec.get("price") or 0,
                "container": bool(rec.get("container")),
                "source_tag": rec.get("source") or "base",
            }

        used_in = self._build_used_in(repo)

        with self._lock:
            self.uniques = uniques
            self.csv_items = csv_items
            self.base_items = base_items
            self.flavor_pt = flavor_pt
            self.not_asked = not_asked
            self.passives = passives
            self.mod_keys = mod_keys
            self.price_rules = price_rules
            self.used_in = used_in
            self.max_server_id = max_sid
            self.max_client_id = max_cid

    @staticmethod
    def _load_flavor_pt(path: Path) -> Dict[int, str]:
        out: Dict[int, str] = {}
        if not path.is_file():
            return out
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line or line.startswith("#") or "\t" not in line:
                continue
            raw_id, _, txt = line.partition("\t")
            if raw_id.strip().isdigit() and txt.strip():
                out[int(raw_id.strip())] = txt.strip()
        return out

    @staticmethod
    def _load_not_asked(path: Path) -> Dict[int, Dict[str, Any]]:
        out: Dict[int, Dict[str, Any]] = {}
        if not path.is_file():
            return out
        with path.open(encoding="utf-8", errors="ignore", newline="") as fh:
            for row in csv.DictReader(fh):
                raw_id = (row.get("id") or "").strip()
                if raw_id.isdigit():
                    out[int(raw_id)] = {
                        "name": row.get("name") or "",
                        "slot": row.get("slot") or "",
                        "unique_level": _to_int(row.get("unique_level"), 0),
                        "equip_entry_level": _to_int(row.get("equip_entry_level"), 0),
                        "weapon_entry_level": _to_int(row.get("weapon_entry_level"), 0),
                    }
        return out

    @staticmethod
    def _load_price_rules(path: Path) -> Dict[int, Dict[str, str]]:
        out: Dict[int, Dict[str, str]] = {}
        if not path.is_file():
            return out
        with path.open(encoding="utf-8", errors="ignore", newline="") as fh:
            for row in csv.DictReader(fh):
                raw_id = (row.get("id") or "").strip()
                if raw_id.isdigit():
                    out[int(raw_id)] = {
                        "category": (row.get("category") or "").strip(),
                        "price": (row.get("price") or "").strip(),
                        "note": (row.get("note") or "").strip(),
                    }
        return out

    @staticmethod
    def _load_mod_keys(lib_dir: Path) -> Dict[str, Dict[str, str]]:
        out: Dict[str, Dict[str, str]] = {}
        for fn in ("chaos_item_mods.lua", "chaos_powers.lua"):
            p = lib_dir / fn
            if not p.is_file():
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r'\{key\s*=\s*"(\w+)"(?:,\s*label\s*=\s*"([^"]*)")?', txt):
                k = m.group(1)
                lbl = m.group(2) or k
                out[k] = {"key": k, "label": lbl, "source": fn}
        return out

    @staticmethod
    def _load_passives(server_dir: Path) -> Dict[int, Tuple[str, str]]:
        script = server_dir / "tools" / "dump_unique_passives.lua"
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
        out: Dict[int, Tuple[str, str]] = {}
        for line in res.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) == 3 and parts[0].strip().isdigit():
                out[int(parts[0].strip())] = (parts[1].strip(), parts[2].strip())
        return out

    def _build_used_in(self, repo: Path) -> Dict[int, Dict[str, List[Dict[str, Any]]]]:
        idx: Dict[int, Dict[str, List[Dict[str, Any]]]] = {}

        def add(iid: int, bucket: str, entry: Dict[str, Any]) -> None:
            if iid <= 0:
                return
            slot = idx.setdefault(iid, {"monsters": [], "recipes": [], "npcs": [], "quests": []})
            lst = slot[bucket]
            if len(lst) < 60:
                lst.append(entry)

        # 1. Monster XML loot
        mon_root = repo / "server" / "data" / "monster" / "monsters" / "chaos"
        if mon_root.is_dir():
            for p in sorted(mon_root.rglob("*.xml")):
                txt = p.read_text(encoding="utf-8", errors="ignore")
                rel = str(p.relative_to(mon_root)).replace(os.sep, "/")
                nm_m = re.search(r'<monster\b[^>]*\bname="([^"]+)"', txt)
                mname = nm_m.group(1) if nm_m else p.stem
                loot_m = re.search(r"<loot\b[^>]*>(.*?)</loot>", txt, re.S)
                if not loot_m:
                    continue
                for lm in re.finditer(r'<item\b[^>]*\bid="(\d+)"([^>]*)/>', loot_m.group(1)):
                    iid = int(lm.group(1))
                    ch_m = re.search(r'\bchance="(\d+)"', lm.group(2))
                    add(iid, "monsters", {
                        "id": f"xml:{rel}",
                        "name": mname,
                        "source": "xml",
                        "chance": int(ch_m.group(1)) if ch_m else 0,
                    })

        # 2. Monster addLoot rows (if MonsterStore already loaded)
        if self.monster_store is not None:
            for mname, rows in (getattr(self.monster_store, "added_loot", {}) or {}).items():
                for r in rows:
                    add(int(r["id"]), "monsters", {
                        "id": "",
                        "name": mname.title(),
                        "source": f"addLoot:{r.get('source', '')}",
                        "chance": int(r.get("chance") or 0),
                    })

        # 3. Recipes (base_recipes.csv)
        rec_csv = repo / "server" / "data" / "items" / "base_recipes.csv"
        if rec_csv.is_file():
            with rec_csv.open(encoding="utf-8", errors="ignore", newline="") as fh:
                for row in csv.DictReader(fh):
                    raw_prod = (row.get("id") or "").strip()
                    book = (row.get("book") or "").strip()
                    lv = _to_int(row.get("level"), 0)
                    if raw_prod.isdigit():
                        pid = int(raw_prod)
                        add(pid, "recipes", {"role": "product", "book": book, "level": lv, "detail": row.get("materials") or ""})
                        for qty, mid in re.findall(r"(\d+)x(\d+)", row.get("materials") or ""):
                            add(int(mid), "recipes", {"role": "material", "book": book, "level": lv, "detail": f"{qty}x -> item #{pid}"})

        # 4. NPC shops (XML shop parameters + Lua scripts referencing item ids)
        npc_dir = repo / "server" / "data" / "npc"
        if npc_dir.is_dir():
            for p in sorted(npc_dir.glob("*.xml")):
                txt = p.read_text(encoding="utf-8", errors="ignore")
                nm_m = re.search(r'<npc\b[^>]*\bname="([^"]+)"', txt)
                nname = nm_m.group(1) if nm_m else p.stem
                for sm in re.finditer(r'value="([^"]*,\s*(\d+)\s*,\s*\d+[^"]*)"', txt):
                    for part in sm.group(1).split(";"):
                        cols = [c.strip() for c in part.split(",")]
                        if len(cols) >= 3 and cols[1].isdigit():
                            add(int(cols[1]), "npcs", {"name": nname, "role": "shop", "price": _to_int(cols[2], 0)})
            scripts_dir = npc_dir / "scripts"
            if scripts_dir.is_dir():
                for p in sorted(scripts_dir.glob("*.lua")):
                    txt = p.read_text(encoding="utf-8", errors="ignore")
                    for m in re.finditer(r"\bid\s*=\s*(\d+)(?:[^{}]{0,60}\bprice\s*=\s*(\d+))?", txt):
                        iid = int(m.group(1))
                        if iid in self.items_index.items:
                            add(iid, "npcs", {"name": p.stem, "role": "script", "price": int(m.group(2)) if m.group(2) else 0})

        # 5. Quests (tales_config.lua, mainquest_config.lua, campaign_config.lua)
        chaos_dir = repo / "server" / "data" / "scripts" / "chaos"
        for qfile in ("tales_config.lua", "mainquest_config.lua", "campaign_config.lua"):
            qp = chaos_dir / qfile
            if not qp.is_file():
                continue
            txt = qp.read_text(encoding="utf-8", errors="ignore")
            for iid_s in re.findall(r"\b(?:id|itemId)\s*=\s*(\d{3,5})\b", txt):
                iid = int(iid_s)
                if iid in self.items_index.items:
                    add(iid, "quests", {"file": qfile, "role": "reward/step"})

        return idx

    def _category_of_unique(self, entry: Dict[str, Any]) -> str:
        amap = _attrs_map(entry.get("attributes") or [])
        if amap.get("weaponType"):
            return "weapons"
        if amap.get("containerSize"):
            return "containers"
        if amap.get("armor") or amap.get("slotType") in ("head", "body", "legs", "feet", "necklace", "ring"):
            return "armor"
        return "other"

    def _summary_row(self, source: str, iid: int, data: Dict[str, Any]) -> Dict[str, Any]:
        used = self.used_in.get(iid) or {}
        used_total = sum(len(used.get(k) or []) for k in ("monsters", "recipes", "npcs", "quests"))
        if source == "unique":
            amap = _attrs_map(data.get("attributes") or [])
            cat = self._category_of_unique(data)
            lv = _to_int(amap.get("equipLevel"), 0) or _parse_level_from_desc(amap.get("description", ""))
            return {
                "id": iid,
                "client_id": 0,
                "source": "unique",
                "editable": True,
                "name": data.get("name") or f"item #{iid}",
                "category": cat,
                "weapon_type": amap.get("weaponType", ""),
                "slot_type": amap.get("slotType", ""),
                "set": amap.get("set", ""),
                "level": lv,
                "price": self.items_index.price_of(iid),
                "used_count": used_total,
                "in_chaos_xml": True,
                "has_passive": iid in self.passives,
            }
        if source == "csv":
            kind = data.get("kind") or ""
            cat = "weapons" if kind in WEAPON_KINDS else ("containers" if kind in CONTAINER_KINDS else ("armor" if kind in ARMOR_KINDS else "other"))
            return {
                "id": iid,
                "client_id": data.get("client_id") or 0,
                "source": "csv",
                "editable": False,
                "name": data.get("name") or f"item #{iid}",
                "category": cat,
                "weapon_type": kind if cat == "weapons" else "",
                "slot_type": kind if cat == "armor" else "",
                "set": data.get("set") or "",
                "level": data.get("level") or 0,
                "price": data.get("price") or 0,
                "used_count": used_total,
                "in_chaos_xml": iid in self.uniques,
                "has_passive": False,
                "file": data.get("file") or "",
            }
        # base
        cat = "containers" if data.get("container") else "other"
        return {
            "id": iid,
            "client_id": 0,
            "source": "base",
            "editable": False,
            "name": data.get("name") or f"item #{iid}",
            "category": cat,
            "weapon_type": "",
            "slot_type": "",
            "set": "",
            "level": 0,
            "price": data.get("price") or 0,
            "used_count": used_total,
            "in_chaos_xml": False,
            "has_passive": False,
        }

    def list_items(
        self,
        query: str = "",
        filter_key: str = "all",
        sort_key: str = "id",
        page: int = 1,
        page_size: int = 60,
    ) -> Dict[str, Any]:
        with self._lock:
            all_rows: List[Dict[str, Any]] = []
            for iid, d in self.uniques.items():
                all_rows.append(self._summary_row("unique", iid, d))
            for iid, d in self.csv_items.items():
                all_rows.append(self._summary_row("csv", iid, d))
            for iid, d in self.base_items.items():
                all_rows.append(self._summary_row("base", iid, d))

        counts = {
            "all": len(all_rows),
            "unique": sum(1 for r in all_rows if r["source"] == "unique"),
            "csv": sum(1 for r in all_rows if r["source"] == "csv"),
            "weapons": sum(1 for r in all_rows if r["category"] == "weapons"),
            "armor": sum(1 for r in all_rows if r["category"] == "armor"),
            "containers": sum(1 for r in all_rows if r["category"] == "containers"),
            "forge_used": sum(1 for r in all_rows if r["used_count"] > 0),
            "missing_xml": sum(1 for r in all_rows if r["source"] == "csv" and not r["in_chaos_xml"]),
        }

        q = (query or "").strip().lower()
        fk = (filter_key or "all").strip().lower()
        filtered: List[Dict[str, Any]] = []
        for r in all_rows:
            if fk == "unique" and r["source"] != "unique":
                continue
            if fk == "csv" and r["source"] != "csv":
                continue
            if fk == "weapons" and r["category"] != "weapons":
                continue
            if fk == "armor" and r["category"] != "armor":
                continue
            if fk == "containers" and r["category"] != "containers":
                continue
            if fk == "forge_used" and r["used_count"] <= 0:
                continue
            if fk == "missing_xml" and not (r["source"] == "csv" and not r["in_chaos_xml"]):
                continue
            if q:
                hay = f"{r['id']} {r['client_id']} {r['name']} {r['set']} {r['weapon_type']} {r['slot_type']} {r['source']}".lower()
                if q not in hay:
                    continue
            filtered.append(r)

        if sort_key == "name":
            filtered.sort(key=lambda r: (r["name"].lower(), r["id"]))
        elif sort_key == "price-desc":
            filtered.sort(key=lambda r: (-r["price"], r["id"]))
        elif sort_key == "level-desc":
            filtered.sort(key=lambda r: (-r["level"], r["id"]))
        else:
            filtered.sort(key=lambda r: (0 if r["source"] == "unique" else (1 if r["source"] == "csv" else 2), r["id"]))

        page_size = max(12, min(200, int(page_size or 60)))
        total = len(filtered)
        total_pages = max(1, (total + page_size - 1) // page_size)
        page = max(1, min(total_pages, int(page or 1)))
        start = (page - 1) * page_size
        return {
            "items": filtered[start : start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "counts": counts,
        }

    def meta(self) -> Dict[str, Any]:
        return {
            "attr_keys": KNOWN_ATTR_KEYS,
            "weapon_types": WEAPON_TYPES,
            "slot_types": SLOT_TYPES,
            "shoot_types": SHOOT_TYPES,
            "ammo_types": AMMO_TYPES,
            "cinders_bonus_keys": sorted(CINDERS_BONUS_KEYS),
            "class_lines": CLASS_LINES,
            "mod_keys": sorted(self.mod_keys.values(), key=lambda x: x["key"]),
            "next_ids": self.next_free_ids(),
        }

    def next_free_ids(self) -> Dict[str, int]:
        with self._lock:
            return {
                "max_server_id": self.max_server_id,
                "next_server_id": self.max_server_id + 1,
                "max_client_id": self.max_client_id,
                "next_client_id": self.max_client_id + 1,
            }

    def build_tooltip(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        iid = int(entry.get("id") or 0)
        name = str(entry.get("name") or f"item #{iid}")
        article = str(entry.get("article") or "").strip()
        amap = _attrs_map(entry.get("attributes") or [])

        stats: List[str] = []
        if amap.get("attack"):
            stats.append(f"Atk:{amap['attack']}")
        if amap.get("defense"):
            ext = amap.get("extraDef") or amap.get("extradef") or ""
            if ext and _to_int(ext, 0) != 0:
                sign = "+" if _to_int(ext, 0) > 0 else ""
                stats.append(f"Def:{amap['defense']} {sign}{ext}")
            else:
                stats.append(f"Def:{amap['defense']}")
        if amap.get("armor"):
            stats.append(f"Arm:{amap['armor']}")
        if amap.get("range"):
            stats.append(f"Range:{amap['range']}")
        if amap.get("hitChance"):
            stats.append(f"Hit%:+{amap['hitChance']}")
        if amap.get("containerSize"):
            stats.append(f"Vol:{amap['containerSize']}")
        for sk_k, sk_lbl in (
            ("skillSword", "sword fighting"),
            ("skillAxe", "axe fighting"),
            ("skillClub", "club fighting"),
            ("skillDist", "distance fighting"),
            ("skillFist", "fist fighting"),
            ("skillShield", "shielding"),
            ("magicPoints", "magic level"),
            ("magiclevelpoints", "magic level"),
        ):
            if amap.get(sk_k):
                stats.append(f"{sk_lbl} +{amap[sk_k]}")

        title = f"You see {article + ' ' if article else ''}{name}"
        if stats:
            title += f" ({', '.join(stats)})"
        title += "."

        lines: List[str] = []
        mod_labels = {k: v["label"] for k, v in self.mod_keys.items()}
        for k, v in amap.items():
            if k in CINDERS_BONUS_KEYS and v:
                conv = format_bonus_conversion(k, v, mod_labels)
                if conv:
                    lines.append(conv)

        desc_en = amap.get("description") or ""
        desc_pt = self.flavor_pt.get(iid, "")
        if desc_pt and "%s" in desc_pt and desc_en:
            nums = [m.group(0).rstrip(".") for m in re.finditer(r"\d+\.?\d*", desc_en.replace("%", "%%"))]
            needed = desc_pt.count("%s")
            if len(nums) >= needed:
                try:
                    desc_pt = desc_pt % tuple(n.replace(".", ",") for n in nums[:needed])
                except TypeError:
                    pass
        passive_en, passive_pt = self.passives.get(iid, ("", ""))
        weight_raw = _to_int(amap.get("weight"), 0)
        weight_line = f"It weighs {weight_raw / 100.0:.2f} oz." if weight_raw > 0 else ""

        req_parts: List[str] = []
        eq_lv = _to_int(amap.get("equipLevel"), 0)
        if eq_lv > 0:
            req_parts.append(f"level {eq_lv}")
        eq_lines = [x.strip() for x in (amap.get("equipLines") or "").split(",") if x.strip()]
        if eq_lines:
            req_parts.append("lines: " + ", ".join(eq_lines))
        elif iid in self.not_asked:
            req_parts.append(f"meant for level {self.not_asked[iid]['unique_level']} (base equip rule)")

        return {
            "title": title,
            "stats": stats,
            "bonus_lines": lines,
            "passive_en": passive_en,
            "passive_pt": passive_pt,
            "description_en": desc_en,
            "description_pt": desc_pt,
            "weight_line": weight_line,
            "requirements": " · ".join(req_parts),
        }

    def detail(self, item_id: int, source: str = "unique") -> Dict[str, Any]:
        iid = int(item_id)
        src = source if source in VALID_SOURCES else "unique"
        with self._lock:
            if src == "unique" and iid in self.uniques:
                raw_entry = self.uniques[iid]
                entry = {
                    "id": iid,
                    "article": raw_entry.get("article", ""),
                    "name": raw_entry.get("name", ""),
                    "attributes": [dict(a) for a in raw_entry.get("attributes") or []],
                    "raw_block": raw_entry.get("raw_block", ""),
                }
                editable = True
                file_label = "server/data/items/chaos_items.xml"
                extra_pairs: List[Dict[str, str]] = []
                client_id = 0
            elif src == "csv" and iid in self.csv_items:
                c = self.csv_items[iid]
                entry = {
                    "id": iid,
                    "article": "",
                    "name": c["name"],
                    "attributes": [{"key": p["key"], "value": p["value"]} for p in c["extra_pairs"]],
                    "raw_block": "",
                }
                editable = False
                file_label = c["file"]
                extra_pairs = list(c["extra_pairs"])
                client_id = c.get("client_id") or 0
            elif iid in self.base_items:
                b = self.base_items[iid]
                entry = {
                    "id": iid,
                    "article": b.get("article", ""),
                    "name": b["name"],
                    "attributes": [],
                    "raw_block": "",
                }
                editable = False
                file_label = "server/data/items/base_item_names.csv"
                extra_pairs = []
                client_id = 0
                src = "base"
            elif iid in self.uniques:
                return self.detail(iid, "unique")
            elif iid in self.csv_items:
                return self.detail(iid, "csv")
            else:
                raise KeyError(f"Item not found: {iid}")

        mod_labels = {k: v["label"] for k, v in self.mod_keys.items()}
        bonus_conversions = [
            {"key": a["key"], "value": a["value"], "text": format_bonus_conversion(a["key"], a["value"], mod_labels)}
            for a in entry.get("attributes") or []
            if a.get("key") in CINDERS_BONUS_KEYS
        ]
        used = self.used_in.get(iid) or {"monsters": [], "recipes": [], "npcs": [], "quests": []}
        return {
            "id": iid,
            "client_id": client_id,
            "source": src,
            "editable": editable,
            "file": file_label,
            "price": self.items_index.price_of(iid),
            "price_rule": self.price_rules.get(iid),
            "not_asked": self.not_asked.get(iid),
            "entry": entry,
            "extra_pairs": extra_pairs,
            "bonus_conversions": bonus_conversions,
            "tooltip": self.build_tooltip(entry),
            "used_in": used,
            "validation": self.validate_entry(entry, is_new=False) if editable else {"ok": True, "errors": [], "warnings": []},
        }

    def validate_entry(self, entry: Dict[str, Any], is_new: bool = False) -> Dict[str, Any]:
        errors: List[Dict[str, str]] = []
        warnings: List[Dict[str, str]] = []

        def err(field: str, code: str, msg: str) -> None:
            errors.append({"field": field, "code": code, "message": msg})

        def warn(field: str, code: str, msg: str) -> None:
            warnings.append({"field": field, "code": code, "message": msg})

        iid = _to_int(entry.get("id"), 0)
        if iid <= 0:
            err("id", "item.id", "Informe um id numérico positivo.")
        elif is_new and iid in self.uniques:
            err("id", "item.duplicate", f"Item id {iid} já existe em chaos_items.xml.")

        name = str(entry.get("name") or "").strip()
        if not name:
            err("name", "item.name", "Nome do item é obrigatório.")

        known_attrs = set(KNOWN_ATTR_KEYS)
        seen_keys: Set[str] = set()
        amap: Dict[str, str] = {}
        for idx, a in enumerate(entry.get("attributes") or []):
            ak = str(a.get("key") or "").strip()
            av = str(a.get("value") if a.get("value") is not None else "")
            if not ak:
                err(f"attributes.{idx}", "attr.empty", f"Atributo [{idx}] sem chave.")
                continue
            if ak in seen_keys:
                warn(f"attributes.{ak}", "attr.duplicate", f"Atributo {ak!r} repetido.")
            seen_keys.add(ak)
            amap[ak] = av
            if ak not in known_attrs:
                warn(f"attributes.{ak}", "attr.unknown", f"Atributo {ak!r} fora da lista padrão de chaos_items.xml.")

        if amap.get("weaponType") and amap["weaponType"] not in WEAPON_TYPES:
            err("attributes.weaponType", "weaponType", f"weaponType inválido: {amap['weaponType']!r}.")
        if amap.get("slotType") and amap["slotType"] not in SLOT_TYPES:
            err("attributes.slotType", "slotType", f"slotType inválido: {amap['slotType']!r}.")
        if amap.get("shootType") and amap["shootType"] not in SHOOT_TYPES:
            err("attributes.shootType", "shootType", f"shootType inválido: {amap['shootType']!r}.")

        eq_lines_raw = amap.get("equipLines", "").strip()
        if eq_lines_raw:
            for ln in [x.strip() for x in eq_lines_raw.split(",") if x.strip()]:
                if ln not in CLASS_LINES:
                    err("attributes.equipLines", "equipLines", f"Linha de classe desconhecida: {ln!r}.")

        if iid in self.not_asked and ("equipLevel" in amap or eq_lines_raw):
            err(
                "attributes.equipLevel",
                "equip.not_asked",
                f"Item {iid} consta em unique_level_not_asked.csv e não pode ter equipLevel/equipLines próprios.",
            )

        mods_raw = amap.get("mods", "").strip()
        if mods_raw:
            seen_mods: Set[str] = set()
            for part in [x.strip() for x in mods_raw.split(",") if x.strip()]:
                m = re.fullmatch(r"(\w+):(\d+)", part)
                if not m:
                    err("attributes.mods", "mods.format", f"Modificador inválido {part!r} (use chave:numero).")
                else:
                    mk = m.group(1)
                    if self.mod_keys and mk not in self.mod_keys:
                        err("attributes.mods", "mods.unknown", f"Chave de modificador desconhecida: {mk!r}.")
                    if mk in seen_mods:
                        err("attributes.mods", "mods.duplicate", f"Modificador duplicado: {mk!r}.")
                    seen_mods.add(mk)

        if "weight" in amap and amap["weight"] != "" and _to_int(amap["weight"], -1) < 0:
            err("attributes.weight", "weight", "Peso deve ser >= 0.")

        return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}

    def preview_diff(self, item_id: int, entry: Optional[Dict[str, Any]] = None, raw_xml: Optional[str] = None) -> Dict[str, Any]:
        iid = int(item_id)
        path = self._chaos_xml_path()
        info = ix.read_chaos_items_file(path)
        if raw_xml is not None:
            parsed_entry = ix.validate_raw_item_xml(raw_xml, iid)
            new_text = ix.apply_item_raw_xml(info["raw_text"], iid, raw_xml)
        else:
            if entry is None:
                raise ValueError("Informe entry ou raw_xml.")
            parsed_entry = dict(entry)
            parsed_entry["id"] = iid
            new_text = ix.apply_item_edit(info["raw_text"], iid, parsed_entry)
        validation = self.validate_entry(parsed_entry, is_new=False)
        diff = _diff_text(info["raw_text"], new_text, "server/data/items/chaos_items.xml")
        return {
            "changed": new_text != info["raw_text"],
            "diff": diff,
            "new_text": new_text,
            "validation": validation,
            "tooltip": self.build_tooltip(parsed_entry),
        }

    def save_item(self, item_id: int, entry: Optional[Dict[str, Any]] = None, raw_xml: Optional[str] = None) -> Dict[str, Any]:
        preview = self.preview_diff(item_id, entry=entry, raw_xml=raw_xml)
        if not preview["validation"]["ok"]:
            return {"ok": False, "error": "Corrija os erros de validação antes de gravar.", **preview}
        if not preview["changed"]:
            return {"ok": True, "changed": False, "message": "Nenhuma alteração para gravar.", **preview}

        items_root = (self.cfg.resolved_repo_dir() / "server" / "data" / "items").resolve()
        target = ensure_under(self._chaos_xml_path(), items_root)
        old_bytes = target.read_bytes()
        new_bytes = preview["new_text"].encode("utf-8")

        bdir = self.cfg.backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backup_path = bdir / f"{stamp}_chaos_items_{int(item_id)}.bak"
        backup_path.write_bytes(old_bytes)

        tmp = target.with_suffix(".xml.forge.tmp")
        tmp.write_bytes(new_bytes)
        os.replace(tmp, target)

        undo_entry = {
            "kind": "item_save",
            "item_id": int(item_id),
            "name": f"item #{int(item_id)}",
            "files": [{"path": str(target), "old_bytes": old_bytes, "existed": True}],
            "backup": str(backup_path),
            "timestamp": stamp,
        }
        self.undo_stack.append(undo_entry)
        self.items_index.load()
        self.reload()
        return {"ok": True, "changed": True, "backup": str(backup_path), "undo_entry": undo_entry, **preview}

    def create_item(self, entry: Dict[str, Any], comment: str = "", dry_run: bool = False) -> Dict[str, Any]:
        iid = _to_int(entry.get("id"), 0)
        new_entry = {
            "id": iid,
            "article": str(entry.get("article") or "").strip(),
            "name": str(entry.get("name") or "").strip(),
            "attributes": [
                {"key": str(a.get("key") or "").strip(), "value": str(a.get("value") if a.get("value") is not None else "")}
                for a in (entry.get("attributes") or [])
                if str(a.get("key") or "").strip()
            ],
        }
        validation = self.validate_entry(new_entry, is_new=True)
        path = self._chaos_xml_path()
        info = ix.read_chaos_items_file(path)
        new_text = ix.append_item_xml(info["raw_text"], new_entry, comment=comment) if validation["ok"] else info["raw_text"]
        diff = _diff_text(info["raw_text"], new_text, "server/data/items/chaos_items.xml")
        if dry_run or not validation["ok"]:
            return {"ok": validation["ok"], "dry_run": dry_run, "id": iid, "diff": diff, "validation": validation}

        items_root = (self.cfg.resolved_repo_dir() / "server" / "data" / "items").resolve()
        target = ensure_under(path, items_root)
        old_bytes = target.read_bytes()
        bdir = self.cfg.backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backup_path = bdir / f"{stamp}_chaos_items_create_{iid}.bak"
        backup_path.write_bytes(old_bytes)

        tmp = target.with_suffix(".xml.forge.tmp")
        tmp.write_bytes(new_text.encode("utf-8"))
        os.replace(tmp, target)

        undo_entry = {
            "kind": "item_create",
            "item_id": iid,
            "name": new_entry["name"],
            "files": [{"path": str(target), "old_bytes": old_bytes, "existed": True}],
            "backup": str(backup_path),
            "timestamp": stamp,
        }
        self.undo_stack.append(undo_entry)
        self.items_index.load()
        self.reload()
        return {"ok": True, "dry_run": False, "id": iid, "diff": diff, "validation": validation, "backup": str(backup_path), "undo_entry": undo_entry}

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        items_root = (self.cfg.resolved_repo_dir() / "server" / "data" / "items").resolve()
        restored = []
        for f in reversed(entry["files"]):
            p = ensure_under(Path(f["path"]), items_root)
            if f["existed"]:
                p.write_bytes(f["old_bytes"])
                restored.append(str(p))
        self.items_index.load()
        self.reload()
        return {"ok": True, "kind": entry["kind"], "name": entry["name"], "restored": restored}
