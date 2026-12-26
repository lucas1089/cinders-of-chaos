#!/usr/bin/env python3
"""python3 -I tools/forge/uniques_test.py : the maker of uniques (O1156) on a copy of the server: the pieces on offer, the draft from the game's own
numbers, the words and the strength, refusals, a new unique with the game's own tests on the result, a change that moves only its place, a
unique taken out, save and undo. Needs luajit or lua5.3."""
from __future__ import annotations

import copy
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
import page_run  # noqa: E402
import testskip  # noqa: E402
from core import closed_lists, uniques_store as us  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.lootplan_store import LootPlanStore  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402

HELM = {"id": 51795, "level": 300, "lines": "WP", "name": "Helm of the Quiet Siege", "article": "the", "text": "The siege ended. The helm was never told.", "textPt": "O cerco acabou. Ninguém avisou o elmo.", "tier": "boss",
        "chance": 10, "passive": {"name": "Quiet Siege", "namePt": "Cerco Calado", "family": "hitcap", "set": {"cap": 20, "healLess": 10}}}


class UniquesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        testskip.which("luajit", "lua5.3", part="the maker of uniques")
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        for d in ("server", "client/overlay/modules", "website"):  # what the save and its makers write; the rest is read
            shutil.copytree(REPO_DIR / d, cls.repo / d, ignore=shutil.ignore_patterns("target", "__pycache__", "*.png", "*.ogg", "*.mp4", "*.webp"))
        for at in ("", "client", "client/overlay"):
            for p in (REPO_DIR / at).iterdir():
                if p.name != ".git" and not (cls.repo / at / p.name).exists():
                    (cls.repo / at / p.name).symlink_to(p)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cfg.resolved_base_dir = lambda: None  # type: ignore[method-assign]
        index = ItemsIndex(cls.repo, None)
        monsters = MonsterStore(cfg, index, OwnershipMap(cls.repo), closed_lists.load_closed_lists(cls.repo))
        configs = ConfigsStore(cfg, JobManager(cfg))
        loot = LootPlanStore(cfg, configs, monsters, lambda: [])
        cls.s = us.UniquesStore(cfg, configs, ItemStore(cfg, index, monsters), loot.targets)
        cls.helm = {**HELM, **{k: v for k, v in cls.s.suggest(HELM).items() if k in ("attributes", "monsters")}}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def bad(self, **more) -> str:
        return "\n".join(self.s.plan({**copy.deepcopy(self.helm), **more})["problems"])

    def test_draft(self) -> None:
        d = self.s.overview()
        self.assertGreater(sum(1 for p in d["pieces"] if not p["used"]), 500)
        self.assertEqual(sum(1 for p in d["pieces"] if p["used"]), 69, "the pack uniques and the eight of the Slaughtering Grounds (O1177) keep their pieces")
        a = {q["key"]: q["value"] for q in self.helm["attributes"]}
        self.assertEqual(a["slotType"], "head")
        self.assertIn("magicPoints", a)
        self.assertNotIn("magicPoints", [q["key"] for q in self.s.suggest({**HELM, "lines": "W"})["attributes"]], "magic level is worth nothing to a warrior")
        self.assertGreater(int(a["armor"]), 8, "the piece grew with the level")
        self.assertTrue(self.helm["monsters"])
        p = self.s.play(self.helm)
        self.assertEqual(p["problems"], [])
        self.assertIn("Quiet Siege: ", p["en"])
        self.assertIn("Cerco Calado: ", p["pt"])
        self.assertEqual(set(p["gain"]), {"war", "tem"})
        self.assertFalse([q["key"] for q in p["numbers"] if q["over"]], "the draft is in line with the game")
        strong = copy.deepcopy(self.helm)
        next(q for q in strong["attributes"] if q["key"] == "armor")["value"] = "90"
        self.assertEqual([q["key"] for q in self.s.play(strong)["numbers"] if q["over"]], ["armor"])
        weak = self.s.judge(self.helm)
        self.assertEqual([r["class"] for r in weak["rows"]], ["Warrior", "Templar"])
        self.assertEqual(self.s.judge(strong)["verdict"], "over")
        self.assertGreater(self.s.judge(strong)["rows"][0]["life"], weak["rows"][0]["life"])

    def test_refusals(self) -> None:
        self.assertEqual(self.bad(), "")
        for more, word in (({"name": "Soulreaper"}, "Já existe um item"), ({"name": "9x"}, "O nome tem"), ({"lines": ""}, "pelo menos uma classe"), ({"text": 'He said "no".'}, "em inglês"), ({"textPt": "Nível 5 é pouco para ele."}, "em português"),
                           ({"chance": 99}, "chance"), ({"monsters": ["Nobody"]}, "Não achei"), ({"monsters": ["Rat"]}, "não é chefe"), ({"attributes": [{"key": "armor", "value": "999"}]}, "vai de"), ({"attributes": [{"key": "script", "value": "1"}]}, "não entra"),
                           ({"attributes": [{"key": "mods", "value": "physpen:21"}]}, "vai até 20"), ({"attributes": [{"key": "mods", "value": "bloodrush:5,lastbreath:20"}]}, "um poder"), ({"passive": {**HELM["passive"], "family": "wish"}}, "especial"),
                           ({"passive": {**HELM["passive"], "set": {"cap": -1}}}, "número"), ({"passive": {**HELM["passive"], "set": {"nope": 1}}}, "não tem o campo"), ({"passive": {**HELM["passive"], "set": {}}}, "fraco ou forte"), ({"passive": {**HELM["passive"], "family": "minionburst", "set": {}}}, "servos"), ({"passive": {**HELM["passive"], "name": "Ninth Furnace"}}, "Já existe um efeito")):
            self.assertIn(word, self.bad(**more), more)
        for more, word in (({"id": 49573}, "já é de outro"), ({"id": 2400}, "Escolha a peça"), ({"level": 1}, "8 a 2500")):
            with self.assertRaisesRegex(PlanError, word):
                self.s.plan({**self.helm, **more})
        sword = next(p for p in self.s.overview()["pieces"] if p["kind"] == "sword" and p["level"] > 300 and not p["used"])
        self.assertIn("a partir do nível", self.bad(id=sword["id"], lines="W"))
        self.assertIn("só acerta com", self.bad(id=sword["id"], level=2000, lines="M"))
        with self.assertRaisesRegex(PlanError, "feito aqui"):
            self.s.plan({"id": 49573, "remove": True})

    def test_save(self) -> None:
        files = (us.XML, us.DROPS, us.PASSIVES, us.WORDS)
        read = lambda: {f: (self.repo / f).read_text(encoding="utf-8") for f in files}  # noqa: E731
        before = read()
        r = self.s.save({**self.helm, "sha": self.s.diff(self.helm)["sha"]})
        first = read()
        for f in files:
            old, new = before[f].splitlines(), first[f].splitlines()
            self.assertEqual([q for q in old if q not in new], [], f + ": nothing else moved")
        for m in self.s.MAKERS:
            subprocess.run(m["cmd"], cwd=self.repo / m["cwd"], check=True, capture_output=True)
        with ThreadPoolExecutor(4) as pool:
            for c, done in pool.map(lambda c: (c, subprocess.run(c["cmd"], cwd=self.repo / c["cwd"], capture_output=True, text=True)), self.s.checks({}, {})):
                self.assertEqual(done.returncode, 0, c["label"] + "\n" + (done.stdout + done.stderr)[-1500:])
        mine = self.s.mine()
        self.assertEqual([q["name"] for q in mine], [HELM["name"]])
        with self.assertRaisesRegex(PlanError, "Nada mudou"):
            self.s.diff(mine[0])  # what the page gets back writes the same bytes
        # a second one, then the first changed: the second does not move
        ring = next(p for p in self.s.overview()["pieces"] if p["kind"] == "ring" and p["level"] > 400 and not p["used"])
        two = {**HELM, "id": ring["id"], "name": "Ring of the Last Guest", "lines": "WRMTKNP", "tier": "rare", "passive": {"name": "Last Guest", "namePt": "Último Convidado", "family": "mark", "set": {}}}
        two.update({k: v for k, v in self.s.suggest(two).items() if k in ("attributes", "monsters")})
        self.s.save({**two, "sha": self.s.diff(two)["sha"]})
        both = read()
        self.assertIn('lines = "ALL"', both[us.PASSIVES])
        more = {**mine[0], "chance": 12, "level": 320}
        diff = self.s.diff(more)["diff"]
        self.assertFalse([q for q in diff.splitlines() if q.startswith(("+", "-")) and "Last Guest" in q])
        self.s.save({**more, "sha": self.s.diff(more)["sha"]})
        self.assertEqual({q["name"]: (q["level"], q["chance"]) for q in self.s.mine()}, {HELM["name"]: (320, 12), "Ring of the Last Guest": (300, 10)})
        for i in (HELM["id"], ring["id"]):
            gone = {"id": i, "remove": True}
            last = self.s.save({**gone, "sha": self.s.diff(gone)["sha"]})
        self.assertEqual(read(), before, "both taken out: the files of before")
        self.s.restore(last["undo_entry"])
        self.assertEqual([q["name"] for q in self.s.mine()], ["Ring of the Last Guest"])
        self.assertTrue(r["files"])


class PageTest(unittest.TestCase):
    def test_a_verdict_is_of_the_numbers_shown(self) -> None:
        page_run.run(self, "judge_old_numbers")

    def test_the_comparison_gives_the_maker_back(self) -> None:
        page_run.run(self, "cancel_the_comparison")


if __name__ == "__main__":
    unittest.main()
