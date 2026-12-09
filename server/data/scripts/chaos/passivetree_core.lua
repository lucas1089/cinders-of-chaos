-- Passive tree rules without engine calls (passivetree.lua, buildshare.lua, loadouts.lua, inspect.lua;
-- tests: server/tests/passivetree_plan_test.lua). Numbers in passivetree_config.lua. Lua 5.1 / LuaJIT and Lua 5.3.
--
--   ChaosPassiveTreeCore.parseAlloc(text)             ids, masteries of a saved allocation text (see below)
--   ChaosPassiveTreeCore.formatAlloc(ids, masteries)  the text; ids sorted, mastery choices only for listed mastery ids
--   ChaosPassiveTreeCore.isMastery(node)              the node offers effects to choose from (node.m)
--   ChaosPassiveTreeCore.nodeStats(node, variantKey, choice, laneKey)   the stats a node gives (variant, lane, or the chosen effect)
--   ChaosPassiveTreeCore.treeLane(tree, ids, stored, vocId, keyOf, baseOf)   the class lane the plain nodes read (O305)
--   ChaosPassiveTreeCore.cleanMasteries(tree, ids, masteries)  only allocated mastery nodes with a valid choice
--   ChaosPassiveTreeCore.toMap(raw) / toList(map)     masteries from a request ({{id, choice}} or {[id] = choice}) / to JSON
--   ChaosPassiveTreeCore.validatePlan(tree, current, currentMasteries, plan, ctx)   a whole planned allocation, see there
--   ChaosPassiveTreeCore.checkMasteryChange(tree, current, masteries, id, choice)  changing the effect of a saved mastery
--   ChaosPassiveTreeCore.reworkedSince(list, seen, tree, variantKey) / dropNodes(tree, ids, drop)   the free refund of reworked nodes
--   ChaosPassiveTreeCore.debt(held, total)           nodes held above the points owned (0 or more); never a reason to remove any
--   ChaosPassiveTreeCore.levelPoints / budget / exchangeStorage / refundOrder / migration   point bands and cap (O899)
--   ChaosPassiveTreeCore.keystoneKind(node)          "archetype" | "pair" | "line" | "ascension" | nil (O447, see "keystones")
--   ChaosPassiveTreeCore.countKeystones(tree, ids)   how many keystones a node set holds (the number the cap limits)
--   ChaosPassiveTreeCore.checkKeystones(tree, ids, cfg)   true, or nil + the refusal text + "keystones" (the cap of O447)
--   ChaosPassiveTreeCore.overCapPresets(tree, rows, cfg)   the saved presets that hold more keystones than the cap
--
-- Saved allocation text (the `nodes` column of chaos_passive_tree and the `tree` column of chaos_loadouts):
--   "2,3,9"              node ids (root excluded), as before
--   "2,3,9,665|665:2"    the same, then "|" and the chosen effect of each allocated mastery node (id:choice)
-- A text without "|" is read exactly as before, so every saved tree stays valid.
--
-- Mastery nodes (node.m = {{customStats of effect 1}, {effect 2}, ...} in passivetree_data.lua, from `masteries` in the
-- client's nodes.lua): one point like every node; the player picks one effect when the node is planned (free). Changing
-- the effect of a saved mastery costs the single-node refund price (respec.lua); a refund or reset drops the choice.

ChaosPassiveTreeCore = ChaosPassiveTreeCore or {}
local M = ChaosPassiveTreeCore

local function config(cfg)
	return cfg or ChaosPassiveTreeConfig or {maxPlanNodes = 300, keystoneMax = 3}
end

local function int(value)
	local n = tonumber(value)
	if not n or n ~= n or n == math.huge or n == -math.huge or n ~= math.floor(n) then
		return nil
	end
	return n
end

-- nodes held above the points owned (O190: a lost level makes this positive; the allocation stays, see passivetree.lua)
function M.debt(held, total)
	return math.max(0, (tonumber(held) or 0) - math.max(0, tonumber(total) or 0))
end

-- ------------------------------------------------------------------------------------------------ point budget (O899)
-- The rules of Chaos.passive (chaos_constants.lua): `p` is that table (or a test's copy), read only.
--   levelPoints(level, p)                       tree points of the levels alone, by the bands (no cap)
--   legacyLevelPoints(level, p)                 the same by the rule before O899 (p.legacy: 1 per 4 levels from 8)
--   budget(level, extra, bosses, converted, p)  tree, overflow, raw: the tree's points (capped), the points past the cap
--                                               (Paragon points), and levels + extra + bosses before the cap
--   exchangeStorage(n, raw, converted, p)       what the exchange of n free tree points adds to the converted storage
--   refundOrder(tree, ids)                      the allocated ids, the first one the first to refund when a tree is cut
--   migration(tree, ctx, p)                     what the O899 migration of one character does (see there)
local function passiveCfg(p)
	return p or (Chaos and Chaos.passive) or {}
end

local function whole(n)
	n = tonumber(n) or 0
	if n ~= n or n == math.huge or n == -math.huge then
		return 0
	end
	return math.floor(n)
end

-- 1 point per levelsPerPoint levels inside each band; a band ends where the next one starts. The level that starts a
-- band counts for the band before it (level 100 closes the 8-100 band: 46 points).
function M.levelPoints(level, p)
	p = passiveCfg(p)
	level = whole(level)
	local bands = p.bands
	if type(bands) ~= "table" or #bands == 0 then
		bands = {{fromLevel = p.startLevel or 8, levelsPerPoint = p.levelsPerPoint or 4}}
	end
	local total = 0
	for i, band in ipairs(bands) do
		local from = band.fromLevel
		local to = bands[i + 1] and bands[i + 1].fromLevel or math.huge
		if level > from then
			total = total + math.floor((math.min(level, to) - from) / band.levelsPerPoint)
		end
	end
	return total
end

function M.legacyLevelPoints(level, p)
	local old = passiveCfg(p).legacy or {startLevel = 8, levelsPerPoint = 4}
	return math.floor(math.max(0, whole(level) - old.startLevel) / old.levelsPerPoint)
end

-- converted: the free points the character exchanged for Paragon points (Chaos.storage.paragonConverted). They come off
-- the raw points before the cap, so a character that exchanged points early reaches the full tree later, but always
-- reaches it.
function M.budget(level, extra, bosses, converted, p)
	p = passiveCfg(p)
	local raw = M.levelPoints(level, p) + math.max(0, whole(extra)) + math.max(0, whole(bosses))
	local left = raw - math.max(0, whole(converted))
	local cap = p.cap or math.huge
	local tree = math.max(0, math.min(cap, left))
	local overflow = math.max(0, left - cap)
	return tree, overflow, raw
end

-- Exchanging n free tree points must move n points. Past the cap the points over it are Paragon points already, so the
-- converted storage first takes them in (raw - converted - cap), then the n: the tree drops by n, Paragon gains n x ratio.
function M.exchangeStorage(n, raw, converted, p)
	p = passiveCfg(p)
	local cap = p.cap or math.huge
	return whole(n) + math.max(0, whole(raw) - math.max(0, whole(converted)) - cap)
end

-- The saved text keeps the ids sorted, not the order they were taken in. A tree grows outward from the start, so the
-- node farthest from the start (steps through allocated nodes) is refunded first, ties to the higher id. Removing a node
-- at the largest distance never cuts another node off: no other node's shortest way to the start runs through it.
-- Nodes not connected to the start come first (they give nothing to keep).
function M.refundOrder(tree, ids)
	local set = {}
	for _, id in ipairs(ids or {}) do
		set[id] = true
	end
	local dist = {[tree.root] = 0}
	local queue, head = {tree.root}, 1
	while head <= #queue do
		local current = queue[head]
		head = head + 1
		local node = tree.nodes[current]
		for _, nb in ipairs(node and node.n or {}) do
			if set[nb] and dist[nb] == nil then
				dist[nb] = dist[current] + 1
				queue[#queue + 1] = nb
			end
		end
	end
	local out = {}
	for _, id in ipairs(ids or {}) do
		if id ~= tree.root then
			out[#out + 1] = id
		end
	end
	table.sort(out, function(a, b)
		local da, db = dist[a] or math.huge, dist[b] or math.huge
		if da ~= db then
			return da > db
		end
		return a > b
	end)
	return out
end

-- The O899 migration of one character, once (passivetree.lua migrateCap). ctx = {level, extra, bosses, converted,
-- presets = {{preset, nodes = {ids}}, ...}}. Every point the old rule gave stays a point:
--   * each preset keeps at most the new tree budget, plus the nodes it already held over the old budget (O190: a
--     death's debt is not taken now); the nodes over that are refunded, farthest from the start first (refundOrder)
--   * the tree points past the cap are Paragon points by the rule itself (budget overflow); the points the old rule gave
--     above the new one (levels 860 and up, before the cap) are kept as Paragon points too: `legacy`
-- Returns {tree, overflow, oldTree, legacy, presets = {{preset, keep = {ids}, removed = {ids}}}}.
function M.migration(tree, ctx, p)
	p = passiveCfg(p)
	local level, extra, bosses, converted = ctx.level, ctx.extra, ctx.bosses, ctx.converted
	local newTree, overflow = M.budget(level, extra, bosses, converted, p)
	local oldTree = math.max(0, M.legacyLevelPoints(level, p) + math.max(0, whole(extra)) + math.max(0, whole(bosses))
		- math.max(0, whole(converted)))
	local legacy = math.max(0, M.legacyLevelPoints(level, p) - M.levelPoints(level, p))
	local out = {tree = newTree, overflow = overflow, oldTree = oldTree, legacy = legacy, presets = {}}
	for _, row in ipairs(ctx.presets or {}) do
		local nodes = row.nodes or {}
		local held = #nodes
		local keepN = math.min(held, newTree + M.debt(held, oldTree))
		local order = M.refundOrder(tree, nodes)
		local removed, drop = {}, {}
		for i = 1, held - keepN do
			removed[#removed + 1] = order[i]
			drop[order[i]] = true
		end
		local keep = {}
		for _, id in ipairs(nodes) do
			if not drop[id] then
				keep[#keep + 1] = id
			end
		end
		out.presets[#out.presets + 1] = {preset = row.preset, keep = keep, removed = removed}
	end
	return out
end

-- ------------------------------------------------------------------------------------------------ keystones (O447)
-- Owner decision 2026-11-09: a character holds at most config.keystoneMax (3) keystones. What counts is read from the
-- tree data, never from a list: a node is a keystone when its stats, or the stats of one of its class variants, carry a
-- keystone flag (ks*, ar* or rt*; the ct* flags are class notables, not keystones). The kinds and what they hold today:
--   "archetype"  an ar* flag in the node's own stats (the build archetypes, rounds 1 to 4)               27 nodes
--   "pair"       ks* flags only in the class variants (`v`): the nodes 621 and 624, one keystone per class   2 nodes
--   "line"       a ks* flag in the own stats of a node several classes may take (369, 376, 383, 390)       4 nodes
--   "ascension"  a ks* flag in the own stats of a node one class may take (the class sections)             14 nodes
--   "rite"       an rt* flag in the own stats (the rotation rites 709 and 710, O873 item 6)                  2 nodes
-- All five count: a keystone is a keystone whatever its price or its place on the map, and the client marks the same 49
-- nodes with isKeystone. Mastery nodes (node.m) and the ct* class notables never count. The cap is per character (the
-- active preset); a loadout or a build code is checked the same way when it is loaded or imported.
local kindMemo = setmetatable({}, {__mode = "k"})

local function flagPrefix(stats)
	local found
	for stat in pairs(stats or {}) do
		if type(stat) == "string" then
			if stat:match("^ar%u") then
				return "ar"
			elseif stat:match("^rt%u") then
				return "rt"
			elseif stat:match("^ks%u") then
				found = "ks"
			end
		end
	end
	return found
end

local function classCount(node)
	local n = 0
	for _ in pairs(node.c or {}) do
		n = n + 1
	end
	return n
end

function M.keystoneKind(node)
	if type(node) ~= "table" or M.isMastery(node) then
		return nil
	end
	local memo = kindMemo[node]
	if memo ~= nil then
		return memo or nil
	end
	local kind = false
	local own = flagPrefix(node.s)
	if own == "ar" then
		kind = "archetype"
	elseif own == "rt" then
		kind = "rite"
	elseif own == "ks" then
		kind = classCount(node) == 1 and "ascension" or "line"
	else
		for _, stats in pairs(node.v or {}) do
			if flagPrefix(stats) then
				kind = "pair"
				break
			end
		end
	end
	kindMemo[node] = kind
	return kind or nil
end

function M.isKeystone(node)
	return M.keystoneKind(node) ~= nil
end

-- the keystones among ids (a list, or a set {[id] = true}; the root and unknown ids are ignored, an id twice counts
-- once): count, list of ids (sorted)
function M.countKeystones(tree, ids)
	local list, seen = {}, {}
	local function take(id)
		id = int(id)
		if id and not seen[id] and id ~= tree.root and M.keystoneKind(tree.nodes[id]) then
			seen[id] = true
			list[#list + 1] = id
		end
	end
	for key, value in pairs(ids or {}) do
		if type(value) == "boolean" then
			take(key)
		else
			take(value)
		end
	end
	table.sort(list)
	return #list, list
end

function M.keystoneMax(cfg)
	local max = int(config(cfg).keystoneMax)
	return max and max >= 0 and max or 3
end

-- the refusal every door gives (English; i18n_strings.lua has the pt-BR line)
function M.keystoneRefusal(cfg)
	return string.format("You can hold at most %d keystones. Refund one to take another.", M.keystoneMax(cfg))
end

-- true when ids hold no more keystones than the cap, else nil, the refusal text, "keystones", the count
function M.checkKeystones(tree, ids, cfg)
	local count = M.countKeystones(tree, ids)
	if count > M.keystoneMax(cfg) then
		return nil, M.keystoneRefusal(cfg), "keystones", count
	end
	return true
end

-- rows = {{preset, name, nodes = {ids}}}: the ones over the cap, as {preset, keystones = n}
function M.overCapPresets(tree, rows, cfg)
	local out = {}
	for _, row in ipairs(rows or {}) do
		local count = M.countKeystones(tree, row.nodes)
		if count > M.keystoneMax(cfg) then
			out[#out + 1] = {preset = row.preset, keystones = count}
		end
	end
	return out
end

-- ------------------------------------------------------------------------------------------------ saved text
function M.parseAlloc(text)
	text = tostring(text or "")
	local idPart, rest = text:match("^([^|]*)|(.*)$")
	idPart = idPart or text
	local ids, seen = {}, {}
	for token in idPart:gmatch("%d+") do
		local id = tonumber(token)
		if id and id > 0 and not seen[id] then
			seen[id] = true
			ids[#ids + 1] = id
		end
	end
	local masteries = {}
	for id, choice in (rest or ""):gmatch("(%d+):(%d+)") do
		id, choice = tonumber(id), tonumber(choice)
		if seen[id] and choice > 0 then
			masteries[id] = choice
		end
	end
	return ids, masteries
end

function M.formatAlloc(ids, masteries)
	local copy, set = {}, {}
	for i, id in ipairs(ids or {}) do
		copy[i] = id
		set[id] = true
	end
	table.sort(copy)
	local text = table.concat(copy, ",")
	local keys = {}
	for id, choice in pairs(masteries or {}) do
		if set[id] and int(choice) and choice > 0 then
			keys[#keys + 1] = id
		end
	end
	if #keys == 0 then
		return text
	end
	table.sort(keys)
	local parts = {}
	for i, id in ipairs(keys) do
		parts[i] = id .. ":" .. masteries[id]
	end
	return text .. "|" .. table.concat(parts, ",")
end

-- ------------------------------------------------------------------------------------------------ mastery nodes
function M.isMastery(node)
	return type(node) == "table" and type(node.m) == "table" and #node.m > 0
end

function M.validChoice(node, choice)
	choice = int(choice)
	return M.isMastery(node) and choice ~= nil and choice >= 1 and choice <= #node.m
end

-- the stats a node gives: a mastery its chosen effect (nothing without a choice), a keystone the variant of
-- variantKey when it has one, a plain node (own stats `s`) the class lane of laneKey (variantKey when no laneKey is
-- given), else its own stats. laneKey is the lane the saved tree was made under (treeLane, O305): an ascension keeps it.
function M.nodeStats(node, variantKey, choice, laneKey)
	if not node then
		return nil
	end
	if M.isMastery(node) then
		return M.validChoice(node, choice) and node.m[int(choice)] or nil
	end
	local key = variantKey
	if node.s and laneKey then
		key = laneKey
	end
	return (node.v and key and node.v[key]) or node.s
end

function M.cleanMasteries(tree, ids, masteries)
	local out = {}
	for _, id in ipairs(ids or {}) do
		local choice = masteries and masteries[id]
		if M.validChoice(tree.nodes[id], choice) then
			out[id] = int(choice)
		end
	end
	return out
end

-- a request's masteries: a list {{id = n, choice = c}} (what the client sends) or a map {[id] = c} / {["id"] = c}.
-- Returns a map, or nil + error for anything malformed (an id twice is malformed too).
function M.toMap(raw)
	local out = {}
	if raw == nil then
		return out
	end
	if type(raw) ~= "table" then
		return nil, "Malformed request."
	end
	local count = 0
	for key, value in pairs(raw) do
		local id, choice
		if type(value) == "table" then
			id, choice = int(value.id), int(value.choice)
		else
			id, choice = int(key), int(value)
		end
		count = count + 1
		if not id or not choice or id < 1 or count > 64 then
			return nil, "Malformed request."
		end
		if out[id] then
			return nil, string.format("Mastery node %d is in the request twice.", id)
		end
		out[id] = choice
	end
	return out
end

function M.toList(map)
	local list = {}
	for id, choice in pairs(map or {}) do
		list[#list + 1] = {id = id, choice = choice}
	end
	table.sort(list, function(a, b)
		return a.id < b.id
	end)
	return list
end

-- ------------------------------------------------------------------------------------------------ the planner
-- ids of `set` (a set of node ids, root excluded) reached from the root through `set`, as a set
local function reach(tree, set)
	local reached, queue, head = {[tree.root] = true}, {tree.root}, 1
	while head <= #queue do
		local current = queue[head]
		head = head + 1
		local node = tree.nodes[current]
		for _, neighbour in ipairs(node and node.n or {}) do
			if set[neighbour] and not reached[neighbour] then
				reached[neighbour] = true
				queue[#queue + 1] = neighbour
			end
		end
	end
	return reached
end
M.reach = reach

-- The plan without the nodes the character already holds (a plan made from a view of the tree that was a step behind the
-- server: a refund, a second window, a reply still on its way). Holding a node already is what the plan wants, so it is no
-- reason to refuse the rest: plan.nodes / plan.masteries are copied without those ids. Returns the new plan and the number
-- of nodes dropped; a malformed plan is returned as it is (validatePlan refuses it).
function M.dropOwned(current, plan)
	if type(plan) ~= "table" or type(plan.nodes) ~= "table" then
		return plan, 0
	end
	local owned = {}
	for _, id in ipairs(current or {}) do
		owned[id] = true
	end
	local nodes, dropped = {}, 0
	for _, value in ipairs(plan.nodes) do
		local id = int(value)
		if id and owned[id] then
			dropped = dropped + 1
		else
			nodes[#nodes + 1] = value
		end
	end
	if dropped == 0 then
		return plan, 0
	end
	local masteries = plan.masteries
	if type(masteries) == "table" then
		local kept = {}
		for key, value in pairs(masteries) do
			local isEntry = type(value) == "table"
			local id = isEntry and int(value.id) or int(key)
			if not (id and owned[id]) then
				if isEntry then
					kept[#kept + 1] = value -- a list of {id, choice} stays a list
				else
					kept[key] = value -- a map {[id] = choice} stays a map
				end
			end
		end
		masteries = kept
	end
	return {nodes = nodes, masteries = masteries}, dropped
end

-- A whole planned allocation (planApply), checked like a save of the saved nodes plus the plan:
--   tree             passivetree_data.lua
--   current          the saved node ids (list), currentMasteries their chosen effects ({[id] = choice})
--   plan             {nodes = {ids to add, in any order}, masteries = {{id, choice}} or {[id] = choice}}
--   ctx              {classKey, allowed = function(node, classKey) -> bool (ChaosClassTree.allowed; default: unmarked
--                     nodes only), points = passive points owned, maxNodes = request cap (config maxPlanNodes)}
-- Rules: a table; 1..maxNodes ids; every id a known node (not the root), not twice, not already allocated, one the class
-- may hold; saved + planned nodes <= points; every planned node connected to the root through saved and planned nodes
-- (a breadth-first walk); every planned mastery node has a valid choice; a choice only for planned mastery nodes (a
-- saved one changes through checkMasteryChange, which is priced).
-- Returns {ids = saved then planned (list), added = planned (list), masteries = saved + planned choices (map)} or
-- nil, error text, error code ("malformed", "empty", "size", "unknown", "duplicate", "owned", "class", "points",
-- "disconnected", "keystones" (saved + planned hold more keystones than config.keystoneMax), "mastery").
function M.validatePlan(tree, current, currentMasteries, plan, ctx, cfg)
	cfg = config(cfg)
	ctx = ctx or {}
	if type(plan) ~= "table" or type(plan.nodes) ~= "table" then
		return nil, "Malformed request.", "malformed"
	end
	local raw = plan.nodes
	local n = 0
	for _ in pairs(raw) do
		n = n + 1
	end
	if n == 0 then
		return nil, "Nothing is planned.", "empty"
	end
	local cap = ctx.maxNodes or cfg.maxPlanNodes or 300
	if n > cap or #raw ~= n then
		return nil, n > cap and string.format("The plan is too large (at most %d nodes).", cap) or "Malformed request.",
			n > cap and "size" or "malformed"
	end
	local allowed = ctx.allowed or function(node, classKey)
		return not node.c or (classKey ~= nil and node.c[classKey] == true)
	end
	local owned = {}
	for _, id in ipairs(current or {}) do
		owned[id] = true
	end
	local set, added = {}, {}
	for _, value in ipairs(raw) do
		local id = int(value)
		local node = id and tree.nodes[id]
		if not node or id == tree.root then
			return nil, "Unknown node in the plan.", "unknown"
		end
		if set[id] then
			return nil, string.format("Node %d is in the plan twice.", id), "duplicate"
		end
		if owned[id] then
			return nil, string.format("Node %d is already allocated.", id), "owned"
		end
		if not allowed(node, ctx.classKey) then
			return nil, string.format("Node %d belongs to another class.", id), "class"
		end
		set[id] = true
		added[#added + 1] = id
	end
	local points = math.max(0, math.floor(tonumber(ctx.points) or 0))
	local total = #(current or {}) + #added
	if total > points then
		return nil, string.format("The plan needs %d points; you have %d free.", #added, math.max(0, points - #(current or {}))),
			"points"
	end
	local all = {}
	for id in pairs(owned) do
		all[id] = true
	end
	for id in pairs(set) do
		all[id] = true
	end
	local reached = reach(tree, all)
	table.sort(added)
	for _, id in ipairs(added) do
		if not reached[id] then
			return nil, string.format("Node %d is not connected to your allocated nodes.", id), "disconnected"
		end
	end
	-- the keystone cap (O447): saved + planned, a plan that goes over it is refused whole
	local capOk, capText, capCode = M.checkKeystones(tree, all, cfg)
	if not capOk then
		return nil, capText, capCode
	end
	local choices, err = M.toMap(plan.masteries)
	if not choices then
		return nil, err, "malformed"
	end
	for id, choice in pairs(choices) do
		local node = tree.nodes[id]
		if not M.isMastery(node) then
			return nil, string.format("Node %d is not a mastery node.", id), "mastery"
		end
		if owned[id] then
			return nil, "A saved mastery changes its effect with Change effect (a priced respec), not with a plan.", "mastery"
		end
		if not set[id] then
			return nil, string.format("Mastery node %d is not in the plan.", id), "mastery"
		end
		if not M.validChoice(node, choice) then
			return nil, string.format("Mastery node %d has no effect %d.", id, choice), "mastery"
		end
	end
	local masteries = M.cleanMasteries(tree, current, currentMasteries)
	for _, id in ipairs(added) do
		if M.isMastery(tree.nodes[id]) then
			if not choices[id] then
				return nil, string.format("Choose an effect for the mastery node %d.", id), "mastery"
			end
			masteries[id] = choices[id]
		end
	end
	local ids = {}
	for _, id in ipairs(current or {}) do
		ids[#ids + 1] = id
	end
	for _, id in ipairs(added) do
		ids[#ids + 1] = id
	end
	return {ids = ids, added = added, masteries = masteries}
end

-- the effect of a saved mastery node changes: true, or nil + error text
function M.checkMasteryChange(tree, current, masteries, id, choice)
	id, choice = int(id), int(choice)
	local node = id and tree.nodes[id]
	if not M.isMastery(node) then
		return nil, "That is not a mastery node."
	end
	local held = false
	for _, other in ipairs(current or {}) do
		held = held or other == id
	end
	if not held then
		return nil, "That mastery is not allocated: plan it and choose its effect there."
	end
	if not M.validChoice(node, choice) then
		return nil, "That mastery has no such effect."
	end
	if masteries and masteries[id] == choice then
		return nil, "That effect is already chosen."
	end
	return true
end

-- ------------------------------------------------------------------------------------------------ reworked nodes
-- A node whose meaning changed a lot (config `reworked`: {{version, ids}}, append only) is refunded once, for free:
-- the saved trees lose it, and the nodes only connected through it, at the first login after its version.
-- reworkedSince(list, seen, tree, variantKey) -> set of the ids reworked after version `seen` (a storage value; -1 /
-- nil = none seen), the newest version (seen when there is nothing newer). An entry with `lanes = true` also reworks,
-- for a character whose variant key is `variantKey`, every plain node that has a class lane for that key (the
-- generated re-skin of the tree for one class, tools/gen_class_lanes.lua): its stat changed for that class only.
function M.reworkedSince(list, seen, tree, variantKey)
	seen = tonumber(seen) or -1
	local set, newest, any = {}, seen, false
	for _, entry in ipairs(list or {}) do
		local v = tonumber(entry.version) or 0
		if v > seen then
			for _, id in ipairs(entry.ids or {}) do
				set[id] = true
				any = true
			end
			if entry.lanes and tree and variantKey then
				for id, node in pairs(tree.nodes) do
					if node.s and node.v and node.v[variantKey] then
						set[id] = true
						any = true
					end
				end
			end
		end
		if v > newest then
			newest = v
		end
	end
	return set, newest, any
end

-- ------------------------------------------------------------------------------------------------ tree lane (O305)
-- The plain nodes (own stats `s`) read a class lane (`v`); each class has its own. An ascension (or a switch between the
-- classes of one line) would change what every allocated plain node gives. The saved tree keeps the lane it was made
-- under instead: the same nodes stay with the same stats. The lane moves to the character's own class when nothing
-- would change (an empty tree after a reset, or no allocated node that differs between the two lanes). Keystones and
-- masteries never read the lane (a keystone is the class's own: variantKey).
-- treeLane(tree, ids, stored, vocId, keyOf, baseOf) -> laneKey, vocation id to record. `stored` is the vocation id the
-- tree was made under (Chaos.storage.passiveLane; < 0 = not recorded: the character's own class, which is what an
-- unrecorded tree has been reading). A recorded vocation of another line means nothing any more (a store change: the
-- class nodes of the old line are refunded elsewhere) and gives the own class.
local function sameStats(a, b)
	for k, v in pairs(a or {}) do
		if (b or {})[k] ~= v then return false end
	end
	for k, v in pairs(b or {}) do
		if (a or {})[k] ~= v then return false end
	end
	return true
end

function M.treeLane(tree, ids, stored, vocId, keyOf, baseOf)
	local own = keyOf(vocId)
	stored = tonumber(stored) or -1
	if stored < 0 or stored == vocId then
		return own, vocId
	end
	local storedBase = (baseOf and baseOf[stored]) or stored
	local ownBase = (baseOf and baseOf[vocId]) or vocId
	local old = keyOf(stored)
	if storedBase ~= ownBase or not old or not own or old == own then
		return own, vocId
	end
	for _, id in ipairs(ids or {}) do
		local node = tree.nodes[id]
		if node and node.s and not M.isMastery(node) and not sameStats(M.nodeStats(node, old), M.nodeStats(node, own)) then
			return old, stored
		end
	end
	return own, vocId
end

-- laneDiff(tree, oldKey, newKey) -> set of the plain nodes (shared stats, no mastery) that give other stats under
-- the two keys
function M.laneDiff(tree, oldKey, newKey)
	local function same(a, b)
		for k, v in pairs(a or {}) do
			if (b or {})[k] ~= v then return false end
		end
		for k, v in pairs(b or {}) do
			if (a or {})[k] ~= v then return false end
		end
		return true
	end
	local set = {}
	for id, node in pairs(tree.nodes) do
		if node.s and not node.m and not same(M.nodeStats(node, oldKey), M.nodeStats(node, newKey)) then
			set[id] = true
		end
	end
	return set
end

-- dropNodes(tree, ids, drop) -> kept (list, in the order of ids), removed (list of {id, why = "reworked" |
-- "disconnected"}). The ids are a saved allocation (root excluded); drop is a set of ids.
function M.dropNodes(tree, ids, drop)
	local set, order, removed = {}, {}, {}
	for _, id in ipairs(ids or {}) do
		if drop[id] then
			removed[#removed + 1] = {id = id, why = "reworked"}
		elseif not set[id] then
			set[id] = true
			order[#order + 1] = id
		end
	end
	if #removed == 0 then
		return order, removed
	end
	local reached = reach(tree, set)
	local kept = {}
	for _, id in ipairs(order) do
		if reached[id] then
			kept[#kept + 1] = id
		else
			removed[#removed + 1] = {id = id, why = "disconnected"}
		end
	end
	return kept, removed
end

return ChaosPassiveTreeCore
