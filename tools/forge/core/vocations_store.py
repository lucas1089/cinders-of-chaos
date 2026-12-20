"""Vocations, Cinders systems overview, and combat/hunt calculator store (Phase 3)."""
from __future__ import annotations

import csv
import math
import re
import statistics
import sys
import threading
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import ForgeConfig

DEFAULT_LEVELS = [50, 100, 200, 500, 1000, 2000, 3000, 5000]
CURVE_LEVELS = [50, 100, 200, 500, 1000, 1500, 2000, 3000, 5000]
DPS_MODEL_LOCK = threading.RLock()

VOCATION_FILES = (
    "chaos_vocations.xml",
    "chaos_vocations_monk.xml",
    "chaos_vocations_necro.xml",
    "chaos_vocations_templar.xml",
)

LINE_META = (
    ("Warrior", "Linha Guerreiro", "#e07a5f", (4, 8, 14)),
    ("Ranger", "Linha Patrulheiro", "#81b29a", (3, 7, 15)),
    ("Mystic", "Linha Místico", "#6c9be0", (1, 5, 10)),
    ("Thief", "Linha Ladino", "#b78be0", (11, 12, 13)),
    ("Monk", "Linha Monge", "#e0a43a", (17, 18, 19)),
    ("Necromancer", "Linha Necromante", "#5fbf77", (20, 21, 22)),
    ("Templar", "Linha Templário", "#d6a24a", (23, 24, 25)),
)

ID_TO_LINE = {}
for _lk, _ll, _lc, _ids in LINE_META:
    for _vid in _ids:
        ID_TO_LINE[_vid] = (_lk, _ll, _lc)

START_STAT_RE = re.compile(
    r"\[(\d+)\]\s*=\s*\{\s*health\s*=\s*(\d+),\s*mana\s*=\s*(\d+),\s*cap\s*=\s*(\d+),"
    r"\s*soul\s*=\s*(\d+),\s*gainhp\s*=\s*(\d+),\s*gainmana\s*=\s*(\d+),\s*gaincap\s*=\s*(\d+)\s*\}"
)

CLASS_KEY = {
    "Warrior": "warrior", "Juggernaut": "juggernaut", "Berserker": "berserker",
    "Ranger": "ranger", "Deadeye": "deadeye", "Beastmaster": "beastmaster",
    "Mystic": "mystic", "Elementalist": "elementalist", "Illusionist": "illusionist",
    "Thief": "thief", "Ninja": "ninja", "Samurai": "samurai",
    "Monk": "monk", "Shadowfist": "shadowfist", "Iron Sage": "ironsage",
    "Necromancer": "necromancer", "Lich": "lich", "Bone Lord": "bonelord",
    "Templar": "templar", "Inquisitor": "inquisitor", "Sentinel": "sentinel",
}

SKILL_LABELS = {
    0: "fist", 1: "club", 2: "sword", 3: "axe", 4: "distance", 5: "shielding", 6: "fishing",
}

