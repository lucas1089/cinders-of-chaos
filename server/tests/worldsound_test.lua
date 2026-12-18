-- Run from the server/ folder: luajit tests/worldsound_test.lua (no engine needed; CI runs it with luajit and lua5.3)
-- Covers the world sounds (O888; data/scripts/chaos/worldsound_core.lua, worldsound_config.lua, worldsound.lua; client
-- game_chaossound): the opcode (124: free in the reference server and client, unique among ChaosOpcodes, named by no other
-- script or client module; the client listens on it), the sorting of item names into door materials, open and closed,
-- levers and container kinds, the message over a fake item table and its client ids, the client's own reader of it
-- (game_chaossound soundlogic.lua S.worldIndex), and the glue on a mocked engine: login sends once after the delay, the
-- list is made once, hello is rate limited, a big list goes in parts.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("worldsound_test", "ls")
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/worldsound_core.lua")
local W = ChaosWorldSoundCore
local cfg = dofile("data/scripts/chaos/worldsound_config.lua")

local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function readFile(path)
	local f = io.open(path, "r")
	if not f then return nil end
	local s = f:read("*a")
	f:close()
	return s
end

-- ------------------------------------------------------------------ opcode
eq(ChaosOpcodes.worldSound, 124, "opcode 124")
do
	local seen = {}
	for name, v in pairs(ChaosOpcodes) do
		ok(seen[v] == nil, "opcode " .. v .. " used twice (" .. name .. ", " .. tostring(seen[v]) .. ")")
		seen[v] = name
	end
	for _, v in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, -- the reference server
			126, 127, -- its NPC scripts' currency opcodes
			140, 144, 145, 146, 210, 212, 213, 230, 246}) do -- the reference client's own ExtendedIds
		ok(ChaosOpcodes.worldSound ~= v, "not an opcode of the reference server or client: " .. v)
	end
	local others = 0
	local scanned = 0
	local p = io.popen("ls data/scripts/chaos/*.lua ../client/overlay/modules/*/*.lua 2>/dev/null")
	for file in p:lines() do
		scanned = scanned + 1
		if not file:find("worldsound", 1, true) and not file:find("chaos_constants", 1, true)
				and not file:find("game_chaossound/chaossound.lua", 1, true) and not file:find("_test.lua", 1, true) then
			local s = readFile(file) or ""
			if s:find("[Oo][Pp][Cc][Oo][Dd][Ee][%w_]*%s*=%s*124%f[%D]") or s:find("xtended[%w]*Opcode%(%s*124%f[%D]") then
				others = others + 1
				print("opcode 124 in " .. file)
			end
		end
	end
	POSIX.found(scanned, "the server scripts and client modules")
	p:close()
	eq(others, 0, "no other script or module on 124")
	local client = readFile("../client/overlay/modules/game_chaossound/chaossound.lua") or ""
	ok(client:find("local WORLD_OPCODE = 124", 1, true) ~= nil, "the client listens on 124")
	local readme = readFile("README.md") or ""
	ok(readme:find("World sounds (O888)", 1, true) ~= nil, "README has the section")
	ok(readme:find("took **124**", 1, true) ~= nil, "README opcode collision check names 124")
end

-- ------------------------------------------------------------------ sorting
local function door(name, blocking) return {name = name, door = true, blocking = blocking} end
local function kind(f) return {W.classify(f, cfg)} end
local function same(t, want, what)
	local function s(x) local o = {} for i, v in ipairs(x) do o[i] = tostring(v) end return table.concat(o, ",") end
	eq(s(t), s(want), what)
end
same(kind(door("door", true)), {"door", "wood", "false"}, "a closed stock door is wood")
local k = kind(door("door", false))
eq(k[3], true, "an open door (not blocking) is open")
eq(W.doorMaterial("gate of expertise", cfg), "wood", "gate of expertise is wood")
eq(W.doorMaterial("quest door", cfg), "wood", "quest door is wood")
eq(W.doorMaterial("wooden gate", cfg), "wood", "a wooden gate is wood")
eq(W.doorMaterial("iron bars", cfg), "iron", "iron bars")
eq(W.doorMaterial("prison door", cfg), "iron", "a prison door is iron")
eq(W.doorMaterial("Metal Gate", cfg), "iron", "a metal gate is iron, not fence")
eq(W.doorMaterial("stone door", cfg), "stone", "stone")
eq(W.doorMaterial("marble door", cfg), "stone", "marble")
eq(W.doorMaterial("fence gate", cfg), "fence", "fence gate")
eq(W.doorMaterial("gate", cfg), "fence", "a plain gate is a fence gate")
eq(W.doorMaterial("fur curtain", cfg), "curtain", "fur curtain")
eq(W.doorMaterial("bead curtain", cfg), "curtain", "bead curtain")
same(kind({name = "lever", container = false}), {"lever"}, "a lever")
same(kind({name = "chest", container = true}), {"container", "chest"}, "a chest")
same(kind({name = "depot chest", container = true}), {"container", "chest"}, "the depot chest")
same(kind({name = "wooden crate", container = true}), {"container", "crate"}, "a crate")
same(kind({name = "drawer", container = true}), {"container", "drawer"}, "a drawer")
same(kind({name = "wardrobe", container = true}), {"container", "drawer"}, "a wardrobe")
same(kind({name = "coffin", container = true}), {"container", "coffin"}, "a coffin")
same(kind({name = "sarcophagus", container = true}), {"container", "coffin"}, "a sarcophagus")
same(kind({name = "backpack", container = true}), {}, "a backpack is silent")
same(kind({name = "bag of treasure", container = true}), {}, "a bag is silent whatever it says")
same(kind({name = "chest", container = false}), {}, "a chest that is no container (a quest chest) is silent here")
same(kind({name = "", door = true}), {}, "no name")
same(kind(nil), {}, "no facts")

