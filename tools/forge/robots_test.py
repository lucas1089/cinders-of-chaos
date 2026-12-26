#!/usr/bin/env python3
"""Robots of the Forge (O1148): the way finding and the counters in Lua, the whole helper on a small fake game, the numbers of the balance models,
the order the server gets and the report. python3 -I tools/forge/robots_test.py"""
import json
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[0] / "ci")]
import testskip  # noqa: E402
from core import bots_store as R  # noqa: E402
from core.config import ForgeConfig  # noqa: E402
from core.jobs import JobManager  # noqa: E402
from core.otbm_edit import OtbmDoc  # noqa: E402
from core.play_store import PlayError, PlayStore  # noqa: E402

CORE = r"""
dofile(HERE .. "/playtest/forge_bots_core.lua")
local B, n = ForgeBotsCore, 0
local function check(c, what) n = n + 1 if not c then error(what, 2) end end
for _, p in ipairs({{0, 0, 0}, {65535, 65535, 15}, {50176, 36864, 7}}) do
  local q = B.at(B.key(p[1], p[2], p[3])) check(q.x == p[1] and q.y == p[2] and q.z == p[3], "key")
end
-- two rooms of floor 7 with a wall between, a stair of the first to floor 6, a ladder of floor 6 into the second
local map = {}
local function room(x1, y1, x2, y2, z) for x = x1, x2 do for y = y1, y2 do map[B.key(x, y, z)] = true end end end
room(1, 1, 5, 5, 7) room(9, 1, 12, 5, 7) room(1, 1, 12, 5, 6)
map[B.key(5, 3, 7)] = "change"
local free = function(x, y, z) return map[B.key(x, y, z)] or false end
local goal = function(_, x, _, z) return x == 11 and z == 7 end
local from = {x = 1, y = 1, z = 7}
local way, seen = B.way(from, free, goal, {}, {}) check(way == nil and seen == 25, "no way before anybody took the stair")
local jumps, uses = {[B.key(5, 3, 7)] = B.key(5, 4, 6)}, {[B.key(10, 2, 6)] = B.key(10, 3, 7)}
way = B.way(from, free, goal, jumps, uses) check(way and way[#way].x == 11 and way[#way].z == 7, "stair, floor above, ladder")
local last = from for _, q in ipairs(way) do
  local k = B.key(last.x, last.y, last.z)
  check(B.dist(last, q) == 1 or jumps[k] == B.key(q.x, q.y, q.z) or uses[k] == B.key(q.x, q.y, q.z), "each step follows the last") last = q
end
check(B.way(from, free, function(_, x, y, z) return free(x, y, z) == "change" end, {}, {})[1], "the stair itself is a goal")
check(B.stepMs(220, 150) > B.stepMs(900, 150) and B.stepMs(900, 150) >= 50, "a faster one steps sooner")
check(B.blow(100, 0.5) == 200 and B.blow(100, nil) == 100 and B.blow(1, 1000) == 1, "blow")
check(B.learn(nil, 100, 50) == 0.5 and B.learn(0.5, 100, 100) == 0.75 and B.learn(0.5, 100, 0) == 0.5, "learn")
local r = B.newReport() B.killed(r, "Rat", 2) B.killed(r, "Rat", 4) B.killed(r, "Bat", 1)
for _ = 1, 3 do B.stuck(r, {x = 1, y = 2, z = 7}, "why") end B.stuck(r, {x = 9, y = 9, z = 7}, "once")
B.step(r, {x = 1, y = 1, z = 7}) B.step(r, {x = 1, y = 1, z = 7})
local p = B.plain(r) check(p.kills[1].name == "Rat" and p.kills[1].secs == 3 and #p.stuck == 1 and p.stuck[1].n == 3 and p.trail[1][4] == 2, "report")
print(n)
"""

