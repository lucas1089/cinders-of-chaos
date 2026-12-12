-- Run from server/: luajit tests/new_spells_warrior_test.lua (CI runs luajit and lua5.3)
-- The Warrior line's new spells (O982 lot 1, docs/NOVAS_MAGIAS.md 8): the 27 rows of new_spells_warrior_config.lua; the line's
-- helpers data/spells/chaos/warrior/_warrior_line.lua on a fake engine (pull and push onto free tiles only, never a boss or a
-- player, the stun that holds no player and slows a boss, the heal that reads level and magic level, the hit wrap); the engine
-- side data/scripts/chaos/new_spells_warrior.lua (Forge Rhythm stacks, Blood Oath, Bloodfeast leech, what a Juggernaut takes);
-- the armour axis of Sunder Cry in the class debuffs (class_auras_core.lua, read by monster_defence.lua).
local checks = 0
local function ok(c, m)
	checks = checks + 1
	if not c then error(m or "check failed", 2) end
end
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end
local function near(a, b, m)
	checks = checks + 1
	if math.abs(a - b) > 1e-6 then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

-- ------------------------------------------------------------------------------------------------ the rows
dofile("data/scripts/chaos/new_spells_config.lua")
local N = ChaosNewSpells
N.spells, N.byId = {}, {}
dofile("data/scripts/chaos/new_spells_warrior_config.lua")
local count, kinds = 0, {}
for id = 256, 282 do
	local s = N.byId[id]
	ok(s, "spell " .. id .. " is registered")
	count = count + 1
	local k = s.kind and (N.AURA_KINDS and N.AURA_KINDS[s.kind] and "aura" or "buff") or (s.axis and "debuff") or
		(s.healShare and "heal") or "attack"
	kinds[k] = (kinds[k] or 0) + 1
	ok(s.name and s.namePt and s.words, id .. ": name, pt-BR name and words")
