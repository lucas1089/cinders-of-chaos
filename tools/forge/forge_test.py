#!/usr/bin/env python3
"""Tests for Cinders Forge Phase 1 (core modules, 318 XML round-trip, local API)."""
from __future__ import annotations

import glob
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
if str(FORGE_DIR) not in sys.path:
    sys.path.insert(0, str(FORGE_DIR))

from core import closed_lists as cl  # noqa: E402
from core import items_extra as ie  # noqa: E402
from core import items_xml as ix  # noqa: E402
from core import monster_xml as mx  # noqa: E402
from core.config import ForgeConfig, ensure_under, load_config, save_config, validate_config_update  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore, format_bonus_conversion  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402
import forge as forge_srv  # noqa: E402


class ConfigTests(unittest.TestCase):
    def test_save_load_and_path_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            cfg_file = tpath / "forge.json"
            cfg = ForgeConfig(repo_dir=str(REPO_DIR), lang="en", port=9001)
            save_config(cfg, cfg_file)
            loaded = load_config(cfg_file)
            self.assertEqual(loaded.lang, "en")
            self.assertEqual(loaded.port, 9001)
            with self.assertRaises(ValueError):
                ensure_under(tpath / "escape.xml", REPO_DIR / "server" / "data" / "monster")
            with self.assertRaises(ValueError):
                validate_config_update({"lang": "fr"}, loaded)


class ClosedListsTests(unittest.TestCase):
    def test_lists_and_palette(self) -> None:
        data = cl.load_closed_lists(REPO_DIR)
        self.assertIn("isboss", data["flags"])
        self.assertIn("targetdistance", data["numeric_flags"])
        self.assertIn("firePercent", data["elements"])
        self.assertIn("melee", data["spells"])
        self.assertEqual(len(data["outfit_palette"]), 133)
        self.assertEqual(data["outfit_palette"][0], "#ffffff")
        self.assertIn("attackable", data["bool_flags"])
        self.assertIsInstance(data["throwable_ids"], list)


