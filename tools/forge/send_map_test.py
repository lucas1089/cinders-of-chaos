#!/usr/bin/env python3
"""Tests of the panel "Enviar mapa ao jogo" (O1145): core/send_map.py on a made-up server folder (items.otb and items.xml of six items) and a small map:
what refuses a map, what only warns, the way back, the files written and read back by server/tools/world_extras.py, taken out again; the request for
the world build in core/publish_store.py with a fake gh; the page's short name (node). Needs numpy, as the audits do."""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path[:0] = [str(FORGE_DIR), str(REPO_DIR / "tools" / "ci")]

import numpy  # noqa: E402,F401  the audits ask for it
import testskip  # noqa: E402
import forge as forge_srv  # noqa: E402
from core import publish_store, send_map  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.otbm_edit import OtbmDoc  # noqa: E402

GROUND, ROCK, SWORD, PORTAL, WALL = 100, 200, 300, 1387, 400
OTB = {GROUND: (1, 0), ROCK: (0, 1), SWORD: (0, 32), PORTAL: (0, 0), WALL: (0, 0)}


def otb() -> bytes:
    esc = lambda b: b.replace(b"\xfd", b"\xfd\xfd").replace(b"\xfe", b"\xfd\xfe").replace(b"\xff", b"\xfd\xff")
    out = b"\0\0\0\0\xfe\0" + struct.pack("<I", 0)
    for sid, (group, flags) in OTB.items():
        out += b"\xfe" + esc(bytes([group]) + struct.pack("<I", flags) + b"\x10" + struct.pack("<HH", 2, sid) + b"\x11" + struct.pack("<HH", 2, sid)) + b"\xff"
    return out + b"\xff"


class SendTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tp = Path(self.tmp.name)
        (tp / "data" / "items").mkdir(parents=True)
        (tp / "data" / "items" / "items.otb").write_bytes(otb())
        (tp / "data" / "items" / "items.xml").write_text('<items><item id="1387" name="magic forcefield"><attribute key="type" value="teleport"/></item></items>')
        (tp / "data" / "npc").mkdir()
        (tp / "data" / "npc" / "Guia.xml").write_text("<npc/>")
        server, app = forge_srv.create_server(port=0, config_path=tp / "forge.json", cfg=ForgeConfig(repo_dir=str(REPO_DIR), base_dir=str(tp / "data")))
        self.addCleanup(server.server_close)
        self.ed = app.editor
        self.ed.root = tp / "maps"
        self.root = tp / "extras"
        self.root.mkdir()
        p = mock.patch.object(send_map, "_root", lambda _ed: self.root)
        p.start()
        self.addCleanup(p.stop)
        doc = OtbmDoc(None, 512, 512)
        for x in range(100, 130):
            for y in range(100, 130):
                doc.set((x, y, 7), [0, 0, [GROUND]])
        self.ed._begin("ilha", doc, [{"x": 120, "y": 120, "z": 7, "r": 2, "m": [["Rat", 0, 0, 60, 0, 2], ["Guia", 1, 0, 60, 1, 2]]}], [])

    def send(self, **kw):
        q = dict(entry=[105, 105, 7], id="ilha", name="Ilha Perdida", name_en="Lost Isle", city="brenmoor", level=[50, 80])
        return send_map.send(self.ed, {**q, **kw}, lambda _a, _b: None)

    def texts(self, **kw):
        return [e["text"] for e in self.send(**kw)["errors"]]

    def test_send_and_take_out(self) -> None:
        got = self.send()
        self.assertEqual((got["bad"], got["written"], got["monsters"], got["tiles"], got["reached"]), (0, False, 1, 900, 900))
        self.assertEqual(list(self.root.iterdir()), [])  # a check writes nothing
        got = self.send(write=True)
        self.assertTrue(got["written"])
        st = send_map.state(self.ed)
        self.assertEqual([(m["id"], m["entry"], m["exit"]) for m in st["sent"]], [("ilha", [105, 105, 7], got["back"])])
        self.assertIn("brenmoor", [c["id"] for c in st["cities"]])
        X = send_map._tools(REPO_DIR)
        man, tiles = X.load_all(root=str(self.root))[0]
        self.assertEqual((len(tiles), man["spawns"][0]["m"][0][0]), (900, "Rat"))
        for bad in ("../x", "nada", ""):
            with self.assertRaises(ValueError):
                send_map.drop(self.ed, bad)
        (self.root / "ilha" / "minha nota.txt").write_text("x")
        with self.assertRaisesRegex(ValueError, "outros arquivos"):
            send_map.drop(self.ed, "ilha")
        (self.root / "ilha" / "minha nota.txt").unlink()
        self.assertEqual(send_map.drop(self.ed, "ilha")["sent"], [])

    def test_what_refuses_a_map(self) -> None:
        doc = self.ed.doc
        self.ed.spawns[0]["m"] += [["Bicho Inventado", 2, 0, 60, 0, 2], ["Rat", 3, 0, 60, 0, 2], ["Rat", 4, 0, 60, 0, 2]]
        doc.set((123, 120, 7), [0, 0, [GROUND, ROCK]])
        doc.set((124, 120, 7), [1, 0, [GROUND]])
        self.assertEqual(self.texts(write=True), ["Bicho Inventado: o servidor não tem essa criatura", "Rat em tile bloqueado", "Rat em zona de proteção"])
        self.assertEqual(list(self.root.iterdir()), [])
        del self.ed.spawns[0]["m"][2:]
        doc.set((110, 110, 7), [0, 0, [GROUND, 65000]])
        doc.set((111, 110, 7), [0, 0, [ROCK]])
        self.assertEqual(sorted(self.texts()), ["id que o servidor não conhece", "itens sem chão"])
        with self.assertRaisesRegex(ValueError, "chegada"):
            self.send(entry=[1, 1, 7])

    def test_what_only_warns(self) -> None:
        doc = self.ed.doc
        doc.set((110, 110, 7), [0, 0, [GROUND, SWORD]])
        for x in range(118, 123):
            for y in range(118, 123):
                if max(abs(x - 120), abs(y - 120)) == 2:
                    doc.set((x, y, 7), [0, 0, [GROUND, ROCK]])
        got = self.send()
        self.assertEqual(got["bad"], 0)
        self.assertEqual([w["text"].split(" que")[0] for w in got["warnings"]], ["Rat onde ninguém chega", "1 itens no chão"])

    def test_a_teleport_counts_only_when_it_is_reached(self) -> None:
        doc = self.ed.doc
        doc.set((300, 300, 7), [0, 0, [GROUND]])
        doc.set((302, 300, 7), [0, 0, [GROUND, {"i": PORTAL, "to": [310, 300, 7]}]])
        doc.set((310, 300, 7), [0, 0, [GROUND]])
        self.assertEqual(self.send()["reached"], 900)
        doc.set((106, 108, 7), [0, 0, [GROUND, {"i": PORTAL, "to": [310, 300, 7]}]])
        self.assertEqual(self.send()["reached"], 901)

    def test_no_server_folder(self) -> None:
        self.ed.base_dir = None
        self.assertIn("Falta a pasta do servidor", send_map.state(self.ed)["missing"])
        with self.assertRaisesRegex(ValueError, "Falta a pasta do servidor"):
            self.send()


