-- Run from the server/ folder: luajit tests/areagen_cryptkit_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The crypt kit of client pair 105 in the area generator (O886, server/README.md "Crypt kit (O886)"): every id of
-- areagen_config.lua `cryptkit` is a piece of data/lib/chaos_crypt_kit_ids.lua of the right group and family (grounds, the
-- 12 lip pieces of each floor in the planner's order, walls, decor that blocks only where the theme says so, lit lights);
-- the crypt hunts (marrow, rift_crypt) keep their own theme and model below pair 105 and take the kit theme from it; the
-- kit themes need pair 105; a def of another theme leaves cfg and its model alone; the kit models validate, lay only kit
-- grounds, and one seed gives one model.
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
local CK = dofile("data/lib/chaos_crypt_kit_ids.lua")
local K = cfg.cryptkit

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
eq(K.pair, 105, "crypt kit: client pair 105")
eq(CK.PAIR, K.pair, "crypt kit: the ids file is of the same pair")
local byId = {}
for key, it in pairs(CK.items) do
	byId[it.id] = it
	it.key = key
end
local FAMS = {"crypt_bone", "crypt_cobble", "crypt_flag", "crypt_blood"}
eq(count(K.families), 4, "crypt kit: four families")
local lastZ = 0
for _, f in ipairs(FAMS) do
	local fd = K.families[f]
	ok(fd ~= nil, "crypt kit: family " .. f)
	eq(cfg.families[f], nil, "crypt kit: " .. f .. " is not in the plain families")
	eq(#(fd and fd.grounds or {}), (f == "crypt_blood" or f == "crypt_bone") and 6 or 3, "crypt kit: the variants of " .. f)
	for _, row in ipairs(fd and fd.grounds or {}) do
		local it = byId[row[1]]
		ok(it and it.group == "ground" and it.family == f, "crypt kit: ground " .. tostring(row[1]) .. " of " .. f)
	end
	ok(fd and fd.z > lastZ, "crypt kit: z rises in the kit's order (" .. f .. ")")
	ok(fd and fd.z < cfg.families.earth.z, "crypt kit: " .. f .. " lies under the stock earth")
	lastZ = fd and fd.z or lastZ
end
local LIP = {"n", "e", "s", "w", "cnw", "cne", "csw", "cse", "dnw", "dne", "dse", "dsw"}
for _, over in ipairs(FAMS) do
	local lip = K.pieces[K.borders[over] and K.borders[over]["*"]]
	ok(lip ~= nil, "crypt kit: " .. over .. " has a lip set")
	for _, name in ipairs(LIP) do
		local it = lip and byId[lip[name]]
		ok(it and it.group == "border" and it.family == over and it.piece == "lip_" .. name,
			"crypt kit: " .. over .. " lip " .. name .. " is the piece of that name")
	end
end
for wname, brush in pairs(K.walls) do
	for kind, rows in pairs(brush) do
		for _, row in ipairs(rows) do
			local it = byId[row[1]]
			ok(it and it.group == "wall" and it.walk == false, "crypt kit: wall " .. wname .. " " .. kind .. " " .. row[1])
		end
	end
	eq(cfg.walls[wname], nil, "crypt kit: wall " .. wname .. " is not in the plain walls")
end
for from, to in pairs(K.upgrade) do
	ok(cfg.themes[from] ~= nil, "crypt kit: the crypt hunt theme " .. from .. " exists")
	ok(K.themes[to] ~= nil and cfg.themes[to] == nil, "crypt kit: " .. from .. " upgrades to the kit theme " .. to)
end
for tname, T in pairs(K.themes) do
	local function decorIds(rows, what, walk)
		for _, row in ipairs(rows) do
			local it = byId[row[1]]
			ok(it and it.group == "decor" and (it.walk ~= false) == walk, tname .. ": " .. what .. " " .. row[1] ..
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
		ok(byId[row[1]] and byId[row[1]].lit and byId[row[1]].group == "lit", tname .. ": light " .. row[1] .. " flickers")
	end
	ok(K.walls[T.wall] ~= nil, tname .. ": its wall is a kit wall")
	ok(T.fit and T.fit.clear == 1, tname .. ": one free tile round a big piece")
	for id, wh in pairs(T.fit and T.fit.sizes or {}) do
		local it = byId[id]
		ok(it and it.w == wh[1] and it.h == wh[2], tname .. ": fit size of " .. id .. " is its canvas")
	end
	for _, list in ipairs({T.decor.scatter, T.obstacles.items, T.props.items, T.lights.items}) do
		for _, row in ipairs(list) do
			local it = byId[row[1]]
			if it and it.w * it.h > 1 then
				ok(T.fit and T.fit.sizes[row[1]], tname .. ": big piece " .. it.key .. " has its fit size")
			end
		end
	end
end

-- ====================================================================== below the gate: the crypt hunts keep their bytes
local bases = {}
for _, def in ipairs(cfg.areas) do
	bases[def.id] = def
end
local function small(def, theme, seed)
	local d = copy(def)
	d.theme, d.seed, d.floors, d.linksPerFloor = theme or d.theme, seed or d.seed, 1, 1
	if d.spawns then
		d.spawns.band = nil
	end
	return d
end
local nFam, nTheme, nWall = count(cfg.families), count(cfg.themes), count(cfg.walls)
local marrow = small(bases.marrow)
local held = A.checksum(A.generate(cfg, copy(marrow), {}))
for _, pair in ipairs({97, 100, 104}) do
	local m = A.generate(cfg, copy(marrow), {clientPair = pair})
	eq(A.checksum(m), held, "below 105: marrow keeps its model at pair " .. pair)
	eq(m.theme, "marrow", "below 105: marrow lays its own theme at pair " .. pair)
end
eq(count(cfg.families), nFam, "below 105: cfg.families untouched")
eq(count(cfg.themes), nTheme, "below 105: cfg.themes untouched")
local cave = small(bases.emberdeep, nil, 31)
cave.size = {48, 40}
local c1 = A.checksum(A.generate(cfg, copy(cave), {}))
eq(A.checksum(A.generate(cfg, copy(cave), {clientPair = 105})), c1, "another theme keeps its model at pair 105")
eq(count(cfg.themes), nTheme, "another theme at pair 105: cfg.themes untouched")
local okNo = pcall(A.generate, copy(cfg), small(bases.marrow, "crypt_kit"), {})
ok(not okNo, "gate: crypt_kit without a client pair is refused")
local okOld, err = pcall(A.generate, copy(cfg), small(bases.marrow, "crypt_kit"), {clientPair = 104})
ok(not okOld and tostring(err):find("pair 105"), "gate: pair 104 is refused (" .. tostring(err) .. ")")

-- ====================================================================== at the gate: the kit in the crypt hunts
local kitGround, lipId = {}, {}
for f, fd in pairs(K.families) do
	for _, row in ipairs(fd.grounds) do
		kitGround[row[1]] = f
	end
end
for _, set in pairs(K.pieces) do
	for _, id in pairs(set) do
		lipId[id] = true
	end
end
local opts = {clientPair = 105}
local bad = 0
local function kitModel(label, def, wantTheme)
	local c = copy(cfg)
	local m = A.generate(c, def, opts)
	eq(m.theme, wantTheme, label .. ": lays " .. wantTheme)
	local p = A.validate(c, m, opts)
	if #p > 0 then
		bad = bad + 1
		print("  " .. label .. ": " .. p[1])
	end
	local allowed = A.allowedIds(copy(cfg), def, opts)
	local foreign, kit, seen, lips, kitItems = 0, 0, {}, 0, 0
	for _, t in ipairs(m.tiles) do
		if kitGround[t.ground] then
			kit = kit + 1
			seen[kitGround[t.ground]] = true
		end
		for _, id in ipairs(t.items or {}) do
			if lipId[id] then
				lips = lips + 1
			end
			if byId[id] then
				kitItems = kitItems + 1
			end
			if not allowed[id] then
				foreign = foreign + 1
			end
		end
	end
	ok(kit > 0 and seen.crypt_flag and count(seen) >= 3, label .. ": kit grounds, the flagstones and two more floors")
	ok(lips > 0 and kitItems > lips, label .. ": lips and kit decor (" .. lips .. ", " .. kitItems .. ")")
	eq(foreign, 0, label .. ": every item is one the area may use")
	eq(A.checksum(A.generate(copy(cfg), copy(def), opts)), A.checksum(m), label .. ": deterministic")
	ok(A.checksum(m) ~= held, label .. ": not the held model")
	return m
end
for seed = 1, 3 do
	kitModel("marrow seed " .. seed, small(bases.marrow, nil, seed * 7919), "crypt_kit")
end
local rift = copy(bases.emberdeep)
rift.theme, rift.size, rift.seed, rift.floors, rift.linksPerFloor = "rift_crypt", {48, 40}, 4242, 1, 1
if rift.spawns then
	rift.spawns.band = nil
end
kitModel("rift crypt cave", rift, "crypt_kit_rift")
kitModel("crypt_kit asked by name", small(bases.marrow, "crypt_kit", 99), "crypt_kit")
eq(bad, 0, "every kit model validates")
eq(count(cfg.families), nFam, "the kit models ran on copies: cfg.families untouched")
eq(count(cfg.walls), nWall, "the kit models ran on copies: cfg.walls untouched")

-- ====================================================================== big pieces stand inside the room, off the walls
-- A piece of w x h tiles is drawn up and to the left of its tile: it covers the tiles x - a, y - b. Every tile of the
-- footprint of a kit piece bigger than one tile is walkable room floor (reached on foot from the arrival, no wall piece
-- on it), and so is every tile of the ring round it (one free tile between a big piece and a wall, O886 owner
-- 2026-12-06 "objetos atravessando a parede"). A one-tile piece never stands on a wall tile.
local function placement(label, def)
	local m = A.generate(copy(cfg), def, opts)
	local at, isWall = {}, {}
	local function key(x, y, z)
		return z * 4294967296 + y * 65536 + x
	end
	for _, t in ipairs(m.tiles) do
		at[key(t.x, t.y, t.z)] = t
		for _, id in ipairs(t.items or {}) do
			if byId[id] and byId[id].group == "wall" then
				isWall[key(t.x, t.y, t.z)] = true
			end
		end
	end
	local room, todo = {}, {}
	local a = m.arrival
	if a and at[key(a.x, a.y, a.z)] then
		room[key(a.x, a.y, a.z)] = true
		todo[1] = a
	end
	while #todo > 0 do
		local p = table.remove(todo)
		for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
			local k = key(p.x + d[1], p.y + d[2], p.z)
			if not room[k] and at[k] and not isWall[k] then
				room[k] = true
				todo[#todo + 1] = {x = p.x + d[1], y = p.y + d[2], z = p.z}
			end
		end
	end
	local big, inWall, outRoom, tight = 0, 0, 0, 0
	for _, t in ipairs(m.tiles) do
		for _, id in ipairs(t.items or {}) do
			local it = byId[id]
			if it and (it.group == "decor" or it.group == "lit") then
				if isWall[key(t.x, t.y, t.z)] then
					inWall = inWall + 1
					print("  " .. label .. ": " .. it.key .. " on a wall tile at " .. t.x .. "," .. t.y)
				end
				if it.w * it.h > 1 and room[key(t.x, t.y, t.z)] then
					big = big + 1
					for ax = -1, it.w do
						for by = -1, it.h do
							local k = key(t.x - ax, t.y - by, t.z)
							local foot = ax >= 0 and ax < it.w and by >= 0 and by < it.h
							if not room[k] then
								if foot then
									outRoom = outRoom + 1
									print("  " .. label .. ": " .. it.key .. " at " .. t.x .. "," .. t.y .. " covers " ..
										(isWall[k] and "a wall" or "no room floor") .. " at " .. (t.x - ax) .. "," .. (t.y - by))
								else
									tight = tight + 1
									print("  " .. label .. ": " .. it.key .. " at " .. t.x .. "," .. t.y ..
										" has no free tile at " .. (t.x - ax) .. "," .. (t.y - by))
								end
							end
						end
					end
				end
			end
		end
	end
	eq(inWall, 0, label .. ": no kit piece on a wall tile")
	eq(outRoom, 0, label .. ": every footprint tile of a big piece is room floor")
	eq(tight, 0, label .. ": a free tile round every big piece")
	return big
end
local bigs = 0
for seed = 1, 6 do
	bigs = bigs + placement("marrow seed " .. seed, small(bases.marrow, nil, seed * 104729))
end
for seed = 1, 3 do
	local d = copy(rift)
	d.seed = 4242 + seed * 17
	bigs = bigs + placement("rift crypt seed " .. seed, d)
end
ok(bigs >= 20, "big pieces are still placed (" .. bigs .. ")")
print("  big pieces placed: " .. bigs)

print(string.format("areagen crypt kit: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
