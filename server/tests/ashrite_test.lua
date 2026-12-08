-- Run from the server/ folder: luajit tests/ashrite_test.lua (or lua5.3; CI runs both)
-- Ashen Rite (O920, ashrite_core.lua, ashrite_config.lua, ashrite.lua): the config, the opcode, storages and action id of
-- chaos_constants.lua, the switch and the season hook, the spawn roll, the circle (ring tiles, glyphs, the site rule), the
-- monster pool from the hunt, the party, the rings (curve, party scaling, tiers, speed, spawns a tick), the rite's states
-- (start, kills, choice, stoke, claim, the Ashborn, failure, the clocks), the bursts (gold, essences, orbs, the seal, the
-- party share), Vesk's stock, prices and buys, the payloads, the pt-BR texts, the client's keys; then ashrite.lua on a
-- mocked engine: a kill leaves the circle, the brazier starts Ring 1, monsters rise on the ring, a cleared ring bursts in
-- a loot bag and offers the choice, a stoke, the Ashborn, the seal, Vesk and a buy; a death fails a rite.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/ashrite_config.lua")
dofile("data/scripts/chaos/ashrite_core.lua")
local R = ChaosAshRiteCore
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
local CRAFT = dofile("data/lib/chaos_craftlayer_config.lua")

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
local function low(a) return a end
local function high(_, b) return b end

