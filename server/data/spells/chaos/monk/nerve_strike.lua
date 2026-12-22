-- Nerve Strike: blinking points of light on the target's nerves. A monster is stunned for 1 s (it stands and cannot attack);
-- a boss is not stunned: it deals 10% less damage for 4 s instead. A stun holds no player.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). The stun is the Iron Palm rule of monk_combat.lua; the boss debuff is a timer read by
-- data/scripts/chaos/new_spells_effects.lua inside the one debuff cap; players: class_auras_core.lua. Numbers: data/scripts/chaos/new_spells_monk_config.lua, key nerve_strike.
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
	local spec = NM.spec('nerve_strike')
	if NM.isBoss(target) then
		ChaosSpell.debuffTimer(player, target, spec)
	elseif target:isMonster() and NM.stun(target, spec.stunMs) then
		-- The ordinary monster gets only paralysis, no boss timer for the cast hook to read.
		if ChaosDebuffIcons and ChaosDebuffIcons.markCreature then
			ChaosDebuffIcons.markCreature(target:getId(), "stun", spec.stunMs, player:getId())
		end
	end
	NM.fx(target:getPosition(), spec.nsfx, "CONST_ME_STUN")
	return true
end
