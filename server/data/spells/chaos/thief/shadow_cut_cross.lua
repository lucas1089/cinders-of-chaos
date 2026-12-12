-- Shadow Cut Cross: an X of shadow cuts round you, arms of 2 tiles; death damage from your blade.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8): the numbers and the shape are in
-- data/scripts/chaos/new_spells_thief_config.lua (key shadowcutcross), the cast is the attack kit's (_attackkit.lua).
dofile('data/spells/scripts/chaos/_attackkit.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('shadowcutcross', creature, variant)
end