-- ---------------------------------------------------------------- config and constants
local problems = R.validate(cfg)
eq(#problems, 0, "config problems (" .. table.concat(problems, "; ") .. ")")
eq(cfg.enabled, false, "ships off (live unaffected until the owner turns it on)")
eq(ChaosOpcodes.ashRite, 132, "opcode in chaos_constants.lua")
eq(cfg.opcode, ChaosOpcodes.ashRite, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "ashRite" then
		check(op ~= 132, "opcode 132 also used by " .. name)
	end
end
-- the reference server's opcodes and the base client's ExtendedIds (server/README.md "Opcode collision check")
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 132, "132 is a reserved opcode " .. op)
end
eq(Chaos.storage.ashRite, cfg.storage.base, "storage block")
eq(cfg.storage.base, 7103240, "storage base")
eq(cfg.storage.last, 7103249, "storage last")
for name, v in pairs(Chaos.storage) do
	if name ~= "ashRite" and type(v) == "number" then
		check(v < 7103240 or v > 7103249, "storage block 7103240-7103249 also used by " .. name)
	end
end
local readme = io.open("README.md"):read("*a")
check(readme:find("| 7103240 - 7103249 | Ashen Rite", 1, true) ~= nil, "README storage row")
check(readme:find("Ashen Rite (O920)", 1, true) ~= nil, "README section")
check(readme:find("47953", 1, true) ~= nil, "README names the action id")
-- no other client module and no other Chaos script names opcode 132 (only game_ashrite and this system)
local function slurp(path)
	local f = io.open(path)
	if not f then return nil end
	local t = f:read("*a")
	f:close()
	return t
end
local logic = slurp("../client/overlay/modules/game_ashrite/ashritelogic.lua")
check(logic ~= nil, "client logic file")
if logic then
	check(logic:find("OPCODE = 132", 1, true) ~= nil, "client opcode 132")
	for _, o in ipairs(cfg.pedlar.offers) do
		check(logic:find(o.key .. " = ", 1, true) ~= nil, "client names the offer " .. o.key)
	end
end
-- a broken config is refused
local bad = R.validate({opcode = 1, storage = {base = 1, last = 3}, spawn = {}, rings = {{kills = 1}}})
check(#bad > 3, "a broken config is refused")
-- a ring easier than the one before is refused
local loose = dofile("data/scripts/chaos/ashrite_config.lua")
loose.rings[3].seconds = loose.rings[2].seconds + 10
check(#R.validate(loose) > 0, "a ring with a longer clock than the one before is refused")
loose = dofile("data/scripts/chaos/ashrite_config.lua")
loose.pedlar.offers[1].kind = "unique"
check(#R.validate(loose) > 0, "a chase drop for sale is refused")

-- ---------------------------------------------------------------- the switch, the season hook, the spawn roll
local on = dofile("data/scripts/chaos/ashrite_config.lua")
on.enabled = true
local k = {level = 300, monsterHealth = 1000, now = 10000, last = -1, alive = 0}
eq(R.rollSpawn(cfg, k, low), false, "off: no circle")
eq(R.rollSpawn(on, k, low), true, "on: a roll of 1 leaves a circle")
eq(R.rollSpawn(on, k, high), false, "a roll above 1: nothing")
for _, f in ipairs({"summon", "boss", "instance", "riteMonster"}) do
	local kk = {level = 300, monsterHealth = 1000, now = 10000, last = -1}
	kk[f] = true
	eq(R.rollSpawn(on, kk, low), false, "no circle from a " .. f)
end
eq(R.rollSpawn(on, {level = 49, monsterHealth = 1000, now = 1}, low), false, "under the minimum level")
eq(R.rollSpawn(on, {level = 300, monsterHealth = 10, now = 1}, low), false, "a critter")
eq(R.rollSpawn(on, {level = 300, monsterHealth = 1000, now = 10000, last = 9000}, low), false, "the cooldown")
eq(R.rollSpawn(on, {level = 300, monsterHealth = 1000, now = 10000, last = 8000}, low), true, "after the cooldown")
eq(R.rollSpawn(on, {level = 300, monsterHealth = 1000, now = 1, alive = cfg.spawn.maxAlive}, low), false, "server cap")
local seen
R.rollSpawn(on, {level = 300, monsterHealth = 1000, now = 1, oneIn = 77}, function(a, b) seen = b; return 2 end)
eq(seen, 77, "the roll uses the one-in it is given")
eq(R.oneInFor(cfg, {id = 3, mechanic = "ashrite"}, 3), cfg.season.oneIn, "a season of the rite: its characters roll more often")
eq(R.oneInFor(cfg, {id = 3, mechanic = "ashrite"}, 0), cfg.spawn.oneIn, "the standard realm keeps the plain chance")
eq(R.oneInFor(cfg, {id = 3, mechanic = "altar"}, 3), cfg.spawn.oneIn, "another season mechanic: plain")
eq(R.oneInFor(cfg, nil, 3), cfg.spawn.oneIn, "no season: plain")
local seasonCfg = dofile("data/scripts/chaos/season_config.lua")
check(type(seasonCfg) == "table", "season_config.lua loads")

-- ---------------------------------------------------------------- the circle
local c0 = {x = 100, y = 100, z = 7}
local ring = R.ringTiles(c0, 4)
check(#ring >= 20 and #ring <= 32, "ring of radius 4 has 20-32 tiles: " .. #ring)
local dup = {}
for _, t in ipairs(ring) do
	local d = math.sqrt((t.x - 100) ^ 2 + (t.y - 100) ^ 2)
	check(d >= 3.5 and d < 4.5, "ring tile at radius 4")
	local kk = t.x .. ":" .. t.y
	check(not dup[kk], "ring tile once")
	dup[kk] = true
end
eq(ring[1].x, 100, "the ring starts due north (x)")
eq(ring[1].y, 96, "the ring starts due north (y)")
check(dup["104:100"] and dup["96:100"] and dup["100:104"], "the ring is symmetric")
local g = R.glyphTiles(c0, 4, cfg.effects.glyphs)
eq(#g, cfg.effects.glyphs, "glyph points")
local gt = R.guardianTile(c0, 4)
eq(gt.y, 96, "the guardian's seal is north")
eq(R.siteOk(cfg, true, #ring, #ring), true, "an open field takes a circle")
eq(R.siteOk(cfg, true, math.floor(#ring * 0.5), #ring), false, "half walls: no circle")
eq(R.siteOk(cfg, false, #ring, #ring), false, "a blocked centre: no circle")
local cands = R.centreCandidates(cfg, c0)
eq(#cands, (2 * cfg.spawn.searchRadius + 1) ^ 2, "candidate centres")
eq(cands[1].x, 100, "the kill's tile first")

-- ---------------------------------------------------------------- the pool
local rows = {
	{name = "Ash Ghoul", level = 300}, {name = "Cinder Hound", level = 320}, {name = "Rat", level = 4},
	{name = "Deep Wyrm", level = 900}, {name = "Pyre Imp", level = 280}, {name = "Bone Hulk", level = 340}
}
local pool = R.buildPool(cfg, {"Cinder Hound", "Rat", "Ash Ghoul", "Ash Ghoul", "Mystery Beast"}, rows, 300)
eq(#pool, 3, "seen names in band, once each, an unknown one kept")
check(pool[1] == "Ash Ghoul" and pool[2] == "Cinder Hound" and pool[3] == "Mystery Beast", "sorted: " .. table.concat(pool, ","))
pool = R.buildPool(cfg, {"Rat"}, rows, 300)
eq(#pool, 4, "none seen in band: the bounty pool's band")
check(pool[1] == "Ash Ghoul", "fallback sorted")
eq(R.bossName({"Ash Ghoul", "Bone Hulk", "Pyre Imp"}, rows), "Bone Hulk", "the Ashborn is the strongest kind")
eq(R.bossName({"Mystery"}, rows), "Mystery", "an unknown pool: its first name")

-- ---------------------------------------------------------------- the party
local members = R.partyMembers(cfg, 1, {{id = 2, dist = 3, sameSide = true}, {id = 3, dist = 30, sameSide = true},
	{id = 4, dist = 2, sameSide = false}, {id = 5, dist = 1, sameSide = true}})
eq(#members, 3, "starter, near members of the same side")
eq(members[1], 1, "starter first")
eq(members[2], 5, "nearest next")
local many = {}
for i = 2, 10 do many[#many + 1] = {id = i, dist = i, sameSide = true} end
eq(#R.partyMembers(cfg, 1, many), cfg.party.maxMembers, "at most maxMembers")

-- ---------------------------------------------------------------- the rings
local prev
for d = 1, #cfg.rings do
	local r = R.ring(cfg, d, 1)
	eq(r.kills, cfg.rings[d].kills, "solo kills ring " .. d)
	if prev then
		check(r.seconds < prev.seconds, "the clock shrinks at ring " .. d)
		check(r.alive > prev.alive and r.speed > prev.speed, "more and faster monsters at ring " .. d)
		check(cfg.rings[d].magic + cfg.rings[d].rare > cfg.rings[d - 1].magic + cfg.rings[d - 1].rare, "more affixed monsters at ring " .. d)
		check(cfg.rings[d].gold / cfg.rings[d].seconds > cfg.rings[d - 1].gold / cfg.rings[d - 1].seconds, "pay per second grows at ring " .. d)
	end
	prev = r
end
local r5 = R.ring(cfg, 1, 5)
eq(r5.kills, math.ceil(cfg.rings[1].kills * 3), "a party of 5: +50% kills a member")
eq(r5.alive, math.min(cfg.party.aliveMax, cfg.rings[1].alive + 8), "a party of 5: more on the field")
check(R.ring(cfg, #cfg.rings + 1, 1) == nil, "no ring past the last")
-- tiers: the shares of 10000 rolls follow the config
local tally = {normal = 0, magic = 0, rare = 0}
local rr = lcg(7)
for _ = 1, 20000 do
	local t = R.rollTier(cfg, 5, rr)
	tally[t] = tally[t] + 1
end
check(math.abs(tally.magic / 20000 * 100 - cfg.rings[5].magic) < 1.5, "magic share ring 5: " .. tally.magic)
check(math.abs(tally.rare / 20000 * 100 - cfg.rings[5].rare) < 1.0, "rare share ring 5: " .. tally.rare)
eq(R.rollTier(cfg, 1, low), "rare", "the lowest roll is rare")
eq(R.rollTier(cfg, 1, high), "normal", "the highest roll is normal")
eq(R.speedGain(cfg, 5, 200), 80, "ring 5: +40% of a base speed of 200")
eq(R.speedGain(cfg, 1, 200), 0, "ring 1: no speed")
eq(R.bossHealth(cfg, 100000), 150000, "the Ashborn x1.5 over its Legendary health")

-- ---------------------------------------------------------------- the rite
local rite = R.newRite(cfg, {id = 1, owner = 42, ownerId = 500, level = 300, center = c0, pool = {"Ash Ghoul"}, now = 1000})
eq(rite.state, "idle", "a new circle waits")
eq(R.tick(rite, 1000 + cfg.spawn.ttlSeconds), nil, "still waiting at the end of its time")
eq(R.tick(rite, 1001 + cfg.spawn.ttlSeconds), "fade", "a circle nobody starts fades")
check(R.mayUse(rite, 42, false, false), "the starter may use it")
check(R.mayUse(rite, 77, true, false), "a party member may use it")
check(not R.mayUse(rite, 77, false, false), "a stranger may not")
check(not R.mayUse(rite, 42, false, true), "a tester may not touch a player's rite")
eq(R.wantSpawns(cfg, rite, 0), 0, "nothing rises while idle")
local r1 = R.start(cfg, rite, 1010, {500})
check(r1 ~= nil and rite.state == "wave" and rite.ring == 1, "the brazier starts Ring 1")
check(R.start(cfg, rite, 1011) == nil, "a running rite does not start again")
eq(R.wantSpawns(cfg, rite, 0), cfg.spawnPerTick, "at most perTick at once")
eq(R.wantSpawns(cfg, rite, cfg.rings[1].alive), 0, "the field is full")
eq(R.wantSpawns(cfg, rite, cfg.rings[1].alive - 1), 1, "topped up")
rite.kills = rite.need - 2
eq(R.wantSpawns(cfg, rite, 2), 0, "never more than the ring still needs")
rite.kills = 0
for i = 1, cfg.rings[1].kills - 1 do
	eq(R.onKill(cfg, rite, 1020), "count", "kill " .. i .. " counts")
end
eq(R.onKill(cfg, rite, 1020), "ring", "the last kill clears Ring 1")
eq(rite.state, "choice", "then the choice")
eq(rite.cleared, 1, "one ring cleared")
eq(R.onKill(cfg, rite, 1021), nil, "a kill during the choice counts nothing")
eq(R.tick(rite, 1020 + cfg.choice.seconds + 1), "claim", "no pick: the rite seals itself")
local ch = R.choicePayload(cfg, rite, 1020, HUNT)
eq(ch.d, 1, "choice: the ring cleared")
eq(ch.nx.d, 2, "choice: the next ring")
eq(ch.nx.k, cfg.rings[2].kills, "choice: its kills")
eq(ch.nx.sp, cfg.rings[2].speed, "choice: its speed")
eq(ch.nx.g, R.gold(cfg, cfg.rings[2].gold, 300, HUNT, 1), "choice: its gold")
eq(ch.seal, R.gold(cfg, cfg.seal.goldPerRing, 300, HUNT, 1), "choice: the seal now")
eq(ch.nx.boss, false, "choice: no Ashborn yet")
local r2 = R.deepen(cfg, rite, 1025)
check(r2 ~= nil and rite.ring == 2 and rite.state == "wave" and rite.kills == 0, "stoke: Ring 2")
eq(R.tick(rite, 1025 + cfg.rings[2].seconds + 1), "fail", "the clock of a ring runs out: fail")
-- through the rings to the Ashborn
for d = 2, #cfg.rings do
	for _ = 1, rite.need - 1 do R.onKill(cfg, rite, 1030) end
	local res = R.onKill(cfg, rite, 1030)
	if d < #cfg.rings then
		eq(res, "ring", "ring " .. d .. " cleared")
		if d == #cfg.rings - 1 then
			eq(R.choicePayload(cfg, rite, 1030, HUNT).nx.boss, true, "the next ring is the last: the Ashborn comes after it")
		end
		R.deepen(cfg, rite, 1030)
	else
		eq(res, "last", "the last ring cleared: the Ashborn")
	end
end
eq(rite.state, "boss", "the Ashborn lives")
eq(rite.endsAt, 1030 + cfg.boss.seconds, "the Ashborn's clock")
check(R.deepen(cfg, rite, 1031) == nil, "no stoke past the last ring")
check(not R.claim(rite), "no claim while the Ashborn lives")
eq(R.onKill(cfg, rite, 1031), nil, "a plain kill does not count at the Ashborn")
eq(R.onKill(cfg, rite, 1032, true), "sealed", "the Ashborn slain: sealed")
eq(rite.why, "boss", "sealed by the Ashborn")
check(not R.fail(rite, "timer"), "a sealed rite cannot fail")
-- a claim at a choice
local rc = R.newRite(cfg, {id = 2, owner = 1, ownerId = 1, level = 100, center = c0, now = 0})
R.start(cfg, rc, 1, {1})
for _ = 1, rc.need do R.onKill(cfg, rc, 2) end
check(R.claim(rc) and rc.state == "sealed" and rc.why == "claim", "claim at a choice")
-- a failure keeps the rings paid, loses the seal
local rf = R.newRite(cfg, {id = 3, owner = 1, ownerId = 1, level = 100, center = c0, now = 0})
R.start(cfg, rf, 1, {1})
for _ = 1, rf.need do R.onKill(cfg, rf, 2) end
R.tally(rf, {gold = 500, essences = {}, orbs = {"chaos"}})
R.deepen(cfg, rf, 3)
check(R.fail(rf, "death"), "a death fails the rite")
local sum = R.summaryPayload(rf)
eq(sum.ok, false, "failed: not sealed")
eq(sum.d, 1, "failed: the ring cleared before stays counted")
eq(sum.g, 500, "failed: the burst paid stays")
eq(sum.why, "death", "failed by a death")
eq(R.tick(rf, 99999), nil, "a failed rite has no clock")
eq(R.start(cfg, R.newRite(cfg, {id = 4, owner = 1, ownerId = 1, center = c0, now = 0}), cfg.spawn.ttlSeconds + 1), nil,
	"a faded circle does not start")

-- ---------------------------------------------------------------- the bursts
local b1 = R.burst(cfg, 1, 300, HUNT, 1, CRAFT, low)
eq(b1.gold, math.floor(R.curve(HUNT, 300) * cfg.rings[1].gold / 60), "ring 1 gold: minutes of the curve")
eq(#b1.essences, 0, "ring 1: no essence")
eq(#b1.orbs, cfg.rings[1].orbs, "ring 1 orbs")
local b5 = R.burst(cfg, 5, 300, HUNT, 1, CRAFT, low)
eq(#b5.essences, cfg.rings[5].essences, "ring 5 essences at level 300")
eq(b5.essences[1], CRAFT.firstEssence, "the first family, Faint at level 300")
local b5hi = R.burst(cfg, 5, 1000, HUNT, 1, CRAFT, low)
eq(b5hi.essences[1], R.essenceId(CRAFT, 1, 3), "Vivid at level 1000")
local b5low = R.burst(cfg, 5, 60, HUNT, 1, CRAFT, low)
eq(#b5low.essences, 0, "under the first essence band: no essence")
eq(#b5low.orbs, cfg.rings[5].orbs + cfg.rings[5].essences, "they turn into orbs")
local bb = R.burst(cfg, "boss", 300, HUNT, 1, CRAFT, low)
eq(bb.gold, 0, "the Ashborn's burst pays no gold of its own")
eq(bb.fate, true, "a low roll: the Orb of Fate")
eq(R.burst(cfg, "boss", 300, HUNT, 1, CRAFT, high).fate, false, "a high roll: no Orb of Fate")
local bs = R.burst(cfg, "seal", 300, HUNT, 1, CRAFT, low, 3)
eq(bs.gold, math.floor(R.curve(HUNT, 300) * cfg.seal.goldPerRing * 3 / 60), "the seal: per ring cleared")
eq(#bs.orbs + #bs.essences, 0, "the seal pays gold only")
-- the party: more gold in all, less a member than solo
local solo = R.gold(cfg, 2, 500, HUNT, 1)
local five = R.gold(cfg, 2, 500, HUNT, 5)
check(five > solo and five / 5 < solo, "a party of 5: " .. five .. " in all, under solo " .. solo .. " each")
local coinsum = 0
for _, cn in ipairs(R.coins(1234567)) do
	coinsum = coinsum + cn.count * (cn.id == 2160 and 10000 or cn.id == 2152 and 100 or 1)
	check(cn.count <= 100, "a stack of at most 100")
end
eq(coinsum, 1234567, "coins add up")
local tr = R.newRite(cfg, {id = 9, owner = 1, ownerId = 1, center = c0, now = 0})
R.tally(tr, b5)
R.tally(tr, bb)
eq(tr.bursts, 2, "tally bursts")
eq(tr.orbs, #b5.orbs + #bb.orbs + 1, "tally orbs (the Orb of Fate counts)")
eq(tr.essences, #b5.essences + #bb.essences, "tally essences")

-- ---------------------------------------------------------------- Vesk the Ash Tinker
local up = nil
for _, o in ipairs(cfg.pedlar.offers) do if o.key == "upheaval" then up = o end end
eq(R.price(cfg, up, 500, HUNT), math.ceil(R.curve(HUNT, 500) * up.minutes / 60 / 100) * 100, "price: minutes of the curve, rounded up")
eq(R.price(cfg, up, 1, {{1, 10}}), cfg.pedlar.minPrice, "price: at least minPrice")
check(R.price(cfg, up, 1000, HUNT) > R.price(cfg, up, 300, HUNT), "the price follows the curve")
local lowOffers = R.offersFor(cfg, 60)
for _, o in ipairs(lowOffers) do
	check((o.minLevel or 0) <= 60, "level 60 sees no offer above it: " .. o.key)
end
local stock = R.pedlarStock(cfg, 500, HUNT, lcg(3))
eq(#stock, cfg.pedlar.stock, "stock size")
local keys = {}
for _, row in ipairs(stock) do
	check(not keys[row.key], "an offer once in the stock")
	keys[row.key] = true
	check(row.price > 0, "priced")
end
local row, why = R.buyCheck(stock, stock[1].key, {}, stock[1].price, 10, 20, 2, 8)
check(row ~= nil, "a buy with the gold, in time, near")
row, why = R.buyCheck(stock, stock[1].key, {}, stock[1].price - 1, 10, 20, 2, 8)
eq(why, "gold", "short of gold")
row, why = R.buyCheck(stock, stock[1].key, {[stock[1].key] = true}, 1e9, 10, 20, 2, 8)
eq(why, "sold", "once per buyer")
row, why = R.buyCheck(stock, "nothing", {}, 1e9, 10, 20, 2, 8)
eq(why, "unknown", "not in the stock")
row, why = R.buyCheck(stock, stock[1].key, {}, 1e9, 21, 20, 2, 8)
eq(why, "gone", "Vesk left")
row, why = R.buyCheck(stock, stock[1].key, {}, 1e9, 10, 20, 9, 8)
eq(why, "far", "too far from Vesk")
local pp = R.pedlarPayload(cfg, stock, {[stock[2].key] = true}, 123456, 100, 40, {[stock[1].key] = 3031})
eq(pp.t, 60, "pedlar payload: seconds left")
eq(pp.gold, 123456, "pedlar payload: your gold")
eq(#pp.items, #stock, "pedlar payload: the cards")
eq(pp.items[1].id, 3031, "pedlar payload: client id")
eq(pp.items[2].sold, true, "pedlar payload: sold greyed")
eq(pp.items[1].sold, false, "pedlar payload: unsold")

-- ---------------------------------------------------------------- the models
check(R.ritesPerHour(cfg, 1200) < 1, "about one rite in three hours of hunting")
eq(R.ritesPerHour(cfg, 1e9), 3600 / cfg.spawn.cooldownSeconds, "held by the cooldown")
local mm = 0
for _, r in ipairs(cfg.rings) do mm = mm + r.gold end
eq(R.maxGoldMinutes(cfg), mm + cfg.seal.goldPerRing * #cfg.rings, "the most gold minutes of a rite")
check(R.healthMean(cfg, 5, {magic = 2.48, rare = 4.9}) > R.healthMean(cfg, 1, {magic = 2.48, rare = 4.9}), "ring 5 monsters are tougher")
-- the gold faucet row exists
local bc = dofile("data/scripts/chaos/gold_faucets_balance_config.lua")
check(type(bc.ashrite) == "table", "gold_faucets_balance_config.lua has the ashrite input")

-- ---------------------------------------------------------------- pt-BR
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
for name, text in pairs(cfg.messages) do
	check(pt[text] ~= nil, "pt-BR for message " .. name)
end
local npcxml = slurp("data/npc/Vesk the Ash Tinker.xml")
check(npcxml ~= nil, "Vesk's NPC file")
if npcxml then
	for v in npcxml:gmatch('value="([^"]+)"') do
		check(pt[v] ~= nil, "pt-BR for Vesk's line " .. v)
	end
end

-- ---------------------------------------------------------------- ashrite.lua on a mocked engine
local sent, msgs, stor = {}, {}, {}
local creatures, items, tiles = {}, {}, {}
local nextId = 1000
local effects = 0
local function P(x, y, z)
	local p = {x = x, y = y, z = z}
	function p:sendMagicEffect() effects = effects + 1 end
	return p
end
Position = P
local walls = {} -- "x:y" -> true
local function tileKey(p) return p.x .. ":" .. p.y .. ":" .. p.z end
Tile = function(pos)
	local t = {pos = pos}
	function t:getGround()
		if walls[pos.x .. ":" .. pos.y] then return nil end
		return {getType = function() return {getName = function() return "grass" end} end}
	end
	function t:hasFlag() return false end
	function t:getHouse() return nil end
	function t:getCreatureCount()
		local c = 0
		for _, cr in pairs(creatures) do
			if cr.pos and cr.pos.x == pos.x and cr.pos.y == pos.y and cr.pos.z == pos.z and cr.alive ~= false then c = c + 1 end
		end
		return c
	end
	function t:getItemById(id)
		for _, it in ipairs(tiles[tileKey(pos)] or {}) do
			if it.id == id then return it end
		end
		return nil
	end
	return t
end
local function newItem(id, count, pos)
	local it = {id = id, count = count, pos = pos, contents = {}, attrs = {}}
	function it:setActionId(a) self.aid = a end
	function it:getPosition() return P(self.pos.x, self.pos.y, self.pos.z) end
	function it:setAttribute(k2, v) self.attrs[k2] = v end
	function it:addItem(i, c) self.contents[#self.contents + 1] = {id = i, count = c}; return true end
	function it:remove()
		local list = tiles[tileKey(self.pos)] or {}
		for i, x in ipairs(list) do if x == self then table.remove(list, i) end end
		self.removed = true
	end
	tiles[tileKey(pos)] = tiles[tileKey(pos)] or {}
	table.insert(tiles[tileKey(pos)], it)
	items[#items + 1] = it
	return it
end
local function newMonster(name, pos, maxh)
	nextId = nextId + 1
	local m = {id = nextId, name = name, pos = {x = pos.x, y = pos.y, z = pos.z}, maxh = maxh or 1000, hp = maxh or 1000, events = {}, speed = 0}
	function m:getId() return self.id end
	function m:getName() return self.name end
	function m:getMonster() return self end
	function m:getMaster() return nil end
	function m:getHealth() return self.hp end
	function m:getMaxHealth() return self.maxh end
	function m:setMaxHealth(v) self.maxh = v end
	function m:setHealth(v) self.hp = v end
	function m:getBaseSpeed() return 200 end
	function m:changeSpeed(v) self.speed = self.speed + v end
	function m:registerEvent(e) self.events[e] = true end
	function m:getPosition() return P(self.pos.x, self.pos.y, self.pos.z) end
	function m:getType() return {isBoss = function() return false end} end
	function m:remove() creatures[self.id] = nil end
	creatures[m.id] = m
	return m
end
local player = {id = 5000, guid = 42, level = 300, gold = 10000000, bank = 0, events = {}, inv = {}, pos = {x = 100, y = 100, z = 7}}
function player:getId() return self.id end
function player:getGuid() return self.guid end
function player:getLevel() return self.level end
function player:getName() return "Hero" end
function player:getStorageValue(k2) return stor[k2] or -1 end
function player:setStorageValue(k2, v) stor[k2] = v end
function player:sendTextMessage(_, text) msgs[#msgs + 1] = text end
function player:getPosition() return P(self.pos.x, self.pos.y, self.pos.z) end
function player:getParty() return nil end
function player:registerEvent(e) self.events[e] = true end
function player:getBankBalance() return self.bank end
function player:setBankBalance(v) self.bank = v end
function player:addItem(id, c) self.inv[#self.inv + 1] = {id = id, count = c}; return true end
local callbacks, events = {}, {}
EventCallback = setmetatable({}, {__newindex = function(t, k2, v) rawset(t, k2, v) end})
function EventCallback:register() callbacks[#callbacks + 1] = rawget(EventCallback, "onDropLoot") end
local function event(name)
	local e = {name = name}
	function e:type() end
	function e:register() events[name] = self end
	function e:interval() end
	function e:aid() end
	return e
end
CreatureEvent, GlobalEvent = event, event
Action = function() return event("action") end
local created = {}
Game = {
	getSpectators = function(pos, _, onlyPlayers, rx)
		local out = {}
		if onlyPlayers then
			return {player}
		end
		for _, c in pairs(creatures) do
			if c.pos.z == pos.z and math.abs(c.pos.x - pos.x) <= rx and math.abs(c.pos.y - pos.y) <= rx then
				out[#out + 1] = c
			end
		end
		return out
	end,
	createItem = function(id, count, pos) return newItem(id, count, pos) end,
	createMonster = function(name, pos) local m = newMonster(name, pos, 1000); created[#created + 1] = m; return m end,
	createNpc = function(name, pos) local m = newMonster(name, pos, 100); m.npc = true; return m end
}
Monster = function(id) local c = creatures[id]; return c and not c.npc and c or nil end
Npc = function(id) return creatures[id] end
Player = function(id) return id == player.id and player or nil end
ItemType = function(id) return {getId = function() return id end, getClientId = function() return id - 4000 end} end
Chaos.t = function(_, text, ...) if select("#", ...) > 0 then return string.format(text, ...) end return text end
Chaos.send = function(_, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} end
Chaos.decode = function(b) return b end
Chaos.inAnyInstance = function() return nil end
Chaos.isTester = function() return false end
Chaos.totalMoney = function(p) return p.gold + p.bank end
local sinks = {}
Chaos.pay = function(p, amount, _, sink)
	if p.gold + p.bank < amount then return false end
	p.gold = p.gold - amount
	sinks[#sinks + 1] = sink
	return true
end
Chaos.corpseConfig = {bagId = 6068}
local tiered = {}
ChaosApplyTier = function(m, t) tiered[#tiered + 1] = t; m.maxh = math.floor(m.maxh * (t == "legendary" and 7.98 or 2)); return true end
local exploded = 0
ChaosLootExplosion = {explode = function(_, bag) exploded = exploded + 1; bag.exploded = true end}
ChaosCrafting = {orbByKey = {transmutation = {id = 29851}, alchemy = {id = 24691}, chaos = {id = 29856}}}
ChaosCraftLayerConfig = CRAFT
local realDofile = dofile
dofile = function(p)
	local t = realDofile(p)
	if p == "data/scripts/chaos/ashrite_config.lua" then
		t.enabled = true -- the glue test runs the system as if it were switched on
	end
	if p == "data/scripts/chaos/bounty_pool.lua" then
		return {hunt = rows}
	end
	return t
end
realDofile("data/scripts/chaos/ashrite.lua")
dofile = realDofile
local X = ChaosAshRite
X.poolRows = rows -- the bounty pool of this test
local C = ChaosAshRiteConfig
local onDrop = callbacks[1]
check(type(onDrop) == "function", "onDropLoot registered")
check(events.ChaosAshRiteThink ~= nil and events.ChaosAshRiteMonsterDeath ~= nil, "think and death events registered")

-- a kill: the roll hits (math.random rigged to the low end), the circle is left
local realRandom = math.random
math.random = function(a, b) return a end
local hound = newMonster("Cinder Hound", {x = 103, y = 101, z = 7}, 1000)
local slain = newMonster("Ash Ghoul", {x = 100, y = 100, z = 7}, 1000)
local corpse = {getCorpseOwner = function() return player.id end, getPosition = function() return P(100, 100, 7) end}
onDrop(slain, corpse)
creatures[slain.id] = nil
local rid = next(X.rites)
check(rid ~= nil, "a kill leaves a circle")
local rite = X.rites[rid]
eq(rite and rite.state, "idle", "the circle waits")
local brazierItem = Tile(P(100, 100, 7)):getItemById(C.brazierId)
check(brazierItem ~= nil and brazierItem.aid == C.aid, "the brazier with its action id")
eq(#rite.pool, 2, "the pool: the slain kind and the one seen")
check(stor[C.storage.base] ~= nil, "cooldown stored")
-- a second kill right away: cooldown
onDrop(newMonster("Ash Ghoul", {x = 120, y = 120, z = 7}, 1000), {getCorpseOwner = function() return player.id end,
	getPosition = function() return P(120, 120, 7) end})
eq(#(function() local l = {} for k2 in pairs(X.rites) do l[#l + 1] = k2 end return l end)(), 1, "cooldown: one circle")
-- a walled place: no circle there
walls = {}
for dx = -6, 6 do for dy = -6, 6 do walls[(200 + dx) .. ":" .. (200 + dy)] = true end end
walls["200:200"] = nil
stor[C.storage.base] = -1
onDrop(newMonster("Ash Ghoul", {x = 200, y = 200, z = 7}, 1000), {getCorpseOwner = function() return player.id end,
	getPosition = function() return P(200, 200, 7) end})
local nr = 0
for _ in pairs(X.rites) do nr = nr + 1 end
eq(nr, 1, "no room for the ring: no circle")
walls = {}
creatures[hound.id] = nil

-- the brazier: Ring 1, monsters rise on the ring
X.use(player, brazierItem)
eq(rite.state, "wave", "the brazier starts the rite")
check(player.events.ChaosAshRiteDeath, "the starter's death is watched")
local risen = 0
for id in pairs(rite.mon) do
	risen = risen + 1
	local m = creatures[id]
	local d = math.sqrt((m.pos.x - 100) ^ 2 + (m.pos.y - 100) ^ 2)
	check(d >= 3.5 and d < 4.5, "a monster rises on the ring")
	check(m.events.ChaosAshRiteMonsterDeath, "its death is watched")
end
eq(risen, C.spawnPerTick, "a tick's worth rise at once")
eq(tiered[1], "rare", "the low roll makes it Rare (affixes)")
check(sent[#sent].action == "hud" and sent[#sent].data.d == 1, "the HUD")
-- the think tops the field up
events.ChaosAshRiteThink.onThink(1000)
risen = 0
for _ in pairs(rite.mon) do risen = risen + 1 end
eq(risen, C.rings[1].alive, "the field is full")
-- kill the whole ring
local function killOne()
	local id = next(rite.mon)
	local m = creatures[id]
	creatures[id] = nil
	events.ChaosAshRiteMonsterDeath.onDeath(m)
end
for _ = 1, C.rings[1].kills do
	if not next(rite.mon) then events.ChaosAshRiteThink.onThink(1000) end
	killOne()
end
eq(rite.state, "choice", "Ring 1 cleared: the choice")
eq(exploded, 1, "the burst flies (the loot explosion)")
local bag = items[#items]
eq(bag.id, 6068, "a loot bag beside the brazier")
eq(bag.attrs[ITEM_ATTRIBUTE_CORPSEOWNER], player.id, "owned by the starter")
local coins = 0
for _, it in ipairs(bag.contents) do
	if it.id == 2160 then coins = coins + it.count * 10000 elseif it.id == 2152 then coins = coins + it.count * 100 elseif it.id == 2148 then coins = coins + it.count end
end
eq(coins, R.gold(C, C.rings[1].gold, 300, HUNT, 1), "the burst's gold")
local choice
for i = #sent, 1, -1 do if sent[i].action == "choice" then choice = sent[i]; break end end
check(choice ~= nil and choice.op == 132 and choice.data.nx.d == 2, "the choice on opcode 132")
-- stoke
events.ChaosAshRiteExtended.onExtendedOpcode(player, 132, {action = "deepen", data = {}})
eq(rite.state, "wave", "stoked")
eq(rite.ring, 2, "Ring 2")
local spd = creatures[next(rite.mon)].speed
eq(spd, R.speedGain(C, 2, 200), "Ring 2 monsters are faster")
-- clear the rest to the Ashborn
for d = 2, #C.rings do
	while rite.state == "wave" do
		if not next(rite.mon) then events.ChaosAshRiteThink.onThink(1000) end
		killOne()
	end
	if rite.state == "choice" then
		events.ChaosAshRiteExtended.onExtendedOpcode(player, 132, {action = "deepen", data = {}})
	end
end
eq(rite.state, "boss", "the Ashborn")
local boss = creatures[rite.bossId]
check(boss ~= nil, "the Ashborn rose")
eq(boss.pos.y, 96, "at the guardian's seal")
eq(boss.name, "Cinder Hound", "the strongest kind of the pool")
eq(boss.maxh, math.floor(math.floor(1000 * 7.98) * C.boss.healthMult + 0.5), "Legendary x healthMult")
eq(exploded, #C.rings, "one burst a ring")
-- slay it
creatures[boss.id] = nil
events.ChaosAshRiteMonsterDeath.onDeath(boss)
eq(X.rites[rid], nil, "the rite is over")
eq(exploded, #C.rings + 2, "the Ashborn's burst and the seal's")
eq(stor[C.storage.base + C.storage.sealed], 1, "rites sealed counted")
check(brazierItem.removed, "the brazier is gone")
local summary, pedlar
for _, s in ipairs(sent) do
	if s.action == "summary" then summary = s end
	if s.action == "pedlar" then pedlar = s end
end
check(summary and summary.data.ok and summary.data.d == #C.rings, "the summary: sealed, every ring")
eq(summary.data.b, #C.rings + 2, "the summary: bursts")
check(pedlar ~= nil and #pedlar.data.items == C.pedlar.stock, "Vesk's window")
-- buy the first offer
local first = pedlar.data.items[1]
local goldBefore = player.gold
events.ChaosAshRiteExtended.onExtendedOpcode(player, 132, {action = "buy", data = {k = first.k}})
eq(player.gold, goldBefore - first.p, "the price is paid")
eq(sinks[#sinks], "ashrite", "counted as a gold sink")
check(#player.inv >= 1, "the goods given")
local again = player.gold
events.ChaosAshRiteExtended.onExtendedOpcode(player, 132, {action = "buy", data = {k = first.k}})
eq(player.gold, again, "once per character")
local last = sent[#sent]
check(last.action == "pedlar" and last.data.items[1].sold, "the card greys out")
-- Vesk leaves after his time
local ped = select(2, next(X.pedlars))
ped.leavesAt = 0
events.ChaosAshRiteThink.onThink(1000)
eq(next(X.pedlars), nil, "Vesk leaves")

-- a death fails a running rite: the rings paid stay, no Vesk
stor[C.storage.base] = -1
onDrop(newMonster("Ash Ghoul", {x = 300, y = 300, z = 7}, 1000), {getCorpseOwner = function() return player.id end,
	getPosition = function() return P(300, 300, 7) end})
local rid2 = next(X.rites)
local rite2 = X.rites[rid2]
X.use(player, Tile(P(300, 300, 7)):getItemById(C.brazierId))
eq(rite2.state, "wave", "second rite runs")
events.ChaosAshRiteDeath.onDeath(player)
eq(X.rites[rid2], nil, "a death ends it")
eq(rite2.state, "failed", "failed")
eq(next(rite2.mon), nil, "its monsters are taken back")
eq(next(X.pedlars), nil, "no Vesk after a failure")

-- the switch off: nothing
ChaosAshRiteConfig.enabled = false
stor[C.storage.base] = -1
onDrop(newMonster("Ash Ghoul", {x = 400, y = 400, z = 7}, 1000), {getCorpseOwner = function() return player.id end,
	getPosition = function() return P(400, 400, 7) end})
eq(next(X.rites), nil, "off: no circle")
math.random = realRandom

print(string.format("ashrite_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
