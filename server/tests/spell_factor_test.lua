-- Run from the server/ folder: luajit tests/spell_factor_test.lua && lua5.3 tests/spell_factor_test.lua (CI runs both)
-- The class factor on spell damage (spell_factor_config.lua, spell_factor_core.lua, owner 2026-10-20): the table, the
-- rule (ORIGIN_SPELL damage only; not weapon hits, conditions, healing, keystone procs or guarded hits) and the
-- ChaosPassiveDealt event of passivetree_effects.lua that applies it, on a mocked engine.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local checks, fails = 0, 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. (m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
	end
end

dofile("data/scripts/chaos/spell_factor_config.lua")
dofile("data/scripts/chaos/spell_factor_core.lua")
local F, C = ChaosSpellFactor, ChaosSpellFactorConfig

-- the table: the factor at the end of each class's curve (level 1000 and up; the whole factor of a class without a curve),
-- by vocation id (docs/CLASSES.md ids). O136 (2026-10-23): a level curve per class (byLevel), the end values changed.
-- O254: the curves from level 150 up were refitted again (the seven converted supports moved the best sets).
-- O176 (2026-10-24, shorter cooldowns for the strongest spells): the curves were refitted so every class gains the same share;
-- the Mystic and the Elementalist got a curve (they had none) and every class is listed
-- O873 (2026-12-05): the spell factor bySpell lifted the weak attack spells and the curves were refitted to keep each class's best set
local want = {[1] = 0.99, [3] = 0.692, [4] = 0.99, [5] = 0.665, [7] = 0.642, [8] = 1.05, [10] = 0.734, [11] = 0.762, [12] = 0.841, [13] = 0.83,
	[14] = 0.99, [15] = 1.079, [17] = 0.786, [18] = 0.781, [19] = 0.896, [20] = 0.67, [21] = 0.76, [22] = 0.656, [23] = 0.589, [24] = 0.732, [25] = 0.598}
local count = 0
for id, v in pairs(C.byVocation) do
	count = count + 1
	eq(v, want[id], "factor of vocation " .. id)
	local pts = C.byLevel[id]
	if pts then
		eq(pts[#pts][2], v, "the curve of vocation " .. id .. " ends on its byVocation value")
		for i = 2, #pts do
			eq(pts[i][1] > pts[i - 1][1], true, "curve " .. id .. " rises in level")
		end
		eq(pts[#pts][1], 1000, "curve " .. id .. " ends at level 1000")
	end
end
eq(count, 21, "twenty-one classes listed (C2: the Thief line since 2026-10-24; O176: the Mystic)")
for _, id in ipairs({2, 9}) do
	eq(F.forVocation(id), 1, "vocation " .. id .. " keeps 1")
	eq(F.forVocation(id, nil, 300), 1, "vocation " .. id .. " keeps 1 at level 300")
end
-- the level curve: flat below the first point, linear between points, the last value above, byVocation without a level
eq(F.forVocation(23, nil, 1), 0.532, "Templar below its first point")
eq(F.forVocation(23, nil, 30), 0.533, "Templar at 30")
eq(math.abs(F.forVocation(23, nil, 35) - (0.533 + 5 / 9 * (0.862 - 0.533))) < 1e-9, true, "Templar at 35: 5/9 of the way from 30 (0.533) to 39 (0.862)")
eq(F.forVocation(23, nil, 40), 0.773, "Templar at 40")
eq(F.forVocation(23, nil, 50), 0.747, "Templar at 50 (O141: knots 45/50/55/59 keep the 40-60 ramp; O176 refit)")
eq(F.forVocation(23, nil, 59), 0.774, "Templar at 59: the last level before Sanctified Ground")
eq(F.forVocation(23, nil, 300), 0.528, "Templar at 300")
eq(F.forVocation(23, nil, 5000), 0.589, "Templar above level 1000")
eq(F.forVocation(23), 0.589, "Templar without a level: the end of the curve")
local synth = {byVocation = {[9] = 2}, byLevel = {[9] = {{10, 1}, {20, 3}}}}
eq(F.forVocation(9, synth, 5), 1, "synthetic curve below")
eq(F.forVocation(9, synth, 15), 2, "synthetic curve between")
eq(F.forVocation(9, synth, 99), 3, "synthetic curve above")

-- the rule
local SPELL, MELEE, COND, WAND, HEAL, FIRE = 1, 2, 3, 4, 100, 7
eq(F.factor(23, SPELL, FIRE, SPELL, HEAL, false), 0.589, "a Templar spell hit (no level: the end of the curve)")
eq(F.factor(23, SPELL, FIRE, SPELL, HEAL, false, nil, 300), 0.528, "a Templar spell hit at level 300")
eq(F.factor(7, SPELL, FIRE, SPELL, HEAL, false), 0.642, "a Deadeye spell hit (no level)")
eq(F.factor(15, SPELL, FIRE, SPELL, HEAL, false, nil, 30), 1.25, "a level 30 Beastmaster spell hit")
eq(F.factor(23, MELEE, FIRE, SPELL, HEAL, false), 1, "a weapon hit")
eq(F.factor(23, WAND, FIRE, SPELL, HEAL, false), 1, "a wand hit")
eq(F.factor(23, COND, FIRE, SPELL, HEAL, false), 1, "a condition tick")
eq(F.factor(23, SPELL, HEAL, SPELL, HEAL, false), 1, "healing")
eq(F.factor(23, SPELL, 0, SPELL, HEAL, false), 1, "no secondary damage")
eq(F.factor(23, SPELL, FIRE, SPELL, HEAL, true), 1, "a keystone proc")
eq(F.factor(4, SPELL, FIRE, SPELL, HEAL, false), 0.99, "a Warrior spell hit")
eq(F.factor(11, SPELL, FIRE, SPELL, HEAL, false, nil, 300), 0.796, "a level 300 Thief spell hit (C2; O982 refit with the Thief line spells)")
eq(F.factor(12, SPELL, FIRE, SPELL, HEAL, false, nil, 300), 0.661, "a level 300 Ninja spell hit (C2; O982 refit)")
eq(F.factor(13, SPELL, FIRE, SPELL, HEAL, false, nil, 1000), 0.83, "a level 1000 Samurai spell hit (C2; O982 refit)")
eq(F.factor(11, MELEE, FIRE, SPELL, HEAL, false, nil, 300), 1, "a Thief auto attack stays unscaled")
local inside
local ok, r = F.guard(function(x)
	inside = F.factor(23, SPELL, FIRE, SPELL, HEAL, false)
	return x * 2
end, 21)
eq(ok and r, 42, "guard returns the call's results")
eq(inside, 1, "inside the guard the factor is off")
eq(F.depth, 0, "the guard restores the depth")
local bad = F.guard(function() error("x") end)
eq(bad, false, "an error inside the guard")
eq(F.depth, 0, "the depth after an error")

-- the event (passivetree_effects.lua) on a mocked engine
Chaos = {storage = {}, tables = {}, passive = {}}
function Chaos.load() end
ChaosOpcodes = {}
local registered = {}
EventCallback = setmetatable({}, {__newindex = function(t, k, v) rawset(t, "_last", {k, v}) end})
rawset(EventCallback, "register", function(self) local l = rawget(self, "_last"); registered[l[1]] = l[2] end)
function CreatureEvent(name) local o = {}; function o:register() registered[name] = o end; return o end
function Condition() local c = {p = {}}; function c:setTicks() end; function c:setParameter(k, v) self.p[k] = v end; return c end
function addEvent() end
dofile("data/scripts/chaos/passivetree_effects.lua")
local ev = registered["ChaosPassiveDealt"]
local function player(voc)
	local p = {}
	function p:getId() return 900 + voc end
	function p:isPlayer() return true end
	function p:getVocation() return {getId = function() return voc end} end
	function p:getLevel() return 300 end
	return p
end
local templar, warrior = player(23), player(4)
local d1, _, d2 = ev.onHealthChange({}, templar, -1000, COMBAT_HOLYDAMAGE, -100, COMBAT_FIREDAMAGE, ORIGIN_SPELL)
eq(d1, -528, "event: a level 300 Templar spell hit x0.528")
eq(d2, -52, "event: its secondary damage too")
d1 = ev.onHealthChange({}, templar, -1000, COMBAT_HOLYDAMAGE, 0, COMBAT_NONE, ORIGIN_MELEE)
eq(d1, -1000, "event: a Templar weapon hit unchanged")
d1 = ev.onHealthChange({}, templar, 500, COMBAT_HEALING, 0, COMBAT_NONE, ORIGIN_SPELL)
eq(d1, 500, "event: a Templar heal unchanged")
d1 = ev.onHealthChange({}, warrior, -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
eq(d1, -1010, "event: a level 300 Warrior spell hit x1.01")
F.depth = 1
d1 = ev.onHealthChange({}, templar, -1000, COMBAT_HOLYDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
F.depth = 0
eq(d1, -1000, "event: a guarded hit (a holy strike, a minion) unchanged")
ChaosKeystones = {depth = 1}
d1 = ev.onHealthChange({}, templar, -1000, COMBAT_HOLYDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
ChaosKeystones.depth = 0
eq(d1, -1000, "event: a keystone proc unchanged")
d1 = ev.onHealthChange({}, player(7), -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
eq(d1, -628, "event: a level 300 Deadeye spell hit x0.628")

-- O430 (2026-11-06): the extra target factor: spell hits on the other targets of one cast
local xs = {byVocation = {}, extra = {[9] = {{60, 1}, {100, 2}, {500, 0.5}}}}
eq(F.extraFor(9, xs, 30), 1, "extra: 1 below the first point")
eq(F.extraFor(9, xs, 100), 2, "extra: at a point")
eq(F.extraFor(9, xs, 300), 1.25, "extra: linear between points")
eq(F.extraFor(9, xs, 900), 0.5, "extra: the last value above")
eq(F.extraFor(9, xs), 1, "extra: 1 without a level")
eq(F.extraFor(2, xs, 100), 1, "extra: a class without a curve keeps 1")
eq(F.extra(9, SPELL, FIRE, SPELL, HEAL, false, xs, 100), 2, "extra: a spell hit")
eq(F.extra(9, MELEE, FIRE, SPELL, HEAL, false, xs, 100), 1, "extra: not a weapon hit")
eq(F.extra(9, SPELL, HEAL, SPELL, HEAL, false, xs, 100), 1, "extra: not healing")
eq(F.extra(9, SPELL, FIRE, SPELL, HEAL, true, xs, 100), 1, "extra: not a keystone proc")
F.depth = 1
eq(F.extra(9, SPELL, FIRE, SPELL, HEAL, false, xs, 100), 1, "extra: not a guarded hit")
F.depth = 0
for id, pts in pairs(C.extra) do
	eq(C.byVocation[id] ~= nil, true, "extra: vocation " .. id .. " is a listed class")
	for i = 2, #pts do
		eq(pts[i][1] > pts[i - 1][1], true, "extra curve " .. id .. " rises in level")
	end
	for _, pt in ipairs(pts) do
		-- O475 (2026-11-10): was 0.5 to 3. The weapon growth moved three 5 target numbers out of the class band; the fit is Deadeye 4.3 at 1000 and Mystic 0.42 at 500
		eq(pt[2] >= 0.4 and pt[2] <= 4.5, true, "extra curve " .. id .. " stays between 0.4 and 4.5")
	end
end
-- the first target of a cast and the others: the hits of one cast come inside the window
local st = {}
eq(F.additionalTarget(st, 1, 10, 1000), false, "the first hit of a cast")
eq(F.additionalTarget(st, 1, 11, 1000), true, "another target of the same cast")
eq(F.additionalTarget(st, 1, 12, 1003), true, "and a third")
eq(F.additionalTarget(st, 1, 10, 1004), false, "a second hit on the first target (a second companion) is not extra")
eq(F.additionalTarget(st, 1, 11, 1500), false, "after the window the next cast starts over")
eq(F.additionalTarget(st, 1, 10, 1501), true, "and its other target")
eq(F.additionalTarget(st, 2, 11, 1501), false, "another attacker has its own cast")
-- the event: a Deadeye (the factor above 1) hits two targets of one cast
local clock = 5000
os.mtime = function() return clock end
local function target(id) return {getId = function() return id end} end
local dead = player(7)
local x = F.extraFor(7, nil, 300)
local a = ev.onHealthChange(target(1), dead, -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
eq(a, -628, "event: the first target of a cast takes the class factor only")
local b = ev.onHealthChange(target(2), dead, -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
eq(math.abs(b + 628 * x) <= 1, true, "event: another target takes the class factor x the extra factor (" .. tostring(b) .. ")")
clock = clock + 1000
b = ev.onHealthChange(target(2), dead, -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
eq(b, -628, "event: a lone hit of a later cast on that target is the first target of its cast")
b = ev.onHealthChange(target(3), dead, -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_MELEE)
eq(b, -1000, "event: a weapon hit never takes the extra factor")
local tmplr = player(23)
a = ev.onHealthChange(target(1), tmplr, -1000, COMBAT_HOLYDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
b = ev.onHealthChange(target(2), tmplr, -1000, COMBAT_HOLYDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
eq(a, -528, "event: the first target of a Templar cast")
eq(math.abs(b + 528 * F.extraFor(23, nil, 300)) <= 1, true, "event: a Templar's other target takes the factor below 1 (an area class)")

-- O873 (2026-12-05): the spell factor (bySpell): one spell of one vocation on top of the class factor
local bs = {bySpell = {[900] = {[9] = 1.5, [8] = {{100, 2}, {500, 1}}}}}
eq(F.spellFor(900, 9, 300, bs), 1.5, "bySpell: a number at every level")
eq(F.spellFor(900, 8, 50, bs), 2, "bySpell: a curve is flat below its first point")
eq(F.spellFor(900, 8, 300, bs), 1.5, "bySpell: and linear between points")
eq(F.spellFor(900, 8, 900, bs), 1, "bySpell: and flat above its last")
eq(F.spellFor(900, 7, 300, bs), 1, "bySpell: a vocation not listed keeps 1")
-- O1198: the factor of a cooldown that became even, for every class, and the class's own curve on all its spells
do
	local ev = {bySpell = {[900] = {[9] = 1.5}}, cooldown = {[900] = 1.2}, cooldownClass = {[9] = {{100, 1}, {300, 0.5}}}}
	eq(F.spellFor(900, 7, 300, ev), 1.2, "cooldown: every class has the spell's factor")
	eq(math.abs(F.spellFor(900, 9, 300, ev) - 1.2 * 0.5 * 1.5) < 1e-9, true, "cooldown: times the class's curve and bySpell")
	eq(F.spellFor(901, 9, 200, ev), 0.75, "cooldownClass: on every spell of the class")
	eq(F.spellFor(901, 7, 200, ev), 1, "neither listed: 1")
	-- each factor is new / old of the spell in spells_chaos.xml: the damage a second stays
	local fh = assert(io.open("data/spells/chaos/spells_chaos.xml"))
	local xml, seen = fh:read("*a"), 0
	fh:close()
	local old = {[8000] = 7000, [10000] = 9000, [12000] = 11000, [14000] = 13000}
	for tag in xml:gmatch("<instant [^>]+>") do
		local id, cd = tonumber(tag:match(' spellid="(%d+)"')), tonumber(tag:match(' cooldown="(%d+)"'))
		local k = id and ChaosSpellFactorConfig.cooldown[id]
		if k then
			seen = seen + 1
			eq(old[cd] and math.abs(k - cd / old[cd]) < 0.001, true, "cooldown factor of spell " .. id)
		end
	end
	eq(seen, 117, "the moved spells of spells_chaos.xml")
end
eq(F.spellFor(901, 9, 300, bs), 1, "bySpell: a spell not listed keeps 1")
eq(F.spellFor(nil, 9, 300, bs), 1, "bySpell: no spell id keeps 1")
eq(F.bySpell(9, SPELL, FIRE, SPELL, HEAL, false, bs, 300, 900), 1.5, "bySpell: a spell hit of the spell")
eq(F.bySpell(9, MELEE, FIRE, SPELL, HEAL, false, bs, 300, 900), 1, "bySpell: not a weapon hit")
eq(F.bySpell(9, SPELL, HEAL, SPELL, HEAL, false, bs, 300, 900), 1, "bySpell: not healing")
eq(F.bySpell(9, SPELL, FIRE, SPELL, HEAL, true, bs, 300, 900), 1, "bySpell: not a keystone proc")
eq(F.bySpell(9, SPELL, FIRE, SPELL, HEAL, false, bs, 300, nil), 1, "bySpell: not outside a cast")
F.depth = 1
eq(F.bySpell(9, SPELL, FIRE, SPELL, HEAL, false, bs, 300, 900), 1, "bySpell: not a guarded hit")
F.depth = 0
local listed = 0
for sid, row in pairs(C.bySpell) do
	for voc, pts in pairs(row) do
		listed = listed + 1
		eq(C.byVocation[voc] ~= nil, true, "bySpell " .. sid .. ": vocation " .. voc .. " is a listed class")
		local vals = type(pts) == "number" and {{0, pts}} or pts
		for i, pt in ipairs(vals) do
			-- O982: a new spell of the line spell blocks (ids 256-444) may also be cut (down to 0.25) to hold its class power neutral
			local floor = (sid >= 256 and sid <= 444) and 0.25 or 1
			eq(pt[2] >= floor and pt[2] <= 8, true, "bySpell " .. sid .. "/" .. voc .. ": a lift between 1 and 8 (the fit only lifts)")
			if i > 1 then
				eq(pt[1] > vals[i - 1][1], true, "bySpell " .. sid .. "/" .. voc .. ": the curve rises in level")
			end
		end
	end
end
eq(listed > 0, true, "bySpell lists the lifted spells")
-- the event reads the spell of the cast context (ChaosSpellRanks.castSpell) and multiplies the class factor by it
local sid, row = next(C.bySpell)
local svoc = next(row)
ChaosSpellRanks = {castSpell = function() return sid end}
local base = ev.onHealthChange(target(50), player(svoc), -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_MELEE)
clock = clock + 1000
local lifted = ev.onHealthChange(target(51), player(svoc), -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
local want1 = 1000 * F.forVocation(svoc, nil, 300) * F.spellFor(sid, svoc, 300)
eq(math.abs(lifted + want1) <= 1, true, "event: a listed spell takes the class factor x its spell factor (" .. tostring(lifted) .. ")")
eq(base, -1000, "event: the weapon hit of that caster stays unscaled")
ChaosSpellRanks = {castSpell = function() return 999999 end}
clock = clock + 1000
local plain = ev.onHealthChange(target(52), player(svoc), -1000, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE, ORIGIN_SPELL)
eq(math.abs(plain + 1000 * F.forVocation(svoc, nil, 300) * F.spellFor(999999, svoc, 300)) <= 1, true, "event: a spell not listed takes the class factor and the class's curve of O1198 only")
ChaosSpellRanks = nil

-- the guards in the combat scripts
local function read(p) local f = io.open(p); local s = f:read("*a"); f:close(); return s end
local templarSrc = read("data/scripts/chaos/templar_combat.lua")
eq(templarSrc:find("SF.depth = (SF.depth or 0) + 1", 1, true) ~= nil, true, "templar_combat.lua guards the holy strike")
local necroSrc = read("data/scripts/chaos/necro_minions.lua")
eq(necroSrc:find("SF.depth = (SF.depth or 0) + 1", 1, true) ~= nil, true, "necro_minions.lua guards the minion hits")

-- the Thief line's spell strikes take the curve inside ChaosSpell.weaponStrike (C2, 2026-10-24)
local commonSrc = read("data/spells/chaos/_common.lua")
eq(commonSrc:find("SF.forVocation(voc and voc:getId() or 0, nil, caster:getLevel())", 1, true) ~= nil, true,
	"_common.lua weaponStrike applies the class spell factor")
do
	-- run the real function on a mocked engine: a level 300 Ninja strike is x0.661 (O982 refit)
	local env = setmetatable({}, {__index = _G})
	local got
	env.ChaosSpell = {canAttack = function() return true end, weaponShare = function() return 1 end} -- O468: the magic level share is spell_scaling_test.lua's
	env.Chaos = {classes = {}, storage = {}}
	env.doTargetCombat = function(c, t, ct, lo, hi) got = {lo, hi}; return true end
	env.COMBAT_PHYSICALDAMAGE, env.ORIGIN_MELEE = 1, 2
	local src = commonSrc:match("(function ChaosSpell%.thiefLevelScale.-\nend\n)")
	local src2 = commonSrc:match("(function ChaosSpell%.weaponStrike.-\nend\n)")
	assert(src and src2, "weaponStrike source found")
	local chunk = assert((loadstring or load)(src .. "\n" .. src2, "weaponStrike", "t", env))
	if setfenv then setfenv(chunk, env) end
	chunk()
	local caster = {setStorageValue = function() end, getLevel = function() return 300 end,
		getVocation = function() return {getId = function() return 12 end} end}
	env.ChaosSpell.thiefLevelScale = env.ChaosSpell.thiefLevelScale
	env.ChaosSpell.weaponStrike(caster, {}, 100, 200, 0, 2)
	eq(got and got[1], -66, "a level 300 Ninja strike minimum x0.661")
	eq(got and got[2], -132, "and its maximum")
	F.depth = 1
	env.ChaosSpell.weaponStrike(caster, {}, 100, 200, 0, 2)
	F.depth = 0
	eq(got and got[1], -100, "inside the guard the strike is unscaled")
	-- O873: the spell factor of the strike's spell (the cast context of _supports.lua, ChaosSupportsSpell.cast)
	local liftId
	for id, r in pairs(C.bySpell) do
		if r[12] then liftId = id; break end
	end
	if liftId then
		caster.getId = function() return 77 end
		ChaosSupportsSpell = {cast = function() return 77, liftId end}  -- read with rawget(_G, ...)
		env.ChaosSpell.weaponStrike(caster, {}, 100, 200, 0, 2)
		local k = F.forVocation(12, nil, 300) * F.spellFor(liftId, 12, 300)
		eq(got and math.abs(got[1] + 100 * k) <= 1, true, "a Ninja strike of a lifted spell takes its spell factor too")
		ChaosSupportsSpell = {cast = function() return 78, liftId end}
		env.ChaosSpell.weaponStrike(caster, {}, 100, 200, 0, 2)
		eq(got and got[1], -66, "another player's cast context is not this strike's")
		ChaosSupportsSpell = nil
	end
end

if fails > 0 then
	error("spell_factor_test: " .. fails .. " failure(s)")
end
print("spell_factor_test: " .. checks .. " checks ok")
