-- Run from the server/ folder: luajit tests/carnaval_test.lua (and lua5.3; CI runs both)
-- The Ember Carnival (O923, server/README.md "Ember Carnival (O923)", docs/CARNAVAL.md): the config and constants (the
-- opcode and the storage block are free, the README rows, the shop's cosmetics exist and are head pieces or capes, the
-- items cheap orbs, every message has pt-BR, the client names the opcode and every offer), the pure rules of
-- carnaval_core.lua (Easter and Carnival Tuesday 2026-2029, the window in Brasilia time, the forced state, the Brasilia
-- day, the parade clock, route, column and winners, the gift and expiry gold, the revelers' bands and respawn rule, the
-- damage shares, the shop, the client state), then carnaval.lua on a mocked engine: open at startup in the window, King
-- Momo placed, a respawn turned into a recoloured reveler, its fall pays confete, the parade at 20:00 walks and pays the
-- followers once a day, the exchange and the fireworks, the event shuts (revelers and King Momo gone) and the leftover
-- confete turns into bank gold.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("carnaval_test", "ls")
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
	local f = io.open(p, "r")
	if not f then
		return nil
	end
	local s = f:read("*a")
	f:close()
	return s
end

dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/carnaval_config.lua")
local hunting = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
dofile("data/scripts/chaos/carnaval_core.lua")
local K = ChaosCarnavalCore

