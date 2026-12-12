-- class_auras_test.lua: the auras and the debuff cap of the new spells (O982 lot 0): class_auras_core.lua on its own, then
-- new_spells_effects.lua on a fake engine. Run from server/: luajit tests/class_auras_test.lua
package.path = "./?.lua;" .. package.path

local checks = 0
local function ok(cond, msg)
	checks = checks + 1
	if not cond then error(msg, 2) end
end
local function eq(a, b, msg)
	checks = checks + 1
	if a ~= b then error(msg .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end
local function near(a, b, msg)
	checks = checks + 1
	if math.abs(a - b) > 1e-9 then error(msg .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

ChaosNewSpells, ChaosClassAuras = nil, nil
dofile("data/scripts/chaos/new_spells_config.lua")
dofile("data/scripts/chaos/class_auras_core.lua")
local N, X = ChaosNewSpells, ChaosClassAuras

-- ------------------------------------------------------------------------------------------------ cover and strongest wins
local function pl(id, x, party, dead)
	return {id = id, pos = {x = x, y = 100, z = 7}, party = party, dead = dead}
end
local players = {pl(1, 100, 1), pl(2, 102, 1), pl(3, 110, 1), pl(4, 101, nil), pl(5, 101, 1, true)}
local src = {id = 1, pos = players[1].pos, party = 1, radius = 3}
local c = X.coveredBy(src, players)
eq(#c, 2, "the caster and the member in range; not the far one, not a stranger, not the dead")
local solo = X.coveredBy({id = 4, pos = players[4].pos, party = nil, radius = 5}, players)
ok(#solo == 1 and solo[1] == 4, "a player with no party covers only itself")

local sources = {
	{id = 1, pos = players[1].pos, party = 1, radius = 3, kind = "damageTaken", value = 0.06, spellId = 300},
	{id = 2, pos = players[2].pos, party = 1, radius = 3, kind = "damageTaken", value = 0.08, spellId = 301},
	{id = 2, pos = players[2].pos, party = 1, radius = 3, kind = "crit", value = 0.05, spellId = 302},
}
local best = X.collect(sources, players, 1000)
eq(best[1].damageTaken.value, 0.08, "inside a kind the strongest counts, never the sum")
eq(best[1].crit.value, 0.05, "another kind adds")
eq(best[1].damageTaken.untilMs, 1000 + X.HOLD_MS, "the hold")
local rev = {sources[3], sources[2], sources[1]}
eq(X.collect(rev, players, 1000)[1].damageTaken.source, 2, "the order of the sources does not matter")
local tie = X.collect({
	{id = 9, pos = players[1].pos, party = 1, radius = 3, kind = "regen", value = 0.02, spellId = 310},
	{id = 1, pos = players[1].pos, party = 1, radius = 3, kind = "regen", value = 0.02, spellId = 305},
}, players, 0)
eq(tie[1].regen.spellId, 305, "a tie goes to the lower spell id")

X.state = {}
X.apply(best, 1000)
near(X.value(1, "damageTaken", 1500), 0.08, "value while held")
eq(X.value(1, "damageTaken", 1000 + X.HOLD_MS), 0, "gone after the hold")
X.apply(X.collect({sources[1]}, players, 1200), 1200)
near(X.value(1, "damageTaken", 1300), 0.08, "a weaker fresh check does not weaken a held stronger one")
X.apply({}, 5000)
eq(next(X.state), nil, "expired states are dropped")
X.apply(best, 0)
X.clear(1)
eq(X.value(1, "crit", 1), 0, "clear")

-- ------------------------------------------------------------------------------------------------ Templar merge and PvP
eq(X.mergeTemplar(0.12, 0.06), 1, "a weaker new aura adds nothing over the Templar's")
near((1 - 0.06) * X.mergeTemplar(0.06, 0.12), 0.88, "a stronger one brings the total to its own reduction")
near(X.mergeTemplar(0, 0.1), 0.9, "alone")
near(X.pvp(0.2, true), 0.1, "half between players")
near(X.pvp(0.2, false), 0.2, "whole on monsters")
eq(X.scale(-100, 0.9), -90, "scale keeps the sign")
eq(X.scale(101, 0.5), 51, "scale rounds half up")

-- ------------------------------------------------------------------------------------------------ the debuff cap
X.debuffs = {}
X.addDebuff(50, 263, "damageDealt", 0.15, 10000, 1)
X.addDebuff(50, 272, "damageDealt", 0.15, 10000, 2)
near(X.debuffTotal(50, "damageDealt", 0), 0.25, "two debuffs add up to the cap -25%, never more")
near(X.dealtFactor(50, 0), 0.75, "the monster deals 75%")
near(X.debuffTotal(50, "damageDealt", 0, true), 0.125, "half of the cap on a player")
X.addDebuff(50, 263, "damageDealt", 0.05, 20000, 3)
near(X.debuffTotal(50, "damageDealt", 0), 0.20, "a recast refreshes; a weaker longer one replaces it")
X.addDebuff(50, 281, "resistance", 10, 10000)
X.addDebuff(50, 290, "resistance", 10, 10000)
eq(X.debuffTotal(50, "resistance", 0), 15, "the resistance cap 15 points")
near(X.takenFactor(50, 0), 1.15, "a point is one percent")
eq(X.debuffTotal(50, "resistance", 15000), 0, "run out")
eq(X.debuffTotal(50, "damageDealt", 25000), 0, "all run out")
eq(X.debuffs[50], nil, "an empty row is dropped")
X.addDebuff(51, 263, "slow", 0.2, 10)
X.pruneDebuffs(100)
eq(X.debuffs[51], nil, "prune")
X.addDebuff(52, 263, "slow", 0.2, 10000)
X.forgetDebuffs(52)
eq(X.debuffs[52], nil, "forget on death")

local kind, v = X.control("root", 1, {player = true})
ok(kind == nil and v == 0, "a root holds no player")
kind, v = X.control("stun", 1, {boss = true})
ok(kind == "slow" and v == N.BOSS_ROOT_SLOW, "a boss is slowed instead")
kind = X.control("root", 1, {})
eq(kind, "root", "a plain monster is rooted")
kind, v = X.control("slow", 0.9, {})
near(v, 0.60, "a slow capped")
kind, v = X.control("slow", 0.4, {player = true})
near(v, 0.2, "a slow halved on a player")

-- validate
eq(#X.validate({}), 0, "nothing to validate")
local bad = X.validate({
	a = {id = 261, kind = "luck", value = 0.3, radius = 9},
	d = {id = 263, axis = "damageDealt", value = 0.4, durationMs = 100},
	e = {id = 263, axis = "fear", value = 0.1, durationMs = 5000},
	good = {id = 270, kind = "speed", value = 0.1, radius = 3},
})
eq(#bad, 6, "aura kind, value, radius; debuff value, duration; unknown axis: " .. table.concat(bad, "; "))

-- ------------------------------------------------------------------------------------------------ the engine file on a fake engine
local registered = {}
local function event(kind)
	return function(name)
		local e = {name = name, kind = kind}
		function e:type(t) self.t = t end
		function e:interval(ms) self.ms = ms end
		function e:register(...) registered[#registered + 1] = self end
		return e
	end
end
GlobalEvent = event("global")
CreatureEvent = event("creature")
EventCallback = {register = function() end}
CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, COMBAT_HEALING, RETURNVALUE_NOERROR = 1, 1, 128, 0
os.mtime = function() return 1000 end
local function creature(id, isPlayer, cond)
	local cr = {id = id, conds = cond or {}, pos = {x = 100, y = 100, z = 7}, hp = 100}
	function cr:getId() return self.id end
	function cr:isPlayer() return isPlayer end
	function cr:isMonster() return not isPlayer end
	function cr:getCondition(t, i, sub)
		local ticks = self.conds[sub]
		return ticks and {getTicks = function() return ticks end} or nil
	end
	function cr:getPosition() return self.pos end
	function cr:getParty() return nil end
	function cr:getHealth() return self.hp end
	return cr
end
X.state, X.debuffs = {}, {}
N.spells, N.byId = {}, {}
dofile("data/scripts/chaos/new_spells_effects.lua")
local health
for _, e in ipairs(registered) do
	if e.name == "ChaosNewSpellsHealth" then health = e end
end
ok(health and health.t == "healthchange", "the damage hook is a healthchange event")
local mob = creature(500, false)
local me = creature(1, true)
local a, b = health.onHealthChange(me, mob, -100, 1, 0, 0, 0)
eq(a, -100, "no new spell: the hook passes the damage")

-- the effects file loads the line configs (C.load): the synthetic ids reuse ids of the real lines, so clear the registry
N.spells, N.byId = {}, {}
N.register({
	t_aura = {id = 261, kind = "damageTaken", value = 0.10, radius = 3},
	t_dealt = {id = 270, kind = "damageDealt", value = 0.10, radius = 3},
	t_weak = {id = 263, axis = "damageDealt", value = 0.20, durationMs = 8000},
	t_res = {id = 272, axis = "resistance", value = 10, durationMs = 8000},
})
eq(#X.validate(N.spells), 0, "the synthetic specs are sound")
me.conds[N.subOf(261)] = 5000
Game = {getPlayers = function() return {me} end}
X.think()
near(X.value(1, "damageTaken", 1000), 0.10, "the think finds the caster's timer and covers it")
a = health.onHealthChange(me, mob, -100, 1, 0, 0, 0)
eq(a, -90, "the aura takes 10% off")
ChaosTemplar = {now = function() return 1000 end, activeAura = function() return {reduction = 0.12} end}
a = health.onHealthChange(me, mob, -100, 1, 0, 0, 0)
eq(a, -100, "under a stronger Templar aura the new one adds nothing (the Templar hook already took its 12%)")
ChaosTemplar = nil
mob.conds[N.subOf(263)] = 8000
a = health.onHealthChange(me, mob, -100, 1, 0, 0, 0)
eq(a, -72, "the weakened monster deals 80% and the aura takes 10%")
local _t; a, _t, b = health.onHealthChange(me, mob, -100, 1, -50, 2, 0)
ok(a == -72 and b == -36, "both values scaled: " .. tostring(b))
me.conds[N.subOf(270)] = 5000
X.think()
local mob2 = creature(501, false, {[N.subOf(272)] = 8000})
a = health.onHealthChange(mob2, me, -100, 1, 0, 0, 0)
eq(a, -121, "the player's damageDealt aura and the monster's resistance debuff: 100 x 1.1 x 1.1")
local foe = creature(2, true)
X.state[2] = {damageDealt = {value = 0.10, untilMs = 5000}}
a = health.onHealthChange(me, foe, -100, 1, 0, 0, 0)
eq(a, -100, "between players half: +5% dealt, -5% taken, 0.9975 rounds back")
a = health.onHealthChange(me, mob, 100, COMBAT_HEALING, 0, 0, 0)
eq(a, 100, "healing passes")

-- narrowed auras (an `only` field, an elemental aura of one element): their own key, applied to the hits that fit
eq(X.auraKey({kind = "damageTaken", only = "physical"}), "damageTaken:physical", "only narrows the key")
eq(X.auraKey({kind = "damageDealt", only = "dot"}), "damageDealt:dot", "a damage over time aura")
eq(X.auraKey({kind = "elemental", element = "death"}), "elemental:death", "an elemental aura of one element")
eq(X.auraKey({kind = "elemental", elements = {"fire", "ice"}}), "elemental", "an elemental aura of a list keeps the plain key")
eq(X.auraKey({kind = "regen"}), "regen", "a plain aura")
COMBAT_PHYSICALDAMAGE, COMBAT_DEATHDAMAGE, ORIGIN_CONDITION = 1, 32, 1
X.state, X.debuffs = {}, {}
local mob3 = creature(502, false, {})
X.state[me:getId()] = {["damageTaken:physical"] = {value = 0.10, untilMs = 99999}}
eq(X.onHealth(me, mob3, -100, 0, 0, 0, COMBAT_PHYSICALDAMAGE), -90, "a physical-only ward takes 10% of a physical hit")
eq(X.onHealth(me, mob3, -100, 0, 0, 0, COMBAT_DEATHDAMAGE), -100, "and nothing of a death hit")
X.state[me:getId()] = {["elemental:death"] = {value = 0.10, untilMs = 99999}, ["damageDealt:dot"] = {value = 0.10, untilMs = 99999}}
eq(X.onHealth(mob3, me, -100, 0, 0, 0, COMBAT_DEATHDAMAGE), -110, "a death aura adds to a death hit")
eq(X.onHealth(mob3, me, -100, 0, 0, 0, COMBAT_PHYSICALDAMAGE), -100, "and not to a physical one")
eq(X.onHealth(mob3, me, -100, 0, ORIGIN_CONDITION, 0, COMBAT_PHYSICALDAMAGE), -110, "a damage over time aura adds to a tick")
eq(X.onHealth(mob3, me, -100, 0, ORIGIN_CONDITION, 0, COMBAT_DEATHDAMAGE), -121, "a death tick takes both")
X.state = {}

print("class_auras_test: " .. checks .. " checks ok")
