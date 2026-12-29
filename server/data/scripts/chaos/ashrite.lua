-- Ashen Rite (O922; pt-BR "Rito das Cinzas"): a hunt event. Rules: ashrite_core.lua; numbers: ashrite_config.lua
-- (enabled = false: off until the owner switches it on); tests: tests/ashrite_test.lua; client: game_ashrite; design:
-- docs/RITO_DAS_CINZAS.md; overview: server/README.md "Ashen Rite (O922)".
--
--   the circle  EventCallback onDropLoot: a kill in a hunt (no instance, not a summon, a boss or a rite monster) may leave
--               a circle: a cold brazier (action id cfg.aid) on a walkable tile near the corpse, ash glyphs flaring round
--               it (magic effects on the ring tiles). The hunt's monster kinds seen near it make the rite's pool.
--   the start   using the brazier (its starter or the starter's party): Ring 1. Monsters of the pool rise on the ring
--               tiles, some Magic or Rare (monster_tiers.lua ChaosApplyTier), faster ring by ring.
--   a ring      its kills reached: a burst of spoils (a loot bag beside the brazier, filled and flung by the loot
--               explosion of O669: ChaosLootExplosion.explode) and the choice (opcode): stoke or seal.
--   the end     the last ring cleared: the Ashborn rises at the guardian's seal (north edge). Slain or claimed at a choice:
--               the seal's burst, the summary, Vesk the Ash Tinker for 90 s (opcode window, gold). A death of the starter,
--               the starter logging out or a clock running out: the rite fails, the bursts paid stay.
-- Testers (O650): a tester's rite is the testers' (ChaosTesters.markWorld "testers"), left only while no player is near;
-- a player's rite is the players'. A rite never mixes sides.
-- State in memory: a restart forgets running rites (their monsters are ordinary monsters then).
--
-- Protocol (JSON {action, data}) on ChaosOpcodes.ashRite (132):
--   server -> client  hud {st, d, m, k, n, t, b}   choice {d, m, nx, seal, s}   summary {d, b, e, o, g, ok, why}
--                     pedlar {nm, t, gold, items = [{k, kind, c, p, sold, id}]}   hide {}   pedlarhide {}
--   client -> server  deepen {}   claim {}   pedlar {}   buy {k}
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
ChaosAshRiteConfig = dofile("data/scripts/chaos/ashrite_config.lua")
dofile("data/scripts/chaos/ashrite_core.lua")
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting

ChaosAshRite = ChaosAshRite or {}
local X = ChaosAshRite
local K = ChaosAshRiteCore
X.rites = X.rites or {} -- rite id -> rite (ashrite_core.lua R.newRite, plus the engine fields below)
X.monsterOf = X.monsterOf or {} -- monster id -> rite id
X.brazierAt = X.brazierAt or {} -- "x:y:z" -> rite id
X.pedlars = X.pedlars or {} -- rite id -> {npcId, pos, stock, leavesAt, bought = {guid -> {key = true}}, members, level}
X.nextId = X.nextId or 0

local OPCODE = ChaosOpcodes.ashRite or 132

local function cfg()
	return ChaosAshRiteConfig
end

local function now()
	return os.time()
end

local function nowMs()
	if os.mtime then
		return os.mtime()
	end
	return os.time() * 1000
end

local function rand(a, b)
	return math.random(a, b)
end

local function poolRows()
	if X.poolRows == nil then
		local ok, t = pcall(dofile, "data/scripts/chaos/bounty_pool.lua")
		X.poolRows = ok and type(t) == "table" and t.hunt or {}
	end
	return X.poolRows
end

local function craft()
	local c = rawget(_G, "ChaosCraftLayerConfig")
	if c then
		return c
	end
	local ok, t = pcall(dofile, "data/lib/chaos_craftlayer_config.lua")
	return ok and t or nil
end

local function key(pos)
	return pos.x .. ":" .. pos.y .. ":" .. pos.z
end

local function effectId(list)
	for _, name in ipairs(list or {}) do
		local v = rawget(_G, name)
		if v then
			return v
		end
	end
	return rawget(_G, "CONST_ME_POFF") or 3
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end

local function msg(player, text, ...)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(player, text, ...))
end

