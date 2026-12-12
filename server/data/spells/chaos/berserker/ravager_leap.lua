-- Ravager Leap: a leap of up to 4 sqm toward the target (over what blocks the way), then a crater of radius 2 where the Berserker lands.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key ravager_leap.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

local S = ChaosSpellShapes

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('ravager_leap')
	local pos = player:getPosition()
	local target = ChaosSpell.targetOf(variant)
	if target == player then
		target = nil
	end
	local land = {pos.x, pos.y}
	local tpos = target and target:getPosition() or nil
	local dir = tpos and S.dirTo(pos, tpos) or player:getDirection()
	-- the leap stops beside the target when it is nearer than the full length
	local length = spec.length
	if tpos then
		length = math.min(length, math.max(math.abs(tpos.x - pos.x), math.abs(tpos.y - pos.y)) - 1)
	end
	if length >= 1 then
		local _, spot = S.dash(pos.x, pos.y, dir, length, true, function(x, y)
			return not ChaosSpell.isFreeTile(Position(x, y, pos.z))
		end, 0)
		if spot then
			land = spot
			player:teleportTo(Position(land[1], land[2], pos.z))
		end
	end
	local lo, hi = AttackKit.values(player, spec)
	return AttackKit.shapeStep(player:getId(), 'ravager_leap', {tiles = S.disc(land[1], land[2], spec.landRadius), mult = 1},
		pos.z, lo, hi, CONST_ME_HITAREA)
end
