#!/usr/bin/env python3
"""python3 -I tools/forge/tree_test.py : the passive tree editor (O1089) on a copy of the files it writes: nothing changed moves no byte, a
change moves only its node, a new node with its link, a link taken out, refusals (the game's layout rules, a keystone's own flag, unknown
names), save, the makers after it, the game's own tests on the result, undo. Needs luajit or lua5.3."""
from __future__ import annotations

import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(REPO_DIR / "tools" / "ci"))
import testskip  # noqa: E402

from core import tree_store as ts  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.jobs import JobManager  # noqa: E402

LUA = testskip.which("luajit", "lua5.3", part="the tree in the game")
MOD = "client/overlay/modules/game_passivetree"


class TreeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__"))
        shutil.copytree(REPO_DIR / MOD, cls.repo / MOD)
        for folder, skip in (("", ("server", "client", ".git")), ("client", ("overlay",)), ("client/overlay", ("modules",)), ("client/overlay/modules", ("game_passivetree",))):
            for p in (REPO_DIR / folder).iterdir():
                if p.name not in skip:
                    (cls.repo / folder / p.name).symlink_to(p)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cls.store = ts.TreeStore(cfg, ConfigsStore(cfg, JobManager()))
        cls.view = cls.store.overview()
        cls.by = {n["id"]: n for n in cls.view["nodes"]}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def texts(self, body: dict) -> str:
        return " | ".join(p["text"] for p in self.store.play(body)["problems"])

    def new(self, by: int = 157, **more: object) -> dict:
        """a small node at the first free place round `by`"""
        n = self.by[by]
        i = len(self.by) + 1
        for a in range(0, 360, 15):
            x, y = n["x"] + 80 * math.sin(math.radians(a)), n["y"] - 80 * math.cos(math.radians(a))
            body = {"added": [{"id": i, "name": "Attribute", "icon": "strength", "s": {"strength": 2}, "x": x, "y": y, **more}], "links": {"add": [[by, i]]}}
            if not self.store.play(body)["problems"]:
                return body
        raise AssertionError("no free place")

    def test_view(self) -> None:
        self.assertGreaterEqual(len(self.by), 981)
        self.assertEqual(self.by[1]["rank"], "start")
        self.assertEqual({len(i) for i in self.view["icons"].values()}, {5})
        self.assertLessEqual({i[4] for i in self.view["icons"].values()}, set(ts.SHEETS))
        for n in self.view["nodes"]:
            self.assertIn(n["icon"], self.view["icons"])
        self.assertEqual(len(self.view["classes"]), 21)
        self.assertEqual(self.view["stats"]["vitality"]["name"], "Vitalidade")
        for s in ts.SHEETS:
            self.assertTrue(self.store.sheet(s).is_file())
        self.assertRaises(KeyError, self.store.sheet, "../../x")

    def test_same_moves_nothing(self) -> None:
        old, new = self.store.plan({})["files"][ts.REL]
        self.assertEqual(old, new)
        n = self.by[153]
        old, new = self.store.plan({"nodes": {"153": {"name": n["name"], "icon": n["icon"], "s": n["s"], "rank": n["rank"]}}})["files"][ts.REL]
        self.assertEqual(old, new)
        self.assertEqual(self.store.play({})["problems"], [])

    def test_one_node(self) -> None:
        body = {"nodes": {"153": {"s": {"incrementHoly": 3, "strength": 1}, "rank": "rare", "name": "Pyre Song", "classes": ["templar", "warrior"]}}}
        d = self.store.diff(body)["diff"]
        moved = [q for q in d.split("\n") if q[:1] in "+-" and q[:3] not in ("+++", "---")]
        self.assertLess(len(moved), 14, d)
        self.assertNotIn("\t\t\t\n", d.replace("+", ""))
        got = {n["id"]: n for n in self.store.plan(body)["nodes"]}[153]
        self.assertEqual((got["name"], got["rank"], got["s"], got["classes"]), ("Pyre Song", "rare", {"incrementHoly": 3, "strength": 1}, ["templar", "warrior"]))
        self.assertEqual((round(got["x"], 3), round(got["y"], 3)), (round(self.by[153]["x"], 3), round(self.by[153]["y"], 3)))

    def test_place(self) -> None:
        n = self.by[153]
        got = self.store.play({"nodes": {"153": {"x": n["x"] + 9, "y": n["y"] - 7}}})["nodes"][0]
        self.assertLess(math.hypot(got["x"] - n["x"] - 9, got["y"] - n["y"] + 7), 0.6)

    def test_warnings(self) -> None:
        out = self.store.play({"nodes": {"153": {"s": {"incrementHoly": 9}}}})
        self.assertEqual(out["problems"], [])
        self.assertIn("acima do maior nó", out["warnings"][0]["text"])
        many = {str(n["id"]): {"s": {"attackSpeed": 3}} for n in self.view["nodes"] if n["rank"] == "small" and "attackSpeed" in n["s"]}
        self.assertTrue(any("valor do meio" in w["text"] for w in self.store.play({"nodes": many})["warnings"]))

    def test_refusals(self) -> None:
        near = self.by[155]
        self.assertIn("em cima de", self.texts({"nodes": {"153": {"x": near["x"] + 5, "y": near["y"]}}}))
        self.assertIn("keystone", self.texts({"nodes": {"153": {"s": {"ksBastion": 1}}}}))
        self.assertIn("não conhece", self.texts({"nodes": {"153": {"s": {"luck": 1}}}}))
        self.assertIn("sem atributo", self.texts({"nodes": {"153": {"s": {}}}}))
        self.assertIn("vai de mais de 0", self.texts({"nodes": {"153": {"s": {"strength": -1}}}}))
        leaf = next(n for n in self.view["nodes"] if n["rank"] == "socket")
        parent = (leaf["inputs"] + leaf["out"])[0]
        self.assertIn("sem caminho", self.texts({"links": {"del": [[leaf["id"], parent]]}}))
        cut = self.by[parent]
        if cut.get("classes") and len(cut["classes"]) > 1:
            self.assertIn("não chegam", self.texts({"nodes": {str(parent): {"classes": cut["classes"][:1]}}}))
        for body in ({"nodes": {"1": {"name": "Root"}}}, {"nodes": {"99999": {"name": "No"}}}, {"nodes": {"153": {"name": "Canção"}}}, {"nodes": {"153": {"name": 'A"b'}}}, {"nodes": {"153": {"icon": "nope"}}},
                     {"nodes": {"153": {"classes": ["wizard"]}}}, {"added": [{"id": 5}]}, {"added": [{"id": len(self.by) + 1, "name": "Lone", "icon": "strength", "s": {"strength": 1}, "x": 0, "y": 0}]},
                     {"nodes": {"153": {"s": {"a b": 1}}}}, {"links": {"add": [[153, 153]]}}):
            self.assertRaises(PlanError, self.store.plan, body)
        self.assertRaises(PlanError, self.store.diff, {})

    def test_save_make_undo(self) -> None:
        body = self.new()
        was = (self.repo / ts.REL).read_bytes()
        body["nodes"] = {"153": {"s": {"incrementHoly": 3, "strength": 1}}}
        self.assertRaises(PlanError, self.store.save, {**body, "sha": "x"})
        res = self.store.save({**body, "sha": self.store.diff(body)["sha"]})
        self.assertEqual(res["files"], [ts.REL])
        for c in self.store.MAKERS[:2]:
            run = subprocess.run(c["cmd"], cwd=self.repo / c["cwd"], capture_output=True, text=True, timeout=120)
            self.assertEqual(run.returncode, 0, run.stderr)
        for t in ("passivetree_layout", "passivetree_paths", "section_keystones", "tree_jewels", "passive_builds", "buildshare"):
            run = subprocess.run([LUA, f"tests/{t}_test.lua"], cwd=self.repo / "server", capture_output=True, text=True, timeout=120)
            self.assertEqual(run.returncode, 0, f"{t}: {run.stdout[-600:]}{run.stderr[-400:]}")
        self.assertIn(f"[{len(self.by) + 1}]=", (self.repo / "server/data/scripts/chaos/passivetree_data.lua").read_text(encoding="utf-8"))
        self.store.restore(res["undo_entry"])
        self.assertEqual((self.repo / ts.REL).read_bytes(), was)

    def test_trial_names_real_files(self) -> None:
        rows = self.store.checks({}, {})
        self.assertGreater(len(rows), 30)
        for r in rows:
            self.assertTrue((self.repo / r["label"]).is_file(), r["label"])
        for m in self.store.MAKERS:
            self.assertTrue((self.repo / m["label"]).is_file(), m["label"])


if __name__ == "__main__":
    unittest.main()
