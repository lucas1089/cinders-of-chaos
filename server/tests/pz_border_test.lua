-- Run from the server/ folder: luajit tests/pz_border_test.lua (and lua5.3; CI runs both)
-- The edge of the protection zone round every waypoint and teleport (O1256; pz_border_core.lua, pz_border.lua and the action
-- `pz` of place_marks.lua): which sides are an edge, the reach of a waypoint, walls and rocks, squares that meet, what a
-- client may ask, the cache, the engine glue on a fake map.
local failures, checks = 0, 0
local function eq(a, b, label)
	checks = checks + 1
	if a ~= b then
		failures = failures + 1
		io.write("FAIL " .. label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")\n")
	end
end

dofile("data/scripts/chaos/pz_border_core.lua")
local K = ChaosPzBorderCore
local cfg = dofile("data/scripts/chaos/pz_border_config.lua")
local campaign = dofile("data/scripts/chaos/campaign_config.lua")
eq(K.isWaypoint(cfg, campaign.aid.waypoint), true, "the campaign's waypoint seal")
eq(K.isWaypoint(cfg, 7000) and K.isWaypoint(cfg, 7017), true, "the base map's waypoints")
eq(K.isWaypoint(cfg, 0) or K.isWaypoint(cfg, nil) or K.isWaypoint(cfg, 7018) or K.isWaypoint(cfg, campaign.aid.portal), false, "others")

-- a map: open ground everywhere, a zone, blocked tiles, anchors
local function world(c, zone, blocked, anchors)
	local calls, clock = 0, 0
	local R = K.newReader(c, function(x, y, z)
		calls = calls + 1
		if z ~= 7 then
			return nil
		end
		local k = x .. "," .. y
		return zone(x, y), not blocked[k], anchors[k] == true
	end, function() return clock end)
	local W = {R = R}
	-- the edge of the squares from..to as "x,y" -> mask
	function W.edges(from, to)
		local out, n = {}, 0
		for cy = from, to do
			for cx = from, to do
				local e = R.edges(cx, cy, 7)
				for j = 1, #e, 2 do
					out[(cx * 16 + e[j] % 16) .. "," .. (cy * 16 + math.floor(e[j] / 16))] = e[j + 1]
					n = n + 1
				end
			end
		end
		return out, n
	end
	function W.calls() return calls end
	function W.wait(s) clock = clock + s end
	return W
end
local function box(x1, y1, x2, y2)
	return function(x, y) return x >= x1 and x <= x2 and y >= y1 and y <= y2 end
end

-- a camp of 10 x 10 over four squares, the waypoint in the middle
local e, n = world(cfg, box(11, 11, 20, 20), {}, {["15,15"] = true}).edges(0, 1)
eq(n, 36, "the ring of a 10 x 10 zone")
eq(e["11,11"], 9, "north west corner: up and left"); eq(e["20,20"], 6, "south east corner: right and down")
eq(e["15,11"], 1, "north side"); eq(e["16,20"], 4, "south side, the next square"); eq(e["15,15"], nil, "inside: nothing")
eq(select(2, world(cfg, box(11, 11, 20, 20), {}, {}).edges(0, 1)), 0, "no waypoint and no teleport near: no line")
eq(select(2, world(cfg, function() return false end, {}, {["15,15"] = true}).edges(0, 1)), 0, "no zone: no line")

-- the reach of a waypoint
e = world(cfg, box(-100, 10, 100, 20), {}, {["0,15"] = true}).edges(-3, 3)
eq(e[cfg.radius .. ",10"], 1, "the last tile in reach"); eq(e[(cfg.radius + 1) .. ",10"], nil, "one more: none")
eq(e[-cfg.radius .. ",20"], 4, "the other way too")
eq(cfg.radius >= 20, true, "the whole plaza of a campaign city (40 x 40)")

-- a wall north of the zone has no line, its door has; a rock on the edge does not break the line
local wall = {}
for x = 0, 31 do
	wall[x .. ",10"] = true
end
wall["16,10"] = nil
wall["14,21"] = true
wall["12,20"] = true
e = world(cfg, box(11, 11, 20, 20), wall, {["15,15"] = true}).edges(0, 1)
eq(e["13,11"], nil, "a wall: nobody leaves there"); eq(e["16,11"], 1, "the door")
eq(e["14,20"], 4, "a rock outside"); eq(e["12,20"], 4, "a rock on the zone's own edge")

