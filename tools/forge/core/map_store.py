"""Map generator & mixed style library store for Cinders Forge Phase 5.

Wraps the repository's existing area_planner modules (server/tools/area_plan_*)
with strict allowlists, surgical JSON diff/save (.bak + undo), 12 sub-tab schema
mapping, live in-memory minimap preview encoding, 8-seed ranking, OTBM compilation
to tools/forge/out/maps/, and mixed .otbm + .png/.webp style library learning.
"""
from __future__ import annotations

import copy
import difflib
import json
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from . import map_png_learn
from .config import ForgeConfig, VALID_MAP_STYLE_CATEGORIES, ensure_under
from .sprites import parse_otb_pickupable_ids

COMPILE_LOCK = threading.Lock()
SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{1,39}$")

# 12 sub-tabs matching docs/FORGE.md §3.7
SUBTABS: List[Dict[str, Any]] = [
    {"id": "styles", "pt": "Biblioteca de estilos", "en": "Style library", "fields": ["style"]},
    {"id": "world", "pt": "Mundo", "en": "World", "fields": ["schema", "id", "name", "floors", "size", "origin", "seed", "roof", "notes"]},
    {"id": "terrain", "pt": "Terra e água", "en": "Terrain & water", "fields": ["water", "islands", "ridges", "chasms", "plateaus", "waterfalls", "tones"]},
    {"id": "nature", "pt": "Natureza", "en": "Nature", "fields": ["decoration", "set_pieces", "veins", "rhythm", "alcoves", "arena"]},
    {"id": "underground", "pt": "Subterrâneo", "en": "Underground", "fields": ["connections", "repair_reach", "ruin"]},
    {"id": "towns", "pt": "Cidades e estradas", "en": "Towns & roads", "fields": ["town", "buildings", "paths", "npcs"]},
    {"id": "hunts", "pt": "Hunts", "en": "Hunts", "fields": ["level", "zones", "entry", "exit", "chests", "chest_action"]},
    {"id": "spawns", "pt": "Spawns", "en": "Spawns", "fields": ["spawns", "boss"]},
    {"id": "biomes", "pt": "Biomas", "en": "Biomes", "fields": ["biome"]},
    {"id": "monsters", "pt": "Monstros", "en": "Monsters", "fields": []},
    {"id": "palette", "pt": "Paleta", "en": "Palette", "fields": ["light"]},
    {"id": "rules", "pt": "Regras", "en": "Rules", "fields": []},
]

# Palette legend characters for compact 2D minimap grid transport.
# 0=void, 1=walkable, 2=wall/rock, 3=pz, 4=water, 5=lava/vein, 6=chasm, 7=plateau, 8=decor, 9=stairs/tp
CELL_PALETTE: List[Dict[str, str]] = [
    {"ch": "0", "key": "void", "label": "Vazio", "color": "#0e0c0a"},
    {"ch": "1", "key": "walk", "label": "Piso caminhável", "color": "#6f624e"},
    {"ch": "2", "key": "wall", "label": "Parede / rocha", "color": "#2f2924"},
    {"ch": "3", "key": "pz", "label": "Zona segura (PZ)", "color": "#3d6b8e"},
    {"ch": "4", "key": "water", "label": "Água", "color": "#24547a"},
    {"ch": "5", "key": "lava", "label": "Lava / veio", "color": "#b84522"},
    {"ch": "6", "key": "chasm", "label": "Abismo", "color": "#161214"},
    {"ch": "7", "key": "plateau", "label": "Platô", "color": "#8c7a5b"},
    {"ch": "8", "key": "decor", "label": "Decoração", "color": "#8a6d3f"},
    {"ch": "9", "key": "tp", "label": "Teleporte / entrada", "color": "#d6a24a"},
]

BIOME_FLOOR_COLORS: Dict[str, str] = {
    "swamp": "#4f5a3f",
    "marsh": "#4d5947",
    "forest": "#4c6b3d",
    "forest_pack": "#3e5e32",
    "jungle": "#395c34",
    "waste": "#6e614e",
    "desert": "#a3895a",
    "snow": "#9eaab5",
    "ice": "#7393ab",
    "lava": "#63382c",
    "cave": "#594b3e",
    "crypt": "#5c5957",
    "catacomb": "#61594f",
    "catacomb_earth": "#64533e",
    "abyss": "#493e59",
    "mountain": "#6b655c",
    "ruins": "#635f56",
    "town": "#7a6f5e",
}


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".forge_tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _format_plan_json(plan: Dict[str, Any]) -> str:
    return json.dumps(plan, indent=2, ensure_ascii=False) + "\n"


def _ensure_server_tools_on_path(repo: Path) -> None:
    st = str((repo / "server" / "tools").resolve())
    if st not in sys.path:
        sys.path.insert(0, st)


