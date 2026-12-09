-- Run from the server/ folder: luajit tests/season_milestones_test.lua (and lua5.3; CI runs both).
-- O871 phase 4: ChaosSeason.milestonesOf (season.lua) on a mocked engine: the season's reward track as rows of the Season
-- Pass's free track. A character of the running season sees its own progress and the account's unlocked milestones;
-- a character outside the season sees the track with no progress; no season at all gives nil.
if not (ChaosTimezone and ChaosTimezone.date) then
	dofile("data/scripts/chaos/timezone_core.lua")
end

local checks, failures = 0, 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		failures = failures + 1
		print("FAIL: " .. tostring(m) .. ": " .. tostring(a) .. " ~= " .. tostring(b))
	end
end

-- ---------------------------------------------------------------- the engine, mocked
local function noop() end
local function event()
	return setmetatable({}, {__index = function() return noop end})
end
EventCallback = event()
GlobalEvent = function() return event() end
CreatureEvent = function() return event() end
TalkAction = function() return event() end
db = {query = noop, asyncQuery = noop, storeQuery = function() return false end, escapeString = function(s) return "'" .. tostring(s) .. "'" end}
result = {getNumber = function() return 0 end, getString = function() return "" end, free = noop}
Game = {getPlayers = function() return {} end}

dofile("data/scripts/chaos/season.lua")
local S = ChaosSeason
local cfg = Chaos.seasonConfig
eq(type(S.milestonesOf), "function", "season.lua gives milestonesOf")

local season = cfg.seasons[1]
local now = os.time()
local function player(guid, account, level)
	local p = {}
	function p:getGuid() return guid end
	function p:getAccountId() return account end
	function p:getLevel() return level end
	return p
end

-- the season running now (an override like /season start), a character of it with stats and an unlocked milestone
S.ov[season.id] = {start = now - 3600, finish = now + 30 * 86400}
S.rows[101] = {season = season.id, migrated = 0, account = 7}
S.rowAt[101] = nil
S.stats[101] = {bounty = 12, worldboss = 9}
S.reached[7] = {{season = season.id, key = "level100", by = "Ana", at = now - 60},
	{season = season.id + 99, key = "level300", by = "Old", at = now - 60}}
local track = season.track or cfg.track
local rows = S.milestonesOf(player(101, 7, 350))
eq(type(rows), "table", "a running season: rows")
local offered = 0
for _, m in ipairs(track) do
	if not m.requires or _G[m.requires] ~= nil then
		offered = offered + 1
	end
end
eq(#rows, offered, "one row per milestone the server offers (a requires of a missing system is left out)")
local byName = {}
for _, r in ipairs(rows) do
	byName[r.name] = r
	eq(r.key, nil, "a row carries no key (only the pass's fields)")
	eq(type(r.reward), "string", r.name .. ": the reward is a text")
end
eq(byName["Reach level 100"].unlocked, true, "the account's reached milestone of this season is unlocked")
eq(byName["Reach level 300"].unlocked, nil, "a milestone of another season is not")
eq(byName["Reach level 300"].progress, 300, "level progress, capped at the value")
eq(byName["Reach level 600"].progress, 350, "the character's level is the level stat")
eq(byName["Complete 25 bounty contracts"].progress, 12, "a season stat of the character")
eq(byName["Defeat 5 world bosses"].progress, 5, "capped at the milestone's value")
eq(byName["Reach level 100"].kind, "title", "the reward kind")
eq(byName["Reach level 1000"].value, 1000, "the milestone's value")

-- a character outside the season (never joined): the track with no progress, the account's unlocks still shown
S.rows[202] = false
S.rowAt[202] = now
local other = S.milestonesOf(player(202, 7, 900))
eq(#other, offered, "outside the season: the same rows")
local o = {}
for _, r in ipairs(other) do
	o[r.name] = r
end
eq(o["Reach level 600"].progress, 0, "outside the season: no level progress")
eq(o["Complete 25 bounty contracts"].progress, 0, "outside the season: no stat progress")
eq(o["Reach level 100"].unlocked, true, "the account's unlock is the account's")

-- a migrated character of the season counts as outside it
S.rows[303] = {season = season.id, migrated = now - 10, account = 8}
S.rowAt[303] = nil
S.stats[303] = {bounty = 20}
local migrated = S.milestonesOf(player(303, 8, 500))
local mb
for _, r in ipairs(migrated) do
	if r.name == "Complete 25 bounty contracts" then
		mb = r
	end
end
eq(mb and mb.progress, 0, "a migrated character: no season progress")

-- no season configured: nil (the pass then shows no milestones)
local saved = cfg.seasons
cfg.seasons = {}
eq(S.milestonesOf(player(101, 7, 350)), nil, "no season: nil")
cfg.seasons = saved

print(string.format("season_milestones_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
