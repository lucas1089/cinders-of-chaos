-- The shared parts of the new spells of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8): Templar 418-426, Inquisitor
-- 427-435, Sentinel 436-444. Numbers: data/scripts/chaos/new_spells_templar_config.lua (ChaosNewSpells.spells[key]). The attacks are
-- the attack kit's (_attackkit.lua AttackKit.cast, the Templar school: TemplarSpell.values and the class event); here:
--   * the extras a few attacks add after their hit (selfHeal, burn, execute, stun, taunt, push) and the fire of the two fire
--     attacks, by one wrap of AttackKit.hit that acts only on the specs of this line that name them;
--   * the timers of the auras, buffs and debuffs (sub id ChaosNewSpells.subOf(id): new_spells_effects.lua and templar_combat.lua
--     read them in the scripts state), the control of a debuff (ChaosClassAuras.control: no player held, a boss slowed);
--   * the heals (every one reads the level and the magic level) and the art door with its fallback.
dofile('data/spells/scripts/chaos/_attackkit.lua')
dofile('data/spells/scripts/chaos/_templar.lua')
if not ChaosClassAuras then
	dofile('data/scripts/chaos/class_auras_core.lua')
end
if NewTemplar then
	return
end

NewTemplar = {}
local T = NewTemplar
local N = ChaosNewSpells
local A = AttackKit

-- the bad conditions a cleanse takes, the first one held goes (Purifying Light)
T.BAD = {"CONDITION_POISON", "CONDITION_FIRE", "CONDITION_ENERGY", "CONDITION_BLEEDING", "CONDITION_FREEZING",
	"CONDITION_DAZZLED", "CONDITION_CURSED", "CONDITION_DROWN", "CONDITION_PARALYZE"}

function T.spec(key)
	return N.spells[key]
end

function T.isBoss(creature)
	local ok, boss = pcall(function() return creature:getType():isBoss() end)
	return ok and boss == true
end

-- the effect of a new spell at a tile: the pair 121 art by name, else the engine effect `fallback`
function T.fx(pos, name, fallback)
	local door = name and A.newFx()
	if door and door.at(pos, name) then
		return true
	end
	if fallback then
		pos:sendMagicEffect(fallback)
	end
	return false
end

function T.timer(creature, spellId, ms)
	local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
	c:setParameter(CONDITION_PARAM_SUBID, N.subOf(spellId))
	c:setParameter(CONDITION_PARAM_TICKS, ms)
	creature:addCondition(c)
	return c
end

function T.has(creature, spellId)
	return creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(spellId)) ~= nil
end

-- root / stun / slow on a creature by the one rule of the new spells (no player is held, a boss is slowed)
function T.control(target, kind, value, ms)
	local k, v = ChaosClassAuras.control(kind, value, {player = target:isPlayer(), boss = T.isBoss(target)})
	if not k then
		return false
	end
	if k == "slow" then
		if (v or 0) <= 0 then
			return false
		end
		ChaosSpell.slow(target, ms, v)
	else
		ChaosSpell.slow(target, ms, 0.9) -- held in place: nearly no speed for the moment it lasts
	end
	return true
end

-- ------------------------------------------------------------------------------------------- the attacks' extras
local function mean(lo, hi)
	return (lo + hi) / 2
end

local function burn(player, target, spec, lo, hi)
	local b = spec.burn
	local per = math.floor(b.share * mean(lo, hi))
	if per <= 0 then
		return
	end
	local c = Condition(CONDITION_FIRE)
	c:setParameter(CONDITION_PARAM_OWNER, player:getId())
	c:setParameter(CONDITION_PARAM_DELAYED, true)
	c:addDamage(b.ticks, b.tickMs, -per)
	target:addCondition(c)
end

local function push(player, target, tiles)
	if target:isPlayer() or T.isBoss(target) then
		return
	end
	local from, at = player:getPosition(), target:getPosition()
	local dx = at.x > from.x and 1 or (at.x < from.x and -1 or 0)
	local dy = at.y > from.y and 1 or (at.y < from.y and -1 or 0)
	for _ = 1, tiles do
		local nextPos = Position(at.x + dx, at.y + dy, at.z)
		if not ChaosSpell.isFreeTile(nextPos) then
			return
		end
		target:teleportTo(nextPos, true)
		at = nextPos
	end
end

-- a Templar-school hit of a fire attack: the fire is dealt as fire, with the class event so the line's rules see it
local function fireHit(player, target, lo, hi, effect)
	if not ChaosSpell.canAttack(player, target) then
		return false
	end
	target:registerEvent("ChaosTemplarCombat")
	return doTargetCombat(player, target, COMBAT_FIREDAMAGE, -math.floor(lo), -math.floor(hi),
		effect == CONST_ME_HOLYDAMAGE and CONST_ME_FIREATTACK or effect, ORIGIN_SPELL)
