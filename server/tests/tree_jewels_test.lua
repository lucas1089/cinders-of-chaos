-- Run from the server/ folder: luajit tests/tree_jewels_test.lua (or lua5.3; CI runs both)
-- Tree jewels (O949, tree_jewels_core.lua, tree_jewels_config.lua, tree_jewels.lua): the config, opcode, storages and
-- item ids, the sockets of the generated tree, the core (ids, the storage packing, the active cap, set and take rules,
-- the drop roll and its grade), the pity n against chase_pity_core.lua; then tree_jewels.lua on a mocked engine: a jewel
-- set in an allocated socket adds its stats to the bonuses, one past the cap rests, an unallocated or filled socket and a
-- missing jewel refuse and take nothing, take gives the item back (not on a full bag), and the boss pity forces a drop.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/tree_jewels_config.lua")
dofile("data/scripts/chaos/chase_pity_core.lua")
dofile("data/scripts/chaos/tree_jewels_core.lua")
local K = ChaosTreeJewelsCore
local P = ChaosChasePityCore
dofile("data/scripts/chaos/passivetree_data.lua")
local tree = ChaosPassiveTreeData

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
eq(ChaosOpcodes.treeJewels, 187, "opcode in chaos_constants.lua")
eq(cfg.opcode, 187, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "treeJewels" then
		check(op ~= 187, "opcode 187 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 187, "187 is a reserved opcode " .. op)
end
eq(Chaos.storage.treeJewels, cfg.storage.base, "storage block")
eq(cfg.storage.last - cfg.storage.base, 9, "ten storages")
check(cfg.storage.sockets + cfg.storage.socketKeys - 1 <= 9, "the socket keys inside the block")
for name, v in pairs(Chaos.storage) do
	if name ~= "treeJewels" and type(v) == "number" then
		check(v < 7103390 or v > 7103399, "storage block 7103390-7103399 also used by " .. name)
	end
end
local readme = io.open("README.md"):read("*a")
check(readme:find("| 7103390 - 7103399 | Tree jewels", 1, true) ~= nil, "README storage row")
check(readme:find("## Tree jewels (O949)", 1, true) ~= nil, "README section")
check(readme:find("| 187 | `treeJewels`", 1, true) ~= nil, "README opcode row")
local f = io.open("../client/overlay/modules/game_passivetree/treejewels.lua")
check(f ~= nil and f:read("*a"):find("187", 1, true) ~= nil, "the client module names 187")
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
for k, v in pairs(cfg.messages) do
	check(pt[v] ~= nil, "message " .. k .. " without pt-BR")
end
for _, g in ipairs(cfg.grades) do
	check(pt[g.name] ~= nil, "grade " .. g.name .. " without pt-BR")
end
local stats = dofile("data/scripts/chaos/passivetree_stats_config.lua")
stats = type(stats) == "table" and stats or ChaosPassiveStatsConfig
local keys = {}
for _, kind in ipairs(cfg.kinds) do
	check(pt[kind.name] ~= nil, "kind " .. kind.name .. " without pt-BR")
	check(not keys[kind.key], kind.key .. " once")
	keys[kind.key] = true
	eq(#kind.stats, #cfg.grades, kind.key .. " stats per grade")
	eq(#kind.look, #cfg.grades, kind.key .. " look per grade")
	for g, st in ipairs(kind.stats) do
		local sum = 0
		for stat, v in pairs(st) do
			check(stats.stats[stat] ~= nil, kind.key .. " stat " .. stat .. " is a tree stat")
			check(v > 0 and v == math.floor(v), kind.key .. " whole positive values")
			sum = sum + v
		end
		check(sum >= 1 and sum <= 4, kind.key .. " grade " .. g .. " worth 1 - 4 points (a notable gives 8)")
	end
end
-- the item block 60401 - 60499 stays clear of the trophies (60301 - 60342) and the craft layer (60001 - 60038)
eq(K.itemId(cfg, 1, 1), 60401, "first id")
eq(K.itemId(cfg, #cfg.kinds, #cfg.grades), 60412, "last id")
eq(K.count(cfg), 12, "twelve jewels")
check(K.count(cfg) <= 15, "a jewel index fits four bits")
check(cfg.perKey * 4 <= 28, "a socket key stays under the sign bit")

-- ---------------------------------------------------------------- the sockets of the tree
local sockets = K.sockets(tree)
eq(#sockets, 40, "40 jewel sockets")
eq(sockets[1], 942, "first socket")
eq(sockets[#sockets], 981, "last socket")
check(#sockets <= cfg.perKey * cfg.storage.socketKeys, "every socket has its four bits")
for _, id in ipairs(sockets) do
	local node = tree.nodes[id]
	check(node.s == nil and node.v == nil and node.m == nil, id .. " gives nothing by itself")
	eq(#node.n, 1, id .. " hangs off one node")
	local parent = tree.nodes[node.n[1]]
	check(parent ~= nil and not parent.j, id .. " parent is a plain node")
	local linked = false
	for _, b in ipairs(parent.n) do
		linked = linked or b == id
	end
	check(linked, id .. " link both ways")
	if node.c then
		for cls in pairs(node.c) do
			check(parent.c and parent.c[cls], id .. " class " .. cls .. " as its parent")
		end
	end
end
local total = 0
for id in pairs(tree.nodes) do
	total = total + (id > 981 and 0 or 1) -- past 981: nodes the Forge added (O1089)
end
eq(total, 950, "950 nodes")

-- ---------------------------------------------------------------- core
for k = 1, #cfg.kinds do
	for g = 1, #cfg.grades do
		local id = K.itemId(cfg, k, g)
		local pk, pg = K.parse(cfg, id)
		check(pk == k and pg == g, "parse " .. k .. "/" .. g)
		eq(K.idOfIndex(cfg, K.index(cfg, id)), id, "index round trip " .. id)
	end
end
eq(K.parse(cfg, 60400), nil, "below the range")
eq(K.parse(cfg, 60413), nil, "above the range")
eq(K.parse(cfg, "x"), nil, "not a number")
eq(K.name(cfg, 60402), "Flawless Blood Jewel", "name")
eq(K.stats(cfg, 60401).vitality, 2, "chipped blood")
K.stats(cfg, 60401).vitality = 99
eq(cfg.kinds[1].stats[1].vitality, 2, "stats is a copy")
eq(K.slot(sockets, 942), 1, "slot of the first socket")
eq(K.slot(sockets, 2), nil, "a plain node is no slot")

-- packing: every socket, every index, back and forth
local map = {}
for i, node in ipairs(sockets) do
	map[node] = (i - 1) % K.count(cfg) + 1
end
local values = K.pack(cfg, map, sockets)
eq(#values, cfg.storage.socketKeys, "one value a key")
for _, v in ipairs(values) do
	check(v >= 0 and v < 2 ^ 31, "value fits a storage")
end
local back = K.unpack(cfg, values, sockets)
for _, node in ipairs(sockets) do
	eq(back[node], map[node], "packed " .. node)
end
local empty = K.unpack(cfg, {-1, -1, -1, -1, -1, -1}, sockets)
eq(next(empty), nil, "unset storages are empty")

-- the cap: allocated sockets only, lowest ids first
local m2 = {[942] = 1, [943] = 2, [944] = 3, [945] = 4, [946] = 5, [950] = 6}
local act = K.active(cfg, m2, {942, 944, 945, 946, 950, 2, 3})
eq(#act, cfg.maxActive, "at most maxActive count")
eq(act[1].node, 942, "lowest first")
for _, e in ipairs(act) do
	check(e.node ~= 943, "an unallocated socket gives nothing")
	check(e.node ~= 950, "the fifth rests")
end
local b = K.addBonuses(cfg, {[942] = 1}, {942}, {vitality = 5})
eq(b.vitality, 7, "the jewel adds to the tree's own")

-- set / take rules
local alloc = {942, 943}
local ok, why = K.setCheck(cfg, {}, sockets, alloc, 2, 60401, true)
check(not ok and why == K.reasons.noSocket, "a plain node refuses")
ok, why = K.setCheck(cfg, {}, sockets, alloc, 944, 60401, true)
check(not ok and why == K.reasons.notAllocated, "an unallocated socket refuses")
ok, why = K.setCheck(cfg, {[942] = 1}, sockets, alloc, 942, 60401, true)
check(not ok and why == K.reasons.filled, "a filled socket refuses")
ok, why = K.setCheck(cfg, {}, sockets, alloc, 942, 60401, false)
check(not ok and why == K.reasons.noJewel, "no jewel refuses")
ok, why = K.setCheck(cfg, {}, sockets, alloc, 942, 2160, true)
check(not ok and why == K.reasons.noJewel, "no jewel id refuses")
check(K.setCheck(cfg, {}, sockets, alloc, 942, 60401, true), "set")
ok, why = K.takeCheck(cfg, {}, sockets, 942)
check(not ok and why == K.reasons.empty, "take from an empty socket refuses")
check(K.takeCheck(cfg, {[942] = 1}, sockets, 942), "take")

-- drops
eq(K.gradeFor(cfg, 99), nil, "no grade below level 100")
eq(K.gradeFor(cfg, 100), 1, "chipped from 100")
eq(K.gradeFor(cfg, 699), 1, "chipped to 699")
eq(K.gradeFor(cfg, 700), 2, "flawless from 700")
eq(K.dropChance(cfg, "boss", 1), cfg.pity.p, "the pity p is the boss chance")
eq(K.dropChance(cfg, "boss", 100), cfg.drop.maxChance / 10000, "the chance is capped")
eq(K.dropChance(cfg, "nope", 1), 0, "unknown tier")
local function seq(list)
	local i = 0
	return function()
		i = i + 1
		return list[i]
	end
end
eq(K.roll(cfg, "boss", 50, 1, seq({0, 0})), nil, "no drop below minLevel")
eq(K.roll(cfg, "boss", 800, 1, seq({0.5, 0})), nil, "a miss")
eq(K.roll(cfg, "boss", 800, 1, seq({0.01, 0})), 60402, "a hit: kind 1, flawless")
eq(K.roll(cfg, "boss", 300, 1, seq({0.01, 0.99})), 60411, "the last kind, chipped")
eq(K.roll(cfg, "normal", 300, 1, seq({0.5}), true), K.itemId(cfg, 4, 1), "forced drops")

-- the pity n: the smallest n whose shift stays inside maxShift
eq(cfg.pity.n, P.deriveN(cfg.pity.p, cfg.pity.ramp, cfg.pity.maxShift), "pity n derived")
check(P.shift(cfg.pity.p, cfg.pity.n, cfg.pity.ramp) <= cfg.pity.maxShift, "pity shift within maxShift")

-- ---------------------------------------------------------------- engine on a mock
local sent, texts, applied, saved = {}, {}, 0, 0
Chaos.send = function(player, op, action, data)
	sent[#sent + 1] = {op = op, action = action, data = data}
end
Chaos.decode = function(buffer)
	return buffer
end
Chaos.t = function(player, text, ...)
	if select("#", ...) > 0 then
		return string.format(text, ...)
	end
	return text
end
Chaos.saveCharacter = function()
	saved = saved + 1
end
Chaos.limited = nil
local events = {}
function CreatureEvent(name)
	local e = {name = name}
	function e:type() end
	function e:register()
		events[name] = self
	end
	return e
end
function ItemType(id)
	return {getClientId = function() return id - 4000 end, getId = function() return id end}
end
local presetNodes = {}
ChaosPassiveTree = {internal = {getTree = function() return tree end, loadPresets = function()
	return {{preset = 1, nodes = presetNodes}}
end}, apply = function() applied = applied + 1 end}

local function newPlayer()
	local p = {store = {}, items = {}, room = true}
	function p:getStorageValue(k) return self.store[k] or -1 end
	function p:setStorageValue(k, v) self.store[k] = v end
	function p:getGuid() return 7 end
	function p:getItemCount(id) return self.items[id] or 0 end
	function p:removeItem(id, c)
		if (self.items[id] or 0) < c then return false end
		self.items[id] = self.items[id] - c
		return true
	end
	function p:addItem(id, c)
		if not self.room then return nil end
		self.items[id] = (self.items[id] or 0) + c
		return {}
	end
	function p:sendTextMessage(_, t) texts[#texts + 1] = t end
	return p
end

ChaosTreeJewels = nil
dofile("data/scripts/chaos/tree_jewels.lua")
local X = ChaosTreeJewels
check(events.ChaosTreeJewelsExtended ~= nil and events.ChaosTreeJewelsLogin ~= nil, "events registered")
local pl = newPlayer()
local ext = events.ChaosTreeJewelsExtended
local function op(action, data)
	ext.onExtendedOpcode(pl, 187, {action = action, data = data})
end

op("open", {})
eq(sent[#sent].action, "state", "open sends the state")
eq(#sent[#sent].data.looks, 12, "looks of every jewel")
-- not allocated: refused, nothing taken
pl.items[60401] = 2
op("set", {node = 942, id = 60401})
eq(pl.items[60401], 2, "an unallocated socket takes nothing")
eq(sent[#sent].action, "result", "a result")
eq(sent[#sent].data.ok, false, "refused")
presetNodes = {1, 2, 942, 943, 944, 945, 946}
op("set", {node = 942, id = 60401})
eq(pl.items[60401], 1, "the jewel leaves the backpack")
eq(X.map(pl)[942], 1, "the socket holds it")
check(applied >= 1 and saved >= 1, "the bonuses re-applied and saved")
local bonuses = X.addBonuses(pl, {vitality = 1}, presetNodes)
eq(bonuses.vitality, 3, "the jewel's stats join the tree")
op("set", {node = 942, id = 60401})
eq(pl.items[60401], 1, "a filled socket takes nothing")
op("set", {node = 943, id = 60403})
eq(sent[#sent].data.ok, false, "no such jewel")
-- the fifth jewel rests
for i, node in ipairs({943, 944, 945, 946}) do
	pl.items[60402 + i] = 1
	op("set", {node = node, id = 60402 + i})
end
eq(texts[#texts], string.format(cfg.messages.over, cfg.maxActive), "the fifth is told it rests")
eq(#K.active(cfg, X.map(pl), presetNodes), cfg.maxActive, "four count")
-- a refund of the socket keeps the jewel, inactive
local b2 = X.addBonuses(pl, {}, {1, 2})
eq(next(b2), nil, "no allocated socket, no bonus")
eq(X.map(pl)[942], 1, "the jewel stays in the refunded socket")
-- take: a full bag refuses, then it comes back
pl.room = false
op("take", {node = 942})
eq(X.map(pl)[942], 1, "a full bag keeps it in the socket")
pl.room = true
op("take", {node = 942})
eq(X.map(pl)[942], nil, "taken out")
eq(pl.items[60401], 2, "back in the backpack")
op("take", {node = 942})
eq(sent[#sent].data.ok, false, "an empty socket refuses")
-- the boss pity: n - 1 misses, then the forced drop
local corpse = {got = {}}
function corpse:addItem(id) self.got[#self.got + 1] = id return {} end
X.random = function() return 0.999 end
for _ = 1, cfg.pity.n - 1 do
	eq(#X.lootDrop(corpse, pl, "boss", 800, 1), 0, "a boss miss")
end
eq(pl:getStorageValue(cfg.storage.base + cfg.storage.misses), cfg.pity.n - 1, "misses counted")
local names = X.lootDrop(corpse, pl, "boss", 800, 1)
eq(#names, 1, "the n-th boss kill drops")
eq(pl:getStorageValue(cfg.storage.base + cfg.storage.misses), 0, "the pity count back to 0")
eq(pl:getStorageValue(cfg.storage.base + cfg.storage.found), 1, "found counted")
eq(#X.lootDrop(corpse, pl, "normal", 50, 1), 0, "nothing below minLevel")

print(string.format("tree_jewels_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
