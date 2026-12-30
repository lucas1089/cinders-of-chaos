-- Installed by the UI tour only in its disposable base server.
local prepared = false
local origin = Position(916, 914, 7)
local function prepare()
	if prepared then return end
	for dy = -10, 10 do
		for dx = -15, 15 do
			local pos = Position(origin.x + dx, origin.y + dy, origin.z)
			assert(not Tile(pos), "the QA field overlaps the map")
			Game.createTile(pos, true)
			assert(Game.createItem(4526, 1, pos), "no grass tile")
		end
	end
	local loot = Loot()
	loot:setId(2376)
	loot:setChance(100000)
	loot:setMaxCount(1)
	assert(MonsterType("Rat"):addLoot(loot), "no guaranteed drop on the test rat")
	prepared = true
end

local function killRat(playerId)
	local player = Player(playerId)
	if not player then return end
	local rat = assert(Game.createMonster("Rat", Position(origin.x + 2, origin.y, origin.z), false, true))
	local damage = -math.max(rat:getHealth() + 1000, 2000)
	doTargetCombatHealth(playerId, rat, COMBAT_ENERGYDAMAGE, damage, damage, CONST_ME_NONE)
	print("[loot hint UI test] hint storage " .. player:getStorageValue(7100508))
end

local trigger = TalkAction("!qaloothint")
function trigger.onSay(player)
	if not player:getName():match("^Live %a+ %u$") then return false end
	assert(player:getStorageValue(7100500) < 0 and player:getStorageValue(7100507) < 0, "test character already saved the Loot Filter")
	prepare()
	player:setStorageValue(7100508, -1)
	assert(player:teleportTo(origin), "could not reach the QA field")
	addEvent(killRat, 750, player:getId())
	return false
end
trigger:separator(" ")
trigger:register()
