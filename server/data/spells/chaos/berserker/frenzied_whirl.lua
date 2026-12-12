-- Frenzied Whirl: two spins round the Berserker (3x3), 0.4 s apart.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key frenzied_whirl.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('frenzied_whirl', creature, variant)
end
