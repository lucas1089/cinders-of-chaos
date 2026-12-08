-- Run from the server/ folder: luajit tests/marriage_test.lua (or lua5.3; CI runs both)
-- Marriage (O935, marriage_core.lua, data/lib/chaos_marriage.lua, marriage.lua): the core rules (status and spouse,
-- dates, rows deleted when empty, one row per character, a deleted spouse frees the partner, the same-account refusal,
-- the look keys), then the globals the base priest script Lynda.lua calls, driven the way its dialogue calls them
-- (propose, remove, propose and accept, celebration, divorce with its fee), on a mocked database; then marriage.lua's
-- Look line and login notice on a mocked engine. No base text is used.

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/marriage_config.lua")
dofile("data/scripts/chaos/marriage_core.lua")
local M = ChaosMarriageCore

eq(Chaos.tables.marriage, "chaos_marriage", "table name in chaos_constants.lua")
eq(cfg.table, Chaos.tables.marriage, "config table")
check(cfg.divorceFee >= 0 and cfg.weddingRing == 2121 and cfg.engravedRing == 10502, "config numbers")
local sqlf = io.open("sql/chaos_marriage.sql")
local sql = sqlf and sqlf:read("*a") or ""
if sqlf then sqlf:close() end
check(sql:find("CREATE TABLE IF NOT EXISTS `chaos_marriage`", 1, true) ~= nil, "sql file")
check(select(2, sql:gsub("ON DELETE CASCADE", "")) == 2, "both character columns cascade (a deleted character frees its partner)")

-- ------------------------------------------------------------------ a store on a table
local clock = 1000
local function memStore(players)
	local s = {rows = {}, players = players, writes = 0}
	s.load = function(g)
		local r = s.rows[g]
		if not r then return nil end
		local c = {}
		for k, v in pairs(r) do c[k] = v end
		return c
	end
	s.save = function(g, r)
		s.writes = s.writes + 1
		local c = {}
		for k, v in pairs(r) do c[k] = v end
		s.rows[g] = c
	end
	s.delete = function(g) s.rows[g] = nil end
	s.exists = function(g) return s.players[g] ~= nil end
	s.now = function() return clock end
	return s
end

local players = {[1] = {name = "Aldric", account = 10}, [2] = {name = "Brina", account = 20},
	[3] = {name = "Cael", account = 30}, [4] = {name = "Dara", account = 10}}
local st = memStore(players)
local book = M.newBook(st)

eq(M.status(book, 1), M.NONE, "no row: status 0")
eq(M.spouse(book, 1), -1, "no row: spouse -1")
eq(M.status(book, nil), 0, "nil guid")
eq(M.spouse(book, "x"), -1, "bad guid")
check(M.NONE == 0 and M.PROPOSED == 1 and M.PROPACCEPT == 2 and M.MARRIED == 3, "status values")
check(not M.setStatus(book, 1, 4) and not M.setStatus(book, 1, -1) and not M.setStatus(book, 0, 1)
	and not M.setStatus(book, 1, 1.5), "bad status or id refused")
check(not M.setSpouse(book, 1, 1), "never one's own spouse")
eq(st.rows[1], nil, "refusals write nothing")

-- a proposal (the script: status first, then the spouse)
check(M.setStatus(book, 1, M.PROPOSED), "propose status")
check(M.setSpouse(book, 1, 2), "propose spouse")
eq(M.status(book, 1), M.PROPOSED, "proposed")
eq(M.spouse(book, 1), 2, "proposed to 2")
eq(st.rows[1].proposedAt, 1000, "proposal date")
eq(M.marriedTo(book, 1), nil, "a proposal is no marriage")
-- removed (the script: status 0, then spouse -1): the row goes
M.setStatus(book, 1, 0)
M.setSpouse(book, 1, -1)
eq(st.rows[1], nil, "removed proposal: no row")
eq(M.status(book, 1), 0, "removed: status 0")

-- propose, accept, marry
M.setStatus(book, 1, M.PROPOSED); M.setSpouse(book, 1, 2)
M.setStatus(book, 2, M.PROPACCEPT); M.setStatus(book, 1, M.PROPACCEPT); M.setSpouse(book, 2, 1)
eq(M.status(book, 2), M.PROPACCEPT, "accepted")
clock = 2000
M.setStatus(book, 2, M.MARRIED); M.setStatus(book, 1, M.MARRIED)
M.setSpouse(book, 2, 1); M.setSpouse(book, 1, 2)
eq(M.marriedTo(book, 1), 2, "married 1 -> 2")
eq(M.marriedTo(book, 2), 1, "married 2 -> 1")
M.setSpouse(book, 2, 3)
eq(M.marriedTo(book, 1), nil, "a spouse that does not name one back: nothing shown")
M.setSpouse(book, 2, 1)
eq(st.rows[1].marriedAt, 2000, "wedding date")
eq(st.rows[1].proposedAt, 1000, "the proposal date stays")
-- cache: a reload reads the same
M.forget(book, 1)
eq(M.spouse(book, 1), 2, "read again from the store")

