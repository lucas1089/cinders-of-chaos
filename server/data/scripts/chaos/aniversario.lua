-- Cinders Anniversary, the engine side (O925; pure logic aniversario_core.lua, numbers aniversario_config.lua, the date
-- launch_config.lua; tests tests/aniversario_test.lua; client game_aniversario; server/README.md "Cinders Anniversary (O925)",
-- docs/ANIVERSARIO.md). One week a year from the return of the launch day (Brasilia, the game clock).
--   buff        +25% experience (EventCallback onGainExperience at cfg.xpIndex, before the cap) and +15% loot
--               (loot_config.lua rateMult asks X.lootMult) for everybody while the window is open
--   Celebrant   an NPC placed beside Cinderhold's temple while open; its window (opcode 148) gives the daily gift (once a
--               Brasilia day a character, at most cfg.accountPerDay characters of an account, table chaos_aniversario_gifts;
--               the big gift on the anniversary day) and trades candle tokens for the year's candle cosmetic and cheap orbs
--   tokens      a counter in the character's storages, tagged with the anniversary year; tokens of a window that shut turn
--               into bank gold (tokenGoldMinutes of the hunt curve each) at the next login, or at once when online
--   boss        on the anniversary day at cfg.boss.hour the world boss arena opens with a stronger boss and richer rewards
--               (ChaosWorldBoss.start(nil, opts)); every rewarded player also gets candle tokens and the title
--   Memória     the first character, the highest level and the guild of the year (testers and staff left out), in the window
--   staff       /aniversario [status | on | off | auto], the admin panel's Events > Cinders Anniversary, the event hook
--   players     no chat command (owner rule, tests/no_player_talkactions_test.lua): the Celebrant opens the window
-- Testers (O650) take no gift and use no shop. Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosAniversarioCore then
	dofile("data/scripts/chaos/aniversario_core.lua")
end

ChaosAniversario = ChaosAniversario or {}
local X = ChaosAniversario
local A = ChaosAniversarioCore
local cfg = dofile("data/scripts/chaos/aniversario_config.lua")
local hunting = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
X.cfg = cfg
X.taken = X.taken or {} -- "account:day" -> gifts taken (a cache of the table)
X.memoria = X.memoria or {}
X.memoriaAt = X.memoriaAt or 0

local OPCODE = ChaosOpcodes.aniversario or cfg.opcode

local function log(text)
	print("[aniversario] " .. text)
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

-- ------------------------------------------------------------------ open / shut
function X.force()
	return Chaos.keptValue(cfg.globalStorage.force, cfg.keptAs.force)
end

function X.state(t)
	return A.state(cfg, ChaosLaunch.config(), t or os.time(), X.force())
end

-- the server-wide buff: 1 while shut
function X.lootMult(ctx)
	local st = X.cached or X.state()
	return st.open and (cfg.buff.loot or 1) or 1
end

local xpCb = EventCallback
xpCb.onGainExperience = function(self, source, exp, rawExp)
	if not (source and source.isMonster and source:isMonster()) then
		return exp
	end
	local st = X.cached
	if not (st and st.open) or (cfg.buff.xp or 1) == 1 then
		return exp
	end
	return math.floor(exp * cfg.buff.xp)
end
xpCb:register(cfg.xpIndex or 56)

-- ------------------------------------------------------------------ candle tokens (player storages)
local function storage(player, key)
	return tonumber(player:getStorageValue(cfg.storage[key])) or -1
end

function X.tokens(player, st)
	st = st or X.cached or X.state()
	return A.tokensNow(cfg, storage(player, "tokens"), storage(player, "tokenYear"), st.year)
end

-- tokens of a window that shut become bank gold
function X.convert(player, st)
	st = st or X.cached or X.state()
	local left = A.leftover(cfg, storage(player, "tokens"), storage(player, "tokenYear"), st)
	if left <= 0 then
		return 0
	end
	local gold = A.tokenGold(cfg, left, player:getLevel(), hunting)
	player:setStorageValue(cfg.storage.tokens, 0)
	player:setStorageValue(cfg.storage.tokenYear, -1)
	if gold > 0 then
		player:setBankBalance(player:getBankBalance() + gold)
	end
	tell(player, cfg.messages.converted, left, gold)
	log(string.format("%s: %d leftover candle tokens -> %d gold", player:getName(), left, gold))
	return gold
