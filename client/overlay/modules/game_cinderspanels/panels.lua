-- Desktop side panels. Both are non-modal and keep the playfield interactive.
local active = {}
local hosted
local timer
local width, inside = 384, 360
local INV_HEAD = 380
local DOLL_PITCH = 88
local DOLL_X = math.floor((inside - (2 * DOLL_PITCH + 44)) / 2)
local top, bag
local function dockApi()
  local m = modules and modules.game_chaosdock
  local d = m and (rawget(m, 'ChaosDock') or m) or nil
  if d and type(d.isEnabled) == 'function' and d.isEnabled() and type(d.openTab) == 'function' and type(d.close) == 'function' then
    return d
  end
  return nil
end
local function place(parent, style, x, y, w, h)
  local a = g_ui.createWidget(style, parent)
  a:setWidth(w)
  a:setHeight(h)
  a:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  a:addAnchor(AnchorTop, 'parent', AnchorTop)
  a:setMarginLeft(x)
  a:setMarginTop(y)
  return a
end

local function label(p, text, x, y, w, align, color, style)
  local a = place(p, style or 'ChaosKitLabel', x, y, w, 22)
  a:setTextAlign(align or AlignLeftCenter)
  a:setText(text)
  if color then a:setColor(color) end
  a:setPhantom(true)
  return a
end

local function button(p, text, x, y, w, fn, style)
  local a = place(p, style or 'ChaosKitButton', x, y, w, 28)
  a:setText(text)
  a.onClick = fn
  return a
end

local function icon(p, path, x, y, size)
  local a = place(p, 'UIWidget', x, y, size, size)
  a:setImageSource('/images/chaos/' .. path)
  a:setPhantom(true)
end

local function stopTimerIfIdle()
  if not next(active) and not hosted and timer then removeEvent(timer) timer = nil end
end

local function dismiss(k, keepCover)
  if not active[k] then return end
  active[k].window:destroy()
  active[k] = nil
  if not keepCover and ChaosRightPanel then ChaosRightPanel.refreshWindowCover() end
  stopTimerIfIdle()
end

function closeAll(keepCover)
  dismiss('C', keepCover)
  dismiss('I', keepCover)
  local dock = dockApi()
  if dock and dock.isOpen and dock.isOpen() then dock.close(keepCover) end
  detachInventory()
end

local function launch(entry)
  closeAll(true)
  local ok = top.runRaw(entry)
  if ChaosRightPanel then ChaosRightPanel.refreshWindowCover() end
  return ok
end

local function pair(p, y, left, right)
  for i, v in ipairs({left, right}) do
    button(p, v[1], (i - 1) * 184, y, 176, function() launch(v[2]) end,
      i == 1 and 'ChaosKitPrimaryButton' or 'ChaosKitButton')
  end
end

