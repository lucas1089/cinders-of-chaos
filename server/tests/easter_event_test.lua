-- Run from the server/ folder: luajit tests/easter_event_test.lua (and lua5.3; CI runs both)
-- Ember Easter (O924, server/README.md "Ember Easter (O924)"): the shared Easter date (2027: 28 March, 2028: 16 April),
-- the config (the storage block in README "Storage keys", opcode 143 free and in chaos_constants.lua, the action id, the
-- boss file and its bands, the prizes are cosmetics the pair draws, cheap orbs only, every text has pt-BR, the client's
-- offer names), the pure rules of easter_event_core.lua (the window from Palm Sunday to the Sunday after Easter on the
-- fixed Brasilia clock, the drops by band and the daily cap, the daily egg spots, the finds, the boss clock and bands,
-- the basket, the left-over gold, the window state) and then easter_event.lua on a mocked engine: open at startup in the
-- window, the keeper placed, eggs hidden, a find once and its gift, a second finder refused, the kill drop and its cap,
-- the boss announced at 17:50 and hatched at 18:00 with its band's health, its bonus once a day, the exchange (eggs
-- taken, an owned cosmetic refused, too far from the keeper), testers refused, the event shut by /pascoa off and the
-- left-over eggs turned into gold once.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("easter_event_test", "ls", "grep", "cat")
local checks, failures = 0, 0
local function check(c, m)
	checks = checks + 1
	if not c then
		failures = failures + 1
		io.write("FAIL " .. m .. "\n")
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

dofile("data/lib/chaos_easter.lua")
local cfg = dofile("data/scripts/chaos/easter_event_config.lua")
local hunting = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
dofile("data/scripts/chaos/easter_event_core.lua")
local E = ChaosEasterEventCore

-- ---------------------------------------------------------------- the shared date
local function md(y)
	local m, d = ChaosEaster.date(y)
	return m * 100 + d
end
eq(md(2027), 328, "Easter 2027 is 28 March")
eq(md(2028), 416, "Easter 2028 is 16 April")
eq(md(2026), 405, "Easter 2026 is 5 April")
eq(md(2019), 421, "Easter 2019 is 21 April")
eq(md(2038), 425, "Easter 2038 is 25 April (the latest date)")
eq(md(2285), 322, "Easter 2285 is 22 March (the earliest date)")

-- ---------------------------------------------------------------- config
eq(cfg.storage.dropDay, 7103270, "the storage block")
check(readFile("README.md"):find("| 7103270 - 7103279 |", 1, true) ~= nil, "the block is in README Storage keys")
for k, v in pairs(cfg.storage) do
	check(v >= 7103270 and v <= 7103277, "player storage " .. k .. " inside the block")
end
for k, v in pairs(cfg.globalStorage) do
	check(v >= 7103278 and v <= 7103279, "global storage " .. k .. " inside the block")
end
for _, n in ipairs({7103240, 7103249}) do
	check(n < 7103270 - 10, "two blocks clear of the integration branch's " .. n)
end
dofile("data/scripts/chaos/chaos_constants.lua")
eq(cfg.opcode, 143, "opcode 143")
eq(ChaosOpcodes.easter, cfg.opcode, "ChaosOpcodes.easter")
eq(Chaos.storage.easter, cfg.storage.dropDay, "Chaos.storage.easter")
local sameOp = 0
for k, v in pairs(ChaosOpcodes) do
	if v == cfg.opcode then
		sameOp = sameOp + 1
	end
end
eq(sameOp, 1, "no other ChaosOpcodes value is 143")
for _, taken in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 140, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(cfg.opcode ~= taken, "not a reference or base client opcode " .. taken)
end
local scanned = 0
local f = io.popen("ls -d ../client/overlay/modules/*/")
for dir in f:lines() do
	if not dir:find("game_easter", 1, true) then
		local g = io.popen("cat " .. dir .. "*.lua 2>/dev/null")
		local text = g:read("*a")
		scanned = scanned + (text ~= "" and 1 or 0)
		g:close()
		check(not text:find("OPCODE%s*=%s*143%f[%D]") and not text:find("registerExtendedOpcode%(%s*143%f[%D]"),
			dir .. " does not use opcode 143")
	end
end
POSIX.found(scanned, "the client module scripts")
f:close()
local aidHits = 0
local scanned = 0
local s = io.popen("grep -rln '4798[0-9]' data/scripts data/lib 2>/dev/null")
for path in s:lines() do
	scanned = scanned + 1
	if not path:find("easter_event", 1, true) and not path:find("chaos_constants", 1, true) then
		aidHits = aidHits + 1
		print("action id block also in " .. path)
	end
