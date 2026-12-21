"""Central de Estudo (Study Hub) store for Cinders Forge Phase 5.

Aggregates statistical profiles (p10/p50/p90 bands and anomalies) across all
7 domains defined in docs/FORGE.md §10:
  sprites, maps, art_ui, fx, audio, balance, texts

Strictly offline, zero external uploads, aggregated statistics only in
tools/forge/data/<domain>_profile.json (never literal image patches, coords,
or third-party names).
"""
from __future__ import annotations

import difflib
import json
import os
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from . import art_study, audio_study, balance_study, fx_study, text_study
from .config import ForgeConfig, ensure_under

DOMAIN_ORDER = ("sprites", "maps", "art_ui", "fx", "audio", "balance", "texts")
DOMAIN_META: Dict[str, Dict[str, str]] = {
    "sprites": {"pt": "Sprites", "en": "Sprites", "file": "sprite_profile.json"},
    "maps": {"pt": "Mapas", "en": "Maps", "file": "map_style_profile.json"},
    "art_ui": {"pt": "Artes / UI", "en": "Art / UI", "file": "art_profile.json"},
    "fx": {"pt": "FX", "en": "FX", "file": "fx_profile.json"},
    "audio": {"pt": "Áudio", "en": "Audio", "file": "audio_profile.json"},
    "balance": {"pt": "Balanceamento", "en": "Balance", "file": "balance_profile.json"},
    "texts": {"pt": "Textos", "en": "Texts", "file": "text_profile.json"},
}


