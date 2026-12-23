-- weapon_dps_core.lua: the "Estimated DPS" line of a weapon's tooltip (owner debug item 79: "Faça um medidor de DPS pra
-- cada arma. Pode ser estimado."). Pure Lua, no engine calls except the optional ItemType reads in D.forItem
-- (tests/weapon_dps_test.lua). It is an ESTIMATE of the damage of the auto attack of one weapon on a monster that does
-- not defend, the same model tools/weapon_sim.py checks the weapon styles with:
--   max hit  = round(level / 5 (integer) + ((skill / 4 + 1) * (attack / 3) * 1.03) / attack factor)     engine, Weapons::getMaxWeaponDamage
--   mean hit = (min + max) / 2, min 0 for melee and a fifth of the level (rounded up) for a launcher    the hit is a bell curve
--   hit      = mean hit x the style factor of weapon_styles.lua (two-handed melee, bow, crossbow: weapon_balance_core.lua)
--              x the auto attack power (level and skill: weapon_power_core.lua) when that script is loaded
--   hit      = x the family price (O454: familyFactor, the axe and the club 0.975) when the caller passes it
--   DPS      = hit x hit chance (launchers) / interval in seconds
-- The attack is the item's own (a rarity roll writes it as an attribute), the skill is the character's best melee skill
-- (one melee skill) or distance skill, the interval is "Your Attack Interval" of the tooltip. The character's own factors
-- (O1100, owner 2026-12-23 "deixe o dps baseado no personagem e deixe claro que exclui as defesas dos monstros"): the
-- stance (`factor`, D.stanceFactor), the class (`vocFactor`, D.vocFactor) and, put on by the tooltip, the passive tree, the
-- damage pool and the class damage factor (combat_stats.lua S.treeFactor). Left out: the monster's armour, defence and
-- resistances (the client says so under the number), critical hits, procs and the second hand. Lua 5.1 / LuaJIT and 5.3.
-- Wands and rods (O353, owner 2026-10-31 "mostre o ataque dos rods tambem, juntamente com o dps deles"): their hit is
-- the flat min..max of weapons.xml x a factor (weapon_styles.lua: the magic level against the typical one of the level,
-- weapon_skill_core.lua wandFactor, x the auto attack power, weapon_power_core.lua levelFactor "wand"); D.wandHit and
-- D.wandEstimate take that factor. The engine does not give weapons.xml numbers to Lua, so D.collectWands reads them
-- from the generated item tables of data/lib (chaos_base_wands.lua for the stock ones).
ChaosWeaponDps = ChaosWeaponDps or {}
local D = ChaosWeaponDps

local floor = math.floor

local function num(v)
	return tonumber(v) or 0
end

-- Weapons::getMaxWeaponDamage (fight mode factor 1: the offensive stance)
function D.maxHit(level, skill, attack, factor)
	local f = num(factor)
	if f <= 0 then
		f = 1
	end
	return floor(floor(num(level) / 5) + ((num(skill) / 4 + 1) * (num(attack) / 3) * 1.03) / f + 0.5)
end

-- the engine's attack factor of a fight mode (Player::getAttackFactor): 1 offensive, 2 balanced, 3 defensive
function D.stanceFactor(mode)
	return ({[2] = 1.2, [3] = 2})[num(mode)] or 1
end

-- the classes whose weapon hits the engine multiplies: data/XML/chaos_vocations*.xml <formula meleeDamage distDamage>, which
-- Lua cannot read from the engine; every other vocation is 1 (tests/weapon_dps_test.lua holds the table to the XML files)
D.VOC_DAMAGE = {
	melee = {[11] = 1.2, [12] = 1.2, [13] = 1.3, [14] = 1.05, [17] = 1.2, [18] = 1.2, [19] = 1.1, [25] = 0.9},
	distance = {[11] = 1.2, [12] = 1.2, [13] = 1.3, [15] = 0.9},
}

-- the class factor of a weapon hit: the XML factor x the cut of a class with a shortened attack interval (classes.lua speedComp)
function D.vocFactor(vocId, kind)
	local id = num(vocId)
	local CL = ChaosClasses
	return ((D.VOC_DAMAGE[kind] or {})[id] or 1) * (CL and CL.speedComp and CL.speedComp(id) or 1)
end

