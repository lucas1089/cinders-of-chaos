-- Dawn Seal: a seal of dawn opens under the target (radius 2) and bursts in holy light 1 s later.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key dawnseal in
-- data/scripts/chaos/new_spells_templar_config.lua). The hit and its shape are the attack kit's; the extras _newspells.lua.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('dawnseal', creature, variant)
end
