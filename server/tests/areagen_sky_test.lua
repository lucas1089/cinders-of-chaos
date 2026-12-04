-- Run from the server/ folder: luajit tests/areagen_sky_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The Sky continent of the area generator, the ruined heaven of client pair 97 (O857, server/README.md "Ruined heaven
-- (O857)"): every id of areagen_config.lua `sky` is a piece of data/lib/chaos_ruined_heaven_ids.lua of the right group
-- and family (grounds, the 12 lip pieces of each floor in the planner's order, the void faces, walls, decor that blocks
-- only where the theme says so); a def of another theme leaves cfg and its model alone; the theme sky_ruin needs
-- opts.clientPair 97; with it a cave, a waste and a dungeon of the theme validate, use sky grounds only, the void faces
-- lie on void tiles under a floor, and one seed gives one model.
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
local RH = dofile("data/lib/chaos_ruined_heaven_ids.lua")
local S = cfg.sky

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
eq(S.pair, 97, "sky: client pair 97")
eq(RH.PAIR, S.pair, "sky: the ids file is of the same pair")
local byId = {}
for key, it in pairs(RH.items) do
	byId[it.id] = it
	it.key = key
end
eq(count(S.families), 6, "sky: six families")
for _, f in ipairs({"sky_marble", "sky_rot", "sky_blood", "sky_cloud", "sky_ash", "sky_void"}) do
	local fd = S.families[f]
	ok(fd ~= nil, "sky: family " .. f)
	eq(cfg.families[f], nil, "sky: " .. f .. " is not in the plain families")
	for _, row in ipairs(fd and fd.grounds or {}) do
		local it = byId[row[1]]
		ok(it and it.group == "ground" and it.family == f, "sky: ground " .. tostring(row[1]) .. " of " .. f)
	end
	ok(fd and (fd.walk == false) == (f == "sky_void"), "sky: only the void blocks (" .. f .. ")")
end
local zs = {}
for f, fd in pairs(S.families) do
	zs[fd.z] = f
	ok(fd.z < S.families.sky_void.z == false, "sky: the void is the lowest (" .. f .. ")")
end
eq(count(zs), 6, "sky: six different z")
local LIP = {"n", "e", "s", "w", "cnw", "cne", "csw", "cse", "dnw", "dne", "dse", "dsw"}
for over, sets in pairs(S.borders) do
	eq(sets.sky_void, "sky_void_face", "sky: " .. over .. " hangs its face over the void")
	local lip = S.pieces[sets["*"]]
	ok(lip ~= nil, "sky: " .. over .. " has a lip set")
	for _, name in ipairs(LIP) do
		local it = lip and byId[lip[name]]
		ok(it and it.group == "border" and it.family == over and it.piece == "lip_" .. name,
			"sky: " .. over .. " lip " .. name .. " is the piece of that name")
	end
end
local faceWant = {n = "face_s_a", dne = "face_s_b", w = "face_e_a", dsw = "face_e_b", dnw = "inner", cnw = "outer"}
for name, piece in pairs(faceWant) do
	local it = byId[S.pieces.sky_void_face[name]]
	ok(it and it.group == "face" and it.piece == piece, "sky: void face " .. name .. " is " .. piece)
end
eq(count(S.pieces.sky_void_face), 6, "sky: the faces hang south and east only")
for kind, rows in pairs(S.walls.sky) do
	for _, row in ipairs(rows) do
		ok(byId[row[1]] and byId[row[1]].group == "wall", "sky: wall " .. kind .. " " .. row[1])
	end
end
local T = S.themes.sky_ruin
ok(T ~= nil and cfg.themes.sky_ruin == nil, "sky: the theme sky_ruin, not in the plain themes")
local function decorIds(rows, what, walk)
	for _, row in ipairs(rows) do
		local it = byId[row[1]]
		ok(it and it.group == "decor" and (it.walk ~= false) == walk, "sky: " .. what .. " " .. row[1] ..
			(walk and " lies flat" or " blocks"))
	end
end
decorIds(T.decor.scatter, "scatter", true)
for _, cl in ipairs(T.decor.clusters) do
	decorIds(cl.items, "cluster", true)
end
decorIds(T.obstacles.items, "obstacle", false)
decorIds(T.props.items, "prop", false)
for _, row in ipairs(T.lights.items) do
	ok(byId[row[1]] and byId[row[1]].lit, "sky: light " .. row[1] .. " flickers")
end

-- ====================================================================== off: other themes, the gate
local bases = {}
for _, def in ipairs(cfg.areas) do
	bases[def.id] = def
end
local base = bases.cinderfall
local nFam, nTheme = count(cfg.families), count(cfg.themes)
local plain = copy(base)
plain.size, plain.floors, plain.linksPerFloor, plain.seed = {48, 40}, 1, 1, 77
plain.spawns.band = nil
local c1 = A.checksum(A.generate(cfg, copy(plain), {clientPair = 97}))
eq(count(cfg.families), nFam, "off: cfg.families untouched by another theme")
eq(count(cfg.themes), nTheme, "off: cfg.themes untouched by another theme")
eq(A.checksum(A.generate(cfg, copy(plain), {})), c1, "off: the client pair does not change another theme's model")

-- a def of each layout kind (the waste, the cave and the dungeon of the catalogue) on the sky theme, one floor
local function skyDef(kind, seed)
	local def = copy(({waste = bases.cinderfall, cave = bases.emberdeep, dungeon = bases.ossuary})[kind])
	def.theme, def.seed, def.floors, def.linksPerFloor = "sky_ruin", seed, 1, 1
	if kind ~= "dungeon" then
		def.size = {48, 40}
	end
	if def.spawns then
		def.spawns.band = nil
	end
	return def
end
local okNo = pcall(A.generate, copy(cfg), skyDef("waste", 5), {})
ok(not okNo, "gate: sky_ruin without a client pair is refused")
local okOld, err = pcall(A.generate, copy(cfg), skyDef("waste", 5), {clientPair = 96})
ok(not okOld and tostring(err):find("pair 97"), "gate: pair 96 is refused (" .. tostring(err) .. ")")

-- ====================================================================== on: models of the theme
local skyGround, faceId, voidGround = {}, {}, {}
for f, fd in pairs(S.families) do
	for _, row in ipairs(fd.grounds) do
		skyGround[row[1]] = f
		if f == "sky_void" then
			voidGround[row[1]] = true
		end
	end
end
for _, id in pairs(S.pieces.sky_void_face) do
	faceId[id] = true
end
local opts = {clientPair = 97}
local bad = 0
for _, kind in ipairs({"waste", "cave", "dungeon"}) do
	for seed = 1, 3 do
		local c = copy(cfg)
		local def = skyDef(kind, seed * 7919)
		local m = A.generate(c, def, opts)
		local p = A.validate(c, m, opts)
		if #p > 0 then
			bad = bad + 1
			print("  " .. kind .. " seed " .. seed .. ": " .. p[1])
		end
		local voids, faces, floorsSeen, misplaced = 0, 0, {}, 0
		for _, t in ipairs(m.tiles) do
			local f = skyGround[t.ground]
			if not f then
				misplaced = misplaced + 1
			else
				floorsSeen[f] = true
			end
			if voidGround[t.ground] then
				voids = voids + 1
			end
			for _, id in ipairs(t.items or {}) do
				if faceId[id] then
					faces = faces + 1
					if not voidGround[t.ground] then
						misplaced = misplaced + 1
					end
				end
			end
		end
		eq(misplaced, 0, kind .. " " .. seed .. ": sky grounds only, faces only on the void")
		ok(floorsSeen.sky_marble and count(floorsSeen) >= 3, kind .. " " .. seed .. ": the marble and patches of other floors")
		if kind ~= "dungeon" then
			ok(voids > 0 and faces > 0, kind .. " " .. seed .. ": void tiles with faces (" .. voids .. ", " .. faces .. ")")
		end
		eq(A.checksum(A.generate(copy(cfg), skyDef(kind, seed * 7919), opts)), A.checksum(m), kind .. " " .. seed ..
			": deterministic")
	end
end
eq(bad, 0, "every sky model validates")
eq(count(cfg.families), nFam, "the sky models ran on copies: cfg.families untouched")

print(string.format("areagen sky: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
