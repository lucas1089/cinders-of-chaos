"""A picture of frames as the sheet of an effect or a projectile (O1078): cut the frames, turn one heading into the others, put the marked
point of the art on its place of the target tile. Plain numpy; the drawing rules are those of client/tools/sprites/forge_objects.py.

Turning keeps pixel art as it is: a quarter turn moves whole pixels; an eighth is sampled from the picture grown 8 times by the edge rule of
scale2x, so no colour is new and no edge gets soft."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

ORDER = ["n", "ne", "e", "se", "s", "sw", "w", "nw"]
LAYOUTS: Dict[str, List[str]] = {"one": [""], "four": ["n", "e", "s", "w"], "eight": ORDER, "eight_e": ["e", "se", "s", "sw", "w", "nw", "n", "ne"]}
POINTS = {"middle": (16, 16), "feet": (16, 20), "body": (13, 13)}  # px in the target tile; body: where our projectiles fly
MAX_FRAMES = 64


def cut(sheet: Any, fw: int, fh: int, rows: int, first: int = 1, last: int = 0) -> List[List[Any]]:
    """[[frame]] by row; first / last: the frames kept, from 1"""
    H, W = sheet.shape[:2]
    if not (4 <= fw <= W and 4 <= fh and fh * rows <= H and W % fw == 0):
        raise ValueError(f"A folha tem {W} x {H} px. Um quadro de {fw} x {fh} px em {rows} linha(s) não divide essa folha.")
    n = W // fw
    lo, hi = max(1, first), min(n, last or n)
    if lo > hi or hi - lo + 1 > MAX_FRAMES:
        raise ValueError(f"Escolha de 1 a {MAX_FRAMES} quadros. A folha tem {n}.")
    return [[sheet[r * fh:(r + 1) * fh, x * fw:(x + 1) * fw].copy() for x in range(lo - 1, hi)] for r in range(rows)]


def grow2(a: Any) -> Any:
    """scale2x on RGBA"""
    v = np.ascontiguousarray(a).view(np.uint32)[..., 0]
    p = np.pad(v, 1, mode="edge")
    up, down, left, right = p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]
    go = (up != down) & (left != right)
    out = np.empty((v.shape[0] * 2, v.shape[1] * 2), np.uint32)
    out[::2, ::2] = np.where(go & (left == up), left, v)
    out[::2, 1::2] = np.where(go & (up == right), right, v)
    out[1::2, ::2] = np.where(go & (left == down), left, v)
    out[1::2, 1::2] = np.where(go & (down == right), right, v)
    return out[..., None].view(np.uint8).reshape(*out.shape, 4)


def turned(a: Any, anchor: Tuple[float, float], eighths: int) -> Any:
    """the frame turned clockwise by eighths of a turn round the anchor, on a square canvas whose middle is the anchor"""
    ax, ay = int(round(anchor[0])), int(round(anchor[1]))
    r = max(ax, ay, a.shape[1] - ax, a.shape[0] - ay, 1)
    side = 2 * r
    c = np.zeros((side, side, 4), np.uint8)
    c[r - ay:r - ay + a.shape[0], r - ax:r - ax + a.shape[1]] = a
    c[c[..., 3] == 0] = 0
    if eighths % 2:
        half = int(np.ceil(r * 2 ** 0.5)) + 1
        big = grow2(grow2(grow2(c)))
        t = np.pi / 4
        y, x = np.mgrid[0:2 * half, 0:2 * half] + 0.5 - half
        sx, sy = x * np.cos(t) + y * np.sin(t), -x * np.sin(t) + y * np.cos(t)
        ix, iy = np.floor((sx + r) * 8).astype(int), np.floor((sy + r) * 8).astype(int)
        ok = (ix >= 0) & (iy >= 0) & (ix < side * 8) & (iy < side * 8)
        d = np.zeros((2 * half, 2 * half, 4), np.uint8)
        d[ok] = big[iy[ok], ix[ok]]
        c = d
    return np.rot90(c, -(eighths // 2)).copy()  # rot90 turns the other way


def headings(rows: List[List[Any]], layout: str, facing: str, want: int, anchor: Tuple[float, float]) -> Tuple[Dict[str, List[Any]], Tuple[int, int]]:
    """({heading: frames}, anchor in them); want: 1, 4 or 8"""
    names = LAYOUTS[layout]
    need = [""] if want == 1 else LAYOUTS["four"] if want == 4 else ORDER
    a = (int(round(anchor[0])), int(round(anchor[1])))
    if want == 1:
        return {"": rows[0]}, a
    if layout != "one":
        have = dict(zip(names, rows))
        if any(d not in have for d in need):
            raise ValueError("A folha tem quatro direções. Para oito, envie as oito ou uma só para a Forge girar.")
        return {d: have[d] for d in need}, a
    if facing not in ORDER:
        raise ValueError("Diga para onde a arte aponta.")
    out = {d: [turned(f, anchor, (ORDER.index(d) - ORDER.index(facing)) % 8) for f in rows[0]] for d in need}
    side = max(f.shape[0] for v in out.values() for f in v)
    for d, v in out.items():  # straight and diagonal ones on the same square
        pad = (side - v[0].shape[0]) // 2
        out[d] = [np.pad(f, ((pad, pad), (pad, pad), (0, 0))) for f in v]
    return out, (side // 2, side // 2)


def place(by: Dict[str, List[Any]], anchor: Tuple[int, int], point: Tuple[int, int], most: int) -> Tuple[Dict[str, List[Any]], int, int, int, int]:
    """({heading: canvases}, w, h, dx, dy): the smallest canvas of whole tiles with the anchor at `point` of the target tile"""
    box: Optional[List[int]] = None
    for f in (f for v in by.values() for f in v):
        ys, xs = np.nonzero(f[..., 3])
        if len(ys):
            b = [int(xs.min()) - anchor[0] + point[0], int(ys.min()) - anchor[1] + point[1], int(xs.max()) - anchor[0] + point[0], int(ys.max()) - anchor[1] + point[1]]
            box = b if box is None else [min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3])]
    if box is None:
        raise ValueError("A folha está vazia.")
    left, top, right, bottom = max(0, -(box[0] // 32)), max(0, -(box[1] // 32)), max(0, box[2] // 32), max(0, box[3] // 32)
    w, h = left + 1 + right, top + 1 + bottom
    if w > most or h > most:
        raise ValueError(f"A arte ocupa {w} x {h} quadrados. O máximo é {most} x {most}. Use uma arte menor ou outro centro.")
    ox, oy = left * 32 + point[0] - anchor[0], top * 32 + point[1] - anchor[1]
    out: Dict[str, List[Any]] = {}
    for d, v in by.items():
        out[d] = []
        for f in v:
            c = np.zeros((h * 32, w * 32, 4), np.uint8)
            ys, xs = np.nonzero(f[..., 3])
            c[ys + oy, xs + ox] = f[ys, xs]
            out[d].append(c)
    return out, w, h, right, bottom


def sheet_of(cat: str, by: Dict[str, List[Any]], dirs9: Dict[Tuple[int, int], str]) -> Any:
    """the committed sheet: an effect one row a heading, a projectile the client's 3 x 3 directions"""
    if cat == "effect":
        return np.concatenate([np.concatenate(v, 1) for v in by.values()], 0)
    return np.concatenate([np.concatenate([np.concatenate(by[dirs9[(x, y)]], 1) for x in range(3)], 1) for y in range(3)], 0)


def split(cat: str, o: Dict[str, Any], sheet: Any, names: Sequence[str], dirs9: Dict[Tuple[int, int], str]) -> Dict[str, List[Any]]:
    """sheet_of the other way round"""
    W, H, n = o["w"] * 32, o["h"] * 32, o["frames"][0]
    if cat == "effect":
        return {d: [sheet[r * H:(r + 1) * H, f * W:(f + 1) * W] for f in range(n)] for r, d in enumerate(names)}
    return {d: [sheet[y * H:(y + 1) * H, (x * n + f) * W:(x * n + f + 1) * W] for f in range(n)] for (x, y), d in dirs9.items()}
