-- Ember Darts (kah pyr rek, O982 lot 3): three ember darts: the target, then up to 2 more within 3 sqm (each x 0.75 of the one before).
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_FIREDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cast('ember_darts', creature, variant)
end
