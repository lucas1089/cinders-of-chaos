-- Thunder Cage (drai zhul mur, O982 lot 3): a cage of lightning of radius 2 on the target that strikes inside it 3 times in 3 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ENERGYDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cast('thunder_cage', creature, variant)
end
