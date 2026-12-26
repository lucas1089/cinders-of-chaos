#!/usr/bin/env python3
"""Lua files as forms (O1073): the reader on every file of the repository, changes in place, the trial copy, saving and undo."""
from __future__ import annotations

import os
import random
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
sys.path.insert(0, str(FORGE_DIR))
sys.path.append(str(REPO_DIR / "tools" / "ci"))
import testskip  # noqa: E402

from core import lua_tree as L, undo  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.configs_store import ConfigsStore, compiles, digest, restore  # noqa: E402
from core.jobs import JobManager  # noqa: E402

CONFIGS = sorted((REPO_DIR / "server/data/scripts/chaos").glob("*_config.lua"))
SAMPLE = '''-- head
local C = {}
C.on = true -- the switch
-- how many
-- of them
C.count = 60 * 60
local ORB = 29856
C.orb = ORB
C.tale = "One piece, "
	.. "and one more."
C.rows = {
	{key = "a", n = -1.5, t = T("One", 'Um')}, -- first
	{key = "b", n = 0x10},
	{key = "c", n = 3}
}
C.line = {1, 2, 3}
C["odd key"] = [[long
text]]
C.f = function(x) return {x} end
for i = 1, 3 do C.line[#C.line + 1] = i end
if C.on then C.late = 1 else C.late = 2 end
return C
'''


def shape(root: L.Node, text: str) -> list:
    return [(n.key, L.plain(n, text)) for n in root.items]


class ReaderTests(unittest.TestCase):
    def test_every_script_and_library_is_read(self) -> None:
        for folder in ("server/data/scripts/chaos", "server/data/lib"):
            for path in sorted((REPO_DIR / folder).glob("*.lua")):
                text = path.read_text(encoding="utf-8")
                for n in L.parse(text).walk():
                    self.assertTrue(n.head <= n.start <= n.end <= max(n.stop, n.end), path.name)
                    if n.kind == "str" and text[n.start] in "\"'":
                        self.assertEqual(L.unquote(L.quote(n.value)), n.value, path.name)

    def test_values_comments_and_places(self) -> None:
        r = L.parse(SAMPLE)
        by = {n.key: n for n in r.items}
        self.assertEqual(by["C.on"].comment, "the switch")
        self.assertEqual(by["C.count"].comment, "how many of them")
        self.assertEqual((by["C.count"].kind, by["C.f"].kind), ("sum", "code"))
        self.assertNotIn("C.late", by)
        self.assertEqual(by['C["odd key"]'].value, "long\ntext")
        rows = by["C.rows"].items
        self.assertEqual([q.comment for q in rows], ["first", "", ""])
        self.assertEqual([q.child("n").value for q in rows], ["-1.5", "0x10", "3"])
        self.assertEqual([q.value for q in rows[0].child("t").items], ["One", "Um"])

    def test_broken_text_is_refused(self) -> None:
        for bad in ("return {", "x = = 1", "return {1 2}", "if x then", "local 1", "return 'a", "f() )", "x"):
            with self.assertRaises(L.LuaError, msg=bad):
                L.parse(bad)


