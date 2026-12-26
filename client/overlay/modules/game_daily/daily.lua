-- Daily reward (server data/scripts/chaos/daily.lua, extended opcode 207) and the Rewards window.
-- UI revamp batch 5 (audit H2): this module hosts the Rewards window, one window with the tabs Daily Reward / Weekly
-- Chest / Ember Cache / Achievements / Collection Log. rewardsPage(key) gives game_weeklychest, game_embercache,
-- game_achievements and game_collectionlog the page they fill, registerPage(key, {onShow, onHide}) tells them when it
-- opens (a tab click: they ask their server for fresh data) and closes, openRewards(key, quiet) shows the window on a
-- page (quiet: no onShow, the answer of a request opens it). DailyWindow stays the global of the window (game_patchnotes
-- reads it so the two never stack at login).

local OPCODE = 207

local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

-- donor server ships this helper in its gamelib; the base client does not, so keep a local copy.
local function sendAction(opcode, action, data)
	local protocolGame = g_game.getProtocolGame()
	if protocolGame then
		protocolGame:sendExtendedOpcode(opcode, json.encode({action = action, data = data or {}}))
	end
end
local TimerCheckEvent, dailyData, lastPos, waitEvent
local ui = {}

-- Login order: the server opens this page by itself at login ("Login":1) through its login window queue
-- (server daily.lua, ChaosLoginWindows) and opens the next login window when this one reports "closed". Here the
-- page also waits while a server modal dialog (the new-player welcome, the tutorial) or another login window listed
-- in LOGIN_BLOCKERS is on screen, so it never opens on top of them.
-- widget ids of other windows that open by themselves at login. The death recap opens at the login after a death: the
-- reward window on top of it hid "What to do" (seen in a client 2026-11-27, V34), so it waits for the recap too.
local LOGIN_BLOCKERS = { 'patchNotesWindow', 'deathRecapWindow' }
local WAIT_MS = 500

local function otherWindowOpen()
	local md = modules.game_modaldialog
	if md and md.modalDialog then
		return true
	end
	for _, id in ipairs(LOGIN_BLOCKERS) do
		local w = rootWidget:recursiveGetChildById(id)
		if w and w:isVisible() then
			return true
		end
	end
	return false
end

-- ---------------------------------------------------------------- the Rewards window (UI revamp batch 5, audit H2)
local PAGES = { 'daily', 'weekly', 'cache', 'achievements', 'collection' }
local HOW = { daily = 'daily', weekly = 'weeklychest', cache = 'embercache', achievements = 'achievements' } -- the "?" card
local pageHooks = {}
local currentPage = 'daily'

local function validPage(key)
	for _, p in ipairs(PAGES) do if p == key then return key end end
	return nil
end

local function runHooks(key, name)
	for _, h in ipairs(pageHooks[key] or {}) do
		if type(h[name]) == 'function' then
			local ok, err = pcall(h[name])
			if not ok then g_logger.warning('[daily] page ' .. key .. ' ' .. name .. ': ' .. tostring(err)) end
		end
	end
end

-- the widget a module fills: the page of `key`
function rewardsPage(key)
	if not DailyWindow then return nil end
	return validPage(key) and ui[key .. 'Page'] or nil
end

function registerPage(key, hooks)
	if type(hooks) ~= 'table' then return end
	pageHooks[key] = pageHooks[key] or {}
	table.insert(pageHooks[key], hooks)
end

function unregisterPage(key, hooks)
	for i, h in ipairs(pageHooks[key] or {}) do
		if h == hooks then table.remove(pageHooks[key], i) return end
	end
end

-- the window is open (on the page `key` when given)
function isRewardsOpen(key)
	if not DailyWindow or not DailyWindow:isVisible() then return false end
	return key == nil or currentPage == key
end

function getRewardsPage()
	return currentPage
end

-- a page another module fills stays greyed out while that module is missing
local function pageReady(key)
	if key == 'daily' then return true end
	local n = ui[key .. 'Page'] and ui[key .. 'Page']:getChildCount()
	return type(n) == 'number' and n > 0
