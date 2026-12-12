-- Sanctuary Quake: the golden ground round you (radius 3) cracks: a holy blast 0.8 s after the cast and a second one 0.8 s later.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key sanctuaryquake in
-- data/scripts/chaos/new_spells_templar_config.lua). The first blast is the kit's delayed shape; the second the same step again after spec.repulse ms.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

local S = ChaosSpellShapes

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player or not AttackKit.cast('sanctuaryquake', creature, variant) then
		return false
	end
	local spec = NewTemplar.spec('sanctuaryquake')
	local pos = player:getPosition()
	local lo, hi = AttackKit.values(player, spec)
	for _, step in ipairs(S.timeline(spec, {origin = pos, dir = player:getDirection(), rng = math.random})) do
		if not step.warn then
			addEvent(AttackKit.shapeStep, step.atMs + spec.repulse, player:getId(), 'sanctuaryquake', step, pos.z, lo, hi,
				CONST_ME_HOLYDAMAGE)
		end
	end
	return true
end
