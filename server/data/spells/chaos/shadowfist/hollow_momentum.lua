-- Hollow Momentum: a buff of 10 s. Every finisher gives a chi back.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key hollow_momentum. The caster holds the timer
-- (sub id ChaosNewSpells.subOf(id)); MonkSpell.finisher (data/spells/chaos/_monk.lua) gives it.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('hollow_momentum')
	NM.timer(player, spec.id, spec.durationMs)
	NM.fx(player:getPosition(), spec.nsfx, "ki_hit_blue")
	return true
end