end

local function selectPage(key)
	if DailyWindow:isVisible() and currentPage ~= key then runHooks(currentPage, 'onHide') end
	currentPage = key
	for _, p in ipairs(PAGES) do
		local page, tab = ui[p .. 'Page'], ui[p .. 'Tab']
		if page then page:setVisible(p == key) end
		if tab then
			tab:setChecked(p == key)
			tab:setEnabled(pageReady(p))
		end
	end
	local how = modules.game_howitworks
	if how then
		if HOW[key] then pcall(how.attach, DailyWindow, HOW[key]) else pcall(how.detach, DailyWindow) end
	end
end

function openRewards(key, quiet)
	if not DailyWindow or not g_game.isOnline() then return end
	key = validPage(key) or 'daily'
	if not pageReady(key) then key = 'daily' end
	selectPage(key)
	if key == 'daily' then
		local player = g_game.getLocalPlayer()
		lastPos = player and player:getPosition() or nil
	end
	DailyWindow:show()
	DailyWindow:raise()
	DailyWindow:focus()
	if not quiet then runHooks(key, 'onShow') end
end

function hide()
	if waitEvent then
		removeEvent(waitEvent)
		waitEvent = nil
	end
	if DailyWindow and DailyWindow:isVisible() then
		runHooks(currentPage, 'onHide')
		DailyWindow:hide()
	end
	if DailyWindow then DailyWindow.howQuiet = nil end
end

function toggle()
	if isRewardsOpen('daily') then
		hide()
	else
		-- the server answers with OpenDailyWindow, which fills the page and shows the window
		sendAction(OPCODE, "open")
	end
end

-- the daily page's own hooks: closing it tells the server's login window queue (it may open the next window)
local dailyHooks = {
	onShow = function() sendAction(OPCODE, "open") end,
	onHide = function()
		lastPos = nil
		if g_game.isOnline() then sendAction(OPCODE, "closed") end
	end,
}

local function waitForOtherWindows()
	waitEvent = nil
	if not g_game.isOnline() or not dailyData then
		return
	end
	if otherWindowOpen() then
		waitEvent = scheduleEvent(waitForOtherWindows, WAIT_MS)
		return
	end
	openRewards('daily', true)
end