-- the parts of one landing hit: low, top (the engine's roll range) and the factor on it (style, auto attack power, family);
-- nil when the hit cannot be worked out. p as in D.estimate (the interval is not read).
local function hitParts(p)
	if type(p) ~= "table" then
		return nil
	end
	local attack, level = num(p.attack), num(p.level)
	if attack <= 0 or level < 1 then
		return nil
	end
	local top = D.maxHit(level, p.skill, attack, p.factor)
	local low = 0
	if p.launcher then
		low = math.min(top, -floor(-level / 5)) -- ceil(level / 5)
	end
	local style = p.styleFactor
	if style == nil then
		local WB = ChaosWeaponBalance
		style = WB and WB.hitFactor and WB.hitFactor(level, p.twoHanded, p.launcher, p.weaponType) or 1
	end
	-- the auto attack power of weapon_power_core.lua (level and skill), when the script is loaded; an explicit styleFactor
	-- (a test, a caller that works the style out itself) stands for the whole multiplier
	local power = 1
	local WP = ChaosWeaponPower
	if WP and WP.hitFactor and p.styleFactor == nil then
		local kind = p.launcher and "distance" or (p.weaponType and "melee") or nil
		if kind then
			power = WP.hitFactor(kind, level, p.skill)
		end
	end
	-- the price of the weapon's family (O454, weapon_families_core.lua F.single: the axe and the club hit a little under 1), when the
	-- caller says the wielder gets the traits; the sword's tempo and the axe's cleave are not in an estimate of one target
	local family = tonumber(p.familyFactor)
	if family and family > 0 then
		power = power * family
	end
	-- the class factor stretches the top of the roll, as the engine does (a launcher's low end stays)
	local voc = tonumber(p.vocFactor)
	if voc and voc > 0 then
		top = math.max(low, top * voc)
	end
	return low, top, style * power
end

-- p = {level, skill, attack, interval (ms), launcher = "bow" | "crossbow" | nil, twoHanded = bool, weaponType = "sword" |
-- "club" | "axe" | nil, hitChance = percent (launchers), factor = attack factor (default 1), styleFactor = override,
-- vocFactor = class factor (default 1)}
-- Returns the estimate (damage per second, a number) or nil when it cannot be worked out.
function D.estimate(p)
	if type(p) ~= "table" or num(p.interval) <= 0 then
		return nil
	end
	local low, top, k = hitParts(p)
	if not low then
		return nil
	end
	local chance = 1
	if p.launcher then
		local hc = num(p.hitChance)
		chance = hc > 0 and math.min(100, hc) / 100 or 1
	end
	return (low + top) / 2 * k * chance / (num(p.interval) / 1000)
end

-- the lowest and highest landing hit of the auto attack (F46: Inspect showed the average next to a record of damage
-- dealt, so the average could read above the "highest"): lo, hi before rounding, the same factors as D.estimate and no
-- hit chance (a miss is no hit); nil when the hit cannot be worked out. p as in D.estimate (the interval is not read).
function D.hitRange(p)
	local low, top, k = hitParts(p)
	if not low then
		return nil
	end
	return low * k, top * k
end

-- the number the tooltip shows: a whole number, nil when there is nothing to show
function D.round(dps)
	dps = tonumber(dps)
	if not dps or dps <= 0 then
		return nil
	end
	return floor(dps + 0.5)
end

-- a wand or rod hit: lo, hi (whole numbers) of the flat min..max x factor; nil when there is nothing to show
function D.wandHit(min, max, factor)
	min, max, factor = num(min), num(max), num(factor)
	if max <= 0 or factor <= 0 then
		return nil
	end
	if min > max then
		min, max = max, min
	end
	return floor(min * factor + 0.5), floor(max * factor + 0.5)
end

-- p = {min, max, factor, interval (ms)}: damage per second of a wand or rod (every shot hits)
function D.wandEstimate(p)
	if type(p) ~= "table" or num(p.interval) <= 0 then
		return nil
	end
	local lo, hi = D.wandHit(p.min, p.max, p.factor)
	if not lo then
		return nil
	end
	return (num(p.min) + num(p.max)) / 2 * num(p.factor) / (num(p.interval) / 1000)
end

-- the wand and rod table {[server id] = {min, max}} from item tables: each a list or a map of entries
-- {id?, stats = {wandMin, wandMax}} (the map key is the id when the entry has none): data/lib/chaos_base_wands.lua (the
-- stock ones, tools/gen_base_wands.py from data/items/base_weapons.csv) and the generated tables of our items
function D.collectWands(tables)
	local out = {}
	local function walk(t, key, depth)
		if type(t) ~= "table" or depth > 4 then
			return
		end
		local st = t.stats
		if type(st) == "table" and tonumber(st.wandMax) and tonumber(st.wandMax) > 0 then
			local id = tonumber(t.id) or tonumber(key)
			if id then
				out[id] = {min = tonumber(st.wandMin) or 0, max = tonumber(st.wandMax)}
			end
			return
		end
		for k, v in pairs(t) do
			if type(v) == "table" and k ~= "stats" then
				walk(v, k, depth + 1)
			end
		end
	end
	for _, t in ipairs(tables or {}) do
		walk(t, nil, 0)
	end
	return out
end

-- the weapon types an estimate is made for (items.xml weaponType names)
D.MELEE = {sword = true, club = true, axe = true}

return D
