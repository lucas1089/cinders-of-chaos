#!/usr/bin/env python3
"""The Forge keeps itself and the game's files up to date (O1184): small packages, a fake `gh`, real git repositories in a temporary folder
and a Forge that restarts itself. Nothing leaves the machine."""
import hashlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent / "ci"))
import testskip  # noqa: E402
from core import sync_store as S  # noqa: E402
from core.config import ForgeConfig, load_config, validate_config_update  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.publish_store import PublishStore  # noqa: E402

MAPS, SERVER = (n for n, _ in S.WANT)
# answers `gh api PATH`: the list of releases, one asset as JSON, or its bytes from a Range on; box/cut stops a download halfway once
GH = """#!%s
import json, pathlib, re, sys
box = pathlib.Path(%r)
args = sys.argv[2:]
path = args[-1]
heads = [a for a in args if ":" in a and not a.startswith("repos/")]
with (box / "log").open("a") as fh: fh.write(" ".join(args) + "\\n")
if "/releases?" in path: print((box / "releases.json").read_text()); sys.exit()
name = {str(a["id"]): a["name"] for r in json.loads((box / "releases.json").read_text()) for a in r["assets"]}[path.rsplit("/", 1)[1]]
if not any("octet-stream" in h for h in heads): print("{}"); sys.exit()
data = (box / name).read_bytes()
for h in heads:
    m = re.match(r"Range: bytes=(\\d+)-", h)
    if m: data = data[int(m[1]):]
cut = box / "cut"
if cut.exists():
    cut.unlink(); sys.stdout.buffer.write(data[:len(data) // 2]); sys.stderr.write("connection reset"); sys.exit(1)
sys.stdout.buffer.write(data)
"""


def pack(members):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, data in members.items():
            z.writestr(n, data)
    return b.getvalue()


def packages(mark="1", **server):
    dat = S.DAT_SIGNATURE + b"dat" + mark.encode()
    maps = pack({"M/data/1098/Tibia.dat": dat, "M/data/1098/Tibia.spr": b"spr" * 4000, "M/data/1098/Tibia.otfi": "x", "M/luajit/luajit.exe": "lua", "M/README.txt": "no", "M/../evil.txt": "no"})
    inside = {"S/server/config.lua": "rateLoot = 1", "S/server/data/items/items.otb": "otb", "S/server/data/items/items.xml": f"<items {mark}/>", "S/server/data/monster/monsters.xml": "<m/>",
              "S/server/data/world/w.otbm": "map", "S/server/data/../../out.txt": "no", "S/server/ChaosServer.exe": "no", "S/mariadb/bin/x.exe": "no"}
    inside.update(server.get("more", {}))
    for n in server.get("less", ()):
        inside.pop(n)
    return {MAPS: maps, SERVER: pack(inside)}


