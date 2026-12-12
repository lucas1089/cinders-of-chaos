-- Prayer of Dawn (heal): light falls on you and your party within 3 sqm: each heals 6% of its maximum health + your level x 0.2 + magic level x 3.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key prayerofdawn in
-- data/scripts/chaos/new_spells_templar_config.lua). _newspells.lua NewTemplar.heal.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewTemplar.spec('prayerofdawn')
	if not player or not spec then
		return false
	end
	for _, p in ipairs(NewTemplar.party(player, spec.radius)) do
		NewTemplar.heal(player, p, spec)
	end
	return true
end
