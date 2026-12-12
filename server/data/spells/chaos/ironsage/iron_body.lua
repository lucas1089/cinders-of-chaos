-- Iron Body: a buff of 12 s. You take 15% less damage.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key iron_body. The caster holds the timer
-- (sub id ChaosNewSpells.subOf(id)); data/scripts/chaos/monk_combat.lua takes the damage down.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('iron_body')
	NM.timer(player, spec.id, spec.durationMs)
	NM.fx(player:getPosition(), spec.nsfx, "ki_hit_gold")
	return true
end
