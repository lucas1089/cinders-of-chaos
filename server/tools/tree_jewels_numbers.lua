-- tree_jewels_numbers.lua: the numbers of the tree jewel model (tools/tree_jewels_model.py, server/README.md "Tree jewels
-- (O949)") from the real data files, as JSON. Run from server/: luajit tools/tree_jewels_numbers.lua LEVEL [LEVEL ...]
-- Prints {"jewels": tree_jewels_config.lua, "effects": the numbers block of passivetree_effects.lua, "classes": {class:
-- {primary, secondary}}, "builds": {class: {level: [{id, full = {stat sums}, short = {stat sums}}]}}, "sockets": n,
-- "pity": {derived n, shift}}.
-- A build row is one Auto build of passive_builds_data.lua (kind "role") cut to the tree points of the level (as
-- tools/survival_numbers.lua: the point bands of the levels, at most the cap): `full` with every point, `short` with
-- maxActive points fewer (the points the sockets of a full jewel loadout cost).
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible. No engine calls.
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/passivetree_core.lua")
dofile("data/scripts/chaos/classes.lua")
dofile("data/scripts/chaos/passivetree_data.lua")
dofile("data/scripts/chaos/passive_builds_data.lua")
dofile("data/scripts/chaos/passivetree_stats_config.lua")
dofile("data/scripts/chaos/chase_pity_core.lua")
dofile("data/scripts/chaos/tree_jewels_core.lua")
local jewels = dofile("data/scripts/chaos/tree_jewels_config.lua")

local function effectsConfig()
	local f = assert(io.open("data/scripts/chaos/passivetree_effects.lua", "rb"))
	local text = f:read("*a")
	f:close()
	local body = assert(text:match("\nlocal cfg = (%b{})"), "passivetree_effects.lua: no cfg table")
	local chunk = assert((loadstring or load)("return " .. body))
	return chunk()
end

local function json(v)
	local t = type(v)
	if t == "number" then
		if v ~= v or v == math.huge or v == -math.huge then
			return "null"
		end
		return string.format("%.10g", v)
	elseif t == "boolean" then
		return tostring(v)
	elseif t == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end) .. '"'
	elseif t == "table" then
		local n = 0
		for _ in pairs(v) do
			n = n + 1
		end
		if n > 0 and n == #v then
			local parts = {}
			for i = 1, n do
				parts[i] = json(v[i])
			end
			return "[" .. table.concat(parts, ",") .. "]"
		end
		local keys = {}
		for k in pairs(v) do
			keys[#keys + 1] = tostring(k)
		end
		table.sort(keys)
		local parts = {}
		for _, k in ipairs(keys) do
			local x = v[k]
			if x == nil then
				x = v[tonumber(k)]
			end
			parts[#parts + 1] = json(k) .. ":" .. json(x)
		end
		return "{" .. table.concat(parts, ",") .. "}"
	end
	return "null"
end

local STATS = {"strength", "intelligence", "dexterity", "vitality", "spirit", "absorbPhysical", "absorbAllElements",
	"attackSpeed", "incrementPhysical", "multiIncrement", "incrementHealth"}

local function points(level)
	local p = Chaos.passive
	return math.min(p.cap, ChaosPassiveTreeCore.levelPoints(level, p))
end

local nodes = ChaosPassiveTreeData.nodes
local function sums(order, n, variant)
	local sum = {}
	for _, k in ipairs(STATS) do
		sum[k] = 0
	end
	for j = 1, math.min(n, #order) do
		local node = nodes[order[j]]
		local st = (node.v and node.v[variant]) or node.s or {}
		for _, k in ipairs(STATS) do
			sum[k] = sum[k] + (tonumber(st[k]) or 0)
		end
	end
	return sum
end

local classes, builds = {}, {}
for key, vocId in pairs(Chaos.classes.ids) do
	local variant = ChaosClasses.keystoneKey(vocId)
	local sc = ChaosPassiveStatsConfig.classes[key] or {}
	classes[key] = {primary = sc.primary or {}, secondary = sc.secondary or {}}
	builds[key] = {}
	for i = 1, #arg do
		local level = tonumber(arg[i])
		local n = points(level)
		local rows = {}
		for _, b in ipairs(ChaosPassiveBuildsData.classes[key] or {}) do
			if b.kind == "role" then
				rows[#rows + 1] = {id = b.id, points = math.min(n, #b.order), full = sums(b.order, n, variant),
					short = sums(b.order, n - jewels.maxActive, variant)}
			end
		end
		builds[key][tostring(level)] = rows
	end
end

local P = ChaosChasePityCore
local derived = P.deriveN(jewels.pity.p, jewels.pity.ramp, jewels.pity.maxShift)
print(json({
	jewels = jewels, effects = effectsConfig(), classes = classes, builds = builds,
	sockets = #ChaosTreeJewelsCore.sockets(ChaosPassiveTreeData),
	pity = {derived = derived, shift = P.shift(jewels.pity.p, jewels.pity.n, jewels.pity.ramp),
		mean = P.meanEvents(jewels.pity.p, jewels.pity.n, jewels.pity.ramp)}
}))
