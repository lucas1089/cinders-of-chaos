#!/usr/bin/env python3
"""python3 -I tools/forge/objects_test.py : the pair object assembler of the Forge (O1075) on a small copy of the repository: a PNG as an
item, an approved sprite as an outfit on its standing point, what stops an object, ids, edit, remove, undo, a new lot after a published
pair, and the build of a pair. Needs numpy and Pillow."""
from __future__ import annotations

import base64
import io
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
TOOLS = REPO_DIR / "client" / "tools" / "sprites"
sys.path[:0] = [str(FORGE_DIR), str(TOOLS)]

import check_pair_test as cpt  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.objects_store import ObjectsStore  # noqa: E402
from core.sprites import SpriteProvider  # noqa: E402

EMPTY = '{"lots": [{"pair": 123, "first_item": 110, "first_outfit": 5, "objects": []}]}'


def art(w: int, h: int, seed: int = 0) -> np.ndarray:
    """a w x h px picture with a body that is its own in every 32 px cell"""
    r = np.random.default_rng(seed)
    a = np.zeros((h, w, 4), np.uint8)
    for y in range(0, h, 32):
        for x in range(0, w, 32):
            a[y + 6:y + 28, x + 8:x + 24] = [*r.integers(30, 200, 3), 255]
    return a


def png(a: np.ndarray, form: str = "PNG") -> str:
    buf = io.BytesIO()
    Image.fromarray(a, "RGBA").convert("RGBA" if form == "PNG" else "RGB").save(buf, form)
    return base64.b64encode(buf.getvalue()).decode()


class Studio:
    """one approved figure in a 96 px cell: 20 x 40 px, its feet at x 50, y 80"""

    def __init__(self) -> None:
        self.status = "approved"

    def detail(self, slug: str) -> dict:
        return {"status": self.status, "look_id": "", "rel_path": "art_import/x/" + slug}

    def _decode_sprite(self, _slug: str) -> dict:
        def pic(n: int) -> bytes:
            a = np.zeros((96, 96, 4), np.uint8)
            a[40:80, 40:60] = [60 + n, 50, 70, 255]
            return a.tobytes()
        return {"cell": 96, "stand": {d: pic(0) for d in "NESW"}, "idle": {d: [pic(0), pic(1)] for d in "NESW"}, "walk": {d: [pic(n) for n in range(2, 10)] for d in "NESW"}}


