-- On desktop only the windows float over the world. Keep the engine's containers
-- for layout persistence, never as visible columns. Phones retain the edge control.
--  * The map overlay (game_mapoverlay, Tab) hides the minimap while it is open, in its column or floating; its
--    setShown calls M.onMapOverlay on open and close.
--  * Cinema mode (Ctrl+Shift+H, client_chaos_streamer) hides the button with everything else.
--  * A full-screen window (the passive tree, game_passivetree) covers the game: M.setCover(key, true) on its open hides
--    the minimap and the button (they stand on the game root and the tick raised them over it, UI tour 2026-12-10),
--    M.setCover(key, false) on its close shows the minimap again when the cover hid it.
-- Global ChaosRightPanel: init, terminate, toggle, hide, show(quiet), isHidden, setCover(key, on), isCovered.
ChaosRightPanel = ChaosRightPanel or {}
local M = ChaosRightPanel
local C = ChaosRightPanelCore

local MIGRATE_MS = 3500 -- after the base login restore and game_chaoslayout's (the panels and windows are back)
local TICK_MS = 700

local button
local state
local hiddenPanels = {} -- the side panels this module hid
local openBefore = {}   -- the ids of the windows open in the columns when they hid
local tickEvent, migrateEvent
local watched
local overlayHid -- the minimap window hidden while the map overlay (game_mapoverlay) is open
local floating -- the minimap out of its column: { widget, home, placeholder, size, buttons, mode = float | span }
local fullOpen = false -- game_minimap's full map view is open (its minimap widget fills the game root)
local fullWrap -- { m, orig, fn }: game_minimap.toggleFullMap wrapped to report the full map open / closed
local covers = {} -- { [key] = true }: the full-screen windows open now (M.setCover)
local coverHid    -- the minimap window hidden by a cover

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

-- the full map of game_minimap is open: the base module's own flag (fullmapView of its sandbox)
local function fullMapOn()
  local m = modules and modules.game_minimap
  return type(m) == 'table' and rawget(m, 'fullmapView') == true
end

local function isPhone()
  return g_app.isMobile and g_app.isMobile() or false
end

local function iface()
  return modules and modules.game_interface
end

local function gameRoot()
  local gi = iface()
  return gi and gi.getRootPanel and gi.getRootPanel() or nil
end

local function rightPanels()
  local r = gameRoot()
  local rp = r and r:getChildById('gameRightPanels')
  return alive(rp) and rp or nil
end

local function dock()
  local m = modules and modules.game_chaosdock
  return m and rawget(m, 'ChaosDock') or nil
end

local function cinemaOn()
  local c = rawget(_G, 'ChaosCinema')
  return c and c.isOn and c.isOn() or false
end

local function charName()
  local ok, name = pcall(function() return g_game.getCharacterName() end)
  return ok and name and name ~= '' and name or nil
end

local function load()
  local ok, node = pcall(g_settings.getNode, C.NODE)
  state = C.normalize(ok and node or nil)
  if not isPhone() then state.hidden, state.dock = true, false end
end

local function save()
  pcall(g_settings.setNode, C.NODE, { hidden = state.hidden, dock = state.dock, migrated = state.migrated, floatSize = state.floatSize })
end

-- saves only floatSize (desktop forces state.hidden = true in memory without changing the saved mobile preference)
local function saveFloatSize()
  local ok, prev = pcall(g_settings.getNode, C.NODE)
  local node = type(ok and prev) == 'table' and prev or { hidden = state.hidden, dock = state.dock, migrated = state.migrated }
  pcall(g_settings.setNode, C.NODE, {
    hidden = node.hidden, dock = node.dock, migrated = node.migrated or state.migrated, floatSize = state.floatSize,
  })
end

