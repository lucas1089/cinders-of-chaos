-- Run from the server/ folder: luajit tests/aniversario_test.lua (and lua5.3; CI runs both)
-- Cinders Anniversary (O925, server/README.md "Cinders Anniversary (O925)"): the config (opcode 148 against the reference
-- lists, every other ChaosOpcodes value and every client module but game_aniversario; the storage block in README "Storage
-- keys"; the candle cosmetics are cosmetics_config.lua rows of source "event"; every message has pt-BR), the pure rules of
-- aniversario_core.lua (the Brasilia day, the window from the launch day, dateOverride, no date while the launch is "open",
-- 29 February, the forced state, the gift and the account cap, the gift roll, the offers, tokens and the leftover gold, the
-- boss hour, the Memória board without testers or staff) and then aniversario.lua on a mocked engine: the window opens on
-- the tick, the Celebrant is placed, the buff, the gift once a character and at most accountPerDay of an account, testers
-- refused, the shop (tokens, owned cosmetic), the boss called once with its options, the window shuts and the tokens turn
-- into bank gold. Fakes only: no real character or guild.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("aniversario_test", "grep")
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local checks, failures = 0, 0
local function check(c, m)
	checks = checks + 1
	if not c then
		failures = failures + 1
		print("FAIL " .. m)
	end
end
local function eq(a, b, m)
	check(a == b, m .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function readFile(p)
	local f = assert(io.open(p, "r"))
	local s = f:read("*a")
	f:close()
	return s
end

dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/aniversario_config.lua")
local hunting = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
dofile("data/scripts/chaos/aniversario_core.lua")
local A = ChaosAniversarioCore
local L = ChaosLaunch

local function utc(y, mo, d, h, mi)
	return L.daysFromCivil(y, mo, d) * 86400 + (h or 0) * 3600 + (mi or 0) * 60
end
-- a Brasilia clock time as os.time
local function brt(y, mo, d, h, mi)
	return utc(y, mo, d, h, mi) + 3 * 3600
end

-- ---------------------------------------------------------------- config, opcode, docs
eq(ChaosOpcodes.aniversario, 148, "opcode in chaos_constants.lua")
eq(cfg.opcode, ChaosOpcodes.aniversario, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "aniversario" then
		check(op ~= 148, "opcode 148 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 148, "148 is a reserved opcode " .. op)
end
do
	local scanned = 0
	local p = io.popen("grep -rlE 'OPCODE *= *148\\b|registerExtendedOpcode\\(148\\b' ../client/overlay/modules 2>/dev/null")
	local out = p and p:read("*a") or ""
	if p then p:close() end
	for line in out:gmatch("[^\n]+") do
		scanned = scanned + 1
		check(line:find("game_aniversario", 1, true) ~= nil, "opcode 148 named by " .. line)
	end
	POSIX.found(scanned, "the client modules naming 148 (game_aniversario at least)")
	local f = io.open("../client/overlay/modules/game_aniversario/aniversariologic.lua")
	check(f ~= nil, "the client module")
	if f then
		local text = f:read("*a")
		f:close()
		check(text:find("OPCODE = 148", 1, true) ~= nil, "client opcode 148")
		for _, o in ipairs(cfg.shop) do
			check(text:find("  " .. o.key .. " = function() return tr('" .. o.name .. "')", 1, true) ~= nil, "client name of " .. o.key)
		end
	end
	local readme = readFile("README.md")
	check(readme:find("Cinders Anniversary (O925)", 1, true) ~= nil, "README section")
	check(readme:find("| 148 | `aniversario`", 1, true) ~= nil, "README opcode row")
	check(readme:find("| 7103290 - 7103299 |", 1, true) ~= nil, "README storage row")
end
eq(Chaos.storage.aniversario, 7103290, "the storage block in chaos_constants.lua")
local used = {}
for _, v in pairs(cfg.storage) do
	check(v >= 7103290 and v <= 7103299, "player storage in the block " .. v)
	check(not used[v], "storage once " .. v)
	used[v] = true
end
for _, v in pairs(cfg.globalStorage) do
	check(v >= 7103290 and v <= 7103299, "global storage in the block " .. v)
	check(not used[v], "storage once " .. v)
	used[v] = true
end
check(cfg.buff.xp > 1 and cfg.buff.xp <= 1.25 and cfg.buff.loot > 1 and cfg.buff.loot <= 1.15, "the buff")
check(cfg.xpIndex < 85, "the buff before the experience cap")
check(cfg.dateOverride == nil, "no override by default")
check(cfg.utcOffsetHours == nil and cfg.days == 7, "a week, on the game clock")
eq(ChaosTimezone.gameOffset(), -10800, "the game clock is Brasilia")
-- the candles are cosmetics of the event, account-wide, no new art
do
	local cos = dofile("data/scripts/chaos/cosmetics_config.lua")
	local list = cos.cosmetics or cos.items or cos
	local byKey = {}
	for _, c in ipairs(list) do
		if type(c) == "table" and c.key then
			byKey[c.key] = c
		end
	end
	for year, key in pairs(cfg.cosmetics) do
		local c = byKey[key]
		check(c ~= nil, "cosmetic row " .. key)
		if c then
			eq(c.source, "event", key .. " source")
			eq(c.event, "anniversary", key .. " event")
			eq(c.year, year, key .. " year")
			check(c.price == nil, key .. " is not sold for coins")
		end
	end
end
-- no gold in the shop
for _, o in ipairs(cfg.shop) do
	for _, it in ipairs(o.items) do
		check(it[1] ~= 3031 and it[1] ~= 3035 and it[1] ~= 3043, "no coins in the shop " .. o.key)
	end
	check(o.price > 0, "a price " .. o.key)
end
check(cfg.cosmeticPrice <= cfg.gift.big.tokens + 6 * cfg.gift.tokens, "one character buys the candle in the week")
-- pt-BR of every message
do
	local s = readFile("data/scripts/chaos/i18n_strings.lua")
	for k, v in pairs(cfg.messages) do
		check(s:find(v, 1, true) ~= nil, "pt-BR of message " .. k)
	end
	check(s:find(cfg.calendar.name, 1, true) ~= nil, "pt-BR of the event name")
	check(s:find(cfg.boss.title, 1, true) ~= nil, "pt-BR of the boss title")
	for _, o in ipairs(cfg.shop) do
		check(s:find('["' .. o.name .. '"]', 1, true) ~= nil, "pt-BR of the offer " .. o.key)
	end
	for year = 1, #cfg.cosmetics do
		check(s:find('["' .. A.ordinal(year) .. ' Year Candle"]', 1, true) ~= nil, "pt-BR of the candle of year " .. year)
	end
end

-- ---------------------------------------------------------------- the clock
eq(A.dayKey(utc(2027, 3, 15, 2, 59)), 20270314, "02:59 UTC is still the 14th in Brasilia")
eq(A.dayKey(utc(2027, 3, 15, 3, 0)), 20270315, "03:00 UTC starts the 15th")
local b = A.brasilia(brt(2027, 3, 15, 20, 7))
check(b.year == 2027 and b.month == 3 and b.mday == 15 and b.hour == 20 and b.min == 7, "the Brasilia clock")

-- ---------------------------------------------------------------- the window
local launch = {launch = "2026-03-15 15:00"}
local open = {launch = "open"}
eq(A.window(cfg, open, brt(2027, 3, 15, 12)), nil, "no date while the launch is open")
local st = A.state(cfg, open, brt(2027, 3, 15, 12), 0)
check(not st.open, "never by itself while the launch is open")
local w = A.window(cfg, launch, brt(2026, 3, 16, 12))
check(not w.open and w.year == 1, "the launch year itself is no anniversary: the next is year 1")
eq(w.startsAt, brt(2027, 3, 15, 0, 0), "year 1 starts at 00:00 Brasilia of the launch day")
w = A.window(cfg, launch, brt(2027, 3, 14, 23, 59))
check(not w.open, "a minute before")
w = A.window(cfg, launch, brt(2027, 3, 15, 0, 0))
check(w.open and w.year == 1 and w.isAnniversaryDay, "opens on the day, year 1")
eq(w.endsAt, brt(2027, 3, 22, 0, 0), "seven days")
w = A.window(cfg, launch, brt(2027, 3, 21, 23, 59))
check(w.open and not w.isAnniversaryDay, "the last minute, not the day itself")
w = A.window(cfg, launch, brt(2027, 3, 22, 0, 0))
check(not w.open and w.year == 2, "shut after a week: next is year 2")
eq(w.startsAt, brt(2028, 3, 15, 0, 0), "a year later")
w = A.window(cfg, launch, brt(2031, 3, 17, 9))
check(w.open and w.year == 5, "year 5")
-- a window over the new year
local dec = {launch = "2026-12-29 15:00"}
w = A.window(cfg, dec, brt(2028, 1, 2, 10))
check(w.open and w.year == 1, "a window that runs over the new year")
w = A.window(cfg, dec, brt(2028, 1, 5, 10))
check(not w.open and w.year == 2, "and shuts in January")
-- the override
local over = {}
for k, v in pairs(cfg) do over[k] = v end
over.dateOverride = {month = 6, day = 14}
w = A.window(over, launch, brt(2027, 6, 14, 1))
check(w.open and w.year == 1 and w.isAnniversaryDay, "the override day")
check(not A.window(over, launch, brt(2027, 3, 15, 1)).open, "not the launch day then")
check(A.window(over, open, brt(2027, 6, 14, 1)) == nil, "the override needs a launch date too")
-- 29 February
local leap = {launch = "2028-02-29 15:00"}
w = A.window(cfg, leap, brt(2029, 2, 28, 1))
check(w.open and w.year == 1 and w.isAnniversaryDay, "28 February in a year without the 29th")
w = A.window(cfg, leap, brt(2032, 2, 29, 1))
check(w.open and w.year == 4 and w.isAnniversaryDay, "29 February in a leap year")
-- the forced state
eq(A.forceOf("on"), 1, "on")
eq(A.forceOf(" OFF "), 2, "off")
eq(A.forceOf("auto"), 0, "auto")
eq(A.forceOf("maybe"), nil, "unknown")
st = A.state(cfg, open, brt(2027, 1, 1, 12), 1)
check(st.open and st.year == 1 and st.isAnniversaryDay and st.forced, "forced open while the launch is open: year 1")
st = A.state(cfg, launch, brt(2027, 3, 16, 12), 2)
check(not st.open, "forced shut inside the window")
st = A.state(cfg, launch, brt(2029, 7, 1, 12), 1)
check(st.open and st.year == 4, "forced open outside: the next window's year")
st = A.state({enabled = false}, launch, brt(2027, 3, 16, 12), 1)
check(not st.open, "the switch beats everything")
eq(A.ordinal(1), "1st", "1st")
eq(A.ordinal(2), "2nd", "2nd")
eq(A.ordinal(3), "3rd", "3rd")
eq(A.ordinal(11), "11th", "11th")
eq(A.ordinal(22), "22nd", "22nd")
eq(A.ordinal(1, "pt-BR"), "1º", "1º")

-- ---------------------------------------------------------------- the gift
check(A.canGift(cfg, 100, -1, 20270315, 0), "a first gift")
eq(select(2, A.canGift(cfg, 1, -1, 20270315, 0)), "level", "too low")
eq(select(2, A.canGift(cfg, 100, 20270315, 20270315, 0)), "already", "once a day a character")
check(A.canGift(cfg, 100, 20270314, 20270315, cfg.accountPerDay - 1), "yesterday's gift does not count")
eq(select(2, A.canGift(cfg, 100, 20270314, 20270315, cfg.accountPerDay)), "account", "the account cap")
local all = A.rollGift(cfg, false, function(a) return a end)
eq(all.tokens, cfg.gift.tokens, "plain tokens")
eq(#all.orbs, #cfg.gift.orbs, "every orb row hits")
local none = A.rollGift(cfg, false, function(a, b2) return b2 end)
eq(#none.orbs, 1, "only the sure row")
local big = A.rollGift(cfg, true, function(a, b2) return b2 end)
check(big.big and big.tokens == cfg.gift.big.tokens and #big.orbs == 2, "the big gift")
check(cfg.gift.big.tokens > cfg.gift.tokens, "the day's gift is bigger")

-- ---------------------------------------------------------------- the shop
eq(A.cosmeticOf(cfg, 1), "anniv_candle_1", "the 1st year candle")
eq(A.cosmeticOf(cfg, 99), nil, "no candle past the list")
local offers = A.offers(cfg, 1)
eq(#offers, #cfg.shop + 1, "the candle and the shop")
eq(offers[1].key, "cosmetic", "the candle first")
eq(#A.offers(cfg, 99), #cfg.shop, "no candle row in year 99")
eq(A.offer(cfg, "cosmetic", 99), nil, "no candle offer in year 99")
local candle = A.offer(cfg, "cosmetic", 2)
eq(candle.cosmetic, "anniv_candle_2", "the year's candle only")
check(A.buyCheck(candle, cfg.cosmeticPrice, false), "enough tokens")
eq(select(2, A.buyCheck(candle, cfg.cosmeticPrice - 1, false)), "tokens", "too few")
eq(select(2, A.buyCheck(candle, 9999, true)), "owned", "owned")
check(A.buyCheck(A.offer(cfg, "awakening", 1), 9999, true), "items are no cosmetic")

-- ---------------------------------------------------------------- tokens and the leftover gold
eq(A.tokensNow(cfg, 25, 1, 1), 25, "this year's tokens")
eq(A.tokensNow(cfg, 25, 1, 2), 0, "last year's tokens count 0")
eq(A.tokensNow(cfg, -1, -1, 1), 0, "none")
eq(A.leftover(cfg, 25, 1, {open = true, year = 1}), 0, "nothing while open")
eq(A.leftover(cfg, 25, 1, {open = false, year = 1}), 25, "all after")
eq(A.leftover(cfg, 25, 1, {open = true, year = 2}), 25, "last year's in a new window")
eq(A.tokenGold(cfg, 10, 100, hunting), math.floor(10 * cfg.tokenGoldMinutes / 60 * A.lerp(hunting, 100) + 0.5), "the token gold")
check(A.tokenGold(cfg, 90, 2500, hunting) <= A.lerp(hunting, 2500) * 0.25, "a week's tokens are under a quarter hour of hunting")

-- ---------------------------------------------------------------- the boss
local day = {open = true, isAnniversaryDay = true, year = 1}
eq(A.bossDue(cfg, day, brt(2027, 3, 15, 19, 30), nil), "warn", "30 minutes before")
eq(select(2, A.bossDue(cfg, day, brt(2027, 3, 15, 19, 50), nil)), 10, "10 minutes before")
eq(A.bossDue(cfg, day, brt(2027, 3, 15, 19, 31), nil), nil, "no other minute")
local due, today = A.bossDue(cfg, day, brt(2027, 3, 15, 20, 0), nil)
check(due == "start" and today == 20270315, "the hour")
eq(A.bossDue(cfg, day, brt(2027, 3, 15, 20, 30), nil), "start", "inside the grace")
eq(A.bossDue(cfg, day, brt(2027, 3, 15, 20, 31), nil), nil, "after the grace")
eq(A.bossDue(cfg, day, brt(2027, 3, 15, 20, 5), 20270315), nil, "once a day")
eq(A.bossDue(cfg, {open = true, isAnniversaryDay = false}, brt(2027, 3, 16, 20, 0), nil), nil, "only on the day")

-- ---------------------------------------------------------------- Memória (fake rows only)
local function isTesterName(name) return name:find("^Tester ") ~= nil end
local mem = A.memoria({
	first = {{name = "Staff Owl", group = 6}, {name = "Tester Abc", group = 1}, {name = "Ash Fae", group = 1}},
	level = {{name = "Tester Zed", level = 900, group = 1}, {name = "Kael Dusk", level = 812, group = 1}},
	guild = {{name = "Tester Guild Q", total = 9999}, {name = "Mixed", total = 5000, anyTester = true},
		{name = "Ember Wardens", total = 2400}}
}, isTesterName, "Tester Guild")
eq(mem.first.name, "Ash Fae", "the first player, staff and testers left out")
check(mem.level.name == "Kael Dusk" and mem.level.level == 812, "the top level")
eq(mem.guild.name, "Ember Wardens", "the guild of the year, tester guilds left out")
eq(next(A.memoria({}, isTesterName)), nil, "an empty board")

-- ---------------------------------------------------------------- payload and the calendar
local p = A.payload(cfg, {open = true, year = 1, endsAt = 123, isAnniversaryDay = true},
	{today = 20270315, now = 100, giftDay = 20270314, tokens = 12, owned = false, near = true, memoria = mem})
check(p.on and p.y == 1 and p.gift and p.big and p.tok == 12 and p.cos == "anniv_candle_1" and p.near, "the payload")
check(p.mem.first == "Ash Fae" and p.mem.lvl == "Kael Dusk" and p.mem.lv == 812 and p.mem.guild == "Ember Wardens", "Memória")
eq(p.bossAt, "20:00", "the boss hour")
eq(p.left, 23, "seconds left")
eq(A.payload(cfg, {open = false, year = 2, startsAt = 500}, {now = 100}).wait, 400, "seconds to the next window")
check(not A.payload(cfg, {open = false, year = 2}).on, "shut payload")
check(A.dynamicEntry(cfg, {open = true, endsAt = 5}).id == "aniversario" and A.dynamicEntry(cfg, {open = false}) == nil,
	"the calendar entry")

-- ---------------------------------------------------------------- aniversario.lua on a mocked engine
L.override = launch
local now = brt(2027, 3, 14, 23, 0)
local realTime = os.time
os.time = function(t) if t then return realTime(t) end return now end
local gstorages, storages, bank, sent, broadcasts, owned, granted = {}, {}, {}, {}, {}, {}, {}
local dbRows = {}
local players = {}
local npcs, nextNpc = {}, 500
local callbacks = {}
local function P(x, y, z) return {x = x, y = y, z = z, sendMagicEffect = function() end} end
Position = P
local temple = P(1000, 1000, 7)
Town = function(id) return {getTemplePosition = function() return temple end} end
Game = {
	getStorageValue = function(k) return gstorages[k] or -1 end,
	setStorageValue = function(k, v) gstorages[k] = v end,
	getPlayers = function()
		local out = {}
		for _, pl in pairs(players) do out[#out + 1] = pl end
		return out
	end,
	createNpc = function(name, pos)
		nextNpc = nextNpc + 1
		local npc = {id = nextNpc, name = name, pos = pos}
		function npc:getId() return self.id end
		function npc:remove() npcs[self.id] = nil end
		npcs[nextNpc] = npc
		return npc
	end
}
Npc = function(id) return npcs[id] end
local function newPlayer(id, account, level, o)
	o = o or {}
	local pl = {id = id, account = account, level = level, pos = P(temple.x + 3, temple.y + 2, 7), tester = o.tester,
		items = {}}
	function pl:getId() return self.id end
	function pl:getName() return "P" .. self.id end
	function pl:getAccountId() return self.account end
	function pl:getLevel() return self.level end
	function pl:getPosition() return self.pos end
	function pl:getStorageValue(k) return storages[self.id .. ":" .. k] or -1 end
	function pl:setStorageValue(k, v) storages[self.id .. ":" .. k] = v end
	function pl:getBankBalance() return bank[self.id] or 0 end
	function pl:setBankBalance(v) bank[self.id] = v end
	function pl:sendTextMessage(t, text) sent[#sent + 1] = {id = self.id, text = text} end
	function pl:registerEvent() end
	players[id] = pl
	return pl
end
Chaos.t = function(player, key, ...)
	if select("#", ...) > 0 then return string.format(key, ...) end
	return key
end
Chaos.isTester = function(player) return player.tester == true end
Chaos.broadcast = function(t, text, ...)
	broadcasts[#broadcasts + 1] = select("#", ...) > 0 and string.format(text, ...) or text
end
Chaos.giveOrInbox = function(player, id, count)
	player.items[id] = (player.items[id] or 0) + count
	return count, 0
end
local states = {}
Chaos.send = function(player, op, action, data)
	states[#states + 1] = {id = player.id, op = op, action = action, data = data}
end
Chaos.notTesterSql = function() return "1 = 1" end
Chaos.decode = function(buf)
	local a = buf:match('"action":"(%w+)"')
	local k = buf:match('"k":"(%w+)"')
	return a and {action = a, data = {k = k}} or nil
end
ItemType = function(id) return {getName = function() return "item " .. id end} end
ChaosCosmetics = {
	owns = function(account, key) return owned[account .. ":" .. key] == true end,
	grant = function(account, key, source)
		owned[account .. ":" .. key] = true
		granted[#granted + 1] = {account = account, key = key, source = source}
		return true
	end
}
local bossStarts = {}
ChaosWorldBoss = {start = function(index, opts)
	bossStarts[#bossStarts + 1] = {index = index, opts = opts}
	return true
end}
local registeredTitles = {}
ChaosTitles = {register = function(src, fn) registeredTitles[src] = fn end}
ChaosEvents = {dynamic = {}}
db = {
	query = function(q)
		local a, d = q:match("VALUES %((%d+), (%d+), 1%)")
		if a then
			dbRows[a .. ":" .. d] = (dbRows[a .. ":" .. d] or 0) + 1
		end
		return true
	end,
	storeQuery = function(q)
		local a, d = q:match("`account_id` = (%d+) AND `day` = (%d+)")
		if a and dbRows[a .. ":" .. d] then
			return a .. ":" .. d
		end
		return false
	end
}
result = {getNumber = function(id) return dbRows[id] end, getString = function() return "" end, next = function() return false end,
	free = function() end}
EventCallback = {register = function(self, index)
	callbacks[#callbacks + 1] = {fn = self.onGainExperience, index = index}
end}
local cevents, talks, globals = {}, {}, {}
function CreatureEvent(name)
	local e = {name = name}
	function e:type(t) self.t = t end
	function e:register() cevents[self.name] = self end
	return e
end
function TalkAction(...)
	local t = {words = {...}}
	function t:separator() end
	function t:register() for _, w in ipairs(self.words) do talks[w] = self end end
	return t
end
function GlobalEvent(name)
	local g = {name = name}
	function g:interval(ms) self.ms = ms end
	function g:register() globals[self.name] = self end
	return g
end
addEvent = function() end
Player = function(cid) return players[cid] end
math.random = function(a, b) return a end -- every chance hits

dofile("data/scripts/chaos/aniversario.lua")
local X = ChaosAniversario
check(registeredTitles.anniversary ~= nil, "the title source")
check(globals.ChaosAniversarioTick and globals.ChaosAniversarioStartup, "the global events")
check(talks["/aniversario"] and not talks["!aniversario"], "the staff command only")
check(ChaosAdminPending["events.aniversario"] and ChaosAdminHooks.cinders_anniversary, "the admin hooks")
local cb
for _, c in ipairs(callbacks) do
	if c.fn then cb = c end
end
eq(cb and cb.index, cfg.xpIndex, "the experience callback index")
local monster = {isMonster = function() return true end}

local alice = newPlayer(1, 10, 200)
local bob = newPlayer(2, 10, 300)
local carl = newPlayer(3, 10, 250)
local tess = newPlayer(4, 20, 400, {tester = true})

globals.ChaosAniversarioStartup.onStartup()
check(not X.open, "shut the day before")
eq(X.lootMult(), 1, "no loot buff while shut")
eq(cb.fn(alice, monster, 1000, 1000), 1000, "no experience buff while shut")
check(not X.takeGift(alice), "no gift while shut")

now = brt(2027, 3, 15, 0, 1)
globals.ChaosAniversarioTick.onThink()
check(X.open, "opens on the launch day")
check(X.npcId ~= nil and npcs[X.npcId] and npcs[X.npcId].name == cfg.npc.name, "the Celebrant is placed")
check(broadcasts[#broadcasts]:find("Cinders turns 1", 1, true) ~= nil, "the opening broadcast")
check(ChaosEvents.dynamic.aniversario ~= nil, "in the calendar")
eq(X.lootMult(), cfg.buff.loot, "the loot buff")
eq(cb.fn(alice, monster, 1000, 1000), 1250, "the experience buff")
eq(cb.fn(alice, {isMonster = function() return false end}, 1000, 1000), 1000, "only monster experience")

-- the gift
check(X.takeGift(alice), "alice's big gift")
eq(X.tokens(alice), cfg.gift.big.tokens, "the big gift's tokens")
eq(alice.items[29851], 5, "the big gift's orbs")
check(not X.takeGift(alice), "once a day")
check(X.takeGift(bob), "a second character of the account")
check(not X.takeGift(carl), "a third is over the account cap")
check(not X.takeGift(tess), "testers take no gift")
eq(sent[#sent].text, cfg.messages.testers, "the testers message")
local far = newPlayer(5, 30, 100)
far.pos = P(temple.x + 40, temple.y, 7)
check(not X.takeGift(far), "far from the Celebrant")
eq(sent[#sent].text, cfg.messages.far, "the far message")

-- the next day: a plain gift
now = brt(2027, 3, 16, 9, 0)
globals.ChaosAniversarioTick.onThink()
check(X.takeGift(alice), "a new day")
eq(X.tokens(alice), cfg.gift.big.tokens + cfg.gift.tokens, "plain tokens added")
-- the shop
check(not X.buy(alice, "cosmetic"), "the candle costs more")
storages["1:" .. cfg.storage.tokens] = 200
check(X.buy(alice, "cosmetic"), "the candle bought")
eq(X.tokens(alice), 200 - cfg.cosmeticPrice, "the price taken")
check(granted[1] and granted[1].key == "anniv_candle_1" and granted[1].source == "event" and granted[1].account == 10,
	"granted to the account")
check(not X.buy(bob, "cosmetic"), "the account owns it already")
check(X.buy(alice, "awakening"), "an orb offer")
check(not X.buy(alice, "nothing"), "an unknown offer")
-- the client protocol
states = {}
cevents.ChaosAniversarioExtended.onExtendedOpcode(alice, 148, '{"action":"state","data":{}}')
check(states[1] and states[1].op == 148 and states[1].data.on and states[1].data.own, "the state")
X.send(alice, true)
check(states[#states].data.show, "a state with show opens the window")

-- the boss: back on the day
local restart = dofile("tests/lib/restart.lua")
restart.disk()
now = brt(2027, 3, 15, 19, 30)
globals.ChaosAniversarioTick.onThink()
check(broadcasts[#broadcasts]:find("30 minutes", 1, true) ~= nil, "the warning")
now = brt(2027, 3, 15, 20, 0)
globals.ChaosAniversarioTick.onThink()
eq(#bossStarts, 1, "the boss called")
check(bossStarts[1].opts.healthMult == cfg.boss.healthMult and bossStarts[1].opts.rewardMult == cfg.boss.rewardMult and
	bossStarts[1].opts.goldMult == cfg.boss.goldMult and
	type(bossStarts[1].opts.onReward) == "function", "the boss options")
now = brt(2027, 3, 15, 20, 1)
globals.ChaosAniversarioTick.onThink()
eq(#bossStarts, 1, "called once")
restart.forget(gstorages) -- a crash in the middle of the fight: the one boss of the year is called again
globals.ChaosAniversarioTick.onThink()
eq(#bossStarts, 2, "a restart in the middle of the fight: called again")
local before = X.tokens(bob)
bossStarts[1].opts.onReward(bob, {})
eq(X.tokens(bob), before + cfg.boss.tokens, "the boss tokens")
local titles = X.titlesOf(bob)
check(titles and titles[1].text == cfg.boss.title, "the title")
bossStarts[1].opts.onReward(tess, {})
eq(X.titlesOf(tess), nil, "no title for testers")
restart.forget(gstorages)
globals.ChaosAniversarioTick.onThink()
eq(#bossStarts, 2, "beaten: not called again the same day after a restart")

-- staff
local staff = newPlayer(9, 99, 10)
staff.getGroup = function() return {getId = function() return 6 end} end
talks["/aniversario"].onSay(staff, "/aniversario", "off")
check(not X.open, "forced shut")
check(sent[#sent].text:find("forced shut", 1, true) ~= nil, "the status line")
-- the forced shut converts the tokens
check((bank[1] or 0) > 0 and X.tokens(alice) == 0, "alice's tokens became gold")
eq(storages["1:" .. cfg.storage.tokens], 0, "the counter is cleared")
check(npcs[X.npcId or -1] == nil and X.npcId == nil, "the Celebrant leaves")
talks["/aniversario"].onSay(staff, "/aniversario", "auto")
check(X.open, "the date decides again")
talks["/aniversario"].onSay(staff, "/aniversario", "off")
restart.forget(gstorages)
globals.ChaosAniversarioStartup.onStartup()
check(not X.open and X.force() == 2, "forced shut holds after a restart")
talks["/aniversario"].onSay(staff, "/aniversario", "auto")
check(X.open, "auto again")
eq(X.tokens(alice), 0, "the tokens do not come back")
local player0 = newPlayer(8, 40, 50)
player0.getGroup = function() return {getId = function() return 1 end} end
talks["/aniversario"].onSay(player0, "/aniversario", "off")
check(X.open, "a player cannot switch it")

-- the week ends: a character offline with tokens converts at login
storages["7:" .. cfg.storage.tokens] = 30
storages["7:" .. cfg.storage.tokenYear] = 1
now = brt(2027, 3, 22, 0, 1)
globals.ChaosAniversarioTick.onThink()
check(not X.open, "shut after a week")
check(broadcasts[#broadcasts] == cfg.messages.closed, "the closing broadcast")
eq(X.lootMult(), 1, "the loot buff gone")
eq(cb.fn(alice, monster, 1000, 1000), 1000, "the experience buff gone")
eq(ChaosEvents.dynamic.aniversario, nil, "out of the calendar")
local late = newPlayer(7, 70, 600)
players[7] = nil
local lateBank = bank[7] or 0
cevents.ChaosAniversarioLogin.onLogin(late)
eq(bank[7] - lateBank, A.tokenGold(cfg, 30, 600, hunting), "the login converts the leftover tokens")
eq(storages["7:" .. cfg.storage.tokens], 0, "and clears them")

os.time = realTime
L.override = nil
print(string.format("aniversario_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