end
POSIX.found(scanned, "the files naming 4798x (the event at least)")
s:close()
eq(aidHits, 0, "action ids 47980-47989 free")
-- the boss file
local bossFile = readFile("data/monster/monsters/chaos/easter/ancestral_egg.xml")
check(bossFile:find('<monster name="' .. cfg.boss.name .. '"', 1, true) ~= nil, "the boss file's name")
check(bossFile:find('<flag isboss="1"/>', 1, true) ~= nil, "a boss")
check(bossFile:find('<item id="' .. cfg.egg .. '"', 1, true) ~= nil, "drops ember eggs")
check(bossFile:find('head="', 1, true) and bossFile:find('body="', 1, true), "recoloured by outfit colours")
local look = tonumber(bossFile:match('<look type="(%d+)"'))
check(look and look < 3000, "a stock look, no new art")
check(readFile("data/monster/look_masks.csv"):find("\n" .. look .. ",", 1, true) ~= nil, "the look has a colour mask")
for i, b in ipairs(cfg.boss.bands) do
	check(b.from < b.to and b.level >= b.from and b.level <= b.to, "band " .. i .. " holds its level")
	check(b.health > 0 and b.damage > 0, "band " .. i .. " numbers")
	if i > 1 then
		check(b.from == cfg.boss.bands[i - 1].to + 1, "band " .. i .. " follows the one before")
		check(b.health > cfg.boss.bands[i - 1].health and b.damage > cfg.boss.bands[i - 1].damage, "band " .. i .. " is harder")
	end
end
local xmlLevel = tonumber(bossFile:match('<level min="(%d+)"'))
local mid = E.bossBand(cfg, xmlLevel)
check(mid and mid.damage == 1.0 and tonumber(bossFile:match('<health now="(%d+)"')) == mid.health,
	"the file's numbers are the band of its level, damage 1")
check(readFile("data/scripts/chaos/monster_damage.lua"):find("ChaosEasterEvent.damageMultOf", 1, true) ~= nil,
	"monster_damage.lua reads the band's damage")
-- the exchange: cosmetics the pair draws, cheap orbs, no coins
ChaosWstWearOn = true
local cosCfg = dofile("data/scripts/chaos/cosmetics_config.lua")
dofile("data/scripts/chaos/cosmetics_core.lua")
local cheap = {[29851] = true, [29856] = true, [32256] = true} -- Awakening, Upheaval, Whetstone (mainquest_model.lua)
local prizes, boxes = 0, 0
for _, o in ipairs(cfg.shop) do
	check(o.price > 0, o.key .. ": a price")
	if o.kind == "cosmetic" then
		prizes = prizes + 1
		local c = ChaosCosmeticsCore.byKey(cosCfg, o.cosmetic)
		check(c ~= nil, o.key .. ": " .. tostring(o.cosmetic) .. " is a cosmetic")
		check(c and (c.kind == "head" or c.kind == "cape" or c.kind == "footprint"), o.key .. ": a head, cape or footprint")
	elseif o.kind == "box" then
		boxes = boxes + 1
	else
		eq(o.kind, "items", o.key .. ": items")
		for _, it in ipairs(o.items) do
			check(cheap[it[1]], o.key .. ": item " .. it[1] .. " is a cheap orb")
		end
	end
end
check(prizes >= 3 and boxes == 1, "cosmetic prizes and one basket")
for _, b in ipairs(cfg.box) do
	for _, it in ipairs(b.items or {}) do
		check(cheap[it[1]], "basket item " .. it[1] .. " is a cheap orb")
	end
end
for _, o in ipairs(cfg.hunt.gift.orbs) do
	check(cheap[o.item], "the hidden egg's orb is cheap")
end
ChaosWstWearOn = nil
-- every message and offer has pt-BR
local pt = dofile("data/scripts/chaos/i18n_strings.lua")
pt = pt["pt-BR"]
for k, v in pairs(cfg.messages) do
	check(pt[v] ~= nil, "message " .. k .. " has pt-BR")
end
for _, o in ipairs(cfg.shop) do
	check(pt[o.name] ~= nil, "offer " .. o.key .. " has pt-BR")
end
check(pt[cfg.calendar.name] ~= nil and pt[cfg.calendar.description] ~= nil, "the calendar entry has pt-BR")
-- the client names every offer key (game_easter easterlogic.lua NAMES)
local logic = readFile("../client/overlay/modules/game_easter/easterlogic.lua")
for _, o in ipairs(cfg.shop) do
	check(logic:find("\n  " .. o.key .. " = function", 1, true) ~= nil, "the client names offer " .. o.key)
end
check(logic:find("L.OPCODE = " .. cfg.opcode, 1, true) ~= nil, "the client's opcode")
-- the keeper
check(readFile("data/npc/" .. cfg.npc.name .. ".xml"):find('script="easter_keeper.lua"', 1, true) ~= nil, "the keeper's XML")
check(readFile("data/npc/scripts/easter_keeper.lua"):find("cfg.opcode", 1, true) ~= nil, "the keeper opens the window")
check(readFile("sql/chaos_easter_finds.sql"):find("chaos_easter_finds", 1, true) ~= nil, "the finds table")

-- ---------------------------------------------------------------- the core: time
-- UTC timestamps without the host's zone
local function utc(y, m, d, h, mi)
	return E.civilDays(y, m, d) * 86400 + (h or 0) * 3600 + (mi or 0) * 60
