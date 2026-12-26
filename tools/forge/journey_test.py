#!/usr/bin/env python3
"""python3 -I tools/forge/journey_test.py : the player's journey (O1158): every system with a level of its own is on it, the campaign's zones, the
hours are the levelling model's, a system switched off is no news, the same reading in LuaJIT and Lua 5.3, and the page's rule of the long
stretches (static/journey.js, node). Reads only."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.insert(0, str(REPO_DIR / "tools" / "ci"))
import testskip  # noqa: E402
from core.journey_store import CHAOS, KINDS, TOP, JourneyError, JourneyStore  # noqa: E402


class JourneyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.d = JourneyStore(REPO_DIR).read()

    def rows(self, kind: str, **more: object) -> dict:
        return {e["pt"]: e for e in self.d["events"] if e["kind"] == kind and all(e.get(k) == v for k, v in more.items())}

    def test_everything_is_read(self) -> None:
        self.assertEqual(self.d["unnamed"], [], "a config with a minLevel needs a row in SYSTEMS of journey.lua")
        self.assertEqual(self.d["missing"], [], "a config of journey.lua changed its shape")
        self.assertEqual({e["kind"] for e in self.d["events"]}, set(KINDS))
        self.assertTrue(all(1 <= e["level"] and e["pt"] and e["en"] for e in self.d["events"]))
        self.assertEqual(len(self.d["vocations"]), 21)

    def test_levels_are_the_configs(self) -> None:
        raid = (REPO_DIR / CHAOS / "raid_config.lua").read_text(encoding="utf-8")
        self.assertIn(f"minLevel = {self.rows('system')['Raide do Ashen Sepulchre']['level']},", raid)
        self.assertTrue(self.rows("system")["Guerra dos Reinos"].get("off"), "off in its config")
        zones = self.rows("hunt", world="campaign")
        self.assertGreater(len(zones), 30)
        self.assertEqual(zones["Brenmoor em chamas"]["en"] != "", True)
        self.assertIn("Campanha: Prólogo", self.rows("story", world="campaign"))
        self.assertIn("Conto: A Contagem dos Ashmaw", self.rows("story", world="campaign"))
        self.assertNotIn("Conto: A Contagem dos Ashmaw", self.rows("story", world="base"))

    def test_hours(self) -> None:
        h = self.d["hours"]
        self.assertEqual(len(h), TOP + 1)
        self.assertEqual(h[1], 0)
        self.assertTrue(all(a <= b for a, b in zip(h[1:], h[2:])))
        self.assertGreater(h[TOP], 300)

    def test_both_interpreters(self) -> None:
        names = ",".join(sorted(p.stem for p in (REPO_DIR / CHAOS).glob("*_config.lua")))
        said = []
        for lua in ("luajit", "lua5.3"):
            if not testskip.which(lua, part="the journey in " + lua):
                return
            r = subprocess.run([lua, str(FORGE_DIR / "journey.lua"), str(FORGE_DIR), names], cwd=REPO_DIR / "server", capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            said.append(r.stdout)
        self.assertEqual(said[0], said[1])

    def test_a_broken_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "server").mkdir()
            with self.assertRaises(JourneyError):
                JourneyStore(Path(tmp)).read()

    def test_long_stretches(self) -> None:
        if not testskip.which("node", part="the page's rule of long stretches"):
            return
        d = {"events": [{"level": 1, "kind": "system"}, {"level": 5, "kind": "goal"}, {"level": 6, "kind": "system", "off": True}, {"level": 8, "kind": "hunt", "world": "base"},
                        {"level": 9, "kind": "spell", "voc": "Monk"}, {"level": 30, "kind": "system"}], "hours": [0, *range(20)], "kinds": KINDS, "count": ["system", "hunt", "spell"]}
        js = f"""global.window = {{ForgeBridge: {{}}}}; global.document = {{}}; require({json.dumps(str(FORGE_DIR / 'static/journey.js'))});
          const d = {json.dumps(d)}, use = new Set(d.count), at = (o) => window.ForgeJourney.gaps(d, {{least: 5, voc: '', world: 'campaign', use, ...o}}).map((g) => [g.from, g.to, g.hours]);
          console.log(JSON.stringify([at({{}}), at({{world: 'base'}}), at({{voc: 'Monk'}}), at({{least: 19.5}})]));"""
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True, timeout=30).stdout)
        self.assertEqual(out, [[[1, 20, 19]], [[8, 20, 12], [1, 8, 7]], [[9, 20, 11], [1, 9, 8]], []])


if __name__ == "__main__":
    unittest.main()