end

function X.addTokens(player, n, st)
	st = st or X.cached or X.state()
	if not st.open or n <= 0 then
		return 0
	end
	if storage(player, "tokenYear") ~= st.year then
		X.convert(player, {open = false, year = st.year})
		player:setStorageValue(cfg.storage.tokens, 0)
		player:setStorageValue(cfg.storage.tokenYear, st.year)
	end
	player:setStorageValue(cfg.storage.tokens, X.tokens(player, st) + n)
	return n
end

-- ------------------------------------------------------------------ the Celebrant
local function townTemple()
	local town = call(function() return Town(cfg.npc.town) end)
	return town and call(function() return town:getTemplePosition() end)
end

function X.placeNpc()
	if X.npcId and call(function() return Npc(X.npcId) end) then
		return true
	end
	local temple = townTemple()
	if not temple or not Game.createNpc then
		log("no temple of town " .. tostring(cfg.npc.town) .. ": the Celebrant is not placed")
		return false
	end
	for _, o in ipairs(cfg.npc.offsets) do
		local pos = Position(temple.x + o[1], temple.y + o[2], temple.z)
		local ok, npc = pcall(Game.createNpc, cfg.npc.name, pos)
		if ok and npc then
			X.npcId = npc:getId()
			X.npcPos = {x = pos.x, y = pos.y, z = pos.z}
			return true
		end
	end
	log("no free tile beside the temple: the Celebrant is not placed")
	return false
end

function X.removeNpc()
	if X.npcId then
		pcall(function()
			local npc = Npc(X.npcId)
			if npc then
				npc:remove()
			end
		end)
	end
	X.npcId, X.npcPos = nil, nil
end

function X.near(player)
	local n = X.npcPos
	if not n then
		return false
	end
	local p = player:getPosition()
	local r = cfg.npc.reach or 4
	return p.z == n.z and math.abs(p.x - n.x) <= r and math.abs(p.y - n.y) <= r
end

-- ------------------------------------------------------------------ the account's gifts of a day (table chaos_aniversario_gifts)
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

