-- Purifying Light (heal): you heal 8% of your maximum health + level x 0.1 + magic level x 2, and you and your party within 3 sqm each lose one bad condition.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key purifyinglight in
-- data/scripts/chaos/new_spells_templar_config.lua). _newspells.lua NewTemplar.heal and cleanseOne.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewTemplar.spec('purifyinglight')
	if not player or not spec then
		return false
	end
	NewTemplar.heal(player, player, spec)
	for _, p in ipairs(NewTemplar.party(player, spec.radius)) do
		NewTemplar.cleanseOne(p)
	end
	return true
end
