-- The Christmas event, the engine side (O795; pure logic xmas_event_core.lua, numbers xmas_event_config.lua; tests
-- tests/xmas_event_test.lua; server/README.md "Christmas event (O795)"). Open exactly while the Christmas decor of O792
-- stands (xmas_decor.lua: the window 1 Dec - 6 Jan Brasilia time, /natal on | off | auto and the admin panel's
-- Events > Christmas decor, the client pair 93 gate): one switch for both.
--   the tree     using the town tree beside the temple (a decor item, cfg.tree) opens a window: today's gift (once a day a
--                character, at most cfg.accountPerDay characters of an account, table chaos_xmas_gifts) and the exchange
--                of christmas tokens for the prizes (Frost Antlers, Snowflake Lace Cape, house decorations, cheap orbs)
--   monsters     a natural respawn of a hunt monster in a band of cfg.monsters becomes that band's Christmas monster at
--                1 in cfg.spawn.oneIn (an EventCallback.onSpawn after the treasure goblin's); they drop christmas tokens
--   tick         every cfg.tickSeconds: the open / shut broadcast, the calendar entry, and when it shuts the Christmas
--                monsters still alive go away
-- Testers (O650) take no gift and use no exchange. Lua 5.1 / LuaJIT compatible.

if not ChaosXmasEventCore then
	dofile("data/scripts/chaos/xmas_event_core.lua")
end
if not ChaosXmasDecorCore then
	dofile("data/scripts/chaos/xmas_decor_core.lua")
end

ChaosXmasEvent = ChaosXmasEvent or {}
local X = ChaosXmasEvent
local E = ChaosXmasEventCore
local cfg = dofile("data/scripts/chaos/xmas_event_config.lua")
local decorCfg = dofile("data/scripts/chaos/xmas_decor_config.lua")
local hunting = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
local okIds, ids = pcall(dofile, "data/lib/chaos_xmas_decor_ids.lua")
X.cfg = cfg
X.alive = X.alive or {} -- creature id -> cell key
X.state = X.state or {alive = 0, cells = {}}
X.taken = X.taken or {} -- "account:day" -> gifts taken (a cache of the table)

local function log(text)
	print("[xmas event] " .. text)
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

-- ------------------------------------------------------------------ open / shut (the decor's switch)
local function force()
	return Chaos.keptValue(decorCfg.globalStorage.force, decorCfg.keptAs.force)
end

function X.isOpen(t)
	local pairOk = ChaosXmasDecor and ChaosXmasDecor.pairOk == true
	return E.isOpen(cfg, decorCfg, t or os.time(), force(), pairOk)
end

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

function X.clearMonsters()
	local n = 0
	for cid in pairs(X.alive) do
		local m = Monster(cid)
		if m then
			m:getPosition():sendMagicEffect(CONST_ME_POFF)
			m:remove()
			n = n + 1
		end
	end
	X.alive, X.state = {}, {alive = 0, cells = {}}
	return n
end

-- the city of the tree: on a campaign map the first one (tools/world_campaign.py campaign_places)
function X.cityName()
	local CC = rawget(_G, "ChaosCampaign")
	if CC and CC.active and CC.active() == true then
		local first = CC.idx and CC.idx.cities and CC.idx.cities[1]
		if first and first.name then
			return first.name
		end
	end
	return "Cinderhold"
end

function X.tick(quiet)
	local open = X.isOpen()
	if open ~= X.open then
		X.open = open
		if not quiet then
			if open then
				Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.opened, X.cityName())
			else
				Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.closed)
			end
		end
		if not open then
			local n = X.clearMonsters()
			if n > 0 then
				log("the event shut: " .. n .. " Christmas monsters removed")
			end
		end
	end
	if ChaosEvents and ChaosEvents.dynamic then
		ChaosEvents.dynamic.xmas = open and {id = "xmas", name = cfg.calendar.name, description = cfg.calendar.description,
			untilTime = os.time() + 2 * (cfg.tickSeconds or 60)} or nil
	end
	-- monsters removed by anything else (killed, a cleanup) leave the count
	for cid in pairs(X.alive) do
		if not Monster(cid) then
			forget(cid)
		end
	end
end

-- ------------------------------------------------------------------ the account's gifts of a day (table chaos_xmas_gifts)
local tableReady = false
local function ensureTable()
	if not tableReady then
		tableReady = db.query("CREATE TABLE IF NOT EXISTS `" .. cfg.table .. "` (`account_id` int(11) NOT NULL, " ..
			"`day` int(10) unsigned NOT NULL, `gifts` smallint(5) unsigned NOT NULL DEFAULT 0, " ..
			"PRIMARY KEY (`account_id`, `day`)) ENGINE=InnoDB DEFAULT CHARSET=utf8") and true or false
	end
	return tableReady
end

