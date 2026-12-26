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
local seasonRow, request, market, broken, purchases, gifts = {}, {}, {}, {}, {}, {}
local START = dofile("data/scripts/chaos/start_stats.lua").startLevel
local cur
db = {escapeString = function(s) return "'" .. tostring(s) .. "'" end, asyncQuery = function() return true end}
function db.query(q)
	local g, a, s, j = q:match("INSERT INTO `chaos_season_players` .-VALUES %((%d+), (%d+), (%d+), (%d+)")
	if g then seasonRow[tonumber(g)] = {season = tonumber(s), account_id = tonumber(a), joined_at = tonumber(j), migrated_at = 0} end
	-- a join starts with joined_at = 0 and counts once it is set (O1186; its failures: season_join_atomic_test.lua)
	local at, of = q:match("UPDATE `chaos_season_players` SET `joined_at` = (%d+) WHERE `player_id` = (%d+)")
	if at then seasonRow[tonumber(of)].joined_at = tonumber(at) end
	local d = q:match("DELETE FROM `chaos_season_requests` WHERE `player_id` = (%d+)")
	if d then request[tonumber(d)] = nil end
	return true
end
function db.storeQuery(q)
	local g = q:match("FROM `chaos_season_players` WHERE `player_id` = (%d+)")
	if g then
		cur = seasonRow[tonumber(g)] or {}
		cur.n = seasonRow[tonumber(g)] and 1 or 0
		return 1
	end
	return false
