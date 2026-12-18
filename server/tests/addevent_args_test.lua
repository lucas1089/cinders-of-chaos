-- Run from the server/ folder: luajit tests/addevent_args_test.lua (and lua5.3; CI runs both)
-- O695: the engine's addEvent refuses an object argument ("Argument #N is unsafe") and the event never runs: the card set
-- effects of cards.lua failed this way. This scan reads every addEvent call of the chaos revscripts and the chaos libs and
-- fails when an argument after the function and the delay is a bare name of a game object (player, creature, target, ...).
-- Pass the id (getId, getGuid, a name) and look the object up inside the event. A plain table of numbers (a position) passes.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("addevent_args_test", "ls")

local checks, failures = 0, 0
local function ok(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end

-- names that hold a game object in this code base (never an id): an argument spelled exactly so is refused
local OBJECT_NAMES = {}
for _, n in ipairs({"player", "creature", "target", "monster", "attacker", "item", "summon", "boss", "caster", "victim",
	"killer", "npc", "corpse", "container", "tile", "self"}) do
	OBJECT_NAMES[n] = true
end

-- the top-level arguments of the call whose "(" is at s[open]
local function splitArgs(s, open)
	local args, cur, depth, i = {}, {}, 0, open
	local quote
	while i <= #s do
		local ch = s:sub(i, i)
		if quote then
			cur[#cur + 1] = ch
			if ch == "\\" then
				i = i + 1
				cur[#cur + 1] = s:sub(i, i)
			elseif ch == quote then
				quote = nil
			end
		elseif ch == '"' or ch == "'" then
			quote = ch
			cur[#cur + 1] = ch
		elseif ch == "(" or ch == "{" or ch == "[" then
			depth = depth + 1
			if depth > 1 then cur[#cur + 1] = ch end
		elseif ch == ")" or ch == "}" or ch == "]" then
			depth = depth - 1
			if depth == 0 then
				args[#args + 1] = table.concat(cur)
				return args
			end
			cur[#cur + 1] = ch
		elseif ch == "," and depth == 1 then
			args[#args + 1] = table.concat(cur)
			cur = {}
		else
			cur[#cur + 1] = ch
		end
		i = i + 1
	end
	return args
end

-- {line, argument index, name} of every object argument of an addEvent call in the text
local function offenders(text)
	local found = {}
	local pos = 1
	while true do
		local a, b = text:find("%f[%w_]addEvent%s*%(", pos)
		if not a then break end
		local line = select(2, text:sub(1, a):gsub("\n", "")) + 1
		local args = splitArgs(text, b)
		for i = 3, #args do
			local name = args[i]:match("^%s*([%a_][%w_]*)%s*$")
			if name and OBJECT_NAMES[name] then
				found[#found + 1] = {line, i, name}
			end
		end
		pos = b + 1
	end
	return found
end

-- the scan itself on known cases
local function count(text) return #offenders(text) end
ok(count("addEvent(fn, 0, player:getId())") == 0, "an id passes")
ok(count("addEvent(fn, 0, cid, {x = p.x, y = p.y, z = p.z})") == 0, "a position table passes")
ok(count("addEvent(fn, 100, player)") == 1, "a player object is refused")
ok(count("addEvent(function(a, b) end, 0,\n\tpid, creature)") == 1, "a creature object over two lines is refused")
ok(count('addEvent(fn, 0, "player", target:getName())') == 0, "a string and a name pass")
ok(count("addEvent(fn, 0, f(player, creature), x)") == 0, "objects inside a nested call are its own business")
ok(offenders("x\naddEvent(fn, 0, a, b, c, d, attacker, creature)")[1][2] == 7, "the argument number as the engine counts it")

-- every chaos script and lib
local files = {}
for _, dir in ipairs({"data/scripts/chaos", "data/lib"}) do
	local okLs, ls = pcall(io.popen, "ls " .. dir)
	ok(okLs and ls ~= nil, "list " .. dir)
	if okLs and ls then
		for name in ls:lines() do
			if name:match("%.lua$") then
				files[#files + 1] = dir .. "/" .. name
			end
		end
		ls:close()
	end
end
ok(#files > 100, "the scan reads the chaos files (" .. #files .. ")")
local calls = 0
for _, path in ipairs(files) do
	local f = io.open(path, "r")
	if f then
		local text = f:read("*a")
		f:close()
		for _ in text:gmatch("%f[%w_]addEvent%s*%(") do calls = calls + 1 end
		for _, o in ipairs(offenders(text)) do
			ok(false, string.format("%s:%d addEvent argument #%d is the object %q: pass its id and look it up in the event",
				path, o[1], o[2], o[3]))
		end
	end
end
ok(calls > 100, "the scan found the addEvent calls (" .. calls .. ")")
-- cards.lua goes through its own helper `later`, which forwards to addEvent: the set effect call passes ids
local f = io.open("data/scripts/chaos/cards.lua", "r")
local cards = f and f:read("*a") or ""
if f then f:close() end
ok(cards:find("later(setEffects, attacker:getId(), creature:getId()", 1, true) ~= nil,
	"cards.lua: the set effects go by the attacker's and the target's ids")

print(string.format("addevent_args_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
