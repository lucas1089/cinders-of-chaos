-- chunkname: @/mods/game_bank/bank.lua
-- Bank window (server data/scripts/chaos/bank.lua, extended opcode 60). The server does the maths and checks every
-- amount; Deposit all and Withdraw all are one click. Logic without client API: bank_core.lua (bank_core_test.lua).
-- One window (UI revamp batch 6, audit M14): the balances, the tabs Deposit / Withdraw / Transfer and one form under
-- them; the amount dialog that was a second window is that form now.

local B = BankCore
local bankBalanceOpCode = B.OPCODE

local function sendAction(opcode, action, data)
	local protocolGame = g_game.getProtocolGame()
	if protocolGame then
		protocolGame:sendExtendedOpcode(opcode, json.encode({action = action, data = data or {}}))
	end
end

local bankInfoTable, bankingWindow, bankButton
local pending = false -- the player asked to open the window and no reply came yet (bank_core.lua B.onReply)
local currencyName = "gold" -- the only currency of this game (the star coins of the imported client are gone)
local mode = "deposit" -- the open tab: deposit | withdraw | transfer
local syncing = false

local GOLD_ITEM = 3031

local ACTIONS = {
	deposit = function() return tr("Deposit") end,
	withdraw = function() return tr("Withdraw") end,
	transfer = function() return tr("Transfer") end
}

local function isMobile()
	return g_app and type(g_app.isMobile) == "function" and g_app.isMobile()
end

-- the most the form may ask for in the open tab
local function maxAmount()
	return B.limit(bankInfoTable, currencyName, mode)
end

local function amountEdit()
	return bankingWindow.amountRow.amountEdit
end

local function setEditText(text)
	syncing = true
	amountEdit():setText(text)
	syncing = false
end

-- the input and the slider in step; over the limit the input shows the limit
local function setAmount(amount, fromEdit)
	if syncing then
		return
	end
	syncing = true
	amount = math.max(0, math.min(maxAmount(), amount))
	bankingWindow.value:setValue(amount)
	if not fromEdit then
		amountEdit():setText(tostring(amount))
	end
	syncing = false
end

-- the form of the open tab: what may be moved, the recipient row (Transfer only), the slider's range, the buttons
local function refreshForm()
	if not bankingWindow then
		return
	end
	local w = bankingWindow
	local max = maxAmount()
	for _, m in ipairs({"deposit", "withdraw", "transfer"}) do
		w.bankTabs[m .. "Tab"]:setChecked(m == mode)
	end
	local source = mode == "deposit" and tr("You carry:") or tr("In the bank:")
	w.available:setText(source .. " " .. (bankInfoTable and comma_value(max) or "-"))
	local transfer = mode == "transfer"
	w.recipientRow:setVisible(transfer)
	w.recipientRow:setHeight(transfer and (isMobile() and 32 or 24) or 0)
	w.recipientRow:setMarginTop(transfer and 8 or 0)
	w.value:setMinimum(0)
	w.value:setMaximum(max)
	w.value:setStep(math.max(1, math.floor(max / 100)))
	w.buttonOk:setText(ACTIONS[mode]())
	w.allButton:setVisible(not transfer)
	if mode == "deposit" then
		w.allButton:setText(tr("Deposit all"))
		w.allButton:setTooltip(tr("Deposit every gold, platinum and crystal coin you carry."))
	else
		w.allButton:setText(tr("Withdraw all"))
		w.allButton:setTooltip(tr("Withdraw your whole balance. What does not fit (capacity or free slots) stays in the bank."))
	end
	w.allButton:setEnabled(bankInfoTable ~= nil and max > 0)
	w.buttonOk:setEnabled(bankInfoTable ~= nil and max > 0)
	setAmount(B.parse(amountEdit():getText(), max))
end

-- a tab: Deposit, Withdraw or Transfer
function selectMode(m)
	if not ACTIONS[m] or not bankingWindow then
		return
	end
	mode = m
	setEditText("0")
	refreshForm()
	if bankingWindow:isVisible() then
		if mode == "transfer" then
			bankingWindow.recipientRow.recipientEdit:focus()
		else
			amountEdit():focus()
		end
	end
end

local function sendAll(action)
	local a, data = B.request(action, currencyName)
	if a then
		sendAction(bankBalanceOpCode, a, data)
	end
end

local function confirm()
	if not bankInfoTable then
		return
	end
	local name = mode == "transfer" and bankingWindow.recipientRow.recipientEdit:getText() or nil
	local action, data = B.request(mode, currencyName, B.parse(amountEdit():getText(), maxAmount()), name)
	if action then
		sendAction(bankBalanceOpCode, action, data)
		setEditText("0")
		setAmount(0)
	end
end

