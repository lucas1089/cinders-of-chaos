-- ashrite_core.lua: the pure rules of the Ashen Rite (O922; ashrite.lua is the engine glue, ashrite_config.lua the numbers).
-- No engine calls: tests/ashrite_test.lua runs it under LuaJIT and Lua 5.3; tools/ashrite_model.py and
-- tools/gold_faucets_model.lua read it too. docs/RITO_DAS_CINZAS.md, server/README.md "Ashen Rite (O922)".
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- A rite (R.newRite) is a plain table: state "idle" (the circle waits for its brazier), "wave" (a ring runs), "choice"
-- (a ring is cleared, the starter picks), "boss" (the Ashborn lives), "sealed" (claimed or the Ashborn slain) or "failed"
-- (a death or the clock). The glue asks the rite what to do (R.tick, R.wantSpawns) and tells it what happened (R.onKill,
-- R.deepen, R.claim, R.fail).

ChaosAshRiteCore = ChaosAshRiteCore or {}
local R = ChaosAshRiteCore

local floor, max, min, ceil, sqrt = math.floor, math.max, math.min, math.ceil, math.sqrt

local OFFER_KINDS = {essence = true, orb = true, item = true, rune = true}

-- ------------------------------------------------------------------ config
-- the list of problems of a config (empty when it is sound)
function R.validate(cfg)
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
	need(type(cfg.opcode) == "number", "opcode")
	local st = cfg.storage or {}
	need(type(st.base) == "number" and type(st.last) == "number" and st.last - st.base == 9, "storage block of 10")
	for _, k in ipairs({"lastRite", "sealed"}) do
		need(type(st[k]) == "number" and st[k] >= 0 and st.base + st[k] <= st.last, "storage slot " .. k)
	end
	need(type(cfg.aid) == "number" and cfg.aid > 0, "aid")
	local sp = cfg.spawn or {}
	need((sp.oneIn or 0) >= 1, "spawn.oneIn")
	need((sp.cooldownSeconds or 0) > 0, "spawn.cooldownSeconds")
	need((sp.ttlSeconds or 0) > 0, "spawn.ttlSeconds")
	need((sp.radius or 0) >= 2, "spawn.radius")
	need((sp.walkShare or 0) > 0 and sp.walkShare <= 100, "spawn.walkShare")
	need((cfg.season or {}).oneIn ~= nil and cfg.season.oneIn >= 1 and cfg.season.oneIn <= sp.oneIn, "season.oneIn")
	local rings = cfg.rings or {}
	need(#rings >= 2, "at least two rings")
	local prev
	for i, r in ipairs(rings) do
		local where = "ring " .. i
		need((r.kills or 0) > 0 and (r.seconds or 0) > 0 and (r.alive or 0) > 0, where .. ": kills / seconds / alive")
		need((r.magic or -1) >= 0 and (r.rare or -1) >= 0 and r.magic + r.rare <= 100, where .. ": magic / rare shares")
		need((r.gold or 0) > 0 and (r.essences or -1) >= 0 and (r.orbs or -1) >= 0, where .. ": the burst")
		if prev then
			-- every ring is harder than the one before: more monsters at once, no slower, a shorter or equal clock,
			-- more of the tiered ones; and it pays more
			need(r.alive >= prev.alive and r.speed >= prev.speed and r.seconds <= prev.seconds, where .. ": no easier than the ring before")
			need(r.magic >= prev.magic and r.rare >= prev.rare, where .. ": no fewer tiered monsters than the ring before")
			need(r.gold > prev.gold, where .. ": pays more gold than the ring before")
		end
		prev = r
	end
	need((cfg.seal or {}).goldPerRing ~= nil and cfg.seal.goldPerRing > 0, "seal.goldPerRing")
	need((cfg.choice or {}).seconds ~= nil and cfg.choice.seconds > 0, "choice.seconds")
	local b = cfg.boss or {}
	need((b.healthMult or 0) >= 1 and (b.seconds or 0) > 0, "boss.healthMult / seconds")
	need((b.fateChance or -1) >= 0 and b.fateChance <= 100, "boss.fateChance")
	local p = cfg.party or {}
	need((p.maxMembers or 0) >= 1 and (p.radius or 0) > 0, "party")
	need((p.goldPer or -1) >= 0 and p.goldPer < 100, "party.goldPer keeps a party member under the solo gold")
	need(type(cfg.orbKeys) == "table" and #cfg.orbKeys > 0, "orbKeys")
	need(cfg.chaseFree == true, "chaseFree")
	local pd = cfg.pedlar or {}
	need(type(pd.name) == "string" and pd.name ~= "", "pedlar.name")
	need((pd.seconds or 0) > 0 and (pd.stock or 0) >= 1, "pedlar.seconds / stock")
	need((pd.round or 0) >= 1 and (pd.minPrice or 0) >= 0, "pedlar.round / minPrice")
	local seen = {}
	local chase = {}
	for _, k in ipairs(cfg.chaseKinds or {}) do
		chase[k] = true
	end
	for i, o in ipairs(pd.offers or {}) do
		local where = "offer " .. i .. " (" .. tostring(o.key) .. ")"
		need(type(o.key) == "string" and o.key ~= "" and not seen[o.key], where .. ": key missing or twice")
		seen[o.key or i] = true
		need(OFFER_KINDS[o.kind] == true, where .. ": kind")
		need(not chase[o.kind], where .. ": a chase drop is not for sale")
		need((o.count or 0) >= 1 and (o.minutes or 0) > 0 and (o.weight or 0) > 0, where .. ": count / minutes / weight")
		if o.kind == "orb" then
			need(type(o.orb) == "string", where .. ": orb key")
		elseif o.kind == "item" then
			need(type(o.id) == "number", where .. ": item id")
		end
	end
	need(#(pd.offers or {}) >= (pd.stock or 1), "pedlar: at least `stock` offers")
	return bad
end

function R.ringCount(cfg)
	return #cfg.rings
end

-- ------------------------------------------------------------------ the gates
-- true when the rite runs at all (the switch)
function R.enabled(cfg)
	return type(cfg) == "table" and cfg.enabled == true
end

-- the one-in chance of a kill for a character of realm `realm` while `season` runs (the season hook: a season whose
-- mechanic is the rite's finds circles more often; the standard realm keeps the plain chance)
function R.oneInFor(cfg, season, realm)
	if type(season) == "table" and season.mechanic == cfg.season.mechanic and realm ~= nil and realm ~= 0 and realm == season.id then
		return cfg.season.oneIn
	end
	return cfg.spawn.oneIn
end

-- k: {level, monsterHealth, summon, boss, instance, riteMonster, now, last, alive, oneIn}; rand(a, b): an integer in [a, b]
-- returns true when this kill leaves a circle
function R.rollSpawn(cfg, k, rand)
	local sp = cfg.spawn
	if not R.enabled(cfg) or k.summon or k.boss or k.instance or k.riteMonster then
		return false
	end
	if (k.level or 0) < (sp.minLevel or 0) or (k.monsterHealth or 0) < (sp.minMonsterHealth or 0) then
		return false
	end
	if (k.alive or 0) >= sp.maxAlive then
		return false
	end
	local last = tonumber(k.last) or -1
	if last > 0 and (k.now or 0) - last < sp.cooldownSeconds then
		return false
	end
	return rand(1, k.oneIn or sp.oneIn) == 1
end

-- ------------------------------------------------------------------ the circle
-- the ring tiles of a circle of radius r round {x, y, z}: every tile whose distance from the centre rounds to r, in a
-- fixed order (clockwise from north)
function R.ringTiles(center, r)
	local out = {}
	for dy = -r - 1, r + 1 do
		for dx = -r - 1, r + 1 do
			local d = sqrt(dx * dx + dy * dy)
			if d >= r - 0.5 and d < r + 0.5 then
				out[#out + 1] = {x = center.x + dx, y = center.y + dy, z = center.z, a = math.atan2 and math.atan2(dx, -dy) or math.atan(dx, -dy)}
			end
		end
	end
	table.sort(out, function(a, b)
		local aa, ab = a.a < 0 and a.a + 2 * math.pi or a.a, b.a < 0 and b.a + 2 * math.pi or b.a
		if aa ~= ab then
			return aa < ab
		end
		if a.y ~= b.y then
			return a.y < b.y
		end
		return a.x < b.x
	end)
	for _, t in ipairs(out) do
		t.a = nil
	end
	return out
end

-- the glyph points: `n` tiles spread evenly over the ring (the effects flare there)
function R.glyphTiles(center, r, n)
	local ring = R.ringTiles(center, r)
	local out = {}
	if #ring == 0 then
		return out
	end
	n = min(n, #ring)
	for i = 0, n - 1 do
		out[#out + 1] = ring[floor(i * #ring / n) + 1]
	end
	return out
end

-- the guardian's seal: the ring tile due north of the centre (where the Ashborn rises)
function R.guardianTile(center, r)
	return {x = center.x, y = center.y - r, z = center.z}
end

-- true when a circle may sit here: the centre is walkable and at least walkShare percent of its ring tiles are
function R.siteOk(cfg, centerWalkable, walkable, total)
	if not centerWalkable or (total or 0) <= 0 then
		return false
	end
	return walkable * 100 >= cfg.spawn.walkShare * total
end

-- the candidate centres round a kill, the kill's tile first, then outwards (Chebyshev rings up to searchRadius)
function R.centreCandidates(cfg, pos)
	local out = {{x = pos.x, y = pos.y, z = pos.z}}
	for d = 1, cfg.spawn.searchRadius or 0 do
		for dy = -d, d do
			for dx = -d, d do
				if max(math.abs(dx), math.abs(dy)) == d then
					out[#out + 1] = {x = pos.x + dx, y = pos.y + dy, z = pos.z}
				end
			end
		end
	end
	return out
end

-- ------------------------------------------------------------------ the monster pool
-- seen: list of names near the circle; poolRows: bounty_pool.lua `hunt` rows ({name, level, spawns}); level: the
-- character's. Returns the list of names the rite spawns (at most pool.maxNames, sorted for determinism)
function R.buildPool(cfg, seen, poolRows, level)
	local pc = cfg.pool
	local lo, hi = level * (100 - pc.band) / 100, level * (100 + pc.band) / 100
	local byName = {}
	for _, row in ipairs(poolRows or {}) do
		byName[row.name:lower()] = row
	end
	local out, has = {}, {}
	for _, name in ipairs(seen or {}) do
		local key = tostring(name):lower()
		local row = byName[key]
		if not has[key] and (not row or (row.level >= lo and row.level <= hi)) then
			has[key] = true
			out[#out + 1] = row and row.name or name
		end
	end
	if #out == 0 then
		local band = {}
		for _, row in ipairs(poolRows or {}) do
			if row.level >= lo and row.level <= hi then
				band[#band + 1] = row
			end
		end
		table.sort(band, function(a, b)
			local da, db = math.abs(a.level - level), math.abs(b.level - level)
			if da ~= db then
				return da < db
			end
			return a.name < b.name
		end)
		for i = 1, min(#band, pc.fallback) do
			out[#out + 1] = band[i].name
		end
	end
	table.sort(out)
	while #out > pc.maxNames do
		table.remove(out)
	end
	return out
end

-- the Ashborn's kind: the pool name of the highest bounty pool level (the first name when the pool knows none)
function R.bossName(pool, poolRows)
	local levels = {}
	for _, row in ipairs(poolRows or {}) do
		levels[row.name:lower()] = row.level
	end
	local best, bestLevel
	for _, name in ipairs(pool) do
		local lv = levels[name:lower()] or -1
		if not best or lv > bestLevel then
			best, bestLevel = name, lv
		end
	end
	return best
end

-- ------------------------------------------------------------------ the party
-- the members that join: the starter first, then up to maxMembers - 1 of `others` ({id, dist, sameSide}) by distance
function R.partyMembers(cfg, starterId, others)
	local list = {}
	for _, o in ipairs(others or {}) do
		if o.id ~= starterId and o.sameSide and (o.dist or math.huge) <= cfg.party.radius then
			list[#list + 1] = o
		end
	end
	table.sort(list, function(a, b)
		if a.dist ~= b.dist then
			return a.dist < b.dist
		end
		return a.id < b.id
	end)
	local out = {starterId}
	for i = 1, min(#list, cfg.party.maxMembers - 1) do
		out[#out + 1] = list[i].id
	end
	return out
end

-- ------------------------------------------------------------------ the rings
-- the ring `d` for a party of `n`: {kills, seconds, alive, speed, magic, rare}
function R.ring(cfg, d, n)
	local r = cfg.rings[d]
	if not r then
		return nil
	end
	n = max(1, n or 1)
	local p = cfg.party
	return {
		d = d,
		kills = ceil(r.kills * (100 + p.killsPer * (n - 1)) / 100),
		seconds = r.seconds,
		alive = min(p.aliveMax, r.alive + p.alivePer * (n - 1)),
		speed = r.speed, magic = r.magic, rare = r.rare
	}
end

-- the tier a ring's spawn comes in: "normal", "magic" or "rare" (rand over 1..10000)
function R.rollTier(cfg, d, rand)
	local r = cfg.rings[d]
	local roll = rand(1, 10000)
	if roll <= floor(r.rare * 100 + 0.5) then
		return "rare"
	end
	if roll <= floor((r.rare + r.magic) * 100 + 0.5) then
		return "magic"
	end
	return "normal"
end

-- the speed a ring's monster gains (whole points, from its base speed)
function R.speedGain(cfg, d, baseSpeed)
	local r = cfg.rings[d]
	return floor((baseSpeed or 0) * (r and r.speed or 0) / 100)
end

-- the Ashborn's extra health: its maximum (already x the Legendary tier and the spell ranks' H) x healthMult
function R.bossHealth(cfg, maxHealth)
	return floor(maxHealth * cfg.boss.healthMult + 0.5)
end

-- ------------------------------------------------------------------ the rite
-- spec: {id, owner (guid), ownerId, level, center, pool, members, tester, now}
function R.newRite(cfg, spec)
	return {
		id = spec.id, owner = spec.owner, ownerId = spec.ownerId, level = spec.level or 1, center = spec.center,
		pool = spec.pool or {}, members = spec.members or {spec.ownerId}, tester = spec.tester and true or false,
		state = "idle", ring = 0, kills = 0, need = 0, endsAt = (spec.now or 0) + cfg.spawn.ttlSeconds,
		cleared = 0, bursts = 0, essences = 0, orbs = 0, gold = 0, sealPaid = false, why = nil
	}
end

function R.partySize(rite)
	return max(1, #(rite.members or {}))
end

local function enterRing(cfg, rite, d, now)
	local ring = R.ring(cfg, d, R.partySize(rite))
	rite.state = "wave"
	rite.ring = d
	rite.kills = 0
	rite.need = ring.kills
	rite.alive = ring.alive
	rite.endsAt = now + ring.seconds
	return ring
end

-- the starter uses the brazier: Ring 1 starts. Returns the ring, or nil and why
function R.start(cfg, rite, now, members)
	if rite.state ~= "idle" then
		return nil, "running"
	end
	if now > rite.endsAt then
		return nil, "faded"
	end
	if members then
		rite.members = members
	end
	return enterRing(cfg, rite, 1, now)
end

-- may this player (its guid, party ids, tester side) touch the rite? The starter, a party member of the starter, of the
-- same side (testers with testers)
function R.mayUse(rite, guid, sameParty, tester)
	if (tester and true or false) ~= rite.tester then
		return false
	end
	return guid == rite.owner or sameParty == true
end

-- how many monsters rise now: the field is topped up to `alive`, never more than the ring still needs, at most perTick
function R.wantSpawns(cfg, rite, aliveNow)
	if rite.state ~= "wave" then
		return 0
	end
	local still = rite.need - rite.kills - aliveNow
	return max(0, min(rite.alive - aliveNow, still, cfg.spawnPerTick))
end

-- a rite monster died. Returns "ring" (a ring is cleared: pay its burst, then the choice), "last" (the last ring is
-- cleared: pay, then the Ashborn), "sealed" (the Ashborn died), "count" (one more on the bar) or nil (nothing to do)
function R.onKill(cfg, rite, now, isBoss)
	if isBoss then
		if rite.state ~= "boss" then
			return nil
		end
		rite.state = "sealed"
		rite.why = "boss"
		return "sealed"
	end
	if rite.state ~= "wave" then
		return nil
	end
	rite.kills = rite.kills + 1
	if rite.kills < rite.need then
		return "count"
	end
	rite.cleared = rite.ring
	if rite.ring >= #cfg.rings then
		rite.state = "boss"
		rite.endsAt = now + cfg.boss.seconds
		return "last"
	end
	rite.state = "choice"
	rite.endsAt = now + cfg.choice.seconds
	return "ring"
end

-- the starter stokes the rite: the next ring starts. Returns the ring, or nil and why
function R.deepen(cfg, rite, now)
	if rite.state ~= "choice" then
		return nil, "no choice"
	end
	if now > rite.endsAt then
		return nil, "expired"
	end
	return enterRing(cfg, rite, rite.ring + 1, now)
end

-- the starter seals the rite at a choice. true when it is sealed now
function R.claim(rite)
	if rite.state ~= "choice" then
		return false
	end
	rite.state = "sealed"
	rite.why = "claim"
	return true
end

-- the rite fails (a death, the clock, the starter left): the ring under way and the seal are lost
function R.fail(rite, why)
	if rite.state == "sealed" or rite.state == "failed" then
		return false
	end
	rite.state = "failed"
	rite.why = why or "timer"
	return true
end

-- what the clock says: "fade" (an idle circle ran out), "fail" (a ring or the Ashborn ran out), "claim" (a choice ran
-- out: the rite seals itself) or nil
function R.tick(rite, now)
	if now <= (rite.endsAt or 0) then
		return nil
	end
	if rite.state == "idle" then
		return "fade"
	elseif rite.state == "wave" or rite.state == "boss" then
		return "fail"
	elseif rite.state == "choice" then
		return "claim"
	end
	return nil
end

function R.secondsLeft(rite, now)
	return max(0, (rite.endsAt or 0) - now)
end

-- ------------------------------------------------------------------ the money
-- linear between the points of a {level, gold an hour} curve, flat beyond
function R.curve(points, level)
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

-- the gold of `minutes` of the curve at a level for a party of n (the party adds goldPer percent per member)
function R.gold(cfg, minutes, level, huntCurve, n)
	n = max(1, n or 1)
	local solo = R.curve(huntCurve, level) * minutes / 60
	return floor(solo * (100 + cfg.party.goldPer * (n - 1)) / 100)
end

-- the essence tier index of a level (data/lib/chaos_craftlayer_config.lua essences.tiers), nil under the first band
function R.essenceTier(craft, level)
	for i, t in ipairs(craft.essences.tiers) do
		if level >= t.minLevel and level <= t.maxLevel then
			return i
		end
	end
	return nil
end

-- the item id of an essence of family index f at tier index t
function R.essenceId(craft, f, t)
	return craft.firstEssence + (f - 1) * #craft.essences.tiers + (t - 1)
end

-- the burst of a ring (or of the Ashborn: d = "boss", or of the seal: d = "seal"): {gold, essences = {ids}, orbs =
-- {keys}, fate = bool}. craft: chaos_craftlayer_config.lua (nil: no essences; under the first essence band they turn
-- into orbs)
function R.burst(cfg, d, level, huntCurve, n, craft, rand, cleared)
	local out = {gold = 0, essences = {}, orbs = {}, fate = false}
	local minutes, ess, orbs = 0, 0, 0
	if d == "seal" then
		minutes = cfg.seal.goldPerRing * (cleared or 0)
	elseif d == "boss" then
		ess, orbs = cfg.boss.essences, cfg.boss.orbs
		out.fate = rand(1, 100) <= cfg.boss.fateChance
	else
		local r = cfg.rings[d]
		minutes, ess, orbs = r.gold, r.essences, r.orbs
	end
	if minutes > 0 then
		out.gold = R.gold(cfg, minutes, level, huntCurve, n)
	end
	local tier = craft and R.essenceTier(craft, level)
	if not tier then
		orbs = orbs + ess
		ess = 0
	end
	for _ = 1, ess do
		out.essences[#out.essences + 1] = R.essenceId(craft, rand(1, #craft.essences.families), tier)
	end
	for _ = 1, orbs do
		out.orbs[#out.orbs + 1] = cfg.orbKeys[rand(1, #cfg.orbKeys)]
	end
	return out
end

-- the burst counted into the rite's tally (the summary line)
function R.tally(rite, burst)
	rite.bursts = rite.bursts + 1
	rite.gold = rite.gold + (burst.gold or 0)
	rite.essences = rite.essences + #(burst.essences or {})
	rite.orbs = rite.orbs + #(burst.orbs or {}) + (burst.fate and 1 or 0)
end

-- gold -> coin stacks {{id, count}} (crystal 10000, platinum 100, gold 1; stacks of at most 100)
R.COINS = {{id = 2160, worth = 10000}, {id = 2152, worth = 100}, {id = 2148, worth = 1}}
function R.coins(gold)
	local out = {}
	gold = max(0, floor(gold or 0))
	for _, c in ipairs(R.COINS) do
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

-- ------------------------------------------------------------------ Vesk the Ash Tinker
-- the price of an offer at a level: minutes of the curve, rounded up to `round`, at least minPrice
function R.price(cfg, offer, level, huntCurve)
	local pd = cfg.pedlar
	local raw = R.curve(huntCurve, level) * offer.minutes / 60
	return max(pd.minPrice, ceil(raw / pd.round) * pd.round)
end

-- the offers of a level (minLevel), in config order
function R.offersFor(cfg, level)
	local out = {}
	for _, o in ipairs(cfg.pedlar.offers) do
		if level >= (o.minLevel or 0) then
			out[#out + 1] = o
		end
	end
	return out
end

-- the stock: `stock` distinct offers by weight among those of the level, each {key, kind, count, price, orb, id}
function R.pedlarStock(cfg, level, huntCurve, rand)
	local pool = R.offersFor(cfg, level)
	local out = {}
	while #out < cfg.pedlar.stock and #pool > 0 do
		local total = 0
		for _, o in ipairs(pool) do
			total = total + o.weight
		end
		local roll = rand(1, total)
		local acc = 0
		for i, o in ipairs(pool) do
			acc = acc + o.weight
			if roll <= acc then
				out[#out + 1] = {key = o.key, kind = o.kind, count = o.count, orb = o.orb, id = o.id,
					price = R.price(cfg, o, level, huntCurve)}
				table.remove(pool, i)
				break
			end
		end
	end
	return out
end

-- may this buyer take this offer? stock: R.pedlarStock; bought: {key = true} of this buyer; gold: what the buyer holds
-- (backpack and bank). Returns the row, or nil and why ("gone", "unknown", "sold", "gold", "far")
function R.buyCheck(stock, key, bought, gold, now, leavesAt, dist, reach)
	if (now or 0) > (leavesAt or 0) then
		return nil, "gone"
	end
	if (dist or 0) > (reach or math.huge) then
		return nil, "far"
	end
	for _, row in ipairs(stock or {}) do
		if row.key == key then
			if bought and bought[key] then
				return nil, "sold"
			end
			if (gold or 0) < row.price then
				return nil, "gold"
			end
			return row
		end
	end
	return nil, "unknown"
end

-- ------------------------------------------------------------------ the payloads (client game_ashrite)
-- the HUD: {st, d, m (rings), k, n, t, b, nm (the rite's name key)}
function R.hudPayload(cfg, rite, now)
	return {st = rite.state, d = rite.ring, m = #cfg.rings, k = rite.kills, n = rite.need, t = R.secondsLeft(rite, now),
		b = rite.bursts}
end

-- the choice: the ring cleared, what the next ring adds, the seal's gold now, the seconds to pick
function R.choicePayload(cfg, rite, now, huntCurve)
	local n = R.partySize(rite)
	local nextRing = R.ring(cfg, rite.ring + 1, n)
	local r = cfg.rings[rite.ring + 1]
	return {
		d = rite.ring, m = #cfg.rings,
		nx = {d = nextRing.d, k = nextRing.kills, s = nextRing.seconds, a = nextRing.alive, sp = nextRing.speed,
			mg = r.magic, rr = r.rare, g = R.gold(cfg, r.gold, rite.level, huntCurve, n), e = r.essences, o = r.orbs,
			boss = (rite.ring + 1) >= #cfg.rings},
		seal = R.gold(cfg, cfg.seal.goldPerRing * rite.ring, rite.level, huntCurve, n),
		s = R.secondsLeft(rite, now)
	}
end

-- the summary: rings cleared, bursts, essences, orbs, gold, sealed or not and why
function R.summaryPayload(rite)
	return {d = rite.cleared, b = rite.bursts, e = rite.essences, o = rite.orbs, g = rite.gold,
		ok = rite.state == "sealed", why = rite.why or ""}
end

-- the pedlar window for one buyer: {t, gold, items = [{k, kind, c, p, sold, id}]} (id: the client id the glue gives)
function R.pedlarPayload(cfg, stock, bought, gold, leavesAt, now, clientIds)
	local items = {}
	for _, row in ipairs(stock or {}) do
		items[#items + 1] = {k = row.key, kind = row.kind, c = row.count, p = row.price, sold = (bought and bought[row.key]) and true or false,
			id = clientIds and clientIds[row.key] or 0}
	end
	return {nm = cfg.pedlar.name, t = max(0, (leavesAt or 0) - now), gold = gold or 0, items = items}
end

-- ------------------------------------------------------------------ the models
-- circles an hour for a hunter of `killsPerHour` with the one-in chance `oneIn`, held by the cooldown
function R.ritesPerHour(cfg, killsPerHour, oneIn)
	return min(killsPerHour / (oneIn or cfg.spawn.oneIn), 3600 / cfg.spawn.cooldownSeconds)
end

-- the most gold minutes one rite pays: every ring and the seal
function R.maxGoldMinutes(cfg)
	local sum = 0
	for _, r in ipairs(cfg.rings) do
		sum = sum + r.gold
	end
	return sum + cfg.seal.goldPerRing * #cfg.rings
end

-- the seconds of a full rite (every ring's clock and the Ashborn's, the choices taken at once)
function R.maxSeconds(cfg)
	local sum = cfg.boss.seconds
	for _, r in ipairs(cfg.rings) do
		sum = sum + r.seconds
	end
	return sum
end

-- the mean health of a ring's spawn in normal monsters (the tier health factors {magic =, rare =} of monster_tiers.lua)
function R.healthMean(cfg, d, tierHp)
	local r = cfg.rings[d]
	return 1 + r.magic / 100 * (tierHp.magic - 1) + r.rare / 100 * (tierHp.rare - 1)
end

-- the mean damage of a ring's spawn against a normal monster's (the tier damage factors)
function R.damageMean(cfg, d, tierDmg)
	local r = cfg.rings[d]
	return 1 + r.magic / 100 * (tierDmg.magic - 1) + r.rare / 100 * (tierDmg.rare - 1)
end

return R
