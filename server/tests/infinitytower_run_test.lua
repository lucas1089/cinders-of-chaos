-- Run from the server/ folder: lua5.3 tests/infinitytower_run_test.lua (mock engine API; CI runs it)
local n = 0
setmetatable(_G, {__index = function(t, k)
  if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
Chaos = {storage = {}, tables = {}, passive = {}, tower = {}, cargoBlock = function() end, carriesCargo = function() return false end, healthFactor = function() return 1 end, scaleHealth = function(hp) return hp end}
ChaosOpcodes = {}

local registry = {}
function CreatureEvent(name) local o = {}; function o:register() registry[name] = o end; return o end

-- event queue: addEvent(fn, delay, ...) runs when flush() is called
local queue, clock = {}, 0
function addEvent(fn, delay, ...) queue[#queue + 1] = {fn = fn, args = {...}, due = clock + delay}; return #queue end
-- advance the virtual clock by `ms` and run every event that became due, in time order
local function advance(ms)
  local limit = clock + ms
  while true do
    local best
    for i, e in ipairs(queue) do if e.due <= limit and (not best or e.due < queue[best].due) then best = i end end
    if not best then break end
    local e = table.remove(queue, best); clock = e.due; e.fn((table.unpack or unpack)(e.args))
  end
  clock = limit
end

Position = function(x, y, z) return {x = x, y = y, z = z, getDistance = function(self, o) return math.max(math.abs(self.x - o.x), math.abs(self.y - o.y)) end, sendMagicEffect = function() end} end

local tiles, monsters, nextId = {}, {}, 100
local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
local function mkTile(p)
  local t = {pos = p, items = {}, creatures = {}}
  function t:getGround() return self.ground end
  function t:addItem(id) if not self.ground then self.ground = id end; self.items[#self.items + 1] = {id = id, remove = function() end}; return true end
  function t:getItemById(id) for _, i in ipairs(self.items) do if i.id == id then return i end end end
  function t:getCreatures() return self.creatures end
  function t:getItems() return {} end
  return t
end
Game = {}
function Game.createTile(p) local k = key(p); tiles[k] = tiles[k] or mkTile(p); return tiles[k] end
function Tile(p) return tiles[key(p)] end
function Game.createItem(id, count, p) local t = tiles[key(p)]; if t then t:addItem(id) end; return true end
local created = {}
function Game.createMonster(name, pos)
  nextId = nextId + 1
  local m = {spawnLevel = Chaos.spawnLevel, id = nextId, name = name, events = {}, removed = false, hp = 1000, maxHp = 1000}
  function m:getId() return self.id end
  function m:getMaxHealth() return self.maxHp end
  function m:setMaxHealth(v) self.maxHp = v end
  function m:setHealth(v) self.hp = v end
  function m:isMonster() return true end
  function m:registerEvent(e) self.events[e] = true end
  function m:remove() self.removed = true end
  monsters[m.id] = m; created[#created + 1] = m
  local tile = tiles[key(pos)]; if tile then tile.creatures[#tile.creatures + 1] = m end
  return m
end
function MonsterType(name) return name ~= "ghost-of-nothing" end
-- the stock tier multiplies the health by its hp (monster_tiers.lua ChaosTiers, O462: x2.48 / x4.90 / x7.98)
ChaosTiers = {magic = {hp = 2.48}, rare = {hp = 4.90}, legendary = {hp = 7.98}}
ChaosApplyTier = function(m, tier) m.tier = tier; m.maxHp = math.floor(m.maxHp * ChaosTiers[tier].hp); m.hp = m.maxHp; return true end

local recorded = {}
ChaosTower = {canEnter = function() return true end, recordRun = function(p, floors, secs) recorded[#recorded + 1] = {name = p.name, floors = floors} end}

local function mkPlayer(id, name, level)
  local p = {id = id, name = name, level = level or 200, pos = Position(10, 10, 7), events = {}, msgs = {}, money = 0}
  function p:getId() return self.id end
  function p:getGuid() return self.id end
  function p:getName() return self.name end
  function p:getLevel() return self.level end
  function p:getParty() return nil end
  function p:getPosition() return self.pos end
  function p:teleportTo(pos) self.pos = pos end
  function p:registerEvent(e) self.events[e] = true end
  function p:unregisterEvent(e) self.events[e] = nil end
  function p:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
  function p:sendCancelMessage(t) self.cancel = t end
  function p:getCondition() return nil end
  function p:addMoney(m) self.money = self.money + m end
  p.bank = 0
  function p:getBankBalance() return self.bank end
  function p:setBankBalance(v) self.bank = v end
  p.items, p.storage = {}, {}
  function p:getStorageValue(k) return self.storage[k] or -1 end
  function p:setStorageValue(k, v) self.storage[k] = v end
  -- this engine's addHealth: (damage type, amount); a one-argument call does nothing
  p.hp = 50
  function p:addHealth(t, v) if type(t) == "string" then self.hp = math.min(100, self.hp + v) end end
  function p:addMana() end
  function p:getMaxHealth() return 100 end function p:getHealth() return self.hp end
  function p:getMaxMana() return 100 end function p:getMana() return 50 end
  function p:getTown() return {getTemplePosition = function() return Position(1, 1, 7) end} end
  return p
end
local players = {}
function Player(id) return players[id] end
Chaos.decode = function() end
-- the real Chaos.heal (chaos_constants.lua returns early while Chaos exists, so load it into a fresh table)
do local stub = Chaos; Chaos = nil; dofile("data/scripts/chaos/chaos_constants.lua"); stub.heal = Chaos.heal; Chaos = stub end
Chaos.giveItem = function(p, id, n) p.items[id] = (p.items[id] or 0) + n; return n end
ChaosTower.currentSeason = function() return 7 end
local lootCallbacks = {}
EventCallback = setmetatable({}, {__index = function() return nil end})
function EventCallback:register() lootCallbacks[#lootCallbacks + 1] = self.onDropLoot end
ItemType = function() return {isStackable = function() return true end} end

dofile("data/scripts/chaos/infinitytower_run.lua")
-- leaving here is at once; the countdown while a floor is fought: tests/infinitytower_exit_test.lua
ChaosTowerRunConfig.exit.delay = 0
local assertEq = function(a, b, m) if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end end

-- ---- floor planner
local det = function() return 1 end -- rng that always returns 1: legendary tier, first pool entry
local p1 = ChaosTowerFloorPlan(1, 1, det)
assertEq(p1.boss, false, "floor 1 not boss")
assertEq(#p1.spawns, 4, "floor 1 count")
assertEq(p1.spawns[1].name, "troll", "band 1 pool")
local p10 = ChaosTowerFloorPlan(10, 1, det)
assertEq(p10.boss, true, "floor 10 boss")
assertEq(p10.spawns[1].boss, true, "boss first")
assertEq(p10.spawns[1].name, "the ashen count", "first boss (the order of infinitytower_balance_config.lua)")
assertEq(ChaosTowerFloorPlan(20, 1, det).spawns[1].name, "the grey widow", "second boss")
assertEq(p10.spawns[1].health, ChaosTowerBalance.bossHealth[10], "the boss has the health of its floor")
assertEq(p1.spawns[1].health, math.floor(ChaosTowerBalance.health[1][2] * ChaosTowerBalance.sawtooth[1]), "floor 1 health: the curve x the sawtooth")
assertEq(p1.spawns[1].tier, "magic", "floor 1: a roll of 1 is inside the 5% of magic")
assertEq(ChaosTowerFloorLimit(9), 300, "a floor has floorTimeLimit")
assertEq(ChaosTowerFloorLimit(10), 600, "a boss floor has twice the time")
assertEq(ChaosTowerFloorLimit(90), 600, "the floor 90 boss too")
assertEq(#ChaosTowerFloorPlan(1, 3, det).spawns, 8, "party size adds monsters")
assertEq(#ChaosTowerFloorPlan(301, 1, det).spawns, 9, "count cap (the last point of the count curve)")
assertEq(ChaosTowerFloorPlan(100, 1, det).spawns[2].tier, "legendary", "high floors roll tiers")

-- ---- a run
local a = mkPlayer(1, "Alice"); players[1] = a
assertEq(ChaosTowerRun.start(a), true, "start")
assert(a.events["ChaosTowerPlayerDeath"], "death event registered")
assert(Tile(a.pos) and a.pos.x >= 2000, "teleported into the arena")
assertEq(ChaosTowerRun.start(a), false, "cannot start twice")
advance(6000) -- start delay -> floor 1
assertEq(#created, 4, "floor 1 spawned 4 monsters")
for _, m in ipairs(created) do assert(m.events["ChaosTowerMonsterDeath"], "monster hook") end
local ev = registry["ChaosTowerMonsterDeath"]
for i = 1, 4 do ev.onDeath(created[i]) end
assertEq(a.bank, 50, "floor gold goes to the bank")
assertEq(a.money, 0, "no floor gold in the backpack")
assertEq(a.hp, 75, "half the missing health back after a floor")
-- Chaos.heal: at most the missing health, the stock one-argument signature as the fallback, nothing at full health
local s = {hp = 90}
function s:getHealth() return self.hp end function s:getMaxHealth() return 100 end
function s:addHealth(v) if type(v) == "number" then self.hp = self.hp + v end end
assertEq(Chaos.heal(s, 50.7), 10, "heal clamped to the missing health"); assertEq(s.hp, 100, "stock signature")
assertEq(Chaos.heal(s, 5), 0, "nothing at full health"); assertEq(Chaos.heal(nil, 5), 0, "no creature")
advance(7000) -- next floor delay -> floor 2
assertEq(#created, 4 + 4, "floor 2 spawned")
-- Alice dies on floor 2: run ends with 1 cleared floor
registry["ChaosTowerPlayerDeath"].onDeath(a)
assertEq(recorded[#recorded].floors, 1, "recorded cleared floors")
assertEq(ChaosTowerRun.activeRuns(), 0, "run closed")
assertEq(created[#created].removed, true, "arena monsters removed")

-- ---- leave and level gate
local b = mkPlayer(2, "Bob", 50); players[2] = b
assertEq(ChaosTowerRun.start(b), false, "level gate")
b.level = 150
assertEq(ChaosTowerRun.start(b), true, "start b")
assertEq(ChaosTowerRun.leave(b), true, "leave")
assertEq(b.pos.x, 10, "back at the entry position")
assertEq(recorded[#recorded].floors, 0, "left with no floors")
assertEq(ChaosTowerRun.activeRuns(), 0, "no runs left")

-- ---- time limit
local c = mkPlayer(3, "Cy"); players[3] = c
ChaosTowerRun.start(c)
advance(6000) -- floor 1
local before = #recorded
advance(301000) -- time limit fires
assertEq(ChaosTowerRun.activeRuns(), 0, "time limit ends the run")
assertEq(#recorded, before + 1, "time limit records")

-- ---- logout inside the tower
local d = mkPlayer(4, "Di"); players[4] = d
ChaosTowerRun.start(d)
registry["ChaosTowerLogout"].onLogout(d)
assertEq(ChaosTowerRun.activeRuns(), 0, "logout ends the run")
-- login inside the arena goes to the temple
local e = mkPlayer(5, "Ed"); players[5] = e; e.pos = Position(2000, 2005, 7)
assertEq(registry["ChaosTowerLogin"], nil, "the run file does not reuse infinitytower.lua's login event name")
registry["ChaosTowerRunLogin"].onLogin(e)
assertEq(e.pos.x, 1, "stuck player sent to the temple")
-- the engine keeps only the first creature event of a name: the two tower files must not share one
local names = {}
for _, f in ipairs({"data/scripts/chaos/infinitytower.lua", "data/scripts/chaos/infinitytower_run.lua"}) do
	local h = assert(io.open(f, "r"))
	for name in h:read("*a"):gmatch('CreatureEvent%("([^"]+)"%)') do
		assertEq(names[name], nil, "creature event name used twice: " .. name)
		names[name] = f
	end
	h:close()
end
assertEq(names["ChaosTowerLogin"], "data/scripts/chaos/infinitytower.lua", "ChaosTowerLogin stays infinitytower.lua's")
-- ---- instance limits (instance_limits.lua, server/README.md "Instance limits"): the whole run's time limit with its
-- warnings, the floor warnings, the cap with the waiting line, the staff list and close
do
  local base = 1000000
  os.time = function() return base + math.floor(clock / 1000) end -- luacheck: ignore
  CreatureEvent = function(name) local o = {}; function o:register() registry[name] = o end; function o:type() end; return o end
  Chaos.instanceOrder, Chaos.instances = {}, {}
  Chaos.registerInstance = function(k, d) if not Chaos.instances[k] then Chaos.instanceOrder[#Chaos.instanceOrder + 1] = k end; Chaos.instances[k] = d end
  Chaos.inAnyInstance = function(p) return ChaosTowerRun.isInside(p) and "tower" or nil end
  Chaos.staffCommand = function() return true, true end
  local byId = Player
  Player = function(k) if type(k) == "string" then for _, p in pairs(players) do if p.name == k then return p end end return nil end return byId(k) end
  dofile("data/scripts/chaos/instance_limits.lua")
  dofile("data/scripts/chaos/infinitytower_run.lua") -- again, now with the registry
  ChaosTowerRunConfig.exit.delay = 0
  local cfg = ChaosTowerRunConfig
  cfg.runTimeLimit = 400
  cfg.limits.maxRuns = 1
  local f = mkPlayer(6, "Fay"); players[6] = f
  assertEq(ChaosTowerRun.start(f), true, "limits: start")
  local g = mkPlayer(7, "Gus"); players[7] = g
  assertEq(ChaosTowerRun.start(g), false, "limits: the cap refuses a second run")
  assert(g.cancel:find("All tower arenas are busy. Try again in ~7 min. You are 1st in line", 1, true), "limits: busy text: " .. g.cancel)
  local function said(p, text) for _, m in ipairs(p.msgs) do if m:find(text, 1, true) then return true end end return false end
  local start = clock
  advance(100000) -- 100 s: 300 s of the run left
  assert(said(f, "Infinity Tower: the whole run ends in 5 minutes (7 minute limit). Everyone inside leaves then."), "limits: run warning at 5 minutes names the run clock")
  advance(146000) -- 246 s: floor 1 began at 5 s, 59 s of it left
  assert(said(f, "Floor 1: 1 minute left to clear it."), "limits: floor warning at 1 minute names the floor clock")
  assert(not said(f, "Floor 1: 1 minute left. Everyone"), "limits: the floor warning is not the shared sentence")
  local floorMonsters = {}
  for _, m in ipairs(created) do if not m.removed and not m.dead then floorMonsters[#floorMonsters + 1] = m end end
  for _, m in ipairs(floorMonsters) do m.dead = true; registry["ChaosTowerMonsterDeath"].onDeath(m) end
  advance(94000) -- 340 s
  assert(said(f, "Infinity Tower: the whole run ends in 1 minute (7 minute limit). Everyone inside leaves then."), "limits: run warning at 1 minute")
  local before = #recorded
  advance(61000) -- 401 s: the run's limit
  assertEq(ChaosTowerRun.activeRuns(), 0, "limits: the run limit ends the run")
  assert(said(f, "Time is up: your tower run ends here."), "limits: told why")
  assertEq(recorded[#recorded].floors, 1, "limits: the cleared floor is recorded")
  assertEq(#recorded, before + 1, "limits: recorded once")
  assertEq(f.pos.x, 10, "limits: back where the run began")
  assert(said(g, "A place in the Infinity Tower is free now"), "limits: the first in line is told")
  -- staff: listed with the time left, closed by slot
  assertEq(ChaosTowerRun.start(g), true, "limits: the one in line starts")
  local list = ChaosInstanceLimits.runs()
  assertEq(#list, 1, "limits: one run listed")
  assertEq(list[1].key, "tower", "limits: by type")
  assertEq(list[1].left, 400, "limits: time left")
  local okc = Chaos.instances.tower.close(list[1].id)
  assertEq(okc, true, "limits: staff close")
  assertEq(ChaosTowerRun.activeRuns(), 0, "limits: closed")
  assert(said(g, "A gamemaster closed the tower run."), "limits: told")
  cfg.runTimeLimit, cfg.limits.maxRuns = 7200, 16
  local _ = start
end

-- ---- O144: floor health, tier health, damage factor, floor rewards, tower drops
do
  local BC = ChaosTowerBalance
  advance(30000) -- the events the blocks above left (a start delay of a closed run) fire with nobody inside
  local first = #created
  local alive = function() local out = {} for i = first + 1, #created do local m = created[i]; if not m.removed and not m.dead then out[#out + 1] = m end end return out end
  local h = mkPlayer(8, "Hal", 300); players[8] = h
  assertEq(ChaosTowerRun.start(h), true, "O144: start")
  local joined = table.concat(h.msgs, "|")
  assert(joined:find("Next reward: floor 5, ", 1, true), "O144: the entry message names the next reward: " .. joined)
  assert(joined:find("first clear this season: 5 Crystal Coin", 1, true), "O144: and its first clear: " .. joined)
  for floor = 1, 5 do
    advance(floor == 1 and 6000 or 7000)
    local list = alive()
    assertEq(#list, ChaosTowerFloorPlan(floor, 1).boss and 0 or #ChaosTowerFloorPlan(floor, 1).spawns, "O144: floor " .. floor .. " monster count")
    if floor == 1 then
      -- the floor's health; a tier x the tower's tierHealth (not the stock x2 / x3.5 / x6)
      for _, m in ipairs(list) do
        local base = math.floor(ChaosTowerBalanceCore.health(BC, 1))
        local expect = m.tier and math.floor(base * BC.tierHealth[m.tier]) or base
        assert(math.abs(m.maxHp - expect) <= 2, "O144: floor 1 health " .. m.maxHp .. " vs " .. expect .. " tier " .. tostring(m.tier))
      end
    end
    for _, m in ipairs(list) do m.dead = true; registry["ChaosTowerMonsterDeath"].onDeath(m) end
  end
  -- floor 5 is a milestone: 1 Crystal Coin every time and 5 more for the first clear this season
  assertEq(h.items[2160], nil, "coins never go to the backpack")
  assertEq(h.bank, 6 * 10000 + 50 * (1 + 2 + 3 + 4 + 5), "O144: floor 5 pays 1 (every time) + 5 (first clear) crystal coins, into the bank with the floor gold")
  assertEq(h.storage[BC.rewards.storage], 7005, "O144: the first clear is kept as season x 1000 + floor")
  local said5 = table.concat(h.msgs, "|")
  assert(said5:find("First clear of floor 5 this season: 5 Crystal Coin.", 1, true), "O144: first clear text")
  assert(said5:find("Floor 5 reward: 1 Crystal Coin.", 1, true), "O144: repeatable text")
  assert(said5:find("Next reward: floor 10, ", 1, true), "O144: the next reward after a milestone floor")
  assert(said5:find("2 Orb of Upheaval", 1, true) or said5:find("Orb of Upheaval", 1, true), "O144: floor 10 pays orbs")
  ChaosTowerRun.leave(h)
  -- the second run: the repeatable reward only
  h.items = {}
  h.bank = 0
  assertEq(ChaosTowerRun.start(h), true, "O144: second run")
  for floor = 1, 5 do
    advance(floor == 1 and 6000 or 7000)
    for _, m in ipairs(alive()) do m.dead = true; registry["ChaosTowerMonsterDeath"].onDeath(m) end
  end
  assertEq(h.bank, 10000 + 50 * (1 + 2 + 3 + 4 + 5), "O144: the second clear pays the repeatable reward only")
  ChaosTowerRun.leave(h)
  -- the damage factor and the drops
  advance(1000)
  local h2 = mkPlayer(9, "Ivy", 300); players[9] = h2
  assertEq(ChaosTowerRun.start(h2), true, "O144: third run")
  advance(6000)
  local mon = alive()[1]
  mon.isMonster = function() return true end
  mon.getMaster = function() return nil end
  assertEq(ChaosTowerRun.damageMultOf(mon), BC.damage[1][2], "O144: floor 1 damage factor")
  assertEq(ChaosTowerRun.damageMultOf({isMonster = function() return false end, getId = function() return 1 end}), 1, "O144: players are never scaled")
  local corpse = {added = {}}
  function corpse:addItem(id, n) self.added[#self.added + 1] = {id, n} end
  math.randomseed(1)
  local old = math.random
  math.random = function(a, b) if b then return a end return 1 end -- every drop rolls in
  lootCallbacks[#lootCallbacks](mon, corpse)
  math.random = old
  assert(#corpse.added >= 2, "O144: tower drops are added to the corpse")
  local sawOrb = false
  for _, a in ipairs(corpse.added) do sawOrb = sawOrb or a[1] == 29856 end
  assert(sawOrb, "O144: an Orb of Upheaval can drop")
  local other = {isMonster = function() return true end, getId = function() return 99999 end, getMaster = function() return nil end}
  local before = #corpse.added
  lootCallbacks[#lootCallbacks](other, corpse)
  assertEq(#corpse.added, before, "O144: other monsters get no tower drops")
  -- the engine runs the death event before onDropLoot (O1168): the floor of a dead monster is still known then
  do
    registry["ChaosTowerMonsterDeath"].onDeath(mon)
    assertEq(ChaosTowerRun.lootLevelOf(mon), ChaosTowerBalanceCore.lootLevel(BC, 1), "O1168: the loot level after the death event")
    local n = #corpse.added
    local roll = math.random; math.random = function(a, b) if b then return a end return 1 end
    lootCallbacks[#lootCallbacks](mon, corpse)
    math.random = roll
    assert(#corpse.added > n, "O1168: tower drops after the death event")
  end
  -- O328: loot follows the floor: the loot level, the pace factors of that level x lootShare, the floor's gold in coins
  assertEq(ChaosTowerRun.lootLevelOf(mon), ChaosTowerBalanceCore.lootLevel(BC, 1), "O328: a floor 1 monster loots at level 100")
  assertEq(ChaosTowerRun.lootLevelOf(other), nil, "O328: any other monster has no tower loot level")
  assertEq(ChaosTowerRun.lootFactorsOf(mon), nil, "O328: without pace_core.lua there are no loot factors")
  local seen
  ChaosPaceConfig = {}
  ChaosPaceCore = {
    factors = function(cfg, level, scaled, generated) seen = {level, scaled, generated}; return {loot = 0.5, notable = 0.6, coins = 0.3} end,
    coinStacks = function(gold) return {{2152, math.floor(gold / 100)}, {2148, gold % 100}} end
  }
  local lf = ChaosTowerRun.lootFactorsOf(mon)
  assertEq(seen[1], 100, "O328: the factors are those of the floor's level")
  assertEq(seen[2], false, "O328: a base hunt set below lootScaledFrom")
  assertEq(seen[3], false, "O328: never a generated area's set")
  assertEq(lf.loot, 0.5 * ChaosTowerBalanceCore.lootShare(BC, 1), "O328: loot x lootShare")
  assertEq(lf.coins, 0.3, "O328: the other factors stay the pace set's")
  local gcorpse = {added = {}}
  function gcorpse:addItem(id, n) self.added[#self.added + 1] = {id, n} end
  math.random = function(a2, b2) if b2 then return b2 + 1 end return 0 end -- the item drops roll in (not counted below); the gold is a whole number
  lootCallbacks[#lootCallbacks](mon, gcorpse)
  math.random = old
  local coins = 0
  for _, a2 in ipairs(gcorpse.added) do coins = coins + (a2[1] == 2152 and a2[2] * 100 or a2[1] == 2148 and a2[2] or 0) end
  assertEq(coins, math.floor(BC.killGold[1][2]), "O328: the corpse holds the floor's gold in coins")
  ChaosPaceCore, ChaosPaceConfig = nil, nil
  ChaosTowerRun.leave(h2)
  local _ = first
end
-- ---- "Next floor now" (action skip): between floors only, leader, boss floors, rate limit, no stale timer
do
  advance(30000)
  local alive = function(from) local out = {} for i = from + 1, #created do local m = created[i]; if not m.removed and not m.dead then out[#out + 1] = m end end return out end
  local cfg = ChaosTowerRunConfig
  local base = 5000000
  local now = base
  os.time = function() return now end -- luacheck: ignore
  local function said(p, text) for _, m in ipairs(p.msgs) do if m:find(text, 1, true) then return true end end return false end
  local k = mkPlayer(20, "Kay", 300); players[20] = k
  local out = mkPlayer(21, "Out", 300); players[21] = out
  assertEq(ChaosTowerRun.skip(out), false, "skip: refused outside a run")
  assert(out.cancel:find("not inside the tower", 1, true), "skip: told")
  local first = #created
  assertEq(ChaosTowerRun.start(k), true, "skip: start")
  -- the start delay can be skipped
  assertEq(ChaosTowerRun.skip(k), true, "skip: the start delay")
  assertEq(#alive(first), 4, "skip: floor 1 began at once")
  -- while monsters are alive: refused, nothing stacks
  now = now + 10
  assertEq(ChaosTowerRun.skip(k), false, "skip: refused while the floor is alive")
  assertEq(#alive(first), 4, "skip: no second floor on top")
  advance(6000) -- the start timer that was skipped fires: it must do nothing
  assertEq(#alive(first), 4, "skip: the old start timer is dead")
  for _, m in ipairs(alive(first)) do m.dead = true; registry["ChaosTowerMonsterDeath"].onDeath(m) end
  local mark = #created
  -- cleared: skip between floors, then the pause timer of floor 1 must not start floor 3
  now = now + 10
  assertEq(ChaosTowerRun.skip(k), true, "skip: the pause between floors")
  assertEq(#alive(mark), 4, "skip: floor 2 began at once")
  assert(said(k, "Floor 2"), "skip: floor 2 announced")
  advance(7000)
  assertEq(#alive(mark), 4, "skip: the stale pause timer started nothing")
  -- rate limit: a press right after a skip is refused even if the floor is clear
  for _, m in ipairs(alive(mark)) do m.dead = true; registry["ChaosTowerMonsterDeath"].onDeath(m) end
  mark = #created
  now = now + 1
  assertEq(ChaosTowerRun.skip(k), false, "skip: rate limit")
  assert(k.cancel:find("Wait a moment", 1, true), "skip: rate limit text")
  now = now + 5
  -- floor 3 -> the next after floor 9 is a boss floor: refused (floor 10)
  assertEq(ChaosTowerRun.skip(k), true, "skip: floor 3")
  for f = 3, 8 do
    for _, m in ipairs(alive(mark)) do m.dead = true; registry["ChaosTowerMonsterDeath"].onDeath(m) end
    mark = #created
    now = now + 5
    assertEq(ChaosTowerRun.skip(k), true, "skip: floor " .. (f + 1))
  end
  for _, m in ipairs(alive(mark)) do m.dead = true; registry["ChaosTowerMonsterDeath"].onDeath(m) end -- floor 9 cleared
  mark = #created
  now = now + 5
  assertEq(ChaosTowerRun.skip(k), false, "skip: the pause before a boss floor is kept")
  assert(k.cancel:find("boss floor", 1, true), "skip: boss text")
  cfg.skip.intoBoss = true
  assertEq(ChaosTowerRun.skip(k), true, "skip: intoBoss allows it")
  cfg.skip.intoBoss = false
  ChaosTowerRun.leave(k)
  assertEq(ChaosTowerRun.skip(k), false, "skip: refused after leaving")
  -- the records see the run's real clock, and a disabled switch refuses
  cfg.skip.enabled = false
  local k2 = mkPlayer(22, "Kim", 300); players[22] = k2
  ChaosTowerRun.start(k2)
  assertEq(ChaosTowerRun.skip(k2), false, "skip: switched off")
  cfg.skip.enabled = true
  ChaosTowerRun.leave(k2)
  -- a group: the leader presses, a member cannot while the leader is in, anyone once the leader is out
  local l, m1 = mkPlayer(23, "Lea", 300), mkPlayer(24, "Max", 300); players[23] = l; players[24] = m1
  l.getParty = function() return {getLeader = function() return l end, getMembers = function() return {l, m1} end} end
  m1.getParty = l.getParty
  l.pos = Position(10, 10, 7); m1.pos = Position(11, 10, 7)
  assertEq(ChaosTowerRun.start(l), true, "skip: group start")
  now = now + 5
  assertEq(ChaosTowerRun.skip(m1), false, "skip: a member cannot while the leader is in")
  assert(m1.cancel:find("run leader", 1, true), "skip: leader text")
  local gm = #created
  assertEq(ChaosTowerRun.skip(l), true, "skip: the leader")
  for _, m in ipairs(alive(gm)) do m.dead = true; registry["ChaosTowerMonsterDeath"].onDeath(m) end
  registry["ChaosTowerPlayerDeath"].onDeath(l) -- the leader falls
  now = now + 5
  assertEq(ChaosTowerRun.skip(m1), true, "skip: a member once the leader is out")
  ChaosTowerRun.leave(m1)
  assertEq(ChaosTowerRun.activeRuns(), 0, "skip: all closed")
  -- a player that is in a run but not in the arena is refused
  local z = mkPlayer(25, "Zed", 300); players[25] = z
  ChaosTowerRun.start(z)
  z.pos = Position(10, 10, 7)
  assertEq(ChaosTowerRun.skip(z), false, "skip: not in the tower area")
  ChaosTowerRun.leave(z)
  -- the state pushed to the client enables the button
  local sent = {}
  ChaosOpcodes.infinitytower = 214
  json = {encode = function(t) return t end}
  local w = mkPlayer(26, "Wyn", 300); players[26] = w
  w.sendExtendedOpcode = function(self, op, st) sent[#sent + 1] = st end
  ChaosTowerRun.start(w)
  assertEq(sent[#sent].inRun, true, "state: in a run")
  assertEq(sent[#sent].canSkip, true, "state: the start delay can be skipped")
  -- O484: the run's own clock rides on every state, also in the start delay / pause where the floor clock is absent
  assertEq(sent[#sent].runLeft, ChaosTowerRunConfig.runTimeLimit, "state: the run's time left at the start")
  assertEq(sent[#sent].floorLeft, nil, "state: no floor clock in the start delay")
  local startLine = false
  for _, m in ipairs(w.msgs) do if m == "This run lasts at most 120 minutes." then startLine = true end end
  assertEq(startLine, true, "entry: one line tells the run limit")
  now = now + 5
  ChaosTowerRun.skip(w)
  assertEq(sent[#sent].runLeft, ChaosTowerRunConfig.runTimeLimit - 5, "state: the run's time left counts down with the floor state")
  assertEq(sent[#sent].canSkip, false, "state: a live floor cannot")
  assertEq(sent[#sent].floor, 1, "panel: floor")
  assertEq(sent[#sent].total, 4, "panel: monsters of the floor")
  assertEq(sent[#sent].remaining, 4, "panel: monsters left")
  assertEq(sent[#sent].floorLeft, 300, "panel: floor time left")
  assertEq(sent[#sent].nextIn, nil, "panel: no next-floor countdown while it is alive")
  local live = {}
  for i = 1, #created do local m = created[i]; if not m.removed and not m.dead then live[#live + 1] = m end end
  live[1].dead = true; registry["ChaosTowerMonsterDeath"].onDeath(live[1])
  assertEq(sent[#sent].remaining, 3, "panel: pushed on a kill")
  for i = 2, #live do live[i].dead = true; registry["ChaosTowerMonsterDeath"].onDeath(live[i]) end
  assertEq(sent[#sent].waiting, true, "panel: waiting after the clear")
  assertEq(sent[#sent].cleared, 1, "panel: cleared floors")
  assertEq(sent[#sent].nextIn, 6, "panel: countdown to the next floor")
  assertEq(sent[#sent].runLeft, ChaosTowerRunConfig.runTimeLimit - 5, "state: the run clock is sent in the pause between floors")
  assertEq(sent[#sent].remaining, 0, "panel: nothing left")
  ChaosTowerRun.leave(w)
  assertEq(sent[#sent].inRun, false, "state: left")
  assertEq(sent[#sent].runLeft, nil, "state: no run clock outside a run")
  -- without a run limit: no field, no start line
  local saveLimit = ChaosTowerRunConfig.runTimeLimit
  ChaosTowerRunConfig.runTimeLimit = 0
  local w2 = mkPlayer(27, "Wen", 300); players[27] = w2
  w2.sendExtendedOpcode = function(self, op, st) sent[#sent + 1] = st end
  ChaosTowerRun.start(w2)
  assertEq(sent[#sent].inRun, true, "no limit: in a run")
  assertEq(sent[#sent].runLeft, nil, "no limit: no run clock in the state")
  for _, m in ipairs(w2.msgs) do assert(not m:find("This run lasts", 1, true), "no limit: no start line") end
  ChaosTowerRun.leave(w2)
  ChaosTowerRunConfig.runTimeLimit = saveLimit
  -- O871 phase 3: the run leader's Ember Atlas density, elite and keyChance (off above: the floor of 4 as planned)
  dofile("data/scripts/chaos/emberatlas_core.lua")
  local E = ChaosEmberAtlasCore
  local saveEA = ChaosEmberAtlas
  ChaosEmberAtlas = {on = function() return true end, levers = function() return E.towerLevers({density = 25, keyChance = 50}) end,
    deepClear = function() return 0 end}
  local ea = mkPlayer(28, "Ember", 300); players[28] = ea
  ea.sendExtendedOpcode = function(self, op, st) sent[#sent + 1] = st end
  local before = #created
  ChaosTowerRun.start(ea)
  now = now + 5
  ChaosTowerRun.skip(ea)
  assertEq(sent[#sent].total, 5, "atlas on: 25% more of a floor of 4")
  local last = created[#created]
  assertEq(#created - before, 5, "atlas on: five monsters made")
  local seenMult
  local saveRolls = ChaosTowerBalanceCore.dropRolls
  ChaosTowerBalanceCore.dropRolls = function(cfg, floor, tier, rng, mult) seenMult = mult return {} end
  lootCallbacks[#lootCallbacks](last, {addItem = function() end})
  ChaosTowerBalanceCore.dropRolls = saveRolls
  assertEq(seenMult, 1.5, "atlas on: keyChance multiplies the tower drops")
  ChaosTowerRun.leave(ea)
  ChaosEmberAtlas = saveEA
  json = nil
end
-- ---- O276: the arena look. Every theme and layout variant: the group's start tiles and the whole spawn ring are open and
-- reachable, the exit lane is free, cover never touches the walls' lane, the look is the same every time, a slot is
-- repainted for a new run, and a tile of the map in the footprint refuses the build.
do
  local cfg = ChaosTowerRunConfig
  local AL = ChaosArenaLook
  local center = math.floor(cfg.inner / 2) + 1
  local floor = {}
  for _, t in ipairs(AL.rectTiles(1, 1, cfg.inner, cfg.inner)) do floor[AL.key(t.x, t.y)] = t end
  local seenThemes, covers = {}, 0
  for n = 1, #cfg.look.themes * cfg.look.variants do
    local look = ChaosTowerRun.look(n)
    seenThemes[look.theme] = true
    covers = covers + look.covers
    local reach = AL.reachable(floor, look.blocked, {x = center, y = center})
    for i = 0, 3 do
      assertEq(reach[AL.key(center + i % 2, center + math.floor(i / 2))] and true, true, "look " .. n .. ": start tile " .. i .. " open")
    end
    for dx = -cfg.spawnRadius, cfg.spawnRadius do
      for dy = -cfg.spawnRadius, cfg.spawnRadius do
        local k = AL.key(center + dx, center + dy)
        if math.max(math.abs(dx), math.abs(dy)) >= cfg.spawnMinDistance then
          assertEq(look.blocked[k] or reach[k], true, "look " .. n .. ": spawn ring tile reachable or solid " .. k)
        else
          assertEq(look.blocked[k], nil, "look " .. n .. ": nothing solid at the start " .. k)
        end
      end
    end
    for k, t in pairs(look.tiles) do
      assertEq(t.road and look.blocked[k] or nil, nil, "look " .. n .. ": the lane to the middle is free")
    end
    assertEq(ChaosTowerRun.look(n) == look, true, "look " .. n .. ": cached, the same every time")
  end
  assertEq(next(seenThemes) ~= nil, true, "themes used")
  assertEq(covers > 0, true, "the arenas have cover")
  -- a started run paints the slot and the spawn picker avoids solid pieces
  for _, p in pairs(players) do if ChaosTowerRun.isInside(p) then ChaosTowerRun.leave(p) end end
  local z = mkPlayer(40, "Zed"); players[40] = z
  assertEq(ChaosTowerRun.start(z), true, "look: a run starts on the painted arena")
  local runs0 = ChaosTowerRun._state()
  local slot, run
  for sl, r in pairs(runs0) do slot, run = sl, r end
  assertEq(run.look ~= nil, true, "the run holds its look")
  local gpos = Position(cfg.arenaBase.x + slot * cfg.slotSpacing + center, cfg.arenaBase.y + center, cfg.arenaBase.z)
  assertEq(Tile(gpos):getGround() ~= nil, true, "the middle has a ground")
  -- the walls are built wall pieces (a row, a column, the corners), never the cave rock piece 5648
  local function wallAt(dx, dy)
    local t = Tile(Position(cfg.arenaBase.x + slot * cfg.slotSpacing + dx, cfg.arenaBase.y + dy, cfg.arenaBase.z))
    local set = run.look.walls or AL.WALL_SETS[cfg.walls]
    for _, it in ipairs(t and t.items or {}) do
      if it.id == 5648 then return "rock" end
      for piece, rows in pairs(run.look.wallId and {} or set) do
        if type(rows) == "table" then for _, e in ipairs(rows) do if e[1] == it.id then return piece end end end
      end
      if run.look.wallId and it.id == run.look.wallId then return "single" end
    end
  end
  local last = cfg.inner + 1
  if run.look.wallId then
    assertEq(wallAt(center, 0), "single", "a theme with one wall id: that id")
  else
    assertEq(wallAt(center, 0), "horizontal", "north wall: a row piece")
    assertEq(wallAt(center, last), "horizontal", "south wall: a row piece")
    assertEq(wallAt(0, center), "vertical", "west wall: a column piece")
    assertEq(wallAt(last, center), "vertical", "east wall: a column piece")
    assertEq(wallAt(0, 0), "pole", "north-west corner: the pole")
    assertEq(wallAt(last, last), "corner", "south-east corner: the corner piece")
  end
  assertEq(wallAt(center, center), nil, "no wall in the middle")
  ChaosTowerRun.leave(z)
  -- a map tile inside an unbuilt slot refuses the build: the run does not start and nothing is left behind
  local savedBase = cfg.arenaBase
  cfg.arenaBase = {x = 5000, y = 5000, z = 7}
  ChaosTowerBuiltSlots[0] = nil
  Game.createTile(Position(5005, 5005, 7)) -- a tile of the map
  local y2 = mkPlayer(41, "Yan"); players[41] = y2
  assertEq(ChaosTowerRun.start(y2), false, "look: a footprint tile of the map refuses the build")
  assertEq(ChaosTowerRun.isInside(y2), false, "look: the refused run holds nobody")
  assertEq(Tile(Position(5001, 5001, 7)), nil, "look: nothing was built")
  cfg.arenaBase = savedBase
end
-- ---- O595: what the tester bots see, the tester rules, the close
do
  ChaosTowerBuiltSlots[0] = true -- slot 0 was built by the earlier tests: its tiles are ours
  local TKc = ChaosTowerCore
  local g = function(o) local a = {inRun = true, remaining = 4, pos = {x = 10, y = 10, z = 7}, reach = 5}; for k, v in pairs(o) do a[k] = v end; return TKc.guide(a) end
  assertEq(g({inRun = false}).mode, "wait", "guide: outside")
  assertEq(g({waiting = true, nextIn = 4, canSkip = true}).skip, true, "guide: between floors the skip is offered")
  assertEq(g({remaining = 0}).mode, "wait", "guide: a cleared floor waits")
  assertEq(g({}).mode, "wait", "guide: no monster, wait")
  local w = g({monster = {pos = {x = 20, y = 10, z = 7}}})
  assertEq(w.mode == "walk" and w.goal.x == 20 and w.area == "pack" and w.reach[2] == 5, true, "guide: far, walk to it")
  assertEq(g({monster = {pos = {x = 14, y = 12, z = 7}}}).mode, "fight", "guide: within 5 tiles, fight")
  assertEq(g({monster = {pos = {x = 11, y = 10, z = 7}, boss = true}}).area, "boss", "guide: the boss floor's monster is the boss area")

  Chaos.isTester = function(p) return p.tester == true end
  Chaos.notTesterSql = function() return "1=1" end
  dofile("data/scripts/chaos/testers_core.lua")
  ChaosTesters = {soloRefusal = function(group, free, reserve)
    local flags, any = {}, false
    for i, m in ipairs(group) do flags[i] = m.tester == true; any = any or flags[i] end
    if not any then return nil end
    local why = ChaosTestersCore.soloRefusal(flags, free, reserve)
    return why and ChaosTestersCore.CLOSED_TEXT[why] or nil
  end}
  Monster = function(id) return monsters[id] end
  local function mkT(id, name) local p = mkPlayer(id, name); p.tester = true; players[id] = p; return p end

  local t = mkT(300, "Tester Aaa")
  local pr = ChaosTowerRun.probe(t)
  assertEq(pr.inside, false, "probe: outside")
  assertEq(pr.level == 200 and pr.minLevel == 100 and pr.canEnter == true and pr.reserve == 4 and pr.floorGold == 50, true, "probe: outside facts")
  assertEq(ChaosTowerRun.testerClose(t), false, "close: a bot with no run")
  assertEq(ChaosTowerRun.start(t), true, "a tester starts a run")
  pr = ChaosTowerRun.probe(t)
  assertEq(pr.inside and pr.run.floor == 0 and pr.run.waiting and pr.run.players == 1 and pr.run.testers == 1, true, "probe: inside before floor 1, a run of testers only")
  assertEq(pr.guide.mode == "wait" and pr.guide.skip == true, true, "probe: the start delay may be skipped")
  advance(5000)
  local _, _, monsterRun = ChaosTowerRun._state()
  local n, at = 0, t.pos
  for id, r in pairs(monsterRun) do
    local m = monsters[id]
    n = n + 1
    local pos = Position(at.x + 2 + n * 3, at.y, at.z)
    m.getPosition = function() return pos end
    m.getHealth = function() return m.hp end
  end
  pr = ChaosTowerRun.probe(t)
  assertEq(pr.run.floor == 1 and pr.run.monsters == n and pr.run.remaining == n and pr.run.waiting == false and pr.run.nextBoss == false, true, "probe: floor 1 and its monsters")
  assertEq(pr.guide.mode == "fight" and pr.guide.goal.x == at.x + 5, true, "probe: the nearest monster is in reach: fight")
  assertEq(pr.run.floorLeft ~= nil and pr.run.floorLeft > 0, true, "probe: the floor clock")
  -- a tester run is no record of a player: the run is marked by who is in it
  local before = #recorded
  assertEq(ChaosTowerRun.testerClose(t), true, "close: the asker leaves")
  assertEq(ChaosTowerRun.isInside(t), false, "close: outside")
  assertEq(#recorded, before + 1, "close: the floors cleared are written (a tester's own row)")
  assertEq(ChaosTowerRun.testerClose(t), false, "close: twice does nothing")

  -- the arenas are the players' first
  local cfgT = ChaosTowerRunConfig
  local fillers = {}
  for i = 1, cfgT.maxSlots - cfgT.tester.reserve - 1 do
    local f = mkPlayer(400 + i, "Filler" .. i); players[400 + i] = f
    assertEq(ChaosTowerRun.start(f), true, "a player fills hall " .. i)
    fillers[#fillers + 1] = f
  end
  local t2 = mkT(310, "Tester Bbb")
  assertEq(ChaosTowerRun.start(t2), true, "a tester takes the last hall that leaves the reserve")
  ChaosTowerRun.testerClose(t2)
  local more = mkPlayer(499, "Filler499"); players[499] = more
  assertEq(ChaosTowerRun.start(more), true, "one more player: the reserve is down to 3 free")
  assertEq(ChaosTowerRun.start(t2), false, "a tester is refused when fewer than 4 would stay free")
  assertEq(t2.cancel, ChaosTestersCore.CLOSED_TEXT.reserve, "the refusal says the halls are the players'")
  local more2 = mkPlayer(498, "Filler498"); players[498] = more2
  assertEq(ChaosTowerRun.start(more2), true, "a player still enters while the reserve is kept for players")
  for _, f in ipairs(fillers) do ChaosTowerRun.leave(f) end
  ChaosTowerRun.leave(more); ChaosTowerRun.leave(more2)

  -- never mixed: a tester leads a party with a player in it
  local lead, mate = mkT(320, "Tester Ccc"), mkPlayer(321, "Ana"); players[321] = mate
  mate.pos = lead.pos
  lead.getParty = function() return {getLeader = function() return lead end, getMembers = function() return {mate} end} end
  mate.getParty = lead.getParty
  assertEq(ChaosTowerRun.start(lead), false, "a tester's party with a player is never made")
  assertEq(lead.cancel, ChaosTestersCore.CLOSED_TEXT.mixed, "the refusal says testers and players are never mixed")
  assertEq(ChaosTowerRun.isInside(mate), false, "the player was not taken along")
  lead.getParty = function() return nil end
  -- the boards and the season chest leave the testers out
  local f = io.open("data/scripts/chaos/infinitytower.lua", "r"); local src = f:read("*a"); f:close()
  assertEq(select(2, src:gsub("Chaos.notTesterSql%(\"p\"%)", "")), 2, "the window's board and the season ranking both filter the testers")
end
-- ---- nobody is taken out of another instance, nobody is put back into one, a /reload keeps the runs
do
  local where, areas = {}, {}
  Chaos.inAnyInstance = function(p) return where[p.id], where[p.id] and "a place" or nil end
  Chaos.instanceAt = function(p) return areas[p.x] end
  local r = mkPlayer(701, "Rhea"); players[701] = r
  r.pos = Position(31210, 30110, 7)
  where[701] = "rift"
  assertEq(ChaosTowerRun.start(r), false, "from inside a rift: refused")
  assertEq(r.cancel, "Rhea is inside another instance.", "the refusal names the character")
  assertEq(r.pos.x, 31210, "and it stays where it is")
  local s = mkPlayer(702, "Sol"); players[702] = s
  s.pos = r.pos
  s.getParty = function() return {getLeader = function() return s end, getMembers = function() return {r} end} end
  assertEq(ChaosTowerRun.start(s), false, "a party with a member inside a rift: refused")
  assertEq(s.cancel, "Rhea is inside another instance.", "the member is named")
  assert(not ChaosTowerRun.isInside(r) and not ChaosTowerRun.isInside(s), "nobody went in")
  s.getParty = function() return nil end
  -- a hideout is no run: its owner may start from it, but the room is torn down half a minute after he left
  where[702], areas[31210] = "hideout", "hideout"
  assertEq(ChaosTowerRun.start(s), true, "from a hideout: allowed")
  ChaosTowerRun.testerClose(s)
  assertEq(s.pos.x, 1, "the way out is the temple, not a room that may be somebody else's now")
  where[701], where[702] = nil, nil
  assertEq(ChaosTowerRun.start(r), true, "out of the rift: allowed")
  -- a /reload in the middle of the run
  local slotX, first = r.pos.x, ChaosTowerRun.activeRuns()
  dofile("data/scripts/chaos/infinitytower_run.lua")
  assertEq(ChaosTowerRun.activeRuns(), first, "the run is still known after a /reload")
  assert(ChaosTowerRun.isInside(r), "its player is still inside")
  s.pos = Position(10, 10, 7)
  assertEq(ChaosTowerRun.start(s), true, "a second group starts")
  assert(math.abs(s.pos.x - slotX) >= ChaosTowerRunConfig.inner, "in an arena of its own (" .. s.pos.x .. " next to " .. slotX .. ")")
  areas[31210] = nil
  ChaosTowerRun.testerClose(r)
  assertEq(r.pos.x, 31210, "the first player leaves to where it came from")
  ChaosTowerRun.testerClose(s)
  assertEq(ChaosTowerRun.activeRuns(), first - 1, "both arenas are free again")
  Chaos.inAnyInstance, Chaos.instanceAt = nil, nil
end
print("infinity tower run: other instances and /reload passed")
print("infinity tower run: tester probe and rules passed")
print("infinity tower run: next floor now passed")
print("infinity tower run: O144 floor health, rewards and drops passed")
print("infinity tower run: all asserts passed")
