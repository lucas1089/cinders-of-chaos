#!/usr/bin/env python3
"""Tests of what the Forge learns from maps and pictures (core/map_learn.py, core/image_learn.py, learn_maps.py --check, the store's
lessons). Synthetic maps and pictures only."""
from __future__ import annotations

import io
import json
import re
import struct
import sys
import tempfile
import time
import unittest
import zipfile
import zlib
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(FORGE_DIR.parent / "ci"))
import testskip  # noqa: E402

import learn_maps  # noqa: E402
from core import map_learn as L  # noqa: E402
from core.otbm_edit import OtbmDoc  # noqa: E402

FACTS = {1: {"n": "grass", "o": 0}, 2: {"n": "shallow water", "o": 0, "b": 1}, 3: {"n": "earth", "o": 0, "b": 1}, 4: {"n": "stone wall", "o": 2, "b": 1},
         5: {"n": "closed door", "o": 5, "b": 1}, 6: {"n": "stone floor", "o": 0}, 7: {"n": "cobbled pavement", "o": 0}, 8: {"n": "bush", "o": 2, "b": 1},
         9: {"n": "dirt floor", "o": 0}, 10: {"n": "fire", "o": 5}, 11: {"n": "gold coin", "o": 5, "pk": 1}, 12: {"n": "lava", "o": 0, "b": 1},
         20: {"n": "giant tree", "o": 2, "b": 1}, 21: {"n": "giant tree", "o": 2, "b": 1}, 30001: {"n": "ash grass", "o": 0}}


def facts(i: int) -> dict:
    return FACTS.get(i, {"unk": 1})


