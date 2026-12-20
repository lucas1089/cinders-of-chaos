#!/usr/bin/env python3
"""Official Cinders of Chaos Sprite Quality Gate (owner 2026-12-20).

Golden references: class_redraw (e.g. necromancer_m), drive_redraw/plaguemedic,
and banana_monsters/crimsonlich. Owner art owner_monsters/ghoulshaman is
explicitly excluded as a quality reference (2,138 painted colours, rim_dark 0.34,
bottom-biased lighting, craft_check FAIL 4/16).

Checks 6 rules:
  1. palette_alpha  palette <= 48 colours (walk S), hard alpha (0 soft px), 0 #FF00FF leak
  2. framing        0 clipped frames (border touch), 0 empty frames, margin_r <= 12 on outfit_2
  3. oblique_lean   S or E in 9..26 px (O728), all 4 dirs >= 9 px (sweet spot 14..22 advisory)
  4. angles         PCA axis_deg in 105..155 on S/E/N/W, W not horizontal mirror of E (flipIoU <= 0.85)
  5. craft_bar      lit_x <= -10, luma_p95 >= 140, rim_dark >= 0.75, craft_check PASS
  6. animation      walk 8f (equal_frames 0, change 0.40..0.85, closure 0.65..1.60, feet_span <= 4,
                    no >2px upward heel jump); idle >= 4f when present (distinct >= 3, consec_eq 0,
                    feet_span <= 2, visible breath top_bob >= 1 or height_span >= 1)

Usage:
  python3 -I client/tools/sprites/sprite_gate.py --input PATH [--idle PATH] [--idle-dir S]
      [--format auto|dir|class_redraw|nb3] [--kind outfit_2|outfit_3] [--cell N]
      [--strict-all-dirs] [--json]
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import oblique_lean  # noqa: E402

sys.path.insert(0, str(HERE / "nb3"))
import stabilize_strip  # noqa: E402

DIRS = ("S", "E", "N", "W")
DIR_NAMES = {"S": "south", "E": "east", "N": "north", "W": "west"}

# Gate thresholds (derived from class_redraw, plaguemedic, crimsonlich)
MAX_COLOURS_WALK_S = 48
MAX_MARGIN_R_OUTFIT2 = 12
LEAN_MIN = 9.0
LEAN_MAX = 26.0
LEAN_SWEET = (14.0, 22.0)
AXIS_MIN = 105.0
AXIS_MAX = 155.0
MAX_MIRROR_FLIP_IOU = 0.85
MAX_LIT_X_S = -10.0
MIN_LUMA_P95_S = 140.0
MIN_RIM_DARK_S = 0.75
CHANGE_BAND = (0.40, 0.85)
CLOSURE_BAND = (0.65, 1.60)
MAX_FEET_SPAN_WALK = 4
MIN_HEEL_DELTA = -2
MAX_FEET_SPAN_IDLE = 2


def detect_format(path: Path, fmt: str) -> str:
    if fmt != "auto":
        return fmt
    if path.is_dir():
        return "dir"
    with Image.open(path) as im:
        w, h = im.size
    if w == 512 and h == 576:
        return "class_redraw"
    if w == h * 2:
        return "nb3"
    raise ValueError(f"Cannot auto-detect format for {path} ({w}x{h}); pass --format.")


def load_sprite(path: Path, fmt: str, cell_override=None, idle_path=None, idle_dir="S"):
    walk = {}
    idle = {}
    stand = {}
    if fmt == "dir":
        cell = cell_override
        for d in DIRS:
            name = DIR_NAMES[d]
            wdir = path / "walk" / name
            wfiles = sorted(wdir.glob("frame_*.png"))
            if not wfiles:
                raise FileNotFoundError(f"Missing walk frames in {wdir}")
            walk[d] = [np.array(Image.open(f).convert("RGBA")) for f in wfiles]
            if cell is None:
                cell = walk[d][0].shape[0]
            sp = path / f"{name}.png"
            stand[d] = np.array(Image.open(sp).convert("RGBA")) if sp.is_file() else walk[d][0]
            idir = path / "idle" / name
            if idir.is_dir():
                ifiles = sorted(idir.glob("frame_*.png"))
                if ifiles:
                    idle[d] = [np.array(Image.open(f).convert("RGBA")) for f in ifiles]
    elif fmt == "class_redraw":
        arr = np.array(Image.open(path).convert("RGBA"))
        cell = cell_override or 64
        col_map = {"N": 0, "E": 1, "S": 2, "W": 3}
        for d, c in col_map.items():
            stand[d] = arr[0:cell, c * cell:(c + 1) * cell]
            walk[d] = [arr[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell] for r in range(1, 9)]
    elif fmt == "nb3":
        arr = np.array(Image.open(path).convert("RGBA"))
        cell = cell_override or (arr.shape[0] // 4)
        row_map = {"S": 0, "E": 1, "N": 2, "W": 3}
        for d, r in row_map.items():
            frames = [arr[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell] for c in range(arr.shape[1] // cell)]
            walk[d] = frames
            stand[d] = frames[0]
    else:
        raise ValueError(f"Unknown format: {fmt}")

    if idle_path is not None:
        iarr = np.array(Image.open(idle_path).convert("RGBA"))
        if iarr.shape[0] == cell * 4 and iarr.shape[1] >= cell * 4:
            row_map = {"S": 0, "E": 1, "N": 2, "W": 3}
            n = iarr.shape[1] // cell
            for d, r in row_map.items():
                idle[d] = [iarr[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell] for c in range(n)]
        else:
            n = iarr.shape[1] // cell
            idle[idle_dir] = [iarr[0:cell, c * cell:(c + 1) * cell] for c in range(n)]

    return walk, idle, stand, int(cell)


def pca_axis(arr):
    m = arr[..., 3] >= 128
    ys, xs = np.where(m)
    if len(ys) < 10:
        return None
    pts = np.stack([xs - xs.mean(), ys - ys.mean()], axis=1)
    vals, vecs = np.linalg.eigh(np.cov(pts, rowvar=False))
    v = vecs[:, np.argmax(vals)]
    if v[1] > 0:
        v = -v
    ang = float(np.degrees(np.arctan2(-v[1], v[0])))
    if ang < 0:
        ang += 180.0
    return ang


def flip_iou(a, b):
    ma = np.fliplr(a[..., 3] >= 128)
    mb = b[..., 3] >= 128
    u = int((ma | mb).sum())
    return float((ma & mb).sum() / u) if u else 0.0


def run_craft_check(frames, kind, cell):
    h, w = frames[0].shape[:2]
    strip = np.zeros((h, w * len(frames), 4), np.uint8)
    for i, f in enumerate(frames):
        strip[:, i * w:(i + 1) * w] = f
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        Image.fromarray(strip, "RGBA").save(tf.name)
        meas = subprocess.run(
            [sys.executable, "-I", str(HERE / "craft_check.py"), "measure", "--kind", kind, "--cell", str(cell), tf.name],
            capture_output=True, text=True, check=True,
        )
        chk = subprocess.run(
            [sys.executable, "-I", str(HERE / "craft_check.py"), "check", "--kind", kind, "--cell", str(cell), tf.name],
            capture_output=True, text=True, check=False,
        )
    Path(tf.name).unlink(missing_ok=True)
    return json.loads(meas.stdout)["metrics"], chk.returncode, chk.stdout.strip()


def evaluate_sprite(path, fmt="auto", kind=None, cell_override=None, idle_path=None, idle_dir="S", strict_all_dirs=False):
    path = Path(path)
    fmt = detect_format(path, fmt)
    walk, idle, stand, cell = load_sprite(path, fmt, cell_override=cell_override, idle_path=idle_path, idle_dir=idle_dir)
    if kind is None:
        kind = "outfit_2" if cell <= 64 else "outfit_3"

    fails = []
    warns = []

    def fail(rule, msg):
        fails.append({"rule": rule, "detail": msg})

    def warn(rule, msg):
        warns.append({"rule": rule, "detail": msg})

    # 1. Palette & Alpha
    all_walk_s = np.concatenate(walk["S"], axis=1)
    opq_s = all_walk_s[..., 3] >= 128
    colours_walk_s = int(len(np.unique(all_walk_s[..., :3][opq_s].reshape(-1, 3), axis=0))) if opq_s.any() else 0
    soft_alpha_px = 0
    magenta_px = 0
    for d in DIRS:
        for f in walk[d]:
            a = f[..., 3]
            soft_alpha_px += int(((a > 0) & (a < 255)).sum())
            m = a >= 128
            magenta_px += int((m & (f[..., 0] > 180) & (f[..., 2] > 170) & (f[..., 1] < 90)).sum())
    if colours_walk_s > MAX_COLOURS_WALK_S:
        fail("palette_alpha", f"walk S has {colours_walk_s} colours (> {MAX_COLOURS_WALK_S})")
    if soft_alpha_px > 0:
        fail("palette_alpha", f"soft alpha pixels found: {soft_alpha_px} (must be 0)")
    if magenta_px > 0:
        fail("palette_alpha", f"magenta chroma-key leak pixels: {magenta_px} (must be 0)")

    # 2. Framing & Clips
    clip_frames = []
    empty_frames = []
    for d in DIRS:
        for i, f in enumerate(walk[d]):
            m = f[..., 3] > 0
            if not m.any():
                empty_frames.append(f"{d}{i}")
                continue
            if m[0, :].any() or m[-1, :].any() or m[:, 0].any() or m[:, -1].any():
                clip_frames.append(f"{d}{i}")
    if empty_frames:
        fail("framing", f"empty walk frames: {empty_frames}")
    if clip_frames:
        fail("framing", f"border-clipped walk frames ({len(clip_frames)}): {clip_frames[:8]}")

    ys_s, xs_s = np.where(stand["S"][..., 3] > 0)
    margin_r_s = int((cell - 1) - xs_s.max()) if len(xs_s) else cell
    if kind == "outfit_2" and margin_r_s > MAX_MARGIN_R_OUTFIT2:
        fail("framing", f"outfit_2 stand S margin_r={margin_r_s} px (> {MAX_MARGIN_R_OUTFIT2})")

    # 3. Oblique Lean (O728 + no negative N/W)
    leans = {}
    for d in DIRS:
        ln = oblique_lean.lean(stand[d])
        leans[d] = round(float(ln), 2) if ln is not None else None
    se_in_band = any(leans[d] is not None and LEAN_MIN <= leans[d] <= LEAN_MAX for d in ("S", "E"))
    if not se_in_band:
        fail("oblique_lean", f"neither S ({leans['S']}) nor E ({leans['E']}) in {LEAN_MIN}..{LEAN_MAX} px")
    for d in DIRS:
        if leans[d] is None or leans[d] < LEAN_MIN:
            fail("oblique_lean", f"{d} lean={leans[d]} px (< {LEAN_MIN} px)")
        elif not (LEAN_SWEET[0] <= leans[d] <= LEAN_SWEET[1]):
            msg = f"{d} lean={leans[d]} px outside sweet spot {LEAN_SWEET[0]}..{LEAN_SWEET[1]} px"
            if strict_all_dirs:
                fail("oblique_lean", msg)
            else:
                warn("oblique_lean", msg)

    # 4. Angles & Non-Mirroring
    axes = {}
    for d in DIRS:
        ax = pca_axis(stand[d])
        axes[d] = round(ax, 1) if ax is not None else None
        if ax is None or not (AXIS_MIN <= ax <= AXIS_MAX):
            fail("angles", f"{d} axis_deg={axes[d]} outside {AXIS_MIN}..{AXIS_MAX}")
    mirror_iou = round(flip_iou(stand["E"], stand["W"]), 3)
    if mirror_iou > MAX_MIRROR_FLIP_IOU:
        fail("angles", f"W mirrors E (flip_h IoU={mirror_iou} > {MAX_MIRROR_FLIP_IOU})")

    # 5. Light, Contrast, Outline & Craft Bar
    ms, cc_rc, cc_out = run_craft_check(walk["S"], kind, cell)
    lit_x = ms.get("lit_x")
    luma_p95 = ms.get("luma_p95")
    rim_dark = ms.get("rim_dark")
    if lit_x is None or lit_x > MAX_LIT_X_S:
        fail("craft_bar", f"lit_x S={lit_x} (must be <= {MAX_LIT_X_S})")
    if luma_p95 is None or luma_p95 < MIN_LUMA_P95_S:
        fail("craft_bar", f"luma_p95 S={luma_p95} (< {MIN_LUMA_P95_S})")
    if rim_dark is None or rim_dark < MIN_RIM_DARK_S:
        fail("craft_bar", f"rim_dark S={rim_dark} (< {MIN_RIM_DARK_S})")
    if cc_rc != 0:
        first_line = cc_out.splitlines()[0] if cc_out else "FAIL"
        fail("craft_bar", f"craft_check {first_line}")

    # 6. Animation (Walk 8f + Idle 4f when present)
    walk_anim = {}
    for d in DIRS:
        if len(walk[d]) != 8:
            fail("animation", f"walk {d} has {len(walk[d])} frames (expected 8)")
    for d in ("S", "E"):
        md, _, _ = run_craft_check(walk[d], kind, cell) if d == "E" else (ms, cc_rc, cc_out)
        eq = md.get("equal_frames", 0)
        chg = md.get("change")
        clo = md.get("closure")
        qc = stabilize_strip.measure_strip_qc(np.concatenate(walk[d], axis=1), cell)
        y1s = [y for y in qc["y1PerFrame"] if y is not None]
        feet_span = (max(y1s) - min(y1s)) if y1s else 0
        f45 = qc.get("footPlantF4toF5Px", 0) or 0
        f81 = qc.get("footPlantF8toF1Px", 0) or 0
        walk_anim[d] = {
            "equal_frames": eq,
            "change": chg,
            "closure": clo,
            "feet_span": feet_span,
            "f45": f45,
            "f81": f81,
        }
        if eq > 0:
            fail("animation", f"walk {d} has {eq} consecutive equal frames")
        if chg is None or not (CHANGE_BAND[0] <= chg <= CHANGE_BAND[1]):
            fail("animation", f"walk {d} change={chg} outside {CHANGE_BAND[0]}..{CHANGE_BAND[1]}")
        if clo is None or not (CLOSURE_BAND[0] <= clo <= CLOSURE_BAND[1]):
            fail("animation", f"walk {d} closure={clo} outside {CLOSURE_BAND[0]}..{CLOSURE_BAND[1]}")
        if feet_span > MAX_FEET_SPAN_WALK:
            fail("animation", f"walk {d} feet_span={feet_span} px (> {MAX_FEET_SPAN_WALK})")
        if f45 < MIN_HEEL_DELTA or f81 < MIN_HEEL_DELTA:
            fail("animation", f"walk {d} upward heel jump f45={f45} f81={f81} (< {MIN_HEEL_DELTA})")

    idle_anim = {}
    max_feet_idle = MAX_FEET_SPAN_IDLE if cell <= 96 else 6
    for d, fs in sorted(idle.items()):
        if len(fs) < 4:
            fail("animation", f"idle {d} has {len(fs)} frames (< 4)")
            continue
        ys = [int(np.where(f[..., 3] > 0)[0].max()) for f in fs if (f[..., 3] > 0).any()]
        ts = [int(np.where(f[..., 3] > 0)[0].min()) for f in fs if (f[..., 3] > 0).any()]
        hs = [y - t + 1 for y, t in zip(ys, ts)]
        feet_span = (max(ys) - min(ys)) if ys else 0
        top_bob = (max(ts) - min(ts)) if ts else 0
        h_span = (max(hs) - min(hs)) if hs else 0
        distinct = len({f.tobytes() for f in fs})
        consec_eq = sum(1 for i in range(len(fs)) if np.array_equal(fs[i], fs[(i + 1) % len(fs)]))
        idle_anim[d] = {
            "frames": len(fs),
            "distinct": distinct,
            "consec_eq": consec_eq,
            "feet_span": feet_span,
            "top_bob": top_bob,
            "h_span": h_span,
        }
        if distinct < 3:
            fail("animation", f"idle {d} distinct={distinct} (< 3; static or A B B B twitch)")
        if consec_eq > 0:
            fail("animation", f"idle {d} has {consec_eq} consecutive identical frames")
        if feet_span > max_feet_idle:
            fail("animation", f"idle {d} feet_span={feet_span} px (> {max_feet_idle})")
        if top_bob < 1 and h_span < 1:
            fail("animation", f"idle {d} no visible breath (top_bob={top_bob}, h_span={h_span})")

    return {
        "input": str(path),
        "format": fmt,
        "kind": kind,
        "cell": cell,
        "pass": len(fails) == 0,
        "fails": fails,
        "warns": warns,
        "metrics": {
            "colours_walk_S": colours_walk_s,
            "soft_alpha_px": soft_alpha_px,
            "magenta_px": magenta_px,
            "clip_frames": len(clip_frames),
            "empty_frames": len(empty_frames),
            "margin_r_S": margin_r_s,
            "lean": leans,
            "axis_deg": axes,
            "mirror_flip_iou": mirror_iou,
            "lit_x_S": lit_x,
            "luma_p95_S": luma_p95,
            "rim_dark_S": rim_dark,
            "craft_check_rc": cc_rc,
            "walk_anim": walk_anim,
            "idle_anim": idle_anim,
        },
    }


def main():
    ap = argparse.ArgumentParser(description="Official Cinders of Chaos sprite quality gate.")
    ap.add_argument("--input", required=True, help="Sprite directory, class_redraw PNG, or NB3 4-dir sheet PNG")
    ap.add_argument("--format", default="auto", choices=("auto", "dir", "class_redraw", "nb3"))
    ap.add_argument("--kind", default=None, choices=("outfit_2", "outfit_3"))
    ap.add_argument("--cell", type=int, default=None)
    ap.add_argument("--idle", default=None, help="Optional idle 4x4 sheet or 1x4 strip PNG")
    ap.add_argument("--idle-dir", default="S", choices=DIRS)
    ap.add_argument("--strict-all-dirs", action="store_true", help="Fail if any direction leaves the 14..22 px lean sweet spot")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    res = evaluate_sprite(
        args.input,
        fmt=args.format,
        kind=args.kind,
        cell_override=args.cell,
        idle_path=args.idle,
        idle_dir=args.idle_dir,
        strict_all_dirs=args.strict_all_dirs,
    )
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        status = "PASS" if res["pass"] else "FAIL"
        m = res["metrics"]
        print(
            f"{status}  {res['input']}  [{res['format']} {res['kind']} {res['cell']}px]  "
            f"col={m['colours_walk_S']} lean={m['lean']} rim={m['rim_dark_S']} luma95={m['luma_p95_S']} litX={m['lit_x_S']} mirror={m['mirror_flip_iou']}"
        )
        for f in res["fails"]:
            print(f"  FAIL [{f['rule']}] {f['detail']}")
        for w in res["warns"]:
            print(f"  WARN [{w['rule']}] {w['detail']}")
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
