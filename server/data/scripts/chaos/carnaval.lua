-- The Ember Carnival / Carnaval das Brasas, the engine side (O923; pure logic carnaval_core.lua, numbers carnaval_config.lua;
-- tests tests/carnaval_test.lua; server/README.md "Ember Carnival (O923)", docs/CARNAVAL.md). Open in its window only
-- (the Friday before Carnival Tuesday 00:00 to Ash Wednesday 14:00, Brasilia time, from Easter), or while a gamemaster
-- forces it (/carnaval on | off | auto, the admin panel's Events > Ember Carnival, the event hook "ember_carnival").
--   revelers   a natural respawn of a hunt monster becomes a masked reveler at 1 in spawn.oneIn: the same monster in its
--              band's carnival colours (EventCallback.onSpawn after the Christmas monsters'); its fall gives confete to
--              every player with confete.minShare of its damage
--   parade     at 20:00 Brasilia a column of Ember Revelers (NPCs) walks a loop from every temple; the players that follow
--              it to the end get the parade gift, once a Brasilia day a character
--   King Momo  the confete exchange beside a temple while open: head pieces and a cape (pair 83 wear), fireworks, orbs
--   expiry     confete left after its season's window turns into bank gold at the next login or tick
--   protocol   opcode cfg.opcode (134), JSON {action, data}: server -> client "state" {...}, "open" {}, "hide" {};
--              client -> server "state" {}, "buy" {k}, "fire" {}
-- Testers (O650) take no confete, no gift and use no exchange. Lua 5.1 / LuaJIT compatible.

if not ChaosCarnavalCore then
	dofile("data/scripts/chaos/carnaval_core.lua")
end
ChaosCarnavalConfig = dofile("data/scripts/chaos/carnaval_config.lua")

ChaosCarnaval = ChaosCarnaval or {}
local X = ChaosCarnaval
local K = ChaosCarnavalCore
local cfg = ChaosCarnavalConfig
local hunting = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
local OPCODE = (ChaosOpcodes and ChaosOpcodes.carnaval) or cfg.opcode
X.cfg = cfg
X.alive = X.alive or {} -- creature id -> cell key
X.state = X.state or {alive = 0, cells = {}}
X.parades = X.parades or {} -- town id -> parade
X.fireAt = X.fireAt or {} -- player guid -> ms of the last rocket

local function log(text)
	print("[carnaval] " .. text)
end

local function call(f, ...)
	local ok, v = pcall(f, ...)
	if ok then
		return v
	end
	return nil
end

local function tell(player, key, ...)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(player, key, ...))
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end

local function isTester(player)
	return Chaos.isTester ~= nil and Chaos.isTester(player) == true
end

local function effect(pos, name)
	local e = rawget(_G, name or "")
	if e and pos then
		pcall(function() pos:sendMagicEffect(e) end)
	end
end

local function nowMs()
	if os.mtime then
		return os.mtime()
	end
	return os.time() * 1000
end

function X.force()
	local v = tonumber(Game.getStorageValue(cfg.globalStorage.force)) or 0
	return v > 0 and v or 0
end

function X.isOpen(t)
	return K.isOpen(cfg, t or os.time(), X.force())
end

-- ------------------------------------------------------------------ confete
local function stor(player, key)
	return math.max(0, tonumber(player:getStorageValue(key)) or 0)
end

-- leftover confete of an ended season turns into bank gold; returns the gold
function X.expire(player, t, open)
	local count = stor(player, cfg.storage.confete)
	local season = stor(player, cfg.storage.season)
	if not K.shouldExpire(cfg, count, season, t or os.time(), open) then
		return 0
	end
	local gold = K.expiryGold(cfg, count, player:getLevel(), hunting)
	player:setStorageValue(cfg.storage.confete, 0)
	player:setStorageValue(cfg.storage.fireworks, 0)
	if gold > 0 then
		player:setBankBalance(player:getBankBalance() + gold)
	end
	tell(player, cfg.messages.expired, count, gold)
	log(string.format("%s: %d confete of %d turned into %d gold", player:getName(), count, season, gold))
	return gold
end

function X.addConfete(player, n)
	local t = os.time()
	X.expire(player, t, X.open)
	local have = stor(player, cfg.storage.confete) + n
	player:setStorageValue(cfg.storage.confete, have)
	player:setStorageValue(cfg.storage.season, K.season(cfg, t))
	return have
end

-- ------------------------------------------------------------------ the client state
local function cosmeticOwned(account, key)
	return ChaosCosmetics and ChaosCosmetics.owns and call(ChaosCosmetics.owns, account, key) == true
