-- Sealing Palm: an iron seal on the target: it deals 15% less damage for 8 s.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key sealing_palm. The target holds the timer
-- (sub id ChaosNewSpells.subOf(id)); data/scripts/chaos/new_spells_effects.lua reads it on its hits (the one debuff cap,
-- class_auras_core.lua: at most -25% damage dealt together; half between players).
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local target = ChaosSpell.targetOf(variant)
	if not target or target == player or not ChaosSpell.canAttack(player, target) then
		return ChaosSpell.cancel(player, RETURNVALUE_YOUCANONLYUSEITONCREATURES)
	end
	local spec = NM.spec('sealing_palm')
	ChaosSpell.debuffTimer(player, target, spec)
	NM.fx(target:getPosition(), spec.nsfx, "CONST_ME_MAGIC_RED")
	return true
end
