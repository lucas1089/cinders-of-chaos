-- Hailstorm Spiral (drai hyr spir, O982 lot 3): hail falls in a spiral from the target out to radius 3 in a second, every tile once.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ICEDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.hailstorm(creature, variant)
end