end
result = {getNumber = function(_, c) return cur[c] or 0 end, getString = function(_, c) return tostring(cur[c] or "") end, free = function() end}
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
local sends, timers = {}, {}
function Chaos.send(p, op, action, data) sends[#sends + 1] = {action = action, data = data} end
-- the purchase log: what a character bought itself, plus the gifts to it when the query asks for them
local function sold(guid, q)
	local out = {}
	for _, r in ipairs(purchases[guid] or {}) do out[#out + 1] = r end
	if q:find("`gift_player` = " .. guid, 1, true) then
		for _, r in ipairs(gifts[guid] or {}) do out[#out + 1] = r end
	end
	return out
end
function Chaos.select(q)
	local bought = q:match("^SELECT `offer_key`, `title` FROM `chaos_shop_purchases` WHERE .-`player_id` = (%d+)")
	if bought then return sold(tonumber(bought), q) end
	local g = q:match("FROM `chaos_season_requests` WHERE `player_id` = (%d+)")
	if g and request[tonumber(g)] then return {request[tonumber(g)]} end
	local t = q:match("^SELECT COUNT%(%*%) AS `n` FROM `([%w_]+)`") -- COUNT always gives one row, unless the query fails
	if t then
		if broken[t] then return {} end
		local guid = tonumber(q:match("_?id` = (%d+)"))
		if t == "chaos_season_players" then
			local row = seasonRow[guid]
			return {{n = row and (row.joined_at == 0 or not q:find("`joined_at` = 0", 1, true)) and 1 or 0}}
		end
		if t == "chaos_shop_purchases" then return {{n = #sold(tonumber(q:match("`player_id` = (%d+)")), q)}} end
		return {{n = market[t] and market[t][1] == guid and market[t][2] or 0}} -- {[table] = {guid, rows}}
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
	function p:getDepotChest() return nil end
	local storage = {}
	function p:getStorageValue(k) return storage[k] or -1 end function p:setStorageValue(k, v) storage[k] = v end
	function p:save() return true end
	function p:hasOutfit() return true end function p:hasMount() return true end
	players[#players + 1] = p return p
end
Chaos.marketConfig = dofile("data/scripts/chaos/market_config.lua")
Chaos.orbExchangeConfig = dofile("data/scripts/chaos/orbexchange_config.lua")
ChaosStash = {}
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
	local want = t:find("deliveries", 1, true) and "still has a delivery" or "Cancel your market offers"
	eq(e.msgs[#e.msgs]:find(want, 1, true) ~= nil, true, t .. ": the refusal names what is there")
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

-- a check whose query fails refuses the join for now, never reads as "nothing there"
local f = make(6, "Database Down")
local TABLES = {"chaos_market_offers", "chaos_market_orders", "chaos_market_deliveries", "chaos_orbx_orders", "chaos_orbx_deliveries",
	"chaos_stash_items", "chaos_season_players", "chaos_shop_purchases"}
for _, t in ipairs(TABLES) do
	broken[t] = true
	S.join(f, false) S.join(f, true)
	eq(S.realmOf(f), 0, t .. " cannot be read: refused")
	eq(f.msgs[#f.msgs]:find("could not be checked right now", 1, true) ~= nil, true, t .. ": a message of its own")
	request[6] = {season = 1, mode = "standard"}
	eq(S.applyRequest(f), false, t .. ": the choice of the creation waits")
	eq(type(request[6]), "table", t .. ": and is kept")
	eq(f.msgs[#f.msgs]:find("Log in again to retry", 1, true) ~= nil, true, t .. ": the player is told")
	broken[t] = nil
end
eq(S.applyRequest(f), true, "the next login joins")
eq(S.realmOf(f), 1, "in the season")
eq(request[6], nil, "and uses the choice up")
-- a waiting choice is settled by a join in the window
local g = make(7, "Waiting Choice")
request[7] = {season = 1, mode = "standard"}
S.join(g, false) S.join(g, true)
eq(S.realmOf(g), 1, "joined in the window")
eq(request[7], nil, "no choice left for the next login")
-- O1185: what the store sold to this character, and what it trained
ChaosShopConfig = dofile("data/scripts/chaos/shop_config.lua")
local h = make(8, "Store Buyer")
purchases[8] = {{offer_key = "pack:essentials", title = "Essentials Pack"}} -- a bundle: the real catalog names its parts
S.join(h, false) S.join(h, true)
eq(S.realmOf(h), 0, "a pack with a pouch: refused")
eq(h.msgs[#h.msgs]:find("Essentials Pack", 1, true) ~= nil, true, "the refusal names the purchase")
purchases[8] = {{offer_key = "pack:style", title = "Style Pack"}}
S.join(h, false) S.join(h, true)
eq(S.realmOf(h), 1, "a pack of looks: joins")
local i = make(9, "Trained Warrior")
function i:getSkillLevel(skill) return skill == 3 and 75 or 10 end
function i:getBaseMagicLevel() return 2 end
function i:getVocation() return {getId = function() return 4 end} end
S.join(i, false) S.join(i, true)
eq(S.realmOf(i), 0, "a trained axe skill: refused")
eq(i.msgs[#i.msgs]:find("75", 1, true) ~= nil, true, "the refusal names the skill")
function i:getSkillLevel() return 10 end
function i:getBaseMagicLevel() return 20 end
S.join(i, false) S.join(i, true)
eq(S.realmOf(i), 0, "a Warrior with trained magic: refused")
function i:getVocation() return {getId = function() return 5 end} end
S.join(i, false) S.join(i, true)
eq(S.realmOf(i), 1, "the same magic level on a Mystic line: joins")
-- the choice made at the creation follows the same rule
local j = make(10, "Website Buyer")
purchases[10] = {{offer_key = "unlock:autoSeller", title = "Auto Seller"}}
request[10] = {season = 1, mode = "standard"}
eq(S.applyRequest(j), false, "a purchase refuses the choice of the creation")
eq(S.realmOf(j), 0, "and nothing is joined")
eq(j.msgs[#j.msgs]:find("Auto Seller", 1, true) ~= nil, true, "told why")
-- an empty bag or pouch in the inbox or a depot is an item too
local k = make(11, "Empty Bags")
local bag = {isContainer = function() return true end}
function k:getInbox() return {getItems = function() return {bag} end} end
S.join(k, false) S.join(k, true)
eq(S.realmOf(k), 0, "an empty container in the inbox: refused")
eq(k.msgs[#k.msgs]:find("Empty your depot", 1, true) ~= nil, true, "told to empty it")
-- a gift anyone can send must not lock a character out; the same thing bought by itself does
local m = make(12, "Gifted")
gifts[12] = {{offer_key = "item:7618x100", title = "100 Great Mana Potions"}}
S.join(m, false) S.join(m, true)
eq(S.realmOf(m), 1, "a gift from another account does not refuse")
local n = make(13, "Potion Buyer")
purchases[13] = {{offer_key = "item:7618x100", title = "100 Great Mana Potions"}}
S.join(n, false) S.join(n, true)
eq(S.realmOf(n), 0, "its own purchase does")
print = realPrint
print("season_join_journey_test: " .. checks .. " checks OK")
