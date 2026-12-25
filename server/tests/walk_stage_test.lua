-- The field of the walk tour (O1133, TEST ONLY): server/tools/walk_stage.lua. Run from server/: luajit tests/walk_stage_test.lua
local checks, fails = 0, 0
local function ok(c, what)
	checks = checks + 1
	if not c then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
TalkAction = nil
dofile("tools/walk_stage.lua")
local W = WalkStage
local at, kinds = {}, {}
for _, t in ipairs(W.layout()) do
	local key = t.floor .. ":" .. t.x .. "," .. t.y
	ok(not at[key], "one row a tile " .. key)
	at[key] = t.kind
	kinds[t.kind] = (kinds[t.kind] or 0) + 1
end
ok(kinds.stone > 20 and kinds.pile > 40 and kinds.down == 1 and kinds.up == 1, "stones, piles and one staircase")
ok(W.PILE > 10 and #W.PILE_ITEMS == W.PILE, "a pile holds more things than a client keeps on a tile")
for x = 0, W.WIDTH - 1 do ok(at["0:" .. x .. ",1"] == "open", "the lane is open at " .. x) end
for x = 6, 15 do for y = 6, 15 do ok(at["0:" .. x .. "," .. y] == "open", "the square is open") end end
local s = W.STAIR
ok(at["0:" .. s.x .. "," .. s.y] == "down" and at["1:" .. s.x .. "," .. s.y] == "up", "the stairs above each other")
ok(at["0:" .. s.x .. "," .. (s.y - 1)] == "open" and at["1:" .. s.x .. "," .. (s.y + 1)] == "open", "both ends of the stairs are open")

-- the line answers the tester of the run and nobody else
local talk, said
TalkAction = function() return {separator = function() end, register = function(t) talk = t end} end
MESSAGE_STATUS_CONSOLE_BLUE = 1
Monster = function() end
dofile("tools/walk_stage.lua")
local function player(name, marker)
	return {getStorageValue = function() return marker end, getName = function() return name end, getId = function() return 1 end,
		getPosition = function() return {x = 5, y = 6, z = 7} end, sendTextMessage = function(_, _, t) said = t end,
		getMaxHealth = function() return 10 end, addHealth = function() end}
end
ok(talk.onSay(player("Tester Abc", 1), "!walk", "check 4") == false and said == "[walk] check 4 5,6,7", "a check answers the server's place")
said = nil
ok(talk.onSay(player("Someone", 1), "!walk", "check 4") == true and said == nil, "no other character")
ok(talk.onSay(player("Tester Abc", -1), "!walk", "check 4") == true and said == nil, "no tester without the marker")

print(("walk_stage_test: %d checks, %d failed"):format(checks, fails))
if fails > 0 then os.exit(1) end
