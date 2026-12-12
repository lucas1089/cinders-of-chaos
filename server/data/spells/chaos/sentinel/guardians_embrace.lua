-- Guardian's Embrace (heal): wings of light close on one ally within 5 sqm: a great heal of 22% of its maximum health + your level x 0.2 + magic level x 4. Say a name to choose (saen gal sol ghar "Name"); without one it goes to the party member (or you) with the lowest health share.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key guardiansembrace in
-- data/scripts/chaos/new_spells_templar_config.lua). The pick is Lay on Hands' (ChaosTemplar.pickHealTarget).
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

local function inRange(a, b, range)
	return ChaosTemplar.distance(a:getPosition(), b:getPosition()) <= range
end

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewTemplar.spec('guardiansembrace')
	if not player or not spec then
		return false
	end
	local party = player:getParty()
	local target
	local name = TemplarSpell.param(variant)
	if name ~= "" then
		target = Player(name)
		if not target or (target ~= player and (not party or target:getParty() ~= party)) then
			return ChaosSpell.cancel(player, "Guardian's Embrace heals only you or a member of your party.")
		end
		if not inRange(player, target, spec.range) then
			return ChaosSpell.cancel(player, RETURNVALUE_TOOFARAWAY)
		end
	else
		local list = {}
		for _, ally in ipairs(ChaosSpell.alliesAround(player, player:getPosition(), spec.range, false)) do
			if ally ~= player and ally:isPlayer() then
				list[#list + 1] = {id = ally:getId(), health = ally:getHealth(), maxHealth = ally:getMaxHealth()}
			end
		end
		list[#list + 1] = {id = player:getId(), health = player:getHealth(), maxHealth = player:getMaxHealth()}
		local id = ChaosTemplar.pickHealTarget(list)
		target = id and Player(id) or player
	end
	NewTemplar.heal(player, target, spec)
	return true
end
