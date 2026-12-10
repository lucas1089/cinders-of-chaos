-- client_chaos_screenfit (O313): a window taller or wider than the screen used to open centred with its title and its
-- bottom buttons cut off, and a drag pushed it back to the top edge (the engine binds a widget into its parent). Now:
--  * it opens with its title in view (top or left edge of the parent);
--  * dragging it, also by any empty part on a phone, scrolls it: it moves until its far edge reaches the screen edge;
--  * the mouse wheel over an empty part scrolls it too.
--  * (O572) a window with no valid position (no anchors so it sat at the top left, a saved (0,0), off the screen) opens
--    centred in the game screen, below the menu bar; a position the player gave it is kept. Rules in centre_logic.lua.
--  * a window taller than the screen (a desktop of 960 x 540) is made lower so its whole frame and bottom buttons show:
--    its lists and panels give the rows back, its buttons keep their size; kept only when nothing that shows is cut or
--    meets a neighbour, else the scroll rule above. The height comes back when the screen grows. Rules in fit_logic.lua.
--  * a window at the place its style gives it (centred on the root), with no valid place or made lower opens centred in
--    the game screen below the menu bar, clear of the HUD (portrait and bars, hotbar) where room allows.
--  * a window that shows is raised above the windows already open (a window opened from the menu while another one is
--    open used to stay behind it).
-- One hook on UIWindow, no edit of the windows themselves. A window that fits behaves as before. Rules in screenfit_logic.lua.
local L = ScreenFitLogic
local C = WindowCentreLogic
local F = WindowFitLogic

local base = {}
local mine = {}
local installed = false
local fitting = false     -- guard: our own move fires onGeometryChange again

-- the class field a hook replaces can be a list of slots: connect() of another module (game_chaossound watches window
-- visibility) on a field that held a function leaves a table, which the engine runs through signalcall. Calling it as a
-- function threw, so every opening lost its fit and centring (seen in a client 2026-11-25: 300 errors a session). Each
-- slot is called in order; true when one returns true (the mouse wheel took the event).
local function callBase(f, ...)
  if type(f) == 'function' then return f(...) end
  if type(f) ~= 'table' then return nil end
  local any = false
  for _, g in ipairs(f) do
    if type(g) == 'function' and g(...) then any = true end
  end
  return any
end

local function alive(w)
  return w ~= nil and not w:isDestroyed()
end

local function parentRect(w)
  local p = w:getParent()
  if not p then return nil end
  return p:getPaddingRect()
end

-- only the windows on the root: a side panel's mini windows are placed by their panel's layout
local function topLevel(w)
  return w:getParent() == g_ui.getRootWidget() and w:getClassName() ~= 'UIMiniWindow'
end

local function overflowing(w)
  if not topLevel(w) then return false end
  local pr = parentRect(w)
  if not pr then return false end
  return L.overflows(w:getHeight(), pr.height) or L.overflows(w:getWidth(), pr.width)
end

-- bring an oversized window's title into view, once it has a size and a parent
local function fitOpen(w)
  if fitting or not alive(w) or w.static or not topLevel(w) then return end
  if not overflowing(w) then return end     -- also before its first layout: the geometry hook comes back then
  local pr = parentRect(w)
  local r = w:getRect()
  local x = L.openStart(r.x, r.width, pr.x, pr.width)
  local y = L.openStart(r.y, r.height, pr.y, pr.height)
  w.chaosFitOpened = true
  if x == r.x and y == r.y then return end
  fitting = true
  w:breakAnchors()
  w:setPosition({ x = x, y = y })
  fitting = false
end

-- windows that keep the place their style gives them (a HUD anchored to the top left corner)
local KEEP_PLACE = { chaosPerfWindow = true }

local function isMobile()
  return g_app and g_app.isMobile and g_app.isMobile() == true
end

local function rectOf(w)
  local r = w:getRect()
  return { x = r.x, y = r.y, width = r.width, height = r.height }
end

-- the HUD a window keeps clear of where room allows: the menu bar, the portrait with the bars, the hotbar with its globes
local HUD_IDS = { 'chaosMenuBar', 'chaosHud', 'chaosHotbar' }

