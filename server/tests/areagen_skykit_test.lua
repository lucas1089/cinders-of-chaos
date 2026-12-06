-- Run from the server/ folder: luajit tests/areagen_skykit_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The sky island kit in the area generator, client pair 104 (O885, server/README.md "Sky island kit (O885)"): every id of
-- areagen_config.lua `skykit` is a piece of data/lib/chaos_sky_kit_ids.lua of the right group and family (or an O857
-- piece the sky isle borrows), floors walk and the void blocks, the edge sets are the kit pieces of their names, the
-- overlays name kit pieces that block, carry a light or are rafts; a def of another theme leaves cfg and its model alone;
-- sky_ruin and sky_heaven below pair 104 keep their bytes (the model at pair 103 is the model at their own pair) and take
-- the kit only from pair 104 (the cloud rim over the kit void, the kit grounds as patches, ruined props, rafts on the
-- void); the theme sky_isle needs pair 104; every model validates, uses the grounds it may and one seed gives one model.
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
local KI = dofile("data/lib/chaos_sky_kit_ids.lua")
local RH = dofile("data/lib/chaos_ruined_heaven_ids.lua")
local K, S, R = cfg.skykit, cfg.sky, cfg.realms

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
eq(K.pair, 104, "skykit: client pair 104")
eq(KI.PAIR, K.pair, "skykit: the ids file is of the same pair")
eq(KI.first, 50232, "skykit: first server id")
eq(KI.last, 50386, "skykit: last server id")
local byId, sky = {}, {}
for key, it in pairs(KI.items) do
	byId[it.id] = it
	it.key = key
end
for key, it in pairs(RH.items) do
	sky[it.id] = it
end
eq(count(byId), 155, "skykit: 155 items")
eq(count(K.families), 6, "skykit: six families")
local zs = {}
for f, fd in pairs(K.families) do
	eq(cfg.families[f], nil, "skykit: " .. f .. " is not a plain family")
	eq(S.families[f], nil, "skykit: " .. f .. " is not an O857 family")
	ok(f:find("^kit_"), "skykit: " .. f .. " is kit_*")
	for _, row in ipairs(fd.grounds) do
		local it = byId[row[1]]
		ok(it and it.group == "ground" and it.family == f, "skykit: ground " .. tostring(row[1]) .. " of " .. f)
		ok(it and (it.walk == false) == (fd.walk == false), "skykit: " .. f .. " walks as its ground does")
	end
	ok((fd.walk == false) == (f == "kit_void"), "skykit: only the void blocks (" .. f .. ")")
	ok(not zs[fd.z], "skykit: z " .. fd.z .. " once")
	zs[fd.z] = true
	for _, P in ipairs({S, R}) do
		for g, gd in pairs(P.families) do
			ok(gd.z ~= fd.z, "skykit: z of " .. f .. " is not the z of " .. g)
		end
	end
end
local LIP = {"n", "e", "s", "w", "cnw", "cne", "csw", "cse", "dnw", "dne", "dse", "dsw"}
for set, fam in pairs({kit_cloud_rim = {"kit_cloud", "rim_"}, kit_grass_edge = {"kit_grass", "edge_"},
	kit_olive_edge = {"kit_olive", "edge_"}}) do
	eq(count(K.pieces[set]), 12, set .. ": 12 pieces")
	for _, name in ipairs(LIP) do
		local it = byId[K.pieces[set][name]]
		ok(it and it.group == "border" and it.family == fam[1] and it.piece == fam[2] .. name,
			set .. ": " .. name .. " is the kit piece of that name")
	end
end
for over, sets in pairs(K.borders) do
	eq(sets.kit_void, "kit_cloud_rim", "skykit: " .. over .. " lays the cloud rim over the void")
end
eq(K.borders.kit_grass["*"], "kit_grass_edge", "skykit: the grass edge over a lower floor")
eq(K.borders.kit_olive["*"], "kit_olive_edge", "skykit: the olive edge over a lower floor")
for over, adds in pairs(K.borderAdds) do
	ok(S.families[over] or R.families[over], "borderAdds: " .. over .. " is an O857 or O863 family")
	eq(adds.kit_void, "kit_cloud_rim", "borderAdds: " .. over .. " lays the cloud rim over the kit void")
	ok((S.borders[over] or R.borders[over] or {}).kit_void == nil, "borderAdds: " .. over .. " had no rule of its own")
