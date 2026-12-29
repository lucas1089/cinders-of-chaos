-- The edge of the protection zone round every waypoint and teleport (O1256; pz_border_core.lua, pz_border.lua; client
-- game_placemarks pzborder.lua; server/README.md "Edge of the protection zone (O1256)"). Plain table, no engine calls.
return {
	enabled = true,
	-- tiles round a waypoint or a teleport (same floor, both axes): the edge of a protection zone inside it is shown. A
	-- campaign city's plaza is 40 x 40 with the waypoint in the middle, so 24 shows its whole edge
	radius = 24,
	-- a client asks for squares of 16 x 16 tiles: at most this many in one message, none farther than `reach` tiles
	maxChunks = 6,
	reach = 40,
	limitMs = 200, -- one question of a player in this time
	cacheS = 120,  -- the tiles of a square are read again after this many seconds (a teleport made while the server runs)
	cacheMax = 6000, -- squares kept; over it the cache starts again
	-- action ids of the waypoints that are not a teleport item: the campaign's seals and stones (campaign_config.lua
	-- aid.waypoint, on the ground) and the base map's waypoints (one a town)
	waypointIds = {{47131, 47131}, {7000, 7017}}
}
