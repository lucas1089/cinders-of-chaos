-- bargain_core.lua: the pure rules of the Rift Bargains (O921; bargain.lua is the engine glue, bargain_config.lua the
-- numbers). No engine calls and nothing of a rift: any timed run content keeps a state of its own and calls it.
-- tests/bargain_test.lua runs it under LuaJIT and Lua 5.3. server/README.md "Rift Bargains (O921)".
--
--   B.validate(cfg)                           problems of a config (empty list when sound)
--   B.def(cfg, key) / B.values(cfg, key, g)   a bargain and its numbers at grade g: {buff, reward, need}
--   B.cap(cfg, tier)                          bargains in force at once for a key tier
--   B.newState(cfg, tier, opts)               a run's state; opts.brand = the element of the content's own brand (or nil)
--   B.gradeFor(cfg, tier, rand)               a card's grade
--   B.offer(cfg, st, now, rand)               the next offer (a list of {key, grade}) or nil + why; kept in st.offer
--   B.take(cfg, st, key, now)                 the bargain taken from the offer, or nil + "none" | "expired" | "gone" | "full"
--   B.skip(st)                                drops the offer
--   B.apply(cfg, fx, b)                       one bargain's buff on a run's effects table (fx of rift_core R.effects);
--                                             returns what the living monsters need now: {health = mult, speed = add, rares = n}
--   B.setRares(b, ids)                        the monsters a "rares" bargain turned rare (its condition)
--   B.onKill(st, info)                        a counted kill: info {tier = "normal" | "magic" | ..., id}; returns the bargains it fulfils
--   B.onProgress(cfg, st, killed, bossAt)     checkpoints reached: {reached = {index, ...}, offer = true when one is due, done = {...}}
--   B.onGuardian(st)                          the guardian died: the bargains it fulfils
--   B.onEnd(st, ok)                           the run ended: the open bargains are lost (ok or not), returns them
--   B.memberCount(n, partyMult, rand)         a per-member count x the content's party reward (fractions a chance)
--   B.essenceId(craft, family, level)         the O870 essence id of a family at a level (nil: no tier, unknown family)
--   B.chest(cfg, st, r, bonusRarity)          a finisher's chest {gold, chaos, rolls, rarityMult} with the won chest bargains
--   B.chestGoldMax(cfg) / B.worstStack(cfg, tier)   numbers the balance models read
--   B.barNames(cfg, st)                       the bar lines of the bargains in force
--   B.offerPayload(cfg, st, now) / B.panelPayload(cfg, st, extra)   what the client gets
-- Every random number comes from the `rand(a, b)` argument (integer in [a, b]).
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosBargainCore = ChaosBargainCore or {}
local B = ChaosBargainCore

local floor, max, min = math.floor, math.max, math.min

local BUFF_KINDS = {health = true, speed = true, damage = true, brand = true, fester = true, resist = true, rares = true}
local REWARD_KINDS = {rolls = "chest", gold = "chest", rarity = "chest", chaos = "chest", essence = "per", xp = "per"}
local COND_KINDS = {affixed = true, rares = true, checkpoint = true, guardian = true}
local ELEMENTS = {fire = true, ice = true, energy = true}
B.REWARD_WHERE = REWARD_KINDS

