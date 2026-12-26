-- Run from the server/ folder: luajit tests/xmas_event_test.lua (and lua5.3; CI runs both)
-- The Christmas event (O795, server/README.md "Christmas event (O795)"): the config (the storage block in README "Storage
-- keys", the tree is a row of the decor config, the token, the three monster files and their bands, the prizes are
-- cosmetics of the pair 83 wear, house decorations only, no gold in the exchange, the modal id used by no other config,
-- every message has pt-BR), the pure rules of xmas_event_core.lua (the dates are the decor's, the Brasilia day, the gift
-- gold on the hunt gold curve, the gift and account caps, the gift roll, the bands, the respawn rule, the exchange) and then
-- xmas_event.lua on a mocked engine: the tree's window, the daily gift once a character and at most accountPerDay of an
-- account, testers and a shut event refused, the exchange (tokens taken, an owned cosmetic refused, too few tokens), a
-- natural respawn replaced in a band and not outside it, the cap, and the monsters gone when the event shuts.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("xmas_event_test", "ls")
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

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

local cfg = dofile("data/scripts/chaos/xmas_event_config.lua")
local decorCfg = dofile("data/scripts/chaos/xmas_decor_config.lua")
local ids = dofile("data/lib/chaos_xmas_decor_ids.lua")
local hunting = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
dofile("data/scripts/chaos/xmas_decor_core.lua")
dofile("data/scripts/chaos/xmas_event_core.lua")
local E = ChaosXmasEventCore

-- ---------------------------------------------------------------- config
eq(cfg.storage.giftDay, 7103190, "the gift day storage")
check(readFile("README.md"):find("| 7103190 - 7103199 |", 1, true) ~= nil, "the block is in README Storage keys")
check(cfg.storage.giftDay ~= decorCfg.globalStorage.force, "not the decor's global storage")
local treeRow
for _, r in ipairs(decorCfg.rows) do
	if r[1] == cfg.tree.x and r[2] == cfg.tree.y and r[3] == cfg.tree.z and r[4] == cfg.tree.key then
		treeRow = r
	end
end
check(treeRow ~= nil, "the tree is a row of xmas_decor_config.lua")
check(ids.items[cfg.tree.key] and ids.items[cfg.tree.key].fw == 3, "the town tree is a 3 x 3 piece")
eq(cfg.token, 6527, "the christmas token")
eq(cfg.utcOffsetHours, decorCfg.utcOffsetHours, "the decor's zone")
check(cfg.accountPerDay >= 1 and cfg.accountPerDay <= 3, "a small account cap")
check(cfg.gift.goldHours > 0 and cfg.gift.goldHours <= 0.1, "a little gold")
local cheap = {[29851] = true, [29856] = true, [32256] = true} -- Awakening, Upheaval, Whetstone (mainquest_model.lua)
for _, o in ipairs(cfg.gift.orbs) do
	check(cheap[o.item], "the gift's orb " .. o.item .. " is a cheap orb")
end
local decorIds = {}
for _, d in ipairs(cfg.decor) do
	decorIds[d.item] = true
	check(d.item < ids.first, d.name .. ": a stock item (no O792 piece is pickupable)")
