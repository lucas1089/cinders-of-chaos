-- Static Orb (drai zhul rek, O982 lot 3): an orb walks 5 sqm toward the target and arcs into the tiles beside its path (a wave 3 wide).
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ENERGYDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cast('static_orb', creature, variant)
end
