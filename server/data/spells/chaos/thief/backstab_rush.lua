-- Backstab Rush: rush up to 3 tiles toward the target, over it, and cut everything on the way; you land at its back.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8): the numbers and the shape are in
-- data/scripts/chaos/new_spells_thief_config.lua (key backstabrush), the cast is the attack kit's (_attackkit.lua).
dofile('data/spells/scripts/chaos/_attackkit.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('backstabrush', creature, variant)
end
