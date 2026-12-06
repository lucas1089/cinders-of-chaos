-- melee_slash_config.lua: which slash a melee auto attack hit shows (O878; rules: melee_slash_core.lua, engine glue:
-- melee_slash.lua, called by weapon_styles.lua; the effects: data/lib/chaos_slash_fx.lua, client pair 101;
-- server/README.md "Melee slashes (O878)"). Plain table. Lua 5.1 / LuaJIT and 5.3 compatible.
--
-- A basic melee hit (combat origin melee, not a spell's weapon strike, not a keystone's extra hit) that lands sends one
-- slash on the target, turned from the attacker to the target. The pick, first match wins:
--   1. a critical hit of an element with a `crit` entry: that effect
--   2. a club hit that dazed the monster (weapon_families.lua impact): `daze`
--   3. the element of the hit (the weapon's element part, a rarity element, a non-physical hit): `elements`
--   4. a physical hit of a vocation line in `lines`: that line's set of `elements`
--   5. a physical hit: the weapon family's set of `physical` (fist: no weapon in the hands)
-- An element in `keep` sends no slash: its effect of before stays (ice: combat_fx.lua's imbue_ice). A set is used in turn,
-- one name after the other for each attacker. Every name is a base name of chaos_slash_fx_ids.lua (a slash or a thrust
-- adds its heading). Below client pair 101 nothing of this runs: the hit shows what it showed before.
return {
	-- false: no slash (the hit shows what it showed before)
	enabled = true,

	-- one slash per attacker per minGapMs at most: a fast attacker (tempo, dual wield) does not flood the screen
	minGapMs = 450,
	-- the rate book forgets an attacker after this long without a slash
	forgetMs = 60000,

	-- at pair 101 the slash carries the element: the small element sprite of combat_fx.lua is not sent for a melee hit whose
	-- element has a set here (ice keeps it)
	replaceImbue = true,

	physical = {
		sword = {"sl_steel_drawcut", "sl_steel_cleave", "sl_steel_xcut"},
		axe = {"sl_steel_whirl", "sl_steel_cleave"},
		club = {"sl_steel_crater"},
		fist = {"sl_steel_xcut"}
	},

	-- a club hit that dazed the monster
	daze = "sl_gale_boulder",

	elements = {
		fire = {"sl_flame_arc", "sl_flame_sweep"},
		death = {"sl_void_riftcut", "sl_void_claws", "sl_void_cleave"},
		holy = {"sl_holy_slash", "sl_holy_cleave"},
		earth = {"sl_venom_lash", "sl_venom_fangs"},
		energy = {"sl_astral_slash", "sl_astral_thrust"},
		bleed = {"sl_blood_rend", "sl_blood_claw", "sl_blood_reap"},
		wind = {"sl_gale_crescent", "sl_gale_flurry"}
	},

	-- a critical hit of these elements
	crit = {fire = "sl_flame_burst", holy = "sl_holy_cross"},

	-- the physical hits of a vocation line take the set of an element: Berserker (14) bleeds, the Samurai (13) and the Monk
	-- line (17, 18, 19) cut with wind, the Templar line (23, 24, 25) with holy light
	lines = {[14] = "bleed", [13] = "wind", [17] = "wind", [18] = "wind", [19] = "wind", [23] = "holy", [24] = "holy",
		[25] = "holy"},

	-- elements whose effect of before stays: no slash
	keep = {ice = true}
}
