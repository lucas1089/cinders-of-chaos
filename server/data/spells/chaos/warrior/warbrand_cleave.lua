-- Warbrand Cleave: an X of radius 2 on the target; each monster hit bleeds for 3 s (5% of the hit a second).
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key warbrand_cleave; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

-- the bleed: 3 ticks of a share of the hit, dealt to the monster while the caster may still hit it
local function bleed(pid, tid, lo, hi)
	local p, t = Player(pid), Creature(tid)
	if p and t and t:getHealth() > 0 and ChaosSpell.canAttack(p, t) then
		doTargetCombat(p, t, COMBAT_PHYSICALDAMAGE, -math.floor(lo), -math.floor(hi), CONST_ME_DRAWBLOOD, ORIGIN_SPELL)
	end
end

WarriorLine.post.warbrand_cleave = function(player, target, spec, lo, hi)
	local b = spec.bleed
	for i = 1, b.ticks do
		addEvent(bleed, i * b.tickMs, player:getId(), target:getId(), lo * b.share, hi * b.share)
	end
end

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('warbrand_cleave', creature, variant)
end
