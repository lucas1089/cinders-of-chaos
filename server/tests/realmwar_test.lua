-- Run from the server/ folder: luajit tests/realmwar_test.lua (or lua5.3; CI runs both)
-- Realm War core (O864, realmwar_core.lua): the config, the opcode and storages of chaos_constants.lua, the week in
-- Brasilia time (Monday 06:00, the Sunday 22:00 freeze), war seasons, side choice (account-wide, season realm, change
-- once a season paid at the week turn), gain (points table, daily falloff, contracts exempt, weekly cap, multi-client),
-- zone support, the score (average per active player, the loser bonus that never stacks), the bars and their flip with
-- hysteresis, the realm boss of the losing side, contracts by seed (the same in both interpreters), rewards, the season
-- awards, the top list without testers and the window payload. The engine side: tests/realmwar_engine_test.lua.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/realmwar_config.lua")
dofile("data/scripts/chaos/realmwar_core.lua")
local K = ChaosRealmWarCore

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

-- ---------------------------------------------------------------- config and constants
local problems = K.validate(cfg)
eq(#problems, 0, "config problems (" .. table.concat(problems, "; ") .. ")")
eq(cfg.enabled, false, "ships off (owner: not live yet)")
eq(ChaosOpcodes.realmWar, 158, "opcode in chaos_constants.lua")
eq(cfg.opcode, ChaosOpcodes.realmWar, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "realmWar" then
		check(op ~= 158, "opcode 158 also used by " .. name)
	end
end
eq(Chaos.storage.realmWar, cfg.storage, "storage block")
for name, v in pairs(Chaos.storage) do
	if name ~= "realmWar" and type(v) == "number" then
		check(v < 7103210 or v > 7103219, "storage block 7103210-7103219 also used by " .. name)
	end
end
eq(Chaos.tables.realmWarSide, cfg.tables.side, "side table")
eq(Chaos.tables.realmWarPoints, cfg.tables.points, "points table")
eq(Chaos.tables.realmWarZones, cfg.tables.zones, "zones table")
eq(Chaos.tables.realmWarWeeks, cfg.tables.weeks, "weeks table")
eq(cfg.minLevel, 1500, "design level 1500")
eq(cfg.accountWide, true, "account-wide side")
eq(cfg.rewards.buff.xp, 0.05, "+5% xp")
eq(cfg.rewards.buff.loot, 0.05, "+5% loot")
-- every config text has its pt-BR with the same conversions
local function convs(s)
	local out = {}
	for c in s:gmatch("%%[%d%.]*[dsf]") do out[#out + 1] = c end
	return table.concat(out, ",")
end
for en, pt in pairs(cfg.ptBR) do
	eq(convs(en), convs(pt), "pt-BR conversions of '" .. en .. "'")
end
for _, z in ipairs(cfg.zones) do
	check(cfg.ptBR[z.name] ~= nil, "pt-BR zone name " .. z.name)
end
for _, s in pairs(cfg.sides) do
	check(cfg.ptBR[s.name] and cfg.ptBR[s.boss], "pt-BR side and boss " .. s.name)
end
-- the boss monster files exist and are named as the config says
for side, name in pairs(cfg.boss.monsters) do
	eq(K.bossName(cfg, side), name, "boss of " .. side)
	check(cfg.ptBR[name] ~= nil, "pt-BR boss name " .. name)
	local f = io.open("data/monster/monsters/chaos/realmwar/" .. name:lower():gsub(" ", "_") .. ".xml")
	check(f ~= nil, "monster file of " .. name)
	if f then
		local text = f:read("*a")
		f:close()
		check(text:find('name="' .. name .. '"', 1, true) ~= nil, name .. " named in its file")
		check(text:find('isboss="1"', 1, true) ~= nil, name .. " is a boss")
	end
end
-- the NPC file names a script that exists
do
	local x = io.open("data/npc/" .. cfg.npc.name .. ".xml")
	check(x ~= nil, "NPC file")
	if x then
		local text = x:read("*a")
		x:close()
		local script = text:match('script="([^"]+)"')
		local s = script and io.open("data/npc/scripts/" .. script)
		check(s ~= nil, "NPC script " .. tostring(script))
		if s then s:close() end
	end
end

-- ---------------------------------------------------------------- the week (server clock = Brasilia)
local function at(y, m, d, h, mi)
	return ChaosTimezone.time({year = y, month = m, day = d, hour = h, min = mi or 0, sec = 0})
end
eq(K.week(at(2026, 12, 7, 6, 0), cfg), 20261207, "Monday 06:00 starts the week")
eq(K.week(at(2026, 12, 7, 5, 59), cfg), 20261130, "Monday 05:59 is the week before")
eq(K.week(at(2026, 12, 13, 23, 0), cfg), 20261207, "Sunday night is the same week")
eq(K.week(at(2026, 12, 14, 5, 0), cfg), 20261207, "Monday before 06:00 still the old week")
eq(K.nextWeek(at(2026, 12, 9, 12), cfg), at(2026, 12, 14, 6), "next turn Monday 06:00")
eq(K.freezeAt(at(2026, 12, 9, 12), cfg), at(2026, 12, 13, 22), "freeze Sunday 22:00")
check(not K.frozen(at(2026, 12, 13, 21, 59), cfg), "not frozen at 21:59")
check(K.frozen(at(2026, 12, 13, 22, 0), cfg), "frozen at 22:00")
check(K.frozen(at(2026, 12, 14, 5, 59), cfg), "frozen until the turn")
check(not K.frozen(at(2026, 12, 14, 6, 0), cfg), "open after the turn")
eq(K.day(at(2026, 12, 8, 5), cfg), 20261207, "war day starts at 06:00")
eq(K.prevWeek(20261207), 20261130, "previous week")
eq(K.prevWeek(20270104), 20261228, "previous week over the year")
eq(K.weekIndex(cfg, 20261207), 0, "epoch week 0")
eq(K.weekIndex(cfg, 20261214), 1, "week 1")
eq(K.season(cfg, 20261207), 1, "season 1")
eq(K.season(cfg, K.week(at(2027, 2, 22, 12), cfg)), 1, "week 12 still season 1")
eq(K.season(cfg, K.week(at(2027, 3, 1, 12), cfg)), 2, "week 13 season 2")
eq(K.seasonWeek(cfg, 20261214), 2, "second week of the season")

-- ---------------------------------------------------------------- zones
eq(#cfg.zones, 9, "nine zones")
eq(K.zoneById(cfg, 5).key, "sundered_heart", "central zone")
do
	local F = dofile("data/scripts/chaos/realmwar_frontier_config.lua")
	for i, fz in ipairs(F.zones) do
		eq(cfg.zones[i].key, fz.id, "zone " .. i .. " from the Frontier file")
		eq(cfg.zones[i].name, fz.name, "zone " .. i .. " name from the Frontier file")
		eq(cfg.ptBR[fz.name], fz.namePt, "zone " .. i .. " pt-BR from the Frontier file")
		eq(cfg.zones[i].boss == true, fz.centre == true, "zone " .. i .. " boss = the centre")
		check(cfg.zones[i].box ~= nil, "zone " .. i .. " box")
	end
	eq(cfg.frontierStateFile, F.stateFile, "the state file of the swap")
	local bz = cfg.zones[5]
	local b, at = bz.box, bz.bossAt
	check(at and at[1] >= b[1] and at[1] <= b[3] and at[2] >= b[2] and at[2] <= b[4] and at[3] == b[5], "boss spot in the centre box")
	eq(K.zoneAt(cfg, {x = at[1], y = at[2], z = at[3]}).id, 5, "boss spot is in zone 5")
end
eq(K.zoneAt(cfg, {x = 100, y = 100, z = 7}), nil, "no box: no zone")
do
	local c2 = dofile("data/scripts/chaos/realmwar_config.lua")
	c2.zones[3].box = {100, 100, 120, 130, 6, 7}
	eq(K.zoneAt(c2, {x = 110, y = 120, z = 7}).id, 3, "in the box")
	eq(K.zoneAt(c2, {x = 110, y = 120, z = 8}), nil, "other floor")
	eq(K.zoneAt(c2, {x = 121, y = 120, z = 7}), nil, "outside")
end

-- ---------------------------------------------------------------- sides
do
	local r = K.sideRow(cfg, 77, 0, 1001)
	eq(r.owner, 77, "account-wide row by account")
	eq(K.sideRow(cfg, 77, 3, 1001).realm, 3, "a season realm has its own side")
	local c2 = dofile("data/scripts/chaos/realmwar_config.lua")
	c2.accountWide = false
	eq(K.sideRow(c2, 77, 0, 1001).owner, 1001, "per character when not account-wide")
	local rec = K.newSide()
	local res = K.chooseSide(cfg, rec, "sky", {level = 1499, season = 1})
	check(not res.ok and res.why == "level", "below the level")
	res = K.chooseSide(cfg, rec, "moon", {level = 1500, season = 1})
	eq(res.why, "side", "unknown side")
	res = K.chooseSide(cfg, rec, "sky", {level = 1500, season = 1})
	check(res.ok and res.action == "set" and rec.side == "sky", "first choice now and free")
	res = K.chooseSide(cfg, rec, "sky", {level = 1500, season = 1})
	eq(res.why, "same", "same side")
	res = K.chooseSide(cfg, rec, "hell", {level = 1500, season = 1, tokens = 10, confirm = true})
	eq(res.why, "tokens", "a change needs tokens")
	res = K.chooseSide(cfg, rec, "hell", {level = 1500, season = 1, tokens = 999})
	eq(res.why, "confirm", "a change needs a confirm")
	res = K.chooseSide(cfg, rec, "hell", {level = 1500, season = 1, tokens = 999, confirm = true})
	check(res.ok and res.action == "queued" and rec.side == "sky" and rec.pending == "hell", "queued, still sky this week")
	res = K.chooseSide(cfg, rec, "sky", {level = 1500, season = 1})
	check(res.ok and res.action == "cancel" and rec.pending == "", "the old side cancels the change")
	K.chooseSide(cfg, rec, "hell", {level = 1500, season = 1, tokens = 999, confirm = true})
	eq(K.applyPending(cfg, rec, 1, false), "failed", "unpaid change fails")
	eq(rec.side, "sky", "stays")
	K.chooseSide(cfg, rec, "hell", {level = 1500, season = 1, tokens = 999, confirm = true})
	eq(K.applyPending(cfg, rec, 1, true), "applied", "paid change applies")
	eq(rec.side, "hell", "new side")
	res = K.chooseSide(cfg, rec, "sky", {level = 1500, season = 1, tokens = 999, confirm = true})
	eq(res.why, "season", "once a season")
	res = K.chooseSide(cfg, rec, "sky", {level = 1500, season = 2, tokens = 999, confirm = true})
	check(res.ok, "next season again")
	eq(K.applyPending(cfg, K.newSide(), 1, true), nil, "nothing queued")
end

-- ---------------------------------------------------------------- gain
do
	eq(K.killPoints(cfg, "normal"), 1, "normal kill 1")
	eq(K.killPoints(cfg, "rare"), 5, "elite kill 5")
	eq(K.killPoints(cfg, nil), 1, "unknown tier as normal")
	eq(K.contentPoints(cfg, "rift", 15), cfg.points.rift.hi, "rift top")
	eq(K.contentPoints(cfg, "rift", 3), cfg.points.rift.lo, "rift below the range")
	eq(K.contentPoints(cfg, "waystone", 30), cfg.points.waystone.hi, "waystone above the range")
	check(K.contentPoints(cfg, "descent", 6) > cfg.points.descent.lo and K.contentPoints(cfg, "descent", 6) < cfg.points.descent.hi,
		"descent between")
	eq(K.contentPoints(cfg, "pinnacle"), 150, "pinnacle 150")
	eq(K.contentPoints(cfg, "nothing"), 0, "unknown 0")

	local e = K.newEntry()
	local o = {week = 20261207, day = 20261207, zone = 3}
	local r = K.gain(cfg, e, 1000, o)
	eq(r.gained, 1000, "full value under the first band")
	eq(e.zones[3], 1000, "zone points")
	r = K.gain(cfg, e, 400, o)
	eq(r.gained, 200 + 100, "first band end, then half")
	eq(K.drMult(cfg, e.dayAct), 0.5, "half now")
	r = K.gain(cfg, e, 120, {week = 20261207, day = 20261207, kind = "contract", zone = 5})
	eq(r.gained, 120, "contract: no falloff")
	eq(e.zones[5], 120, "contract zone")
	r = K.gain(cfg, e, 1000, {week = 20261207, day = 20261208, zone = 3})
	eq(r.gained, 1000, "a new day resets the falloff")
	r = K.gain(cfg, e, 50, {week = 20261207, day = 20261208, zone = 3, multiClient = true})
	check(r.gained == 0 and r.why == "multiclient", "multi-client: no activity points")
	r = K.gain(cfg, e, 120, {week = 20261207, day = 20261208, kind = "contract", zone = 5, multiClient = true})
	eq(r.gained, 120, "multi-client: contracts count")
	r = K.gain(cfg, e, 10, {week = 20261207, day = 20261208, frozen = true})
	eq(r.why, "frozen", "frozen score")
	-- the weekly cap
	local f = K.newEntry()
	local total = 0
	for d = 1, 7 do
		for _ = 1, 10 do
			total = total + K.gain(cfg, f, 600, {week = 20261207, day = 20261206 + d, zone = 1}).gained
		end
	end
	eq(total, cfg.weekCap, "weekly cap")
	eq(f.capPts, cfg.weekCap, "cap points")
	local cr = K.gain(cfg, f, 120, {week = 20261207, day = 20261213, kind = "contract", zone = 2})
	eq(cr.gained, 120, "contract outside the cap")
	check(K.gain(cfg, f, 600, {week = 20261207, day = 20261213}).capped, "capped flag")
	-- the next week starts clean
	K.gain(cfg, f, 10, {week = 20261214, day = 20261214})
	eq(f.points, 10, "new week")
	eq(f.zones[1], nil, "zones reset")
	-- fractions carry
	local g = K.newEntry()
	g.week, g.day, g.dayAct = 20261207, 20261207, 2400
	local got = 0
	for _ = 1, 10 do
		got = got + K.gain(cfg, g, 1, {week = 20261207, day = 20261207}).gained
	end
	eq(got, 2, "a fifth carries over")
	eq(K.gain(cfg, g, -5, {}).gained, 0, "negative refused")
	eq(K.gain(cfg, g, 0 / 0, {}).gained, 0, "nan refused")
	-- field wins
	local h = K.newEntry()
	check(K.fieldOk(cfg, h), "field ok")
	h.fieldWins = cfg.fieldWinsPerWeek
	check(not K.fieldOk(cfg, h), "field win cap")
end

-- ---------------------------------------------------------------- score
do
	local s = K.score(cfg, {sky = {points = 10000, active = 10}, hell = {points = 6000, active = 5}}, "")
	eq(s.sky.avg, 1000, "sky average")
	eq(s.hell.avg, 1200, "hell average")
	eq(s.leader, "hell", "the average wins, not the sum")
	s = K.score(cfg, {sky = {points = 10000, active = 10}, hell = {points = 9500, active = 10}}, "hell")
	eq(s.hell.avg, 1045, "loser bonus +10%")
	eq(s.hell.bonus, 10, "bonus shown")
	eq(s.sky.bonus, 0, "winner no bonus")
	eq(K.result(s), "hell", "the bonus can turn it")
	s = K.score(cfg, {sky = {points = 100, active = 1}, hell = {points = 100, active = 1}}, "")
	eq(K.result(s), "", "draw")
	s = K.score(cfg, {sky = {points = 0, active = 0}, hell = {points = 5, active = 1}}, "")
	eq(s.leader, "hell", "an empty side")
	-- never stacks: the bonus is a flag of last week's loser, not a sum
	local s2 = K.score(cfg, {sky = {points = 1000, active = 1}, hell = {points = 1000, active = 1}}, "sky")
	eq(s2.sky.avg, 1100, "one bonus only")
end

-- ---------------------------------------------------------------- bars
do
	local act = {sky = 10, hell = 10}
	eq(K.barNow(cfg, 0, {sky = 0, hell = 0}, act, ""), 0, "no points no move")
	local ref = cfg.bar.ref
	-- an even week (s + h = ref) at 60/40 moves gain x 0.2 = 50
	local bar = K.barNow(cfg, 0, {sky = 0.6 * ref * 10, hell = 0.4 * ref * 10}, act, "")
	eq(bar, 50, "typical week 50")
	bar = K.barNow(cfg, 0, {sky = ref * 100, hell = 0}, act, "")
	eq(bar, cfg.bar.maxWeek, "at most maxWeek a week")
	bar = K.barNow(cfg, 90, {sky = ref * 100, hell = 0}, act, "")
	eq(bar, 100, "clamped at 100")
	bar = K.barNow(cfg, 0, {sky = 0, hell = ref * 10 / 7}, act, "")
	check(bar > -cfg.bar.flipAt, "one night alone does not flip (" .. bar .. ")")
	-- per active player: 30 players against 70 with the same per-capita points do not move it
	bar = K.barNow(cfg, 0, {sky = 3000, hell = 7000}, {sky = 30, hell = 70}, "")
	eq(bar, 0, "size corrected")
	bar = K.barNow(cfg, 0, {sky = 1000, hell = 1000}, act, "", {sky = 500, hell = 0})
	check(bar > 0, "boss hold pushes")
	eq(K.owner(cfg, "", 59), "", "under the flip")
	eq(K.owner(cfg, "", 60), "sky", "flip at 60")
	eq(K.owner(cfg, "sky", 10), "sky", "hysteresis keeps")
	eq(K.owner(cfg, "sky", -59), "sky", "still sky at -59")
	eq(K.owner(cfg, "sky", -60), "hell", "back at -60")
	eq(K.nearFlip(cfg, "", 55), "sky", "near flip")
	eq(K.nearFlip(cfg, "sky", 55), nil, "owner is not near")
	eq(K.nearFlip(cfg, "sky", -52), "hell", "near the other way")
	eq(K.bossSide(30), "hell", "losing side's boss: hell when sky leads")
	eq(K.bossSide(-1), "sky", "the seraph when hell leads")
	eq(K.bossSide(0), nil, "no boss at 0")
	-- the third boss: the Chaos Angel stands while the bar is within boss.chaos.within of 0
	local within = cfg.boss.chaos.within
	eq(K.bossSide(0, cfg), "chaos", "the Chaos Angel at 0")
	eq(K.bossSide(within, cfg), "chaos", "the Chaos Angel at +within")
	eq(K.bossSide(-within, cfg), "chaos", "the Chaos Angel at -within")
	eq(K.bossSide(within + 1, cfg), "hell", "past within: the losing side's boss")
	eq(K.bossSide(-within - 1, cfg), "sky", "past -within: the seraph")
	eq(K.bossName(cfg, "chaos"), "Chaos Angel", "the third boss's name")
	eq(K.bossName(cfg, "sky"), "Fallen Seraph", "the seraph's name")
	eq(K.bossName(cfg, "hell"), "Lord of the Pit", "the pit lord's name")
	eq(K.bossShare(cfg, 1), 400, "boss 400")
	eq(K.bossShare(cfg, 5), 400, "five each 400")
	eq(K.bossShare(cfg, 10), 200, "ten share")
end

-- ---------------------------------------------------------------- contracts (deterministic)
do
	eq(K.hash("realmwar", 1001, 20261207, 1), K.hash("realmwar", 1001, 20261207, 1), "hash stable")
	local h = K.hash("realmwar", 1001, 20261207, 1)
	eq(h, 1155689376, "hash value held in both interpreters")
	local r = K.rng(12345)
	eq(r(1, 100), 16, "rng value held")
	eq(r(1, 100), 25, "rng second value held")
	local cs = K.contracts(cfg, 1001, 20261207)
	eq(#cs, 3, "three contracts")
	local zones = {}
	for _, c in ipairs(cs) do
		check(c.zone >= 1 and c.zone <= 9, "contract zone")
		check(c.need >= 1, "contract need")
		eq(c.points, 120, "contract points")
		check(not zones[c.zone] or c.kind == "boss", "zones differ")
		zones[c.zone] = true
		if c.kind == "kill" then
			check(c.need >= 250 and c.need <= 400 and c.need % 10 == 0, "kill count")
		elseif c.kind == "source" then
			check(c.src ~= nil and c.need >= 3 and c.need <= 6, "source count")
		else
			check(cfg.zones[c.zone].boss, "boss zone")
		end
	end
	local again = K.contracts(cfg, 1001, 20261207)
	for i = 1, 3 do
		eq(again[i].kind .. again[i].zone .. again[i].need, cs[i].kind .. cs[i].zone .. cs[i].need, "same contract " .. i)
	end
	local sig = {}
	for _, c in ipairs(cs) do sig[#sig + 1] = c.kind .. ":" .. c.zone .. ":" .. c.need .. ":" .. tostring(c.src) end
	eq(table.concat(sig, ","), "source:5:3:waystone,source:2:3:greater,boss:5:1:nil", "contracts held in both interpreters")
	local other = K.contracts(cfg, 1002, 20261207)
	check(other[1].zone ~= cs[1].zone or other[1].need ~= cs[1].need or other[2].need ~= cs[2].need, "another character differs")
	local kinds = {}
	for g = 1, 300 do
		for _, c in ipairs(K.contracts(cfg, g, 20261214)) do kinds[c.kind] = (kinds[c.kind] or 0) + 1 end
	end
	check((kinds.kill or 0) > (kinds.source or 0) and (kinds.source or 0) > (kinds.boss or 0), "kind weights")
	local c = {kind = "kill", zone = 4, need = 3, slot = 1}
	check(K.matchContract(c, {kind = "kill", zone = 4}), "kill match")
	check(not K.matchContract(c, {kind = "kill", zone = 5}), "other zone")
	check(K.matchContract({kind = "source", src = "rift"}, {kind = "source", src = "rift"}), "source match")
	check(not K.matchContract({kind = "source", src = "rift"}, {kind = "source", src = "descent"}), "other source")
	local e = K.newEntry()
	check(not K.advance(e, 1, c, 2), "not yet")
	check(K.advance(e, 1, c, 5), "done now")
	eq(e.prog[1], 3, "progress capped")
	check(not K.advance(e, 1, c, 1), "once")
	check(K.contractLabel(cfg, c, "en"):find(cfg.zones[4].name, 1, true) ~= nil, "label names the zone")
end

-- ---------------------------------------------------------------- rewards
do
	eq(K.rewardKind(cfg, "sky", "sky", 800), "victory", "winner qualified")
	eq(K.rewardKind(cfg, "sky", "hell", 800), "consolation", "loser qualified")
	eq(K.rewardKind(cfg, "", "hell", 900), "consolation", "draw: consolation")
	eq(K.rewardKind(cfg, "sky", "sky", 799), nil, "under the minimum")
	eq(K.rewardKind(cfg, "sky", "", 5000), nil, "no side")
	local curve = {{1300, 1687000}, {1600, 1837000}, {2000, 1839000}}
	eq(K.huntGold(curve, 1600), 1837000, "curve point")
	eq(K.huntGold(curve, 1000), 1687000, "flat below")
	eq(K.huntGold(curve, 3000), 1839000, "flat above")
	local v = K.chest(cfg, "victory", 1837000)
	local c = K.chest(cfg, "consolation", 1837000)
	eq(v.tokens, 60, "victory tokens")
	eq(v.gold, 1837000, "victory gold one hour")
	check(c.gold * 2 >= v.gold - 1000 and c.gold * 2 <= v.gold + 1000, "consolation about half the gold")
	eq(c.tokens * 2, v.tokens, "consolation half the tokens")
	eq(K.chest(cfg, "nothing", 1), nil, "unknown chest")
	local a = K.seasonAwards(cfg, {won = {sky = 7, hell = 5}, joined = 9, weeks = 12, side = "sky"})
	eq(a.frame, "gold", "75% gold frame")
	eq(a.title, "Herald of Heaven", "title of the side that won most weeks")
	eq(a.wings, "sky", "wings")
	a = K.seasonAwards(cfg, {won = {sky = 7, hell = 5}, joined = 5, weeks = 12, side = "sky"})
	eq(a.frame, "bronze", "a bronze frame")
	eq(a.title, "", "under half the weeks: no title")
	a = K.seasonAwards(cfg, {won = {sky = 7, hell = 5}, joined = 12, weeks = 12, side = "hell"})
	eq(a.title, "", "the other side: no title")
	eq(a.frame, "gold", "but a frame")
	a = K.seasonAwards(cfg, {won = {sky = 6, hell = 6}, joined = 12, weeks = 12, side = "hell"})
	eq(a.title, "", "a tied season: no title")
	local top = K.top({{name = "A", points = 50, side = "sky"}, {name = "Bot", points = 900, tester = true},
		{name = "C", points = 70, side = "hell"}, {name = "B", points = 50}, {name = "Z", points = 0}}, 10)
	eq(#top, 3, "testers and zero rows out")
	eq(top[1].name, "C", "by points")
	eq(top[2].name, "A", "then by name")
	eq(top[3].rank, 3, "ranks")
	local many = {}
	for i = 1, 30 do many[i] = {name = "P" .. i, points = i} end
	eq(#K.top(many, 10), 10, "at most 10")
end

-- ---------------------------------------------------------------- payload
do
	local now = at(2026, 12, 9, 12)
	local rec = K.newSide()
	rec.side = "sky"
	local e = K.newEntry()
	K.gain(cfg, e, 300, {week = 20261207, day = 20261209, zone = 3})
	local p = K.payload(cfg, {lang = "en", now = now, level = 1600, rec = rec, e = e, tokens = 500, warSeason = 1,
		score = K.score(cfg, {sky = {points = 300, active = 1}, hell = {points = 0, active = 0}}, ""),
		zones = {[5] = {bar = 40, owner = "", boss = {side = "hell", alive = true}}}, support = 3,
		contracts = K.contracts(cfg, 1001, 20261207), buff = {["until"] = now + 100}})
	eq(p.week, 20261207, "payload week")
	eq(p.side, "sky", "payload side")
	check(p.canJoin, "can join")
	eq(#p.zones, 9, "nine zones")
	eq(p.zones[5].boss.name, "Lord of the Pit", "boss name")
	eq(p.zones[1].boss, nil, "no boss elsewhere")
	eq(p.me.zonePoints["3"], 300, "zone points by string key")
	eq(#p.contracts, 3, "contracts")
	check(p.rewards.buff.active, "buff active")
	eq(p.rewards.buff.xp, 5, "buff percent")
	check(p.change.ok, "can change")
	eq(p.score.leader, "sky", "leader")
	local young = K.payload(cfg, {lang = "en", now = now, level = 1000})
	check(not young.canJoin, "below the level")
	eq(#young.contracts, 0, "no contracts without a side")
	check(not young.change.ok and young.change.why == "the level", "why: level")
	if json and json.encode then
		check(#json.encode(p) > 100, "encodes")
	end
end

-- ---------------------------------------------------------------- season rewards and the Field queue (O864 phases 5-6)
do
	-- season 1: 12 weeks from 20261207; Heaven wins 7, Hell 5
	local weeks, wk = {}, 20261207
	for i = 1, 12 do
		weeks[#weeks + 1] = {week = wk, season = 1, winner = i <= 7 and "sky" or "hell"}
		wk = tonumber(ChaosTimezone.date("%Y%m%d", ChaosTimezone.time({year = math.floor(wk / 10000),
			month = math.floor(wk / 100) % 100, day = wk % 100 + 7, hour = 12})))
	end
	eq(K.season(cfg, weeks[12].week), 1, "week 12 is season 1")
	eq(K.season(cfg, wk), 2, "the next week opens season 2")
	eq(K.seasonWeek(cfg, weeks[12].week), cfg.seasonWeeks, "the last week of the season")
	local function mineOf(side, n, from)
		local out = {}
		for i = from or 1, (from or 1) + n - 1 do
			out[#out + 1] = {week = weeks[i].week, side = side, reward = "x"}
		end
		return out
	end
	-- the season still runs: nothing yet
	eq(#K.seasonResults(cfg, weeks, mineOf("sky", 12), 1), 0, "a running season gives nothing")
	-- Heaven, 10 of 12 qualified weeks: gold frame, the title and the wings
	local r = K.seasonResults(cfg, weeks, mineOf("sky", 10), 2)
	eq(#r, 1, "one finished season")
	eq(r[1].frame, "gold", "10 of 12: gold")
	eq(r[1].title, "Herald of Heaven", "the winning side's title")
	eq(r[1].wings, "sky", "the winning side's wings")
	eq(r[1].joined, 10, "joined weeks")
	eq(r[1].weeks, 12, "settled weeks")
	-- Hell (the loser), 4 of 12: bronze only
	r = K.seasonResults(cfg, weeks, mineOf("hell", 4, 3), 2)
	eq(r[1].frame, "bronze", "4 of 12: bronze")
	eq(r[1].title, "", "a losing side earns no title")
	eq(r[1].wings, "", "nor wings")
	-- 2 of 12: under every frame, nothing listed
	eq(#K.seasonResults(cfg, weeks, mineOf("sky", 2), 2), 0, "2 of 12: nothing")
	-- weeks without a reward count for the side only
	local mixed = mineOf("hell", 3)
	for i = 4, 12 do mixed[#mixed + 1] = {week = weeks[i].week, side = "sky", reward = i <= 8 and "x" or ""} end
	r = K.seasonResults(cfg, weeks, mixed, 2)
	eq(r[1].side, "sky", "the side of the last qualified week")
	eq(r[1].joined, 8, "every qualified week counts")
	eq(r[1].frame, "silver", "8 of 12: silver")
	eq(r[1].title, "Herald of Heaven", "half the weeks or more with the winner: the title")
	-- a week not settled (no row of the weeks table) is not counted
	local few = {weeks[1], weeks[2]}
	r = K.seasonResults(cfg, few, mineOf("sky", 12), 2)
	eq(r[1].weeks, 2, "only settled weeks")
	eq(r[1].joined, 2, "only the settled weeks of the character")
	-- titles: the side's title with the frame's plate; else the frame's own title
	local res = K.seasonResults(cfg, weeks, mineOf("sky", 10), 2)
	local t = K.seasonTitles(cfg, res)
	eq(#t, 1, "one title")
	eq(t[1].key, "realmwar:1", "title key per season")
	eq(t[1].text, "Herald of Heaven", "title text")
	eq(t[1].frame, "gold", "the gold plate")
	eq(t[1].color, cfg.rewards.season.colors.sky, "the side's colour")
	eq(t[1].at, K.seasonEnd(cfg, 1), "dated at the season's end")
	eq(ChaosTimezone.date("%Y%m%d", t[1].at), "20270301", "season 1 ends on the Monday after 12 weeks")
	t = K.seasonTitles(cfg, K.seasonResults(cfg, weeks, mineOf("hell", 6, 3), 2))
	eq(t[1].text, "Frontier Veteran", "a loser's silver: the frame's own title")
	eq(t[1].frame, "ashen", "the silver plate")
	eq(t[1].color, nil, "no side colour without the side's title")
	-- exclusives: the side's wings key, once over several seasons
	local ex = K.seasonExclusives(cfg, {{wings = "sky"}, {wings = "sky"}, {wings = ""}, {wings = "hell"}})
	eq(#ex, 2, "each wings once")
	eq(ex[1], "rw_wings_heaven", "Heaven's wings key")
	eq(ex[2], "rw_wings_hell", "Hell's wings key")
	eq(#K.seasonExclusives(cfg, {}), 0, "no result, no wings")
	-- every plate is a frame of the name plates; titles fit the plate
	dofile("data/scripts/chaos/nameplate_core.lua")
	local N = ChaosNameplate or ChaosNameplateCore
	for frame, plate in pairs(cfg.rewards.season.plates) do
		check(N and N.FRAMES and N.FRAMES[plate] ~= nil, "plate " .. plate .. " of " .. frame .. " is a name plate frame")
		check(#cfg.rewards.season.frameTitles[frame] <= 24, "frame title fits")
	end
	-- the validator refuses a missing plate and a Field smaller than its minimum
	local function copyCfg()
		local c = {}
		for k, v in pairs(cfg) do c[k] = v end
		c.rewards = {}
		for k, v in pairs(cfg.rewards) do c.rewards[k] = v end
		c.rewards.season = {}
		for k, v in pairs(cfg.rewards.season) do c.rewards.season[k] = v end
		return c
	end
	local c = copyCfg()
	c.rewards.season.plates = {gold = "gold", silver = "ashen"}
	check(#K.validate(c) > 0, "a frame without a plate is refused")
	c = copyCfg()
	c.field = {minSize = 10, size = 8}
	check(#K.validate(c) > 0, "a Field below its minimum size is refused")
	-- the Field queue
	local side, why = K.fieldEntry(cfg, {on = false, level = 2000, side = "sky"})
	eq(side, nil, "off: no Field")
	eq(why, "off", "why: off")
	side, why = K.fieldEntry(cfg, {on = true, level = cfg.minLevel - 1, side = "sky"})
	eq(why, "level", "why: level")
	side, why = K.fieldEntry(cfg, {on = true, level = cfg.minLevel, side = nil})
	eq(why, "side", "why: no side")
	side, why = K.fieldEntry(cfg, {on = true, level = cfg.minLevel, side = "hell", tester = true})
	eq(why, "tester", "a tester outside the closed mode")
	eq((K.fieldEntry(cfg, {on = true, level = cfg.minLevel, side = "hell", tester = true, closed = true})), "hell",
		"a tester in the closed mode")
	eq((K.fieldEntry(cfg, {on = true, level = 2500, side = "sky"})), "sky", "the side")
	eq(cfg.field.size, 10, "10 a side")
	eq(cfg.points.field, 200, "a win is worth 200")
	eq(cfg.fieldWinsPerWeek, 3, "3 wins a week count")
end

print(string.format("realmwar_test: %s (%d checks)", failures == 0 and "OK" or (failures .. " FAILED"), count))
if failures > 0 then
	os.exit(1)
end
