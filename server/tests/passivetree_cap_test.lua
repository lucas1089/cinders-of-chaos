-- Run from the server/ folder: luajit tests/passivetree_cap_test.lua (and lua5.3; CI runs both). Mock engine API.
-- O899 (owner 2026-12-06): the passive tree's points come in bands (1 per 2 levels from 8 to 100, 1 per 4 to 400, 1 per 5
-- after) and the whole tree budget (levels + quest points + boss points) holds at most Chaos.passive.cap (250) points.
-- The points past the cap are Paragon points; the exchange of free points still moves exactly n points past the cap;
-- a migration once per character cuts every preset to the new budget (farthest node from the start first, never a
-- tree cut off) and keeps every point the old rule gave as a tree or a Paragon point.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end
local function ok(c, m) eq(c and true or false, true, m) end

local events = {}
local function object(name)
	local o = {}
	return setmetatable(o, {__index = function(t, k)
		if k == "register" then return function() if name then events[name] = o end return true end end
		return function() return true end
	end})
end
CreatureEvent = function(name) return object(name) end
GlobalEvent = function(name) return object(name) end
TalkAction = function(name) return object(name) end
EventCallback = object(nil)
function addEvent() return 1 end

local rows = {}
db = {escapeString = function(s) return "'" .. tostring(s) .. "'" end, asyncQuery = function() end,
	query = function(q)
		local p, nodes = q:match("INSERT INTO `[%w_]+` %(`player_id`, `preset`, `name`, `nodes`%) VALUES %(%d+, (%d+), '[^']*', '([^']*)'%)")
		if p then
			for _, r in ipairs(rows) do if r.preset == tonumber(p) then r.nodes = nodes end end
		end
		return true
	end}
