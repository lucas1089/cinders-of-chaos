-- Auto Loot (server data/scripts/chaos/autoloot.lua, extended opcode 216, JSON {action, data}).
--   client -> server  open | add {name} | add {clientId, quiet} | remove {name} | remove {clientId, quiet} | clear | sync
--   server -> client  open {itemsTable, currentSlot, maxSlot} (the page shows it) | list {...} (kept only)
--
-- The list is the page "autoloot" of the Loot window (game_lootfilter, UI revamp batch 4 "Loot", audit H3): this module
-- fills it (AutoLootPanel of loot.otui) and asks the server for the list each time the page opens.
--
-- The item right-click menu of game_interface has three entries of the base client's Quick Loot (game_quickloot):
-- "Manage Loot containers", "Add to Loot List" / "Remove from Loot List". That module talks the Quick Loot packets of
-- newer protocols, which a 10.98 server does not have: its window set containers nobody used, and its list stayed in
-- the client (live test winpkg-35). hookQuickLoot() points those entries at the real systems: the Loot Bag rules
-- (game_pouches, the store pouch that collects the loot) and this server-side autoloot list.

local autoLootOpcode = 216
local PAGE = 'autoloot'

-- donor server ships this helper in its gamelib; the base client does not, so keep a local copy.
local function sendAction(opcode, action, data)
	local protocolGame = g_game.getProtocolGame()
	if protocolGame then
		protocolGame:sendExtendedOpcode(opcode, json.encode({action = action, data = data or {}}))
	end
end
local windowAutoLoot, autoLootButton
local pageHooks
local known = {} -- client ids on the server's autoloot list (the last "open" or "list")

local function lootWindow()
	return modules.game_lootfilter
end

local function pageOpen()
	local lf = lootWindow()
	return lf and lf.isLootOpen and lf.isLootOpen(PAGE) or false
end

local function remember(data)
	known = {}
	for _, row in ipairs(type(data) == "table" and type(data.itemsTable) == "table" and data.itemsTable or {}) do
		local cid = tonumber(row[1])
		if cid then
			known[cid] = true
		end
	end
end

function isOnList(clientId)
	return known[tonumber(clientId) or 0] == true
end

-- the item menu: add or remove one item by client id; the page stays closed (the server answers "list")
function addItem(clientId)
	clientId = tonumber(clientId)
	if not clientId or not g_game.isOnline() then
		return false
	end
	sendAction(autoLootOpcode, "add", {clientId = clientId, quiet = true})
	return true
end

function removeItem(clientId)
	clientId = tonumber(clientId)
	if not clientId or not g_game.isOnline() then
		return false
	end
	sendAction(autoLootOpcode, "remove", {clientId = clientId, quiet = true})
	return true
end

-- "Manage Loot containers": the Loot Bag rules (what goes into the bag); without game_pouches, this page
function manageLootContainers()
	local pouches = modules.game_pouches
	if pouches and pouches.showSettings then
		pouches.showSettings()
	else
		onOpenAutoLoot()
	end
end

local quickLootOriginal = {}

-- the base Quick Loot module's menu entry points, pointed at this module (the module env is shared, so its own calls
-- follow too). Safe to call again; terminate() puts the originals back.
function hookQuickLoot()
	local q = modules.game_quickloot
	if type(q) ~= "table" or q.chaosHooked then
		return
	end
	local replace = {
		showQuickLoot = function() manageLootContainers() end,
		inWhiteList = function(clientId) return isOnList(clientId) end,
		addToQuickLoot = function(clientId) addItem(clientId) end,
		removeItemInList = function(clientId) removeItem(clientId) end
	}
	for name, fn in pairs(replace) do
		quickLootOriginal[name] = rawget(q, name)
		q[name] = fn
	end
	q.chaosHooked = true
end

local function unhookQuickLoot()
	local q = modules.game_quickloot
	if type(q) ~= "table" or not q.chaosHooked then
		return
	end
	for name, fn in pairs(quickLootOriginal) do
		q[name] = fn
	end
	q.chaosHooked = nil
	quickLootOriginal = {}
end

local function addFromEdit()
	if not windowAutoLoot then
		return
	end
	local text = windowAutoLoot.addCard.editItemName:getText()
	text = tostring(text or ""):gsub("^%s+", ""):gsub("%s+$", "")
	if text == "" then
		return
	end
	if tonumber(text) then
		sendAction(autoLootOpcode, "add", {clientId = tonumber(text)})
	else
		sendAction(autoLootOpcode, "add", {name = text})
	end
	windowAutoLoot.addCard.editItemName:clearText()
end