end

function X.nearMomo(player)
	local m = X.momo
	return m ~= nil and K.near(player:getPosition(), m.pos, cfg.momo.reach or 4)
end

function X.sendState(player)
	local owned = {}
	local account = player:getAccountId()
	for _, o in ipairs(cfg.shop) do
		if o.kind == "cosmetic" and cosmeticOwned(account, o.cosmetic) then
			owned[o.key] = true
		end
	end
	local t = os.time()
	send(player, "state", K.state(cfg, t, X.open, {confete = stor(player, cfg.storage.confete),
		fireworks = stor(player, cfg.storage.fireworks), owned = owned, near = X.nearMomo(player),
		giftTaken = player:getStorageValue(cfg.storage.giftDay) == K.dayKey(cfg, t)}))
end

local function eachPlayer(fn)
	for _, p in ipairs(Game.getPlayers() or {}) do
		pcall(fn, p)
	end
end

-- ------------------------------------------------------------------ King Momo
local function walkable(x, y, z)
	local tile = Tile(Position(x, y, z))
	return tile ~= nil and tile:getGround() ~= nil and not tile:hasProperty(CONST_PROP_BLOCKSOLID) and
		not tile:getHouse() and not tile:getTopCreature()
end

local function templeOf(townId)
	local town = Town and call(Town, townId)
	return town and call(function() return town:getTemplePosition() end)
end

function X.placeMomo()
	if X.momo or not Game.createNpc then
		return
	end
	local temple = templeOf(cfg.momo.town)
	if not temple then
		log("no temple of town " .. tostring(cfg.momo.town) .. ": King Momo stays away")
		return
	end
	for _, o in ipairs(cfg.momo.offsets) do
		local x, y = temple.x + o[1], temple.y + o[2]
		if walkable(x, y, temple.z) then
			local npc = call(Game.createNpc, cfg.momo.name, Position(x, y, temple.z))
			if npc then
				X.momo = {cid = npc:getId(), pos = {x = x, y = y, z = temple.z}}
				effect(Position(x, y, temple.z), "CONST_ME_FIREWORK_YELLOW")
				return
			end
		end
	end
	log("no free tile beside the temple: King Momo stays away")
end

function X.removeMomo()
	local m = X.momo
	X.momo = nil
	if m then
		pcall(function()
			local npc = Npc(m.cid)
			if npc then
				npc:remove()
			end
		end)
	end
end

-- ------------------------------------------------------------------ the revelers
local function cellAdd(key, n)
	local c = X.state.cells
	c[key] = math.max(0, (c[key] or 0) + n)
	if c[key] == 0 then
		c[key] = nil
	end
end

local function forget(cid)
	local key = X.alive[cid]
	if key then
		X.alive[cid] = nil
		X.state.alive = math.max(0, X.state.alive - 1)
		cellAdd(key, -1)
	end
end

function X.clearRevelers()
	local n = 0
	for cid in pairs(X.alive) do
		local m = Monster(cid)
		if m then
			effect(m:getPosition(), "CONST_ME_POFF")
			m:remove()
			n = n + 1
		end
	end
	X.alive, X.state = {}, {alive = 0, cells = {}}
	return n
end

local function isBoss(monster)
	local mt = monster:getType()
	if mt and call(function() return mt:isBoss() end) then
		return true
	end
	return ChaosTierConfig and ChaosTierConfig.bosses and ChaosTierConfig.bosses[monster:getName():lower()] and true or false
end

local function excluded(pos)
	if ChaosTreasureGoblin and ChaosTreasureGoblin.excludedAt then
		local v = call(ChaosTreasureGoblin.excludedAt, pos)
		return v ~= false
	end
	local tile = Tile(pos)
	return not tile or tile:hasFlag(TILESTATE_PROTECTIONZONE) or tile:getHouse() ~= nil
end

local function poolLevel(monster)
	if ChaosLoot and ChaosLoot.poolLevelOf then
		return call(ChaosLoot.poolLevelOf, monster) or 0
	end
	return 0
end

function X.dress(monster, band)
	local c = cfg.bands[band] and cfg.bands[band].colours
	if not c then
		return
	end
	pcall(function()
		local o = monster:getOutfit()
		o.lookHead, o.lookBody, o.lookLegs, o.lookFeet = c[1], c[2], c[3], c[4]
		monster:setOutfit(o)
	end)
end