GAME = r"""
-- a game of one floor (z 7): a room 1..20 x 1..9, a wall at x 11 with a gap at y 5, an island at 30,5
local now, queue = 0, {}
os.mtime = function() return now end
local P = {__eq = function(a, b) return a.x == b.x and a.y == b.y and a.z == b.z end} P.__index = P
function Position(x, y, z) return setmetatable({x = x, y = y, z = z}, P) end
function P:isSightClear() return true end
function P:getNextPosition(d, n) local v = ({[0] = {0, -1}, {1, 0}, {0, 1}, {-1, 0}})[d] self.x, self.y = self.x + v[1] * n, self.y + v[2] * n end
DIRECTION_NORTH, DIRECTION_EAST, DIRECTION_SOUTH, DIRECTION_WEST = 0, 1, 2, 3
TILESTATE_FLOORCHANGE, TILESTATE_TELEPORT, TILESTATE_BLOCKSOLID, COMBAT_HEALING, CONST_ME_NONE = 1, 2, 4, 99, 0
COMBAT_PHYSICALDAMAGE, COMBAT_ENERGYDAMAGE, COMBAT_FIREDAMAGE, COMBAT_HOLYDAMAGE, COMBAT_DEATHDAMAGE, COMBAT_ICEDAMAGE, COMBAT_EARTHDAMAGE = 1, 2, 3, 4, 5, 6, 7
shutAt = {} local function open(x, y) if shutAt[x * 100 + y] then return false end return (x == 30 and y == 5) or (x >= 1 and x <= 20 and y >= 1 and y <= 9 and (x ~= 11 or y == 5)) end
local all, ids, handlers = {}, 100, {} said = {} CONST_SLOT_BACKPACK, TALKTYPE_SAY = 3, 1
local function at(x, y) for _, c in pairs(all) do if c.p.x == x and c.p.y == y then return c end end end
function Tile(p) if p.z ~= 7 or not (open(p.x, p.y) or p.x == 11) then return nil end
  return {getGround = function() return {getId = function() return 1 end} end, hasFlag = function(_, f) return f == 4 and not open(p.x, p.y) or f == 2 and portal ~= nil and portal[p.x * 100 + p.y] or false end, getItems = function() return {} end,
    getCreatureCount = function() return at(p.x, p.y) and 1 or 0 end} end
function ItemType() return {getSpeed = function() return 100 end} end
function MonsterType(n) return n ~= "Nobody" end
local C = {} C.__index = C
function C:getId() return self.id end function C:getName() return self.name end function C:getPosition() return Position(self.p.x, self.p.y, 7) end
function C:getHealth() return self.hp end function C:getMaxHealth() return self.max end function C:setHealth(v) self.hp = v end function C:setMaxHealth(v) self.max = v end
function C:isMonster() return self.mob end function C:getMaster() end function C:remove() all[self.id] = nil end function C:registerEvent() end
function C:getSlotItem() return true end function C:say(t) said[#said + 1] = t end function C:getItemCount(i) return (self.bag or {})[i] or 0 end function C:addItem(i, k) self.bag = self.bag or {} self.bag[i] = (self.bag[i] or 0) + k end
function C:getStorageValue(k) return (self.st or {})[k] or -1 end function C:setStorageValue(k, v) self.st = self.st or {} self.st[k] = v end
function C:getMaxMana() return self.maxMana or 50 end function C:setMaxMana(v) self.maxMana = v end function C:getMana() return 0 end function C:addMana() end function C:getSpeed() return 400 end function C:getExperience() return self.exp end function C:getLevel() return 50 end
function C:teleportTo(q) self.p = {x = q.x, y = q.y} end
function C:move(d) local q = Position(self.p.x, self.p.y, 7) q:getNextPosition(d, 1) if open(q.x, q.y) and not at(q.x, q.y) then self.p = {x = q.x, y = q.y} end end
function C:getPathTo(q, _, reach) local w = ForgeBotsCore.way(self:getPosition(), function(x, y) return open(x, y) end, function(_, x, y) return math.max(math.abs(x - q.x), math.abs(y - q.y)) <= reach end, {}, {})
  if not w then return false end local out, l = {}, self.p for _, s in ipairs(w) do out[#out + 1] = s.y < l.y and 0 or s.x > l.x and 1 or s.y > l.y and 2 or 3 l = s end return out end
local function new(name, x, y, hp, mob) ids = ids + 1 all[ids] = setmetatable({id = ids, name = name, p = {x = x, y = y}, hp = hp, max = hp, mob = mob, exp = 0}, C) return all[ids] end
function Player(k) for _, c in pairs(all) do if not c.mob and (c.name == k or c.id == k) then return c end end end
function Monster(id) local c = all[id] return c and c.mob and c or nil end
Game = {createMonster = function(n, p) return new(n, p.x, p.y, 300, true) end, getSpectators = function(p, _, players, r) local out = {} for _, c in pairs(all) do
  if (not players or not c.mob) and math.max(math.abs(c.p.x - p.x), math.abs(c.p.y - p.y)) <= r then out[#out + 1] = c end end table.sort(out, function(a, b) return a.id < b.id end) return out end}
function doTargetCombatHealth(who, foe, kind, lo) if foe.name == "Ghost" and kind == 1 then return end foe.hp = foe.hp + math.floor(lo / 2) if foe.hp <= 0 then all[foe.id] = nil who.exp = who.exp + 10 end end
function CreatureEvent(n) handlers[n] = {register = function() end} return handlers[n] end
function addEvent(f, ms, ...) queue[#queue + 1] = {t = now + ms, f = f, a = {...}} end
local function run(ms) local stop = now + ms
  while true do local best for i, e in ipairs(queue) do if e.t <= stop and (not best or e.t < queue[best].t) then best = i end end
    if not best then break end local e = table.remove(queue, best) now = e.t e.f((table.unpack or unpack)(e.a)) end now = stop end
local real = dofile dofile = function(p) return real((p:gsub("^data/", HERE .. "/playtest/"))) end
dofile("data/forge_play_core.lua") dofile(HERE .. "/playtest/forge_bots.lua")
local n = 0 local function check(c, what) n = n + 1 if not c then error(what, 2) end end
local function bot(name) return {name = name, dps1 = 100, dps5 = 200, pool = 1000, heal = 10, reach = 1, through = 0.5} end
local function login(name) local c = new(name, 1, 1, 50) handlers.ForgeBotsLogin.onLogin(c) return c end
local ask = {["do"] = "bots", mode = "map", seconds = 60, entry = {x = 2, y = 5, z = 7}, box = {x1 = 0, y1 = 0, x2 = 40, y2 = 20}, bots = {bot("Loadbot Aaa")},
  spawns = {{name = "Rat", x = 17, y = 5, z = 7, every = 5}, {name = "Ghost", x = 5, y = 8, z = 7}, {name = "Rat", x = 30, y = 5, z = 7}, {name = "Nobody", x = 4, y = 4, z = 7}}}
local r, why = ForgePlayCore.request(ask) check(r and r.kind == "bots" and not r.waits, why)
check(ForgeBots.start(r.args)) run(3000) check(ForgeBots.state().secs == 0, "waits for the login")
local me = login("Loadbot Aaa") run(3000) check(ForgeBots.state().secs >= 0 and me.max == 1000, "started with the class's pool")
run(30000) local s = ForgeBots.state(true)
check(#s.errors == 0, s.errors[1]) check(s.bots[1].exp >= 20, "both monsters fell, the one immune to blows too")
check(s.reach.visited == s.reach.cells and s.reach.squares >= 160, "the whole room was walked")
local how = {} for _, f in ipairs(s.far) do how[f.name .. f.x] = f.how end
check(how.Rat30 == "never" and how.Nobody4 == "bad" and not how.Rat17 and not how.Ghost5, "who nobody got to")
local a, _, b = handlers.ForgeBotsHurt.onHealthChange(me, nil, -100, 1, -10, 2) check(a == -50 and b == -5, "half of a hit gets through")
check(handlers.ForgeBotsDeath.onPrepareDeath(me, new("Rat", 3, 3, 1, true)) == false and me.hp == me.max, "a robot does not lose its character")
check(ForgeBots.state(true).report.deaths[1].by == "Rat", "the death is counted") check(handlers.ForgeBotsHurt.onHealthChange(me, nil, -100, 1, 0, 2) == 0, "out of the fight for a while")
run(60000) s = ForgeBots.state(true) check(s.over == "time" and s.report.kills[1].name == "Rat" and s.report.kills[1].n >= 2, "monsters come back; the time ends it")
do -- a field wider than one search: an open square far away was late, never without a way
  local B, S = ForgeBotsCore, ForgeBots local most, far = B.MAX_NODES, {}
  local function look() far = {} for _, f in ipairs(S.state(true).far) do far[f.name .. f.x] = f.how end end
  B.MAX_NODES = 20 local rat = S.run.spawns[1] local got = rat.reached rat.reached = nil
  look() check(far.Rat17 == "late" and far.Rat30 == "never", "the search of the report covers the whole box")
  S.REACH_MOST = 20 look() check(far.Rat17 == "late" and far.Rat30 == "late", "a search that stopped early says late") S.REACH_MOST = 1000000
  rat.reached = got B.MAX_NODES = most
  local _, _, _, more = B.way({x = 2, y = 5, z = 7}, function() return true end, function() return false end, {}, {}, 50) check(more == true, "stopped at its limit")
end
ForgeBots.stop() check(next(all) == nil or Player("Loadbot Aaa") == nil, "everything is taken away") all = {}
-- a fight of two against a boss with nobody else
ask = {["do"] = "bots", mode = "boss", seconds = 60, entry = {x = 5, y = 5, z = 7}, away = {x = 30, y = 5, z = 7}, box = ask.box, bots = {bot("Loadbot Aaa"), bot("Loadbot Aab")}, boss = {name = "Lord", x = 8, y = 5, z = 7}}
r = ForgePlayCore.request(ask) ForgeBots.start(r.args) login("Loadbot Aaa") login("Loadbot Aab") run(9000)
s = ForgeBots.state(true) check(#s.errors == 0, s.errors[1]) check(s.over == "won" and s.bossHealth == 300, "won: " .. tostring(s.over)) ForgeBots.stop() all = {}
ForgeBots.start(ForgePlayCore.request(ask).args) local x, y = login("Loadbot Aaa"), login("Loadbot Aab") run(2300)
handlers.ForgeBotsDeath.onPrepareDeath(x) handlers.ForgeBotsDeath.onPrepareDeath(y) run(300) s = ForgeBots.state(true) check(s.over == "lost" and s.deaths == 2 and x.p.x == 30, "lost: " .. tostring(s.over))
for _, bad in ipairs({{mode = "x"}, {seconds = 1}, {bots = {}}, {bots = {{name = "Player One"}}}, {boss = {name = "Lord"}}, {box = 1}}) do
  local q = {} for k, v in pairs(ask) do q[k] = v end for k, v in pairs(bad) do q[k] = v end check(ForgePlayCore.request(q) == nil, "refused") end
print(n)
"""


