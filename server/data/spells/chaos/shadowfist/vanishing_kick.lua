-- Vanishing Kick: you vanish in a short smoke and kick from behind: a leap of 3 tiles through the target next to you, landing
-- behind it; the target and the tile behind it are hit (a line of 2 behind where you stood). Builds 1 chi.
-- With no free tile to land on (a wall or a crowd behind the target) the kick lands where you stand: the same two tiles are hit
-- and you do not move, so the cooldown is not lost to the room behind the target.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key vanishing_kick.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

local KEY = 'vanishing_kick'

-- the kick in place: the target's tile and the one behind it, toward the target
local function kickInPlace(player, target, spec)
	local S = ChaosSpellShapes
	local pos, tpos = player:getPosition(), target:getPosition()
	local dir = S.dirTo(pos, tpos)
	local step = S.STEP[dir] or S.STEP[2]
	local tiles = {{tpos.x, tpos.y}, {tpos.x + step[1], tpos.y + step[2]}}
	local lo, hi = NewMonkSpell.values(player, KEY)
	for _, t in ipairs(tiles) do
		NewMonkSpell.fx(Position(t[1], t[2], pos.z), spec.nsfx, spec.fx)
	end
	for _, c in ipairs(AttackKit.shapeVictims(player, tiles, pos.z)) do
		AttackKit.hit(player, c, spec, lo, hi, CONST_ME_POFF)
	end
	ChaosMonk.addChi(player, spec.chi)
	return true
end

-- true when the leap finds no tile to land on (ChaosSpellShapes.dash, the shape's own rule)
local function noLanding(player, target, spec)
	local S = ChaosSpellShapes
	local pos, tpos = player:getPosition(), target:getPosition()
	local _, land = S.dash(pos.x, pos.y, S.dirTo(pos, tpos), spec.length, spec.leap, function(x, y)
		return not ChaosSpell.isFreeTile(Position(x, y, pos.z))
	end, spec.width)
	return land == nil
end

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	local spec = NM.spec(KEY)
	if not player or not spec then
		return false
	end
	local target = ChaosSpell.targetOf(variant)
	if target and target ~= player then
		local pos, tpos = player:getPosition(), target:getPosition()
		if tpos.z == pos.z and math.max(math.abs(tpos.x - pos.x), math.abs(tpos.y - pos.y)) <= spec.range
			and ChaosSpell.canAttack(player, target) and noLanding(player, target, spec) then
			NM.fx(pos, spec.smokeFx, "CONST_ME_POFF")
			return kickInPlace(player, target, spec)
		end
	end
	local from = creature:getPosition()
	local ok = NM.cast(KEY, creature, variant)
	if ok then
		NM.fx(from, spec.smokeFx, "CONST_ME_POFF")
	end
	return ok
end
