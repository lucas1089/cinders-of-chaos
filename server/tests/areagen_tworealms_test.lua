-- Run from the server/ folder: luajit tests/areagen_tworealms_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The realms drawn by code in the area generator: the abyss and the astral heaven, client pair 123 (O1121), the land of rot and
-- the blighted crypt, pair 125 (O1170; server/README.md): every id of areagen_config.lua `tworealms` / `rotrealms` is an object of data/items/forge_objects.csv of the right kind and
-- place, floors walk, the magma and the night block, every edge set is the 12 pieces of its name, scatter lies flat,
-- obstacles block, lights carry a light; the themes need opts.clientPair of their set and a def of another theme leaves cfg alone;
-- with it a waste, a cave and a dungeon of each validate, use their theme's grounds only, and one seed gives one model.
local checks, fails = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. tostring(what))
	end
end
local function eq(a, b, what)
	ok(a == b, (what or "check") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

dofile("data/scripts/chaos/areagen_core.lua")
local A = ChaosAreaGenCore
local cfg = dofile("data/scripts/chaos/areagen_config.lua")
-- the sets of realms drawn by code: the lua block, its pair, key of each edge set, grounds nobody walks on, themes
local SETS = {
	{block = "tworealms", pair = 123, themes = {"burning_abyss", "astral_heaven"}, still = {as_stars = true, ab_magma = true},
		art = {as_marble_edge = "as_edge_", as_cloud_edge = "as_cloud_", ab_magma_edge = "ab_magma_", ab_flesh_edge = "ab_flesh_",
			ab_souls_edge = "ab_souls_"}},
	{block = "rotrealms", pair = 125, themes = {"rot_land", "blight_crypt"}, still = {rl_blood = true, tc_acid = true},
		art = {rot_ash_edge = "rl_ash_", rot_meat_edge = "rl_meat_", rot_pool_edge = "tc_edge_", rot_cobble_edge = "tc_cobble_",
			rot_moss_edge = "tc_moss_", rot_acid_edge = "tc_acid_"}}
}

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
local function count(t)
	local n = 0
	for _ in pairs(t) do
		n = n + 1
	end
	return n
end

-- the rows of the Forge's object table: id -> {pair, key, kind, light}
local byId, byKey = {}, {}
do
	local f = assert(io.open("data/items/forge_objects.csv"))
	local head, at = nil, {}
	for line in f:lines() do
		local cells, i = {}, 1
		line = line:gsub("\r$", "") .. ","
		while i <= #line do
			local q, stop = line:match('^"([^"]*)",()', i)
			if not q then
				q, stop = line:match("^([^,]*),()", i)
			end
			cells[#cells + 1], i = q, stop
		end
		if not head then
			head = cells
			for n, name in ipairs(cells) do
				at[name] = n
			end
		else
			local it = {id = tonumber(cells[at.server_id]), pair = tonumber(cells[at.pair]), key = cells[at.key],
				kind = cells[at.kind], light = tonumber(cells[at.light_level])}
			byId[it.id], byKey[it.key] = it, it
		end
	end
	f:close()
end
for _, SET in ipairs(SETS) do
local T2 = cfg[SET.block]
local function has(id, what, ...)
	local it = byId[id]
	ok(it ~= nil and it.pair == T2.pair, what .. " " .. tostring(id) .. " is an object of the pair")
	if it then
		local hit = false
		for _, kind in ipairs({...}) do
			hit = hit or it.kind == kind
		end
		ok(hit, what .. " " .. it.key .. " is of the right kind (" .. it.kind .. ")")
	end
	return it or {key = "?"}
end

-- ====================================================================== the config against the table
eq(T2.pair, SET.pair, "client pair " .. SET.pair)
local ART, STILL, THEMES = SET.art, SET.still, SET.themes
local ground, zs = {}, {}
for f, fd in pairs(T2.families) do
	ok(cfg.families[f] == nil, f .. " is not in the plain families")
	ok(not zs[fd.z], "z " .. fd.z .. " once")
	zs[fd.z] = true
	eq(fd.walk == false, STILL[f] == true, f .. " blocks only when it is magma or night")
	for _, row in ipairs(fd.grounds) do
		has(row[1], "ground", STILL[f] and "void" or "ground")
		ground[row[1]] = f
	end
end
local LIP = {"n", "e", "s", "w", "cnw", "cne", "csw", "cse", "dnw", "dne", "dse", "dsw"}
local edge = {}
eq(count(T2.pieces), count(ART), SET.block .. " edge sets")
for set, pieces in pairs(T2.pieces) do
	eq(count(pieces), 12, set .. " has 12 pieces")
	for _, n in ipairs(LIP) do
		eq(has(pieces[n] or 0, "edge", "border").key, ART[set] .. n, set .. " " .. n)
		edge[pieces[n]] = true
	end
end
for over, s in pairs(T2.borders) do
	for under, set in pairs(s) do
		ok(T2.pieces[set] ~= nil, over .. " lays " .. set)
		ok(under == "*" or T2.families[under].z < T2.families[over].z, over .. " over a lower family")
	end
end
for name, w in pairs(T2.walls) do
	ok(cfg.walls[name] == nil, name .. " is not in the plain walls")
	for _, part in ipairs({"horizontal", "vertical", "corner", "pole"}) do
		has(w[part][1][1], name .. " " .. part, "tall", "solid")
	end
end
local decor = {}
local function items(rows, what, ...)
	for _, row in ipairs(rows) do
		has(row[1], what, ...)
		decor[row[1]] = true
	end
end
eq(count(T2.themes), 2, "two themes")
for _, name in ipairs(THEMES) do
	local T = T2.themes[name]
	ok(cfg.themes[name] == nil, name .. " only in " .. SET.block)
	ok(STILL[T.rock], name .. ": magma or night round it")
	ok(T2.walls[T.wall] ~= nil, name .. ": its own walls")
	for _, f in ipairs(T.roomFloors) do
		ok(T2.families[f] and not STILL[f], name .. ": room floor " .. f)
	end
	for _, p in ipairs(T.patches) do
		ok(T2.families[p.family] and not STILL[p.family], name .. ": patch " .. p.family)
	end
	for _, p in ipairs(T.pools) do
		ok(STILL[p.family], name .. ": pool " .. p.family)
	end
	items(T.decor.scatter, name .. " scatter", "decor")
	for _, cl in ipairs(T.decor.clusters) do
		items(cl.items, name .. " cluster", "decor")
	end
	items(T.obstacles.items, name .. " obstacle", "solid", "tall")
	items(T.lights.items, name .. " light", "solid", "tall")
	for _, row in ipairs(T.lights.items) do
		ok((byId[row[1]] or {light = 0}).light > 0, name .. ": light " .. row[1] .. " shines")
	end
	items(T.props.items, name .. " prop", "solid", "tall", "top")
end

-- ====================================================================== off: other themes, the gate
local bases = {}
for _, def in ipairs(cfg.areas) do
	bases[def.id] = def
end
local nFam, nTheme = count(cfg.families), count(cfg.themes)
local plain = copy(bases.cinderfall)
plain.size, plain.floors, plain.linksPerFloor, plain.seed = {48, 40}, 1, 1, 77
plain.spawns.band = nil
A.generate(cfg, plain, {clientPair = SET.pair})
eq(count(cfg.families), nFam, "off: cfg.families untouched by another theme")
eq(count(cfg.themes), nTheme, "off: cfg.themes untouched by another theme")

local function defOf(theme, kind, seed)
	local def = copy(({waste = bases.cinderfall, cave = bases.emberdeep, dungeon = bases.ossuary})[kind])
	def.theme, def.seed, def.floors, def.linksPerFloor = theme, seed, 1, 1
	if kind ~= "dungeon" then
		def.size = {48, 40}
	end
	if def.spawns then
		def.spawns.band = nil
	end
	return def
end
for _, theme in ipairs(THEMES) do
	ok(not pcall(A.generate, copy(cfg), defOf(theme, "waste", 5), {}), "gate: " .. theme .. " without a client pair is refused")
	local okOld, err = pcall(A.generate, copy(cfg), defOf(theme, "waste", 5), {clientPair = SET.pair - 1})
	ok(not okOld and tostring(err):find("pair " .. SET.pair), "gate: " .. theme .. " one pair before is refused (" .. tostring(err) .. ")")
end

-- ====================================================================== on: models of the themes
local opts = {clientPair = SET.pair}
for _, theme in ipairs(THEMES) do
	for _, kind in ipairs({"waste", "cave", "dungeon"}) do
		for seed = 1, 3 do
			local at = theme .. " " .. kind .. " " .. seed .. ": "
			local c = copy(cfg)
			local m = A.generate(c, defOf(theme, kind, seed * 7919), opts)
			local p = A.validate(c, m, opts)
			eq(p[1], nil, at .. "validates")
			local seen, foreign, laid, edges = {}, 0, 0, 0
			for _, t in ipairs(m.tiles) do
				local f = ground[t.ground]
				if f then
					seen[f] = true
				else
					foreign = foreign + 1
				end
				for _, id in ipairs(t.items or {}) do
					laid = laid + (decor[id] and 1 or 0)
					edges = edges + (edge[id] and 1 or 0)
				end
			end
			eq(foreign, 0, at .. "its theme's grounds only")
			ok(seen[T2.themes[theme].floor] and count(seen) >= 2, at .. "the floor and more")
			ok(laid > 0, at .. "decoration laid")
			ok(edges > 0, at .. "edge pieces laid")
			eq(A.checksum(A.generate(copy(cfg), defOf(theme, kind, seed * 7919), opts)), A.checksum(m), at .. "deterministic")
		end
	end
end
eq(count(cfg.families), nFam, "the models ran on copies: cfg.families untouched")
end

print(string.format("areagen two realms: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
