-- Shadow Breath: a dark breath heals you for 6% of your maximum health and 3% more a chi spent.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key shadow_breath. It spends all chi (with no
-- chi it heals without the chi part); x the weapon share (O468: the magic level share), plus a small level and fist part.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	return NewMonkSpell.selfHeal(player, 'shadow_breath')
end
