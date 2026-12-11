-- The act bosses of the campaign (O966): pure logic, no engine calls (tests/campaign_bosses_test.lua). Lua 5.1 / LuaJIT and Lua 5.3.
-- The engine file is campaign_bosses.lua; the numbers are campaign_bosses_config.lua.

ChaosCampaignBossesCore = ChaosCampaignBossesCore or {}
local K = ChaosCampaignBossesCore

-- the row of a monster name (case-insensitive, byte for byte: the names hold no capital accented letter), or nil
function K.bossOf(cfg, name)
	if type(name) ~= "string" then
		return nil
	end
	local want = name:lower()
	for _, b in ipairs(cfg and cfg.bosses or {}) do
		if b.name:lower() == want then
			return b
		end
	end
	return nil
end

-- the new maximum and health of a boss after the factor `f` (H of its level), keeping its health share; nil when nothing moves
function K.scaled(maxHealth, health, f)
	maxHealth, health, f = tonumber(maxHealth), tonumber(health), tonumber(f)
	if not maxHealth or maxHealth <= 0 or not f or f == 1 then
		return nil
	end
	local newMax = math.max(1, math.floor(maxHealth * f + 0.5))
	local share = math.max(0, math.min(1, (health or maxHealth) / maxHealth))
	return newMax, math.max(1, math.floor(newMax * share + 0.5))
end

return K
