#!/usr/bin/env python3
"""python3 -I tools/forge/sounds_test.py : the sound editor (O1091) on a copy of the files it writes: every file a sound set names is heard,
a volume moves one value, a monster's voice, what is refused, and with ffmpeg a recording cut, levelled and put in a file's place in each
kind (its source row, licence, credit and level), the generators' own checks and the client's tests on the result, undo, and a trial that
leaves the real files alone."""
from __future__ import annotations

import io
import math
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import wave
from array import array
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(REPO_DIR / "tools" / "ci"))
import testskip  # noqa: E402

from core import sounds_store as so  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.jobs import JobManager  # noqa: E402

FFMPEG = bool(testskip.which("ffmpeg", part="the cuts of a recording") and testskip.which("ffprobe", part="the cuts of a recording"))
PAGE = "https://freesound.org/people/some.one/sounds/123456/"
FREE, OWN = {"title": "Big Fire", "url": PAGE, "cc0": True}, {"title": "My hit", "own": True}


def recording() -> bytes:
    """two dull blows, half a second apart"""
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(array("h", [int(12000 * math.exp(-(i % 22050) / 3000) * math.sin(i * 0.05 + 3 * math.sin(i * 0.01))) for i in range(66150)]).tobytes())
    return out.getvalue()


class SoundsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        for part in ("client/overlay/modules", "client/tools", "docs", "server/data", "server/tests", "server/tools", "tools/ci", "website/overlay/plugins/chaos/credits"):
            shutil.copytree(REPO_DIR / part, cls.repo / part, ignore=shutil.ignore_patterns("__pycache__", "sprites", "*.png", "*.bin", "video", "areaplan", "*.jpg"))
        subprocess.run(["git", "init", "-q"], cwd=cls.repo, check=True)  # the credits check and a trial ask git for the files
        cls.store = cls.make()
        cls.view = cls.store.overview()

    @classmethod
    def make(cls) -> so.SoundsStore:
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        return so.SoundsStore(cfg, ConfigsStore(cfg, JobManager()))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    def lines(self, body: dict) -> list:
        return [x for x in self.store.diff(body)["diff"].splitlines() if x[:1] in "+-" and x[:3] not in ("+++", "---")]

    def test_every_sound_is_there(self) -> None:
        files = self.view["files"]
        for s in [*self.view["sets"], *self.view["steps"]]:
            for f in s["files"]:
                self.assertIn(f, files, s["id"])
                self.assertTrue(self.store.path(f).is_file())
        self.assertGreater(len(files), 190)
        self.assertTrue(all(f["seconds"] > 0 for f in files.values()))
        for bad in ("../../x", "game/../hit_1", "game/none", "x/hit_1", ""):
            with self.assertRaises(KeyError):
                self.store.path(bad)

    def test_a_volume_moves_one_value(self) -> None:
        rows = self.lines({"sets": {"hit": {"db": -20.5, "gap": 90}}})
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].replace("db = -21", "db = -20.5")[1:], rows[1][1:])
        self.assertIn("gap = 500", self.lines({"events": {"attack": {"db": -18, "gap": 500}}})[1])
        with self.assertRaisesRegex(PlanError, "Nada mudou"):
            self.store.diff({"sets": {"hit": {"db": -21, "gap": 90}}})

    def test_a_monster_takes_another_voice(self) -> None:
        self.assertEqual(self.lines({"voices": {"Amazon": "ghost"}})[1], "+Amazon,ghost,hand")

    def test_refused(self) -> None:
        for body in ({"sets": {"hit": {"db": 3, "gap": 90}}}, {"sets": {"hit": {"db": "os.exit()", "gap": 90}}}, {"sets": {"nope": {"db": -20, "gap": 90}}}, {"events": {"hit": {"db": -20, "gap": 90}}},
                     {"voices": {"Amazon": "choir"}}, {"voices": {"Nobody at all": "ghost"}}, {"swaps": {"game/hit_1": {"cut": "0" * 16, "origin": OWN}}}):
            with self.assertRaises(PlanError, msg=str(body)):
                self.store.play(body)
        with self.assertRaisesRegex(PlanError, "feito por código"):
            self.store.cut({"key": "music/music_boss", "id": "0" * 16, "start": 0, "length": 300})

    @unittest.skipUnless(FFMPEG, "needs ffmpeg")  # not a skip: FFMPEG is asked of testskip above
    def test_what_is_no_sound(self) -> None:
        for data in (b"", b"hello", b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n", b"ffconcat version 1.0\nfile /etc/hostname\n"):
            with self.assertRaises(PlanError):
                self.store.upload(data)

    @unittest.skipUnless(FFMPEG, "needs ffmpeg")  # not a skip: FFMPEG is asked of testskip above
    def test_a_recording_in_every_kind(self) -> None:
        up = self.store.upload(recording())
        self.assertAlmostEqual(up["seconds"], 1.5, 2)
        cuts = {k: self.store.cut({"key": k, "id": up["id"], "start": 0, "length": n}) for k, n in (("game/fire_1", 900), ("world/chest_1", 900), ("monsters/undead_attack", 450), ("steps/stone_1", 300))}
        self.assertLess(abs(cuts["steps/stone_1"]["level"] - self.view["files"]["steps/stone_2"]["level"]), 1.5)  # a step sounds like its ground
        with self.assertRaisesRegex(PlanError, "milésimos"):
            self.store.cut({"key": "game/fire_1", "id": up["id"], "start": 0, "length": 1400})
        for origin, why in (({}, "nome"), ({"title": "x y"}, "endereço"), ({"title": "Fire", "url": "https://example.org/a"}, "endereço"), ({"title": "Fire", "url": PAGE}, "CC0"), ({"title": 'a"*b', "own": True}, "nome")):
            with self.assertRaisesRegex(PlanError, why):
                self.store.play({"swaps": {"game/fire_1": {"cut": cuts["game/fire_1"]["id"], "origin": origin}}})
        with self.assertRaisesRegex(PlanError, "corte a gravação"):
            self.store.play({"swaps": {"game/hit_1": {"cut": cuts["game/fire_1"]["id"], "origin": OWN}}})
        body = {"sets": {"hit": {"db": -20.5, "gap": 90}}, "voices": {"Amazon": "ghost"}, "swaps": {k: {"cut": c["id"], "origin": FREE if k[0] in "gw" else OWN} for k, c in cuts.items()}}
        before = {p: p.read_bytes() for p in self.repo.rglob("*") if p.is_file() and not {"out", ".git", "__pycache__"} & set(p.parts)}
        res = self.store.save({**body, "sha": self.store.diff(body)["sha"]})
        try:
            text = (self.repo / so.CREDITS).read_text(encoding="utf-8")
            self.assertIn(f"  - Used for: game sound fire_1, world sound chest_1\n  - Source: {PAGE}\n", text)
            self.assertNotIn("/sounds/442872/", text)  # nobody uses the old recording
            fresh = self.make()
            self.assertEqual(fresh.overview()["files"]["steps/stone_1"]["source"]["own"], True)
            for m in fresh.MAKERS:
                r = subprocess.run(m["cmd"], cwd=self.repo, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            def one(c: dict) -> tuple:
                r = subprocess.run(c["cmd"], cwd=self.repo / c["cwd"], capture_output=True, text=True, timeout=100)
                return c["label"], r.returncode, (r.stdout + r.stderr)[-500:]
            jobs = fresh.checks({}, {})
            self.assertGreaterEqual(len(jobs), 10)
            with ThreadPoolExecutor(3) as ex:
                self.assertEqual([r for r in ex.map(one, jobs) if r[1]], [])
        finally:
            self.store.restore(res["undo_entry"])
            for m in self.store.MAKERS:
                subprocess.run(m["cmd"], cwd=self.repo, capture_output=True)
        self.assertEqual([str(p) for p, v in before.items() if p.read_bytes() != v], [])

    @unittest.skipUnless(FFMPEG and testskip.which("git", part="the cuts of a recording"), "needs ffmpeg and git")
    def test_a_trial_leaves_the_real_file_alone(self) -> None:
        try:
            up, path = self.store.upload(recording()), self.store.path("game/crit_1")
            old, c = path.read_bytes(), self.store.cut({"key": "game/crit_1", "id": up["id"], "start": 0, "length": 400})
            self.store.checks = lambda body, plan: [{"label": "sounds", "kind": "checagem", "cmd": [sys.executable, "-I", "client/tools/gen_sfx.py", "--check"], "cwd": ""}]  # type: ignore[method-assign]
            job = self.store.act("try", {"swaps": {"game/crit_1": {"cut": c["id"], "origin": OWN}}})
            for _ in range(300):
                rec = self.store.configs.jobs.get(job["id"])
                if rec["status"] not in ("running", "queued"):
                    break
                time.sleep(0.2)
            self.assertEqual(rec["status"], "passed", rec.get("output"))
            self.assertEqual(path.read_bytes(), old)
        finally:
            self.store.__dict__.pop("checks", None)


if __name__ == "__main__":
    unittest.main()
