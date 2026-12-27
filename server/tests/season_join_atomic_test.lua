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
local namesFail -- the names of the characters cannot be read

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
	elseif q:find("UPDATE `chaos_season_players` SET `migrated_at`", 1, true) then
		if t.row and t.row.migrated_at == 0 then t.row.migrated_at = tonumber(q:match("`migrated_at` = (%d+)")) end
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
	elseif q:find("UPDATE `players` SET `balance` = `balance` + ", 1, true) then
		saved.bank = saved.bank + tonumber(q:match("`balance` %+ (%d+)"))
	elseif q:find("INSERT INTO `chaos_bank`", 1, true) and tonumber(q:match("VALUES %((%d+)")) == GUID then
		t.stars = t.stars + tonumber(q:match("VALUES %(%d+, (%-?%d+)"))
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
		if q:find("COUNT(*) AS `n`", 1, true) and q:find("FROM `chaos_season_players` WHERE `player_id`", 1, true) then
			cur = q:find("= " .. GUID, 1, true) and copy(row) or {}
			cur.n = cur.season and 1 or 0
			return 1
		end
		if q:find("FROM `chaos_bank`", 1, true) then
			cur = {stars = tonumber(q:match("`player_id` = (%d+)")) == GUID and (txn or disk).stars or 10}
			return 1
		end
		return false
	end, false)
end
result = {getNumber = function(_, c) return cur[c] or 0 end, getString = function(_, c) return tostring(cur[c] or "") end, free = function() end}

