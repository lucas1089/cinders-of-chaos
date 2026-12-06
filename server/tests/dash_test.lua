-- Run from the server/ folder: luajit tests/dash_test.lua (also lua5.3). Combat feel (O872): every class has a movement step.
-- Flickerdash (spell 232, data/spells/chaos/shared/blink_dash.lua) is that step: every vocation of spells_chaos.xml has it, it
-- is no attack and deals no damage, its cooldown is 6-8 s, and on a mocked map it stops at walls, creatures, floor changes,
-- teleports, fields and protection zones, refuses with no free tile and while rooted.
local checks, fails = 0, 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
	end
end
local function read(path) local f = assert(io.open(path, "r")); local t = f:read("*a"); f:close(); return t end

-- ---------------------------------------------------------------- the spell list
local xml = read("data/spells/chaos/spells_chaos.xml")
local all = {}
for name in xml:gmatch('<vocation name="([^"]+)"') do all[name] = true end
local entry = xml:match('(<instant[^>]-name="Flickerdash".-</instant>)')
eq(entry ~= nil, true, "Flickerdash is in spells_chaos.xml")
entry = entry or ""
local has, nAll, nHas = {}, 0, 0
for name in entry:gmatch('<vocation name="([^"]+)"') do has[name] = true end
for name in pairs(all) do
	nAll = nAll + 1
	eq(has[name], true, name .. " has the movement step")
	if has[name] then nHas = nHas + 1 end
end
eq(nAll, 21, "21 vocations in the spell file")
eq(nHas, nAll, "every vocation")
eq(entry:match('aggressive="(%d)"'), "0", "not aggressive (no PvP fight starts, no skull)")
local cd = tonumber(entry:match(' cooldown="(%d+)"'))
eq(cd ~= nil and cd >= 6000 and cd <= 8000, true, "cooldown 6-8 s (" .. tostring(cd) .. ")")
eq(entry:match('script="([^"]+)"'), "chaos/shared/blink_dash.lua", "the script")
local script = read("data/spells/chaos/shared/blink_dash.lua")
for _, bad in ipairs({"doCombat", "addHealth", "doTargetCombat", "doAreaCombat", "Combat()", "doChallengeCreature"}) do
	eq(script:find(bad, 1, true), nil, "the step deals no damage (" .. bad .. ")")
end
-- the client offers it to every class too (spelldata.lua: the vocations of the step are all 21 vocation ids there)
local sd = read("../client/overlay/modules/game_chaosspells/spelldata.lua")
local line = sd:match('\n%s*{ id = 232, name = "Flickerdash"[^\n]*')
eq(line ~= nil, true, "the client knows Flickerdash")
local vocs = line and line:match("vocations = {([^}]*)}") or ""
local count = 0
for _ in vocs:gmatch("%d+") do count = count + 1 end
eq(count, 21, "21 vocation ids in the client entry")

-- ---------------------------------------------------------------- the cast on a mocked map
NORTH, EAST, SOUTH, WEST, NORTHEAST, SOUTHEAST, SOUTHWEST, NORTHWEST = 0, 1, 2, 3, 4, 5, 6, 7
TILESTATE_BLOCKSOLID, TILESTATE_PROTECTIONZONE, TILESTATE_FLOORCHANGE, TILESTATE_TELEPORT, TILESTATE_MAGICFIELD = 1, 2, 3, 4, 5
CONDITION_HASTE, CONDITION_PARAM_SUBID, CONDITION_PARAM_TICKS = 10, 11, 12
CONST_ME_POFF, CONST_ME_TELEPORT, RETURNVALUE_NOTPOSSIBLE = 3, 11, 1
local flags, creatures, noGround = {}, {}, {}
local function key(x, y) return x .. "," .. y end
function Position(x, y, z) return {x = x, y = y, z = z, sendMagicEffect = function() end} end
function Tile(p)
	if noGround[key(p.x, p.y)] then
		return {getGround = function() return nil end, hasFlag = function() return false end, getTopCreature = function() end}
	end
	return {getGround = function() return true end,
		hasFlag = function(_, f) return flags[key(p.x, p.y)] == f end,
		getTopCreature = function() return creatures[key(p.x, p.y)] end}
