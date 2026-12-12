-- Cataclysm Rain (drai zar pyr doma, O982 lot 3): ten meteors fall in 3 s on the disc of radius 4 round the target, each warned before it lands.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_FIREDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cataclysm(creature, variant)
end
