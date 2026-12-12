-- Mountain Stomp: a stomp that makes the stones jump within 2 tiles of you, earth damage; the monsters hit stand stunned for
-- 0.3 s (no boss, no player: the Iron Palm rule). Builds 1 chi.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key mountain_stomp.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('mountain_stomp')
	if not NM.cast('mountain_stomp', creature, variant) then
		return false
	end
	for _, c in ipairs(NM.enemiesAround(player, player:getPosition(), spec.radius)) do
		if c:isMonster() and c:getHealth() > 0 then
			NM.stun(c, spec.stunMs)
		end
	end
	return true
end
