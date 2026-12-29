local infinityTowerWindow = nil
local OPCODE_INFINITY_TOWER = 214
local milestoneWidgets = {}
local cachedTowerData = nil
local skipPanel = nil       -- the tower panel (floor, monsters, countdown, Next floor now): shown only inside a run
local skipButton = nil
local leaveButton = nil     -- the panel's Leave button (towerskip.lua TowerSkip.canLeave)
local lastLeaveMs = nil
local stateAtMs = 0
local tickEvent = nil
local seasonTimerEvent = nil
local towerState = nil      -- the last {action = 'state'} of the server
local lastSkipMs = nil
local AUTO_SKIP_KEY = 'chaosTowerAutoSkip' -- global per client install
local panelDrag = nil       -- { offX, offY, fromX, fromY } while the player drags the tower panel
local panelRoot = nil       -- the parent the geometry watch is connected to

-- Milestones padrão espelhados do servidor, exibidos antes dos dados chegarem
local DEFAULT_MILESTONES = {
  { points = 60000,  items = { { id = 3043,  count = 30, name = "Gold Coin" } } },
  { points = 120000, items = { { id = 51964, count = 1,  name = "Prize" } } },
  { points = 180000, items = { { id = 63185, count = 1,  name = "Prize" } } },
  { points = 240000, items = { { id = 51956, count = 10, name = "Prize" } } },
  { points = 300000, items = { { id = 43895, count = 1,  name = "Prize" } } },
}

function init()
  -- V12 (seen in a client 2026-11-25): the panel's style lived in infinity_tower.otui, which only the tower window loads
  -- (displayUI). A character that came into a run without opening that window (a party member, a relog, a run started
  -- elsewhere) got "'TowerPanel' is not a defined style" and no floor panel or Leave button. The style is its own file now.
  g_ui.importStyle('towerpanel')
  ProtocolGame.registerExtendedOpcode(OPCODE_INFINITY_TOWER, onExtendedOpcode)

  connect(g_game, {
    onGameStart = onGameStart,
    onGameEnd = onGameEnd
  })

  bindSkipKey()
  if g_game.isOnline() then
    onGameStart()
  end
end

function terminate()
  disconnect(g_game, {
    onGameStart = onGameStart,
    onGameEnd = onGameEnd
  })

  ProtocolGame.unregisterExtendedOpcode(OPCODE_INFINITY_TOWER)
  onGameEnd()
  unbindSkipKey()
  if tickEvent then removeEvent(tickEvent); tickEvent = nil end
  if panelRoot then
    disconnect(panelRoot, { onGeometryChange = placePanel })
    panelRoot = nil
  end
  if skipPanel then
    skipPanel:destroy()
    skipPanel, skipButton, leaveButton = nil, nil, nil
  end

  if infinityTowerWindow then
    infinityTowerWindow:destroy()
    infinityTowerWindow = nil
  end

  if seasonTimerEvent then
    removeEvent(seasonTimerEvent)
    seasonTimerEvent = nil
  end
end

function onGameStart()
  towerState = nil
  updateSkipButton()
  -- a relog never happens inside a run, but ask: the server answers with the state
  local protocol = g_game.getProtocolGame()
  if protocol then protocol:sendExtendedOpcode(OPCODE_INFINITY_TOWER, '{"action":"state"}') end
end

function onGameEnd()
  cachedTowerData = nil
  towerState = nil
  hide()
  updateSkipButton()
end

-- ---- Next floor now (server: infinitytower_run.lua ChaosTowerRun.skip; pure part towerskip.lua)
function gameRoot()
  local gi = modules.game_interface
  return gi and gi.getRootPanel and gi.getRootPanel() or nil
end

local function setLabel(id, text)
  local w = skipPanel and skipPanel:getChildById(id)
  if w then
    w:setText(text or '')
    w:setVisible(text ~= nil and text ~= '')
  end
end

