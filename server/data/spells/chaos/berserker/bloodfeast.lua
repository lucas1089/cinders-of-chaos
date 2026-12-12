-- Bloodfeast: heals 4% of the maximum health + level / 5 + magic level x 2; for 4 s each hit heals 3% of the damage it deals.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key bloodfeast.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('bloodfeast')
	WarriorLine.heal(player, WarriorLine.healAmount(player, spec), CONST_ME_DRAWBLOOD)
	-- the leech window, read by data/scripts/chaos/new_spells_warrior.lua on the Berserker's hits
	WarriorLine.timer(player, spec, spec.leechMs)
	WarriorLine.fx(player:getPosition(), spec, "blood_rune", CONST_ME_DRAWBLOOD)
	return true
end
