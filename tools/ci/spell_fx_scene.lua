-- The scenes of tools/ci/check_new_spell_hd.py: spell_fx_probe.lua hands over here when CHAOS_PROBE_HITS=1, before it loads the spell.
-- One run plays every scene with the real scripts and prints what the client is asked to draw, each line once:
--   SEND e|m id    an effect or a missile of a script, the missile after the server's translation (below)
--   LATER e|m id   what a later trigger sends only because the spell was cast before it (a basic attack, a hit taken, a kill, the thinks)
--   BYTE id        the one-byte missile of the same send for a connection without 16-bit ids (src-patch 0094, ChaosWideMissiles.FALLBACK)
--   ENG id         the engine's own effect of a damage hit, by element (physical: by race), after the translation
--   COND name      a damage condition the spell leaves (its ticks and icon are the client's and the engine's, not measured)
--   SCENE n        scenes whose cast went through;  ERR text  an error of a script: a path that was not measured
-- With CHAOS_PROBE_COVER=1 also COV file:line for every line of the spell scripts that ran.
--
-- The translation: at startup data/scripts/chaos/pack29_vfx.lua calls ChaosPack29Vfx.applyEngine(), after the spells are loaded. From then on
-- the engine (src-patch 0045) swaps every missile of its table, a script's sendDistanceEffect too, and its own hit effects. A script's
-- sendMagicEffect and the effect of a combat call keep their id. It is run here in the same order.
--
-- What the plain probe does not have: enemies beside the target and the caster, a party member, the Necromancer's minions and the
-- wolf (near and far), corpses, ground, conditions that last, a clock with an event queue, health that falls, a boss, a player target.
local X = ...
local vocId, script = X.vocId, X.script
local Any = Item()
local floor, abs, max = math.floor, math.abs, math.max