local function refreshPanel()
  if not skipPanel then return end
  local d = TowerSkip.panel(towerState, g_clock.millis() - stateAtMs)
  if not d then return end
  setLabel('floorLabel', tr(d.floor.key, d.floor.n))
  setLabel('clearedLabel', tr(d.cleared.key, d.cleared.n))
  setLabel('monstersLabel', d.monsters and tr(d.monsters.key, d.monsters.left, d.monsters.total) or nil)
  local timerText
  if d.timer then
    timerText = d.timer.key == 'Floor time left: %s' and tr(d.timer.key, TowerSkip.clock(d.timer.secs)) or tr(d.timer.key, d.timer.secs)
  end
  setLabel('timerLabel', timerText)
  -- O484: the whole run's clock under the floor's, red at 5 minutes or less
  setLabel('runTimerLabel', d.runTimer and tr(d.runTimer.key, TowerSkip.clock(d.runTimer.secs)) or nil)
  local runLabel = skipPanel:getChildById('runTimerLabel')
  if runLabel and d.runTimer then
    runLabel:setColor(d.runTimer.low and TowerSkip.RUN_LOW_COLOR or TowerSkip.RUN_COLOR)
  end
end

-- ---- the panel's spot: dragged by its background, saved per character (pure part towerpanelpos.lua)
local P = TowerPanelPos

local function charKey()
  local world = g_game.getWorldName and g_game.getWorldName() or nil
  return P.key(world, g_game.getCharacterName and g_game.getCharacterName() or nil)
end

local function savedNode()
  local ok, node = pcall(g_settings.getNode, P.NODE)
  return ok and type(node) == 'table' and node or {}
end

local function savePos(pos)
  local key = charKey()
  if not key then return end
  pcall(g_settings.setNode, P.NODE, P.store(savedNode(), key, pos))
  pcall(g_settings.save) -- a client that crashes or is killed keeps the spot too
end

local function anchorAt(x, y)
  skipPanel:breakAnchors()
  skipPanel:addAnchor(AnchorTop, 'parent', AnchorTop)
  skipPanel:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  skipPanel:setMarginTop(y)
  skipPanel:setMarginLeft(x)
end

local function anchorDefault()
  skipPanel:breakAnchors()
  skipPanel:addAnchor(AnchorTop, 'parent', AnchorTop)
  skipPanel:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
  skipPanel:setMarginTop(P.defaultTop(g_app and g_app.isMobile and g_app.isMobile() == true))
  skipPanel:setMarginLeft(0)
end

-- the saved spot of this character, clamped to the parent; the default place when nothing is saved
function placePanel()
  if not skipPanel or panelDrag then return end
  local parent = skipPanel:getParent()
  if not parent then return end
  local pos = P.place(P.saved(savedNode(), charKey()), skipPanel:getWidth(), skipPanel:getHeight(),
    parent:getWidth(), parent:getHeight())
  if pos then anchorAt(pos.x, pos.y) else anchorDefault() end
end

-- the buttons and the Automatic box get the width their texts need (en and pt-BR); the panel grows with them
local function fitPanelWidth()
  local box = skipPanel:getChildById('autoSkipBox')
  local ok1, bt = pcall(function() return skipButton:getTextSize().width end)
  local ok2, xt = pcall(function() return box:getTextSize().width end)
  local ok3, lt = pcall(function() return leaveButton:getTextSize().width end)
  local panelW, boxW, leaveW = P.widths(ok1 and bt or 0, ok2 and xt or 0, leaveButton and (ok3 and lt or 0) or nil)
  if box:getWidth() ~= boxW then box:setWidth(boxW) end
  if leaveButton and leaveW > 0 and leaveButton:getWidth() ~= leaveW then leaveButton:setWidth(leaveW) end
  if skipPanel:getWidth() == panelW then return false end
  skipPanel:setWidth(panelW)
  return true
end

-- O498: a press on a button of the header is the button's, never a drag (the base button keeps its release from the
-- header, so a drag begun there never ended); a drag whose button went up unheard ends at the next move
local function keptByChild(w, pos)
  local g = ChaosDragGuard
  return g ~= nil and g.onChild(w, pos) == true
end

local function dragStale()
  local g = ChaosDragGuard
  return g ~= nil and g.stale() == true
end

local onPanelRelease

local function onPanelPress(w, pos, button)
  if button ~= MouseLeftButton then return false end
  if keptByChild(w, pos) then return false end
  local parent = w:getParent()
  if not parent then return false end
  local x, y = w:getX() - parent:getX(), w:getY() - parent:getY()
  panelDrag = { offX = pos.x - w:getX(), offY = pos.y - w:getY(), fromX = x, fromY = y }
  anchorAt(x, y)
  w:grabMouse()
  return true
