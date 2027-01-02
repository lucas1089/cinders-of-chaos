#!/usr/bin/env lua
-- Walking shots (O1352): walkshot_core.lua (the way, walls, bounces, width, hits, split, homing) and walkshot.lua on a
-- mocked engine (the timer, the limits, the switch, the clean end). Run from server/ with luajit and lua5.3.

local count, failures = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

-- ===================================================================== the core
dofile("data/scripts/chaos/walkshot_core.lua")
local S = ChaosShotCore
local function box(x1, y1, x2, y2, walls)
	return function(x, y)
		return x >= x1 and x <= x2 and y >= y1 and y <= y2 and not (walls and walls[x .. "," .. y])
	end
end
local function way(spec, open)
	local path, why = S.path(spec, open or box(-50, -50, 50, 50))
	local out = {}
	for i, p in ipairs(path) do
		out[i] = p.x .. "," .. p.y
	end
	return table.concat(out, " "), why, path
end

for i, w in ipairs(S.WAYS) do
	local text, why, path = way({x = 0, y = 0, dx = w[1], dy = w[2], length = 4})
	eq(#path, 4, "way " .. i .. ": four steps")
	eq(text:match("%S+$"), (4 * w[1]) .. "," .. (4 * w[2]), "way " .. i .. ": straight on")
	eq(why, "range", "way " .. i .. ": its range ends it")
	eq(S.wayOf(w[1] * 7, w[2] * 7), i, "way " .. i .. ": wayOf")
end
for dx = -6, 6 do
	for dy = -6, 6 do
		if dx ~= 0 or dy ~= 0 then
			local n = math.max(math.abs(dx), math.abs(dy))
			local _, _, path = way({x = 3, y = 4, dx = dx, dy = dy, length = 2 * n})
			check(path[n].x == 3 + dx and path[n].y == 4 + dy, "towards " .. dx .. "," .. dy .. ": the line meets the point")
			check(path[2 * n].x == 3 + 2 * dx and path[2 * n].y == 4 + 2 * dy, "towards " .. dx .. "," .. dy .. ": and goes on")
			local lx, ly = 3, 4
			for _, p in ipairs(path) do
				check(math.max(math.abs(p.x - lx), math.abs(p.y - ly)) == 1, "one tile a step")
				lx, ly = p.x, p.y
			end
		end
	end
end
eq(#S.path({x = 0, y = 0, dx = 1, dy = 0, length = 999}, box(-50, -50, 500, 50)), S.MAX_STEPS, "never more than MAX_STEPS")
eq(#S.path({x = 0, y = 0, dx = 0, dy = 0, length = 5}, box(-9, -9, 9, 9)), 0, "no way, no step")

-- walls
local room = box(0, 0, 9, 9)
local text, why = way({x = 7, y = 5, dx = 1, dy = 0, length = 8}, room)
eq(text, "8,5 9,5", "a wall ends it")
eq(why, "wall", "and says so")
eq(way({x = 7, y = 5, dx = 1, dy = 0, length = 5, bounce = 1}, room), "8,5 9,5 8,5 7,5 6,5", "straight back off a wall")
eq(way({x = 7, y = 5, dx = 1, dy = 1, length = 5, bounce = 1}, room), "8,6 9,7 8,8 7,9", "a slanted one keeps the other way, one bounce")
eq(way({x = 7, y = 5, dx = 1, dy = 1, length = 6, bounce = 2}, room), "8,6 9,7 8,8 7,9 6,8 5,7", "two bounces")
eq(way({x = 8, y = 8, dx = 1, dy = 1, length = 3, bounce = 1}, room), "9,9 8,8 7,7", "out of a corner")
local pinch = box(0, 0, 9, 9, {["5,4"] = true, ["4,5"] = true})
eq(way({x = 3, y = 3, dx = 1, dy = 1, length = 4}, pinch), "4,4", "not through two walls that touch at a corner")
eq(way({x = 3, y = 3, dx = 1, dy = 1, length = 3}, box(0, 0, 9, 9, {["5,4"] = true})), "4,4 5,5 6,6", "past one wall it goes")

-- width
local _, _, path = way({x = 2, y = 5, dx = 1, dy = 0, length = 2, halfWidth = 1}, room)
eq(#path[1].bar, 3, "half width 1: three tiles")
check(path[1].bar[2].y == 4 and path[1].bar[3].y == 6, "across its way")
_, _, path = way({x = 2, y = 0, dx = 1, dy = 0, length = 1, halfWidth = 2}, box(0, 0, 9, 9, {["3,1"] = true}))
eq(#path[1].bar, 1, "a side ends at a wall, nothing is hit behind it")

-- passes: step n strikes n steps after the launch, a tile crossed twice counts the last time
local passes, last = S.passes({{x = 7, y = 5, dx = 1, dy = 0, length = 4, bounce = 1}}, room, 200)
eq(passes["9,5"], 400, "the turn")
eq(passes["8,5"], 600, "crossed again on the way back")
eq(last, 800, "over after the last step")
eq(S.stepMs(nil), S.STEP_MS, "default step")
eq(S.stepMs(1), S.MIN_STEP_MS, "never faster than MIN_STEP_MS")

-- hits
local function on(list)
	return function(x, y)
		return list[x .. "," .. y]
	end
end
local s = S.new({x = 0, y = 5, dx = 1, dy = 0, length = 5})
S.advance(s, room)
eq(#S.strike(s, on({["2,5"] = {7}})), 0, "nobody there yet")
S.advance(s, room)
local hits = S.strike(s, on({["2,5"] = {7, 8}}))
eq(#hits, 2, "everybody on the tile")
eq(s.ended, "hit", "stops on its hit")
check(not S.advance(s, room), "and flies no more")
s = S.new({x = 0, y = 5, dx = 1, dy = 0, length = 5, pierce = true})
S.advance(s, room)
eq(#S.strike(s, on({["1,5"] = {7}})), 1, "pierce: a hit")
check(S.advance(s, room), "pierce: goes on")
eq(#S.strike(s, on({["2,5"] = {7, 9}})), 1, "pierce: the same target never twice")

-- split
for n, want in pairs({[2] = "4,4 4,6", [3] = "4,4 4,5 4,6", [4] = "3,4 4,4 4,6 3,6"}) do
	s = S.new({x = 2, y = 5, dx = 1, dy = 0, length = 5, split = n, splitLength = 2})
	S.advance(s, room)
	local _, pieces = S.strike(s, on({["3,5"] = {1}}))
	local out = {}
	for _, p in ipairs(pieces) do
		S.advance(p, room)
		out[#out + 1] = p.x .. "," .. p.y
		eq(#S.strike(p, function() return {1} end), 0, "a piece does not hit the one it broke on")
		eq(p.split, 0, "a piece does not split again")
	end
	eq(table.concat(out, " "), want, "split in " .. n)
end

-- homing: off by default, an eighth a step, not after one it has hit
local away = {{id = 1, x = 5, y = 0}}
s = S.new({x = 5, y = 5, dx = 0, dy = 1, length = 9})
S.advance(s, room, away)
eq(s.y, 6, "no homing unless asked for")
s = S.new({x = 5, y = 5, dx = 0, dy = 1, length = 30, homing = true})
local turns, reached = S.wayOf(s.dx, s.dy), false
for _ = 1, 20 do
	S.advance(s, box(-20, -20, 20, 20), away)
	local now = S.wayOf(s.dx, s.dy)
	local off = math.abs((now - turns + 4) % 8 - 4)
	check(off <= 1, "homing: at most an eighth of a circle a step")
	turns = now
	if #S.strike(s, on({["5,0"] = {1}})) > 0 then
		reached = true
		break
	end
end
check(reached, "homing: it comes round")
s = S.new({x = 5, y = 5, dx = 1, dy = 0, length = 9, homing = true, pierce = true, done = {[1] = true}})
S.advance(s, room, away)
eq(s.x .. "," .. s.y, "6,5", "homing: leaves one it has hit")

-- ===================================================================== the engine part
local T, events, nextEvent = 0, {}, 0
function addEvent(fn, ms)
	nextEvent = nextEvent + 1
	events[nextEvent] = {at = T + ms, fn = fn}
	return nextEvent
end
function stopEvent(id)
	events[id] = nil
end
local function pending()
	local n = 0
	for _ in pairs(events) do
		n = n + 1
	end
	return n
end
local function runTo(t)
	while true do
		local id
		for i, e in pairs(events) do
			if e.at <= t and (not id or e.at < events[id].at or (e.at == events[id].at and i < id)) then
				id = i
			end
		end
		if not id then
			break
		end
		local e = events[id]
		events[id] = nil
		T = e.at
		e.fn()
	end
	T = t
end
CONST_ANI_SPEAR, CONST_ANI_FIRE, CONST_ANI_SMALLSTONE = 1, 4, 10
local missiles = {}
function Position(x, y, z)
	return {x = x, y = y, z = z, sendDistanceEffect = function(self, to, id)
		missiles[#missiles + 1] = {from = self, to = to, id = id}
	end}
end
dofile("data/scripts/chaos/walkshot.lua")
local W, cfg = ChaosShots, ChaosShotConfig
check(cfg.maxPerOwner >= S.MAX_VOLLEY, "a fight may send a whole volley")
for element, name in pairs(cfg.missile) do
	check(name:match("^CONST_ANI_%u+$") ~= nil, "missile of " .. element)
end

local players, got, ended, alive
local function opts(o)
	players, got, ended, alive = {}, {}, {}, true
	local base = {open = box(0, 0, 20, 20), stepMs = 200, element = "fire",
		targets = function() return players end,
		hit = function(id) got[#got + 1] = id .. "@" .. T end,
		alive = function() return alive end,
		onEnd = function(why) ended[#ended + 1] = why end}
	for k, v in pairs(o or {}) do
		base[k] = v
	end
	return base
end
local east = {x = 0, y = 5, z = 7, dx = 1, dy = 0, length = 6, pierce = true}

check(W.launch("a", {east}, opts()), "launched")
eq(#missiles, 1, "the first missile leaves at once")
check(missiles[1].id == 4 and missiles[1].from.x == 0 and missiles[1].to.x == 1 and missiles[1].to.z == 7, "from the start tile, by element")
eq(pending(), 1, "one timer")
players[1] = {id = 1, x = 3, y = 5}
runTo(599)
eq(#got, 0, "not before it is there")
players[1] = {id = 1, x = 3, y = 6}
runTo(600)
eq(#got, 0, "stepped aside in time")
players[1] = {id = 1, x = 5, y = 5}
runTo(5000)
eq(table.concat(got, " "), "1@1000", "hit where it arrives, once")
eq(#missiles, 6, "a missile a step")
eq(table.concat(ended, " "), "done", "ended once")
eq(pending(), 0, "no timer left")
eq((select(2, W.count("a"))), 0, "nothing in the air")

-- one hit for a whole volley, or one for each shot
local two = {east, {x = 10, y = 5, z = 7, dx = -1, dy = 0, length = 9, pierce = true}}
W.launch("a", two, opts())
players[1] = {id = 1, x = 5, y = 5}
runTo(T + 9000)
eq(#got, 1, "two shots, one hit")
W.launch("a", two, opts({each = true}))
players[1] = {id = 1, x = 5, y = 5}
runTo(T + 9000)
eq(#got, 2, "each = true: one of each")

-- the end of the fight, by hand, by its owner, in the middle of a step
W.launch("a", {east}, opts())
W.launch("b", {east}, opts())
eq(W.stop("a"), 1, "stop: only its owner")
eq(pending(), 1, "stop: the timer goes too")
alive = false
runTo(T + 300)
eq(table.concat(ended, " "), "stopped stopped", "a dead owner ends it at its next step")
eq(pending(), 0, "and no timer stays")
W.launch("a", {east}, opts({hit = function(id) got[#got + 1] = id; alive = false end}))
players = {{id = 1, x = 1, y = 5}, {id = 2, x = 1, y = 5}}
runTo(T + 3000)
eq(#got, 1, "the hit that ends the fight is the last one")
eq(pending(), 0, "no timer after it")

-- an error of the caller, a reload, the switch and the limits
local realPrint = print
print = function() end
W.launch("a", {east}, opts({targets = function() error("broken") end}))
print = realPrint
eq(select(2, W.count("a")), 0, "an error ends the volley")
W.launch("a", {east}, opts())
dofile("data/scripts/chaos/walkshot.lua")
cfg = ChaosShotConfig
eq(pending(), 0, "a reload leaves no timer")
eq(table.concat(ended, " "), "stopped", "and tells the caller")
cfg.enabled = false
eq(W.launch("a", {east}, opts()), nil, "off: nothing flies")
cfg.enabled = true
local many = {}
for i = 1, cfg.maxPerOwner + 1 do
	many[i] = east
end
eq(W.launch("a", many, opts()), nil, "over the limit of a fight: nothing flies")
many[#many] = nil
local fights = 0
while W.launch("f" .. fights, many, opts()) do
	fights = fights + 1
	check(fights < 1000, "the server limit holds")
end
check(select(2, W.count()) <= cfg.maxShots, "never more than maxShots on the server")
W.stop()
eq(pending(), 0, "all stopped")
W.launch("a", {{x = 4, y = 5, z = 7, dx = 1, dy = 0, length = 6, split = 3}}, opts())
players[1] = {id = 1, x = 6, y = 5}
runTo(T + 400)
eq(W.count("a"), 3, "the pieces of a split fly")
runTo(T + 9000)
eq(pending(), 0, "and end")

print(string.format("walkshot_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
