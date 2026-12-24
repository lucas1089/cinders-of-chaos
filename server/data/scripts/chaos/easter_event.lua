-- Ember Easter / Páscoa das Brasas, the engine side (O924; pure logic easter_event_core.lua, numbers easter_event_config.lua;
-- tests tests/easter_event_test.lua; client game_easter on extended opcode 143; server/README.md "Ember Easter (O924)",
-- docs/PASCOA.md). Open from Palm Sunday to the Sunday after Easter, Brasilia time (data/lib/chaos_easter.lua).
--   eggs      a hunt kill drops an ember egg on the ground now and then (EventCallback onDropLoot, the corpse owner's
--             daily cap); summons, bosses and the instanced modes never
--   egg hunt  every Brasilia day eggs hide beside the temples (cfg.hunt); the first character to use one takes its gift
--             (table chaos_easter_finds keeps the finds of the day across restarts)
--   boss      the Ancestral Egg hatches at 18:00 in a hunt of a random band (announced 10 minutes before), crumbles after
--             30 minutes; every character that hurt it gets bonus eggs once a day
--   exchange  Ovidia the Egg Keeper beside Cinderhold's temple; the window (game_easter) opens with her words (no chat
--             command: the players have only !bless, tests/no_player_talkactions_test.lua)
--   end       eggs left in the backpack turn into bank gold once the window is over (login and tick)
--   staff     /pascoa [status | on | off | auto], the admin panel's Events > Ember Easter and the event hook "ember_easter"
-- Testers (O650) take no egg, find no egg and use no exchange. Lua 5.1 / LuaJIT compatible.

if not ChaosEasterEventCore then
	dofile("data/scripts/chaos/easter_event_core.lua")
end

ChaosEasterEvent = ChaosEasterEvent or {}
local X = ChaosEasterEvent
local E = ChaosEasterEventCore
local cfg = dofile("data/scripts/chaos/easter_event_config.lua")
local OPCODE = ChaosOpcodes.easter or cfg.opcode -- 143, game_easter
local hunting = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
X.cfg = cfg
X.found = X.found or {} -- day -> spot id -> true (a cache of the table)
X.eggs = X.eggs or {} -- spot id -> {pos, day} of the hidden egg on the ground
X.rolled = X.rolled or {} -- monster id -> true (one roll a kill)

local function log(text)
	print("[easter] " .. text)
end

local function call(f, ...)
	local ok, v = pcall(f, ...)
	if ok then
		return v
	end
	return nil
end

local function tell(player, key, ...)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, key, ...))
end

local function itemName(id)
	return call(function() return ItemType(id):getName() end) or tostring(id)
end

local function isTester(player)
	return Chaos.isTester and Chaos.isTester(player) == true
end

-- ------------------------------------------------------------------ open / shut
function X.force()
	return Chaos.keptValue(cfg.globalStorage.force, cfg.keptAs.force)
end

function X.isOpen(t)
	return E.isOpen(cfg, t or os.time(), X.force())
end

local function townTemple(id)
	local town = call(Town, id)
	if not town then
		return nil
	end
	return call(function() return town:getTemplePosition() end)
end

local function placeNpc()
	local NP = rawget(_G, "ChaosNpcPlace")
	local temple = townTemple(cfg.npc.town)
	if NP and temple then
		X.npc = call(NP.place, cfg.npc.name, temple, cfg.npc.offsets)
		if X.npc then
			X.npcPos = X.npc:getPosition()
		end
	end
	if not X.npc then
		log("no spot for " .. cfg.npc.name)
	end
end

local function removeNpc()
	if X.npc then
		call(function() X.npc:remove() end)
	end
	X.npc, X.npcPos = nil, nil
end