class MonsterXmlRoundTripTests(unittest.TestCase):
    def test_all_318_xml_round_trip_byte_exact(self) -> None:
        pattern = str(REPO_DIR / "server" / "data" / "monster" / "monsters" / "chaos" / "**" / "*.xml")
        files = sorted(glob.glob(pattern, recursive=True))
        self.assertGreaterEqual(len(files), 300)
        for f in files:
            info = mx.read_monster_file(Path(f))
            parsed = mx.parse_monster_xml(info["raw_text"])
            out = mx.apply_edits(info["raw_text"], parsed, parsed)
            self.assertEqual(out, info["raw_text"], f"Round-trip mismatch in {f}")

    def test_surgical_edit_keeps_comments_and_other_blocks(self) -> None:
        src = (REPO_DIR / "server" / "data" / "monster" / "monsters" / "chaos" / "captain_bloodbeard.xml")
        info = mx.read_monster_file(src)
        orig = mx.parse_monster_xml(info["raw_text"])
        edited = json.loads(json.dumps(orig))
        edited["health"]["now"] = "18000"
        edited["health"]["max"] = "18000"
        out = mx.apply_edits(info["raw_text"], orig, edited)
        self.assertIn('now="18000" max="18000"', out)
        # Untouched blocks remain identical
        orig_attacks = info["raw_text"].split("<attacks>")[1].split("</attacks>")[0]
        new_attacks = out.split("<attacks>")[1].split("</attacks>")[0]
        self.assertEqual(orig_attacks, new_attacks)
        self.assertEqual(mx.detect_encoding(info["raw_bytes"]), "iso-8859-1")
        # Ensure fix_monster_xml stays clean on untouched fields
        tools_dir = str(REPO_DIR / "server" / "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        sys.dont_write_bytecode = True
        import fix_monster_xml as fmx  # type: ignore

        self.assertEqual(fmx.fix_text(out, fmx.known_flags()), out)


class StoreAndValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lists = cl.load_closed_lists(REPO_DIR)
        self.ownership = OwnershipMap(REPO_DIR)
        self.items = ItemsIndex(REPO_DIR)
        self.cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        self.store = MonsterStore(self.cfg, self.items, self.ownership, self.lists)

    def test_counts_ownership_and_items(self) -> None:
        counts = self.store.counts()
        self.assertGreaterEqual(counts["xml_monsters"], 300)
        self.assertGreaterEqual(counts["lua_monsters"], 5)
        self.assertGreater(counts["base_monsters"], 100)
        locks = self.ownership.locked_fields("ormathulak.xml", "Ormathulak")
        self.assertTrue(any(l["field"] == "health.max" for l in locks))
        self.assertEqual(locks[0]["owner_file"], "server/tools/tune_monsters.py")
        found = self.items.search("2148", limit=5)
        self.assertTrue(found and found[0]["id"] == 2148)
        self.assertEqual(found[0]["price"], 1)

    def test_validation_and_neighbors(self) -> None:
        det = self.store.detail("xml:captain_bloodbeard.xml")
        self.assertTrue(det["validation"]["ok"], det["validation"]["errors"])
        self.assertIsNotNone(det["neighbors"])
        bad = json.loads(json.dumps(det["model"]))
        bad["health"]["now"] = "9999999"
        bad["immunities"].append({"key": "fire", "value": "1", "style": "attr"})
        v = self.store.validate_monster("xml:captain_bloodbeard.xml", bad, orig_model=det["model"])
        self.assertFalse(v["ok"])
        codes = {e["code"] for e in v["errors"]}
        self.assertIn("health", codes)
        self.assertIn("immunity.fire", codes)

    def test_create_save_undo_in_temp_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            trepo = Path(tmp) / "repo"
            dst_mon = trepo / "server" / "data" / "monster"
            (dst_mon / "monsters" / "chaos").mkdir(parents=True)
            shutil.copy2(
                REPO_DIR / "server" / "data" / "monster" / "monsters" / "chaos" / "captain_bloodbeard.xml",
                dst_mon / "monsters" / "chaos" / "captain_bloodbeard.xml",
            )
            shutil.copy2(
                REPO_DIR / "server" / "data" / "monster" / "monster_families.csv",
                dst_mon / "monster_families.csv",
            )
            shutil.copy2(
                REPO_DIR / "server" / "data" / "monster" / "boss_names_pt.csv",
                dst_mon / "boss_names_pt.csv",
            )
            tcfg = ForgeConfig(repo_dir=str(trepo))
            tstore = MonsterStore(tcfg, self.items, OwnershipMap(REPO_DIR), self.lists)
            # Point backups inside temp dir so nothing touches the repo
            tcfg.backups_dir = lambda: Path(tmp) / "backups"  # type: ignore[method-assign]

            dry = tstore.create_monster(
                name="Ashbound Test",
                copy_from="xml:captain_bloodbeard.xml",
                family="humanoid",
                pt_name="Cinza de Teste",
                dry_run=True,
            )
            self.assertTrue(dry["ok"], dry["validation"])
            self.assertIn("Ashbound Test", dry["diff"])
            self.assertFalse((dst_mon / "monsters" / "chaos" / "ashbound_test.xml").exists())

            created = tstore.create_monster(
                name="Ashbound Test",
                copy_from="xml:captain_bloodbeard.xml",
                family="humanoid",
                pt_name="Cinza de Teste",
                dry_run=False,
            )
            self.assertTrue(created["ok"])
            new_file = dst_mon / "monsters" / "chaos" / "ashbound_test.xml"
            self.assertTrue(new_file.exists())

            det = tstore.detail(created["monster_id"])
            mod = json.loads(json.dumps(det["model"]))
            mod["root"]["speed"] = "210"
            saved = tstore.save_monster(created["monster_id"], mod)
            self.assertTrue(saved["ok"] and saved["changed"])
            self.assertIn('speed="210"', new_file.read_text(encoding="iso-8859-1"))

            # Undo save
            u1 = tstore.undo_last()
            self.assertTrue(u1["ok"])
            self.assertNotIn('speed="210"', new_file.read_text(encoding="iso-8859-1"))
            # Undo create
            u2 = tstore.undo_last()
            self.assertTrue(u2["ok"])
            self.assertFalse(new_file.exists())


class HttpApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cfg_path = Path(cls.tmp.name) / "forge.json"
        cls.server, cls.app = forge_srv.create_server(port=0, config_path=cls.cfg_path, cfg=ForgeConfig(repo_dir=str(REPO_DIR)))
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def _get(self, path: str) -> tuple[int, bytes]:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=10) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def _post(self, path: str, body: dict) -> tuple[int, dict]:
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_endpoints_and_security(self) -> None:
        code, body = self._get("/")
        self.assertEqual(code, 200)
        self.assertIn(b"Cinders Forge", body)

        code, body = self._get("/static/../../forge.py")
        self.assertEqual(code, 403)

        code, body = self._get("/api/status")
        self.assertEqual(code, 200)
        st = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(st["counts"]["xml_monsters"], 300)

        code, body = self._get("/api/items?q=gold&limit=5")
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(body.decode("utf-8"))["items"])

        code, body = self._get("/api/sprite/outfit?look=129&dir=s")
        self.assertEqual(code, 204)

        code, body = self._get("/api/monsters/detail?id=xml:ormathulak.xml")
        self.assertEqual(code, 200)
        det = json.loads(body.decode("utf-8"))
        self.assertTrue(det["locked_fields"])

        code, diff = self._post("/api/monsters/diff", {"id": "xml:ormathulak.xml", "model": det["model"]})
        self.assertEqual(code, 200)
        self.assertFalse(diff["changed"])

        code, res = self._post("/api/config", {"lang": "en", "port": 8765})
        self.assertEqual(code, 200)
        self.assertEqual(res["config"]["lang"], "en")

        code, body = self._get("/static/items.js")
        self.assertEqual(code, 200)
        self.assertIn(b"ForgeItems", body)

        code, body = self._get("/api/items/meta")
        self.assertEqual(code, 200)
        meta = json.loads(body.decode("utf-8"))
        self.assertIn("Warrior", meta["class_lines"])

        code, body = self._get("/api/items/list?filter=unique&page=1&page_size=20")
        self.assertEqual(code, 200)
        il = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(il["counts"]["unique"], 250)
        self.assertTrue(il["items"])

        first_id = il["items"][0]["id"]
        code, body = self._get(f"/api/items/detail?id={first_id}&source=unique")
        self.assertEqual(code, 200)
        idet = json.loads(body.decode("utf-8"))
        self.assertTrue(idet["editable"])
        self.assertIn("title", idet["tooltip"])

        code, idiff = self._post("/api/items/diff", {"id": first_id, "entry": idet["entry"]})
        self.assertEqual(code, 200)
        self.assertFalse(idiff["changed"])

        code, body = self._get("/api/items/next-id")
        self.assertEqual(code, 200)
        self.assertGreater(json.loads(body.decode("utf-8"))["next_server_id"], 30000)