class ChangeTests(unittest.TestCase):
    def at(self, *way: str) -> str:
        n = L.parse(SAMPLE)
        for k in way:
            n = next(c for c in n.items if c.key == k)
        return n.at

    def test_only_the_value_changes(self) -> None:
        new = L.change(SAMPLE, [{"at": self.at("C.rows", "1", "n"), "value": "2,25"}, {"at": self.at("C.on"), "value": False}, {"at": self.at("C.count"), "value": "60 * 90"},
                                {"at": self.at("C.rows", "2", "key"), "value": 'é "x"\n\\'}])
        self.assertEqual(new, SAMPLE.replace("-1.5", "2.25").replace("on = true", "on = false").replace("60 * 60", "60 * 90").replace('"b"', '"é \\"x\\"\\n\\\\"'))

    def test_names_and_texts_in_pieces(self) -> None:
        r = L.parse(SAMPLE)
        by = {n.key: n for n in r.items}
        self.assertEqual((by["C.orb"].kind, by["C.orb"].value, by["C.tale"].kind, by["C.tale"].value), ("ref", "ORB", "str", "One piece, and one more."))
        self.assertIn("C.orb = 7\n", L.change(SAMPLE, [{"at": self.at("C.orb"), "value": "7"}]))
        with self.assertRaises(L.LuaError):
            L.change(SAMPLE, [{"at": self.at("C.orb"), "value": "os"}])
        long = "palavras \"e\" mais " * 20
        new = L.change(SAMPLE, [{"at": self.at("C.tale"), "value": long}])
        self.assertEqual({n.key: n for n in L.parse(new).items}["C.tale"].value, long)
        self.assertLess(max(map(len, new.splitlines())), 125)

    def test_wrong_kinds_and_code_are_refused(self) -> None:
        for way, value in ((("C.count",), "os.exit()"), (("C.count",), "1 --"), (("C.count",), "1) + (2"), (("C.rows", "1", "n"), "x"), (("C.rows", "1", "n"), "1, 2"), (("C.on",), "true"),
                           (("C.rows", "1", "key"), 5), (("C.f",), "1"), (("C.rows",), "1")):
            with self.assertRaises(L.LuaError, msg=str(value)):
                L.change(SAMPLE, [{"at": self.at(*way), "value": value}])
        for at in ("99", "", "0/x", "-1", None):
            with self.assertRaises(L.LuaError):
                L.change(SAMPLE, [{"at": at, "value": "1"}])

    def test_rows_are_copied_taken_and_added(self) -> None:
        rows = lambda t: [q["key"] for q in L.plain(next(n for n in L.parse(t).items if n.key == "C.rows"), t)]  # noqa: E731
        for i, k in enumerate("abc", 1):
            at = self.at("C.rows", str(i))
            want = list("abc")
            self.assertEqual(rows(L.change(SAMPLE, [{"at": at, "op": "copy"}])), want[:i] + [k] + want[i:])
            self.assertEqual(rows(L.change(SAMPLE, [{"at": at, "op": "del"}])), want[:i - 1] + want[i:])
        for i in range(4):
            new = L.change(SAMPLE, [{"at": self.at("C.rows"), "op": "add", "index": i, "row": {"key": "z", "n": 1}}])
            self.assertEqual(rows(new), [*"abc"[:i], "z", *"abc"[i:]])
            self.assertEqual(new.count("-- first"), 1)
        deep = L.change(SAMPLE, [{"at": self.at("C.rows"), "op": "add", "row": {"key": "palavra" * 9, "text": "palavra" * 9}}])
        self.assertIn('\n\t{\n\t\tkey = "palavra', deep)
        self.assertIn('"\n\t}\n}', deep)
        line = lambda t: L.plain(next(n for n in L.parse(t).items if n.key == "C.line"), t)  # noqa: E731
        for i in range(1, 4):
            self.assertEqual(line(L.change(SAMPLE, [{"at": self.at("C.line", str(i)), "op": "del"}])), [q for q in (1, 2, 3) if q != i])
            self.assertEqual(len(line(L.change(SAMPLE, [{"at": self.at("C.line", str(i)), "op": "copy"}]))), 4)
        with self.assertRaises(L.LuaError):
            L.change(SAMPLE, [{"at": self.at("C.rows", "1", "key"), "op": "del"}])

    def test_a_change_in_any_config_moves_nothing_else(self) -> None:
        r = random.Random(7)
        shown = 0
        for path in CONFIGS:
            text = path.read_text(encoding="utf-8")
            root = L.parse(text)
            nodes = [n for n in root.walk() if n.kind in ("num", "str", "bool") and text[n.start] != "["]
            for n in r.sample(nodes, min(1, len(nodes))):
                value = "7" if n.kind == "num" else "novo 'x' \"y\"" if n.kind == "str" else not n.value
                new = L.change(text, [{"at": n.at, "value": value}])
                self.assertEqual((new[:n.start], new[len(new) - (len(text) - n.end):]), (text[:n.start], text[n.end:]), path.name)
                self.assertEqual(str(L.find(L.parse(new), n.at).value), str(value), path.name)
            lists = [n for n in root.walk() if n.kind == "table" and n.items and not any(c.keyed for c in n.items)]
            for n in r.sample(lists, min(1, len(lists))):
                i = r.randrange(len(n.items))
                was = L.plain(n, text)
                self.assertEqual(self.after(text, n, i, "copy"), was[:i + 1] + was[i:], f"{path.name} {n.at} {i}")
                self.assertEqual(self.after(text, n, i, "del"), was[:i] + was[i + 1:], f"{path.name} {n.at} {i}")
                shown += 1
        self.assertGreater(shown, 150)

    @staticmethod
    def after(text: str, n: L.Node, i: int, op: str) -> list:
        new = L.change(text, [{"at": n.items[i].at, "op": op}])
        got = L.plain(L.find(L.parse(new), n.at), new)
        return got if isinstance(got, list) else list(got.values())

    def test_fields_with_odd_names_and_several_taken_out(self) -> None:
        for text in ("return {a = 1, b = 2, c = 3, d = 4}", "return {\n\ta = 1,\n\tb = 2,\n\tc = 3,\n\td = 4\n}", "return {\n\ta = 1,\n\tb = 2,\n\tc = 3,\n\td = 4,\n}"):
            for drops in (("d",), ("c", "d"), ("b", "c", "d"), ("a", "d"), ("a", "b"), ("b", "d"), ("a", "b", "c", "d")):
                left = {k: v for k, v in dict(a=1, b=2, c=3, d=4).items() if k not in drops}
                for new in ({}, {"100_rats": 5, "end": 6, "ok": 7}) if left else ({},):
                    got = L.fields(text, "0", new, drops)
                    self.assertEqual(L.plain(L.parse(got).items[0], got) or {}, {**left, **new}, got)

    def test_plain_values_become_lua_and_come_back(self) -> None:
        for v in ({"a": 1, "b b": [1.5, "x\"\\\n", True], "end": [], "long": ["palavra" * 6] * 6}, [], [[{"x": -2}]], "é"):
            text = "return " + L.to_lua(v, 0)
            got = L.plain(L.parse(text).items[0], text)
            self.assertEqual(got, v, text)