-- ------------------------------------------------------------------ the finds of the day (table chaos_easter_finds)
local tableReady = false
local function ensureTable()
	if not tableReady then
		tableReady = db.query("CREATE TABLE IF NOT EXISTS `chaos_easter_finds` (`day` int(10) unsigned NOT NULL, " ..
			"`spot` smallint(5) unsigned NOT NULL, `player_id` int(11) NOT NULL, " ..
			"PRIMARY KEY (`day`, `spot`)) ENGINE=InnoDB DEFAULT CHARSET=utf8") and true or false
	end
	return tableReady
end

local function foundOf(day)
	if X.found[day] then
		return X.found[day]
	end
	ensureTable()
	local set = {}
	local id = db.storeQuery("SELECT `spot` FROM `chaos_easter_finds` WHERE `day` = " .. day)
	if id then
		repeat
			set[result.getNumber(id, "spot")] = true
		until not result.next(id)
		result.free(id)
	end
	X.found = {[day] = set} -- only today is kept
	return set
end

local function markFound(day, spot, player)
	foundOf(day)[spot] = true
	db.query("INSERT IGNORE INTO `chaos_easter_finds` (`day`, `spot`, `player_id`) VALUES (" .. day .. ", " .. spot ..
		", " .. player:getGuid() .. ")")
end

-- ------------------------------------------------------------------ the hidden eggs
local function removeEgg(spot)
	local e = X.eggs[spot]
	X.eggs[spot] = nil
	if not e then
		return
	end
	local tile = Tile(e.pos)
	local item = tile and tile:getItemById(cfg.hiddenEgg)
	if item and item:getActionId() == cfg.aid.hidden then
		item:remove()
	end
end

function X.clearEggs()
	for spot in pairs(X.eggs) do
		removeEgg(spot)
	end
	X.eggs = {}
end

local function eggSpot(temple, s)
	local pos = {x = temple.x + s.dx, y = temple.y + s.dy, z = temple.z}
	local ST = rawget(_G, "ChaosSpawnTile")
	if ST and ST.find then
		local p = call(ST.find, pos, {radius = 3, occupied = true, protection = true})
		if p then
			return Position(p.x, p.y, p.z)
		end
		return nil
	end
	return Position(pos.x, pos.y, pos.z)
end

function X.hideEggs(day)
	X.clearEggs()
	X.eggDay = day
	local found = foundOf(day)
	local n = 0
	for _, s in ipairs(E.todaySpots(cfg, day)) do
		local temple = townTemple(s.town)
		local pos = (not found[s.id]) and temple and eggSpot(temple, s)
		if pos then
			local item = Game.createItem(cfg.hiddenEgg, 1, pos)
			if item then
				item:setActionId(cfg.aid.hidden)
				item:setCustomAttribute("easterDay", day)
				item:setCustomAttribute("easterSpot", s.id)
				X.eggs[s.id] = {pos = pos, day = day}
				n = n + 1
			end
		end
	end
	log(n .. " eggs hidden for " .. day)
	return n
end

local function refuse(player)
	if isTester(player) then
		tell(player, cfg.messages.testers)
		return true
	end
	if not X.isOpen() then
		tell(player, cfg.messages.shut)
		return true
	end
	return false
end

local function bankAdd(player, gold)
	if gold > 0 then
		player:setBankBalance(player:getBankBalance() + gold)
	end
end