local function isTester(player)
	return Chaos.isTester ~= nil and Chaos.isTester(player) == true
end

-- the members of a rite that are online
local function eachMember(rite, fn)
	for _, pid in ipairs(rite.members or {}) do
		local p = Player(pid)
		if p then
			fn(p)
		end
	end
end

-- ------------------------------------------------------------------ tiles
local BLOCK_FLAGS = {}
for _, name in ipairs({"BLOCKSOLID", "BLOCKPATH", "PROTECTIONZONE", "FLOORCHANGE", "TELEPORT", "MAGICFIELD", "HOUSE", "BED",
	"DEPOT", "MAILBOX", "TRASHHOLDER", "IMMOVABLEBLOCKSOLID"}) do
	local f = rawget(_G, "TILESTATE_" .. name)
	if f then
		BLOCK_FLAGS[#BLOCK_FLAGS + 1] = f
	end
end
local BAD_GROUND = {"water", "lava", "abyss", "void"}

-- walkable open ground (no wall, no water, no protection zone, no house); creatures may stand on it
function X.walkable(pos)
	local tile = Tile(Position and Position(pos.x, pos.y, pos.z) or pos)
	if not tile or not tile:getGround() then
		return false
	end
	for _, f in ipairs(BLOCK_FLAGS) do
		if tile:hasFlag(f) then
			return false
		end
	end
	if tile.getHouse and tile:getHouse() then
		return false
	end
	local okName, name = pcall(function() return tile:getGround():getType():getName():lower() end)
	if okName and name then
		for _, bad in ipairs(BAD_GROUND) do
			if name:find(bad, 1, true) then
				return false
			end
		end
	end
	return true
end

-- a walkable tile with no creature on it (a monster rises there)
local function freeForSpawn(pos)
	if not X.walkable(pos) then
		return false
	end
	local tile = Tile(Position and Position(pos.x, pos.y, pos.z) or pos)
	local ok, n = pcall(function() return tile:getCreatureCount() end)
	return not ok or (n or 0) == 0
end

local function inInstance(player)
	if Chaos.inAnyInstance then
		local ok, k = pcall(Chaos.inAnyInstance, player)
		if ok and k then
			return true
		end
	end
	return false
end

local function isBoss(monster)
	local ok, mt = pcall(function() return monster:getType() end)
	if ok and mt then
		local okB, b = pcall(function() return mt:isBoss() end)
		return okB and b == true
	end
	return false
end

local function aliveCount()
	local n = 0
	for _ in pairs(X.rites) do
		n = n + 1
	end
	return n
end

-- the one-in chance for this character (the season hook)
local function oneInOf(player)
	local S = rawget(_G, "ChaosSeason")
	if not S or not S.current or not S.realmOf then
		return cfg().spawn.oneIn
	end
	local okS, season = pcall(S.current)
	local okR, realm = pcall(S.realmOf, player)
	return K.oneInFor(cfg(), okS and season or nil, okR and realm or nil)
end

-- the monster names near a position (the hunt's own kinds), plus the slain one's
local function seenNames(pos, radius, slain)
	local out = {slain}
	local ok, list = pcall(Game.getSpectators, pos, false, false, radius, radius, radius, radius)
	for _, c in ipairs(ok and list or {}) do
		local m = c.getMonster and c:getMonster()
		if m and not m:getMaster() and not isBoss(m) and not X.monsterOf[m:getId()] then
			out[#out + 1] = m:getName()
		end
	end
	return out
end

-- no player of the other side within `radius` (the testers' rule)
local function sideClear(pos, radius, tester)
	local ok, list = pcall(Game.getSpectators, pos, false, true, radius, radius, radius, radius)
	for _, p in ipairs(ok and list or {}) do
		if isTester(p) ~= tester then
			return false
		end
	end
	return true
end

-- ------------------------------------------------------------------ the circle
local function flare(rite, list)
	local id = effectId(list)
	for _, t in ipairs(K.glyphTiles(rite.center, cfg().spawn.radius, cfg().effects.glyphs)) do
		local p = Position and Position(t.x, t.y, t.z) or t
		pcall(function() p:sendMagicEffect(id) end)
	end
end

-- leave a circle for `owner` near `pos`; returns the rite or nil
function X.leaveCircle(owner, pos, slainName)
	local c = cfg()
	local center
	for _, cand in ipairs(K.centreCandidates(c, pos)) do
		if not X.brazierAt[key(cand)] then
			local ring = K.ringTiles(cand, c.spawn.radius)
			local walk = 0
			for _, t in ipairs(ring) do
				if X.walkable(t) then
					walk = walk + 1
				end
			end
			if K.siteOk(c, X.walkable(cand), walk, #ring) then
				center = cand
				break
			end
		end
	end
	if not center then
		return nil
	end
	local tester = isTester(owner)
	if tester and not sideClear(center, c.spawn.testerClear, true) then
		return nil
	end
	local pool = K.buildPool(c, seenNames(center, c.pool.seenRadius, slainName), poolRows(), owner:getLevel())
	if #pool == 0 then
		return nil
	end
	local P = Position and Position(center.x, center.y, center.z) or center
	local item = Game.createItem(c.brazierId, 1, P)
	if not item then
		return nil
	end
	pcall(function() item:setActionId(c.aid) end)
	X.nextId = X.nextId + 1
	local rite = K.newRite(c, {id = X.nextId, owner = owner:getGuid(), ownerId = owner:getId(), level = owner:getLevel(),
		center = {x = center.x, y = center.y, z = center.z}, pool = pool, tester = tester, now = now()})
	rite.mon = {}
	rite.lastGlyph = 0
	X.rites[rite.id] = rite
	X.brazierAt[key(center)] = rite.id
	flare(rite, c.effects.idle)
	msg(owner, c.messages.left)
	return rite
end

local function removeBrazier(rite)
	local P = Position and Position(rite.center.x, rite.center.y, rite.center.z) or rite.center
	pcall(function()
		local tile = Tile(P)
		local item = tile and tile:getItemById(cfg().brazierId)
		if item then
			item:remove()
		end
	end)
	X.brazierAt[key(rite.center)] = nil
end

-- every rite monster leaves (a failed or sealed rite): the ash takes them back
local function clearMonsters(rite)
	local poff = effectId(cfg().effects.rise)
	for id in pairs(rite.mon or {}) do
		local m = Monster(id)
		if m then
			pcall(function()
				m:getPosition():sendMagicEffect(poff)
				m:remove()
			end)
		end
		X.monsterOf[id] = nil
	end
	rite.mon = {}
end

local function endRite(rite)
	clearMonsters(rite)
	removeBrazier(rite)
	local summary = K.summaryPayload(rite)
	eachMember(rite, function(p)
		send(p, "summary", summary)
		send(p, "hide")
		if rite.bursts > 0 then
			msg(p, cfg().messages.summary, rite.cleared, rite.bursts, rite.essences, rite.orbs)
		end
	end)
	X.rites[rite.id] = nil
end

local function hud(rite)
	local data = K.hudPayload(cfg(), rite, now())
	eachMember(rite, function(p) send(p, "hud", data) end)
end

-- ------------------------------------------------------------------ the spoils
-- a free tile beside the brazier for the spoils bag
local function bagTile(rite)
	local c = rite.center
	for _, d in ipairs({{0, 1}, {1, 0}, {-1, 0}, {0, -1}, {1, 1}, {-1, 1}, {1, -1}, {-1, -1}}) do
		local p = {x = c.x + d[1], y = c.y + d[2], z = c.z}
		if X.walkable(p) then
			return p
		end
	end
	return nil
end

local function ownerOf(rite)
	local p = Player(rite.ownerId)
	if p then
		return p
	end
	for _, pid in ipairs(rite.members or {}) do
		p = Player(pid)
		if p then
			return p
		end
	end
	return nil
end

-- one burst: a loot bag beside the brazier, owned by the starter, filled and flung (the loot explosion); what does not fly
-- stays in the bag for its owner (and the party)
function X.payBurst(rite, which)
	local owner = ownerOf(rite)
	if not owner then
		return nil
	end
	local c = cfg()
	local burst = K.burst(c, which, rite.level, HUNT, K.partySize(rite), craft(), rand, rite.cleared)
	K.tally(rite, burst)
	local spot = bagTile(rite)
	local corpseCfg = Chaos.corpseConfig or {}
	local bagId = corpseCfg.bagId or 6068
	local bag = spot and Game.createItem(bagId, 1, Position and Position(spot.x, spot.y, spot.z) or spot)
	if not bag then
		-- no room: straight into the starter's backpack (or the bank for the gold)
		owner:setBankBalance(owner:getBankBalance() + burst.gold)
		return burst
	end
	if ITEM_ATTRIBUTE_CORPSEOWNER then
		pcall(function() bag:setAttribute(ITEM_ATTRIBUTE_CORPSEOWNER, owner:getId()) end)
	end
	for _, coin in ipairs(K.coins(burst.gold)) do
		bag:addItem(coin.id, coin.count)
	end
	for _, id in ipairs(burst.essences) do
		local okT, it = pcall(ItemType, id)
		if okT and it and it:getId() ~= 0 then
			bag:addItem(id, 1)
		end
	end
	local C = rawget(_G, "ChaosCrafting")
	for _, k in ipairs(burst.orbs) do
		local orb = C and C.orbByKey and C.orbByKey[k]
		if orb then
			bag:addItem(orb.id, 1)
		end
	end
	if burst.fate then
		bag:addItem(c.boss.fateId, 1)
	end
	local P = Position and Position(rite.center.x, rite.center.y, rite.center.z) or rite.center
	pcall(function() P:sendMagicEffect(effectId(c.effects.burst)) end)
	local LX = rawget(_G, "ChaosLootExplosion")
	if LX and LX.explode then
		local ok, err = pcall(LX.explode, nil, bag)
		if not ok then
			print("[Chaos ashrite] burst: " .. tostring(err))
		end
	end
	return burst
end

-- ------------------------------------------------------------------ the monsters
local function riseOne(rite, name, pos, tier)
	local P = Position and Position(pos.x, pos.y, pos.z) or pos
	local m = Game.createMonster(name, P, true, false)
	if not m then
		return nil
	end
	local id = m:getId()
	rite.mon[id] = true
	X.monsterOf[id] = rite.id
	if tier and tier ~= "normal" and ChaosApplyTier then
		pcall(ChaosApplyTier, m, tier)
	end
	local ChT = rawget(_G, "ChaosTesters")
	if ChT and ChT.markWorld then
		pcall(ChT.markWorld, m, rite.tester and "testers" or "players")
	end
	m:registerEvent("ChaosAshRiteMonsterDeath")
	pcall(function() P:sendMagicEffect(effectId(cfg().effects.rise)) end)
	return m
end

local function spawnWave(rite)
	local alive = 0
	for id in pairs(rite.mon) do
		if Monster(id) then
			alive = alive + 1
		else
			rite.mon[id] = nil
			X.monsterOf[id] = nil
		end
	end
	local want = K.wantSpawns(cfg(), rite, alive)
	if want <= 0 then
		return
	end
	local ring = K.ringTiles(rite.center, cfg().spawn.radius)
	for _ = 1, want do
		-- a random start on the ring, then round it: the first free tile takes the monster
		local start = rand(1, #ring)
		for step = 0, #ring - 1 do
			local t = ring[(start + step - 1) % #ring + 1]
			if freeForSpawn(t) then
				local m = riseOne(rite, rite.pool[rand(1, #rite.pool)], t, K.rollTier(cfg(), rite.ring, rand))
				if m then
					local okS, base = pcall(function() return m:getBaseSpeed() end)
					local gain = K.speedGain(cfg(), rite.ring, okS and base or 0)
					if gain > 0 then
						pcall(function() m:changeSpeed(gain) end)
					end
				end
				break
			end
		end
	end
end

local function riseBoss(rite)
	local c = cfg()
	local name = K.bossName(rite.pool, poolRows())
	local spot = K.guardianTile(rite.center, c.spawn.radius)
	if not freeForSpawn(spot) then
		for _, t in ipairs(K.ringTiles(rite.center, c.spawn.radius)) do
			if freeForSpawn(t) then
				spot = t
				break
			end
		end
	end
	local m = riseOne(rite, name, spot, c.boss.tier)
	if not m then
		K.fail(rite, "boss")
		return
	end
	rite.bossId = m:getId()
	if ChaosMarkMiniboss then
		ChaosMarkMiniboss(m) -- its own bar (O1220)
	end
	-- a multiplier of a maximum that already carries the Legendary tier and the spell ranks' H (check_health_paths.py ALLOWED)
	local newMax = K.bossHealth(c, m:getMaxHealth())
	m:setMaxHealth(newMax)
	m:setHealth(newMax)
	flare(rite, c.effects.guardian)
	eachMember(rite, function(p) msg(p, c.messages.boss) end)
end

-- ------------------------------------------------------------------ the pedlar
local function offerByKey(k)
	for _, o in ipairs(cfg().pedlar.offers) do
		if o.key == k then
			return o
		end
	end
	return nil
end

local function goodsOf(row, level)
	local cr = craft()
	if row.kind == "essence" and cr then
		local t = K.essenceTier(cr, level) or 1
		return K.essenceId(cr, rand(1, #cr.essences.families), t)
	elseif row.kind == "orb" then
		local C = rawget(_G, "ChaosCrafting")
		local orb = C and C.orbByKey and C.orbByKey[row.orb]
		return orb and orb.id
	elseif row.kind == "rune" and cr then
		return cr.firstRune + rand(0, #cr.runes.list - 1)
	end
	return row.id
end

local function clientIdOf(serverId)
	if not serverId then
		return 0
	end
	local ok, cid = pcall(function() return ItemType(serverId):getClientId() end)
	return ok and cid or 0
end

local function pedlarPayloadFor(ped, player)
	local ids = {}
	local cr = craft()
	for _, row in ipairs(ped.stock) do
		local show = row.id
		if row.kind == "essence" and cr then
			show = K.essenceId(cr, 1, K.essenceTier(cr, ped.level) or 1)
		elseif row.kind == "rune" and cr then
			show = cr.firstRune
		elseif row.kind == "orb" then
			local C = rawget(_G, "ChaosCrafting")
			show = C and C.orbByKey and C.orbByKey[row.orb] and C.orbByKey[row.orb].id
		end
		ids[row.key] = clientIdOf(show)
	end
	return K.pedlarPayload(cfg(), ped.stock, ped.bought[player:getGuid()], Chaos.totalMoney and Chaos.totalMoney(player) or 0,
		ped.leavesAt, now(), ids)
end

local function pedlarOf(player)
	for rid, ped in pairs(X.pedlars) do
		for _, pid in ipairs(ped.members) do
			if pid == player:getId() then
				return ped, rid
			end
		end
	end
	return nil
end

local function callPedlar(rite)
	local c = cfg()
	local pos = rite.center
	local P = Position and Position(pos.x, pos.y + 1, pos.z) or {x = pos.x, y = pos.y + 1, z = pos.z}
	local npcId
	if Game.createNpc then
		local ok, npc = pcall(Game.createNpc, c.pedlar.name, P)
		if ok and npc then
			npcId = npc:getId()
		end
	end
	local ped = {npcId = npcId, pos = {x = pos.x, y = pos.y + 1, z = pos.z}, level = rite.level, members = rite.members,
		stock = K.pedlarStock(c, rite.level, HUNT, rand), leavesAt = now() + c.pedlar.seconds, bought = {}}
	X.pedlars[rite.id] = ped
	eachMember(rite, function(p) send(p, "pedlar", pedlarPayloadFor(ped, p)) end)
end

local function dismissPedlar(rid)
	local ped = X.pedlars[rid]
	if not ped then
		return
	end
	if ped.npcId then
		pcall(function()
			local npc = Npc(ped.npcId)
			if npc then
				npc:remove()
			end
		end)
	end
	for _, pid in ipairs(ped.members) do
		local p = Player(pid)
		if p then
			send(p, "pedlarhide")
			msg(p, cfg().messages.pedlarGone)
		end
	end
	X.pedlars[rid] = nil
end

function X.buy(player, k)
	local ped = pedlarOf(player)
	if not ped then
		return false, "none"
	end
	local pos = player:getPosition()
	local dist = math.max(math.abs(pos.x - ped.pos.x), math.abs(pos.y - ped.pos.y))
	if pos.z ~= ped.pos.z then
		dist = math.huge
	end
	local guid = player:getGuid()
	ped.bought[guid] = ped.bought[guid] or {}
	local gold = Chaos.totalMoney and Chaos.totalMoney(player) or 0
	local row, why = K.buyCheck(ped.stock, k, ped.bought[guid], gold, now(), ped.leavesAt, dist, cfg().pedlar.reach)
	if not row then
		if why == "gold" then
			msg(player, cfg().messages.noGold)
		end
		send(player, "pedlar", pedlarPayloadFor(ped, player))
		return false, why
	end
	if not Chaos.pay(player, row.price, true, "ashrite") then
		msg(player, cfg().messages.noGold)
		return false, "gold"
	end
	ped.bought[guid][k] = true
	local given = 0
	for _ = 1, row.count do
		local id = goodsOf(row, ped.level)
		if id and player:addItem(id, 1) then
			given = given + 1
		end
	end
	if given < row.count then
		-- no room or capacity for some: the price of what was not given goes to the bank
		local back = math.floor(row.price * (row.count - given) / row.count)
		player:setBankBalance(player:getBankBalance() + back)
		if Chaos.goldSink then
			Chaos.goldSink(player, "ashrite", back, true)
		end
	end
	local o = offerByKey(k)
	msg(player, cfg().messages.bought, tostring(row.count) .. "x " .. tostring(o and o.key or k))
	send(player, "pedlar", pedlarPayloadFor(ped, player))
	return true
end

-- ------------------------------------------------------------------ the rite's turns
local function seal(rite)
	local c = cfg()
	if rite.cleared > 0 then
		X.payBurst(rite, "seal")
	end
	eachMember(rite, function(p)
		msg(p, rite.why == "claim" and c.messages.claimed or c.messages.sealed)
		local slot = c.storage.base + c.storage.sealed
		p:setStorageValue(slot, math.max(0, p:getStorageValue(slot)) + 1)
	end)
	local summary = K.summaryPayload(rite)
	endRite(rite)
	if summary.ok then
		callPedlar(rite)
	end
end

local function failRite(rite, why)
	if not K.fail(rite, why) then
		return
	end
	eachMember(rite, function(p) msg(p, cfg().messages.failed) end)
	endRite(rite)
end

local function enterRingMessage(rite, ring, first)
	local c = cfg()
	eachMember(rite, function(p)
		msg(p, first and c.messages.started or c.messages.ring, ring.d, ring.kills, ring.seconds)
	end)
	flare(rite, c.effects.active)
	hud(rite)
end

-- a rite monster died (its death event, before the loot explosion empties its bag)
function X.onMonsterDeath(monster)
	local id = monster:getId()
	local rid = X.monsterOf[id]
	if not rid then
		return
	end
	X.monsterOf[id] = nil
	local rite = X.rites[rid]
	if not rite then
		return
	end
	rite.mon[id] = nil
	local res = K.onKill(cfg(), rite, now(), id == rite.bossId)
	if res == "ring" then
		X.payBurst(rite, rite.ring)
		eachMember(rite, function(p) msg(p, cfg().messages.cleared, rite.ring) end)
		local starter = Player(rite.ownerId)
		if starter then
			send(starter, "choice", K.choicePayload(cfg(), rite, now(), HUNT))
		end
		hud(rite)
	elseif res == "last" then
		X.payBurst(rite, rite.ring)
		eachMember(rite, function(p) msg(p, cfg().messages.cleared, rite.ring) end)
		riseBoss(rite)
		if rite.state == "failed" then
			endRite(rite)
			return
		end
		hud(rite)
	elseif res == "sealed" then
		X.payBurst(rite, "boss")
		seal(rite)
	elseif res == "count" then
		hud(rite)
	end
end

local function riteOfPlayer(player)
	local pid = player:getId()
	for _, rite in pairs(X.rites) do
		for _, m in ipairs(rite.members or {}) do
			if m == pid then
				return rite
			end
		end
	end
	return nil
end

function X.deepen(player)
	local rite = riteOfPlayer(player)
	if not rite or rite.ownerId ~= player:getId() then
		return false
	end
	local ring = K.deepen(cfg(), rite, now())
	if not ring then
		return false
	end
	enterRingMessage(rite, ring, false)
	spawnWave(rite)
	return true
end

function X.claim(player)
	local rite = riteOfPlayer(player)
	if not rite or rite.ownerId ~= player:getId() or not K.claim(rite) then
		return false
	end
	seal(rite)
	return true
end

-- the party members that join at the start: the starter and the party within reach, of the same side
local function membersAt(player, rite)
	local others = {}
	local party = player.getParty and player:getParty()
	if party then
		local list = party:getMembers() or {}
		list[#list + 1] = party:getLeader()
		local c = rite.center
		for _, m in ipairs(list) do
			if m and m:getId() ~= player:getId() then
				local p = m:getPosition()
				local dist = p.z == c.z and math.max(math.abs(p.x - c.x), math.abs(p.y - c.y)) or math.huge
				others[#others + 1] = {id = m:getId(), dist = dist, sameSide = isTester(m) == rite.tester}
			end
		end
	end
	return K.partyMembers(cfg(), player:getId(), others)
end

local function sameParty(player, rite)
	local starter = Player(rite.ownerId)
	if not starter then
		return false
	end
	local a, b = player:getParty(), starter:getParty()
	return a ~= nil and b ~= nil and a:getLeader():getId() == b:getLeader():getId()
end

-- the brazier is used
function X.use(player, item)
	local pos = item:getPosition()
	local rid = X.brazierAt[key(pos)]
	local rite = rid and X.rites[rid]
	if not rite then
		return false
	end
	if not K.mayUse(rite, player:getGuid(), sameParty(player, rite), isTester(player)) then
		msg(player, cfg().messages.notYours)
		return false
	end
	if rite.state ~= "idle" then
		return false
	end
	local starter = Player(rite.ownerId) or player
	rite.ownerId = starter:getId()
	local ring = K.start(cfg(), rite, now(), membersAt(starter, rite))
	if not ring then
		return false
	end
	eachMember(rite, function(p)
		p:registerEvent("ChaosAshRiteDeath")
		p:registerEvent("ChaosAshRiteLogout")
	end)
	enterRingMessage(rite, ring, true)
	spawnWave(rite)
	return true
end

-- ------------------------------------------------------------------ the kill that leaves a circle
function X.onKill(monster, corpse)
	if not K.enabled(cfg()) or not corpse or monster:getMaster() or X.monsterOf[monster:getId()] then
		return
	end
	local owner = Player(corpse:getCorpseOwner())
	if not owner then
		return
	end
	local c = cfg()
	local slot = c.storage.base + c.storage.lastRite
	local hit = K.rollSpawn(c, {level = owner:getLevel(), monsterHealth = monster:getMaxHealth(), boss = isBoss(monster),
		instance = inInstance(owner), now = now(), last = owner:getStorageValue(slot), alive = aliveCount(),
		oneIn = oneInOf(owner)}, rand)
	if not hit then
		return
	end
	if X.leaveCircle(owner, corpse:getPosition(), monster:getName()) then
		owner:setStorageValue(slot, now())
	end
end

local drop = EventCallback
drop.onDropLoot = function(self, corpse)
	local ok, err = pcall(X.onKill, self, corpse)
	if not ok then
		print("[Chaos ashrite] kill: " .. tostring(err))
	end
end
drop:register(8) -- with the altar: after the loot layer and autoloot, before the loot explosion (98)

-- ------------------------------------------------------------------ events
local mdeath = CreatureEvent("ChaosAshRiteMonsterDeath")
function mdeath.onDeath(creature, corpse, killer, mostDamageKiller, lastHitUnjustified, mostDamageUnjustified)
	local ok, err = pcall(X.onMonsterDeath, creature)
	if not ok then
		print("[Chaos ashrite] monster death: " .. tostring(err))
	end
	return true
end
mdeath:type("death")
mdeath:register()

local pdeath = CreatureEvent("ChaosAshRiteDeath")
function pdeath.onDeath(creature, corpse, killer, mostDamageKiller, lastHitUnjustified, mostDamageUnjustified)
	local rite = riteOfPlayer(creature)
	if rite and rite.ownerId == creature:getId() and rite.state ~= "idle" then
		failRite(rite, "death")
	end
	return true
end
pdeath:type("death")
pdeath:register()

local logout = CreatureEvent("ChaosAshRiteLogout")
function logout.onLogout(player)
	local rite = riteOfPlayer(player)
	if rite and rite.ownerId == player:getId() and rite.state ~= "idle" then
		failRite(rite, "left")
	end
	return true
end
logout:type("logout")
logout:register()

local brazier = Action()
function brazier.onUse(player, item, fromPosition, target, toPosition, isHotkey)
	local ok, res = pcall(X.use, player, item)
	if not ok then
		print("[Chaos ashrite] use: " .. tostring(res))
	end
	return true
end
brazier:aid(ChaosAshRiteConfig.aid)
brazier:register()

-- the clock of every rite: spawns, glyphs, the HUD, the clocks running out; Vesk leaving
local think = GlobalEvent("ChaosAshRiteThink")
function think.onThink(interval)
	local t = now()
	for _, rite in pairs(X.rites) do
		local ok, err = pcall(function()
			local due = K.tick(rite, t)
			if due == "fade" then
				removeBrazier(rite)
				local owner = Player(rite.ownerId)
				if owner then
					msg(owner, cfg().messages.faded)
				end
				X.rites[rite.id] = nil
				return
			elseif due == "fail" then
				failRite(rite, "timer")
				return
			elseif due == "claim" then
				K.claim(rite)
				seal(rite)
				return
			end
			if rite.state == "wave" then
				spawnWave(rite)
			end
			if nowMs() - rite.lastGlyph >= cfg().effects.glyphMs then
				rite.lastGlyph = nowMs()
				local fx = cfg().effects
				flare(rite, rite.state == "idle" and fx.idle or (rite.state == "boss" and fx.guardian or fx.active))
			end
			if rite.state ~= "idle" then
				hud(rite)
			end
		end)
		if not ok then
			print("[Chaos ashrite] think: " .. tostring(err))
		end
	end
	for rid, ped in pairs(X.pedlars) do
		if t > ped.leavesAt then
			dismissPedlar(rid)
		end
	end
	return true
end
think:interval(ChaosAshRiteConfig.tickMs)
think:register()

-- ------------------------------------------------------------------ protocol, login
local ext = CreatureEvent("ChaosAshRiteExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m or type(m.data) ~= "table" then
		return
	end
	if m.action == "deepen" then
		X.deepen(player)
	elseif m.action == "claim" then
		X.claim(player)
	elseif m.action == "buy" and type(m.data.k) == "string" then
		X.buy(player, m.data.k)
	elseif m.action == "pedlar" then
		local ped = pedlarOf(player)
		if ped then
			send(player, "pedlar", pedlarPayloadFor(ped, player))
		end
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosAshRiteLogin")
function login.onLogin(player)
	player:registerEvent("ChaosAshRiteExtended")
	return true
end
login:type("login")
login:register()
