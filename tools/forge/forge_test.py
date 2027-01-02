#!/usr/bin/env python3
"""Tests for Cinders Forge Phase 1 (core modules, 318 XML round-trip, local API)."""
from __future__ import annotations

import ast
import base64
import contextlib
import csv
import glob
import http.client
import io
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from types import SimpleNamespace

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
if str(FORGE_DIR) not in sys.path:
    sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(REPO_DIR / "tools" / "ci"))
import page_run  # noqa: E402
import testskip  # noqa: E402

from core import closed_lists as cl  # noqa: E402
from core import items_extra as ie  # noqa: E402
from core import items_xml as ix  # noqa: E402
from core import map_png_learn as mpl  # noqa: E402
from core import monster_xml as mx  # noqa: E402
from core import npc_xml as nx  # noqa: E402
from core import obd_export as oe  # noqa: E402
from core import spells_xml as sx  # noqa: E402
from core.config import ForgeConfig, ensure_under, load_config, save_config, validate_config_update  # noqa: E402
from core.ids_store import IdsStore  # noqa: E402
from core.items_index import ItemsIndex  # noqa: E402
from core.items_store import ItemStore, format_bonus_conversion  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.looks_store import LooksStore  # noqa: E402
from core.map_store import MapStore  # noqa: E402
from core.monsters import MonsterStore  # noqa: E402
from core.npcs_store import NpcStore  # noqa: E402
from core.ops_store import OpsStore, parse_credits_md  # noqa: E402
from core.ownership import OwnershipMap  # noqa: E402
from core.pair_store import PairStore  # noqa: E402
from core.quests_store import QuestsStore  # noqa: E402
from core.spells_store import SpellStore, _eval_min_avg_max, _safe_eval_expr  # noqa: E402
from core.sprite_studio_store import SpriteStudioStore  # noqa: E402
from core.sprites import (  # noqa: E402
    FLAG_PICKUPABLE,
    SpriteProvider,
    _parse_otb_server_to_client,
    apply_outfit_mask_rgba,
    parse_otb_pickupable_ids,
)
from core.study_store import DOMAIN_ORDER, StudyStore  # noqa: E402
from core.texts_store import TextsStore, check_placeholders  # noqa: E402
from core.vocations_store import VocationsStore  # noqa: E402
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
                dry_run=True,
            )
            self.assertTrue(dry["ok"], dry["validation"])
            self.assertIn("Ashbound Test", dry["diff"])
            self.assertFalse((dst_mon / "monsters" / "chaos" / "ashbound_test.xml").exists())

            created = tstore.create_monster(
                name="Ashbound Test",
                copy_from="xml:captain_bloodbeard.xml",
                family="humanoid",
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

    def test_a_new_boss_leaves_both_name_tables_right(self) -> None:
        """a name with a comma, at its place in the order, and the Lua files made from the tables written with it"""
        with tempfile.TemporaryDirectory() as tmp:
            trepo = Path(tmp) / "repo"
            for d in ("server/data/monster", "server/data/scripts/chaos"):
                shutil.copytree(REPO_DIR / d, trepo / d)
            tools = [trepo / "server/tools" / f"gen_{n}.py" for n in ("monster_families", "boss_names")]
            for rel in [t.relative_to(trepo) for t in tools] + ["server/data/lib/chaos_boss_names.lua", "client/overlay/modules/client_chaos_locale/boss_names_data.lua"]:
                (trepo / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(REPO_DIR / rel, trepo / rel)
            before = {f: f.read_bytes() for f in trepo.rglob("*") if f.is_file()}
            tcfg = ForgeConfig(repo_dir=str(trepo))
            tcfg.backups_dir = lambda: Path(tmp) / "backups"  # type: ignore[method-assign]
            store = MonsterStore(tcfg, self.items, OwnershipMap(REPO_DIR), self.lists)
            boss = next(i for i, m in store.entries.items() if m["source"] == "xml" and 'isboss="1"' in Path(m["file_path"]).read_text(encoding="iso-8859-1"))
            with self.assertRaisesRegex(ValueError, "só para chefes"):
                store.create_monster(name="Morvath Ashtide", family="undead", pt_name="Morvath das Cinzas")
            made = store.create_monster(name="Morvath, the Ash Tide", copy_from=boss, family="undead", pt_name="Morvath, a Maré de Cinzas")
            self.assertTrue(made["ok"], made["validation"])
            rows = {r["name"]: r for r in csv.DictReader((trepo / "server/data/monster/monster_families.csv").open(encoding="utf-8"))}
            self.assertEqual(rows["Morvath, the Ash Tide"]["family"], "undead")
            for t in tools:
                r = subprocess.run([sys.executable, "-I", str(t), "--check"], capture_output=True, text=True, encoding="utf-8", errors="replace")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(store.undo_last()["ok"])
            self.assertEqual({f: f.read_bytes() for f in trepo.rglob("*") if f.is_file() and "__pycache__" not in f.parts}, before)


class TextOfProgramsTests(unittest.TestCase):
    def test_every_program_is_read_as_utf8(self) -> None:
        """Windows reads a program's text in its own code page: a pt-BR word came broken, and a letter it lacks stopped the page"""
        bad, seen = [], 0
        for p in [*FORGE_DIR.glob("*.py"), *(FORGE_DIR / "core").glob("*.py")]:
            if p.name.endswith("_test.py"):
                continue
            for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Call):
                    kw = {k.arg: k.value for k in n.keywords}
                    if any(isinstance(kw.get(a), ast.Constant) and kw[a].value for a in ("text", "universal_newlines")):
                        seen += 1
                        if "encoding" not in kw:
                            bad.append(f"{p.name}:{n.lineno}")
        self.assertGreater(seen, 15)
        self.assertEqual(bad, [], 'add encoding="utf-8", errors="replace"')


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

        code, body = self._get("/api/sprite/effect?id=1&phase=0")
        self.assertEqual(code, 204)

        code, body = self._get("/api/sprite/missile?id=1&dir=s")
        self.assertEqual(code, 204)

        code, body = self._get("/static/looks.js")
        self.assertEqual(code, 200)
        self.assertIn(b"ForgeLooks", body)

        code, body = self._get("/static/ops.js")
        self.assertEqual(code, 200)
        self.assertIn(b"ForgeOps", body)

        code, body = self._get("/api/looks/overview")
        self.assertEqual(code, 200)
        lo = json.loads(body.decode("utf-8"))
        self.assertGreater(lo["counts"]["all"], 50)
        self.assertEqual(len(lo["outfit_palette"]), 133)

        code, body = self._get("/api/credits/overview")
        self.assertEqual(code, 200)
        co = json.loads(body.decode("utf-8"))
        self.assertGreater(co["entries_count"], 20)

        code, body = self._get("/api/ops/overview")
        self.assertEqual(code, 200)
        oo = json.loads(body.decode("utf-8"))
        self.assertGreater(oo["configs_total"], 50)
        self.assertGreater(oo["client_summary"]["modules"], 100)

        code, _err = self._post("/api/ops/run", {"job_key": "rm_rf_evil"})
        self.assertEqual(code, 400)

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

        for js_name, marker in (
            ("spells.js", b"ForgeSpells"),
            ("vocations.js", b"ForgeVocations"),
            ("calc.js", b"ForgeCalc"),
        ):
            code, body = self._get(f"/static/{js_name}")
            self.assertEqual(code, 200)
            self.assertIn(marker, body)

        code, body = self._get("/api/spells/meta")
        self.assertEqual(code, 200)
        smeta = json.loads(body.decode("utf-8"))
        self.assertEqual(len(smeta["vocations"]), 21)

        code, body = self._get("/api/spells/list?filter=attack&page=1&page_size=20")
        self.assertEqual(code, 200)
        sl = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(sl["counts"]["attack"], 200)
        self.assertTrue(sl["items"])

        code, body = self._get("/api/spells/detail?id=200&source=player")
        self.assertEqual(code, 200)
        sdet = json.loads(body.decode("utf-8"))
        self.assertTrue(sdet["editable"])
        self.assertEqual(sdet["entry"]["attrs"]["name"], "Rime Bloom")

        code, sdiff = self._post("/api/spells/diff", {"id": 200, "entry": sdet["entry"]})
        self.assertEqual(code, 200)
        self.assertFalse(sdiff["changed"])

        code, dmg = self._post("/api/spells/damage", {"id": 200, "level": 500, "magic_level": 80, "vocation": "Mystic"})
        self.assertEqual(code, 200)
        self.assertGreater(dmg["hit_max"], dmg["hit_min"])

        code, body = self._get("/api/vocations/overview?levels=100,500,1000")
        self.assertEqual(code, 200)
        vov = json.loads(body.decode("utf-8"))
        self.assertEqual(len(vov["vocations"]), 21)
        self.assertIn("500", vov["medians"])

        code, body = self._get("/api/vocations/systems")
        self.assertEqual(code, 200)
        self.assertEqual(len(json.loads(body.decode("utf-8"))["systems"]), 10)

        code, sim = self._post("/api/calc/simulate", {"class_name": "Juggernaut", "level": 500, "pack_size": 5})
        self.assertEqual(code, 200)
        self.assertGreater(sim["player"]["hp"], 0)
        self.assertGreaterEqual(len(sim["curves"]), 5)

        for js_name, marker in (
            ("npcs.js", b"ForgeNpcs"),
            ("quests.js", b"ForgeQuests"),
            ("texts.js", b"ForgeTexts"),
            ("ids.js", b"ForgeIds"),
        ):
            code, body = self._get(f"/static/{js_name}")
            self.assertEqual(code, 200)
            self.assertIn(marker, body)

        code, body = self._get("/api/npcs/list")
        self.assertEqual(code, 200)
        nl = json.loads(body.decode("utf-8"))
        self.assertEqual(nl["counts"]["all"], len(list((REPO_DIR / "server/data/npc").glob("*.xml"))))

        code, body = self._get("/api/npcs/detail?id=Loot%20Buyer.xml")
        self.assertEqual(code, 200)
        ndet = json.loads(body.decode("utf-8"))
        self.assertEqual(ndet["entry"]["name"], "Loot Buyer")

        code, body = self._get("/api/quests/list")
        self.assertEqual(code, 200)
        ql = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(ql["counts"]["tales"], 30)

        code, body = self._get("/api/texts/list?source=server&page=1&page_size=20")
        self.assertEqual(code, 200)
        tl = json.loads(body.decode("utf-8"))
        self.assertGreater(tl["counts"]["all"], 5000)

        code, body = self._get("/api/ids/overview")
        self.assertEqual(code, 200)
        iov = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(len(iov["storages"]), 50)
        self.assertGreaterEqual(len(iov["opcodes"]), 30)

        code, body = self._get("/api/ids/calendar")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body.decode("utf-8"))["timezone"], "UTC-3")

        code, scf = self._post("/api/ids/scaffold", {"slug": "demo_check", "storage_size": 10, "need_opcode": True, "dry_run": True})
        self.assertEqual(code, 200)
        self.assertEqual(len(scf["files"]), 4)

        code, body = self._get("/static/map.js")
        self.assertEqual(code, 200)
        self.assertIn(b"ForgeMap", body)
        code, body = self._get("/static/study.js")
        self.assertEqual(code, 200)
        self.assertIn(b"ForgeStudy", body)

        code, body = self._get("/api/map/overview")
        self.assertEqual(code, 200)
        mov = json.loads(body.decode("utf-8"))
        self.assertEqual(len(mov["subtabs"]), 12)
        self.assertGreaterEqual(mov["counts"]["schema_fields"], 35)

        code, body = self._get("/api/map/plans")
        self.assertEqual(code, 200)
        mpls = json.loads(body.decode("utf-8"))["items"]
        self.assertGreaterEqual(len(mpls), 90)

        code, body = self._get("/api/map/plan?id=crypt_boss")
        self.assertEqual(code, 200)
        mpd = json.loads(body.decode("utf-8"))
        self.assertEqual(mpd["model"]["biome"], "crypt")

        code, mprev = self._post("/api/map/preview", {"id": "crypt_boss"})
        self.assertEqual(code, 200)
        self.assertGreaterEqual(len(mprev["floors"]), 1)

        code, body = self._get("/api/study/overview")
        self.assertEqual(code, 200)
        sov = json.loads(body.decode("utf-8"))
        self.assertEqual(len(sov["domains"]), 7)

        code, body = self._get("/api/study/domain?domain=sprites")
        self.assertEqual(code, 200)
        sdom = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(len(sdom["bands"]), 2)

        code, body = self._get("/static/sprites.js")
        self.assertEqual(code, 200)
        self.assertIn(b"ForgeSprites", body)

        code, body = self._get("/api/sprites/overview")
        self.assertEqual(code, 200)
        spov = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(spov["counts"]["all"], 40)
        self.assertIn("ghoulshaman", spov["excluded_refs"])

        code, body = self._get("/api/sprites/list?status=all")
        self.assertEqual(code, 200)
        spl = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(spl["total"], 40)

        code, body = self._get("/api/sprites/detail?slug=necromancer_m")
        self.assertEqual(code, 200)
        spdet = json.loads(body.decode("utf-8"))
        self.assertEqual(spdet["magenta_px"], 0)
        self.assertEqual(len(spdet["swatches"]), 4)

        code, body = self._get("/api/sprites/frame?slug=necromancer_m&mode=walk&dir=S&frame=0")
        self.assertEqual(code, 200)
        self.assertTrue(body.startswith(b"\x89PNG\r\n\x1a\n"))

        code, body = self._get("/api/pair/browse?kind=outfits&page=1")
        self.assertEqual(code, 200)
        spair = json.loads(body.decode("utf-8"))
        self.assertFalse(spair["pair_status"]["available"])
        self.assertEqual(spair["total"], 0)
        self.assertEqual(self._get("/api/pair/thing?kind=outfits&id=1")[0], 404)
        self.assertEqual(self._get("/api/pair/browse?kind=x")[0], 404)


