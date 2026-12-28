-- Run from the server/ folder: luajit tests/revealmap_test.lua (or lua5.3; CI runs both)
-- The whole map explored in the beta (O1219, revealmap_core.lua, revealmap.lua, beta_config.lua `revealMap`): the switch,
-- the pointer file's rules, the payload; opcode 142 against the other systems, the README and the client module; then
-- revealmap.lua on a mocked engine: hello answered once a second, the pointer read again after a minute, off at launch.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("revealmap_test", "grep")
local nconst = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then
		nconst = nconst + 1
		rawset(t, k, 9000 + nconst)
		return 9000 + nconst
	end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/revealmap_core.lua")
local K = ChaosRevealMapCore

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ---------------------------------------------------------------- the switch, the pointer, the payload
local beta = dofile("data/scripts/chaos/beta_config.lua")
eq(beta.revealMap, true, "on for the beta (owner 2026-12-28)")
eq(K.enabled(beta), beta.enabled, "only while the beta is on")
eq(K.enabled({enabled = false, revealMap = true}), false, "off at launch with the beta switch")
eq(K.enabled({enabled = true}), false, "off without the key")
eq(K.enabled(nil), false, "no config")

local sha = ("0123456789abcdef"):rep(4)
local function pointer(over)
	local t = {v = 1, name = sha:sub(1, 32) .. ".otmm", sha256 = sha, size = 11000000, tiles = 9, blocks = 1, built = 1, input = "x"}
	for k, v in pairs(over or {}) do
		t[k] = v
	end
	return t
end
eq(K.pointer(pointer()).size, 11000000, "a pointer")
eq(K.pointer(pointer({v = 2})), nil, "another version")
eq(K.pointer(pointer({name = "../x.otmm"})), nil, "a name that is not the hash")
eq(K.pointer(pointer({sha256 = sha:upper()})), nil, "an upper case hash")
eq(K.pointer(pointer({size = 0})), nil, "an empty file")
eq(K.pointer(pointer({size = 1.5})), nil, "half a byte")
eq(K.pointer(pointer({size = K.MAX_BYTES + 1})), nil, "too big")
eq(K.pointer("x"), nil, "not a table")
eq(K.payload({enabled = true, revealMap = true}, K.pointer(pointer())).on, true, "on")
eq(K.payload({enabled = true, revealMap = true}, nil).on, false, "no file yet: off")
local off = K.payload({enabled = false, revealMap = true}, K.pointer(pointer()))
eq(off.on, false, "launch: off")
eq(off.name, nil, "and names no file")
eq(K.due(nil, 5), true, "never read")
eq(K.due(5000, 5001), false, "just read")
eq(K.due(5000, 5000 + K.REREAD_MS), true, "a minute later")
eq(K.due(5000, 1000), true, "the clock went back")

-- ---------------------------------------------------------------- opcode 142
eq(ChaosOpcodes.revealMap, 142, "opcode in chaos_constants.lua")
for name, op in pairs(ChaosOpcodes) do
	check(name == "revealMap" or op ~= 142, "opcode 142 also used by " .. name)
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246, 140}) do
	check(op ~= 142, "142 is a reserved opcode " .. op)
end
check(io.open("README.md"):read("*a"):find("| 142 | `revealMap`", 1, true) ~= nil, "README opcode row 142")
do
	local scanned = 0
	local pipe = io.popen("grep -rlE 'OPCODE[A-Z_]* = 142\\b' ../client/overlay/modules 2>/dev/null")
	for line in (pipe and pipe:read("*a") or ""):gmatch("[^\n]+") do
		scanned = scanned + 1
		check(line:find("game_revealmap", 1, true) ~= nil, "142 also named by " .. line)
	end
	if pipe then pipe:close() end
	POSIX.found(scanned, "the client module naming 142 (game_revealmap)")
end

-- ---------------------------------------------------------------- revealmap.lua on a mocked engine
local events, sent, registered, clock = {}, {}, {}, 1000
CreatureEvent = function(name)
	local ev = {name = name, type = function() end}
	ev.register = function(self) events[name] = self end
	return ev
end
local realOpen, realTime, realPrint, text, lines = io.open, os.time, print, nil, 0
io.open = function(path, mode)
	if path ~= K.POINTER then return realOpen(path, mode) end
	return text and {read = function() return text end, close = function() end} or nil
end
os.time = function(t) return t and realTime(t) or clock end
json = {decode = function(t) if type(t) ~= "table" then error("not json") end return t end, encode = function(t) return t end}
Chaos.decode = function(b) return b end
Chaos.send = function(_, opcode, action, data) sent[#sent + 1] = {opcode = opcode, action = action, data = data} return true end
Chaos.limited = function() return false end
Chaos.beta = {enabled = true, revealMap = true}
print = function() lines = lines + 1 end
dofile("data/scripts/chaos/revealmap.lua")
local player = {registerEvent = function(_, name) registered[name] = true end}
eq(events.ChaosRevealMapLogin.onLogin(player), true, "the login goes on")
eq(registered.ChaosRevealMapExtended, true, "the handler is registered")
local function hello(op, action)
	local n = #sent
	events.ChaosRevealMapExtended.onExtendedOpcode(player, op or 142, {action = action or "hello"})
	return #sent > n and sent[#sent].data or nil
end
eq(hello(141), nil, "another opcode")
eq(hello(142, "state"), nil, "another action")
eq(hello().on, false, "no file made yet: off")
text = pointer()
eq(hello().on, false, "not read again within the minute")
clock = clock + 60
eq(hello().name, sha:sub(1, 32) .. ".otmm", "the file, without a restart")
eq(sent[#sent].opcode, 142, "on 142")
eq(sent[#sent].action, "state", "as state")
eq(lines, 0, "nothing on the console")
clock, text = clock + 60, "rubbish"
eq(hello().on, false, "a damaged pointer: off")
eq(lines, 1, "and one console line")
clock, text = clock + 60, pointer()
eq(hello().on, true, "on again")
Chaos.beta = {enabled = false, revealMap = true}
eq(hello().on, false, "the beta switch off at launch: every client hears off")
Chaos.limited = function() return true end
eq(hello(), nil, "the rate limit")
io.open, os.time, print = realOpen, realTime, realPrint

print(("revealmap: %d checks, %d failures"):format(count, failures))
if failures > 0 then os.exit(1) end
