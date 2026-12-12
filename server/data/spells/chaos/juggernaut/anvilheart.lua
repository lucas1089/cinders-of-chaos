-- Anvilheart: for 12 s the Juggernaut's shielding is 25% higher and no spell of the line pushes it.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key anvilheart.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('anvilheart')
	local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
	c:setParameter(CONDITION_PARAM_SUBID, ChaosNewSpells.subOf(spec.id))
	c:setParameter(CONDITION_PARAM_TICKS, spec.durationMs)
	c:setParameter(CONDITION_PARAM_SKILL_SHIELDPERCENT, spec.shieldPercent)
	c:setParameter(CONDITION_PARAM_BUFF_SPELL, true)
	player:addCondition(c)
	WarriorLine.fx(player:getPosition(), spec, "aura_burst_gold", CONST_ME_MAGIC_BLUE)
	return true
end
