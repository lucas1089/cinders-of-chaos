-- Run from the server/ folder: luajit tests/bargain_test.lua (or lua5.3; CI runs both)
-- Ember Pacts (O921, bargain_core.lua, bargain_config.lua, bargain.lua): the config and the opcode of chaos_constants.lua,
-- the pair table (each buff with the reward that fits it), the grades, the offers (distinct, one brand, the key's own
-- brand), stacking and the cap, the take (expired, gone, full), the buffs on the run's effects, the conditions (affixed
-- kills, the turned rares, checkpoints, the guardian), failure, the chest (gold, rolls, orbs, rarity up to the cap, every
-- finisher alike), the party share, no gold loop, the faucet bound, the client keys; then bargain.lua on a mocked engine:
-- start sends an offer, a pick buffs the living monsters and the run's effects, kills pay, the bar lines, the end.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("bargain_test", "grep")
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/bargain_config.lua")
-- the shipped switch is OFF until the owner sees it in the client; the tests run the system switched on
local shippedEnabled = cfg.enabled
cfg.enabled = true
dofile("data/scripts/chaos/bargain_core.lua")
local B = ChaosBargainCore
local craft = dofile("data/lib/chaos_craftlayer_config.lua")
local riftCfg = dofile("data/scripts/chaos/rift_config.lua")

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function lcg(seed)
	local s = seed
	return function(a, b)
		s = (s * 16807) % 2147483647
		return a + s % (b - a + 1)
	end
end
local function first(a)
	return a
end

