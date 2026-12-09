-- Ember Atlas (O871 phase 3): the pure part (no engine calls), shared by emberatlas.lua and tests/emberatlas_test.lua.
--   sites      the points of the five regions: Rift and Waystone from their old atlases' grids (passed in), Descent,
--              Tower and Pockets from the records those systems keep (best depth, best floor, pocket kills)
--   tree       the graph rules of the Rift Atlas (atlas_core.lua: index, connected, canAllocate, canRefund, sanitize,
--              spent) on this config; a junction is a node kind of its own, the keystone limit spans the whole tree
--   effects    the summed node effects of an allocation in ONE region (the centre counts everywhere, a branch only in
--              its region, a junction in its two), capped per stat, with that region's keystone on top
--   text       node lines, totals by region, the payloads of the client window (game_emberatlas), in English or pt-BR
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not (ChaosAtlasCore and ChaosAtlasCore.sanitize) then
	dofile("data/scripts/chaos/atlas_core.lua")
end

ChaosEmberAtlasCore = ChaosEmberAtlasCore or {}
local E = ChaosEmberAtlasCore
local A = ChaosAtlasCore

local floor = math.floor

-- the generic tree rules, on this config
E.index = A.index
E.node = A.node
E.cost = A.cost
E.encodeSet = A.encodeSet
E.decodeSet = A.decodeSet
E.count = A.count
E.spent = A.spent
E.connected = A.connected
E.canAllocate = A.canAllocate
E.canRefund = A.canRefund
E.refundPrice = A.refundPrice
E.layoutProblems = A.layoutProblems
E.num = A.num

-- "pt-BR" (or anything starting with pt) -> 2, else 1: the column of a {English, pt-BR} pair
local function col(lang)
	return (type(lang) == "string" and lang:lower():sub(1, 2) == "pt") and 2 or 1
end
E.col = col

function E.region(cfg, key)
	for i, r in ipairs(cfg.regions) do
		if r.key == key then
			return r, i
		end
	end
	return nil
end

function E.regionName(cfg, key, lang)
	local r = E.region(cfg, key)
	if not r then
		return tostring(key)
	end
	return col(lang) == 2 and r.pt or r.name
end

function E.nodeName(node, lang)
	return (col(lang) == 2 and node.pt) or node.name
end

