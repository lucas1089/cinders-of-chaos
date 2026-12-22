-- Goal Board (O876): pure logic, no engine calls. Used by goalboard.lua and server/tests/goalboard_test.lua. Numbers and texts:
-- goalboard_config.lua. Overview: server/README.md "Goal Board (O876)".
--
--   K.lang(code)                 -> "en" | "pt"
--   K.text(pair, lang, ...)      a {en, pt} pair in that language, string.format with the arguments
--   K.candidates(cfg, facts)     -> every goal the facts give: {key, kind, args, why, whyArgs, cur, max, where}
--   K.score(cfg, goal)           -> weight of its kind + 40 x its progress
--   K.pick(cfg, facts)           -> the goals shown: sorted by score (then key), at most cfg.max
--   K.view(cfg, facts, lang)     -> the client's payload {title, rows = [{key, kind, title, why, cur, max, where}], none}
--   K.sig(view)                  -> what the player sees, as a string (unchanged: no push)
--   K.waystoneBest(doneKeys)     -> the highest tier of a waystone atlas `done` set ("m<map>.<tier>" keys, "r<tier>")
--   K.nextBonus(setRow)          -> the piece count of the next set bonus above the count worn, or nil
--
-- facts = {level, cap,
--   unlock = {level, title = {en, pt}} | nil                         the next system the top menu reveals
--   pinnacle = {bosses = {{key, name, minLevel, have = {n1..n4}, uber = n}}} | nil
--   greater = {best, firstTier, open} | nil                          open = the character may run it (a Greater Rift Key seen / level)
--   waystone = {best, tiers, fromLevel} | nil
--   sets = {{key, name, count, total, bonuses = {n, ...}}} | nil}
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosGoalBoardCore = ChaosGoalBoardCore or {}
local K = ChaosGoalBoardCore

local floor, max, min = math.floor, math.max, math.min

function K.lang(code)
	code = tostring(code or "en"):lower()
	return code:sub(1, 2) == "pt" and "pt" or "en"
end

function K.text(pair, lang, ...)
	local s
	if type(pair) == "table" then
		s = pair[K.lang(lang)] or pair.en or ""
	else
		s = tostring(pair or "")
	end
	if select("#", ...) > 0 then
		local ok, out = pcall(string.format, s, ...)
		return ok and out or s
	end
	return s
end

local function num(v, d)
	v = tonumber(v)
	if v == nil or v ~= v then
		return d or 0
	end
	return v
end

function K.waystoneBest(done)
	local best = 0
	for k, on in pairs(done or {}) do
		if on then
			local t = tostring(k):match("^m%d+%.(%d+)$") or tostring(k):match("^r(%d+)$")
			t = tonumber(t)
			if t and t > best then
				best = t
			end
		end
	end
	return best
end

function K.nextBonus(row)
	local count = num(row and row.count)
	local best
	for _, n in ipairs(row and row.bonuses or {}) do
		n = num(n)
		if n > count and (not best or n < best) then
			best = n
		end
	end
	return best
end

