#!/usr/bin/env python3
"""python3 -I tools/forge/npcmaker_test.py : the NPC maker of the Forge (O1082) on a copy of the files it writes: a new NPC with a
conversation, a shop and a place, what a change moves, what is refused (words, prices, gold loops, Portuguese), the talk by the game's own
script, save, undo and delete, and the server's own tests on the result. Needs luajit or lua5.3."""
from __future__ import annotations

import copy
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(REPO_DIR / "tools" / "ci"))
import testskip  # noqa: E402

from core import npcmaker_store as nm  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.npcs_store import NpcStore  # noqa: E402

ROPE, GOLD = 2120, 2148
FERRY = {
    "npc": {"name": "Old Ferryman", "place": {"x": 100, "y": 200, "z": 7}, "nodes": [
        {"words": ["passage", "Passagem"], "say": "To the isle for 100 gold? {yes} or {no}.", "nodes": [
            {"words": ["yes", "sim"], "level": 50, "gold": 100, "refuse": "Not yet.", "say": "Hold on.", "does": {"act": "travel", "x": 300, "y": 300, "z": 7}},
            {"words": ["no", "não"], "say": "Another day."}]},
        {"words": ["isle", "ilha"], "say": "A cold place."}]},
    "look": {"type": 128, "head": 10, "body": 20, "legs": 30, "feet": 40, "addons": 0}, "walks": True,
    "messages": {"greet": "Ahoy, |PLAYERNAME|. A {passage}?", "farewell": "Bye, |PLAYERNAME|.", "walkaway": "Hm."},
    "buy": [{"name": "rope", "id": ROPE, "price": 500000}], "sell": [],
    "words": {"To the isle for 100 gold? {yes} or {no}.": "Para a ilha por 100 de ouro? {sim} ou {não}.", "Not yet.": "Ainda não.", "Hold on.": "Segure firme.", "Another day.": "Outro dia.", "A cold place.": "Um lugar frio.",
              "Ahoy, |PLAYERNAME|. A {passage}?": "Olá, |PLAYERNAME|. Uma {passagem}?", "Bye, |PLAYERNAME|.": "Tchau, |PLAYERNAME|.", "Hm.": "Hum."},
}


class NpcMakerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        real = ["server", "server/data", "server/data/scripts", "server/data/scripts/chaos", "server/data/npc", "server/data/npc/scripts"]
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
        cfg.resolved_base_dir = lambda: None  # type: ignore[method-assign]
        index = ItemsIndex(REPO_DIR, None)
        cls.store = nm.NpcMakerStore(cfg, NpcStore(cfg, index), index, ConfigsStore(cfg, JobManager()))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def files(self) -> dict:
        return {p.relative_to(self.repo).as_posix(): p.read_bytes() for top in ("scripts/chaos", "npc") for p in (self.repo / "server/data" / top).rglob("*") if p.is_file()}

    def save(self, body: dict) -> dict:
        return self.store.save({**body, "sha": self.store.diff(body)["sha"]})

    def problems(self, change) -> str:
        body = copy.deepcopy(FERRY)
        change(body)
        return "\n".join(self.store.play(body)["problems"])

    def test_a_new_npc_and_back(self) -> None:
        before = self.files()
        self.assertEqual(self.store.play(FERRY)["problems"], [])
        self.assertEqual(self.files(), before, "looking writes nothing")
        first = self.save(FERRY)
        self.assertEqual(first["key"], "old_ferryman")
        self.assertEqual(first["files"], sorted([nm.REL, nm.WORDS, "server/data/npc/Old Ferryman.xml", "server/data/npc/scripts/forge_old_ferryman.lua"]))
        root = ET.parse(self.repo / "server/data/npc/Old Ferryman.xml").getroot()
        self.assertEqual((root.get("script"), root.get("walkinterval"), root.find("look").get("feet")), ("forge_old_ferryman.lua", "2000", "40"))
        self.assertEqual({p.get("key"): p.get("value") for p in root.iter("parameter")}["shop_buyable"], "rope,2120,500000")
        # what the server and the CI say of it
        sys.path.insert(0, str(REPO_DIR / "server" / "tools"))
        import install_forge_npcs
        self.assertEqual(install_forge_npcs.read_npcs(str(self.repo / nm.REL)), [("old_ferryman", "Old Ferryman")])
        runs = [(lua, test) for lua in ("luajit", "lua5.3") if testskip.which(lua, part="the server tests of the new NPC") for test in ("forge_npcs_test", "npc_review_test", "i18n_test")]
        with ThreadPoolExecutor(4) as pool:
            for run, r in zip(runs, pool.map(lambda q: subprocess.run([q[0], f"tests/{q[1]}.lua"], cwd=self.repo / "server", capture_output=True, text=True), runs)):
                self.assertEqual(r.returncode, 0, f"{run}: {r.stdout[-1500:]}{r.stderr[-500:]}")

        d = self.store.detail("old_ferryman")
        again = {k: d[k] for k in ("npc", "look", "walks", "messages", "buy", "sell", "words")}
        with self.assertRaisesRegex(nm.NpcMakerError, "Nada mudou"):
            self.store.diff({**again, "key": "old_ferryman"})
        # one word of Portuguese moves the word list only; a look moves the XML only
        words = {**again["words"], "Hold on.": "Segure-se."}
        self.assertEqual(sorted(self.store.plan({**again, "key": "old_ferryman", "words": words})["files"]), [nm.WORDS])
        self.assertEqual(sorted(self.store.plan({**again, "key": "old_ferryman", "look": {**again["look"], "head": 5}})["files"]), ["server/data/npc/Old Ferryman.xml"])
        # a second one stands beside it and the first keeps its bytes
        other = copy.deepcopy(FERRY)
        other["npc"].update(name="Mara", place={"town": 2, "map": "world"})
        row = (self.repo / nm.REL).read_text("utf-8")
        second = self.save(other)
        both = (self.repo / nm.REL).read_text("utf-8")
        self.assertIn(row[row.index('\t\t\tkey = "old_ferryman"'):row.rindex("\t\t}")], both)
        self.assertEqual([r["name"] for r in self.store.overview()["npcs"]], ["Old Ferryman", "Mara"])
        gone = self.save({"key": "mara", "delete": True})
        self.assertFalse((self.repo / "server/data/npc/Mara.xml").exists())
        self.assertEqual((self.repo / nm.REL).read_text("utf-8"), row)
        for r in (gone, second, first):
            self.store.restore(r["undo_entry"])
        self.assertEqual(self.files(), before)

    def test_the_talk_is_the_games_own(self) -> None:
        got = self.store.play({**FERRY, "who": {"lang": "pt-BR", "level": 60, "gold": 150}, "lines": ["oi", "passagem", "sim"]})
        self.assertEqual([(r["kind"], r["text"]) for r in got["talk"] if r["kind"] != "player"],
                         [("npc", "Olá, Aelin. Uma {passagem}?"), ("npc", "Para a ilha por 100 de ouro? {sim} ou {não}."), ("paid", "100"), ("npc", "Segure firme."), ("travel", "300,300,7")])
        self.assertEqual(got["gold"], 50)
        got = self.store.play({**FERRY, "who": {"lang": "en", "level": 10, "gold": 150}, "lines": ["hi", "passage", "yes", "trade"]})
        self.assertEqual([r.get("text") for r in got["talk"][-3:]], ["Not yet.", "trade", None])
        self.assertEqual(got["talk"][-1]["kind"], "shop")

    def test_what_is_refused(self) -> None:
        node = lambda b, i=0: b["npc"]["nodes"][i]
        for change, want in (
                (lambda b: b["npc"].update(name="Pell Ashmere"), "Já existe um NPC"),
                (lambda b: b["npc"].update(name="bob"), "maiúscula"),
                (lambda b: b["npc"].update(place={}), "onde ele fica"),
                (lambda b: b["words"].pop("Hold on."), "Falta o português de: Hold on."),
                (lambda b: b["words"].update({"Hold on.": "Uma missão."}), "missão"),
                (lambda b: b["words"].update({"Hold on.": "Diga {remo}."}), "O português oferece {remo}"),
                (lambda b: node(b).update(say="Ask about {fish}."), "oferece {fish}"),
                (lambda b: node(b).update(words=["trade"]), "já é do jogo"),
                (lambda b: node(b)["nodes"][0].update(refuse=""), "não tem o nível"),
                (lambda b: b["messages"].update(greet="Ahoy."), "|PLAYERNAME|"),
                (lambda b: b["messages"].update(greet="Ahoy, |PLAYERNAME|. {Rum}?"), "A saudação oferece {Rum}"),
                (lambda b: b["messages"].update(farewell=""), "Falta a despedida"),
                (lambda b: b.update(sell=[{"name": "rope", "id": ROPE, "price": 600000}]), "ouro sem fim"),
                (lambda b: b.update(buy=[{"name": "rope", "id": ROPE, "price": 1}]), "ouro sem fim"),
                (lambda b: node(b, 1).update(does={"act": "give", "items": [[GOLD, 5]]}), "de graça"),
                (lambda b: node(b, 1).update(does={"act": "give", "items": [[GOLD, 50]]}, gold=10, refuse="Not yet."), "dá 50 de ouro"),
                (lambda b: node(b, 1).update(does={"act": "window", "window": "rumours"}), "não existe")):
            with self.subTest(want):
                self.assertIn(want, self.problems(change))
        self.assertEqual(self.problems(lambda b: node(b, 1).update(does={"act": "give", "items": [[GOLD, 5]]}, gold=10, refuse="Not yet.")), "")
        for change, want in ((lambda b: node(b).update(say="Olá, você"), "inglês"), (lambda b: b["messages"].update(greet='Say "hi"'), "sem aspas"), (lambda b: b.update(buy=[{"id": 999999, "price": 5}]), "não existe"),
                             (lambda b: b["buy"][0].pop("name"), "não tem nome"), (lambda b: b["look"].update(head=200), "Aparência"), (lambda b: b["npc"]["place"].update(map="../x"), "Nome do mapa")):
            with self.subTest(want), self.assertRaisesRegex(nm.NpcMakerError, want):
                self.problems(change)
        with self.assertRaisesRegex(nm.NpcMakerError, "ainda não foi gravado"):
            self.store.plan({"delete": True})
        with self.assertRaises(KeyError):
            self.store.detail("pell_ashmere")

    def test_the_trial_knows_its_checks(self) -> None:
        got = {}
        real = self.store.configs.try_files
        self.store.configs.try_files = lambda files, checks, label, before: got.update(files=files, checks=[c["label"].split("/")[-1] for c in checks], before=before) or {}
        try:
            self.store.start_try(FERRY)
        finally:
            self.store.configs.try_files = real
        for name in ("forge_npcs_test.lua", "npc_review_test.lua", "i18n_test.lua", "check_npc_prices.py", "check_pt_terms.py", "check_names.py", "install_forge_npcs_test.py"):
            self.assertIn(name, got["checks"])
        self.assertIsNone(got["files"]["server/data/npc/Old Ferryman.xml"][0])
        put = Path(self.dir.name) / "put.txt"
        ConfigsStore._put(put, "a")
        ConfigsStore._put(put, None)
        self.assertFalse(put.exists())


if __name__ == "__main__":
    unittest.main(verbosity=1)