THINGS = GAME[:GAME.index("local ask = {")] + r"""
-- the same rooms with mechanisms: the gap (11,5) is a wall two levers open in order for 20 s; a locked door at (11,8) that a chest of the left room opens; a
-- door at (11,2) for an item nobody has; a chest over the level; a passage from (2,1) to the island; an ambush, a trap; an NPC that answers and one that does not
dofile(HERE .. "/../../server/data/scripts/chaos/map_mechs_core.lua")
local K = ChaosMapMechsCore
local X = {config = dofile(HERE .. "/../../server/data/scripts/chaos/map_mechs_config.lua"), state = {}, alive = {}} ChaosMapMechs = X
shutAt[1105] = true portal = {[201] = true, [1703] = true} -- the passage looks like a teleport, and one teleport leads nowhere
local L = {{n = 1, k = "lever", at = {4, 2, 7}}, {n = 2, k = "lever", at = {8, 9, 7}}, {n = 3, k = "wall", tiles = {{11, 5, 7, 9}}, levers = {2, 1}, ordered = true, secs = 20},
  {n = 4, k = "chest", at = {1, 9, 7}, i = 0, u = 77, level = 10, gold = 5, items = {}}, {n = 5, k = "chest", at = {20, 1, 7}, i = 1, u = 78, level = 90, gold = 5, items = {}},
  {n = 6, k = "door", at = {11, 8, 7}, outside = {10, 8, 7}, inside = {12, 8, 7}, need = {chest = 4}}, {n = 7, k = "door", at = {11, 2, 7}, outside = {10, 2, 7}, inside = {12, 2, 7}, need = {item = {500, 2}, take = true}},
  {n = 8, k = "passage", at = {2, 1, 7}, to = {30, 5, 7}}, {n = 9, k = "ambush", tiles = {{15, 3, 7}}, m = {{"Rat", 1}}, r = 1, secs = 300}, {n = 10, k = "trap", tiles = {{16, 8, 7}}, pct = 5, element = "fire", secs = 5},
  {n = 11, k = "chest", at = {40, 9, 7}, i = 2, u = 79, level = 1, gold = 5, items = {}}}
X.idx = K.index({id = "forge", maps = {{id = "forge", slot = 63, level = 1, mechs = L}}}, "forge")
function X.onUse(player, _, at)
  local m, p = X.idx.use[K.key(at)], player:getPosition()
  if math.max(math.abs(p.x - at.x), math.abs(p.y - at.y)) > 1 then error("used from afar") end
  if m.k == "lever" then for _, w in ipairs(m.walls) do local st = X.state[w] or {} X.state[w] = st
    if K.pull(st, w, m.n) == "open" then shutAt[1105] = nil addEvent(function() shutAt[1105] = true X.state[w] = nil end, w.secs * 1000) end end
  elseif m.k == "chest" then if player:getLevel() >= m.level then player:setStorageValue(K.storage(X.config, m), m.u) end
  elseif m.k == "passage" then player:teleportTo({x = 30, y = 5})
  else local side = K.side(m, p) if side == "inside" then player:teleportTo({x = m.outside[1], y = m.outside[2]})
    elseif K.mayEnter(X.config, m, {level = 50, count = function(i) return player:getItemCount(i) end, value = function(k) return player:getStorageValue(k) end}) then player:teleportTo({x = m.inside[1], y = m.inside[2]}) end end
  return true
end
local ask = {["do"] = "bots", mode = "map", seconds = 400, entry = {x = 2, y = 5, z = 7}, box = {x1 = 0, y1 = 0, x2 = 50, y2 = 20}, bots = {bot("Loadbot Aaa"), bot("Loadbot Aab")}, spawns = {{name = "Rat", x = 17, y = 5, z = 7, every = 60}},
  npcs = {{name = "Old Sage", x = 6, y = 6, z = 7}, {name = "Mute", x = 8, y = 3, z = 7}, {name = "Lost", x = 3, y = 3, z = 7, bad = true}}}
check(ForgeBots.start(ForgePlayCore.request(ask).args)) login("Loadbot Aaa") login("Loadbot Aab")
local talked = 0
for _ = 1, 260 do run(1500)
  for _, b in ipairs(ForgeBots.run.bots) do if b.talk and b.talk.rec.name == "Old Sage" and said[#said] ~= talked then talked = said[#said]
    ForgeBots.hear({{bot = b.name, who = "Old Sage", words = b.talk.heard == 0 and {"work", "place"} or {}}}) end end end
local s = ForgeBots.state(true) check(#s.errors == 0, s.errors[1])
local by = {} for _, r in ipairs(s.mechs) do by[r.n or r.name] = r end
check(#s.mechs == 14, "every thing has a record")
check(by[1].done and by[2].done and by[3].opened >= 1 and by[3].passed, "the levers in their order, and through the wall")
check(by[4].done and by[6].done and not by[6].why, "the chest, then the door it opens") check(by[7].done and by[7].given, "the door of an item nobody has: a robot got one")
check(not by[5].done and by[5].why.a == 90, "a chest over the level") check(by[8].done and by[10].done, "passage and trap") check(by[9].done and by[9].made == 0, "an ambush that called nobody")
check(not by[11].done and not by[11].near, "nobody gets to the last chest")
check(by["Old Sage"].done and not by["Old Sage"].silent and by.Mute.silent and by.Lost.bad, "who answered")
local stuck = {} for _, q in ipairs(s.report.stuck) do stuck[q.x .. "," .. q.y] = true end check(stuck["17,3"] and stuck["30,5"] and not stuck["2,1"], "the teleport to nowhere and the island with no way back, never the passage")
local all_said = table.concat(said, " ") check(all_said:find("hi.* work.* place.* bye"), all_said)
print(n)
"""


