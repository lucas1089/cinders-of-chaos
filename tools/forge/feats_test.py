#!/usr/bin/env python3
"""python3 -I tools/forge/feats_test.py : achievements, titles and tales of the Forge (O1161) on a copy of the server: the same list in LuaJIT and Lua 5.3,
both languages of every row, new achievements for a monster, a zone and a tale, an edit moves only its row, a removed one keeps its points and its id
is never given again, refusals, the game's own tests on the result, save and undo. Needs luajit or lua5.3."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(FORGE_DIR.parent / "ci"))
import testskip  # noqa: E402
from core import closed_lists  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.feats_store import DATA, WORDS, FeatsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.journey_store import JourneyStore  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402
from core.texts_store import TextsStore  # noqa: E402


def new(kind: str, key: str, name: str, **more: object) -> dict:
    return {"kind": kind, "key": key, "cat": "explore", "name": name, "desc": f"Do the deed of {name}.", "points": 10, "pt": {"name": f"PT {name}", "desc": f"Faça {name}."}, **more}


class FeatsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.luas = [exe for exe in (testskip.which("luajit", part="the achievements in LuaJIT"), testskip.which("lua5.3", part="the achievements in Lua 5.3")) if exe]
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__", "*.png", "*.jpg"))
        for p in REPO_DIR.iterdir():
            if p.name not in (".git", "server"):
                (cls.repo / p.name).symlink_to(p)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        items = ItemsIndex(cls.repo, None)
        monsters = MonsterStore(cfg, items, OwnershipMap(cls.repo), closed_lists.load_closed_lists(cls.repo))
        cls.s = FeatsStore(cfg, ConfigsStore(cfg, JobManager(cfg)), TextsStore(cfg), monsters, items, JourneyStore(cls.repo))
        cls.o = cls.s.overview()
        cls.zone, cls.tale = cls.o["targets"]["zone"][3]["key"], cls.o["tales"][0]["key"]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def form(self, i: str, **more: object) -> dict:
        a = next(q for q in self.o["list"] if q["id"] == i)
        return {"name": a["name"], "desc": a["desc"], "pt": a["pt"], "points": a["points"], "target": a.get("target") or 1, "title": a.get("title"), "hidden": a.get("hidden"),
                "gold": a.get("gold"), "items": [{"id": q["id"], "count": q["count"]} for q in a["items"]], **more}

    def test_overview(self) -> None:
        o = self.o
        self.assertEqual(o["problems"], [])
        self.assertEqual([a["id"] for a in o["list"] if not a["pt"]["name"] or not a["pt"]["desc"]], [], "an achievement without its pt-BR")
        one = [subprocess.run([exe, str(FORGE_DIR / "feats.lua"), str(FORGE_DIR), "-"], cwd=self.repo / "server", capture_output=True, check=True).stdout for exe in self.luas]
        self.assertEqual(len(set(one)), 1, "both interpreters read the same")
        self.assertGreater(len(o["targets"]["monster"]), 300)
        for t in o["tales"]:
            self.assertTrue(t["name"]["pt"] and t["name"]["en"] and t.get("level"), t)
        by = {t["text"]: [b["from"] for b in t["by"]] for t in o["titles"]}
        self.assertIn("mainquest", by["Ember-Sworn"], "a title of another system is known")

    def test_nothing_and_one_edit(self) -> None:
        self.assertEqual({r: a for r, (a, b) in self.s.plan({"edit": {a["id"]: self.form(a["id"]) for a in self.o["list"][::9] if not a["kept"]}})["files"].items() if a != b}, {}, "the page's own form moves nothing")
        p = self.s.plan({"edit": {"level_500": self.form("level_500", points=50, title="Shardbreaker")}})
        old, text = p["files"][DATA]
        self.assertEqual(p["files"][WORDS][0], p["files"][WORDS][1])
        moved = [b for a, b in zip(old.split("\n"), text.split("\n")) if a != b]
        self.assertEqual(len(moved), 2, moved)
        self.assertIn("orbs(5, 1)", moved[1], "the reward's own words stay")

    def test_refusals(self) -> None:
        ok = new("monster", "Demon", "Forge Trial", target=5)
        for bad in (dict(ok, key="Nobody at all"), dict(ok, kind="boss"), dict(ok, points=7), dict(ok, points=True), dict(ok, target=0), dict(ok, name='A"b'), dict(ok, title="x" * 25), dict(ok, pt={}), dict(ok, cat="nope"),
                    dict(ok, items=[{"id": 1, "count": 0}]), dict(ok, gold=-1), dict(ok, name="Shatterborn", pt={"name": "Outro nome", "desc": "Faça."}), "x"):
            with self.assertRaises(PlanError, msg=str(bad)):
                self.s.plan({"add": [bad]})
        for body in ({"drop": ["level_500"]}, {"edit": {"nobody": {}}}, {"edit": [1]}, {"drop": ["nobody"]}):
            with self.assertRaises(PlanError, msg=str(body)):
                self.s.plan(body)
        self.assertTrue(self.s.plan({"add": [new("zone", self.zone, "Twin Deed"), new("zone", self.zone, "Twin Deed")]})["problems"], "two of one name")

    def test_new_ones_play_save_undo(self) -> None:
        before = {r: (self.repo / r).read_text(encoding="utf-8") for r in (DATA, WORDS)}
        item = next(i for i in self.o["list"] if i["items"])["items"][0]["id"]
        body = {"add": [new("monster", "Demon", "Forge Trial", target=50, title="Trialforged", gold=5000, items=[{"id": item, "count": 2}]), new("zone", self.zone, "Forge Trail"), new("tale", self.tale, "Forge Tale", hidden=True)]}
        d = self.s.diff(body)
        self.s.save({**body, "sha": d["sha"]})
        rows = {a["id"]: a for a in self.s.overview()["list"]}
        self.assertEqual((rows["forge_trial"]["watch"]["kind"], rows["forge_trial"]["target"], rows["forge_trial"]["gold"]), ("monster", 50, 5000))
        self.assertEqual(rows["forge_trail"]["watch"]["key"], self.zone.lower())
        self.assertTrue(rows["forge_tale"]["hidden"])
        self.assertEqual(rows["forge_tale"]["pt"]["name"], "PT Forge Tale")
        runs = [(exe, t) for exe in self.luas for t in ("achievements", "i18n", "goals")]
        with ThreadPoolExecutor(4) as pool:
            for run, r in zip(runs, pool.map(lambda q: subprocess.run([q[0], f"tests/{q[1]}_test.lua"], cwd=self.repo / "server", capture_output=True, text=True), runs)):
                self.assertEqual(r.returncode, 0, f"{run}: " + (r.stdout + r.stderr)[-600:])
        gone = {"drop": ["forge_trail"], "add": [new("zone", self.zone, "Forge trail", pt={"name": "De novo", "desc": "Faça Forge Trail."})]}
        after = self.s._lua(self.s.plan(gone)["files"][DATA][1])
        ids = {a["id"] for a in after["list"]}
        self.assertNotIn("forge_trail", ids)
        self.assertIn("forge_trail_2", ids, "an id is never given again")
        for r, t in before.items():
            (self.repo / r).write_text(t, encoding="utf-8")
        self.assertEqual(json.dumps(self.s.overview()["list"]), json.dumps(self.o["list"]))


if __name__ == "__main__":
    unittest.main(verbosity=1)
