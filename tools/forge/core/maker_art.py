"""Pictures of the sprite maker (O1144, core/maker_store.py), rules only: a texture closed on itself, wall pieces built from it, the numbers of a
look. Nothing is read or written here. Needs numpy."""
from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

SIDE = 64  # px of a texture: 2 x 2 tiles
OVER = 10  # px a texture shares with itself where it is closed
TALL = 32  # px a wall rises
SHAPES = {"h": (2, 1), "v": (1, 2), "corner": (1, 1), "pole": (1, 1)}  # the patterns of each wall piece: along its run


def luma(rgb: Any) -> Any:
    return np.asarray(rgb, float) @ np.array([0.299, 0.587, 0.114])


# ---------------------------------------------------------------- a texture that closes on itself
def _cut(cost: Any, wrap: bool) -> Any:
    """the cheapest way down a strip (rows x width), a step of one at most; wrap: it ends where it began"""
    n, w = cost.shape
    best: Tuple[float, Any] = (np.inf, None)
    for start in range(w) if wrap else (None,):
        total = np.full((n, w), np.inf)
        total[0] = cost[0] if start is None else np.where(np.arange(w) == start, cost[0], np.inf)
        for y in range(1, n):
            pad = np.pad(total[y - 1], 1, constant_values=np.inf)
            total[y] = cost[y] + np.minimum(np.minimum(pad[:-2], pad[1:-1]), pad[2:])
        last = total[-1].copy()
        if start is not None:
            last[np.abs(np.arange(w) - start) > 1] = np.inf
        if last.min() >= best[0]:
            continue
        x = int(last.argmin())
        path = [x]
        for y in range(n - 2, -1, -1):
            lo = max(0, x - 1)
            x = lo + int(total[y, lo:x + 2].argmin())
            path.append(x)
        best = (float(last.min()), np.array(path[::-1]))
    return best[1]


def _close(a: Any, side: int, over: int, wrap: bool) -> Any:
    """a (rows x side + over) closed from right to left: past the cut the picture is the one its right end goes on into"""
    left, right = a[:, :over].astype(float), a[:, side:side + over].astype(float)
    path = _cut(((left - right) ** 2).sum(-1), wrap)
    out = a[:, :side].copy()
    go_on = np.arange(over)[None] < path[:, None]
    out[:, :over][go_on] = a[:, side:side + over][go_on]
    return out


def seamless(a: Any, side: int = SIDE, over: int = OVER) -> Any:
    """a side x side texture without a seam from a larger picture of it (RGB): the window whose ends agree best, joined along the cheapest cut"""
    h, w = a.shape[:2]
    need = side + over
    if h < need or w < need:
        raise ValueError(f"A textura tem {w} x {h} px, e preciso de {need} x {need}.")
    f = a.astype(float)
    dx = [(((f[:, x:x + over] - f[:, x + side:x + need]) ** 2).mean(), x) for x in range(w - need + 1)]
    dy = [(((f[y:y + over] - f[y + side:y + need]) ** 2).mean(), y) for y in range(h - need + 1)]
    x, y = min(dx)[1], min(dy)[1]
    b = _close(a[y:y + need, x:x + need], side, over, False)
    return _close(b.transpose(1, 0, 2), side, over, True).transpose(1, 0, 2)


def seam(a: Any) -> float:
    """how much the picture changes across its own ends, against its own strongest lines inside: 1 or less, no seam shows"""
    f, worst = a.astype(float), 0.0
    for g in (f, f.transpose(1, 0, 2)):
        inside = np.abs(g[:, 1:] - g[:, :-1]).sum(-1).mean(0)
        worst = max(worst, float(np.abs(g[:, 0] - g[:, -1]).sum(-1).mean() / max(np.percentile(inside, 95), 1e-6)))
    return worst


# ---------------------------------------------------------------- a wall of a texture
def wall(texture: Any, shape: str, col: int = 0, row: int = 0) -> Any:
    """one wall piece, 64 x 64, in the game's view: a block of a tile, height drawn up and to the left (the walls of realms_solids.py). The
    texture lies on the south face, darker on the east face, lit on the top; a run goes on without a line to the west and to the north."""
    v, u = np.mgrid[0:64, 0:64]
    ox, oy, t = 32 * col, 32 * row, texture.astype(float)
    n = texture.shape[0]
    out = np.zeros((64, 64, 4), np.uint8)
    zs, ze = 63 - v, 63 - u  # the height where a pixel meets the south face, the east face
    xs, ye = u + zs - 32, v + ze - 32
    south = (zs < TALL) & (xs >= 0) & (xs < 32)
    east = (ze < TALL) & (ye >= 0) & (ye < 32)
    top = (u < 32) & (v < 32)
    lit = lambda z: np.where(z < 2, 0.62, np.where(z < 4, 0.85, np.where(z >= TALL - 1, 1.3, 1.0)))  # noqa: E731
    rgb = np.zeros((64, 64, 3))
    rgb[top] = (t[(v + oy) % n, (u + ox) % n] * 0.78 + 12)[top]
    # the lit edge over a face; a run has it only over the face it shows, so its pieces join without a line
    by_e, by_s = shape != "h", shape != "v"
    crown = top & ((by_e & (u == 31)) | (by_s & (v == 31)))
    rgb[crown] *= 1.35
    rgb[top & ~crown & ((by_e & (u == 30)) | (by_s & (v == 30)))] *= 0.72
    rgb[east] = (t[(TALL - 1 - ze) % n, (ye + oy) % n] * (0.6 * lit(ze))[..., None])[east]
    rgb[south] = (t[(TALL - 1 - zs) % n, (xs + ox) % n] * lit(zs)[..., None])[south]
    on = south | east | top
    if shape == "pole":  # a cap, so a post is told from a run
        a, b = u - 15.5, v - 15.5
        d = np.maximum(np.abs(a), np.abs(b))
        rgb[top & (d < 11)] = (t[(v + 7) % n, (u + 7) % n] * 1.12 + 10)[top & (d < 11)]
        rgb[top & (d >= 10) & (d < 11)] *= np.where((a < -9) | (b < -9), 1.25, 0.5)[top & (d >= 10) & (d < 11)][:, None]
    q = np.pad(on, 1)
    rim = on & ~(q[:-2, 1:-1] & q[2:, 1:-1] & q[1:-1, :-2] & q[1:-1, 2:])
    ground_x, ground_y = np.where(top, u + 32, np.where(south, xs + 32, 64)), np.where(top, v + 32, np.where(south, 64, ye + 32))
    rim &= (ground_x > 33) & (ground_y > 33)  # west and north the next piece goes on
    rgb[rim] *= 0.3
    out[..., :3] = np.clip(np.rint(rgb), 0, 255)
    out[..., 3] = np.where(on, 255, 0)
    out[~on] = 0
    return out


