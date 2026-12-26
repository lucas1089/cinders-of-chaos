-- Run from the server/ folder: luajit tests/season_join_atomic_test.lua (and lua5.3; CI runs both)
-- O1186: joining a season wipes the character. Whatever fails or wherever the server dies, the character ends either joined
-- (wiped, one kit) or not joined with everything it had. Real season.lua and season_modes.lua on a small database with
-- transactions and a character whose save is apart from it, as in the engine. Every database call and every save of a join is,
-- one at a time: refused, answered as failed although it was done, the last thing before the server dies, or never reached; and
-- the database stops answering from each of them on. A wiped character that has not joined is never in the game.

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

local GUID = 7
local function copy(t)
	if type(t) ~= "table" then return t end
	local c = {}
	for k, v in pairs(t) do c[k] = copy(v) end
	return c
end

local disk, txn, live, saved -- the committed tables, the open transaction, the character in memory and as last saved
local op, plan, dead -- calls since the confirmation, {at, how}, the server is gone
local registered, timers, msgs

-- one call to the database or one save: do it, or what the plan says
local function call(fn, failed)
	if dead then error("the server is gone") end
	op = op + 1
	local how = plan and (plan.at == op or plan.on and op > plan.at) and plan.how
	if how == "refused" then
		if plan.on then txn = nil end -- the connection is lost, and its open transaction with it
		return failed
	end
	if how == "before" then dead = true error("the server is gone") end
	local res = fn()
	if how == "after" then dead = true error("the server is gone") end
	if how == "unheard" then return failed end
	return res
end

local function write(q)
	local t = txn or disk
	local s, j = q:match("INSERT INTO `chaos_season_players` .-VALUES %(%d+, %d+, (%d+), (%d+), 0%)")
	if s then
		if t.row then return false end -- PRIMARY KEY
		t.row = {season = tonumber(s), joined_at = tonumber(j), migrated_at = 0, account_id = 1}
	elseif q:find("UPDATE `chaos_season_players` SET `joined_at`", 1, true) then
		if t.row and t.row.joined_at == 0 then t.row.joined_at = tonumber(q:match("`joined_at` = (%d+)")) end
	elseif q:find("DELETE FROM `chaos_season_players`", 1, true) then
		if t.row and t.row.joined_at == 0 then t.row = nil end
	elseif q:find("REPLACE INTO `chaos_season_modes`", 1, true) then
		t.hc = tonumber(q:match("VALUES %(%d+, %d+, %d+, (%d+)"))
	elseif q:find("DELETE FROM `chaos_season_modes`", 1, true) then
		t.hc = nil
	elseif q:find("DELETE FROM `chaos_season_requests`", 1, true) then
		t.request = nil
	elseif q:find("DELETE FROM `chaos_stash`", 1, true) then
		t.stash = 0
	elseif q:find("UPDATE `chaos_bank` SET `stars` = 0", 1, true) then
		t.stars = 0
	end
	return true
end

json = {encode = function(t) return t end}
SKILL_LEVEL = 8
db = {escapeString = function(s) return "'" .. tostring(s) .. "'" end, asyncQuery = function() return true end}
function db.query(q)
	return call(function()
		if q == "START TRANSACTION" then txn = copy(disk) return true end
		if q == "COMMIT" then disk, txn = txn or disk, nil return true end
		if q == "ROLLBACK" then txn = nil return true end
		return write(q)
	end, false)
end
local cur
function db.storeQuery(q)
	return call(function()
		local row = (txn or disk).row
		if q:find("FROM `chaos_season_players` WHERE `player_id`", 1, true) and row
				and (row.joined_at > 0 or not q:find("`joined_at` > 0", 1, true)) then
			cur = row
			return 1
		end
		return false
	end, false)
end
result = {getNumber = function(_, c) return cur[c] or 0 end, getString = function(_, c) return tostring(cur[c] or "") end, free = function() end}

