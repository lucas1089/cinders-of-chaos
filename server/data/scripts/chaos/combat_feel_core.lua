-- Combat feel core (O872, server/README.md "Combat feel (O872)"): pure rules of the free element death. No engine call:
-- server/tests/combat_feel_test.lua runs it with plain Lua.
--   * the killing hit of a player on a monster is noted (element, damage, the health before) and taken back at the death;
--   * the element of a hit is the larger of its two parts (an element weapon's fire part over a small physical one);
--   * the dissolve mode of an element (combat_feel_config.lua `modes`) and the overkill rule;
--   * the extra fields of the kill message (cosmetics.lua "kdis"): e = element, f = 1 a free death, k = 1 overkill,
--     w = the killer's creature id (its client plays the hit stop), b = {id, dx, dy} the overkill burst.
-- Lua 5.1 / LuaJIT and 5.3.
ChaosCombatFeelCore = {}
local C = ChaosCombatFeelCore

-- the engine's combat types (TFS 1.4 const.h CombatType_t); the globals win when the engine has them
C.TYPES = {
	physical = 1, energy = 2, earth = 4, fire = 8, lifedrain = 32, manadrain = 64, healing = 128, drown = 256, ice = 512,
	holy = 1024, death = 2048,
}
local GLOBAL = {
	physical = "COMBAT_PHYSICALDAMAGE", energy = "COMBAT_ENERGYDAMAGE", earth = "COMBAT_EARTHDAMAGE", fire = "COMBAT_FIREDAMAGE",
	lifedrain = "COMBAT_LIFEDRAIN", manadrain = "COMBAT_MANADRAIN", healing = "COMBAT_HEALING", drown = "COMBAT_DROWNDAMAGE",
	ice = "COMBAT_ICEDAMAGE", holy = "COMBAT_HOLYDAMAGE", death = "COMBAT_DEATHDAMAGE",
}

local function num(v, d)
	v = tonumber(v)
	if v == nil or v ~= v or v == math.huge or v == -math.huge then
		return d
	end
	return v
end

-- combat type number -> element key ("fire" ...), nil for healing, none or an unknown type
function C.elementOf(combatType, env)
	local t = num(combatType, 0)
	if t == 0 then
		return nil
	end
	env = env or _G
	for key, name in pairs(GLOBAL) do
		local v = rawget(env, name)
		if v == nil then
			v = C.TYPES[key]
		end
		if v == t then
			return key ~= "healing" and key or nil
		end
	end
	return nil
end

-- the element and the whole damage of a hit (the engine gives the parts as positive or negative numbers); nil for a heal
function C.hitOf(pd, pt, sd, st, env)
	local a, b = math.abs(num(pd, 0)), math.abs(num(sd, 0))
	local ea, eb = C.elementOf(pt, env), C.elementOf(st, env)
	if not ea then
		a = 0
	end
	if not eb then
		b = 0
	end
	if a + b <= 0 then
		return nil
	end
	return (b > a) and eb or ea, a + b
end

-- did the blow go past the health that was left by at least share x max health
function C.isOverkill(cfg, damage, healthBefore, maxHealth)
	local o = (cfg or {}).overkill or {}
	local maxH = num(maxHealth, 0)
	if maxH <= 0 or maxH < num(o.minMaxHealth, 0) then
		return false
	end
	local past = num(damage, 0) - math.max(0, num(healthBefore, 0))
	return past > 0 and past >= num(o.share, 0.5) * maxH
end

-- ---------------------------------------------------------------- the notes: monster id -> the last hit of a player
function C.newState()
	return {notes = {}, n = 0}
end

-- note a hit; a hit that leaves the monster alive is noted too (a burn of the same player may finish it later)
function C.note(cfg, state, monsterId, attackerId, element, damage, healthBefore, maxHealth, now)
	if not element or not monsterId or not attackerId then
		return false
	end
	local notes = state.notes
	if not notes[monsterId] then
		state.n = state.n + 1
	end
	notes[monsterId] = {by = attackerId, e = element, at = num(now, 0),
		k = C.isOverkill(cfg, damage, healthBefore, maxHealth) or nil}
	if state.n > num((cfg or {}).maxNotes, 4000) then
		C.prune(cfg, state, now, true)
	end
	return true
end

-- drop the notes older than noteMs (force: when that is not enough, the oldest half too)
function C.prune(cfg, state, now, force)
	local ttl = num((cfg or {}).noteMs, 3000)
	local list = {}
	for id, n in pairs(state.notes) do
		if num(now, 0) - n.at > ttl then
			state.notes[id] = nil
			state.n = state.n - 1
		else
			list[#list + 1] = {id = id, at = n.at}
		end
	end
	if force and state.n > num((cfg or {}).maxNotes, 4000) then
		table.sort(list, function(x, y) return x.at < y.at end)
		for i = 1, math.floor(#list / 2) do
			state.notes[list[i].id] = nil
			state.n = state.n - 1
		end
	end
end

-- the note of the killing blow of `killerId` on `monsterId` (taken out of the state), nil when the last hit was someone
-- else's or too old
function C.take(cfg, state, monsterId, killerId, now)
	local n = state.notes[monsterId]
	if not n then
		return nil
	end
	state.notes[monsterId] = nil
	state.n = state.n - 1
	if n.by ~= killerId or num(now, 0) - n.at > num((cfg or {}).noteMs, 3000) then
		return nil
	end
	return n
end

-- ---------------------------------------------------------------- the death
-- the dissolve mode of an element: the first of its list the server knows (known = cosmetics_config.lua dissolve.modes, nil:
-- any), else the fallback
function C.modeOf(cfg, element, known)
	local set
	if type(known) == "table" then
		set = {}
		for _, m in ipairs(known) do
			set[m] = true
		end
	end
	local list = ((cfg or {}).modes or {})[element or ""]
	if type(list) == "string" then
		list = {list}
	end
	for _, m in ipairs(list or {}) do
		if not set or set[m] then
			return m
		end
	end
	return (cfg or {}).fallback or "ash"
end

-- the overkill burst {id, dx, dy} of an element from the effect table (ChaosVfx), nil when none
function C.burstOf(cfg, element, vfx)
	local name = (((cfg or {}).overkill or {}).vfx or {})[element or ""]
	local e = name and type(vfx) == "table" and vfx[name] or nil
	if type(e) ~= "table" or not tonumber(e.id) then
		return nil
	end
	return {id = e.id, dx = (e.dx or 0) ~= 0 and e.dx or nil, dy = (e.dy or 0) ~= 0 and e.dy or nil}
end

-- the extra fields put on a kill message ({action = "kdis", data = ...}); free = the free death (no paid dissolve worn)
function C.decorate(cfg, msg, note, killerId, free, vfx)
	if type(msg) ~= "table" or type(msg.data) ~= "table" then
		return msg
	end
	local d = msg.data
	d.w = killerId
	if free then
		d.f = 1
		d.t = nil
		d.p = nil -- the ground overlay stays with the paid looks
		d.v = nil
		d.s = num((cfg or {}).speed, 1) ~= 1 and num(cfg.speed, 1) or nil
	end
	if note then
		d.e = note.e
		if note.k then
			d.k = 1
			d.b = C.burstOf(cfg, note.e, vfx)
		end
	end
	return msg
end

return C
