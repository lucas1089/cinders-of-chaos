-- The Scroll of Identify and the store's Infinite Scroll of Identify (O1176; rules data/lib/chaos_identify.lua, numbers
-- chaos_identify_config.lua, items tools/install_identify.py; server/README.md "Unidentified items (O1176)").
-- A plain use, no target: the looks have no "use with" in the client. It takes every unidentified item the character
-- carries, the best first, one scroll an item (the infinite one takes all). Store offer: {kind = "service", service = "identify"}; the
-- purchase is a storage value, so a scroll that is lost comes back at the next login. Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosIdentify then
	dofile("data/lib/chaos_crafting.lua")
end

local I = ChaosIdentify
local CFG = I.config
local SCROLL, INFINITE = CFG.items.scroll.id, CFG.items.infinite.id
local MAX_TOLD = 5 -- names in one message

local function installed(id)
	local it = ItemType(id)
	return it ~= nil and it:getId() ~= 0
end

local function say(player, text, ...)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, text, ...))
end

local function carried(player)
	local out = {}
	for slot = CONST_SLOT_FIRST or 1, CONST_SLOT_LAST or 10 do
		local item = player:getSlotItem(slot)
		if item then
			out[#out + 1] = item
		end
	end
	return out
end

local function everywhere(player)
	local out = carried(player)
	local okP, purse = pcall(function() return player:getStoreInbox() end)
	out[#out + 1] = okP and purse or nil
	out[#out + 1] = player:getInbox()
	local okT, towns = pcall(Game.getTowns)
	for _, town in ipairs(okT and towns or {}) do
		local ok, chest = pcall(function() return player:getDepotChest(town:getId(), false) end)
		out[#out + 1] = ok and chest or nil
	end
	return out
end

-- identify up to `max` of the items; returns how many
function I.identify(player, items, max)
	local names, n = {}, 0
	for _, item in ipairs(items) do
		if n >= max then
			break
		end
		local ok, done = pcall(I.reveal, item)
		if ok and done then
			n = n + 1
			if #names < MAX_TOLD then
				local r = ChaosCrafting.isUnique(item) and ChaosRarity.UNIQUE or ChaosCrafting.rarityOf(item)
				names[#names + 1] = string.format("[%s] %s", ChaosRarity.name(r) or r, ChaosCrafting.itemName(item))
			end
		elseif not ok then
			print("[Chaos identify] " .. tostring(done))
		end
	end
	if n > 0 then
		if n > #names then
			names[#names + 1] = "+" .. (n - #names)
		end
		say(player, "Identified: %s.", table.concat(names, ", "))
		player:getPosition():sendMagicEffect(CONST_ME_MAGIC_BLUE)
		if ChaosItemMods.refresh then
			ChaosItemMods.refresh(player) -- a worn item woke up
		end
	end
	return n
end

local use = Action()
function use.onUse(player, item)
	local infinite = item:getId() == INFINITE
	if infinite and tonumber(item:getCustomAttribute(CFG.attr.owner)) ~= player:getGuid() then
		say(player, "This scroll belongs to another character.")
		return true
	end
	local list = I.find(carried(player))
	if #list == 0 then
		say(player, "You carry nothing to identify.")
		return true
	end
	local n = I.identify(player, list, infinite and #list or item:getCount())
	if n > 0 and not infinite then
		item:remove(n)
	end
	return true
end
for _, id in ipairs({SCROLL, INFINITE}) do
	if installed(id) then
		use:id(id)
	end
end
if installed(SCROLL) or installed(INFINITE) then
	use:register()
end

-- ---------------------------------------------------------------- the first one
local TITLE = "Unidentified item"
local HOW = "This item came unidentified: its modifiers are rolled when you identify it. Right-click a Scroll of Identify in your backpack and choose Use: it identifies the items you carry, the best first, one scroll each."
local WHERE = "Veyra the Apothecary sells it in the city for %d gold."
local function price()
	for _, b in ipairs(dofile("data/scripts/chaos/apothecary_config.lua").basics) do
		if b.id == SCROLL then
			return b.price
		end
	end
end

-- loot.lua: a drop of this owner came unidentified
function I.dropped(owner)
	if owner:getStorageValue(CFG.storage.first) == 1 then
		return
	end
	owner:setStorageValue(CFG.storage.first, 1)
	local given = installed(SCROLL) and owner:addItem(SCROLL, CFG.firstScrolls)
	local text = Chaos.t(owner, HOW) .. "\n\n" .. (given and Chaos.t(owner, "You got %d scrolls.", CFG.firstScrolls) .. " " or "")
		.. Chaos.t(owner, WHERE, price())
	owner:sendTextMessage(MESSAGE_EVENT_ADVANCE, (text:gsub("%s+", " "))) -- it stays in the chat
	if ModalWindow then
		local w = ModalWindow(CFG.modalId, Chaos.t(owner, TITLE), text)
		w:addButton(1, Chaos.t(owner, "Ok"))
		w:setDefaultEnterButton(1)
		w:setDefaultEscapeButton(1)
		w:sendToPlayer(owner)
	end
end

-- a chest or a boss reward hands `item` to the player: the same first-time help
function I.given(player, item)
	local ok, err = pcall(function()
		if I.is(item) then
			I.dropped(player)
		end
	end)
	if not ok then
		print("[Chaos identify] " .. tostring(err))
	end
end

-- ---------------------------------------------------------------- the store
function I.owned(player)
	return player:getStorageValue(CFG.storage.infinite) == 1
end

local function create(player)
	local item = Game.createItem(INFINITE, 1)
	if item then
		item:setCustomAttribute(CFG.attr.owner, player:getGuid())
		item:setCustomAttribute(CFG.attr.storebound, 1)
		item:setCustomAttribute(CFG.attr.lock, CFG.bindLock)
	end
	return item
end

local function place(player)
	local item = create(player)
	local D = ChaosStoreDelivery or dofile("data/scripts/chaos/store_delivery.lua")
	local where = item and D.place(player, item)
	if item and not where then
		pcall(function() item:remove() end)
	end
	return where
end

function I.storeCheck(player)
	if not installed(INFINITE) then
		return Chaos.t(player, "This offer cannot be bought.")
	end
	return I.owned(player) and Chaos.t(player, "You already own %s.", Chaos.t(player, "Infinite Scroll of Identify")) or nil
end

function I.storeGive(player)
	local where = place(player)
	if not where then
		return "Your backpack and inbox are full. Your coins were refunded."
	end
	player:setStorageValue(CFG.storage.infinite, 1)
	say(player, "The Infinite Scroll of Identify is in your %s. Use it to identify everything you carry.",
		Chaos.t(player, where == "inbox" and "depot inbox" or where))
	return true
end

function I.registerService()
	local S = ChaosShopServices
	if S and S.services then
		S.services.identify = {check = function(player) return I.storeCheck(player) end,
			apply = function(player) return I.storeGive(player) end}
	end
end
I.registerService()

local startup = GlobalEvent("ChaosIdentifyStartup")
function startup.onStartup()
	I.registerService()
	return true
end
startup:register()

local login = CreatureEvent("ChaosIdentifyLogin")
function login.onLogin(player)
	if not (I.owned(player) and installed(INFINITE)) then
		return true
	end
	local guid, queue, i = player:getGuid(), everywhere(player), 1
	while i <= #queue and i <= 4000 do
		local item = queue[i]
		i = i + 1
		if item:getId() == INFINITE and tonumber(item:getCustomAttribute(CFG.attr.owner)) == guid then
			return true
		end
		if item:isContainer() then
			for _, inner in ipairs(item:getItems() or {}) do
				queue[#queue + 1] = inner
			end
		end
	end
	place(player) -- lost with a corpse or a full bag: it comes back
	return true
end
login:type("login")
login:register()
