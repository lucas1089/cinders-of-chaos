-- Last Rampage: five slashes in 2.5 s round the Berserker, each wider than the last (radius 1, 1, 2, 2, 3). The ultimate of the Berserker.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key last_rampage.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('last_rampage', creature, variant)
end