SYSTEMS_SPEC = (
    {
        "key": "rift_atlas",
        "name": "Rift Atlas",
        "summary": "Fendas com níveis, afixos e progressão de fim de jogo.",
        "config": "server/data/scripts/chaos/rift_config.lua",
        "model": "server/tools/greater_rift_model.py",
        "check_key": "greater_rift_model",
    },
    {
        "key": "descent",
        "name": "Descent",
        "summary": "Masmorra em camadas com escalonamento de recompensas.",
        "config": "server/data/scripts/chaos/descent_config.lua",
        "model": "server/tools/descent_model.py",
        "check_key": "descent_model",
    },
    {
        "key": "tower",
        "name": "Tower",
        "summary": "Torre infinita com metas de DPS e sobrevivência por andar.",
        "config": "server/data/scripts/chaos/infinitytower_balance_config.lua",
        "model": "server/tools/tower_model.py",
        "check_key": "tower_model",
    },
    {
        "key": "pinnacle",
        "name": "Pinnacle",
        "summary": "Chefes de ápice com checagem de tempo de luta e dano.",
        "config": "server/data/scripts/chaos/pinnacle_config.lua",
        "model": "server/tools/pinnacle_model.py",
        "check_key": "pinnacle_model",
    },
    {
        "key": "realm_war",
        "name": "Realm War",
        "summary": "Guerra de reinos e equilíbrio PvP/objetivos.",
        "config": "server/data/scripts/chaos/realmwar_config.lua",
        "model": "server/tools/realm_war_model.py",
        "check_key": "realm_war_model",
    },
    {
        "key": "rarity_forge",
        "name": "Rarity Forge",
        "summary": "Forja de raridades, custos e probabilidade de evolução.",
        "config": "server/data/scripts/chaos/rarityforge_config.lua",
        "model": "server/tools/rarityforge_model.py",
        "check_key": "rarityforge_model",
    },
    {
        "key": "star_inlay",
        "name": "Star Inlay",
        "summary": "Engastes estelares e bônus sobre equipamentos.",
        "config": "server/data/scripts/chaos/star_inlay_core.lua",
        "model": "server/tools/patch_star_inlay.py",
        "check_key": "",
    },
    {
        "key": "soul_album",
        "name": "Soul Album",
        "summary": "Álbum de almas com progressão e bônus passivos.",
        "config": "server/data/scripts/chaos/soulalbum_config.lua",
        "model": "server/tools/soulalbum_model.py",
        "check_key": "soulalbum_model",
    },
    {
        "key": "trophies",
        "name": "Troféus",
        "summary": "Coleção de troféus de chefes e marcos de conta.",
        "config": "server/data/scripts/chaos/trophies_config.lua",
        "model": "server/tools/trophies_model.py",
        "check_key": "trophies_model",
    },
    {
        "key": "passive_tree",
        "name": "Árvore de Passivas e Joias",
        "summary": "Nós, keystones, rotas e joias da árvore de passivas.",
        "config": "server/data/scripts/chaos/passivetree_data.lua",
        "model": "server/tools/tree_jewels_model.py",
        "check_key": "tree_jewels_model",
    },
)


def _interp_curve(points: List[Tuple[int, float]], level: int) -> float:
    if not points:
        return 1.0
    pts = sorted(points, key=lambda x: x[0])
    if level <= pts[0][0]:
        return float(pts[0][1])
    if level >= pts[-1][0]:
        return float(pts[-1][1])
    for (l0, v0), (l1, v1) in zip(pts, pts[1:]):
        if l0 <= level <= l1:
            t = (level - l0) / float(l1 - l0) if l1 != l0 else 0.0
            return float(v0 + (v1 - v0) * t)
    return float(pts[-1][1])


def _to_int(val: Any, default: int = 0) -> int:
    try:
        s = str(val).strip()
        if not s:
            return default
        return int(float(s))
    except (TypeError, ValueError):
        return default


def sanitize_levels(raw: Any) -> List[int]:
    if not raw:
        return list(DEFAULT_LEVELS)
    vals: List[int] = []
    if isinstance(raw, str):
        parts = [p.strip() for p in raw.split(",") if p.strip()]
    elif isinstance(raw, list):
        parts = [str(p).strip() for p in raw if str(p).strip()]
    else:
        return list(DEFAULT_LEVELS)
    for p in parts:
        try:
            lv = int(p)
        except ValueError:
            continue
        if 1 <= lv <= 10000 and lv not in vals:
            vals.append(lv)
    vals.sort()
    if not vals:
        return list(DEFAULT_LEVELS)
    return vals[:16]


