-- Red Maelstrom: a red spiral that follows the Berserker for 4 s and cuts the 3x3 round it every 0.5 s.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key red_maelstrom.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

local S = ChaosSpellShapes

local function spin(pid, i, lo, hi)
	local player = Player(pid)
	if not player or player:getHealth() <= 0 then
		return
	end
	local spec = WarriorLine.spec('red_maelstrom')
	local pos = player:getPosition()
	AttackKit.shapeStep(pid, 'red_maelstrom', {tiles = S.disc(pos.x, pos.y, spec.radius), mult = 1}, pos.z, lo, hi, CONST_ME_DRAWBLOOD)
	if i < spec.pulses then
		addEvent(spin, spec.pulseMs, pid, i + 1, lo, hi)
	end
end

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local lo, hi = AttackKit.values(player, WarriorLine.spec('red_maelstrom'))
	spin(player:getId(), 1, lo, hi)
	return true
end
