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
--  * (UI tour 2026-12-10) the minimap and the globes are HUD too; a window first tries to fit above the hotbar; a window
--    over an older one it mostly covers closes it; a panel of the game screen opened under a root window closes that
--    window; a tab page shown in a window made lower fits it again (centre_logic.lua C.hides, C.coversPanel).
--  * (2026-12-23) a window of the panel list (panel_logic.lua P.SLOTS) opens at the left edge or over the whole screen,
--    and closes the one that was on its side.
--  * (O952) a window of the share list (share_logic.lua S.SHARES) opens as a share of the game screen, between its
--    designed size and 1.5 times it, inside the room the fit rule keeps; its lists take the room, an axis where no list
--    grows keeps its size. Before the fit and the placing, so their rules still hold. Options > Interface "Window size"
--    (base patch 0247): automatic (default) or fixed. A size set by anyone else (a resize border, the module) is kept.
-- One hook on UIWindow and one on UIWidget's visibility, no edit of the windows themselves. A window that fits behaves as before. Rules in screenfit_logic.lua.
local L = ScreenFitLogic
local C = WindowCentreLogic
local F = WindowFitLogic
local S = WindowShareLogic
local P = WindowPanelLogic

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
  if fitting or not alive(w) or w.static or not topLevel(w) or not w:isVisible() then return end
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
  w.chaosPlaced = true      -- our place, not the player's: chosen again when the window is placed
  fitting = false
end

-- the side a window opens on (panel_logic.lua), nil for one that keeps the middle: a phone, the login screen, a window
-- the player moved, and the left side while an NPC talks there (closing the talk would say bye)
local sidesOn = true
local function sideOf(w)
  if not sidesOn or w.chaosMoved or not topLevel(w) then return nil end
  if g_app.isMobile() or not g_game.isOnline() then return nil end
  local side = P.slotOf(w:getId())
  local panels = modules.game_cinderspanels
  if side == 'left' and panels and panels.occupied and panels.occupied('C') then return nil end
  return side
end

-- windows that keep the place their style gives them (a HUD anchored to the top left corner; the waypoint map, which
-- fills the screen)
local KEEP_PLACE = { campaignWindow = true, chaosPerfWindow = true, cindersSheet = true, cindersInventory = true }

local function isMobile()
  return g_app and g_app.isMobile and g_app.isMobile() == true
end

local ornInset

local function rectOf(w)
  local r = w:getRect()
  return { x = r.x, y = r.y, width = r.width, height = r.height }
end

-- the HUD a window keeps clear of where room allows: the menu bar, the portrait with the bars, the hotbar, its globes
-- (game_shaderfx, siblings of the hotbar) and the minimap ("Map View"). weight: what covering a pixel of it costs (the
-- portrait's health and mana bars and the globes most; UI tour 2026-12-10: windows pushed to the right edge covered the
-- minimap and the top of the mana globe, which were no obstacle).
-- The toast strip under the minimap (game_chaosnotify, UI audit 2026-12-16) while a toast shows: a window opened then
-- keeps its title row and close button out of it where room allows.
local HUD = { { id = 'chaosMenuBar', weight = 1 }, { id = 'chaosHud', weight = 3 }, { id = 'chaosHotbar', weight = 2 },
  { id = 'healthOrb', weight = 2 }, { id = 'manaOrb', weight = 2 }, { id = 'minimapWindow', weight = 2 },
  { id = 'notificationPanel', weight = 1 } }