-- "Streak: 12 days", grace charges, the next milestone and the title (servers without login streaks send none)
local function streakInfo()
	local panel = ui.streakPanel
	if not panel then
		return
	end
	if dailyData.Streak == nil then
		panel:hide()
		return
	end
	panel:show()
	local streak = tonumber(dailyData.Streak) or 0
	local text = tr(streak == 1 and "Streak: %d day" or "Streak: %d days", streak)
	if dailyData.Broken == 1 and dailyData.TakenReward ~= 1 then
		text = text .. "  " .. tr("(your streak was broken: it starts again today)")
	end
	panel.streakLabel:setText(text)
	panel.bestLabel:setText(tr("Best: %d days", tonumber(dailyData.Best) or 0))
	local grace, graceMax = tonumber(dailyData.Grace) or 0, tonumber(dailyData.GraceMax) or 2
	panel.graceLabel:setText(tr("Grace charges: %d / %d", grace, graceMax))
	local tip = tr("A grace charge keeps your streak alive when you miss a single day. You earn one every 7 days in a row.")
	if (tonumber(dailyData.GraceUse) or 0) > 0 then
		tip = tip .. "\n" .. tr("You missed a day: today's claim uses a grace charge.")
		panel.graceLabel:setColor(kit("warning", "#e3c04f"))
	else
		panel.graceLabel:setColor(kit("text.secondary", "#b5a68e"))
	end
	panel.graceLabel:setTooltip(tip)
	local nextM = type(dailyData.Next) == "table" and dailyData.Next or nil
	if nextM then
		local inDays = tonumber(nextM.In) or 0
		panel.milestoneLabel:setText(tr("Next milestone: %d days (%s): %s", tonumber(nextM.Days) or 0,
			inDays <= 1 and tr("next claim") or tr("in %d days", inDays), nextM.Reward or ""))
	else
		panel.milestoneLabel:setText(tr("Every milestone reached. Keep the streak going!"))
	end
	panel.titleLabel:setText(dailyData.Title and tr("Your title: %s", dailyData.Title) or "")
	-- the cosmetics of the streak milestones (O409): granted by the server, chosen in the Wardrobe
	local parts = {}
	for _, c in ipairs(type(dailyData.Cosmetics) == "table" and dailyData.Cosmetics or {}) do
		if type(c) == "table" and type(c.Name) == "string" then
			parts[#parts + 1] = c.Owned == 1 and tr("%s (%d days, owned)", c.Name, tonumber(c.Days) or 0)
				or tr("%s (%d days)", c.Name, tonumber(c.Days) or 0)
		end
	end
	if panel.cosmeticLabel then
		panel.cosmeticLabel:setText(#parts > 0 and tr("Streak cosmetics: %s", table.concat(parts, ", ")) or "")
		panel.cosmeticLabel:setTooltip(#parts > 0 and tr("Granted once to the account when its streak first gets there. Choose them in the Wardrobe.") or "")
	end
end

function init()
	connect(g_game, {
		onGameEnd = offline
	})
	connect(LocalPlayer, {
		onPositionChange = onPlayerPositionChange
	})

	DailyWindow = g_ui.displayUI("daily")
	ui = {}
	for _, id in ipairs({ 'itemsPanel', 'streakPanel', 'dailyHint' }) do
		ui[id] = DailyWindow:recursiveGetChildById(id)
	end
	for _, p in ipairs(PAGES) do
		ui[p .. 'Page'] = DailyWindow:recursiveGetChildById(p .. 'Page')
		ui[p .. 'Tab'] = DailyWindow:recursiveGetChildById(p .. 'Tab')
	end
	DailyWindow:hide()
	registerPage('daily', dailyHooks)
	selectPage('daily') -- also the "?" card (game_howitworks) of the page
	ProtocolGame.registerExtendedOpcode(OPCODE, onDailyReward)
end

function terminate()
	disconnect(g_game, {
		onGameEnd = offline
	})
	disconnect(LocalPlayer, {
		onPositionChange = onPlayerPositionChange
	})
	if waitEvent then
		removeEvent(waitEvent)
		waitEvent = nil
	end
	if TimerCheckEvent then
		removeEvent(TimerCheckEvent)
		TimerCheckEvent = nil
	end
	DailyWindow:destroy()
	DailyWindow = nil
	ui = {}
	pageHooks = {}
	ProtocolGame.unregisterExtendedOpcode(OPCODE, onDailyReward)
end

function onDailyReward(protocol, code, buffer)
	local json_status, json_data = pcall(function()
		return json.decode(buffer)
	end)

	if not json_status then
		g_logger.error("[daily reward] JSON error: " .. tostring(json_data))

		return false
	end

	local action = json_data.action
	local data = json_data.data

	if action == "OpenDailyWindow" then
		dailyData = data

		if dailyData then
			dailyData.Day = dailyData.Day + 2
			-- server midnight as a local clock instant, so the countdown follows the server day
			dailyData.ResetAt = os.time() + (tonumber(dailyData.NextIn) or 0)
		end

		CollectInfo()

		if not isRewardsOpen('daily') then
			-- O761: a page the server opened by itself at login brings no "How it works" card beside it (game_howitworks
			-- first open); the card comes the first time the player opens it
			DailyWindow.howQuiet = (dailyData and dailyData.Login == 1) or nil
			if dailyData and dailyData.Login == 1 then
				if not waitEvent then
					waitForOtherWindows()
				end
			else
				openRewards('daily', true)
			end
		end
	end
end

-- a day card's state line: the word and its token
local function setState(panel, text, color)
	panel.state:setText(text)
	panel.state:setColor(color)
	panel.state:show()
end

function CollectInfo()
	if dailyData == nil then
		return
	end

	if TimerCheckEvent then
		removeEvent(TimerCheckEvent)
	end

	TimerCheckEvent = scheduleEvent(CollectInfo, 1000)

	streakInfo()

	-- the reward wall (O929): the hint says when a missed day put the wall on day 1 (dailywall.lua)
	local W = DailyWall -- the module's own table (sandboxed: it is not in _G)
	if W and ui.dailyHint then
		ui.dailyHint:setText(W.hint(dailyData))
	end

	for i = 1, #dailyData.DAILY_REWARDS do
		local panel = ui.itemsPanel and ui.itemsPanel:getChildById("daily" .. i)
		if not panel then break end

		panel.Timer:hide()
		panel.claim:hide()
		panel.day:setColor(kit("text.primary", "#f0e4d0"))

		if dailyData.Day > 7 then
			dailyData.Day = 1
		end

		if i < dailyData.Day then
			setState(panel, tr("Claimed"), kit("success", "#5fb35a"))
		elseif i == dailyData.Day then
			panel.day:setColor(kit("accent", "#ec8233"))
			if dailyData.TakenReward == 1 then
				setState(panel, tr("Claimed"), kit("success", "#5fb35a"))
			else
				setState(panel, tr("Today"), kit("accent", "#ec8233"))
				panel.claim:show()
			end
		elseif i == dailyData.Day + 1 and dailyData.Day < 7 then
			local remainingTime = math.max(0, os.difftime(dailyData.ResetAt or os.time(), os.time()))
			local remainingHours = math.floor(remainingTime / 3600)
			local remainingMinutes = math.floor(remainingTime % 3600 / 60)
			local valuePercent = (86400 - remainingTime) / 86400 * 100

			setState(panel, tr("Locked"), kit("text.muted", "#9b8c77"))
			panel.Timer:show()
			panel.Timer:setPercent(valuePercent)
			panel.Timer:setText(string.format("%02d:%02d", remainingHours, remainingMinutes))
		else
			setState(panel, tr("Locked"), kit("text.disabled", "#5e5348"))
		end

		panel.Item:setItemId(dailyData.DAILY_REWARDS[i].ClientID)
		panel.Item:setItemCount(dailyData.DAILY_REWARDS[i].Count)
		-- the wall's bank gold and earned coins of the day (O929): a caption and the card's tooltip
		if W and panel.extra then
			panel.extra:setText(W.caption(dailyData.DAILY_REWARDS[i]))
			panel:setTooltip(W.tip(dailyData.DAILY_REWARDS[i], i))
		end

		function panel.claim.onClick()
			sendAction(OPCODE, "calim", mapClientToServerDay(dailyData.Day))
		end
	end
end

function mapClientToServerDay(clientDay)
	local map = {
		6,
		7,
		1,
		2,
		3,
		4,
		5
	}

	return map[clientDay]
end

function offline()
	if waitEvent then
		removeEvent(waitEvent)
		waitEvent = nil
	end
	if TimerCheckEvent then
		removeEvent(TimerCheckEvent)
		TimerCheckEvent = nil
	end
	-- no "closed" to a server that is gone: the window just hides
	if DailyWindow then DailyWindow:hide() end
	lastPos = nil
end

-- kept for callers of the old name (the window opened on the Daily Reward page)
function Show()
	openRewards('daily', true)
end

function onPlayerPositionChange(creature, newPos, oldPos)
	-- a jump (the placement at login, a teleport) moves the anchor; walking more than 3 tiles away closes the window
	-- while it shows the Daily Reward page (the other pages stay until closed)
	if lastPos and newPos and (not oldPos or oldPos.z ~= newPos.z
			or math.max(math.abs(oldPos.x - newPos.x), math.abs(oldPos.y - newPos.y)) > 1) then
		lastPos = newPos
		return
	end
	if isRewardsOpen('daily') and lastPos and math.max(math.abs(lastPos.x - newPos.x), math.abs(lastPos.y - newPos.y)) > 3 then
		hide()
		lastPos = nil
	end
end
