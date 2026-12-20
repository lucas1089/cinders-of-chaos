#!/usr/bin/env python3
"""Offline tests for the official Cinders of Chaos sprite quality gate (sprite_gate.py)."""
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sprite_gate  # noqa: E402


def save_nb3(path, rows_frames, cell=64):
    sheet = np.zeros((cell * 4, cell * 8, 4), np.uint8)
    for r, frames in enumerate(rows_frames):
        for c, f in enumerate(frames):
            sheet[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell] = f
    Image.fromarray(sheet, "RGBA").save(path)


def make_upright_frame(phase, cell=64):
    f = np.zeros((cell, cell, 4), np.uint8)
    shift = -1 if phase % 2 else 0
    for y in range(12 + shift, 56):
        for x in range(22, 42):
            if y in (12 + shift, 55) or x in (22, 41):
                f[y, x] = (12, 12, 16, 255)
            elif y < 28 + shift:
                f[y, x] = (180, 180, 190, 255) if x < 30 else (40, 40, 50, 255)
            else:
                f[y, x] = (60, 56, 68, 255)
    # alternate tiny leg pixel for step diff
    if phase % 2 == 0:
        f[50:55, 24:28] = (20, 20, 24, 255)
    else:
        f[50:55, 36:40] = (20, 20, 24, 255)
    return f


def make_oblique_frame(phase, cell=64, clip_top=False):
    f = np.zeros((cell, cell, 4), np.uint8)
    for i in range(36):
        y = 20 + i
        cx = int(26 + i * 0.65)
        for dx in range(-8, 9):
            x = cx + dx
            if 0 <= y < cell and 0 <= x < cell:
                if abs(dx) == 8 or i in (0, 35):
                    f[y, x] = (10, 10, 14, 255)
                elif dx < -2:
                    f[y, x] = (195, 190, 180, 255) if (i + phase) % 3 else (150, 145, 140, 255)
                else:
                    f[y, x] = (46, 44, 56, 255)
    if clip_top:
        f[0, 25:30] = (12, 12, 16, 255)
    return f


def main():
    art = HERE / "art_import"

    # 1. Golden references MUST PASS
    for rel, fmt in [
        ("class_redraw/necromancer_m.png", "class_redraw"),
        ("drive_redraw/plaguemedic", "dir"),
        ("banana_monsters/crimsonlich", "dir"),
    ]:
        res = sprite_gate.evaluate_sprite(art / rel, fmt=fmt)
        assert res["pass"], f"golden ref {rel} failed: {res['fails']}"

    # 2. Explicitly discarded reference MUST FAIL (palette_alpha + craft_bar)
    ghoul = sprite_gate.evaluate_sprite(art / "owner_monsters/ghoulshaman", fmt="dir")
    assert not ghoul["pass"], "ghoulshaman must fail official sprite gate"
    rules = {f["rule"] for f in ghoul["fails"]}
    assert "palette_alpha" in rules and "craft_bar" in rules, f"unexpected ghoulshaman rules: {rules}"

    # 3. Synthetic negative cases
    with tempfile.TemporaryDirectory(prefix="sprite-gate-") as tmp:
        # 3a. Upright sheet fails oblique_lean and angles
        upright_p = os.path.join(tmp, "upright.png")
        row_u = [make_upright_frame(i) for i in range(8)]
        save_nb3(upright_p, [row_u, row_u, row_u, row_u])
        ru = sprite_gate.evaluate_sprite(upright_p, fmt="nb3")
        assert not ru["pass"]
        urules = {f["rule"] for f in ru["fails"]}
        assert "oblique_lean" in urules and "angles" in urules, f"upright missing expected rules: {urules}"

        # 3b. Mirrored W <- flip_h(E) fails mirror check and W lean
        mir_p = os.path.join(tmp, "mirrored.png")
        row_e = [make_oblique_frame(i) for i in range(8)]
        row_w_mir = [np.fliplr(f) for f in row_e]
        save_nb3(mir_p, [row_e, row_e, row_e, row_w_mir])
        rm = sprite_gate.evaluate_sprite(mir_p, fmt="nb3")
        assert not rm["pass"]
        assert any("mirrors E" in f["detail"] for f in rm["fails"]), f"mirror check missed: {rm['fails']}"
        assert any("W lean=" in f["detail"] for f in rm["fails"]), f"W lean check missed: {rm['fails']}"

        # 3c. Border clip at y=0 fails framing
        clip_p = os.path.join(tmp, "clip.png")
        row_c = [make_oblique_frame(i, clip_top=(i == 0)) for i in range(8)]
        save_nb3(clip_p, [row_e, row_e, row_c, row_e])
        rc = sprite_gate.evaluate_sprite(clip_p, fmt="nb3")
        assert not rc["pass"]
        assert any(f["rule"] == "framing" and "border-clipped" in f["detail"] for f in rc["fails"]), f"clip missed: {rc['fails']}"

        # 3d. Static / A B B B idle strip fails animation idle check
        idle_p = os.path.join(tmp, "idle_static.png")
        f0 = make_oblique_frame(0)
        f1 = make_oblique_frame(1)
        strip = np.concatenate([f0, f1, f1, f1], axis=1)
        Image.fromarray(strip, "RGBA").save(idle_p)
        ri = sprite_gate.evaluate_sprite(mir_p, fmt="nb3", idle_path=idle_p, idle_dir="S")
        assert any(f["rule"] == "animation" and "idle S" in f["detail"] for f in ri["fails"]), f"idle check missed: {ri['fails']}"

    print("sprite_gate_test: ok")


if __name__ == "__main__":
    main()
