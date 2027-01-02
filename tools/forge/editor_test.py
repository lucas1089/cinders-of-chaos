#!/usr/bin/env python3
"""Tests of the Forge map editor (tab Editor): the OTBM reader and writer, the store, its HTTP side, and editor_core_test.js (rules and
generators, run with node when it is there; the edge and wall rules are held to areagen_core.lua when luajit or lua5.3 is there)."""
from __future__ import annotations

import base64
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
if str(FORGE_DIR) not in sys.path:
    sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(REPO_DIR / "tools" / "ci"))
import page_run  # noqa: E402
import testskip  # noqa: E402

import forge as forge_srv  # noqa: E402
from core import editor_aids, editor_store  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.editor_catalog import build_catalog, creatures  # noqa: E402
from core.otbm_edit import (  # noqa: E402
    OtbmDoc, OtbmError, check_tile, read_houses, read_spawns, write_houses, write_spawns)

VECTORS = """
dofile("server/data/scripts/chaos/areagen_core.lua")
local A, u = ChaosAreaGenCore, unpack or table.unpack
local function row(n, f)
  local o = {}
  for m = 0, n - 1 do
    local b = {}
    for i = 0, 7 do b[i + 1] = math.floor(m / 2 ^ i) % 2 == 1 end
    o[#o + 1] = '"' .. f(b) .. '"'
  end
  return "[" .. table.concat(o, ",") .. "]"
end
print('{"border":' .. row(256, function(b) return table.concat(A.borderPieces(u(b)), ",") end)
  .. ',"shore":' .. row(256, function(b) return table.concat(A.shorePieces(u(b)), ",") end)
  .. ',"wall":' .. row(16, function(b) return A.wallPiece(b[1], b[2], b[3], b[4]) end) .. '}')
"""


def sample() -> OtbmDoc:
    d = OtbmDoc(width=2048, height=2048)
    for y in range(20):
        for x in range(20):
            d.set((100 + x, 200 + y, 7), [0, 0, [36300]])
    d.set((105, 205, 7), [1, 3, [36300, {"i": 1987, "a": 1001, "u": 2002, "t": "olá \xfd\xfe\xff", "c": [{"i": 2148, "n": 50}, {"i": 1987, "c": [2160]}]}]])
    d.set((106, 205, 7), [4 | 8, 0, [36300, {"i": 1387, "to": [110, 210, 7]}]])
    d.set((300, 600, 8), [16, 0, [101]])
    d.towns = [{"id": 1, "name": "Cinderhold", "pos": [101, 201, 7]}]
    d.waypoints = [{"name": "porta", "pos": [102, 202, 7]}]
    d.towns_dirty = d.waypoints_dirty = True
    return d


class OtbmTests(unittest.TestCase):
    def test_round_trip(self) -> None:
        raw = sample().to_bytes()
        d = OtbmDoc(raw)
        self.assertEqual(d.to_bytes(), raw)
        t = d.get((105, 205, 7))
        self.assertEqual(t[:2], [1, 3])
        self.assertEqual(t[2][1]["t"], "olá \xfd\xfe\xff")
        self.assertEqual(t[2][1]["c"][1]["c"], [2160])
        self.assertEqual(d.get((106, 205, 7))[2][1]["to"], [110, 210, 7])
        self.assertEqual([t["name"] for t in d.towns], ["Cinderhold"])
        self.assertEqual(d.waypoints[0]["pos"], [102, 202, 7])
        self.assertEqual(sum(1 for _ in d.tiles()), 401)

    def test_an_edit_touches_only_its_tile(self) -> None:
        d = OtbmDoc(sample().to_bytes())
        before = {p: t for p, t in d.tiles()}
        d.set((100, 200, 7), [0, 0, [36456]])
        d.set((101, 200, 7), None)
        after = {p: t for p, t in OtbmDoc(d.to_bytes()).tiles()}
        self.assertEqual(after.pop((100, 200, 7))[2], [36456])
        self.assertNotIn((101, 200, 7), after)
        before.pop((100, 200, 7))
        before.pop((101, 200, 7))
        self.assertEqual(after, before)

    def test_bad_input_is_refused(self) -> None:
        raw = sample().to_bytes()
        for bad in (b"", b"nope", raw[:-40]):
            with self.assertRaises(ValueError):
                doc = OtbmDoc(bad)
                list(doc.tiles())
                raise OtbmError("read a broken map") if not doc.areas else AssertionError("accepted")
        for tile in ([0, 0, [70000]], [0, 0, ["1"]], [0, 0], [0, 0, [{"i": 1, "to": [1]}]]):
            with self.assertRaises(ValueError):
                check_tile(tile)

    def test_spawns_and_houses(self) -> None:
        sp = [{"x": 10, "y": 20, "z": 7, "r": 3, "m": [["Rat & <co>", 1, -1, 60, 0, 2], ["Iselde", 0, 0, 60, 1, 3]]}]
        self.assertEqual(read_spawns(write_spawns(sp)), sp)
        raw = (b'<spawns><spawn centerx="5" centery="6" centerz="7" radius="1" chaoshunt="a &amp; b"><monster name="Rat" x="0" y="0" z="7" spawntime="60" direction="2" '
               b'chaosapex="Rat" /><monster name="Bat" x="1" y="0" z="7" spawntime="60" /></spawn></spawns>')
        got = read_spawns(raw)
        self.assertEqual([m[5] for m in got[0]["m"]], [2, 0])  # none written: north, as the server reads it
        again = write_spawns(got)
        for word in (b'chaoshunt="a &amp; b"', b'direction="2" chaosapex="Rat"', b'spawntime="60" />'):
            self.assertIn(word, again)
        self.assertEqual(read_spawns(again), got)
        with self.assertRaises(ValueError):
            write_spawns([dict(got[0], a={'x="1" y': "2"})])
        ho = [{"id": 3, "name": 'Casa "A"', "entry": [5, 6, 7], "rent": 100, "town": 1}]
        self.assertEqual(read_houses(write_houses(ho, {3: 12})), ho)


