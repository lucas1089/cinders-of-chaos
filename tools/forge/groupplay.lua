-- Cinders Forge, group content (O1150): what the configs of the dungeons, the raid, the invasions and the mini-events say, and how one of
-- them plays, by the server's own rules. Run from server/. Input: the texts of areagen_config.lua, raid_config.lua, invasion_config.lua and
-- minievents_config.lua, "\n--NEXT--\n" between them. Arguments: read | dungeon ID | raid | invasion AREA FACTION PLAYERS | mini. Output: JSON.
local J = dofile(arg[0]:gsub("[^/\\]*$", "") .. "jsonout.lua")
local C = "data/scripts/chaos/"
local texts = {}
for part in (io.read("*a"):gsub("\r\n", "\n") .. "\n--NEXT--\n"):gmatch("(.-)\n%-%-NEXT%-%-\n") do
	texts[#texts + 1] = part
end
local function run(i, name)
	return assert((loadstring or load)(texts[i], "=" .. name))()
end
local function lib(name, global)
	local v = dofile(C .. name .. ".lua")
	return type(v) == "table" and v or _G[global]
end
-- a monster file by its name: health and level bonus come from the file, like the game's
local function xml(name, folder)
	local f = io.open("data/monster/monsters/chaos/" .. (folder or "") .. name:lower():gsub("[ %-]", "_"):gsub("[^%w_]", "") .. ".xml", "r")
	local t = f and f:read("*a") or ""
	if f then
		f:close()
	end
	return t:find('name="' .. name .. '"', 1, true) and t or nil
end
-- the health of a monster file; a file under another name than its monster's: the bounty pool's row
local pool
local function hp(name, folder)
	local t = xml(name, folder) or xml(name, "goblins/") or xml(name, "wildwood/") or xml(name, "pack30/") or xml(name, "harvest/")
	if t then
		return tonumber(t:match('<health now="(%d+)"')) or 0
	end
	if not pool then
		local f = io.open(C .. "bounty_pool.lua", "r")
		pool = f and f:read("*a") or ""
		if f then f:close() end
	end
	return tonumber(pool:match('{name = "' .. name:gsub("%p", "%%%0") .. '", [^\n]-health = (%d+)')) or 0
end
local mode, out = arg[1], {}

if mode == "read" then
	local area, raid, inv, mini = run(1, "areagen_config.lua"), run(2, "raid_config.lua"), run(3, "invasion_config.lua"), run(4, "minievents_config.lua")
	out.dungeons, out.plots = {}, {}
	for _, d in ipairs(area.areas) do
		if d.dungeon then
			out.dungeons[#out.dungeons + 1] = {id = d.id, name = d.name, theme = d.theme, seed = d.seed, layout = d.layout, spawns = d.spawns, boss = d.boss,
				dungeon = d.dungeon, origin = d.origin, forge = d.forge or false, enabled = d.enabled ~= false}
		end
	end
	local week = dofile(C .. "weekly_challenge_config.lua")
	out.taken = {week.area and week.area.origin or week.origin or {x = 25088, y = 24576}}
	out.weekId = week.dungeon.id
	out.themes = {}
	local used = {}
	for _, d in ipairs(out.dungeons) do
		used[d.theme] = true
	end
	for name, t in pairs(area.themes) do
		if t.wall and t.bossFloor and (used[name] or not name:find("^rift_")) then
			out.themes[#out.themes + 1] = name
		end
	end
	table.sort(out.themes)
	out.raid = {bosses = raid.bosses, trash = raid.trash, trashPack = raid.trashPack, trashTiers = raid.trashTiers, loot = raid.loot, minLevel = raid.minLevel}
	local areas = {}
	for i, a in ipairs(inv.areas) do
		areas[i] = {key = a.key, name = a.name, kind = a.kind, level = a.level, enabled = a.enabled ~= false}
	end
	out.invasion = {factions = {_map = true}, waves = inv.waves, tiers = inv.tiers, boss = inv.boss, time = inv.timeLimitMinutes, areas = areas,
		rewards = {goldBase = inv.rewards.goldBase, goldPool = inv.rewards.goldPool, uniqueChance = inv.rewards.uniqueChance}}
	for k, f in pairs(inv.factions) do
		out.invasion.factions[k] = f
	end
	out.mini = {rotation = mini.rotation, slots = mini.slots, huntBands = mini.huntBands, kinds = mini.kinds, dailyRewards = mini.dailyRewards, minLevel = mini.minLevel}
	out.places = {}
	for _, a in ipairs(dofile(C .. "professions_config.lua").areas or {}) do
		out.places[#out.places + 1] = {key = a.key, name = a.name, tier = a.tier}
	end
elseif mode == "dungeon" then
	local area, A, D = run(1, "areagen_config.lua"), lib("areagen_core", "ChaosAreaGenCore"), dofile(C .. "dungeons_difficulty.lua")
	dofile(C .. "pace_core.lua")
	local pc, def = dofile(C .. "pace_config.lua"), nil
	for _, d in ipairs(area.areas) do
		def = d.id == arg[2] and d or def
	end
	-- "seed": the first drawing from this seed on that holds what the owner asked for, 100 monsters or more
	local m = A.generate(area, def, {})
	local tries = arg[3] == "seed" and 40 or 0
	while tries > 0 and (m.stats.monsters < 100 or m.stats.monsters > 120) do
		def.seed, tries = def.seed + 1, tries - 1
		m = A.generate(area, def, {})
	end
	local z, ox, oy = def.origin.z, def.origin.x, def.origin.y
	local walk, rows = m.walk[z] or {}, {}
	for y = 0, m.h - 1 do
		local r = {}
		for x = 0, m.w - 1 do
			r[#r + 1] = walk[(oy + y) * 65536 + ox + x] and "." or " "
		end
		rows[#rows + 1] = table.concat(r)
	end
	local mons, spots = {}, {}
	for i, s in ipairs(m.spawns) do
		mons[i] = {hp = hp(s.monster) * (def.spawns.health or 1), level = s.level, count = s.count, pace = ChaosPaceCore.factors(pc, s.level, true, true).health}
		spots[i] = {s.x - ox, s.y - oy, s.count, s.monster}
	end
	local b, dg = def.boss, def.dungeon
	local spec = {level = dg.level + 25, monsters = mons, need = 0.85, packs = #m.spawns, boss = D.levelHealth(hp(b.monster), b.level) * b.healthMult,
		bossCurve = dg.bossHealth, trashCurve = dg.trashHealth, mech = (dofile(C .. "dungeon_mechs_config.lua").areas[def.id] or {}).seconds}
	out = {seed = def.seed, sum = A.checksum(m), w = m.w, h = m.h, rows = rows, spots = spots, start = {m.arrival.x - ox, m.arrival.y - oy}, boss = {m.boss.x - ox, m.boss.y - oy}, packs = #m.spawns,
		rooms = #(m.rooms or {}), bossRoom = {m.bossRoom.x1 - ox, m.bossRoom.y1 - oy, m.bossRoom.x2 - ox, m.bossRoom.y2 - oy}, runs = {}, fit = {trash = {}}}
	for d = 1, 6 do
		out.runs[d] = D.runSeconds(spec, d)
	end
	out.monsters = out.runs[1].monsters
	-- the numbers that give the times of the other dungeons (server/tests/areagen_test.lua): 8:30 at difficulty 1, 12:00 at 6, the boss 150 s
	local file = D.levelHealth(hp(b.monster), b.level)
	out.fit.healthMult = file > 0 and math.floor(150 * D.dps(spec.level) / file * 100 + 0.5) / 100 or b.healthMult
	for d = 1, 6 do
		local r, bc = out.runs[d], (dg.bossHealth[d] or 100) / 100
		local want = 510 + (d - 1) * 42 - r.walk - 150 * bc
		out.fit.trash[d] = math.max(1, math.floor(want / (r.trash / (dg.trashHealth[d] or 100)) + 0.5))
	end
elseif mode == "raid" then
	local raid, K = run(2, "raid_config.lua"), lib("raid_core", "ChaosRaidCore")
	out = {problems = K.validate(raid), bosses = {}, rects = {}, packs = {}}
	local L = K.layout(raid, 0)
	local x0, y0 = L.hall.x1, L.rooms[1].rect.y1
	local function rect(kind, i, r)
		out.rects[#out.rects + 1] = {kind, i, r.x1 - x0, r.y1 - y0, r.x2 - r.x1 + 1, r.y2 - r.y1 + 1}
	end
	rect("hall", 0, L.hall)
	for i, b in ipairs(raid.bosses) do
		rect("corridor", i, L.corridors[i].rect)
		rect("room", i, L.rooms[i].rect)
		local row, health = {key = b.key, health = hp(b.name, "raid/"), times = {}, mechs = K.bossMechs(b)}, hp(b.name, "raid/")
		for n, players in ipairs({1, 5, 10, 15}) do
			row.times[n] = K.killTime(raid, health, players)
		end
		-- the test's median character: five raiders finish about 20% before the enrage
		local ref = raid.model.refDps
		raid.model.refDps = 5840
		row.median = K.killTime(raid, health, 5)
		raid.model.refDps = ref
		out.bosses[i] = row
	end
	for n, players in ipairs({1, 5, 10, 15}) do
		out.packs[n] = K.packSize(raid, players)
	end
elseif mode == "invasion" then
	local inv, I = run(3, "invasion_config.lua"), lib("invasion_core", "ChaosInvasionCore")
	local area, faction = I.areaByKey(inv, arg[2]), inv.factions[arg[3]]
	local players = tonumber(arg[4]) or 1
	out = {level = area.level, waves = {}, roster = I.roster(faction, area.level, inv.scaling), boss = I.planBoss(inv, area, faction, players)}
	for i = 1, inv.waves.count do
		local names, w = {_map = true}, I.planWave(inv, area, faction, i, players, I.lcg(17 * i))
		for _, p in ipairs(w.packs) do
			for _, m in ipairs(p.monsters) do
				names[m.name] = (names[m.name] or 0) + 1
			end
		end
		out.waves[i] = {count = w.count, packs = #w.packs, names = names}
	end
elseif mode == "mini" then
	local mini, M = run(4, "minievents_config.lua"), lib("minievents_core", "ChaosMiniEventsCore")
	out.days = {}
	local first = M.day(mini, 1801000000)
	for d = 0, #mini.rotation - 1 do
		local row = {}
		for i, e in ipairs(M.dayEvents(mini, first + d)) do
			local band = (e.kind == "emberrush") and M.huntBand(mini, e) or nil
			row[i] = {kind = e.kind, band = band and band.area or nil}
		end
		out.days[d + 1] = row
	end
end
print(J.json(out))
