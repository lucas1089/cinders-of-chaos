-- Magma Spout (drai pyr gor orr, O982 lot 3): magma spouts from the 3 x 3 round the target for 3 s (3 pulses).
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_FIREDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cast('magma_spout', creature, variant)
end