Chaos = nil
dofile("data/scripts/chaos/chaos_constants.lua")
Chaos.decode = function(b) return b end
local sent = {}
Chaos.send = function(_, _, action, data) sent[#sent + 1] = {action = action, data = data}; return true end
Chaos.select = function(q)
	if q:find("SELECT `preset`, `name`, `nodes`", 1, true) then
		local out = {}
		for _, r in ipairs(rows) do out[#out + 1] = {preset = r.preset, name = r.name, nodes = r.nodes} end
		return out
	end
	return {}
end
dofile("data/scripts/chaos/classes.lua")
dofile("data/scripts/chaos/ratelimit.lua")
dofile("data/scripts/chaos/passivetree_core.lua")
dofile("data/scripts/chaos/passivetree_config.lua")
dofile("data/scripts/chaos/class_tree.lua")
dofile("data/scripts/chaos/passivetree.lua")
dofile("data/scripts/chaos/paragon.lua")
local Core = ChaosPassiveTreeCore
local P = ChaosParagon
local tree = Chaos.load("passivetree_data.lua")
local cfg = Chaos.passive
local login = events.ChaosPassiveTreeLogin
assert(login, "login event registered")

-- ------------------------------------------------------------------------------------------------ the bands
eq(cfg.cap, 250, "the cap")
local edges = {
	{0, 0}, {8, 0}, {9, 0}, {10, 1}, {11, 1}, {12, 2}, {98, 45}, {99, 45}, {100, 46}, {101, 46}, {103, 46}, {104, 47},
	{396, 120}, {399, 120}, {400, 121}, {401, 121}, {404, 121}, {405, 122}, {410, 123}, {860, 213}, {1000, 241},
	{1040, 249}, {1045, 250}, {2500, 541}
}
for _, e in ipairs(edges) do
	eq(Core.levelPoints(e[1], cfg), e[2], "level points at " .. e[1])
end
-- every band adds exactly one point every levelsPerPoint levels, never more than one a level
for L = 9, 2500 do
	local d = Core.levelPoints(L, cfg) - Core.levelPoints(L - 1, cfg)
	ok(d == 0 or d == 1, "one point at most per level at " .. L)
end
eq(Core.legacyLevelPoints(1000, cfg), 248, "the old rule at 1000")
eq(Core.legacyLevelPoints(7, cfg), 0, "the old rule below 8")
-- a single-band table (a test's copy) still works
eq(Core.levelPoints(108, {startLevel = 8, levelsPerPoint = 4}), 25, "no bands: startLevel / levelsPerPoint")

-- ------------------------------------------------------------------------------------------------ the budget and the cap
local function budget(level, extra, bosses, conv) return Core.budget(level, extra, bosses, conv, cfg) end
local t, o, r = budget(100, 1, 0, 0)
eq(t, 47, "level 100 + tutorial"); eq(o, 0); eq(r, 47)
eq((budget(100, 1, 10, 0)), 57, "level 100 with all boss points")
eq((budget(400, 1, 0, 0)), 122, "level 400 + tutorial")
eq((budget(989, 1, 10, 0)), 249, "one under the cap at 989 with every boss")
t, o = budget(990, 1, 10, 0)
eq(t, 250, "the cap at 990 with every boss"); eq(o, 0, "nothing past it yet")
t, o = budget(1039, 1, 0, 0)
eq(t, 249, "1039 without bosses")
t, o = budget(1040, 1, 0, 0)
eq(t, 250, "the cap at 1040 without bosses"); eq(o, 0)
t, o, r = budget(2500, 1, 10, 0)
eq(t, 250, "level 2500: the cap"); eq(o, 302, "302 Paragon points past it"); eq(r, 552)
-- a boss point at the cap: the tree stays, the overflow grows
local t9, o9 = budget(1500, 1, 9, 0)
local t10, o10 = budget(1500, 1, 10, 0)
eq(t9, 250); eq(t10, 250, "a boss at the cap leaves the tree at 250"); eq(o10, o9 + 1, "and gives a Paragon point")
-- converted points come off before the cap: an early exchange is caught up later, never lost
t, o = budget(500, 1, 0, 20)
eq(t, 142 - 20, "converted points leave the tree below the cap")
t, o = budget(2500, 1, 0, 100)
eq(t, 250, "far past the cap the tree is full again"); eq(o, 542 - 100 - 250)
eq(o + 100 + t, 542, "tree + Paragon points of the tree = raw points")
t = budget(10, -1, 0, 9999)
eq(t, 0, "never below 0")

-- the exchange past the cap moves exactly n points
for _, case in ipairs({{L = 2500, conv = 0}, {L = 1000, conv = 0}, {L = 800, conv = 30}, {L = 2500, conv = 400}}) do
	for _, k in ipairs({1, 5, 17}) do
		local tree0, over0, raw = budget(case.L, 1, 10, case.conv)
		local add = Core.exchangeStorage(k, raw, case.conv, cfg)
		local tree1, over1 = budget(case.L, 1, 10, case.conv + add)
		local par0, par1 = case.conv + over0, case.conv + add + over1
		if tree0 >= k then
			eq(tree0 - tree1, k, "the tree drops by " .. k .. " at level " .. case.L)
			eq(par1 - par0, k, "Paragon gains " .. k .. " at level " .. case.L)
		end
	end
end

-- ------------------------------------------------------------------------------------------------ the refund order
local function connected(ids)
	local set = {}
	for _, id in ipairs(ids) do set[id] = true end
	local reached, queue, head, count = {[tree.root] = true}, {tree.root}, 1, 0
	while head <= #queue do
		local cur = queue[head]; head = head + 1
		for _, nb in ipairs(tree.nodes[cur].n or {}) do
			if set[nb] and not reached[nb] then reached[nb] = true; count = count + 1; queue[#queue + 1] = nb end
		end
	end
	return count == #ids
end
-- a connected allocation of `count` nodes the class may hold, at most the keystone cap (breadth first)
local function allocate(classKey, count)
	local out, seen, queue, head, keystones = {}, {[tree.root] = true}, {tree.root}, 1, 0
	while head <= #queue and #out < count do
		local cur = queue[head]; head = head + 1
		for _, nb in ipairs(tree.nodes[cur].n or {}) do
			local isKs = Core.isKeystone(tree.nodes[nb])
			if not seen[nb] and ChaosClassTree.allowed(tree.nodes[nb], classKey) and not (isKs and keystones >= Core.keystoneMax()) then
				seen[nb] = true
				queue[#queue + 1] = nb
				keystones = keystones + (isKs and 1 or 0)
				if #out < count then out[#out + 1] = nb end
			end
		end
	end
	return out
end
local big = allocate("warrior", 420)
ok(#big >= 400 and connected(big), "a big connected warrior tree (" .. #big .. ")")
local order = Core.refundOrder(tree, big)
eq(#order, #big, "every node in the order")
-- cutting any number of nodes off the front of the order leaves a connected tree
for _, cut in ipairs({1, 2, 10, 100, 170, #big - 1}) do
	local drop = {}
	for i = 1, cut do drop[order[i]] = true end
	local keep = {}
	for _, id in ipairs(big) do if not drop[id] then keep[#keep + 1] = id end end
	ok(connected(keep), "still connected after refunding " .. cut)
end
-- a node not connected to the start goes first
local loose = {big[1], big[2]}
local far = big[#big]
loose[#loose + 1] = far
ok(not connected(loose), "the test set has a loose node")
eq(Core.refundOrder(tree, loose)[1], far, "the loose node is refunded first")

-- ------------------------------------------------------------------------------------------------ the migration (pure)
local function plan(level, nodes, extra, bosses, conv)
	return Core.migration(tree, {level = level, extra = extra or 0, bosses = bosses or 0, converted = conv or 0,
		presets = {{preset = 1, nodes = nodes}}}, cfg)
end
-- a level 2500 character with 420 nodes: cut to 250, every point kept (tree + overflow + legacy = the old points)
local m = plan(2500, big)
eq(#m.presets[1].keep, 250, "level 2500: 250 nodes kept"); eq(#m.presets[1].removed, #big - 250)
ok(connected(m.presets[1].keep), "the kept tree is connected")
eq(m.tree + m.overflow + m.legacy, Core.legacyLevelPoints(2500, cfg), "no point lost")
eq(m.legacy, 623 - 541, "82 points of the old rule kept as Paragon points")
-- level 500: the new rule gives more, nothing is cut, nothing is kept aside
local mid = allocate("warrior", 123)
m = plan(500, mid)
eq(#m.presets[1].removed, 0, "level 500: nothing cut"); eq(m.legacy, 0); eq(m.tree, 141, "141 points now (123 before)")
-- level 1200 with 50 points exchanged and a full old tree (248 nodes)
local full = allocate("warrior", 248)
m = plan(1200, full, 0, 0, 50)
eq(m.oldTree, 248); eq(m.tree, 281 - 50, "the new tree after the exchange")
eq(#m.presets[1].removed, 248 - 231, "17 nodes cut"); eq(m.legacy, 298 - 281, "17 kept as Paragon points")
eq(m.tree + m.overflow + m.legacy + 50, Core.legacyLevelPoints(1200, cfg), "no point lost with an exchange")
-- a death's debt is not taken by the migration (O190): level 900 holding the 248 nodes of level 1000
m = plan(900, full)
eq(m.oldTree, 223); eq(m.tree, 221)
eq(#m.presets[1].keep, 221 + (248 - 223), "the old debt stays, only the rule's difference goes")
-- boss points count on both sides
m = plan(990, full, 1, 10)
eq(m.tree, 250); eq(#m.presets[1].removed, 0, "990 with every boss: the 248 nodes fit")

-- ------------------------------------------------------------------------------------------------ the migration at login
local function mkPlayer(level, st)
	st = st or {}
	st[Chaos.storage.passiveRework] = st[Chaos.storage.passiveRework] or 6
	st[Chaos.storage.passiveLane] = st[Chaos.storage.passiveLane] or 4
	local p = {msgs = {}, st = st}
	function p:getGuid() return 1 end
	function p:getId() return 1 end
	function p:getName() return "Capped" end
	function p:getLevel() return level end
	function p:getStorageValue(k) local v = st[k]; if v == nil then return -1 end return v end
	function p:setStorageValue(k, v) st[k] = v end
	function p:getVocation() return {getId = function() return 4 end, getName = function() return "Warrior" end} end
	function p:sendExtendedOpcode() return true end
	function p:registerEvent() end
	function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
	function p:getMaxHealth() return 10000 end
	function p:getMaxMana() return 1000 end
	function p:getBaseSpeed() return 220 end
	return p
end
local function count(text)
	local k = 0
	for _ in tostring(text):gmatch("%d+") do k = k + 1 end
	return k
end
local function ids(text)
	local out = {}
	for id in tostring(text):gmatch("%d+") do out[#out + 1] = tonumber(id) end
	return out
end

-- a level 2500 warrior with 420 nodes in preset 1 and 300 in preset 2
local second = allocate("warrior", 300)
rows = {{preset = 1, name = "Preset 1", nodes = Core.formatAlloc(big, {})}, {preset = 2, name = "Preset 2", nodes = Core.formatAlloc(second, {})}}
local p = mkPlayer(2500)
local paragonBefore = P.totalPoints(2500)
login.onLogin(p)
eq(count(rows[1].nodes), 250, "preset 1 cut to 250")
eq(count(rows[2].nodes), 250, "preset 2 cut to 250")
ok(connected(ids(rows[1].nodes)) and connected(ids(rows[2].nodes)), "both presets stay connected")
ok(ChaosPassiveTree.internal.validateNodes(p, ids(rows[1].nodes)) ~= nil, "the cut tree passes validateNodes")
eq(p.st[Chaos.storage.treeCapMigrated], 1, "the migration is recorded")
eq(p.st[Chaos.storage.treeCapLegacy], 82, "the old rule's 82 points kept")
eq(ChaosPassiveTree.internal.totalPoints(p), 250, "the tree budget is the cap")
eq(P.pointsOf(p), paragonBefore + 291 + 82, "Paragon: its own points + 291 past the cap + 82 kept")
eq(250 + 291 + 82, Core.legacyLevelPoints(2500, cfg), "the old tree points, all accounted for")
ok(p.msgs[1] and p.msgs[1]:find("at most 250 points", 1, true) and p.msgs[1]:find("170 nodes were refunded", 1, true)
	and p.msgs[1]:find("373 points became Paragon", 1, true), "the player is told: " .. tostring(p.msgs[1]))
-- the second login does nothing
local before1, before2 = rows[1].nodes, rows[2].nodes
local again = mkPlayer(2500, p.st)
login.onLogin(again)
eq(rows[1].nodes, before1); eq(rows[2].nodes, before2, "second login: nothing cut")
eq(again.st[Chaos.storage.treeCapLegacy], 82, "second login: nothing kept twice")
for _, msg in ipairs(again.msgs) do ok(not msg:find("at most 250", 1, true), "second login: no migration message") end

-- a level 300 character under the old rule (73 nodes): nothing cut, it simply gains points, no message
local small = allocate("warrior", 73)
rows = {{preset = 1, name = "Preset 1", nodes = Core.formatAlloc(small, {})}}
p = mkPlayer(300)
login.onLogin(p)
eq(count(rows[1].nodes), 73, "level 300: kept"); eq(p.st[Chaos.storage.treeCapMigrated], 1, "recorded")
eq(ChaosPassiveTree.internal.totalPoints(p), 96, "96 points now: 23 to spend")
eq(#p.msgs, 0, "no message when nothing changed")

-- a new character: recorded, nothing else
rows = {}
p = mkPlayer(1)
login.onLogin(p)
eq(p.st[Chaos.storage.treeCapMigrated], 1); eq(#p.msgs, 0)

-- the loadouts are cut to the new budget
local trimmedTo
ChaosLoadouts = {trimNodes = function(_, maxNodes) trimmedTo = maxNodes; return 4 end}
rows = {{preset = 1, name = "Preset 1", nodes = Core.formatAlloc(full, {})}}
p = mkPlayer(1200, {[Chaos.storage.paragonConverted] = 50})
login.onLogin(p)
eq(trimmedTo, 231, "loadouts cut to the new tree budget")
eq(count(rows[1].nodes), 231, "level 1200 with an exchange: 231 nodes")
eq(p.st[Chaos.storage.treeCapLegacy], 17, "17 kept")
ChaosLoadouts = nil

-- ------------------------------------------------------------------------------------------------ the exchange at the cap
rows = {{preset = 1, name = "Preset 1", nodes = Core.formatAlloc(allocate("warrior", 240), {})}}
p = mkPlayer(2500, {[Chaos.storage.treeCapMigrated] = 1})
eq(P.treeFree(p), 10, "10 free points at the cap")
local par0 = P.pointsOf(p)
P.actions.paragonConvert(p, {n = 4})
eq(ChaosPassiveTree.internal.totalPoints(p), 246, "the tree drops by 4")
eq(P.treeFree(p), 6, "6 free left")
eq(P.pointsOf(p), par0 + 4, "Paragon gains exactly 4")

-- the window gets the budget with the points
sent = {}
ChaosPassiveTree.internal.sendPoints(p)
local b
for _, s in ipairs(sent) do if s.action == "treeBudget" then b = s.data end end
ok(b and b.total == 246 and b.cap == 250 and b.over == 0, "treeBudget {total, cap, over}")

print("passivetree_cap_test: " .. checks .. " checks OK")
