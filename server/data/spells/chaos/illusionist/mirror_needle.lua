-- Mirror Needle (kah spek sag, O982 lot 3): a needle of glass; a mirror copy repeats half of it on the monster nearest the target.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ENERGYDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.mirrorNeedle(creature, variant)
end
