#!/usr/bin/env python3
"""python3 -I tools/forge/campaign_test.py : the campaign editor (O1085) on a copy of server/: what the world generator says of the
committed world, a zone added, another seed, what is refused, one zone built and audited alone, save and undo. Needs numpy and luajit."""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))

from core import campaign_store as cs  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.jobs import JobManager  # noqa: E402


class CampaignTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__"))
        (cls.repo / "tools").mkdir()
        for name in ("tools/map", "client"):  # the map audits read them
            (cls.repo / name).symlink_to(REPO_DIR / name)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cls.jobs = JobManager()
        cls.store = cs.CampaignStore(cfg, ConfigsStore(cfg, cls.jobs), cls.jobs, lambda: [{"name": "Talath", "level": 1000, "boss": True, "look": 1, "family": ""}])
        cls.store.out.mkdir(parents=True)
        cls.view = cls.store.overview()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def setUp(self) -> None:
        self.spec = copy.deepcopy(self.view["spec"])

    def act(self, key: str) -> dict:
        return next(a for a in cs.acts_of(self.spec) if a["id"] == key)

    def problems(self) -> str:
        return "\n".join(self.store.play({"spec": self.spec})["problems"])

    def test_the_world_of_today(self) -> None:
        f, got = self.view["facts"], self.store.play({"spec": self.spec})
        zones = [z for a in cs.acts_of(self.spec) for z in a["zones"]]
        self.assertEqual((f["errors"], got["problems"], got["notes"], got["changed"]), ([], [], [], False))
        self.assertEqual(set(f["zones"]), {z["id"] for z in zones})
        self.assertEqual([k for k, z in f["zones"].items() if z["bad"]], [])
        for z in zones:
            x1, y1, x2, y2 = f["boxes"][z["id"]]["box"]
            self.assertEqual([x2 - x1 + 1, y2 - y1 + 1], z["size"])
            self.assertTrue(1 <= len(f["zones"][z["id"]]["monsters"]) <= 6)
            if z.get("monsters"):
                self.assertEqual({m["name"] for m in f["zones"][z["id"]]["monsters"]}, set(z["monsters"]))
        cat = {b for z in zones for b in z["biome"]}
        self.assertLessEqual(cat, set(cs.BIOMES))
        self.assertEqual(json.loads(cs.dump(self.spec)), self.spec)
        with self.assertRaisesRegex(PlanError, "Nada mudou"):
            self.store.diff({"spec": self.spec})

    def test_a_zone_more(self) -> None:
        a = self.act("confins2")
        a["zones"].insert(-1, {"id": "brejo_das_vozes", "name": "Brejo das Vozes", "level": [895, 955], "biome": ["swamp"], "size": [176, 140], "minutes": 45, "monsters": ["Acid Hydra", "Blight Bloom"]})
        said = ""
        for self.spec["seed"] in range(1, 40):  # some seed has no room for it
            said = self.problems()
            if "encaixe" in said:
                break
        self.assertIn("Brejo das Vozes está sem nome em inglês", said)
        self.assertIn("encaixe", said)
        self.assertNotIn("ermo_da_bigorna", said)
        self.spec["seed"] = self.store.act("seed", {"spec": self.spec})["seed"]
        body = {"spec": self.spec, "en": {"Brejo das Vozes": "Mire of Voices"}}
        got = self.store.play(body)
        self.assertEqual(got["problems"], [])
        self.assertEqual(len(got["notes"]), 2)
        self.assertIn("brejo_das_vozes", got["facts"]["zones"])
        diff = self.store.diff(body)
        self.assertIn("Brejo das Vozes,Mire of Voices,set in the Forge", diff["diff"])
        before = (self.repo / cs.WORLD).read_bytes()
        with self.assertRaisesRegex(PlanError, "mudaram"):
            self.store.save({**body, "sha": "x"})
        entry = self.store.save({**body, "sha": diff["sha"]})["undo_entry"]
        run = subprocess.run([sys.executable, "-I", str(self.repo / "server/tools/gen_place_names.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout)  # the rule CI holds every place to
        self.assertEqual(self.store.spec(), self.spec)
        self.store.restore(entry)
        self.assertEqual((self.repo / cs.WORLD).read_bytes(), before)

    def test_english_names(self) -> None:
        def said(en: dict) -> str:
            return "\n".join(self.store.play({"spec": self.spec, "en": en})["problems"])
        self.assertEqual(said({"A Ferida": "The Gash"}), "")
        self.assertIn("mesmo nome em inglês", said({"A Ferida": "Act I"}))
        self.assertIn("não leva aspas", said({"A Ferida": 'The "Wound"'}))
        self.assertIn("nome de outro lugar", said({"A Ferida": "Wound of Ato I"}))
        got = self.store.diff({"spec": self.spec, "en": {"A Ferida": "The Gash"}})["diff"]
        self.assertIn("+A Ferida,The Gash,set in the Forge", got)
        self.assertNotIn("campaign_world.json", got)
        self.act("ato1")["zones"][0]["name"] = "Vilas Queimadas"  # a new name asks for a new English one, the old row goes
        self.assertIn("Vilas Queimadas está sem nome em inglês", said({}))
        self.assertEqual(said({"Vilas Queimadas": "Burnt Villages"}), "")

    def test_what_is_refused(self) -> None:
        def told(change) -> str:
            self.spec = copy.deepcopy(self.view["spec"])
            change()
            return self.problems()
        self.assertIn("nível 400, o nível do chefe Caelith", told(lambda: self.act("ato6")["zones"][-1]["level"].__setitem__(1, 399)))
        self.assertIn("Grael ficou sem zona", told(lambda: self.act("ato1")["zones"].pop()))
        self.assertIn("só a última zona", told(lambda: self.act("ato1")["zones"][0].__setitem__("boss", "Talath")))
        self.assertIn("não mudam de lugar", told(lambda: self.spec["campaign"]["continents"][0]["acts"].reverse()))
        self.assertIn("precisa subir", told(lambda: self.act("ato1")["zones"][0].__setitem__("level", [40, 20])))
        self.assertIn("O monstro Nobody Here não existe", told(lambda: self.act("confins1")["zones"][0]["monsters"].append("Nobody Here")))
        self.assertIn("precisa de um chefe", told(lambda: self.act("confins1")["zones"][-1].pop("boss")))
        self.assertIn("Duas zonas se chamam", told(lambda: self.act("ato1")["zones"][0].__setitem__("name", "Vilas Dizimadas")))
        for bad in ({}, {"spec": {"campaign": {}, "seed": 1}}, {"spec": {"seed": 1}}):
            with self.assertRaises(PlanError):
                self.store.play(bad)
        self.spec = copy.deepcopy(self.view["spec"])
        self.act("ato1")["zones"][0]["level"] = [40, 60]
        got = self.store.play({"spec": self.spec})
        self.assertEqual(got["problems"], [])  # it can be saved, the page says what the audit will not take
        self.assertEqual([b["kind"] for b in got["facts"]["zones"]["campos_de_varn"]["bad"]], ["band"])
        self.assertTrue(any("do nível 16 ao " in n for n in got["notes"]))

    def test_only_the_campaign_is_taken(self) -> None:
        self.spec["client_pair"], self.spec["origin"] = 1, [0, 0]
        self.assertFalse(self.store.play({"spec": self.spec})["changed"])

    def test_one_zone_alone(self) -> None:
        job = self.store.act("zones", {"spec": self.spec, "ids": ["poco_de_brenmoor", "nowhere"]})
        end = time.time() + 120
        while self.jobs.get(job["id"])["status"] in ("running", "pending") and time.time() < end:
            time.sleep(0.2)
        done = self.jobs.get(job["id"])
        self.assertEqual(done["status"], "passed", done["output"])
        [z] = done["result"]["zones"]
        self.assertEqual((z["zone"], z["told"], z["boss"], len(z["pictures"])), ("poco_de_brenmoor", [], "The Well Ghoul", 2))
        self.assertGreater(z["walkable"], 1500)
        rows = "".join("".join(p["rows"]) for p in z["pictures"])
        self.assertEqual(rows.count("B"), 1)
        self.assertGreater(rows.count("m"), 20)
        with self.assertRaisesRegex(PlanError, "Escolha uma zona"):
            self.store.act("zones", {"spec": self.spec, "ids": ["nowhere"]})

    def test_words_of_a_failure(self) -> None:
        row = {"failures": ["hunt: sparse (2.0 a 100 tiles, 10 monsters)", "step: danger from the zone before (median 1 -> 9)", "onehit: X takes 80% of a Mystic"], "monsters_per_copy": 10, "per100": 2.0, "onehit": 0.8}
        self.assertEqual(cs.CampaignStore.tell(row)[0], "Monstros: poucos monstros. São 10 monstros, 2,0 a cada 100 casas.")
        self.assertIn("80%", cs.CampaignStore.tell(row)[2])


if __name__ == "__main__":
    unittest.main()
