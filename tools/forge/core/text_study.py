#!/usr/bin/env python3
"""Offline localization and pt-BR glossary analyzer for Cinders Forge (§10.2).

Audits server i18n_strings.lua and client pt_br.lua for placeholder % parity,
long UI labels (> 60 chars on short keys), and banned untranslated terms from
tools/ci/check_pt_terms.py.

CLI:
  python3 -I tools/forge/core/text_study.py --repo . [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


def _load_term_checker(repo: Path):
    ci_dir = str((repo / "tools" / "ci").resolve())
    if ci_dir not in sys.path:
        sys.path.insert(0, ci_dir)
    try:
        import check_pt_terms  # type: ignore
        return check_pt_terms
    except Exception:
        return None


def analyze(
    repo: Path,
    server_rows: Optional[List[Dict[str, Any]]] = None,
    client_rows: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    sources: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    srv_total = srv_bad = cli_total = cli_bad = 0
    long_labels = 0

    if server_rows is not None or client_rows is not None:
        srows = server_rows or []
        crows = client_rows or []
        srv_total = len(srows)
        cli_total = len(crows)
        for row in srows:
            if row.get("placeholder_err"):
                srv_bad += 1
                anomalies.append({
                    "severity": "warn",
                    "title": f"[srv] {str(row.get('key') or '')[:48]}",
                    "reason": str(row["placeholder_err"]),
                    "hint": "Corrija placeholders % na aba Textos.",
                    "jump_tab": "texts",
                    "jump_id": str(row.get("key") or "")[:32],
                })
        for row in crows:
            if row.get("placeholder_err"):
                cli_bad += 1
                anomalies.append({
                    "severity": "warn",
                    "title": f"[cli] {str(row.get('key') or '')[:48]}",
                    "reason": str(row["placeholder_err"]),
                    "hint": "Corrija placeholders % na aba Textos.",
                    "jump_tab": "texts",
                    "jump_id": str(row.get("key") or "")[:32],
                })
            k = str(row.get("key") or "")
            v = str(row.get("pt") or row.get("value") or "")
            if 0 < len(k) <= 20 and len(v) > 60:
                long_labels += 1
        sources.extend([
            {"key": "i18n_server", "name": "i18n_strings.lua", "category": "servidor", "source_kind": "lua", "priority": "primary", "tiles": srv_total, "crops_est": 0, "pickupable_ignored": 0, "badge": "aprendido"},
            {"key": "pt_br_client", "name": "pt_br.lua", "category": "cliente", "source_kind": "lua", "priority": "primary", "tiles": cli_total, "crops_est": 0, "pickupable_ignored": 0, "badge": "aprendido"},
        ])

    checker = _load_term_checker(repo)
    term_warns = 0
    if checker is not None:
        for rel in checker.LOCALE_FILES:
            fp = repo / rel
            if not fp.is_file():
                continue
            txt = fp.read_text(encoding="utf-8", errors="ignore")
            probs = checker.term_problems(rel, txt)
            term_warns += len(probs)
            for p in probs[:10]:
                anomalies.append({
                    "severity": "warn",
                    "title": f"Termo pt-BR em {fp.name}",
                    "reason": p[:140],
                    "hint": "Aplique o glossário oficial verificado por check_pt_terms.py.",
                    "jump_tab": "texts",
                    "jump_id": "",
                })
            if server_rows is None and client_rows is None:
                cnt = len(checker.pt_values(txt))
                if "i18n_strings" in rel:
                    srv_total = cnt
                    sources.append({"key": "i18n_server", "name": "i18n_strings.lua", "category": "servidor", "source_kind": "lua", "priority": "primary", "tiles": srv_total, "crops_est": 0, "pickupable_ignored": 0, "badge": "aprendido"})
                else:
                    cli_total = cnt
                    sources.append({"key": "pt_br_client", "name": "pt_br.lua", "category": "cliente", "source_kind": "lua", "priority": "primary", "tiles": cli_total, "crops_est": 0, "pickupable_ignored": 0, "badge": "aprendido"})

    if long_labels > 0:
        anomalies.append({
            "severity": "info",
            "title": f"{long_labels} rótulo(s) curto(s) com >60 caracteres",
            "reason": "Pode estourar largura em botões ou tooltips.",
            "hint": "Revise na aba Textos e confira com check_text_fit.py.",
            "jump_tab": "texts",
            "jump_id": "",
        })

    bad_total = srv_bad + cli_bad + term_warns
    total = max(1, srv_total + cli_total)
    ok_pct = round(100.0 * max(0, total - bad_total) / total, 2)
    bands = [
        {"key": "placeholder_ok", "label": "Entradas com % válido", "unit": "%", "house_p10": ok_pct, "house_p50": ok_pct, "house_p90": 100.0, "ref_p10": 98.0, "ref_p50": 100.0, "ref_p90": 100.0},
    ]
    summary = [
        {"label": "Servidor i18n", "value": str(srv_total)},
        {"label": "Cliente pt-BR", "value": str(cli_total)},
        {"label": "Avisos % / termo", "value": str(bad_total)},
        {"label": "Conformidade", "value": f"{ok_pct}%"},
    ]
    return {"summary": summary, "sources": sources, "bands": bands, "anomalies": anomalies[:40]}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Offline localization & pt-BR study")
    ap.add_argument("--repo", default=".", help="Repository root path")
    ap.add_argument("--study-dir", action="append", default=[], help="Unused (keeps uniform CLI)")
    ap.add_argument("--json", action="store_true", help="Output aggregated JSON profile")
    args = ap.parse_args(argv)
    res = analyze(Path(args.repo).resolve())
    payload = {
        "schema": "cinders-study-texts/1",
        "domain": "texts",
        "privacy": "aggregated-stats-only-no-external-names",
        "summary": res["summary"],
        "bands": res["bands"],
        "sources_count": len(res["sources"]),
        "anomalies_count": len(res["anomalies"]),
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"texts: sources={payload['sources_count']} anomalies={payload['anomalies_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