end
for id, wh in pairs(K.raftCells) do
	local it = byId[id]
	ok(it and it.family == "kit_raft" and it.w == wh[1] + 2 and it.h == wh[2] + 2, "raft " .. id .. ": W + 2 x H + 2 tiles")
end

local used = {}
local function rowsOf(rows, what, want)
	for _, row in ipairs(rows or {}) do
		local it = byId[row[1]] or sky[row[1]]
		used[row[1]] = true
		ok(it ~= nil and it.group == "decor" or (it and it.group == "cliff"), what .. " " .. row[1] .. " is a decoration piece")
		if it and want == "flat" then
			ok(it.walk ~= false, what .. " " .. row[1] .. " lies flat")
		elseif it and want == "block" then
			ok(it.walk == false, what .. " " .. row[1] .. " blocks")
		elseif it and want == "lit" then
			ok(it.lit, what .. " " .. row[1] .. " carries a light")
		elseif it and want == "raft" then
			ok(it.family == "kit_raft" and K.raftCells[row[1]] ~= nil, what .. " " .. row[1] .. " is a raft")
		end
	end
end
local T = K.themes.sky_isle
ok(T and cfg.themes.sky_isle == nil and S.themes.sky_isle == nil, "theme sky_isle only in skykit")
eq(T.rock, "kit_void", "sky_isle: over the kit void")
eq(T.wall, "sky", "sky_isle: the O857 walls")
ok(K.families[T.floor] and K.families[T.bossFloor], "sky_isle: kit floor and boss floor")
for _, p in ipairs(T.patches) do
	ok(K.families[p.family], "sky_isle: patch " .. p.family)
end
rowsOf(T.decor.scatter, "sky_isle scatter", "flat")
rowsOf(T.obstacles.items, "sky_isle obstacle", "block")
rowsOf(T.lights.items, "sky_isle light", "lit")
rowsOf(T.props.items, "sky_isle prop", nil)
rowsOf(T.rafts.items, "sky_isle raft", "raft")
for name, ov in pairs(K.overlays) do
	ok(S.themes[name] or R.themes[name], "overlay " .. name .. " lies over an O857 / O863 theme")
	eq(ov.rock, "kit_void", "overlay " .. name .. ": the kit void")
	for _, p in ipairs(ov.addPatches) do
		ok(K.families[p.family], "overlay " .. name .. ": patch " .. p.family)
	end
	rowsOf(ov.addObstacles, name .. " obstacle", "block")
	rowsOf(ov.addProps, name .. " prop", nil)
	rowsOf(ov.addLights, name .. " light", "lit")
	rowsOf(ov.rafts.items, name .. " raft", "raft")
end
-- every ruined prop and both rafts are laid somewhere
for id, it in pairs(byId) do
	if it.family == "kit_ruin" or it.family == "kit_raft" then
		ok(used[id], "the ruined prop / raft " .. it.key .. " is used")
	end
end

-- ====================================================================== off: other themes, sky_ruin below 104, the gate
local bases = {}
for _, def in ipairs(cfg.areas) do
	bases[def.id] = def
end
local nFam, nTheme = count(cfg.families), count(cfg.themes)
local plain = copy(bases.cinderfall)
plain.size, plain.floors, plain.linksPerFloor, plain.seed = {48, 40}, 1, 1, 77
plain.spawns.band = nil
local c1 = A.checksum(A.generate(cfg, copy(plain), {clientPair = 104}))
eq(count(cfg.families), nFam, "off: cfg.families untouched by another theme")
eq(count(cfg.themes), nTheme, "off: cfg.themes untouched by another theme")
eq(A.checksum(A.generate(cfg, copy(plain), {})), c1, "off: the client pair does not change another theme's model")

