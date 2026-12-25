-- Run from the server/ folder: luajit tests/invasion_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- Pure invasion and world event logic (invasion_core.lua + invasion_config.lua): schedule and the random daily
-- invasion, wave planning and scaling, the boss, spawn edges, the breach meter, the outcome, contribution shares and
-- rewards, the occupation timer, the Victory buff, the world event rotation and the HUD message.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

local cfg = dofile("data/scripts/chaos/invasion_config.lua")
dofile("data/scripts/chaos/invasion_core.lua")
local I = ChaosInvasionCore

local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function near(a, b, eps, what)
	ok(math.abs(a - b) <= (eps or 1e-9), what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

local function T(y, mo, d, h, mi)
	return ChaosTimezone.time({year = y, month = mo, day = d, hour = h or 0, min = mi or 0, sec = 0})
end

-- ------------------------------------------------------------------ config sanity
do
	local keys = {}
	for _, a in ipairs(cfg.areas) do
		ok(not keys[a.key], "unique area key " .. a.key)
		keys[a.key] = true
		ok(a.from.x <= a.to.x and a.from.y <= a.to.y, a.key .. " rectangle")
		ok(I.inArea({x = a.target.x, y = a.target.y, z = a.target.z or a.z}, a), a.key .. " target inside the area")
		ok(a.level > 0, a.key .. " level")
	end
	for key, f in pairs(cfg.factions) do
		ok(#f.monsters >= 3, key .. " has monsters")
		ok(#f.bosses >= 1, key .. " has a boss")
	end
	ok(#I.invasionAreas(cfg) >= 3, "at least 3 invasion areas enabled")
end

-- ------------------------------------------------------------------ lcg
do
	local a, b = I.lcg(42), I.lcg(42)
	for _ = 1, 20 do
		eq(a(1, 1000), b(1, 1000), "lcg deterministic")
	end
	local r = I.lcg(7)
	for _ = 1, 200 do
		local v = r(3, 5)
		ok(v >= 3 and v <= 5, "lcg range")
	end
	local f = r()
	ok(f >= 0 and f < 1, "lcg fraction")
end

-- ------------------------------------------------------------------ schedule
do
	local c = {areas = cfg.areas, factions = cfg.factions, random = {chance = 0},
		schedule = {{weekdays = {4}, hour = 19, minute = 30, area = "cinderhold", faction = "orcs"}}}
	-- 2026-10-07 is a Wednesday (wday 4)
	local wed = T(2026, 10, 7, 12)
	eq(ChaosTimezone.date("*t", wed).wday, 4, "test day is a Wednesday")
	local s = I.scheduledStarts(c, wed, wed + 7 * 86400)
	eq(#s, 1, "one start a week")
	eq(s[1].at, T(2026, 10, 7, 19, 30), "Wednesday 19:30")
	eq(#I.scheduledStarts(c, T(2026, 10, 7, 19, 31), T(2026, 10, 13, 0)), 0, "none until next Wednesday")
	-- every day when weekdays is nil
	c.schedule = {{hour = 8, minute = 0}}
	eq(#I.scheduledStarts(c, T(2026, 10, 1, 0), T(2026, 10, 8, 0)), 7, "daily entry: 7 in a week")
	-- one-off entry
	c.schedule = {{at = wed + 600, area = "thornmere"}}
	local once = I.scheduledStarts(c, wed, wed + 3600)
	eq(#once, 1, "one-off start")
	eq(once[1].source, "once", "one-off source")
	-- resolve: fixed keys and deterministic random picks
	local ak, fk = I.resolve(cfg, wed, "cinderhold", "undead")
	eq(ak, "cinderhold", "resolve fixed area")
	eq(fk, "undead", "resolve fixed faction")
	local a1, f1 = I.resolve(cfg, wed + 999, "random", "random")
	local a2, f2 = I.resolve(cfg, wed + 999, "random", "random")
	eq(a1, a2, "random area deterministic")
	eq(f1, f2, "random faction deterministic")
	ok(I.areaByKey(cfg, a1).enabled ~= false, "random area is an enabled one")
	local seen = {}
	for k = 1, 200 do
		local a = I.resolve(cfg, wed + k * 3600, "random")
		seen[a] = true
		ok(a ~= "mirewake", "disabled area never picked")
	end
	local n = 0
	for _ in pairs(seen) do
		n = n + 1
	end
	ok(n >= 3, "random picks spread over the areas")
	-- an area's own faction list is respected
	local c2 = {areas = {{key = "x", name = "X", level = 50, from = {x = 0, y = 0}, to = {x = 10, y = 10}, z = 7,
		target = {x = 5, y = 5}, factions = {"orcs"}}}, factions = cfg.factions}
	for k = 1, 30 do
		local _, f = I.resolve(c2, k * 77, "x", "random")
		eq(f, "orcs", "area faction list")
	end
	eq(I.resolve(c2, 1, "nope"), "x", "unknown area falls back to a random one")
end

do -- random daily invasion
	local c = {areas = cfg.areas, factions = cfg.factions, schedule = {},
		random = {chance = 100, fromHour = 12, toHour = 23, minGapMinutes = 90, salt = 5}}
	local day = T(2026, 10, 8, 9)
	local r1, r2 = I.randomStart(c, day), I.randomStart(c, day + 3 * 3600)
	ok(r1 ~= nil, "chance 100: an invasion every day")
	eq(r1.at, r2.at, "same day -> same time (a restart does not re-roll)")
	local h = ChaosTimezone.date("*t", r1.at).hour
	ok(h >= 12 and h < 23, "between fromHour and toHour")
	c.random.chance = 0
	eq(I.randomStart(c, day), nil, "chance 0: none")
	c.random.chance = 35
	local count = 0
	for d = 0, 199 do
		if I.randomStart(c, T(2026, 1, 1, 12) + d * 86400) then
			count = count + 1
		end
	end
	ok(count > 40 and count < 110, "about 35% of the days: " .. count)
	-- kept away from a scheduled start
	c.random.chance = 100
	c.schedule = {{hour = 17, minute = 0}}
	for d = 0, 30 do
		local r = I.randomStart(c, T(2026, 3, 1, 12) + d * 86400)
		if r then
			local hm = ChaosTimezone.date("*t", r.at)
			local minutes = math.abs((hm.hour * 60 + hm.min) - 17 * 60)
			ok(minutes >= 90, "random start 90 minutes from the scheduled one")
		end
	end
	-- full hours: the shipped rule (never on a Saturday, never within minGapMinutes of a scheduled one)
	local own = dofile("data/scripts/chaos/invasion_config.lua")
	c.schedule, c.random = own.schedule, {chance = 100, hours = own.random.hours, skipWeekdays = own.random.skipWeekdays,
		minGapMinutes = own.random.minGapMinutes, salt = own.random.salt}
	local at = {}
	for d = 0, 60 do
		local r = I.randomStart(c, T(2026, 5, 1, 12) + d * 86400)
		local w = ChaosTimezone.date("*t", T(2026, 5, 1, 12) + d * 86400).wday
		eq(r ~= nil, w ~= 7, "a surprise on every day but Saturday")
		if r then
			local hm = ChaosTimezone.date("*t", r.at)
			eq(hm.min, 0, "on the full hour")
			ok(hm.hour == 22 or (hm.hour == 19 and w ~= 1 and w ~= 4), "19:00 only without a scheduled invasion")
			at[hm.hour] = true
		end
	end
	ok(at[19] and at[22], "both hours are used")
	c.random = {chance = 100, fromHour = 12, toHour = 23, minGapMinutes = 90, salt = 5}
	-- avoidHours
	c.schedule = {}
	c.random.avoidHours = {15, 21}
	for d = 0, 60 do
		local r = I.randomStart(c, T(2026, 5, 1, 12) + d * 86400)
		if r then
			local hm = ChaosTimezone.date("*t", r.at).hour
			ok(hm ~= 15 and hm ~= 21, "avoid the world boss hours")
		end
	end
	-- upcoming: sorted, resolved, random ones marked secret
	c.schedule = {{weekdays = {1, 2, 3, 4, 5, 6, 7}, hour = 10, minute = 0, area = "cinderhold", faction = "demons"}}
	local up = I.upcoming(c, T(2026, 10, 8, 0), 3 * 86400)
	ok(#up >= 3, "upcoming lists the scheduled ones")
	for k = 2, #up do
		ok(up[k - 1].at <= up[k].at, "upcoming sorted")
	end
	local secret, plain = 0, 0
	for _, s in ipairs(up) do
		ok(s.areaKey ~= nil and s.factionKey ~= nil, "upcoming resolved")
		if s.secret then
			secret = secret + 1
		else
			plain = plain + 1
		end
	end
	ok(secret >= 1 and plain >= 3, "random ones are secret")
end

-- ------------------------------------------------------------------ roster and scaling
do
	local orcs = cfg.factions.orcs
	local r = I.roster(orcs, 20, cfg.scaling)
	for _, m in ipairs(r) do
		ok(m.level >= 7 and m.level <= 25, "roster in [0.35, 1.25] x 20: " .. m.name)
	end
	for k = 2, #r do
		ok(r[k - 1].level <= r[k].level, "roster sorted by level")
	end
	-- area far above the faction: the closest ones
	local high = I.roster(orcs, 900, cfg.scaling)
	eq(#high, 3, "minTypes when nothing fits")
	eq(high[#high].name, "Orc Warlord", "the strongest is kept")
	local s = I.scale(50, 100, cfg.scaling)
	near(s.hp, 2, 1e-9, "hp x2 at double level")
	near(s.dmg, 2 ^ 0.4, 1e-9, "damage x 2^0.4")
	near(s.xp, 2 ^ 0.8, 1e-9, "experience x2^0.8")
	local cap = I.scale(10, 1000, cfg.scaling)
	eq(cap.hp, cfg.scaling.maxHp, "hp clamped")
	eq(cap.dmg, cfg.scaling.maxDmg, "damage clamped")
	local low = I.scale(100, 10, cfg.scaling)
	eq(low.hp, cfg.scaling.minMult, "weaker area: at least minMult")
	eq(I.playerFactor(1, cfg.players), 1, "1 player x1")
	near(I.playerFactor(5, cfg.players), 1.6, 1e-9, "5 players x1.6")
	eq(I.playerFactor(100, cfg.players), cfg.players.maxFactor, "player factor capped")
	eq(I.playerFactor(0, cfg.players), 1, "0 players counts as 1")
	local t1, t5 = I.tierChances(1, cfg.tiers), I.tierChances(5, cfg.tiers)
	-- the numbers of the config may move (Forge, O1150): the rule is what is held here
	for _, k in ipairs({"magic", "rare", "legendary"}) do
		eq(t1[k], cfg.tiers[k][1], "wave 1 " .. k)
		eq(t5[k], cfg.tiers[k][1] + 4 * cfg.tiers[k][2], "wave 5 " .. k)
	end
	t5 = I.tierChances(5, {magic = {10, 4}, rare = {2, 2}, legendary = {0, 1}})
	eq(t5.magic .. " " .. t5.rare .. " " .. t5.legendary, "26 10 4", "10 + 4 x 4, 2 + 4 x 2, 4 x 1")
	local rng = I.lcg(3)
	local tiers = {normal = 0, magic = 0, rare = 0, legendary = 0}
	for _ = 1, 10000 do
		local tt = I.rollTier(t5, rng)
		tiers[tt] = tiers[tt] + 1
	end
	ok(tiers.legendary > 300 and tiers.legendary < 500, "legendary about 4%: " .. tiers.legendary)
	ok(tiers.magic > 2300 and tiers.magic < 2900, "magic about 26%: " .. tiers.magic)
end

-- ------------------------------------------------------------------ waves and the boss
do
	local area = I.areaByKey(cfg, "cinderhold")
	local faction = cfg.factions.undead
	local rng = I.lcg(11)
	local total = 0
	local firstLevels, lastLevels = 0, 0
	for i = 1, cfg.waves.count do
		local w = I.planWave(cfg, area, faction, i, 1, rng)
		eq(w.count, cfg.waves.base + cfg.waves.perWave * (i - 1), "wave " .. i .. " size (1 player)")
		local inPacks = 0
		for _, p in ipairs(w.packs) do
			ok(#p.monsters >= 1 and #p.monsters <= cfg.waves.packSize[2], "pack size")
			inPacks = inPacks + #p.monsters
			for _, m in ipairs(p.monsters) do
				ok(m.scale and m.scale.hp > 0, "monster scaled")
				if i == 1 then
					firstLevels = firstLevels + m.level
				elseif i == cfg.waves.count then
					lastLevels = lastLevels + m.level
				end
			end
		end
		eq(inPacks, w.count, "every monster in a pack")
		total = total + w.count
	end
	local wv = cfg.waves
	eq(total, wv.count * wv.base + wv.perWave * wv.count * (wv.count - 1) / 2, "the invaders of every wave")
	ok(lastLevels / (wv.base + wv.perWave * (wv.count - 1)) > firstLevels / wv.base, "later waves are stronger")
	local big = I.planWave(cfg, area, faction, 1, 5, rng)
	eq(big.count, math.floor(wv.base * 1.6 + 0.5), "5 players: x1.6")
	local boss = I.planBoss(cfg, area, faction, 1)
	eq(boss.name, "Sanguidrake", "boss below the area level")
	eq(boss.rename, "Sanguidrake the Unburied", "boss renamed")
	eq(boss.health, cfg.boss.hpPerLevel * area.level, "boss health = hpPerLevel x level")
	ok(boss.dmg >= cfg.boss.minMult and boss.dmg <= cfg.boss.maxDmg, "boss damage scaled")
	local high = I.planBoss(cfg, {level = 400}, faction, 3)
	eq(high.name, "The Ashen Count", "higher area -> stronger boss")
	eq(high.health, math.floor(cfg.boss.hpPerLevel * 400 * 1.3), "boss health x player factor")
	local low = I.planBoss(cfg, {level = 5}, cfg.factions.minotaurs, 1)
	eq(low.name, "Ironbrow", "no boss low enough -> the lowest")
	eq(low.health, cfg.boss.minHealth, "boss health at least minHealth")
	eq(I.planBoss(cfg, area, {bosses = {}}, 1), nil, "faction without boss")
end

-- ------------------------------------------------------------------ spawn edges and areas
do
	local area = {from = {x = 100, y = 200}, to = {x = 120, y = 230}, z = 7, target = {x = 110, y = 215}}
	local pts = I.edgePoints(area, I.lcg(5), 2)
	ok(#pts > 0, "edge points")
	local seen = {}
	for _, p in ipairs(pts) do
		local onBorder = p.x <= 101 or p.x >= 119 or p.y <= 201 or p.y >= 229
		ok(onBorder, "edge point on the border " .. p.x .. "," .. p.y)
		ok(I.inArea(p, area), "edge point inside")
		local k = p.x .. ":" .. p.y
		ok(not seen[k], "no duplicate edge point")
		seen[k] = true
	end
	-- perimeter 2 rows deep: outer ring 21x31 -> 100, inner ring 19x29 -> 92
	eq(#pts, 192, "edge point count")
	local north = I.edgePoints(area, I.lcg(5), 1, {"north"})
	eq(#north, 21, "north edge only")
	for _, p in ipairs(north) do
		eq(p.y, 200, "north row")
	end
	ok(I.inArea({x = 100, y = 200, z = 7}, area), "corner inside")
	ok(not I.inArea({x = 99, y = 200, z = 7}, area), "outside")
	ok(not I.inArea({x = 110, y = 210, z = 6}, area), "other floor")
	ok(I.inArea({x = 95, y = 200, z = 7}, area, 5), "margin")
	area.exclude = {{105, 205, 110, 210}}
	ok(I.excluded({x = 107, y = 207}, area), "excluded rectangle")
	ok(not I.excluded({x = 111, y = 207}, area), "outside excluded rectangle")
end

-- ------------------------------------------------------------------ wave pacing, breach, outcome
do
	local w = cfg.waves
	local st = {wave = 0, waves = 5, startedAt = 1000, firstWaveAt = 1030}
	ok(not I.nextWaveDue(st, 1029, w), "first wave waits")
	ok(I.nextWaveDue(st, 1030, w), "first wave due")
	st.wave, st.waveSize, st.waveAlive, st.waveAt = 1, 10, 5, 1030
	ok(not I.nextWaveDue(st, 1100, w), "half the wave alive: wait")
	st.waveAlive = 2
	ok(I.nextWaveDue(st, 1100, w), "25% left: next wave")
	st.waveAlive = 8
	ok(I.nextWaveDue(st, 1030 + w.maxWaveSeconds, w), "maxWaveSeconds: next wave")
	st.wave = 5
	ok(not I.nextWaveDue(st, 99999, w), "no wave after the last")

	local b = cfg.breach
	near(I.breachStep(0, 1, false, 1, b), 0.25, 1e-9, "one invader +0.25/s")
	near(I.breachStep(0, 3, false, 1, b), 0.75, 1e-9, "three invaders +0.75/s")
	near(I.breachStep(0, 20, false, 1, b), 1.5, 1e-9, "capped at 1.5/s")
	near(I.breachStep(0, 0, true, 1, b), 1.0, 1e-9, "the boss counts 4")
	near(I.breachStep(10, 0, false, 1, b), 9.75, 1e-9, "decay")
	eq(I.breachStep(0.1, 0, false, 1, b), 0, "not below 0")
	eq(I.breachStep(99.5, 20, false, 1, b), 100, "not above 100")
	-- 5 invaders at the gate: 1.25 per second -> 80 s to fall
	local m, s = 0, 0
	while m < 100 do
		m = I.breachStep(m, 5, false, 1, b)
		s = s + 1
	end
	eq(s, 80, "5 invaders breach in 80 s")

	local run = {breach = 10, wave = 3, waves = 5, alive = 4, endsAt = 2000, bossSpawned = false}
	eq(I.outcome(run, 1500), nil, "running")
	run.breach = 100
	eq(I.outcome(run, 1500), "breach", "breach")
	run.breach = 10
	eq(I.outcome(run, 2000), "time", "time up")
	run.wave, run.alive, run.bossSpawned, run.bossAlive = 5, 0, true, false
	eq(I.outcome(run, 1500), "win", "all slain: win")
	run.bossAlive = true
	eq(I.outcome(run, 1500), nil, "boss alive: not yet")
	run.bossAlive, run.alive = false, 1
	eq(I.outcome(run, 1500), nil, "an invader left: not yet")
	-- the rout (beta 2026-10-20: invaders left with the warlord dead held the event open until the time ran out)
	local rout = cfg.rout
	ok(rout and rout.seconds > 0, "rout configured")
	eq(I.outcome(run, 1500, rout), nil, "warlord down, no time of the rout known yet: running")
	run.bossDownAt = 1500
	eq(I.outcome(run, 1500 + rout.seconds - 1, rout), nil, "the rout runs")
	eq(I.outcome(run, 1500 + rout.seconds, rout), "win", "the rest flee: win")
	eq(I.outcome(run, 2000, rout), "win", "time up with the warlord down: win")
	eq(I.outcome(run, 2000), "time", "without the rout rule: the old defeat")
	run.bossAlive = true
	eq(I.outcome(run, 2000, rout), "time", "time up with the warlord alive: defeat")
	run.bossAlive, run.breach = false, 100
	eq(I.outcome(run, 1600, rout), "breach", "the breach beats the rout")
end

-- ------------------------------------------------------------------ the invaders that still count (I.sweep)
do
	local area = {from = {x = 100, y = 100, z = 7}, to = {x = 140, y = 140, z = 7}}
	local target = {x = 120, y = 120, z = 7}
	local s = cfg.stragglers
	local invaders = {
		[1] = {wave = 5}, -- fighting near the target
		[2] = {wave = 5}, -- removed by another script
		[3] = {wave = 4}, -- a summon now (tamed)
		[4] = {wave = 5}, -- one floor down
		[5] = {wave = 5}, -- far outside the area
		[6] = {wave = 5, stuckSince = 1000, lastHitAt = 0}, -- stuck behind a wall, nobody hits it
		[7] = {wave = 5, stuckSince = 1000, lastHitAt = 1025}, -- stuck but a player hits it: stays
		[8] = {wave = 5, boss = true}, -- the warlord, despawned
		[9] = {wave = 5, stuckSince = 1000} -- stuck but has a target: fighting, stays
	}
	local world = {
		[1] = {pos = {x = 121, y = 120, z = 7}},
		[3] = {pos = {x = 110, y = 110, z = 7}, master = true},
		[4] = {pos = {x = 120, y = 120, z = 8}},
		[5] = {pos = {x = 160, y = 120, z = 7}},
		[6] = {pos = {x = 101, y = 101, z = 7}},
		[7] = {pos = {x = 102, y = 101, z = 7}},
		[9] = {pos = {x = 103, y = 101, z = 7}, target = true}
	}
	local res = I.sweep(invaders, function(id) return world[id] end, {now = 1040, wave = 5, target = target, area = area}, s)
	eq(table.concat(res.gone, ","), "2,3,8", "gone: removed, summon, despawned warlord")
	eq(table.concat(res.strays, ","), "4,5,6", "strays: other floor, outside, stuck and idle")
	eq(res.alive, 6, "alive: the ones that exist and fight for the horde")
	eq(res.waveAlive, 6, "wave 5 alive")
	ok(res.bossGone, "the warlord is gone")
	eq(invaders[2].wave, 5, "the sweep changes nothing itself")
	res = I.sweep(invaders, function(id) return world[id] end, {now = 1020, wave = 5, target = target, area = area}, s)
	eq(table.concat(res.strays, ","), "4,5", "stuck for 20 s only: not yet a stray")
	res = I.sweep({}, function() return nil end, {now = 1, wave = 1, target = target, area = area}, s)
	eq(res.alive, 0, "nothing to count")
	-- the old symptom: ten invaders gone without a death event -> 0 left, the event can be won
	local ten = {}
	for i = 1, 10 do
		ten[i] = {wave = 5}
	end
	res = I.sweep(ten, function() return nil end, {now = 1, wave = 5, target = target, area = area}, s)
	eq(#res.gone, 10, "ten gone")
	eq(res.alive, 0, "0 left")
	local hud = I.hud({phase = "running", planned = 20, slain = 10, gone = 10, alive = 0}, 1, {}, nil, cfg)
	eq(hud.progress, 100, "the progress counts the gone ones")
end

-- ------------------------------------------------------------------ contribution, shares, rewards
do
	local c = {}
	I.credit(c, 1, "Alice", "damage", 9000)
	I.credit(c, 2, "Bob", "damage", 3000)
	I.credit(c, 2, "Bob", "kills", 4)
	I.credit(c, 3, "Cleric", "healing", 5000)
	I.credit(c, 4, "Afk", "damage", 10)
	eq(I.credit(c, 5, "X", "damage", 0), nil, "no credit for 0")
	eq(c[2].kills, 4, "kills counted")
	local w = cfg.contribution
	local unit = 1000 -- average invader health: a kill = 250 points
	eq(I.score(c[2], w, unit), 3000 + 4 * 250, "score: damage + kills x 0.25 x unit")
	eq(I.score(c[3], w, unit), 3000, "healing x 0.6")
	local list, total = I.shares(c, w, unit, 100)
	eq(#list, 3, "below minPoints left out")
	eq(total, 9000 + 4000 + 3000, "total of the eligible")
	eq(list[1].name, "Alice", "rank 1")
	eq(list[2].name, "Bob", "rank 2")
	eq(list[3].name, "Cleric", "the healer is rewarded")
	near(list[1].share, 9000 / 16000, 1e-9, "share")
	local ex = I.shares(c, w, unit, 100, {[1] = true})
	eq(#ex, 2, "excluded (multi-client)")
	eq(ex[1].name, "Bob", "excluded removed from the ranking")

	local r = cfg.rewards
	local rewards = I.rewards(list, r, 100, 1, function() return 1 end) -- rng 1: every unique roll hits
	local a = rewards[1]
	eq(a.bank, math.floor(100 * (r.goldBase + r.goldPool * list[1].share)), "gold by level and share")
	local items = {}
	for _, it in ipairs(a.items) do
		items[it.id] = it.count
	end
	eq(items[29856], 1 + math.floor(r.pool[1].count * list[1].share), "Orbs of Upheaval: base + share of the pool")
	eq(items[29857], math.floor(r.pool[2].count * list[1].share) + 3, "Orbs of Fate: share + top 1 extra")
	eq(items[29855], 1, "rank 1 Orb of Grafting")
	ok(a.unique, "unique roll")
	eq(a.points, 10 + math.floor(100 * list[1].share + 0.5), "defender points")
	local none = I.rewards(list, r, 100, 1, function() return 10000 end)
	ok(not none[1].unique, "unique roll misses")
	local lib = I.rewards(list, r, 100, 0.25, function() return 1 end)
	eq(lib[1].bank, math.floor(100 * (r.goldBase + r.goldPool * list[1].share) * 0.25), "liberation pays a quarter")
	ok(not lib[1].unique, "no unique for a liberation")
	eq(I.defenderPoints(0, r.defender), 10, "defender points base")
	eq(I.defenderPoints(1, r.defender), 110, "defender points all")
end

-- ------------------------------------------------------------------ occupation and the Victory buff
do
	local occ = {endsAt = 5000}
	eq(I.occupationOver(occ, 4000, 3), nil, "occupation lasts")
	eq(I.occupationOver(occ, 4000, 0), "liberated", "all occupiers slain")
	eq(I.occupationOver(occ, 5000, 2), "withdrawn", "time up")
	-- NPC shop prices in an occupied town
	local town = {kind = "town", from = {x = 100, y = 100}, to = {x = 190, y = 190}, z = 7}
	local hunt = {kind = "hunt", from = {x = 100, y = 100}, to = {x = 190, y = 190}, z = 7}
	local mults = {buyMult = 1.25, sellMult = 0.75}
	eq(I.priceFactor(mults, town, {x = 150, y = 150, z = 7}, "buy"), 1.25, "occupied town: buy dearer")
	eq(I.priceFactor(mults, town, {x = 150, y = 150, z = 7}, "sell"), 0.75, "occupied town: sell cheaper")
	eq(I.priceFactor(mults, town, {x = 150, y = 150, z = 6}, "buy"), 1, "another floor: no change")
	eq(I.priceFactor(mults, town, {x = 99, y = 150, z = 7}, "buy"), 1, "outside the town: no change")
	eq(I.priceFactor(mults, hunt, {x = 150, y = 150, z = 7}, "buy"), 1, "a hunting area: no change")
	eq(I.priceFactor({}, town, {x = 150, y = 150, z = 7}, "buy"), 1, "no multipliers: no change")
	eq(I.priceFactor(nil, town, {x = 150, y = 150, z = 7}, "buy"), 1, "no occupation: no change")
	eq(I.scalePrice(100, 1.25), 125, "a price scaled")
	eq(I.scalePrice(1, 0.75), 1, "never below 1")
	eq(I.scalePrice(-1, 1.25), -1, "not for sale stays")
	eq(I.scalePrice(0, 0.75), 0, "zero stays")
	eq(I.scalePrice(7, 1), 7, "factor 1: unchanged")
	eq(I.occupationOver(nil, 1, 1), nil, "no occupation")
	ok(I.buffActive({endsAt = 100}, 99), "buff active")
	ok(not I.buffActive({endsAt = 100}, 100), "buff over")
	ok(not I.buffActive(nil, 1), "no buff")
end

-- ------------------------------------------------------------------ world events
do
	local we = cfg.worldEvents
	local rng = I.lcg(9)
	local counts = {storm = 0, merchant = 0, golden = 0}
	local last
	for _ = 1, 3000 do
		local k = I.pickWorldEvent(we, last, rng)
		ok(k ~= last, "never the same kind twice")
		counts[k] = counts[k] + 1
		last = k
	end
	ok(counts.storm > 0 and counts.golden > 0, "every kind happens")
	ok(counts.merchant == 0, "O399: the resident merchant is never a random world event")
	eq(we.merchant.weight, nil, "the resident merchant has no roll weight")
	eq(we.merchant.resident, true, "the merchant is resident")
	eq(table.concat(I.WORLD_EVENT_ROLL, ","), "storm,golden", "the roll table holds Chaos Storm and Golden Hour only")
	local weighted = {storm = {weight = 1}, merchant = {weight = 50}, golden = {weight = 0}}
	local seen = {}
	for _ = 1, 50 do
		seen[I.pickWorldEvent(weighted, nil, rng) or "none"] = true
	end
	ok(not seen.merchant and seen.storm, "a merchant weight is never rolled")
	-- the stops: 3 hours each, fixed by the clock, the town areas in turn
	local slot, endsAt = I.merchantSlot(10800 * 5 + 100, 3)
	eq(slot, 5, "stop number from the clock")
	eq(endsAt, 10800 * 6, "the stop ends at the next 3 hour mark")
	local towns2 = {{key = "a"}, {key = "b"}}
	ok(I.merchantArea(towns2, 5).key ~= I.merchantArea(towns2, 6).key, "two stops in a row are in different towns")
	eq(I.merchantArea(towns2, 5).key, I.merchantArea(towns2, 5).key, "a restart picks the same town")
	eq(I.merchantArea({}, 1), nil, "no town, no stop")
	local only = {storm = {weight = 1}, merchant = {weight = 0}, golden = {weight = 0}}
	eq(I.pickWorldEvent(only, "storm", rng), "storm", "a single kind may repeat")
	eq(I.pickWorldEvent({storm = {weight = 0}, merchant = {weight = 0}, golden = {weight = 0}}, nil, rng), nil, "none enabled")
	local towns = I.worldEventAreas({areas = cfg.areas, worldEvents = {merchant = {areas = {"cinderhold", "thornmere"}}}}, "merchant")
	eq(#towns, 2, "a kind's own area list")
	for _, a in ipairs(I.worldEventAreas(cfg, "storm")) do
		ok(a.enabled ~= false, "disabled areas never host an event")
	end
	for _ = 1, 50 do
		local at = I.nextWorldEventAt(we, 10000, rng, {})
		ok(at >= 10000 + 120 * 60 and at <= 10000 + 240 * 60, "gap of 2-4 hours")
	end
	local inv = 10000 + 150 * 60
	for _ = 1, 50 do
		local at = I.nextWorldEventAt({intervalMinutes = {140, 160}, quietMinutes = 45}, 10000, rng, {{at = inv}})
		ok(at >= inv + 45 * 60 or at <= inv - 45 * 60, "not near an invasion")
	end
end

-- ------------------------------------------------------------------ HUD
do
	eq(I.clock(725), "12:05", "clock")
	eq(I.clock(-5), "0:00", "clock negative")
	local st = {phase = "running", areaName = "Cinderhold", factionName = "Orc Warband", targetName = "the temple steps",
		wave = 3, waves = 5, alive = 14, breach = 33.6, endsAt = 1600, slain = 30, planned = 60,
		bossAlive = false}
	local list = {{guid = 1, name = "A", share = 0.5, rank = 1, kills = 3}, {guid = 2, name = "B", share = 0.3, rank = 2},
		{guid = 3, name = "C", share = 0.15, rank = 3}, {guid = 4, name = "D", share = 0.05, rank = 4}}
	local d = I.hud(st, 1000, list, list[4], cfg)
	eq(d.wave, 3, "hud wave")
	eq(d.waves, 5, "hud waves")
	eq(d.left, 14, "hud left")
	eq(d.breach, 34, "hud breach rounded")
	eq(d.time, 600, "hud time")
	eq(d.progress, 50, "hud progress")
	eq(#d.top, 3, "hud top 3")
	eq(d.top[1].share, 50, "hud top share")
	eq(d.you.rank, 4, "hud own rank")
	eq(d.you.share, 5, "hud own share")
	eq(d.boss, nil, "no boss yet")
	st.bossAlive, st.bossName, st.bossHp = true, "Warchief Grashnak", 63
	d = I.hud(st, 1000, {}, nil, cfg)
	eq(d.boss, "Warchief Grashnak", "hud boss")
	eq(d.bossHp, 63, "hud boss health")
	eq(d.you, nil, "no own entry")
	st.phase, st.occupation = "occupied", {endsAt = 2800, alive = 7}
	d = I.hud(st, 1000, {}, nil, cfg)
	eq(d.time, 1800, "occupation time")
	eq(d.left, 7, "occupiers left")
	local warm = I.hud({phase = "running", wave = 0, waves = 5, firstWaveAt = 1030, endsAt = 2200}, 1000, {}, nil, cfg)
	eq(warm.next, 30, "first wave countdown")
end

-- ------------------------------------------------------------------ O393: gate, level of the players online, presence
do
	-- the gate of an automatic start
	local g = cfg.gate
	ok(g and g.minOnline >= 1 and g.cooldownMinutes >= 0, "O393: the gate is configured")
	eq(I.gate({minOnline = 3}, 2, nil, 1000), false, "too few players online")
	eq(select(2, I.gate({minOnline = 3}, 2, nil, 1000)), "players", "the reason: players")
	eq(I.gate({minOnline = 3, cooldownMinutes = 120}, 3, nil, 1000), true, "enough players, no invasion yet")
	eq(I.gate({minOnline = 3, cooldownMinutes = 120}, 5, 1000, 1000 + 119 * 60), false, "inside the cooldown")
	eq(select(2, I.gate({minOnline = 3, cooldownMinutes = 120}, 5, 1000, 1000 + 119 * 60)), "cooldown", "the reason: cooldown")
	eq(I.gate({minOnline = 3, cooldownMinutes = 120}, 5, 1000, 1000 + 120 * 60), true, "the cooldown is over")
	eq(I.gate(nil, 0, nil, 0), true, "no gate: always")

	-- the level pulled towards the players online
	local o = {weight = 0.5, minRatio = 1.0, maxRatio = 2.0}
	eq(I.effectiveLevel(80, {}, o), 80, "nobody online: the area level")
	eq(I.effectiveLevel(80, {120, 100, 140}, o), 100, "median 120: 80 x 0.5 + 120 x 0.5")
	eq(I.effectiveLevel(80, {100, 140}, o), 100, "an even count: the mean of the middle two")
	eq(I.effectiveLevel(80, {900, 1000, 40}, o), 160, "high levels online: at most area x maxRatio")
	eq(I.effectiveLevel(80, {10, 20, 30}, o), 80, "low levels online: never below area x minRatio")
	eq(I.effectiveLevel(80, {300}, {weight = 0}), 80, "weight 0: the area level")
	eq(I.effectiveLevel(80, {300}, nil), 80, "no online scaling: the area level")
	eq(I.effectiveLevel(80, {0 / 0, "x", 120}, o), 100, "bad entries are skipped")
	local on = cfg.scaling.online
	ok(on and on.weight > 0 and on.minRatio >= 1 and on.maxRatio >= on.minRatio, "O393: online scaling configured, never easier")
	-- the effective level drives the roster and the scale like the area level did
	local hi = I.effectiveLevel(80, {1000}, on)
	ok(#I.roster(cfg.factions.orcs, hi, cfg.scaling) >= 3, "a roster at the online level")

	-- presence: only while acting (anti-AFK), only inside
	local w = {damage = 1, healing = 0.6, kill = 0.25, presence = 0.05, activeSeconds = 60}
	local c = {}
	eq(I.presenceTick(c, 7, 100, true, w), false, "no entry (never acted): no presence")
	I.credit(c, 7, "Healer", "healing", 500, 100)
	eq(c[7].lastAct, 100, "credit with a time marks the act")
	eq(I.presenceTick(c, 7, 130, true, w), true, "acted 30 s ago, inside: counted")
	eq(I.presenceTick(c, 7, 130, false, w), false, "outside the area: not counted")
	eq(I.presenceTick(c, 7, 161, true, w), false, "acted 61 s ago: idle, not counted")
	eq(c[7].presence, 1, "one second counted")
	I.credit(c, 7, "Healer", "healing", 1, 200)
	for t = 201, 260 do
		I.presenceTick(c, 7, t, true, w)
	end
	eq(c[7].presence, 61, "a minute while acting")
	I.credit(c, 7, "Healer", "healing", 1, 150)
	eq(c[7].lastAct, 200, "an older act does not move the mark back")
	-- the score: presence minutes x presence x unit
	local e = {presence = 600}
	near(I.score(e, w, 1000), 10 * 0.05 * 1000, 1e-9, "ten minutes present = half an invader")
	local list = I.shares({[1] = {name = "A", damage = 1000, presence = 120}}, w, 1000, 0)
	eq(list[1].presence, 120, "shares carry the presence")
	-- an AFK character next to the fight: one hit, then idle for the rest earns only the hit
	local afk = {}
	I.credit(afk, 9, "Afk", "damage", 50, 0)
	for t = 1, 1200 do
		I.presenceTick(afk, 9, t, true, w)
	end
	eq(afk[9].presence, 60, "the idle character's time stops after activeSeconds")
	ok(cfg.contribution.presence > 0 and cfg.contribution.activeSeconds > 0, "O393: presence configured")
end

-- ------------------------------------------------------------------ O410: two hordes at once (the clash)
do
	local cl = cfg.clash
	ok(cl and cl.chance > 0 and cl.chance <= 100, "clash: a chance in percent")
	ok(cl.sideShare > 0 and cl.sideShare <= 1, "clash: each horde brings a share of a wave")
	ok(cl.bossFloor > 0 and cl.bossFloor < 1, "clash: a warlord keeps part of its health against the other horde")
	for key, f in pairs(cfg.factions) do
		ok(type(f.clashHit) == "string" and f.clashHit:match("^CONST_ME_"), key .. ": clash hit effect")
		ok(type(f.clashShot) == "string" and f.clashShot:match("^CONST_ANI_"), key .. ": clash missile")
	end
	-- the rival: never the same faction, deterministic, allowed by the area and the rivals table
	local area = cfg.areas[1].key
	local hits, seen = 0, {}
	for k = 0, 399 do
		local at = 1800000000 + k * 3600
		local r = I.rival(cfg, at, area, "orcs")
		eq(r, I.rival(cfg, at, area, "orcs"), "rival: the start time decides")
		if r then
			hits = hits + 1
			ok(r ~= "orcs" and cfg.factions[r] ~= nil, "rival: another known faction")
			seen[r] = true
		end
	end
	ok(hits > 400 * cl.chance / 100 * 0.6 and hits < 400 * cl.chance / 100 * 1.4, "rival: about chance percent (" .. hits .. ")")
	ok(next(seen) ~= nil, "rival: some picked")
	local c2 = {factions = cfg.factions, areas = {{key = "a", factions = {"orcs", "undead"}}, {key = "b", clash = false}},
		clash = {chance = 100, rivals = {orcs = {"demons"}}}}
	eq(I.pickRival(c2, 5, "a", "undead"), "orcs", "pickRival: the area's other faction")
	eq(I.pickRival(c2, 5, "a", "orcs"), nil, "pickRival: the rivals table leaves none")
	eq(I.pickRival(c2, 5, "b", "orcs"), nil, "pickRival: an area without clashes")
	eq(I.rival({factions = cfg.factions, areas = c2.areas, clash = {chance = 0}}, 5, "a", "undead"), nil, "rival: chance 0")
	-- upcoming: clash = true forces a rival, clash = false never
	local c3 = {factions = cfg.factions, areas = {{key = "a", enabled = true, factions = {"orcs", "undead"}}}, clash = {chance = 100},
		schedule = {{at = 1800003600, area = "a", faction = "orcs", clash = false}, {at = 1800007200, area = "a", faction = "orcs", clash = true}}}
	local up = I.upcoming(c3, 1800000000, 86400)
	eq(up[1].rivalKey, nil, "upcoming: clash = false")
	eq(up[2].rivalKey, "undead", "upcoming: clash = true")
	-- the edges of each horde
	local a, b = I.clashEdges(nil)
	eq(table.concat(a, ","), "north,east", "clash edges: all four, horde 1")
	eq(table.concat(b, ","), "south,west", "clash edges: all four, horde 2")
	a, b = I.clashEdges({"south", "east"})
	eq(table.concat(a, ","), "south", "clash edges: two, no opposite pair")
	eq(table.concat(b, ","), "east", "clash edges: two, the other one")
	a, b = I.clashEdges({"west"})
	eq(a[1] .. b[1], "westwest", "clash edges: one edge is shared")
	-- the wave share
	local f = cfg.factions.orcs
	local full = I.planWave(cfg, {level = 40}, f, 3, 1, I.lcg(9))
	local half = I.planWave(cfg, {level = 40}, f, 3, 1, I.lcg(9), 0.5)
	eq(half.count, math.floor(full.count * 0.5 + 0.5), "planWave: a horde's share of the wave")
	-- pairs: the nearest enemy within the radius on the floor, not a unit busy with a player
	local units = {{id = 1, side = "a", x = 10, y = 10, z = 7}, {id = 2, side = "b", x = 12, y = 10, z = 7},
		{id = 3, side = "b", x = 11, y = 11, z = 7}, {id = 4, side = "a", x = 30, y = 30, z = 7},
		{id = 5, side = "b", x = 10, y = 10, z = 6}, {id = 6, side = "a", x = 12, y = 11, z = 7, busy = true}}
	local pr = I.clashPairs(units, {radius = 6})
	eq(pr[1].foe, 3, "pairs: the nearest foe") eq(pr[1].dist, 1, "pairs: its distance")
	eq(pr[2].foe, 6, "pairs: a busy unit can still be hit") eq(pr[3].foe, 1, "pairs: back")
	eq(pr[4], nil, "pairs: nobody in range") eq(pr[5], nil, "pairs: another floor") eq(pr[6], nil, "pairs: busy with a player")
	local capped, n = I.clashPairs(units, {radius = 6, maxPairs = 1}), 0
	for _ in pairs(capped) do n = n + 1 end
	eq(n, 1, "pairs: at most maxPairs a tick")
	-- the attack and the damage
	local attacks = {{melee = true, min = 0, max = -40}, {melee = false, min = -10, max = -30, range = 7}, {melee = false, min = -5, max = -5, range = 0}}
	eq(I.clashAttack(attacks, 1), attacks[1], "attack: a tie (20 on average each): the first listed")
	attacks[1].max = -60
	eq(I.clashAttack(attacks, 1), attacks[1], "attack: melee next to the foe")
	eq(I.clashAttack(attacks, 5), attacks[2], "attack: ranged at a distance")
	eq(I.clashAttack(attacks, 9), nil, "attack: out of reach")
	eq(I.clashAttack({{melee = true, min = 0, max = 0}}, 1), nil, "attack: no damage, no attack")
	local fixed = function(lo, hi) return hi end
	eq(I.clashDamage({attack = attacks[1], dist = 1, dmg = 1.5, foeMax = 10000, foeHealth = 10000}, cl, fixed), 90, "damage: roll x scale")
	eq(I.clashDamage({attack = attacks[1], dist = 1, dmg = 1, foeMax = 200, foeHealth = 200}, cl, fixed), math.floor(200 * cl.maxHitShare),
		"damage: at most maxHitShare of the foe")
	eq(I.clashDamage({attack = nil, dist = 1, hp = 1000, foeMax = 100000}, cl, fixed), math.floor(1000 * cl.fallbackShare),
		"damage: no attack, next to it: a bump")
	eq(I.clashDamage({attack = nil, dist = 3, hp = 1000, foeMax = 100000}, cl, fixed), 0, "damage: no attack at a distance")
	eq(I.clashDamage({attack = attacks[1], dist = 1, foeMax = 1000, foeHealth = 320, foeBoss = true}, cl, fixed), 20,
		"damage: a warlord stops at bossFloor")
	eq(I.clashDamage({attack = attacks[1], dist = 1, foeMax = 1000, foeHealth = 250, foeBoss = true}, cl, fixed), 0,
		"damage: a warlord at bossFloor takes nothing")
	-- experience, sides, the main side, facing
	eq(I.clashXpShare(nil, 100, cl), 1, "xp share: untouched")
	near(I.clashXpShare(40, 100, cl), 0.6, 1e-9, "xp share: the players' part")
	eq(I.clashXpShare(500, 100, cl), cl.minXpShare, "xp share: at least minXpShare")
	local sc = I.sideCounts({[1] = {side = "a"}, [2] = {side = "a"}, [3] = {side = "b"}, [4] = {}})
	eq(sc.a, 2, "side counts a") eq(sc.b, 1, "side counts b")
	eq(I.mainSide({vs = {orcs = 10, undead = 30}}), "undead", "main side: most damage")
	eq(I.mainSide({vs = {orcs = 10, undead = 10}}), "orcs", "main side: a tie, the lower key")
	eq(I.mainSide({}), nil, "main side: none")
	eq(I.facing({x = 0, y = 0}, {x = 0, y = -3}), 0, "facing north") eq(I.facing({x = 0, y = 0}, {x = 4, y = 1}), 1, "facing east")
	eq(I.facing({x = 0, y = 0}, {x = 1, y = 2}), 2, "facing south") eq(I.facing({x = 0, y = 0}, {x = -5, y = 2}), 3, "facing west")
	-- the HUD: what is left of each horde and its warlord
	local st = {phase = "running", wave = 2, waves = 5, breach = 0, endsAt = 100, alive = 7,
		sides = {{key = "orcs", name = "Orc Warband", color = "#7fb04a"}, {key = "undead", name = "Undead Legion", color = "#9ab0c8"}},
		sideAlive = {orcs = 4, undead = 3}, sideBoss = {undead = {name = "Lich King", hp = 40, alive = true}}}
	local d = I.hud(st, 10, {}, nil, cfg)
	eq(#d.sides, 2, "hud: two sides") eq(d.sides[1].left, 4, "hud: orcs left") eq(d.sides[2].left, 3, "hud: undead left")
	eq(d.sides[2].boss, "Lich King", "hud: a warlord standing") eq(d.sides[2].bossHp, 40, "hud: its health")
	eq(d.sides[1].boss, nil, "hud: no warlord yet")
	st.sides = nil
	eq(I.hud(st, 10, {}, nil, cfg).sides, nil, "hud: one horde, no sides")
end

-- ------------------------------------------------------------------ the tester bots (O650): the guide
do
	local at, target = {x = 100, y = 100, z = 7}, {x = 140, y = 100, z = 7}
	eq(I.guide({running = false}).why, "no invasion is running", "guide: nothing runs")
	local g1 = I.guide({running = true, pos = at, monster = {x = 103, y = 100, z = 7}, target = target})
	ok(g1.mode == "fight" and g1.area == "invader", "guide: an invader within 5 tiles: fight")
	local g2 = I.guide({running = true, pos = at, monster = {x = 120, y = 100, z = 7}, target = target})
	ok(g2.mode == "walk" and g2.area == "invader" and g2.reach[2] == 5 and g2.goal.x == 120, "guide: an invader in sight: walk to it")
	eq(I.guide({running = true, pos = at, monster = {x = 101, y = 100, z = 6}}).mode, "walk", "guide: another floor is not in reach")
	local g3 = I.guide({running = true, pos = at, target = target})
	ok(g3.mode == "walk" and g3.area == "target" and g3.reach[2] == 12 and g3.goal.x == 140, "guide: no invader in sight: walk to the breach point")
	local g4 = I.guide({running = true, pos = {x = 135, y = 100, z = 7}, target = target})
	ok(g4.mode == "wait" and g4.area == "breach", "guide: at the breach point: wait for the wave")
	eq(I.guide({running = true, pos = at}).why, "no target point", "guide: no target")
end

-- ------------------------------------------------------------------ engine: a world event's toast is its own kind (V35)
-- worldevents.lua announce: the chat line through ChaosInvasion.announce without its INVASION toast, and a "worldevent"
-- toast (client game_chaosnotify WORLD_EVENT): the Wandering Merchant's shop read as an invasion
do
	local f = assert(io.open("data/scripts/chaos/worldevents.lua", "r"))
	local src = f:read("*a")
	f:close()
	local body = src:match("\nlocal function announce%(text%)(.-)\nend\n") or ""
	ok(body:find("ChaosInvasion.announce(text, false)", 1, true) ~= nil, "world event: no INVASION toast")
	ok(body:find('action = "worldevent"', 1, true) ~= nil, "world event: its own toast kind")
end

-- ------------------------------------------------------------------ engine: the last HUD before the end line (V35)
-- finish() sends every player the final HUD (shares with the last kills, the warlord gone) before "end": the client
-- keeps the last HUD under the result line, and the HUD of the last refresh showed the warlord at 100% and old shares
do
	local f = assert(io.open("data/scripts/chaos/invasion.lua", "r"))
	local src = f:read("*a")
	f:close()
	local a = src:find("\nfinish = function%(result%)")
	local b = a and src:find("\nend\n", a)
	ok(a and b, "invasion.lua: finish found")
	local body = a and b and src:sub(a, b) or ""
	local ends, before = 0, 0
	local from = 1
	while true do
		local i = body:find('sendAll%("end"', from)
		if not i then break end
		ends = ends + 1
		local prev = body:sub(math.max(1, i - 400), i)
		if prev:find("V%.broadcastHud%(%)") then before = before + 1 end
		from = i + 1
	end
	eq(ends, 2, "finish: a win and a loss end line")
	eq(before, ends, "finish: the final HUD goes out before every end line")
end

-- ------------------------------------------------------------------ engine: the boss unique by the boss's type
-- invasion.lua against a mocked engine: a renamed boss ("Warchief Grashnak", an Orc Warlord) rolls the unique drop
-- lists by its type name, which is what chaos_unique_items.lua lists, not by the name it is shown under.
do
	local n = 0
	setmetatable(_G, {__index = function(t, k)
		if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
	end})
	loadstring = loadstring or load
	local function obj()
		return setmetatable({}, {__index = function() return function() return true end end})
	end
	EventCallback = setmetatable({}, {__newindex = function() end,
		__index = function(t, k) if k == "register" then return function() end end end})
	CreatureEvent, GlobalEvent, TalkAction = obj, obj, obj
	db = {query = function() return true end, storeQuery = function() return false end,
		escapeString = function(v) return "'" .. v .. "'" end}
	addEvent = function() return 1 end
	Game = {getStorageValue = function() return -1 end, getPlayers = function() return {} end}
	json = json or {encode = function() return "{}" end}
	dofile("data/scripts/chaos/spawn_tile_core.lua")
	dofile("data/scripts/chaos/invasion.lua")
	-- an invader is never created on water: swimmable water has no blocking flag
	do
		local fluid = 1
		Tile = function()
			return {getGround = function() return {getType = function() return {getFluidSource = function() return fluid end} end} end,
				hasFlag = function() return false end, hasProperty = function() return false end, getHouse = function() return nil end,
				getCreatureCount = function() return 0 end}
		end
		local okTile, why = ChaosInvasion.tileOk({x = 100, y = 100, z = 7}, nil, false)
		eq(okTile, false, "invasion tileOk: a water tile is refused")
		eq(why, "water", "invasion tileOk: the reason")
		Tile = nil
	end
	-- run 50917783128: on the campaign world only the areas the world names (its town areas); the base map's hunts drop
	do
		local all = #ChaosInvasion.areas()
		local keepCC, keepCP, keepCA = ChaosCampaign, ChaosPlace, Chaos.campaignActive
		Chaos.campaignActive = function() return true end
		ChaosPlace = {has = function(name) return name == "invasion.thornmere" or name == "invasion.cinderhold" end}
		local keys = {}
		for _, a in ipairs(ChaosInvasion.areas()) do
			keys[#keys + 1] = a.key
		end
		table.sort(keys)
		eq(table.concat(keys, ","), "cinderhold,thornmere", "campaign world: only the areas the world names")
		eq(#ChaosInvasion.cfg().areas, 2, "campaign world: the config the world events read holds them alone")
		ChaosCampaign, ChaosPlace, Chaos.campaignActive = keepCC, keepCP, keepCA
		eq(#ChaosInvasion.areas(), all, "base map: every area again")
	end
	local asked = {}
	ChaosLoot = {rollUniques = function(tier, name) asked[#asked + 1] = name return {} end,
		uniqueList = function() return {} end}
	local pos = {sendMagicEffect = function() end}
	local player = {getBankBalance = function() return 0 end, setBankBalance = function() end,
		sendTextMessage = function() end, sendExtendedOpcode = function() end, getPosition = function() return pos end,
		getName = function() return "Ash" end, getGuid = function() return 1 end, getLanguage = function() return "en" end}
	ChaosInvasion.deliver(player, {items = {}, unique = true, rank = 1, share = 0.5, bank = 0, areaLevel = 41,
		areaName = "Cinderhold", bossName = "Warchief Grashnak", bossType = "Orc Warlord"})
	eq(asked[1], "Orc Warlord", "a renamed invasion boss: uniques by its type")
	asked = {}
	ChaosInvasion.deliver(player, {items = {}, unique = true, rank = 1, share = 0.5, bank = 0, areaLevel = 41,
		areaName = "Cinderhold", bossName = "Orc Leader"})
	eq(asked[1], "Orc Leader", "no type recorded (an older reward): the boss name")
	ChaosLoot = nil
	-- the mana shield part (manashield.lua): an invader's damage scale, nothing while no invasion runs
	local invShield = ChaosManaShield.providers.invasion
	local invader = {isMonster = function() return true end, getId = function() return 4242 end}
	ChaosInvasion.invaders[4242] = {scale = {dmg = 1.5}}
	ChaosInvasion.state.phase = "running"
	eq(invShield.hit(player, invader, 100), 150, "mana shield part: the invader's scale")
	ChaosInvasion.state.phase = "idle"
	eq(invShield.hit(player, invader, 100), nil, "no invasion: does not apply")
	ChaosInvasion.invaders[4242] = nil
	-- NPC shop prices (install step occupiedprices asks these)
	local st = ChaosInvasion.state
	local oldArea = st.area
	st.area = {kind = "town", from = {x = 100, y = 100}, to = {x = 190, y = 190}, z = 7}
	eq(ChaosInvasion.npcPrice(100, {x = 150, y = 150, z = 7}, "buy"), 100, "not occupied: the base price")
	st.phase = "occupied"
	eq(ChaosInvasion.npcPrice(100, {x = 150, y = 150, z = 7}, "buy"), 125, "occupied: the config's buy factor")
	eq(ChaosInvasion.npcPrice(100, {x = 150, y = 150, z = 7}, "sell"), 75, "occupied: the config's sell factor")
	eq(ChaosInvasion.npcPrice(100, {x = 10, y = 10, z = 7}, "buy"), 100, "an NPC elsewhere: the base price")
	st.phase, st.area = "idle", oldArea
	-- O393: the players who count for the gate and the level (minLevel and up, no tester bots)
	local function pl(lv, tester) return {getLevel = function() return lv end, tester = tester} end
	local oldPlayers, oldTester = Game.getPlayers, Chaos.isTester
	Game.getPlayers = function() return {pl(10), pl(200), pl(400, true), pl(cfg.minLevel)} end
	Chaos.isTester = function(p) return p.tester == true end
	local lv = ChaosInvasion.onlineLevels()
	eq(#lv, 2, "online levels: below minLevel and the tester bot left out")
	ok(ChaosInvasion.statusText():find("Gate (O393): 2 of " .. cfg.gate.minOnline, 1, true) ~= nil, "status names the gate")
	-- O410: a clash: the status counts each horde
	do
		local st = ChaosInvasion.state
		local save = {st.phase, st.sides, st.areaName, st.wave, st.waves, st.breach, st.endsAt, st.factionName}
		st.phase, st.areaName, st.wave, st.waves, st.breach, st.endsAt, st.factionName = "running", "Cinderhold", 1, 5, 0,
			os.time() + 60, "Orc Warband"
		st.sides = {{key = "orcs", name = "Orc Warband"}, {key = "undead", name = "Undead Legion"}}
		ChaosInvasion.invaders[901] = {side = "orcs"}
		ChaosInvasion.invaders[902] = {side = "undead"}
		ChaosInvasion.invaders[903] = {side = "undead"}
		ok(ChaosInvasion.statusText():find("Orc Warband 1 left, Undead Legion 2 left", 1, true) ~= nil, "status: a clash counts each horde")
		ChaosInvasion.invaders[901], ChaosInvasion.invaders[902], ChaosInvasion.invaders[903] = nil, nil, nil
		st.phase, st.sides, st.areaName, st.wave, st.waves, st.breach, st.endsAt, st.factionName = save[1], save[2], save[3],
			save[4], save[5], save[6], save[7], save[8]
	end
	-- O650: the tester bots: the probe, and a tester takes no share
	do
		local st = ChaosInvasion.state
		local save = {st.phase, st.area, st.target, st.alive, st.wave, st.waves, st.contrib}
		st.phase, st.alive, st.wave, st.waves, st.contrib = "running", 3, 1, 5, {}
		st.area = {name = "Cinderhold", level = 40, from = {x = 100, y = 100}, to = {x = 190, y = 190}, z = 7}
		st.target = {x = 150, y = 150, z = 7}
		local bot = {id = 77, guid = 7, tester = true}
		function bot:getPosition() return {x = 120, y = 120, z = 7} end
		function bot:getLevel() return 300 end
		function bot:getName() return "Tester Inv" end
		function bot:getGuid() return self.guid end
		function bot:getId() return self.id end
		local human = {id = 78, guid = 8}
		function human:getPosition() return {x = 120, y = 120, z = 7} end
		function human:getLevel() return 300 end
		function human:getName() return "Ana" end
		function human:getGuid() return self.guid end
		function human:getId() return self.id end
		Chaos.isTester = function(p) return p.tester == true end
		local oldMulti = Chaos.isMultiClient
		Chaos.isMultiClient = function() return false end
		-- O817: the players at the event: a tester is not one (the probe's count, the waves' factor)
		Game.getPlayers = function() return {bot, human} end
		eq(ChaosInvasion.probe(bot).players, 1, "probe: one real player at the event, the tester bot left out")
		eq(ChaosInvasion.playersNear(st.area), 1, "the waves grow for the player only")
		Game.getPlayers = function() return {bot} end
		eq(ChaosInvasion.probe(bot).players, 0, "probe: only testers: no player at the event")
		Game.getPlayers = function() return {bot, human} end -- the block's own players (the end of the block puts the list back)
		-- no invader yet: the guide walks to the breach point
		local p0 = ChaosInvasion.probe(bot)
		ok(p0.running and p0.area.name == "Cinderhold" and p0.area.inArea and p0.credited == false and p0.invader == nil and p0.guide.area == "target", "probe: running, no invader in sight")
		-- an invader 3 tiles away
		local inv = {getPosition = function() return {x = 123, y = 120, z = 7} end, getName = function() return "Orc Raider" end,
			getHealth = function() return 50 end, getMaxHealth = function() return 100 end}
		Monster = function(id) return id == 5150 and inv or nil end
		ChaosInvasion.invaders[5150] = {}
		local p1 = ChaosInvasion.probe(bot)
		ok(p1.invader and p1.invader.name == "Orc Raider" and p1.invader.hp == 50 and p1.guide.mode == "fight", "probe: an invader in reach: fight")
		-- the book: a tester is never in it, a player is
		eq(ChaosInvasion.creditPlayer(st.contrib, bot, "damage", 500), nil, "creditPlayer: a tester is not credited")
		ok(next(st.contrib) == nil and ChaosInvasion.probe(bot).credited == false, "a tester takes no share: the book is empty")
		local e = ChaosInvasion.creditPlayer(st.contrib, human, "damage", 500)
		ok(e ~= nil and st.contrib[8] ~= nil and ChaosInvasion.probe(human).credited == true, "a player is credited")
		-- the cancelled hits of the bot are in its probe
		ChaosTesters = {worldCancelled = {[77] = 4}}
		eq(ChaosInvasion.probe(bot).cancelled, 4, "probe: the cancelled hits")
		ChaosTesters = nil
		st.phase = "idle"
		eq(ChaosInvasion.probe(bot).guide.why, "no invasion is running", "probe: nothing runs")
		ChaosInvasion.invaders[5150] = nil
		Monster = nil
		Chaos.isTester, Chaos.isMultiClient = oldTester, oldMulti
		st.phase, st.area, st.target, st.alive, st.wave, st.waves, st.contrib = save[1], save[2], save[3], save[4], save[5], save[6], save[7]
	end
	Game.getPlayers, Chaos.isTester = oldPlayers, oldTester
	setmetatable(_G, nil)
end

print(string.format("invasion tests: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