function X.find(player, item)
	if refuse(player) then
		return true
	end
	local today = E.dayKey(cfg, os.time())
	local day = tonumber(item:getCustomAttribute("easterDay"))
	local spot = tonumber(item:getCustomAttribute("easterSpot"))
	if day ~= today or not spot then
		tell(player, cfg.messages.stale)
		item:remove()
		return true
	end
	local fDay, fCount = player:getStorageValue(cfg.storage.findDay), player:getStorageValue(cfg.storage.findCount)
	local ok, why = E.canFind(cfg, player:getLevel(), fDay, fCount, today, foundOf(today)[spot])
	if not ok then
		if why == "level" then
			tell(player, cfg.messages.lowLevel, cfg.hunt.minLevel)
		elseif why == "taken" then
			tell(player, cfg.messages.taken)
			item:remove()
		else
			tell(player, cfg.messages.findCap, cfg.hunt.perDay)
		end
		return true
	end
	-- marked first: a second use in the same moment finds the spot taken
	markFound(today, spot, player)
	player:setStorageValue(cfg.storage.findDay, today)
	player:setStorageValue(cfg.storage.findCount, (fDay == today and math.max(0, fCount) or 0) + 1)
	local pos = item:getPosition()
	item:remove()
	X.eggs[spot] = nil
	local g = E.rollGift(cfg, player:getLevel(), hunting, math.random)
	bankAdd(player, g.gold)
	Chaos.giveOrInbox(player, cfg.egg, g.eggs)
	tell(player, cfg.messages.found, g.eggs, g.gold)
	for _, o in ipairs(g.orbs) do
		Chaos.giveOrInbox(player, o.item, o.count)
		tell(player, cfg.messages.foundOrb, o.count, itemName(o.item))
	end
	pos:sendMagicEffect(CONST_ME_GIFT_WRAPS or CONST_ME_MAGIC_RED)
	log(string.format("%s found egg %d: %d eggs, %d gold", player:getName(), spot, g.eggs, g.gold))
	X.sendState(player)
	return true
end

local eggUse = Action()
function eggUse.onUse(player, item, fromPosition, target, toPosition, isHotkey)
	return X.find(player, item)
end
eggUse:aid(cfg.aid.hidden)
eggUse:register()

-- ------------------------------------------------------------------ ember eggs from the hunts
local function isBoss(monster)
	local ok, mt = pcall(function() return monster:getType() end)
	if ok and mt then
		local okB, b = pcall(function() return mt:isBoss() end)
		return okB and b == true
	end
	return false
end

local function instanced(pos)
	for _, mod in ipairs({"ChaosDungeons", "ChaosTrials"}) do
		local M = rawget(_G, mod)
		if M and M.runAt and call(M.runAt, pos) then
			return true
		end
	end
	return false
end

function X.onKill(monster, corpse)
	if not X.open or not corpse or monster:getMaster() then
		return
	end
	local id = monster:getId()
	if X.rolled[id] then
		return
	end
	X.rolled[id] = true
	local owner = Player(corpse:getCorpseOwner())
	if not owner or isTester(owner) then
		return
	end
	local pos = corpse:getPosition()
	if instanced(pos) or (Chaos.inAnyInstance and call(Chaos.inAnyInstance, owner)) then
		return
	end
	local today = E.dayKey(cfg, os.time())
	local sameDay = owner:getStorageValue(cfg.storage.dropDay) == today
	local count = sameDay and math.max(0, owner:getStorageValue(cfg.storage.dropCount)) or 0
	local pool = ChaosLoot and ChaosLoot.poolLevelOf and call(ChaosLoot.poolLevelOf, monster) or 0
	local hit = E.dropRoll(cfg, {level = owner:getLevel(), poolLevel = pool, summon = false, boss = isBoss(monster),
		count = count, sameDay = sameDay}, math.random(1, 1000000))
	if not hit then
		return
	end
	owner:setStorageValue(cfg.storage.dropDay, today)
	owner:setStorageValue(cfg.storage.dropCount, count + 1)
	Game.createItem(cfg.egg, 1, pos)
	pos:sendMagicEffect(CONST_ME_FIREWORK_RED or CONST_ME_MAGIC_RED)
	tell(owner, cfg.messages.eggDrop)
end

local drop = EventCallback
drop.onDropLoot = function(self, corpse)
	local ok, err = pcall(X.onKill, self, corpse)
	if not ok then
		log("kill: " .. tostring(err))
	end
end
drop:register(8)

-- ------------------------------------------------------------------ the Ancestral Egg
function X.damageMultOf(attacker)
	local b = X.boss
	if b and attacker and b.cid == call(function() return attacker:getId() end) then
		return b.band.damage or 1
	end
	return 1
end

local function hunts()
	local HT = rawget(_G, "ChaosHuntTeleports")
	if HT and HT.ports then
		return call(HT.ports) or {}
	end
	return {}
