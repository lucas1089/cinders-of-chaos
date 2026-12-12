-- new_spells_necro_core.lua: the pure rules of the Necromancer line's new spells (O982 lot 5, docs/NOVAS_MAGIAS.md 8) that are not
-- the attack kit's: the spell damage of Dark Pact and Soul Harvest, the minion parts of Graveyard Chill and Calcify, the heals, the
-- corpse bonus of Requiem of the Hollow. Numbers: new_spells_necromancer_config.lua (ChaosNewSpells.spells). No engine call.
-- Used by data/scripts/chaos/necro_lib.lua (spell factor, minion hit), necro_minions.lua (Calcify on a minion's hit taken),
-- new_spells_necro.lua (Soul Harvest stacks) and data/spells/chaos/_necro_new.lua (the casts). Test: tests/new_spells_necro_test.lua.

ChaosNecroNewCore = ChaosNecroNewCore or {}
local K = ChaosNecroNewCore

local floor, max, min = math.floor, math.max, math.min

local function spec(key)
	return ChaosNewSpells and ChaosNewSpells.spells and ChaosNewSpells.spells[key] or nil
end
K.spec = spec

-- the factor on the caster's own spells: Dark Pact (+spellDamage while its timer is up), Soul Harvest (+perKill a stack while
-- its timer is up, at most maxStacks); 1 when neither is up
function K.spellFactor(hasPact, hasHarvest, stacks)
	local f = 1
	local p = spec("dark_pact")
	if hasPact and p then
		f = f + p.spellDamage
	end
	local h = spec("soul_harvest")
	if hasHarvest and h then
		f = f + h.perKill * max(0, min(stacks or 0, h.maxStacks))
	end
	return f
end

-- the next stack count of Soul Harvest after a kill (the timer up), never above maxStacks
function K.harvestStack(stacks)
	local h = spec("soul_harvest")
	if not h then
		return stacks or 0
	end
	return min((stacks or 0) + 1, h.maxStacks)
end

-- the extra share of a minion's hit while its owner holds Graveyard Chill (0 without it)
function K.minionBonus(hasChill)
	local s = spec("graveyard_chill")
	return (hasChill and s) and s.minionDamage or 0
end

-- a hit a minion takes while its owner holds Calcify (the hit unchanged without it); damage numbers are negative or positive
function K.calcifyHit(value, hasCalcify)
	local s = spec("calcify")
	if not hasCalcify or not s or not value then
		return value
	end
	local v = value * (1 - s.minionTaken)
	return v < 0 and -floor(-v + 0.5) or floor(v + 0.5)
end

-- the raised maximum health of a minion under Calcify
function K.calcifyHealth(maxHealth)
	local s = spec("calcify")
	return floor((maxHealth or 0) * (1 + (s and s.minionHealth or 0)) + 0.5)
end

-- The heal of one of the line's heals on the caster: level x perLevel + magic level x perMl + pct of the maximum health (Corpse
-- Feast: pctNoCorpse when no corpse was eaten). Returns min, max (+-10%).
function K.heal(key, level, ml, maxHealth, corpse)
	local s = spec(key)
	if not s then
		return 0, 0
	end
	local pct = s.pct
	if s.pctNoCorpse and not corpse then
		pct = s.pctNoCorpse
	end
	local v = (level or 0) * (s.perLevel or 0) + (ml or 0) * (s.perMl or 0) + pct * (maxHealth or 0)
	return floor(v * 0.9), floor(v * 1.1)
end

-- the heal of a minion of the caster (Grave Restoration's shade, Bone Mending's minions): minionPct of its maximum health
function K.minionHeal(key, minionMax)
	local s = spec(key)
	return s and s.minionPct and floor(s.minionPct * (minionMax or 0)) or 0
end

-- Requiem of the Hollow: the factor of a cast with `corpses` corpses in its radius (+corpseBonus each, at most corpseMax)
function K.corpseFactor(corpses)
	local s = spec("requiem_hollow")
	if not s then
		return 1
	end
	return 1 + s.corpseBonus * max(0, min(corpses or 0, s.corpseMax))
end

-- Dark Pact's price: the health it takes, never the last point
function K.pactCost(health)
	local s = spec("dark_pact")
	if not s or not health or health <= 1 then
		return 0
	end
	return min(floor(health * s.healthCost), health - 1)
end

return K
