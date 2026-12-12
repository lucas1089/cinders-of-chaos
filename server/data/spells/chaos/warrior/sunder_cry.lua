-- Sunder Cry: for 8 s the monsters within 3 sqm lose 20% of their flat armour (the one debuff cap, docs/NOVAS_MAGIAS.md 5).
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key sunder_cry.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('sunder_cry')
	-- the debuff timer on each monster round the caster; new_spells_effects.lua enters it in the one cap on the first hit
	WarriorLine.debuffAround(player, spec)
	ChaosSpell.fx(player:getPosition(), "blood_ring", CONST_ME_SOUND_RED)
	return true
end
