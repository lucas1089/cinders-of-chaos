-- class_auras_core.lua: the auras and the debuff cap of the new spells of every class (O982, docs/NOVAS_MAGIAS.md 5, lot 0).
-- The party aura rule of the Templar line (templar_aura_core.lua: coveredBy, strongest wins, holdMs) made general: an aura has a
-- kind (ChaosNewSpells.AURA_KINDS), and inside a kind only the strongest aura a player stands in counts, never the sum. The
-- Templar's defence aura and a new damageTaken aura are one kind: the larger reduction counts (X.mergeTemplar). Then the one cap of
-- every new debuff on a monster (ChaosNewSpells.DEBUFF_CAP): -25% damage dealt, -15 resistance points and the rest, whatever the
-- number of casters and spells; a root or a stun holds no player and no boss (a boss is slowed instead); between players half.
--
-- Pure: no engine call. The engine side is data/scripts/chaos/new_spells_effects.lua; tests/class_auras_test.lua runs this file
-- and that one on a fake engine. Times in ms from the caller's clock. Plain Lua 5.1 / LuaJIT / 5.3.

ChaosClassAuras = ChaosClassAuras or {}
local X = ChaosClassAuras

local max, min, abs, floor = math.max, math.min, math.abs, math.floor

X.HOLD_MS = 1500       -- a covered state lasts this long (the think runs every 1000 ms), the Templar's holdMs
X.THINK_MS = 1000

local function NS()
	return ChaosNewSpells or {}
end

-- the kinds an aura may have (ChaosNewSpells.AURA_KINDS when it is loaded)
function X.kinds()
	local set = {}
	for _, k in ipairs(NS().AURA_KINDS or {"damageTaken", "damageDealt", "elemental", "regen", "crit", "dodge", "speed",
			"healingTaken", "mana"}) do
		set[k] = true
	end
	return set
end

function X.distance(a, b)
	if not a or not b or a.z ~= b.z then
		return math.huge
	end
	return max(abs(a.x - b.x), abs(a.y - b.y))
end

