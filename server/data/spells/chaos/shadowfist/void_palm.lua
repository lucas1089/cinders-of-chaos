-- Void Palm: the ultimate of the Shadowfist. A palm at the target next to you makes it implode: the monsters 2 tiles from it are
-- pulled in next to it (no boss, no player), then two death pulses on it and the tiles round it; the void sways upward.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key void_palm.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

local function pull(player, target, radius)
	local NM = NewMonkSpell
	local t = target:getPosition()
	for _, c in ipairs(NM.enemiesAround(player, t, radius)) do
		local p = c:getPosition()
		if c ~= target and c:isMonster() and not NM.isBoss(c) and math.max(math.abs(p.x - t.x), math.abs(p.y - t.y)) == radius then
			local sx = p.x > t.x and 1 or (p.x < t.x and -1 or 0)
			local sy = p.y > t.y and 1 or (p.y < t.y and -1 or 0)
			local to = Position(t.x + sx, t.y + sy, t.z)
			if ChaosSpell.isFreeTile(to) then
				c:teleportTo(to, true)
			end
		end
	end
end

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('void_palm')
	local target = MonkSpell.meleeTarget(player, variant)
	if not target then
		return false
	end
	pull(player, target, spec.pullRadius)
	NM.fx(target:getPosition(), spec.voidFx)
	return NM.cast('void_palm', creature, variant)
end