end

-- the band and the hunt of today's egg; nil when no hunt of the room fits
function X.pickBoss()
	for _ = 1, #cfg.boss.bands do
		local _, band = E.pickBand(cfg, math.random)
		local list = E.huntsOf(band, hunts())
		if #list > 0 then
			return {band = band, hunt = list[math.random(1, #list)]}
		end
	end
	return nil
end

local function bossSpot(pick)
	local a = pick.hunt.a
	local s = cfg.boss.spot
	local ST = rawget(_G, "ChaosSpawnTile")
	local from = {x = a.x, y = a.y, z = a.z}
	if ST and ST.find then
		for _, d in ipairs({{s.ahead, 0}, {-s.ahead, 0}, {0, s.ahead}, {0, -s.ahead}, {0, 0}}) do
			local p = call(ST.find, {x = a.x + d[1], y = a.y + d[2], z = a.z},
				{radius = s.radius, reachFrom = from, maxPath = s.maxPath, box = s.ahead + s.radius})
			if p then
				return Position(p.x, p.y, p.z)
			end
		end
		return nil
	end
	return Position(a.x, a.y, a.z)
end

local function huntName(pick)
	return pick.hunt.n or pick.hunt.i or "?"
end

function X.announce()
	X.pick = X.pick or X.pickBoss()
	if not X.pick then
		log("no hunt for the Ancestral Egg")
		return false
	end
	Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.announce, cfg.boss.announceMinutes, huntName(X.pick),
		X.pick.band.from, X.pick.band.to)
	return true
end

function X.spawnBoss(day)
	Game.setStorageValue(cfg.globalStorage.bossDay, day)
	local pick = X.pick or X.pickBoss()
	X.pick = nil
	if not pick then
		log("no hunt for the Ancestral Egg")
		return nil
	end
	local pos = bossSpot(pick)
	local m = pos and Game.createMonster(cfg.boss.name, pos, false, true)
	if not m then
		log("the Ancestral Egg found no tile at " .. huntName(pick))
		return nil
	end
	local hp = Chaos.scaleHealth(pick.band.health, pick.band.level)
	m:setMaxHealth(hp)
	Chaos.heal(m, hp - m:getHealth())
	m:registerEvent("ChaosEasterBossDeath")
	X.boss = {cid = m:getId(), band = pick.band, hunt = huntName(pick), day = day, untilTime = os.time() + cfg.boss.stayMinutes * 60}
	Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.hatched, huntName(pick), pick.band.from, pick.band.to)
	log(string.format("the Ancestral Egg hatched at %s (band %d-%d, %d health)", huntName(pick), pick.band.from,
		pick.band.to, hp))
	return m
end

-- the egg of the day is over (slain or crumbled): kept over a restart. A crash in the middle of the fight does not count,
-- the egg hatches again while its time lasts
local function bossOver(day)
	Chaos.keepValue(cfg.globalStorage.bossDay, cfg.keptAs.bossDay, day)
end

function X.removeBoss(quiet)
	local b = X.boss
	X.boss = nil
	if not b then
		return
	end
	bossOver(b.day)
	local m = Monster(b.cid)
	if m then
		m:getPosition():sendMagicEffect(CONST_ME_POFF)
		m:remove()
		if not quiet then
			Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.crumbled)
		end
	end
end

local death = CreatureEvent("ChaosEasterBossDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller, lastHitUnjustified, mostDamageUnjustified)
	local today = E.dayKey(cfg, os.time())
	for cid in pairs(call(function() return creature:getDamageMap() end) or {}) do
		local p = Player(cid)
		if p and not isTester(p) and p:getStorageValue(cfg.storage.bossDay) ~= today then
			p:setStorageValue(cfg.storage.bossDay, today)
			Chaos.giveOrInbox(p, cfg.egg, cfg.boss.bonusEggs)
			tell(p, cfg.messages.bossBonus, cfg.boss.bonusEggs)
		end
	end
	bossOver(X.boss and X.boss.day or today)
	X.boss = nil
	Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.slain)
	return true