local amber, muted = '#ec8233', '#b5a68e'
local function sheet(p, h)
  local player = g_game.getLocalPlayer()
  local classes = modules.client_chaos_charselect.CharSelectCore
  local v = player:getVocation()
  place(p, 'ChaosKitCard', 0, 0, inside, 82)
  local emblem = place(p, 'UIWidget', 12, 10, 60, 60)
  emblem:setImageSource(classes.iconPath(v))
  icon(p, 'kit/portrait_ring', 10, 8, 64)
  label(p, player:getName(), 88, 11, 255, nil, nil, 'ChaosKitDisplay')
  local level = label(p, '', 88, 33, 255, nil, muted)
  local xp = place(p, 'ChaosKitXpBar', 88, 58, 252, 9)
  local bars = {}
  for i, spec in ipairs({{tr('Health'), 'Health'}, {tr('Mana'), 'Mana'}}) do
    local y = 91 + 36 * (i - 1)
    label(p, spec[1], 6, y, 126)
    bars[i] = { value = label(p, '', 136, y, 216, AlignRightCenter),
      bar = place(p, 'ChaosKit' .. spec[2] .. 'Bar', 6, y + 21, 346, 10) }
  end
  local tab, tabs, rows = 1, {}, {}
  local function refresh(a)
    level:setText(classes.classText(v) .. '   /   ' .. tr('Level') .. ' ' .. a:getLevel())
    xp:setPercent(a:getLevelPercent())
    local function meter(b, current, maximum)
      b.value:setText(current .. ' / ' .. maximum)
      b.bar:setPercent(100 * current / math.max(1, maximum))
    end
    meter(bars[1], a:getHealth(), a:getMaxHealth())
    meter(bars[2], a:getMana(), a:getMaxMana())
    local stamina = a:getStamina()
    local values
    if tab == 1 then
      values = {{tr('Experience'), a:getExperience()}, {tr('Level progress'), a:getLevelPercent() .. '%'},
        {tr('Magic Level'), a:getMagicLevel()}, {tr('Speed'), a:getSpeed()}, {tr('Capacity'), a:getFreeCapacity()},
        {tr('Stamina'), string.format('%d:%02d', math.floor(stamina / 60), stamina % 60)}, {tr('Soul'), a:getSoul()}}
    else
      values = {}
      for i, name in ipairs({tr('Fist Fighting'), tr('Club Fighting'), tr('Sword Fighting'), tr('Axe Fighting'),
          tr('Distance Fighting'), tr('Shielding'), tr('Fishing')}) do
        values[i] = {name, a:getSkillLevel(i - 1)}
      end
    end
    for i, r in ipairs(rows) do
      r.name:setText(values[i][1])
      r.value:setText(tostring(values[i][2]))
    end
  end
  for i, name in ipairs({tr('Attributes'), tr('Skills')}) do
    tabs[i] = button(p, name, (i - 1) * 182, 175, 178, function()
      tab = i
      for j, b in ipairs(tabs) do b:setChecked(j == tab) end
      refresh(player)
    end, 'ChaosKitTab')
    tabs[i]:setChecked(i == tab)
  end
  place(p, 'ChaosKitPanel', 0, 207, inside, h - 254)
  local pitch = math.floor((h - 264) / 7)
  for i = 1, 7 do
    local y = 212 + (i - 1) * pitch
    if i > 1 then place(p, 'ChaosKitSeparator', 12, y, 336, 1) end
    y = y + math.floor((pitch - 22) / 2)
    rows[i] = {name = label(p, '', 17, y, 186, nil, muted),
      value = label(p, '', 204, y, 138, AlignRightCenter, '#f0e4d0', 'ChaosKitHeading')}
  end
  pair(p, h - 36, {tr('Passive Tree') .. (shortcut('P') and '   [' .. shortcut('P') .. ']' or ''), 'Passive Tree'}, {tr('Character Info'), 'Character Info'})
  return refresh
end

