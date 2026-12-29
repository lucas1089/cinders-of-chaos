-- Run from the server/ folder: luajit tests/areagen_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The area generator (data/scripts/chaos/areagen_core.lua, areagen_config.lua): the seeded generator's fixed values,
-- border pieces per neighbour pattern on synthetic cases (all 256 patterns), wall pieces as measured on the live map,
-- the level scaling; every configured area with and without the dark tile set: valid (one connected walkable set over
-- all floors from the arrival, links paired, no item outside the palette, spawns walkable, spread and inside the
-- density band), deterministic (fixed checksums, the same in both interpreters), borders on every transition; many
-- seeds of small caves, dungeons and wastes; then areagen.lua against a mocked engine: the build, the portals, the
-- spawns with their scaling, death, respawn after the spawntime and the view rule, the leash, the dungeon hook.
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
dofile("data/lib/chaos_dark_tiles.lua")
local A = ChaosAreaGenCore
local cfg = dofile("data/scripts/chaos/areagen_config.lua")
local DARK = {dark = true, darkIds = ChaosDarkTiles.ids}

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

-- ====================================================================== the generator: fixed values
local r = A.rng(12345)
eq(r:next(), 1558181227, "first draw after the seed")
eq(r:int(1, 100), 90, "int")
eq(A.hash("emberdeep"), 1909986693, "hash")
local a1, a2 = A.rng(7), A.rng(7)
local same = true
for _ = 1, 500 do
	if a1:next() ~= a2:next() then
		same = false
	end
end
ok(same, "one seed, one sequence")

-- ====================================================================== border pieces (synthetic)
local function pieces(mask)
	local t = A.borderPieces(mask.n, mask.e, mask.s, mask.w, mask.ne, mask.nw, mask.se, mask.sw)
	table.sort(t)
	return table.concat(t, ",")
end
eq(pieces({}), "", "no higher neighbour: no piece")
eq(pieces({n = true}), "n", "north only")
eq(pieces({e = true}), "e", "east only")
eq(pieces({nw = true}), "cnw", "north-west corner only: outer corner")
eq(pieces({se = true}), "cse", "south-east corner only")
eq(pieces({n = true, w = true, nw = true}), "dnw", "north and west: inner corner")
eq(pieces({n = true, w = true}), "dnw", "north and west without the corner: still the inner corner")
eq(pieces({s = true, e = true, se = true}), "dse", "south and east")
eq(pieces({n = true, ne = true, nw = true}), "n", "a side covers its two corners")
eq(pieces({n = true, se = true}), "cse,n", "north side and the opposite corner")
eq(pieces({n = true, s = true}), "n,s", "a one-wide strip between two higher grounds")
eq(pieces({n = true, e = true, s = true, w = true}), "dnw,dse", "surrounded: two inner corners")
eq(pieces({n = true, e = true, s = true}), "dne,s", "three sides")
-- every pattern: each side and each lone corner is covered exactly once, nothing else is drawn
local cover = {n = {n = 1, dnw = 1, dne = 1}, e = {e = 1, dne = 1, dse = 1}, s = {s = 1, dsw = 1, dse = 1},
	w = {w = 1, dnw = 1, dsw = 1}}
local cornerSides = {nw = {"n", "w"}, ne = {"n", "e"}, sw = {"s", "w"}, se = {"s", "e"}}
local allGood = true
for m = 0, 255 do
	local mask = {}
	local names = {"n", "e", "s", "w", "ne", "nw", "se", "sw"}
	for b = 1, 8 do
		mask[names[b]] = math.floor(m / 2 ^ (b - 1)) % 2 == 1
	end
	local list = A.borderPieces(mask.n, mask.e, mask.s, mask.w, mask.ne, mask.nw, mask.se, mask.sw)
	local has = {}
	for _, p in ipairs(list) do
		if has[p] then
			allGood = false
		end
		has[p] = true
	end
	for side, by in pairs(cover) do
		local n = 0
		for p in pairs(has) do
			if by[p] then
				n = n + 1
			end
		end
		if mask[side] and n ~= 1 then
			allGood = false
		end
		if not mask[side] and n ~= 0 then
			allGood = false
		end
	end
	for c, sides in pairs(cornerSides) do
		local lone = mask[c] and not mask[sides[1]] and not mask[sides[2]]
		if lone ~= (has["c" .. c] == true) then
			allGood = false
		end
	end
end
ok(allGood, "all 256 neighbour patterns: every side and lone corner drawn once, nothing more")

-- ====================================================================== wall pieces (measured on the live map)
local wallCases = {
	["-"] = "pole", E = "horizontal", W = "horizontal", EW = "horizontal", N = "vertical", S = "vertical",
	NS = "vertical", ES = "pole", NW = "corner", NE = "vertical", SW = "horizontal", ESW = "horizontal",
	NES = "vertical", NEW = "corner", NSW = "corner", NESW = "corner"
}
for mask, want in pairs(wallCases) do
	local function has(c)
		return mask:find(c, 1, true) ~= nil
	end
	eq(A.wallPiece(has("N"), has("E"), has("S"), has("W")), want, "wall piece " .. mask)
end

-- ====================================================================== level scaling
local sc = A.levelScale(1000, 1000)
ok(sc.health == 1 and sc.damage == 1 and sc.experience == 1, "same level: x1")
sc = A.levelScale(980, 1250)
ok(math.abs(sc.health - (1 + 0.0074 * 1250) / (1 + 0.0074 * 980)) < 1e-9, "health ratio")
ok(sc.health > 1.2 and sc.health < 1.3, "980 -> 1250: about +25% health")
ok(sc.damage > 1.1 and sc.damage < 1.2, "about +16% damage")
ok(math.abs(sc.experience - 1250 / 980) < 1e-9, "experience x L'/L")

