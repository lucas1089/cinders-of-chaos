Stash = {}
local V = StashView -- stashview.lua: texts and rules (tested by stashview_test.lua)
local F = StashFind -- stashfind.lua: Find my item (O412; tested by stashfind_test.lua)
local CODE = 57
local Filter = "AllItems"
local DepotId = 3502
-- a ChaosKit token (client_chaos_theme kit_tokens.lua), the hex when the theme is not loaded
local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

Stash.Data = {}
Stash.Opcode = 110 -- must match ChaosOpcodes.stash on the server
Stash.CategoryData = nil
Stash.BlockList = {}
-- stash tabs (server stash.lua "tabs"): Stash.Tabs = {tabs = [{id, name, used, size, locked, affinity, icon, old, source}],
-- limit, pact, tabSize, canWithdraw, withdrawWhy}; Stash.SelectedTab 0 = every tab. Deposits work anywhere; withdrawals
-- only in a protection zone (or a hideout): the items are greyed out elsewhere and the server refuses too.
Stash.Tabs = nil
Stash.SelectedTab = 0

Stash.Init = function()
	ProtocolGame.registerExtendedOpcode(Stash.Opcode, Stash.OnExtended)

	connect(g_game, {
		onGameStart = Stash.OnStart,
		onGameEnd = Stash.OnEnd
	})

	connect(LocalPlayer, {
		onPositionChange = Stash.OnWalkClose,
		onWalk = Stash.OnWalkClose,
		onStatesChange = Stash.OnStatesChange
	})
	-- a depot locker window is closed the moment it opens, before it is drawn (O316: it flashed beside the stash)
	connect(Container, { onOpen = Stash.OnContainerOpen })

	-- the extra-menu button only exists in the client this module came from; the Chaos top bar has a stash icon
	if modules.game_extramenu and modules.game_extramenu.Menu then
		StashButton = modules.game_extramenu.Menu.AddButton("Stash",  function() modules.game_stash.vipToggle() end, "stash", nil)
	end
	Stash.Progress = g_ui.displayUI("stash_progress")
	Stash.Progress:hide()

	if Keybind then
		Keybind.new("Windows", tr("Toggle Stash"), "", "")
		Keybind.bind("Windows", tr("Toggle Stash"), {
			{
			  type = KEY_DOWN,
			  callback = Stash.Toggle,
			}
		})
	end

	Stash.HookDragHint()
	-- Find my item: Ctrl+Shift+F (Ctrl+F is the base client's Toggle Fullscreen); it types no text, so it works while
	-- the chat line has the keyboard
	Stash.FindKey = function()
		if g_game.isOnline() then toggleFind() end
		return true
	end
	g_keyboard.bindKeyDown(F.HOTKEY, Stash.FindKey)
end

-- Monkey-patches UIItem.onDragEnter/onDragLeave to flash the stash drop hint.
-- The original handlers are captured once and restored on Terminate so that
-- module reloads don't leak wrappers on top of wrappers.
Stash.HookDragHint = function()
	if Stash._dragHookInstalled then
		return
	end
	Stash._dragHookInstalled = true
	Stash._origDragEnter = UIItem.onDragEnter
	Stash._origDragLeave = UIItem.onDragLeave

	function UIItem:onDragEnter(mousePos)
		local result = Stash._origDragEnter(self, mousePos)
		if result and Stash.UI and Stash.UI:isVisible() and Stash.UI.DropHint then
			Stash.UI.DropHint:setVisible(true)
		end
		return result
	end

	function UIItem:onDragLeave(droppedWidget, mousePos)
		if Stash.UI and Stash.UI.DropHint then
			Stash.UI.DropHint:setVisible(false)
		end
		return Stash._origDragLeave(self, droppedWidget, mousePos)
	end
end

Stash.UnhookDragHint = function()
	if not Stash._dragHookInstalled then
		return
	end
	UIItem.onDragEnter = Stash._origDragEnter
	UIItem.onDragLeave = Stash._origDragLeave
	Stash._origDragEnter = nil
	Stash._origDragLeave = nil
	Stash._dragHookInstalled = false
end

Stash.Terminate = function()
	ProtocolGame.unregisterExtendedOpcode(Stash.Opcode)
	if Stash.UI then
		Stash.UI:destroy()
		Stash.UI = nil
	end

	if Stash.Progress then
		Stash.Progress:destroy()
		Stash.Progress = nil
	end

	if Keybind then
		Keybind.delete("Windows", tr("Toggle Stash"))
	end

	disconnect(g_game, {
		onGameStart = Stash.OnStart,
		onGameEnd = Stash.OnEnd
	})
	disconnect(Container, { onOpen = Stash.OnContainerOpen })
	-- Was passing the global `destroy` (nil) here, so the hooks were never
	-- actually disconnected. Use the same reference we connected with.
	disconnect(LocalPlayer, {
		onPositionChange = Stash.OnWalkClose,
		onWalk = Stash.OnWalkClose,
		onStatesChange = Stash.OnStatesChange
	})

	Stash.UnhookDragHint()
	if Stash.FindKey then
		pcall(g_keyboard.unbindKeyDown, F.HOTKEY, Stash.FindKey)
		Stash.FindKey = nil
	end
	Stash.DestroyFind()
end

-- game_howitworks: the ? button and the first-open card. This module is a load-later module of the base's game_interface,
-- which loads before game_howitworks (priority 900), so the attach of the start finds no module: it is tried again when the
-- window shows (V34: the Supply Stash had neither)
Stash.AttachHow = function()
	if Stash.UI and not Stash.UI.howKey then
		pcall(function() modules.game_howitworks.attach(Stash.UI, 'stash') end)
	end
end

Stash.CreateUI = function()
	Stash.UI = g_ui.displayUI('stash')
	Stash.AttachHow()
	Stash.UI.Overlay:setVisible(false)
	Stash.UI:hide()

	Stash.UIConfirm = g_ui.loadUI('stash_confirm', Stash.UI)
	Stash.UIConfirm:hide()
	-- the kit slider draws no number: the label beside it shows the amount
	local qty, qtyLabel = Stash.UIConfirm.quantityScroll, Stash.UIConfirm.quantityValue
	if qty and qtyLabel then
		qty.onValueChange = function(_, value) qtyLabel:setText(tostring(value)) end
	end
	Stash.UI.onEscape = Stash.Toggle
	Stash.UI.onDrop = Stash.OnDrop
	if Stash.FillTabs then
		Stash.FillTabs()
	end
	Stash.UI.SupplyList.onDrop = Stash.OnDrop
	Stash.Define()
end

Stash.OnDrop = function(self, widget, mousePos, forced)
	local item = widget and widget.currentDragThing
	if not item or not item.isItem or not item:isItem() then
	return false
	end
	if not item:isPickupable() then
	return false
	end
	-- deposit in town only, unless the remote deposit unlock is on (the server checks again)
	if not Stash.CanDeposit() then
		Stash.ShowLocked()
		return StashView.DROP_HANDLED
	end
	-- any item (a weapon, a rift key, a stack): the server stores it whole and says when it cannot
	Stash.StashItem(item, 1)
	-- handled: the base client stops offering this drop to the widgets below (the window under the list), which
	-- otherwise sent a second deposit of the same slot (StashView.DROP_HANDLED)
	return StashView.DROP_HANDLED
end


Stash.Communicate = function(Data)
	local protocolGame = g_game.getProtocolGame()
	if protocolGame then
		protocolGame:sendExtendedOpcode(Stash.Opcode, Data)
		return true
	end
end

Stash.OnStart = function()
	Stash.CreateUI()

	scheduleEvent(function()
		Stash.Communicate(json.encode({action = "Stash", data = {
			make = "SendCategories",
			sendBlocks = true
		}}))
	end, 100)
end

Stash.OnEnd = function()
	Stash.Destroy()
	Stash.DestroyFind()

	Stash.BlockList = nil
	Stash.BlockList = {}

	if Stash.Progress and Stash.Progress:isVisible() then
		Stash.Progress:hide()
	end
end


Stash.Destroy = function()
	Stash.opening = false
	Stash.openToken = (Stash.openToken or 0) + 1
	if Stash.UI then
		Stash.UI:destroy()
		Stash.UI = nil
	end
end

-- Fecha o stash ao andar, EXCETO se o jogador tem acesso remoto (supply stash
-- remote access): nesse caso a janela fica aberta enquanto anda. A flag
-- Stash.remoteAccess vem do server no Toggle (getStorageValue VipStashStorage).
Stash.OnWalkClose = function()
	if Stash.remoteAccess then return end
	Stash.Destroy()
end


Stash.Toggle = function()
	if not Stash.UI then
		Stash.CreateUI()
	end
	if Stash.opening then
		return false -- already asked: the window shows once the list is drawn (Stash.Reveal)
	end
	if Stash.UI:isVisible() then
		Stash.UI:hide()
		Stash.UIConfirm:hide()
		Stash.UI.Overlay:setVisible(false)
		Stash.UI.SupplyList:destroyChildren()
	else
		if Stash.Progress and Stash.Progress:isVisible() then
			return false
		end
		Stash.UI.SupplyList:destroyChildren()
		-- not shown yet (O316): an empty window that fills a moment later flashed. Stash.Reveal shows it, filled.
		Stash.opening = true
		local token = (Stash.openToken or 0) + 1
		Stash.openToken = token
		scheduleEvent(function()
			if Stash.openToken == token and V.revealReady(false, V.REVEAL_MS) then Stash.Reveal() end
		end, V.REVEAL_MS)
		-- sem :focus() ao abrir: nao rouba o teclado do jogo (Escape via game_windowfocus)
		-- walk-through: andar (WASD/setas) enquanto deposita/saca na janela
		if modules.game_windowfocus and modules.game_windowfocus.enableWalkThrough then
			modules.game_windowfocus.enableWalkThrough(Stash.UI)
		end
		Stash.Data = nil
		Stash.UI.Search:clearText()
		Stash.Data = {}
		Stash.FillCategories()
		Stash.UI.Filter:setCurrentIndex(1, true)
		Stash.Communicate(json.encode({action = "Stash", data = {
			make = "SendItems", 
		}}))
	end
end

-- shows the window opened by Stash.Toggle, once (called when the last item packet was drawn, or by the timer)
Stash.Reveal = function()
	if not Stash.opening then return end
	Stash.opening = false
	if Stash.UI then
		Stash.UI:show()
		Stash.AttachHow()
		Stash.QueueEmpty()
	end
	local after = Stash.AfterOpen -- Find my item: the Inbox button flashed once the window is there
	Stash.AfterOpen = nil
	if after then pcall(after) end
end

-- a depot locker opened by the engine: closed at once (again one cycle later, in case the container window was made
-- after this handler ran); the stash window replaces it
Stash.OnContainerOpen = function(container)
	local top = container and container.getContainerItem and container:getContainerItem()
	if not (top and V.isLocker(Stash.LockerIds, top:getId())) then
		return
	end
	g_game.close(container)
	scheduleEvent(function()
		if container and not container:isClosed() then g_game.close(container) end
	end, 0)
end

Stash.DataManager = function(protocol, opcode, buffer)
	if buffer.make == "addItems" then
		-- Batched stream: each packet carries a chunk of items plus isFirst/isLast
		-- flags. We accumulate into Stash.Data and only render once the last
		-- chunk arrives, so the list is sorted and drawn in one shot.
		if buffer.isFirst then
			Stash.Data = {}
		end
		if buffer.items then
			for i = 1, #buffer.items do
				-- Re-wrap into the legacy {itemData = ...} shape so sort/filter
				-- code below doesn't have to change.
				table.insert(Stash.Data, {itemData = buffer.items[i]})
			end
		end
		if buffer.isLast then
			table.sort(Stash.Data, function(a, b) return a.itemData.count > b.itemData.count end)
			-- UI may have been destroyed between request and response (walk,
			-- logout, etc). Bail silently — next Toggle re-fetches anyway.
			if not (Stash.UI and Stash.UI.SupplyList) then
				return
			end
			-- Wipe previous widgets here (not in StashItem/Toggle) so the
			-- old list stays visible until the refreshed one is ready to draw.
			Stash.UI.SupplyList:destroyChildren()
			-- Re-apply the active text filter so the player's search isn't
			-- silently bypassed by the refresh.
			local search = Stash.UI.Search and Stash.UI.Search:getText() or ""
			if search ~= "" and Stash.CreateItem then
				for i = 1, #Stash.Data do
					if V.matches(Stash.Data[i].itemData.name, search) then
						Stash.CreateItem(Stash.Data[i].itemData)
					end
				end
			elseif Stash.CreateList then
				Stash.CreateList(Stash.Data)
			end
			if Stash.opening and V.revealReady(true, 0) then
				Stash.Reveal()
			end
			Stash.ApplyHighlight()
		end
	elseif buffer.make == "tabs" then
		Stash.Tabs = buffer
		Stash.FillTabs()
		Stash.UpdateAccess()
	elseif buffer.make == "access" then
		if Stash.Tabs then
			if buffer.canWithdraw ~= nil then
				Stash.Tabs.canWithdraw = buffer.canWithdraw == true
				Stash.Tabs.withdrawWhy = nil
			end
			if buffer.canDeposit ~= nil then
				Stash.Tabs.canDeposit = buffer.canDeposit == true
				Stash.Tabs.depositWhy = nil
				Stash.Tabs.remote = nil
			end
		end
		Stash.UpdateAccess()
	elseif buffer.make == "StowReport" then
		displayInfoBox(tr('Stow Everything'), V.reportText(buffer))
	elseif buffer.make == "Toggle" then
		Stash.remoteAccess = (buffer.remote == true)
		if buffer.closeLockers then
			Stash.LockerIds = V.lockerSet(buffer.closeLockers)
		end
		-- open = true: the stash keeper NPC or a depot locker asks for the window (it stays open when it already is)
		if not (buffer.open == true and Stash.UI and (Stash.UI:isVisible() or Stash.opening)) then
			Stash.Toggle()
		end
		-- a depot locker (the depot is retired, O316): the locker window the engine opened is closed again
		Stash.CloseLockers(buffer.closeLockers)
	elseif buffer.make == "addCategorys" then
		Stash.CategoryData = buffer
		Stash.remoteAccess = (buffer.remote == true)
		if buffer.lockers then
			Stash.LockerIds = V.lockerSet(buffer.lockers) -- the depot lockers whose window is closed on opening
		end
		Stash.FillCategories()
	elseif buffer.make == "StashAll" then
		Stash.StashAll(buffer)
	elseif buffer.make == "addBlockItem" then
		Stash.BlockListUpdate(buffer)
	elseif buffer.make == "found" then
		Stash.OnFound(buffer)
	elseif buffer.make == "forceBlockList" then
		-- Full block-list snapshot (sent once on category load).
		Stash.BlockList = {}
		if buffer.items then
			for i = 1, #buffer.items do
				table.insert(Stash.BlockList, buffer.items[i])
			end
		end
	end
end

-- Replaces the donor client's client_manager: decode the JSON payload and dispatch.
Stash.OnExtended = function(protocol, opcode, buffer)
	local ok, data = pcall(json.decode, buffer)
	if ok and type(data) == "table" and type(data.data) == "table" then
		Stash.DataManager(protocol, opcode, data.data)
	end
end

Stash.Define = function()

	Stash.UI.CloseButton.onClick = function()
		Stash.Toggle()
	end
	
	Stash.UIConfirm.OkButton.onClick = function()
		Stash.UIConfirm:hide()
		Stash.UI.Overlay:setVisible(false)
		Stash.UI.SupplyList:destroyChildren()
		Stash.Data = nil
		Stash.UI.Search:clearText()
		Stash.Data = {}
		Stash.UI.Filter:setCurrentIndex(1, true)
		Stash.Communicate(json.encode({action = "Stash", data = {
			make = "Redeem",
			item = Stash.UIConfirm.SupplyIcon.serverId,
			id = Stash.UIConfirm.SupplyIcon.uniqueId,
			row = Stash.UIConfirm.SupplyIcon.row,
			count = Stash.UIConfirm.quantityScroll:getValue()
		}}))
	end	
	
	Stash.UIConfirm.CancelButton.onClick = function()
		Stash.UIConfirm:hide()
		Stash.UI.Overlay:setVisible(false)	
	end	
	
	Stash.UI.Search.onTextChange = function(self, text, oldText)
		if Stash.Data then
			Stash.UI.SupplyList:destroyChildren()
			for i = 1,#Stash.Data do
				if V.matches(Stash.Data[i].itemData.name, text) then
				Stash.CreateItem(Stash.Data[i].itemData)
				end
			end
		end
		Stash.QueueEmpty()
	end

	Stash.UI.Filter:addOption(tr('Amount'), 1)
	Stash.UI.Filter:addOption(tr('Name'), 2)

	Stash.FillCategories = function()
		if not Stash.UI then
		return false
		end
		if Stash.CategoryData then
			Stash.UI.Filter:clearOptions()
			Stash.UI.Filter:addOption(tr('Amount'), 1)
			Stash.UI.Filter:addOption(tr('Name'), 2)
			for i = 1,#Stash.CategoryData.list do
				Stash.UI.Filter:addOption(Stash.CategoryData.list[i].name, Stash.CategoryData.list[i].value)
			end
		else
			Stash.UI.Filter:clearOptions()
			Stash.UI.Filter:addOption(tr('Amount'), 1)
			Stash.UI.Filter:addOption(tr('Name'), 2)
		end
	end

	Stash.UI.Filter.onOptionChange = function(self, option, value)
		if Stash.Data then
			Stash.UI.SupplyList:destroyChildren()
			if value == 1 then
				table.sort(Stash.Data, function(a, b) return a.itemData.count > b.itemData.count end)
			elseif value == 2 then
				table.sort(Stash.Data, function(a, b) return a.itemData.name:lower() < b.itemData.name:lower() end)
			else
				local NewList = {}
				for i = 1,#Stash.Data do
					if Stash.Data[i].itemData.typee ==  value then
						table.insert(NewList, Stash.Data[i])
					end
				end

				Stash.CreateList(NewList)
				return true
			end

			Stash.CreateList(Stash.Data)
		end
	end

	Stash.CreateList = function(Data)
		for i = 1,#Data do
			Stash.CreateItem(Data[i].itemData)
		end
	end

	Stash.CreateItem = function(Data)
		if Stash.SelectedTab ~= 0 and Data.tab ~= Stash.SelectedTab then
			return
		end
		local itemWidget = g_ui.createWidget('SupplyItem', Stash.UI.SupplyList)
		itemWidget:setItemId(Data.sprite)
		itemWidget.countbase:setText(formatShortNumber(Data.count)) -- short (15.3k); the withdraw dialog shows the exact count
		-- UIItem's internal count is uint16 (see client/src/client/item.h),
		-- so passing the raw stash count overflows for any value >= 65536 and
		-- silently displays a wrong stack-art tier. The number the player sees
		-- is the `countbase` label above; the engine count is only used to
		-- pick the stack sprite (1/2/5/10/25/50/100), so capping at 100 gives
		-- the "full pile" sprite for any large stack and stays inside uint16.
		itemWidget:setItemCount(math.min(Data.count, 100))
		itemWidget:setShowCount(false)
		itemWidget:setMargin(0)
		itemWidget:setDraggable(false)
		-- buildTooltip comes from the donor client's tooltip module, which this client does not have
		local can = Stash.CanWithdraw()
		local tip = V.itemTooltip(Data, can)
		if itemWidget.buildTooltip then
			itemWidget:buildTooltip(tip)
		else
			itemWidget:setTooltip(tip)
		end
		itemWidget.serverId = Data.id
		itemWidget.uniqueId = Data.uniqueId
		itemWidget.row = Data.row
		itemWidget.data = Data
		-- withdraw only in a protection zone: greyed out elsewhere (deposits still work)
		itemWidget:setOpacity(can and 1 or 0.45)

		itemWidget.onClick = function(self)
			if not Stash.CanWithdraw() then
				if modules.game_textmessage and modules.game_textmessage.displayFailureMessage then
					modules.game_textmessage.displayFailureMessage(tr('Withdraw in a protection zone.'))
				end
				return
			end
			Stash.UI.Overlay:setVisible(true)
			Stash.UI.Overlay.background:setVisible(false)
			Stash.UI.Overlay.BlockListBase:setVisible(false)
			Stash.UIConfirm.SupplyIcon:setItemId(Data.sprite)
			Stash.UIConfirm.SupplyIcon:setItemCount(math.min(Data.count, 100))
			Stash.UIConfirm.SupplyIcon:setDraggable(false)
			-- Horizontal scrollbar takes int32, so cap at a sane redeem-per-click
			-- ceiling instead of the previous 100k magic number — players with
			-- millions of crystals still pick how many to take, just in larger
			-- steps. The label still shows the real total on the stash icon.
			local cap = V.isWhole(Data) and 1 or math.min(Data.count, 1000000) -- a whole item comes out as it went in
			Stash.UIConfirm.quantityScroll:setMinimum(1)
			Stash.UIConfirm.quantityScroll:setMaximum(cap)
			Stash.UIConfirm.quantityScroll:setValue(cap)
			if Stash.UIConfirm.quantityValue then Stash.UIConfirm.quantityValue:setText(tostring(cap)) end
			Stash.UIConfirm:show()
			Stash.UIConfirm:raise()
			Stash.UIConfirm.SupplyIcon.serverId = self.serverId
			Stash.UIConfirm.SupplyIcon.uniqueId = self.uniqueId
			Stash.UIConfirm.SupplyIcon.row = self.row
		end
	end

	Stash.UI.ClearSearchButton.onClick = function()
		Stash.UI.Search:clearText()
	end

	Stash.UI.DisableListButton.onClick = function(self)
		Stash.UI.Overlay:setVisible(true)
		Stash.UI.Overlay.background:setVisible(true)
		Stash.UI.Overlay.BlockListBase:setVisible(true)
		Stash.UI.Overlay.BlockListBase.BlockList:destroyChildren()
		if #Stash.BlockList <= 0 then
		return false
		end
		for i = 1,#Stash.BlockList do
			local blockItem = g_ui.createWidget("SuppplyBlock", Stash.UI.Overlay.BlockListBase.BlockList)
			blockItem:setId("item" .. Stash.BlockList[i].sprite)
			blockItem.item:setItemId(Stash.BlockList[i].sprite)
			blockItem.data = Stash.BlockList[i]
			blockItem.name:setText(Stash.BlockList[i].name)
			blockItem.RemoveButton.onClick = function(self)
				Stash.Communicate(json.encode({action = "Stash", data = {
					make = "ChangeStash",
					RemoveUI = true,
					itemId = self:getParent().data.id
				}}))
				self:getParent():destroy()
			end
		end
	end

	Stash.UI.Overlay.BlockListBase.CloseButton.onClick = function(self)
		Stash.UI.Overlay:setVisible(false)
	end

end

-- ---------------------------------------------------------------- tabs and access
-- may items come out here (the local player's protection zone state, or the server's hideout answer)
Stash.CanWithdraw = function()
	local me = g_game.getLocalPlayer and g_game.getLocalPlayer()
	local states = me and me.getStates and me:getStates() or 0
	return V.canWithdraw(Stash.Tabs, states)
end

-- may items go in here (in town, or anywhere with the remote deposit unlock)
Stash.CanDeposit = function()
	local me = g_game.getLocalPlayer and g_game.getLocalPlayer()
	local states = me and me.getStates and me:getStates() or 0
	return V.canDeposit(Stash.Tabs, states)
end

-- the locked deposit: a line that says where to unlock remote deposit
Stash.ShowLocked = function()
	if modules.game_textmessage and modules.game_textmessage.displayFailureMessage then
		modules.game_textmessage.displayFailureMessage(V.depositLockedText(Stash.Tabs))
	end
end

Stash.TabInfoText = function()
	return V.infoText(Stash.Tabs, Stash.SelectedTab, Stash.CanWithdraw(), Stash.CanDeposit())
end

-- the items greyed out or not, and the line under the list, after a state change or a server answer
Stash.UpdateAccess = function()
	if not (Stash.UI and Stash.UI.SupplyList) then
		return
	end
	local can = Stash.CanWithdraw()
	for _, w in ipairs(Stash.UI.SupplyList:getChildren()) do
		if w.data then
			w:setOpacity(can and 1 or 0.45)
			w:setTooltip(V.itemTooltip(w.data, can))
		end
	end
	if Stash.UI.TabInfo then
		Stash.UI.TabInfo:setText(Stash.TabInfoText())
		Stash.QueueEmpty()
	end
	Stash.UpdateButtons()
	-- Stow Everything: greyed out with the unlock hint while depositing is locked here
	local dep = Stash.CanDeposit()
	if Stash.UI.StashAllButton then
		Stash.UI.StashAllButton:setOpacity(dep and 1 or 0.45)
		Stash.UI.StashAllButton:setTooltip(V.stowTooltip(dep, Stash.Tabs))
	end
end

-- the kit empty state over the list (UI audit 22: a black box and "0 entries"): nothing stored, or nothing matches the
-- search. Run after the list is drawn (addEvent), so a list being filled never shows it.
Stash.UpdateEmpty = function()
	local ES = rawget(_G, "ChaosEmptyState")
	if not (ES and Stash.UI and Stash.UI.SupplyList) or Stash.UI:isDestroyed() then
		return
	end
	local shown = 0
	for _, w in ipairs(Stash.UI.SupplyList:getChildren()) do
		if w.data then
			shown = shown + 1
		end
	end
	if shown > 0 or not Stash.Data then
		ES.hide(Stash.UI)
		return
	end
	local search = Stash.UI.Search and Stash.UI.Search:getText() or ""
	if #Stash.Data > 0 and search ~= "" then
		ES.show(Stash.UI, {over = "SupplyFrame", icon = "/images/chaos/kit/empty_supply_stash.png", title = tr("No item matches the search."),
			hint = tr("Clear the search to see every item.")})
	elseif #Stash.Data > 0 then
		ES.show(Stash.UI, {over = "SupplyFrame", icon = "/images/chaos/kit/empty_supply_stash.png", title = tr("Nothing in this tab."),
			hint = tr("Pick another tab, or All.")})
	else
		ES.show(Stash.UI, {over = "SupplyFrame", icon = "/images/chaos/kit/empty_supply_stash.png", title = tr("Your stash is empty."),
			hint = tr("Stow the supplies of your backpack to keep them here."),
			action = tr("Stow Everything"), onAction = function() stashAll() end})
	end
end

Stash.QueueEmpty = function()
	addEvent(function() Stash.UpdateEmpty() end)
end

Stash.OnStatesChange = function(localPlayer, now, old)
	if V.hasFlag(now, V.PZ_FLAG) ~= V.hasFlag(old, V.PZ_FLAG) then
		Stash.UpdateAccess()
	end
end

Stash.SelectTab = function(id)
	Stash.SelectedTab = id or 0
	if Stash.UI and Stash.UI.TabBar then
		for _, b in ipairs(Stash.UI.TabBar:getChildren()) do
			b:setChecked(b.tabId == Stash.SelectedTab)
		end
		Stash.UI.TabInfo:setText(Stash.TabInfoText())
		Stash.QueueEmpty()
	end
	if Stash.UI and Stash.Data and Stash.CreateList then
		Stash.UI.SupplyList:destroyChildren()
		local search = Stash.UI.Search and Stash.UI.Search:getText() or ""
		for i = 1, #Stash.Data do
			if V.matches(Stash.Data[i].itemData.name, search) then
				Stash.CreateItem(Stash.Data[i].itemData)
			end
		end
	end
end

-- closes the locker windows (the server names the lockers' client ids): the depot is retired, its stock window has
-- nothing to show; the inbox is reached with the Inbox button of the stash window
Stash.CloseLockers = function(ids)
	if type(ids) ~= 'table' or #ids == 0 or not g_game.getContainers then
		return
	end
	local set = {}
	for _, id in ipairs(ids) do
		set[id] = true
	end
	for _, c in pairs(g_game.getContainers()) do
		local top = c and not c:isClosed() and c.getContainerItem and c:getContainerItem()
		if top and set[top:getId()] then
			g_game.close(c)
		end
	end
end

-- the buy and inbox buttons under the tab bar (their texts and rules: stashview.lua)
Stash.UpdateButtons = function()
	local ui = Stash.UI
	if not ui then
		return
	end
	local d = Stash.Tabs
	if ui.BuySlotsButton then
		ui.BuySlotsButton:setVisible(V.canBuy(d))
		ui.BuySlotsButton:setTooltip(V.buyTooltip(d))
	end
	if ui.InboxButton then
		ui.InboxButton:setText(V.inboxLabel(d))
		ui.InboxButton:setOpacity(Stash.CanWithdraw() and 1 or 0.45)
		ui.InboxButton:setTooltip(V.inboxTooltip(d, Stash.CanWithdraw()))
	end
end

Stash.FillTabs = function()
	if not (Stash.UI and Stash.UI.TabBar) then
		return
	end
	local bar = Stash.UI.TabBar
	bar:destroyChildren()
	local d = Stash.Tabs
	if not d or not d.tabs then
		Stash.UI.TabInfo:setText("")
		return
	end
	local known = false
	local function add(id, text, tooltip, locked, width, icon)
		local b = g_ui.createWidget("StashTabButton", bar)
		b.tabId = id
		b:setText(text)
		if width then b:setWidth(width) end
		b:setTooltip(tooltip)
		if locked then b:setColor(kit('text.disabled', '#5e5348')) end
		if icon then
			-- an affinity tab: its item as the icon, the name beside it
			local ic = g_ui.createWidget("StashTabIcon", b)
			ic:setItemId(icon)
			b:setTextOffset(topoint("9 0"))
		end
		b.onClick = function() Stash.SelectTab(id) end
		known = known or id == Stash.SelectedTab
	end
	add(0, tr("All"), tr("Every tab"), false)
	for _, t in ipairs(d.tabs) do
		local label = V.tabLabel(t)
		add(t.id, label, V.tabTooltip(t, d.pact), t.locked, (t.affinity or t.old) and math.max(56, 26 + #label * 6) or nil, t.icon)
	end
	if not known then
		Stash.SelectedTab = 0
	end
	for _, b in ipairs(bar:getChildren()) do
		b:setChecked(b.tabId == Stash.SelectedTab)
	end
	Stash.UI.TabInfo:setText(Stash.TabInfoText())
	Stash.QueueEmpty()
end

Stash.StashAll = function(Data)
	if Data.status == true then
		if Stash.UI and Stash.UI:isVisible() then
			Stash.Toggle()
		end

		Stash.Progress:show()
		if Stash.Progress.Event then
			removeEvent(Stash.Progress.Event)
		end
		Stash.AllEvent(1)
	return true
	end

	if Stash.Progress.Event then
		removeEvent(Stash.Progress.Event)
	end
	Stash.Progress:hide()
	return false
end

Stash.AllEvent = function(Points)
	if Stash and Stash.Progress and Stash.Progress:isVisible() then
		Stash.Progress.points:setWidth(Points * 3)
		if Points + 1 > 3 then
			Points = 0
		end
		Stash.Progress.Event = scheduleEvent(function() 
			Stash.AllEvent(Points + 1)
		end, 300)
	end
end

Stash.StashItem = function(item, typed)

	if Stash.CanStash(item:getId()) == false then
		return false
	end

	local pos = item:getPosition()
	-- Don't pre-emptively clear the list. The server always echoes back a
	-- fresh `addItems` stream when UpdateList=true (even on rejection paths
	-- like soulbound or locked items), and the addItems handler clears+rebuilds
	-- on isFirst/isLast. Clearing here was making the list go blank whenever
	-- the deposit was rejected, forcing the player to reopen the window.
	local visible = Stash.UI and Stash.UI:isVisible() and true or false

	-- the item's client id and count go along: the server refuses when the slot holds another item by then
	Stash.Communicate(json.encode({
		action = "Stash",
		data = StashView.depositData(pos, item:getStackPos(), item:getId(), item:getCount(), visible, typed),
	}))
end

Stash.CanStash = function(Id, returnPos)
	local result = true
	local pos = 0
	if #Stash.BlockList >= 1 then
		for i = 1,#Stash.BlockList do
			if Stash.BlockList[i].sprite == Id then
				result = false
				if returnPos then
					pos = i	
				end
				break
			end
		end
	end

	if returnPos then
		return result, pos
	end
	return result
end

Stash.ChangeStashStatus = function(item, state)
	local pos = item:getPosition()
	Stash.Communicate(json.encode({  action = "Stash", data = { make = "ChangeStash", Pos = {x = pos.x, y = pos.y, z = pos.z, stackpos = item:getStackPos()}   }}))   
end

Stash.BlockListUpdate = function(Data)

	local itemData = Data.itemData
	if Data.status == false then

		for i = 1,#Stash.BlockList do
			if Stash.BlockList[i].sprite == itemData.sprite then
				table.remove(Stash.BlockList, i)
				break
			end
		end

		if Stash.UI and Stash.UI.Overlay.BlockListBase:isVisible() then
			if Stash.UI.Overlay.BlockListBase.BlockList["item" .. itemData.sprite] then
				Stash.UI.Overlay.BlockListBase.BlockList["item" .. itemData.sprite]:destroy()
			end
		end

		return true
	end

	table.insert(Stash.BlockList, itemData)

	if Stash.UI and Stash.UI.Overlay.BlockListBase:isVisible() then
		local blockItem = g_ui.createWidget("SuppplyBlock", Stash.UI.Overlay.BlockListBase.BlockList)
		blockItem:setId("item" .. itemData.sprite)
		blockItem.item:setItemId(itemData.sprite)
		blockItem.data = itemData
		blockItem.name:setText(itemData.name)
		blockItem.RemoveButton.onClick = function(self)
			Stash.Communicate(json.encode({action = "Stash", data = {
				make = "ChangeStash",
				RemoveUI = true,
				itemId = self:getParent().data.id
			}}))
			self:getParent():destroy()
		end
	end
end

-- ---------------------------------------------------------------- Find my item (O412)
-- One search over the equipment, every carried container (closed ones too: the server walks them), the purse, the
-- inbox and the stash tabs (server stash.lua S.find). A click goes to the item: the stash window at its tab, the bags
-- it is in (game_chaoslayout opens them), the slot, the purse page of the inventory panel or the stash's Inbox button.
Stash.FindState = { q = nil, page = 1, msg = nil }

local function flashWidget(w, ms)
	if not w or w:isDestroyed() then return end
	w:setBorderWidth(2)
	w:setBorderColor(kit('accent', '#ec8233'))
	scheduleEvent(function()
		if not w:isDestroyed() then w:setBorderWidth(0) end
	end, ms or 2500)
end

local function failure(text)
	if modules.game_textmessage and modules.game_textmessage.displayFailureMessage then
		modules.game_textmessage.displayFailureMessage(text)
	end
end

Stash.DestroyFind = function()
	local st = Stash.FindState
	if st.debounce then removeEvent(st.debounce) st.debounce = nil end
	if st.timeout then removeEvent(st.timeout) st.timeout = nil end
	st.q, st.page, st.msg = nil, 1, nil
	Stash.PendingHighlight = nil
	if Stash.FindUI then
		Stash.FindUI:destroy()
		Stash.FindUI = nil
	end
end

Stash.FindRequest = function(q, page)
	local st = Stash.FindState
	local ui = Stash.FindUI
	if not ui then return end
	if st.timeout then removeEvent(st.timeout) st.timeout = nil end
	st.q, st.page = q, page or 1
	if not q then
		ui.status:setText(ui.query:getText() == '' and '' or tr('Type at least %d letters.', F.MIN_CHARS))
		ui.results:destroyChildren()
		ui.pager:setVisible(false)
		return
	end
	ui.status:setText(tr('Searching...'))
	Stash.Communicate(json.encode({action = "Stash", data = {make = "Find", q = q, page = st.page}}))
	-- a request the server dropped (too fast) gets no answer: the line says so and the next key asks again
	st.timeout = scheduleEvent(function()
		st.timeout = nil
		if Stash.FindUI and st.msg == nil then Stash.FindUI.status:setText(tr('No answer. Type again or press Enter.')) end
	end, F.TIMEOUT_MS)
	st.msg = nil
end

Stash.OnFound = function(msg)
	local st = Stash.FindState
	local ui = Stash.FindUI
	if not ui or not F.current(msg, st.q) then return end
	if st.timeout then removeEvent(st.timeout) st.timeout = nil end
	st.msg = msg
	st.page = tonumber(msg.page) or 1
	ui.status:setText(F.statusText(msg))
	ui.results:destroyChildren()
	for _, r in ipairs(type(msg.items) == 'table' and msg.items or {}) do
		local row = g_ui.createWidget('StashFindRow', ui.results)
		row.icon:setItemId(tonumber(r.cid) or 0)
		row.icon:setItemCount(math.min(tonumber(r.count) or 1, 100))
		row.name:setText(F.title(r))
		row.name:setColor(F.color(r))
		row.where:setText(F.whereText(r, V.tabLabel))
		row:setTooltip(F.hint(r))
		row.onClick = function() Stash.FindGo(r) end
	end
	local pages = tonumber(msg.pages) or 1
	ui.pager:setVisible(pages > 1)
	ui.pager.pageLabel:setText(F.pageText(msg))
	ui.pager.prevButton:setEnabled(st.page > 1)
	ui.pager.nextButton:setEnabled(st.page < pages)
end

-- the stash window at the result's tab, the entry flashed (now when the list is there, else once it arrives)
Stash.ApplyHighlight = function()
	local r = Stash.PendingHighlight
	if not r or not (Stash.UI and Stash.UI:isVisible() and Stash.Data) then return end
	Stash.PendingHighlight = nil
	-- over the Find window: it opened under it and hid the flashed entry (seen in a client, V38)
	pcall(function() Stash.UI:raise() end)
	if Stash.UI.Search and Stash.UI.Search:getText() ~= '' then Stash.UI.Search:clearText() end
	Stash.SelectTab(tonumber(r.tab) or 0)
	for _, w in ipairs(Stash.UI.SupplyList:getChildren()) do
		if F.isEntry(r, w.data) then
			pcall(function() Stash.UI.SupplyList:ensureChildVisible(w) end)
			flashWidget(w)
			return
		end
	end
	failure(tr('That item is not in the stash any more. Search again.'))
end

-- the stash window open, then `then_` (nil: the item list's arrival applies Stash.PendingHighlight)
local function showStash(then_)
	if Stash.UI and Stash.UI:isVisible() then
		if then_ then then_() end
	else
		Stash.AfterOpen = then_
		vipToggle()
	end
end

Stash.FindGo = function(r)
	local a = F.action(r)
	if a == 'stash' then
		Stash.PendingHighlight = r
		showStash(Stash.UI and Stash.UI:isVisible() and Stash.ApplyHighlight or nil)
	elseif a == 'container' then
		local steps = F.steps(r)
		local K = ChaosLayout and ChaosLayout.Containers
		if not (steps and K and K.openPath(steps, tonumber(r.at))) then
			failure(tr('Open your bags to reach it: %s.', tostring(r.where or '')))
		end
	elseif a == 'equip' then
		local inv = modules.game_inventory
		local panel = inv and inv.getInventoryPanel and inv.getInventoryPanel()
		flashWidget(panel and panel:getChildById('slot' .. (tonumber(r.slot) or 0)))
	elseif a == 'purse' then
		-- the purse is a page of the inventory panel (O492): open it there, then flash the Purse button
		local bag = modules.game_bagpanel
		if bag and bag.openPurse then pcall(bag.openPurse) end
		flashWidget(bag and bag.getPurseButton and bag.getPurseButton())
		failure(tr('It is in your purse. The purse page of the inventory panel shows it.'))
	elseif a == 'inbox' then
		showStash(function()
			if Stash.UI then pcall(function() Stash.UI:raise() end) end
			if Stash.UI and Stash.UI.InboxButton then flashWidget(Stash.UI.InboxButton) end
		end)
		failure(tr('It is in your inbox: the Inbox button of the stash moves it into your stash (in a protection zone).'))
	end
end

-- the window: from the stash header (with the stash's search text) or Ctrl+Shift+F
function openFind(text)
	if not g_game.isOnline() then return end
	if not Stash.FindUI then
		local ok, ui = pcall(g_ui.displayUI, 'stash_find')
		if not ok or not ui then return end
		Stash.FindUI = ui
		ui.chaosNoMirror = true -- item icons in Lua-made rows: the RmlUi window mirror leaves it in OTUI
		ui.pager:setVisible(false)
		ui.query.onTextChange = function(self, value)
			ui.hint:setVisible(value == '')
			local st = Stash.FindState
			if st.debounce then removeEvent(st.debounce) end
			st.debounce = scheduleEvent(function()
				st.debounce = nil
				Stash.FindRequest(F.query(ui.query:getText()), 1)
			end, F.DEBOUNCE_MS)
		end
		g_keyboard.bindKeyDown('Enter', function()
			Stash.FindRequest(F.query(ui.query:getText()), 1)
			return true
		end, ui.query)
	end
	local ui = Stash.FindUI
	if text == nil and Stash.UI and Stash.UI:isVisible() and Stash.UI.Search then
		text = Stash.UI.Search:getText()
	end
	if type(text) == 'string' and text ~= '' then
		ui.query:setText(text)
	end
	ui:show()
	ui:raise()
	ui:focus()
	ui.query:focus()
end

function closeFind()
	Stash.DestroyFind()
end

function toggleFind()
	if Stash.FindUI and Stash.FindUI:isVisible() then
		closeFind()
	else
		openFind()
	end
end

function findPage(delta)
	local st = Stash.FindState
	if not st.q or not st.msg then return end
	local page = math.max(1, math.min(tonumber(st.msg.pages) or 1, st.page + (tonumber(delta) or 0)))
	if page ~= st.page then Stash.FindRequest(st.q, page) end
end

function confirmOk()
	if Stash.UIConfirm then
		Stash.UIConfirm.OkButton.onClick()
	end
end

-- asks the server to open the stash (it answers "Toggle" with the remote-access flag)
function vipToggle()
	Stash.Communicate(json.encode({action = "Stash", data = {make = "Open"}}))
end

-- the Buy Slots button: the store at the category the server named (Storage & Slots: Stash Slot Expansion, the tabs)
function buySlots()
	local sm = modules.game_shop
	local category = Stash.Tabs and Stash.Tabs.store
	if not sm or not category or category == '' then return end
	if type(sm.openCategory) == 'function' then
		sm.openCategory(category)
	elseif sm.toggle then
		sm.toggle()
	end
end

-- the Inbox button: the server moves the inbox into the stash (what cannot be stashed into the backpack)
function collectInbox()
	if not Stash.CanWithdraw() then
		if modules.game_textmessage and modules.game_textmessage.displayFailureMessage then
			modules.game_textmessage.displayFailureMessage(tr('You can collect your inbox only in a protection zone.'))
		end
		return
	end
	Stash.Communicate(json.encode({action = "Stash", data = {make = "CollectInbox"}}))
end

-- the "Stow Everything" button: everything of the backpack, through its bags, into its tab (the server's report comes back
-- as StowReport)
function stashAll()
	if not Stash.CanDeposit() then
		Stash.ShowLocked()
		return
	end
	Stash.Communicate(json.encode({action = "Stash", data = {make = "StashAllRequest"}}))
end

function ReturnWindow()
	return Stash.UI
end

function closeWalk()
	Stash.opening = false
	if Stash.UI and Stash.UI:isVisible() then
		Stash.UI:hide()
		if Stash.UIConfirm then
			Stash.UIConfirm:hide()
		end
		Stash.UI.SupplyList:destroyChildren()
		Stash.UI.Overlay:setVisible(false)
	end
end