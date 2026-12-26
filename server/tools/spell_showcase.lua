-- Spell showcase pack, the engine side (O692, TEST ONLY: server/README.md "Spell showcase video (O692)").
-- tools/ci/unity_live_check.sh with UL_SPELL_SHOWCASE=1 copies this file to data/scripts/zz_spell_showcase.lua and spell_showcase_core.lua to
-- data/scripts/zz_spell_showcase_core.lua of the run's own server, before tfs starts. It is never part of install_all.py and never in the
-- repository's server data.
--
-- Every ShowcaseCore.INTERVAL_MS a global event looks at the online characters named "Showcase Xxx" (staff characters made for the film,
-- ShowcaseCore.isShowcase) and, when fewer than ShowcaseCore.WANT monsters stand within ShowcaseCore.RADIUS tiles, makes the missing ones on
-- free tiles round the character (nearest first), so the spells of the film always have a target and the area spells hit something. The
-- monsters are stock ones (a Troll, else a Rotworm, else a Rat), made with Game.createMonster and left as they are: no monster or player
-- gets health, damage, a target or a status in that pack. Only forms uses the pack. New films use the single stage below.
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

-- New films run sequentially in one disposable room. Remove the dummy
-- without killing it, even between variants of the same spell.
local scene, owner, home
local function classKey(player)
	return player:getName():sub(#C.PREFIX + 1):lower()
end

local chainSize = {[268]=4,[284]=3,[310]=3,[304]=4,[365]=3}
local axes = {{1,-1,"NE"},{-1,-1,"NO"},{-1,1,"SO"},{1,1,"SE"}}
local function layout(id, take)
  local axis = axes[take]
  local x, y = axis[1], axis[2]
  local d = (id == 321 or id == 371 or id == 0) and 2 or 3
  local points = {{d*x,d*y}}
  if chainSize[id] then
    points[2], points[3] = {4*x,0}, {2*x,-2*y}
    if chainSize[id] == 4 then points[4] = {-x,-2*y} end
  end
  return points
end
local pack, take = {}, 1
local function clearRat()
  for mid in pairs(pack) do
    local m = Monster(mid)
    if m then m:remove() end
  end
  pack = {}
end

local function cleanFloor(pos)
	-- Another class may have filmed in this room on the same server.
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

-- Build once, away from the login cave. Leave room for camera movement
-- and check neighbouring floors before creating anything in the void.
local origin, backstage
local function marble(at)
	local tile = assert(Game.createTile(at, true))
	assert(Game.createItem(407, 1, at) and tile:getGround(), "missing film floor")
end

local function emptyRoom(center)
	if Tile(Position(center.x + 32, center.y, center.z)) then return false end
	for x = -16, 16 do
		for y = -16, 16 do
			for z = center.z - 2, center.z + 2 do
				if Tile(Position(center.x + x, center.y + y, z)) then return false end
			end
		end
	end
	return true
end

local function filmRoom()
	if origin then return origin end
	-- Look between the rift grid and the deep areas, never inside either.
	local center
	for x = 22000, 23000, 64 do
		local candidate = Position(x, 22000, 10)
		if emptyRoom(candidate) then
			center = candidate
			break
		end
	end
	assert(center, "no empty film room")
	backstage = Position(center.x + 32, center.y, center.z)
	for x = -16, 16 do
		for y = -16, 16 do
			marble(Position(center.x + x, center.y + y, center.z))
		end
	end
	marble(backstage)
	origin = center
	return origin
end

local function stage(player, id)
  local pos = player:getPosition()
  if next(pack) then
    for mid in pairs(pack) do assert(Monster(mid), "lost film target") end
    return
  end
  cleanFloor(pos)
  for _, c in ipairs(Game.getSpectators(pos, false, false, 16,16,16,16)) do
    if c:isMonster() and c:getMaster() ~= player then c:remove() end
  end
  for i, offset in ipairs(layout(id,take)) do
    local at = Position(pos.x+offset[1], pos.y+offset[2], pos.z)
    local tile = assert(Tile(at))
    assert(tile:getGround() and not tile:getTopCreature() and pos:isSightClear(at,true), "blocked film tile")
    local rat = assert(Game.createMonster("Rat", backstage, false, false))
    pack[rat:getId()] = i
    assert(rat:teleportTo(at) and rat:getPosition():getDistance(at)==0, "cannot place film target")
    rat:setMaxHealth(5000000)
    rat:setHealth(5000000)
    if rat.setMovementBlocked then rat:setMovementBlocked(true) end
    rat:changeSpeed(-rat:getSpeed())
  end
end

local function reset()
	clearRat()
	scene, owner, home = nil, nil, nil
end

local function setup(player, id, direction)
	if owner ~= classKey(player) then
		reset()
		owner, home = classKey(player), filmRoom()
	end
	clearRat()
	if player:getPosition():getDistance(home) > 0 then
		assert(player:teleportTo(home, true), "cannot restore film origin")
	end
	scene, take = id, direction or 1
	if id == 361 then
		player:setDirection(({7, 6, 4, 5})[take])
		print("[F2 facing] " .. take .. " " .. player:getDirection())
	end
	stage(player, id)
end

local prepare = TalkAction("!film")
function prepare.onSay(player, words, param)
	local sid, direction = param:match("^(%d+) ([1-4])$")
	local id = tonumber(sid)
	if not C.NEW or not C.isShowcase(player:getName()) or not id or id % 1 ~= 0 then return false end
	local class = ChaosNewSpells.classOf(id)
	if not class or class:lower():gsub(" ", "") ~= classKey(player) then return false end
	setup(player, id, tonumber(direction))
	-- Seven Point Strike spends all chi on every take.
	if id == 394 then
		if not (ChaosMonk and ChaosMonk.addChi) then dofile("data/scripts/chaos/monk_chi_core.lua") end
		ChaosMonk.addChi(player, 5)
	end
	print("[showcase stage] " .. owner .. " " .. id)
	io.flush()
	return false
end
prepare:separator(" ")
prepare:register()

local think = GlobalEvent("ZzSpellShowcasePack")
function think.onThink(interval)
	for _, player in ipairs(Game.getPlayers()) do
		if C.isShowcase(player:getName()) then
			if C.NEW then
				local key = classKey(player)
				local ok, err
				if key == owner and scene then
					ok, err = pcall(stage, player, scene)
				else
					ok, err = pcall(setup, player, 0)
				end
				if not ok then print("[showcase stage error] " .. key .. " " .. tostring(err)) end
				return true
			end
			local ok, err = pcall(keepPack, player)
			if not ok then print("[spell showcase] " .. tostring(err)) end
		end
	end
	if owner then reset() end
	return true
end
think:interval(C.NEW and 250 or C.INTERVAL_MS)
think:register()

-- The engine can impose a cooldown on a failed target lookup. Only the
-- finishedCast branch in patch 0008 reaches this independent witness.
ChaosSpellEvents.set("cast", "showcase", function(player, name, id)
	if C.NEW and C.isShowcase(player:getName()) and id ~= 248 then
		if id == 312 or id == 296 or id == 328 or id == 337 then
			-- The spell has launched. Release the attack target before the weapon tick.
			player:setTarget(nil)
			local started, direction = os.mtime(), take
			local original, kit, hits = AttackKit.hit, AttackKit, 0
			local function measured(pl, enemy, spec, ...)
				local n = pack[enemy:getId()]
				if not n or spec.id ~= id then return original(pl, enemy, spec, ...) end
				local hp = enemy:getHealth()
				local result = original(pl, enemy, spec, ...)
				if enemy:getHealth() < hp then
					hits = hits + 1
					print("[F2 impact] " .. id .. " " .. direction .. " " .. n .. " " .. (os.mtime()-started))
				end
				return result
			end
			kit.hit = measured
			addEvent(function()
				kit.hit = original
				print("[F2 hits] " .. id .. " " .. direction .. " " .. hits)
				io.flush()
			end, 2900)
		end
    print("[showcase finished] " .. classKey(player) .. " " .. id)
		io.flush()
	end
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
