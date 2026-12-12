-- Field Dressing: heals 6% of the maximum health + level / 5 + magic level x 2, then 1% a second for 6 s.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key field_dressing.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

local function regen(pid, amount)
	local p = Player(pid)
	if p and p:getHealth() > 0 then
		WarriorLine.heal(p, amount, CONST_ME_NONE)
	end
end

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('field_dressing')
	WarriorLine.heal(player, WarriorLine.healAmount(player, spec), CONST_ME_MAGIC_GREEN)
	local tick = WarriorLine.healAmount(player, spec, spec.regenShare) / 2
	for i = 1, spec.regenTicks do
		addEvent(regen, i * spec.regenMs, player:getId(), tick)
	end
	WarriorLine.fx(player:getPosition(), spec, "healing_bloom", CONST_ME_MAGIC_GREEN)
	return true
end
