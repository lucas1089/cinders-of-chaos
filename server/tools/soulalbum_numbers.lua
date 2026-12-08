-- Run from server/: luajit tools/soulalbum_numbers.lua (or lua5.3)
-- The Soul Album's numbers for tools/soulalbum_model.py (O930), one line of key=value pairs per row:
--   album slots= perPage= maxPerFamily= maxTotal= bestiaryMax=
--   dust soulRecycle= legendary=
--   band key= kps= studied= completed= price=   (a plain entry of the band: many spawns, no pace goal)
--   hunt level= kills=   (gold_faucets_balance_config.lua huntKills)
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/soulalbum_config.lua")
local bcfg = dofile("data/scripts/chaos/bestiary_config.lua")
dofile("data/scripts/chaos/soulalbum_core.lua")
dofile("data/scripts/chaos/bestiary_core.lua")
local K, BC = ChaosSoulAlbumCore, ChaosBestiaryCore
local GF = dofile("data/scripts/chaos/gold_faucets_balance_config.lua")

local best = bcfg.boss.bonus.damage or 0
for _, d in ipairs(bcfg.difficulties) do
	best = math.max(best, d.bonus.damage or 0)
end
print(string.format("album slots=%d perPage=%s maxPerFamily=%s maxTotal=%s bestiaryMax=%s", cfg.page.slots,
	tostring(cfg.bonus.perPage), tostring(cfg.bonus.maxPerFamily), tostring(cfg.bonus.maxTotal), tostring(best)))
print(string.format("dust soulRecycle=%s legendary=%s", tostring(cfg.dust.soulRecycle), tostring(cfg.dust.cardRecycle.Legendary or 0)))
for _, d in ipairs(bcfg.difficulties) do
	local th = BC.thresholds(d, 20, bcfg, 1)
	local kps = K.killsPerSoul(cfg, {th = th})
	print(string.format("band key=%s kps=%s studied=%d completed=%d price=%s", d.key, tostring(kps), th[2], th[4],
		tostring(cfg.dust.soulPrice[d.key])))
end
for _, row in ipairs(GF.huntKills) do
	print(string.format("hunt level=%d kills=%d", row[1], row[2]))
end
