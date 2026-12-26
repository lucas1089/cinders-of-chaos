#!/usr/bin/env python3
"""Tests of the groups by look (O1143, core/look_groups.py) on pictures drawn here; needs numpy (CI uses the fx venv). The page side is in
editor_core_test.js, the job in editor_test.py."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_run  # noqa: E402
from core import look_groups as L  # noqa: E402


class LookGroupTests(unittest.TestCase):
    """core/look_groups.py on pictures drawn here: a floor in variants with its 12 edges, a wall, twins and strangers"""

    def test_groups_edges_walls_and_twins(self) -> None:
        rng = np.random.default_rng(4)

        def tex(rgb, cover=None, size=32):
            pic = np.zeros((size, size, 4), np.uint8)
            pic[..., :3] = np.clip(np.array(rgb) + rng.integers(-9, 10, (size, size, 1)), 0, 255)
            pic[..., 3] = 255
            if cover is not None:
                pic[np.kron(cover, np.ones((size // 8, size // 8))) < 0.5] = 0
            return pic
        pics, kinds, size = {}, {}, {}

        def put(cid, kind, pic):
            pics[cid], kinds[cid], size[cid] = pic, kind, (pic.shape[1] // 32, pic.shape[0] // 32)
        green, red = (60, 130, 50), (150, 40, 40)
        for i in range(4):
            put(200 + i, "ground", tex(green))
            put(400 + i, "ground", tex(red))
        put(300, "ground", pics[201].copy())
        order = list(rng.permutation(12))  # the pieces come in an order of their own
        for n, p in enumerate(order):
            put(204 + n, "edge", tex(green, L.EDGES[p].reshape(8, 8)))
        for n, shape in enumerate(L.WALLS):
            for k in range(2):
                put(500 + 2 * n + k, "wall", tex((120, 120, 125), shape.reshape(8, 8), 64))
        put(600, "thing", tex((20, 20, 200)))
        put(601, "thing", np.zeros((32, 32, 4), np.uint8))
        rows = [(c, c + 1000, kinds[c], size[c]) for c in pics]
        seen = []
        looks = L.Looks.read(rows, pics.get, lambda a, b: seen.append(a))
        self.assertTrue(seen)
        got = L.report(looks, lambda s: "grass (north edge)" if s < 1300 else "", lambda s: s == 1200)
        floors = [g for g in got["groups"] if g["kind"] == "ground"]
        self.assertEqual([g["ids"] for g in floors], [[1200, 1201, 1202, 1203], [1400, 1401, 1402, 1403]])
        self.assertEqual((floors[0]["twins"], floors[0]["had"], floors[0]["name"]), ([1300], 1, "grass"))
        want = [0] * 12
        for n, p in enumerate(order):
            want[p] = 1204 + n
        self.assertEqual(floors[0]["edge"], want)
        self.assertNotIn("edge", floors[1])
        wall = next(g for g in got["groups"] if g.get("wall"))["wall"]
        self.assertEqual(wall, {"horizontal": [1500, 1501], "vertical": [1502, 1503], "corner": [1504, 1505], "pole": [1506, 1507]})
        self.assertEqual(got["same"], [[1201, 1300]])
        self.assertNotIn(1601, looks.at)  # nothing to see
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a" / "l.npz"
            looks.save(path, "one")
            self.assertEqual(L.report(L.Looks.load(path, "one"), lambda s: "", lambda s: False)["same"], got["same"])
            self.assertEqual([s["rows"] for s in L.Looks.load(path, "one").sets], [s["rows"] for s in looks.edge_sets()])
            self.assertIsNone(L.Looks.load(path, "two"))
            path.write_bytes(path.read_bytes()[:200])
            self.assertIsNone(L.Looks.load(path, "one"))

    def test_edges_that_cover_their_tile(self) -> None:
        cost = 1 - L._turn(L._full()) @ L.EDGE_WAYS[1][0].T
        self.assertEqual(L.fit(cost), tuple(range(12)))
        self.assertEqual(L.fit(np.array([[1.0 if a != (b + 3) % 12 else 0.0 for a in range(12)] for b in range(12)])), tuple((b + 3) % 12 for b in range(12)))
        for name, shapes in (("thin", L.EDGE_WAYS[0][0]), ("full", L.EDGE_WAYS[1][0])):
            for n, slot in enumerate(L.SLOTS):  # n lies in the north, and so on
                grid = shapes[n].reshape(8, 8)
                if "n" in slot:
                    self.assertGreater(grid[0].sum(), grid[7].sum(), (name, slot))
                if "w" in slot:
                    self.assertGreater(grid[:, 0].sum(), grid[:, 7].sum(), (name, slot))


class PageTest(unittest.TestCase):
    def test_an_answer_draws_only_its_own_panel(self) -> None:
        page_run.run(self, "editor_panels")


if __name__ == "__main__":
    unittest.main()
