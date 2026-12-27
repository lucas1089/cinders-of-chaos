-- spell_factor_core.lua: the class factor on spell damage (numbers: spell_factor_config.lua; server/README.md "Class spell
-- factor"). Pure: no engine call. Tests: server/tests/spell_factor_test.lua. Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- What it scales: damage (not healing) a player deals with origin ORIGIN_SPELL, the origin of every spell hit, its
-- pulses and scripted strikes (Combat:execute and doTargetCombat in the spell scripts). What it leaves alone:
--   * weapon and auto-attack hits (ORIGIN_MELEE, ORIGIN_RANGED, ORIGIN_WAND) and conditions (ORIGIN_CONDITION: burns,
--     poisons and rots tick unscaled);
--   * keystone, support and archetype procs (ChaosKeystones.depth > 0): a share of a hit that already had the factor;
--   * damage dealt inside F.guard: hits that use ORIGIN_SPELL but are no spell of the class's damage model, the Templar
--     line's holy strike on a weapon hit (templar_combat.lua) and the Necromancer line's minion hits
--     (necro_minions.lua; the rotation model has no minions). The Beastmaster's companion bites are ORIGIN_NONE (no
--     event sees them); Feral Command and Pack Frenzy are spells and take the factor;
--   * healing of every kind.
-- Runes: the engine gives a rune's hit ORIGIN_SPELL too, so a rune used by a listed class takes its factor
-- (onHealthChange cannot tell a rune from an instant).

ChaosSpellFactor = ChaosSpellFactor or {}
local F = ChaosSpellFactor
F.depth = F.depth or 0

