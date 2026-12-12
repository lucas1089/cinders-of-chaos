-- Mantra of Flowing Chi: an aura of 60 s. You and your party within 4 tiles heal 1% of the maximum health every 2 s.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key mantra_of_flowing_chi. The caster holds the timer
-- (sub id ChaosNewSpells.subOf(id)); data/scripts/chaos/new_spells_effects.lua covers the party, data/scripts/chaos/new_spells_monk.lua heals.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('mantra_of_flowing_chi')
	NM.timer(player, spec.id, spec.durationMs)
	NM.fx(player:getPosition(), spec.nsfx, "ki_hit_gold")
	return true
end
