-- Run from the server/ folder: luajit tests/areagen_waterfall_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- Waterfalls (O943, server/README.md "Waterfalls (O943)"): areagen_config.lua `waterfalls` against the ids of client pair
-- 116 (data/lib/chaos_library_waterfalls_ids.lua, the swamp's pool in data/lib/chaos_library_nature_ids.lua): every id a
-- piece of its own set, the falls block, lips and foam are flat, a pool walks as its set says; A.waterfallsOn hands the
-- table out from pair 116 only; A.waterfallSet by biome; A.waterfallStack for every set, heading and height: the falls one
-- a floor on the same tile, so drawn one tile up and left a floor, the lips on the top floor over the top fall's picture,
-- the foam and the two pool rows out from the face, the stream behind the lips; refusals; the same list twice. The area
-- planner mirrors the stack (server/tools/area_plan_waterfall_test.py holds the two equal).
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
local WI = dofile("data/lib/chaos_library_waterfalls_ids.lua")
local NI = dofile("data/lib/chaos_library_nature_ids.lua")
local W = cfg.waterfalls

-- ------------------------------------------------------------------------------------------------ the table
ok(W ~= nil, "cfg.waterfalls")
eq(W.pair, 116, "the waterfall sets ride with pair 116")
eq(W.pair, WI.PAIR, "the pair of the ids file")
eq(W.heights[1], 1, "lowest height")
eq(W.heights[2], 4, "highest height")
local byId = {}
for key, it in pairs(WI.items) do
	byId[it.id] = {key = key, item = it}
end
local nat = {}
for key, it in pairs(NI.items or NI) do
	if type(it) == "table" and it.id then
		nat[it.id] = {key = key, item = it}
	end
end
local names = {}
for name in pairs(W.sets) do
	names[#names + 1] = name
end
table.sort(names)
eq(table.concat(names, " "), "classic curtain glacial jade night nightglow swamp", "the sets")
ok(W.sets[W.default] ~= nil, "the default set exists")
for biome, set in pairs(W.biomes) do
	ok(W.sets[set] ~= nil, "biome " .. biome .. " names a set")
end
local used = {}
for _, name in ipairs(names) do
	local S = W.sets[name]
	local fam = "wf_" .. name
	local pool = byId[S.pool]
	if pool then
		eq(pool.item.group, "ground", name .. ": the pool is a ground")
		eq(pool.item.walk ~= false, S.poolWalk, name .. ": the pool walks as poolWalk says")
		used[S.pool] = true
	else
		local n = nat[S.pool]
		ok(n ~= nil and name == "swamp", name .. ": the pool " .. S.pool .. " is a waterfall ground or the swamp's green water")
		if n then
			eq(S.poolWalk, false, "swamp: the green water blocks")
		end
	end
	local heads = 0
	for _, h in ipairs({"s", "e"}) do
		local H = S[h]
		if H then
			heads = heads + 1
			local function piece(id, what, walk)
				local b = byId[id]
				ok(b ~= nil, name .. " " .. h .. ": " .. what .. " " .. tostring(id) .. " is a waterfall id")
				if b then
					used[id] = true
					ok(b.item.family == fam or (name == "glacial" and b.item.family == "wf_glacial") or
						(name == "night" and b.item.family == "wf_night"), name .. " " .. h .. ": " .. what .. " of its own set")
					eq(b.item.walk ~= false, walk, name .. " " .. h .. ": " .. what .. " walkable")
				end
				return b
			end
			ok(H.width == 2 or H.width == 3, name .. " " .. h .. ": width")
			ok((H.fall ~= nil) ~= (H.falls ~= nil), name .. " " .. h .. ": fall or falls")
			if H.fall then
				local b = piece(H.fall, "fall", false)
				if b then
					eq(h == "s" and b.item.w or b.item.h, H.width, name .. " " .. h .. ": the fall spans the width")
				end
			else
				eq(#H.falls, H.width, name .. " " .. h .. ": a fall per tile")
				for i = 1, #H.falls do
					piece(H.falls[i], "fall " .. i, false)
				end
			end
			ok(#H.lips == 0 or #H.lips == H.width, name .. " " .. h .. ": no lip or one a tile")
			for i = 1, #H.lips do
				piece(H.lips[i], "lip " .. i, true)
			end
			ok((H.foam ~= nil) ~= (H.foams ~= nil), name .. " " .. h .. ": foam or foams")
			if H.foam then
				local b = piece(H.foam, "foam", true)
				if b then
					eq(b.item.w .. "x" .. b.item.h, "2x2", name .. " " .. h .. ": the foam spans two rows")
				end
			else
				eq(#H.foams, H.width, name .. " " .. h .. ": a foam per tile")
				for i = 1, #H.foams do
					piece(H.foams[i], "foam " .. i, true)
				end
			end
		end
	end
	ok(heads >= 1, name .. ": a heading at least")
end
ok(W.sets.curtain.e == nil, "the curtain is front-on: south only")
local nused = 0
for _ in pairs(used) do
	nused = nused + 1
end
ok(nused >= 35, "the sets use " .. nused .. " of the waterfall ids")

-- ------------------------------------------------------------------------------------------------ the gate
ok(A.waterfallsOn(cfg, nil) == nil, "no opts: none")
ok(A.waterfallsOn(cfg, {}) == nil, "no client pair: none")
ok(A.waterfallsOn(cfg, {clientPair = 115}) == nil, "pair 115: none")
ok(A.waterfallsOn(cfg, {clientPair = 116}) == W, "pair 116: the table")
ok(A.waterfallsOn(cfg, {clientPair = 120}) == W, "a later pair: the table")
ok(A.waterfallsOn({}, {clientPair = 116}) == nil, "a cfg without waterfalls: none")

-- ------------------------------------------------------------------------------------------------ the set
eq(A.waterfallSet(W, "forest"), "classic", "forest: classic")
eq(A.waterfallSet(W, "ice"), "glacial", "ice: glacial")
eq(A.waterfallSet(W, "swamp"), "swamp", "swamp: swamp green")
eq(A.waterfallSet(W, "swamp_bog"), "jade", "swamp bog: jade")
eq(A.waterfallSet(W, "cave"), "nightglow", "cave: night glow")
eq(A.waterfallSet(W, "sky_isle"), "nightglow", "sky: night glow")
eq(A.waterfallSet(W, nil), "classic", "no biome: the default")
eq(A.waterfallSet(W, "ice", "curtain"), "curtain", "the plan's set first")
eq(A.waterfallSet(W, "ice", "nowhere"), "glacial", "an unknown set: the biome's")

-- ------------------------------------------------------------------------------------------------ the stack
local function screenCol(e, h, z)    -- the column along the width the tile is drawn in on floor z's screen
	local a = h == "s" and e.x or e.y
	return a - (z - e.z)
end
for _, name in ipairs(names) do
	local S = W.sets[name]
	for _, h in ipairs({"s", "e"}) do
		local H = S[h]
		for height = 1, 4 do
			local x, y, z = 1000, 2000, 9
			if H then
				local L = A.waterfallStack(W, name, h, x, y, z, height, true)
				local lab = string.format("%s %s height %d", name, h, height)
				ok(L ~= nil, lab .. ": a stack")
				local parts = {pool = {}, source = {}, fall = {}, lip = {}, foam = {}}
				local order = {}
				for _, e in ipairs(L or {}) do
					parts[e.part][#parts[e.part] + 1] = e
					if order[#order] ~= e.part then
						order[#order + 1] = e.part
					end
				end
				eq(table.concat(order, " "), (#H.lips > 0) and "pool source fall lip foam" or "pool source fall foam", lab .. ": order")
				local w = H.width
				eq(#parts.pool, 2 * w, lab .. ": two pool rows")
				eq(#parts.source, w, lab .. ": the stream")
				eq(#parts.fall, H.fall and height or height * w, lab .. ": a fall a floor")
				eq(#parts.lip, #H.lips, lab .. ": the lips")
				eq(#parts.foam, H.foam and 1 or w, lab .. ": the foam")
				local out = function(e)      -- tiles out from the face
					return h == "s" and (e.y - y) or (e.x - x)
				end
				local along = function(e)
					return h == "s" and e.x or e.y
				end
				for _, e in ipairs(parts.pool) do
					ok(e.z == z and (out(e) == 1 or out(e) == 2) and along(e) > (h == "s" and x or y) - w and along(e) <= (h == "s" and x or y)
						and e.id == S.pool, lab .. ": a pool tile out from the face")
				end
				for _, e in ipairs(parts.source) do
					ok(e.z == z - height and out(e) == -1 and e.id == S.pool, lab .. ": the stream behind the lip")
				end
				local floors = {}
				for _, e in ipairs(parts.fall) do
					ok(out(e) == 0 and e.z <= z and e.z > z - height, lab .. ": a fall on the face of a floor")
					floors[e.z] = (floors[e.z] or 0) + 1
					-- drawn one tile up and left a floor: the fall of floor z - k covers the columns of the bottom one less k
					local c = screenCol(e, h, z)
					ok(c <= (h == "s" and x or y) - (z - e.z) and c > (h == "s" and x or y) - w - (z - e.z), lab .. ": the fall's offset")
				end
				for k = 0, height - 1 do
					eq(floors[z - k], H.fall and 1 or w, lab .. ": the falls of floor " .. (z - k))
				end
				-- the lips cover the columns of the top fall's picture, one row above it on the screen
				local topCols = {}
				local a0 = h == "s" and x or y
				for i = 1, w do
					topCols[a0 - w + i - (height - 1)] = true
				end
				for _, e in ipairs(parts.lip) do
					ok(e.z == z - height and out(e) == 0, lab .. ": a lip on the top floor over the face")
					ok(topCols[screenCol(e, h, z)], lab .. ": the lip over the top fall's picture")
					topCols[screenCol(e, h, z)] = nil
				end
				if #H.lips > 0 then
					ok(next(topCols) == nil, lab .. ": a lip over every column of the fall")
				end
				for _, e in ipairs(parts.foam) do
					ok(e.z == z and out(e) == (H.foam and 2 or 1), lab .. ": the foam at the foot")
				end
				local L2 = A.waterfallStack(W, name, h, x, y, z, height, true)
				local same = #L2 == #L
				for i = 1, #L do
					local a, b = L[i], L2[i]
					same = same and a.x == b.x and a.y == b.y and a.z == b.z and a.id == b.id and a.part == b.part
				end
				ok(same, lab .. ": the same list twice")
				local L3 = A.waterfallStack(W, name, h, x, y, z, height, false)
				eq(#L3, #L - w, lab .. ": no stream without withSource")
			else
				local L, why = A.waterfallStack(W, name, h, x, y, z, height)
				ok(L == nil and why:find("no heading"), name .. " " .. h .. ": refused")
			end
		end
	end
end
local L, why = A.waterfallStack(W, "classic", "s", 1, 1, 7, 0)
ok(L == nil and why:find("height"), "height 0 refused")
L, why = A.waterfallStack(W, "classic", "s", 1, 1, 7, 5)
ok(L == nil and why:find("height"), "height 5 refused")
L, why = A.waterfallStack(W, "nowhere", "s", 1, 1, 7, 1)
ok(L == nil and why:find("no waterfall set"), "an unknown set refused")
L, why = A.waterfallStack(W, "classic", "n", 1, 1, 7, 1)
ok(L == nil and why:find("no heading"), "an unknown heading refused")
-- the worked example of the README: classic south, face 10,20,8, two floors
L = A.waterfallStack(W, "classic", "s", 10, 20, 8, 2, true)
local got = {}
for _, e in ipairs(L) do
	got[#got + 1] = string.format("%s %d,%d,%d", e.part, e.x, e.y, e.z)
end
eq(table.concat(got, "; "), "pool 9,21,8; pool 10,21,8; pool 9,22,8; pool 10,22,8; source 10,19,6; source 11,19,6; " ..
	"fall 10,20,8; fall 10,20,7; lip 10,20,6; lip 11,20,6; foam 10,22,8", "the worked example")

print(string.format("areagen_waterfall_test: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