class ConnectionTests(HttpApiTests):
    """what another site can reach through the owner's browser"""

    test_endpoints_and_security = None  # type: ignore[assignment]

    def raw(self, *parts: str) -> bytes:
        """sends it all on one connection and reads until the Forge closes it"""
        with socket.create_connection(("127.0.0.1", self.port), timeout=10) as s:
            s.sendall("".join(parts).encode())
            out = b""
            while True:
                try:
                    got = s.recv(65536)
                except TimeoutError:
                    self.fail("the connection stays open")
                if not got:
                    return out
                out += got

    def ask(self, path: str, body: str = "", method: str = "POST", host: str = "", **more: str) -> str:
        head = {"Host": host or f"127.0.0.1:{self.port}", **{k.replace("_", "-"): v for k, v in more.items()}}
        if "Content-Length" not in head and "Transfer-Encoding" not in head:
            head["Content-Length"] = str(len(body))
        return f"{method} {path} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in head.items()) + "\r\n" + body

    def test_a_refused_body_is_never_the_next_request(self) -> None:
        self.app.cfg.lang = "pt-BR"
        self.cfg_path.unlink(missing_ok=True)
        inner = self.ask("/api/config", '{"lang": "en"}')
        chunked = f"{len(inner):x}\r\n{inner}\r\n0\r\n\r\n"
        for code, text in (
            (403, self.ask("/api/x", inner, Origin="https://evil.example")),
            (403, self.ask("/api/x", inner, Origin="null")),
            (403, self.ask("/api/x", inner, host="evil.example")),
            (403, self.ask("/api/status", inner, method="GET", host="evil.example")),
            (200, self.ask("/static/lang.js", inner, method="GET")),
            (400, self.ask("/api/x", inner, Content_Length=str(11 << 20))),
            (400, self.ask("/api/x", inner, Content_Length="x")),
            (400, self.ask("/api/study/import?filename=a.png", inner, Content_Length=str(65 << 20))),
            (400, self.ask("/api/sound/upload", inner, Content_Length=str(65 << 20))),
            (400, self.ask("/api/editor/upload", inner, Content_Length=str(513 << 20))),
            (404, self.ask("/api/x", chunked, Transfer_Encoding="chunked")),
        ):
            if int(re.search(r"Content-Length: (\d+)|$", text)[1] or 0) > len(text):  # the rest never comes
                with socket.create_connection(("127.0.0.1", self.port), timeout=10) as s:
                    s.sendall(text.encode())
                    s.shutdown(socket.SHUT_WR)
                    got = b""
                    while chunk := s.recv(65536):
                        got += chunk
            else:
                got = self.raw(text)
            self.assertEqual(re.findall(rb"HTTP/1\.1 (\d+)", got), [str(code).encode()], text[:80])
            self.assertIn(b"Connection: close", got)
            self.assertEqual((self.app.cfg.lang, self.cfg_path.exists()), ("pt-BR", False), text[:80])

    def test_only_this_computers_names(self) -> None:
        for host, code in ((f"localhost:{self.port}", 200), ("127.0.0.1", 200), ("evil.example", 403), ("127.0.0.1.evil.example", 403), ("[", 403)):
            got = self.raw(self.ask("/api/config", method="GET", host=host, Connection="close"))
            self.assertIn(f"HTTP/1.1 {code} ".encode(), got, host)
        self.assertIn(b" 403 ", self.raw("GET /api/config HTTP/1.0\r\n\r\n"), "no name at all")

    def test_the_page_keeps_its_connection(self) -> None:
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        con.connect()
        first = con.sock
        for method, path, body in (("GET", "/", None), ("POST", "/api/npcs/validate", "{}"), ("GET", "/static/forge.js", None), ("POST", "/api/undo", "")):
            con.request(method, path, body, {"Origin": f"http://127.0.0.1:{self.port}"})
            con.getresponse().read()
            self.assertIs(con.sock, first, path)
        con.close()

    def test_a_big_refused_upload_still_reads_the_answer(self) -> None:
        body = b"x" * ((64 << 20) + 1)
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        con.request("POST", "/api/sound/upload", body)
        self.assertIn("64 MB", json.loads(con.getresponse().read())["error"])
        con.close()


class ClosedPageTests(unittest.TestCase):
    """a page closed before its answer (owner 2026-12-27, WinError 10053): the setting is saved, no traceback, the Forge goes on"""

    def _save_and_leave(self, fault: BaseException) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "forge.json"
            server, app = forge_srv.create_server(port=0, config_path=path, cfg=ForgeConfig(repo_dir=str(REPO_DIR)))
            app.rebuild_state = lambda: None
            handler, done = server.RequestHandlerClass, threading.Event()
            plain, stop = handler._send_bytes, server.shutdown_request

            def gone(*_a, **_k):
                raise fault

            def finished(request):
                stop(request)
                done.set()

            handler._send_bytes, server.shutdown_request = gone, finished
            threading.Thread(target=server.serve_forever, daemon=True).start()
            port, err = server.server_address[1], io.StringIO()
            try:
                with contextlib.redirect_stderr(err):
                    body = b'{"lang": "en"}'
                    with socket.create_connection(("127.0.0.1", port), timeout=20) as s:
                        s.sendall(b"POST /api/config HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n%s" % (len(body), body))
                        self.assertTrue(done.wait(20))
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["lang"], "en")
                handler._send_bytes = plain
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/sync/boot", timeout=20) as r:
                    self.assertEqual(r.status, 200)
            finally:
                server.shutdown()
                server.server_close()
            return err.getvalue()

    def test_closed_page_is_no_error(self) -> None:
        for fault in (ConnectionAbortedError(10053, "aborted"), ConnectionResetError(10054, "reset"), BrokenPipeError(32, "pipe")):
            self.assertEqual(self._save_and_leave(fault), "")

    def test_a_real_fault_is_still_shown(self) -> None:
        self.assertIn("RuntimeError: broken", self._save_and_leave(RuntimeError("broken")))


class BaseMonsterPicturesTests(unittest.TestCase):
    """monsters of the base and their colours (owner 2026-12-27: empty squares and white monsters in the list)"""

    XML = '<monsters>\n<!-- <monster name="Abyssal Crab" file="monsters/old.xml"/> -->\n<monster name="Abyssal Crab" file="monsters/crab.xml"/>\n<monster name="Akhenoc" file="monsters/akh.xml"/>\n</monsters>'

    def test_looks_come_from_the_games_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mdir = Path(tmp) / "base" / "monster"
            (mdir / "monsters").mkdir(parents=True)
            (mdir / "lua").mkdir()
            (mdir / "monsters.xml").write_text(self.XML, encoding="utf-8")
            (mdir / "monsters" / "crab.xml").write_text('<monster name="Abyssal Crab" race="blood" experience="55" speed="200"><level min="10" max="20"/><health now="90" max="95"/><!-- <look type="1"/> --><look type="112" head="79" body="3" legs="4" feet="5" addons="1"/></monster>', encoding="utf-8")
            (mdir / "monsters" / "akh.xml").write_text('<monster name="Akhenoc" experience="1"><health max="7"/><look typeex="1551"/></monster>', encoding="utf-8")
            (mdir / "lua" / "a.lua").write_text('local t = Game.createMonsterType("Aethergrim")\nmonster.outfit = {\n\t-- lookType = 9,\n\tlookType = 1031,\n\tlookHead = 12,\n\tlookFeet = 94\n}\nmonster.maxHealth = 24000\nmonster.race = "undead"\n', encoding="utf-8")
            (mdir / "lua" / "b.lua").write_text('local t = Game.createMonsterType("Seldrith\'s Greed")\nlookType = 40\nmonster.health = 12\nmonster.maxHealth = monster.health\n', encoding="utf-8")
            items = ItemsIndex(REPO_DIR, None)
            store = MonsterStore(ForgeConfig(repo_dir=str(REPO_DIR), base_dir=str(Path(tmp) / "base")), items, OwnershipMap(REPO_DIR), cl.load_closed_lists(REPO_DIR))
        crab = store.entries["base:abyssal_crab"]
        self.assertEqual([crab[k] for k in ("look_type", "health", "experience", "speed", "race", "level")], [112, 95, 55, 200, "blood", 15])
        self.assertEqual(store.picture_of("abyssal crab"), {"type": 112, "head": 79, "body": 3, "legs": 4, "feet": 5, "addons": 1, "item": 0})
        self.assertEqual((store.picture_of("Akhenoc")["type"], store.picture_of("Akhenoc")["item"]), (0, 1551))
        grim = store.picture_of("base:aethergrim")
        self.assertEqual((grim["type"], grim["head"], grim["feet"], store.entries["base:aethergrim"]["health"]), (1031, 12, 94, 24000))
        self.assertEqual(store.detail("base:abyssal_crab")["model"]["look"]["head"], "79")
        self.assertEqual((store.picture_of("Seldrith's Greed")["type"], store.entries["base:seldrith_s_greed"]["health"]), (40, 12))
        egg = store.picture_of("Ancestral Egg")  # one of ours, with colours in its file
        self.assertTrue(egg["type"] and egg["legs"])
        self.assertIsNone(store.picture_of("nobody"))


