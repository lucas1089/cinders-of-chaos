-- Weave Rupture (drai riv orr, O982 lot 3): a rune under the target; 1.2 s later a blast of radius 2 in the element of your last Mystic line attack (fire, ice or energy).
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_FIREDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.rupture(creature, variant)
end
