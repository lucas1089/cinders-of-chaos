#!/usr/bin/env python3
"""python3 -I tools/forge/spritemaker_test.py : the sprite and tile maker (O1144, core/maker_store.py, core/maker_art.py) with a stand-in for the image
model and four answers of the real one kept in art_import/nb3_tests. Needs numpy and Pillow (CI uses the fx venv)."""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import time
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))

import page_run  # noqa: E402
import objects_test as OT  # noqa: E402
from core import maker_art as A  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.maker_store import KINDS, OURS, MakerStore  # noqa: E402
from core.refine_store import RefineError, RefineStore  # noqa: E402

import numpy as np  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402

ANSWERS = REPO_DIR / "client/tools/sprites/art_import/nb3_tests"


def bricks(side: int, seed: int, tone: tuple) -> np.ndarray:
    """a brick picture that does not close on itself"""
    r, (y, x) = np.random.default_rng(seed), np.mgrid[0:side, 0:side]
    row, off = y // 8, (y // 8 % 2) * 6
    a = np.array(tone)[None, None] * r.uniform(0.75, 1.25, (side // 8 + 1, side // 12 + 2))[row, (x + off) // 12][..., None]
    a[((x + off) % 12 < 1) | (y % 8 < 1)] = np.array(tone) * 0.3
    return a.clip(0, 255).astype(np.uint8)


def texture_answer() -> bytes:
    """four textures of 80 px drawn at 11 px a pixel on magenta, a little blurred and noisy, as the model answers"""
    im = Image.new("RGB", (2048, 2048), (255, 0, 255))
    for i, tone in enumerate(((120, 70, 60), (70, 90, 120), (90, 110, 60), (130, 120, 100))):
        im.paste(Image.fromarray(bricks(80, i, tone)).resize((880, 880), Image.NEAREST), (70 + 1010 * (i % 2), 75 + 1000 * (i // 2)))
    a = np.array(im.filter(ImageFilter.GaussianBlur(1.2))).astype(int) + np.random.default_rng(3).integers(-6, 7, (2048, 2048, 3))
    buf = io.BytesIO()
    Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(buf, "PNG")
    return buf.getvalue()


class Model:
    def __init__(self) -> None:
        self.asked, self.answer, self.fail = [], b"", False

    def __call__(self, req, timeout=0):
        if self.fail:
            raise OSError("down")
        self.asked.append(json.loads(req.data)["contents"][0]["parts"])
        return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(self.answer).decode()}}]}}]}).encode())


class ArtTest(unittest.TestCase):
    def test_a_texture_closes_on_itself(self) -> None:
        for seed in range(4):
            raw = bricks(91, seed, (120, 80, 60))
            a = A.seamless(raw)
            self.assertEqual(a.shape, (64, 64, 3))
            self.assertLessEqual(A.seam(a), max(1.3, A.seam(raw[:64, :64])))
            self.assertTrue({tuple(c) for c in a.reshape(-1, 3)} <= {tuple(c) for c in raw.reshape(-1, 3)}, "no colour of its own")
        with self.assertRaises(ValueError):
            A.seamless(raw[:70, :70])

    def test_wall_pieces_join(self) -> None:
        # a run along x shows the same as one long wall: what a piece shows at its west end is what the one before shows at its east end
        flat = np.full((64, 64, 3), 120, np.uint8)
        h = A.wall(flat, "h")
        top, face = h[:32, :32], h[40, 20:40]
        self.assertTrue((top[:31] == top[:31, :1]).all() and (top[..., 3] == 255).all(), "the top of a run has no line from piece to piece")
        self.assertTrue((h[63, 32:, 3] == 255).all() and not h[63, :31, 3].any(), "it stands on its own tile")
        self.assertGreater(int(face[..., 3].sum()), 0)
        for k, (px, py) in A.SHAPES.items():
            self.assertEqual(A.wall_sheet(flat, k).shape, (64 * px * py, 64, 4))
        self.assertLess(A.luma(h[40:60, 50:62, :3][h[40:60, 50:62, 3] > 0]).mean(), 130)
        room = A.room({k: A.wall_sheet(flat, k) for k in A.SHAPES}, flat)
        self.assertEqual(room.shape, (224, 256, 3))

    def test_light(self) -> None:
        a = np.dstack([bricks(32, 1, (60, 40, 40)), np.full((32, 32), 255, np.uint8)])
        want = {"dark": 20.0, "mid": 60.0, "bright": 150.0}
        got, had = A.numbers(A.relight(a, want)), A.numbers(a)
        self.assertLess(abs(got["bright"] - 150), abs(had["bright"] - 150))
        self.assertLessEqual(got["bright"], had["bright"] * 1.34 + 5)
        self.assertTrue(np.array_equal(A.relight(a, {}), a))