local function inventory(p, h)
  local gear, cells = {}, {}
  local core = bag.BagPanelCore
  local rawW = p.getWidth and p:getWidth()
  local pw = tonumber(rawW) or inside
  local ox = math.max(0, math.floor((pw - inside) / 2))
  place(p, 'ChaosKitCard', ox, 0, inside, 244)
  for row, slots in ipairs(core.EQUIP_ROWS) do
    for col, id in ipairs(slots) do
      if id > 0 then
        -- a tight doll in the middle of the card (owner 2026-12-17: the old 108 px pitch left a blank strip
        -- between the columns)
        local x, y = ox + DOLL_X + (col - 1) * DOLL_PITCH, 8 + (row - 1) * 57
        local w = place(p, 'BagPanelCell', x, y, 44, 44)
        gear[id] = w
        label(p, tr(core.SLOT_NAMES[id]), x + 22 - DOLL_PITCH / 2, y + 39, DOLL_PITCH, AlignCenter, muted, 'ChaosKitCaption')
      end
    end
  end
  local name = label(p, '', ox + 5, 250, 210, nil, nil, 'ChaosKitHeading')
  local count = label(p, '', ox + 214, 250, 140, AlignRightCenter, amber)
  local rows = math.max(2, math.floor((h - INV_HEAD) / 36))
  local n, page, last = rows * 10, 0, nil
  for i = 0, n - 1 do
    cells[i + 1] = place(p, 'BagPanelCell', ox + 1 + (i % 10) * 36, 274 + math.floor(i / 10) * 36, 34, 34)
  end
  local prev, forward, number, action, tidy, lootView
  local backpack = button(p, tr('Backpack'), ox, h - 34, 176, function() bag.selectPage('main') end)
  local purse = button(p, tr('Purse'), ox + 184, h - 34, 176, function() bag.selectPage('purse') end)
  purse:setId('inventoryPurse')
  local order = {'loot', 'orbs', 'keys', 'gems', 'runes'}
  local titles = {loot='Loot Bag', orbs='Orbs Pouch', keys='Rift Key Pouch', gems='Gem Pouch', runes='Rune Bag'}
  local icons, iconIds = {}, {}
  for _, kind in ipairs(order) do
    local w = place(p, 'BagPanelPage', ox, h - 37, 34, 34)
    w:setId('inventoryTab_' .. kind)
    w:setTooltip(tr(titles[kind]))
    w.onMouseRelease = function(_, _, mouse)
      if mouse ~= MouseLeftButton then return false end
      local tab = bag.desktopTabs()[kind]
      if tab then bag.selectPage(tab.key) end
      return true
    end
    -- an item dragged from the backpack onto the pouch goes into it (O1196: the icon took no drop, and the pouch's page hides the backpack)
    w.onDrop = function(_, dropped)
      local tab = bag.desktopTabs()[kind]
      return tab ~= nil and bag.dropOnPage ~= nil and bag.dropOnPage(tab.key, dropped)
    end
    icons[kind] = w
  end
  local function refreshTabs(key)
    local tabs = bag.desktopTabs()
    local x, title = inside, nil
    for i = #order, 1, -1 do
      local kind = order[i]
      local t, w = tabs[kind], icons[kind]
      w:setVisible(t ~= nil)
      if t then
        x = x - 34
        w:setMarginLeft(ox + x)
        if iconIds[kind] ~= t.id then w:setItemId(t.id) iconIds[kind] = t.id end
        local chosen = kind == 'loot' and key == 'loot' or key == t.key
        w:setBorderColor(chosen and amber or '#584531')
        if chosen then title = tr(titles[kind]) end
        x = x - 3
      end
    end
    local span = math.floor((x - 8) / 2)
    backpack:setWidth(span)
    purse:setMarginLeft(ox + span + 8)
    purse:setWidth(span)
    backpack:setColor(key == 'main' and amber or '#f0e4d0')
    purse:setColor(key == 'purse' and amber or '#f0e4d0')
    return title
  end
  local details = place(p, 'ChaosKitCard', ox, h - 100, inside, 26)
  -- the card's padding is 8 and it is 26 high: the labels of 22 start at -6 to stand 2 px inside its edges (at 2 they
  -- stood on the bottom edge, UI tour 2026-12-22)
  local weight = label(details, '', 0, -6, 176, nil, muted)
  local money = label(details, '', 188, -6, 152, AlignRightCenter, '#e3c04f')
  local function refresh(a)
    for id, w in pairs(gear) do bag.updateGearSlot(w, a, id) end
    local c, key, loot = bag.currentBag()
    local title = refreshTabs(key)
    lootView = loot
    -- by id and page key: a loot sends the same bag again as a new object, and the page turned to stays (O1213)
    local shown = c and c:getId() .. '/' .. tostring(key)
    if shown ~= last then page, last = 0, shown end
    local cap = c and c:getCapacity() or 0
    local pages = math.max(1, math.ceil(cap / n))
    page = math.max(0, math.min(pages - 1, page))
    if loot then page, pages = loot.page, loot.pages end
    action:setEnabled(loot ~= nil or (c ~= nil and key ~= 'purse'))
    action:setText(loot and tr('Pouch settings') or tr('Sort'))
    action:setWidth(loot and 176 or 84)
    tidy:setVisible(not loot)
    details:setVisible(h - 100 >= 274 + math.min(rows, math.ceil(cap / 10)) * 36)
    weight:setText(tr('Capacity') .. '   ' .. a:getFreeCapacity())
    money:setText(bag.goldText())
    name:setText(title or (key == 'purse' and tr('Purse')) or (c and c:getName()) or tr('Backpack'))
    count:setText(loot and tostring(loot.size) or ((c and c:getItemsCount() or 0) .. ' / ' .. cap))
    number:setText((page + 1) .. ' / ' .. pages)
    prev:setEnabled(page > 0)
    forward:setEnabled(page + 1 < pages)
    for j, w in ipairs(cells) do
      local index = (loot and loot.first or page * n) + j - 1
      local visible = index < cap and (not loot or j <= loot.count)
      w:setVisible(visible)
      if visible then bag.updateBagSlot(w, c, index) end
    end
  end
  local function move(delta)
    if lootView then bag.lootArrow(delta) else page = page + delta end
    refresh(g_game.getLocalPlayer())
  end
  prev = button(p, '<', ox, h - 68, 36, function() move(-1) end)
  number = label(p, '', ox + 38, h - 65, 74, AlignCenter)
  forward = button(p, '>', ox + 114, h - 68, 36, function() move(1) end)
  action = button(p, tr('Sort'), ox + 184, h - 68, 84, function()
    if lootView then modules.game_pouches.showSettings() else bag.sort() end
  end)
  -- O1196: the orbs, gems, keys and runes of the backpack into their pouches (the server moves them)
  tidy = button(p, tr('Organize'), ox + 276, h - 68, 84, function()
    if modules.game_pouches and modules.game_pouches.organize then modules.game_pouches.organize() end
  end)
  tidy:setId('inventoryOrganize')
  tidy:setTooltip(tr('Sends the orbs, gems, keys and runes of your backpack to their pouches.'))
  return refresh