-- ---------------------------------------------------------------- config and constants
eq(cfg.enabled, true, "on: it runs in its window only")
eq(ChaosOpcodes.carnaval, 134, "opcode in chaos_constants.lua")
eq(cfg.opcode, ChaosOpcodes.carnaval, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "carnaval" then
		check(op ~= 134, "opcode 134 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 134, "134 is a reserved opcode " .. op)
end
eq(Chaos.storage.carnaval, cfg.storage.base, "storage block")
eq(cfg.storage.base, 7103260, "storage base")
eq(cfg.storage.last, 7103269, "storage last")
for _, k in ipairs({"giftDay", "confete", "season", "fireworks"}) do
	check(cfg.storage[k] >= cfg.storage.base and cfg.storage[k] < cfg.storage.last, k .. " inside the block")
end
eq(cfg.globalStorage.force, cfg.storage.last, "the forced state is the block's last key")
for name, v in pairs(Chaos.storage) do
	if name ~= "carnaval" and type(v) == "number" then
		check(v < 7103260 or v > 7103269, "storage block 7103260-7103269 also used by " .. name)
	end
end
local readme = readFile("README.md")
check(readme:find("| 7103260 - 7103269 | Ember Carnival", 1, true) ~= nil, "README storage row")
check(readme:find("Ember Carnival (O923)", 1, true) ~= nil, "README section")
check(readme:find("The Ember Carnival (O923) took **134**", 1, true) ~= nil, "README opcode line")
-- the client names opcode 134 and every offer; no other client module registers it
local logic = readFile("../client/overlay/modules/game_carnaval/carnavallogic.lua")
check(logic ~= nil, "client logic file")
if logic then
	check(logic:find("OPCODE = 134", 1, true) ~= nil, "client opcode 134")
	for _, o in ipairs(cfg.shop) do
		check(logic:find(o.key .. " = ", 1, true) ~= nil, "client names the offer " .. o.key)
	end
end
local scanned = 0
local mods = io.popen("ls ../client/overlay/modules/*/*.lua 2>/dev/null")
for path in mods:lines() do
	scanned = scanned + 1
	if not path:find("game_carnaval", 1, true) then
		local text = readFile(path) or ""
		check(not text:find("OPCODE = 134", 1, true) and not text:find("registerExtendedOpcode(134", 1, true),
			path .. " does not take opcode 134")
	end
end
POSIX.found(scanned, "the client module scripts")
mods:close()
-- the shop: pair 83 wear (head pieces and a cape), cheap orbs, fireworks; no coins
ChaosWstWearOn = true
local cosCfg = dofile("data/scripts/chaos/cosmetics_config.lua")
dofile("data/scripts/chaos/cosmetics_core.lua")
local cheap = {[29851] = true, [29856] = true, [32256] = true} -- Awakening, Upheaval, Whetstone (mainquest_model.lua)
local kinds = {}
for _, o in ipairs(cfg.shop) do
	check(o.price > 0, o.key .. ": a price")
	kinds[o.kind] = (kinds[o.kind] or 0) + 1
	if o.kind == "cosmetic" then
		local c = ChaosCosmeticsCore.byKey(cosCfg, o.cosmetic)
		check(c ~= nil, o.key .. ": " .. o.cosmetic .. " is a cosmetic")
		check(c and (c.kind == "head" or c.kind == "cape"), o.key .. ": a head piece or a cape")
	elseif o.kind == "fireworks" then
		check(o.charges > 0, o.key .. ": charges")
	else
		eq(o.kind, "items", o.key .. ": items")
		for _, it in ipairs(o.items) do
			check(cheap[it[1]], o.key .. ": item " .. it[1] .. " is a cheap orb")
		end
	end
end
ChaosWstWearOn = nil
check((kinds.cosmetic or 0) >= 3 and kinds.fireworks == 1 and (kinds.items or 0) >= 2, "masks, fireworks and orbs")
for _, o in ipairs(cfg.gift.orbs) do
	check(cheap[o[1]], "the gift's orb " .. o[1] .. " is a cheap orb")
end
check(cfg.gift.goldHours > 0 and cfg.gift.goldHours <= 0.05, "a little gold in the gift")
check(cfg.expiry.goldPerConfeteHours > 0 and cfg.expiry.goldPerConfeteHours <= 0.001, "a small expiry rate")
-- the stock firework effects exist in the engine's names
for _, e in ipairs(cfg.parade.effects) do
	check(e:match("^CONST_ME_FIREWORK_"), e .. ": a stock firework")
end
-- the bands cover the hunt levels without a gap
eq(cfg.bands[1].from, cfg.spawn.minLevel, "the bands start at the reveler's minimum level")
for i = 2, #cfg.bands do
	eq(cfg.bands[i].from, cfg.bands[i - 1].to + 1, "band " .. i .. " follows band " .. (i - 1))
	check(#cfg.bands[i].colours == 4, "band " .. i .. " has four colours")
end
check(cfg.bands[#cfg.bands].to >= 2500, "the bands reach the level cap")
-- every message has pt-BR
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
for k, v in pairs(cfg.messages) do
	check(pt[v] ~= nil, "message " .. k .. " has pt-BR")
end
for _, o in ipairs(cfg.shop) do
	check(pt[o.name] ~= nil, "offer " .. o.key .. " has pt-BR")
end
check(pt[cfg.calendar.name] ~= nil and pt[cfg.calendar.description] ~= nil, "the calendar entry has pt-BR")
for _, f in ipairs({"data/npc/King Momo.xml", "data/npc/Ember Reveler.xml"}) do
	local x = readFile(f)
	check(x ~= nil, f)
	for v in (x or ""):gmatch('value="([^"]+)"') do
		check(pt[v] ~= nil, "pt-BR for " .. f .. " line " .. v)
	end
end
check(readFile("data/npc/King Momo.xml"):find('name="' .. cfg.momo.name .. '"', 1, true) ~= nil, "King Momo's file")
check(readFile("data/npc/Ember Reveler.xml"):find('name="' .. cfg.parade.npc .. '"', 1, true) ~= nil, "the reveler's file")

-- ---------------------------------------------------------------- the calendar
dofile("data/lib/chaos_easter.lua")
local function em(y) local m, d = ChaosEaster.date(y) return m * 100 + d end
eq(em(2026), 405, "Easter 2026: 5 April")
eq(em(2027), 328, "Easter 2027: 28 March")
eq(em(2028), 416, "Easter 2028: 16 April")
eq(em(2029), 401, "Easter 2029: 1 April")
local function ymd(y, m, d) return y * 10000 + m * 100 + d end
eq(ymd(K.tuesday(2026)), 20260217, "Carnival Tuesday 2026: 17 Feb")
eq(ymd(K.tuesday(2027)), 20270209, "Carnival Tuesday 2027: 9 Feb")
eq(ymd(K.tuesday(2028)), 20280229, "Carnival Tuesday 2028: 29 Feb (a leap year)")
eq(ymd(K.tuesday(2029)), 20290213, "Carnival Tuesday 2029: 13 Feb")
for _, d in ipairs({{1970, 1, 1}, {2000, 2, 29}, {2028, 3, 1}, {2100, 3, 1}, {1999, 12, 31}}) do
	eq(ymd(K.civilFromDays(K.daysFromCivil(d[1], d[2], d[3]))), ymd(d[1], d[2], d[3]), "days and back " .. ymd(d[1], d[2], d[3]))
end
eq(K.daysFromCivil(1970, 1, 1), 0, "the epoch")
-- a Brasilia clock time as unix time (UTC + 3 h)
local function brt(y, m, d, h, mi)
	return K.daysFromCivil(y, m, d) * 86400 + (h or 0) * 3600 + (mi or 0) * 60 + 3 * 3600
end
local s27, e27 = K.windowOf(cfg, 2027)
eq(s27, brt(2027, 2, 5, 0), "2027 opens Friday 5 Feb 00:00 Brasilia")
eq(e27, brt(2027, 2, 10, 14), "2027 shuts Ash Wednesday 10 Feb 14:00 Brasilia")
local s28, e28 = K.windowOf(cfg, 2028)
eq(s28, brt(2028, 2, 25, 0), "2028 opens Friday 25 Feb 00:00")
eq(e28, brt(2028, 3, 1, 14), "2028 shuts Wednesday 1 Mar 14:00")
eq(os.date("!%A", s27 - 3 * 3600), "Friday", "the window opens on a Friday")
eq(os.date("!%A", e28 - 3 * 3600), "Wednesday", "and shuts on a Wednesday")
check(not K.inWindow(cfg, brt(2027, 2, 4, 23, 59)), "Thursday 23:59 is out")
check(K.inWindow(cfg, brt(2027, 2, 5, 0, 0)), "Friday 00:00 is in")
check(K.inWindow(cfg, brt(2027, 2, 9, 22)), "Tuesday night is in")
check(K.inWindow(cfg, brt(2027, 2, 10, 13, 59)), "Wednesday 13:59 is in")
check(not K.inWindow(cfg, brt(2027, 2, 10, 14, 0)), "Wednesday 14:00 is out")
check(not K.inWindow(cfg, brt(2027, 7, 1, 12)), "July is out")
-- 2027-02-05 00:00 Brasilia is 03:00 UTC: an hour before, UTC already says the 5th, Brasilia still the 4th
check(not K.inWindow(cfg, K.daysFromCivil(2027, 2, 5) * 86400 + 2 * 3600), "02:00 UTC on the 5th is the 4th in Brasilia")
local a, b = K.windowRange(cfg, brt(2027, 7, 1, 12))
eq(a, s28, "after the window: the next year's")
eq(b, e28, "its end")
a = K.windowRange(cfg, brt(2027, 1, 10, 12))
eq(a, s27, "before the window: this year's")
eq(K.season(cfg, brt(2027, 1, 1, 0, 30)), 2027, "the season is the Brasilia year")
eq(K.season(cfg, K.daysFromCivil(2027, 1, 1) * 86400 + 3600), 2026, "01:00 UTC on 1 Jan is still 2026 in Brasilia")
-- open / forced
local inside, july = brt(2027, 2, 7, 15), brt(2027, 7, 1, 12)
check(K.isOpen(cfg, inside, 0), "open in the window")
check(not K.isOpen(cfg, july, 0), "shut outside")
check(K.isOpen(cfg, july, 1), "forced open")
check(not K.isOpen(cfg, inside, 2), "forced shut")
check(not K.isOpen({enabled = false, window = cfg.window}, inside, 1), "the switch beats the force")
eq(K.forceOf(" ON "), 1, "on")
eq(K.forceOf("off"), 2, "off")
eq(K.forceOf("auto"), 0, "auto")
eq(K.forceOf("maybe"), nil, "unknown")
eq(K.dayKey(cfg, brt(2027, 2, 7, 23, 59)), 20270207, "the Brasilia day")
eq(K.dayKey(cfg, brt(2027, 2, 8, 0, 0)), 20270208, "midnight Brasilia")
-- the parade clock
eq(K.paradeAt(cfg, brt(2027, 2, 7, 9)), brt(2027, 2, 7, 20, 0), "today's parade at 20:00")
eq(K.nextParade(cfg, brt(2027, 2, 7, 9), e27), brt(2027, 2, 7, 20, 0), "the next parade today")
eq(K.nextParade(cfg, brt(2027, 2, 7, 21), e27), brt(2027, 2, 8, 20), "after 20:00: tomorrow's")
eq(K.nextParade(cfg, brt(2027, 2, 9, 21), e27), nil, "none after the last evening of the window")
local due, today = K.paradeDue(cfg, brt(2027, 2, 7, 20, 0), nil)
check(due and today == 20270207, "due at 20:00")
check(not K.paradeDue(cfg, brt(2027, 2, 7, 20, 3), 20270207), "not twice a day")
check(not K.paradeDue(cfg, brt(2027, 2, 7, 19, 59), nil), "not before")
check(not K.paradeDue(cfg, brt(2027, 2, 7, 20, 11), nil), "not after the slack")
check(K.paradeWarn(cfg, brt(2027, 2, 7, 19, 56)) and not K.paradeWarn(cfg, brt(2027, 2, 7, 19, 50)), "the warning")
-- the route: the waypoints joined tile by tile from the temple; a blocked tile skipped
local origin = {x = 100, y = 100, z = 7}
local route = K.route(cfg, origin, function() return true end)
eq(route[1].x, 100, "starts at the first waypoint")
eq(route[1].y, 103, "three south of the temple")
local last = route[#route]
eq(last.x .. ":" .. last.y, "100:103", "back at the start")
for i = 2, #route do
	local d = math.abs(route[i].x - route[i - 1].x) + math.abs(route[i].y - route[i - 1].y)
	eq(d, 1, "one tile a step " .. i)
end
eq(#route, 1 + 6 + 6 + 12 + 6 + 6, "the loop's length")
local holed = K.route(cfg, origin, function(x, y) return not (x == 103 and y == 103) end)
eq(#holed, #route - 1, "a blocked tile is skipped")
eq(#K.route(cfg, origin, function() return false end), 0, "a walled yard has no route")
local col = K.columnAt(cfg, route, 1)
check(col[1] == route[1] and col[2] == nil, "the head leaves first")
col = K.columnAt(cfg, route, 5)
check(col[1] == route[5] and col[2] == route[3] and col[3] == route[1] and col[4] == nil, "the column trails by gap + 1")
-- winners
local steps = #route
local need = math.ceil(steps * cfg.parade.followShare)
local won = K.winners(cfg, {[1] = need, [2] = need - 1, [3] = steps}, steps, {[1] = true, [2] = true})
eq(#won, 1, "one winner")
eq(won[1], 1, "followed far enough and at the end")
check(K.near({x = 1, y = 1, z = 7}, {x = 4, y = 5, z = 7}, 4) and not K.near({x = 1, y = 1, z = 7}, {x = 1, y = 1, z = 6}, 4), "near")
check(K.canGift(cfg, 100, -1, 20270207), "a first gift")
eq(select(2, K.canGift(cfg, 1, -1, 20270207)), "level", "too low")
eq(select(2, K.canGift(cfg, 100, 20270207, 20270207)), "already", "once a day")
-- gold
eq(K.giftGold(cfg, 100, hunting), math.floor(K.lerp(hunting, 100) * cfg.gift.goldHours + 0.5), "the gift gold")
eq(K.expiryGold(cfg, 0, 100, hunting), 0, "nothing to turn")
eq(K.expiryGold(cfg, 2000, 500, hunting), math.floor(K.lerp(hunting, 500) + 0.5), "2000 confete: one hour of gold")
check(not K.shouldExpire(cfg, 0, 2027, july, false), "nothing held")
check(K.shouldExpire(cfg, 50, 2027, july, false), "after the window: turns")
check(not K.shouldExpire(cfg, 50, 2027, inside, true), "inside its own window: kept")
check(not K.shouldExpire(cfg, 50, 2027, brt(2027, 1, 20, 12), false), "an early forced opening waits for the window")
check(not K.shouldExpire(cfg, 50, 2027, july, true), "a forced opening of the same season keeps it")
check(K.shouldExpire(cfg, 50, 2027, brt(2028, 2, 26, 12), true), "last year's confete turns in the new carnival")
-- the revelers
eq(K.bandOf(cfg, 8), 1, "the first band")
eq(K.bandOf(cfg, 500), 3, "band 3")
eq(K.bandOf(cfg, 2500), #cfg.bands, "the last band")
eq(K.bandOf(cfg, 3), nil, "below")
local info = {pos = {x = 100, y = 100, z = 7}, natural = true, startup = false, summon = false, boss = false, poolLevel = 500}
local st = {alive = 0, cells = {}}
eq(K.mayReplace(cfg, st, info, 1), 3, "a natural respawn in band 3 hits")
eq(select(2, K.mayReplace(cfg, st, info, 2)), "miss", "a miss")
local function with(k, v)
	local t = {}
	for x, y in pairs(info) do t[x] = y end
	t[k] = v
	return t
end
eq(select(2, K.mayReplace(cfg, st, with("startup", true), 1)), "not natural", "startup")
eq(select(2, K.mayReplace(cfg, st, with("boss", true), 1)), "summon or boss", "boss")
eq(select(2, K.mayReplace(cfg, st, with("summon", true), 1)), "summon or boss", "summon")
eq(select(2, K.mayReplace(cfg, st, with("reveler", true), 1)), "reveler", "not a reveler again")
eq(select(2, K.mayReplace(cfg, st, with("poolLevel", 0), 1)), "no pool level", "not a pool monster")
eq(select(2, K.mayReplace(cfg, {alive = cfg.spawn.maxAlive, cells = {}}, info, 1)), "max alive", "the server cap")
eq(select(2, K.mayReplace(cfg, {alive = 0, cells = {[K.cellOf(cfg, info.pos)] = cfg.spawn.perCell}}, info, 1)), "cell",
	"the cell cap")
local sh = K.sharers(cfg, {[1] = {total = 900}, [2] = {total = 95}, [3] = {total = 5}})
eq(#sh, 1, "one sharer over 10%")
sh = K.sharers(cfg, {[1] = {total = 60}, [2] = {total = 40}})
eq(#sh, 2, "two sharers")
eq(#K.sharers(cfg, {}), 0, "no damage")
-- the shop and the state
check(K.offer(cfg, "mask") and K.offer(cfg, "nope") == nil, "offers by key")
check(K.buyCheck(K.offer(cfg, "fireworks"), 15, false), "enough confete")
eq(select(2, K.buyCheck(K.offer(cfg, "fireworks"), 14, false)), "confete", "too little")
eq(select(2, K.buyCheck(K.offer(cfg, "mask"), 9999, true)), "owned", "owned")
local s = K.state(cfg, inside, true, {confete = 42, fireworks = 3, giftTaken = true, near = true, owned = {mask = true}})
check(s.open and s.from == s27 and s.to == e27 and s.c == 42 and s.f == 3 and s.gift and s.near, "the state")
eq(s.next, brt(2027, 2, 7, 20, 0), "the next parade in the state")
eq(#s.shop, #cfg.shop, "every offer")
check(s.shop[1].own == true and s.shop[1].k == "mask", "an owned mask marked")
s = K.state(cfg, july, false, {})
check(not s.open and s.next == nil and s.from == s28, "shut: the next window, no parade")

-- ---------------------------------------------------------------- carnaval.lua on a mocked engine
local storages, gstorages, bank, said, effects, sent = {}, {}, {}, {}, {}, {}
local now = brt(2027, 2, 7, 15)
local realTime = os.time
os.time = function(t) if t then return realTime(t) end return now end
local function P(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function(self, e) effects[#effects + 1] = {e = e, x = self.x, y = self.y} end}
end
Position = P
MESSAGE_EVENT_ADVANCE, MESSAGE_STATUS_WARNING, MESSAGE_INFO_DESCR = 19, 20, 21
CONST_ME_GIFT_WRAPS, CONST_ME_POFF = 151, 3
CONST_ME_FIREWORK_YELLOW, CONST_ME_FIREWORK_RED, CONST_ME_FIREWORK_BLUE = 20, 21, 22
CONST_PROP_BLOCKSOLID, TILESTATE_PROTECTIONZONE = 1, 1
local temple = {x = 1000, y = 1000, z = 7}
local blocked = {}
local creaturesAt = {}
Tile = function(p)
	if blocked[p.x .. ":" .. p.y] then
		return {getGround = function() return {} end, hasProperty = function() return true end, getHouse = function() return nil end,
			getTopCreature = function() return nil end, hasFlag = function() return false end}
	end
	return {getGround = function() return {} end, hasProperty = function() return false end, getHouse = function() return nil end,
		getTopCreature = function() return creaturesAt[p.x .. ":" .. p.y] end, hasFlag = function() return false end}
end
Town = function(id)
	if id == 2 or id == 5 then
		return {getId = function() return id end,
			getTemplePosition = function() return P(temple.x + (id - 2) * 200, temple.y, temple.z) end}
	end
	return nil
end
local players, byCid = {}, {}
local function newPlayer(id, account, level, o)
	o = o or {}
	local p = {id = id, cid = 10000 + id, account = account, level = level, pos = o.pos or P(temple.x, temple.y + 1, 7),
		tester = o.tester, items = {}}
	function p:getId() return self.cid end
	function p:getGuid() return self.id end
	function p:getName() return "P" .. self.id end
	function p:getAccountId() return self.account end
	function p:getLevel() return self.level end
	function p:getPosition() return self.pos end
	function p:getPlayer() return self end
	function p:getStorageValue(k) return storages[self.id .. ":" .. k] or -1 end
	function p:setStorageValue(k, v) storages[self.id .. ":" .. k] = v end
	function p:getBankBalance() return bank[self.id] or 0 end
	function p:setBankBalance(v) bank[self.id] = v end
	function p:sendTextMessage(t, text) said[#said + 1] = {id = self.id, text = text} end
	function p:registerEvent(n) self.ev = n end
	players[#players + 1] = p
	byCid[p.cid] = p
	return p
end
Player = function(cid) return byCid[cid] end
Chaos.t = function(player, key, ...)
	if select("#", ...) > 0 then return string.format(key, ...) end
	return key
end
Chaos.isTester = function(player) return player.tester == true end
Chaos.broadcast = function(t, text, ...)
	if select("#", ...) > 0 then text = string.format(text, ...) end
	said[#said + 1] = {id = 0, text = text}
end
Chaos.giveOrInbox = function(player, id, n)
	player.items[id] = (player.items[id] or 0) + n
	return n, 0
end
Chaos.send = function(player, op, action, data) sent[#sent + 1] = {id = player.id, op = op, action = action, data = data} end
Chaos.decode = function(b) return b end
local npcs, monsters, nextCid = {}, {}, 1000
Game = {
	getStorageValue = function(k) return gstorages[k] or -1 end,
	setStorageValue = function(k, v) gstorages[k] = v end,
	getPlayers = function() return players end,
	getTowns = function() return {Town(2), Town(5)} end,
	getSpectators = function(pos, multi, onlyPlayers, a, b, c, d)
		local out = {}
		for _, p in ipairs(players) do
			if p.pos.z == pos.z and math.abs(p.pos.x - pos.x) <= a and math.abs(p.pos.y - pos.y) <= c then
				out[#out + 1] = p
			end
		end
		return out
	end,
	createNpc = function(name, pos)
		nextCid = nextCid + 1
		local n = {cid = nextCid, name = name, pos = pos, outfit = {lookType = 128}}
		function n:getId() return self.cid end
		function n:remove() npcs[self.cid] = nil end
		function n:teleportTo(p) self.pos = p end
		function n:getOutfit() return self.outfit end
		function n:setOutfit(o) self.outfit = o end
		npcs[nextCid] = n
		return n
	end,
	createMonster = function(name, pos)
		nextCid = nextCid + 1
		local m = {cid = nextCid, name = name, pos = pos, outfit = {lookType = 130, lookHead = 0}}
		function m:getId() return self.cid end
		function m:getPosition() return P(self.pos.x, self.pos.y, self.pos.z) end
		function m:remove() monsters[self.cid] = nil end
		function m:registerEvent(n) self.event = n end
		function m:getOutfit() return self.outfit end
		function m:setOutfit(o) self.outfit = o end
		monsters[nextCid] = m
		return m
	end
}
Npc = function(cid) return npcs[cid] end
Monster = function(cid) return monsters[cid] end
local pending = {}
addEvent = function(fn, ms, ...) pending[#pending + 1] = {fn = fn, args = {...}} end
local unpack = table.unpack or unpack
local function runEvents(rounds)
	for _ = 1, rounds or 1 do
		local list = pending
		pending = {}
		for _, e in ipairs(list) do e.fn(unpack(e.args)) end
	end
end
local cevents, globals, callbacks, talks = {}, {}, {}, {}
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
function TalkAction(words)
	local t = {words = words}
	function t:separator() end
	function t:register() talks[self.words] = self end
	return t
end
EventCallback = {register = function(self, index) callbacks[#callbacks + 1] = {fn = self.onSpawn, index = index} end}
ChaosEvents = {dynamic = {}}
local owned, granted = {}, {}
ChaosCosmetics = {
	owns = function(account, key) return owned[account .. ":" .. key] == true end,
	grant = function(account, key, source)
		owned[account .. ":" .. key] = true
		granted[#granted + 1] = {account, key, source}
		return true
	end
}
ChaosLoot = {poolLevelOf = function(m) return m.poolLevel end}
local realPrint = print
local logged = {}
print = function(text) logged[#logged + 1] = tostring(text) end
local okLoad, err = pcall(dofile, "data/scripts/chaos/carnaval.lua")
print = realPrint
check(okLoad, "carnaval.lua loads: " .. tostring(err))
local X = ChaosCarnaval
check(cevents.ChaosCarnavalExtended and cevents.ChaosCarnavalExtended.t == "extendedopcode", "the opcode event")
check(cevents.ChaosCarnavalLogin and cevents.ChaosCarnavalRevelerDeath, "login and the revelers' death")
check(globals.ChaosCarnavalStartup and globals.ChaosCarnavalTick, "startup and the tick")
eq(globals.ChaosCarnavalTick.ms, cfg.tickSeconds * 1000, "the tick interval")
eq(#callbacks, 1, "one spawn callback")
eq(callbacks[1].index, -8, "after the Christmas monsters' (-9)")
check(talks["/carnaval"] ~= nil, "the staff command")
check(ChaosAdminPending["events.carnaval"] and ChaosAdminHooks.ember_carnival, "the admin action and hook")
print = function(text) logged[#logged + 1] = tostring(text) end

-- startup inside the window: open, King Momo beside the temple of town 2, the calendar entry
local a1 = newPlayer(1, 10, 300)
creaturesAt[(temple.x + 2) .. ":" .. (temple.y + 1)] = {} -- the first offset is taken: the next one
globals.ChaosCarnavalStartup.onStartup()
check(X.open == true, "open at startup inside the window")
check(X.momo ~= nil, "King Momo placed")
eq(X.momo and (X.momo.pos.x - temple.x) .. ":" .. (X.momo.pos.y - temple.y), "-2:1", "on the first free offset")
eq(npcs[X.momo.cid].name, cfg.momo.name, "his NPC")
check(ChaosEvents.dynamic.carnaval ~= nil, "the calendar entry")

-- login: the state on the opcode
cevents.ChaosCarnavalLogin.onLogin(a1)
eq(a1.ev, "ChaosCarnavalExtended", "the opcode registered at login")
runEvents()
local last = sent[#sent]
check(last and last.op == 134 and last.action == "state" and last.data.open, "the state after the login")

-- a respawn becomes a reveler: the same monster in its band's colours
local spawn = callbacks[1].fn
local function newMonster(name, poolLevel, o)
	o = o or {}
	local m = {name = name, poolLevel = poolLevel}
	function m:getName() return self.name end
	function m:getMaster() return o.master end
	function m:getType() return {isBoss = function() return o.boss == true end} end
	return m
end
local realRandom = math.random
math.random = function(a, b) if b then return a end return 0 end -- every roll hits, the lowest confete
eq(spawn(newMonster("Dragon", 500), P(3000, 3000, 7), false, false), false, "a hit cancels the respawn")
runEvents()
local rev
for _, m in pairs(monsters) do rev = m end
eq(rev and rev.name, "Dragon", "the same monster comes back")
eq(rev and rev.outfit.lookHead, cfg.bands[3].colours[1], "in band 3's colours")
eq(rev and rev.event, "ChaosCarnavalRevelerDeath", "its fall is counted")
eq(X.state.alive, 1, "one reveler alive")
eq(spawn(newMonster("Dragon", 500), P(3000, 3000, 7), true, false), true, "startup spawns stay")
eq(spawn(newMonster("Dragon", 500, {boss = true}), P(3000, 3000, 7), false, false), true, "a boss stays")
eq(spawn(newMonster("Rat", 0), P(3000, 3000, 7), false, false), true, "not a pool monster")
-- its fall: confete to the sharers, a tester gets none
local t9 = newPlayer(9, 90, 300, {tester = true})
function rev:getDamageMap() return {[a1.cid] = {total = 900}, [t9.cid] = {total = 600}} end
cevents.ChaosCarnavalRevelerDeath.onDeath(rev)
monsters[rev.cid] = nil
eq(a1:getStorageValue(cfg.storage.confete), cfg.confete.count[1], "confete for the sharer")
eq(a1:getStorageValue(cfg.storage.season), 2027, "of this season")
eq(t9:getStorageValue(cfg.storage.confete), -1, "a tester takes none")
eq(X.state.alive, 0, "the fall leaves the count")
math.random = realRandom

-- the parade: warned, then at 20:00 a column leaves both temples; a follower gets the gift, a late one not
now = brt(2027, 2, 7, 19, 56)
globals.ChaosCarnavalTick.onThink(1000)
eq(said[#said].text, string.format(cfg.messages.warn, cfg.parade.warnMinutes), "the warning")
local nsaid = #said
globals.ChaosCarnavalTick.onThink(1000)
eq(#said, nsaid, "warned once")
now = brt(2027, 2, 7, 20, 0)
blocked[(temple.x + 3) .. ":" .. (temple.y + 3)] = true
globals.ChaosCarnavalTick.onThink(1000)
eq(said[#said].text, cfg.messages.paradeStart, "the parade is announced")
check(X.parades[2] and X.parades[5], "a parade at each temple")
local p2 = X.parades[2]
eq(#p2.npcs, cfg.parade.size, "a column of revelers")
eq(#p2.route, 37 - 1, "the blocked tile skipped")
local colours = {}
for _, cid in ipairs(p2.npcs) do colours[npcs[cid].outfit.lookBody] = true end
check(next(colours) ~= nil, "in carnival colours")
globals.ChaosCarnavalTick.onThink(1000)
check(X.parades[2] == p2, "not started twice")
-- a1 walks with the head; b2 stands only at the end; a2 follows but is a tester
local b2 = newPlayer(2, 20, 300)
local followers = {a1}
local guard = 0
while (X.parades[2] or X.parades[5]) and guard < 200 do
	guard = guard + 1
	local p = X.parades[2] or X.parades[5]
	local head = p.route[math.min(p.step + 1, #p.route)]
	for _, f in ipairs(followers) do
		f.pos = P(head.x, head.y, 7)
	end
	b2.pos = P(p.route[#p.route].x + 1, p.route[#p.route].y, 7)
	runEvents()
end
check(X.parades[2] == nil and X.parades[5] == nil, "the parades ended")
for _, n in pairs(npcs) do
	check(n.name ~= cfg.parade.npc, "the revelers went home")
end
local giftGold = K.giftGold(cfg, 300, hunting)
eq(bank[1], giftGold, "the follower's gift gold")
eq(a1:getStorageValue(cfg.storage.confete), cfg.confete.count[1] + cfg.gift.confete, "and its confete")
eq(a1.items[cfg.gift.orbs[1][1]], cfg.gift.orbs[1][2], "and the orb")
eq(a1:getStorageValue(cfg.storage.giftDay), 20270207, "the day is marked")
eq(bank[2], nil, "standing at the end is not following")
-- a second parade the same day (a staff /carnaval parade) gives no second gift
X.startParades(20270207)
while X.parades[2] or X.parades[5] do
	local p = X.parades[2] or X.parades[5]
	local head = p.route[math.min(p.step + 1, #p.route)]
	a1.pos = P(head.x, head.y, 7)
	runEvents()
end
runEvents(3)
eq(bank[1], giftGold, "once a day a character")

-- the exchange: near King Momo, the confete, an owned mask refused
local ext = cevents.ChaosCarnavalExtended.onExtendedOpcode
storages["1:" .. cfg.storage.confete] = 500
a1.pos = P(temple.x + 20, temple.y, 7)
ext(a1, 134, {action = "buy", data = {k = "mask"}})
eq(said[#said].text, cfg.messages.far, "too far from King Momo")
a1.pos = P(X.momo.pos.x + 1, X.momo.pos.y, 7)
ext(a1, 134, {action = "buy", data = {k = "mask"}})
eq(granted[1] and granted[1][2], "head_crow_skull_mask", "the mask granted")
eq(granted[1] and granted[1][3], "carnaval", "the source")
eq(a1:getStorageValue(cfg.storage.confete), 500 - 350, "its confete taken")
ext(a1, 134, {action = "buy", data = {k = "mask"}})
eq(#granted, 1, "not twice")
eq(a1:getStorageValue(cfg.storage.confete), 150, "an owned mask costs nothing")
ext(a1, 134, {action = "buy", data = {k = "cape"}})
eq(said[#said].text, string.format(cfg.messages.confeteLow, 450, 150), "too little confete")
ext(a1, 134, {action = "buy", data = {k = "fireworks"}})
eq(a1:getStorageValue(cfg.storage.fireworks), 10, "ten fireworks")
ext(a1, 134, {action = "buy", data = {k = "awakening"}})
eq(a1.items[29851], 1 + 3, "three Orbs of Awakening")
ext(t9, 134, {action = "buy", data = {k = "fireworks"}})
eq(said[#said].text, cfg.messages.testers, "a tester does not trade")
-- fireworks: a charge, the ring of effects, the cooldown
local ne = #effects
ext(a1, 134, {action = "fire", data = {}})
eq(a1:getStorageValue(cfg.storage.fireworks), 9, "one charge spent")
eq(#effects - ne, #cfg.fireworks.ring, "a ring of fireworks")
ext(a1, 134, {action = "fire", data = {}})
eq(a1:getStorageValue(cfg.storage.fireworks), 9, "the cooldown")
eq(said[#said].text, cfg.messages.fireworksWait, "told to wait")
-- the state on request
ext(a1, 134, {action = "state", data = {}})
last = sent[#sent]
check(last.action == "state" and last.data.c == 150 - 20 - 15 and last.data.f == 9 and last.data.near and last.data.gift,
	"the state: confete, fireworks, near, gift taken")

-- the staff
a1.getGroup = function() return {getId = function() return 5 end} end
talks["/carnaval"].onSay(a1, "/carnaval", "status")
check(said[#said].text:find("Ember Carnival: OPEN", 1, true) ~= nil, "the status")

-- a reveler alive when the event shuts goes; King Momo goes; the clients hide the window
math.random = function(a, b) if b then return a end return 0 end
spawn(newMonster("Dragon", 100), P(3500, 3500, 7), false, false)
runEvents()
math.random = realRandom
eq(X.state.alive, 1, "a reveler alive")
now = e27 + 60
globals.ChaosCarnavalTick.onThink(1000)
check(X.open == false, "shut after Ash Wednesday 14:00")
eq(next(monsters), nil, "the revelers are gone")
eq(X.momo, nil, "King Momo left")
local turned = false
for _, m in ipairs(said) do
	if m.id == 1 and m.text == string.format(cfg.messages.expired, 115, K.expiryGold(cfg, 115, 300, hunting)) then turned = true end
end
check(turned, "the leftover confete turned")
eq(a1:getStorageValue(cfg.storage.confete), 0, "no confete left")
eq(bank[1], giftGold + K.expiryGold(cfg, 115, 300, hunting), "the expiry gold in the bank")
check(ChaosEvents.dynamic.carnaval == nil, "the calendar entry is gone")
local hid = false
for _, m in ipairs(sent) do if m.action == "hide" and m.id == 1 then hid = true end end
check(hid, "the window hides")
eq(spawn(newMonster("Dragon", 500), P(3000, 3000, 7), false, false), true, "no reveler while shut")
ext(a1, 134, {action = "buy", data = {k = "fireworks"}})
eq(said[#said].text, cfg.messages.shut, "no trade while shut")
-- a gamemaster's force
local status = X.setForce("on")
check(X.open == true and status:find("forced open", 1, true) ~= nil, "forced open")
-- a restart: the global storages are gone, the staff's choice is not
do
	local restart = dofile("tests/lib/restart.lua")
	restart.disk()
	X.setForce("on")
	restart.forget(gstorages)
	X.open = nil
	globals.ChaosCarnavalStartup.onStartup()
	check(X.open == true and X.force() == 1, "forced open holds after a restart")
	X.setForce("off")
	restart.forget(gstorages)
	eq(X.force(), 2, "forced shut holds after a restart")
end
X.setForce("auto")
check(X.open == false, "back to the window")
eq(select(2, X.setForce("maybe")), "Use on, off or auto.", "an unknown mode")
print = realPrint
os.time = realTime

print(string.format("carnaval: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
