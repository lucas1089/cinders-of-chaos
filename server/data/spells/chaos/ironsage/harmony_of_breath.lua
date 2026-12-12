-- Harmony of Breath: the strong group heal of the Iron Sage. You and every party member within 5 tiles heal (level x 1.5 + fist
-- x 14) x the weapon share; green breaths rise from each of them.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). The weapon share is the magic level share of O468. Numbers: data/scripts/chaos/new_spells_monk_config.lua, key harmony_of_breath.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('harmony_of_breath')
	local amount = (player:getLevel() * spec.perLevel + player:getEffectiveSkillLevel(SKILL_FIST) * spec.perFist)
		* ChaosSpell.weaponShare(player)
	for _, ally in ipairs(NM.party(player, spec.radius)) do
		NM.heal(player, ally, amount, spec.nsfx)
	end
	return true
end