-- the ids of the windows open in the right side panels (shown on their own: a window the dock hid is not; the minimap
-- floats while hidden, so it is never a new one)
local function openWindows()
  local out = {}
  local rp = rightPanels()
  for _, p in ipairs(rp and rp:getChildren() or {}) do
    for _, w in ipairs(p:getChildren()) do
      local class = w.getClassName and w:getClassName() or ''
      local shown = w.isExplicitlyVisible and w:isExplicitlyVisible()
      local id = tostring(w:getId())
      if (class == 'UIMiniWindow' or class == 'UIWindow') and shown and not id:find('minimapWindow', 1, true) then
        out[#out + 1] = id
      end
    end
  end
  return out
end

-- ---------------------------------------------------------------- the button
local function drawButton()
  if not alive(button) then return end
  local d = dock()
  local phoneSheet = isPhone() and d and d.isOpen and d.isOpen()
  local b = C.button(state.hidden, g_game.isOnline(), cinemaOn() or phoneSheet or fullOpen or C.covered(covers))
  button:setVisible(b.visible)
  button:setTooltip(b.tip == C.SHOW_TEXT and tr('Show panel') or tr('Hide panel'))
  local glyph = button:getChildById('glyph')
  if glyph then glyph:setImageClip(C.clip(b.cell)) end
  if b.visible then button:raise() end
end

-- ---------------------------------------------------------------- the minimap: over the map while hidden, across the columns
-- The minimap window leaves its column (a stand-in keeps its place there: the base layout save reads the panel's
-- children, getType miniMap, as game_minimap's own expansion does) in two cases (ChaosRightPanelCore.minimapMode):
--  * 'float': the columns are hidden; it stands over the map's top right corner at its own size (C.floatPlace);
--  * 'span': two or more columns are shown and the others hold no window (the dock keeps them to the minimap); it spans
--    every column at its own height (owner 2026-12-08 "faça o mapa acompanhar o tamanho da barra": the view widens,
--    the height stays, so the dock under it does not move down; C.spanPlace).
-- Otherwise it is in its column as the base client lays it. Out of its column its vertical expansion hides; over the
-- map its expand button steps its size (C.nextFloatSize) and its resize border moves to the left edge (floatBorder).
local MAP_BUTTONS = { 'expandMap', 'expandMapVertical' } -- the base expansion would act on the window out of its panel

-- the minimap window when it stands in a right side panel (not one the base expansion detached)
local function columnMinimap()
  local root = gameRoot()
  if not root then return end
  for _, id in ipairs({ 'gameRightPanels', 'gameLeftPanels' }) do
    local side = root:getChildById(id)
    for _, p in ipairs(side and side:getChildren() or {}) do
      for _, w in ipairs(p:getChildren()) do
        if tostring(w:getId()):find('minimapWindow', 1, true) and w:isExplicitlyVisible() then
          return w, p
        end
      end
    end
  end
end

local function rectOf(w)
  local ok, r = pcall(function() return w:getRect() end)
  return ok and r or nil
end

-- the shown right columns: their rects, and whether the ones other than home hold a shown window
local function columnsNow(home)
  local rects, othersEmpty = {}, true
  local rp = rightPanels()
  for _, p in ipairs(rp and rp:getChildren() or {}) do
    if p.isExplicitlyVisible and p:isExplicitlyVisible() and not p.minimapExpansionReservation then
      local r = rectOf(p)
      if r and (r.width or 0) >= 40 then rects[#rects + 1] = r end
      if p ~= home then
        for _, w in ipairs(p:getChildren()) do
          local class = w.getClassName and w:getClassName() or ''
          if (class == 'UIMiniWindow' or class == 'UIWindow') and w.isExplicitlyVisible and w:isExplicitlyVisible() then
            othersEmpty = false
          end
        end
      end
    end
  end
  return rects, othersEmpty
end

-- the screen: the root widget, else the game root
local function screenRect()
  local ui = g_ui.getRootWidget and g_ui.getRootWidget()
  local r = alive(ui) and rectOf(ui) or nil
  if r and (r.width or 0) > 0 and (r.height or 0) > 0 then return r end
  local gr = gameRoot()
  return alive(gr) and rectOf(gr) or nil
end

-- the map the player sees: the map panel inside the screen (C.visibleMap), or nil
local function mapArea()
  local gi = iface()
  local map = gi and gi.getMapPanel and gi.getMapPanel()
  local mr = alive(map) and rectOf(map)
  if not mr then return nil end
  return C.visibleMap(mr, screenRect())
end

-- what the floating minimap keeps under: the menu bar (client_chaos_topbar) where it reaches the minimap's corner
local function topBars()
  local ui = g_ui.getRootWidget and g_ui.getRootWidget()
  local bar = alive(ui) and ui.recursiveGetChildById and ui:recursiveGetChildById('chaosMenuBar')
  if alive(bar) and bar:isVisible() then return { rectOf(bar) } end
  return {}
end

local function place(forceSize)
  if fullOpen or C.covered(covers) or not floating or not alive(floating.widget) then return end
  local w = floating.widget
  if floating.mode == 'span' then
    local rects = columnsNow(floating.home)
    local top = alive(floating.placeholder) and rectOf(floating.placeholder)
    local r = C.spanPlace(rects, top and top.y or nil, floating.columnSize.height)
    if r then
      w:setSize({ width = r.width, height = r.height })
      w:setPosition({ x = r.x, y = r.y })
    end
  else
    -- floating.want: the size the player chose (drag, size button, a resize, the saved one); floating.size: what the
    -- screen allows of it now. A smaller screen shrinks the minimap, a larger one gives the chosen size back
    -- (392 x 330 at 1490 x 714, 356 x 328 at 800 x 600, 392 x 330 again)
    local mr = mapArea()
    local cur = not forceSize and w.getSize and w:getSize()
    if cur and floating.lastSize and (cur.width ~= floating.lastSize.width or cur.height ~= floating.lastSize.height) then
      floating.want = C.clampFloatSize(cur, mr)
      if state then state.floatSize = floating.want; saveFloatSize() end
    end
    floating.size = C.clampFloatSize(floating.want or floating.size, mr)
    floating.lastSize = { width = floating.size.width, height = floating.size.height }
    w:setSize(floating.size)
    if mr then
      w:setPosition(C.floatPlace(mr, floating.size, alive(button) and button:isVisible() and rectOf(button) or nil, nil,
        topBars()))
    end
  end
  w:raise()
  if alive(button) and button:isVisible() then button:raise() end
end

-- the base resize border of the minimap stands on its right edge; floating, that edge is held at the map's right edge,
-- so a drag there could not make it bigger. Over the map the border moves to the left edge and a drag to the left grows
-- the minimap, its height in proportion (C.dragFloatSize); the size is saved as the size button's is. In its column
-- the border is the base one again (unFloatBorder).
local BORDER_ID = 'resizeBorder'

local function floatBorder(w)
  local rb = w:getChildById(BORDER_ID)
  if not rb or not floating then return end
  floating.border = {
    min = rb.getMinimum and rb:getMinimum() or nil,
    max = rb.getMaximum and rb:getMaximum() or nil,
  }
  if rb.breakAnchors and rb.addAnchor then
    rb:breakAnchors()
    rb:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    rb:addAnchor(AnchorTop, 'parent', AnchorTop)
    rb:addAnchor(AnchorBottom, 'parent', AnchorBottom)
  end
  -- equal limits hide the base border (UIResizeBorder.checkBoundary)
  if rb.setMinimum then rb:setMinimum(C.FLOAT_MIN.width) end
  if rb.setMaximum then rb:setMaximum(4000) end
  rb.onMouseMove = function(self, mousePos)
    if not (floating and floating.mode == 'float' and self:isPressed()) then return false end
    local dx = mousePos.x - (self:getX() + math.floor(self:getWidth() / 2))
    if dx == 0 then return true end
    floating.want = C.dragFloatSize(floating.size, dx, mapArea())
    if state then state.floatSize = floating.want; saveFloatSize() end
    place(true)
    return true
  end
  rb:show()
end

local function unFloatBorder(w, f)
  local rb = w:getChildById(BORDER_ID)
  local saved = f and f.border
  if not rb or not saved then return end
  rb.onMouseMove = nil -- the class's (minimap.otui gives the border no handler of its own)
  if rb.breakAnchors and rb.addAnchor then
    rb:breakAnchors()
    rb:addAnchor(AnchorRight, 'parent', AnchorRight)
    rb:addAnchor(AnchorTop, 'parent', AnchorTop)
    rb:addAnchor(AnchorBottom, 'parent', AnchorBottom)
  end
  if saved.min and rb.setMinimum then rb:setMinimum(saved.min) end
  if saved.max and rb.setMaximum then rb:setMaximum(saved.max) end
end

-- out of its column, a stand-in at its place
local function detach(mode)
  local w, home = columnMinimap()
  local root = gameRoot()
  if not (w and home and root) then return false end
  local index = home:getChildIndex(w)
  local colSize = w:getSize()
  local mr = mapArea()
  local want = mode == 'float' and ((state and state.floatSize) or (not isPhone() and C.FLOAT_DEFAULT or colSize)) or nil
  local floatSize = want and C.clampFloatSize(want, mr) or colSize
  return pcall(function()
    local ph = g_ui.createWidget('UIWidget')
    ph:setId('chaosMinimapStandIn')
    ph:setHeight(colSize.height)
    ph.getType = function() return 'miniMap' end
    ph.isOpened = function() return true end
    ph.isLocked = function() return w.isLocked and w:isLocked() or false end
    ph.minimized = w.minimized
    ph.save = true
    floating = { widget = w, home = home, placeholder = ph, size = floatSize, want = want, columnSize = colSize,
      lastSize = { width = floatSize.width, height = floatSize.height }, buttons = {}, buttonHooks = {}, mode = mode }
    home:removeChild(w)
    home:insertChild(math.max(1, math.min(index, home:getChildCount() + 1)), ph)
    w:setParent(root)
    w:breakAnchors()
    w:setSize(floatSize)
    for _, id in ipairs(MAP_BUTTONS) do
      local b = w:getChildById(id)
      if b then
        floating.buttons[id] = b:isExplicitlyVisible()
        if mode == 'float' and id == 'expandMap' then
          -- the base click and tooltip, read once: a float left without attach() (a drag into a panel) would else
          -- hand ours back to the column
          if b.chaosBaseClick == nil then
            b.chaosBaseClick = b.onClick or false
            b.chaosBaseTip = b.getTooltip and b:getTooltip() or false
          end
          floating.buttonHooks[id] = b.chaosBaseClick or nil
          floating.tooltip = b.chaosBaseTip or nil
          floating.grows = true
          b.onClick = function()
            if not floating or floating.mode ~= 'float' then return end
            floating.want = C.nextFloatSize(floating.size, mapArea())
            if state then state.floatSize = floating.want; saveFloatSize() end
            place(true)
          end
          b:setTooltip(tr('Bigger map (click again: back to the smallest)'))
          b:show()
        else
          b:hide()
        end
      end
    end
    if mode == 'float' then floatBorder(w) end
  end)
end

-- back in its column at the stand-in's place, its own size and buttons again
local function attach()
  local f = floating
  floating = nil
  if not f then return end
  pcall(function()
    local w, home, ph = f.widget, f.home, f.placeholder
    local index = alive(ph) and alive(home) and home:getChildIndex(ph) or nil
    if alive(ph) then ph:destroy() end
    if not alive(w) then return end
    if alive(home) then
      local cur = w:getParent()
      if cur then cur:removeChild(w) end
      home:insertChild(math.max(1, math.min(index or 1, home:getChildCount() + 1)), w)
    end
    w:setSize(f.columnSize or f.size)
    for id, orig in pairs(f.buttonHooks or {}) do
      local b = w:getChildById(id)
      if b then b.onClick = orig end
    end
    local grow = f.grows and w:getChildById('expandMap')
    if grow then grow:setTooltip(f.tooltip or tr('Expand minimap')) end
    unFloatBorder(w, f)
    for id, shown in pairs(f.buttons) do
      local b = w:getChildById(id)
      if b then
        if shown then b:show() else b:hide() end
      end
    end
    if alive(home) and home.fitAll then pcall(home.fitAll, home, w) end
  end)
end

local applyCover

-- the minimap where it belongs now (after a hide or show, a geometry change, the tick)
local function sync()
  -- while the full map is open the minimap window is the base module's (hidden, its map view on the root): no float,
  -- no span, no return to the column until it closes
  if not state or not g_game.isOnline() or fullOpen then return end
  -- under a full-screen window it stays hidden where it stands (the full map's close showed it again: hidden again)
  if C.covered(covers) then applyCover() return end
  if floating and alive(floating.widget) and floating.widget:getParent() ~= gameRoot() then
    -- the player dragged it into a panel of their own: it stays there, the stand-in goes
    if alive(floating.placeholder) then floating.placeholder:destroy() end
    floating = nil
  end
  local home = floating and floating.home
  if not home then
    local _, h = columnMinimap()
    home = h
  end
  local rects, othersEmpty = columnsNow(home)
  local mode = C.minimapMode(state.hidden, isPhone(), #rects, othersEmpty)
  if not mode then attach() return end
  if not floating and not detach(mode) then return end
  floating.mode = mode
  place()
end

-- the minimap's rect while it spans the columns, for game_chaosdock (the dock starts under it)
function M.minimapRect()
  if not floating or not alive(floating.widget) or not floating.widget:isVisible() then
    return nil
  end
  return rectOf(floating.widget)
end

-- ---------------------------------------------------------------- the map overlay (game_mapoverlay, Tab)
-- the minimap window wherever it stands: floating here, game_minimap's own, else the one in a right column
local function minimapNow()
  if floating and alive(floating.widget) then return floating.widget end
  local m = modules and modules.game_minimap
  local w = type(m) == 'table' and rawget(m, 'minimapWindow') or nil
  if (type(w) == 'userdata' or type(w) == 'table') and alive(w) then return w end
  return columnMinimap()
end

-- called by game_mapoverlay's setShown when the overlay opens or closes (owner 2026-12-08: "faça o minimapa esconder
-- quando o overlay do map estiver aberto"): the minimap (in its column or floating) hides while it is open and shows
-- again when it closes; one the player had closed stays closed
function M.onMapOverlay(open)
  if open then
    if alive(overlayHid) then return end
    local w = minimapNow()
    if w and w.isExplicitlyVisible and w:isExplicitlyVisible() then
      overlayHid = w
      w:hide()
    end
  else
    local w = overlayHid
    overlayHid = nil
    -- the full map opened meanwhile: its close shows the window, not the overlay's; under a cover it waits for the
    -- cover's close
    if alive(w) and not fullOpen then
      if C.covered(covers) then coverHid = w else w:show() end
    end
    place()
  end
end

-- ---------------------------------------------------------------- the full map (game_minimap toggleFullMap)
-- The base full map is the minimap's own map widget: toggleFullMap hides the minimap window and moves its map widget
-- onto the game root, filling it; the close puts the widget back in the window and shows the window where it stands.
-- Owner 2026-12-08 "faça o mapa cheio esconder o minimapa também": while it is open nothing of ours shows, moves or
-- floats the window (sync and place wait, the overlay's close does not show it); it closes: sync puts it where it
-- belongs now (column, span or float). Reported by the wrapped toggleFullMap at once, by the tick for a caller that
-- holds the original function (the base key Ctrl+Shift+M is bound to it).
function M.onFullMap(open)
  open = open and true or false
  if open == fullOpen then return end
  fullOpen = open
  drawButton() -- the edge button hides over the full map, as in cinema mode
  if open then
    local w = floating and floating.widget or columnMinimap()
    if alive(w) and w:isExplicitlyVisible() then w:hide() end
  else
    -- the map overlay is still open: the window the base close showed hides again until it closes
    if alive(overlayHid) then overlayHid:hide() end
    sync()
  end
end

function M.isFullMap()
  return fullOpen
end

-- ---------------------------------------------------------------- a full-screen window over the game
-- the minimap hidden while a cover is open, shown again at the last cover's close when the cover hid it
applyCover = function()
  local covered = C.covered(covers)
  if covered then
    local w = minimapNow()
    if not fullOpen and alive(w) and C.coverStep(true, w:isExplicitlyVisible(), false) == 'hide' then
      coverHid = w
      w:hide()
    end
  else
    local w = coverHid
    coverHid = nil
    if alive(w) and not fullOpen and not alive(overlayHid)
      and C.coverStep(false, w:isExplicitlyVisible(), true) == 'show' then
      w:show()
    end
    place()
  end
  drawButton()
end

function M.setCover(key, on)
  if key == nil then return end
  covers[key] = on and true or nil
  if not state then return end
  applyCover()
  if not C.covered(covers) then sync() end
end

function M.isCovered()
  return C.covered(covers)
end

local function wrapFullMap()
  local m = modules and modules.game_minimap
  if type(m) ~= 'table' then return end
  local orig = rawget(m, 'toggleFullMap')
  if type(orig) ~= 'function' or (fullWrap and fullWrap.fn == orig) then return end
  local fn
  fn = function(...)
    local r = orig(...)
    M.onFullMap(rawget(m, 'fullmapView') == true)
    return r
  end
  m.toggleFullMap = fn
  fullWrap = { m = m, orig = orig, fn = fn }
end

local function unwrapFullMap()
  if fullWrap and rawget(fullWrap.m, 'toggleFullMap') == fullWrap.fn then
    fullWrap.m.toggleFullMap = fullWrap.orig
  end
  fullWrap = nil
end

-- ---------------------------------------------------------------- hiding and showing the columns
-- every shown side panel of the right hides (new ones too, while hidden: the base adds panels at a view refresh)
local desktopBars = {
  'addRightPanelButton', 'removeRightPanelButton', 'addLeftPanelButton', 'removeLeftPanelButton',
  'gameLeftActionPanel', 'gameRightActionPanel', 'gameLeftTopBar', 'gameRightTopBar',
  'horizontalLeftPanel', 'horizontalRightPanel', 'bottomHorizontalLeftResizeBorder', 'bottomHorizontalResizeBorder'
}

local function park(w)
  if alive(w) and w:isExplicitlyVisible() then
    hiddenPanels[w] = true
    w:hide()
  end
end

local function collapse()
  local root = gameRoot()
  if not root then return end
  local right = rightPanels()
  for _, p in ipairs(right and right:getChildren() or {}) do park(p) end
  if not isPhone() then
    local left = root:getChildById('gameLeftPanels')
    for _, p in ipairs(left and left:getChildren() or {}) do park(p) end
    for _, id in ipairs(desktopBars) do park(root:getChildById(id)) end
  end
end

local function expand()
  local list = hiddenPanels
  hiddenPanels = {}
  for p in pairs(list) do
    if alive(p) then p:show() end
  end
end

function M.isHidden() return state ~= nil and state.hidden == true end

function M.hide()
  if not state or state.hidden or not g_game.isOnline() then return false end
  local d = dock()
  state.dock = d and d.isOpen and d.isOpen() or false
  -- the dock's own toggle: its saved open state turns false, so it does not open (and bring the panel back) at the
  -- next entry
  if state.dock and d.toggle then pcall(d.toggle) end
  state.hidden = true
  save()
  sync()
  openBefore = openWindows()
  collapse()
  drawButton()
  place()
  return true
end

-- quiet: the dock itself asked (it is opening), so it is not opened again here
function M.show(quiet)
  if not isPhone() or not state or not state.hidden then return false end
  local reopen = state.dock and not quiet
  state.hidden, state.dock = false, false
  save()
  expand()
  sync()
  drawButton()
  local d = dock()
  if reopen and d and d.toggle and d.isOpen and not d.isOpen() then pcall(d.toggle) end
  return true
end

function M.toggle()
  if M.isHidden() then return M.show(false) end
  return M.hide()
end

-- ---------------------------------------------------------------- two columns by default
local function migrate()
  migrateEvent = nil
  local gi = iface()
  local rp = rightPanels()
  local root = gameRoot()
  if not (gi and gi.addRightPanel and rp and root) or not g_game.isOnline() then return end
  local have = 0
  for _, p in ipairs(rp:getChildren()) do
    if not p.minimapExpansionReservation then have = have + 1 end
  end
  local lp = root:getChildById('gameLeftPanels')
  local leftW = lp and lp:isVisible() and lp:getWidth() or 0
  local add, marked = C.migrate(state, charName(), have, C.wantColumns(isPhone(), root:getWidth(), leftW))
  for _ = 1, add do pcall(gi.addRightPanel) end
  if marked then save() end
  if state.hidden then collapse() end
end

-- Only foreground windows cover the map. HUD widgets, notifications, mini
-- windows and the overlay's own settings remain usable with the map showing.
local restoreOverlay, restoreFull = false, false
local function hasWindow(parent)
  if not parent or not parent.getChildren then return false end
  for _, w in ipairs(parent:getChildren()) do
    if w:getClassName() == 'UIWindow' and w:isVisible() then
      local id = w:getId()
      if id ~= 'mapOverlaySettings' and id ~= 'chaosPerfWindow' and id ~= 'howWindow' then
        return true
      end
    end
  end
  return false
end

function M.refreshWindowCover()
  if not state or not g_game.isOnline() or isPhone() then return end
  local root = g_ui.getRootWidget and g_ui.getRootWidget()
  local d = dock()
  local covered = hasWindow(root) or hasWindow(gameRoot()) or (d and d.isOpen and d.isOpen()) or false
  local minimap = modules.game_minimap
  local map = modules.game_mapoverlay
  if covered then
    -- Set the window cover before hiding Full Map / Map Overlay so their hide callbacks
    -- see covers.windows == true and never flash the minimap back on screen.
    if covered ~= (covers.windows == true) then M.setCover('windows', true) end
    if fullMapOn() and minimap.toggleFullMap then
      restoreFull = true
      minimap.toggleFullMap()
    end
    if map and map.isShown and map.isShown() then
      restoreOverlay = true
      map.setShown(false)
    end
    return
  end
  if covered ~= (covers.windows == true) then M.setCover('windows', false) end
  if M.isCovered() then return end
  if restoreFull then
    restoreFull = false
    if minimap and minimap.toggleFullMap and not fullMapOn() then minimap.toggleFullMap() end
  end
  if restoreOverlay then
    restoreOverlay = false
    if map and map.setShown and not fullOpen then map.setShown(true) end
  end
end

-- ---------------------------------------------------------------- watching
local function tick()
  tickEvent = nil
  if not g_game.isOnline() then return end
  if fullMapOn() ~= fullOpen then M.onFullMap(fullMapOn()) end
  M.refreshWindowCover()
  -- the minimap where it belongs (a window opened in another column, a column more or less); while hidden, the one
  -- the login restore put back in a hidden column floats first: it is no new window
  sync()
  if not isPhone() then
    collapse()
  elseif state.hidden then
    local d = dock()
    if d and d.isOpen and d.isOpen() then
      M.show(true)
    elseif C.newWindow(openBefore, openWindows()) then
      M.show(true)
    else
      collapse()
    end
  end
  drawButton()
  tickEvent = scheduleEvent(tick, TICK_MS)
end

local function onGeometry()
  if not g_game.isOnline() then return end
  if state and state.hidden then collapse() end
  sync()
end

local function build()
  if alive(button) then return end
  local root = gameRoot()
  if not root then return end
  button = g_ui.createWidget('RightPanelToggle', root)
  button.chaosNoMirror = true
  button.onClick = function() M.toggle() end
  drawButton()
end

local function onGameStart()
  wrapFullMap()
  fullOpen = fullMapOn()
  load()
  if isPhone() then build() end
  local rp = rightPanels()
  if rp and rp ~= watched then
    connect(rp, { onGeometryChange = onGeometry })
    watched = rp
  end
  if state.hidden then
    -- hidden at the logout: hidden again once the login has put the panels and windows back
    hiddenPanels = {}
    sync()
    collapse()
    openBefore = openWindows()
  end
  if migrateEvent then removeEvent(migrateEvent) end
  migrateEvent = scheduleEvent(function()
    if isPhone() then migrate() end
    sync()
    if state.hidden then openBefore = openWindows() end
  end, MIGRATE_MS)
  if tickEvent then removeEvent(tickEvent) end
  tickEvent = scheduleEvent(tick, TICK_MS)
end

local function onGameEnd()
  restoreOverlay, restoreFull = false, false
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  if migrateEvent then removeEvent(migrateEvent) migrateEvent = nil end
  if watched then pcall(disconnect, watched, { onGeometryChange = onGeometry }) watched = nil end
  -- the panels and the minimap's place show again for the base layout save and the next login (the saved flag hides
  -- them then)
  expand()
  fullOpen = false -- the base module leaves the full map at its own logout
  attach()
  if alive(overlayHid) then overlayHid:show() end
  overlayHid = nil
  if alive(coverHid) then coverHid:show() end
  coverHid = nil
  covers = {}
  if alive(button) then button:destroy() end
  button = nil
end

function M.init()
  g_ui.importStyle('rightpaneltoggle')
  load()
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function M.terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  onGameEnd()
  unwrapFullMap()
end
