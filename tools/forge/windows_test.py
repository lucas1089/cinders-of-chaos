#!/usr/bin/env python3
"""python3 -I tools/forge/windows_test.py : the client windows of the Forge (O1164): every .otui of the overlay is read, a change moves only its own
line, for the computer and for the phone, and taking it back gives the file byte for byte; texts go with their pt-BR; refusals; save and undo on a
copy; the layout (static/window_layout.js) in node: every window gets finite places and the leaderboard stands where the game's client put it."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(FORGE_DIR.parent / "ci"))
import page_run  # noqa: E402
import testskip  # noqa: E402
import forge  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.file_plan import PlanError  # noqa: E402
from core.texts_store import TextsStore  # noqa: E402
from core.windows_store import PT, WindowsStore, parse, words_of  # noqa: E402

BOARD = "client/overlay/modules/game_leaderboard/leaderboard.otui"


class WindowsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        server, app = forge.create_server(port=0, config_path=Path(cls.tmp.name) / "config.json")
        server.server_close()
        cls.s: WindowsStore = app.plans["windows"]
        cls.o = cls.s.overview()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def one(self, file: str, top: int, at: list, key: str, value: object, phone: bool = False) -> dict:
        return {"file": file, "top": top, "at": at, "key": key, "value": value, "phone": phone}

    def test_list(self) -> None:
        self.assertGreater(sum(w["window"] for w in self.o["windows"]), 100)
        self.assertGreater(len(self.o["fonts"]), 10)
        self.assertEqual(self.s.plan({"edits": []})["files"], {})
        for bad in ("../../../docs/x.png", "data/images/nope.png", "modules/game_leaderboard/leaderboard.otui", "/etc/passwd"):
            self.assertIsNone(self.s.picture(bad), bad)
        self.assertGreater(self.s._users()["Search"], 1)
        self.assertIsNotNone(self.s.picture("data/images/chaos/kit/close.png"))

    def test_every_file_there_and_back(self) -> None:
        """a margin and a size of the first, the middle and the last widget of every block"""
        seen = 0
        for p in sorted((REPO / "client/overlay").rglob("*.otui")):
            rel, text = p.relative_to(REPO).as_posix(), p.read_text(encoding="utf-8")
            for top, block in enumerate(parse(text)):
                ways: list = []

                def walk(n, at: list) -> None:  # noqa: ANN001
                    ways.append(at)
                    for i, c in enumerate(n.children):
                        walk(c, at + [i])
                walk(block, [])
                for at in (ways[0], ways[len(ways) // 2], ways[-1])[:1 if seen % 3 else 3]:
                    for key, phone in (("margin-left", False), ("height", True)):
                        node = self.s._find(parse(text), top, at)
                        lines = text.split("\n")
                        self.s._put(lines, node, key, "7", phone)
                        after = "\n".join(lines)
                        new = self.s._find(parse(after), top, at)
                        got = next((s[1] for s in new.states if s[0] == "mobile"), {}) if phone else new.props
                        self.assertEqual(got.get(key, ("",))[0], "7", (rel, top, at, key))
                        self.assertLessEqual(abs(len(lines) - text.count("\n") - 1), 3)
                        had = (next((s[1] for s in node.states if s[0] == "mobile"), {}) if phone else node.props).get(key)
                        self.s._put(lines, new, key, had[0] if had else None, phone)
                        self.assertEqual("\n".join(lines), text, (rel, top, at, key, phone))
                seen += 1
        self.assertGreater(seen, 400)

    def test_change(self) -> None:
        top = next(w["top"] for w in self.o["windows"] if w["file"] == BOARD and w["window"])
        now = self.s.play({"file": BOARD, "top": top})["now"]["desktop"]
        at = next(c["at"] for c in now["children"] if c["words"].get("text", {}).get("pt") == "Atualizar")
        edits = [self.one(BOARD, top, at, "width", "140"), self.one(BOARD, top, at, "width", "150", True), self.one(BOARD, top, at, "color", "#ff0000"),
                 self.one(BOARD, top, at, "text", {"en": "Refresh the board now", "pt": "Atualizar o quadro agora"})]
        d = self.s.play({"file": BOARD, "top": top, "edits": edits})
        self.assertEqual((d["problems"], d["files"]), ([], sorted([BOARD, PT])))
        node = lambda view: next(c for c in d["now"][view]["children"] if c["at"] == at)  # noqa: E731
        self.assertEqual([node(v)["props"]["width"] for v in ("desktop", "phone")], ["140", "150"])
        self.assertEqual(node("phone")["words"]["text"], {"en": "Refresh the board now", "pt": "Atualizar o quadro agora", "code": False, "uses": 0})
        self.assertEqual(node("desktop")["props"]["color"], "#ff0000")
        diff = self.s.diff({"edits": edits})
        minus = [q for q in diff["diff"].splitlines() if q.startswith("-") and not q.startswith("---")]
        self.assertLessEqual(len(minus), 4, diff["diff"])
        labels = [c["label"] for c in self.s.checks({}, self.s.plan({"edits": edits}))]
        for want in ("client/overlay/modules/game_leaderboard/boardpick_test.lua", "tools/ci/check_locales.py", "client/tools/check_mobile_layout.py"):
            self.assertIn(want, labels)
        for c in labels:
            self.assertTrue((REPO / c).is_file(), c)

    def test_words(self) -> None:
        self.assertEqual(words_of("tr('It\\'s \\\\ here')"), "It's \\ here")
        self.assertEqual(words_of('tr("a\'b")'), "a'b")
        for bad in ("tr('a'..x)", "x('a')", "tr('a", 'tr("' + "\\a" * 5000):  # the last one never ends its text: answered at once
            self.assertIsNone(words_of(bad), bad[:20])

    def test_refusals(self) -> None:
        ok = self.one(BOARD, 0, [], "height", "20")
        for more in ({"file": "client/overlay/../../CLAUDE.md"}, {"file": "server/x.otui"}, {"top": 9999}, {"top": True}, {"at": [99]}, {"at": "x"}):
            with self.assertRaises(PlanError, msg=str(more)):
                self.s.plan({"edits": [{**ok, **more}]})
        for key, value in (("height", "0"), ("height", "x"), ("height", "5\n  id: a"), ("color", "red;"), ("id", "other"), ("@onClick", "x()"), ("font", "none"), ("size", "10"), ("text", {"en": "Only one", "pt": ""}), ("text", {"en": "漢", "pt": "漢"}), ("text", {"en": "%s a", "pt": "a"})):
            self.assertTrue(self.s.plan({"edits": [{**ok, "key": key, "value": value}]})["problems"], (key, value))

    def test_save_and_undo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            for rel in ("client/overlay/modules/game_leaderboard", "client/overlay/modules/client_chaos_theme", "client/overlay/modules/client_chaos_locale"):
                shutil.copytree(REPO / rel, repo / rel)
            s = WindowsStore(self.s.cfg, self.s.configs, self.s.texts)
            s.repo = repo
            s.cfg = type("Cfg", (), {"backups_dir": lambda self: Path(tmp) / "backups"})()
            was = (repo / BOARD).read_bytes()
            body = {"edits": [self.one(BOARD, 0, [], "height", "23", True)]}
            done = s.save({**body, "sha": s.diff(body)["sha"]})
            self.assertEqual(done["files"], [BOARD])
            self.assertIn(b"height: 23", (repo / BOARD).read_bytes())
            s.restore(done["undo_entry"])
            self.assertEqual((repo / BOARD).read_bytes(), was)
            # O1168: the words saved a moment ago are the ones the next change starts from
            s.texts = TextsStore(ForgeConfig(repo_dir=str(repo)))
            top = next(w["top"] for w in self.o["windows"] if w["file"] == BOARD and w["window"])
            at = next(c["at"] for c in self.s.play({"file": BOARD, "top": top})["now"]["desktop"]["children"] if c["words"].get("text", {}).get("pt") == "Atualizar")
            pt = lambda: (repo / "client/overlay/modules/client_chaos_locale/pt_br.lua").read_text(encoding="utf-8")  # noqa: E731
            first = pt()
            for words in ("Quadro um", "Quadro dois"):
                body = {"edits": [self.one(BOARD, top, at, "text", {"en": "Words of a test", "pt": words})]}
                s.save({**body, "sha": s.diff(body)["sha"]})
                self.assertEqual((pt().count("Words of a test"), words in pt()), (1, True))
            self.assertNotEqual(pt(), first)

    def test_layout(self) -> None:
        node = testskip.which("node", part="the places of the widgets")
        if not node:
            return
        trees = [{"name": w["name"], **self.s.play({"file": w["file"], "top": w["top"]})["now"]} for w in self.o["windows"] if w["window"]]
        script = """
