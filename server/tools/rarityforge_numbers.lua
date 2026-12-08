-- Run from server/: luajit tools/rarityforge_numbers.lua (or lua5.3)
-- The Rarity Forge's numbers for tools/rarityforge_model.py (O931), one line of key=value pairs per row:
--   forge ilvlDiv= npcFloor= minLevel= chance= pity=
--   step place= gold= tier= count= tierName= tierMin= tierGold=
--   npc place= items= floorHits= worstRatio= worstId= worstIlvl= maxGain=   (every gear id of the NPC price table,
--       item level 0 / 50 / 100 / 150: gold of the step over the NPC sale gain of the step)
--   divine p= n= ramp= mean= shift= derived=
--   hunt level= gold=   (hunt_gold_config.lua hunting)
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/lib/chaos_rarity.lua")
dofile("data/lib/chaos_item_prices.lua")
dofile("data/scripts/chaos/rarityforge_core.lua")
dofile("data/scripts/chaos/chase_pity_core.lua")
local K, P, R, CPK = ChaosRarityForgeCore, ChaosItemPrices, ChaosRarity, ChaosChasePityCore
local cfg = dofile("data/scripts/chaos/rarityforge_config.lua")
local layer = dofile("data/lib/chaos_craftlayer_config.lua")
local pity = dofile("data/scripts/chaos/chase_pity_config.lua")
local gold = dofile("data/scripts/chaos/hunt_gold_config.lua")

print(string.format("forge ilvlDiv=%s npcFloor=%s minLevel=%s chance=%s pity=%s", tostring(cfg.ilvlDiv),
	tostring(cfg.npcFloor), tostring(cfg.minLevel), tostring(cfg.divine.chance), tostring(cfg.divine.pity)))
for place, s in ipairs(cfg.steps) do
	local t = layer.essences.tiers[s.tier]
	print(string.format("step place=%d gold=%d tier=%d count=%d tierName=%s tierMin=%d tierGold=%d", place, s.gold, s.tier,
		s.count, t.name, t.minLevel, t.gold))
end

local ids = {}
for id in pairs(P.data.gear or {}) do
	if P.basePrice(id) > 0 then
		ids[#ids + 1] = id
	end
end
table.sort(ids)
for place = 1, #cfg.steps do
	local rarity = R.idOfRank(place)
	local hits, worst, worstId, worstIlvl, maxGain = 0, math.huge, 0, 0, 0
	for _, id in ipairs(ids) do
		for _, ilvl in ipairs({0, 50, 100, 150}) do
			local now = P.priceFor(id, {rarity = rarity, ilvl = ilvl})
			local nxt = P.priceFor(id, {rarity = R.idOfRank(place + 1), ilvl = ilvl})
			local g, fl = K.gold(cfg, rarity, ilvl, now, nxt)
			local gain = nxt - now
			if fl then
				hits = hits + 1
			end
			if gain > maxGain then
				maxGain = gain
			end
			if gain > 0 and g / gain < worst then
				worst, worstId, worstIlvl = g / gain, id, ilvl
			end
		end
	end
	print(string.format("npc place=%d items=%d floorHits=%d worstRatio=%.4f worstId=%d worstIlvl=%d maxGain=%d", place,
		#ids, hits, worst, worstId, worstIlvl, maxGain))
end

local src = CPK.source(pity, cfg.divine.pity)
local ramp = src.ramp or pity.ramp or 0.25
print(string.format("divine p=%s n=%d ramp=%s mean=%.4f shift=%.4f derived=%d", tostring(src.p), src.n, tostring(ramp),
	CPK.meanEvents(src.p, src.n, ramp), CPK.shift(src.p, src.n, ramp), CPK.deriveN(src.p, ramp, pity.maxShift or 0.10)))
for _, row in ipairs(gold.hunting) do
	print(string.format("hunt level=%d gold=%d", row[1], row[2]))
end
