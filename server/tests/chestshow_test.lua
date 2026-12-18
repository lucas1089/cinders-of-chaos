-- Run from the server/ folder: luajit tests/chestshow_test.lua (and lua5.3; mock engine API, CI runs it)
-- The chest presence (O1032, data/scripts/chaos/chestshow_core.lua, chestshow.lua): the kind of a map chest, the blocks of a
-- view, the nearest chests and the send-on-change rule, the quest chest that turns opened beside the player, the rarity of the
-- reveal rows, the runtime chests a character opened; then the engine file on a mocked engine: a quest chest of the base system
-- and one of a planned area, the rift chest and a Cursed Chest in view, the list sent once, the opening when the storage is set.
local checks, failures = 0, 0
local function check(v, m)
	checks = checks + 1
	if not v then
		failures = failures + 1
		print("FAIL " .. tostring(m))
	end
end
local function eq(a, b, m) check(a == b, tostring(m) .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

local K = dofile("data/scripts/chaos/chestshow_core.lua")
local C = dofile("data/scripts/chaos/chestshow_config.lua")

-- ---------------------------------------------------------------- the kind of a map item
eq(K.classify(C, {id = 32311, aid = 2000, uid = 5010}), "quest", "a system.lua chest")
local _, ref = K.classify(C, {id = 32311, aid = 2000, uid = 5010})
eq(ref.how, "system", "system ref")
eq(ref.storage, 5010, "the unique id is the storage")
eq(K.classify(C, {id = 32311, aid = 2000, uid = 0}), nil, "system aid without a unique id: no quest chest")
eq(K.classify(C, {id = 32311, aid = 47965}), "quest", "a planned area chest")
eq(select(2, K.classify(C, {id = 32311, aid = 47965})).aid, 47965, "area ref")
eq(K.classify(C, {id = 32311, aid = 47402}), nil, "the rift chest is no quest chest (a runtime event chest)")
eq(K.classify(C, {id = 1987, aid = 2000, uid = 9}), nil, "another item")
eq(K.classify(C, nil), nil, "nil")
eq(K.classify(C, {id = 21584, aid = 47999}), "quest", "the stock reward chest of an area")

-- ---------------------------------------------------------------- blocks
local chunks = K.chunksInView({x = 100, y = 100, z = 7}, {x = 9, y = 7}, 8)
eq(#chunks, 9, "a view of 19 x 15 tiles round 100,100 touches 3 x 3 blocks")
local seen = {}
for _, c in ipairs(chunks) do
	seen[c.key] = true
	eq(c.x0 % 8, 0, "block start on the grid")
end
check(seen[K.chunkKey(100, 100, 7)], "the player's own block")
check(seen[K.chunkKey(91, 93, 7)] and seen[K.chunkKey(109, 107, 7)], "the corners of the view")
eq(K.chunkKey(-1, 0, 7), "-1:0:7", "negative coordinates floor down")

-- ---------------------------------------------------------------- the list
local me = {x = 100, y = 100, z = 7}
local chests = {
	{pos = {x = 103, y = 100, z = 7}, kind = "quest", opened = false},
	{pos = {x = 101, y = 101, z = 7}, kind = "cursed", opened = false},
	{pos = {x = 120, y = 100, z = 7}, kind = "quest", opened = false}, -- out of view
	{pos = {x = 101, y = 100, z = 6}, kind = "event", opened = false}, -- another floor
	{pos = {x = 99, y = 98, z = 7}, kind = "event", opened = true},
	{pos = {x = 99, y = 99, z = 7}, kind = "bogus", opened = false},
}
local list = K.listFor(me, chests, C.view, 16)
eq(#list, 3, "three in view on the floor")
eq(list[1].k, "cursed", "the nearest first")
eq(list[2].k, "event", "then the event chest 2 away")
eq(list[2].o, 1, "opened flag")
eq(list[3].p[1], 103, "then the quest chest 3 away")
eq(#K.listFor(me, chests, C.view, 2), 2, "the cap")

local sent = {}
check(K.decide(sent, 1, list) ~= nil, "first list is sent")
eq(K.decide(sent, 1, list), nil, "the same list is not sent again")
eq(K.decide(sent, 2, {}), nil, "an empty list to a player who had none: nothing")
check(K.decide(sent, 1, {}) ~= nil, "an empty list clears the chests the client had")
eq(K.decide(sent, 1, {}), nil, "and only once")

-- ---------------------------------------------------------------- the opening of a quest chest
local prev = {}
local l0 = {{p = {101, 100, 7}, k = "quest", o = 0}, {p = {108, 100, 7}, k = "quest", o = 0}}
eq(#K.flips(prev, l0, me, 2), 0, "first pass: nothing turned")
local l1 = {{p = {101, 100, 7}, k = "quest", o = 1}, {p = {108, 100, 7}, k = "quest", o = 1}}
local fl = K.flips(prev, l1, me, 2)
eq(#fl, 1, "only the chest beside the player plays its opening")
eq(fl[1].p[1], 101, "the near one")
eq(#K.flips(prev, l1, me, 2), 0, "once")
local prev2 = {}
eq(#K.flips(prev2, l1, me, 2), 0, "a chest seen opened at once (opened long ago) plays nothing")

-- ---------------------------------------------------------------- rarity and rows
eq(K.rarity(C, 0), "common", "worthless")
eq(K.rarity(C, 600), "uncommon", "600 gold")
eq(K.rarity(C, 25000), "rare", "25k")
eq(K.rarity(C, 250000), "legendary", "250k")
eq(K.rarity(C, 0, 10), "divine", "a rolled Divine")
eq(K.rarity(C, 1e9, 3), "magic", "the rolled rarity wins over the value")
eq(K.rarity(C, 0, nil, true), "unique", "a unique")
local rows = K.rows(C, {
	{clientId = 3031, name = "gold coin", count = 100, value = 100},
	{clientId = 1, name = "Soulreaper", count = 1, unique = true},
	{clientId = 2, name = "", count = 1},
	{clientId = 3, name = "magic plate armor", count = 1, value = 60000},
})
eq(#rows, 3, "a nameless item is left out")
eq(rows[1].q, "unique", "the rarest first")
eq(rows[2].q, "rare", "then")
eq(rows[3].c, 100, "count kept")
local many = {}
for i = 1, 30 do
	many[i] = {clientId = i, name = "item " .. i, count = 1}
end
eq(#K.rows(C, many), C.maxRows, "at most maxRows")
local msg = K.openMessage(C, {x = 1, y = 2, z = 7}, "cursed", rows, 1234.7)
eq(msg.k, "cursed", "kind")
eq(msg.g, 1234, "gold floored")
eq(msg.p[3], 7, "position")
eq(K.openMessage(C, {x = 1, y = 2, z = 7}, "box", rows, 0), nil, "an unknown kind sends nothing")

-- ---------------------------------------------------------------- runtime memory
local st = K.newState()
K.markOpened(st, 5, {x = 1, y = 1, z = 7})
check(K.isOpened(st, 5, {x = 1, y = 1, z = 7}), "marked")
check(not K.isOpened(st, 6, {x = 1, y = 1, z = 7}), "per character")
K.prune(st, {[5] = true}, {})
check(not K.isOpened(st, 5, {x = 1, y = 1, z = 7}), "gone with the chest")
K.markOpened(st, 5, {x = 1, y = 1, z = 7})
K.prune(st, {}, {["1:1:7"] = true})
eq(st.opened[5], nil, "gone with the player")
eq(K.areaStorage({[47965] = {origin = {x = 10, y = 10, z = 7}, chests = {["2:3:0"] = {storage = 7101201}}}}, 47965,
	{x = 12, y = 13, z = 7}), 7101201, "area storage by offset")
eq(K.areaStorage(nil, 47965, {x = 12, y = 13, z = 7}), nil, "no registry")

-- ---------------------------------------------------------------- the engine file on a mocked engine
local function newPos(x, y, z) return {x = x, y = y, z = z} end
Position = newPos
local tiles = {}
local function mkItem(id, aid, uid, inside)
	return {
		getId = function() return id end, getActionId = function() return aid or 0 end,
		getUniqueId = function() return uid or 0 end, getCount = function() return 1 end,
		getItems = inside and function() return inside end or nil,
	}
end
tiles["101:100:7"] = {mkItem(32311, 2000, 5010, {mkItem(3031, 0, 0)})}
tiles["103:100:7"] = {mkItem(32311, 47965, 0)}
tiles["95:95:7"] = {mkItem(1987, 0, 0)}
local tileReads = 0
Tile = function(p)
	tileReads = tileReads + 1
	local items = tiles[p.x .. ":" .. p.y .. ":" .. p.z]
	return {getItems = function() return items or {} end}
end
ItemType = function(id)
	return {getClientId = function() return id + 1000 end, getName = function() return "thing " .. id end}
end
ChaosAreaChests = {[47965] = {origin = {x = 100, y = 100, z = 7},
	chests = {["3:0:0"] = {storage = 7101201, items = {{id = 2160, count = 2}}, gold = 500}}}}
ChaosRewardSparkle = {state = {entries = {["rift:chest:1"] = {pos = {x = 98, y = 100, z = 7}}}}}
ChaosCursedChest = {chests = {k = {pos = {x = 100, y = 103, z = 7}, state = "idle"}}}
local storage = {}
local out = {}
local player = {
	getId = function() return 77 end,
	getPosition = function() return {x = 100, y = 100, z = 7} end,
	getStorageValue = function(_, k) return storage[k] or -1 end,
}
Game = {getPlayers = function() return {player} end}
Chaos = {send = function(p, op, action, data) out[#out + 1] = {op = op, action = action, data = data} return true end}
ChaosOpcodes = {templarAura = 118}
local thinkFn
GlobalEvent = function()
	local ev = {}
	setmetatable(ev, {__newindex = function(t, k, v) rawset(t, k, v) if k == "onThink" then thinkFn = v end end})
	ev.interval = function() end
	ev.register = function() end
	return ev
end
dofile("data/scripts/chaos/chestshow.lua")
check(type(thinkFn) == "function", "think registered")
thinkFn(1000)
eq(#out, 1, "one message on the first pass")
eq(out[1].action, "chests", "the list")
eq(out[1].op, 118, "on the chest aura opcode")
eq(#out[1].data.c, 4, "the system chest, the area chest, the rift chest and the Cursed Chest")
local kinds = {}
for _, e in ipairs(out[1].data.c) do kinds[e.k] = (kinds[e.k] or 0) + 1 end
eq(kinds.quest, 2, "two quest chests")
eq(kinds.event, 1, "the rift chest")
eq(kinds.cursed, 1, "the Cursed Chest")
local reads = tileReads
thinkFn(1000)
eq(#out, 1, "nothing changed: nothing sent")
eq(tileReads, reads, "the static chests are read once per block")
storage[5010] = 1 -- the player opens the system chest beside them
thinkFn(1000)
eq(#out, 3, "the opening and the new list")
eq(out[2].action, "chestopen", "opening first")
eq(out[2].data.k, "quest", "a quest chest")
eq(out[2].data.r[1].i, 4031, "its contents by client id")
eq(out[3].action, "chests", "then the list")
storage[7101201] = 1 -- the area chest, 3 tiles away: opened, but too far for the burst
thinkFn(1000)
eq(#out, 4, "only the list")
local opened = 0
for _, e in ipairs(out[4].data.c) do opened = opened + e.o end
eq(opened, 2, "both quest chests opened")
-- the Cursed Chest's claim
ChaosChestShow.opened(player, {x = 100, y = 103, z = 7}, "cursed", {{clientId = 1, name = "Soulreaper", count = 1, unique = true}}, 900)
eq(out[5].action, "chestopen", "the claim sends the burst")
eq(out[5].data.r[1].q, "unique", "with its rarity")
eq(out[5].data.g, 900, "and the gold")
thinkFn(1000)
eq(out[6].action, "chests", "the cursed chest now counts as opened")
local cursedOpened
for _, e in ipairs(out[6].data.c) do if e.k == "cursed" then cursedOpened = e.o end end
eq(cursedOpened, 1, "for that character")

print(string.format("chestshow_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