class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name).resolve() / "repo"
        data = self.repo / "server/data/scripts/chaos"
        data.mkdir(parents=True)
        (self.repo / "server/tests").mkdir()
        (self.repo / "server/tools").mkdir()
        (data / "demo_config.lua").write_text("return {\n\tcount = 3, -- at most 5\n\tname = \"x\"\n}\n", encoding="utf-8")
        (self.repo / "server/tests/demo_test.lua").write_text('local c = dofile("data/scripts/chaos/demo_config.lua")\nassert(c.count <= 5, "too many")\n', encoding="utf-8")
        (self.repo / "server/tests/old_test.lua").write_text('-- demo_config.lua\nerror("red before")\n', encoding="utf-8")
        (self.repo / "server/tools/demo_model.py").write_text("import sys  # demo_config.lua --check\nopen('server/data/scripts/chaos/demo_config.lua', 'a').write('-- touched')\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        self.cfg = ForgeConfig(repo_dir=str(self.repo))
        self.cfg.backups_dir = lambda: self.repo / "bak"  # type: ignore[method-assign]
        self.jobs = JobManager()
        self.store = ConfigsStore(self.cfg, self.jobs)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_save_undo_and_a_file_that_moved_on(self) -> None:
        path = self.repo / "server/data/scripts/chaos/demo_config.lua"
        old = path.read_bytes()
        t = self.store.tree("demo_config.lua")
        count = t["tree"]["items"][0]["items"][0]
        self.assertEqual((count["k"], count["v"], count["c"], count["line"]), ("count", "3", "at most 5", 2))
        edit = [{"at": count["at"], "value": "4", "lua": "os.exit()"}]
        self.assertIn("+\tcount = 4, -- at most 5", self.store.diff("demo_config.lua", t["sha"], edit)["diff"])
        self.assertEqual(path.read_bytes(), old)
        got = self.store.save("demo_config.lua", t["sha"], edit)
        self.assertEqual(path.read_bytes(), old.replace(b"3", b"4"))
        with self.assertRaises(L.LuaError):
            self.store.save("demo_config.lua", t["sha"], edit)
        self.assertEqual(got["detail"]["sha"], digest(path.read_text(encoding="utf-8")))
        restore(self.cfg, got["undo_entry"])
        self.assertEqual(path.read_bytes(), old)

    def test_new_rows_come_as_values_never_as_lua(self) -> None:
        t = self.store.tree("demo_config.lua")
        with self.assertRaises(L.LuaError):
            self.store.diff("demo_config.lua", t["sha"], [{"at": "0", "op": "add", "row": "os.exit()"}])
        d = self.store.diff("demo_config.lua", t["sha"], [{"at": "0", "op": "add", "value": "os.exit()"}])
        self.assertIn('"os.exit()"', d["diff"])

    def test_names_outside_the_folder_are_refused(self) -> None:
        for bad in ("../../config.lua", "demo.lua", "/etc/passwd", "x_config.lua", ""):
            with self.assertRaises(KeyError):
                self.store.tree(bad)

    @unittest.skipUnless(testskip.which("luajit", "lua5.3", part="the trial in a copy"), "needs Lua")
    def test_a_change_is_tried_in_a_copy(self) -> None:
        path = self.repo / "server/data/scripts/chaos/demo_config.lua"
        old = path.read_bytes()
        t = self.store.tree("demo_config.lua")
        self.assertEqual({c["label"] for c in t["checks"]}, {"server/tests/demo_test.lua", "server/tests/old_test.lua", "server/tools/demo_model.py"})
        at = t["tree"]["items"][0]["items"][0]["at"]
        left = self.repo / "tools/forge/out/trial" / ("a" * 12)
        left.mkdir(parents=True)
        os.utime(left, (1, 1))
        for value, want in (("4", "passed"), ("9", "failed")):
            job = self.store.start_try("demo_config.lua", t["sha"], [{"at": at, "value": value}])
            for _ in range(200):
                got = self.jobs.get(job["id"])
                if got and got["status"] != "running":
                    break
                time.sleep(0.05)
            self.assertEqual(got["status"], want, got)
            rows = {r["label"].split("/")[-1]: r for r in got["result"]["checks"]}
            self.assertEqual(rows["demo_test.lua"]["status"], want)
            self.assertTrue(rows["old_test.lua"]["before"])
        self.assertEqual(path.read_bytes(), old, "the model wrote in the copy only")
        # O1168: a maker that draws pictures writes in the copy too, never through a link
        art = self.repo / "client/overlay/modules/demo/images/a.png"
        art.parent.mkdir(parents=True)
        art.write_bytes(b"by hand")
        draw = {"label": "draw", "kind": "gerado", "cmd": [sys.executable, "-I", "-c", "open('client/overlay/modules/demo/images/a.png', 'wb').write(b'made')"], "cwd": ""}
        self.wait(self.store.try_files({"new.txt": (None, "x")}, [], "t", (draw,)))
        self.assertEqual(art.read_bytes(), b"by hand")
        self.assertEqual(list((self.repo / "tools/forge/out/trial").iterdir()), [])

    def wait(self, job: dict) -> dict:
        for _ in range(400):
            got = self.jobs.get(job["id"])
            if got and got["status"] not in ("queued", "running"):
                return got
            time.sleep(0.05)
        raise AssertionError("the job did not end")

    def test_a_remake_keeps_what_another_tab_saves(self) -> None:
        run = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.repo, check=True, capture_output=True)  # noqa: E731
        for n in ("made.txt", "other.txt"):
            (self.repo / n).write_text("old", encoding="utf-8")
        run("add", "-A")
        run("commit", "-qm", "x")
        history: list = []
        self.store.saves = lambda: list(history)
        other = self.repo / "other.txt"

        def save_in_another_tab() -> None:
            rows = undo.write_files(self.repo, {"other.txt": (b"old", b"mine")}, self.repo / "bak", "s")
            history.append(undo.seal({"kind": "x", "files": rows}))
        tool = {"label": "tool", "kind": "gerado", "cmd": [sys.executable, "-I", "-c", "import time; open('made.txt', 'w').write('new'); time.sleep(1)"], "cwd": ""}
        job = self.store.start_remake((tool,), lambda kind, entry: history.append(entry), "shop", "again")
        time.sleep(0.4)
        save_in_another_tab()
        self.assertEqual(self.wait(job)["result"]["moved"], ["made.txt"])
        undo.put_back(history[-1]["files"], self.repo)
        self.assertEqual((other.read_text(), (self.repo / "made.txt").read_text()), ("mine", "old"))

    def test_a_save_of_several_files_is_whole_or_nothing(self) -> None:
        names = ["a.txt", "b.txt", "c.txt"]
        for n in names[:2]:
            (self.repo / n).write_text("old", encoding="utf-8")
        files = {"a.txt": (b"old", b"new"), "c.txt": (None, b"new"), "b.txt": (b"old", b"new")}
        was, real = lambda: {n: (self.repo / n).read_text() if (self.repo / n).is_file() else None for n in names}, undo.os.replace  # noqa: E731
        before = was()

        def held(a: object, b: object) -> None:
            if str(b).endswith("b.txt"):
                raise PermissionError("in use")
            real(a, b)
        with mock.patch.object(undo.os, "replace", held), mock.patch.object(undo.time, "sleep"), self.assertRaisesRegex(undo.UndoError, "b.txt está em uso.*Nada foi gravado"):
            undo.write_files(self.repo, files, self.repo / "bak", "s")
        self.assertEqual(was(), before)
        self.assertEqual(list(self.repo.glob("*.forge.tmp")), [])
        (self.repo / "b.txt").write_text("another tab", encoding="utf-8")
        with self.assertRaisesRegex(undo.UndoError, "b.txt mudou"):
            undo.write_files(self.repo, files, self.repo / "bak", "s")
        self.assertEqual((self.repo / "a.txt").read_text(), "old")
        (self.repo / "b.txt").write_text("old", encoding="utf-8")
        rows = undo.write_files(self.repo, files, self.repo / "bak", "s")
        self.assertEqual(set(was().values()), {"new"})
        undo.put_back(undo.seal({"files": rows})["files"], self.repo)
        self.assertEqual(was(), before)

    def test_the_compilers_have_the_last_word(self) -> None:
        self.assertEqual(compiles("return 1"), "")
        if testskip.which("luajit", "luac5.3", part="the compiler check"):
            self.assertNotEqual(compiles("return return"), "")


if __name__ == "__main__":
    unittest.main()
