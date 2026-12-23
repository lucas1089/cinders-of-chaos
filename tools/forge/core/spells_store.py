"""Unified spell store for Cinders Forge Phase 3 (Magias).

Combines:
- 361 editable player spells from server/data/spells/chaos/spells_chaos.xml
- 39 built-in monster spells from server/tools/monster_spells.py (read-only)
- forms.csv (1,338 rows), awakened.csv (275 rows), effects_catalog.csv,
  spell_fx_elements.csv, rotation_model.csv, rotation_named.csv, spell_viability.csv
- client/overlay/modules/game_spellbook/spellpreview_data.lua
- Safe read-only Lua script inspection (element, area, onGetFormulaValues)
- Safe AST arithmetic evaluator (never raw eval()) + class_dps_model comparison
"""
from __future__ import annotations

import ast
import csv
import difflib
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import ForgeConfig, ensure_under
from . import spells_xml as sx

SPELL_GROUPS = ("attack", "healing", "support")
VALID_SPELL_SOURCES = ("player", "monster")

KNOWN_VOCATIONS = (
    "Warrior", "Juggernaut", "Berserker",
    "Ranger", "Deadeye", "Beastmaster",
    "Mystic", "Elementalist", "Illusionist",
    "Thief", "Ninja", "Samurai",
    "Monk", "Shadowfist", "Iron Sage",
    "Necromancer", "Lich", "Bone Lord",
    "Templar", "Inquisitor", "Sentinel",
)

COMBAT_ELEMENT_MAP = {
    "COMBAT_PHYSICALDAMAGE": "physical",
    "COMBAT_FIREDAMAGE": "fire",
    "COMBAT_ICEDAMAGE": "ice",
    "COMBAT_ENERGYDAMAGE": "energy",
    "COMBAT_EARTHDAMAGE": "earth",
    "COMBAT_DEATHDAMAGE": "death",
    "COMBAT_HOLYDAMAGE": "holy",
    "COMBAT_DROWNDAMAGE": "drown",
    "COMBAT_LIFEDRAIN": "lifedrain",
    "COMBAT_MANADRAIN": "manadrain",
    "COMBAT_HEALING": "healing",
}

PREVIEW_LINE_RE = re.compile(r"^\s*\[(\d+)\]\s*=\s*\{\s*d\s*=\s*(\d+),\s*s\s*=\s*\{(.*)\}\s*\},?")
PREVIEW_STEP_E_RE = re.compile(r'\{\s*"e"\s*,\s*(\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*\}')
PREVIEW_STEP_M_RE = re.compile(r'\{\s*"m"\s*,\s*(\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*\}')
PREVIEW_STEP_A_RE = re.compile(r'\{\s*"a"\s*,\s*(\d+)\s*,\s*(\d+)\s*\}')
LUA_COMBAT_RE = re.compile(r"COMBAT_PARAM_TYPE\s*,\s*(COMBAT_[A-Z_]+)")
LUA_AREA_RE = re.compile(r"createCombatArea\s*\(\s*([A-Z0-9_]+)")
LUA_FX_CALL_RE = re.compile(r'\bFx\(\s*"([^"]+)"(?:\s*,\s*([A-Z0-9_]+))?')
LUA_FORMULA_FN_RE = re.compile(r"(function\s+onGetFormulaValues\b.*?^end)", re.S | re.M)
MONSTER_BUILTIN_RE = re.compile(r"XML_BUILTIN\s*=\s*frozenset\(\((.*?)\)\)", re.S)


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def _diff_text(old: str, new: str, label: str) -> str:
    if old == new:
        return ""
    lines = difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"a/{label}",
        tofile=f"b/{label}",
    )
    return "".join(lines)


