-- game_chaosdock (O732, owner 2026-11-23: option A of the UI mockups, "mantenha a barra de skills embaixo com os orbs ao
-- lado", "mantenha tudo na skin principal do jogo"). A panel in the right column of the game screen with icon tabs on top:
-- Equip., Quests, Attributes, Spells, Shop (chaosdocklogic.lua L.TABS). A tab hosts the windows that already exist: the
-- dock opens the window through its menu entry (ChaosTopBar.runRaw), takes it out of its parent and puts it in its
-- content area; closing the dock, another tab or logout gives it back where it was, open or closed as before.
-- O755 (owner 2026-11-24): "deixe ele bem menor, do tamanho de 1 coluna mesmo, como a bp fica hoje"; "esconda a janela
-- inteira da bp, o dock vai ser o principal agora; quando ele estiver fechado, so apareca o mapa".
--  * The dock is as wide as the right panel columns (one before; two by default since 2026-12-08, owner "faça a barra
--    ocupar 2 barras por padrão", game_rightpaneltoggle), under the minimap, for every window. It never widens past them.
--    A two pane window stacks its panes in the column (chaosdockcolumn.lua) and the dock scrolls
--    it when it is taller than the room; Market and Store (wide grids, fit 'float') open on their own, centred in the
--    game left of the dock, while the dock stays open on their tab.
--  * While the dock is enabled the right column shows only the minimap: every other window there hides (the Inventory
--    panel too: it is the Equip. tab now). Turning the dock off gives them back.
--  * The open state, the tab and the window of each tab are kept per character (settings chaosDockOpen_NAME,
--    chaosDockTab_NAME, chaosDockSubs_NAME); a dock open at the logout opens again at the next entry.
--  * The hub menu (client_chaos_topbar, O550): an entry of a tab (a card, the text menu, its hotkey) opens the dock on
--    that tab (ChaosDock.route); every other entry opens its window as before. A bag click (game_bagpanel) opens Equip.
--  * Keys: Alt+D shows or hides the dock, Alt+I / Alt+Q / Alt+A open Equip. / Quests / Attributes; Spells and Shop
--    open with the entry keys Alt+S (Spellbook) and Alt+E (Market). Layout options > "Side panel with tabs" turns the
--    dock off (setting chaosDockEnabled): the old floating windows and the right column come back.
--  * The hotbar and its globes (game_hotbar, game_shaderfx) stay at the bottom centre: the dock stops above the hotbar
--    when the two would meet. A phone gets the dock as a sheet over the whole screen.
-- The skin is client_chaos_theme's (window frame, tab buttons, ChaosCloseX) and the glyphs of the hub menu.
ChaosDock = ChaosDock or {}
local M = ChaosDock
local L = ChaosDockLogic
local COL = ChaosDockColumn

local GLYPHS = '/modules/client_chaos_topbar/images/glyphs_bar'
local POLL_MS, POLL_TRIES = 120, 12
local TICK_MS = 1000
local COLUMN_MS = 700
local SLIDE_MS = 25
local CHROME = { 'closeButton', 'minimizeButton', 'lockButton', 'closeX' }
local WINDOW_CLASSES = { UIWindow = true, UIMiniWindow = true }

local panel
local st
local held = {}          -- records of the windows in the dock: widget, home, index, wasVisible, spec, size, pos, ...
local known = {}         -- menu entry -> the widget it opened last (a module that keeps a local window)
local tabButtons = {}
local floated            -- a window too wide for the column, opened on its own: { widget, opened = the dock opened it }
local coverNotified = 0  -- the width last told to the toasts (game_chaosnotify)
local slideEvent, tickEvent, pollEvent, columnEvent, reopenEvent
local boundKeys = {}
local releasing = false
local lastKey = 0
local columnHidden = {}  -- the right column's windows the dock hid: { widget, key }
local lifted = {}        -- container windows lifted out of the right column (a chest, a corpse, the depot): widgets
local asked = {}         -- window ids of the right column a menu entry asked for (L.COLUMN_ENTRIES): lifted, never hidden
local startedAt = 0
local hasRightColumn = false
local desktopInv = false

-- ---------------------------------------------------------------- helpers
local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function keyOf(w)
  local k = w.chaosDockKey
  if not k then
    lastKey = lastKey + 1
    k = lastKey
    w.chaosDockKey = k
  end
  return k
end

local function same(a, b) return alive(a) and alive(b) and keyOf(a) == keyOf(b) end

local function isPhone()
  return g_app.isMobile and g_app.isMobile() or false
end

local function now()
  local ok, t = pcall(function() return g_clock.millis() end)
  return ok and t or 0
end

local function charName()
  local ok, name = pcall(function()
    if g_game.isOnline() and g_game.getCharacterName then return g_game.getCharacterName() end
  end)
  return ok and name and name ~= '' and name or nil
end

local function read(key)
  local ok, v = pcall(g_settings.getString, key)
  if ok and v ~= nil and v ~= '' then return v end
  return nil
end

-- the dock's own settings go under the character's keys (O755); chaosDockEnabled stays one for the client
local function write(values)
  local name = charName()
  for k, v in pairs(values or {}) do
    local key = k == L.SETTING_ENABLED and k or L.charKey(k, name)
    pcall(g_settings.set, key, v)
  end
end

local function gameRoot()
  local gi = modules.game_interface
  return gi and gi.getRootPanel and gi.getRootPanel() or nil
end

local function topbar()
  local m = modules.client_chaos_topbar
  return m and rawget(m, 'ChaosTopBar') or nil
end

-- a ChaosKit token (client_chaos_theme kit_tokens.lua, UI revamp batch 1); the fallback is the token's value
local function kitColor(name, fallback)
  local kit = rawget(_G, 'ChaosKit')
  return kit and kit.color and kit.color(name, fallback) or fallback
end

-- a part of the dock: its own children and the content's (scroller, scrollBar). Never a recursive search: a hosted window
-- has its own 'scrollBar', 'note' or 'title' deeper down (seen in a client: the Quest Log's bar was toggled instead)
local function child(id)
  if not panel then return nil end
  local w = panel:getChildById(id)
  if w then return w end
  local content = panel:getChildById('content')
  return content and content:getChildById(id) or nil
end

-- ---------------------------------------------------------------- the right column (O755)
local function rightPanels()
  local root = gameRoot()
  local rp = root and root:getChildById('gameRightPanels')
  return alive(rp) and rp or nil
end

-- the right panel columns the dock covers: every shown side panel of the right, two by default (L.columns; owner
-- 2026-12-08 "faça a barra ocupar 2 barras por padrão", game_rightpaneltoggle adds the second one). The map is anchored
-- left of them in the classic view, so the dock never covers it.
local function columnRect()
  local rp = rightPanels()
  if not rp then hasRightColumn = false return nil end
  local rects = {}
  for _, p in ipairs(rp:getChildren()) do
    if p:isVisible() then rects[#rects + 1] = p:getRect() end
  end
  local col = L.columns(rects)
  if not col and not isPhone() then
    hasRightColumn = false
    -- The desktop has no permanent columns. Size cleanly to the unified desktop width.
    local rr = gameRoot():getRect()
    local width = math.min(L.DESKTOP_WIDTH, rr.width)
    return {x = rr.x + rr.width - width, y = rr.y, width = width, height = rr.height}
  end
  hasRightColumn = col ~= nil
  return col
end

-- the windows of the right column: { widget } of each side panel's children
local function columnWindows()
  local out = {}
  local root = gameRoot()
  if not root then return out end
  local function scan(p)
    for _, w in ipairs(p:getChildren()) do
      local class = w.getClassName and w:getClassName() or ''
      if WINDOW_CLASSES[class] then out[#out + 1] = w end
    end
  end
  for _, id in ipairs({ 'gameRightPanels', 'gameLeftPanels' }) do
    local side = root:getChildById(id)
    for _, p in ipairs(side and side:getChildren() or {}) do scan(p) end
  end
  for _, id in ipairs({ 'horizontalLeftPanel', 'horizontalRightPanel' }) do
    local p = root:getChildById(id)
    if p then scan(p) end
  end
  return out
end

-- the minimap when the right column shows it: the dock starts under it
local function mapRect()
  -- the minimap spanning the columns (game_rightpaneltoggle) stands on the root, out of the column
  local rpt = rawget(_G, 'ChaosRightPanel')
  local spanned = rpt and rpt.minimapRect and rpt.minimapRect()
  if spanned then return spanned end
  for _, w in ipairs(columnWindows()) do
    if tostring(w:getId()):find(L.MINIMAP, 1, true) and w:isVisible() then return w:getRect() end
  end
  return nil
end

-- the right column shows only the minimap while the dock is enabled: every other window there hides (and comes back
-- when the dock is turned off)
-- the lifted container windows (L.liftsFromColumn) stand left of the column, under the minimap: placed when one more
-- is lifted, never while the player moves one (a drag that drops it on the map puts it back in a side panel, and the
-- next column cycle lifts it again)
local function placeLifted()
  local root = gameRoot()
  local keep, entries, others, entrySizes, otherSizes = {}, {}, {}, {}, {}
  for _, w in ipairs(lifted) do
    if alive(w) and w:isVisible() and root and same(w:getParent(), root) then
      keep[#keep + 1] = w
      local size = { width = w:getWidth(), height = w:getHeight() }
      if L.isEntryWindow(w:getId()) then
        entries[#entries + 1] = w
        entrySizes[#entrySizes + 1] = size
      else
        others[#others + 1] = w
        otherSizes[#otherSizes + 1] = size
      end
    end
  end
  lifted = keep
  local col = columnRect()
  if not col or not root then return end
  local rr = root:getRect()
  local map = mapRect()
  local top = map and (map.y + map.height + 2) or col.y
  local bottom = rr.y + rr.height - L.LIFT_GAP
  local dockOpen = alive(panel) and panel:isVisible()
  -- the fixed side panel (game_sidepanel, O1199) stands under the minimap too: the entry windows go left of it
  local side = modules.game_sidepanel
  local fixed = not dockOpen and side and side.rect and side.rect() or nil
  local right = L.entryRight(rr.x + rr.width, dockOpen or fixed ~= nil, dockOpen and panel:getX() or fixed and fixed.x or nil)
  local function put(list, places)
    for i, w in ipairs(list) do
      w:breakAnchors()
      w:setPosition(places[i])
      w:raise()
    end
  end
  put(entries, L.liftPlaces(right + L.LIFT_GAP, top, bottom, entrySizes))
  put(others, L.liftPlaces(col.x, top, bottom, otherSizes))
end

-- the goal tracker (game_goals) docks under the same minimap: told when an entry window (Party, VIP List, Battle List)
-- opens, closes, moves or grows, so the two never share the place (UI tour 2026-12-22: Party List over the tracker)
local function tellTracker()
  local goals = modules.game_goals
  if goals and goals.placeTracker then pcall(goals.placeTracker) end
end

local function watchEntry(w)
  if w.chaosDockWatched or not L.isEntryWindow(w:getId()) then return end
  w.chaosDockWatched = true
  if w.insertLuaCall then pcall(w.insertLuaCall, w, 'onGeometryChange') end
  connect(w, { onGeometryChange = tellTracker, onVisibilityChange = tellTracker, onDestroy = tellTracker })
end

local function lift(w)
  local root = gameRoot()
  if not root then return false end
  local ok = pcall(function()
    w:setParent(root)
    w.chaosDockLifted = true
  end)
  if not ok then return false end
  lifted[#lifted + 1] = w
  placeLifted()
  watchEntry(w)
  tellTracker()
  return true
end

local function keepColumn()
  if not st or isPhone() or not g_game.isOnline() then return end
  local heldIds = {}
  for _, rec in ipairs(held) do
    if alive(rec.widget) then heldIds[tostring(rec.widget:getId())] = true end
  end
  for _, w in ipairs(columnWindows()) do
    -- The parent column is hidden, so check the window's own visibility.
    local shown = w:isExplicitlyVisible()
    if shown and not st.enabled and L.hidesInColumn(w:getId(), heldIds) then
      lift(w)
    elseif shown and L.liftsFromColumn(w:getId(), asked) then
      lift(w)
    elseif shown and L.hidesInColumn(w:getId(), heldIds) then
      local seen = false
      for _, h in ipairs(columnHidden) do
        if same(h.widget, w) then seen = true break end
      end
      if not seen then columnHidden[#columnHidden + 1] = { widget = w } end
      pcall(w.hide, w)
    end
  end
end

-- a window keepColumn hid in the right column: it is open, only the column hides it. The dock takes it as an open one
-- and leaves its menu entry alone (V31, seen in a client 2026-11-27: the Skills entry toggles by the state of its side
-- button, which still says open, so running it closed the window and the dock showed "not available"). Taken out of
-- the list: its release puts it back open and keepColumn hides it again.
local function takeFromColumn(w)
  for i, h in ipairs(columnHidden) do
    if same(h.widget, w) then
      table.remove(columnHidden, i)
      return true
    end
  end
  return false
end

local function giveColumnBack()
  local list = columnHidden
  columnHidden = {}
  for _, h in ipairs(list) do
    if alive(h.widget) and h.widget:getParent() then pcall(h.widget.show, h.widget) end
  end
  -- the lifted container windows go back to a side panel, as the client opens them
  local up = lifted
  lifted = {}
  local gi = modules.game_interface
  for _, w in ipairs(up) do
    if alive(w) and w.chaosDockLifted then
      w.chaosDockLifted = nil
      if gi and gi.addToPanels then pcall(gi.addToPanels, w, 'always') end
    end
  end
end

-- the hub menu bar (client_chaos_topbar, O550) when it is shown: a dock under it starts below it
local function menuBarRect()
  local root = gameRoot()
  local bar = root and root:getChildById('chaosMenuBar')
  return alive(bar) and bar:isVisible() and bar:getRect() or nil
end

-- The hub hides the minimap until the frame after its card opens. A later
-- Quest Log close can restore it too. Only move a tracker that became covered.
local function clearQuestTracker()
  for _,w in ipairs(lifted) do
    if alive(w) and w:getId() == 'questTracker' and w:isVisible() and same(w:getParent(), gameRoot()) then
      local blockers = {}
      local mm = modules.game_minimap
      local widget = mm and rawget(mm, 'minimapWindow')
      local mini = alive(widget) and widget:isVisible() and widget:getRect() or mapRect()
      if mini then blockers[#blockers + 1] = mini end
      -- opened from the Quest Log the map is hidden and the tracker starts at the top, over the menu's buttons
      local bar = menuBarRect()
      if bar then blockers[#blockers + 1] = bar end
      local toast = g_ui.getRootWidget():getChildById('notificationPanel')
      if toast and toast:isVisible() then blockers[#blockers + 1] = toast:getRect() end
      for _,other in ipairs(lifted) do
        if other ~= w and alive(other) and other:isVisible() and L.isEntryWindow(other:getId()) then
          blockers[#blockers + 1] = other:getRect()
        end
      end
      local pos = L.trackerPosition(w:getRect(), gameRoot():getRect(), blockers)
      if pos then
        w:setPosition(pos)
        w:raise()
        tellTracker()
      end
      return
    end
  end
end

local function columnCycle()
  columnEvent = nil
  if not st or not g_game.isOnline() then return end
  keepColumn()
  clearQuestTracker()
  columnEvent = scheduleEvent(columnCycle, COLUMN_MS)
end

-- ---------------------------------------------------------------- finding a window
-- the visible windows a menu entry may have opened: children of the root, of the game root and of the side panels
local function windowsNow()
  local out = {}
  local function scan(parent, depth)
    for _, w in ipairs(alive(parent) and parent:getChildren() or {}) do
      local class = w.getClassName and w:getClassName() or ''
      if WINDOW_CLASSES[class] then
        if w:isVisible() and not same(w, panel) then out[#out + 1] = w end
      elseif depth > 0 then
        scan(w, depth - 1)
      end
    end
  end
  scan(g_ui.getRootWidget(), 0)
  scan(gameRoot(), 2) -- gameLeftPanels / gameRightPanels -> the panel containers -> their miniwindows
  return out
end

-- the window of a spec the module keeps where the dock can read it (or the one this entry opened last time)
local function findSpec(spec)
  local m = spec.module and modules[spec.module]
  if type(m) == 'table' then
    if spec.getter then
      local fn = rawget(m, spec.getter)
      if type(fn) == 'function' then
        local ok, w = pcall(fn)
        if ok and alive(w) then return w end
      end
    end
    for _, var in ipairs(spec.vars or {}) do
      local w = rawget(m, var)
      -- a widget (userdata in the client; a table with the widget calls on the test's fake engine)
      local widgetLike = type(w) == 'userdata' or (type(w) == 'table' and type(w.getClassName) == 'function')
      if widgetLike and alive(w) then return w end
    end
  end
  local w = known[spec.entry]
  if alive(w) then return w end
  known[spec.entry] = nil
  return nil
end

-- ---------------------------------------------------------------- the column layout of a window (chaosdockcolumn.lua)
local EDGE = { top = AnchorTop, bottom = AnchorBottom, left = AnchorLeft, right = AnchorRight }
local SETTERS = {
  width = { 'getWidth', 'setWidth' }, height = { 'getHeight', 'setHeight' },
  marginTop = { 'getMarginTop', 'setMarginTop' }, marginLeft = { 'getMarginLeft', 'setMarginLeft' },
  marginRight = { 'getMarginRight', 'setMarginRight' }, marginBottom = { 'getMarginBottom', 'setMarginBottom' },
  visible = { 'isExplicitlyVisible', 'setVisible' },
}

local function anchor(part, edge, target)
  local e = EDGE[edge]
  pcall(part.removeAnchor, part, e)
  if target then
    local id, to = COL.target(target)
    if id then pcall(part.addAnchor, part, e, id, EDGE[to]) end
  end
end

-- a label wraps at the column's edge and is as tall as its lines (O760); off, it has its own wrap and its .otui's
-- text-auto-resize again (rule.autoResize)
local function setWrap(part, on, wrap, autoResize)
  if on then
    pcall(part.setTextHorizontalAutoResize, part, false)
    pcall(part.setTextWrap, part, true)
    pcall(part.setTextVerticalAutoResize, part, true)
  else
    pcall(part.setTextVerticalAutoResize, part, false)
    pcall(part.setTextWrap, part, wrap == true)
    pcall(part.setTextAutoResize, part, autoResize == true)
  end
end

local function setProp(part, key, value)
  if key == 'wrap' then
    if value == true then setWrap(part, true) end
    return
  end
  local s = SETTERS[key]
  local fn = s and part[s[2]]
  if fn then pcall(fn, part, value) end
end

local function getProp(part, key)
  local s = SETTERS[key]
  local fn = s and part[s[1]]
  if not fn then return nil end
  local ok, v = pcall(fn, part)
  return ok and v or nil
end

-- the parts of the window as the column wants them; what they were is kept in rec.layoutSaved
local function layoutIn(rec, layout)
  local w = rec.widget
  rec.layoutSaved = {}
  for _, rule in ipairs(layout.rules or {}) do
    local part = w:recursiveGetChildById(rule.id)
    if part then
      local saved = { part = part, rule = rule, props = {} }
      for _, key in ipairs({ 'width', 'height' }) do saved.props[key] = getProp(part, key) end
      if rule.col.wrap then
        local ok, wrap = pcall(part.getTextWrap, part)
        saved.wrap = { wrap = ok and wrap == true }
      end
      for key in pairs(rule.col) do
        if SETTERS[key] and saved.props[key] == nil then saved.props[key] = getProp(part, key) end
      end
      for _, edge in ipairs(COL.EDGES) do
        if rule.col[edge] ~= nil then anchor(part, edge, rule.col[edge]) end
      end
      for key, value in pairs(rule.col) do
        if SETTERS[key] then setProp(part, key, value) end
      end
      if rule.col.wrap then setProp(part, 'wrap', true) end
      rec.layoutSaved[#rec.layoutSaved + 1] = saved
    end
  end
end

-- every part back: its anchors (home), then its own size, margins and visibility
local function layoutOut(rec)
  for i = #(rec.layoutSaved or {}), 1, -1 do
    local saved = rec.layoutSaved[i]
    local part = saved.part
    if alive(part) then
      for _, edge in ipairs(COL.EDGES) do
        local home = saved.rule.home and saved.rule.home[edge]
        if home ~= nil then anchor(part, edge, home) end
      end
      if saved.wrap then setWrap(part, false, saved.wrap.wrap, saved.rule.autoResize) end
      for key, value in pairs(saved.props) do setProp(part, key, value) end
    end
  end
  rec.layoutSaved = nil
end

-- ---------------------------------------------------------------- holding and giving back
local function setChrome(w, rec, hide)
  for _, id in ipairs(CHROME) do
    local c = w:getChildById(id)
    if c then
      if hide then
        -- its own state: a window taken while hidden (the Inventory panel, O755) has every part hidden by its parent
        rec.chrome[id] = c.isExplicitlyVisible and c:isExplicitlyVisible() or c:isVisible()
        c:hide()
      elseif rec.chrome[id] then
        c:show()
      end
    end
  end
end

-- a window (not a miniwindow) shows without its own frame, title and wide padding in the dock: the dock has a frame and
-- the title, and one column has no room for both (O755). Given back, all of it returns.
local PADS = { 'Top', 'Left', 'Right', 'Bottom' }
local function frame(rec, strip)
  local w = rec.widget
  if rec.mini or not alive(w) then return end
  if strip then
    rec.frame = { text = w.getText and w:getText() or nil, image = w.getImageSource and w:getImageSource() or nil, pad = {} }
    for _, side in ipairs(PADS) do
      local get = w['getPadding' .. side]
      rec.frame.pad[side] = get and get(w) or nil
    end
    if rec.frame.text ~= nil then pcall(w.setText, w, '') end
    if rec.frame.image ~= nil then pcall(w.setImageSource, w, '') end
    for _, side in ipairs(PADS) do
      local set = w['setPadding' .. side]
      if set then pcall(set, w, 2) end
    end
  elseif rec.frame then
    local f = rec.frame
    rec.frame = nil
    if f.text then pcall(w.setText, w, f.text) end
    if f.image and f.image ~= '' then pcall(w.setImageSource, w, f.image) end
    for _, side in ipairs(PADS) do
      local set = w['setPadding' .. side]
      if set and f.pad[side] then pcall(set, w, f.pad[side]) end
    end
  end
end

-- the module's own hook for a docked window (spec.docked: the Inventory panel hides its title bar and tab row)
local function dockedHook(rec, on)
  local m = rec.spec and rec.spec.docked and rec.spec.module and modules[rec.spec.module]
  local fn = type(m) == 'table' and rawget(m, rec.spec.docked) or nil
  if type(fn) == 'function' then pcall(fn, on) end
end

-- the scroll area back to the top, its bar hidden (no window, or one that fits)
local function resetScroll(scroll)
  local scroller, bar = child('scroller'), child('scrollBar')
  if bar then
    pcall(bar.setValue, bar, 0)
    bar:setVisible(scroll == true)
  end
  if scroller then scroller:setMarginRight(scroll and L.SCROLL or 0) end
end

-- a held window in the scroll area at the column's width: one that fits fills the room (a miniwindow always does: it
-- scrolls its own contents), one taller keeps its height (its column layout's or its own) and the bar scrolls it
local function fit(rec, scroll)
  local w = rec.widget
  if not alive(w) or (rec.fitted and rec.scroll == scroll) then return end
  rec.fitted, rec.scroll = true, scroll
  w:breakAnchors()
  w:setMargin(0)
  w:addAnchor(AnchorTop, 'parent', AnchorTop)
  w:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  w:addAnchor(AnchorRight, 'parent', AnchorRight)
  if scroll then w:setHeight(rec.height) else w:addAnchor(AnchorBottom, 'parent', AnchorBottom) end
  resetScroll(scroll)
end

local function release(rec)
  local w = rec.widget
  if not alive(w) then return end
  releasing = true
  pcall(function()
    if rec.onVisible then disconnect(w, { onVisibilityChange = rec.onVisible }) end
    layoutOut(rec)
    dockedHook(rec, false)
    frame(rec, false)
    setChrome(w, rec, false)
    if w.setDraggable and rec.draggable ~= nil then w:setDraggable(rec.draggable) end
    w.chaosRmlSkip = rec.rmlSkip
    w:breakAnchors()
    if alive(rec.home) then
      -- back at its place among the home's children (a side panel keeps its order), as game_chaoslayout moves them
      local cur = w:getParent()
      if cur then cur:removeChild(w) end
      rec.home:insertChild(math.min(rec.index or 1, rec.home:getChildCount() + 1), w)
    end
    w:setSize(rec.size)
    if not rec.mini and rec.pos then w:setPosition(rec.pos) end
    if rec.wasVisible ~= true and rec.mini and type(w.close) == 'function' then
      -- a side window the dock opened through its entry closes the way its module does (its onClose): hidden only, the
      -- module still thought it open and its next toggle closed it (V31: Skills "not available" on the second visit)
      w:close()
    else
      w:setVisible(rec.wasVisible == true)
    end
    if alive(rec.home) and rec.home.fitAll then pcall(rec.home.fitAll, rec.home, w) end
  end)
  releasing = false
end

local function releaseAll()
  if desktopInv then
    desktopInv = false
    local panels = modules.game_cinderspanels
    if panels and panels.detachInventory then pcall(panels.detachInventory) end
  end
  local list = held
  held = {}
  for i = #list, 1, -1 do release(list[i]) end
  resetScroll(false)
  keepColumn() -- a window given back to the right column hides there again (O755)
end

local function hold(w, spec, wasVisible)
  local content = child('scroller') or child('content')
  if not content then return end
  local home = w:getParent()
  local rec = {
    widget = w, spec = spec, home = home, index = home and home.getChildIndex and home:getChildIndex(w) or 1,
    wasVisible = wasVisible, size = w:getSize(), pos = w:getPosition(), chrome = {}, rmlSkip = w.chaosRmlSkip,
    mini = (w.getClassName and w:getClassName() or '') == 'UIMiniWindow',
    draggable = w.isDraggable and w:isDraggable() or nil,
  }
  local layout = not isPhone() and COL.layout(spec.entry) or nil
  rec.height = L.heightIn(layout, rec.size.height)
  known[spec.entry] = w
  setChrome(w, rec, true)
  if w.setDraggable then w:setDraggable(false) end
  w.chaosRmlSkip = true -- the RmlUi mirror (client_chaos_rmlmirror) leaves a docked window in OTUI
  w:setParent(content)
  if not isPhone() then frame(rec, true) end
  if layout then layoutIn(rec, layout) end
  dockedHook(rec, true)
  -- anchored by fit() from relayout(), which knows the room (adopt calls it right after)
  w:breakAnchors()
  w:addAnchor(AnchorTop, 'parent', AnchorTop)
  w:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  w:addAnchor(AnchorRight, 'parent', AnchorRight)
  w:show()
  -- the window's own close (Escape, a button of its own) closes the dock
  -- The engine also calls it when an ancestor hides (the dock panel itself, cinema mode Ctrl+Shift+H): the window is
  -- then still explicitly visible, and that is no close. Before, cinema mode closed the dock and showed its empty panel
  -- again when it ended (seen in a client 2026-11-27, V36).
  rec.onVisible = function(widget, visible)
    if visible or releasing then return end
    if widget and widget.isExplicitlyVisible and widget:isExplicitlyVisible() then return end
    scheduleEvent(function() M.close() end, 1)
  end
  connect(w, { onVisibilityChange = rec.onVisible })
  held[#held + 1] = rec
end

-- ---------------------------------------------------------------- geometry
local function hotbarRect()
  local hb = rawget(_G, 'ChaosHotbar')
  local ok, w = pcall(function() return hb and hb.getWidget and hb.getWidget() end)
  return ok and alive(w) and w:getRect() or nil
end

-- the toasts (game_chaosnotify) and the How it works card (game_howitworks) keep left of the dock: they are told when the
-- width it covers changes
local function tellToasts()
  local cover = M.coverRight()
  if cover == coverNotified then return end
  coverNotified = cover
  local n = modules.game_chaosnotify
  local fn = n and rawget(n, 'repositionNotifications')
  if type(fn) == 'function' then pcall(fn) end
  local h = modules.game_howitworks
  local place = h and rawget(h, 'reposition')
  if type(place) == 'function' then pcall(place) end
  tellTracker()
end

-- the tabs and the sub tabs share the column's row (O755: five tabs in one column)
local function sizeTabs(width)
  local room = width - 2 * L.PAD
  -- the panel's own padding when the engine gives it (a phone sheet has 8 at the sides): the grid must fit the content
  local ok, pl, pr = pcall(function() return panel:getPaddingLeft(), panel:getPaddingRight() end)
  if ok and tonumber(pl) and tonumber(pr) and pl + pr > 0 then room = width - pl - pr end
  local tw = L.share(#L.TABS, room)
  for _, t in ipairs(L.TABS) do
    local b = tabButtons[t.id]
    if alive(b) then b:setWidth(tw) end
  end
  local subs = child('subs')
  if subs then
    local list = subs:getChildren()
    local cols = L.subCols(#list, room)
    local sw = L.share(cols, room)
    local layout = subs.getLayout and subs:getLayout()
    if layout and layout.setCellSize then pcall(layout.setCellSize, layout, { width = sw, height = L.subHeight(isPhone()) }) end
    for _, b in ipairs(list) do b:setWidth(sw) end
  end
end

local function dockChromeHeight()
  local title, tabs, subs, rule = child('title'), child('tabs'), child('subs'), child('rule')
  if not title or not tabs then return nil end
  local h = 8 + (title:getHeight() or 24) + (tabs:getMarginTop() or 4) + (tabs:getHeight() or 32)
  if subs and subs.isExplicitlyVisible and subs:isExplicitlyVisible() then
    h = h + (subs:getMarginTop() or 4) + (subs:getHeight() or 24)
  end
  h = h + (rule and (rule:getMarginTop() or 4) + (rule:getHeight() or 1) or 5) + 4
  return h
end

local function currentSpec()
  local t = st and L.tab(st.tab)
  return t and t.windows[L.subOf(st, t.id)] or nil
end

local function relayout()
  if not alive(panel) then return end
  local root = gameRoot()
  if not root then return end
  local rr = root:getRect()
  local phone = isPhone()
  local width = L.width(columnRect(), rr.x + rr.width, phone, rr.width)
  local bottom, top = 0, 0
  if not phone then
    local left = rr.x + rr.width - width
    bottom = L.bottomMargin(left, hotbarRect(), rr.y + rr.height)
    top = math.max(L.topMargin(left, menuBarRect(), rr.y), L.mapMargin(mapRect(), rr.y))
  end
  local compact = not phone and not hasRightColumn
  if compact then
    pcall(panel.removeAnchor, panel, AnchorBottom)
    local availH = math.max(200, rr.height - top - bottom)
    local chrome = dockChromeHeight() or 75
    local panels = modules.game_cinderspanels
    local spec = currentSpec()
    local rec = held[1]
    local isFloat = floated ~= nil or (spec ~= nil and L.fitOf(spec, false) == 'float')
    local wantContentH
    if desktopInv and panels and panels.inventoryHeight then
      wantContentH = panels.inventoryHeight(availH - chrome)
    elseif not isFloat then
      wantContentH = rec and rec.height or 560
    end
    local wantH = L.desktopHeight(availH, chrome, wantContentH, isFloat)
    panel:setHeight(wantH)
    panel:setWidth(width)
    panel:setMarginBottom(0)
    panel:setMarginTop(top)
    if rec then fit(rec, L.scrolls(rec.mini, rec.height, math.max(0, wantH - chrome))) end
  else
    pcall(panel.addAnchor, panel, AnchorBottom, 'parent', AnchorBottom)
    local rec = held[1]
    if rec then
      local content = child('content')
      local chrome = content and (panel:getHeight() - content:getHeight()) or nil
      fit(rec, L.scrolls(rec.mini, rec.height, L.room(rr.height, top, bottom, chrome)))
    end
    panel:setWidth(width)
    panel:setMarginBottom(bottom)
    panel:setMarginTop(top)
  end
  sizeTabs(width)
  tellToasts()
end

-- a window too wide for the column (fit 'float': Market, Store) opens on its own, centred in the game left of the dock
local function placeFloat(w)
  if not alive(w) then return end
  local fit = modules.client_chaos_screenfit
  if fit and fit.side and fit.side(w) then
    w.chaosPlaced = true -- it opens at the left edge like every window of that side
    w.chaosCentreDone = nil
    fit.place(w)
    w:raise()
    return
  end
  local root = gameRoot()
  local rr = root and root:getRect()
  if not rr then return end
  local room = rr.width - M.coverRight()
  local x = math.max(rr.x, rr.x + math.floor((room - w:getWidth()) / 2))
  local y = math.max(rr.y, rr.y + math.floor((rr.height - w:getHeight()) / 2))
  w:breakAnchors()
  w:setPosition({ x = x, y = y })
  w:raise()
end

-- ---------------------------------------------------------------- drawing
local function setGlyph(widget, name, tint)
  local all = modules.client_chaos_topbar and rawget(modules.client_chaos_topbar, 'ChaosTopBarGlyphs')
  local atlas = all and all.bar
  local cell = atlas and atlas.slots[name]
  if not widget or not cell then return end
  widget:setImageSource(GLYPHS)
  widget:setImageClip(string.format('%d %d %d %d', cell[1], cell[2], atlas.cell, atlas.cell))
  widget:setImageColor(tint)
end

local function drawTabs()
  for _, t in ipairs(L.TABS) do
    local b = tabButtons[t.id]
    if alive(b) then
      local on = st.open and st.tab == t.id
      b:setChecked(on)
      setGlyph(b:getChildById('glyph'), t.glyph, on and kitColor('accent', '#ec8233') or kitColor('text.muted', '#9b8c77'))
    end
  end
end

local function drawSubs()
  local subs = child('subs')
  if not subs then return end
  subs:destroyChildren()
  local t = L.tab(st.tab)
  local many = t and #t.windows > 1
  local room = alive(panel) and (panel:getWidth() - 2 * L.PAD) or 0
  subs:setVisible(many == true)
  pcall(subs.setMarginTop, subs, many and 4 or 0)
  subs:setHeight(many and L.subsHeight(#t.windows, isPhone(), room) or 0)
  if not many then return end
  local current = L.subOf(st, t.id)
  for i, spec in ipairs(t.windows) do
    local b = g_ui.createWidget('ChaosDockSub', subs)
    b:setText(tr(spec.entry))
    b:setTooltip(tr(spec.entry))
    b:setChecked(i == current)
    b.onClick = function() M.dispatch(L.pickSub(st, i)) end
  end
end

local function setNote(text)
  local note = child('note')
  if not note then return end
  note:setText(text or '')
  note:setVisible(text ~= nil)
end

-- ---------------------------------------------------------------- showing a tab
local function stopPoll()
  if pollEvent then removeEvent(pollEvent) pollEvent = nil end
end

-- a window that opened on its own (too wide) goes with its tab, if the dock opened it
local function dropFloat()
  local f = floated
  floated = nil
  if f and f.opened and alive(f.widget) and f.widget:isVisible() then pcall(f.widget.hide, f.widget) end
end

local function adopt(w, spec, wasVisible)
  if L.fitOf(spec, isPhone()) == 'float' then
    floated = { widget = w, opened = not wasVisible }
    setNote(tr(L.FLOAT_NOTE))
    relayout()
    placeFloat(w)
    return
  end
  hold(w, spec, wasVisible)
  setNote(nil)
  relayout()
end

local function useDesktopInventory(spec)
  if not spec or spec.entry ~= 'Inventory' or isPhone() or hasRightColumn then return false end
  local panels = modules.game_cinderspanels
  return panels and type(panels.isDesktop) == 'function' and type(panels.attachInventory) == 'function' and panels.isDesktop()
end

local function showDockedSpecPage(spec)
  if not spec or not spec.page or not spec.module then return end
  local m = modules[spec.module]
  if type(m) == 'table' and type(m.showDockedPage) == 'function' then pcall(m.showDockedPage, spec.page) end
end

local function showCurrent()
  stopPoll()
  releaseAll()
  dropFloat()
  local t = L.tab(st.tab)
  local spec = t and t.windows[L.subOf(st, t.id)]
  local title = child('title')
  if title then title:setText(spec and tr(spec.entry) or '') end
  drawTabs()
  drawSubs()
  setNote(nil)
  relayout()
  if not spec then return end
  if useDesktopInventory(spec) then
    local panels = modules.game_cinderspanels
    desktopInv = true
    relayout()
    local hint = panels.shortcut and panels.shortcut('I')
    if title then title:setText(tr('Inventory') .. (hint and '     [ ' .. hint .. ' ]' or '')) end
    resetScroll(false)
    local scroller = child('scroller')
    local invH = panels.inventoryHeight and panels.inventoryHeight(math.max(0, panel:getHeight() - (dockChromeHeight() or 75))) or 560
    panels.attachInventory(scroller, invH)
    return
  end
  local w = findSpec(spec)
  if w and not w:isVisible() and takeFromColumn(w) then
    showDockedSpecPage(spec)
    adopt(w, spec, true)
    return
  end
  if w and (w:isVisible() or spec.hidden) then
    showDockedSpecPage(spec)
    adopt(w, spec, w:isVisible())
    return
  end
  -- not open: its menu entry opens it (the module fills it as it always does), then the dock takes it
  local before = windowsNow()
  local bar = topbar()
  if bar and bar.runRaw then pcall(bar.runRaw, spec.entry) end
  local tries = 0
  local function look()
    pollEvent = nil
    if not st.open then return end
    local found = findSpec(spec)
    if not (found and found:isVisible()) then found = L.pickNew(before, windowsNow(), same) end
    if found then
      showDockedSpecPage(spec)
      adopt(found, spec, false)
      return
    end
    tries = tries + 1
    if tries < POLL_TRIES then pollEvent = scheduleEvent(look, POLL_MS) return end
    setNote(tr('This window is not available now.'))
    relayout()
  end
  look()
end

-- ---------------------------------------------------------------- open, close, slide
local function stopSlide()
  if slideEvent then removeEvent(slideEvent) slideEvent = nil end
end

local function slide(out, done)
  stopSlide()
  if not alive(panel) then return end
  local steps = L.slide(panel:getWidth())
  local i = 0
  local function step()
    slideEvent = nil
    if not alive(panel) then return end
    i = i + 1
    local margin = out and steps[#steps - i + 1] or steps[i]
    if out and i == #steps then margin = -panel:getWidth() end
    panel:setMarginRight(margin or 0)
    if i < #steps then slideEvent = scheduleEvent(step, SLIDE_MS) elseif done then done() end
  end
  step()
end

local function tick()
  tickEvent = nil
  if not st or not st.open or not alive(panel) then return end
  relayout()
  tickEvent = scheduleEvent(tick, TICK_MS)
end

local function refreshCover()
  local rpt = rawget(_G, 'ChaosRightPanel')
  if rpt and rpt.refreshWindowCover then pcall(rpt.refreshWindowCover) end
end

local function openPanel()
  if not alive(panel) then return end
  local panels = modules.game_cinderspanels
  if panels and panels.releaseInventory then panels.releaseInventory() end
  refreshCover()
  local wasShown = panel:isVisible()
  if not wasShown then
    local fit = modules.client_chaos_screenfit
    if fit and fit.sideOpened then fit.sideOpened('right', panel:getWidth()) end
  end
  keepColumn()
  relayout()
  panel:show()
  panel:raise()
  if not wasShown then
    panel:setMarginRight(-panel:getWidth())
    slide(false)
  end
  showCurrent()
  if not tickEvent then tickEvent = scheduleEvent(tick, TICK_MS) end
end

function M.close(keepCover)
  stopPoll()
  if st then st.open = false end
  releaseAll()
  dropFloat()
  if not keepCover then refreshCover() end
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  if alive(panel) and panel:isVisible() then
    drawTabs()
    slide(true, function()
      if alive(panel) then panel:hide() end
      if not keepCover then refreshCover() end
      tellToasts()
    end)
  else
    tellToasts()
  end
end

-- runs an action of chaosdocklogic.lua (route, toggle, pickTab, pickSub)
function M.dispatch(action)
  if not action or not st then return false end
  write(L.apply(st, action))
  if action.close then M.close() else openPanel() end
  return true
end

-- ---------------------------------------------------------------- the menu and the keys
-- client_chaos_topbar asks before it runs an entry: true when the dock took it (it opened or closed the dock)
-- Both the card and the Quest Log button pass the base miniwindow here.
-- Never dispatch a menu action from this path (the base toggle is its fallback).
-- The tracker is the text of game_goals over the map (owner 2026-12-23); the base miniwindow, which this server never
-- fills, stays closed and only opens in a client without that module.
function M.toggleQuestTracker(w)
  local goals = modules.game_goals
  local toggle = goals and rawget(goals, 'toggleTracker')
  if toggle then
    local ok, taken = pcall(toggle)
    if ok and taken then
      if alive(w) and w:isVisible() then w:close() end
      return true
    end
  end
  if not st or not st.enabled or isPhone() or not alive(w) or not gameRoot() then return false end
  if w:isVisible() then
    w:close()
  else
    takeFromColumn(w)
    placeLifted() -- discard a previous closed instance
    w:open()
    if not lift(w) then return false end
    scheduleEvent(clearQuestTracker, 50) -- after the hub releases its map cover
    return true
  end
  return true
end

-- an entry of L.COLUMN_ENTRIES (Battle List, VIP List) while the column hides its window: the press shows it lifted out of
-- the column (open but hidden there: shown without its entry, which would close it), a press on the lifted one closes it,
-- a closed one opens through its entry and the next column cycle lifts it. True when the dock took the press.
local function routeColumnEntry(text)
  local ids = L.columnEntry(text)
  if text == 'Quest Tracker' then
    local root = gameRoot()
    return M.toggleQuestTracker(root and root:recursiveGetChildById(ids[1]))
  end
  if not ids or not st.enabled or isPhone() then return false end
  for _, id in ipairs(ids) do asked[id] = true end
  for _, w in ipairs(lifted) do
    if alive(w) and L.entryHas(ids, w:getId()) and w:isVisible() then
      for _, id in ipairs(ids) do asked[id] = nil end
      if not pcall(w.close, w) then pcall(w.hide, w) end
      return true
    end
  end
  for _, w in ipairs(columnWindows()) do
    if L.entryHas(ids, w:getId()) and (w:isExplicitlyVisible() or takeFromColumn(w)) then
      takeFromColumn(w)
      pcall(w.show, w)
      lift(w)
      return true
    end
  end
  if columnEvent then removeEvent(columnEvent) end
  columnEvent = scheduleEvent(columnCycle, 50) -- the entry opens it in the column: lift it before it is seen there
  return false
end

function M.route(text)
  if not st or not alive(panel) or not g_game.isOnline() then return false end
  if routeColumnEntry(text) then return true end
  if st.open and L.releaseForOther(held, text) then M.close() end
  return M.dispatch(L.route(st, text))
end

function M.toggle() return M.dispatch(st and L.toggle(st)) end
function M.openTab(id) return M.dispatch(st and L.pickTab(st, id, false)) end
function M.isEnabled() return st ~= nil and st.enabled end
function M.isOpen() return st ~= nil and st.open end
function M.currentTab() return st and st.tab or nil end
function M.handles(text) return st ~= nil and st.enabled and L.tabOf(text) ~= nil end

-- a bag the player opened (game_bagpanel): the dock shows the Inventory, unless it already does (O755: the panel has no
-- window of its own). restoring / quiet: opened by the login restore or a pinned bag's reopen.
function M.bagOpened(restoring, quiet)
  local panels = modules.game_cinderspanels
  if panels and panels.isOpen and panels.isOpen('I') then return false end
  if not st or not alive(panel) or not g_game.isOnline() then return false end
  if not L.bagOpensDock(st, restoring, quiet, now() - startedAt) then return false end
  return M.openTab('equip')
end

-- the width the dock covers at the right of the game screen (0 when closed), for the toasts of game_chaosnotify
function M.coverRight()
  if not st or not st.open or not alive(panel) or not panel:isVisible() or isPhone() then return 0 end
  return panel:getWidth()
end

-- a window the shop tab opened beside the dock (closing the dock closes it)
function M.owns(w) return floated ~= nil and floated.widget == w end

-- the rects of the entry windows (Party, VIP List, Battle List) that stand lifted under the minimap now, for the goal
-- tracker of game_goals (GoalsView.trackerDock)
function M.liftedRects()
  local out = {}
  local root = gameRoot()
  for _, w in ipairs(root and root:getChildren() or {}) do
    if w.chaosDockLifted and w:isVisible() and L.isEntryWindow(w:getId()) then out[#out + 1] = w:getRect() end
  end
  return out
end

-- the windows the dock holds now, for game_chaoslayout (a miniwindow is saved in the side panel it came from)
function M.held()
  local out = {}
  for _, rec in ipairs(held) do
    if alive(rec.widget) then out[#out + 1] = { widget = rec.widget, home = rec.home, index = rec.index, visible = rec.wasVisible,
        height = rec.size.height } end
  end
  return out
end

-- the window opened on its own beside the dock (Market, Store), for the tour of test_docktour
function M.floating()
  return floated and alive(floated.widget) and floated.widget or nil
end

local function unbindKeys()
  for key, fn in pairs(boundKeys) do pcall(g_keyboard.unbindKeyDown, key, fn) end
  boundKeys = {}
end

local function bindKeys()
  unbindKeys()
  if not st or not st.enabled or isPhone() then return end
  for _, k in ipairs(L.hotkeys()) do
    local fn = function()
      local panels = modules.game_cinderspanels
      if panels and panels.occupied and panels.occupied('I') then return false end
      if k.tab then M.dispatch(L.pickTab(st, k.tab, true)) else M.toggle() end
      return true
    end
    boundKeys[k.key] = fn
    g_keyboard.bindKeyDown(k.key, fn)
  end
end

-- the option of the Layout options window (game_hotbar): off gives the floating windows and the right column back
function M.setEnabled(on)
  if not st then return end
  st.enabled = on ~= false
  write({ [L.SETTING_ENABLED] = st.enabled and 'true' or 'false' })
  if not st.enabled then
    M.close()
    giveColumnBack()
    local bp = modules.game_bagpanel
    local show = bp and rawget(bp, 'showWindow')
    if type(show) == 'function' then pcall(show) end
  else
    keepColumn()
  end
  if g_game.isOnline() then bindKeys() end
end

-- ---------------------------------------------------------------- building
local function build()
  if alive(panel) then return end
  local root = gameRoot()
  if not root then return end
  panel = g_ui.createWidget('ChaosDockPanel', root)
  panel.chaosNoMirror = true
  panel:hide()
  local tabs = child('tabs')
  tabButtons = {}
  for _, t in ipairs(L.TABS) do
    local b = g_ui.createWidget('ChaosDockTab', tabs)
    b:setId('chaosDockTab_' .. t.id)
    b:getChildById('label'):setText(tr(t.name))
    b:setTooltip(t.key and (tr(t.name) .. ' (' .. t.key .. ')') or tr(t.name))
    b.onClick = function() M.dispatch(L.pickTab(st, t.id, false)) end
    tabButtons[t.id] = b
  end
  local x = child('closeX')
  if x then x.onClick = function() M.close() end end
  drawTabs()
end

local function onGameStart()
  -- the character's own dock: its tab, windows and whether it was open (O755)
  local enabled = st and st.enabled
  st = L.newState(read, charName())
  if enabled ~= nil then st.enabled = enabled end
  startedAt = now()
  build()
  bindKeys()
  keepColumn()
  if columnEvent then removeEvent(columnEvent) end
  columnEvent = scheduleEvent(columnCycle, COLUMN_MS)
  -- open again as it was left, after the login has put the windows back
  if reopenEvent then removeEvent(reopenEvent) end
  if isPhone() and st.enabled and st.wasOpen then
    reopenEvent = scheduleEvent(function()
      reopenEvent = nil
      if st and not st.open and g_game.isOnline() then M.toggle() end
    end, 3000)
  end
end

local function onGameEnd()
  if reopenEvent then removeEvent(reopenEvent) reopenEvent = nil end
  if columnEvent then removeEvent(columnEvent) columnEvent = nil end
  -- the logout closes the dock without a write: the character's saved state stays (it opens again at the next entry)
  M.close()
  stopSlide()
  unbindKeys()
  if alive(panel) then panel:destroy() end
  panel, tabButtons, known, columnHidden, lifted, asked = nil, {}, {}, {}, {}, {}
end

function M.init()
  g_ui.importStyle('chaosdock')
  st = L.newState(read)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function M.terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  giveColumnBack()
  onGameEnd()
  st = nil
end

function init() M.init() end
function terminate() M.terminate() end
function closeDock() M.close() end
