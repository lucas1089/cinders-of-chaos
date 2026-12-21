"""Sprite Studio & Pair Browser store for Cinders Forge Phase 6.

Implements docs/FORGE.md §§3.8 and 3.8.1:
  - Pre-indexed OWN_ART catalog from client/tools/sprites/art_import/
    (class_redraw, banana_monsters, drive_redraw, campaign_bosses,
    apex_monsters, autosprite, nb3_tests/ember_cultist_full/final).
    Explicitly flags ghoulshaman as excluded from quality references.
  - Persistent local catalog state in tools/forge/data/catalog.json (gitignored)
    with approval status, custom categories, rename, archive, sprite_gate cache,
    and iterative refinement history (with .bak backup and undo).
  - Pure-stdlib RGBA frame extraction, 4 dominant swatches, #FF00FF leak counter,
    and bottom-foot anchor detection cached in sprites_meta.cache.json.
  - One-click exporters: .obd, csv_row, sheet_full, sheet_small (256x192),
    staircase PNG, GIF (Pillow optional), MP4 (ffmpeg optional), preset JSON,
    metadata JSON, and standalone offline HTML presentation.
  - Red-pen annotation PNG storage and safe OWN_ART-locked refinement queue.
  - Read-only Pair (.dat/.spr) browser, build_pair*.py inventory, and facing.csv.
"""
from __future__ import annotations

import base64
import csv
import html as html_lib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import obd_export
from .config import ForgeConfig, ensure_under

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,63}$")
CAT_RE = re.compile(r"^[\w\s\-/À-ÿ]{1,32}$")
DIRS = ("N", "E", "S", "W")
DIR_NAMES = {"N": "north", "E": "east", "S": "south", "W": "west"}
COL_MAP_CLASS_REDRAW = {"N": 0, "E": 1, "S": 2, "W": 3}

DEFAULT_CATEGORIES = ["classes", "monstros", "chefes", "nb3", "struct_refs"]
GOLDEN_REFS = {"crimsonlich", "plaguemedic"}
EXCLUDED_REFS = {"ghoulshaman"}

EXPORT_KINDS: Dict[str, Tuple[str, str]] = {
    "obd": ("{slug}.obd", "application/octet-stream"),
    "csv_row": ("{slug}_import.csv", "text/csv; charset=utf-8"),
    "sheet_full": ("{slug}_sheet_full.png", "image/png"),
    "sheet_small": ("{slug}_sheet_256x192.png", "image/png"),
    "staircase": ("{slug}_escadinha.png", "image/png"),
    "gif": ("{slug}_preview.gif", "image/gif"),
    "mp4": ("{slug}_preview.mp4", "video/mp4"),
    "preset": ("{slug}_preset.json", "application/json; charset=utf-8"),
    "metadata": ("{slug}_metadata.json", "application/json; charset=utf-8"),
    "html": ("{slug}_presentation.html", "text/html; charset=utf-8"),
}

EXECUTORS: List[Dict[str, str]] = [
    {"id": "nb3_oblique", "label": "NB3 Oblíquo (cinders_oblique_64)"},
    {"id": "gemini_redraw", "label": "Gemini Redraw (2 passadas §3.8.1)"},
    {"id": "gemini_struct", "label": "Ref. estrutural (§3.8.2 — struct_refs)"},
    {"id": "code_fix", "label": "Pós-processamento (craft_fix / pixel_grid / idle)"},
    {"id": "sprite_gate", "label": "Revalidação sprite_gate.py"},
    {"id": "human", "label": "Artista / revisão manual"},
]