@unittest.skipUnless(shutil.which("git") or testskip.missing("git"), "git")
class Sync(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.box, tools = self.dir / "box", self.dir / "bin"
        self.box.mkdir(), tools.mkdir()
        if os.name == "nt":
            self.skipTest("the fake gh is a script")
        gh = tools / "gh"
        gh.write_text(GH % (sys.executable, str(self.box)))
        gh.chmod(0o755)
        p = mock.patch.dict(os.environ, {"PATH": f"{tools}{os.pathsep}{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                                         **{f"GIT_{w}_{k}": v for w in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "t"), ("EMAIL", "t@example.org"))}})
        p.start()
        self.addCleanup(p.stop)
        self.origin, self.other, self.repo = self.dir / "o" / "r.git", self.dir / "other", self.dir / "repo"
        self.git(self.dir, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git(self.dir, "clone", "-q", str(self.origin), str(self.other))
        self.commit("one", {"a.txt": "1", "b.txt": "1"})
        self.git(self.dir, "clone", "-q", str(self.origin), str(self.repo))
        self.cfg, self.jobs, self.used = ForgeConfig(repo_dir=str(self.repo)), JobManager(), []
        self.pub = PublishStore(self.cfg, self.jobs)
        self.pub.slug = lambda: "o/r"
        self.root = self.dir / "files"
        self.s = S.SyncStore(self.cfg, self.jobs, self.pub, self.use, root=self.root)

    def git(self, at, *args):
        return subprocess.run(["git", *args], cwd=str(at), check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, text, files):
        for n, data in files.items():
            (self.other / n).write_text(data)
        self.git(self.other, "add", "-A")
        self.git(self.other, "commit", "-qm", text)
        self.git(self.other, "push", "-q", "origin", "HEAD:main")

    def use(self, base, pair):
        self.used.append((base, pair))
        self.cfg.base_dir, self.cfg.pair_dir = base, pair

    def release(self, *numbers, files=None, bad=""):
        files = files or packages(str(numbers[-1]))
        for n, data in files.items():
            (self.box / n).write_bytes(data)
        rows = [{"tag_name": f"winpkg-{k}", "published_at": "2026-12-26T18:00:00Z", "assets": [
            {"id": k * 10 + i, "name": n, "size": len(d), "digest": "sha256:" + ("0" * 64 if n == bad else hashlib.sha256(d).hexdigest()), "browser_download_url": f"https://example.org/{n}"} for i, (n, d) in enumerate(files.items())]} for k in numbers]
        (self.box / "releases.json").write_text(json.dumps(rows + [{"tag_name": "adminapp-900", "assets": []}]))

    def run_job(self, what):
        job = self.s.run(what)
        for _ in range(600):
            j = self.jobs.get(job["id"])
            if j["status"] != "running" and not self.s.work.locked():
                return j
            time.sleep(0.02)
        self.fail("the job never ended")

    def test_the_newest_whole_package(self):
        a = lambda *names: [{"id": 1, "name": n, "size": 2} for n in names]
        rows = [{"tag_name": "winpkg-9", "assets": a(MAPS, SERVER)}, {"tag_name": "winpkg-12", "assets": a(MAPS)}, {"tag_name": "winpkg-11", "draft": True, "assets": a(MAPS, SERVER)},
                {"tag_name": "winpkg-10", "assets": a(SERVER, MAPS, "other.zip")}, {"tag_name": "clienttest-99", "assets": a(MAPS, SERVER)}, "x"]
        self.assertEqual(S.newest(rows)["n"], 10)
        self.assertEqual([q["name"] for q in S.newest(rows)["assets"]], [MAPS, SERVER])
        self.assertIsNone(S.newest({"message": "Not Found"}))

    def test_only_the_named_files_come_out(self):
        self.assertEqual(S.places(MAPS, ["M/data/1098/Tibia.spr", "M/data/1098/creatures.xml", "M/../data/1098/Tibia.dat", "M/luajit/lua51.dll", "M/luajit/x/y"]), {"M/data/1098/Tibia.spr": "pair/Tibia.spr", "M/luajit/lua51.dll": "luajit/lua51.dll"})
        self.assertEqual(S.places(SERVER, ["S/server/data/a/b.lua", "S/server/data/../x", "S/server/data/C:/x", "S/server/data\\x", "S/server/config.lua", "S/server/key.pem", "S/server/data/a/"]), {"S/server/data/a/b.lua": "server/data/a/b.lua", "S/server/config.lua": "server/config.lua"})

    def test_first_files_then_newer_ones(self):
        self.release(7)
        st = self.s.state()
        self.assertEqual((st["files"]["new"]["n"], st["files"]["ready"], st["files"]["have"], st["errors"]), (7, False, 0, []))
        j = self.run_job("files")
        self.assertEqual((j["status"], j["result"]), ("passed", {"files": True}), j["output"])
        d = self.root / "v7"
        self.assertEqual(self.used, [(str(d / "server" / "data"), str(d / "pair"))])
        got = sorted(p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file())
        self.assertEqual(got, ["files.json", "luajit/luajit.exe", "pair/Tibia.dat", "pair/Tibia.otfi", "pair/Tibia.spr", "server/config.lua", "server/data/items/items.otb", "server/data/items/items.xml", "server/data/monster/monsters.xml", "server/data/world/w.otbm"])
        self.assertEqual([p.name for p in self.root.iterdir()], ["v7"])
        st = self.s.state()
        self.assertEqual((st["files"]["have"], st["files"]["new"], st["files"]["ready"], st["files"]["back"]), (7, None, True, False))
        self.assertIn("já são os do pacote 7", self.run_job("files")["output"])
        self.release(7, 8)
        self.assertEqual(self.run_job("files")["status"], "passed")
        self.assertEqual([p.name for p in self.root.iterdir()], ["v8"])
        self.assertIn("8", (self.root / "v8" / "server" / "data" / "items" / "items.xml").read_text())

    def test_own_folders_come_back(self):
        own = self.dir / "own"
        own.mkdir()
        self.cfg.base_dir = self.cfg.pair_dir = str(own)
        self.release(7)
        self.assertTrue(self.s.state()["files"]["own"])
        self.run_job("files")
        self.assertTrue(self.s.state()["files"]["back"])
        self.assertFalse(self.s.back()["files"]["back"])
        self.assertEqual(self.used[-1], (str(own), str(own)))
        with self.assertRaises(S.SyncError):
            self.s.back()
        self.assertEqual(self.run_job("files")["status"], "passed")  # and once more: the folder of the first time is still there

    def test_a_line_that_drops_goes_on(self):
        self.release(7)
        (self.box / "cut").write_text("")
        self.assertEqual(self.run_job("files")["status"], "passed")
        half = len((self.box / MAPS).read_bytes()) // 2
        self.assertIn(f"Range: bytes={half}-", (self.box / "log").read_text())

    def test_what_is_wrong_never_gets_in_use(self):
        self.release(6)
        self.run_job("files")
        for files, bad, word in ((None, SERVER, "chegou com defeito"), (packages("7", less=["S/server/data/items/items.otb"]), "", "items.otb"), (packages("7", less=["S/server/data/world/w.otbm"]), "", "sem o mapa"),
                                 ({**packages("7"), MAPS: pack({"M/data/1098/Tibia.dat": b"abcd", "M/data/1098/Tibia.spr": "s"})}, "", "10.98"), ({**packages("7"), SERVER: b"no zip"}, "", "com defeito")):
            shutil.rmtree(self.root / ".new", True)
            for z in self.root.glob("*.zip*"):
                z.unlink()
            self.release(7, files=files, bad=bad)
            j = self.run_job("files")
            self.assertEqual(j["status"], "failed", word)
            self.assertIn(word, j["output"])
            self.assertEqual(len(self.used), 1)
            self.assertFalse((self.root / "v7").exists() or (self.root / ".new").exists())
            self.assertTrue((self.root / "v6" / "pair" / "Tibia.dat").is_file())

    def test_no_room_on_the_disk(self):
        self.release(7)
        with mock.patch.object(S.shutil, "disk_usage", lambda _p: mock.Mock(free=1000)):
            self.assertIn("Falta espaço", self.run_job("files")["output"])

    def test_without_gh_the_public_addresses(self):
        self.release(7)
        asked = []

        def get(url, have=0, timeout=30):
            asked.append(url)
            if "/releases?" in url:
                return io.BytesIO((self.box / "releases.json").read_bytes())
            r = io.BytesIO((self.box / url.rsplit("/", 1)[1]).read_bytes()[have:])
            r.status = 206 if have else 200
            return r

        with mock.patch.object(self.pub, "gh", lambda *_a: None), mock.patch.object(self.s, "_get", get):
            self.assertEqual(self.run_job("files")["status"], "passed")
        self.assertTrue(all(u.startswith("https://") for u in asked))
        with mock.patch.object(self.pub, "gh", lambda *_a: None), mock.patch.object(self.s, "_get", side_effect=urllib.error.URLError("no line")):
            st = self.s.state(fresh=True)
        self.assertIn("Não consegui ver os pacotes", st["errors"][0])
        self.assertEqual(st["files"]["have"], 7)

    def test_the_project_moves_forward(self):
        self.release(7)
        self.assertEqual(self.s.state()["forge"]["behind"], 0)
        self.commit("two words", {"a.txt": "2"})
        st = self.s.state(fresh=True)["forge"]
        self.assertEqual((st["behind"], st["news"], st["on_main"]), (1, ["two words"], True))
        (self.repo / "b.txt").write_text("mine")
        j = self.run_job("all")
        self.assertEqual((j["status"], j["result"]), ("passed", {"files": True, "restart": True}), j["output"])
        self.assertEqual(((self.repo / "a.txt").read_text(), (self.repo / "b.txt").read_text()), ("2", "mine"))
        self.assertEqual(self.run_job("code")["result"], {"restart": False})

    def test_at_the_start(self):
        said = []
        self.assertFalse(self.s.at_start(said.append))
        self.commit("two", {"a.txt": "2"})
        self.cfg.auto_update = False
        self.assertFalse(self.s.at_start(said.append))
        self.cfg.auto_update = True
        self.git(self.repo, "switch", "-qc", "forge/x")
        self.assertFalse(self.s.at_start(said.append), "a branch of the owner waits for a click")
        self.git(self.repo, "switch", "-q", "main")
        (self.repo / "a.txt").write_text("mine")
        self.assertFalse(self.s.at_start(said.append))
        self.assertIn("Sem atualizar agora", said[-1])
        self.assertEqual((self.repo / "a.txt").read_text(), "mine")
        (self.repo / "a.txt").write_text("1")
        self.assertTrue(self.s.at_start(said.append))
        self.assertEqual((self.repo / "a.txt").read_text(), "2")
        shutil.rmtree(self.origin)
        self.assertFalse(self.s.at_start(said.append), "no line: the Forge opens all the same")

    def test_one_at_a_time(self):
        self.release(7)
        with self.assertRaises(S.SyncError):
            self.s.run("rm")
        self.s.work.acquire()
        self.assertIn("ainda está parando", self.jobs.get(self.s.run("files")["id"])["output"] or self._late())
        self.s.work.release()

    def _late(self):
        time.sleep(0.3)
        return self.jobs.list()[0]["output"]

    def test_the_setting(self):
        self.assertTrue(load_config(self.dir / "none.json").auto_update)
        (self.dir / "f.json").write_text('{"auto_update": false}')
        cfg = load_config(self.dir / "f.json")
        self.assertFalse(cfg.auto_update)
        self.assertFalse(validate_config_update({"lang": "en"}, cfg).auto_update)
        self.assertTrue(validate_config_update({"auto_update": True, "pair_dir": "/etc"}, cfg).auto_update)
        self.assertEqual(validate_config_update({"pair_dir": "/etc"}, cfg).pair_dir, "")


class Restart(unittest.TestCase):
    def test_the_forge_comes_back_on_the_same_port(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "forge.json").write_text("{}")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        p = subprocess.Popen([sys.executable, "-I", str(HERE / "forge.py"), "--port", str(port), "--no-open", "--no-update", "--config", str(d / "forge.json")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (p.kill(), p.wait()))
        url = f"http://127.0.0.1:{port}"

        def boot(other=""):
            for _ in range(300):
                try:
                    b = json.loads(urllib.request.urlopen(f"{url}/api/sync/boot", timeout=5).read())["boot"]
                    if b != other:
                        return b
                except OSError:
                    pass
                time.sleep(0.1)
            self.fail("no Forge")

        first = boot()
        page = urllib.request.urlopen(f"{url}/", timeout=20).read().decode()
        self.assertIn("/static/sync.js", page)
        r = urllib.request.Request(f"{url}/api/sync/restart", data=b"{}", headers={"Content-Type": "application/json"})
        self.assertEqual(json.loads(urllib.request.urlopen(r, timeout=20).read())["boot"], first)
        self.assertNotEqual(boot(first), first)


if __name__ == "__main__":
    unittest.main()
