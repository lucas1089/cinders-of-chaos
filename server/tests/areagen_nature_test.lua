-- Run from the server/ folder: luajit tests/areagen_nature_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The swamp, water, lava and fire of the owner's sprite library in the area generator, client pair 103 (O880,
-- server/README.md "Library nature (O880)"): every id of areagen_config.lua `nature` is a piece of
-- data/lib/chaos_library_nature_ids.lua of the right group and family (or a stock item for stones and rocks), floors walk
-- and the deep water and lava block, every edge set is the 12 pieces of its name, scatter lies flat, obstacles block,
-- lights carry a light, every library decoration piece is laid; a def of another theme leaves cfg and its model alone;
-- the themes swamp_bog and lava_field need opts.clientPair 103 and no sky part; with it a waste, a cave and a dungeon of
-- each validate, use their theme's grounds only, and one seed gives one model.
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
local LN = dofile("data/lib/chaos_library_nature_ids.lua")
local N = cfg.nature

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

-- ====================================================================== the config against the ids file
eq(N.pair, 103, "nature: client pair 103")
eq(LN.PAIR, N.pair, "nature: the ids file is of the same pair")
eq(LN.first, 50032, "nature: first server id")
eq(LN.last, 50231, "nature: last server id")
local byId = {}
for key, it in pairs(LN.items) do
	byId[it.id] = it
	it.key = key
end
eq(count(byId), 200, "nature: 200 pieces")
-- the dead wood of the swamps and the ash rocks (O1194) stand where the wall banners lay
local STOCK = {[36182] = true, [36238] = true, [36190] = true, [36166] = true, [9419] = true, [9420] = true, [3610] = true, [3611] = true, [3612] = true, [3613] = true, [3614] = true, [1356] = true, [1357] = true,
	[1358] = true}
local BLOCK = {nat_lava = true, nat_redlava = true, nat_blackwater = true, nat_greenwater = true, nat_deepwater = true,
	nat_coldwater = true}
eq(count(N.families), 17, "nature: 17 families")
local inGround = {}
for f, fd in pairs(N.families) do
	eq(cfg.families[f], nil, "nature: " .. f .. " is not in the plain families")
	ok(f:find("^nat_"), "nature: " .. f .. " is nat_*")
	for _, row in ipairs(fd.grounds) do
		local it = byId[row[1]]
		inGround[row[1]] = true
		ok(it and it.group == "ground" and it.family == f, "nature: ground " .. tostring(row[1]) .. " of " .. f)
		ok(it and (it.walk == false) == (fd.walk == false), "nature: " .. f .. " walks as its ground does")
	end
	ok((fd.walk == false) == (BLOCK[f] == true), "nature: only deep water and lava block (" .. f .. ")")
end
for id, it in pairs(byId) do
	if it.group == "ground" and not N.families[it.family] then
		ok(false, "nature: ground " .. it.key .. " has a family of the config")
	elseif it.group == "ground" then
		ok(inGround[id], "nature: ground " .. it.key .. " is laid by its family")
	end
end
local zs = {}
for f, fd in pairs(N.families) do
	ok(not zs[fd.z], "nature: z " .. fd.z .. " once")
	zs[fd.z] = true
	if BLOCK[f] then
		ok(fd.z < 100, "nature: " .. f .. " lies under every floor")
	end
end
local LIP = {"n", "e", "s", "w", "cnw", "cne", "csw", "cse", "dnw", "dne", "dse", "dsw"}
local sets = 0
for set, pieces in pairs(N.pieces) do
	sets = sets + 1
	eq(count(pieces), 12, "nature: " .. set .. " has 12 pieces")
	local fam, name = set:match("^(nat_[a-z]+)_([a-z]+)$")
	for _, n in ipairs(LIP) do
		local it = byId[pieces[n]]
		ok(it and it.group == "border" and it.family == fam and it.piece == name .. "_" .. n,
			"nature: " .. set .. " " .. n .. " is the piece of that name")
	end
end
eq(sets, 9, "nature: nine edge sets")
for over, s in pairs(N.borders) do
	ok(N.families[over] ~= nil, "nature: border over " .. over)
	for under, set in pairs(s) do
		ok(N.pieces[set] ~= nil, "nature: " .. over .. " lays " .. set)
		ok(under == "*" or N.families[under].z < N.families[over].z, "nature: " .. over .. " over a lower family")
	end
end
eq(N.borders.nat_moss.nat_bog, "nat_moss_roots", "nature: the moss lays its roots on the bog")

local used = {}
local function rowsOf(rows, what, want)
	for _, row in ipairs(rows) do
		local it = byId[row[1]]
		used[row[1]] = true
		ok(it ~= nil and it.group == "decor" or STOCK[row[1]], what .. " " .. row[1] .. " is a decoration piece")
		if it and want == "flat" then
			ok(it.walk ~= false, what .. " " .. row[1] .. " lies flat")
		elseif it and want == "block" then
			ok(it.walk == false, what .. " " .. row[1] .. " blocks")
		elseif it and want == "lit" then
			ok(it.lit, what .. " " .. row[1] .. " carries a light")
		end
	end
