"""
Cinders of Chaos Oblique 3D Mannequin Generator for NB3 (CC0-1.0 / MIT)
=======================================================================
Clean-room 2-bone-IK 3D mannequin generator tuned to Cinders of Chaos's
top-left oblique camera (64x64 cell, outfit_2, bottom-right anchored):

  - All 4 directions (S, E, N, W) are rendered canonically with ZERO mirroring.
  - Screen projection: sx = foot_x + wx - obl_x * wy, sy = foot_y + wz - obl_y * wy
  - Target standing metrics: lean in [15, 23] px, PCA axis in [122, 146] deg.
  - North (N) back view renders strictly ZERO eyes.
  - Exports:
      sheets/cinders_oblique_64_walk_4dir.png  (512x256, rows S, E, N, W)
      sheets/cinders_oblique_64_idle_4dir.png  (256x256, rows S, E, N, W)
      cards/ref2_walk_{S,E,N,W}_2x4.png        (208x156 upscaled 11x -> 2288x1716 on #FF00FF)
      cards/ref2_idle_{S,E,N,W}_1x4.png        (208x117 upscaled 12x -> 2496x1404 on #FF00FF)
      mannequin_metrics.json

Derived from the pure math helpers and 4-tone limb-coding palette of
build_mannequin_library.py (nb3-pixel-character-craft, dual CC0-1.0 / MIT).
"""

import argparse
import json
import math
import os
import sys
import numpy as np
from PIL import Image

# Unified 4-tone neutral greyscale limb-coding palette
COL_OUTLINE = (18, 18, 22, 255)      # Pitch charcoal (1px closed outline + creases + eyes)
COL_LEFT = (94, 98, 107, 255)        # Deep slate (character's LEFT arm & leg)
COL_MID = (156, 160, 166, 255)       # Mid grey (head & waist/pelvis)
COL_RIGHT = (216, 220, 227, 255)     # Bright silver (character's RIGHT arm & leg + chest)

PID_NONE = 0
PID_HEAD = 1
PID_CHEST = 2
PID_WAIST = 3
PID_R_ARM = 4
PID_L_ARM = 5
PID_R_LEG = 6
PID_L_LEG = 7

# Canonical 4 directions (ZERO horizontal mirroring on W!)
OBLIQUE_DIRS = [
    (0, "S", 0.0),
    (2, "E", 90.0),
    (4, "N", 180.0),
    (6, "W", 270.0),
]

# Classic 8-frame walk gait table (left-right symmetric)
WALK_FWD_TABLE = [+0.96, +0.44, -0.08, -0.66, -0.96, -0.54, +0.08, +0.66]
WALK_LIFT_TABLE = [0.00, 0.00, 0.00, 0.04, 0.14, 0.64, 0.88, 0.34]
WALK_PITCH_TABLE = [+12.0, 0.0, 0.0, -18.0, -26.0, -16.0, -6.0, +6.0]
WALK_BOB_TABLE = [-0.15, -1.00, +0.12, +0.95, -0.15, -1.00, +0.12, +0.95]