local function accountTaken(account, day)
	local key = account .. ":" .. day
	if X.taken[key] then
		return X.taken[key]
	end
	ensureTable()
	local n = 0
	local id = db.storeQuery("SELECT `gifts` FROM `" .. cfg.table .. "` WHERE `account_id` = " .. account .. " AND `day` = " .. day)
	if id then
		n = result.getNumber(id, "gifts") or 0
		result.free(id)
	end
	X.taken[key] = n
	return n
end

local function markTaken(account, day)
	ensureTable()
	db.query("INSERT INTO `" .. cfg.table .. "` (`account_id`, `day`, `gifts`) VALUES (" .. account .. ", " .. day ..
		", 1) ON DUPLICATE KEY UPDATE `gifts` = `gifts` + 1")
	local key = account .. ":" .. day
	X.taken[key] = (X.taken[key] or 0) + 1
end

-- ------------------------------------------------------------------ the window at the tree
local function treePos()
	return Position(cfg.tree.x, cfg.tree.y, cfg.tree.z)
end

local function nearTree(player)
	local p, t = player:getPosition(), cfg.tree
	-- the tree is 3 x 3 with the item on its south-east tile: a player next to any tile of it is near
	return p.z == t.z and p.x >= t.x - 3 and p.x <= t.x + 1 and p.y >= t.y - 3 and p.y <= t.y + 1
end

local function itemName(id)
	return call(function() return ItemType(id):getName() end) or tostring(id)
end

local function giftOpen(player)
	return player:getStorageValue(cfg.storage.giftDay) ~= E.dayKey(os.time(), cfg.utcOffsetHours)
end

function X.openWindow(player)
	local tokens = player:getItemCount(cfg.token)
	local w = ModalWindow(cfg.modalId, Chaos.t(player, cfg.messages.title), Chaos.t(player, cfg.messages.window, tokens))
	for i, row in ipairs(E.choices(cfg, giftOpen(player))) do
		local text
		if row.kind == "gift" then
			text = Chaos.t(player, row.open and cfg.messages.giftChoice or cfg.messages.giftTaken)
		else
			text = Chaos.t(player, row.offer.name) .. ": " .. row.offer.price
		end
		w:addChoice(i, text)
	end
	w:addButton(1, Chaos.t(player, cfg.messages.choose))
	w:addButton(2, Chaos.t(player, cfg.messages.close))
	w:setDefaultEnterButton(1)
	w:setDefaultEscapeButton(2)
	w:sendToPlayer(player)
end

local function refuse(player)
	if Chaos.isTester and Chaos.isTester(player) then
		tell(player, cfg.messages.testers)
		return true
	end
	if not X.isOpen() then
		tell(player, cfg.messages.shut)
		return true
	end
	return false
end

function X.takeGift(player)
	local today = E.dayKey(os.time(), cfg.utcOffsetHours)
	local account = player:getAccountId()
	local ok, why = E.canGift(cfg, player:getLevel(), player:getStorageValue(cfg.storage.giftDay), today,
		accountTaken(account, today))
	if not ok then
		if why == "level" then
			tell(player, cfg.messages.lowLevel, cfg.gift.minLevel)
		elseif why == "already" then
			tell(player, cfg.messages.already)
		else
			tell(player, cfg.messages.accountCap, cfg.accountPerDay)
		end
		return false
	end
	-- mark first: a second click in the same moment finds the day taken
	player:setStorageValue(cfg.storage.giftDay, today)
	markTaken(account, today)
	local g = E.rollGift(cfg, player:getLevel(), hunting, math.random)
	if g.gold > 0 then
		player:setBankBalance(player:getBankBalance() + g.gold)
	end
	Chaos.giveOrInbox(player, cfg.token, g.tokens)
	tell(player, cfg.messages.gift, g.tokens, g.gold)
	for _, o in ipairs(g.orbs) do
		Chaos.giveOrInbox(player, o.item, o.count)
		tell(player, cfg.messages.giftOrb, o.count, itemName(o.item))
	end
	if g.decor then
		Chaos.giveOrInbox(player, g.decor, 1)
		tell(player, cfg.messages.giftDecor, itemName(g.decor))
	end
	player:getPosition():sendMagicEffect(CONST_ME_GIFT_WRAPS or CONST_ME_FIREWORK_RED or CONST_ME_MAGIC_RED)
	log(string.format("%s took the gift: %d gold, %d tokens, %d orb rows%s", player:getName(), g.gold, g.tokens, #g.orbs,
		g.decor and (", decor " .. g.decor) or ""))
	return true
end

local function cosmeticName(key)
	if ChaosCosmeticsCore and ChaosCosmeticsConfig then
		local c = ChaosCosmeticsCore.byKey(ChaosCosmeticsConfig, key)
		return c and c.name or key
	end
	return key
end

