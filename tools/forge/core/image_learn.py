"""Reads a map picture (a screenshot or a painted sketch) as cells of the map learner.

Every square of the picture is described by a few numbers (mean colour, contrast, colour of its darkest and lightest part) and named
after the nearest look the model knows. The looks come from real maps drawn with our own sprites (`tools/forge/learn_maps.py --looks`).
Everything runs on this machine. Needs Pillow and numpy, as the sprite views of the Forge do.
"""
from __future__ import annotations

import io
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from . import map_learn as L

MAX_PIXELS = 40_000_000
MAX_CELLS = 512
SIZES = range(12, 101)


def open_image(raw: bytes) -> "np.ndarray":
    from PIL import Image  # type: ignore

    try:
        img = Image.open(io.BytesIO(raw))
        if img.width * img.height > MAX_PIXELS:
            raise ValueError("Imagem grande demais: até 40 milhões de pixels.")
        return np.asarray(img.convert("RGB"), dtype=np.float32)
    except (OSError, SyntaxError) as e:
        raise ValueError("A imagem não pôde ser lida.") from e


def tile_size(px: "np.ndarray") -> int:
    """side of one tile in pixels: ground art repeats tile by tile, so the picture looks like itself moved by one tile"""
    g = px[:1400, :1400].mean(axis=2)
    g = np.diff(g, axis=1)[:-1] + np.diff(g, axis=0)[:, :-1]
    g = g - g.mean()
    base = float((g * g).mean()) or 1.0
    score = {}
    for p in SIZES:
        if min(g.shape) < 3 * p:
            break
        score[p] = float((g[:, p:] * g[:, :-p]).mean() + (g[p:] * g[:-p]).mean()) / (2 * base)
    if not score:
        return 32
    lift = {p: v - (score.get(p - 2, v) + score.get(p + 2, v)) / 2 for p, v in score.items()}
    top = max(lift.values())
    if top < 0.02:
        return 32
    return min(p for p, v in lift.items() if v >= 0.7 * top)


