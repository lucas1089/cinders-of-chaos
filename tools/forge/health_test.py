#!/usr/bin/env python3
"""python3 -I tools/forge/health_test.py : the content health lists of the Forge (O1081) on the repository, and on a small one with one
fault of each kind. Needs luajit or lua5.3 for the gear list."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(REPO_DIR / "tools" / "ci"))
import testskip  # noqa: E402

from core import closed_lists, health_store as hs  # noqa: E402
from core.bosses_store import BossesStore  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.npcs_store import NpcStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402
from core.spells_store import SpellStore  # noqa: E402
from core.texts_store import TextsStore, check_placeholders  # noqa: E402


class Rows:
    """a store that answers with the rows it was given"""

    def __init__(self, **kw) -> None:
        self.__dict__.update(kw)


class HealthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        index = ItemsIndex(REPO_DIR, None)
        mons = MonsterStore(cfg, index, OwnershipMap(REPO_DIR), closed_lists.load_closed_lists(REPO_DIR))
        cls.dir = tempfile.TemporaryDirectory()
        cls.store = hs.HealthStore(REPO_DIR, mons, ItemStore(cfg, index, mons), NpcStore(cfg, index), TextsStore(cfg), BossesStore(cfg, mons, ConfigsStore(cfg, JobManager())), SpellStore(cfg))
        cls.store.fine_path = Path(cls.dir.name) / "fine.json"
        cls.report = cls.store.report()
        cls.by = {s["key"]: s for s in cls.report["sections"]}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def test_every_list_is_made_and_every_row_opens_something(self) -> None:
        self.assertEqual([s["key"] for s in self.report["sections"]], [s[0] for s in hs.HealthStore.SECTIONS])
        page = (FORGE_DIR / "static" / "forge.js").read_text(encoding="utf-8")
        tabs = set(re.findall(r"\{ id: '(\w+)', g: '\w+', pt:", page)) | {"boss", "loot"}
        for s in self.report["sections"]:
            if s["key"] != "items" or testskip.which("luajit", "lua5.3", part="the item lists"):
                self.assertEqual((s["key"], s["why"]), (s["key"], ""))
            self.assertEqual(len({r["key"] for r in s["rows"]}), len(s["rows"]), s["key"])
            for r in s["rows"]:
                self.assertIn(r["tab"], tabs)
                self.assertTrue(r["name"] and r["note"], r)

    def test_the_repository_has_no_broken_row(self) -> None:
        """what the checks of CI hold at zero is zero here too: a row would be a fault of the Forge's own rule"""
        for key in ("checks", "texts", "npcs", "uniques"):
            self.assertEqual([(r["name"], r["note"]) for r in self.by[key]["rows"]], [], key)

    def test_used_monsters_are_not_named(self) -> None:
        names = {r["name"] for r in self.by["monsters"]["rows"]}
        self.assertFalse(names & {"Ghoul Shaman", "Crimson Lich", "Talath", "Hex Effigy", "Ash Cat"})

    @unittest.skipUnless(testskip.which("luajit", "lua5.3", part="the gear list"), "needs Lua")
    def test_pack_gear_drops(self) -> None:
        gear = [s for s in self.report["sections"] if s["title"] == "Equipamentos que ninguém entrega"]
        self.assertEqual(len(gear), 1)
        named = {str(r["key"]) for r in gear[0]["rows"]}
        self.assertFalse(named & {"2441", "5940", "10304", "10313", "25526"}, "forge_loot_config.lua hands them out (O1107)")
        self.assertFalse(named & {"51867", "51815"}, "the gauntlets of pair 113 drop by chaos_item_packs.lua")

    @unittest.skipUnless(testskip.which("luajit", "lua5.3", part="the item rows"), "needs Lua")
    def test_every_item_row_opens(self) -> None:
        """an item asked under a source that has no row for it is answered, never waited for"""
        for key in ("items",):
            for r in self.by[key]["rows"]:
                got = []
                ask = threading.Thread(target=lambda: got.append(self.open_item(int(r["at"]))), daemon=True)
                ask.start()
                ask.join(10)
                self.assertTrue(got and got[0], r)

    def open_item(self, iid: int) -> bool:
        for source in ("unique", "csv", "base"):
            try:
                return bool(self.store.items.detail(iid, source))
            except KeyError:
                continue
        return False

    def test_bands(self) -> None:
        self.assertEqual((self.report["bands"][0]["from"], self.report["bands"][-1]["to"]), (1, 2500))
        for a, b in zip(self.report["bands"], self.report["bands"][1:]):
            self.assertEqual(a["to"] + 1, b["from"])
        few = {f"{k}-{b['from']}" for b in self.report["bands"] for k in ("today", "campaign") if len(b[k]) < hs.FEW}
        self.assertEqual({r["key"] for r in self.by["bands"]["rows"]}, few)

    def test_a_row_marked_as_fine_stops_counting(self) -> None:
        self.store.s_bands = lambda _lua: iter([hs.row("a", "A", ""), hs.row("b", "B", "")])  # the repository may have no row at all
        self.addCleanup(lambda: self.store.__dict__.pop("s_bands", None))
        s = next(q for q in self.store.report()["sections"] if q["key"] == "bands")
        key = s["rows"][0]["key"]
        self.store.mark(s["key"], key, True)
        now = next(q for q in self.store.report()["sections"] if q["key"] == s["key"])
        self.assertEqual((now["rows"][0]["fine"], now["open"]), (True, s["open"] - 1))
        self.store.mark(s["key"], key, False)
        self.assertEqual(json.loads(self.store.fine_path.read_text()), [])
        for bad in (("nope", "x"), (s["key"], "")):
            with self.assertRaises(ValueError):
                self.store.mark(*bad, True)

    def test_one_fault_of_each_kind_is_found(self) -> None:
        mon = {"source": "xml", "spawns": 0, "level": 50, "look_type": 1, "is_boss": False, "pt_name": ""}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "server/data/scripts").mkdir(parents=True)
            (root / "server/data/scripts/a.lua").write_text('spawn("Used Rat") -- "Lost Rat"\n')
            (root / "server/data/spells").mkdir()
            (root / "client/overlay/modules/game_helperrotation").mkdir(parents=True)
            (root / "client/overlay/modules/game_helperrotation/autorotation_data.lua").write_text("{ level = 8, spells = { 9, 1 } }, extras = { 3 }, ultimate = 5,\n")
            (root / "server/data/spells/rotation_situational.csv").write_text("words,name,reason\ntrap,Trap,by hand\n")
            (root / "server/data/spells/spell_viability.csv").write_text("words,class,reason\nhelp,*,support\n")
            monsters = Rows(list_summary=lambda: [{**mon, "id": "1", "name": "Used Rat"}, {**mon, "id": "2", "name": "Lost Rat"}, {**mon, "id": "3", "name": "Big Rat", "is_boss": True}], detail=lambda i: {"validation": {"errors": [{"code": "x", "message": "ruim"}] if i == "1" else []}})
            npc = {"script": "a.lua", "script_exists": True, "gold_loops": 0}
            npcs = Rows(list_npcs=lambda: {"items": [{**npc, "id": "n1", "name": "Used Rat"}, {**npc, "id": "n2", "name": "Bob", "script_exists": False, "gold_loops": 1}]})
            spell = {"source": "player", "group": "attack", "level": 10, "cooldown": 4000, "vocations": ["Warrior"]}
            spells = Rows(list_spells=lambda page_size: {"items": [{**spell, "id": 1, "name": "Gyre", "words": "g"}, {**spell, "id": 2, "name": "Aid", "words": "help"}, {**spell, "id": 3, "name": "Lone", "words": "l"}, {**spell, "id": 4, "name": "Doom", "words": "d", "cooldown": 45000}, {**spell, "id": 5, "name": "End", "words": "e"}, {**spell, "id": 6, "name": "Trap", "words": "trap"}]})
            texts = Rows(list_texts=lambda src, filter_key, page_size: {"items": [{"key": "Hi %s"}] if (src, filter_key) == ("server", "missing") else []})
            items = Rows(uniques={7: {"name": "Ring"}, 8: {"name": "Blade"}}, passives={8: 1}, flavor_pt={7: "x", 8: "y"})
            st = hs.HealthStore(root, monsters, items, npcs, texts, None, spells)
            (root / "server/data/scripts/raid_config.lua").write_text('boss = {name = "Raid Rat"}\n')
            st.bosses = Rows(overview=lambda: {"free": [{"key": "raid rat", "name": "Raid Rat", "level": 9, "id": "r", "look": 1}, {"key": "big rat", "name": "Big Rat", "level": 9, "id": "3", "look": 1}]})
            lua = st._lua()
            got = {k: [r["name"] for r in getattr(st, f"s_{k}")(lua)] for k in ("monsters", "checks", "npcs", "spells", "texts", "uniques", "names", "fights")}
        self.assertEqual(got, {"monsters": ["Lost Rat", "Big Rat"], "checks": ["Used Rat"], "npcs": ["Bob", "Bob", "Bob"], "spells": ["Lone"], "texts": ["Hi %s"], "uniques": ["Ring"], "names": ["Big Rat"], "fights": ["Big Rat"]})

    def test_a_situational_spell_is_one_no_set_holds(self) -> None:
        self.assertEqual(self.by["spells"]["rows"], [])
        ids = {s["words"]: (int(s["id"]), s["name"]) for s in self.store.spells.list_spells(page_size=5000)["items"]}
        for r in hs._rows(REPO_DIR / "server/data/spells/rotation_situational.csv"):
            self.assertEqual(ids[r["words"]][1], r["name"])
            self.assertNotIn(ids[r["words"]][0], self.store.cast_ids(), f"{r['name']} is in a set now: take its row out")

    def test_prose_percent_is_no_field(self) -> None:
        self.assertIsNone(check_placeholders("30% chance for %s, +%d%% experience", "30% de chance para %s, +%d%% de experiência"))
        self.assertIsNotNone(check_placeholders("%s has %d", "%d tem %s"))


if __name__ == "__main__":
    unittest.main(warnings="ignore")
