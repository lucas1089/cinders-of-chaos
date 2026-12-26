-- Run from the server/ folder: luajit tests/records_firsts_group_test.lua (and lua5.3; CI runs both)
-- O1168: the realm first of a boss killed by a big group keeps every character of it after a restart, and nobody else.

local checks = 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		error(what .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local rows = {}
MESSAGE_EVENT_ADVANCE, MESSAGE_INFO_DESCR = 19, 22
json = {encode = function(x) return x end}
dofile("data/scripts/chaos/chaos_constants.lua")
local quiet = print
print = function() end
local function onQuery(q)
	if q:find("INSERT IGNORE INTO `chaos_records_firsts`", 1, true) then
		local season, target, board, name, members, guids, value, at =
			q:match("VALUES %('([^']*)', '([^']*)', '([^']*)', '([^']*)', '([^']*)', '([^']*)', (%d+), (%d+)%)")
		rows[#rows + 1] = {season = season, target = target, board = board, name = name, members = members, guids = guids,
			value = tonumber(value), at = tonumber(at)}
	end
	return true
end
db = {query = onQuery, asyncQuery = onQuery, storeQuery = function() return nil end,
	escapeString = function(x) return "'" .. tostring(x):gsub("'", "''") .. "'" end}
result = {}
Chaos.isMultiClient = function() return false end
Chaos.select = function(q)
	if q:find("FROM `chaos_records_firsts`", 1, true) then return rows end
	return {}
end
local function event()
	return function(name)
		local e = {}
		function e:register() end
		function e:interval() end
		function e:separator() end
		function e:type() end
		return e
	end
end
CreatureEvent, GlobalEvent, TalkAction = event(), event(), event()
ChaosTitles = {register = function() end, registerFrame = function() end}
local players = {}
local function mk(guid, name)
	return {getGuid = function() return guid end, getName = function() return name end, getId = function() return guid + 268435456 end,
		getGroup = function() return {getId = function() return 1 end} end,
		getVocation = function() return {getId = function() return 4 end} end, sendTextMessage = function() end,
		sendExtendedOpcode = function() end}
end
Game = {getPlayers = function() return players end, broadcastMessage = function() end}
Player = function() return nil end
Vocation = function() return nil end
ChaosRiftConfig = dofile("data/scripts/chaos/rift_config.lua")
ChaosWorldBoss = {state = {fightStart = os.time() - 400}, computeRewards = function() return {} end}
ChaosRiftCore, ChaosExclusives, ChaosTower, ChaosAchievements = {}, {}, {}, {}
dofile("data/scripts/chaos/records.lua")
print = quiet
-- a world boss group of 40 (records_config.lua maxGroup), ids of three and four digits: a cut would go through an id
local first, shares = 993, {}
for i = 1, 40 do
	players[i] = mk(first + i - 1, "Hero" .. i)
	shares[i] = {guid = first + i - 1, name = "Hero" .. i, damage = 100}
end
local function holders()
	local n = 0
	for i = 1, 40 do n = n + (#ChaosRecords.titlesOf(players[i]) > 0 and 1 or 0) end
	return n
end
print = function() end
ChaosWorldBoss.computeRewards(shares, {}, {name = "Kaelgor the Infernal Warlord"})
eq(holders(), 40, "every one of the group holds the title after the kill")
-- the restart: memory is gone, the table answers
ChaosRecords.firsts = {season = nil, byTarget = {}, byGuid = {}}
ChaosRecords.loadFirsts()
eq(holders(), 40, "and after a restart")
for guid = 1, first - 1 do
	eq(#ChaosRecords.titlesOf(mk(guid, "x")), 0, "nobody who was not there: id " .. guid)
end
-- a list longer than the column ends at a whole id
rows = {}
for i = 1, 40 do
	players[i] = mk(1234567890120 + i, "Hero" .. i)
	shares[i].guid = 1234567890120 + i
end
ChaosRecords.firsts = {season = nil, byTarget = {}, byGuid = {}}
ChaosWorldBoss.computeRewards(shares, {}, {name = "Kaelgor the Infernal Warlord"})
eq(#rows[1].guids <= 500, true, "the list fits the column")
for id in rows[1].guids:gmatch("%d+") do eq(#id, 13, "whole ids only") end
print = quiet
for _, path in ipairs({"data/scripts/chaos/records.lua", "sql/chaos_records.sql"}) do
	local f = assert(io.open(path))
	eq(f:read("*a"):find("`guids` varchar(500)", 1, true) ~= nil, true, path .. ": the column holds them")
	f:close()
end
print("records_firsts_group_test: " .. checks .. " checks OK")
