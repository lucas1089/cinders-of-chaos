#!/usr/bin/env python3
"""python3 -I tools/forge/season_editor_test.py : the season editor (O1090) on a copy of the server's files: a season nobody changed moves no
byte, each change moves only its own place, the rules it refuses, the draft of the next season in every theme, save, the game's own tests on
the result, undo, and the same answer in both interpreters. Needs luajit or lua5.3."""
from __future__ import annotations

import copy
import os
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
sys.path.append(str(REPO_DIR / "tools" / "ci"))
import testskip  # noqa: E402

from core import season_store as ss  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.texts_store import TextsStore  # noqa: E402


class SeasonEditorTest(unittest.TestCase):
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
        cls.store = ss.SeasonStore(cfg, ConfigsStore(cfg, JobManager()), TextsStore(cfg))
        cls.view = cls.store.overview()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def body(self) -> dict:
        return copy.deepcopy({"one": self.view["seasons"][0], "shared": self.view["shared"], "track": self.view["track"]})

    def wrong(self, body: dict) -> str:
        return " | ".join(self.store.play(body)["problems"])

    def lines(self, body: dict) -> list:
        d = self.store.diff(body)["diff"].splitlines()
        return [x for x in d if x[:1] in "+-" and x[:3] not in ("+++", "---")]

    def test_nothing_changed(self) -> None:
        self.assertEqual(self.view["problems"], [])
        got = self.store.play(self.body())
        self.assertEqual((got["problems"], got["changed"]), ([], []))
        with self.assertRaisesRegex(PlanError, "Nada mudou"):
            self.store.diff(self.body())

    def test_a_change_moves_its_place(self) -> None:
        b = self.body()
        tiers = b["one"]["pass"]["tiers"]
        tiers[2][0] = {"kind": "item", "id": ss.CRYSTAL, "count": 2}
        self.assertEqual(len(self.lines(b)), 2)
        b = self.body()
        b["one"]["powers"][0]["bonus"] = 7
        rows = self.lines(b)
        self.assertEqual(len(rows), 2)
        self.assertIn("7% more damage", rows[1])
        self.assertIn("7% a mais de dano", rows[1])
        for mult, en, pt in ((1.15, "gain 15% more", "ganham 15% a mais de experiência dos monstros."), (1.125, "gain 12.5% more", "ganham 12,5% a mais de experiência dos monstros.")):
            b = self.body()  # 1.15 * 100 is not a whole number for the computer
            b["one"]["season"]["modifier"]["expMult"] = mult
            rows = " ".join(self.lines(b))
            self.assertIn(en, rows)
            self.assertIn(pt, rows)
        b = self.body()  # a season that lasts longer
        b["one"]["season"]["lengthDays"] = 98
        self.assertIn("LC.ymd(98)", " ".join(self.lines(b)))
        b = self.body()
        b["shared"]["coinWeekCap"] = 200
        self.assertIn("up to 200 a week", " ".join(self.lines(b)))

    def test_two_rewards_change_places(self) -> None:
        b = self.body()
        t = b["one"]["pass"]["tiers"]
        t[0], t[4] = t[4], t[0]
        rows = "\n".join(self.lines(b))
        self.assertIn('source = "pass premium 5", reward = {kind = "title", title = "Kindled"}', rows)
        self.assertEqual(self.wrong(b), "")

    def test_goals_and_marks_bring_their_words(self) -> None:
        b = self.body()
        b["shared"]["daily"][0].append({"stat": "kill", "target": 800})
        b["track"][0]["value"] = 120
        rows = "\n".join(self.lines(b))
        for want in ('key = "d_kill800"', '["Slay 800 monsters"] = "Mate 800 monstros"', 'key = "level100", stat = "level", value = 120', '["Reach level 120"] = "Chegue ao nível 120"'):
            self.assertIn(want, rows)
        b["shared"]["daily"][0].append({"stat": "kill", "target": 800})
        with self.assertRaisesRegex(PlanError, "dois desafios iguais"):
            self.store.play(b)

    def test_refused(self) -> None:
        def tier(t: int, side: int, r: dict) -> dict:
            b = self.body()
            b["one"]["pass"]["tiers"][t][side] = r
            return b
        self.assertIn("devolve 604 moedas", self.wrong(tier(1, 1, {"kind": "coins", "amount": 9})))
        self.assertIn("só tem cosméticos", self.wrong(tier(1, 1, {"kind": "item", "id": ss.PLATINUM, "count": 5})))
        self.assertIn("aparece nos níveis", self.wrong(tier(4, 1, {"kind": "title", "title": "Kindled", "color": "#ffffff"})))
        self.assertIn("já é prêmio de outro lugar", self.wrong(tier(4, 1, {"kind": "title", "title": self.view["taken"][0], "color": "#ffffff"})))
        b = self.body()  # a reward another file ties to its tier
        t = b["one"]["pass"]["tiers"]
        t[9][0], t[10][0] = t[10][0], t[9][0]
        self.assertIn("cosmetics_config.lua", self.wrong(b))
        for r in ({"kind": "title", "title": 'x"}, os.exit()', "color": "#ffffff"}, {"kind": "title", "title": "Fine", "color": "red"}, {"kind": "item", "id": 2400, "count": 1}, {"kind": "exp"}, {"kind": "coins", "amount": True}):
            with self.assertRaises(PlanError):
                self.store.play(tier(3, 0, r))
        b = self.body()
        b["one"]["powers"][0].update(target="physical")
        self.assertIn("já é usado", self.wrong(b))
        b["one"]["powers"][0].update(target="ice", bonus=12)
        self.assertIn("vai até 10%", self.wrong(b))
        b = self.body()
        b["one"]["id"] = 7
        with self.assertRaisesRegex(PlanError, "logo depois"):
            self.store.play(b)

    def test_gain(self) -> None:
        rows = self.store.gain({"powers": self.view["seasons"][0]["powers"]})["rows"]
        self.assertEqual(len(rows), 42)
        self.assertLessEqual(max(r["gain"] for r in rows), self.view["classCap"])
        self.assertEqual({r["gain"] for r in self.store.gain({"powers": []})["rows"]}, {0.0})

    def test_every_theme_drafts_a_season(self) -> None:
        titles = [t for theme in ss.THEMES.values() for t in theme["titles"]]
        self.assertEqual(len(titles), len(set(titles)))
        for key in ss.THEMES:
            one = self.store.next({"theme": key})
            got = self.store.play({**self.body(), "one": one})
            self.assertEqual(got["problems"], [], key)
            self.assertEqual(one["id"], 2)

    def test_both_interpreters(self) -> None:
        texts = "\n--NEXT--\n".join((REPO_DIR / p).read_text(encoding="utf-8") for p in (ss.PASS, ss.SEASON, ss.POWERS)).encode("utf-8")
        have = [x for x in ("luajit", "lua5.3") if testskip.which(x, part="the season in " + x)]
        got = {subprocess.run([x, str(FORGE_DIR / "season.lua")], cwd=REPO_DIR / "server", input=texts, capture_output=True, check=True).stdout for x in have}
        self.assertEqual(len(got), 1)

    def test_save_the_next_season(self) -> None:
        body = {**self.body(), "one": self.store.next({"theme": "frost"})}
        body["one"]["powers"] = [{"key": "deep_ice", "kind": "element", "target": "ice", "bonus": 8, "name": "Deep Ice", "name_pt": "Gelo Profundo"}]
        before = {p: (self.repo / p).read_bytes() for p in (ss.PASS, ss.SEASON, ss.POWERS, ss.JOURNEY, ss.WORDS)}
        res = self.store.save({**body, "sha": self.store.diff(body)["sha"]})
        try:
            self.assertEqual(len(res["files"]), 5)
            again = self.store.overview()
            self.assertEqual([s["id"] for s in again["seasons"]], [1, 2])
            self.assertEqual(self.store.play({"one": again["seasons"][1], "shared": again["shared"], "track": again["track"]})["changed"], [])
            jobs = [c for c in self.store.checks(body, self.store.plan(self.body())) if c["kind"] != "gerado"]
            self.assertGreater(len(jobs), 15)

            def one(c: dict) -> tuple:
                r = subprocess.run(c["cmd"], cwd=self.repo / c["cwd"], capture_output=True, text=True, timeout=120)
                return c["label"], r.returncode, (r.stdout + r.stderr)[-400:]
            with ThreadPoolExecutor(max(2, min(4, os.cpu_count() or 2))) as ex:
                self.assertEqual([r for r in ex.map(one, jobs) if r[1]], [])
        finally:
            self.store.restore(res["undo_entry"])
        self.assertEqual({p: (self.repo / p).read_bytes() for p in before}, before)


if __name__ == "__main__":
    unittest.main()
