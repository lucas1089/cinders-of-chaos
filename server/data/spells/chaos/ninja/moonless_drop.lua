-- Moonless Drop: you leap into the dark; 0.6 s later you fall on the target and everything round it (radius 1).
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8): the numbers and the shape are in
-- data/scripts/chaos/new_spells_thief_config.lua (key moonlessdrop), the cast is the attack kit's (_attackkit.lua).
dofile('data/spells/scripts/chaos/_attackkit.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('moonlessdrop', creature, variant)
end
