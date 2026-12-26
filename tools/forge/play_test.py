#!/usr/bin/env python3
"""The Forge's play test (O1076): the copy's plan and config, the cut of the map, the helper's rules and glue on a fake game. No server is started."""
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent / "ci"))
import testskip  # noqa: E402
from core import play_store as P  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.otbm_edit import OtbmDoc  # noqa: E402

CONFIG = "".join(f"{k} = {v}\n" for k, v in (
    ("ip", '"play.example.org" -- live'), ("bindOnlyGlobalAddress", "false"), ("loginProtocolPort", "7171"), ("gameProtocolPort", "7172"), ("statusProtocolPort", "7171"),
    ("mysqlHost", 'os.getenv("X") or "h"'), ("mysqlUser", '"u"'), ("mysqlPass", '"p"'), ("mysqlDatabase", '"d"'), ("mysqlPort", "3306"), ("mysqlSock", '"/s"'), ("maxPlayers", "400")))

GLUE = r"""
json = {encode = function(t) local o = {} for k, v in pairs(t) do o[#o + 1] = k .. "=" .. tostring(v) end table.sort(o) return table.concat(o, " ") end, decode = function(s) return assert((loadstring or load)("return " .. s))() end}
local files, out = {}, {}
local realOpen, realRemove = io.open, os.remove
io.open = function(n, m)
  if m == "a" then return {write = function(_, a) out[#out + 1] = a end, close = function() end} end
  if not files[n] then return nil end
  return {read = function() return files[n] end, close = function() end}
end
os.remove = function(n) local had = files[n] ~= nil files[n] = nil return had end
local P = {}; P.__index = P
function Position(x, y, z) return setmetatable({x = x, y = y, z = z}, P) end
function P:sendMagicEffect() end
function P:getNextPosition(_, n) self.y = self.y + n end
CONST_ME_TELEPORT, TILESTATE_BLOCKSOLID, TILESTATE_FLOORCHANGE, TILESTATE_TELEPORT = 1, 2, 4, 8
RELOAD_TYPE_MONSTERS, RELOAD_TYPE_NPCS, RELOAD_TYPE_ITEMS, RELOAD_TYPE_SPELLS = 1, 2, 3, 4
local world = function(x, y, z) return z == 7 and x >= 100 and x < 200 and y >= 100 and y < 200 end
function Tile(p) if not world(p.x, p.y, p.z) then return nil end
  return {getGround = function() return true end, hasFlag = function(_, f) return f == 2 and p.x == 150 and p.y == 150 end, getCreatureCount = function() return 0 end} end
local me, made, reloaded, events, removed = nil, {}, {}, {}, 0
function Player(k) if me and (k == me.name or k == me.id) then return me end end
function Monster(id) return made[id] and {remove = function() made[id] = nil removed = removed + 1 end} end
function MonsterType(n) return n ~= "Nobody" end
function Npc(n) return n == "Iselde" and {getPosition = function() return Position(120, 120, 7) end} or nil end
Game = {createMonster = function(n) local id = #made + 1 made[id] = n return {getId = function() return id end} end, reload = function(k) reloaded[#reloaded + 1] = k end, loadMap = function(f) loaded = f return true end}
local login
function CreatureEvent() return setmetatable({}, {__newindex = function(t, k, f) rawset(t, k, f) login = f end, __index = {register = function() end}}) end
function GlobalEvent() return {interval = function() end, register = function() end} end
function addEvent(f) events[#events + 1] = f end
local realDofile = dofile
dofile = function(p) return realDofile((p:gsub("^data/", HERE .. "/playtest/"))) end
dofile(HERE .. "/playtest/forge_play.lua")
local function send(...) files["data/forge_play.in"] = table.concat({...}, "\n") ForgePlay.tick() end
local function last() for i = #out, 1, -1 do if out[i] ~= "\n" then return out[i] end end end
local n = 0
local function check(c, what) n = n + 1 if not c then error(what .. " | " .. tostring(last()), 2) end end
send('{id = "1", ["do"] = "go", x = 150, y = 150, z = 7}')
check(last():find("waiting=true") and #ForgePlay.waiting == 1, "a request waits for the character")
me = {name = "Forja Teste", id = 9, getId = function() return 9 end, getName = function() return "Forja Teste" end, getPosition = function(s) return Position(s.at.x, s.at.y, s.at.z) end, at = {x = 110, y = 110, z = 7}, teleportTo = function(s, p) s.at = p end, getDirection = function() return 2 end}
login(me) ForgePlay.tick()
check(#ForgePlay.waiting == 1, "not before the login has settled")
events[1]() ForgePlay.tick()
check(#ForgePlay.waiting == 0 and me.at.x == 149 and me.at.y == 149, "a blocked square: the nearest free one")
send('{id = "2", ["do"] = "monster", name = "Rat", count = 3}')
check(#made == 3 and last():find("ok=true"), "monsters in front")
send('{id = "3", ["do"] = "monster", name = "Nobody"}') check(last():find("ok=false"), "an unknown monster")
send('{id = "4", ["do"] = "clear"}') check(removed == 3, "clear takes only what it made")
send('{id = "5", ["do"] = "npc", name = "Iselde"}') check(me.at.y == 121, "beside the NPC")
send('{id = "6", ["do"] = "empty", x = 90, y = 90, z = 7, w = 30, h = 30}') check(last():find("ok=false"), "taken land")
send('{id = "7", ["do"] = "empty", x = 900, y = 90, z = 7, w = 30, h = 30}') check(last():find("ok=true"), "free land")
send('{id = "8", ["do"] = "map", file = "forge_area_3.otbm"}') check(loaded == "data/world/forge_area_3.otbm", "the piece of map")
for _, bad in ipairs({'{["do"] = "map", file = "../x.otbm"}', '{["do"] = "map", file = "world.otbm"}', '{["do"] = "shell"}', '{["do"] = "go", x = 1, y = 2}', '{["do"] = "class", vocation = 1, level = 9999}', '{["do"] = "item", item = 5}', '{["do"] = "monster", name = "a\\nb"}', '{["do"] = "monster", name = "Rat", count = 500}', '{["do"] = "reload", what = "all"}', 'nonsense('}) do
  send(bad) check(last():find("ok=false"), "refused: " .. bad)
end
send('{id = "9", ["do"] = "reload", what = "monsters"}') check(reloaded[1] == 1, "reload")
io.open, os.remove = realOpen, realRemove
print(n)
"""


