-- Forge Rhythm: for 15 s each weapon hit adds 1% damage, up to 10 stacks.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key forge_rhythm.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('forge_rhythm')
	player:setStorageValue(ChaosNewSpells.STORAGE.stacks, 0)
	WarriorLine.timer(player, spec, spec.durationMs)
	WarriorLine.fx(player:getPosition(), spec, "aura_burst_red", CONST_ME_MAGIC_RED)
	return true
end
