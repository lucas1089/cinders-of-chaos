-- Censer Flare: the censer bursts in fire round you (radius 1); the enemies hit burn for 3 s.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key censerflare in
-- data/scripts/chaos/new_spells_templar_config.lua). The hit and its shape are the attack kit's; the extras _newspells.lua.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('censerflare', creature, variant)
end
