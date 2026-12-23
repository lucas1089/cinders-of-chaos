-- Run from the server/ folder: luajit tests/areagen_realms_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The Sky and Hell of the owner's sprite library in the area generator, client pair 98 (O863, server/README.md "Library
-- realms (O863)"): every id of areagen_config.lua `realms` is a piece of data/lib/chaos_library_realms_ids.lua of the
-- right group and family (or an O857 piece of chaos_ruined_heaven_ids.lua the heaven theme borrows), floors walk and the
-- lava blocks, scatter lies flat and obstacles block, lights carry a light; a def of another theme, sky_ruin included,
-- leaves cfg and its model alone; the themes sky_heaven and hell_pit need opts.clientPair 98; with it a waste, a cave
-- and a dungeon of each validate, use their realm's grounds only, and one seed gives one model.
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
local LR = dofile("data/lib/chaos_library_realms_ids.lua")
local RH = dofile("data/lib/chaos_ruined_heaven_ids.lua")
local R, S = cfg.realms, cfg.sky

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

-- ====================================================================== the config against the ids files
eq(R.pair, 98, "realms: client pair 98")
eq(LR.PAIR, R.pair, "realms: the ids file is of the same pair")
ok(R.pair > S.pair, "realms: a later pair than the ruined heaven")
eq(LR.first, 49379, "realms: first server id")
eq(LR.last, 49496, "realms: last server id")
local byId, sky = {}, {}
for key, it in pairs(LR.items) do
	byId[it.id] = it
	it.key = key
end
for key, it in pairs(RH.items) do
	sky[it.id] = it
	it.key = key
end
eq(count(R.families), 19, "realms: nine heaven and ten hell families")
for f, fd in pairs(R.families) do
	eq(cfg.families[f], nil, "realms: " .. f .. " is not in the plain families")
	eq(S.families[f], nil, "realms: " .. f .. " is not a sky family")
	ok(f:find("^heaven_") or f:find("^hell_"), "realms: " .. f .. " is heaven_* or hell_*")
	for _, row in ipairs(fd.grounds) do
		local it = byId[row[1]]
		ok(it and it.group == "ground" and it.family == f, "realms: ground " .. tostring(row[1]) .. " of " .. f)
		ok(it and (it.walk == false) == (fd.walk == false), "realms: " .. f .. " walks as its ground does")
	end
	ok((fd.walk == false) == (f == "hell_lava"), "realms: only the lava blocks (" .. f .. ")")
end
local zs = {}
for _, fd in pairs(R.families) do
	ok(not zs[fd.z], "realms: z " .. fd.z .. " once")
	zs[fd.z] = true
	ok(fd.z ~= S.families.sky_void.z, "realms: no z of the void")
end
for over, sets in pairs(R.borders) do
	if over:find("^heaven_") then
		eq(sets.sky_void, "sky_void_face", "realms: " .. over .. " hangs the O857 face over the void")
	end
end
local LIP = {"n", "e", "s", "w", "cnw", "cne", "csw", "cse", "dnw", "dne", "dse", "dsw"}
eq(R.borders.hell_base["*"], "hell_base_edge", "realms: the lava cobble has its edge")
for _, name in ipairs(LIP) do
	local it = byId[R.pieces.hell_base_edge[name]]
	ok(it and it.group == "border" and it.family == "hell_base" and it.piece == "edge_" .. name,
		"realms: edge " .. name .. " is the piece of that name")