-- ------------------------------------------------------------------ the Memória board
local function rowsOf(sql, fields)
	local out = {}
	local id = db.storeQuery(sql)
	if not id then
		return out
	end
	repeat
		local r = {}
		for name, kind in pairs(fields) do
			r[name] = kind == "n" and result.getNumber(id, name) or result.getString(id, name)
		end
		out[#out + 1] = r
	until not result.next(id)
	result.free(id)
	return out
end

function X.refreshMemoria(force)
	local now = os.time()
	if not force and now - X.memoriaAt < (cfg.memoria.refreshSeconds or 600) then
		return X.memoria
	end
	X.memoriaAt = now
	local notTester = Chaos.notTesterSql("`p`")
	local ok, rows = pcall(function()
		return {
			first = rowsOf("SELECT `p`.`name`, `p`.`group_id` AS `group` FROM `players` `p` WHERE `p`.`group_id` <= 1 AND " ..
				"`p`.`deletion` = 0 AND " .. notTester .. " ORDER BY `p`.`id` ASC LIMIT 10", {name = "s", group = "n"}),
			level = rowsOf("SELECT `p`.`name`, `p`.`level`, `p`.`group_id` AS `group` FROM `players` `p` WHERE `p`.`group_id` <= 1 " ..
				"AND `p`.`deletion` = 0 AND " .. notTester .. " ORDER BY `p`.`level` DESC, `p`.`experience` DESC LIMIT 10",
				{name = "s", level = "n", group = "n"}),
			guild = rowsOf("SELECT `g`.`name`, SUM(`p`.`level`) AS `total`, SUM(CASE WHEN " .. notTester .. " THEN 0 ELSE 1 END) " ..
				"AS `testers` FROM `guilds` `g` JOIN `guild_membership` `m` ON `m`.`guild_id` = `g`.`id` JOIN `players` `p` ON " ..
				"`p`.`id` = `m`.`player_id` GROUP BY `g`.`id`, `g`.`name` ORDER BY `total` DESC LIMIT 10",
				{name = "s", total = "n", testers = "n"})
		}
	end)
	if not ok then
		log("Memória board: " .. tostring(rows))
		return X.memoria
	end
	for _, g in ipairs(rows.guild) do
		g.anyTester = (tonumber(g.testers) or 0) > 0
	end
	local TC = ChaosTestersCore
	X.memoria = A.memoria(rows, TC and TC.isTesterName, TC and TC.GUILD_PREFIX)
	return X.memoria
end

-- ------------------------------------------------------------------ the client window
local function owns(player, key)
	if not (key and ChaosCosmetics and ChaosCosmetics.owns) then
		return false
	end
	return call(ChaosCosmetics.owns, player:getAccountId(), key) == true
end

function X.payload(player, st)
	st = st or X.cached or X.state()
	local today = A.dayKey(os.time(), cfg)
	return A.payload(cfg, st, {today = today, now = os.time(), giftDay = storage(player, "giftDay"), tokens = X.tokens(player, st),
		owned = owns(player, A.cosmeticOf(cfg, st.year)), near = X.near(player), memoria = X.memoria})
end

function X.send(player, show)
	local data = X.payload(player)
	data.show = show == true or nil
	Chaos.send(player, OPCODE, "state", data)
end

local function refuse(player, needNear)
	if Chaos.isTester and Chaos.isTester(player) then
		tell(player, cfg.messages.testers)
		return true
	end
	local st = X.cached or X.state()
	if not st.open then
		tell(player, cfg.messages.shut)
		return true
	end
	if needNear and not X.near(player) then
		tell(player, cfg.messages.far)
		return true
	end
	return false
end

local function itemName(id)
	return call(function() return ItemType(id):getName() end) or tostring(id)
end

function X.takeGift(player)
	if refuse(player, true) then
		return false
	end
	local st = X.cached or X.state()
	local today = A.dayKey(os.time(), cfg)
	local account = player:getAccountId()
	local ok, why = A.canGift(cfg, player:getLevel(), storage(player, "giftDay"), today, accountTaken(account, today))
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
	local g = A.rollGift(cfg, st.isAnniversaryDay == true, math.random)
	X.addTokens(player, g.tokens, st)
	tell(player, g.big and cfg.messages.giftBig or cfg.messages.gift, g.tokens)
	for _, o in ipairs(g.orbs) do
		Chaos.giveOrInbox(player, o.item, o.count)
		tell(player, cfg.messages.giftOrb, o.count, itemName(o.item))
	end
	player:getPosition():sendMagicEffect(CONST_ME_FIREWORK_YELLOW or CONST_ME_GIFT_WRAPS or CONST_ME_MAGIC_RED)
	log(string.format("%s took the %s gift: %d tokens, %d orb rows", player:getName(), g.big and "big" or "daily", g.tokens, #g.orbs))
	return true
end

local function cosmeticName(player, key)
	if ChaosCosmeticsCore and ChaosCosmeticsConfig then
		local c = ChaosCosmeticsCore.byKey(ChaosCosmeticsConfig, key)
		return c and Chaos.t(player, c.name) or key
	end
	return key
end

function X.buy(player, key)
	if refuse(player, true) then
		return false
	end
	local st = X.cached or X.state()
	local offer = A.offer(cfg, key, st.year)
	if not offer then
		tell(player, key == "cosmetic" and cfg.messages.noCosmetic or cfg.messages.failed)
		return false
	end
	local account = player:getAccountId()
	local owned = false
	if offer.kind == "cosmetic" then
		if not (ChaosCosmetics and ChaosCosmetics.owns and ChaosCosmetics.grant) then
			tell(player, cfg.messages.failed)
			return false
		end
		owned = owns(player, offer.cosmetic)
	end
	local tokens = X.tokens(player, st)
	local ok, why = A.buyCheck(offer, tokens, owned)
	if not ok then
		if why == "owned" then
			tell(player, cfg.messages.owned, cosmeticName(player, offer.cosmetic))
		else
			tell(player, cfg.messages.tokens, offer.price, tokens)
		end
		return false
	end
	player:setStorageValue(cfg.storage.tokens, tokens - offer.price)
	if offer.kind == "cosmetic" then
		if not call(ChaosCosmetics.grant, account, offer.cosmetic, "event") then
			player:setStorageValue(cfg.storage.tokens, tokens)
			tell(player, cfg.messages.failed)
			return false
		end
		tell(player, cfg.messages.bought, offer.price, cosmeticName(player, offer.cosmetic))
	else
		for _, it in ipairs(offer.items) do
			Chaos.giveOrInbox(player, it[1], it[2])
		end
		tell(player, cfg.messages.bought, offer.price, Chaos.t(player, offer.name))
	end
	player:getPosition():sendMagicEffect(CONST_ME_FIREWORK_YELLOW or CONST_ME_MAGIC_RED)
	log(string.format("%s traded %d candle tokens for %s", player:getName(), offer.price, offer.key))
	return true
end

-- ------------------------------------------------------------------ the anniversary boss
-- the first reward ends the boss of the year: that is kept over a restart. A crash in the middle of the fight does not count,
-- the boss is called again inside its grace minutes
function X.bossReward(player, r)
	local st = X.cached or X.state()
	if X.bossCalled then
		Chaos.keepValue(cfg.globalStorage.bossDay, cfg.keptAs.bossDay, X.bossCalled)
		X.bossCalled = nil
	end
	if Chaos.isTester and Chaos.isTester(player) then
		return
	end
	if X.addTokens(player, cfg.boss.tokens or 0, st) > 0 then
		tell(player, cfg.messages.bossTokens, cfg.boss.tokens)
	end
	player:setStorageValue(cfg.storage.titleYear, st.year)
	player:setStorageValue(cfg.storage.titleUntil, os.time() + (cfg.boss.titleDays or 30) * 86400)
	tell(player, cfg.messages.bossTitle, cfg.boss.title, cfg.boss.titleDays or 30)
	if ChaosNameplate and ChaosNameplate.refresh then
		pcall(ChaosNameplate.refresh, player)
	end
end

function X.startBoss()
	local W = ChaosWorldBoss
	if not (W and W.start) then
		return false, "the world boss system is not loaded"
	end
	return W.start(nil, {healthMult = cfg.boss.healthMult, rewardMult = cfg.boss.rewardMult,
		goldMult = cfg.boss.goldMult, onReward = X.bossReward})
end

local function bossTick(st)
	local due, v = A.bossDue(cfg, st, os.time(), Chaos.keptValue(cfg.globalStorage.bossDay, cfg.keptAs.bossDay))
	if due == "warn" then
		Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.bossWarn, v)
	elseif due == "start" then
		local ok, why = X.startBoss()
		if ok then
			Game.setStorageValue(cfg.globalStorage.bossDay, v)
			X.bossCalled = v
			Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.bossStart)
			log("the anniversary boss is called")
		else
			log("the anniversary boss waits: " .. tostring(why))
		end
	end
end

-- the commemorative title (titles.lua), held titleDays after the fight
function X.titlesOf(player)
	local untilAt = tonumber(player:getStorageValue(cfg.storage.titleUntil)) or -1
	if untilAt <= os.time() then
		return nil
	end
	return {{key = "anniversary:slayer", text = cfg.boss.title, color = "#ffb84a",
		at = untilAt - (cfg.boss.titleDays or 30) * 86400}}
end

function X.registerTitles()
	if ChaosTitles and ChaosTitles.register then
		ChaosTitles.register("anniversary", X.titlesOf)
	end
end

-- ------------------------------------------------------------------ the tick
function X.tick(quiet)
	local st = X.state()
	X.cached = st
	local open = st.open
	if open ~= X.open then
		X.open = open
		if open then
			X.placeNpc()
			X.refreshMemoria(true)
			if not quiet then
				Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.opened, st.year)
			end
		else
			X.removeNpc()
			if not quiet then
				Chaos.broadcast(MESSAGE_STATUS_WARNING, cfg.messages.closed)
			end
		end
		for _, p in ipairs(Game.getPlayers()) do
			if not open then
				pcall(X.convert, p, st)
			end
			pcall(X.send, p, false)
		end
	end
	if open then
		if not X.npcId then
			X.placeNpc()
		end
		X.refreshMemoria(false)
		bossTick(st)
	end
	if ChaosEvents and ChaosEvents.dynamic then
		ChaosEvents.dynamic.aniversario = A.dynamicEntry(cfg, st)
	end
	return st
