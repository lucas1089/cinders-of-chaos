-- Run from the server/ folder: luajit tests/trophies_test.lua (or lua5.3; CI runs both)
-- Boss trophies (O932, trophies_core.lua, trophies_config.lua, trophies.lua): the config against the hideout's trophy
-- decorations, the opcode, storages and item ids, the core (ids, grades, drop chance, fusion and dedicate rules, the look
-- text); then trophies.lua on a mocked engine: a first kill drops, a later kill by chance, three plain copies and the gold
-- fuse (nothing taken on a refusal, the copies back on a full bag or no gold), the dedicated grade (the highest kept) and
-- the hideout's look text with it.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/trophies_config.lua")
local hcfg = dofile("data/scripts/chaos/hideout_config.lua")
dofile("data/scripts/chaos/trophies_core.lua")
local K = ChaosTrophiesCore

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

-- ---------------------------------------------------------------- config, constants, docs
eq(cfg.enabled, false, "ships off")
eq(ChaosOpcodes.trophies, 182, "opcode in chaos_constants.lua")
eq(cfg.opcode, 182, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "trophies" then
		check(op ~= 182, "opcode 182 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 182, "182 is a reserved opcode " .. op)
end
eq(Chaos.storage.trophies, cfg.storage.base, "storage block")
eq(cfg.storage.last - cfg.storage.base, 9, "ten storages")
for name, v in pairs(Chaos.storage) do
	if name ~= "trophies" and type(v) == "number" then
		check(v < 7103370 or v > 7103379, "storage block 7103370-7103379 also used by " .. name)
	end
end
local readme = io.open("README.md"):read("*a")
check(readme:find("| 7103370 - 7103379 | Boss trophies", 1, true) ~= nil, "README storage row")
check(readme:find("Boss trophies (O932)", 1, true) ~= nil, "README section")
check(readme:find("| 182 | `trophies`", 1, true) ~= nil, "README opcode row")
local f = io.open("../client/overlay/modules/game_trophies/trophies.lua")
check(f ~= nil and f:read("*a"):find("182", 1, true) ~= nil, "the client module names 182")
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
for k, v in pairs(cfg.messages) do
	check(pt[v] ~= nil, "message " .. k .. " without pt-BR")
end
for _, g in ipairs(cfg.grades) do
	check(pt[g] ~= nil, "grade " .. g .. " without pt-BR")
	for _, kills in ipairs({1, 5}) do
		local t = K.text(cfg, _, "x", "y", kills)
	end
end
for gi = 1, #cfg.grades do
	for _, kills in ipairs({1, 5}) do
		local t = K.text(cfg, gi, "Owner", "Boss", kills)
		check(pt[t[1]] ~= nil, "look text " .. t[1] .. " without pt-BR")
	end
end

-- every boss is a hideout trophy decoration with the same stat and boss, the look its first id (or its north wall id)
local decoByKey = {}
for _, d in ipairs(hcfg.decorations) do
	decoByKey[d.key] = d
end
local seenStat, seenKey = {}, {}
for i, b in ipairs(cfg.bosses) do
	local d = decoByKey[b.key]
	check(d ~= nil and d.trophy ~= nil, b.key .. " is a hideout trophy")
	if d and d.trophy then
		eq(d.trophy.stat, b.stat, b.key .. " stat")
		eq(d.trophy.boss, b.boss, b.key .. " boss")
		local look = d.ids and d.ids[1] or (d.wall and d.wall.n)
		eq(b.stockId, look, b.key .. " look")
	end
	check(not seenStat[b.stat] and not seenKey[b.key], b.key .. " once")
	seenStat[b.stat], seenKey[b.key] = true, true
	check(pt[b.boss] == nil or type(pt[b.boss]) == "string", b.key .. " boss text")
end
local trophies = 0
for _, d in ipairs(hcfg.decorations) do
	if d.trophy then
		trophies = trophies + 1
		check(K.bossOfKey(cfg, d.key) ~= nil, d.key .. " has its items")
	end
end
eq(#cfg.bosses, trophies, "every hideout trophy with a stat has items")

-- numbers of this test's own from here on: the config's are held above and by its model, and change without a change here
local function pin(c)
	c.drop.chance, c.fuse.copies, c.fuse.gold = 0.25, 3, {50000, 250000}
	return c
end
pin(cfg)

-- ---------------------------------------------------------------- core
eq(K.grades(cfg), 3, "three grades")
eq(K.itemId(cfg, 1, 1), 60301, "first id")
eq(K.itemId(cfg, #cfg.bosses, 3), 60342, "last id")
eq(K.itemId(cfg, 0, 1), nil, "no boss 0")
eq(K.itemId(cfg, 1, 4), nil, "no grade 4")
for b = 1, #cfg.bosses do
	for g = 1, 3 do
		local pb, pg = K.parse(cfg, K.itemId(cfg, b, g))
		check(pb == b and pg == g, "parse " .. b .. "/" .. g)
	end
end
eq(K.parse(cfg, 60300), nil, "below the range")
eq(K.parse(cfg, 60343), nil, "above the range")
eq(K.parse(cfg, "x"), nil, "not a number")
eq(K.bossOfStat(cfg, "raid_ulthar"), 1, "stat to boss")
eq(K.bossOfStat(cfg, "nope"), nil, "unknown stat")
eq(K.name(cfg, 1, 2), "Silver Trophy of Gravewarden Ulthar", "name")
eq(K.dropChance(cfg, 1), 1, "the first kill drops")
eq(K.dropChance(cfg, 2), cfg.drop.chance, "later kills by chance")
eq(K.fusePrice(cfg, 1), 50000, "bronze to silver")
eq(K.fusePrice(cfg, 2), 250000, "silver to gold")
eq(K.fusePrice(cfg, 3), nil, "gold is the top")
local ok, why = K.fuseCheck(cfg, 3, 9, true)
check(not ok and why == "top", "no fusion at the top")
ok, why = K.fuseCheck(cfg, 1, 2, true)
check(not ok and why == "copies", "three copies needed")
ok, why = K.fuseCheck(cfg, 1, 3, false)
check(not ok and why == "gold", "gold needed")
local price
ok, why, price = K.fuseCheck(cfg, 1, 3, true)
check(ok and price == 50000, "fuse ok")
ok, why = K.dedicateCheck(cfg, 2, 0, false)
check(not ok and why == "noHideout", "the decoration first")
ok, why = K.dedicateCheck(cfg, 2, 2, true)
check(not ok and why == "lower", "same grade refused")
ok = K.dedicateCheck(cfg, 3, 2, true)
check(ok, "a higher grade")
eq(K.text(cfg, 0, "a", "b", 1), nil, "no grade, no text")
eq(K.text(cfg, 3, "Ann", "Boss", 1)[1], "A gold trophy of %s: %s, slain once.", "gold once")
eq(K.text(cfg, 1, "Ann", "Boss", 4)[4], 4, "kills")

-- ---------------------------------------------------------------- trophies.lua on a mocked engine
local sent, msgs, stor = {}, {}, {}
local events = {}
CreatureEvent = function(name)
	local e = {name = name}
	function e:type() end
	function e:register() events[name] = self end
	return e
end
Chaos.t = function(_, text, ...) if select("#", ...) > 0 then return string.format(text, ...) end return text end
Chaos.send = function(_, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} end
Chaos.decode = function(b) return b end
Chaos.limited = function() return false end
Chaos.saveCharacter = function() return true end
local purse, paid, sinkName = 1000000, 0, nil
Chaos.pay = function(_, amount, _, sink)
	if purse < amount then return false end
	purse, paid, sinkName = purse - amount, paid + amount, sink
	return true
end
ChaosPay = {canPay = function(_, a) return purse >= a end, total = function() return purse end}
ItemType = function(id) return {getClientId = function() return id - 50000 end} end
local bag, refuse = {}, nil
ChaosItemFusion = {
	copies = function(_, id) return {{count = bag[id] or 0}} end,
	take = function(_, id, nTake)
		if (bag[id] or 0) < nTake then return false end
		bag[id] = bag[id] - nTake
		return true
	end
}
local stats = {}
ChaosAchievements = {stats = {[9] = stats}, progressHooks = {},
	set = function(_, key, v) if (stats[key] or 0) < v then stats[key] = v end end}
local player = {}
function player:getGuid() return 9 end
function player:getStorageValue(k) return stor[k] or -1 end
function player:setStorageValue(k, v) stor[k] = v end
function player:sendTextMessage(_, t) msgs[#msgs + 1] = t end
function player:registerEvent() end
function player:getItemCount(id) return bag[id] or 0 end
function player:addItem(id, c)
	if refuse == id then return nil end
	bag[id] = (bag[id] or 0) + (c or 1)
	return {remove = function() bag[id] = bag[id] - (c or 1) end}
end

local realDofile = dofile
dofile = function(path)
	local r = realDofile(path)
	if path == "data/scripts/chaos/trophies_config.lua" then
		pin(r).enabled = true
	end
	return r
end
dofile("data/scripts/chaos/trophies.lua")
dofile = realDofile
local X = ChaosTrophies
eq(#ChaosAchievements.progressHooks, 1, "the drop hook is in")
local function op(action, data)
	events.ChaosTrophiesExtended.onExtendedOpcode(player, 182, {action = action, data = data or {}})
end
local function last(action)
	for i = #sent, 1, -1 do
		if sent[i].action == action then
			return sent[i].data
		end
	end
end
local function lastMsg() return msgs[#msgs] end
local bronze, silver, gold = K.itemId(cfg, 1, 1), K.itemId(cfg, 1, 2), K.itemId(cfg, 1, 3)

-- drops: the first kill always, a later one by the roll, another stat never
local hook = ChaosAchievements.progressHooks[1]
stats.raid_ulthar = 1
X.random = function() return 0.99 end
hook(player, "raid_ulthar", 1, 1)
eq(bag[bronze], 1, "the first kill drops a bronze trophy")
eq(stor[cfg.storage.base + cfg.storage.won], 1, "won counted")
hook(player, "raid_ulthar", 1, 2)
eq(bag[bronze], 1, "a miss on a later kill")
X.random = function() return 0.1 end
hook(player, "raid_ulthar", 1, 3)
eq(bag[bronze], 2, "a later kill under the chance")
hook(player, "monster_kills", 1, 3)
eq(bag[bronze], 2, "another stat drops nothing")
refuse = bronze
hook(player, "raid_ulthar", 1, 4)
eq(bag[bronze], 2, "a full bag")
check(lastMsg():find("No room", 1, true) ~= nil, "a full bag says so")
refuse = nil

-- the window
op("open")
local st = last("state")
check(st and #st.rows == 1, "one boss row (the one with kills)")
eq(st.rows[1].counts[1], 2, "bronze count")
eq(st.rows[1].price[1], 50000, "price shown")
eq(st.rows[1].look, bronze - 50000, "look id")

-- fusion: refused with two, then three plain copies and the gold
op("fuse", {id = bronze})
eq(last("result").ok, false, "two copies refused")
eq(bag[bronze], 2, "nothing taken")
bag[bronze] = 3
purse = 1000
op("fuse", {id = bronze})
eq(last("result").ok, false, "no gold refused")
eq(bag[bronze], 3, "nothing taken without gold")
purse = 1000000
refuse = silver
op("fuse", {id = bronze})
eq(last("result").ok, false, "a full bag refused")
eq(bag[bronze], 3, "the copies came back")
eq(paid, 0, "no gold on a full bag")
refuse = nil
op("fuse", {id = bronze})
eq(last("result").ok, true, "fused")
eq(bag[bronze], 0, "three bronze taken")
eq(bag[silver], 1, "one silver")
eq(paid, 50000, "gold paid")
eq(sinkName, "trophies", "gold sink")
eq(stor[cfg.storage.base + cfg.storage.fused], 1, "fusion counted")
bag[gold] = 1
op("fuse", {id = gold})
eq(last("result").ok, false, "gold does not fuse")
op("fuse", {id = 12345})
eq(last("result").ok, false, "not a trophy")

-- dedicate: the grade becomes the stat, a lower or equal one refused, the item taken
op("dedicate", {id = silver})
eq(last("result").ok, true, "silver dedicated")
eq(stats[cfg.gradeStat .. "raid_ulthar"], 2, "grade stat")
eq(bag[silver], 0, "silver taken")
bag[bronze] = 1
op("dedicate", {id = bronze})
eq(last("result").ok, false, "lower grade refused")
eq(bag[bronze], 1, "bronze kept")
op("dedicate", {id = gold})
eq(last("result").ok, true, "gold dedicated")
eq(stats[cfg.gradeStat .. "raid_ulthar"], 3, "grade 3")
local morwenBronze = K.itemId(cfg, 2, 1)
bag[morwenBronze] = 1
op("dedicate", {id = morwenBronze})
eq(last("result").ok, false, "no kill of Morwen: no decoration")
eq(stor[cfg.storage.base + cfg.storage.dedicated], 2, "dedicated counted")

-- the hideout's look text
local function statOf(_, name) return stats[name] or 0 end
eq(X.gradeText(statOf, 9, "trophy_ulthar", "Ann", 4), "A gold trophy of Ann: Gravewarden Ulthar, slain 4 times.", "look text")
eq(X.gradeText(statOf, 9, "trophy_morwen", "Ann", 1), nil, "no grade: the hideout's own text")
eq(X.gradeText(statOf, 9, "lamp", "Ann", 1), nil, "not a trophy")

-- login hello: sent only when enabled (the client hides the Trophies tab while off)
local beforeHello = #sent
events.ChaosTrophiesLogin.onLogin(player)
check(#sent == beforeHello + 1 and sent[#sent].op == 182 and sent[#sent].action == "hello", "login sends hello while enabled")

-- off: refused, no drop, no hello
cfg = X.config
cfg.enabled = false
beforeHello = #sent
events.ChaosTrophiesLogin.onLogin(player)
eq(#sent, beforeHello, "off: no login hello")
op("open")
eq(last("result").ok, false, "off: refused")
local before = bag[bronze]
X.random = function() return 0 end
hook(player, "raid_ulthar", 1, 1)
eq(bag[bronze], before, "off: no drop")

print(string.format("trophies_test: %d checks, %d failures", count, failures))
if failures > 0 then
	error("trophies_test failed")
end
