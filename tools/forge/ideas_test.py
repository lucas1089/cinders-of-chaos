#!/usr/bin/env python3
"""python3 -I tools/forge/ideas_test.py : the board of tasks and ideas (O1162): the list the server prints for the admin app (feedback_format.py and
feedback_discord.py run for real on made-up reports) is read whole, pasting again adds nothing and keeps the owner's words, what the server closed moves,
the tool of a card is found by the names of the game in its text, refusals, the file. No luajit needed."""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(REPO_DIR / "server" / "deploy" / "discord_bot"))
import page_run  # noqa: E402
import bot_core  # noqa: E402
import suggest_core  # noqa: E402
from core.ideas_store import IdeasError, IdeasStore, read_list  # noqa: E402

NAMES = [("Demon", "monster", "monsters", "demon"), ("Demon Helmet", "item", "items", "2493"), ("sword", "item", "items", "2376"), ("Velkara, the Hollow", "monster", "monsters", "velkara"), ("Minas Rachadas", "zone", "campaign", "minas_rachadas"), ("Ashen Bolt", "spell", "spells", "12")]
NOW = 1_798_000_000


def tool(name: str, *args: str, stdin: str = "") -> str:
    return subprocess.run([sys.executable, "-I", str(REPO_DIR / "server" / "tools" / name), *args], input=stdin.encode(), capture_output=True, check=True).stdout.decode("utf-8")


class IdeasTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.s = IdeasStore(self.root, lambda: NAMES, lambda: ["items", "editor", "campaign"])
        bugs = bot_core.Store(str(self.root / "bugs.sqlite3"), clock=lambda: NOW)
        for title, status in (("Demon Helmet some do depot", "aberto"), ("Outro", "nao_e_bug")):
            bugs.db.execute("INSERT INTO bugs(title, summary, severity, status, report_count, created_at, updated_at) VALUES(?, 'resumo do bug', 'alto', ?, 2, ?, ?)", (title, status, NOW, NOW))
        bugs.db.commit()
        bugs.close()
        ideas = suggest_core.SuggestionStore(str(self.root / "ideas.sqlite3"), clock=lambda: NOW)
        for n, status in ((1, "nova"), (2, "aceita")):
            ideas.set_status(ideas.add({"title": f"Ideia {n}", "summary": "mais caçadas"}, 70 + n, 9, "https://x.example"), status)
        ideas.close()

    def tearDown(self) -> None:
        self.dir.cleanup()

    def text(self, *more: str) -> str:
        """what the admin app copies: its opening sentence, then the blocks"""
        extra = self.root / "extra.txt"
        extra.write_text(tool("feedback_discord.py", "list", str(self.root / "bugs.sqlite3"), "--days", "30", "--now", str(NOW), *more) + tool("feedback_discord.py", "ideas", str(self.root / "ideas.sqlite3"), "--days", "30", "--now", str(NOW), *more), encoding="utf-8")
        rows = "\n".join(["\t".join(("12", str(NOW), "[map] Fiquei preso num buraco perto das Minas Rachadas", "1010", "990", "7", "Level 120, Mystic", "open", "", "")), "\t".join(("13", str(NOW), "[suggestion] Uma loja melhor", "0", "0", "7", "", "open", "", ""))])
        return "Relatos de bugs e sugestões dos jogadores (5, mais novos primeiro).\n\n" + tool("feedback_format.py", "--extra", str(extra), stdin=rows + "\n")

    def test_the_real_list(self) -> None:
        rows = read_list(self.text("--all"))
        self.assertEqual([r["ref"] for r in rows], [12, 13, 900000001, 900000002, 800000002, 800000001])
        self.assertEqual([r["kind"] for r in rows], ["map", "idea", "bug", "bug", "idea", "idea"])
        self.assertEqual((rows[0]["at"], rows[2]["at"], rows[0]["who"]), ([1010, 990, 7], None, "lvl 120 Mystic"))
        d = self.s.paste(self.text())
        self.assertEqual(d["told"], {"new": 5, "moved": 0, "read": 5})
        by = {c["ref"]: c for c in d["cards"]}
        self.assertEqual((by[900000001]["title"], by[900000001]["text"]), ("Demon Helmet some do depot", "resumo do bug"))
        self.assertEqual({r: c["col"] for r, c in by.items()}, {12: "new", 13: "new", 900000001: "new", 800000001: "new", 800000002: "todo"}, "an accepted suggestion is to do")
        self.assertNotIn("x.example", self.s.path.read_text(encoding="utf-8"))

    def test_again_and_closed(self) -> None:
        d = self.s.paste(self.text())
        mine = next(c["id"] for c in d["cards"] if c["ref"] == 900000001)
        self.s.set({"id": mine, "title": "Capacete some", "note": "ver o depot", "col": "doing"})
        db = sqlite3.connect(self.root / "bugs.sqlite3")
        db.execute("UPDATE bugs SET status = 'corrigido'")
        db.commit()
        db.close()
        d = self.s.paste(self.text("--all"))
        c = next(q for q in d["cards"] if q["id"] == mine)
        self.assertEqual((d["told"]["new"], d["told"]["moved"], c["col"], c["title"], c["note"]), (0, 1, "done", "Capacete some", "ver o depot"))

    def test_tools(self) -> None:
        def of(text: str, kind: str = "bug", at: object = None) -> list:
            return [(t["tab"], t["at"]) for t in self.s.tools(text, kind, at, self.s._known())]
        self.assertEqual(of("O Demon Helmet some do depot")[0], ("items", "2493"), "the longest name wins")
        self.assertIn(("monsters", "velkara"), of("A luta da velkara, the hollow trava"))
        self.assertEqual(of("A sword cai demais")[0], ("items", ""), "a common word is no name: the tab only")
        self.assertIn(("editor", "1010,990,7"), of("Fiquei preso", "map", [1010, 990, 7]))
        self.assertIn(("texts", ""), of("Frase errada", "typo"))
        self.assertEqual(of("Oi"), [])

    def test_the_names_of_the_game(self) -> None:
        """the real names, as the Forge gives them to the board"""
        import forge
        server, app = forge.create_server(port=0, config_path=self.root / "config.json")
        server.server_close()
        names = app._game_names()
        self.assertEqual({tab for _, _, tab, _ in names}, {"items", "monsters", "npcs", "links", "campaign", "spells", "quests"})
        self.assertEqual({kind for n, kind, _, _ in names if n in ("O Coro de Ossos", "Demon", "Minas Rachadas")}, {"tale", "monster", "zone"})
        self.assertEqual(app.ideas.tools("A luta do Vharzul trava", "bug", None, app.ideas._known())[0]["name"], "Vharzul", "a boss by its short name")
        self.assertTrue({"ideas", "editor", "feats"} <= set(app.ideas.tabs()))

    def test_own_cards_and_refusals(self) -> None:
        d = self.s.add({"title": "Mais gelo", "text": "a <b>", "tab": "items"})
        i = d["cards"][0]["id"]
        self.assertEqual(d["cards"][0]["tools"][0]["tab"], "items")
        self.assertEqual(self.s.set({"id": i, "tab": ""})["cards"][0]["tool"], None)
        for bad in ({"title": ""}, {"title": "x" * 121}, {"title": "a", "col": "z"}, {"title": "a", "tab": "zz"}, {}):
            with self.assertRaises(IdeasError, msg=str(bad)):
                self.s.add(bad)
        for fn, body in ((self.s.set, {"id": 99}), (self.s.remove, {"id": 99}), (self.s.paste, "nada aqui")):
            with self.assertRaises(IdeasError):
                fn(body)
        self.assertEqual(self.s.remove({"id": i})["cards"], [])
        self.assertEqual(json.loads(self.s.path.read_text(encoding="utf-8"))["next"], 2, "a number is not given again")
        self.s.path.write_text("{", encoding="utf-8")
        with self.assertRaises(IdeasError):
            self.s.overview()


class PageTest(unittest.TestCase):
    def test_typing_survives_an_answer(self) -> None:
        page_run.run(self, "ideas_typing")


if __name__ == "__main__":
    unittest.main(verbosity=1)