end
for _, name in ipairs({"swamp_bog", "lava_field"}) do
	local T = N.themes[name]
	ok(T ~= nil and cfg.themes[name] == nil, "nature: theme " .. name .. " only in nature")
	ok(N.families[T.floor] and N.families[T.rock] and N.families[T.rock].walk == false, name .. ": floor and rock of nature")
	for _, p in ipairs(T.patches) do
		ok(N.families[p.family] ~= nil, name .. ": patch " .. p.family)
	end
	for _, p in ipairs(T.pools) do
		ok(N.families[p.family] and N.families[p.family].walk == false, name .. ": pool " .. p.family)
	end
	for _, f in ipairs(T.roomFloors) do
		ok(N.families[f] ~= nil and N.families[f].walk ~= false, name .. ": room floor " .. f)
	end
	ok(N.families[T.bossFloor] ~= nil, name .. ": boss floor")
	ok(cfg.walls[T.wall] ~= nil, name .. ": a wall of the plain config")
	rowsOf(T.decor.scatter, name .. " scatter", "flat")
	for _, cl in ipairs(T.decor.clusters) do
		rowsOf(cl.items, name .. " cluster", "flat")
	end
	rowsOf(T.obstacles.items, name .. " obstacle", "block")
	rowsOf(T.lights.items, name .. " light", "lit")
	rowsOf(T.props.items, name .. " prop", nil)
end
eq(N.themes.swamp_bog.rock, "nat_blackwater", "swamp: round black water")
eq(N.themes.lava_field.rock, "nat_redlava", "lava field: round the red lava sea")
local unused = {}
for id, it in pairs(byId) do
	-- O1194: the banners hang on walls; on the floor they read as towels in the way (a player on Discord), so no list holds one
	if it.key:find("banner", 1, true) then
		ok(not used[id], "nature: a wall banner lies on the floor: " .. it.key)
	elseif it.group == "decor" and not used[id] then
		unused[#unused + 1] = it.key
	end
end
eq(#unused, 0, "nature: every decoration piece is laid (" .. table.concat(unused, ", ") .. ")")

-- ====================================================================== off: other themes, the gate
local bases = {}
for _, def in ipairs(cfg.areas) do
	bases[def.id] = def
end
local nFam, nTheme = count(cfg.families), count(cfg.themes)
local plain = copy(bases.cinderfall)
plain.size, plain.floors, plain.linksPerFloor, plain.seed = {48, 40}, 1, 1, 77
plain.spawns.band = nil
local c1 = A.checksum(A.generate(cfg, copy(plain), {clientPair = 103}))
eq(count(cfg.families), nFam, "off: cfg.families untouched by another theme")
eq(count(cfg.themes), nTheme, "off: cfg.themes untouched by another theme")
eq(A.checksum(A.generate(cfg, copy(plain), {})), c1, "off: the client pair does not change another theme's model")

local function natureDef(theme, kind, seed)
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
for _, theme in ipairs({"swamp_bog", "lava_field"}) do
	local okNo = pcall(A.generate, copy(cfg), natureDef(theme, "waste", 5), {})
	ok(not okNo, "gate: " .. theme .. " without a client pair is refused")
	local okOld, err = pcall(A.generate, copy(cfg), natureDef(theme, "waste", 5), {clientPair = 102})
	ok(not okOld and tostring(err):find("pair 103"), "gate: " .. theme .. " at pair 102 is refused (" .. tostring(err) .. ")")
	local c = copy(cfg)
	A.generate(c, natureDef(theme, "waste", 5), {clientPair = 103})
	eq(c.families.sky_void, nil, "gate: " .. theme .. " takes no sky part")
end

-- ====================================================================== on: models of the themes
local ground = {}
for f, fd in pairs(N.families) do
	for _, row in ipairs(fd.grounds) do
		ground[row[1]] = f
	end
end
local opts = {clientPair = 103}
local bad = 0
for _, theme in ipairs({"swamp_bog", "lava_field"}) do
	for _, kind in ipairs({"waste", "cave", "dungeon"}) do
		for seed = 1, 3 do
			local c = copy(cfg)
			local m = A.generate(c, natureDef(theme, kind, seed * 7919), opts)
			local p = A.validate(c, m, opts)
			if #p > 0 then
				bad = bad + 1
				print("  " .. theme .. " " .. kind .. " seed " .. seed .. ": " .. p[1])
			end
			local seen, foreign, decor, edges = {}, 0, 0, 0
			for _, t in ipairs(m.tiles) do
				local f = ground[t.ground]
				if not f then
					foreign = foreign + 1
				else
					seen[f] = true
				end
				for _, id in ipairs(t.items or {}) do
					if byId[id] and byId[id].group == "decor" then
						decor = decor + 1
					elseif byId[id] and byId[id].group == "border" then
						edges = edges + 1
					end
				end
			end
			eq(foreign, 0, theme .. " " .. kind .. " " .. seed .. ": its theme's grounds only")
			ok(seen[N.themes[theme].floor] and count(seen) >= 3, theme .. " " .. kind .. " " .. seed .. ": the floor and patches")
			ok(decor > 0, theme .. " " .. kind .. " " .. seed .. ": library decoration laid (" .. decor .. ")")
			ok(edges > 0, theme .. " " .. kind .. " " .. seed .. ": edge pieces laid (" .. edges .. ")")
			eq(A.checksum(A.generate(copy(cfg), natureDef(theme, kind, seed * 7919), opts)), A.checksum(m),
				theme .. " " .. kind .. " " .. seed .. ": deterministic")
		end
	end
end
eq(bad, 0, "every nature model validates")
eq(count(cfg.families), nFam, "the nature models ran on copies: cfg.families untouched")

print(string.format("areagen nature: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