end
death:register()

-- ------------------------------------------------------------------ the exchange
local function owns(account, key)
	return ChaosCosmetics and ChaosCosmetics.owns and call(ChaosCosmetics.owns, account, key) == true
end

local function nearNpc(player)
	local n = X.npcPos
	if not n then
		return false
	end
	local p = player:getPosition()
	return p.z == n.z and math.abs(p.x - n.x) <= cfg.npc.range and math.abs(p.y - n.y) <= cfg.npc.range
end

local function cosmeticName(key)
	if ChaosCosmeticsCore and ChaosCosmeticsConfig then
		local c = ChaosCosmeticsCore.byKey(ChaosCosmeticsConfig, key)
		return c and c.name or key
	end
	return key
end

local function giveItems(player, items)
	local names = {}
	for _, it in ipairs(items) do
		Chaos.giveOrInbox(player, it[1], it[2])
		names[#names + 1] = it[2] .. " " .. itemName(it[1])
	end
	return table.concat(names, ", ")
end

function X.buy(player, key)
	if refuse(player) then
		return false
	end
	local offer = E.offer(cfg, key)
	if not offer then
		return false
	end
	if not nearNpc(player) then
		tell(player, cfg.messages.far)
		return false
	end
	local account = player:getAccountId()
	if offer.kind ~= "items" and not (ChaosCosmetics and ChaosCosmetics.grant) then
		tell(player, cfg.messages.failed)
		return false
	end
	local eggs = player:getItemCount(cfg.egg)
	local ok, why = E.buyCheck(offer, eggs, offer.kind == "cosmetic" and owns(account, offer.cosmetic))
	if not ok then
		if why == "owned" then
			tell(player, cfg.messages.owned, cosmeticName(offer.cosmetic))
		else
			tell(player, cfg.messages.eggs, offer.price, eggs)
		end
		return false
	end
	if not player:removeItem(cfg.egg, offer.price) then
		tell(player, cfg.messages.failed)
		return false
	end
	local got
	if offer.kind == "cosmetic" then
		if not call(ChaosCosmetics.grant, account, offer.cosmetic, "easter") then
			Chaos.giveOrInbox(player, cfg.egg, offer.price)
			tell(player, cfg.messages.failed)
			return false
		end
		got = cosmeticName(offer.cosmetic)
	elseif offer.kind == "box" then
		local r = E.rollBox(cfg, math.random, function(k) return owns(account, k) end)
		local text
		if r.kind == "items" then
			text = giveItems(player, r.items)
		elseif r.kind == "eggs" then
			Chaos.giveOrInbox(player, cfg.egg, r.eggs)
			text = Chaos.t(player, cfg.messages.basketEggs, r.eggs)
		elseif call(ChaosCosmetics.grant, account, r.cosmetic, "easter") then
			text = cosmeticName(r.cosmetic)
		else
			Chaos.giveOrInbox(player, cfg.egg, cfg.boxFallbackEggs)
			text = Chaos.t(player, cfg.messages.basketEggs, cfg.boxFallbackEggs)
		end
		got = Chaos.t(player, offer.name)
		tell(player, cfg.messages.bought, offer.price, got)
		tell(player, cfg.messages.basket, text)
		got = nil
	else
		giveItems(player, offer.items)
		got = Chaos.t(player, offer.name)
	end
	if got then
		tell(player, cfg.messages.bought, offer.price, got)
	end
	player:getPosition():sendMagicEffect(CONST_ME_GIFT_WRAPS or CONST_ME_MAGIC_RED)
	log(string.format("%s traded %d eggs for %s", player:getName(), offer.price, offer.key))
	return true
end

-- ------------------------------------------------------------------ the client window (opcode 143)
local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end
X.send = send

function X.stateOf(player)
	local now = os.time()
	local today = E.dayKey(cfg, now)
	local owned = {}
	for _, o in ipairs(cfg.shop) do
		if o.kind == "cosmetic" and owns(player:getAccountId(), o.cosmetic) then
			owned[o.cosmetic] = true
		end
	end
	local boss
	if X.boss then
		boss = {name = X.boss.hunt, from = X.boss.band.from, to = X.boss.band.to, stage = "up"}
	elseif X.pick then
		boss = {name = huntName(X.pick), from = X.pick.band.from, to = X.pick.band.to, stage = "soon"}
	end
	local function todayVal(dayKey, valKey)
		return player:getStorageValue(dayKey) == today and math.max(0, player:getStorageValue(valKey)) or 0
	end
	return E.state(cfg, {t = now, open = X.isOpen(now), eggs = player:getItemCount(cfg.egg),
		dropCount = todayVal(cfg.storage.dropDay, cfg.storage.dropCount),
		findCount = todayVal(cfg.storage.findDay, cfg.storage.findCount), boss = boss, owned = owned})
end

function X.sendState(player)
	send(player, "state", X.stateOf(player))
end

function X.onOpcode(player, buffer)
	if isTester(player) then
		return
	end
	local msg = Chaos.decode(buffer)
	if type(msg) ~= "table" then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	if msg.action == "refresh" then
		X.sendState(player)
	elseif msg.action == "buy" and type(data.k) == "string" then
		X.buy(player, data.k)
		X.sendState(player)
	end
end

local opcode = CreatureEvent("ChaosEasterOpcode")
function opcode.onExtendedOpcode(player, op, buffer)
	if op ~= OPCODE then
		return
	end
	local okRun, err = pcall(X.onOpcode, player, buffer)
	if not okRun then
		log("opcode: " .. tostring(err))
	end
end
opcode:type("extendedopcode")
opcode:register()


-- ------------------------------------------------------------------ the eggs left after the window
function X.convert(player, t)
	t = t or os.time()
	-- only after the window has ended: a staff /pascoa off inside the window keeps the eggs for its return
	if X.isOpen(t) or E.inWindow(cfg, t) then
		return 0
	end
	local year = E.lastEndedYear(cfg, t)
	if player:getStorageValue(cfg.storage.convertYear) >= year then
		return 0
	end
	player:setStorageValue(cfg.storage.convertYear, year)
	local eggs = player:getItemCount(cfg.egg)
	if eggs <= 0 or isTester(player) then
		return 0
	end
	if not player:removeItem(cfg.egg, eggs) then
		return 0
	end
	local gold = E.leftoverGold(cfg, eggs, player:getLevel(), hunting)
	bankAdd(player, gold)
	tell(player, cfg.messages.converted, eggs, gold)
	log(string.format("%s: %d left-over eggs -> %d gold", player:getName(), eggs, gold))
	return gold
end

local login = CreatureEvent("ChaosEasterLogin")
function login.onLogin(player)
	player:registerEvent("ChaosEasterOpcode")
	pcall(X.convert, player)
	return true
end
login:register()

-- ------------------------------------------------------------------ the tick
function X.setOpen(open, quiet)
	if open == X.open then
		return
	end
	X.open = open
	if not quiet then
		Chaos.broadcast(MESSAGE_STATUS_WARNING, open and cfg.messages.opened or cfg.messages.closed)
	end
	if open then
		placeNpc()
	else
		removeNpc()
		X.clearEggs()
		X.eggDay = nil
		X.pick = nil
		X.removeBoss(true)
	end
end

function X.tick(quiet)
	local now = os.time()
	X.setOpen(X.isOpen(now), quiet)
	if ChaosEvents and ChaosEvents.dynamic then
		ChaosEvents.dynamic.easter = X.open and {id = "easter", name = cfg.calendar.name,
			description = cfg.calendar.description, untilTime = now + 2 * (cfg.tickSeconds or 30)} or nil
	end
	X.rolled = {}
	if not X.open then
		for _, p in ipairs(Game.getPlayers()) do
			pcall(X.convert, p, now)
		end
		return
	end
	local today = E.dayKey(cfg, now)
	if X.eggDay ~= today then
		X.hideEggs(today)
	end
	if X.boss and (not Monster(X.boss.cid) or now >= X.boss.untilTime) then
		X.removeBoss(false)
	end
	local stage = E.bossClock(cfg, now, Chaos.keptValue(cfg.globalStorage.bossDay, cfg.keptAs.bossDay))
	if stage == "announce" and not X.pick then
		X.announce()
	elseif stage == "spawn" and not X.boss then
		X.spawnBoss(today)
	end
end

local startup = GlobalEvent("ChaosEasterStartup")
function startup.onStartup()
	X.open = nil
	local ok, err = pcall(X.tick, true)
	if not ok then
		log("startup failed: " .. tostring(err))
	end
	log("Ember Easter is " .. (X.open and "open" or "shut"))
	return true
end
startup:register()

local ticker = GlobalEvent("ChaosEasterTick")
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
function X.status()
	local now = os.time()
	local f = X.force()
	local y = E.localParts(cfg, now).year
	local s, e = E.windowOf(cfg, y)
	if now > e then
		s, e = E.windowOf(cfg, y + 1)
	end
	local a, b = E.localParts(cfg, s), E.localParts(cfg, e)
	return string.format("Ember Easter: %s (%s; window %02d/%02d - %02d/%02d/%d Brasilia; boss %s)", X.open and "OPEN" or "shut",
		f == 1 and "forced open" or (f == 2 and "forced shut" or "the window decides"), a.day, a.month, b.day, b.month, b.year,
		X.boss and ("up at " .. X.boss.hunt) or "not up")
end

function X.setForce(mode)
	local f = E.forceOf(mode)
	if f == nil then
		return nil, "Use on, off or auto."
	end
	Chaos.keepValue(cfg.globalStorage.force, cfg.keptAs.force, f)
	X.tick(false)
	return X.status()
end

local function groupOf(player)
	local ok, g = pcall(function() return player:getGroup():getId() end)
	return ok and g or 0
end

local talk = TalkAction("/pascoa")
function talk.onSay(player, words, param)
	if groupOf(player) < (cfg.staffGroup or 4) then
		return true
	end
	local cmd = (tostring(param or ""):match("^%s*(%S*)") or ""):lower()
	local text
	if cmd == "" or cmd == "status" then
		text = X.status()
	elseif groupOf(player) < (cfg.switchGroup or 5) then
		text = "Opening or shutting Ember Easter needs group " .. (cfg.switchGroup or 5) .. "."
	else
		local s, why = X.setForce(cmd)
		text = s or why
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, "[pascoa] " .. text)
	return false
end
talk:separator(" ")
talk:register()

-- the admin panel (Events > Ember Easter; the admin app's "panel" remote commands run it too)
ChaosAdminPending = ChaosAdminPending or {}
ChaosAdminPending["events.easter"] = {id = "events.easter", category = "events", name = "Ember Easter",
	description = "The Easter event (Palm Sunday to the Sunday after Easter): its state, or force it open / shut (auto: the window decides).",
	minGroup = 5, confirm = true,
	params = {{name = "mode", label = "Mode", type = "select", options = {{value = "status", label = "Status"},
		{value = "on", label = "Open now"}, {value = "off", label = "Shut now"}, {value = "auto", label = "Window decides"}}}},
	handler = function(actor, p)
		if p.mode == "status" then
			return true, X.status()
		end
		local s, why = X.setForce(p.mode)
		if not s then
			return false, why
		end
		return true, s
	end}
-- the event hook (Events > Start / Stop event)
ChaosAdminHooks = ChaosAdminHooks or {}
ChaosAdminHooks.ember_easter = {name = "ember_easter", kind = "event",
	description = "Ember Easter: start forces it open, stop sets it back to its window (easter_event.lua)",
	start = function() return X.setForce("on") end,
	stop = function() return X.setForce("auto") end}

return X