-- ------------------------------------------------------------------ the message
local items = {
	[1209] = door("door", true), [1210] = door("door", true), [1211] = door("door", false),
	[1249] = door("iron bars", true), [1250] = door("iron bars", false),
	[1539] = door("fence gate", true), [1540] = door("fence gate", false),
	[1945] = {name = "lever"}, [1946] = {name = "lever"},
	[1740] = {name = "chest", container = true}, [1739] = {name = "crate", container = true},
	[1716] = {name = "drawer", container = true}, [7520] = {name = "coffin", container = true},
	[1988] = {name = "backpack", container = true}, [2160] = {name = "crystal coin"},
}
local small = {minId = 100, maxId = 8000, woodFirst = cfg.woodFirst, doorOrder = cfg.doorOrder, doorWords = cfg.doorWords,
	leverWords = cfg.leverWords, notContainer = cfg.notContainer, containerWords = cfg.containerWords}
local msg, count = W.build(function(id) return items[id] end, small)
eq(count, 13, "13 items named")
eq(msg.v, 1, "version")
same(msg.door.wood.c, {1209, 1210}, "closed wooden doors")
same(msg.door.wood.o, {1211}, "open wooden door")
same(msg.door.iron.o, {1250}, "open iron bars")
same(msg.lever, {1945, 1946}, "levers")
same(msg.coffin, {7520}, "coffin")
eq(#msg.door.stone.o + #msg.door.stone.c, 0, "no stone door in the fake list")
-- server id -> client id: the client sees client ids; one without a client id is dropped
local cmsg = W.toClientIds(msg, function(id) if id == 1946 then return 0 end return id - 100 end)
same(cmsg.door.wood.c, {1109, 1110}, "client ids")
same(cmsg.lever, {1845}, "an item without a client id is left out")
same(cmsg.chest, {1640}, "chest client id")

-- the client's reader takes the server's message (game_chaossound soundlogic.lua)
dofile("../client/overlay/modules/game_chaossound/soundlogic.lua")
local S = ChaosSoundLogic
eq(S.WORLD_VERSION, W.VERSION, "client and server versions")
same(S.DOOR_MATERIALS, W.MATERIALS, "client and server door materials")
same(S.CONTAINER_KINDS, W.CONTAINERS, "client and server container kinds")
local idx = S.worldIndex(cmsg)
eq(S.transformKey(idx, 1110, 1111), "door_wood_open", "the client opens a wooden door of the message")
eq(S.transformKey(idx, 1150, 1149), "door_iron_close", "and closes iron bars")
eq(S.containerKey(idx, 7420), "coffin", "and knows the coffin")
eq(S.containerKey(idx, 1888), nil, "but not the backpack")
for _, mat in ipairs(W.MATERIALS) do
	if mat ~= "curtain" then
		ok(S.SETS["door_" .. mat .. "_open"] and S.SETS["door_" .. mat .. "_close"], "client sounds for " .. mat .. " doors")
	end
end
ok(S.SETS.door_curtain ~= nil, "client sound for curtains")
for _, c in ipairs(W.CONTAINERS) do
	ok(S.SETS[c] ~= nil, "client sound for " .. c)
end

-- ------------------------------------------------------------------ the glue on a mocked engine
local events, sentOps, scheduled = {}, {}, {}
function CreatureEvent(name)
	local e = {name = name}
	function e:type() return self end
	function e:register() events[name] = self end
	return e
end
function addEvent(fn, ms) scheduled[#scheduled + 1] = {fn = fn, ms = ms} end
local clock = 1000000
os.mtime = function() return clock end
json = {
	encode = function(v)
		local function enc(x)
			if type(x) == "table" then
				if #x > 0 or next(x) == nil then
					local parts = {}
					for _, y in ipairs(x) do parts[#parts + 1] = enc(y) end
					return "[" .. table.concat(parts, ",") .. "]"
				end
				local keys = {}
				for kk in pairs(x) do keys[#keys + 1] = kk end
				table.sort(keys)
				local parts = {}
				for _, kk in ipairs(keys) do parts[#parts + 1] = '"' .. kk .. '":' .. enc(x[kk]) end
				return "{" .. table.concat(parts, ",") .. "}"
			elseif type(x) == "string" then
				return '"' .. x .. '"'
			end
			return tostring(x)
		end
		return enc(v)
	end,
	decode = function(str)
		local action = str:match('^{"action":"(%w+)"}$')
		if not action then error("bad json") end
		return {action = action}
	end
}
-- a fake item table for the engine: many doors, so the list goes over 8192 bytes
local engineItems = {}
for id = 5000, 7999 do engineItems[id] = door(id % 2 == 0 and "door" or "stone door", id % 3 ~= 0) end
engineItems[1945] = {name = "lever"}
local looked = 0
function ItemType(id)
	looked = looked + 1
	local f = engineItems[id]
	local it = {}
	function it:getId() return f and id or 0 end
	function it:getName() return f and f.name or "" end
	function it:isDoor() return f and f.door == true or false end
	function it:isBlocking() return f and f.blocking == true or false end
	function it:isContainer() return f and f.container == true or false end
	function it:getClientId() return f and id - 100 or 0 end
	return it
end
local byId = {}
local function newPlayer(id)
	local pl = {id = id, registered = {}}
	function pl:getId() return self.id end
	function pl:registerEvent(name) self.registered[#self.registered + 1] = name end
	function pl:sendExtendedOpcode(op, buffer) sentOps[#sentOps + 1] = {to = self.id, op = op, buffer = buffer} return true end
	byId[id] = pl
	return pl
end
function Player(id) return byId[id] end
local realPrint = print
local printed = {}
print = function(s) printed[#printed + 1] = s end
dofile("data/scripts/chaos/ratelimit.lua")
dofile("data/scripts/chaos/worldsound.lua")
print = realPrint
ok(events.ChaosWorldSoundLogin ~= nil and events.ChaosWorldSoundExtended ~= nil, "events registered")
local a = newPlayer(1)
events.ChaosWorldSoundLogin.onLogin(a)
eq(table.concat(a.registered, ","), "ChaosWorldSoundExtended", "login registers the opcode event")
eq(#sentOps, 0, "nothing at once")
eq(#scheduled, 1, "one send scheduled")
eq(scheduled[1].ms, cfg.sendDelayMs, "after the delay")
print = function(s) printed[#printed + 1] = s end
scheduled[1].fn()
print = realPrint
ok(#sentOps > 1, "a big list goes in parts (" .. #sentOps .. ")")
for _, s in ipairs(sentOps) do
	eq(s.op, 124, "sent on 124")
	ok(#s.buffer <= Chaos.extendedOpcodeMax, "each part under the engine limit")
end
local firstLook = looked
local cached = W.message()
eq(looked, firstLook, "the list is made once")
eq(#cached.door.wood.c + #cached.door.wood.o, 1500, "1500 wooden doors")
eq(#cached.door.stone.c + #cached.door.stone.o, 1500, "1500 stone doors")
same(cached.lever, {1845}, "the lever as a client id")
-- hello: rate limited, and nothing for another opcode or a bad message
local before = #sentOps
events.ChaosWorldSoundExtended.onExtendedOpcode(a, 124, '{"action":"hello"}')
local afterOne = #sentOps
ok(afterOne > before, "hello sends the list")
events.ChaosWorldSoundExtended.onExtendedOpcode(a, 124, '{"action":"hello"}')
eq(#sentOps, afterOne, "a second hello inside 10 s is refused")
clock = clock + 11000
events.ChaosWorldSoundExtended.onExtendedOpcode(a, 125, '{"action":"hello"}')
events.ChaosWorldSoundExtended.onExtendedOpcode(a, 124, 'not json')
eq(#sentOps, afterOne, "another opcode or bad json: nothing")
-- a player who logged out before the delay: nothing, no error
local b = newPlayer(2)
events.ChaosWorldSoundLogin.onLogin(b)
byId[2] = nil
local n = #sentOps
scheduled[#scheduled].fn()
eq(#sentOps, n, "gone before the delay: nothing sent")

print(string.format("worldsound_test: %d checks, %d failed", checks, fails))
os.exit(fails == 0 and 0 or 1)
