-- Run from the server/ folder: luajit tests/townportal_doors_test.lua (and lua5.3; CI runs both)
-- Player report 9: the return portal opened on the temple's open door and closed the way out. A whole cast through the
-- real townportal.lua on a small fake map: neither portal of a pair lies on a door, open or closed, nor right in front of
-- one while another tile is free.
local function quiet() return setmetatable({}, {__index = function() return function() end end}) end
CreatureEvent, GlobalEvent, MoveEvent = quiet, quiet, quiet
CONST_ME_FIREWORK_YELLOW, ME_MAGIC_BLUE, ME_POFF = 29, 13, 3
MESSAGE_STATUS_SMALL, MESSAGE_EVENT_ADVANCE = 21, 19
CONST_PROP_BLOCKSOLID, CONST_PROP_BLOCKPATH, CONST_PROP_IMMOVABLEBLOCKSOLID = 0, 4, 5
TILESTATE_PROTECTIONZONE, TILESTATE_FLOORCHANGE, TILESTATE_TELEPORT, TILESTATE_MAGICFIELD = 1, 2, 4, 8
SKULL_WHITE, SKULL_RED, SKULL_BLACK = 3, 4, 5
CONDITION_SPELLCOOLDOWN, CONDITIONID_DEFAULT, CONDITION_PARAM_SUBID, CONDITION_PARAM_TICKS = 1, -1, 2, 3
Condition = quiet
dofile("data/scripts/chaos/townportal.lua")
local T, cfg = ChaosTownPortal, ChaosTownPortalConfig
Chaos.send = function() end

local WALL, CLOSED, OPEN = 1111, 1213, 1214
local map, placed, events, clock = {}, {}, {}, 0
local function key(x, y) return x .. "," .. y end
function Position(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function() end}
end
function ItemType(id)
	return {isDoor = function() return id == CLOSED or id == OPEN end, getClientId = function() return id end}
end
function Tile(pos)
	local ids = map[key(pos.x, pos.y)]
	if not ids then return nil end
	return {
		getGround = function() return {} end,
		getItems = function()
			local list = {}
			for i, id in ipairs(ids) do list[i] = {getId = function() return id end} end
			return list
		end,
		hasProperty = function(_, prop)
			for _, id in ipairs(ids) do
				if id == WALL or id == CLOSED then return true end
			end
			return false
		end,
		hasFlag = function() return false end,
		getItemByType = function() return nil end,
		getItemById = function() return nil end,
		getTopCreature = function() return nil end
	}
end
Game = {createItem = function(_, _, pos)
	local item = {}
	function item.setActionId(_, aid) placed[aid] = {x = pos.x, y = pos.y} end
	return item
end}
function addEvent(fn, ms, ...)
	events[#events + 1] = {fn = fn, args = {...}}
	clock = clock + ms
end
os.mtime = function() return clock end

local here, temple
local me = setmetatable({}, {__index = function() return function() return nil end end})
function me.getId() return 9 end
function me.getGuid() return 77 end
function me.getName() return "Someone" end
function me.getPosition() return here end
function me.getStorageValue() return -1 end
function me.getTown() return {getTemplePosition = function() return temple end} end
function Player() return me end

-- a free field of 11 x 11 around (cx, cy)
local function floor(cx, cy)
	for x = cx - 5, cx + 5 do
		for y = cy - 5, cy + 5 do map[key(x, y)] = {} end
	end
end
local function cast()
	for _, t in ipairs({T.casts, T.pairs, T.byPos}) do
		for k in pairs(t) do t[k] = nil end
	end
	placed, events = {}, {}
	assert(T.cast(me, "spell"), "the channel starts")
	for _ = 1, 200 do
		local e = table.remove(events, 1)
		if not e then break end
		e.fn((table.unpack or unpack)(e.args))
	end
	return placed[cfg.aid.field], placed[cfg.aid.back]
end
local function offset(p, from) return (p.x - from.x) .. "," .. (p.y - from.y) end
local function eq(a, b, m)
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

-- the temple as the campaign map has it: the temple tile right inside a two-leaf door in the north wall
local function setup(left, right)
	map = {}
	here, temple = Position(100, 100, 7), Position(50, 50, 7)
	floor(100, 100)
	floor(50, 50)
	for x = 45, 55 do map[key(x, 49)] = {WALL} end
	map[key(49, 49)], map[key(50, 49)] = {left}, {right}
end
for _, c in ipairs({{OPEN, OPEN}, {CLOSED, OPEN}, {OPEN, CLOSED}, {CLOSED, CLOSED}}) do
	setup(c[1], c[2])
	local field, back = cast()
	assert(field and back, "the pair opens")
	eq(offset(field, here), "1,0", "the field portal stays beside the caster")
	eq(offset(back, temple), "1,0", "the return portal, off the door and off the tiles in front of it")
end

-- the caster beside an open door: the field portal keeps the doorway free too
setup(OPEN, OPEN)
map[key(101, 100)] = {OPEN}
eq(offset((cast()), here), "-1,0", "the field portal keeps off the door")

-- only the tile in front of the door is left: better there than no portal at all
setup(OPEN, OPEN)
for k in pairs(map) do
	local x, y = k:match("(%d+),(%d+)")
	x, y = tonumber(x), tonumber(y)
	if x < 60 and y ~= 49 and not (y == 50 and (x == 49 or x == 50)) then map[k] = {WALL} end
end
local _, back = cast()
eq(back and offset(back, temple), "-1,0", "the tile in front of the door when nothing else is free")

-- only the doorway is left: the cast is refused, nothing opens
map[key(49, 50)] = {WALL}
local field
field, back = cast()
eq(field, nil, "no field portal without a return portal")
eq(back, nil, "never on the door")

print("townportal_doors_test: OK")
