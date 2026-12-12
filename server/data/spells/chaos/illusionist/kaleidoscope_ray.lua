-- Kaleidoscope Ray (drai spek lyss, O982 lot 3): a ray of 6 tiles that bends to keep on the target.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ENERGYDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cast('kaleidoscope_ray', creature, variant)
end
