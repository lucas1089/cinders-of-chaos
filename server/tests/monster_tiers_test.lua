-- Run from the server/ folder: luajit tests/monster_tiers_test.lua (or lua5.3; CI runs both)
-- monster_tiers.lua against a mocked engine that behaves like this one: onSpawn callbacks run before the placement, and
-- a monster gets its id only at the placement (getId() is 0 inside onSpawn). Natural rolls, boss tiers, the ambush on
-- a normal kill, ambush copies, forced tiers (ChaosApplyTier) and the rename callback at index -100.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
loadstring = loadstring or load
dofile("data/scripts/chaos/chaos_constants.lua")

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ---------------------------------------------------------------- mocked engine
local spawnCallbacks, creatureEvents, events, byId, messages = {}, {}, {}, {}, {}
local nextId = 0x40000000

local function registerCallback(self, index)
	local p = rawget(self, "_pending")
	rawset(self, "_pending", nil)
	if p[1] == "onSpawn" then
		spawnCallbacks[#spawnCallbacks + 1] = {fn = p[2], index = index or 0, order = #spawnCallbacks}
		table.sort(spawnCallbacks, function(a, b)
			if a.index ~= b.index then
				return a.index < b.index
			end
			return a.order < b.order
		end)
	end
end
-- `local cb = EventCallback; cb.onSpawn = fn; cb:register(index)`: the global collects one callback at a time
EventCallback = setmetatable({register = registerCallback}, {__newindex = function(t, k, v) rawset(t, "_pending", {k, v}) end})

function CreatureEvent(name)
	local ev = {name = name}
	function ev:register()
		creatureEvents[name] = self
	end
	return ev
end

function addEvent(fn, ms, ...)
	events[#events + 1] = {fn = fn, args = {...}, n = select("#", ...)}
end
local unpack = table.unpack or unpack
-- one pass over what is scheduled now (a modifier tick schedules the next one)
local function runEvents()
	local now = events
	events = {}
	for _, e in ipairs(now) do
		e.fn(unpack(e.args, 1, e.n))
	end
end

local function position(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function() end,
		getDistance = function(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end}
end

local spectators = {}
Game = {getSpectators = function() return spectators end}

-- types: maxHealth, boss flag
local types = {
	Dragon = {hp = 1000}, Rat = {hp = 20}, ["Dragon Lord"] = {hp = 1900},
	Vhalkareth = {hp = 50000, boss = true}, ["Blocked"] = {hp = 1000}
}

local function newMonster(typeName)
	local t = types[typeName]
	local mt = {name = function() return typeName end, isBoss = function() return t.boss or false end}
	local m = {id = 0, typeName = typeName, maxHealth = t.hp, health = t.hp, speed = 200, events = {}, order = {},
		outfit = {lookType = 34, lookShader = 0}, pos = position(0, 0, 0)}
	function m:getId() return self.id end
	function m:isMonster() return true end
	function m:isPlayer() return false end
	function m:getType() return mt end
	function m:getName() return self.shown or typeName end
	function m:rename(name) self.shown = name end
	function m:getMaster() return nil end
	function m:getMaxHealth() return self.maxHealth end
	function m:setMaxHealth(v) self.maxHealth = v end
	function m:getHealth() return self.health end
	function m:setHealth(v) self.health = v end
	function m:changeSpeed(d) self.speed = self.speed + d end
	function m:getOutfit()
		local o = {}
		for k, v in pairs(self.outfit) do
			o[k] = v
		end
		return o
	end
	function m:setOutfit(o) self.outfit = o end
	function m:getPosition() return self.pos end
	function m:registerEvent(name)
		if self.events[name] then
			return false
		end
		self.events[name] = true
		self.order[#self.order + 1] = name
		return true
	end
	function m:unregisterEvent(name)
		if not self.events[name] then
			return false
		end
		self.events[name] = nil
		return true
	end
	return m
end

-- onSpawn runs before the placement (id 0); the placement gives the id ("Blocked" never places)
function Game.createMonster(typeName, pos, extended, force)
	local m = newMonster(typeName)
	m.idInsideOnSpawn = {}
	for _, cb in ipairs(spawnCallbacks) do
		m.idInsideOnSpawn[#m.idInsideOnSpawn + 1] = m:getId()
		if cb.fn(m, pos, false, true) == false then
			return nil
		end
	end
	if typeName == "Blocked" then
		return nil
	end
	nextId = nextId + 1
	m.id = nextId
	m.pos = position(pos.x, pos.y, pos.z)
	byId[m.id] = m
	return m
end
function Creature(id) return byId[id] end
Monster = Creature

-- the engine's checkCreatures: think events of a placed monster (a copy of the list, as getCreatureEvents returns)
local function think(m)
	local list = {}
	for _, name in ipairs(m.order) do
		if m.events[name] and creatureEvents[name] and creatureEvents[name].onThink then
			list[#list + 1] = name
		end
	end
	for _, name in ipairs(list) do
		creatureEvents[name].onThink(m, 1000)
	end
end

local player = {isPlayer = function() return true end, isMonster = function() return false end, getId = function() return 7 end,
	sendTextMessage = function(self, kind, text) messages[#messages + 1] = text end,
	getPosition = function() return position(100, 100, 7) end,
	canSeeCreature = function() return true end}
spectators = {player}

-- a reload over a server that ran the old onSpawn roll: ChaosTierState is kept and holds an entry under id 0
ChaosTierState = {[0] = {tier = "rare", depth = 0, mods = {"blazing"}, step = 0}}
dofile("data/scripts/chaos/monster_tiers.lua")
local cfg = ChaosTierConfig
local state = ChaosTierState
eq(state[0], nil, "load: a stale entry under id 0 is dropped")

local function setChance(legendary, rare, magic)
	cfg.spawnChance = {legendary = legendary, rare = rare, magic = magic}
end
local function stateCount()
	local c = 0
	for _ in pairs(state) do
		c = c + 1
	end
	return c
end

-- ---------------------------------------------------------------- the mock itself
setChance(0, 0, 0)
local plain = Game.createMonster("Dragon", position(100, 100, 7), true, false)
check(#plain.idInsideOnSpawn > 0, "mock: onSpawn callbacks ran")
for i, id in ipairs(plain.idInsideOnSpawn) do
	eq(id, 0, "mock: id inside onSpawn callback " .. i)
end
check(plain:getId() ~= 0, "mock: placed monster has its id")

-- ---------------------------------------------------------------- natural roll
setChance(10000, 0, 0)
local legend = Game.createMonster("Dragon", position(101, 100, 7), true, false)
eq(state[0], nil, "natural roll: nothing kept under id 0")
eq(legend.maxHealth, 1000, "natural roll: not applied before the placement")
think(legend)
local s = state[legend:getId()]
check(s ~= nil, "natural roll: state under the placed id")
eq(s and s.tier, "legendary", "natural roll: tier")
eq(ChaosTierOf(legend), "legendary", "natural roll: ChaosTierOf")
check(s and #s.mods >= 3, "natural roll: legendary modifiers")
-- Vampiric and Regenerating never come together (two healing sources made a monster nobody could bring under 90%)
local both = 0
for i = 1, 300 do
	local m = Game.createMonster("Dragon", position(300 + i % 50, 100, 7), true, false)
	think(m)
	local st = state[m:getId()]
	local v, r = false, false
	for _, key in ipairs(st and st.mods or {}) do
		v = v or key == "vampiric"
		r = r or key == "regenerating"
	end
	if v and r then
		both = both + 1
	end
end
eq(both, 0, "natural roll: never Vampiric with Regenerating")
check(legend.maxHealth >= 6000, "natural roll: health multiplier")
check(legend.outfit.lookShader ~= 0, "natural roll: shader")
check(legend.events.ChaosTierDeath, "natural roll: death event")
check(legend.events.ChaosModTaken, "natural roll: modifier event")
check(not legend.events.ChaosTierRollLegendary, "natural roll: the roll event removes itself")
eq(messages[#messages], "A legendary Dragon appears!", "natural roll: announced at its place")
local ticked = false
for _, e in ipairs(events) do
	if e.args[1] == legend:getId() then
		ticked = true
	end
end
check(ticked, "natural roll: modifier tick scheduled for the placed id")
local hp = legend.maxHealth
think(legend)
eq(legend.maxHealth, hp, "natural roll: a second think changes nothing")

-- monster bar: the info answer carries the tier
local sent
Chaos.send = function(p, op, action, data) sent = {action = action, data = data} end
Chaos.decode = function() return {action = "query", data = {cid = legend:getId()}} end -- no json library here
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.tier, "legendary", "monster bar: tier")
eq(sent and sent.data.label, "Legendary", "monster bar: label")
check(sent and #sent.data.mods >= 3, "monster bar: modifiers")
eq(sent and sent.data.role, nil, "monster bar: no role outside a rift")
eq(sent and sent.data.level, nil, "monster bar: no level without the loot script")
-- O252: another floor, or a creature the player cannot see, gets no answer
sent = nil
local oldPos = legend.pos
legend.pos = position(101, 100, 8)
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent, nil, "monster bar: no answer for another floor")
legend.pos = oldPos
player.canSeeCreature = function() return false end
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent, nil, "monster bar: no answer for an unseen creature")
player.canSeeCreature = function() return true end
-- a rift guardian and an Omen guardian (rift.lua's run of the monster), the level from loot.lua
ChaosLoot = {monsterLevel = function(m) return 245.6 end}
ChaosRift = {monsterRun = {[legend:getId()] = {bossIds = {[legend:getId()] = true}}}}
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.role, "guardian", "monster bar: rift guardian")
eq(sent and sent.data.level, 245, "monster bar: level (legacy fallback, no monster_levels.lua)")
-- with monster_levels.lua the chip never prints the raw pool level (ChaosLoot.monsterLevel is half the hunting level
-- for a pool monster, a hunting level already for a waystone tier): "Lv 104" next to a name "[540]"
ChaosMonsterLevels = {estimate = function() return 491.2, true end}
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.level, 491, "monster bar: the hunting estimate of monster_levels.lua, not the pool level")
ChaosMonsterLevels = nil
legend.getDisplayLevel = function() return 491 end
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.level, 491, "monster bar: the nameplate (hunting) level wins")
-- the chip and the name come from one value: whatever the nameplate shows, the chip shows
for _, shown in ipairs({1, 104, 540, 2200}) do
	legend.getDisplayLevel = function() return shown end
	creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
	eq(sent and sent.data.level, shown, "monster bar: chip = nameplate level " .. shown)
end
legend.getDisplayLevel = function() return 0 end
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.level, 245, "monster bar: no nameplate level, the legacy fallback")
legend.getDisplayLevel = nil
ChaosRift.monsterRun[legend:getId()].omen = "storm"
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.role, "omen", "monster bar: omen guardian")
ChaosRift.monsterRun[legend:getId()] = {bossIds = {}}
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.role, nil, "monster bar: a rift pack monster has no role")
-- O1220: a marked mini boss
ChaosMarkMiniboss(legend)
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.role, "miniboss", "monster bar: a marked mini boss")
ChaosRift.monsterRun[legend:getId()] = {bossIds = {[legend:getId()] = true}}
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.role, "guardian", "monster bar: a rift guardian before a mini boss")
ChaosRift.monsterRun[legend:getId()] = nil
ChaosMinibossIds[legend:getId()] = nil
ChaosLoot.monsterLevel = function() error("no type") end
creatureEvents.ChaosTierQuery.onExtendedOpcode(player, ChaosOpcodes.monsterbar, "query")
eq(sent and sent.data.level, nil, "monster bar: a failing level is left out")
ChaosLoot, ChaosRift = nil, nil

-- the tier damages (O462): a hit from the legendary is x1.70 (or more: the modifiers multiply on top)
local dmg = creatureEvents.ChaosTierHit.onHealthChange({isPlayer = function() return false end}, legend, -100, 1, 0, 1, 0)
check(dmg <= -170, "natural roll: damage multiplier")
-- the mana shield part (manashield.lua): the same multiplier; the rest of a hit the mana event scaled stays as it is
local tierShield = ChaosManaShield.providers.tiers
local manaPart = tierShield.hit(player, legend, 100)
check(manaPart and manaPart >= 170 and manaPart == -dmg, "mana shield part: the same multiplier")
local shieldTarget = {isPlayer = function() return false end, getId = function() return 8 end}
ChaosManaShield.mark(8, legend:getId(), ChaosManaShield.now(), {"tiers"})
eq(creatureEvents.ChaosTierHit.onHealthChange(shieldTarget, legend, -40, 1, 0, 1, 0), -40,
	"the rest of a mana shield hit is not scaled again")
check(creatureEvents.ChaosTierHit.onHealthChange(shieldTarget, legend, -40, 1, 0, 1, 0) <= -68, "the next hit is")

-- ---------------------------------------------------------------- normal kills still bring ambushes after a roll
setChance(0, 0, 0)
local normal = Game.createMonster("Dragon", position(102, 100, 7), true, false)
think(normal)
eq(ChaosTierOf(normal), "normal", "normal spawn: normal")
check(normal.events.ChaosTierDeath, "normal spawn after a tiered one: death event (ambush on kill)")
cfg.ambush.normal = 10000
local before = stateCount()
events = {}
creatureEvents.ChaosTierDeath.onDeath(normal, nil, player, player)
runEvents()
local copy = byId[nextId]
check(copy ~= normal and copy.typeName == "Dragon", "ambush: a copy is created")
local cs = state[copy:getId()]
check(cs ~= nil and cs.tier ~= "normal", "ambush: copy tiered under its id")
eq(cs and cs.depth, 1, "ambush: depth")
eq(state[0], nil, "ambush: nothing under id 0")
eq(stateCount(), before + 1, "ambush: one new tier state")
think(copy)
eq(state[copy:getId()], cs, "ambush: no natural roll on top of the copy's tier")

-- O187 ("the Marked Cutthroat keeps reviving"): no ambush copy inside a running Vocation Trial chamber, and no tier for one of
-- its monsters (the trial counts its own kills; an uncounted copy of the mark stood next to the corpse)
do
	local chamber = position(9100, 9100, 7)
	ChaosTrials = {
		runAt = function(pos) return pos.x == 9100 and {} or nil end,
		isTrialMonster = function(m) return m.trialMonster == true end
	}
	cfg.ambush.normal = 10000
	local inTrial = Game.createMonster("Dragon", chamber, true, false)
	think(inTrial)
	events = {}
	local made = nextId
	creatureEvents.ChaosTierDeath.onDeath(inTrial, nil, player, player)
	runEvents()
	eq(nextId, made, "O187: a kill inside a running trial brings no ambush copy")
	-- the same kill outside a trial still does
	local outside = Game.createMonster("Dragon", position(9200, 9100, 7), true, false)
	think(outside)
	events = {}
	creatureEvents.ChaosTierDeath.onDeath(outside, nil, player, player)
	runEvents()
	check(nextId > made, "O187: a kill outside a trial still brings an ambush")
	-- a copy queued before a trial opened on that tile is dropped at its 600 ms delay
	local early = Game.createMonster("Dragon", position(9200, 9300, 7), true, false)
	think(early)
	events = {}
	creatureEvents.ChaosTierDeath.onDeath(early, nil, player, player)
	made = nextId
	ChaosTrials.runAt = function() return {} end -- the trial opens before the delay is over
	runEvents()
	eq(nextId, made, "O187: an ambush queued before the trial opened is dropped at its delay")
	-- a monster the trial made is not eligible for a tier
	local thrall = Game.createMonster("Dragon", position(9300, 9100, 7), true, false)
	thrall.trialMonster = true
	think(thrall)
	eq(state[thrall:getId()], nil, "O187: a trial monster never gets a tier")
	ChaosTrials = nil
	cfg.ambush.normal = 400
end

-- V12 (seen in a client 2026-11-25): no ambush copy inside the Infinity Tower arena (a level 11 Orc Warrior copy stood among
-- the floor 2 monsters of level 122, uncounted by the run)
do
	ChaosTowerRun = {inArena = function(pos) return pos.x == 9500 end}
	cfg.ambush.normal = 10000
	local inTower = Game.createMonster("Dragon", position(9500, 9100, 7), true, false)
	think(inTower)
	events = {}
	local made = nextId
	creatureEvents.ChaosTierDeath.onDeath(inTower, nil, player, player)
	runEvents()
	eq(nextId, made, "V12: a kill inside the tower brings no ambush copy")
	local outside = Game.createMonster("Dragon", position(9600, 9100, 7), true, false)
	think(outside)
	events = {}
	made = nextId
	creatureEvents.ChaosTierDeath.onDeath(outside, nil, player, player)
	runEvents()
	check(nextId > made, "V12: a kill outside the tower still brings an ambush")
	-- a copy queued for a tile that is in the tower at its delay is dropped
	local early = Game.createMonster("Dragon", position(9700, 9300, 7), true, false)
	think(early)
	events = {}
	creatureEvents.ChaosTierDeath.onDeath(early, nil, player, player)
	made = nextId
	ChaosTowerRun.inArena = function() return true end
	runEvents()
	eq(nextId, made, "V12: an ambush whose tile is in the tower at its delay is dropped")
	ChaosTowerRun = nil
	cfg.ambush.normal = 400
end

-- pack combat (pace.lua): the ambush chance of a paced monster x its loot factor, and its copy is marked for the layer
do
	local marked = {}
	ChaosPace = {
		isPaced = function(m) return m == normal end,
		lootMultOf = function() return 0.2 end,
		mark = function(m) marked[#marked + 1] = m return m end
	}
	cfg.ambush.normal = 2000 -- 20% x 0.2 = 4%
	local realRandom = math.random
	local rolls = {}
	math.random = function(a, b)
		if a == 10000 and not b then
			rolls[#rolls + 1] = true
			return 500 -- 5%: under 20%, over 4%
		end
		if b then
			return realRandom(a, b)
		end
		return a and realRandom(a) or realRandom()
	end
	events = {}
	local n0 = nextId
	creatureEvents.ChaosTierDeath.onDeath(normal, nil, player, player)
	runEvents()
	eq(nextId, n0, "pace: a 5% roll misses the paced 4% ambush")
	math.random = function(a, b)
		if a == 10000 and not b then
			return 300 -- 3%: under 4%
		end
		if b then
			return realRandom(a, b)
		end
		return a and realRandom(a) or realRandom()
	end
	events = {}
	creatureEvents.ChaosTierDeath.onDeath(normal, nil, player, player)
	runEvents()
	check(nextId == n0 + 1, "pace: a 3% roll hits")
	eq(marked[1], byId[nextId], "pace: the copy of a paced monster is marked")
	-- an unpaced monster keeps the full chance and its copy is not marked
	marked = {}
	ChaosPace.isPaced = function() return false end
	math.random = function(a, b)
		if a == 10000 and not b then
			return 500
		end
		if b then
			return realRandom(a, b)
		end
		return a and realRandom(a) or realRandom()
	end
	events = {}
	creatureEvents.ChaosTierDeath.onDeath(normal, nil, player, player)
	runEvents()
	eq(nextId, n0 + 2, "pace: unpaced monster, 5% under 20% hits")
	eq(#marked, 0, "pace: unpaced copy not marked")
	math.random = realRandom
	ChaosPace = nil
	cfg.ambush.normal = 10000
end

-- ---------------------------------------------------------------- forced tier wins over the natural roll
setChance(10000, 0, 0)
local forced = Game.createMonster("Dragon", position(103, 100, 7), true, false)
check(ChaosApplyTier(forced, "magic"), "forced: applied")
local fhp = forced.maxHealth
think(forced)
eq(ChaosTierOf(forced), "magic", "forced: keeps the forced tier")
eq(forced.maxHealth, fhp, "forced: no second health multiplier")

-- ---------------------------------------------------------------- bosses, skip list, small monsters, failed placement
setChance(10000, 0, 0)
local boss = Game.createMonster("Vhalkareth", position(104, 100, 7), true, false)
think(boss)
eq(ChaosTierOf(boss), "boss", "boss: boss tier")
check(not state[boss:getId()] or #state[boss:getId()].mods == 0, "boss: no modifiers (O696, bossMods off)")
-- O1220: a boss is pushed to the players in view by its think, once in 15 s
do
	local fresh = Game.createMonster("Vhalkareth", position(104, 102, 7), true, false)
	check(fresh.events.ChaosBossLabel, "boss: has the label event")
	check(not legend.events.ChaosBossLabel, "a legendary monster has none")
	local pushed, oldSend, oldSpec = 0, Chaos.send, Game.getSpectators
	Chaos.send = function(p, op, action, data)
		if op == ChaosOpcodes.monsterbar and data.cid == fresh:getId() and data.tier == "boss" then pushed = pushed + 1 end
	end
	Game.getSpectators = function() return {player} end
	for _ = 1, 5 do creatureEvents.ChaosBossLabel.onThink(fresh, 1000) end
	eq(pushed, 1, "boss: its info is sent once to a player in view")
	Chaos.send, Game.getSpectators = oldSend, oldSpec
end
-- the old switch still works when a config turns it on
cfg.bossMods = true
local boss2 = Game.createMonster("Vhalkareth", position(104, 101, 7), true, false)
think(boss2)
check(state[boss2:getId()] and #state[boss2:getId()].mods >= 4, "boss: modifiers under its id with bossMods on")
cfg.bossMods = false

cfg.skip["dragon lord"] = true
local skipped = Game.createMonster("Dragon Lord", position(105, 100, 7), true, false)
think(skipped)
eq(state[skipped:getId()], nil, "skip list: no tier")
-- training monsters (names with "train" or "dummy") never get a tier
eq(ChaosTierIsSkipped("Training Dummy"), true, "a dummy is skipped")
eq(ChaosTierIsSkipped("Salamander Trainer"), true, "a trainer is skipped")
eq(ChaosTierIsSkipped("Dragon Lord"), true, "the exact skip list still works")
eq(ChaosTierIsSkipped("Rotworm"), false, "a normal monster is not skipped")
check(not skipped.events.ChaosTierDeath, "skip list: no ambush death event")
cfg.skip["dragon lord"] = nil

local rat = Game.createMonster("Rat", position(106, 100, 7), true, false)
think(rat)
eq(state[rat:getId()], nil, "below minMaxHealth: no tier")

local count0 = stateCount()
eq(Game.createMonster("Blocked", position(107, 100, 7), true, false), nil, "failed placement: nil")
eq(stateCount(), count0, "failed placement: no tier state")
eq(state[0], nil, "failed placement: nothing under id 0")

-- ---------------------------------------------------------------- shown names (rename callback at -100 runs first)
setChance(10000, 0, 0)
messages = {}
local named = Chaos.createMonsterNamed("Dragon", position(108, 100, 7), true, false, "Abyssal Gazer")
eq(named:getName(), "Abyssal Gazer", "shown name: renamed before the placement")
think(named)
eq(ChaosTierOf(named), "legendary", "shown name: rolled by its type")
eq(messages[#messages], "A legendary Abyssal Gazer appears!", "shown name: announced under the shown name")
eq(state[0], nil, "end: nothing ever under id 0")

-- ---------------------------------------------------------------- spawn chance multipliers (capped)
eq(cfg.maxSpawnMult, 3.0, "spawn multiplier cap")
eq(ChaosTierSpawnMult(position(100, 100, 7)), 1, "no event: x1")
local dayBonus = 2.0 * 1.5 -- Chaos Rift day x Champions' Week (ChaosEvents.bonus multiplies them)
ChaosEvents = {bonus = function(kind) return kind == "tierChance" and dayBonus or 1 end}
ChaosWorldEvents = {tierMult = function() return 3.0 end} -- Chaos Storm
eq(ChaosTierSpawnMult(position(100, 100, 7)), 3.0, "2 x 1.5 x 3 = 9x capped at 3x")
dayBonus = 1.5
ChaosWorldEvents = nil
eq(ChaosTierSpawnMult(position(100, 100, 7)), 1.5, "below the cap: unchanged")
-- the roll uses it: magic 600 x 3 = 1800 of 10000; a roll of 1801 stays normal under the 9x stack
dayBonus = 3.0
ChaosWorldEvents = {tierMult = function() return 3.0 end}
setChance(0, 0, 600)
local realRandom = math.random
local function rollAt(v)
	math.random = function(a, b)
		if a == 10000 and b == nil then
			return v
		elseif a == nil then
			return realRandom()
		elseif b == nil then
			return realRandom(a)
		end
		if b then
			return realRandom(a, b)
		end
		return a and realRandom(a) or realRandom()
	end
end
rollAt(1801)
local capped = Game.createMonster("Dragon", position(109, 100, 7), true, false)
think(capped)
eq(ChaosTierOf(capped), "normal", "a roll above 600 x 3 stays normal")
rollAt(1800)
local magic = Game.createMonster("Dragon", position(110, 100, 7), true, false)
think(magic)
eq(ChaosTierOf(magic), "magic", "a roll at 600 x 3 is magic")
math.random = realRandom
ChaosEvents, ChaosWorldEvents = nil, nil

-- ---------------------------------------------------------------- Reflective (O433 phase 25)
-- 15% of the damage that lands comes back onto the player who hit, as it was dealt: no attacker (the monster's tier, rift,
-- party and guardian multipliers scale the hits of a monster attacker, and a legendary guardian sent a 30k hit back as 16.9k
-- onto a 10k player), and the overkill of a hit is not reflected
do
	local sent = {}
	local realDo = doTargetCombatHealth
	doTargetCombatHealth = function(attacker, target, ctype, min, max, effect)
		sent[#sent + 1] = {attacker = attacker, target = target, ctype = ctype, min = min, max = max}
	end
	local refl = Game.createMonster("Dragon", position(120, 100, 7), true, false)
	state[refl:getId()] = {tier = "legendary", depth = 0, mods = {"reflective"}, step = 0}
	local hitter = {isPlayer = function() return true end, isMonster = function() return false end, getId = function() return 9 end}
	local taken = creatureEvents.ChaosModTaken
	check(taken ~= nil, "reflective: the modifier event exists")
	-- a hit the monster survives: 15% of all of it
	local p1, t1, s1, st1 = taken.onHealthChange(refl, hitter, -400, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(#sent, 1, "reflective: one reflected hit")
	eq(sent[1] and sent[1].attacker, 0, "reflective: no attacker, so no monster multiplier applies")
	eq(sent[1] and sent[1].target, hitter, "reflective: the hitter takes it")
	eq(sent[1] and sent[1].min, -60, "reflective: 15% of a 400 hit")
	eq(sent[1] and sent[1].max, -60, "reflective: the same maximum")
	eq(p1, -400, "reflective: the hit itself is not changed")
	-- overkill: a 30000 hit on a monster with 1000 health sends back 15% of the 1000 that landed
	sent = {}
	taken.onHealthChange(refl, hitter, -30000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(sent[1] and sent[1].min, -150, "reflective: overkill is not reflected (30000 on 1000 health sends back 150)")
	-- a split hit (physical and elemental) counts both parts, capped by the health left
	sent = {}
	refl:setHealth(100)
	taken.onHealthChange(refl, hitter, -300, COMBAT_PHYSICALDAMAGE, -700, COMBAT_FIREDAMAGE, 0)
	eq(sent[1] and sent[1].min, -15, "reflective: capped by the health that was left (100 health, 15 back)")
	-- nothing from a monster hit, a heal or a hit that rounds to nothing
	sent = {}
	taken.onHealthChange(refl, {isPlayer = function() return false end, isMonster = function() return true end}, -400, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	refl:setHealth(1000)
	taken.onHealthChange(refl, hitter, -6, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(#sent, 0, "reflective: a monster's hit and a 6 point hit reflect nothing")
	doTargetCombatHealth = realDo
end

-- ---------------------------------------------------------------- Reflective cap (O483)
-- the reflected amount of ONE hit is at most perHit (10%) x the attacker's pool, and what one character gets back in one second at
-- most perSecond (25%) x the pool; the pool is the maximum health, plus the maximum mana while a mana shield is up. The 15% stays.
do
	local sent = {}
	local realDo, realMtime = doTargetCombatHealth, os.mtime
	doTargetCombatHealth = function(attacker, target, ctype, min, max, effect)
		sent[#sent + 1] = {attacker = attacker, target = target, min = min, max = max}
	end
	local now = 1000000
	os.mtime = function() return now end
	local refl = Game.createMonster("Dragon", position(140, 100, 7), true, false)
	state[refl:getId()] = {tier = "legendary", depth = 0, mods = {"reflective"}, step = 0}
	refl.maxHealth, refl.health = 5000000, 5000000
	local function victim(id, maxHp, maxMana, shield)
		return {isPlayer = function() return true end, isMonster = function() return false end, getId = function() return id end,
			getMaxHealth = function() return maxHp end, getMaxMana = function() return maxMana end,
			hasCondition = function(_, c) return c == CONDITION_MANASHIELD and shield end}
	end
	local taken = creatureEvents.ChaosModTaken
	local cfgR = ChaosTierConfig
	eq(cfgR.reflectShare, 0.15, "reflect cap: the share stays 15%")
	check(cfgR.reflectCap.enabled == true and cfgR.reflectCap.perHit == 0.10 and cfgR.reflectCap.perSecond == 0.25, "reflect cap: the numbers")

	-- one big hit: 15% of 100000 is 15000, the cap says 10% of a 3035 pool
	local p1 = victim(501, 3035, 1040, false)
	local a = taken.onHealthChange(refl, p1, -100000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(#sent, 1, "reflect cap: one reflected hit")
	eq(sent[1] and sent[1].min, -303, "reflect cap: 10% of the 3035 pool, not 15% of the hit")
	eq(sent[1] and sent[1].target, p1, "reflect cap: the hitter takes it")
	eq(sent[1] and sent[1].attacker, 0, "reflect cap: still no attacker")
	eq(a, -100000, "reflect cap: the hit on the monster itself is not changed")
	-- a small hit is as before
	now = now + 5000
	sent = {}
	taken.onHealthChange(refl, p1, -400, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(sent[1] and sent[1].min, -60, "reflect cap: a 400 hit still comes back as 60")
	-- a mana shield up: the pool is health + mana
	now = now + 5000
	sent = {}
	local p2 = victim(502, 3035, 1040, true)
	taken.onHealthChange(refl, p2, -100000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(sent[1] and sent[1].min, -407, "reflect cap: mana shield up, 10% of 4075")
	-- a burst of big hits: at most 25% of the pool in the second, however many
	now = now + 5000
	sent = {}
	local p3 = victim(503, 10000, 0, false)
	local total = 0
	for i = 1, 20 do
		now = now + 40
		taken.onHealthChange(refl, p3, -100000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	end
	for _, x in ipairs(sent) do
		total = total - x.min
	end
	eq(total, 2500, "reflect cap: 20 big hits in under a second send back 25% of the pool in all")
	eq(#sent, 3, "reflect cap: 1000, 1000, then the 500 that is left")
	-- the second is over: the room is back
	now = now + 1000
	sent = {}
	taken.onHealthChange(refl, p3, -100000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(sent[1] and sent[1].min, -1000, "reflect cap: a second later a full per hit amount again")
	-- the window is per character: another player has his own room
	sent = {}
	local p4 = victim(504, 10000, 0, false)
	taken.onHealthChange(refl, p4, -100000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(sent[1] and sent[1].min, -1000, "reflect cap: the room of one character is not the room of another")
	-- the switch
	now = now + 5000
	sent = {}
	cfgR.reflectCap.enabled = false
	taken.onHealthChange(refl, p1, -100000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(sent[1] and sent[1].min, -15000, "reflect cap: switched off, the plain 15%")
	cfgR.reflectCap.enabled = true
	-- a hit that rounds to nothing leaves no entry behind
	now = now + 5000
	sent = {}
	taken.onHealthChange(refl, victim(505, 3035, 0, false), -3, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, 0)
	eq(#sent, 0, "reflect cap: nothing to send back")
	check(ChaosReflectLog[505] == nil, "reflect cap: no log entry for a character who got nothing")
	doTargetCombatHealth, os.mtime = realDo, realMtime
end

-- ---------------------------------------------------------------- the rank table (O462)
-- health x2.48 / x4.90 / x7.98 (before: 2.0 / 3.5 / 6.0), damage x1.30 / x1.50 / x1.70 (before: 1.25 / 1.5 / 2.0)
do
	local want = {magic = {2.48, 1.30}, rare = {4.90, 1.50}, legendary = {7.98, 1.70}}
	for tier, w in pairs(want) do
		eq(ChaosTiers[tier].hp, w[1], "rank table: " .. tier .. " health")
		eq(ChaosTiers[tier].damage, w[2], "rank table: " .. tier .. " damage")
		-- a forced tier on a 1000 health monster: the health is x hp (x1.6 more with Juggernaut)
		local m = Game.createMonster("Dragon", position(130, 100, 7), true, false)
		check(ChaosApplyTier(m, tier), "rank table: " .. tier .. " applied")
		local mods = state[m:getId()].mods
		local juggernaut = false
		for _, key in ipairs(mods) do
			juggernaut = juggernaut or key == "juggernaut"
		end
		local expected = math.floor(1000 * w[1])
		if juggernaut then
			expected = math.floor(expected * 1.6)
		end
		check(math.abs(m.maxHealth - expected) <= 1, "rank table: " .. tier .. " health of a 1000 monster " .. m.maxHealth .. " ~ " .. expected)
		-- the hit: no modifiers of its own, a 1000 hit on a creature that is no player
		state[m:getId()].mods = {}
		state[m:getId()]._set = nil
		local v = creatureEvents.ChaosTierHit.onHealthChange({isPlayer = function() return false end}, m, -1000, 1, 0, 1, 0)
		check(math.abs(v + 1000 * w[2]) <= 1, "rank table: " .. tier .. " hit " .. v .. " ~ " .. -1000 * w[2])
	end
end

-- audit regression: ChaosModTaken ignores COMBAT_HEALING (does not scale heal or trigger Reflective)
do
	local sent = {}
	local realDo = doTargetCombatHealth
	doTargetCombatHealth = function(attacker, target, ctype, min, max, effect)
		sent[#sent + 1] = {attacker = attacker, target = target, min = min, max = max}
	end
	local m = Game.createMonster("Dragon", position(150, 100, 7), true, false)
	state[m:getId()] = {tier = "legendary", depth = 0, mods = {"reflective", "stoneskin"}, step = 0}
	local hitter = {isPlayer = function() return true end, isMonster = function() return false end, getId = function() return 99 end}
	local taken = creatureEvents.ChaosModTaken
	local p1, t1, s1, st1 = taken.onHealthChange(m, hitter, 500, COMBAT_HEALING, 0, COMBAT_NONE, 0)
	eq(p1, 500, "COMBAT_HEALING amount unchanged")
	eq(t1, COMBAT_HEALING, "COMBAT_HEALING type unchanged")
	eq(#sent, 0, "COMBAT_HEALING does not trigger Reflective")
	doTargetCombatHealth = realDo
end

print(string.format("monster tiers tests: %d checks, %d failed", count, failures))
if failures > 0 then
	os.exit(1)
end
