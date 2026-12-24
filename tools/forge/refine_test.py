#!/usr/bin/env python3
"""python3 -I tools/forge/refine_test.py : the refinement of a sprite (O1088, core/refine_store.py) with a stand-in for the image model: what may
leave the computer, what the request costs, the cut back to our frames, one palette, before and after, the catalog. Needs numpy and Pillow."""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))

from core.config import ForgeConfig  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.refine_store import ASKS, CODE_IDS, RefineError, RefineStore  # noqa: E402
from core.sprite_studio_store import DIRS, SpriteStudioStore  # noqa: E402

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402


class Model:
    """answers with the sheet it was sent, reds turned to greens: a redraw of another colour in the same place"""

    def __init__(self) -> None:
        self.asked, self.fail, self.blank, self.same = [], False, False, False

    def __call__(self, req, timeout=0):
        if self.fail:
            raise OSError("down")
        parts = json.loads(req.data)["contents"][0]["parts"]
        self.asked.append(parts[0]["text"])
        a = np.array(Image.open(io.BytesIO(base64.b64decode(parts[1]["inline_data"]["data"]))).convert("RGB"))
        key = (a == (255, 0, 255)).all(-1)
        b = np.clip(a.astype(int) + 3, 0, 255).astype(np.uint8) if self.same else a[..., [1, 0, 2]].copy()
        b[key] = (255, 0, 255)
        if self.blank:
            b[:] = (255, 0, 255)
        out = io.BytesIO()
        Image.fromarray(b).resize((2048, 2048), Image.NEAREST).save(out, "PNG")
        return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(out.getvalue()).decode()}}]}}]}).encode())


class RefineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tp = Path(self.tmp.name)
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        cfg.data_dir, cfg.backups_dir, cfg.out_dir = (lambda: tp / "data"), (lambda: tp / "bak"), (lambda: tp / "out")  # type: ignore[method-assign]
        self.studio, self.jobs, self.model = SpriteStudioStore(cfg), JobManager(), Model()
        self.store = RefineStore(cfg, self.studio, self.jobs)
        self.store.opener, self.store.log = self.model, str(tp / "log.csv")
        old = os.environ.get("GEMINI_API_KEY")
        self.addCleanup(lambda: os.environ.__setitem__("GEMINI_API_KEY", old) if old is not None else os.environ.pop("GEMINI_API_KEY", None))
        os.environ["GEMINI_API_KEY"] = "test"
        self.log = tp / "log.csv"

    def run_job(self, body):
        job = self.store.send(body)
        for _ in range(1200):
            got = self.jobs.get(job["id"])
            if got["status"] not in ("running", "pending"):
                return got
            time.sleep(0.05)
        self.fail("the job never ended")

    def test_the_sheets_of_the_classes_are_read_right(self) -> None:
        for slug, cell, idle in (("templar_f", 64, 4), ("monk_f", 64, 1), ("archmage", 64, 1), ("eye_demon", 128, 1)):
            got = self.studio._decode_sprite(slug)
            self.assertEqual((got["cell"], len(got["walk"]["S"]), len(got["idle"]["S"])), (cell, 8, idle), slug)
        for slug in self.studio.known_sprites:  # the frames as pictures are the frames as crops of the files
            if self.studio.known_sprites[slug]["format"] == "struct_ref":
                continue
            old = self.store.frames(slug)["W"]
            specs, where = self.store.specs(slug, "W")
            for spec, (part, i) in list(zip(specs, where))[::5]:
                self.assertTrue(np.array_equal(self.store.gr.load_frame(spec), old[part][i]), f"{slug} {part} {i}")

    def test_only_our_listed_art_may_go(self) -> None:
        may = {s for s in self.studio.known_sprites if not self.store.why_not(s)}
        self.assertTrue({"crimsonlich", "archmage", "caelith", "struct_human_base"} <= may)
        self.assertFalse(may & {"plaguemedic", "eye_demon"}, "their folders are not in OWN_ART")
        with self.assertRaisesRegex(RefineError, "lista de arte nossa"):
            self.store.draft({"slug": "plaguemedic", "note": "x"})

    def test_a_request_says_what_it_costs_and_waits(self) -> None:
        with self.assertRaisesRegex(RefineError, "Diga o que mudar"):
            self.store.draft({"slug": "crimsonlich"})
        with self.assertRaisesRegex(RefineError, "Descreva a variação"):
            self.store.draft({"slug": "crimsonlich", "mode": "variation"})
        run = self.store.draft({"slug": "crimsonlich", "note": "capuz mais escuro.", "shortcuts": ["cinders_weapon_lock", "nope"], "dirs": ["S", "W"], "mark": ["S", 0.4, 0.1, 0.5, 0.2]})
        self.assertEqual((run["dirs"], run["left"], run["sent"], self.model.asked), (["S", "W"], ["S", "W"], 0, []), "nothing is sent by a draft")
        self.assertIn("capuz mais escuro.", run["prompts"]["S"])
        self.assertIn(ASKS["cinders_weapon_lock"], run["prompts"]["W"])
        self.assertIn("facing south", run["prompts"]["S"])
        self.assertIn("no eyes and no face", self.store.prompt("crimsonlich", "N", "improve", [], "x"))
        for bad, words in (({}, "Escolha a direção"), ({"dirs": ["S"]}, "Confirme"), ({"dirs": ["S"], "pay": 2}, "Confirme"), ({"dirs": ["N"], "pay": 1}, "Escolha a direção"), ({"dirs": ["S"], "pay": 1, "prompts": {"S": " "}}, "vazio")):
            with self.assertRaisesRegex(RefineError, words):
                self.store.send({"id": run["id"], **bad})
        os.environ.pop("GEMINI_API_KEY")
        with self.assertRaisesRegex(RefineError, "Falta a chave"):
            self.store.send({"id": run["id"], "dirs": ["S"], "pay": 1})
        self.assertFalse(self.store.view("crimsonlich")["key_ready"])
        self.assertEqual(self.model.asked, [])
        for rid in ("../../x", "0" * 10, ""):
            with self.assertRaises(KeyError):
                self.store.send({"id": rid, "dirs": ["S"], "pay": 1})

    def test_a_direction_redrawn_joins_the_other_three(self) -> None:
        run = self.store.draft({"slug": "crimsonlich", "note": "verde", "dirs": ["S"]})
        job = self.run_job({"id": run["id"], "dirs": ["S"], "pay": 1, "prompts": {"S": "my own words"}})
        self.assertEqual(job["status"], "passed", job["output"])
        self.assertEqual(self.model.asked, ["my own words"])
        got = self.store.view("crimsonlich")["runs"][0]
        self.assertEqual((got["done"], got["left"], got["sent"], got["ready"], got["busy"]), (["S"], [], 1, True, False))
        self.assertRegex(" | ".join(r["text"] for r in got["report"]), r"Acabamento, norte: .*Inclinação em px: norte .*cores, altura")
        self.assertEqual(len(self.log.read_text().splitlines()), 2, "the request is logged")
        cell, old = 160, self.store.frames("crimsonlich")
        for part, n in (("walk", 8), ("idle", 4)):
            a, b = (np.array(Image.open(io.BytesIO(self.store.strip(run["id"], side, part)))) for side in ("before", "after"))
            self.assertEqual((a.shape, b.shape), ((4 * cell, n * cell, 4),) * 2)
            for d, same in ((0, True), (1, True), (2, False), (3, True)):
                self.assertEqual(np.array_equal(a[d * cell:(d + 1) * cell], b[d * cell:(d + 1) * cell]), same)
            on, new = a[2 * cell:3 * cell, ..., 3] > 0, b[2 * cell:3 * cell, ..., 3] > 0
            self.assertGreater((on & new).sum() / (on | new).sum(), 0.97, "the figure stands where it stood")
            colours = {tuple(c) for d in "NEW" for p in ("walk", "idle") for f in old[d][p] for c in np.unique(f[f[..., 3] > 0][:, :3], axis=0)}
            south = b[2 * cell:3 * cell][new][:, :3].astype(int)
            self.assertGreater((south[:, 1] > south[:, 0] + 40).mean(), 0.05, "the green that was asked for is there")
            self.assertLessEqual(len({tuple(c) for c in south} - colours), 10)
        self.assertEqual(got["report"][0], {"ok": False, "text": "Cor nova que as outras direções ainda não têm. Gere também: norte, leste, oeste."})

    def test_a_shade_that_only_drifted_goes_back_to_the_old_colours(self) -> None:
        self.model.same = True
        run = self.store.draft({"slug": "crimsonlich", "note": "contorno mais limpo", "dirs": ["S"]})
        self.assertEqual(self.run_job({"id": run["id"], "dirs": ["S"], "pay": 1})["status"], "passed")
        of = lambda dirs, get: {tuple(c) for d in dirs for f in get[d]["walk"] + get[d]["idle"] for c in np.unique(f[f[..., 3] > 0][:, :3], axis=0)}  # noqa: E731
        folder, gr = self.store._dir(run["id"]) / "result", self.store.gr
        south = {"S": {p: [gr.load(str(f)) for f in sorted((folder / p / "south").glob("*.png"))] for p in ("walk", "idle")}}
        self.assertLessEqual(of("S", south), of("NEW", self.store.frames("crimsonlich")))
        self.assertNotIn("Cor nova", " ".join(r["text"] for r in self.store.view("crimsonlich")["runs"][0]["report"]))

    def test_a_variation_needs_all_four_then_goes_to_the_catalog(self) -> None:
        run = self.store.draft({"slug": "archmage", "mode": "variation", "note": "manto verde", "dirs": ["S"]})
        self.assertEqual(run["dirs"], list(DIRS))
        self.assertEqual(self.run_job({"id": run["id"], "dirs": ["S"], "pay": 1})["status"], "passed")
        with self.assertRaisesRegex(RefineError, "Faltam direções"):
            self.store.accept({"id": run["id"]})
        self.assertEqual(self.run_job({"id": run["id"], "dirs": ["N", "E", "W"], "pay": 3})["status"], "passed")
        res = self.store.accept({"id": run["id"], "name": "Arquimago  Verde"})
        self.assertEqual(res["slug"], "archmage_r1")
        d = self.studio.detail("archmage_r1")
        self.assertEqual((d["name"], d["category"], d["status"], d["walk_frames"], d["cell"], d["magenta_px"]), ("Arquimago Verde", "refino", "pending", 8, 64, 0))
        self.assertEqual(self.studio.detail("archmage")["revisions"][0]["result"], "archmage_r1")
        colours = {tuple(c) for q in DIRS for f in self.store.frames("archmage_r1")[q]["walk"] for c in np.unique(f[f[..., 3] > 0][:, :3], axis=0)}
        self.assertLessEqual(len(colours), 48)
        self.assertIn("só existe neste computador", self.store.why_not("archmage_r1"))
        with self.assertRaisesRegex(RefineError, "já está no catálogo"):
            self.store.accept({"id": run["id"]})
        self.store.drop({"id": run["id"]})
        self.assertIn("archmage_r1", SpriteStudioStore(self.store.cfg).known_sprites, "an accepted sprite outlives its run and the program")

    def test_a_bad_answer_is_told_and_counted(self) -> None:
        run = self.store.draft({"slug": "crimsonlich", "note": "x", "dirs": ["S"]})
        self.model.fail = True
        job = self.run_job({"id": run["id"], "dirs": ["S"], "pay": 1})
        self.assertEqual((job["status"], self.store._read(run["id"])["sent"]), ("failed", 0))
        self.assertIn("não respondeu", job["output"])
        self.model.fail, self.model.blank = False, True
        job = self.run_job({"id": run["id"], "dirs": ["S"], "pay": 1})
        got = self.store.view("crimsonlich")["runs"][0]
        self.assertEqual((job["status"], got["sent"], got["done"], got["ready"]), ("failed", 1, [], False), job["output"])
        with self.assertRaisesRegex(RefineError, "Ainda não há resultado"):
            self.store.accept({"id": run["id"]})

    def test_by_code_costs_nothing_and_sends_nothing(self) -> None:
        os.environ.pop("GEMINI_API_KEY")
        run = self.store.code({"slug": "plaguemedic", "ops": ["outline", "stray_pixels", "nope"], "dirs": ["S"]})
        self.assertEqual((run["ready"], run["sent"], run["left"], self.model.asked), (True, 0, [], []))
        a, b = (np.array(Image.open(io.BytesIO(self.store.strip(run["id"], s, "walk")))) for s in ("before", "after"))
        c = a.shape[0] // 4
        self.assertEqual([np.array_equal(a[k * c:(k + 1) * c], b[k * c:(k + 1) * c]) for k in range(4)], [True, True, False, True])
        with self.assertRaisesRegex(RefineError, "Nada mudou"):
            self.store.code({"slug": "crimsonlich", "ops": ["cinders_lean", "palette"]})
        with self.assertRaisesRegex(RefineError, "pelo menos um"):
            self.store.code({"slug": "crimsonlich", "ops": []})
        with self.assertRaisesRegex(RefineError, "quatro direções"):
            self.store.code({"slug": "archmage", "ops": ["breath"], "dirs": ["S"]})
        self.assertEqual(len(self.studio.known_sprites), len(SpriteStudioStore(self.store.cfg).known_sprites))
        self.assertEqual(set(c["id"] for c in self.store.view("archmage")["code"]), set(CODE_IDS))

    def test_a_fix_by_code_keeps_the_dark_rim_and_the_angle(self) -> None:
        self.store.gr  # puts the sprite tools on the path
        import oblique_lean as OL
        rims = lambda run: [r["text"] for r in run["report"] if "contorno fraco" in r["text"]]  # noqa: E731
        for slug in ("golem", "crimsonlich"):  # the old rule made the rim lighter than the bar of a figure
            run = self.store.code({"slug": slug, "ops": ["outline"]})
            self.assertEqual((rims(run), run["report"][0]["text"].startswith("Piorou")), ([], False), slug)
            a, b = self.store.frames(slug), np.array(Image.open(io.BytesIO(self.store.strip(run["id"], "after", "walk"))))
            own = {tuple(c) for d in "NESW" for f in a[d]["walk"] for c in np.unique(f[f[..., 3] > 0][:, :3], axis=0)}
            self.assertTrue({tuple(c) for c in np.unique(b[b[..., 3] > 0][:, :3], axis=0)} <= own, "no new colour")
        run = self.store.code({"slug": "prospector", "ops": ["cinders_lean"]})  # only its east is too straight
        self.assertEqual(run["note"], "Já no ângulo: norte, sul, oeste.")
        at = self.store._dir(run["id"]) / "result" / "walk"
        for d in ("east", "south"):
            self.assertLessEqual(max(OL.lean(self.store.gr.load(str(f))) for f in (at / d).glob("*.png")), 26, d)

    def test_the_page_says_when_a_fix_made_it_worse(self) -> None:
        bad, ok = {"ok": False, "text": "x"}, {"ok": True, "text": "y"}
        self.assertRegex(self.store.compare([ok, ok], [bad, ok])[0]["text"], r"^Piorou: avisos agora 1, antes 0\.")
        self.assertRegex(self.store.compare([bad], [ok])[0]["text"], "^Melhorou")
        self.assertEqual(self.store.compare([bad], [bad]), [bad])

    def test_the_red_pen_in_words(self) -> None:
        self.assertRegex(self.store._mark("crimsonlich", ["S", 0.0, 0.0, 0.1, 0.1]), "the top left part of the figure as seen facing south")
        self.assertIn("bottom", self.store._mark("crimsonlich", ["S", 0.5, 0.9, 0.6, 1.0]))
        self.assertEqual(self.store._mark("crimsonlich", None), "")
        for bad in (["Q", 0, 0, 1, 1], ["S", "a", 0, 1, 1], ["S", 0.1]):
            with self.assertRaises(RefineError):
                self.store._mark("crimsonlich", bad)


if __name__ == "__main__":
    unittest.main()
