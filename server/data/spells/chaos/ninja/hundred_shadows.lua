-- Hundred Shadows (ultimate): shadows strike the target 10 times in 2 s; each strike may be a critical hit (20%, x1.5).
--
-- A new spell of the Ninja (O982 lot 4; key hundredshadows in new_spells_thief_config.lua): each strike is a tenth of the kit hit
-- (AttackKit.values, AttackKit.hit: the weapon share and the class factor apply); a strike finds the target where it stands, and
-- stops when the target or the caster is gone or out of sight.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

local function strike(playerId, targetId, n, lo, hi)
	local player, target = Player(playerId), Creature(targetId)
	if not player or not target or player:getHealth() <= 0 or target:getHealth() <= 0 then
		return
	end
	local spec = NewThief.spec('hundredshadows')
	local pos, tpos = player:getPosition(), target:getPosition()
	if pos.z ~= tpos.z or math.max(math.abs(pos.x - tpos.x), math.abs(pos.y - tpos.y)) > 7 then
		return
	end
	local m = 1 / spec.hits
	if math.random() < spec.crit.chance then
		-- Killing Intent (352): critical hits deal 25% more while its timer is up
		local intent = NewThief.spec('killingintent')
		m = m * (1 + (spec.crit.mult - 1) * ((intent and NewThief.has(player, intent.id)) and (1 + intent.critDamage) or 1))
		if ChaosCombatFx and ChaosCombatFx.crit then
			ChaosCombatFx.crit(tpos, playerId)
		end
	end
	-- the strike's effect is sent here (the new art, else the kit's shadow smoke, which a Form's element turns), so the hit
	-- itself sends none
	if not NewThief.fx(tpos, spec.nsfx, nil) then
		ChaosSpell.fx(tpos, spec.fx, CONST_ME_MORTAREA)
	end
	AttackKit.hit(player, target, spec, lo * m, hi * m, CONST_ME_NONE)
	if n < spec.hits then
		addEvent(strike, spec.hitMs, playerId, targetId, n + 1, lo, hi)
	end
end

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewThief.spec('hundredshadows')
	if not player or not spec then
		return false
	end
	local target = NewThief.target(player, variant)
	if not target then
		return false
	end
	local lo, hi = AttackKit.values(player, spec)
	strike(player:getId(), target:getId(), 1, lo, hi)
	return true
end
