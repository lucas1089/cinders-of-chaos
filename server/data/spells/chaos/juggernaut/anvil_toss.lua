-- Anvil Toss: an anvil thrown at a target within 3 sqm; it stuns the monster for 0.5 s (a boss is slowed, a player is not held).
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key anvil_toss; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

WarriorLine.post.anvil_toss = function(player, target, spec)
	WarriorLine.stun(target, spec.stunMs)
end

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('anvil_toss', creature, variant)
end