-- the rects of the HUD pieces that show, each with its weight and id; extra: more { id, weight } to read (the How it
-- works card also keeps clear of the Next Goals tracker and the chat: game_howitworks calls this as
-- modules.client_chaos_screenfit.hudRects(extra))
function hudRects(extra)
  local root = g_ui.getRootWidget()
  local out = {}
  if not root then return out end
  local list = {}
  for _, h in ipairs(HUD) do list[#list + 1] = h end
  for _, h in ipairs(type(extra) == 'table' and extra or {}) do list[#list + 1] = h end
  for _, h in ipairs(list) do
    local okW, w = pcall(function() return root:recursiveGetChildById(h.id) end)
    if okW and w and not w:isDestroyed() and w:isVisible() then
      local r = rectOf(w)
      if r.width > 0 and r.height > 0 then
        r.weight, r.id = h.weight or 1, h.id
        out[#out + 1] = r
      end
    end
  end
  return out
end

-- the game screen as the centre rules want it: the root rect, the bottom of the menu bar, the map panel; hudTop: the top
-- of the hotbar or of a globe standing out above it; plate, minimap: their rects (F.clearTop)
local function screenInfo()
  local root = g_ui.getRootWidget()
  if not root then return nil end
  local info = { root = rectOf(root) }
  local ok, bar = pcall(function() return root:recursiveGetChildById('chaosMenuBar') end)
  if ok and bar and not bar:isDestroyed() and bar:isVisible() then
    local r = bar:getRect()
    info.barBottom = r.y + r.height
  end
  info.obstacles = hudRects()
  for _, r in ipairs(info.obstacles) do
    if r.id == 'chaosHotbar' or r.id == 'healthOrb' or r.id == 'manaOrb' then
      -- the globes stand out above the hotbar: a window made lower to clear it clears them too (else every place under
      -- the plate covered a globe's top and the window was pushed onto the minimap's edge)
      info.hudTop = info.hudTop and math.min(info.hudTop, r.y) or r.y
    elseif r.id == 'chaosHud' then
      info.plate = r
    elseif r.id == 'minimapWindow' then
      info.minimap = r
    end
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

-- a scroll bar lays out its own slider and buttons, one event after its size changes (its slider gets shorter with its
-- list): judged by its own rect only. Walked, its slider read as "squeezed" and a window with a long list (Boss Spawns,
-- 108 rows) kept its height in a real client, while the tests' short lists passed.
local LEAF_CLASSES = { UIScrollBar = true }

local function isLeaf(w)
  return LEAF_CLASSES[w:getClassName()] == true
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
        if not isScroll(c) and not isLeaf(c) then walk(c, #out, vis) end
      end
    end
  end
  walk(win, 0, true)
  return out
end

-- the shown widgets of a window that end under its bottom edge (an ornament may stand out on purpose)
local function belowSet(w)
  local out = {}
  local r = rectOf(w)
  for _, it in ipairs(collect(w)) do
    if it.shown and it.rect.height > 0 and it.rect.y + it.rect.height > r.y + r.height + F.TOL then out[it.widget] = true end
  end
  return out
end

-- the pairs of shown siblings that meet in a window: { [widget] = { [widget] = true } } (F.overlapPairs)
local function overlapSet(w)
  local items = collect(w)
  local out = {}
  for _, p in ipairs(F.overlapPairs(items)) do
    local a, b = items[p[1]].widget, items[p[2]].widget
    out[a] = out[a] or {}
    out[a][b] = true
  end
  return out
end

-- two siblings that meet now and did not when the window was fitted (a tab page hidden at the fit, shown since)
local function newlyOverlaps(w)
  local st = w.chaosFit
  if not st then return false end
  local was = st.overlaps or {}
  for a, list in pairs(overlapSet(w)) do
    for b in pairs(list) do
      if not (was[a] and was[a][b]) then return true end
    end
  end
  return false
end

-- a widget under the bottom edge now that was not when the window was fitted
local function newlyBelow(w)
  local st = w.chaosFit
  if not st then return false end
  for wd in pairs(belowSet(w)) do
    if not (st.below and st.below[wd]) then return true end
  end
  return false
end

-- the engine lays out a parent's children one event after a child's size changes: the widgets round the parts made
-- lower are laid out now, so the check sees where they end (the Loot Filter's pouch row read as over its preview, its
-- cards were already lower)
local function settle(w)
  local function walk(n)
    if n.updateLayout then pcall(n.updateLayout, n) end
    for _, c in ipairs(n:getChildren()) do
      if alive(c) and not isScroll(c) and not isLeaf(c) then walk(c) end
    end
  end
  walk(w)
  walk(w)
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

-- the window lower so its whole frame shows: above the hotbar, else under the menu bar when it can, else the whole
-- screen (F.targets). force: try again though the targets did not change (a tab page shown since the fit). Returns true when the
-- height changed (its place is then chosen again).
-- override: the target heights to try in place of F.targets (a phone: the band between the menu bar and the hotbar,
-- mobileFit); without it a phone is left to its $mobile rules
local function fitHeight(w, force, override)
  if fitting or not alive(w) or not topLevel(w) or (isMobile() and not override) or KEEP_PLACE[w:getId()] then return false end
  -- Stage windows already size the whole stage to the viewport.
  if w:getId() == 'dungeonsWindow' or w:getId() == 'infinityTowerWindow' then return false end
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
  -- a left window lies over the character plate, as the character sheet does: the globes show the same
  local clearTop = info and sideOf(w) ~= 'left' and F.clearTop(w:getWidth(), root:getWidth(), info.plate, info.minimap) or nil
  local targets, strict = F.targets(base, root:getHeight(), info and info.barBottom, info and info.hudTop, clearTop)
  if override then
    targets, strict = {}, {}
    for _, t in ipairs(override) do if base > t then targets[#targets + 1] = t end end
  end
  local spec = F.PARTS[w:getId()]
  -- the same targets keep the fit unless something shows now that did not at the fit: a tab page chosen while the window
  -- was hidden announces itself to no one (widgetShown waits for a visible window), so the window opened again on it
  -- with the old fit (UI tour 2026-12-10, sixth review: the Loot window, fitted on its Filter page, opened on Alerts
  -- with the Reset buttons over the Volume row)
  if not force and st and #targets > 0 and targets[1] == st.fitted and not newlyBelow(w) and not newlyOverlaps(w) then
    return false
  end
  fitting = true
  restoreFit(w)
  local changed = st ~= nil
  if #targets > 0 then
    local before = collect(w)
    local winBefore = rectOf(w)
    for _, target in ipairs(targets) do
      -- a strict target (the room under the plate) only as the window is: no fixed list made lower (F.targets)
      local hard = strict and strict[target] or false
      if hard and F.PLATE_NO[w:getId()] then
        w.chaosFitTried = w.chaosFitTried or {}
        w.chaosFitTried[target] = 'never under the plate (F.PLATE_NO)'
        goto continue
      end
      w:setHeight(target)
      local afterA = collect(w)
      local parts = {}
      local ok, why = false, 'the widgets changed'
      if sameWidgets(before, afterA) then ok, why = F.verify(before, afterA, winBefore, rectOf(w)) end
      if not ok and sameWidgets(before, afterA) and hard and not spec then
        why = why .. '; under the plate no list is made lower'
      elseif not ok and sameWidgets(before, afterA) then
        if shrinkParts(w, before, afterA, base - target, parts) then
          settle(w)
          local afterB = collect(w)
          if sameWidgets(before, afterB) then ok, why = F.verify(before, afterB, winBefore, rectOf(w)) end
        else
          why = why .. '; no list to give the rows'
        end
      end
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
        settle(w)
        local afterC = collect(w)
        if sameWidgets(before, afterC) then
          for i, f in pairs(F.floors(before, spec)) do afterC[i].floor = f end
          ok, why = F.verify(before, afterC, winBefore, rectOf(w))
          if not ok then why = why .. ' (with its own list)' end
        end
      end
      w.chaosFitWhy = not ok and why or nil   -- why the last try was not kept (read by the tests)
      if not ok then
        w.chaosFitTried = w.chaosFitTried or {}
        w.chaosFitTried[target] = why
      end
      if ok then
        w.chaosFit = { base = base, fitted = target, parts = parts }
        w.chaosFit.below = belowSet(w)
        w.chaosFit.overlaps = overlapSet(w)
        changed = true
        break
      end
      for i = #parts, 1, -1 do
        if alive(parts[i].widget) then parts[i].widget:setHeight(parts[i].height) end
      end
      w:setHeight(base)
      ::continue::
    end
  end
  fitting = false
  return changed
end

-- ---------------------------------------------------------------- a window sized by a share of the screen (O952)
-- Options > Interface "Window size" (base patch 0247, key windowSize): read when first needed (client_settings loads
-- after this module), then told by onOption
local shareMode = nil
local function windowSizeMode()
  if shareMode == nil then
    local cs = modules and modules.client_settings
    if cs and cs.getOption then
      local ok, v = pcall(cs.getOption, 'windowSize')
      if ok then shareMode = S.mode(v) end
    end
  end
  return shareMode or S.AUTO
end

-- a window the player sizes by hand (a resize border, game_chaoslayout restores its size): its size is the player's
local function handSized(w)
  for _, c in ipairs(w:getChildren()) do
    if c:getClassName() == 'UIResizeBorder' then return true end
  end
  return false
end

local function setSize(w, s)
  if w:getWidth() ~= s.width then w:setWidth(s.width) end
  if w:getHeight() ~= s.height then w:setHeight(s.height) end
end

-- the size the share asks for: the room of a width is the first height the fit rule would make the window (F.targets)
local function shareTarget(w, rec, share)
  local root = g_ui.getRootWidget()
  if not root or windowSizeMode() ~= S.AUTO then return rec.designed end
  local info = screenInfo()
  local rw, rh = root:getWidth(), root:getHeight()
  return S.size(rec.designed, share, { width = rw, height = rh, roomHeight = function(width)
    local ct = info and sideOf(w) ~= 'left' and F.clearTop(width, rw, info.plate, info.minimap) or nil
    local t = F.targets(1e9, rh, info and info.barBottom, info and info.hudTop, ct)
    return t[1]
  end })
end

-- a window grown past the screen's right or bottom edge from a place of its own (a saved place, a drag) comes back in
local function keepOnScreen(w)
  local root = g_ui.getRootWidget()
  if not root then return end
  local r = w:getRect()
  local x = math.max(0, math.min(r.x, root:getWidth() - r.width - S.MARGIN))
  local y = math.max(0, math.min(r.y, root:getHeight() - r.height - S.MARGIN))
  if x ~= r.x or y ~= r.y then
    w:breakAnchors()
    w:setPosition({ x = x, y = y })
  end
end

-- the window at the share of the screen (share_logic.lua). Returns true when its size changed. w.chaosShare = {
-- designed = the size it had at its first opening, applied = the grown size or nil, off = true once anyone else set
-- its size, why = why the last growth was not kept (read by the tests) }.
local function shareSize(w)
  if fitting or not alive(w) or not topLevel(w) or isMobile() or KEEP_PLACE[w:getId()] then return false end
  local share = S.shareOf(w:getId())
  if not share then return false end
  local rec = w.chaosShare
  if rec and rec.off then return false end
  local now = { width = w:getWidth(), height = w:getHeight() }
  if now.width <= 0 or now.height <= 0 then return false end   -- before its first layout
  if not rec then
    if handSized(w) then
      w.chaosShare = { off = true }
      return false
    end
    rec = { designed = now }
    w.chaosShare = rec
  elseif not S.ours(now, { designed = rec.designed, applied = rec.applied, fitted = w.chaosFit and w.chaosFit.fitted }) then
    rec.off = true
    return false
  end
  local want = shareTarget(w, rec, share)
  local d = rec.designed
  if want.width == d.width and want.height == d.height then
    if not rec.applied then return false end   -- as before: the designed size, the fit rule's height kept
  elseif rec.applied and want.width == rec.applied.width and want.height == rec.applied.height
      and now.width == want.width and now.height == want.height then
    fitting = true
    keepOnScreen(w)   -- the same size at a place of its own
    fitting = false
    return false
  end
  fitting = true
  restoreFit(w)
  setSize(w, d)
  rec.applied, rec.why = nil, nil
  if want.width ~= d.width or want.height ~= d.height then
    settle(w)
    local before = collect(w)
    local winBefore = rectOf(w)
    setSize(w, want)
    settle(w)
    local after = collect(w)
    local final = d
    if sameWidgets(before, after) then
      -- an axis where no list took the room keeps its designed size
      local g = S.grows(before, after, want.width - d.width, want.height - d.height)
      final = { width = g.width and want.width or d.width, height = g.height and want.height or d.height }
      if not g.width and not g.height then rec.why = 'no list grows with the window' end
    else
      rec.why = 'the widgets changed'
    end
    if final.width ~= want.width or final.height ~= want.height then
      setSize(w, final)
      settle(w)
      after = collect(w)
    end
    if final.width ~= d.width or final.height ~= d.height then
      local ok, why = false, 'the widgets changed'
      if sameWidgets(before, after) then ok, why = S.verify(before, after, winBefore, rectOf(w)) end
      if ok then
        rec.applied = final
      else
        rec.why = why
        setSize(w, d)
        settle(w)
      end
    end
    if rec.applied then keepOnScreen(w) end
  end
  fitting = false
  local changed = w:getWidth() ~= now.width or w:getHeight() ~= now.height
  if changed then w.chaosShareMoved = true end
  return changed
end

-- the corner ornaments of a window that stand out of its frame (client_chaos_theme: &chaosOrnate, &chaosOrnInset): the
-- window is placed with room for them (placed flush to the edge, game_offsets lost them at 960 x 540; where no room is
-- left, ChaosTheme.ornamentOverhang draws them in)
local ORN_INSET = 8
ornInset = function(w)
  local orn = w.chaosOrnate
  if orn ~= true and orn ~= 'true' then return 0 end
  return tonumber(w.chaosOrnInset) or ORN_INSET
end

-- a phone (UI audit 2026-12-16): the window keeps between the menu bar and the hotbar with its globes
-- (share_logic.lua S.mobileBand). Made lower to the band when nothing that shows is cut (its lists give the rows and
-- scroll, the fit rule's verify), then moved inside it; a window still taller starts under the menu bar and the screen
-- fit's drag and wheel scroll it. A place the player dragged it to is kept.
local function mobileFit(w)
  w.chaosCentreDone = true
  local info = screenInfo()
  local band = info and S.mobileBand(info.root, info.barBottom, info.hudTop, F.MARGIN)
  if not band then return end
  fitHeight(w, false, { band.height })
  if w.chaosMoved then return end
  local r = w:getRect()
  local y = S.mobileY(r.y, r.height, band)
  local x = math.max(info.root.x, math.min(r.x, info.root.x + info.root.width - r.width))
  if y == r.y and x == r.x then return end
  fitting = true
  w:breakAnchors()
  w:setPosition({ x = x, y = y })
  fitting = false
end

-- once the window has had its layout: placed when nobody chose its place (see centre_logic.lua C.openPosition)
local function centreNow(w)
  w.chaosCentreQueued = nil
  if fitting or not alive(w) or w.chaosCentreDone or KEEP_PLACE[w:getId()] then return end
  if not w:isVisible() or not topLevel(w) then return end
  if isMobile() then return mobileFit(w) end
  local shared = shareSize(w)
  local refit = fitHeight(w)
  if w.chaosShareMoved then shared, w.chaosShareMoved = true, nil end
  if w.chaosMoved then return end
  local info = screenInfo()
  if not info then return end
  local r = w:getRect()
  if sideOf(w) == 'left' and (refit or shared or w.chaosPlaced or not C.validPosition({ x = r.x, y = r.y }, r, info.root)
      or C.atRootCentre({ x = r.x, y = r.y }, r, info.root)) then
    w.chaosCentreDone = true
    local p = P.leftPlace({ width = r.width, height = r.height }, info.root, info.barBottom, ornInset(w))
    fitting = true
    w:breakAnchors()
    w:setPosition(p)
    w.chaosPlaced = true
    fitting = false
    return
  end
  info.pos, info.size = { x = r.x, y = r.y }, { width = r.width, height = r.height }
  info.replace = refit or shared or w.chaosPlaced == true
  info.inset = ornInset(w)
  -- made lower to clear the hotbar: it stays above it (else it was placed over the hotbar to spare the portrait)
  -- (O952) grown by the share to the room above the hotbar: the same
  local st = w.chaosFit
  local held = st and st.fitted or (w.chaosShare and w.chaosShare.applied and r.height)
  if held and info.hudTop and held <= info.hudTop - (info.barBottom or info.root.y) - 2 * F.MARGIN then
    info.clearBottom = info.hudTop - F.MARGIN
    -- made lower to stand under the character plate: it opens under it (F.clearTop)
    local ct = F.clearTop(r.width, info.root.width, info.plate, info.minimap)
    if ct and held <= info.hudTop - ct - 2 * F.MARGIN then info.clearTop = ct + F.MARGIN end
  end
  if not info.clearBottom then
    -- too wide to stand beside the plate, low enough to keep under it: from under the plate to the screen's bottom
    -- (UI tour 2026-12-10, third review: the Deck of Cards and the Tower covered the plate at 960 x 540)
    local ct = F.clearTop(r.width, info.root.width, info.plate, info.minimap)
    if ct and r.height <= info.root.y + info.root.height - ct - 2 * F.MARGIN then info.clearTop = ct + F.MARGIN end
  end
  w.chaosCentreDone = true
  local p = C.openPosition(info)
  if not p or (p.x == r.x and p.y == r.y) then return end
  fitting = true
  w:breakAnchors()
  w:setPosition(p)
  w.chaosPlaced = true
  fitting = false
end

-- windows that never hide another one and are never hidden: the card that explains a window (game_howitworks) stands
-- beside or over it on purpose; the perf HUD; the sign-in panel and the update panel of the login screen (the update
-- panel opens over the sign-in panel at every start: with a remembered login the sign-in panel showed first, on a small
-- first frame the update panel covered it and closed it, and the login screen stayed empty: owner log 2026-12-20);
-- the login waiting list (client_entergame, S4): Options opened over it hid it, and the stock code only makes it anew
-- when it is gone, so the place in the queue stayed hidden until the next login
local NO_COVER = { howWindow = true, chaosPerfWindow = true, cindersSheet = true, cindersInventory = true,
                   enterGame = true, chaosUpdatePanel = true, waitingWindow = true }

-- ---------------------------------------------------------------- one window a side (panel_logic.lua)
-- closed the way its own close button does it, so its module knows
local function closeWindow(o)
  local esc = modules.game_escclose
  if not (esc and esc.closeWindow and esc.closeWindow(o)) then o:hide() end
end

-- the open windows of the other sides that a window of `side` closes; keep: the one that opens
local function closeSides(side, keep)
  for _, o in ipairs(g_ui.getRootWidget():getChildren()) do
    if o ~= keep and alive(o) and o:isVisible() and o:getClassName() == 'UIWindow' and not KEEP_PLACE[o:getId()]
        and P.closes(side, sideOf(o)) then
      closeWindow(o)
    end
  end
end

local function dockApi()
  local m = modules.game_chaosdock
  local d = m and rawget(m, 'ChaosDock')
  return d and d.isOpen and d.isOpen() and d or nil
end

local function closeOthers(w)
  local side = alive(w) and w:isVisible() and sideOf(w)
  if not side or KEEP_PLACE[w:getId()] then return end
  closeSides(side, w)
  local panels = modules.game_cinderspanels
  if panels and panels.releaseSheet then panels.releaseSheet() end
  local dock = dockApi()
  -- the Market and the Store opened from the dock's own tab belong to it
  if not dock or dock.owns and dock.owns(w) then return end
  local r = w:getRect()
  if side == 'full' or P.overDock(r.x, r.width, g_ui.getRootWidget():getRect(), dock.coverRight()) then dock.close() end
end

-- a side panel that is no window of the list opens: the character sheet ('left') or the dock ('right', its width)
function sideOpened(side, width)
  if not sidesOn or not installed or g_app.isMobile() then return end
  closeSides(side)
  if side ~= 'right' then return end
  local root = g_ui.getRootWidget()
  for _, o in ipairs(root:getChildren()) do
    if alive(o) and o:isVisible() and sideOf(o) == 'left' and not KEEP_PLACE[o:getId()]
        and P.overDock(o:getRect().x, o:getRect().width, root:getRect(), width) then
      closeWindow(o)
    end
  end
end

function place(w) centreNow(w) end

-- the side of an open window (game_chaosdock: the Store it opened keeps the side it got), nil for none
function side(w) return sideOf(w) end

-- off: every window opens in the middle (the tests walk that rule too)
function setSides(on) sidesOn = on end

local function overlapArea(a, b)
  local ox = math.min(a.x + a.width, b.x + b.width) - math.max(a.x, b.x)
  local oy = math.min(a.y + a.height, b.y + b.height) - math.max(a.y, b.y)
  if ox <= 0 or oy <= 0 then return 0 end
  return ox * oy
end

-- a window opened over an older one that it mostly covers: the older one is closed, so no strip of it shows round the
-- new one and nothing the player opens next stays behind it (UI tour 2026-12-10: the Help window behind Quest Log,
-- Autoloot and Hunt; behind the DPS meter, the stash, the VIP list and the Quest Tracker). Rule: C.hides.
local function hideCovered(w)
  if not alive(w) or not w:isVisible() or not topLevel(w) or NO_COVER[w:getId()] or isMobile() then return end
  local root = g_ui.getRootWidget()
  local mine = rectOf(w)
  for _, o in ipairs(root and root:getChildren() or {}) do
    if o ~= w and alive(o) and o:getClassName() == 'UIWindow' and o:isVisible() and not NO_COVER[o:getId()]
        and not KEEP_PLACE[o:getId()] and C.hides(mine, rectOf(o)) then
      o:hide()
    end
  end
end

-- the hub menu is such a panel. The window of a side that it hid comes back when the menu closes, unless the pick took
-- its place: else a click on Inventory would close the window that stands beside it (seen in a client 2026-12-23)
local underHub
local function hubClosed()
  local o = underHub
  underHub = nil
  if not alive(o) or o:isVisible() or not sideOf(o) then return end
  local root = g_ui.getRootWidget()
  local sheet = root:getChildById('cindersSheet')
  if alive(sheet) and sheet:isVisible() then return end
  for _, w in ipairs(root:getChildren()) do
    if alive(w) and w:isVisible() and w:getClassName() == 'UIWindow' and P.closes(sideOf(w), sideOf(o)) then return end
  end
  local dock = dockApi()
  local r = rectOf(o)
  if dock and (sideOf(o) == 'full' or P.overDock(r.x, r.width, rectOf(root), dock.coverRight())) then return end
  o:show()
end

-- a panel of the game screen (the DPS meter, a side dock or side panel window) that the player opens under a window of
-- the root: it cannot be raised above the root's windows, so a root window that covers much of it is closed
local HUB = 'chaosHubWindow'
local function hidesPanel(p)
  if not alive(p) or isMobile() then return end
  local root = g_ui.getRootWidget()
  local mine = rectOf(p)
  if mine.width <= 0 or mine.height <= 0 then return end
  for _, o in ipairs(root and root:getChildren() or {}) do
    if alive(o) and o:getClassName() == 'UIWindow' and o:isVisible() and not NO_COVER[o:getId()]
        and not KEEP_PLACE[o:getId()] and C.coversPanel(rectOf(o), mine) then
      if p:getId() == HUB and sideOf(o) then underHub = o end
      o:hide()
    end
  end
end

-- ---------------------------------------------------------------- the layer above the windows
-- widgets on the root that stay above every window (the toasts of game_chaosnotify set `chaosTopLayer = true`): a window
-- raised as it shows or when it takes the focus used to cover them (UI tour 2026-12-10: the "New Adventurer" toast half
-- behind the Spellbook). Called after every raise of a window here; game_howitworks calls it after raising its card.
function raiseTopLayer()
  local root = g_ui.getRootWidget()
  for _, c in ipairs(root and root:getChildren() or {}) do
    if c.chaosTopLayer and alive(c) and c:isVisible() then c:raise() end
  end
end

local function raiseWindow(w)
  w:raise()
  raiseTopLayer()
end

local function queueCentre(w)
  if w.chaosCentreDone or w.chaosCentreQueued or not topLevel(w) then return end
  w.chaosCentreQueued = true
  addEvent(function()
    centreNow(w)
    closeOthers(w)
    hideCovered(w)
  end)
end

-- ---------------------------------------------------------------- widgets inside windows and panels
-- the root's child a widget belongs to, or nil (a widget on no tree)
local function rootChild(w)
  local root = g_ui.getRootWidget()
  local depth = 0
  while w and depth < 64 do
    local p = w:getParent()
    if p == root then return w end
    w, depth = p, depth + 1
  end
  return nil
end

local PANEL_CLASSES = { UIWindow = true, UIMiniWindow = true }
local PANEL_IDS = { dpsMeter = true }

-- a widget shown: a tab page in a window made lower is judged again (the fit was checked on the page that showed when
-- the window opened; Siege, Achievements and the Collection Log ran their other pages under the bottom edge), and a
-- panel of the game screen comes to the front
local function widgetShown(w)
  if fitting or not alive(w) then return end
  local top = rootChild(w)
  if not top then return end
  if top == w then
    -- a mini window straight on the root: raised like a window
    if w:getClassName() == 'UIMiniWindow' then raiseWindow(w) end
    return
  end
  if top:getClassName() == 'UIWindow' then
    if top.chaosFit and not top.chaosRefitQueued and top:isVisible() then
      top.chaosRefitQueued = true
      addEvent(function()
        top.chaosRefitQueued = nil
        if not alive(top) or not top:isVisible() then return end
        -- under the bottom edge, or over a sibling (the Loot window's Alerts page: its Volume row under the Reset
        -- buttons, UI tour 2026-12-10, fifth review): fitted again with the page shown
        if not newlyBelow(top) and not newlyOverlaps(top) then return end
        local height = top:getHeight()
        if fitHeight(top, true) and not top.chaosMoved and (top:getHeight() ~= height or not top.chaosFit) then
          top.chaosCentreDone = nil
          centreNow(top)
        end
      end)
    end
    return
  end
  if PANEL_CLASSES[w:getClassName()] or PANEL_IDS[w:getId()] then
    addEvent(function() if alive(w) and w:isVisible() then hidesPanel(w) end end)
  end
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

-- a window that takes the focus is raised by the engine's UIWindow; the toasts go back above it
local function hook_onFocusChange(self, focused, reason)
  local r = callBase(base.onFocusChange, self, focused, reason)
  if focused and alive(self) and topLevel(self) then raiseTopLayer() end
  return r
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

local function hook_widgetVisibility(self, visible)
  callBase(base.widgetVisibility, self, visible)
  if visible then widgetShown(self) end
end

-- Coalesce a close + open in one frame to avoid flashing the minimap.
local coverQueued = false
local function hook_onVisibilityChange(self, visible)
  local rp = rawget(_G, 'ChaosRightPanel')
  if not coverQueued and rp and rp.refreshWindowCover then
    coverQueued = true
    addEvent(function()
      coverQueued = false
      rp.refreshWindowCover()
    end)
  end
  callBase(base.onVisibilityChange, self, visible)
  if visible and alive(self) and not topLevel(self) then widgetShown(self) end
  if visible then
    if alive(self) and topLevel(self) then
      shareSize(self)
      fitHeight(self)
      -- opened from the menu while another window is open: on top of it, not behind (the focus raised it only when
      -- the module asked for the focus); the toasts stay above it
      raiseWindow(self)
    end
    fitOpen(self)
    queueCentre(self)
  else
    self.chaosFitOpened = nil
    self.chaosCentreDone = nil
    if underHub and self:getId() == HUB then addEvent(hubClosed) end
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
local widgetClass  -- UIWidget, when its visibility hook is ours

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
  base.onFocusChange = rawget(UIWindow, 'onFocusChange')
  mine = { onDragMove = hook_onDragMove, onMouseWheel = hook_onMouseWheel,
    onVisibilityChange = hook_onVisibilityChange, onGeometryChange = hook_onGeometryChange,
    onFocusChange = hook_onFocusChange }
  for name, fn in pairs(mine) do UIWindow[name] = fn end
  -- every other widget: a tab page shown, a panel opened (UIMiniWindow keeps its own field when it has one)
  local W = rawget(_G, 'UIWidget')
  if type(W) == 'table' and W ~= UIWindow then
    base.widgetVisibility = rawget(W, 'onVisibilityChange')
    W.onVisibilityChange = hook_widgetVisibility
    widgetClass = W
  end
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
  if widgetClass and rawget(widgetClass, 'onVisibilityChange') == hook_widgetVisibility then
    widgetClass.onVisibilityChange = base.widgetVisibility
  end
  widgetClass = nil
  if rootHooked and disconnect then pcall(disconnect, rootHooked, { onGeometryChange = onRootGeometry }) end
  rootHooked = nil
  installed = false
end

-- Options > Interface "Window size" (base patch 0247): 1 automatic, 2 fixed. The open windows take it at once.
function onOption(name, value)
  if name ~= 'windowSize' then return end
  shareMode = S.mode(value)
  if not installed then return end
  local root = g_ui.getRootWidget()
  for _, w in ipairs(root and root:getChildren() or {}) do
    if alive(w) and w:getClassName() == 'UIWindow' and w:isVisible() and w.chaosShare then
      w.chaosCentreDone = nil
      centreNow(w)
    end
  end
end

function init()
  install()
end

function terminate()
  uninstall()
end
