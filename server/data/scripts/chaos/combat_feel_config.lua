-- Combat feel (O872, server/README.md "Combat feel (O872)"): the free element death of every monster and its overkill burst.
-- Rules: combat_feel_core.lua (server/tests/combat_feel_test.lua). Engine glue: combat_feel.lua (notes the killing hit,
-- fed by combat_fx.lua) and cosmetics.lua (sends the death on the cosmetics opcode, action "kdis").
-- Lua 5.1 / LuaJIT and 5.3.
return {
	enabled = true,
	-- a hit is the killing blow only when the monster dies within this many ms of it and the killer is the hitter
	noteMs = 3000,
	-- notes kept at most (monsters a player hit and that did not die yet); the oldest go first when over it
	maxNotes = 4000,
	-- the dissolve mode of the killing element (client game_killdissolve shaders chaos_outfit_kd_<mode>): fire burns to ash,
	-- ice shatters, energy disintegrates, poison melts, death fades to smoke, physical collapses. A list: the first mode the
	-- server knows (cosmetics_config.lua `dissolve.modes`; melt, vapour, stone, sink and bones only from client pair 73)
	modes = {
		fire = {"burn"},
		ice = {"frost"},
		energy = {"pixels"},
		earth = {"melt", "sand"},
		death = {"vapour", "void"},
		holy = {"gold"},
		physical = {"ash"},
		lifedrain = {"void"},
		manadrain = {"void"},
		drown = {"vapour", "frost"},
	},
	fallback = "ash",
	-- the free death plays at this share of the mode's time and with no ground overlay and no tint: the paid dissolves of
	-- cosmetics_config.lua (O563, O597) keep their own mode, tint, overlay and full length on top
	speed = 0.75,
	-- overkill: the killing blow's damage past the health the monster had left is at least `share` of its max health
	-- (`minMaxHealth`: no burst on a monster of less health than that, a one-hit critter is no overkill)
	overkill = {
		share = 0.5,
		minMaxHealth = 50,
		-- the burst effect of the element (data/lib/chaos_vfx.lua / chaos_vfx_art.lua names), played by the client on the tile
		vfx = {
			fire = "fire_explosion",
			ice = "frost_nova",
			energy = "lightning_hit",
			earth = "toxic_burst",
			death = "bone_burst",
			holy = "aura_burst_gold",
			physical = "aura_burst_red",
			lifedrain = "aura_burst_violet",
			manadrain = "aura_burst_violet",
			drown = "frost_nova",
		},
	},
}
