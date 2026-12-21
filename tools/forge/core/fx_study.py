#!/usr/bin/env python3
"""Offline visual effects & missile analyzer for Cinders Forge (§10.2).

Audits server/data/spells/spell_fx_elements.csv, server/data/spells/effects_catalog.csv,
and client/tools/sprites/craft_bar.json (effect and missile bands).

CLI:
  python3 -I tools/forge/core/fx_study.py --repo . [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


def analyze(repo: Path) -> Dict[str, Any]:
    sources: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    fx_rows = 0
    missing_element = 0
    elems: Dict[str, int] = {}

    fx_csv = repo / "server" / "data" / "spells" / "spell_fx_elements.csv"
    if fx_csv.is_file():
        with fx_csv.open(newline="", encoding="utf-8", errors="ignore") as f:
            for r in csv.DictReader(f):
                fx_rows += 1
                el = str(r.get("element") or "").strip().lower()
                if not el:
                    missing_element += 1
                    el = "none"
                elems[el] = elems.get(el, 0) + 1
        sources.append({
            "key": "spell_fx_elements",
            "name": "spell_fx_elements.csv",
            "category": "FX",
            "source_kind": "csv",
            "priority": "primary",
            "tiles": fx_rows,
            "crops_est": 0,
            "pickupable_ignored": 0,
            "badge": "aprendido",
        })
        if missing_element > 0:
            anomalies.append({
                "severity": "warn",
                "title": f"{missing_element} efeito(s) sem elemento",
                "reason": "Linhas vazias na coluna element de spell_fx_elements.csv.",
                "hint": "Defina o elemento para manter leitura visual consistente.",
                "jump_tab": "spells",
                "jump_id": "",
            })

    cat_rows = 0
    cat_csv = repo / "server" / "data" / "spells" / "effects_catalog.csv"
    if cat_csv.is_file():
        with cat_csv.open(newline="", encoding="utf-8", errors="ignore") as f:
            cat_rows = sum(1 for _ in csv.DictReader(f))
        sources.append({
            "key": "effects_catalog",
            "name": "effects_catalog.csv",
            "category": "FX",
            "source_kind": "csv",
            "priority": "primary",
            "tiles": cat_rows,
            "crops_est": 0,
            "pickupable_ignored": 0,
            "badge": "aprendido",
        })

    cb_path = repo / "client" / "tools" / "sprites" / "craft_bar.json"
    bands: List[Dict[str, Any]] = []
    if cb_path.is_file():
        cb = json.loads(cb_path.read_text(encoding="utf-8"))
        kinds = cb.get("kinds") or {}
        ef = (kinds.get("effect") or {}).get("check") or {}
        for key, label, unit in (
            ("phases", "Quadros por efeito", "q"),
            ("ms", "Tempo por quadro", "ms"),
            ("fade_last", "Fade no último quadro", "ratio"),
        ):
            if key in ef:
                d = ef[key]
                lo, hi = float(d.get("lo") or 0), float(d.get("hi") or 0)
                bands.append({
                    "key": f"fx_{key}",
                    "label": label,
                    "unit": unit,
                    "house_p10": lo,
                    "house_p50": round((lo + hi) / 2.0, 2),
                    "house_p90": hi,
                    "ref_p10": lo,
                    "ref_p50": round((lo + hi) / 2.0, 2),
                    "ref_p90": hi,
                })
        ms_ck = (kinds.get("missile") or {}).get("check") or {}
        if "colour_density" in ms_ck:
            d = ms_ck["colour_density"]
            lo, hi = float(d.get("lo") or 0), float(d.get("hi") or 0)
            bands.append({
                "key": "missile_density",
                "label": "Densidade de cor (projétil)",
                "unit": "índice",
                "house_p10": lo,
                "house_p50": round((lo + hi) / 2.0, 2),
                "house_p90": hi,
                "ref_p10": lo,
                "ref_p50": round((lo + hi) / 2.0, 2),
                "ref_p90": hi,
            })

    summary = [
        {"label": "FX mapeados", "value": str(fx_rows)},
        {"label": "Catálogo efeitos", "value": str(cat_rows)},
        {"label": "Elementos", "value": str(len(elems))},
        {"label": "Alfa oficial", "value": "0/144/255"},
    ]
    return {"summary": summary, "sources": sources, "bands": bands, "anomalies": anomalies}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Offline FX & missile study")
    ap.add_argument("--repo", default=".", help="Repository root path")
    ap.add_argument("--study-dir", action="append", default=[], help="Unused (keeps uniform CLI)")
    ap.add_argument("--json", action="store_true", help="Output aggregated JSON profile")
    args = ap.parse_args(argv)
    res = analyze(Path(args.repo).resolve())
    payload = {
        "schema": "cinders-study-fx/1",
        "domain": "fx",
        "privacy": "aggregated-stats-only-no-external-names",
        "summary": res["summary"],
        "bands": res["bands"],
        "sources_count": len(res["sources"]),
        "anomalies_count": len(res["anomalies"]),
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"fx: sources={payload['sources_count']} anomalies={payload['anomalies_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
