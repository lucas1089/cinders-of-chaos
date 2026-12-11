-- onehit_balance_config.lua (O831, O970): the limits of the one-hit model, tools/onehit_model.py --check (CI). Plain table, loaded
-- with dofile (tools/survival_numbers.lua). Lua 5.1 / LuaJIT and Lua 5.3 compatible. No engine calls. server/README.md
-- "One hit of a hunt monster (O831)" has the method and the before / after tables.
return {
	-- the rank of the monster in the model (monster_tiers.lua ChaosTiers): "magic" (x1.30), the strongest rank of the hunt cap's
	-- common share. The elite ranks have their own run (eliteLimit); the Nemesis has its own cap (nemesis_config.lua hitCap)
	rank = "magic",
	-- --check: no common hunt monster's biggest hit takes more than this share of the frailest class's maximum health at
	-- the low end of the hunt that holds it
	limit = 0.70,
	-- O970: the same rule for the strongest rank of hunt_hitcap_config.lua eliteRanks (legendary, x1.70). Live tester run
	-- 2026-12-11: rare and legendary hunt monsters were not capped, a level 994 Mystic took Slagborer Queen hits of 74-86%
	eliteLimit = 0.70,
	-- the report lists the monsters over this share (--all lists every one)
	report = 0.50
}
