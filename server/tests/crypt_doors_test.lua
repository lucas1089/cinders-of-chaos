-- Run from the server/ folder: luajit tests/crypt_doors_test.lua (and lua5.3; CI runs both)
-- Crypt doors of the crypt kit (O886, client pair 105): the door pairs read from data/lib/chaos_crypt_kit_ids.lua, a closed
-- door opens, an open door closes only with an empty doorway; then crypt_doors.lua on a mocked engine registers every door id.

local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

local ids = dofile("data/lib/chaos_crypt_kit_ids.lua")
dofile("data/scripts/chaos/crypt_doors_core.lua")
local K = ChaosCryptDoorsCore

eq(ids.PAIR, 105, "the kit is of pair 105")
eq(ids.first, 50363, "first server id")
eq(ids.last, 50474, "last server id")

local doors = K.pairs(ids)
local list = K.idList(doors)
eq(#list, 6, "six door states (door, iron door and gate, closed and open)")
for _, id in ipairs(list) do
	local d = doors[id]
	eq(doors[d.other].other, id, "the other state of " .. id .. " points back")
	eq(doors[d.other].open, not d.open, "one state open, the other closed: " .. id)
	assert(id >= ids.first and id <= ids.last, "a door id inside the kit")
end

local closed = ids.items.door_h_closed.id
local open = ids.items.door_h_open.id
eq(ids.items.door_h_closed.walk, false, "a closed door blocks")
eq(ids.items.door_h_open.walk, nil, "an open door lets through")
local what, to = K.use(doors, closed, false)
eq(what, "open", "closed door opens")
eq(to, open, "into its open state")
what, to = K.use(doors, closed, true)
eq(what, "open", "a closed door opens whatever stands beyond")
what, to = K.use(doors, open, false)
eq(what, "close", "an empty open door closes")
eq(to, closed, "into its closed state")
what, to = K.use(doors, open, true)
eq(what, "blocked", "an open door with someone in the doorway stays open")
eq(to, open, "and keeps its id")
eq(K.use(doors, 2160, false), nil, "any other id is no crypt door")

-- the engine file on a mocked engine
local registered = {}
local current
function Action()
	current = {ids = {}}
	function current:id(i)
		self.ids[#self.ids + 1] = i
	end
	function current:register()
		registered[#registered + 1] = self
	end
	return current
end
RETURNVALUE_NOTENOUGHROOM = 4
dofile("data/scripts/chaos/crypt_doors.lua")
eq(#registered, 1, "one action")
local act = registered[1]
eq(#act.ids, 6, "the action listens to the six door ids")

local creatureThere = false
local transformed
local function item(id)
	return {
		getId = function() return id end,
		getPosition = function() return {x = 1, y = 1, z = 7} end,
		transform = function(_, to) transformed = to end
	}
end
function Tile()
	return {
		getTopCreature = function() return creatureThere and {} or nil end,
		getItems = function() return {} end
	}
end
local cancels = 0
local player = {sendCancelMessage = function() cancels = cancels + 1 end}
eq(act.onUse(player, item(closed)), true, "use of a closed door")
eq(transformed, open, "the closed door turned open")
transformed = nil
creatureThere = true
eq(act.onUse(player, item(open)), true, "use of a blocked open door")
eq(transformed, nil, "a blocked open door stays")
eq(cancels, 1, "the player is told")
creatureThere = false
act.onUse(player, item(open))
eq(transformed, closed, "an empty open door closes")

print("crypt_doors_test: " .. checks .. " checks OK")
