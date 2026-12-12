-- Gate of the Iron Heaven: the ultimate of the Iron Sage. A gate of light opens over you: three earth pulses within 3 tiles, the
-- last the strongest, and you and your party within 5 tiles heal 10% of the maximum health (times the weapon share).
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). The heal reads the weapon share of O468. Numbers: data/scripts/chaos/new_spells_monk_config.lua, key gate_of_the_iron_heaven.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('gate_of_the_iron_heaven')
	if not NM.cast('gate_of_the_iron_heaven', creature, variant) then
		return false
	end
	NM.fx(player:getPosition(), spec.gateFx)
	local share = ChaosSpell.weaponShare(player)
	for _, ally in ipairs(NM.party(player, spec.healRadius)) do
		NM.heal(player, ally, (ally:getMaxHealth() * spec.healPct + player:getLevel()) * share)
	end
	return true
end
