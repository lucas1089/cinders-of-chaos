-- game_hotbar: the central hotbar of the action bar layout (client/MANIFEST.md "Floating chat and central hotbar (O414)";
-- rules in hotbar_logic.lua, tested by hotbar_test.lua, art from tools/gen_hotbar_art.py).
-- * The first bottom action bar of game_actionbar is adopted, not rewritten: its widget moves into the bar's frame, its
--   buttons are resized, their order changed with moveChildToIndex (nothing leaves its parent), and the part of the row
--   that is not shown is clipped. Hotkeys, spells, items, assign, drag and cooldowns stay the base module's own.
--   Slots 1..count are the main row (6, 8, 10 or 12); slots 13 and 14 sit in the round sockets (Q potion, E utility).
-- * Each slot gets our frame under it (green when it holds something that is ready), a big cooldown number over it
--   and a key label box under it. A line above the bar shows the last loot or level event for 5 seconds.
-- * The health and mana globes of game_shaderfx dock into the bar's end caps (option, default on); off: closed caps.
-- * Scale 75-125%, slot count, globes and place are kept per character (node chaos_hotbar). A window too small for
--   the wanted bar gets a smaller bar (HotbarLogic.fit). The bar is moved by its handle; double-click: the centre.
-- Only runs in the action bar layout (ChaosLayoutMode, decided at login); phones never.
ChaosHotbar = ChaosHotbar or {}
local M = ChaosHotbar
local L = HotbarLogic

local TICK_MS = 100
local ENSURE_MS = { 700, 2000, 5000 } -- after a game start: is the hotbar on when the layout mode says action

local frame
local active = false
local settings = L.settingsFor(nil, nil)
local character
local fitted, metrics, placed
local bar, slotParent, buttons, plan
local parts = {}              -- widgets made per layout: slot frames, key boxes, cooldown labels
local cells = {}              -- { kind = 'slot' | 'potion' | 'utility', button, frame, key, cd, readyShown, keyText, cdText }
local tickEvent, adoptEvent
local eventLine = {}
local drag
local lastRoot = nil
local chatListener
local barIndex            -- where the base bar sat in gameBottomActionPanel (put back there)
local hiddenKids = {}     -- children of the base bar made invisible (the lock column, tabs, arrows)
local savedBottom         -- what collapseBottom changed in the classic bottom area (restoreBottom puts it back)
local savedBarStyle       -- original image/padding of the adopted base bar (cleared so detached pod gaps stay transparent)
local ensureEvents = {}

local function now() return g_clock.millis() end
local function alive(w) return w ~= nil and not w:isDestroyed() end
-- the widget's OWN visible flag: isVisible() is false under a hidden ancestor, and the bottom action panel is hidden
-- while the hotbar runs (collapseBottom)
local function shown(w)
  if w.isExplicitlyVisible then return w:isExplicitlyVisible() end
  return w:isVisible()
end

local function root()
  local gi = modules.game_interface
  return gi and gi.getRootPanel and gi.getRootPanel() or nil
end

-- Side panels overlay the world. Fit, centre and drag against the same full root.
local function region()
  local rect = root():getRect()
  return rect.x, rect.x + rect.width, rect
end