def _downsample_grid(rows: List[str], max_dim: int = 48) -> Tuple[int, int, List[str]]:
    if not rows or not rows[0]:
        return 0, 0, []
    h = len(rows)
    w = len(rows[0])
    step = max(1, (max(w, h) + max_dim - 1) // max_dim)
    if step == 1:
        return w, h, rows
    out: List[str] = []
    for y in range(0, h, step):
        row = rows[y]
        chars: List[str] = []
        for x in range(0, w, step):
            # Prefer non-void character inside step block so small rooms stay visible.
            picked = row[x]
            if picked == "0":
                for sy in range(y, min(h, y + step)):
                    r2 = rows[sy]
                    found = False
                    for sx in range(x, min(w, x + step)):
                        if r2[sx] != "0":
                            picked = r2[sx]
                            found = True
                            break
                    if found:
                        break
            chars.append(picked)
        out.append("".join(chars))
    return len(out[0]), len(out), out


def _pick_cell_code(
    pos: Tuple[int, int, int],
    tile: Dict[str, Any],
    walk_set: Set[Tuple[int, int, int]],
    pz_set: Set[Tuple[int, int, int]],
    plateau_set: Set[Tuple[int, int, int]],
    tp_set: Set[Tuple[int, int, int]],
    biome_hint: str,
) -> str:
    if pos in tp_set:
        return "9"
    if pos in pz_set:
        return "3"
    if pos in plateau_set:
        return "7"
    if pos in walk_set:
        items = tile.get("items") or []
        if len(items) >= 2:
            return "8"
        if "lava" in biome_hint or "ember" in biome_hint:
            # Ground remains walkable in lava caves; show warm tint only if sparse.
            return "1"
        return "1"
    ground = int(tile.get("ground") or 0)
    if ground in (4608, 4609, 4610, 4611, 4612, 4613, 4614, 4615, 4616, 4617, 4618, 4619, 4620, 4621, 4622, 4623, 4624, 4625, 4664, 4665, 4666):
        return "4"
    if ground in (598, 599, 600, 601):
        return "5"
    if ground == 0:
        return "6"
    return "2"


class MapStore:
    def __init__(self, cfg: ForgeConfig) -> None:
        self.cfg = cfg
        self.repo = cfg.resolved_repo_dir()
        self.areaplan_root = (self.repo / "server" / "tools" / "areaplan").resolve()
        self.known_plans: Dict[str, Path] = {}
        self.plan_meta: Dict[str, Dict[str, Any]] = {}
        self.known_styles: Dict[str, Path] = {}
        self.known_prefabs: Dict[str, Path] = {}
        self.schema_props: Dict[str, Any] = {}
        self.biomes: Dict[str, Any] = {}
        self.rules_info: List[Dict[str, str]] = []
        self.style_sources: List[Dict[str, Any]] = []
        self.last_seeds: Dict[str, Dict[str, Any]] = {}
        self._otb_pickup_cache: Tuple[str, int, Set[int]] = ("", 0, set())
        self.reload()

    def _cache_path(self) -> Path:
        return self.cfg.data_dir() / "map_library.cache.json"

    def _load_cache(self) -> Dict[str, Any]:
        p = self._cache_path()
        if not p.is_file():
            return {}
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_cache(self, data: Dict[str, Any]) -> None:
        p = self._cache_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write_text(p, json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    def reload(self) -> None:
        self.repo = self.cfg.resolved_repo_dir()
        self.areaplan_root = (self.repo / "server" / "tools" / "areaplan").resolve()
        self.known_plans = {}
        self.plan_meta = {}
        self.known_styles = {}
        self.known_prefabs = {}
        self.schema_props = {}
        self.biomes = {}
        self.rules_info = []

        schema_p = self.areaplan_root / "schema.json"
        if schema_p.is_file():
            try:
                raw_schema = json.loads(schema_p.read_text(encoding="utf-8"))
                self.schema_props = dict(raw_schema.get("properties") or {})
            except (OSError, json.JSONDecodeError):
                self.schema_props = {}

        # Load biomes via area_plan_core.catalogue() if available.
        try:
            _ensure_server_tools_on_path(self.repo)
            import area_plan_core as C  # type: ignore
            self.biomes = dict((C.catalogue() or {}).get("biomes") or {})
        except Exception:
            self.biomes = {}

        shape_p = self.areaplan_root / "shape_rules.json"
        if shape_p.is_file():
            try:
                sr = json.loads(shape_p.read_text(encoding="utf-8"))
                self.rules_info = [
                    {"key": str(k), "value": str(v), "source": "shape_rules.json"}
                    for k, v in sorted(sr.items())
                ]
            except (OSError, json.JSONDecodeError):
                pass

        # Pre-index plans allowlist.
        sources = (
            ("plan", self.areaplan_root / "plans"),
            ("example", self.areaplan_root / "examples"),
            ("world", self.areaplan_root / "world" / "examples"),
        )
        for src_kind, folder in sources:
            if not folder.is_dir():
                continue
            for fp in sorted(folder.glob("*.json")):
                pid = fp.stem
                key = pid if pid not in self.known_plans else f"{src_kind}:{pid}"
                self.known_plans[key] = fp.resolve()
                try:
                    data = json.loads(fp.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                size = data.get("size") if isinstance(data.get("size"), list) else [0, 0]
                lvl = data.get("level") if isinstance(data.get("level"), list) else [0, 0]
                self.plan_meta[key] = {
                    "id": key,
                    "plan_id": str(data.get("id") or pid),
                    "name": str(data.get("name") or pid),
                    "source": src_kind,
                    "biome": str(data.get("biome") or ("world" if src_kind == "world" else "")),
                    "floors": int(data.get("floors") or 1),
                    "size": [int(size[0]) if len(size) > 0 else 0, int(size[1]) if len(size) > 1 else 0],
                    "level": [int(lvl[0]) if len(lvl) > 0 else 0, int(lvl[1]) if len(lvl) > 1 else 0],
                    "seed": data.get("seed"),
                    "style": str(data.get("style") or ""),
                    "zones_count": len(data.get("zones") or []),
                    "spawns_count": len(data.get("spawns") or []),
                    "has_boss": bool(data.get("boss")),
                    "editable": src_kind in ("plan", "example"),
                    "rel_path": str(fp.resolve().relative_to(self.repo)),
                }

        for folder in (self.areaplan_root / "styles", self.areaplan_root / "world_profiles"):
            if not folder.is_dir():
                continue
            for fp in sorted(folder.glob("*.json")):
                self.known_styles[f"{folder.name}/{fp.stem}"] = fp.resolve()

        for folder in (self.areaplan_root / "prefabs", self.areaplan_root / "rooms"):
            if not folder.is_dir():
                continue
            for fp in sorted(folder.glob("*.json")):
                self.known_prefabs[f"{folder.name}/{fp.stem}"] = fp.resolve()

        self._refresh_style_sources(self._load_cache())

    def _read_imports_manifest(self) -> Dict[str, Any]:
        mp = self.cfg.imports_dir() / "manifest.json"
        if not mp.is_file():
            return {}
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _iter_external_style_files(self) -> List[Tuple[Path, str, str, str, str]]:
        """Yield (path, category, ext_kind, origin, rel_label) for map_style_dirs and local imported maps."""
        out: List[Tuple[Path, str, str, str, str]] = []
        manifest = self._read_imports_manifest()
        imp_maps = self.cfg.imports_dir() / "maps"
        if imp_maps.is_dir():
            for ext in ("*.otbm", "*.png", "*.webp"):
                for fp in sorted(imp_maps.glob(ext)):
                    if not fp.is_file():
                        continue
                    meta = manifest.get(f"maps/{fp.name}")
                    cat = str((meta or {}).get("category") or "hunts") if isinstance(meta, dict) else "hunts"
                    if cat not in VALID_MAP_STYLE_CATEGORIES:
                        cat = "hunts"
                    out.append((fp.resolve(), cat, ext.lstrip("*."), "import", f"importado/{fp.name}"))
        for entry in (self.cfg.map_style_dirs or []):
            raw_dir = Path(entry.get("path") or "").expanduser()
            cat = str(entry.get("category") or "hunts")
            if cat not in VALID_MAP_STYLE_CATEGORIES:
                cat = "hunts"
            if not raw_dir.is_dir():
                continue
            resolved_dir = raw_dir.resolve()
            for ext in ("*.otbm", "*.png", "*.webp"):
                for fp in sorted(resolved_dir.glob(ext)):
                    if fp.is_file():
                        out.append((fp, cat, ext.lstrip("*."), "ext", f"{resolved_dir.name}/{fp.name}"))
        return out

    def _refresh_style_sources(self, cache: Dict[str, Any]) -> None:
        sources: List[Dict[str, Any]] = []
        cached_files = cache.get("files") if isinstance(cache.get("files"), dict) else {}

        # Built-in repo style profiles (always safe, primary).
        for key, fp in sorted(self.known_styles.items()):
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data = {}
            is_world = key.startswith("world_profiles/")
            sources.append({
                "key": key,
                "name": fp.name,
                "category": "cidades" if is_world else "hunts",
                "source_kind": "world_profile" if is_world else "style_json",
                "priority": "primary",
                "tiles": int((data.get("stats") or {}).get("walkable") or 0) if isinstance(data, dict) else 0,
                "crops_est": 1,
                "pickupable_ignored": 0,
                "badge": "aprendido",
                "rel_path": str(fp.relative_to(self.repo)),
                "deletable": False,
            })

        # External read-only configured folders and locally imported files.
        for fp, cat, kind, origin, rel_label in self._iter_external_style_files():
            ckey = f"{origin}:{cat}:{fp.name}"
            cached = cached_files.get(str(fp))
            if isinstance(cached, dict):
                sources.append({
                    "key": ckey,
                    "name": fp.name,
                    "category": cat,
                    "source_kind": cached.get("source_kind") or kind,
                    "priority": "primary" if kind == "otbm" else "lower",
                    "tiles": int(cached.get("tiles") or cached.get("tiles_estimated") or 0),
                    "crops_est": int(cached.get("crops_est") or 0),
                    "pickupable_ignored": int(cached.get("pickupable_ignored") or 0),
                    "badge": "aprendido",
                    "rel_path": rel_label,
                    "deletable": origin == "import",
                    "bucket": "maps" if origin == "import" else "",
                })
            else:
                sources.append({
                    "key": ckey,
                    "name": fp.name,
                    "category": cat,
                    "source_kind": kind,
                    "priority": "primary" if kind == "otbm" else "lower",
                    "tiles": 0,
                    "crops_est": 0,
                    "pickupable_ignored": 0,
                    "badge": "pendente",
                    "rel_path": rel_label,
                    "deletable": origin == "import",
                    "bucket": "maps" if origin == "import" else "",
                })
        self.style_sources = sources

    def _pickupable_ids(self) -> Set[int]:
        """Collect pickupable item ids from chaos_items.xml and items.otb (FLAG_PICKUPABLE)."""
        ids: Set[int] = set()
        items_xml = self.repo / "server" / "data" / "items" / "chaos_items.xml"
        if items_xml.is_file():
            txt = items_xml.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r'<item\s+id="(\d+)"[^>]*>', txt):
                ids.add(int(m.group(1)))

        otb_path: Optional[Path] = None
        base = self.cfg.resolved_base_dir()
        pair = self.cfg.resolved_pair_dir()
        for cand in (
            (base / "items" / "items.otb") if base else None,
            (pair / "items.otb") if pair else None,
        ):
            if cand is not None and cand.is_file():
                otb_path = cand
                break
        if otb_path is not None:
            try:
                mtime = int(otb_path.stat().st_mtime)
                ck_path, ck_mtime, ck_ids = self._otb_pickup_cache
                if ck_path == str(otb_path) and ck_mtime == mtime:
                    ids.update(ck_ids)
                else:
                    parsed = parse_otb_pickupable_ids(otb_path)
                    self._otb_pickup_cache = (str(otb_path), mtime, parsed)
                    ids.update(parsed)
            except OSError:
                pass
        return ids

    def overview(self) -> Dict[str, Any]:
        subtabs_out: List[Dict[str, Any]] = []
        for st in SUBTABS:
            fields_info = []
            for fk in st["fields"]:
                spec = self.schema_props.get(fk)
                if isinstance(spec, dict):
                    fields_info.append({
                        "key": fk,
                        "type": spec.get("type") or "mixed",
                        "description": str(spec.get("description") or ""),
                    })
                else:
                    fields_info.append({"key": fk, "type": "mixed", "description": ""})
            subtabs_out.append({
                "id": st["id"],
                "pt": st["pt"],
                "en": st["en"],
                "fields": fields_info,
            })

        biomes_list = []
        for bk, bv in sorted(self.biomes.items()):
            if isinstance(bv, dict):
                biomes_list.append({
                    "id": bk,
                    "kind": str(bv.get("kind") or ""),
                    "light": str(bv.get("light") or ""),
                    "theme": str(bv.get("theme") or ""),
                    "z": bv.get("z"),
                    "desc": str(bv.get("desc") or ""),
                    "families": list(bv.get("families") or []),
                    "color": BIOME_FLOOR_COLORS.get(bk, "#6f624e"),
                })

        styles_out = []
        for key, fp in sorted(self.known_styles.items()):
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data = {}
            styles_out.append({"key": key, "name": fp.stem, "data": data})

        prefabs_out = []
        for key, fp in sorted(self.known_prefabs.items()):
            prefabs_out.append({
                "key": key,
                "name": fp.stem,
                "kind": "room" if key.startswith("rooms/") else "prefab",
                "rel_path": str(fp.relative_to(self.repo)),
            })

        counts = {
            "total": len(self.plan_meta),
            "plan": sum(1 for m in self.plan_meta.values() if m["source"] == "plan"),
            "example": sum(1 for m in self.plan_meta.values() if m["source"] == "example"),
            "world": sum(1 for m in self.plan_meta.values() if m["source"] == "world"),
            "styles": len(self.known_styles),
            "style_sources": len(self.style_sources),
            "prefabs": len(self.known_prefabs),
            "biomes": len(biomes_list),
            "schema_fields": len(self.schema_props),
        }

        cache = self._load_cache()
        imp_count = sum(1 for s in self.style_sources if s.get("deletable"))
        return {
            "counts": counts,
            "subtabs": subtabs_out,
            "palette": CELL_PALETTE,
            "categories": list(VALID_MAP_STYLE_CATEGORIES),
            "biomes": biomes_list,
            "styles": styles_out,
            "style_sources": self.style_sources,
            "prefabs": prefabs_out,
            "rules": self.rules_info,
            "configured_dirs": len(self.cfg.map_style_dirs or []),
            "imported_count": imp_count,
            "png_aggregate": cache.get("png_aggregate") if isinstance(cache.get("png_aggregate"), dict) else {"count": 0, "metrics": {}},
            "palette_top": cache.get("palette_top") if isinstance(cache.get("palette_top"), list) else [],
        }

    def list_plans(self, source: str = "all", biome: str = "all", q: str = "") -> List[Dict[str, Any]]:
        qn = (q or "").strip().lower()
        rows = []
        for meta in self.plan_meta.values():
            if source and source != "all" and meta["source"] != source:
                continue
            if biome and biome != "all" and meta["biome"] != biome:
                continue
            if qn:
                hay = f"{meta['id']} {meta['name']} {meta['biome']} {meta['style']}".lower()
                if qn not in hay:
                    continue
            rows.append(meta)
        rows.sort(key=lambda r: (0 if r["source"] == "example" else 1 if r["source"] == "plan" else 2, r["id"]))
        return rows

    def _resolve_plan(self, plan_id: str) -> Path:
        if plan_id not in self.known_plans:
            raise KeyError(f"Unknown plan id: {plan_id}")
        return ensure_under(self.known_plans[plan_id], self.areaplan_root)

    def get_plan(self, plan_id: str) -> Dict[str, Any]:
        fp = self._resolve_plan(plan_id)
        raw_text = fp.read_text(encoding="utf-8")
        model = json.loads(raw_text)
        meta = self.plan_meta[plan_id]
        validation = self.validate_plan(model, source=meta["source"])
        return {
            "meta": meta,
            "model": model,
            "raw_json": raw_text,
            "validation": validation,
            "editable": bool(meta["editable"]),
            "last_seeds": self.last_seeds.get(plan_id),
        }

    def validate_plan(self, plan: Dict[str, Any], source: str = "plan") -> Dict[str, Any]:
        if not isinstance(plan, dict):
            return {"ok": False, "errors": ["Plano deve ser um objeto JSON."], "warnings": []}
        if source == "world":
            errors = []
            if not plan.get("id"):
                errors.append("world: id obrigatório")
            return {"ok": not errors, "errors": errors, "warnings": ["Plano de mundo: validação completa via campaign_audit.py."]}
        try:
            _ensure_server_tools_on_path(self.repo)
            import area_plan_core as C  # type: ignore
            issues = C.validate(plan)
            errors = [str(i) for i in issues if str(getattr(i, "level", "")).upper() == "ERROR"]
            warnings = [str(i) for i in issues if str(getattr(i, "level", "")).upper() != "ERROR"]
            return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}
        except Exception as exc:
            return {"ok": False, "errors": [f"Falha ao validar plano: {exc}"], "warnings": []}

    def diff_plan(self, plan_id: str, plan: Dict[str, Any]) -> Dict[str, Any]:
        fp = self._resolve_plan(plan_id)
        before = fp.read_text(encoding="utf-8")
        after = _format_plan_json(plan)
        diff_lines = list(
            difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                fromfile=f"a/{self.plan_meta[plan_id]['rel_path']}",
                tofile=f"b/{self.plan_meta[plan_id]['rel_path']}",
            )
        )
        return {
            "id": plan_id,
            "changed": before != after,
            "diff": "".join(diff_lines),
            "validation": self.validate_plan(plan, source=self.plan_meta[plan_id]["source"]),
        }

    def save_plan(self, plan_id: str, plan: Dict[str, Any]) -> Dict[str, Any]:
        meta = self.plan_meta.get(plan_id)
        if not meta or not meta["editable"]:
            raise ValueError("Plano somente leitura.")
        fp = self._resolve_plan(plan_id)
        val = self.validate_plan(plan, source=meta["source"])
        if not val["ok"]:
            raise ValueError("Plano inválido: " + "; ".join(val["errors"][:3]))
        before = fp.read_text(encoding="utf-8")
        after = _format_plan_json(plan)
        bdir = self.cfg.backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        bak_name = f"map_{plan_id}_{int(time.time())}.json.bak"
        bak_path = bdir / bak_name
        bak_path.write_text(before, encoding="utf-8")
        _atomic_write_text(fp, after)
        undo_entry = {
            "kind": "map_plan",
            "id": plan_id,
            "path": str(fp),
            "backup_path": str(bak_path),
            "created": False,
        }
        self.reload()
        return {
            "ok": True,
            "id": plan_id,
            "rel_path": meta["rel_path"],
            "backup": bak_name,
            "validation": val,
            "undo_entry": undo_entry,
        }

    def create_plan(self, new_id: str, source_id: str = "") -> Dict[str, Any]:
        slug = (new_id or "").strip().lower()
        if not SLUG_RE.match(slug):
            raise ValueError("ID inválido: use ^[a-z][a-z0-9_]{1,39}$.")
        if slug in self.known_plans:
            raise ValueError(f"Plano já existe: {slug}")
        target = ensure_under(self.areaplan_root / "plans" / f"{slug}.json", self.areaplan_root / "plans")
        if target.exists():
            raise ValueError(f"Arquivo já existe: {target.name}")
        if source_id and source_id in self.known_plans:
            data = copy.deepcopy(json.loads(self._resolve_plan(source_id).read_text(encoding="utf-8")))
            data["id"] = slug
            data["name"] = slug.replace("_", " ").title()
        else:
            data = {
                "schema": "chaos-area-plan/1",
                "id": slug,
                "name": slug.replace("_", " ").title(),
                "biome": "crypt",
                "size": [96, 80],
                "floors": 1,
                "level": [200, 300],
                "seed": 12345,
                "repair_reach": True,
                "decoration": "normal",
                "light": "normal",
                "zones": [
                    {"id": "entry_hall", "floor": 1, "size": "small", "place": "west", "pz": True},
                    {"id": "main_room", "floor": 1, "size": "medium", "place": "center", "shape": "room"},
                ],
                "paths": [{"from": "entry_hall", "to": "main_room", "width": 3}],
                "entry": {"zone": "entry_hall"},
                "spawns": [],
            }
        _atomic_write_text(target, _format_plan_json(data))
        undo_entry = {
            "kind": "map_plan",
            "id": slug,
            "path": str(target),
            "created": True,
        }
        self.reload()
        return {"ok": True, "id": slug, "undo_entry": undo_entry, "plan": self.get_plan(slug)}

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        target = ensure_under(Path(str(entry.get("path") or "")), self.areaplan_root)
        if entry.get("created"):
            if target.exists():
                target.unlink()
        else:
            bak = ensure_under(Path(str(entry.get("backup_path") or "")), self.cfg.backups_dir())
            if not bak.is_file():
                raise ValueError("Backup de mapa não encontrado.")
            _atomic_write_text(target, bak.read_text(encoding="utf-8"))
        self.reload()
        return {"ok": True, "kind": "map_plan", "id": entry.get("id")}

    def _build_preview_payload(self, plan: Dict[str, Any], res: Dict[str, Any]) -> Dict[str, Any]:
        ox, oy, oz = res["origin"]
        w, h = int(plan.get("size", [96, 80])[0]), int(plan.get("size", [96, 80])[1])
        floors_n = int(plan.get("floors") or 1)
        walk_set = set(res.get("walk") or ())
        pz_set = set(res.get("pz") or ())
        plateau_set: Set[Tuple[int, int, int]] = set()
        for pl in res.get("plateaus") or []:
            if isinstance(pl, (list, tuple)) and len(pl) == 3:
                plateau_set.add((int(pl[0]), int(pl[1]), int(pl[2])))
            elif isinstance(pl, dict):
                for cell in pl.get("cells") or []:
                    if len(cell) == 3:
                        plateau_set.add((int(cell[0]), int(cell[1]), int(cell[2])))

        tp_set: Set[Tuple[int, int, int]] = set()
        arr = res.get("arrival")
        if isinstance(arr, (list, tuple)) and len(arr) == 3:
            tp_set.add((int(arr[0]), int(arr[1]), int(arr[2])))
        ex = res.get("exit")
        if isinstance(ex, dict) and isinstance(ex.get("at"), (list, tuple)) and len(ex["at"]) == 3:
            tp_set.add((int(ex["at"][0]), int(ex["at"][1]), int(ex["at"][2])))
        for tp in res.get("teleports") or []:
            if isinstance(tp, dict) and isinstance(tp.get("at"), (list, tuple)) and len(tp["at"]) == 3:
                tp_set.add((int(tp["at"][0]), int(tp["at"][1]), int(tp["at"][2])))

        tiles = res.get("tiles") or {}
        biome_hint = str(plan.get("biome") or "")
        floors_out: List[Dict[str, Any]] = []
        for f in range(floors_n):
            z = oz + f
            rows: List[str] = []
            for dy in range(h):
                wy = oy + dy
                chars: List[str] = []
                for dx in range(w):
                    wx = ox + dx
                    pos = (wx, wy, z)
                    tile = tiles.get(pos)
                    if tile is None:
                        chars.append("0")
                    else:
                        chars.append(_pick_cell_code(pos, tile, walk_set, pz_set, plateau_set, tp_set, biome_hint))
                rows.append("".join(chars))
            markers: List[Dict[str, Any]] = []
            if isinstance(arr, (list, tuple)) and len(arr) == 3 and int(arr[2]) == z:
                markers.append({"kind": "entry", "label": "Entrada", "x": int(arr[0]) - ox, "y": int(arr[1]) - oy})
            if isinstance(ex, dict) and isinstance(ex.get("at"), (list, tuple)) and len(ex["at"]) == 3 and int(ex["at"][2]) == z:
                markers.append({"kind": "exit", "label": "Saída", "x": int(ex["at"][0]) - ox, "y": int(ex["at"][1]) - oy})
            boss = res.get("boss")
            if isinstance(boss, dict) and int(boss.get("z", -1)) == z:
                markers.append({"kind": "boss", "label": str(boss.get("monster") or "Boss"), "x": int(boss["x"]) - ox, "y": int(boss["y"]) - oy})
            for ch in res.get("chests") or []:
                at = ch.get("at") if isinstance(ch, dict) else None
                if isinstance(at, (list, tuple)) and len(at) == 3 and int(at[2]) == z:
                    markers.append({"kind": "chest", "label": str(ch.get("quest") or "Baú"), "x": int(at[0]) - ox, "y": int(at[1]) - oy})
            for npc in res.get("npcs") or []:
                if isinstance(npc, dict) and int(npc.get("z", -1)) == z:
                    markers.append({"kind": "npc", "label": str(npc.get("name") or "NPC"), "x": int(npc["x"]) - ox, "y": int(npc["y"]) - oy})
            for sp in (res.get("spawns") or [])[:120]:
                if isinstance(sp, dict) and int(sp.get("z", -1)) == z:
                    markers.append({"kind": "spawn", "label": str(sp.get("monster") or "Spawn"), "x": int(sp["x"]) - ox, "y": int(sp["y"]) - oy})
            floors_out.append({
                "floor": f + 1,
                "z": z,
                "w": w,
                "h": h,
                "rows": rows,
                "markers": markers,
            })

        _ensure_server_tools_on_path(self.repo)
        import area_plan_rank as R  # type: ignore
        parts = R.score_parts(plan, res, look=False)
        total_score = round(max(0.0, 100.0 - sum(float(v) for v in parts.values())), 2)
        qa_rows = [{"level": str(lv), "message": str(msg)} for lv, msg in (res.get("qa") or [])]

        return {
            "id": str(plan.get("id") or ""),
            "name": str(plan.get("name") or ""),
            "biome": biome_hint,
            "biome_color": BIOME_FLOOR_COLORS.get(biome_hint, "#6f624e"),
            "seed": (res.get("manifest") or {}).get("seed") or plan.get("seed"),
            "origin": {"x": ox, "y": oy, "z": oz},
            "floors": floors_out,
            "stats": res.get("stats") or {},
            "reach": res.get("reach") or {},
            "qa": qa_rows,
            "score": total_score,
            "score_parts": parts,
            "palette": CELL_PALETTE,
        }

    def preview_plan(
        self,
        plan_id: str,
        seed_override: Optional[int] = None,
        plan_override: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        meta = self.plan_meta.get(plan_id)
        if not meta or meta["source"] == "world":
            raise ValueError("Prévia disponível apenas para planos de área (plan/example).")
        plan = copy.deepcopy(plan_override if isinstance(plan_override, dict) else json.loads(self._resolve_plan(plan_id).read_text(encoding="utf-8")))
        if seed_override is not None:
            plan["seed"] = max(1, min(2000000000, int(seed_override)))
        _ensure_server_tools_on_path(self.repo)
        import area_plan_compile as PC  # type: ignore
        with COMPILE_LOCK:
            res = PC.compile_plan(plan)
        return self._build_preview_payload(plan, res)

    def rank_seeds(
        self,
        plan_id: str,
        n: int = 8,
        progress_cb: Optional[Callable[[int, str], None]] = None,
    ) -> Dict[str, Any]:
        meta = self.plan_meta.get(plan_id)
        if not meta or meta["source"] == "world":
            raise ValueError("Ranking de seeds disponível apenas para planos de área.")
        plan_base = json.loads(self._resolve_plan(plan_id).read_text(encoding="utf-8"))
        count = max(1, min(8, int(n)))
        _ensure_server_tools_on_path(self.repo)
        import area_plan_compile as PC  # type: ignore
        import area_plan_rank as R  # type: ignore
        base_seed = int(plan_base.get("seed") or 12345)
        cards: List[Dict[str, Any]] = []
        for k in range(1, count + 1):
            seed = int(R.seed_of(base_seed, k))
            p_copy = copy.deepcopy(plan_base)
            p_copy["seed"] = seed
            if progress_cb:
                progress_cb(int((k - 1) * 100 / count), f"Compilando seed {k}/{count} ({seed})")
            try:
                with COMPILE_LOCK:
                    res = PC.compile_plan(p_copy)
                prev = self._build_preview_payload(p_copy, res)
                f1 = prev["floors"][0] if prev["floors"] else {"rows": []}
                tw, th, trows = _downsample_grid(f1.get("rows") or [], max_dim=48)
                st = prev["stats"]
                cards.append({
                    "k": k,
                    "seed": seed,
                    "score": prev["score"],
                    "score_parts": prev["score_parts"],
                    "walkable": int(st.get("walkable") or 0),
                    "monsters": int(st.get("monsters") or 0),
                    "qa_errors": sum(1 for q in prev["qa"] if q["level"] == "ERROR"),
                    "qa_warns": sum(1 for q in prev["qa"] if q["level"] == "WARN"),
                    "thumb_w": tw,
                    "thumb_h": th,
                    "thumb_rows": trows,
                    "biome_color": prev["biome_color"],
                })
            except Exception as exc:
                cards.append({
                    "k": k,
                    "seed": seed,
                    "score": 0.0,
                    "score_parts": {},
                    "error": str(exc),
                    "walkable": 0,
                    "monsters": 0,
                    "thumb_w": 0,
                    "thumb_h": 0,
                    "thumb_rows": [],
                })
        cards.sort(key=lambda c: (-float(c.get("score") or 0.0), int(c["k"])))
        if progress_cb:
            progress_cb(100, f"{len(cards)} seeds avaliadas.")
        payload = {"id": plan_id, "count": len(cards), "cards": cards}
        self.last_seeds[plan_id] = payload
        return payload

    def compile_to_out(
        self,
        plan_id: str,
        seed_override: Optional[int] = None,
        progress_cb: Optional[Callable[[int, str], None]] = None,
    ) -> Dict[str, Any]:
        meta = self.plan_meta.get(plan_id)
        if not meta or meta["source"] == "world":
            raise ValueError("Compile disponível apenas para planos de área.")
        if not SLUG_RE.match(meta["plan_id"]):
            raise ValueError("ID de plano inválido para saída.")
        plan = copy.deepcopy(json.loads(self._resolve_plan(plan_id).read_text(encoding="utf-8")))
        if seed_override is not None:
            plan["seed"] = max(1, min(2000000000, int(seed_override)))
        if progress_cb:
            progress_cb(20, f"Compilando {plan_id}...")
        _ensure_server_tools_on_path(self.repo)
        import area_plan_compile as PC  # type: ignore
        with COMPILE_LOCK:
            res = PC.compile_plan(plan)

        out_root = ensure_under(self.cfg.out_dir() / "maps" / meta["plan_id"], self.cfg.out_dir())
        out_root.mkdir(parents=True, exist_ok=True)
        otbm_path = ensure_under(out_root / f"{meta['plan_id']}.otbm", out_root)
        spawn_path = ensure_under(out_root / f"{meta['plan_id']}-spawn.xml", out_root)
        json_path = ensure_under(out_root / f"{meta['plan_id']}.json", out_root)
        otbm_bytes = res.get("otbm")
        if isinstance(otbm_bytes, (bytes, bytearray)):
            otbm_path.write_bytes(bytes(otbm_bytes))
        spawn_xml = res.get("spawn_xml")
        if isinstance(spawn_xml, str):
            _atomic_write_text(spawn_path, spawn_xml)
        manifest = res.get("manifest") or {}
        _atomic_write_text(json_path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")

        pickup_report = {"pickupable_ignored": 0, "tiles": 0, "crops_est": 0}
        if otbm_path.is_file():
            if progress_cb:
                progress_cb(75, "Auditando itens pegáveis no .otbm gerado...")
            pickup_report = map_png_learn.inspect_otbm_pickupable(otbm_path, self._pickupable_ids())

        if progress_cb:
            progress_cb(100, "Compilação concluída.")
        return {
            "id": plan_id,
            "out_dir": str(out_root.relative_to(self.cfg.resolved_repo_dir())) if str(out_root).startswith(str(self.cfg.resolved_repo_dir())) else str(out_root),
            "files": [otbm_path.name, spawn_path.name, json_path.name],
            "stats": res.get("stats") or {},
            "pickupable_report": pickup_report,
            "qa": [{"level": str(lv), "message": str(msg)} for lv, msg in (res.get("qa") or [])],
        }

    def learn_style_library(
        self,
        sqm_px: int = 32,
        include_main_map: bool = False,
        progress_cb: Optional[Callable[[int, str], None]] = None,
    ) -> Dict[str, Any]:
        if not (8 <= int(sqm_px) <= 128):
            raise ValueError("sqm_px deve estar entre 8 e 128.")
        cache = self._load_cache()
        files_cache: Dict[str, Any] = cache.get("files") if isinstance(cache.get("files"), dict) else {}
        pickup_ids = self._pickupable_ids()
        candidates: List[Tuple[Path, str, str]] = [
            (fp, cat, kind) for fp, cat, kind, _origin, _rel in self._iter_external_style_files()
        ]
        live_keys = {str(fp) for fp, _cat, _kind in candidates}
        files_cache = {k: v for k, v in files_cache.items() if k in live_keys}

        learned = 0
        reused = 0
        errors: List[str] = []
        results: List[Dict[str, Any]] = []
        total = max(1, len(candidates))
        for idx, (fp, cat, kind) in enumerate(candidates, 1):
            if progress_cb:
                progress_cb(int((idx - 1) * 100 / total), f"Analisando {fp.name} ({idx}/{len(candidates)})")
            key = str(fp)
            try:
                sha = map_png_learn._sha256_file(fp)
                prev = files_cache.get(key)
                if isinstance(prev, dict) and prev.get("sha256") == sha and (kind == "otbm" or prev.get("sqm_px") == int(sqm_px)):
                    prev["category"] = cat
                    results.append(prev)
                    reused += 1
                    continue
                if kind == "otbm":
                    rec = map_png_learn.inspect_otbm_pickupable(fp, pickup_ids)
                else:
                    rec = map_png_learn.learn_image(fp, sqm_px=int(sqm_px))
                rec["category"] = cat
                files_cache[key] = rec
                results.append(rec)
                learned += 1
            except Exception as exc:
                errors.append(f"{fp.name}: {exc}")

        png_agg = map_png_learn.aggregate_png_profiles(results)
        pal_totals: Dict[str, float] = {}
        for r in results:
            for sw in (r.get("palette_top") or []):
                hx = str(sw.get("hex") or "")
                if hx:
                    pal_totals[hx] = pal_totals.get(hx, 0.0) + float(sw.get("share") or 0.0)
        pal_sum = sum(pal_totals.values()) or 1.0
        palette_top = [
            {"hex": hx, "share": round(val / pal_sum, 4)}
            for hx, val in sorted(pal_totals.items(), key=lambda kv: -kv[1])[:8]
        ]

        cache["files"] = files_cache
        cache["updated_at"] = int(time.time())
        cache["include_main_map"] = bool(include_main_map)
        cache["sqm_px"] = int(sqm_px)
        cache["png_aggregate"] = png_agg
        cache["palette_top"] = palette_top
        self._save_cache(cache)
        self._refresh_style_sources(cache)

        if progress_cb:
            progress_cb(100, f"Biblioteca concluída: {learned} novos, {reused} em cache.")
        return {
            "learned": learned,
            "reused": reused,
            "errors": errors,
            "total_sources": len(self.style_sources),
            "png_aggregate": png_agg,
            "palette_top": palette_top,
            "style_sources": self.style_sources,
        }
