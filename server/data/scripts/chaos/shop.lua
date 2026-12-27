-- Chaos store (client module game_shop, extended opcode ChaosOpcodes.shop, JSON).
--
-- client -> server {"action": ..., "data": {...}}
--   init                                          -> "category_groups" + "categories" (+ status)
--   get_page {category, page}                     -> "category_page" {category, page, offers}
--   buy {category, page, offer, title, cost, gift?} -> "message" (+ status); gift = a character name: bought for it
--   search {text}                                 -> "search_results" {text, offers}: each offer also has
--                                                    at = {category, page, offer} (buy, gift and preview use it) and path
--   history                                       -> "history" [offers with a description line]
--   gift_coins {name, amount}                     -> "message" (+ status)
-- server -> client {"action": ..., "data": ..., "status": {points, ad, buyUrl}}
--   a category: {name, type, item|outfit, look?, pages, size (offers), parent?, endsIn?}
--   "category_groups": the parents [{name, type, item|outfit, look?, size, children}] (sent before "categories")
--   an offer: {type, item|outfit, title, description, cost, oldCost?, tags?, gift?, owned?}
--
-- The category tree (2026-10-21, the base server store's layout): top categories and parents with subcategories
-- (Cosmetics > Wings ...; shop_config.lua `groups` and `parent`). "categories" stays the flat list of what sells, in
-- tree order, so an old client shows a flat list and its indexes keep working; a subcategory names its parent in
-- `parent`, and the parents come in "category_groups", which an old client ignores.
-- Categories are built per player (ChaosShop.view): the Starter packs first while one is for sale to the player, then
-- this week's Featured offers, then shop_config.lua's categories; empty categories are left out. Prices are worked out
-- here (sales, featured discount: ChaosShopCore.price) and the client echoes title and cost, so a price that changed
-- meanwhile is refused, never charged.
--
-- Coins live per account in chaos_shop_coins; every purchase goes to chaos_shop_purchases (account, character, level,
-- offer key, price, list price, gift target) and, for the client's history, chaos_shop_history. Gifts to offline
-- characters wait in chaos_shop_gifts. Paid Chaos Coin orders (chaos_coin_orders, written by the website) are credited
-- here (shop_coins_config.lua). Staff add coins with /coins <player>, <amount>. Offers: shop_config.lua.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/shop_core.lua")
dofile("data/scripts/chaos/coin_buckets_core.lua")

ChaosShopConfig = dofile("data/scripts/chaos/shop_config.lua")
ChaosShopCoinsConfig = dofile("data/scripts/chaos/shop_coins_config.lua")
local cfg, coinsCfg = ChaosShopConfig, ChaosShopCoinsConfig
local K = ChaosShopCore
local OPCODE = ChaosOpcodes.shop
local TB = Chaos.tables
local T_COINS, T_HISTORY = TB.shopCoins, TB.shopHistory
local T_PURCHASES, T_GIFTS, T_ORDERS = TB.shopPurchases, TB.shopGifts, TB.coinOrders
local T_COIN_GIFTS = TB.coinGifts or "chaos_coin_gifts"
local S = Chaos.storage
local SF = cfg.storefront or {}

ChaosShop = ChaosShop or {}
local Shop = ChaosShop

local function log(text)
	print("[Chaos store] " .. text)
end

-- ------------------------------------------------------------------ tables (also in server/sql/chaos.sql)
db.query([[CREATE TABLE IF NOT EXISTS `chaos_shop_purchases` (
  `id` int(11) NOT NULL AUTO_INCREMENT, `account_id` int(11) NOT NULL, `player_id` int(11) NOT NULL,
  `player_name` varchar(255) NOT NULL DEFAULT '', `level` int(11) NOT NULL DEFAULT 0, `offer_key` varchar(64) NOT NULL,
  `category` varchar(64) NOT NULL DEFAULT '', `title` varchar(100) NOT NULL, `price` int(11) NOT NULL,
  `list_price` int(11) NOT NULL, `gift_account` int(11) NOT NULL DEFAULT 0, `gift_player` int(11) NOT NULL DEFAULT 0,
  `created` int(10) unsigned NOT NULL, PRIMARY KEY (`id`), KEY `chaos_shop_purchases_account` (`account_id`, `offer_key`),
  KEY `chaos_shop_purchases_created` (`created`), KEY `chaos_shop_purchases_player` (`player_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8]])
-- O1185: the season join reads a character's own purchases; a table made before has no index on player_id
db.query("ALTER TABLE `chaos_shop_purchases` ADD INDEX IF NOT EXISTS `chaos_shop_purchases_player` (`player_id`)")
db.query([[CREATE TABLE IF NOT EXISTS `chaos_shop_gifts` (
  `id` int(11) NOT NULL AUTO_INCREMENT, `target_player` int(11) NOT NULL, `offer_key` varchar(64) NOT NULL,
  `title` varchar(100) NOT NULL, `price` int(11) NOT NULL, `from_account` int(11) NOT NULL,
  `from_name` varchar(255) NOT NULL DEFAULT '', `status` tinyint(4) NOT NULL DEFAULT 0, `created` int(10) unsigned NOT NULL,
  `done` int(10) unsigned NOT NULL DEFAULT 0, `bought` int(11) NOT NULL DEFAULT -1, PRIMARY KEY (`id`),
  KEY `chaos_shop_gifts_target` (`target_player`, `status`)) ENGINE=InnoDB DEFAULT CHARSET=utf8]])
-- O919: the bought coins an offline gift took (-1: a gift from before the buckets), given back as bought when it is refused
db.query("ALTER TABLE `chaos_shop_gifts` ADD COLUMN IF NOT EXISTS `bought` int(11) NOT NULL DEFAULT -1")
db.query([[CREATE TABLE IF NOT EXISTS `chaos_coin_orders` (
  `id` int(11) NOT NULL AUTO_INCREMENT, `account_id` int(11) NOT NULL, `pack_key` varchar(32) NOT NULL,
  `provider` varchar(32) NOT NULL DEFAULT '', `provider_ref` varchar(128) NOT NULL,
  `status` varchar(16) NOT NULL DEFAULT 'paid', `coins` int(11) NOT NULL DEFAULT 0, `bonus` int(11) NOT NULL DEFAULT 0,
  `first_bonus` int(11) NOT NULL DEFAULT 0, `note` varchar(255) NOT NULL DEFAULT '', `created` int(10) unsigned NOT NULL,
  `credited` int(10) unsigned NOT NULL DEFAULT 0, PRIMARY KEY (`id`), UNIQUE KEY `chaos_coin_orders_ref` (`provider`, `provider_ref`),
  KEY `chaos_coin_orders_status` (`status`), KEY `chaos_coin_orders_account` (`account_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8]])

-- Chaos Coin gifts between accounts (gift_coins): the ledger a chargeback of the sender claws back from
db.query([[CREATE TABLE IF NOT EXISTS `chaos_coin_gifts` (
  `id` int(11) NOT NULL AUTO_INCREMENT, `from_account` int(11) NOT NULL, `to_account` int(11) NOT NULL,
  `amount` int(11) NOT NULL, `order_id` int(11) NOT NULL DEFAULT 0, `created` int(10) unsigned NOT NULL,
  `clawed` int(11) NOT NULL DEFAULT 0, PRIMARY KEY (`id`), KEY `chaos_coin_gifts_from` (`from_account`, `created`),
  KEY `chaos_coin_gifts_to` (`to_account`)) ENGINE=InnoDB DEFAULT CHARSET=utf8]])

-- ------------------------------------------------------------------ cosmetics names from the XML files
local function readXml(file, tag)
	local list = {}
	local f = io.open(file, "r")
	if not f then
		return list
	end
	for line in f:lines() do
		local id = line:match("<" .. tag .. "[^>]-%sid=\"(%d+)\"") -- the space keeps clientid out
		if id then
			list[tonumber(id)] = {
				name = line:match("name=\"([^\"]*)\""),
				clientid = tonumber(line:match("clientid=\"(%d+)\"") or "")
			}
		end
	end
	f:close()
	return list
end

local WINGS = readXml("data/XML/wings.xml", "wing")
local AURAS = readXml("data/XML/auras.xml", "aura")
local SHADERS = readXml("data/XML/shaders.xml", "shader")
-- name plate frames: index = the ownership slot (shop_core.lua C.FRAMES, C.frameStorage); store frames and the
-- exclusives' frames (exclusives_config.lua, never sold) share the list
local FRAMES = K.FRAMES
local FRAME_INDEX = {}
for i, f in ipairs(FRAMES) do
	FRAME_INDEX[f] = i
end
local function frameKey(i)
	return K.frameStorage(S, i)
end

-- ------------------------------------------------------------------ exclusives (checked again at every load)
local function exclusions()
	if not ChaosClassLooks or not ChaosClassLooks.looks then
		pcall(dofile, "data/scripts/chaos/class_looks_core.lua")
	end
	local src = {classLooks = ChaosClassLooks and ChaosClassLooks.looks, classOutfits = Chaos.classes and Chaos.classes.outfits,
		looks = {}}
	-- the looks classes wore before: characters own them already
	for _, e in ipairs(ChaosClassLooks and ChaosClassLooks.retired or {}) do
		src.looks[#src.looks + 1] = e.male
		src.looks[#src.looks + 1] = e.female
	end
	-- the retired donor art class outfits (1559 Archmage) and the replacement outfit, switch on or off
	local classes = Chaos.classes or {}
	for _, o in ipairs(classes.retiredOutfits or {}) do
		src.looks[#src.looks + 1] = o.lookType
	end
	local repl = classes.outfitReplacement
	if repl and repl.outfit and repl.outfit.lookType then
		src.looks[#src.looks + 1] = repl.outfit.lookType
		src.looks[#src.looks + 1] = repl.outfit.female -- the pair 29 Archmage has a look per sex
	end
	local ok, data = pcall(dofile, "data/scripts/chaos/achievements_data.lua")
	src.achievements = ok and data or nil
	ok, data = pcall(dofile, "data/scripts/chaos/season_config.lua")
	src.season = ok and data or nil
	ok, data = pcall(dofile, "data/scripts/chaos/seasonpass_config.lua")
	src.seasonpass = ok and data or nil
	ok, data = pcall(dofile, "data/scripts/chaos/exclusives_config.lua")
	src.exclusives = ok and data or nil
	return K.exclusions(src)
end
Shop.exclusions = exclusions()

-- >>> Founder Pack (O322): the exclusives a bundle part {kind = "exclusive"} gives (exclusives_config.lua), by key
local EXCLUSIVE_BY_KEY = {}
do
	local okE, exCfg = pcall(dofile, "data/scripts/chaos/exclusives_config.lua")
	for _, e in ipairs(okE and type(exCfg) == "table" and exCfg.exclusives or {}) do
		EXCLUSIVE_BY_KEY[e.key] = e
	end
end
-- <<< Founder Pack

-- ------------------------------------------------------------------ catalog (static part)
local byKey, CATS = {}, {}
-- O748: offers retired from sale (cfg.retired) are never sold; shop_config.lua takes them out already, this keeps them out
-- of a config that skipped ChaosShopCore.retire. Owners keep theirs (nothing here reads or changes ownership).
local RETIRED = K.retiredSet(cfg)
for _, category in ipairs(cfg.categories) do
	local cat = {name = category.name, icon = category.icon, starter = category.starter, rotationOnly = category.rotationOnly,
		parent = category.parent, offers = {}}
	for _, offer in ipairs(category.offers) do
		offer.key = K.offerKey(offer)
		local why = K.excluded(offer, Shop.exclusions) or (RETIRED[offer.key] and "retired from sale") or nil
		-- Founder Pack: a bundle of pieces the exclusives config does not have (the pair 33 switch is off) is not sold
		for _, p in ipairs(not why and offer.kind == "bundle" and offer.parts or {}) do
			if type(p) == "table" and p.kind == "exclusive" and not EXCLUSIVE_BY_KEY[p.exclusive] then
				why = "the exclusive " .. tostring(p.exclusive) .. " does not exist"
			end
		end
		if why then
			log("not sold: " .. offer.key .. " (" .. why .. ")")
		else
			offer.category, offer.parent = category.name, category.parent
			byKey[offer.key] = byKey[offer.key] or offer
			cat.offers[#cat.offers + 1] = offer
		end
	end
	CATS[#CATS + 1] = cat
end
-- bundles: their parts and price
for _, cat in ipairs(CATS) do
	for _, offer in ipairs(cat.offers) do
		if offer.kind == "bundle" then
			local parts, sum = {}, 0
			for _, p in ipairs(offer.parts or {}) do
				local part = type(p) == "string" and byKey[p] or (type(p) == "table" and p or nil)
				if part then
					part.key = K.offerKey(part)
					if part.kind == "exclusive" then
						local e = EXCLUSIVE_BY_KEY[part.exclusive]
						if e then
							part.name = part.name or e.name
						else
							log("bundle " .. offer.key .. ": exclusive " .. tostring(part.exclusive) .. " does not exist")
						end
					end
					parts[#parts + 1] = part
					sum = sum + (part.cost or 0)
				else
					log("bundle " .. offer.key .. ": part " .. tostring(p) .. " is not sold")
				end
			end
			offer.resolved, offer.listSum = parts, sum
			offer.cost = K.bundleCost(offer, sum)
		end
	end
end
for _, problem in ipairs(K.validate(cfg, Shop.exclusions)) do
	log("shop_config.lua: " .. problem)
end
Shop.byKey = byKey

-- >>> Account discount (O317): a per-character convenience (Loot Bag, pouches, Auto Seller ...) costs offer.accountDiscount %
-- less when another character of the account owns it. "Owns it" is read from the purchase log: the offer's own key or a
-- bundle that contains it (a starter pack), bought by another character that still exists. DISC_KEYS: offer key -> keys.
local DISC_KEYS, DISC_LIST = {}, {}
for key, offer in pairs(byKey) do
	if offer.accountDiscount then
		DISC_KEYS[key] = {key}
	end
end
for _, cat in ipairs(CATS) do
	for _, offer in ipairs(cat.offers) do
		if offer.kind == "bundle" then
			for _, part in ipairs(offer.resolved or {}) do
				if part.key and DISC_KEYS[part.key] then
					DISC_KEYS[part.key][#DISC_KEYS[part.key] + 1] = offer.key
				end
			end
		end
	end
end
for _, keys in pairs(DISC_KEYS) do
	for _, k in ipairs(keys) do
		DISC_LIST[k] = true
	end
end
-- <<< Account discount

-- >>> Weekly groups (O317): offers sharing weeklyGroup share one weekly limit (the Lasting Exercise weapons: 2 a week in all)
local WEEK_GROUPS = {}
for key, offer in pairs(byKey) do
	if offer.weeklyGroup then
		WEEK_GROUPS[offer.weeklyGroup] = WEEK_GROUPS[offer.weeklyGroup] or {}
		table.insert(WEEK_GROUPS[offer.weeklyGroup], key)
	end
end
for _, list in pairs(WEEK_GROUPS) do
	table.sort(list)
end
Shop.weekGroups = WEEK_GROUPS
-- <<< Weekly groups

-- ------------------------------------------------------------------ helpers
local function now()
	return os.time()
end

local function pactGrant()
	local api = cfg.pact and _G[cfg.pact.api]
	local fn = api and api[cfg.pact.fn]
	return type(fn) == "function" and fn or nil
end

local function isSeason(player)
	return ChaosSeason and ChaosSeason.realmOf and (ChaosSeason.realmOf(player) or 0) > 0 or false
end

-- >>> Seasons (season.lua): coins are account-wide, so a season character gets only cosmetics and account services
-- (season_config.lua `store`). target = a Player, or the guid of an offline gift receiver (name for the text)
function Shop.seasonProblem(target, offer, gift, name)
	if ChaosSeason and ChaosSeason.storeProblem then
		return ChaosSeason.storeProblem(target, offer, gift, name)
	end
	if offer.seasonBlocked and type(target) ~= "number" and isSeason(target) then
		return ChaosI18n.msg("Season characters cannot buy %s.", tostring(offer.name or offer.key))
	end
	return nil
end
-- <<< Seasons

local function storageKey(offer)
	if offer.kind == "wings" then
		return S.shopWingsBase + offer.id
	elseif offer.kind == "aura" then
		return S.shopAuraBase + offer.id
	elseif offer.kind == "shader" then
		return S.shopShaderBase + offer.id
	elseif offer.kind == "frame" and FRAME_INDEX[offer.frame] then
		return frameKey(FRAME_INDEX[offer.frame])
	end
	return nil
end

local function sexLook(player, offer)
	if player:getSex() == PLAYERSEX_FEMALE then
		return offer.lookfemale or offer.looktype
	end
	return offer.looktype
end

-- does the player own this cosmetic already
function Shop.owns(player, offer)
	local key = storageKey(offer)
	if key then
		return player:getStorageValue(key) > 0
	elseif offer.kind == "outfit" or offer.kind == "addons" then
		return player:hasOutfit(sexLook(player, offer), 3)
	elseif offer.kind == "mount" then
		return player:hasMount(offer.id)
	elseif offer.kind == "unlock" and ChaosShopServices and ChaosShopServices.owns then
		return ChaosShopServices.owns(player, offer) -- Cosmetics: unlocks owned show as owned
	elseif offer.kind == "exclusive" and ChaosExclusives and ChaosExclusives.owns then
		return ChaosExclusives.owns(player:getAccountId(), offer.exclusive) -- Founder Pack: account-wide
	end
	return false
end

local function weekStart(t)
	local hour = SF.weekHour or 6
	return ChaosTimezone.time({year = 1970, month = 1, day = 5, hour = hour, min = 0, sec = 0}) + K.weekKey(t, hour) * 604800
end

-- key: one offer key, or a list of keys (a weekly group counts its offers together)
local function boughtCount(accountId, key, since)
	local where
	if type(key) == "table" then
		local list = {}
		for i, k in ipairs(key) do
			list[i] = db.escapeString(k)
		end
		where = "`offer_key` IN (" .. table.concat(list, ", ") .. ")"
	else
		where = "`offer_key` = " .. db.escapeString(key)
	end
	local rows = Chaos.select("SELECT COUNT(*) AS `n` FROM `" .. T_PURCHASES .. "` WHERE `account_id` = " .. accountId ..
		" AND " .. where .. " AND `created` >= " .. (since or 0), {{"n", "n"}})
	return rows[1] and rows[1].n or 0
end

-- the keys a weekly limit counts for this offer: its group, or itself
local function weeklyKeys(offer)
	return offer.weeklyGroup and WEEK_GROUPS[offer.weeklyGroup] or offer.key
end

-- keys of the oncePerAccount offers the account bought
local ONCE = {}
for key, offer in pairs(byKey) do
	if offer.oncePerAccount then
		ONCE[#ONCE + 1] = db.escapeString(key)
	end
end
-- the offer keys (DISC_LIST) another character of the account bought for itself and still has
local function ownedByOthers(player)
	local set = {}
	if next(DISC_LIST) == nil then
		return set
	end
	local list = {}
	for k in pairs(DISC_LIST) do
		list[#list + 1] = db.escapeString(k)
	end
	table.sort(list)
	local rows = Chaos.select("SELECT DISTINCT p.`offer_key` AS `offer_key` FROM `" .. T_PURCHASES .. "` p JOIN `players` c ON c.`id` = p.`player_id` " ..
		"WHERE p.`account_id` = " .. player:getAccountId() .. " AND p.`player_id` <> " .. player:getGuid() ..
		" AND p.`gift_player` = 0 AND p.`offer_key` IN (" .. table.concat(list, ", ") .. ")", {{"offer_key", "s"}})
	for _, r in ipairs(rows) do
		set[r.offer_key] = true
	end
	return set
end

local function onceBought(accountId)
	local set = {}
	if #ONCE == 0 then
		return set
	end
	local rows = Chaos.select("SELECT DISTINCT `offer_key` FROM `" .. T_PURCHASES .. "` WHERE `account_id` = " .. accountId ..
		" AND `offer_key` IN (" .. table.concat(ONCE, ",") .. ")", {{"offer_key", "s"}})
	for _, r in ipairs(rows) do
		set[r.offer_key] = true
	end
	return set
end

-- ------------------------------------------------------------------ prices and the per-player view
function Shop.context(t)
	t = t or now()
	local f = SF.featured or {}
	local keys = {}
	for _, k in ipairs(K.featured(f.pool or {}, K.weekKey(t, SF.weekHour or 6), #(f.pool or {}))) do
		if byKey[k] and #keys < (f.count or 0) then
			keys[#keys + 1] = k
		end
	end
	local featured = {}
	for _, k in ipairs(keys) do
		featured[k] = f.pct or 0
	end
	return {now = t, sales = SF.sales, new = SF.new, featured = featured, featuredKeys = keys,
		rotationEndsIn = K.weekEnds(t, SF.weekHour or 6) - t}
end

local function entry(offer, ctx)
	local cost, oldCost, tags = K.price(offer, offer.category, ctx, offer.parent)
	-- another character of the account owns it (Shop.personalOffer): the account discount, when it beats a sale
	if offer.accountPct then
		local reduced = K.discountCost(offer.cost, offer.accountPct)
		if reduced < cost then
			if oldCost then
				table.remove(tags, 1) -- the sale's tag: the account discount replaces it
			end
			oldCost, cost = offer.cost, reduced
			table.insert(tags, 1, "Account -" .. offer.accountPct .. "%")
		end
	end
	if offer.kind == "bundle" and offer.listSum and offer.listSum > cost then
		oldCost = offer.listSum
		table.insert(tags, 1, (offer.pack and "Pack" or offer.oncePerAccount and "Starter" or "Bundle") .. " -" ..
			math.floor((offer.listSum - cost) * 100 / offer.listSum + 0.5) .. "%")
	end
	return {offer = offer, cost = cost, oldCost = oldCost, tags = tags}
end

-- a discount bundle (pct) for this player: the parts the player owns already are left out and lower the price; nil when
-- every part is owned (the bundle is hidden). Bundles with a fixed cost (the starter packs) stay as they are.
-- A pack (`pack`, O1175) has both a cost and a pct: it costs the smaller of the two, counted on what its parts cost this
-- player now (a sale, the account discount), so the saving shown is never more than the real one.
local function packPart(player, p, ctx, owned)
	local cost = K.price(p, p.category, ctx, p.parent)
	local mine = Shop.personalOffer(player, p, owned)
	if mine.accountPct then
		cost = math.min(cost, K.discountCost(p.cost, mine.accountPct))
	end
	return cost
end

local function partOwned(player, p)
	local ok, has = pcall(Shop.owns, player, p)
	if ok and has then
		return true
	end
	if p.kind == "service" and ChaosShopServices and ChaosShopServices.has then
		ok, has = pcall(ChaosShopServices.has, player, p)
		return ok and has == true
	end
	return false
end

function Shop.personalBundle(player, o, ctx, owned)
	if o.pack and o.resolved then
		local parts, costs, sum, have = {}, {}, 0, 0
		for _, p in ipairs(o.resolved) do
			if partOwned(player, p) then
				have = have + 1
			else
				parts[#parts + 1] = p
				costs[#parts] = packPart(player, p, ctx or Shop.context(), owned)
				sum = sum + costs[#parts]
			end
		end
		if #parts == 0 then
			return nil
		end
		local c = {}
		for k, v in pairs(o) do
			c[k] = v
		end
		c.resolved, c.partCosts, c.listSum = parts, costs, sum
		c.cost = math.min(o.cost, K.bundleCost({pct = o.pct}, sum))
		if have > 0 then
			c.ownedParts = have
			c.description = (o.description or "") .. string.format(" You own %d of its parts: they are left out of the price.", have)
		end
		return c
	end
	if o.kind ~= "bundle" or not o.pct or not o.resolved then
		return o
	end
	local parts, sum, owned = {}, 0, 0
	for _, p in ipairs(o.resolved) do
		local ok, has = pcall(Shop.owns, player, p)
		if ok and has then
			owned = owned + 1
		else
			parts[#parts + 1] = p
			sum = sum + (p.cost or 0)
		end
	end
	if owned == 0 then
		return o
	end
	if #parts == 0 then
		return nil
	end
	local c = {}
	for k, v in pairs(o) do
		c[k] = v
	end
	c.resolved, c.listSum, c.ownedParts = parts, sum, owned
	c.cost = K.bundleCost({pct = o.pct}, sum)
	c.gift = false
	c.description = (o.description or "") .. string.format(" You own %d of its parts: they are left out of the price.", owned)
	return c
end

-- What this player sees of an offer besides bundles (personalBundle): the price by level (levelPrices) and the account
-- discount (accountDiscount, `owned` = ownedByOthers). A copy; the offer itself never changes.
function Shop.personalOffer(player, o, owned)
	if o.levelPrices then
		local cost = K.levelCost(o, player:getLevel())
		if cost ~= o.cost then
			local c = {}
			for k, v in pairs(o) do
				c[k] = v
			end
			c.cost = cost
			o = c
		end
	end
	if o.accountDiscount and owned then
		for _, k in ipairs(DISC_KEYS[o.key] or {}) do
			if owned[k] then
				local c = {}
				for key, v in pairs(o) do
					c[key] = v
				end
				c.accountPct = o.accountDiscount
				c.gift = false
				c.description = (o.description or "") .. string.format(" Another character of your account has it: %d%% off.", o.accountDiscount)
				return c
			end
		end
	end
	return o
end

-- the categories this player sees now, in tree order (K.arrange): {{name, icon, parent?, endsIn?, offers = {entry, ...}}}
function Shop.view(player, t)
	local ctx = Shop.context(t)
	local bought = onceBought(player:getAccountId())
	local owned = ownedByOthers(player)
	local level = player:getLevel()
	local at = ctx.now
	local function visible(o)
		-- a service may refuse to be listed (service.listed(offer) == false): the Everfull tiers whose item the server
		-- does not have (install_potions.py not run) are not shown, so the store never offers what cannot exist
		local svc = o.kind == "service" and ChaosShopServices and ChaosShopServices.services and
			ChaosShopServices.services[o.service or ""]
		if svc and svc.listed and svc.listed(o) == false then
			return false
		end
		return not (o.oncePerAccount and bought[o.key]) and not (o.maxLevel and level > o.maxLevel) and
			K.windowState(o, at) == nil -- a time-limited offer (Founder Pack): only inside its window
	end
	local list = {}
	local function add(cat, offers)
		if #offers > 0 then
			list[#list + 1] = {name = cat.name, icon = cat.icon, parent = cat.parent, offers = offers}
		end
	end
	for _, cat in ipairs(CATS) do
		local offers = {}
		for _, o in ipairs(cat.rotationOnly and {} or cat.offers) do -- rotationOnly: sold only through "This week"
			local mine = visible(o) and Shop.personalBundle(player, o, ctx, owned) or nil
			if mine then
				offers[#offers + 1] = entry(Shop.personalOffer(player, mine, owned), ctx)
			end
		end
		add(cat, offers)
	end
	list = K.arrange(list)
	local featured = {}
	for _, k in ipairs(ctx.featuredKeys) do
		local o = byKey[k]
		if visible(o) then
			local e = entry(Shop.personalOffer(player, o, owned), ctx)
			featured[#featured + 1] = e
		end
	end
	if #featured > 0 then
		-- right after the Starter packs, or first when none is for sale to this player
		local pos = (list[1] and CATS[1].starter and list[1].name == CATS[1].name) and 2 or 1
		table.insert(list, pos, {name = (SF.featured or {}).name or "Featured", icon = Shop.iconOf(featured[1].offer),
			offers = featured, endsIn = ctx.rotationEndsIn})
	end
	return list
end

-- a category icon from an offer
function Shop.iconOf(offer)
	if offer.kind == "mount" then
		return {outfit = {type = offer.clientid, rotating = true}}
	elseif offer.kind == "outfit" then
		return {outfit = {type = offer.looktype, head = 2, body = 116, legs = 114, feet = 114, addons = 3, rotating = true}}
	end
	return {item = 2160}
end

-- ------------------------------------------------------------------ offers as the client shows them
local PREVIEW = {type = 128, head = 114, body = 94, legs = 94, feet = 114, addons = 3, rotating = true}

local function previewWith(field, value)
	local o = {}
	for k, v in pairs(PREVIEW) do
		o[k] = v
	end
	o[field] = value
	return o
end

local function giftable(offer)
	-- >>> Hideouts: an unlock offer opts in with gift = true (the hideout decorations, hideout_store.lua)
	if offer.kind == "unlock" and offer.gift == true then
		return true
	end
	-- <<< Hideouts
	if offer.gift == false or not K.GIFTABLE[offer.kind] then
		return false
	end
	for _, p in ipairs(offer.resolved or {}) do
		-- a Pact part is giftable only when it says so (the Pacto Completo: the days go to the receiver's account)
		if p.kind == "pact" then
			if not p.giftable then
				return false
			end
		elseif not K.GIFTABLE[p.kind] then
			return false
		end
	end
	return true
end

-- a stackable item type (drawn by its count: shop_core.lua C.iconCount)
local function stackable(it)
	local ok, v = pcall(function() return it:isStackable() end)
	return ok and v and true or false
end

-- the plain figure an outline or an outfit shader is shown on (client LookPreviewCore.NEUTRAL)
local NEUTRAL = {type = 128, head = 76, body = 57, legs = 76, feet = 95, addons = 0}

-- what only this side knows for K.lookOf: the viewer's sex, the client ids of wings and auras, shader names, the
-- cosmetics' own appearance (cosmetics.lua)
local function lookSource(player)
	return {
		outfitLook = function(o)
			return player and sexLook(player, o) or o.looktype
		end,
		wings = function(id)
			return (WINGS[id] or {}).clientid or 0
		end,
		aura = function(id)
			return (AURAS[id] or {}).clientid or 0
		end,
		shader = function(id)
			return (SHADERS[id] or {}).name
		end,
		cosmetic = function(unlock)
			if not (ChaosCosmetics and ChaosCosmetics.offerLook) then
				return nil
			end
			local okLook, l = pcall(ChaosCosmetics.offerLook, unlock)
			return okLook and l or nil
		end
	}
end

-- the picture of an offer or a category: its own cosmetic (outfit, mount, aura, wings, shader, outline, effect, print,
-- plate frame, colour), not a stand-in item. Returns the look option (sent as `look`) and the creature outfit the icon
-- is drawn with when it is a creature (outline, shader unlock, bundle); the client draws the rest from the look.
local function appearanceOf(offer, player)
	local look = K.lookOf(offer, lookSource(player))
	if not look then
		return nil, nil
	end
	return look, K.iconOutfit(look, PREVIEW, NEUTRAL)
end

-- the description of an offer in the player's language: sentence by sentence, numbers as %d (itemdesc_i18n_core.lua);
-- a sentence without an entry stays English
local function localDescription(player, text)
	if not player or type(text) ~= "string" or text == "" or not (Chaos and Chaos.lang and Chaos.tx) or Chaos.lang(player) == "en" then
		return text
	end
	if not ChaosItemDescI18n then
		dofile("data/scripts/chaos/itemdesc_i18n_core.lua")
	end
	local ok, out = pcall(ChaosItemDescI18n.translate, text, function(t)
		return Chaos.tx(player, t)
	end)
	return ok and out or text
end

local clientOffer
function clientOffer(e, player)
	local offer = e.offer
	local view = {cost = e.cost, oldCost = e.oldCost, title = offer.name, description = offer.description or ""}
	if e.tags and #e.tags > 0 then
		view.tags = e.tags
	end
	if offer.kind == "item" then
		local it = ItemType(offer.id)
		view.type, view.item, view.count = "item", it:getClientId(), offer.count or 1
		-- the items the buyer gets: the only count the card writes as "xN" (view.count is how the picture is drawn)
		view.amount = offer.count or 1
		view.title = view.title or it:getName()
	elseif offer.kind == "wings" then
		local w = WINGS[offer.id] or {}
		view.type, view.outfit = "outfit", previewWith("wings", w.clientid or 0)
		view.title = view.title or w.name or ("Wings " .. offer.id)
		view.description = offer.description or "Wings for every outfit, yours for good."
	elseif offer.kind == "aura" then
		local a = AURAS[offer.id] or {}
		view.type, view.outfit = "outfit", previewWith("aura", a.clientid or 0)
		view.title = view.title or a.name or ("Aura " .. offer.id)
		view.description = offer.description or "An aura around your character, yours for good."
	elseif offer.kind == "shader" then
		local s = SHADERS[offer.id] or {}
		view.type, view.outfit = "outfit", previewWith("shader", s.name or "")
	elseif offer.kind == "outfit" or offer.kind == "addons" then
		-- the look of the viewer's sex
		local look = player and sexLook(player, offer) or offer.looktype
		view.type = "outfit"
		view.outfit = {type = look, head = 2, body = 116, legs = 114, feet = 114, addons = 3, rotating = true}
		if offer.kind == "addons" then
			view.title = view.title .. " Addons"
		end
	elseif offer.kind == "mount" then
		view.type, view.outfit = "outfit", {type = offer.clientid, rotating = true}
	elseif offer.kind == "premium" then
		view.type, view.item, view.count = "item", ItemType(16101):getClientId(), 1
	elseif offer.kind == "unlock" and offer.look then
		-- a pet (pets.lua): its outfit
		view.type, view.outfit = "outfit", {type = offer.look, rotating = true}
	else
		-- services, unlocks, frames, bundles: the icon is any item picture
		local it = ItemType(offer.icon or 1949)
		view.type, view.item, view.count = "item", it:getClientId(), K.iconCount(offer, stackable(it))
	end
	-- its own appearance: the client draws the icon from it (a creature, a picture or the effect itself) and shows it on
	-- the character when the offer is picked; items, services and the like have none and keep the item picture
	local look, iconOutfit = appearanceOf(offer, player)
	if look then
		view.look = look
		if iconOutfit and view.type ~= "outfit" then
			view.type, view.outfit, view.item, view.count = "outfit", iconOutfit, nil, nil
		end
	end
	-- what a look offer is (outfit, addons, mount, wings, aura, shader): the client's look preview puts a mount under
	-- the player's own character and the others on it (client/MANIFEST.md "Look preview"); a pet has none
	if view.type == "outfit" and offer.kind ~= "unlock" then
		view.kind = offer.kind
	end
	if offer.kind == "bundle" and pactGrant() and offer.pactNote ~= false then
		for _, p in ipairs(offer.resolved or {}) do
			if p.kind == "pact" then
				view.description = view.description .. " +" .. p.days .. " days of Chaos Pact."
			end
		end
	end
	view.title = view.title or "Offer"
	-- a pack shows what is in it: the picture, the name and today's price of each part; `hero` is a big card of the home page
	if offer.pack then
		view.hero = offer.hero or nil
		view.parts = {}
		for i, p in ipairs(offer.resolved or {}) do
			local v = clientOffer({offer = p, cost = (offer.partCosts or {})[i] or p.cost}, player)
			view.parts[i] = {title = v.title, cost = v.cost, type = v.type, item = v.item, count = v.count, outfit = v.outfit}
		end
	end
	view.gift = giftable(offer) or nil
	-- >>> Cosmetics: a preview (an effect only the buyer sees, or the colour) for cosmetic unlocks (cosmetics.lua)
	if offer.kind == "unlock" and ChaosCosmetics and ChaosCosmetics.offerPreview then
		view.preview = ChaosCosmetics.offerPreview(offer.unlock)
	end
	-- <<< Cosmetics
	if player and Shop.owns(player, offer) then
		view.owned = true
		view.description = "Owned. " .. view.description
	end
	view.description = localDescription(player, view.description)
	-- a time-limited offer says when it ends, first (the store shows about three lines): "Disponível até 18/12/2026 15:00."
	local note = K.windowNote(offer, player and Chaos.lang and Chaos.lang(player) or "en")
	if note then
		view.description = note .. " " .. view.description
	end
	return view
end

Shop.clientOffer = clientOffer

-- the icon of a category or a parent into entry: icon = {item, count?} or {outfit}; first = its first offer
local function iconInto(entry, icon, first, player)
	icon = icon or {item = 2160}
	if icon.item then
		local it = ItemType(icon.item)
		entry.type, entry.item, entry.count = "item", it:getClientId(), K.iconCount(icon, stackable(it))
		-- a category of cosmetics (outlines, kill effects, creatures ...) shows its first cosmetic, not a stand-in item,
		-- when that reads as a small icon (K.categoryShowsLook)
		local look, iconOutfit
		if first then
			look, iconOutfit = appearanceOf(first, player)
		end
		if look and K.categoryShowsLook(look) then
			entry.look = look
			if iconOutfit then
				entry.type, entry.outfit, entry.item, entry.count = "outfit", iconOutfit, nil, nil
			end
		end
	else
		entry.type, entry.outfit = "outfit", icon.outfit
	end
	return entry
end

local function categoriesView(player, list)
	local out = {}
	for c, category in ipairs(list or Shop.view(player)) do
		-- endsIn: the weekly rotation's seconds until it changes (the client counts down); size: how many offers (not
		-- `count`, which is the icon's item count, nor `offers`, which an old client fills with its pages)
		local entry = {name = category.name, pages = math.max(1, math.ceil(#category.offers / cfg.perPage)),
			endsIn = category.endsIn, parent = category.parent, size = #category.offers}
		out[c] = iconInto(entry, category.icon, category.offers[1] and category.offers[1].offer, player)
	end
	return out
end

-- the parents of the subcategories in list (K.groupsOf), with their icons; a parent without an icon of its own in
-- shop_config.lua `groups` shows its first subcategory's
local function groupsView(player, list)
	local out, firstOf = {}, {}
	for _, category in ipairs(list) do
		if category.parent and not firstOf[category.parent] then
			firstOf[category.parent] = category
		end
	end
	for i, g in ipairs(K.groupsOf(list, cfg.groups)) do
		local first = firstOf[g.name]
		local entry = {name = g.name, size = g.size, children = g.children}
		if g.icon then
			iconInto(entry, g.icon, nil, player)
		else
			iconInto(entry, first.icon, first.offers[1] and first.offers[1].offer, player)
		end
		out[i] = entry
	end
	return out
end

local function pageOf(list, c, p)
	local cat = list[c]
	if not cat then
		return nil
	end
	local out = {}
	for i = (p - 1) * cfg.perPage + 1, math.min(#cat.offers, p * cfg.perPage) do
		out[#out + 1] = cat.offers[i]
	end
	return #out > 0 and out or nil
end

-- ------------------------------------------------------------------ coins
-- Two buckets (O919, coin_buckets_core.lua): `coins` is the balance, LEAST(`bought`, `coins`) its part bought with real
-- money (never expires), the rest earned (25% up to 500 carried at a season rollover). Every credit names its bucket.
-- The season pass coins back (owner 2026-12-08) sit in `pass`: earned coins the rollover never cuts.
local CB = ChaosCoinBuckets
function Shop.getCoins(accountId)
	local rows = Chaos.select("SELECT `coins` FROM `" .. T_COINS .. "` WHERE `account_id` = " .. accountId, {{"coins", "n"}})
	return rows[1] and rows[1].coins or 0
end

-- coins, bought part, earned part (with the pass part), the stored bought, the pass part (owner 2026-12-08)
function Shop.getBuckets(accountId)
	local r = Chaos.select("SELECT `coins`, `bought`, `pass` FROM `" .. T_COINS .. "` WHERE `account_id` = " .. accountId,
		{{"coins", "n"}, {"bought", "n"}, {"pass", "n"}})[1]
	local coins, raw = r and r.coins or 0, r and r.bought or 0
	local b, p, e = CB.split3(coins, raw, r and r.pass or 0)
	return coins, b, e + p, raw, p
end

-- what the account paid in coins net (credited donations less what refunds and chargebacks took back)
local hasPayTable
function Shop.paidNet(accountId)
	local payTable = TB.coinPayments or "chaos_coin_payments"
	if not hasPayTable then -- asked again until it exists (shop_payments.lua creates it)
		local r = Chaos.select("SELECT COUNT(*) AS `n` FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = " ..
			db.escapeString(payTable), {{"n", "n"}})[1]
		hasPayTable = r ~= nil and (r.n or 0) > 0
	end
	local ok, rows = pcall(Chaos.select, CB.paidNetSql(T_ORDERS, hasPayTable and payTable or nil, accountId), {{"n", "n"}})
	return ok and rows and rows[1] and math.max(0, rows[1].n or 0) or 0
end

-- the one door of a coin credit (tools/ci/check_coin_buckets.py holds every caller to a bucket):
--   bucket "bought" (a credited donation), "earned", "pass" (the season pass premium track's coins back: never cut at a
--   rollover, owner 2026-12-08), "refund" (own coins back, split not kept: bought up to the paid net),
--   or the split {bought, earned} a spend returned. A negative amount (staff /coins) takes coins away, earned first.
function Shop.addCoins(accountId, amount, bucket)
	amount = math.floor(tonumber(amount) or 0)
	if amount == 0 then
		return true
	end
	if amount < 0 then
		return db.query(CB.takeSql(T_COINS, accountId, -amount))
	end
	local sql, why = CB.creditSql(T_COINS, accountId, amount, bucket, bucket == "refund" and Shop.paidNet(accountId) or nil)
	if not sql then
		-- a caller without a bucket: earned (never protected by mistake), and said in the log
		log(string.format("addCoins without a bucket (%s): %d coins to account %d counted as earned", tostring(why), amount, accountId))
		sql = CB.creditSql(T_COINS, accountId, amount, "earned")
	end
	return db.query(sql)
end

-- takes the coins if the account has them, earned first; true and the split taken ({bought, earned}) on success. Another
-- process changes the balance too (the website's Character Bazaar takes bids from it): the UPDATE holds the row as read
-- and counts only when it changed it (ROW_COUNT), since db.query is true for an UPDATE whose WHERE matched nothing.
local function spend(accountId, amount)
	for _ = 1, 3 do
		local coins, _, _, raw = Shop.getBuckets(accountId)
		local split = CB.spendSplit(coins, raw, amount)
		if not split then
			return false
		end
		if db.query(CB.spendExactSql(T_COINS, accountId, amount, coins, raw)) then
			local r = Chaos.select("SELECT ROW_COUNT() AS `n`", {{"n", "n"}})[1]
			if r ~= nil and r.n == 1 then
				return true, split
			end
		end
	end
	return false
end

-- the store status block: the balance and its buckets (the client's coin tooltip, O919; pass: owner 2026-12-08)
function Shop.status(accountId)
	local coins, b, e, _, p = Shop.getBuckets(accountId)
	-- the carry of the earned coins at a season end (season_config.lua carry, O919) for the tooltip of the balance
	local carry = (Chaos.seasonConfig or {}).carry or {}
	return {points = coins, bought = b, earned = e - p, pass = p, carryPct = math.floor((carry.earnedShare or 0.25) * 100 + 0.5),
		carryCap = carry.earnedCap or 500, buyUrl = cfg.buyUrl or "", ad = {}}
end

-- the split of rows from before the buckets (server/sql/chaos_zz_coin_buckets.sql does the same) and the columns
function Shop.repairBuckets()
	local have = Chaos.select("SELECT COUNT(*) AS `n` FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = " ..
		db.escapeString(T_COINS), {{"n", "n"}})[1]
	if not have or (have.n or 0) == 0 then
		return 0
	end
	db.query("ALTER TABLE `" .. T_COINS .. "` ADD COLUMN IF NOT EXISTS `bought` int(11) NOT NULL DEFAULT 0, ADD COLUMN IF NOT EXISTS " ..
		"`rolled_season` smallint(5) unsigned NOT NULL DEFAULT 0, ADD COLUMN IF NOT EXISTS `bucket_init` tinyint(1) NOT NULL DEFAULT 0, ADD COLUMN IF NOT EXISTS `pass` int(11) NOT NULL DEFAULT 0")
	db.query("ALTER TABLE `" .. T_COINS .. "` ALTER COLUMN `bucket_init` SET DEFAULT 1")
	local rows = Chaos.select("SELECT `account_id` FROM `" .. T_COINS .. "` WHERE `bucket_init` = 0", {{"account_id", "n"}})
	for _, r in ipairs(rows) do
		db.query(string.format("UPDATE `%s` SET `bought` = LEAST(`coins`, %d), `bucket_init` = 1 WHERE `account_id` = %d AND `bucket_init` = 0",
			T_COINS, Shop.paidNet(r.account_id), r.account_id))
	end
	if #rows > 0 then
		log(string.format("coin buckets: %d account(s) split into bought and earned", #rows))
	end
	return #rows
end

-- the season rollover of the earned coins (O919; season.lua calls it once a season has ended): per account
-- earned = min(floor(earned * share), cap), bought and the season pass coins untouched (owner 2026-12-08), once per
-- account and season. One log line per account.
-- Returns the accounts that lost coins, the coins removed and the rows still to roll (a row another process changed
-- three times in a row: the next check tries again).
function Shop.rollEarned(seasonId, share, cap)
	local accounts, removed = 0, 0
	local function due()
		return Chaos.select(string.format("SELECT `account_id`, `coins`, `bought`, `pass` FROM `%s` WHERE `rolled_season` < %d",
			T_COINS, seasonId), {{"account_id", "n"}, {"coins", "n"}, {"bought", "n"}, {"pass", "n"}})
	end
	local rows = due()
	for _ = 1, 3 do
		if #rows == 0 then
			break
		end
		for _, r in ipairs(rows) do
			local sql, n = CB.rollSql(T_COINS, r.account_id, seasonId, r.coins, r.bought, share, cap, r.pass)
			if db.query(sql) then
				local c = Chaos.select("SELECT ROW_COUNT() AS `n`", {{"n", "n"}})[1]
				if c and c.n == 1 and n.earned > 0 then
					accounts, removed = accounts + 1, removed + n.removed
					print(string.format("[Chaos coins] season %d rollover: account %d bought %d pass %d earned %d kept %d removed %d",
						seasonId, r.account_id, n.bought, n.pass, n.earned, n.kept, n.removed))
				end
			end
		end
		rows = due()
	end
	return accounts, removed, #rows
end
Shop.spend = spend

-- the split of old balances at every load (idempotent: only rows still marked bucket_init = 0)
local okRepair, repairErr = pcall(Shop.repairBuckets)
if not okRepair then
	log("coin buckets: repair failed: " .. tostring(repairErr))
end

local function logHistory(player, title, cost)
	db.asyncQuery("INSERT INTO `" .. T_HISTORY .. "` (`account_id`, `player_id`, `title`, `cost`, `created`) VALUES (" ..
		player:getAccountId() .. ", " .. player:getGuid() .. ", " .. db.escapeString(title) .. ", " .. cost .. ", " .. os.time() .. ")")
end

-- the purchase log (synchronous: weekly limits and starter packs read it right after)
local function logPurchase(player, offer, title, price, listPrice, giftAccount, giftPlayer)
	db.query("INSERT INTO `" .. T_PURCHASES .. "` (`account_id`, `player_id`, `player_name`, `level`, `offer_key`, `category`, " ..
		"`title`, `price`, `list_price`, `gift_account`, `gift_player`, `created`) VALUES (" .. player:getAccountId() .. ", " ..
		player:getGuid() .. ", " .. db.escapeString(player:getName()) .. ", " .. player:getLevel() .. ", " ..
		db.escapeString(offer.key) .. ", " .. db.escapeString(offer.category or "") .. ", " .. db.escapeString(title) .. ", " ..
		price .. ", " .. (listPrice or price) .. ", " .. (giftAccount or 0) .. ", " .. (giftPlayer or 0) .. ", " .. os.time() .. ")")
end

-- ------------------------------------------------------------------ protocol
local function send(player, action, data, withStatus)
	local payload = {action = action, data = data}
	if withStatus then
		payload.status = Shop.status(player:getAccountId())
	end
	local buffer = json.encode(payload)
	-- over the engine's string limit (the category list with its icons, search results): in parts, which the client's
	-- ProtocolGame.registerExtendedJSONOpcode joins (old clients too)
	if Chaos.extendedOpcodeMax and Chaos.sendChunked and #buffer > Chaos.extendedOpcodeMax then
		Chaos.sendChunked(player, OPCODE, buffer)
		return
	end
	player:sendExtendedOpcode(OPCODE, buffer)
end

-- title and text in the buyer's language: a key, a deferred text (ChaosI18n.msg) or a text already translated
local function message(player, title, text)
	send(player, "message", {title = Chaos.t(player, title), msg = Chaos.tx(player, text)}, true)
end

-- the tree: the parents first (a new client builds the tree when "categories" comes), then the categories
local function sendCategories(player, list)
	list = list or Shop.view(player)
	send(player, "category_groups", groupsView(player, list))
	send(player, "categories", categoriesView(player, list), true)
end

-- ------------------------------------------------------------------ checks before coins are taken
local function nameOf(offer)
	if offer.name then
		return offer.name
	end
	local x = (offer.kind == "wings" and WINGS[offer.id]) or (offer.kind == "aura" and AURAS[offer.id]) or nil
	return x and x.name or offer.key
end

-- why the Pact days of a gift cannot go to an account whose player is offline (the stacking cap), or nil: asked before the
-- coins are taken; the login delivery asks again (Shop.deliverGifts) and refunds when the cap was reached by then
function Shop.offlinePactProblem(accountId, offer)
	for _, part in ipairs(offer.kind == "bundle" and offer.resolved or {offer}) do
		if part.kind == "pact" then
			if part.required and not pactGrant() then
				return "This offer is not available."
			end
			local api = _G[cfg.pact.api]
			if api and api.checkDaysAccount then
				local problem = api.checkDaysAccount(accountId, part.days)
				if problem then
					return problem
				end
			end
		end
	end
	return nil
end

-- why `target` cannot get this offer now (nil = it can); gift = bought by someone else
local function partProblem(target, offer, gift)
	if offer.kind == "pact" then
		-- Pact days of a bundle: a `required` part (the Pacto Completo) needs the Pact system loaded, else it would be sold
		-- and not given; and the days must fit under the stacking cap (a Pacto Completo of 180 days on top of a long Pact is
		-- refused, nothing taken). The starter packs' small parts are left out when the system is not there.
		if offer.required and not pactGrant() then
			return "This offer is not available."
		end
		local api = _G[cfg.pact.api]
		if type(target) ~= "number" and api and api.checkDays then
			return api.checkDays(target, offer.days)
		end
		return nil
	end
	if offer.kind == "exclusive" and not (ChaosExclusives and ChaosExclusives.grant) then
		return "This offer is not available."
	end
	if Shop.owns(target, offer) then
		if gift then
			return ChaosI18n.msg("%s already owns %s.", target:getName(), nameOf(offer))
		end
		return ChaosI18n.msg("You already own %s.", nameOf(offer))
	end
	if not gift and offer.premium and (offer.kind == "outfit" or offer.kind == "addons" or offer.kind == "mount") and
		not target:isPremium() then
		return ChaosI18n.msg("%s needs a Premium account to wear. Get Premium Time first.", nameOf(offer))
	end
	if offer.kind == "service" or offer.kind == "unlock" then
		if not ChaosShopServices then
			return "This offer is not available."
		end
		return ChaosShopServices.check(target, offer)
	end
	return nil
end

function Shop.partsProblem(target, offer, gift)
	local parts = offer.kind == "bundle" and offer.resolved or {offer}
	for _, part in ipairs(parts) do
		local problem = partProblem(target, part, gift)
		if problem then
			return problem
		end
	end
	return nil
end

local function offerProblem(player, offer, gift)
	-- a time-limited offer (Founder Pack): refused before its start and from its end on, whatever the client shows
	local window = K.windowState(offer, now())
	if window then
		if window == "early" then
			return ChaosI18n.msg("%s is not on sale yet.", nameOf(offer))
		end
		return ChaosI18n.msg("%s is no longer on sale.", nameOf(offer))
	end
	-- >>> Seasons: the buyer, or the receiver of a gift
	local seasonal = Shop.seasonProblem(gift or player, offer, gift ~= nil)
	if seasonal then
		return seasonal
	end
	-- <<< Seasons
	if not gift then
		if offer.maxLevel and player:getLevel() > offer.maxLevel then
			return ChaosI18n.msg("%s is for characters up to level %s.", nameOf(offer), offer.maxLevel)
		end
		if offer.oncePerAccount and boughtCount(player:getAccountId(), offer.key, 0) > 0 then
			return ChaosI18n.msg("Your account already bought %s.", nameOf(offer))
		end
	end
	-- the store sells for Chaos Coins (real money): beta test mode lifts a weekly limit only for the offers the owner named in
	-- beta_mode_config.lua storeOfferKeys (empty by default; beta_mode_core.lua)
	local betaLifted = ChaosBetaMode and ChaosBetaMode.storeLifted(offer.key)
	if offer.weeklyLimit and not betaLifted and boughtCount(player:getAccountId(), weeklyKeys(offer), weekStart(now())) >= offer.weeklyLimit then
		return ChaosI18n.msg("You bought %s %s times this week; the limit resets on Monday.", offer.weeklyGroupName or nameOf(offer), offer.weeklyLimit)
	end
	return Shop.partsProblem(gift or player, offer, gift ~= nil)
end

-- ------------------------------------------------------------------ delivery
-- the purse delivery (store_delivery.lua): every item goes into the character's purse (the store inbox), else the
-- depot inbox, else the backpack (README "Store", Delivery to the purse)
local function delivery()
	if not ChaosStoreDelivery then
		dofile("data/scripts/chaos/store_delivery.lua")
	end
	return ChaosStoreDelivery
end

local function runUndos(undos)
	for i = #undos, 1, -1 do
		pcall(undos[i])
	end
end

-- gives one offer (not a bundle); returns true or an error text. Items placed are added to `receipt` (a bundle
-- shares one, so a later failing part takes them back and the buyer gets one line); `undos` collects rollback hooks
-- for non-item parts of a bundle.
local function deliverOne(player, offer, receipt, undos)
	if offer.kind == "item" then
		-- the rune packs (overflowInbox) too: stacks of at most 100, each into the purse
		local got, err = delivery().giveItems(player, offer.id, offer.count or 1, receipt)
		if not got then
			return err
		end
		return true
	elseif offer.kind == "wings" then
		player:addWings(offer.id)
	elseif offer.kind == "aura" then
		player:addAura(offer.id)
	elseif offer.kind == "shader" then
		player:addShader(offer.id)
	elseif offer.kind == "frame" then
		local prev = player:getStorageValue(S.shopFrameActive)
		player:setStorageValue(S.shopFrameActive, FRAME_INDEX[offer.frame] or 0)
		if undos then
			undos[#undos + 1] = function() player:setStorageValue(S.shopFrameActive, prev) end
		end
	elseif offer.kind == "outfit" or offer.kind == "addons" then
		-- both sexes' looks with both addons: a later sex change keeps them (the engine keeps outfits per look type)
		for _, look in ipairs(K.outfitLooks(offer)) do
			player:addOutfit(look)
			player:addOutfitAddon(look, 1)
			player:addOutfitAddon(look, 2)
		end
		if not player:hasOutfit(sexLook(player, offer), 3) then
			return "The outfit could not be added."
		end
	elseif offer.kind == "mount" then
		player:addMount(offer.id)
		if not player:hasMount(offer.id) and not (offer.premium and not player:isPremium()) then
			return "The mount could not be added."
		end
	elseif offer.kind == "premium" then
		player:addPremiumDays(offer.days)
		if undos and player.removePremiumDays then
			undos[#undos + 1] = function() player:removePremiumDays(offer.days) end
		end
	elseif offer.kind == "pact" then
		local grant = pactGrant()
		if grant then
			if grant(player, offer.days, offer.source or "store") == false then
				return "The offer could not be delivered."
			end
			if undos and ChaosPact and ChaosPact.revokeDays then
				local accId, days = player:getAccountId(), offer.days
				local prem = ChaosPactConfig and ChaosPactConfig.pact and ChaosPactConfig.pact.days and
					math.floor((ChaosPactConfig.pact.premiumDays or 0) * days / ChaosPactConfig.pact.days) or 0
				undos[#undos + 1] = function()
					ChaosPact.revokeDays(accId, days, "rollback")
					if prem > 0 and player.removePremiumDays then
						player:removePremiumDays(prem)
					end
				end
			end
		end
	elseif offer.kind == "service" or offer.kind == "unlock" then
		if not ChaosShopServices then
			return "This offer is not available."
		end
		return ChaosShopServices.deliver(player, offer, receipt, undos)
	elseif offer.kind == "exclusive" then
		-- Founder Pack: the piece for the whole account, applied to the characters online (exclusives.lua)
		if not (ChaosExclusives and ChaosExclusives.grant) then
			return "This offer is not available."
		end
		local accId = player:getAccountId()
		local had = ChaosExclusives.owns(accId, offer.exclusive)
		local granted, err = ChaosExclusives.grant(accId, offer.exclusive, "founder", player)
		if not granted and not had and not ChaosExclusives.owns(accId, offer.exclusive) then
			return err or "The offer could not be delivered."
		end
		if granted and not had and undos and ChaosExclusives.revoke then
			undos[#undos + 1] = function() ChaosExclusives.revoke(accId, offer.exclusive) end
		end
	else
		return "This offer cannot be bought."
	end
	local key = storageKey(offer)
	if key then
		local prev = player:getStorageValue(key)
		player:setStorageValue(key, 1)
		if undos then
			undos[#undos + 1] = function() player:setStorageValue(key, prev) end
		end
	end
	return true
end

-- items first (they can fail: no room), then services and unlocks, then cosmetics; a failing part takes back the
-- items and reversible grants of the bundle given so far
local ORDER = {item = 1, service = 2, unlock = 2, exclusive = 4}
function Shop.deliver(player, offer)
	local receipt = delivery().newReceipt()
	if offer.kind ~= "bundle" then
		local result = deliverOne(player, offer, receipt)
		if result == true then
			delivery().tell(player, receipt)
		end
		return result
	end
	local parts = {}
	for i, p in ipairs(offer.resolved) do
		parts[i] = p
	end
	table.sort(parts, function(a, b)
		return (ORDER[a.kind] or 3) < (ORDER[b.kind] or 3)
	end)
	local undos = {}
	for _, p in ipairs(parts) do
		local result = deliverOne(player, p, receipt, undos)
		if result ~= true then
			runUndos(undos)
			delivery().takeBack(receipt) -- the items of the bundle given so far, wherever they went
			return result
		end
	end
	delivery().tell(player, receipt)
	return true
end

local function afterDelivery(player)
	if ChaosNameplate and ChaosNameplate.refresh then
		pcall(ChaosNameplate.refresh, player)
	end
end

-- ------------------------------------------------------------------ gifts
local function giftTarget(player, name)
	local guid, realName = Chaos.findPlayer(tostring(name or ""))
	local t = {found = guid ~= nil, name = realName, guid = guid}
	if not guid then
		return t
	end
	t.self = guid == player:getGuid()
	local rows = Chaos.select("SELECT `account_id`, `group_id` FROM `players` WHERE `id` = " .. guid, {{"account_id", "n"}, {"group_id", "n"}})
	if not rows[1] then
		t.found = false
		return t
	end
	t.account, t.staff = rows[1].account_id, rows[1].group_id >= 2
	local bans = Chaos.select("SELECT COUNT(*) AS `n` FROM `account_bans` WHERE `account_id` = " .. t.account ..
		" AND (`expires_at` <= 0 OR `expires_at` > " .. now() .. ")", {{"n", "n"}})
	t.banned = (bans[1] and bans[1].n or 0) > 0
	return t
end

local function giftsToday(accountId)
	local rows = Chaos.select("SELECT COUNT(*) AS `n` FROM `" .. T_PURCHASES .. "` WHERE `account_id` = " .. accountId ..
		" AND `gift_player` > 0 AND `created` >= " .. (now() - 86400), {{"n", "n"}})
	return rows[1] and rows[1].n or 0
end

-- Pact and premium days go to the account at once, not with the character's save
local function accountDays(offer)
	if offer.kind == "pact" or offer.kind == "premium" then
		return true
	end
	for _, p in ipairs(offer.kind == "bundle" and offer.resolved or {}) do
		if p.kind == "pact" or p.kind == "premium" then
			return true
		end
	end
	return false
end

-- pending gifts of a character that logs in, oldest first. The id of the last gift given goes into a storage of the character,
-- saved in one transaction with the goods (as candlemarks.lua): a save or a status UPDATE that fails while the character stays
-- online gives nothing twice and refunds nothing that was kept (O1168). A failed save ends the round: a later gift must not
-- move the mark past one whose state is not known.
function Shop.deliverGifts(player)
	local rows = Chaos.select("SELECT `id`, `offer_key`, `title`, `price`, `from_account`, `from_name`, `bought` FROM `" .. T_GIFTS ..
		"` WHERE `target_player` = " .. player:getGuid() .. " AND `status` = 0 ORDER BY `id`",
		{{"id", "n"}, {"offer_key", "s"}, {"title", "s"}, {"price", "n"}, {"from_account", "n"}, {"from_name", "s"}, {"bought", "n"}})
	local MARK = Chaos.storage.shopGiftMark
	local function close(id, status)
		return db.query("UPDATE `" .. T_GIFTS .. "` SET `status` = " .. status .. ", `done` = " .. now() .. " WHERE `id` = " .. id ..
			" AND `status` = 0")
	end
	for _, r in ipairs(rows) do
		if r.id <= (tonumber(player:getStorageValue(MARK)) or -1) then
			close(r.id, 1) -- given at an earlier login, only the row was left open
		else
			local offer = byKey[r.offer_key]
			-- Seasons: a gift sent before the receiver joined a season is checked again (refunded when refused)
			local problem = not offer and "It is no longer sold." or Shop.seasonProblem(player, offer, true) or
				Shop.partsProblem(player, offer, true)
			local before = player:getStorageValue(MARK)
			local early = not problem and accountDays(offer)
			if early then -- the mark is safe first: a server that dies after the days were given does not give them again
				player:setStorageValue(MARK, r.id)
				if not Chaos.saveCharacter(player) then
					player:setStorageValue(MARK, before)
					log(string.format("gift %d for %s: character save failed; leaving gift pending", r.id, player:getName()))
					return
				end
			end
			local result = problem or Shop.deliver(player, offer)
			if result == true then
				player:setStorageValue(MARK, r.id)
				local saved = Chaos.saveCharacter(player)
				if saved then
					close(r.id, 1)
				end
				player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "%s gave you %s from the Chaos store.", r.from_name, r.title))
				afterDelivery(player)
				if not saved then
					log(string.format("gift %d for %s: character save failed; leaving gift pending", r.id, player:getName()))
					return
				end
			else
				if early then
					player:setStorageValue(MARK, before)
				end
				if close(r.id, 2) == false then -- the row is still open: no coins back yet, or they would go back twice
					log(string.format("gift %d for %s: the refund could not be written; tried again at the next login", r.id, player:getName()))
					return
				end
				-- back in the buckets the gift took (O919; a gift from before the buckets: "refund")
				local gb = tonumber(r.bought) or -1
				Shop.addCoins(r.from_account, r.price, gb >= 0 and {bought = math.min(gb, r.price), earned = r.price - math.min(gb, r.price)} or "refund")
				local why = Chaos.t(player, result):gsub("%.$", "")
				why = why:sub(1, 1):lower() .. why:sub(2)
				player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "%s sent you %s, but %s; the coins went back to them.",
					r.from_name, r.title, why))
			end
		end
	end
end

-- ------------------------------------------------------------------ buying
local function buy(player, data)
	local list = Shop.view(player)
	local c, p, o = Chaos.toInt(data.category, 1), Chaos.toInt(data.page, 1), Chaos.toInt(data.offer, 1)
	local page = c and p and pageOf(list, c, p)
	local e = page and o and page[o]
	if not e then
		sendCategories(player, list)
		return message(player, "Error", "This offer does not exist any more.")
	end
	local offer = e.offer
	local view = clientOffer(e, nil)
	-- the client echoes title and cost: a stale window must not buy something else or at another price
	if data.title ~= view.title or tonumber(data.cost) ~= e.cost then
		sendCategories(player, list)
		return message(player, "Error", "The store changed. Please choose the offer again.")
	end
	local accountId = player:getAccountId()

	-- a gift
	local giftName = type(data.gift) == "string" and data.gift ~= "" and data.gift or nil
	local target, targetPlayer
	if giftName then
		if ChaosRateLimit and not ChaosRateLimit.allow(player, "shop.giftbuy", (cfg.gifts or {}).cooldownMs or 3000) then
			return message(player, "Not possible", "Please wait a moment before the next gift.")
		end
		target = giftTarget(player, giftName)
		target.kind = giftable(offer) and offer.kind or "service"
		if target.kind == "unlock" then
			target.kind = nil -- Hideouts: an unlock that opted in with gift = true (giftable() checked it)
		end
		local problem = K.giftProblem(target)
		if not problem and giftsToday(accountId) >= ((cfg.gifts or {}).perDay or 20) then
			problem = "You sent as many gifts as you may today."
		end
		if problem then
			return message(player, "Not possible", problem)
		end
		targetPlayer = Player(target.name)
		if targetPlayer then
			problem = offerProblem(player, offer, targetPlayer)
		elseif offer.weeklyLimit then
			problem = offerProblem(player, {key = offer.key, weeklyLimit = offer.weeklyLimit, name = offer.name,
				weeklyGroup = offer.weeklyGroup, weeklyGroupName = offer.weeklyGroupName})
		end
		-- >>> Seasons: an offline receiver
		if not problem and not targetPlayer then
			problem = Shop.seasonProblem(target.guid, offer, true, target.name)
		end
		-- the Pact days of a gift: the stacking cap of the receiver's account, before any coin is taken
		if not problem and not targetPlayer then
			problem = Shop.offlinePactProblem(target.account, offer)
		end
		-- <<< Seasons
		if problem then
			return message(player, "Not possible", problem)
		end
	else
		local problem = offerProblem(player, offer, nil)
		if problem then
			return message(player, "Not possible", problem)
		end
	end

	if Shop.getCoins(accountId) < e.cost then
		return message(player, "Not enough coins", ChaosI18n.msg("You need %s Chaos Coins for %s.", e.cost, view.title))
	end
	local paid, split = spend(accountId, e.cost)
	if not paid then
		return message(player, "Error", "Could not take the coins. Try again.")
	end

	if target then
		if targetPlayer then
			local result = Shop.deliver(targetPlayer, offer)
			if result ~= true then
				Shop.addCoins(accountId, e.cost, split) -- back in the buckets the spend took (O919)
				return message(player, "Error", result)
			end
			afterDelivery(targetPlayer)
			Chaos.saveCharacter(targetPlayer)
			targetPlayer:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(targetPlayer, "%s gave you %s from the Chaos store.",
				player:getName(), view.title))
			targetPlayer:getPosition():sendMagicEffect(cfg.purchaseEffect)
		else
			-- `bought`: the bought coins the gift took, so a refused gift gives them back as bought (O919)
			if not db.query("INSERT INTO `" .. T_GIFTS .. "` (`target_player`, `offer_key`, `title`, `price`, `from_account`, `from_name`, `created`, `bought`) VALUES (" ..
				target.guid .. ", " .. db.escapeString(offer.key) .. ", " .. db.escapeString(view.title) .. ", " .. e.cost .. ", " ..
				accountId .. ", " .. db.escapeString(player:getName()) .. ", " .. now() .. ", " .. split.bought .. ")") then
				Shop.addCoins(accountId, e.cost, split)
				return message(player, "Error", "Could not queue the gift. Your coins were refunded.")
			end
		end
		logPurchase(player, offer, view.title, e.cost, e.oldCost, target.account, target.guid)
		logHistory(player, view.title .. " (gift to " .. target.name .. ")", e.cost)
		log(player:getName() .. " gave " .. offer.key .. " to " .. target.name .. " for " .. e.cost)
		return message(player, "Gift sent", ChaosI18n.msg(targetPlayer and "You gave %s to %s for %s Chaos Coins." or
			"You gave %s to %s for %s Chaos Coins. It is delivered at their next login.", view.title, target.name, e.cost))
	end

	local result = Shop.deliver(player, offer)
	if result ~= true then
		Shop.addCoins(accountId, e.cost, split) -- refund, in the buckets the spend took (O919)
		return message(player, "Error", result)
	end
	afterDelivery(player)
	Chaos.saveCharacter(player)
	logPurchase(player, offer, view.title, e.cost, e.oldCost)
	logHistory(player, view.title, e.cost)
	player:getPosition():sendMagicEffect(cfg.purchaseEffect)
	if offer.oncePerAccount then
		sendCategories(player)
	else
		-- the page again: the offer now reads "Owned" and its Buy button is off
		local fresh = pageOf(Shop.view(player), c, p)
		if fresh then
			local offers = {}
			for i, x in ipairs(fresh) do
				offers[i] = clientOffer(x, player)
			end
			send(player, "category_page", {category = c, page = p, offers = offers})
		end
	end
	message(player, "Purchase complete", ChaosI18n.msg("You bought %s for %s Chaos Coins.", view.title, e.cost))
end

local function history(player)
	local rows = Chaos.select("SELECT `title`, `cost`, `created` FROM `" .. T_HISTORY .. "` WHERE `account_id` = " ..
		player:getAccountId() .. " ORDER BY `id` DESC LIMIT 50", {{"title", "s"}, {"cost", "n"}, {"created", "n"}})
	local list = {}
	for _, r in ipairs(rows) do
		list[#list + 1] = {
			type = "item", item = ItemType(29856):getClientId(), count = 1, cost = r.cost, title = r.title,
			description = Chaos.t(player, "Bought on %s for %s Chaos Coins.", ChaosTimezone.date("%Y-%m-%d %H:%M", r.created), r.cost)
		}
	end
	send(player, "history", list, true)
end

local function gift(player, data)
	local amount = Chaos.toInt(data.amount, cfg.giftMin)
	if not amount then
		return message(player, "Error", ChaosI18n.msg("You can gift at least %s Chaos Coins.", cfg.giftMin))
	end
	local guid, name = Chaos.findPlayer(tostring(data.name or ""))
	if not guid then
		return message(player, "Error", "There is no character with that name.")
	end
	local rows = Chaos.select("SELECT `account_id` FROM `players` WHERE `id` = " .. guid, {{"account_id", "n"}})
	local target = rows[1] and rows[1].account_id
	if not target or target == player:getAccountId() then
		return message(player, "Error", "You cannot gift coins to your own account.")
	end
	-- chargebacks: a hold after the last donation, a daily cap, no banned receivers, and a ledger (shop_core.lua)
	local from, t = player:getAccountId(), os.time()
	local last = Chaos.select("SELECT MAX(`credited`) AS `t`, MAX(`id`) AS `id` FROM `" .. T_ORDERS .. "` WHERE `status` = 'credited' " ..
		"AND `account_id` = " .. from, {{"t", "n"}, {"id", "n"}})[1] or {}
	local today = Chaos.select("SELECT COALESCE(SUM(`amount`), 0) AS `n` FROM `" .. T_COIN_GIFTS .. "` WHERE `from_account` = " .. from ..
		" AND `created` >= " .. (t - 86400), {{"n", "n"}})[1]
	local bans = Chaos.select("SELECT COUNT(*) AS `n` FROM `account_bans` WHERE `account_id` = " .. target ..
		" AND (`expires_at` <= 0 OR `expires_at` > " .. t .. ")", {{"n", "n"}})[1]
	local problem = K.coinGiftProblem(cfg.coinGifts, {now = t, amount = amount, lastCredited = last.t or 0,
		giftedToday = today and today.n or 0, targetBanned = (bans and bans.n or 0) > 0}, Chaos.lang(player))
	if problem then
		return message(player, "Not possible", problem)
	end
	if not db.query("START TRANSACTION") then
		return message(player, "Error", "Could not start the gift transaction. Try again.")
	end
	local paid, split = spend(from, amount)
	if not paid then
		db.query("ROLLBACK")
		return message(player, "Not enough coins", ChaosI18n.msg("You do not have %s Chaos Coins.", amount))
	end
	-- the receiver gets the coins in the buckets they left the sender (earned first): a gift never turns earned into bought
	if not Shop.addCoins(target, amount, split) or
		not db.query("INSERT INTO `" .. T_COIN_GIFTS .. "` (`from_account`, `to_account`, `amount`, `order_id`, `created`) VALUES (" ..
			from .. ", " .. target .. ", " .. amount .. ", " .. (last.id or 0) .. ", " .. t .. ")") or
		not db.query("COMMIT") then
		db.query("ROLLBACK")
		return message(player, "Error", "Could not send the gift. No coins were taken.")
	end
	log(string.format("%s (account %d) gifted %d Chaos Coins to %s (account %d)", player:getName(), from, amount, name, target))
	logHistory(player, "Gift to " .. name, amount)
	message(player, "Gift sent", ChaosI18n.msg("You gifted %s Chaos Coins to %s.", amount, name))
end

-- ------------------------------------------------------------------ search
-- every offer of the player's view whose title, category or parent holds the words (K.search), at most SEARCH_LIMIT;
-- each with where it is (at: the category, page and row that buy, gift and preview send) and its path for the client
local SEARCH_LIMIT = 30

local function searchTitle(e)
	local o = e.offer
	local title = nameOf(o)
	if o.kind == "addons" then
		title = title .. " Addons" -- as clientOffer shows it
	end
	return title
end

function Shop.search(player, text)
	text = tostring(text or ""):sub(1, 40)
	local list = Shop.view(player)
	local offers = {}
	for _, hit in ipairs(K.search(list, text, searchTitle, SEARCH_LIMIT)) do
		local cat = list[hit.c]
		local page = math.floor((hit.i - 1) / cfg.perPage) + 1
		local view = clientOffer(cat.offers[hit.i], player)
		view.at = {category = hit.c, page = page, offer = hit.i - (page - 1) * cfg.perPage}
		view.path = cat.parent and {cat.parent, cat.name} or {cat.name}
		offers[#offers + 1] = view
	end
	return {text = text, offers = offers}
end

local ext = CreatureEvent("ChaosShopExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or type(msg.data) ~= "table" then
		return
	end
	-- the views read the account's purchases from the database (Shop.view): per action (ratelimit.lua); buy, history
	-- and gift_coins have their own limits below
	local viewAction = msg.action == "init" or msg.action == "get_page" or msg.action == "preview"
	if viewAction and ChaosRateLimit and not ChaosRateLimit.allow(player, "shop." .. msg.action, 100) then
		return
	end
	-- the store search walks every offer: its own, slower limit
	if msg.action == "search" then
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "shop.search", 300) then
			send(player, "search_results", Shop.search(player, msg.data.text))
		end
		return
	end
	if msg.action == "init" then
		sendCategories(player)
	elseif msg.action == "get_page" then
		local c, p = Chaos.toInt(msg.data.category, 1), Chaos.toInt(msg.data.page, 1)
		local page = c and p and pageOf(Shop.view(player), c, p)
		if page then
			local offers = {}
			for i, e in ipairs(page) do
				offers[i] = clientOffer(e, player)
			end
			send(player, "category_page", {category = c, page = p, offers = offers})
		end
	elseif msg.action == "buy" then
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "shop.buy", 300) then
			buy(player, msg.data)
		end
	-- >>> Cosmetics: the Preview button of a cosmetic offer (cosmetics.lua shows it to this player only)
	elseif msg.action == "preview" then
		local c, p, o = Chaos.toInt(msg.data.category, 1), Chaos.toInt(msg.data.page, 1), Chaos.toInt(msg.data.offer, 1)
		local page = c and p and pageOf(Shop.view(player), c, p)
		local e = page and o and page[o]
		if e and e.offer.kind == "unlock" and ChaosCosmetics and ChaosCosmetics.storePreview then
			ChaosCosmetics.storePreview(player, e.offer.unlock)
		end
	-- <<< Cosmetics
	elseif msg.action == "history" then
		-- database reads (ratelimit.lua)
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "shop.history", 1000) then
			history(player)
		end
	elseif msg.action == "gift_coins" then
		if not ChaosRateLimit or ChaosRateLimit.allow(player, "shop.gift", 1000) then
			gift(player, msg.data)
		end
	end
end
ext:type("extendedopcode")
ext:register()

-- ------------------------------------------------------------------ name plate frames (titles.lua frame source "store")
function Shop.frameOf(player)
	local i = player:getStorageValue(S.shopFrameActive)
	local frame = FRAMES[i]
	if frame and frameKey(i) and player:getStorageValue(frameKey(i)) > 0 then
		return frame
	end
	return nil
end

local function registerFrames()
	if ChaosTitles and ChaosTitles.registerFrame then
		ChaosTitles.registerFrame("store", Shop.frameOf)
	end
end
registerFrames()

-- switching frames: Info & Services > Services, "Plate frame" (commands_ui.lua id "plateframe": a frame name | off)
if not ChaosCommands then
	dofile("data/scripts/chaos/commands_ui_core.lua")
end
local function plateFrame(player, param)
	local want = (param or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
	local owned = {}
	for i, f in ipairs(FRAMES) do
		if frameKey(i) and player:getStorageValue(frameKey(i)) > 0 then
			owned[#owned + 1] = f
		end
	end
	if want == "off" then
		player:setStorageValue(S.shopFrameActive, 0)
	elseif FRAME_INDEX[want] and player:getStorageValue(frameKey(FRAME_INDEX[want])) > 0 then
		player:setStorageValue(S.shopFrameActive, FRAME_INDEX[want])
	else
		player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Your name plate frames: %s.",
			#owned > 0 and table.concat(owned, ", ") or Chaos.t(player, "none (Store > Name Plates)")))
		return
	end
	afterDelivery(player)
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "Name plate frame: %s.",
		want == "off" and Chaos.t(player, "your title's own") or want))
end
ChaosCommands.register("plateframe", plateFrame)
Shop.plateFrame = plateFrame

-- ------------------------------------------------------------------ paid Chaos Coin orders (shop_coins_config.lua)
local PACKS = {}
for _, pack in ipairs(coinsCfg.packs or {}) do
	PACKS[pack.key] = pack
end

local function orderCount(accountId, where)
	local rows = Chaos.select("SELECT COUNT(*) AS `n` FROM `" .. T_ORDERS .. "` WHERE `account_id` = " .. accountId ..
		" AND `status` = 'credited' AND " .. where, {{"n", "n"}})
	return rows[1] and rows[1].n or 0
end

-- O868: the first donation doubling and the Starter pack once per payer, not only per account. The donation service
-- writes the payer of every paid order as a salted hash into chaos_pay_payers (pay/Service.php recordPayer: the
-- provider's document, payer id or e-mail) before the order is credited here; this counts the credited orders of OTHER
-- accounts with the same payer hash. Without the table (creator codes not installed) or without a hash for the order it
-- counts 0, and the rule is per account as before.
local PAYERS = coinsCfg.payersTable or "chaos_pay_payers"
local hasPayers
local function payerOrderCount(orderId, accountId, where)
	if not hasPayers then -- looked up again until found: the table can be installed while the server runs
		hasPayers = #Chaos.select("SELECT `table_name` AS `t` FROM `information_schema`.`tables` WHERE `table_schema` = DATABASE() " ..
			"AND `table_name` = " .. db.escapeString(PAYERS), {{"t", "s"}}) > 0
	end
	if not hasPayers then
		return 0
	end
	local rows = Chaos.select("SELECT COUNT(DISTINCT o.`id`) AS `n` FROM `" .. T_ORDERS .. "` o JOIN `" .. PAYERS .. "` p ON p.`order_id` = o.`id` " ..
		"WHERE o.`status` = 'credited' AND o.`account_id` <> " .. accountId .. " AND p.`payer_hash` IN (SELECT `payer_hash` FROM `" ..
		PAYERS .. "` WHERE `order_id` = " .. orderId .. ") AND " .. where, {{"n", "n"}})
	return rows[1] and rows[1].n or 0
end
Shop.payerOrderCount = payerOrderCount

-- credits every paid order (one transaction each: coins and status together)
function Shop.processOrders()
	local rows = Chaos.select("SELECT `id`, `account_id`, `pack_key` FROM `" .. T_ORDERS .. "` WHERE `status` = 'paid' ORDER BY `id` LIMIT 50",
		{{"id", "n"}, {"account_id", "n"}, {"pack_key", "s"}})
	for _, r in ipairs(rows) do
		local pack = PACKS[r.pack_key]
		local reject
		if not pack then
			reject = "unknown pack"
		elseif pack.once and orderCount(r.account_id, "`pack_key` = " .. db.escapeString(pack.key)) > 0 then
			reject = "one per account, already credited"
		end
		if reject then
			db.query("UPDATE `" .. T_ORDERS .. "` SET `status` = 'rejected', `note` = " .. db.escapeString(reject) ..
				" WHERE `id` = " .. r.id .. " AND `status` = 'paid'")
			log("coin order " .. r.id .. " rejected: " .. reject)
		else
			local starters = {}
			for key, p in pairs(PACKS) do
				if p.starter then
					starters[#starters + 1] = db.escapeString(key)
				end
			end
			local notStarter = #starters > 0 and ("`pack_key` NOT IN (" .. table.concat(starters, ",") .. ")") or "1"
			local first = orderCount(r.account_id, notStarter) == 0 and payerOrderCount(r.id, r.account_id, notStarter) == 0
			local starterUsed = pack.starter and #starters > 0 and
				payerOrderCount(r.id, r.account_id, "`pack_key` IN (" .. table.concat(starters, ",") .. ")") > 0
			local credit = K.packCredit(pack, first, coinsCfg, starterUsed)
			if starterUsed then
				log("coin order " .. r.id .. ": the payer had a Starter pack on another account, base coins only")
			end
			if not db.query("START TRANSACTION") then
				log("coin order " .. r.id .. ": could not start transaction; will retry")
			else
				-- the row again, locked: the website may have marked it refunded since the SELECT above
				local still = Chaos.select("SELECT `status` FROM `" .. T_ORDERS .. "` WHERE `id` = " .. r.id .. " FOR UPDATE", {{"status", "s"}})[1]
				local creditedNow = false
				if still and still.status == "paid" then
					local okUpd = db.query("UPDATE `" .. T_ORDERS .. "` SET `status` = 'credited', `coins` = " .. credit.coins .. ", `bonus` = " .. credit.bonus ..
						", `first_bonus` = " .. credit.firstBonus .. ", `credited` = " .. now() .. " WHERE `id` = " .. r.id .. " AND `status` = 'paid'")
					local okAdd = okUpd and Shop.addCoins(r.account_id, credit.total, "bought") -- real money: pack, pack bonus and first bonus never expire (O919)
					if okAdd and db.query("COMMIT") then
						creditedNow = true
					else
						db.query("ROLLBACK")
						log("coin order " .. r.id .. ": credit transaction failed and was rolled back; will retry")
					end
				else
					db.query("COMMIT")
				end
				if creditedNow then
					log(string.format("coin order %d: %d coins to account %d (%s, bonus %d, first purchase %d)", r.id, credit.total,
						r.account_id, pack.key, credit.bonus, credit.firstBonus))
					for _, p in ipairs(Game.getPlayers()) do
						if p:getAccountId() == r.account_id then
							-- coin packs are donations (shop_payments_core.lua ChaosPayCore.thanks)
							p:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(p, "Thank you for your voluntary donation! You received %d Chaos Coins as a thank-you (%s%s).%s",
								credit.total, pack.name or pack.key, credit.firstBonus > 0 and Chaos.t(p, ", first donation bonus included") or "",
								ChaosPayCore and " " .. (select(Chaos.lang(p) == "pt-BR" and 2 or 1, ChaosPayCore.terms("credited"))) or ""))
							break
						end
					end
					if ChaosShopPay and ChaosShopPay.onCredited then
						ChaosShopPay.onCredited(r.id, r.account_id, credit, pack)
					end
				end
			end
		end
	end
end

local orders = GlobalEvent("ChaosShopCoinOrders")
function orders.onThink(interval)
	Shop.processOrders()
	return true
end
orders:interval((coinsCfg.pollSeconds or 30) * 1000)
orders:register()

local startup = GlobalEvent("ChaosShopStartup")
function startup.onStartup()
	registerFrames()
	Shop.processOrders()
	return true
end
startup:register()

local login = CreatureEvent("ChaosShopLogin")
-- the engine's ownership of every shader the character bought or got from the season pass (shop_core.lua
-- markedShaders: before server src-patch 0036 Player:addShader stored nothing); adding one twice changes nothing
function Shop.syncShaders(player)
	if not player.addShader then
		return 0
	end
	local ids = K.markedShaders(function(id) return player:getStorageValue(S.shopShaderBase + id) end)
	for _, id in ipairs(ids) do
		player:addShader(id)
	end
	return #ids
end

-- retired store unlocks (O868, shop_config.lua retiredUnlocks): a character that bought one gets its price back once.
-- The storage is set to -2 and saved BEFORE the coins go in, so a crash in between never pays twice.
function Shop.refundRetired(player)
	local paid = 0
	for _, e in ipairs(cfg.retiredUnlocks or {}) do
		local key = S[e.storage]
		local value = key and player:getStorageValue(key)
		if key and tonumber(value) == 1 then
			player:setStorageValue(key, -2)
			if not Chaos.saveCharacter(player) then
				player:setStorageValue(key, 1)
				log(string.format("retired refund %s for %s: character save failed; will retry on next login", tostring(e.offerKey), player:getName()))
			else
				local rows = Chaos.select("SELECT `price` FROM `" .. T_PURCHASES .. "` WHERE `player_id` = " .. player:getGuid() ..
					" AND `offer_key` = " .. db.escapeString(e.offerKey) .. " ORDER BY `created` DESC LIMIT 1", {{"price", "n"}})
				local amount = K.retiredRefund(e, value, rows[1] and rows[1].price)
				if amount and amount > 0 then
					Shop.addCoins(player:getAccountId(), amount, "refund") -- coins it spent long ago: bought up to its paid net (O919)
					paid = paid + amount
					player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "%s is no longer sold: %d Chaos Coins were refunded to your account.", Chaos.t(player, e.name), amount))
					print(string.format("[Chaos store] %s: %s retired, %d coins refunded to account %d", player:getName(), e.name, amount, player:getAccountId()))
				end
			end
		end
	end
	return paid
end

function login.onLogin(player)
	player:registerEvent("ChaosShopExtended")
	registerFrames()
	Shop.syncShaders(player)
	Shop.refundRetired(player)
	addEvent(function(cid)
		local p = Player(cid)
		if p then
			Shop.deliverGifts(p)
		end
	end, 2000, player:getId())
	return true
end
login:register()

-- /coins <player>, <amount>   (staff; negative amounts take coins away)
-- ------------------------------------------------------------------ staff: every store cosmetic (owner 2026-11-02)
-- /storecosmetics <character>: every cosmetic the store sells (ChaosShopCore.cosmeticOffers: the Cosmetics subcategories
-- and the cosmetic parts of bundles) given to an online character, free; what it owns already is left alone, its
-- active name plate frame is kept. Gives value: administrators only, every use in the audit log (Chaos.staffCommand).
-- Returns given, owned, failed ({name: reason}).
function Shop.grantStoreCosmetics(target)
	local given, owned, failed = 0, 0, {}
	local frame = target:getStorageValue(S.shopFrameActive)
	local receipt = delivery().newReceipt()
	for _, offer in ipairs(K.cosmeticOffers(CATS, "Cosmetics")) do
		if Shop.owns(target, offer) then
			owned = owned + 1
		else
			local ok, result = pcall(deliverOne, target, offer, receipt)
			if ok and result == true then
				given = given + 1
			else
				failed[#failed + 1] = nameOf(offer) .. ": " .. tostring(result)
			end
		end
	end
	target:setStorageValue(S.shopFrameActive, frame)
	afterDelivery(target)
	return given, owned, failed
end

local grantTalk = TalkAction("/storecosmetics")
function grantTalk.onSay(player, words, param)
	local allowed, staff = Chaos.staffCommand(player, words, param, true)
	if not allowed then
		return not staff
	end
	local name = (param or ""):match("^%s*(.-)%s*$")
	local target = name ~= "" and Player(name) or nil
	if not target then
		player:sendCancelMessage(Chaos.t(player, "Usage: /storecosmetics <character> (the character must be online)"))
		return false
	end
	local given, owned, failed = Shop.grantStoreCosmetics(target)
	log(string.format("%s gave %s every store cosmetic: %d given, %d owned, %d failed", player:getName(), target:getName(),
		given, owned, #failed))
	for _, f in ipairs(failed) do
		log("  not given: " .. f)
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "%s: %d store cosmetics given, %d owned already, %d failed.",
		target:getName(), given, owned, #failed))
	if target ~= player then
		target:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(target, "You received every cosmetic of the store."))
	end
	return false
end
grantTalk:separator(" ")
grantTalk:register()

local talk = TalkAction("/coins")
function talk.onSay(player, words, param)
	-- creates store currency: administrators only, every use in the audit log (chaos_constants.lua)
	local allowed, staff = Chaos.staffCommand(player, words, param, true)
	if not allowed then
		return not staff
	end
	local name, amount = param:match("^%s*(.-)%s*,%s*(%-?%d+)%s*$")
	local guid, realName = Chaos.findPlayer(name or "")
	amount = tonumber(amount)
	if not guid or not amount then
		player:sendCancelMessage(Chaos.t(player, "Usage: /coins <player>, <amount>"))
		return false
	end
	local rows = Chaos.select("SELECT `account_id` FROM `players` WHERE `id` = " .. guid, {{"account_id", "n"}})
	if not rows[1] then
		return false
	end
	Shop.addCoins(rows[1].account_id, amount, "earned") -- a staff grant is earned (O919); a negative amount takes earned first
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, "%s now has %d Chaos Coins.", realName, Shop.getCoins(rows[1].account_id)))
	return false
end
talk:separator(" ")
talk:register()
