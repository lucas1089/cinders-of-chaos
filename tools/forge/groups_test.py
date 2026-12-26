#!/usr/bin/env python3
"""python3 -I tools/forge/groups_test.py : dungeons, the raid, invasions and mini-events (O1150) on a copy of the server: nothing changed moves
no file, one value moves its place, refusals, the numbers the editor fits by itself, a new dungeon and a new faction with the game's own tests
on the result, save and undo. Needs luajit or lua5.3."""
from __future__ import annotations

import copy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))

sys.path.append(str(FORGE_DIR.parent / "ci"))
import page_run  # noqa: E402
import testskip  # noqa: E402
from core import closed_lists, groups_store as gs  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402
from core.texts_store import TextsStore  # noqa: E402

PART = {"raid": "raid", "invasion": "invasion", "mini": "mini"}


class GroupsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__"))
        for p in REPO_DIR.iterdir():
            if p.name not in ("server", ".git"):
                (cls.repo / p.name).symlink_to(p)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cfg.resolved_base_dir = lambda: None  # type: ignore[method-assign]
        index = ItemsIndex(cls.repo, None)
        index.load()
        monsters = MonsterStore(cfg, index, OwnershipMap(cls.repo), closed_lists.load_closed_lists(cls.repo))
        cls.store = gs.GroupsStore(cfg, ConfigsStore(cfg, JobManager()), TextsStore(cfg), index, monsters)
        cls.view = cls.store.overview()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def body(self, part: str, key: str = "throne") -> dict:
        data = next(d for d in self.view["dungeons"] if d["id"] == key) if part == "dungeon" else self.view[part]
        return {"part": part, "id": key, "data": copy.deepcopy(data)}

    def lines(self, body: dict) -> list:
        return [x for x in self.store.diff(body)["diff"].splitlines() if x and x[0] in "+-" and x[:3] not in ("+++", "---")]

    def lua(self, *names: str) -> None:
        exe = testskip.which("luajit", "lua5.3", part="the server's tests on the saved content")
        for name in names:
            r = subprocess.run([exe, f"tests/{name}_test.lua"], cwd=self.repo / "server", capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, name + "\n" + (r.stdout + r.stderr)[-1500:])

    def written(self, body: dict, *tests: str) -> None:
        """saved, the server's tests on it, and put back"""
        was = {p: (self.repo / p).read_bytes() for p in (*gs.FILES.values(), gs.WORDS, gs.SUMS, gs.CONQUEST)}
        done = self.store.save({**body, "sha": self.store.diff(body)["sha"]})
        try:
            self.lua(*tests)
        finally:
            self.store.restore(done["undo_entry"])
        self.assertEqual(was, {p: (self.repo / p).read_bytes() for p in was})

    def fitted(self, body: dict) -> dict:
        body["data"] = self.store.fit(body)["data"]
        return body

    def test_nothing_changed(self) -> None:
        for d in self.view["dungeons"]:
            got = self.store.play(self.body("dungeon", d["id"]))
            self.assertEqual((got["problems"], got["changed"]), ([], []), d["id"])
        for part in PART:
            got = self.store.play(self.body(part))
            self.assertEqual((got["problems"], got["changed"]), ([], []), part)
            with self.assertRaisesRegex(PlanError, "Nada mudou"):
                self.store.diff(self.body(part))

    def test_a_value_moves_its_place(self) -> None:
        b = self.body("raid")
        b["data"]["loot"]["boss"]["marks"] = 25
        self.assertEqual(len(self.lines(b)), 4)  # and the daily cap of the marks, one whole raid
        b = self.body("invasion")
        b["data"]["waves"]["base"] = 12
        self.assertEqual(len(self.lines(b)), 2)
        b = self.body("mini")
        b["data"]["kinds"]["emberrush"]["goblins"]["count"] = 8
        self.assertEqual(len(self.lines(b)), 2)
        b = self.body("dungeon")
        b["data"]["seed"] = 77
        self.assertEqual(len([x for x in self.lines(self.fitted(b)) if "seed" in x]), 2)
        self.assertEqual(self.store.play(b)["problems"], [])

    def test_the_makers_run_alone(self) -> None:
        self.assertNotIn("gen_dungeon_banners.py", " ".join(m["label"] for m in self.store.MAKERS))  # it needs the pair in hand
        self.assertGreater(len(self.store.MAKERS), 3)
        self.assertIn("client/tools/gen_dungeon_banners.py", [c["label"] for c in self.store.configs.checks_of("areagen_config.lua")])

    def test_refusals(self) -> None:
        b = self.body("dungeon")
        b["data"]["spawns"]["density"] = 3
        self.assertIn("pelo menos 100", " ".join(self.store.play(b)["problems"]))
        with self.assertRaisesRegex(PlanError, "pelo menos 100"):
            self.store.diff(b)
        b = self.body("dungeon")
        b["data"]["dungeon"]["level"] = 1500
        with self.assertRaisesRegex(PlanError, "fixo"):
            self.store.play(b)
        b = self.body("dungeon")
        b["data"]["spawns"]["monsters"][0][0] = "Nobody"
        with self.assertRaisesRegex(PlanError, "Nobody"):
            self.store.play(b)
        b = self.body("raid")
        b["data"]["bosses"][0]["phases"][1]["mech"] = ["totem"]
        with self.assertRaisesRegex(PlanError, "efígies"):
            self.store.play(b)
        b = self.body("raid")
        b["data"]["bosses"][0]["enrageAt"] = 900
        self.assertIn("fúria", self.store.play(b)["problems"][0])
        b = self.body("raid")
        b["data"]["bosses"][0]["phases"][0]["yell"] = "TURN BACK NOW!"
        self.assertIn("Falta em português: TURN BACK NOW!", self.store.play(b)["problems"])
        b = self.body("invasion")
        b["data"]["waves"]["maxWaveSeconds"] = 600
        self.assertIn("invasão dura", self.store.play(b)["problems"][0])
        b = self.body("invasion")
        del b["data"]["factions"]["orcs"]
        with self.assertRaisesRegex(PlanError, "facção"):
            self.store.play(b)
        b = self.body("mini")
        b["data"]["rotation"][0] = b["data"]["rotation"][1]
        with self.assertRaisesRegex(PlanError, "uma vez"):
            self.store.play(b)
        for bad in ({}, {"part": "raid"}, {"part": "raid", "data": {}}, {"part": "../x", "data": {}}, {"part": "dungeon", "id": "nope", "data": {}}):
            with self.assertRaises(PlanError):
                self.store.play(bad)

    def test_a_new_dungeon(self) -> None:
        b = self.body("dungeon")
        d = b["data"]
        d["name"], d["theme"], d["seed"], d["dungeon"]["level"] = "The Drowned Reliquary", "ossuary", 4242, 1450
        d["boss"].update(monster="Vaelith the Fallen Seraph", name="Orsolm the Drowned")
        d["layout"]["rooms"] = [15, 17]
        b["fresh"] = True
        got = self.store.play(self.fitted(b))
        self.assertEqual(got["problems"], [])
        self.assertEqual(got["id"], "forge_drowned_reliquary")
        self.written(b, "areagen", "dungeons_difficulty", "weekly_challenge")
        b["data"]["name"] = "The Pyre Throne"
        with self.assertRaisesRegex(PlanError, "Já existe"):
            self.store.play(b)

    def test_the_raid(self) -> None:
        b = self.body("raid")
        d = b["data"]
        d["bosses"][0]["phases"][1].update(mech=["cleave", "marks"], yell="TURN BACK NOW!")
        d["bosses"][1]["gear"].pop()
        d["trash"][0]["packs"].append(["Ashen Reaper", "Bone Lancer"])
        d["trashPack"]["base"] = 4
        for k in ("boss", "final"):
            d["loot"][k].update(gearRolls=d["loot"][k]["gearRolls"] + 1, marks=d["loot"][k]["marks"] + 5, uniqueChance=d["loot"][k]["uniqueChance"] + 50)
        b["words"] = {"TURN BACK NOW!": "VOLTEM AGORA!"}
        self.assertEqual(self.store.play(b)["problems"], [])
        self.written(b, "raid", "i18n", "currency_merge")

    def test_a_new_faction(self) -> None:
        b = self.body("invasion")
        b["data"]["factions"]["ashborn"] = {"name": "Ashborn Tide", "color": "#AA3311", "like": "demons", "bosses": [{"name": "The Ashen Count", "level": 200, "rename": "The Ash Tide"}],
                                            "monsters": [{"name": "Hellhound", "level": 132}, {"name": "Fire Devil", "level": 19}, {"name": "Juggernaut", "level": 284}]}
        b["data"]["waves"].update(count=6, base=9, maxWaveSeconds=140)
        b.update(faction="ashborn", area="cinderhold", players=3)
        got = self.store.play(b)
        self.assertEqual((got["problems"], len(got["got"]["waves"]), got["got"]["boss"]["rename"]), ([], 6, "The Ash Tide"))
        self.written(b, "invasion")

    def test_the_mini_events(self) -> None:
        b = self.body("mini")
        d = b["data"]
        d["rotation"].reverse()
        d["kinds"]["emberrush"]["minutes"] = 15
        d["kinds"]["champion"]["goldMult"] = 0.9
        d["huntBands"].insert(3, {"area": "hydra_fens", "level": 250, "champion": "Hydra"})
        d["dailyRewards"] = 4
        self.assertEqual(self.store.play(b)["problems"], [])
        self.written(b, "minievents")


class PageTest(unittest.TestCase):
    def test_the_numbers_land_on_their_dungeon(self) -> None:
        page_run.run(self, "fit_of_another")


if __name__ == "__main__":
    unittest.main()