# Cinders 64x64 oblique anatomy & card layout (outfit_2, anchored bottom-right)
CINDERS_OBLIQUE_CFG = {
    "cell": 64,
    "foot_x": 50.0,
    "foot_y": 51.5,
    "obl_x": 0.72,
    "obl_y": 0.68,
    # 4:3 2x4 walk card: 4x2 slots of 52x78, upscaled 11x -> 2288x1716 (>= 10x virtual blocks)
    "grid_2x4": (208, 156),
    "centers_2x4": [40, 92, 144, 196],
    "row_base_y_2x4": [62, 140],
    "scale_2x4": 11,
    # 16:9 1x4 idle card: 4x1 slots of 52x117, upscaled 12x -> 2496x1404 (>= 10x virtual blocks)
    "grid_1x4": (208, 117),
    "centers_1x4": [40, 92, 144, 196],
    "base_y_1x4": 88,
    "scale_1x4": 12,
    # Compact humanoid proportions tuned so standing oblique silhouette spans ~36-41px wide/tall
    "head_rx": 6.0, "head_ry": 5.8, "head_rz": 5.8,
    "head_y": 32.0,
    "chest_rx": 5.4, "chest_ry": 5.0, "chest_rz": 4.4, "chest_y": 21.0,
    "waist_rx": 4.8, "waist_ry": 3.2, "waist_rz": 4.0, "waist_y": 15.8,
    "hip_y": 12.6, "hip_x": 3.0,
    "sh_y": 23.0, "sh_x": 6.2,
    "upper_arm": 5.8, "fore_arm": 5.6, "arm_ra": 2.35, "arm_rb": 2.0, "hand_r": 2.1,
    "leg_ra": 2.9, "leg_rb": 2.45, "ankle_r": 2.0, "foot_r": 2.25, "toe_len": 2.8, "ankle_y0": 2.2,
    "stance_x": 0.4, "walk_foot_x_scale": 0.78,
    "walk_stride": 6.2, "walk_lift": 3.0, "walk_bob": 1.1, "walk_arm_amp": 22.0,
    "front_stride_scale": 0.80, "front_lift_scale": 0.85,
    "idle_stagger": 1.1, "idle_bob": 1.2,
    "crease_dz": 2.5,
    "eye_h": 2, "eye_w": 1,
    # Deterministic head-anchored eyes on front/side ONLY (strictly ZERO on N=4!)
    "eye_rel": {
        0: [(-2, 1), (2, 1)],
        2: [(3, 1)],
        6: [(-3, 1)],
    },
}


def local_to_world(lx, ly, lz, yaw_rad):
    sy, cy = math.sin(yaw_rad), math.cos(yaw_rad)
    return lz * sy + lx * cy, ly, lz * cy - lx * sy


def rot_x_local(px, py, pz, cx, cy, cz, deg):
    r = math.radians(deg)
    dy, dz = py - cy, pz - cz
    return px, cy + dy * math.cos(r) - dz * math.sin(r), cz + dy * math.sin(r) + dz * math.cos(r)


def rot_y_local(px, py, pz, cx, cy, cz, deg):
    r = math.radians(deg)
    dx, dz = px - cx, pz - cz
    return cx + dx * math.cos(r) - dz * math.sin(r), py, cz + dx * math.sin(r) + dz * math.cos(r)


def solve_2bone_ik_yz(hip, ankle, l1, l2):
    """Exact analytic 2-bone IK in sagittal (Y, Z) plane with forward (+Z) knee bend."""
    dy = ankle[1] - hip[1]
    dz = ankle[2] - hip[2]
    d = math.hypot(dy, dz)
    max_d = (l1 + l2) * 0.996
    min_d = abs(l1 - l2) + 0.5
    if d > max_d and d > 1e-5:
        scale = max_d / d
        dy *= scale
        dz *= scale
        ankle = (ankle[0], hip[1] + dy, hip[2] + dz)
        d = max_d
    elif d < min_d:
        d = min_d
    cos_a = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    uy, uz = dy / d, dz / d
    py, pz = uz, -uy
    if pz < 0.0:
        py, pz = -py, -pz
    ky = hip[1] + l1 * (uy * cos_a + py * sin_a)
    kz = hip[2] + l1 * (uz * cos_a + pz * sin_a)
    kx = 0.5 * (hip[0] + ankle[0])
    return (kx, ky, kz), ankle


