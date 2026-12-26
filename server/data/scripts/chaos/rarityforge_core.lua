-- The Rarity Forge (O931): pure rules, no engine calls (tests/rarityforge_test.lua, tools/rarityforge_model.py).
-- Numbers: rarityforge_config.lua; engine glue: rarityforge.lua. Lua 5.1 / LuaJIT and 5.3.
--
--   K.validate(cfg)                               -> list of problems (empty when fine)
--   K.step(cfg, rarity)                           -> the step row of the item's rarity (place 1..5), nil at Divine / none
--   K.check(cfg, info, level)                     -> true | nil, reason (info: gear, rarity, unique, ruined, corrupted)
--   K.gold(cfg, rarity, ilvl, npcNow, npcNext)    -> gold of the step, true when the NPC floor set it
--   K.essenceId(layer, family, tier)              -> the item id of an essence (chaos_craftlayer_config.lua)
--   K.essencePlan(cfg, layer, step, count)        -> {{id, n}} to take | nil, have (count(id) -> carried)
--   K.divine(cfg, pity, src, misses)              -> {chance, left, certain} of the next Divine try
--   K.reasons                                      the refusal texts (English; pt-BR in i18n_strings.lua)

if not ChaosRarity then
	dofile("data/lib/chaos_rarity.lua")
end

ChaosRarityForgeCore = ChaosRarityForgeCore or {}
local K = ChaosRarityForgeCore
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min

local function num(v, d)
	v = tonumber(v)
	if not v or v ~= v or v == math.huge or v == -math.huge then
		return d or 0
	end
	return v
end

K.reasons = {
	unidentified = "This item is unidentified. Use a Scroll of Identify on it first.",
	notGear = "Only gear with a rarity can be forged.",
	unique = "Uniques keep their stats: they cannot be forged.",
	ruined = "A ruined item cannot be forged.",
	corrupted = "A corrupted item cannot be forged.",
	max = "This item is already Divine.",
	level = "The Rarity Forge opens at level %d."
}

function K.validate(cfg)
	local out = {}
	local function bad(text)
		out[#out + 1] = text
	end
	cfg = cfg or {}
	local st = cfg.storage or {}
	if st.base ~= 7103360 or st.last ~= 7103369 then
		bad("storage block is not 7103360 - 7103369")
	end
	if num(cfg.npcFloor) < 1.25 then
		bad("npcFloor under 1.25: a step could pay back at an NPC")
	end
	if num(cfg.ilvlDiv) <= 0 then
		bad("ilvlDiv must be positive")
	end
	local steps = cfg.steps or {}
	if #steps ~= ChaosRarity.STORED - 1 then
		bad("one step for every rarity below Divine (" .. (ChaosRarity.STORED - 1) .. ")")
	end
	local last = 0
	for i, s in ipairs(steps) do
		if num(s.gold) <= last then
			bad("step " .. i .. ": gold must rise")
		end
		last = num(s.gold)
		if num(s.tier) < 1 or num(s.tier) > 4 or num(s.count) < 1 then
			bad("step " .. i .. ": an essence tier 1..4 and a count")
		end
	end
	local d = cfg.divine or {}
	if num(d.chance) <= 0 or num(d.chance) >= 1 then
		bad("divine.chance must be in (0, 1)")
	end
	if type(d.pity) ~= "string" then
		bad("divine.pity names the chase pity source")
	end
	return out
end

function K.step(cfg, rarity)
	local rank = ChaosRarity.rank(rarity)
	if rank < 1 or rank >= ChaosRarity.STORED then
		return nil
	end
	return (cfg.steps or {})[rank]
end

function K.isDivineStep(rarity)
	return ChaosRarity.rank(rarity) == ChaosRarity.STORED - 1
end

function K.check(cfg, info, level)
	info = info or {}
	if info.unidentified then
		return nil, "unidentified"
	end
	if info.unique then
		return nil, "unique"
	end
	if not info.gear or ChaosRarity.rank(info.rarity) < 1 then
		return nil, "notGear"
	end
	if info.ruined then
		return nil, "ruined"
	end
	if info.corrupted then
		return nil, "corrupted"
	end
	if not K.step(cfg, info.rarity) then
		return nil, "max"
	end
	if num(level) < num(cfg.minLevel) then
		return nil, "level"
	end
	return true
end

-- npcNow / npcNext: what an NPC pays for the item now and after the step (ChaosItemPrices.priceFor)
function K.gold(cfg, rarity, ilvl, npcNow, npcNext)
	local s = K.step(cfg, rarity)
	if not s then
		return nil
	end
	local base = ceil(num(s.gold) * (1 + max(0, min(150, num(ilvl))) / num(cfg.ilvlDiv, 100)))
	local floorGold = ceil(num(cfg.npcFloor, 1.25) * max(0, num(npcNext) - num(npcNow)))
	if floorGold > base then
		return floorGold, true
	end
	return base, false
end

function K.essenceId(layer, family, tier)
	local tiers = #((layer.essences or {}).tiers or {})
	return num(layer.firstEssence) + (family - 1) * tiers + (tier - 1)
end

-- the essences to take for a step: the family held most first, then the next; nil when the tier is short
function K.essencePlan(cfg, layer, step, count)
	local fams = (layer.essences or {}).families or {}
	local held = {}
	local have = 0
	for f = 1, #fams do
		local id = K.essenceId(layer, f, step.tier)
		local n = max(0, floor(num(count(id))))
		held[#held + 1] = {id = id, n = n, f = f}
		have = have + n
	end
	table.sort(held, function(a, b)
		if a.n ~= b.n then
			return a.n > b.n
		end
		return a.f < b.f
	end)
	local need = num(step.count, 1)
	if have < need then
		return nil, have
	end
	local plan = {}
	for _, h in ipairs(held) do
		if need <= 0 then
			break
		end
		local take = min(need, h.n)
		if take > 0 then
			plan[#plan + 1] = {id = h.id, n = take}
			need = need - take
		end
	end
	return plan, have
end

-- the next Divine try: its chance with the misses so far (the chase pity's rule), the tries to the certain one
function K.divine(cfg, pity, src, misses)
	local p = num((cfg.divine or {}).chance)
	if not (pity and src) then
		return {chance = p, left = nil, certain = false}
	end
	local n = max(1, floor(num(src.n, 1)))
	local k = min(n - 1, max(0, floor(num(misses))))
	return {chance = pity.chance(p, src, k), left = n - k, certain = pity.forced(src, k)}
end