end

local function onPanelMove(w, pos)
  if not panelDrag then return false end
  if dragStale() then onPanelRelease(w) return false end
  local parent = w:getParent()
  local x, y = P.dragTo(pos.x, pos.y, panelDrag.offX, panelDrag.offY, parent:getX(), parent:getY(),
    w:getWidth(), w:getHeight(), parent:getWidth(), parent:getHeight())
  w:setMarginLeft(x)
  w:setMarginTop(y)
  return true
end

function onPanelRelease(w)
  if not panelDrag then return false end
  local drag = panelDrag
  panelDrag = nil
  w:ungrabMouse()
  local parent = w:getParent()
  local x, y = w:getX() - parent:getX(), w:getY() - parent:getY()
  if P.moved(drag.fromX, drag.fromY, x, y) then
    savePos({ x = x, y = y })
  else
    placePanel() -- a plain click: back to where it was (the default anchors when nothing is saved)
  end
  return true
end

-- double-click: back to the default place, the saved spot is forgotten
local function onPanelDoubleClick()
  if panelDrag then
    panelDrag = nil
    pcall(function() skipPanel:ungrabMouse() end)
  end
  savePos(nil)
  placePanel()
  return true
end

local function tickPanel()
  tickEvent = nil
  if not skipPanel or not skipPanel:isVisible() then return end
  refreshPanel()
  tickEvent = scheduleEvent(tickPanel, 250)
end

-- the window's Leave Tower shows only inside a run (audit 25: it was offered in town), Enter Tower only outside one
local function updateWindowButtons()
  if not infinityTowerWindow then return end
  local inRun = type(towerState) == 'table' and towerState.inRun == true
  local leave = infinityTowerWindow:recursiveGetChildById('leaveButton')
  if leave then leave:setVisible(inRun) end
  local enter = infinityTowerWindow:recursiveGetChildById('enterButton')
  if enter then enter:setEnabled(not inRun) end
end

function updateSkipButton()
  updateWindowButtons()
  local view = TowerSkip.view(towerState)
  if view.visible and not skipPanel then
    local root = gameRoot()
    if not root then return end
    skipPanel = g_ui.createWidget('TowerPanel', root)
    skipPanel.onMousePress = onPanelPress
    skipPanel.onMouseMove = onPanelMove
    skipPanel.onMouseRelease = onPanelRelease
    skipPanel.onDoubleClick = onPanelDoubleClick
    panelRoot = root
    connect(root, { onGeometryChange = placePanel }) -- a smaller game window pulls a saved spot back in
    skipButton = skipPanel:getChildById('skipButton')
    skipButton.onClick = function() skipFloor() end
    leaveButton = skipPanel:getChildById('leaveButton')
    if leaveButton then leaveButton.onClick = function() leaveRun() end end
    local autoBox = skipPanel:getChildById('autoSkipBox')
    autoBox:setChecked(autoSkipOn())
    autoBox.onCheckChange = function(_, checked)
      g_settings.set(AUTO_SKIP_KEY, checked)
      if checked then autoSkipCheck() end
    end
  end
  if not skipPanel then return end
  if not view.visible then
    skipPanel:hide()
    if tickEvent then removeEvent(tickEvent); tickEvent = nil end
    return
  end
  skipButton:setText(tr(view.key) .. ' (' .. TowerSkip.HOTKEY .. ')')
  skipButton:setTooltip(tr(view.tip))
  skipButton:setEnabled(view.enabled)
  local wasShown = skipPanel:isVisible()
  -- on showing: this character's spot (another one after a relog); a wider panel is clamped again
  if fitPanelWidth() or not wasShown then placePanel() end
  skipPanel:show()
  refreshPanel()
  if not tickEvent then tickEvent = scheduleEvent(tickPanel, 250) end
end

function autoSkipOn()
  local ok, v = pcall(g_settings.getBoolean, AUTO_SKIP_KEY, false)
  return ok and v == true
end

-- once per pushed state (and when the box is ticked): send the skip if the pure rule allows it
function autoSkipCheck()
  local now = g_clock.millis()
  if not g_game.isOnline() or not TowerSkip.shouldAutoSkip(towerState, autoSkipOn(), lastSkipMs, now) then return end
  local protocol = g_game.getProtocolGame()
  if protocol then
    lastSkipMs = now
    protocol:sendExtendedOpcode(OPCODE_INFINITY_TOWER, '{"action":"skip"}')
  end