def wall_sheet(texture: Any, shape: str) -> Any:
    """the patterns of a piece, one under the other, as the assembler takes them"""
    px, py = SHAPES[shape]
    return np.concatenate([wall(texture, shape, x, y) for y in range(py) for x in range(px)], 0)


def room(pieces: Dict[str, Any], floor: Any, across: int = 7, down: int = 6) -> Any:
    """a room with a gap in its south side, drawn in the order of the client"""
    out = np.zeros(((down + 1) * 32, (across + 1) * 32, 3), np.uint8)
    n = floor.shape[0]
    y, x = np.mgrid[0:out.shape[0], 0:out.shape[1]]
    out[:] = floor[(y - 32) % n, (x - 32) % n][..., :3]
    for r in range(down):
        for c in range(across):
            ends = c in (0, across - 1), r in (0, down - 1)
            if not any(ends) or (r == down - 1 and c in (across // 2, across // 2 + 1)):
                continue
            k = "pole" if (r, c) in ((0, 0), (down - 1, across // 2 - 1)) else "corner" if all(ends) else "h" if ends[1] else "v"
            px, py = SHAPES[k]
            q = (r % py) * px + c % px
            a = pieces[k][q * 64:q * 64 + 64]
            spot = out[r * 32:r * 32 + 64, c * 32:c * 32 + 64]
            on = a[..., 3] > 0
            spot[on] = a[on][:, :3]
    return out


# ---------------------------------------------------------------- the numbers of a look
def numbers(a: Any) -> Dict[str, float]:
    """of one picture (RGBA): colours, dark / middle / bright light, saturation"""
    px = a[a[..., 3] > 0][:, :3]
    if len(px) < 20:
        return {}
    y, hi, lo = luma(px), px.max(1).astype(float), px.min(1).astype(float)
    p = np.percentile(y, (10, 50, 95))
    return {"colours": float(len(np.unique(px, axis=0))), "dark": float(p[0]), "mid": float(p[1]), "bright": float(p[2]), "sat": float(((hi - lo) / np.maximum(hi, 1)).mean() * 100)}


def typical(rows: Sequence[Dict[str, float]]) -> Dict[str, float]:
    rows = [r for r in rows if r]
    return {k: round(float(np.median([r[k] for r in rows])), 1) for k in rows[0]} if rows else {}


def relight(a: Any, want: Dict[str, float]) -> Any:
    """the dark, middle and bright light of the picture moved half to all the way to ours, never more than a third brighter or darker; hues stay"""
    have = numbers(a)
    if not have or not want:
        return a
    out, on = a.copy(), a[..., 3] > 0
    px = a[on][:, :3].astype(float)
    y = luma(px)
    was = [0.0, have["dark"], have["mid"], have["bright"], 255.0]
    to = [0.0] + [w + (min(max(want[k], w * 0.67), w * 1.33 + 4) - w) * 0.75 for k, w in (("dark", have["dark"]), ("mid", have["mid"]), ("bright", have["bright"]))] + [255.0]
    for i in range(1, 5):  # the curve only rises
        was[i], to[i] = max(was[i], was[i - 1] + 0.5), max(to[i], to[i - 1] + 0.5)
    k = np.interp(y, was, to) / np.maximum(y, 1)
    out[on, :3] = np.clip(np.rint(px * k[:, None]), 0, 255)
    return out


def main_colours(pictures: List[Any], n: int, reduce: Any) -> List[str]:
    """the n colours that say most of the pictures, dark to bright, as hex"""
    px = np.concatenate([a[a[..., 3] > 0][:, :3] for a in pictures])
    if len(px) > 20000:
        px = px[:: len(px) // 20000 + 1]
    rgb, _lab = reduce(px, n)
    rgb = np.clip(np.rint(rgb), 0, 255).astype(int)
    return ["%02x%02x%02x" % tuple(c) for c in rgb[np.argsort(luma(rgb))]]


__all__ = ["SIDE", "SHAPES", "main_colours", "numbers", "relight", "room", "seam", "seamless", "typical", "wall", "wall_sheet"]