end
eq(count, 27, "27 spells of the line")
eq(#N.validate(), 0, "the rows are sound")
eq(N.spells.sunder_cry.axis, "armour", "Sunder Cry lowers the armour")
near(N.spells.sunder_cry.value, 0.20, "by 20%")
eq(N.spells.forge_rhythm.maxStacks, 10, "Forge Rhythm stacks up to 10")
near(N.spells.blood_oath.damageBonus, 0.12, "Blood Oath +12%")
near(N.spells.blood_oath.lifeCost, 0.10, "for 10% of the health")

-- ------------------------------------------------------------------------------------------------ a fake engine
CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, CONDITION_PARAM_SUBID, CONDITION_PARAM_TICKS = 1, 2, 3, 4
ORIGIN_MELEE, ORIGIN_RANGED, ORIGIN_SPELL = 1, 2, 3
COMBAT_HEALING, COMBAT_PHYSICALDAMAGE = 128, 1
RETURNVALUE_NOERROR = 0
CONST_ME_SOUND_RED = 1
local blocked = {}
function Position(x, y, z) return {x = x, y = y, z = z} end
local function creature(id, opts)
	opts = opts or {}
	local c = {id = id, pos = Position(opts.x or 100, opts.y or 100, 7), conds = {}, storage = {}, hp = opts.hp or 1000,
		maxHp = opts.maxHp or 1000, level = opts.level or 100, ml = opts.ml or 20, voc = opts.voc or 4, slowed = nil}
	function c:getId() return self.id end
	function c:isPlayer() return opts.player == true end
	function c:isMonster() return opts.player ~= true end
	function c:getPlayer() return self end
	function c:getPosition() return Position(self.pos.x, self.pos.y, self.pos.z) end
	function c:teleportTo(p) self.pos = Position(p.x, p.y, p.z) end
	function c:getHealth() return self.hp end
	function c:getMaxHealth() return self.maxHp end
	function c:getLevel() return self.level end
	function c:getMagicLevel() return self.ml end
	function c:getMaster() return opts.master end
	function c:getType() return {isBoss = function() return opts.boss == true end} end
	function c:getVocation() local v = self.voc; return {getId = function() return v end} end
	function c:getStorageValue(k) return self.storage[k] or -1 end
	function c:setStorageValue(k, v) self.storage[k] = v end
	function c:getCondition(t, i, sub) return self.conds[sub] end
	function c:addCondition(cond) self.conds[cond.sub] = cond end
	function c:registerEvent() end
	return c
end
function Condition()
	local cond = {}
	function cond:setParameter(k, v)
		if k == CONDITION_PARAM_SUBID then self.sub = v elseif k == CONDITION_PARAM_TICKS then self.ticks = v end
	end
	function cond:getTicks() return self.ticks end
	return cond
end
ChaosSpell = {
	isFreeTile = function(p) return not blocked[p.x .. ":" .. p.y] end,
	slow = function(c, ms, share) c.slowed = {ms, share} end,
	fx = function() end,
	healTarget = function(caster, target, lo, hi) target.healed = (lo + hi) / 2 end,
	enemiesAround = function() return {} end,
}
local hits = {}
AttackKit = {hit = function(player, target, spec, lo, hi) hits[#hits + 1] = {spec.key, lo, hi}; return true end}

local realDofile = dofile
dofile = function(path)
	if path == "data/spells/scripts/chaos/_attackkit.lua" then return end
	return realDofile(path)
end
dofile("data/spells/chaos/warrior/_warrior_line.lua")
local W = WarriorLine

-- pull and push
local me = creature(1, {player = true})
local mob = creature(500, {x = 103})
eq(W.shift(mob, me:getPosition(), 2, 1), 2, "a pull moves two tiles")
eq(mob.pos.x, 101, "and stops beside the caster")
eq(W.shift(mob, me:getPosition(), 2, 1), 0, "nothing left to pull")
blocked["103:100"] = true
eq(W.shift(mob, me:getPosition(), 3, -1), 1, "a push stops at a blocked tile")
eq(mob.pos.x, 102, "one tile out")
blocked = {}
local boss = creature(501, {x = 104, boss = true})
eq(W.shift(boss, me:getPosition(), 2, 1), 0, "a boss is never moved")
eq(W.shift(creature(2, {player = true, x = 104}), me:getPosition(), 2, 1), 0, "nor a player")
eq(W.shift(creature(502, {x = 104, master = me}), me:getPosition(), 2, 1), 0, "nor a player's summon")

-- the stun
W.stun(mob, 500)
ok(mob.slowed and mob.slowed[2] == 1 and mob.slowed[1] == 500, "a monster is held")
W.stun(boss, 500)
near(boss.slowed[2], N.BOSS_ROOT_SLOW or 0.30, "a boss is slowed")
local foe = creature(3, {player = true})
W.stun(foe, 500)
eq(foe.slowed, nil, "a player is not held")

-- the heal reads the level and the magic level
local spec = N.spells.field_dressing
local base = W.healAmount(me, spec)
me.level = 200
ok(W.healAmount(me, spec) > base, "the heal moves with the level")
base = W.healAmount(me, spec)
me.ml = 40
ok(W.healAmount(me, spec) > base, "and with the magic level")
me.level, me.ml = 100, 20

-- the hit wrap: pre scales the roll, post runs after the hit
W.pre.test_key = function() return 1.5 end
local ran
W.post.test_key = function(p, t) ran = t end
AttackKit.hit(me, mob, {key = "test_key"}, 10, 20)
local last = hits[#hits]
ok(last[2] == 15 and last[3] == 30, "the pre factor scales the roll")
eq(ran, mob, "the post runs on the target")
W.pre.test_key, W.post.test_key = nil, nil

-- the timer
W.timer(mob, N.spells.sunder_cry)
ok(W.hasTimer(mob, N.spells.sunder_cry), "a debuff timer on the monster")
eq(mob.conds[N.subOf(263)].ticks, N.spells.sunder_cry.durationMs, "for its duration")
dofile = realDofile

-- ------------------------------------------------------------------------------------------------ the engine side
local events = {}
function CreatureEvent(name)
	local e = {name = name}
	function e:type(t) self.t = t end
	function e:register() events[self.name] = self end
	return e
end
EventCallback = {register = function() end}
Chaos = {heal = function(p, n) p.leeched = (p.leeched or 0) + n end}
N.load = function() end
dofile("data/scripts/chaos/new_spells_warrior.lua")
local hit = events.ChaosWarriorLineHit
ok(hit and hit.t == "healthchange", "the hit hook is a healthchange event")

eq(ChaosWarriorLineFactor(me, ORIGIN_MELEE), 1, "no buff: no change")
W.timer(me, N.spells.forge_rhythm)
me:setStorageValue(N.STORAGE.stacks, 0)
for _ = 1, 12 do ChaosWarriorLineFactor(me, ORIGIN_MELEE) end
eq(me:getStorageValue(N.STORAGE.stacks), 10, "Forge Rhythm: ten stacks at most")
near(ChaosWarriorLineFactor(me, ORIGIN_SPELL), 1.10, "ten stacks: +10%")
eq(me:getStorageValue(N.STORAGE.stacks), 10, "a spell hit adds no stack")
me.conds[N.subOf(262)] = nil
eq(ChaosWarriorLineFactor(me, ORIGIN_MELEE), 1, "the timer gone: no bonus")
eq(me:getStorageValue(N.STORAGE.stacks), 0, "and the stacks cleared")
W.timer(me, N.spells.blood_oath)
near(ChaosWarriorLineFactor(me, ORIGIN_SPELL), 1.12, "Blood Oath: +12%")
local p = hit.onHealthChange(mob, me, -100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
eq(p, -112, "the hook scales the hit")
me.conds[N.subOf(280)] = nil
W.timer(me, N.spells.bloodfeast, N.spells.bloodfeast.leechMs)
hit.onHealthChange(mob, me, -100, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_SPELL)
near(me.leeched, 100 * N.spells.bloodfeast.leechShare, "Bloodfeast heals 3% of the hit")
eq(hit.onHealthChange(mob, me, 50, COMBAT_HEALING, 0, 0, ORIGIN_SPELL), 50, "a heal passes")

-- what a Juggernaut takes, as per mille of its maximum health
local jug = creature(4, {player = true, voc = N.classes["Juggernaut"].voc, maxHp = 2000})
events.ChaosWarriorLineTaken.onHealthChange(jug, mob, -200, COMBAT_PHYSICALDAMAGE, -100, 0, ORIGIN_MELEE)
eq(jug:getStorageValue(N.STORAGE.base + 3), 150, "300 of 2000 taken: 150 per mille")
local war = creature(5, {player = true, voc = N.classes["Warrior"].voc})
events.ChaosWarriorLineTaken.onHealthChange(war, mob, -200, COMBAT_PHYSICALDAMAGE, 0, 0, ORIGIN_MELEE)
eq(war:getStorageValue(N.STORAGE.base + 3), -1, "only a Juggernaut counts")

-- ------------------------------------------------------------------------------------------------ the armour axis
dofile("data/scripts/chaos/class_auras_core.lua")
local X = ChaosClassAuras
X.debuffs = {}
X.addDebuff(500, 263, "armour", N.spells.sunder_cry.value, 9000, 1)
near(X.debuffTotal(500, "armour", 1000), 0.20, "Sunder Cry: armour -20%")
eq(X.debuffTotal(500, "armour", 10000), 0, "gone after its time")
local f = io.open("data/scripts/chaos/monster_defence.lua", "r")
local text = f:read("*a")
f:close()
ok(text:find('debuffTotal%(creature:getId%(%), "armour"'), "monster_defence.lua reads the armour axis of the class debuffs")

print("new_spells_warrior_test: " .. checks .. " checks OK")
