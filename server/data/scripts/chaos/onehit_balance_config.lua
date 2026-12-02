-- onehit_balance_config.lua (O831): the limits of the one-hit model, tools/onehit_model.py --check (CI). Plain table, loaded
-- with dofile (tools/survival_numbers.lua). Lua 5.1 / LuaJIT and Lua 5.3 compatible. No engine calls. server/README.md
-- "One hit of a hunt monster (O831)" has the method and the before / after tables.
return {
	-- the rank of the monster in the model (monster_tiers.lua ChaosTiers): "magic" (x1.30), the strongest rank the hunt cap
	-- covers. The elite ranks (rare, legendary, nemesis: monster_defence_config.lua eliteRanks) are left out of the rule
	rank = "magic",
	-- --check: no common hunt monster's biggest hit takes more than this share of the frailest class's maximum health at
	-- the low end of the hunt that holds it
	limit = 0.70,
	-- the report lists the monsters over this share (--all lists every one)
	report = 0.50
}
