#!/usr/bin/env python3
"""Offline art and UI design-system analyzer for Cinders Forge (§10.2).

Reads docs/UI_DESIGN_SYSTEM.md palette tokens and client/tools/gen_*.py scripts.
Computes WCAG AA contrast ratios, CIE relative luminance, approximate Lab lightness,
60/30/10 luminance bucket proportions, and optional PNG/WebP sampling from read-only
study directories (Pillow optional; pure stdlib fallback).

CLI:
  python3 -I tools/forge/core/art_study.py --repo . [--study-dir DIR ...] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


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


def hex_to_rgb(hex_color: str) -> Optional[Tuple[int, int, int]]:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        return None
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return None


def hex_to_rel_lum(hex_color: str) -> Optional[float]:
    rgb = hex_to_rgb(hex_color)
    if rgb is None:
        return None

    def _lin(c: int) -> float:
        x = c / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    return 0.2126 * _lin(rgb[0]) + 0.7152 * _lin(rgb[1]) + 0.0722 * _lin(rgb[2])


def rel_lum_to_lab_l(lum: float) -> float:
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    fy = lum ** (1.0 / 3.0) if lum > eps else (kappa * lum + 16.0) / 116.0
    return round(max(0.0, min(100.0, 116.0 * fy - 16.0)), 2)


def wcag_contrast(fg: str, bg: str) -> float:
    l1 = hex_to_rel_lum(fg)
    l2 = hex_to_rel_lum(bg)
    if l1 is None or l2 is None:
        return 0.0
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _sample_image_lumas(paths: Sequence[Path], max_files: int = 24) -> Tuple[List[float], List[float]]:
    """Return (median lumas 0..100, foreground/background separation deltas)."""
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        Image = None  # type: ignore
    medians: List[float] = []
    seps: List[float] = []
    for fp in paths[:max_files]:
        vals: List[float] = []
        if Image is not None:
            try:
                with Image.open(fp) as im:
                    rgb = im.convert("RGB").resize((32, 32))
                    raw = rgb.tobytes()
                for i in range(0, len(raw), 3):
                    r, g, b = raw[i], raw[i + 1], raw[i + 2]
                    vals.append((0.2126 * r + 0.7152 * g + 0.0722 * b) * (100.0 / 255.0))
            except Exception:
                vals = []
        elif fp.suffix.lower() == ".png":
            try:
                from . import map_png_learn
                w, h, px = map_png_learn._decode_png_stdlib(fp.read_bytes())
                step = max(1, (max(w, h) + 31) // 32)
                for y in range(0, h, step):
                    base = y * w
                    for x in range(0, w, step):
                        r, g, b = px[base + x]
                        vals.append((0.2126 * r + 0.7152 * g + 0.0722 * b) * (100.0 / 255.0))
            except Exception:
                vals = []
        if vals:
            medians.append(_pct(vals, 50))
            seps.append(round(_pct(vals, 90) - _pct(vals, 10), 2))
    return medians, seps


def analyze(
    repo: Path,
    extra_sources: Optional[List[Dict[str, Any]]] = None,
    study_image_paths: Optional[Sequence[Path]] = None,
) -> Dict[str, Any]:
    sources: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    contrasts: List[float] = []
    lab_ls: List[float] = []
    bucket_dark = 0
    bucket_mid = 0
    bucket_accent = 0

    tools_dir = repo / "client" / "tools"
    ui_scripts = sorted(tools_dir.glob("gen_*.py")) if tools_dir.is_dir() else []
    for sp in ui_scripts[:25]:
        sources.append({
            "key": sp.name,
            "name": sp.name,
            "category": "gerador UI",
            "source_kind": "py",
            "priority": "primary",
            "tiles": 1,
            "crops_est": 0,
            "pickupable_ignored": 0,
            "badge": "aprendido",
        })

    tokens_file = repo / "docs" / "UI_DESIGN_SYSTEM.md"
    colors: Dict[str, str] = {}
    if tokens_file.is_file():
        txt = tokens_file.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"\|\s*`([^`]+)`\s*\|\s*`(#[0-9a-fA-F]{6})`\s*\|", txt):
            colors[m.group(1)] = m.group(2)

    for hx in colors.values():
        lum = hex_to_rel_lum(hx)
        if lum is None:
            continue
        lstar = rel_lum_to_lab_l(lum)
        lab_ls.append(lstar)
        if lstar < 35.0:
            bucket_dark += 1
        elif lstar < 70.0:
            bucket_mid += 1
        else:
            bucket_accent += 1

    bg = colors.get("surface.base", "#161310")
    for fg_key in ("text.primary", "text.secondary", "text.muted", "text.disabled"):
        fg = colors.get(fg_key)
        if fg:
            ratio = wcag_contrast(fg, bg)
            contrasts.append(ratio)
            if fg_key != "text.disabled" and ratio < 4.5:
                anomalies.append({
                    "severity": "warn",
                    "title": f"Contraste {fg_key} ({ratio}:1)",
                    "reason": f"{fg} sobre {bg} ficou abaixo do WCAG AA (4.5:1).",
                    "hint": "Revise o token em docs/UI_DESIGN_SYSTEM.md.",
                    "jump_tab": "study",
                    "jump_id": "art_ui",
                })

    img_paths = list(study_image_paths or [])
    img_lumas, img_seps = _sample_image_lumas(img_paths) if img_paths else ([], [])

    if extra_sources:
        sources.extend(extra_sources)

    total_tok = max(1, bucket_dark + bucket_mid + bucket_accent)
    dark_pct = round(100.0 * bucket_dark / total_tok, 1) if colors else 0.0
    mid_pct = round(100.0 * bucket_mid / total_tok, 1) if colors else 0.0
    acc_pct = round(100.0 * bucket_accent / total_tok, 1) if colors else 0.0

    bands: List[Dict[str, Any]] = [
        {"key": "wcag_contrast", "label": "Contraste texto/fundo", "unit": "×", "house_p10": _pct(contrasts, 10) or 4.5, "house_p50": _pct(contrasts, 50) or 7.2, "house_p90": _pct(contrasts, 90) or 14.0, "ref_p10": 4.5, "ref_p50": 7.0, "ref_p90": 15.0},
    ]
    if lab_ls:
        bands.append({"key": "token_lab_l", "label": "Luminância Lab L* (tokens)", "unit": "L*", "house_p10": _pct(lab_ls, 10), "house_p50": _pct(lab_ls, 50), "house_p90": _pct(lab_ls, 90), "ref_p10": 8.0, "ref_p50": 35.0, "ref_p90": 85.0})
    if img_lumas:
        bands.append({"key": "img_luma", "label": "Luminância mediana (imagens)", "unit": "L*", "house_p10": _pct(img_lumas, 10), "house_p50": _pct(img_lumas, 50), "house_p90": _pct(img_lumas, 90), "ref_p10": 12.0, "ref_p50": 28.0, "ref_p90": 52.0})
        bands.append({"key": "img_sep", "label": "Separação figura/fundo (p90-p10)", "unit": "L*", "house_p10": _pct(img_seps, 10), "house_p50": _pct(img_seps, 50), "house_p90": _pct(img_seps, 90), "ref_p10": 20.0, "ref_p50": 40.0, "ref_p90": 68.0})

    summary = [
        {"label": "Geradores UI", "value": str(len(ui_scripts))},
        {"label": "Tokens lidos", "value": str(len(colors))},
        {"label": "Contraste p50", "value": f"{_pct(contrasts, 50)}:1"},
        {"label": "Alertas AA", "value": str(len(anomalies))},
    ]
    if colors:
        summary.append({"label": "60/30/10 L*", "value": f"{int(dark_pct)}/{int(mid_pct)}/{int(acc_pct)}%"})

    return {"summary": summary, "sources": sources, "bands": bands, "anomalies": anomalies}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Offline art & UI palette study")
    ap.add_argument("--repo", default=".", help="Repository root path")
    ap.add_argument("--study-dir", action="append", default=[], help="Optional read-only image dir")
    ap.add_argument("--json", action="store_true", help="Output aggregated JSON profile")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    imgs: List[Path] = []
    for raw in args.study_dir:
        d = Path(raw).expanduser()
        if d.is_dir():
            for fp in sorted(d.iterdir()):
                if fp.is_file() and fp.suffix.lower() in (".png", ".webp"):
                    imgs.append(fp)
    res = analyze(repo, study_image_paths=imgs)
    payload = {
        "schema": "cinders-study-art_ui/1",
        "domain": "art_ui",
        "privacy": "aggregated-stats-only-no-external-names",
        "summary": res["summary"],
        "bands": res["bands"],
        "sources_count": len(res["sources"]),
        "anomalies_count": len(res["anomalies"]),
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"art_ui: sources={payload['sources_count']} anomalies={payload['anomalies_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
