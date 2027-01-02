#!/usr/bin/env python3
"""python3 -I tools/forge/bosses_test.py : the boss fight editor of the Forge (O1080) on a copy of the files it writes: a fight nobody
changed moves nothing, rows added, changed and taken out one by one, a boss without a fight, the pt-BR warnings, what is refused, save and
undo, and the whole fight played by the server's rules, the same in both interpreters. Needs luajit or lua5.3."""
from __future__ import annotations

import copy
import json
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

from core import bosses_store as bs, closed_lists, lua_tree  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402

RING = {"key": "new_ring", "label": "New Ring", "kind": "ring", "inner": 2, "outer": 5, "share": 0.3, "hit": "frost_nova", "fallback": "CONST_ME_ICEAREA", "tip": "Hug him."}
IDOLS = {"at": 0.4, "mode": "shield", "reduce": 0.5, "type": {"$": "WARD"}, "name": "Bone Idol", "count": 2, "health": 2000, "healthPerExtra": 1, "text": "%s calls 2 Bone Idols!", "doneText": "The idols fall.", "tip": "Kill them."}


class BossesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        chaos = "server/data/scripts/chaos"
        real = ["server", "server/data", "server/data/scripts", chaos]
        for rel in real:
            (cls.repo / rel).mkdir(parents=True, exist_ok=True)
            for p in (REPO_DIR / rel).iterdir():
                if f"{rel}/{p.name}" not in real:
                    if p.is_file():
                        shutil.copy2(p, cls.repo / rel / p.name)
                    else:
                        (cls.repo / rel / p.name).symlink_to(p)
        for p in REPO_DIR.iterdir():
            if p.name not in ("server", ".git"):
                (cls.repo / p.name).symlink_to(p)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        monsters = MonsterStore(cfg, ItemsIndex(REPO_DIR, None), OwnershipMap(REPO_DIR), closed_lists.load_closed_lists(REPO_DIR))
        cls.store = bs.BossesStore(cfg, monsters, ConfigsStore(cfg, JobManager()))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def body(self, key: str = "grael", **words) -> dict:
        d = self.store.detail(key)
        return {"key": key, "profile": copy.deepcopy(d["profile"]), "words": {**d["words"], "%s calls 2 Bone Idols!": "%s chama 2 Bone Idols!", "The idols fall.": "Os ídolos caem.", **words}}

    def test_a_fight_nobody_changed_moves_nothing(self) -> None:
        rows = self.store.overview()["bosses"]
        self.assertGreater(len(rows), 35)
        for r in rows:
            p = self.store.plan({"key": r["key"], "profile": self.store.detail(r["key"])["profile"]})
            self.assertEqual((r["key"], p["files"], p["missing"]), (r["key"], {}, []))

    def test_every_change_touches_its_own_rows_only(self) -> None:
        body = self.body()
        body["profile"]["telegraphs"][0]["share"] = 0.33
        body["profile"]["telegraphs"].append(RING)
        body["profile"]["adds"] = [IDOLS]
        p = self.store.plan(body)
        diff = self.store.diff(body)["diff"]
        self.assertEqual(sorted(p["files"]), sorted([bs.REL, bs.WORDS]))
        self.assertIn('+\t\t\t\t{key = "new_ring", label = "New Ring", kind = "ring", inner = 2, outer = 5, share = 0.3,', diff)
        self.assertIn("type = WARD", diff)
        self.assertNotIn("talath", diff)
        old, new = p["files"][bs.WORDS]
        lines = new.split("\n")
        at = next(i for i, q in enumerate(lines) if "The idols fall." in q)
        self.assertIn("\t},", lines[at + 1:at + 3], "the new words stand in the pt-BR table")
        self.assertEqual(lua_tree.parse(new).kind, lua_tree.parse(old).kind)
        body["profile"]["telegraphs"] = body["profile"]["telegraphs"][1:]  # the first out, the second and the new one stay
        self.assertEqual([t["key"] for t in self.store.plan(body)["profile"]["telegraphs"]], ["coin_rain", "new_ring"])

    def test_phases_and_the_mechanics_of_a_phase(self) -> None:
        body = self.body()
        body["profile"]["phases"] = [{"at": 0.5, "element": "fire", "hit": "fire_explosion", "fallback": "CONST_ME_FIREAREA", "text": "%s calls 2 Bone Idols!"}]
        body["profile"]["telegraphs"][1]["phases"] = [2]
        got = self.store.play(body)
        self.assertEqual(got["problems"], [])
        turn = next(e["t"] for e in got["events"] if e["kind"] == "phase")
        self.assertTrue(all(e["t"] >= turn for e in got["events"] if e["kind"] == "telegraph" and e["i"] == 2))
        self.assertTrue(any(e["kind"] == "telegraph" and e["i"] == 2 for e in got["events"]))
        body["profile"]["telegraphs"][1]["phases"] = [4]
        self.assertIn("A fase 4 não existe", self.store.play(body)["problems"][0])

    def test_shots_that_walk(self) -> None:
        body = self.body()
        body["profile"]["telegraphs"] = [{"key": "new_shot", "label": "New Shot", "kind": "shot", "count": 3, "onPlayers": 1, "length": 9, "halfWidth": 1, "stepMs": 200,
                                          "bounce": 1, "share": 0.3, "hit": "frost_nova", "fallback": "CONST_ME_ICEAREA", "tip": "Leave the lane."}]
        self.assertIn('kind = "shot", count = 3, onPlayers = 1, length = 9, halfWidth = 1, stepMs = 200, bounce = 1,', " ".join(self.store.diff(body)["diff"].replace("+", " ").split()))
        got = self.store.play(body)
        self.assertEqual(got["problems"], [])
        e = next(q for q in got["events"] if q["kind"] == "telegraph")
        marked, crossed = {tuple(t) for t in e["tiles"]}, {tuple(t) for s in e["steps"] for t in s}
        self.assertLessEqual(marked, crossed)
        self.assertEqual((e["travel"], e["stepMs"]), (len(e["steps"]) * 200, 200))
        for k, v in (("bounce", 9), ("stepMs", 20)):
            bad = copy.deepcopy(body)
            bad["profile"]["telegraphs"][0][k] = v
            with self.subTest(k), self.assertRaisesRegex(bs.BossError, k):
                self.store.plan(bad)

    def test_a_boss_without_a_fight_gets_one(self) -> None:
        key = self.store.overview()["free"][-1]["key"]
        d = self.store.detail(key)
        self.assertTrue(d["new"])
        body = {"key": key, "profile": d["profile"]}
        diff = self.store.diff(body)
        res = self.store.save({**body, "sha": diff["sha"]})
        self.assertFalse(self.store.detail(key)["new"])
        self.assertEqual(self.store.detail(key)["profile"], d["profile"])
        self.store.restore(res["undo_entry"])
        self.assertTrue(self.store.detail(key)["new"])
        self.assertEqual((self.repo / bs.REL).read_bytes(), (REPO_DIR / bs.REL).read_bytes())

    def test_what_is_refused(self) -> None:
        def first(**k):
            b = self.body()
            b["profile"]["telegraphs"][0].update(k)
            return b
        for b, word in ((first(share=0.9), "share"), (first(kind="star"), "kind"), (first(hit="no_such"), "hit"), (first(tip="dica com acento é"), "inglês"), (first(key="Bad Key"), "chave")):
            with self.subTest(word), self.assertRaisesRegex(bs.BossError, word):
                self.store.plan(b)
        b = self.body()
        b["profile"]["adds"] = [{**IDOLS, "type": "No Such Monster"}]
        with self.assertRaisesRegex(bs.BossError, "não há monstro"):
            self.store.plan(b)
        b["profile"]["adds"] = [{**IDOLS, "health": 100000}]
        self.assertTrue(any("45 s" in p for p in self.store.play(b)["problems"]))
        b = self.body(**{"The idols fall.": ""})
        b["profile"]["adds"] = [IDOLS]
        self.assertTrue(any("em português" in p for p in self.store.play(b)["problems"]))
        with self.assertRaisesRegex(bs.BossError, "português"):
            self.store.diff(b)
        with self.assertRaises(KeyError):
            self.store.detail("no such boss")
        b = self.body()
        b["profile"]["telegraphs"][0]["share"] = 0.3
        with self.assertRaisesRegex(bs.BossError, "mudaram desde"):
            self.store.save({**b, "sha": "0" * 64})

    def test_the_fight_is_the_servers(self) -> None:
        for key in ("thraxas", "talath", "sangrith the bloodmoon herald"):
            got = self.store.play({"key": key, "profile": self.store.detail(key)["profile"]})
            self.assertEqual((key, got["problems"], got["killed"]), (key, [], True))
            self.assertAlmostEqual(got["ended"] / 1000 / got["balance"]["planFinal"], 1, delta=0.15, msg=key)
        self.assertEqual(self.store.play({"key": "thraxas", "profile": self.store.detail("thraxas")["profile"], "players": 5})["players"], 5)

    @unittest.skipUnless(testskip.which("luajit", part="the fight in both interpreters") and testskip.which("lua5.3", part="the fight in both interpreters"), "needs both interpreters")
    def test_the_same_fight_in_both_interpreters(self) -> None:
        spec = Path(self.dir.name) / "fight.lua"
        spec.write_text('return {profile = dofile("data/scripts/chaos/boss_mechanics_config.lua").profiles["thraxas"], players = 3}')
        a, b = (json.loads(subprocess.run([lua, str(FORGE_DIR / "bossplay.lua"), "fight", str(spec)], cwd=REPO_DIR / "server", capture_output=True, text=True).stdout) for lua in ("luajit", "lua5.3"))
        self.assertEqual(a["events"], b["events"])


if __name__ == "__main__":
    unittest.main(warnings="ignore")