end

-- Shortcuts work at every supported desktop resolution. Only the side-by-side
-- layout needs room; below it one panel replaces the other.
local function desktop()
  return g_game.isOnline() and not g_app.isMobile()
end

local function wide()
  return rootWidget:getWidth() >= 1080 and rootWidget:getHeight() >= 600
end

local last

local function dockOpen()
  local dock = dockApi()
  return dock and dock.isOpen and dock.isOpen() and dock or nil
end

-- keepCover: the caller opens the replacement next, so the minimap stays hidden.
local function closeOther(k, keepCover)
  if k == 'C' then
    dismiss('I', keepCover)
    local dock = dockOpen()
    if dock then dock.close(keepCover) end
  else
    dismiss('C', keepCover)
  end
end

-- Never consume a movement, action-bar or classic hotkey.
local function taken(combo)
  local bar = modules.game_actionbar
  return KeyBinds:hotkeyIsUsed(combo) or (bar and bar.isHotkeyUsed and
    (bar.isHotkeyUsed(combo) or bar.isHotkeyUsed(combo, true)))
end

function shortcut(key)
  if not taken(key) then return key end
  local fallback = 'Shift+' .. key
  if not taken(fallback) then return fallback end
end

local function panelHeight()
  return math.min(666, math.max(540, rootWidget:getHeight() - 120))
end