---------------------------------------------------------------------------------------------- output
local seen, lines = {}, {}
local base            -- while a set: what the later triggers send without the spell
local mode = "SEND"
local refused = false -- inside ChaosSpell.cancel: the puff of a refusal is no effect of the spell
local function put(line)
	if not seen[line] then
		seen[line] = true
		lines[#lines + 1] = line
	end
end
local function send(kind, id)
	if type(id) ~= "number" or id <= 0 or refused then
		return
	end
	local key = kind .. "\t" .. floor(id)
	if mode == "BASE" then
		base[key] = true
	elseif mode == "SEND" or not base[key] then
		put(mode .. "\t" .. key)
	end
end
local function fail(where, err)
	put("ERR\t" .. where .. ": " .. tostring(err):gsub("[\t\r\n]+", " | "):sub(1, 300))
end
local function try(where, fn, ...)
	local r = {xpcall(fn, function(e) return debug.traceback(tostring(e), 2) end, ...)}
	if not r[1] then
		fail(where, r[2])
		return nil
	end
	return (table.unpack or unpack)(r, 2)
end

---------------------------------------------------------------------------------------------- clock and events
local START = 1700000000000
local now, queue, order = 0, {}, 0
os.mtime = function() return START + now end
local realTime = os.time
os.time = function(t) if t ~= nil then return realTime(t) end return floor((START + now) / 1000) end
function addEvent(fn, ms, ...)
	order = order + 1
	queue[#queue + 1] = {at = now + max(0, tonumber(ms) or 0), n = order, fn = fn, args = {n = select("#", ...), ...}}
	return order
end
function stopEvent(n)
	for i, e in ipairs(queue) do
		if e.n == n then
			table.remove(queue, i)
			return true
		end
	end
	return false
end
ChaosSupportsSpell.rawAddEvent = addEvent
local function runQueue(ms, most)
	local stop = now + ms
	for _ = 1, most or 3000 do
		local b
		for i, e in ipairs(queue) do
			if e.at <= stop and (not b or e.at < queue[b].at or (e.at == queue[b].at and e.n < queue[b].n)) then
				b = i
			end
		end
		if not b then
			break
		end
		local e = table.remove(queue, b)
		now = max(now, e.at)
		try("event", e.fn, (table.unpack or unpack)(e.args, 1, e.args.n))
	end
	now = stop
end

---------------------------------------------------------------------------------------------- the rolls
-- the same on every machine: low (every chance comes true), high (none does) or a fixed sequence
local roll, state = "mix", 7
math.randomseed = function() end
math.random = function(a, b)
	local u
	if roll == "low" then
		u = 0
	elseif roll == "high" then
		u = 0.999999
	else
		state = (state * 1103515245 + 12345) % 2147483648
		u = state / 2147483648
	end
	if not a then
		return u
	end
	if not b then
		a, b = 1, a
	end
	return floor(a) + floor(u * (floor(b) - floor(a) + 1))
end

---------------------------------------------------------------------------------------------- conditions
local Con = {}
Con.__index = function(_, k)
	return Con[k] or function() return true end
end
function Con:setParameter(k, v)
	if k == CONDITION_PARAM_SUBID then self.sub = v elseif k == CONDITION_PARAM_TICKS then self.ticks = v end
	return true
end
function Con:setTicks(v) self.ticks = v return true end
function Con:getTicks() return self.till and max(0, self.till - now) or self.ticks or 0 end
function Con:getEndTime() return START + (self.till or now) end
function Con:getSubId() return self.sub or 0 end
function Con:getId() return self.id end
function Con:getType() return self.kind end
function Con:clone()
	local c = setmetatable({}, Con)
	for k, v in pairs(self) do rawset(c, k, v) end
	return c
end
Condition = function(kind, id) return setmetatable({kind = kind, id = id or CONDITIONID_COMBAT, sub = 0}, Con) end

---------------------------------------------------------------------------------------------- creatures
local scene, all, corpses, STORE = {}, {}, {}, X.STORE
local function key(kind, id, sub) return tostring(kind) .. ":" .. tostring(id or CONDITIONID_COMBAT) .. ":" .. tostring(sub or 0) end
local party = setmetatable({
	getMembers = function() local out = {} for _, c in ipairs(all) do if c.ally then out[#out + 1] = c end end return out end,
	getLeader = function() return all[1] end, getMemberCount = function() return 1 end, isSharedExperienceEnabled = function() return false end,
}, {__index = function() return function() return Any end end})
local voc = setmetatable({getId = function() return vocId end, getName = function() return "voc" end, getBase = function() return Any end},
	{__index = function() return function() return Any end end})
local DAMAGE = {[CONDITION_FIRE] = "fire", [CONDITION_POISON] = "poison", [CONDITION_ENERGY] = "energy", [CONDITION_BLEEDING] = "bleeding",
	[CONDITION_FREEZING] = "freezing", [CONDITION_CURSED] = "cursed", [CONDITION_DAZZLED] = "dazzled"}
local C = {}
local FIELD = {ally = true, player = true, master = true, target = true, boss = true, gone = true, uid = true}
local function make(id, name, x, y, over)
	local c = {id = id, name = name, pos = {x = x, y = y, z = 7}, health = 10000, most = 10000, cond = {}, store = {}}
	for k, v in pairs(over or {}) do c[k] = v end
	return setmetatable(c, {__index = function(_, k)
		if C[k] then return C[k] end
		return not FIELD[k] and function() return Any end or nil
	end})
end
local function add(...)
	local c = make(...)
	all[#all + 1] = c
	return c
end
function C:getId() return self.id end
function C:getName() return self.name end
function C:getPosition() return Position(self.pos) end
function C:isPlayer() return self.player and true or false end
function C:isMonster() return not self.player end
function C:isCreature() return true end
function C:isNpc() return false end
function C:isItem() return false end
function C:isTile() return false end
function C:getPlayer() return self.player and self or nil end
function C:getMonster() return not self.player and self or nil end
function C:getCreature() return self end
function C:getHealth() return self.health end
function C:getMaxHealth() return self.most end
C.getHealthMax, C.getBaseMaxHealth = C.getMaxHealth, C.getMaxHealth
function C:setMaxHealth(v) self.most = v return true end
function C:setHealth(v) self.health = v return true end
function C:getMana() return 5000 end
function C:getMaxMana() return 10000 end
function C:getHealthPercent() return floor(self.health * 100 / self.most) end
for _, n in ipairs({"getLevel", "getMagicLevel", "getBaseMagicLevel", "getSkillLevel", "getEffectiveSkillLevel"}) do C[n] = function() return X.level end end
for n, v in pairs({getSpeed = 200, getBaseSpeed = 200, getSex = 1, getZone = 0, getSkull = 0, getStamina = 2520, getExperience = 1e6, getPremiumDays = 100,
	getMaxSummons = 5, getCapacity = 1000, getFreeCapacity = 1000, getItemCount = 0, getSoul = 100, getAttackSpeed = 2000, getArmor = 10, getDefense = 10}) do
	C[n] = function() return v end
end
for _, n in ipairs({"hasSecureMode", "isInGhostMode", "isPzLocked", "isInPz", "getPlayerBlocked"}) do C[n] = function() return false end end
function C:isRemoved() return self.gone and true or false end
function C:getGuid() return self.id end
function C:getAccountId() return self.id end
function C:getIp() return self.id end
function C:getVocation() return voc end
function C:getDirection() return scene.dir or 1 end
function C:getOutfit() return {lookType = 128} end
function C:getGroup() return setmetatable({getId = function() return 1 end, getAccess = function() return false end}, {__index = function() return function() return false end end}) end
function C:getGuild() return nil end
function C:getParty() return self.player and scene.party and (self.ally or self == all[1]) and party or nil end
function C:getMaster() return self.master end
function C:getSummons() local out = {} for _, c in ipairs(all) do if c.master == self and not c.gone then out[#out + 1] = c end end return out end
function C:getTarget() return self.target end
C.getAttackedCreature = C.getTarget
function C:setTarget(t) self.target = t return true end
function C:getTargetList() return {} end
function C:getFriendList() return {} end
function C:getDamageMap() return {} end
function C:getType() return setmetatable({isBoss = function() return self.boss or false end, isRewardBoss = function() return self.boss or false end,
	getName = function() return self.name end, raceId = function() return 1 end, getMaxHealth = function() return self.most end}, {__index = function() return function() return Any end end}) end
function C:getStorageValue(k) local v = self.store[k] if v == nil and self == all[1] then v = STORE[k] end return v == nil and -1 or v end
function C:setStorageValue(k, v) self.store[k] = v return true end
function C:getSlotItem() return nil end
function C:getTile() return Tile(self.pos) end
function C:canSee() return true end
C.canSeeCreature, C.canAttack, C.isAttackable, C.isHostile = C.canSee, C.canSee, C.canSee, C.canSee
function C:teleportTo(p) self.pos = {x = p.x, y = p.y, z = p.z or 7} return true end
function C:remove() self.gone = true return true end
function C:addHealth(a, b) local v = tonumber(b) or tonumber(a) or 0 self.health = max(1, math.min(self.most, self.health + v)) return true end
function C:addCondition(c)
	local k = key(c.kind, c.id, c.sub)
	local d = c:clone()
	d.till = now + (tonumber(c.ticks) or 10000)
	self.cond[k] = d
	if DAMAGE[c.kind] and mode ~= "BASE" then put("COND\t" .. DAMAGE[c.kind]) end
	return true
end
function C:getCondition(kind, id, sub)
	local d = self.cond[key(kind, id, sub)]
	if d and (d.ticks == -1 or d.till > now) then return d end
	if id == nil then
		for _, e in pairs(self.cond) do if e.kind == kind and e.till > now then return e end end
	end
	return nil
end
function C:hasCondition(kind, sub) for _, e in pairs(self.cond) do if e.kind == kind and e.till > now and (not sub or e.sub == sub) then return true end end return false end
function C:removeCondition(kind, id, sub)
	if id == nil then
		for k, e in pairs(self.cond) do if e.kind == kind then self.cond[k] = nil end end
	end
	self.cond[key(kind, id, sub)] = nil
	return true
end
for _, n in ipairs({"say", "sendTextMessage", "sendCancelMessage", "registerEvent", "unregisterEvent", "sendExtendedOpcode", "addMana", "changeSpeed", "setSpeed"}) do
	C[n] = function() return true end
end
local function find(id)
	if type(id) == "table" then return rawget(id, "cond") and id or nil end
	for _, c in ipairs(all) do if (c.id == id or c.name == id) and not c.gone then return c end end
	return nil
end
Creature = find
Player = function(id) local c = find(id) return c and c.player and c or nil end
Monster = function(id) local c = find(id) return c and not c.player and c or nil end

---------------------------------------------------------------------------------------------- the map
local P = getmetatable(Position(0, 0, 7)).__index
local STEP = {[0] = {0, -1}, {1, 0}, {0, 1}, {-1, 0}, {-1, 1}, {1, 1}, {-1, -1}, {1, -1}}
function P:sendMagicEffect(id) send("e", id) return true end
local shots = {}
function P:sendDistanceEffect(_, id)
	local w = X.wireMissile(id)
	if w then
		w = shots[w] or w
		send("m", w)
		local b = w > 255 and rawget(_G, "ChaosWideMissiles") and ChaosWideMissiles.FALLBACK[w]
		if b and mode == "BASE" then
			base["BYTE" .. b] = true
		elseif b and (mode == "SEND" or not base["BYTE" .. b]) then
			put("BYTE\t" .. b)
		end
	end
	return true
end
function P:getNextPosition(dir, n) local d = STEP[dir] or {0, 0} self.x, self.y = self.x + d[1] * (n or 1), self.y + d[2] * (n or 1) end
local FLOOR = setmetatable({uid = 1, getId = function() return 406 end}, {__index = function() return function() return false end end})
Tile = function(x, y)
	if type(x) == "table" then x, y = x.x, x.y end
	local function on() local out = {} for _, c in ipairs(all) do if not c.gone and c.pos.x == x and c.pos.y == y then out[#out + 1] = c end end return out end
	return setmetatable({
		getGround = function() return FLOOR end, hasFlag = function(_, f) return scene.walls and f == TILESTATE_BLOCKSOLID or false end, getCreatures = on, queryAdd = function() return 0 end,
		getTopCreature = function() return on()[1] end, getTopVisibleCreature = function() return on()[1] end, getCreatureCount = function() return #on() end,
		getItems = function() local i = corpses[x .. ":" .. y] return i and not i.gone and {i} or {} end, getPosition = function() return Position(x, y, 7) end,
		getItemCount = function() return 0 end, getThingCount = function() return 1 end, isWalkable = function() return true end,
	}, {__index = function() return function() return nil end end})
end
P.getTile = function(self) return Tile(self) end
ItemType = function(id) return setmetatable({isCorpse = function() return id == 3059 end, getId = function() return id end}, {__index = function() return function() return Any end end}) end
Container = function() return setmetatable({getSize = function() return 0 end, getCorpseOwner = function() return 0 end}, {__index = function() return function() return Any end end}) end
local function corpse(x, y)
	corpses[x .. ":" .. y] = {uid = x * 1000 + y, getId = function() return 3059 end, isContainer = function() return true end, isItem = function() return true end,
		remove = function(self) self.gone = true return true end, getPosition = function() return Position(x, y, 7) end}
end
if rawget(_G, "configManager") == nil then
	configManager = {getNumber = function() return 0 end, getBoolean = function() return false end, getString = function() return "" end}
	configKeys = {}
end
function Game.getSpectators(p, _, onlyPlayers, x1, x2, y1, y2)
	local out = {}
	x1, y1 = tonumber(x1) or 8, tonumber(y1) or 6
	for _, c in ipairs(all) do
		if not c.gone and (c.player or not onlyPlayers) and c.pos.x >= p.x - x1 and c.pos.x <= p.x + (tonumber(x2) or x1)
			and c.pos.y >= p.y - y1 and c.pos.y <= p.y + (tonumber(y2) or y1) then
			out[#out + 1] = c
		end
	end
	return out
end
function Game.getPlayers() local out = {} for _, c in ipairs(all) do if c.player then out[#out + 1] = c end end return out end
function Game.getWorldType() return "pvp" end
local summoned = 90
function Game.createMonster(name, p) summoned = summoned + 1 return add(summoned, name, p.x, p.y, {master = all[1]}) end

---------------------------------------------------------------------------------------------- damage
-- the engine's own effect of a hit (combatGetTypeInfo of the base server), then the overrides of applyEngine
local STOCK = {[COMBAT_ENERGYDAMAGE] = 12, [COMBAT_EARTHDAMAGE] = 9, [COMBAT_DROWNDAMAGE] = 2, [COMBAT_FIREDAMAGE] = 16, [COMBAT_ICEDAMAGE] = 44,
	[COMBAT_HOLYDAMAGE] = 40, [COMBAT_DEATHDAMAGE] = 18, [COMBAT_LIFEDRAIN] = 14}
local hits = {}
local function hurt(c, kind, amount)
	if type(c) ~= "table" or not rawget(c, "cond") or kind == COMBAT_HEALING or amount == 0 then
		return
	end
	local id
	if kind == COMBAT_PHYSICALDAMAGE then id = hits["0:2"] or 1 else id = hits["1:" .. tostring(kind)] or STOCK[kind] end
	if id and id > 0 and mode ~= "BASE" then put("ENG\t" .. id) end
	c.health = scene.kill and not c.player and 0 or max(1, c.health - 10)
end
function doTargetCombat(_, tgt, kind, lo, hi, effect)
	send("e", effect)
	hurt(find(tgt), kind, lo or hi or 0)
	return true
end
doTargetCombatHealth, doTargetCombatCondition = doTargetCombat, function() return true end
function doAreaCombat(_, kind, _, _, lo, _, effect)
	send("e", effect)
	hurt(find(2), kind, lo or 0)
	return true
end
doAreaCombatHealth = doAreaCombat
function doChallengeCreature() return true end
function Combat.execute(self, creature, variant)
	send("e", self.params[COMBAT_PARAM_EFFECT])
	local d = self.params[COMBAT_PARAM_DISTANCEEFFECT]
	if d then P.sendDistanceEffect(nil, nil, d) end
	for _, fn in ipairs(self.calls or {}) do
		local f = rawget(_G, fn)
		if type(f) == "function" then
			for _, c in ipairs(all) do if c ~= creature and not c.gone and fn ~= "onTargetTile" and not fn:match("^onGet") then try(fn, f, creature, c) end end
			if fn == "onTargetTile" then try(fn, f, creature, Position(all[2].pos)) end
		end
	end
	hurt(find(2), self.params[COMBAT_PARAM_TYPE], 1)
	return true
end
function Combat.setCallback(self, _, name) self.calls = self.calls or {} self.calls[#self.calls + 1] = name return true end

---------------------------------------------------------------------------------------------- the hooks of the scripts state
local hooks, current = {}, nil
local function hook(kind)
	return function(name)
		return setmetatable({}, {__newindex = function(t, k, v)
			rawset(t, k, v)
			if type(v) == "function" and tostring(k):match("^on%u") then hooks[#hooks + 1] = {file = current, kind = kind, name = name, on = k, fn = v} end
		end, __index = function() return function() return true end end})
	end
end
CreatureEvent, GlobalEvent = hook("creature"), hook("global")
for _, n in ipairs({"MoveEvent", "Action", "TalkAction", "Weapon"}) do rawset(_G, n, hook("other")) end
EventCallback = setmetatable({}, {__newindex = function() end, __index = function() return function() return true end end})
-- the files that read a new spell after its cast (each names ChaosNewSpells or a new spell's timer)
local LATER = {"new_spells_effects", "new_spells_monk", "new_spells_mystic", "new_spells_warrior", "new_spells_necro", "new_spells_ranger",
	"thief_combat", "templar_combat", "necro_minions"}

local function fire(on, ...)
	for _, h in ipairs(hooks) do
		if h.on == on and h.kind ~= "other" then
			h.fn(...)
		end
	end
end
-- a hit of `by` on `on`, as the engine tells the scripts, by a basic attack (near, far) and a spell
local function strike(on, by)
	for _, origin in ipairs({ORIGIN_MELEE, ORIGIN_RANGED, ORIGIN_SPELL}) do
		for _, kind in ipairs({COMBAT_PHYSICALDAMAGE, COMBAT_FIREDAMAGE}) do
			fire("onHealthChange", on, by, -500, kind, 0, COMBAT_NONE, origin, false)
			runQueue(300)
		end
	end
end
local function triggers()
	local me, foe = all[1], all[2]
	local h1, h2 = me.health, foe.health
	foe.health, me.health = max(foe.health, 5000), max(me.health, 5000)
	foe.gone = nil
	me.target = foe
	strike(foe, me)
	strike(me, foe)
	fire("onThink", me, 1000)
	runQueue(1000)
	fire("onKill", me, foe)
	fire("onDeath", foe, nil, me, me, false, false)
	runQueue(1000)
	me.health, foe.health = h1, h2
end

---------------------------------------------------------------------------------------------- the scenes
local MINIONS = {"Risen Skeleton", "Lich Shade", "Bone Golem", "Risen Warrior", "Risen Archer", "Risen Mage", "War Wolf"}
local BASE_STORE = {}
for k, v in pairs(STORE) do BASE_STORE[k] = v end
local function set(s)
	scene, all, corpses, queue = s, {}, {}, {}
	for k in pairs(STORE) do STORE[k] = nil end
	for k, v in pairs(BASE_STORE) do STORE[k] = v end
	roll, state = s.roll or "mix", 7
	now = now + 600000 -- what an earlier scene left on the clock is over
	local me = add(1, "Caster", 100, 100, {player = true, health = s.hurt and 900 or 5000})
	local tx, ty = 100 + (s.dx or 5), 100 + (s.dy or 0)
	local foe = add(2, "Target", tx, ty, {boss = s.boss, player = s.pvp, health = s.weak and 900 or (s.full and 10000 or 6000)})
	me.target = not s.nobody and foe or nil
	if s.crowd then
		for i, d in ipairs({{1, 0}, {0, 1}, {-1, -1}, {2, 1}, {0, -2}}) do add(10 + i, "Foe " .. i, tx + d[1], ty + d[2], {boss = s.boss}) end
		for i, d in ipairs({{-1, 0}, {0, -1}, {0, 2}}) do add(20 + i, "Near " .. i, 100 + d[1], 100 + d[2], {boss = s.boss}) end
	end
	if s.party then
		add(30, "Ally", 101, 101, {player = true, ally = true, health = 3000})
		add(31, "Ally 2", 102, 100, {player = true, ally = true, health = 3000}) -- in the way of a wave
	end
	if s.minions then
		for i, name in ipairs(MINIONS) do
			local x, y = tx - 1, ty + 1
			if s.minions == "far" then x, y = 97 - i % 2, 97 + i end
			add(40 + i, name, x, y, {master = me})
		end
	end
	if s.corpses then for _, d in ipairs({{-2, 0}, {-2, 1}, {-1, 2}, {1, -2}}) do corpse(100 + d[1], 100 + d[2]) corpse(tx + d[1], ty + d[2]) end end
	local N = rawget(_G, "ChaosNewSpells")
	if s.store and N and N.STORAGE then for i = 3, 9 do me.store[N.STORAGE.base + i] = i == 4 and START or 3 end end
	local M = rawget(_G, "ChaosMysticState")
	if M and M.last then M.last[1] = s.last end
	return me, foe
end

local SCENES = {}
for i, d in ipairs({{0, -1}, {1, -1}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}}) do -- the target the other seven ways, near and far
	SCENES[#SCENES + 1] = {dx = d[1], dy = d[2], dir = i % 4, crowd = true, minions = "near"}
	SCENES[#SCENES + 1] = {dx = d[1] * 4, dy = d[2] * 4, dir = i % 4, crowd = true, minions = "near"}
end
for _, dx in ipairs({5, 1}) do
	for d = 0, 3 do
		SCENES[#SCENES + 1] = {dx = dx, dir = d}
		SCENES[#SCENES + 1] = {dx = dx, dir = d, crowd = true, party = true, minions = "near", corpses = true, later = d == 1}
	end
end
for _, s in ipairs({
	{dx = 1, crowd = true, walls = true}, {dx = 5, crowd = true, walls = true}, -- no tile to land on
	{dx = 5, crowd = true, minions = "far", party = true}, {dx = 1, crowd = true, minions = "far"},
	{dx = 5, crowd = true, kill = true}, {dx = 1, crowd = true, kill = true}, {dx = 5, kill = true},
	{dx = 5, crowd = true, boss = true}, {dx = 1, crowd = true, boss = true}, {dx = 5, pvp = true}, {dx = 1, pvp = true},
	{dx = 5, crowd = true, roll = "low", weak = true, hurt = true, corpses = true, minions = "near"}, {dx = 1, crowd = true, roll = "low", full = true, later = true},
	{dx = 5, crowd = true, roll = "high", full = true}, {dx = 5, crowd = true, last = "fire"}, {dx = 5, crowd = true, last = "ice"},
	{dx = 5, crowd = true, last = "energy"}, {dx = 1, crowd = true, store = true, party = true, later = true, roll = "low"},
	{dx = 30, dy = 30, nobody = true, later = true}, {dx = 30, dy = 30, nobody = true, party = true, minions = "far"}, -- nobody near
}) do SCENES[#SCENES + 1] = s end

---------------------------------------------------------------------------------------------- the run
local cover = os.getenv("CHAOS_PROBE_COVER") == "1"
if cover then
	debug.sethook(function(_, l)
		local s = debug.getinfo(2, "S").source
		local f = s:match("data/(spells/scripts/chaos/.*)$") or s:match("data/(scripts/chaos/new_spells_.*)$")
		if f then put("COV\t" .. f .. ":" .. l) end
	end, "l")
end
all = {}
add(1, "Caster", 100, 100, {player = true})
add(2, "Target", 105, 100)
pcall(dofile, "data/scripts/chaos/combat_fx.lua")
hooks = {}
try("load", dofile, "data/spells/scripts/" .. script)
local cast = rawget(_G, "onCastSpell")
if not X.old then
	for _, f in ipairs(LATER) do
		current = f
		try("load " .. f, dofile, "data/scripts/chaos/" .. f .. ".lua")
	end
end
if rawget(_G, "MonkSpell") then MonkSpell.finisher = function() return 5 end end
if rawget(_G, "ChaosMonk") and ChaosMonk.getChi then ChaosMonk.getChi = function() return 5 end end
if rawget(_G, "ChaosSpell") then
	ChaosSpell.pvpOptInAllows = function() return true end
	local cancel = ChaosSpell.cancel
	ChaosSpell.cancel = function(...)
		local was = refused
		refused = true
		local ok, r = pcall(cancel, ...)
		refused = was
		return ok and r or false
	end
end
-- the server's startup, after the spells
Game.clearEffectOverrides = function() hits, shots = {}, {} end
Game.setHitEffect = function(kind, k, id) hits[tostring(kind) .. ":" .. tostring(k)] = id >= 0 and id or nil return true end
Game.setMissileEffect = function(from, to) shots[from] = to return true end
try("startup", function()
	if not rawget(_G, "ChaosPack29Vfx") then dofile("data/lib/chaos_pack29_vfx.lua") end
	put("TABLE\t" .. ChaosPack29Vfx.applyEngine())
end)

local went = 0
if type(cast) == "function" then
	for _, s in ipairs(SCENES) do
		local me, foe = set(s)
		local variant = {number = 2, type = VARIANT_NUMBER}
		if s.nobody then variant = {number = 0, type = VARIANT_POSITION, x = 103, y = 100, z = 7} end
		if s.later and not X.old then
			mode, base = "BASE", {}
			for _ = 1, 3 do try("triggers", triggers) runQueue(1200) end -- the minions strike on their own clock
			set(s)
			me, foe = all[1], all[2]
			mode = "SEND"
		end
		local r = try("cast", cast, me, variant, false)
		if r and r ~= Any then went = went + 1 end
		runQueue(1200)
		if s.later and not X.old then
			mode = "LATER"
			try("triggers", triggers)
			mode = "SEND"
		end
		try("cast again", cast, me, variant, false) -- its own timers are running now
		runQueue(60000)
	end
end
debug.sethook()
put("SCENE\t" .. went)
print(table.concat(lines, "\n"))
