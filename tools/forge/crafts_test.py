#!/usr/bin/env python3
"""python3 -I tools/forge/crafts_test.py : crafting and collections (O1159) on a copy of the server: the same count in LuaJIT and Lua 5.3, held to
the game's own models, a changed number moves only its place, a guarantee follows its chance, refusals, the server's own checks on the changed
files, save and undo. Needs luajit or lua5.3."""
from __future__ import annotations

import json
import re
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
from core.crafts_store import FILES, CraftsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402

SET = {"rarityforge:divine.chance": 0.2, "tree_jewels:drop.chance.boss": 500, "loot:currency.entries.id=29857.chance.normal": 21, "trophies:fuse.gold.1": 60000, "chaos_craftlayer:essences.tiers.2.gold": 3500,
       "chaos_gems:removeCost.1": 2500, "soulalbum:dust.soulPrice.hard": 6, "cards:by.Fire.pct": 1.3}


class CraftsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        testskip.which("luajit", "lua5.3", part="the count of crafting")
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__", "*.png", "*.jpg"))
        for p in REPO_DIR.iterdir():
            if p.name not in (".git", "server"):
                (cls.repo / p.name).symlink_to(p)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cfg.resolved_base_dir = lambda: None  # type: ignore[method-assign]
        index = ItemsIndex(cls.repo, None)
        monsters = MonsterStore(cfg, index, OwnershipMap(cls.repo), closed_lists.load_closed_lists(cls.repo))
        cls.s = CraftsStore(cfg, ConfigsStore(cfg, JobManager(cfg)), ItemStore(cfg, index, monsters))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def rows(self, d: dict) -> dict:
        return {(r["sys"], r["key"]): r for r in d["rows"]}

    def test_overview(self) -> None:
        o = self.s.overview()
        have = set(self.rows(o["now"]))
        for t in o["tables"]:
            if t["key"] != "sets":  # an effect, nothing to wait for
                self.assertEqual([r["key"] for r in t["rows"] if (t["key"], r["key"]) not in have], [], t["key"])
        self.assertEqual({k.split(":")[0] for k in o["fields"]}, set(FILES) - {"chase_pity"})
        self.assertEqual({t["key"] for t in o["tables"]} - {"sets"}, {s for s, _ in have})
        self.assertTrue(o["recipes"] and o["cards"])
        r = next(r for r in o["recipes"] if r["materials"])
        self.assertEqual(r["loop"], r["worth"] > 0 and r["sale"] > r["worth"] + r["cost"])

    def test_the_games_own_numbers(self) -> None:
        got = self.rows(self.s.play({"level": 800})["now"])
        trophies = subprocess.run([sys.executable, "-I", "server/tools/trophies_model.py"], cwd=REPO_DIR, capture_output=True, text=True, timeout=60).stdout
        kills = [float(q.split()[2]) for q in trophies.splitlines() if re.match(r"\d", q)]
        self.assertEqual([got["trophies", f"grade{i}"]["boss"] for i in (1, 2, 3)], kills)
        forge = subprocess.run([sys.executable, "-I", "server/tools/rarityforge_model.py"], cwd=REPO_DIR, capture_output=True, text=True, timeout=60).stdout
        self.assertAlmostEqual(got["rarityforge", "step5"]["tries"], float(re.search(r"([\d.]+) tries on average", forge).group(1)), places=2)
        album = subprocess.run([sys.executable, "-I", "server/tools/soulalbum_model.py"], cwd=REPO_DIR, capture_output=True, text=True, timeout=60).stdout
        for key, kps in re.findall(r"^(harmless|easy|medium|hard|challenging|deadly)\s+\d+\s+([\d.]+)", album, re.M):
            self.assertEqual(got["album", key]["kills"], float(kps))

    def test_both_interpreters(self) -> None:
        said = []
        for lua in ("luajit", "lua5.3"):
            if not testskip.which(lua, part="the count of crafting in " + lua):
                return
            r = subprocess.run([lua, str(FORGE_DIR / "crafts.lua"), str(FORGE_DIR), "-", "500"], cwd=REPO_DIR / "server", capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            said.append(json.loads(r.stdout))
        self.assertEqual(said[0], said[1])

    def test_change(self) -> None:
        body = {"level": 500, "set": SET}
        out = self.s.play(body)
        was, now = self.rows(out["was"]), self.rows(out["now"])
        self.assertLess(now["rarityforge", "step5"]["tries"], was["rarityforge", "step5"]["tries"])
        self.assertLess(now["orbs", "orb29857"]["kills"], was["orbs", "orb29857"]["kills"])
        self.assertEqual(now["orbs", "orb29856"], was["orbs", "orb29856"])
        self.assertEqual(len(out["linked"]), 2)
        diff = self.s.diff(body)
        moved = [q for q in diff["diff"].splitlines() if q.startswith("+") and not q.startswith("+++")]
        self.assertEqual(len(moved), len(SET) + 2, "each number and the two guarantees")
        before = {rel: (self.repo / rel).read_bytes() for rel in FILES.values()}
        res = self.s.save({**body, "sha": diff["sha"]})
        self.addCleanup(lambda: [(self.repo / rel).write_bytes(b) for rel, b in before.items()])
        self.assertEqual(self.s.overview()["fields"]["trophies:fuse.gold.1"]["value"], 60000)
        lua = testskip.which("luajit", "lua5.3", part="the checks of the changed files") or "lua5.3"
        checks = [[lua, f"tests/{n}_test.lua"] for n in ("rarityforge", "tree_jewels", "trophies", "chase_pity", "craftcube", "soulalbum", "cards")] + [[lua, "tools/chase_pity_model.lua", "--check"]]
        with ThreadPoolExecutor(4) as pool:
            for c, r in zip(checks, pool.map(lambda c: subprocess.run(c, cwd=self.repo / "server", capture_output=True, text=True, timeout=110), checks)):
                self.assertEqual(r.returncode, 0, f"{c}\n{r.stdout[-1500:]}{r.stderr[-500:]}")
        self.s.restore(res["undo_entry"])
        self.assertEqual({rel: (self.repo / rel).read_bytes() for rel in FILES.values()}, before)

    def test_refusals(self) -> None:
        for sets, word in (({"rarityforge:divine.chance": 2}, "de 0.001 a 1"), ({"trophies:fuse.copies": 2.5}, "inteiro"), ({"rarityforge:enabled": 1}, "não está na página"), ({"rarityforge:steps.1.gold": 40000}, "custa mais ouro"),
                           ({"chaos_craftlayer:essences.tiers.1.maxLevel": 500}, "sem buraco"), ({"trophies:drop.chance": "1"}, "de 0.001 a 1")):
            with self.assertRaisesRegex(PlanError, word):
                self.s.diff({"set": sets})
        with self.assertRaisesRegex(PlanError, "Nada mudou"):
            self.s.diff({"set": {"trophies:fuse.copies": 3}})
        with self.assertRaisesRegex(PlanError, "8 a 2500"):
            self.s.play({"level": 3})


if __name__ == "__main__":
    unittest.main()
