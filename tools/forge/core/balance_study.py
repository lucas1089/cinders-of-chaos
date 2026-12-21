#!/usr/bin/env python3
"""Offline balance and economy anomaly analyzer for Cinders Forge (§10.2).

Aggregates monster HP/XP, NPC gold-loop flags, and vocation base DPS spread (±25%
median check). Also accepts optional --model-json files in CLI mode.

CLI:
  python3 -I tools/forge/core/balance_study.py --repo . [--model-json FILE ...] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


def _pct(vals: Sequence[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(float(v) for v in vals)
    if len(s) == 1:
        return round(s[0], 2)
    idx = (len(s) - 1) * (p / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (idx - lo), 2)


def _scan_monsters_fallback(repo: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    mdir = repo / "server" / "data" / "monster" / "monsters" / "chaos"
    if not mdir.is_dir():
        return rows
    for fp in sorted(mdir.rglob("*.xml")):
        try:
            txt = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        mh = re.search(r'<health\b[^>]*\bmax="(\d+)"', txt)
        mxp = re.search(r'\bexperience="(\d+)"', txt)
        mnm = re.search(r'\bname="([^"]+)"', txt)
        rows.append({
            "id": f"xml:{fp.name}",
            "name": mnm.group(1) if mnm else fp.stem,
            "source": "xml",
            "health": int(mh.group(1)) if mh else 0,
            "experience": int(mxp.group(1)) if mxp else 0,
        })
    return rows


def analyze(
    repo: Path,
    monsters: Optional[List[Dict[str, Any]]] = None,
    npc_items: Optional[List[Dict[str, Any]]] = None,
    vocations_list: Optional[List[Dict[str, Any]]] = None,
    model_json_paths: Optional[Sequence[Path]] = None,
) -> Dict[str, Any]:
    sources: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    hps: List[float] = []
    xps: List[float] = []
    ratios: List[float] = []

    m_list = monsters if monsters is not None else _scan_monsters_fallback(repo)
    for m in m_list:
        if m.get("source") == "xml":
            hp = float(m.get("health") or 0)
            xp = float(m.get("experience") or 0)
            hps.append(hp)
            xps.append(xp)
            if hp > 0 and xp > 0:
                ratios.append(xp / hp)
    sources.append({
        "key": "monsters_chaos",
        "name": "Monstros XML (Cinders)",
        "category": "monstros",
        "source_kind": "xml",
        "priority": "primary",
        "tiles": len(hps),
        "crops_est": 0,
        "pickupable_ignored": 0,
        "badge": "aprendido",
    })

    if ratios:
        r_p90 = _pct(ratios, 90)
        for m in m_list:
            if m.get("source") != "xml":
                continue
            hp = float(m.get("health") or 0)
            xp = float(m.get("experience") or 0)
            if hp > 0 and xp > 0 and (xp / hp) > max(r_p90 * 3.0, 20.0):
                anomalies.append({
                    "severity": "info",
                    "title": f"XP/HP alto em {m.get('name', m.get('id', '?'))}",
                    "reason": f"Razão {xp / hp:.2f} (p90={r_p90:.2f}).",
                    "hint": "Confira vida e experiência na aba Monstros.",
                    "jump_tab": "monsters",
                    "jump_id": str(m.get("id") or ""),
                })

    npc_loops = 0
    if npc_items is not None:
        for nr in npc_items:
            if nr.get("gold_loops", 0) > 0:
                npc_loops += int(nr["gold_loops"])
                anomalies.append({
                    "severity": "error",
                    "title": f"Loop de ouro em {nr['name']}",
                    "reason": f"{nr['gold_loops']} item(ns) com sell >= buy.",
                    "hint": "Abra o NPC na aba NPCs > Loja e ajuste os preços.",
                    "jump_tab": "npcs",
                    "jump_id": nr["id"],
                })
        sources.append({
            "key": "npcs_shops",
            "name": "Lojas de NPCs",
            "category": "economia",
            "source_kind": "xml",
            "priority": "primary",
            "tiles": len(npc_items),
            "crops_est": 0,
            "pickupable_ignored": 0,
            "badge": "aprendido",
        })

    dps_vals: List[float] = []
    if vocations_list:
        sources.append({
            "key": "vocations_dps",
            "name": "Vocações (21 classes)",
            "category": "classes",
            "source_kind": "xml",
            "priority": "primary",
            "tiles": len(vocations_list),
            "crops_est": 0,
            "pickupable_ignored": 0,
            "badge": "aprendido",
        })
        for v in vocations_list:
            bd = float(v.get("base_dmg_500") or 0)
            if bd > 0:
                dps_vals.append(bd)
        if dps_vals:
            med = _pct(dps_vals, 50)
            if med > 0:
                for v in vocations_list:
                    bd = float(v.get("base_dmg_500") or 0)
                    if bd > 0 and (bd < med * 0.75 or bd > med * 1.25):
                        anomalies.append({
                            "severity": "warn",
                            "title": f"Dispersão DPS: {v.get('name', '?')}",
                            "reason": f"Base DMG {bd:.1f}% fora de ±25% da mediana ({med:.1f}%).",
                            "hint": "Compare na aba Vocações e Calculadora.",
                            "jump_tab": "vocations",
                            "jump_id": str(v.get("name") or ""),
                        })

    if model_json_paths:
        for mp in model_json_paths:
            if mp.is_file():
                try:
                    data = json.loads(mp.read_text(encoding="utf-8"))
                    count = len(data) if isinstance(data, (list, dict)) else 1
                except (OSError, json.JSONDecodeError):
                    continue
                sources.append({
                    "key": f"model:{mp.stem}",
                    "name": mp.name,
                    "category": "modelo JSON",
                    "source_kind": "json",
                    "priority": "primary",
                    "tiles": count,
                    "crops_est": 0,
                    "pickupable_ignored": 0,
                    "badge": "aprendido",
                })

    bands: List[Dict[str, Any]] = [
        {"key": "monster_hp", "label": "Vida dos monstros", "unit": "HP", "house_p10": _pct(hps, 10), "house_p50": _pct(hps, 50), "house_p90": _pct(hps, 90), "ref_p10": _pct(hps, 10), "ref_p50": _pct(hps, 50), "ref_p90": _pct(hps, 90)},
        {"key": "monster_xp", "label": "XP dos monstros", "unit": "XP", "house_p10": _pct(xps, 10), "house_p50": _pct(xps, 50), "house_p90": _pct(xps, 90), "ref_p10": _pct(xps, 10), "ref_p50": _pct(xps, 50), "ref_p90": _pct(xps, 90)},
    ]
    if dps_vals:
        med = _pct(dps_vals, 50)
        bands.append({"key": "voc_base_dmg", "label": "Base DMG % (lv 500)", "unit": "%", "house_p10": _pct(dps_vals, 10), "house_p50": med, "house_p90": _pct(dps_vals, 90), "ref_p10": round(med * 0.75, 1), "ref_p50": med, "ref_p90": round(med * 1.25, 1)})
    summary = [
        {"label": "Monstros", "value": str(len(hps))},
        {"label": "Loops de ouro", "value": str(npc_loops)},
        {"label": "Anomalias", "value": str(len(anomalies))},
        {"label": "Mediana HP", "value": str(int(_pct(hps, 50)))},
    ]
    return {"summary": summary, "sources": sources, "bands": bands, "anomalies": anomalies[:40]}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Offline balance & economy study")
    ap.add_argument("--repo", default=".", help="Repository root path")
    ap.add_argument("--study-dir", action="append", default=[], help="Unused (keeps uniform CLI)")
    ap.add_argument("--model-json", action="append", default=[], help="Optional model JSON output")
    ap.add_argument("--json", action="store_true", help="Output aggregated JSON profile")
    args = ap.parse_args(argv)
    mpaths = [Path(p) for p in args.model_json]
    res = analyze(Path(args.repo).resolve(), model_json_paths=mpaths)
    payload = {
        "schema": "cinders-study-balance/1",
        "domain": "balance",
        "privacy": "aggregated-stats-only-no-external-names",
        "summary": res["summary"],
        "bands": res["bands"],
        "sources_count": len(res["sources"]),
        "anomalies_count": len(res["anomalies"]),
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"balance: sources={payload['sources_count']} anomalies={payload['anomalies_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
