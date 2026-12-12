-- Inner Fire: a buff of 12 s. Attack speed +12%, and every 4th weapon or fist hit gives a chi.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key inner_fire. The caster holds the timer
-- (sub id ChaosNewSpells.subOf(id)); data/scripts/chaos/new_spells_monk.lua gives the attack speed and the chi.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('inner_fire')
	NM.timer(player, spec.id, spec.durationMs)
	NM.fx(player:getPosition(), spec.nsfx, "aura_burst_red")
	return true
end
