-- new_spells_monk_test.lua: the Monk line's new spells (O982 lot 6, docs/NOVAS_MAGIAS.md 8): the 27 rows of
-- new_spells_monk_config.lua against the line's blocks, and the rules of data/scripts/chaos/new_spells_monk.lua (crit points,
-- regen heal, Inner Fire's chi, Iron Body, the dodge source, the think tick) on a mocked engine.
-- Run from server/: luajit tests/new_spells_monk_test.lua (and lua5.3)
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

-- ------------------------------------------------------------------------------------------------ a small engine
CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, COMBAT_HEALING = 1, 1, 128
CONDITION_PARAM_SUBID, CONDITION_PARAM_TICKS, CONDITION_PARAM_SPECIALSKILL_CRITICALHITCHANCE = 1, 2, 3
local events = {}
function GlobalEvent(name)
	local e = {name = name}
	function e:interval(ms) self.ms = ms end
	function e:register() events[self.name] = self end
	return e
end
function CreatureEvent(name)
	local e = {name = name}
	function e:type(t) self.kind = t end
	function e:register() events[self.name] = self end
	return e
end
function Condition()
	local c = {p = {}}
	function c:setParameter(k, v) self.p[k] = v end
	return c
end
local function player(id, timers)
	local p = {id = id, timers = timers or {}, health = 500, max = 1000, healed = 0, conds = {}, events = {}}
	function p:getId() return self.id end
	function p:getHealth() return self.health end
	function p:getMaxHealth() return self.max end
	function p:getCondition(_, _, sub) return self.timers[sub] end
	function p:addCondition(c) self.conds[#self.conds + 1] = c end
	function p:addHealth(kind, n)
		assert(kind == "healing", "addHealth takes string healing type first")
		self.healed = self.healed + n
		self.health = math.min(self.max, self.health + n)
	end
	function p:registerEvent(n) self.events[n] = true end
	return p
end
local players = {}
Game = {getPlayers = function() return players end}

ChaosNewSpells, ChaosClassAuras, ChaosNewMonkSpells = nil, nil, nil
dofile("data/scripts/chaos/new_spells_config.lua")
local N = ChaosNewSpells
N.load()

-- ------------------------------------------------------------------------------------------------ the rows
local LINE = {
	Monk = {"ember_palm_strike", "rising_dragon_kick", "mist_ring", "seven_point_strike", "ascending_ash_lotus", "still_mind",
		"inner_fire", "nerve_strike", "breath_of_the_mountain"},
	Shadowfist = {"shadow_jab", "vanishing_kick", "dark_meridian", "eclipse_fists", "void_palm", "shade_discipline",
		"hollow_momentum", "pressure_lock", "shadow_breath"},
	["Iron Sage"] = {"tempered_palm", "chi_wave", "mountain_stomp", "five_element_chain", "gate_of_the_iron_heaven",
		"mantra_of_flowing_chi", "iron_body", "sealing_palm", "harmony_of_breath"},
}
local SLOTS = {"A1", "A2", "A3", "A4", "A5", "aura", "buff", "debuff", "heal"}
for cls, keys in pairs(LINE) do
	for i, key in ipairs(keys) do
		local s = N.spells[key]
		ok(s, key .. ": registered")
		eq(s.id, N.classes[cls].first + i - 1, key .. ": id in the block of " .. cls)
		eq(s.slot, SLOTS[i], key .. ": slot")
		if i <= 5 then
			eq(s.cooldown, N.RUNGS[s.slot], key .. ": the cooldown of the rung")
			eq(s.school, "monk", key .. ": a monk school strike (reads the level, the fist and the magic level)")
			ok(s.scale and s.scale > 0, key .. ": a scale")
			ok(s.pMin < s.pMax and s.bMin < s.bMax, key .. ": the strike formula rises")
			ok(type(s.nsfx) == "string" and s.nsfx:find("^nsf_monk_"), key .. ": its effect is the line's")
		end
	end
end
local bad = N.validate()
eq(#bad, 0, "validate: " .. table.concat(bad, "; "))
local kinds = {}
for _, k in ipairs(N.AURA_KINDS) do kinds[k] = true end
for _, key in ipairs({"still_mind", "shade_discipline", "mantra_of_flowing_chi"}) do
	local s = N.spells[key]
	ok(kinds[s.kind], key .. ": a known aura kind")
	ok(s.value > 0 and s.value <= 0.25 and s.radius >= 1 and s.radius <= 6, key .. ": value and radius in range")
end
for _, key in ipairs({"nerve_strike", "pressure_lock", "sealing_palm"}) do
	local s = N.spells[key]
	ok(s.value <= N.DEBUFF_CAP[s.axis], key .. ": under the debuff cap")
	ok(s.durationMs >= 1000 and s.durationMs <= 30000, key .. ": a debuff of 1-30 s")
end

-- ------------------------------------------------------------------------------------------------ the rules
dofile("data/scripts/chaos/new_spells_monk.lua")
local NSM = ChaosNewMonkSpells
eq(NSM.critPoints(0.02), 2, "0.02 crit is 2 points")
eq(NSM.critPoints(0), 0, "no aura, no points")
eq(NSM.regenAmount(0.01, 1000), 10, "1% of 1000 health")
eq(NSM.regenAmount(0.01, 20), 1, "at least 1 while on")
eq(NSM.regenAmount(0, 1000), 0, "no aura, no heal")
local c, chi = 0, 0
local total = 0
for _ = 1, 12 do
	c, chi = NSM.chiFromHits(c, 4)
	total = total + chi
end
eq(total, 3, "a chi every 4th hit: 12 hits give 3")
eq(NSM.takenFactor(false), 1, "no Iron Body")
eq(NSM.takenFactor(true), 1 - N.spells.iron_body.reduction, "Iron Body takes 15% off")
ok(events.ChaosNewMonkSpells and events.ChaosNewMonkSpells.ms == 1000, "the think runs every second")
ok(ChaosPlayerDefenceSources.dodge.newAuraDodge, "the dodge aura is a source of the defence layer")

-- Inner Fire on a player with the buff: a chi every 4th hit; without it nothing is counted
local chiGiven = 0
ChaosMonk = {addChi = function(_, n) chiGiven = chiGiven + n end}
local fire = player(1, {[N.subOf(N.spells.inner_fire.id)] = {}})
for _ = 1, 8 do NSM.onWeaponHit(fire) end
eq(chiGiven, 2, "8 hits under Inner Fire give 2 chi")
local plain = player(2)
for _ = 1, 8 do NSM.onWeaponHit(plain) end
eq(chiGiven, 2, "no Inner Fire, no chi")
eq(NSM.ironBody(plain), 1, "no Iron Body timer")
eq(NSM.ironBody(player(3, {[N.subOf(N.spells.iron_body.id)] = {}})), 1 - N.spells.iron_body.reduction, "Iron Body timer")

-- the think: the crit condition and the regen heal follow ChaosClassAuras.value
local auras = {crit = 0.02, regen = 0.01, dodge = 0.03}
ChaosClassAuras.value = function(_, kind) return auras[kind] or 0 end
local speed = {}
ChaosItemMods = {setPlayerAttackSpeed = function(p, src, pct) speed[p:getId()] = {src, pct} end}
local a = player(10, {[N.subOf(N.spells.inner_fire.id)] = {}})
players = {a}
NSM.think()
NSM.think()
eq(#a.conds, 2, "a crit condition each second")
eq(a.conds[1].p[CONDITION_PARAM_SPECIALSKILL_CRITICALHITCHANCE], 2, "2 points of critical chance")
eq(a.healed, 10, "the regen heals once every 2 s: 1% of 1000")
eq(speed[10][2], N.spells.inner_fire.attackSpeed, "Inner Fire sets the attack speed")
a.timers = {}
NSM.think()
eq(speed[10][2], 0, "the attack speed goes back when the buff ends")
eq(ChaosPlayerDefenceSources.dodge.newAuraDodge(a), 3, "Still Mind: 3 points of dodge")

-- 398 on an ordinary monster uses the short stun, not the boss attributes timer.
do
	local loadFile = dofile
	dofile = function() end
	loadFile("data/spells/chaos/monk/nerve_strike.lua")
	dofile = loadFile
	local target = {isMonster = function() return true end, getId = function() return 123 end, getPosition = function() return {} end}
	local caster = {getPlayer = function(self) return self end, getId = function() return 77 end}
	local applied, mark = true, nil
	ChaosSpell = {targetOf = function() return target end, canAttack = function() return true end}
	NewMonkSpell = {spec = function(key) return N.spells[key] end, isBoss = function() return false end,
		stun = function() return applied end, fx = function() end}
	ChaosDebuffIcons = {markCreature = function(...) mark = {...} end}
	ok(onCastSpell(caster, {}), "nerve strike casts")
	ok(mark and mark[1] == 123 and mark[2] == "stun" and mark[3] == N.spells.nerve_strike.stunMs and mark[4] == 77,
		"the applied stun identifies the caster")
	applied, mark = false, nil
	ok(onCastSpell(caster, {}) and not mark, "an immune monster receives no stun icon")
end

print("new_spells_monk_test: " .. checks .. " ok")
