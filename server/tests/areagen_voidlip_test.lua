-- Run from the server/ folder: luajit tests/areagen_voidlip_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The void lips of the sky floors of client pair 107 (O906, server/README.md "Void lips of the sky floors (O906)"):
-- areagen_config.lua `voidlip` against data/lib/chaos_void_lip_ids.lua (six sets of 12 pieces in the planner order, every
-- sky floor of cfg.sky and cfg.realms that hangs over the void named, over the O857 void and the kit void of O885 where
-- it borrowed the kit's cloud rim); below pair 107 a sky model keeps its bytes, the same
-- cfg serves pair 106 again after a pair 107 run, the O857 face no longer lies at 107 and every lip lies on a void tile
-- next to a floor of its set, the models validate and are deterministic, allowedIds holds the lips at 107 only, and
-- A.mergeVoidLip (areaplan_build.lua) changes copies only.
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
local VL = dofile("data/lib/chaos_void_lip_ids.lua")
local V, S, R = cfg.voidlip, cfg.sky, cfg.realms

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
eq(V.pair, 107, "voidlip: client pair 107")
eq(VL.PAIR, V.pair, "voidlip: the ids file is of the same pair")
ok(V.under.sky_void and V.under.kit_void and count(V.under) == 2, "voidlip: over the O857 void and the kit void")
local LIP = {"n", "e", "s", "w", "cnw", "cne", "csw", "cse", "dnw", "dne", "dse", "dsw"}
eq(count(V.pieces), count(VL.sets), "voidlip: one piece set per set of the ids file")
local setOf = {}
for set, ids in pairs(VL.sets) do
	local mine = V.pieces[set .. "_voidedge"]
	ok(mine ~= nil, "voidlip: set " .. set .. "_voidedge")
	eq(count(ids), 12, "voidlip: " .. set .. " has 12 pieces")
	for _, name in ipairs(LIP) do
		eq(mine and mine[name], ids[name], "voidlip: " .. set .. " " .. name)
		setOf[ids[name]] = set .. "_voidedge"
	end
end
local hangs = 0
for _, P in ipairs({S, R}) do
	for over, rules in pairs(P.borders) do
		if rules.sky_void then
			eq(cfg.skykit.borderAdds[over] and cfg.skykit.borderAdds[over].kit_void, "kit_cloud_rim",
				"voidlip: " .. over .. " borrowed the kit rim before")
			hangs = hangs + 1
			ok(V.borders[over] ~= nil and V.pieces[V.borders[over]] ~= nil, "voidlip: floor " .. over .. " has a lip set")
		end
	end
end
eq(count(V.borders), hangs, "voidlip: every floor over the void, nothing else (" .. hangs .. ")")
for over, set in pairs(V.borders) do
	if over:find("^heaven_") then
		eq(set, "heaven_voidedge", "voidlip: " .. over .. " takes the heaven set")
	else
		eq(set, over .. "_voidedge", "voidlip: " .. over .. " takes its own set")
	end
end

-- ====================================================================== models
local bases = {}
for _, def in ipairs(cfg.areas) do
	bases[def.id] = def
end
local function themeDef(theme, kind, seed)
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
local noLip = copy(cfg)
noLip.voidlip = nil
local faceId = {}
for _, id in pairs(S.pieces.sky_void_face) do
	faceId[id] = true
end
local famOfGround = {}
for _, P in ipairs({S, R, cfg.skykit}) do
	for f, fd in pairs(P.families) do
		for _, row in ipairs(fd.grounds) do
			famOfGround[row[1]] = f
		end
	end
end

local bad, lipsSeen, setsSeen = 0, 0, {}
for _, theme in ipairs({"sky_ruin", "sky_heaven"}) do
	for _, kind in ipairs({"waste", "cave"}) do
		for seed = 1, 3 do
			local s = seed * 7919
			-- below the pair: the bytes of before, with or without the voidlip table, on a fresh cfg and on one used at 107
			for _, pair in ipairs({98, 106}) do
				local want = A.checksum(A.generate(copy(noLip), themeDef(theme, kind, s), {clientPair = pair}))
				eq(A.checksum(A.generate(copy(cfg), themeDef(theme, kind, s), {clientPair = pair})), want,
					theme .. " " .. kind .. " " .. seed .. ": pair " .. pair .. " keeps its bytes")
			end
			local shared = copy(cfg)
			local opts = {clientPair = 107}
			local m = A.generate(shared, themeDef(theme, kind, s), opts)
			eq(A.checksum(A.generate(shared, themeDef(theme, kind, s), {clientPair = 106})),
				A.checksum(A.generate(copy(noLip), themeDef(theme, kind, s), {clientPair = 106})),
				theme .. " " .. kind .. " " .. seed .. ": a cfg used at 107 serves 106 with the old bytes")
			local p = A.validate(shared, m, opts)
			if #p > 0 then
				bad = bad + 1
				print("  " .. theme .. " " .. kind .. " seed " .. seed .. ": " .. p[1])
			end
			eq(A.checksum(A.generate(copy(cfg), themeDef(theme, kind, s), opts)), A.checksum(m),
				theme .. " " .. kind .. " " .. seed .. ": deterministic")
			local grid = {}
			for _, t in ipairs(m.tiles) do
				grid[t.z * 1e8 + t.y * 65536 + t.x] = t
			end
			local faces, misplaced, lips = 0, 0, 0
			for _, t in ipairs(m.tiles) do
				for _, id in ipairs(t.items or {}) do
					if faceId[id] then
						faces = faces + 1
					end
					local set = setOf[id]
					if set then
						lips = lips + 1
						setsSeen[set] = true
						local near = false
						if V.under[famOfGround[t.ground] or ""] then
							for dy = -1, 1 do
								for dx = -1, 1 do
									local n = grid[t.z * 1e8 + (t.y + dy) * 65536 + t.x + dx]
									local f = n and famOfGround[n.ground]
									if f and V.borders[f] == set then
										near = true
									end
								end
							end
						end
						if not near then
							misplaced = misplaced + 1
						end
					end
				end
			end
			eq(faces, 0, theme .. " " .. kind .. " " .. seed .. ": no O857 face at 107")
			eq(misplaced, 0, theme .. " " .. kind .. " " .. seed .. ": every lip on a void tile next to a floor of its set")
			ok(lips > 0, theme .. " " .. kind .. " " .. seed .. ": lips laid (" .. lips .. ")")
			lipsSeen = lipsSeen + lips
		end
	end
end
eq(bad, 0, "every pair 107 sky model validates")
ok(setsSeen.sky_marble_voidedge and setsSeen.heaven_voidedge, "the ruined heaven and the heaven lay their own sets")

-- allowedIds
local allow106 = A.allowedIds(copy(cfg), themeDef("sky_ruin", "waste", 7), {clientPair = 106})
local allow107 = A.allowedIds(copy(cfg), themeDef("sky_ruin", "waste", 7), {clientPair = 107})
ok(not allow106[50502] and allow107[50502], "allowedIds: the marble lip only at 107")

-- A.mergeVoidLip on a copy: the shared sky table stays, the copy names the lip sets
local c = copy(cfg)
A.mergeKit(c)
for _, P in ipairs({c.realms}) do
	for _, part in ipairs({"families", "borders", "pieces"}) do
		for name, d in pairs(P[part]) do
			if not c[part][name] then
				c[part][name] = d
			end
		end
	end
end
local skyRules = c.borders.sky_marble
A.mergeVoidLip(c)
eq(skyRules.sky_void, "sky_void_face", "mergeVoidLip: the shared table keeps the O857 face")
eq(c.borders.sky_marble.sky_void, "sky_marble_voidedge", "mergeVoidLip: the floor names its lip set")
eq(c.borders.sky_marble["*"], "sky_marble_lip", "mergeVoidLip: the lip over another floor stays")
eq(c.borders.heaven_plaza.sky_void, "heaven_voidedge", "mergeVoidLip: a heaven floor names the heaven set")
ok(c.pieces.heaven_voidedge ~= nil, "mergeVoidLip: the lip sets join cfg.pieces")
eq(cfg.borders.sky_marble, nil, "mergeVoidLip: the loaded cfg is untouched")

print(string.format("areagen voidlip: %d checks, %d failed (%d lips laid)", checks, fails, lipsSeen))
if fails > 0 then
	os.exit(1)
end
