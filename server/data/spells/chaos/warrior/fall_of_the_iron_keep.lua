-- Fall of the Iron Keep: three rings of rubble round the warrior, radius 1, 2 and 3, every 0.5 s. The ultimate of the Warrior.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key fall_of_the_iron_keep; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('fall_of_the_iron_keep', creature, variant)
end
