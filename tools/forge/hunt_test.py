#!/usr/bin/env python3
"""python3 -I tools/forge/hunt_test.py : a whole hunt in one go (O1086) on a copy of server/: zone, loot and tale in one plan, the server's
own test on the result, an old zone, an edit, the tale taken out, what is refused, save and undo. Needs numpy and luajit."""
from __future__ import annotations

import copy
import re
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

from core import closed_lists, hunt_store as hs  # noqa: E402
from core.campaign_store import WORLD, CampaignStore, acts_of  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.lootplan_store import NOTE, PRICES, REL as LOOT, LootPlanStore  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.place_names import LUA, TABLE  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402

BODY = {
    "zone": {"act": "confins2", "name": "Brejo das Vozes", "en": "Mire of Voices", "level": [895, 955], "biome": "swamp", "size": [176, 140], "monsters": ["Acid Hydra", "Blight Bloom"]},
    "chance": 1000, "each": 1,
    "quest": {"name": {"pt": "As vozes do brejo", "en": "The Voices of the Mire"}, "story": {"pt": "O brejo chama pelo nome.", "en": "The mire calls by name."}, "outro": {"pt": "O brejo calou.", "en": "The mire is quiet."},
              "faction": "circle", "count": 70, "lord": "Old Mirethroat", "lordOf": "Acid Hydra", "xpLevels": 0.35, "gold": 1500000, "rep": 1200},
}


class HuntTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__"))
        (cls.repo / "tools").mkdir()
        for name in ("tools/map", "tools/ci", "client"):
            (cls.repo / name).symlink_to(REPO_DIR / name)
        for rel, name in ((LOOT, "rows"), (hs.REL, "hunts")):  # from nothing, whatever the game has today
            p = cls.repo / rel
            text = p.read_text(encoding="utf-8")
            p.write_text(re.sub(r"\bused = \d+", "used = 39", text[: text.index(f"\t{name} = {{\n") + len(f"\t{name} = {{\n")] + "\t}\n}\n"), encoding="utf-8")
        rules = cls.repo / PRICES
        rules.write_text("".join(q for q in rules.read_text(encoding="utf-8").splitlines(True) if NOTE not in q), encoding="utf-8")
        subprocess.run([sys.executable, "-I", "tools/gen_item_prices.py"], cwd=cls.repo / "server", check=True, capture_output=True)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        jobs, index = JobManager(), ItemsIndex(cls.repo)
        monsters = MonsterStore(cfg, index, OwnershipMap(cls.repo), closed_lists.load_closed_lists(cls.repo))
        configs = ConfigsStore(cfg, jobs)
        loot = LootPlanStore(cfg, configs, monsters, lambda: [])
        cls.store = hs.HuntStore(cfg, configs, CampaignStore(cfg, configs, jobs, lambda: list(loot.targets().values())), loot)
        cls.view = cls.store.overview()
        cls.seed = cls.store.act("seed", BODY)["seed"]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def body(self, **quest: object) -> dict:
        b = copy.deepcopy({**BODY, "seed": self.seed, "items": [i["id"] for i in self.view["items"][:3]]})
        b["quest"].update(quest)
        return b

    def problems(self, b: dict) -> str:
        return "\n".join(self.store.play(b)["problems"])

    def lua(self) -> str:
        run = subprocess.run([testskip.which("luajit", "lua5.3", part="the hunt tables in the game") or "lua5.3", "tests/forge_hunts_test.lua"], cwd=self.repo / "server", capture_output=True, text=True)
        return run.stdout + run.stderr

    def test_the_page_has_what_it_shows(self) -> None:
        self.assertGreater(len(self.view["items"]), 100)
        self.assertEqual(self.view["left"], 50)
        self.assertEqual(sum(1 for a in self.view["acts"] if a["post"]), 5)
        self.assertFalse(any(m["boss"] for m in self.view["monsters"]))

    def test_a_hunt_from_nothing(self) -> None:
        self.assertTrue(any("encaixe" in self.problems({**self.body(), "seed": n}) for n in range(1, 40)))  # some seed has no room
        b = self.body()
        got = self.store.play(b)
        self.assertEqual((got["problems"], got["zone"], got["fits"], got["moved"]), ([], "brejo_das_vozes", True, True))
        self.assertEqual(got["changed"], sorted([hs.REL, LOOT, PRICES, WORLD, TABLE, LUA]))
        self.assertEqual(sum(len(r["items"]) for r in got["drops"]), 3)
        self.assertEqual({r["monster"] for r in got["drops"]}, {"Acid Hydra", "Blight Bloom"})
        self.assertEqual((got["tale"]["key"], got["tale"]["slot"]), ("the_voices_of_the_mire", 40))
        before = {rel: (self.repo / rel).read_bytes() for rel in got["changed"]}
        diff = self.store.diff(b)
        entry = self.store.save({**b, "sha": diff["sha"]})["undo_entry"]
        self.assertIn("checks passed", self.lua())  # the server's own rules, against the world that was just saved
        again = self.store.config()
        self.assertEqual((again["used"], again["hunts"][0]["story"]["pt"], again["hunts"][0]["kill"]["monsters"]), (40, "O brejo chama pelo nome.", ["Acid Hydra", "Blight Bloom"]))
        run = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'server/tools'); import world_campaign as w; print(w.forge_hunts())"], cwd=self.repo, capture_output=True, text=True)
        self.assertIn("('tale.the_voices_of_the_mire.elite', 'brejo_das_vozes')", run.stdout, run.stderr)

        with self.subTest("an edit keeps its key and slot, and moves only the tale"):
            e = {"key": "the_voices_of_the_mire", "zone": {"id": "brejo_das_vozes"}, "quest": {**b["quest"], "count": 90, "name": {"pt": "As vozes", "en": "Voices"}}}
            now = self.store.play(e)
            self.assertEqual((now["problems"], now["changed"], now["tale"]["key"], now["tale"]["slot"]), ([], [hs.REL], "the_voices_of_the_mire", 40))
        with self.subTest("the tale goes, its slot is not given again"):
            drop = self.store.save({"drop": "the_voices_of_the_mire", "sha": self.store.diff({"drop": "the_voices_of_the_mire"})["sha"]})["undo_entry"]
            self.assertEqual((self.store.config()["hunts"], self.store.config()["used"]), ([], 40))
            self.assertIn("checks passed", self.lua())
            old = {"zone": {"id": "brejo_das_vozes"}, "quest": b["quest"]}
            self.assertEqual(self.store.play(old)["tale"]["slot"], 41)
            self.store.restore(drop)
        self.store.restore(entry)
        self.assertEqual({rel: (self.repo / rel).read_bytes() for rel in before}, before)

    def test_a_zone_that_stands(self) -> None:
        got = self.store.play({"zone": {"id": "brejo_das_presas"}, "quest": {**BODY["quest"], "lordOf": None, "kill": None}})
        self.assertEqual((got["problems"], got["changed"], got["moved"]), ([], [hs.REL], False))
        self.assertEqual(got["tale"]["level"], 895)
        story = acts_of(self.store.campaign.spec())[1]["zones"][0]["id"]  # its monsters are the generator's choice
        got = self.store.play({"zone": {"id": story}, "quest": {**BODY["quest"], "lordOf": None, "gold": 5000, "xpLevels": 0.5, "rep": 100}})
        self.assertEqual(got["problems"], [])

    def test_what_is_refused(self) -> None:
        for word, quest in {"ouro da missão passa": {"gold": 9_000_000}, "até 0,": {"xpLevels": 3}, "reputação passa": {"rep": 90000}, "de 10 a 200": {"count": 3}, "nome só dele": {"lord": "Acid Hydra"}, "facção": {"faction": "x"},
                            "falta o texto em inglês": {"story": {"pt": "Só um lado."}}, "dentro da faixa": {"level": 500}, "não vive nesta zona": {"kill": ["Rat"]}, "monstro da zona": {"lordOf": "Rat"}}.items():
            with self.subTest(word):
                self.assertIn(word, self.problems(self.body(**quest)))
        for word, zone in {"capítulo": {"act": "nowhere"}, "nome à zona": {"name": "a"}, "precisa subir": {"level": [90, 20]}, "tamanho": {"size": [5, 5]}, "tema": {"biome": "moon"}, "monstros": {"monsters": []}, "não está": {"id": "nowhere"}}.items():
            with self.subTest(word), self.assertRaisesRegex(PlanError, word):
                b = self.body()
                b["zone"].update(zone)
                self.store.play(b)
        b = self.body()
        b["zone"].pop("en")
        self.assertIn("Brejo das Vozes está sem nome em inglês", self.problems(b))
        with self.assertRaisesRegex(PlanError, "não existe mais"):
            self.store.play({**self.body(), "key": "gone"})


if __name__ == "__main__":
    unittest.main()
