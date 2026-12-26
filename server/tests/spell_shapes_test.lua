-- Run from server/: luajit tests/spell_shapes_test.lua (CI runs luajit and lua5.3)
-- The shared shapes of the new spells (O982 lot 0, data/scripts/chaos/spell_shapes_core.lua): the tiles and times of each shape, the
-- chain order, the dash and the leap, the validation; then the cast of every shape through data/spells/chaos/_attackkit.lua
-- (A.castShape) on a fake engine: who is hit, by how much, when, the warning before the blast, the caster moved by a dash.
local checks = 0
local function ok(c, m)
	checks = checks + 1
	if not c then error(m or "check failed", 2) end
end
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

local realDofile = dofile
dofile("data/scripts/chaos/spell_shapes_core.lua")
local S = ChaosSpellShapes

local function has(tiles, x, y)
	for _, t in ipairs(tiles) do
		if t[1] == x and t[2] == y then return true end
	end
	return false
end

-- ------------------------------------------------------------------------------------------------ the pure rules
eq(#S.disc(0, 0, 1), 9, "radius 1 is the 3x3 square")
eq(#S.disc(0, 0, 2), 21, "radius 2 cuts the corners")
eq(#S.ring(0, 0, 2), 16, "the ring at distance 2")
eq(#S.ring(5, 5, 0), 1, "ring 0 is the centre")
local plus = S.cross(10, 10, 2, false)
eq(#plus, 9, "a + of arm 2: the centre and 8")
ok(has(plus, 10, 8) and has(plus, 12, 10) and not has(plus, 11, 11), "a + holds the straight tiles only")
local x = S.cross(10, 10, 1, true)
ok(#x == 5 and has(x, 11, 11) and has(x, 9, 9) and not has(x, 10, 11), "an X holds the diagonals")

-- the rain: a tile falls once while the disc has fresh tiles; rng picks
local seq = {1, 3, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1}
local i = 0
local rain = S.rain(0, 0, 1, 12, function(n) i = i + 1; return math.min(seq[i], n) end)
eq(#rain, 12, "twelve drops")
local seen = {}
for k = 1, 9 do
	local key = rain[k][1] .. ":" .. rain[k][2]
	ok(not seen[key], "the first nine drops hit nine tiles: " .. key)
	seen[key] = true
end

-- the dash and the leap: a wall on the third tile
local wall = function(x2, y2) return x2 == 0 and y2 == 3 end
local path, land = S.dash(0, 0, 2, 5, false, wall)
ok(land[1] == 0 and land[2] == 2 and #path == 3 and path[3][2] == 3, "a dash stops before the blocked tile and hits it")
path, land = S.dash(0, 0, 2, 5, true, wall)
ok(land[1] == 0 and land[2] == 5 and #path == 5, "a leap goes over it")
path, land = S.dash(0, 0, 2, 3, false, function() return true end)
ok(land == nil and #path == 1 and path[1][2] == 1, "a dash with no free tile does not move and hits the tile it runs into")
path, land = S.dash(0, 0, 2, 3, false, function() return true end, 0, function() return true end)
ok(land == nil and #path == 0, "a dash stopped on its first tile (a wall) passes and hits nothing")
path = S.dash(0, 0, 2, 2, false, function() return false end, 1)
eq(#path, 6, "a wide dash hits the tiles beside its path")

-- the bending beam: from the caster toward a target off its straight line
local bend = S.bend({x = 0, y = 0}, {x = 3, y = 5}, 6)
eq(#bend, 6, "a beam of six tiles")
ok(has(bend, 3, 5), "it reaches the target tile")
local straight = S.bend({x = 0, y = 0}, {x = 0, y = 2}, 4)
ok(has(straight, 0, 4) and not has(straight, 1, 1), "past the target it keeps its heading")

-- the chain: nearest first, ties by id, no target twice, each jump x falloff
local list = {{id = 2, x = 2, y = 0, z = 7}, {id = 3, x = 4, y = 0, z = 7}, {id = 4, x = 2, y = 1, z = 7}, {id = 9, x = 30, y = 0, z = 7},
	{id = 5, x = 1, y = 0, z = 8}}
local order = S.chainOrder({id = 1, x = 0, y = 0, z = 7}, list, 4, 2, 0.8)
eq(#order, 4, "three jumps reach: the far one and the other floor are out")
eq(order[2][1], 2, "first jump: the nearest, lower id on a tie")
eq(order[3][1], 4, "then the next nearest of the last hit")
ok(math.abs(order[4][2] - 0.512) < 1e-9, "each jump x falloff more")

-- timelines
local zone = S.timeline({shape = "zone", radius = 1, pulses = 4, pulseMs = 1000}, {origin = {x = 0, y = 0, z = 7}, target = {x = 5, y = 5, z = 7}})
ok(#zone == 4 and zone[1].atMs == 0 and zone[4].atMs == 3000 and has(zone[1].tiles, 5, 5), "a zone pulses on its target")
local self = S.timeline({shape = "zone", at = "self", radius = 1, pulses = 2, pulseMs = 500}, {origin = {x = 0, y = 0, z = 7}, target = {x = 5, y = 5, z = 7}})
ok(has(self[1].tiles, 0, 0) and not has(self[1].tiles, 5, 5), "at = self: round the caster")
local blast = S.timeline({shape = "delayed", radius = 1, delayMs = 1500, warnFx = "w"}, {origin = {x = 0, y = 0, z = 7}, target = {x = 3, y = 3, z = 7}})
ok(blast[1].warn and blast[1].atMs == 0 and not blast[2].warn and blast[2].atMs == 1500 and blast[2].mult == 1, "a warning, then the blast")
local ph = S.timeline({shape = "phased", phases = {{atMs = 0, ring = 1, mult = 1}, {atMs = 500, ring = 2, mult = 1}, {atMs = 1000, radius = 1, mult = 2}}},
	{origin = {x = 0, y = 0, z = 7}, target = {x = 0, y = 0, z = 7}})
ok(#ph == 3 and not has(ph[1].tiles, 0, 0) and has(ph[3].tiles, 0, 0) and ph[3].mult == 2, "phased: rings, then the heavy disc")
eq(S.hitsOnCentre({shape = "zone", pulses = 6}), 6, "a zone's centre takes every pulse")
eq(S.hitsOnCentre({shape = "phased", phases = {{ring = 1}, {ring = 0, mult = 1.5}, {radius = 1, mult = 2}}}), 3.5, "phased: the centre phases")

-- validation
ok(#S.validate({shape = "zone", radius = 2, pulses = 6, pulseMs = 1000}, "z") == 0, "a sound zone")
ok(#S.validate({shape = "zone", radius = 2, pulses = 13, pulseMs = 1000}, "z") > 0, "13 pulses refused")
ok(#S.validate({shape = "delayed", radius = 2, delayMs = 1000}, "d") > 0, "a delayed blast without warnFx refused")
ok(#S.validate({shape = "phased", phases = {{atMs = 0, ring = 1}, {atMs = 0, ring = 2}}}, "p") > 0, "phase times must rise")
ok(#S.validate({shape = "rain", radius = 3, drops = 20, dropMs = 1000}, "r") > 0, "a rain of 19 s is past MAX_MS")
ok(#S.validate({shape = "spiral"}, "s") == 1, "an unknown shape")

-- O1079: an area drawn tile by tile
local arrow = {".#.", "###", ".o."}
local got = S.drawn(arrow)
ok(#got == 4 and has(got, 0, -2) and has(got, -1, -1) and has(got, 1, -1) and not has(got, 0, 0), "a drawn arrow: the tiles north of its centre")
eq(#S.drawn({"#O#"}), 3, "a big O is hit too")
for _, bad in ipairs({{}, {"##"}, {"o.o"}, {"#o", "#"}, {"#x", ".o"}, {("#"):rep(8) .. "o"}, "o"}) do ok(S.drawn(bad) == nil, "a frame refused") end
local drawnSpec = {shape = "drawn", turn = true, at = "self", frames = {{atMs = 0, rows = {"#", "o"}, warn = true}, {atMs = 400, rows = {"#.", "#.", "o#"}, mult = 0.5}}}
for dir, want in pairs({[0] = {0, -2}, [1] = {2, 0}, [2] = {0, 2}, [3] = {-2, 0}, [7] = {0, -2}, [5] = {0, 2}}) do
	local st = S.timeline(drawnSpec, {origin = {x = 50, y = 60, z = 7}, dir = dir})
	ok(#st == 2 and st[1].warn and st[1].mult == 0 and st[2].mult == 0.5 and #st[2].tiles == 3 and has(st[2].tiles, 50 + want[1], 60 + want[2]), "a drawn area turned to " .. dir)
end
eq(S.hitsOnCentre({shape = "drawn", frames = {{atMs = 0, rows = {"O"}, mult = 2}, {atMs = 1, rows = {"o#"}}, {atMs = 2, rows = {"O"}, warn = true}}}), 2, "only the frames that hit the centre count")
ok(#S.validate(drawnSpec, "w") == 1, "a warning frame needs warnFx")
drawnSpec.warnFx = "test_warn"
eq(#S.validate(drawnSpec, "w"), 0, "a sound drawn area")
ok(#S.validate({shape = "drawn", frames = {{atMs = 5, rows = {"O"}}, {atMs = 5, rows = {"O"}}}}, "w") == 1, "frame times rise")
ok(#S.validate({shape = "drawn", frames = {{atMs = 7000, rows = {"O"}}}}, "w") == 1, "a frame past MAX_MS")
ok(#S.validate({shape = "drawn", warnFx = "x", frames = {{atMs = 0, rows = {"O"}, warn = true}}}, "w") == 1, "only warnings hit nobody")

-- ------------------------------------------------------------------------------------------------ the cast on a fake engine
local world, calls, events, cancels, nextId = {}, {}, {}, {}, 100
function Position(px, py, pz)
	if type(px) == "table" then return {x = px.x, y = px.y, z = px.z} end
	return {x = px, y = py, z = pz}
end
function Creature(id) return world[id] end
function addEvent(fn, ms, ...)
	events[#events + 1] = {fn = fn, ms = ms, args = {...}}
end
local function creature(cx, cy, props)
	nextId = nextId + 1
	local c = {id = nextId, pos = {x = cx, y = cy, z = 7}, health = 1000, monster = true}
	for k, v in pairs(props or {}) do c[k] = v end
	function c:getId() return self.id end
	function c:getPosition() return Position(self.pos) end
	function c:getHealth() return self.health end
	function c:getMaxHealth() return 1000 end
	function c:isPlayer() return self.player == true end
	function c:getPlayer() return self.player and self or nil end
	world[c.id] = c
	return c
end
local function player()
	local p = creature(100, 100, {player = true, monster = false, level = 300, ml = 80})
	function p:getLevel() return self.level end
	function p:getMagicLevel() return self.ml end
	function p:getEffectiveSkillLevel() return 100 end
	function p:getDirection() return 2 end
	function p:teleportTo(pos) self.pos = {x = pos.x, y = pos.y, z = pos.z} end
	return p
end
ChaosSpell = {
	weaponShare = function() return 1 end,
	casterShare = function() return 1 end,
	cancel = function(pl, msg) cancels[#cancels + 1] = msg or "cancel"; return false end,
	noRoom = function(pl) cancels[#cancels + 1] = "noRoom"; return false end,
	targetOf = function(v) return v and v.target end,
	canAttack = function(c, t) return t ~= c and t.health > 0 end,
	isEnemy = function(c, t) return t ~= c and t.monster == true end,
	spectators = function(pos, r)
		local out = {}
		for _, c in pairs(world) do
			if math.abs(c.pos.x - pos.x) <= r and math.abs(c.pos.y - pos.y) <= r then out[#out + 1] = c end
		end
		table.sort(out, function(a, b) return a.id < b.id end)
		return out
	end,
	isFreeTile = function(pos)
		if pos.x == 100 and pos.y == 104 then return false end -- a wall
		for _, c in pairs(world) do
			if c.pos.x == pos.x and c.pos.y == pos.y then return false end
		end
		return true
	end,
	fx = function(pos, name) calls[#calls + 1] = {kind = "fx", name = name, pos = pos} end,
	vfx = function(pos, name) calls[#calls + 1] = {kind = "vfx", name = name}; return true end,
	vfxDir = function() return false end,
	plainHit = function(pos, effect) return effect end,
	vshoot = function(a, b, name) calls[#calls + 1] = {kind = "shot", name = name} end,
	pshoot = function() end,
	meleeSkillLevel = function() return 100 end,
	meleeAttack = function() return 50 end,
	distanceAttack = function() return 50 end,
}
function doTargetCombat(caster, target, ctype, lo, hi, effect, origin)
	calls[#calls + 1] = {kind = "hit", target = target, lo = -lo, hi = -hi}
	return true
end
dofile = function(path)
	if path:find("^data/spells/scripts/chaos/") then return end
	return realDofile(path)
end
realDofile("data/spells/chaos/_attackkit.lua")
local A = AttackKit
local N = ChaosNewSpells
local function spec(shape, extra)
	local s = {name = "Test " .. shape, shape = shape, school = "spell", power = "magic", ctype = "fire", range = 6, pMin = 0, pMax = 0,
		mMin = 1, mMax = 1, bMin = 10, bMax = 10, fx = "test_fx", warnFx = "test_warn"}
	for k, v in pairs(extra or {}) do s[k] = v end
	return s
end
-- the synthetic ids reuse ids of the real lines (their configs may be loaded): clear the registry first
N.spells, N.byId = {}, {}
N.register({
	t_chain = spec("chain", {id = 256, jumps = 3, jumpRadius = 2, falloff = 0.5, shot = "test_shot"}),
	t_zone = spec("zone", {id = 257, radius = 1, pulses = 3, pulseMs = 1000}),
	t_delayed = spec("delayed", {id = 258, radius = 1, delayMs = 1500}),
	t_cross = spec("cross", {id = 259, arm = 2, diagonal = false, at = "self"}),
	t_rain = spec("rain", {id = 260, radius = 1, drops = 4, dropMs = 250}),
	t_dash = spec("dash", {id = 265, length = 5, leap = false}),
	t_leap = spec("dash", {id = 266, length = 5, leap = true}),
	t_rush = spec("dash", {id = 270, length = 3, leap = true}),
	t_bend = spec("bend", {id = 267, length = 6}),
	t_drawn = spec("drawn", {id = 269, at = "self", turn = true, fofx = "own_ring", frames = {{atMs = 0, rows = {"#", "o"}, warn = true}, {atMs = 600, rows = {"#", "#", "o"}, mult = 2}}}),
	t_phased = spec("phased", {id = 268, phases = {{atMs = 0, ring = 1, mult = 1}, {atMs = 500, radius = 1, mult = 2}}}),
})
eq(#N.validate(), 0, "the synthetic registry is sound")
local function hits()
	local out = {}
	for _, c in ipairs(calls) do if c.kind == "hit" then out[#out + 1] = c end end
	return out
end
local function reset()
	world, calls, events, cancels, nextId = {}, {}, {}, {}, 100
end
local function run()
	table.sort(events, function(a, b) return a.ms < b.ms end)
	local list = events
	events = {}
	local up = unpack or table.unpack
	for _, e in ipairs(list) do e.fn(up(e.args)) end
end
local base = 300 / 5 + 80 + 10 -- level / 5 + ML x 1 + 10

-- chain
reset()
local p = player()
local t1, t2, t3, far = creature(103, 100), creature(105, 100), creature(105, 102), creature(120, 100)
ok(A.cast("t_chain", p, {target = t1}), "the chain casts")
local h = hits()
eq(#h, 3, "three links: the far monster is out of reach")
ok(h[1].target == t1 and h[1].lo == base and h[2].target == t2 and h[2].lo == base * 0.5 and h[3].target == t3, "nearest first, halved each jump")

-- Colossus Rebound uses one shield for every leg, deals damage on arrival and returns without a fifth hit.
do
	local spells, byId, fx = N.spells, N.byId, ChaosNewSpellFx
	N.spells, N.byId = {}, {}
	realDofile("data/scripts/chaos/new_spells_warrior_config.lua")
	local shield = N.spells.colossus_rebound
	local flights = {}
	ChaosNewSpellFx = {
		shoot = function(a, b, name)
			eq(name, "nsf_warrior_shield", "same shield")
			flights[#flights + 1] = {a, b}
			return true
		end,
		at = function() return true end,
	}
	local function same(a, b)
		return a.x == b.x and a.y == b.y and a.z == b.z
	end
	for _, axis in ipairs({{1, -1}, {-1, -1}, {-1, 1}, {1, 1}}) do
		reset()
		flights = {}
		local hero, dx, dy = player(), axis[1], axis[2]
		local targets = {creature(100+2*dx, 100+2*dy), creature(100+4*dx, 100),
			creature(100+2*dx, 100-2*dy), creature(100-dx, 100-3*dy)}
		local lo, hi = A.values(hero, shield)
		ok(A.cast("colossus_rebound", hero, {target = targets[1]}), "cast")
		eq(#hits(), 0, "no damage on launch")
		local from = hero:getPosition()
		for i, victim in ipairs(targets) do
			eq(#flights, i, "one shield in flight")
			ok(same(flights[i][1], from) and same(flights[i][2], victim:getPosition()), "continuous path")
			eq(#events, 1, "one pending arrival")
			eq(events[1].ms, i == 4 and 267 or 253, "client flight time")
			if i == 4 then hero.pos.x = 101 end
			run()
			local damage = hits()
			eq(#damage, i, "one new hit")
			eq(damage[i].target, victim, "correct target")
			eq(damage[i].lo, math.floor(lo * 0.85 ^ (i-1)), "minimum")
			eq(damage[i].hi, math.floor(hi * 0.85 ^ (i-1)), "maximum")
			from = victim:getPosition()
		end
		eq(#events, 0, "no damage on return")
		eq(#flights, 5, "one return")
		ok(same(flights[5][1], from) and same(flights[5][2], hero:getPosition()), "back to current position")
	end
	for _, mode in ipairs({"solo", "gone", "dead", "floor", "logout", "away"}) do
		reset()
		flights = {}
		local hero, first = player(), creature(102, 100)
		local other = mode ~= "solo" and creature(104, 100)
		ok(A.cast("colossus_rebound", hero, {target = first}), mode)
		if mode == "gone" then world[other.id] = nil end
		if mode == "dead" then other.health = 0 end
		if mode == "floor" then other.pos.z = 8 end
		if mode == "logout" then world[hero.id] = nil end
		if mode == "away" then other.pos.x = 125 end
		run()
		eq(#events, 0, mode)
		eq(#hits(), mode == "logout" and 0 or 1, mode)
		if mode == "logout" then
			eq(#flights, 1, mode)
		else
			ok(#flights == 2 and same(flights[2][2], hero:getPosition()), mode)
		end
	end
	-- The other travelling chains end at the third victim, without a return.
	local oldNecro = ChaosNecro
	ChaosNecro = {
		values = function() return 100, 200 end,
		damage = function(pl, victim, kind, lo, hi)
			doTargetCombat(pl, victim, kind, -math.floor(lo), -math.floor(hi))
			return 1
		end,
	}
	for _, class in ipairs({"ranger", "mystic", "necromancer"}) do
		realDofile("data/scripts/chaos/new_spells_" .. class .. "_config.lua")
	end
	for _, key in ipairs({"dawn_ricochet", "ember_darts", "bone_chain"}) do
		local cfg = N.spells[key]
		ChaosNewSpellFx.shoot = function(a, b, name)
			eq(name, cfg.nsshot, key)
			flights[#flights + 1] = {a, b}
			return true
		end
		for _, axis in ipairs({{1,-1}, {-1,-1}, {-1,1}, {1,1}}) do
			reset()
			flights = {}
			local hero, dx, dy = player(), axis[1], axis[2]
			local targets = {creature(100+2*dx, 100+2*dy), creature(100+4*dx, 100), creature(100+2*dx, 100-2*dy)}
			local lo, hi = A.values(hero, cfg)
			ok(A.cast(key, hero, {target = targets[1]}), key)
			eq(#hits(), 0)
			local from = hero:getPosition()
			for i, victim in ipairs(targets) do
				eq(#flights, i)
				ok(same(flights[i][1], from) and same(flights[i][2], victim:getPosition()), key)
				eq(#events, 1)
				eq(events[1].ms, 253)
				run()
				local damage = hits()
				eq(#damage, i)
				eq(damage[i].target, victim)
				eq(damage[i].lo, math.floor(lo * cfg.falloff ^ (i-1)))
				eq(damage[i].hi, math.floor(hi * cfg.falloff ^ (i-1)))
				from = victim:getPosition()
			end
			eq(#events, 0)
			eq(#flights, 3)
		end
	end
	ChaosNecro = oldNecro
	N.spells, N.byId, ChaosNewSpellFx = spells, byId, fx
end

-- a zone pulses: the first at once, then by addEvent; a monster that walks in is hit, one that leaves is not
reset()
p = player()
t1 = creature(104, 100)
local t4 = creature(104, 101)
ok(A.cast("t_zone", p, {target = t1}), "the zone casts")
eq(#hits(), 2, "the first pulse at once on both")
eq(#events, 2, "two pulses wait")
t4.pos = {x = 110, y = 110, z = 7}
run()
eq(#hits(), 4, "t4 walked out: only t1 is hit by the last two pulses")

-- the delayed blast: a warning at once, the hit later
reset()
p = player()
t1 = creature(104, 100)
ok(A.cast("t_delayed", p, {target = t1}), "the blast casts")
eq(#hits(), 0, "nothing hit before the delay")
local warned = 0
for _, c in ipairs(calls) do if c.kind == "fx" and c.name == "test_warn" then warned = warned + 1 end end
eq(warned, 9, "the warning on the nine tiles")
run()
eq(#hits(), 1, "the blast hits after the delay")

-- a cross round the caster, no target needed
reset()
p = player()
local north, diag = creature(100, 98), creature(101, 101)
ok(A.cast("t_cross", p, {}), "a self cross casts without a target")
h = hits()
ok(#h == 1 and h[1].target == north, "the + hits the straight tile, not the diagonal")

-- a drawn area: the player faces south, so the drawing points south; the warning first, then twice the hit
reset()
p = player()
local south, behind = creature(100, 102), creature(100, 98)
ok(A.cast("t_drawn", p, {}), "a drawn area round the caster casts without a target")
eq(#hits(), 0, "its warning frame hits nobody")
local own = {}
ChaosForgeFx = {at = function(pos, key) own[#own + 1] = key .. pos.y; return true end}
run()
h = hits()
ok(#h == 1 and h[1].target == south and h[1].lo == base * 2, "the second frame hits what stands south, twice")
eq(table.concat(own, " "), "own_ring102 own_ring101", "the Forge's own effect on each tile")
ChaosForgeFx = nil

-- the dash stops before the wall at 100,104; the leap goes over it
reset()
p = player()
local mid = creature(100, 102, {})
ok(A.cast("t_dash", p, {}), "the dash casts")
ok(p.pos.y == 101, "the dash stops before the monster on its path (a blocked tile): " .. p.pos.y)
h = hits()
ok(#h == 1 and h[1].target == mid, "the charge hits the monster that stops it (Shieldwall Charge 257 hit nothing)")
reset()
p = player()
ok(A.cast("t_leap", p, {}), "the leap casts")
eq(p.pos.y, 105, "the leap lands past the wall")
reset()
p = player()
local front = creature(100, 101)
ok(A.cast("t_dash", p, {}) and #cancels == 0, "a dash into the monster in front casts (run 50880851331: refused as no room)")
eq(p.pos.y, 100, "the caster stays")
h = hits()
ok(#h == 1 and h[1].target == front, "and hits it in place")

-- a leap at a target (Backstab Rush until O1123): the target occupies the end of the leap, or the whole lane is occupied.
do
	reset()
	p = player()
	local last = creature(103, 100)
	ok(A.cast("t_rush", p, {target = last}), "leap to the last occupied tile")
	eq(p.pos.x, 102, "last free landing before the occupied end")
	ok(#hits() == 1 and hits()[1].target == last, "hit the selected target at maximum range")
	reset()
	p = player()
	for x = 101, 102 do creature(x, 100) end
	local target = creature(103, 100)
	ok(A.cast("t_rush", p, {target = target}), "occupied lane still attacks")
	eq(p.pos.x, 100, "no teleport onto a creature")
	eq(#hits(), 3, "each creature on the way hit once")
end

do
	local steps = S.timeline({shape = "dash", length = 3, leap = true}, {
		origin = {x = 100, y = 100, z = 7}, target = {x = 100, y = 103, z = 8}, dir = 2,
		blocked = function() return true end})
	eq(#steps, 0, "a target downstairs cannot extend the leap")
end

-- O1123 (a player: "remover o jump das spells, dificulta na luta contra bosses"): the real Backstab Rush hits everything on the way
-- to its target and leaves the caster where it stands
do
	local synthetic, byId = N.spells, N.byId
	N.spells, N.byId = {}, {}
	realDofile("data/scripts/chaos/new_spells_thief_config.lua")
	local rush = N.spells.backstabrush
	N.spells, N.byId = synthetic, byId
	ok(rush and rush.id == 338 and rush.shape == "bend" and rush.length == 3 and rush.range == 3, "Backstab Rush is a cut of 3 tiles, not a dash")
	reset()
	p = player()
	N.register({t_backstab = {id = 271, name = "Test cut", shape = rush.shape, length = rush.length, range = rush.range, school = "spell",
		power = "magic", ctype = "physical", pMin = 0, pMax = 0, mMin = 1, mMax = 1, bMin = 10, bMax = 10, fx = "test_fx"}})
	local mid1, boss = creature(101, 100), creature(103, 100)
	ok(A.cast("t_backstab", p, {target = boss}), "it casts at a boss 3 tiles away")
	ok(p.pos.x == 100 and p.pos.y == 100, "the caster has not moved")
	h = hits()
	ok(#h == 2 and h[1].target ~= h[2].target, "the monster on the way and the boss are hit once each")
	ok((h[1].target == boss or h[2].target == boss) and (h[1].target == mid1 or h[2].target == mid1), "both of them")
end

-- the bending beam reaches a target off the straight line
reset()
p = player()
t1 = creature(103, 105)
ok(A.cast("t_bend", p, {target = t1}), "the beam casts")
ok(#hits() == 1 and hits()[1].target == t1, "the bending beam reaches its target")

-- the phased ultimate: ring 1 now, the heavy disc later
reset()
p = player()
t1 = creature(105, 105)
local ringMob = creature(106, 105)
ok(A.cast("t_phased", p, {target = t1}), "the ultimate casts")
h = hits()
ok(#h == 1 and h[1].target == ringMob, "the first ring misses the centre")
run()
h = hits()
ok(#h == 3 and h[2].lo == base * 2, "the heavy disc doubles")

-- a dead caster stops the rest
reset()
p = player()
t1 = creature(104, 100)
A.cast("t_rain", p, {target = t1})
local before = #hits()
p.health = 0
run()
eq(#hits(), before, "a dead caster's drops do not land")

-- the pair 121 art (nsfx, nswarn): the door draws it, the old fx is not sent; below the pair the old fx
reset()
p = player()
t1 = creature(104, 100)
N.spells.t_delayed.nswarn = "nsf_test_warn"
N.spells.t_delayed.nsfx = "nsf_test_hit"
local doorSent = {}
ChaosNewSpellFx = {at = function(pos, name) doorSent[#doorSent + 1] = name; return true end, shoot = function() return true end}
ok(A.cast("t_delayed", p, {target = t1}), "the blast casts with pair 121 art")
local old = 0
for _, c in ipairs(calls) do if c.kind == "fx" then old = old + 1 end end
ok(#doorSent == 9 and doorSent[1] == "nsf_test_warn" and old == 0, "the warning is the door's art")
run()
ok(#doorSent == 18 and doorSent[18] == "nsf_test_hit", "the blast is the door's art")
ChaosNewSpellFx = {at = function() return false end, shoot = function() return false end}
reset()
p = player()
t1 = creature(104, 100)
A.cast("t_delayed", p, {target = t1})
old = 0
for _, c in ipairs(calls) do if c.kind == "fx" and c.name == "test_warn" then old = old + 1 end end
eq(old, 9, "below pair 121 the old warning")

-- O1060: a `once` effect goes out on the first pulse only, a `centre` one on the middle tile only; the hits are unchanged
local S2 = ChaosSpellShapes
ok(S2.centre({{4, 4}, {5, 4}, {6, 4}, {4, 5}, {5, 5}, {6, 5}, {4, 6}, {5, 6}, {6, 6}})[1] == 5, "the centre of a 3 x 3 disc")
ok(S2.centre({{1, 1}, {2, 1}})[1] == 2 and S2.centre({}) == nil, "half rounds up; no tiles, no centre")
N.spells.t_zone.nsfx = "nsf_test_pool"
local plans = {nsf_test_pool = {once = true}}
local doorAt = {}
ChaosNewSpellFx = {at = function(pos, name) doorAt[#doorAt + 1] = {name = name, x = pos.x, y = pos.y}; return true end,
	shoot = function() return true end, plan = function(name) return plans[name] end}
reset()
p = player()
t1 = creature(104, 100)
ok(A.cast("t_zone", p, {target = t1}), "a once zone casts")
eq(#doorAt, 9, "the pool on the nine tiles of the first pulse")
run()
eq(#doorAt, 9, "no pool again on the later pulses")
eq(#hits(), 3, "every pulse still hits")
plans.nsf_test_pool = {once = true, centre = true}
doorAt = {}
reset()
p = player()
t1 = creature(104, 100)
A.cast("t_zone", p, {target = t1})
run()
ok(#doorAt == 1 and doorAt[1].x == 104 and doorAt[1].y == 100, "centre: one effect on the target tile, once")
plans.nsf_test_pool = nil
doorAt = {}
reset()
p = player()
t1 = creature(104, 100)
A.cast("t_zone", p, {target = t1})
run()
eq(#doorAt, 27, "a name without a plan: every tile of every pulse, as before")
N.spells.t_zone.nsfx = nil

-- audit regression: S.dash leap passes over creatures (blocked=true, stop=false) and stops before walls (stop=true)
do
	local blockedCreature = function(x, y) return y == 102 or y == 104 end
	local hardWall = function(x, y) return y == 104 end
	local _, land = S.dash(100, 100, 2, 5, true, blockedCreature, 0, hardWall)
	ok(land and land[1] == 100 and land[2] == 103, "leap stops before hard wall at 104 after clearing creature at 102")
end

dofile = realDofile
-- Flight must end before impact, poison or a secondary missile.
do
	N.spells, N.byId = {}, {}
	for _, class in ipairs({"ranger","mystic","thief"}) do
		realDofile("data/scripts/chaos/new_spells_" .. class .. "_config.lua")
	end
	ChaosSpell.loadClasses = function() end
	ChaosSpell.shurikenPower = function() return 1000 end
	ChaosHealing = {byNeed=true}
	ChaosClassAuras = {control=true}
	dofile = function(path)
		if path:find("_attackkit.lua",1,true) then return end
		return realDofile(path)
	end
	realDofile("data/spells/chaos/_mysticline.lua")
	realDofile("data/spells/chaos/_new_spells_ranger.lua")
	local shots, bursts, poison
	ChaosNewSpellFx = {
		ON=true, converted=function() return false end,
		shoot=function() shots=shots+1 return true end,
		at=function() bursts=bursts+1 return true end,
	}
	NewThief = {poison=function() poison=poison+1 end}
	for _, axis in ipairs({{1,-1},{-1,-1},{-1,1},{1,1}}) do
		for _, key in ipairs({"static_orb","execution_bolt","mirror_needle","venomdart"}) do
			reset()
			shots, bursts, poison = 0, 0, 0
			local hero, v = player(), creature(100+3*axis[1],100+3*axis[2])
			local second = key == "mirror_needle" and creature(v.pos.x+1,v.pos.y)
			local cast = key == "execution_bolt" and RangerNew.cast or A.cast
			ok(cast(key,hero,{target=v}),key)
			eq(shots,1)
			eq(bursts,0)
			eq(poison,0)
			eq(#hits(),0)
			eq(#events,key=="execution_bolt" and 3 or 1)
			for j,e in ipairs(events) do eq(e.ms,309+1000*(j-1)) end
			run()
			eq(#hits(),key=="execution_bolt" and 3 or 1)
			eq(hits()[1].target,v)
			eq(poison,key=="venomdart" and 1 or 0)
			if second then
				eq(shots,2)
				eq(#events,1)
				eq(events[1].ms,150)
				run()
				eq(#hits(),2)
				eq(hits()[2].target,second)
				eq(shots,2)
			end
			eq(#events,0)
		end
	end
end

dofile = realDofile
print("spell_shapes_test: " .. checks .. " checks ok")