end

function X.setForce(mode)
	local f = A.forceOf(mode)
	if f == nil then
		return nil, "Use on, off or auto."
	end
	Chaos.keepValue(cfg.globalStorage.force, cfg.keptAs.force, f)
	X.tick(false)
	return X.status()
end

function X.status()
	local f = X.force()
	local st = X.cached or X.state()
	local w = A.window(cfg, ChaosLaunch.config(), os.time())
	return string.format("Cinders Anniversary: %s (%s; year %d; %s)", st.open and "OPEN" or "shut",
		f == 1 and "forced open" or (f == 2 and "forced shut" or "the date decides"), st.year or 0,
		w and ("window " .. Chaos.date("%Y-%m-%d", w.startsAt) .. " for " .. (cfg.days or 7) .. " days")
			or "no date: launch_config.lua launch is open")
end

-- ------------------------------------------------------------------ protocol, login, commands
local ext = CreatureEvent("ChaosAniversarioExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m then
		return
	end
	if m.action == "state" then
		X.send(player, false)
	elseif m.action == "gift" then
		X.takeGift(player)
		X.send(player, false)
	elseif m.action == "buy" and type(m.data) == "table" and type(m.data.k) == "string" then
		X.buy(player, m.data.k)
		X.send(player, false)
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosAniversarioLogin")
function login.onLogin(player)
	player:registerEvent("ChaosAniversarioExtended")
	local st = X.cached or X.state()
	pcall(X.convert, player, st)
	if st.open then
		addEvent(function(cid)
			local p = Player(cid)
			if p then
				tell(p, cfg.messages.login)
				X.send(p, false)
			end
		end, 2000, player:getId())
	end
	return true
end
login:type("login")
login:register()

local function groupOf(player)
	local ok, g = pcall(function() return player:getGroup():getId() end)
	return ok and g or 0
end

local talk = TalkAction("/aniversario")
function talk.onSay(player, words, param)
	if groupOf(player) < (cfg.staffGroup or 4) then
		return true
	end
	local cmd = (tostring(param or ""):match("^%s*(%S*)") or ""):lower()
	local text
	if cmd == "" or cmd == "status" then
		text = X.status()
	elseif groupOf(player) < (cfg.switchGroup or 5) then
		text = "Opening or shutting the Cinders Anniversary needs group " .. (cfg.switchGroup or 5) .. "."
	else
		local s, why = X.setForce(cmd)
		text = s or why
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, "[aniversario] " .. text)
	return false
