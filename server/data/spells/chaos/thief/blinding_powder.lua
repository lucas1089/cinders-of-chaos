-- Blinding Powder (debuff): a cloud in a cone 3 tiles deep in front of you; the enemies in it deal 12% less damage for 6 s (all new debuffs together at most -25%).
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key blindingpowder in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on each enemy; new_spells_effects.lua enters it in the cap (axis damageDealt). The cone: the attack kit's wave.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewThief.spec('blindingpowder')
	if not player or not spec then
		return false
	end
	local pos = player:getPosition()
	local dir = player:getDirection()
	local tiles = ChaosAttackKitCore.tiles({shape = 'wave', depth = spec.depth, halfWidth = spec.halfWidth}, pos, dir)
	for _, t in ipairs(tiles) do
		NewThief.fx(Position(t[1], t[2], pos.z), spec.nsfx, CONST_ME_POFF)
	end
	for _, v in ipairs(NewThief.victims(player, tiles, pos.z)) do
		NewThief.timer(v, spec.id, spec.durationMs)
	end
	return true
end