class RuleTests(unittest.TestCase):
    def test_core_and_generators(self) -> None:
        node = testskip.which("node", part="the rules and generators")
        if not node:
            self.skipTest("testskip.which found no node")
        lua = testskip.which("luajit", "lua5.3", part="the edge and wall rules of areagen_core.lua")
        with tempfile.TemporaryDirectory() as tmp:
            args = [Path(tmp) / "cat.json"]
            args[0].write_text(json.dumps(build_catalog(REPO_DIR)), encoding="utf-8")
            if lua:
                (Path(tmp) / "vec.lua").write_text(VECTORS, encoding="utf-8")
                args.append(Path(tmp) / "vec.json")
                args[1].write_bytes(subprocess.run([lua, str(Path(tmp) / "vec.lua")], cwd=REPO_DIR, check=True, capture_output=True).stdout)
            parts = max(2, min(4, os.cpu_count() or 2))
            runs = [subprocess.Popen([node, str(FORGE_DIR / "editor_core_test.js"), *map(str, args), f"--part={i}/{parts}"],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for i in range(parts)]
            for r in runs:
                out, _ = r.communicate(timeout=300)
                self.assertEqual(r.returncode, 0, out[-3000:])


class PageTests(unittest.TestCase):
    def test_page_has_every_id_the_scripts_ask_for(self) -> None:
        html = (FORGE_DIR / "static" / "index.html").read_text(encoding="utf-8")
        js = "".join((FORGE_DIR / "static" / n).read_text(encoding="utf-8") for n in ("editor.js", "editor_more.js", "editor_studio.js", "editor_extras.js", "editor_looks.js", "editor_mechs.js", "editor_send.js", "editor_aids.js", "editor_draw.js", "editor_scripts.js"))
        have = set(re.findall(r'id="([\w-]+)"', html)) | set(re.findall(r'id="([\w-]+)"', js)) | set(re.findall(r"check\('([\w-]+)'", js))
        asked = set(re.findall(r"\$\('((?:ed|sl|sc|gn|gw|dg|le|nt|kb|hs|tw|wp|qs|fl|mm|pr|se|ly|ej|vw|to|st|cr|eb|fa|md|lk|sd|mn|cm|wy|rf)-[\w-]+)'\)", js))
        self.assertEqual(sorted(asked - have), [])
        for name in ("editor_core.js", "editor_gen.js", "editor_learned.js", "editor_build.js", "editor_studio.js", "editor_extras.js", "editor_view.js", "editor.js", "editor_looks.js", "editor_mechs.js", "editor_send.js", "editor_aid_rules.js", "editor_aids.js", "editor_region.js", "editor_draw.js", "editor_scripts.js", "editor.css"):
            self.assertIn("/static/" + name, html)
            self.assertIn(name, forge_srv.STATIC_FILES)
        self.assertNotRegex(html + js, r"(src|href)=\"https?://")


    def test_a_script_runs_closed(self) -> None:
        """O1350: the owner's script has no address of its own and a policy that lets nothing be fetched"""
        js = (FORGE_DIR / "static" / "editor_scripts.js").read_text(encoding="utf-8")
        self.assertIn("setAttribute('sandbox', 'allow-scripts')", js)
        self.assertIn("default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; worker-src blob:", js)
        self.assertNotIn("allow-same-origin", js)

    def test_the_editor_at_work(self) -> None:
        page_run.run(self, "editor_undo_far", "editor_bad_value", "editor_move", "editor_clipboard", "editor_house", "editor_xml", "editor_other_map", "editor_save", "editor_draw")


class StoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.server, cls.app = forge_srv.create_server(port=0, config_path=Path(cls.tmp.name) / "forge.json", cfg=ForgeConfig(repo_dir=str(REPO_DIR)))
        cls.ed = cls.app.editor
        cls.ed.root = Path(cls.tmp.name) / "maps"
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def call(self, path: str, body=None, headers=None, code: int = 200):
        data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
        req = urllib.request.Request(self.url + path, data=data, headers=headers or {}, method="GET" if body is None else "POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw, got = r.read(), r.status
        except urllib.error.HTTPError as e:
            raw, got = e.read(), e.code
        self.assertEqual(got, code, raw[:300])
        return json.loads(raw) if raw[:1] in (b"{", b"[") else raw

    def job(self, kind: str, **body):
        jid = self.call("/api/editor/job", {"kind": kind, **body})["id"]
        for _ in range(600):
            j = self.call("/api/jobs/" + jid)
            j = j.get("job", j)
            if j["status"] not in ("pending", "running"):
                self.assertEqual(j["status"], "passed", j["output"])
                return j["result"]
            time.sleep(0.05)
        raise AssertionError("job hangs")

    def setUp(self) -> None:
        if self.ed.root.is_dir():
            shutil.rmtree(self.ed.root)
        st = self.call("/api/editor/upload?mode=open&filename=" + urllib.parse.quote("../Minha ilha.otbm"), sample().to_bytes())
        self.name = st["open"]

    def test_looks_need_a_pair(self) -> None:
        rec = self.call("/api/editor/job", {"kind": "looks"})
        for _ in range(200):
            j = self.call("/api/jobs/" + rec["id"])
            j = j.get("job", j)
            if j["status"] not in ("pending", "running"):
                break
            time.sleep(0.05)
        self.assertEqual(j["status"], "failed")
        self.assertIn("Falta o par", j["output"])

    def test_open_edit_save_restore(self) -> None:
        self.assertNotIn("/", self.name)
        self.assertNotIn("..", self.name)
        ch = self.call("/api/editor/chunks", {"chunks": [[3, 6, 7]]})["chunks"]
        self.assertTrue(ch[0][3])
        self.call("/api/editor/save", {})
        self.call("/api/editor/apply", {"open": self.name, "tiles": [[100, 200, 7, 0, 0, [36456]], [101, 200, 7]],
                                        "spawns": [{"x": 103, "y": 203, "z": 7, "r": 3, "m": [["Rat", 0, 0, 60, 0, 2]]}]})
        self.call("/api/editor/apply", {"open": "outro", "tiles": []}, code=400)
        # a tile or a list that cannot be written is named and stays out; the others go in
        bad = self.call("/api/editor/apply", {"open": self.name, "tiles": [[100, 201, 7, 0, 0, [99999]], [102, 200, 7, 0, 0, [36456]]], "houses": [{"id": 1}],
                                              "towns": [{"id": 9, "name": "Sem lugar"}], "waypoints": [{"name": "A", "pos": [100, 200, 7]}]})["bad"]
        self.assertEqual([b.get("at") or b["side"] for b in bad], [[100, 201, 7], "houses", "towns"])
        self.assertEqual(self.ed.doc.get((102, 200, 7))[2], [36456])
        self.assertEqual((self.ed.houses, self.ed.doc.towns[0]["name"], self.ed.doc.waypoints[0]["name"]), ([], "Cinderhold", "A"))
        saved = self.call("/api/editor/save", {})
        self.assertEqual(len(saved["backups"]), 2)  # one a save, also when both fall in the same second
        on_disk = OtbmDoc(Path(saved["path"]).read_bytes())
        self.assertEqual(on_disk.get((100, 200, 7))[2], [36456])
        self.assertIsNone(on_disk.get((101, 200, 7)))
        st = self.call("/api/editor/restore", {"backup": saved["backups"][0]["id"]})
        self.assertEqual(st["spawns"], [])
        self.assertEqual(self.ed.doc.get((100, 200, 7))[2], [36300])
        self.call("/api/editor/restore", {"backup": "../../x"}, code=400)
        zf = zipfile.ZipFile(io.BytesIO(self.call("/api/editor/download")))
        self.assertEqual(len(zf.namelist()), 3)
        again = self.call("/api/editor/upload?mode=open&filename=volta.zip", self.call("/api/editor/download"))
        self.assertEqual(again["towns"][0]["name"], "Cinderhold")

    def test_every_save_keeps_its_own_backup(self) -> None:
        with mock.patch("time.strftime", return_value="20270101-120000"):
            for item in (36456, 36457, 36458):
                self.call("/api/editor/apply", {"open": self.name, "tiles": [[100, 200, 7, 0, 0, [item]]]})
                saved = self.call("/api/editor/save", {})
        self.assertEqual([b["when"] for b in saved["backups"]], ["20270101-120000"] * 3)
        folder = self.ed._dir(self.name) / "backups"
        held = [OtbmDoc((folder / b["id"] / f"{self.name}.otbm").read_bytes()).get((100, 200, 7))[2] for b in saved["backups"]]
        self.assertEqual(held, [[36457], [36456], [36300]])  # the newest first

    def test_restore_the_oldest_backup_when_the_list_is_full(self) -> None:
        with mock.patch.object(editor_store, "KEEP_BACKUPS", 2):
            for item in (36456, 36457):
                self.call("/api/editor/apply", {"open": self.name, "tiles": [[100, 200, 7, 0, 0, [item]]]})
                saved = self.call("/api/editor/save", {})
            st = self.call("/api/editor/restore", {"backup": saved["backups"][-1]["id"]})
        self.assertEqual(self.ed.doc.get((100, 200, 7))[2], [36300])
        main = self.ed._dir(self.name) / f"{self.name}.otbm"
        self.assertEqual(OtbmDoc(main.read_bytes()).get((100, 200, 7))[2], [36300])  # the file too, not only the page
        self.assertFalse(st["dirty"])

    def test_restore_keeps_the_edits_not_saved_yet(self) -> None:
        saved = self.call("/api/editor/save", {})
        self.call("/api/editor/apply", {"open": self.name, "tiles": [[100, 200, 7, 0, 0, [36456]]]})
        folder = self.ed._dir(self.name)
        (folder / "recover.jsonl").write_bytes(b'{"tiles":[]}\n')  # an older lost session, not answered
        first = saved["backups"][0]["id"]
        self.call("/api/editor/restore", {"backup": first})
        self.assertEqual(self.ed.doc.get((100, 200, 7))[2], [36300])
        self.assertFalse((folder / "recover.jsonl").exists())
        aside = self.ed.backups(self.name)[0]
        self.assertEqual(aside["label"], "antes_de_restaurar")
        self.assertEqual((folder / "backups" / aside["id"] / "recover.jsonl").read_bytes(), b'{"tiles":[]}\n')
        st = self.call("/api/editor/restore", {"backup": aside["id"]})  # the promise of the question: that version is kept
        self.assertEqual(self.ed.doc.get((100, 200, 7))[2], [36456])
        self.assertTrue((folder / "recover.jsonl").exists())
        self.assertFalse(st["dirty"])

    def test_a_lost_session_comes_back(self) -> None:
        self.call("/api/editor/save", {})
        name, log = self.name, self.ed._dir(self.name) / "journal.jsonl"
        self.call("/api/editor/apply", {"open": name, "tiles": [[100, 200, 7, 0, 0, [36456]], [101, 200, 7]], "spawns": [{"x": 103, "y": 203, "z": 7, "r": 3, "m": [["Rat", 0, 0, 60, 0, 2]]}]})
        self.job("replace", **{"from": [36300], "to": 36457})
        with log.open("ab") as fh:
            fh.write(b'{"tiles":[[1')  # the power cut
        self.ed.doc = None
        st = self.call("/api/editor/open", {"name": name})
        self.assertEqual((st["recover"]["edits"], log.exists()), (3, False))
        self.assertEqual(self.ed.doc.get((100, 200, 7))[2], [36300])
        self.assertEqual(self.call("/api/editor/state")["recover"]["edits"], 3)
        got = self.call("/api/editor/recover", {"take": True})
        self.assertEqual((got["recovered"], got["recover"], got["dirty"]), (2, None, True))
        self.assertEqual((self.ed.doc.get((100, 200, 7))[2], self.ed.doc.get((101, 200, 7)), self.ed.doc.get((110, 210, 7))[2]), ([36456], None, [36457]))
        self.assertEqual(got["spawns"][0]["m"][0][0], "Rat")
        self.call("/api/editor/save", {})
        self.assertFalse(log.exists())
        self.call("/api/editor/apply", {"open": name, "tiles": [[100, 200, 7]]})
        self.assertTrue(self.call("/api/editor/open", {"name": name})["recover"])
        self.assertIsNone(self.call("/api/editor/recover", {"take": False})["recover"])
        self.assertEqual(self.ed.doc.get((100, 200, 7))[2], [36456])

    def test_saved_settings_keep_the_open_map(self) -> None:
        base = Path(self.tmp.name) / "base"
        (base / "world").mkdir(parents=True, exist_ok=True)
        (base / "world" / "terra.otbm").write_bytes(sample().to_bytes())
        self.app.cfg.base_dir = str(base)
        self.ed.base_dir = base
        for name in (self.name, self.call("/api/editor/open", {"name": "terra", "base": True})["open"]):
            self.call("/api/editor/open", {"name": name})  # both have a file to come back to, though nobody saved
            self.call("/api/editor/apply", {"open": name, "tiles": [[100, 200, 7, 0, 0, [36456]]]})
            self.call("/api/config", {"lang": "en", "port": 8765})
            st = self.call("/api/editor/state")
            self.assertEqual((st["open"], st["dirty"]), (name, True))
            self.call("/api/editor/apply", {"open": name, "tiles": [[101, 200, 7]]})
            self.assertEqual(self.app.editor.doc.get((100, 200, 7))[2], [36456])
            self.app.editor.doc = None  # the Forge closed
            self.assertEqual(self.call("/api/editor/open", {"name": name})["recover"]["edits"], 2)

    def test_whole_map_jobs_can_be_taken_back(self) -> None:
        r = self.job("replace", **{"from": [36300], "to": 36456})
        self.assertEqual(r["replaced"], 400)
        self.assertEqual(self.ed.doc.get((110, 210, 7))[2], [36456])
        self.call("/api/editor/undo", {"op": r["op"]})
        self.assertEqual(self.ed.doc.get((110, 210, 7))[2], [36300])
        self.call("/api/editor/undo", {"op": r["op"]})
        self.assertEqual(self.ed.doc.get((110, 210, 7))[2], [36456])

    def test_a_house_goes_from_every_floor_and_comes_back(self) -> None:
        homes = [{"id": n, "name": f"Casa {n}", "entry": [100, 200, 7], "rent": 0, "town": 1} for n in (2, 30)]
        self.call("/api/editor/apply", {"open": self.name, "tiles": [[100, 200, z, 1, 30, [36300]] for z in (6, 7)] + [[101, 200, 7, 0, 2, [36300]]], "houses": homes})
        self.assertEqual(self.job("house-top")["top"], 30)
        r = self.job("house", id=30)
        self.assertEqual((r["tiles"], r["houses"]), (2, homes[:1]))
        self.assertEqual([self.ed.doc.get((100, 200, z))[1] for z in (6, 7)] + [self.ed.doc.get((101, 200, 7))[1]], [0, 0, 2])
        self.assertEqual(self.call("/api/editor/undo", {"op": r["op"]})["houses"], homes)
        self.assertEqual([self.ed.doc.get((100, 200, z))[1] for z in (6, 7)], [30, 30])

    def test_search_kinds(self) -> None:
        for what, text, n in (("aid", "1001", 1), ("aid", "1002-1010", 0), ("uid", "", 1), ("text", "olá", 1), ("teleport", "", 1), ("item", "2148", 1), ("item", "36300", 400)):
            self.assertEqual(self.job("search", what=what, text=text)["total"], n, (what, text))
        self.assertTrue(self.job("search", what="item", text="2160", containers=True)["hits"][0]["in"])

    def test_diagnose_import_and_group(self) -> None:
        d = self.job("diagnose", reach=False)
        self.assertEqual(d["tiles"], 401)
        self.assertEqual(d["special"]["teleport"], 1)
        got = self.call("/api/editor/upload?mode=import&filename=b.otbm", sample().to_bytes())
        self.assertEqual(got["tiles"], 401)
        view = self.call("/api/editor/import-view", {})
        self.assertEqual((view["box"], view["count"], len(view["tiles"])), (got["box"], got["tiles"], got["tiles"]))
        self.assertEqual(len(base64.b64decode(view["data"])), view["w"] * view["h"])
        self.assertTrue(all(min(t[:3]) >= 0 for t in view["tiles"]))
        r = self.job("import", at=[1000, 1000, 7], mode="empty", box=got["box"])
        self.assertEqual(r["tiles"], 401)
        self.assertEqual(self.ed.doc.get((1006, 1005, 7))[2][1]["to"], [1010, 1010, 7])
        self.call("/api/editor/apply", {"open": self.name, "tiles": [], "spawns": [
            {"x": 103 + i, "y": 203, "z": 7, "r": 1, "m": [["Rat", 0, 0, 60, 0, 2]]} for i in range(3)]})
        g = self.job("clean", what="group")
        self.assertEqual(sum(len(s["m"]) for s in g["spawns"]), 3)
        self.assertLess(len(g["spawns"]), 3)
        self.call("/api/editor/apply", {"open": self.name, "tiles": [], "spawns": [
            {"x": 103, "y": 203 + i, "z": 7, "r": 1, "m": [["Rat", 0, 0, 60, 0, 2, {"chaosapex": "Rat"}]], **({"a": {"chaoshunt": "h"}} if i else {})} for i in range(2)]})
        g = self.job("clean", what="group", radius=12)
        self.assertEqual(sorted(str(s.get("a")) for s in g["spawns"]), ["None", "{'chaoshunt': 'h'}"])  # an install finds its spawns by the mark
        self.assertEqual(g["spawns"][0]["m"][0][6], {"chaosapex": "Rat"})

    def test_two_maps_side_by_side(self) -> None:
        other = sample()
        other.set((101, 201, 7), [0, 0, [36456]])  # another ground, apart from the next one
        other.set((500, 500, 6), [1, 9, [36300, 1740]])  # only there, of a house the open map lacks
        other.set((300, 600, 8), None)  # only here
        pack = io.BytesIO()
        with zipfile.ZipFile(pack, "w") as zf:
            zf.writestr("b.otbm", other.to_bytes())
            zf.writestr("b-spawn.xml", write_spawns([{"x": 500, "y": 500, "z": 6, "r": 1, "m": [["Rat", 0, 0, 60, 0, 2]]}]))
            zf.writestr("b-house.xml", write_houses([{"id": 9, "name": "Nova", "entry": [501, 500, 6], "rent": 0, "town": 1}], {9: 1}))
        self.assertEqual(self.call("/api/editor/upload?mode=compare&filename=b.zip", pack.getvalue()), {"compare": "b.zip"})
        r = self.job("compare")
        rows = {tuple(g["box"]): g["kinds"] for g in r["regions"]}
        self.assertEqual(rows, {(101, 201, 101, 201, 7): {"tile": 1}, (500, 500, 500, 500, 6): {"new": 1}, (300, 600, 300, 600, 8): {"gone": 1}})
        far = next(g["id"] for g in r["regions"] if g["box"][4] == 6)
        self.assertEqual(self.call("/api/editor/compare-see", {"id": far})["tiles"], [[500, 500, 6, 1, 9, [36300, 1740]]])
        t = self.job("compare-take", ids=[far])
        self.assertEqual((t["tiles"], t["houses_new"], [h["id"] for h in t["houses"]], t["spawns"][-1]["m"][0][0]), (1, 1, [9], "Rat"))
        self.assertEqual(self.ed.doc.get((500, 500, 6)), [1, 9, [36300, 1740]])
        self.assertEqual(self.ed.doc.get((101, 201, 7))[2], [36300])  # what was not chosen stays
        self.assertEqual(self.job("compare")["total"], 2)
        self.call("/api/editor/undo", {"op": t["op"]})
        self.assertIsNone(self.ed.doc.get((500, 500, 6)))
        self.assertEqual(self.job("compare")["total"], 3)
        self.call("/api/editor/save", {"label": "ponto"})
        self.call("/api/editor/apply", {"open": self.name, "tiles": [[100, 200, 7, 0, 0, [36456]]]})
        points = self.call(f"/api/editor/backups?name={urllib.parse.quote(self.name)}")["backups"]
        r = self.job("compare", backup=points[0]["id"], label="antes")
        self.assertIn([100, 200, 7, "tile"], [p for g in r["regions"] for p in g["at"]])
        self.assertEqual(r["label"], "antes")

    def knows(self, **more) -> None:
        """the facts of a few items, as a server with its items.otb gives them"""
        pc = self.ed.catalog()["pieces"]
        self.ed.facts.load()
        self.ed.facts._facts.update({36300: {"n": "grass", "o": 0}, pc["hole"]: {"n": "hole", "o": 2, "fc": "down"}, pc["teleport"]: {"n": "teleport", "o": 2}, 2160: {"n": "coin", "o": 5}, **more})

    def test_the_way_by_floors_teleports_and_doors(self) -> None:
        self.knows()
        d = self.job("path", a=[100, 200, 7], b=[119, 200, 7])
        self.assertEqual((d["found"], d["steps"], d["links"]), (True, 19, []))
        # an island: only a teleport leads to it
        tiles = [[700 + i, 700, 7, 0, 0, [36300]] for i in range(5)] + [[106, 205, 7, 0, 0, [36300, {"i": 1387, "to": [700, 700, 7]}]]]
        self.call("/api/editor/apply", {"open": self.name, "tiles": tiles})
        d = self.job("path", a=[106, 200, 7], b=[704, 700, 7])
        self.assertEqual((d["found"], d["steps"], d["links"]), (True, 10, [{"how": "teleport", "at": [106, 205, 7], "to": [700, 700, 7]}]))
        d = self.job("path", a=[704, 700, 7], b=[100, 200, 7])  # no way back
        self.assertEqual((d["found"], d["reached"]), (False, 5))
        # one floor down by a hole
        hole = self.ed.catalog()["pieces"]["hole"]
        self.call("/api/editor/apply", {"open": self.name, "tiles": [[110, 210, 7, 0, 0, [36300, hole]]] + [[109 + i, 209 + j, 8, 0, 0, [36300]] for i in range(3) for j in range(3)]})
        d = self.job("path", a=[110, 205, 7], b=[110, 210, 8])
        self.assertEqual([q["how"] for q in d["links"]], ["floor"])
        rec = self.call("/api/editor/job", {"kind": "path", "a": [5, 5, 7], "b": [100, 200, 7]})
        for _ in range(100):
            st = self.call(f"/api/jobs/{rec['id']}")
            st = st.get("job", st)
            if st["status"] not in ("running", "pending"):
                break
            time.sleep(0.05)
        self.assertIn("ponto de partida", st["output"])

    def test_the_ground_read_by_bytes_is_the_ground_read_tile_by_tile(self) -> None:
        self.knows()
        pc, rnd = self.ed.catalog()["pieces"], random.Random(3)
        d = OtbmDoc(width=1024, height=1024)
        kinds = [[36300], [36456], [36300, pc["hole"]], [36300, 2160], [36300, {"i": pc["teleport"], "to": [300, 300, 7]}], [36300, {"i": pc["teleport"], "to": [301, 300, 7]}], [2160], [36300, {"i": 2160, "n": 0xFD}]]
        for x in range(230, 262):  # 253, 254 and 255 are escaped in the file
            for y in range(230, 262):
                d.set((x, y, 7), [rnd.choice((0, 1)), rnd.choice((0, 0, 7)), rnd.choice(kinds)])
        d = OtbmDoc(d.to_bytes())
        d.set((240, 240, 7), [0, 0, [2160]])
        d.set((241, 240, 7), None)
        with mock.patch.object(self.ed, "doc", d):
            walk, change, ways, _doors = editor_aids.graph(self.ed, lambda a, b: None)
            plain = {p: self.ed._walk_info(t[2]) for p, t in d.tiles()}
        self.assertEqual(walk, {p for p, (ok, _c) in plain.items() if ok})
        self.assertEqual(change, {p for p, (_ok, c) in plain.items() if c})
        self.assertEqual(ways, {p: [tuple(t[2][1]["to"])] for p, t in d.tiles() if len(t[2]) > 1 and isinstance(t[2][1], dict) and t[2][1].get("to")})
        self.assertGreater(len(walk), 500)

    def test_ids_nobody_uses(self) -> None:
        got = self.job("free-ids", of="u", n=3)["ids"]
        taken = self.ed.doc
        self.assertEqual(len(set(got)), 3)
        self.assertTrue(all(i >= 1000 and i != 2002 for i in got))
        self.call("/api/editor/apply", {"open": self.name, "tiles": [[100, 200, 7, 0, 0, [36300, {"i": 1987, "c": [{"i": 2160, "u": got[0]}]}]]]})  # inside a chest counts
        self.assertEqual(self.job("free-ids", of="u", n=2)["ids"], got[1:])
        a = self.job("free-ids", of="a", n=5000)["ids"]
        self.assertFalse({1001, *range(47000, 48000)} & set(a))
        self.assertIs(taken, self.ed.doc)

    def test_more_faults(self) -> None:
        pc = self.ed.catalog()["pieces"]
        door, hole, tele = pc["door_h"], pc["hole"], pc["teleport"]
        self.knows()
        with mock.patch.object(self.ed.items, "items", {**self.ed.items.items, door: {"name": "closed door"}}):
            self.call("/api/editor/apply", {"open": self.name, "houses": [
                {"id": 3, "name": "Com porta", "entry": [105, 206, 7], "rent": 0, "town": 1}, {"id": 4, "name": "Sem porta", "entry": [900, 900, 7], "rent": 0, "town": 1}],
                "waypoints": [{"name": "a", "pos": [102, 202, 7]}, {"name": "a", "pos": [950, 950, 7]}], "spawns": [
                {"x": 110, "y": 203, "z": 7, "r": 1, "m": [["Nobody Knows Me", 0, 0, 60, 0, 2], ["Nobody Knows Me", 0, 0, 60, 0, 2]]}, {"x": 111, "y": 203, "z": 7, "r": 1, "m": []}],
                "tiles": [[104, 205, 7, 0, 3, [36300, door]], [107, 205, 7, 0, 0, [36300, hole]], [100, 200, 7, 0, 0, [36300] + [2160] * 11],
                          [101, 200, 7, 0, 0, [36300, {"i": tele, "to": [103, 200, 7]}]], [103, 200, 7, 0, 0, [36300, {"i": tele, "to": [101, 200, 7]}]], [102, 200, 7, 0, 0, [36300, pc["lockers"][0]]]]})
            d = self.job("diagnose", reach=False)
        n = {k: v["n"] for k, v in d["issues"].items()}
        for code, want in (("housedoor", 3), ("stairs", 1), ("pile", 1), ("teleloop", 2), ("depot", 1), ("waypoint", 2), ("creature", 2), ("spawntwin", 1), ("spawnempty", 1)):
            self.assertEqual(n.get(code), want, (code, d["issues"].get(code)))

    def test_mechanics_creatures_and_export(self) -> None:
        mech = self.call("/api/editor/mechanics")
        rows = {c["name"].lower(): c for c in creatures(REPO_DIR)}
        for b in mech["bosses"]:
            if b.get("name"):
                self.assertTrue(rows[b["name"].lower()]["boss"], b["name"])
        self.assertEqual(rows["talath"]["look"][0], 3529)  # the look the install steps give it
        out = Path(self.call("/api/editor/export", {"file": "golpes_teste.lua", "text": "return {}"})["file"])
        self.assertTrue(out.is_file() and out.is_relative_to(self.ed.root.resolve()) or out.is_relative_to(self.ed.root))
        for bad in ("../a.lua", "a.py", "A.lua", "x/y.lua"):
            self.call("/api/editor/export", {"file": bad, "text": "x"}, code=400)

    def test_library_and_notes(self) -> None:
        lib = {"grounds": {"meu chão": {"items": [[36300, 1]], "z": 10, "borders": []}}, "favourites": [["ground", "meu chão"]]}
        self.call("/api/editor/library", {"library": lib})
        self.assertEqual(self.call("/api/editor/catalog")["library"]["grounds"], lib["grounds"])
        self.call("/api/editor/notes", {"notes": [{"id": "1", "title": "x", "area": [1, 2, 3, 4, 7]}]})
        self.assertEqual(self.call("/api/editor/state")["notes"][0]["title"], "x")

    def test_another_site_cannot_write(self) -> None:
        self.call("/api/editor/save", {}, {"Origin": "https://example.com"}, 403)
        self.call("/api/editor/save", {}, {"Origin": self.url})


if __name__ == "__main__":
    unittest.main(verbosity=2)