class MakerTest(OT.Assembler):
    def setUp(self) -> None:
        super().setUp()
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        cfg.out_dir = lambda: self.dir / "out"  # type: ignore[method-assign]
        refine = RefineStore(cfg, None, self.jobs)
        self.model = Model()
        refine.opener, refine.log = self.model, str(self.dir / "log.csv")
        self.shop = self.atelier()
        self.shop.editor.cat["pieces"] = {"door_h": [1], "door_v": [2]}
        self.maker = MakerStore(cfg, refine, self.shop, self.jobs)
        old = os.environ.get("GEMINI_API_KEY")
        os.environ["GEMINI_API_KEY"] = "test"
        self.addCleanup(lambda: os.environ.pop("GEMINI_API_KEY") if old is None else os.environ.update(GEMINI_API_KEY=old))

    def wait(self, job: dict) -> dict:
        for _ in range(600):
            got = self.jobs.get(job["id"])
            if got["status"] not in ("running", "pending"):
                return got
            time.sleep(0.1)
        self.fail("the job did not end")

    def give(self, run: dict, raw: bytes) -> dict:
        return self.maker.take({"id": run["id"], "png": "data:image/png;base64," + base64.b64encode(raw).decode()})

    def test_only_own_pieces_teach(self) -> None:
        reviewed = {"gear_sets", "crypt_kit", "nb3_tests", "chest_looks"}  # ours: the owner's sets, PixelLab and Gemini art from our words
        self.assertTrue({p.split("/")[0] for v in OURS.values() for p in v} <= reviewed)
        self.assertGreater(self.maker.learned("item")["pieces"], 300)
        self.assertGreater(self.maker.learned("decor")["pieces"], 20)

    def test_draft_sends_nothing(self) -> None:
        run = self.maker.draft({"kind": "item", "words": " uma  adaga de osso. ", "palette": "rimewraith", "ref": True})
        self.assertEqual((self.model.asked, run["words"], run["sent"], run["options"]), ([], "uma adaga de osso", 0, []))
        self.assertIn("uma adaga de osso", run["prompt"])
        self.assertIn("#" + run["colours"][0], run["prompt"])
        lay = json.loads((self.maker._dir(run["id"]) / "ref.json").read_text())
        self.assertEqual({s["path"] for s in lay["sources"]}, {"client/tools/sprites/art_import/gear_sets/rimewraith.png"})
        self.assertFalse(self.maker.draft({"kind": "ground", "words": "musgo", "ref": True})["ref"], "a floor sends words alone")
        for bad in ({"kind": "boat", "words": "abc"}, {"kind": "item", "words": " "}):
            with self.assertRaises(RefineError):
                self.maker.draft(bad)
        for rid in ("../x", "", "zz"):
            with self.assertRaises(KeyError):
                self.maker._dir(rid)

    def test_a_sent_floor_becomes_a_brush_and_can_be_undone(self) -> None:
        run = self.maker.draft({"kind": "ground", "words": "tijolo velho"})
        with self.assertRaises(RefineError):
            self.maker.send({"id": run["id"]})  # nobody agreed to pay
        self.model.answer = texture_answer()
        job = self.wait(self.maker.send({"id": run["id"], "pay": 1}))
        self.assertEqual(job["status"], "passed", job["output"])
        self.assertEqual([len(p) for p in self.model.asked], [1], "words alone, one request")
        self.assertIn("words only", (self.dir / "log.csv").read_text())
        run = self.maker.view()["runs"][0]
        self.assertEqual((run["sent"], [o["n"] for o in run["options"]]), (1, [0, 1, 2, 3]))
        self.assertTrue(all(o["seam"] <= 1.5 for o in run["options"]), run["options"])
        self.assertTrue(self.maker.scene(run["id"], 2).startswith(b"\x89PNG"))
        got = self.maker.keep({"id": run["id"], "n": 2, "name": "Old brick", "name_pt": "Tijolo velho"})
        lib = self.shop.editor.library()
        self.assertEqual(len(got["ids"]), 13)
        self.assertEqual(lib["grounds"]["tijolo velho"]["items"], [[got["ids"][0] + 4000, 1]])
        self.assertEqual(lib["borders"]["tijolo velho"], [i + 4000 for i in got["ids"][1:]])
        floor = self.store.overview()["lots"][0]["objects"][0]
        self.assertEqual((floor["patterns"], floor["kind"]), ([2, 2], "ground"))
        self.assertEqual(self.maker.learned("ground")["kept"], 1)
        with self.assertRaises(RefineError):
            self.maker.keep({"id": run["id"], "n": 2, "name": "x", "name_pt": "x"})
        self.shop.restore(got["undo_entry"])
        self.maker.forget(got["undo_entry"])
        self.assertEqual(self.store.overview()["lots"][0]["objects"], [])
        self.assertNotIn("tijolo velho", self.shop.editor.library()["grounds"])
        self.assertEqual((self.maker.learned("ground")["kept"], self.maker.view()["runs"][0]["kept"]), (0, {}))

        # a wall from the same answer
        wall = self.give(self.maker.draft({"kind": "wall", "words": "tijolo velho"}), self.model.answer)
        got = self.maker.keep({"id": wall["id"], "n": 0, "name": "Old wall", "name_pt": "Muro velho"})
        row = self.shop.editor.library()["walls"]["muro velho"]
        self.assertEqual([row[k][0][0] - 4000 for k in ("horizontal", "vertical", "corner", "pole")], got["ids"])
        self.assertEqual([(o["w"], o["patterns"]) for o in self.store.overview()["lots"][0]["objects"]], [(2, [2, 1]), (2, [1, 2]), (2, [1, 1]), (2, [1, 1])])
        self.shop.restore(got["undo_entry"])
        self.assertNotIn("muro velho", self.shop.editor.library()["walls"])

    def test_the_real_items_answer(self) -> None:
        run = self.give(self.maker.draft({"kind": "item", "words": "conjunto do vazio", "palette": "bloodmoon"}), (ANSWERS / "tutorial_set/answer.png").read_bytes())
        self.assertEqual([(o["n"], o["side"]) for o in run["options"]], [(n, 32) for n in range(9)])
        self.assertTrue(all(o["good"] >= o["of"] - 3 for o in run["options"]), run["options"])
        plain = self.maker._option(run["id"], 4)
        self.assertEqual(set(np.unique(plain[..., 3])), {0, 255})
        snapped = self.maker.finish({"id": run["id"], "light": True, "snap": True, "palette": "bloodmoon"})
        red = self.maker._option(run["id"], 4)
        px = red[red[..., 3] > 0][:, :3].astype(int)
        self.assertTrue(snapped["snap"] and (px[:, 0] >= px[:, 2]).mean() > 0.95, "blue steel turned crimson")
        got = self.maker.keep({"id": run["id"], "n": 6, "name": "Void sword", "name_pt": "Espada do vazio", "as": "pickup"})
        o = self.store.overview()["lots"][0]["objects"][0]
        self.assertEqual((got["key"], o["kind"], o["w"], o["weight"]), ("void_sword", "pickup", 1, 100))
        self.assertEqual(self.maker.palettes()[-1]["label"], "Espada do vazio")

    def test_the_real_decoration_answer(self) -> None:
        run = self.give(self.maker.draft({"kind": "decor", "words": "cripta de brasa", "size": 2}), (ANSWERS / "tutorial_cenario/answer.png").read_bytes())
        self.assertEqual([o["side"] for o in run["options"]], [32, 32] + [64] * 7)
        small = self.maker._piece(np.array(Image.open(ANSWERS / "tutorial_cenario/answer.png").convert("RGBA"))[683:1365, 683:1365], 30)
        self.assertLessEqual(MakerStore._side(small), 30, "a tree asked for one tile is drawn smaller")
        with self.assertRaises(RefineError):
            self.maker.keep({"id": run["id"], "n": 3, "name": "a", "name_pt": "b", "as": "pickup"})

    def test_the_real_floor_and_wall_answers(self) -> None:
        """the two first paid answers of the maker (2026-12-25): four textures each, closed, with the tints of the stones kept"""
        for kind, words in (("ground", "lajes de cripta"), ("wall", "pedra negra com brasa")):
            run = self.give(self.maker.draft({"kind": kind, "words": words}), (ANSWERS / f"maker_{kind}" / "answer.png").read_bytes())
            self.assertEqual([(o["n"], o["side"]) for o in run["options"]], [(n, 64) for n in range(4)])
            self.assertTrue(all(o["seam"] <= 1.5 for o in run["options"]), run["options"])
            tones = [len(np.unique(self.maker._option(run["id"], n)[..., :3].reshape(-1, 3), axis=0)) for n in range(4)]
            self.assertTrue(all(20 <= t <= 40 for t in tones), tones)
            if kind == "ground":
                self.assertEqual([o["off"] for o in run["options"]], [[]] * 4)

    def test_refusals(self) -> None:
        run = self.maker.draft({"kind": "decor", "words": "altar"})
        with self.assertRaises(RefineError):
            self.maker.take({"id": run["id"], "png": "AAAA"})
        buf = io.BytesIO()
        Image.new("RGB", (512, 512), (255, 0, 255)).save(buf, "PNG")
        with self.assertRaises(RefineError):
            self.give(run, buf.getvalue())
        self.assertEqual(self.maker.busy, set())
        self.model.fail = True
        job = self.wait(self.maker.send({"id": run["id"], "pay": 1}))
        self.assertEqual((job["status"], self.maker._read(run["id"])["sent"]), ("failed", 0))
        self.assertIn("não respondeu", job["output"])
        os.environ.pop("GEMINI_API_KEY")
        try:
            with self.assertRaises(RefineError):
                self.maker.send({"id": run["id"], "pay": 1})
        finally:
            os.environ["GEMINI_API_KEY"] = "test"
        for name in ("../run", "run", "opt/x"):
            with self.assertRaises(KeyError):
                self.maker.picture(run["id"], name)
        self.maker.drop({"id": run["id"]})
        self.assertEqual(self.maker.view()["runs"], [])
        self.assertEqual(set(KINDS), {"item", "decor", "ground", "wall"})


# the assembler's own tests run in objects_test.py
for _name in [n for n in dir(OT.Assembler) if n.startswith("test_")]:
    setattr(MakerTest, _name, None)
del _name

class PageTest(unittest.TestCase):
    def test_corrected_words_stay(self) -> None:
        page_run.run(self, "maker_words")


if __name__ == "__main__":
    unittest.main()
