-- Caravans (O1353): the cargo of a character, used by both Lua states (the NPC scripts and the game scripts). The cargo is no
-- item: it is a row of storages (caravan_config.lua storage), saved with the character. server/README.md "Caravans (O1353)".
--   ChaosCaravan.cargo(player)        the cargo on the road, or nil
--   ChaosCaravan.block(player)        the refusal of every fast way, in the player's language, or nil (Chaos.cargoBlock)
--   ChaosCaravan.talk(player, text)   the broker's answer: a list of sentences, or nil when it is not about a cargo
--   ChaosCaravan.finish(player)       the cargo is gone, without a word
-- Lua 5.1 / LuaJIT and 5.3.
if not ChaosI18n or not ChaosI18n.npcText then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosCaravanCore or not ChaosCaravanCore.offers then
	dofile("data/scripts/chaos/caravan_core.lua")
end

ChaosCaravan = ChaosCaravan or {}
local X = ChaosCaravan
local K = ChaosCaravanCore
X.config = dofile("data/scripts/chaos/caravan_config.lua")
local cfg = X.config
local ST, M = cfg.storage, cfg.messages

local function get(player, field)
	return math.max(0, tonumber(player:getStorageValue(ST.base + ST[field])) or 0)
end
local function put(player, field, value)
	player:setStorageValue(ST.base + ST[field], value)
end
X.get, X.put = get, put

function X.text(player, key, ...)
	return ChaosI18n.npcText(player, key, ...)
end
local function t(player, key, ...)
	return X.text(player, M[key], ...)
end

-- the campaign of this map: the game scripts have it loaded, an NPC script reads the same file
function X.index()
	if ChaosCampaign and ChaosCampaign.idx then
		return ChaosCampaign.idx
	end
	if X.idx == nil then
		local ok, idx = pcall(function()
			local cc = dofile("data/scripts/chaos/campaign_config.lua")
			if not ChaosCampaignCore or not ChaosCampaignCore.index then
				dofile("data/scripts/chaos/campaign_core.lua")
			end
			local data = cc.enabled and dofile(cc.dataFile)
			if data and ChaosCampaignCore.forMap(data, configManager.getString(configKeys.MAP_NAME)) then
				return (ChaosCampaignCore.index(data, cc))
			end
		end)
		X.idx = ok and idx or false
	end
	return X.idx or nil
end

function X.cargo(player)
	local dest = get(player, "dest")
	if dest == 0 then
		return nil
	end
	return {dest = dest, from = get(player, "from"), size = cfg.sizes[get(player, "size")] or cfg.sizes[1], pay = get(player, "pay"),
		takenAt = get(player, "takenAt"), secs = get(player, "secs"), seen = get(player, "seen"),
		at = {x = get(player, "x"), y = get(player, "y"), z = get(player, "z")}}
end

-- the players type no commands, so the refusal itself is the way out: asked for again after a pause, the cargo stays behind
X.asked = X.asked or {} -- guid -> os.time of the last refusal
function X.block(player)
	if get(player, "dest") == 0 then
		return nil
	end
	local guid, now = player:getGuid(), os.time()
	local since = now - (X.asked[guid] or 0)
	if since >= cfg.again[1] and since <= cfg.again[2] then
		X.asked[guid] = nil
		X.finish(player)
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE, t(player, "dropped"))
		return nil
	end
	X.asked[guid] = now
	return t(player, "block")
end

function X.mark(player, now)
	local p = player:getPosition()
	put(player, "x", p.x)
	put(player, "y", p.y)
	put(player, "z", p.z)
	put(player, "seen", now)
end

function X.finish(player)
	put(player, "dest", 0)
end

function X.cityName(idx, city)
	return idx and idx.cities[city] and idx.cities[city].name or "?"
end

local function today(player)
	local day = X.dayKey()
	if get(player, "day") ~= day then
		put(player, "day", day)
		put(player, "paid", 0)
		put(player, "taken", 0)
	end
	return day
end

-- the game day (Brasilia time), as Chaos.dayKey
function X.dayKey()
	if Chaos and Chaos.dayKey then
		return Chaos.dayKey()
	end
	if not ChaosTimezone then
		pcall(dofile, "data/scripts/chaos/timezone_core.lua")
	end
	return tonumber((ChaosTimezone and ChaosTimezone.date or os.date)("%Y%m%d", os.time()))