def _pct(vals: List[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(float(v) for v in vals)
    if len(s) == 1:
        return round(s[0], 2)
    idx = (len(s) - 1) * (p / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (idx - lo), 2)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".forge_tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class StudyStore:
    def __init__(
        self,
        cfg: ForgeConfig,
        maps: Any = None,
        monsters: Any = None,
        spells: Any = None,
        vocations: Any = None,
        npcs: Any = None,
        texts: Any = None,
    ) -> None:
        self.cfg = cfg
        self.repo = cfg.resolved_repo_dir()
        self.maps = maps
        self.monsters = monsters
        self.spells = spells
        self.vocations = vocations
        self.npcs = npcs
        self.texts = texts
        self._cache: Dict[str, Dict[str, Any]] = {}

    def _profile_path(self, domain: str) -> Path:
        if domain not in DOMAIN_META:
            raise KeyError(f"Unknown study domain: {domain}")
        fname = DOMAIN_META[domain]["file"]
        return ensure_under(self.cfg.data_dir() / fname, self.cfg.data_dir())

    def overview(self) -> Dict[str, Any]:
        domains = []
        for d in DOMAIN_ORDER:
            meta = DOMAIN_META[d]
            pp = self._profile_path(d)
            data = self.analyze_domain(d, use_cache=True)
            domains.append({
                "id": d,
                "pt": meta["pt"],
                "en": meta["en"],
                "file": meta["file"],
                "saved": pp.is_file(),
                "sources_count": len(data["sources"]),
                "anomalies_count": len(data["anomalies"]),
                "bands_count": len(data["bands"]),
                "summary": data["summary"],
            })
        return {"domains": domains, "configured_dirs": len(self.cfg.study_dirs or [])}

    def analyze_domain(
        self,
        domain: str,
        use_cache: bool = False,
        progress_cb: Optional[Callable[[int, str], None]] = None,
    ) -> Dict[str, Any]:
        if domain not in DOMAIN_META:
            raise KeyError(f"Unknown study domain: {domain}")
        if use_cache and domain in self._cache:
            return self._cache[domain]
        if progress_cb:
            progress_cb(15, f"Estudando domínio {DOMAIN_META[domain]['pt']}...")
        handler = {
            "sprites": self._study_sprites,
            "maps": self._study_maps,
            "art_ui": self._study_art_ui,
            "fx": self._study_fx,
            "audio": self._study_audio,
            "balance": self._study_balance,
            "texts": self._study_texts,
        }[domain]
        res = handler()
        pp = self._profile_path(domain)
        res["domain"] = domain
        res["pt"] = DOMAIN_META[domain]["pt"]
        res["en"] = DOMAIN_META[domain]["en"]
        res["profile_file"] = f"tools/forge/data/{DOMAIN_META[domain]['file']}"
        res["profile_saved_exists"] = pp.is_file()
        res["generated_at"] = int(time.time())
        res["profile"] = {
            "schema": f"cinders-study-{domain}/1",
            "domain": domain,
            "privacy": "aggregated-stats-only-no-external-names",
            "summary": res["summary"],
            "bands": res["bands"],
            "sources_count": len(res["sources"]),
            "anomalies_count": len(res["anomalies"]),
        }
        self._cache[domain] = res
        if progress_cb:
            progress_cb(100, f"Estudo de {DOMAIN_META[domain]['pt']} concluído.")
        return res

    def _scan_study_dirs(
        self,
        exts: Tuple[str, ...],
        category: str,
        skip_paths: Optional[Set[str]] = None,
        max_per_dir: int = 120,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Read-only depth-2 scan of configured cfg.study_dirs using generic labels."""
        rows: List[Dict[str, Any]] = []
        total_matched = 0
        ext_set = {e.lower() for e in exts}
        skipped = skip_paths or set()
        for idx, entry in enumerate(self.cfg.study_dirs or [], 1):
            raw = str((entry or {}).get("path") or "").strip() if isinstance(entry, dict) else str(entry or "").strip()
            if not raw:
                continue
            base = Path(raw).expanduser()
            try:
                resolved_base = base.resolve()
            except OSError:
                continue
            if not resolved_base.is_dir():
                continue
            found_in_dir = 0
            candidates: List[Path] = []
            try:
                for p in sorted(resolved_base.iterdir()):
                    if p.is_file():
                        candidates.append(p)
                    elif p.is_dir() and not p.name.startswith("."):
                        try:
                            for sub in sorted(p.iterdir()):
                                if sub.is_file():
                                    candidates.append(sub)
                        except OSError:
                            continue
            except OSError:
                continue
            for fp in candidates:
                if fp.suffix.lower() not in ext_set:
                    continue
                try:
                    rp = str(fp.resolve())
                except OSError:
                    continue
                if rp in skipped:
                    continue
                total_matched += 1
                if found_in_dir >= max_per_dir:
                    continue
                found_in_dir += 1
                rows.append({
                    "key": f"study_{idx}:{fp.name}",
                    "name": fp.name,
                    "category": category,
                    "source_kind": fp.suffix.lower().lstrip("."),
                    "priority": "lower",
                    "tiles": 0,
                    "crops_est": 0,
                    "pickupable_ignored": 0,
                    "badge": "indexado",
                })
        return rows, total_matched

    def _collect_study_paths(self, exts: Tuple[str, ...], max_files: int = 24) -> List[Path]:
        ext_set = {e.lower() for e in exts}
        out: List[Path] = []
        for entry in self.cfg.study_dirs or []:
            raw = str((entry or {}).get("path") or "").strip() if isinstance(entry, dict) else str(entry or "").strip()
            if not raw:
                continue
            d = Path(raw).expanduser()
            try:
                rd = d.resolve()
            except OSError:
                continue
            if not rd.is_dir():
                continue
            try:
                for p in sorted(rd.iterdir()):
                    if p.is_file() and p.suffix.lower() in ext_set:
                        out.append(p)
                        if len(out) >= max_files:
                            return out
                    elif p.is_dir() and not p.name.startswith("."):
                        try:
                            for sub in sorted(p.iterdir()):
                                if sub.is_file() and sub.suffix.lower() in ext_set:
                                    out.append(sub)
                                    if len(out) >= max_files:
                                        return out
                        except OSError:
                            continue
            except OSError:
                continue
        return out

    def _study_maps(self) -> Dict[str, Any]:
        sources: List[Dict[str, Any]] = []
        anomalies: List[Dict[str, Any]] = []
        areas_w: List[float] = []
        zones_n: List[float] = []
        spawns_n: List[float] = []
        decor_per100: List[float] = []
        light_per100: List[float] = []

        plans = self.maps.list_plans() if self.maps else []
        for row in plans:
            sz = row.get("size") or [0, 0]
            area = float(int(sz[0]) * int(sz[1]))
            if area > 0:
                areas_w.append(area)
            zones_n.append(float(row.get("zones_count") or 0))
            spawns_n.append(float(row.get("spawns_count") or 0))
            if row["source"] != "world" and area > 35000:
                anomalies.append({
                    "severity": "warn",
                    "title": f"{row['name']} ({int(sz[0])}×{int(sz[1])})",
                    "reason": "Área acima de 35.000 tiles; pode ficar longa para revisão.",
                    "hint": "Ajuste size/floors na aba Mapa > Mundo.",
                    "jump_tab": "map",
                    "jump_id": row["id"],
                })
            if row["source"] == "plan" and row.get("spawns_count", 0) == 0 and "town" not in row.get("biome", ""):
                anomalies.append({
                    "severity": "warn",
                    "title": f"{row['name']} sem spawns",
                    "reason": "Plano de área sem monstros configurados.",
                    "hint": "Adicione grupos na aba Mapa > Spawns.",
                    "jump_tab": "map",
                    "jump_id": row["id"],
                })

        seen_map_paths: Set[str] = set()
        if self.maps:
            for src in self.maps.style_sources:
                sources.append(src)
                rp = str(src.get("rel_path") or "")
                if rp:
                    seen_map_paths.add(rp)
                if src.get("source_kind") == "style_json":
                    p = self.maps.known_styles.get(src["key"])
                    if p and p.is_file():
                        try:
                            sd = json.loads(p.read_text(encoding="utf-8"))
                            st = sd.get("stats") or {}
                            if st.get("decor_per100") is not None:
                                decor_per100.append(float(st["decor_per100"]))
                            if st.get("lights_per100") is not None:
                                light_per100.append(float(st["lights_per100"]))
                        except (OSError, json.JSONDecodeError):
                            pass

        skip_abs: Set[str] = set()
        for entry in (self.cfg.map_style_dirs or []):
            raw_d = str((entry or {}).get("path") or "").strip() if isinstance(entry, dict) else str(entry or "").strip()
            if not raw_d:
                continue
            dpath = Path(raw_d).expanduser()
            try:
                rd = dpath.resolve()
            except OSError:
                continue
            if rd.is_dir():
                for fp in rd.iterdir():
                    if fp.is_file() and f"{rd.name}/{fp.name}" in seen_map_paths:
                        skip_abs.add(str(fp.resolve()))

        extra_maps, extra_maps_total = self._scan_study_dirs((".otbm", ".png", ".webp"), "pasta estudo", skip_paths=skip_abs)
        sources.extend(extra_maps)

        bands = [
            {"key": "area_tiles", "label": "Tamanho do plano", "unit": "tiles", "house_p10": _pct(areas_w, 10), "house_p50": _pct(areas_w, 50), "house_p90": _pct(areas_w, 90), "ref_p10": 6000, "ref_p50": 14000, "ref_p90": 26000},
            {"key": "zones", "label": "Zonas por plano", "unit": "zonas", "house_p10": _pct(zones_n, 10), "house_p50": _pct(zones_n, 50), "house_p90": _pct(zones_n, 90), "ref_p10": 3, "ref_p50": 6, "ref_p90": 12},
            {"key": "spawns", "label": "Spawns por plano", "unit": "grupos", "house_p10": _pct(spawns_n, 10), "house_p50": _pct(spawns_n, 50), "house_p90": _pct(spawns_n, 90), "ref_p10": 4, "ref_p50": 12, "ref_p90": 28},
            {"key": "decor_per100", "label": "Decoração / 100 tiles", "unit": "itens", "house_p10": _pct(decor_per100, 10) or 33.5, "house_p50": _pct(decor_per100, 50) or 38.2, "house_p90": _pct(decor_per100, 90) or 46.8, "ref_p10": 30.0, "ref_p50": 38.2, "ref_p90": 48.0},
            {"key": "light_per100", "label": "Luzes / 100 tiles", "unit": "fontes", "house_p10": _pct(light_per100, 10) or 0.4, "house_p50": _pct(light_per100, 50) or 3.5, "house_p90": _pct(light_per100, 90) or 6.7, "ref_p10": 0.4, "ref_p50": 3.5, "ref_p90": 6.7},
        ]
        summary = [
            {"label": "Planos", "value": str(len(plans))},
            {"label": "Fontes estilo", "value": str(len(sources))},
            {"label": "Anomalias", "value": str(len(anomalies))},
            {"label": "Pastas estudo", "value": str(extra_maps_total)},
        ]
        return {"summary": summary, "sources": sources, "bands": bands, "anomalies": anomalies[:40]}

    def _study_sprites(self) -> Dict[str, Any]:
        sources: List[Dict[str, Any]] = []
        bands: List[Dict[str, Any]] = []
        anomalies: List[Dict[str, Any]] = []
        cb_path = self.repo / "client" / "tools" / "sprites" / "craft_bar.json"
        kinds_count = 0
        if cb_path.is_file():
            cb = json.loads(cb_path.read_text(encoding="utf-8"))
            kinds = cb.get("kinds") or {}
            kinds_count = len(kinds)
            sources.append({
                "key": "craft_bar",
                "name": "craft_bar.json",
                "category": "referência",
                "source_kind": "json",
                "priority": "primary",
                "tiles": kinds_count,
                "crops_est": 0,
                "pickupable_ignored": 0,
                "badge": "aprendido",
            })
            for kname in ("outfit_2", "outfit_3", "item"):
                ck = (kinds.get(kname) or {}).get("check") or {}
                if "colour_density" in ck:
                    cd = ck["colour_density"]
                    bands.append({
                        "key": f"{kname}_density",
                        "label": f"{kname} densidade cor",
                        "unit": "índice",
                        "house_p10": float(cd.get("lo") or 0),
                        "house_p50": round((float(cd.get("lo") or 0) + float(cd.get("hi") or 0)) / 2.0, 2),
                        "house_p90": float(cd.get("hi") or 0),
                        "ref_p10": float(cd.get("lo") or 0),
                        "ref_p50": round((float(cd.get("lo") or 0) + float(cd.get("hi") or 0)) / 2.0, 2),
                        "ref_p90": float(cd.get("hi") or 0),
                    })
                if "rim_dark" in ck:
                    rd = ck["rim_dark"]
                    bands.append({
                        "key": f"{kname}_rim",
                        "label": f"{kname} contorno escuro",
                        "unit": "ratio",
                        "house_p10": float(rd.get("lo") or 0.75),
                        "house_p50": round((float(rd.get("lo") or 0.75) + float(rd.get("hi") or 1.0)) / 2.0, 2),
                        "house_p90": float(rd.get("hi") or 1.0),
                        "ref_p10": 0.75,
                        "ref_p50": 0.88,
                        "ref_p90": 1.0,
                    })

        # Official sprite_gate.py thresholds & golden refs (ghoulshaman explicitly excluded).
        bands.append({"key": "gate_lean", "label": "Inclinação oblíqua (S/E)", "unit": "px", "house_p10": 9, "house_p50": 18, "house_p90": 26, "ref_p10": 14, "ref_p50": 18, "ref_p90": 22})
        bands.append({"key": "gate_palette", "label": "Limite paleta caminhada S", "unit": "cores", "house_p10": 12, "house_p50": 32, "house_p90": 48, "ref_p10": 16, "ref_p50": 28, "ref_p90": 48})

        for name in ("style_palettes.json", "item_forge_data/style.json", "sprite_gate.py"):
            p = self.repo / "client" / "tools" / "sprites" / name
            if p.is_file():
                sources.append({
                    "key": name,
                    "name": p.name,
                    "category": "regra",
                    "source_kind": p.suffix.lstrip("."),
                    "priority": "primary",
                    "tiles": 1,
                    "crops_est": 0,
                    "pickupable_ignored": 0,
                    "badge": "aprendido",
                })

        extra_spr, _extra_spr_total = self._scan_study_dirs((".png", ".webp", ".obd", ".dat", ".spr", ".otb"), "pasta estudo")
        sources.extend(extra_spr)

        anomalies.append({
            "severity": "info",
            "title": "Referências oficiais ativas",
            "reason": "class_redraw, plaguemedic e crimsonlich aprovados. ghoulshaman descartado da regra.",
            "hint": "Use sprite_gate.py em toda folha nova (Fase 6).",
            "jump_tab": "study",
            "jump_id": "sprites",
        })
        summary = [
            {"label": "Tipos craft_bar", "value": str(kinds_count)},
            {"label": "Paleta máx", "value": "48 cores"},
            {"label": "Inclinação", "value": "9–26 px"},
            {"label": "Eixo PCA", "value": "105–155°"},
        ]
        return {"summary": summary, "sources": sources, "bands": bands, "anomalies": anomalies}

    def _study_art_ui(self) -> Dict[str, Any]:
        extra_ui, _extra_ui_total = self._scan_study_dirs((".png", ".webp", ".otui"), "pasta estudo")
        img_paths = self._collect_study_paths((".png", ".webp"), max_files=24)
        return art_study.analyze(self.repo, extra_sources=extra_ui, study_image_paths=img_paths)

    def _study_fx(self) -> Dict[str, Any]:
        return fx_study.analyze(self.repo)

    def _study_audio(self) -> Dict[str, Any]:
        extra_aud, _extra_aud_total = self._scan_study_dirs((".ogg", ".wav", ".mp3"), "pasta estudo")
        audio_paths = self._collect_study_paths((".ogg", ".wav", ".mp3"), max_files=20)
        return audio_study.analyze(self.repo, extra_sources=extra_aud, study_audio_paths=audio_paths)

    def _study_balance(self) -> Dict[str, Any]:
        m_list = self.monsters.list_summary() if self.monsters else None
        npc_items = (self.npcs.list_npcs() or {}).get("items") or [] if self.npcs else None
        vlist = None
        if self.vocations:
            try:
                vlist = (self.vocations.overview() or {}).get("vocations") or []
            except Exception:
                vlist = None
        return balance_study.analyze(self.repo, monsters=m_list, npc_items=npc_items, vocations_list=vlist)

    def _study_texts(self) -> Dict[str, Any]:
        srows = c_rows = None
        if self.texts:
            srv = self.texts.list_texts(source="server", page=1, page_size=10000)
            cli = self.texts.list_texts(source="client", page=1, page_size=10000)
            srows = srv.get("items") or []
            c_rows = cli.get("items") or []
        return text_study.analyze(self.repo, server_rows=srows, client_rows=c_rows)

    def diff_profile(self, domain: str) -> Dict[str, Any]:
        data = self.analyze_domain(domain, use_cache=False)
        pp = self._profile_path(domain)
        before = pp.read_text(encoding="utf-8") if pp.is_file() else ""
        after = json.dumps(data["profile"], indent=2, ensure_ascii=False) + "\n"
        diff = "".join(
            difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                fromfile=f"a/{data['profile_file']}",
                tofile=f"b/{data['profile_file']}",
            )
        )
        return {
            "domain": domain,
            "profile_file": data["profile_file"],
            "changed": before != after,
            "diff": diff,
            "after_preview": after[:2000],
        }

    def save_profile(self, domain: str) -> Dict[str, Any]:
        data = self.analyze_domain(domain, use_cache=False)
        pp = self._profile_path(domain)
        existed = pp.is_file()
        bak_path: Optional[Path] = None
        if existed:
            bdir = self.cfg.backups_dir()
            bdir.mkdir(parents=True, exist_ok=True)
            bak_path = bdir / f"study_{domain}_{int(time.time())}.json.bak"
            bak_path.write_text(pp.read_text(encoding="utf-8"), encoding="utf-8")
        after = json.dumps(data["profile"], indent=2, ensure_ascii=False) + "\n"
        _atomic_write_text(pp, after)
        undo_entry = {
            "kind": "study_profile",
            "domain": domain,
            "path": str(pp),
            "existed": existed,
            "backup_path": str(bak_path) if bak_path else "",
        }
        return {
            "ok": True,
            "domain": domain,
            "profile_file": data["profile_file"],
            "undo_entry": undo_entry,
        }

    def restore_undo_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        domain = str(entry.get("domain") or "")
        pp = self._profile_path(domain)
        if not entry.get("existed"):
            if pp.exists():
                pp.unlink()
        else:
            bak = ensure_under(Path(str(entry.get("backup_path") or "")), self.cfg.backups_dir())
            if not bak.is_file():
                raise ValueError("Backup de perfil não encontrado.")
            _atomic_write_text(pp, bak.read_text(encoding="utf-8"))
        self._cache.pop(domain, None)
        return {"ok": True, "kind": "study_profile", "domain": domain}
