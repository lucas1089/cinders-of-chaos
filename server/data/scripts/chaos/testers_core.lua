-- Tester bots, pure rules (testers.lua, server/README.md "Tester bots"; tests/testers_test.lua).
--
-- A tester is a character with the player storage Chaos.storage.tester = 1, written only by server/tools/testers.py
-- setup, named "Tester Xxx", in group 1 on an account of type 1. These rules keep the testers apart from the players:
--   K.safetyProblem(group, accountType)   why a tester may not enter (staff group or staff account), or nil
--   K.isTesterName(name)                  the name pattern of testers.py ("Tester " and three letters)
--   K.mentions(text, names)               a text names one of these testers (broadcasts, Discord events are dropped)
--   K.mixed(aTester, bTester)             a tester and a player together (combat, trade, party: refused)
--   K.marketBlocked(action)               the market actions that move items or gold between characters
--   K.mailBlocked(fromTester, receiver)   a parcel or letter a tester sends, or one sent to a tester's name: the text
--   K.receiverOf(text)                    the receiver of a label or letter text (its first line, trimmed)
--   K.lookLine(isSelf)                    the line every look at a tester adds
-- Closed test mode (O582, server/README.md "Closed test mode"): the bots play arena, battleground, PvP, guild, guild war,
-- market, bazaar, the raid, the dungeons, the group queue, the party finder, the guild siege and the guild boss among themselves, never with a player. The switch is the file data/chaos_testers_closed
-- (chaos-ctl.sh testers closed on | off); anything but the word "on" in it, no file or a read that fails is OFF. Rules:
--   K.parseClosed(text)                   true only for the word "on" (trimmed, any case)
--   K.closedOn()                          the file, read at most every K.CLOSED_TTL seconds (K.reader / K.clock replace io / os.time)
--   K.sideOf(flags)                       "tester" when every party is a tester, "player" when none is, nil when mixed or empty
--   K.sameSide(system, closedOn, a, b)    ok, why: two sides of one match / war / trade, THE guard of every closed-mode pairing
--   K.soloRefusal(flags, free, reserve)   O595: why a group may not take a hall of solo content ("mixed" | "reserve"), or nil
--   K.joinRefusal(system, closedOn, flags) the reason a group of parties may not enter a queue, or nil
--   K.guildSide(name, anyTester, allTester) the side of a guild: "tester" (name starts "Tester ", every member a tester),
--                                         "player" (no tester member), nil (mixed, empty, or a tester in a player's guild)
--   K.guildBlocked(isTester, name, anyTester, allTester, closedOn)  a character may not use this guild (reason) or nil
--   K.guildVisible(isTester, name, side)  a guild may be listed to this viewer (the boards): a player sees player guilds, a tester tester guilds (O592)
--   K.marketRealm(isTester, realm)        a tester trades in its own book (K.REALM), a player in its own realm
--   K.marketRefusal(action, isTester, closedOn)  the refusal of a market action of a tester, or nil
--   K.marketCoinsOk(realm)                the tester book trades gold only
--   K.pvpRefusal(aT, bT, closedOn, aPlace, bPlace)  O652: why a hit of one character on another is refused: "mixed" (a tester and a player), "closed-off",
--                                         "no-place" (two testers outside one PvP place), or nil
-- Testers count as players (O797, server/README.md "Tester bots"): a timed switch, off by default. The file
-- data/chaos_testers_counted holds the Unix time it ends (chaos-ctl.sh testers counted on [HOURS], testers start ... --counted);
-- engine src-patch 0097 reads the same file with the same rules (src/chaostesterscounted.h). While it is on, the counts a person
-- watches (status protocol, players_online, the client's "players online", the admin app) count the testers too; the players
-- record, the waiting list, metrics, retention and the season ladders never do.
--   K.parseCountedUntil(text)             the end time: digits only, trimmed, at most 12 of them, else 0
--   K.countedActive(untilT, now)          on: the end is ahead and at most K.COUNTED_MAX seconds ahead
--   K.countedOn()                         the file, read at most every K.COUNTED_TTL seconds (K.reader / K.clock replace io / os.time
--                                         as for closedOn; K.countedReader replaces the read of this file only)
--   K.countedUntil()                      the end time while on, else nil
-- Lua 5.1 / LuaJIT and 5.3 compatible.

ChaosTestersCore = ChaosTestersCore or {}
local K = ChaosTestersCore

K.PREFIX = "Tester "
K.TITLE = "TESTER"
K.TITLE_COLOR = "#ff5a3c"
K.TITLE_PRIORITY = 1000 -- above every other title: the plate always says TESTER
K.MARKET_BLOCKED = {buy = true, list = true, orderPost = true, fill = true}
K.REALM = 900000001 -- the market, battleground and guild war realm of the testers: no season has this id
K.CLOSED_FILE = "data/chaos_testers_closed"
K.CLOSED_TTL = 5 -- seconds a read of the file is kept
K.COUNTED_FILE = "data/chaos_testers_counted" -- O797: the end time of "testers count as players" (src-patch 0097 reads it too)
K.COUNTED_TTL = 5 -- seconds a read of that file is kept
K.COUNTED_MAX = 13 * 3600 -- an end further ahead is off (12 h, the most chaos-ctl.sh writes, plus 15 minutes of a run, rounded up)
K.GUILD_PREFIX = "Tester " -- a tester guild's name starts with it
K.GUILD_MARK = "Tester Guild " -- the names of the guilds testers.py makes ("Tester Guild Alfa"): never in a broadcast or Discord event
K.CLOSED_SYSTEMS = {arena = true, battleground = true, pvp = true, guild = true, guildwar = true, market = true, bazaar = true, raid = true, dungeon = true,
	groupqueue = true, partyfinder = true, siege = true, guildboss = true}

function K.safetyProblem(group, accountType)
	group, accountType = tonumber(group) or 0, tonumber(accountType) or 0
	if group ~= 1 then
		return string.format("group %d (a tester is always group 1, never staff)", group)
	end
	if accountType > 1 then
		return string.format("account type %d (a tester's account is always type 1)", accountType)
	end
	return nil
end

function K.isTesterName(name)
	return type(name) == "string" and name:match("^Tester [A-Z][a-z][a-z]$") ~= nil
end

-- names: a set {name = true} or a list of names
function K.mentions(text, names)
	if type(text) ~= "string" or text == "" or type(names) ~= "table" then
		return false
	end
	if not text:find(K.PREFIX, 1, true) then
		return false
	end
	if text:find(K.GUILD_MARK, 1, true) then
		return true
	end
	for k, v in pairs(names) do
		local name = type(k) == "string" and k or v
		if type(name) == "string" and name ~= "" and text:find(name, 1, true) then
			return true
		end
	end
	return false
end

-- every string of a table (a Discord event: kind, title, text, fields ...), one level of nesting
function K.mentionsAny(value, names, depth)
	if type(value) == "string" then
		return K.mentions(value, names)
	end
	if type(value) ~= "table" or (depth or 0) > 3 then
		return false
	end
	for _, v in pairs(value) do
		if K.mentionsAny(v, names, (depth or 0) + 1) then
			return true
		end
	end
	return false
end

function K.mixed(aTester, bTester)
	return (aTester and true or false) ~= (bTester and true or false)
end

function K.marketBlocked(action)
	return K.MARKET_BLOCKED[action] == true
end

-- the base mailboxes (items.xml type "mailbox"), parcels and letters (stamped or not) and the parcel label
K.MAILBOXES = {[2593] = true, [3981] = true, [26055] = true, [26056] = true, [26057] = true}
K.MAIL_ITEMS = {[2595] = "parcel", [2596] = "parcel", [2597] = "letter", [2598] = "letter"}
K.LABEL = 2599

function K.receiverOf(text)
	if type(text) ~= "string" then
		return nil
	end
	local line = text:match("^[^\n]*")
	line = line and line:match("^%s*(.-)%s*$")
	return line ~= "" and line or nil
end

function K.mailBlocked(fromTester, receiver)
	if fromTester then
		return "Tester characters cannot send mail."
	end
	if receiver and K.isTesterName(receiver) then
		return "Mail to tester characters is not delivered."
	end
	return nil
end

-- ------------------------------------------------------------------ closed test mode (O582)
function K.parseClosed(text)
	if type(text) ~= "string" then
		return false
	end
	local word = text:match("^%s*(%a+)%s*$")
	return word ~= nil and word:lower() == "on"
end

K.reader = nil -- tests: function() return text end
K.clock = nil -- tests: function() return seconds end
local cache = {at = nil, value = false}

function K.closedOn()
	local now = (K.clock or os.time)()
	if cache.at and now - cache.at < K.CLOSED_TTL and now >= cache.at then
		return cache.value
	end
	local ok, text = pcall(function()
		if K.reader then
			return K.reader()
		end
		local f = io.open(K.CLOSED_FILE, "r")
		if not f then
			return nil
		end
		local t = f:read(64)
		f:close()
		return t
	end)
	cache.value = ok and K.parseClosed(text) or false
	cache.at = now
	return cache.value
end

function K.resetClosedCache()
	cache.at, cache.value = nil, false
end

-- ------------------------------------------------------------------ testers count as players (O797)
function K.parseCountedUntil(text)
	if type(text) ~= "string" then
		return 0
	end
	local digits = text:match("^%s*(%d+)%s*$")
	if not digits or #digits > 12 then
		return 0
	end
	return tonumber(digits) or 0
end

function K.countedActive(untilT, now)
	untilT, now = tonumber(untilT) or 0, tonumber(now) or 0
	return untilT > now and untilT - now <= K.COUNTED_MAX
end

K.countedReader = nil -- tests: function() return text end
local counted = {at = nil, untilT = 0}

local function countedRead(now)
	if counted.at and now - counted.at < K.COUNTED_TTL and now >= counted.at then
		return counted.untilT
	end
	local ok, text = pcall(function()
		if K.countedReader then
			return K.countedReader()
		end
		local f = io.open(K.COUNTED_FILE, "r")
		if not f then
			return nil
		end
		local t = f:read(64)
		f:close()
		return t
	end)
	counted.untilT = ok and K.parseCountedUntil(text) or 0
	counted.at = now
	return counted.untilT
end

function K.countedOn()
	local now = (K.clock or os.time)()
	return K.countedActive(countedRead(now), now)
end

function K.countedUntil()
	local now = (K.clock or os.time)()
	local untilT = countedRead(now)
	if K.countedActive(untilT, now) then
		return untilT
	end
	return nil
end

function K.resetCountedCache()
	counted.at, counted.untilT = nil, 0
end

-- flags: a list of booleans (true = a tester); a non-boolean entry is unknown and makes the side nil
function K.sideOf(flags)
	if type(flags) ~= "table" or #flags == 0 then
		return nil
	end
	local testers, players = 0, 0
	for i = 1, #flags do
		if flags[i] == true then
			testers = testers + 1
		elseif flags[i] == false then
			players = players + 1
		else
			return nil
		end
	end
	if testers > 0 and players > 0 then
		return nil
	end
	return testers > 0 and "tester" or "player"
end

local function sideRefusal(system, closedOn, side)
	if side == nil then
		return "mixed"
	end
	if side == "tester" and not (closedOn == true and K.CLOSED_SYSTEMS[system]) then
		return "closed-off"
	end
	return nil
end

-- the two sides of one pairing: both known, equal, and a tester pairing only in closed mode
function K.sameSide(system, closedOn, a, b)
	local why = sideRefusal(system, closedOn, a) or sideRefusal(system, closedOn, b)
	if why then
		return false, why
	end
	if a ~= b then
		return false, "apart"
	end
	return true
end

function K.joinRefusal(system, closedOn, flags)
	return sideRefusal(system, closedOn, K.sideOf(flags))
end

K.CLOSED_TEXT = {
	["closed-off"] = "Closed test mode is off: the testers do not play this.",
	mixed = "Testers and players are never mixed.",
	apart = "Testers and players are never mixed.",
	reserve = "The testers wait: the halls are kept for the players."
}

-- Solo content a tester plays beside the players (the Infinity Tower, the Ember Descent, O595): it needs no closed mode (nothing is shared
-- with a player but the halls), so a tester may enter with the switch off. Two rules keep it apart: a group of a tester and a player is
-- never made ("mixed"), and a tester takes a hall only while at least `reserve` halls stay free after it ("reserve": the halls are the
-- players'). flags: a list of booleans (true = a tester), free: halls free now, reserve: halls kept for the players.
-- Returns the reason (a key of K.CLOSED_TEXT) or nil.
function K.soloRefusal(flags, free, reserve)
	local side = K.sideOf(flags)
	if side == nil then
		return "mixed"
	end
	if side == "tester" and (tonumber(free) or 0) - 1 < (tonumber(reserve) or 0) then
		return "reserve"
	end
	return nil
end

-- Monsters of a shared world event (a treasure goblin, an invader, the Harvest King; O650) belong to one side: "players" (the world's own, a
-- tester's hit on them is cancelled: no share of a reward, no kill, no hoard taken from a player) or "testers" (a goblin only the testers' own
-- check made: a player's hit on it is cancelled). Returns true when the hit is cancelled.
K.WORLD_SIDES = {players = true, testers = true}
function K.worldBlocked(side, attackerIsTester)
	if not K.WORLD_SIDES[side] then
		return false
	end
	return (side == "testers") ~= (attackerIsTester == true)
end

function K.guildSide(name, anyTester, allTester)
	local prefixed = type(name) == "string" and name:sub(1, #K.GUILD_PREFIX) == K.GUILD_PREFIX
	if allTester == true and anyTester == true then
		return prefixed and "tester" or nil
	end
	if anyTester == false then
		return "player"
	end
	return nil
end

-- why a character may not use a guild, or nil: a tester only in a tester guild (and only in closed mode), a player never in one
function K.guildBlocked(isTester, name, anyTester, allTester, closedOn)
	local side = K.guildSide(name, anyTester, allTester)
	if side == nil then
		if isTester then
			return "mixed"
		end
		local prefixed = type(name) == "string" and name:sub(1, #K.GUILD_PREFIX) == K.GUILD_PREFIX
		return (prefixed and anyTester ~= false) and "mixed" or nil
	end
	if isTester then
		if side ~= "tester" then
			return "apart"
		end
		if closedOn == true then
			return nil
		end
		return "closed-off"
	end
	return side == "tester" and "apart" or nil
end

-- a board row of a guild shown to a viewer (O592): a player never sees a tester guild, a tester sees only tester guilds. `side` is the
-- guild's own side (K.guildSide); a guild not named like a tester guild is a player guild without a query (side may be nil then)
function K.guildVisible(isTester, name, side)
	local prefixed = type(name) == "string" and name:sub(1, #K.GUILD_PREFIX) == K.GUILD_PREFIX
	if isTester then
		return side == "tester"
	end
	if not prefixed then
		return true
	end
	return side == "player"
end

function K.marketRealm(isTester, realm)
	if isTester then
		return K.REALM
	end
	return realm
end

function K.marketRefusal(action, isTester, closedOn)
	if isTester and K.marketBlocked(action) and closedOn ~= true then
		return "Tester characters cannot trade on the market."
	end
	return nil
end

function K.marketCoinsOk(realm)
	return realm ~= K.REALM
end

-- PvP among testers (O652): the targeting rule. A tester hit on a player is always refused ("mixed"); a tester hit on another tester needs the
-- closed switch ("closed-off") and a place made for PvP on BOTH sides ("no-place": an arena match, the battleground, the Marches, the siege
-- arena; the places are named by blessings.lua pvpPlace). aTester / bTester: booleans; place: a name or nil. Returns the reason or nil.
K.CLOSED_TEXT["no-place"] = "The testers fight each other only in a place made for PvP."
function K.pvpRefusal(aTester, bTester, closedOn, aPlace, bPlace)
	if K.mixed(aTester, bTester) then
		return "mixed"
	end
	if not aTester then
		return nil -- two players: not the testers' business
	end
	if closedOn ~= true then
		return "closed-off"
	end
	if not aPlace or not bPlace or aPlace ~= bPlace then
		return "no-place"
	end
	return nil
end

-- the tester copy of a boss (testers_boss.lua, O652): a boss made for one tester, hurt only by testers. A boss of the world, a lair or an
-- event is the players' (K.worldBlocked). `listed`: how many testers a board names (a damage share, a kill row, a title): must be 0.
K.BOSS_COPY_SIDE = "testers"

function K.lookLine(isSelf)
	if isSelf then
		return "You are a TESTER: an automatic test character of the staff."
	end
	return "TESTER: an automatic test character of the staff. It plays to find bugs and is not a player."
end

return K
