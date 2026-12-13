-- Freestep (O1004, owner 2026-12-13): settings of freestep.lua. Pure logic: freestep_core.lua. Engine side: src-patch
-- 0101 (the rule in src/chaosfreestep.h, config.lua keys chaosFreestep and playerDiagonalSameStep, both default true).
-- Overview: server/README.md "Freestep (O1004)". Plain table, Lua 5.1 / LuaJIT and Lua 5.3.
--
-- Outside PvP a player walks through other players and through the summons of its party. This file names the PvP places
-- where everyone stays solid; the engine also keeps solid: PvP-zone tiles, a skull fight between the two (one attacked the
-- other), a guild war, two players whose PvP switch is on (O986), depot tiles, house door tiles, grounds without walk stack.
return {
	enabled = true, -- false: every player is marked solid by this script (the engine's rule then only passes own summons)
	tickMs = 1000,  -- every online player is looked at this often (a place change shows within this time)

	-- the PvP places (the names ChaosBlessings.pvpPlace gives: blessings.lua) where a player is solid
	places = {
		battleground = true, -- the battleground (and the Realm War's Frontier Field, a battleground match)
		arena = true,        -- the arena (1v1, 2v2, 3v3)
		siege = true,        -- the guild siege
		["pvp zone"] = true, -- a PvP-zone tile, and the Scorched Marches with its duels (ChaosPvpZone)
	},
	-- the Realm War Frontier (realmwar_config.lua zones[i].box): solid inside a zone box while the war is on
	frontier = true,
	-- the PvP switch (O986, pvp_optin.lua): flag 2, so two players with PvP on stay solid toward each other
	pvpSwitch = true,
	-- the guild wars of ours (guildwar.lua): the opposing guilds' members stay solid toward each other
	wars = true,
	maxRivals = 32, -- src/chaosfreestep.h MAX_RIVALS
}