const L = require(process.argv[1]), d = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = [];
const fonts = d.fonts; for (const w of d.trees) for (const [view, [W, H]] of Object.entries(d.sizes)) for (const lang of ['en', 'pt']) {
  const r = L.layout(w[view], { w: W, h: H, fonts, lang }); if (!r.all.every((q) => [q.x, q.y, q.w, q.h].every(Number.isFinite))) throw new Error(w.name);
  L.faults(r, { w: W, h: H, fonts, phone: view === 'phone' });
  if (w.name === 'leaderboardWindow' && view === 'desktop' && lang === 'pt') for (const q of r.root.kids) if (q.text) out.push([q.text, q.x - r.root.x, q.y - r.root.y, q.w, q.h, r.root.h]);
}
const t = (props, more) => ({ props, layout: {}, words: {}, children: [], cls: 'UIWidget', ...more }), one = L.layout(t({ size: '100 50', padding: '5' }, { children: [t({ id: 'a', size: '20 10', 'anchors.left': 'parent.left', 'anchors.top': 'parent.top' }, { id: 'a' }), t({ height: '10', 'anchors.left': 'a.right', 'anchors.right': 'parent.right', 'anchors.top': 'a.top', 'margin-left': '4' }), t({ size: '10 10', 'anchors.centerIn': 'parent' })] }), { w: 200, h: 100, fonts, lang: 'en' });
console.log(JSON.stringify({ out, one: one.root.kids.map((q) => [q.x - one.root.x, q.y - one.root.y, q.w, q.h]) }));
"""
        r = subprocess.run([node, "-e", script, str(FORGE_DIR / "static" / "window_layout.js")], input=json.dumps({"trees": trees, "fonts": self.o["fonts"], "sizes": self.o["sizes"]}), capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        d = json.loads(r.stdout)
        # by hand from the engine's rules: `a.right` is the last pixel of a, 5 + 20 - 1; the right edge the last pixel inside the padding
        self.assertEqual(d["one"], [[5, 5, 20, 10], [28, 5, 67, 10], [45, 20, 10, 10]])
        # measured on a picture of the game's client (UI tour of 2026-12-24): Atualizar 12 px in from the frame, Recordes 612, one size
        place = {q[0]: q[1:] for q in d["out"]}
        self.assertEqual((place["Atualizar"][0], place["Recordes"][0], place["Fechar"][0]), tuple(REAL), place)


REAL = (12, 612, 612)

class PageTest(unittest.TestCase):
    def test_a_field_stays_under_the_hand(self) -> None:
        page_run.run(self, "windows_field")


if __name__ == "__main__":
    unittest.main(verbosity=1)