-- ------------------------------------------------------------------ config
function B.validate(cfg)
	local bad = {}
	local function need(cond, text)
		if not cond then
			bad[#bad + 1] = text
		end
	end
	if type(cfg) ~= "table" then
		return {"config is not a table"}
	end
	need(type(cfg.opcode) == "number", "opcode")
	need((cfg.cap or 0) >= 1, "cap")
	need((cfg.capExtraFrom or 0) >= 1, "capExtraFrom")
	local cps = cfg.checkpoints or {}
	need(#cps >= 2 and cps[#cps] == 100, "checkpoints end at 100 (the guardian's call)")
	for i = 2, #cps do
		need(cps[i] > cps[i - 1], "checkpoints rise")
	end
	need(((cfg.offer or {}).count or 0) >= 2, "offer.count is at least 2")
	need(((cfg.offer or {}).seconds or 0) > 0, "offer.seconds")
	need(type(cfg.grades) == "table" and #cfg.grades >= 1, "grades")
	for i, row in ipairs(cfg.grades or {}) do
		need(type(row[2]) == "table" and #row[2] == 3, "grade row " .. i .. " has three weights")
	end
	need(type(cfg.gradeNames) == "table" and #cfg.gradeNames == 3, "gradeNames")
	need((cfg.rarityCap or 0) > 0, "rarityCap")
	need(cfg.chaseFree == true, "chaseFree")
	local chase = {}
	for _, k in ipairs(cfg.chaseKinds or {}) do
		chase[k] = true
	end
	need(type(cfg.bargains) == "table" and #cfg.bargains >= (cfg.offer and cfg.offer.count or 3), "at least offer.count bargains")
	local seen = {}
	for i, b in ipairs(cfg.bargains or {}) do
		local where = "bargain " .. i .. " (" .. tostring(b.key) .. ")"
		need(type(b.key) == "string" and b.key ~= "" and not seen[b.key], where .. ": key missing or twice")
		seen[b.key or i] = true
		need((b.weight or 0) > 0, where .. ": weight")
		local bf, rw, cd = b.buff or {}, b.reward or {}, b.cond or {}
		need(BUFF_KINDS[bf.kind] == true, where .. ": buff kind")
		need(REWARD_KINDS[rw.kind] ~= nil, where .. ": reward kind")
		need(not chase[rw.kind], where .. ": a chase drop is not a bargain reward")
		need(COND_KINDS[cd.kind] == true, where .. ": cond kind")
		for _, part in ipairs({{"buff", bf}, {"reward", rw}}) do
			local v = part[2].values
			need(type(v) == "table" and #v == 3, where .. ": " .. part[1] .. " has three grades")
			for g = 2, #(v or {}) do
				need(v[g] > v[g - 1], where .. ": " .. part[1] .. " grows with the grade")
			end
			need(type(v) == "table" and (v[1] or 0) > 0, where .. ": " .. part[1] .. " is positive")
		end
		if cd.kind == "affixed" then
			need(type(cd.values) == "table" and #cd.values == 3 and (cd.values[1] or 0) >= 1, where .. ": affixed counts")
		end
		if bf.kind == "brand" then
			need(ELEMENTS[bf.element] == true, where .. ": brand element")
			need(b.group == "brand", where .. ": a brand is of the group brand")
		end
		if rw.kind == "essence" then
			need(type(rw.family) == "string", where .. ": essence family")
		end
		if bf.kind == "rares" then
			need(cd.kind == "rares", where .. ": the rares buff is paid for killing them")
		end
		need(type(cfg.barNames) == "table" and type(cfg.barNames[b.key]) == "string", where .. ": bar name")
	end
	for _, k in ipairs({"offered", "taken", "paid", "chest", "lost", "full", "gone"}) do
		need(type((cfg.messages or {})[k]) == "string", "message " .. k)
	end
	return bad
end

function B.def(cfg, key)
	for _, b in ipairs(cfg.bargains) do
		if b.key == key then
			return b
		end
	end
	return nil
end

local function clampGrade(g)
	g = floor(tonumber(g) or 1)
	if g < 1 then
		return 1
	end
	if g > 3 then
		return 3
	end
	return g
end

-- the numbers of a bargain at a grade: {buff = value, reward = amount, need = count or nil}
function B.values(cfg, key, grade)
	local b = B.def(cfg, key)
	if not b then
		return nil
	end
	local g = clampGrade(grade)
	local need
	if b.cond.kind == "affixed" then
		need = b.cond.values[g]
	elseif b.cond.kind == "rares" then
		need = b.buff.values[g] -- the monsters it turns rare
	end
	return {buff = b.buff.values[g], reward = b.reward.values[g], need = need}
end

function B.cap(cfg, tier)
	return cfg.cap + (((tonumber(tier) or 0) >= cfg.capExtraFrom) and 1 or 0)
end

-- ------------------------------------------------------------------ state
-- opts: {brand = element of the content's own brand or nil}
function B.newState(cfg, tier, opts)
	opts = opts or {}
	return {tier = floor(tonumber(tier) or 1), cap = B.cap(cfg, tier), brand = opts.brand, taken = {}, offer = nil,
		offers = 0, cp = 0, rares = {}}
end

local function weighted(rows, rand)
	local total = 0
	for _, r in ipairs(rows) do
		total = total + r[2]
	end
	if total <= 0 then
		return nil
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

function B.gradeWeights(cfg, tier)
	tier = tonumber(tier) or 1
	for _, row in ipairs(cfg.grades) do
		if tier <= row[1] then
			return row[2]
		end
	end
	return cfg.grades[#cfg.grades][2]
end

function B.gradeFor(cfg, tier, rand)
	local w = B.gradeWeights(cfg, tier)
	return weighted({{1, w[1]}, {2, w[2]}, {3, w[3]}}, rand) or 1
end

-- the highest grade a tier can be offered (a 0 weight is never drawn)
function B.topGrade(cfg, tier)
	local w = B.gradeWeights(cfg, tier)
	for g = 3, 1, -1 do
		if (w[g] or 0) > 0 then
			return g
		end
	end
	return 1
end

local function inForce(st, key)
	for _, t in ipairs(st.taken) do
		if t.key == key then
			return true
		end
	end
	return false
end

-- may this bargain be offered to the state: not in force, its group free, a brand only of the content's own element
function B.allowed(cfg, st, b)
	if inForce(st, b.key) then
		return false
	end
	if b.group then
		for _, t in ipairs(st.taken) do
			local d = B.def(cfg, t.key)
			if d and d.group == b.group then
				return false
			end
		end
	end
	if b.buff.kind == "brand" and st.brand and st.brand ~= b.buff.element then
		return false
	end
	return true
end

-- the next offer: offer.count distinct bargains (fewer when fewer are allowed), each with its grade; nil + why
function B.offer(cfg, st, now, rand)
	if #st.taken >= st.cap then
		return nil, "full"
	end
	local pool = {}
	for _, b in ipairs(cfg.bargains) do
		if B.allowed(cfg, st, b) then
			pool[#pool + 1] = {b, b.weight}
		end
	end
	local list, picked = {}, {}
	while #list < cfg.offer.count and #pool > 0 do
		local b = weighted(pool, rand)
		for i, row in ipairs(pool) do
			if row[1] == b then
				table.remove(pool, i)
				break
			end
		end
		-- two brands never share an offer: only one could be taken
		if not (b.group and picked[b.group]) then
			if b.group then
				picked[b.group] = true
			end
			list[#list + 1] = {key = b.key, grade = B.gradeFor(cfg, st.tier, rand)}
		end
	end
	if #list == 0 then
		return nil, "none"
	end
	st.offers = st.offers + 1
	st.offer = {list = list, expires = now + cfg.offer.seconds}
	return list
end

function B.skip(st)
	st.offer = nil
end

-- the bargain `key` of the open offer, taken: the record kept in st.taken
function B.take(cfg, st, key, now)
	local o = st.offer
	if not o then
		return nil, "none"
	end
	if now > o.expires then
		st.offer = nil
		return nil, "expired"
	end
	if #st.taken >= st.cap then
		st.offer = nil
		return nil, "full"
	end
	local card
	for _, c in ipairs(o.list) do
		if c.key == key then
			card = c
		end
	end
	local b = card and B.def(cfg, key)
	if not b or not B.allowed(cfg, st, b) then
		return nil, "gone"
	end
	local v = B.values(cfg, key, card.grade)
	local rec = {key = key, grade = card.grade, buff = v.buff, reward = v.reward, need = v.need, have = 0,
		cond = b.cond.kind, rewardKind = b.reward.kind, where = REWARD_KINDS[b.reward.kind], status = "open",
		cpAt = st.cp, at = now}
	st.taken[#st.taken + 1] = rec
	st.offer = nil
	return rec
end

-- ------------------------------------------------------------------ the buffs
-- one bargain on a run's effects table (rift_core R.effects: health, speed, damage, brand, fester, resist); returns what
-- the living monsters need at once
function B.apply(cfg, fx, rec)
	local b = B.def(cfg, rec.key)
	local now = {health = 1, speed = 0, rares = 0}
	if not b then
		return now
	end
	local v, kind = rec.buff, b.buff.kind
	if kind == "health" then
		fx.health = (fx.health or 1) * (1 + v / 100)
		now.health = 1 + v / 100
	elseif kind == "speed" then
		fx.speed = (fx.speed or 0) + v
		now.speed = v
	elseif kind == "damage" then
		fx.damage = (fx.damage or 1) * (1 + v / 100)
	elseif kind == "brand" then
		if fx.brand and fx.brand.element == b.buff.element then
			fx.brand.share = fx.brand.share + v / 100
		else
			fx.brand = {element = b.buff.element, share = v / 100}
		end
	elseif kind == "fester" then
		fx.fester = (fx.fester or 0) + v
	elseif kind == "resist" then
		fx.resist = (fx.resist or 0) + v / 100
	elseif kind == "rares" then
		now.rares = v
	end
	return now
end

-- the monsters a "rares" bargain turned rare: its condition is their death (none there: `need` rare kills of any)
function B.setRares(rec, ids)
	rec.ids = {}
	local n = 0
	for _, id in ipairs(ids or {}) do
		rec.ids[id] = true
		n = n + 1
	end
	if n > 0 then
		rec.need = n
	else
		rec.ids = nil
	end
	return rec.need
end

-- ------------------------------------------------------------------ conditions
local function done(rec, out)
	rec.status = rec.where == "chest" and "won" or "paid"
	out[#out + 1] = rec
end

local AFFIXED = {magic = true, rare = true, legendary = true}
local RARE = {rare = true, legendary = true}

-- a counted kill of the run (not the guardian): the bargains it fulfils
function B.onKill(st, info)
	local out = {}
	local tier = info and info.tier or "normal"
	for _, rec in ipairs(st.taken) do
		if rec.status == "open" then
			if rec.cond == "affixed" and AFFIXED[tier] then
				rec.have = rec.have + 1
			elseif rec.cond == "rares" then
				if rec.ids then
					if info and info.id and rec.ids[info.id] then
						rec.ids[info.id] = nil
						rec.have = rec.have + 1
					end
				elseif RARE[tier] then
					rec.have = rec.have + 1
				end
			end
			if (rec.cond == "affixed" or rec.cond == "rares") and rec.have >= (rec.need or 1) then
				done(rec, out)
			end
		end
	end
	return out
end

-- a monster of a "rares" bargain left the run without a kill (removed): it no longer counts against it
function B.forget(st, id)
	local out = {}
	for _, rec in ipairs(st.taken) do
		if rec.status == "open" and rec.ids and rec.ids[id] then
			rec.ids[id] = nil
			rec.need = math.max(rec.have, (rec.need or 1) - 1)
			if rec.have >= rec.need and rec.need > 0 then
				done(rec, out)
			end
		end
	end
	return out
end

-- the checkpoints the kill count reached (killed of bossAt): reached = new checkpoint indexes; offer = true when an offer
-- is due (a new checkpoint before the last one, room left); done = the "checkpoint" bargains fulfilled
function B.onProgress(cfg, st, killed, bossAt)
	local res = {reached = {}, offer = false, done = {}}
	bossAt = max(1, tonumber(bossAt) or 1)
	local cps = cfg.checkpoints
	while st.cp < #cps and (killed or 0) * 100 >= cps[st.cp + 1] * bossAt do
		st.cp = st.cp + 1
		res.reached[#res.reached + 1] = st.cp
	end
	if #res.reached == 0 then
		return res
	end
	for _, rec in ipairs(st.taken) do
		if rec.status == "open" and rec.cond == "checkpoint" and st.cp > rec.cpAt then
			done(rec, res.done)
		end
	end
	res.offer = st.cp < #cps and #st.taken < st.cap
	return res
end

function B.onGuardian(st)
	local out = {}
	for _, rec in ipairs(st.taken) do
		if rec.status == "open" and (rec.cond == "guardian" or rec.cond == "checkpoint") then
			done(rec, out)
		end
	end
	st.guardian = true
	return out
end

-- the run ended: every open bargain is lost; a failed run loses the won chest bargains too, a sealed one keeps them for
-- its chest (B.chest reads "won" and chest "paid" alike: every finisher's chest gets them)
function B.onEnd(st, ok)
	local lost = {}
	for _, rec in ipairs(st.taken) do
		if rec.status == "open" or (not ok and rec.status == "won") then
			rec.status = "lost"
			lost[#lost + 1] = rec
		elseif ok and rec.status == "won" then
			rec.status = "paid"
		end
	end
	st.offer = nil
	st.ended = true
	st.ok = ok and true or false
	return lost
end

-- ------------------------------------------------------------------ the rewards
-- a per-member count x the content's party reward (fractions a chance of one more)
function B.memberCount(n, partyMult, rand)
	local x = (n or 0) * (partyMult or 1)
	local whole = floor(x)
	local frac = x - whole
	if frac > 0 and rand(1, 10000) <= floor(frac * 10000 + 0.5) then
		whole = whole + 1
	end
	return whole
end

-- the essence id (O870, data/lib/chaos_craftlayer_config.lua) of a family at a level: the tier whose band holds the level
-- (below the first band: the first tier); nil for an unknown family
function B.essenceId(craft, family, level)
	local e = craft and craft.essences
	if not e then
		return nil
	end
	local fi
	for i, f in ipairs(e.families) do
		if f.key == family then
			fi = i
		end
	end
	if not fi then
		return nil
	end
	local ti = 1
	for i, t in ipairs(e.tiers) do
		if level >= t.minLevel then
			ti = i
		end
	end
	return craft.firstEssence + (fi - 1) * #e.tiers + (ti - 1)
end

-- a finisher's chest r (rift_core R.reward: gold, chaos, rolls, rarityMult) with the won chest bargains (read only: every
-- finisher's chest gets them); bonusRarity =
-- the run's own summed rarity bonus (percent), so the total stays at cfg.rarityCap. Changes and returns r.
function B.chest(cfg, st, r, bonusRarity)
	if not st then
		return r
	end
	local goldPct, rarity, rolls, chaos = 0, 0, 0, 0
	for _, rec in ipairs(st.taken) do
		if rec.status == "won" or (rec.status == "paid" and rec.where == "chest") then
			if rec.rewardKind == "gold" then
				goldPct = goldPct + rec.reward
			elseif rec.rewardKind == "rarity" then
				rarity = rarity + rec.reward
			elseif rec.rewardKind == "rolls" then
				rolls = rolls + rec.reward
			elseif rec.rewardKind == "chaos" then
				chaos = chaos + rec.reward
			end
		end
	end
	if goldPct > 0 then
		r.gold = floor((r.gold or 0) * (1 + goldPct / 100))
	end
	if rolls > 0 then
		r.rolls = (r.rolls or 0) + rolls
	end
	if chaos > 0 then
		r.chaos = (r.chaos or 0) + chaos
	end
	if rarity > 0 then
		local base = tonumber(bonusRarity) or 0
		local room = max(0, cfg.rarityCap - base)
		local add = min(rarity, room)
		r.rarityMult = (r.rarityMult or 1) + add / 100
	end
	return r
end

-- the richest chest gold of one bargain (percent): the gold faucets model's input
function B.chestGoldMax(cfg)
	local best = 0
	for _, b in ipairs(cfg.bargains) do
		if b.reward.kind == "gold" then
			best = max(best, b.reward.values[3])
		end
	end
	return best
end

-- the hardest stack a key tier can hold against a player (the survival model's input): the cap of bargains with the
-- highest damage factor at the tier's top grade, one of a group. Returns {damage = factor of the monster hits, picks =
-- {keys}}. A brand adds its share; fester adds chance x share (cfg festerShare, rift_config festering.share); a "rares"
-- bargain adds its rares' extra damage over the run's monsters (rareShare: (1.5 - 1) x count / runMonsters).
function B.worstStack(cfg, tier, opts)
	opts = opts or {}
	local g = B.topGrade(cfg, tier)
	local cap = B.cap(cfg, tier)
	local rows = {}
	for _, b in ipairs(cfg.bargains) do
		local v = b.buff.values[g]
		local f = 1
		if b.buff.kind == "damage" then
			f = 1 + v / 100
		elseif b.buff.kind == "brand" then
			f = 1 + v / 100
		elseif b.buff.kind == "fester" then
			f = 1 + v / 100 * (opts.festerShare or 0.4)
		elseif b.buff.kind == "rares" then
			f = 1 + (opts.rareMult or 0.5) * v / max(1, opts.runMonsters or 100)
		end
		rows[#rows + 1] = {key = b.key, group = b.group, f = f}
	end
	table.sort(rows, function(a, b2)
		if a.f ~= b2.f then
			return a.f > b2.f
		end
		return a.key < b2.key
	end)
	local damage, picks, groups = 1, {}, {}
	for _, r in ipairs(rows) do
		if #picks >= cap then
			break
		end
		if not (r.group and groups[r.group]) then
			if r.group then
				groups[r.group] = true
			end
			picks[#picks + 1] = r.key
			damage = damage * r.f
		end
	end
	return {damage = damage, picks = picks, grade = g, cap = cap}
end

-- ------------------------------------------------------------------ the client
function B.barNames(cfg, st)
	local out = {}
	for _, rec in ipairs(st and st.taken or {}) do
		local n = cfg.barNames[rec.key]
		if n then
			out[#out + 1] = n
		end
	end
	return out
end

local function card(cfg, key, grade)
	local b = B.def(cfg, key)
	local v = B.values(cfg, key, grade)
	return {k = key, g = grade, b = v.buff, bk = b.buff.kind, el = b.buff.element, r = v.reward, rk = b.reward.kind,
		fam = b.reward.family, ck = b.cond.kind, n = v.need}
end
B.card = card

-- the offer the client shows: {c = [card], s = seconds left, t = bargains in force, cap}
function B.offerPayload(cfg, st, now)
	local o = st.offer
	if not o then
		return nil
	end
	local c = {}
	for _, x in ipairs(o.list) do
		c[#c + 1] = card(cfg, x.key, x.grade)
	end
	return {c = c, s = max(0, o.expires - now), t = #st.taken, cap = st.cap}
end

-- the run side panel: {p = [card + have, st], cp, cps, cap}; extra (the content's own fields: left, limit, rares) is copied
function B.panelPayload(cfg, st, extra)
	local p = {}
	for _, rec in ipairs(st.taken) do
		local c = card(cfg, rec.key, rec.grade)
		c.n = rec.need
		c.h = rec.have
		c.st = rec.status
		p[#p + 1] = c
	end
	local out = {p = p, cp = st.cp, cps = #cfg.checkpoints, cap = st.cap}
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

return B
