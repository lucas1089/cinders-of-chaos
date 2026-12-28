-- The Scroll of Identify and the store's Auto Identify (O1176, O1204; rules data/lib/chaos_identify.lua, numbers
-- chaos_identify_config.lua, items tools/install_identify.py; server/README.md "Unidentified items (O1176)").
-- The scroll: a plain use, no target: the looks have no "use with" in the client. It takes every unidentified item the
-- character carries, the best first, one scroll an item.
-- Auto Identify (owner 2026-12-28, in place of the Infinite Scroll): a storage value of the character, no item. Whatever
-- hands out or picks up an unidentified item asks I.auto, which identifies everything carried a moment later.
-- Store offer: {kind = "service", service = "identify"}. Lua 5.1 / LuaJIT compatible.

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
	local okP, purse = pcall(function() return player:getStoreInbox() end)
	out[#out + 1] = okP and purse or nil -- the Loot Bag lies there
	return out
end

local function everywhere(player)
	local out = carried(player)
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

-- ---------------------------------------------------------------- Auto Identify
function I.owned(player)
	return player:getStorageValue(CFG.storage.infinite) == 1
end

local waiting = {}
function I.sweep(playerId)
	waiting[playerId] = nil
	local player = Player(playerId)
	if player and I.owned(player) then
		local list = I.find(carried(player))
		if #list > 0 then
			I.identify(player, list, #list)
		end
	end
end

-- the player may just have got an unidentified item: identify what is carried once the running script is done with it
function I.auto(player)
	if I.owned(player) then
		local id = player:getId()
		if not waiting[id] then
			waiting[id] = true
			addEvent(I.sweep, CFG.autoDelay, id)
		end
	end
end

-- picked up by hand, out of a corpse, a chest, the depot or the ground
local moved = EventCallback
moved.onItemMoved = function(player, item)
	if item and (I.is(item) or item:isContainer()) then
		I.auto(player)
	end
end
moved:register(12) -- after item_mods.lua (11), which gives a fresh drop its rarity back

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
	if I.owned(owner) then
		I.auto(owner) -- autoloot and the pouches take it in this same kill
		return
	end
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

-- a chest or a boss reward hands `item` to the player: the same first-time help, and Auto Identify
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
function I.storeCheck(player)
	return I.owned(player) and Chaos.t(player, "You already own %s.", Chaos.t(player, "Auto Identify")) or nil
end

function I.storeGive(player)
	player:setStorageValue(CFG.storage.infinite, 1)
	say(player, "Auto Identify is on: unidentified items are identified as soon as you pick them up.")
	I.auto(player)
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

-- whoever bought the Infinite Scroll of before O1204 has Auto Identify by the same storage value: the scroll goes away
local login = CreatureEvent("ChaosIdentifyLogin")
function login.onLogin(player)
	if not I.owned(player) then
		return true
	end
	local guid, queue, i, old = player:getGuid(), everywhere(player), 1, {}
	while i <= #queue and i <= 4000 do
		local item = queue[i]
		i = i + 1
		if item:getId() == INFINITE and tonumber(item:getCustomAttribute(CFG.attr.owner)) == guid then
			old[#old + 1] = item
		elseif item:isContainer() then
			for _, inner in ipairs(item:getItems() or {}) do
				queue[#queue + 1] = inner
			end
		end
	end
	for _, item in ipairs(old) do
		item:remove()
	end
	if #old > 0 then
		say(player, "Your Infinite Scroll of Identify is now Auto Identify: unidentified items are identified as soon as you pick them up.")
	end
	I.auto(player)
	return true
end
login:type("login")
login:register()