class WorldBuildTests(unittest.TestCase):
    def test_the_request(self) -> None:
        store = publish_store.PublishStore.__new__(publish_store.PublishStore)
        store.cfg = ForgeConfig(repo_dir=str(REPO_DIR))
        run = {"status": "in_progress", "conclusion": None, "created_at": "2027-01-01T00:00:00Z", "html_url": "u"}
        with mock.patch.object(store, "slug", lambda: "a/b", create=True), mock.patch.object(store, "main", lambda: "main", create=True), \
                mock.patch.object(store, "git", lambda *_a, **_k: "ilha\n", create=True), \
                mock.patch.object(store, "gh", lambda *_a: {"workflow_runs": [run]}, create=True), \
                mock.patch.object(publish_store.shutil, "which", lambda _n: "gh"), mock.patch.object(publish_store.subprocess, "run") as sent:
            sent.return_value = mock.Mock(returncode=0)
            self.assertEqual(store.world()["on_main"], ["ilha"])
            with self.assertRaisesRegex(publish_store.PublishError, "já está sendo montado"):
                store.build_world()
            sent.assert_not_called()
            run["status"] = "completed"
            store.build_world()
            self.assertIn("ref=main", sent.call_args[0][0])
            sent.return_value.returncode = 1
            with self.assertRaisesRegex(publish_store.PublishError, "não aceitou"):
                store.build_world()


class PageTests(unittest.TestCase):
    def test_short_name(self) -> None:
        node = testskip.which("node", part="the short name of the page")
        if not node:
            self.skipTest("testskip.which found no node")
        code = "const {slug}=require(process.argv[1]);console.log(JSON.stringify(['Ilha Perdida','  Vulcão do Ção! ','---'].map(slug)))"
        out = subprocess.run([node, "-e", code, str(FORGE_DIR / "static" / "editor_send.js")], capture_output=True, text=True, check=True, env=dict(os.environ))
        self.assertEqual(json.loads(out.stdout), ["ilha-perdida", "vulcao-do-cao", ""])


if __name__ == "__main__":
    unittest.main(verbosity=1)
