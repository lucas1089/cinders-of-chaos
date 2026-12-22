-- Spell showcase pack, the engine side (O692, TEST ONLY: server/README.md "Spell showcase video (O692)").
-- tools/ci/unity_live_check.sh with UL_SPELL_SHOWCASE=1 copies this file to data/scripts/zz_spell_showcase.lua and spell_showcase_core.lua to
-- data/scripts/zz_spell_showcase_core.lua of the run's own server, before tfs starts. It is never part of install_all.py and never in the
-- repository's server data.
--
-- Every ShowcaseCore.INTERVAL_MS a global event looks at the online characters named "Showcase Xxx" (staff characters made for the film,
-- ShowcaseCore.isShowcase) and, when fewer than ShowcaseCore.WANT monsters stand within ShowcaseCore.RADIUS tiles, makes the missing ones on
-- free tiles round the character (nearest first), so the spells of the film always have a target and the area spells hit something. The
-- monsters are stock ones (a Troll, else a Rotworm, else a Rat), made with Game.createMonster and left as they are: no monster or player
-- gets health, damage, a target or a status in that pack. Showcase Templar uses a separate stage below.
-- Assumed engine API (TFS 1.4.2): GlobalEvent, Game.getPlayers, Game.getSpectators, Game.createMonster, Player:getName / getPosition,
-- Creature:isMonster. Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not ShowcaseCore or not ShowcaseCore.isShowcase then
	dofile("data/scripts/zz_spell_showcase_core.lua")
end
local C = ShowcaseCore

local monsterName -- the first stock monster the server knows, found at the first success

local function makeOne(pos)
	local names = monsterName and {monsterName} or C.MONSTERS
	for _, name in ipairs(names) do
		local ok, m = pcall(Game.createMonster, name, pos, false, true)
		if ok and m then
			monsterName = name
			return true
		end
	end
	return false
end

local function keepPack(player)
	local pos = player:getPosition()
	local near = Game.getSpectators(pos, false, false, C.RADIUS, C.RADIUS, C.RADIUS, C.RADIUS)
	local alive, occupied = 0, {}
	for _, c in ipairs(near or {}) do
		if c:isMonster() and not c:getMaster() and c:getHealth() > 0 then
			alive = alive + 1
			local cp = c:getPosition()
			occupied[(cp.x - pos.x) .. "," .. (cp.y - pos.y)] = true
		end
	end
	local need = C.needed(alive)
	if need == 0 then
		return
	end
	for _, o in ipairs(C.freeOffsets(occupied)) do
		if need == 0 then
			break
		end
		if makeOne(Position(pos.x + o[1], pos.y + o[2], pos.z)) then
			need = need - 1
		end
	end
end

-- Templar only. Removing loot after a kill is too late for the kill hooks
-- (rare drops, achievements and Bestiary). Use a pinned, durable Rat as
-- in tester_helper's spell lane. Despawn without killing between scenes.
local templar = "Showcase Templar"
local scene, ratId
local distances = {[418]=2, [419]=1, [420]=3, [421]=3, [422]=3, [425]=2}

local function clearRat()
	local rat = ratId and Monster(ratId)
	if rat then rat:remove() end
	ratId = nil
end

local function cleanFloor(pos)
	-- Another class may have filmed in this cave on the same server.
	for x = -8, 8 do
		for y = -6, 6 do
			local tile = Tile(Position(pos.x + x, pos.y + y, pos.z))
			for _, item in ipairs(tile and tile:getItems() or {}) do
				local kind = item:getType()
				if kind:isCorpse() or (kind:isMovable() and kind:isPickupable()) then
					item:remove()
				end
			end
		end
	end
end

local function stage(player, id)
	local pos = player:getPosition()
	if scene ~= id then
		clearRat()
		cleanFloor(pos)
		scene = id
	end
	for _, c in ipairs(Game.getSpectators(pos, false, false, 8, 8, 6, 6)) do
		if c:isMonster() and not c:getMaster() and c:getId() ~= ratId then
			c:remove()
		end
	end
	local d = distances[id]
	if not d then return end -- aura, buff and party heal: caster alone
	local rat = ratId and Monster(ratId)
	if rat and rat:getPosition():getDistance(pos) == d then return end
	clearRat()
	for _, offset in ipairs({{d,0}, {-d,0}, {0,d}, {0,-d}}) do
		local at = Position(pos.x + offset[1], pos.y + offset[2], pos.z)
		local tile = Tile(at)
		if tile and tile:getGround() and not tile:getTopCreature() and not tile:hasFlag(TILESTATE_PROTECTIONZONE)
				and pos:isSightClear(at, true) then
			rat = Game.createMonster("Rat", at, false, false)
			if rat then
				ratId = rat:getId()
				rat:setMaxHealth(5000000)
				rat:setHealth(5000000)
				if rat.setMovementBlocked then rat:setMovementBlocked(true) end
				rat:changeSpeed(-rat:getSpeed())
				return
			end
		end
	end
	error("no free Templar target at distance " .. d)
end

local prepare = TalkAction("!film")
function prepare.onSay(player, words, param)
	local id = tonumber(param)
	if player:getName() ~= templar or not id or id < 418 or id > 426 then return false end
	stage(player, id)
	print("[showcase stage] " .. id)
	io.flush()
	return false
end
prepare:separator(" ")
prepare:register()

local think = GlobalEvent("ZzSpellShowcasePack")
function think.onThink(interval)
	local players = Game.getPlayers()
	local active
	for _, player in ipairs(players) do
		if player:getName() == templar then active = player end
	end
	if not active and scene then
		clearRat()
		scene = nil
	end
	for _, player in ipairs(players) do
		if player == active then
			local ok, err = pcall(stage, player, scene or 418)
			if not ok then print("[showcase stage error] " .. tostring(err)) end
		elseif C.isShowcase(player:getName()) then
			local ok, err = pcall(keepPack, player)
			if not ok then
				print("[spell showcase] " .. tostring(err))
			end
		end
	end
	return true
end
think:interval(C.INTERVAL_MS)
think:register()

print("[spell showcase] TEST ONLY: a pack of monsters is kept round the characters named \"" .. C.PREFIX .. "Xxx\"")

-- The engine can impose a cooldown on a failed target lookup. Only the
-- finishedCast branch in patch 0008 reaches this independent witness.
ChaosSpellEvents.set("cast", "showcase", function(player, name, id)
	if player:getName() ~= "Showcase Beastmaster" then return end
	local wolves = 0
	for _, s in ipairs(player:getSummons()) do
		local species = s:getName():lower()
		if (species == "war wolf" or species == "wolf") and s:getHealth() > 0 then
			wolves = wolves + 1
		end
	end
	local rank, first, second, awake = ChaosSpellRanksCore.unpack(
		player:getStorageValue(ChaosSpellRanksConfig.storage.rankBase + id))
	print(string.format("[showcase cast] %d %d %d %d %d %d", id, wolves, rank, first, second, awake and 1 or 0))
	io.flush()
end)
