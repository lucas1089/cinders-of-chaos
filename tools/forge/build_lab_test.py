#!/usr/bin/env python3
"""The build lab of the Forge (O1155) on this repository's models: the typical character is the anchor, each pick moves what it should,
the refusals. Needs luajit. python3 -I tools/forge/build_lab_test.py"""
import json
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "ci")]
import testskip  # noqa: E402
from core import closed_lists  # noqa: E402
from core.build_lab_store import LINES, BuildLabError, BuildLabStore  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402
from core.spells_store import KNOWN_VOCATIONS  # noqa: E402


class Lab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        testskip.which("luajit", part="the balance models of the server")
        cfg = ForgeConfig(repo_dir=str(REPO))
        monsters = MonsterStore(cfg, ItemsIndex(REPO), OwnershipMap(REPO), closed_lists.load_closed_lists(REPO))
        cls.s = BuildLabStore(REPO, ItemStore(cfg, ItemsIndex(REPO)), monsters, list(KNOWN_VOCATIONS))

    def run2(self, *builds):
        return self.s.run({"builds": [{"class": "Mystic", "level": 500, **b} for b in builds]})["builds"]

    def test_typical(self):
        """nothing picked is the class model's own number, for every class"""
        self.assertEqual({c for k, v in LINES.items() for c in (k, *v)}, set(KNOWN_VOCATIONS))
        with ThreadPoolExecutor(4) as pool:
            rows = list(pool.map(lambda c: (c, self.s.run({"builds": [{"class": c, "level": 500}]})["builds"][0]), KNOWN_VOCATIONS))
        for c, q in rows:
            self.assertAlmostEqual(q["value"], 1.0, places=2, msg=c)
            self.assertLessEqual(abs(q["one"] - q["typical"][0]), 2, c)
            self.assertTrue(q["spells"] and q["known"], c)

    def test_picks(self):
        o = self.s.options({"class": "Mystic", "level": 500})
        a, b = self.run2({"rotation": "single"}, {"rotation": "single", "keystones": ["ksOverload"], "jewels": ["sage"] * 9})
        self.assertGreater(a["one"], a["typical"][0], "the one target rotation beats the automatic one on one target")
        self.assertLess(a["five"], a["typical"][1])
        self.assertGreater(b["one"], a["one"])
        self.assertEqual(b["stones"][0]["key"], "ksOverload")
        own = [s["name"] for s in o["spells"][:2]]
        line = {c["spell"]: "fire" for c in o["cards"] if "fire" in c["elements"]}
        a, b = self.run2({"spells": own}, {"cards": line})
        self.assertEqual(sorted(a["spells"]), sorted(own))
        self.assertGreater(a["gap"], 2.0, "two spells leave a hole")
        self.assertEqual(b["set"], "fire" if len(line) >= o["need"] else None)
        self.assertEqual(self.run2({"spells": ["No Such Spell"], "tree": "x", "keystones": ["x"], "jewels": ["x"], "cards": {"x": "fire"}})[0]["value"], 1.0, "unknown picks change nothing")

    def test_gear(self):
        rows = self.s.gear()
        by = {q["id"]: q for q in rows}
        self.assertGreater(len(rows), 200)
        self.assertEqual(by[40009]["kind"], "fist")
        self.assertEqual((by[40009]["slot"], by[40009]["lines"]), ("weapon", ["Monk"]))
        low = next(q for q in rows if q["slot"] == "armor" and q["level"] <= 60)
        a, b = self.run2({}, {"gear": {"armor": low["id"]}})
        self.assertLess(b["armour"], a["armour"], "an old armour has less than the level's own")
        bare = self.s._ask("run", {"builds": [{"class": "Mystic", "level": 500, "gear": {"armor": {"armor": "1"}}}]})["builds"][0]
        self.assertGreater(bare["taken"], a["taken"], "a piece with nothing on it lets more through")
        sword = next(q for q in rows if q["kind"] == "melee" and not q["lines"] and q["level"] <= 60)
        w = self.s.run({"builds": [{"class": "Warrior", "level": 800}, {"class": "Warrior", "level": 800, "gear": {"weapon": sword["id"]}}]})["builds"]
        self.assertLess(w[1]["one"], w[0]["one"] * 0.7)
        with self.assertRaisesRegex(BuildLabError, "nesse lugar"):
            self.run2({"gear": {"ring": low["id"]}})
        with self.assertRaisesRegex(BuildLabError, "nesse lugar"):
            self.run2({"gear": {"armor": "1; os"}})

    def test_bosses(self):
        """a fight sized for one character of its level takes that character about the time its reference says"""
        solo = [q for q in self.s.bosses() if q["players"] == 1 and 450 <= q["level"] <= 1500]
        self.assertTrue(solo)
        q = solo[0]
        got = self.s.run({"builds": [{"class": c, "level": q["level"]} for c in ("Warrior", "Ranger")]})["builds"]
        plan = q["health"] / (q["dps"] * q["uptime"] - q["heal"])
        for r in got:
            self.assertAlmostEqual(r["bosses"][q["key"]] / plan * r["one"] / r["median"][0], 1.0, delta=0.25)
        big = next(q for q in self.s.bosses() if q["players"] >= 5)
        t = self.s.run({"builds": [{"class": "Warrior", "level": big["level"]}]})["builds"][0]["bosses"][big["key"]]
        self.assertGreater(t, 0.6 * big["health"] / (big["dps"] * big["uptime"]), "the reference holds the damage of the whole party")

    def test_best(self):
        got = self.s.best({"class": "Monk", "level": 60})
        self.assertEqual([q["value"] for q in got["rows"]], sorted((q["value"] for q in got["rows"]), reverse=True))
        self.assertLess(got["rows"][0]["value"], 1.6, "a keystone is read at the levels its model stands on, not on a level 60 pack")

    def test_refusals(self):
        for body in ({"class": "Druid", "level": 100}, {"class": "Monk", "level": 7}, {"class": "Monk", "level": "100"}, []):
            with self.assertRaises(BuildLabError):
                self.s.options(body)
        for builds in ([], [{}] * 3, "x"):
            with self.assertRaises(BuildLabError):
                self.s.run({"builds": builds})
        r = subprocess.run([sys.executable, "-I", str(HERE / "build_lab.py"), "open"], input=json.dumps({"class": "Druid", "level": 9}), capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
