-- Run from the server/ folder: luajit tests/qol_opcodes_test.lua (and lua5.3; CI runs both)
-- The four opcodes of the quality of life round (O889; server/README.md "Opcode collision check"): 129 place labels and
-- marks, 162 container tidy, 175 server save countdown, 177 session recap. Each is in chaos_constants.lua once, no two
-- ChaosOpcodes share a number, none is an opcode of the reference server or the base client's ExtendedIds, no other
-- Chaos script or client module names it, and the client module listens on it.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("qol_opcodes_test", "ls")
local failures, checks = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		io.write("FAIL " .. label .. "\n")
	end
end
local function eq(a, b, label)
	check(a == b, tostring(label) .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end
local function readFile(path)
	local f = io.open(path, "r")
	if not f then
		return nil
	end
	local s = f:read("*a")
	f:close()
	return s
end

dofile("data/scripts/chaos/chaos_constants.lua")

-- name, number, owner words (a file whose path holds one of them may name the number), client file, server config
local OWN = {
	{"placeMarks", 129, {"place_marks", "game_placemarks"}, "../client/overlay/modules/game_placemarks/placemarkslogic.lua",
		"data/scripts/chaos/place_marks_config.lua"},
	{"containerTidy", 162, {"container_tidy", "game_containertidy"}, "../client/overlay/modules/game_containertidy/tidylogic.lua"},
	{"serverSave", 175, {"server_save", "game_savewatch"}, "../client/overlay/modules/game_savewatch/savewatchlogic.lua",
		"data/scripts/chaos/server_save_config.lua"},
	{"sessionRecap", 177, {"session_recap", "game_recap"}, "../client/overlay/modules/game_recap/recaplogic.lua",
		"data/scripts/chaos/session_recap_config.lua"}
}

local seen = {}
for name, v in pairs(ChaosOpcodes) do
	check(seen[v] == nil, "opcode " .. v .. " used twice (" .. name .. ", " .. tostring(seen[v]) .. ")")
	seen[v] = name
end
local REFERENCE = {1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 125, 126, 127, 144, 145, 146, 140, 210, 212,
	213, 230, 246, 172}
local constants = readFile("data/scripts/chaos/chaos_constants.lua") or ""

local files = {}
local p = io.popen("ls data/scripts/chaos/*.lua data/lib/*.lua ../client/overlay/modules/*/*.lua 2>/dev/null")
for file in p:lines() do
	if not file:find("_test.lua", 1, true) and not file:find("chaos_constants", 1, true) then
		files[#files + 1] = file
	end
end
p:close()
check(#files > 100, "the script and module lists were read")

for _, o in ipairs(OWN) do
	local name, num, owners, client, config = o[1], o[2], o[3], o[4], o[5]
	eq(ChaosOpcodes[name], num, "ChaosOpcodes." .. name)
	for _, r in ipairs(REFERENCE) do
		check(num ~= r, name .. ": not a reference or retired opcode " .. r)
	end
	local _, n = constants:gsub("ChaosOpcodes%." .. name .. " = " .. num .. "%f[%D]", "")
	eq(n, 1, name .. " named once in chaos_constants.lua")
	local others = 0
	for _, file in ipairs(files) do
		local mine = false
		for _, w in ipairs(owners) do
			if file:find(w, 1, true) then
				mine = true
			end
		end
		if not mine then
			local s = readFile(file) or ""
			if s:find("[Oo][Pp][Cc][Oo][Dd][Ee][%w_]*%s*=%s*" .. num .. "%f[%D]") or s:find("xtended[%w]*Opcode%(%s*" .. num .. "%f[%D]") then
				others = others + 1
				io.write("opcode " .. num .. " in " .. file .. "\n")
			end
		end
	end
	eq(others, 0, "no other script or module on " .. num)
	local c = readFile(client) or ""
	check(c:find("L.OPCODE = " .. num, 1, true) ~= nil, name .. ": the client module listens on " .. num)
	if config then
		eq(dofile(config).opcode, num, name .. ": config opcode")
	end
end

print(string.format("qol_opcodes_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