local function skyDef(theme, kind, seed)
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
for _, case in ipairs({{"sky_ruin", 97}, {"sky_heaven", 98}}) do
	for _, kind in ipairs({"waste", "cave", "dungeon"}) do
		local c = copy(cfg)
		local own = A.checksum(A.generate(c, skyDef(case[1], kind, 11), {clientPair = case[2]}))
		eq(c.families.kit_void, nil, "off: " .. case[1] .. " at pair " .. case[2] .. " does not take the kit families")
		local c2 = copy(cfg)
		eq(A.checksum(A.generate(c2, skyDef(case[1], kind, 11), {clientPair = 103})), own,
			"held: " .. case[1] .. " " .. kind .. " keeps its bytes at pair 103")
		eq(c2.families.kit_void, nil, "off: " .. case[1] .. " at pair 103 does not take the kit families")
		ok(A.checksum(A.generate(copy(cfg), skyDef(case[1], kind, 11), {clientPair = 104})) ~= own,
			"on: " .. case[1] .. " " .. kind .. " changes at pair 104")
	end
end
local base = cfg.themes.sky_ruin or S.themes.sky_ruin
local nPatch = #S.themes.sky_ruin.patches
A.generate(copy(cfg), skyDef("sky_ruin", "waste", 3), {clientPair = 104})
eq(#S.themes.sky_ruin.patches, nPatch, "the overlay never changes the O857 theme")
ok(base ~= nil, "sky_ruin is known")
for _, pair in ipairs({0, 103}) do
	local okOld, err = pcall(A.generate, copy(cfg), skyDef("sky_isle", "waste", 5), {clientPair = pair})
	ok(not okOld and tostring(err):find("pair 104"), "gate: sky_isle at pair " .. pair .. " is refused (" .. tostring(err) .. ")")
end

-- ====================================================================== on: models
local ground = {}
for _, P in ipairs({K, S, R}) do
	for f, fd in pairs(P.families) do
		for _, row in ipairs(fd.grounds) do
			ground[row[1]] = f
		end
	end
end
local rim = {}
for _, v in pairs(K.pieces.kit_cloud_rim) do
	rim[v] = true
end
local opts = {clientPair = 104}
local bad, rafts = 0, 0
for _, theme in ipairs({"sky_isle", "sky_ruin", "sky_heaven"}) do
	for _, kind in ipairs({"waste", "cave", "dungeon"}) do
		for seed = 1, 3 do
			local c = copy(cfg)
			local m = A.generate(c, skyDef(theme, kind, seed * 7919), opts)
			local p = A.validate(c, m, opts)
			if #p > 0 then
				bad = bad + 1
				print("  " .. theme .. " " .. kind .. " seed " .. seed .. ": " .. p[1])
			end
			local seen, foreign, kitDecor, rims, oldVoid = {}, 0, 0, 0, 0
			for _, t in ipairs(m.tiles) do
				local f = ground[t.ground]
				if not f or (theme == "sky_isle" and not f:find("^kit_")) or (theme == "sky_heaven" and f:find("^sky_") and
					f ~= "sky_void") then
					foreign = foreign + 1
				else
					seen[f] = true
				end
				if f == "sky_void" then
					oldVoid = oldVoid + 1
				end
				for _, id in ipairs(t.items or {}) do
					if byId[id] and byId[id].group == "decor" then
						kitDecor = kitDecor + 1
						if byId[id].family == "kit_raft" then
							rafts = rafts + 1
							ok(f == "kit_void", theme .. ": a raft lies on the void")
						end
					end
					if rim[id] then
						rims = rims + 1
					end
				end
			end
			local what = theme .. " " .. kind .. " " .. seed
			eq(foreign, 0, what .. ": the grounds it may lay")
			eq(oldVoid, 0, what .. ": the kit void, not the O857 void")
			ok((kind == "dungeon" or seen.kit_void) and count(seen) >= 2, what .. ": the void, the floor and patches")
			ok(kind == "dungeon" or rims > 0, what .. ": the cloud rim over the void (" .. rims .. ")")
			ok(kitDecor > 0, what .. ": kit decoration laid (" .. kitDecor .. ")")
			eq(A.checksum(A.generate(copy(cfg), skyDef(theme, kind, seed * 7919), opts)), A.checksum(m), what .. ": deterministic")
		end
	end
end
eq(bad, 0, "every kit model validates")
ok(rafts > 0, "cloud rafts moored at the edges (" .. rafts .. ")")
eq(count(cfg.families), nFam, "the models ran on copies: cfg.families untouched")

print(string.format("areagen skykit: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