end
function Condition()
	local c = {}
	function c:setParameter() end
	function c:setFormula() end
	return c
end
ChaosSpell = {SUBID = {dash = 99}}
ChaosSpell.cancel = function() return false end
ChaosSpell.vfxOr = function() end
local common = read("data/spells/chaos/_common.lua")
local dirs = common:match("(local DIR_STEP = {.-\n})")
local step = common:match("(function ChaosSpell%.stepPos%(.-\nend\n)")
local free = common:match("(function ChaosSpell%.isFreeTile%(.-\nend\n)")
eq(dirs ~= nil and step ~= nil and free ~= nil, true, "the path helpers are in _common.lua")
assert((loadstring or load)(dirs .. "\n" .. step .. "\n" .. free))()
local realDofile = dofile
dofile = function(path) if not tostring(path):find("_common%.lua$") then return realDofile(path) end end
realDofile("data/spells/chaos/shared/blink_dash.lua")
dofile = realDofile

local function hero(x, y, dir, rooted)
	local h = {pos = Position(x, y, 7), dir = dir, haste = false}
	function h:getPlayer() return self end
	function h:getPosition() return self.pos end
	function h:getDirection() return self.dir end
	function h:teleportTo(p) self.pos = p end
	function h:addCondition() self.haste = true end
	function h:getCondition(c) return rooted and c == CONDITION_ROOT end
	return h
end
local function reset() flags, creatures, noGround = {}, {}, {} end

local h = hero(100, 100, EAST)
eq(onCastSpell(h), true, "an open field: the dash goes")
eq(h.pos.x, 104, "4 tiles east") eq(h.haste, true, "with the short speed")
reset(); flags[key(103, 100)] = TILESTATE_BLOCKSOLID
h = hero(100, 100, EAST); onCastSpell(h)
eq(h.pos.x, 102, "a wall stops it in front of the wall, never through it")
reset(); flags[key(101, 100)] = TILESTATE_BLOCKSOLID
h = hero(100, 100, EAST)
eq(onCastSpell(h), false, "a wall right in front: refused") eq(h.pos.x, 100, "not moved")
reset(); flags[key(102, 100)] = TILESTATE_PROTECTIONZONE
h = hero(100, 100, EAST); onCastSpell(h)
eq(h.pos.x, 101, "never into a protection zone")
reset(); creatures[key(103, 100)] = {}
h = hero(100, 100, EAST); onCastSpell(h)
eq(h.pos.x, 102, "a creature stops it")
for _, f in ipairs({TILESTATE_FLOORCHANGE, TILESTATE_TELEPORT, TILESTATE_MAGICFIELD}) do
	reset(); flags[key(100, 98)] = f
	h = hero(100, 100, NORTH); onCastSpell(h)
	eq(h.pos.y, 99, "stops before a floor change, a teleport or a field (" .. f .. ")")
end
reset(); noGround[key(100, 102)] = true
h = hero(100, 100, SOUTH); onCastSpell(h)
eq(h.pos.y, 101, "no ground: stops")
reset()
CONDITION_ROOT = 77
h = hero(100, 100, WEST, true)
eq(onCastSpell(h), false, "rooted: refused") eq(h.pos.x, 100, "rooted: not moved")
h = hero(100, 100, WEST, false)
eq(onCastSpell(h), true, "not rooted: goes") eq(h.pos.x, 96, "4 tiles west")
CONDITION_ROOT = nil
h = hero(100, 100, WEST, true)
eq(onCastSpell(h), true, "an engine without a root condition: the dash goes")

print(string.format("dash_test: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
