-- Hall of Endless Reflections (drai zar spek riv, O982 lot 3): six images round the target strike radius 1 one after another.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ENERGYDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cast('hall_of_reflections', creature, variant)
end