class Phase2ItemsTests(unittest.TestCase):
    def test_extra_round_trip(self) -> None:
        raw = "article=a|weight=600|attack=42|loot=Monk:900;Dark Monk:700|description=Black linen."
        pairs = ie.parse_extra(raw)
        self.assertEqual(ie.format_extra(pairs), raw)
        self.assertEqual(ie.parse_extra_dict(raw)["attack"], "42")

    def test_all_273_chaos_items_round_trip_byte_exact(self) -> None:
        p = REPO_DIR / "server" / "data" / "items" / "chaos_items.xml"
        info = ix.read_chaos_items_file(p)
        entries = ix.parse_chaos_items_xml(info["raw_text"])
        self.assertGreaterEqual(len(entries), 250)
        for e in entries:
            self.assertEqual(ix.apply_item_edit(info["raw_text"], e["id"], e), info["raw_text"], f"item {e['id']}")

    def test_surgical_edit_and_raw_xml_keep_neighbors(self) -> None:
        p = REPO_DIR / "server" / "data" / "items" / "chaos_items.xml"
        info = ix.read_chaos_items_file(p)
        e8209 = ix.find_item_entry(info["raw_text"], 8209)
        e11395 = ix.find_item_entry(info["raw_text"], 11395)
        self.assertIsNotNone(e8209)
        self.assertIsNotNone(e11395)
        mod = json.loads(json.dumps(e8209))
        mod["name"] = "Soulreaper Test"
        out = ix.apply_item_edit(info["raw_text"], 8209, mod)
        self.assertIn('name="Soulreaper Test"', out)
        self.assertEqual(ix.find_item_entry(out, 11395)["raw_block"], e11395["raw_block"])
        # Raw XML edit keeps same validation
        raw_mod = e8209["raw_block"].replace('value="54"', 'value="55"', 1)
        out2 = ix.apply_item_raw_xml(info["raw_text"], 8209, raw_mod)
        self.assertIn('value="55"', out2)
        with self.assertRaises(ValueError):
            ix.apply_item_raw_xml(info["raw_text"], 8209, '<item id="9999" name="Wrong"></item>')

    def test_store_validation_tooltip_save_create_undo(self) -> None:
        items_idx = ItemsIndex(REPO_DIR)
        store = ItemStore(ForgeConfig(repo_dir=str(REPO_DIR)), items_idx)
        self.assertGreaterEqual(len(store.uniques), 250)
        self.assertIn("chance de crítico", format_bonus_conversion("criticalHitChance", "10"))
        self.assertIn("atk/s", format_bonus_conversion("attackSpeed", "500"))
        # Validation catches bad mod format and unique_level_not_asked conflict
        bad_entry = {"id": 2123, "name": "Cinderheart Signet", "attributes": [{"key": "equipLevel", "value": "500"}, {"key": "mods", "value": "badmod"}]}
        v = store.validate_entry(bad_entry)
        codes = {e["code"] for e in v["errors"]}
        self.assertIn("equip.not_asked", codes)
        self.assertIn("mods.format", codes)

        # Save + create + undo in temp copy
        with tempfile.TemporaryDirectory() as tmp:
            trepo = Path(tmp) / "repo"
            idir = trepo / "server" / "data" / "items"
            idir.mkdir(parents=True)
            for fn in ("chaos_items.xml", "base_item_names.csv", "base_item_values.csv", "unique_flavor_pt.tsv", "unique_level_not_asked.csv", "item_price_rules.csv"):
                src = REPO_DIR / "server" / "data" / "items" / fn
                if src.is_file():
                    shutil.copy2(src, idir / fn)
            tcfg = ForgeConfig(repo_dir=str(trepo))
            tcfg.backups_dir = lambda: Path(tmp) / "backups"  # type: ignore[method-assign]
            tstore = ItemStore(tcfg, ItemsIndex(trepo))
            cxml = idir / "chaos_items.xml"
            orig_bytes = cxml.read_bytes()

            det = tstore.detail(8209, "unique")
            mod = json.loads(json.dumps(det["entry"]))
            mod["name"] = "Soulreaper Temp"
            saved = tstore.save_item(8209, entry=mod)
            self.assertTrue(saved["ok"] and saved["changed"] and Path(saved["backup"]).is_file())
            self.assertIn(b"Soulreaper Temp", cxml.read_bytes())
            tstore.restore_undo_entry(saved["undo_entry"])
            self.assertEqual(cxml.read_bytes(), orig_bytes)

            nxt = tstore.next_free_ids()["next_server_id"]
            dry = tstore.create_item({"id": nxt, "article": "a", "name": "Forge Test Blade", "attributes": [{"key": "weight", "value": "500"}]}, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertEqual(cxml.read_bytes(), orig_bytes)
            cr = tstore.create_item({"id": nxt, "article": "a", "name": "Forge Test Blade", "attributes": [{"key": "weight", "value": "500"}]}, dry_run=False)
            self.assertTrue(cr["ok"])
            self.assertIn(b"Forge Test Blade", cxml.read_bytes())
            tstore.restore_undo_entry(cr["undo_entry"])
            self.assertEqual(cxml.read_bytes(), orig_bytes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
