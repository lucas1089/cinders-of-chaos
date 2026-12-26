#!/usr/bin/env python3
"""The Forge's publish panel (O1077) on real git repositories in a temporary folder; GitHub is a fake `gh` in PATH. Nothing leaves the machine."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent / "ci"))
import testskip  # noqa: E402
from core import publish_store as P  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.jobs import JobManager  # noqa: E402

GH = """#!%s
import json, sys, pathlib
box = pathlib.Path(%r)
prs = json.loads(box.read_text()) if box.exists() else []
path, args = sys.argv[2], sys.argv[3:]
kv = dict(a.split("=", 1) for a in args if "=" in a)
if "/check-runs" in path:
    print(json.dumps({"total_count": 2, "check_runs": [{"status": "completed", "conclusion": "failure", "name": "x", "html_url": "u"}, {"status": "in_progress", "conclusion": None, "name": "y", "html_url": "u"}]}))
elif kv:
    prs.insert(0, {"number": len(prs) + 1, "html_url": "https://github.com/o/r/pull/%%d" %% (len(prs) + 1), "title": kv["title"], "state": "open", "draft": True, "merged_at": None, "head": {"sha": "s", "ref": kv["head"]}, "base": kv["base"]})
    box.write_text(json.dumps(prs)); print(json.dumps(prs[0]))
else:
    ref = path.split("head=o:")[1].split("&")[0].replace("%%2F", "/")
    print(json.dumps([p for p in prs if p["head"]["ref"] == ref]))
