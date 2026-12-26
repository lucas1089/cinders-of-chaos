-- The Rarity Forge (O931): engine glue. Rules: rarityforge_core.lua; numbers: rarityforge_config.lua; client: the Rarity
-- page of the Crafting window (game_rarityforge, extended opcode ChaosOpcodes.rarityForge = 180). server/README.md
-- "Rarity Forge (O931)".
--
-- The gold and essence road beside the Conquest refinement: the same checks and the same step (ChaosConquest.raiseRarity),
-- plus the Divine step with its chance and the chase pity (ChaosChasePity source "divine"). The worn gear is the bench, as
-- the refinement's (no item moves).
--
-- Protocol (JSON {action, data}):
--   client -> server  open | forge {slot, c, r, g}
--   server -> client  state {rows = [{s, n, c, r, rn, to, g, fl, et, ec, eh, ch, left, cert, dv, ok, why, tk}], gold,
--                     level, minLevel, chance, n, made, divine}
--                     (s slot, n name, c client id, r rarity id, rn / to names, g gold of the step, fl 1 when the NPC floor
--                     set it, et essence tier name, ec count needed, eh count held, ch chance of success (1 for a certain
--                     step), left tries to the certain Divine one, cert 1 when this try is certain, dv 1 on the Divine
--                     step, ok 1 when it can be forged now, why the refusal, tk the Conquest refinement's token price)
--                     result {ok, text}
-- Lua 5.1 / LuaJIT and 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/rarityforge_core.lua")

local K = ChaosRarityForgeCore
local cfg = dofile("data/scripts/chaos/rarityforge_config.lua")
local OPCODE = ChaosOpcodes.rarityForge or cfg.opcode
local ST = cfg.storage
local M = cfg.messages

ChaosRarityForge = ChaosRarityForge or {}
local X = ChaosRarityForge
X.config = cfg
X.busy = X.busy or {}
X.random = X.random or function()
	return math.random()
end

local SLOTS = {CONST_SLOT_HEAD, CONST_SLOT_NECKLACE, CONST_SLOT_BACKPACK, CONST_SLOT_ARMOR, CONST_SLOT_RIGHT,
	CONST_SLOT_LEFT, CONST_SLOT_LEGS, CONST_SLOT_FEET, CONST_SLOT_RING, CONST_SLOT_BADGE}

local function layer()
	if not ChaosCraftLayerConfig then
		ChaosCraftLayerConfig = dofile("data/lib/chaos_craftlayer_config.lua")
	end
	return ChaosCraftLayerConfig
end

local function storage(player, key)
	return math.max(0, tonumber(player:getStorageValue(ST.base + ST[key])) or 0)
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end

local function result(player, ok, text, ...)
	text = Chaos.t(player, text, ...)
	send(player, "result", {ok = ok and true or false, text = text})
	player:sendTextMessage(ok and (MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR) or (MESSAGE_STATUS_SMALL or MESSAGE_INFO_DESCR),
		text)
	return ok
end

local function infoOf(item)
	local C, IM = ChaosCrafting, ChaosItemMods
	if not item or not C then
		return nil
	end
	if ChaosConquest and ChaosConquest.refineInfo then
		local info = ChaosConquest.refineInfo(item)
		if info and ChaosIdentify and ChaosIdentify.is(item) then
			info.unidentified = true -- O1176
		end
		return info
	end
	return {unidentified = ChaosIdentify and ChaosIdentify.is(item) or nil, gear = C.isGear(item), rarity = C.rarityOf(item), unique = C.isUnique(item),
		ruined = IM and IM.isRuined and IM.isRuined(item) or false,
		corrupted = IM and IM.isCorrupted and IM.isCorrupted(item) or false}
end

local function ilvlOf(item)
	local ok, v = pcall(function() return item:getCustomAttribute("chaos_ilvl") end)
	return ok and tonumber(v) or 0
end

-- what an NPC pays for the item now and after the step
local function npcGain(item, rarity)
	local P = ChaosItemPrices
	if not P then
		return 0, 0
	end
	local info = P.instanceInfo(item)
	local now = P.priceFor(item:getId(), info)
	info.rarity = ChaosRarity.idOfRank(ChaosRarity.rank(rarity) + 1)
	return now, P.priceFor(item:getId(), info)
end

local function pitySrc()
	local CP = ChaosChasePity
	if not (CP and CP.enabled and CP.enabled() and ChaosChasePityCore) then
		return nil
	end
	return ChaosChasePityCore.source(CP.config, cfg.divine.pity)
end

local function divineOf(player)
	local src = pitySrc()
	local misses = src and ChaosChasePity.misses(player, cfg.divine.pity) or 0
	return K.divine(cfg, ChaosChasePityCore, src, misses), src
end

local function count(player)
	return function(id)
		local ok, n = pcall(function() return player:getItemCount(id) end)
		return ok and tonumber(n) or 0
	end
end

local function clientId(id)
	local ok, c = pcall(function() return ItemType(id):getClientId() end)
	return ok and c or id
end

-- the price and the plan of one worn item
local function quote(player, item)
	local info = infoOf(item)
	if not info then
		return nil
	end
	local ok, why = K.check(cfg, info, player:getLevel())
	local q = {info = info, ok = ok, why = why}
	local step = K.step(cfg, info.rarity)
	if step then
		local now, nextP = npcGain(item, info.rarity)
		q.step = step
		q.gold, q.floor = K.gold(cfg, info.rarity, ilvlOf(item), now, nextP)
		q.plan, q.have = K.essencePlan(cfg, layer(), step, count(player))
		q.tier = (layer().essences.tiers[step.tier] or {}).name or "?"
		q.divineStep = K.isDivineStep(info.rarity)
		if q.divineStep then
			q.divine = divineOf(player)
		end
	end
	return q
end

function X.state(player)
	local rows = {}
	local C = ChaosCrafting
	for _, slot in ipairs(SLOTS) do
		local item = slot and player:getSlotItem(slot)
		local q = item and C and quote(player, item)
		if q and q.info.gear and not q.info.unique and ChaosRarity.rank(q.info.rarity) > 0 then
			local r = q.info.rarity
			local row = {s = slot, n = C.itemName(item), c = clientId(item:getId()), r = r, rn = C.rarityName(r)}
			if q.step then
				row.to = C.rarityName(ChaosRarity.idOfRank(ChaosRarity.rank(r) + 1))
				row.g = q.gold
				row.fl = q.floor and 1 or nil
				row.et = q.tier
				row.ec = q.step.count
				row.eh = q.have
				if q.divineStep then
					row.dv = 1
					row.ch = math.floor(q.divine.chance * 10000 + 0.5) / 10000
					row.left = q.divine.left
					row.cert = q.divine.certain and 1 or nil
				else
					row.ch = 1
				end
				local CK, CC = ChaosConquestCore, ChaosConquestConfig
				if CK and CC and CK.refinePrice then
					row.tk = CK.refinePrice(CC, r)
				end
			end
			local ok = q.ok and q.plan ~= nil and ChaosPay and ChaosPay.canPay(player, q.gold or 0)
			row.ok = ok and 1 or nil
			if not q.ok then
				row.why = Chaos.t(player, K.reasons[q.why] or q.why, cfg.minLevel)
			elseif not q.plan then
				row.why = Chaos.t(player, M.essences, Chaos.t(player, q.tier), q.step.count)
			elseif not ok then
				row.why = Chaos.t(player, M.gold, q.gold)
			end
			rows[#rows + 1] = row
		end
	end
	local src = pitySrc()
	return {rows = rows, gold = ChaosPay and ChaosPay.total(player) or 0, level = player:getLevel(), minLevel = cfg.minLevel,
		chance = cfg.divine.chance, n = src and src.n or nil, made = storage(player, "steps"), divine = storage(player, "divine")}
end

function X.send(player)
	send(player, "state", X.state(player))
end

local function take(player, plan)
	local done = {}
	for _, p in ipairs(plan) do
		local ok, removed = pcall(function() return player:removeItem(p.id, p.n) end)
		if not ok or removed == false then
			for _, d in ipairs(done) do
				player:addItem(d.id, d.n)
			end
			return false
		end
		done[#done + 1] = p
	end
	return true, done
end

local function giveBack(player, plan)
	for _, p in ipairs(plan) do
		player:addItem(p.id, p.n)
	end
end

-- shown {c, r, g}: the client id, rarity and gold of the row the player saw. The slot may hold another item by now, with another
-- price: nothing is taken for an item that was not shown (O1168)
function X.forge(player, slot, shown)
	slot = Chaos.toInt and Chaos.toInt(slot, 1, 10) or tonumber(slot)
	local item = slot and player:getSlotItem(slot)
	local q = item and quote(player, item)
	if not q then
		return result(player, false, M.noItem)
	end
	shown = type(shown) == "table" and shown or {}
	if tonumber(shown.c) ~= clientId(item:getId()) or tonumber(shown.r) ~= q.info.rarity or
		(q.gold and tonumber(shown.g) ~= q.gold) then
		result(player, false, M.changed)
		return X.send(player)
	end
	if not q.ok then
		return result(player, false, K.reasons[q.why] or q.why, cfg.minLevel)
	end
	if not q.plan then
		return result(player, false, M.essences, Chaos.t(player, q.tier), q.step.count)
	end
	if not (ChaosPay and ChaosPay.canPay(player, q.gold)) then
		return result(player, false, M.gold, q.gold)
	end
	local okTake = take(player, q.plan)
	if not okTake then
		return result(player, false, M.essences, Chaos.t(player, q.tier), q.step.count)
	end
	if not Chaos.pay(player, q.gold, true, cfg.sink) then
		giveBack(player, q.plan)
		return result(player, false, M.gold, q.gold)
	end
	player:setStorageValue(ST.base + ST.steps, storage(player, "steps") + 1)
	local C = ChaosCrafting
	local name = C.itemName(item)
	local from = q.info.rarity
	if q.divineStep then
		local d = q.divine
		local hit = d.certain or X.random() < d.chance
		if ChaosChasePity and pitySrc() then
			ChaosChasePity.record(player, cfg.divine.pity, hit, d.certain)
		end
		if not hit then
			Chaos.saveCharacter(player)
			local nd = divineOf(player)
			result(player, false, M.divineLost, name, C.rarityName(from), math.floor(nd.chance * 100 + 0.5), nd.left or 0)
			return X.send(player)
		end
		player:setStorageValue(ST.base + ST.divine, storage(player, "divine") + 1)
	end
	local rarity, added = ChaosConquest.raiseRarity(player, item, from)
	Chaos.saveCharacter(player)
	result(player, true, (q.divineStep and M.divineWon or M.up), name, C.rarityName(rarity), q.gold, q.step.count,
		Chaos.t(player, q.tier))
	if added and added ~= "" then
		player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, added)
	end
	X.send(player)
end

-- ---------------------------------------------------------------- protocol, login
local ext = CreatureEvent("ChaosRarityForgeExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m then
		return
	end
	if Chaos.limited and Chaos.limited(player, "rarityforge." .. tostring(m.action), 400) then
		return
	end
	if not cfg.enabled then
		return result(player, false, M.disabled)
	end
	local d = type(m.data) == "table" and m.data or {}
	local guid = player:getGuid()
	if X.busy[guid] then
		return result(player, false, M.busy)
	end
	X.busy[guid] = true
	local ok, err = pcall(function()
		if m.action == "open" then
			X.send(player)
		elseif m.action == "forge" then
			if not (ChaosConquest and ChaosConquest.raiseRarity) then
				return result(player, false, M.disabled)
			end
			X.forge(player, d.slot, d)
		end
	end)
	X.busy[guid] = nil
	if not ok then
		print("[ChaosRarityForge] " .. tostring(err))
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosRarityForgeLogin")
function login.onLogin(player)
	player:registerEvent("ChaosRarityForgeExtended")
	if cfg.enabled and Chaos.send then
		Chaos.send(player, OPCODE, "hello", {})
	end
	return true
end
login:type("login")
login:register()