class ObliqueZCanvas:
    """Orthographic top-left oblique Z-buffer rasterizer matching Cinders of Chaos."""

    def __init__(self, cell=64, foot_x=51.0, foot_y=56.5, obl_x=0.72, obl_y=0.68):
        self.w = cell
        self.h = cell
        self.foot_x = foot_x
        self.foot_y = foot_y
        self.obl_x = obl_x
        self.obl_y = obl_y
        norm = math.sqrt(obl_x * obl_x + 1.0 + obl_y * obl_y)
        self.vx = obl_x / norm
        self.vy = 1.0 / norm
        self.vz = obl_y / norm
        self.zbuf = np.full((cell, cell), -1e9, dtype=np.float32)
        self.pbuf = np.zeros((cell, cell), dtype=np.uint8)
        self.cbuf = np.zeros((cell, cell, 4), dtype=np.uint8)

    def project(self, wx, wy, wz):
        sx = self.foot_x + wx - self.obl_x * wy
        sy = self.foot_y + wz - self.obl_y * wy
        depth = wx * self.vx + wy * self.vy + wz * self.vz
        return sx, sy, depth

    def draw_ellipsoid(self, p0, rx, ry, rz, yaw_rad, pid, col, z_bias=0.0):
        wx0, wy0, wz0 = local_to_world(p0[0], p0[1], p0[2], yaw_rad)
        sx0, sy0, d0 = self.project(wx0, wy0, wz0)
        rmax = max(rx, ry, rz) * (1.0 + max(self.obl_x, self.obl_y)) + 2.0
        x0 = max(1, int(math.floor(sx0 - rmax)))
        x1 = min(self.w - 2, int(math.ceil(sx0 + rmax)))
        y0 = max(1, int(math.floor(sy0 - rmax)))
        y1 = min(self.h - 2, int(math.ceil(sy0 + rmax)))
        if x0 > x1 or y0 > y1:
            return

        sy_w, cy_w = math.sin(yaw_rad), math.cos(yaw_rad)
        vx_l = self.vx * cy_w - self.vz * sy_w
        vy_l = self.vy
        vz_l = self.vx * sy_w + self.vz * cy_w
        inv_rx2, inv_ry2, inv_rz2 = 1.0 / (rx * rx), 1.0 / (ry * ry), 1.0 / (rz * rz)
        A = vx_l * vx_l * inv_rx2 + vy_l * vy_l * inv_ry2 + vz_l * vz_l * inv_rz2

        xs = (np.arange(x0, x1 + 1, dtype=np.float32) + 0.5) - sx0
        ys = (np.arange(y0, y1 + 1, dtype=np.float32) + 0.5) - sy0
        dx_s, dy_s = np.meshgrid(xs, ys)
        ox = dx_s * cy_w - dy_s * sy_w
        oy = 0.0
        oz = dx_s * sy_w + dy_s * cy_w

        B = 2.0 * (ox * vx_l * inv_rx2 + oy * vy_l * inv_ry2 + oz * vz_l * inv_rz2)
        C = ox * ox * inv_rx2 + oy * oy * inv_ry2 + oz * oz * inv_rz2 - 1.0
        disc = B * B - 4.0 * A * C
        hit = disc >= 0.0
        if not np.any(hit):
            return
        t_hit = np.zeros_like(disc)
        t_hit[hit] = (-B[hit] + np.sqrt(disc[hit])) / (2.0 * A)
        z_hit = d0 + dx_s * self.vx + dy_s * self.vz + t_hit + z_bias
        sub_z = self.zbuf[y0:y1 + 1, x0:x1 + 1]
        upd = hit & (z_hit > sub_z)
        if np.any(upd):
            sub_z[upd] = z_hit[upd]
            self.pbuf[y0:y1 + 1, x0:x1 + 1][upd] = pid
            self.cbuf[y0:y1 + 1, x0:x1 + 1][upd] = col

    def draw_capsule(self, pa, pb, ra, rb, yaw_rad, pid, col, z_bias=0.0, steps=14):
        for i in range(steps + 1):
            u = i / float(steps)
            px = pa[0] + (pb[0] - pa[0]) * u
            py = pa[1] + (pb[1] - pa[1]) * u
            pz = pa[2] + (pb[2] - pa[2]) * u
            r = ra + (rb - ra) * u
            self.draw_ellipsoid((px, py, pz), r, r, r, yaw_rad, pid, col, z_bias=z_bias)

    def finalize_pixel_art(self, dir_code_num, head_c, yaw_rad, cfg):
        mask = self.pbuf > 0
        nb = (
            np.roll(mask, 1, 0).astype(int)
            + np.roll(mask, -1, 0).astype(int)
            + np.roll(mask, 1, 1).astype(int)
            + np.roll(mask, -1, 1).astype(int)
        )
        spur = mask & (nb <= 1)
        self.pbuf[spur] = 0
        self.cbuf[spur] = 0
        self.zbuf[spur] = -1e9
        mask = self.pbuf > 0

        out = self.cbuf.copy()

        # Closed 1px outer outline
        dil4 = (
            np.roll(mask, 1, 0) | np.roll(mask, -1, 0)
            | np.roll(mask, 1, 1) | np.roll(mask, -1, 1)
        )
        outer_ring = dil4 & (~mask)

        # Crisp internal occlusion creases
        crease = np.zeros((self.h, self.w), dtype=bool)
        dz_thr = cfg["crease_dz"]
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            p_nb = np.roll(np.roll(self.pbuf, dy, axis=0), dx, axis=1)
            z_nb = np.roll(np.roll(self.zbuf, dy, axis=0), dx, axis=1)
            diff_part = mask & (p_nb > 0) & (p_nb != self.pbuf)
            chest_waist = (
                ((self.pbuf == PID_CHEST) & (p_nb == PID_WAIST))
                | ((self.pbuf == PID_WAIST) & (p_nb == PID_CHEST))
            )
            head_chin = (self.pbuf != PID_HEAD) & (p_nb == PID_HEAD) & (z_nb > self.zbuf + 1.2)
            limb_sep = diff_part & (~chest_waist) & (z_nb > self.zbuf + dz_thr)
            crease |= (head_chin | limb_sep)

        # Arm-torso & thigh separation on front (S=0) and back (N=4)
        if dir_code_num in (0, 4):
            torso_m = (self.pbuf == PID_CHEST) | (self.pbuf == PID_WAIST)
            arm_m = (self.pbuf == PID_R_ARM) | (self.pbuf == PID_L_ARM)
            arm_seams = np.zeros((self.h, self.w), dtype=bool)
            for dx_a in (-1, 1):
                nb_arm = np.roll(arm_m, dx_a, axis=1)
                nb_cr = np.roll(crease, dx_a, axis=1)
                arm_seams |= torso_m & nb_arm & (~crease) & (~nb_cr)
            crease |= arm_seams

            r_leg_m = (self.pbuf == PID_R_LEG)
            leg_seams = np.zeros((self.h, self.w), dtype=bool)
            for dx_l in (-1, 1):
                nb_r = np.roll(r_leg_m, dx_l, axis=1)
                nb_cr = np.roll(crease, dx_l, axis=1)
                leg_seams |= (self.pbuf == PID_L_LEG) & nb_r & (~crease) & (~nb_cr)
            crease |= leg_seams

        dark_union = outer_ring | crease
        c_nb = np.zeros((self.h, self.w), dtype=int)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                c_nb += np.roll(np.roll(dark_union, dy, axis=0), dx, axis=1).astype(int)
        crease = crease & (c_nb >= 1)

        out[crease] = COL_OUTLINE
        out[outer_ring] = COL_OUTLINE

        # Deterministic eyes on S/E/W ONLY (strictly ZERO on N=4 back view!)
        eye_rel = cfg["eye_rel"].get(dir_code_num)
        if eye_rel:
            hwx, hwy, hwz = local_to_world(head_c[0], head_c[1], head_c[2], yaw_rad)
            hsx, hsy, _ = self.project(hwx, hwy, hwz)
            hcx = int(round(hsx - 0.5))
            hcy = int(round(hsy - 0.5))
            ew, eh = cfg["eye_w"], cfg["eye_h"]
            for dx_e, dy_e in eye_rel:
                ix, iy = hcx + dx_e, hcy + dy_e
                if 2 <= ix < self.w - ew - 1 and 2 <= iy < self.h - eh - 1:
                    region = self.pbuf[iy:iy + eh, ix:ix + ew]
                    if np.all(region == PID_HEAD):
                        out[iy:iy + eh, ix:ix + ew] = COL_OUTLINE

        return Image.fromarray(out, "RGBA")