-- the factor of vocation `vocId` (1 when not listed) for a player of `level`: a class with a byLevel curve (O136) gets
-- the value on it (flat below the first point, linear between points, the last point's value above it) when the level is
-- known, else the byVocation value (the end of the curve)
function F.forVocation(vocId, cfg, level)
	cfg = cfg or ChaosSpellFactorConfig
	local id = tonumber(vocId) or -1
	local pts = level and cfg and cfg.byLevel and cfg.byLevel[id]
	if pts and #pts > 0 then
		if level <= pts[1][1] then
			return pts[1][2]
		end
		for i = 2, #pts do
			local a, b = pts[i - 1], pts[i]
			if level <= b[1] then
				return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
			end
		end
		return pts[#pts][2]
	end
	local v = cfg and cfg.byVocation and cfg.byVocation[id]
	return v or 1
end

-- a {level, factor} curve: flat below the first point, linear between points, the last value above it (a plain number is flat)
local function curveAt(pts, level)
	if type(pts) == "number" then
		return pts
	end
	if type(pts) ~= "table" or #pts == 0 then
		return 1
	end
	level = tonumber(level) or pts[#pts][1]
	if level <= pts[1][1] then
		return pts[1][2]
	end
	for i = 2, #pts do
		local a, b = pts[i - 1], pts[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
		end
	end
	return pts[#pts][2]
end
F.curveAt = curveAt

-- O873 (owner 2026-12-05: "Quero que a nossa tenha muitas builds, uma diversidade legal"): the spell factor. One spell of one
-- vocation deals x this on top of the class factor (spell_factor_config.lua `bySpell`: spell id -> {[vocation id] = number or
-- {level, factor} curve}); 1 for a spell or vocation not listed and without a spell id (a hit outside every cast context).
-- server/tools/rotation_sim.py --spells reads the same table: it lifts the attack spells that no rotation could be built on.
function F.spellFor(spellId, vocId, level, cfg)
	cfg = cfg or ChaosSpellFactorConfig
	local id = tonumber(spellId) or -1
	-- O1198: a spell whose cooldown became an even number of seconds deals x new / old, for every class
	local c = cfg and cfg.cooldown and cfg.cooldown[id] or 1
	local own = cfg and cfg.cooldownClass and cfg.cooldownClass[tonumber(vocId) or -1]
	if own then -- and the class's own curve, which keeps its best rotation where it was
		c = c * curveAt(own, level)
	end
	local row = cfg and cfg.bySpell and cfg.bySpell[id]
	local pts = row and row[tonumber(vocId) or -1]
	if not pts then
		return c
	end
	return c * curveAt(pts, level)
end

-- the spell factor of one damage value: the scope of F.factor (ORIGIN_SPELL damage, not healing, not a proc, not guarded) and
-- the spell of the cast context (`spellId`, nil outside one)
function F.bySpell(vocId, origin, combatType, spellOrigin, healingType, procActive, cfg, level, spellId)
	if procActive or F.depth > 0 or not spellId then
		return 1
	end
	if spellOrigin == nil or origin ~= spellOrigin or not combatType or combatType == 0 or combatType == healingType then
		return 1
	end
	return F.spellFor(spellId, vocId, level, cfg)
end

-- O430 (2026-11-06, owner: balance the classes far from the median DPS): the extra target factor. A spell cast that hits
-- several targets deals its damage to the first target at the class factor above and to every other target of the same cast
-- at the class factor x the extra target factor (spell_factor_config.lua `extra`: {level, factor} points like byLevel,
-- 1 for a class without one). It is the one lever that moves a class's pack damage and its single target damage apart:
-- a single-target class (Deadeye, Ranger) gets a factor above 1, an area caster (Mystic, Elementalist) below it.
function F.extraFor(vocId, cfg, level)
	cfg = cfg or ChaosSpellFactorConfig
	local pts = cfg and cfg.extra and cfg.extra[tonumber(vocId) or -1]
	if not pts or #pts == 0 or not level then
		return 1
	end
	if level <= pts[1][1] then
		return pts[1][2]
	end
	for i = 2, #pts do
		local a, b = pts[i - 1], pts[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
		end
	end
	return pts[#pts][2]
end

-- the extra target factor of one damage value: the same rule as F.factor (ORIGIN_SPELL damage, not healing, not a proc, not
-- guarded) and the vocation's `extra` curve at the level
function F.extra(vocId, origin, combatType, spellOrigin, healingType, procActive, cfg, level)
	if procActive or F.depth > 0 then
		return 1
	end
	if spellOrigin == nil or origin ~= spellOrigin or not combatType or combatType == 0 or combatType == healingType then
		return 1
	end
	return F.extraFor(vocId, cfg, level)
end

-- Is this hit on another target than the first one of the same cast? One cast deals all its hits inside one engine loop (the
-- same millisecond, well inside windowMs); the first target hit by an attacker after a quiet windowMs is the cast's first
-- target, and every later hit inside the window on another creature is an extra one (a second companion's hit on the first
-- target is not). state: a table kept by the caller { [attackerId] = { t, first } }; nowMs: the engine clock in ms
F.EXTRA_WINDOW_MS = 25
function F.additionalTarget(state, attackerId, targetId, nowMs, windowMs)
	windowMs = windowMs or F.EXTRA_WINDOW_MS
	local s = state[attackerId]
	if not s or nowMs - s.t > windowMs then
		state[attackerId] = {t = nowMs, first = targetId}
		return false
	end
	return targetId ~= s.first
end

-- the factor on one damage value: the vocation, origin and combat type of the hit; spellOrigin / healingType are the
-- engine's ORIGIN_SPELL and COMBAT_HEALING; procActive = a keystone proc is running
function F.factor(vocId, origin, combatType, spellOrigin, healingType, procActive, cfg, level)
	if procActive or F.depth > 0 then
		return 1
	end
	if spellOrigin == nil or origin ~= spellOrigin or not combatType or combatType == 0 or combatType == healingType then
		return 1
	end
	return F.forVocation(vocId, cfg, level)
end

-- O764: the caster early gain (spell_factor_config.lua `early`). The gain share of a level: flat below the first row, straight in
-- the logarithm of the level between rows, 0 above the last row
function F.earlyGain(level, cfg)
	cfg = cfg or ChaosSpellFactorConfig
	local e = cfg and cfg.early
	local pts = e and e.gain
	level = tonumber(level)
	if not pts or #pts == 0 or not level or level <= 0 then
		return 0
	end
	if level <= pts[1][1] then
		return pts[1][2]
	end
	for i = 2, #pts do
		local a, b = pts[i - 1], pts[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * math.log(level / a[1]) / math.log(b[1] / a[1])
		end
	end
	return 0
end

-- the typical caster magic level of a level (`early.refML`: linear between the rows, flat outside)
function F.earlyRefML(level, cfg)
	cfg = cfg or ChaosSpellFactorConfig
	local pts = cfg and cfg.early and cfg.early.refML
	level = tonumber(level) or 0
	if not pts or #pts == 0 then
		return 0
	end
	if level <= pts[1][1] then
		return pts[1][2]
	end
	for i = 2, #pts do
		local a, b = pts[i - 1], pts[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
		end
	end
	return pts[#pts][2]
end

-- the early factor of vocation `vocId` at `level` and `magicLevel` (1 for a vocation that is not listed, without a config, from
-- the level where the gain is 0): 1 + gain x clamp((refML + k) / (ML + k), tilt)
function F.earlyFor(vocId, level, magicLevel, cfg)
	cfg = cfg or ChaosSpellFactorConfig
	local e = cfg and cfg.early
	if not e or not e.vocations then
		return 1
	end
	local id, listed = tonumber(vocId), false
	for _, v in ipairs(e.vocations) do
		if v == id then
			listed = true
			break
		end
	end
	local g = listed and F.earlyGain(level, cfg) or 0
	if g <= 0 then
		return 1
	end
	local k = e.k or 20
	local ml = math.max(0, tonumber(magicLevel) or 0)
	local r = (F.earlyRefML(level, cfg) + k) / (ml + k)
	local lo, hi = e.tilt and e.tilt[1] or 1, e.tilt and e.tilt[2] or 1
	if r < lo then
		r = lo
	elseif r > hi then
		r = hi
	end
	return 1 + g * r
end

-- the early factor of one damage value: the scope of F.factor (ORIGIN_SPELL damage, not healing, not a proc, not guarded) and
-- never on a player target (`vsPlayer`): the gain is for the early hunts, PvP keeps its tuned numbers (pvp_model.py)
function F.early(vocId, origin, combatType, spellOrigin, healingType, procActive, cfg, level, magicLevel, vsPlayer)
	if procActive or F.depth > 0 or vsPlayer then
		return 1
	end
	if spellOrigin == nil or origin ~= spellOrigin or not combatType or combatType == 0 or combatType == healingType then
		return 1
	end
	return F.earlyFor(vocId, level, magicLevel, cfg)
end

-- run fn(...) with the factor off (an ORIGIN_SPELL hit that is not the class's spell damage); returns pcall's results
function F.guard(fn, ...)
	F.depth = F.depth + 1
	local res = {pcall(fn, ...)}
	F.depth = F.depth - 1
	return (table.unpack or unpack)(res)
end

return F
