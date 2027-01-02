-- Run from the server/ folder: luajit tests/boss_mechanics_test.lua (or lua5.3; CI runs both)
-- Boss mechanics: boss_mechanics_core.lua (shapes, timing, fairness, the state machine, debuffs, soak, line of sight,
-- balance) with every profile of boss_mechanics_config.lua, a grid simulation of the fairness rules (a dodging bot
-- that walks by the player step rules of data/lib/chaos_speed.lua reaches a safe tile before every hit, alone and
-- with overlapping telegraphs, for sizes 1 to 4 and every difficulty), and boss_mechanics.lua against a mocked engine
-- (a telegraph hits the player left on it and not the one who walked off, an immune adds phase, a channel stopped by
-- killing its totem, a line-of-sight blast, the cast bar payload).
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/lib/chaos_speed.lua")
dofile("data/scripts/chaos/boss_mechanics_core.lua")
local G = ChaosBossMechCore
local cfg = dofile("data/scripts/chaos/boss_mechanics_config.lua")

-- a seeded generator (the same in LuaJIT and 5.3)
local function rng(seed)
	local s = seed % 2147483646 + 1
	return function(a, b)
		s = (s * 16807) % 2147483647 -- exact in doubles (LuaJIT) and integers (5.3)
		return a + s % (b - a + 1)
	end
end

-- ================================================================== the config
local known = {}
for _, k in ipairs(G.SHAPES) do
	known[k] = true
end
local profiles = 0
for name, p in pairs(cfg.profiles) do
	profiles = profiles + 1
	check(p.label ~= nil, name .. ": label")
	check(p.size == 1 or p.size == 2 or p.size == 4, name .. ": size 1, 2 or 4")
	check((p.difficulty or 0) >= 0 and (p.difficulty or 0) <= 1, name .. ": difficulty 0..1")
	local mechs = #(p.telegraphs or {}) + #(p.adds or {}) + #(p.timed or {}) + (p.debuff and 1 or 0) + (p.softEnrage and 1 or 0)
	check(mechs >= 2 or (p.ownTelegraphs and mechs >= 1), name .. ": two mechanics or more (own telegraphs count)")
	for _, t in ipairs(p.telegraphs or {}) do
		check(known[t.kind], name .. ": shape " .. tostring(t.kind))
		check(t.share > 0 and t.share <= 0.6, name .. ": telegraph share in (0, 0.6]: " .. t.key)
		check(t.label and t.tip, name .. ": label and tip: " .. t.key)
	end
	for _, a in ipairs(p.adds or {}) do
		check(a.mode == "immune" or a.mode == "shield" or a.mode == "empower" or a.mode == "heal", name .. ": adds mode")
		check(a.at > 0 and a.at < 1 and a.type and a.name and a.text and a.tip, name .. ": adds fields")
	end
	for _, m in ipairs(p.timed or {}) do
		check(m.kind == "channel" or m.kind == "soak" or m.kind == "los", name .. ": timed kind " .. tostring(m.kind))
		check(m.text and m.tip and m.label, name .. ": timed text: " .. m.key)
		check(m.text:find("%%s") ~= nil, name .. ": the warning names the boss: " .. m.key)
	end
	-- solo content: nothing needs two players
	if p.ref and p.ref.solo then
		for _, m in ipairs(p.timed or {}) do
			if m.kind == "soak" then
				check((m.min or 1) <= 1 or m.groupOnly, name .. ": a solo soak counts one player")
				local each = G.soakShare(m, 1)
				check(each <= 0.6, name .. ": a lone soaker survives (" .. each .. ")")
			elseif m.kind == "channel" then
				local secs = G.totemHealth(m, 1) / p.ref.dps
				check(secs <= 0.6 * (m.channelMs / 1000), name .. ": one player kills the totem in time (" .. secs .. " s)")
			end
		end
		for _, a in ipairs(p.adds or {}) do
			local secs = G.addsHealth(a, 1) * G.addsCount(a, 1) / p.ref.dps
			check(secs <= 45, name .. ": the adds of a solo phase die within 45 s (" .. math.floor(secs) .. ")")
		end
	end
end
check(profiles >= 20, "at least 20 boss profiles (" .. profiles .. ")")
for _, k in ipairs({"kaelgor the infernal warlord", "skaldra the rime queen", "the rotmother", "nyxareth the void archon",
		"vharok the blood colossus", "sangrith the bloodmoon herald", "morvane the hollow crown",
		"thalcyra the stormbound seer", "ascended sangrith", "ascended morvane", "ascended thalcyra",
		"ysgrath the cinderheart", "rift_guardian", "vault keeper ossrim", "gorvath the banner-eater", "ormathulak",
		"talath", "gloomfire", "saga", "legendary warrior"}) do
	check(cfg.profiles[k] ~= nil, "a profile for " .. k)
end
-- the names match the monsters: world bosses, omens, ascended, guild boss
for _, f in ipairs({"world_bosses/kaelgor_the_infernal_warlord", "omens/morvane_the_hollow_crown",
		"ascended/ysgrath_the_cinderheart", "guildboss/gorvath_the_banner_eater", "raid/hex_effigy"}) do
	local h = io.open("data/monster/monsters/chaos/" .. f .. ".xml")
	check(h ~= nil, "monster file " .. f)
	if h then
		local name = h:read("*a"):match('<monster name="([^"]+)"')
		h:close()
		check(name and (cfg.profiles[name:lower()] or name == "Hex Effigy"), "profile key is the monster name: " .. tostring(name))
	end
end

-- ================================================================== timing
eq(G.warnMs(nil, 0), 3000, "difficulty 0: 3 s")
eq(G.warnMs(nil, 1), 1500, "difficulty 1: 1.5 s")
eq(G.warnMs(nil, 0.33), 2500, "difficulty 0.33: 2.5 s")
eq(G.warnMs(nil, 5), 1500, "never under 1.5 s")
eq(G.warnMs({warnMs = 900}, 0), 1500, "a spec's own time is held to 1.5 s")
eq(G.warnMs(nil, 0.9, nil, true), 1500, "enraged: still 1.5 s")
for d = 0, 10 do
	for _, en in ipairs({false, true}) do
		local w = G.warnMs(nil, d / 10, nil, en)
		check(w >= 1500 and w <= 3000, "warning in 1.5-3 s at difficulty " .. d / 10)
	end
end
for name, p in pairs(cfg.profiles) do
	local d = (p.difficulty or 0) + (p.tierDifficulty or 0) * 14
	local w = G.warnMs(nil, d, p.fair)
	check(w >= 2000, name .. ": the default warning is 2 s or more (" .. w .. ")")
	if not p.ownTelegraphs and (p.difficulty or 0) <= 0.33 then
		check(G.warnMs(nil, p.difficulty, p.fair) >= 2500, name .. ": default 2.5-3 s")
	end
