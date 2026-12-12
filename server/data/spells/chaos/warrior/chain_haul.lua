-- Chain Haul: a spinning chain link thrown at a target within 3 sqm, then the target is hauled 2 sqm toward the warrior.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key chain_haul; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

-- the haul: a monster (never a boss, never a player) pulled onto free tiles toward the caster
WarriorLine.post.chain_haul = function(player, target, spec)
	WarriorLine.shift(target, player:getPosition(), spec.pull, 1)
end

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('chain_haul', creature, variant)
end
