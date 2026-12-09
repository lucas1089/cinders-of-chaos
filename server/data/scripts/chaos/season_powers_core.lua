-- season_powers_core.lua: the pure rules of the seasonal powers (O873 item 10, ChaosSeasonPowersCore). No engine calls,
-- so server/tests/season_powers_test.lua covers every rule. Numbers: season_powers_config.lua. Engine glue:
-- season_powers.lua. Balance: season_powers_model.py --check. Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosSeasonPowersConfig = ChaosSeasonPowersConfig or dofile("data/scripts/chaos/season_powers_config.lua")

ChaosSeasonPowersCore = ChaosSeasonPowersCore or {}
local P = ChaosSeasonPowersCore
P.cfg = ChaosSeasonPowersConfig

P.ELEMENTS = {fire = true, ice = true, energy = true, earth = true, death = true, holy = true, physical = true}

local function cfgOf(cfg)
	return cfg or P.cfg
end

function P.enabled(cfg)
	return cfgOf(cfg).enabled == true
end

-- the powers of a season id (an empty list for none, a standard character's realm 0, or while off)
function P.powers(seasonId, cfg)
	local c = cfgOf(cfg)
	if not P.enabled(c) or not seasonId or seasonId == 0 then
		return {}
	end
	return (c.seasons or {})[seasonId] or {}
end

local function hasSpell(list, id)
	for _, v in ipairs(list or {}) do
		if v == id then
			return true
		end
	end
	return false
end

-- does a power match a hit: an element power by the hit's element, a spells power by the spell of the cast
function P.matches(power, element, spellId)
	if power.kind == "element" then
		return element ~= nil and power.target == element
	elseif power.kind == "spells" then
		return spellId ~= nil and hasSpell(power.spells, tonumber(spellId))
	end
	return false
end

-- the damage factor of an attack spell hit of a character of season `seasonId`: the matching powers multiply, each
-- bonus clamped to cap. 1 for no season, no match, a heal (isAttack false) or while off.
function P.factor(seasonId, element, spellId, isAttack, cfg)
	local c = cfgOf(cfg)
	if not isAttack then
		return 1
	end
	local f = 1
	for _, power in ipairs(P.powers(seasonId, c)) do
		if P.matches(power, element, spellId) then
			local b = math.min(tonumber(power.bonus) or 0, c.cap or 0)
			f = f * (1 + math.max(0, b) / 100)
		end
	end
	return f
end

-- the names of a power's target in the window (English, pt-BR)
P.TARGET_NAMES = {
	fire = {"fire", "fogo"}, ice = {"ice", "gelo"}, energy = {"energy", "energia"}, earth = {"earth", "terra"},
	death = {"death", "morte"}, holy = {"holy", "sagrado"}, physical = {"physical", "físico"},
	spells = {"chosen spells", "magias escolhidas"},
}

-- the target name of a power in the language (pt = pt-BR): its element, or "chosen spells" for a spells power
function P.targetName(power, pt)
	local key = power.kind == "spells" and "spells" or power.target
	local names = P.TARGET_NAMES[key or ""]
	if not names then
		return tostring(key or "")
	end
	return pt and names[2] or names[1]
end

-- the window rows of a season: {key, name, target, targetName, bonus, text} in the language (pt = pt-BR); the bonus is
-- the one that applies (clamped to cap). Empty while off, for no season or a season without powers.
function P.list(seasonId, pt, cfg)
	local c = cfgOf(cfg)
	local out = {}
	for _, power in ipairs(P.powers(seasonId, c)) do
		local bonus = math.max(0, math.min(tonumber(power.bonus) or 0, c.cap or 0))
		out[#out + 1] = {key = power.key, name = pt and power.name_pt or power.name, text = pt and power.text_pt or power.text,
			target = power.kind == "spells" and "spells" or power.target, targetName = P.targetName(power, pt), bonus = bonus}
	end
	return out
end

-- the problems of a config (empty when fine)
function P.check(cfg)
	local c = cfgOf(cfg)
	local bad = {}
	local function add(s)
		bad[#bad + 1] = s
	end
	for id, list in pairs(c.seasons or {}) do
		if #list > (c.maxPowers or 0) then
			add("season " .. id .. ": " .. #list .. " powers, over maxPowers")
		end
		local keys = {}
		for _, p in ipairs(list) do
			local key = tostring(p.key)
			if keys[key] then
				add("season " .. id .. ": key " .. key .. " twice")
			end
			keys[key] = true
			if not (tonumber(p.bonus) and p.bonus > 0 and p.bonus <= (c.cap or 0)) then
				add(key .. ": bonus must be in (0, cap]")
			end
			if p.kind == "element" then
				if not P.ELEMENTS[p.target or ""] then
					add(key .. ": unknown element " .. tostring(p.target))
				end
			elseif p.kind == "spells" then
				if type(p.spells) ~= "table" or #p.spells == 0 then
					add(key .. ": no spells")
				end
			else
				add(key .. ": unknown kind " .. tostring(p.kind))
			end
			for _, f in ipairs({"name", "name_pt", "text", "text_pt"}) do
				if type(p[f]) ~= "string" or p[f] == "" then
					add(key .. ": no " .. f)
				end
			end
		end
	end
	return bad
end

return P
