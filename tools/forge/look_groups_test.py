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
import forge  # noqa: E402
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
        alike = looks.near(1200, 3)  # its variants first, its twin once, then the red floor
        self.assertEqual(({i for i, _ in alike[:3]}, [n for _, n in alike] == sorted((n for _, n in alike), reverse=True)), ({1201, 1202, 1203}, True))
        self.assertGreater(alike[0][1], 60)
        self.assertLess(looks.near(1200, 9)[3][1], 20)
        self.assertEqual(len(looks.near(1201, 50)), 7)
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


class ClientMapTest(unittest.TestCase):
    """the open map as the minimap of our client (O1346): here because the tool that writes it needs numpy"""

    def test_the_map_with_its_unsaved_tiles_reads_back(self) -> None:
        for d in ("server/tools", "tools/map"):
            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / d))
        import audit_map_synth
        import gen_revealed_map
        from core.config import ForgeConfig
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(__file__).resolve().parents[2]
            server, app = forge.create_server(port=0, config_path=Path(tmp) / "forge.json", cfg=ForgeConfig(repo_dir=str(repo)))
            self.addCleanup(server.server_close)
            ed = app.editor
            ed.root = Path(tmp) / "editor"
            ed.new("ilha", 2048, 2048)
            ed.apply({"open": ed.name, "tiles": [[1000, 1000, 7, 0, 0, [100]], [1001, 1000, 7, 0, 0, [100, 200]]]})
            with self.assertRaisesRegex(ValueError, "Falta a pasta data"):
                ed._client_map({}, lambda a, b: None)
            ed.facts.base_dir = Path(tmp) / "data"
            audit_map_synth.write_items(str(Path(tmp) / "data" / "items"), {100: dict(name="grass", group=1), 200: dict(name="stone wall", flags=1, order=2)})
            got = ed._client_map({}, lambda a, b: None)
            raw, _kind, name = ed.http_get("client-map", lambda k: "")
            self.assertEqual((name, len(raw)), (ed.name + ".otmm", got["size"]))
            block = gen_revealed_map.read_otmm(raw)[(960, 960, 7)]
            on, wall = block[40 * 64 + 40], block[40 * 64 + 41]
            self.assertEqual((int(on["flags"]) & gen_revealed_map.F_NOT_WALKABLE, bool(int(wall["flags"]) & gen_revealed_map.F_NOT_WALKABLE)), (0, True))


class PageTest(unittest.TestCase):
    def test_an_answer_draws_only_its_own_panel(self) -> None:
        page_run.run(self, "editor_panels")


if __name__ == "__main__":
    unittest.main()