"""


class Pure(unittest.TestCase):
    def test_words(self):
        for path, area in (("server/data/monster/monsters/chaos/rat.xml", "monsters"), ("server/data/spells/spells_chaos.xml", "spells"), ("server/data/npc/x.xml", "npcs"),
                           ("server/data/scripts/chaos/mainquest_config.lua", "quests"), ("server/data/items/chaos_items.xml", "items"), ("server/data/scripts/chaos/rift_config.lua", "configs"),
                           ("client/overlay/modules/game_codex/codex_data.lua", "generated"), ("client/overlay/modules/game_shop/shop.lua", "client"), ("docs/FORGE.md", "docs"), ("x", "other")):
            self.assertEqual(P.area_of(path), area, path)
        self.assertEqual(P.slug_of("git@github.com:o-1/r.x.git"), "o-1/r.x")
        self.assertEqual(P.slug_of("https://github.com/o/r"), "o/r")
        self.assertIsNone(P.slug_of("https://example.org/o/r"))
        self.assertEqual(P.branch_name("Forge: Monstros é Ação!", 5), "forge/forge-monstros-e-acao-5")
        self.assertEqual([(f["path"], f["kind"], f["old"]) for f in P.parse_status(" M a b.txt\0?? é.lua\0R  new\0old\0 D gone\0UU c\0")],
                         [("a b.txt", "changed", ""), ("c", "conflict", ""), ("gone", "removed", ""), ("new", "changed", "old"), ("é.lua", "new", "")])

    def test_every_generator_is_in_the_repository(self):
        for d, s, outs in P.GENERATORS:
            text = (HERE.parent.parent / d / s).read_text(encoding="utf-8")
            for o in outs:  # its files are written by it: an output it no longer names would stay out of the pull request
                self.assertTrue((HERE.parent.parent / o).is_file(), o)
                self.assertIn(Path(o).name, text, s)


class Publish(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.hub, self.repo = self.tmp / "hub.git", self.tmp / "repo"
        bare = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env = {**bare, "GIT_CONFIG_GLOBAL": str(self.tmp / "gitconfig"), "GIT_CONFIG_SYSTEM": os.devnull}
        (self.tmp / "gitconfig").write_text(f'[user]\nname = T\nemail = t@example.org\n[init]\ndefaultBranch = main\n[url "{self.hub.as_posix()}"]\ninsteadOf = https://github.com/o/r.git\n')
        self.enterContext(mock.patch.dict(os.environ, env, clear=True)) if hasattr(self, "enterContext") else self._patch(env)
        self.sh("git", "init", "-q", "--bare", str(self.hub), cwd=self.tmp)
        self.sh("git", "init", "-q", str(self.repo), cwd=self.tmp)
        self.sh("git", "remote", "add", "origin", "https://github.com/o/r.git")
        self.put("server/data/monster/a.xml", "<a/>")
        self.put("server/data/npc/n.xml", "<n/>")
        self.sh("git", "add", "-A")
        self.sh("git", "commit", "-qm", "one")
        self.sh("git", "push", "-q", "-u", "origin", "main")
        self.checks = [{"key": "check_names", "label": "names", "cmd": [sys.executable, "-c", "print('fine')"], "cwd": str(self.repo)},
                       {"key": "tune_monsters", "label": "monsters", "cmd": [sys.executable, "-c", "import sys, pathlib; sys.exit('bad' in pathlib.Path('server/data/monster/a.xml').read_text())"], "cwd": str(self.repo)}]
        p = mock.patch.object(P, "build_check_specs", lambda cfg, target: self.checks)
        p.start()
        self.addCleanup(p.stop)
        self.s = P.PublishStore(ForgeConfig(repo_dir=str(self.repo)), JobManager())
        self.gh_on = False
        real = shutil.which
        w = mock.patch.object(P.shutil, "which", lambda n: (str(self.tmp / "gh") if self.gh_on else None) if n == "gh" else real(n))
        w.start()
        self.addCleanup(w.stop)

    def _patch(self, env):
        p = mock.patch.dict(os.environ, env, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def sh(self, *cmd, cwd=None):
        return subprocess.run(cmd, cwd=cwd or self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def put(self, name, text):
        (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / name).write_text(text)

    def wait(self, job):
        for _ in range(600):
            j = self.s.jobs.get(job["id"])
            if j["status"] not in ("running", "pending"):
                return j
            time.sleep(0.05)
        self.fail("the job did not end")

    def fake_gh(self):
        (self.tmp / "gh").write_text(GH % (sys.executable, str(self.tmp / "prs.json")))
        (self.tmp / "gh").chmod(0o755)
        self.gh_on = True

    def test_state_and_diff(self):
        self.put("server/data/monster/a.xml", "<a b='1'/>")
        self.put("server/data/npc/new.xml", "<m/>\n")
        self.put("tools/key.pem", "x")
        self.put("server/x.lua", "k = 'ghp_" + "a" * 36 + "'")
        st = self.s.state()
        got = {f["path"]: f for f in st["files"]}
        self.assertTrue(st["on_main"] and st["slug"] == "o/r" and not st["gh"])
        self.assertEqual(got["server/data/npc/new.xml"]["kind"], "new")
        self.assertTrue(got["tools/key.pem"]["stop"] and got["server/x.lua"]["stop"])
        self.assertNotIn("key.pem", json.dumps(st["suggest"]))
        self.assertIn("+<m/>", self.s.diff("server/data/npc/new.xml")["diff"])
        self.assertIn("-<a/>", self.s.diff("server/data/monster/a.xml")["diff"])
        self.assertEqual(self.s.diff("tools/key.pem")["diff"], "")
        for bad in ("../x", "server/data/npc/n.xml"):
            with self.assertRaises(P.PublishError):
                self.s.diff(bad)
        with self.assertRaises(P.PublishError):
            self.s.publish("title", files=["tools/key.pem"])

    @unittest.skipUnless(testskip.have(os.name != "nt", "POSIX", "the publish run, its fake gh is a script"), "the fake gh is a script")
    def test_publish_opens_one_pr_a_branch(self):
        self.fake_gh()
        self.put("server/data/monster/a.xml", "<a b='1'/>")
        (self.repo / "server/data/npc/n.xml").unlink()
        self.put("docs/later.md", "x")
        self.put("staged.txt", "x")
        self.sh("git", "add", "staged.txt")
        j = self.wait(self.s.publish("Monstro mais forte", "porque sim", ["server/data/monster/a.xml", "server/data/npc/n.xml"]))
        self.assertEqual((j["status"], j["result"]["number"]), ("passed", 1), j)
        br = j["result"]["branch"]
        self.assertTrue(br.startswith("forge/monstro-mais-forte-"))
        self.assertEqual(self.sh("git", "show", "--name-status", "--format=%s%n%b", f"origin/{br}").split("\n"), ["Monstro mais forte", "porque sim", "", "", "M\tserver/data/monster/a.xml", "D\tserver/data/npc/n.xml"])
        self.assertEqual(self.sh("git", "rev-parse", "main"), self.sh("git", "rev-parse", "origin/main"), "the main branch never moves")
        self.assertEqual({f["path"] for f in self.s.files()}, {"docs/later.md", "staged.txt"})
        self.assertEqual(self.s.pr()["pr"]["checks"], {"total": 2, "running": 1, "bad": [{"name": "x", "url": "u"}]})
        j = self.wait(self.s.publish("Mais um", "", ["docs/later.md"]))
        self.assertEqual((j["result"]["number"], j["result"]["branch"]), (1, br), "an open one takes the new commit")
        prs = json.loads((self.tmp / "prs.json").read_text())
        prs[0].update(state="closed", merged_at="now")
        (self.tmp / "prs.json").write_text(json.dumps(prs))
        j = self.wait(self.s.publish("Outro", "", ["staged.txt"]))
        self.assertEqual(j["result"]["number"], 2)
        self.assertNotEqual(j["result"]["branch"], br, "a merged one is over")

    LINES = "".join(f"<l{i}/>\n" for i in range(9))
    F = "server/data/monster/a.xml"

    def squashed(self, br, more=None):
        """the owner merges the pull request on GitHub with "Squash and merge"; `more`: a file the main branch gets besides"""
        o = self.tmp / f"merge-{br.split('/')[-1]}"
        self.sh("git", "clone", "-q", "https://github.com/o/r.git", str(o), cwd=self.tmp)
        self.sh("git", "merge", "-q", "--squash", f"origin/{br}", cwd=o)
        if more:
            (o / more[0]).write_text(more[1])
        self.sh("git", "add", "-A", cwd=o)
        self.sh("git", "commit", "-qm", "one of theirs (#1)", cwd=o)
        self.sh("git", "push", "-q", "origin", "HEAD:main", cwd=o)
        prs = json.loads((self.tmp / "prs.json").read_text())
        prs[0].update(state="closed", merged_at="now", merge_commit_sha=self.sh("git", "rev-parse", "HEAD", cwd=o))
        (self.tmp / "prs.json").write_text(json.dumps(prs))

    def first_merged(self, more=None):
        self.fake_gh()
        self.put(self.F, self.LINES.replace("<l4/>", "<hp v='120'/>"))
        br = self.wait(self.s.publish("PR um", "", [self.F]))["result"]["branch"]
        self.squashed(br, more)
        return br

    def fits(self, br, commits):
        self.sh("git", "fetch", "-q", "origin")
        self.assertEqual(self.sh("git", "log", "--format=%s", f"origin/main..origin/{br}").split("\n"), commits)
        self.assertEqual(subprocess.run(["git", "merge-tree", "--write-tree", "origin/main", f"origin/{br}"], cwd=self.repo, capture_output=True).returncode, 0, "it merges")

    @unittest.skipUnless(testskip.have(os.name != "nt", "POSIX", "the publish run, its fake gh is a script"), "the fake gh is a script")
    def test_after_a_squash_merge_the_next_one_starts_from_the_main_branch(self):
        self.first_merged(("server/data/npc/n.xml", "<theirs/>"))
        self.put(self.F, self.LINES.replace("<l4/>", "<hp v='130'/>"))
        self.put("docs/later.md", "mine")
        self.put("staged.txt", "mine too")
        self.sh("git", "add", "staged.txt")
        j = self.wait(self.s.publish("PR dois", "", [self.F]))
        self.assertEqual((j["status"], j["result"]["number"]), ("passed", 2), j)
        self.fits(j["result"]["branch"], ["PR dois"])
        self.assertIn("130", (self.repo / self.F).read_text())
        self.assertEqual(((self.repo / "docs/later.md").read_text(), (self.repo / "staged.txt").read_text()), ("mine", "mine too"))
        self.assertEqual({f["path"] for f in self.s.files()}, {"docs/later.md", "staged.txt"})
        self.assertEqual(self.sh("git", "stash", "list"), "")
        self.assertEqual(self.wait(self.s.update())["status"], "passed")

    @unittest.skipUnless(testskip.have(os.name != "nt", "POSIX", "the publish run, its fake gh is a script"), "the fake gh is a script")
    def test_after_a_squash_merge_nothing_moves_when_it_does_not_fit(self):
        br = self.first_merged((self.F, self.LINES.replace("<l4/>", "<hp v='99'/>")))
        self.put(self.F, self.LINES.replace("<l4/>", "<hp v='130'/>"))
        self.put("docs/later.md", "mine")
        head = self.sh("git", "rev-parse", "HEAD")
        j = self.wait(self.s.publish("PR dois", "", ["docs/later.md"]))
        self.assertIn("Publique-o primeiro", j["output"], "the file left out changed on the main branch too")
        j = self.wait(self.s.publish("PR dois", "", [self.F, "docs/later.md"]))
        self.assertEqual(j["status"], "failed")
        self.assertIn("mesmas linhas", j["output"])
        self.assertEqual((self.sh("git", "branch", "--show-current"), self.sh("git", "rev-parse", "HEAD")), (br, head))
        self.assertEqual({f["path"]: f["kind"] for f in self.s.files()}, {self.F: "changed", "docs/later.md": "new"})
        self.assertIn("130", (self.repo / self.F).read_text())
        self.assertEqual(self.sh("git", "ls-remote", "--heads", "origin").count("\n"), 1, "nothing was sent")

    @unittest.skipUnless(testskip.have(os.name != "nt", "POSIX", "the publish run, its fake gh is a script"), "the fake gh is a script")
    def test_update_after_a_squash_merge_keeps_a_commit_made_since(self):
        self.first_merged()
        self.put(self.F, self.LINES.replace("<l4/>", "<hp v='130'/>"))
        self.assertEqual(self.wait(self.s.publish("Guardado", "", [self.F], send=False))["status"], "passed")
        j = self.wait(self.s.update())
        self.assertEqual(j["status"], "passed", j)
        self.assertEqual(self.sh("git", "log", "--format=%s", "origin/main..HEAD"), "Guardado")
        j = self.wait(self.s.publish("Enviar", files=[]))
        self.assertEqual(j["result"]["number"], 2, j)
        self.fits(j["result"]["branch"], ["Guardado"])
        self.squashed(j["result"]["branch"])
        self.assertEqual(self.wait(self.s.update())["status"], "passed")
        self.assertEqual(self.sh("git", "branch", "--show-current"), "main")

    def test_a_red_check_sends_nothing(self):
        self.put("server/data/monster/a.xml", "<bad/>")
        j = self.wait(self.s.publish("titulo"))
        self.assertEqual(j["status"], "failed")
        self.assertEqual((self.sh("git", "branch", "--show-current"), self.sh("git", "rev-list", "--count", "HEAD")), ("main", "1"))
        self.assertEqual(self.s.files()[0]["path"], "server/data/monster/a.xml")

    def meanwhile(self, job, name, text):
        """saves a file while the job runs, once its slow step has started"""
        for _ in range(400):
            if (self.tmp / "started").exists():
                self.put(name, text)
                (self.tmp / "go").touch()
                return self.wait(job)
            time.sleep(0.02)
        self.fail("the slow step did not start")

    def slow(self, then=""):
        return f"import pathlib, time\npathlib.Path({str(self.tmp / 'started')!r}).touch()\nwhile not pathlib.Path({str(self.tmp / 'go')!r}).exists(): time.sleep(0.02)\n{then}\n"

    def test_a_file_saved_meanwhile_stays_out(self):
        self.put("tools/gen.py", self.slow("pathlib.Path('docs/made.md').write_text('new')"))
        self.put("docs/made.md", "old")
        self.sh("git", "add", "-A")
        self.sh("git", "commit", "-qm", "gen")
        self.put(self.F, "<a b='1'/>")
        with mock.patch.object(P, "GENERATORS", [(".", "tools/gen.py", ("docs/made.md",))]):
            j = self.meanwhile(self.s.publish("So o monstro", files=[self.F], send=False), "server/data/npc/n.xml", "<n half='written'/>")
        self.assertEqual(j["status"], "passed", j)
        self.assertEqual(self.sh("git", "show", "--name-only", "--format=", "HEAD").split(), ["docs/made.md", self.F])
        self.assertEqual([f["path"] for f in self.s.files()], ["server/data/npc/n.xml"])

    def test_a_chosen_file_changed_after_its_check_stops(self):
        self.checks.append({"key": "slow", "group": "monsters", "label": "slow", "cmd": [sys.executable, "-c", self.slow()], "cwd": str(self.repo)})
        self.put(self.F, "<a b='1'/>")
        j = self.meanwhile(self.s.publish("Monstro", files=[self.F], send=False, generate=False), self.F, "<a b='2'/>")
        self.assertEqual(j["status"], "failed", j)
        self.assertIn("a.xml mudou durante a publicação", j["output"])
        self.assertEqual(self.sh("git", "log", "--format=%s"), "one")

    def test_a_deleted_file_after_a_failed_commit(self):
        gone = self.repo / "server/data/npc/n.xml"
        gone.unlink()
        self.sh("git", "config", "commit.gpgsign", "true")  # any refusal of git commit
        self.sh("git", "config", "gpg.program", "false")
        self.assertEqual(self.wait(self.s.publish("Tira o NPC", send=False, generate=False))["status"], "failed")
        self.assertEqual(self.sh("git", "diff", "--cached", "--name-only"), "")
        self.sh("git", "config", "commit.gpgsign", "false")
        self.sh("git", "rm", "-q", "--cached", "server/data/npc/n.xml")  # left staged by an older version
        j = self.wait(self.s.publish("Tira o NPC", send=False, generate=False))
        self.assertEqual(j["status"], "passed", j)
        self.assertEqual(self.sh("git", "show", "--name-status", "--format=", "HEAD"), "D\tserver/data/npc/n.xml")

    def test_without_gh_a_filled_link(self):
        self.put("server/data/npc/n.xml", "<n b='1'/>")
        j = self.wait(self.s.publish("Fala nova", "a & b"))
        self.assertEqual(j["status"], "passed", j)
        self.assertTrue(j["result"]["url"].startswith("https://github.com/o/r/compare/main...forge/fala-nova-"), j["result"]["url"])
        self.assertIn("body=a+%26+b", j["result"]["url"])

    def test_local_only_and_refusals(self):
        with self.assertRaises(P.PublishError):
            self.s.publish("nada mudou")
        self.put("server/data/npc/n.xml", "<n b='1'/>")
        for t in ("", "ab", "x" * 121):
            with self.assertRaises(P.PublishError):
                self.s.publish(t)
        with self.assertRaises(P.PublishError):
            self.s.publish("titulo", files=["server/data/monster/a.xml"])
        j = self.wait(self.s.publish("Guardar", send=False))
        self.assertEqual(j["status"], "passed")
        self.assertEqual(self.sh("git", "ls-remote", "--heads", "origin").count("\n"), 0, "nothing was sent")
        self.assertEqual(self.s.state()["unsent"], 1)
        self.assertEqual(self.wait(self.s.publish("Enviar agora", files=[]))["status"], "passed", "commits kept before are sent")

    def other(self, text):
        o = self.tmp / "other"
        self.sh("git", "clone", "-q", "https://github.com/o/r.git", str(o), cwd=self.tmp)
        (o / "server/data/npc/n.xml").write_text(text)
        self.sh("git", "commit", "-qam", "theirs", cwd=o)
        self.sh("git", "push", "-q", "origin", "HEAD:main", cwd=o)

    def test_update(self):
        self.other("<theirs/>")
        self.put("server/data/monster/a.xml", "<mine/>")
        self.assertEqual(self.wait(self.s.update())["status"], "passed")
        self.assertEqual((self.repo / "server/data/npc/n.xml").read_text(), "<theirs/>")
        self.assertEqual((self.repo / "server/data/monster/a.xml").read_text(), "<mine/>")

    def test_update_that_does_not_fit_changes_nothing(self):
        self.other("<theirs/>")
        self.put("server/data/npc/n.xml", "<mine/>")
        self.assertIn("Publique-o primeiro", self.wait(self.s.update())["output"])
        self.wait(self.s.publish("minha", send=False))
        j = self.wait(self.s.update())
        self.assertIn("mesmas linhas", j["output"])
        self.assertEqual((self.repo / "server/data/npc/n.xml").read_text(), "<mine/>")
        self.assertEqual(self.s.files(), [])


if __name__ == "__main__":
    unittest.main()
