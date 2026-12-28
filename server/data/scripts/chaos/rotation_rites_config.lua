-- rotation_rites_config.lua: the numbers of the rotation keystones (O873 item 6, "rites"). Pure data; rules in
-- rotation_rites_core.lua, engine glue in rotation_rites.lua. Design: server/README.md "Build diversity (O873)", phase 3.
--
-- A rite changes what a class casts, not only how hard. Narrow Rite: three chosen spells come back 40% sooner and every
-- other attack spell hits softer. Echoing Rite: one heavy spell strikes a second time and waits longer. Computed, not
-- measured: rotation_sim.py --rites --check holds each rite of every class at levels 500 and 1000 in the band of the
-- keystones (-15% to +10% of the class's best set) and holds that the rotation really moves.
--
-- ON since the owner's decision of 2026-12-09 ("faça o recomendado"): the two nodes are in the tree, appended after 708
-- (round 4), so every old tree and old build code stays valid: 709 Narrow Rite off 290 Headsman's Mark, 710 Echoing Rite
-- off 210 Undertow (client treedata/nodes.lua, groups 112 and 113). With enabled = false nothing changes: no cooldown, no
-- damage factor, no echo.

ChaosRotationRitesConfig = {
	enabled = true,

	-- the node ids and the tree flag (customStats key) each node carries (passivetree_data.lua; the rt* flags are keystones of
	-- the kind "rite" for the keystone cap, passivetree_core.lua).
	nodes = {
		{id = 709, flag = "rtNarrowRite"},
		{id = 710, flag = "rtEchoRite"},
	},

	-- Narrow Rite: the class's three rite spells (`classes` below, `triad`) cooldown x cooldown; every other attack spell of
	-- the caster deals x other. Ultimates and heals are untouched.
	narrow = {flag = "rtNarrowRite", cooldown = 0.60, other = 0.82},

	-- Echoing Rite: the class's echo spell (`classes` below, `echo`) strikes again delayMs after each hit for share of it,
	-- once (an echo never echoes); its cooldown x cooldown.
	echo = {flag = "rtEchoRite", share = 0.50, delayMs = 1000, cooldown = 1.40},

	-- the spells of each class (spell ids of spells_chaos.xml and the stock list), written by
	-- `python3 -I server/tools/rotation_sim.py --rites --write`: the triad is the class's three attack spells with the
	-- longest cooldown at level 1000 (no ultimate, no kept debuff, no utility), the echo spell the first of them.
	-- BEGIN rites (generated)
	classes = {
		warrior = {triad = {29, 37, 259}, other = 0.78, echo = 259, share = 0.68},
		juggernaut = {triad = {29, 37, 259}, other = 0.85, echo = 225, share = 1.00},
		berserker = {triad = {29, 37, 277}, other = 0.86, echo = 225, share = 0.93},
		ranger = {triad = {219, 286, 134}, other = 0.73, echo = 219, share = 0.57},
		deadeye = {triad = {219, 144, 218}, other = 0.69, echo = 219, share = 0.60},
		beastmaster = {triad = {286, 304, 23}, other = 0.97, echo = 216, share = 0.15},
		mystic = {triad = {313, 204, 312}, other = 0.79, echo = 204, share = 0.38},
		elementalist = {triad = {146, 206, 205}, other = 0.70, echo = 146, share = 0.54},
		illusionist = {triad = {231, 43, 313}, other = 0.93, echo = 231, share = 0.79},
		thief = {triad = {80, 241, 340}, other = 0.81, echo = 57, share = 0.75},
		ninja = {triad = {164, 240, 241}, other = 0.85, echo = 164, share = 0.21},
		samurai = {triad = {80, 244, 358}, other = 0.67, echo = 358, share = 0.15},
		necromancer = {triad = {119, 193, 113}, other = 0.78, echo = 119, share = 0.52},
		lich = {triad = {193, 183, 113}, other = 0.88, echo = 183, share = 1.00},
		bonelord = {triad = {119, 193, 120}, other = 0.75, echo = 384, share = 0.83},
		monk = {triad = {89, 393, 84}, other = 0.96, echo = 90, share = 0.33},
		shadowfist = {triad = {403, 393, 402}, other = 0.87, echo = 69, share = 0.29},
		ironsage = {triad = {412, 89, 393}, other = 0.88, echo = 393, share = 0.96},
		templar = {triad = {250, 131, 421}, other = 0.85, echo = 250, share = 0.86},
		inquisitor = {triad = {250, 138, 421}, other = 0.80, echo = 421, share = 0.15},
		sentinel = {triad = {250, 131, 421}, other = 0.81, echo = 421, share = 0.86},
	},
	-- END rites
}

return ChaosRotationRitesConfig
