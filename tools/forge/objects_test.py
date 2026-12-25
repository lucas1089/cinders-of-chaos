#!/usr/bin/env python3
"""python3 -I tools/forge/objects_test.py : the pair object assembler of the Forge (O1075) on a small copy of the repository: a PNG as an
item, an approved sprite as an outfit on its standing point, what stops an object, ids, edit, remove, undo, a new lot after a published
pair, and the build of a pair. Needs numpy and Pillow."""
from __future__ import annotations

import base64
import io
import json
import shutil
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from pathlib import Path

import numpy as np
from PIL import Image

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
TOOLS = REPO_DIR / "client" / "tools" / "sprites"
sys.path[:0] = [str(FORGE_DIR), str(TOOLS)]

import check_pair_test as cpt  # noqa: E402
from core.atelier_store import AtelierStore  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.objects_store import ObjectsStore  # noqa: E402
from core.sprites import SpriteProvider  # noqa: E402

EMPTY = '{"lots": [{"pair": 123, "first_item": 110, "first_outfit": 5, "first_effect": 20000, "first_missile": 900, "objects": []}]}'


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
        for name in ("server/data/spells/spell_fx_elements.csv", "server/data/lib/chaos_wide_missiles.lua", "client/tools/sprites/art_import/hd_fx_map.csv", "client/tools/gen_effect_sounds.py",
                     "client/overlay/modules/game_chaossound/effectsounds.lua"):
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_DIR / name, repo / name)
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
        self.assertEqual((view["problems"], view["next"]), ([], {"pair": 123, "item": 111, "outfit": 5, "effect": 20000, "missile": 900}))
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
                            (None, {"kind": "ground"}, "velocidade"), (None, {"kind": "stack"}, "peso"), (None, {"cat": "x"}, "um item, uma roupa"), (None, {"frames": None}, "quadros")):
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

    @staticmethod
    def arrow(n: int = 2) -> np.ndarray:
        """n frames of 32 x 16 px: an arrow that points east, its tip at x 27"""
        a = np.zeros((16, 32 * n, 4), np.uint8)
        for k in range(n):
            a[7:9, 32 * k + 4:32 * k + 28] = [120, 70, 40 + k, 255]
            a[6:10, 32 * k + 24:32 * k + 27] = [200, 90, 30, 255]
        return a

    def fx(self, a: np.ndarray, **kw: object) -> dict:
        f = dict(key="ember_bolt", name="ember bolt", name_pt="dardo de brasa", cat="missile", layout="one", facing="e", fw=32, fh=16, ms=[80], element="fire", point="middle")
        f["from"] = "desenhado por nós"
        f.update(kw)
        return {"fields": f, "png": png(a), "ours": True}

    def test_one_drawing_flies_in_eight_directions(self) -> None:
        from core import fx_sheet as X
        got = self.store.check(self.fx(self.arrow()))
        o = got["object"]
        self.assertEqual(got["problems"], [])
        self.assertEqual((o["cat"], o["w"], o["h"], o["dx"], o["dy"], o["frames"], got["size"]), ("missile", 1, 1, 0, 0, [2], [192, 96]))
        by = X.split("missile", o, np.asarray(Image.open(io.BytesIO(base64.b64decode(got["sheet"].split(",")[1])))), [], self.store.fo.DIRS9)
        self.assertEqual(sorted(by), sorted(X.ORDER))
        for d, (ex, ey) in {"n": (0, -1), "e": (1, 0), "s": (0, 1), "w": (-1, 0), "ne": (1, -1), "se": (1, 1), "sw": (-1, 1), "nw": (-1, -1)}.items():
            ys, xs = np.nonzero((by[d][0][..., 0] == 200))
            x, y = xs.mean() + 0.5 - 16, ys.mean() + 0.5 - 16
            self.assertGreater((x * ex + y * ey) / np.hypot(ex, ey), 7, f"the head leads towards {d}")
            self.assertLess(abs(x * ey - y * ex) / np.hypot(ex, ey), 1.5, f"straight towards {d}")
            self.assertLessEqual({tuple(q) for q in by[d][0][by[d][0][..., 3] > 0]}, {(120, 70, 40, 255), (200, 90, 30, 255)}, "no new colour")
            self.assertAlmostEqual(int((by[d][0][..., 3] > 0).sum()), 54, delta=9)
        self.assertEqual(self.store.save(self.fx(self.arrow()))["id"], 900)
        self.assertIn("[900] = 4,", (self.store.repo / self.store.fo.FX_WIDE).read_text())

    def test_an_effect_on_its_centre(self) -> None:
        a = np.zeros((48, 144, 4), np.uint8)
        for k in range(3):
            a[24 - 8 * k - 4:24 + 8 * k + 4, 48 * k + 24 - 8 * k - 4:48 * k + 24 + 8 * k + 4] = [220, 90, 20, 255]
        before = {p: (self.store.repo / p).read_bytes() for p in self.store._files()}
        spec = self.fx(a, key="ember_ring", name="ember ring", cat="effect", fw=48, fh=48, headings=1)
        got = self.store.check(spec)
        o = got["object"]
        self.assertEqual((got["problems"], o["w"], o["h"], o["dx"], o["dy"], o["headings"]), ([], 3, 3, 1, 1, 1))
        self.assertTrue(any("0 px na horizontal e 0 px" in n for n in got["notes"]), got["notes"])
        res = self.store.save(spec)
        self.assertEqual(res["id"], 20000)
        self.assertIn("20000,fo_ember_ring,fire", (self.store.repo / self.store.fo.FX_TAGS).read_text())
        self.assertIn("20000", (self.store.repo / "client/overlay/modules/game_chaossound/effectsounds.lua").read_text())
        self.assertEqual(self.store.overview()["problems"], [])
        self.assertEqual(self.store.check({**self.fx(a, **{**o, "layout": "ready"}), "png": base64.b64encode(self.store.picture("ember_ring")).decode()})["object"], {k: v for k, v in o.items() if k != "sha256"}, "opened again it is the same")
        wave = self.store.save(self.fx(self.arrow(), key="ember_wave", name="ember wave", cat="effect", headings=4))
        self.assertEqual((wave["id"], self.store.overview()["next"]["effect"]), (20001, 20005))
        with self.assertRaisesRegex(ValueError, "mudou depois"):
            self.store.restore(res["undo_entry"])  # the wave came after it
        self.store.restore(wave["undo_entry"])
        self.store.restore(res["undo_entry"])
        self.assertEqual({p: (self.store.repo / p).read_bytes() for p in self.store._files()}, before, "undo puts every file back")
        for kw, word in ((dict(fw=50), "não divide"), (dict(anchor=[60, 1]), "centro"), (dict(layout="x"), "arrumada"), (dict(headings=3), "direções"), (dict(facing="x", headings=4), "aponta"), (dict(first=9), "quadros")):
            with self.assertRaisesRegex(ValueError, word):
                self.store.check(self.fx(a, **{**dict(cat="effect", fw=48, fh=48, headings=1), **kw}))
        self.assertTrue(any("elemento" in b for b in self.store.check(self.fx(a, cat="effect", fw=48, fh=48, headings=1, element="x"))["problems"]))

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
        self.store._put_state(full)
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

    # ---------------------------------------------------------------- the workshop (O1116)
    def atelier(self) -> AtelierStore:
        """the workshop over the test pair: item 100 is a solid 1 x 1 floor (server 4100)"""
        self.assertTrue(self.store.sprites._ensure_loaded())
        solid = np.full((32, 32, 4), 255, np.uint8)
        solid[..., :3] = np.random.default_rng(7).integers(60, 110, (32, 32, 3))
        self.store.sprites._spr = SimpleNamespace(sprite=lambda _n: solid.copy())
        ed = SimpleNamespace(lib={}, cat={"grounds": {"moor": {"items": [[4100, 3]], "z": 700, "borders": []}}, "borders": {}})
        ed.library = lambda: json.loads(json.dumps(ed.lib))
        ed.set_library = lambda v: setattr(ed, "lib", json.loads(json.dumps(v)))
        ed.catalog = lambda: {**ed.cat, "library": ed.library()}
        ed.facts = SimpleNamespace(client={4100: 100, 4101: 101}, load=lambda: None, get=lambda _sid: {"n": "moor floor"})
        return AtelierStore(self.store, ed)

    def test_a_ground_recoloured_with_its_edges(self) -> None:
        at = self.atelier()
        np.testing.assert_array_equal(at.draw({"item": 100})[0][..., 3], 255)
        got = at.open(4100)
        self.assertEqual((got["cid"], got["family"]["name"], got["family"]["items"], got["family"]["edge"]), (100, "moor", [[100, 3]], []))
        cold = {"item": 100, "colour": {"tint": "3060c0", "much": 100}}
        paint = [[4, 5, 3, "ff0000"], [6, 0, 2, ""]]
        edge = [{**cold, "edge": {"piece": s, "seed": 3}} for s in at.rec.PIECES]
        res = at.save({"fields": {"name": "Cold Moor", "name_pt": "Charco Frio"}, "family": {"items": [[{**cold, "paint": paint}, 3]], "edge": edge, "z": 701}})
        self.assertEqual((res["brush"], res["ids"]), ("charco frio", list(range(110, 123))))
        self.assertEqual([p.name for p in self.store.root.glob("*.png")], [], "no picture of the pair in the repository")
        self.assertEqual(self.store.overview()["problems"], [])
        lib = at.editor.lib
        self.assertEqual((lib["grounds"]["charco frio"]["items"], lib["borders"]["charco frio"]), ([[4110, 3]], list(range(4111, 4123))))
        o = self.store.overview()["lots"][0]["objects"][0]
        self.assertEqual((o["key"], o["kind"], o["recipe"]["paint"]), ("cold_moor_g1", "ground", paint))
        a = np.asarray(Image.open(io.BytesIO(self.store.picture("cold_moor_g1"))))
        self.assertEqual((a[4, 6].tolist(), a[6, 0, 3]), ([255, 0, 0, 255], 0))
        # the map editor draws them before the pair is built
        thing, row = self.store.pending()[4111]
        self.assertEqual((row["key"], thing.flags["clip"], len(thing.sprites)), ("cold_moor_n", True, 1))
        self.assertTrue(thing.sprites[0][0, :, 3].all() and not thing.sprites[0][20:, :, 3].any())
        # an object taken out: the brush follows the ids that moved
        gone = at.remove("cold_moor_g1")
        self.assertNotIn("charco frio", at.editor.lib["grounds"])
        self.assertEqual(at.editor.lib["borders"]["charco frio"], list(range(4110, 4122)))
        moved = at.editor.library()
        at.editor.lib["borders"]["charco frio"][0] = 4100
        with self.assertRaisesRegex(ValueError, "charco frio mudou depois"):
            at.restore(gone["undo_entry"])  # the owner worked on the brush since
        at.editor.lib = moved
        at.restore(gone["undo_entry"])
        self.assertEqual(at.editor.lib, lib)
        at.restore(res["undo_entry"])
        self.assertEqual((self.store.overview()["lots"][0]["objects"], at.editor.lib), ([], {"grounds": {}, "borders": {}}))

    def test_one_item_and_a_texture_of_ours(self) -> None:
        at = self.atelier()
        body = {"fields": {"name": "red moor", "name_pt": "charco rubro", "kind": "ground", "speed": 120, "offset": [0, 0]}, "recipes": [{"item": 100, "colour": {"hue": 90}}]}
        self.assertEqual({k: v for k, v in at.save(body).items() if k in ("key", "id")}, {"key": "red_moor", "id": 110})
        body["recipes"][0]["colour"] = {"light": -40}
        body["fields"]["key"] = "red_moor"
        self.assertEqual(at.save({**body, "replace": "red_moor"})["id"], 110)
        self.assertEqual(len(self.store.overview()["lots"][0]["objects"]), 1)
        tex = np.full((32, 64, 4), 255, np.uint8)
        tex[..., :3] = np.random.default_rng(1).integers(40, 90, (32, 64, 3))
        family = {"items": [[{"item": 0}, 5], [{"item": 1}, 1]], "edge": [{"item": 0, "edge": {"piece": s}} for s in at.rec.PIECES]}
        own = {"fields": {"name": "ash bed", "name_pt": "leito de cinza"}, "family": family, "texture": png(tex), "from": "desenhada por nós", "ours": False}
        with self.assertRaisesRegex(ValueError, "nossa"):
            at.save(own)
        self.assertEqual(at.save({**own, "ours": True})["ids"], list(range(111, 125)))
        self.assertEqual(len(list(self.store.root.glob("*.png"))), 14)
        self.assertEqual(self.store.overview()["problems"], [])
        for bad, word in (({"recipes": [{"item": 100, "colour": {"hue": 999}}]}, "faixa"), ({"recipes": [{"item": 60000}]}, "não tem"), ({"recipes": [{"item": 5}], "texture": png(tex)}, "ladrilho"),
                          ({"recipes": [{"item": 0}], "texture": png(tex[:16])}, "32 px"), ({"recipes": [{"item": 100, "paint": [[40, 0, 1, "ffffff"]]}]}, "fora da folha")):
            with self.assertRaisesRegex(ValueError, word):
                at.render(bad)


if __name__ == "__main__":
    unittest.main()
