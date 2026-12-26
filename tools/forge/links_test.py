#!/usr/bin/env python3
"""python3 -I tools/forge/links_test.py : the map of links (O1157) on the repository and on a small folder: who the search finds, every place of an
item, a monster and an NPC, what stands beside it, a number that is no item, tables of names apart from the rules, refusals. Reads only."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
from core import closed_lists  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore  # noqa: E402
from core.links_store import GROUPS, LinksError, LinksStore  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.npcs_store import NpcStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402


class GameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        cfg.resolved_base_dir = lambda: None  # type: ignore[method-assign]
        index = ItemsIndex(REPO_DIR, None)
        monsters = MonsterStore(cfg, index, OwnershipMap(REPO_DIR), closed_lists.load_closed_lists(REPO_DIR))
        cls.s = LinksStore(REPO_DIR, ItemStore(cfg, index, monsters), monsters, NpcStore(cfg, index), lambda: {"demon": {"name": "Demon"}})

    def test_item(self) -> None:
        r = self.s.find("item", 49573)
        self.assertEqual(r["thing"]["name"], "Oathbreaker's Due")
        drop = next(p for p in r["places"] if p["file"].endswith("chaos_unique_items.lua"))
        self.assertEqual((drop["group"], drop["record"], drop["need"]), ("loot", "Oathbreaker's Due", True))
        self.assertIn("Forgewarden Kharzun", [b["name"] for b in drop["beside"]])
        self.assertIn("Oathbreaker's Due", (REPO_DIR / drop["file"]).read_text(encoding="utf-8").splitlines()[drop["line"] - 1])
        self.assertIn("Forgewarden Kharzun", [n["name"] for n in r["near"]])
        back = self.s.find("monster", "Forgewarden Kharzun")
        self.assertIn("Oathbreaker's Due", [b["name"] for p in back["places"] for b in p["beside"]], "the way back")

    def test_monster_and_npc(self) -> None:
        r = self.s.find("monster", "Ghoul Shaman")
        self.assertTrue({"loot", "map", "record"} <= set(r["groups"]))
        self.assertTrue(set(r["groups"]) <= set(GROUPS))
        self.assertFalse(next(p for p in r["places"] if p["file"].endswith("monster_families.csv"))["need"], "a table of voices is only a record")
        n = self.s.find("npc", "Archivist Maelis")
        self.assertIn("tales_config.lua", {Path(p["file"]).name for p in n["places"]})
        self.assertEqual(self.s.find("monster", "Demon")["thing"]["id"], "", "a monster of the base game")

    def test_search_and_refusals(self) -> None:
        self.assertEqual(self.s.search("oathbreaker's due")[0]["id"], 49573)
        self.assertEqual(self.s.search("49573")[0]["kind"], "item")
        self.assertIn(("npc", "Loot Buyer"), [(q["kind"], q["name"]) for q in self.s.search("loot buy")])
        self.assertEqual(self.s.search(""), [])
        for kind, key in (("spell", "x"), ("monster", "Nobody At All"), ("monster", ""), ("item", None)):
            with self.assertRaises(LinksError):
                self.s.find(kind, key)


class PlacesTest(unittest.TestCase):
    def test_small(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            put = lambda rel, text: ((repo / rel).parent.mkdir(parents=True, exist_ok=True), (repo / rel).write_text(text, encoding="utf-8"))  # noqa: E731
            put("server/data/scripts/chaos/a_config.lua", 'A = {rows = {{name = "First", reward = 5001, boss = "Rag Lord"}, {name = "Second", ms = 5001}, {name = "Third", boss = "rag lord"}}}\n')
            put("server/data/scripts/chaos/broken_config.lua", 'A = {"Rag Lord", \n')
            put("server/data/scripts/chaos/i18n_strings.lua", 'X = {\n\t["The Rag Lord is here."] = "x",\n}\n')
            put("server/data/monster/monsters/chaos/rag.xml", '<monster name="Rag Lord">\n<loot><item id="5001" chance="2500"/></loot>\n</monster>\n')
            put("server/tools/areaplan/plans/p.json", json.dumps({"name": "Pit", "zones": [{"id": "z", "monsters": ["Rag Lord", "Rag Dog"]}]}))
            items = Fake(items_index=Fake(items={5001: {"name": "red rag"}}), uniques={}, used_in={5001: {"recipes": [{"book": "Tailor", "detail": "2x"}]}})
            names = ["Rag Lord", "Rag Dog"]
            s = LinksStore(repo, items, Fake(list_summary=lambda: [{"name": n, "id": f"xml:{n}"} for n in names]), Fake(list_npcs=lambda: {"items": []}), dict)
            r = s.find("item", 5001)
            got = {(Path(p["file"]).name, p["record"]): p for p in r["places"]}
            self.assertEqual(set(got), {("a_config.lua", "First"), ("a_config.lua", "Second"), ("rag.xml", "Rag Lord"), ("base_recipes.csv", "Tailor")})
            self.assertTrue(got["a_config.lua", "First"]["sure"])
            self.assertFalse(got["a_config.lua", "Second"]["sure"], "a time is no item")
            self.assertEqual((got["rag.xml", "Rag Lord"]["field"], got["rag.xml", "Rag Lord"]["line"]), ("item, 2,5%", 2))
            r = s.find("monster", "rag lord")
            self.assertEqual(sorted((Path(p["file"]).name, p["record"]) for p in r["places"]), [("a_config.lua", "First"), ("a_config.lua", "Third"), ("p.json", "z")], "its own file and a broken one are no place")
            self.assertEqual(r["texts"], 1)
            self.assertIn("Rag Dog", [n["name"] for n in r["near"]])
            put("server/tools/areaplan/plans/p.json", "{}")
            self.assertEqual(len(s.find("monster", "Rag Lord")["places"]), 2, "a file is read again when it changes")


if __name__ == "__main__":
    unittest.main()