def build_frame(cfg, kind, f_idx, n_frames, dir_code_num, yaw_deg):
    yaw_rad = math.radians(yaw_deg)
    ang = 2.0 * math.pi * (f_idx / float(n_frames))

    hip_y_base = cfg["hip_y"]
    waist_y_base = cfg["waist_y"]
    chest_y_base = cfg["chest_y"]
    sh_y_base = cfg["sh_y"]
    head_y_base = cfg["head_y"]
    hip_x = cfg["hip_x"]
    sh_x = cfg["sh_x"]
    upper_arm = cfg["upper_arm"]
    fore_arm = cfg["fore_arm"]

    bob = 0.0
    lean_deg = 0.0
    head_lean_deg = 0.0
    twist_deg = 0.0
    l_leg_fwd = r_leg_fwd = 0.0
    l_foot_lift = r_foot_lift = 0.0
    l_toe_pitch = r_toe_pitch = 0.0
    l_arm_swing = r_arm_swing = 0.0
    l_elbow_bend = r_elbow_bend = 16.0
    arm_out = 0.55
    use_inline_foot = False

    if kind == "idle":
        breath = 0.5 - 0.5 * math.cos(ang)
        bob = cfg["idle_bob"] * breath
        l_arm_swing = -5.0 + 3.0 * breath
        r_arm_swing = 5.0 - 3.0 * breath
        l_elbow_bend = 16.0 + 4.0 * breath
        r_elbow_bend = 16.0 + 4.0 * breath
        l_leg_fwd = cfg["idle_stagger"]
        r_leg_fwd = -cfg["idle_stagger"]
    else:
        use_inline_foot = True
        pr = f_idx % 8
        pl = (f_idx + 4) % 8
        s_r = math.cos(ang)
        bob = cfg["walk_bob"] * WALK_BOB_TABLE[pr]
        lean_deg = 3.0 + 1.0 * math.cos(2.0 * ang)
        head_lean_deg = 1.4
        twist_deg = 5.5 * s_r
        fs = cfg["front_stride_scale"]
        fl = cfg["front_lift_scale"]
        stride = cfg["walk_stride"] * (fs if dir_code_num in (0, 4) else 1.0)
        lift_amp = cfg["walk_lift"] * (fl if dir_code_num in (0, 4) else 1.0)
        r_leg_fwd = stride * WALK_FWD_TABLE[pr]
        l_leg_fwd = stride * WALK_FWD_TABLE[pl]
        r_foot_lift = lift_amp * WALK_LIFT_TABLE[pr]
        l_foot_lift = lift_amp * WALK_LIFT_TABLE[pl]
        r_toe_pitch = WALK_PITCH_TABLE[pr]
        l_toe_pitch = WALK_PITCH_TABLE[pl]
        arm_amp = cfg["walk_arm_amp"]
        r_raw = -math.cos(ang)
        l_raw = -math.cos(ang + math.pi)
        r_arm_swing = arm_amp * (r_raw if r_raw >= 0 else r_raw * 0.72)
        l_arm_swing = arm_amp * (l_raw if l_raw >= 0 else l_raw * 0.72)
        ang_lag = ang - (2.0 * math.pi * 0.45 / 8.0)
        r_elbow_bend = 16.0 + 22.0 * (0.5 - 0.5 * math.cos(ang_lag))
        l_elbow_bend = 16.0 + 22.0 * (0.5 + 0.5 * math.cos(ang_lag))
        arm_out = 0.75

    hip_y = hip_y_base + bob
    piv = (0.0, hip_y, 0.0)

    def xform_torso(pt, apply_twist=True):
        p = rot_y_local(pt[0], pt[1], pt[2], piv[0], piv[1], piv[2], twist_deg) if apply_twist else pt
        return rot_x_local(p[0], p[1], p[2], piv[0], piv[1], piv[2], lean_deg)

    head_c = rot_x_local(0.0, head_y_base + bob, 0.0, 0.0, hip_y, 0.0, head_lean_deg)
    waist_c = xform_torso((0.0, waist_y_base + bob, 0.0), apply_twist=False)
    chest_c = xform_torso((0.0, chest_y_base + bob, 0.0), apply_twist=False)

    l_rest = max(4.0, hip_y_base - cfg["ankle_y0"])
    l1_thigh = l_rest * 0.535
    l2_shin = l_rest * 0.495

    def build_leg(side_sign, leg_fwd, foot_lift, toe_pitch_deg):
        hip = rot_y_local(side_sign * hip_x, hip_y, 0.0, 0.0, hip_y, 0.0, -twist_deg * 0.45)
        if use_inline_foot:
            foot_x = side_sign * (hip_x * cfg["walk_foot_x_scale"])
        else:
            foot_x = side_sign * (hip_x + cfg["stance_x"])
        ankle_raw = (foot_x, cfg["ankle_y0"] + foot_lift, leg_fwd)
        knee, ankle = solve_2bone_ik_yz(hip, ankle_raw, l1_thigh, l2_shin)
        tp = math.radians(toe_pitch_deg)
        toe = (
            ankle[0],
            max(cfg["ankle_y0"] - 0.35, ankle[1] - 0.35 + cfg["toe_len"] * math.sin(tp)),
            ankle[2] + cfg["toe_len"] * math.cos(tp),
        )
        return hip, knee, ankle, toe

    r_hip, r_knee, r_ankle, r_toe = build_leg(-1.0, r_leg_fwd, r_foot_lift, r_toe_pitch)
    l_hip, l_knee, l_ankle, l_toe = build_leg(+1.0, l_leg_fwd, l_foot_lift, l_toe_pitch)

    def build_arm(side_sign, swing_deg, elbow_deg):
        sh = xform_torso((side_sign * sh_x, sh_y_base + bob, 0.0), apply_twist=True)
        r1 = math.radians(swing_deg + lean_deg * 0.30)
        el = (sh[0] + side_sign * arm_out, sh[1] - upper_arm * math.cos(r1), sh[2] + upper_arm * math.sin(r1))
        r2 = r1 + math.radians(elbow_deg)
        hand = (el[0] + side_sign * 0.15, el[1] - fore_arm * math.cos(r2), el[2] + fore_arm * math.sin(r2))
        return sh, el, hand

    r_sh, r_el, r_hand = build_arm(-1.0, r_arm_swing, r_elbow_bend)
    l_sh, l_el, l_hand = build_arm(+1.0, l_arm_swing, l_elbow_bend)

    cv = ObliqueZCanvas(cfg["cell"], cfg["foot_x"], cfg["foot_y"], cfg["obl_x"], cfg["obl_y"])
    cv.draw_ellipsoid(chest_c, cfg["chest_rx"], cfg["chest_ry"], cfg["chest_rz"], yaw_rad, PID_CHEST, COL_RIGHT)
    cv.draw_ellipsoid(waist_c, cfg["waist_rx"], cfg["waist_ry"], cfg["waist_rz"], yaw_rad, PID_WAIST, COL_MID, z_bias=0.06)
    cv.draw_ellipsoid(head_c, cfg["head_rx"], cfg["head_ry"], cfg["head_rz"], yaw_rad, PID_HEAD, COL_MID, z_bias=0.45)

    ankle_r = cfg["ankle_r"]
    cv.draw_capsule(r_hip, r_knee, cfg["leg_ra"], cfg["leg_rb"], yaw_rad, PID_R_LEG, COL_RIGHT)
    cv.draw_capsule(r_knee, r_ankle, cfg["leg_rb"], ankle_r, yaw_rad, PID_R_LEG, COL_RIGHT)
    cv.draw_capsule(r_ankle, r_toe, cfg["foot_r"], cfg["foot_r"] * 0.88, yaw_rad, PID_R_LEG, COL_RIGHT)

    cv.draw_capsule(l_hip, l_knee, cfg["leg_ra"], cfg["leg_rb"], yaw_rad, PID_L_LEG, COL_LEFT)
    cv.draw_capsule(l_knee, l_ankle, cfg["leg_rb"], ankle_r, yaw_rad, PID_L_LEG, COL_LEFT)
    cv.draw_capsule(l_ankle, l_toe, cfg["foot_r"], cfg["foot_r"] * 0.88, yaw_rad, PID_L_LEG, COL_LEFT)

    cv.draw_capsule(r_sh, r_el, cfg["arm_ra"], cfg["arm_rb"], yaw_rad, PID_R_ARM, COL_RIGHT, z_bias=0.18)
    cv.draw_capsule(r_el, r_hand, cfg["arm_rb"], cfg["hand_r"], yaw_rad, PID_R_ARM, COL_RIGHT, z_bias=0.22)

    cv.draw_capsule(l_sh, l_el, cfg["arm_ra"], cfg["arm_rb"], yaw_rad, PID_L_ARM, COL_LEFT, z_bias=0.18)
    cv.draw_capsule(l_el, l_hand, cfg["arm_rb"], cfg["hand_r"], yaw_rad, PID_L_ARM, COL_LEFT, z_bias=0.22)

    return cv.finalize_pixel_art(dir_code_num, head_c, yaw_rad, cfg)