local spawnCb = EventCallback
spawnCb.onSpawn = function(self, position, startup, artificial)
	if artificial or startup or not X.open then
		return true
	end
	if ChaosDungeons and ChaosDungeons.runAt and ChaosDungeons.runAt(position) then
		return true
	end
	if ChaosTrials and ChaosTrials.runAt and ChaosTrials.runAt(position) then
		return true
	end
	local HT = ChaosHuntTeleports
	if HT and HT.isDisplaySpot and HT.isDisplaySpot(position) then
		return true
	end
	local info = {pos = position, natural = true, startup = false, summon = self:getMaster() ~= nil, boss = isBoss(self),
		poolLevel = poolLevel(self)}
	local band = K.mayReplace(cfg, X.state, info, math.random(1, cfg.spawn.oneIn))
	if not band or excluded(position) then
		return true
	end
	local key = K.cellOf(cfg, position)
	X.state.alive = X.state.alive + 1
	cellAdd(key, 1)
	local name = self:getName()
	local pos = Position(position.x, position.y, position.z)
	addEvent(function()
		local m = Game.createMonster(name, pos, true, false)
		if m then
			X.alive[m:getId()] = key
			X.dress(m, band)
			m:registerEvent("ChaosCarnavalRevelerDeath")
			effect(pos, cfg.parade.effects[math.random(1, #cfg.parade.effects)])
		else
			X.state.alive = math.max(0, X.state.alive - 1)
			cellAdd(key, -1)
		end
	end, cfg.spawn.delayMs or 50)
	-- the masked twin takes the respawn's place; the spawn block tries again after its normal interval
	return false
end
spawnCb:register(-8) -- after the treasure goblin's (-10) and the Christmas monsters' (-9)

local death = CreatureEvent("ChaosCarnavalRevelerDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller)
	local cid = creature:getId()
	if not X.alive[cid] then
		return true
	end
	forget(cid)
	effect(creature:getPosition(), "CONST_ME_GIFT_WRAPS")
	for _, id in ipairs(K.sharers(cfg, creature:getDamageMap() or {})) do
		local p = Player(id)
		if p and not isTester(p) then
			local n = math.random(cfg.confete.count[1], cfg.confete.count[2])
			local have = X.addConfete(p, n)
			tell(p, cfg.messages.confete, n, have)
		end
	end
	return true
end
death:register()

-- ------------------------------------------------------------------ the parade
local function revelerWalkable(x, y, z)
	local tile = Tile(Position(x, y, z))
	return tile ~= nil and tile:getGround() ~= nil and not tile:hasProperty(CONST_PROP_BLOCKSOLID) and not tile:getHouse()
end

local function townIds()
	local out = {}
	local skip = {}
	for _, id in ipairs(cfg.parade.skipTowns or {}) do
		skip[id] = true
	end
	if cfg.parade.towns then
		for _, id in ipairs(cfg.parade.towns) do
			if not skip[id] then
				out[#out + 1] = id
			end
		end
		return out
	end
	for _, town in ipairs(Game.getTowns and Game.getTowns() or {}) do
		local id = call(function() return town:getId() end)
		if id and not skip[id] then
			out[#out + 1] = id
		end
	end
	return out
end

function X.giveGift(player, today)
	local ok, why = K.canGift(cfg, player:getLevel(), player:getStorageValue(cfg.storage.giftDay), today)
	if not ok then
		if why == "already" then
			tell(player, cfg.messages.paradeTaken)
		end
		return false
	end
	player:setStorageValue(cfg.storage.giftDay, today)
	local gold = K.giftGold(cfg, player:getLevel(), hunting)
	if gold > 0 then
		player:setBankBalance(player:getBankBalance() + gold)
	end
	X.addConfete(player, cfg.gift.confete)
	for _, o in ipairs(cfg.gift.orbs or {}) do
		Chaos.giveOrInbox(player, o[1], o[2])
	end
	tell(player, cfg.messages.paradeGift, cfg.gift.confete, gold)
	effect(player:getPosition(), "CONST_ME_GIFT_WRAPS")
	X.sendState(player)
	return true
end

local function playersNear(pos, radius)
	local out = {}
	local list = Game.getSpectators(Position(pos.x, pos.y, pos.z), false, true, radius, radius, radius, radius) or {}
	for _, c in ipairs(list) do
		local p = c.getPlayer and c:getPlayer() or nil
		if p and not isTester(p) and K.near(p:getPosition(), pos, radius) then
			out[#out + 1] = p
		end
	end
	return out
end

local function finishParade(townId)
	local p = X.parades[townId]
	X.parades[townId] = nil
	if not p then
		return
	end
	for _, cid in ipairs(p.npcs) do
		pcall(function()
			local npc = Npc(cid)
			if npc then
				npc:remove()
			end
		end)
	end
	local last = p.route[#p.route]
	for _, e in ipairs(cfg.parade.effects) do
		effect(Position(last.x, last.y, last.z), e)
	end
	local nearEnd, byGuid = {}, {}
	for _, pl in ipairs(playersNear(last, cfg.parade.endRadius or 5)) do
		nearEnd[pl:getGuid()] = true
		byGuid[pl:getGuid()] = pl
	end
	local winners = K.winners(cfg, p.seen, #p.route, nearEnd)
	local won = {}
	for _, guid in ipairs(winners) do
		local pl = byGuid[guid]
		if pl then
			won[guid] = true
			X.giveGift(pl, p.day)
		end
	end
	for guid, pl in pairs(byGuid) do
		if not won[guid] then
			tell(pl, (p.seen[guid] or 0) > 0 and cfg.messages.paradeShort or cfg.messages.paradeEnd)
		end
	end
end

local function step(townId)
	local p = X.parades[townId]
	if not p then
		return
	end
	if not X.open then
		finishParade(townId)
		return
	end
	p.step = p.step + 1
	local trail = ((cfg.parade.size or 1) - 1) * ((cfg.parade.gap or 1) + 1)
	if p.step > #p.route + trail then
		finishParade(townId)
		return
	end
	local column = K.columnAt(cfg, p.route, math.min(p.step, #p.route + trail))
	for i, cid in ipairs(p.npcs) do
		local at = column[i]
		if at then
			pcall(function()
				local npc = Npc(cid)
				if npc then
					npc:teleportTo(Position(at.x, at.y, at.z), true)
				end
			end)
		end
	end
	if p.step <= #p.route then
		local head = p.route[p.step]
		for _, pl in ipairs(playersNear(head, cfg.parade.followRadius or 4)) do
			local g = pl:getGuid()
			p.seen[g] = (p.seen[g] or 0) + 1
		end
		if p.step % 4 == 0 then
			effect(Position(head.x, head.y, head.z), cfg.parade.effects[(p.step / 4) % #cfg.parade.effects + 1])
		end
	end
	addEvent(step, cfg.parade.stepMs or 900, townId)
end

function X.startParade(townId, day)
	if X.parades[townId] or not Game.createNpc then
		return false
	end
	local temple = templeOf(townId)
	if not temple then
		return false
	end
	local route = K.route(cfg, temple, revelerWalkable)
	if #route < 4 then
		log("town " .. townId .. ": the temple yard has no room for the parade")
		return false
	end
	local p = {town = townId, route = route, step = 0, npcs = {}, seen = {}, day = day}
	local first = route[1]
	for i = 1, cfg.parade.size or 1 do
		local npc = call(Game.createNpc, cfg.parade.npc, Position(first.x, first.y, first.z))
		if npc then
			p.npcs[#p.npcs + 1] = npc:getId()
			local c = cfg.parade.colours[(i - 1) % #cfg.parade.colours + 1]
			pcall(function()
				local o = npc:getOutfit()
				o.lookHead, o.lookBody, o.lookLegs, o.lookFeet = c[1], c[2], c[3], c[4]
				npc:setOutfit(o)
			end)
		end
	end
	X.parades[townId] = p
	effect(Position(first.x, first.y, first.z), "CONST_ME_FIREWORK_RED")
	addEvent(step, cfg.parade.stepMs or 900, townId)
	return true
end

function X.startParades(day)
	local n = 0
	for _, id in ipairs(townIds()) do
		if X.startParade(id, day) then
			n = n + 1
		end
	end
	if n > 0 then
		Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.paradeStart)
	end
	log(string.format("the parade left %d temples", n))
	return n
end

-- ------------------------------------------------------------------ open / shut, the tick
function X.setOpen(open, quiet)
	if open == X.open then
		return
	end
	X.open = open
	if open then
		X.placeMomo()
	else
		X.removeMomo()
		local n = X.clearRevelers()
		if n > 0 then
			log("the carnival shut: " .. n .. " revelers removed")
		end
		for id in pairs(X.parades) do
			finishParade(id)
		end
	end
	if not quiet then
		Chaos.broadcast(MESSAGE_STATUS_WARNING, open and cfg.messages.opened or cfg.messages.closed)
	end
	eachPlayer(function(p)
		if open then
			X.sendState(p)
		else
			send(p, "hide")
		end
	end)
end

function X.tick(quiet)
	local t = os.time()
	X.setOpen(X.isOpen(t), quiet)
	if ChaosEvents and ChaosEvents.dynamic then
		ChaosEvents.dynamic.carnaval = X.open and {id = "carnaval", name = cfg.calendar.name,
			description = cfg.calendar.description, untilTime = t + 2 * (cfg.tickSeconds or 30)} or nil
	end
	if X.open then
		if K.paradeWarn(cfg, t) and X.warnDay ~= K.dayKey(cfg, t) then
			X.warnDay = K.dayKey(cfg, t)
			Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.warn, cfg.parade.warnMinutes)
		end
		local due, today = K.paradeDue(cfg, t, X.paradeDay)
		if due then
			X.paradeDay = today
			X.startParades(today)
		end
	end
	eachPlayer(function(p) X.expire(p, t, X.open) end)
	for cid in pairs(X.alive) do
		if not Monster(cid) then
			forget(cid)
		end
	end
end

function X.setForce(mode)
	local f = K.forceOf(mode)
	if f == nil then
		return nil, "Use on, off or auto."
	end
	Game.setStorageValue(cfg.globalStorage.force, f)
	X.tick(false)
	return X.status()
end

function X.status()
	local f = X.force()
	local t = os.time()
	local s, e = K.windowRange(cfg, t)
	local fmt = "!%Y-%m-%d %H:%M"
	local off = (cfg.utcOffsetMinutes or -180) * 60
	return string.format("Ember Carnival: %s (%s; window %s - %s Brasilia; revelers %d; parades running %d; King Momo %s)",
		X.open and "OPEN" or "shut", f == 1 and "forced open" or (f == 2 and "forced shut" or "the window decides"),
		os.date(fmt, s + off), os.date(fmt, e + off), X.state.alive, (function()
			local n = 0
			for _ in pairs(X.parades) do n = n + 1 end
			return n
		end)(), X.momo and "placed" or "away")
end

-- ------------------------------------------------------------------ the exchange and the fireworks
function X.buy(player, key)
	if isTester(player) then
		tell(player, cfg.messages.testers)
		return false
	end
	if not X.open then
		tell(player, cfg.messages.shut)
		return false
	end
	if not X.nearMomo(player) then
		tell(player, cfg.messages.far)
		return false
	end
	local offer = K.offer(cfg, key)
	if not offer then
		return false
	end
	local account = player:getAccountId()
	local owned = false
	if offer.kind == "cosmetic" then
		if not (ChaosCosmetics and ChaosCosmetics.owns and ChaosCosmetics.grant) then
			tell(player, cfg.messages.failed)
			return false
		end
		owned = cosmeticOwned(account, offer.cosmetic)
	end
	local have = stor(player, cfg.storage.confete)
	local ok, why = K.buyCheck(offer, have, owned)
	if not ok then
		if why == "owned" then
			tell(player, cfg.messages.owned, Chaos.t(player, offer.name))
		else
			tell(player, cfg.messages.confeteLow, offer.price, have)
		end
		return false
	end
	player:setStorageValue(cfg.storage.confete, have - offer.price)
	if offer.kind == "cosmetic" then
		if not call(ChaosCosmetics.grant, account, offer.cosmetic, "carnaval") then
			player:setStorageValue(cfg.storage.confete, have)
			tell(player, cfg.messages.failed)
			return false
		end
	elseif offer.kind == "fireworks" then
		player:setStorageValue(cfg.storage.fireworks, stor(player, cfg.storage.fireworks) + offer.charges)
	else
		for _, it in ipairs(offer.items) do
			Chaos.giveOrInbox(player, it[1], it[2])
		end
	end
	tell(player, cfg.messages.bought, offer.price, Chaos.t(player, offer.name))
	effect(player:getPosition(), "CONST_ME_GIFT_WRAPS")
	log(string.format("%s traded %d confete for %s", player:getName(), offer.price, offer.key))
	X.sendState(player)
	return true
end

function X.fire(player)
	local charges = stor(player, cfg.storage.fireworks)
	if charges <= 0 then
		tell(player, cfg.messages.noFireworks)
		return false
	end
	local g = player:getGuid()
	local ms = nowMs()
	if ms - (X.fireAt[g] or -math.huge) < (cfg.fireworks.cooldownMs or 3000) then
		tell(player, cfg.messages.fireworksWait)
		return false
	end
	X.fireAt[g] = ms
	player:setStorageValue(cfg.storage.fireworks, charges - 1)
	local pos = player:getPosition()
	for i, o in ipairs(cfg.fireworks.ring) do
		local e = cfg.fireworks.effects[(i - 1) % #cfg.fireworks.effects + 1]
		effect(Position(pos.x + o[1], pos.y + o[2], pos.z), e)
	end
	X.sendState(player)
	return true
end

-- ------------------------------------------------------------------ protocol, login
local ext = CreatureEvent("ChaosCarnavalExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = type(buffer) == "table" and buffer or Chaos.decode(buffer)
	if type(m) ~= "table" then
		return
	end
	local data = type(m.data) == "table" and m.data or {}
	if m.action == "state" then
		X.sendState(player)
	elseif m.action == "buy" and type(data.k) == "string" then
		X.buy(player, data.k)
	elseif m.action == "fire" then
		X.fire(player)
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosCarnavalLogin")
function login.onLogin(player)
	player:registerEvent("ChaosCarnavalExtended")
	pcall(X.expire, player, os.time(), X.open)
	if X.open then
		local cid = player:getId()
		addEvent(function()
			local p = Player(cid)
			if p then
				X.sendState(p)
			end
		end, 2000)
	end
	return true
end
login:type("login")
login:register()

-- ------------------------------------------------------------------ startup and the tick
local startup = GlobalEvent("ChaosCarnavalStartup")
function startup.onStartup()
	X.open = nil
	local ok, err = pcall(X.tick, true)
	if not ok then
		log("startup failed: " .. tostring(err))
	end
	log(X.status())
	return true
end
startup:register()

local ticker = GlobalEvent("ChaosCarnavalTick")
function ticker.onThink(interval)
	local ok, err = pcall(X.tick, false)
	if not ok then
		log("tick: " .. tostring(err))
	end
	return true
end
ticker:interval((cfg.tickSeconds or 30) * 1000)
ticker:register()

-- ------------------------------------------------------------------ staff
local function groupOf(player)
	local ok, g = pcall(function() return player:getGroup():getId() end)
	return ok and g or 0
end

local talk = TalkAction("/carnaval")
function talk.onSay(player, words, param)
	if groupOf(player) < (cfg.staffGroup or 4) then
		return true
	end
	local cmd = (tostring(param or ""):match("^%s*(%S*)") or ""):lower()
	local text
	if cmd == "" or cmd == "status" then
		text = X.status()
	elseif groupOf(player) < (cfg.switchGroup or 5) then
		text = "Opening or shutting the Ember Carnival needs group " .. (cfg.switchGroup or 5) .. "."
	elseif cmd == "parade" then
		text = X.open and string.format("parades started: %d", X.startParades(K.dayKey(cfg, os.time())))
			or "The Ember Carnival is shut: no parade."
	else
		local s, why = X.setForce(cmd)
		text = s or why
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, "[carnaval] " .. text)
	return false
end
talk:separator(" ")
talk:register()

-- the admin panel (Events > Ember Carnival; the admin app's "panel" remote commands run it too)
ChaosAdminPending = ChaosAdminPending or {}
ChaosAdminPending["events.carnaval"] = {id = "events.carnaval", category = "events", name = "Ember Carnival",
	description = "The Carnival event (Carnaval das Brasas): its state, force it open / shut (auto: the window decides), or start a parade now.",
	minGroup = 5, confirm = true,
	params = {{name = "mode", label = "Mode", type = "select", options = {{value = "status", label = "Status"},
		{value = "on", label = "Open now"}, {value = "off", label = "Shut now"}, {value = "auto", label = "Window decides"},
		{value = "parade", label = "Parade now"}}}},
	handler = function(actor, p)
		if p.mode == "status" then
			return true, X.status()
		elseif p.mode == "parade" then
			if not X.open then
				return false, "The Ember Carnival is shut: no parade."
			end
			return true, string.format("parades started: %d", X.startParades(K.dayKey(cfg, os.time())))
		end
		local s, why = X.setForce(p.mode)
		if not s then
			return false, why
		end
		return true, s
	end}
-- the event hook (Events > Start / Stop event)
ChaosAdminHooks = ChaosAdminHooks or {}
ChaosAdminHooks.ember_carnival = {name = "ember_carnival", kind = "event",
	description = "Ember Carnival: start forces it open, stop sets it back to its window (carnaval.lua)",
	start = function() return X.setForce("on") end,
	stop = function() return X.setForce("auto") end}

return X