local function tick()
  if not desktop() then return closeAll() end
  if not wide() and active.C and (active.I or dockOpen()) then closeOther(last or 'C') end
  local rebuild = {}
  for k, a in pairs(active) do
    if a.window:getHeight() ~= panelHeight() then
      rebuild[#rebuild + 1] = k
    else
      a.refresh(g_game.getLocalPlayer())
    end
  end
  for _, k in ipairs(rebuild) do
    if active[k].window:getHeight() ~= panelHeight() then
      dismiss(k)
      toggle(k)
    end
  end
  if hosted and hosted.widget and not hosted.widget:isDestroyed() then
    local rawH = hosted.parent and hosted.parent.getHeight and hosted.parent:getHeight()
    local pw = tonumber(rawH) or hosted.height
    local wantH = inventoryHeight(pw)
    if wantH ~= hosted.height and pw >= 200 then
      attachInventory(hosted.parent, pw)
    else
      hosted.refresh(g_game.getLocalPlayer())
    end
  end
end

-- The dock hosts the 50-slot inventory only beside the character sheet.
function isDesktop() return desktop() and wide() end

function inventoryHeight(availH)
  availH = tonumber(availH) or 560
  local rows = math.min(5, math.max(2, math.floor((availH - INV_HEAD) / 36)))
  return INV_HEAD + rows * 36
end

function detachInventory()
  if not hosted then return end
  if hosted.widget and not hosted.widget:isDestroyed() then hosted.widget:destroy() end
  hosted = nil
  stopTimerIfIdle()
end

function attachInventory(parent, height)
  detachInventory()
  if not parent then return nil end
  local rawH = parent.getHeight and parent:getHeight()
  local h = inventoryHeight(tonumber(height) or tonumber(rawH) or 560)
  local w = g_ui.createWidget('UIWidget', parent)
  w:setId('cindersInventory')
  local rawW = parent.getWidth and parent:getWidth()
  local pw = tonumber(rawW) or inside
  w:setWidth(pw)
  w:setHeight(h)
  w:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  w:addAnchor(AnchorTop, 'parent', AnchorTop)
  w:addAnchor(AnchorRight, 'parent', AnchorRight)
  local refresh = inventory(w, h)
  hosted = { widget = w, parent = parent, height = h, refresh = refresh }
  refresh(g_game.getLocalPlayer())
  if not timer then timer = cycleEvent(tick, 300) end
  return w
end

function isOpen(k)
  if k == 'I' and hosted and hosted.widget and not hosted.widget:isDestroyed() and hosted.widget:isVisible() then
    return true
  end
  return active[k] ~= nil
end

-- A vendor owns the right side, a conversation the left. Do not send
-- "bye" or discard a typed answer when a shortcut would cover either.
function occupied(k)
  local m = k == 'C' and modules.game_npctalk or modules.game_npctradewindow
  local w = m and m.getWindow and m.getWindow()
  return w and not w:isDestroyed() and w:isVisible() or false
end

function releaseInventory()
  dismiss('I')
end

-- another window opens on the left (client_chaos_screenfit)
function releaseSheet()
  dismiss('C')
end

function toggle(k)
  if not desktop() then return false end
  if k == 'I' then
    if occupied('I') then return true end
    local dock = dockApi()
    if dock then
      dismiss('I', true)
      if dock.isOpen() and dock.currentTab and dock.currentTab() == 'equip' then
        dock.close()
      else
        if not wide() then closeOther('I', true) end
        last = 'I'
        dock.openTab('equip')
      end
      return true
    end
  end
  if active[k] then dismiss(k) return true end
  if occupied(k) then return true end
  if k == 'I' and modules.game_chaosdock and modules.game_chaosdock.closeDock then modules.game_chaosdock.closeDock() end
  if not wide() then closeOther(k, true) end
  last = k
  local fit = modules.client_chaos_screenfit
  if fit and fit.sideOpened then fit.sideOpened(k == 'C' and 'left' or 'right', width) end
  local p = g_ui.createWidget('ChaosKitWindow', rootWidget)
  local height = panelHeight()
  p:setId(k == 'C' and 'cindersSheet' or 'cindersInventory')
  p:setWidth(width)
  p:setHeight(height)
  p:setDraggable(false)
  p:setFocusable(false)
  local edge = k == 'C' and AnchorLeft or AnchorRight
  p:addAnchor(edge, 'parent', edge)
  p:addAnchor(AnchorTop, 'parent', AnchorTop)
  p:setMarginTop(0)
  local hint = shortcut(k)
  p:setText((k == 'C' and tr('Character') or tr('Inventory')) .. (hint and '     [ ' .. hint .. ' ]' or ''))
  g_ui.createWidget('ChaosKitCloseButton', p).onClick = function() dismiss(k) end
  active[k] = {window = p, refresh = (k == 'C' and sheet or inventory)(p, height - 55)}
  if ChaosRightPanel then ChaosRightPanel.refreshWindowCover() end
  active[k].refresh(g_game.getLocalPlayer())
  if not timer then timer = cycleEvent(tick, 300) end
  return true
end

function route(text)
  if text == 'Inventory' then return toggle('I') end
  if text == 'Character Info' then return toggle('C') end
  local dock = dockApi()
  if dock and dock.handles and dock.handles(text) then
    dismiss('I', true)
    return false
  end
  -- any other entry opens its own window, and client_chaos_screenfit decides what it closes: a window of the left side
  -- closes the sheet, the dock on the right stays (Discord bug 2: the Helper closed the inventory).
  return false
end

-- The letters of the main windows, desktop with the chat off (owner 2026-12-23). A letter the player gave to a spell or an
-- action keeps that use, and the window is on Shift + the letter.
local shortcuts = { C = 'Character Info', I = 'Inventory', V = 'Inventory', P = 'Passive Tree', K = 'Spellbook',
  J = 'Main Quest', U = 'Main Quest', L = 'Quest Log', M = 'Map Overlay', G = 'Rift Atlas', B = 'Store', O = 'Options',
  Y = 'Salvage', H = 'Helper', Escape = 'Close' }

-- the letter the menu shows for a window with more than one
local shown = { Inventory = 'I', ['Main Quest'] = 'J' }

-- a letter works while one of these windows has the focus: its own closes it, another opens the next window. howWindow is
-- the "How it works" card beside a window opened for the first time (game_howitworks), it takes the focus
local windowKeys = { goalsWindow = true, riftAtlasWindow = true, shopWindow = true, spellbookWindow = true,
  questLogWindow = true, howWindow = true, craftingWindow = true, helperWindow = true,
  settingsWindow = 'O' }

local function lettersPass(id, k)
  return windowKeys[id] == true or windowKeys[id] == k
end

-- windows of the left side: they stand beside the inventory (client_chaos_screenfit closes what they replace)
local beside = { Spellbook = true, ['Main Quest'] = true, Store = true, Salvage = true, Helper = true }

local function openByKey(k)
  local entry = shortcuts[k]
  if k == 'M' then
    -- the map stays hidden under an open panel, so the panels close first
    local map = modules.game_mapoverlay
    if not (map and map.isShown and map.isShown()) then closeAll() end
    return top.runRaw(entry)
  end
  if beside[entry] then top.runRaw(entry) else launch(entry) end
  -- a search box that takes the focus would type this letter and swallow the next one
  local w = rootWidget:getFocusedChild()
  if w and w ~= modules.game_interface.getRootPanel() and windowKeys[w:getId()] then w:focusChild(nil) end
end

-- the key of a menu entry for its card (client_chaos_topbar), nil while the letters do not work
function keyOf(entry)
  if not desktop() or modules.game_console.isChatEnabled() then return nil end
  if shown[entry] then return shortcut(shown[entry]) end
  for k, name in pairs(shortcuts) do
    if name == entry then return shortcut(k) end
  end
end

local function onKeyDown(_, code, modifiers)
  local k = KeyCodeDescs[code]
  if not shortcuts[k] or not desktop() then return false end
  if modifiers ~= KeyboardNoModifier and modifiers ~= KeyboardShiftModifier then return false end
  local w = rootWidget:getFocusedChild()
  if not w then return false end
  local game = modules.game_interface.getRootPanel()
  if w ~= game and not lettersPass(w:getId(), k) then return false end
  if modules.game_console.isChatEnabled() then return false end
  if occupied('C') or occupied('I') then return false end
  if k == 'Escape' then
    if modifiers ~= KeyboardNoModifier then return false end
  elseif shortcut(k) ~= (modifiers == KeyboardShiftModifier and 'Shift+' .. k or k) then
    return false
  end
  while w do
    if w:getClassName() == 'UITextEdit' and w:isEnabled() then return false end
    if w ~= game and w:getClassName() == 'UIWindow' and not lettersPass(w:getId(), k) then
      if k ~= 'P' or w ~= modules.game_passivetree.getTreeWindow() then return false end
    end
    w = w:getFocusedChild()
  end
  if k == 'Escape' then
    local dock = dockApi()
    if not next(active) and not (dock and dock.isOpen and dock.isOpen()) then return false end
    closeAll()
  elseif k == 'C' or k == 'I' then return toggle(k)
  elseif k == 'V' then return toggle('I')
  else openByKey(k) end
  return true
end

function init()
  top, bag = modules.client_chaos_topbar.ChaosTopBar, modules.game_bagpanel
  -- Handle Escape before the default StopPlayer action only with a panel open.
  connect(rootWidget, {onKeyDown = onKeyDown}, true)
  connect(g_game, {onGameEnd = closeAll})
end

function terminate()
  closeAll()
  disconnect(rootWidget, {onKeyDown = onKeyDown})
  disconnect(g_game, {onGameEnd = closeAll})
end