end
eq(E.civilDays(1970, 1, 1), 0, "the epoch")
eq(ChaosTimezone.gameOffsetMinutes(), -180, "the game clock is Brasilia (timezone_config.lua)")
eq(cfg.utcOffsetMinutes, nil, "the event reads the game clock, no offset of its own")
eq(E.civilDays(2000, 3, 1), 11017, "a leap year")
eq(utc(2027, 3, 21, 3), 1805598000, "21 March 2027 03:00 UTC")
local s27, e27 = E.windowOf(cfg, 2027)
eq(s27, utc(2027, 3, 21, 3), "2027 opens Palm Sunday 21 March 00:00 Brasilia (03:00 UTC)")
eq(e27, utc(2027, 4, 5, 3) - 1, "2027 shuts 4 April 23:59:59 Brasilia")
local s28, e28 = E.windowOf(cfg, 2028)
eq(s28, utc(2028, 4, 9, 3), "2028 opens Palm Sunday 9 April")
eq(e28, utc(2028, 4, 24, 3) - 1, "2028 shuts 23 April 23:59:59 Brasilia")
check(not E.inWindow(cfg, s27 - 1), "20 March 2027 23:59:59 Brasilia is outside")
check(E.inWindow(cfg, s27), "the first second inside")
check(E.inWindow(cfg, utc(2027, 3, 28, 15)), "Easter Sunday 2027 inside")
check(E.inWindow(cfg, e27), "the last second inside")
check(not E.inWindow(cfg, e27 + 1), "5 April 2027 00:00 Brasilia is outside")
check(not E.inWindow(cfg, utc(2027, 4, 10, 12)), "10 April 2027 outside")
check(E.inWindow(cfg, utc(2028, 4, 10, 12)), "10 April 2028 inside")
check(not E.inWindow(cfg, utc(2028, 4, 1, 12)), "1 April 2028 outside")
check(not E.inWindow(cfg, utc(2026, 12, 8, 12)), "December outside")
eq(E.dayKey(cfg, utc(2027, 3, 22, 2, 59)), 20270321, "02:59 UTC is still the 21st in Brasilia")
eq(E.dayKey(cfg, utc(2027, 3, 22, 3)), 20270322, "03:00 UTC starts the 22nd")
check(E.isOpen(cfg, utc(2027, 3, 28, 12), 0), "open in the window")
check(not E.isOpen(cfg, utc(2027, 7, 1, 12), 0), "shut outside")
check(E.isOpen(cfg, utc(2027, 7, 1, 12), 1), "forced open")
check(not E.isOpen(cfg, utc(2027, 3, 28, 12), 2), "forced shut")
check(not E.isOpen({enabled = false}, utc(2027, 3, 28, 12), 1), "the switch")
eq(E.forceOf(" ON "), 1, "on")
eq(E.forceOf("off"), 2, "off")
eq(E.forceOf("auto"), 0, "auto")
eq(E.forceOf("maybe"), nil, "unknown")
eq(E.lastEndedYear(cfg, utc(2027, 3, 1, 12)), 2026, "before the 2027 window: 2026's")
eq(E.lastEndedYear(cfg, utc(2027, 3, 28, 12)), 2026, "inside it: still 2026's")
eq(E.lastEndedYear(cfg, utc(2027, 4, 6, 12)), 2027, "after it: 2027's")

-- ---------------------------------------------------------------- the core: eggs
eq(E.dropChance(cfg, 100), 0.25, "early band")
eq(E.dropChance(cfg, 500), 0.35, "mid band")
eq(E.dropChance(cfg, 2400), 0.45, "late band")
local kills = {{100, 1574}, {500, 1211}, {1000, 938}, {2000, 802}} -- gold_faucets_balance_config.lua huntKills
for _, k in ipairs(kills) do
	local perHour = k[2] * E.dropChance(cfg, k[1]) / 100
	check(perHour >= 3 and perHour <= 5, "about 4 eggs an hour at " .. k[1] .. ": " .. perHour)
end
local base = {level = 100, poolLevel = 100, summon = false, boss = false, count = 0, sameDay = true}
local function with(k, v)
	local t = {}
	for a, b in pairs(base) do t[a] = b end
	t[k] = v
	return t