function initBank()
	bankingWindow = g_ui.displayUI("bank")
	bankingWindow:hide()

	local w = bankingWindow
	w.value.onValueChange = function(_, value)
		setAmount(value, false)
	end
	amountEdit().onTextChange = function(_, text)
		if syncing then
			return
		end
		local digits = B.digits(text)
		if digits ~= text then
			setEditText(digits)
		end
		local max = maxAmount()
		local typed = tonumber(digits) or 0
		setAmount(B.parse(digits, max), typed <= max) -- over the limit: the input shows the limit
	end
	w.quickRow.quick25.onClick = function() setAmount(B.quick(maxAmount(), 25)) end
	w.quickRow.quick50.onClick = function() setAmount(B.quick(maxAmount(), 50)) end
	w.quickRow.quickAll.onClick = function() setAmount(B.quick(maxAmount(), 100)) end
	w.buttonOk.onClick = confirm
	w.allButton.onClick = function() sendAll(mode == "deposit" and "depositAll" or "withdrawAll") end
	w.onEnter = confirm
	w.carriedCard.item:setItemId(GOLD_ITEM)
	w.bankCard.item2:setItemId(GOLD_ITEM)

	connect(g_game, {
		onGameStart = refresh,
		onGameEnd = offline
	})

	bankButton = modules.client_topmenu.addRightGameToggleButton("TalentsButton", tr("Bank"), "/images/topbuttons/bank", bankWindowtoggle, false, 9999)
	bankButton:setOn(false)
	ProtocolGame.registerExtendedOpcode(bankBalanceOpCode, bankOpcode)
	refresh()
end

function terminateBank()
	bankingWindow:hide()
	disconnect(g_game, {
		onGameStart = refresh,
		onGameEnd = offline
	})
	ProtocolGame.unregisterExtendedOpcode(bankBalanceOpCode)
end

function bankOpcode(protocol, code, buffer)
	local json_status, json_data = pcall(function()
		return json.decode(buffer)
	end)
	if not json_status or type(json_data) ~= "table" then
		g_logger.error("[bank] JSON error: " .. tostring(json_data))
		return false
	end

	if json_data.action == "npc" then
		-- the banker NPC (server/data/scripts/chaos/service_npcs*.lua) opens the window; an open one stays open
		if not bankingWindow:isVisible() then
			bankWindowShow()
		end
	elseif json_data.action == "open" then
		bankInfoTable = json_data.data
		if B.onReply(bankingWindow:isVisible(), pending) == "show" then
			pending = false
			openBank(bankInfoTable, currencyName)
			showWindow()
		end
	end
end

-- shown on top of the other windows: a window made later (another module's) would cover it otherwise
function showWindow()
	bankingWindow:show()
	bankingWindow:raise()
	bankingWindow:focus()
	bankButton:setOn(true)
end

-- no state yet (the first open of this session): empty until the reply, the buttons off
local function showEmpty()
	for _, w in ipairs({bankingWindow.carriedCard.textEdit2, bankingWindow.bankCard.textEdit3}) do
		w:setText("-")
		w:setTooltip("")
	end
	refreshForm()
end

-- a new session opens on Deposit
function refresh()
	mode = "deposit"
	setEditText("0")
	refreshForm()
end

function openBank(data, currency)
	if not data then
		return
	end
	-- balances are shown short (15.3k), exact in the tooltip; the form stays exact
	local function showAmount(widget, amount)
		widget:setText(formatShortNumber(tonumber(amount) or 0))
		widget:setTooltip(comma_value(amount))
	end
	showAmount(bankingWindow.carriedCard.textEdit2, B.limit(data, currency, "deposit"))
	showAmount(bankingWindow.bankCard.textEdit3, B.limit(data, currency, "transfer"))
	refreshForm()
end

function offline()
	bankingWindow:hide()
	bankButton:setOn(false)
	pending = false
	bankInfoTable = nil -- the next character must not see this one's balance
	setEditText("0")
	bankingWindow.recipientRow.recipientEdit:setText("")
end

function bankWindowtoggle()
	if bankingWindow:isVisible() then
		bankingWindow:hide()
		bankButton:setOn(false)
		pending = false -- a reply still on its way does not open it again
	else
		bankWindowShow()
	end
end

-- shows the window at once (the last state of this session, else empty) and asks the server for a fresh one: the
-- window never depends on the reply (a reopen within the server's rate limit gets none)
function bankWindowShow()
	pending = true
	sendAction(bankBalanceOpCode, "openBank")
	if bankInfoTable then
		openBank(bankInfoTable, currencyName)
	else
		showEmpty()
	end
	showWindow()
end

function bankWindowHide()
	bankingWindow:hide()
	bankButton:setOn(false)
	pending = false
end