end

function skipFloor()
  if not g_game.isOnline() or not TowerSkip.canPress(towerState, g_clock.millis(), lastSkipMs) then return end
  local protocol = g_game.getProtocolGame()
  if protocol then
    lastSkipMs = g_clock.millis()
    protocol:sendExtendedOpcode(OPCODE_INFINITY_TOWER, '{"action":"skip"}')
  end
end

-- the panel's Leave button: the same request as the window's Leave Tower (server ChaosTowerRun.leave)
function leaveRun()
  local now = g_clock.millis()
  if not g_game.isOnline() or not TowerSkip.canLeave(towerState, now, lastLeaveMs) then return end
  local protocol = g_game.getProtocolGame()
  if protocol then
    lastLeaveMs = now
    protocol:sendExtendedOpcode(OPCODE_INFINITY_TOWER, '{"action":"leave"}')
  end
end

function bindSkipKey()
  local root = gameRoot()
  if root then g_keyboard.bindKeyDown(TowerSkip.HOTKEY, skipFloor, root) end
end

function unbindSkipKey()
  local root = gameRoot()
  if root then pcall(g_keyboard.unbindKeyDown, TowerSkip.HOTKEY, root) end
end

function onExtendedOpcode(protocol, opcode, buffer)
  local data = json.decode(buffer)
  if not data then return end

  if data.action == "state" then
    towerState = data
    stateAtMs = g_clock.millis()
    updateSkipButton()
    autoSkipCheck()
  elseif data.action == "open" then
    cachedTowerData = data
    show(data)
  elseif data.action == "update" then
    cachedTowerData = data
    if infinityTowerWindow and infinityTowerWindow:isVisible() then
      scheduleEvent(function()
        if data.milestones then
          populateMilestones(data.milestones, data.playerPoints or 0)
        end
        if data.rankings then
          populateRankings(data.rankings)
        end
        populatePodium(data.topRewards)
        populateSeasonInfos(data)
      end, 50)
    end
  end
end

local function fixAcentos(str)
  return str:fixEncoding()
end

-- the description box shows whole lines: the scroll area's foot moves up by what is left over a whole line
-- (TowerPanelPos.wholeLines), the scroll bar steps one line. margin 6 of descriptionScroll in infinity_tower.otui.
local DESC_MARGIN = 6
local descPitch = nil

local function snapDescription()
  if not infinityTowerWindow then return end
  local frame = infinityTowerWindow:recursiveGetChildById('descriptionFrame')
  local scroll = infinityTowerWindow:recursiveGetChildById('descriptionScroll')
  if not frame or not scroll or not descPitch then return end
  local room = frame:getHeight() - 2 * DESC_MARGIN
  if room <= 0 then return end
  local fit = TowerPanelPos.wholeLines(room, descPitch)
  scroll:setMarginBottom(DESC_MARGIN + math.max(0, room - fit))
end

function setupDescription()
  local backdrop = infinityTowerWindow:recursiveGetChildById('backdrop')
  backdrop:setImageSource('/images/activities/stage/InfinityTower.png')
  local descLabel = infinityTowerWindow:recursiveGetChildById('descriptionLabel')
  if not descLabel then return end
  -- the pitch of the wrapped text: two lines less one (TowerPanelPos.linePitch; measured unwrapped: the label may have
  -- no width yet). One line alone is the glyph height, without the font's line spacing.
  pcall(descLabel.setTextWrap, descLabel, false)
  descLabel:setText('0')
  local h1 = descLabel:getTextSize().height
  descLabel:setText('0\n0')
  local h2 = descLabel:getTextSize().height
  pcall(descLabel.setTextWrap, descLabel, true)
  descPitch = TowerPanelPos.linePitch(h1, h2)
  local bar = infinityTowerWindow:recursiveGetChildById('descriptionScrollBar')
  if bar and descPitch then bar:setStep(descPitch) end
  local frame = infinityTowerWindow:recursiveGetChildById('descriptionFrame')
  if frame then
    frame.onGeometryChange = function() snapDescription() end
  end
  scheduleEvent(snapDescription, 1)

  local text = tr("Enter Tower at level 100 or higher, solo or in a group of up to 4.\n\nAll monsters on a floor appear together. Defeat them to reach the next floor. There is a boss every 10 floors and a reward every 5.\n\nEarn Tower Points and claim milestone rewards. The season's top 3 earn prize chests.")

  descLabel:parseColoredText(text, '#f0e4d0')