-- ====================================================================== config
eq(cfg.aid.entrance, 47950, "entrance action id in the free block")
eq(cfg.aid.exit, 47951, "exit action id")
local hunting = 0
local boxes = {}
for _, def in ipairs(cfg.areas) do
	-- the empty parts of the map: 14336-15359 (hunting areas and the Vault), 24576-25599 (the dungeons 6-9; the full
	-- map has no tile there, the rift slots use 20480-21503)
	local function inBlock(lo, hi)
		return def.origin.x >= lo and def.origin.y >= lo and def.origin.x + def.size[1] <= hi + 1
			and def.origin.y + def.size[2] <= hi + 1
	end
	ok(inBlock(14336, 15359) or (def.dungeon and inBlock(24576, 25599)), def.id .. ": inside an empty part of the map")
	for _, b in ipairs(boxes) do
		local apart = def.origin.x > b.x2 or def.origin.x + def.size[1] - 1 < b.x1 or def.origin.y > b.y2
			or def.origin.y + def.size[2] - 1 < b.y1 or def.origin.z > b.z2 or def.origin.z + (def.floors or 1) - 1 < b.z1
		ok(apart, def.id .. " does not overlap " .. b.id)
	end
	boxes[#boxes + 1] = {id = def.id, x1 = def.origin.x, x2 = def.origin.x + def.size[1] - 1, y1 = def.origin.y,
		y2 = def.origin.y + def.size[2] - 1, z1 = def.origin.z, z2 = def.origin.z + (def.floors or 1) - 1}
	-- every monster is one of ours (a monster file with that name)
	local names = {}
	for _, row in ipairs(def.spawns.monsters) do
		names[#names + 1] = row[1]
	end
	names[#names + 1] = def.boss and def.boss.monster
	for _, name in ipairs(names) do
		-- pack30 names its files after the art: found by the name inside
		local other = {["Gallows Fledgling"] = "pack30/gibbet_fledgling", ["Barrow Haunt"] = "pack30/mound_haunt", ["Doomcrow Flock"] = "pack30/doomcrow_flock"}
		local text = ""
		for _, path in ipairs({name:lower():gsub(" ", "_"), "goblins/" .. name:lower():gsub(" ", "_"), "wildwood/" .. name:lower():gsub(" ", "_"),
			"pack30/" .. name:lower():gsub(" ", "_"), "harvest/" .. name:lower():gsub(" ", "_"),
			other[name] or ""}) do
			local f = io.open("data/monster/monsters/chaos/" .. path .. ".xml", "r")
			if f then
				text = text .. f:read("*a")
				f:close()
			end
		end
		ok(text:find('name="' .. name .. '"', 1, true) ~= nil, def.id .. ": monster file of " .. name)
	end
	if not def.dungeon then
		hunting = hunting + 1
		ok(def.spawns.level[1] >= 1000 and def.spawns.level[2] <= 1300, def.id .. ": levels inside 1000-1300")
		ok(def.entrance and def.back and def.minLevel, def.id .. ": entrance, way back and level gate")
		ok(def.entrance.x >= 30700 and def.entrance.x <= 34600 and def.entrance.y >= 30900 and def.entrance.y <= 33850,
			def.id .. ": the entrance lies in the world")
		local d = math.max(math.abs(def.entrance.x - def.back.x), math.abs(def.entrance.y - def.back.y))
		ok(d == 1 and def.entrance.z == def.back.z, def.id .. ": the way back is next to the entrance portal")
	end
end
eq(hunting, 3, "three hunting areas")
-- the queue dungeons: the Vault (5) and the four deep dungeons (6-9, levels 1000 / 1300 / 1600 / 2000), each with its
-- own boss file, the Vault's run and challenges, a boss chest and a level band at its entry level
local dungeons, dIds = {}, {}
for _, def in ipairs(cfg.areas) do
	if def.dungeon then
		local d = def.dungeon
		dungeons[#dungeons + 1] = def
		ok(not dIds[d.id] and d.id >= 5, def.id .. ": a dungeon id of its own after the four base ones")
		dIds[d.id] = true
		eq(d.time, 900, def.id .. ": a run of at most 15 minutes (owner, 2026-10-14)")
		eq(d.party, 1, def.id .. ": solo like the Vault")
		eq(#d.bossHealth, 6, def.id .. ": a boss curve for the six difficulties")
		ok(def.spawns.level[1] == d.level and def.spawns.level[2] == d.level + 50, def.id .. ": monsters of its band")
		ok(def.boss.level == d.level + 100, def.id .. ": the boss 100 levels above the entry")
		local speed = d.challenges[1]
		ok(speed.key == "speed" and speed.maxMs == math.floor(d.time * 0.4 / 60 + 0.5) * 60 * 1000
			and d.challenges[2].key == "flawless", def.id .. ": speed (40% of the run) and flawless")
		if d.id > 5 then
			ok(d.chest and d.chest.gold > 0, def.id .. ": a boss chest")
		end
	end
end
ok(#dungeons >= 5, "the five generated dungeons, and those of the Forge (O1150)")
-- the run model (dungeons_difficulty.lua D.runSeconds, server/README.md "Solo kill times"): from the monster files and
-- the generated spawns, a capable player at the dungeon's level needs about 10 minutes at difficulty 1 and stays well
-- inside the 15 minute limit at 6; the boss alone 2-3 minutes at 1 and 5-6 at 6
do
	local DD = dofile("data/scripts/chaos/dungeons_difficulty.lua")
	-- pack combat (pace.lua): the trash at the pace curve's health, the walk per pack
	dofile("data/scripts/chaos/pace_core.lua")
	local pc = dofile("data/scripts/chaos/pace_config.lua")
	local mechs = dofile("data/scripts/chaos/dungeon_mechs_config.lua") -- O1173: what the mechanism adds to a run
	local function fileHp(name)
		for _, folder in ipairs({"", "goblins/", "wildwood/", "pack30/", "harvest/"}) do
			local f = io.open("data/monster/monsters/chaos/" .. folder .. name:lower():gsub(" ", "_") .. ".xml", "r")
			if f then
				local text = f:read("*a")
				f:close()
				return tonumber(text:match('<health now="(%d+)"')) or 0
			end
		end
		-- a file under another name than its monster's: the bounty pool's row
		local f = io.open("data/scripts/chaos/bounty_pool.lua", "r")
		local text = f:read("*a")
		f:close()
		local hp = tonumber(text:match('{name = "' .. name .. '", [^\n]-health = (%d+)')) or 0
		ok(hp > 0, name .. ": a health")
		return hp
	end
	for _, def in ipairs(dungeons) do
		local m = A.generate(cfg, def, {})
		local mons = {}
		for _, s in ipairs(m.spawns) do
			mons[#mons + 1] = {hp = fileHp(s.monster) * (def.spawns.health or 1), level = s.level, count = s.count,
				pace = ChaosPaceCore.factors(pc, s.level, true, true).health}
		end
		local b = def.boss
		local spec = {level = def.dungeon.level + 25, monsters = mons, need = 0.85, packs = #m.spawns,
			boss = DD.levelHealth(fileHp(b.monster), b.level) * b.healthMult, bossCurve = def.dungeon.bossHealth,
			trashCurve = def.dungeon.trashHealth, mech = (mechs.areas[def.id] or {}).seconds}
		local r1, r6 = DD.runSeconds(spec, 1), DD.runSeconds(spec, 6)
		-- the owner's rule (2026-10-14): at least 100 monsters in every queue dungeon, in packs (pace)
		ok(r1.monsters >= 100, def.id .. string.format(": at least 100 monsters (%d)", r1.monsters))
		ok(r1.monsters / #m.spawns >= 4, def.id .. string.format(": in packs (%.1f a pack)", r1.monsters / #m.spawns))
		ok(r1.total >= 480 and r1.total <= 660, def.id .. string.format(": about 10 minutes at difficulty 1 (%d s)", math.floor(r1.total)))
		-- O1182: who skips the mechanism waits for the gate instead: never quicker than doing it, and still inside the limit at 6
		local mech = mechs.areas[def.id]
		if mech and not mech.optional then
			ok(mechs.yieldSeconds >= 1.5 * mech.seconds, def.id .. ": waiting for the gate is no short way (" .. mech.seconds .. " s)")
			local waited = r6.total - mech.seconds + mechs.yieldSeconds
			ok(waited <= 0.97 * def.dungeon.time, def.id .. string.format(": the gate gives way in time at 6 (%d s)", math.floor(waited)))
		end
		ok(r6.total <= 0.92 * def.dungeon.time, def.id .. string.format(": difficulty 6 inside the limit (%d s)", math.floor(r6.total)))
		ok(r1.boss >= 120 and r1.boss <= 180, def.id .. string.format(": the boss 2-3 minutes at 1 (%d s)", math.floor(r1.boss)))
		ok(r6.boss >= 270 and r6.boss <= 390, def.id .. string.format(": the boss 4.5-6.5 minutes at 6 (%d s)", math.floor(r6.boss)))
		ok(#def.dungeon.trashHealth == 6, def.id .. ": its own trash curve")
	end
end
local levels = {}
for _, def in ipairs(dungeons) do
	if not def.forge then
		levels[#levels + 1] = def.dungeon.level
	end
end
eq(table.concat(levels, ","), "50,100,300,800,1000,1300,1600,2000,400,700,1150", "the dungeons follow the levels")

-- ====================================================================== the configured areas
-- Fixed checksums: change them together with the config (python3 -I server/tools/areagen_export.py summary prints them).
local SUMS = {emberdeep = 283372836, ossuary = 1221939955, cinderfall = 766991134, vault = 2125522065,
	marrow = 1928818675, crucible = 26295666, sanctum = 1321453866, throne = 1082124787,
	cellars = 1388340011, cloister = 1265770410, priory = 884342253,
	gaol = 645057939, barrow = 1205744060, masquerade = 1867330367}

-- ground id -> family (stock and dark)
local famOf = {}
for name, f in pairs(cfg.families) do
	for _, row in ipairs(f.grounds) do
		local id = type(row[1]) == "number" and row[1] or ChaosDarkTiles.ids[row[1]]
		famOf[id] = name
	end
end

local function borderCheck(model, opts)
	-- every 4-neighbour transition between two families whose higher one has a border set over the lower one carries
	-- a piece of that set on the lower tile
	local at = {}
	for _, t in ipairs(model.tiles) do
		at[t.z * 2 ^ 32 + t.y * 65536 + t.x] = t
	end
	local missing, transitions = 0, 0
	for _, t in ipairs(model.tiles) do
		local f = famOf[t.ground]
		for _, d in ipairs({{0, -1}, {1, 0}, {0, 1}, {-1, 0}}) do
			local o = at[t.z * 2 ^ 32 + (t.y + d[2]) * 65536 + t.x + d[1]]
			local g = o and famOf[o.ground]
			if f and g and f ~= g and cfg.families[g].z > cfg.families[f].z then
				local set = cfg.borders[g] and (cfg.borders[g][f] or cfg.borders[g]["*"])
				if set then
					transitions = transitions + 1
					local ids = {}
					for _, v in pairs(cfg.pieces[set]) do
						ids[type(v) == "number" and v or ChaosDarkTiles.ids[v]] = true
					end
					local found = false
					for _, id in ipairs(t.items) do
						if ids[id] then
							found = true
						end
					end
					if not found then
						missing = missing + 1
					end
				end
			end
		end
	end
	return missing, transitions
end

for _, def in ipairs(cfg.areas) do
	for _, opts in ipairs({{}, DARK}) do
		local tag = def.id .. (opts.dark and " (dark)" or "")
		local m = A.generate(cfg, def, opts)
		local problems = A.validate(cfg, m, opts)
		eq(#problems, 0, tag .. ": valid: " .. table.concat(problems, "; "))
		eq(A.checksum(A.generate(cfg, def, opts)), A.checksum(m), tag .. ": the same seed gives the same model")
		if not opts.dark then
			eq(A.checksum(m), SUMS[def.id], tag .. ": fixed checksum")
		end
		local missing, transitions = borderCheck(m, opts)
		ok(transitions > 0 or def.kind == "dungeon", tag .. ": has bordered transitions")
		eq(missing, 0, tag .. ": every transition bordered (" .. transitions .. ")")
		-- spawns: spread and from the area's set
		local allowedMonster = {}
		for _, row in ipairs(def.spawns.monsters) do
			allowedMonster[row[1]] = true
		end
		local close = 0
		for i, s in ipairs(m.spawns) do
			ok(allowedMonster[s.monster], tag .. ": monster of the area's set")
			ok(s.level >= def.spawns.level[1] and s.level <= def.spawns.level[2], tag .. ": level inside the band")
			for j = i + 1, #m.spawns do
				local o = m.spawns[j]
				if o.z == s.z and (o.x - s.x) ^ 2 + (o.y - s.y) ^ 2 < def.spawns.minDistance ^ 2 then
					close = close + 1
				end
			end
		end
		eq(close, 0, tag .. ": spawn points at least minDistance apart")
		-- dungeon rooms: never more than roomCap monsters per 100 walkable tiles
		if def.spawns.roomCap and m.rooms then
			local over = 0
			for _, q in ipairs(m.rooms) do
				local w, n = 0, 0
				for y = q.y1, q.y2 do
					for x = q.x1, q.x2 do
						if m.walk[q.z][y * 65536 + x] then
							w = w + 1
						end
					end
				end
				for _, s in ipairs(m.spawns) do
					if s.z == q.z and s.x >= q.x1 and s.x <= q.x2 and s.y >= q.y1 and s.y <= q.y2 then
						n = n + s.count
					end
				end
				if n > math.max(1, math.floor(w * def.spawns.roomCap / 100 + 0.5)) then
					over = over + 1
				end
			end
			eq(over, 0, tag .. ": no room above its monster cap")
		end
		ok(m.boss ~= nil, tag .. ": a boss room with its boss")
		-- the guide's numbers: decoration and lights per walkable tile
		local deco = m.stats.deco / m.stats.walkable
		ok(deco >= 0.06 and deco <= 0.35, tag .. string.format(": decoration %.2f per tile", deco))
		if def.kind ~= "waste" then
			ok(m.stats.lights * 100 / m.stats.walkable >= 2, tag .. ": 2+ lights per 100 tiles")
		end
		-- dark ids only with the dark set
		local darkSet = {}
		for _, id in pairs(ChaosDarkTiles.ids) do
			darkSet[id] = true
		end
		local darkUsed = 0
		for _, t in ipairs(m.tiles) do
			if darkSet[t.ground] then
				darkUsed = darkUsed + 1
			end
			for _, id in ipairs(t.items) do
				if darkSet[id] then
					darkUsed = darkUsed + 1
				end
			end
		end
		if opts.dark then
			ok(darkUsed > 0, tag .. ": uses the dark tile set")
		else
			eq(darkUsed, 0, tag .. ": no dark tile without the set")
		end
	end
end

-- density of the three hunting areas: "big and full" (2026-10-14), since pack combat (pace) 4.5 per 100 tiles like the
-- filled base hunts, most points packs of 2-4
local total = 0
for _, def in ipairs(cfg.areas) do
	if not def.dungeon then
		local m = A.generate(cfg, def, {})
		total = total + m.stats.monsters
		ok(m.stats.density >= 4.0 and m.stats.density <= 5.0, def.id .. ": density 4.0-5.0 per 100 tiles")
		local packs, points = 0, 0
		for _, sp in ipairs(m.spawns) do
			points = points + 1
			if (sp.count or 1) >= 2 then
				packs = packs + 1
			end
		end
		ok(packs >= points * 0.5, def.id .. ": at least half the points are packs (" .. packs .. "/" .. points .. ")")
	end
end
ok(total >= 920 and total <= 1120, "the three areas hold about 1,020 monsters (" .. total .. ")")

-- ====================================================================== many seeds, small areas
local base = {}
for _, def in ipairs(cfg.areas) do
	base[def.id] = def
end
local variants = {
	{from = "emberdeep", size = {44, 34}, floors = 2, links = 1},
	{from = "emberdeep", size = {40, 30}, floors = 3, links = 1},
	{from = "ossuary", size = {56, 44}, floors = 2, links = 1},
	{from = "cinderfall", size = {50, 40}, floors = 1, links = 0},
	{from = "vault", size = {50, 44}, floors = 1, links = 0}
}
local bad, runs = 0, 0
for _, v in ipairs(variants) do
	for seed = 1, 12 do
		local def = copy(base[v.from])
		def.size, def.floors, def.linksPerFloor, def.seed = v.size, v.floors, math.max(1, v.links), seed * 7919
		def.spawns.band = nil
		if def.kind == "dungeon" then
			def.layout.rooms = {5, 7}
			def.layout.bossRoom = 9
		end
		local m = A.generate(cfg, def, {})
		local problems = A.validate(cfg, m, {})
		runs = runs + 1
		if #problems > 0 then
			bad = bad + 1
			print("  seed " .. seed .. " " .. v.from .. " " .. v.size[1] .. "x" .. v.size[2] .. ": " .. problems[1])
		end
	end
end
eq(bad, 0, "small areas over many seeds are valid (" .. runs .. " runs)")

-- ====================================================================== areagen.lua against a mocked engine
do
	local tiles, monsters, nextId, nowT = {}, {}, 1000, 0
	local registered = {}
	local function key(p)
		return p.z * 2 ^ 32 + p.y * 65536 + p.x
	end
	function Position(x, y, z)
		local p = {x = x, y = y, z = z}
		function p:sendMagicEffect() end
		return p
	end
	CONST_ME_TELEPORT, CONST_PROP_BLOCKSOLID, TILESTATE_TELEPORT, TILESTATE_FLOORCHANGE = 11, 1, 2, 4
	COMBAT_HEALING, COMBAT_PHYSICALDAMAGE, CONDITION_INFIGHT, MESSAGE_EVENT_ADVANCE, MESSAGE_INFO_DESCR = 1, 2, 3, 4, 5
	local function newTile(p)
		local t = {pos = p, items = {}, ground = nil}
		function t:getGround() return self.ground end
		function t:getItemById(id)
			for _, it in ipairs(self.items) do
				if it.id == id then return it end
			end
		end
		function t:hasProperty() return false end
		function t:getHouse() return nil end
		function t:hasFlag() return false end
		return t
	end
	function Tile(p)
		return tiles[key(p)]
	end
	-- the live map has one tile at the entrance of each area (the mock's "world")
	for _, def in ipairs(cfg.areas) do
		if def.entrance then
			for _, p in ipairs({def.entrance, def.back}) do
				local t = newTile(p)
				t.ground = {id = 100}
				tiles[key(p)] = t
			end
		end
	end
	Game = {}
	function Game.createTile(p)
		local t = tiles[key(p)] or newTile(p)
		tiles[key(p)] = t
		return t
	end
	function Game.createItem(id, count, p)
		local t = tiles[key(p)]
		local it = {id = id}
		function it:remove()
			for k, x in ipairs(t.items) do
				if x == self then
					table.remove(t.items, k)
					return true
				end
			end
		end
		function it:setActionId(a) self.aid = a end
		function it:getActionId() return self.aid or 0 end
		if not t.ground then
			t.ground = it
		else
			t.items[#t.items + 1] = it
		end
		return it
	end
	local seers = {}
	function Game.getSpectators(p, multifloor, onlyPlayers, rx, rx2, ry)
		local out = {}
		rx, ry = rx or 9, ry or 7
		for _, s in ipairs(seers) do
			if s.pos.z == p.z and math.abs(s.pos.x - p.x) <= rx and math.abs(s.pos.y - p.y) <= ry then
				out[#out + 1] = s
			end
		end
		return out
	end
	local levels = {}
	function Game.createMonster(name, p)
		nextId = nextId + 1
		local m = {id = nextId, name = name, pos = {x = p.x, y = p.y, z = p.z}, hp = 100000, events = {}}
		function m:getId() return self.id end
		function m:getMonsterLevel() return 980 end
		function m:getMaxHealth() return self.hp end
		function m:setMaxHealth(v) self.hp = v end
		function m:setHealth() end
		function m:registerEvent(e) self.events[e] = true end
		function m:getPosition() return Position(self.pos.x, self.pos.y, self.pos.z) end
		function m:getTarget() return self.target end
		function m:teleportTo(q) self.pos = {x = q.x, y = q.y, z = q.z} end
		function m:remove() monsters[self.id] = nil end
		monsters[m.id] = m
		return m
	end
	function Monster(id)
		return monsters[id]
	end
	function ItemType(id)
		return {getId = function() return ChaosDarkTiles.ids.obsidian_floor == id and 0 or id end}
	end
	os.mtime = function() return nowT end
	local function event(kind)
		return function(name)
			local o = {name = name, kind = kind}
			function o:type(t) self.t = t end
			function o:interval(ms) self.ms = ms end
			function o:aid(...) self.aids = {...} end
			function o:separator() end
			function o:register(idx) registered[#registered + 1] = self end
			return o
		end
	end
	GlobalEvent, CreatureEvent, MoveEvent, TalkAction = event("global"), event("creature"), event("move"), event("talk")
	EventCallback = {register = function(self) registered[#registered + 1] = self end}
	DUNGEON_SYSTEM = {Dungeons = {}}
	Chaos = {isStaff = function() return false end, dungeons = {extra = {}}, healthFactor = function() return 1 end, scaleHealth = function(hp) return hp end}
	ChaosRespawnConfig = dofile("data/scripts/chaos/respawn_config.lua")
	dofile("data/scripts/chaos/areagen.lua")
	local function find(name)
		for _, e in ipairs(registered) do
			if e.name == name then
				return e
			end
		end
	end
	-- startup: every area built (the dark set is "missing" one item here, so the stock palette is used)
	find("ChaosAreaGenStartup").onStartup()
	local AG = ChaosAreaGen
	for _, def in ipairs(cfg.areas) do
		ok(AG.built[def.id], def.id .. ": built at startup")
	end
	local em = AG.areas.emberdeep
	local model = em.model
	local t = Tile(Position(model.exit.x, model.exit.y, model.exit.z))
	ok(t and t:getItemById(cfg.items.portal) and t:getItemById(cfg.items.portal):getActionId() == cfg.aid.exit,
		"the exit portal carries its action id")
	local e = Tile(Position(em.def.entrance.x, em.def.entrance.y, em.def.entrance.z))
	ok(e:getItemById(cfg.items.portal) and e:getItemById(cfg.items.portal):getActionId() == cfg.aid.entrance,
		"the entrance portal is placed on the map with its action id")
	-- its look text comes from this config: the area's name and level band (cityportals.lua, cityportals_fx.lua)
	eq(ChaosCityPortals.kindOf(cfg.aid.entrance), "hunt", "the entrance is a labelled city portal")
	-- run 50917783128: the entrances are base map tiles; on the campaign world they (and the exit's way back to them)
	-- stand down unless the world names the place
	ok(AG.entranceOnMap(em.def), "base map: the entrance is on the map")
	Chaos.campaignActive = function() return true end
	ChaosPlace = {has = function() return false end}
	ok(not AG.entranceOnMap(em.def), "campaign world: no entrance (the exit leads to the temple)")
	ChaosPlace = {has = function(name) return name == "areagen.emberdeep.entrance" end}
	ok(AG.entranceOnMap(em.def), "campaign world naming the entrance: on the map")
	Chaos.campaignActive, ChaosPlace = nil, nil
	for _, def in ipairs(cfg.areas) do
		if def.entrance and AG.built[def.id] then
			local lv = def.spawns and def.spawns.level
			local want = lv and lv[2] ~= lv[1] and string.format("%s, levels %d-%d", def.name, lv[1], lv[2]) or def.name
			eq(ChaosCityPortals.titleOf(cfg.aid.entrance, def.entrance), lv and lv[2] == lv[1]
				and string.format("%s, level %d", def.name, lv[1]) or want, def.id .. ": the look text names the area and its levels")
		end
	end
	local count = 0
	for _ in pairs(monsters) do
		count = count + 1
	end
	local want = 0
	for _, def in ipairs(cfg.areas) do
		if not def.dungeon then
			local m = AG.areas[def.id].model
			want = want + m.stats.monsters + (m.boss and 1 or 0)
		end
	end
	eq(count, want, "every hunting area filled at startup (the dungeon waits for its run)")
	-- scaling: a level 980 monster in a level 1000-1100 area gets more health and a damage / experience factor
	local p1 = em.points[1]
	local m1 = monsters[p1.alive[1]]
	local s1 = A.levelScale(980, p1.level)
	eq(m1.hp, math.floor(100000 * s1.health), "health scaled to the point's level")
	ok(m1.events.ChaosAreaGenDeath, "the death event is on the monster")
	local dmg = find("ChaosAreaGenPlayerHit").onHealthChange(nil, m1, -1000, COMBAT_PHYSICALDAMAGE, -100, 0)
	eq(dmg, math.floor(-1000 * s1.damage), "damage to players scaled")
	-- a boss mechanic's scripted share hit is not scaled (seen in a client 2026-11-26: the Last Hymn x1.4 here)
	ChaosBossMech = {scriptedHit = function(a) return a == m1 end}
	eq(find("ChaosAreaGenPlayerHit").onHealthChange(nil, m1, -1000, COMBAT_HOLYDAMAGE, -100, 0), -1000,
		"a scripted share hit of a scaled monster: untouched")
	eq(find("ChaosAreaGenPlayerMana").onManaChange(nil, m1, -1000, COMBAT_HOLYDAMAGE, -100, 0), -1000,
		"a scripted share hit on the mana: untouched")
	ChaosBossMech = nil
	local exp = EventCallback.onGainExperience(nil, m1, 1000, 1000)
	eq(exp, math.floor(1000 * s1.experience + 1e-9), "experience scaled")
	local boss
	for _, p in ipairs(em.points) do
		if p.boss then
			boss = monsters[p.alive[1]]
		end
	end
	ok(boss and boss.hp == math.floor(100000 * A.levelScale(980, em.def.boss.level).health * em.def.boss.healthMult),
		"the boss: its level and its health multiplier")
	-- death, then respawn after the spawntime (no hunters: 100%). The loot chain runs after the death event: the point and the
	-- scaling of the dead monster stay known for it, and go 10 s later (O1168)
	local later = {}
	addEvent = function(fn, ms, ...) later[#later + 1] = {fn = fn, ms = ms, args = {...}} end
	find("ChaosAreaGenDeath").onDeath(m1)
	eq(AG.pointOf[m1.id], p1, "the loot still finds the point")
	ok(AG.scaled[m1.id], "and the scaling")
	eq(#later, 1, "one clean-up is planned")
	eq(later[1].ms, 10000, "after the corpse is filled")
	later[1].fn((table.unpack or unpack)(later[1].args))
	eq(AG.pointOf[m1.id], nil, "then the point is forgotten")
	eq(AG.scaled[m1.id], nil, "and the scaling")
	monsters[m1.id] = nil
	eq(#p1.alive, p1.count - 1, "death frees the point")
	local tick = find("ChaosAreaGenTick").onThink
	nowT = p1.spawntime * 1000 - 1
	tick()
	eq(#p1.alive, p1.count - 1, "not before the spawntime")
	-- a player sees the spot: the timer starts again
	seers[1] = {pos = {x = p1.x + 3, y = p1.y, z = p1.z}, isPlayer = function() return true end,
		getPlayer = function() return nil end}
	nowT = p1.spawntime * 1000
	tick()
	eq(#p1.alive, p1.count - 1, "a player in view: no respawn")
	seers[1] = nil
	nowT = p1.spawntime * 2000 - 1
	tick()
	eq(#p1.alive, p1.count - 1, "the timer started again")
	nowT = p1.spawntime * 2000 + 1
	tick()
	eq(#p1.alive, p1.count, "respawned after the second wait")
	-- O163: a type written in Lua with a stock level range (rolled level 3, stats of a level 150+ monster: Giant Hornet)
	-- is not scaled from that 3: ChaosLoot.ownLevel says it has no real level, so health and experience stay as set
	do
		local realCreate = Game.createMonster
		Game.createMonster = function(name, p, ...)
			local m = realCreate(name, p, ...)
			function m:getMonsterLevel() return 3 end
			return m
		end
		ChaosLoot = {ownLevel = function() return 0 end}
		local victim = monsters[p1.alive[1]]
		find("ChaosAreaGenDeath").onDeath(victim)
		monsters[victim.id] = nil
		nowT = p1.spawntime * 4000
		tick()
		local hornet = monsters[p1.alive[#p1.alive]]
		eq(hornet.hp, 100000, "stock level range: health not multiplied by (1 + 0.0074 T) / (1 + 0.0074 x 3)")
		eq(AG.scaled[hornet.id].experience, 1, "stock level range: experience not multiplied by T / 3")
		Game.createMonster = realCreate
		ChaosLoot = nil
	end
	-- respawn near players (engine patch 0041, config spawnNearPlayers): the map spawns' rule, read from configKeys
	do
		local settings = {[1] = true, [2] = 2}
		local function setKeys()
			configKeys = {SPAWN_NEAR_PLAYERS = 1, SPAWN_MIN_PLAYER_DISTANCE = 2}
			configManager = {getBoolean = function(k) return settings[k] end, getNumber = function(k) return settings[k] end}
		end
		local effects, forced = 0, 0
		local realPosition, realCreate = Position, Game.createMonster
		Position = function(x, y, z)
			local q = realPosition(x, y, z)
			function q:sendMagicEffect(e)
				if e == CONST_ME_TELEPORT then effects = effects + 1 end
			end
			return q
		end
		Game.createMonster = function(name, q, extended, force)
			if force then forced = forced + 1 end
			return realCreate(name, q, extended, force)
		end
		TILESTATE_PROTECTIONZONE = 8
		local tl = Tile(Position(p1.x, p1.y, p1.z))
		local tileState = {creatures = 0, pz = false, block = false}
		function tl:getCreatureCount() return tileState.creatures end
		function tl:hasFlag(f) return f == TILESTATE_PROTECTIONZONE and tileState.pz end
		function tl:hasProperty(pr) return pr == CONST_PROP_BLOCKSOLID and tileState.block end
		local player = {isPlayer = function() return true end, getPlayer = function() return nil end}
		local base = p1.spawntime * 2000 + 1
		local round = 0
		-- kill one monster of p1 with a player at (dx, 0) and step past the spawntime: true when it came back
		local function trial(dx)
			round = round + 1
			local victim = monsters[p1.alive[#p1.alive]]
			find("ChaosAreaGenDeath").onDeath(victim)
			monsters[victim.id] = nil
			player.pos = {x = p1.x + dx, y = p1.y, z = p1.z}
			seers[1] = player
			nowT = base + round * p1.spawntime * 3000
			tick()
			local back = #p1.alive == p1.count
			seers[1] = nil
			if not back then
				nowT = nowT + p1.spawntime * 1000 + 1
				tick() -- nobody in view: the point fills, ready for the next trial
			end
			return back
		end
		eq(AG.nearPlayersDistance(), nil, "no config keys (an engine without 0041): the old rule")
		ok(not trial(4), "no config keys: no respawn in view")
		setKeys()
		eq(AG.nearPlayersDistance(), 2, "spawnNearPlayers on: distance 2")
		effects, forced = 0, 0
		ok(trial(4), "a player 4 sqm away sees the point: it respawns")
		ok(effects >= 1, "the respawn in view shows the teleport effect")
		eq(forced, 0, "a fill in view never uses the forced placement")
		ok(not trial(1), "a player next to the point: no respawn")
		ok(trial(2), "a player 2 sqm away: it respawns")
		tileState.creatures = 1
		ok(not trial(4), "a creature on the point: no respawn")
		tileState.creatures = 0
		tileState.pz = true
		ok(not trial(4), "a protection zone point: no respawn")
		tileState.pz = false
		tileState.block = true
		ok(not trial(4), "a blocking item on the point: no respawn")
		tileState.block = false
		settings[2] = 5
		ok(not trial(4), "spawnMinPlayerDistance 5: a player 4 sqm away blocks it")
		settings[2] = 99
		eq(AG.nearPlayersDistance(), 7, "the distance is at most 7")
		settings[2] = 2
		settings[1] = false
		eq(AG.nearPlayersDistance(), nil, "spawnNearPlayers off: the old rule")
		ok(not trial(4), "spawnNearPlayers off: no respawn in view")
		-- a point of several monsters: the others land up to 2 sqm away, so the player box grows by 2
		player.pos = {x = p1.x + 3, y = p1.y, z = p1.z}
		seers[1] = player
		ok(AG.canSpawnNear({x = p1.x, y = p1.y, z = p1.z, count = 1, alive = {}}, 2), "one monster: a player 3 sqm away is fine")
		ok(not AG.canSpawnNear({x = p1.x, y = p1.y, z = p1.z, count = 3, alive = {}}, 2),
			"three monsters: a player 3 sqm away is too close")
		seers[1] = nil
		configKeys, configManager = nil, nil
		Position, Game.createMonster = realPosition, realCreate
		eq(#p1.alive, p1.count, "p1 full again after the trials")
	end
	-- leash: a monster far away without a target walks back
	local m2 = monsters[em.points[2].alive[1]]
	m2.pos = {x = m2.pos.x + 30, y = m2.pos.y, z = m2.pos.z}
	tick()
	eq(m2.pos.x, em.points[2].x, "leash: back to its point")
	-- the generated dungeon: registered, filled by the dungeon system's run start
	local vault = AG.areas.vault
	local d = vault.def.dungeon
	ok(DUNGEON_SYSTEM.Dungeons[d.id] and DUNGEON_SYSTEM.Dungeons[d.id].Level == d.level, "the vault is a base dungeon")
	-- its box (the area of a queue run in dungeons.lua: who is inside, the count, the clean-up) holds the entry point,
	-- the exit portal, the boss and every spawn
	do
		local dg = DUNGEON_SYSTEM.Dungeons[d.id]
		local f, t = dg.FromPos, dg.ToPos
		local function inside(q)
			return q.x >= f.x and q.x <= t.x and q.y >= f.y and q.y <= t.y and q.z >= f.z and q.z <= t.z
		end
		local vm = vault.model
		ok(inside(dg.DungeonPos) and inside(vm.exit) and inside(vm.boss), "the vault: entry, exit and boss in its box")
		local out = 0
		for _, s in ipairs(vm.spawns) do
			out = out + (inside(s) and 0 or 1)
		end
		eq(out, 0, "the vault: spawns outside its box")
	end
	local extra = Chaos.dungeons.extra[d.id]
	ok(extra and extra.populate and extra.bossType == vault.def.boss.monster, "the dungeon hook and the boss look")
	-- the boss room gate: closed at registration and at every run start, the boss waits for the unlock
	local gate = vault.gate
	ok(gate and #gate > 0, "the vault: a gate on its boss room doorways")
	local function gateClosed()
		local n = 0
		for _, g in ipairs(gate) do
			local tl = Tile(Position(g.x, g.y, g.z))
			n = n + ((tl and tl:getItemById(g.id)) and 1 or 0)
		end
		return n
	end
	eq(gateClosed(), #gate, "the gate is closed after the build")
	extra.populate()
	local n = 0
	local bossPoint
	for _, p in ipairs(vault.points) do
		n = n + #p.alive
		if p.boss then
			bossPoint = p
		end
	end
	eq(n, vault.model.stats.monsters, "a run fills every point, not the boss")
	eq(#bossPoint.alive, 0, "the boss waits for the unlock")
	eq(gateClosed(), #gate, "the gate is closed at the run start")
	ok(extra.unlock ~= nil, "the unlock hook")
	extra.unlock()
	eq(#bossPoint.alive, 1, "unlocked: the boss appears")
	eq(gateClosed(), 0, "unlocked: the gate opens")
	extra.unlock()
	eq(#bossPoint.alive, 1, "a second unlock never doubles the boss")
	n = n + 1
	extra.populate()
	eq(gateClosed(), #gate, "the next run closes the gate again")
	eq(#bossPoint.alive, 0, "the next run removes the boss")
	extra.unlock()
	local n2 = 0
	for _, m in pairs(monsters) do
		local o = vault.model.origin
		if m.pos.z == o.z and m.pos.x >= o.x and m.pos.x < o.x + vault.model.w and m.pos.y >= o.y
			and m.pos.y < o.y + vault.model.h then
			n2 = n2 + 1
		end
	end
	eq(n2, n, "a second run replaces the monsters, never doubles them")
	-- every generated dungeon: the gate seals its boss room (a walk from the boss over the walkable tiles of its floor,
	-- the gate tiles blocked, never leaves the room)
	for _, id in ipairs({"cellars", "cloister", "priory", "vault", "marrow", "crucible", "sanctum", "throne", "gaol", "barrow", "masquerade"}) do
		local a = AG.areas[id]
		local q, walk = a.model.bossRoom, a.model.walk[a.model.bossRoom.z]
		local blocked = {}
		for _, g in ipairs(a.gate) do
			blocked[g.y * 65536 + g.x] = true
			ok(g.z == q.z, id .. ": gate on the boss floor")
		end
		local seen, stack, outside = {}, {{a.model.boss.x, a.model.boss.y}}, 0
		seen[a.model.boss.y * 65536 + a.model.boss.x] = true
		while #stack > 0 do
			local c = table.remove(stack)
			if c[1] < q.x1 or c[1] > q.x2 or c[2] < q.y1 or c[2] > q.y2 then
				outside = outside + 1
			end
			for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}) do
				local k = (c[2] + d[2]) * 65536 + c[1] + d[1]
				if walk[k] and not blocked[k] and not seen[k] then
					seen[k] = true
					stack[#stack + 1] = {c[1] + d[1], c[2] + d[2]}
				end
			end
		end
		ok(#a.gate >= 3 and outside == 0, id .. ": the gate (" .. #a.gate .. " tiles) seals the boss room")
	end
	-- the deep dungeons 6-9: registered with their box, boss and the clear hook
	for _, id in ipairs({"cellars", "cloister", "priory", "marrow", "crucible", "sanctum", "throne", "gaol", "barrow", "masquerade"}) do
		local a = AG.areas[id]
		local dd = a.def.dungeon
		local dg = DUNGEON_SYSTEM.Dungeons[dd.id]
		ok(dg and dg.Level == dd.level and dg.DungeonTime == dd.time and dg.AmountParty == 1, id .. ": a base dungeon")
		eq(dg.ToPos.z, a.def.origin.z + a.def.floors - 1, id .. ": its box holds every floor")
		local f, t2 = dg.FromPos, dg.ToPos
		local function inside(q)
			return q.x >= f.x and q.x <= t2.x and q.y >= f.y and q.y <= t2.y and q.z >= f.z and q.z <= t2.z
		end
		local out = 0
		for _, s in ipairs(a.model.spawns) do
			out = out + (inside(s) and 0 or 1)
		end
		ok(out == 0 and inside(dg.DungeonPos) and inside(a.model.boss), id .. ": entry, boss and spawns in its box")
		local x = Chaos.dungeons.extra[dd.id]
		ok(x and x.populate and x.onClear and x.bossName == a.def.boss.name:lower() and x.title == dd.title,
			id .. ": the dungeon hook, the boss by its name and the clear hook")
	end
	-- the boss chest: gold to the bank by the difficulty's gold bonus, gear from the boss's loot table at the boss
	-- level's item level + the difficulty's, the rarity floor of the difficulty; the achievement counters
	do
		local DD = dofile("data/scripts/chaos/dungeons_difficulty.lua")
	-- pack combat (pace.lua): the trash at the pace curve's health, the walk per pack
	dofile("data/scripts/chaos/pace_core.lua")
	local pc = dofile("data/scripts/chaos/pace_config.lua")
		local gear = {[3983] = true, [2495] = true}
		ChaosLoot = {isGearId = function(id) return gear[id] == true end, itemFindMult = function() return 1 end,
			upgradeRarity = function(tier, current) return current end,
			rollCurrency = function(tier) return {{id = 29856, count = 1}} end}
		ChaosItemMods = {config = {itemLevel = {max = 150}}, sourceLevel = function(src) return 128 + (src.tier == "boss" and 10 or 0) end}
		local made = {}
		ChaosCrafting = {createItem = function(id, rarity, level)
			made[#made + 1] = {id = id, rarity = rarity, level = level}
			return {id = id}
		end}
		ChaosLootConfig = {gear = {names = {"Common", "Uncommon", "Rare", "Epic", "Legendary", "Exotic", "Mythic", "Chaos"}}}
		function MonsterType(name)
			return {getLoot = function()
				return {{itemId = 2160, chance = 100000}, {itemId = 3983, chance = 4440}, {itemId = 2495, chance = 4440}}
			end}
		end
		Chaos.giveItem = function(_, _, count) return count end
		local stats = {}
		ChaosAchievements = {progress = function(_, k, n) stats[k] = (stats[k] or 0) + n end,
			set = function(_, k, v) stats[k] = math.max(stats[k] or 0, v) end}
		RETURNVALUE_NOERROR = 0
		local bank, msgs = 0, {}
		local player = {getBankBalance = function() return bank end, setBankBalance = function(_, v) bank = v end,
			addItemEx = function() return 0 end, getInbox = function() return nil end,
			sendTextMessage = function(_, _, text) msgs[#msgs + 1] = text end}
		local th = AG.areas.throne
		local x = Chaos.dungeons.extra[th.def.dungeon.id]
		x.onClear(player, {difficulty = 1})
		eq(bank, th.def.dungeon.chest.gold, "difficulty 1: the chest's gold")
		eq(#made, 1, "difficulty 1: one piece")
		ok(gear[made[1].id] and made[1].rarity == 3 and made[1].level == 138, "a Rare piece of the boss's gear at its item level")
		ok(msgs[1] and msgs[1]:find("Boss chest of The Pyre Throne", 1, true) ~= nil, "the chest message")
		made = {}
		x.onClear(player, {difficulty = 6})
		eq(bank, th.def.dungeon.chest.gold + DD.chest(th.def.dungeon.chest, 6).gold, "difficulty 6: x5 gold")
		eq(#made, 3, "difficulty 6: three pieces")
		ok(made[1].rarity == 5 and made[1].level == 143, "difficulty 6: Legendary rarity, item level + 5")
		eq(stats.dungeon_throne, 2, "two clears counted")
		ok(x.chest == th.def.dungeon.chest and (x.bossShown == nil or x.bossShown:lower() == x.bossName), "the window reads the same chest and boss")
		-- a leveling dungeon's chest goes by the level at the entry (O1182)
		do
			local c = AG.areas.cellars.def.dungeon
			local clear = Chaos.dungeons.extra[c.id].onClear
			eq(Chaos.dungeons.extra[c.id].chestUpTo, c.chest.upTo, "the limit is there for the entry and the window")
			local level, was = c.chest.upTo + 5, bank
			player.getLevel = function() return level end
			clear(player, {difficulty = 1, level = c.chest.upTo})
			ok(bank > was, "in at the limit, out above it: the chest opens")
			was = bank
			clear(player, {difficulty = 1, level = c.chest.upTo + 1})
			eq(bank, was, "in above the limit: closed")
			clear(player, {difficulty = 1})
			eq(bank, was, "no entry level known: the level now")
		end
		eq(stats.dungeon_throne_top, 6, "the best difficulty")
		eq(stats.dungeon_throne_d6, 1, "won on difficulty 6")
		eq(Chaos.dungeons.extra[AG.areas.vault.def.dungeon.id].onClear, nil, "the Vault has no chest (unchanged)")
	end
end

print(string.format("areagen: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
