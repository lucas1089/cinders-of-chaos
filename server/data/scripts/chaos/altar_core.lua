-- altar_core.lua: the pure rules of the Altar of Embers (O874; altar.lua is the engine glue, altar_config.lua the numbers).
-- No engine calls: tests/altar_test.lua runs it under LuaJIT and Lua 5.3. server/README.md "Altar of Embers (O874)".
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosAltarCore = ChaosAltarCore or {}
local A = ChaosAltarCore

local floor, max, min = math.floor, math.max, math.min

local REWARD_KINDS = {gold = true, rare = true, orbs = true}

-- ------------------------------------------------------------------ config
-- the list of problems of a config (empty when it is sound)
function A.validate(cfg)
	local bad = {}
	local function need(cond, text)
		if not cond then
			bad[#bad + 1] = text
		end
	end
	need(type(cfg) == "table", "config is not a table")
	if type(cfg) ~= "table" then
		return bad
	end
	need(type(cfg.mechanic) == "string" and cfg.mechanic ~= "", "mechanic")
	need(cfg.seasonWeeks == 13, "seasonWeeks is the 13-week cadence")
	need(type(cfg.opcode) == "number", "opcode")
	local st = cfg.storage or {}
	need(type(st.base) == "number" and type(st.last) == "number" and st.last - st.base == 9, "storage block of 10")
	for _, k in ipairs({"lastAltar", "orbUntil", "orbChance"}) do
		need(type(st[k]) == "number" and st[k] >= 0 and st.base + st[k] <= st.last, "storage slot " .. k)
	end
	local sp = cfg.spawn or {}
	need((sp.oneIn or 0) >= 1, "spawn.oneIn")
	need((sp.cooldownSeconds or 0) > 0, "spawn.cooldownSeconds")
	need((sp.ttlSeconds or 0) > 0, "spawn.ttlSeconds")
	local of = cfg.offer or {}
	need((of.count or 0) >= 2, "offer.count is at least 2")
	need((of.packMin or 0) >= 1 and (of.packMax or 0) >= of.packMin, "offer.packMin / packMax")
	need((of.radius or 0) >= 1, "offer.radius")
	need((of.seconds or 0) > 0 and (of.packSeconds or 0) > 0, "offer.seconds / packSeconds")
	need(type(cfg.choices) == "table" and #cfg.choices >= (of.count or 2), "at least offer.count choices")
	local seen = {}
	local chase = {}
	for _, k in ipairs(cfg.chaseKinds or {}) do
		chase[k] = true
	end
	need(cfg.chaseFree == true, "chaseFree")
	for i, c in ipairs(cfg.choices or {}) do
		local where = "choice " .. i .. " (" .. tostring(c.key) .. ")"
		need(type(c.key) == "string" and c.key ~= "" and not seen[c.key], where .. ": key missing or twice")
		seen[c.key or i] = true
		need((c.weight or 0) > 0, where .. ": weight")
		need((c.hp or 0) > 0 and c.hp <= 100, where .. ": hp is a monster upside of 1-100%")
		local r = c.reward or {}
		need(REWARD_KINDS[r.kind] == true, where .. ": reward kind")
		need(not chase[r.kind], where .. ": a chase drop (" .. tostring(r.kind) .. ") is not an altar reward")
		if r.kind == "gold" then
			need((r.minutes or 0) > 0, where .. ": gold minutes")
		elseif r.kind == "orbs" then
			need((r.minutes or 0) > 0 and (r.chance or 0) > 0 and r.chance <= 10000, where .. ": orb minutes / chance")
		end
	end
	need(type(cfg.orbKeys) == "table" and #cfg.orbKeys > 0, "orbKeys")
	need(type(cfg.rarityKey) == "string" and cfg.rarityKey ~= "", "rarityKey")
	need(cfg.rarity == nil, "rarity: name it by rarityKey, not as a stored id")
	return bad
end

-- the stored rarity id of the kindle deal's item: ChaosRarity.byKey[cfg.rarityKey].id (data/lib/chaos_rarity.lua), nil
-- when the rarity table does not know the key
function A.rarityId(cfg, rarity)
	local row = rarity and rarity.byKey and rarity.byKey[cfg.rarityKey]
	return row and row.id or nil
end

-- what the item level of the kindle deal's item is read from: the monster's own drop level, as the loot layer gives it
-- to every gear drop of that kill (loot.lua L.dropLevel(monster, owner, tier), tier = the monster's tier). The fallback
-- (no loot layer) is ChaosItemMods.sourceLevel of the monster's level and its own tier: never the item's rarity as a tier
function A.itemLevelSource(monsterLevel, monsterTier)
	return {monsterLevel = monsterLevel, tier = monsterTier or "normal"}
end

function A.choiceByKey(cfg, key)
	for _, c in ipairs(cfg.choices or {}) do
		if c.key == key then
			return c
		end
	end
	return nil
end

-- ------------------------------------------------------------------ the season gate
-- true when the altar runs for a character of realm `realm` (0 standard, else the season id) while `season` (the running
-- season of season_config.lua, or nil) runs
function A.activeFor(cfg, season, realm)
	if not cfg or cfg.enabled ~= true then
		return false
	end
	if type(season) ~= "table" or season.mechanic ~= cfg.mechanic then
		return false
	end
	return realm ~= nil and realm ~= 0 and realm == season.id
end

-- ------------------------------------------------------------------ the spawn
-- k: {level, monsterHealth, summon, boss, instance, now, last}; rand(a, b): an integer in [a, b]
-- returns true when this kill lights an altar
function A.rollSpawn(cfg, k, rand)
	local sp = cfg.spawn
	if k.summon or k.boss or k.instance then
		return false
	end
	if (k.level or 0) < (sp.minLevel or 0) or (k.monsterHealth or 0) < (sp.minMonsterHealth or 0) then
		return false
	end
	local last = tonumber(k.last) or -1
	if last > 0 and (k.now or 0) - last < sp.cooldownSeconds then
		return false
	end
	return rand(1, sp.oneIn) == 1
end

-- ------------------------------------------------------------------ the offer
-- `count` distinct choices by weight: a list of choice tables
function A.draw(cfg, rand, count)
	count = count or cfg.offer.count
	local pool = {}
	for _, c in ipairs(cfg.choices) do
		pool[#pool + 1] = c
	end
	local out = {}
	while #out < count and #pool > 0 do
		local total = 0
		for _, c in ipairs(pool) do
			total = total + c.weight
		end
		local roll = rand(1, total)
		local acc = 0
		for i, c in ipairs(pool) do
			acc = acc + c.weight
			if roll <= acc then
				out[#out + 1] = c
				table.remove(pool, i)
				break
			end
		end
	end
	return out
end

-- linear between the points of a {level, gold an hour} curve, flat beyond
function A.curve(points, level)
	if level <= points[1][1] then
		return points[1][2]
	end
	for i = 2, #points do
		local a, b = points[i - 1], points[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
		end
	end
	return points[#points][2]
end

-- the gold of a gold deal at a level (whole gold)
function A.gold(choice, level, huntCurve)
	local r = choice and choice.reward
	if not r or r.kind ~= "gold" then
		return 0
	end
	return floor(A.curve(huntCurve, level) * r.minutes / 60)
end

-- gold -> coin stacks {{id, count}} (crystal 10000, platinum 100, gold 1; stacks of at most 100)
A.COINS = {{id = 2160, worth = 10000}, {id = 2152, worth = 100}, {id = 2148, worth = 1}}
function A.coins(gold)
	local out = {}
	gold = max(0, floor(gold or 0))
	for _, c in ipairs(A.COINS) do
		local n = floor(gold / c.worth)
		gold = gold - n * c.worth
		while n > 0 do
			local take = min(100, n)
			out[#out + 1] = {id = c.id, count = take}
			n = n - take
		end
	end
	return out
end

-- the payload of an offer for the client: {c = [{k, hp, kind, m, n, ch}], s = seconds}
function A.offerPayload(cfg, choices, level, huntCurve)
	local list = {}
	for _, c in ipairs(choices) do
		local r = c.reward
		list[#list + 1] = {k = c.key, hp = c.hp, kind = r.kind, m = r.minutes or 0, n = A.gold(c, level, huntCurve),
			ch = r.chance or 0, p = cfg.offer.packMax}
	end
	return {c = list, s = cfg.offer.seconds}
end

-- a pick is valid when the key is one of the offered ones and the offer has not run out
function A.pickValid(pending, key, now)
	if type(pending) ~= "table" or type(key) ~= "string" then
		return false, "none"
	end
	if (now or 0) > (pending.expires or 0) then
		return false, "expired"
	end
	for _, k in ipairs(pending.keys or {}) do
		if k == key then
			return true
		end
	end
	return false, "unknown"
end

-- ------------------------------------------------------------------ the pack
-- the health a pack monster gets: its current maximum x (1 + hp%) (a multiplier of a maximum that already carries the
-- spell ranks' H, so check_health_paths.py lists altar.lua under ALLOWED); its health keeps the same share
function A.empowered(maxHealth, health, hp)
	local newMax = floor(maxHealth * (100 + hp) / 100 + 0.5)
	local share = maxHealth > 0 and health / maxHealth or 1
	return newMax, max(1, floor(newMax * share + 0.5))
end

-- pick the pack from candidates {{id, dist}}: the nearest packMax; nil when fewer than packMin
function A.pickPack(cfg, candidates)
	local list = {}
	for _, c in ipairs(candidates) do
		if (c.dist or 0) <= cfg.offer.radius then
			list[#list + 1] = c
		end
	end
	if #list < cfg.offer.packMin then
		return nil
	end
	table.sort(list, function(a, b)
		if a.dist ~= b.dist then
			return a.dist < b.dist
		end
		return a.id < b.id
	end)
	local out = {}
	for i = 1, min(#list, cfg.offer.packMax) do
		out[#out + 1] = list[i].id
	end
	return out
end

-- a pack state: {guid, key, left = {id = true}, count, expires, level}
function A.newPack(cfg, guid, choice, ids, now, level)
	local left = {}
	for _, id in ipairs(ids) do
		left[id] = true
	end
	return {guid = guid, key = choice.key, left = left, count = #ids, expires = now + cfg.offer.packSeconds, level = level}
end

-- one pack monster died: "pay" when it was the last of its pack (in time), "lost" when the pack ran out of time,
-- "wait" otherwise, nil when the monster is not of this pack
function A.packDeath(pack, id, now)
	if not pack or not pack.left[id] then
		return nil
	end
	pack.left[id] = nil
	pack.count = pack.count - 1
	if now > pack.expires then
		return "lost"
	end
	if pack.count <= 0 then
		return "pay"
	end
	return "wait"
end

-- ------------------------------------------------------------------ the orb roll
-- true when a kill at `now` drops an orb: the deal still runs and the roll hits
function A.orbRoll(until_, chance, now, rand)
	until_, chance = tonumber(until_) or 0, tonumber(chance) or 0
	if until_ <= 0 or now > until_ or chance <= 0 then
		return false
	end
	return rand(1, 10000) <= chance
end

function A.orbKey(cfg, rand)
	return cfg.orbKeys[rand(1, #cfg.orbKeys)]
end

-- ------------------------------------------------------------------ the model
-- altars an hour for a hunter of `killsPerHour`, held by the cooldown
function A.altarsPerHour(cfg, killsPerHour)
	return min(killsPerHour / cfg.spawn.oneIn, 3600 / cfg.spawn.cooldownSeconds)
end

-- the most gold minutes one altar can pay (the player always takes the richest gold deal)
function A.maxGoldMinutes(cfg)
	local best = 0
	for _, c in ipairs(cfg.choices) do
		if c.reward.kind == "gold" then
			best = max(best, c.reward.minutes)
		end
	end
	return best
end

return A
