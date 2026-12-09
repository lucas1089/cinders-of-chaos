-- rotation_rites_core.lua: the pure rules of the rotation keystones (O873 item 6, ChaosRotationRitesCore). No engine
-- calls: plain numbers and tables in, numbers out, so server/tests/rotation_rites_test.lua covers every rule.
-- Numbers: rotation_rites_config.lua. Engine glue: rotation_rites.lua. Balance: rotation_sim.py --rites --check.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosRotationRitesConfig = ChaosRotationRitesConfig or dofile("data/scripts/chaos/rotation_rites_config.lua")

ChaosRotationRitesCore = ChaosRotationRitesCore or {}
local R = ChaosRotationRitesCore
R.cfg = ChaosRotationRitesConfig

local function cfgOf(cfg)
	return cfg or R.cfg
end

-- is the system on (enabled = true in the config)
function R.enabled(cfg)
	return cfgOf(cfg).enabled == true
end

-- the rites a tree bonus table holds: {narrow = bool, echo = bool}; nothing while the system is off
function R.flagsOf(bonuses, cfg)
	local c = cfgOf(cfg)
	local out = {narrow = false, echo = false}
	if not R.enabled(c) or type(bonuses) ~= "table" then
		return out
	end
	out.narrow = (tonumber(bonuses[c.narrow.flag]) or 0) > 0
	out.echo = (tonumber(bonuses[c.echo.flag]) or 0) > 0
	return out
end

-- the class row {triad, other, echo, share} of a class key, or nil
function R.row(classKey, cfg)
	local c = cfgOf(cfg)
	return classKey and c.classes and c.classes[classKey] or nil
end

local function inList(list, id)
	for _, v in ipairs(list or {}) do
		if v == id then
			return true
		end
	end
	return false
end

-- is the spell one of the class's three Narrow Rite spells
function R.inTriad(classKey, spellId, cfg)
	local row = R.row(classKey, cfg)
	return row ~= nil and inList(row.triad, tonumber(spellId))
end

-- the cooldown of an attack spell under the rites the caster holds (ms in, ms out, whole ms, never below 0).
-- Narrow Rite: a triad spell x narrow.cooldown. Echoing Rite: the echo spell x echo.cooldown. A spell in both: both.
function R.cooldown(flags, classKey, spellId, ms, cfg)
	local c = cfgOf(cfg)
	ms = tonumber(ms) or 0
	if not R.enabled(c) or not flags or ms <= 0 then
		return ms
	end
	local row = R.row(classKey, c)
	if not row then
		return ms
	end
	local id = tonumber(spellId)
	local m = 1
	if flags.narrow and inList(row.triad, id) then
		m = m * c.narrow.cooldown
	end
	if flags.echo and row.echo == id then
		m = m * c.echo.cooldown
	end
	return math.max(0, math.floor(ms * m + 0.5))
end

-- the damage factor of a hit of an attack spell: Narrow Rite x the class's `other` on every attack spell (the triad too);
-- 1 for no rite, no class row, a heal or a hit outside a spell. `isAttack` is the caller's: the hit is spell damage.
function R.hitFactor(flags, classKey, spellId, isAttack, cfg)
	local c = cfgOf(cfg)
	if not R.enabled(c) or not flags or not flags.narrow or not isAttack or not spellId then
		return 1
	end
	local row = R.row(classKey, c)
	return row and tonumber(row.other) or 1
end

-- the echo of a hit: the share of the hit that strikes again echo.delayMs later, or nil. Only the class's echo spell, only a
-- first hit (an echo never echoes: `depth` > 0 is a proc or an echo already), only damage.
function R.echoShare(flags, classKey, spellId, isAttack, depth, cfg)
	local c = cfgOf(cfg)
	if not R.enabled(c) or not flags or not flags.echo or not isAttack or (depth or 0) > 0 then
		return nil
	end
	local row = R.row(classKey, c)
	if not row or row.echo ~= tonumber(spellId) then
		return nil
	end
	local share = tonumber(row.share) or 0
	return share > 0 and share or nil
end

-- the echo amount of a hit value (damage values are negative in the engine; the echo keeps the sign, rounds toward zero)
function R.echoAmount(value, share)
	value = tonumber(value) or 0
	local a = math.floor(math.abs(value) * (tonumber(share) or 0) + 1e-6)
	return value < 0 and -a or a
end

-- the problems of a config (empty when fine): numbers in range, every class row whole
function R.check(cfg)
	local c = cfgOf(cfg)
	local bad = {}
	local function add(s)
		bad[#bad + 1] = s
	end
	if type(c.narrow) ~= "table" or not (c.narrow.cooldown and c.narrow.cooldown > 0 and c.narrow.cooldown < 1) then
		add("narrow.cooldown must be in (0, 1)")
	end
	if type(c.echo) ~= "table" or not (c.echo.cooldown and c.echo.cooldown >= 1) then
		add("echo.cooldown must be 1 or more")
	end
	if type(c.echo) == "table" and not (c.echo.delayMs and c.echo.delayMs > 0) then
		add("echo.delayMs must be above 0")
	end
	for key, row in pairs(c.classes or {}) do
		if type(row.triad) ~= "table" or #row.triad ~= 3 then
			add(key .. ": triad must hold 3 spell ids")
		end
		if not (row.other and row.other > 0 and row.other <= 1) then
			add(key .. ": other must be in (0, 1]")
		end
		if not (row.share and row.share > 0 and row.share <= 1) then
			add(key .. ": share must be in (0, 1]")
		end
		if not row.echo then
			add(key .. ": no echo spell")
		end
	end
	local seen = {}
	for _, n in ipairs(c.nodes or {}) do
		if seen[n.id] then
			add("node id " .. tostring(n.id) .. " twice")
		end
		seen[n.id] = true
	end
	return bad
end

return R