end

function enterTower()
  local protocol = g_game.isOnline() and g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE_INFINITY_TOWER, '{"action":"enter"}')
    hide()
  end
end

function leaveTower()
  local protocol = g_game.isOnline() and g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE_INFINITY_TOWER, '{"action":"leave"}')
    hide()
  end
end

function toggle()
  if infinityTowerWindow and infinityTowerWindow:isVisible() then
    hide()
  else
    show(cachedTowerData)
    if g_game.isOnline() then
      local protocol = g_game.getProtocolGame()
      if protocol then
        protocol:sendExtendedOpcode(OPCODE_INFINITY_TOWER, '{"action":"request"}')
      end
    end
  end
end

function showLoadingState()
  local seasonLabel = infinityTowerWindow:recursiveGetChildById('seasonLabel')
  if seasonLabel then seasonLabel:setText(tr('Current Season: --')) end
  local endLabel = infinityTowerWindow:recursiveGetChildById('seasonEndLabel')
  if endLabel then endLabel:setText(tr('Season Ends In: --')) end
  local tryLabel = infinityTowerWindow:recursiveGetChildById('nextTryLabel')
  if tryLabel then tryLabel:setText(tr('Next Try Available: --')) end
  local pointsLabel = infinityTowerWindow:recursiveGetChildById('towerPointsLabel')
  if pointsLabel then pointsLabel:setText(tr('Your Tower Points: 0')) end

  populateMilestones(DEFAULT_MILESTONES, 0)
end

function show(data)
  if not infinityTowerWindow then
    infinityTowerWindow = g_ui.displayUI('infinity_tower')
    pcall(function() modules.game_howitworks.attach(infinityTowerWindow, 'tower') end) -- game_howitworks: the ? button
    if not infinityTowerWindow then return end
    setupDescription()
    populatePodium()
  end

  local backdrop = infinityTowerWindow:recursiveGetChildById('backdrop')
  backdrop:setImageClip(rootWidget:getWidth() < 1100 and {x = 205, y = 126, width = 707, height = 316}
    or {x = 0, y = 0, width = 912, height = 442})
  updateWindowButtons()
  infinityTowerWindow:show()
  infinityTowerWindow:raise()
  infinityTowerWindow:focus()
  startShimmer()

  if data then
    -- Delay to ensure layout is calculated
    scheduleEvent(function()
      if data.milestones then
        populateMilestones(data.milestones, data.playerPoints or 0)
      end
      if data.rankings then
        populateRankings(data.rankings)
      end
      populatePodium(data.topRewards)
      populateSeasonInfos(data)
    end, 50)
  else
    scheduleEvent(showLoadingState, 50)
  end
end

function hide()
  stopShimmer()
  if seasonTimerEvent then
    removeEvent(seasonTimerEvent)
    seasonTimerEvent = nil
  end
  if infinityTowerWindow then
    infinityTowerWindow:hide()
  end
end

