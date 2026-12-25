-- Sendas Errantes / Wandering Paths (O964): the pure part (no engine calls), shared by wandering_paths.lua,
-- tools/wandering_paths_numbers.lua and tests/wandering_paths_test.lua. server/README.md "Sendas Errantes (O964)";
-- numbers in wandering_paths_config.lua.
--   hunts      the endgame hunts with a level band and a spot: data/lib/chaos_hunt_places.lua (base map) or the zones
--              of a campaign world (<id>-campaign.json)
--   build      a path from a seed: the hunt in the level window, 1-3 modifiers, the gold options bought, the rerolls
--   prices     the gold options in minutes of the one gold curve (hunt_gold_config.lua `hunting`)
--   effects    rift_core.lua R.effects on the modifiers; the rewards (capped); the extra monsters of a kill
--   session    members, time, leaving the hunt, death
--   payload    what the client window and the HUD get
-- A path is {hunt, level, tier, mods = {{key, value}, ...}, bits, rerolls, seed}. Every random number comes from a
-- seeded generator (P.lcg), so the same seed, level and options give the same path after a relog.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
if not ChaosRiftCore then
	dofile("data/scripts/chaos/rift_core.lua")
end

ChaosWanderingPathsCore = ChaosWanderingPathsCore or {}
local P = ChaosWanderingPathsCore
local R = ChaosRiftCore
local floor, max, min = math.floor, math.max, math.min

P.ROMAN = {"I", "II", "III", "IV", "V"}
P.OPTIONS = {"raise", "addmod", "harder"} -- the risk options, cheapest first (the model holds the order)