end
local pl = G.pulses(2500, 600, 900)
eq(pl[1].at, 0, "pulses start at once")
eq(pl[1].kind, "zone", "the first pulse is the danger mark")
eq(pl[#pl].kind, "fill", "the last pulse fills")
for i = 2, #pl do
	check(pl[i].at > pl[i - 1].at and pl[i].at < 2500, "pulses in order before the hit")
end
check(#pl >= 4, "the mark pulses until the hit (" .. #pl .. ")")

-- ================================================================== shapes
local arena = G.boxGrid({x = 100, y = 100, z = 7}, 9)
local boss = {x = 100, y = 100, z = 7}
local function shape(spec, size, target, players, seed)
	return G.shape(G.scaleShape(spec, size), {grid = arena, boss = boss, size = size, target = target or {x = 100, y = 106},
		players = players or {{x = 103, y = 104}}, rand = rng(seed or 1)})
end
for _, k in ipairs(G.SHAPES) do
	local spec = {kind = k, radius = 2, length = 6, spread = 2, inner = 2, outer = 5, halfWidth = 1, count = 3, safe = 2}
	local t1 = shape(spec, 1)
	local t4 = shape(spec, 4)
	check(#t1 > 0 and #t1 < #arena.list, k .. ": marks some tiles, not all")
	if k ~= "marks" and k ~= "puddles" and k ~= "follow" and k ~= "lines" and k ~= "eye" and k ~= "half" then
		check(#t4 > #t1, k .. ": a 4x4 boss gets a wider shape (" .. #t1 .. " -> " .. #t4 .. ")")
	end
	for _, t in ipairs(t4) do
		check(arena.set[G.key(t.x, t.y)] ~= nil, k .. ": tiles on the grid only")
	end
end
local cone = shape({kind = "cone", length = 5, spread = 2}, 1)
local south = 0
for _, t in ipairs(cone) do
	if t.y > boss.y then
		south = south + 1
	end
end
eq(south, #cone, "the cone points at the target (south)")
local ring = G.tileSet(shape({kind = "ring", inner = 2, outer = 4}, 1))
check(not ring[G.key(100, 101)] and ring[G.key(100, 103)] and not ring[G.key(100, 106)], "the ring has a safe middle and outside")
local line = G.tileSet(shape({kind = "line", halfWidth = 0, length = 20}, 1, {x = 109, y = 101}))
check(line[G.key(109, 100)] and not line[G.key(100, 101)], "the line runs east to the wall")
local fol = shape({kind = "follow", radius = 1}, 1, {x = 95, y = 95})
check(G.tileSet(fol)[G.key(95, 95)], "follow sits on the target")
local pud, pinfo = shape({kind = "puddles", count = 4, onPlayers = 1, radius = 1}, 1, nil, {{x = 103, y = 104}})
check(G.tileSet(pud)[G.key(103, 104)] and #pinfo.centers == 4, "a puddle under the player and three more")
-- a 4x4 body: a circle of radius 1 reaches the tiles next to every side of the footprint
local body = G.tileSet(shape({kind = "circle", radius = 1, fixedSize = true}, 4))
check(body[G.key(96, 100)] and body[G.key(100, 101)] and body[G.key(97, 96)], "a 4x4 boss: shapes measured from its body")

-- a 4x4 boss's melee target stands on its body (north or west of the anchor): the cone and the line aimed at it still
-- reach it (live test 2026-10-14: Sangrith's Red Crescent marked 1 tile and missed the tank)
for _, tp in ipairs({{x = 100, y = 99}, {x = 99, y = 100}, {x = 97, y = 99}, {x = 100, y = 101}, {x = 101, y = 100}}) do
	local c4 = G.tileSet(shape({kind = "cone", length = 5, spread = 2}, 4, tp))
	local l4 = G.tileSet(shape({kind = "line", halfWidth = 1, length = 8}, 4, tp))
	check(c4[G.key(tp.x, tp.y)], "size 4 cone reaches its target at " .. tp.x .. "," .. tp.y)
	check(l4[G.key(tp.x, tp.y)], "size 4 line reaches its target at " .. tp.x .. "," .. tp.y)
	local n = 0
	for _ in pairs(c4) do n = n + 1 end
	check(n >= 10, "size 4 cone at " .. tp.x .. "," .. tp.y .. " is a real cone (" .. n .. " tiles)")
end
do -- a target outside the body: the same tiles as before (direction from the anchor, the whole body)
	local body4 = G.footprint(boss, 4)
	local dx, dy, from = G.aimFrom(body4, boss, {x = 100, y = 106})
	check(dx == 0 and dy == 1 and from == body4, "a target outside the body: anchor direction, whole body")
end

-- the same tiles as uber_core.lua's own shapes for a size 1 boss (uber_test.lua keeps those)
dofile("data/scripts/chaos/uber_core.lua")
local U = ChaosUberCore
local ucfg = dofile("data/scripts/chaos/uber_config.lua")
local L = U.layout(ucfg, 1)
for _, k in ipairs({"cone", "ring", "circle", "marks", "cross", "half", "lines", "eye"}) do
	local ctx = {L = L, boss = {x = L.center.x, y = L.center.y - 2}, target = {x = L.center.x + 3, y = L.center.y},
		players = {{x = L.center.x + 2, y = L.center.y + 3}}, rand = rng(7)}
	local a = U.pattern(k, ucfg, ctx)
	ctx.rand = rng(7)
	local spec = {kind = k}
	for kk, v in pairs(ucfg.patterns[k]) do
		spec[kk] = v
	end
	local b = G.shape(spec, {list = L.floorList, rect = L.rect, z = L.z, boss = ctx.boss, target = ctx.target,
		players = ctx.players, rand = ctx.rand})
	eq(#a, #b, "uber shape " .. k .. " is the core's")
end
check(U.markPlan == G.markPlan, "uber's mark plan is the core's")
local ut = U.telegraphTiming(ucfg, true)
check(ut.hitMs >= 1500, "Ascended enraged warning held to 1.5 s")

-- ================================================================== fairness: the grid simulation
local straight, diag = G.stepCosts({refLevel = 300})
eq(straight, ChaosSpeed.stepDuration(ChaosSpeed.clamp(ChaosSpeed.baseSpeed(220, 300))), "level 300 step from ChaosSpeed")
eq(diag, straight, "a diagonal costs a straight step (patch 0101, playerDiagonalSameStep)")
local s100 = G.stepCosts({refLevel = 100})
check(s100 > straight, "slower at level 100")

-- walks the cheapest path to the nearest safe tile; true when it arrives before the budget is spent
local function dodges(g, marked, from, budget, st, dg)
	local spot, cost = G.safeSpot(g, marked, from, budget, st, dg)
	return spot ~= nil and cost <= budget
end

-- where the bot stands after walking `ms` of its cheapest path to the nearest safe tile (a tile on that path)
local function walkFor(g, marked, from, budget, st, dg, ms)
	local spot, c1 = G.safeSpot(g, marked, from, budget, st, dg)
	if not spot then
		return from
	end
	local r0 = G.reach(g, from, budget, st, dg)
	local rs = G.reach(g, spot, budget, st, dg)
	local best, bestC = from, 0
	for k, c in pairs(r0) do
		if c <= ms and rs[k] and c + rs[k] == c1 and c > bestC then
			best, bestC = g.set[k], c
		end
	end
	return best
end

-- arenas: an open box, a room with pillars, a rift chamber (a circle), a narrow hall
local function arenas()
	local out = {}
	out[#out + 1] = {name = "box 19", g = G.boxGrid({x = 100, y = 100, z = 7}, 9)}
	local pill = {}
	for _, d in ipairs({{-7, -7}, {7, -7}, {-7, 7}, {7, 7}}) do
		pill[G.key(100 + d[1], 100 + d[2])] = true
	end
	out[#out + 1] = {name = "world boss 31", g = G.without(G.boxGrid({x = 100, y = 100, z = 7}, 15), pill)}
	out[#out + 1] = {name = "rift chamber", g = G.boxGrid({x = 100, y = 100, z = 7}, 9, function(x, y)
		return (x - 100) ^ 2 + (y - 100) ^ 2 <= 81
	end)}
	out[#out + 1] = {name = "hall 9x21", g = G.boxGrid({x = 100, y = 100, z = 7}, 10, function(x, y)
		return math.abs(y - 100) <= 4
	end)}
	return out
end

local sims, trapped, worst = 0, 0, 0
for _, ar in ipairs(arenas()) do
	local g = ar.g
	for pname, p in pairs(cfg.profiles) do
		local fair = {}
		for k, v in pairs(cfg.fair) do
			fair[k] = v
		end
		for k, v in pairs(p.fair or {}) do
			fair[k] = v
		end
		local st, dg = G.stepCosts(fair)
		for _, spec in ipairs(p.telegraphs or {}) do
			for _, size in ipairs({1, p.size}) do
				for seed = 1, 8 do
					local r = rng(seed * 31 + size)
					local fight = G.newFight({telegraphs = {spec}, fair = fair}, {now = 0, difficulty = (seed - 1) / 5, size = size})
					local bt = g.list[r(1, #g.list)]
					local players = {}
					for _ = 1, r(1, 8) do
						players[#players + 1] = g.list[r(1, #g.list)]
					end
					local warn = G.warnMs(spec, fight.difficulty, fair)
					if spec.kind == "follow" then
						warn = warn + (spec.followMs or 1500)
					end
					check(warn >= 1500, pname .. ": warning >= 1.5 s")
					local tel = G.planTelegraph(fight, spec, {grid = g, boss = bt, size = size, target = players[1],
						players = players, rand = r}, 0, warn)
					local lock = spec.kind == "follow" and warn - (spec.followMs or 1500) or warn
					check(lock >= 1500, pname .. ": the last warning (after a follow locks) is 1.5 s or more")
					local budget = G.budget(lock, fair)
					-- a second telegraph while the first is pending (the overlap rule): the bot has walked 300 ms of its
					-- dodge; both together still leave it a safe tile before the first hit
					local moved = {}
					for i, pp in ipairs(players) do
						moved[i] = walkFor(g, tel.set, pp, budget, st, dg, 300)
					end
					local spec2 = p.telegraphs[(seed % #p.telegraphs) + 1]
					local tel2 = G.planTelegraph(fight, spec2, {grid = g, boss = bt, size = size, target = moved[#moved],
						players = moved, rand = r}, 300, warn)
					local union = {}
					for k in pairs(tel.set) do
						union[k] = true
					end
					for k in pairs(tel2.set) do
						union[k] = true
					end
					for i, pp in ipairs(players) do
						sims = sims + 1
						local ok = dodges(g, tel.set, pp, budget, st, dg)
						local ok2 = dodges(g, union, moved[i], G.budget(lock - 300, fair), st, dg)
						if not (ok and ok2) then
							trapped = trapped + 1
							print(string.format("  trapped: %s %s size %d seed %d at %d,%d in %s (alone %s, overlap %s, warn %d)",
								pname, spec.key, size, seed, pp.x, pp.y, ar.name, tostring(ok), tostring(ok2), warn))
						end
						local _, c = G.safeSpot(g, tel.set, pp, budget, st, dg)
						worst = math.max(worst, c or 0)
					end
				end
			end
		end
	end
end
eq(trapped, 0, "the dodging bot always reaches a safe tile before the hit (" .. sims .. " cases)")
check(sims > 2000, "the simulation ran enough cases (" .. sims .. ")")
print(string.format("boss_mechanics_test: grid simulation %d dodges, worst walk %d ms", sims, worst))

-- O684: five players stand together and a Drowning Marks circle lies under each (the circles overlap into one blob). Each bot runs to a tile of its own
-- by a way of its own (G.safeRoute with the goals and the ways of the bots before it and every other player's tile as a wall): every one of the five
-- reaches a free tile in the warning, in every arena a pinnacle fight or a world boss uses and for rows and clumps of players. Fair as it stands: the
-- fairness step (G.makeFair) cut no pocket for these marks, so nothing of it changed for players.
do
	local pm = cfg.profiles["ascended malgrath"]
	local fair = {}
	for k, v in pairs(cfg.fair) do
		fair[k] = v
	end
	for k, v in pairs(pm.fair or {}) do
		fair[k] = v
	end
	local st, dg = G.stepCosts(fair)
	local spec = pm.telegraphs[2]
	eq(spec.kind, "marks", "O684: the second telegraph of Malgrath is the Drowning Marks")
	local warn = G.warnMs(spec, pm.difficulty, fair)
	local budget = G.budget(warn, fair)
	local function line(cx, cy, k, dx, dy)
		local t = {}
		for i = 1, k do
			t[i] = {x = cx + (i - 1) * dx, y = cy + (i - 1) * dy, z = 7}
		end
		return t
	end
	local pin = G.boxGrid({x = 100, y = 100, z = 7}, 11)   -- the pinnacle arena (pinnacle_config.lua arena.half = 11): 23 x 23
	local rooms = {{"pinnacle arena", pin}}
	for _, ar in ipairs(arenas()) do
		rooms[#rooms + 1] = {ar.name, ar.g}
	end
	local sets = {
		{"row", line(98, 102, 5, 1, 0)}, {"column", line(100, 98, 5, 0, 1)}, {"diagonal", line(98, 98, 5, 1, 1)},
		{"clump", {{x = 100, y = 100, z = 7}, {x = 101, y = 100, z = 7}, {x = 100, y = 101, z = 7}, {x = 101, y = 101, z = 7}, {x = 102, y = 100, z = 7}}},
		{"two apart", {{x = 99, y = 99, z = 7}, {x = 101, y = 99, z = 7}, {x = 99, y = 101, z = 7}, {x = 101, y = 101, z = 7}, {x = 100, y = 100, z = 7}}},
	}
	local cases, joint = 0, 0
	for _, room in ipairs(rooms) do
		for _, set in ipairs(sets) do
			local fight = G.newFight({telegraphs = {spec}, fair = fair}, {now = 0, difficulty = pm.difficulty, size = 2})
			local players = set[2]
			local tel = G.planTelegraph(fight, spec, {grid = room[2], boss = {x = 100, y = 95, z = 7}, size = 2, target = players[1], players = players,
				rand = rng(7)}, 0, warn)
			local goals, paths, usedGoal = {}, {}, {}
			for i, pl in ipairs(players) do
				local walls = {}
				for k in pairs(paths) do
					walls[k] = true
				end
				for j, q in ipairs(players) do
					if j ~= i then
						walls[G.key(q.x, q.y)] = true
					end
				end
				local tile, ms, route = G.safeRoute(room[2], tel.set, pl, budget, st, dg, {goals = goals, path = walls})
				cases = cases + 1
				if not tile then
					joint = joint + 1
					print(string.format("  no joint route: %s %s player %d", room[1], set[1], i))
				else
					check(not tel.set[G.key(tile.x, tile.y)], "O684: the goal is unmarked (" .. room[1] .. " " .. set[1] .. ")")
					check(not usedGoal[G.key(tile.x, tile.y)], "O684: no two players take one goal (" .. room[1] .. " " .. set[1] .. ")")
					check(ms <= budget and #route >= 1 and route[#route] == tile, "O684: the way ends on the goal inside the budget")
					usedGoal[G.key(tile.x, tile.y)] = true
					goals[G.key(tile.x, tile.y)] = true
					for _, t in ipairs(route) do
						check(not walls[G.key(t.x, t.y)], "O684: the way crosses no other player's way or tile")
						paths[G.key(t.x, t.y)] = true
					end
				end
			end
		end
	end
	eq(joint, 0, "O684: five players in one blob of marks all find a tile of their own in the warning (" .. cases .. " cases)")
	-- a player outside every mark: G.safeRoute is G.safeSpot without the avoid sets, and names no tile when none is in reach
	local g = G.boxGrid({x = 100, y = 100, z = 7}, 9)
	local marked = G.tileSet(g.list)
	check(G.safeRoute(g, marked, {x = 100, y = 100, z = 7}, 2000, st, dg) == nil, "O684: no free tile in reach, no route")
	marked[G.key(100, 100)] = true
	local a, c1 = G.safeSpot(g, marked, {x = 100, y = 100, z = 7}, 2000, st, dg)
	marked = {[G.key(100, 100)] = true, [G.key(101, 100)] = true}
	a, c1 = G.safeSpot(g, marked, {x = 100, y = 100, z = 7}, 2000, st, dg)
	local b, c2, route = G.safeRoute(g, marked, {x = 100, y = 100, z = 7}, 2000, st, dg)
	check(a.x == b.x and a.y == b.y and c1 == c2, "O684: without avoid sets the route's goal is the nearest safe tile of G.safeSpot")
	eq(#route, 1, "O684: one step to the next tile")
	local d = G.safeRoute(g, marked, {x = 100, y = 100, z = 7}, 2000, st, dg, {goals = {[G.key(b.x, b.y)] = true}})
	check(d ~= nil and not (d.x == b.x and d.y == b.y), "O684: a goal another player took is not named")
	local e = G.safeRoute(g, marked, {x = 100, y = 100, z = 7}, 2000, st, dg, {prefer = G.key(103, 100)})
	check(e.x == 103 and e.y == 100, "O684: the goal named at the last look is kept while it is free")
end

-- the slowest content walker (level 300) on the biggest shape: a world boss cone towards a player in a corner
do
	local g = G.boxGrid({x = 100, y = 100, z = 7}, 15)
	local cone = {kind = "circle", radius = 14}
	local fight = G.newFight({telegraphs = {cone}, fair = {refLevel = 300}}, {now = 0, difficulty = 1})
	local tel = G.planTelegraph(fight, cone, {grid = g, boss = {x = 100, y = 100}, players = {{x = 100, y = 100}}, rand = rng(1)}, 0, 1500)
	check(#tel.cut > 0 and #tel.pockets == 1, "a shape with no safe tile in reach gets a pocket cut out")
	local st, dg = G.stepCosts({refLevel = 300})
	check(dodges(g, tel.set, {x = 100, y = 100}, G.budget(1500, {}), st, dg), "and the pocket is reachable")
	-- the pocket is not under the player: it has to move
	check(tel.set[G.key(100, 100)] == nil or G.safeSpot(g, tel.set, {x = 100, y = 100}, 1000, st, dg) ~= nil, "pocket in reach")
end

-- line of sight: from every tile of the world boss arena a hidden tile is in reach of the blast's warning
for pname, p in pairs(cfg.profiles) do
	for _, m in ipairs(p.timed or {}) do
		if m.kind == "los" then
			local g = G.boxGrid({x = 100, y = 100, z = 7}, 9)
			local pillars = G.pillarSpots(g, {x = 100, y = 100}, m.pillars)
			check(#pillars >= 3, pname .. ": three pillars or more")
			local cover = G.tileSet(pillars)
			local walk = G.without(g, cover)
			local blast = G.tileSet(G.blastTiles(walk, {x = 100, y = 100}, cover))
			local fair = {refLevel = p.fair and p.fair.refLevel or 300, reactionMs = 500}
			local st, dg = G.stepCosts(fair)
			local bad = 0
			for _, t in ipairs(walk.list) do
				if not dodges(walk, blast, t, G.budget(m.hideMs, fair), st, dg) then
					bad = bad + 1
				end
			end
			eq(bad, 0, pname .. ": " .. m.key .. ": a hidden tile is in reach from every tile")
			check(G.hidden({x = 100, y = 100}, {x = 100 + 2 * m.pillars[1][1], y = 100 + 2 * m.pillars[1][2]}, cover),
				pname .. ": behind a pillar is hidden")
		end
	end
end

-- ================================================================== the fight machine
local prof = {every = 6000, firstMs = 1000, telegraphs = {{key = "a", kind = "circle", radius = 2, share = 0.3}},
	adds = {{at = 0.5, mode = "immune", count = 2, health = 1000, type = "X", name = "W", text = "%s warded",
		doneText = "%s free"}},
	timed = {{key = "c", kind = "channel", channelMs = 8000, every = 30000, firstMs = 20000, below = 1, text = "%s channels"}},
	softEnrage = {at = 60, perMin = 0.5, maxMult = 2, text = "%s enrages"},
	debuff = {perStack = 0.05, max = 4, decayMs = 5000}}
local st = G.newFight(prof, {now = 0})
local acts = G.update(st, 500, 1.0, 0)
eq(#acts, 0, "nothing before the first telegraph")
acts = G.update(st, 1000, 1.0, 0)
eq(acts[1] and acts[1].kind, "telegraph", "the first telegraph")
check(acts[1].warnMs >= 1500, "its warning")
acts = G.update(st, 2000, 0.49, 0)
eq(acts[1] and acts[1].kind, "adds", "the adds phase at its threshold")
eq(acts[2] and acts[2].kind, "warn", "with its warning")
acts = G.update(st, 2500, 0.3, 2)
eq(#acts, 0, "each adds phase once")
eq(G.damageTakenMult(st, 2), 0, "immune while the adds live")
eq(G.damageTakenMult(st, 0), 1, "hurt again when they die")
acts = G.update(st, 4000, 0.3, 0)
eq(acts[1] and acts[1].text, "%s free", "the done warning")
acts = G.update(st, 20000, 0.3, 0)
local kinds = {}
for _, a in ipairs(acts) do
	kinds[a.kind] = true
end
check(kinds.channel and kinds.warn, "the channel starts on its cadence")
check(not kinds.telegraph, "no telegraph while the boss channels")
acts = G.update(st, 21000, 0.3, 0)
check(#acts == 0, "busy: no telegraph during the channel")
eq(G.damageDealtMult(st, 30000, 0), 1, "no soft enrage yet")
acts = G.update(st, 60000, 0.3, 0)
local se = false
for _, a in ipairs(acts) do
	se = se or a.kind == "softEnrage"
end
check(se, "the soft enrage starts")
check(math.abs(G.damageDealtMult(st, 120000, 0) - 1.5) < 1e-9, "+50% after a minute")
eq(G.damageDealtMult(st, 600000, 0), 2, "at most maxMult")
-- the fight clock follows the players (G.presence): no enrage carried into the next try or from the spawn
local se2 = {softEnrage = {at = 60, perMin = 0.5, maxMult = 2}}
local f2 = G.newFight(se2, {now = 0})
G.presence(f2, 0, 0, 15000)
G.update(f2, 100000, 1, 0)
check(not f2.enraged, "no soft enrage while nobody fights the boss")
G.presence(f2, 300000, 0, 15000)
eq(G.presence(f2, 300000, 0, 15000), false, "an idle boss resets once")
G.presence(f2, 400000, 3, 15000)
eq(f2.t0, 400000, "the clock starts with the first player")
G.presence(f2, 470000, 2, 15000)
G.update(f2, 470000, 1, 0)
check(f2.enraged and G.damageDealtMult(f2, 520000, 0) > 1, "enraged 60 s into the fight")
G.presence(f2, 471000, 0, 15000)
check(f2.enraged, "a short gap keeps the fight")
eq(G.presence(f2, 486000, 0, 15000), true, "nobody for resetMs: the fight resets")
check(not f2.enraged and G.damageDealtMult(f2, 600000, 0) == 1, "a wipe drops the soft enrage")
G.presence(f2, 700000, 1, 15000)
eq(G.damageDealtMult(f2, 730000, 0), 1, "the next try starts at 1")
-- a totem's players counted at most totemMaxPlayers (campaign bosses: a crowd of 50 made a 325k totem)
local mc = cfg.profiles["caelith"].timed[1]
eq(G.totemHealth(mc, 50), G.totemHealth(mc, 5), "Caelith's totem stops growing at five players")
eq(G.totemHealth(mc, 5), 6500 * 5, "and grows by a player up to five")
do
	local limits = {
		["nyxareth the void archon"] = 40, -- world event, unlike its five-player pocket
		["gorvath the banner-eater"] = 20, -- guild
		gloomfire = 20 -- dormant, tuned for twenty
	}
	for name, profile in pairs(cfg.profiles) do
		for _, m in ipairs(profile.timed or {}) do
			if m.kind == "channel" then
				local cap = limits[name] or 5
				local hp = math.floor(m.totemHealth * (1 + m.totemPerExtra * (cap - 1)))
				eq(m.totemMaxPlayers, cap, name .. ": totem player limit")
				eq(G.totemHealth(m, 1), m.totemHealth, name .. ": solo totem")
				eq(G.totemHealth(m, cap), hp, name .. ": totem at the limit")
				eq(G.totemHealth(m, cap + 1), hp, name .. ": first extra player")
				eq(G.totemHealth(m, 100), hp, name .. ": crowd")
			end
		end
	end
	local bone = cfg.profiles["the ossuary warden"].timed[1]
	eq(G.totemHealth(bone, 50), 60000, "Bone Requiem: fifty nearby players count as five")
end
-- empower, heal, shield
local st2 = G.newFight({adds = {{at = 0.9, mode = "empower", perAdd = 0.2}, {at = 0.5, mode = "heal", perAdd = 0.01},
	{at = 0.2, mode = "shield", reduce = 0.75}}}, {now = 0})
G.update(st2, 0, 0.8, 0)
check(math.abs(G.damageDealtMult(st2, 0, 2) - 1.4) < 1e-9, "empower: +20% per add")
G.update(st2, 2000, 0.4, 2)
eq(G.addsHeal(st2, 3, 100000), 3000, "heal: 1% per add")
G.update(st2, 4000, 0.1, 2)
eq(G.damageTakenMult(st2, 2), 0.25, "shield: 75% less")
-- tiers: the rift guardian's light kit
local rg = cfg.profiles.rift_guardian
local low = G.newFight(rg, {now = 0, tier = 1})
local high = G.newFight(rg, {now = 0, tier = 15})
local seen = {}
for t = 1, 40 do
	for _, a in ipairs(G.update(low, t * 20000, 0.4, 0)) do
		seen[a.spec and a.spec.key or a.kind] = true
	end
end
check(not seen.rift_scatter and not seen.adds, "tier 1: no puddles, no shield phase")
seen = {}
for t = 1, 40 do
	for _, a in ipairs(G.update(high, t * 20000, 0.4, 0)) do
		seen[a.spec and a.spec.key or a.kind] = true
	end
end
check(seen.rift_scatter and seen.adds, "tier 15: puddles and the shield phase")
-- solo: a group-only soak is skipped
local nyx = G.newFight(cfg.profiles["nyxareth the void archon"], {now = 0, solo = true})
for t = 1, 30 do
	for _, a in ipairs(G.update(nyx, t * 10000, 0.5, 0)) do
		check(not (a.kind == "soak"), "a group-only soak never runs solo")
	end
end

-- debuffs
local d = {perStack = 0.05, max = 4, decayMs = 5000}
local e = G.stackAdd(nil, d, 0)
e = G.stackAdd(e, d, 1000)
e = G.stackAdd(e, d, 2000)
eq(e.stacks, 3, "three stacks")
eq(G.stackMult(d, e.stacks), 1.15, "+5% each")
for t = 3, 8 do
	e = G.stackAdd(e, d, t * 1000)
end
eq(e.stacks, 4, "capped at max")
eq(G.stackDecay(e, d, 8000 + 10000), 2, "two fall off in 10 s")
eq(G.stackDecay(e, d, 8000 + 60000), 0, "and all of them later")
-- soak
do -- O1182: Prior Aldemar is met alone at level 300: obeying the call has to cost less than ignoring it
	for _, m in ipairs(dofile("data/scripts/chaos/boss_mechanics_config.lua").profiles["prior aldemar the ashless"].timed) do
		local alone, missed = G.soakShare(m, 1), select(2, G.soakShare(m, 0))
		check(alone < missed, "Last Hearth: in the circle alone " .. alone .. " < nobody in it " .. missed)
	end
end
local each, miss = G.soakShare({total = 1.5, min = 3, missShare = 0.5}, 1)
eq(each, 0.5, "a lone soaker counts as min")
each = G.soakShare({total = 1.5, min = 3}, 5)
eq(each, 0.3, "five split it")
each, miss = G.soakShare({total = 1.5, min = 3, missShare = 0.5}, 0)
check(each == 0 and miss == 0.5, "nobody inside: everyone takes the miss share")

-- ================================================================== balance: the kill times stay
print("boss_mechanics_test: kill times (base -> with the mechanics, health x factor -> final)")
local names = {}
for name in pairs(cfg.profiles) do
	names[#names + 1] = name
end
table.sort(names)
for _, name in ipairs(names) do
	local p = cfg.profiles[name]
	if p.ref then
		local ref = {}
		for k, v in pairs(p.ref) do
			ref[k] = v
		end
		local b = G.balance(p, ref)
		local tol = ref.weakDps and 0.12 or 0.05
		check(b.final <= b.base * 1.05 and b.final >= b.base * (1 - tol), name .. ": the kill time stays (" .. G.clockText(b.base)
			.. " -> " .. G.clockText(b.final) .. ")")
		if ref.weakDps then
			-- the weakest class keeps its old time too (within 5%) and finishes inside the limit
			local w = {}
			for k, v in pairs(ref) do
				w[k] = v
			end
			w.dps, w.weakDps = ref.weakDps, nil
			local before = ref.health / (w.dps * ref.uptime - (ref.heal or 0))
			w.health = ref.health * b.hpMult
			local now = G.balance(setmetatable({compensate = false}, {__index = p}), w).with
			check(now <= before * 1.05, name .. ": the weakest class keeps its time (" .. G.clockText(before) .. " -> "
				.. G.clockText(now) .. ")")
			check(now < ref.limit, name .. ": the weakest class inside the limit (" .. G.clockText(now) .. ")")
			print(string.format("  %-30s weakest (%d): %s -> %s", name, ref.weakDps, G.clockText(before), G.clockText(now)))
		end
		check(b.hpMult >= 0.6 and b.hpMult <= 1, name .. ": health factor 0.6-1")
		if ref.limit then
			check(b.final < ref.limit, name .. ": inside the limit")
		end
		print(string.format("  %-30s %s -> %s, health x%.3f -> %s", name, G.clockText(b.base), G.clockText(b.with), b.hpMult,
			G.clockText(b.final)))
	end
end

-- ================================================================== the engine file against a mocked engine
local T = 0
local events = {}
function addEvent(fn, ms, ...)
	events[#events + 1] = {at = T + (ms or 0), fn = fn, args = {...}}
	return #events
end
local function runTo(t)
	while true do
		table.sort(events, function(a, b) return a.at < b.at end)
		local ev = events[1]
		if not ev or ev.at > t then
			break
		end
		table.remove(events, 1)
		T = ev.at
		local ok, err = pcall(ev.fn, (unpack or table.unpack)(ev.args))
		if not ok then
			check(false, "event error: " .. tostring(err))
		end
	end
	T = t
end
os.mtime = function() return T end

local Pos = {}
Pos.__index = Pos
function Position(x, y, z)
	if type(x) == "table" then
		x, y, z = x.x, x.y, x.z
	end
	return setmetatable({x = x, y = y, z = z}, Pos)
end
local effects = {}
function Pos:sendMagicEffect(id, who)
	effects[#effects + 1] = {x = self.x, y = self.y, id = id, who = who}
end
function Pos:getDistance(o)
	return math.max(math.abs(self.x - o.x), math.abs(self.y - o.y))
end

local creatures, nextId = {}, 1000
local Cr = {}
Cr.__index = Cr
function Cr:getId() return self.id end
function Cr:getName() return self.name end
function Cr:getPosition() return Position(self.pos) end
function Cr:getHealth() return self.hp end
function Cr:getMaxHealth() return self.maxHp end
function Cr:setMaxHealth(v) self.maxHp = v; self.hp = math.min(self.hp, v) end
function Cr:addHealth(kind, v) if type(kind) == "string" and type(v) == "number" then self.hp = math.max(0, math.min(self.maxHp, self.hp + v)) end end -- O682: this engine: (damage type, amount); a one-argument call does nothing
function Cr:setHealth(v) self.hp = math.min(v, self.maxHp) end
function Cr:isPlayer() return self.player == true end
function Cr:isMonster() return not self.player end
function Cr:getMaster() return nil end
function Cr:getTarget() return self.target and creatures[self.target] end
function Cr:say(text) self.said = text end
function Cr:registerEvent(n) self.ev = self.ev or {}; self.ev[n] = true end
function Cr:unregisterEvent(n) if self.ev then self.ev[n] = nil end end
function Cr:remove() creatures[self.id] = nil end
function Cr:getGuid() return self.id end
function Cr:sendTextMessage(_, text) self.msgs = self.msgs or {}; self.msgs[#self.msgs + 1] = text end
function Cr:sendExtendedOpcode(op, buf) self.ops = self.ops or {}; self.ops[#self.ops + 1] = {op, buf} end
local function make(o)
	nextId = nextId + 1
	o.id = nextId
	o.hp = o.hp or 1000
	o.maxHp = o.maxHp or o.hp
	creatures[o.id] = setmetatable(o, Cr)
	return creatures[o.id]
end
function Monster(id) local c = creatures[type(id) == "table" and id.id or id]; return c and not c.player and c or nil end
function Player(id) local c = creatures[type(id) == "table" and id.id or id]; return c and c.player and c or nil end
function Creature(id) return creatures[id] end
local tileItems = {}
local Tl = {}
Tl.__index = Tl
function Tile(p)
	if math.abs(p.x - 200) > 9 or math.abs(p.y - 200) > 9 then
		return nil
	end
	return setmetatable({p = p}, Tl)
end
function Tl:getGround() return true end
function Tl:hasProperty() return tileItems[self.p.x .. "," .. self.p.y] ~= nil end
function Tl:getTopCreature()
	for _, c in pairs(creatures) do
		if c.pos.x == self.p.x and c.pos.y == self.p.y then
			return c
		end
	end
end
function Tl:getItemById(id)
	local it = tileItems[self.p.x .. "," .. self.p.y]
	if it then
		return {remove = function() tileItems[self.p.x .. "," .. self.p.y] = nil end}
	end
end
Game = {}
function Game.createMonster(name, pos)
	return make({name = name, pos = {x = pos.x, y = pos.y, z = pos.z}, hp = 5000})
end
function Game.createItem(id, cnt, pos)
	tileItems[pos.x .. "," .. pos.y] = id
	return {}
end
function Game.getSpectators(pos, _, onlyPlayers, rx)
	local out = {}
	for _, c in pairs(creatures) do
		if (not onlyPlayers or c.player) and math.abs(c.pos.x - pos.x) <= rx and math.abs(c.pos.y - pos.y) <= rx then
			out[#out + 1] = c
		end
	end
	return out
end
local hits = {}
function doTargetCombat(cid, target, ctype, mn)
	hits[#hits + 1] = {target = target.id, dmg = -mn}
	target.hp = target.hp + mn
end
json = {encode = function(t) return "{" .. tostring(t.action) .. ":" .. tostring(t.data and t.data.label) .. "}" end}
Chaos = {healthFactor = function() return 1 end, scaleHealth = function(hp) return hp end, percentBase = function(p) return p.maxHp end,
	-- O682: Chaos.heal as chaos_constants.lua makes it: at most the missing health, through the (damage type, amount) call
	heal = function(c, n) n = math.min(math.floor(n), c:getMaxHealth() - c:getHealth()) if n > 0 then c:addHealth("healing", n) end return n end}
function Chaos.send(p, op, action, data) p:sendExtendedOpcode(op, json.encode({action = action, data = data})); return true end
Chaos.createMonsterNamed = function(t, p, e, f, shown) local m = Game.createMonster(t, p); m.name = shown or t; return m end
ChaosOpcodes = {monsterbar = 125}
local registered = {}
function CreatureEvent(name)
	local ev = {}
	function ev.register() registered[name] = ev end
	return ev
end
EventCallback = setmetatable({}, {__index = function() return nil end})
function EventCallback.register() end
Vfx, ChaosVfx = nil, nil
ChaosBigFx = {live = function() return false end, telegraph = function() end, bossHit = function() end}
math.randomseed(5)

dofile("data/scripts/chaos/boss_mechanics.lua")
local M = ChaosBossMech
M.fights = {}
check(registered.ChaosBossMechHealth and registered.ChaosBossMechTaken and registered.ChaosBossMechAttach, "events registered")
-- a test profile: one circle, a wardstone phase at 50%, a channel and a blast behind pillars
cfg = ChaosBossMechConfig
cfg.profiles["test boss"] = {label = "Testor", size = 1, element = "fire", difficulty = 0, every = 9000, firstMs = 1000,
	compensate = false,
	telegraphs = {{key = "slam", label = "Slam", kind = "circle", radius = 2, share = 0.4, hit = "x", fallback = 1}},
	adds = {{at = 0.5, mode = "immune", type = "Hex Effigy", name = "Wardstone", count = 2, health = 100,
		text = "%s is warded!", doneText = "free"}},
	timed = {{key = "inferno", label = "Inferno", kind = "channel", channelMs = 8000, every = 60000, firstMs = 15000,
		below = 1, totemType = "Hex Effigy", totemName = "Ember Totem", totemHealth = 100, share = 0.5, text = "%s gathers flame!"},
		{key = "blast", label = "Blast", kind = "los", hideMs = 3000, every = 60000, firstMs = 40000, below = 1, share = 0.6,
			pillars = {{0, 3}}, text = "%s blasts!"}}}
local b = make({name = "Test Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
local stay = make({name = "Stayer", player = true, pos = {x = 200, y = 201, z = 7}, hp = 10000})
local walker = make({name = "Walker", player = true, pos = {x = 200, y = 202, z = 7}, hp = 10000})
b.target = stay.id
local f = M.attach(b, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
check(f ~= nil, "attached")
eq(M.attach(b, nil, {}), f, "a second attach is the same fight")
runTo(1000)
local sent = false
for _, o in ipairs(stay.ops or {}) do
	sent = sent or (o[1] == 125 and o[2] == "{mech:Slam}")
end
check(sent, "the cast bar went out on opcode 125 (action mech)")
check(#effects > 0, "the danger marks are drawn")
walker.pos = {x = 200, y = 207, z = 7} -- walks off before the hit
runTo(1000 + 3100)
local hitStay, hitWalker = false, false
for _, h in ipairs(hits) do
	hitStay = hitStay or h.target == stay.id
	hitWalker = hitWalker or h.target == walker.id
end
check(hitStay, "the player left on the mark is hit")
check(not hitWalker, "the player who walked off is not")
eq(stay.hp, 6000, "40% of max health")
-- O683: the tally of the telegraphs: two players were exposed to the one Slam, one stood on it, none of them before the hit
local ty = M.tallyFor(b.id)
check(ty ~= nil and ty.fired == 1, "tally: one telegraph fired")
eq(ty.exposed, 2, "tally: two players could have been hit")
eq(ty.taken, 1, "tally: one stood on the mark at the hit")
eq(ty.by["Slam"].taken, 1, "tally: by the telegraph's name")
ty.by["Slam"].taken = 99
eq(M.tallyFor(b.id).by["Slam"].taken, 1, "tally: a copy, the fight's own numbers stay")
eq(M.tallyFor(987654321), nil, "tally: no fight, no tally")
-- the wardstone phase
b.hp = 49000
runTo(T + 300)
local wards = 0
for id in pairs(f.adds) do
	wards = wards + 1
end
eq(wards, 2, "two wardstones")
check(b.said and b.said:find("Testor is warded") ~= nil, "the orange warning names the boss")
local reg = registered.ChaosBossMechHealth
local dmg = reg.onHealthChange(b, stay, -500, COMBAT_FIREDAMAGE, 0, 0)
eq(dmg, 0, "immune while the wardstones stand")
for id in pairs(f.adds) do
	creatures[id] = nil
end
runTo(T + 1500)
dmg = reg.onHealthChange(b, stay, -500, COMBAT_FIREDAMAGE, 0, 0)
eq(dmg, -500, "hurt again after the wardstones")
-- the channel: kill the totem, no hit
stay.hp, walker.hp = 10000, 10000
hits = {}
runTo(15300)
check(f.channel ~= nil and f.channel.totem ~= nil, "the channel raised a totem")
creatures[f.channel.totem] = nil
runTo(15300 + 9000)
local chHit = false
for _, h in ipairs(hits) do
	chHit = chHit or h.dmg == 5000
end
check(not chHit, "killing the totem stops the channel")
-- the blast: the player behind the pillar is spared
hits = {}
b.pos = {x = 200, y = 200, z = 7}
stay.pos = {x = 200, y = 205, z = 7} -- the pillar at 200,203 is between
walker.pos = {x = 205, y = 200, z = 7}
runTo(40500 + 3500)
local hid, open = false, false
for _, h in ipairs(hits) do
	hid = hid or h.target == stay.id
	open = open or h.target == walker.id
end
check(open, "the blast hits the player in view")
check(not hid, "the player behind the pillar is spared")
-- debuff stacks on the boss's own hits
cfg.profiles["test boss"].debuff = {label = "Brand", perStack = 0.1, max = 5, everyMs = 0, decayMs = 60000}
local taken = registered.ChaosBossMechTaken
local d1 = taken.onHealthChange(stay, b, -1000, COMBAT_PHYSICALDAMAGE, 0, 0)
local d2 = taken.onHealthChange(stay, b, -1000, COMBAT_PHYSICALDAMAGE, 0, 0)
check(d2 < d1, "the second hit is stronger with a stack (" .. d1 .. ", " .. d2 .. ")")
-- the mana shield part (manashield.lua): the stacks so far scale it, a hit the mana takes whole still adds a stack, and
-- the rest of a hit the mana event scaled is not scaled again
local bossShield = ChaosManaShield.providers.bossmech
local m3 = bossShield.hit(stay, b, 1000)
check(m3 == -d2 + 100, "mana shield part: the two stacks so far (" .. tostring(m3) .. ")")
bossShield.absorbed(stay, b, m3, {})
check(bossShield.hit(stay, b, 1000) == m3 + 100, "a hit the mana took whole added a stack")
ChaosManaShield.mark(stay:getId(), b:getId(), ChaosManaShield.now(), {"bossmech"})
check(taken.onHealthChange(stay, b, -500, COMBAT_PHYSICALDAMAGE, 0, 0) == -500, "the rest of a mana shield hit is left")
check(taken.onHealthChange(stay, b, -500, COMBAT_PHYSICALDAMAGE, 0, 0) < -500, "the next hit is scaled")
-- the boss dies: the fight is cleaned up
creatures[b.id] = nil
runTo(T + 500)
check(M.fights[b.id] == nil, "the fight ends with the boss")

-- the soak circle (beta 2026-10-24, a dungeon boss: "stand in the circle" and the player died standing in it). The drawn
-- tiles, the tiles that count and the hit are one set (centre and edge in, one tile past the edge out), and the hit is
-- the boss's scripted one (ChaosBossMech.scriptedHit: dungeons.lua leaves it out of its damage multiplier).
do
	cfg.profiles["soak boss"] = {label = "Soaker", size = 1, element = "holy", difficulty = 0, every = 9000, firstMs = 500,
		compensate = false,
		telegraphs = {{key = "slam", label = "Slam", kind = "circle", radius = 1, share = 0.1, hit = "x", fallback = 1,
			firstMs = 900000}},
		timed = {{key = "hymn", label = "Hymn", kind = "soak", radius = 2, total = 0.6, min = 1, missShare = 0.45,
			every = 900000, firstMs = 500, below = 1, hit = "x", fallback = 1, text = "%s sings!"}}}
	for _, c in pairs(creatures) do
		if c.player then c.pos = {x = 300, y = 300, z = 7} end
	end
	hits = {}
	effects = {}
	local seen = {}
	local realHit = doTargetCombat
	doTargetCombat = function(cid, target, ctype, mn, ...)
		seen[#seen + 1] = M.scriptedHit(Monster(cid))
		return realHit(cid, target, ctype, mn, ...)
	end
	local sb = make({name = "Soak Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
	local mid = make({name = "Mid", player = true, pos = {x = 200, y = 195, z = 7}, hp = 10000})
	local edge = make({name = "Edge", player = true, pos = {x = 200, y = 195, z = 7}, hp = 10000})
	local past = make({name = "Past", player = true, pos = {x = 200, y = 195, z = 7}, hp = 10000})
	local far = make({name = "Far", player = true, pos = {x = 200, y = 195, z = 7}, hp = 10000})
	local sf = M.attach(sb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
	check(sf ~= nil, "soak: attached")
	check(not M.scriptedHit(sb), "soak: not scripted outside a hit")
	runTo(T + 1500)
	local sc = sf.soakCircle
	check(sc ~= nil, "soak: the circle is planned")
	if sc then
		-- the drawn tiles are the checked tiles
		local drawn, nDrawn = {}, 0
		for _, e in ipairs(effects) do
			if e.id == CONST_ME_MAGIC_GREEN then
				drawn[e.x .. "," .. e.y] = true
			end
		end
		for _, t in ipairs(sc.tiles) do
			nDrawn = nDrawn + 1
			check(drawn[t.x .. "," .. t.y], "soak: tile " .. t.x .. "," .. t.y .. " is drawn")
		end
		check(nDrawn >= 13, "soak: a radius 2 circle has 13 tiles in the open (" .. nDrawn .. ")")
		for k in pairs(drawn) do
			local x, y = k:match("(%d+),(%d+)")
			check(sc.set[G.key(tonumber(x), tonumber(y))], "soak: nothing is drawn outside the checked set " .. k)
		end
		check(sc.set[G.key(sc.x, sc.y)], "soak: the centre is in the set")
		check(sc.set[G.key(sc.x + 2, sc.y)] and sc.set[G.key(sc.x - 2, sc.y)] and sc.set[G.key(sc.x, sc.y + 2)]
			and sc.set[G.key(sc.x, sc.y - 2)], "soak: the four edge tiles are in")
		check(sc.set[G.key(sc.x + 1, sc.y + 1)], "soak: the diagonal at 1.41 is in")
		check(not sc.set[G.key(sc.x + 2, sc.y + 1)], "soak: 2.24 away is out")
		check(not sc.set[G.key(sc.x + 3, sc.y)], "soak: one tile past the edge is out")
		mid.pos = {x = sc.x, y = sc.y, z = 7}
		edge.pos = {x = sc.x + 2, y = sc.y, z = 7}
		past.pos = {x = sc.x + 3, y = sc.y, z = 7}
		far.pos = {x = sc.x, y = sc.y, z = 8}
		for _, p in ipairs({mid, edge, past, far}) do p.hp = 10000 end
		hits = {}
		runTo(T + 15000)
		local took = {}
		for _, h in ipairs(hits) do
			took[h.target] = (took[h.target] or 0) + h.dmg
		end
		-- two soakers split the total: 0.6 / 2 of 10000 each; the others take nothing
		eq(took[mid.id], 3000, "soak: the player in the centre takes his half")
		eq(took[edge.id], 3000, "soak: the player on the edge takes his half")
		eq(took[past.id], nil, "soak: the player one tile past the edge is not hit")
		eq(took[far.id], nil, "soak: the player on another floor is not hit")
		check(#seen > 0, "soak: the hits were dealt")
		for _, v in ipairs(seen) do
			check(v == true, "soak: every hit of the mechanic is flagged scripted for the damage multipliers")
		end
		-- alone inside: the lone soaker takes 60% of his health, once, and survives
		local solo = make({name = "Solo", player = true, pos = {x = 300, y = 300, z = 7}, hp = 10000})
		for _, p in ipairs({mid, edge, past, far}) do p.pos = {x = 300, y = 300, z = 7} end
		sf.st.nextTimed[1] = T
		sf.st.busyUntil = nil
		effects, hits = {}, {}
		runTo(T + 1000)
		local sc2 = sf.soakCircle
		solo.pos = {x = sc2.x + 2, y = sc2.y, z = 7} -- on the edge
		runTo(T + 15000)
		local n, total = 0, 0
		for _, h in ipairs(hits) do
			if h.target == solo.id then n = n + 1; total = total + h.dmg end
		end
		eq(n, 1, "soak: one hit on the lone soaker")
		eq(total, 6000, "soak: the lone soaker on the edge takes 60% and lives")
		creatures[solo.id] = nil
	end
	doTargetCombat = realHit
	creatures[sb.id] = nil
	for _, p in ipairs({mid, edge, past, far}) do creatures[p.id] = nil end
	runTo(T + 500)
end

-- the engine's monster level bonus (seen in a client 2026-11-26): Vaelith the Fallen Seraph, level 1700, at difficulty 3 of
-- The Fallen Sanctum; the lone soaker of the Last Hymn stood inside and died: the engine adds config.lua
-- monsterBonusDamage (0.0015) x the level to every hit of a monster with a level, the scripted share too (x3.55). The
-- hit is now dealt without the bonus (Chaos.shareHitAmount of chaos_constants.lua), so it lands as the share.
do
	local mockChaos = Chaos
	Chaos = nil
	dofile("data/scripts/chaos/chaos_constants.lua")
	local shareHitAmount, bonus = Chaos.shareHitAmount, Chaos.MONSTER_BONUS_DAMAGE
	Chaos = mockChaos
	eq(bonus, 0.0015, "level bonus: config.lua monsterBonusDamage")
	Chaos.shareHitAmount = shareHitAmount
	cfg.profiles["hymn boss"] = {label = "Vaelith", size = 1, element = "holy", difficulty = 0, every = 9000, firstMs = 500,
		compensate = false,
		telegraphs = {{key = "slam", label = "Slam", kind = "circle", radius = 1, share = 0.1, hit = "x", fallback = 1,
			firstMs = 900000}},
		timed = {{key = "hymn", label = "Last Hymn", kind = "soak", radius = 2, total = 0.6, min = 1, missShare = 0.45,
			every = 900000, firstMs = 500, below = 1, hit = "x", fallback = 1, text = "%s sings!"}}}
	for _, c in pairs(creatures) do
		if c.player then c.pos = {x = 300, y = 300, z = 7} end
	end
	local realHit = doTargetCombat
	-- the engine: Game::combatChangeHealth adds round(value x bonus x level) for a monster attacker with a level
	doTargetCombat = function(cid, target, ctype, mn, ...)
		local a = Monster(cid)
		local lv = a and a.getMonsterLevel and a:getMonsterLevel() or 0
		if lv > 0 then
			mn = mn + math.floor(mn * bonus * lv + 0.5)
		end
		return realHit(cid, target, ctype, mn, ...)
	end
	local vb = make({name = "Hymn Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
	vb.getMonsterLevel = function() return 1700 end
	local solo = make({name = "Soloist", player = true, pos = {x = 300, y = 300, z = 7}, hp = 10575})
	hits, effects = {}, {}
	local vf = M.attach(vb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
	runTo(T + 1500)
	local vc = vf and vf.soakCircle
	check(vc ~= nil, "level bonus: the circle is planned")
	if vc then
		solo.pos = {x = vc.x, y = vc.y, z = 7}
		runTo(T + 15000)
		local total = 0
		for _, h in ipairs(hits) do
			if h.target == solo.id then total = total + h.dmg end
		end
		check(math.abs(total - 6345) <= 2, "level bonus: the lone soaker of a level 1700 boss takes 60% (" .. total .. " of 10575)")
		check(solo.hp > 0, "level bonus: and lives")
	end
	-- the helper itself: no level, a player, nothing at all
	eq(shareHitAmount(vb, 3550), 1000, "shareHitAmount: level 1700 deals 1 / 3.55")
	eq(shareHitAmount({getMonsterLevel = function() return 0 end}, 1234), 1234, "shareHitAmount: level 0 as it is")
	eq(shareHitAmount({}, 1234), 1234, "shareHitAmount: no level method (a player) as it is")
	eq(shareHitAmount(nil, 1234), 1234, "shareHitAmount: no attacker as it is")
	eq(shareHitAmount({getMonsterLevel = function() error("gone") end}, 77), 77, "shareHitAmount: a failing getter as it is")
	eq(shareHitAmount(vb, 1), 1, "shareHitAmount: at least 1")
	doTargetCombat = realHit
	creatures[vb.id] = nil
	creatures[solo.id] = nil
	runTo(T + 500)
end

-- a protection zone is never part of a fight (owner's bug, 2026-10-16: a display Mirecoil Wyrm in its closed cell
-- of the Cinderhold teleport room killed a level 8 player on the PZ carpet with Mire Spit, 20% of max health = 58)
local pzTiles = {}
function Tl:hasFlag(flag)
	return flag == TILESTATE_PROTECTIONZONE and pzTiles[self.p.x .. "," .. self.p.y] == true
end
for x = 191, 209 do
	for y = 197, 199 do
		pzTiles[x .. "," .. y] = true -- the carpet corridor
	end
end
stay.pos, walker.pos = {x = 300, y = 300, z = 7}, {x = 300, y = 300, z = 7}
hits = {}
local wyrm = make({name = "Mirecoil Wyrm", pos = {x = 200, y = 195, z = 7}, hp = 33200}) -- the cell, not PZ
local low = make({name = "Lowbie", player = true, pos = {x = 200, y = 198, z = 7}, hp = 290})
local wf = M.attach(wyrm, nil, {center = {x = 200, y = 195, z = 7}})
check(wf ~= nil, "the wyrm has its light profile")
local pzInGrid = false
for k in pairs(wf.grid.set) do
	pzInGrid = pzInGrid or pzTiles[k] == true or pzTiles[tostring(k)] == true
end
for _, t in ipairs(wf.grid.list) do
	pzInGrid = pzInGrid or pzTiles[t.x .. "," .. t.y] == true
end
check(not pzInGrid, "no PZ tile in an auto-attached arena")
runTo(T + 60000)
local lowHit = false
for _, h in ipairs(hits) do
	lowHit = lowHit or h.target == low.id
end
check(not lowHit, "a player on the PZ carpet is never hit by a telegraph")
eq(low.hp, 290, "the player on the PZ carpet keeps full health")
eq(#(low.ops or {}), 0, "no cast bar for a player in PZ")
-- off the carpet (a tile of the arena) the same wyrm does hit
low.pos = {x = 201, y = 194, z = 7}
runTo(T + 60000)
lowHit = false
for _, h in ipairs(hits) do
	lowHit = lowHit or h.target == low.id
end
check(lowHit, "off the PZ the telegraphs still land")
creatures[wyrm.id] = nil
runTo(T + 500)
-- a display monster of the hunt teleport room (hunt_teleports.lua) never gets a fight
ChaosHuntTeleports = {isDisplaySpot = function(p) return p.x == 200 and p.y == 195 and p.z == 7 end}
local shown = make({name = "Mirecoil Wyrm", pos = {x = 200, y = 195, z = 7}, hp = 33200})
check(M.attach(shown, nil, {center = {x = 200, y = 195, z = 7}}) == nil, "no fight for a display monster")
check(M.fights[shown.id] == nil, "no fight state for a display monster")
if EventCallback.onSpawn then
	shown.ev = nil
	EventCallback.onSpawn(shown, Position(200, 195, 7), false, false)
	check(not (shown.ev and shown.ev.ChaosBossMechAttach), "no auto-attach event on a display spawn")
	local loose = make({name = "Mirecoil Wyrm", pos = {x = 205, y = 190, z = 7}, hp = 33200})
	EventCallback.onSpawn(loose, Position(205, 190, 7), false, false)
	check(loose.ev and loose.ev.ChaosBossMechAttach, "a hunting wyrm elsewhere still gets its profile")
	creatures[loose.id] = nil
end
creatures[shown.id] = nil
ChaosHuntTeleports = nil

-- floor telegraphs (O549, telegraph.lua): the telegraph opens one floor mark with its tiles and time, and its sprite pulses go through
-- ChaosTelegraph.draw: to everybody (nobody near has game_telegraph), to one player (a mixed crowd) or to nobody (all have it)
do
	cfg.profiles["mark boss"] = {label = "Marker", size = 1, element = "fire", difficulty = 0, every = 900000, firstMs = 500,
		compensate = false,
		telegraphs = {{key = "slam", label = "Slam", kind = "circle", radius = 2, share = 0.1, hit = "x", fallback = 1}}}
	local mode = "all"
	local opened, closed, who = {}, {}, nil
	ChaosTelegraph = {
		open = function(id, tiles, opts)
			opened[#opened + 1] = {id = id, n = #tiles, ms = opts.ms, user = opts.user}
			return {id = id}
		end,
		draw = function(h, fn)
			check(h and h.id == opened[#opened].id, "draw gets the mark that open returned")
			if mode == "all" then
				fn(nil)
			elseif mode == "some" then
				fn(who)
			end
		end,
		effectTo = function(w, pos, name, fallback)
			effects[#effects + 1] = {x = pos.x, y = pos.y, id = fallback, who = w}
		end,
		circleTo = function() end,
		move = function() end,
		closePrefix = function(prefix) closed[#closed + 1] = prefix end,
	}
	for _, c in pairs(creatures) do
		if c.player then c.pos = {x = 300, y = 300, z = 7} end
	end
	local function run(m)
		mode = m
		opened, effects = {}, {}
		local mb = make({name = "Mark Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
		local pl = make({name = "Marked", player = true, pos = {x = 200, y = 201, z = 7}, hp = 10000})
		mb.target = pl.id
		who = pl
		local mf = M.attach(mb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
		check(mf ~= nil, "attached (" .. m .. ")")
		runTo(T + 700)
		return mb, pl
	end
	local mb, pl = run("all")
	check(#opened == 1, "one floor mark for the telegraph")
	check(opened[1] and opened[1].id == "bm:" .. mb.id .. ":1", "its id names the fight and counts the marks")
	check(opened[1] and opened[1].user == "bossMechanics", "its user key")
	check(opened[1] and opened[1].n > 5 and opened[1].ms > 500, "its tiles and its time to the hit")
	local broadcast = 0
	for _, e in ipairs(effects) do
		check(e.who == nil, "nobody has the module: the marks go to everybody")
		broadcast = broadcast + 1
	end
	check(broadcast > 0, "and they are drawn")
	creatures[mb.id] = nil
	runTo(T + 500)
	check(closed[#closed] == "bm:" .. mb.id .. ":", "the end of the fight closes its floor marks")
	mb, pl = run("some")
	local toOne = 0
	for _, e in ipairs(effects) do
		check(e.who == pl, "a mixed crowd: the marks go to the one player without the module")
		toOne = toOne + 1
	end
	check(toOne > 0, "and they are drawn for that player")
	creatures[mb.id] = nil
	runTo(T + 500)
	mb, pl = run("none")
	check(#effects == 0, "everybody near has the module: no sprite marks")
	check(#opened == 1, "but the floor mark is open")
	creatures[mb.id] = nil
	runTo(T + 500)
	-- the switch off or no room for the mark (open returns nil): the sprite marks go to everybody
	ChaosTelegraph.open = function() return nil end
	ChaosTelegraph.draw = function() check(false, "draw is not asked without a mark") end
	opened, effects = {}, {}
	mb, pl = run("all")
	local plain = 0
	for _, e in ipairs(effects) do
		check(e.who == nil, "no mark: marks for everybody")
		plain = plain + 1
	end
	check(plain > 0, "no floor mark: the sprite marks are drawn as before")
	creatures[mb.id] = nil
	runTo(T + 500)
	ChaosTelegraph = nil
end

-- O682: this engine's one-argument addHealth heals nothing, so an add with more health than the mock monster's 5000, the heal of
-- the heal adds on the boss, and a damaged boss whose health is cut by the balance factor go through Chaos.heal / setHealth
do
	cfg.profiles["heal boss"] = {label = "Healer", size = 1, element = "fire", difficulty = 0, every = 900000, firstMs = 900000,
		compensate = false,
		adds = {{at = 0.9, mode = "heal", type = "Hex Effigy", name = "Siphon", count = 2, health = 9000, perAdd = 0.01,
			text = "%s feeds!", doneText = "free"}}}
	for _, c in pairs(creatures) do
		if c.player then c.pos = {x = 300, y = 300, z = 7} end
	end
	local hb = make({name = "Heal Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
	local hp1 = make({name = "Healed", player = true, pos = {x = 200, y = 201, z = 7}, hp = 10000})
	hb.target = hp1.id
	hb.hp = 80000
	local hf = M.attach(hb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
	check(hf ~= nil, "O682: the heal boss is attached")
	runTo(T + 700)
	local siphons, hpOk = 0, true
	for id in pairs(hf.adds) do
		siphons = siphons + 1
		hpOk = hpOk and creatures[id].hp == 9000 and creatures[id].maxHp == 9000
	end
	eq(siphons, 2, "O682: two siphons")
	check(hpOk, "O682: an add made with more health than the monster had starts at its full health")
	runTo(T + 6000)
	check(hb.hp > 80000, "O682: the heal adds give the boss health (" .. tostring(hb.hp) .. ")")
	creatures[hb.id] = nil
end
do
	local name
	for n, p in pairs(cfg.profiles) do
		if p.ref and p.compensate ~= false and not name then
			name = n
		end
	end
	local prof = cfg.profiles[name]
	local ref = {}
	for k, v in pairs(prof.ref) do
		ref[k] = v
	end
	local b0 = G.balance(prof, ref)
	check(b0.hpMult < 1, "O682: the compensating profile cuts the health (" .. tostring(name) .. " x" .. tostring(b0.hpMult) .. ")")
	local cb = make({name = "Comp Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
	cb.hp = 50000
	cb.mechName = name
	local cm = make({name = "Compp", player = true, pos = {x = 200, y = 201, z = 7}, hp = 10000})
	cb.target = cm.id
	local cf = M.attach(cb, name, {center = {x = 200, y = 200, z = 7}, radius = 8})
	check(cf ~= nil, "O682: the compensated fight is attached")
	check(cb.maxHp < 100000, "O682: the maximum health is cut")
	check(math.abs(cb.hp / cb.maxHp - 0.5) < 0.001, "O682: a boss at half health stays at half health (" .. cb.hp .. " / " .. cb.maxHp .. ")")
	creatures[cb.id] = nil
end

-- O683: the boss's own tiles are no safe tile. A cone starts one tile out, so the tile under a big boss next to the bot was "safe" and the bot's dodge
-- (ChaosBossMech.dangerFor) named it: a walk into the boss. The goal is a free tile now, the way to it does not lead over the boss's body.
do
	local G = ChaosBossMechCore
	local body = G.bodySet({x = 300, y = 300, z = 7}, 2)
	local n = 0
	for _ in pairs(body) do
		n = n + 1
	end
	eq(n, 4, "bodySet: a size 2 boss stands on four tiles")
	check(body["299,299"] and body["300,299"] and body["299,300"] and body["300,300"], "bodySet: the footprint ends at the boss's position (G.footprint)")
	eq(next(G.bodySet({x = 1, y = 1, z = 7}, 1)), "1,1", "bodySet: a size 1 boss stands on one tile")
	eq(next(G.bodySet(nil, 2)), nil, "bodySet: no position, no tiles")
	cfg.profiles["cone boss"] = {label = "Coner", size = 2, element = "death", difficulty = 0, every = 90000, firstMs = 500, compensate = false,
		telegraphs = {{key = "cone", label = "Cone", kind = "cone", length = 6, spread = 2, share = 0.4, hit = "x", fallback = 1}}}
	local cb = make({name = "Cone Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
	local bot = make({name = "Bot", player = true, pos = {x = 200, y = 201, z = 7}, hp = 10000})
	cb.target = bot.id
	local cf = M.attach(cb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
	check(cf ~= nil, "cone: attached")
	runTo(T + 1000)
	local d = M.dangerFor(cb.id, bot.pos)
	check(d ~= nil and d.marked["200,201"], "cone: the bot stands in the cone")
	check(d ~= nil and d.goal ~= nil, "cone: a safe tile is named")
	if d and d.goal then
		check(not d.marked[d.goal.x .. "," .. d.goal.y], "cone: the goal is not marked")
		check(not G.bodySet(cb.pos, 2)[d.goal.x .. "," .. d.goal.y], "cone: the goal is not a tile under the boss")
	end
	creatures[cb.id] = nil
	runTo(T + 500)
end

-- O684: a party's bots ask dangerFor with their player ids: five players in one blob of marks get five different goals and ways that do not cross; a
-- caller without an id (a player's own walk, testers_boss.lua) gets the plain nearest tile as before.
do
	local G = ChaosBossMechCore
	cfg.profiles["marks boss"] = {label = "Marker", size = 1, element = "death", difficulty = 0, every = 90000, firstMs = 500, compensate = false,
		telegraphs = {{key = "marks", label = "Marks", kind = "marks", radius = 2, share = 0.4, hit = "x", fallback = 1}}}
	local mb = make({name = "Marks Boss", pos = {x = 200, y = 193, z = 7}, hp = 100000})
	local party = {}
	for i = 1, 5 do
		party[i] = make({name = "Bot" .. i, player = true, pos = {x = 199 + i, y = 200, z = 7}, hp = 10000})
	end
	mb.target = party[1].id
	local mf = M.attach(mb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
	check(mf ~= nil, "party marks: attached")
	runTo(T + 1000)
	local answers, goals, tiles = {}, {}, {}
	for i, pl in ipairs(party) do
		answers[i] = M.dangerFor(mb.id, pl.pos, pl.id)
		check(answers[i] ~= nil and answers[i].marked[pl.pos.x .. "," .. pl.pos.y], "party marks: bot " .. i .. " stands in a mark")
		local a = answers[i]
		check(a ~= nil and a.goal ~= nil and a.route ~= nil and #a.route >= 1, "party marks: bot " .. i .. " gets a goal and a way")
		if a and a.goal then
			local gk = a.goal.x .. "," .. a.goal.y
			check(not a.marked[gk], "party marks: the goal of bot " .. i .. " is unmarked")
			check(not goals[gk], "party marks: no two bots share a goal (bot " .. i .. ")")
			goals[gk] = true
			local last = a.route[#a.route]
			check(last.x == a.goal.x and last.y == a.goal.y, "party marks: the way of bot " .. i .. " ends on its goal")
			for _, t in ipairs(a.route) do
				local k = t.x .. "," .. t.y
				check(not tiles[k], "party marks: the way of bot " .. i .. " crosses no earlier bot's way at " .. k)
				for j, other in ipairs(party) do
					if j ~= i then
						check(not (other.pos.x == t.x and other.pos.y == t.y), "party marks: the way of bot " .. i .. " does not go over bot " .. j)
					end
				end
			end
			for _, t in ipairs(a.route) do
				tiles[t.x .. "," .. t.y] = true
			end
		end
	end
	-- asked again at the next look (the bots have not moved): each keeps its goal
	for i, pl in ipairs(party) do
		local again = M.dangerFor(mb.id, pl.pos, pl.id)
		check(again.goal.x == answers[i].goal.x and again.goal.y == answers[i].goal.y, "party marks: bot " .. i .. " keeps its goal at the next look")
	end
	-- without an id nothing is reserved: the plain nearest safe tile, no route
	local plain = M.dangerFor(mb.id, party[3].pos)
	check(plain.goal ~= nil and plain.route == nil, "party marks: no id, no route (the plain nearest tile)")
	-- after the hit no mark is pending: no danger, no goal
	runTo(T + 4000)
	eq(M.dangerFor(mb.id, party[1].pos, party[1].id), nil, "party marks: after the hit no danger is up")
	creatures[mb.id] = nil
	for _, pl in ipairs(party) do
		creatures[pl.id] = nil
	end
end

-- O698: the health factor is worked out for the fight's size, not for the profile's own party (the solo one): the five bots' Malgrath died in 75 s
do
	local r1 = {health = 100, dps = 10, uptime = 1, players = 1, weakDps = 8, heal = 2}
	local r5 = G.refFor(r1, 5, 400)
	eq(r5.players, 5, "O698 refFor: the size")
	eq(r5.dps, 50, "O698 refFor: the damage of that many players")
	eq(r5.weakDps, 40, "O698 refFor: the weakest damage of that many players")
	eq(r5.health, 400, "O698 refFor: the health of the size")
	eq(r5.heal, 2, "O698 refFor: the boss's heal does not grow with the party")
	eq(r1.players, 1, "O698 refFor: the profile's ref is not changed")
	local same = G.refFor(r1)
	check(same.players == 1 and same.dps == 10 and same.health == 100, "O698 refFor: no size, no change")
	local solo5 = G.refFor({health = 100, dps = 50, players = 5}, 1)
	check(solo5.players == 1 and solo5.dps == 10, "O698 refFor: a smaller size than the ref's")
	for _, name in ipairs({"ascended malgrath", "ascended vhoss", "ascended talath", "ascended varkhul"}) do
		local p = cfg.profiles[name]
		local h1 = p.ref.health
		local solo = G.balance(p, G.refFor(p.ref, 1, h1))
		for n = 2, 5 do
			local h = h1 * (1 + 0.661 * (n - 1))
			local ref = G.refFor(p.ref, n, h)
			local b = G.balance(p, ref)
			check(math.abs(b.final - b.base) / b.base < 0.005, name .. " x" .. n .. ": the kill time stays with the party's own factor ("
				.. G.clockText(b.base) .. " -> " .. G.clockText(b.final) .. ")")
			-- the solo factor on the party's fight (the old way) leaves the kill time off by its difference
			local dpsE = ref.dps - (p.ref.heal or 0) / ref.uptime
			local oldWay = h * solo.hpMult / (dpsE * (ref.uptime - b.downShare)) + b.fixed
			check(math.abs(b.hpMult - solo.hpMult) > 0.001, name .. " x" .. n .. ": the party's factor is its own ("
				.. string.format("%.4f", b.hpMult) .. " against solo " .. string.format("%.4f", solo.hpMult) .. ", the solo factor would give " .. G.clockText(oldWay) .. ")")
		end
	end
	-- the engine file: attach with a size and a health scale cuts the party's boss by the factor of that size
	local name = "ascended vhoss"
	local p = cfg.profiles[name]
	local scale = 1 + 0.662 * 4
	local pb = make({name = "Party Vhoss", pos = {x = 200, y = 200, z = 7}, hp = p.ref.health})
	local pm = make({name = "PartyMan", player = true, pos = {x = 200, y = 201, z = 7}, hp = 10000})
	pb.target = pm.id
	local want = G.balance(p, G.refFor(p.ref, 5, p.ref.health * scale)).hpMult
	local pf = M.attach(pb, name, {center = {x = 200, y = 200, z = 7}, radius = 8, size = 5, healthScale = scale})
	check(pf ~= nil, "O698: the party fight is attached")
	check(pf and math.abs(pf.hpMult - want) < 1e-9, "O698: the engine file uses the factor of five (" .. tostring(pf and pf.hpMult) .. " against " .. tostring(want) .. ")")
	local soloWant = G.balance(p, G.refFor(p.ref)).hpMult
	check(pf and math.abs(pf.hpMult - soloWant) > 0.03, "O698: and not the solo factor " .. string.format("%.4f", soloWant))
	creatures[pb.id] = nil
	creatures[pm.id] = nil
	local sb = make({name = "Solo Vhoss", pos = {x = 200, y = 200, z = 7}, hp = p.ref.health})
	local sf = M.attach(sb, name, {center = {x = 200, y = 200, z = 7}, radius = 8, size = 1, healthScale = 1})
	check(sf ~= nil and math.abs(sf.hpMult - soloWant) < 1e-9, "O698: a solo fight keeps the solo factor")
	local ob = make({name = "Old Vhoss", pos = {x = 200, y = 200, z = 7}, hp = p.ref.health})
	local of = M.attach(ob, name, {center = {x = 200, y = 200, z = 7}, radius = 8})
	check(of ~= nil and math.abs(of.hpMult - soloWant) < 1e-9, "O698: no health scale (the other systems): the profile's own ref, as before")
	creatures[sb.id] = nil
	creatures[ob.id] = nil
end

-- O704 (owner decision 2026-11-21 on O702): the five world bosses have a pocket-sized profile for the pocket fight (pocketboss.lua): the event's
-- telegraphs, adds and totems at the pocket's health, the party curve, the heal scaled to the pocket's (opts.healScale). The median class (994 a
-- second at level 300 on one boss, tools/boss_length_model.py) kills it in 300 s alone and 200 s with five
do
	local P = cfg.pocket
	check(P ~= nil and P.prefix == "pocket " and P.seconds.solo == 300 and P.seconds.party == 200 and P.players == 5, "O704: the pocket plan is in the config")
	eq(M.pocketOf("Nobody"), nil, "O704: no pocket profile for an unknown boss")
	eq(M.pocketOf(nil), nil, "O704: no name, no pocket profile")
	eq(M.pocketOf("Sangrith the Bloodmoon Herald"), nil, "O704: only the world bosses have one")
	local names = {"Kaelgor the Infernal Warlord", "Skaldra the Rime Queen", "The Rotmother", "Nyxareth the Void Archon", "Vharok the Blood Colossus"}
	for _, name in ipairs(names) do
		local key, pp = M.pocketOf(name)
		eq(key, "pocket " .. name:lower(), "O704: the key of " .. name)
		local raid = cfg.profiles[name:lower()]
		check(pp ~= nil and pp ~= raid and M.profileOf(name) == raid, "O704: " .. name .. ": the monster's own name is still the event profile")
		check(pp and pp.pocket and pp.pocket.of == name:lower(), "O704: " .. name .. ": pocket.of names the event profile")
		check(pp.ref.players == 1 and pp.ref.health == P.health and pp.ref.dps == P.dps and pp.ref.heal == P.heal and pp.ref.uptime == P.uptime,
			"O704: " .. name .. ": the ref is the pocket fight alone")
		check(pp.ref.heal <= 0.12 * P.dps, "O704: " .. name .. ": the heal is at most 12% of the median class's damage")
		check(raid.ref.heal > P.dps and pp.pocket.xmlHeal > P.dps and math.abs(pp.pocket.xmlHeal * pp.pocket.healScale - P.heal) < 0.01,
			"O704: " .. name .. ": the file's heal is above the median class's damage, the scale brings it to the pocket's")
		check(math.abs(pp.pocket.xmlHeal / raid.ref.heal - 1) < 0.05, "O704: " .. name .. ": the file's heal is the event ref's (within 5%)")
		-- the same mechanics, other sizes
		eq(#(pp.telegraphs or {}), #(raid.telegraphs or {}), "O704: " .. name .. ": the same telegraphs")
		eq(#(pp.adds or {}), #(raid.adds or {}), "O704: " .. name .. ": the same adds phases")
		eq(#(pp.timed or {}), #(raid.timed or {}), "O704: " .. name .. ": the same timed attacks")
		eq(pp.size, raid.size, "O704: " .. name .. ": the same footprint")
		local k = P.health / raid.ref.health
		for i, ph in ipairs(pp.adds or {}) do
			check(ph.health <= raid.adds[i].health * k * 1.001 + 1 and ph.health >= raid.adds[i].health * k * 0.999 - 1,
				"O704: " .. name .. ": the adds have the event's share of the fight (" .. ph.health .. " of " .. raid.adds[i].health .. ")")
			check(ph.health * (ph.count or 1) < 0.1 * P.health, "O704: " .. name .. ": the adds are under a tenth of the pocket boss")
			eq(ph.healthPerExtra, P.perExtra, "O704: " .. name .. ": the adds grow with the boss")
		end
		for i, t in ipairs(pp.timed or {}) do
			if t.totemHealth then
				check(t.totemHealth * 100 < P.health and t.totemHealth < raid.timed[i].totemHealth * k * 1.001 + 1, "O704: " .. name .. ": the totem is at the pocket's size ("
					.. t.totemHealth .. ")")
				eq(t.totemPerExtra, P.perExtra, "O704: " .. name .. ": the totem grows with the boss")
			end
		end
		-- the kill time of each size with the factor of THAT size (opts.size and opts.healthScale): 300 s alone, 200 s with five of the median class
		local last = math.huge
		for size = 1, P.players do
			local health = P.health * (1 + P.perExtra * (size - 1))
			local ref = G.refFor(pp.ref, size, health)
			local b = G.balance(pp, ref)
			check(b.hpMult > (pp.minHpMult or 0.6) + 1e-9 and b.hpMult < 1, "O704: " .. name .. " x" .. size .. ": the factor is off the floor (" .. string.format("%.4f", b.hpMult) .. ")")
			check(math.abs(b.final - b.base) / b.base < 0.01, "O704: " .. name .. " x" .. size .. ": the kill time stays ("
				.. G.clockText(b.base) .. " -> " .. G.clockText(b.final) .. ")")
			local want = size == 1 and P.seconds.solo or (size == P.players and P.seconds.party or nil)
			if want then
				check(math.abs(b.base - want) / want < 0.01, "O704: " .. name .. " x" .. size .. ": " .. want .. " s planned (" .. math.floor(b.base) .. ")")
			end
			check(b.final < last + 1e-9, "O704: " .. name .. ": a bigger party is not slower")
			last = b.final
		end
	end
	-- the engine file: attach by the pocket key with the size and the pocket's health scale cuts the boss by the factor of that fight
	local name, key = "Kaelgor the Infernal Warlord", nil
	local pp
	key, pp = M.pocketOf(name)
	local xml = 18000000
	local frac = 0.045845 -- pocketboss_config.lua world_1 with five
	local kb = make({name = name, pos = {x = 200, y = 200, z = 7}, hp = xml})
	local kp = make({name = "PocketMan", player = true, pos = {x = 200, y = 201, z = 7}, hp = 10000})
	kb.target = kp.id
	local want = G.balance(pp, G.refFor(pp.ref, 5, xml * frac)).hpMult
	local kf = M.attach(kb, key, {center = {x = 200, y = 200, z = 7}, radius = 8, partySize = 5, healthScale = frac, healScale = pp.pocket.healScale})
	check(kf ~= nil and kf.profile == pp, "O704: the pocket fight is attached with the pocket profile")
	check(kf and math.abs(kf.hpMult - want) < 1e-9, "O704: the factor is the pocket's for five (" .. tostring(kf and kf.hpMult) .. " against " .. tostring(want) .. ")")
	local eventWant = G.balance(cfg.profiles[name:lower()], G.refFor(cfg.profiles[name:lower()].ref)).hpMult
	check(kf and math.abs(kf.hpMult - eventWant) > 0.005, "O704: and not the event's factor " .. string.format("%.4f", eventWant))
	check(kb.maxHp == math.floor(xml * want), "O704: the monster's maximum is the file's x the factor")
	-- the heal: the boss's own healing defense (attacker = the boss) x healScale; a script's heal, another creature's heal, damage and a fight with no scale are left
	local rg = registered.ChaosBossMechHealth
	local healed = rg.onHealthChange(kb, kb, 30000, COMBAT_HEALING, 0, 0)
	eq(healed, math.floor(30000 * pp.pocket.healScale), "O704: the file's heal of 30,000 is " .. math.floor(30000 * pp.pocket.healScale) .. " in the pocket")
	check(healed < 30000 / 10, "O704: a tenth or less of the file's heal")
	eq((rg.onHealthChange(kb, nil, 30000, COMBAT_HEALING, 0, 0)), 30000, "O704: a heal with no attacker (the heal phase's adds) is left")
	eq((rg.onHealthChange(kb, kp, 30000, COMBAT_HEALING, 0, 0)), 30000, "O704: a heal another creature gives is left")
	eq((rg.onHealthChange(kb, kp, -700, COMBAT_FIREDAMAGE, 0, 0)), -700, "O704: damage is left")
	eq((rg.onHealthChange(kb, kb, 1, COMBAT_HEALING, 0, 0)), 1, "O704: a heal never rounds to nothing")
	creatures[kb.id] = nil
	local ob = make({name = name, pos = {x = 200, y = 200, z = 7}, hp = xml})
	local of = M.attach(ob, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
	check(of ~= nil and of.profile == cfg.profiles[name:lower()], "O704: attached by its name it is still the event fight")
	eq((rg.onHealthChange(ob, ob, 30000, COMBAT_HEALING, 0, 0)), 30000, "O704: the event boss keeps its heal")
	creatures[ob.id] = nil
	creatures[kp.id] = nil
end

-- O703: the dungeon bosses, the guild boss and the Omen guardians get the factor of their fight's size (the party health is a curve of the size,
-- not the monster's health at attach time). Seconds are the model's: G.balance final against the plan, no engine
do
	local function dungeonCurve(n) return 1 + 0.6 * (n - 1) end
	local function omenCurve(n) return 1 + 1.0 * (n - 1) end
	local gcfg = dofile("data/scripts/chaos/guildboss_config.lua")
	dofile("data/scripts/chaos/guildboss_core.lua")
	local GB = ChaosGuildBossCore
	local function guildCurve(n) return GB.healthMult(gcfg, n) end
	-- refForCurve: the ref's own party is the unit
	local r = G.refForCurve({health = 100, dps = 10, uptime = 1, players = 1}, 5, dungeonCurve)
	check(r.players == 5 and r.dps == 50 and math.abs(r.health - 340) < 1e-9, "O703 refForCurve: five of a solo ref, health x 3.4")
	local g5 = G.refForCurve({health = 3400, dps = 50, uptime = 1, players = 5}, 5, dungeonCurve)
	check(math.abs(g5.health - 3400) < 1e-9, "O703 refForCurve: the ref's own party keeps its health")
	local g1 = G.refForCurve({health = 3400, dps = 50, uptime = 1, players = 5}, 1, dungeonCurve)
	check(g1.players == 1 and math.abs(g1.health - 1000) < 1e-9 and g1.dps == 10, "O703 refForCurve: a smaller party than the ref's")
	check(G.refForCurve({health = 100, dps = 10, players = 1}, 5).health == 100, "O703 refForCurve: no curve, the ref's health")
	local function fightOf(name, opts)
		local p = cfg.profiles[name]
		local b = make({name = "O703 " .. name, pos = {x = 200, y = 200, z = 7}, hp = p.ref.health})
		opts.center, opts.radius = {x = 200, y = 200, z = 7}, 8
		local f = M.attach(b, name, opts)
		creatures[b.id] = nil
		return f, p
	end
	local function final(p, n, curve)
		local ref = G.refForCurve(p.ref, n, curve)
		return G.balance(p, ref)
	end
	-- the five generated dungeon bosses: 150 s alone, 102 s with five (the curve 1 + 0.6 (n - 1) plans it), not the 88-95 s of the solo factor
	for _, name in ipairs({"vault keeper ossrim", "ossivane the gravecage", "forgewarden kharzun", "vaelith the fallen seraph",
		"azhkarrath the chained wyrm"}) do
		local f, p = fightOf(name, {partySize = 5, healthCurve = dungeonCurve})
		local solo = G.balance(p, G.refFor(p.ref))
		local b5 = final(p, 5, dungeonCurve)
		check(f and math.abs(f.hpMult - b5.hpMult) < 1e-9, "O703 " .. name .. ": attach uses the factor of five (" .. tostring(f and f.hpMult) .. ")")
		check(math.abs(b5.final - 102) < 2, "O703 " .. name .. ": five kill it in " .. G.clockText(b5.final) .. ", the curve plans 1:42")
		check(math.abs(solo.final - 150) < 1.5, "O703 " .. name .. ": alone 2:30")
		local oldWay = (p.ref.health * dungeonCurve(5)) * solo.hpMult / (5 * p.ref.dps * math.max(0.3, p.ref.uptime - b5.downShare)) + b5.fixed
		check(oldWay < b5.final - 0.5 or math.abs(f.hpMult - solo.hpMult) < 1e-9, "O703 " .. name .. ": the solo factor had left five faster than the plan (" .. G.clockText(oldWay) .. ")")
		local s1 = fightOf(name, {partySize = 1, healthCurve = dungeonCurve})
		check(s1 and math.abs(s1.hpMult - solo.hpMult) < 1e-9, "O703 " .. name .. ": a solo run keeps the solo factor")
	end
	-- Gorvath: the ref is the party of five; a group of 1-4 had the factor of five
	do
		local name = "gorvath the banner-eater"
		local p = cfg.profiles[name]
		for n, want in pairs({[1] = 495, [2] = 495, [5] = 421}) do
			local f = fightOf(name, {partySize = n, healthCurve = guildCurve})
			local b = final(p, n, guildCurve)
			check(f and math.abs(f.hpMult - b.hpMult) < 1e-9, "O703 Gorvath x" .. n .. ": attach uses the factor of its size")
			check(math.abs(b.final - want) < 2, "O703 Gorvath x" .. n .. ": " .. string.format("%.1f", b.final) .. " s, planned " .. want)
		end
		local five = G.balance(p, G.refFor(p.ref)).hpMult
		local f1 = fightOf(name, {partySize = 1, healthCurve = guildCurve})
		check(f1 and math.abs(f1.hpMult - five) > 0.05, "O703 Gorvath x1: not the factor of five (" .. string.format("%.4f", five) .. ")")
		local f5 = fightOf(name, {partySize = 5, healthCurve = guildCurve})
		check(f5 and math.abs(f5.hpMult - five) < 1e-9, "O703 Gorvath x5: the ref's own party is unchanged")
		check(final(p, 1, guildCurve).final < gcfg.boss.enrageAt - 60, "O703 Gorvath alone is clear of the " .. gcfg.boss.enrageAt .. " s enrage")
	end
	-- the Omen guardians: Sangrith and Thalcyra do not move (the same factor at every size), Morvane's party factor is its own
	for _, name in ipairs({"sangrith the bloodmoon herald", "thalcyra the stormbound seer"}) do
		local p = cfg.profiles[name]
		local solo = G.balance(p, G.refFor(p.ref)).hpMult
		for n = 1, 5 do
			local f = fightOf(name, {partySize = n, healthCurve = omenCurve})
			check(f and math.abs(f.hpMult - solo) < 1e-9, "O703 " .. name .. " x" .. n .. ": the factor does not move")
		end
	end
	do
		local name = "morvane the hollow crown"
		local p = cfg.profiles[name]
		local solo = G.balance(p, G.refFor(p.ref)).hpMult
		local s1 = fightOf(name, {partySize = 1, healthCurve = omenCurve})
		check(s1 and math.abs(s1.hpMult - solo) < 1e-9, "O703 Morvane alone: unchanged (the floor of the profile)")
		local f5 = fightOf(name, {partySize = 5, healthCurve = omenCurve})
		check(f5 and f5.hpMult > solo + 0.01, "O703 Morvane x5: its party factor " .. string.format("%.4f", f5 and f5.hpMult or 0) .. " is above the floor " .. string.format("%.4f", solo))
	end
	-- the call sites hand the mechanics their size and curve (read from the engine files: they need a running engine to run)
	do
		local function slurp(path)
			local fh = assert(io.open(path, "rb"))
			local s = fh:read("*a")
			fh:close()
			return s
		end
		local dg, gb, rf = slurp("data/scripts/chaos/dungeons.lua"), slurp("data/scripts/chaos/guildboss.lua"), slurp("data/scripts/chaos/rift.lua")
		check(dg:find("ChaosBossMech.hint(monster, run.size or 1", 1, true) and dg:find("DIFF.partyHealth(n, cfg.party)", 1, true),
			"O703 dungeons.lua: the boss is hinted with the run's size and DIFF.partyHealth")
		check(gb:find("partySize = run.size", 1, true) and gb:find("B.healthMult(cfg, n)", 1, true),
			"O703 guildboss.lua: attach gets the group's size and B.healthMult")
		check(rf:find("R.omenHealthMult(C(), n)", 1, true) and rf:find("partySize = run.omen", 1, true),
			"O703 rift.lua: an Omen guardian's attach gets the size and R.omenHealthMult (and a rift guardian none)")
	end
	-- no curve: the profile's own ref as before (the other systems)
	do
		local name = "vault keeper ossrim"
		local f, p = fightOf(name, {})
		check(f and math.abs(f.hpMult - G.balance(p, G.refFor(p.ref)).hpMult) < 1e-9, "O703: no curve, no change")
	end
	-- the auto attach of a first think reads the hint a system left (dungeons.lua scaleMonster): the real engine path
	do
		local name = "ossivane the gravecage"
		local p = cfg.profiles[name]
		local b = make({name = "Ossivane The Gravecage", pos = {x = 200, y = 200, z = 7}, hp = p.ref.health, monster = true})
		b.isMonster = function() return true end
		M.hint(b, 5, dungeonCurve)
		check(M.hints[b.id] ~= nil, "O703 hint: stored")
		registered.ChaosBossMechAttach.onThink(b, 0)
		local f = M.fights[b.id]
		check(f and math.abs(f.hpMult - final(p, 5, dungeonCurve).hpMult) < 1e-9, "O703 hint: the first think attaches with the run's party (" .. tostring(f and f.hpMult) .. ")")
		check(M.hints[b.id] == nil, "O703 hint: used once")
		M.detach(b)
		creatures[b.id] = nil
		local c = make({name = "Ossivane The Gravecage", pos = {x = 200, y = 200, z = 7}, hp = p.ref.health})
		c.isMonster = function() return true end
		M.hint(c, 5, dungeonCurve)
		c.name = "Someone Else" -- an id that now belongs to another monster takes no hint
		registered.ChaosBossMechAttach.onThink(c, 0)
		check(M.fights[c.id] == nil, "O703 hint: a monster of another name takes none and has no profile")
		M.hints[c.id] = nil
		creatures[c.id] = nil
	end
end

-- the fight clock on the mocked engine (PR 821 review): tick -> fightPlayers / the boss's target -> G.presence -> the
-- hit scale of ChaosBossMechTaken; the channel's totem capped at totemMaxPlayers
do
	local taken2 = registered.ChaosBossMechTaken
	local savedStaff = Chaos.isStaff
	Chaos.isStaff = function(p) return p.staff == true end
	for _, c in pairs(creatures) do -- the players of the blocks before leave the arena
		if c.player then
			c.pos = {x = 300, y = 300, z = 7}
		end
	end
	cfg.profiles["clock boss"] = {label = "Clock", size = 1, element = "fire", difficulty = 0, every = 600000, firstMs = 600000,
		compensate = false, softEnrage = {at = 60, perMin = 0.5, maxMult = 2},
		timed = {{key = "pyre", label = "Pyre", kind = "channel", channelMs = 8000, every = 600000, firstMs = 600000, below = 1,
			totemType = "Hex Effigy", totemName = "Pyre", totemHealth = 100, totemPerExtra = 1.0, totemMaxPlayers = 5, share = 0.5}}}
	local cb = make({name = "Clock Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
	local p1 = make({name = "Kiter", player = true, pos = {x = 240, y = 200, z = 7}, hp = 10000})
	local cf = M.attach(cb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
	local t0 = T
	local function scaled()
		return taken2.onHealthChange(p1, cb, -1000, COMBAT_PHYSICALDAMAGE, 0, 0)
	end
	runTo(t0 + 90000)
	check(cf.st.engaged == false and not cf.st.enraged, "mocked: an idle boss does not enrage past softEnrage.at")
	eq(scaled(), -1000, "mocked: an idle boss hits unscaled")
	local gm = make({name = "Watcher", player = true, staff = true, pos = {x = 200, y = 201, z = 7}, hp = 10000})
	runTo(t0 + 95000)
	check(cf.st.engaged == false, "mocked: a staff character in the arena does not start the clock")
	p1.pos = {x = 200, y = 203, z = 7}
	runTo(t0 + 96000)
	check(cf.st.engaged == true and cf.st.t0 >= t0 + 95000, "mocked: a player entering starts the clock")
	local start = cf.st.t0
	p1.pos = {x = 212, y = 200, z = 7} -- kites the boss 12 sqm out, outside the 17 x 17 grid
	cb.target = p1.id
	runTo(start + 70000)
	check(cf.st.engaged and cf.st.enraged, "mocked: the boss's target outside the grid keeps the fight; enraged past at")
	check(scaled() < -1000, "mocked: the enraged hit is scaled")
	cb.target = nil
	p1.pos = {x = 240, y = 200, z = 7}
	runTo(T + 10000)
	check(cf.st.enraged, "mocked: a gap under resetMs keeps the enrage")
	runTo(T + 6000)
	check(cf.st.engaged == false and not cf.st.enraged, "mocked: nobody for resetMs (15 s): the fight resets")
	eq(scaled(), -1000, "mocked: after the wipe the hit is unscaled again")
	M.detach(cb)
	creatures[cb.id], creatures[gm.id] = nil, nil
	-- a world boss style opt out: resetMs = false keeps the event's clock
	local wb = make({name = "Clock Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
	local wf = M.attach(wb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8, resetMs = false})
	runTo(T + 70000)
	check(wf.st.enraged, "mocked: resetMs = false keeps the clock from the attach")
	M.detach(wb)
	creatures[wb.id] = nil
	-- seven players: the channel's totem counts five
	local crowd = {}
	for i = 1, 7 do
		crowd[i] = make({name = "Crowd" .. i, player = true, pos = {x = 196 + i, y = 204, z = 7}, hp = 10000})
	end
	cfg.profiles["clock boss"].timed[1].firstMs = 2000
	local tb = make({name = "Clock Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
	local tf = M.attach(tb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
	runTo(T + 2600)
	local totem = tf.channel and tf.channel.totem and Monster(tf.channel.totem)
	check(totem ~= nil and tf.st.players == 7, "mocked: the channel raised its totem with 7 players")
	eq(totem and totem:getMaxHealth(), 500, "mocked: the totem counts at most totemMaxPlayers (5)")
	M.detach(tb)
	creatures[tb.id], creatures[p1.id] = nil, nil
	for _, c in ipairs(crowd) do
		creatures[c.id] = nil
	end
	cfg.profiles["clock boss"] = nil
	Chaos.isStaff = savedStaff
end

-- O1188: a soak one player may take alone (min = 1) costs a lone player less inside the circle than ignoring it
do
	local found = 0
	-- a fresh load: the profiles this file adds to cfg are left out
	for name, p in pairs(dofile("data/scripts/chaos/boss_mechanics_config.lua").profiles) do
		for _, m in ipairs(p.timed or {}) do
			if m.kind == "soak" and (m.min or 1) == 1 then
				found = found + 1
				check(m.total < m.missShare, string.format("%s, %s: alone inside takes %d%%, ignoring takes %d%%", name, m.label,
					math.floor(m.total * 100 + 0.5), math.floor(m.missShare * 100 + 0.5)))
			end
		end
	end
	check(found == 5, "the solo soaks were found (" .. found .. ")")
end

-- O1352: the kind "shot": shots that cross the marked tiles one by one after the warning
do
	local grid = G.boxGrid({x = 100, y = 100, z = 7}, 10)
	local function shape(spec, ctx)
		spec.kind = "shot"
		ctx.grid, ctx.boss = grid, {x = 100, y = 100, z = 7}
		return G.shape(G.scaleShape(spec, ctx.size or 1), ctx)
	end
	local tiles, info = shape({length = 6, stepMs = 200}, {target = {x = 103, y = 100}, rand = function() error("an aimed shot draws no number") end})
	eq(#tiles, 6, "shot: one lane of six tiles")
	check(G.tileSet(tiles)[G.key(106, 100)] and not G.tileSet(tiles)[G.key(100, 100)], "shot: through the target, not on the boss")
	eq(info.passes[G.key(103, 100)], 600, "shot: on the third tile after three steps")
	eq(info.travel, 1200, "shot: over after six")
	eq(G.travelMs({kind = "shot", length = 6, stepMs = 200}), 1200, "shot: the time the cadence leaves")
	eq(G.travelMs({kind = "line", length = 6}), 0, "shot: no other kind takes any")
	_, info = shape({count = 3, onPlayers = 3, length = 6}, {size = 2, target = {x = 104, y = 97},
		players = {{x = 104, y = 97}, {x = 95, y = 100}}, rand = function() return 1 end})
	eq(#info.lanes, 3, "shot: three shots")
	check(info.lanes[1].x == 100 and info.lanes[1].y == 99 and info.lanes[1].dx == 4 and info.lanes[1].dy == -2, "shot: the target first, from the nearest tile of the body")
	check(info.lanes[2].x == 99 and info.lanes[2].dx == -4, "shot: then the other player, each once")
	check(info.lanes[3].dx == 0 and info.lanes[3].dy == -1, "shot: the rest along the eight ways")
	_, info = shape({count = 8, onPlayers = 0}, {rand = function() error("all eight ways need no number") end})
	eq(#info.lanes, 8, "shot: all eight ways")

	local shots = {}
	for name, p in pairs(dofile("data/scripts/chaos/boss_mechanics_config.lua").profiles) do
		for _, t in ipairs(p.telegraphs or {}) do
			if t.kind == "shot" then
				shots[#shots + 1] = name
			end
		end
	end
	check(#shots >= 4, "shot: four bosses use it (" .. #shots .. ")")

	-- on the mocked engine
	function Pos:sendDistanceEffect() end
	dofile("data/scripts/chaos/walkshot.lua")
	for _, c in pairs(creatures) do
		if c.player then
			c.pos = {x = 300, y = 300, z = 7}
		end
	end
	cfg.profiles["shot boss"] = {label = "Shooter", size = 1, element = "fire", difficulty = 0, every = 9000, firstMs = 1000, compensate = false,
		telegraphs = {{key = "bolt", label = "Bolt", kind = "shot", length = 8, stepMs = 200, share = 0.4, hit = "x", fallback = 1}}}
	local function begin()
		hits = {}
		local sb = make({name = "Shot Boss", pos = {x = 200, y = 200, z = 7}, hp = 100000})
		local a = make({name = "Near", player = true, pos = {x = 202, y = 200, z = 7}, hp = 10000})
		local c = make({name = "Far", player = true, pos = {x = 206, y = 200, z = 7}, hp = 10000})
		sb.target = a.id
		local t0 = T
		M.attach(sb, nil, {center = {x = 200, y = 200, z = 7}, radius = 8})
		runTo(t0 + 1000)
		return sb, a, c, t0 + 1000 + G.warnMs(cfg.profiles["shot boss"].telegraphs[1], 0)
	end
	local function took(p)
		local n = 0
		for _, h in ipairs(hits) do
			n = n + (h.target == p.id and 1 or 0)
		end
		return n
	end
	local sb, a, c, go = begin()
	check(M.dangerFor(sb.id, a.pos) ~= nil and M.dangerFor(sb.id, a.pos).marked[G.key(206, 200)], "shot: the testers read the warned tiles")
	runTo(go + 300)
	eq(took(a), 0, "shot: launched, not there yet")
	runTo(go + 450)
	eq(took(a), 1, "shot: hit when it arrives")
	eq(a.hp, 6000, "shot: the share of the row")
	local d = M.dangerFor(sb.id, a.pos)
	local ahead = M.dangerFor(sb.id, c.pos)
	check(ahead and ahead.left == 1200 - 450 and ahead.goal ~= nil, "shot: a bot ahead of it knows its time and a way out")
	check(d and not d.marked[G.key(202, 200)] and d.marked[G.key(206, 200)], "shot: behind it the floor is free, ahead it is not")
	c.pos = {x = 206, y = 201, z = 7}
	runTo(go + 3000)
	eq(took(c), 0, "shot: the far player had time to step aside")
	local tally = M.tallyFor(sb.id)
	check(tally.fired == 1 and tally.exposed == 2 and tally.taken == 1, "shot: counted once")
	eq((select(2, ChaosShots.count())), 0, "shot: none left")
	check(M.dangerFor(sb.id, a.pos) == nil, "shot: the danger is over")
	creatures[a.id], creatures[c.id], creatures[sb.id] = nil, nil, nil
	runTo(T + 500)

	-- the boss dies, the fight is detached: nothing flies on
	sb, a, c, go = begin()
	runTo(go + 100)
	eq((select(2, ChaosShots.count())), 1, "shot: in the air")
	creatures[sb.id] = nil
	runTo(go + 3000)
	eq(#hits, 0, "shot: a dead boss hits nobody")
	eq((select(2, ChaosShots.count())), 0, "shot: and leaves none")
	creatures[a.id], creatures[c.id] = nil, nil
	sb, a, c, go = begin()
	runTo(go + 100)
	M.detach(sb)
	eq((select(2, ChaosShots.count())), 0, "shot: a closed fight ends them at once")
	creatures[a.id], creatures[c.id], creatures[sb.id] = nil, nil, nil
	runTo(T + 500)

	-- the switch off: the whole mark strikes at once
	ChaosShotConfig.enabled = false
	sb, a, c, go = begin()
	runTo(go + 50)
	check(took(a) == 1 and took(c) == 1, "shot off: the mark strikes at once")
	runTo(go + 400)
	check(M.dangerFor(sb.id, a.pos) == nil, "shot off: and is over")
	ChaosShotConfig.enabled = true
	M.detach(sb)
	creatures[a.id], creatures[c.id], creatures[sb.id] = nil, nil, nil
	cfg.profiles["shot boss"] = nil
end

print(string.format("boss_mechanics_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