def features(px: "np.ndarray", size: int) -> Tuple["np.ndarray", int, int]:
    """one row of numbers per square of `size` pixels"""
    if size == 1:
        h, w = min(px.shape[0], MAX_CELLS), min(px.shape[1], MAX_CELLS)
        flat = px[:h, :w].reshape(-1, 3)
        return np.concatenate([flat, np.zeros((len(flat), 1)), flat, flat], axis=1), w, h
    h, w = min(px.shape[0] // size, MAX_CELLS), min(px.shape[1] // size, MAX_CELLS)
    if w < 4 or h < 4:
        raise ValueError("Imagem pequena demais para esse tamanho de tile.")
    q = px[:h * size, :w * size].reshape(h, size, w, size, 3).transpose(0, 2, 1, 3, 4).reshape(h * w, size * size, 3)
    luma = q @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    n = max(1, size * size // 5)
    order = np.argsort(luma, axis=1)
    dark = np.take_along_axis(q, order[:, :n, None], axis=1).mean(axis=1)
    light = np.take_along_axis(q, order[:, -n:, None], axis=1).mean(axis=1)
    return np.concatenate([q.mean(axis=1), luma.std(axis=1)[:, None] * 1.5, dark, light], axis=1), w, h


def train(x: "np.ndarray", labels: "np.ndarray", each: int = 14, rounds: int = 12, seed: int = 5) -> List[List[int]]:
    """looks: for every (cell, biome) pair a few typical squares, as [cell, biome, ten numbers]"""
    rnd = np.random.default_rng(seed)
    out: List[List[int]] = []
    for lab in np.unique(labels):
        if lab // 16 in (L.VOID, L.DOOR):  # a door has no colour of its own
            continue
        q = x[labels == lab]
        if len(q) < 60:
            continue
        k = min(each, len(q) // 20)
        c = q[rnd.choice(len(q), k, replace=False)]
        for _ in range(rounds):
            near = ((q[:, None] - c[None]) ** 2).sum(axis=2).argmin(axis=1)
            c = np.stack([q[near == i].mean(axis=0) if (near == i).any() else c[i] for i in range(k)])
        out += [[int(lab) // 16, int(lab) % 16] + [int(round(v)) for v in row] for row in c]
    return [[L.VOID, 0] + [0] * 10] + out  # black is nothing


def read_picture(raw: bytes, looks: List[List[int]], size: Optional[int] = None) -> Dict[str, Any]:
    """the picture as a grid of learner cells, with its biome and the tile size used"""
    if not looks:
        raise ValueError("O modelo ainda não sabe ler imagens.")
    px = open_image(raw)
    size = int(size) if size else tile_size(px)
    if size != 1 and not 4 <= size <= 256:
        raise ValueError("Tamanho de tile fora do limite.")
    x, w, h = features(px, size)
    know = np.array([r[2:] for r in looks], dtype=np.float32)
    if size == 1:  # a painted sketch has flat colours: only the mean counts
        x, know = x[:, :3], know[:, :3]
    pick = np.concatenate([((x[i:i + 4096, None] - know[None]) ** 2).sum(axis=2).argmin(axis=1) for i in range(0, len(x), 4096)])
    cell = np.array([r[0] for r in looks], dtype=np.uint8)[pick].reshape(h, w)
    biome = np.array([r[1] for r in looks], dtype=np.uint8)[pick]
    if size != 1:
        cell = settle(settle(cell))
    vote = Counter(int(b) for b, c in zip(biome, cell.reshape(-1)) if c in L.OPEN or (c == L.LIQUID and b == L.BIOMES.index("lava")))
    return {"w": w, "h": h, "size": size, "cells": cell.reshape(-1).tolist(), "biome": L.BIOMES[vote.most_common(1)[0][0]] if vote else "pedra",
            "shares": {L.CELLS[c]: round(float((cell == c).mean()), 3) for c in range(8) if (cell == c).any()}}


def settle(cell: "np.ndarray") -> "np.ndarray":
    """a square that disagrees with five of its eight neighbours takes their kind: one tree is no wall"""
    pad = np.pad(cell, 1, mode="edge")
    near = np.stack([pad[1 + b:1 + b + cell.shape[0], 1 + a:1 + a + cell.shape[1]] for a, b in L.RING])
    count = np.stack([(near == k).sum(axis=0) for k in range(8)])
    return np.where(count.max(axis=0) >= 5, count.argmax(axis=0), cell).astype(np.uint8)


def learn_picture(m: Dict[str, Any], got: Dict[str, Any], known: set) -> Counter:
    """adds a read picture to a model: the shape of its land and its biome, never the picture. Smaller ones are mirrored up to a window.
    Rooms and walls are not learned from colours: a picture that is mostly built teaches nothing"""
    out: Counter = Counter()
    grid = np.array(got["cells"], dtype=np.uint8).reshape(got["h"], got["w"])
    if min(grid.shape) < 12:
        raise ValueError("A imagem mostra tiles de menos para ensinar.")
    share = [float((grid == c).mean()) for c in range(8)]
    if share[L.WALL] > 0.15 or share[L.BUILT] + share[L.PAVE] > share[L.NATURE]:
        raise ValueError("A imagem mostra construções; imagens só ensinam terreno.")
    grid = np.array([L.VOID, L.NATURE, L.ROCK, L.ROCK, L.NATURE, L.NATURE, L.LIQUID, L.NATURE], dtype=np.uint8)[grid]
    deep = share[L.ROCK] + share[L.WALL] + share[L.VOID] > 0.25 and got["biome"] not in ("floresta", "gelo")  # rock all round: a cave
    for y in range(0, max(1, grid.shape[0] - 11), L.W):
        for x in range(0, max(1, grid.shape[1] - 11), L.W):
            part = grid[y:y + L.W, x:x + L.W]
            if min(part.shape) < 12:
                continue
            while min(part.shape) < L.W:
                part = np.pad(part, ((0, min(part.shape[0] - 1, L.W - part.shape[0])), (0, min(part.shape[1] - 1, L.W - part.shape[1]))), mode="reflect")
            w = L.Window()
            w.cell, w.seen = bytearray(part.astype(np.uint8).tobytes()), L.W * L.W
            w.biome = bytearray([L.BIOMES.index(got["biome"])]) * (L.W * L.W)
            fam = L.learn_window(m, w, 8 if deep else 7, known)
            if fam:
                out[fam] += 1
    if out:
        m["sources"]["images"] += 1
    return out