class Robots(unittest.TestCase):
    def lua(self, text, least):
        ran = 0
        for lua in ("luajit", "lua5.3"):
            if not testskip.which(lua, part="the robots in Lua"):
                continue
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "t.lua"
                f.write_text(f'HERE = "{HERE.as_posix()}"\n' + text, encoding="utf-8")
                r = subprocess.run([lua, str(f)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertGreaterEqual(int(r.stdout.split()[-1]), least)
            ran += 1
        self.assertGreater(ran, 0, "no Lua interpreter")

    def test_core(self):
        self.lua(CORE, 12)

    def test_game(self):
        self.lua(GAME, 25)

    def test_things(self):
        self.lua(THINGS, 12)

    def store(self):
        jobs = JobManager()
        return R.BotsStore(PlayStore(ForgeConfig(), jobs), jobs)

    def test_numbers(self):
        s = self.store()
        self.assertEqual(len(s.classes()), 21)
        low, high = (s.numbers(lv, ["Warrior", "Mystic"]) for lv in (30, 1000))
        for q in (low, high):
            for c in q["classes"].values():
                self.assertTrue(c["dps5"] >= c["dps1"] > 0 and 0 < c["through"] <= 3 and 0 < c["heal"] <= c["pool"] * 0.25 + 1, c)
        self.assertGreater(high["classes"]["Warrior"]["dps1"], 10 * low["classes"]["Warrior"]["dps1"])
        self.assertEqual((low["classes"]["Warrior"]["reach"], low["classes"]["Mystic"]["reach"]), (1, 4))
        self.assertGreater(high["xph"], low["xph"])

    def test_requests(self):
        s, good = self.store(), {"kind": "map", "x": 5, "y": 6, "z": 7, "level": 50}
        self.assertEqual(s.clean(good)["radius"], 64)
        fight = {"kind": "fight", "name": "Rat", "level": 50, "classes": ["Monk"]}
        self.assertEqual(s.clean(fight)["count"], 1)
        for bad in ({**good, "kind": "x"}, {**good, "level": 0}, {**good, "x": None}, {**good, "classes": ["Bard"]}, {**good, "classes": ["Monk"] * 6}, {**good, "seconds": 7},
                    {**fight, "name": 'a"b'}, {**fight, "name": ""}):
            with self.assertRaises(PlayError):
                s.clean(bad)

    def test_arena(self):
        raw, places = R.arena((1000, 2000))
        doc = OtbmDoc(raw)
        for p in places.values():
            self.assertEqual(doc.get((p["x"], p["y"], p["z"]))[2], [R.FLOOR])
        self.assertIsNone(doc.get((1000, 2000, 7)))

    def test_characters(self):
        s = self.store()
        with tempfile.TemporaryDirectory() as tmp:
            s.play.server = Path(tmp)
            (Path(tmp) / "data/XML").mkdir(parents=True)
            (Path(tmp) / "data/XML/vocations.xml").write_text('<vocations><vocation id="4" clientid="1" name="Warrior" gaincap="25" gainhp="15" gainmana="5"/></vocations>')
            said = []
            s.play._sql = lambda text, *_a: said.append(text) or ""
            self.assertEqual(s._characters(["Warrior", "Warrior"], 50), ["Loadbot Aaa", "Loadbot Aab"])
            self.assertIn("DELETE p FROM players p JOIN accounts a ON a.id = p.account_id WHERE a.name LIKE 'loadbot____'", said[0])
            self.assertEqual(said[0].count("INSERT INTO players"), 2)
            with self.assertRaises(PlayError):
                s._characters(["Mystic"], 50)

    def test_report(self):
        s, bots = self.store(), [{"cls": "Monk", "dps1": 100}, {"cls": "Thief", "dps1": 100}]
        row = lambda **k: {"exp": 0, "low": 50, "fight": 60, "steps": 9, **k}  # noqa: E731
        st = {"mode": "map", "over": "time", "secs": 360, "bots": [row(exp=1000), row(exp=3000, fight=0)], "errors": {},
              "report": {"deaths": [{"x": 1010, "y": 1010, "z": 7, "bot": 2, "by": "Orc", "at": 5}, {"x": 1012, "y": 1010, "z": 7, "bot": 2, "by": "Rat", "at": 9}],
                         "stuck": {}, "trail": [[1001, 1002, 7, 3]], "kills": [{"name": "Rat", "n": 3, "secs": 1.5}]},
              "far": [{"x": 1100, "y": 1100, "z": 7, "name": "Rat", "how": "never"}, {"x": 1101, "y": 1100, "z": 7, "name": "Bat", "how": "never"}], "reach": {"cells": 10, "visited": 9, "squares": 300}}
        r = s.report({"kind": "map", "level": 50}, json.loads(json.dumps(st)), bots, 20000, 1000, 1000)
        text = [q["text"] for q in r["lines"]]
        self.assertEqual((r["lines"][0]["level"], r["lines"][0]["pos"]), ("bad", [100, 100, 7]))
        self.assertIn("Rat e mais 1 por perto", text[0])
        self.assertTrue(any("2 morte(s) por perto daqui. A primeira foi para Orc" in t for t in text), text)
        self.assertTrue(any("20.000 por hora por robô" in t and "100%" in t for t in text), text)
        self.assertEqual((r["bots"][1]["deaths"], r["bots"][0]["xph"], r["trail"], r["deaths"][0]["x"]), (2, 10000, [[1, 2, 7, 3]], 10))
        fight = {"over": "lost", "secs": 40, "left": 0.3, "bossHealth": 8000, "bots": [row(low=0), row(low=0)], "report": {"deaths": [{"x": 1, "y": 1, "z": 7, "bot": 1, "by": "Lord"}]},
                 "tally": {"fired": 3, "exposed": 6, "taken": 2}, "phases": [{"phase": 1, "at": 1}]}
        text = [q["text"] for q in s.report({"kind": "fight", "level": 50, "name": "Lord", "count": 1}, fight, bots, 1, 0, 0)["lines"]]
        self.assertEqual(text[0], "Lord matou todos os robôs em 40 s, com 30% da vida.")
        self.assertIn("Vida: 8.000. Batendo sem parar, este grupo levaria 40 s.", text)

    def test_things_in_the_report(self):
        row = lambda k, n, **q: {"k": k, "n": n, "x": 1, "y": 2, "z": 7, "done": False, "near": False, **q}  # noqa: E731
        rows = [row("lever", 1, done=True), row("wall", 2, opened=3, passed=False, done=True, secs=10), row("chest", 3), row("chest", 4, near=True), row("door", 5, why={"what": "needLevel", "a": 300}),
                row("door", 6, done=True, given=True), row("ambush", 7, done=True, made=0), row("npc", None, name="Sage", done=True), row("npc", None, name="Mute", done=True, silent=True)]
        said = R.verdict_things({"mechs": rows, "left_out": [{"pos": [1, 1, 7], "text": "Alavanca 9: x."}]}, 50)
        text = " ".join(q["text"] for q in said)
        for part in ("Não testado. Alavanca 9", "Parede 2: abriu 3 vez(es) e nenhum robô passou", "Baú 3: nenhum robô conseguiu chegar", "Baú 4: dá para chegar", "só abre no nível 300, e os robôs são do nível 50",
                     "Porta 6: o item que a abre", "Emboscada 7: um robô pisou", "Mute não respondeu", "Mecanismos: 2 de 7 funcionaram", "NPCs: 1 de 2 responderam"):
            self.assertIn(part, text)
        self.assertEqual(R.verdict_things({}, 50), [])

    def test_heard(self):
        s = self.store()
        with tempfile.TemporaryDirectory() as tmp:
            s.hear_file = Path(tmp) / "h"
            s.hear_file.write_text('{"bot": "Loadbot Aaa", "who": "Sage", "text": "I have {work} and a {dark place}."}\n{"bot": "Loadbot Aaa", "who": "Loadbot Aab", "text": "hi"}\n{"bot": "Lo')
            self.assertEqual(s._heard(), [{"bot": "Loadbot Aaa", "who": "Sage", "words": ["work", "dark place"]}])
            self.assertEqual(s._heard(), [])

    def test_piece(self):
        """a door knows its sides, a chest gets a new mark, what lies half outside is named"""
        from core import mechs as M
        doc = OtbmDoc(width=200, height=200, name="t")
        for x in range(10, 21):
            for y in range(10, 15):
                doc.set((x, y, 7), [0, 0, [100, *([200] if x == 15 else []), *([300] if (x, y) == (12, 12) else [])]])
        doc.set((40, 12, 7), [0, 0, [100, 300]])
        facts = {100: {"o": 0}, 200: {"o": 5, "b": 1}, 300: {"o": 5}}
        mine = [{"k": "chest", "n": 1, "at": [12, 12, 7], "i": 0, "u": 5, "level": 1, "gold": 9, "items": []}, {"k": "door", "n": 2, "at": [15, 12, 7], "need": {"chest": 1}},
                {"k": "lever", "n": 3, "at": [40, 12, 7]}, {"k": "wall", "n": 4, "tiles": [[15, 11, 7]], "levers": [3], "ordered": False, "secs": 60}, {"k": "chest", "n": 5, "at": [13, 13, 7], "i": 1, "u": 5, "level": 1, "gold": 0, "items": []}]
        ed = types.SimpleNamespace(repo=HERE.parents[1], name="t", facts=types.SimpleNamespace(get=facts.get), items=types.SimpleNamespace(items={}), _need=lambda: doc,
                                   _walk_info=lambda items: (not any(facts[i].get("b") for i in items), False), _dir=lambda n: HERE, _side=lambda f, d: json.loads(json.dumps(mine)))
        good, left = M.piece(ed, (5, 5, 30, 30), (11, 11, 7))
        self.assertEqual([m["n"] for m in good], [1, 2])
        self.assertEqual((good[1]["inside"], good[1]["outside"], good[0]["id"]), ([16, 12, 7], [14, 12, 7], 300))
        self.assertNotEqual(good[0]["u"], 5)
        text = " ".join(q["text"] for q in left)
        self.assertIn("Baú 5", text)
        self.assertIn("Parede que abre 4: o que abre fica fora do trecho testado", text)

    def test_a_run_ends_with_a_report(self):
        """the whole job with a server that answers from a list"""
        s = self.store()
        with tempfile.TemporaryDirectory() as tmp:
            s.last_file = Path(tmp) / "bots" / "last.json"
            asked = []
            state = {"mode": "map", "secs": 61, "deaths": 0, "bots": [{"exp": 10, "low": 100, "fight": 30, "steps": 5}], "over": "time"}

            def ask(rows, wait=6):
                asked.extend(rows)
                return [{"ok": True, "text": "", "state": dict(state)} for _ in rows]

            s.play.ask, s.play.home, s.play.ours = ask, lambda: Path(tmp), lambda: True
            s.play._bring_up = lambda rec, fresh: None
            s.play.lay = lambda ed, x, y, radius, z: ([{"name": "Rat", "x": 1005, "y": 1005, "z": 7, "every": 60}], (990, 990), 17)
            s._characters = lambda names, level: ["Loadbot Aaa"]
            s._log_in = lambda n, seconds, hear=False: asked.append({"do": "login", "n": n})
            job = s.start({"kind": "map", "x": 10, "y": 10, "z": 7, "radius": 8, "level": 50, "seconds": 60, "classes": ["Monk"]}, types.SimpleNamespace(lock=threading.RLock()))
            for _ in range(200):
                rec = next(j for j in s.jobs.list() if j["id"] == job["id"])
                if rec["status"] != "running":
                    break
                threading.Event().wait(0.05)
            self.assertEqual(rec["status"], "passed", rec)
            order = next(q for q in asked if q["do"] == "bots")
            self.assertEqual((order["entry"], order["box"]), ({"x": 1000, "y": 1000, "z": 7}, {"x1": 992, "y1": 992, "x2": 1008, "y2": 1008}))
            self.assertEqual(s.last()["want"]["level"], 50)
            self.assertEqual(asked[-1]["do"], "botstop")


if __name__ == "__main__":
    unittest.main()
