#!/usr/bin/env python3
"""python3 -I tools/forge/news_test.py : the news for the players (O1092) on a small repository with a history: every note we have reads and
writes back the same, the draft names what the content gained since a day in both languages, a draft becomes a published note under its new
name, what is refused, undo, and the game's test and the site's generator on the result."""
from __future__ import annotations

import json
import os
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

from core import news_store as nw  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.jobs import JobManager  # noqa: E402

FILES = ("ROADMAP.md", nw.SPELLS, nw.UNIQUES, nw.WORLD, nw.PLACES, nw.BOSSES, nw.CHANGELOG, "website/tools/changelog_source.json", "website/tools/gen_site_media.py", nw.OUT, "website/overlay/plugins/chaos/guide/guide_data.json",
         "website/overlay/layouts/chaos/views/serverinfo.php", "server/tools/gen_changelog.py", "server/deploy/discord_bot/changes_export.py", "server/deploy/discord_bot/bot_core.py", "website/overlay/plugins/chaos/discord_lib.php", "tools/ci/check_names.py", nw.TERMS, "server/tests/lib/posix.lua", "server/tests/patchnotes_test.lua", "server/tests/patchnotes_discord_test.lua")
MONSTER = '<?xml version="1.0"?>\n<monster name="{n}"><health now="{h}" max="{h}"/><level min="{l}" max="{l}"/><flags><flag isboss="{b}"/></flags></monster>\n'


class NewsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dir = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.dir.name) / "repo"
        for f in FILES:
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_DIR / f, cls.repo / f)
        shutil.copytree(REPO_DIR / nw.NOTES, cls.repo / nw.NOTES)
        cls.monster("Old Ghoul", 100, 10)
        spells, uniques, world = ((cls.repo / f).read_text(encoding="utf-8") for f in (nw.SPELLS, nw.UNIQUES, nw.WORLD))
        # the old content: without one spell, one unique and one zone
        cut = spells.index('	<instant group="attack" spellid="201" name="Witchfire Bolt"')
        (cls.repo / nw.SPELLS).write_text(spells[:cut] + spells[spells.index("</instant>", cut) + 11:], encoding="utf-8")
        (cls.repo / nw.UNIQUES).write_text(uniques.replace('name = "Lichfang Staff"', 'name = "Older Staff"', 1), encoding="utf-8")
        old = json.loads(world)
        cls.zone = old["campaign"]["continents"][0]["acts"][0]["zones"].pop(0)
        (cls.repo / nw.WORLD).write_text(json.dumps(old), encoding="utf-8")
        cls.git("init", "-q")
        cls.commit("Start", "2026-12-01")
        cls.monster("Old Ghoul", 1500, 10)
        cls.monster("Ash Warden", 900, 40)
        cls.monster("Cinder Tyrant", 9000, 80, 1)
        for f, text in ((nw.SPELLS, spells), (nw.UNIQUES, uniques), (nw.WORLD, world)):
            (cls.repo / f).write_text(text, encoding="utf-8")
        cls.commit("Monsters of the ash hills (O1999)", "2026-12-20")
        cfg = ForgeConfig(repo_dir=str(cls.repo))
        cfg.backups_dir = lambda: Path(cls.dir.name) / "backups"  # type: ignore[method-assign]
        cls.store = nw.NewsStore(cfg, ConfigsStore(cfg, JobManager()))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.dir.cleanup()

    @classmethod
    def monster(cls, name: str, health: int, level: int, boss: int = 0) -> None:
        p = cls.repo / nw.MONSTERS / "chaos" / (name.lower().replace(" ", "_") + ".xml")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(MONSTER.format(n=name, h=health, l=level, b=boss), encoding="utf-8")

    @classmethod
    def git(cls, *args: str, day: str = "2026-12-01") -> None:
        env = {**os.environ, "GIT_AUTHOR_DATE": day + "T12:00:00", "GIT_COMMITTER_DATE": day + "T12:00:00"}
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false", *args], cwd=cls.repo, check=True, env=env)

    @classmethod
    def commit(cls, text: str, day: str) -> None:
        cls.git("add", "-A", day=day)
        cls.git("commit", "-qm", text, day=day)

    def note(self, **more: object) -> dict:
        n = self.store.draft({"since": "2026-12-09", "id": "2026-12-21"})["note"]
        return {**n, "title": {"pt": "As colinas de cinza", "en": "The ash hills"}, "intro": [{"pt": "Chegou conteúdo.", "en": "New content is here."}], **more}

    def test_every_note_we_have(self) -> None:
        notes = self.store.overview()["notes"]
        self.assertGreater(len(notes), 10)
        for n in notes:
            self.assertEqual(n["why"], "", n["name"])
            clean = self.store._clean(n)
            for tail, la in ((".md", "en"), (".pt-br.md", "pt")):
                text = (self.repo / nw.NOTES / (n["name"] + tail)).read_text(encoding="utf-8")
                self.assertEqual(nw.parse(nw.render(clean, la)), nw.parse(text), n["name"])
            with self.assertRaisesRegex(PlanError, "Nada mudou|Título|trocamos"):  # an old title is longer than the game shows, old notes have old words
                self.store.diff({"note": n, "was": n["name"]})

    def test_the_draft_names_what_is_new(self) -> None:
        d = self.store.draft({"since": "2026-12-09", "id": "2026-12-21"})
        self.assertTrue(d["whole"])
        self.assertEqual({(f["kind"], f["en"]) for f in d["facts"]}, {("spell", "Witchfire Bolt"), ("unique", "Lichfang Staff"), ("gone", ""), ("monster", "Ash Warden"), ("boss", "Cinder Tyrant"), ("health", "Old Ghoul"), ("zone", "Burning Brenmoor")} - {("gone", "")})
        self.assertEqual([c["text"] for c in d["changes"]], ["Monsters of the ash hills"])
        note = self.store._clean(self.note())
        pt, en = nw.render(note, "pt"), nw.render(note, "en")
        for part in ("Brenmoor em chamas (nível 1 a 5).", "**Um chefe novo.** Cinder Tyrant (nível 80).", "**Uma magia nova (Mystic).** Witchfire Bolt (nível 20).", "**Mais vida.** Old Ghoul (de 100 para 1.500)."):
            self.assertIn(part, pt)
        for part in ("Burning Brenmoor (level 1 to 5).", "**A new monster.** Ash Warden (level 40).", "**More health.** Old Ghoul (100 to 1,500)."):
            self.assertIn(part, en)
        self.assertEqual(self.store.draft({"since": "2026-12-20", "id": "2026-12-21"})["facts"], [])
        self.assertFalse(self.store.draft({"since": "2020-01-01", "id": "2026-12-21"})["whole"])

    def test_a_long_list_fits_the_game(self) -> None:
        facts = [{"kind": "monster", "pt": f"Guardião das Brasas {i}", "en": f"Ember Warden {i}", "level": 100 + i} for i in range(200)]
        items = self.store._bullets(facts)[0]["items"]
        self.assertGreater(len(items), 5)
        self.assertTrue(all(len((x[la]["lead"] + x[la]["text"]).encode()) < nw.TEXT for x in items for la in nw.LANGS))
        self.assertEqual(sum(x["pt"]["text"].count("Guardião") for x in items), 200)

    def test_refused(self) -> None:
        def item(pt: str, en: str) -> list:
            return [{"kind": "new", "items": [{"level": 1, "pt": {"lead": "", "text": pt}, "en": {"lead": "", "text": en}}]}]
        for more, why in (({"title": {"pt": "", "en": "A"}}, "título em português"), ({"title": {"pt": "Igual", "en": "Igual"}}, "mesmo nas duas"), ({"sections": item("A masmorra abriu.", "The dungeon is open.")}, "palavra que trocamos"), ({"title": {"pt": "ç" * 41, "en": "A"}}, "82 de 80"), ({"sections": []}, "pelo menos um"),
                          ({"sections": item("Texto.", "")}, "inglês"), ({"sections": item("x" * 901, "Text.")}, "901 de 899"), ({"sections": item("Um \u2014 dois.", "One.")}, "travessão"), ({"id": "../../x"}, "data"), ({"id": "2026-13-40"}, "data"),
                          ({"head": ["Kind: news\n# x"]}, "cabeçalho"), ({"intro": [{"pt": "## Novidades", "en": "Words."}]}, "comece com uma palavra"), ({"intro": [{"pt": "<!-- a", "en": "b"}]}, "comentário"), ({"id": "2026-11-29", "draft": False}, "Já existe")):
            with self.assertRaisesRegex(PlanError, why):
                self.store.diff({"note": self.note(**more), "was": ""})
        warn = self.store.play({"note": self.note(sections=item("Veja loot.lua agora.", "See loot.lua now.")), "was": ""})["warnings"]
        self.assertEqual(self.store.play({"note": self.note(sections=item("Fenda das Brasas abriu.", "Embergut Rift is open.")), "was": ""})["problems"], [])
        self.assertEqual(len(warn), 2)

    def test_a_draft_is_published(self) -> None:
        folder, before = self.repo / nw.NOTES, {p.name: p.read_bytes() for p in (self.repo / nw.NOTES).iterdir()}
        body = {"note": self.note(), "was": ""}
        first = self.store.save({**body, "sha": self.store.diff(body)["sha"]})
        self.assertTrue((folder / "_2026-12-21.md").is_file())
        body = {"note": self.note(draft=False), "was": "_2026-12-21"}
        second = self.store.save({**body, "sha": self.store.diff(body)["sha"]})
        try:
            self.assertFalse((folder / "_2026-12-21.md").exists() or (folder / "_2026-12-21.pt-br.md").exists())
            self.assertTrue((folder / "2026-12-21.pt-br.md").is_file())
            lua = testskip.which("luajit", "lua5.3", part="the patch notes in the game")
            if lua:
                shutil.copytree(REPO_DIR / "server/data/lib", self.repo / "server/data/lib", dirs_exist_ok=True)
                shutil.copytree(REPO_DIR / "server/data/scripts", self.repo / "server/data/scripts", dirs_exist_ok=True)
                for f in ("server/tests/patchnotes_test.lua", "server/tests/patchnotes_discord_test.lua"):
                    r = subprocess.run([lua, f[7:]], cwd=self.repo / "server", capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stdout[-300:] + r.stderr[-600:])
            r = subprocess.run([sys.executable, "-I", nw.CHANGELOG], cwd=self.repo, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("As colinas de cinza", (self.repo / nw.OUT).read_text(encoding="utf-8"))
        finally:
            self.store.restore(second["undo_entry"])
            self.store.restore(first["undo_entry"])
        self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, before)


if __name__ == "__main__":
    unittest.main()
