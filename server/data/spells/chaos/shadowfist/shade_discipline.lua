-- Shade Discipline: an aura of 60 s. You and your party within 4 tiles have 2 points more critical chance.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key shade_discipline. The caster holds the timer
-- (sub id ChaosNewSpells.subOf(id)); data/scripts/chaos/new_spells_effects.lua covers the party, data/scripts/chaos/new_spells_monk.lua adds the critical chance.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('shade_discipline')
	NM.timer(player, spec.id, spec.durationMs)
	NM.fx(player:getPosition(), spec.nsfx, "ki_hit_blue")
	return true
end
