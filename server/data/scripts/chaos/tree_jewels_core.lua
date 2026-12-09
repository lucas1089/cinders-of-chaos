-- tree_jewels_core.lua: tree jewels (O949). Pure rules, no engine calls; numbers in tree_jewels_config.lua, engine glue
-- in tree_jewels.lua, tests in tests/tree_jewels_test.lua, balance in tools/tree_jewels_model.py.
-- server/README.md "Tree jewels (O949)".
--   K.count(cfg)                         -> number of jewel items (#kinds x #grades)
--   K.itemId(cfg, kind, grade)           -> server item id or nil
--   K.index(cfg, id)                     -> jewel index 1 .. count of an item id (the byte of a build code), or nil
--   K.parse(cfg, id)                     -> kind, grade of an item id, or nil
--   K.idOfIndex(cfg, index)              -> item id of a jewel index, or nil
--   K.name(cfg, id)                      -> "Flawless Blood Jewel"
--   K.stats(cfg, id)                     -> the stats table of a jewel (a copy) or nil
--   K.sockets(tree)                      -> sorted list of the socket node ids (nodes with j = true)
--   K.slot(sockets, node)                -> 1 .. #sockets, or nil when node is no socket
--   K.unpack(cfg, values, sockets)       -> {[node] = jewel index} from the storage values (list of numbers)
--   K.pack(cfg, map, sockets)            -> list of storage values for {[node] = jewel index}
--   K.active(cfg, map, allocated)        -> sorted list of {node, index} that count (allocated, lowest ids, maxActive)
--   K.addBonuses(cfg, map, allocated, bonuses) -> bonuses with the stats of the active jewels added
--   K.setCheck(cfg, map, sockets, allocated, node, id, have) -> true | false, reason
--   K.takeCheck(cfg, map, sockets, node)  -> true | false, reason
--   K.gradeFor(cfg, level)               -> grade index for a monster level, or nil below drop.minLevel
--   K.dropChance(cfg, tier, itemFind)    -> chance 0 .. 1 of a jewel for a kill of that loot tier
--   K.roll(cfg, tier, level, itemFind, rnd, forced) -> item id or nil (rnd() in [0, 1): one draw for the chance, one for the kind)
-- Lua 5.1 / LuaJIT and Lua 5.3.

ChaosTreeJewelsCore = ChaosTreeJewelsCore or {}
local K = ChaosTreeJewelsCore

local floor, max, min = math.floor, math.max, math.min

K.reasons = {noSocket = "noSocket", notAllocated = "notAllocated", filled = "filled", empty = "empty",
	noJewel = "noJewel"}

local function int(v)
	v = tonumber(v)
	if v == nil or v ~= v then
		return nil
	end
	return floor(v)
end

function K.count(cfg)
	return #cfg.kinds * #cfg.grades
end

function K.itemId(cfg, kind, grade)
	kind, grade = int(kind), int(grade)
	if not kind or not grade or kind < 1 or kind > #cfg.kinds or grade < 1 or grade > #cfg.grades then
		return nil
	end
	return cfg.firstItem + (kind - 1) * #cfg.grades + (grade - 1)
end

function K.index(cfg, id)
	id = int(id)
	if not id then
		return nil
	end
	local i = id - cfg.firstItem + 1
	if i < 1 or i > K.count(cfg) then
		return nil
	end
	return i
end

function K.parse(cfg, id)
	local i = K.index(cfg, id)
	if not i then
		return nil
	end
	local g = #cfg.grades
	return floor((i - 1) / g) + 1, (i - 1) % g + 1
end

function K.idOfIndex(cfg, index)
	index = int(index)
	if not index or index < 1 or index > K.count(cfg) then
		return nil
	end
	return cfg.firstItem + index - 1
end

function K.name(cfg, id)
	local kind, grade = K.parse(cfg, id)
	if not kind then
		return "?"
	end
	return cfg.grades[grade].name .. " " .. cfg.kinds[kind].name
end

function K.stats(cfg, id)
	local kind, grade = K.parse(cfg, id)
	if not kind then
		return nil
	end
	local out = {}
	for k, v in pairs(cfg.kinds[kind].stats[grade]) do
		out[k] = v
	end
	return out
end

function K.sockets(tree)
	local out = {}
	for id, node in pairs((tree and tree.nodes) or {}) do
		if type(node) == "table" and node.j then
			out[#out + 1] = id
		end
	end
	table.sort(out)
	return out
end

function K.slot(sockets, node)
	node = int(node)
	for i, id in ipairs(sockets or {}) do
		if id == node then
			return i
		end
	end
	return nil
end

function K.unpack(cfg, values, sockets)
	local map = {}
	local per = cfg.perKey
	for i, node in ipairs(sockets) do
		local key = floor((i - 1) / per) + 1
		local shift = (i - 1) % per
		local v = max(0, int(values and values[key]) or 0)
		local idx = floor(v / (16 ^ shift)) % 16
		if idx >= 1 and idx <= K.count(cfg) then
			map[node] = idx
		end
	end
	return map
end

function K.pack(cfg, map, sockets)
	local per = cfg.perKey
	local values = {}
	for key = 1, cfg.storage.socketKeys do
		values[key] = 0
	end
	for i, node in ipairs(sockets) do
		local idx = int(map and map[node]) or 0
		if idx >= 1 and idx <= K.count(cfg) then
			local key = floor((i - 1) / per) + 1
			if key <= cfg.storage.socketKeys then
				values[key] = values[key] + idx * floor(16 ^ ((i - 1) % per))
			end
		end
	end
	return values
end

local function allocSet(allocated)
	local set = {}
	for _, id in ipairs(allocated or {}) do
		set[id] = true
	end
	return set
end

function K.active(cfg, map, allocated)
	local set = allocSet(allocated)
	local nodes = {}
	for node, idx in pairs(map or {}) do
		if set[node] and K.idOfIndex(cfg, idx) then
			nodes[#nodes + 1] = node
		end
	end
	table.sort(nodes)
	local out = {}
	for i = 1, min(#nodes, cfg.maxActive) do
		out[i] = {node = nodes[i], index = map[nodes[i]]}
	end
	return out
end

function K.addBonuses(cfg, map, allocated, bonuses)
	bonuses = bonuses or {}
	for _, e in ipairs(K.active(cfg, map, allocated)) do
		for stat, v in pairs(K.stats(cfg, K.idOfIndex(cfg, e.index)) or {}) do
			bonuses[stat] = (bonuses[stat] or 0) + v
		end
	end
	return bonuses
end

function K.setCheck(cfg, map, sockets, allocated, node, id, have)
	if not K.slot(sockets, node) then
		return false, K.reasons.noSocket
	end
	if not allocSet(allocated)[int(node)] then
		return false, K.reasons.notAllocated
	end
	if map and map[int(node)] then
		return false, K.reasons.filled
	end
	if not K.index(cfg, id) or not have then
		return false, K.reasons.noJewel
	end
	return true
end

function K.takeCheck(cfg, map, sockets, node)
	if not K.slot(sockets, node) then
		return false, K.reasons.noSocket
	end
	if not (map and map[int(node)]) then
		return false, K.reasons.empty
	end
	return true
end

function K.gradeFor(cfg, level)
	level = tonumber(level) or 0
	local best
	for g, grade in ipairs(cfg.grades) do
		if level >= grade.minLevel then
			best = g
		end
	end
	return best
end

function K.dropChance(cfg, tier, itemFind)
	local base = tonumber(cfg.drop.chance[tier]) or 0
	local c = base * max(0, tonumber(itemFind) or 1)
	return min(c, cfg.drop.maxChance) / 10000
end

function K.roll(cfg, tier, level, itemFind, rnd, forced)
	if (tonumber(level) or 0) < cfg.drop.minLevel then
		return nil
	end
	local grade = K.gradeFor(cfg, level)
	if not grade then
		return nil
	end
	if not forced and rnd() >= K.dropChance(cfg, tier, itemFind) then
		return nil
	end
	local kind = min(#cfg.kinds, floor(rnd() * #cfg.kinds) + 1)
	return K.itemId(cfg, kind, grade)
end

return K