class Assembler(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        repo = self.dir / "repo"
        tools = repo / "client" / "tools" / "sprites"
        (tools / "art_import" / "forge_objects").mkdir(parents=True)
        for name in [p.name for p in TOOLS.glob("*.py")] + ["craft_bar.json"]:
            shutil.copyfile(TOOLS / name, tools / name)
        (tools / "art_import" / "forge_objects" / "objects.json").write_text(EMPTY)
        (repo / "server" / "data" / "items").mkdir(parents=True)
        (repo / "server" / "tools").mkdir()
        self.gates = repo / "server" / "tools" / "client_pair.py"
        self.gates.write_text("PAIR_FORGE_OBJECTS = 123\nPAIR_ASSETS = 121\n")
        self.case = cpt.Case()
        self.addCleanup(shutil.rmtree, self.case.dir, True)
        base = cpt.good_parts()
        dat, _spr = self.case.pair(base[0], [cpt.entry(bytes([17]), [cpt.group([1])])] * 2, *base[2:5])
        self.cfg = ForgeConfig(repo_dir=str(repo), pair_dir=str(Path(dat).parent))
        self.cfg.out_dir = lambda: self.dir / "out"  # type: ignore[method-assign]
        self.studio, self.jobs = Studio(), JobManager()
        self.store = ObjectsStore(self.cfg, SpriteProvider(repo, Path(dat).parent, None), self.studio, self.jobs)
        self.store._write(self.store._read(), {})

    def spec(self, a: np.ndarray | None = None, **kw: object) -> dict:
        f = dict(key="ember_idol", name="ember idol", name_pt="ídolo de brasa", cat="item", kind="solid", w=1, h=1, frames=[2], ms=[120], patterns=[1, 1], offset=[0, 0], light=[4, 206])
        f["from"] = "desenhado por nós"
        f.update(kw)
        return {"fields": f, "png": png(art(64, 32) if a is None else a), "ours": True}

    def test_a_png_becomes_an_item(self) -> None:
        got = self.store.check(self.spec())
        self.assertEqual(got["problems"], [])
        self.assertEqual(self.store.overview()["lots"][0]["objects"], [], "a check writes nothing")
        self.assertEqual({k: v for k, v in self.store.save(self.spec()).items() if k in ("key", "id", "pair")}, {"key": "ember_idol", "id": 110, "pair": 123})
        view = self.store.overview()
        self.assertEqual((view["problems"], view["next"]), ([], {"pair": 123, "item": 111, "outfit": 5}))
        self.assertEqual(view["lots"][0]["objects"][0]["server_id"], 4110)
        self.assertIn("4110,110,123,ember_idol", self.store.table.read_text())
        self.assertTrue(self.store.picture("ember_idol").startswith(b"\x89PNG"))
        with self.assertRaises(KeyError):
            self.store.picture("../objects")
        with self.assertRaisesRegex(ValueError, "Já existe"):
            self.store.save(self.spec(key="other"))

    def test_what_stops_an_object(self) -> None:
        soft, pink, still, hole = art(64, 32), art(64, 32), art(64, 32), art(64, 32)
        soft[10, 10, 3] = 90
        pink[10, 10] = [255, 0, 255, 255]
        still[:, 32:] = still[:, :32]
        hole[:, 32:] = 0
        for a, kw, word in ((soft, {}, "Endurecer"), (pink, {}, "rosa"), (still, {}, "não se move"), (hole, {}, "vazio"), (None, {"frames": [3]}, "96 x 32"), (None, {"key": "A b"}, "chave"),
                            (None, {"name_pt": ""}, "português"), (None, {"name": 'a "b"'}, "sinal"), (None, {"from": " "}, "de onde veio"), (None, {"w": 0}, "tamanho"), (None, {"kind": "x"}, "tipo"),
                            (None, {"kind": "ground"}, "velocidade"), (None, {"kind": "stack"}, "peso"), (None, {"cat": "x"}, "item ou uma roupa"), (None, {"frames": None}, "quadros")):
            bad = self.store.check(self.spec(a, **kw))["problems"]
            self.assertTrue(any(word in b for b in bad), (kw, word, bad))
        self.assertEqual(self.store.check({**self.spec(soft), "harden": True})["problems"], [])
        self.assertTrue(any("nossa" in b for b in self.store.check({**self.spec(), "ours": "yes"})["problems"]))
        with self.assertRaises(ValueError):
            self.store.save(self.spec(still))
        for raw in ("", "x!", base64.b64encode(b"GIF89a").decode(), png(art(32, 32), "BMP")):
            with self.assertRaisesRegex(ValueError, "PNG"):
                self.store.check({**self.spec(), "png": raw})

    def test_an_approved_sprite_becomes_an_outfit(self) -> None:
        spec = {"slug": "ash", "fields": dict(key="ash_guard", name="ash guard", name_pt="guarda de cinza", ms=[250, 90])}
        got = self.store.check(spec)
        o = got["object"]
        self.assertEqual(got["problems"], [])
        self.assertEqual((o["cat"], o["w"], o["h"], o["frames"], o["ms"], got["size"]), ("outfit", 2, 2, [2, 8], [250, 90], [256, 640]))
        sheet = np.asarray(Image.open(io.BytesIO(base64.b64decode(got["sheet"].split(",")[1]))))
        ys, xs = np.nonzero(sheet[:64, :64, 3])
        self.assertEqual((ys.max() - ys.min(), xs.max() - xs.min()), (39, 19), "nothing cut")
        from oblique_lean import feet_point
        x, y = feet_point(sheet[:64, :64])
        self.assertLessEqual(max(abs(x - 32 - o["offset"][0] - 16.5), abs(y - 32 - o["offset"][1] - 24)), 1, "the feet are on the standing point")
        self.assertEqual(self.store.check({"slug": "ash", "fields": dict(key="ash_guard", name="a", name_pt="b", ms=[120])})["object"]["ms"], [300, 100])
        self.assertEqual(self.store.save(spec)["id"], 5)
        self.studio.status = "pending"
        with self.assertRaisesRegex(ValueError, "aprovada"):
            self.store.check(spec)

    def test_edit_remove_and_undo(self) -> None:
        self.store.save(self.spec())
        self.store.save(self.spec(key="ash_urn", name="ash urn"))
        full = self.store._state()
        self.assertEqual(self.store.save({**self.spec(key="ember_totem", name="ember totem"), "replace": "ember_idol"})["id"], 110)
        self.assertFalse((self.store.root / "ember_idol.png").exists())
        with self.assertRaisesRegex(ValueError, "não vira roupa"):
            self.store.save({**self.spec(art(128, 32), key="ember_totem", cat="outfit", layers=1, frames=[1], ms=[100]), "replace": "ember_totem"})
        gone = self.store.remove("ember_totem")
        self.assertEqual(gone["moved"], ["ash_urn"])
        self.store.restore(gone["undo_entry"])
        self.assertEqual([o["key"] for o in self.store.overview()["lots"][0]["objects"]], ["ember_totem", "ash_urn"])
        self.store.restore(full)
        self.assertEqual(self.store._state(), full)
        self.assertEqual(self.store.overview()["problems"], [])

    def test_a_published_lot_never_changes(self) -> None:
        self.store.save(self.spec())
        self.gates.write_text("PAIR_OTHER = 124\nPAIR_ASSETS = 123\n")
        with self.assertRaisesRegex(ValueError, "publicado"):
            self.store.remove("ember_idol")
        got = self.store.save(self.spec(key="ash_urn", name="ash urn"))
        self.assertEqual((got["id"], got["pair"]), (111, 125))
        self.assertEqual([q["live"] for q in self.store.overview()["lots"]], [True, False])

    def test_the_build(self) -> None:
        with self.assertRaisesRegex(ValueError, "vazio"):
            self.store.build()
        self.store.save(self.spec())
        self.assertFalse(self.store.overview()["pair"]["fits"])
        job = self.store.build()
        for _ in range(300):
            if self.jobs.get(job["id"])["status"] != "running":
                break
            time.sleep(0.1)
        got = self.jobs.get(job["id"])
        self.assertEqual(got["status"], "passed", got["output"])
        self.assertEqual(sorted(p.name for p in (self.dir / "out").iterdir()), ["pair_objects"], "no work folder left")
        self.assertEqual(sorted(p.name for p in (self.dir / "out" / "pair_objects").iterdir()), ["Tibia.dat", "Tibia.spr"])
        self.store.drop_trial()
        self.assertIsNone(self.store.trial())
        self.assertFalse((self.dir / "out" / "pair_objects").exists())


if __name__ == "__main__":
    unittest.main()