class VocationsStore:
    def __init__(self, cfg: ForgeConfig, monsters_store: Any = None):
        self.cfg = cfg
        self.monsters_store = monsters_store
        self._lock = threading.RLock()
        self.vocations: List[Dict[str, Any]] = []
        self.by_name: Dict[str, Dict[str, Any]] = {}
        self.start_stats: Dict[int, Dict[str, int]] = {}
        self.base_dmg_curves: Dict[str, List[Tuple[int, float]]] = {}
        self.rotations_by_class: Dict[str, List[Dict[str, Any]]] = {}
        self._dps_mod: Any = None
        self._dps_cache: Dict[Tuple[str, int], Tuple[float, float]] = {}
        self.reload()

    def _repo(self) -> Path:
        return self.cfg.resolved_repo_dir()

    def _dps_module(self) -> Any:
        if self._dps_mod is not None:
            return self._dps_mod
        tools_dir = str(self._repo() / "server" / "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        try:
            import class_dps_model as mod  # type: ignore
            self._dps_mod = mod
        except Exception:
            self._dps_mod = False
        return self._dps_mod

    def reload(self) -> None:
        with self._lock:
            self.vocations = []
            self.by_name = {}
            self.start_stats = {}
            self.base_dmg_curves = {}
            self.rotations_by_class = {}
            self._dps_cache = {}
            self._load_start_stats()
            self._load_vocations()
            self._load_rotations()
            mod = self._dps_module()
            if mod:
                try:
                    self.base_dmg_curves = mod.class_damage()
                except Exception:
                    self.base_dmg_curves = {}

    def _load_start_stats(self) -> None:
        p = self._repo() / "server" / "data" / "scripts" / "chaos" / "start_stats.lua"
        if not p.is_file():
            return
        txt = p.read_text(encoding="utf-8", errors="replace")
        for m in START_STAT_RE.finditer(txt):
            vid = int(m.group(1))
            self.start_stats[vid] = {
                "health": int(m.group(2)),
                "mana": int(m.group(3)),
                "cap": int(m.group(4)),
                "soul": int(m.group(5)),
                "gainhp": int(m.group(6)),
                "gainmana": int(m.group(7)),
                "gaincap": int(m.group(8)),
            }

    def _load_vocations(self) -> None:
        xml_dir = self._repo() / "server" / "data" / "XML"
        rows: List[Dict[str, Any]] = []
        for fname in VOCATION_FILES:
            p = xml_dir / fname
            if not p.is_file():
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            try:
                root = ET.fromstring(f"<vocations>{txt}</vocations>")
            except ET.ParseError:
                continue
            for el in root.findall("vocation"):
                vid = int(el.get("id") or "0")
                name = (el.get("name") or "").strip()
                if not name or vid <= 0:
                    continue
                formula_el = el.find("formula")
                formula = {
                    "meleeDamage": float(formula_el.get("meleeDamage") or 1.0) if formula_el is not None else 1.0,
                    "distDamage": float(formula_el.get("distDamage") or 1.0) if formula_el is not None else 1.0,
                    "defense": float(formula_el.get("defense") or 1.0) if formula_el is not None else 1.0,
                    "armor": float(formula_el.get("armor") or 1.0) if formula_el is not None else 1.0,
                }
                skills: Dict[str, float] = {}
                for sk in el.findall("skill"):
                    sid = int(sk.get("id") or "-1")
                    if sid in SKILL_LABELS:
                        skills[SKILL_LABELS[sid]] = float(sk.get("multiplier") or 1.0)
                st = self.start_stats.get(vid, {})
                line_key, line_label, line_color = ID_TO_LINE.get(vid, ("Other", "Outras", "#9a8f82"))
                row = {
                    "id": vid,
                    "client_id": int(el.get("clientid") or "0"),
                    "name": name,
                    "from_voc": int(el.get("fromvoc") or str(vid)),
                    "is_base": int(el.get("fromvoc") or str(vid)) == vid,
                    "line": line_key,
                    "line_label": line_label,
                    "line_color": line_color,
                    "source_file": f"server/data/XML/{fname}",
                    "gain_hp": int(el.get("gainhp") or st.get("gainhp", 5)),
                    "gain_mana": int(el.get("gainmana") or st.get("gainmana", 5)),
                    "gain_cap": int(el.get("gaincap") or st.get("gaincap", 10)),
                    "start_hp": int(st.get("health", 150)),
                    "start_mana": int(st.get("mana", 35)),
                    "start_cap": int(st.get("cap", 400)),
                    "regen_hp_amount": int(el.get("gainhpamount") or 0),
                    "regen_hp_ticks": int(el.get("gainhpticks") or 1),
                    "regen_mana_amount": int(el.get("gainmanaamount") or 0),
                    "regen_mana_ticks": int(el.get("gainmanaticks") or 1),
                    "mana_multiplier": float(el.get("manamultiplier") or 1.0),
                    "attack_speed": int(el.get("attackspeed") or 1300),
                    "base_speed": int(el.get("basespeed") or 220),
                    "formula": formula,
                    "skills": skills,
                }
                rows.append(row)
                self.by_name[name] = row

        order_ids = [vid for _, _, _, ids in LINE_META for vid in ids]
        rows.sort(key=lambda r: order_ids.index(r["id"]) if r["id"] in order_ids else 999)
        self.vocations = rows

    def _load_rotations(self) -> None:
        p = self._repo() / "server" / "data" / "spells" / "rotation_named.csv"
        if not p.is_file():
            return
        with p.open(encoding="utf-8", errors="replace", newline="") as f:
            for row in csv.DictReader(f):
                cls = (row.get("class") or "").strip()
                if not cls:
                    continue
                self.rotations_by_class.setdefault(cls, []).append({
                    "level": int(row.get("level") or "0"),
                    "rotation": (row.get("rotation") or "").strip(),
                    "kind": (row.get("kind") or "").strip(),
                    "element": (row.get("element") or "").strip(),
                    "spells": [s.strip() for s in (row.get("spells") or "").split(";") if s.strip()],
                    "dps_1t": float(row.get("dps_1t") or 0.0),
                    "dps_5t": float(row.get("dps_5t") or 0.0),
                })

    def _dps_pair(self, class_name: str, level: int) -> Tuple[float, float]:
        key = (class_name, int(level))
        with DPS_MODEL_LOCK:
            if key in self._dps_cache:
                return self._dps_cache[key]
            mod = self._dps_module()
            if not mod:
                return (0.0, 0.0)
            try:
                d1, d5 = mod.dps(class_name, int(level))
                pair = (round(float(d1), 1), round(float(d5), 1))
            except Exception:
                pair = (0.0, 0.0)
            self._dps_cache[key] = pair
            return pair

    def _stats_at_level(self, voc: Dict[str, Any], level: int) -> Dict[str, float]:
        lv = max(1, int(level))
        hp = voc["start_hp"] + voc["gain_hp"] * (lv - 1)
        mana = voc["start_mana"] + voc["gain_mana"] * (lv - 1)
        cap = voc["start_cap"] + voc["gain_cap"] * (lv - 1)
        d1, d5 = self._dps_pair(voc["name"], lv)
        pts = self.base_dmg_curves.get(CLASS_KEY.get(voc["name"], ""), [])
        base_dmg_pct = round(_interp_curve(pts, lv) * 100.0, 1) if pts else 100.0
        return {
            "hp": hp,
            "mana": mana,
            "cap": cap,
            "dps_1t": d1,
            "dps_5t": d5,
            "base_dmg_pct": base_dmg_pct,
        }

    def overview(self, levels: Any = None) -> Dict[str, Any]:
        lvls = sanitize_levels(levels)
        with self._lock:
            vocs = list(self.vocations)
        cards: List[Dict[str, Any]] = []
        matrix: Dict[str, Dict[str, Dict[str, float]]] = {}
        medians: Dict[str, Dict[str, float]] = {}

        for voc in vocs:
            name = voc["name"]
            per_lvl: Dict[str, Dict[str, float]] = {}
            for lv in lvls:
                per_lvl[str(lv)] = self._stats_at_level(voc, lv)
            matrix[name] = per_lvl
            card = dict(voc)
            card["base_dmg_500"] = per_lvl.get("500", self._stats_at_level(voc, 500))["base_dmg_pct"]
            card["base_dmg_1000"] = per_lvl.get("1000", self._stats_at_level(voc, 1000))["base_dmg_pct"]
            cards.append(card)

        for lv in lvls:
            lk = str(lv)
            vals = [matrix[v["name"]][lk] for v in vocs]
            if vals:
                medians[lk] = {
                    k: round(float(statistics.median(x[k] for x in vals)), 1)
                    for k in ("hp", "mana", "cap", "dps_1t", "dps_5t", "base_dmg_pct")
                }

        lines = [
            {"key": k, "label": lbl, "color": col, "ids": list(ids)}
            for k, lbl, col, ids in LINE_META
        ]
        return {
            "levels": lvls,
            "lines": lines,
            "vocations": cards,
            "matrix": matrix,
            "medians": medians,
        }

    def systems_overview(self) -> Dict[str, Any]:
        repo = self._repo()
        out: List[Dict[str, Any]] = []
        for spec in SYSTEMS_SPEC:
            cfg_path = repo / spec["config"]
            mod_path = repo / spec["model"]
            cfg_lines = 0
            extra_stat = ""
            if cfg_path.is_file():
                text = cfg_path.read_text(encoding="utf-8", errors="replace")
                cfg_lines = len(text.splitlines())
                if spec["key"] == "passive_tree":
                    nodes = len(re.findall(r"\[\d+\]\s*=\s*\{", text))
                    extra_stat = f"{nodes} nós"
                elif spec["key"] == "trophies":
                    entries = len(re.findall(r"\bid\s*=", text))
                    extra_stat = f"{entries} registros"
                elif spec["key"] == "rarity_forge":
                    tiers = len(re.findall(r"\btier\s*=", text))
                    extra_stat = f"{tiers} referências"
                elif spec["key"] == "star_inlay":
                    fns = len(re.findall(r"function\s+", text))
                    extra_stat = f"{fns} funções"
                else:
                    tables = len(re.findall(r"^\s*[A-Za-z0-9_]+\s*=\s*\{", text, re.M))
                    extra_stat = f"{tables} seções"
            out.append({
                "key": spec["key"],
                "name": spec["name"],
                "summary": spec["summary"],
                "config_file": spec["config"],
                "config_exists": cfg_path.is_file(),
                "config_lines": cfg_lines,
                "model_file": spec["model"],
                "model_exists": mod_path.is_file(),
                "check_key": spec["check_key"],
                "stat": extra_stat,
            })
        return {"systems": out}

    def _pick_monster(self, monster_id: str, level: int) -> Optional[Dict[str, Any]]:
        if self.monsters_store is None:
            return None
        summaries = self.monsters_store.list_summary()
        if not summaries:
            return None
        chosen = None
        if monster_id:
            for s in summaries:
                if s["id"] == monster_id or s["name"].lower() == monster_id.lower():
                    chosen = s
                    break
        if chosen is None:
            with_hp = [
                s for s in summaries
                if _to_int(s.get("health"), 0) > 0
                and _to_int(s.get("level"), 0) > 0
                and _to_int(s.get("max_hit"), 0) > 0
                and not s.get("is_boss")
                and "egg" not in (s.get("name") or "").lower()
            ]
            fallback = [s for s in summaries if _to_int(s.get("health"), 0) > 0 and _to_int(s.get("level"), 0) > 0]
            pool = with_hp if with_hp else (fallback if fallback else summaries)
            chosen = min(pool, key=lambda s: abs(_to_int(s.get("level"), 0) - level))
        try:
            return self.monsters_store.detail(chosen["id"])
        except Exception:
            return None

    def calculate_combat(
        self,
        class_name: str,
        level: int,
        magic_level: Optional[int] = None,
        monster_id: str = "",
        pack_size: int = 5,
    ) -> Dict[str, Any]:
        with self._lock:
            voc = self.by_name.get(class_name) or (self.vocations[0] if self.vocations else None)
        if voc is None:
            raise ValueError("Nenhuma vocação carregada.")
        cname = voc["name"]
        lv = max(1, min(10000, int(level or 500)))
        ml = int(magic_level) if magic_level is not None and int(magic_level) >= 0 else max(10, int(round(lv * 0.14)))
        pack = max(1, min(12, int(pack_size or 5)))

        pstats = self._stats_at_level(voc, lv)
        med_d1 = med_d5 = 0.0
        with self._lock:
            all_vocs = list(self.vocations)
        d1_list = [self._dps_pair(v["name"], lv)[0] for v in all_vocs]
        d5_list = [self._dps_pair(v["name"], lv)[1] for v in all_vocs]
        if d1_list:
            med_d1 = round(float(statistics.median(d1_list)), 1)
            med_d5 = round(float(statistics.median(d5_list)), 1)

        ratio_1t = round(pstats["dps_1t"] / med_d1, 3) if med_d1 > 0 else 1.0
        ratio_5t = round(pstats["dps_5t"] / med_d5, 3) if med_d5 > 0 else 1.0

        mdetail = self._pick_monster(monster_id, lv)
        m_info: Dict[str, Any] = {
            "id": "",
            "name": "Sem monstro",
            "level": lv,
            "hp": max(500, lv * 25),
            "xp": max(200, lv * 18),
            "expected_gold": round(lv * 1.5, 1),
            "attacks": [],
            "dps_raw": round(lv * 0.45, 1),
            "max_hit": round(lv * 0.9, 1),
        }
        if mdetail:
            meta = mdetail.get("meta") or {}
            model = mdetail.get("model") or {}
            hp = max(1, _to_int(meta.get("health"), 1))
            xp = _to_int(meta.get("experience"), 0)
            mlv = _to_int(meta.get("level"), 0) or lv
            expected_gold = float(meta.get("expected_gold") or 0.0)
            m_id = str(meta.get("id") or "")
            m_name = str(meta.get("name") or m_id)
            atks: List[Dict[str, Any]] = []
            dps_raw = 0.0
            max_hit = 0.0
            for a in model.get("attacks") or []:
                lo = abs(_to_int(a.get("min"), 0))
                hi = abs(_to_int(a.get("max"), 0))
                if hi < lo:
                    lo, hi = hi, lo
                avg = (lo + hi) / 2.0
                interval_ms = max(500, _to_int(a.get("interval"), 2000))
                interval_s = interval_ms / 1000.0
                chance_pct = _to_int(a.get("chance"), 100)
                chance = max(0.0, min(1.0, chance_pct / 100.0))
                adps = (avg * chance) / interval_s
                if hi > max_hit:
                    max_hit = hi
                dps_raw += adps
                atks.append({
                    "name": str(a.get("name") or "attack"),
                    "min": lo,
                    "max": hi,
                    "interval_ms": interval_ms,
                    "chance_pct": chance_pct,
                    "dps": round(adps, 1),
                })
            # Rough armor mitigation factor reflecting vocation armor formula
            armor_factor = 0.65 / max(0.5, float(voc["formula"]["armor"]))
            m_info = {
                "id": m_id,
                "name": m_name,
                "level": mlv,
                "hp": hp,
                "xp": xp,
                "expected_gold": round(expected_gold, 1),
                "attacks": atks,
                "dps_raw": round(dps_raw, 1),
                "dps_mitigated": round(dps_raw * armor_factor, 1),
                "max_hit": round(max_hit * armor_factor, 1),
            }

        dps_taken_pack = max(1.0, float(m_info.get("dps_mitigated") or m_info["dps_raw"]) * (1.0 + 0.55 * (pack - 1)))
        burst_s = round(pstats["hp"] / dps_taken_pack, 1)
        ttk_1t = round(m_info["hp"] / max(1.0, pstats["dps_1t"]), 2)
        ttk_pack = round((m_info["hp"] * pack) / max(1.0, pstats["dps_5t"]), 2)
        # Hunt cadence adds modest travel/pull overhead between packs
        cycle_s = max(2.0, ttk_pack + 3.5)
        kills_per_hour = round((pack / cycle_s) * 3600.0, 1)
        xp_per_hour = round(kills_per_hour * m_info["xp"], 0)
        gold_per_hour = round(kills_per_hour * m_info["expected_gold"], 0)

        verdict = "seguro" if burst_s >= 10.0 else ("atenção" if burst_s >= 5.0 else "perigoso")

        # Multi-level SVG chart curves
        curves: List[Dict[str, Any]] = []
        armor_factor = 0.65 / max(0.5, float(voc["formula"]["armor"]))
        for clv in CURVE_LEVELS:
            c1, c5 = self._dps_pair(cname, clv)
            md1 = float(statistics.median(self._dps_pair(v["name"], clv)[0] for v in all_vocs)) if all_vocs else 0.0
            chp = voc["start_hp"] + voc["gain_hp"] * (clv - 1)
            est_taken = max(1.0, float(m_info.get("dps_mitigated") or m_info["dps_raw"]) * (clv / max(1.0, float(m_info["level"] or 1))) * (1.0 + 0.55 * (pack - 1)))
            c_burst = round(chp / est_taken, 1)
            c_ttk = round((m_info["hp"] * (clv / max(1.0, float(m_info["level"] or 1)))) / max(1.0, c1), 2)
            curves.append({
                "level": clv,
                "class_dps_1t": c1,
                "class_dps_5t": c5,
                "median_dps_1t": round(md1, 1),
                "band_low": round(md1 * 0.75, 1),
                "band_high": round(md1 * 1.25, 1),
                "burst_s": min(90.0, c_burst),
                "ttk_1t": min(60.0, c_ttk),
                "armor_factor": round(armor_factor, 2),
            })

        rotations = list(self.rotations_by_class.get(cname) or [])
        return {
            "class_name": cname,
            "line": voc["line"],
            "line_color": voc["line_color"],
            "level": lv,
            "magic_level": ml,
            "pack_size": pack,
            "player": {
                **pstats,
                "median_dps_1t": med_d1,
                "median_dps_5t": med_d5,
                "ratio_1t": ratio_1t,
                "ratio_5t": ratio_5t,
                "band_status": "ok" if 0.75 <= ratio_1t <= 1.25 else "out_of_band",
                "formula": voc["formula"],
            },
            "monster": m_info,
            "combat": {
                "dps_taken_pack": round(dps_taken_pack, 1),
                "burst_seconds": burst_s,
                "verdict": verdict,
                "ttk_1t": ttk_1t,
                "ttk_pack": ttk_pack,
                "kills_per_hour": kills_per_hour,
                "xp_per_hour": xp_per_hour,
                "gold_per_hour": gold_per_hour,
            },
            "rotations": rotations,
            "curves": curves,
            "note": "Estimativa local a partir de class_dps_model.py, start_stats.lua e XMLs do monstro.",
        }
