-- Blood Oath: pay 10% of the current health; for 15 s the Berserker's damage is 12% higher.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key blood_oath.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('blood_oath')
	local cost = math.floor(player:getHealth() * spec.lifeCost)
	if cost > 0 and cost < player:getHealth() then
		doTargetCombatHealth(0, player, COMBAT_UNDEFINEDDAMAGE, -cost, -cost, CONST_ME_DRAWBLOOD)
	end
	WarriorLine.timer(player, spec, spec.durationMs)
	WarriorLine.fx(player:getPosition(), spec, "blood_rune", CONST_ME_DRAWBLOOD)
	return true
end
