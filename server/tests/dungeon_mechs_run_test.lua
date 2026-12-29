-- Run from the server/ folder: luajit tests/dungeon_mechs_run_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- A run of a generated dungeon with its mechanism (O1173, O1182) through the real files: dungeons.lua (queue, startRun, tick, stallCheck, probe),
-- dungeon_mechs.lua and dungeons_core.lua, on the real generated maps against a mocked engine. The gate that holds and gives way, the boss
-- chest's level limit told at the entry, and a bot that only follows the guide and finishes each mechanism.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z][A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what) ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

-- ------------------------------------------------------------------ engine mocks
local function eventMock()
	return function()
		return setmetatable({}, {__index = function() return function() end end})
	end
end
CreatureEvent, GlobalEvent, TalkAction, Action, MoveEvent = eventMock(), eventMock(), eventMock(), eventMock(), eventMock()
EventCallback = setmetatable({}, {__index = function() return function() end end})
local clockMs = 2000000000
os.mtime = function() return clockMs end
os.time = function() return math.floor(clockMs / 1000) end -- luacheck: ignore
local queue = {}
addEvent = function(fn, ms, ...)
	queue[#queue + 1] = {fn = fn, at = clockMs + (ms or 0), args = {...}, n = select("#", ...)}
	return #queue
end
stopEvent = function() end
local unpack = table.unpack or unpack
local function advance(ms)
	local limit = clockMs + ms
	while true do
		local best, bi
		for i, q in ipairs(queue) do
			if q.at <= limit and (not best or q.at < best.at) then
				best, bi = q, i
			end
		end
		if not best then
			break
		end
		table.remove(queue, bi)
		clockMs = math.max(clockMs, best.at)
		best.fn(unpack(best.args, 1, best.n))
	end
	clockMs = limit
end
local function P(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function() end}
end
Position = P
db = {query = function() return true end, storeQuery = function() return nil end, escapeString = function(s) return "'" .. s .. "'" end}
result = {free = function() end}
local creatures, nextId = {}, 1000
local temple = P(32369, 32241, 7)
local function newCreature(name, pos, isPlayer, level)
	nextId = nextId + 1
	local c = {id = nextId, name = name, pos = pos, msgs = {}, hp = 1000, maxHp = 1000, level = level or 800}
	function c:getId() return self.id end
	function c:getGuid() return self.id end
	function c:getName() return self.name end
	function c:getPosition() return self.pos end
	function c:teleportTo(q) self.pos = P(q.x, q.y, q.z) end
	function c:isPlayer() return isPlayer end
	function c:isMonster() return not isPlayer end
	function c:getMaster() return nil end
	function c:getHealth() return self.hp end
	function c:getMaxHealth() return self.maxHp end
	function c:setHealth(v) self.hp = v end
	function c:setMaxHealth(v) self.maxHp = v end
	function c:addHealth() end
	function c:setDropLoot() end
	function c:remove() creatures[self.id] = nil end
	function c:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
	function c:sendCancelMessage(t) self.msgs[#self.msgs + 1] = t end
	function c:popupFYI(t) self.msgs[#self.msgs + 1] = t end
	function c:say() end
	function c:registerEvent() end
	function c:unregisterEvent() end
	function c:getLevel() return self.level end
	function c:getStorageValue() return -1 end
	function c:setStorageValue() end
	function c:isPzLocked() return false end
	function c:hasCondition() return false end
	function c:getTown() return {getTemplePosition = function() return temple end} end
	function c:getLastLogout() return os.time() end
	function c:sendExtendedOpcode() end
	creatures[c.id] = c
	return c
end
function Monster(id)
	local c = creatures[id]
	return c and c:isMonster() and c or nil
end
local things = {}
local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
Game = {getPlayers = function()
	local l = {}
	for _, c in pairs(creatures) do
		if c:isPlayer() then l[#l + 1] = c end
	end
	return l
end, getSpectators = function(c, _, _, rx1, rx2, ry1, ry2)
	local l = {}
	for _, cr in pairs(creatures) do
		local q = cr.pos
		if q.z == c.z and q.x >= c.x - rx1 and q.x <= c.x + rx2 and q.y >= c.y - ry1 and q.y <= c.y + ry2 then
			l[#l + 1] = cr
		end
	end
	return l
end, createItem = function(id, _, pos)
	local item = {id = id}
	function item:getId() return self.id end
	function item:setActionId(a) self.aid = a end
	function item:remove() things[key(pos)] = nil end
	things[key(pos)] = item
	return item
end}
function Tile(pos)
	return {getGround = function() return {} end, hasFlag = function() return false end, getItemById = function(_, id)
		local t = things[key(pos)]
		return t and t.id == id and t or nil
	end, getThingIndex = function(_, item) return item and 1 or -1 end}
end
ItemType = function(id) return {getId = function() return id end, getClientId = function() return id + 7 end} end

MonsterType = function() return nil end

-- ------------------------------------------------------------------ the dungeons, from the real config and generator
DUNGEON_SYSTEM = {CooldownTime = 3600, Dungeons = {}}
dofile("data/scripts/chaos/chaos_constants.lua")
local sent = {}
Chaos.send = function(p, _, action, data) sent[#sent + 1] = {p = p, action = action, data = data} return true end
Chaos.decode = function(b) return b end
Chaos.select = function() return {} end
Chaos.isMultiClient = function() return false end
Chaos.limited = function() return false end
Chaos.heal = function() end
dofile("data/scripts/chaos/areagen_core.lua")
dofile("data/lib/chaos_dark_tiles.lua")
ChaosAreaGen = {scaled = {}, pointOf = {}, spawnPoint = function(point)
	return newCreature(point.name or point.monster, P(point.x, point.y, point.z), false)
end}
local X = dofile("data/scripts/chaos/dungeon_mechs.lua")
dofile("data/scripts/chaos/dungeons.lua")
local D, cfg, need = ChaosDungeons, X.config, Chaos.dungeons.progressNeeded
local ag = dofile("data/scripts/chaos/areagen_config.lua")
local entries, cleared = {}, {}
for _, def in ipairs(ag.areas) do
	if def.dungeon and cfg.areas[def.id] then
		local m = ChaosAreaGenCore.generate(ag, def, {})
		local d = def.dungeon
		entries[def.id] = {def = def, model = m}
		DUNGEON_SYSTEM.Dungeons[d.id] = {Name = def.name, NeedLevel = true, Level = d.level, DungeonTime = d.time, DungeonPos = P(m.arrival.x, m.arrival.y, m.arrival.z),
			FromPos = {x = m.origin.x, y = m.origin.y, z = m.origin.z}, ToPos = {x = m.origin.x + m.w - 1, y = m.origin.y + m.h - 1, z = m.origin.z + (def.floors or 1) - 1}}
		Chaos.dungeons.extra[d.id] = {title = d.title, bossName = def.boss.name:lower(), entry = entries[def.id], chestUpTo = d.chest and d.chest.upTo,
			bossShown = def.boss.name, chest = d.chest,
			bossHealth = d.bossHealth, trashHealth = d.trashHealth,
			populate = function()
				for _, s in ipairs(m.spawns) do
					for _ = 1, s.count do
						newCreature(s.monster, P(s.x, s.y, s.z), false)
					end
				end
			end, unlock = function() newCreature(def.boss.name, P(m.boss.x, m.boss.y, m.boss.z), false) end,
			onClear = function(p, info) cleared[p:getId()] = info end}
	end
end

local function enter(area, level)
	creatures, things, sent = {}, {}, {}
	local def = entries[area].def
	local p = newCreature("Hero", P(temple.x, temple.y, temple.z), true, level or 3000)
	local joined, why = D.queueJoin(p, def.dungeon.id, 1)
	ok(joined, area .. ": the queue takes the player (" .. tostring(why) .. ")")
	advance(9000)
	ok(ChaosDungeonIsInside(p), area .. ": the run is on")
	return p, X.live[def.dungeon.id]
end
local function mates(s) -- the run's own monsters that the mechanism does not own
	local mine, out = {}, {}
	for _, id in ipairs(s.made) do mine[id] = true end
	for _, c in pairs(creatures) do
		if c:isMonster() and not mine[c.id] then out[#out + 1] = c end
	end
	return out
end
local function kill(s, count)
	local list = mates(s)
	for i = 1, math.min(count, #list) do list[i]:remove() end
end
local function said(p, text)
	for _, t in ipairs(p.msgs) do
		if t:find(text, 1, true) then return true end
	end
	return false
end
local function leave(p)
	p.pos = P(temple.x, temple.y, temple.z)
	advance(4000)
	ok(not ChaosDungeonIsInside(p), "out again")
end
local function pull(p, spot) X.onUse(p, nil, P(spot.x, spot.y, spot.z)) end
local wait = cfg.yieldSeconds * 1000

-- 1. the kills are enough, the mechanism is not: more kills do not start the wait again
do
	local p, s = enter("vault")
	local total = D.probe(p).run.total
	kill(s, math.ceil(total * need / 100))
	advance(3000)
	local r = D.probe(p).run
	ok(r.percent >= need and not r.unlocked, "enough dead, the gate holds")
	ok(said(p, "still holds: Pull the levers in the right order: "), "the reminder says the order of the levers again")
	for _ = 1, 4 do
		advance(wait / 5)
		kill(s, 2)
	end
	ok(not D.probe(p).run.unlocked, "still shut before the wait is over")
	advance(wait / 5 + 3000)
	ok(D.probe(p).run.unlocked, "it gives way on time though monsters died meanwhile")
	ok(said(p, "gives way"), "and says so")
	eq(D.probe(p).run.mech.gaveWay, true, "the probe knows it gave way")
	ok(not said(p, "monsters are left. Nearest"), "no hunt for the last monsters while the mechanism is what is missing")
	leave(p)
end

-- 2. a wrong lever again and again is no step; a right one is, once
do
	local p, s = enter("vault")
	kill(s, 95)
	advance(3000)
	for _ = 1, 12 do -- the first right, then a wrong one: back to none
		pull(p, s.spots[s.order[1]])
		pull(p, s.spots[s.order[3]])
		advance(wait / 10)
	end
	ok(D.probe(p).run.unlocked, "pulling the same levers for ever does not hold the gate")
	leave(p)
	p, s = enter("vault")
	kill(s, 95)
	advance(3000 + wait * 0.8)
	pull(p, s.spots[s.order[1]])
	advance(wait * 0.8)
	ok(not D.probe(p).run.unlocked, "a real step gives the whole wait again")
	pull(p, s.spots[s.order[2]])
	pull(p, s.spots[s.order[3]])
	ok(said(p, "What held the gate is broken."), "with enough dead the last lever frees the gate")
	advance(3000)
	ok(D.probe(p).run.unlocked and not D.probe(p).run.mech.gaveWay, "open by the mechanism")
	leave(p)
end

-- 3. the mechanism first: the message says what is missing
do
	local p, s = enter("vault")
	for i = 1, 3 do pull(p, s.spots[s.order[i]]) end
	ok(said(p, "Mechanism complete. The gate opens when " .. need .. "% of the monsters are dead."), "done early: the kills are what is missing")
	ok(not said(p, "What held the gate is broken."), "and it does not say the gate is free")
	advance(3000)
	ok(not D.probe(p).run.unlocked, "still shut")
	kill(s, 200)
	advance(3000)
	ok(D.probe(p).run.unlocked, "the kills open it")
	leave(p)
end

-- 4. before the kills are enough the stall rule goes on as it was: 150 s without a kill past 60%
do
	local p, s = enter("vault")
	kill(s, 70)
	advance(3000)
	local r = D.probe(p).run
	ok(r.percent >= Chaos.dungeons.stall.minPercent and r.percent < need, "between the stall percent and the needed one")
	advance((Chaos.dungeons.stall.seconds - 10) * 1000)
	ok(not D.probe(p).run.unlocked, "not before the stall time")
	advance(16000)
	ok(D.probe(p).run.unlocked, "then the last monsters are written off")
	leave(p)
end

-- 5. the boss chest's level: told at the entry, the entry level goes to the clear, the window has the number
do
	local upTo = entries.cellars.def.dungeon.chest.upTo
	local p, s = enter("cellars", upTo + 1)
	ok(said(p, "The boss chest of The Dim Cellars stays closed for you in this run: it opens for heroes who enter up to level " .. upTo .. "."),
		"above the limit: told at the entry")
	leave(p)
	p, s = enter("cellars", upTo)
	ok(not said(p, "stays closed"), "at the limit: nothing to tell")
	p.level = upTo + 3
	for _, spot in ipairs(s.spots) do pull(p, spot) end
	kill(s, 200)
	advance(3000)
	local boss
	for _, c in pairs(creatures) do
		if c.name:lower() == entries.cellars.def.boss.name:lower() then boss = c end
	end
	ok(boss ~= nil, "the boss is there")
	advance(3000)
	boss:remove()
	advance(3000)
	eq(cleared[p:getId()] and cleared[p:getId()].level, upTo, "a level won inside does not count: the clear has the level of the entry")
	local shown
	for _, m in ipairs(sent) do
		if m.action == "dungeon" and m.data.id == entries.cellars.def.dungeon.id then shown = m.data end
	end
	eq(shown and shown.chestUpTo, upTo, "the window's chestUpTo")
	eq(shown and shown.bossName, "Mogrim the Lampeater", "the window's boss, as the game names it")
	local gold = entries.cellars.def.dungeon.chest.gold
	eq(shown and table.concat(shown.chestGold or {}, ","), table.concat({gold, math.floor(gold * 1.75), gold * 2, gold * 3, gold * 4, gold * 5}, ","),
		"the window's chest gold, difficulty 1 to 6")
	-- a dungeon of the base server: its boss by the name of its monster, no chest; none of them without a monster or with an empty chest
	local ex, mtWas = Chaos.dungeons.extra[entries.cellars.def.dungeon.id], MonsterType
	local shownWas, chestWas, nameWas = ex.bossShown, ex.chest, ex.bossName
	local function window()
		sent = {}
		ChaosDungeonsOpen(p)
		for _, m in ipairs(sent) do
			if m.action == "dungeon" and m.data.id == entries.cellars.def.dungeon.id then return m.data end
		end
	end
	ex.bossShown, ex.chest, ex.bossName = nil, nil, "the rootmaw"
	MonsterType = function(name) return name == "the rootmaw" and {getName = function() return "The Rootmaw" end, getOutfit = function() return {lookType = 1} end} or nil end
	local w = window()
	ok(w and w.bossName == "The Rootmaw" and w.chestGold == nil, "a base dungeon: the monster's name, no chest")
	ex.chest, MonsterType = {gold = 0}, mtWas
	w = window()
	ok(w and w.bossName == nil and w.chestGold == nil, "no such monster, no gold: neither field")
	ex.bossShown, ex.chest, ex.bossName = shownWas, chestWas, nameWas
	advance(15000)
	p = enter("vault")
	ok(not said(p, "stays closed"), "a dungeon without a limit says nothing")
	sent = {}
	ChaosDungeonsOpen(p)
	local v
	for _, m in ipairs(sent) do
		if m.action == "dungeon" and m.data.id == entries.vault.def.dungeon.id then v = m.data end
	end
	ok(v and v.chestUpTo == nil, "and its window has no number")
	leave(p)
end

-- 6. a bot that does only what the guide says finishes each mechanism, and the gate never has to give way
for _, def in ipairs(ag.areas) do
	if entries[def.id] then
		math.randomseed(def.dungeon.id)
		local p, s = enter(def.id)
		local modes, looks, state = {}, 0, nil
		while looks < 900 do
			looks = looks + 1
			state = D.probe(p)
			local g = state.guide
			modes[g.mode] = (modes[g.mode] or 0) + 1
			if state.run.unlocked then
				break
			elseif g.mode == "walk" then
				p.pos = P(g.goal.x + (g.area == "mechanism" and 1 or 2), g.goal.y, g.goal.z)
			elseif g.mode == "use" then
				ok(g.clientId and g.stack == 1, def.id .. ": what the use packet needs")
				local t = things[key(g.goal)]
				ok(t and t.id + 7 == g.clientId and t.aid == cfg.aid, def.id .. ": the thing is there to be used")
				pull(p, g.goal)
			elseif g.mode == "fight" then
				for _, c in pairs(creatures) do -- the pack in reach, the called ones too
					if c:isMonster() and c.pos.z == p.pos.z and math.max(math.abs(c.pos.x - p.pos.x), math.abs(c.pos.y - p.pos.y)) <= 4 then
						c:remove()
					end
				end
			end
			advance(1000)
		end
		ok(state.run.unlocked, def.id .. ": the gate opened (" .. looks .. " looks)")
		eq(state.run.mech.done, s.need, def.id .. ": every piece done by the guide")
		ok(not state.run.mech.gaveWay, def.id .. ": it did not give way")
		if s.spec.kind == "seals" then
			ok((modes.stand or 0) >= 3 * s.spec.hold - 3, def.id .. ": the bot stands at the seals")
		elseif s.spec.kind ~= "bearers" and s.spec.kind ~= "totems" and s.spec.kind ~= "feast" then
			ok((modes.use or 0) >= s.need, def.id .. ": the bot uses the pieces")
		end
		leave(p)
	end
end

print(string.format("dungeon_mechs_run_test: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
