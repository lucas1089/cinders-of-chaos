-- Shared helpers of the new spells of the Monk line (O982 lot 6, docs/NOVAS_MAGIAS.md 8): Monk 391-399, Shadowfist 400-408,
-- Iron Sage 409-417. Numbers: data/scripts/chaos/new_spells_monk_config.lua (ChaosNewSpells.spells[key]).
-- Loaded by each of them with: dofile('data/spells/scripts/chaos/monk/_newspells.lua')
-- The attacks cast through the attack kit (AttackKit.cast: the monk school's strike formula, the weapon share of O468); what a
-- spell adds on top (a finisher's hits, a heal of the damage, the chi of a new shape, a stun) is here. The timers of the auras,
-- buffs and debuffs are CONDITION_ATTRIBUTES with sub id ChaosNewSpells.subOf(id), the state the engine side reads
-- (data/scripts/chaos/new_spells_effects.lua, data/scripts/chaos/new_spells_monk.lua).
dofile('data/spells/scripts/chaos/_monk.lua')
dofile('data/spells/scripts/chaos/_attackkit.lua')
if NewMonkSpell then
	return
end

NewMonkSpell = {}
local NM = NewMonkSpell
local N = ChaosNewSpells
local M = ChaosMonk

function NM.spec(key)
	return N.spells[key]
end

-- the pair 121 art of a new spell (data/lib/chaos_new_spell_fx.lua); below it the fallback effect name (ChaosSpell.fx), or nothing
function NM.fx(pos, name, fallback)
	local door = AttackKit.newFx and AttackKit.newFx()
	if door and name and door.at(pos, name) then
		return true
	end
	if fallback then
		ChaosSpell.fx(pos, fallback, CONST_ME_POFF)
	end
	return false
end

-- a timer of a new spell on a creature (an aura or a buff on the caster, a debuff on a target)
function NM.timer(creature, id, ms)
	MonkSpell.timer(creature, N.subOf(id), ms)
end

function NM.hasTimer(creature, id)
	return MonkSpell.hasTimer(creature, N.subOf(id))
end

-- the caster and the members of its party within `radius` on its floor (alive)
function NM.party(player, radius)
	local list = {}
	local pos = player:getPosition()
	for _, c in ipairs(ChaosSpell.alliesAround(player, pos, radius, false)) do
		local p = c:getPosition()
		if c:isPlayer() and c:getHealth() > 0 and p.z == pos.z and math.max(math.abs(p.x - pos.x), math.abs(p.y - pos.y)) <= radius then
			list[#list + 1] = c
		end
	end
	return list
end

-- the nearest party member within `radius` (not the caster); the caster when there is none
function NM.nearestAlly(player, radius)
	local pos, best, bestD = player:getPosition(), nil, nil
	for _, c in ipairs(NM.party(player, radius)) do
		if c ~= player then
			local p = c:getPosition()
			local d = math.max(math.abs(p.x - pos.x), math.abs(p.y - pos.y))
			if not best or d < bestD or (d == bestD and c:getId() < best:getId()) then
				best, bestD = c, d
			end
		end
	end
	return best or player
end

function NM.heal(player, target, amount, fxName)
	amount = math.floor(amount)
	if amount <= 0 then
		return false
	end
	ChaosSpell.healTarget(player, target, amount, amount, CONST_ME_MAGIC_GREEN)
	NM.fx(target:getPosition(), fxName)
	return true
end

-- a kit cast plus the chi of a shape the kit does not give chi for (the new shapes of spell_shapes_core.lua)
function NM.cast(key, creature, variant)
	local ok = AttackKit.cast(key, creature, variant)
	local spec = NM.spec(key)
	if ok and spec and spec.chi and ChaosSpellShapes.SHAPES[spec.shape] then
		M.addChi(creature:getPlayer(), spec.chi)
	end
	return ok
end

-- min, max of one cast of a spec (the kit's values: the class factor and the weapon share), positive
function NM.values(player, key, chiScale)
	local spec = NM.spec(key)
	return AttackKit.values(player, spec, chiScale)
end

-- `hits` strikes of lo / hits .. hi / hits on the enemies of `tiles` (found again at each strike), `gapMs` apart; the first at once
function NM.strikeTiles(playerId, key, tiles, z, lo, hi, hits, gapMs, fxName, fxFallback)
	local function one(i)
		local player = Player(playerId)
		local spec = NM.spec(key)
		if not player or player:getHealth() <= 0 or not spec then
			return
		end
		for _, t in ipairs(tiles) do
			if i == 1 or t.first then
				NM.fx(Position(t[1], t[2], z), fxName, fxFallback)
			end
		end
		for _, c in ipairs(AttackKit.shapeVictims(player, tiles, z)) do
			AttackKit.hit(player, c, spec, lo / hits, hi / hits, CONST_ME_HITAREA)
		end
	end
	one(1)
	for i = 2, hits do
		addEvent(one, (i - 1) * gapMs, i)
	end
end

-- the chi a heal of the line spends: all of it (0 when there is none; the heal still works, without the chi part)
function NM.spendAll(player)
	local chi = M.getChi(player)
	if chi > 0 then
		M.setChi(player, 0)
	end
	return chi
end

-- a self heal of the line: share of the maximum health + perChi x the chi spent, and the level and fist terms; x the weapon share
-- (O468: the magic level share of a weapon spell)
function NM.selfHeal(player, key)
	local spec = NM.spec(key)
	local chi = NM.spendAll(player)
	local amount = (player:getMaxHealth() * (spec.pct + spec.perChi * chi) + player:getLevel() * spec.perLevel
		+ player:getEffectiveSkillLevel(SKILL_FIST) * spec.perFist) * ChaosSpell.weaponShare(player)
	NM.heal(player, player, amount, spec.nsfx)
	return true
end

-- a stun of a monster, the Iron Palm rule (CONDITION_PARALYZE with ChaosMonk.ids.subId.stun: it stands and cannot attack,
-- monk_combat.lua); no player and no boss (more than 50000 health): nil then
function NM.stun(target, ms)
	if not target or not target:isMonster() or target:getMaxHealth() > 50000 or target:getHealth() <= 0 then
		return false
	end
	if MonkSpell.hasTimer(target, M.ids.subId.stunImmune) then
		return false
	end
	local c = Condition(CONDITION_PARALYZE)
	c:setParameter(CONDITION_PARAM_TICKS, ms)
	c:setParameter(CONDITION_PARAM_SUBID, M.ids.subId.stun)
	c:setFormula(-1, 0, -1, 0)
	if not target:addCondition(c) then
		return false
	end
	MonkSpell.timer(target, M.ids.subId.stunImmune, ms + M.cfg.stun.immuneMs)
	return true
end

function NM.isBoss(target)
	return target and target:isMonster() and target:getMaxHealth() > 50000
end

-- the enemy creatures within `radius` of a position on its floor
function NM.enemiesAround(player, pos, radius)
	local list = {}
	for _, c in ipairs(ChaosSpell.spectators(pos, radius)) do
		local p = c:getPosition()
		if c ~= player and p.z == pos.z and math.max(math.abs(p.x - pos.x), math.abs(p.y - pos.y)) <= radius
				and (ChaosSpell.isEnemy(player, c) or (c:isPlayer() and ChaosSpell.canAttack(player, c))) then
			list[#list + 1] = c
		end
	end
	return list
end
