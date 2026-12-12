-- Breath of Steel (heal): you heal level / 2 + magic level x 15 + 10% of your maximum health, then 1% each second for 5 s.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key breathofsteel in data/scripts/chaos/new_spells_thief_config.lua).
-- _newthief.lua NewThief.heal.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	return NewThief.heal(player, 'breathofsteel', 1)
end