def cave_map(z: int = 8) -> OtbmDoc:
    d = OtbmDoc(width=2048, height=2048)
    for y in range(96):
        for x in range(96):
            hole = (x // 9 + y // 7) % 3 == 0 or 20 < y < 24
            d.set((480 + x, 480 + y, z), [0, 0, [9 if hole else 3] + ([8] if hole and x % 9 == 4 and y % 5 == 0 else [])])
    return d


def town_map() -> OtbmDoc:
    d = OtbmDoc(width=2048, height=2048)
    for y in range(48):
        for x in range(48):
            a, b = x % 12, y % 12
            t = [7] if a > 8 or b > 8 or not a or not b else [6, 4] if a in (1, 8) or b in (1, 8) else [6] if 1 < a < 8 and 1 < b < 8 else [7]
            if (a, b) == (4, 8):
                t = [6, 5]
            d.set((480 + x, 480 + y, 7), [0, 1 if t[0] == 6 else 0, t])
    return d


class MapTests(unittest.TestCase):
    def test_kinds(self) -> None:
        k = L.Kinds(facts)
        self.assertEqual([k.of(i)[:2] for i in (1, 2, 3, 4, 5, 6, 7)], [("g", L.NATURE), ("g", L.LIQUID), ("g", L.ROCK), ("w", L.WALL), ("w", L.DOOR), ("g", L.BUILT), ("g", L.PAVE)])
        self.assertEqual([k.of(i)[0] for i in (8, 10, 11, 999)], ["d", "-", "-", "?"])
        self.assertEqual((k.of(30001)[0], L.Kinds(facts, True).of(30001)[0]), ("?", "g"))  # another server's id is not our art

    def test_reader_answers_like_the_editor(self) -> None:
        d = town_map()
        d.set((490, 490, 7), [1, 9, [6, {"i": 5, "a": 0xFE, "u": 0xFDFF, "t": "x", "c": [2, 3]}]])  # escapes and a container
        win = L.read_windows(d.to_bytes(), L.Kinds(facts))
        self.assertEqual(list(win), [(7, 10, 10)])
        w = win[(7, 10, 10)]
        self.assertEqual(w.cell[10 * L.W + 10], L.DOOR)
        self.assertEqual((w.seen, w.cell[0], w.cell[2 * L.W + 2], w.cell[L.W + 1]), (48 * 48, L.PAVE, L.BUILT, L.WALL))
        with self.assertRaises(ValueError):
            L.read_windows(b"no map here at all", L.Kinds(facts))

    def test_client_ids(self) -> None:
        d = OtbmDoc(width=2048, height=2048, version=4)
        d.set((480, 480, 7), [0, 0, [501]])
        self.assertEqual(L.read_windows(d.to_bytes(), L.Kinds(facts), {501: 2})[(7, 10, 10)].cell[0], L.LIQUID)

    def test_a_map_with_an_item_list_of_its_own(self) -> None:
        """an item we have too counts as ours, another only shuts or opens its tile and is never a decoration"""
        def node(sid: int, client: int, group: int, flags: int, colour: int = -1) -> bytes:
            body = bytes([group]) + struct.pack("<IBHHBHH", flags, 0x10, 2, sid, 0x11, 2, client)
            body += struct.pack("<BHH", 0x21, 2, colour) if colour >= 0 else b""
            return b"\xfe" + re.sub(rb"([\xfd\xfe\xff])", lambda m: b"\xfd" + m.group(1), body) + b"\xff"
        otb = b"\0\0\0\0\xfe\0" + b"".join((node(40001, 901, 1, 0), node(40002, 902, 1, 0, 179), node(40003, 903, 1, 1, 179), node(40004, 904, 0, 3),
                                              node(40005, 905, 0, 1), node(65278, 906, 1, 1, 51))) + b"\xff"
        self.assertEqual([r[0] for r in L.read_otb(otb)], [40001, 40002, 40003, 40004, 40005, 65278])
        ice = L.BIOMES.index("gelo")
        for client in (False, True):
            k = L.Kinds(facts).with_otb(otb, {901: 1}, client)
            d = OtbmDoc(width=2048, height=2048)
            ids = [901, 902, 903, 904, 905, 906, 999] if client else [40001, 40002, 40003, 40004, 40005, 65278, 40999]
            for x, i in enumerate(ids):
                d.set((480 + x, 480, 7), [0, 0, [i]])
            w = L.read_windows(d.to_bytes(), k)[(7, 10, 10)]
            self.assertEqual(list(w.cell[:7]), [L.NATURE, L.NATURE, L.ROCK, L.WALL, 0, L.LIQUID, 0])
            self.assertEqual((w.biome[1], w.items, w.unknown), (ice, [], 1))
        with self.assertRaises(ValueError):
            L.Kinds(facts).with_otb(b"no list", {})

    def test_cave_and_town(self) -> None:
        m, known = L.new_model(), set()
        self.assertEqual(L.learn_map(m, cave_map().to_bytes(), L.Kinds(facts), known), {"caverna": 4})
        self.assertEqual(L.learn_map(m, cave_map().to_bytes(), L.Kinds(facts), known), {})  # the same place teaches once
        self.assertEqual(L.learn_map(m, town_map().to_bytes(), L.Kinds(facts), known), {"cidade": 1})
        f = m["families"]
        self.assertIn("6x6x9", f["cidade"]["rooms"])
        self.assertEqual(max(f["cidade"]["doors"], key=f["cidade"]["doors"].get), "1")
        self.assertIn("8x8", f["cidade"]["buildings"])
        self.assertTrue(f["caverna"]["l1"] and f["caverna"]["l0"] and f["caverna"]["mix"])
        self.assertIn("8", m["decor"]["caverna"]["items"])
        self.assertEqual(m["sources"]["maps"], 2)
        self.assertEqual(L.problems(m), [])

    def test_pieces_of_a_bigger_thing_are_no_decoration(self) -> None:
        d = cave_map()
        for y in range(490, 570, 4):
            for x in range(485, 570, 4):
                d.set((x, y, 8), [0, 0, [9, 20]])
                d.set((x + 1, y, 8), [0, 0, [9, 21]])
        m = L.new_model()
        L.learn_map(m, d.to_bytes(), L.Kinds(facts), set())
        self.assertEqual({"20", "21"} & set(L.prune(m)["decor"]["caverna"]["items"]), set())

    def test_merge_prune_problems(self) -> None:
        a, b = L.new_model(), L.new_model()
        L.learn_map(b, cave_map().to_bytes(), L.Kinds(facts), set())
        L.merge(L.merge(a, b), b, 3)
        self.assertEqual(a["families"]["caverna"]["windows"], 16)
        self.assertEqual(a["sources"]["maps"], 2)
        L.prune(a, {"l1": 5, "l0": 4, "sizes": 3, "decor": 1})
        self.assertEqual((len(a["families"]["caverna"]["l1"]), len(a["decor"]["caverna"]["items"])), (5, 1))
        a["families"]["caverna"]["l1"]["480,480,8"] = [1, 0, 0]
        self.assertTrue(L.problems(a))
        self.assertTrue(L.problems({"v": 0}))
        with self.assertRaises(ValueError):
            L.merge(L.new_model(), {"v": 99})

    def test_shipped_model(self) -> None:
        self.assertEqual(learn_maps.check(), [])
        text = learn_maps.MODEL.read_text(encoding="utf-8")
        self.assertLess(len(text), 2_500_000)
        self.assertNotRegex(text.lower(), r"otbm|\.png|/")  # no source is named


class PictureTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            import numpy as np
            from PIL import Image  # noqa: F401
        except ImportError:
            self.skipTest(testskip.skip("numpy and Pillow", "the picture lessons"))
        self.np = np
        self.looks = json.loads(learn_maps.MODEL.read_text(encoding="utf-8"))["looks"]

    def png(self, px) -> bytes:
        from PIL import Image

        b = io.BytesIO()
        Image.fromarray(px.astype("uint8")).save(b, "PNG")
        return b.getvalue()

    def island(self, size: int):
        np = self.np
        rnd = np.random.default_rng(1)
        grass, sea = ([70, 130, 40] + rnd.normal(0, 14, (size, size, 1))), ([30, 70, 160] + rnd.normal(0, 14, (size, size, 1)))
        return np.concatenate([np.concatenate([grass if (x - 20) ** 2 + (y - 15) ** 2 < 120 else sea for x in range(40)], axis=1) for y in range(30)]).clip(0, 255)

    def test_tile_size(self) -> None:
        from core import image_learn as I

        for size in (24, 32, 40):
            self.assertEqual(I.tile_size(self.island(size).astype("float32")), size)

    def test_reads_and_learns_an_island(self) -> None:
        from core import image_learn as I

        for raw, size in ((self.png(self.island(32)), None), (self.png(self.island(32)[::32, ::32]), 1)):
            looks = [[L.NATURE, 0, 70, 130, 40, 20, 50, 110, 20, 90, 150, 60], [L.LIQUID, 8, 30, 70, 160, 20, 10, 50, 140, 50, 90, 180]] if size == 1 else [
                [L.NATURE, 0, 70, 130, 40, 21, 50, 110, 20, 90, 150, 60], [L.LIQUID, 8, 30, 70, 160, 21, 10, 50, 140, 50, 90, 180]]
            got = I.read_picture(raw, looks, size)
            self.assertEqual((got["w"], got["h"], got["biome"]), (40, 30, "floresta"))
            self.assertEqual((got["cells"][15 * 40 + 20], got["cells"][0]), (L.NATURE, L.LIQUID))
            m = L.new_model()
            self.assertEqual(I.learn_picture(m, got, set()), {"costa": 1})
            self.assertEqual((m["sources"]["images"], L.problems(m)), (1, []))

    def test_refusals(self) -> None:
        from core import image_learn as I

        with self.assertRaises(ValueError):
            I.read_picture(b"nothing", self.looks)
        with self.assertRaises(ValueError):
            I.read_picture(self.png(self.island(32)), [])
        with self.assertRaises(ValueError):  # rooms are not read from colours
            I.learn_picture(L.new_model(), {"w": 20, "h": 20, "cells": [L.BUILT] * 300 + [L.WALL] * 100, "biome": "pedra"}, set())


class StoreTests(unittest.TestCase):
    def test_lessons(self) -> None:
        import forge as forge_srv
        from core.config import ForgeConfig

        with tempfile.TemporaryDirectory() as tmp:
            srv, app = forge_srv.create_server(port=0, config_path=Path(tmp) / "forge.json", cfg=ForgeConfig(repo_dir=str(FORGE_DIR.parent.parent)))
            self.addCleanup(srv.server_close)
            ed = app.editor
            ed.root = Path(tmp) / "out"
            ed.facts._ready = True
            ed.facts._facts = {i: dict(FACTS.get(i, {"unk": 1})) for i in range(1, 40000)}
            before = ed.learned()
            self.assertNotIn("looks", before)
            box = io.BytesIO()
            with zipfile.ZipFile(box, "w") as z:
                z.writestr("a/cave.otbm", cave_map().to_bytes())
                z.writestr("a/readme.txt", "x")
                z.writestr("bad.otbm", b"nope")
            rec = ed.upload("maps.zip", box.getvalue(), "teach")
            for _ in range(400):
                job = app.jobs.get(rec["id"] if isinstance(rec, dict) else rec.id)
                job = job if isinstance(job, dict) else job.to_dict()
                if job["status"] not in ("running", "pending", "queued"):
                    break
                time.sleep(0.05)
            self.assertEqual(job["status"], "passed", job)
            self.assertEqual([(f["name"], f["windows"]) for f in job["result"]["files"]], [("cave.otbm", 4), ("bad.otbm", 0)])
            after = ed.learned()
            self.assertEqual(after["own"]["families"], {"caverna": 4})
            self.assertGreater(after["families"]["caverna"]["windows"], before["families"]["caverna"]["windows"])
            ed.new("cave", 2048, 2048)
            for what in ("dirs", "nothing"):
                with self.assertRaises(ValueError):
                    ed._teach_sources({"what": what}, None)
            self.assertEqual([s[2] for s in ed._teach_sources({"what": "open"}, None)], [True])
            self.assertEqual(ed.forget()["own"]["families"], {})


def minimap(tile, side=192, z=8, version=1):
    """a client's minimap file: tile(x, y) -> (flags, colour)"""
    out = b"OTMM" + struct.pack("<HHI", 12, version, 0)
    for by in range(0, side, 64):
        for bx in range(0, side, 64):
            raw = b"".join(bytes(tile(bx + x, by + y)) + b"\x64" for y in range(64) for x in range(64))
            raw = zlib.compress(raw)
            out += struct.pack("<HHBH", bx, by, z, len(raw)) + raw
    return out + struct.pack("<HHBH", 65535, 65535, 255, 0)


class Minimaps(unittest.TestCase):
    @staticmethod
    def cave(x, y):
        return (1, 121) if (x // 9 + y // 7) % 3 else (5, 86)

    def test_reads_the_land_only(self):
        kinds, m = L.Kinds(lambda i: FACTS.get(i, {})), L.new_model()
        raw = minimap(self.cave)
        got = L.learn_map(m, raw, kinds, set())
        self.assertGreater(got["caverna"], 0)
        self.assertEqual(set(got), {"caverna"})
        self.assertEqual(m["decor"], {})
        self.assertEqual(L.problems(L.prune(m)), [])
        w = L.read_minimap(raw)[(8, 0, 0)]
        self.assertEqual((w.cell[0], w.cell[9]), (L.ROCK, L.NATURE))

    def test_unseen_and_walls(self):
        w = L.read_minimap(minimap(lambda x, y: (0, 24) if y else (5, 186), 64))[(8, 0, 0)]
        self.assertEqual((w.seen, w.cell[0]), (48, L.WALL))

    def test_a_broken_file_is_refused(self):
        raw = minimap(self.cave, 64)
        for bad in (raw[:12], b"OTMM", raw[:19] + b"\0" * 40, minimap(self.cave, 64, version=2)):
            if bad is raw[:12]:
                continue
            with self.assertRaises(ValueError):
                L.read_minimap(bad)

    def test_the_same_place_in_two_files(self):
        a = bytes(L.read_minimap(minimap(self.cave))[(8, 1, 1)].cell)
        b = bytearray(a)
        b[100:160] = bytes([L.LIQUID]) * 60
        other = bytes(L.read_minimap(minimap(lambda x, y: self.cave(y + 5, x * 2)))[(8, 1, 1)].cell)
        self.assertTrue(L.twins(a, bytes(b)))
        self.assertFalse(L.twins(a, other))


if __name__ == "__main__":
    unittest.main()