local player
Player = setmetatable({}, {__call = function() return player end}) -- nil: not in the game
Game = {getPlayers = function() return player and {player} or {} end}
function addEvent(fn, ms, ...) timers[#timers + 1] = {fn = fn, arg = (...)} end
local function runTimers()
	for _ = 1, 4 do -- a few rounds: a retry starts another timer
		local list = timers
		timers = {}
		for _, t in ipairs(list) do t.fn(t.arg) end
	end
end

local function login()
	live = copy(saved)
	local p = setmetatable({}, {__index = function() return function() return nil end end})
	player = p
	function p:getGuid() return GUID end function p:getId() return 1000 + GUID end function p:getName() return "Joiner" end
	function p:getLevel() return 8 end function p:getAccountId() return 1 end function p:getSex() return 1 end
	function p:getGroup() return {getId = function() return 1 end, getAccess = function() return false end} end
	function p:getPosition() return {sendMagicEffect = function() end} end
	function p:sendTextMessage(_, t) msgs[#msgs + 1] = t end
	function p:getSlotItem(slot)
		if slot == 3 and live.items then return {remove = function() live.items = nil end} end
	end
	function p:setBankBalance(n) live.bank = n end
	function p:getStorageValue(k) return live.storage[k] or -1 end
	function p:setStorageValue(k, v) live.storage[k] = v ~= -1 and v or nil end
	function p:save() return call(function() saved = copy(live) return true end, false) end
	function p:remove() pcall(p.save, p) player = nil end -- the engine saves a character that leaves
	for _, name in ipairs({"ChaosSeasonLogin", "ChaosSeasonModesLogin"}) do
		if registered[name] and registered[name].onLogin(p) == false then
			p:remove()
			return false
		end
	end
	return true
end

-- whoever is in the game is whole: a standard character with everything it had, or a season character with its kit
local function inGame(what)
	if not player then return end
	if ChaosSeason.realmOf(player) == 1 then
		eq(live.items, "kit", what .. ": in the game as a season character, with the kit only")
		eq(live.bank, 0, what .. ": in the game as a season character, no bank balance")
	else
		eq(live.items, "old", what .. ": in the game as a standard character, with its items")
		eq(live.bank, 900, what .. ": in the game as a standard character, with its bank balance")
	end
end

-- the server starts: every script again, nothing in memory
local function boot()
	registered, timers, txn, dead = {}, {}, nil, false
	local function event(name)
		local e = setmetatable({}, {__index = function() return function() end end})
		if name then registered[name] = e end
		return e
	end
	EventCallback = setmetatable({}, {__index = function() return function() end end, __newindex = function() end})
	GlobalEvent, CreatureEvent, TalkAction = event, event, event
	Chaos, ChaosSeason, ChaosSeasonModes = nil, nil, nil
	dofile("data/scripts/chaos/chaos_constants.lua")
	dofile("data/scripts/chaos/i18n_core.lua")
	function Chaos.send() end
	function Chaos.select(q)
		return call(function()
			local t = txn or disk
			if q:find("COUNT(*)", 1, true) then
				local n = 0
				if q:find("FROM `chaos_season_players`", 1, true) and t.row then
					if q:find("`joined_at` = 0", 1, true) then n = t.row.joined_at == 0 and 1 or 0
					elseif q:find("`joined_at` > 0", 1, true) then n = t.row.joined_at > 0 and 1 or 0
					else n = 1 end
				end
				return {{n = n}}
			elseif q:find("FROM `chaos_season_requests`", 1, true) and t.request then
				return {copy(t.request)}
			elseif q:find("FROM `chaos_season_modes` WHERE `season`", 1, true) and t.hc then
				return {{player_id = GUID, ssf = 0, hc = t.hc, fallen_at = 0, fallen_level = 0, fallen_cause = ""}}
			elseif q:find("SELECT `player_id` FROM `chaos_season_players`", 1, true) and t.row
					and (t.row.joined_at > 0 or not q:find("`joined_at` > 0", 1, true)) then
				return {{player_id = GUID}}
			end
			return {}
		end, {})
	end
	-- as newplayer.lua: the kit is a storage and an item of the character, saved with it
	ChaosNewPlayer = {getS = function() return live.storage.kit or -1 end,
		giveKit = function() live.items, live.storage.kit = (live.items or "") .. "kit", 1 return true end}
	dofile("data/scripts/chaos/season.lua")
	dofile("data/scripts/chaos/season_modes.lua")
	ChaosSeason.ov = {[1] = {start = os.time() - 3600, finish = os.time() + 80 * 86400}}
	ChaosSeason.loadMembers()
	ChaosSeason.modesLoad()
end

local function fresh(request)
	op, plan, msgs = 0, nil, {}
	disk = {stash = 50, stars = 3, request = request and {season = 1, mode = "hc"} or nil}
	saved = {items = "old", bank = 900, storage = {kit = 1}}
	boot()
end

-- what holds whenever the character is at rest: all of one or all of the other
local function whole(what)
	local S = ChaosSeason
	if disk.row and disk.row.joined_at > 0 then
		eq(live.items, "kit", what .. ": joined, one kit and nothing else carried")
		eq(saved.items, "kit", what .. ": joined, and so it is saved")
		eq(live.bank, 0, what .. ": joined, no bank balance")
		eq(disk.stash, 0, what .. ": joined, no stash")
		eq(disk.stars, 0, what .. ": joined, no stars")
		eq(disk.hc, 1, what .. ": joined, with the mode it chose")
		eq(disk.request, nil, what .. ": joined, no choice left")
		eq(S.realmOf(player), 1, what .. ": joined, a season character")
		eq(S.modesOf(player).hc, true, what .. ": joined, Hardcore")
		return "joined"
	end
	eq(disk.row, nil, what .. ": not joined, no row left")
	eq(disk.hc, nil, what .. ": not joined, no mode left")
	eq(live.items, "old", what .. ": not joined, its items")
	eq(saved.items, "old", what .. ": not joined, its items saved")
	eq(live.bank, 900, what .. ": not joined, its bank balance")
	eq(disk.stash, 50, what .. ": not joined, its stash")
	eq(disk.stars, 3, what .. ": not joined, its stars")
	eq(S.realmOf(player), 0, what .. ": not joined, a standard character")
	return "out"
end

local function confirm()
	ChaosSeason.join(player, false)
	op, plan = 0, nil
	return ChaosSeason.join(player, true, "hc")
end

-- nothing fails
fresh()
login()
eq(confirm(), true, "a join")
eq(whole("a join"), "joined", "a join")
local CALLS = op
eq(CALLS > 5, true, "the calls of a join are counted")
eq(ChaosSeason.join(player, false), false, "asked again")
eq(ChaosSeason.join(player, true, "hc"), false, "confirmed again")
eq(whole("confirmed twice"), "joined", "confirmed twice")
boot() login() runTimers()
eq(whole("the next day"), "joined", "the next day")

-- the row cannot be written
fresh()
login()
local realQuery = db.query
db.query = function(q) if q:find("INSERT INTO `chaos_season_players`", 1, true) then return false end return realQuery(q) end
eq(confirm(), false, "the row is refused")
eq(whole("the row is refused"), "out", "the row is refused")
eq(msgs[#msgs]:find("nothing was removed", 1, true) ~= nil, true, "the player is told")
db.query = realQuery
runTimers()
eq(confirm(), true, "and joins later")
eq(whole("joined later"), "joined", "joined later")

local seen = {}
for at = 1, CALLS do
	for _, how in ipairs({"refused", "unheard"}) do
		local what = "call " .. at .. " " .. how
		fresh()
		login()
		ChaosSeason.join(player, false)
		op, plan = 0, {at = at, how = how}
		ChaosSeason.join(player, true, "hc")
		inGame(what)
		runTimers()
		inGame(what .. ", later")
		if not player then
			seen.taken = true
			eq(login(), true, what .. ": in again")
		end
		local how1 = whole(what)
		seen[how .. how1] = true
		if how1 == "out" then -- again
			confirm()
			eq(whole(what .. ", again"), "joined", what .. ", again")
		end
	end
	do -- the database is gone from here on, and comes back
		local what = "no database from call " .. at
		fresh()
		login()
		ChaosSeason.join(player, false)
		op, plan = 0, {at = at, how = "refused", on = true}
		ChaosSeason.join(player, true, "hc")
		inGame(what)
		for _ = 1, 2 do
			if player then runTimers() else login() end
			if not player then seen.refusedlogin = true end
			inGame(what .. ", still none")
		end
		plan = nil
		if not player then eq(login(), true, what .. ": in again") end
		runTimers()
		whole(what .. ", back")
	end
	for _, how in ipairs({"before", "after"}) do
		local what = "the server dies " .. how .. " call " .. at
		fresh()
		login()
		ChaosSeason.join(player, false)
		op, plan = 0, {at = at, how = how}
		pcall(ChaosSeason.join, player, true, "hc")
		eq(dead, true, what .. ": it died")
		plan = nil
		boot() login() runTimers()
		local how1 = whole(what)
		seen[how .. how1] = true
		if how1 == "out" then
			confirm()
			eq(whole(what .. ", again"), "joined", what .. ", again")
		end
		boot() login() runTimers()
		eq(whole(what .. ", another login"), "joined", what .. ", another login")
	end
end
for _, k in ipairs({"refusedout", "refusedjoined", "unheardout", "unheardjoined", "beforeout", "beforejoined", "afterout", "afterjoined", "taken"}) do
	eq(seen[k], true, "both ends are reached: " .. k)
end

-- the choice made at the creation: the same steps at the first login; one that was interrupted is done at the next
fresh(true)
login()
op = 0
runTimers()
eq(whole("the choice of the creation"), "joined", "the choice of the creation")
local LOGIN = op
for at = 1, LOGIN do
	for _, how in ipairs({"refused", "unheard", "before", "after"}) do
		local what = "the choice of the creation, call " .. at .. " " .. how
		fresh(true)
		login()
		op, plan = 0, {at = at, how = how}
		pcall(runTimers)
		plan = nil
		if dead then boot() login() end
		inGame(what)
		if not player then login() end
		runTimers()
		whole(what)
		boot() login() runTimers()
		eq(whole(what .. ", the next login"), "joined", what .. ", the next login")
	end
end

-- the character was saved, step 3 was not: it does not come in before the database answers
fresh()
login()
ChaosSeason.join(player, false)
db.query = function(q) if q:find("SET `joined_at`", 1, true) then return false end return realQuery(q) end
eq(ChaosSeason.join(player, true, "hc"), false, "step 3 fails")
eq(player, nil, "step 3 fails: out of the game")
eq(saved.items, "kit", "step 3 fails: it was saved")
eq(login(), false, "step 3 still fails: the login is refused")
eq(msgs[#msgs]:find("Log in again", 1, true) ~= nil, true, "and it is told why")
db.query = realQuery
eq(login(), true, "the database answers: in")
eq(whole("step 3 at the login"), "joined", "step 3 at the login")

-- the season ends before an interrupted join is settled: nothing is taken for it
fresh()
login()
ChaosSeason.join(player, false)
op, plan = 0, nil
player.save = function() dead = true error("the server is gone") end
pcall(ChaosSeason.join, player, true, "hc")
eq(disk.row and disk.row.joined_at, 0, "a join that was only started")
boot()
ChaosSeason.ov = {[1] = {start = os.time() - 7200, finish = os.time() - 60}}
ChaosSeason.migrateAll("season ended")
eq(disk.row.migrated_at, 0, "a started join does not end as a veteran")
login() runTimers()
eq(whole("the season ended"), "out", "the season ended")

print = realPrint
print("season_join_atomic_test: " .. checks .. " checks OK")
