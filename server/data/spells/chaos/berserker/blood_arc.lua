-- Blood Arc: a crimson arc 3 wide and 3 deep; up to 30% more as the Berserker's health runs low.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key blood_arc.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

WarriorLine.pre.blood_arc = function(player, target, spec)
	local max = math.max(1, player:getMaxHealth())
	return 1 + spec.lowLifeBonus * math.max(0, 1 - player:getHealth() / max)
end

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('blood_arc', creature, variant)
end
