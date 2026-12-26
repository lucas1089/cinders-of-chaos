-- Run from the server/ folder: luajit tests/season_restart_test.lua (and lua5.3; CI runs both)
-- O1168: a season started by hand (/season start 1, docs/LAUNCH.md) survives the 06:00 restart. The startup events run in name
-- order, so the Chronicle and Discord ask for the season before season.lua's own event has read server_config. Real season.lua,
-- chronicle.lua and discord.lua on a mocked engine and a small fake database.

local checks = 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		error(what .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
unpack = unpack or table.unpack
local print_ = print
dofile("data/scripts/chaos/timezone_core.lua")
local globals, regs, talks
local function ev(store) return function(name)
	local e = setmetatable({}, {__index = function() return function() end end})
	e.register = function() store()[name] = e end
	return e
end end
GlobalEvent, CreatureEvent = ev(function() return globals end), ev(function() return regs end)
TalkAction = ev(function() return talks end)
MoveEvent = function() return setmetatable({}, {__index = function() return function() end end}) end
EventCallback = setmetatable({}, {__index = function() return function() end end, __newindex = function() end})
SKILL_LEVEL = 8
json = {encode = function() return "{}" end}
-- the database that survives the restart
local conf, state, prog, record = {}, {}, {}, 0
local posts = {} -- the Discord rows queued (kind)
local cur
local function nums(s) local t = {} for n in s:gmatch("(%-?%d+)") do t[#t + 1] = tonumber(n) end return t end
db = {escapeString = function(s) return "'" .. tostring(s):gsub("'", "") .. "'" end}
function db.query(q)
	local k, v = q:match("INSERT INTO `server_config` .-VALUES %('([^']*)', '([^']*)'%)")
	if k then conf[k] = v end
	local s, arc, rest = q:match("INSERT INTO `chaos_chronicle_state` .-VALUES %((%d+), '([^']*)', (.-)%) ON DUP")
	if s then
		local n = nums(rest)
		local old = state[tonumber(s)]
		state[tonumber(s)] = {season = tonumber(s), arc = arc, chapter = n[1], done = n[2], started_at = old and old.started_at or n[3], finished_at = n[4]}
	end
	local a = q:match("INSERT INTO `chaos_chronicle_progress` .-VALUES (%b())")
	if a then
		local ss, c, g, p, t, d = a:match("^%((%d+), (%d+), (%d+), '[^']*', (%d+), (%d+), (%d+)%)")
		prog[c .. ":" .. g] = {chapter = tonumber(c), goal = tonumber(g), progress = tonumber(p), done_at = tonumber(d)}
	end
	if q:find("chaos_discord_queue", 1, true) and q:find("INSERT") then posts[#posts + 1] = q:match("'(season_%a+)'") or q:match("'(chronicle)'") end
	if q:find("INSERT IGNORE INTO `chaos_chronicle_record`", 1, true) then record = record + 1 end
	return true
end
db.asyncQuery = db.query
function db.storeQuery(q)
	local k = q:match("FROM `server_config` WHERE `config` = '([^']*)'")
	if k and conf[k] then cur = {value = conf[k]} return 1 end
	return false
end
result = {getNumber = function(_, c) return tonumber(cur[c]) or 0 end, getString = function(_, c) return tostring(cur[c] or "") end, free = function() end}
local casts
local clock = os.time()
local realTime = os.time
os.time = function(t) if t then return realTime(t) end return clock end
Game = {getPlayers = function() return {} end, setStorageValue = function() end, getStorageValue = function() return -1 end, broadcastMessage = function(t) casts[#casts + 1] = t end}
Position = function(x, y, z) return {x = x, y = y, z = z, sendMagicEffect = function() end} end
Tile = function() return nil end
Town = function() return nil end
ItemType = function(id) return {getClientId = function() return id end, isPickupable = function() return true end} end
addEvent = function() end
Player = setmetatable({}, {__call = function() return nil end})

-- a server start: every script loaded in file order, then the startup events by name (std::map of the engine)
local function boot()
	globals, regs, talks, casts = {}, {}, {}, {}
	for _, k in ipairs({"Chaos", "ChaosI18n", "ChaosSeason", "ChaosChronicle", "ChaosRecords", "ChaosAchievements", "ChaosInvasion", "ChaosChronicleCore", "ChaosDiscord", "ChaosDiscordCore", "ChaosDiscordConfig"}) do _G[k] = nil end
	dofile("data/scripts/chaos/chaos_constants.lua")
	dofile("data/scripts/chaos/i18n_core.lua")
	Chaos.broadcast = function(_, t) casts[#casts + 1] = type(t) == "function" and t("en") or tostring(t) return t end
	Chaos.select = function(q)
		if q:find("FROM `chaos_chronicle_state` WHERE `finished_at` = 0", 1, true) then
			local out, id = {}, tonumber(q:match("<> (%-?%d+)"))
			for s, r in pairs(state) do if r.finished_at == 0 and s ~= id then out[#out + 1] = r end end
			return out
		elseif q:find("FROM `chaos_chronicle_state` WHERE `finished_at` > 0", 1, true) then
			local out = {} for _, r in pairs(state) do if r.finished_at > 0 then out[#out + 1] = r end end
			return out
		elseif q:find("FROM `chaos_chronicle_state` WHERE `season` =", 1, true) then
			return {state[tonumber(q:match("= (%d+)"))]}
		elseif q:find("FROM `chaos_chronicle_progress`", 1, true) then
			local out = {} for _, r in pairs(prog) do out[#out + 1] = r end return out
		end
		return {}
	end
	ChaosRecords = {submit = function() return true end}
	ChaosAchievements = {progress = function() end}
	ChaosInvasion = {deliver = function() end}
	print = function() end
	dofile("data/scripts/chaos/chronicle.lua")
	dofile("data/scripts/chaos/discord.lua")
	dofile("data/scripts/chaos/season.lua")
	local names = {}
	for n, e in pairs(globals) do if rawget(e, "onStartup") then names[#names + 1] = n end end
	table.sort(names)
	for _, n in ipairs(names) do globals[n].onStartup() end
	print = print_
	return table.concat(names, ", ")
end
local function tick() print = function() end globals.ChaosDiscordClock.onThink(60000) globals.ChaosSeasonCheck.onThink(60000) globals.ChaosChronicleTick.onThink(60000) print = print_ end
local function open(what)
	local s, x = ChaosSeason.current(), ChaosChronicle.state
	eq(s ~= nil and s.id, 1, what .. ": the season runs")
	eq(x ~= nil, true, what .. ": the Chronicle runs")
	eq(state[1].finished_at, 0, what .. ": and is not closed in the database")
end
eq(boot(), "ChaosChronicleStartup, ChaosDiscordStartup, ChaosSeasonStartup", "the engine's order of the startup events")
db.query("INSERT INTO `server_config` (`config`, `value`) VALUES ('" .. Chaos.seasonConfig.configPrefix .. "1_start', '" .. (clock - 60) .. "')") -- what /season start 1 writes
ChaosSeason.loadOverrides()
tick()
open("after /season start 1")
ChaosChronicle.add({kind = "level", level = 300}, {{guid = 7, name = "Some Hero"}})
clock = clock + 60 tick()
posts = {}
clock = clock + 3600
boot()
open("right after the 06:00 restart")
clock = clock + 60 tick() clock = clock + 60 tick()
open("two minutes later")
eq(#posts, 0, "no Discord post says the season ended or began again")
clock = clock + 86400 boot() clock = clock + 60 tick()
open("after the next restart")
print("season_restart_test: " .. checks .. " checks OK")