end
talk:separator(" ")
talk:register()

-- the admin panel (Events > Cinders Anniversary; the admin app's "panel" remote commands run it too)
ChaosAdminPending = ChaosAdminPending or {}
ChaosAdminPending["events.aniversario"] = {id = "events.aniversario", category = "events", name = "Cinders Anniversary",
	description = "The yearly anniversary week (O925): its state, or force it open / shut (auto: the launch date decides).",
	minGroup = 5, confirm = true,
	params = {{name = "mode", label = "Mode", type = "select", options = {{value = "status", label = "Status"},
		{value = "on", label = "Open now"}, {value = "off", label = "Shut now"}, {value = "auto", label = "Date decides"}}}},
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
ChaosAdminHooks.cinders_anniversary = {name = "cinders_anniversary", kind = "event",
	description = "Cinders Anniversary: start forces it open, stop sets it back to the launch date (aniversario.lua)",
	start = function() return X.setForce("on") end,
	stop = function() return X.setForce("auto") end}

local startup = GlobalEvent("ChaosAniversarioStartup")
function startup.onStartup()
	X.open = nil
	X.registerTitles()
	local ok, err = pcall(X.tick, true)
	if not ok then
		log("startup failed: " .. tostring(err))
	end
	log(X.status())
	return true
end
startup:register()

local ticker = GlobalEvent("ChaosAniversarioTick")
function ticker.onThink(interval)
	local ok, err = pcall(X.tick, false)
	if not ok then
		log("tick failed: " .. tostring(err))
	end
	return true
end
ticker:interval((cfg.tickSeconds or 60) * 1000)
ticker:register()

X.registerTitles()

return X
