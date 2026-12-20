#!/usr/bin/env python3
"""Offline statistical learner for map screenshots (.png/.webp) and OTBM pickupable filter.

Pure Python stdlib by default (zero required third-party packages). Supports
8-bit PNG (grayscale, grayscale+alpha, RGB, RGBA, indexed/PLTE, filters 0-4)
without external libraries, and falls back to Pillow when available for .webp
or exotic PNG formats.

Only aggregated numbers leave this module (palette shares, luminance bands,
estimated open share, bright hotspot counts, pickupable item counts). Never
exports literal tile layouts, coordinates, or copied pixel patches.

Usage:
    python3 -I tools/forge/core/map_png_learn.py IMAGE [--sqm 32] [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import zlib
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

PNG_SIG = b"\x89PNG\r\n\x1a\n"
T_AREA, T_TILE, T_ITEM, T_HOUSETILE = 4, 5, 6, 14
A_TILEFLAGS, A_ITEM, A_HOUSE = 3, 9, 13
ESC, NODE_START, NODE_END = 0xFD, 0xFE, 0xFF


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(float(sorted_vals[0]), 2)
    idx = (len(sorted_vals) - 1) * (p / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = idx - lo
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac, 2)


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _decode_png_stdlib(data: bytes) -> Tuple[int, int, List[Tuple[int, int, int]]]:
    if not data.startswith(PNG_SIG):
        raise ValueError("Not a valid PNG signature")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    palette: List[Tuple[int, int, int]] = []
    idat = bytearray()
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = [(chunk[i], chunk[i + 1], chunk[i + 2]) for i in range(0, len(chunk) - 2, 3)]
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if width <= 0 or height <= 0:
        raise ValueError("Invalid PNG dimensions")
    if interlace != 0:
        raise ValueError("Interlaced PNG requires Pillow")
    if bit_depth != 8:
        raise ValueError(f"Unsupported PNG bit depth without Pillow: {bit_depth}")
    channels_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in channels_map:
        raise ValueError(f"Unsupported PNG color type: {color_type}")
    bpp = channels_map[color_type]
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    expected = (stride + 1) * height
    if len(raw) < expected:
        raise ValueError("Truncated PNG scanline data")
    prev = bytearray(stride)
    pixels: List[Tuple[int, int, int]] = []
    rpos = 0
    for _y in range(height):
        ftype = raw[rpos]
        rpos += 1
        row = bytearray(raw[rpos : rpos + stride])
        rpos += stride
        if ftype == 1:  # Sub
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, up, up_left)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"Invalid PNG filter type: {ftype}")
        prev = row
        if color_type == 2:  # RGB
            for x in range(0, stride, 3):
                pixels.append((row[x], row[x + 1], row[x + 2]))
        elif color_type == 6:  # RGBA
            for x in range(0, stride, 4):
                pixels.append((row[x], row[x + 1], row[x + 2]))
        elif color_type == 0:  # Gray
            for x in range(stride):
                g = row[x]
                pixels.append((g, g, g))
        elif color_type == 4:  # Gray+Alpha
            for x in range(0, stride, 2):
                g = row[x]
                pixels.append((g, g, g))
        elif color_type == 3:  # Indexed
            for x in range(stride):
                idx = row[x]
                pixels.append(palette[idx] if idx < len(palette) else (0, 0, 0))
    return width, height, pixels


def _load_image_rgb(path: Path, max_dim: int = 1024) -> Tuple[int, int, int, int, List[Tuple[int, int, int]]]:
    """Return (orig_w, orig_h, sampled_w, sampled_h, rgb_pixels)."""
    suffix = path.suffix.lower()
    raw = path.read_bytes()
    if suffix == ".png" and raw.startswith(PNG_SIG):
        try:
            w, h, px = _decode_png_stdlib(raw)
            step = max(1, (max(w, h) + max_dim - 1) // max_dim)
            if step == 1:
                return w, h, w, h, px
            sw = (w + step - 1) // step
            sh = (h + step - 1) // step
            sampled = [px[y * w + x] for y in range(0, h, step) for x in range(0, w, step)]
            return w, h, sw, sh, sampled
        except ValueError:
            pass
    try:
        from PIL import Image  # type: ignore
    except ImportError as exc:
        raise ValueError(f"Decoding {path.name} requires Pillow (not installed)") from exc
    with Image.open(path) as img:
        orig_w, orig_h = img.size
        rgb = img.convert("RGB")
        if max(orig_w, orig_h) > max_dim:
            ratio = max_dim / float(max(orig_w, orig_h))
            rgb = rgb.resize((max(1, int(orig_w * ratio)), max(1, int(orig_h * ratio))), Image.NEAREST)
        sw, sh = rgb.size
        return orig_w, orig_h, sw, sh, list(rgb.getdata())


def _luma(rgb: Tuple[int, int, int]) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def learn_image(path: Path, sqm_px: int = 32) -> Dict[str, Any]:
    """Extract aggregated statistical map cues from a PNG/WEBP screenshot."""
    if not (8 <= int(sqm_px) <= 128):
        raise ValueError("sqm_px must be between 8 and 128")
    sqm_px = int(sqm_px)
    orig_w, orig_h, sw, sh, pixels = _load_image_rgb(path)
    if not pixels:
        raise ValueError("Empty image")

    scale_x = sw / float(orig_w)
    scale_y = sh / float(orig_h)
    cell_w = max(2, int(round(sqm_px * scale_x)))
    cell_h = max(2, int(round(sqm_px * scale_y)))
    cols = max(1, sw // cell_w)
    rows = max(1, sh // cell_h)
    tiles_est = max(1, (orig_w // sqm_px or 1) * (orig_h // sqm_px or 1))

    lumas: List[float] = []
    qcounts: Counter[str] = Counter()
    stride = max(1, len(pixels) // 16384)
    for idx in range(0, len(pixels), stride):
        r, g, b = pixels[idx]
        lumas.append(_luma((r, g, b)))
        qr = min(240, (r // 16) * 16)
        qg = min(240, (g // 16) * 16)
        qb = min(240, (b // 16) * 16)
        qcounts[f"#{qr:02x}{qg:02x}{qb:02x}"] += 1

    lumas.sort()
    p10 = _percentile(lumas, 10)
    p50 = _percentile(lumas, 50)
    p90 = _percentile(lumas, 90)
    mean_luma = round(sum(lumas) / len(lumas), 2)
    total_q = sum(qcounts.values()) or 1
    palette_top = [
        {"hex": hex_c, "share": round(cnt / total_q, 4)}
        for hex_c, cnt in qcounts.most_common(8)
    ]

    # Cell-level open-floor vs obstacle/wall estimate and bright light hotspots.
    open_cells = 0
    light_cells = 0
    cell_contrasts: List[float] = []
    cell_count = 0
    for gy in range(rows):
        y0 = gy * cell_h
        y1 = min(sh, y0 + cell_h)
        for gx in range(cols):
            x0 = gx * cell_w
            x1 = min(sw, x0 + cell_w)
            cl: List[float] = []
            # Sample up to 16 points per cell for speed.
            step_y = max(1, (y1 - y0) // 4)
            step_x = max(1, (x1 - x0) // 4)
            for y in range(y0, y1, step_y):
                base = y * sw
                for x in range(x0, x1, step_x):
                    cl.append(_luma(pixels[base + x]))
            if not cl:
                continue
            c_mean = sum(cl) / len(cl)
            c_var = sum((v - c_mean) ** 2 for v in cl) / len(cl)
            c_std = c_var ** 0.5
            c_max = max(cl)
            c_min = min(cl)
            cell_contrasts.append(c_max - c_min)
            cell_count += 1
            if c_std < 22.0 and c_mean > 14.0:
                open_cells += 1
            if c_max >= 185.0 and c_max - c_mean >= 28.0:
                light_cells += 1

    open_share = round(open_cells / max(1, cell_count), 4)
    cell_contrast_mean = round(sum(cell_contrasts) / max(1, len(cell_contrasts)), 2)
    light_per100 = round(100.0 * light_cells / max(1, cell_count), 2)

    return {
        "name": path.name,
        "sha256": _sha256_file(path),
        "source_kind": path.suffix.lower().lstrip(".") or "png",
        "priority": "lower",
        "width": orig_w,
        "height": orig_h,
        "sqm_px": sqm_px,
        "tiles_estimated": tiles_est,
        "crops_est": max(1, ((orig_w // sqm_px or 1) * (orig_h // sqm_px or 1)) // 256 or 1),
        "mean_luma": mean_luma,
        "p10_luma": p10,
        "p50_luma": p50,
        "p90_luma": p90,
        "floor_wall_contrast": round(p90 - p10, 2),
        "cell_contrast_mean": cell_contrast_mean,
        "open_share_est": open_share,
        "light_points_per100": light_per100,
        "palette_top": palette_top,
        "pickupable_ignored": 0,
        "badge": "aprendido",
    }


def _unescape_otbm(buf: bytes) -> bytes:
    if ESC not in buf:
        return buf
    out = bytearray()
    i = 0
    n = len(buf)
    while i < n:
        b = buf[i]
        if b == ESC and i + 1 < n:
            out.append(buf[i + 1])
            i += 2
        else:
            out.append(b)
            i += 1
    return bytes(out)


def _skip_otbm_attr(raw: bytes, p: int) -> int:
    if p >= len(raw):
        return p
    attr = raw[p]
    p += 1
    if attr in (A_TILEFLAGS, A_HOUSE):
        return p + 4
    if attr == A_ITEM:
        return p + 2
    if attr in (1, 2, 10, 12, 17, 19, 21):  # string attrs (u16 len)
        if p + 2 > len(raw):
            return len(raw)
        ln = struct.unpack_from("<H", raw, p)[0]
        return p + 2 + ln
    if attr in (4, 5, 16, 18, 22):  # u16
        return p + 2
    if attr in (6, 7, 14, 15, 20):  # u8
        return p + 1
    if attr == 8:  # teleport x,y,z (u16,u16,u8)
        return p + 5
    if attr == 11:  # spawn radius / depot id etc.
        return p + 2
    return len(raw)


def inspect_otbm_pickupable(otbm_path: Path, pickupable_ids: Optional[Set[int]] = None) -> Dict[str, Any]:
    """Pure-stdlib OTBM stream scan returning aggregated tile/crop/pickupable counts only."""
    pickup = pickupable_ids or set()
    data = otbm_path.read_bytes()
    n = len(data)
    if n < 6:
        raise ValueError("OTBM file too short")
    # Skip 4-byte OTBM identifier header.
    i = 4
    stack: List[Tuple[int, bytearray]] = []
    area_x = area_y = area_z = 0
    tiles = 0
    total_items = 0
    pickup_ignored = 0
    pickup_counts: Counter[int] = Counter()
    crops: Set[Tuple[int, int, int]] = set()

    def _on_node_start(ntype: int, payload: bytes) -> None:
        nonlocal area_x, area_y, area_z, tiles, total_items, pickup_ignored
        raw = _unescape_otbm(payload)
        if ntype == T_AREA and len(raw) >= 5:
            area_x, area_y, area_z = struct.unpack_from("<HHB", raw, 0)
        elif ntype in (T_TILE, T_HOUSETILE) and len(raw) >= 2:
            tx = area_x + raw[0]
            ty = area_y + raw[1]
            tiles += 1
            crops.add((tx // 32, ty // 32, area_z))
            p = 6 if ntype == T_HOUSETILE else 2
            while p < len(raw):
                attr = raw[p]
                if attr == A_ITEM and p + 3 <= len(raw):
                    iid = struct.unpack_from("<H", raw, p + 1)[0]
                    total_items += 1
                    if iid in pickup:
                        pickup_ignored += 1
                        pickup_counts[iid] += 1
                    p += 3
                else:
                    nxt = _skip_otbm_attr(raw, p)
                    if nxt <= p:
                        break
                    p = nxt
        elif ntype == T_ITEM and len(raw) >= 2:
            iid = struct.unpack_from("<H", raw, 0)[0]
            total_items += 1
            if iid in pickup:
                pickup_ignored += 1
                pickup_counts[iid] += 1

    # Walk raw node stream decoding only node headers before nested children.
    flushed: List[bool] = []
    while i < n:
        b = data[i]
        if b == ESC and i + 1 < n:
            if stack and not flushed[-1]:
                stack[-1][1].append(b)
                stack[-1][1].append(data[i + 1])
            i += 2
            continue
        if b == NODE_START:
            if stack and not flushed[-1]:
                _on_node_start(stack[-1][0], bytes(stack[-1][1]))
                flushed[-1] = True
            i += 1
            if i < n:
                ntype = data[i]
                if ntype == ESC and i + 1 < n:
                    i += 1
                    ntype = data[i]
                stack.append((ntype, bytearray()))
                flushed.append(False)
                i += 1
            continue
        if b == NODE_END:
            if stack:
                ntype, buf = stack.pop()
                was_flushed = flushed.pop()
                if not was_flushed:
                    _on_node_start(ntype, bytes(buf))
            i += 1
            continue
        if stack and not flushed[-1]:
            stack[-1][1].append(b)
        i += 1

    return {
        "name": otbm_path.name,
        "sha256": _sha256_file(otbm_path),
        "source_kind": "otbm",
        "priority": "primary",
        "tiles": tiles,
        "crops_est": len(crops),
        "total_items": total_items,
        "pickupable_ignored": pickup_ignored,
        "pickupable_top": [{"id": iid, "count": cnt} for iid, cnt in pickup_counts.most_common(10)],
        "badge": "aprendido",
    }


def aggregate_png_profiles(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not items:
        return {"count": 0, "metrics": {}}
    keys = ("mean_luma", "p10_luma", "p50_luma", "p90_luma", "floor_wall_contrast", "open_share_est", "light_points_per100")
    metrics: Dict[str, Dict[str, float]] = {}
    for k in keys:
        vals = sorted(float(x.get(k, 0.0)) for x in items if x.get("source_kind") != "otbm")
        if vals:
            metrics[k] = {
                "p10": _percentile(vals, 10),
                "p50": _percentile(vals, 50),
                "p90": _percentile(vals, 90),
            }
    return {"count": len(items), "metrics": metrics}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Offline PNG/WEBP map screenshot learner (lower priority).")
    parser.add_argument("image", help="Path to local .png or .webp map screenshot.")
    parser.add_argument("--sqm", type=int, default=32, help="Pixels per sqm (default: 32).")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    profile = learn_image(Path(args.image), sqm_px=args.sqm)
    if args.json:
        print(json.dumps(profile, indent=2, ensure_ascii=False))
    else:
        print(
            f"{profile['name']}: {profile['width']}x{profile['height']}px ({profile['sqm_px']}px/sqm, "
            f"~{profile['tiles_estimated']} tiles) contrast={profile['floor_wall_contrast']} "
            f"open={profile['open_share_est']:.2f} lights/100={profile['light_points_per100']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
