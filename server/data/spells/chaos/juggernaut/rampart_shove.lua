-- Rampart Shove: a wall of shields 3 wide and 2 deep; each monster hit is pushed back 1 sqm and turns on the Juggernaut.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key rampart_shove; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

WarriorLine.post.rampart_shove = function(player, target, spec)
	WarriorLine.shift(target, player:getPosition(), spec.push, -1)
	if target:isMonster() then
		doChallengeCreature(player, target)
	end
end

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('rampart_shove', creature, variant)
end