-- what a client may ask
local pos = {x = 100, y = 100, z = 7}
eq(#K.wanted(cfg, {z = 7, k = {{6, 6}, {6, 6}, {5, 6}}}, pos), 2, "each square once")
eq(#K.wanted(cfg, {z = 8, k = {{6, 6}}}, pos), 0, "another floor")
eq(#K.wanted(cfg, {z = 7, k = {{60, 6}, {6.5, 6}, {"x", 1}, 5, {1e308, 0 / 0}}}, pos), 0, "far away or no square")
eq(#K.wanted(cfg, nil, pos) + #K.wanted(cfg, {z = 7, k = 3}, pos), 0, "no list")
local many = {}
for i = 0, 8 do
	many[#many + 1] = {5 + i % 3, 5 + math.floor(i / 3)}
end
eq(#K.wanted(cfg, {z = 7, k = many}, pos), cfg.maxChunks, "at most maxChunks")

-- the cache: read once, again after cacheS
local w = world(cfg, box(11, 11, 20, 20), {}, {["15,15"] = true})
w.edges(0, 1)
local c1 = w.calls()
w.edges(0, 1)
eq(w.calls(), c1, "read once")
w.wait(cfg.cacheS)
w.edges(0, 1)
eq(w.calls() > c1, true, "read again after cacheS")
w = world(cfg, function() return false end, {}, {})
w.R.edges(0, 0, 7)
eq(w.calls(), 256, "a square with no zone costs its own tiles only")

-- ---------------------------------------------------------------- the engine glue: ask on opcode 129, the answer
TILESTATE_PROTECTIONZONE, TILESTATE_TELEPORT, TILESTATE_BLOCKSOLID, TILESTATE_IMMOVABLEBLOCKSOLID = 1, 2, 4, 8
local itemAid = {}
Tile = function(x, y, z)
	if z ~= 7 then
		return nil
	end
	local t = {}
	function t:getGround() return {getActionId = function() return x == 15 and y == 15 and 47131 or 0 end} end
	function t:hasFlag(f) return f == TILESTATE_PROTECTIONZONE and box(11, 11, 20, 20)(x, y) or f == TILESTATE_TELEPORT and x == 300 end
	function t:getItems() return itemAid[x .. "," .. y] and {{getActionId = function() return itemAid[x .. "," .. y] end}} or {} end
	return t
end
local registry, sent, limited = {}, {}, false
CreatureEvent = function(name)
	local ev = {}
	function ev:type() end
	function ev:register() registry[name] = self end
	return ev
end
ChaosOpcodes = {placeMarks = 129}
local message
Chaos = {
	send = function(_, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} return true end,
	decode = function() return message end,
	limited = function() return limited end
}
dofile("data/scripts/chaos/place_marks.lua")
dofile("data/scripts/chaos/pz_border.lua")
local player = {getId = function() return 1 end, getPosition = function() return {x = 15, y = 15, z = 7} end}
local ask = registry.ChaosPlaceMarksExtended.onExtendedOpcode
message = {action = "pz", data = {z = 7, k = {{0, 0}, {2, 0}}}}
ask(player, 129, "x")
eq(#sent, 1, "one answer"); eq(sent[1].action, "pz", "its action"); eq(sent[1].op, 129, "its opcode")
eq(sent[1].data.z, 7, "the floor"); eq(#sent[1].data.k, 2, "both squares, the empty one too")
eq(#sent[1].data.k[1][3], 18, "nine edge tiles of the first square"); eq(#sent[1].data.k[2][3], 0, "nothing in the second")
eq(ChaosPlaceMarks.drawsLabels(player), false, "asking is no hello")
limited = true
ask(player, 129, "x")
eq(#sent, 1, "too fast: dropped")
limited = false
message = {action = "pz", data = {z = 6, k = {{0, 0}}}}
ask(player, 129, "x")
eq(#sent, 1, "another floor: no answer")
eq(select(3, ChaosPzBorder.probe(300, 1, 7)), true, "a teleport item is an anchor")
eq(select(3, ChaosPzBorder.probe(12, 12, 7)), false, "bare floor is none")
itemAid["12,12"] = 7003
eq(select(3, ChaosPzBorder.probe(12, 12, 7)), true, "an item with a waypoint's action id")
eq(ChaosPzBorder.probe(1, 1, 3), nil, "no tile")

print(string.format("pz_border_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