-- ===================================================================== sites
-- every site cell of the three new grids: {key, region, points, kind, n} (n: the depth, floor or count)
-- Cell keys: d<depth>, dclear, t<floor>, pb<bosses>, pk<kills>
function E.cells(cfg)
	local out = {}
	local g = cfg.grids
	for d = 1, g.descent.depths do
		out[#out + 1] = {key = "d" .. d, region = "descent", kind = "depth", n = d,
			points = d >= g.descent.deepFrom and g.descent.deep or g.descent.point}
	end
	out[#out + 1] = {key = "dclear", region = "descent", kind = "clear", n = g.descent.depths, points = g.descent.clear}
	for f = g.tower.every, g.tower.top, g.tower.every do
		out[#out + 1] = {key = "t" .. f, region = "tower", kind = "floor", n = f, points = g.tower.point}
	end
	for b = 1, g.pocket.bosses do
		out[#out + 1] = {key = "pb" .. b, region = "pocket", kind = "bosses", n = b, points = g.pocket.point}
	end
	for _, k in ipairs(g.pocket.kills) do
		out[#out + 1] = {key = "pk" .. k, region = "pocket", kind = "kills", n = k, points = g.pocket.point}
	end
	return out
end

-- the cells a set of facts completes. facts = {descent = {best, clear}, tower = {best}, pocket = {bosses, kills}}
function E.doneCells(cfg, facts)
	facts = facts or {}
	local d, t, p = facts.descent or {}, facts.tower or {}, facts.pocket or {}
	local done = {}
	for _, c in ipairs(E.cells(cfg)) do
		local ok
		if c.kind == "depth" then
			ok = (tonumber(d.best) or 0) >= c.n
		elseif c.kind == "clear" then
			ok = (tonumber(d.clear) or 0) > 0
		elseif c.kind == "floor" then
			ok = (tonumber(t.best) or 0) >= c.n
		elseif c.kind == "bosses" then
			ok = (tonumber(p.bosses) or 0) >= c.n
		else
			ok = (tonumber(p.kills) or 0) >= c.n
		end
		if ok then
			done[c.key] = true
		end
	end
	return done
end

-- the points of every region and their total. facts as E.doneCells plus rift = points, waystone = points (the old
-- atlases' earned points, atlas_core.lua A.earned and waystone_atlas_core.lua WC.earned) and riftMax / waystoneMax.
-- Returns {byRegion = {[key] = {earned, max}}, earned, max}
function E.points(cfg, facts)
	facts = facts or {}
	local by = {}
	for _, r in ipairs(cfg.regions) do
		by[r.key] = {earned = 0, max = 0}
	end
	local done = E.doneCells(cfg, facts)
	for _, c in ipairs(E.cells(cfg)) do
		local b = by[c.region]
		b.max = b.max + c.points
		if done[c.key] then
			b.earned = b.earned + c.points
		end
	end
	local function clamp(v, max)
		v = floor(tonumber(v) or 0)
		if v < 0 then
			return 0
		end
		return max and math.min(v, max) or v
	end
	by.rift.max = clamp(facts.riftMax)
	by.rift.earned = clamp(facts.rift, by.rift.max > 0 and by.rift.max or nil)
	by.waystone.max = clamp(facts.waystoneMax)
	by.waystone.earned = clamp(facts.waystone, by.waystone.max > 0 and by.waystone.max or nil)
	local earned, max = 0, 0
	for _, r in ipairs(cfg.regions) do
		earned = earned + by[r.key].earned
		max = max + by[r.key].max
	end
	return {byRegion = by, earned = earned, max = max}
end

-- the cost of every node
function E.treeCost(cfg)
	local n = 0
	for _, node in ipairs(E.index(cfg).list) do
		n = n + E.cost(cfg, node)
	end
	return n
end

-- ===================================================================== tree
-- a loaded allocation made valid against the config and the points earned (atlas_core.lua A.sanitize with a budget)
function E.sanitize(cfg, alloc, earned)
	return A.sanitize(cfg, nil, alloc, nil, earned or 0)
end

-- the keystone held, or nil
function E.keystoneHeld(cfg, alloc)
	for _, n in ipairs(E.index(cfg).list) do
		if alloc and alloc[n.id] and n.kind == "keystone" then
			return n
		end
	end
	return nil
end

-- does a node count in a region
function E.inRegion(node, region)
	for _, r in ipairs(node.regions or {}) do
		if r == region then
			return true
		end
	end
	return false
end

-- the full reset price: free while the character's free resets are not used (cfg.freeReset)
function E.resetPrice(cfg, alloc, freeUsed)
	if (freeUsed or 0) < (cfg.freeReset or 0) then
		return {gold = 0, orbs = 0, free = true}
	end
	local p = A.resetPrice(cfg, alloc)
	p.free = false
	return p
end

-- ===================================================================== effects
-- the flat modifiers of one region: {stat = sum capped, ..., keystone = key or nil, <keystone fields>}.
-- Every stat key of cfg.caps is present (0 when nothing gives it).
function E.effects(cfg, alloc, region)
	local fx = {}
	for k in pairs(cfg.caps) do
		fx[k] = 0
	end
	alloc = alloc or {}
	for _, n in ipairs(E.index(cfg).list) do
		if (alloc[n.id] or n.kind == "start") and E.inRegion(n, region) then
			for _, s in ipairs(n.stats or {}) do
				fx[s.stat] = (fx[s.stat] or 0) + s.value
			end
		end
	end
	for k, cap in pairs(cfg.caps) do
		if fx[k] > cap then
			fx[k] = cap
		end
	end
	local ksNode = E.keystoneHeld(cfg, alloc)
	local ks = ksNode and cfg.keystones[ksNode.keystone]
	if ks and ks.region == region then
		fx.keystone = ksNode.keystone
		for k, v in pairs(ks) do
			if k ~= "region" then
				fx[k] = v
			end
		end
	end
	return fx
end

-- ===================================================================== text
function E.statLine(cfg, s, lang)
	local pair = cfg.statText[s.stat]
	local fmt = pair and pair[col(lang)] or (s.stat .. " %s")
	return fmt:find("%%s") and string.format(fmt, E.num(s.value)) or fmt
end

-- the tooltip lines of a node: its stats, where it counts, its keystone text, its Pinnacle boss
function E.nodeLines(cfg, node, lang, pinnacleNames)
	local lines = {}
	for _, s in ipairs(node.stats or {}) do
		lines[#lines + 1] = E.statLine(cfg, s, lang)
	end
	if node.text then
		lines[#lines + 1] = node.text[col(lang)] or node.text[1]
	end
	local pt = col(lang) == 2
	if node.kind == "junction" then
		local a, b = node.regions[1], node.regions[2]
		lines[#lines + 1] = string.format(pt and "Vale em %s e em %s." or "Counts in %s and in %s.",
			E.regionName(cfg, a, lang), E.regionName(cfg, b, lang))
		if node.pinnacle then
			lines[#lines + 1] = string.format(pt and "Junção do Pináculo: %s" or "Pinnacle junction: %s",
				(pinnacleNames or {})[node.pinnacle] or node.pinnacle)
		end
	elseif node.kind ~= "start" and #(node.regions or {}) == 1 then
		lines[#lines + 1] = string.format(pt and "Vale em %s." or "Counts in %s.", E.regionName(cfg, node.regions[1], lang))
	elseif node.kind ~= "start" then
		lines[#lines + 1] = pt and "Vale em todas as regiões." or "Counts in every region."
	end
	return lines
end

-- the totals of an allocation, one block a region: {{region, name, lines = {...}}} (empty regions left out)
function E.totals(cfg, alloc, lang)
	local out = {}
	for _, r in ipairs(cfg.regions) do
		local fx = E.effects(cfg, alloc, r.key)
		local lines = {}
		local keys = {}
		for k in pairs(cfg.caps) do
			keys[#keys + 1] = k
		end
		table.sort(keys)
		for _, k in ipairs(keys) do
			if fx[k] and fx[k] > 0 then
				local line = E.statLine(cfg, {stat = k, value = fx[k]}, lang)
				if fx[k] >= cfg.caps[k] then
					line = line .. (col(lang) == 2 and " (teto)" or " (cap)")
				end
				lines[#lines + 1] = line
			end
		end
		if fx.keystone then
			for _, n in ipairs(E.index(cfg).list) do
				if n.keystone == fx.keystone then
					lines[#lines + 1] = E.nodeName(n, lang) .. ": " .. tostring(n.text and (n.text[col(lang)] or n.text[1]) or "")
				end
			end
		end
		if #lines > 0 then
			out[#out + 1] = {region = r.key, name = E.regionName(cfg, r.key, lang), lines = lines}
		end
	end
	return out
end

-- ===================================================================== payloads (game_emberatlas)
-- the tree (sent once per session, chunked): nodes {i, n, k, x, y, c, l, t, r = regions, p = pinnacle, g = glyph}, regions
function E.treePayload(cfg, lang, pinnacleNames)
	local nodes = {}
	for _, n in ipairs(E.index(cfg).list) do
		local links = {}
		for _, l in ipairs(n.links or {}) do
			links[#links + 1] = l
		end
		local regions = {}
		for _, r in ipairs(n.regions or {}) do
			regions[#regions + 1] = r
		end
		nodes[#nodes + 1] = {i = n.id, n = E.nodeName(n, lang), k = n.kind or "small", x = n.x, y = n.y,
			c = E.cost(cfg, n), l = links, t = E.nodeLines(cfg, n, lang, pinnacleNames), r = regions, p = n.pinnacle, g = n.glyph}
	end
	local regions = {}
	for _, r in ipairs(cfg.regions) do
		regions[#regions + 1] = {k = r.key, n = E.regionName(cfg, r.key, lang), c = r.color, a = r.angle}
	end
	return {nodes = nodes, regions = regions, start = cfg.startId, keystoneMax = cfg.keystoneMax, cost = E.treeCost(cfg)}
end

-- the state of one character. st = {alloc, freeUsed, first}; pts = E.points(...)
function E.statePayload(cfg, st, pts, lang, msg)
	local alloc = {}
	for id, v in pairs(st.alloc or {}) do
		if v then
			alloc[#alloc + 1] = id
		end
	end
	table.sort(alloc)
	local spent = E.spent(cfg, st.alloc or {})
	local regions = {}
	for _, r in ipairs(cfg.regions) do
		local b = pts.byRegion[r.key] or {earned = 0, max = 0}
		regions[#regions + 1] = {k = r.key, e = b.earned, m = b.max}
	end
	local refund = E.refundPrice(cfg, 1)
	local reset = E.resetPrice(cfg, st.alloc or {}, st.freeUsed)
	return {earned = pts.earned, max = pts.max, spent = spent, points = pts.earned - spent, alloc = alloc,
		regions = regions, refund = refund, reset = reset,
		orb = col(lang) == 2 and (cfg.respec.orbNamePt or cfg.respec.orbName) or cfg.respec.orbName,
		totals = E.totals(cfg, st.alloc or {}, lang), first = st.first and true or false, msg = msg}
end

return E
