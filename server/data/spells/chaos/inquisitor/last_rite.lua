-- Last Rite: three rings of holy light round the target, radius 1, 3 and 4; a target under 25% of its health takes 50% more (ultimate).
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key lastrite in
-- data/scripts/chaos/new_spells_templar_config.lua). The hit and its shape are the attack kit's; the extras _newspells.lua.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('lastrite', creature, variant)
end
