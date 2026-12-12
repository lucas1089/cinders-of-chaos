-- Final Bow (ultimate): you sheathe the blade for 1 s, then one huge cut through the target and the 3 tiles behind it.
--
-- A new spell of the Samurai (O982 lot 4; key finalbow in new_spells_thief_config.lua): the warning on the caster at once, the cut
-- at spec.sheatheMs through AttackKit.shapeStep (the enemies on the tiles then take the kit hit).
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewThief.spec('finalbow')
	if not player or not spec then
		return false
	end
	local target = NewThief.target(player, variant)
	if not target then
		return false
	end
	local pos, tpos = player:getPosition(), target:getPosition()
	local dir = ChaosSpellShapes.dirTo(pos, tpos)
	local s = ChaosSpellShapes.STEP[dir]
	local tiles = {{tpos.x, tpos.y}}
	for i = 1, spec.behind do
		tiles[#tiles + 1] = {tpos.x + s[1] * i, tpos.y + s[2] * i}
	end
	local lo, hi = AttackKit.values(player, spec)
	NewThief.fx(pos, spec.nswarn, CONST_ME_BLOCKHIT)
	addEvent(AttackKit.shapeStep, spec.sheatheMs, player:getId(), 'finalbow', {atMs = spec.sheatheMs, tiles = tiles, mult = 1},
		tpos.z, lo, hi, CONST_ME_DRAWBLOOD)
	return true
end