-- ---------------------------------------------------------------- finding the base bar
local function slotsOf(w, out)
  for _, child in ipairs(w:getChildren()) do
    local ok, cd = pcall(function() return child.cooldown end)
    if ok and cd ~= nil then out[#out + 1] = child else slotsOf(child, out) end
  end
  return out
end

-- the first bottom action bar: the child of gameBottomActionPanel that holds at least 6 slot buttons, the bar with the base
-- id first (HotbarLogic.pickBar). Its own visible flag counts, not the effective one: the panel is hidden while the hotbar
-- runs, and a bar given back to it read invisible, so after a death (a fast relog) or any logout the bar was never found
-- again, the frame stayed an empty 200 x 100 box and the globes stayed undocked.
local function findBar()
  local r = root()
  local panel = r and r:getChildById('gameBottomActionPanel')
  if not panel then return nil end
  local kids, candidates, lists = panel:getChildren(), {}, {}
  for i, child in ipairs(kids) do
    local list = slotsOf(child, {})
    lists[i] = list
    candidates[i] = { id = child:getId(), slots = #list, shown = shown(child) }
  end
  local pick = L.pickBar(candidates)
  if pick then return kids[pick], lists[pick], pick end
end

local function hotkeyOf(b)
  local ok, v = pcall(function()
    if type(b.hotkey) == 'string' then return b.hotkey end
    local label = b:getChildById('text') or b:getChildById('hotkey') or b.hotkeyLabel
    if label and label.getText then
      if label.setVisible and shown(label) then label:setVisible(false) end -- our key box shows it
      return label:getText()
    end
    return ''
  end)
  return ok and tostring(v or '') or ''
end

-- the row the frames draw: every cell button shown, every other slot button hidden, and no base key label left on any of
-- them. The base bar shows as many slots as fit its own width and hides the rest, so the sockets (13, 14) were hidden while
-- 9 and 10 took their places: the frames F8 and E drew the base buttons 9 and 10 with their own F9 / F10 labels (UI audit
-- 2026-12-16). Only flags that differ are set; a button hidden here is shown again when the bar is given back.
local rowHidden = {}
local function enforceRow()
  if not buttons or not plan then return end
  local want = {}
  if plan.potion then want[plan.potion] = true end
  if plan.utility then want[plan.utility] = true end
  for _, i in ipairs(plan.shown) do want[i] = true end
  for i, b in ipairs(buttons) do
    if alive(b) then
      local on = shown(b)
      if want[i] and not on then
        b:setVisible(true)
      elseif not want[i] and on then
        b:setVisible(false)
        rowHidden[#rowHidden + 1] = b
      end
      hotkeyOf(b)
    end
  end
end

local function hasAction(b)
  local ok, v = pcall(function()
    return b.words ~= nil or b.spellId ~= nil or b.itemId ~= nil or b.actionType ~= nil
      or (b.getItemId and b:getItemId() or 0) > 0
  end)
  return ok and v == true
end

local function cooldownOf(b)
  local ok, d, e = pcall(function() return b.cooldown:getDuration(), b.cooldown:getTimeElapsed() end)
  if ok then return d, e end
  return 0, 0
end

-- ---------------------------------------------------------------- the layout
local function clearParts()
  for _, w in ipairs(parts) do if alive(w) then w:destroy() end end
  parts, cells = {}, {}
end

local function part(style, parent, x, y, w, h)
  local widget = g_ui.createWidget(style, parent or frame)
  widget:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  widget:addAnchor(AnchorTop, 'parent', AnchorTop)
  widget:setMarginLeft(x)
  widget:setMarginTop(y)
  if w then widget:setSize({ width = w, height = h or w }) end
  parts[#parts + 1] = widget
  return widget
end

-- the base row restyled for the current metrics: sizes, margins, spacing and the order [potion][1..count][utility][rest]
local function styleRow()
  local m = metrics
  local slotPadL = math.floor((m.slot - m.button) / 2)
  local slotPadR = m.slot - m.button - slotPadL
  local sockPadL = math.floor((m.socket - m.button) / 2)
  plan = L.slotPlan(#buttons, m.count)
  local layout = slotParent.getLayout and slotParent:getLayout()
  if layout and layout.setSpacing then pcall(layout.setSpacing, layout, m.gap) end
  local order, used = {}, {}
  local function add(i)
    if i and buttons[i] and not used[i] then order[#order + 1] = buttons[i] used[i] = true end
  end
  add(plan.potion)
  for _, i in ipairs(plan.shown) do add(i) end
  add(plan.utility)
  for i = 1, #buttons do add(i) end
  for index, b in ipairs(order) do
    pcall(slotParent.moveChildToIndex, slotParent, b, index)
    b:setSize({ width = m.button, height = m.button })
    b:setMarginLeft(slotPadL)
    b:setMarginRight(slotPadR)
    b:setMarginTop(0)
    b:setMarginBottom(0)
  end
  if plan.potion then
    local potionRight = math.max(0, (m.slotsX - m.socketLX - sockPadL - m.button) - m.gap)
    buttons[plan.potion]:setMarginLeft(sockPadL)
    buttons[plan.potion]:setMarginRight(potionRight)
  end
  if plan.utility then
    local utilityLeft = math.max(0, (m.socketRX + sockPadL) - (m.slotsX + m.cellsW + m.gap))
    buttons[plan.utility]:setMarginLeft(utilityLeft)
    buttons[plan.utility]:setMarginRight(0)
  end
  enforceRow()
  return order
end

local function clearBarBg()
  if not bar or savedBarStyle then return end
  savedBarStyle = {
    image = bar.getImageSource and bar:getImageSource() or nil,
    pt = bar.getPaddingTop and bar:getPaddingTop() or nil,
    pb = bar.getPaddingBottom and bar:getPaddingBottom() or nil,
  }
  pcall(bar.setImageSource, bar, '')
  pcall(bar.setPaddingTop, bar, 0)
  pcall(bar.setPaddingBottom, bar, 0)
end

local function restoreBarBg()
  if not bar or not savedBarStyle then return end
  if savedBarStyle.image ~= nil then pcall(bar.setImageSource, bar, savedBarStyle.image) end
  if savedBarStyle.pt ~= nil then pcall(bar.setPaddingTop, bar, savedBarStyle.pt) end
  if savedBarStyle.pb ~= nil then pcall(bar.setPaddingBottom, bar, savedBarStyle.pb) end
  savedBarStyle = nil
end

local function adopt()
  local found, list, index = findBar()
  if not found then return false end
  -- slot order by the ids: the children are in the order a previous adopt moved them to (L.sortSlots)
  list = L.sortSlots(list, function(b)
    local ok, id = pcall(function() return b:getId() end)
    return ok and id or nil
  end)
  bar, buttons, barIndex = found, list, index
  slotParent = buttons[1]:getParent()
  clearBarBg()
  return true
end

local function buildParts()
  clearParts()
  local m = metrics
  local order = styleRow()
  -- frames first (under the base row), then the row, then the numbers and key boxes over it
  local frames = {}
  local function cellFrame(kind, x, art)
    local isPod = kind ~= 'slot'
    local y = isPod and m.socketY or m.slotY
    local size = isPod and m.socket or m.slot
    local f = part('ChaosHotbarPart', frame, x, y, size, size)
    f:setImageSource(art)
    frames[#frames + 1] = f
    return f
  end
  local layout = {}
  if plan.potion then layout[#layout + 1] = { kind = 'potion', x = m.socketLX, art = '/modules/game_hotbar/images/hotbar_socket', index = plan.potion } end
  for n, i in ipairs(plan.shown) do
    layout[#layout + 1] = { kind = 'slot', x = m.slotsX + (n - 1) * m.pitch, art = '/modules/game_hotbar/images/hotbar_slot', index = i }
  end
  if plan.utility then layout[#layout + 1] = { kind = 'utility', x = m.socketRX, art = '/modules/game_hotbar/images/hotbar_socket', index = plan.utility } end
  for _, c in ipairs(layout) do c.frame = cellFrame(c.kind, c.x, c.art) end
  -- the base bar over the frames (a rebuild makes new frames after it: raise it again)
  clearBarBg()
  if bar:getParent() ~= frame then bar:setParent(frame) end
  bar:raise()
  bar:breakAnchors()
  bar:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  bar:addAnchor(AnchorTop, 'parent', AnchorTop)
  local rowLeft = plan.potion and m.socketLX or m.slotsX
  local rowRight = plan.utility and (m.socketRX + m.socket) or (m.slotsX + m.cellsW)
  bar:setMarginLeft(rowLeft)
  bar:setMarginTop(m.slotY + math.floor((m.slot - m.button) / 2))
  bar:setSize({ width = rowRight - rowLeft, height = m.button })
  pcall(bar.setClipping, bar, true)
  if slotParent ~= bar then
    slotParent:breakAnchors()
    slotParent:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    slotParent:addAnchor(AnchorTop, 'parent', AnchorTop)
    slotParent:setMarginLeft(0)
    slotParent:setMarginTop(0)
    slotParent:setHeight(m.button)
    -- as wide as the row: its anchors are broken, so it kept the base width and clipped the E socket at the row's end
    -- (owner 2026-11-09: nothing could be dropped on E)
    slotParent:setWidth(rowRight - rowLeft)
    for _, child in ipairs(bar:getChildren()) do -- the lock column, tabs and arrows of the base bar are not part of the look
      if child ~= slotParent then
        if shown(child) then hiddenKids[#hiddenKids + 1] = child end
        child:setVisible(false)
      end
    end
  end
  for _, c in ipairs(layout) do
    c.button = buttons[c.index]
    local cellW = c.kind ~= 'slot' and m.socket or m.slot
    local cellY = c.kind ~= 'slot' and m.socketY or m.slotY
    if c.kind ~= 'slot' then
      -- the ring over the base button (a square): the circle shows, not the square (O558); phantom, so drops and clicks reach the button
      local r = L.ring(m, c.x)
      c.ring = part('ChaosHotbarPart', frame, r.x, r.y, r.size, r.size)
      c.ring:setImageSource('/modules/game_hotbar/images/hotbar_ring')
    end
    c.key = part('ChaosHotbarKey', frame, c.x + math.floor((cellW - m.keyW) / 2), m.keyY, m.keyW, m.keyH)
    c.cd = part('ChaosHotbarCooldown', frame, c.x, cellY, cellW, cellW)
    cells[#cells + 1] = c
  end
  return true
end

-- the pieces of the frame that do not depend on the slots
local function layoutFrame()
  local m = metrics
  local body = frame:getChildById('body')
  body:setMarginLeft(m.bodyX)
  body:setSize({ width = m.bodyW, height = m.bodyH })
  local capL, capR = frame:getChildById('capL'), frame:getChildById('capR')
  if m.globes then
    capL:setVisible(false)
    capR:setVisible(false)
  else
    capL:setImageSource('/modules/game_hotbar/images/hotbar_cap_closed_l')
    capL:setSize({ width = m.bodyCap, height = m.bodyH })
    capL:setMarginLeft(m.bodyX)
    capL:setVisible(true)
    capR:setImageSource('/modules/game_hotbar/images/hotbar_cap_closed_r')
    capR:setSize({ width = m.bodyCap, height = m.bodyH })
    capR:setMarginLeft(m.bodyX + m.bodyW - m.bodyCap)
    capR:setVisible(true)
  end
  frame:getChildById('socketL'):setVisible(false) -- the sockets are the slot frames of buildParts
  frame:getChildById('socketR'):setVisible(false)
  local line = frame:getChildById('line')
  line:setMarginBottom(2)
  local chat = frame:getChildById('chatButton')
  local gear = frame:getChildById('gearButton')
  local cb = L.cornerButtons(m)
  for i, b in ipairs({ chat, gear }) do
    b:breakAnchors()
    b:addAnchor(AnchorRight, 'parent', AnchorRight)
    b:addAnchor(AnchorTop, 'parent', AnchorTop)
    b:setSize({ width = cb.size, height = cb.size })
    b:setMarginRight(i == 1 and cb.chatRight or cb.gearRight)
    b:setMarginTop(cb.top)
    b:raise()
  end
  local dot = frame:getChildById('chatDot')
  dot:breakAnchors()
  dot:addAnchor(AnchorRight, 'chatButton', AnchorRight)
  dot:addAnchor(AnchorTop, 'chatButton', AnchorTop)
  dot:setMarginRight(-2)
  dot:setMarginTop(-2)
  dot:raise()
  frame:getChildById('handle'):raise()
end

local function applyOrbs()
  local fx = modules.game_shaderfx
  if not fx or type(fx.setOrbDock) ~= 'function' then return end
  if metrics.globes then pcall(fx.setOrbDock, metrics.orb, false) else pcall(fx.setOrbDock, nil, true) end
end

-- the base status line (cancel and failure texts) above the bar; nil puts it back at the base margin (V41)
local function setStatusMargin(margin)
  local tm = modules.game_textmessage
  if tm and type(tm.updateActionBarMessageMargin) == 'function' then pcall(tm.updateActionBarMessageMargin, margin) end
end

local function placeFrame()
  if not alive(frame) then return end
  local left, right, rect = region()
  placed = L.place({ regionLeft = left, regionRight = right, width = metrics.width, height = metrics.height,
                     x = settings.x and (settings.x) or nil, lift = settings.lift, windowHeight = rect.y + rect.height })
  frame:setSize({ width = metrics.width, height = metrics.height })
  frame:setMarginLeft(placed.left - rect.x)
  frame:setMarginBottom(placed.bottom)
  setStatusMargin(L.statusMargin(placed, metrics.height))
  local fc = rawget(_G, 'ChaosFloatChat')
  if fc and fc.reflow then pcall(fc.reflow) end
end

-- the bottom area of the classic layout makes way: the map takes the height. What it changes is kept (savedBottom) and
-- put back when the hotbar stops (restoreBottom), so the next login, in either layout, finds the panels as the base made them.
local function collapseBottom()
  local r = root()
  if not r then return end
  savedBottom = savedBottom or {}
  local s = r:getChildById('bottomSplitter')
  if s then
    if savedBottom.splitter == nil then
      local ok, margin, height, phantom = pcall(function() return s:getMarginBottom(), s:getHeight(), s.isPhantom and s:isPhantom() or false end)
      if ok then savedBottom.splitter = { margin = margin, height = height, phantom = phantom } end
    end
    s:setMarginBottom(0)
    pcall(s.setHeight, s, 1)
    pcall(s.setPhantom, s, true)
  end
  local bottom = r:getChildById('gameBottomPanel')
  if bottom then
    if savedBottom.bottomShown == nil then savedBottom.bottomShown = shown(bottom) end
    bottom:setVisible(false) -- the console moved into game_floatchat
  end
  local ab = r:getChildById('gameBottomActionPanel')
  if ab then
    if savedBottom.panelShown == nil then savedBottom.panelShown = shown(ab) end
    local others = false
    for _, child in ipairs(ab:getChildren()) do
      if child ~= bar and shown(child) and #slotsOf(child, {}) >= 1 then others = true end
    end
    if others then -- more bottom bars are on: they sit just above the hotbar
      savedBottom.panelMoved = true
      ab:breakAnchors()
      ab:addAnchor(AnchorBottom, 'chaosHotbar', AnchorTop)
      ab:addAnchor(AnchorHorizontalCenter, 'chaosHotbar', AnchorHorizontalCenter)
      ab:setMarginBottom(4)
    else
      ab:setVisible(false)
    end
  end
end

local function restoreBottom()
  local r = root()
  local saved = savedBottom
  savedBottom = nil
  if not r or not saved then return end
  local s = r:getChildById('bottomSplitter')
  if s and saved.splitter then
    s:setMarginBottom(saved.splitter.margin)
    pcall(s.setHeight, s, saved.splitter.height)
    pcall(s.setPhantom, s, saved.splitter.phantom == true)
  end
  local bottom = r:getChildById('gameBottomPanel')
  if bottom and saved.bottomShown ~= nil then bottom:setVisible(saved.bottomShown) end
  local ab = r:getChildById('gameBottomActionPanel')
  if ab then
    if saved.panelMoved then -- the anchors of the base style (gameinterface.otui, not mobile)
      ab:breakAnchors()
      ab:addAnchor(AnchorLeft, 'bottomSplitter', AnchorLeft)
      ab:addAnchor(AnchorRight, 'bottomSplitter', AnchorRight)
      ab:addAnchor(AnchorTop, 'bottomSplitter', AnchorTop)
      ab:setMarginTop(6)
      ab:setMarginBottom(0)
    end
    if saved.panelShown ~= nil then ab:setVisible(saved.panelShown) end
  end
end

-- the round buttons, the unread dot and the drag handle are drawn last (a later child is drawn over an earlier one)
local function raiseControls()
  for _, id in ipairs({ 'chatButton', 'gearButton', 'chatDot', 'handle' }) do
    local w = alive(frame) and frame:getChildById(id) or nil
    if w then w:raise() end
  end
end

-- (re)build everything for the current settings and window
function M.relayout()
  if not active or not alive(frame) or not bar then return end
  local left, right = region()
  local opts, _, m = L.fit({ count = settings.count, scale = settings.scale, globes = settings.globes }, right - left - 16)
  fitted, metrics = opts, m
  frame:setSize({ width = m.width, height = m.height })
  layoutFrame()
  buildParts()
  raiseControls() -- the slot frames buildParts made are the newest children: the buttons go back over them
  placeFrame()
  applyOrbs()
  for _, c in ipairs(cells) do c.readyShown, c.keyText, c.cdText = nil, nil, nil end
end

-- ---------------------------------------------------------------- the tick
local tryAdopt

-- the base bar is gone from the frame (destroyed and rebuilt, or taken back by the base): drop the half-built row, hide the
-- frame and adopt again (the tick chain ends here; a successful adopt starts the next one)
local function lostBar()
  clearParts()
  bar, slotParent, buttons, plan, savedBarStyle = nil, nil, nil, nil, nil
  if alive(frame) then frame:setVisible(false) end
  local fx = modules.game_shaderfx
  if fx and type(fx.setOrbDock) == 'function' then pcall(fx.setOrbDock, nil, false) end
  if adoptEvent then removeEvent(adoptEvent) adoptEvent = nil end
  tryAdopt(0)
end

local function tick()
  tickEvent = nil
  if not active or not alive(frame) then return end
  if L.barLost(bar ~= nil and alive(bar), bar ~= nil and alive(bar) and bar:getParent() or nil, frame) then
    lostBar()
    return
  end
  enforceRow()
  for _, c in ipairs(cells) do
    if alive(c.button) then
      local d, e = cooldownOf(c.button)
      local text = L.cooldown(d, e)
      if text ~= c.cdText then
        c.cdText = text
        c.cd:setText(text)
        c.cd:setVisible(text ~= '')
      end
      local ready = c.kind == 'slot' and text == '' and hasAction(c.button)
      if ready ~= c.readyShown and c.kind == 'slot' then
        c.readyShown = ready
        c.frame:setImageSource('/modules/game_hotbar/images/' .. (ready and 'hotbar_slot_ready' or 'hotbar_slot'))
      end
      local key = L.keyLabel(hotkeyOf(c.button), c.kind ~= 'slot' and c.kind or nil)
      if key ~= c.keyText then
        c.keyText = key
        c.key:getChildById('text'):setText(key)
        c.key:setVisible(key ~= '')
      end
    end
  end
  local line = frame:getChildById('line')
  local text, alpha = L.eventLine(eventLine, now())
  line:setVisible(text ~= '')
  if text ~= '' then
    line:setText(text)
    line:setOpacity(alpha)
  end
  local fc = rawget(_G, 'ChaosFloatChat')
  local dot = frame:getChildById('chatDot')
  local unread = fc and fc.isHidden and fc.isHidden() and fc.getUnread and fc.getUnread() or 0
  dot:setVisible(unread > 0)
  tickEvent = scheduleEvent(tick, TICK_MS)
end

local function onTextMessage(mode, text)
  local e = L.eventFromMessage(text)
  if e then eventLine = L.pushEvent(eventLine, e, now()) end
end

-- ---------------------------------------------------------------- settings
local function save()
  if not character then return end
  local node = g_settings.getNode(L.NODE) or {}
  pcall(g_settings.setNode, L.NODE, L.store(node, character, settings))
  pcall(g_settings.save)
end

function M.getSettings()
  return { count = settings.count, scale = settings.scale, globes = settings.globes }
end

function M.isActive() return active end
-- the action button of slot n, or of a socket ('potion' left, 'utility' right); nil when the bar has none (O1118)
function M.slotButton(which)
  if not active or not plan or not buttons then return nil end
  local index = type(which) == 'number' and which <= 12 and which or plan[which] -- a slot past the shown ones keeps its action, as with its key
  local b = type(index) == 'number' and buttons[index] or nil
  return alive(b) and b or nil
end
function M.getWidget() return alive(frame) and active and frame:isVisible() and frame or nil end
function M.getRect()
  if not active or not alive(frame) or not frame:isVisible() then return nil end
  return frame:getRect()
end

-- key: count, scale, globes (the layout options window and the right-click menu)
function M.setOption(key, value)
  if key == 'count' then settings.count = L.clampCount(value)
  elseif key == 'scale' then settings.scale = L.clampScale(value)
  elseif key == 'globes' then settings.globes = value == true
  else return end
  save()
  M.relayout()
end

function M.resetPlace()
  settings.x, settings.lift = nil, 0
  placeFrame()
  save()
end

-- ---------------------------------------------------------------- the handle and the right-click menu
local function showMenu()
  local menu = g_ui.createWidget('PopupMenu')
  local fc = rawget(_G, 'ChaosFloatChat')
  if fc and fc.toggle then
    menu:addOption(fc.isHidden and fc.isHidden() and tr('Show the chat') or tr('Hide the chat'), function() fc.toggle() end)
  end
  menu:addOption(settings.globes and tr('Hide the health and mana globes') or tr('Show the health and mana globes'),
    function() M.setOption('globes', not settings.globes) end)
  menu:addSeparator()
  for _, c in ipairs(L.COUNTS) do
    menu:addOption((settings.count == c and '> ' or '') .. tr('%d slots', c), function() M.setOption('count', c) end)
  end
  menu:addSeparator()
  menu:addOption(tr('Bigger bar'), function() M.setOption('scale', settings.scale + L.SCALE_STEP) end)
  menu:addOption(tr('Smaller bar'), function() M.setOption('scale', settings.scale - L.SCALE_STEP) end)
  menu:addOption(tr('Back to the centre'), function() M.resetPlace() end)
  menu:addSeparator()
  menu:addOption(tr('Layout options...'), function() local o = rawget(_G, 'ChaosLayoutOptions') if o then o.open() end end)
  menu:display(g_window.getMousePosition())
end

local function inRect(r, pos)
  return pos.x >= r.x and pos.x < r.x + r.width and pos.y >= r.y and pos.y < r.y + r.height
end

local function wireFrame()
  local handle = frame:getChildById('handle')
  handle.onMousePress = function(_, pos, button)
    if button ~= MouseLeftButton then return false end
    drag = { start = { left = placed.left, lift = placed.lift, mouseX = pos.x, mouseY = pos.y } }
    return true
  end
  handle.onMouseMove = function(_, pos)
    if not drag then return false end
    local left = region()
    local x, lift = L.dragPlace(drag.start, pos.x, pos.y, left)
    settings.x, settings.lift = x, lift
    placeFrame()
    return true
  end
  handle.onMouseRelease = function()
    if drag then
      drag = nil
      settings.x, settings.lift = L.snap(placed)
      placeFrame()
      save()
    end
    return true
  end
  handle.onDoubleClick = function() M.resetPlace() return true end
  frame.onMouseRelease = function(_, pos, button)
    if button ~= MouseRightButton then return false end
    -- on a slot: its own menu (game_actionbar: Assign Spell / Object / Hotkey ...), over its number and its edge too. The
    -- release on the button itself already opened that menu and came on here: nothing more to do.
    local onControl = false
    for _, id in ipairs({ 'handle', 'gearButton', 'chatButton' }) do
      if inRect(frame:getChildById(id):getRect(), pos) then onControl = true end
    end
    local rect = frame:getRect()
    local index = not onControl and L.slotAt(pos.x - rect.x, pos.y - rect.y, cells, metrics) or nil
    local b = index and cells[index].button
    if alive(b) and shown(b) then
      if not inRect(b:getRect(), pos) and b.onMouseRelease then b.onMouseRelease(b, pos, button) end
      return true
    end
    showMenu()
    return true
  end
  frame:getChildById('chatButton').onClick = function()
    local fc = rawget(_G, 'ChaosFloatChat')
    if fc and fc.toggle then fc.toggle() end
  end
  frame:getChildById('gearButton').onClick = function()
    local o = rawget(_G, 'ChaosLayoutOptions')
    if o and o.open then o.open() end
  end
end

local function applyDefaultPotions()
  if not (Options and Options.array and Options.array.hotkeyOptions) then return end
  local sets = Options.array.hotkeyOptions.hotkeySets
  if type(sets) ~= 'table' then return end
  local node = g_settings.getNode(L.POTIONS_NODE)
  local done = type(node) == 'table' and node.sets or nil
  local curName = Options.currentHotkeySetName
  local curSet = type(curName) == 'string' and sets[curName] or nil
  local curHadMappings = type(curSet) == 'table' and type(curSet.actionBarOptions) == 'table' and type(curSet.actionBarOptions.mappings) == 'table'
  local currentChanged, anyChanged
  currentChanged, anyChanged, done = L.applySocketItemsToSets(sets, done, curName, 1)
  if type(curSet) == 'table' and type(curSet.actionBarOptions) == 'table' and type(curSet.actionBarOptions.mappings) == 'table' then
    if not curHadMappings or Options.actionBarMappings == nil then
      Options.actionBarOptions = curSet.actionBarOptions
      Options.actionBarMappings = curSet.actionBarOptions.mappings
    elseif Options.actionBarMappings ~= curSet.actionBarOptions.mappings and currentChanged then
      L.applyDefaultSocketItems(Options.actionBarMappings, 1)
    end
  end
  g_settings.setNode(L.POTIONS_NODE, { sets = done })
  if not anyChanged then return end
  if Options.saveData then pcall(Options.saveData) end
  if not currentChanged then return end
  local ab = modules.game_actionbar
  if ab and type(ab.setupActionBar) == 'function' then pcall(ab.setupActionBar, 1) end
  if ab and type(ab.updateActionBar) == 'function' then pcall(ab.updateActionBar) end
end

-- ---------------------------------------------------------------- start and stop
function tryAdopt(tries)
  adoptEvent = nil
  if not active or not alive(frame) then return end
  if adopt() then
    pcall(applyDefaultPotions)
    collapseBottom()
    M.relayout()
    collapseBottom()
    frame:setVisible(true) -- hidden until the bar is in it: a frame without its bar is an empty box
    local fc = rawget(_G, 'ChaosFloatChat')
    if fc and fc.reflow then pcall(fc.reflow) end -- the bar had no rect while it was hidden
    if tickEvent then removeEvent(tickEvent) tickEvent = nil end
    tick()
    return
  end
  if tries == L.ADOPT_FAST_TRIES then
    g_logger.warning('[hotbar] no action bar found yet: the central hotbar waits for it')
  end
  if g_game.isOnline() then adoptEvent = scheduleEvent(function() tryAdopt(tries + 1) end, L.adoptDelay(tries)) end
end

-- Default keys 1-8 (slots 1..8) and Q / E (the sockets) in the Chat Off hotkey sets, once per set (HotbarLogic.applyToSets:
-- a key the player set stays, a stock F key is replaced). The base bar bound its slots at the game start, so a change to the
-- set in use is applied by the bar's own switchChatMode (re-reads the set, rebinds, relabels); the walking mode is kept as it was.
local function applyDefaultKeys()
  if not (Options and Options.array and Options.array.hotkeyOptions) then return end
  local sets = Options.array.hotkeyOptions.hotkeySets
  if type(sets) ~= 'table' then return end
  local node = g_settings.getNode(L.KEYS_NODE)
  local done = type(node) == 'table' and node.sets or nil
  local currentChanged, anyChanged
  currentChanged, anyChanged, done = L.applyToSets(sets, done, Options.currentHotkeySetName, 1)
  g_settings.setNode(L.KEYS_NODE, { sets = done })
  if not anyChanged then return end
  if Options.saveData then pcall(Options.saveData) end
  if not currentChanged then return end
  local ab, walking = modules.game_actionbar, modules.game_walking
  if not (ab and ab.switchChatMode) then return end
  local wasWsad = walking and walking.isEnableWSAD and walking.isEnableWSAD()
  pcall(ab.switchChatMode, Options.isChatOnEnabled == true)
  if walking and wasWsad == false and walking.disableWSAD then pcall(walking.disableWSAD) end
end

local function enable()
  if active then return end
  local r = root()
  if not r or not g_game.isOnline() then return end
  g_ui.importStyle('hotbar')
  local player = g_game.getLocalPlayer()
  character = player and player:getName() or nil
  settings = L.settingsFor(g_settings.getNode(L.NODE), character)
  frame = g_ui.createWidget('ChaosHotbar', r)
  frame:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  frame:addAnchor(AnchorBottom, 'parent', AnchorBottom)
  frame:setSize({ width = 200, height = 100 })
  frame:setVisible(false) -- shown by tryAdopt once the bar is in it
  -- an obstacle for the HUD panels the player moves (game_hudmove, UI revamp batch 1): none lands on the bar
  local hm = rawget(_G, 'ChaosHudMove')
  if hm and hm.register then pcall(hm.register, frame, 'hotbar') end
  wireFrame()
  active = true
  eventLine = {}
  connect(g_game, { onTextMessage = onTextMessage })
  pcall(applyDefaultKeys)
  pcall(applyDefaultPotions)
  tryAdopt(0)
end

local function cancelEnsure()
  for _, e in ipairs(ensureEvents) do removeEvent(e) end
  ensureEvents = {}
end

-- the base bar goes back to its panel, at the place it had, visible as it was, with the pieces of it made invisible shown
-- again, and the bottom area as the base left it (the next login lays it out again, in either layout)
local function releaseBar()
  restoreBarBg()
  restoreBottom()
  local panel = root() and root():getChildById('gameBottomActionPanel') or nil
  if bar and alive(bar) and panel then
    pcall(bar.setParent, bar, panel)
    pcall(panel.moveChildToIndex, panel, bar, barIndex or 1)
    -- anchors only in a panel laid out by anchors: a box layout places the bar itself (an anchor there logs an error at
    -- the exit, "the parent doesn't use anchors layout")
    if L.usesAnchors(panel) then pcall(bar.fill, bar, 'parent') end
    pcall(bar.setClipping, bar, false)
  end
  for _, w in ipairs(hiddenKids) do
    if alive(w) then w:setVisible(true) end
  end
  for _, w in ipairs(rowHidden) do
    if alive(w) then w:setVisible(true) end
  end
  hiddenKids, rowHidden, barIndex = {}, {}, nil
end

local function disable()
  if not active and not frame then return end
  if active then save() end
  active = false
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  if adoptEvent then removeEvent(adoptEvent) adoptEvent = nil end
  pcall(disconnect, g_game, { onTextMessage = onTextMessage })
  local fx = modules.game_shaderfx
  if fx and type(fx.setOrbDock) == 'function' then pcall(fx.setOrbDock, nil, false) end
  releaseBar()
  clearParts()
  setStatusMargin(nil)
  local hm = rawget(_G, 'ChaosHudMove')
  if hm and hm.unregister and alive(frame) then pcall(hm.unregister, frame) end
  if alive(frame) then frame:destroy() end
  frame, bar, slotParent, buttons, plan, drag = nil, nil, nil, nil, nil, nil
end

local enableEvent
local terminated = false
local function cancelEnable()
  if enableEvent then removeEvent(enableEvent); enableEvent = nil end
end

local function onMode(mode)
  if mode == 'action' then
    cancelEnable()
    enableEvent = addEvent(function()
      enableEvent = nil
      if terminated or not g_game.isOnline() or not (ChaosLayoutMode and ChaosLayoutMode.isAction and ChaosLayoutMode.isAction()) then
        return
      end
      -- the floating chat takes the console first; then the bar
      enable()
    end)
  else
    cancelEnable()
    disable()
  end
end

local function onGeometry()
  if active and not drag and alive(frame) then M.relayout() end
end

-- Direct game hooks, besides the layout mode's notice: the end of a game always ends the hotbar (a death is a fast relog:
-- end and start in the same second), and a few moments after a start the hotbar is switched on if the layout mode says
-- action and nothing did (a notice lost to a handler chain that stopped, a start that came before the character was known).
local function onGameEnd()
  cancelEnable()
  cancelEnsure()
  disable()
end

local function onGameStart()
  cancelEnsure()
  for _, ms in ipairs(ENSURE_MS) do
    ensureEvents[#ensureEvents + 1] = scheduleEvent(function()
      if not terminated and not active and g_game.isOnline() and ChaosLayoutMode and ChaosLayoutMode.isAction and ChaosLayoutMode.isAction() then
        enable()
      end
    end, ms)
  end
end

function M.init()
  terminated = false
  if g_app.isMobile() then return end
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if ChaosLayoutOptions and ChaosLayoutOptions.init then ChaosLayoutOptions.init() end -- hotbar_options.lua
  if ChaosLayoutMode and ChaosLayoutMode.subscribe then ChaosLayoutMode.subscribe(onMode) end
  local r = root()
  if r then
    lastRoot = r
    connect(r, { onGeometryChange = onGeometry })
  end
end

function M.terminate()
  terminated = true
  cancelEnable()
  pcall(disconnect, g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  cancelEnsure()
  if ChaosLayoutOptions and ChaosLayoutOptions.terminate then ChaosLayoutOptions.terminate() end
  if ChaosLayoutMode and ChaosLayoutMode.unsubscribe then ChaosLayoutMode.unsubscribe(onMode) end
  local r = lastRoot
  if alive(r) then
    pcall(disconnect, r, { onGeometryChange = onGeometry })
  end
  disable()
end

function M.closeOptions()
  local o = rawget(_G, 'ChaosLayoutOptions')
  if o and o.close then o.close() end
end
