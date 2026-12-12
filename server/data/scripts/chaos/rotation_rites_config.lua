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
		warrior = {triad = {29, 37, 2}, other = 0.82, echo = 2, share = 0.30},
		juggernaut = {triad = {29, 37, 2}, other = 0.87, echo = 225, share = 0.25},
		berserker = {triad = {29, 37, 2}, other = 0.88, echo = 225, share = 0.41},
		ranger = {triad = {219, 286, 134}, other = 0.69, echo = 219, share = 0.15},
		deadeye = {triad = {219, 144, 218}, other = 0.74, echo = 219, share = 0.49},
		beastmaster = {triad = {23, 286, 304}, other = 0.94, echo = 216, share = 0.15},
		mystic = {triad = {313, 204, 203}, other = 0.79, echo = 204, share = 0.33},
		elementalist = {triad = {146, 206, 205}, other = 0.75, echo = 146, share = 0.50},
		illusionist = {triad = {231, 43, 38}, other = 0.90, echo = 231, share = 0.84},
		thief = {triad = {80, 241, 340}, other = 0.79, echo = 57, share = 0.15},
		ninja = {triad = {164, 240, 241}, other = 0.82, echo = 164, share = 0.21},
		samurai = {triad = {80, 244, 241}, other = 0.68, echo = 244, share = 0.50},
		necromancer = {triad = {119, 193, 113}, other = 0.74, echo = 119, share = 0.56},
		lich = {triad = {193, 113, 183}, other = 0.88, echo = 183, share = 1.00},
		bonelord = {triad = {119, 193, 113}, other = 0.82, echo = 120, share = 0.19},
		monk = {triad = {89, 393, 88}, other = 1.00, echo = 90, share = 0.41},
		shadowfist = {triad = {403, 393, 402}, other = 0.93, echo = 69, share = 0.56},
		ironsage = {triad = {412, 89, 393}, other = 0.86, echo = 393, share = 0.22},
		templar = {triad = {250, 131, 190}, other = 0.77, echo = 250, share = 1.00},
		inquisitor = {triad = {250, 138, 190}, other = 0.81, echo = 190, share = 0.15},
		sentinel = {triad = {250, 131, 190}, other = 0.75, echo = 190, share = 0.15},
	},
	-- END rites
}

return ChaosRotationRitesConfig