class Play(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def test_config_is_this_computer_only(self):
        got = P.set_config(CONFIG)
        for want in ('ip = "127.0.0.1"\n', "bindOnlyGlobalAddress = true\n", "mysqlPort = 3317\n", 'mysqlPass = ""\n', "maxPlayers = 400\n"):
            self.assertIn(want, got)
        self.assertNotIn("getenv", got)
        self.assertEqual(P.set_config(got), got)
        with self.assertRaises(P.PlayError):
            P.set_config("ip = 1\n")

    def test_cut_moves_the_square(self):
        doc = OtbmDoc()
        doc.set((100, 100, 7), [1, 55, [4526, {"i": 1387, "to": [104, 100, 8]}, {"i": 1209, "dr": 3}]])
        doc.set((104, 100, 8), [0, 0, [4526, {"i": 1387, "to": [900, 900, 7]}]])
        doc.set((140, 100, 7), [0, 0, [4526]])
        people = [{"x": 100, "y": 100, "z": 7, "r": 3, "m": [["Rat", 1, 0, 60, 0, 2], ["Iselde", 0, 0, 60, 1, 2], ["Bear", 60, 0, 60, 0, 2]]}]
        raw, who, n = P.cut_map(doc, people, 100, 100, 8, (2000, 3000))
        new = OtbmDoc(raw)
        self.assertEqual(n, 2)
        self.assertEqual(new.get((2008, 3008, 7)), [1, 0, [4526, {"i": 1387, "to": [2012, 3008, 8]}, 1209]] if isinstance(new.get((2008, 3008, 7))[2][2], int)
                         else [1, 0, [4526, {"i": 1387, "to": [2012, 3008, 8]}, {"i": 1209}]])
        self.assertEqual(new.get((2012, 3008, 8))[2][1]["to"], [900, 900, 7])
        self.assertEqual(who, [{"name": "Rat", "x": 2009, "y": 3008, "z": 7, "every": 60}])
        self.assertEqual(P.cut_map(doc, [], 500, 500, 8, (0, 0))[2], 0)

    def repo(self):
        """a small repository with the real installer's copy rules"""
        r = self.tmp / "repo"
        for name, text in {"server/data/scripts/chaos/a_config.lua": "return 1", "server/data/monster/monsters/chaos/x.xml": "<m/>", "server/data/lib/chaos_x.lua": "x = 1",
                           "server/data/items/x.csv": "a", "server/tools/other.py": "1", "server/sql/chaos.sql": ""}.items():
            (r / name).parent.mkdir(parents=True, exist_ok=True)
            (r / name).write_text(text)
        shutil.copyfile(HERE.parent.parent / "server/tools/install_all.py", r / "server/tools/install_all.py")
        s = P.PlayStore(ForgeConfig(repo_dir=str(r)), JobManager(), root=self.tmp / "play")
        for rel, path in s._direct().items():
            (s.server / "data" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, s.server / "data" / rel)
        (s.server / "data/lib/chaos_x.lua").write_text("x = 2 -- a step wrote it")
        s._record(s._snapshot())
        s._remember(made="now")
        return r, s

    def test_plan(self):
        r, s = self.repo()
        self.assertEqual(s.plan()["mode"], "none")
        (r / "server/data/monster/monsters/chaos/x.xml").write_text("<m a='1'/>")
        (r / "server/data/scripts/chaos/new_core.lua").write_text("return 2")
        self.assertEqual(s.plan(), {"mode": "quick", "files": ["monster/monsters/chaos/x.xml", "scripts/chaos/new_core.lua"]})
        (r / "server/data/lib/chaos_x.lua").write_text("x = 3")
        self.assertEqual(s.plan()["mode"], "full", "a step of the install rewrites this file")
        s._record(s._snapshot())
        (r / "server/data/monster/monsters/chaos/y.xml").write_text("<m/>")
        self.assertEqual(s.plan()["mode"], "full", "a new monster needs its registration")
        s._record(s._snapshot())
        (r / "server/data/items/x.csv").write_text("longer")
        self.assertEqual(s.plan()["mode"], "full")
        s._record(s._snapshot())
        (r / "server/data/scripts/chaos/new_core.lua").unlink()
        self.assertEqual(s.plan()["mode"], "full", "a file that went away")

    def test_a_file_saved_while_the_copy_is_made(self):
        r, s = self.repo()
        cfg, there = r / "server/data/scripts/chaos/a_config.lua", s.server / "data/scripts/chaos/a_config.lua"
        home = self.tmp / "game"
        (home / "server").mkdir(parents=True)
        (home / "server/engine").write_text("x")
        s.home, s.engine, s.tool = lambda: home, lambda server: home / "server/engine", lambda n, h=None: Path("mariadb")
        s.stop = s._make = s._finish = s._db_up = s._db_fill = s._hero = lambda *a, **k: None
        s.ours, s.ask = lambda: True, lambda rows, *a: []
        (s.server / "config.lua").write_text("")

        def install(rec, cmd, cwd, timeout):
            there.write_bytes(cfg.read_bytes())  # its first step
            cfg.write_text("return 22 -- saved while the later steps ran")
            return 0, ""
        s.jobs.run_command = install
        rec = SimpleNamespace(cancel_requested=False, progress=0, output="")
        s._bring_up(rec, True)
        self.assertEqual(s.plan(), {"mode": "quick", "files": ["scripts/chaos/a_config.lua"]})
        real = P.shutil.copyfile

        def copy(a, b):  # the quick copy has the same moment
            real(a, b)
            cfg.write_text("return 333")
        with mock.patch.object(P.shutil, "copyfile", copy):
            s._bring_up(rec, False)
        self.assertEqual(s.plan()["mode"], "quick")
        s._bring_up(rec, False)
        self.assertEqual((there.read_text(), s.plan()["mode"]), ("return 333", "none"))

    def test_no_game_folder_and_bad_requests(self):
        s = P.PlayStore(ForgeConfig(), JobManager(), root=self.tmp / "play")
        self.assertIn("game_dir", s.state()["reason"])
        with self.assertRaises(P.PlayError):
            s.go([], None, None)
        for bad in (None, [], [{"do": "map"}], [{"do": "x"}], ["go"], [{"do": "go"}] * 31):
            with self.assertRaises(P.PlayError):
                s.do(bad)

    def test_ask_pairs_the_answers(self):
        s = P.PlayStore(ForgeConfig(), JobManager(), root=self.tmp / "play")
        data = s.server / "data"
        data.mkdir(parents=True)

        def game():
            box = data / "forge_play.in"
            while not box.exists():
                pass
            rows = [json.loads(q) for q in box.read_text().splitlines()]
            box.unlink()
            with open(data / "forge_play.out", "a") as f:
                for q in reversed(rows):
                    f.write(json.dumps({"id": q["id"], "ok": True, "text": q["do"]}) + "\n")

        t = threading.Thread(target=game, daemon=True)
        t.start()
        self.assertEqual([a["text"] for a in s.ask([{"do": "info"}, {"do": "heal"}])], ["info", "heal"])
        self.assertEqual(s.ask([{"do": "info"}], wait=0.3)[0]["ok"], False)

    def test_lay_map_takes_the_next_free_land(self):
        s = P.PlayStore(ForgeConfig(), JobManager(), root=self.tmp / "play")
        (s.server / "data/world").mkdir(parents=True)
        doc, asked = OtbmDoc(), []
        doc.set((50, 60, 7), [0, 0, [4526]])

        def ask(rows, wait=6):
            asked.extend(rows)
            return [{"ok": q["do"] != "empty" or q["x"] > 1000, "text": ""} for q in rows]

        s.ask = ask
        ed = types.SimpleNamespace(lock=threading.RLock(), _need=lambda: doc, spawns=[{"x": 50, "y": 60, "z": 7, "r": 1, "m": [["Rat", 0, 0, 60, 0, 2]]}])
        wants = s.lay_map(ed, 50, 60, 7, 8)
        self.assertEqual(wants, [{"do": "spawns", "list": [{"name": "Rat", "x": 2008, "y": 1008, "z": 7, "every": 60}]}, {"do": "go", "x": 2008, "y": 1008, "z": 7}])
        self.assertTrue((s.server / "data/world/forge_area_1.otbm").is_file())
        with self.assertRaises(P.PlayError):
            s.lay_map(ed, 900, 900, 7, 8)

    def test_helper(self):
        ran = 0
        for lua in ("luajit", "lua5.3"):
            if not testskip.which(lua, part="the helper on a fake game"):
                continue
            f = self.tmp / "glue.lua"
            f.write_text(f'HERE = "{HERE.as_posix()}"\n' + GLUE)
            r = subprocess.run([lua, str(f)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertGreater(int(r.stdout.split()[-1]), 18)
            ran += 1
        self.assertGreater(ran, 0, "no Lua interpreter")


if __name__ == "__main__":
    unittest.main()