function X.buy(player, offer)
	local account = player:getAccountId()
	local owned = false
	if offer.kind == "cosmetic" then
		if not (ChaosCosmetics and ChaosCosmetics.owns and ChaosCosmetics.grant) then
			tell(player, cfg.messages.failed)
			return false
		end
		owned = call(ChaosCosmetics.owns, account, offer.cosmetic) == true
	end
	local tokens = player:getItemCount(cfg.token)
	local ok, why = E.buyCheck(offer, tokens, owned)
	if not ok then
		if why == "owned" then
			tell(player, cfg.messages.owned, cosmeticName(offer.cosmetic))
		else
			tell(player, cfg.messages.tokens, offer.price, tokens)
		end
		return false
	end
	if not player:removeItem(cfg.token, offer.price) then
		tell(player, cfg.messages.failed)
		return false
	end
	if offer.kind == "cosmetic" then
		local granted = call(ChaosCosmetics.grant, account, offer.cosmetic, "xmas")
		if not granted then
			Chaos.giveOrInbox(player, cfg.token, offer.price)
			tell(player, cfg.messages.failed)
			return false
		end
		tell(player, cfg.messages.bought, offer.price, cosmeticName(offer.cosmetic))
	else
		for _, it in ipairs(offer.items) do
			Chaos.giveOrInbox(player, it[1], it[2])
		end
		tell(player, cfg.messages.bought, offer.price, Chaos.t(player, offer.name))
	end
	player:getPosition():sendMagicEffect(CONST_ME_GIFT_WRAPS or CONST_ME_MAGIC_RED)
	log(string.format("%s traded %d tokens for %s", player:getName(), offer.price, offer.key))
	return true
end

local treeUse = Action()
function treeUse.onUse(player, item, fromPosition, target, toPosition, isHotkey)
	local p, t = item:getPosition(), cfg.tree
	if p.x ~= t.x or p.y ~= t.y or p.z ~= t.z then
		return false
	end
	if refuse(player) then
		return true
	end
	X.openWindow(player)
	return true
end
if okIds and type(ids) == "table" and ids.items and ids.items[cfg.tree.key] then
	treeUse:id(ids.items[cfg.tree.key].id)
	treeUse:register()
else
	log("data/lib/chaos_xmas_decor_ids.lua has no " .. tostring(cfg.tree.key) .. ": the tree does nothing")
end

local modal = CreatureEvent("ChaosXmasEventModal")
function modal.onModalWindow(player, modalWindowId, buttonId, choiceId)
	if modalWindowId ~= cfg.modalId or buttonId ~= 1 then
		return true
	end
	if refuse(player) then
		return true
	end
	if not nearTree(player) then
		return true
	end
	local row = E.choices(cfg, giftOpen(player))[choiceId]
	if not row then
		return true
	end
	if row.kind == "gift" then
		X.takeGift(player)
	else
		X.buy(player, row.offer)
	end
	X.openWindow(player)
	return true
end
modal:type("modalwindow")
modal:register()

local login = CreatureEvent("ChaosXmasEventLogin")
function login.onLogin(player)
	player:registerEvent("ChaosXmasEventModal")
	return true
end
login:register()

-- ------------------------------------------------------------------ the Christmas monsters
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
	local info = {name = self:getName(), pos = position, natural = true, startup = false, summon = self:getMaster() ~= nil,
		boss = isBoss(self), poolLevel = poolLevel(self)}
	local name = E.mayReplace(cfg, X.state, info, math.random(1, cfg.spawn.oneIn))
	if not name or excluded(position) then
		return true
	end
	local key = E.cellOf(cfg, position)
	-- counted now, so the respawns of the same moment see the slot taken
	X.state.alive = X.state.alive + 1
	cellAdd(key, 1)
	local pos = Position(position.x, position.y, position.z)
	addEvent(function()
		local m = Game.createMonster(name, pos, true, false)
		if m then
			X.alive[m:getId()] = key
			m:registerEvent("ChaosXmasMonsterDeath")
		else
			X.state.alive = math.max(0, X.state.alive - 1)
			cellAdd(key, -1)
		end
	end, cfg.spawn.delayMs or 50)
	-- cancel the replaced spawn; its spawn block tries again after its normal interval
	return false
end
spawnCb:register(-9) -- after the treasure goblin's (-10): a goblin roll wins the respawn

local death = CreatureEvent("ChaosXmasMonsterDeath")
function death.onDeath(creature)
	forget(creature:getId())
	return true
end
death:register()

-- ------------------------------------------------------------------ startup and the tick
local startup = GlobalEvent("ChaosXmasEventStartup")
function startup.onStartup()
	X.open = nil
	local ok, err = pcall(X.tick, true)
	if not ok then
		log("startup failed: " .. tostring(err))
	end
	log("the Christmas event is " .. (X.open and "open" or "shut"))
	return true
end
startup:register()

local ticker = GlobalEvent("ChaosXmasEventTick")
function ticker.onThink(interval)
	pcall(X.tick, false)
	return true
end
ticker:interval((cfg.tickSeconds or 60) * 1000)
ticker:register()

return X
