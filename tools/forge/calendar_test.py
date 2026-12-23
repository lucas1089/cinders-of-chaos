#!/usr/bin/env python3
"""python3 -I tools/forge/calendar_test.py : the calendar of events (O1087): the server's own hours in Brasilia time, both Lua
interpreters alike, another launch date looked at, an event switched off, what falls together and which bonuses multiply."""
from __future__ import annotations

import datetime as dt
import re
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

from core.calendar_store import KINDS, TZ, CalendarError, CalendarStore, when  # noqa: E402
from core.config import ForgeConfig  # noqa: E402

T = lambda *a: int(dt.datetime(*a, tzinfo=TZ).timestamp())  # noqa: E731


class CalendarTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.store = CalendarStore(ForgeConfig(repo_dir=str(REPO_DIR)))
        cls.year = cls.store.view(2027, "2027-03-05 15:00")

    def of(self, kind: str) -> list:
        return [r for r in self.year["rows"] if r[0] == kind]

    def test_the_hours_of_the_server(self) -> None:
        self.assertEqual([r[1:3] for r in self.of("carnaval")], [[T(2027, 2, 5), T(2027, 2, 10, 14)]])  # as carnaval_config.lua says
        self.assertEqual([r[1:3] for r in self.of("easter")], [[T(2027, 3, 21), T(2027, 4, 5)]])
        self.assertEqual([when(r[1]).strftime("%d/%m") for r in self.of("harvest")], ["25/10"])
        self.assertEqual(len(self.of("xmas")), 2)  # it goes over the new year
        self.assertEqual({when(r[1]).strftime("%H:%M") for r in self.of("worldboss")}, {"03:00", "09:00", "15:00", "21:00"})
        self.assertEqual({when(r[1]).strftime("%w %H:%M") for r in self.of("siege")}, {"6 22:00"})
        self.assertEqual({when(r[1]).strftime("%w %H:%M") for r in self.of("weekend")}, {"5 18:00"})
        self.assertEqual({when(r[1]).strftime("%w %H:%M") for r in self.of("invasion")}, {"3 19:00", "0 19:00"})
        self.assertEqual(len(self.of("mini")), 9 * 365)
        self.assertTrue(all(r[2] >= r[1] for r in self.year["rows"]))
        for f in {f for _, _, f in KINDS.values() if f}:
            self.assertTrue((REPO_DIR / "server/data/scripts/chaos" / f).is_file(), f)

    def test_another_launch(self) -> None:
        now = self.store.view(2027, "")
        text = (REPO_DIR / "server/data/scripts/chaos/launch_config.lua").read_text(encoding="utf-8")
        self.assertEqual((now["launch"], now["tried"]), (re.search(r'^\tlaunch = "([^"]+)"', text, re.M).group(1), False))
        self.assertEqual([r[1:3] for r in self.of("season")], [[T(2027, 3, 5, 15), T(2027, 6, 4, 15)]])
        self.assertEqual([r[1] for r in self.of("wipe")], [T(2027, 3, 3, 15)])
        self.assertEqual(self.of("pvp")[1][1:3], [T(2027, 4, 30, 15), T(2027, 6, 25, 15)])
        later = self.store.view(2028, "2027-03-05 15:00")
        self.assertEqual([[r[1], r[3]] for r in later["rows"] if r[0] == "anniversary"], [[T(2028, 3, 5), "Aniversário de Cinders, ano 1"]])
        self.assertIn("birthdayboss", {r[0] for r in later["rows"]})
        for bad in ("amanhã", "2027-13-01 10:00", "2027-03-05"):
            with self.assertRaises(CalendarError):
                self.store.view(2027, bad)
        with self.assertRaises(CalendarError):
            self.store.view(1, "")

    def test_what_falls_together(self) -> None:
        # owner 2026-12-23: every event on the full hour, at least 1 hour from the others
        for y in (2027, 2028):
            v = self.store.view(y, "2027-03-05 15:00")
            some = [r for r in v["rows"] if KINDS[r[0]][1] in ("hour", "small")]
            self.assertEqual({when(r[1]).strftime("%M") for r in some}, {"00"})
            starts = sorted(r[1] for r in some)
            self.assertGreaterEqual(min(q - p for p, q in zip(starts, starts[1:])), 3600)
            self.assertEqual([c for c in v["together"] if all(KINDS[k][1] in ("hour", "small") for k in c["kinds"])], [])
        row = lambda k, a, b, n="": {"kind": k, "start": a, "end": b, "name": n or KINDS[k][0], "xp": 0.0, "loot": 0.0}  # noqa: E731
        a, b, d = T(2027, 1, 1), T(2028, 1, 1), 86400
        pair = lambda *r: self.store.together(sorted(r, key=lambda q: q["start"]), a, b)  # noqa: E731
        self.assertEqual(pair(row("siege", a, a + 1500), row("worldboss", a + 3600, a + 7200)), [])
        self.assertEqual([(c["level"], c["minutes"]) for c in pair(row("siege", a, a + 1500), row("worldboss", a + 1500, a + 3000))], [(2, 0)])  # one ends as the other starts: too close
        self.assertEqual(pair(row("mini", a, a + 900), row("mini", a, a + 900)), [])
        sat = T(2027, 3, 27, 19)
        got = pair(*(row(k, t, t + 1800) for t in (sat, sat + 7 * d) for k in ("egg", "highlight")))
        self.assertEqual([(c["level"], c["text"], c["count"], c["when"], c["minutes"]) for c in got], [(2, "Ovo Ancestral e chefe do sábado", 2, "sábado às 19:00", 30)])
        self.assertEqual([c["level"] for c in pair(row("siege", a, a + 1500), row("mini", a + 600, a + 900))], [1])
        self.assertEqual(pair(row("easter", a, a + 9 * d), row("carnaval", a + 3 * d, a + 5 * d))[0]["when"], "04/01 a 05/01")
        got = pair(row("wipe", a + 2 * d, a + 2 * d), row("xmas", a, a + 6 * d), row("season", a - d, a + 4 * d, "Season of Ash"))
        self.assertEqual([(c["level"], c["text"]) for c in got], [(2, "Limpeza do beta no meio de Natal de Cinderhold"), (1, "Fim: Season of Ash no meio de Natal de Cinderhold")])

    def test_bonuses(self) -> None:
        top = self.year["boosts"][0]
        self.assertEqual((top["what"], set(top["names"]), top["total"]), ("experiência", {"Lua de Sangue", "Ritual do Crescimento"}, 1.88))
        r = [{"kind": "day", "start": 0, "end": 4 * 86400, "name": "A", "xp": 2.0, "loot": 0.0}, {"kind": "anniversary", "start": 86400, "end": 2 * 86400, "name": "B", "xp": 1.5, "loot": 1.2}]
        self.assertEqual([(q["total"], q["days"], q["first"]) for q in self.store.boosts(r, 0, 10 * 86400)], [(3.0, 1.0, 86400)])

    def test_both_interpreters_and_a_switch(self) -> None:
        cmd = [str(FORGE_DIR / "calendar.lua"), str(T(2027, 1, 1)), str(T(2027, 7, 1)), "2027-03-05 15:00"]
        got = [subprocess.run([i, *cmd], cwd=REPO_DIR / "server", capture_output=True, text=True).stdout for i in ("luajit", "lua5.3") if testskip.which(i, part="the calendar in " + i)]
        self.assertEqual(len(set(got)), 1)
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(REPO_DIR / "server/data", Path(d) / "server/data", ignore=shutil.ignore_patterns("monster", "npc", "items", "world"))
            p = Path(d) / "server/data/scripts/chaos/siege_config.lua"
            p.write_text(p.read_text(encoding="utf-8").replace("\tenabled = true,", "\tenabled = false,", 1), encoding="utf-8")
            v = CalendarStore(ForgeConfig(repo_dir=d)).view(2027, "")
            self.assertEqual((v["off"], [r for r in v["rows"] if r[0] == "siege"]), (["Cerco de guildas"], []))


if __name__ == "__main__":
    unittest.main()