end

T.EXTRA = {selfHeal = true, burn = true, execute = true, stun = true, taunt = true, push = true}

function T.hasExtras(spec)
	if not spec or not spec.key or not N.spells[spec.key] or spec.id < 418 or spec.id > 444 then
		return false
	end
	if spec.school == "templar" and spec.ctype == "fire" then
		return true
	end
	for k in pairs(T.EXTRA) do
		if spec[k] then
			return true
		end
	end
	return false
end

if not A.templarWrapped then
	A.templarWrapped = true
	local base = A.hit
	A.hit = function(player, target, spec, lo, hi, effect)
		if not T.hasExtras(spec) then
			return base(player, target, spec, lo, hi, effect)
		end
		local x = spec.execute
		if x and target:getMaxHealth() > 0 and target:getHealth() * 100 < target:getMaxHealth() * x.hp then
			lo, hi = lo * x.mult, hi * x.mult
		end
		local ok
		if spec.ctype == "fire" then
			ok = fireHit(player, target, lo, hi, effect)
		else
			ok = base(player, target, spec, lo, hi, effect)
		end
		if not ok or target:getHealth() <= 0 then
			return ok
		end
		if spec.burn then
			burn(player, target, spec, lo, hi)
		end
		if spec.selfHeal then
			local v = math.floor(spec.selfHeal * mean(lo, hi))
			if v > 0 then
				ChaosSpell.healTarget(player, player, v, v, CONST_ME_NONE)
			end
		end
		if spec.stun then
			T.control(target, "stun", 1, spec.stun)
		end
		if spec.taunt and target:isMonster() then
			doChallengeCreature(player, target)
		end
		if spec.push then
			push(player, target, spec.push)
		end
		return ok
	end
end

-- ----------------------------------------------------------------------------------------------- support spells
-- a timer on the caster (an aura or a buff) and its art
function T.selfTimer(creature, key, fallback)
	local player = creature:getPlayer()
	local spec = T.spec(key)
	if not player or not spec then
		return false
	end
	T.timer(player, spec.id, spec.durationMs)
	T.fx(player:getPosition(), spec.nsfx, fallback)
	return true
end

-- a debuff round the caster: the timer on each enemy in spec.radius (new_spells_effects.lua enters it in the cap), its art, and
-- `extra(enemy)` for the line's control (a slow, a root)
function T.debuffAround(creature, key, extra)
	local player = creature:getPlayer()
	local spec = T.spec(key)
	if not player or not spec then
		return false
	end
	local pos = player:getPosition()
	local any = false
	for _, c in ipairs(ChaosSpell.enemiesAround(player, pos, spec.radius)) do
		if c ~= player and (not c:isPlayer() or ChaosSpell.canAttack(player, c)) then
			ChaosSpell.debuffTimer(player, c, spec)
			c:registerEvent("ChaosNewSpellsHealth")
			c:registerEvent("ChaosTemplarCombat")
			T.fx(c:getPosition(), spec.nsfx, CONST_ME_HOLYDAMAGE)
			if extra then
				extra(c, spec)
			end
			any = true
		end
	end
	if not any then
		T.fx(pos, spec.nsfx, CONST_ME_HOLYAREA)
	end
	return true
end

-- ------------------------------------------------------------------------------------------------------- heals
-- the heal of a heal row on `target`: target's max health x healPct + the caster's level x healLevel + magic level x healMl
function T.healAmount(player, target, spec)
	return math.floor(target:getMaxHealth() * (spec.healPct or 0) + player:getLevel() * (spec.healLevel or 0)
		+ player:getMagicLevel() * (spec.healMl or 0))
end

function T.heal(player, target, spec)
	local v = T.healAmount(player, target, spec)
	local drawn = T.fx(target:getPosition(), spec.nsfx, nil)
	ChaosSpell.healTarget(player, target, v * 0.95, v * 1.05, drawn and CONST_ME_NONE or CONST_ME_MAGIC_BLUE)
	return v
end

-- the caster and the members of its party within spec.radius
function T.party(player, radius)
	local list = {player}
	for _, ally in ipairs(ChaosSpell.alliesAround(player, player:getPosition(), radius, false)) do
		if ally ~= player and ally:isPlayer() then
			list[#list + 1] = ally
		end
	end
	return list
end

-- the first bad condition a creature holds goes; true when one went
function T.cleanseOne(creature)
	for _, name in ipairs(T.BAD) do
		local c = rawget(_G, name)
		if c and creature:getCondition(c) then
			creature:removeCondition(c)
			return true
		end
	end
	return false
end

return T
