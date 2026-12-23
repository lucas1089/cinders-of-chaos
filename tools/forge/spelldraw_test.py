#!/usr/bin/env python3
"""python3 -I tools/forge/spelldraw_test.py : the visual spell editor of the Forge (O1079) on a copy of the files it writes: a spell nobody
changed moves nothing, a drawn area moves the config, the spell list, the balance table and the Spellbook together, what is refused, save,
undo, a file that moved on, the cast played by the real script, and the page's shapes held to the server's. Needs luajit or lua5.3, and
node for the last part."""
from __future__ import annotations

import json
import random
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

from core import spelldraw_store as sd  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.spells_store import SpellStore  # noqa: E402

RAM = 258  # Siege Ram, a wave that leaves its cast to the kit


def copy_repo(to: Path) -> None:
    """links to the repository, with real copies of the folders the editor writes in"""
    real = {"server", "server/data", "server/data/scripts", "server/data/scripts/chaos", "server/data/spells", "server/data/spells/chaos", "server/data/lib"}
    for rel in sorted(real):
        (to / rel).mkdir(parents=True, exist_ok=True)
        for p in (REPO_DIR / rel).iterdir():
            if f"{rel}/{p.name}" in real:
                continue
            shutil.copy2(p, to / rel / p.name) if p.is_file() else (to / rel / p.name).symlink_to(p)
    for p in REPO_DIR.iterdir():
        if p.name not in ("server", ".git"):
            (to / p.name).symlink_to(p)


class SpellDrawTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        copy_repo(cls.repo)
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cls.jobs = JobManager()
        cls.store = sd.SpellDrawStore(cfg, SpellStore(cfg), ConfigsStore(cfg, cls.jobs))
        cls.store.stage = Path(cls.dir.name) / "stage"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def body(self, sid: int = RAM, **change) -> dict:
        d = self.store.detail(sid)
        spec = {**d["spec"], **change}
        return {"id": sid, "spec": {k: v for k, v in spec.items() if v is not None}, "attrs": d["attrs"]}

    def drawn(self, frames, **more) -> dict:
        return self.body(shape="drawn", at="self", turn=True, frames=frames, depth=None, halfWidth=None, **more)

    def test_a_spell_nobody_changed_moves_nothing(self) -> None:
        rows = self.store.rows()
        self.assertGreater(len(rows), 150)
        for sid in rows:
            p = self.store.plan(self.body(sid))
            self.assertEqual((sid, p["problems"], sorted(p["files"])), (sid, [], []))

    def test_a_drawing_moves_every_file_and_undo_brings_them_back(self) -> None:
        body = self.drawn([{"atMs": 0, "rows": ["###", ".o."]}, {"atMs": 400, "rows": ["###", ".o."], "mult": 0.5}])
        p = self.store.plan(body)
        self.assertEqual((p["problems"], p["hits"]["one"], p["hits"]["five"]), ([], 1.5, 3))
        diff = self.store.diff(body)
        for word in ('shape = "drawn"', "turn = true", 'shape = "wave", depth = 1, halfWidth = 1', "rotation_model.csv"):
            self.assertIn(word, diff["diff"])
        self.assertNotIn("depth = 3, halfWidth = 1, hits", diff["diff"])
        with self.assertRaisesRegex(sd.SpellDrawError, "mudaram desde"):
            self.store.save({**body, "sha": "0" * 64})
        old = {rel: (self.repo / rel).read_bytes() for rel in p["files"]}
        res = self.store.save({**body, "sha": diff["sha"]})
        self.assertEqual(self.store.detail(RAM)["spec"]["shape"], "drawn")
        self.assertEqual(self.store.plan(self.body())["files"], {}, "the saved spell reads back as it was drawn")
        if testskip.which("luajit", part="the saved config in LuaJIT"):
            run = subprocess.run(["luajit", "-e", 'dofile("data/scripts/chaos/spell_shapes_core.lua") dofile("data/scripts/chaos/attack_kit_core.lua") dofile("data/scripts/chaos/new_spells_warrior_config.lua")'], cwd=self.repo / "server", capture_output=True, text=True)
            self.assertNotIn("syntax", run.stderr)
        self.store.restore(res["undo_entry"])
        self.assertEqual({rel: (self.repo / rel).read_bytes() for rel in old}, old)

    def test_two_frames_on_one_enemy_count_twice(self) -> None:
        one = self.drawn([{"atMs": 0, "rows": ["###", "###", ".O."]}])
        two = self.drawn([{"atMs": 0, "rows": ["###", "###", ".O."]}, {"atMs": 300, "rows": ["###", "###", "..."]}])
        two["spec"]["frames"][1]["rows"][2] = ".O."
        a, b = self.store.plan(one), self.store.plan(two)
        self.assertEqual((a["hits"]["one"], b["hits"]["one"]), (1, 2))
        x, y = (self.store.estimate(p, "")["rows"][3]["cast"] for p in (a, b))
        self.assertAlmostEqual(y / x, 2, delta=0.02)

    def test_target_and_self_change_the_spell_list(self) -> None:
        body = self.body(shape="around", radius=2, depth=None, halfWidth=None, range=None)
        xml = self.store.plan(body)["files"][sd.XML][1]
        line = next(q for q in xml.split("\n") if f'spellid="{RAM}"' in q)
        self.assertIn('selftarget="1"', line)
        self.assertNotIn("needtarget", line)

    def test_what_is_refused(self) -> None:
        for change, word in (({"shape": "nada"}, ""), ({"nsfx": "efeito_que_nao_existe"}, ""), ({"scale": -1}, ""), ({"range": 30}, "")):
            with self.subTest(change), self.assertRaises((sd.SpellDrawError, ValueError)):
                p = self.store.plan(self.body(**change))
                if p["problems"]:
                    raise sd.SpellDrawError(p["problems"][0])
        for frames in ([], [{"atMs": 0, "rows": ["###"]}], [{"atMs": 0, "rows": ["#o#", "#"]}], [{"atMs": 0, "rows": ["#x#", ".o."]}]):
            with self.subTest(frames=frames), self.assertRaises((sd.SpellDrawError, ValueError)):
                p = self.store.plan(self.drawn(frames))
                if p["problems"]:
                    raise sd.SpellDrawError(p["problems"][0])
        locked = next(s for s in self.store.rows() if self.store.detail(s)["locks"].get("cooldown"))
        body = self.body(locked)
        body["attrs"] = {**body["attrs"], "cooldown": int(body["attrs"]["cooldown"]) + 1000}
        with self.assertRaisesRegex(sd.SpellDrawError, "preso"):
            self.store.plan(body)

    def test_the_tools_and_checks_exist(self) -> None:
        for rel, _args in sd.REMAKE:
            self.assertTrue((REPO_DIR / rel).is_file(), rel)
        for kind, rel, *_ in sd.CHECKS:
            self.assertTrue((REPO_DIR / ("server" if kind == "lua" else "") / rel).is_file(), rel)

    @unittest.skipUnless(testskip.which("lua5.3", part="the spell probe"), "the probe needs lua5.3")
    def test_the_real_script_plays_the_drawing(self) -> None:
        out = self.store.preview({**self.drawn([{"atMs": 0, "rows": ["#.#", ".o."]}, {"atMs": 600, "rows": ["###", ".o."]}]), "dir": 1})
        self.assertEqual((out["problems"], out["play"]["why"]), ([], ""))
        times = {s[-1] for s in out["play"]["steps"]}
        self.assertTrue({0, 600} <= times, out["play"]["steps"])
        self.assertTrue(all(r["cast"] > 0 for r in out["estimate"]["rows"]))

    @unittest.skipUnless(testskip.which("node", part="the shapes of the page"), "needs node")
    def test_the_page_draws_what_the_server_hits(self) -> None:
        r, cases = random.Random(7), []

        def drawing() -> list:
            w, h = r.randint(1, 7), r.randint(1, 7)
            cells = [[r.choice("#.") for _ in range(w)] for _ in range(h)]
            cells[r.randrange(h)][r.randrange(w)] = r.choice("oO")
            return ["".join(q) for q in cells]

        make = {
            "single": lambda: {}, "dot": lambda: {"ticks": 3, "tickMs": 1000}, "circle": lambda: {"radius": r.randint(1, 3)}, "around": lambda: {"radius": r.randint(1, 3)},
            "wave": lambda: {"depth": r.randint(1, 5), "halfWidth": r.randint(0, 3)}, "line": lambda: {"length": r.randint(1, 6)},
            "zone": lambda: {"radius": 2, "pulses": 3, "pulseMs": 1000, "at": r.choice(["self", "target"])}, "delayed": lambda: {"radius": 1, "delayMs": 1000, "warnFx": "x"},
            "cross": lambda: {"arm": r.randint(1, 3), "diagonal": r.random() < 0.5}, "rain": lambda: {"radius": 2, "drops": 8, "dropMs": 200},
            "dash": lambda: {"length": 3, "width": r.randint(0, 1)}, "bend": lambda: {"length": 5}, "phased": lambda: {"phases": [{"atMs": 0, "radius": 1}, {"atMs": 400, "ring": 2, "mult": 0.5}]},
            "drawn": lambda: {"turn": r.random() < 0.6, "at": r.choice(["self", "target"]), "frames": [{"atMs": 0, "rows": drawing()}, {"atMs": 500, "rows": drawing(), "warn": True}, {"atMs": 900, "rows": drawing(), "mult": 1.5}]},
        }
        for shape, fields in make.items():
            for d in range(4):
                spec = {"shape": shape, "range": 5, "pMin": 1, "pMax": 1, "scale": 1, **fields()}
                got = self.store.look(spec, True, d)
                if not got["problems"]:
                    cases.append({"spec": spec, "dir": d, "dist": self.store.distance(spec), "steps": got["steps"]})
        self.assertGreater({c["spec"]["shape"] for c in cases}.__len__(), 11)
        script = """const S=require(process.argv[1]),fs=require('fs');for(const c of JSON.parse(fs.readFileSync(0,'utf8'))){let n=0;const rng=k=>{n=(n*7+3)%1009;return n%k+1};
          const v=S.STEP[c.dir],self=c.spec.at==='self'||c.spec.shape==='around',t=[v[0]*c.dist,v[1]*c.dist];const flat=l=>JSON.stringify(l.map(s=>[s.atMs,!!s.warn,s.tiles.map(q=>q.map(z=>z+0||0).join()).sort()]));
          const a=flat(S.timeline(c.spec,[0,0],self?null:t,c.dir,rng)),b=flat(c.steps);if(a!==b){console.log(JSON.stringify(c.spec),c.dir,a,b);process.exitCode=1}}"""
        run = subprocess.run(["node", "-e", script, str(FORGE_DIR / "static" / "spell_shapes.js")], input=json.dumps(cases), capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stdout[:900], run.stderr[:600]), (0, "", ""))
        rows = subprocess.run(["node", "-e", "const S=require(process.argv[1]);console.log(JSON.stringify([S.rowsOf([[-1,-1],[1,-1]]),S.rowsOf([[0,0]]),S.drawn(['#.#','.o.'])]))", str(FORGE_DIR / "static" / "spell_shapes.js")], capture_output=True, text=True)
        self.assertEqual(json.loads(rows.stdout), [["#.#", ".o."], ["O"], [[-1, -1], [1, -1]]])


if __name__ == "__main__":
    unittest.main(warnings="ignore")  # rotation_sim.py leaves its files to the interpreter