def measure_frame(im):
    a = np.array(im.convert("RGBA"))
    m = a[..., 3] > 0
    ys, xs = np.where(m)
    if len(ys) < 10:
        return {"bbox": None, "lean": None, "axis_deg": None, "edge_clip": False}
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    crop_m = m[y0:y1 + 1, x0:x1 + 1]
    k = max(1, crop_m.shape[0] // 4)
    cxs = np.arange(crop_m.shape[1])
    top, bot = crop_m[:k], crop_m[-k:]
    lean = float((bot.sum(0) * cxs).sum() / bot.sum() - (top.sum(0) * cxs).sum() / top.sum())

    pts = np.stack([xs - xs.mean(), ys - ys.mean()], axis=1)
    vals, vecs = np.linalg.eigh(np.cov(pts, rowvar=False))
    v = vecs[:, np.argmax(vals)]
    if v[1] > 0:
        v = -v
    ang = float(np.degrees(np.arctan2(-v[1], v[0])))
    if ang < 0:
        ang += 180.0
    edge_clip = bool(m[0, :].any() or m[-1, :].any() or m[:, 0].any() or m[:, -1].any())
    return {
        "bbox": [x0, y0, x1, y1],
        "w": x1 - x0 + 1,
        "h": y1 - y0 + 1,
        "lean": round(lean, 2),
        "axis_deg": round(ang, 1),
        "edge_clip": edge_clip,
    }


def export_cards_2x4(sheet, cfg, out_card_dir):
    cell = cfg["cell"]
    gw, gh = cfg["grid_2x4"]
    centers = cfg["centers_2x4"]
    row_base_y = cfg["row_base_y_2x4"]
    scale = cfg["scale_2x4"]
    foot_x = int(round(cfg["foot_x"]))
    foot_y = int(round(cfg["foot_y"]))
    for row_idx, (_, dcode, _) in enumerate(OBLIQUE_DIRS):
        canvas = Image.new("RGBA", (gw, gh), (255, 0, 255, 255))
        for f in range(8):
            rf, cf = f // 4, f % 4
            fr = sheet.crop((f * cell, row_idx * cell, (f + 1) * cell, (row_idx + 1) * cell))
            arr = np.array(fr)
            ys, xs = np.where(arr[..., 3] >= 180)
            if len(ys) == 0:
                continue
            cr = arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            tx = centers[cf] - foot_x + int(xs.min())
            ty = row_base_y[rf] - foot_y + int(ys.min())
            canvas.alpha_composite(Image.fromarray(cr, "RGBA"), (tx, ty))
        up = canvas.convert("RGB").resize((gw * scale, gh * scale), Image.NEAREST)
        up.save(os.path.join(out_card_dir, f"ref2_walk_{dcode}_2x4.png"))


def export_cards_1x4(sheet, cfg, out_card_dir):
    cell = cfg["cell"]
    gw, gh = cfg["grid_1x4"]
    centers = cfg["centers_1x4"]
    base_y = cfg["base_y_1x4"]
    scale = cfg["scale_1x4"]
    foot_x = int(round(cfg["foot_x"]))
    foot_y = int(round(cfg["foot_y"]))
    for row_idx, (_, dcode, _) in enumerate(OBLIQUE_DIRS):
        canvas = Image.new("RGBA", (gw, gh), (255, 0, 255, 255))
        for f in range(4):
            fr = sheet.crop((f * cell, row_idx * cell, (f + 1) * cell, (row_idx + 1) * cell))
            arr = np.array(fr)
            ys, xs = np.where(arr[..., 3] >= 180)
            if len(ys) == 0:
                continue
            cr = arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            tx = centers[f] - foot_x + int(xs.min())
            ty = base_y - foot_y + int(ys.min())
            canvas.alpha_composite(Image.fromarray(cr, "RGBA"), (tx, ty))
        up = canvas.convert("RGB").resize((gw * scale, gh * scale), Image.NEAREST)
        up.save(os.path.join(out_card_dir, f"ref2_idle_{dcode}_1x4.png"))


def build_oblique_mannequins(out_dir, cfg=CINDERS_OBLIQUE_CFG):
    sheets_dir = os.path.join(out_dir, "sheets")
    cards_dir = os.path.join(out_dir, "cards")
    os.makedirs(sheets_dir, exist_ok=True)
    os.makedirs(cards_dir, exist_ok=True)

    cell = cfg["cell"]
    walk_sheet = Image.new("RGBA", (cell * 8, cell * 4), (0, 0, 0, 0))
    idle_sheet = Image.new("RGBA", (cell * 4, cell * 4), (0, 0, 0, 0))
    metrics = {"archetype": "cinders_oblique_64", "walk": {}, "idle": {}}

    for row_idx, (dnum, dcode, yaw) in enumerate(OBLIQUE_DIRS):
        w_clips = 0
        w_f0 = None
        for f in range(8):
            im = build_frame(cfg, "walk", f, 8, dnum, yaw)
            walk_sheet.paste(im, (f * cell, row_idx * cell))
            mf = measure_frame(im)
            if mf["edge_clip"]:
                w_clips += 1
            if f == 0:
                w_f0 = mf
        metrics["walk"][dcode] = {**w_f0, "clip_frames": w_clips}

        i_clips = 0
        i_f0 = None
        for f in range(4):
            im = build_frame(cfg, "idle", f, 4, dnum, yaw)
            idle_sheet.paste(im, (f * cell, row_idx * cell))
            mf = measure_frame(im)
            if mf["edge_clip"]:
                i_clips += 1
            if f == 0:
                i_f0 = mf
        metrics["idle"][dcode] = {**i_f0, "clip_frames": i_clips}

    walk_path = os.path.join(sheets_dir, "cinders_oblique_64_walk_4dir.png")
    idle_path = os.path.join(sheets_dir, "cinders_oblique_64_idle_4dir.png")
    walk_sheet.save(walk_path)
    idle_sheet.save(idle_path)
    export_cards_2x4(walk_sheet, cfg, cards_dir)
    export_cards_1x4(idle_sheet, cfg, cards_dir)

    metrics_path = os.path.join(out_dir, "mannequin_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)
    return metrics


def main():
    ap = argparse.ArgumentParser(description="Build Cinders of Chaos oblique 3D mannequins for NB3.")
    ap.add_argument("--out-dir", required=True, help="Output directory for sheets/, cards/, and mannequin_metrics.json")
    args = ap.parse_args()
    metrics = build_oblique_mannequins(args.out_dir)
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
