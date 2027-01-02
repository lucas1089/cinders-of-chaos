-- Walking shots (walkshot.lua): the switch, the limits and the look. Plain data.
-- Off, or over a limit: nothing is launched. A boss then strikes its marked tiles at once, as its other attacks do.
return {
	enabled = true,
	maxPerOwner = 12,  -- shots in flight of one fight, pieces of a split counted; at least MAX_VOLLEY of the core
	maxShots = 120,    -- and of the whole server
	-- the missile from tile to tile (engine constant names), by element
	missile = {
		physical = "CONST_ANI_SPEAR", fire = "CONST_ANI_FIRE", ice = "CONST_ANI_ICE", energy = "CONST_ANI_ENERGYBALL",
		earth = "CONST_ANI_EARTH", death = "CONST_ANI_DEATH", holy = "CONST_ANI_HOLY"
	},
	fallback = "CONST_ANI_SMALLSTONE"
}
