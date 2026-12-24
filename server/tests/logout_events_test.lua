-- Run from the server/ folder: luajit tests/logout_events_test.lua (and lua5.3; CI runs both)
-- An event that can refuse a logout comes before every event that cleans up (the engine runs them by name and stops at
-- the first refusal; the ones before it have run). raid.lua and descent.lua keep a character in a fight: their refusals
-- cleared the item mods, the passive tree, the Bestiary and more of a character that stayed in the game.
-- The refusals themselves: raid_test.lua, descent_probe_test.lua.
local checks, fails = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local LOGOUT = dofile("tests/lib/logout_events.lua")
local list = LOGOUT.list()
ok(#list > 60, "the scan reads the logout events of server/data (" .. #list .. ")")
local seen, first, refusing = {}, nil, 0
for _, e in ipairs(list) do
	ok(not seen[e.name], e.name .. " is registered once (" .. e.file .. ", " .. tostring(seen[e.name]) .. ")")
	seen[e.name] = e.file
	if e.refuses then
		refusing = refusing + 1
		ok(first == nil, e.file .. ": " .. e.name .. " can refuse the logout after " .. tostring(first) .. " cleaned up")
	else
		first = first or e.name
	end
end
ok(refusing >= 2, "the refusals of the raid and the Descent are found (" .. refusing .. ")")
-- the base server's own logout events start with P, a, h and p
ok(first == nil or first >= "B", "an event that cleans up leaves the names before B to the refusals: " .. tostring(first))
print(string.format("logout_events_test: %d events, %d checks, %d failures", #list, checks, fails))
os.exit(fails == 0 and 0 or 1)
