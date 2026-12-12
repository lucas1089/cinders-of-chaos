-- Elemental Convergence (drai pyr hyr zhul, O982 lot 3): three bolts, fire, ice and energy, meet on the target: a burst of radius 2.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_FIREDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.convergence(creature, variant)
end
