-- Run from the server/ folder: luajit tests/season_join_journey_test.lua (and lua5.3; CI runs both)
-- O1168: the Seasonal Journey counts from the moment a character joins the season, in the window or by the choice of its creation,
-- not from the next login. O1181: new characters start at the start level (start_stats.lua), so every join here is one of a
-- character at that level; one past the limit, or with something in the market, is refused. Real season.lua and
-- season_journey.lua on a mocked engine.

local checks = 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		error(what .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local realPrint = print
print = function() end
dofile("data/scripts/chaos/timezone_core.lua")
local registered = {}
local function eventMock(name)
	local e = setmetatable({}, {__index = function() return function() end end})
	e.register = function() if name then registered[name] = e end end
	return e
end
EventCallback = setmetatable({}, {__index = function() return function() end end, __newindex = function() end})
GlobalEvent, CreatureEvent, TalkAction = eventMock, eventMock, eventMock
SKILL_LEVEL = 8
json = {encode = function(t) return t end}
-- one fake table store: chaos_season_players and chaos_season_requests
local seasonRow, request, market = {}, {}, {}
local START = dofile("data/scripts/chaos/start_stats.lua").startLevel
local cur
db = {escapeString = function(s) return "'" .. tostring(s) .. "'" end, asyncQuery = function() return true end}
function db.query(q)
	local g, a, s, j = q:match("INSERT INTO `chaos_season_players` .-VALUES %((%d+), (%d+), (%d+), (%d+)")
	if g then seasonRow[tonumber(g)] = {season = tonumber(s), account_id = tonumber(a), migrated_at = 0} end
	local d = q:match("DELETE FROM `chaos_season_requests` WHERE `player_id` = (%d+)")
	if d then request[tonumber(d)] = nil end
	return true
end
function db.storeQuery(q)
	local g = q:match("FROM `chaos_season_players` WHERE `player_id` = (%d+)")
	if g and seasonRow[tonumber(g)] then cur = seasonRow[tonumber(g)] return 1 end
	return false
end
result = {getNumber = function(_, c) return cur[c] or 0 end, getString = function(_, c) return tostring(cur[c] or "") end, free = function() end}
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
local sends, timers = {}, {}
function Chaos.send(p, op, action, data) sends[#sends + 1] = {action = action, data = data} end
function Chaos.select(q)
	local g = q:match("FROM `chaos_season_requests` WHERE `player_id` = (%d+)")
	if g and request[tonumber(g)] then return {request[tonumber(g)]} end
	for t, m in pairs(market) do -- {[table] = {guid, rows}}
		if q:find("`" .. t .. "`", 1, true) and q:find("= " .. m[1] .. " ", 1, true) then return {{n = m[2]}} end
	end
	return {}
end
function addEvent(fn, ms, ...) timers[#timers + 1] = {ms = ms, fn = fn, args = {...}} end
local function runTimers()
	table.sort(timers, function(a, b) return a.ms < b.ms end)
	local list = timers timers = {}
	for _, t in ipairs(list) do t.fn(t.args[1]) end
end
function ItemType(id) return {getClientId = function() return id end, isPickupable = function() return true end} end
local players = {}
Game = {getPlayers = function() return players end}
Player = setmetatable({}, {__call = function(_, x) for _, p in ipairs(players) do if p:getId() == x or p:getName() == x or p:getGuid() == x then return p end end end})
local function make(guid, name)
	local p = setmetatable({msgs = {}, level = START}, {__index = function() return function() return nil end end})
	function p:getGuid() return guid end function p:getId() return 1000 + guid end function p:getName() return name end
	function p:getLevel() return self.level end function p:getAccountId() return 50 + guid end function p:getSex() return 1 end
	function p:getGroup() return {getId = function() return 1 end, getAccess = function() return false end} end
	function p:getPosition() return {sendMagicEffect = function() end} end
	function p:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
	function p:getDepotChest() return nil end function p:getStorageValue() return -1 end
	function p:hasOutfit() return true end function p:hasMount() return true end
	players[#players + 1] = p return p
end
Chaos.marketConfig = dofile("data/scripts/chaos/market_config.lua")
Chaos.orbExchangeConfig = dofile("data/scripts/chaos/orbexchange_config.lua")
ChaosAchievements = {stats = {}, progress = function() end, set = function() end}
ChaosFactions = {gain = function() return {gained = 300, rankAfter = 4} end}
ChaosCommunity = {contribute = function(_, _, n) return n end}
dofile("data/scripts/chaos/season.lua")
dofile("data/scripts/chaos/season_journey.lua")
local S, J = ChaosSeason, ChaosSeasonJourney
S.ov[1] = {start = os.time() - 3600, finish = os.time() + 80 * 86400} -- /season start
J.installHooks()
Chaos.decode = function() return {action = "journey"} end

local a = make(1, "Window Joiner")
registered.ChaosSeasonLogin.onLogin(a) registered.ChaosSeasonJourneyLogin.onLogin(a) runTimers()
eq(J.st[1] or nil, nil, "no journey before the season")
S.join(a, false) S.join(a, true)
runTimers()
eq(S.realmOf(a), 1, "joined in the window")
eq(type(J.st[1]), "table", "the Journey starts with the join")

local b = make(2, "Website Joiner")
request[2] = {season = 1, mode = "standard"}
registered.ChaosSeasonLogin.onLogin(b) registered.ChaosSeasonJourneyLogin.onLogin(b) runTimers()
eq(S.realmOf(b), 1, "the season chosen at the character creation")
eq(type(J.st[2]), "table", "its Journey starts at the first login")

-- O1181: the limit
local MAX = Chaos.seasonConfig.join.maxLevel
local c = make(3, "At The Limit")
c.level = MAX
S.join(c, false) S.join(c, true)
eq(S.realmOf(c), 1, "the highest level that may join, in the window")
local d = make(4, "Too Late")
d.level = MAX + 1
S.join(d, false) S.join(d, true)
eq(S.realmOf(d), 0, "one level past the limit is refused in the window")
eq(d.msgs[#d.msgs]:find("level " .. MAX .. " or lower", 1, true) ~= nil, true, "the refusal names the limit")
request[4] = {season = 1, mode = "standard"}
eq(S.applyRequest(d), false, "and by the choice of its creation")
eq(request[4], nil, "the choice is used up")

-- O1181: the market opens at the start level. What waits there would come to the character after the join wiped the rest
local e = make(5, "Market Hoarder")
for _, t in ipairs({"chaos_market_offers", "chaos_market_orders", "chaos_market_deliveries", "chaos_orbx_orders", "chaos_orbx_deliveries"}) do
	market[t] = {5, 1}
	S.join(e, false) S.join(e, true)
	eq(S.realmOf(e), 0, t .. ": refused")
	eq(e.msgs[#e.msgs]:find("market", 1, true) ~= nil, true, t .. ": the refusal names the market")
	market[t] = nil
end
-- listed between the question and the confirmation
S.join(e, false)
market.chaos_market_offers = {5, 1}
S.join(e, true)
eq(S.realmOf(e), 0, "an offer made before the confirmation: refused")
market.chaos_market_offers = nil
S.join(e, false) S.join(e, true)
eq(S.realmOf(e), 1, "nothing in the market: joins")
print = realPrint
print("season_join_journey_test: " .. checks .. " checks OK")
