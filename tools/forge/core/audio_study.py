#!/usr/bin/env python3
"""Offline audio level and duration analyzer for Cinders Forge (§10.2).

Audits client/tools/gen_*.py audio scripts and dBFS CSV tables (sfx_sources.csv,
world_sfx_sources.csv, monster_sfx_sources.csv). Flags clipping (> -1.0 dBFS) and
very quiet samples (< -30.0 dBFS). Optionally probes up to 20 local audio files via
ffprobe for duration p10/p50/p90 without writing external names or paths.

CLI:
  python3 -I tools/forge/core/audio_study.py --repo . [--study-dir DIR ...] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

AUDIO_SCRIPTS = (
    "gen_music.py",
    "gen_ambience.py",
    "gen_sfx.py",
    "gen_monster_sfx.py",
    "gen_footstep_sfx.py",
    "gen_world_sfx.py",
    "gen_sound_levels.py",
)
AUDIO_CSVS = ("sfx_sources.csv", "world_sfx_sources.csv", "monster_sfx_sources.csv")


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


def _probe_durations(paths: Sequence[Path], max_files: int = 20) -> List[float]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return []
    out: List[float] = []
    for fp in paths[:max_files]:
        try:
            proc = subprocess.run(
                [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(fp)],
                capture_output=True,
                text=True, encoding="utf-8", errors="replace",
                timeout=5,
            )
            if proc.returncode == 0:
                val = float((proc.stdout or "").strip())
                if val > 0:
                    out.append(round(val, 2))
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
    return out


def analyze(
    repo: Path,
    extra_sources: Optional[List[Dict[str, Any]]] = None,
    study_audio_paths: Optional[Sequence[Path]] = None,
) -> Dict[str, Any]:
    sources: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    levels: List[float] = []
    clipping = 0
    too_quiet = 0

    tools_dir = repo / "client" / "tools"
    for name in AUDIO_SCRIPTS:
        p = tools_dir / name
        if p.is_file():
            sources.append({
                "key": name,
                "name": name,
                "category": "áudio",
                "source_kind": "py",
                "priority": "primary",
                "tiles": 1,
                "crops_est": 0,
                "pickupable_ignored": 0,
                "badge": "aprendido",
            })

    for csv_name in AUDIO_CSVS:
        cp = tools_dir / csv_name
        if cp.is_file():
            cnt = 0
            with cp.open(newline="", encoding="utf-8", errors="ignore") as f:
                for r in csv.DictReader(f):
                    cnt += 1
                    lm = (r.get("level_made") or "").strip()
                    if lm:
                        try:
                            val = float(lm)
                            levels.append(val)
                            if val > -1.0:
                                clipping += 1
                            elif val < -30.0:
                                too_quiet += 1
                        except ValueError:
                            pass
            sources.append({
                "key": csv_name,
                "name": csv_name,
                "category": "tabela dBFS",
                "source_kind": "csv",
                "priority": "primary",
                "tiles": cnt,
                "crops_est": 0,
                "pickupable_ignored": 0,
                "badge": "aprendido",
            })

    if clipping > 0:
        anomalies.append({
            "severity": "warn",
            "title": f"{clipping} amostra(s) acima de -1 dBFS",
            "reason": "Risco de clipping em picos de 50 ms.",
            "hint": "Ajuste com gen_sound_levels.py na aba Créditos / Áudio & QA.",
            "jump_tab": "ops",
            "jump_id": "gen_sound_levels_check",
        })
    if too_quiet > 0:
        anomalies.append({
            "severity": "info",
            "title": f"{too_quiet} amostra(s) abaixo de -30 dBFS",
            "reason": "Volume muito baixo comparado à mediana da casa.",
            "hint": "Revise a faixa em sfx_sources.csv.",
            "jump_tab": "study",
            "jump_id": "audio",
        })

    if extra_sources:
        sources.extend(extra_sources)

    bands: List[Dict[str, Any]] = [
        {"key": "audio_dbfs", "label": "Pico 50ms (level_made)", "unit": "dBFS", "house_p10": _pct(levels, 10) or -18.0, "house_p50": _pct(levels, 50) or -11.0, "house_p90": _pct(levels, 90) or -6.0, "ref_p10": -18.0, "ref_p50": -12.0, "ref_p90": -6.0},
    ]
    durs = _probe_durations(study_audio_paths) if study_audio_paths else []
    if durs:
        bands.append({"key": "audio_duration", "label": "Duração amostras externas", "unit": "s", "house_p10": _pct(durs, 10), "house_p50": _pct(durs, 50), "house_p90": _pct(durs, 90), "ref_p10": 0.2, "ref_p50": 1.2, "ref_p90": 4.0})

    summary = [
        {"label": "Scripts áudio", "value": str(sum(1 for s in sources if s["source_kind"] == "py"))},
        {"label": "Amostras dBFS", "value": str(len(levels))},
        {"label": "Mediana dBFS", "value": f"{_pct(levels, 50)}"},
        {"label": "Anomalias", "value": str(len(anomalies))},
    ]
    return {"summary": summary, "sources": sources, "bands": bands, "anomalies": anomalies}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Offline audio level & duration study")
    ap.add_argument("--repo", default=".", help="Repository root path")
    ap.add_argument("--study-dir", action="append", default=[], help="Optional read-only audio dir")
    ap.add_argument("--json", action="store_true", help="Output aggregated JSON profile")
    args = ap.parse_args(argv)
    audio_files: List[Path] = []
    for raw in args.study_dir:
        d = Path(raw).expanduser()
        if d.is_dir():
            for fp in sorted(d.iterdir()):
                if fp.is_file() and fp.suffix.lower() in (".ogg", ".wav", ".mp3"):
                    audio_files.append(fp)
    res = analyze(Path(args.repo).resolve(), study_audio_paths=audio_files)
    payload = {
        "schema": "cinders-study-audio/1",
        "domain": "audio",
        "privacy": "aggregated-stats-only-no-external-names",
        "summary": res["summary"],
        "bands": res["bands"],
        "sources_count": len(res["sources"]),
        "anomalies_count": len(res["anomalies"]),
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"audio: sources={payload['sources_count']} anomalies={payload['anomalies_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
