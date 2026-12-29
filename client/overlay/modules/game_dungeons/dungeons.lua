local CODE = 109

local window = nil
local windowButton = nil
local killCounter = nil
local challengeNotifi = nil

local Dungeons = {}
local selectedDungeonId = nil
local selectedDifficulty = 1
local queueTime = 0
local timerEvent = nil
local timeLeft = 0
local timeLeftEvent = nil
local bossUnlocked = false
local counterBase = 170 -- the kill counter's height without the mechanism's line
local MECH_ROW = 34 -- a line of up to two rows
local bossNeed = 85 -- percent of the run's monsters that unlock the boss (the server's `need` in "start")

local pendingDifficulty = nil
local difficultyUpdateTimer = nil
local lastDifficultyId = nil

local pendingInitialDungeonId = nil
local pendingDungeonId = nil
local dungeonUpdateTimer = nil
local isApplyingDungeon = false
local selectionCooldownActive = false
local queuedSelection = nil
local selectionCooldownEnds = 0
local cooldownHint = nil
local selectionCooldownEvent = nil
local currentUI = {}

-- the card rail (O555)
local Entries = {} -- the "list" payload: {id, title, level, boss, queue}
local cards = {} -- [dungeon id] = its card widget
local railFilter = 'all' -- 'all' or a DungeonsView group key
local railSignature = nil -- the group of every dungeon (the rail is rebuilt when it changes)
local CARD_GAP = 8
local GROUP_GAP = 16 -- DungeonGroup margin-right
local ART_CLIP = { x = 408, y = 0, width = 148, height = 100 } -- DungeonCardArt image-clip
local ART_CLIP_MOBILE = { x = 423, y = 19, width = 120, height = 62 }
local railWidthBuilt = nil -- the rail width the cards were fitted to (a new width fits them again)
local sideTab = 1
local layoutKey = 'full' -- DungeonsView.LAYOUTS: the sizes the window has now (a short screen: smaller ones)
local rootHooked = nil -- the root widget whose resize picks the layout again

local function isMobileUI()
  return g_app ~= nil and g_app.isMobile ~= nil and g_app.isMobile() and true or false
end

local function ui(id)
  return window and window:recursiveGetChildById(id) or nil
end

local function playerLevel()
  local player = g_game.getLocalPlayer and g_game.getLocalPlayer() or nil
  return player and player.getLevel and player:getLevel() or nil
end

local function infoOf(id)
  return Dungeons[id]
end

function init()
  connect(
    g_game,
    {
      onGameStart = create,
      onGameEnd = destroy
    }
  )
  connect(LocalPlayer, { onLevelChange = onPlayerLevelChange })

  ProtocolGame.registerExtendedOpcode(CODE, onExtendedOpcode)

  if g_game.isOnline() then
    create()
  end
end

function terminate()
  disconnect(
    g_game,
    {
      onGameStart = create,
      onGameEnd = destroy
    }
  )
  disconnect(LocalPlayer, { onLevelChange = onPlayerLevelChange })

  ProtocolGame.unregisterExtendedOpcode(CODE, onExtendedOpcode)

  destroy()
end

-- the chosen dungeon shows page 1 (art header, difficulty tiles, requirements) or page 2 (the Loot and Ranking tabs).
-- Phone only before UI revamp batch 10; now on every screen, the window is 960 wide (audit H9)
local MOBILE_PAGES = {
  { 'infoPanel' },
  { 'sidePanel' }
}

function setMobilePage(n)
  if not window then return end
  for page, ids in ipairs(MOBILE_PAGES) do
    for _, id in ipairs(ids) do
      local w = ui(id)
      if w then w:setVisible(page == n) end
    end
  end
  local a, b = ui('pageInfoTab'), ui('pageLootTab')
  if a then a:setChecked(n == 1) end
  if b then b:setChecked(n == 2) end
end

-- the Loot / Ranking tabs of the right panel (1 = loot and challenges, 2 = the two rank tables)
function showSideTab(n)
  if not window then return end
  sideTab = n == 2 and 2 or 1
  local loot, rank = ui('lootPage'), ui('rankPage')
  if loot then loot:setVisible(sideTab == 1) end
  if rank then rank:setVisible(sideTab == 2) end
  local a, b = ui('lootTab'), ui('rankTab')
  if a then a:setChecked(sideTab == 1) end
  if b then b:setChecked(sideTab == 2) end
end

