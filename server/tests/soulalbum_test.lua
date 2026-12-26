-- Run from the server/ folder: luajit tests/soulalbum_test.lua (or lua5.3; CI runs both)
-- Soul Album (O930, soulalbum_core.lua, soulalbum_config.lua, soulalbum.lua): the config, the opcode, storages and table of
-- chaos_constants.lua, the soul chance from the Bestiary's Mastered stage, the pages (family x band, the first slots by level,
-- no boss, no "Other", none below minSlots), the family bonus and its cap, the Soul Dust (duplicate souls, duplicate cards,
-- never the last copy, never a Legendary card, no buy-back loop), the buy gate (Studied), the titles; then soulalbum.lua on a
-- mocked engine and Bestiary: a credited kill gives a soul, a page fills, the damage extra, the window, buy, recycle.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/soulalbum_config.lua")
local bcfg = dofile("data/scripts/chaos/bestiary_config.lua")
dofile("data/scripts/chaos/soulalbum_core.lua")
dofile("data/scripts/chaos/bestiary_core.lua")
local K = ChaosSoulAlbumCore
local BC = ChaosBestiaryCore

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

-- ---------------------------------------------------------------- config and constants
local problems = K.validate(cfg)
eq(#problems, 0, "config problems (" .. table.concat(problems, "; ") .. ")")
eq(ChaosOpcodes.soulAlbum, 179, "opcode in chaos_constants.lua")
eq(cfg.opcode, ChaosOpcodes.soulAlbum, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "soulAlbum" then
		check(op ~= 179, "opcode 179 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 179, "179 is a reserved opcode " .. op)
end
eq(Chaos.storage.soulAlbum, cfg.storage.base, "storage block")
for name, v in pairs(Chaos.storage) do
	if name ~= "soulAlbum" and type(v) == "number" then
		check(v < 7103350 or v > 7103359, "storage block 7103350-7103359 also used by " .. name)
	end
end
eq(Chaos.tables.soulAlbum, cfg.table, "table name")
local readme = io.open("README.md"):read("*a")
check(readme:find("| 7103350 - 7103359 | Soul Album", 1, true) ~= nil, "README storage row")
check(readme:find("Soul Album (O930)", 1, true) ~= nil, "README section")
local sql = io.open("sql/chaos_soul_album.sql")
check(sql ~= nil and sql:read("*a"):find("chaos_soul_album", 1, true) ~= nil, "sql file")
-- the client module names the opcode
for _, m in ipairs({"game_soulalbum/soulalbum.lua"}) do
	local f = io.open("../client/overlay/modules/" .. m)
	check(f ~= nil and f:read("*a"):find("179", 1, true) ~= nil, m .. " uses 179")
end
-- pt-BR of every message
local pt = dofile("data/scripts/chaos/i18n_strings.lua")
pt = pt["pt-BR"]
for k, v in pairs(cfg.messages) do
	check(pt[v] ~= nil, "message " .. k .. " without pt-BR")
end
for _, d in ipairs(bcfg.difficulties) do
	check(cfg.dust.soulPrice[d.key] ~= nil, "a price for every Bestiary band: " .. d.key)
end

-- a broken config is told
local bad = {storage = {base = 1, last = 2}, soul = {}, page = {}, bonus = {}, dust = {soulRecycle = 5, soulPrice = {harmless = 3},
	cardRecycle = {Legendary = 2}}, titles = {{pages = 2, text = "x", key = "k"}, {pages = 1, text = "y", key = "l"}}}
check(#K.validate(bad) >= 6, "a broken config gives problems")

-- ---------------------------------------------------------------- souls
local function entry(name, cat, diff, level, extra)
	local d = BC.difficultyByKey(diff, bcfg)
	local e = {key = name:lower(), name = name, cat = cat, diff = diff, level = level, spawns = 10, boss = false,
		th = BC.thresholds(d, 10, bcfg, 1), outfit = {lookType = 100 + level}}
	for k, v in pairs(extra or {}) do
		e[k] = v
	end
	return e
end
local orc = entry("Orc", "humanoids", "easy", 30)
eq(orc.th[3], 100, "an easy monster's Mastered stage")
eq(K.killsPerSoul(cfg, orc), 100 / cfg.soul.perStage, "kills a soul: Mastered / perStage")
check(math.abs(K.soulChance(cfg, orc) - cfg.soul.perStage / 100) < 1e-9, "the chance of one kill")
local rare = entry("Rare One", "humanoids", "easy", 31)
rare.th = {1, 2, 6, 20}
eq(K.killsPerSoul(cfg, rare), cfg.soul.minKills, "never fewer kills than minKills")
eq(K.soulChance(cfg, entry("Boss", "bosses", "deadly", 900, {boss = true})), 0, "no soul of a boss")
check(K.rollSoul(cfg, orc, function() return 0.001 end), "a low roll gives the soul")
check(not K.rollSoul(cfg, orc, function() return 0.5 end), "a high roll does not")
local s = {}
local _, first = K.addSoul(cfg, s, "orc")
check(first, "the first soul is new")
_, first = K.addSoul(cfg, s, "orc")
check(not first and s.orc == 2, "a second soul is a duplicate")
s.orc = cfg.soul.maxCopies
K.addSoul(cfg, s, "orc")
eq(s.orc, cfg.soul.maxCopies, "never above maxCopies")

-- numbers of this test's own from here on: the config's are held above and by its model, and change without a change here
local function pin(c)
	c.bonus.perPage, c.bonus.maxPerFamily, c.bonus.maxTotal, c.dust.soulRecycle = 1, 2, 5, 1
	return c
end
pin(cfg)

-- ---------------------------------------------------------------- pages
local entries = {}
for i = 1, 10 do
	entries[#entries + 1] = entry("Orc " .. i, "humanoids", "easy", 20 + i)
end
entries[#entries + 1] = entry("Orc Hidden", "humanoids", "easy", 21, {spawns = 0})
entries[#entries + 1] = entry("Wolf 1", "beasts", "easy", 20)
entries[#entries + 1] = entry("Wolf 2", "beasts", "easy", 22)
entries[#entries + 1] = entry("Bat 1", "beasts", "harmless", 5)
entries[#entries + 1] = entry("Bat 2", "beasts", "harmless", 6)
entries[#entries + 1] = entry("Bat 3", "beasts", "harmless", 7)
entries[#entries + 1] = entry("Thing 1", "other", "easy", 20)
entries[#entries + 1] = entry("Thing 2", "other", "easy", 21)
entries[#entries + 1] = entry("Thing 3", "other", "easy", 22)
entries[#entries + 1] = entry("Big Boss", "bosses", "deadly", 900, {boss = true})
local pages = K.pages(entries, cfg, bcfg)
eq(#pages.list, 2, "pages: orcs easy and bats harmless (wolves too few, other and bosses skipped)")
eq(pages.list[1].key, "humanoids:easy", "the Bestiary's family order: humanoids before beasts")
eq(pages.list[2].key, "beasts:harmless", "beasts page")
eq(#pages.list[1].slots, cfg.page.slots, "a page holds the first slots")
eq(pages.list[1].slots[1], "orc 1", "slots by level")
check(pages.byMonster["orc 9"] == nil, "a monster past the slots has no page")
check(pages.byMonster["orc hidden"] == nil, "a monster that does not spawn has no page")
check(pages.byMonster["wolf 1"] == nil, "a band with too few monsters has no page")

local souls = {}
local bats = pages.byKey["beasts:harmless"]
eq(K.pageState(bats, souls).have, 0, "an empty page")
souls["bat 1"], souls["bat 2"] = 1, 3
check(not K.pageState(bats, souls).full, "two of three")
souls["bat 3"] = 1
check(K.pageState(bats, souls).full, "the page is full")
local byCat, total = K.filledByCat(pages, souls)
eq(byCat.beasts, 1, "one beast page filled")
eq(total, 1, "one page in all")
eq(K.familyBonus(cfg, 1), 1, "one page: +1%")
eq(K.familyBonus(cfg, 5), cfg.bonus.maxPerFamily, "capped per family")
check(cfg.bonus.maxPerFamily + 3 <= cfg.bonus.maxTotal, "with the Bestiary's best completion bonus (+3%) under maxTotal")

-- ---------------------------------------------------------------- Soul Dust
local dust, taken = K.recycleSouls(cfg, souls)
eq(dust, 2, "two duplicate bat souls")
eq(taken["bat 2"], 2, "the copies above one")
check(taken["bat 1"] == nil, "the last copy is kept")
local cdust, ctaken = K.recycleCards(cfg, {{id = 1, owned = 3, rarity = "Common"}, {id = 2, owned = 2, rarity = "Mythic"},
	{id = 3, owned = 5, rarity = "Legendary"}, {id = 4, owned = 1, rarity = "Epic"}})
eq(cdust, 2 * 1 + 1 * 5, "cards: two Common copies, one Mythic")
check(ctaken[3] == nil, "a Legendary card is never recycled")
check(ctaken[4] == nil, "the last copy of a card is kept")
-- the buy gate
local bat4 = entry("Bat 4", "beasts", "harmless", 8)
local ok, why = K.buyCheck(cfg, bat4, nil, 4, souls, 100)
check(not ok and why == "noPage", "no page")
ok, why = K.buyCheck(cfg, entries[14], bats, 4, souls, 100)
check(not ok and why == "owned", "a soul held is not sold")
souls["bat 3"] = nil
ok, why = K.buyCheck(cfg, entries[16], bats, 1, souls, 100)
check(not ok and why == "notStudied", "Discovered is not enough")
ok, why = K.buyCheck(cfg, entries[16], bats, 2, souls, 1)
check(not ok and why == "noDust", "not enough dust")
ok, why = K.buyCheck(cfg, entries[16], bats, 2, souls, 100)
check(ok and why == cfg.dust.soulPrice.harmless, "Studied and the dust: the price")
for key, price in pairs(cfg.dust.soulPrice) do
	check(price > cfg.dust.soulRecycle, "no loop: a bought soul recycles for less (" .. key .. ")")
end

-- titles
local held, tier = K.titlesOf(cfg, 0)
eq(#held, 0, "no title without a page")
held, tier = K.titlesOf(cfg, 10)
eq(tier, 2, "ten pages: the second title")
eq(held[2].text, "Soul Archivist", "its text")

-- summary
local sum = K.summary(cfg, pages, {["bat 1"] = 1, ["bat 2"] = 1, ["bat 3"] = 1}, {beasts = "Beasts"})
eq(#sum.pages, 2, "a row a page")
eq(sum.filled, 1, "one filled")
eq(sum.bonus[1].p, 1, "the bonus row")

-- ---------------------------------------------------------------- soulalbum.lua on a mocked engine
local sent, msgs, stor, queries = {}, {}, {}, {}
local function newPlayer(id, guid)
	local p = {id = id, guid = guid}
	function p:getId() return self.id end
	function p:getGuid() return self.guid end
	function p:getStorageValue(k) return stor[guid .. ":" .. k] or -1 end
	function p:setStorageValue(k, v) stor[guid .. ":" .. k] = v end
	function p:sendTextMessage(_, text) msgs[#msgs + 1] = text end
	function p:registerEvent() end
	return p
end
local player = newPlayer(1, 42)
local events = {}
local function event(name)
	local e = {name = name}
	function e:type() end
	function e:register() events[name] = self end
	return e
end
CreatureEvent = event
db = {query = function() return true end, asyncQuery = function(q) queries[#queries + 1] = q end,
	escapeString = function(v) return "'" .. v .. "'" end}
Chaos.select = function() return {{monster = "bat 1", souls = 2}} end
Chaos.t = function(_, text, ...) if select("#", ...) > 0 then return string.format(text, ...) end return text end
Chaos.send = function(_, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} end
Chaos.decode = function(b) return b end
Chaos.limited = function() return false end
Chaos.bestiaryConfig = bcfg
local kills = {["bat 1"] = 2000, ["bat 2"] = 2000, ["bat 3"] = 1}
local catalogue = BC.index(entries, bcfg)
ChaosBestiary = {cat = function() return catalogue end, stateOf = function() return {kills = kills} end}
local titles = {}
ChaosTitles = {register = function(name, fn) titles[name] = fn end}
local deck = {[27482] = 3, [27483] = 1}
ChaosCardsCore = {cardIds = function() return {27482, 27483} end, rarityOf = function() return "Common" end}
ChaosCardDeck = {owned = function(_, id) return deck[id] or 0 end, setOwned = function(_, id, v) deck[id] = v end}

-- the config ships off (OWNER): the engine is tested switched on
local realDofile = dofile
dofile = function(path)
	local r = realDofile(path)
	if path == "data/scripts/chaos/soulalbum_config.lua" then
		pin(r).enabled = true
	end
	return r
end
dofile("data/scripts/chaos/soulalbum.lua")
dofile = realDofile
local X = ChaosSoulAlbum
check(type(ChaosBestiary.killHooks.soulalbum) == "function", "kill hook on the Bestiary")
check(type(ChaosBestiary.damageExtras.soulalbum) == "function", "damage extra on the Bestiary")
check(type(titles.soulalbum) == "function", "title source")

events.ChaosSoulAlbumLogin.onLogin(player)
eq(X.stateOf(player).souls["bat 1"], 2, "the souls are loaded")
-- a credited kill with a winning roll gives the soul; the page fills with the third bat
X.random = function() return 0 end
ChaosBestiary.killHooks.soulalbum({player}, catalogue.byKey["bat 2"])
eq(X.stateOf(player).souls["bat 2"], 1, "a soul from a kill")
check(not X.stateOf(player).byCat or not X.stateOf(player).byCat.beasts, "not full yet")
ChaosBestiary.killHooks.soulalbum({player}, catalogue.byKey["bat 3"])
eq(ChaosBestiary.damageExtras.soulalbum(player, catalogue.byKey["bat 1"]), 1, "+1% against the beasts")
eq(ChaosBestiary.damageExtras.soulalbum(player, catalogue.byKey["orc 1"]), 0, "nothing against another family")
eq(player:getStorageValue(cfg.storage.base + cfg.storage.pages), 1, "pages filled stored")
eq(#titles.soulalbum(player), 1, "the first title")
local found = false
for _, m in ipairs(msgs) do
	if m:find("complete", 1, true) then
		found = true
	end
end
check(found, "the page complete message")
check(#queries >= 2, "souls written")
-- a losing roll gives nothing
X.random = function() return 0.99 end
ChaosBestiary.killHooks.soulalbum({player}, catalogue.byKey["orc 1"])
check(X.stateOf(player).souls["orc 1"] == nil, "no soul on a losing roll")
-- the window
local function last(action)
	for i = #sent, 1, -1 do
		if sent[i].action == action then
			return sent[i].data
		end
	end
end
events.ChaosSoulAlbumExtended.onExtendedOpcode(player, 179, {action = "open", data = {}})
local alb = last("album")
check(alb and #alb.pages == 2 and alb.filled == 1, "album sent")
eq(alb.gain.souls, 1, "one duplicate soul to recycle")
eq(alb.gain.cards, 2, "two duplicate cards to recycle")
events.ChaosSoulAlbumExtended.onExtendedOpcode(player, 179, {action = "page", data = {k = "humanoids:easy"}})
local pg = last("page")
eq(#pg.slots, cfg.page.slots, "page slots")
check(pg.slots[1].n == nil and pg.slots[1].l == 0, "an undiscovered slot shows no name and no look")
-- recycle with the cards: dust 3, the last copies kept
events.ChaosSoulAlbumExtended.onExtendedOpcode(player, 179, {action = "recycle", data = {cards = true}})
eq(player:getStorageValue(cfg.storage.base + cfg.storage.dust), 3, "dust from souls and cards")
eq(deck[27482], 1, "the last card copy kept")
eq(X.stateOf(player).souls["bat 1"], 1, "the last soul kept")
-- buy: a Studied orc for the easy price
kills["orc 1"] = 1000
events.ChaosSoulAlbumExtended.onExtendedOpcode(player, 179, {action = "buy", data = {m = "Orc 1"}})
check(last("msg").ok == false, "not enough dust (3 < 4)")
player:setStorageValue(cfg.storage.base + cfg.storage.dust, 10)
events.ChaosSoulAlbumExtended.onExtendedOpcode(player, 179, {action = "buy", data = {m = "Orc 1"}})
check(last("msg").ok == true, "bought")
eq(X.stateOf(player).souls["orc 1"], 1, "the soul bought")
eq(player:getStorageValue(cfg.storage.base + cfg.storage.dust), 10 - cfg.dust.soulPrice.easy, "the dust paid")
events.ChaosSoulAlbumExtended.onExtendedOpcode(player, 179, {action = "buy", data = {m = "Orc 2"}})
check(last("msg").ok == false, "an unstudied monster is not sold")
-- other opcodes are ignored
local before = #sent
events.ChaosSoulAlbumExtended.onExtendedOpcode(player, 178, {action = "open", data = {}})
eq(#sent, before, "another opcode is not ours")
-- login hello: sent only when enabled (the client adds the Album tab only after hello)
before = #sent
events.ChaosSoulAlbumLogin.onLogin(player)
check(#sent == before + 1 and sent[#sent].op == 179 and sent[#sent].action == "hello", "login sends hello while enabled")
X.config.enabled = false
before = #sent
events.ChaosSoulAlbumLogin.onLogin(player)
eq(#sent, before, "login sends no hello while disabled")
X.config.enabled = true
events.ChaosSoulAlbumLogout.onLogout(player)
check(X.players[42] == nil, "state dropped at logout")

print(string.format("soulalbum_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
