-- The Slaughtering Grounds (O1177), the pure rules: no engine calls. slaughter.lua uses it, tests/slaughter_test.lua and
-- tools/gold_faucets_model.lua run it. Numbers: slaughter_config.lua; the floors: infinitytower_balance_core.lua (B, BC).
--   S.waveLevel(cfg, level, wave)            the monster level of a wave for a group whose highest level is `level`
--   S.floorOf(B, BC, level)                  the tower floor meant for that level (whole, 1 and up)
--   S.isBoss / S.isRest(cfg, wave)
--   S.mods(cfg, taken)                       taken: {{key, rarity}} -> {health, damage, speed, count, tier, boss, taken,
--                                            healing, dealt} in percent, capped, and xp, loot
--   S.plan(cfg, B, BC, level, wave, players, mods, rng) -> {wave, floor, level, boss, spawns}; a spawn also has gate 1..4
--   S.offer(cfg, rest, rng)                  three curses {key, side, kind, rarity 1..4, value, xp, loot}
--   S.giftKind(cfg, rarity, rng)             what the card of a curse holds: "rare", "legendary", "set" or "unique"
--   S.gift(cfg, rarity, pool, used, rng)     -> kind, entry: pool = {gear, set, unique, own} lists of {id = ...} for one
--                                            character; used[id] = true: already on another card
--   S.xp(cfg, perMinute, seconds, boss, mods)   the experience of a cleared wave
--   S.share(entries, gold, keep, rng)        what a player takes out: entries, gold (keep 1: all)
--   S.goldMult(cfg, loot)                    the gold factor of a loot bonus (goldPart of it)
--   S.scaleCount(n, percent, rng)            a stack raised by a percentage, the rest by chance
--   S.better(kind, a, b)                     ladder order: wave (higher, then shorter) or time (shorter, then higher)
--   S.board(rows, kind, limit)               one line a run (a group's members share it), with places
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
ChaosSlaughterCore = ChaosSlaughterCore or {}
local S = ChaosSlaughterCore

local floor, max, min = math.floor, math.max, math.min

function S.waveLevel(cfg, level, wave)
	local n = max(0, wave - 1)
	local l = cfg.level
	return max(1, floor(level * (l.start + l.step * n + l.accel * n * n) + 0.5))
end

function S.floorOf(B, BC, level)
	if level <= B.level(BC, 1) then
		return 1
	end
	local lo, hi = 1, 2
	while B.level(BC, hi) < level and hi < 100000 do
		lo, hi = hi, hi * 2
	end
	while hi - lo > 1 do -- the last floor whose level is not above the wanted one
		local mid = floor((lo + hi) / 2)
		if B.level(BC, mid) <= level then
			lo = mid
		else
			hi = mid
		end
	end
	return B.level(BC, hi) <= level and hi or lo
end

function S.isBoss(cfg, wave)
	return wave > 0 and wave % cfg.bossEvery == 0
end

function S.isRest(cfg, wave)
	return wave > 0 and wave % cfg.restEvery == 0
end

function S.curse(cfg, key)
	for _, c in ipairs(cfg.curses) do
		if c.key == key then
			return c
		end
	end
end

-- one curse of a rarity with its numbers
function S.card(cfg, c, rarity)
	local xp, loot = cfg.xp[rarity], cfg.loot[rarity]
	if c.favour == "xp" then
		xp, loot = xp * 1.5, loot * 0.5
	else
		xp, loot = xp * 0.5, loot * 1.5
	end
	return {key = c.key, side = c.side, kind = c.kind, rarity = rarity, value = c.value[rarity], xp = floor(xp + 0.5),
		loot = floor(loot + 0.5)}
end

local KINDS = {"health", "damage", "speed", "count", "tier", "boss", "taken", "healing", "dealt"}

function S.mods(cfg, taken)
	local m = {xp = 0, loot = 0}
	for _, k in ipairs(KINDS) do
		m[k] = 0
	end
	for _, t in ipairs(taken or {}) do
		local c = S.curse(cfg, t.key)
		if c then
			local card = S.card(cfg, c, t.rarity)
			m[c.kind] = m[c.kind] + card.value
			m.xp, m.loot = m.xp + card.xp, m.loot + card.loot
		end
	end
	for k, top in pairs(cfg.kindCap) do
		m[k] = min(m[k], top)
	end
	m.xp, m.loot = min(m.xp, cfg.maxXp), min(m.loot, cfg.maxLoot)
	return m
end

function S.count(cfg, B, BC, fl, wave, players, mods)
	local n = floor(B.curve(BC.count, fl) + 0.5) + (players - 1) * cfg.perPlayer
		+ min(cfg.extraMax, floor((wave - 1) / cfg.extraEvery))
	return max(cfg.minCount, floor(n * (1 + mods.count / 100) + 0.5))
end

function S.plan(cfg, B, BC, level, wave, players, mods, rng)
	rng = rng or math.random
	players = max(1, players or 1)
	mods = mods or S.mods(cfg, {})
	local lvl = S.waveLevel(cfg, level, wave)
	local fl = S.floorOf(B, BC, lvl)
	local boss = S.isBoss(cfg, wave)
	local plan = {wave = wave, floor = fl, level = lvl, boss = boss, spawns = {}}
	local up = 1 + cfg.climb.health * (wave - 1) / 100
	local hits = (1 + mods.damage / 100) * (1 + mods.taken / 100) * (1 + cfg.climb.damage * (wave - 1) / 100)
	local count = S.count(cfg, B, BC, fl, wave, players, mods)
	if boss then
		local low = 1 -- the share of a boss of floor bossFloorFrom when the wave is meant for a lower floor
		if fl < cfg.bossFloorFrom then
			low = B.curve(BC.health, fl) / B.curve(BC.health, cfg.bossFloorFrom)
		end
		local list = BC.bosses
		plan.spawns[1] = {name = list[(floor(wave / cfg.bossEvery) - 1) % #list + 1].name, boss = true, level = lvl, gate = rng(4),
			health = floor(B.bossHealth(BC, max(fl, cfg.bossFloorFrom)) * low * (1 + (players - 1) * cfg.bossPerPlayer)
				* (1 + mods.boss / 100) * (1 + mods.health / 100) * up),
			damage = B.bossDamage(BC, fl) * max(0.4, low) * hits * (1 + mods.boss / 200)}
		count = max(cfg.bossHelpers, floor(count / BC.bossHelperDivisor))
	end
	-- the tower's own climb of five floors (sawtooth) is left out: the waves climb by themselves
	local health = B.health(BC, fl) / B.sawtooth(BC, fl) * (1 + mods.health / 100) * up
	local damage = B.damage(BC, fl) * hits
	local pool = B.poolAt(BC, fl)
	for i = 1, count do
		local roll = max(1, rng(100) - mods.tier) -- a low roll is a better tier
		local tier = B.tierRoll(BC, fl, roll)
		if mods.tier > 0 and tier == "legendary" and rng(4) > 1 then
			tier = "rare" -- the elites curse lifts the lower tiers, not three Legendary monsters a wave
		end
		plan.spawns[#plan.spawns + 1] = {name = pool[rng(#pool)], tier = tier, health = max(1, floor(health)), damage = damage,
			level = lvl, gate = (i - 1) % 4 + 1}
	end
	return plan
end

local function weighted(row, rng)
	local total = 0
	for _, w in ipairs(row) do
		total = total + w
	end
	local roll = rng(total)
	for i, w in ipairs(row) do
		roll = roll - w
		if roll <= 0 then
			return i
		end
	end
	return #row
end

function S.offer(cfg, rest, rng)
	rng = rng or math.random
	local row = cfg.weights[max(1, min(#cfg.weights, rest))]
	local left, out = {}, {}
	for i, c in ipairs(cfg.curses) do
		left[i] = c
	end
	while #out < cfg.offerCount and #left > 0 do
		out[#out + 1] = S.card(cfg, table.remove(left, rng(#left)), weighted(row, rng))
	end
	return out
end

local GIFTS = {"rare", "legendary", "set", "unique"} -- the better ones last: a missing one falls to the one before
S.GIFTS = GIFTS

function S.giftKind(cfg, rarity, rng)
	local row, roll = cfg.gift.odds[rarity], (rng or math.random)(100)
	for _, k in ipairs(GIFTS) do
		roll = roll - row[k]
		if roll <= 0 then
			return k
		end
	end
	return GIFTS[1]
end

function S.gift(cfg, rarity, pool, used, rng)
	rng, used = rng or math.random, used or {}
	local function draw(list)
		local free = {}
		for _, e in ipairs(list or {}) do
			if not used[e.id] then
				free[#free + 1] = e
			end
		end
		return #free > 0 and free[rng(#free)] or nil
	end
	local kind, at = S.giftKind(cfg, rarity, rng), 1
	for i, k in ipairs(GIFTS) do
		if k == kind then
			at = i
		end
	end
	for i = at, 1, -1 do
		local k, e = GIFTS[i], nil
		if k == "unique" then
			local first, second = pool.unique, pool.own
			if rng(100) <= cfg.gift.own then
				first, second = second, first
			end
			e = draw(first) or draw(second)
		else
			e = draw(k == "set" and pool.set or k ~= "set" and pool.gear or nil)
		end
		if e then
			used[e.id] = true
			return k, e
		end
	end
end

function S.xp(cfg, perMinute, seconds, boss, mods)
	local counted = max(0, min(seconds, boss and cfg.bossXpSeconds or cfg.xpSeconds))
	return floor(perMinute * counted / 60 * cfg.xpShare * (1 + mods.xp / 100))
end

-- what the loot bonus makes of gold
function S.goldMult(cfg, loot)
	return 1 + loot * cfg.goldPart / 100
end

function S.scaleCount(n, percent, rng)
	local want = n * (1 + percent / 100)
	local whole = floor(want)
	if (want - whole) * 1000 >= (rng or math.random)(1000) then
		whole = whole + 1
	end
	return max(n, whole)
end

-- half of the bag: half of every stack (rounded up by chance) and every other piece of the rest, drawn at random
function S.share(entries, gold, keep, rng)
	rng = rng or math.random
	if keep >= 1 then
		return entries, gold
	end
	local out, single = {}, {}
	for _, e in ipairs(entries) do
		if (e.n or 1) > 1 then
			local want = e.n * keep
			local n = floor(want)
			if (want - n) * 1000 >= rng(1000) then
				n = n + 1
			end
			if n > 0 then
				local copy = {}
				for k, v in pairs(e) do
					copy[k] = v
				end
				copy.n = n
				out[#out + 1] = copy
			end
		else
			single[#single + 1] = e
		end
	end
	local take = floor(#single * keep + 0.5)
	for _ = 1, take do
		out[#out + 1] = table.remove(single, rng(#single))
	end
	return out, floor(gold * keep)
end

function S.better(kind, a, b)
	local aw, bw = a.wave or 0, b.wave or 0
	local at, bt = a.time or 0, b.time or 0
	if kind == "time" then
		if bt <= 0 then
			return at > 0
		end
		return at > 0 and at < bt
	end
	if aw ~= bw then
		return aw > bw
	end
	return aw > 0 and at < bt
end

function S.board(rows, kind, limit)
	local list, seen = {}, {}
	for _, r in ipairs(rows) do
		if ((kind == "time") and r.time > 0 or (kind ~= "time") and r.wave > 0) and not (r.run and r.run ~= "" and seen[r.run]) then
			if r.run and r.run ~= "" then
				seen[r.run] = true
			end
			list[#list + 1] = r
		end
	end
	table.sort(list, function(a, b)
		if S.better(kind, a, b) then
			return true
		elseif S.better(kind, b, a) then
			return false
		end
		return tostring(a.name) < tostring(b.name)
	end)
	local out = {}
	for i, r in ipairs(list) do
		local prev = list[i - 1]
		local same = prev and not S.better(kind, prev, r)
		r.place = same and prev.place or i
		if i <= limit then
			out[i] = r
		end
	end
	return out, list
end

return S
