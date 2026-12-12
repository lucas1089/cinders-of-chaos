-- Frost Lattice (drai hyr xir, O982 lot 3): a cross of frost of arm 2 on the target; crystals fall on its tiles.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ICEDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cast('frost_lattice', creature, variant)
end
