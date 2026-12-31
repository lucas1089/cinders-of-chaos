-- Gold the NPC shops pay for a character's items, for the balance telemetry (O1312; server/README.md "NPC sales in the
-- telemetry (O1312)"). NPC scripts run in their own Lua state and never see telemetry.lua, so a sale is added to a
-- storage of the character, one per level band (telemetry_config.lua goldBands): it counts in the band it was made in,
-- whatever the level is later.
-- telemetry.lua takes the storages (every sample, at the logout, before an hour is written) and empties them.
--   ChaosNpcGold.sold(player, gold)   in the NPC state, right after the gold was paid; always true, never an error
--   ChaosNpcGold.take(player)         telemetry.lua: {{band = label, level = its first level, gold = n}, ...} and empties, or nil when nothing was sold
-- The gold itself, the prices and the items are not touched. The storages are saved with the character, in the same
-- save as its money: a crash takes back both or none. Lua 5.1 / LuaJIT and 5.3.
ChaosNpcGold = ChaosNpcGold or {}
local G = ChaosNpcGold

-- its own block (server/README.md "Storage keys", tools/storage_blocks.json). A key keeps its band for good: other bands get new keys
G.AT = 7104300 -- os.time of the last sale not taken yet; 7104300 - 7104319 reserved
G.FIRST = G.AT + 1 -- + the number of the level band - 1
G.LAST = 7104319
G.MAX = 2000000000 -- a storage is a signed 32-bit number

-- the finer level bands of the telemetry (telemetry_config.lua), read once
function G.bands()
	if not (ChaosTelemetryConfig and ChaosTelemetryConfig.goldBands) then
		dofile("data/scripts/chaos/telemetry_config.lua")
	end
	return ChaosTelemetryConfig.goldBands
end

function G.label(band)
	return band[2] and (band[1] .. "-" .. band[2]) or (band[1] .. "+")
end

function G.keyOf(level)
	for i, b in ipairs(G.bands()) do
		if level >= b[1] and (not b[2] or level <= b[2]) and G.FIRST + i - 1 <= G.LAST then
			return G.FIRST + i - 1
		end
	end
	return nil
end

function G.sold(player, gold)
	pcall(function()
		gold = math.floor(tonumber(gold) or 0)
		if ChaosShopKeep and ChaosShopKeep.sale then -- the receipt of the trade window (O1328)
			ChaosShopKeep.sale.paid = ChaosShopKeep.sale.paid + gold
		end
		local key = gold > 0 and G.keyOf(player:getLevel())
		if key then
			local had = math.max(0, tonumber(player:getStorageValue(key)) or 0)
			player:setStorageValue(key, math.min(G.MAX, had + gold))
			player:setStorageValue(G.AT, os.time())
		end
	end)
	return true
end

function G.take(player)
	if (tonumber(player:getStorageValue(G.AT)) or 0) <= 0 then
		return nil
	end
	local out = {}
	for i, b in ipairs(G.bands()) do
		local key = G.FIRST + i - 1
		local gold = key <= G.LAST and tonumber(player:getStorageValue(key)) or 0
		if gold > 0 then
			out[#out + 1] = {band = G.label(b), level = b[1], gold = gold}
			player:setStorageValue(key, -1)
		end
	end
	player:setStorageValue(G.AT, -1)
	return out
end

return G
