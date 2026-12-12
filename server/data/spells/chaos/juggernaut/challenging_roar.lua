-- Challenging Roar: the monsters within 3 sqm turn on the Juggernaut and deal 10% less damage for 6 s.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key challenging_roar.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('challenging_roar')
	-- the debuff timer on each monster round the caster; new_spells_effects.lua enters it in the one cap on the first hit
	WarriorLine.debuffAround(player, spec, function(c)
		doChallengeCreature(player, c)
	end)
	ChaosSpell.fx(player:getPosition(), "blood_ring", CONST_ME_SOUND_RED)
	return true
end