end
check(E.dropRoll(cfg, base, 2500), "the top roll that hits at 0.25%")
eq(select(2, E.dropRoll(cfg, base, 2501)), "miss", "one above misses")
eq(select(2, E.dropRoll(cfg, with("summon", true), 1)), "summon or boss", "a summon")
eq(select(2, E.dropRoll(cfg, with("boss", true), 1)), "summon or boss", "a boss")
eq(select(2, E.dropRoll(cfg, with("poolLevel", 0), 1)), "no hunt monster", "not a pool monster")
eq(select(2, E.dropRoll(cfg, with("level", 1), 1)), "level", "a low killer")
eq(select(2, E.dropRoll(cfg, with("count", cfg.drop.dailyCap), 1)), "cap", "the daily cap")
check(E.dropRoll(cfg, {level = 100, poolLevel = 100, count = cfg.drop.dailyCap, sameDay = false}, 1), "a new day")
-- spots: perTown a town, different the next day, every id unique and inside the list
local total = 0
for _, t in ipairs(cfg.hunt.towns) do
	total = total + #t.spots
	check(#t.spots >= cfg.hunt.perTown, "town " .. t.town .. " has enough spots")
	for _, sp in ipairs(t.spots) do
		check(math.abs(sp[1]) <= 10 and math.abs(sp[2]) <= 10, "spot near the temple of town " .. t.town)
	end
end
local d1, d2 = E.todaySpots(cfg, 20270321), E.todaySpots(cfg, 20270322)
eq(#d1, #cfg.hunt.towns * cfg.hunt.perTown, "perTown spots a town")
local ids, differ = {}, false
for i, sp in ipairs(d1) do
	check(not ids[sp.id] and sp.id >= 1 and sp.id <= total, "spot id " .. sp.id)
	ids[sp.id] = true
	if sp.id ~= d2[i].id then
		differ = true
	end
end
check(differ, "the spots turn with the day")
eq(E.todaySpots(cfg, 20270321)[1].id, d1[1].id, "the same day, the same spots")
check(E.canFind(cfg, 100, -1, -1, 20270321, nil), "a first find")
eq(select(2, E.canFind(cfg, 1, -1, -1, 20270321, nil)), "level", "too low")
eq(select(2, E.canFind(cfg, 100, -1, -1, 20270321, true)), "taken", "found first by another")
eq(select(2, E.canFind(cfg, 100, 20270321, cfg.hunt.perDay, 20270321, nil)), "cap", "the daily cap")
check(E.canFind(cfg, 100, 20270320, cfg.hunt.perDay, 20270321, nil), "yesterday's finds do not count")
eq(E.lerp(hunting, 100), 164000, "the curve at 100")
eq(E.giftGold(cfg, 100, hunting), math.floor(164000 * cfg.hunt.gift.goldHours + 0.5), "the gift gold")
local all = E.rollGift(cfg, 500, hunting, function(a) return a end)
eq(all.eggs, cfg.hunt.gift.eggs, "the gift's eggs")
eq(#all.orbs, 1, "the orb hits")
eq(#E.rollGift(cfg, 500, hunting, function(a, b) return b end).orbs, 0, "and misses")
eq(E.leftoverGold(cfg, 100, 500, hunting), math.floor(100 * 1197000 * cfg.leftover.goldHours + 0.5), "left-over gold")

-- ---------------------------------------------------------------- the core: boss
eq(E.bossBand(cfg, 100).level, 150, "band of 100")
eq(E.bossBand(cfg, 2500).level, 2000, "band of 2500")
eq(E.bossBand(cfg, 10), nil, "no band below 50")
local day = 20270321
eq(E.bossClock(cfg, utc(2027, 3, 21, 20, 49), nil), nil, "17:49 Brasilia: nothing")
eq(E.bossClock(cfg, utc(2027, 3, 21, 20, 50), nil), "announce", "17:50: announce")
eq(E.bossClock(cfg, utc(2027, 3, 21, 21, 0), nil), "spawn", "18:00: hatch")
eq(E.bossClock(cfg, utc(2027, 3, 21, 21, 29), nil), "spawn", "a restart at 18:29 still hatches")
eq(E.bossClock(cfg, utc(2027, 3, 21, 21, 30), nil), nil, "18:30: too late")
eq(E.bossClock(cfg, utc(2027, 3, 21, 21, 5), day), nil, "not twice a day")
eq(E.bossClock(cfg, utc(2027, 3, 22, 21, 5), day), "spawn", "the next day again")
local hunts = {
	{i = "a", n = "Low", l = {20, 80}, a = {x = 1, y = 1, z = 7}},
	{i = "b", n = "Mid", l = {300, 600}, a = {x = 2, y = 2, z = 7}},
	{i = "c", n = "Top", l = {1500, 0}, a = {x = 3, y = 3, z = 7}},
	{i = "d", n = "Nowhere", l = {300, 600}}
}
local function names(list)
	local out = {}
	for _, h in ipairs(list) do out[#out + 1] = h.n end
	return table.concat(out, ",")
end
eq(names(E.huntsOf(cfg.boss.bands[1], hunts)), "Low", "band 1 overlaps 20-80")
eq(names(E.huntsOf(cfg.boss.bands[2], hunts)), "Mid", "band 2, a hunt without an arrival skipped")
eq(names(E.huntsOf(cfg.boss.bands[3], hunts)), "", "band 3: none")
eq(names(E.huntsOf(cfg.boss.bands[4], hunts)), "Top", "an open top band")
-- the exchange and the basket
local ears, orbs = E.offer(cfg, "ears"), E.offer(cfg, "awakening")
check(ears and orbs and E.offer(cfg, "nope") == nil, "offers by key")
check(E.buyCheck(orbs, orbs.price, false), "enough eggs")
eq(select(2, E.buyCheck(orbs, orbs.price - 1, false)), "eggs", "too few")
eq(select(2, E.buyCheck(ears, 9999, true)), "owned", "an owned cosmetic")
local first = E.rollBox(cfg, function(a) return a end, function() return false end)
eq(first.kind, "items", "the lowest roll: the first row")
local last = E.rollBox(cfg, function(a, b) return b end, function() return false end)
eq(last.kind, "cosmetic", "the top roll: a cosmetic")
eq(last.cosmetic, cfg.shop[#cfg.shop] and "foot_petal", "the last free cosmetic of the shop")
local fall = E.rollBox(cfg, function(a, b) return b end, function() return true end)
check(fall.kind == "eggs" and fall.eggs == cfg.boxFallbackEggs, "all owned: eggs instead")
local sum = 0
for _, b in ipairs(cfg.box) do sum = sum + b.weight end
eq(sum, 100, "basket weights in percent")
-- the window state
local st = E.state(cfg, {t = utc(2027, 3, 25, 12), open = true, eggs = 42, dropCount = 3, findCount = 1,
	boss = {name = "Mid", from = 250, to = 749, stage = "soon"}, owned = {head_swift_ears = true}})
eq(st.o, 1, "state open")
eq(table.concat(st.w, "/"), "21/3/4/4/2027", "the window's dates")
eq(st.e, 42, "eggs")
check(st.d == 3 and st.dm == cfg.drop.dailyCap and st.f == 1 and st.fm == cfg.hunt.perDay, "counts")
eq(st.b.n, "Mid", "the boss line")
eq(#st.of, #cfg.shop, "every offer")
eq(st.of[1].o, 1, "an owned cosmetic marked")
eq(E.state(cfg, {t = utc(2027, 6, 1, 12)}).w[5], 2028, "after the window: next year's dates")

-- ---------------------------------------------------------------- the engine on a mock
local storages, gstorages, bank, sent, effects, opsent = {}, {}, {}, {}, {}, {}
local dbRows, queries = {}, {}
local now = utc(2027, 3, 21, 12) -- 09:00 Brasilia, Palm Sunday
local realTime = os.time
os.time = function(t) if t then return realTime(t) end return now end
local function P(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function(self, e) effects[#effects + 1] = e end}
end
Position = P
MESSAGE_EVENT_ADVANCE, MESSAGE_STATUS_WARNING, MESSAGE_INFO_DESCR = 19, 20, 21
CONST_ME_GIFT_WRAPS, CONST_ME_POFF, CONST_ME_FIREWORK_RED = 151, 3, 166
local ground = {} -- "x:y:z" -> list of items
local function key(p) return p.x .. ":" .. p.y .. ":" .. p.z end
local function newItem(id, count, pos)
	local it = {id = id, count = count, pos = pos, attrs = {}}
	function it:getId() return self.id end
	function it:getActionId() return self.aid or 0 end
	function it:setActionId(a) self.aid = a end
	function it:setCustomAttribute(k, v) self.attrs[k] = v end
	function it:getCustomAttribute(k) return self.attrs[k] end
	function it:getPosition() return P(self.pos.x, self.pos.y, self.pos.z) end
	function it:remove()
		local list = ground[key(self.pos)] or {}
		for i, o in ipairs(list) do
			if o == self then table.remove(list, i) break end
		end
		self.removed = true
	end
	return it
end
Game = {
	getStorageValue = function(k) return gstorages[k] or -1 end,
	setStorageValue = function(k, v) gstorages[k] = v end,
	createItem = function(id, count, pos)
		local it = newItem(id, count, pos)
		local k = key(pos)
		ground[k] = ground[k] or {}
		table.insert(ground[k], it)
		return it
	end,
	getPlayers = function() return {} end
}
Tile = function(p)
	return {getItemById = function(self, id)
		for _, it in ipairs(ground[key(p)] or {}) do
			if it.id == id then return it end
		end
	end}
end
local temples = {[1] = {x = 1000, y = 1000, z = 7}, [2] = {x = 2000, y = 2000, z = 7}, [4] = {x = 3000, y = 3000, z = 7},
	[5] = {x = 4000, y = 4000, z = 7}}
Town = function(id)
	local t = temples[id]
	return t and {getTemplePosition = function() return P(t.x, t.y, t.z) end} or nil
end
local npcRemoved = 0
ChaosNpcPlace = {place = function(name, temple, offsets)
	local n = {name = name, pos = P(temple.x + offsets[1][1], temple.y + offsets[1][2], temple.z)}
	function n:getPosition() return self.pos end
	function n:remove() npcRemoved = npcRemoved + 1 end
	return n
end}
ChaosSpawnTile = {find = function(pos) return {x = pos.x, y = pos.y, z = pos.z} end}
local players = {}
local function newPlayer(id, account, level, o)
	o = o or {}
	local p = {id = id, account = account, level = level, items = {[cfg.egg] = o.eggs or 0}, tester = o.tester,
		pos = P(temples[2].x + cfg.npc.offsets[1][1] + 1, temples[2].y + cfg.npc.offsets[1][2], 7)}
	function p:getId() return self.id end
	function p:getGuid() return 100 + self.id end
	function p:getName() return "P" .. self.id end
	function p:getAccountId() return self.account end
	function p:getLevel() return self.level end
	function p:getPosition() return self.pos end
	function p:getStorageValue(k) return storages[self.id .. ":" .. k] or -1 end
	function p:setStorageValue(k, v) storages[self.id .. ":" .. k] = v end
	function p:getBankBalance() return bank[self.id] or 0 end
	function p:setBankBalance(v) bank[self.id] = v end
	function p:getItemCount(id) return self.items[id] or 0 end
	function p:removeItem(id, n)
		if (self.items[id] or 0) < n then return false end
		self.items[id] = self.items[id] - n
		return true
	end
	function p:sendTextMessage(t, text) sent[#sent + 1] = {id = self.id, text = text} end
	function p:registerEvent() end
	function p:getGroup() return {getId = function() return o.group or 1 end} end
	players[id] = p
	return p
end
Player = function(x)
	if type(x) == "table" then return x end
	return players[x] or players[(x or 0) - 100]
end
Chaos.t = function(player, k, ...)
	if select("#", ...) > 0 then return string.format(k, ...) end
	return k
end
Chaos.isTester = function(player) return player.tester == true end
Chaos.broadcast = function(t, text, ...)
	sent[#sent + 1] = {id = 0, text = select("#", ...) > 0 and string.format(text, ...) or text}
end
Chaos.giveOrInbox = function(player, id, n)
	player.items[id] = (player.items[id] or 0) + n
	return n, 0
end
Chaos.send = function(player, op, action, data)
	opsent[#opsent + 1] = {id = player.id, op = op, action = action, data = data}
	return true
end
Chaos.decode = function(buffer)
	if buffer == "REFRESH" then return {action = "refresh", data = {}} end
	local k = buffer and buffer:match("^BUY:(.+)$")
	if k then return {action = "buy", data = {k = k}} end
	return nil
end
Chaos.scaleHealth = function(hp) return hp end
Chaos.heal = function(m, n) m.health = m.health + n end
ItemType = function(id) return {getName = function() return "item " .. id end} end
local monsters, nextCid = {}, 5000
Game.createMonster = function(name, pos)
	nextCid = nextCid + 1
	local m = {cid = nextCid, name = name, pos = pos, health = 100, maxHealth = 100, damage = {}}
	function m:getId() return self.cid end
	function m:getPosition() return P(self.pos.x, self.pos.y, self.pos.z) end
	function m:remove() monsters[self.cid] = nil end
	function m:registerEvent(n) self.event = n end
	function m:setMaxHealth(v) self.maxHealth = v end
	function m:getHealth() return self.health end
	function m:getDamageMap() return self.damage end
	monsters[nextCid] = m
	return m
end
Monster = function(cid) return monsters[cid] end
ChaosHuntTeleports = {ports = function() return hunts end}
db = {
	query = function(q)
		queries[#queries + 1] = q
		local d, sp = q:match("VALUES %((%d+), (%d+), ")
		if d then dbRows[d .. ":" .. sp] = true end
		return true
	end,
	storeQuery = function() return false end
}
result = {getNumber = function() return 0 end, next = function() return false end, free = function() end}
local actions, cevents, globals, callbacks, talks = {}, {}, {}, {}, {}
function Action()
	local a = {}
	function a:aid(i) self.actionId = i end
	function a:register() actions[#actions + 1] = self end
	return a
end
function CreatureEvent(name)
	local e = {name = name}
	function e:type(t) self.t = t end
	function e:register() cevents[self.name] = self end
	return e
end
function GlobalEvent(name)
	local g = {name = name}
	function g:interval(ms) self.ms = ms end
	function g:register() globals[self.name] = self end
	return g
end
function TalkAction(...)
	local t = {words = {...}}
	function t:separator() end
	function t:register() talks[#talks + 1] = self end
	return t
end
EventCallback = {register = function(self, index) callbacks[#callbacks + 1] = {fn = self.onDropLoot, index = index} end}
local cosmeticOwned, granted = {}, {}
ChaosCosmetics = {
	owns = function(account, k) return cosmeticOwned[account .. ":" .. k] == true end,
	grant = function(account, k, source)
		cosmeticOwned[account .. ":" .. k] = true
		granted[#granted + 1] = {account, k, source}
		return true
	end
}
ChaosLoot = {poolLevelOf = function(m) return m.poolLevel end}
ChaosEvents = {dynamic = {}}
local realPrint = print
local logged = {}
print = function(text) logged[#logged + 1] = tostring(text) end
local okLoad, err = pcall(dofile, "data/scripts/chaos/easter_event.lua")
print = realPrint
check(okLoad, "easter_event.lua loads: " .. tostring(err))
local X = ChaosEasterEvent
eq(#actions, 1, "the hidden egg's action")
eq(actions[1] and actions[1].actionId, cfg.aid.hidden, "on the action id")
check(cevents.ChaosEasterLogin and cevents.ChaosEasterBossDeath and cevents.ChaosEasterOpcode, "the events")
eq(cevents.ChaosEasterOpcode.t, "extendedopcode", "an opcode event")
check(globals.ChaosEasterStartup and globals.ChaosEasterTick, "startup and the tick")
eq(globals.ChaosEasterTick.ms, cfg.tickSeconds * 1000, "the tick interval")
eq(#callbacks, 1, "one loot callback")
eq(#talks, 1, "one talkaction")
eq(talks[1].words[1], "/pascoa", "the staff command, no player command")
check(ChaosAdminPending["events.easter"] and ChaosAdminHooks.ember_easter, "the admin panel and the event hook")
print = function(text) logged[#logged + 1] = tostring(text) end
globals.ChaosEasterStartup.onStartup()
check(X.open == true, "open at startup inside the window")
check(X.npc ~= nil, "Ovidia placed")
check(ChaosEvents.dynamic.easter and ChaosEvents.dynamic.easter.name == cfg.calendar.name, "the calendar entry")
local today = E.dayKey(cfg, now)
local hidden = 0
for _ in pairs(X.eggs) do hidden = hidden + 1 end
eq(hidden, #E.todaySpots(cfg, today), "every spot of the day hides an egg")

-- the egg hunt
local spot = E.todaySpots(cfg, today)[1]
local t = temples[spot.town]
local eggItem = ground[key({x = t.x + spot.dx, y = t.y + spot.dy, z = t.z})][1]
check(eggItem and eggItem.id == cfg.hiddenEgg and eggItem.aid == cfg.aid.hidden, "the hidden egg on its spot")
local use = actions[1].onUse
local a1 = newPlayer(1, 10, 100)
use(a1, eggItem)
eq(a1.items[cfg.egg], cfg.hunt.gift.eggs, "the finder's eggs")
eq(bank[1], E.giftGold(cfg, 100, hunting), "the gift gold in the bank")
check(eggItem.removed, "the egg is gone")
check(dbRows[today .. ":" .. spot.id], "the find is stored")
eq(a1:getStorageValue(cfg.storage.findCount), 1, "one find counted")
check(opsent[#opsent].action == "state" and opsent[#opsent].data.f == 1, "the window is told")
local a2 = newPlayer(2, 20, 100)
use(a2, eggItem)
eq(a2.items[cfg.egg], 0, "a second finder gets nothing")
eq(sent[#sent].text, cfg.messages.taken, "told it was taken")
-- a stale egg of yesterday
local old = Game.createItem(cfg.hiddenEgg, 1, P(1, 1, 7))
old:setActionId(cfg.aid.hidden)
old:setCustomAttribute("easterDay", today - 1)
old:setCustomAttribute("easterSpot", spot.id)
use(a2, old)
eq(sent[#sent].text, cfg.messages.stale, "a cold egg")
check(old.removed, "and removed")
-- the cap of finds a day
local found = 1
for _, sp in ipairs(E.todaySpots(cfg, today)) do
	local e = X.eggs[sp.id]
	if e and found < cfg.hunt.perDay + 1 then
		local it = ground[key(e.pos)][1]
		use(a1, it)
		found = found + 1
	end
end
eq(a1:getStorageValue(cfg.storage.findCount), cfg.hunt.perDay, "the daily cap of finds")
eq(sent[#sent].text, string.format(cfg.messages.findCap, cfg.hunt.perDay), "told the cap")
-- testers
local t9 = newPlayer(9, 90, 300, {tester = true})
local anyEgg
for _, e in pairs(X.eggs) do anyEgg = ground[key(e.pos)][1] end
use(t9, anyEgg)
eq(sent[#sent].text, cfg.messages.testers, "a tester finds nothing")
eq(t9.items[cfg.egg], 0, "no eggs for a tester")
-- the next day the spots hide again
now = now + 86400
globals.ChaosEasterTick.onThink(1000)
eq(X.eggDay, E.dayKey(cfg, now), "a new day's eggs")

-- the kill drop
local function newMonster(poolLevel, o)
	o = o or {}
	local m = {cid = 900 + poolLevel, poolLevel = poolLevel, master = o.master}
	function m:getId() return self.cid end
	function m:getMaster() return self.master end
	function m:getType() return {isBoss = function() return o.boss == true end} end
	return m
end
local function corpse(owner)
	return {getCorpseOwner = function() return owner.id end, getPosition = function() return P(500, 500, 7) end}
end
local drop = callbacks[1].fn
local realRandom = math.random
math.random = function(a, b) if b then return a end return 0 end -- every roll hits
local k1 = newPlayer(3, 30, 300)
drop(newMonster(300), corpse(k1))
eq(#(ground["500:500:7"] or {}), 1, "an ember egg on the ground")
eq(ground["500:500:7"][1].id, cfg.egg, "the ember egg")
eq(k1:getStorageValue(cfg.storage.dropCount), 1, "counted for the corpse owner")
drop(newMonster(300), corpse(k1))
eq(#ground["500:500:7"], 1, "one roll a monster")
drop(newMonster(301, {boss = true}), corpse(k1))
drop(newMonster(302, {master = {}}), corpse(k1))
eq(#ground["500:500:7"], 1, "no egg from a boss or a summon")
storages["3:" .. cfg.storage.dropCount] = cfg.drop.dailyCap
drop(newMonster(303), corpse(k1))
eq(#ground["500:500:7"], 1, "the daily cap")
drop(newMonster(304), corpse(t9))
eq(#ground["500:500:7"], 1, "no egg for a tester")
math.random = function(a, b) if b then return b end return 0.99 end
storages["3:" .. cfg.storage.dropCount] = 0
drop(newMonster(305), corpse(k1))
eq(#ground["500:500:7"], 1, "a miss")

-- the boss
local restart = dofile("tests/lib/restart.lua")
restart.disk()
math.random = function(a, b) if b then return a + 1 <= b and a + 1 or a end return 0 end -- band 2, the first hunt
local bossDay = E.dayKey(cfg, now)
now = E.civilDays(2027, 3, 22) * 86400 + 20 * 3600 + 50 * 60 -- 17:50 Brasilia on the 22nd
globals.ChaosEasterTick.onThink(1000)
check(sent[#sent].text:find("hatches in " .. cfg.boss.announceMinutes .. " minutes at Mid", 1, true) ~= nil,
	"announced 10 minutes before: " .. sent[#sent].text)
now = now + 600
globals.ChaosEasterTick.onThink(1000)
local boss = X.boss and monsters[X.boss.cid]
check(boss ~= nil and boss.name == cfg.boss.name, "hatched at 18:00")
eq(boss and boss.maxHealth, cfg.boss.bands[2].health, "with its band's health")
eq(boss and boss.health, cfg.boss.bands[2].health, "full")
eq(gstorages[cfg.globalStorage.bossDay], E.dayKey(cfg, now), "the day stored")
eq(X.damageMultOf(boss), cfg.boss.bands[2].damage, "its band's damage")
eq(X.damageMultOf({getId = function() return 1 end}), 1, "nothing for another monster")
check(sent[#sent].text:find("hatched at Mid", 1, true) ~= nil, "the hatch is broadcast")
-- a crash in the middle of the fight takes the egg with it: it hatches again
do
	restart.forget(gstorages)
	X.boss = nil
	globals.ChaosEasterTick.onThink(1000)
	boss = X.boss and monsters[X.boss.cid]
	check(boss ~= nil, "a restart in the middle of the fight: the egg hatches again")
end
-- killed by two players: the bonus once a day
local h1, h2 = newPlayer(11, 110, 500), newPlayer(12, 120, 500)
boss.damage = {[11] = {total = 100}, [12] = {total = 50}}
cevents.ChaosEasterBossDeath.onDeath(boss)
eq(h1.items[cfg.egg], cfg.boss.bonusEggs, "the bonus for the first")
eq(h2.items[cfg.egg], cfg.boss.bonusEggs, "and the second")
eq(X.boss, nil, "the boss is gone")
cevents.ChaosEasterBossDeath.onDeath(boss)
eq(h1.items[cfg.egg], cfg.boss.bonusEggs, "once a day")
now = now + 120
globals.ChaosEasterTick.onThink(1000)
eq(X.boss, nil, "not again the same day")
restart.forget(gstorages)
globals.ChaosEasterTick.onThink(1000)
eq(X.boss, nil, "slain: not again the same day after a restart either")
-- the next day: the egg crumbles after its time
now = now + 86400 - 120
globals.ChaosEasterTick.onThink(1000)
check(X.boss ~= nil, "the next day's egg")
now = now + cfg.boss.stayMinutes * 60
globals.ChaosEasterTick.onThink(1000)
eq(X.boss, nil, "crumbles after its time")
eq(tonumber(restart.rows["chaos_event_easter_boss"]), E.dayKey(cfg, now), "a crumbled egg is over for the day too")
eq(sent[#sent].text, cfg.messages.crumbled, "told")
math.random = realRandom

-- the exchange through the opcode
local op = cevents.ChaosEasterOpcode.onExtendedOpcode
local b = newPlayer(5, 50, 600, {eggs = 20})
op(b, cfg.opcode, "REFRESH")
eq(opsent[#opsent].action, "state", "the state answers a refresh")
eq(opsent[#opsent].data.e, 20, "with the eggs")
op(b, cfg.opcode, "BUY:awakening")
eq(b.items[cfg.egg], 20 - E.offer(cfg, "awakening").price, "the eggs taken")
eq(b.items[29851], 3, "the orbs given")
op(b, cfg.opcode, "BUY:ears")
eq(b.items[cfg.egg], 12, "too few eggs for the ears: nothing taken")
eq(sent[#sent].text, string.format(cfg.messages.eggs, E.offer(cfg, "ears").price, 12), "told the price")
b.items[cfg.egg] = 500
op(b, cfg.opcode, "BUY:ears")
eq(granted[1] and granted[1][2], "head_swift_ears", "the ears granted")
eq(granted[1] and granted[1][3], "easter", "with the event as the source")
op(b, cfg.opcode, "BUY:ears")
eq(#granted, 1, "not twice")
eq(b.items[cfg.egg], 500 - E.offer(cfg, "ears").price, "an owned cosmetic costs nothing")
math.random = function(a, b) if b then return a end return 0 end
op(b, cfg.opcode, "BUY:basket")
eq(b.items[29851], 3 + 4, "the basket's first row")
math.random = realRandom
b.pos = P(1, 1, 7)
local before = b.items[cfg.egg]
op(b, cfg.opcode, "BUY:awakening")
eq(b.items[cfg.egg], before, "too far from Ovidia")
eq(sent[#sent].text, cfg.messages.far, "told where she is")
local nOps = #opsent
op(t9, cfg.opcode, "REFRESH")
eq(#opsent, nOps, "a tester gets no window")

-- staff and the end
local talk = talks[1].onSay
local player1 = newPlayer(20, 200, 10, {group = 1})
local nSent = #sent
eq(talk(player1, "/pascoa", "off"), true, "a player's /pascoa is plain chat")
eq(#sent, nSent, "and does nothing")
local gm = newPlayer(21, 210, 10, {group = 5})
talk(gm, "/pascoa", "off")
check(X.open == false, "forced shut")
check(npcRemoved == 1 and X.npc == nil, "Ovidia leaves")
eq(next(X.eggs), nil, "the hidden eggs are gone")
check(ChaosEvents.dynamic.easter == nil, "off the calendar")
local found2
for _, m in ipairs(sent) do
	if m.text == cfg.messages.closed then found2 = true end
end
check(found2, "the end is broadcast")
-- left-over eggs: once
local lo = newPlayer(30, 300, 500, {eggs = 40})
local gold = X.convert(lo, now)
eq(gold, 0, "forced shut inside the window: the eggs wait")
restart.forget(gstorages)
eq(X.force(), 2, "/pascoa off holds after a restart")
now = E.civilDays(2027, 4, 6) * 86400 + 12 * 3600
gstorages[cfg.globalStorage.force] = 0
gold = X.convert(lo, now)
eq(gold, E.leftoverGold(cfg, 40, 500, hunting), "after the window: the eggs turn into gold")
eq(lo.items[cfg.egg], 0, "the eggs are taken")
eq(bank[30], gold, "into the bank")
lo.items[cfg.egg] = 5
eq(X.convert(lo, now), 0, "once a year")
cevents.ChaosEasterLogin.onLogin(lo)
eq(lo.items[cfg.egg], 5, "the login does not convert twice")
talk(gm, "/pascoa", "on")
check(X.open == true, "forced open")
check(X.status():find("forced open", 1, true) ~= nil, "the status says so")
talk(gm, "/pascoa", "auto")
check(X.open == false, "auto: the window decides (April 6 is outside)")
print = realPrint
os.time = realTime

print(string.format("easter event: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