end
eq(count(R.pieces.hell_base_edge), 12, "realms: 12 edge pieces")
-- the rim of hell: from the nature's pair on the lava cobble lays the crust set, whose 12 pieces are one material
eq(R.rim.pair, cfg.nature.pair, "rim: from the pair of the library nature on")
eq(count(R.rim.borders), 1, "rim: one floor")
eq(count(cfg.nature.pieces[R.rim.borders.hell_base]), 12, "rim: 12 pieces")
do
	local old, new = {}, {}
	for _, id in pairs(R.pieces.hell_base_edge) do old[id] = true end
	for _, id in pairs(cfg.nature.pieces[R.rim.borders.hell_base]) do new[id] = true end
	local function laid(pair, kind)
		local def = {}
		for k, v in pairs(({waste = "cinderfall", cave = "emberdeep"})[kind] and cfg.areas or {}) do
			if v.id == ({waste = "cinderfall", cave = "emberdeep"})[kind] then def = copy(v) end
		end
		def.theme, def.seed, def.floors, def.linksPerFloor, def.size = "hell_pit", 7919, 1, 1, {48, 40}
		if def.spawns then def.spawns.band = nil end
		local c = copy(cfg)
		local m = A.generate(c, def, {clientPair = pair})
		eq(#A.validate(c, m, {clientPair = pair}), 0, "rim: " .. kind .. " at pair " .. pair .. " validates")
		local a, b = 0, 0
		for _, t in ipairs(m.tiles) do
			for _, id in ipairs(t.items or {}) do
				a, b = a + (old[id] and 1 or 0), b + (new[id] and 1 or 0)
			end
		end
		return a, b
	end
	for _, kind in ipairs({"waste", "cave"}) do
		local a98, b98 = laid(102, kind)
		ok(a98 > 0 and b98 == 0, "rim: " .. kind .. " below its pair keeps the old edge")
		local a, b = laid(103, kind)
		ok(a == 0 and b == a98, "rim: " .. kind .. " lays the crust on the same tiles (" .. b .. " of " .. a98 .. ")")
	end
end

local used = {}
local function rowsOf(rows, what, want)
	for _, row in ipairs(rows) do
		local it = byId[row[1]] or sky[row[1]]
		used[row[1]] = true
		ok(it ~= nil and it.group == "decor", what .. " " .. row[1] .. " is a decoration piece")
		if it and want == "flat" then
			ok(it.walk ~= false, what .. " " .. row[1] .. " lies flat")
		elseif it and want == "block" then
			ok(it.walk == false, what .. " " .. row[1] .. " blocks")
		elseif it and want == "lit" then
			ok(it.lit, what .. " " .. row[1] .. " carries a light")
		end
	end
end
for name, prefix in pairs({sky_heaven = "heaven_", hell_pit = "hell_"}) do
	local T = R.themes[name]
	ok(T ~= nil and cfg.themes[name] == nil and S.themes[name] == nil, "realms: theme " .. name .. " only in realms")
	ok(R.families[T.floor] and T.floor:find("^" .. prefix), name .. ": its floor is a realm family")
	for _, p in ipairs(T.patches) do
		ok(R.families[p.family] and p.family:find("^" .. prefix), name .. ": patch " .. p.family)
	end
	for _, f in ipairs(T.roomFloors) do
		ok(R.families[f] ~= nil, name .. ": room floor " .. f)
	end
	ok(R.families[T.bossFloor] ~= nil, name .. ": boss floor")
	rowsOf(T.decor.scatter, name .. " scatter", "flat")
	for _, cl in ipairs(T.decor.clusters) do
		rowsOf(cl.items, name .. " cluster", "flat")
	end
	rowsOf(T.obstacles.items, name .. " obstacle", "block")
	rowsOf(T.lights.items, name .. " light", "lit")
	rowsOf(T.props.items, name .. " prop", nil)
	for _, row in ipairs(T.decor.scatter) do
		local it = byId[row[1]]
		ok(not it or it.family:find("^" .. prefix), name .. ": scatter of its own realm")
	end
end
eq(R.themes.sky_heaven.rock, "sky_void", "heaven: over the O857 void")
eq(R.themes.sky_heaven.wall, "sky", "heaven: the O857 walls")
eq(R.themes.hell_pit.rock, "hell_lava", "hell: the lava sea")
eq(R.themes.hell_pit.pools[1].family, "hell_lava", "hell: lava pools")
-- every decoration piece of the table is laid by one theme or the other (the approved set, nothing left over)
local unused = {}
for id, it in pairs(byId) do
	if it.group == "decor" and not used[id] then
		unused[#unused + 1] = it.key
	end
end
eq(#unused, 0, "realms: every decoration piece is used (" .. table.concat(unused, ", ") .. ")")

-- ====================================================================== off: other themes, sky_ruin, the gate
local bases = {}
for _, def in ipairs(cfg.areas) do
	bases[def.id] = def
end
local nFam, nTheme = count(cfg.families), count(cfg.themes)
local plain = copy(bases.cinderfall)
plain.size, plain.floors, plain.linksPerFloor, plain.seed = {48, 40}, 1, 1, 77
plain.spawns.band = nil
local c1 = A.checksum(A.generate(cfg, copy(plain), {clientPair = 98}))
eq(count(cfg.families), nFam, "off: cfg.families untouched by another theme")
eq(count(cfg.themes), nTheme, "off: cfg.themes untouched by another theme")
eq(A.checksum(A.generate(cfg, copy(plain), {})), c1, "off: the client pair does not change another theme's model")

local function realmDef(theme, kind, seed)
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
-- sky_ruin at pair 97 and 98: the realms parts stay out, the model is the same
local cr = copy(cfg)
local ruin97 = A.checksum(A.generate(cr, realmDef("sky_ruin", "waste", 11), {clientPair = 97}))
eq(cr.families.heaven_marble, nil, "off: sky_ruin does not take the realms families")
eq(cr.themes.sky_heaven, nil, "off: sky_ruin does not take the realms themes")
eq(A.checksum(A.generate(copy(cfg), realmDef("sky_ruin", "waste", 11), {clientPair = 98})), ruin97,
	"off: sky_ruin keeps its bytes at pair 98")
for _, theme in ipairs({"sky_heaven", "hell_pit"}) do
	local okNo = pcall(A.generate, copy(cfg), realmDef(theme, "waste", 5), {})
	ok(not okNo, "gate: " .. theme .. " without a client pair is refused")
	local okOld, err = pcall(A.generate, copy(cfg), realmDef(theme, "waste", 5), {clientPair = 97})
	ok(not okOld and tostring(err):find("pair 98"), "gate: " .. theme .. " at pair 97 is refused (" .. tostring(err) .. ")")
end

-- ====================================================================== on: models of the themes
local ground = {}
for f, fd in pairs(R.families) do
	for _, row in ipairs(fd.grounds) do
		ground[row[1]] = f
	end
end
for _, row in ipairs(S.families.sky_void.grounds) do
	ground[row[1]] = "sky_void"
end
local opts = {clientPair = 98}
local bad = 0
for _, theme in ipairs({"sky_heaven", "hell_pit"}) do
	local prefix = theme == "sky_heaven" and "heaven_" or "hell_"
	for _, kind in ipairs({"waste", "cave", "dungeon"}) do
		for seed = 1, 3 do
			local c = copy(cfg)
			local m = A.generate(c, realmDef(theme, kind, seed * 7919), opts)
			local p = A.validate(c, m, opts)
			if #p > 0 then
				bad = bad + 1
				print("  " .. theme .. " " .. kind .. " seed " .. seed .. ": " .. p[1])
			end
			local seen, foreign, decor = {}, 0, 0
			for _, t in ipairs(m.tiles) do
				local f = ground[t.ground]
				if not f or not (f:find("^" .. prefix) or (prefix == "heaven_" and f == "sky_void")) then
					foreign = foreign + 1
				else
					seen[f] = true
				end
				for _, id in ipairs(t.items or {}) do
					if byId[id] and byId[id].group == "decor" then
						decor = decor + 1
					end
				end
			end
			eq(foreign, 0, theme .. " " .. kind .. " " .. seed .. ": its realm's grounds only")
			ok(seen[R.themes[theme].floor] and count(seen) >= 3, theme .. " " .. kind .. " " .. seed .. ": the floor and patches")
			ok(decor > 0, theme .. " " .. kind .. " " .. seed .. ": library decoration laid (" .. decor .. ")")
			eq(A.checksum(A.generate(copy(cfg), realmDef(theme, kind, seed * 7919), opts)), A.checksum(m),
				theme .. " " .. kind .. " " .. seed .. ": deterministic")
		end
	end
end
eq(bad, 0, "every realms model validates")
eq(count(cfg.families), nFam, "the realms models ran on copies: cfg.families untouched")

print(string.format("areagen realms: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
