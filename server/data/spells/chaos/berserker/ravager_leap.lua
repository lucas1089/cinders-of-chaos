-- Ravager Leap: a leap of up to 4 sqm toward the target (over what blocks the way), then a crater of radius 2 where the Berserker lands.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key ravager_leap.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

local S = ChaosSpellShapes

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	if CONDITION_ROOT and player.getCondition and player:getCondition(CONDITION_ROOT) then
		return ChaosSpell.cancel(player)
	end
	local spec = WarriorLine.spec('ravager_leap')
	local pos = player:getPosition()
	local target = ChaosSpell.targetOf(variant)
	if target == player or (target and not ChaosSpell.canAttack(player, target)) then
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
		end, 0, function(x, y)
			local p = Position(x, y, pos.z)
			if pos.isSightClear and not pos:isSightClear(p, true) then
				return true
			end
			if Tile then
				local tile = Tile(p)
				if not tile or not tile:getGround() then
					return true
				end
				if (tile:hasFlag(TILESTATE_BLOCKSOLID) and not tile:getTopCreature())
					or (TILESTATE_BLOCKPROJECTILE and tile:hasFlag(TILESTATE_BLOCKPROJECTILE)) then
					return true
				end
			end
			return false
		end)
		if spot then
			local dest = Position(spot[1], spot[2], pos.z)
			if not pos.isSightClear or pos:isSightClear(dest, true) then
				land = spot
				player:teleportTo(dest)
			end
		end
	end
	local lo, hi = AttackKit.values(player, spec)
	return AttackKit.shapeStep(player:getId(), 'ravager_leap', {tiles = S.disc(land[1], land[2], spec.landRadius), mult = 1},
		pos.z, lo, hi, CONST_ME_HITAREA)
end