end
-- the monsters: a file each, no band overlapping another, spread early / mid / late
local files = {
	["Tinsel Wraith"] = "data/monster/monsters/chaos/xmas/tinsel_wraith.xml",
	["Peppermint Sprite"] = "data/monster/monsters/chaos/xmas/peppermint_sprite.xml",
	["Yuletide Marauder"] = "data/monster/monsters/chaos/xmas/yuletide_marauder.xml"
}
eq(#cfg.monsters, 3, "three Christmas monsters")
for i, m in ipairs(cfg.monsters) do
	local f = files[m.name]
	check(f ~= nil, m.name .. ": a known file")
	if f then
		local x = readFile(f)
		check(x:find('<monster name="' .. m.name .. '"', 1, true) ~= nil, m.name .. ": the file's name")
		check(x:find('<item id="6527"', 1, true) ~= nil, m.name .. ": drops christmas tokens")
		local lv = tonumber(x:match('<level min="(%d+)"'))
		check(lv and lv >= m.from and lv <= m.to, m.name .. ": its level " .. tostring(lv) .. " inside its band")
		check(x:find('head="', 1, true) and x:find('body="', 1, true), m.name .. ": recoloured by outfit colours")
	end
	check(m.from < m.to, m.name .. ": a band")
	if i > 1 then
		check(m.from > cfg.monsters[i - 1].to, m.name .. ": after the band before")
	end
end
check(cfg.monsters[1].to <= 200 and cfg.monsters[2].from >= 250 and cfg.monsters[3].from >= 1000, "early, mid, late")
-- the exchange: the prizes are pair 83 cosmetics with a winter name, the items house decorations or cheap orbs, no gold
ChaosWstWearOn = true
local cosCfg = dofile("data/scripts/chaos/cosmetics_config.lua")
dofile("data/scripts/chaos/cosmetics_core.lua")
local prizes = 0
for _, o in ipairs(cfg.shop) do
	check(o.price > 0, o.key .. ": a price")
	if o.kind == "cosmetic" then
		prizes = prizes + 1
		local c = ChaosCosmeticsCore.byKey(cosCfg, o.cosmetic)
		check(c ~= nil, o.key .. ": " .. o.cosmetic .. " is a cosmetic")
		check(c and (c.kind == "head" or c.kind == "cape"), o.key .. ": a head piece or a cape")
		check(c and (c.name:find("Frost") or c.name:find("Snow")), o.key .. ": a winter name")
	else
		eq(o.kind, "items", o.key .. ": items")
		for _, it in ipairs(o.items) do
			check(decorIds[it[1]] or cheap[it[1]], o.key .. ": item " .. it[1] .. " is a decoration or a cheap orb")
			check(it[1] ~= 2148 and it[1] ~= 2152 and it[1] ~= 2160, o.key .. ": no coins")
		end
	end
end
check(prizes >= 1, "a cosmetic prize")
ChaosWstWearOn = nil
-- the modal id: no other config names it
local scanned = 0
local f = io.popen("ls data/scripts/chaos/*_config.lua")
for path in f:lines() do
	scanned = scanned + 1
	if not path:find("xmas_event_config", 1, true) then
		local text = readFile(path)
		check(not text:find("%f[%w]" .. cfg.modalId .. "%f[%W]"), path .. " does not use the number " .. cfg.modalId)
	end
end
POSIX.found(scanned, "the Chaos configs")
f:close()
for _, path in ipairs({"data/scripts/chaos/ascension_quest_core.lua", "data/scripts/chaos/spellquest_core.lua",
	"data/scripts/chaos/tales.lua", "data/scripts/chaos/newplayer.lua"}) do
	check(not readFile(path):find("%f[%w]" .. cfg.modalId .. "%f[%W]"), path .. " does not use the modal id")
end
-- every message has pt-BR
local pt = dofile("data/scripts/chaos/i18n_strings.lua")
pt = pt["pt-BR"] or pt.pt or pt
for k, v in pairs(cfg.messages) do
	check(pt[v] ~= nil, "message " .. k .. " has pt-BR")
end
for _, o in ipairs(cfg.shop) do
	if o.kind == "items" then
		check(pt[o.name] ~= nil, "offer " .. o.key .. " has pt-BR")
	end
end
check(pt[cfg.calendar.name] ~= nil and pt[cfg.calendar.description] ~= nil, "the calendar entry has pt-BR")

-- ---------------------------------------------------------------- the core
local function utc(y, m, d, h)
	local t = ChaosTimezone.time({year = y, month = m, day = d, hour = h, min = 0, sec = 0})
	local u = os.date("!*t", t)
	local back = ChaosTimezone.time({year = u.year, month = u.month, day = u.day, hour = u.hour, min = u.min, sec = u.sec})
	return t + (t - back)
end
local xmas, july = utc(2026, 12, 20, 12), utc(2026, 7, 20, 12)
check(E.isOpen(cfg, decorCfg, xmas, 0, true), "open inside the decor's window")
check(not E.isOpen(cfg, decorCfg, july, 0, true), "shut outside it")
check(E.isOpen(cfg, decorCfg, july, 1, true), "the decor's forced state opens it")
check(not E.isOpen(cfg, decorCfg, xmas, 2, true), "and shuts it")
check(not E.isOpen(cfg, decorCfg, xmas, 1, false), "nothing below pair 93")
check(not E.isOpen({enabled = false}, decorCfg, xmas, 1, true), "the event's own switch")
eq(E.dayKey(utc(2026, 12, 21, 2), -3), 20261220, "02:00 UTC is still the 20th in Brasilia")
eq(E.dayKey(utc(2026, 12, 21, 3), -3), 20261221, "03:00 UTC starts the 21st")
eq(E.lerp(hunting, 100), 164000, "the curve at 100")
eq(E.lerp(hunting, 200), (164000 + 619000) / 2, "linear between points")
eq(E.lerp(hunting, 9000), 1970000, "flat beyond")
eq(E.giftGold(cfg, 100, hunting), math.floor(164000 * cfg.gift.goldHours + 0.5), "the gift gold at 100")
eq(E.giftGold(cfg, 2500, hunting), math.floor(1970000 * cfg.gift.goldHours + 0.5), "at 2500")
check(E.canGift(cfg, 100, -1, 20261220, 0), "a first gift")
local ok, why = E.canGift(cfg, 1, -1, 20261220, 0)
check(not ok and why == "level", "too low")
ok, why = E.canGift(cfg, 100, 20261220, 20261220, 0)
check(not ok and why == "already", "once a day a character")
check(E.canGift(cfg, 100, 20261219, 20261220, cfg.accountPerDay - 1), "yesterday's gift does not count")
ok, why = E.canGift(cfg, 100, 20261219, 20261220, cfg.accountPerDay)
check(not ok and why == "account", "the account cap")
-- the roll: rng always 1 -> every chance hits; always the top -> only the sure ones
local all = E.rollGift(cfg, 500, hunting, function(a) return a end)
eq(all.tokens, cfg.gift.tokens, "tokens")
eq(#all.orbs, #cfg.gift.orbs, "every orb row hits")
eq(all.decor, cfg.decor[1].item, "the decoration hits")
local none = E.rollGift(cfg, 500, hunting, function(a, b) return b end)
eq(#none.orbs, 1, "only the sure orb row")
eq(none.decor, nil, "no decoration")
eq(none.gold, E.giftGold(cfg, 500, hunting), "the gold is not rolled")
-- bands
eq(E.monsterFor(cfg, 30), "Tinsel Wraith", "early band low edge")
eq(E.monsterFor(cfg, 160), "Tinsel Wraith", "early band top edge")
eq(E.monsterFor(cfg, 200), nil, "a gap")
eq(E.monsterFor(cfg, 500), "Peppermint Sprite", "mid")
eq(E.monsterFor(cfg, 1500), "Yuletide Marauder", "late")
-- O996: a hunt below 1300 keeps its own monsters (the Marauder is level 1300-1340)
eq(E.monsterFor(cfg, 1020), nil, "a level 1020 hunt: no Marauder")
eq(E.monsterFor(cfg, 1299), nil, "under 1300: no Marauder")
eq(E.monsterFor(cfg, 1300), "Yuletide Marauder", "from 1300")
eq(E.monsterFor(cfg, 2400), nil, "above the bands")
check(E.isEventMonster(cfg, "peppermint SPRITE") and not E.isEventMonster(cfg, "Dragon"), "event names")
-- the respawn rule
local base = {name = "Dragon", pos = {x = 100, y = 100, z = 7}, natural = true, startup = false, summon = false,
	boss = false, poolLevel = 100}
local st = {alive = 0, cells = {}}
eq(E.mayReplace(cfg, st, base, 1), "Tinsel Wraith", "a natural respawn in a band, the roll hits")
eq(select(2, E.mayReplace(cfg, st, base, 2)), "miss", "the roll misses")
local function with(k, v)
	local t = {}
	for a, b in pairs(base) do t[a] = b end
	t[k] = v
	return t
end
eq(select(2, E.mayReplace(cfg, st, with("startup", true), 1)), "not natural", "startup")
eq(select(2, E.mayReplace(cfg, st, with("natural", false), 1)), "not natural", "artificial")
eq(select(2, E.mayReplace(cfg, st, with("boss", true), 1)), "summon or boss", "boss")
eq(select(2, E.mayReplace(cfg, st, with("summon", true), 1)), "summon or boss", "summon")
eq(select(2, E.mayReplace(cfg, st, with("name", "Tinsel Wraith"), 1)), "christmas", "not itself")
eq(select(2, E.mayReplace(cfg, st, with("poolLevel", 0), 1)), "no band", "not a pool monster")
eq(select(2, E.mayReplace(cfg, {alive = cfg.spawn.maxAlive, cells = {}}, base, 1)), "max alive", "the server cap")
local cellFull = {alive = 0, cells = {[E.cellOf(cfg, base.pos)] = cfg.spawn.perCell}}
eq(select(2, E.mayReplace(cfg, cellFull, base, 1)), "cell", "the cell cap")
check(E.cellOf(cfg, {x = 0, y = 0, z = 7}) ~= E.cellOf(cfg, {x = cfg.spawn.cell, y = 0, z = 7}), "cells")
-- the exchange
local antlers, wreath = E.offer(cfg, "antlers"), E.offer(cfg, "wreath")
check(antlers and wreath and E.offer(cfg, "nope") == nil, "offers by key")
check(E.buyCheck(wreath, wreath.price, false), "enough tokens")
eq(select(2, E.buyCheck(wreath, wreath.price - 1, false)), "tokens", "too few")
eq(select(2, E.buyCheck(antlers, 9999, true)), "owned", "an owned cosmetic")
local rows = E.choices(cfg, true)
eq(#rows, #cfg.shop + 1, "the gift row and the offers")
check(rows[1].kind == "gift" and rows[1].open and rows[2].offer == cfg.shop[1], "the gift first")
check(not E.choices(cfg, false)[1].open, "the gift row shows taken")

-- ---------------------------------------------------------------- the engine on a mock
local storages, gstorages, bank, sent, effects, modals = {}, {}, {}, {}, {}, {}
local dbRows, queries = {}, {}
local now = xmas
local realTime = os.time
os.time = function(t) if t then return realTime(t) end return now end
local function P(x, y, z) return {x = x, y = y, z = z, sendMagicEffect = function(self, e) effects[#effects + 1] = e end} end
Position = P
MESSAGE_EVENT_ADVANCE, MESSAGE_STATUS_WARNING, CONST_ME_GIFT_WRAPS, CONST_ME_POFF = 19, 20, 151, 3
TILESTATE_PROTECTIONZONE = 1
local players = {}
local function newPlayer(id, account, level, o)
	o = o or {}
	local p = {id = id, account = account, level = level, items = {[6527] = o.tokens or 0}, pos = P(cfg.tree.x - 1, cfg.tree.y + 1, 7),
		tester = o.tester}
	function p:getId() return self.id end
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
	players[id] = p
	return p
end
Chaos = {
	t = function(player, key, ...)
		if select("#", ...) > 0 then return string.format(key, ...) end
		return key
	end,
	isTester = function(player) return player.tester == true end,
	broadcast = function(t, text, ...)
		sent[#sent + 1] = {id = 0, text = select("#", ...) > 0 and string.format(text, ...) or text}
	end,
	giveOrInbox = function(player, id, n)
		player.items[id] = (player.items[id] or 0) + n
		return n, 0
	end
}
do -- the real Chaos.keepValue / keptValue of chaos_constants.lua, which loads only without a Chaos
	local stub = Chaos
	Chaos = nil
	dofile("data/scripts/chaos/chaos_constants.lua")
	stub.keepValue, stub.keptValue = Chaos.keepValue, Chaos.keptValue
	Chaos = stub
end
ItemType = function(id) return {getName = function() return "item " .. id end} end
Game = {
	getStorageValue = function(k) return gstorages[k] or -1 end,
	setStorageValue = function(k, v) gstorages[k] = v end
}
local monsters, nextCid = {}, 1000
Game.createMonster = function(name, pos)
	nextCid = nextCid + 1
	local m = {cid = nextCid, name = name, pos = pos}
	function m:getId() return self.cid end
	function m:getPosition() return P(self.pos.x, self.pos.y, self.pos.z) end
	function m:remove() monsters[self.cid] = nil end
	function m:registerEvent(n) self.event = n end
	monsters[nextCid] = m
	return m
end
Monster = function(cid) return monsters[cid] end
Tile = function(p) return {hasFlag = function() return false end, getHouse = function() return nil end} end
local pending = {}
addEvent = function(fn, ms) pending[#pending + 1] = fn end
local function runEvents()
	local list = pending
	pending = {}
	for _, fn in ipairs(list) do fn() end
end
db = {
	query = function(q)
		queries[#queries + 1] = q
		local a, d = q:match("VALUES %((%d+), (%d+), 1%)")
		if a then
			local k = a .. ":" .. d
			dbRows[k] = (dbRows[k] or 0) + 1
		end
		return true
	end,
	storeQuery = function(q)
		local a, d = q:match("`account_id` = (%d+) AND `day` = (%d+)")
		local k = a and (a .. ":" .. d)
		if k and dbRows[k] then
			return k
		end
		return false
	end
}
result = {getNumber = function(id) return dbRows[id] end, free = function() end}
-- the registries
local actions, cevents, globals, callbacks = {}, {}, {}, {}
function Action()
	local a = {}
	function a:id(i) self.itemId = i end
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
EventCallback = {register = function(self, index) callbacks[#callbacks + 1] = {fn = self.onSpawn, index = index} end}
function ModalWindow(id, title, text)
	local w = {id = id, title = title, text = text, choices = {}, buttons = {}}
	function w:addChoice(i, t) self.choices[i] = t end
	function w:addButton(i, t) self.buttons[i] = t end
	function w:setDefaultEnterButton() end
	function w:setDefaultEscapeButton() end
	function w:sendToPlayer(p) modals[#modals + 1] = {player = p.id, w = self} end
	return w
end
ChaosXmasDecor = {pairOk = true}
local cosmeticOwned, granted = {}, {}
ChaosCosmetics = {
	owns = function(account, key) return cosmeticOwned[account .. ":" .. key] == true end,
	grant = function(account, key, source)
		cosmeticOwned[account .. ":" .. key] = true
		granted[#granted + 1] = {account, key, source}
		return true
	end
}
ChaosLoot = {poolLevelOf = function(m) return m.poolLevel end}
local realPrint = print
local logged = {}
print = function(text) logged[#logged + 1] = tostring(text) end
local okLoad, err = pcall(dofile, "data/scripts/chaos/xmas_event.lua")
print = realPrint
check(okLoad, "xmas_event.lua loads: " .. tostring(err))
local X = ChaosXmasEvent
eq(#actions, 1, "the tree's action")
eq(actions[1] and actions[1].itemId, ids.items[cfg.tree.key].id, "on the town tree's item id")
check(cevents.ChaosXmasEventModal and cevents.ChaosXmasEventModal.t == "modalwindow", "the modal event")
check(cevents.ChaosXmasEventLogin and cevents.ChaosXmasMonsterDeath, "login and the monsters' death")
check(globals.ChaosXmasEventStartup and globals.ChaosXmasEventTick, "startup and the tick")
eq(globals.ChaosXmasEventTick.ms, cfg.tickSeconds * 1000, "the tick interval")
eq(#callbacks, 1, "one spawn callback")
eq(callbacks[1].index, -9, "after the treasure goblin's (-10)")
local tree = {getPosition = function() return P(cfg.tree.x, cfg.tree.y, cfg.tree.z) end}
local use, modal = actions[1].onUse, cevents.ChaosXmasEventModal.onModalWindow
local spawn = callbacks[1].fn
print = function(text) logged[#logged + 1] = tostring(text) end
globals.ChaosXmasEventStartup.onStartup()
check(X.open == true, "open at startup inside the window")

-- the window
local a1 = newPlayer(1, 10, 300, {tokens = 0})
check(use(a1, tree, nil, nil, nil, false), "the tree answers")
eq(#modals, 1, "a window")
local w = modals[1].w
eq(w.id, cfg.modalId, "the modal id")
eq(w.choices[1], cfg.messages.giftChoice, "today's gift first")
eq(w.choices[2], cfg.shop[1].name .. ": " .. cfg.shop[1].price, "then the offers with their price")
local other = {getPosition = function() return P(cfg.tree.x + 5, cfg.tree.y, cfg.tree.z) end}
eq(use(a1, other), false, "another tree item is not the gift tree")

-- the gift
modal(a1, cfg.modalId, 1, 1)
eq(bank[1], E.giftGold(cfg, 300, hunting), "the gift's gold in the bank")
eq(a1.items[6527], cfg.gift.tokens, "the gift's tokens")
eq(a1.items[29851], 2, "two Orbs of Awakening")
local today = E.dayKey(now, -3)
eq(a1:getStorageValue(cfg.storage.giftDay), today, "the day is marked")
eq(dbRows["10:" .. today], 1, "the account's row counts it")
check(modals[#modals].w.choices[1] == cfg.messages.giftTaken, "the window shows it taken")
local before = bank[1]
modal(a1, cfg.modalId, 1, 1)
eq(bank[1], before, "no second gift")
eq(sent[#sent].text, cfg.messages.already, "told to come back tomorrow")
-- an alt of the same account: one more, then the cap
local a2 = newPlayer(2, 10, 300)
modal(a2, cfg.modalId, 1, 1)
check((bank[2] or 0) > 0, "a second character of the account gets one")
local a3 = newPlayer(3, 10, 300)
modal(a3, cfg.modalId, 1, 1)
eq(bank[3], nil, "the third does not")
eq(sent[#sent].text, string.format(cfg.messages.accountCap, cfg.accountPerDay), "the account cap told")
-- the next Brasilia day: again
now = now + 86400
modal(a1, cfg.modalId, 1, 1)
check(bank[1] > before, "a new gift the next day")
-- the button Close and a far player do nothing
local b4 = bank[1]
now = now + 86400
modal(a1, cfg.modalId, 2, 1)
eq(bank[1], b4, "Close takes nothing")
a1.pos = P(cfg.tree.x + 10, cfg.tree.y, 7)
modal(a1, cfg.modalId, 1, 1)
eq(bank[1], b4, "too far from the tree")
a1.pos = P(cfg.tree.x - 1, cfg.tree.y + 1, 7)
-- testers
local t9 = newPlayer(9, 90, 300, {tester = true})
eq(#modals, #modals, "")
local nm = #modals
use(t9, tree)
eq(#modals, nm, "no window for a tester")
eq(sent[#sent].text, cfg.messages.testers, "the tester is told")

-- the exchange
local idx = {}
for i, o in ipairs(cfg.shop) do idx[o.key] = i + 1 end
local b = newPlayer(5, 50, 600, {tokens = 40})
modal(b, cfg.modalId, 1, idx.wreath)
eq(b.items[6527], 40 - E.offer(cfg, "wreath").price, "the wreath's tokens taken")
eq(b.items[6502], 1, "the wreath given")
modal(b, cfg.modalId, 1, idx.antlers)
eq(b.items[6527], 40 - E.offer(cfg, "wreath").price, "too few tokens for the antlers: nothing taken")
eq(sent[#sent].text, string.format(cfg.messages.tokens, E.offer(cfg, "antlers").price, b.items[6527]), "told the price")
b.items[6527] = 600
modal(b, cfg.modalId, 1, idx.antlers)
eq(granted[1] and granted[1][2], "head_frost_antlers", "the antlers granted")
eq(granted[1] and granted[1][3], "xmas", "with the event as the source")
eq(b.items[6527], 600 - E.offer(cfg, "antlers").price, "their tokens taken")
modal(b, cfg.modalId, 1, idx.antlers)
eq(#granted, 1, "not twice")
eq(b.items[6527], 600 - E.offer(cfg, "antlers").price, "an owned cosmetic costs nothing")

-- the monsters
local function newMonster(name, poolLevel, o)
	o = o or {}
	local m = {name = name, poolLevel = poolLevel, master = o.master}
	function m:getName() return self.name end
	function m:getMaster() return self.master end
	function m:getType() return {isBoss = function() return o.boss == true end} end
	return m
end
local realRandom = math.random
math.random = function(a, b) if b then return a end return 0 end -- every roll hits
local pos = P(1000, 1000, 7)
eq(spawn(newMonster("Dragon", 100), pos, false, false), false, "a hit cancels the respawn")
runEvents()
local placed
for _, m in pairs(monsters) do placed = m end
eq(placed and placed.name, "Tinsel Wraith", "the band's Christmas monster takes its place")
eq(placed and placed.event, "ChaosXmasMonsterDeath", "its death is counted")
eq(X.state.alive, 1, "counted alive")
eq(spawn(newMonster("Dragon", 100), pos, true, false), true, "startup spawns stay")
eq(spawn(newMonster("Dragon", 100), pos, false, true), true, "script monsters stay")
eq(spawn(newMonster("Dragon", 200), pos, false, false), true, "outside every band")
eq(spawn(newMonster("Dragon", 100, {boss = true}), pos, false, false), true, "a boss stays")
eq(spawn(newMonster("Dragon", 100), pos, false, false), false, "a second in the cell")
runEvents()
eq(spawn(newMonster("Dragon", 100), pos, false, false), true, "the cell is full")
math.random = function(a, b) if b then return b end return 0.99 end -- every roll misses
eq(spawn(newMonster("Dragon", 500), P(2000, 2000, 7), false, false), true, "a miss keeps the respawn")
math.random = realRandom
-- a death leaves the count
local first = next(monsters)
cevents.ChaosXmasMonsterDeath.onDeath({getId = function() return first end})
monsters[first] = nil
eq(X.state.alive, 1, "a death leaves the count")
-- the event shuts: the monsters go
gstorages[decorCfg.globalStorage.force] = 2
globals.ChaosXmasEventTick.onThink(1000)
check(X.open == false, "shut by the decor's forced state")
eq(next(monsters), nil, "the Christmas monsters are gone")
eq(X.state.alive, 0, "nothing counted")
eq(sent[#sent].text, cfg.messages.closed, "the end is broadcast")
eq(spawn(newMonster("Dragon", 100), pos, false, false), true, "no replacement while shut")
local nm2 = #modals
use(a1, tree)
eq(#modals, nm2, "no window while shut")
eq(sent[#sent].text, cfg.messages.shut, "told it is shut")
-- the forced state outlives a restart (the decor keeps it in server_config)
local restart = dofile("tests/lib/restart.lua")
restart.disk()
Chaos.keepValue(decorCfg.globalStorage.force, decorCfg.keptAs.force, 2)
restart.forget(gstorages)
check(not X.isOpen(xmas), "still shut after a restart")
Chaos.keepValue(decorCfg.globalStorage.force, decorCfg.keptAs.force, 0)
restart.forget(gstorages)
check(X.isOpen(xmas), "open again by the window")
-- O1168: the texts name the city of the tree
eq(X.cityName(), "Cinderhold", "the old map")
ChaosCampaign = {active = function() return true end, idx = {cities = {{name = "Porto Teste"}, {name = "Outra"}}}}
X.open = false
globals.ChaosXmasEventTick.onThink(1000)
check(X.open == true and sent[#sent].text:find("Porto Teste", 1, true) ~= nil, "a campaign map: its first city: " .. tostring(sent[#sent].text))
ChaosCampaign = nil
print = realPrint
os.time = realTime

print(string.format("xmas event: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
