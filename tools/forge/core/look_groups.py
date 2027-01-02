"""Items grouped by how they look (O1143): variants of one floor, its 12 edges, the pieces of one wall, things of one material, and
items with the very same picture. Everything is read from the client pair on this machine; the cache holds numbers, never a picture.

A look is the first frame of an item as numbers: the light and colour of its pixels (five steps of CIE Lab), how rough it is, and where
its pixels lie on an 8 x 8 grid. Two looks are near when those agree; ids that follow each other count as nearer, because an artist
draws the variants of one thing in a row. The limits were measured against the hand made brushes of the catalogue (tools/forge/README.md
"Agrupar por aparência").
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from .editor_catalog import SLOTS

VERSION = 1
KINDS = ("ground", "edge", "wall", "thing", "item")
# how far two looks may be, by kind: (alike, near, loose)
LIMITS = {"ground": (3.0, 5.0, 8.0), "edge": (3.0, 4.0, 6.0), "wall": (5.0, 7.0, 9.0), "thing": (5.0, 7.0, 9.0), "item": (5.0, 7.0, 9.0)}
STRICT = ("igual", "parecido", "solto")
NEAR_IDS, NEAR_SHARE = 24, 0.75
STEPS = (10, 30, 50, 70, 90)
CHANNELS = np.tile(np.array([0.8, 1.2, 1.2], np.float32), len(STEPS)) / np.sqrt(len(STEPS) * 3)

# where the pixels of each piece lie, 0 to 9 a cell: the mean of the 91 edge sets and 5 wall sets of the catalogue
EDGE_SHAPES = {
    "n": "99999999 89888988 56666666 33444333 11112111 11111111 11111111 11111111",
    "e": "11112489 11112589 11112589 11112489 11112589 11112589 11112589 11112489",
    "s": "11111111 11111111 11111111 11111111 22222222 44555554 88888888 99999999",
    "w": "98632111 98632110 98631111 98631111 98631111 98631111 98631111 98631111",
    "cnw": "98631111 88521111 55431111 32331111 11211110 11111110 11111110 11111000",
    "cne": "11112489 11112467 11111344 11111222 11111111 11111111 01111111 00111111",
    "csw": "11111000 11111110 11111110 11111111 22211111 43211111 86421111 97521111",
    "cse": "00111111 11111111 11111111 11111111 11111122 11111244 11112378 11112489",
    "dnw": "99999999 99999988 99877766 99766543 99754322 99743221 99742211 99732111",
    "dne": "99999999 99899999 66777899 44566689 22334589 11234689 11123589 11112489",
    "dse": "11112589 11123689 11234589 12334589 24445689 45566789 88888899 99999999",
    "dsw": "99632111 99742111 98743211 98753321 98864332 99875555 99988888 99999999",
}
WALL_SHAPES = {
    "horizontal": "00000000 00000000 00000000 99994000 59999400 05999940 00599994 00059999",
    "vertical": "00095000 00099500 00099950 00099995 00049999 00004999 00000499 00000049",
    "corner": "00095000 00099500 00099950 99999995 59999999 05999999 00599999 00059999",
    "pole": "00000000 00000000 00000000 00094000 00049400 00004940 00000494 00000049",
}
WALL_MOST = 0.05


def _shapes(table: Dict[str, str], order: Iterable[str]) -> np.ndarray:
    return np.array([[int(c) / 9 for c in table[k].replace(" ", "")] for k in order], np.float32)


def _full() -> np.ndarray:
    """the other way edges are drawn: a piece covers its tile and only a fringe is cut away on the far side"""
    y, x = np.mgrid[0:8, 0:8] / 7.0
    n, s, w, e = y, 1 - y, x, 1 - x  # how far a cell is from that side
    far = (n, e, s, w, np.maximum(n, w), np.maximum(n, e), np.maximum(s, w), np.maximum(s, e), np.minimum(n, w), np.minimum(n, e), np.minimum(s, e), np.minimum(s, w))
    return (1 - np.array(far, np.float32) ** 3).reshape(12, 64)


def _turn(cover: np.ndarray) -> np.ndarray:
    """a cover as a direction: where the piece lies counts, not how thick it is"""
    c = cover - cover.mean(-1, keepdims=True)
    return c / np.maximum(np.sqrt((c ** 2).sum(-1, keepdims=True)), 0.03)


EDGES, WALLS = _shapes(EDGE_SHAPES, SLOTS), _shapes(WALL_SHAPES, WALL_SHAPES)
# (shapes, the most a set may miss them by): thin edges, edges that cover their tile
EDGE_WAYS = ((_turn(EDGES), 0.35), (_turn(_full()), 0.75))
COVERS = 0.75
_LIN = np.array([((c / 255 + 0.055) / 1.055) ** 2.4 if c > 10 else c / 255 / 12.92 for c in range(256)], np.float32)
_XYZ = (np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]]) / np.array([0.9505, 1.0, 1.089])).astype(np.float32)


def lab(rgb: np.ndarray) -> np.ndarray:
    x = _LIN[rgb] @ _XYZ
    f = np.where(x > 0.008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def measure(pic: np.ndarray) -> Optional[Tuple[np.ndarray, float, np.ndarray, bytes]]:
    """(colours, roughness, 8 x 8 cover, digest) of an RGBA picture whose sides are multiples of 8; None when there is nothing to see"""
    on = pic[..., 3] > 0
    n = int(on.sum())
    if n < 8:
        return None
    look = lab(pic[..., :3])
    px = np.sort(look[on], axis=0)
    colours = px[[min(n - 1, n * s // 100) for s in STEPS]].astype(np.float32).ravel()
    light, rough = look[..., 0], 0.0
    for a, b, u, v in ((light[:, 1:], light[:, :-1], on[:, 1:], on[:, :-1]), (light[1:], light[:-1], on[1:], on[:-1])):
        both = u & v
        k = int(both.sum())
        rough += float(np.abs(a - b)[both].sum()) / k if k else 0.0
    h, w = on.shape
    cover = on.reshape(8, h // 8, 8, w // 8).mean((1, 3)).astype(np.float32).ravel()
    clean = pic.copy()
    clean[~on] = 0
    return colours, rough, cover, hashlib.sha1(b"%dx%d" % (w, h) + clean.tobytes()).digest()


def kind_of(fact: Dict[str, Any]) -> str:
    if fact["o"] == 0:
        return "ground"
    if fact["o"] == 1:
        return "edge"
    if fact.get("pk"):
        return "item"
    return "wall" if fact["o"] == 2 or fact.get("b") else "thing"


class Looks:
    """the measured items, in the order of their client ids"""
    FIELDS = ("server", "client", "kind", "size", "colours", "rough", "cover", "digest")

    def __init__(self, **got: np.ndarray) -> None:
        for k in self.FIELDS:
            setattr(self, k, got[k])
        self.at = {int(s): n for n, s in enumerate(self.server)}
        self.sets: Optional[List[Dict[str, Any]]] = None  # of edges, found once

    @classmethod
    def read(cls, rows: Sequence[Tuple[int, int, str, Tuple[int, int]]], picture: Callable[[int], Optional[np.ndarray]],
             tick: Callable[[int, int], None] = lambda a, b: None) -> "Looks":
        """rows: (client id, server id, kind, (tiles wide, tiles high)); picture(client id) -> RGBA of the first frame"""
        out: List[Tuple[Any, ...]] = []
        for n, (client, server, kind, size) in enumerate(sorted(rows)):
            if n % 200 == 0:
                tick(n, len(rows))
            pic = picture(client)
            got = measure(pic) if pic is not None else None
            if got:
                out.append((server, client, KINDS.index(kind), size[0] * 16 + size[1], *got))
        cols = list(zip(*out)) if out else [()] * len(cls.FIELDS)
        kinds = (np.int32, np.int32, np.int8, np.int32, np.float32, np.float32, np.float32)
        got_all = {k: np.array(c, t) for k, c, t in zip(cls.FIELDS, cols, kinds)}
        got_all["digest"] = np.frombuffer(b"".join(cols[7]), np.uint8).reshape(-1, 20)
        return cls(**got_all)

    def save(self, path: Path, key: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        with tmp.open("wb") as fh:
            np.savez(fh, key=np.array(key), sets=np.array([[*s["rows"], s["score"]] for s in self.edge_sets()], np.int32).reshape(-1, 13), **{k: getattr(self, k) for k in self.FIELDS})
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path, key: str) -> Optional["Looks"]:
        """the kept numbers of this very pair, None when there are none"""
        try:
            with path.open("rb") as fh, np.load(fh, allow_pickle=False) as z:  # opened here: Windows cannot replace a file left open
                if str(z["key"]) != key:
                    return None
                got = cls(**{k: z[k] for k in cls.FIELDS})
                got.sets = [{"rows": r[:12], "score": r[12]} for r in z["sets"].tolist()]
                return got
        except (OSError, ValueError, KeyError, EOFError):
            return None
        except Exception as exc:  # a file cut in the middle is no zip any more
            if type(exc).__name__ in ("BadZipFile", "UnpicklingError"):
                return None
            raise

    # ------------------------------------------------------------ groups
    def rows(self, kind: str) -> np.ndarray:
        return np.nonzero(self.kind == KINDS.index(kind))[0]

    def group(self, rows: Iterable[int], kind: str, strict: str = "parecido") -> List[List[int]]:
        """rows put together by look, in the order of the client ids: a row joins the nearest group within the limit, else it opens one"""
        limit = LIMITS[kind][STRICT.index(strict)]
        full = kind == "ground"
        pools: Dict[Tuple[int, bool], List[int]] = {}
        for r in rows:  # a floor that shows what is under it is no variant of one that does not
            pools.setdefault((int(self.size[r]), bool(full and self.cover[r].mean() > 0.97)), []).append(int(r))
        out: List[List[int]] = []
        for pool in pools.values():
            n = 0
            colours, rough = np.zeros((len(pool), self.colours.shape[1]), np.float32), np.zeros(len(pool), np.float32)
            cover, last, groups = np.zeros((len(pool), 64), np.float32), np.zeros(len(pool), np.int64), []
            for r in pool:
                best = -1
                if n:
                    d = np.sqrt((((colours[:n] - self.colours[r]) * CHANNELS) ** 2).sum(1)) + 0.35 * np.abs(rough[:n] - self.rough[r])
                    d = np.where(self.client[r] - last[:n] <= NEAR_IDS, d * NEAR_SHARE, d)
                    may = np.nonzero(d <= limit)[0]
                    if len(may):
                        d = d[may]
                        if kind not in ("ground", "edge"):  # the shape only of those whose colours fit
                            d = d + 12 * np.abs(cover[may] - self.cover[r]).mean(1) * np.where(self.client[r] - last[may] <= NEAR_IDS, NEAR_SHARE, 1)
                        k = int(d.argmin())
                        best = int(may[k]) if d[k] <= limit else -1
                if best < 0:
                    best, n = n, n + 1
                    groups.append([])
                    colours[best], rough[best], cover[best] = self.colours[r], self.rough[r], self.cover[r]
                else:
                    k = 1 / (min(len(groups[best]), 30) + 1)
                    colours[best] += (self.colours[r] - colours[best]) * k
                    rough[best] += (self.rough[r] - rough[best]) * k
                    cover[best] += (self.cover[r] - cover[best]) * k
                groups[best].append(r)
                last[best] = self.client[r]
            out += groups
        return sorted(out, key=lambda g: g[0])

    def near(self, server: int, most: int) -> List[Tuple[int, int]]:
        """(server id, how alike 0-100) of the items of the same kind and size that look most like this one; twins count once"""
        r = self.at[server]
        rows = np.nonzero((self.kind == self.kind[r]) & (self.size == self.size[r]))[0]
        d = np.sqrt((((self.colours[rows] - self.colours[r]) * CHANNELS) ** 2).sum(1)) + 0.35 * np.abs(self.rough[rows] - self.rough[r]) + 12 * np.abs(self.cover[rows] - self.cover[r]).mean(1)
        out: List[Tuple[int, int]] = []
        seen = {self.digest[r].tobytes()}
        for k in np.argsort(d, kind="stable"):
            look = self.digest[rows[k]].tobytes()
            if look in seen:
                continue
            seen.add(look)
            out.append((int(self.server[rows[k]]), int(round(100 * float(np.exp(-d[k] / 12))))))
            if len(out) >= most:
                break
        return out

    def same(self) -> List[List[int]]:
        """items with the very same picture"""
        by: Dict[bytes, List[int]] = {}
        for r in range(len(self.server)):
            by.setdefault(self.digest[r].tobytes(), []).append(r)
        return [g for g in by.values() if len(g) > 1]

    # ------------------------------------------------------------ the 12 pieces of an edge, the 4 of a wall
    def edge_sets(self, tick: Callable[[int, int], None] = lambda a, b: None) -> List[Dict[str, Any]]:
        """runs of 12 edge pieces that fill the 12 places of a border: {rows in the order of SLOTS, score 0-100}"""
        if self.sets is None:
            self.sets = self._edge_sets(tick)
        return self.sets

    def _edge_sets(self, tick: Callable[[int, int], None]) -> List[Dict[str, Any]]:
        rows = [int(r) for r in self.rows("edge") if self.size[r] == 17]
        if len(rows) < 12:
            return []
        ids = self.client[rows]
        turned = _turn(self.cover[rows])
        costs = [1 - turned @ shapes.T for shapes, _most in EDGE_WAYS]
        places = [c.argmin(1).tolist() for c in costs]
        filled = self.cover[rows].mean(1)
        found = []
        for a in range(len(rows) - 11):
            if a % 200 == 0:
                tick(a, len(rows))
            gap = int(ids[a + 11] - ids[a]) - 11
            way = int(filled[a:a + 12].mean() > COVERS)
            cost, most = costs[way], EDGE_WAYS[way][1]
            kinds = len(set(places[way][a:a + 12]))
            if gap > 4 or kinds < (6 if way else 9):
                continue
            if float(cost[a:a + 12].min(1).mean()) > most:
                continue
            order = tuple(places[way][a:a + 12]) if kinds == 12 else fit(cost[a:a + 12])
            miss = float(sum(cost[a + n, p] for n, p in enumerate(order)) / 12 / most)
            if miss > 1:
                continue
            tone = self.colours[rows[a:a + 12]]
            spread = float(np.sqrt((((tone - tone.mean(0)) * CHANNELS) ** 2).sum(1)).mean())
            opens = a == 0 or ids[a] - ids[a - 1] > 1  # a set starts where the row of ids starts
            closes = a + 12 == len(rows) or ids[a + 12] - ids[a + 11] > 1
            found.append((miss + 0.03 * spread + 0.2 * gap - 0.15 * opens - 0.15 * closes, a, order, miss, spread))
        out, used = [], set()
        for _s, a, order, miss, spread in sorted(found):
            if spread > 16 or not used.isdisjoint(range(a, a + 12)):
                continue
            used.update(range(a, a + 12))
            slots = [0] * 12
            for n, p in enumerate(order):
                slots[p] = rows[a + n]
            out.append({"rows": slots, "score": round(100 - 60 * miss)})
        return sorted(out, key=lambda s: min(s["rows"]))

    def floor_of(self, edge: Dict[str, Any], groups: List[List[int]]) -> int:
        """the group of floors an edge set was drawn for (its colour, and the ids right before it), -1 when none fits"""
        tone, first = np.median(self.colours[edge["rows"]], axis=0), int(self.client[edge["rows"]].min())
        best, near = -1, 9.0
        for n, g in enumerate(groups):
            d = np.sqrt((((self.colours[g] - tone) * CHANNELS) ** 2).sum(1))
            gap = first - self.client[g]
            d = np.where((gap > 0) & (gap <= 16), d * 0.4, np.where(np.abs(gap) <= 40, d * 0.8, d + 3))
            if float(d.min()) < near:
                best, near = n, float(d.min())
        return best

    def wall_slots(self, group: List[int]) -> Optional[Dict[str, List[int]]]:
        """the pieces of a group by the way they run, None when they are no wall"""
        cost = ((self.cover[group][:, None] - WALLS[None]) ** 2).mean(-1)
        out: Dict[str, List[int]] = {k: [] for k in WALL_SHAPES}
        for n, r in enumerate(group):
            if self.size[r] == 34 and cost[n].min() <= WALL_MOST:
                out[list(WALL_SHAPES)[int(cost[n].argmin())]].append(r)
        return out if out["horizontal"] and out["vertical"] and (out["corner"] or out["pole"]) else None


def fit(cost: np.ndarray) -> Tuple[int, ...]:
    """the place of each of the 12 pieces with the least total cost, one piece a place"""
    best: Dict[int, Tuple[float, Tuple[int, ...]]] = {0: (0.0, ())}
    for row in cost.tolist():
        step: Dict[int, Tuple[float, Tuple[int, ...]]] = {}
        for mask, (total, way) in best.items():
            for k, c in enumerate(row):
                if not mask >> k & 1:
                    m, v = mask | 1 << k, total + c
                    if m not in step or v < step[m][0]:
                        step[m] = (v, way + (k,))
        best = step
    return next(iter(best.values()))[1]


def title(names: Iterable[str]) -> str:
    """the word most items of a group are called, without the side of the piece"""
    seen = Counter(re.sub(r"\s*\((north|south|east|west)[^)]*\)|\s+edge(\s+\w+)?$", "", n or "").strip() for n in names)
    seen.pop("", None)
    return seen.most_common(1)[0][0][:40] if seen else ""


def report(looks: Looks, name_of: Callable[[int], str], known: Callable[[int], bool], strict: str = "parecido",
           tick: Callable[[int, int], None] = lambda a, b: None) -> Dict[str, Any]:
    """what the panel shows: {groups: [{kind, name, ids, twins, had, edge, score, wall}], items, twins}"""
    ids = lambda rows: [int(looks.server[r]) for r in rows]  # noqa: E731
    out: List[Dict[str, Any]] = []

    def add(kind: str, rows: List[int], **more: Any) -> Dict[str, Any]:
        first: Dict[bytes, int] = {}
        for r in rows:
            first.setdefault(looks.digest[r].tobytes(), r)
        one = sorted(first.values())
        row = {"kind": kind, "name": title(name_of(i) for i in ids(rows)), "ids": ids(one), "twins": ids(sorted(set(rows) - set(one))),
               "had": sum(known(i) for i in ids(rows)), **more}
        out.append(row)
        return row

    sets = looks.edge_sets(lambda a, b: tick(a, 2 * b))
    floors = [g for g in looks.group(looks.rows("ground"), "ground", strict)]
    shown = [add("ground", g) for g in floors]
    in_set = set()
    for s in sets:
        in_set.update(s["rows"])
        row = add("edge", s["rows"], edge=ids(s["rows"]), score=s["score"])
        at = looks.floor_of(s, floors)
        if at >= 0:
            row["floor"] = shown[at]["ids"][0]
            if s["score"] > shown[at].get("score", -1):
                shown[at].update(edge=row["edge"], score=s["score"])
    done = 0
    for kind in ("edge", "wall", "thing", "item"):
        rows = [int(r) for r in looks.rows(kind) if int(r) not in in_set]
        for g in looks.group(rows, kind, strict):
            if len(g) > 1:
                walls = looks.wall_slots(g) if kind == "wall" else None
                add(kind, g, **({"wall": {k: ids(v) for k, v in walls.items()}} if walls else {}))
        done += 1
        tick(4 + done, 8)
    same = [ids(g) for g in looks.same()]
    return {"groups": [g for g in out if len(g["ids"]) + len(g["twins"]) > 1 or g.get("edge")], "same": same, "items": len(looks.server), "strict": strict}


__all__ = ["KINDS", "STRICT", "Looks", "fit", "kind_of", "measure", "report", "title"]
