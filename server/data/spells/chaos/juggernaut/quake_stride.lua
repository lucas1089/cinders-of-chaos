-- Quake Stride: the ground round the Juggernaut (3x3) quakes three times in 3 s.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key quake_stride; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('quake_stride', creature, variant)
end