-- ---------------------------------------------------------------- config, opcode, docs
eq(shippedEnabled, false, "Ember Pacts ship off (OWNER: until the owner sees it in the client)")
local problems = B.validate(cfg)
eq(#problems, 0, "config problems (" .. table.concat(problems, "; ") .. ")")
eq(ChaosOpcodes.bargain, 139, "opcode in chaos_constants.lua")
eq(cfg.opcode, ChaosOpcodes.bargain, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "bargain" then
		check(op ~= 139, "opcode 139 also used by " .. name)
	end
end
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 139, "139 is a reserved opcode " .. op)
end
do
	-- no other client module names 139
	local scanned = 0
	local p = io.popen("grep -rlE 'OPCODE *= *139\\b|registerExtendedOpcode\\(139\\b' ../client/overlay/modules 2>/dev/null")
	local out = p and p:read("*a") or ""
	if p then p:close() end
	for line in out:gmatch("[^\n]+") do
		scanned = scanned + 1
		check(line:find("game_bargain", 1, true) ~= nil, "opcode 139 named by " .. line)
	end
	POSIX.found(scanned, "the client modules naming 139 (game_bargain at least)")
	local readme = io.open("README.md"):read("*a")
	check(readme:find("Ember Pacts (O921)", 1, true) ~= nil, "README section")
	check(readme:find("| 139 | `bargain`", 1, true) ~= nil, "README opcode row")
end

-- ---------------------------------------------------------------- the pair table
-- each buff with the reward that fits it (owner 2026-12-08: life -> items from the guardian, speed -> gold, an element ->
-- essences of that element, more rares -> rarity, damage -> experience)
local PAIRS = {health = "rolls", speed = "gold", damage = "xp", brand = "essence", fester = "essence", rares = "rarity",
	resist = "chaos"}
local FAMILY = {fire = "flame", ice = "frost", energy = "storm"}
for _, b in ipairs(cfg.bargains) do
	eq(b.reward.kind, PAIRS[b.buff.kind], b.key .. " pairs " .. b.buff.kind)
	if b.buff.kind == "brand" then
		eq(b.reward.family, FAMILY[b.buff.element], b.key .. " pays essences of its element")
		eq(riftCfg.brands[b.key], b.buff.element, b.key .. " is the rift's brand of that element")
	end
	if b.buff.kind == "fester" then
		eq(b.reward.family, "venom", "fester pays venom essences")
	end
	check(B.essenceId(craft, b.reward.family or "flame", 100) ~= nil, b.key .. " family is an O870 essence family")
	-- a stronger grade buffs more and pays more
	for g = 2, 3 do
		local lo, hi = B.values(cfg, b.key, g - 1), B.values(cfg, b.key, g)
		check(hi.buff > lo.buff and hi.reward > lo.reward, b.key .. " grade " .. g .. " buffs and pays more")
	end
	check(not ({unique = true, set = true, fragment = true})[b.reward.kind], b.key .. " pays no chase drop")
	check(type(cfg.barNames[b.key]) == "string", b.key .. " has a bar name")
end
eq(B.essenceId(craft, "flame", 100), 60001, "Faint Flame essence")
eq(B.essenceId(craft, "flame", 1000), 60003, "Vivid Flame essence at 1000")
eq(B.essenceId(craft, "venom", 2000), 60016, "Searing Venom essence")
eq(B.essenceId(craft, "nope", 100), nil, "unknown family")
-- the validator holds the rules
do
	local bad = dofile("data/scripts/chaos/bargain_config.lua")
	bad.bargains[1].reward.kind = "unique"
	check(#B.validate(bad) > 0, "validate refuses a chase reward")
	bad = dofile("data/scripts/chaos/bargain_config.lua")
	bad.bargains[1].buff.values = {40, 25, 15}
	check(#B.validate(bad) > 0, "validate wants grades that grow")
	bad = dofile("data/scripts/chaos/bargain_config.lua")
	bad.checkpoints = {34, 67}
	check(#B.validate(bad) > 0, "validate wants the guardian's call as the last checkpoint")
end

-- ---------------------------------------------------------------- grades and the cap
eq(B.cap(cfg, 1), 3, "cap 3")
eq(B.cap(cfg, 9), 3, "cap 3 at tier 9")
eq(B.cap(cfg, 10), 4, "cap 4 from tier 10")
eq(B.topGrade(cfg, 3), 2, "low tiers offer no grade III")
eq(B.topGrade(cfg, 12), 3, "high tiers offer grade III")
for seed = 1, 200 do
	check(B.gradeFor(cfg, 2, lcg(seed)) <= 2, "tier 2 grade at most II (seed " .. seed .. ")")
end

-- ---------------------------------------------------------------- offers
for seed = 1, 300 do
	local st = B.newState(cfg, 7)
	local list = B.offer(cfg, st, 1000, lcg(seed))
	eq(#list, cfg.offer.count, "three cards (seed " .. seed .. ")")
	local seen, brands = {}, 0
	for _, c in ipairs(list) do
		check(not seen[c.key], "distinct cards (seed " .. seed .. ")")
		seen[c.key] = true
		if B.def(cfg, c.key).group == "brand" then
			brands = brands + 1
		end
	end
	check(brands <= 1, "at most one brand an offer (seed " .. seed .. ")")
end
-- a key with its own frost brand: only the frost bargain of the brands
for seed = 1, 300 do
	local st = B.newState(cfg, 7, {brand = "ice"})
	for _, c in ipairs(B.offer(cfg, st, 0, lcg(seed))) do
		check(c.key ~= "emberbrand" and c.key ~= "stormbrand", "a key's frost brand allows only frost (seed " .. seed .. ")")
	end
end

-- ---------------------------------------------------------------- take, stacking and the cap
local function forceOffer(st, keys, grade, now)
	local list = {}
	for _, k in ipairs(keys) do
		list[#list + 1] = {key = k, grade = grade or 1}
	end
	st.offer = {list = list, expires = (now or 0) + cfg.offer.seconds}
end
do
	local st = B.newState(cfg, 5)
	eq(select(2, B.take(cfg, st, "vigor", 0)), "none", "no offer")
	forceOffer(st, {"vigor", "haste", "warding"}, 2, 100)
	eq(select(2, B.take(cfg, st, "vigor", 100 + cfg.offer.seconds + 1)), "expired", "an offer runs out")
	forceOffer(st, {"vigor", "haste", "warding"}, 2, 100)
	eq(select(2, B.take(cfg, st, "brutality", 101)), "gone", "only an offered card")
	local rec = B.take(cfg, st, "vigor", 101)
	check(rec ~= nil and rec.buff == 25 and rec.reward == 2 and rec.status == "open", "vigor II taken")
	eq(st.offer, nil, "the offer closes on a pick")
	forceOffer(st, {"vigor", "haste"}, 1, 200)
	eq(select(2, B.take(cfg, st, "vigor", 200)), "gone", "a bargain in force is not taken twice")
	forceOffer(st, {"emberbrand"}, 1, 200)
	check(B.take(cfg, st, "emberbrand", 200) ~= nil, "ember taken")
	forceOffer(st, {"frostbrand"}, 1, 200)
	eq(select(2, B.take(cfg, st, "frostbrand", 200)), "gone", "one brand at a time")
	forceOffer(st, {"haste"}, 3, 200)
	check(B.take(cfg, st, "haste", 200) ~= nil, "third bargain")
	eq(#st.taken, 3, "three in force")
	eq(B.offer(cfg, st, 300, lcg(1)), nil, "no offer when the cap is reached")
	forceOffer(st, {"warding"}, 1, 300)
	eq(select(2, B.take(cfg, st, "warding", 300)), "full", "the cap holds")
	-- tier 10: one more
	local st2 = B.newState(cfg, 12)
	for _, k in ipairs({"vigor", "haste", "warding", "gathering"}) do
		forceOffer(st2, {k}, 3, 0)
		check(B.take(cfg, st2, k, 0) ~= nil, "tier 12 takes " .. k)
	end
	forceOffer(st2, {"brutality"}, 3, 0)
	eq(select(2, B.take(cfg, st2, "brutality", 0)), "full", "tier 12 cap 4")
end

-- ---------------------------------------------------------------- the buffs on the run's effects
do
	local fx = {health = 1.2, damage = 1.1, speed = 0, resist = 0, fester = 0}
	local st = B.newState(cfg, 9)
	local function takeApply(key, g)
		forceOffer(st, {key}, g, 0)
		local rec = B.take(cfg, st, key, 0)
		return rec, B.apply(cfg, fx, rec)
	end
	local _, now = takeApply("vigor", 3)
	check(math.abs(fx.health - 1.2 * 1.4) < 1e-9, "vigor III: +40% health for the monsters to come")
	check(math.abs(now.health - 1.4) < 1e-9, "and the living ones now")
	_, now = takeApply("haste", 2)
	eq(fx.speed, 60, "haste II speed")
	eq(now.speed, 60, "haste now")
	takeApply("stormbrand", 1)
	check(fx.brand.element == "energy" and math.abs(fx.brand.share - 0.06) < 1e-9, "storm brand 6%")
	local fx2 = {brand = {element = "energy", share = 0.2}}
	B.apply(cfg, fx2, {key = "stormbrand", buff = 12})
	check(math.abs(fx2.brand.share - 0.32) < 1e-9, "a brand of the key's element adds its share")
	B.apply(cfg, fx2, {key = "brutality", buff = 10})
	check(math.abs(fx2.damage - 1.1) < 1e-9, "brutality on fx.damage")
	B.apply(cfg, fx2, {key = "warding", buff = 15})
	check(math.abs(fx2.resist - 0.15) < 1e-9, "warding on fx.resist")
	B.apply(cfg, fx2, {key = "festering", buff = 20})
	eq(fx2.fester, 20, "festering on fx.fester")
	eq(B.apply(cfg, {}, {key = "gathering", buff = 5}).rares, 5, "gathering turns 5 rare now")
	-- bar lines of the bargains in force
	local names = B.barNames(cfg, st)
	eq(#names, 3, "three bar lines")
	eq(names[1], "Pact Vigor", "bar line of vigor")
end

-- ---------------------------------------------------------------- conditions
do
	local st = B.newState(cfg, 6)
	forceOffer(st, {"brutality"}, 1, 0)
	local brut = B.take(cfg, st, "brutality", 0) -- 4 affixed kills
	forceOffer(st, {"gathering"}, 1, 0)
	local gath = B.take(cfg, st, "gathering", 0)
	eq(B.setRares(gath, {11, 12, 13}), 3, "three turned rare")
	forceOffer(st, {"haste"}, 1, 0)
	local haste = B.take(cfg, st, "haste", 0)
	eq(#B.onKill(st, {tier = "normal", id = 1}), 0, "a normal kill fulfils nothing")
	eq(brut.have, 0, "a normal kill does not count as affixed")
	B.onKill(st, {tier = "magic", id = 2})
	B.onKill(st, {tier = "rare", id = 3})
	eq(brut.have, 2, "affixed kills count")
	eq(gath.have, 0, "a rare that the bargain did not turn does not count")
	B.onKill(st, {tier = "rare", id = 11})
	B.onKill(st, {tier = "rare", id = 12})
	eq(gath.have, 2, "the turned rares count")
	eq(brut.have, 4, "every affixed kill counts, the turned rares too")
	eq(brut.status, "paid", "brutality (experience) is paid at once on its fourth kill")
	eq(#B.onKill(st, {tier = "legendary", id = 4}), 0, "a paid bargain counts no more")
	-- a turned rare that leaves the run without a kill
	local doneR = B.forget(st, 13)
	eq(#doneR, 1, "the last turned rare gone: gathering fulfilled with the kills it had")
	eq(gath.status, "won", "a chest bargain is won, paid with the chest")
	-- checkpoints at 34 / 67 / 100% of the guardian threshold
	local r = B.onProgress(cfg, st, 33, 100)
	eq(#r.reached, 0, "33 of 100: no checkpoint")
	r = B.onProgress(cfg, st, 34, 100)
	eq(r.reached[1], 1, "34 of 100: checkpoint 1")
	eq(haste.status, "won", "haste fulfilled at the next checkpoint")
	eq(r.offer, false, "no offer: the cap of 3 is reached")
	r = B.onProgress(cfg, st, 100, 100)
	eq(#r.reached, 2, "two checkpoints at once")
	eq(st.cp, 3, "the guardian's call is the last")
	-- a gathering bargain where no monster could be turned counts rare kills
	local st2 = B.newState(cfg, 6)
	forceOffer(st2, {"gathering"}, 1, 0)
	local g2 = B.take(cfg, st2, "gathering", 0)
	B.setRares(g2, {})
	eq(g2.need, 3, "no monster turned: three rare kills")
	B.onKill(st2, {tier = "magic"})
	B.onKill(st2, {tier = "rare"})
	B.onKill(st2, {tier = "rare"})
	eq(#B.onKill(st2, {tier = "legendary"}), 1, "three rare kills fulfil it")
	-- an offer is due at a new checkpoint while room is left
	local st3 = B.newState(cfg, 6)
	eq(B.onProgress(cfg, st3, 40, 100).offer, true, "checkpoint 1 brings an offer")
	eq(B.onProgress(cfg, st3, 100, 100).offer, false, "the guardian's call brings none")
end

-- ---------------------------------------------------------------- the guardian, failure, the chest
do
	local st = B.newState(cfg, 8)
	forceOffer(st, {"vigor"}, 3, 0)
	local vigor = B.take(cfg, st, "vigor", 0)
	forceOffer(st, {"warding"}, 2, 0)
	B.take(cfg, st, "warding", 0)
	forceOffer(st, {"emberbrand"}, 1, 0)
	local ember = B.take(cfg, st, "emberbrand", 0)
	-- failure: everything open is lost
	local stF = B.newState(cfg, 8)
	forceOffer(stF, {"haste"}, 1, 0)
	local h = B.take(cfg, stF, "haste", 0)
	B.onProgress(cfg, stF, 50, 100)
	eq(h.status, "won", "haste won at the checkpoint")
	local lost = B.onEnd(stF, false)
	eq(#lost, 1, "a failed run loses the won chest bargain")
	eq(h.status, "lost", "lost")
	local r = B.chest(cfg, stF, {gold = 1000, rolls = 2, chaos = 1, rarityMult = 1}, 0)
	eq(r.gold, 1000, "a lost bargain adds no gold")
	-- the guardian
	local won = B.onGuardian(st)
	eq(#won, 2, "the guardian fulfils vigor and warding")
	eq(vigor.status, "won", "vigor waits for the chest")
	eq(ember.status, "open", "ember (affixed kills) is still open")
	lost = B.onEnd(st, true)
	eq(#lost, 1, "a sealed run loses only the open ones")
	eq(ember.status, "lost", "ember lost")
	eq(vigor.status, "paid", "vigor paid with the chest")
	-- every finisher's chest gets the bargains (read only)
	for i = 1, 3 do
		local c = B.chest(cfg, st, {gold = 1000, rolls = 2, chaos = 1, rarityMult = 1.1}, 10)
		eq(c.rolls, 5, "finisher " .. i .. ": vigor III adds 3 rolls")
		eq(c.chaos, 3, "finisher " .. i .. ": warding II adds 2 Orbs of Upheaval")
		eq(c.gold, 1000, "finisher " .. i .. ": no gold bargain, no gold")
	end
	-- gold and rarity up to the cap
	local st2 = B.newState(cfg, 8)
	forceOffer(st2, {"haste"}, 3, 0)
	B.take(cfg, st2, "haste", 0)
	forceOffer(st2, {"gathering"}, 3, 0)
	local g = B.take(cfg, st2, "gathering", 0)
	B.setRares(g, {1})
	B.onKill(st2, {tier = "rare", id = 1})
	B.onProgress(cfg, st2, 40, 100)
	B.onEnd(st2, true)
	local c = B.chest(cfg, st2, {gold = 1000, rolls = 2, chaos = 1, rarityMult = 1}, 0)
	eq(c.gold, 1400, "haste III: +40% chest gold")
	check(math.abs(c.rarityMult - 1.4) < 1e-9, "gathering III: +40% rarity")
	c = B.chest(cfg, st2, {gold = 1000, rolls = 2, chaos = 1, rarityMult = 1.6}, 60)
	check(math.abs(c.rarityMult - 1.75) < 1e-9, "rarity stops at the rift's cap of 75 (60 + 15)")
	c = B.chest(cfg, st2, {gold = 1000, rarityMult = 1.8}, 80)
	check(math.abs(c.rarityMult - 1.8) < 1e-9, "no rarity above the cap")
end

-- ---------------------------------------------------------------- party share
do
	eq(B.memberCount(3, 1, first), 3, "solo: the count")
	local total = 0
	local rnd = lcg(7)
	for _ = 1, 4000 do
		total = total + B.memberCount(2, 1.25, rnd)
	end
	check(math.abs(total / 4000 - 2.5) < 0.05, "x1.25: 2.5 a member on average (" .. total / 4000 .. ")")
	dofile("data/scripts/chaos/rift_core.lua")
	local mult = ChaosRiftCore.party(riftCfg, 5).reward
	check(mult > 1 and mult <= 1.5, "the per-member rewards follow the rift's own party bonus (" .. mult .. ")")
end

-- ---------------------------------------------------------------- no gold loop, the faucet bound
do
	-- the only gold is a share of the chest: no bargain pays gold per kill or per item; no essence sells to an NPC
	for _, b in ipairs(cfg.bargains) do
		if b.reward.kind == "gold" then
			eq(B.REWARD_WHERE[b.reward.kind], "chest", b.key .. " gold rides the chest")
		end
	end
	local sell = dofile("data/scripts/chaos/sell_prices.lua")
	for id = craft.firstEssence, craft.firstEssence + 23 do
		check(sell[id] == nil, "essence " .. id .. " has no NPC sell price")
	end
	ChaosGoldFaucetsLib = true
	local GF = dofile("tools/gold_faucets_model.lua")
	ChaosGoldFaucetsLib = nil
	local BCf = dofile("data/scripts/chaos/gold_faucets_balance_config.lua")
	local rows = 0
	for _, row in ipairs(GF.build()) do
		if row.name:find("richest gold bargain", 1, true) then
			rows = rows + 1
			check(row.ratio <= BCf.limit + 1e-9, row.name .. " within the faucet limit (" .. row.ratio .. ")")
		end
	end
	check(rows >= 30, "the bargains are rows of the faucet model (" .. rows .. ")")
	eq(B.chestGoldMax(cfg), 40, "the richest gold bargain")
end

-- ---------------------------------------------------------------- the worst stack (tools/bargain_model.py reads it)
do
	local low = B.worstStack(cfg, 3)
	eq(low.cap, 3, "tier 3 holds three")
	eq(low.grade, 2, "tier 3 tops at grade II")
	local high = B.worstStack(cfg, 15)
	eq(high.cap, 4, "tier 15 holds four")
	check(high.damage > low.damage, "the high tiers stack harder")
	local brands = 0
	for _, k in ipairs(high.picks) do
		if B.def(cfg, k).group == "brand" then
			brands = brands + 1
		end
	end
	eq(brands, 1, "the worst stack holds one brand")
	check(high.damage < 1.6, "the worst stack stays under +60% damage (" .. high.damage .. ")")
end

-- ---------------------------------------------------------------- client keys
do
	local f = io.open("../client/overlay/modules/game_bargain/bargainlogic.lua")
	check(f ~= nil, "client logic file")
	if f then
		local text = f:read("*a")
		f:close()
		for _, b in ipairs(cfg.bargains) do
			check(text:find(b.key .. " = ", 1, true) ~= nil, "client names the bargain " .. b.key)
		end
		check(text:find("OPCODE = 139", 1, true) ~= nil, "client opcode 139")
	end
	local s = io.open("../client/overlay/modules/game_monsterbar/monsterbarstyle.lua"):read("*a")
	for _, name in pairs(cfg.barNames) do
		local key = name:lower():gsub("[^%a]", "")
		check(s:find(key .. " ", 1, true) ~= nil or s:find(key .. "=", 1, true) ~= nil, "monster bar chip " .. key)
	end
end

-- ---------------------------------------------------------------- bargain.lua on a mocked engine
do
	local sent, msgs = {}, {}
	local monsters = {}
	local function newMonster(id, maxh, tier)
		local m = {id = id, maxh = maxh, hp = maxh, speed = 0, tier = tier or "normal"}
		function m:getId() return self.id end
		function m:getHealth() return self.hp end
		function m:getMaxHealth() return self.maxh end
		function m:setMaxHealth(v) self.maxh = v end
		-- this engine's Creature:addHealth(damage type, amount): a lone number heals and hurts nothing (O682)
		function m:addHealth(kind, v)
			if type(kind) == "string" and type(v) == "number" then
				self.hp = math.max(0, math.min(self.maxh, self.hp + v))
			end
		end
		function m:changeSpeed(v) self.speed = self.speed + v end
		monsters[id] = m
		return m
	end
	local function newPlayer(id, name)
		local p = {id = id, name = name, level = 520, xp = 0, items = {}}
		function p:getId() return self.id end
		function p:getName() return self.name end
		function p:getLevel() return self.level end
		function p:sendTextMessage(_, text) msgs[#msgs + 1] = text end
		function p:sendCancelMessage(text) msgs[#msgs + 1] = text end
		function p:sendExtendedOpcode(op, buf) sent[#sent + 1] = {pid = self.id, op = op, buf = buf} end
		function p:addExperience(v) self.xp = self.xp + v end
		function p:getInbox() return nil end
		return p
	end
	local players = {[1] = newPlayer(1, "Ana"), [2] = newPlayer(2, "Bru")}
	Player = function(id) return players[id] end
	Monster = function(id) return monsters[id] end
	ItemType = function(id) return {getId = function() return id end} end
	local events = {}
	local function event(name)
		local e = {name = name}
		function e:type() end
		function e:register() events[name] = self end
		function e:interval() end
		return e
	end
	CreatureEvent, GlobalEvent = event, event
	json = json or {encode = function(t)
		local function enc(v)
			if type(v) == "table" then
				local parts = {}
				for k, x in pairs(v) do
					parts[#parts + 1] = tostring(k) .. ":" .. enc(x)
				end
				return "{" .. table.concat(parts, ",") .. "}"
			end
			return tostring(v)
		end
		return enc(t)
	end, decode = function() return nil end}
	Chaos.t = Chaos.t or function(_, text, ...) if select("#", ...) > 0 then return string.format(text, ...) end return text end
	local given = {}
	Chaos.giveItem = function(p, id, cnt) given[#given + 1] = {pid = p.id, id = id, count = cnt}; return cnt end
	ChaosTierOf = function(m) return m.tier end
	ChaosApplyTier = function(m, tier) m.tier = tier; m.maxh = math.floor(m.maxh * 1.5); m.hp = m.maxh end
	dofile("data/scripts/chaos/rift_core.lua")
	ChaosRiftConfig = riftCfg
	ChaosCraftLayerConfig = craft
	dofile("data/scripts/chaos/bargain.lua")
	ChaosBargainConfig.enabled = true -- the file ships off; the mocked engine runs it on
	local X = ChaosBargain
	check(events.ChaosBargainExtended ~= nil and events.ChaosBargainLogin ~= nil, "events registered")

	for id = 101, 110 do
		newMonster(id, 1000)
	end
	local run = {key = {tier = 6, mods = {}}, fx = {health = 1, damage = 1, speed = 0, resist = 0, fester = 0},
		players = {[1] = {guid = 11, name = "Ana"}, [2] = {guid = 12, name = "Bru"}}, size = 2, killed = 0, bossAt = 30,
		total = 40, state = "running", startTime = 0, deadline = os.time() + 600, limit = 600, aliveIds = {}, bossIds = {}}
	for id = 101, 110 do
		run.aliveIds[id] = true
	end
	ChaosRift = {runs = {[1] = run}, runOf = {[1] = run, [2] = run}, monsterRun = {}, husk = {[110] = true}}
	for id = 101, 110 do
		ChaosRift.monsterRun[id] = run
	end
	X.start(run)
	check(run.bargain ~= nil and run.bargain.offer ~= nil, "start offers")
	local offers = 0
	for _, s in ipairs(sent) do
		if s.op == 139 and s.buf:find("offer", 1, true) then
			offers = offers + 1
		end
	end
	eq(offers, 2, "both members get the offer")
	-- a pick of vigor II
	run.bargain.offer.list = {{key = "vigor", grade = 2}, {key = "gathering", grade = 2}, {key = "brutality", grade = 1}}
	monsters[102].hp = 400
	check(X.pick(players[2], "vigor"), "Bru picks vigor")
	eq(monsters[101].maxh, 1250, "a living monster gets +25% health at once")
	eq(monsters[101].hp, 1250, "its share of health kept")
	eq(monsters[102].hp, 500, "a hurt monster keeps its share too (healed through Chaos.heal, O682)")
	check(math.abs(run.fx.health - 1.25) < 1e-9, "and the monsters to come")
	eq(#X.barNames(monsters[101]), 1, "the bar line on every monster of the run")
	check(not X.pick(players[1], "gathering"), "the offer closed with the first pick")
	-- gathering at the next offer turns living normal monsters rare (never a husk)
	run.bargain.offer = {list = {{key = "gathering", grade = 1}}, expires = os.time() + 30}
	check(X.pick(players[1], "gathering"), "Ana picks gathering")
	local rares = 0
	for id = 101, 110 do
		if monsters[id].tier == "rare" then
			rares = rares + 1
		end
	end
	eq(rares, 3, "three monsters turned rare")
	eq(monsters[110].tier, "normal", "a husk is never turned")
	-- brutality: 4 affixed kills pay experience to both members
	run.bargain.offer = {list = {{key = "brutality", grade = 1}}, expires = os.time() + 30}
	check(X.pick(players[1], "brutality"), "Ana picks brutality")
	local turned = {}
	for id = 101, 109 do
		if monsters[id].tier == "rare" then
			turned[#turned + 1] = id
		end
	end
	for i, id in ipairs(turned) do
		run.killed = run.killed + 1
		run.aliveIds[id] = nil
		X.kill(run, id, "rare")
	end
	run.killed = run.killed + 1
	X.kill(run, 999, "magic")
	check(players[1].xp > 0 and players[2].xp > 0, "brutality paid experience to both members")
	eq(run.bargain.taken[2].status, "won", "gathering won with its rares slain")
	-- the guardian, then the seal: vigor's rolls in each chest
	X.guardian(run)
	X.finish(run, true)
	local r = X.chest(run, {gold = 5000, rolls = 3, chaos = 1, rarityMult = 1})
	eq(r.rolls, 5, "vigor II: +2 rolls in the chest")
	check(r.rarityMult > 1, "gathering's rarity in the chest")
	local r2 = X.chest(run, {gold = 5000, rolls = 3, chaos = 1, rarityMult = 1})
	eq(r2.rolls, 5, "the second finisher's chest too")
	-- after the end: no bar lines, a pick does nothing
	eq(#X.barNames(monsters[101]), 0, "no bar lines after the end")
	run.state = "success"
	check(not X.pick(players[1], "haste"), "no pick after the end")
	-- a disabled config starts nothing
	cfg.enabled = false
	ChaosBargainConfig.enabled = false
	local run2 = {key = {tier = 3, mods = {}}, fx = {}, players = {}}
	X.start(run2)
	eq(run2.bargain, nil, "off: no state")
	ChaosBargainConfig.enabled = true
	-- an Omen arena gets none
	local run3 = {key = {tier = 3, mods = {}}, omen = "storm", fx = {}, players = {}}
	X.start(run3)
	eq(run3.bargain, nil, "no bargains in an Omen arena")
end

print(string.format("bargain_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
