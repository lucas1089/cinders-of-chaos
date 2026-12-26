#!/usr/bin/env python3
"""python3 -I tools/forge/cutscene_test.py : cutscenes on a timeline (O1151) on a copy of the server: nothing changed moves no file, one step
moves its own line, a new scene with its number and its moment, a scene taken out, refusals, save and undo, the server's own tests on the
result; the page's player against the client's maths (cutscene_test.js). Needs luajit or lua5.3, and node."""
from __future__ import annotations

import copy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(FORGE_DIR.parent / "ci"))
import testskip  # noqa: E402
from core import cutscene_store as cs  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.jobs import JobManager  # noqa: E402


class CutsceneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        shutil.copytree(REPO_DIR / "server", cls.repo / "server", ignore=shutil.ignore_patterns("target", "__pycache__"))
        (cls.repo / "client").symlink_to(REPO_DIR / "client")
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cfg.resolved_base_dir = lambda: None  # type: ignore[method-assign]
        monsters = SimpleNamespace(list_summary=lambda: [{"name": "Grael", "source": "xml", "look_type": 35}])
        npcs = SimpleNamespace(npcs={"a": {"entry": {"name": "Seer", "look": {"type": "130", "head": "95"}}}})
        cls.store = cs.CutsceneStore(cfg, ConfigsStore(cfg, JobManager(cfg)), monsters, npcs)
        cls.view = cls.store.overview()
        cls.path = cls.repo / cs.CONFIG
        cls.was = cls.path.read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def tearDown(self) -> None:
        self.path.write_text(self.was, encoding="utf-8")

    def body(self, i: int = 0) -> dict:
        s = copy.deepcopy(self.view["scenes"][i])
        return {"id": s["id"], "data": s}

    def lines(self, b: dict) -> list:
        return [x for x in self.store.diff(b)["diff"].splitlines() if x[:1] in ("+", "-") and x[:3] not in ("+++", "---")]

    def save(self, b: dict) -> dict:
        return self.store.save({**b, "sha": self.store.diff(b)["sha"]})

    def tests(self) -> None:
        for lua in ("luajit", "lua5.3"):
            if testskip.which(lua, part="the server's tests in " + lua):
                for t in ("cutscene", "cutscene_when"):
                    r = subprocess.run([lua, f"tests/{t}_test.lua"], cwd=self.repo / "server", capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-500:])

    def test_the_page_reads_everything(self) -> None:
        self.assertGreater(len(self.view["effects"]), 500)
        self.assertEqual([q["name"] for q in self.view["looks"]], ["Grael", "Seer"])
        self.assertTrue(all(len(self.view["moments"][k]) > 5 for k in ("zone", "act", "boss")))
        for i in range(len(self.view["scenes"])):
            got = self.store.play(self.body(i))
            self.assertEqual((got["problems"], got["changed"]), ([], []))
            with self.assertRaisesRegex(PlanError, "Nada mudou"):
                self.store.diff(self.body(i))

    def test_one_step_moves_its_line(self) -> None:
        b = self.body()
        shake = next(q for q in b["data"]["steps"] if q["k"] == "shake")
        shake["px"] = 5
        self.assertEqual([x.strip() for x in self.lines(b)], ["-\t\t\t\t{t = 4700, k = \"shake\", ms = 500, px = 3},", "+\t\t\t\t{t = 4700, k = \"shake\", ms = 500, px = 5},"])
        got = self.save(b)
        self.tests()
        self.store.restore(got["undo_entry"])
        self.assertEqual(self.path.read_text(encoding="utf-8"), self.was)

    def test_a_new_scene_and_one_taken_out(self) -> None:
        zone, act, boss = (self.view["moments"][k][-1][0] for k in ("zone", "act", "boss"))
        first = self.view["limits"]["next"]
        for n, when in enumerate(({"on": "zone", "of": zone}, {"on": "act", "of": act}, {"on": "boss", "of": boss}, {"on": "level", "of": 100}, {"on": "login"})):
            s = copy.deepcopy(self.view["scenes"][0])
            s.update(id=f"made_{n}", name=f"Made {n}", when=when, once=False)
            s["steps"][3].update(text='He said "no" \\ then.', pt="Ele disse “não”, então é isso.")
            s["steps"].reverse()  # the store puts them in order
            self.assertEqual(self.store.play({"fresh": True, "data": s})["problems"], [])
            self.save({"fresh": True, "data": s})
        d = self.store.overview()
        self.assertEqual([(q["index"], q["once"], q["when"]["on"]) for q in d["scenes"][-5:]], [(first + i, True, w) for i, w in enumerate(("zone", "act", "boss", "level", "login"))])
        self.assertEqual(d["scenes"][-1]["steps"][3]["text"], 'He said "no" \\ then.')
        self.tests()
        self.save({"id": "made_4", "drop": True})
        d = self.store.overview()
        self.assertEqual((d["scenes"][-1]["id"], d["limits"]["next"]), ("made_3", first + 5))  # the number of a scene that went away is never given again
        self.tests()

    def test_every_scene_taken_out_and_a_first_one_again(self) -> None:
        text = (self.repo / cs.CONFIG).read_bytes()
        self.addCleanup((self.repo / cs.CONFIG).write_bytes, text)
        for q in self.store.overview()["scenes"]:
            self.save({"id": q["id"], "drop": True})
        self.assertEqual(self.store.overview()["scenes"], [])
        s = dict(copy.deepcopy(self.view["scenes"][0]), id="first_again", name="First again")
        self.save({"fresh": True, "data": s})
        self.assertEqual([q["id"] for q in self.store.overview()["scenes"]], ["first_again"])

    def test_refusals(self) -> None:
        def refused(words: str, change, fresh: bool = False) -> None:
            b = self.body()
            change(b["data"])
            b["fresh"] = fresh
            try:
                got = " ".join(self.store.play(b)["problems"])
            except PlanError as exc:
                got = str(exc)
            self.assertIn(words, got)
            if words not in ("",):
                with self.assertRaises(PlanError):
                    self.store.diff(b)
        step = lambda s, k: next(q for q in s["steps"] if q["k"] == k)  # noqa: E731
        refused("sem acento", lambda s: step(s, "text").update(text="Olá"))
        refused("português", lambda s: step(s, "text").update(pt=" "))
        refused("coluna", lambda s: step(s, "camera").update(dx=8))
        refused("não conheço o efeito", lambda s: step(s, "effect").update(fx=65000))
        refused("ainda não está", lambda s: step(s, "say").update(t=0))
        refused("faixas", lambda s: s["steps"].pop(-2))
        refused("câmera", lambda s: s["steps"].remove(step(s, "follow")))
        refused("fica preta", lambda s: s["steps"].pop())
        refused("1 a 60 segundos", lambda s: s["steps"].append({"t": 60000, "k": "shake", "ms": 500, "px": 2}))
        refused("Escolha a zona", lambda s: s.update(when={"on": "zone", "of": "nowhere"}))
        refused("Nível da cena", lambda s: s.update(when={"on": "level", "of": "9"}))
        refused("esta chave", lambda s: None, True)
        refused("letras minúsculas", lambda s: s.update(id="os.exit()"), True)
        refused("tipo desconhecido", lambda s: s["steps"].append({"t": 1, "k": "lua"}))

    def test_the_player_of_the_page(self) -> None:
        if not testskip.which("node", part="the page's player"):
            self.skipTest("testskip.which found no node")
        lua = next(i for i in ("luajit", "lua5.3") if testskip.which(i, part="the client's maths in " + i))
        r = subprocess.run(["node", str(FORGE_DIR / "cutscene_test.js"), lua], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == "__main__":
    unittest.main()
