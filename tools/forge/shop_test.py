#!/usr/bin/env python3
"""python3 -I tools/forge/shop_test.py : store and pass of the Forge (O1160) on a copy of the server: the same store in LuaJIT and Lua 5.3, every price
found at its place, a change moves only its line, the server's store rules answer, the list a tool makes keeps the owner's price in the tool,
sales, rotation and shelf, refusals, the server's store tests on the changed files, save and undo. Needs luajit or lua5.3."""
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
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.shop_store import CONFIG, LOOKS, LOOKS_TOOL, PACT, ShopStore  # noqa: E402

SALE = {"categories": ["Mounts"], "pct": 25, "from": "2020-01-01 00:00", "to": "2099-01-05 06:00", "tag": "Winter sale"}


class ShopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        testskip.which("luajit", "lua5.3", part="the store")
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__", "*.png", "*.jpg"))
        for p in REPO_DIR.iterdir():
            if p.name not in (".git", "server"):
                (cls.repo / p.name).symlink_to(p)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cls.s = ShopStore(cfg, ConfigsStore(cfg, JobManager(cfg)))
        cls.o = cls.s.overview()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def offer(self, shop: dict, key: str) -> dict:
        return next(o for o in shop["offers"] if o["key"] == key)

    def test_overview(self) -> None:
        o = self.o
        self.assertEqual(o["rules"], [], "the store as it is keeps the server's rules")
        lost = [q["key"] for q in o["shop"]["offers"] if q["key"] not in o["places"]]
        self.assertEqual([k for k in lost if not re.match(r"bundle:|item:", k)], [], "a price whose place is not known")
        for q in o["shop"]["offers"]:
            if q["key"] in o["places"]:
                self.assertEqual(o["places"][q["key"]]["value"], q["cost"], q["key"])
        self.assertEqual([len(w["items"]) for w in o["shop"]["weeks"]], [o["front"]["count"]] * 8)
        self.assertEqual(self.offer(o["shop"], "mount:141")["look"], {"kind": "mount", "id": 2999})
        self.assertGreater(sum(1 for q in o["shop"]["offers"] if q.get("look")), 400)

    def test_both_interpreters(self) -> None:
        said = []
        for lua in ("luajit", "lua5.3"):
            if not testskip.which(lua, part="the store in " + lua):
                return
            r = subprocess.run([lua, str(FORGE_DIR / "shop.lua"), str(FORGE_DIR), "-", "3"], cwd=REPO_DIR / "server", capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            said.append(json.loads(r.stdout))
        self.assertEqual(said[0], said[1])

    def test_change(self) -> None:
        front = {"count": 6, "pct": 15, "sales": [SALE], "new": [], "retired": self.o["front"]["retired"] + ["wings:12"], "pool": [k for k in self.o["front"]["pool"] if k != "wings:9"] + ["wings:3"]}
        body = {"prices": {"outfit:1299": 700, "wings:9": 310, "unlock:cosmetic_foot_ember": 210}, "front": front}
        out = self.s.play(body)
        self.assertEqual(out["rules"], [])
        horse = self.offer(out["shop"], "mount:141")
        self.assertEqual((horse["was"], horse["price"], horse["tags"]), (690, 517, ["Winter sale -25%"]))
        self.assertEqual(self.offer(self.s.play({"prices": {"item:7590x100": 16}})["shop"], "item:7590x500")["cost"], 72)
        self.assertNotIn("wings:12", [q["key"] for q in out["shop"]["offers"]])
        self.assertEqual(len(out["shop"]["weeks"][0]["items"]), 6)
        diff = self.s.diff(body)
        before = {rel: (self.repo / rel).read_bytes() for rel in (CONFIG, LOOKS, LOOKS_TOOL, PACT, "server/data/scripts/chaos/cosmetics_config.lua")}
        self.addCleanup(lambda: [(self.repo / rel).write_bytes(b) for rel, b in before.items()])
        res = self.s.save({**body, "sha": diff["sha"]})
        self.assertEqual(sorted(res["files"]), sorted(before))
        self.assertIn("'outfit:1299': 700", (self.repo / LOOKS_TOOL).read_text(encoding="utf-8"))
        compile((self.repo / LOOKS_TOOL).read_text(encoding="utf-8"), "tool", "exec")
        self.assertEqual({k: self.s.overview()["front"][k] for k in ("count", "pct", "sales", "new")}, {k: front[k] for k in ("count", "pct", "sales", "new")})
        lua = testskip.which("luajit", "lua5.3", part="the checks of the changed files") or "lua5.3"
        checks = [[lua, f"tests/{n}_test.lua"] for n in ("shop", "shop_retired", "shop_looks", "shop_icons", "shop_tree", "store_model", "cosmetics", "pact")] + [[lua, "tools/store_model.lua", "--check"]]
        with ThreadPoolExecutor(4) as pool:
            for c, r in zip(checks, pool.map(lambda c: subprocess.run(c, cwd=self.repo / "server", capture_output=True, text=True, timeout=110), checks)):
                self.assertEqual(r.returncode, 0, f"{c}\n{r.stdout[-1500:]}{r.stderr[-500:]}")
        self.s.restore(res["undo_entry"])
        self.assertEqual({rel: (self.repo / rel).read_bytes() for rel in before}, before)

    def test_the_rules_speak(self) -> None:
        said = self.s.play({"prices": {"service:pact:30": 310}})["rules"]
        self.assertTrue(any("Pacto Completo (180 days)" in q for q in said), said)
        out = self.s.play({"prices": {"unlock:cosmetic_foot_ember": 260}})
        self.assertEqual((out["rules"], len(out["linked"])), ([], 1), "the Marks go along")
        text = (self.repo / CONFIG).read_text(encoding="utf-8")
        power = text.replace('{kind = "item", id = 2365, count = 1, cost = 50, name = "Backpack of Holding"', '{kind = "item", id = 28095, count = 1, cost = 50, name = "Backpack of Holding"')
        self.assertNotEqual(text, power)
        self.assertTrue(any("experience" in q for q in self.s.rules({CONFIG: power})), "power for coins is named")

    def test_refusals(self) -> None:
        for body, word in (({"prices": {"wings:9": 0}}, "1 a 20.000"), ({"prices": {"wings:9": 1.5}}, "sem centavos"), ({"prices": {"wings:30": 200}}, "não se muda por aqui"), ({"prices": {"nada": 200}}, "não se muda por aqui"),
                           ({"front": {"count": 40}}, "0 a 12"), ({"front": {"pct": 95}}, "1 a 90"), ({"front": {"sales": [{**SALE, "pct": 100}]}}, "1 a 90"), ({"front": {"sales": [{**SALE, "to": "2019-01-01 00:00"}]}}, "antes de começar"),
                           ({"front": {"sales": [{**SALE, "from": "2020-13-01 00:00"}]}}, "Uma data"), ({"front": {"sales": [{**SALE, "categories": ["Nada"]}]}}, "não existe"), ({"front": {"sales": [{**SALE, "tag": 'x"'}]}}, "2 a 24 letras"),
                           ({"front": {"sales": [{"pct": 10}]}}, "Escolha o que entra"), ({"front": {"pool": ["wings:9999"]}}, "não existe"), ({"front": {"sales": [{**SALE, "x": 1}]}}, "não foram entendidas"), ({"front": {"pct": 10}}, "Nada mudou")):
            with self.assertRaisesRegex(PlanError, word):
                self.s.diff(body)
        self.assertEqual(self.s.wear()["anchor"][3589], (2, 2))


if __name__ == "__main__":
    unittest.main()
