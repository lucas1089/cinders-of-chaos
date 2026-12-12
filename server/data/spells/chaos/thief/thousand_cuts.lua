-- Thousand Cuts (ultimate): your blade jumps between up to 6 enemies within 4 tiles of each other and cuts each one.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8): the numbers and the shape are in
-- data/scripts/chaos/new_spells_thief_config.lua (key thousandcuts), the cast is the attack kit's (_attackkit.lua).
dofile('data/spells/scripts/chaos/_attackkit.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('thousandcuts', creature, variant)
end