end

local function gold(player, n)
	return ChaosI18n.npcNum(player, n)
end

local function hunting()
	X.hunting = X.hunting or dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
	return X.hunting
end

function X.list(player, idx, city)
	local out = {t(player, "offers")}
	for i, o in ipairs(K.offers(cfg, idx, city, today(player))) do
		out[#out + 1] = t(player, "offer", i, t(player, cfg.sizes[o.size].key), X.cityName(idx, o.to),
			gold(player, K.pay(cfg, hunting(), o, player:getLevel())), o.level)
	end
	return #out > 1 and out or {t(player, "closed")}
end

local function take(player, idx, city, number)
	local offer = K.offers(cfg, idx, city, today(player))[number]
	if not offer then
		return {t(player, "number")}
	end
	local cc = dofile("data/scripts/chaos/campaign_config.lua").storage
	local function campaign(field)
		return math.max(0, tonumber(player:getStorageValue(cc.base + cc[field])) or 0)
	end
	local road = K.road(idx, city, offer.to)
	local why, value = K.refusal(cfg, offer, road.acts, {level = player:getLevel(), paid = get(player, "paid"),
		taken = get(player, "taken"), open = function(act)
			return ChaosCampaignCore.actOpen(idx, act.id, campaign("acts"), campaign("finished") >= 1)
		end})
	if why == "sealed" then
		return {t(player, why, X.cityName(idx, offer.to), value)}
	elseif why then
		return {t(player, why, value)}
	end
	local now = os.time()
	local size = cfg.sizes[offer.size]
	local pay = K.pay(cfg, hunting(), offer, player:getLevel())
	put(player, "from", city)
	put(player, "size", offer.size)
	put(player, "pay", pay)
	put(player, "takenAt", now)
	put(player, "secs", offer.secs)
	put(player, "ambushes", cfg.ambush.most)
	put(player, "leg", 1)
	put(player, "taken", get(player, "taken") + 1)
	X.mark(player, now)
	put(player, "dest", offer.to) -- last: with it the cargo is on the road
	return {t(player, "taken", t(player, size.key), X.cityName(idx, offer.to), gold(player, pay), math.floor(cfg.graceSec / 60))}
end

local function deliver(player, cargo)
	local now = os.time()
	-- the same look as the watch of caravan.lua: a jump of this very second is seen here
	if K.jumped(cfg, cargo.at, player:getPosition(), now - cargo.seen) then
		X.finish(player)
		return {t(player, "moved")}
	end
	X.finish(player)
	if K.early(cfg, cargo.secs, now - cargo.takenAt) then
		return {t(player, "early")}
	end
	today(player)
	put(player, "paid", get(player, "paid") + 1)
	player:setBankBalance(player:getBankBalance() + cargo.pay)
	-- this Lua state has no telemetry and no factions: caravan.lua takes both from here
	put(player, "gold", get(player, "gold") + cargo.pay)
	put(player, "rep", get(player, "rep") + 1)
	return {t(player, "paid", gold(player, cargo.pay))}
end

-- the words of the topic; a number or "drop" only while the character talks about it (`open`)
function X.talk(player, text, open)
	local about = text:find("cargo", 1, true) or text:find("caravan", 1, true) or text:find("carga", 1, true)
	local number = tonumber(text:match("%d+"))
	local drop = text:find("drop", 1, true) or text:find("largar", 1, true)
	if not about and not (open and (number or drop)) then
		return nil
	end
	local idx = cfg.enabled and X.index() or nil
	local city = idx and K.cityAt(cfg, idx, player:getPosition())
	if not city then
		return {t(player, "closed")}
	end
	local cargo = X.cargo(player)
	if drop then
		if cargo then
			X.finish(player)
		end
		return {t(player, cargo and "dropped" or "none")}
	elseif cargo and cargo.dest == city then
		return deliver(player, cargo)
	elseif cargo then
		return {t(player, "have", t(player, cargo.size.key), X.cityName(idx, cargo.dest))}
	elseif number then
		return take(player, idx, city, number)
	end
	return X.list(player, idx, city)
end

return X