local player
local sender -- another character in the game
Player = setmetatable({}, {__call = function(_, id) -- nil: not in the game
	if sender and id == sender:getGuid() then return sender end
	return player
end})
Game = {getPlayers = function() return player and {player} or {} end}
function addEvent(fn, ms, ...) timers[#timers + 1] = {fn = fn, arg = (...)} end
local function runTimers()
	for _ = 1, 4 do -- a few rounds: a retry starts another timer
		local list = timers
		timers = {}
		for _, t in ipairs(list) do t.fn(t.arg) end
	end
end

local arriving -- what others try between the engine's read of the character (it is not in the game yet) and its login scripts
local function login()
	live = copy(saved)
	if arriving then arriving() end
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
	function p:setBankBalance(n) live.bank = n end function p:getBankBalance() return live.bank end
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
				if q:find("FROM `players` WHERE `name`", 1, true) then
					if namesFail then return {} end
					n = q:find("'Joiner'", 1, true) and 1 or 0
				end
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

-- offline and not settled, nobody can send it anything: it would go into the season with it, or be emptied by the join. The
-- sender keeps what it has. The same after a restart of the server, and for one whose save was lost (it will be undone)
local others = 0
local function other(group)
	others = others + 1
	local id = 5000 + others -- a new one each time: a notice comes at most every 2 s for the same
	local p = setmetatable({}, {__index = function() return function() return nil end end})
	function p:getGuid() return 9 end function p:getId() return id end function p:getName() return "Sender" end
	function p:getLevel() return 200 end function p:getAccountId() return 9 end
	function p:getGroup() return {getId = function() return group or 1 end, getAccess = function() return false end} end
	function p:sendTextMessage(_, t) msgs[#msgs + 1] = t end
	function p:sendCancelMessage(t) msgs[#msgs + 1] = t end
	function p:save() return true end
	local gold = 5000
	function p:getBankBalance() return gold end function p:setBankBalance(n) gold = n end
	return p
end
local function pendingJoin(mark)
	fresh()
	login()
	ChaosSeason.join(player, false)
	op, plan = 0, nil
	db.query = function(q)
		if q:find("SET `joined_at`", 1, true) or (not mark and q:find("DELETE FROM `chaos_season", 1, true)) then return false end
		return realQuery(q)
	end
	if not mark then player.save = function() return false end end
	ChaosSeason.join(player, true, "hc")
	db.query = realQuery
	eq(player, nil, "pending: out of the game")
	eq(disk.row.joined_at, 0, "pending: not settled")
	eq(saved.storage[Chaos.storage.seasonJoin] ~= nil, mark, "pending: the mark")
end
local CONTAINER = 0xFFFF
Tile = function() return {getItems = function() return {{getId = function() return 2593 end}} end, getHouse = function() end,
	getTopDownItem = function() end} end
-- a letter put into a mailbox: true when it may go, and what the sender is told
local function mail(from, name)
	local letter = setmetatable({}, {__index = function() return function() return nil end end})
	function letter:isTile() return false end function letter:isItem() return true end function letter:getId() return 2597 end
	function letter:getAttribute() return name .. "\nThais" end
	msgs = {}
	local ret = ChaosSeason.onMoveItem(from, letter, 1, {x = CONTAINER, y = 1, z = 0}, {x = 1, y = 1, z = 7})
	return ret == (RETURNVALUE_NOERROR or 0), msgs[#msgs] or ""
end
for _, mark in ipairs({true, false}) do
	for _, restart in ipairs({false, true}) do
		for _, group in ipairs({1, 5}) do
			local what = (mark and "wiped" or "not wiped") .. (restart and ", restart" or "") .. ", from group " .. group
			local S
			pendingJoin(mark)
			if restart then boot() end
			S = ChaosSeason
			sender = other(group)
			-- the real bank script: its window is the only door to the transfer
			local realFind = Chaos.findPlayer
			Chaos.findPlayer = function() return GUID, "Joiner", nil, 8 end
			Chaos.decode = function(b) return b end
			Chaos.bank.starItemId = 1 -- the game has no star item yet: on here, for the stars' door too
			ItemType = function() return {getId = function() return 1 end} end
			dofile("data/scripts/chaos/bank.lua")
			local before = saved.bank
			if restart then -- the row cannot be read either: nobody knows, so nothing goes
				local realStore = db.storeQuery
				db.storeQuery = function() return false end
				registered.ChaosBankExtended.onExtendedOpcode(sender, ChaosOpcodes.bank, {action = "transfer", data = {"gold", "Joiner", 7}})
				eq(saved.bank, before, what .. ", unread: no gold reaches it")
				eq(sender:getBankBalance(), 5000, what .. ", unread: the sender keeps the gold")
				eq(msgs[#msgs]:find("could not be checked", 1, true) ~= nil, true, what .. ", unread: the sender is told")
				eq(S.realmOfGuid(GUID), S.PENDING, what .. ", unread: nobody's realm")
				db.storeQuery = realStore
				S.unread[GUID] = os.time() - 1 -- a second later
			end
			for _, currency in ipairs({"gold", "star"}) do
				registered.ChaosBankExtended.onExtendedOpcode(sender, ChaosOpcodes.bank, {action = "transfer", data = {currency, "Joiner", 7}})
			end
			eq(saved.bank, before, what .. ": no gold reaches it")
			eq(sender:getBankBalance(), 5000, what .. ": the sender keeps the gold")
			eq(disk.stars, 3, what .. ": no stars reach it")
			eq(msgs[#msgs]:find("Nothing was sent", 1, true) ~= nil, true, what .. ": the sender is told")
			eq(S.npcTransferBlocked(sender, GUID), true, what .. ": nor at a bank NPC")
			eq(S.realmOfGuid(GUID) ~= S.realmOf(sender), true, what .. ": not the realm of a standard character (market, Orb Exchange)")
			eq(S.realmOfGuid(GUID) ~= 1, true, what .. ": nor of a season character")
			eq(tostring(S.storeProblem(GUID, {kind = "outfit", name = "x"}, true, "Joiner")):find("Nothing was sent", 1, true) ~= nil, true, what .. ": no gift")
			if group == 1 then
				local went, told = mail(sender, "Joiner")
				eq(went, false, what .. ": no mail")
				eq(told:find("after its next login", 1, true) ~= nil, true, what .. ": no mail, and the sender is told")
			end
			sender = nil
			-- and its next login settles it, with nothing of the others
			S.unread[GUID] = nil
			arriving = function()
				sender = other(group)
				registered.ChaosBankExtended.onExtendedOpcode(sender, ChaosOpcodes.bank, {action = "transfer", data = {"gold", "Joiner", 7}})
				eq(sender:getBankBalance(), 5000, what .. ": nor between the read of the login and its scripts")
				sender = nil
			end
			eq(login(), true, what .. ": in again")
			arriving = nil
			Chaos.findPlayer = realFind
			eq(whole(what), mark and "joined" or "out", what)
			eq(S.realmOfGuid(GUID), mark and 1 or 0, what .. ": settled, its own realm")
			player = nil
			eq(S.joinPending(GUID), false, what .. ": settled, offline again: not pending")
			eq(S.realmOfGuid(GUID), mark and 1 or 0, what .. ": settled, offline again")
		end
	end
end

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

-- the season ends while a join is pending: still nothing reaches it, and its next login makes a standard character of it: whole,
-- with the kit and nothing of before when it was wiped (as one that joined just before the end), else with all it had
for _, mark in ipairs({true, false}) do
	for _, restart in ipairs({false, true}) do
		local what = "the season ended, " .. (mark and "wiped" or "not wiped") .. (restart and ", restart" or "")
		pendingJoin(mark)
		if restart then boot() end
		local S = ChaosSeason
		S.ov = {[1] = {start = os.time() - 7200, finish = os.time() - 60}}
		S.migrateAll("season ended")
		local realFind = Chaos.findPlayer
		Chaos.findPlayer = function(name) if name == "Joiner" then return GUID, "Joiner" end end
		sender = other()
		eq(S.current(), nil, what .. ": no season runs")
		local went, told = mail(sender, "Joiner")
		eq(went, false, what .. ": no mail")
		eq(told:find("after its next login", 1, true) ~= nil, true, what .. ": and the sender is told")
		eq(S.transferBlocked(sender, GUID), true, what .. ": no gold")
		for day = 1, 2 do
			local when = what .. ", login " .. day
			eq(login(), true, when .. ": in")
			runTimers()
			eq(S.realmOf(player), 0, when .. ": a standard character")
			eq(S.modesOf(player).hc, false, when .. ": no Hardcore")
			eq(saved.storage[Chaos.storage.seasonJoin], mark and day == 1 and 1 or nil, when .. ": the mark")
			eq(live.items, mark and "kit" or "old", when .. ": its items")
			eq(live.bank, mark and 0 or 900, when .. ": its bank balance")
			eq(disk.stash, mark and 0 or 50, when .. ": its stash")
			eq(disk.stars, mark and 0 or 3, when .. ": its stars")
			if mark then
				eq(disk.row.joined_at > 0 and disk.row.migrated_at > 0, true, when .. ": joined and over")
			else
				eq(disk.row, nil, when .. ": no row left")
				eq(disk.hc, nil, when .. ": no mode left")
			end
			player:save()
			player = nil
		end
		sender = other()
		eq(mail(sender, "Joiner"), true, what .. ": settled, mail goes to it")
		eq(S.transferBlocked(sender, GUID), false, what .. ": and gold")
		-- a name that is not known: the engine answers as always; one that could not be looked up: nothing goes
		sender = other()
		went, told = mail(sender, "Nobody")
		eq(went, true, what .. ": a name nobody has is left to the engine")
		eq(told, "", what .. ": without a message of ours")
		Chaos.findPlayer = function() return nil end
		for _, fails in ipairs({true, false}) do -- all reads fail; only the first did
			namesFail = fails
			sender = other()
			went, told = mail(sender, "Joiner")
			eq(went, false, what .. ": the name could not be read: no mail")
			eq(told:find("could not be checked", 1, true) ~= nil, true, what .. ": the name could not be read: the sender is told")
		end
		namesFail = nil
		Chaos.findPlayer = realFind
		sender = nil
	end
end

print = realPrint
print("season_join_atomic_test: " .. checks .. " checks OK")
