#!/usr/bin/env python3
"""python3 -I tools/forge/lootplan_test.py : loot in bulk (O1084) on a copy of the files it writes: the items on offer, how they are handed out
(level, theme, limits), the prices from the gold of an hour, refusals, save and undo, the price table made again and the server's own tests on
the result. Needs luajit or lua5.3."""
from __future__ import annotations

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
import testskip  # noqa: E402
from core import closed_lists, lootplan_store as lp  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.health_store import HealthStore  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402


class LootPlanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__"))
        for p in REPO_DIR.iterdir():
            if p.name not in ("server", ".git"):
                (cls.repo / p.name).symlink_to(p)
        # the tests hand the loot out from nothing, whatever the game hands out today
        cfg_file, rules = cls.repo / lp.REL, cls.repo / lp.PRICES
        text = cfg_file.read_text(encoding="utf-8")
        cfg_file.write_text(text[: text.index("\trows = {\n") + len("\trows = {\n")] + "\t}\n}\n", encoding="utf-8")
        rules.write_text("".join(q for q in rules.read_text(encoding="utf-8").splitlines(True) if lp.NOTE not in q), encoding="utf-8")
        subprocess.run([sys.executable, "-I", "tools/gen_item_prices.py"], cwd=cls.repo / "server", check=True, capture_output=True)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cfg.resolved_base_dir = lambda: None  # type: ignore[method-assign]
        index = ItemsIndex(cls.repo, None)
        monsters = MonsterStore(cfg, index, OwnershipMap(cls.repo), closed_lists.load_closed_lists(cls.repo))
        health = HealthStore(cls.repo, monsters, ItemStore(cfg, index, monsters), None, None, None, None)
        cls.store = lp.LootPlanStore(cfg, ConfigsStore(cfg, JobManager()), monsters, lambda: [q[:3] for q in health.lone_gear(health._lua())])
        cls.view = cls.store.overview()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def ids(self, cat: str, n: int = 999) -> list:
        return [c["id"] for c in self.view["items"] if c["category"] == cat][:n]

    def test_offer(self) -> None:
        cats = {c["key"]: c for c in self.view["categories"]}
        self.assertEqual(cats["undead"]["count"], 50)
        staff = [c for c in self.view["items"] if c["category"] in ("staff", "armour", "potion")]
        self.assertTrue(staff and all(c["elsewhere"] for c in staff))  # their own scripts hand them out (O1103, O1104)
        self.assertGreater(len(self.view["monsters"]), 850)
        self.assertTrue(any(m["world"] for m in self.view["monsters"]))
        for c in cats:
            self.assertIn(c, lp.CATEGORY)
        fam = set(self.view["families"])
        for c, theme in lp.THEMES.items():
            self.assertLessEqual(set(theme), fam, c)

    def test_hand_out(self) -> None:
        who = {m["name"]: m for m in self.view["monsters"]}
        ids = self.ids("undead")
        r = self.store.suggest({"ids": ids, "from": 100, "to": 800, "each": 2, "chance": 800})
        self.assertEqual((r["problems"], r["left"]), ([], []))
        takers: dict = {}
        for q in r["rows"]:
            m = who[q["monster"]]
            self.assertTrue(100 <= m["level"] <= 800 and not m["boss"] and m["family"] in lp.THEMES["undead"], m)
            for i, chance, n in q["items"]:
                takers.setdefault(i, []).append(m["level"])
                self.assertEqual((chance, n), (800, 1))
        self.assertEqual({len(v) for v in takers.values()}, {2})
        self.assertLess(max(takers[ids[0]]), min(takers[ids[-1]]))  # spread by level
        self.assertTrue(all(0 < s["share"] <= self.view["maxShare"] for s in r["sums"].values()))
        same = self.store.suggest({"ids": ids, "from": 100, "to": 800, "each": 2, "chance": 800})
        self.assertEqual(same["rows"], r["rows"])
        club = self.ids("mace", 6)
        g = self.store.suggest({"ids": club, "each": 1})
        lv = {c["id"]: c["level"] for c in self.view["items"]}
        for q in g["rows"]:
            for i, _, _ in q["items"]:
                self.assertTrue(lv[i] * 0.75 <= who[q["monster"]]["level"] <= lv[i] * 1.5 + 20)
        lone = self.ids(lp.LONE)
        dear = self.store.suggest({"ids": lone, "each": 1, "share": 0.5})
        self.assertEqual(dear["problems"], [])
        self.assertTrue(any(it[1] < 1000 for q in dear["rows"] for it in q["items"]))  # it has a price: the chance gives way
        boss = self.store.suggest({"ids": ids[:3], "from": 100, "to": 2500, "bosses": True, "families": ["undead", "demon"], "world": True})
        self.assertTrue(all(who[q["monster"]]["world"] for q in boss["rows"]))
        full = self.store.suggest({"ids": ids, "from": 2490, "to": 2500, "each": 1})
        self.assertTrue(full["left"])
        self.assertTrue(all(len(q["items"]) <= self.view["maxItems"] for q in full["rows"]))

    def test_refusals(self) -> None:
        i = self.ids("undead")[0]
        def said(body: dict) -> str:
            try:
                return " ".join(self.store.play(body)["problems"])
            except ValueError as e:
                return str(e)
        row = lambda *it, m="Demon Skeleton": {"rows": [{"monster": m, "items": [list(it)]}]}  # noqa: E731
        name = next(m["name"] for m in self.view["monsters"] if m["level"] > 90 and not m["boss"])
        self.assertIn("Monstro desconhecido", said(row(i, 1000, m="Nobody At All")))
        self.assertIn("não é desta lista", said(row(2160, 1000, m=name)))
        self.assertIn("chance", said(row(i, 5, m=name)))
        self.assertIn("passaria do limite", said({**row(i, 50000, m=name), "prices": {str(i): 90000}}))
        self.assertIn("inteiro", said(row(i, 1.5, m=name)))
        self.assertIn("sem dados", said({"rows": "x"}))
        self.assertIn("preço vai", said({**row(i, 1000, m=name), "prices": {str(i): -4}}))
        with self.assertRaisesRegex(ValueError, "Nada mudou"):
            self.store.diff({"rows": []})
        for bad in ({"ids": []}, {"ids": [i], "from": 50, "to": 10}, {"ids": [i], "each": 90}):
            with self.assertRaises(ValueError):
                self.store.suggest(bad)

    def test_save(self) -> None:
        cfg, rules = self.repo / lp.REL, self.repo / lp.PRICES
        before = cfg.read_bytes(), rules.read_bytes()
        ids = self.ids("undead", 8) + self.ids("mace", 4)
        got = self.store.suggest({"ids": ids, "from": 60, "to": 1200, "each": 2})
        self.assertEqual(got["problems"], [])
        body = {"rows": got["rows"], "prices": {str(k): v for k, v in got["prices"].items()}}
        diff = self.store.diff(body)
        self.assertIn("forge_loot_config.lua", diff["diff"])
        with self.assertRaisesRegex(ValueError, "mudaram"):
            self.store.save({**body, "sha": "x"})
        res = self.store.save({**body, "sha": diff["sha"]})
        self.assertEqual(res["files"], sorted([lp.REL, lp.PRICES]))
        text = rules.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(before[1].decode("utf-8").rstrip("\n")))
        self.assertEqual(text.count(lp.NOTE), len(ids))
        server = self.repo / "server"
        subprocess.run([sys.executable, "-I", "tools/gen_item_prices.py"], cwd=server, check=True, capture_output=True)
        subprocess.run([sys.executable, "-I", "tools/gen_item_prices.py", "--check"], cwd=server, check=True, capture_output=True)
        lua = testskip.which("luajit", "lua5.3", part="the Lua tests of the saved loot")
        for t in ("forge_loot_test.lua", "item_prices_test.lua"):
            r = subprocess.run([lua, f"tests/{t}"], cwd=server, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout[-800:] + r.stderr[-400:])
        rows = subprocess.run([lua, "tools/audit_monster_loot_rows.lua"], cwd=server, capture_output=True, text=True).stdout
        self.assertEqual(rows.count("row\tforge\t"), sum(len(r["items"]) for r in got["rows"]))
        view = self.store.overview()
        self.assertEqual({c["id"]: c["used"] for c in view["items"] if c["used"]}, {i: 2 for i in ids})
        self.assertEqual(self.store.play({"rows": view["rows"]})["changed"], [])
        # out again: the loot is empty, the prices stay for the copies players hold
        gone = {"rows": [], "sha": self.store.diff({"rows": []})["sha"]}
        self.store.save(gone)
        self.assertEqual(cfg.read_bytes(), before[0])
        self.assertIn(lp.NOTE, rules.read_text(encoding="utf-8"))
        self.store.restore(res["undo_entry"])
        self.assertEqual((cfg.read_bytes(), rules.read_bytes()), before)


if __name__ == "__main__":
    unittest.main()