def _safe_eval_expr(expr: str, level: float, magic_level: float) -> Optional[float]:
    """Evaluate a simple rotation_model arithmetic expression using ast (no eval)."""
    cleaned = (expr or "").strip()
    if not cleaned:
        return None
    # Strip trailing notes like "(flat 10-20)" if present
    cleaned = re.sub(r"\s*\([^)]*flat[^)]*\)\s*$", "", cleaned, flags=re.I)
    if re.search(r"[^0-9a-zA-Z_+\-*/.,()\s]", cleaned):
        return None
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError:
        return None

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            key = node.id
            if key in ("l", "L", "level"):
                return float(level)
            if key in ("ML", "ml", "magiclevel", "magicLevel"):
                return float(magic_level)
            raise ValueError(f"Unsupported symbol: {key}")
        if isinstance(node, ast.UnaryOp):
            val = _eval(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +val
            if isinstance(node.op, ast.USub):
                return -val
            raise ValueError("Unsupported unary op")
        if isinstance(node, ast.BinOp):
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right if right != 0 else 0.0
            raise ValueError("Unsupported binary op")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn = node.func.id
            args = [_eval(a) for a in node.args]
            if not args:
                raise ValueError("Empty call")
            if fn == "avg":
                return sum(args) / len(args)
            if fn == "min":
                return min(args)
            if fn == "max":
                return max(args)
            raise ValueError(f"Unsupported function: {fn}")
        raise ValueError("Unsupported AST node")

    try:
        res = _eval(tree)
        if not (res == res):  # NaN check
            return None
        return float(res)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _eval_min_avg_max(expr: str, level: float, magic_level: float) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    raw = (expr or "").strip()
    if not raw:
        return (None, None, None)
    # Recognize avg(a, b) optionally followed by a constant factor (* k or / k)
    m = re.fullmatch(r"avg\((.+)\)\s*(?:([*/])\s*([0-9.]+))?", raw)
    if m:
        inner = m.group(1)
        tail_op = m.group(2)
        tail_num = float(m.group(3)) if m.group(3) else 1.0
        scale = tail_num if tail_op == "*" else (1.0 / tail_num if tail_op == "/" and tail_num != 0 else 1.0)
        depth = 0
        parts: List[str] = []
        buf: List[str] = []
        for ch in inner:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                parts.append("".join(buf).strip())
                buf = []
                continue
            buf.append(ch)
        if buf:
            parts.append("".join(buf).strip())
        if len(parts) >= 2:
            vals = [_safe_eval_expr(p, level, magic_level) for p in parts]
            if all(v is not None for v in vals):
                nums = [float(v) * scale for v in vals if v is not None]
                return (round(min(nums), 1), round(sum(nums) / len(nums), 1), round(max(nums), 1))
    val = _safe_eval_expr(raw, level, magic_level)
    if val is None:
        return (None, None, None)
    return (round(val, 1), round(val, 1), round(val, 1))


class SpellStore:
    def __init__(self, cfg: ForgeConfig, monsters_store: Any = None):
        self.cfg = cfg
        self.monsters_store = monsters_store
        self._lock = threading.RLock()
        self.undo_stack: List[Dict[str, Any]] = []
        self.player_spells: Dict[int, Dict[str, Any]] = {}
        self.player_order: List[int] = []
        self.monster_builtins: List[str] = []
        self.monster_usage: Dict[str, List[Dict[str, str]]] = {}
        self.forms_by_id: Dict[int, List[Dict[str, str]]] = {}
        self.awakened_by_id: Dict[int, List[Dict[str, str]]] = {}
        self.effects_catalog: List[Dict[str, str]] = []
        self.effects_by_name: Dict[str, Dict[str, str]] = {}
        self.fx_elements_by_name: Dict[str, str] = {}
        self.fx_elements_by_id: Dict[int, Dict[str, str]] = {}
        self.rotation_by_words: Dict[str, Dict[str, str]] = {}
        self.rotation_by_name: Dict[str, Dict[str, str]] = {}
        self.rotation_named_by_class: Dict[str, List[Dict[str, Any]]] = {}
        self.viability_by_words: Dict[str, List[Dict[str, str]]] = {}
        self.previews_by_id: Dict[int, Dict[str, Any]] = {}
        self.script_meta_cache: Dict[str, Dict[str, Any]] = {}
        self.max_spell_id: int = 0
        self._dps_mod: Any = None
        self.reload()

    def _repo(self) -> Path:
        return self.cfg.resolved_repo_dir()

    def _spells_xml_path(self) -> Path:
        return self._repo() / "server" / "data" / "spells" / "chaos" / "spells_chaos.xml"

    def _drawable(self, sid: int) -> bool:
        """has the spell a row the visual editor (core/spelldraw_store.py) changes?"""
        root = self._repo() / "server" / "data" / "scripts" / "chaos"
        for path in [root / "attack_kit_config.lua", *root.glob("new_spells_*_config.lua")]:
            m = re.search(rf"\{{\s*id = {int(sid)},(.*?)\n(?:\t\[|\t\t\w+ = \{{|\}})", path.read_text(encoding="utf-8") + "\n}", re.S) if path.is_file() else None
            if m:
                return "shape = " in m.group(1) and "bMin = " in m.group(1)
        return False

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
            self.player_spells = {}
            self.player_order = []
            self.monster_builtins = []
            self.monster_usage = {}
            self.forms_by_id = {}
            self.awakened_by_id = {}
            self.effects_catalog = []
            self.effects_by_name = {}
            self.fx_elements_by_name = {}
            self.fx_elements_by_id = {}
            self.rotation_by_words = {}
            self.rotation_by_name = {}
            self.rotation_named_by_class = {}
            self.viability_by_words = {}
            self.previews_by_id = {}
            self.known_scripts = {}
            self.script_meta_cache = {}
            self.max_spell_id = 0

            self._load_known_scripts()
            self._load_player_spells()
            self._load_monster_builtins()
            self._load_monster_usage()
            self._load_csvs()
            self._load_previews()

    def _load_known_scripts(self) -> None:
        base_dir = (self._repo() / "server" / "data" / "spells").resolve()
        if not base_dir.is_dir():
            return
        scripts_dir = (base_dir / "scripts").resolve()
        for p in base_dir.rglob("*.lua"):
            if not p.is_file():
                continue
            rp = p.resolve()
            try:
                rel = rp.relative_to(base_dir).as_posix()
                self.known_scripts[rel] = rp
            except ValueError:
                pass
            if scripts_dir.is_dir():
                try:
                    rel_s = rp.relative_to(scripts_dir).as_posix()
                    self.known_scripts.setdefault(rel_s, rp)
                except ValueError:
                    pass

    def _load_player_spells(self) -> None:
        path = self._spells_xml_path()
        if not path.is_file():
            return
        info = sx.read_spells_file(path)
        for entry in sx.parse_spells_xml(info["raw_text"]):
            sid = entry["spellid"]
            self.player_spells[sid] = entry
            self.player_order.append(sid)
            if sid > self.max_spell_id:
                self.max_spell_id = sid

    def _load_monster_builtins(self) -> None:
        p = self._repo() / "server" / "tools" / "monster_spells.py"
        if not p.is_file():
            return
        txt = p.read_text(encoding="utf-8", errors="ignore")
        m = MONSTER_BUILTIN_RE.search(txt)
        if not m:
            return
        names = re.findall(r"'([^']+)'", m.group(1))
        self.monster_builtins = sorted(set(names))

    def _load_monster_usage(self) -> None:
        if self.monsters_store is None:
            return
        entries = getattr(self.monsters_store, "entries", None) or {}
        pat = re.compile(r'<(attack|defense)\b[^>]*\bname="([^"]+)"', re.I)
        monsters_root = (self._repo() / "server" / "data" / "monster").resolve()
        for mid, rec in entries.items():
            if rec.get("source") != "xml":
                continue
            fp = rec.get("file_path") or ""
            if not fp:
                continue
            try:
                p = ensure_under(Path(fp), monsters_root)
            except ValueError:
                continue
            if not p.is_file():
                continue
            txt = p.read_text(encoding="iso-8859-1", errors="replace")
            mname = str(rec.get("name") or mid)
            seen: set[tuple[str, str]] = set()
            for m in pat.finditer(txt):
                bucket = "attacks" if m.group(1).lower() == "attack" else "defenses"
                sname = m.group(2).strip().lower()
                if not sname or (sname, bucket) in seen:
                    continue
                seen.add((sname, bucket))
                self.monster_usage.setdefault(sname, []).append({"id": str(mid), "name": mname, "bucket": bucket})

    def _load_csvs(self) -> None:
        sdir = self._repo() / "server" / "data" / "spells"

        def read_csv(name: str) -> List[Dict[str, str]]:
            p = sdir / name
            if not p.is_file():
                return []
            with p.open(encoding="utf-8", errors="replace", newline="") as f:
                return list(csv.DictReader(f))

        for row in read_csv("forms.csv"):
            sid = _to_int(row.get("id"), 0)
            if sid > 0:
                self.forms_by_id.setdefault(sid, []).append(row)

        for row in read_csv("awakened.csv"):
            sid = _to_int(row.get("id"), 0)
            if sid > 0:
                self.awakened_by_id.setdefault(sid, []).append(row)

        for row in read_csv("effects_catalog.csv"):
            self.effects_catalog.append(row)
            name = (row.get("name") or "").strip()
            if name:
                self.effects_by_name[name] = row

        for row in read_csv("spell_fx_elements.csv"):
            name = (row.get("name") or "").strip()
            elem = (row.get("element") or "").strip()
            eid = _to_int(row.get("id"), 0)
            if name and elem:
                self.fx_elements_by_name[name] = elem
            if eid > 0:
                self.fx_elements_by_id[eid] = {"name": name, "element": elem}

        for row in read_csv("rotation_model.csv"):
            words = (row.get("words") or "").strip().lower()
            name = (row.get("name") or "").strip().lower()
            if words:
                self.rotation_by_words[words] = row
            if name:
                self.rotation_by_name[name] = row

        for row in read_csv("rotation_named.csv"):
            cls = (row.get("class") or "").strip()
            if not cls:
                continue
            self.rotation_named_by_class.setdefault(cls, []).append({
                "level": _to_int(row.get("level"), 0),
                "rotation": (row.get("rotation") or "").strip(),
                "kind": (row.get("kind") or "").strip(),
                "element": (row.get("element") or "").strip(),
                "spells": [s.strip() for s in (row.get("spells") or "").split(";") if s.strip()],
                "dps_1t": _to_float(row.get("dps_1t"), 0.0),
                "dps_5t": _to_float(row.get("dps_5t"), 0.0),
            })

        for row in read_csv("spell_viability.csv"):
            words = (row.get("words") or "").strip().lower()
            if words:
                self.viability_by_words.setdefault(words, []).append(row)

    def _load_previews(self) -> None:
        p = self._repo() / "client" / "overlay" / "modules" / "game_spellbook" / "spellpreview_data.lua"
        if not p.is_file():
            return
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            m = PREVIEW_LINE_RE.match(line)
            if not m:
                continue
            sid = int(m.group(1))
            dist = int(m.group(2))
            body = m.group(3)
            steps: List[Dict[str, Any]] = []
            for sm in PREVIEW_STEP_E_RE.finditer(body):
                steps.append({
                    "kind": "e",
                    "effect": int(sm.group(1)),
                    "x": int(sm.group(2)),
                    "y": int(sm.group(3)),
                    "ms": int(sm.group(4)),
                })
            for sm in PREVIEW_STEP_M_RE.finditer(body):
                steps.append({
                    "kind": "m",
                    "missile": int(sm.group(1)),
                    "fx": int(sm.group(2)),
                    "fy": int(sm.group(3)),
                    "tx": int(sm.group(4)),
                    "ty": int(sm.group(5)),
                    "ms": int(sm.group(6)),
                })
            for sm in PREVIEW_STEP_A_RE.finditer(body):
                steps.append({
                    "kind": "a",
                    "effect": int(sm.group(1)),
                    "ms": int(sm.group(2)),
                })
            steps.sort(key=lambda x: x["ms"])
            self.previews_by_id[sid] = {"dist": dist, "steps": steps}

    def _read_script_meta(self, script_rel: str) -> Dict[str, Any]:
        rel = (script_rel or "").strip().replace("\\", "/")
        if not rel or ".." in rel.split("/") or rel.startswith("/"):
            return {"exists": False, "path": "", "element": "", "area": "", "fx": [], "formula_excerpt": ""}
        if rel in self.script_meta_cache:
            return self.script_meta_cache[rel]
        candidate = self.known_scripts.get(rel)
        if candidate is None:
            meta = {"exists": False, "path": f"server/data/spells/{rel}", "element": "", "area": "", "fx": [], "formula_excerpt": ""}
            self.script_meta_cache[rel] = meta
            return meta
        text = candidate.read_text(encoding="utf-8", errors="replace")
        cm = LUA_COMBAT_RE.search(text)
        combat_const = cm.group(1) if cm else ""
        element = COMBAT_ELEMENT_MAP.get(combat_const, "")
        am = LUA_AREA_RE.search(text)
        area = am.group(1) if am else ""
        fx_refs: List[Dict[str, str]] = []
        seen_fx: set[str] = set()
        for fm in LUA_FX_CALL_RE.finditer(text):
            fname = fm.group(1)
            fallback = fm.group(2) or ""
            if fname in seen_fx:
                continue
            seen_fx.add(fname)
            fx_refs.append({
                "name": fname,
                "fallback": fallback,
                "element": self.fx_elements_by_name.get(fname, ""),
            })
        fn_m = LUA_FORMULA_FN_RE.search(text)
        excerpt = fn_m.group(1)[:1200] if fn_m else ""
        try:
            display_path = str(candidate.relative_to(self._repo().resolve())).replace("\\", "/")
        except ValueError:
            display_path = str(candidate)
        meta = {
            "exists": True,
            "path": display_path,
            "combat_const": combat_const,
            "element": element,
            "area": area,
            "fx": fx_refs,
            "formula_excerpt": excerpt,
        }
        self.script_meta_cache[rel] = meta
        return meta

    def _spell_element(self, entry: Dict[str, Any]) -> str:
        sid = entry["spellid"]
        script_meta = self._read_script_meta((entry["attrs"].get("script") or ""))
        if script_meta.get("element"):
            return str(script_meta["element"])
        for row in self.awakened_by_id.get(sid) or []:
            if row.get("element"):
                return str(row["element"]).strip()
        for row in self.forms_by_id.get(sid) or []:
            if row.get("element"):
                return str(row["element"]).strip()
        return ""

    def _summary_row(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        sid = entry["spellid"]
        attrs = entry["attrs"]
        words = (attrs.get("words") or "").strip().lower()
        name = (attrs.get("name") or "").strip()
        rot = self.rotation_by_words.get(words) or self.rotation_by_name.get(name.lower())
        return {
            "id": sid,
            "source": "player",
            "name": name,
            "words": attrs.get("words") or "",
            "group": attrs.get("group") or "attack",
            "level": _to_int(attrs.get("level"), 0),
            "mana": _to_int(attrs.get("mana"), 0),
            "cooldown": _to_int(attrs.get("cooldown"), 0),
            "vocations": list(entry.get("vocations") or []),
            "element": self._spell_element(entry),
            "forms_count": len(self.forms_by_id.get(sid) or []),
            "awakened_count": len(self.awakened_by_id.get(sid) or []),
            "has_preview": sid in self.previews_by_id,
            "has_formula": bool(rot and rot.get("dmg")),
            "script": attrs.get("script") or "",
            "monster_uses": len(self.monster_usage.get(name.lower()) or []),
        }

    def meta(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "groups": list(SPELL_GROUPS),
                "vocations": list(KNOWN_VOCATIONS),
                "next_spell_id": self.max_spell_id + 1,
                "max_spell_id": self.max_spell_id,
                "effects_count": len(self.effects_catalog),
                "fx_elements_count": len(self.fx_elements_by_name),
                "previews_count": len(self.previews_by_id),
            }

    def next_free_id(self) -> Dict[str, int]:
        with self._lock:
            return {
                "max_spell_id": self.max_spell_id,
                "next_spell_id": self.max_spell_id + 1,
            }

    def list_spells(
        self,
        query: str = "",
        filter_key: str = "all",
        vocation: str = "all",
        sort_key: str = "id",
        page: int = 1,
        page_size: int = 80,
    ) -> Dict[str, Any]:
        q = (query or "").strip().lower()
        fk = (filter_key or "all").strip().lower()
        voc = (vocation or "all").strip()
        with self._lock:
            player_rows = [self._summary_row(self.player_spells[sid]) for sid in self.player_order]
            monster_rows = [
                {
                    "id": idx + 1,
                    "source": "monster",
                    "name": name,
                    "words": "",
                    "group": "monster",
                    "level": 0,
                    "mana": 0,
                    "cooldown": 0,
                    "vocations": [],
                    "element": name if name in ("fire", "ice", "energy", "earth", "death", "holy", "physical", "drown", "water", "arcane") else "",
                    "forms_count": 0,
                    "awakened_count": 0,
                    "has_preview": False,
                    "has_formula": False,
                    "script": "",
                    "monster_uses": len(self.monster_usage.get(name.lower()) or []),
                }
                for idx, name in enumerate(self.monster_builtins)
            ]

        all_rows = player_rows + monster_rows
        counts = {
            "all": len(all_rows),
            "attack": sum(1 for r in player_rows if r["group"] == "attack"),
            "healing": sum(1 for r in player_rows if r["group"] == "healing"),
            "support": sum(1 for r in player_rows if r["group"] == "support"),
            "monster": len(monster_rows),
            "has_forms": sum(1 for r in player_rows if r["forms_count"] > 0),
            "has_awakened": sum(1 for r in player_rows if r["awakened_count"] > 0),
            "has_preview": sum(1 for r in player_rows if r["has_preview"]),
        }

        filtered: List[Dict[str, Any]] = []
        for r in all_rows:
            if fk == "attack" and not (r["source"] == "player" and r["group"] == "attack"):
                continue
            if fk == "healing" and not (r["source"] == "player" and r["group"] == "healing"):
                continue
            if fk == "support" and not (r["source"] == "player" and r["group"] == "support"):
                continue
            if fk == "monster" and r["source"] != "monster":
                continue
            if fk == "has_forms" and r["forms_count"] <= 0:
                continue
            if fk == "has_awakened" and r["awakened_count"] <= 0:
                continue
            if fk == "has_preview" and not r["has_preview"]:
                continue
            if voc and voc != "all":
                if r["source"] != "player" or voc not in r["vocations"]:
                    continue
            if q:
                hay = f"{r['id']} {r['name']} {r['words']} {r['group']} {r['element']} {' '.join(r['vocations'])} {r['script']}".lower()
                if q not in hay:
                    continue
            filtered.append(r)

        if sort_key == "name":
            filtered.sort(key=lambda r: (r["name"].lower(), r["id"]))
        elif sort_key == "level-desc":
            filtered.sort(key=lambda r: (-r["level"], r["name"].lower()))
        elif sort_key == "cooldown-desc":
            filtered.sort(key=lambda r: (-r["cooldown"], r["name"].lower()))
        elif sort_key == "mana-desc":
            filtered.sort(key=lambda r: (-r["mana"], r["name"].lower()))
        else:
            filtered.sort(key=lambda r: (0 if r["source"] == "player" else 1, r["id"], r["name"].lower()))

        page_size = max(12, min(450, int(page_size or 80)))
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

    def detail(self, spell_id: Any, source: str = "player") -> Dict[str, Any]:
        src = source if source in VALID_SPELL_SOURCES else "player"
        if src == "monster":
            name = str(spell_id or "").strip()
            with self._lock:
                if name not in self.monster_builtins:
                    raise KeyError(f"Monster built-in spell not found: {name}")
                uses = list(self.monster_usage.get(name.lower()) or [])
            return {
                "source": "monster",
                "editable": False,
                "file": "server/tools/monster_spells.py (XML_BUILTIN)",
                "entry": {
                    "spellid": 0,
                    "attrs": {"name": name, "group": "monster"},
                    "vocations": [],
                    "raw_block": "",
                },
                "forms": [],
                "awakened": [],
                "preview": None,
                "script_meta": {"exists": False, "path": "", "element": name, "area": "", "fx": [], "formula_excerpt": ""},
                "rotation": None,
                "viability": [],
                "monster_uses": uses,
                "damage_sample": None,
            }

        sid = _to_int(spell_id, 0)
        with self._lock:
            if sid not in self.player_spells:
                raise KeyError(f"Spell not found: {sid}")
            raw_entry = self.player_spells[sid]
            entry = {
                "spellid": sid,
                "attrs": dict(raw_entry["attrs"]),
                "vocations": list(raw_entry["vocations"]),
                "raw_block": raw_entry["raw_block"],
            }
            forms = [dict(r) for r in self.forms_by_id.get(sid) or []]
            awakened = [dict(r) for r in self.awakened_by_id.get(sid) or []]
            preview = self.previews_by_id.get(sid)
            words = (entry["attrs"].get("words") or "").strip().lower()
            name_l = (entry["attrs"].get("name") or "").strip().lower()
            rotation = self.rotation_by_words.get(words) or self.rotation_by_name.get(name_l)
            viability = list(self.viability_by_words.get(words) or [])
            uses = list(self.monster_usage.get(name_l) or [])

        script_meta = self._read_script_meta(entry["attrs"].get("script") or "")
        # Annotate preview steps with element/name metadata where known
        preview_out = None
        if preview:
            steps = []
            for st in preview["steps"]:
                s = dict(st)
                if "effect" in s:
                    info = self.fx_elements_by_id.get(int(s["effect"]))
                    if info:
                        s["fx_name"] = info["name"]
                        s["element"] = info["element"]
                steps.append(s)
            preview_out = {"dist": preview["dist"], "steps": steps}

        voc_hint = entry["vocations"][0] if entry["vocations"] else "Warrior"
        lvl_hint = max(100, _to_int(entry["attrs"].get("level"), 100))
        sample = self.eval_damage(sid, level=lvl_hint, magic_level=max(10, lvl_hint // 10), vocation=voc_hint)
        return {
            "source": "player",
            "editable": True,
            "file": "server/data/spells/chaos/spells_chaos.xml",
            "entry": entry,
            "element": self._spell_element(raw_entry),
            "forms": forms,
            "awakened": awakened,
            "preview": preview_out,
            "script_meta": script_meta,
            "drawable": self._drawable(sid),
            "rotation": dict(rotation) if rotation else None,
            "viability": viability,
            "monster_uses": uses,
            "damage_sample": sample,
        }

    def eval_damage(self, spell_id: int, level: int = 500, magic_level: int = 80, vocation: str = "Warrior") -> Dict[str, Any]:
        sid = _to_int(spell_id, 0)
        lvl = max(1, min(10000, _to_int(level, 500)))
        ml = max(0, min(1000, _to_int(magic_level, 80)))
        voc = vocation if vocation in KNOWN_VOCATIONS else "Warrior"
        with self._lock:
            entry = self.player_spells.get(sid)
            if not entry:
                raise KeyError(f"Spell not found: {sid}")
            attrs = entry["attrs"]
            words = (attrs.get("words") or "").strip().lower()
            name_l = (attrs.get("name") or "").strip().lower()
            rot = self.rotation_by_words.get(words) or self.rotation_by_name.get(name_l)
            expr = (rot.get("dmg") or "").strip() if rot else ""

        hit_min, hit_avg, hit_max = _eval_min_avg_max(expr, float(lvl), float(ml))
        cd_ms = max(1000, _to_int(attrs.get("cooldown"), 2000))
        spell_dps = round(hit_avg / (cd_ms / 1000.0), 1) if hit_avg is not None else None

        class_1t = class_5t = med_1t = med_5t = ratio_1t = None
        band_status = "unknown"
        mod = self._dps_module()
        if mod:
            try:
                c1, c5 = mod.dps(voc, lvl)
                m1, m5 = mod.median_dps(lvl)
                class_1t, class_5t = round(c1, 1), round(c5, 1)
                med_1t, med_5t = round(m1, 1), round(m5, 1)
                if m1 > 0:
                    ratio_1t = round(c1 / m1, 3)
                    band_status = "ok" if 0.75 <= ratio_1t <= 1.25 else "out_of_band"
            except Exception:
                pass

        return {
            "spellid": sid,
            "level": lvl,
            "magic_level": ml,
            "vocation": voc,
            "formula": expr,
            "hit_min": hit_min,
            "hit_avg": hit_avg,
            "hit_max": hit_max,
            "cooldown_ms": cd_ms,
            "spell_dps": spell_dps,
            "class_dps_1t": class_1t,
            "class_dps_5t": class_5t,
            "median_dps_1t": med_1t,
            "median_dps_5t": med_5t,
            "class_vs_median_ratio": ratio_1t,
            "band_status": band_status,
            "band_low": round(med_1t * 0.75, 1) if med_1t is not None else None,
            "band_high": round(med_1t * 1.25, 1) if med_1t is not None else None,
        }

    def validate_entry(self, entry: Dict[str, Any], is_new: bool = False) -> Dict[str, Any]:
        errors: List[Dict[str, str]] = []
        warnings: List[Dict[str, str]] = []
        sid = _to_int(entry.get("spellid"), 0)
        attrs = entry.get("attrs") or {}
        name = str(attrs.get("name") or "").strip()
        words = str(attrs.get("words") or "").strip()
        group = str(attrs.get("group") or "").strip()
        script = str(attrs.get("script") or "").strip()
        level = _to_int(attrs.get("level"), -1)
        mana = _to_int(attrs.get("mana"), -1)
        cooldown = _to_int(attrs.get("cooldown"), -1)
        groupcooldown = _to_int(attrs.get("groupcooldown"), -1)
        vocs = [str(v).strip() for v in (entry.get("vocations") or []) if str(v).strip()]

        if sid <= 0:
            errors.append({"field": "spellid", "message": "spellid deve ser inteiro positivo."})
        elif is_new and sid in self.player_spells:
            errors.append({"field": "spellid", "message": f"spellid {sid} já existe em spells_chaos.xml."})
        if not name:
            errors.append({"field": "name", "message": "Nome da magia é obrigatório."})
        if not words:
            errors.append({"field": "words", "message": "Palavras (incantation) são obrigatórias."})
        elif not is_new:
            for other_id, other in self.player_spells.items():
                if other_id != sid and (other["attrs"].get("words") or "").strip().lower() == words.lower():
                    errors.append({"field": "words", "message": f"Palavras já usadas pela magia #{other_id} ({other['attrs'].get('name')})."})
                    break
        else:
            for other_id, other in self.player_spells.items():
                if (other["attrs"].get("words") or "").strip().lower() == words.lower():
                    errors.append({"field": "words", "message": f"Palavras já usadas pela magia #{other_id} ({other['attrs'].get('name')})."})
                    break
        if group not in SPELL_GROUPS:
            errors.append({"field": "group", "message": f"Grupo inválido: {group!r}. Use attack, healing ou support."})
        if level < 1 or level > 10000:
            errors.append({"field": "level", "message": "Nível deve estar entre 1 e 10000."})
        if mana < 0 or mana > 100000:
            errors.append({"field": "mana", "message": "Mana deve estar entre 0 e 100000."})
        if cooldown < 0 or cooldown > 600000:
            errors.append({"field": "cooldown", "message": "Cooldown (ms) deve estar entre 0 e 600000."})
        if groupcooldown < 0 or groupcooldown > 60000:
            warnings.append({"field": "groupcooldown", "message": "groupcooldown incomum (fora de 0..60000 ms)."})
        if not script:
            warnings.append({"field": "script", "message": "Caminho do script Lua está vazio."})
        else:
            meta = self._read_script_meta(script)
            if not meta.get("exists"):
                warnings.append({"field": "script", "message": f"Script não encontrado em {meta.get('path') or script}."})
        if not vocs:
            warnings.append({"field": "vocations", "message": "Sem vocações listadas: a engine permite todas as classes (salvo needlearn=1)."})
        for v in vocs:
            if v not in KNOWN_VOCATIONS:
                errors.append({"field": "vocations", "message": f"Vocação desconhecida: {v!r}."})
        if attrs.get("params") == "1" and attrs.get("selftarget") == "1":
            errors.append({"field": "selftarget", "message": "Magia com params=\"1\" não pode ter selftarget=\"1\"."})
        return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}

    def preview_diff(self, spell_id: int, entry: Optional[Dict[str, Any]] = None, raw_xml: Optional[str] = None) -> Dict[str, Any]:
        sid = int(spell_id)
        path = self._spells_xml_path()
        info = sx.read_spells_file(path)
        old_text = info["raw_text"]
        if raw_xml is not None:
            parsed_entry = sx.validate_raw_spell_xml(raw_xml, sid)
            new_text = sx.apply_spell_raw_xml(old_text, sid, raw_xml)
        elif entry is not None:
            parsed_entry = {
                "spellid": sid,
                "attrs": dict(entry.get("attrs") or {}),
                "vocations": list(entry.get("vocations") or []),
            }
            new_text = sx.apply_spell_edit(old_text, sid, parsed_entry)
        else:
            raise ValueError("Informe entry ou raw_xml.")
        validation = self.validate_entry(parsed_entry, is_new=False)
        diff = _diff_text(old_text, new_text, "server/data/spells/chaos/spells_chaos.xml")
        return {
            "id": sid,
            "changed": old_text != new_text,
            "diff": diff,
            "new_text": new_text,
            "validation": validation,
            "entry": parsed_entry,
        }

    def save_spell(self, spell_id: int, entry: Optional[Dict[str, Any]] = None, raw_xml: Optional[str] = None) -> Dict[str, Any]:
        preview = self.preview_diff(spell_id, entry=entry, raw_xml=raw_xml)
        if not preview["validation"]["ok"]:
            return {"ok": False, "error": "Corrija os erros de validação antes de gravar.", **preview}
        if not preview["changed"]:
            return {"ok": True, "changed": False, "message": "Nenhuma alteração para gravar.", **preview}

        spells_root = (self._repo() / "server" / "data" / "spells" / "chaos").resolve()
        target = ensure_under(self._spells_xml_path(), spells_root)
        old_bytes = target.read_bytes()
        new_bytes = preview["new_text"].encode("utf-8")

        bdir = self.cfg.backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backup_path = bdir / f"{stamp}_spells_chaos_{int(spell_id)}.bak"
        backup_path.write_bytes(old_bytes)

        tmp = target.with_suffix(".xml.forge.tmp")
        tmp.write_bytes(new_bytes)
        os.replace(tmp, target)

        undo_entry = {
            "kind": "spell_save",
            "spell_id": int(spell_id),
            "name": preview["entry"]["attrs"].get("name") or f"spell #{int(spell_id)}",
            "files": [{"path": str(target), "old_bytes": old_bytes, "existed": True}],
            "backup": str(backup_path),
            "timestamp": stamp,
        }
        self.undo_stack.append(undo_entry)
        self.reload()
        return {"ok": True, "changed": True, "backup": str(backup_path), "undo_entry": undo_entry, **preview}

    def create_spell(self, entry: Dict[str, Any], comment: str = "", dry_run: bool = False) -> Dict[str, Any]:
        sid = _to_int(entry.get("spellid"), 0)
        if sid <= 0:
            sid = self.max_spell_id + 1
        new_entry = {
            "spellid": sid,
            "attrs": {str(k).strip(): str(v).strip() for k, v in (entry.get("attrs") or {}).items() if str(k).strip()},
            "vocations": [str(v).strip() for v in (entry.get("vocations") or []) if str(v).strip()],
        }
        new_entry["attrs"]["spellid"] = str(sid)
        validation = self.validate_entry(new_entry, is_new=True)
        path = self._spells_xml_path()
        info = sx.read_spells_file(path)
        new_text = sx.append_spell_xml(info["raw_text"], new_entry, comment=comment) if validation["ok"] else info["raw_text"]
        diff = _diff_text(info["raw_text"], new_text, "server/data/spells/chaos/spells_chaos.xml")
        if dry_run or not validation["ok"]:
            return {"ok": validation["ok"], "dry_run": dry_run, "id": sid, "diff": diff, "validation": validation}

        spells_root = (self._repo() / "server" / "data" / "spells" / "chaos").resolve()
        target = ensure_under(path, spells_root)
        old_bytes = target.read_bytes()
        bdir = self.cfg.backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backup_path = bdir / f"{stamp}_spells_chaos_create_{sid}.bak"
        backup_path.write_bytes(old_bytes)

        tmp = target.with_suffix(".xml.forge.tmp")
        tmp.write_bytes(new_text.encode("utf-8"))
        os.replace(tmp, target)

        undo_entry = {
            "kind": "spell_create",
            "spell_id": sid,
            "name": new_entry["attrs"].get("name") or f"spell #{sid}",
            "files": [{"path": str(target), "old_bytes": old_bytes, "existed": True}],
            "backup": str(backup_path),
            "timestamp": stamp,
        }
        self.undo_stack.append(undo_entry)
        self.reload()
        return {"ok": True, "dry_run": False, "id": sid, "diff": diff, "validation": validation, "backup": str(backup_path), "undo_entry": undo_entry}

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        spells_root = (self._repo() / "server" / "data" / "spells" / "chaos").resolve()
        restored = []
        for f in reversed(entry["files"]):
            p = ensure_under(Path(f["path"]), spells_root)
            if f["existed"]:
                p.write_bytes(f["old_bytes"])
                restored.append(str(p))
        self.reload()
        return {"ok": True, "kind": entry["kind"], "name": entry["name"], "restored": restored}
