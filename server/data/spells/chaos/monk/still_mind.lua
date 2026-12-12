-- Still Mind: an aura of 60 s. You and your party within 4 tiles dodge 3 points more (one dodge aura counts, the strongest).
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key still_mind. The caster holds the timer
-- (sub id ChaosNewSpells.subOf(id)); data/scripts/chaos/new_spells_effects.lua covers the party, data/scripts/chaos/new_spells_monk.lua adds the dodge.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('still_mind')
	NM.timer(player, spec.id, spec.durationMs)
	NM.fx(player:getPosition(), spec.nsfx, "ki_hit_blue")
	return true
end
