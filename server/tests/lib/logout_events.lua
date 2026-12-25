-- The logout events of server/data as the engine runs them (CreatureEvents::playerLogout): in the order of their names,
-- stopped by the first one that does not return true. What ran before a refusal is not undone: a system that cleaned up
-- has forgotten a character that stays in the game, and no login event brings it back.
-- Run from the server/ folder: local LOGOUT = dofile("tests/lib/logout_events.lua")
--   LOGOUT.list()  {{name = , file = , refuses = }, ...} by name; refuses: its handler has a `return false`
--   LOGOUT.run(events, player)  a logout with the real handlers of `events` (name -> event); every other event of the list
--       is taken to clean up. -> true or false (the character stays), the names of the events that cleaned up
local POSIX = dofile("tests/lib/posix.lua")
local L = {}

local listed
function L.list()
	if listed then
		return listed
	end
	listed = {}
	for _, file in ipairs(POSIX.files("grep -rl 'onLogout' --include='*.lua' data | LC_ALL=C sort", "the files with a logout event")) do
		local f = assert(io.open(file, "r"))
		local src = "\n" .. f:read("*a"):gsub("%-%-[^\n]*", "")
		f:close()
		local read = 0
		for at, var, name in src:gmatch("()\n\t*local ([%w_]+) = CreatureEvent%(([^\n]-)%)\n") do
			local rest = src:sub(at)
			-- the lines of this event only: up to the next event that takes the same variable name
			local again = rest:find("\n\t*local " .. var .. " = CreatureEvent", 2)
			rest = again and rest:sub(1, again) or rest
			local tabs = rest:match("\n(\t*)function " .. var .. "%.onLogout%(")
			local body = tabs and rest:match("\n" .. tabs .. "function " .. var .. "%.onLogout%(.-\n" .. tabs .. "end")
			local alias = rest:match("\n\t*" .. var .. "%.onLogout = ([%w_%.]+)")
			if alias then
				body = assert(src:match("\nfunction " .. alias:gsub("%.", "%%.") .. "%(.-\nend"), file .. ": no body of " .. alias)
			end
			if body then
				read = read + 1
				listed[#listed + 1] = {name = name:match('^"([%w_]+)"') or name, file = file, refuses = body:find("return false", 1, true) ~= nil}
			end
		end
		-- (a module's own function is K.onLogout, CU.onLogout: short names)
		local _, handlers = src:gsub("function %w%w%w+%.onLogout%(", "")
		local _, aliases = src:gsub("\n\t*[a-z][%w_]*%.onLogout = ", "")
		assert(read == handlers + aliases, file .. ": " .. read .. " logout events read of " .. handlers + aliases)
	end
	table.sort(listed, function(a, b) return a.name < b.name end)
	return listed
end

function L.run(events, player)
	local cleaned = {}
	for _, e in ipairs(L.list()) do
		local real = events[e.name]
		if real and real.onLogout then
			if real.onLogout(player) ~= true then
				return false, cleaned
			end
		end
		if not e.refuses then
			cleaned[#cleaned + 1] = e.name
		end
	end
	return true, cleaned
end

return L
