-- Eclipse Fists: six fists of shadow in a fan: a cone of 2 tiles toward the target, six strikes 0.15 s apart (the damage of
-- the cast shared by them).
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key eclipse_fists.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('eclipse_fists')
	local target = ChaosSpell.targetOf(variant)
	if not target or target == player then
		return ChaosSpell.cancel(player, RETURNVALUE_YOUCANONLYUSEITONCREATURES)
	end
	local pos, tpos = player:getPosition(), target:getPosition()
	if tpos.z ~= pos.z or math.max(math.abs(tpos.x - pos.x), math.abs(tpos.y - pos.y)) > spec.range then
		return ChaosSpell.cancel(player, RETURNVALUE_TOOFARAWAY)
	end
	if not ChaosSpell.canAttack(player, target) then
		return ChaosSpell.cancel(player, RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER)
	end
	local dir = ChaosAttackKitCore.dirTo(pos, tpos)
	local tiles = ChaosAttackKitCore.tiles(spec, pos, dir)
	local lo, hi = NM.values(player, 'eclipse_fists')
	NM.strikeTiles(player:getId(), 'eclipse_fists', tiles, pos.z, lo, hi, spec.hits, spec.gapMs, spec.nsfx, spec.fx)
	return true
end