-- The "Top Rank Rewards" podium: the chests the top 3 get at the season end (server: infinitytower.lua, Chaos.tower
-- seasonEnd). The server sends them as topRewards {place, name, id = the chest's client id, text}; until then the
-- stock chest looks of the server config are shown (treasure chest, chest, box of the 10.98 items).
local DEFAULT_TOP_REWARDS = {
  { place = 1, name = 'Gold Tower Chest', id = 2478 },
  { place = 2, name = 'Silver Tower Chest', id = 2472 },
  { place = 3, name = 'Copper Tower Chest', id = 2469 },
}

function populatePodium(topRewards)
  if not infinityTowerWindow then return end
  local byPlace = {}
  for _, entry in ipairs(type(topRewards) == 'table' and topRewards or {}) do
    local place = type(entry) == 'table' and tonumber(entry.place)
    if place and place >= 1 and place <= 3 and place == math.floor(place) then byPlace[place] = entry end
  end
  for place = 1, 3 do
    local entry = byPlace[place] or DEFAULT_TOP_REWARDS[place]
    local contents = infinityTowerWindow:recursiveGetChildById('podiumContents' .. place)
    ChaosActivityRewards.render(contents, entry.items)
    local item = place and infinityTowerWindow:recursiveGetChildById('podiumItem' .. place)
    if item and tonumber(entry.id) then
      item:setItemId(tonumber(entry.id))
    end
    local slot = place and infinityTowerWindow:recursiveGetChildById('rewardSlot' .. place)
    if slot then
      slot:setTooltip(tostring(entry.text or entry.name or ''))
    end
  end
end

function clearMilestoneWidgets()
  for _, w in ipairs(milestoneWidgets) do
    if w and not w:isDestroyed() then
      w:destroy()
    end
  end
  milestoneWidgets = {}
end

function populateMilestones(milestones, playerPoints)
  local track = infinityTowerWindow:recursiveGetChildById('milestoneTrack')
  local progressPanel = infinityTowerWindow:recursiveGetChildById('pointsProgress')
  if not track or not progressPanel then return end

  clearMilestoneWidgets()

  local maxPoints = milestones[#milestones] and milestones[#milestones].points or 1
  local barWidth = progressPanel:getWidth()
  local barX = progressPanel:getX() - track:getX()
  local barY = progressPanel:getY() - track:getY()

  for i, milestone in ipairs(milestones) do
    local ratio = milestone.points / maxPoints
    local xPos = barX + math.floor(ratio * barWidth)

    -- White vertical divider above the bar (grows upward, does not enter the bar)
    local divider = g_ui.createWidget('UIWidget', track)
    divider:setId('milestoneDivider' .. i)
    divider:setSize({width = 2, height = 50})
    divider:setBackgroundColor('#9b8c77')
    divider:addAnchor(AnchorBottom, 'pointsProgress', AnchorTop)
    divider:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    divider:setMarginBottom(0)
    divider:setMarginLeft(xPos - 1)
    table.insert(milestoneWidgets, divider)

    -- Points label above the item slot
    local pointsStr = formatShortNumber(milestone.points)
    local pointsLbl = g_ui.createWidget('ChaosKitCaption', track)
    pointsLbl:setId('milestonePoints' .. i)
    pointsLbl:setSize({width = 50, height = 14})
    pointsLbl:setText(tr('%s pts', pointsStr))
    pointsLbl:setColor('#e3c04f')
    pointsLbl:setTextAlign(AlignCenter)
    pointsLbl:addAnchor(AnchorBottom, 'pointsProgress', AnchorTop)
    pointsLbl:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    pointsLbl:setMarginBottom(58)
    pointsLbl:setMarginLeft(xPos - 25)
    table.insert(milestoneWidgets, pointsLbl)

    -- Item slot above the bar
    local itemSlot = g_ui.createWidget('TowerRewardItem', track)
    itemSlot:setId('milestoneItem' .. i)
    itemSlot:addAnchor(AnchorBottom, 'pointsProgress', AnchorTop)
    itemSlot:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    itemSlot:setMarginBottom(12)
    itemSlot:setMarginLeft(xPos - 17)
    table.insert(milestoneWidgets, itemSlot)

    -- Set item data
    local firstItem = milestone.items and milestone.items[1]
    if firstItem then
      local itemWidget = itemSlot:getChildById('item')
      if itemWidget then
        itemWidget:setItemId(firstItem.id)
        itemWidget:setItemCount(firstItem.count)
      end
      local tooltipText = firstItem.name or 'Item'
      if firstItem.count > 1 then
        tooltipText = firstItem.count .. 'x ' .. tooltipText
      end
      itemSlot:setTooltip(tooltipText)
    end

    -- Dim if claimed
    if milestone.claimed then
      itemSlot:setOpacity(0.4)
    end

    -- Claim button below the bar
    local claimBtn = g_ui.createWidget('ChaosKitButton', track)
    claimBtn:setId('claimBtn' .. i)
    claimBtn:setWidth(56)
    claimBtn:setText(tr('Claim'))
    claimBtn:addAnchor(AnchorTop, 'pointsProgress', AnchorBottom)
    claimBtn:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    claimBtn:setMarginTop(4)
    claimBtn:setMarginLeft(xPos - 28)
    table.insert(milestoneWidgets, claimBtn)

    -- Enable/disable based on points and claimed status
    if milestone.claimed then
      claimBtn:setEnabled(false)
      claimBtn:setText(tr('Done'))
    elseif playerPoints >= milestone.points then
      claimBtn:setEnabled(true)
      claimBtn.onClick = function()
        -- Send claim request to server
        if ProtocolGame then
          local protocol = g_game.getProtocolGame()
          if protocol then
            local payload = '{"action":"claim", "milestoneIndex":' .. i .. '}'
            protocol:sendExtendedOpcode(214, payload)
          end
        end
      end
    else
      claimBtn:setEnabled(false)
    end
  end

  -- Update progress bar
  local progressBar = infinityTowerWindow:recursiveGetChildById('progressBar')
  local progressLabel = infinityTowerWindow:recursiveGetChildById('progressLabel')

  if progressBar and progressLabel then
    local percent = math.min(playerPoints / maxPoints, 1.0)
    local fillWidth = math.floor((barWidth - 6) * percent)
    progressBar:setWidth(fillWidth)
    progressLabel:setText(tr('%s / %s pts', formatShortNumber(playerPoints), formatShortNumber(maxPoints)))
    progressLabel:setTooltip(tr('%s / %s pts', comma_value(playerPoints), comma_value(maxPoints)))
  end
end

function populateRankings(rankings)
  local rankList = infinityTowerWindow:recursiveGetChildById('rankList')
  if not rankList then return end

  rankList:destroyChildren()

  if not rankings or #rankings == 0 then return end

  local rankColors = { '#e8b84a', '#a8b4c8', '#c87a3a' } -- rank.gold, rank.silver, rank.bronze

  for i, rankData in ipairs(rankings) do
    local row = g_ui.createWidget('TowerRankRow', rankList)
    if not row then break end

    local color = rankColors[i] or '#f0e4d0'

    local rankWidget = row:getChildById('rank')
    if rankWidget then
      rankWidget:setText(tostring(i))
      rankWidget:setColor(color)
    end

    local nameWidget = row:getChildById('name')
    if nameWidget then
      nameWidget:setText(rankData.name or '')
      nameWidget:setColor(color)
    end

    local floorWidget = row:getChildById('floor')
    if floorWidget then
      floorWidget:setText(formatShortNumber(rankData.floor or 0))
    end

    local timeWidget = row:getChildById('time')
    if timeWidget then
      local t = rankData.time or 0
      timeWidget:setText(string.format('%02d:%02d', math.floor(t / 60), t % 60))
    end
  end
end

-- Shimmer animation
local shimmerEvent = nil
local shimmerDirection = -1
local shimmerOpacity = 1.0

function startShimmer()
  if shimmerEvent then return end

  local function animate()
    if not infinityTowerWindow then return end
    local label = infinityTowerWindow:recursiveGetChildById('topRankLabel')
    if not label then return end

    shimmerOpacity = shimmerOpacity + (shimmerDirection * 0.03)
    if shimmerOpacity <= 0.4 then
      shimmerOpacity = 0.4
      shimmerDirection = 1
    elseif shimmerOpacity >= 1.0 then
      shimmerOpacity = 1.0
      shimmerDirection = -1
    end

    label:setOpacity(shimmerOpacity)
    shimmerEvent = scheduleEvent(animate, 50)
  end

  animate()
end

function stopShimmer()
  if shimmerEvent then
    removeEvent(shimmerEvent)
    shimmerEvent = nil
  end
end

local function formatTimeRemaining(seconds)
    if seconds <= 0 then return "Now" end
    local days = math.floor(seconds / (24 * 60 * 60))
    local hours = math.floor((seconds % (24 * 60 * 60)) / (60 * 60))
    local minutes = math.floor((seconds % (60 * 60)) / 60)
    local secs = seconds % 60
    
    if days > 0 then
        return tr("%d days, %02d:%02d:%02d", days, hours, minutes, secs)
    else
        return string.format("%02d:%02d:%02d", hours, minutes, secs)
    end
end

-- "5 Crystal Coin, 2 Orb of Upheaval" from the server's {count, name} list
local function rewardItemsText(items)
  local parts = {}
  for _, it in ipairs(items or {}) do
    parts[#parts + 1] = string.format('%d %s', it.count or 0, it.name or '?')
  end
  return table.concat(parts, ', ')
end

local function populateFloorPreview(floorRewards)
  local panel = infinityTowerWindow:recursiveGetChildById('floorPreview')
  local caption = infinityTowerWindow:recursiveGetChildById('floorPreviewCaption')
  local items = type(floorRewards) == 'table' and floorRewards.first
  items = type(items) == 'table' and items or {}
  local shown = false
  for i, slot in ipairs(panel:getChildren()) do
    local entry = type(items[i]) == 'table' and items[i] or nil
    local id, count = entry and tonumber(entry.id), entry and tonumber(entry.count)
    local visible = id and id > 0 and count and count > 0
    slot:setVisible(visible == true)
    if visible then
      local item = slot:getChildById('item')
      item:setItemId(id)
      item:setItemCount(count)
      slot:setTooltip(tostring(entry.name or ''))
      shown = true
    end
  end
  caption:setVisible(shown)
end

-- the next milestone floor of the tower and what it pays (floorRewards of the server payload, O144)
function populateNextReward(floorRewards)
  if not infinityTowerWindow then return end
  populateFloorPreview(floorRewards)
  local label = infinityTowerWindow:recursiveGetChildById('nextRewardLabel')
  if not label then return end
  if not floorRewards or not floorRewards.nextFloor then
    label:setText(tr('Next reward: --'))
    return
  end
  local lines = { tr('Next reward: floor %s', floorRewards.nextFloor) }
  local first = rewardItemsText(floorRewards.first)
  if first ~= '' then
    lines[#lines + 1] = tr('First clear this season: %s', first)
  end
  local again = rewardItemsText(floorRewards.repeatable)
  if again ~= '' then
    lines[#lines + 1] = tr('Every clear: %s', again)
  end
  label:setText(table.concat(lines, '\n'))
end

function populateSeasonInfos(data)
  if not infinityTowerWindow then return end
  populateNextReward(data.floorRewards)
  local seasonLabel = infinityTowerWindow:recursiveGetChildById('seasonLabel')
  local endLabel = infinityTowerWindow:recursiveGetChildById('seasonEndLabel')
  local tryLabel = infinityTowerWindow:recursiveGetChildById('nextTryLabel')
  local pointsLabel = infinityTowerWindow:recursiveGetChildById('towerPointsLabel')
  
  if seasonLabel then seasonLabel:setText(tr('Current Season: %s', (data.seasonNum or 1))) end
  if pointsLabel then
    pointsLabel:setText(tr('Your Tower Points: %s', formatShortNumber(data.playerPoints or 0)))
    pointsLabel:setTooltip(tr('Your Tower Points: %s', comma_value(data.playerPoints or 0)))
  end
  
  -- Clear existing timer
  if seasonTimerEvent then
    removeEvent(seasonTimerEvent)
    seasonTimerEvent = nil
  end
  
  local targetSeasonEnd = data.seasonEnd or 0
  local targetNextTry = data.nextTry or 0
  
  local function updateTimers()
      if not infinityTowerWindow or not infinityTowerWindow:isVisible() then
          seasonTimerEvent = nil
          return
      end
      
      local now = os.time()
      if endLabel then
          local remainEnd = targetSeasonEnd - now
          if targetSeasonEnd <= 0 then
              endLabel:setText(tr('Season Ends In: Coming soon'))
          elseif remainEnd > 0 then
              endLabel:setText(tr('Season Ends In: %s', formatTimeRemaining(remainEnd)))
          else
              endLabel:setText(tr("Season Ends In: Finished"))
          end
      end
      
      if tryLabel then
          local remainTry = targetNextTry - now
          if remainTry > 0 then
              tryLabel:setText(tr('Next Try Available: %s', formatTimeRemaining(remainTry)))
          else
              tryLabel:setText(tr("Next Try Available: Ready Now!"))
          end
      end
      
      seasonTimerEvent = scheduleEvent(updateTimers, 1000)
  end
  
  updateTimers()
end

-- for game_chaosmusic (O408): the HUD shows while the player is in a tower run
function getState()
  return { hud = skipPanel ~= nil and skipPanel:isVisible() or false }
end