-- the kill counter's default spot (V11, 2026-11-25): bottom left of the map, or just above the floating chat and the
-- hotbar when they cover that corner (DungeonsView.counterSpot). A spot the player chose (game_hudmove) stays.
function placeKillCounter()
  if not killCounter then return end
  if ChaosHudMove and ChaosHudMove.isMoved and ChaosHudMove.isMoved(killCounter) then return end
  local map = modules.game_interface.getMapPanel()
  if not map then return end
  local avoid = {}
  for _, name in ipairs({ 'ChaosFloatChat', 'ChaosHotbar' }) do
    local m = rawget(_G, name)
    local ok, r = pcall(function() return m and m.getRect and m.getRect() end)
    if ok and r then avoid[#avoid + 1] = r end
  end
  local spot = DungeonsView.counterSpot(map:getRect(), killCounter:getWidth(), killCounter:getHeight(), avoid)
  killCounter:breakAnchors()
  killCounter:addAnchor(AnchorBottom, 'parent', AnchorBottom)
  killCounter:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  killCounter:setMarginBottom(spot.bottom)
  killCounter:setMarginLeft(spot.left)
end

-- the quest tracker of game_goals hides while the kill counter shows: both want the left edge of the map (V35)
function goalsTrackerAside(on)
  local goals = modules.game_goals
  if goals and goals.setHiddenBy then pcall(goals.setHiddenBy, 'dungeon', on) end
end

function onChatMoved()
  if killCounter and killCounter:isVisible() then addEvent(placeKillCounter) end
end

function create()
  if window then return end
  window = g_ui.displayUI("dungeons")
  pcall(function() modules.game_howitworks.attach(window, 'dungeons') end) -- game_howitworks: the ? button
  window:hide()
  windowButton = modules.client_topmenu.addRightGameToggleButton("dungeonsButton", tr("Dungeons Finder"), "/images/topbuttons/dungeon", toggle)
  windowButton:setOn(false)

  setMobilePage(1)
  showSideTab(1)
  hookRailWheel()
  layoutKey = 'full'
  local root = g_ui.getRootWidget and g_ui.getRootWidget() or nil
  if root then
    connect(root, { onGeometryChange = onRootResize })
    rootHooked = root
  end

  killCounter = g_ui.loadUI("killcounter", modules.game_interface.getMapPanel())
  killCounter:hide()
  -- movable, spot saved per character, double-click back (game_hudmove); its default spot keeps clear of the
  -- floating chat and the hotbar (placeKillCounter)
  if ChaosHudMove then
    ChaosHudMove.attach(killCounter, 'dungeonKillCounter', { otui = '/modules/game_dungeons/killcounter',
      onDefault = function() placeKillCounter() end })
  end
  local fc = rawget(_G, 'ChaosFloatChat')
  if fc and fc.subscribe then fc.subscribe(onChatMoved) end

  challengeNotifi = g_ui.loadUI("challenge", modules.game_interface.getMapPanel())
  g_effects.fadeOut(challengeNotifi, 1)

  local protocolGame = g_game.getProtocolGame()
  if protocolGame then
    protocolGame:sendExtendedOpcode(CODE, json.encode({action = "fetch"}))
  end
end

function destroy()
  if windowButton then
    windowButton:destroy()
    windowButton = nil
  end

  if window then
    if timerEvent then
      removeEvent(timerEvent)
    end
    timerEvent = nil
    selectedDungeonId = nil
    selectedDifficulty = 1
    queueTime = 0
    Dungeons = {}
    Entries = {}
    cards = {}
    railFilter = 'all'
    railSignature = nil

    if timeLeftEvent then
      removeEvent(timeLeftEvent)
    end
    timeLeftEvent = nil
    timeLeft = 0

    if rootHooked then
      pcall(disconnect, rootHooked, { onGeometryChange = onRootResize })
      rootHooked = nil
    end
    window:destroy()
    window = nil
    layoutKey = 'full'
  end

  if killCounter then
    local fc = rawget(_G, 'ChaosFloatChat')
    if fc and fc.unsubscribe then fc.unsubscribe(onChatMoved) end
    if ChaosHudMove then ChaosHudMove.detach(killCounter) end
    killCounter:destroy()
    killCounter = nil
    goalsTrackerAside(false)
  end

  if challengeNotifi then
    challengeNotifi:destroy()
    challengeNotifi = nil
  end

  pendingDifficulty = nil
  if difficultyUpdateTimer then
    removeEvent(difficultyUpdateTimer)
    difficultyUpdateTimer = nil
  end
  lastDifficultyId = nil
  pendingDungeonId = nil
  if dungeonUpdateTimer then
    removeEvent(dungeonUpdateTimer)
    dungeonUpdateTimer = nil
  end
  isApplyingDungeon = false
  currentUI = {}
end

function safeRecursiveGet(parent, id)
  if not parent then return nil end
  return parent:recursiveGetChildById(id)
end

function onExtendedOpcode(protocol, code, buffer)
  if not g_game.isOnline() then
    return
  end
  local json_status, json_data =
    pcall(
    function()
      return json.decode(buffer)
    end
  )

  if not json_status then
    g_logger.error("[Dungeons] JSON error: " .. json_data)
    return false
  end

  local action = json_data.action
  local data = json_data.data

  if action == "list" then
    onDungeonsList(data)
  elseif action == "dungeon" then
    onDungeonData(data)
  elseif action == "solo" then
    onSoloRunners(data)
  elseif action == "group" then
    onGroupRunners(data)
  elseif action == "queue" then
    onDungeonQueue(data)
  elseif action == "prepare" then
    onDungeonPrepare()
  elseif action == "start" then
    onDungeonStart(data)
  elseif action == "finish" then
    onDungeonFinish(data)
  elseif action == "objective" then
    onDungeonObjective(data)
  elseif action == "killed" then
    onDungeonKilled(data)
  elseif action == "mech" then
    onDungeonMech(data)
  elseif action == "queueUpdate" then
    onDungeonQueueUpdate(data)
  elseif action == "difficulty" then
    onDungeonDifficulty(data)
  elseif action == "challenge" then
    onChallengeCompleted(data)
  elseif action == "stopQueue" then
    onStopQueue()
  elseif action == "open" then
    -- the dungeon entry tile was stepped on
    show()
    if windowButton then
      windowButton:setOn(true)
    end
  end
end

local function chipText(text)
  return ' ' .. tostring(text) .. ' '
end

-- one card: the picture slice of the dungeon, the boss, the group tag, name, level and queue
local function fillCard(card, entry, groupKey)
  local info = Dungeons[entry.id]
  local art = card:getChildById('art')
  if art then art:setImageSource(bannerFor(DungeonsView.bannerTitle(info or entry))) end
  local boss = card:getChildById('boss')
  if boss and entry.boss then boss:setOutfit(entry.boss) end
  card:getChildById('group'):setText(chipText(DungeonsView.groupTag(groupKey)))
  -- a long name ends in '..' inside the card instead of being cut at its edge (seen in a client 2026-11-25:
  -- "Master of the Element"); the whole name is the tooltip
  -- the name of a narrow card takes the smaller font before it is cut (DungeonsView.fitTitle); the caller sets the card's
  -- width first, so the name is fitted to the card it is drawn on
  local title = card:getChildById('title')
  local full = entry.title or ''
  -- a name too long for one line takes two lines of the caption font; the level then moves into the group chip and its
  -- line folds away, so the card keeps its height (UI audit 21)
  local fit = DungeonsView.titleLines(full, card:getWidth() - 14, function(t, f)
    title:setFont(f)
    title:setText(t)
    return title:getTextSize().width
  end)
  local two = #fit.lines > 1
  title:setFont(fit.font)
  title:setText(table.concat(fit.lines, '\n'))
  title:setHeight(two and 26 or 14)
  title:setTooltip(full)
  local level = card:getChildById('level')
  level:setText(two and '' or DungeonsView.levelText(entry.level))
  level:setHeight(two and 0 or 12)
  level:setMarginTop(two and 0 or 2)
  if two then
    card:getChildById('group'):setText(chipText(DungeonsView.groupTag(groupKey) .. ' ' .. DungeonsView.levelText(entry.level)))
  end
  card.dungeonId = entry.id
end

-- the parts of a card that change while the window is open: queue, best difficulty, the level veil
local function refreshCard(id)
  local card = cards[id]
  if not card then return end
  local entry
  for _, e in ipairs(Entries) do
    if e.id == id then entry = e break end
  end
  if not entry then return end
  local players = DungeonsView.queuePlayers(entry.queue)
  local queue = card:getChildById('queue')
  queue:setText(DungeonsView.queueText(players))
  queue:setColor(DungeonsView.queueTone(players))

  local info = Dungeons[id]
  local party = card:getChildById('party')
  local partyReq = info and info.req and info.req.party or nil
  if partyReq ~= nil and not isMobileUI() and DungeonsView.cardOps(layoutKey).partyLine then
    party:setText(tr('Party:') .. ' ' .. tostring(partyReq))
    party:setVisible(true)
  else
    party:setVisible(false)
  end

  local best = card:getChildById('best')
  local bestText = info and DungeonsView.bestText(info.difficulty, info.weekly) or nil
  best:setText(bestText and chipText(bestText) or '')
  best:setVisible(bestText ~= nil)

  local veil = card:getChildById('lock')
  local lockText = DungeonsView.lockText(entry.level, playerLevel())
  if lockText then
    veil:getChildById('lockText'):setText(lockText)
    veil:setVisible(true)
  else
    veil:setVisible(false)
  end
end

local function refreshAllCards()
  for id in pairs(cards) do refreshCard(id) end
end

-- the level limit of the boss chest: a chip beside the requirements, red while the character is above it
local function applyChestNotice(dungeon)
  local chip = ui('reqChest')
  if not chip then return end
  local text, above = DungeonsView.chestNotice(dungeon and dungeon.chestUpTo, playerLevel())
  chip:setText(text and chipText(text) or '')
  chip:setColor(above and '#f07a66' or '#f0e4d0')
  chip:setVisible(text ~= nil)
end

function onPlayerLevelChange()
  refreshAllCards()
  refreshQueueStatus()
  applyChestNotice(Dungeons[selectedDungeonId])
end

local function markSelected(dungeonId)
  for id, card in pairs(cards) do
    card:setChecked(id == dungeonId)
  end
end

-- sideways wheel on the rail (the base scroll area only moves up and down)
function hookRailWheel()
  local rail, bar = ui('dungeonsRail'), ui('dungeonsRailScroll')
  if not rail or not bar then return end
  rail.onMouseWheel = function(self, mousePos, direction)
    if bar.getValue and bar.setValue then
      local step = 80
      bar:setValue(bar:getValue() + (direction == MouseWheelUp and -step or step))
    end
    return true
  end
  -- a new rail width (the window fitted to the screen) fits the cards again
  rail.onGeometryChange = function(self, oldRect, newRect)
    if not newRect or newRect.width == railWidthBuilt or self:getChildCount() == 0 then return end
    scheduleEvent(function() if window and rebuildRail then rebuildRail() end end, 0)
  end
end

local function groupsNow()
  return DungeonsView.arrange(Entries, infoOf, railFilter)
end

local function signatureNow()
  local parts = {}
  for _, e in ipairs(Entries) do
    local info = Dungeons[e.id]
    parts[#parts + 1] = e.id .. ':' .. DungeonsView.groupOf(e.level, info and info.weekly or nil)
  end
  table.sort(parts)
  return table.concat(parts, ',')
end

-- the cards of every group of the current filter, new
function rebuildRail()
  local rail = ui('dungeonsRail')
  if not rail then return end
  rail:destroyChildren()
  cards = {}
  local mobile = isMobileUI()
  local fullWidth = mobile and 128 or 156
  -- a short screen: smaller cards (DungeonsView.cardOps; the phone has its $mobile rules)
  local sizes = not mobile and layoutKey ~= 'full' and DungeonsView.cardOps(layoutKey) or nil
  local artFull = mobile and ART_CLIP_MOBILE or (sizes and sizes.artClip) or ART_CLIP
  local groups = groupsNow()
  local counts = {}
  for i, group in ipairs(groups) do counts[i] = #group.items end
  -- every group in view when the cards nearly fit, else the view ends on a whole card (DungeonsView.snapCardWidth): the
  -- art cut to the narrower card
  local cardWidth = DungeonsView.snapCardWidth(rail:getWidth(), counts, CARD_GAP, GROUP_GAP, fullWidth)
  local clip = cardWidth ~= fullWidth and DungeonsView.artClip(artFull, cardWidth) or (sizes and artFull) or nil
  railWidthBuilt = rail:getWidth()
  for _, group in ipairs(groups) do
    local box = g_ui.createWidget('DungeonGroup', rail)
    box:setWidth(DungeonsView.groupWidth(#group.items, cardWidth, CARD_GAP))
    box:getChildById('heading'):setText(group.title)
    local row = box:getChildById('row')
    if sizes then
      box:setHeight(sizes.group)
      row:setMarginTop(sizes.rowMargin)
    end
    for _, entry in ipairs(group.items) do
      local card = g_ui.createWidget('DungeonCard', row)
      card:setId('dungeon' .. entry.id)
      cards[entry.id] = card
      if sizes then
        card:setHeight(sizes.card)
        card:getChildById('art'):setHeight(sizes.art)
        card:getChildById('scrim'):setHeight(sizes.scrim)
        card:getChildById('boss'):setSize({ width = sizes.boss, height = sizes.boss })
      end
      if clip then card:setWidth(cardWidth) end -- before fillCard: the name is fitted to this width
      fillCard(card, entry, group.key)
      if clip then -- after fillCard: its picture is set first
        local art = card:getChildById('art')
        if art then art:setImageClip(clip) end
      end
      card.onMouseRelease = function(self, mousePos, button)
        if button ~= MouseLeftButton or not self:containsPoint(mousePos) or not self:isEnabled() then return false end
        doSelection(entry.id)
        return true
      end
    end
  end
  railSignature = signatureNow()
  refreshAllCards()
  markSelected(selectedDungeonId)
  local bar = ui('dungeonsRailScroll')
  if bar and bar.setValue then bar:setValue(0) end
end

-- ---------------------------------------------------------------- short screens (DungeonsView.LAYOUTS)
-- the sizes of a layout on the window's widgets; `full` puts the .otui sizes back
local function applyLayout(key)
  if not window then return end
  for _, op in ipairs(DungeonsView.windowOps(key)) do
    local w = ui(op.id)
    if w then
      if op.height then w:setHeight(op.height) end
      if op.marginTop then w:setMarginTop(op.marginTop) end
      if op.marginBottom then w:setMarginBottom(op.marginBottom) end
      if op.visible ~= nil then w:setVisible(op.visible) end
      if op.imageClip then w:setImageClip(op.imageClip) end
    end
  end
  local tiles = DungeonsView.tileOps(key)
  local box = ui('difficulties')
  for _, tile in ipairs(box and box:getChildren() or {}) do
    tile:setHeight(tiles.height)
    local icon = tile:getChildByIndex(1) -- DifficultyIcon: the info text hangs under it
    if icon then
      icon:setVisible(tiles.icon.visible)
      icon:setHeight(tiles.icon.height)
      icon:setMarginTop(tiles.icon.marginTop)
    end
  end
  window:setHeight(DungeonsView.LAYOUTS[key].window)
  window:setWidth(DungeonsView.LAYOUTS[key].width)
  layoutKey = key
  local rail = ui('dungeonsRail')
  if rail and rail:getChildCount() > 0 then rebuildRail() end
  refreshAllCards()
end

-- the layout the screen has room for: the window's parent (the root) less the menu bar. A phone keeps its $mobile rules.
function fitScreen()
  if not window or isMobileUI() then return end
  local root = window:getParent() or (g_ui.getRootWidget and g_ui.getRootWidget())
  if not root then return end
  local barBottom
  local ok, bar = pcall(function() return root:recursiveGetChildById('chaosMenuBar') end)
  if ok and bar and bar:isVisible() then
    local r = bar:getRect()
    barBottom = r.y + r.height
  end
  local key = DungeonsView.layoutFor(root:getHeight(), barBottom)
  if key ~= layoutKey then applyLayout(key) end
end

-- the screen changed size: a window that shows takes the layout of the new height now (before client_chaos_screenfit
-- fits and places it again on its queued event); a hidden one when it opens
function onRootResize()
  if window and window:isVisible() then fitScreen() end
end

-- the filter chips: All and every group that has a card (hidden when there is only one group)
local function buildFilters()
  local panel = ui('filters')
  if not panel then return end
  panel:destroyChildren()
  local filters = DungeonsView.filters(Entries, infoOf)
  local valid = false
  for _, f in ipairs(filters) do
    if f.key == railFilter then valid = true end
  end
  if not valid then railFilter = 'all' end
  for _, f in ipairs(filters) do
    local chip = g_ui.createWidget('DungeonFilterChip', panel)
    chip:setId('filter_' .. f.key)
    chip:setText(f.title)
    chip:setWidth(chip:getTextSize().width + 28)
    chip:setChecked(f.key == railFilter)
    chip.onClick = function() setFilter(f.key) end
  end
  panel:setVisible(#filters > 2)
end

function setFilter(key)
  if railFilter == key then return end
  railFilter = key
  local panel = ui('filters')
  if panel then
    for i = 1, panel:getChildCount() do
      local chip = panel:getChildByIndex(i)
      local id = chip and chip:getId()
      if id then chip:setChecked(id == 'filter_' .. key) end
    end
  end
  rebuildRail()
  local id = DungeonsView.pick(groupsNow(), selectedDungeonId)
  if id and id ~= selectedDungeonId then
    doSelection(id)
  end
end

-- the chosen card scrolls into view
local function showCard(id)
  local rail, card = ui('dungeonsRail'), cards[id]
  if rail and card and rail.ensureChildVisible then
    pcall(function() rail:ensureChildVisible(card) end)
  end
end

function onDungeonsList(data)
  if not window or type(data) ~= 'table' then return end
  Entries = {}
  for _, d in ipairs(data) do
    Entries[#Entries + 1] = d
  end
  buildFilters()
  rebuildRail()
  local id = DungeonsView.pick(groupsNow(), selectedDungeonId)
  if id then
    if Dungeons[id] then
      selectDungeon(id)
    else
      pendingInitialDungeonId = id
    end
  end
end

-- the requirements: a chip per number that applies, the quests, the items
local function applyRequirementsUI(dungeon)
  if not dungeon then return end
  local req = dungeon.req or {}

  local function chip(id, caption, value)
    local w = ui(id)
    if not w then return end
    if value ~= nil then
      w:setText(chipText(caption .. ' ' .. tostring(value)))
      w:setVisible(true)
    else
      w:setText('')
      w:setVisible(false)
    end
  end
  local function number(v)
    return type(v) == 'number' and formatShortNumber(v) or v
  end
  chip('reqLevel', tr('Level:'), number(req.level))
  chip('reqParty', tr('Party:'), number(req.party))
  chip('reqILvl', tr('Item Level:'), number(req.iLvl))
  chip('reqGold', tr('Gold:'), number(req.gold))
  local gold = ui('reqGold')
  if gold and req.gold then gold:setTooltip(comma_value(req.gold)) end

  local quests = ui('quests')
  if quests then
    if type(req.quests) == 'table' and #req.quests > 0 then
      quests:setText(tr('Quests') .. ': ' .. table.concat(req.quests, ', ') .. '.')
      quests:setVisible(true)
    else
      quests:setText('')
      quests:setVisible(false)
    end
  end

  local items = ui('items')
  if items then
    local any = false
    if type(req.items) == 'table' then
      for i = 1, 6 do
        local slot = items:getChildByIndex(i)
        local reqItem = req.items[i]
        if slot then
          if reqItem then
            slot:setItemId(reqItem.clientId)
            slot:setItemCount(reqItem.count)
            any = true
          else
            slot:setItem(nil)
          end
        end
      end
    end
    items:setVisible(any)
  end
end

-- the chosen dungeon's header: title on the picture, the chips under it
local function applyHeader(dungeonId)
  local dungeon, entry = Dungeons[dungeonId], nil
  for _, e in ipairs(Entries) do
    if e.id == dungeonId then entry = e break end
  end
  local banner, title = ui('banner'), ui('bannerTitle')
  if banner then banner:setImageSource(bannerFor(DungeonsView.bannerTitle(dungeon or entry))) end
  if title then title:setText((dungeon and dungeon.title) or (entry and entry.title) or '') end
  local chips = DungeonsView.headerChips(entry, dungeon, playerLevel())
  local level, queue, best = ui('chipLevel'), ui('chipQueue'), ui('chipBest')
  if level then
    level:setText(chipText(chips.level))
    level:setColor(chips.levelTone == 'red' and '#f07a66' or '#f0e4d0')
  end
  if queue then
    queue:setText(chipText(chips.queue))
    queue:setColor(chips.queueTone)
  end
  if best then
    best:setText(chips.best and chipText(chips.best) or '')
    best:setVisible(chips.best ~= nil)
  end
end

function refreshQueueStatus()
  local status = currentUI.queueStatus or ui('queueStatus')
  local dungeon = Dungeons[selectedDungeonId]
  if not status or not dungeon then return end
  local players = DungeonsView.queuePlayers(dungeon.queue)
  local lockText = DungeonsView.lockText(dungeon.req and dungeon.req.level, playerLevel())
  if lockText then
    status:setText(lockText)
    status:setColor('#f07a66')
  else
    status:setText(DungeonsView.queueShort(players))
    status:setColor(DungeonsView.queueTone(players))
  end
end

function onDungeonData(data)
  if type(data) ~= "table" then
    g_logger.error("[Dungeons] onDungeonData: expected table, got " .. type(data))
    return
  end

  if not data.id then
    local function shallowDump(t)
      if type(t) ~= "table" then return tostring(t) end
      local parts = {}
      for k, _ in pairs(t) do
        table.insert(parts, tostring(k))
      end
      return "keys(" .. table.concat(parts, ",") .. ")"
    end
    g_logger.error("[Dungeons] onDungeonData: missing id in payload: " .. shallowDump(data))
    return
  end

  local previous = Dungeons[data.id]
  if previous then
    data.solo = data.solo or previous.solo -- the rank tables come in their own messages
    data.group = data.group or previous.group
  end
  Dungeons[data.id] = data
  if window and #Entries > 0 then
    if railSignature ~= signatureNow() then
      -- a Weekly Challenge payload moves its card to its own group
      buildFilters()
      rebuildRail()
    else
      refreshCard(data.id)
    end
  end
  if selectedDungeonId == data.id and window then
    applyDifficultyTexts(data)
    applyDifficultyLocks(data)
    applyChallenges(data)
    applyHeader(data.id)
    applyChestNotice(data)
    refreshQueueStatus()
  end

  if pendingInitialDungeonId == data.id then
    selectDungeon(data.id)
    pendingInitialDungeonId = nil
  end
end

-- new rank rows of the dungeon and difficulty on show (a pending difficulty change draws its own)
local function redrawRanks(dungeonId, difficulty)
  if window and selectedDungeonId == dungeonId and lastDifficultyId == difficulty then
    drawRanks(Dungeons[dungeonId], difficulty)
  end
end

function onSoloRunners(data)
  local dungeonId = data.id
  local difficulty = data.diff
  local dungeon = Dungeons[dungeonId]
  if not dungeon then return end
  dungeon.solo = dungeon.solo or {}
  dungeon.solo[difficulty] = data.top
  redrawRanks(dungeonId, difficulty)
end

function onGroupRunners(data)
  local dungeonId = data.id
  local difficulty = data.diff
  local dungeon = Dungeons[dungeonId]
  if not dungeon then return end
  dungeon.group = dungeon.group or {}
  dungeon.group[difficulty] = data.top
  redrawRanks(dungeonId, difficulty)
end

function setDungeonMenuInteractable(enabled)
  for id, card in pairs(cards) do
    if enabled then
      card:enable()
    else
      card:disable()
    end
  end
  if enabled then refreshAllCards() end
end

function startSelectionCooldown()
  selectionCooldownActive = true
  selectionCooldownEnds = os.time() + 2
  setDungeonMenuInteractable(false)
  scheduleEvent(function()
    selectionCooldownActive = false
    setDungeonMenuInteractable(true)
    if queuedSelection and queuedSelection ~= selectedDungeonId then
      local pending = queuedSelection
      queuedSelection = nil
      doSelection(pending)
    end
  end, 2000)
end

function beginSelectionCooldown()
  if selectionCooldownEvent then
    removeEvent(selectionCooldownEvent)
    selectionCooldownEvent = nil
  end

  selectionCooldownActive = true
  selectionCooldownEnds = os.time() + 2

  setDungeonMenuInteractable(false)

  selectionCooldownEvent = scheduleEvent(function()
    selectionCooldownEvent = nil
    if not window then return end

    selectionCooldownActive = false
    setDungeonMenuInteractable(true)

    if queuedSelection and queuedSelection ~= selectedDungeonId then
      local pending = queuedSelection
      queuedSelection = nil
      doSelection(pending)
    end
  end, 2000)
end

function doSelection(dungeonId)
  if selectedDungeonId == dungeonId or isApplyingDungeon then return end

  if selectionCooldownActive then
    queuedSelection = dungeonId
    return
  end

  isApplyingDungeon = true

  -- no cooldown after a selection: picking a dungeon only redraws this window (no request), and the 2 s lock made the
  -- list feel slow (beta 2026-10-20)
  local ok, err = xpcall(function()
    selectDungeon(dungeonId)
  end, debug.traceback)

  if not ok then
    g_logger.error("doSelection error: " .. err)
    selectionCooldownActive = false
    if selectionCooldownEvent then
      removeEvent(selectionCooldownEvent)
      selectionCooldownEvent = nil
    end
    setDungeonMenuInteractable(true)
    queuedSelection = nil
  end

  isApplyingDungeon = false
end

-- banner art: DungeonsView.bannerFor (dungeonsview.lua)
function bannerFor(title)
  return DungeonsView.bannerFor(title, function(path) return g_resources.fileExists(path) end)
end

-- the six panel texts: the dungeon's own health curves when the server sent them, else the table's
function applyDifficultyTexts(dungeon)
  local panel = currentUI.difficultiesPanel
  if not panel then return end
  for i = 1, 6 do
    local button = panel:getChildByIndex(i)
    local info = button and button:getChildById("info")
    if info then
      info:setText(DungeonsView.panelText(i, dungeon and dungeon.health))
    end
  end
end

-- the tiles of the difficulties the character has not unlocked (the Weekly Challenge runs at difficulty 1 only)
function applyDifficultyLocks(dungeon)
  if not currentUI.difficultiesPanel then return end
  for i = 2, 6 do
    local diffWidget = currentUI.difficultiesPanel:getChildByIndex(i)
    if diffWidget then
      if dungeon.difficulty < i or dungeon.weekly then
        diffWidget:disable()
        diffWidget:getChildById("lockBg"):show()
        diffWidget:getChildById("lockImg"):show()
      else
        diffWidget:enable()
        diffWidget:getChildById("lockBg"):hide()
        diffWidget:getChildById("lockImg"):hide()
      end
    end
  end
end

function applyChallenges(dungeon)
  if currentUI.challengesPanel then
    currentUI.challengesPanel:destroyChildren()
    local weeklyTitle = DungeonsView.weeklyTitle(dungeon.weekly)
    if weeklyTitle then
      local widget = g_ui.createWidget("ChallengePanel", currentUI.challengesPanel)
      widget:setText(weeklyTitle)
      widget:getChildById("checkbox"):hide()
      widget:getChildById("description"):setText(DungeonsView.weeklyText(dungeon.weekly))
    end
    for i = 1, #dungeon.challenges do
      local challenge = dungeon.challenges[i]
      local widget = g_ui.createWidget("ChallengePanel", currentUI.challengesPanel)
      -- the server sends English names and lines; tr gives the pt-BR ones (seen in a client 2026-11-25)
      widget:setText(tr('%s (%s Points)', tr(challenge.title or ''), formatShortNumber(challenge.points)))
      widget:getChildById("checkbox"):setChecked(challenge.completed)
      widget:getChildById("description"):setText(tr(challenge.desc or ''))
    end
  end
end

-- the Solo and Group tables of the difficulty shown
function drawRanks(dungeon, diff)
  local soloTable = currentUI.soloTable or window:recursiveGetChildById("soloTable")
  local groupTable = currentUI.groupTable or window:recursiveGetChildById("groupTable")
  if soloTable then
    soloTable:clearData()
    if dungeon.solo and dungeon.solo[diff] then
      for i, runner in ipairs(dungeon.solo[diff]) do
        if runner.self then
          soloTable:addRow(
            {
              {text = runner.self},
              {text = runner.name},
              {text = MsToShortTime(runner.time)}
            },
            nil,
            "#5c93d9"
          )
        else
          soloTable:addRow(
            {
              {text = i},
              {text = runner.name},
              {text = MsToShortTime(runner.time)}
            }
          )
        end
      end
    end
  end

  if groupTable then
    groupTable:clearData()
    if dungeon.group and dungeon.group[diff] then
      for i, group in ipairs(dungeon.group[diff]) do
        local names = select(2, string.gsub(group.name, "\n", ""))
        local height = names * 21
        if names == 1 then
          height = height + 8
        end
        if group.self then
          groupTable:addRow(
            {
              {text = group.self},
              {text = group.name},
              {text = MsToShortTime(group.time)}
            },
            height,
            "#5c93d9"
          )
        else
          groupTable:addRow(
            {
              {text = i},
              {text = group.name},
              {text = MsToShortTime(group.time)}
            },
            height
          )
        end
      end
    end
  end
end

function selectDungeon(dungeonId)
  local dungeon = Dungeons[dungeonId]
  if not dungeon or not window then return end
  if selectedDungeonId == dungeonId then return end

  selectedDungeonId = dungeonId
  markSelected(dungeonId)
  showCard(dungeonId)

  currentUI.difficultiesPanel = ui("difficulties")
  currentUI.requirementsPanel = ui("requirements")
  currentUI.bossLootPanel = ui("bossLoot")
  currentUI.queueStatus = ui("queueStatus")
  currentUI.queueTime = ui("queueTime")
  currentUI.queueWaiting = ui("queueWaiting")
  currentUI.challengesPanel = ui("challenges")
  currentUI.soloTable = ui("soloTable")
  currentUI.groupTable = ui("groupTable")

  applyHeader(dungeonId)
  applyDifficultyTexts(dungeon)

  -- the tile that is lit is the difficulty a Join sends: the hardest the character has unlocked (the Weekly Challenge
  -- runs at difficulty 1 only, server weekly_challenge_config.lua)
  local wanted = dungeon.weekly and 1 or math.max(1, math.min(6, tonumber(dungeon.difficulty) or 1))
  lastDifficultyId = nil
  if currentUI.difficultiesPanel then
    applyDifficultyLocks(dungeon)
    local tile = currentUI.difficultiesPanel:getChildByIndex(wanted)
    if tile then currentUI.difficultiesPanel:focusChild(tile) end
  end

  applyRequirementsUI(dungeon)
  applyChestNotice(dungeon)

  if currentUI.bossLootPanel then
    for i = 1, 28 do
      local slot = currentUI.bossLootPanel:getChildByIndex(i)
      if dungeon.loot[i] then
        local loot = dungeon.loot[i]
        slot:setItemId(loot.clientId)
        slot:setItemCount(loot.count)
        -- its name on hover, "Where to find" on a right click (game_itemfinder)
        local name = type(loot.name) == 'string' and loot.name ~= '' and loot.name or nil
        if name and (tonumber(loot.count) or 1) > 1 then name = string.format('%dx %s', loot.count, name) end
        slot:setTooltip(name or '')
        slot.lootClientId = loot.clientId
      else
        slot:setItem(nil)
        slot:setTooltip('')
        slot.lootClientId = nil
      end
      local finder = modules.game_itemfinder
      if finder and finder.attach then
        finder.attach(slot, function() return slot.lootClientId end)
      end
    end
  end

  refreshQueueStatus()
  if currentUI.queueTime then
    currentUI.queueTime:setText(SecondsToShortTime(dungeon.queue.estimated / 1000))
  end
  if currentUI.queueWaiting and not timerEvent then
    currentUI.queueWaiting:setText("00:00:00")
  end

  applyChallenges(dungeon)

  onDifficultyFocus(wanted, true)
end

function onDifficultyFocus(difficultyId, focused)
  if not focused then return end
  if selectedDifficulty == difficultyId and lastDifficultyId == difficultyId then
    return
  end

  pendingDifficulty = difficultyId
  if difficultyUpdateTimer then
    removeEvent(difficultyUpdateTimer)
    difficultyUpdateTimer = nil
  end

  difficultyUpdateTimer = scheduleEvent(function()
    difficultyUpdateTimer = nil
    local diff = pendingDifficulty
    pendingDifficulty = nil
    if not diff then return end
    if lastDifficultyId == diff then return end

    selectedDifficulty = diff
    lastDifficultyId = diff
    local dungeon = Dungeons[selectedDungeonId]
    if not dungeon then return end

    drawRanks(dungeon, diff)
  end, 50)
end

function joinQueue()
  local protocolGame = g_game.getProtocolGame()
  if protocolGame then
    protocolGame:sendExtendedOpcode(CODE, json.encode({action = "queue", data = {id = selectedDungeonId, difficulty = selectedDifficulty}}))
  end
end

function onDungeonQueue(data)
  if not window then return end
  local queueWaiting = safeRecursiveGet(window, "queueWaiting")
  if queueWaiting then queueWaiting:setText("00:00:00") end
  queueTime = 0

  local queueDungeon = safeRecursiveGet(window, "queueDungeon")
  local queueButton = safeRecursiveGet(window, "queueButton")
  if not queueDungeon or not queueButton then return end

  if data.joined then
    queueButton:setText(tr("Leave"))
    local dungeon = Dungeons[data.id]
    if dungeon then
      queueDungeon:setText(dungeon.title)
    end
    if timerEvent then removeEvent(timerEvent) end
    timerEvent = scheduleEvent(queueTimer, 1000)
  else
    queueButton:setText(tr("Join"))
    queueDungeon:setText("------")
    if timerEvent then
      removeEvent(timerEvent)
      timerEvent = nil
    end
  end
end

function onStopQueue()
  if not window then return end
  local queueWaiting = safeRecursiveGet(window, "queueWaiting")
  if queueWaiting then queueWaiting:setText("00:00:00") end
  queueTime = 0

  local queueDungeon = safeRecursiveGet(window, "queueDungeon")
  local queueButton = safeRecursiveGet(window, "queueButton")
  if queueButton then queueButton:setText(tr("Join")) end
  if queueDungeon then queueDungeon:setText("------") end
  if timerEvent then
    removeEvent(timerEvent)
    timerEvent = nil
  end
end

function queueTimer()
  if not window then return end
  local queueWaiting = safeRecursiveGet(window, "queueWaiting")
  queueTime = queueTime + 1
  if queueWaiting then
    queueWaiting:setText(SecondsToShortTime(queueTime))
  end
  if timerEvent then removeEvent(timerEvent) end
  timerEvent = scheduleEvent(queueTimer, 1000)
end

function onDungeonPrepare()
  onStopQueue()
  if window:isVisible() then
    toggle()
  end
end

function onDungeonStart(data)
  if not window then return end
  local queueWaiting = safeRecursiveGet(window, "queueWaiting")
  if queueWaiting then queueWaiting:setText("00:00:00") end
  queueTime = 0

  local queueDungeon = safeRecursiveGet(window, "queueDungeon")
  local queueButton = safeRecursiveGet(window, "queueButton")
  if queueButton then queueButton:setText(tr("Join")) end
  if queueDungeon then queueDungeon:setText("------") end
  if timerEvent then
    removeEvent(timerEvent)
    timerEvent = nil
  end

  if not killCounter then return end
  killCounter:show()
  goalsTrackerAside(true)

  local bonusObjectives = killCounter:getChildById("bonusObjectives")
  if bonusObjectives then
    for i = bonusObjectives:getChildCount(), 2, -1 do
      bonusObjectives:getChildByIndex(i):destroy()
    end
    if data.objectives then
      local h = 16
      for _, obj in ipairs(data.objectives) do
        local w = g_ui.createWidget("ObjectiveCheckBox", bonusObjectives)
        w:addAnchor(AnchorTop, "prev", AnchorBottom)
        w:setMarginTop(5)
        w:setText(obj)
        h = h + 25
      end
      bonusObjectives:setHeight(h)
      bonusObjectives:setMarginTop(5)
      counterBase = 170 + h
    else
      bonusObjectives:setHeight(0)
      bonusObjectives:setMarginTop(0)
      counterBase = 170
    end
  end

  killCounter:getChildById("label"):setText("0%")
  killCounter:getChildById("bar"):setWidth(0)
  local mainObjective = killCounter:getChildById("mainObjective")
  bossNeed = tonumber(data.need) or 85
  bossUnlocked = false
  mainObjective:setText(tr('Kill %d%% of the monsters to unlock %s', bossNeed, (data.boss or "")))
  mainObjective:setChecked(false)
  local bossObjective = killCounter:getChildById("bossObjective")
  bossObjective:setText(tr('Kill %s', (data.boss or "")))
  bossObjective:setEnabled(false)
  bossObjective:setChecked(false)
  onDungeonMech(data.mech)
  killCounter:getChildById("monstersLeft"):setText(tr('Monsters remaining %s', (data.left or 0)))
  killCounter:getChildById("timeLeft"):setText(tr('Time left %s', MsToShortTime(data.duration or 0)))

  timeLeft = data.duration or 0
  if timeLeftEvent then removeEvent(timeLeftEvent) end
  timeLeftEvent = scheduleEvent(doTimeLeft, 100)
  placeKillCounter()
  addEvent(placeKillCounter) -- again after the layout pass: the objectives' wrapped height
end

-- the mechanism on the way to the boss (O1173): its line, how far it is, or no line at all
function onDungeonMech(mech)
  local box = killCounter and killCounter:getChildById("mechObjective")
  if not box then return end
  local on = type(mech) == 'table' and type(mech.text) == 'string'
  box:setVisible(on)
  box:setMarginTop(on and 5 or 0)
  killCounter:setHeight(counterBase + (on and MECH_ROW or 0))
  box:setText(on and DungeonsView.mechText(mech) or '')
  if not on then
    box:setHeight(0)
  end
  box:setChecked(on and (tonumber(mech.done) or 0) >= (tonumber(mech.need) or 1))
end

function doTimeLeft()
  timeLeft = timeLeft - 100
  killCounter:getChildById("timeLeft"):setText(tr('Time left %s', MsToShortTime(timeLeft)))
  if timeLeft > 0 then
    timeLeftEvent = scheduleEvent(doTimeLeft, 100)
  end
end

function onDungeonFinish(data)
  killCounter:hide()
  goalsTrackerAside(false)
  if timeLeftEvent then
    removeEvent(timeLeftEvent)
  end
end

function onDungeonObjective(data)
  local bonusObjectives = killCounter:getChildById("bonusObjectives")
  local objWidget = bonusObjectives:getChildByIndex(data.id + 1)
  objWidget:setChecked(data.finished)
end

function onDungeonKilled(data)
  local bar = killCounter:getChildById("bar")
  local bossObjective = killCounter:getChildById("bossObjective")
  if data.percent then
   local percent = math.min(100, data.percent)
        local maxWidth = 270  
        local maxHeight = 50  
        local newWidth = maxWidth * (percent / 100)
        local newHeight = maxHeight
        bar:setWidth(newWidth)
        bar:setHeight(newHeight)
    if not bossUnlocked then
      killCounter:getChildById("label"):setText(math.min(100, data.percent) .. "%")
    end
    if data.unlocked and not bossUnlocked then
      bossUnlocked = true
      killCounter:getChildById("mainObjective"):setChecked(true)
      killCounter:getChildById("label"):setText(tr("Boss unlocked!"))
      bossObjective:setEnabled(true)
	  local textWidget = challengeNotifi:getChildById("text")
  textWidget:setText(tr("Boss unlocked!"))
  challengeNotifi:setWidth(math.max(263, 96 + textWidget:getTextSize().width))
  -- the map panel starts above the window: a fixed margin put this over the top edge
  if ChaosHudMove then ChaosHudMove.under(challengeNotifi, { 'chaosMenuBar' }) end
  g_effects.fadeIn(challengeNotifi, 250)
  scheduleEvent(
    function()
      if challengeNotifi then
        g_effects.fadeOut(challengeNotifi, 250)
      end
    end,
    3000
  )
    end
  elseif data.boss then
    bossObjective:setChecked(true)
	local textWidget = challengeNotifi:getChildById("text")
  textWidget:setText(tr("You completed the dungeon!"))
  challengeNotifi:setWidth(math.max(263, 96 + textWidget:getTextSize().width))
  -- the map panel starts above the window: a fixed margin put this over the top edge
  if ChaosHudMove then ChaosHudMove.under(challengeNotifi, { 'chaosMenuBar' }) end
  g_effects.fadeIn(challengeNotifi, 250)
  scheduleEvent(
    function()
      if challengeNotifi then
        g_effects.fadeOut(challengeNotifi, 250)
      end
    end,
    3000
  )
  end
  if data.left then
    killCounter:getChildById("monstersLeft"):setText(tr('Monsters Alive: %s', data.left))
  end
end

function onDungeonDifficulty(data)
  local dungeon = Dungeons[data.id]
  if dungeon then
    dungeon.difficulty = data.difficulty
    refreshCard(data.id)
    if selectedDungeonId and selectedDungeonId == data.id and window then
      applyDifficultyLocks(dungeon)
      applyHeader(data.id)
    end
  end
end

function onDungeonQueueUpdate(data)
  local dungeon = Dungeons[data.id]
  if dungeon then
    if type(dungeon.queue) ~= 'table' then dungeon.queue = {} end
    dungeon.queue.players = data.queue
    dungeon.queue.estimated = data.estimated
  end
  for _, entry in ipairs(Entries) do
    if entry.id == data.id then entry.queue = data.queue end
  end
  refreshCard(data.id)

  if selectedDungeonId == data.id then
    refreshQueueStatus()
    applyHeader(data.id)
    if currentUI.queueTime and Dungeons[data.id] then
      currentUI.queueTime:setText(SecondsToShortTime(Dungeons[data.id].queue.estimated / 1000))
    end
  end
end

function onChallengeCompleted(data)
  local textWidget = challengeNotifi:getChildById("text")
  textWidget:setText(tr('%s challenge completed!', data))
  challengeNotifi:setWidth(math.max(263, 96 + textWidget:getTextSize().width))
  -- the map panel starts above the window: a fixed margin put this over the top edge
  if ChaosHudMove then ChaosHudMove.under(challengeNotifi, { 'chaosMenuBar' }) end
  g_effects.fadeIn(challengeNotifi, 250)
  scheduleEvent(
    function()
      if challengeNotifi then
        g_effects.fadeOut(challengeNotifi, 250)
      end
    end,
    3000
  )
end

function getKillCounter()
  return killCounter
end

function toggle()
  if not window then
    return
  end
  if windowButton:isOn() then
    hide()
    windowButton:setOn(false)
  else
    show()
    windowButton:setOn(true)
  end
end

function show()
  if not window or not windowButton then
    return
  end
  -- the chosen dungeon stays chosen; the first card when none is
  local id = DungeonsView.pick(groupsNow(), selectedDungeonId)
  if id and id ~= selectedDungeonId and Dungeons[id] then
    selectDungeon(id)
  end
  -- a short screen: the smaller sizes before it shows, so the window fit finds it whole (DungeonsView.layoutFor)
  fitScreen()
  refreshAllCards()
  refreshQueueStatus()
  window:show()
  window:raise()
  window:focus()
end

function hide()
  if not window then
    return
  end
  window:hide()
end

function comma_value(amount)
  local formatted, k = amount, 0
  while true do
    formatted, k = string.gsub(formatted, "^(-?%d+)(%d%d%d)", "%1.%2")
    if (k == 0) then
      break
    end
  end
  return formatted
end

function SecondsToShortTime(seconds)
  if seconds <= 0 then
    return "00:00:00"
  else
    local hours = string.format("%02.f", math.floor(seconds / 3600))
    local mins = string.format("%02.f", math.floor(seconds / 60 - (hours * 60)))
    local secs = string.format("%02.f", math.floor(seconds - hours * 3600 - mins * 60))
    return hours .. ":" .. mins .. ":" .. secs
  end
end

function MsToShortTime(ms)
  if ms <= 0 then
    return "00:00.000"
  else
    local mins = string.format("%02.f", math.floor(ms / 1000 / 60))
    local secs = string.format("%02.f", math.floor(ms / 1000 % 60))
    local millis = string.format("%d", (ms % 1000) / 100)
    return mins .. ":" .. secs .. "." .. millis
  end
end

-- for game_chaosmusic (O408): the HUD shows while the player is in a dungeon run
function getState()
  return { hud = killCounter ~= nil and killCounter:isVisible() or false }
end
