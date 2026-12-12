-- False Floor (drai nir grund, O982 lot 3): a false floor of 3 x 3 under the target for 3 s: it hurts and slows.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_DEATHDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.falseFloor(creature, variant)
end
