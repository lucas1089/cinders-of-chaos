-- Backstab Rush: your shadow rushes up to 3 tiles to the target and cuts everything on the way; you stay where you are.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8): the numbers and the shape are in
-- data/scripts/chaos/new_spells_thief_config.lua (key backstabrush), the cast is the attack kit's (_attackkit.lua).
dofile('data/spells/scripts/chaos/_attackkit.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('backstabrush', creature, variant)
end