-- the game screen as the centre rules want it: the root rect, the bottom of the menu bar, the map panel
local function screenInfo()
  local root = g_ui.getRootWidget()
  if not root then return nil end
  local info = { root = rectOf(root) }
  local ok, bar = pcall(function() return root:recursiveGetChildById('chaosMenuBar') end)
  if ok and bar and not bar:isDestroyed() and bar:isVisible() then
    local r = bar:getRect()
    info.barBottom = r.y + r.height
  end
  info.obstacles = {}
  for _, id in ipairs(HUD_IDS) do
    local okW, w = pcall(function() return root:recursiveGetChildById(id) end)
    if okW and w and not w:isDestroyed() and w:isVisible() then info.obstacles[#info.obstacles + 1] = rectOf(w) end
  end
  local gi = modules and modules.game_interface
  if g_game and g_game.isOnline and g_game.isOnline() and gi and gi.getMapPanel then
    local okMap, map = pcall(gi.getMapPanel)
    if okMap and map and not map:isDestroyed() then info.map = rectOf(map) end
  end
  return info
end

-- ---------------------------------------------------------------- a window lower than the screen (fit_logic.lua)
-- every widget of the window in a fixed order: the contents of a scroll area scroll, so they are not judged
local SCROLL_CLASSES = { UIScrollArea = true, UITextList = true }

local function isScroll(w)
  return SCROLL_CLASSES[w:getClassName()] == true
end

local function explicitlyVisible(w)
  if w.isExplicitlyVisible then return w:isExplicitlyVisible() end
  return w:isVisible()
end

local function collect(win)
  local out = {}
  local function walk(w, parent, shown)
    for _, c in ipairs(w:getChildren()) do
      if alive(c) then
        local vis = shown and explicitlyVisible(c)
        out[#out + 1] = { widget = c, parent = parent, rect = rectOf(c), shown = vis, scroll = isScroll(c), id = c:getId() }
        if not isScroll(c) then walk(c, #out, vis) end
      end
    end
  end
  walk(win, 0, true)
  return out
end

local function sameWidgets(a, b)
  if #a ~= #b then return false end
  for i = 1, #a do
    if a[i].widget ~= b[i].widget then return false end
  end
  return true
end

local function restoreFit(w)
  local st = w.chaosFit
  if not st then return end
  w.chaosFit = nil
  for i = #st.parts, 1, -1 do
    local p = st.parts[i]
    if alive(p.widget) then p.widget:setHeight(p.height) end
  end
  if alive(w) then w:setHeight(st.base) end
end

-- the fixed (not stretched by the window) scroll areas and the fixed panels round them, made lower by their share
local function shrinkParts(w, before, afterA, d, parts)
  local cands, rects = {}, {}
  for i, b in ipairs(before) do
    if b.scroll and b.rect.height > 0 and afterA[i].rect.height >= b.rect.height then
      cands[#cands + 1] = i
      rects[#rects + 1] = b.rect
    end
  end
  if #cands == 0 then return false end
  local shares = F.shares(rects, d)
  if not shares then return false end
  -- the fixed panels between a list and the window: lower by what the lists inside them give (at most d)
  local give = {}
  local order = {}
  for k, i in ipairs(cands) do
    local p = before[i].parent
    while p and p > 0 do
      if afterA[p].rect.height >= before[p].rect.height and before[p].rect.height > 0 then
        if not give[p] then give[p] = 0 order[#order + 1] = p end
        give[p] = math.min(d, give[p] + shares[k])
      end
      p = before[p].parent
    end
  end
  table.sort(order)    -- outer panels first: their children follow them
  local function lower(i, by)
    local wd = before[i].widget
    local want = before[i].rect.height - by
    if wd:getHeight() > want then
      parts[#parts + 1] = { widget = wd, height = before[i].rect.height }
      wd:setHeight(want)
    end
  end
  for _, p in ipairs(order) do lower(p, give[p]) end
  for k, i in ipairs(cands) do lower(i, shares[k]) end
  return true
end

-- the window lower so its whole frame shows: under the menu bar when it can, else the whole screen. Returns true when the
-- height changed (its place is then chosen again).
local function fitHeight(w)
  if fitting or not alive(w) or not topLevel(w) or isMobile() or KEEP_PLACE[w:getId()] then return false end
  local root = g_ui.getRootWidget()
  if not root then return false end
  local st = w.chaosFit
  if st and w:getHeight() ~= st.fitted then
    -- the module set its own height meanwhile: that is the window's height now
    for i = #st.parts, 1, -1 do
      local p = st.parts[i]
      if alive(p.widget) then p.widget:setHeight(p.height) end
    end
    w.chaosFit, st = nil, nil
  end
  local base = st and st.base or w:getHeight()
  local info = screenInfo()
  local targets = F.targets(base, root:getHeight(), info and info.barBottom)
  if st and #targets > 0 and targets[1] == st.fitted then return false end
  fitting = true
  restoreFit(w)
  local changed = st ~= nil
  if #targets > 0 then
    local before = collect(w)
    local winBefore = rectOf(w)
    for _, target in ipairs(targets) do
      w:setHeight(target)
      local afterA = collect(w)
      local parts = {}
      local ok, why = false, 'the widgets changed'
      if sameWidgets(before, afterA) then ok, why = F.verify(before, afterA, winBefore, rectOf(w)) end
      if not ok and sameWidgets(before, afterA) then
        if shrinkParts(w, before, afterA, base - target, parts) then
          local afterB = collect(w)
          if sameWidgets(before, afterB) then ok, why = F.verify(before, afterB, winBefore, rectOf(w)) end
        else
          why = why .. '; no list to give the rows'
        end
      end
      local spec = F.PARTS[w:getId()]
      if not ok and spec and sameWidgets(before, afterA) then
        -- phase C: the window's own list (fit_logic.lua F.PARTS)
        for i = #parts, 1, -1 do
          if alive(parts[i].widget) then parts[i].widget:setHeight(parts[i].height) end
        end
        parts = {}
        for _, e in ipairs(spec) do
          local c = e.height and w:recursiveGetChildById(e.id)
          if c and c:getHeight() > e.height then
            parts[#parts + 1] = { widget = c, height = c:getHeight() }
            c:setHeight(e.height)
          end
        end
        local afterC = collect(w)
        if sameWidgets(before, afterC) then
          for i, f in pairs(F.floors(before, spec)) do afterC[i].floor = f end
          ok, why = F.verify(before, afterC, winBefore, rectOf(w))
          if not ok then why = why .. ' (with its own list)' end
        end
      end
      w.chaosFitWhy = not ok and why or nil   -- why the last try was not kept (read by the tests)
      if ok then
        w.chaosFit = { base = base, fitted = target, parts = parts }
        changed = true
        break
      end
      for i = #parts, 1, -1 do
        if alive(parts[i].widget) then parts[i].widget:setHeight(parts[i].height) end
      end
      w:setHeight(base)
    end
  end
  fitting = false
  return changed
end

-- once the window has had its layout: placed when nobody chose its place (see centre_logic.lua C.openPosition)
local function centreNow(w)
  w.chaosCentreQueued = nil
  if fitting or not alive(w) or w.chaosCentreDone or KEEP_PLACE[w:getId()] then return end
  if not w:isVisible() or not topLevel(w) or isMobile() then return end
  local refit = fitHeight(w)
  if w.chaosMoved then return end
  local info = screenInfo()
  if not info then return end
  local r = w:getRect()
  info.pos, info.size = { x = r.x, y = r.y }, { width = r.width, height = r.height }
  info.replace = refit or w.chaosPlaced == true
  w.chaosCentreDone = true
  local p = C.openPosition(info)
  if not p or (p.x == r.x and p.y == r.y) then return end
  fitting = true
  w:breakAnchors()
  w:setPosition(p)
  w.chaosPlaced = true
  fitting = false
end

local function queueCentre(w)
  if w.chaosCentreDone or w.chaosCentreQueued or not topLevel(w) then return end
  w.chaosCentreQueued = true
  addEvent(function() centreNow(w) end)
end

local function hook_onDragMove(self, mousePos, mouseMoved)
  self.chaosMoved = true
  if not overflowing(self) then return callBase(base.onDragMove, self, mousePos, mouseMoved) end
  if self.static or not self.movingReference then return end
  local pr = parentRect(self)
  local x = L.clamp(mousePos.x - self.movingReference.x, self:getWidth(), pr.x, pr.width)
  local y = L.clamp(mousePos.y - self.movingReference.y, self:getHeight(), pr.y, pr.height)
  self:setPosition({ x = x, y = y })
end

local function hook_onMouseWheel(self, mousePos, direction)
  if callBase(base.onMouseWheel, self, mousePos, direction) then return true end
  if self.static or not overflowing(self) then return false end
  local pr = parentRect(self)
  local r = self:getRect()
  local y = L.wheel(r.y, r.height, pr.y, pr.height, direction == MouseWheelUp)
  if y == r.y then return false end
  self:breakAnchors()
  self:setPosition({ x = r.x, y = y })
  return true
end

local function hook_onVisibilityChange(self, visible)
  callBase(base.onVisibilityChange, self, visible)
  if visible then
    if alive(self) and topLevel(self) then
      fitHeight(self)
      -- opened from the menu while another window is open: on top of it, not behind (the focus raised it only when
      -- the module asked for the focus)
      self:raise()
    end
    fitOpen(self)
    queueCentre(self)
  else
    self.chaosFitOpened = nil
    self.chaosCentreDone = nil
  end
end

-- the screen changed size: every open window on the root is fitted and placed again (a lower screen makes it lower, a
-- taller one gives its height back); a window the player moved keeps its place
local resizeQueued = false
local function onRootGeometry()
  if resizeQueued then return end
  resizeQueued = true
  addEvent(function()
    resizeQueued = false
    if not installed then return end
    local root = g_ui.getRootWidget()
    for _, w in ipairs(root and root:getChildren() or {}) do
      if alive(w) and w:getClassName() == 'UIWindow' and w:isVisible() then
        w.chaosCentreDone = nil
        centreNow(w)
      end
    end
  end)
end
local rootHooked   -- the root widget the resize hook is connected to

-- a window made visible by g_ui.createWidget / displayUI announces no visibility change: its first layout that overflows
-- does. Once per opening (chaosFitOpened), so a scroll by the player is not undone.
local function hook_onGeometryChange(self, oldRect, newRect)
  callBase(base.onGeometryChange, self, oldRect, newRect)
  if not fitting and not self.chaosFitOpened and overflowing(self) then fitOpen(self) end
  if not fitting and self:isVisible() then queueCentre(self) end
end

local function install()
  if installed or not UIWindow then return end
  base.onDragMove = rawget(UIWindow, 'onDragMove')
  if not base.onDragMove then return end
  base.onMouseWheel = rawget(UIWindow, 'onMouseWheel')
  base.onVisibilityChange = rawget(UIWindow, 'onVisibilityChange')
  base.onGeometryChange = rawget(UIWindow, 'onGeometryChange')
  mine = { onDragMove = hook_onDragMove, onMouseWheel = hook_onMouseWheel,
    onVisibilityChange = hook_onVisibilityChange, onGeometryChange = hook_onGeometryChange }
  for name, fn in pairs(mine) do UIWindow[name] = fn end
  installed = true
  local rootNow = g_ui.getRootWidget()
  if rootNow and connect then
    connect(rootNow, { onGeometryChange = onRootGeometry })
    rootHooked = rootNow
  end
  -- a widget takes its class methods when it is made: the windows already made get the hooks here
  local root = g_ui.getRootWidget()
  for _, w in ipairs(root and root:getChildren() or {}) do
    if w:getClassName() == 'UIWindow' then
      for name, fn in pairs(mine) do
        if rawequal(w[name], base[name]) then w[name] = fn end
      end
    end
  end
end

local function uninstall()
  if not installed then return end
  for name, fn in pairs(mine) do
    if rawget(UIWindow, name) == fn then UIWindow[name] = base[name] end
  end
  mine = {}
  if rootHooked and disconnect then pcall(disconnect, rootHooked, { onGeometryChange = onRootGeometry }) end
  rootHooked = nil
  installed = false
end

function init()
  install()
end

function terminate()
  uninstall()
end