-- the players an aura source covers: itself always, and the members of its party (same `party` value, not nil) on its floor within
-- src.radius. src = {id, pos, party, radius}; players = list of {id, pos, party, dead}
function X.coveredBy(src, players)
	local out = {}
	for _, p in ipairs(players) do
		if not p.dead then
			if p.id == src.id then
				out[#out + 1] = p.id
			elseif src.party ~= nil and p.party == src.party and X.distance(src.pos, p.pos) <= (src.radius or 0) then
				out[#out + 1] = p.id
			end
		end
	end
	return out
end

-- One check. sources = list of {id, pos, party, radius, kind, value, spellId}; players as X.coveredBy takes them. Returns
-- best[player id][kind] = {value, source, spellId, untilMs}: in each kind the strongest (higher value, then the lower spell id,
-- then the lower source id, so the result never depends on the order).
function X.collect(sources, players, now, holdMs)
	local hold = holdMs or X.HOLD_MS
	local best = {}
	for _, s in ipairs(sources) do
		if s.kind and (s.value or 0) > 0 then
			for _, id in ipairs(X.coveredBy(s, players)) do
				local row = best[id] or {}
				best[id] = row
				local old = row[s.kind]
				if not old or s.value > old.value or (s.value == old.value and (s.spellId < old.spellId or
						(s.spellId == old.spellId and s.id < old.source))) then
					row[s.kind] = {value = s.value, source = s.id, spellId = s.spellId, untilMs = now + hold}
				end
			end
		end
	end
	return best
end

-- state[player id][kind] = what X.collect gave; a fresh check replaces it, a still-valid stronger entry stays (two sources'
-- thinks in one second cannot weaken a player's aura)
X.state = X.state or {}

function X.apply(fresh, now)
	for id, row in pairs(X.state) do
		for kind, s in pairs(row) do
			if now >= s.untilMs then
				row[kind] = nil
			end
		end
		if next(row) == nil then
			X.state[id] = nil
		end
	end
	for id, row in pairs(fresh) do
		local mine = X.state[id] or {}
		X.state[id] = mine
		for kind, s in pairs(row) do
			local old = mine[kind]
			if not old or now >= old.untilMs or s.value >= old.value then
				mine[kind] = s
			end
		end
	end
end

-- the value of a kind a player is under now (0 when none)
function X.value(id, kind, now)
	local row = X.state[id]
	local s = row and row[kind]
	if s and now < s.untilMs then
		return s.value
	end
	return 0
end

function X.clear(id)
	X.state[id] = nil
end

-- The state key of an aura spec: its kind, narrowed by `only` (an element name, or "dot" for damage over time) or, for an elemental
-- aura, by its one `element` ("damageTaken:physical", "damageDealt:dot", "elemental:death"). A narrowed aura is strongest-wins
-- among the auras of the same key only. An elemental aura with an `elements` list keeps the plain key (its line's own hook reads
-- it, new_spells_mystic.lua).
function X.auraKey(spec)
	if spec.only then
		return spec.kind .. ":" .. spec.only
	end
	if spec.kind == "elemental" and spec.element then
		return "elemental:" .. spec.element
	end
	return spec.kind
end

-- The damage taken factor of a new damageTaken aura on top of the Templar's aura (one kind: the larger reduction counts). The
-- Templar hook already applied (1 - templar); this returns the factor that brings the total to (1 - max(aura, templar)).
function X.mergeTemplar(templar, aura)
	templar, aura = templar or 0, aura or 0
	if aura <= templar then
		return 1
	end
	return (1 - aura) / (1 - templar)
end

-- an aura's or a debuff's value between players: X.pvpShare (half) of it
function X.pvp(value, againstPlayer)
	if againstPlayer then
		return value * (NS().PVP_SHARE or 0.5)
	end
	return value
end

-- keep the sign of an engine damage value, scale its size, round half up
function X.scale(value, factor)
	local v = floor(abs(value or 0) * factor + 0.5)
	return (value or 0) < 0 and -v or v
end

-- ---------------------------------------------------------------------------------------------------- the debuff cap
-- The axes of a debuff on a monster and their cap (ChaosNewSpells.DEBUFF_CAP): damageDealt (a share off the monster's hits),
-- resistance (points off every resistance), armour (a share off its flat armour), hitChance (a share off its chance to hit), slow
-- (a share off its speed).
function X.caps()
	return NS().DEBUFF_CAP or {damageDealt = 0.25, resistance = 15, armour = 0.40, hitChance = 0.30, slow = 0.60}
end

-- debuffs[creature id] = {[spell id] = {axis, value, untilMs, caster}}: one entry a spell (a recast by anyone refreshes it, a
-- stronger one replaces it), several spells add up to the cap
X.debuffs = X.debuffs or {}

function X.addDebuff(targetId, spellId, axis, value, untilMs, caster)
	local row = X.debuffs[targetId] or {}
	X.debuffs[targetId] = row
	local old = row[spellId]
	if old and old.value > value and old.untilMs > untilMs then
		return old
	end
	row[spellId] = {axis = axis, value = max(value, old and old.untilMs > untilMs and old.value or 0), untilMs = untilMs,
		caster = caster}
	return row[spellId]
end

-- the sum of the live debuffs of an axis on a creature, at most its cap; against a player half of that (X.pvp)
function X.debuffTotal(targetId, axis, now, againstPlayer)
	local row = X.debuffs[targetId]
	local sum = 0
	if row then
		for id, d in pairs(row) do
			if now >= d.untilMs then
				row[id] = nil
			elseif d.axis == axis then
				sum = sum + d.value
			end
		end
		if next(row) == nil then
			X.debuffs[targetId] = nil
		end
	end
	local cap = X.caps()[axis] or 0
	return X.pvp(min(sum, cap), againstPlayer)
end

function X.forgetDebuffs(targetId)
	X.debuffs[targetId] = nil
end

-- drop every creature whose debuffs all ran out (the think calls it, so a monster that died unseen is forgotten)
function X.pruneDebuffs(now)
	for id, row in pairs(X.debuffs) do
		for spellId, d in pairs(row) do
			if now >= d.untilMs then
				row[spellId] = nil
			end
		end
		if next(row) == nil then
			X.debuffs[id] = nil
		end
	end
end

-- the factor on a hit a debuffed monster deals (damageDealt) and on a hit it takes of an element (resistance points: a point is
-- one percent more damage, the cap 15 points)
function X.dealtFactor(attackerId, now, againstPlayer)
	return 1 - X.debuffTotal(attackerId, "damageDealt", now, againstPlayer)
end

function X.takenFactor(targetId, now, againstPlayer)
	return 1 + X.debuffTotal(targetId, "resistance", now, againstPlayer) / 100
end

-- What a control effect does on a target: kind "root" or "stun" (or "slow" with a value). target = {player, boss}. Returns
-- (kind, value): a root or a stun holds no player (nothing) and no boss (a slow of BOSS_ROOT_SLOW); a slow is capped by the slow axis
-- and halved on a player.
function X.control(kind, value, target)
	target = target or {}
	if kind == "root" or kind == "stun" then
		if target.player then
			return nil, 0
		end
		if target.boss then
			return "slow", NS().BOSS_ROOT_SLOW or 0.30
		end
		return kind, value or 0
	end
	if kind == "slow" then
		return "slow", X.pvp(min(value or 0, X.caps().slow), target.player)
	end
	return nil, 0
end

-- -------------------------------------------------------------------------------------------------- validation
-- the problems of the aura and debuff specs of the registry (ChaosNewSpells.spells): an aura has a known kind, a value in (0, 0.25]
-- and a radius 1-6; a debuff a known axis, a value in (0, its cap], a radius 0-5 and a duration
function X.validate(spells)
	local bad = {}
	local kinds, caps = X.kinds(), X.caps()
	for key, s in pairs(spells or {}) do
		local slot = s.slot or (NS().classOf and select(2, NS().classOf(s.id)))
		if slot == "aura" then
			if not kinds[s.kind] then
				bad[#bad + 1] = key .. ": aura kind " .. tostring(s.kind) .. " is not one of AURA_KINDS"
			end
			if type(s.value) ~= "number" or s.value <= 0 or s.value > 0.25 then
				bad[#bad + 1] = key .. ": an aura value is above 0 and at most 0.25"
			end
			if type(s.radius) ~= "number" or s.radius < 1 or s.radius > 6 then
				bad[#bad + 1] = key .. ": an aura radius is 1-6"
			end
		elseif slot == "debuff" then
			if caps[s.axis] == nil then
				bad[#bad + 1] = key .. ": debuff axis " .. tostring(s.axis) .. " is not one of DEBUFF_CAP"
			elseif type(s.value) ~= "number" or s.value <= 0 or s.value > caps[s.axis] then
				bad[#bad + 1] = key .. ": a debuff value is above 0 and at most the cap of its axis"
			end
			if type(s.durationMs) ~= "number" or s.durationMs < 1000 or s.durationMs > 30000 then
				bad[#bad + 1] = key .. ": a debuff lasts 1000-30000 ms"
			end
		end
	end
	table.sort(bad)
	return bad
end

return X