local function buildPage()
	local lf = lootWindow()
	local host = lf and lf.lootPage and lf.lootPage(PAGE)
	if not host then
		g_logger.warning("[autoloot] no Loot window page (game_lootfilter missing)")
		return
	end
	local ok, ui = pcall(g_ui.createWidget, "AutoLootPanel", host)
	if not ok or not ui then
		g_logger.warning("[autoloot] page not loaded: " .. tostring(ui))
		return
	end
	windowAutoLoot = ui
	local card = windowAutoLoot.addCard
	card.add.onClick = addFromEdit
	card.editItemName.onKeyPress = function(widget, keyCode)
		if keyCode == KeyEnter or keyCode == KeyReturn then
			addFromEdit()
			return true
		end
		return false
	end
	card.clear.onClick = function()
		sendAction(autoLootOpcode, "clear")
	end
	pageHooks = {
		onShow = function()
			if autoLootButton then autoLootButton:setOn(true) end
			sendAction(autoLootOpcode, "open") -- the answer fills the list
		end,
		onHide = function()
			if autoLootButton then autoLootButton:setOn(false) end
		end
	}
	lf.registerPage(PAGE, pageHooks)
end

function init()
	g_ui.importStyle("loot")
	connect(g_game, {
		onGameStart = onGameStart,
		onGameEnd = destroy
	})

	buildPage()

	autoLootButton = modules.client_topmenu.addRightGameToggleButton("AutolootButton", tr("Autoloot"), "/images/topbuttons/loot", toggle, false, 9999)

	autoLootButton:setOn(false)

	g_keyboard.bindKeyDown("Escape", autolootWindowHide)
	ProtocolGame.registerExtendedOpcode(autoLootOpcode, autolootOpcodeParse)
	pcall(hookQuickLoot)
	if g_game.isOnline() then
		onGameStart()
	end
end

function terminate()
	disconnect(g_game, {
		onGameStart = onGameStart,
		onGameEnd = destroy
	})
	g_keyboard.unbindKeyDown("Escape", autolootWindowHide)
	ProtocolGame.unregisterExtendedOpcode(autoLootOpcode)
	pcall(unhookQuickLoot)
	local lf = lootWindow()
	if pageHooks and lf and lf.unregisterPage then lf.unregisterPage(PAGE, pageHooks) end
	pageHooks = nil
	if windowAutoLoot and not windowAutoLoot:isDestroyed() then windowAutoLoot:destroy() end
	windowAutoLoot = nil
end

function autolootOpcodeParse(protocol, code, buffer)
	local json_status, json_data = pcall(function()
		return json.decode(buffer)
	end)

	if not json_status then
		g_logger.error("[autoloot] JSON error: " .. tostring(json_data))

		return false
	end

	local action = json_data.action
	local data = json_data.data

	if action == "open" or action == "list" then
		remember(data)
	end
	if action == "open" then
		refreshAutolootWindow(data)
		local lf = lootWindow()
		if lf and lf.openLoot and not pageOpen() then
			lf.openLoot(PAGE, true) -- the answer of a request: no new request
		end
		if autoLootButton then autoLootButton:setOn(true) end
	elseif action == "list" and pageOpen() then
		refreshAutolootWindow(data)
	end
end

function refreshAutolootWindow(data)
	if not data or not windowAutoLoot then
		return
	end

	local list = windowAutoLoot.listLoot
	list:destroyChildren()
	local items = type(data.itemsTable) == "table" and data.itemsTable or {}

	for i = 1, #items do
		local row = g_ui.createWidget("RowListLoot", list)
		local name = items[i][2]

		row.rowItem:setItemId(items[i][1])
		row.rowItemName:setText(name)

		function row.rowButtonRemove.onClick()
			sendAction(autoLootOpcode, "remove", {name = name})
		end
	end

	local empty = #items == 0
	windowAutoLoot.emptyIcon:setVisible(empty)
	windowAutoLoot.emptyTitle:setVisible(empty)
	windowAutoLoot.emptyHint:setVisible(empty)
	windowAutoLoot.addCard.slots:setText(tr('Current Slots: %s/%s', data.currentSlot, data.maxSlot))
end

function autolootWindowHide()
	if not g_game.isOnline() then
		return
	end

	if pageOpen() then
		lootWindow().hide()
	end
end

function destroy()
	known = {}
end

function onGameStart()
	known = {}
	pcall(hookQuickLoot)
	sendAction(autoLootOpcode, "sync")
end

function toggle()
	if not g_game.isOnline() then
		return
	end

	if pageOpen() then
		lootWindow().hide()
	else
		onOpenAutoLoot()
	end
end

function onOpenAutoLoot()
	local lf = lootWindow()
	if lf and lf.openLoot and lf.lootPage and lf.lootPage(PAGE) and windowAutoLoot then
		lf.openLoot(PAGE) -- the page's onShow asks the server for the list
	else
		sendAction(autoLootOpcode, "open")
	end
end