-- a deleted spouse frees the partner
players[2] = nil
M.forget(book, 1)
eq(M.status(book, 1), 0, "deleted spouse: status 0")
eq(M.spouse(book, 1), -1, "deleted spouse: no spouse")
eq(st.rows[1], nil, "deleted spouse: row removed")
players[2] = {name = "Brina", account = 20}

-- refusal rules
eq(M.refusal({guid = 1, account = 10}, {guid = 4, account = 10}), "You cannot marry a character of your own account.",
	"same account refused")
eq(M.refusal({guid = 1, account = 10}, {guid = 2, account = 20}), nil, "other account allowed")
eq(M.refusal({guid = 1, account = 10}, {guid = 1, account = 10}), nil, "self left to the script's own answer")
eq(M.refusal({guid = 1, account = 10}, {guid = 0}), nil, "unknown name left to the script")
eq(M.lookKey(true, false), "Your spouse is %s.", "look self")
eq(M.lookKey(false, true), "She is married to %s.", "look she")
eq(M.lookKey(false, false), "He is married to %s.", "look he")

-- ------------------------------------------------------------------ the lib globals on a mocked database
local function mockDb(tbl)
	local handles, n = {}, 0
	db = {queries = {}}
	db.escapeString = function(s) return "'" .. tostring(s) .. "'" end
	db.query = function(q) db.queries[#db.queries + 1] = q return true end
	db.storeQuery = function(q)
		local col, g = q:match("SELECT `([%w_]+)` FROM `players` WHERE `id` = (%d+)")
		local p = g and tbl[tonumber(g)]
		if not p then return false end
		n = n + 1
		handles[n] = {id = tonumber(g), name = p.name, account_id = p.account}
		return n
	end
	result = {
		getNumber = function(h, c) return tonumber(handles[h][c]) end,
		getString = function(h, c) return tostring(handles[h][c]) end,
		free = function(h) handles[h] = nil end,
	}
end
mockDb(players)
local libStore = memStore(players)
ChaosMarriage = {store = libStore, book = M.newBook(libStore)}
getPlayerMarriageStatus, getPlayerSpouse, setPlayerMarriageStatus, setPlayerSpouse, getPlayerNameById = nil, nil, nil, nil, nil
dofile("data/lib/chaos_marriage.lua")
local X = ChaosMarriage
check(X.store == libStore, "a loaded store is kept")
eq(PROPOSED_STATUS, 1, "PROPOSED_STATUS"); eq(PROPACCEPT_STATUS, 2, "PROPACCEPT_STATUS"); eq(MARRIED_STATUS, 3, "MARRIED_STATUS")
eq(ITEM_WEDDING_RING, 2121, "ITEM_WEDDING_RING"); eq(ITEM_ENGRAVED_WEDDING_RING, 10502, "ITEM_ENGRAVED_WEDDING_RING")
eq(getPlayerNameById(3), "Cael", "name by id")
eq(getPlayerNameById(99), "", "unknown id: empty name (the script concatenates it)")
eq(type(getPlayerMarriageStatus(3)), "number", "status is a number")
eq(getPlayerSpouse(3), -1, "spouse -1")

-- a player object for the hooks
local money = {}
local function player(guid)
	local p = {guid = guid}
	function p:getGuid() return self.guid end
	function p:getAccountId() return players[self.guid].account end
	function p:getName() return players[self.guid].name end
	function p:getId() return 100 + self.guid end
	function p:getSex() return self.guid == 2 and PLAYERSEX_FEMALE or 1 end
	function p:removeMoney(n)
		if (money[self.guid] or 0) < n then return false end
		money[self.guid] = money[self.guid] - n
		return true
	end
	return p
end
PLAYERSEX_FEMALE = 0

-- the dialogue: Aldric proposes to Dara (same account): refused before anything else
check(X.refusal(player(1), 4) ~= nil, "lib refusal: same account")
eq(X.refusal(player(1), 2), nil, "lib refusal: another account")
eq(X.refusal(player(1), 0), nil, "lib refusal: no such name")
-- Aldric proposes to Brina; Brina accepts by proposing back; the celebration; as the script calls the globals
setPlayerMarriageStatus(1, PROPOSED_STATUS); setPlayerSpouse(1, 2)
eq(getPlayerMarriageStatus(1), PROPOSED_STATUS, "flow: proposed")
check(getPlayerMarriageStatus(2) == 0 and getPlayerSpouse(1) == 2, "flow: Brina free, the proposal names her")
setPlayerMarriageStatus(2, PROPACCEPT_STATUS); setPlayerMarriageStatus(1, PROPACCEPT_STATUS); setPlayerSpouse(2, 1)
local candidate = getPlayerSpouse(2)
eq(candidate, 1, "flow: the celebration's candidate")
setPlayerMarriageStatus(2, MARRIED_STATUS); setPlayerMarriageStatus(candidate, MARRIED_STATUS)
setPlayerSpouse(2, candidate); setPlayerSpouse(candidate, 2)
eq(getPlayerMarriageStatus(1), MARRIED_STATUS, "flow: married")
eq(X.spouseName(1), "Brina", "spouse name")
eq(X.spouseName(2), "Aldric", "spouse name back")
-- Cael cannot be proposed to while married? (the script reads the status: MARRIED)
eq(getPlayerMarriageStatus(2), MARRIED_STATUS, "a married candidate reads as married")

-- divorce: fee note, refused without the gold, taken with it
local fee = X.divorceFee()
check(fee == cfg.divorceFee, "fee from the config")
check(X.divorceFeeNote(player(1)):find(tostring(fee), 1, true) ~= nil, "the question names the fee")
ChaosPay = nil -- the mocked player pays by removeMoney
money[1] = fee - 1
check(not X.payDivorce(player(1)), "no gold: no divorce")
eq(money[1], fee - 1, "nothing taken")
check(X.divorceFeeMissing(player(1)):find(tostring(fee), 1, true) ~= nil, "the missing gold text")
money[1] = fee + 5
check(X.payDivorce(player(1)), "paid")
eq(money[1], 5, "fee taken")
local spouse = getPlayerSpouse(1)
setPlayerMarriageStatus(1, 0); setPlayerSpouse(1, -1); setPlayerMarriageStatus(spouse, 0); setPlayerSpouse(spouse, -1)
check(getPlayerMarriageStatus(1) == 0 and getPlayerMarriageStatus(2) == 0, "divorced")
check(libStore.rows[1] == nil and libStore.rows[2] == nil, "divorce leaves no rows")
X.config.divorceFee = 0
eq(X.divorceFeeNote(player(1)), "", "free divorce: no note")
check(X.payDivorce(player(3)), "free divorce: paid")
X.config.divorceFee = fee

-- a deleted spouse through the lib: no name, the row goes
setPlayerMarriageStatus(1, MARRIED_STATUS); setPlayerSpouse(1, 3); setPlayerMarriageStatus(3, MARRIED_STATUS); setPlayerSpouse(3, 1)
players[3] = nil
eq(X.spouseName(1), nil, "deleted spouse: no name")
eq(getPlayerMarriageStatus(1), 0, "deleted spouse: free")
players[3] = {name = "Cael", account = 30}

-- a global defined elsewhere is kept
local own = function() return "own" end
getPlayerSpouse = own
dofile("data/lib/chaos_marriage.lua")
check(getPlayerSpouse == own, "a function defined elsewhere is kept")
getPlayerSpouse = nil
dofile("data/lib/chaos_marriage.lua")

-- ------------------------------------------------------------------ marriage.lua on a mocked engine
local looks, logins = {}, {}
EventCallback = setmetatable({register = function() end}, {__newindex = function(t, k, v)
	if k == "onLook" then looks[#looks + 1] = v else rawset(t, k, v) end
end})
function CreatureEvent(name)
	local e = {name = name}
	function e:register() logins[#logins + 1] = self end
	return e
end
local online = {}
Player = function(name) return online[name] end
MESSAGE_STATUS_CONSOLE_BLUE = 4
dofile("data/scripts/chaos/marriage.lua")
eq(#looks, 1, "one look callback")
eq(#logins, 1, "one login event")
local qs = table.concat(db.queries, "\n")
check(qs:find("CREATE TABLE IF NOT EXISTS `chaos_marriage`", 1, true) ~= nil, "table created at startup")

setPlayerMarriageStatus(1, MARRIED_STATUS); setPlayerSpouse(1, 2); setPlayerMarriageStatus(2, MARRIED_STATUS); setPlayerSpouse(2, 1)
local function onlinePlayer(guid)
	local p = player(guid)
	p.isPlayer = function() return true end
	p.msgs = {}
	function p:sendTextMessage(kind, text) self.msgs[#self.msgs + 1] = text end
	return p
end
local a, b, c = onlinePlayer(1), onlinePlayer(2), onlinePlayer(3)
eq(looks[1](c, a, nil, 1, "You see Aldric."), "You see Aldric.\nHe is married to Brina.", "look: he")
eq(looks[1](c, b, nil, 1, "You see Brina."), "You see Brina.\nShe is married to Aldric.", "look: she")
eq(looks[1](a, a, nil, 0, "You see yourself."), "You see yourself.\nYour spouse is Brina.", "look: self")
eq(looks[1](a, c, nil, 1, "You see Cael."), "You see Cael.", "look: not married")
local item = {isPlayer = function() return false end}
eq(looks[1](a, item, nil, 1, "an item"), "an item", "look: an item")
if Chaos.t and Chaos.setLang then
	Chaos.setLang(c, "pt-BR")
	local line = looks[1](c, b, nil, 1, "x")
	check(line:find("Ela é casada com Aldric.", 1, true) ~= nil, "look in pt-BR: " .. line)
end

online.Brina = b
logins[1].onLogin(a)
eq(a.msgs[1], "Your spouse Brina is online.", "login: to the one who logs in")
eq(b.msgs[1], "Your spouse Aldric has just logged in.", "login: to the spouse")
online.Brina = nil
logins[1].onLogin(c)
eq(#c.msgs, 0, "login: nobody to tell")

print(string.format("marriage_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