-- ===================================================================== helpers
-- a seeded generator: rand(a, b) inclusive (Park-Miller, the tests' own)
function P.lcg(seed)
	local s = floor(tonumber(seed) or 1) % 2147483647
	if s <= 0 then
		s = s + 2147483646
	end
	return function(a, b)
		s = (s * 16807) % 2147483647
		if b == nil then
			return s / 2147483647
		end
		if b <= a then
			return a
		end
		return a + s % (b - a + 1)
	end
end

local function weighted(rows, rand)
	local total = 0
	for _, r in ipairs(rows) do
		total = total + r[2]
	end
	if total <= 0 then
		return rows[1] and rows[1][1]
	end
	local roll, acc = rand(1, total), 0
	for _, r in ipairs(rows) do
		acc = acc + r[2]
		if roll <= acc then
			return r[1]
		end
	end
	return rows[#rows][1]
end
P.weighted = weighted

local function hasBit(bits, b)
	return floor((tonumber(bits) or 0) / b) % 2 == 1
end
P.hasBit = hasBit

local function isPos(p)
	return type(p) == "table" and type(p.x) == "number" and type(p.y) == "number" and type(p.z) == "number"
end
P.isPos = isPos

-- linear between the points, flat beyond (the gold curve)
function P.lerp(points, x)
	if x <= points[1][1] then
		return points[1][2]
	end
	for i = 2, #points do
		local a, b = points[i - 1], points[i]
		if x <= b[1] then
			return a[2] + (b[2] - a[2]) * (x - a[1]) / (b[1] - a[1])
		end
	end
	return points[#points][2]
end

-- problems of the config (strings); empty when usable
function P.validate(cfg)
	local out = {}
	if type(cfg) ~= "table" then
		return {"no config"}
	end
	if type(cfg.opcode) ~= "number" then
		out[#out + 1] = "no opcode"
	end
	local st = cfg.storage or {}
	for k, v in pairs(st) do
		if type(v) ~= "number" or v < (st.base or 0) or v > (st.last or 0) then
			out[#out + 1] = "storage " .. k .. " outside the block"
		end
	end
	local seen = {}
	local sides = {prefix = 0, suffix = 0, boon = 0}
	for _, m in ipairs(cfg.mods or {}) do
		if seen[m.key] then
			out[#out + 1] = "modifier " .. m.key .. " twice"
		end
		seen[m.key] = true
		local s = m.boon and "boon" or m.side
		if not sides[s] then
			out[#out + 1] = "modifier " .. m.key .. " has no side"
		else
			sides[s] = sides[s] + 1
		end
		if m.boon and m.reward then
			out[#out + 1] = "boon " .. m.key .. " has a reward of its own"
		end
	end
	for _, k in ipairs({"twin", "wrath", "fragile"}) do
		if seen[k] then
			out[#out + 1] = "modifier " .. k .. " stays out of an open hunt"
		end
	end
	if #(cfg.mods or {}) ~= 34 then
		out[#out + 1] = "want 34 modifiers (25 of the waystones, 9 of the rifts), have " .. #(cfg.mods or {})
	end
	local o = cfg.options or {}
	local last = 0
	for _, k in ipairs(P.OPTIONS) do
		local m = o[k] and o[k].minutes
		if type(m) ~= "number" or m <= last then
			out[#out + 1] = "option " .. k .. " must cost more minutes than the one before"
		end
		last = type(m) == "number" and m or last
	end
	if not (o.reroll and o.reroll.minutes and o.reroll.minutes > 0) then
		out[#out + 1] = "reroll has no price"
	end
	local hc = cfg.hitCap
	if type(hc) ~= "table" or (hc.enabled and not (type(hc.share) == "number" and hc.share > 0 and hc.share <= 1)) then
		out[#out + 1] = "hitCap needs a share in (0, 1]"
	end
	return out
end

-- the hit cap of a path (a source of ChaosHitCap): the share that caps one hit of a monster tagged `tag` (X.mon: {sid, elite})
-- on a character walking the path `victimSid`; nil when the monster is not that path's, the victim walks no path or the cap is off
function P.capShare(cfg, tag, victimSid)
	local hc = cfg and cfg.hitCap
	if type(hc) ~= "table" or not hc.enabled or type(tag) ~= "table" or tag.sid == nil or victimSid == nil or tag.sid ~= victimSid then
		return nil
	end
	local share = tonumber(hc.share)
	if not share or share <= 0 then
		return nil
	end
	return share
end

-- ===================================================================== modifiers
function P.modDef(cfg, key)
	return R.modDef(cfg, key)
end

function P.sideOf(def)
	if not def then
		return nil
	end
	return def.boon and "boon" or def.side
end

function P.tierOf(cfg, level)
	local t = 1 + floor(((tonumber(level) or 0) - (cfg.tierFrom or 400)) / (cfg.perTier or 150))
	return max(1, min(t, cfg.maxTier or 15))
end

-- indexes of cfg.mods a path may still get: not held, no group conflict, room on its side, its minTier reached;
-- opts.boons: boons only (true) / no boons (false) / both (nil)
function P.pool(cfg, tier, mods, boons)
	local have, count = {}, {prefix = 0, suffix = 0, boon = 0}
	for _, m in ipairs(mods) do
		have[m.key] = true
		local s = P.sideOf(R.modDef(cfg, m.key))
		if s then
			count[s] = count[s] + 1
		end
	end
	local room = cfg.room or {}
	local out = {}
	for i, def in ipairs(cfg.mods) do
		local s = P.sideOf(def)
		local kindOk = boons == nil or (boons == true) == (s == "boon")
		if kindOk and not have[def.key] and count[s] < (room[s] or 0) and R.modAllowed(def, tier) and R.modWeight(def) > 0 then
			local clash = false
			for k in pairs(have) do
				if R.modConflict(def, R.modDef(cfg, k)) then
					clash = true
					break
				end
			end
			if not clash then
				out[#out + 1] = i
			end
		end
	end
	return out
end

local function sortMods(cfg, mods)
	table.sort(mods, function(a, b)
		local _, ia = R.modDef(cfg, a.key)
		local _, ib = R.modDef(cfg, b.key)
		return (ia or 0) < (ib or 0)
	end)
	return mods
end

-- adds up to `count` modifiers (weighted, gated by the tier); returns the added ones. boons as P.pool.
function P.add(cfg, path, count, rand, boons)
	local added = {}
	for _ = 1, count do
		if #path.mods >= (cfg.maxMods or 4) then
			break
		end
		local list = P.pool(cfg, path.tier, path.mods, boons)
		if #list == 0 then
			break
		end
		local rows = {}
		for _, i in ipairs(list) do
			rows[#rows + 1] = {i, R.modWeight(cfg.mods[i])}
		end
		local def = cfg.mods[weighted(rows, rand)]
		local m = {key = def.key, value = R.rollValue(def, rand, path.tier, cfg)}
		path.mods[#path.mods + 1] = m
		added[#added + 1] = m
	end
	sortMods(cfg, path.mods)
	return added
end

function P.countOf(cfg, mods, side)
	local n = 0
	for _, m in ipairs(mods or {}) do
		if P.sideOf(R.modDef(cfg, m.key)) == side then
			n = n + 1
		end
	end
	return n
end

-- ===================================================================== hunts
-- the hunts from the places file (data/lib/chaos_hunt_places.lua: `places` with an arrival, `base` with a dest) and a
-- campaign world's zones (copy 0's start and box); only hunts whose level (the middle of the band) is minHuntLevel+
function P.hunts(cfg, places, campaign)
	local out, seen = {}, {}
	local function add(id, name, band, at, box)
		if type(band) ~= "table" or not isPos(at) then
			return
		end
		local lo, hi = tonumber(band[1]) or 0, tonumber(band[2]) or 0
		if hi <= 0 or hi < lo then
			hi = lo
		end
		local lv = floor((lo + hi) / 2 + 0.5)
		if lv < (cfg.minHuntLevel or 400) or seen[tostring(id)] then
			return
		end
		seen[tostring(id)] = true
		out[#out + 1] = {id = tostring(id), name = tostring(name or id), lo = lo, hi = hi, level = lv,
			at = {x = at.x, y = at.y, z = at.z}, box = box}
	end
	if type(places) == "table" then
		for _, e in ipairs(type(places.places) == "table" and places.places or {}) do
			add(e.id, e.name, e.level, e.arrival)
		end
		for _, e in ipairs(type(places.base) == "table" and places.base or {}) do
			add(e.id, e.name, e.level, e.dest or e.arrival)
		end
	end
	if type(campaign) == "table" then
		for _, z in ipairs(type(campaign.zones) == "table" and campaign.zones or {}) do
			local c = type(z.copies) == "table" and z.copies[1] or z
			local at = P.toPos(c.start or c.entry or z.start or z.entry)
			local box = P.toBox(c.box or z.box)
			add(z.id, z.name, z.level, at, box)
		end
	end
	table.sort(out, function(a, b)
		if a.level == b.level then
			return a.id < b.id
		end
		return a.level < b.level
	end)
	return out
end

-- {x, y, z} / [x, y, z] -> {x =, y =, z =}
function P.toPos(p)
	if isPos(p) then
		return p
	end
	if type(p) == "table" and type(p[1]) == "number" and type(p[2]) == "number" then
		return {x = p[1], y = p[2], z = tonumber(p[3]) or 7}
	end
	return nil
end

-- a box {x1, y1, x2, y2, z1, z2} from the campaign's forms ([x1, y1, x2, y2, z] or {from, to}); nil when unknown
function P.toBox(b)
	if type(b) ~= "table" then
		return nil
	end
	if type(b[1]) == "number" and type(b[4]) == "number" then
		local z = tonumber(b[5]) or 7
		return {x1 = min(b[1], b[3]), y1 = min(b[2], b[4]), x2 = max(b[1], b[3]), y2 = max(b[2], b[4]), z1 = z - 2, z2 = z + 2}
	end
	local f, t = P.toPos(b.from), P.toPos(b.to)
	if f and t then
		return {x1 = min(f.x, t.x), y1 = min(f.y, t.y), x2 = max(f.x, t.x), y2 = max(f.y, t.y), z1 = min(f.z, t.z) - 2,
			z2 = max(f.z, t.z) + 2}
	end
	return nil
end

-- the area of a hunt: its box, else `area.radius` round its spot and `area.floors` floors up and down. O977: a box always holds the
-- arrival (X.enter teleports the members there; an arrival outside its own box would end the path for "left" after leaveSeconds)
function P.area(cfg, hunt)
	local at = hunt.at
	if hunt.box then
		local b = hunt.box
		if not isPos(at) or P.inArea(b, at) then
			return b
		end
		return {x1 = min(b.x1, at.x), y1 = min(b.y1, at.y), x2 = max(b.x2, at.x), y2 = max(b.y2, at.y), z1 = min(b.z1, at.z),
			z2 = max(b.z2, at.z)}
	end
	local a = cfg.area or {}
	local r, f = a.radius or 60, a.floors or 2
	return {x1 = at.x - r, y1 = at.y - r, x2 = at.x + r, y2 = at.y + r, z1 = at.z - f, z2 = at.z + f}
end

-- THE area test of a path (O977: the one definition). The server's tick (a member out of it for leaveSeconds leaves the path), its
-- monsters, rewards and hooks, and the tester helper's guide, monster list and route (P.areaTest) all ask this function.
function P.inArea(box, pos)
	return box ~= nil and isPos(pos) and pos.x >= box.x1 and pos.x <= box.x2 and pos.y >= box.y1 and pos.y <= box.y2
		and pos.z >= box.z1 and pos.z <= box.z2
end

-- P.inArea for the tiles (x, y) of one floor z: the walk test of a route search (tester_helper_core.lua H.routeFind)
function P.areaTest(box, z)
	return function(x, y)
		return P.inArea(box, {x = x, y = y, z = z})
	end
end

-- the arrival of a running path when it lies in the path's area (P.area makes sure it does), else nil: the camp a member falls
-- back to without leaving the path (the tester helper's `paths camp`, O977)
function P.camp(s)
	local at = s and s.path and s.path.hunt and s.path.hunt.at
	if isPos(at) and P.inArea(s.area, at) then
		return {x = at.x, y = at.y, z = at.z}
	end
	return nil
end

-- ===================================================================== spawn check (O971)
-- The Pathwarden offers only hunts whose area holds monsters of the map's spawn file. Live tester run 2026-12-11: the
-- check SKIPped "the hunt's spawn was empty"; every planned hunt of the 850-1260 band has 75-186 spawn monsters in its
-- area but none within 8 tiles of its arrival (the arrival is the protection zone camp), so the area is what counts.
-- text: the spawn XML (data/world/<map>-spawn.xml); known(name) -> true when the monster type is loaded (nil: every
-- name counts). Returns {hunt id -> spawn monsters inside P.area(hunt)}. One pass over the file; the hunts' boxes in
-- cells of 64 tiles, so a large file costs one lookup a monster.
P.SPAWN_CELL = 64

function P.spawnCounts(cfg, hunts, text, known)
	local counts, grid, C = {}, {}, P.SPAWN_CELL
	local boxes = {}
	for i, h in ipairs(hunts or {}) do
		counts[h.id] = 0
		local b = P.area(cfg, h)
		boxes[i] = b
		for cx = floor(b.x1 / C), floor(b.x2 / C) do
			for cy = floor(b.y1 / C), floor(b.y2 / C) do
				local key = cx * 65536 + cy
				grid[key] = grid[key] or {}
				table.insert(grid[key], i)
			end
		end
	end
	local okName = {}
	local cx, cy, cz
	for tag, attrs in tostring(text or ""):gmatch("<(%a+)%s([^>]*)>") do
		if tag == "spawn" then
			cx = tonumber(attrs:match('centerx%s*=%s*"(-?%d+)"'))
			cy = tonumber(attrs:match('centery%s*=%s*"(-?%d+)"'))
			cz = tonumber(attrs:match('centerz%s*=%s*"(-?%d+)"'))
		elseif tag == "monster" and cx and cy then
			local a = " " .. attrs
			local x = cx + (tonumber(a:match('%sx%s*=%s*"(-?%d+)"')) or 0)
			local y = cy + (tonumber(a:match('%sy%s*=%s*"(-?%d+)"')) or 0)
			local z = tonumber(a:match('%sz%s*=%s*"(-?%d+)"')) or cz
			local list = grid[floor(x / C) * 65536 + floor(y / C)]
			if list and z then
				local name = a:match('%sname%s*=%s*"([^"]+)"')
				local ok = name ~= nil
				if ok and known then
					local k = name:lower()
					if okName[k] == nil then
						okName[k] = known(name) and true or false
					end
					ok = okName[k]
				end
				if ok then
					local pos = {x = x, y = y, z = z}
					for _, i in ipairs(list) do
						if P.inArea(boxes[i], pos) then
							counts[hunts[i].id] = counts[hunts[i].id] + 1
						end
					end
				end
			end
		end
	end
	return counts
end

-- the hunts whose area holds at least cfg.minSpawns spawn monsters (counts: P.spawnCounts) -> kept, dropped
-- ({{hunt, count}}). counts nil (no spawn file read): nothing is verified, so nothing is offered.
function P.withSpawns(cfg, hunts, counts)
	local kept, dropped = {}, {}
	local need = cfg.minSpawns or 1
	for _, h in ipairs(hunts or {}) do
		local n = counts and counts[h.id] or 0
		if counts and n >= need then
			h.spawns = n
			kept[#kept + 1] = h
		else
			dropped[#dropped + 1] = {hunt = h, count = n}
		end
	end
	return kept, dropped
end

-- the level window of a character (steps: raise steps bought)
function P.window(cfg, level, steps)
	local s = (steps or 0) * (cfg.options.raise.shift or 0.1)
	return floor(level * (cfg.window[1] + s) + 0.5), floor(level * (cfg.window[2] + s) + 0.5)
end

-- a hunt for the level: random among the hunts in the window (widened when empty), else the nearest; nil without hunts
function P.pickHunt(cfg, hunts, level, steps, rand)
	if #hunts == 0 then
		return nil
	end
	local lo, hi = P.window(cfg, level, steps)
	for w = 0, cfg.widenMax or 4 do
		local extra = floor(level * (cfg.widenStep or 0.05) * w + 0.5)
		local list = {}
		for _, h in ipairs(hunts) do
			if h.level >= lo - extra and h.level <= hi + extra then
				list[#list + 1] = h
			end
		end
		if #list > 0 then
			return list[rand(1, #list)]
		end
	end
	local target = (lo + hi) / 2
	local best
	for _, h in ipairs(hunts) do
		if not best or math.abs(h.level - target) < math.abs(best.level - target) then
			best = h
		end
	end
	return best
end

-- ===================================================================== the path
-- a modifier's value on a harder path: x options.harder.valueMult, rounded up, at most capMult x the top of its range (the
-- `capTop` keys at the top of their range: O979, Blighted Mending at 140 % was no healing at all); boons and the `skip` keys
-- keep theirs
function P.harderValue(cfg, def, key, value)
	local h = cfg.options.harder
	if not def or def.boon or (h.skip and h.skip[key]) then
		return value
	end
	local mult = (h.capTop and h.capTop[key]) and 1 or (h.capMult or 1.5)
	local top = def.range and floor(def.range[2] * mult) or value
	return max(value, min(top, math.ceil(value * (h.valueMult or 1.5) - 1e-9)))
end

-- a path from a seed: the hunt (raise bit: the window shifted up), the tier of the level, 1-3 modifiers of the whole
-- pool (boons too), then the bought extra modifier (never a boon); the harder bit raises every modifier's value by
-- options.harder.valueMult (at most capMult x the top of its range) and rolls a boon. rerolls: the reroll count (a new seed each). Deterministic.
function P.build(cfg, hunts, level, seed, bits, rerolls)
	bits, rerolls = tonumber(bits) or 0, tonumber(rerolls) or 0
	local base = (tonumber(seed) or 1) + rerolls * 7919
	local rand = P.lcg(base)
	local o = cfg.options
	local steps = hasBit(bits, o.raise.bit) and 1 or 0
	local hunt = P.pickHunt(cfg, hunts, level, steps, rand)
	local tier = P.tierOf(cfg, level)
	local path = {hunt = hunt, level = level, tier = tier, mods = {}, bits = bits, rerolls = rerolls, seed = seed}
	P.add(cfg, path, weighted(cfg.modCount, rand), rand)
	if hasBit(bits, o.addmod.bit) then
		-- A reroll keeps both paid options. Reserve their slots before adding the paid modifier.
		if hasBit(bits, o.harder.bit) and o.harder.boonChance == 100 and #path.mods + 2 > (cfg.maxMods or 4)
				and P.countOf(cfg, path.mods, "boon") == 0 then
			table.remove(path.mods)
		end
		P.add(cfg, path, 1, P.lcg(base * 3 + 11), false)
	end
	if hasBit(bits, o.harder.bit) then
		-- every modifier rolled harder: its value x valueMult, rounded up (boons keep theirs)
		for _, m in ipairs(path.mods) do
			m.value = P.harderValue(cfg, R.modDef(cfg, m.key), m.key, m.value)
		end
		local r2 = P.lcg(base * 5 + 17)
		if r2(1, 100) <= (o.harder.boonChance or 0) then
			P.add(cfg, path, 1, r2, true)
		end
	end
	return path
end

-- ===================================================================== prices
function P.hunting(curve, level)
	return P.lerp(curve, level)
end

local function roundTo(v, step)
	step = step or 100
	return max(step, floor(v / step + 0.5) * step)
end

-- the gold of an option at a level (reroll: the n-th reroll of the offer, 0 first)
function P.price(cfg, curve, key, level, n)
	local o = cfg.options[key]
	if not o then
		return nil
	end
	local minutes = o.minutes
	if key == "reroll" then
		minutes = minutes * (o.grow or 1) ^ (n or 0)
	end
	return roundTo(P.hunting(curve, level) * minutes / 60, cfg.round)
end

-- may this option be bought now? ok, reason ("bought", "full", "max", "nohunt")
function P.canBuy(cfg, path, key)
	local o = cfg.options[key]
	if not o or not path then
		return false, "unknown"
	end
	if key == "reroll" then
		if (path.rerolls or 0) >= (o.max or 5) then
			return false, "max"
		end
		return true
	end
	if hasBit(path.bits, o.bit) then
		return false, "bought"
	end
	if key == "harder" and o.boonChance == 100 and P.countOf(cfg, path.mods, "boon") == 0
			and (#path.mods >= (cfg.maxMods or 4) or #P.pool(cfg, path.tier, path.mods, true) == 0) then
		return false, "full"
	end
	if key == "addmod" and (#path.mods >= (cfg.maxMods or 4) or #P.pool(cfg, path.tier, path.mods, false) == 0) then
		return false, "full"
	end
	return true
end

-- the path after buying an option (a new table; the old one stays)
function P.buy(cfg, hunts, path, key)
	local bits, rerolls = path.bits or 0, path.rerolls or 0
	if key == "reroll" then
		rerolls = rerolls + 1
	else
		bits = bits + cfg.options[key].bit
	end
	return P.build(cfg, hunts, path.level, path.seed, bits, rerolls)
end

-- ===================================================================== effects and rewards
local function fxCfg(cfg)
	if not cfg._fx then
		cfg._fx = {tiers = {{minLevel = 0, pick = {0, 0}}}, beyond = {minLevelStep = 0, health = 0, damage = 0, reward = 0},
			maxTier = cfg.maxTier or 15, brands = cfg.brands, ground = cfg.ground}
	end
	return cfg._fx
end

-- the expected hit factor of a common monster of these effects: Brutality, Keen Fangs' crits, a brand, the larger hex,
-- Festering's earth (R.monsterHit in numbers)
function P.hitFactor(cfg, fx)
	local crit = (cfg.keen and cfg.keen.critMult or 1.5) - 1
	local fester = cfg.festering and cfg.festering.share or 0.4
	return (fx.damage or 1) * (1 + (fx.crit or 0) * crit) * (1 + (fx.brand and fx.brand.share or 0))
		* (1 + max(fx.hexPhys or 0, fx.hexElem or 0)) * (1 + (fx.fester or 0) / 100 * fester)
end

-- the elite mix of a path's pack: the share of its hits that come from magic and rare monsters (the hunt's own and the Elites
-- modifier's, cfg.elites) at their rank damage, x Dread (fx.boss); 1 = a hunt's
function P.eliteMix(cfg, fx)
	local e = cfg.elites or {}
	local rank = e.rankDamage or {magic = 1.3, rare = 1.5}
	local rare = (e.rareShare or 30) / 100
	local natural = e.natural or 0
	local q = min(1 - natural, P.eliteChance(cfg, fx.elite) / 100)
	local function mix(boss, share)
		return (1 - natural - share) + natural * (e.naturalDamage or 1) * boss + share * ((1 - rare) * rank.magic + rare * rank.rare) * boss
	end
	return mix(fx.boss or 1, q) / mix(1, 0)
end

-- the pressure of a path's modifiers on a member against the plain hunt: the pack's hits (P.hitFactor x P.eliteMix) over the
-- healing the member keeps (Blighted Mending)
function P.pressure(cfg, fx)
	return P.hitFactor(cfg, fx) * P.eliteMix(cfg, fx) / math.max(0.01, fx.healMult or 1)
end

-- what the modifiers do (R.effects), held by cfg.hitBudget (O979): the pressure of P.pressure at most `pressure`, the monsters'
-- damage multiplier cut to fit (every hit, common and elite: the HUD keeps the modifiers' own values)
function P.effects(cfg, mods, tier)
	local fx = R.effects(fxCfg(cfg), mods, max(1, min(tonumber(tier) or 1, cfg.maxTier or 15)))
	local b = cfg.hitBudget
	if type(b) == "table" and b.pressure then
		local p = P.pressure(cfg, fx)
		if p > b.pressure then
			fx.damage = fx.damage * b.pressure / p
			fx.budget = b.pressure / p
		end
	end
	return fx
end

-- {quantity, rarity, experience} percent: the modifiers' rewards (R.bonuses) with Echoing Spoils inside the quantity,
-- each capped by bonusCap (no raise by tier)
function P.bonuses(cfg, mods)
	local plain = {bonusCap = {}, mods = cfg.mods}
	local b = R.bonuses(plain, mods)
	for _, m in ipairs(mods or {}) do
		if m.key == "echo" then
			b.quantity = b.quantity + m.value
		end
	end
	for k, cap in pairs(cfg.bonusCap or {}) do
		if (b[k] or 0) > cap then
			b[k] = cap
		end
	end
	return b
end

-- seconds a path lasts (Waning cuts it)
function P.seconds(cfg, fx)
	return floor((cfg.minutes or 30) * 60 * ((fx and fx.timeMult) or 1) + 0.5)
end

-- the extra monsters of a kill: {count, rare = bool} (0 when none); Swarm, Teeming, Warbands
function P.extras(cfg, fx, rand)
	local e = cfg.extras or {}
	local n, rare = 0, false
	local sw = (fx.packBonus or 0) * (e.perPoint or 25)
	n = n + floor(sw / 100)
	if sw % 100 > 0 and rand(1, 100) <= sw % 100 then
		n = n + 1
	end
	local teem = floor(((fx.packMult or 1) - 1) * 100 + 0.5)
	if teem > 0 and rand(1, 100) <= teem then
		n = n + (e.packSize or 2)
	end
	if (fx.warband or 0) > 0 and rand(1, 100) <= fx.warband then
		n = n + (e.warbandSize or 2)
		rare = true
	end
	return n, rare
end

-- the expected extra monsters of a kill (the model): Swarm points, Teeming and Warbands as chances
function P.extrasMean(cfg, fx)
	local e = cfg.extras or {}
	return (fx.packBonus or 0) * (e.perPoint or 25) / 100 + ((fx.packMult or 1) - 1) * (e.packSize or 2)
		+ (fx.warband or 0) / 100 * (e.warbandSize or 2)
end

-- the kill at which a boon comes (nil: not this path): the boon's own chance, then a kill count in atKills
function P.boonAt(cfg, key, chance, rand)
	if (chance or 0) <= 0 or rand(1, 100) > chance then
		return nil
	end
	local w = cfg[key] and cfg[key].atKills or {50, 150}
	return rand(w[1], w[2])
end

-- the gold of the coffer at a level
function P.cofferGold(cfg, curve, level)
	return roundTo(P.hunting(curve, level) * (cfg.coffer.goldMinutes or 0) / 60, cfg.round)
end

-- the chance a monster meeting a path member comes as an elite (percent); 0 without Elites
function P.eliteChance(cfg, elite)
	local e = (tonumber(elite) or 1) - 1
	if e <= 0 then
		return 0
	end
	return min(100, floor((cfg.elites and cfg.elites.base or 8) * e * 100 + 0.5) / 100)
end

-- ===================================================================== session
-- a session: {path, leader, members = {id = {since, out}}, endsAt, kills, extrasAlive}
function P.newSession(cfg, path, leaderId, memberIds, now)
	local fx = P.effects(cfg, path.mods, path.tier)
	local s = {path = path, leader = leaderId, members = {}, startedAt = now, endsAt = now + P.seconds(cfg, fx), fx = fx,
		bonus = P.bonuses(cfg, path.mods), kills = 0, extrasAlive = 0, area = path.hunt and P.area(cfg, path.hunt)}
	for _, id in ipairs(memberIds or {}) do
		s.members[id] = {joined = now}
	end
	s.members[leaderId] = s.members[leaderId] or {joined = now}
	return s
end

-- a member's tick: inside the hunt or not. Returns "ok", "out" (outside, still within leaveSeconds) or "left"
function P.memberTick(cfg, s, id, inside, now)
	local m = s.members[id]
	if not m then
		return "left"
	end
	if inside then
		m.out = nil
		return "ok"
	end
	m.out = m.out or now
	if now - m.out >= (cfg.leaveSeconds or 20) then
		s.members[id] = nil
		return "left"
	end
	return "out"
end

-- O978: the leave warning of a member outside the hunt's area. outSince: the os.time the member stepped out (the
-- session's members[id].out, nil while inside). Returns the whole seconds left before the path ends for the member
-- (1 .. leaveSeconds), or nil when there is nothing to warn of (inside, or the time already ran out)
function P.leaveWarning(cfg, outSince, now)
	if type(outSince) ~= "number" or type(now) ~= "number" then
		return nil
	end
	local left = (cfg.leaveSeconds or 20) - (now - outSince)
	left = floor(left)
	if left <= 0 then
		return nil
	end
	return min(left, cfg.leaveSeconds or 20)
end

function P.removeMember(s, id)
	s.members[id] = nil
end

function P.memberCount(s)
	local n = 0
	for _ in pairs(s.members) do
		n = n + 1
	end
	return n
end

-- nil while the path runs, else why it ended: "time", "empty"
function P.ended(s, now)
	if now >= s.endsAt then
		return "time"
	end
	if P.memberCount(s) == 0 then
		return "empty"
	end
	return nil
end

-- who joins the leader: party members (ids with pos, level, busy) within joinRange of the leader, level minLevel+,
-- in no path
function P.joiners(cfg, leaderPos, list)
	local out = {}
	for _, m in ipairs(list or {}) do
		local p = m.pos
		if isPos(p) and isPos(leaderPos) and p.z == leaderPos.z and math.abs(p.x - leaderPos.x) <= cfg.joinRange
				and math.abs(p.y - leaderPos.y) <= cfg.joinRange and (m.level or 0) >= cfg.minLevel and not m.busy then
			out[#out + 1] = m.id
		end
	end
	return out
end

-- ===================================================================== texts and payloads
function P.modLine(cfg, m)
	local def = R.modDef(cfg, m.key)
	if not def then
		return m.key
	end
	local t = R.modTier(def, m.value)
	local text = def.text:find("%%d") and string.format(def.text, m.value) or def.text
	return t and (text .. " (" .. (P.ROMAN[t] or t) .. ")") or text
end

-- the window: the offer (hunt, level, band, tier, modifiers with key / value / side / tier, rewards, minutes), the gold
-- options with their prices and whether they may be bought, the character's gold, the party that would join
function P.offerPayload(cfg, curve, path, gold, party)
	local h = path.hunt or {}
	local mods = {}
	for _, m in ipairs(path.mods) do
		local def = R.modDef(cfg, m.key)
		local side = P.sideOf(def)
		mods[#mods + 1] = {k = m.key, v = m.value, s = side == "prefix" and "p" or side == "suffix" and "s" or "b",
			t = R.modTier(def, m.value) or 0}
	end
	local fx = P.effects(cfg, path.mods, path.tier)
	local b = P.bonuses(cfg, path.mods)
	local opts = {}
	for _, k in ipairs({"raise", "addmod", "harder", "reroll"}) do
		local ok, why = P.canBuy(cfg, path, k)
		local price = P.price(cfg, curve, k, path.level, path.rerolls)
		opts[#opts + 1] = {k = k, p = price, ok = ok and (gold or 0) >= price, why = why or ((gold or 0) < price and "gold" or nil)}
	end
	return {h = h.name or "", lv = h.level or 0, lo = h.lo or 0, hi = h.hi or 0, t = path.tier, m = mods,
		b = {q = b.quantity, r = b.rarity, e = b.experience}, min = floor(P.seconds(cfg, fx) / 60 + 0.5), o = opts,
		g = gold or 0, n = party or 1}
end

-- the HUD of a running path: hunt, seconds left, modifiers (keys and values), rewards, kills, members
function P.hudPayload(cfg, s, now)
	local mods = {}
	for _, m in ipairs(s.path.mods) do
		local side = P.sideOf(R.modDef(cfg, m.key))
		mods[#mods + 1] = {k = m.key, v = m.value, s = side == "prefix" and "p" or side == "suffix" and "s" or "b"}
	end
	return {h = s.path.hunt and s.path.hunt.name or "", left = max(0, s.endsAt - now), m = mods,
		b = {q = s.bonus.quantity, r = s.bonus.rarity, e = s.bonus.experience}, k = s.kills, n = P.memberCount(s)}
end

-- ===================================================================== the model (tools/wandering_paths_numbers.lua)
-- the expected path at a level with these options over `n` seeds, on a hunt list with one hunt every `step` levels:
-- mean level ratio (hunt / character), mean monster health and damage multipliers, mean risk (the modifiers' own reward
-- fields, the game's valuation of a modifier's risk), mean bonuses, the boons' chances, extra monsters a kill, seconds
function P.expect(cfg, level, bits, n, hunts)
	n = n or 400
	hunts = hunts or P.syntheticHunts(cfg, 25)
	local acc = {ratio = 0, health = 0, damage = 0, risk = 0, quantity = 0, rarity = 0, experience = 0, echo = 0,
		gilded = 0, coffer = 0, extras = 0, seconds = 0, mods = 0, power = 0, reward = 0}
	for i = 1, n do
		local path = P.build(cfg, hunts, level, 1000 + i * 37, bits, 0)
		local fx = P.effects(cfg, path.mods, path.tier)
		local b = P.bonuses(cfg, path.mods)
		local ratio = path.hunt and path.hunt.level / level or 1
		local risk = P.risk(cfg, path.mods)
		acc.ratio = acc.ratio + ratio
		acc.health = acc.health + fx.health
		acc.damage = acc.damage + fx.damage
		acc.risk = acc.risk + risk
		acc.power = acc.power + ratio * ratio * fx.health * fx.damage * (1 + risk / 100)
		acc.reward = acc.reward + ratio * (1 + b.quantity / 100) * (1 + b.rarity / 100) * (1 + b.experience / 100)
		acc.quantity = acc.quantity + b.quantity
		acc.rarity = acc.rarity + b.rarity
		acc.experience = acc.experience + b.experience
		acc.echo = acc.echo + (fx.echo or 0)
		acc.gilded = acc.gilded + (fx.gilded or 0)
		acc.coffer = acc.coffer + (fx.coffer or 0)
		acc.extras = acc.extras + P.extrasMean(cfg, fx)
		acc.seconds = acc.seconds + P.seconds(cfg, fx)
		acc.mods = acc.mods + #path.mods
	end
	for k, v in pairs(acc) do
		acc[k] = v / n
	end
	return acc
end

-- the gold of a path an hour against the one gold curve (tools/gold_faucets_model.lua and the model): inp = {level,
-- e = P.expect(...), hunt = function(level) the curve an hour, coin = the coins and junk share of the sale gold, goblin = a
-- goblin's gold, coffer = the coffer's gold, price = the gold paid for the options, party = players who share the price,
-- around = seconds around a path (talk, travel, Town Portal), share = the part of an extra monster that is a kill more an
-- hour (the kill rate is held by the character's damage; the extras only shorten the walk between packs)}. Returns kills (share of a hunt's corpse gold an hour), own
-- (gold an hour of the boons minus the price), ratio = own / curve + kills. The kills: the hunt's level over the
-- character's (the curve at the hunt's level), the extra monsters a kill, the quantity bonus on the item part of the sale
-- gold; the slower kills of tougher monsters are left out (the most a path pays), and the time around is not hunting
function P.goldRow(inp)
	local e, L = inp.e, inp.level
	local hours = (e.seconds + (inp.around or 0)) / 3600
	local inside = e.seconds / (e.seconds + (inp.around or 0))
	local kills = inp.hunt(L * e.ratio) / inp.hunt(L) * (1 + e.extras * (inp.share or 1)) * (1 + e.quantity / 100 * (1 - (inp.coin or 0)))
		* inside
	local boons = e.gilded / 100 * (inp.goblin or 0) + e.coffer / 100 * (inp.coffer or 0)
	local own = (boons - (inp.price or 0) / math.max(1, inp.party or 1)) / hours
	return {kills = kills, own = own, ratio = own / inp.hunt(L) + kills, hours = hours}
end

-- the risk of the modifiers that are not health or damage (percent): the sum of their reward fields x value (fixed:
-- the sum), the game's own valuation of a modifier; Vitality and Brutality are in the health and damage multipliers
function P.risk(cfg, mods)
	local sum = 0
	for _, m in ipairs(mods or {}) do
		local def = R.modDef(cfg, m.key)
		if def and def.reward and m.key ~= "vitality" and m.key ~= "brutality" then
			for k, per in pairs(def.reward) do
				if k == "fixed" then
					for _, fv in pairs(per) do
						sum = sum + fv
					end
				else
					sum = sum + per * m.value
				end
			end
		end
	end
	return sum
end

-- O979: the modifiers that make a path's monsters hit harder or its members heal less (the survival side of the model);
-- the others make a fight longer or the walk busier, not the damage taken a second
P.HIT_KEYS = {brutality = true, emberbrand = true, frostbrand = true, stormbrand = true, keen = true, festering = true,
	dread = true, elites = true, searing = true, flaying = true, blight = true, scorched = true, rimefloor = true}

-- the highest value a modifier rolls on a path of `tier` (harder: P.harderValue on it)
function P.topValue(cfg, def, tier, harder)
	local v = R.rollValue(def, function(_, b) return b end, tier, cfg)
	return harder and P.harderValue(cfg, def, def.key, v) or v
end

-- what a set of modifiers does to the damage a member takes (the expected hit, R.monsterHit in numbers, after the budget):
-- hit = the pack's damage against a hunt's (normal x the elite mix), normal = a common monster's hit, boss = Dread, elite =
-- the percent chance a monster comes as magic or rare (Elites), ground = percent of the maximum health a second standing on
-- Scorched Earth / Rimefloor, heal = the healing a member keeps (Blighted Mending), pressure = hit / heal, budget = the cut
function P.hitFactors(cfg, mods, tier)
	local fx = P.effects(cfg, mods, tier)
	return {hit = P.hitFactor(cfg, fx) * P.eliteMix(cfg, fx), normal = P.hitFactor(cfg, fx), boss = fx.boss or 1,
		elite = P.eliteChance(cfg, fx.elite), ground = fx.ground and fx.ground.percent or 0, heal = fx.healMult or 1,
		pressure = P.pressure(cfg, fx), budget = fx.budget or 1}
end

-- every legal stack of the hit modifiers a path of `tier` can hold (P.pool: the room of each side, groups, minTier, maxMods),
-- each at its top value (harder: the harder value), as distinct hitFactors rows with the keys of one stack that gives them.
-- The model (tools/wandering_paths_model.py) takes the worst for the median class
function P.hitStacks(cfg, tier, harder)
	local keys = {}
	for i, def in ipairs(cfg.mods) do
		if P.HIT_KEYS[def.key] then
			keys[#keys + 1] = i
		end
	end
	local out, seen = {}, {}
	local function record(mods)
		local f = P.hitFactors(cfg, mods, tier)
		local id = string.format("%.4f|%.2f|%.4f", f.hit, f.ground, f.heal)
		if not seen[id] then
			seen[id] = true
			local ks = {}
			for _, m in ipairs(mods) do
				ks[#ks + 1] = m.key .. " " .. m.value
			end
			f.mods = ks
			out[#out + 1] = f
		end
	end
	local function walk(mods, from)
		record(mods)
		if #mods >= (cfg.maxMods or 4) then
			return
		end
		local allowed = {}
		for _, i in ipairs(P.pool(cfg, tier, mods, false)) do
			allowed[i] = true
		end
		for j = from, #keys do
			local i = keys[j]
			if allowed[i] then
				local def = cfg.mods[i]
				mods[#mods + 1] = {key = def.key, value = P.topValue(cfg, def, tier, harder)}
				walk(mods, j + 1)
				mods[#mods] = nil
			end
		end
	end
	walk({}, 1)
	return out
end

-- one hunt every `step` levels from minHuntLevel to 2600 (the model's stand-in for the map's hunt list)
function P.syntheticHunts(cfg, step)
	local out = {}
	for lv = cfg.minHuntLevel or 400, 2600, step or 25 do
		out[#out + 1] = {id = "h" .. lv, name = "Hunt " .. lv, lo = lv - 10, hi = lv + 10, level = lv, at = {x = 0, y = 0, z = 7}}
	end
	return out
end

return P
