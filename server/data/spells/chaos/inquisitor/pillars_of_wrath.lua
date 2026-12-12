-- Pillars of Wrath: five pillars of light rise in a cross of arm 2 round the target.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key pillarsofwrath in
-- data/scripts/chaos/new_spells_templar_config.lua). The hit and its shape are the attack kit's; the extras _newspells.lua.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('pillarsofwrath', creature, variant)
end
