-- Leveling journey model: minutes per level from level 1 to 2500 (the cap, O672; O751: was 2200), hunts per level, spikes and walls (computed from the
-- repo's own data; not measured in game). server/README.md "Progression smoothness (O135)".
--     cd server && luajit tools/progression_model.lua [--check]      (also lua5.3)
-- Inputs: experienceStages (tools/late_game.py), the hunt pool (bounty_pool.lua, plus the monsters the plans spawn that
-- it does not list yet, O375 M.plannedMonsters) with the pace curves (pace_config.lua),
-- kills per hour (spawn_tuning.json model.paceKillsPerHour), the engine's experience formula, the hall's hunt bands
-- (tools/hall_hunts.csv and tools/areaplan/plans/*.json), the newcomer bonus of low levels (catchup_config.lua newcomer,
-- O370; --no-newcomer leaves it out) and progression_config.lua (the limits --check enforces).
-- O752: --spells also counts the spell path milestones (spell_milestones_config.lua: new spells, support sockets, Form tiers,
-- awakening gates and slots; --detail lists them per class) and --check fails when a class goes more than its `limit` levels
-- without one between `from` and `to`.
local M = {}

local function readAll(path)
	local f = assert(io.open(path, "rb"))
	local s = f:read("*a")
	f:close()
	return s
end

-- experienceStages of tools/late_game.py: {{lo, hi, mult}, ...}
-- spPace (O1052): the late rows of SP_PACE_LATE in place of LATE_STAGES (the Spell Point pace of spell_ranks_config.lua)
function M.stagesFromText(text, spPace)
	local out = {}
	if not text:find("SMOOTH_STAGES", 1, true) then
		-- the table before O135: BASE_STAGES + the late list inside STAGES
		for lo, hi, mult in (text:match("BASE_STAGES = %[(.-)\n[A-Z]") or ""):gmatch("%((%d+), ([%w_]+), (%d+)%)") do
			out[#out + 1] = {tonumber(lo), hi == "OPEN_END" and 999999 or tonumber(hi), tonumber(mult)}
		end
		for lo, hi, mult in (text:match("\nSTAGES = BASE_STAGES %+ %[(.-)%]\n") or ""):gmatch("%((%d+), ([%w_]+), (%d+)%)") do
			out[#out + 1] = {tonumber(lo), hi == "OPEN_END" and 999999 or tonumber(hi), tonumber(mult)}
		end
		return out
	end
	for _, name in ipairs({"SMOOTH_STAGES", spPace and "SP_PACE_LATE" or "LATE_STAGES"}) do
		local body = text:match(name .. " = %[(.-)%]\n") or ""
		for lo, hi, mult in body:gmatch("%((%d+), ([%w_]+), ([%d%.]+)%)") do
			out[#out + 1] = {tonumber(lo), hi == "OPEN_END" and 999999 or tonumber(hi), tonumber(mult)}
		end
	end
	return out
end

function M.stage(stages, level)
	for _, s in ipairs(stages) do
		if level >= s[1] and level <= s[2] then
			return s[3]
		end
	end
	return stages[#stages][3]
end

-- experience from level L to L + 1 (the engine: Player::getExpForLevel)
function M.expToNext(L)
	return 50 * L * L - 150 * L + 200
end

local function lin(points, x)
	if x <= points[1][1] then return points[1][2] end
	for i = 2, #points do
		local a, b = points[i - 1], points[i]
		if x <= b[1] then
			return a[2] + (b[2] - a[2]) * (x - a[1]) / (b[1] - a[1])
		end
	end
	return points[#points][2]
end
M.lin = lin

-- hunts: {level, xp} per pool entry, the experience of a kill after the pace curve, before the stage
function M.hunts(P, cfg, pool, kph)
	local out = {}
	for _, e in ipairs(pool.hunt) do
		local lvl, sc = P.entryLevel(cfg, e)
		local f = P.factors(cfg, lvl, sc)
		local xpL = sc and math.max(1, lvl * 0.03) or 1
		local k = lin(sc and kph.scaled or kph.base, lvl)
		out[#out + 1] = {name = e.name, level = lvl, xp = e.exp * xpL * f.xp, kph = k, xph = e.exp * xpL * f.xp * k}
	end
	table.sort(out, function(a, b) return a.level < b.level end)
	return out
end

-- O375: the monsters the plans spawn that the pool does not list yet. bounty_pool.lua is generated from an installed
-- map (gen_bounty_pool.py), so a monster placed in a plan after the last run (the seven of O336) is missing until the
-- next one. The model adds them the way the tool will: at least `minSpawns` spawns over every plan, not a boss, a Chaos
-- monster file with <level min max> (its hunting level is the middle), its experience and health.
-- planFiles: {id = json text}; monsterFiles: {xml text, ...}. Returns pool entries ({name, level, exp, health, spawns}).
function M.plannedMonsters(pool, planFiles, monsterFiles, minSpawns)
	minSpawns = minSpawns or 6
	local known = {}
	for _, list in ipairs({pool.hunt or {}, pool.bosses or {}}) do
		for _, e in ipairs(list) do known[e.name:lower()] = true end
	end
	local count, order = {}, {}
	local ids = {}
	for id in pairs(planFiles) do ids[#ids + 1] = id end
	table.sort(ids)
	for _, id in ipairs(ids) do
		for name, n in planFiles[id]:gmatch('"monster"%s*:%s*"([^"]+)"%s*,%s*"count"%s*:%s*(%d+)') do
			local k = name:lower()
			if not count[k] then order[#order + 1] = k end
			count[k] = (count[k] or 0) + tonumber(n)
		end
	end
	local defs = {}
	for _, text in ipairs(monsterFiles) do
		local body = text:gsub("<!%-%-.-%-%->", "")
		local name = body:match('<monster%s[^>]-name="([^"]+)"')
		local lo, hi = body:match('<level%s+min="(%d+)"%s+max="(%d+)"')
		if name and lo and not body:find('isboss="1"', 1, true) then
			defs[name:lower()] = {name = name, level = math.floor((tonumber(lo) + tonumber(hi)) / 2),
				exp = tonumber(body:match('<monster%s[^>]-experience="(%d+)"') or 0),
				health = tonumber(body:match('<health%s+now="(%d+)"') or 0),
				minLevel = tonumber(lo), maxLevel = tonumber(hi)}
		end
	end
	local out = {}
	for _, k in ipairs(order) do
		local d = defs[k]
		if not known[k] and d and d.exp > 0 and count[k] >= minSpawns then
			out[#out + 1] = {name = d.name, level = d.level, exp = d.exp, health = d.health, spawns = count[k],
				minLevel = d.minLevel, maxLevel = d.maxLevel}
		end
	end
	table.sort(out, function(a, b) return a.level < b.level or (a.level == b.level and a.name < b.name) end)
	return out
end

-- the experience per hour (before the stage) a player of level L gets: the median of the hunts whose level is within
-- [lo L, hi L]; the window widens until `minHunts` are in it
function M.xpPerHour(hunts, L, win)
	local lo, hi = win.lo, win.hi
	local picked
	for _ = 1, 30 do
		picked = {}
		for _, h in ipairs(hunts) do
			if h.level >= lo * L and h.level <= hi * L then
				picked[#picked + 1] = h.xph
			end
		end
		if #picked >= win.minHunts then break end
		lo, hi = lo - 0.05, hi + 0.05
	end
	if #picked == 0 then return 0, 0 end
	table.sort(picked)
	return picked[math.ceil(#picked / 2)], #picked
end

-- minutes per level at each level 1..maxLevel: {min, hunts}
function M.curve(env, maxLevel)
	local out = {}
	for L = 1, maxLevel do
		local xph, n = M.xpPerHour(env.hunts, L, env.cfg.window)
		xph = xph * env.cfg.multikill * M.stage(env.stages, L) * (env.newcomer and env.newcomer(L) or 1)
		out[L] = {min = xph > 0 and M.expToNext(L) / xph * 60 or math.huge, hunts = n}
		-- O686 phase 3: a factor on the minutes a level (set by --upgrades / --no-upgrades on the command line, see below)
		if env.minutesFactor and out[L].min ~= math.huge then
			out[L].min = out[L].min * env.minutesFactor(L)
		end
	end
	return out
end

-- hours from level a to level b
function M.hours(curve, a, b)
	local m = 0
	for L = a, b - 1 do m = m + curve[L].min end
	return m / 60
end

-- the hall's hunts: {band lo, band hi, name, level} (level: a base hunt's weighted median, a plan's middle)
function M.hallBands(csvText, planFiles)
	local out = {}
	for line in csvText:gmatch("[^\r\n]+") do
		if line:sub(1, 1) ~= "#" and not line:find("^id,") then
			local f = {}
			for v in (line .. ","):gmatch("([^,]*),") do f[#f + 1] = v end
			if f[8] == "hunt" and tonumber(f[11]) and tonumber(f[12]) then
				out[#out + 1] = {tonumber(f[11]), tonumber(f[12]), f[9], tonumber(f[10])}
			end
		end
	end
	for name, text in pairs(planFiles) do
		local a, b = text:match('"level"%s*:%s*%[%s*(%d+)%s*,%s*(%d+)')
		if a then out[#out + 1] = {tonumber(a), tonumber(b), name, (tonumber(a) + tonumber(b)) / 2} end
	end
	return out
end

-- hall hunts within reach of a character of level L: their level inside [lo L, hi L]
function M.hallCount(bands, L, win)
	win = win or {lo = 0.7, hi = 1.3}
	local n = 0
	for _, b in ipairs(bands) do
		if b[4] >= win.lo * L and b[4] <= win.hi * L then n = n + 1 end
	end
	return n
end

-- runs of levels where `fn(L)` is true: {{from, to}, ...}
function M.runs(fromLevel, toLevel, fn)
	local out, start = {}, nil
	for L = fromLevel, toLevel + 1 do
		local bad = L <= toLevel and fn(L)
		if bad and not start then start = L end
		if not bad and start then out[#out + 1] = {start, L - 1}; start = nil end
	end
	return out
end

-- mean of curve[L].min over `n` levels from L
function M.blockMean(curve, L, n)
	local m = 0
	for i = L, L + n - 1 do m = m + curve[i].min end
	return m / n
end

-- the problems --check reports (a list of strings; empty = smooth)
function M.problems(env)
	local lim = env.cfg.limits
	local out = {}
	-- 1. the stage table: contiguous from level 1, steps of at most stageStep
	local st = env.stages
	if #st == 0 or st[1][1] ~= 1 then out[#out + 1] = "stages: the table does not start at level 1" end
	for i = 2, #st do
		if st[i][1] ~= st[i - 1][2] + 1 then
			out[#out + 1] = string.format("stages: hole or overlap between %d and %d", st[i - 1][2], st[i][1])
		end
		local r = st[i][3] / st[i - 1][3]
		if r > lim.stageStep or r < 1 / lim.stageStep then
			out[#out + 1] = string.format("stages: x%g from level %d is a step of %.0f%% after x%g", st[i][3], st[i][1],
				(r - 1) * 100, st[i - 1][3])
		end
	end
	-- 2. minutes per level: no cliff, no spike
	local curve = M.curve(env, lim.toLevel + lim.long * 2)
	for _, w in ipairs({{lim.short, lim.shortRatio}, {lim.long, lim.longRatio}}) do
		local n, lo, hi = w[1], w[2][1], w[2][2]
		local L = lim.fromLevel
		local prev = M.blockMean(curve, L, n)
		L = L + n
		while L + n - 1 <= lim.toLevel + 1 do
			local m = M.blockMean(curve, L, n)
			local r = m / prev
			if r < lo or r > hi then
				out[#out + 1] = string.format("time per level: levels %d-%d take %.2f min a level, x%.2f of the %d before (limit %.2f-%.2f)",
					L, L + n - 1, m, r, n, lo, hi)
			end
			prev = m
			L = L + n
		end
	end
	-- 3. hunts of the pool and of the hall in reach
	for _, r in ipairs(M.runs(lim.fromLevel, lim.toLevel, function(L) return curve[L].hunts < lim.minPoolHunts end)) do
		out[#out + 1] = string.format("pool: levels %d-%d have fewer than %d hunts in reach", r[1], r[2], lim.minPoolHunts)
	end
	local hall = env.cfg.hall
	for _, r in ipairs(M.runs(lim.fromLevel, lim.toLevel, function(L) return M.hallCount(env.bands, L, hall) < hall.minHunts end)) do
		out[#out + 1] = string.format("hall: levels %d-%d have fewer than %d hall hunts within %.1fx-%.1fx", r[1], r[2],
			hall.minHunts, hall.lo, hall.hi)
	end
	-- the narrow window (O139): in the listed level ranges every level has `minHunts` hall hunts within lo-hi x L
	-- (a range's third number, O375, overrides minHunts there)
	local tight = hall.tight
	if tight then
		for _, rg in ipairs(tight.ranges) do
			local need = rg[3] or tight.minHunts
			local a, b = math.max(lim.fromLevel, rg[1]), math.min(lim.toLevel, rg[2])
			for _, r in ipairs(M.runs(a, b, function(L) return M.hallCount(env.bands, L, tight) < need end)) do
				out[#out + 1] = string.format("hall: levels %d-%d have fewer than %d hall hunts within %.1fx-%.1fx", r[1], r[2],
					need, tight.lo, tight.hi)
			end
		end
	end
	return out, curve
end

-- the attack and utility spell unlock levels of every vocation (data/spells): {voc = {level, ...}}
function M.unlockLevels()
	local spells = {}
	local function add(voc, name, level)
		spells[voc] = spells[voc] or {}
		spells[voc][name] = level
	end
	local xml = readAll("data/spells/chaos/spells_chaos.xml"):gsub("<!%-%-.-%-%->", "")
	for block in xml:gmatch("<instant.-</instant>") do
		local head = block:match("<instant([^>]*)>")
		local name, level = head:match('name="([^"]+)"'), tonumber(head:match('level="(%d+)"'))
		for voc in block:gmatch('<vocation name="([^"]+)"') do add(voc, name, level) end
	end
	local first = true
	for line in io.lines("data/spells/stock_spells.csv") do
		if first then first = false else
			local f = {}
			for col in (line .. ","):gmatch("([^,]*),") do f[#f + 1] = col end
			for voc in f[#f]:gmatch("[^;]+") do add(voc, f[2], tonumber(f[5])) end
		end
	end
	local out = {}
	for voc, list in pairs(spells) do
		local lv = {}
		for _, l in pairs(list) do lv[#lv + 1] = l end
		table.sort(lv)
		out[voc] = lv
	end
	return out
end

-- O752: the spells of every vocation with what can become a milestone (spell_milestones_core.lua M.list):
-- {voc = {{id, name, level, forms, awaken, sockets}, ...}}. forms: a row of data/spells/forms.csv; awaken: a row of
-- data/spells/awakened.csv; sockets: a spell id the supports give sockets (chaos_supports_config.lua `none` has none)
function M.classSpells()
	local function ids(path)
		local set, first = {}, true
		for line in io.lines(path) do
			if first then first = false else
				local id = tonumber(line:match("^(%d+),"))
				if id then set[id] = true end
			end
		end
		return set
	end
	local formed, awakened = ids("data/spells/forms.csv"), ids("data/spells/awakened.csv")
	local scfg = dofile("data/lib/chaos_supports_config.lua")
	local none = {}
	for _, id in ipairs(scfg.none or {}) do none[id] = true end
	local per = {}
	local function add(voc, id, name, level)
		per[voc] = per[voc] or {}
		per[voc][name] = {id = id, name = name, level = level, forms = id and formed[id] or false,
			awaken = id and awakened[id] or false, sockets = id ~= nil and not none[id]}
	end
	local xml = readAll("data/spells/chaos/spells_chaos.xml"):gsub("<!%-%-.-%-%->", "")
	for block in xml:gmatch("<instant.-</instant>") do
		local head = block:match("<instant([^>]*)>")
		local name, level = head:match('name="([^"]+)"'), tonumber(head:match('level="(%d+)"'))
		local id = tonumber(head:match('spellid="(%d+)"'))
		for voc in block:gmatch('<vocation name="([^"]+)"') do add(voc, id, name, level) end
	end
	local first = true
	for line in io.lines("data/spells/stock_spells.csv") do
		if first then first = false else
			local f = {}
			for col in (line .. ","):gmatch("([^,]*),") do f[#f + 1] = col end
			for voc in f[#f]:gmatch("[^;]+") do add(voc, tonumber(f[1]), f[2], tonumber(f[5])) end
		end
	end
	local out = {}
	for voc, byName in pairs(per) do
		local list = {}
		for _, s in pairs(byName) do list[#list + 1] = s end
		table.sort(list, function(a, b) return a.level < b.level or (a.level == b.level and a.name < b.name) end)
		out[voc] = list
	end
	return out, scfg
end

-- O752: the milestone lists of every vocation {voc = list} (spell_milestones_core.lua M.list) and the config
function M.milestones()
	ChaosSpellMilestonesCore = nil
	local K = dofile("data/scripts/chaos/spell_milestones_core.lua") or ChaosSpellMilestonesCore
	local cfg = dofile("data/scripts/chaos/spell_milestones_config.lua")
	local spells, scfg = M.classSpells()
	local out = {}
	for voc, list in pairs(spells) do
		out[voc] = K.list(cfg, list, scfg)
	end
	return out, cfg, K
end

-- the longest stretch below `upTo` without a new spell: {gap, from, to}
function M.longestSpellGap(levels, upTo)
	local best = {0, 0, 0}
	for i = 2, #levels do
		if levels[i] - levels[i - 1] > best[1] and levels[i - 1] < upTo then
			best = {levels[i] - levels[i - 1], levels[i - 1], levels[i]}
		end
	end
	return best
end

-- the longest stretch between two unlocks that starts in [from, to] (the first hour, O241): {gap, from, to}
function M.earlyGap(levels, from, to)
	local best = {0, 0, 0}
	for i = 2, #levels do
		local a, b = levels[i - 1], levels[i]
		if a >= from and a <= to and b - a > best[1] then
			best = {b - a, a, b}
		end
	end
	return best
end

-- Only repository constants enter the shell. LuaJIT may report a successful
-- close even on command failure, so require the shell's completion marker.
local function inputFiles(dir, ext, nested)
	local cmd
	if package.config:sub(1, 1) == "\\" then
		cmd = "dir /b /a-d /s " .. dir:gsub("/", "\\") .. "\\*." .. ext
	else
		cmd = "find " .. dir .. " -maxdepth " .. (nested and 2 or 1) .. " -type f -name '*." .. ext .. "'"
	end
	local pipe = assert(io.popen(cmd .. " && echo DONE"))
	local files, complete, rootFound, childFound = {}, false, false, false
	for line in pipe:lines() do
		-- dir /s returns absolute paths. Keep exactly the original glob depths.
		local name = line:gsub("\\", "/"):match("^.*" .. dir .. "/(.+)%." .. ext .. "$")
		if line == "DONE" then
			complete = true
		elseif name and not name:find("/") then
			rootFound = true
			files[#files + 1] = dir .. "/" .. name .. "." .. ext
		elseif nested and name and name:match("^[^/]+/[^/]+$") then
			childFound = true
			files[#files + 1] = dir .. "/" .. name .. "." .. ext
		end
	end
	pipe:close()
	assert(complete, "failed to list " .. dir .. " (*." .. ext .. ")")
	assert(rootFound, "no files matching " .. dir .. "/*." .. ext)
	assert(not nested or childFound, "no files matching " .. dir .. "/*/*." .. ext)
	table.sort(files)
	return files
end

function M.load(opts)
	opts = opts or {}
	ChaosPaceCore = nil
	local P = dofile("data/scripts/chaos/pace_core.lua") or ChaosPaceCore
	local env = {P = P}
	env.pace = dofile("data/scripts/chaos/pace_config.lua")
	env.pool = dofile("data/scripts/chaos/bounty_pool.lua")
	env.cfg = dofile("data/scripts/chaos/progression_config.lua")
	-- the newcomer bonus of low levels (O370, catchup_config.lua newcomer): a factor on the experience per hour
	if not opts.noNewcomer then
		ChaosCatchupCore = nil
		local K = dofile("data/scripts/chaos/catchup_core.lua") or ChaosCatchupCore
		local ccfg = dofile("data/scripts/chaos/catchup_config.lua")
		env.newcomer = function(L) return 1 + K.newcomerPct(ccfg, L) / 100 end
	end
	env.stages = M.stagesFromText(readAll(opts.stagesFile or "tools/late_game.py"), opts.spPace)
	-- paceKillsPerHour out of tools/spawn_tuning.json (two arrays of {level, kills})
	local js = readAll("tools/spawn_tuning.json")
	local blk = js:match('"paceKillsPerHour"%s*:%s*(%b{})')
	local kph = {}
	for _, key in ipairs({"base", "scaled"}) do
		local arr = blk:match('"' .. key .. '"%s*:%s*(%b[])')
		kph[key] = {}
		for a, b in arr:gmatch("%[%s*(%d+)%s*,%s*(%d+)%s*%]") do
			kph[key][#kph[key] + 1] = {tonumber(a), tonumber(b)}
		end
	end
	env.kph = kph
	local plans = {}
	for _, path in ipairs(inputFiles("tools/areaplan/plans", "json")) do
		plans[path:match("([^/]+)%.json$")] = readAll(path)
	end
	-- O375: the planned monsters the generated pool does not list yet (M.plannedMonsters)
	if not opts.poolOnly then
		local files = {}
		for _, path in ipairs(inputFiles("data/monster/monsters/chaos", "xml", true)) do
			files[#files + 1] = readAll(path)
		end
		env.planned = M.plannedMonsters(env.pool, plans, files)
		local hunt = {}
		for _, e in ipairs(env.pool.hunt) do hunt[#hunt + 1] = e end
		for _, e in ipairs(env.planned) do hunt[#hunt + 1] = e end
		env.pool = {hunt = hunt, bosses = env.pool.bosses}
	end
	env.hunts = M.hunts(P, env.pace, env.pool, kph)
	env.bands = M.hallBands(readAll("tools/hall_hunts.csv"), plans)
	return env
end

if ChaosProgressionLib then
	return M
end

-- ---------------------------------------------------------------- command line
-- Flags in any position: --no-newcomer, and (O686 phase 3, docs/SPELL_UPGRADES.md 5.3 and 5.6; server/README.md "Monster health curve and the
-- models (O686 phase 3)"). O709: the spell upgrades are live (spell_ranks_config.lua `enabled`), so with no flag the model runs in the upgrades mode:
--   --upgrades     (the default while `enabled` is true) the typical character with the spell ranks on: the monsters have H (spell_ranks_config.lua
--                  `health`), the character's damage has the typical gain G (spell_upgrade_balance_config.lua `typical`, held to the derivation by
--                  spell_upgrade_model.py), so a level takes H / G of the minutes (within 3% of 1: the design's promise) and --check holds the same
--                  smoothness limits
--   --sp-pace      (O1052) the stages of late_game.py SP_PACE_LATE in place of LATE_STAGES: the Spell Point pace that
--                  spell_ranks_config.lua refXpPerHour holds (spell_upgrade_model.py reads the curve with it)
--   --today        the numbers with the switch off (what the model said before O709): no H, no gain
--   --no-upgrades  the character with no ranks, no Forms, no combos, no awakening: the monsters have H and the damage has nothing, a level
--                  takes H x the minutes; prints the hours to reach levels against the typical character (design 5.6), or with --check the
--                  same limits on that curve (it is slower, so the "minutes a level" ceilings may not hold: the report says which)
local flags, args = {}, {}
for _, a in ipairs(arg or {}) do
	if a == "--no-newcomer" or a == "--upgrades" or a == "--no-upgrades" or a == "--today" or a == "--detail" or a == "--sp-pace" then
		flags[a] = true
	else
		args[#args + 1] = a
	end
end
local mode = args[1]
local env = M.load({noNewcomer = flags["--no-newcomer"], spPace = flags["--sp-pace"]})
local rcfg = dofile("data/scripts/chaos/spell_ranks_config.lua")
if not flags["--today"] and not flags["--no-upgrades"] and rcfg.enabled then
	flags["--upgrades"] = true
end
if flags["--upgrades"] or flags["--no-upgrades"] then
	local ranks = dofile("data/scripts/chaos/spell_ranks_core.lua")
	local bal = dofile("data/scripts/chaos/spell_upgrade_balance_config.lua")
	local function H(L) return ranks.healthFactor(L, rcfg) end
	local function G(L) return ranks.interp(bal.typical, L, 1) end
	env.minutesFactor = flags["--no-upgrades"] and H or function(L) return H(L) / G(L) end
	-- stderr: the tools that read --curve-json and the tables parse stdout (O709: the upgrades mode is the default now)
	io.stderr:write((flags["--no-upgrades"] and "spell upgrades: the character with none (the monsters have H, the damage has no gain)"
		or "spell upgrades: ON for the typical character (the monsters have H, the damage the typical gain)") .. "\n")
end
local problems, curve = M.problems(env)
if mode == "--spells" then
	local names = {}
	local lv = M.unlockLevels()
	for voc in pairs(lv) do names[#names + 1] = voc end
	table.sort(names)
	-- O752: the spell path milestones (spell_milestones_config.lua): new spells, support sockets, Form tiers, awakening gates and slots
	local ms, mcfg, K = M.milestones()
	print(string.format("| Class | Spells | Last spell | Longest stretch without a new spell in levels 8-35 | Longest stretch without a new spell below level 300 | After the last spell | Milestones %d-%d | Longest stretch without a milestone %d-%d (limit %d) |",
		mcfg.from, mcfg.to, mcfg.from, mcfg.to, mcfg.limit))
	print("|---|---|---|---|---|---|---|---|")
	for _, voc in ipairs(names) do
		local g = M.longestSpellGap(lv[voc], 300)
		local last = lv[voc][#lv[voc]]
		local e = M.earlyGap(lv[voc], 8, 35)
		local _, best = K.gaps(ms[voc] or {}, mcfg.from, mcfg.to)
		print(string.format("| %s | %d | %d | %d levels (%d to %d) | %d levels (%d to %d) | %d levels to %d | %d | %d levels (%d to %d) |", voc, #lv[voc], last,
			e[1], e[2], e[3], g[1], g[2], g[3], mcfg.to - last, mcfg.to, K.count(ms[voc] or {}, mcfg.from, mcfg.to), best.gap, best.from, best.to))
	end
	if flags["--detail"] then
		-- every milestone level of every class from `from` (the kinds at that level)
		for _, voc in ipairs(names) do
			local parts, at, kinds = {}, nil, {}
			local function flush()
				if at then
					local seen, ks = {}, {}
					for _, k in ipairs(kinds) do if not seen[k] then seen[k] = true; ks[#ks + 1] = k end end
					parts[#parts + 1] = at .. " " .. table.concat(ks, "+")
				end
			end
			for _, m in ipairs(ms[voc] or {}) do
				if m.level >= mcfg.from and m.level <= mcfg.to then
					if m.level ~= at then flush(); at, kinds = m.level, {} end
					kinds[#kinds + 1] = m.kind
				end
			end
			flush()
			print(voc .. ": " .. table.concat(parts, ", "))
		end
	end
	return
end
if mode == "--curve-json" then
	-- O542: the expected minutes per level (level L to L + 1) as JSON, for the journey bot report (server/tools/journey_report.py)
	local maxL = tonumber(args[2]) or 100
	local parts = {}
	for L = 1, maxL do
		local c = curve[L]
		if c and c.min ~= math.huge then parts[#parts + 1] = string.format('"%d":%.4f', L, c.min) end
	end
	print('{"source":"progression_model.lua","levels":{' .. table.concat(parts, ",") .. '}}')
	return
end
if mode == "--check" then
	-- O752: every class sees a spell path milestone at least every `limit` levels (spell_milestones_config.lua)
	local ms, mcfg, K = M.milestones()
	if mcfg.enabled then
		for _, p in ipairs(K.problems(mcfg, ms)) do problems[#problems + 1] = p end
	end
	for _, p in ipairs(problems) do print("progression: " .. p) end
	if #problems > 0 then
		os.exit(1)
	end
	print(string.format("progression: smooth (%d stage rows, levels %d-%d, %d hall hunts, %d pool hunts)", #env.stages,
		env.cfg.limits.fromLevel, env.cfg.limits.toLevel, #env.bands, #env.hunts))
	if mcfg.enabled then
		print(string.format("progression: spell milestones: every class sees one at least every %d levels from %d to %d", mcfg.limit,
			mcfg.from, mcfg.to))
	end
	return
end
-- the table
local lim = env.cfg.limits
print("| Levels | Stage | Minutes a level (start - end) | Hours | Pool hunts in reach | Hall hunts in reach |")
print("|---|---|---|---|---|---|")
local cuts = {8, 20, 50, 100, 150, 200, 300, 400, 500, 600, 700, 800, 1000, 1300, 1600, 2000, 2200, 2500}
for i = 1, #cuts - 1 do
	local a, b = cuts[i], cuts[i + 1]
	local hmin = math.huge
	for L = a, b - 1 do hmin = math.min(hmin, M.hallCount(env.bands, L, env.cfg.hall)) end
	print(string.format("| %d-%d | x%g to x%g | %.2f - %.2f | %.1f | %d | %d (fewest) |", a, b, M.stage(env.stages, a),
		M.stage(env.stages, b - 1), M.blockMean(curve, a, 5), M.blockMean(curve, b - 5, 5), M.hours(curve, a, b),
		curve[math.floor((a + b) / 2)].hunts, hmin))
end
print(string.format("levels %d to 1000: %.1f hours; to %d: %.1f hours", lim.fromLevel, M.hours(curve, lim.fromLevel, 1000),
	lim.toLevel, M.hours(curve, lim.fromLevel, lim.toLevel)))
if flags["--no-upgrades"] then
	-- design 5.6: the hours to a level of the character with no upgrades against the typical one (the monsters have H, the damage nothing)
	local f = env.minutesFactor
	env.minutesFactor = nil
	local base = M.curve(env, lim.toLevel)
	env.minutesFactor = f
	print("| Level | Hours, typical | Hours, no upgrades | More | Experience an hour |")
	print("|---|---|---|---|---|")
	for _, L in ipairs({100, 500, 1000, 1500, 2000, 2200, 2500}) do
		local a, b = M.hours(base, lim.fromLevel, L), M.hours(curve, lim.fromLevel, L)
		print(string.format("| %d | %.0f | %.0f | +%.0f%% | -%.0f%% |", L, a, b, (b / a - 1) * 100, (1 - 1 / env.minutesFactor(L)) * 100))
	end
end
for _, p in ipairs(problems) do print("progression: " .. p) end
