-- Run from server/: luajit tools/ashrite_numbers.lua (or lua5.3)
-- The Ashen Rite's numbers for tools/ashrite_model.py (O922), one line of key=value pairs per row:
--   ring d=N kills= seconds= alive= speed= magic= rare= gold= essences= orbs=   (solo)
--   party d=N n=5 kills= alive=                                               (a party of 5)
--   boss tier= mult= seconds=
--   seal goldPerRing=
--   spawn oneIn= cooldown= seasonOneIn=
--   gold minutes=   (the most gold minutes of a rite: R.maxGoldMinutes)
--   hunt level= kills=   (gold_faucets_balance_config.lua huntKills)
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/ashrite_config.lua")
dofile("data/scripts/chaos/ashrite_core.lua")
local R = ChaosAshRiteCore
local BC = dofile("data/scripts/chaos/gold_faucets_balance_config.lua")

for d, r in ipairs(cfg.rings) do
	print(string.format("ring d=%d kills=%d seconds=%d alive=%d speed=%d magic=%s rare=%s gold=%s essences=%d orbs=%d",
		d, r.kills, r.seconds, r.alive, r.speed, tostring(r.magic), tostring(r.rare), tostring(r.gold), r.essences, r.orbs))
	local p = R.ring(cfg, d, 5)
	print(string.format("party d=%d n=5 kills=%d alive=%d", d, p.kills, p.alive))
end
print(string.format("boss tier=%s mult=%s seconds=%d", cfg.boss.tier, tostring(cfg.boss.healthMult), cfg.boss.seconds))
print(string.format("seal goldPerRing=%s", tostring(cfg.seal.goldPerRing)))
print(string.format("spawn oneIn=%d cooldown=%d seasonOneIn=%d", cfg.spawn.oneIn, cfg.spawn.cooldownSeconds, cfg.season.oneIn))
print(string.format("gold minutes=%s", tostring(R.maxGoldMinutes(cfg))))
for _, row in ipairs(BC.huntKills) do
	print(string.format("hunt level=%d kills=%d", row[1], row[2]))
end