class UndoTests(unittest.TestCase):
    """a file that changed after the save stays as it is"""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.repo = self.dir / "repo"
        for rel in ("server/data", "client/overlay/modules/client_chaos_locale", "client/tools/sprites/art_import/forge_objects", "server/tools/areaplan"):
            shutil.copytree(REPO_DIR / rel, self.repo / rel)
        old = ForgeConfig.backups_dir
        ForgeConfig.backups_dir = lambda _s: self.dir / "bak"  # type: ignore[method-assign]
        self.addCleanup(setattr, ForgeConfig, "backups_dir", old)
        self.server, self.app = forge_srv.create_server(port=0, config_path=self.dir / "forge.json", cfg=ForgeConfig(repo_dir=str(self.repo)))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(f"http://127.0.0.1:{self.server.server_address[1]}{path}", data=json.dumps(body).encode(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return json.loads(e.read())

    def monster(self) -> Path:
        mid = "xml:captain_bloodbeard.xml"
        model = self.app.monsters.detail(mid)["model"]
        model["root"]["speed"] = str(int(model["root"]["speed"]) + 3)
        got = self.post("/api/monsters/save", {"id": mid, "model": model})
        self.assertTrue(got["ok"] and got["changed"], got)
        return Path(self.app.monsters.entries[mid]["file_path"])

    def test_a_monster_after_the_settings(self) -> None:
        path = Path(self.app.monsters.entries["xml:captain_bloodbeard.xml"]["file_path"])
        before = path.read_bytes()
        self.monster()
        self.assertTrue(self.post("/api/config", {"lang": "en"})["ok"])
        got = self.post("/api/undo", {})
        self.assertEqual((got.get("ok"), got.get("undo_count"), path.read_bytes() == before), (True, 0, True), got)
        self.assertFalse(self.post("/api/undo", {})["ok"])

    def test_a_file_that_moved_on(self) -> None:
        c = self.app.configs.file("cards_config.lua")
        saves = {
            "config": lambda: (c.path, self.app.record_undo("config", c.write(c.text(), c.text() + "-- forge\n", "config_save"))),
            "monster": lambda: (self.monster(), None),
            "text": lambda: self._text(),
            "map": lambda: self._map(),
            "plan": lambda: self._plan(),
        }
        for n, (kind, save) in enumerate(saves.items(), 1):
            path = save()[0]
            self.assertEqual(self.app.undo_count(), n, kind)
            mine = path.read_bytes() + b"\n"
            path.write_bytes(mine)
            got = self.post("/api/undo", {})
            self.assertIn("mudou depois", got.get("error", ""), kind)
            self.assertEqual((path.read_bytes() == mine, self.app.undo_count()), (True, n), kind)
        # taken back by hand, each one is undone again, the last first
        for kind, path in reversed(self.paths()):
            path.write_bytes(path.read_bytes()[:-1])
            got = self.post("/api/undo", {})
            self.assertTrue(got.get("ok"), (kind, got))
        self.assertEqual(self.app.undo_count(), 0)

    def paths(self):
        return [(kind, Path(p["files"][0]["path"])) for kind, p in self.app.undo_history]

    def _text(self):
        t = self.app.texts
        row = t.list_texts(source="client", page=1, page_size=5)["items"][0]
        got = self.post("/api/texts/save", {"source": "client", "key": row["key"], "pt": row["pt"] + " x"})
        self.assertTrue(got["ok"] and got["changed"], got)
        return t._file_path("client"), None

    def _map(self):
        got = self.post("/api/map/create", {"id": "undo_area", "source_id": "crypt_boss"})
        self.assertTrue(got["ok"], got)
        return self.repo / "server/tools/areaplan/plans/undo_area.json", None

    def _plan(self):
        """the makers of core/file_plan.py share one save and one undo"""
        from core.file_plan import FilePlan
        rel = "server/data/lib/undo_new.lua"
        store = FilePlan(self.app.cfg, self.app.configs)
        store.KIND = "news"
        store.plan = lambda _b: {"files": {rel: (None, "return 1\n")}, "problems": [], "name": "x"}  # type: ignore[method-assign]
        self.app.plans["news"] = store
        self.app.record_undo("news", store.save({"sha": store.diff({})["sha"]})["undo_entry"])
        return self.repo / rel, None

    def test_all_files_or_none(self) -> None:
        from core.undo import put_back, seal
        a, b = self.dir / "a", self.dir / "b"
        a.write_text("new"), b.write_text("new")
        e = seal({"files": [{"path": str(p), "old_bytes": b"old", "existed": True} for p in (a, b)]})
        a.write_text("mine")
        with self.assertRaises(ValueError):
            put_back(e["files"], self.dir)
        self.assertEqual((a.read_text(), b.read_text()), ("mine", "new"))
        a.write_text("old")  # already as before
        self.assertEqual(put_back(e["files"], self.dir), [str(b)])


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


class Phase3SpellsTests(unittest.TestCase):
    def test_all_361_spells_round_trip_byte_exact(self) -> None:
        raw = (REPO_DIR / "server/data/spells/chaos/spells_chaos.xml").read_text(encoding="utf-8")
        entries = sx.parse_spells_xml(raw)
        self.assertEqual(len(entries), 361)
        for e in entries:
            self.assertEqual(sx.apply_spell_edit(raw, e["spellid"], e), raw)

    def test_surgical_and_raw_spell_edit_preserve_neighbors(self) -> None:
        raw = (REPO_DIR / "server/data/spells/chaos/spells_chaos.xml").read_text(encoding="utf-8")
        e200 = sx.find_spell_entry(raw, 200)
        e201 = sx.find_spell_entry(raw, 201)
        self.assertIsNotNone(e200)
        self.assertIsNotNone(e201)
        mod = {"spellid": 200, "attrs": dict(e200["attrs"], mana="77"), "vocations": list(e200["vocations"])}
        out = sx.apply_spell_edit(raw, 200, mod)
        self.assertIn('mana="77"', out)
        self.assertIn(e201["raw_block"], out)
        with self.assertRaises(ValueError):
            sx.validate_raw_spell_xml('<instant spellid="999" name="Wrong" />', 200)

    def test_safe_ast_evaluator(self) -> None:
        self.assertIsNone(_safe_eval_expr("__import__('os').system('id')", 100, 10))
        lo, avg, hi = _eval_min_avg_max("avg(l+ML*2.5+23,l+ML*4.15+40)*1.2", 500, 80)
        self.assertIsNotNone(avg)
        self.assertLess(lo, avg)
        self.assertGreater(hi, avg)

    def test_spell_store_save_create_and_undo_in_temp(self) -> None:
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        store = SpellStore(cfg)
        self.assertEqual(len(store.player_spells), 361)
        self.assertGreaterEqual(len(store.monster_builtins), 30)
        self.assertGreaterEqual(len(store.previews_by_id), 300)
        det = store.detail(200, "player")
        self.assertTrue(det["script_meta"]["exists"])
        self.assertTrue(det["preview"])
        bad = store.validate_entry({"spellid": 200, "attrs": {"name": "X", "words": "a", "group": "attack", "level": "10", "mana": "10", "cooldown": "1000", "params": "1", "selftarget": "1"}, "vocations": ["Mystic"]})
        self.assertFalse(bad["ok"])

        with tempfile.TemporaryDirectory(prefix="forge_spell_test_") as td:
            trepo = Path(td) / "repo"
            sdir = trepo / "server/data/spells/chaos"
            sdir.mkdir(parents=True)
            orig_bytes = (REPO_DIR / "server/data/spells/chaos/spells_chaos.xml").read_bytes()
            sxml = sdir / "spells_chaos.xml"
            sxml.write_bytes(orig_bytes)
            for rel in ("server/tools", "client/overlay"):
                dst = trepo / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.symlink_to(REPO_DIR / rel)
            for item in (REPO_DIR / "server/data/spells").iterdir():
                if item.name != "chaos":
                    (trepo / "server/data/spells" / item.name).symlink_to(item)
            tcfg = ForgeConfig(repo_dir=str(trepo))
            tstore = SpellStore(tcfg)

            tdet = tstore.detail(200, "player")
            mod = json.loads(json.dumps(tdet["entry"]))
            mod["attrs"]["mana"] = "88"
            saved = tstore.save_spell(200, entry=mod)
            self.assertTrue(saved["ok"] and saved["changed"] and Path(saved["backup"]).is_file())
            self.assertIn(b'mana="88"', sxml.read_bytes())
            tstore.restore_undo_entry(saved["undo_entry"])
            self.assertEqual(sxml.read_bytes(), orig_bytes)

            nxt = tstore.next_free_id()["next_spell_id"]
            new_sp = {
                "spellid": nxt,
                "attrs": {
                    "group": "attack", "name": "Forge Spark", "words": "kah forge spark",
                    "level": "120", "mana": "90", "premium": "0", "cooldown": "5000",
                    "groupcooldown": "2000", "needlearn": "0", "script": "chaos/sorcerer/frost_nova.lua",
                },
                "vocations": ["Mystic"],
            }
            dry = tstore.create_spell(new_sp, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertEqual(sxml.read_bytes(), orig_bytes)
            cr = tstore.create_spell(new_sp, dry_run=False)
            self.assertTrue(cr["ok"])
            self.assertIn(b"Forge Spark", sxml.read_bytes())
            tstore.restore_undo_entry(cr["undo_entry"])
            self.assertEqual(sxml.read_bytes(), orig_bytes)


class Phase3VocationsCalcTests(unittest.TestCase):
    def test_vocations_overview_systems_and_combat_calc(self) -> None:
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        vstore = VocationsStore(cfg)
        ov = vstore.overview(levels="50,200,500,1500")
        self.assertEqual(len(ov["vocations"]), 21)
        self.assertEqual(len(ov["lines"]), 7)
        self.assertEqual(ov["levels"], [50, 200, 500, 1500])
        self.assertIn("1500", ov["medians"])

        syss = vstore.systems_overview()["systems"]
        self.assertEqual(len(syss), 10)
        for s in syss:
            self.assertTrue(s["config_exists"], s["key"])
            self.assertTrue(s["model_exists"], s["key"])

        sim = vstore.calculate_combat("Juggernaut", 500, 70, "", 5)
        self.assertGreater(sim["player"]["hp"], 5000)
        self.assertGreater(sim["player"]["dps_1t"], 0)
        self.assertGreater(sim["combat"]["xp_per_hour"], 0)
        self.assertEqual(len(sim["curves"]), 9)


class Phase4NpcsTests(unittest.TestCase):
    def test_all_npc_xmls_round_trip_byte_exact(self) -> None:
        files = sorted((REPO_DIR / "server/data/npc").glob("*.xml"))
        self.assertGreaterEqual(len(files), 31)
        for p in files:
            raw = p.read_text(encoding="utf-8")
            parsed = nx.parse_npc_xml(raw)
            self.assertEqual(nx.apply_npc_edit(raw, parsed), raw, p.name)

    def test_quotes_and_ampersands_survive_a_second_save(self) -> None:
        name = 'Salt "&" <steel>'
        raw = (REPO_DIR / "server/data/items/chaos_items.xml").read_text(encoding="utf-8")
        for weight in ("100", "200"):
            e = dict(ix.find_item_entry(raw, 8209), name=name, attributes=[{"key": "description", "value": name}, {"key": "weight", "value": weight}])
            raw = ix.apply_item_edit(raw, 8209, e if weight == "100" else dict(e, name=ix.find_item_entry(raw, 8209)["name"], attributes=[ix.find_item_entry(raw, 8209)["attributes"][0], e["attributes"][1]]))
        self.assertEqual((ix.find_item_entry(raw, 8209)["name"], ix.find_item_entry(raw, 8209)["attributes"][0]["value"]), (name, name))
        self.assertEqual(ix.apply_item_edit(raw, 8209, ix.find_item_entry(raw, 8209)), raw)
        raw = (REPO_DIR / "server/data/spells/chaos/spells_chaos.xml").read_text(encoding="utf-8")
        for mana in ("101", "102"):
            e = sx.find_spell_entry(raw, 200)
            raw = sx.apply_spell_edit(raw, 200, dict(e, attrs=dict(e["attrs"], name=name if mana == "101" else e["attrs"]["name"], mana=mana), vocations=[name] if mana == "101" else e["vocations"]))
        self.assertEqual((sx.find_spell_entry(raw, 200)["attrs"]["name"], sx.find_spell_entry(raw, 200)["vocations"]), (name, [name]))
        raw = '<npc name="A" script="a.lua" walkinterval="0">\n\t<health now="100" max="100"/>\n\t<look type="1"/>\n\t<parameters>\n\t\t<parameter key="message_greet" value="x"/>\n\t</parameters>\n</npc>\n'
        for step in range(2):
            e = nx.parse_npc_xml(raw)
            raw = nx.apply_npc_edit(raw, dict(e, name=name if not step else e["name"], parameters=[{"key": "message_greet", "value": name}] if not step else [*e["parameters"], {"key": "k", "value": "v"}], look=dict(e["look"], type=str(step + 5))))
        self.assertEqual((nx.parse_npc_xml(raw)["name"], nx.parse_npc_xml(raw)["parameters"][0]["value"]), (name, name))

    def test_npc_gold_loop_validation_and_temp_save_undo(self) -> None:
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        store = NpcStore(cfg)
        bad = store.validate_entry({
            "name": "Test Merchant",
            "script": "",
            "look": {"type": "128"},
            "parameters": [
                {"key": "shop_buyable", "value": "rope,2120,10"},
                {"key": "shop_sellable", "value": "rope,2120,15"},
            ],
        })
        self.assertFalse(bad["ok"])

        with tempfile.TemporaryDirectory(prefix="forge_npc_test_") as td:
            trepo = Path(td) / "repo"
            ndir = trepo / "server/data/npc"
            ndir.mkdir(parents=True)
            src = REPO_DIR / "server/data/npc/Loot Buyer.xml"
            dst = ndir / "Loot Buyer.xml"
            orig_bytes = src.read_bytes()
            dst.write_bytes(orig_bytes)
            (ndir / "scripts").symlink_to(REPO_DIR / "server/data/npc/scripts")
            tstore = NpcStore(ForgeConfig(repo_dir=str(trepo)))
            det = tstore.detail("Loot Buyer.xml")
            mod = json.loads(json.dumps(det["entry"]))
            mod["walkinterval"] = "1500"
            saved = tstore.save_npc("Loot Buyer.xml", entry=mod)
            self.assertTrue(saved["ok"] and saved["changed"] and Path(saved["backup"]).is_file())
            self.assertIn(b'walkinterval="1500"', dst.read_bytes())
            tstore.restore_undo_entry(saved["undo_entry"])
            self.assertEqual(dst.read_bytes(), orig_bytes)


class Phase4QuestsTextsIdsTests(unittest.TestCase):
    def test_quests_texts_and_ids_core(self) -> None:
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        qstore = QuestsStore(cfg)
        counts = qstore.overview()["counts"]
        self.assertEqual(counts["mainquest"], 1)
        self.assertEqual(counts["tales"], 37)
        self.assertEqual(counts["campaign"], 1)
        self.assertEqual(counts["spellquest"], 3)
        self.assertEqual(counts["ascension"], 1)

        self.assertIsNotNone(check_placeholders("You gain %d gold.", "Você ganhou %s de ouro."))
        self.assertIsNone(check_placeholders("Bring me {trade}.", "Traga {troco}."))

        istore = IdsStore(cfg)
        ov = istore.overview()
        self.assertEqual(len(ov["storage_collisions"]), 0)
        self.assertEqual(len(ov["opcode_collisions"]), 0)
        lua = testskip.which("luajit") or testskip.which("lua5.3")
        if lua:  # the list is what the server has, also the numbers given after the first table
            code = 'setmetatable(_G, {__index = function(t, k) if type(k) == "string" and k:match("^[A-Z_0-9]+$") then return 1 end end}) pcall(dofile, "data/scripts/chaos/chaos_constants.lua") for _, v in pairs(ChaosOpcodes) do print(v) end'
            got = subprocess.run([lua, "-e", code], cwd=REPO_DIR / "server", capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.split()
            self.assertEqual(sorted(map(int, got)), [o["opcode"] for o in ov["opcodes"]])
        texts = [p.read_text(encoding="utf-8", errors="replace") for d in ("scripts/chaos", "lib") for p in (REPO_DIR / "server/data" / d).rglob("*.lua")]
        for n in range(ov["next_aid"], ov["next_aid"] + 10):
            self.assertFalse(any(str(n) in t for t in texts), n)
        self.assertIn(("aid.arena", 47202), [(a["key"], a["start"]) for a in ov["aids"]])
        cal = istore.calendar_overview()
        self.assertEqual(cal["timezone"], "UTC-3")
        self.assertEqual(len(cal["minievents_slots"]), 9)

        with tempfile.TemporaryDirectory(prefix="forge_p4_test_") as td:
            trepo = Path(td) / "repo"
            (trepo / "server/data/scripts/chaos").mkdir(parents=True)
            (trepo / "server/tests").mkdir(parents=True)
            (trepo / "server/README.md").write_text(
                (REPO_DIR / "server/README.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (trepo / "server/data/scripts/chaos/chaos_constants.lua").write_text(
                (REPO_DIR / "server/data/scripts/chaos/chaos_constants.lua").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            ti = IdsStore(ForgeConfig(repo_dir=str(trepo)))
            dry = ti.scaffold_revscript("ember_demo", storage_size=10, need_opcode=True, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertFalse((trepo / "server/data/scripts/chaos/ember_demo_core.lua").exists())
            cr = ti.scaffold_revscript("ember_demo", storage_size=10, need_opcode=True, dry_run=False)
            self.assertTrue(cr["ok"])
            self.assertTrue((trepo / "server/data/scripts/chaos/ember_demo_core.lua").is_file())
            ti.restore_undo_entry(cr["undo_entry"])
            self.assertFalse((trepo / "server/data/scripts/chaos/ember_demo_core.lua").exists())

            # Text save + undo in temp copy
            i18n_dst = trepo / "server/data/scripts/chaos/i18n_strings.lua"
            orig_i18n = (REPO_DIR / "server/data/scripts/chaos/i18n_strings.lua").read_bytes()
            i18n_dst.write_bytes(orig_i18n)
            tt = TextsStore(ForgeConfig(repo_dir=str(trepo)))
            bad_t = tt.save_text("server", "Your spouse is %s.", "Cônjuge %d.")
            self.assertFalse(bad_t["ok"])
            ok_t = tt.save_text("server", "Your spouse is %s.", "Seu parceiro é %s.")
            self.assertTrue(ok_t["ok"] and ok_t["changed"])
            self.assertIn("Seu parceiro é %s.".encode("utf-8"), i18n_dst.read_bytes())
            tt.restore_undo_entry(ok_t["undo_entry"])
            self.assertEqual(i18n_dst.read_bytes(), orig_i18n)


def _make_tiny_png(path: Path, width: int = 64, height: int = 64) -> None:
    def _chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            if 4 <= x < 10 and 4 <= y < 10:
                rows.extend((250, 235, 190))  # bright hotspot
            elif y < 32:
                rows.extend((92, 82, 68))  # open floor
            else:
                rows.extend((32, 28, 24))  # dark wall
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(rows))) + _chunk(b"IEND", b"")
    path.write_bytes(raw)


def _make_tiny_otbm(path: Path, pickup_id: int = 8209, decor_id: int = 1285) -> None:
    def _esc(buf: bytes) -> bytes:
        out = bytearray()
        for b in buf:
            if b in (0xFD, 0xFE, 0xFF):
                out.append(0xFD)
            out.append(b)
        return bytes(out)

    def _node(ntype: int, payload: bytes, children: list[bytes] | None = None) -> bytes:
        body = bytes([ntype]) + _esc(payload)
        for ch in (children or []):
            body += ch
        return b"\xFE" + body + b"\xFF"

    tile_payload = bytes([1, 2]) + bytes([9]) + struct.pack("<H", 103) + bytes([9]) + struct.pack("<H", pickup_id) + bytes([9]) + struct.pack("<H", decor_id)
    area = _node(4, struct.pack("<HHB", 100, 100, 7), [_node(5, tile_payload)])
    root = _node(0, struct.pack("<IHHII", 2, 1024, 1024, 3, 57), [_node(2, b"", [area])])
    path.write_bytes(b"\x00\x00\x00\x00" + root)


class Phase5MapPngLearnTests(unittest.TestCase):
    def test_pure_stdlib_png_and_otbm_pickupable(self) -> None:
        with tempfile.TemporaryDirectory(prefix="forge_png_test_") as td:
            p_png = Path(td) / "sample_map.png"
            _make_tiny_png(p_png, 64, 64)
            prof = mpl.learn_image(p_png, sqm_px=32)
            self.assertEqual(prof["priority"], "lower")
            self.assertEqual(prof["badge"], "aprendido")
            self.assertGreater(prof["floor_wall_contrast"], 40)
            self.assertGreater(len(prof["palette_top"]), 1)
            self.assertGreater(prof["light_points_per100"], 0)

            agg = mpl.aggregate_png_profiles([prof])
            self.assertEqual(agg["count"], 1)
            self.assertIn("floor_wall_contrast", agg["metrics"])

            p_otbm = Path(td) / "sample.otbm"
            _make_tiny_otbm(p_otbm, pickup_id=8209, decor_id=1285)
            rep = mpl.inspect_otbm_pickupable(p_otbm, pickupable_ids={8209})
            self.assertEqual(rep["priority"], "primary")
            self.assertEqual(rep["tiles"], 1)
            self.assertEqual(rep["pickupable_ignored"], 1)
            self.assertEqual(rep["crops_est"], 1)


class Phase5MapStoreTests(unittest.TestCase):
    def test_overview_preview_and_2seed_rank(self) -> None:
        ms = MapStore(ForgeConfig(repo_dir=str(REPO_DIR)))
        ov = ms.overview()
        self.assertEqual(len(ov["subtabs"]), 12)
        self.assertGreaterEqual(ov["counts"]["schema_fields"], 35)
        self.assertGreaterEqual(ov["counts"]["total"], 90)
        det = ms.get_plan("crypt_boss")
        self.assertTrue(det["validation"]["ok"])
        prev = ms.preview_plan("crypt_boss")
        self.assertGreaterEqual(len(prev["floors"]), 1)
        self.assertGreater(prev["stats"]["walkable"], 100)
        rk = ms.rank_seeds("crypt_boss", n=2)
        self.assertEqual(rk["count"], 2)
        self.assertGreater(rk["cards"][0]["thumb_w"], 0)

    def test_create_save_and_undo_in_temp_repo(self) -> None:
        with tempfile.TemporaryDirectory(prefix="forge_map_test_") as td:
            trepo = Path(td) / "repo"
            ap = trepo / "server/tools/areaplan"
            for sub in ("plans", "examples", "styles", "world_profiles", "prefabs", "rooms", "world/examples"):
                (ap / sub).mkdir(parents=True)
            (ap / "schema.json").write_bytes((REPO_DIR / "server/tools/areaplan/schema.json").read_bytes())
            src = REPO_DIR / "server/tools/areaplan/examples/crypt_boss.json"
            (ap / "examples/crypt_boss.json").write_bytes(src.read_bytes())
            cfg = ForgeConfig(repo_dir=str(trepo))
            bak_dir = Path(td) / "backups"
            cfg.backups_dir = lambda: bak_dir  # type: ignore[method-assign]
            ms = MapStore(cfg)
            cr = ms.create_plan("ember_test_area", source_id="crypt_boss")
            self.assertTrue(cr["ok"])
            dst = ap / "plans/ember_test_area.json"
            self.assertTrue(dst.is_file())
            mod = json.loads(dst.read_text(encoding="utf-8"))
            mod["notes"] = "phase5 unit test"
            sv = ms.save_plan("ember_test_area", mod)
            self.assertTrue(sv["ok"] and (bak_dir / sv["backup"]).is_file())
            ms.restore_undo_entry(sv["undo_entry"])
            self.assertNotIn("phase5 unit test", dst.read_text(encoding="utf-8"))
            ms.restore_undo_entry(cr["undo_entry"])
            self.assertFalse(dst.exists())


class Phase5StudyStoreTests(unittest.TestCase):
    def test_all_7_domains_and_profile_save_undo(self) -> None:
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        ms = MapStore(cfg)
        ns = NpcStore(cfg)
        ts = TextsStore(cfg)
        ss = StudyStore(cfg, maps=ms, npcs=ns, texts=ts)
        ov = ss.overview()
        self.assertEqual(len(ov["domains"]), 7)
        for d in DOMAIN_ORDER:
            res = ss.analyze_domain(d, use_cache=True)
            self.assertIn("summary", res)
            self.assertIn("bands", res)
            self.assertIn("sources", res)
            self.assertIn("anomalies", res)

        # Save/undo profile in isolated data dir via monkeypatch.
        with tempfile.TemporaryDirectory(prefix="forge_study_test_") as td:
            orig_data = cfg.data_dir
            orig_bak = cfg.backups_dir
            cfg.data_dir = lambda: Path(td) / "data"  # type: ignore[method-assign]
            cfg.backups_dir = lambda: Path(td) / "bak"  # type: ignore[method-assign]
            try:
                diff = ss.diff_profile("sprites")
                self.assertTrue(diff["changed"])
                sv = ss.save_profile("sprites")
                self.assertTrue(sv["ok"])
                pf = Path(td) / "data/sprite_profile.json"
                self.assertTrue(pf.is_file())
                ss.restore_undo_entry(sv["undo_entry"])
                self.assertFalse(pf.exists())
            finally:
                cfg.data_dir = orig_data  # type: ignore[method-assign]
                cfg.backups_dir = orig_bak  # type: ignore[method-assign]


class Phase6ObdAndPngTests(unittest.TestCase):
    def test_png_and_obd_v2_round_trip(self) -> None:
        w, h = 64, 64
        rgba = bytearray(w * h * 4)
        for y in range(h):
            for x in range(w):
                if 16 <= x < 48 and 12 <= y < 56:
                    i = (y * w + x) * 4
                    rgba[i : i + 4] = bytes((214, 162, 74, 255))
        png = oe.encode_png_rgba(w, h, bytes(rgba))
        dw, dh, drgba = oe.decode_png_rgba(png)
        self.assertEqual((dw, dh), (w, h))
        self.assertEqual(drgba, bytes(rgba))

        frames = [(w, h, bytes(rgba)) for _ in range(4)]
        blob = oe.build_obd_v2(2, 2, 1, 4, 1, 1, frames, category="outfit", client_version=1098)
        meta = oe.verify_obd_v2(blob)
        self.assertEqual(meta["obd_version"], 200)
        self.assertEqual(meta["client_version"], 1098)
        self.assertEqual(meta["category"], "outfit")
        self.assertEqual(meta["sprite_count"], 16)


class Phase6SpriteStudioTests(unittest.TestCase):
    def test_catalog_exporters_annotation_and_undo(self) -> None:
        with tempfile.TemporaryDirectory(prefix="forge_spr_test_") as td:
            tp = Path(td)
            cfg = ForgeConfig(repo_dir=str(REPO_DIR))
            cfg.data_dir = lambda: tp / "data"  # type: ignore[method-assign]
            cfg.backups_dir = lambda: tp / "bak"  # type: ignore[method-assign]
            cfg.out_dir = lambda: tp / "out"  # type: ignore[method-assign]
            lists = cl.load_closed_lists(REPO_DIR)
            ss = SpriteStudioStore(cfg, items_index=ItemsIndex(REPO_DIR), closed_lists=lists)
            for slug in ("necromancer_m", "crimsonlich", "plaguemedic", "ember_cultist_full"):
                self.assertIn(slug, ss.known_sprites, slug)
            self.assertNotIn("ghoulshaman", ss.overview()["golden_refs"])

            det = ss.detail("necromancer_m")
            self.assertEqual(det["magenta_px"], 0)
            self.assertEqual(len(det["swatches"]), 4)
            self.assertEqual(len(det["anchor"]), 2)

            # Update status, category, refine & undo
            u1 = ss.update_item("necromancer_m", {"status": "approved", "display_name": "Necro Test"})
            self.assertTrue(u1["ok"] and u1["item"]["status"] == "approved")
            c1 = ss.add_category("montarias")
            self.assertIn("montarias", c1["categories"])
            undo = ss.note_revision("ember_cultist_full", {"mode": "improve", "executor": "code_fix", "note": "x"})
            self.assertEqual(ss.detail("ember_cultist_full")["revisions"][0]["note"], "x")
            ss.restore_undo_entry(undo)
            self.assertEqual(ss.detail("ember_cultist_full")["revisions"], [])
            ss.restore_undo_entry(u1["undo_entry"])
            now = ss._load_catalog()
            self.assertNotIn("necromancer_m", now["items"])
            self.assertIn("montarias", now["categories"], "what was saved after it stays")
            u1 = ss.update_item("necromancer_m", {"status": "approved"})
            ss.update_item("necromancer_m", {"status": "rejected"})
            with self.assertRaisesRegex(ValueError, "mudou depois"):
                ss.restore_undo_entry(u1["undo_entry"])
            self.assertEqual(ss.detail("necromancer_m")["status"], "rejected")

            # One-click exporters (pure stdlib set)
            for kind in ("obd", "csv_row", "sheet_full", "sheet_small", "staircase", "preset", "metadata", "html"):
                ex = ss.export_sprite("necromancer_m", kind)
                self.assertTrue(ex["ok"], f"{kind}: {ex}")
                raw, _mime, fname = ss.read_export_file("necromancer_m", kind)
                self.assertGreater(len(raw), 10, fname)

            # Red-pen annotation save
            tiny = oe.encode_png_rgba(4, 4, bytes((255, 0, 0, 255)) * 16)
            durl = "data:image/png;base64," + base64.b64encode(tiny).decode("ascii")
            ann = ss.save_annotation("necromancer_m", durl)
            self.assertTrue(ann["ok"] and (tp / "out/sprites/necromancer_m/annotation.png").is_file())


class PairStoreTests(unittest.TestCase):
    """the pair browser on a small made-up pair"""

    @staticmethod
    def thing(tid, sprites=(1,), w=1, h=1, px=1, phases=1, flags=None, ms=None, groups=1):
        anim = (0, 0, 0, tuple(v for d in ms for v in (d, d))) if ms else None
        g = (w, h, 32, 1, px, 1, 1, phases, tuple(sprites), anim)
        return SimpleNamespace(id=tid, w=w, h=h, phases=phases, flags=flags or {}, groups=[g] * groups)

    def setUp(self) -> None:
        t = self.thing
        prov = SpriteProvider(REPO_DIR, None)
        prov._loaded = prov._available = True
        prov._dat = SimpleNamespace(
            items=[t(100, (0,)), t(101, flags={"light": (5, 206)}), t(102, (1, 2), phases=2, ms=(100, 300)), t(103)],
            outfits=[t(1, range(1, 5), px=4), t(2, (0,) * 4, px=4), t(3764, range(1, 5), px=4)], effects=[t(1), t(2, (0, 1, 0), phases=3)], missiles=[t(1), t(2)])
        prov._server_to_client = {2000: 101, 2001: 101, 9000: 102, 9001: 100}
        items = SimpleNamespace(base_ids={2000}, our_ids=set(), items={2000: {"name": "lamp"}})
        looks = SimpleNamespace(used_monsters={1: [{"name": "Rat"}]}, used_npcs={}, used_scripts={1: {"scripts/a.lua"}})
        self.pair = PairStore(ForgeConfig(repo_dir=str(REPO_DIR)), prov, items, looks)

    def ids(self, kind, **kw):
        return [r["id"] for r in self.pair.browse(kind, **kw)["items"]]

    def test_filters_and_search(self) -> None:
        d = self.pair.browse("items")
        self.assertEqual(d["counts"], {"all": 3, "moves": 1, "free": 1, "noxml": 1, "blank": 1})
        self.assertEqual([self.ids("items", only=o) for o in ("all", "moves", "free", "noxml", "blank")], [[101, 102, 103], [102], [103], [102], [100]])
        self.assertEqual((self.ids("items", query="lamp"), self.ids("items", query="2001"), self.ids("items", query="#103")), ([101], [101], [103]))
        self.assertEqual((self.ids("items", flag="light"), d["flags"]), ([101], [{"key": "light", "text": "luz"}]))
        self.assertEqual(self.ids("outfits", query="crimson lich"), [3764], "a look that waits for its pair has its monster's name")
        self.assertEqual(self.pair.browse("effects")["items"][0]["name"], "CONST_ME_DRAWBLOOD")
        self.assertEqual(self.pair.browse("missiles")["items"][0]["name"], "CONST_ANI_SPEAR")
        with self.assertRaises(KeyError):
            self.pair.browse("nada")

    def test_beside_another_pair(self) -> None:
        def sheets(prov, pictures):
            raw, offs = b"\0" * 16, []
            for p in pictures:
                offs.append(len(raw) if p else 0)
                raw += b"\xff\0\xff" + len(p).to_bytes(2, "little") + p if p else b""
            prov._spr = SimpleNamespace(m=raw, offs=offs, count=len(offs))
        t, here, there = self.thing, self.pair.sprites, SpriteProvider(REPO_DIR, None)
        sheets(here, [b"one", b"two", b"three", b"four"])
        sheets(there, [b"zero", b"one", b"two", b"three", b"four"])  # every picture one id further: nothing changed by that
        there._loaded = there._available = True
        there._dat = SimpleNamespace(items=[t(100, (0,)), t(101, (2,), flags={"light": (7, 206)}), t(102, (2, 4), phases=2, ms=(100, 300)), t(103, (0,))],
                                     outfits=[t(1, range(2, 6), px=4), t(2, range(2, 6), px=4)], effects=[t(1, (2,)), t(2, (0, 2, 0), phases=3)], missiles=[t(1, (2,)), t(2, (2,))])
        with tempfile.TemporaryDirectory() as tmp, mock.patch("core.pair_store.SpriteProvider", return_value=there):
            with self.assertRaises(ValueError):
                self.pair.compare(tmp)
            for n in ("Tibia.dat", "Tibia.spr"):
                (Path(tmp) / n).touch()
            r = self.pair.compare(f'"{tmp}"')
        self.assertEqual(r["kinds"]["items"], {"new": 1, "gone": 0, "art": 1, "form": 1})
        self.assertEqual(r["kinds"]["outfits"], {"new": 1, "gone": 1, "art": 0, "form": 0})
        self.assertEqual((r["kinds"]["effects"], r["kinds"]["missiles"]), ({"new": 0, "gone": 0, "art": 0, "form": 0},) * 2)
        self.assertEqual([(q["id"], q["how"]) for q in self.pair.differs("items")["items"]], [(101, "form"), (102, "art"), (103, "new")])
        self.assertEqual([q["id"] for q in self.pair.differs("outfits", "gone")["items"]], [2])
        self.pair.forget()
        with self.assertRaises(ValueError):
            self.pair.differs("items")

    def test_one_thing(self) -> None:
        d = self.pair.detail("items", 102)
        self.assertEqual((d["groups"][0]["ms"], d["groups"][0]["timed"], d["users"]), ([100, 300], True, [{"id": 9000, "name": "", "xml": False}]))
        self.assertEqual(self.pair.detail("items", 101)["flags"], [{"key": "light", "text": "luz", "value": "5 x 206"}])
        self.assertEqual(self.pair._value((65510, 3)), "-26 x 3")
        self.assertEqual([u["name"] for u in self.pair.detail("outfits", 1)["users"]], ["Rat", "scripts/a.lua"])
        for bad in (99, 104, 0, -1):
            with self.assertRaises(KeyError):
                self.pair.detail("items", bad)

    def test_the_strip_holds_every_frame(self) -> None:
        try:
            import numpy as np
            from PIL import Image
        except ImportError:
            self.skipTest(testskip.skip("numpy and Pillow", "the frame strip"))
        self.pair.sprites._spr = SimpleNamespace(sprite=lambda s: np.full((32, 32, 4), (s * 40, 0, 0, 255), np.uint8) if s else None)
        self.pair.sprites._dat.items.append(self.thing(104, [1, 2] * 13 + [3, 4], w=2, phases=14))
        img = Image.open(io.BytesIO(self.pair.strip("items", 104)))
        self.assertEqual(img.size, (12 * 64, 64))
        self.assertEqual([img.getpixel(p)[0] for p in ((0, 0), (32, 0), (64, 32), (96, 32))], [80, 40, 160, 120])
        west = Image.open(io.BytesIO(self.pair.strip("outfits", 1, x=3)))
        self.assertEqual((west.size, west.getpixel((0, 0))[0]), ((32, 32), 160))
        one = Image.open(io.BytesIO(self.pair.strip("effects", 2, first=True)))
        self.assertEqual((one.size, one.getpixel((0, 0))[0]), ((32, 32), 40), "the fullest frame")


class SpriteProviderOtbTests(unittest.TestCase):
    def test_parse_otb_with_escape_and_csv_overlay(self) -> None:
        def _esc(raw: bytes) -> bytes:
            out = bytearray()
            for b in raw:
                if b in (0xFD, 0xFE, 0xFF):
                    out.append(0xFD)
                out.append(b)
            return bytes(out)

        def _node(ntype: int, payload: bytes) -> bytes:
            return b"\xfe" + bytes([ntype]) + _esc(payload)

        # Item 1: server_id 2148 (0x0864) -> client_id 3031 (0x0BD7)
        p1 = struct.pack("<I", 0) + b"\x10" + struct.pack("<HH", 2, 2148) + b"\x11" + struct.pack("<HH", 2, 3031)
        # Item 2: server_id 255 (0x00FF, includes 0xFF byte requiring escape!) -> client_id 254 (0x00FE, escape!)
        p2 = struct.pack("<I", 0) + b"\x10" + struct.pack("<HH", 2, 255) + b"\x11" + struct.pack("<HH", 2, 254)
        otb_bytes = b"\x00\x00\x00\x00" + _node(0, b"\x00" * 4) + _node(1, p1) + b"\xff" + _node(1, p2) + b"\xff\xff"

        with tempfile.TemporaryDirectory(prefix="forge_otb_test_") as td:
            tp = Path(td)
            base_items = tp / "base" / "items"
            base_items.mkdir(parents=True)
            otb_file = base_items / "items.otb"
            otb_file.write_bytes(otb_bytes)

            parsed = _parse_otb_server_to_client(otb_file)
            self.assertEqual(parsed[2148], 3031)
            self.assertEqual(parsed[255], 254)

            repo_items = tp / "repo" / "server" / "data" / "items"
            repo_items.mkdir(parents=True)
            (repo_items / "item_wire_test.csv").write_text("server,client,animation,group\n50490,46490,1,\n2148,9999,0,\n", encoding="utf-8")
            (repo_items / "custom_test.csv").write_text("server_id,client_id,name\n51000,47000,Test Item\n", encoding="utf-8")

            sp = SpriteProvider(tp / "repo", None, tp / "base")
            merged = sp._load_server_to_client()
            self.assertEqual(merged[255], 254)
            self.assertEqual(merged[50490], 46490)
            self.assertEqual(merged[51000], 47000)
            # CSV overlay takes precedence over OTB for custom overrides
            self.assertEqual(merged[2148], 9999)
            self.assertTrue(sp.status()["otb_found"])


class Phase7LooksAndOpsTests(unittest.TestCase):
    def test_apply_outfit_mask_rgba(self) -> None:
        # 4 pixels: white base tinted by Yellow(head), Red(body), Green(legs), Blue(feet)
        base = bytes((255, 255, 255, 255)) * 4
        mask = bytes([
            255, 255, 0, 255,   # head (yellow)
            255, 0, 0, 255,     # body (red)
            0, 255, 0, 255,     # legs (green)
            0, 0, 255, 255,     # feet (blue)
        ])
        out = apply_outfit_mask_rgba(4, 1, base, mask, (10, 20, 30), (40, 50, 60), (70, 80, 90), (100, 110, 120))
        self.assertEqual(tuple(out[0:4]), (10, 20, 30, 255))
        self.assertEqual(tuple(out[4:8]), (40, 50, 60, 255))
        self.assertEqual(tuple(out[8:12]), (70, 80, 90, 255))
        self.assertEqual(tuple(out[12:16]), (100, 110, 120, 255))

    def test_looks_store_and_ops_store(self) -> None:
        cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        lists = cl.load_closed_lists(REPO_DIR)
        items = ItemsIndex(REPO_DIR)
        own = OwnershipMap(REPO_DIR)
        monsters = MonsterStore(cfg, items, own, lists)
        npcs = NpcStore(cfg, items)
        ls = LooksStore(cfg, monsters, npcs, None, lists)
        ov = ls.overview()
        self.assertGreater(ov["counts"]["outfit"], 50)
        self.assertGreaterEqual(ov["counts"]["mount"], 5)
        self.assertGreaterEqual(ov["counts"]["shader"], 6)
        det = ls.detail(1091, "outfit")
        self.assertTrue(any(m["name"].lower() == "ormathulak" for m in det["used_by"]["monsters"]))
        self.assertGreater(len(ls.used_npcs), 0)

        ops = OpsStore(cfg)
        self.assertGreater(ops.credits_overview()["entries_count"], 20)
        self.assertGreater(len(ops.client_modules), 100)
        self.assertGreater(len(ops.website_plugins), 20)
        self.assertGreater(len(ops.known_configs), 50)
        sample_cfg = next(iter(ops.known_configs))
        cd = ops.config_detail(sample_cfg)
        self.assertEqual(cd["name"], sample_cfg)
        with self.assertRaises(KeyError):
            ops.config_detail("../../etc/passwd")
        with self.assertRaises(ValueError):
            ops.start_job(JobManager(), "not_allowlisted_cmd")
        self.assertTrue(parse_credits_md("<!-- credits:begin -->\n## T {pt-BR: P}\n- **X**\n  - Author: A\n<!-- credits:end -->"))


class ForgePolishTests(unittest.TestCase):
    def test_struct_refs_and_gemini_struct(self) -> None:
        with tempfile.TemporaryDirectory(prefix="forge_sr_test_") as td:
            tp = Path(td)
            cfg = ForgeConfig(repo_dir=str(REPO_DIR))
            cfg.data_dir = lambda: tp / "data"  # type: ignore[method-assign]
            cfg.backups_dir = lambda: tp / "bak"  # type: ignore[method-assign]
            cfg.out_dir = lambda: tp / "out"  # type: ignore[method-assign]
            ss = SpriteStudioStore(cfg)
            self.assertIn("struct_human_base", ss.known_sprites)
            self.assertIn("ember_cultist_struct", ss.known_sprites)
            self.assertIn("struct_refs", ss.overview()["categories"])

            for slug in ("struct_human_base", "ember_cultist_struct"):
                det = ss.detail(slug)
                self.assertEqual(det["cell"], 64)
                self.assertEqual(det["walk_frames"], 7)
                self.assertEqual(det["idle_frames"], 2)
                for mode in ("stand", "walk", "idle", "sheet"):
                    png = ss.render_frame_png(slug, mode=mode, direction="S", frame=0)
                    w, h, _rgba = oe.decode_png_rgba(png)
                    if mode == "sheet":
                        self.assertEqual((w, h), (256, 576))
                    else:
                        self.assertEqual((w, h), (64, 64))

    def test_otb_pickupable_parser(self) -> None:
        def _esc(raw: bytes) -> bytes:
            out = bytearray()
            for b in raw:
                if b in (0xFD, 0xFE, 0xFF):
                    out.append(0xFD)
                out.append(b)
            return bytes(out)

        def _node(ntype: int, payload: bytes) -> bytes:
            return b"\xfe" + bytes([ntype]) + _esc(payload)

        # Item 1: server_id 255 (requires 0xFF escape), FLAG_PICKUPABLE set
        p1 = struct.pack("<I", FLAG_PICKUPABLE) + b"\x10" + struct.pack("<HH", 2, 255) + b"\x11" + struct.pack("<HH", 2, 300)
        # Item 2: server_id 256, FLAG_PICKUPABLE not set
        p2 = struct.pack("<I", 0) + b"\x10" + struct.pack("<HH", 2, 256) + b"\x11" + struct.pack("<HH", 2, 301)
        otb_bytes = b"\x00\x00\x00\x00" + _node(0, b"\x00" * 4) + _node(1, p1) + b"\xff" + _node(1, p2) + b"\xff\xff"

        with tempfile.TemporaryDirectory(prefix="forge_otb_pick_") as td:
            otb_file = Path(td) / "base" / "items" / "items.otb"
            otb_file.parent.mkdir(parents=True)
            otb_file.write_bytes(otb_bytes)
            picked = parse_otb_pickupable_ids(otb_file)
            self.assertEqual(picked, {255})

            cfg = ForgeConfig(repo_dir=str(REPO_DIR), base_dir=str(Path(td) / "base"))
            ms = MapStore(cfg)
            self.assertIn(255, ms._pickupable_ids())

    def test_study_dirs_scan_and_privacy(self) -> None:
        with tempfile.TemporaryDirectory(prefix="forge_study_dirs_secret_") as td:
            tp = Path(td)
            sdir = tp / "private_ref_lib"
            sdir.mkdir()
            (sdir / "secret_map_alpha.otbm").write_bytes(b"\x00\x00\x00\x00")
            (sdir / "secret_sprite_beta.png").write_bytes(oe.encode_png_rgba(2, 2, bytes((10, 20, 30, 255)) * 4))
            (sdir / "secret_audio_gamma.ogg").write_bytes(b"OggS")

            cfg = ForgeConfig(
                repo_dir=str(REPO_DIR),
                study_dirs=[{"path": str(sdir), "category": "geral"}],
            )
            cfg.data_dir = lambda: tp / "data"  # type: ignore[method-assign]
            cfg.backups_dir = lambda: tp / "bak"  # type: ignore[method-assign]
            ss = StudyStore(cfg, maps=MapStore(cfg), npcs=NpcStore(cfg), texts=TextsStore(cfg))

            expected = {
                "maps": "secret_map_alpha.otbm",
                "sprites": "secret_sprite_beta.png",
                "art_ui": "secret_sprite_beta.png",
                "audio": "secret_audio_gamma.ogg",
            }
            for domain, fname in expected.items():
                res = ss.analyze_domain(domain, use_cache=False)
                names = {s["name"] for s in res["sources"]}
                self.assertIn(fname, names, f"{domain} missing {fname}")
                sv = ss.save_profile(domain)
                self.assertTrue(sv["ok"])
                raw_prof = (tp / "data" / Path(sv["profile_file"]).name).read_text(encoding="utf-8")
                self.assertNotIn(str(sdir), raw_prof)
                self.assertNotIn("private_ref_lib", raw_prof)
                self.assertNotIn(fname, raw_prof)


class StudyCliModulesTests(unittest.TestCase):
    def test_five_cli_study_modules_and_privacy(self) -> None:
        import subprocess
        from core import art_study, audio_study, balance_study, fx_study, text_study

        self.assertGreater(art_study.wcag_contrast("#ece4d8", "#161310"), 10.0)
        self.assertGreater(len(fx_study.analyze(REPO_DIR)["sources"]), 0)
        self.assertGreater(len(audio_study.analyze(REPO_DIR)["sources"]), 0)
        bal = balance_study.analyze(
            REPO_DIR,
            monsters=[{"id": "xml:a.xml", "name": "A", "source": "xml", "health": 100, "experience": 50}],
            npc_items=[{"id": "n1", "name": "Merchant", "gold_loops": 2}],
            vocations_list=[
                {"name": "V1", "base_dmg_500": 100.0},
                {"name": "V2", "base_dmg_500": 200.0},
                {"name": "V3", "base_dmg_500": 100.0},
            ],
        )
        self.assertTrue(any("Loop de ouro" in a["title"] for a in bal["anomalies"]))
        self.assertTrue(any("Dispersão DPS" in a["title"] for a in bal["anomalies"]))
        tx = text_study.analyze(REPO_DIR)
        self.assertEqual(len(tx["sources"]), 2)

        with tempfile.TemporaryDirectory(prefix="forge_cli_study_") as td:
            sdir = Path(td) / "private_study_assets"
            sdir.mkdir()
            (sdir / "private_sample.png").write_bytes(oe.encode_png_rgba(4, 4, bytes((200, 150, 80, 255)) * 16))
            for mod_name, expected_domain in (
                ("art_study.py", "art_ui"),
                ("fx_study.py", "fx"),
                ("audio_study.py", "audio"),
                ("balance_study.py", "balance"),
                ("text_study.py", "texts"),
            ):
                script = FORGE_DIR / "core" / mod_name
                proc = subprocess.run(
                    [sys.executable, "-I", str(script), "--repo", str(REPO_DIR), "--study-dir", str(sdir), "--json"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=True,
                )
                data = json.loads(proc.stdout)
                self.assertEqual(data["domain"], expected_domain)
                self.assertEqual(data["privacy"], "aggregated-stats-only-no-external-names")
                self.assertNotIn("private_study_assets", proc.stdout)
                self.assertNotIn("private_sample.png", proc.stdout)

    def test_study_import_upload_learn_and_delete(self) -> None:
        with tempfile.TemporaryDirectory(prefix="forge_import_test_") as td:
            tp = Path(td)
            cfg = ForgeConfig(repo_dir=str(REPO_DIR))
            cfg.data_dir = lambda: tp / "data"  # type: ignore[method-assign]
            cfg.imports_dir = lambda: tp / "data" / "imports"  # type: ignore[method-assign]
            cfg.backups_dir = lambda: tp / "bak"  # type: ignore[method-assign]

            server, _app = forge_srv.create_server(port=0, config_path=tp / "forge.json", cfg=cfg)
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                png_map = oe.encode_png_rgba(16, 16, bytes((80, 70, 55, 255)) * 256)
                png_spr = oe.encode_png_rgba(4, 4, (bytes((255, 0, 255, 255)) + bytes((40, 45, 55, 255)) * 15))

                # Reject invalid extension and invalid PNG magic bytes.
                req_bad_ext = urllib.request.Request(
                    f"{base}/api/study/import?bucket=maps&filename=evil.exe",
                    data=b"MZ\x90\x00",
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_ext:
                    urllib.request.urlopen(req_bad_ext)
                self.assertEqual(ctx_ext.exception.code, 400)

                req_bad_png = urllib.request.Request(
                    f"{base}/api/study/import?bucket=sprites&filename=fake.png",
                    data=b"<html>not a png</html>",
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_png:
                    urllib.request.urlopen(req_bad_png)
                self.assertEqual(ctx_png.exception.code, 400)

                # Import a map screenshot via HTTP (path traversal name gets basename-sanitized).
                req_map = urllib.request.Request(
                    f"{base}/api/study/import?bucket=maps&category=cavernas&filename=..%2F..%2Fmy_cave_ref.png",
                    data=png_map,
                    method="POST",
                )
                with urllib.request.urlopen(req_map) as resp:
                    r_map = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(r_map["ok"])
                self.assertEqual(r_map["name"], "my_cave_ref.png")
                self.assertEqual(r_map["category"], "cavernas")

                # Confirm it appears in /api/map/overview and gets learned by learn_style_library.
                learned = _app.maps.learn_style_library(sqm_px=16)
                self.assertEqual(learned["learned"], 1)
                self.assertTrue(learned["palette_top"])
                with urllib.request.urlopen(f"{base}/api/map/overview") as resp:
                    ov = json.loads(resp.read().decode("utf-8"))
                imp_rows = [s for s in ov["style_sources"] if s.get("name") == "my_cave_ref.png"]
                self.assertEqual(len(imp_rows), 1)
                self.assertTrue(imp_rows[0]["deletable"])
                self.assertEqual(imp_rows[0]["badge"], "aprendido")
                self.assertEqual(ov["imported_count"], 1)

                # Import a sprite PNG containing #FF00FF and dim pixels; verify Study measures & flags it.
                req_spr = urllib.request.Request(
                    f"{base}/api/study/import?bucket=sprites&filename=ref_knight.png",
                    data=png_spr,
                    method="POST",
                )
                with urllib.request.urlopen(req_spr) as resp:
                    r_spr = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(r_spr["ok"])
                with urllib.request.urlopen(f"{base}/api/study/domain?domain=sprites&fresh=1") as resp:
                    spr_study = json.loads(resp.read().decode("utf-8"))
                spr_row = [s for s in spr_study["sources"] if s.get("name") == "ref_knight.png"]
                self.assertEqual(len(spr_row), 1)
                self.assertEqual(spr_row[0]["badge"], "aprendido")
                self.assertTrue(spr_row[0]["deletable"])
                self.assertTrue(any("#FF00FF" in a["reason"] for a in spr_study["anomalies"]))
                self.assertNotIn("ref_knight.png", json.dumps(spr_study["profile"]))

                # List imports & delete both cleanly.
                with urllib.request.urlopen(f"{base}/api/study/imports") as resp:
                    listed = json.loads(resp.read().decode("utf-8"))["items"]
                self.assertEqual(len(listed), 2)
                for bucket, name in (("maps", "my_cave_ref.png"), ("sprites", "ref_knight.png")):
                    req_del = urllib.request.Request(
                        f"{base}/api/study/import/delete",
                        data=json.dumps({"bucket": bucket, "name": name}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req_del) as resp:
                        self.assertTrue(json.loads(resp.read().decode("utf-8"))["ok"])
                with urllib.request.urlopen(f"{base}/api/study/imports") as resp:
                    self.assertEqual(json.loads(resp.read().decode("utf-8"))["items"], [])
            finally:
                server.shutdown()
                server.server_close()

    def test_auto_classify_and_auto_import_route(self) -> None:
        from core import import_classify as IC

        # .otbm categories
        self.assertEqual(IC.classify_file("caverna_boss.otbm", b"\x00\x00\x00\x00")["category"], "cavernas")
        self.assertEqual(IC.classify_file("cidade_ostenvale.otbm", b"\x00\x00\x00\x00")["category"], "cidades")
        self.assertEqual(IC.classify_file("boss_arena.otbm", b"\x00\x00\x00\x00")["category"], "quests")
        self.assertEqual(IC.classify_file("porto_norte.otbm", b"\x00\x00\x00\x00")["category"], "navios")
        self.assertEqual(IC.classify_file("taverna_centro.otbm", b"\x00\x00\x00\x00")["category"], "casas")
        self.assertEqual(IC.classify_file("floresta_leste.otbm", b"\x00\x00\x00\x00")["category"], "hunts")

        # Unambiguous extensions
        self.assertEqual(IC.classify_file("piece.obd", b"\x00\x00\x00\x00")["bucket"], "sprites")
        self.assertEqual(IC.classify_file("panel.otui", b"MainWindow\n")["bucket"], "art_ui")
        self.assertEqual(IC.classify_file("hit.ogg", b"OggS1234")["category"], "sfx")
        self.assertEqual(IC.classify_file("theme_bg.ogg", b"OggS1234")["category"], "musica")

        # Image pixel-based detection
        mag_png = oe.encode_png_rgba(64, 64, (bytes((255, 0, 255, 255)) * 3000 + bytes((40, 50, 70, 255)) * 1096))
        c_mag = IC.classify_file("mystery_01.png", mag_png)
        self.assertEqual(c_mag["bucket"], "sprites")
        self.assertEqual(c_mag["confidence"], "alta")

        trans_png = oe.encode_png_rgba(64, 64, (bytes((0, 0, 0, 0)) * 3000 + bytes((100, 90, 70, 255)) * 1096))
        self.assertEqual(IC.classify_file("mystery_02.png", trans_png)["bucket"], "sprites")

        # Opaque large map-like multi-color PNG with 32px grid dimensions
        px_map = bytearray()
        for y in range(320):
            for x in range(320):
                px_map.extend(((x * 3 + y) % 256, (y * 5 + x // 2) % 256, (x + y * 2) % 256, 255))
        map_png = oe.encode_png_rgba(320, 320, bytes(px_map))
        c_map = IC.classify_file("print_hunt_01.png", map_png)
        self.assertEqual(c_map["bucket"], "maps")
        self.assertEqual(c_map["category"], "hunts")

        ui_png = oe.encode_png_rgba(320, 320, bytes(px_map))
        self.assertEqual(IC.classify_file("hud_mockup_v2.png", ui_png)["bucket"], "art_ui")

        # End-to-end HTTP POST with default bucket=auto
        with tempfile.TemporaryDirectory(prefix="forge_auto_http_") as td:
            tp = Path(td)
            cfg = ForgeConfig(repo_dir=str(REPO_DIR))
            cfg.data_dir = lambda: tp / "data"  # type: ignore[method-assign]
            cfg.imports_dir = lambda: tp / "data" / "imports"  # type: ignore[method-assign]
            cfg.backups_dir = lambda: tp / "bak"  # type: ignore[method-assign]
            server, _app = forge_srv.create_server(port=0, config_path=tp / "forge.json", cfg=cfg)
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                req = urllib.request.Request(
                    f"{base}/api/study/import?bucket=auto&category=auto&filename=auto_hero.png",
                    data=mag_png,
                    method="POST",
                )
                with urllib.request.urlopen(req) as resp:
                    r = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(r["ok"])
                self.assertTrue(r["detected"])
                self.assertEqual(r["bucket"], "sprites")
                self.assertTrue((tp / "data" / "imports" / "sprites" / "auto_hero.png").is_file())
            finally:
                server.shutdown()
                server.server_close()


class PagesTests(unittest.TestCase):
    """unsaved work, the undo and the windows of the page (ForgePages, the first part of static/forge.js)"""

    def test_the_real_page(self) -> None:
        page_run.run(self, "monster_lab", "undo", "cancel_the_comparison", "refused_save", "leave_the_browser", "late_answers", "texts_typed")

    def test_the_loot_simulator(self) -> None:
        """static/monlab.js (O1348): the rolls against the law they follow, the comparison's numbers"""
        node = testskip.which("node", part="the loot simulator")
        if not node:
            self.skipTest("testskip.which found no node")
        r = subprocess.run([node, str(FORGE_DIR / "monlab_test.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_3d_model(self) -> None:
        """static/model3d.js (O1355): the four sides, the lean, the walk and the refusals on a figure built in the test"""
        node = testskip.which("node", part="the 3D model at the game's angle")
        if not node:
            self.skipTest("testskip.which found no node")
        r = subprocess.run([node, str(FORGE_DIR / "model3d_test.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_shared_part(self) -> None:
        node = testskip.which("node", part="the shared part of the pages")
        if not node:
            self.skipTest("testskip.which found no node")
        r = subprocess.run([node, "-e", PAGES_JS, str(FORGE_DIR / "static" / "forge.js")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_every_page_that_keeps_its_file_says_so(self) -> None:
        """a page that reads once and saves through ForgeMaker, or has a `dirty` of its own, is in the register: the undo and the close ask it"""
        html = (FORGE_DIR / "static" / "index.html").read_text(encoding="utf-8")
        backdrop = html[html.index('id="modal-backdrop"'):]
        saves = 0
        for f in sorted((FORGE_DIR / "static").glob("*.js")):
            src = f.read_text(encoding="utf-8")
            for name in re.findall(r"openModal\('([\w-]+)'\)", src):
                self.assertIn(f'id="{name}"', backdrop, f"{f.name} opens a window that is not there")
            if f.name == "maker.js" or not re.search(r"M\(\)\.save\(|/save'", src) or f.name in PAGES_NONE:
                continue
            saves += 1
            self.assertRegex(src, r"(ForgeBridge|pages)\.page\(\{", f"{f.name} saves and is not in the register of pages")
            self.assertNotIn("addEventListener('forge:undo'", src, f"{f.name}: the register reads the page again, one place for all")
        self.assertGreater(saves, 20)


# atelier.js draws on a picture of the pair and only ever adds an entry; forge.js registers study.js
PAGES_NONE = {"atelier.js", "study.js"}
PAGES_JS = r"""
const assert = require('assert'), { make, saver } = require(process.argv[1]);
(async () => {
  const said = [], asked = []; let yes = true, tab = 'a';
  const win = (id) => ({ id, on: false, classList: { toggle(c, off) { w[id].on = !off; } } }), w = {}; for (const id of ['modal-maker', 'modal-diff', 'modal-other']) w[id] = win(id);
  const P = make({ tab: () => tab, label: (p) => p.name || p.tab, ask: (t) => { asked.push(t); return yes; }, toast: (t) => said.push(t), windows: () => Object.values(w), sheet() {} });
  let read = 0, typed = false, draft = null; const a = P.page({ tab: 'a', dirty: () => typed, loaded: () => true, reload: async () => { read++; typed = false; } }), m = P.page({ tab: 'a', name: 'maker', modal: 'modal-maker', draft: () => draft, loaded: () => draft, reload: async () => {} });
  let kept = 0; P.page({ tab: 'b', keeps: true, dirty: () => true, loaded: () => true, reload: async () => { kept++; } });
  assert.deepStrictEqual(P.unsaved().map((p) => p.tab), ['b']); assert.ok(P.mayLose()); assert.strictEqual(asked.length, 0); // a draft never opened is no unsaved work, a page that keeps its draft loses nothing
  typed = true; yes = false; assert.ok(!P.mayLose()); await P.changed(false); assert.strictEqual(read, 0); assert.ok(/ficou na tela: a/.test(said[0])); await P.changed(true); assert.strictEqual(read, 1);
  tab = 'c'; await P.changed(true); assert.strictEqual(read, 1); assert.strictEqual(a.fresh({}), false); assert.strictEqual(a.fresh({}), true); assert.strictEqual(a.fresh(null), false);
  // the comparison lies over the maker and gives it back; another window takes its place
  draft = { n: 1 }; m.base(); P.openModal('modal-maker'); P.openModal('modal-diff'); assert.ok(w['modal-diff'].on && !w['modal-maker'].on); draft.n = 2; assert.ok(P.dismiss()); assert.ok(w['modal-maker'].on); assert.ok(!P.dismiss()); assert.strictEqual(P.shown(), 'modal-maker'); yes = true; assert.ok(P.dismiss()); assert.strictEqual(P.shown(), '');
  P.openModal('modal-maker'); P.openModal('modal-diff'); P.openModal('modal-other'); P.dismiss(); assert.strictEqual(P.shown(), ''); assert.throws(() => P.openModal('modal-none'));
  // one save at a time, and again after a refusal
  const b = { disabled: false }; let open = true, runs = 0; const s = saver(b, () => open, (t) => said.push(t)); s.set(async () => { runs++; await 0; if (runs === 1) throw new Error('em uso'); open = false; }); const first = s.run(); s.run(); await first; assert.strictEqual(runs, 1); assert.ok(!b.disabled); await s.run(); assert.strictEqual(runs, 2); await s.run(); assert.strictEqual(runs, 2);
})().catch((e) => { console.error(e); process.exit(1); });
"""


if __name__ == "__main__":
    unittest.main(verbosity=2)
