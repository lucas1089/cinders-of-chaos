-- Wall of Dawn: a wall of light 7 tiles wide rises one tile in front of you and pulses 3 times (ultimate).
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key wallofdawn in
-- data/scripts/chaos/new_spells_templar_config.lua). The pulses are the spec's phases, each dealt on the wall's tiles by AttackKit.shapeStep.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

local DIRS = {[0] = {0, -1}, [1] = {1, 0}, [2] = {0, 1}, [3] = {-1, 0}}

-- the tiles of the wall: `width` tiles across the facing, one tile in front of the caster
function NewTemplar.wallTiles(pos, dir, width)
	local d = DIRS[dir] or DIRS[2]
	local fx, fy = pos.x + d[1], pos.y + d[2]
	local half = math.floor(width / 2)
	local tiles = {}
	local px, py = math.abs(d[2]), math.abs(d[1]) -- across the facing
	for k = -half, half do
		tiles[#tiles + 1] = {fx + k * px, fy + k * py}
	end
	return tiles
end

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewTemplar.spec('wallofdawn')
	if not player or not spec then
		return false
	end
	local pos = player:getPosition()
	local tiles = NewTemplar.wallTiles(pos, player:getDirection(), spec.wall)
	local lo, hi = AttackKit.values(player, spec)
	for _, ph in ipairs(spec.phases) do
		local step = {atMs = ph.atMs, tiles = tiles, mult = ph.mult}
		if ph.atMs <= 0 then
			AttackKit.shapeStep(player:getId(), 'wallofdawn', step, pos.z, lo, hi, CONST_ME_HOLYDAMAGE)
		else
			addEvent(AttackKit.shapeStep, ph.atMs, player:getId(), 'wallofdawn', step, pos.z, lo, hi, CONST_ME_HOLYDAMAGE)
		end
	end
	return true
end
