-- Siege Ram: a cone 3 sqm deep in front of the warrior; each monster hit is pushed back 1 sqm.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key siege_ram; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

WarriorLine.post.siege_ram = function(player, target, spec)
	WarriorLine.shift(target, player:getPosition(), spec.push, -1)
end

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('siege_ram', creature, variant)
end
