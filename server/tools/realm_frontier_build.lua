-- Realm War Frontier (O864 phase 2): one zone compiled in one skin by the area generator. The bridge of
-- server/tools/realm_frontier.py (as tools/areaplan_build.lua is the area planner's). Run from the server/ folder with
-- LuaJIT or Lua 5.3:
--     luajit tools/realm_frontier_build.lua JOB.lua SIDE clientpair=N
-- JOB.lua returns {def = {...}}: the generator def of the zone's planner plan (area_plan_compile.job_def: size, seed,
-- arrival, links, the planned layout) with the zone's spawns (the side's cast). SIDE is sky or hell.
-- The skin: the realm theme of realmwar_frontier_config.lua `skins` (areagen_config.lua realms.themes) with the shared
-- numbers of `structure` (patch shares and radii by row, the rock as the pool family, decoration, obstacle, light and
-- prop numbers). Both skins draw the same cells: the area generator spends the same random numbers on them.
-- The realm pieces need client pair 98 (realms.pair): a lower clientpair or none is refused.
-- Output lines:
--   T x y z walk ground [item ...]     every tile (walk 1: the generator's walkable cell)
--   L hx hy hz lx ly lz ux uy uz       a floor change: hole, ladder below, the tile the ladder leads up to
--   R ax ay az ex ey ez                the arrival and the exit portal
--   S x y z count monster              a spawn point
--   X problem                          a problem of A.validate
--   C checksum
dofile("data/scripts/chaos/areagen_core.lua")
local A = ChaosAreaGenCore
local cfg = dofile("data/scripts/chaos/areagen_config.lua")
local FC = dofile("data/scripts/chaos/realmwar_frontier_config.lua")

local function copy(t)
	if type(t) ~= "table" then
		return t
	end
	local o = {}
	for k, v in pairs(t) do
		o[k] = copy(v)
	end
	return o
end

-- the skin of one side: the realm theme with the shared structure (pure; the frontier test calls it too)
local function skin(side)
	local name = FC.skins[side]
	assert(name, "unknown side " .. tostring(side))
	local base = cfg.realms.themes[name]
	assert(base, "unknown realm theme " .. tostring(name))
	local S = FC.structure
	local t = copy(base)
	t.rimWidth = S.rimWidth
	assert(#t.patches == #S.patches, name .. ": " .. #t.patches .. " patches, the structure has " .. #S.patches)
	for k, p in ipairs(t.patches) do
		p.share, p.radius = S.patches[k].share, {S.patches[k].radius[1], S.patches[k].radius[2]}
	end
	t.pools = {}
	for k, p in ipairs(S.pools) do
		t.pools[k] = {family = t.rock, share = p.share, radius = {p.radius[1], p.radius[2]}}
	end
	t.decor.share = S.decor.share
	assert(#t.decor.clusters == #S.decor.clusters, name .. ": cluster count")
	for k, c in ipairs(t.decor.clusters) do
		local s = S.decor.clusters[k]
		c.per1000, c.size, c.radius = s.per1000, {s.size[1], s.size[2]}, s.radius
	end
	t.obstacles.share = S.obstacles.share
	t.lights.per100, t.lights.spacing = S.lights.per100, S.lights.spacing
	t.props.per100, t.props.spacing = S.props.per100, S.props.spacing
	t.lights.items = copy(S.lights.rows[side])
	t.props.items = copy(S.props.rows[side])
	for _, row in ipairs((S.scatterAdd or {})[side] or {}) do
		t.decor.scatter[#t.decor.scatter + 1] = {row[1], row[2]}
	end
	return t
end

if FRONTIER_LIB then
	return {skin = skin, cfg = cfg, FC = FC}
end

-- JSON of a plain table (sorted keys; a table with [1] is an array)
local function json(v)
	local t = type(v)
	if t == "table" then
		if v[1] ~= nil or next(v) == nil then
			local parts = {}
			for _, x in ipairs(v) do
				parts[#parts + 1] = json(x)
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
			parts[#parts + 1] = string.format("%q", k) .. ":" .. json(x)
		end
		return "{" .. table.concat(parts, ",") .. "}"
	elseif t == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c)
			return string.format("\\u%04x", c:byte())
		end) .. '"'
	elseif t == "number" then
		if v == math.floor(v) and math.abs(v) < 2 ^ 53 then
			return string.format("%d", v)
		end
		return string.format("%.10g", v)
	elseif t == "boolean" then
		return tostring(v)
	end
	return "null"
end

-- `config`: realmwar_frontier_config.lua as JSON; `palette`: the ids of both skins (realm_frontier_test.py)
if arg[1] == "config" then
	io.write(json(FC), "\n")
	return
end
if arg[1] == "palette" then
	local LR = dofile("data/lib/chaos_library_realms_ids.lua")
	local RH = dofile("data/lib/chaos_ruined_heaven_ids.lua")
	local fams = {}
	for _, P in ipairs({cfg.families, cfg.sky.families, cfg.realms.families}) do
		for name, fd in pairs(P) do
			fams[name] = fd
		end
	end
	local out = {pair = cfg.realms.pair, hole = cfg.items.hole, ladder = cfg.items.ladder, portal = cfg.items.portal,
		exitAction = cfg.aid.exit, sides = {}, block = {}}
	for _, M in ipairs({LR, RH}) do
		for _, it in pairs(M.items) do
			if it.walk == false then
				out.block[#out.block + 1] = it.id
			end
		end
	end
	table.sort(out.block)
	local pieces = {}
	for _, P in ipairs({cfg.pieces, cfg.sky.pieces, cfg.realms.pieces}) do
		for name, set in pairs(P) do
			pieces[name] = set
		end
	end
	local bordersOf = {}
	for _, P in ipairs({cfg.sky.borders, cfg.realms.borders}) do
		for over, sets in pairs(P) do
			bordersOf[over] = bordersOf[over] or {}
			for _, set in pairs(sets) do
				bordersOf[over][#bordersOf[over] + 1] = set
			end
		end
	end
	for side in pairs(FC.skins) do
		local t = skin(side)
		local famList = {t.floor, t.rock, t.bossFloor}
		for _, p in ipairs(t.patches) do
			famList[#famList + 1] = p.family
		end
		for _, f in ipairs(t.roomFloors or {}) do
			famList[#famList + 1] = f
		end
		local grounds, border, decor, seen = {}, {}, {}, {}
		for _, f in ipairs(famList) do
			if not seen[f] then
				seen[f] = true
				for _, row in ipairs(fams[f].grounds) do
					grounds[tostring(row[1])] = {family = f, walk = fams[f].walk ~= false}
				end
			end
		end
		for f in pairs(seen) do
			for _, set in ipairs(bordersOf[f] or {}) do
				for _, id in pairs(pieces[set]) do
					border[#border + 1] = id
				end
			end
		end
		local function rowsInto(rows)
			for _, row in ipairs(rows or {}) do
				decor[#decor + 1] = row[1]
			end
		end
		rowsInto(t.decor.scatter)
		for _, c in ipairs(t.decor.clusters) do
			rowsInto(c.items)
		end
		rowsInto(t.obstacles.items)
		rowsInto(t.lights.items)
		rowsInto(t.props.items)
		table.sort(border)
		table.sort(decor)
		out.sides[side] = {theme = FC.skins[side], grounds = grounds, border = border, decor = decor, lights = t.lights.items,
			props = t.props.items, obstacles = t.obstacles.items, scatter = t.decor.scatter,
			approved = (function()
				-- every decoration id of the realm theme as approved (the skin may only take ids from it)
				local a, base = {}, cfg.realms.themes[FC.skins[side]]
				local function put(rows)
					for _, row in ipairs(rows or {}) do
						a[#a + 1] = row[1]
					end
				end
				put(base.decor.scatter)
				for _, c in ipairs(base.decor.clusters) do
					put(c.items)
				end
				put(base.obstacles.items)
				put(base.lights.items)
				put(base.props.items)
				table.sort(a)
				return a
			end)()}
	end
	io.write(json(out), "\n")
	return
end

local jobPath, side = arg[1], arg[2]
local pair
for k = 3, #arg do
	local cp = tostring(arg[k]):match("^clientpair=(%d+)$")
	if cp then
		pair = tonumber(cp)
	end
end
assert(jobPath and side, "usage: realm_frontier_build.lua JOB.lua SIDE clientpair=N")
local need = math.max(cfg.realms.pair, cfg.sky.pair)
assert((pair or 0) >= need, string.format("the frontier skins need client pair %d (clientpair=%s)", need, tostring(pair)))
-- the sky and realms parts join cfg (as areagen_core.lua skyPart does for a def of a realms theme)
for _, P in ipairs({cfg.sky, cfg.realms}) do
	for _, part in ipairs({"families", "borders", "pieces", "walls", "themes"}) do
		for name, d in pairs(P[part] or {}) do
			if not cfg[part][name] then
				cfg[part][name] = d
			end
		end
	end
end
-- a weighted pick of total weight 1 spends no random number (Rng:int(1, 1)); a family of one ground gets its row twice
-- (the same id, the same look), so every ground pick of both skins spends one number and the draws stay in step
for _, name in ipairs({"sky", "hell"}) do
	local t = cfg.realms.themes[FC.skins[name]]
	local fams = {t.floor, t.rock, t.bossFloor}
	for _, p in ipairs(t.patches) do
		fams[#fams + 1] = p.family
	end
	for _, f in ipairs(t.roomFloors or {}) do
		fams[#fams + 1] = f
	end
	for _, f in ipairs(fams) do
		local fd = cfg.families[f]
		local total = 0
		for _, row in ipairs(fd.grounds) do
			total = total + row[2]
		end
		if total <= 1 then
			local d = copy(fd)
			d.grounds = {{fd.grounds[1][1], 1}, {fd.grounds[1][1], 1}}
			cfg.families[f] = d
		end
	end
end
local job = dofile(jobPath)
local def = job.def
def.theme = "frontier_" .. side
cfg.themes[def.theme] = skin(side)
local opts = {clientPair = pair}
local m = A.generate(cfg, def, opts)
local out = {}
local function put(s)
	out[#out + 1] = s
end
for _, t in ipairs(m.tiles) do
	local wk = m.walk[t.z] and m.walk[t.z][t.y * 65536 + t.x] and 1 or 0
	put(string.format("T %d %d %d %d %d", t.x, t.y, t.z, wk, t.ground) .. (#t.items > 0 and (" " .. table.concat(t.items, " ")) or ""))
end
for _, l in ipairs(m.links) do
	put(string.format("L %d %d %d %d %d %d %d %d %d", l.hole.x, l.hole.y, l.hole.z, l.ladder.x, l.ladder.y, l.ladder.z,
		l.up.x, l.up.y, l.up.z))
end
put(string.format("R %d %d %d %d %d %d", m.arrival.x, m.arrival.y, m.arrival.z, m.exit.x, m.exit.y, m.exit.z))
for _, s in ipairs(m.spawns) do
	put(string.format("S %d %d %d %d %s", s.x, s.y, s.z, s.count, s.monster))
end
for _, p in ipairs(A.validate(cfg, m, opts)) do
	put("X " .. p)
end
put("C " .. A.checksum(m))
io.write(table.concat(out, "\n"), "\n")