-- ---------------------------------------------------------------- the goals of each source
local function add(out, g)
	g.cur = max(0, num(g.cur))
	g.max = max(1, num(g.max, 1))
	if g.cur > g.max then
		g.cur = g.max
	end
	out[#out + 1] = g
end

local function pinnacleGoals(cfg, facts, out)
	local p = facts.pinnacle
	if not p or type(p.bosses) ~= "table" then
		return
	end
	local level = num(facts.level)
	local anyOpen = false
	for _, b in ipairs(p.bosses) do
		if level >= num(b.minLevel) then
			anyOpen = true
			local have, kinds, missing = b.have or {}, 0, {}
			for kind = 1, 4 do
				if num(have[kind]) > 0 then
					kinds = kinds + 1
				else
					missing[#missing + 1] = kind
				end
			end
			if num(b.uber) > 0 then
				add(out, {key = "uber_" .. tostring(b.key), kind = "uber", args = {b.name}, why = "uberWhy", whyArgs = {num(b.uber)},
					cur = 1, max = 1, where = cfg.where.uber})
			end
			if kinds == 4 then
				add(out, {key = "pinnacle_" .. tostring(b.key), kind = "pinnacleReady", source = "pinnacle", args = {b.name},
					why = "pinnacleReadyWhy", whyArgs = {}, cur = 4, max = 4, where = cfg.where.pinnacle})
			else
				add(out, {key = "pinnacle_" .. tostring(b.key), kind = "pinnacle", args = {b.name, kinds}, why = "pinnacleWhy",
					whyArgs = {}, missing = missing, cur = kinds, max = 4, where = cfg.where.pinnacle})
			end
		end
	end
	if not anyOpen then
		local first
		for _, b in ipairs(p.bosses) do
			if not first or num(b.minLevel) < num(first.minLevel) then
				first = b
			end
		end
		-- only within reach: a character more than 600 levels under the first boss has nearer goals
		if first and num(first.minLevel) - level <= 600 then
			add(out, {key = "pinnacle_next", kind = "pinnacleNext", source = "pinnacle", args = {num(first.minLevel), first.name},
				why = "pinnacleNextWhy", whyArgs = {}, cur = level, max = num(first.minLevel), where = cfg.where.pinnacle})
		end
	end
end

local function greaterGoal(cfg, facts, out)
	local g = facts.greater
	if not g or not g.open then
		return
	end
	local first = num(g.firstTier, 16)
	local best = num(g.best)
	if best < first then
		add(out, {key = "greater", kind = "greaterFirst", source = "greater", args = {first}, why = "greaterFirstWhy", whyArgs = {},
			cur = 0, max = 1, where = cfg.where.greater})
	else
		-- progress: how far above the first tier the best is, against the next (a climb, never full)
		add(out, {key = "greater", kind = "greater", args = {best + 1}, why = "greaterWhy", whyArgs = {best},
			cur = best - first + 1, max = best - first + 2, where = cfg.where.greater})
	end
end

local function waystoneGoal(cfg, facts, out)
	local w = facts.waystone
	if not w then
		return
	end
	local tiers = num(w.tiers, cfg.waystone.tiers)
	local from = num(w.fromLevel, cfg.waystone.fromLevel)
	local best = num(w.best)
	if num(facts.level) < from then
		return
	end
	if best <= 0 then
		add(out, {key = "waystone", kind = "waystoneFirst", source = "waystone", args = {}, why = "waystoneFirstWhy",
			whyArgs = {from}, cur = 0, max = 1, where = w.atlas and cfg.where.waystone or nil})
	elseif best < tiers then
		add(out, {key = "waystone", kind = "waystone", args = {best + 1}, why = "waystoneWhy", whyArgs = {best, tiers},
			cur = best, max = tiers, where = w.atlas and cfg.where.waystone or nil})
	end
end

local function setGoals(cfg, facts, out)
	for _, s in ipairs(facts.sets or {}) do
		local nextN = K.nextBonus(s)
		local count = num(s.count)
		if nextN and count > 0 then
			add(out, {key = "set_" .. tostring(s.key), kind = "sets", args = {s.name, count, num(s.total)}, why = "setsWhy",
				whyArgs = {nextN - count}, cur = count, max = nextN, where = cfg.where.sets})
		end
	end
end

local function unlockGoal(cfg, facts, out)
	local u = facts.unlock
	local level = num(facts.level)
	if not u or num(u.level) <= level then
		return
	end
	add(out, {key = "unlock", kind = "unlock", args = {num(u.level), u.title}, why = "unlockWhy", whyArgs = {num(u.level) - level},
		cur = level, max = num(u.level), where = cfg.where.unlock})
end

local function levelGoal(cfg, facts, out)
	local level = num(facts.level)
	local cap = num(facts.cap, cfg.levelCap)
	if level <= 0 or level >= cap then
		return
	end
	local step = cfg.level.step
	local target = min(cap, (floor(level / step) + 1) * step)
	add(out, {key = "level", kind = "level", args = {target}, why = "levelWhy", whyArgs = {cap}, cur = level, max = target,
		where = cfg.where.level})
end

function K.candidates(cfg, facts)
	local out = {}
	facts = facts or {}
	unlockGoal(cfg, facts, out)
	pinnacleGoals(cfg, facts, out)
	greaterGoal(cfg, facts, out)
	waystoneGoal(cfg, facts, out)
	setGoals(cfg, facts, out)
	levelGoal(cfg, facts, out)
	return out
end

local SOURCE = {pinnacle = "pinnacle", pinnacleReady = "pinnacle", pinnacleNext = "pinnacle", uber = "uber", greater = "greater",
	greaterFirst = "greater", waystone = "waystone", waystoneFirst = "waystone", sets = "sets", unlock = "unlock", level = "level"}
K.SOURCE = SOURCE

function K.score(cfg, g)
	local w = cfg.weights[SOURCE[g.kind] or ""] or 0
	return w + 40 * (num(g.cur) / max(1, num(g.max, 1)))
end

function K.pick(cfg, facts)
	local all = K.candidates(cfg, facts)
	-- the level milestone fills only a board that would be short of its minimum
	local list, filler = {}, nil
	for _, g in ipairs(all) do
		if g.kind == "level" then
			filler = g
		else
			list[#list + 1] = g
		end
	end
	for _, g in ipairs(list) do
		g.score = K.score(cfg, g)
	end
	table.sort(list, function(a, b)
		if a.score ~= b.score then
			return a.score > b.score
		end
		return a.key < b.key
	end)
	local out = {}
	for i = 1, min(#list, cfg.max) do
		out[i] = list[i]
	end
	if filler and #out < cfg.min then
		filler.score = K.score(cfg, filler)
		out[#out + 1] = filler
	end
	return out
end

local function argsIn(args, lang)
	local out = {}
	for i, a in ipairs(args or {}) do
		out[i] = type(a) == "table" and K.text(a, lang) or a
	end
	return out
end

local unpack = table.unpack or unpack

function K.view(cfg, facts, lang)
	local tx = cfg.texts
	local rows = {}
	for _, g in ipairs(K.pick(cfg, facts)) do
		local title = K.text(tx[g.kind], lang, unpack(argsIn(g.args, lang)))
		local why
		if g.missing then
			local names = {}
			for _, kind in ipairs(g.missing) do
				names[#names + 1] = K.text(tx.kinds[kind], lang)
			end
			why = K.text(tx[g.why], lang, table.concat(names, ", "))
		else
			why = K.text(tx[g.why], lang, unpack(argsIn(g.whyArgs, lang)))
		end
		rows[#rows + 1] = {key = g.key, kind = SOURCE[g.kind] or g.kind, title = title, why = why, cur = g.cur, max = g.max,
			where = g.where}
	end
	return {title = K.text(tx.title, lang), rows = rows, none = #rows == 0 and K.text(tx.none, lang) or nil}
end

function K.sig(view)
	local parts = {}
	for _, r in ipairs(view and view.rows or {}) do
		parts[#parts + 1] = table.concat({tostring(r.key), tostring(r.title), tostring(r.why), tostring(r.cur), tostring(r.max), tostring(r.where)}, "|")
	end
	return table.concat(parts, "\n")
end

return K