REFINEMENT_SHORTCUTS: List[Dict[str, str]] = [
    {"id": "hair_silhouette", "group": "geral", "label": "Cabelo / silhueta"},
    {"id": "face_eyes", "group": "geral", "label": "Rosto / olhos / acessório"},
    {"id": "shading_folds", "group": "geral", "label": "Sombreamento / dobras"},
    {"id": "arms_posture", "group": "geral", "label": "Braços / postura"},
    {"id": "outfit_seams", "group": "geral", "label": "Roupa / cores / costuras"},
    {"id": "anim_stand_walk", "group": "geral", "label": "Animação Stand / Walk"},
    {"id": "stray_pixels", "group": "geral", "label": "Remover pixels soltos"},
    {"id": "cinders_lean", "group": "cinders", "label": "Corrigir inclinação oblíqua 14–22 px"},
    {"id": "cinders_clip", "group": "cinders", "label": "Corrigir recorte na borda"},
    {"id": "cinders_weapon_lock", "group": "cinders", "label": "Travar arma nos 8 quadros"},
    {"id": "cinders_rim_light", "group": "cinders", "label": "Escurecer contorno + luz topo-esquerda"},
    {"id": "cinders_facing_fix", "group": "cinders", "label": "Corrigir direção do rosto (§3.8.1)"},
    {"id": "cinders_north_back", "group": "cinders", "label": "Limpar costas do Norte sem olhos"},
]


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".forge_tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".forge_tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _analyze_rgba(w: int, h: int, rgba: bytes) -> Tuple[List[str], int, List[int]]:
    """Return (4 dominant opaque hex swatches, #FF00FF leak count, [anchor_x, anchor_y])."""
    counts: Counter[str] = Counter()
    magenta = 0
    max_x = -1
    max_y = -1
    for y in range(h):
        row_off = y * w * 4
        for x in range(w):
            i = row_off + x * 4
            a = rgba[i + 3]
            if a == 0:
                continue
            r, g, b = rgba[i], rgba[i + 1], rgba[i + 2]
            if r >= 248 and g <= 8 and b >= 248:
                magenta += 1
                continue
            if x > max_x:
                max_x = x
            if y > max_y:
                max_y = y
            if a >= 128:
                qr = min(240, (r // 16) * 16)
                qg = min(240, (g // 16) * 16)
                qb = min(240, (b // 16) * 16)
                counts[f"#{qr:02x}{qg:02x}{qb:02x}"] += 1
    swatches = [hx for hx, _ in counts.most_common(4)]
    while len(swatches) < 4:
        swatches.append("#1d1916")
    anchor = [max(0, max_x), max(0, max_y)] if max_x >= 0 else [w - 1, h - 1]
    return swatches, magenta, anchor


def _pad_to_square_rgba(w: int, h: int, rgba: bytes, cell: int) -> bytes:
    """Center horizontally and bottom-align a rectangular RGBA frame inside a square cell."""
    buf = bytearray(cell * cell * 4)
    dx = max(0, (cell - w) // 2)
    dy = max(0, cell - h)
    obd_export.blit_rgba(cell, cell, buf, w, h, rgba, dx, dy)
    return bytes(buf)


class SpriteStudioStore:
    def __init__(
        self,
        cfg: ForgeConfig,
        sprite_provider: Any = None,
        items_index: Any = None,
        closed_lists: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.cfg = cfg
        self.repo = cfg.resolved_repo_dir()
        self.art_root = (self.repo / "client" / "tools" / "sprites" / "art_import").resolve()
        self.sprites_tools = (self.repo / "client" / "tools" / "sprites").resolve()
        self.sprite_provider = sprite_provider
        self.items_index = items_index
        self.closed_lists = closed_lists or {}
        self.known_sprites: Dict[str, Dict[str, Any]] = {}
        self._meta_cache: Dict[str, Dict[str, Any]] = {}
        self._png_cache: Dict[Tuple[str, str, str, int], bytes] = {}
        self._decoded_cache: Dict[str, Dict[str, Any]] = {}
        self._facing_rows: List[Dict[str, str]] = []
        self._build_pair_scripts: List[str] = []
        self.reload()

    def _catalog_path(self) -> Path:
        return ensure_under(self.cfg.data_dir() / "catalog.json", self.cfg.data_dir())

    def _meta_cache_path(self) -> Path:
        return ensure_under(self.cfg.data_dir() / "sprites_meta.cache.json", self.cfg.data_dir())

    def _load_catalog(self) -> Dict[str, Any]:
        p = self._catalog_path()
        if not p.is_file():
            return {"categories": list(DEFAULT_CATEGORIES), "items": {}}
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return {"categories": list(DEFAULT_CATEGORIES), "items": {}}
            data.setdefault("categories", list(DEFAULT_CATEGORIES))
            data.setdefault("items", {})
            return data
        except (OSError, json.JSONDecodeError):
            return {"categories": list(DEFAULT_CATEGORIES), "items": {}}

    def _save_catalog(self, cat: Dict[str, Any]) -> Dict[str, Any]:
        p = self._catalog_path()
        existed = p.is_file()
        bak_path = ""
        if existed:
            bdir = self.cfg.backups_dir()
            bdir.mkdir(parents=True, exist_ok=True)
            bp = bdir / f"sprite_catalog_{int(time.time() * 1000)}.json.bak"
            bp.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
            bak_path = str(bp)
        _atomic_write_text(p, json.dumps(cat, indent=2, ensure_ascii=False) + "\n")
        return {
            "kind": "sprite_catalog",
            "path": str(p),
            "existed": existed,
            "backup_path": bak_path,
        }

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        p = self._catalog_path()
        if not entry.get("existed"):
            if p.exists():
                p.unlink()
        else:
            bp = ensure_under(Path(str(entry.get("backup_path") or "")), self.cfg.backups_dir())
            if not bp.is_file():
                raise ValueError("Backup do catálogo de sprites não encontrado.")
            _atomic_write_text(p, bp.read_text(encoding="utf-8"))
        return {"ok": True, "kind": "sprite_catalog", "name": "catalog.json"}

    def _load_meta_cache(self) -> Dict[str, Dict[str, Any]]:
        p = self._meta_cache_path()
        if not p.is_file():
            return {}
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_meta_cache(self) -> None:
        try:
            _atomic_write_text(self._meta_cache_path(), json.dumps(self._meta_cache, indent=2, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def _read_csv_names(self, csv_path: Path, key_col: str = "key") -> Dict[str, Dict[str, str]]:
        out: Dict[str, Dict[str, str]] = {}
        if not csv_path.is_file():
            return out
        try:
            with csv_path.open(newline="", encoding="utf-8", errors="ignore") as f:
                for row in csv.DictReader(f):
                    k = (row.get(key_col) or "").strip()
                    if k:
                        out[k] = dict(row)
        except OSError:
            pass
        return out

    def reload(self) -> None:
        self.repo = self.cfg.resolved_repo_dir()
        self.art_root = (self.repo / "client" / "tools" / "sprites" / "art_import").resolve()
        self.sprites_tools = (self.repo / "client" / "tools" / "sprites").resolve()
        self.known_sprites = {}
        self._png_cache.clear()
        self._decoded_cache.clear()
        self._meta_cache = self._load_meta_cache()

        cr_meta = self._read_csv_names(self.art_root / "class_redraw.csv")
        bm_meta = self._read_csv_names(self.art_root / "banana_monsters.csv")
        cb_meta = self._read_csv_names(self.art_root / "campaign_bosses.csv")

        def _register(
            slug: str,
            path: Path,
            fmt: str,
            category: str,
            base: str,
            display_name: str,
            csv_row: Optional[Dict[str, str]] = None,
            golden: bool = False,
            approved_method: bool = False,
        ) -> None:
            if not SLUG_RE.match(slug):
                return
            try:
                resolved = ensure_under(path, self.art_root)
            except ValueError:
                return
            rel = str(resolved.relative_to(self.repo))
            self.known_sprites[slug] = {
                "slug": slug,
                "name": display_name,
                "path": str(resolved),
                "rel_path": rel,
                "format": fmt,
                "category": category,
                "base": base,
                "golden_ref": golden,
                "approved_method_ref": approved_method,
                "excluded_from_rule": slug in EXCLUDED_REFS,
                "look_id": (csv_row or {}).get("looks") or (csv_row or {}).get("new") or "",
                "prompt": (csv_row or {}).get("prompt") or "",
                "tiles": (csv_row or {}).get("tiles") or ("2x2" if fmt == "class_redraw" else ""),
            }

        # 1. class_redraw/*.png (official golden reference group)
        cr_dir = self.art_root / "class_redraw"
        if cr_dir.is_dir():
            for fp in sorted(cr_dir.glob("*.png")):
                k = fp.stem
                meta = cr_meta.get(k) or {}
                _register(
                    k, fp, "class_redraw", "classes", "class_redraw",
                    meta.get("name") or k.replace("_", " ").title(),
                    csv_row=meta, golden=True,
                )

        # 2. banana_monsters/*/
        bm_dir = self.art_root / "banana_monsters"
        if bm_dir.is_dir():
            for dp in sorted(bm_dir.iterdir()):
                if dp.is_dir() and (dp / "walk").is_dir():
                    k = dp.name
                    _register(
                        k, dp, "dir", "monstros", "banana_monsters",
                        k.replace("_", " ").title(),
                        csv_row=bm_meta.get(k), golden=(k in GOLDEN_REFS),
                    )

        # 3. drive_redraw/*/
        dr_dir = self.art_root / "drive_redraw"
        if dr_dir.is_dir():
            for dp in sorted(dr_dir.iterdir()):
                if dp.is_dir() and (dp / "walk").is_dir():
                    k = dp.name
                    slug = k if k not in self.known_sprites else f"drv_{k}"
                    _register(
                        slug, dp, "dir", "monstros", "drive_redraw",
                        k.replace("_", " ").title(),
                        golden=(k in GOLDEN_REFS),
                    )

        # 4. campaign_bosses/*/
        cb_dir = self.art_root / "campaign_bosses"
        if cb_dir.is_dir():
            for dp in sorted(cb_dir.iterdir()):
                if dp.is_dir() and (dp / "walk").is_dir():
                    k = dp.name
                    _register(
                        k, dp, "dir", "chefes", "campaign_bosses",
                        k.replace("_", " ").title(),
                        csv_row=cb_meta.get(k),
                    )

        # 5. apex_monsters/*/
        ap_dir = self.art_root / "apex_monsters"
        if ap_dir.is_dir():
            for dp in sorted(ap_dir.iterdir()):
                if dp.is_dir() and (dp / "walk").is_dir():
                    k = dp.name
                    slug = k if k not in self.known_sprites else f"apex_{k}"
                    _register(slug, dp, "dir", "monstros", "apex_monsters", k.replace("_", " ").title())

        # 6. autosprite/*.png
        au_dir = self.art_root / "autosprite"
        if au_dir.is_dir():
            for fp in sorted(au_dir.glob("*.png")):
                k = fp.stem
                slug = k if k not in self.known_sprites else f"auto_{k}"
                _register(slug, fp, "class_redraw", "monstros", "autosprite", k.replace("_", " ").title())

        # 7. Approved §3.8.1 NB3 + PixelLab 2-pass reference
        ec_dir = self.art_root / "nb3_tests" / "ember_cultist_full" / "final"
        if ec_dir.is_dir() and (ec_dir / "walk").is_dir():
            _register(
                "ember_cultist_full", ec_dir, "dir", "nb3", "pixellab_nb3_2pass",
                "Ember Cultist (§3.8.1)", approved_method=True,
            )

        # 8. §3.8.2 structural reference sheets (art_import/struct_refs/*.png)
        sr_dir = self.art_root / "struct_refs"
        if sr_dir.is_dir():
            for fp in sorted(sr_dir.glob("*.png")):
                k = fp.stem
                slug = f"struct_{k}"
                label = "Human Base (§3.8.2)" if k == "human_base" else f"{k.replace('_', ' ').title()} (§3.8.2)"
                _register(
                    slug, fp, "struct_ref", "struct_refs", "struct_refs",
                    label, approved_method=True,
                    csv_row={"tiles": "2x2"},
                )

        # 9. §3.8.2 structural-ref NB3 1-pass result (ember_cultist_struct)
        ecs_sheet = self.art_root / "nb3_tests" / "ember_cultist_struct" / "sheet.png"
        if ecs_sheet.is_file():
            _register(
                "ember_cultist_struct", ecs_sheet, "struct_ref", "nb3", "struct_ref_nb3_1pass",
                "Ember Cultist Struct (§3.8.2)", approved_method=True,
                csv_row={"tiles": "2x2"},
            )

        # Facing CSV & build_pair scripts
        self._facing_rows = []
        fcsv = self.art_root / "facing.csv"
        if fcsv.is_file():
            with fcsv.open(newline="", encoding="utf-8", errors="ignore") as f:
                for row in csv.DictReader(f):
                    self._facing_rows.append({
                        "dir": str(row.get("dir") or ""),
                        "eyes": str(row.get("eyes") or ""),
                        "open": str(row.get("open") or ""),
                    })
        self._build_pair_scripts = sorted(p.name for p in self.sprites_tools.glob("build_pair*.py"))

    def _decode_sprite(self, slug: str) -> Dict[str, Any]:
        if slug in self._decoded_cache:
            return self._decoded_cache[slug]
        info = self.known_sprites.get(slug)
        if not info:
            raise KeyError(f"Unknown sprite slug: {slug}")
        path = Path(info["path"])
        fmt = info["format"]
        stand: Dict[str, bytes] = {}
        walk: Dict[str, List[bytes]] = {}
        idle: Dict[str, List[bytes]] = {}
        cell = 64

        if fmt == "class_redraw":
            w, h, rgba = obd_export.decode_png_rgba(path.read_bytes())
            # 512x576 layout: 8 cols (0..3 = N,E,S,W base; 4..7 = mask) x 9 rows (0 = stand; 1..8 = walk).
            cell = max(1, w // 8) if w >= h // 2 else max(1, w // 4)
            rows = max(1, h // cell)
            for d, col in COL_MAP_CLASS_REDRAW.items():
                stand[d] = obd_export.crop_rgba(w, h, rgba, col * cell, 0, cell, cell)
                walk[d] = [
                    obd_export.crop_rgba(w, h, rgba, col * cell, r * cell, cell, cell)
                    for r in range(1, min(rows, 9))
                ]
                idle[d] = [stand[d]]
        elif fmt == "struct_ref":
            w, h, rgba = obd_export.decode_png_rgba(path.read_bytes())
            # 128x448 layout: 4 cols (N,E,S,W) x 7 rows (32x64 frames; rows 0 and 4 standing).
            cw = max(1, w // 4)
            ch = max(1, h // 7)
            cell = max(cw, ch)
            for d, col in COL_MAP_CLASS_REDRAW.items():
                frames: List[bytes] = []
                for r in range(7):
                    crop = obd_export.crop_rgba(w, h, rgba, col * cw, r * ch, cw, ch)
                    frames.append(_pad_to_square_rgba(cw, ch, crop, cell))
                stand[d] = frames[0]
                idle[d] = [frames[0], frames[4]] if len(frames) >= 5 else [frames[0]]
                walk[d] = frames
        else:
            for d in DIRS:
                dn = DIR_NAMES[d]
                wfiles = sorted((path / "walk" / dn).glob("frame_*.png"))
                wframes: List[bytes] = []
                for wf in wfiles:
                    fw, fh, frgba = obd_export.decode_png_rgba(wf.read_bytes())
                    cell = fw
                    wframes.append(frgba)
                if not wframes:
                    wframes = [bytes(cell * cell * 4)]
                walk[d] = wframes

                sp = path / f"{dn}.png"
                if sp.is_file():
                    sw, _sh, srgba = obd_export.decode_png_rgba(sp.read_bytes())
                    cell = sw
                    stand[d] = srgba
                else:
                    stand[d] = wframes[0]

                ifiles = sorted((path / "idle" / dn).glob("frame_*.png"))
                iframes: List[bytes] = []
                for inf in ifiles:
                    _iw, _ih, irgba = obd_export.decode_png_rgba(inf.read_bytes())
                    iframes.append(irgba)
                idle[d] = iframes if iframes else [stand[d]]

        bundle = {"cell": cell, "stand": stand, "walk": walk, "idle": idle}
        if len(self._decoded_cache) >= 24:
            self._decoded_cache.pop(next(iter(self._decoded_cache)))
        self._decoded_cache[slug] = bundle
        return bundle

    def _get_tech_meta(self, slug: str) -> Dict[str, Any]:
        info = self.known_sprites[slug]
        path = Path(info["path"])
        try:
            mtime = int(path.stat().st_mtime)
        except OSError:
            mtime = 0
        cached = self._meta_cache.get(slug)
        if isinstance(cached, dict) and cached.get("mtime") == mtime:
            return cached

        bundle = self._decode_sprite(slug)
        cell = int(bundle["cell"])
        s_rgba = bundle["stand"]["S"]
        swatches, mag_s, anchor = _analyze_rgba(cell, cell, s_rgba)
        # Count magenta leaks across walk S frames as well.
        mag_total = mag_s
        for wf in bundle["walk"]["S"]:
            _, mc, _ = _analyze_rgba(cell, cell, wf)
            mag_total += mc
        meta = {
            "mtime": mtime,
            "cell": cell,
            "swatches": swatches,
            "magenta_px": mag_total,
            "anchor": anchor,
            "walk_frames": len(bundle["walk"]["S"]),
            "idle_frames": len(bundle["idle"]["S"]),
            "has_idle": len(bundle["idle"]["S"]) > 1,
            "dirs_available": list(DIRS),
        }
        self._meta_cache[slug] = meta
        self._save_meta_cache()
        return meta

    def _merged_item(self, slug: str, cat_data: Dict[str, Any], with_meta: bool = True) -> Dict[str, Any]:
        info = self.known_sprites[slug]
        ov = (cat_data.get("items") or {}).get(slug) or {}
        tech = self._get_tech_meta(slug) if with_meta else self._meta_cache.get(slug) or {
            "cell": 64, "swatches": ["#1d1916"] * 4, "magenta_px": 0, "anchor": [63, 63],
            "walk_frames": 8, "idle_frames": 1, "has_idle": False, "dirs_available": list(DIRS),
        }
        return {
            "slug": slug,
            "name": ov.get("display_name") or info["name"],
            "category": ov.get("category") or info["category"],
            "base": info["base"],
            "format": info["format"],
            "rel_path": info["rel_path"],
            "look_id": info["look_id"],
            "tiles": info["tiles"],
            "golden_ref": info["golden_ref"],
            "approved_method_ref": info["approved_method_ref"],
            "excluded_from_rule": info["excluded_from_rule"],
            "status": ov.get("status") or "pending",
            "archived": bool(ov.get("archived", False)),
            "tags": list(ov.get("tags") or []),
            "gate": ov.get("gate"),
            "revisions": list(ov.get("revisions") or []),
            "cell": tech["cell"],
            "swatches": tech["swatches"],
            "magenta_px": tech["magenta_px"],
            "anchor": tech["anchor"],
            "walk_frames": tech["walk_frames"],
            "idle_frames": tech["idle_frames"],
            "has_idle": tech["has_idle"],
            "has_annotation": (self.cfg.out_dir() / "sprites" / slug / "annotation.png").is_file(),
        }

    def overview(self) -> Dict[str, Any]:
        cat = self._load_catalog()
        counts = {"all": 0, "approved": 0, "rejected": 0, "pending": 0, "archived": 0}
        by_cat: Counter[str] = Counter()
        for slug in self.known_sprites:
            ov = (cat.get("items") or {}).get(slug) or {}
            if ov.get("archived"):
                counts["archived"] += 1
                continue
            counts["all"] += 1
            st = ov.get("status") or "pending"
            counts[st if st in ("approved", "rejected", "pending") else "pending"] += 1
            by_cat[ov.get("category") or self.known_sprites[slug]["category"]] += 1

        categories = list(dict.fromkeys(list(DEFAULT_CATEGORIES) + list(cat.get("categories") or [])))
        pair_st = self.sprite_provider.status() if self.sprite_provider else {"available": False, "reason": "not_configured"}
        return {
            "counts": counts,
            "categories": categories,
            "category_counts": dict(by_cat),
            "executors": EXECUTORS,
            "shortcuts": REFINEMENT_SHORTCUTS,
            "export_kinds": list(EXPORT_KINDS.keys()),
            "pair_status": pair_st,
            "build_pair_scripts": self._build_pair_scripts,
            "facing_rows": self._facing_rows,
            "ffmpeg_available": bool(shutil.which("ffmpeg")),
            "golden_refs": ["class_redraw", "plaguemedic", "crimsonlich"],
            "excluded_refs": ["ghoulshaman"],
        }

    def list_sprites(
        self,
        status: str = "all",
        category: str = "all",
        query: str = "",
        archived: bool = False,
    ) -> Dict[str, Any]:
        cat = self._load_catalog()
        qn = (query or "").strip().lower()
        rows: List[Dict[str, Any]] = []
        counts = {"all": 0, "approved": 0, "rejected": 0, "pending": 0}
        for slug in sorted(self.known_sprites):
            item = self._merged_item(slug, cat, with_meta=False)
            if archived != item["archived"]:
                continue
            counts["all"] += 1
            counts[item["status"] if item["status"] in ("approved", "rejected", "pending") else "pending"] += 1
            if status != "all" and item["status"] != status:
                continue
            if category != "all" and item["category"] != category:
                continue
            if qn:
                hay = f"{slug} {item['name']} {item['category']} {item['base']} {' '.join(item['tags'])}".lower()
                if qn not in hay:
                    continue
            rows.append(item)
        # Prioritize golden references & approved method ref at top.
        rows.sort(key=lambda r: (
            0 if r["approved_method_ref"] else (1 if r["slug"] in ("necromancer_m", "crimsonlich", "plaguemedic") else 2),
            r["category"],
            r["name"].lower(),
        ))
        return {"items": rows, "total": len(rows), "counts": counts}

    def detail(self, slug: str) -> Dict[str, Any]:
        if slug not in self.known_sprites:
            raise KeyError(f"Unknown sprite slug: {slug}")
        cat = self._load_catalog()
        item = self._merged_item(slug, cat, with_meta=True)
        info = self.known_sprites[slug]
        item["prompt"] = info["prompt"]
        item["csv_row_preview"] = self._make_csv_row(slug, item)
        out_dir = self.cfg.out_dir() / "sprites" / slug
        exports = []
        for kind, (pattern, _mime) in EXPORT_KINDS.items():
            fname = pattern.format(slug=slug)
            fp = out_dir / fname
            if fp.is_file():
                exports.append({"kind": kind, "file": fname, "size": fp.stat().st_size})
        item["exports"] = exports
        return item

    def _make_csv_row(self, slug: str, item: Dict[str, Any]) -> str:
        safe_name = item["name"].replace(",", " ")
        return f"{slug},{safe_name},{item['look_id'] or 'NEW'},{item['walk_frames']},100,0,0,0,{item['idle_frames']},0"

    def render_frame_png(self, slug: str, mode: str = "stand", direction: str = "S", frame: int = 0) -> bytes:
        d = direction.upper()
        if d not in DIRS:
            d = "S"
        m = mode.lower()
        if m not in ("stand", "walk", "idle", "sheet", "staircase"):
            m = "stand"
        ckey = (slug, m, d, int(frame))
        hit = self._png_cache.get(ckey)
        if hit is not None:
            return hit

        bundle = self._decode_sprite(slug)
        cell = int(bundle["cell"])
        if m == "sheet":
            # 4 cols (N,E,S,W) x 9 rows (stand + up to 8 walk)
            sw = cell * 4
            sh = cell * 9
            buf = bytearray(sw * sh * 4)
            for ci, dd in enumerate(DIRS):
                obd_export.blit_rgba(sw, sh, buf, cell, cell, bundle["stand"][dd], ci * cell, 0)
                for ri, wf in enumerate(bundle["walk"][dd][:8], 1):
                    obd_export.blit_rgba(sw, sh, buf, cell, cell, wf, ci * cell, ri * cell)
            png = obd_export.encode_png_rgba(sw, sh, bytes(buf))
        elif m == "staircase":
            frames = bundle["walk"][d][:8]
            sw = cell * max(1, len(frames))
            sh = cell
            buf = bytearray(sw * sh * 4)
            for idx, wf in enumerate(frames):
                obd_export.blit_rgba(sw, sh, buf, cell, cell, wf, idx * cell, 0)
            png = obd_export.encode_png_rgba(sw, sh, bytes(buf))
        elif m == "walk":
            frames = bundle["walk"][d]
            png = obd_export.encode_png_rgba(cell, cell, frames[int(frame) % len(frames)])
        elif m == "idle":
            frames = bundle["idle"][d]
            png = obd_export.encode_png_rgba(cell, cell, frames[int(frame) % len(frames)])
        else:
            png = obd_export.encode_png_rgba(cell, cell, bundle["stand"][d])

        if len(self._png_cache) >= 512:
            self._png_cache.pop(next(iter(self._png_cache)))
        self._png_cache[ckey] = png
        return png

    def update_item(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if slug not in self.known_sprites:
            raise KeyError(f"Unknown sprite slug: {slug}")
        cat = self._load_catalog()
        items = cat.setdefault("items", {})
        cur = dict(items.get(slug) or {})
        if "status" in payload:
            st = str(payload["status"])
            if st not in ("pending", "approved", "rejected"):
                raise ValueError(f"Invalid status: {st}")
            cur["status"] = st
        if "display_name" in payload:
            nm = str(payload["display_name"] or "").strip()
            if not nm or len(nm) > 64:
                raise ValueError("Nome inválido (1..64 caracteres).")
            cur["display_name"] = nm
        if "category" in payload:
            cg = str(payload["category"] or "").strip().lower()
            if not CAT_RE.match(cg):
                raise ValueError("Categoria inválida.")
            cur["category"] = cg
            if cg not in cat["categories"]:
                cat["categories"].append(cg)
        if "archived" in payload:
            cur["archived"] = bool(payload["archived"])
        items[slug] = cur
        undo_entry = self._save_catalog(cat)
        return {"ok": True, "item": self._merged_item(slug, cat, with_meta=False), "undo_entry": undo_entry}

    def add_category(self, name: str) -> Dict[str, Any]:
        cg = (name or "").strip().lower()
        if not CAT_RE.match(cg):
            raise ValueError("Nome de categoria inválido.")
        cat = self._load_catalog()
        if cg not in cat["categories"]:
            cat["categories"].append(cg)
        undo_entry = self._save_catalog(cat)
        return {"ok": True, "category": cg, "categories": cat["categories"], "undo_entry": undo_entry}

    def save_annotation(self, slug: str, data_url: str) -> Dict[str, Any]:
        if slug not in self.known_sprites:
            raise KeyError(f"Unknown sprite slug: {slug}")
        raw_url = str(data_url or "")
        prefix = "data:image/png;base64,"
        if not raw_url.startswith(prefix):
            raise ValueError("Esperado data URL PNG em base64.")
        b64 = raw_url[len(prefix):]
        raw = base64.b64decode(b64, validate=True)
        if len(raw) > 2 * 1024 * 1024 or not raw.startswith(obd_export.PNG_SIG):
            raise ValueError("Anotação PNG inválida ou maior que 2 MB.")
        out_dir = ensure_under(self.cfg.out_dir() / "sprites" / slug, self.cfg.out_dir())
        out_dir.mkdir(parents=True, exist_ok=True)
        fp = ensure_under(out_dir / "annotation.png", out_dir)
        _atomic_write_bytes(fp, raw)
        return {"ok": True, "slug": slug, "file": fp.name, "size": len(raw)}

    def export_sprite(self, slug: str, kind: str) -> Dict[str, Any]:
        if slug not in self.known_sprites:
            raise KeyError(f"Unknown sprite slug: {slug}")
        if kind not in EXPORT_KINDS:
            raise ValueError(f"Unknown export kind: {kind}")
        out_dir = ensure_under(self.cfg.out_dir() / "sprites" / slug, self.cfg.out_dir())
        out_dir.mkdir(parents=True, exist_ok=True)
        pattern, mime = EXPORT_KINDS[kind]
        fname = pattern.format(slug=slug)
        fp = ensure_under(out_dir / fname, out_dir)
        item = self.detail(slug)
        bundle = self._decode_sprite(slug)
        cell = int(bundle["cell"])

        if kind == "obd":
            frames_rgba: List[Tuple[int, int, bytes]] = []
            for d in DIRS:
                frames_rgba.append((cell, cell, bundle["stand"][d]))
            wt = max(1, (cell + 31) // 32)
            blob = obd_export.build_obd_v2(wt, wt, 1, 4, 1, 1, frames_rgba, category="outfit")
            _atomic_write_bytes(fp, blob)
            return {"ok": True, "kind": kind, "file": fname, "size": len(blob), "mime": mime, "meta": obd_export.verify_obd_v2(blob)}

        if kind == "csv_row":
            row = "key,name,looks,walk,ms,disp,accent,anim,idle,addons\n" + item["csv_row_preview"] + "\n"
            _atomic_write_text(fp, row)
            return {"ok": True, "kind": kind, "file": fname, "size": len(row.encode("utf-8")), "mime": mime, "text": item["csv_row_preview"]}

        if kind == "sheet_full":
            png = self.render_frame_png(slug, mode="sheet", direction="S", frame=0)
            _atomic_write_bytes(fp, png)
            return {"ok": True, "kind": kind, "file": fname, "size": len(png), "mime": mime}

        if kind == "sheet_small":
            # 256x192 (4 dirs x 3 rows of 64x64)
            sw, sh = 256, 192
            buf = bytearray(sw * sh * 4)
            for ci, d in enumerate(DIRS):
                s_scaled = obd_export.resize_nearest_rgba(cell, cell, bundle["stand"][d], 64, 64)
                w1 = obd_export.resize_nearest_rgba(cell, cell, bundle["walk"][d][0], 64, 64)
                w2 = obd_export.resize_nearest_rgba(cell, cell, bundle["walk"][d][min(3, len(bundle["walk"][d]) - 1)], 64, 64)
                obd_export.blit_rgba(sw, sh, buf, 64, 64, s_scaled, ci * 64, 0)
                obd_export.blit_rgba(sw, sh, buf, 64, 64, w1, ci * 64, 64)
                obd_export.blit_rgba(sw, sh, buf, 64, 64, w2, ci * 64, 128)
            png = obd_export.encode_png_rgba(sw, sh, bytes(buf))
            _atomic_write_bytes(fp, png)
            return {"ok": True, "kind": kind, "file": fname, "size": len(png), "mime": mime}

        if kind == "staircase":
            png = self.render_frame_png(slug, mode="staircase", direction="S", frame=0)
            _atomic_write_bytes(fp, png)
            return {"ok": True, "kind": kind, "file": fname, "size": len(png), "mime": mime}

        if kind == "preset":
            preset = {
                "slug": slug,
                "name": item["name"],
                "base": item["base"],
                "category": item["category"],
                "cell": cell,
                "swatches": item["swatches"],
                "anchor": item["anchor"],
                "executor": "gemini_redraw" if item["approved_method_ref"] else "nb3_oblique",
            }
            txt = json.dumps(preset, indent=2, ensure_ascii=False) + "\n"
            _atomic_write_text(fp, txt)
            return {"ok": True, "kind": kind, "file": fname, "size": len(txt.encode("utf-8")), "mime": mime}

        if kind == "metadata":
            meta = {
                "slug": slug,
                "name": item["name"],
                "rel_path": item["rel_path"],
                "status": item["status"],
                "cell": cell,
                "magenta_px": item["magenta_px"],
                "anchor": item["anchor"],
                "swatches": item["swatches"],
                "gate": item["gate"],
                "revisions": item["revisions"],
            }
            txt = json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
            _atomic_write_text(fp, txt)
            return {"ok": True, "kind": kind, "file": fname, "size": len(txt.encode("utf-8")), "mime": mime}

        if kind == "html":
            imgs_html = []
            for d in DIRS:
                b64 = base64.b64encode(self.render_frame_png(slug, "stand", d, 0)).decode("ascii")
                imgs_html.append(f'<div class="c"><div>{d}</div><img src="data:image/png;base64,{b64}"></div>')
            sheet_b64 = base64.b64encode(self.render_frame_png(slug, "sheet", "S", 0)).decode("ascii")
            sw_html = "".join(f'<span style="display:inline-block;width:20px;height:20px;background:{c};border:1px solid #444"></span>' for c in item["swatches"])
            gate_txt = "PASS" if (item["gate"] and item["gate"].get("pass")) else ("FAIL" if item["gate"] else "Pendente")
            doc = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>{html_lib.escape(item['name'])}</title>
<style>body{{background:#14110f;color:#ece4d8;font-family:sans-serif;padding:24px}}.grid{{display:flex;gap:12px}}.c{{background:#0e0c0a;padding:12px;border:1px solid #2e2823;text-align:center}}img{{image-rendering:pixelated;width:128px;height:128px}}.sh{{width:auto;height:auto;max-width:100%}}</style></head>
<body><h1>{html_lib.escape(item['name'])} ({html_lib.escape(slug)})</h1>
<p>Base: {html_lib.escape(item['base'])} · Gate: {gate_txt} · Magenta: {item['magenta_px']} px · Âncora: ({item['anchor'][0]},{item['anchor'][1]})</p>
<p>{sw_html}</p><div class="grid">{''.join(imgs_html)}</div><h2>Sheet</h2><img class="sh" src="data:image/png;base64,{sheet_b64}"></body></html>"""
            _atomic_write_text(fp, doc)
            return {"ok": True, "kind": kind, "file": fname, "size": len(doc.encode("utf-8")), "mime": mime}

        if kind == "gif":
            try:
                from PIL import Image  # type: ignore
            except ImportError:
                return {"ok": False, "error": "Exportar GIF requer Pillow instalado."}
            imgs = [
                Image.open(io.BytesIO(self.render_frame_png(slug, "walk", "S", i))).convert("RGBA")
                for i in range(max(1, len(bundle["walk"]["S"])))
            ]
            imgs[0].save(fp, format="GIF", save_all=True, append_images=imgs[1:], duration=120, loop=0, disposal=2)
            return {"ok": True, "kind": kind, "file": fname, "size": fp.stat().st_size, "mime": mime}

        if kind == "mp4":
            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                return {"ok": False, "error": "Exportar MP4 requer ffmpeg instalado."}
            with tempfile.TemporaryDirectory(prefix="forge_mp4_") as td:
                tdp = Path(td)
                frames = bundle["walk"]["S"]
                for i in range(max(1, len(frames))):
                    f_rgba = obd_export.resize_nearest_rgba(cell, cell, frames[i], cell * 3, cell * 3)
                    bg = bytearray(cell * 3 * cell * 3 * 4)
                    for px in range(0, len(bg), 4):
                        bg[px], bg[px + 1], bg[px + 2], bg[px + 3] = 28, 25, 22, 255
                    obd_export.blit_rgba(cell * 3, cell * 3, bg, cell * 3, cell * 3, f_rgba, 0, 0)
                    (tdp / f"f_{i:03d}.png").write_bytes(obd_export.encode_png_rgba(cell * 3, cell * 3, bytes(bg)))
                cmd = [
                    ffmpeg, "-y", "-framerate", "8", "-stream_loop", "2",
                    "-i", str(tdp / "f_%03d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(fp),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                if proc.returncode != 0:
                    return {"ok": False, "error": f"ffmpeg falhou: {proc.stderr[-300:]}"}
            return {"ok": True, "kind": kind, "file": fname, "size": fp.stat().st_size, "mime": mime}

        raise ValueError(f"Unsupported export kind: {kind}")

    def read_export_file(self, slug: str, kind: str) -> Tuple[bytes, str, str]:
        if slug not in self.known_sprites:
            raise KeyError(f"Unknown sprite slug: {slug}")
        if kind not in EXPORT_KINDS:
            raise ValueError(f"Unknown export kind: {kind}")
        pattern, mime = EXPORT_KINDS[kind]
        fname = pattern.format(slug=slug)
        out_dir = ensure_under(self.cfg.out_dir() / "sprites" / slug, self.cfg.out_dir())
        fp = ensure_under(out_dir / fname, out_dir)
        if not fp.is_file():
            raise KeyError(f"Export file not found: {fname}")
        return fp.read_bytes(), mime, fname

    def run_sprite_gate(self, slug: str, progress_cb: Optional[Callable[[int, str], None]] = None) -> Dict[str, Any]:
        if slug not in self.known_sprites:
            raise KeyError(f"Unknown sprite slug: {slug}")
        info = self.known_sprites[slug]
        if progress_cb:
            progress_cb(20, f"Executando sprite_gate.py em {slug}...")
        tmp_dir_obj: Optional[tempfile.TemporaryDirectory[str]] = None
        gate_input = info["path"]
        extra_args: List[str] = []
        try:
            if info["format"] == "struct_ref":
                bundle = self._decode_sprite(slug)
                cell = int(bundle["cell"])
                tmp_dir_obj = tempfile.TemporaryDirectory(prefix="forge_gate_sr_")
                troot = Path(tmp_dir_obj.name)
                for d in DIRS:
                    dn = DIR_NAMES[d]
                    wdir = troot / "walk" / dn
                    wdir.mkdir(parents=True, exist_ok=True)
                    for idx, fr in enumerate(bundle["walk"][d]):
                        (wdir / f"frame_{idx:03d}.png").write_bytes(obd_export.encode_png_rgba(cell, cell, fr))
                    idir = troot / "idle" / dn
                    idir.mkdir(parents=True, exist_ok=True)
                    for idx, fr in enumerate(bundle["idle"][d]):
                        (idir / f"frame_{idx:03d}.png").write_bytes(obd_export.encode_png_rgba(cell, cell, fr))
                    (troot / f"{dn}.png").write_bytes(obd_export.encode_png_rgba(cell, cell, bundle["stand"][d]))
                gate_input = str(troot)
                extra_args = ["--kind", "outfit_2"]
            cmd = [
                sys.executable, "-I",
                str(self.sprites_tools / "sprite_gate.py"),
                "--input", gate_input,
                *extra_args,
                "--json",
            ]
            proc = subprocess.run(cmd, cwd=str(self.repo), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
        finally:
            if tmp_dir_obj is not None:
                tmp_dir_obj.cleanup()
        raw_out = (proc.stdout or "").strip()
        try:
            gate = json.loads(raw_out)
        except json.JSONDecodeError:
            gate = {"pass": False, "fails": [proc.stderr.strip() or raw_out or f"exit {proc.returncode}"], "warns": [], "metrics": {}}
        if info["format"] == "struct_ref":
            gate.setdefault("warns", []).append(
                "Referência estrutural §3.8.2: base reta (inclinação 0); a faixa 9–26 px vale para monstros (O728)."
            )
        cat = self._load_catalog()
        cur = dict((cat.get("items") or {}).get(slug) or {})
        cur["gate"] = gate
        cat.setdefault("items", {})[slug] = cur
        self._save_catalog(cat)
        if progress_cb:
            progress_cb(100, f"Gate {slug}: {'PASS' if gate.get('pass') else 'FAIL'}")
        return gate

    def queue_refinement(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if slug not in self.known_sprites:
            raise KeyError(f"Unknown sprite slug: {slug}")
        info = self.known_sprites[slug]
        mode = str(payload.get("mode") or "improve")
        if mode not in ("improve", "variation"):
            raise ValueError("mode deve ser improve ou variation.")
        executor = str(payload.get("executor") or "gemini_redraw")
        valid_exec = {e["id"] for e in EXECUTORS}
        if executor not in valid_exec:
            executor = "human"
        valid_sc = {s["id"] for s in REFINEMENT_SHORTCUTS}
        shortcuts = [str(s) for s in (payload.get("shortcuts") or []) if str(s) in valid_sc]
        note = str(payload.get("note") or "").strip()[:800]
        direction = str(payload.get("direction") or "west").lower()
        if direction not in ("north", "east", "south", "west"):
            direction = "west"

        # Generate safe local command preview strictly against OWN_ART path.
        if executor == "gemini_redraw":
            if "cinders_north_back" in shortcuts:
                cmd_preview = f"python3 -I client/tools/sprites/gemini_redraw.py ref --tight --dir north {info['rel_path']}"
            else:
                cmd_preview = f"python3 -I client/tools/sprites/gemini_redraw.py ref --tight --dir {direction} {info['rel_path']} && check {direction}"
        elif executor == "gemini_struct":
            col_x = {"north": 0, "east": 32, "south": 64, "west": 96}[direction]
            cmd_preview = (
                f"python3 -I client/tools/sprites/gemini_redraw.py ref out_{direction}.png "
                f"client/tools/sprites/art_import/struct_refs/human_base.png@{col_x},0,32,64 "
                f"--tight --dir {direction} && check {direction} --kind outfit_2"
            )
        elif executor == "nb3_oblique":
            cmd_preview = f"python3 -I client/tools/sprites/nb3_craft.py --preset cinders_oblique_64 --ref {info['rel_path']}"
        elif executor == "code_fix":
            cmd_preview = f"python3 -I client/tools/sprites/craft_fix.py {info['rel_path']}"
        elif executor == "sprite_gate":
            cmd_preview = f"python3 -I client/tools/sprites/sprite_gate.py --input {info['rel_path']} --json"
        else:
            cmd_preview = "Revisão manual registrada no histórico."

        rev = {
            "id": uuid.uuid4().hex[:8],
            "ts": int(time.time()),
            "mode": mode,
            "executor": executor,
            "shortcuts": shortcuts,
            "note": note,
            "has_mask": bool(payload.get("has_mask") or (self.cfg.out_dir() / "sprites" / slug / "annotation.png").is_file()),
            "source_lock": "OWN_ART",
            "status": "queued",
            "command": cmd_preview,
        }
        cat = self._load_catalog()
        cur = dict((cat.get("items") or {}).get(slug) or {})
        revs = list(cur.get("revisions") or [])
        revs.insert(0, rev)
        cur["revisions"] = revs[:30]
        cat.setdefault("items", {})[slug] = cur
        undo_entry = self._save_catalog(cat)
        return {"ok": True, "revision": rev, "revisions": cur["revisions"], "undo_entry": undo_entry}

    def pair_browse(self, kind: str = "outfits", query: str = "", page: int = 1, page_size: int = 40) -> Dict[str, Any]:
        k = kind if kind in ("outfits", "items", "effects", "missiles") else "outfits"
        qn = (query or "").strip().lower()
        rows: List[Dict[str, Any]] = []
        if k == "outfits":
            po = self.closed_lists.get("pair_outfits")
            if isinstance(po, list):
                for oid in po:
                    rows.append({"id": int(oid), "name": f"Outfit #{oid}", "kind": "outfit"})
            else:
                total_outfits = int(po or 0)
                seen_ids = set()
                # List named OWN_ART look IDs first for easy inspection.
                for sp in self.known_sprites.values():
                    lid = str(sp.get("look_id") or "").strip().split("+")[0]
                    if lid.isdigit():
                        oid = int(lid)
                        if oid not in seen_ids:
                            seen_ids.add(oid)
                            rows.append({"id": oid, "name": f"{sp['name']} (#{oid})", "kind": "outfit"})
                for oid in range(1, min(total_outfits + 1, 2001)):
                    if oid not in seen_ids:
                        rows.append({"id": oid, "name": f"Outfit #{oid}", "kind": "outfit"})
        elif k == "items":
            if self.items_index:
                for it in self.items_index.search(qn, limit=400):
                    rows.append({"id": int(it["id"]), "name": str(it.get("name") or f"Item {it['id']}"), "kind": "item"})
        elif k == "effects":
            for idx, eff in enumerate(self.closed_lists.get("magic_effects") or [], 1):
                label = str(eff.get("name") if isinstance(eff, dict) else eff)
                eid = int(eff.get("id", idx)) if isinstance(eff, dict) else idx
                rows.append({"id": eid, "name": label, "kind": "effect"})
        else:
            for idx, ms in enumerate(self.closed_lists.get("shoot_effects") or [], 1):
                label = str(ms.get("name") if isinstance(ms, dict) else ms)
                mid = int(ms.get("id", idx)) if isinstance(ms, dict) else idx
                rows.append({"id": mid, "name": label, "kind": "missile"})

        if qn and k != "items":
            rows = [r for r in rows if qn in r["name"].lower() or qn in str(r["id"])]
        total = len(rows)
        pg = max(1, int(page))
        ps = max(10, min(120, int(page_size)))
        start = (pg - 1) * ps
        return {
            "kind": k,
            "items": rows[start : start + ps],
            "total": total,
            "page": pg,
            "page_size": ps,
            "total_pages": max(1, (total + ps - 1) // ps),
            "pair_status": self.sprite_provider.status() if self.sprite_provider else {"available": False},
        }
