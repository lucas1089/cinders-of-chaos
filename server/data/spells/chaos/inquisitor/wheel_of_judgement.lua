-- Wheel of Judgement: a wheel of light rolls 5 sqm in a line toward the target; holy damage on every enemy of the line.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key wheelofjudgement in
-- data/scripts/chaos/new_spells_templar_config.lua). The hit and its shape are the attack kit's; the extras _newspells.lua.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('wheelofjudgement', creature, variant)
end
