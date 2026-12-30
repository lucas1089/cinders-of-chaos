#!/usr/bin/env python3
"""The economy simulator of the Forge (O1153): the weeks on made-up curves, then the server's own models on this repository against its
last commit, what-ifs and refusals. Needs luajit or lua5.3 and git. python3 -I tools/forge/economy_test.py"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "ci")]
import testskip  # noqa: E402
from core import economy_store as E  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402

FLAT = {"hunt": [(8.0, 1000.0), (2500.0, 1000.0)], "cfg": [(8.0, 1000.0)], "hours": [i * 1.0 for i in range(2493)], "tax": [5.0, 1.0], "limit": 1.5, "faucets": []}
CROWD = {k: v[2] for k, v in E.CROWD.items()}


class Players:
    data = None

    def newest(self):
        return self.data


class Economy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        items = ItemsIndex(REPO)
        cls.players = Players()
        cls.s = E.EconomyStore(REPO, items, cls.players)
        cls.s.dir = Path(cls.tmp.name) / "economy"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def sim(self, f=FLAT, was=FLAT, **crowd):
        return self.s.simulate(f, was, {**CROWD, "players": 10, "fresh": 0, "leave": 0, "hours": 10, "busy": 100, "supplies": 0, "services": 0, "trade": 0, "weeks": 4, **crowd})

    def test_weeks(self):
        w = self.sim()["weeks"]
        self.assertEqual([q["held"] for q in w], [100000, 200000, 300000, 400000])
        self.assertEqual((w[3]["each"], w[3]["hours"], w[3]["level"], w[3]["crowd"]), (40000, 40.0, 48, 10))
        self.assertEqual(self.sim(supplies=20, services=30)["end"]["held"], 200000)
        self.assertEqual(self.sim(trade=50)["end"]["spent"], 3000, "6% of the half that is sold")
        w = self.sim(leave=50, fresh=10)["weeks"]
        self.assertEqual([q["crowd"] for q in w], [10, 15, 18, 19])
        rich = {**FLAT, "hunt": [(8.0, 2000.0), (2500.0, 2000.0)]}
        self.assertEqual(self.sim(rich, supplies=50)["end"]["held"], 600000, "prices are in gold: twice the loot, the same spending")
        self.assertEqual(self.sim({**rich, "cfg": [(8.0, 2000.0)]}, services=50)["end"]["held"], 400000, "services follow the curve their prices are sized by")
        poor = {**FLAT, "hunt": [(8.0, 100.0), (2500.0, 100.0)]}
        self.assertEqual(self.sim(poor, supplies=50)["end"]["held"], 0, "nobody spends what they do not have")
        runs = {**FLAT, "faucets": [{"group": "rift", "level": 8.0, "own": 500.0, "kills": 1.0, "name": "Rift, solo"}, {"group": "event", "level": 8.0, "own": 9e9, "kills": 1.0, "name": "Gift"}]}
        self.assertEqual(self.sim(runs, content=50)["end"]["held"], 500000)

    def test_models(self):
        lua = testskip.which("luajit", "lua5.3", part="the gold models of the server") or "luajit"
        same = self.s.run({})
        self.assertEqual(len(same["weeks"][0]), 12)
        view = self.s.overview()
        self.assertGreater(len(view["items"]), 500)
        self.assertGreater(len(view["monsters"]), 200)
        self.assertIsNone(view["measured"])
        out = subprocess.run([lua, "tools/loot_model.lua", "--income", "--table-prices"], cwd=REPO / "server", capture_output=True, text=True).stdout
        for q in same["levels"]:  # the model's own figure at today's prices, plus the items the Forge gave to monsters
            row = next(t for t in out.splitlines() if t.startswith(f"| {q['level']} |"))
            sale = int(row.split("|")[9].replace(",", ""))
            self.assertTrue(sale * 0.98 <= q["now"] <= sale * 1.08, (q, sale))
        item = max(view["items"], key=lambda q: q["monsters"] * q["price"])
        for what, more in (([{"kind": "all", "to": 2}], True), ([{"kind": "price", "id": item["id"], "to": item["price"] * 5}], True), ([{"kind": "chance", "id": item["id"], "to": 0}], False),
                           ([{"kind": "loot", "name": view["monsters"][0], "to": 9}], True), ([{"kind": "content", "to": 3}], True), ([{"kind": "tax", "to": 40}], False)):
            with self.subTest(what=what):
                r = self.s.run({"what": what})
                self.assertFalse(r["same"])
                base = same["end"][1]["held"]
                (self.assertGreater if more else self.assertLess)(r["end"][1]["held"], base)
                self.assertEqual(r["end"][0], same["end"][0])
        self.assertTrue(self.s.run({"what": [{"kind": "content", "to": 5}]})["over"])
        self.assertEqual([p.name for p in self.s.dir.iterdir()], [self.s.base()[0][:16]])
        for body, word in (({"what": [{"kind": "loot", "name": "Nobody", "to": 2}]}, "monstro da lista"), ({"what": [{"kind": "loot", "name": "a\tb", "to": 2}]}, "monstro da lista"), ({"what": [{"kind": "price", "id": -1, "to": 2}]}, "item da lista"),
                           ({"what": [{"kind": "all", "to": 1e9}]}, "de 0 a 100"), ({"what": [{"kind": "x"}]}, "Não conheço"), ({"what": "x"}, "hipóteses"), ({"crowd": {"weeks": 900}}, "Semanas"), ({"crowd": {"supplies": 60, "services": 60}}, "95%")):
            with self.subTest(body=body), self.assertRaisesRegex(E.EconomyError, word):
                self.s.run(body)

    def test_measured(self):
        try:
            self.players.data = {"days": 7, "economy": [["faucet", "loot", "1-99", 8000], ["faucet", "loot", "100-299", 2000], ["sink", "supplies", "1-99", 3100], ["sink", "respec", "1-99", 9]]}
            self.assertEqual(self.s.measured(), {"supplies": 31, "days": 7})
            self.players.data = {"days": 7}
            self.assertIsNone(self.s.measured(), "a line of a server from before O1153")
        finally:
            self.players.data = None


if __name__ == "__main__":
    unittest.main()
