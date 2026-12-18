-- luajit client/overlay/modules/game_rightpaneltoggle/rightpaneltoggle_test.lua (also lua5.3), from the repo root.
-- The logic (rightpaneltoggle_core.lua), then the module on a fake engine: hide, show, the dock, a new window, cinema,
-- the two column move once per character, the phone.
local DIR = 'client/overlay/modules/game_rightpaneltoggle/'
dofile(DIR .. 'rightpaneltoggle_core.lua')
local C = ChaosRightPanelCore

local fails, count = 0, 0
local function eq(a, b, msg)
  count = count + 1
  if a ~= b then
    fails = fails + 1
    print(('FAIL %s: got %s, want %s'):format(msg, tostring(a), tostring(b)))
  end
end

-- ---------------------------------------------------------------- logic
local n = C.normalize(nil)
eq(n.hidden, false, 'no node: shown')
eq(next(n.migrated), nil, 'no node: nobody moved')
n = C.normalize({ hidden = 'true', dock = true, migrated = { Ana = true, [''] = true, Bob = 'nope', [3] = true } })
eq(n.hidden, true, 'saved hidden')
eq(n.dock, true, 'the dock was open')
eq(n.migrated.Ana, true, 'a moved character')
eq(n.migrated[''], nil, 'an empty name dropped')
eq(n.migrated.Bob, nil, 'a bad flag dropped')
eq(C.normalize({ hidden = false, dock = true }).dock, false, 'shown: no dock to reopen')

eq(C.wantColumns(false, 1280, 0), 2, '1280: two columns')
eq(C.wantColumns(false, 1920, 0), 2, '1920: two columns')
eq(C.wantColumns(true, 1920, 0), 1, 'a phone keeps one')
eq(C.wantColumns(false, 900, 0), 1, 'too narrow for two: one')
eq(C.wantColumns(false, 1280, 400), 1, 'left panels take the room: one')
eq(C.wantColumns(false, 0, 0), 2, 'no width known yet: two')

local st = C.normalize(nil)
local add, marked = C.migrate(st, 'Ana', 1, 2)
eq(add, 1, 'one column: one more')
eq(marked, true, 'marked')
add, marked = C.migrate(st, 'Ana', 1, 2)
eq(add, 0, 'the second time nothing (the player took it away)')
eq(marked, false, 'already marked')
eq(C.migrate(st, 'Bob', 2, 2), 0, 'two already')
eq(C.migrate(st, 'Cid', 0, 2), 2, 'none: two')
eq(C.migrate(st, 'Dee', 1, 1), 0, 'a phone: none')
eq(C.migrate(st, 'Eve', 1, 9), 3, 'never past the base limit of 4')
eq(C.migrate(st, nil, 1, 2), 0, 'no name yet')
eq(C.migrate(st, '', 1, 2), 0, 'empty name')

-- a full-screen window over the game (the passive tree): the minimap and the button hide under it
eq(C.covered(nil), false, 'no covers table: not covered')
eq(C.covered({}), false, 'no cover open')
eq(C.covered({ game_passivetree = true }), true, 'the tree open: covered')
eq(C.covered({ a = false }), false, 'a cover closed')
eq(C.coverStep(true, true, false), 'hide', 'covered, shown: hide')
eq(C.coverStep(true, false, false), nil, 'covered, already hidden: nothing')
eq(C.coverStep(false, false, true), 'show', 'cover closed, it hid it: show')
eq(C.coverStep(false, false, false), nil, 'cover closed, the player closed it: stays closed')
eq(C.coverStep(false, true, true), nil, 'cover closed, already shown: nothing')

local b = C.button(true, true, false)
eq(b.visible, true, 'hidden: the button shows')
eq(b.cell, C.CELL_SHOW, 'hidden: chevron to the left')
eq(b.tip, 'Show panel', 'hidden: Show panel')
b = C.button(false, true, false)
eq(b.cell, C.CELL_HIDE, 'shown: chevron to the right')
eq(b.tip, 'Hide panel', 'shown: Hide panel')
eq(C.button(false, true, true).visible, false, 'cinema mode hides it')
eq(C.button(true, false, false).visible, false, 'offline: no button')
eq(C.clip(C.CELL_SHOW), '0 0 16 16', 'clip of show')
eq(C.clip(C.CELL_HIDE), '0 16 16 16', 'clip of hide')

local fp = C.floatPlace({ x = 0, y = 0, width = 1280, height = 720 }, { width = 178, height = 160 },
  { x = 1264, y = 336, width = 16, height = 48 })
eq(fp.x, 1280 - 178 - 6, 'floating minimap: the top right corner, 6 px in')
eq(fp.y, 6, 'floating minimap: 6 px from the top')
fp = C.floatPlace({ x = 0, y = 0, width = 1280, height = 300 }, { width = 178, height = 200 },
  { x = 1264, y = 126, width = 16, height = 48 })
eq(fp.x, 1264 - 6 - 178, 'a tall minimap on a short map: left of the button')
fp = C.floatPlace({ x = 0, y = 0, width = 960, height = 540 }, { width = 200, height = 180 },
  { x = 932, y = 234, width = 28, height = 72 })
eq(fp.x, 960 - 200 - 6, 'mobile: the corner, clear of the 72 px button')
eq(C.floatPlace({ x = 10, y = 0, width = 100, height = 100 }, { width = 178, height = 50 }).x, 10, 'never left of the map')

-- floating minimap size clamping, presets and persistence
do
  local mr = { x = 0, y = 0, width = 1280, height = 720 }
  local d = C.clampFloatSize(nil, mr)
  eq(d.width, C.FLOAT_DEFAULT.width, 'default float width')
  eq(d.height, C.FLOAT_DEFAULT.height, 'default float height')
  local big = C.clampFloatSize({ width = 9999, height = 9999 }, mr)
  eq(big.width, math.floor(1280 * C.FLOAT_MAX_SHARE.width), 'clamped max width')
  eq(big.height, math.floor(720 * C.FLOAT_MAX_SHARE.height), 'clamped max height')
  local small = C.clampFloatSize({ width = 50, height = 50 }, mr)
  eq(small.width, C.FLOAT_MIN.width, 'clamped min width')
  eq(small.height, C.FLOAT_MIN.height, 'clamped min height')
  local n1 = C.nextFloatSize(d, mr)
  eq(n1.width > d.width, true, 'nextFloatSize grows from default')
  local n2 = C.nextFloatSize({ width = 500, height = 400 }, mr)
  eq(n2.width, C.FLOAT_PRESETS[1].width, 'nextFloatSize wraps back to smallest preset')
  local norm = C.normalize({ hidden = true, floatSize = { width = 340, height = 280 } })
  eq(norm.floatSize.width, 340, 'normalize keeps floatSize width')
  eq(norm.floatSize.height, 280, 'normalize keeps floatSize height')
end

-- owner 2026-12-18 (1490 x 714): the map panel reached above the screen, the minimap's title row with its size button
-- was off the screen; its right border, at the map's edge, could not make it bigger
do
  local screen = { x = 0, y = 0, width = 1490, height = 714 }
  local tall = { x = 0, y = -63, width = 1490, height = 840 }
  local vm = C.visibleMap(tall, screen)
  eq(vm.y, 0, 'visible map: from the screen top')
  eq(vm.height, 714, 'visible map: to the screen bottom')
  eq(vm.width, 1490, 'visible map: its width')
  eq(C.visibleMap(tall, nil), tall, 'no screen: the map as it is')
  eq(C.visibleMap(tall, { x = 0, y = 0, width = 0, height = 0 }), tall, 'an empty screen rect: the map as it is')
  eq(C.visibleMap(nil, screen), nil, 'no map')
  local p = C.floatPlace(vm, C.FLOAT_DEFAULT)
  eq(p.y, C.FLOAT_GAP, 'its title row on the screen')
  eq(p.x, 1490 - C.FLOAT_DEFAULT.width - C.FLOAT_GAP, 'at the right edge')
  -- 800 x 600: the menu bar reaches the minimap's corner, it stands under the bar
  local bar = { x = 220, y = 4, width = 316, height = 36 }
  local small = C.visibleMap({ x = 0, y = -112, width = 800, height = 824 }, { x = 0, y = 0, width = 800, height = 600 })
  local q = C.floatPlace(small, C.FLOAT_DEFAULT, nil, nil, { bar })
  eq(q.y, 4 + 36 + C.FLOAT_GAP, 'under the menu bar where it reaches the corner')
  eq(q.x, 800 - C.FLOAT_DEFAULT.width - C.FLOAT_GAP, 'still at the right edge')
  eq(C.floatPlace(small, C.FLOAT_DEFAULT, nil, nil, { { x = 0, y = 4, width = 200, height = 36 } }).y, C.FLOAT_GAP,
    'a bar far from the corner: at the top')
  local low = C.floatPlace({ x = 0, y = 0, width = 800, height = 200 }, { width = 264, height = 224 })
  eq(low.y, 0, 'taller than the map: the title row wins')
  -- a drag of its left edge: left grows it, the height in proportion, inside the limits
  local d = C.dragFloatSize({ width = 264, height = 224 }, -66, vm)
  eq(d.width, 330, 'dragged 66 px left: 66 px wider')
  eq(d.height, 280, 'the height in proportion')
  eq(C.dragFloatSize({ width = 264, height = 224 }, 40, vm).width, 224, 'dragged right: narrower')
  eq(C.dragFloatSize({ width = 264, height = 224 }, 500, vm).width, C.FLOAT_MIN.width, 'never under the minimum')
  eq(C.dragFloatSize({ width = 264, height = 224 }, -5000, vm).width, math.floor(1490 * C.FLOAT_MAX_SHARE.width),
    'never over its share of the map')
end

eq(C.newWindow({ 'minimapWindow' }, { 'minimapWindow' }), false, 'nothing new')
eq(C.newWindow({ 'minimapWindow' }, { 'minimapWindow', 'container3' }), true, 'a corpse opened')
eq(C.newWindow({ 'a', 'b' }, { 'b' }), false, 'one closed')
eq(C.newWindow(nil, nil), false, 'no lists')

eq(C.minimapMode(true, false, 2, true), 'float', 'hidden: floats')
eq(C.minimapMode(true, true, 1, true), 'float', 'hidden on a phone: floats')
eq(C.minimapMode(false, false, 2, true), 'span', 'two empty columns: spans')
eq(C.minimapMode(false, false, 2, false), nil, 'a window in the other column: in its column')
eq(C.minimapMode(false, false, 1, true), nil, 'one column: in it')
eq(C.minimapMode(false, true, 2, true), nil, 'a phone: in its column')
local sp = C.spanPlace({ { x = 1102, y = 0, width = 178 }, { x = 925, y = 0, width = 178 } }, 4, 160)
eq(sp.x, 925, 'span: leftmost edge')
eq(sp.width, 355, 'span: both columns')
eq(sp.y, 4, 'span: at its place in the column')
eq(sp.height, 160, 'span: its own height')
eq(C.spanPlace({}, 0, 160), nil, 'no columns: no span')

-- ---------------------------------------------------------------- the module on a fake engine
local W = {}
W.__index = W
local function widget(class, id, parent)
  local w = setmetatable({ class = class, id = id, kids = {}, visible = true, width = 178, x = 0 }, W)
  if parent then w.parent = parent parent.kids[#parent.kids + 1] = w end
  return w
end
function W:getChildren() local t = {} for i, k in ipairs(self.kids) do t[i] = k end return t end
function W:getChildById(id) for _, k in ipairs(self.kids) do if k.id == id then return k end end return nil end
function W:getId() return self.id end
function W:getClassName() return self.class end
function W:isDestroyed() return self.destroyed == true end
function W:destroy()
  self.destroyed = true
  if self.parent then self.parent:removeChild(self) end
end
function W:isExplicitlyVisible() return self.visible end
function W:isVisible() return self.visible end
function W:setVisible(v) self.visible = v == true end
function W:show() self.visible = true end
function W:hide() self.visible = false end
function W:raise() end
function W:getWidth() return self.width end
function W:setTooltip(t) self.tooltip = t end
function W:setImageClip(c) self.clip = c end
function W:getChildIndex(c) for i, k in ipairs(self.kids) do if k == c then return i end end return nil end
function W:getChildCount() return #self.kids end
function W:removeChild(c)
  for i, k in ipairs(self.kids) do if k == c then table.remove(self.kids, i) c.parent = nil return end end
end
function W:insertChild(i, c) table.insert(self.kids, i, c) c.parent = self end
function W:getParent() return self.parent end
function W:setParent(p)
  if self.parent then self.parent:removeChild(self) end
  if p then p.kids[#p.kids + 1] = self self.parent = p end
end
function W:breakAnchors() self.anchored = false self.anchors = {} end
function W:addAnchor(edge, target, to) self.anchors = self.anchors or {} self.anchors[#self.anchors + 1] = { edge, target, to } end
function W:getTooltip() return self.tooltip end
function W:getX() return self.x or 0 end
function W:isPressed() return self.pressed == true end
function W:recursiveGetChildById(id)
  for _, k in ipairs(self.kids) do
    if k.id == id then return k end
    local f = k:recursiveGetChildById(id)
    if f then return f end
  end
  return nil
end
function W:getSize() return { width = self.width, height = self.height or 0 } end
function W:setSize(sz) self.width, self.height = sz.width, sz.height end
function W:getHeight() return self.height or 0 end
function W:setHeight(h) self.height = h end
function W:setId(id) self.id = id end
function W:setPosition(p) self.x, self.y = p.x, p.y end
function W:getRect() return { x = self.x or 0, y = self.y or 0, width = self.width, height = self.height or 0 } end
function W:isLocked() return false end

local root = widget('UIWidget', 'gameRootPanel')
root.width = 1280
local rp = widget('UIWidget', 'gameRightPanels', root)
widget('UIWidget', 'gameLeftPanels', root).width = 0
local panel1 = widget('UIMiniWindowContainer', 'gameRightPanel', rp)
panel1.x = 1102
local minimap = widget('UIMiniWindow', 'minimapWindow', panel1)
minimap.height = 160
local expandBtn = widget('UIButton', 'expandMap', minimap)
expandBtn.tooltip = 'Expand minimap'
-- the base resize border (minimap.otui): right edge, 5 px, its limits equal in the column (hidden)
local border = widget('UIResizeBorder', 'resizeBorder', minimap)
border.width, border.visible = 5, false
border.anchors = { { 'right', 'parent', 'right' } }
border.minimum, border.maximum = 178, 178
function border:getMinimum() return self.minimum end
function border:getMaximum() return self.maximum end
function border:setMinimum(v) self.minimum = v end
function border:setMaximum(v) self.maximum = v end
local skills = widget('UIMiniWindow', 'skillWindow', panel1)
skills.visible = false -- the dock keeps the column to the minimap
local mapPanel = widget('UIWidget', 'gameMapPanel', root)
mapPanel.x, mapPanel.y, mapPanel.width, mapPanel.height = 0, 0, 1102, 720
local added = 0

local online, char, phone = false, 'Ana', false
local events = {}
local settings = {}
local dockOpen, dockToggles = false, 0
local cinema = false
local gameHandlers

_G.g_app = { isMobile = function() return phone end }
_G.g_game = { isOnline = function() return online end, getCharacterName = function() return char end }
_G.g_settings = {
  getNode = function(k) return settings[k] end,
  setNode = function(k, v) settings[k] = v end,
}
_G.g_ui = {
  importStyle = function() end,
  createWidget = function(style, parent)
    if style == 'UIWidget' then return widget('UIWidget', 'new', parent) end
    local w = widget('UIButton', 'chaosRightPanelToggle', parent)
    w.x, w.y, w.width, w.height = 1264, 336, 16, 48
    widget('UIWidget', 'glyph', w)
    w.style = style
    return w
  end,
}
_G.tr = function(s) return s end
_G.AnchorLeft, _G.AnchorRight, _G.AnchorTop, _G.AnchorBottom = 'left', 'right', 'top', 'bottom'
_G.connect = function(obj, h) if obj == g_game then gameHandlers = h end end
_G.disconnect = function() end
_G.scheduleEvent = function(fn) events[#events + 1] = fn return fn end
_G.removeEvent = function(e) for i, f in ipairs(events) do if f == e then table.remove(events, i) return end end end
_G.ChaosCinema = { isOn = function() return cinema end }
local Dock = {
  isOpen = function() return dockOpen end,
  toggle = function() dockOpen = not dockOpen dockToggles = dockToggles + 1 end,
}
_G.modules = {
  game_interface = {
    getRootPanel = function() return root end,
    getMapPanel = function() return mapPanel end,
    addRightPanel = function()
      added = added + 1
      local p = widget('UIMiniWindowContainer', 'rightPanel' .. (#rp.kids + 1), nil)
      p.parent = rp
      p.x = rp.kids[1] and (rp.kids[1].x - 177) or 1102 -- the base box: spacing -1, the new column on the left
      table.insert(rp.kids, 1, p)
      return p
    end,
  },
  game_chaosdock = { ChaosDock = Dock },
  game_minimap = {},
}
-- the base full map: the minimap window hides, its map widget fills the root; the close shows the window again
local function baseToggleFullMap()
  local m = modules.game_minimap
  if not m.fullmapView then
    m.fullmapView = true
    minimap:hide()
  else
    m.fullmapView = false
    minimap:show()
  end
end
modules.game_minimap.toggleFullMap = baseToggleFullMap

local function runEvents()
  local list = events
  events = {}
  for _, fn in ipairs(list) do fn() end
end

dofile(DIR .. 'rightpaneltoggle.lua')
local M = ChaosRightPanel
local left = widget('UIMiniWindowContainer', 'leftPanel', root:getChildById('gameLeftPanels'))
local arrow = widget('UIButton', 'addRightPanelButton', root)
local actions = widget('UIWidget', 'gameLeftActionPanel', root)
settings[C.NODE] = { hidden = false, dock = true }
M.init()
eq(gameHandlers ~= nil, true, 'game events connected')
online = true
gameHandlers.onGameStart()
local button = root:getChildById('chaosRightPanelToggle')
eq(button, nil, 'no desktop edge button')
runEvents()
eq(added, 0, 'no automatic second column')
eq(left.visible or panel1.visible, false, 'both sides hidden')
eq(arrow.visible or actions.visible, false, 'no add buttons or vertical bars')
eq(M.toggle(), false, 'legacy toggle cannot reopen the bars')
eq(settings[C.NODE].hidden, false, 'saved configuration unchanged')
-- the minimap floats over the map's top right corner at the comfortable desktop default, a stand-in keeps its place
eq(minimap.parent, root, 'hidden: the minimap is on the game root')
eq(minimap.visible, true, 'hidden: the minimap stays visible')
eq(minimap.width, C.FLOAT_DEFAULT.width, 'desktop floating default width')
eq(minimap.height, C.FLOAT_DEFAULT.height, 'desktop floating default height')
eq(minimap.x, 1102 - C.FLOAT_DEFAULT.width - 6, 'over the map\'s top right corner')
eq(minimap.y, 6, 'at the top')
eq(expandBtn.visible, true, 'its expand button stays visible to resize while floating')
-- clicking expandMap grows the floating minimap and saves floatSize; user drag resize is preserved across ticks
expandBtn.onClick()
eq(minimap.width > C.FLOAT_DEFAULT.width, true, 'expandMap grows floating minimap width')
eq(settings[C.NODE].floatSize.width, minimap.width, 'floatSize persisted')
minimap:setSize({ width = 300, height = 250 })
runEvents()
eq(minimap.width, 300, 'manual resize preserved across tick')
eq(minimap.height, 250, 'manual height resize preserved across tick')
-- reset back to desktop default for subsequent assertions
minimap:setSize({ width = C.FLOAT_DEFAULT.width, height = C.FLOAT_DEFAULT.height })
runEvents()
eq(expandBtn.tooltip, 'Bigger map (click again: back to the smallest)', 'floating: the size button says what it does')
-- the resize border moves to the left edge while floating: a drag to the left grows the minimap and is saved
eq(border.visible, true, 'floating: the resize border shows')
eq(border.anchors[1][1], 'left', 'floating: the border on the left edge')
eq(border.minimum ~= border.maximum, true, 'floating: its limits differ (the base hides it when equal)')
border.x = minimap.x
border.pressed = true
eq(border:onMouseMove({ x = border.x + 2 - 60, y = 100 }), true, 'a drag of the border is taken')
border.pressed = false
eq(minimap.width, C.FLOAT_DEFAULT.width + 60, 'dragged 60 px left: 60 px wider')
eq(minimap.height, math.floor(C.FLOAT_DEFAULT.height * (C.FLOAT_DEFAULT.width + 60) / C.FLOAT_DEFAULT.width + 0.5),
  'the height in proportion')
eq(minimap.x, 1102 - minimap.width - 6, 'still at the map\'s right edge')
eq(settings[C.NODE].floatSize.width, minimap.width, 'the dragged size is saved')
eq(border:onMouseMove({ x = 0, y = 0 }), false, 'not pressed: the base move')
runEvents()
eq(minimap.width, C.FLOAT_DEFAULT.width + 60, 'the tick keeps the dragged size')
-- the map panel reaches above the screen (1490 x 714): the minimap's title row stays on the screen, under the menu bar
-- where the bar reaches its corner
do
  local screen = widget('UIWidget', 'screenRoot')
  screen.x, screen.y, screen.width, screen.height = 0, 0, 1280, 720
  local bar = widget('UIWidget', 'chaosMenuBar', screen)
  bar.x, bar.y, bar.width, bar.height, bar.visible = 300, 4, 400, 36, true
  g_ui.getRootWidget = function() return screen end
  mapPanel.y, mapPanel.height = -63, 846
  runEvents()
  eq(minimap.y, 6, 'map above the screen: the title row on the screen')
  eq(minimap.y + minimap.height <= 720, true, 'and its bottom too')
  bar.width = 820
  runEvents()
  eq(minimap.y, 4 + 36 + 6, 'the menu bar reaches the corner: under it')
  g_ui.getRootWidget = nil
  mapPanel.y, mapPanel.height = 0, 720
end
-- the screen shrinks and grows again (the review of #746): dragged to 392 px at 1490 x 714, the minimap fits 800 x 600 at
-- 356 x 328 and is 392 px again back at 1490 x 714. place() kept only the size the small screen allowed, so the dragged
-- size was lost until the next drag
mapPanel.width, mapPanel.height = 1490, 714
runEvents()
border.x = minimap.x
border.pressed = true
border:onMouseMove({ x = border.x + 2 - (392 - minimap.width), y = 100 })
border.pressed = false
local dragged = { width = minimap.width, height = minimap.height }
eq(dragged.width, 392, 'dragged to 392 px at 1490 x 714')
eq(dragged.height, 333, 'the height in proportion: 392 x 333, taller than 800 x 600 allows')
mapPanel.width, mapPanel.height = 792, 597 -- the map of the 800 x 600 screen
runEvents()
eq(minimap.width, 356, '800 x 600: as wide as the screen allows')
eq(minimap.height, 328, '800 x 600: as tall as the screen allows')
eq(settings[C.NODE].floatSize.width, 392, 'the small screen leaves the saved size alone')
mapPanel.width, mapPanel.height = 1490, 714
runEvents()
eq(minimap.width, dragged.width, 'back at 1490 x 714: the dragged width again')
eq(minimap.height, dragged.height, 'back at 1490 x 714: the dragged height again')
eq(minimap.x, 1490 - dragged.width - 6, 'at the map\'s right edge')
mapPanel.width, mapPanel.height = 792, 597
runEvents()
mapPanel.width, mapPanel.height = 1490, 714
runEvents()
eq(minimap.width, dragged.width, 'a second round trip keeps it too')
mapPanel.width, mapPanel.height = 1102, 720
minimap:setSize({ width = C.FLOAT_DEFAULT.width, height = C.FLOAT_DEFAULT.height })
runEvents()
eq(minimap.y, 6, 'back at the top')
local stand = panel1.kids[1]
eq(stand.id, 'chaosMinimapStandIn', 'the stand-in at its place in the column')
eq(stand.getType(), 'miniMap', 'the stand-in saves as the minimap')
-- the map overlay opens: the floating minimap hides; it closes: it shows again
M.onMapOverlay(true)
eq(minimap.visible, false, 'map overlay open: the floating minimap hides')
M.onMapOverlay(false)
eq(minimap.visible, true, 'map overlay closed: it shows again')

-- a panel the base adds while hidden hides too (a view refresh)
modules.game_interface.addRightPanel()
runEvents()
eq(rp.kids[1].visible, false, 'a new panel hides while hidden')

dockOpen = true
runEvents()
eq(M.isHidden(), true, 'a requested window does not restore the columns')
eq(minimap.visible, false, 'dock covers minimap')
dockOpen = false
local talk = widget('UIWindow', 'npcTalkWindow', root)
local shop = widget('UIWindow', 'tradeWindow', root)
local mapShown = true
local minimapVisibleDuringHide = nil
modules.game_mapoverlay = {isShown = function() return mapShown end, setShown = function(on)
  mapShown = on
  M.onMapOverlay(on)
  if not on then minimapVisibleDuringHide = minimap.visible end
end}
M.refreshWindowCover()
eq(mapShown, false, 'talk hides Tab')
eq(minimapVisibleDuringHide, false, 'minimap does not flash visible when window covers Tab')
talk:hide()
M.refreshWindowCover()
eq(minimap.visible, false, 'trade still up')
shop:hide()
M.refreshWindowCover()
eq(mapShown, true, 'Tab restored on last close')
eq(minimap.visible, false, 'Tab still owns the minimap')
modules.game_mapoverlay.setShown(false)
modules.game_mapoverlay = nil
eq(minimap.visible, true, 'closing Tab restores the minimap')
local desktop = widget('UIWidget', 'root')
g_ui.getRootWidget = function() return desktop end
local notice = widget('UIWidget', 'notificationPanel', desktop)
M.refreshWindowCover()
eq(minimap.visible, true, 'a notification leaves the map in place')
local sheet = widget('UIWindow', 'cindersSheet', desktop)
minimap:hide()
M.refreshWindowCover()
sheet:hide()
M.refreshWindowCover()
eq(minimap.visible, false, 'a manually closed minimap stays closed')
minimap:show()
modules.game_minimap.toggleFullMap()
sheet:show()
M.refreshWindowCover()
eq(M.isFullMap(), false, 'sheet suspends full map')
eq(minimap.visible, false, 'no minimap behind sheet')
sheet:destroy()
M.refreshWindowCover()
eq(M.isFullMap(), true, 'destroying sheet restores full map')
modules.game_minimap.toggleFullMap()
g_ui.getRootWidget = nil
local other = widget('UIMiniWindow', 'battleWindow', rp.kids[1])
runEvents()
eq(minimap.parent, root, 'another window leaves the minimap on the root')
eq(M.minimapRect().width, C.FLOAT_DEFAULT.width, 'floating map available to container layout')
eq(panel1.visible, false, 'a legacy window cannot reopen a side panel')
-- the map overlay with the panel shown: the minimap in its column hides and shows
M.onMapOverlay(true)
eq(minimap.visible, false, 'map overlay open: the column minimap hides')
M.onMapOverlay(true)
eq(minimap.visible, false, 'opened twice: still hidden')
M.onMapOverlay(false)
eq(minimap.visible, true, 'map overlay closed: the column minimap shows')
-- a minimap the player closed stays closed
minimap.visible = false
M.onMapOverlay(true)
M.onMapOverlay(false)
eq(minimap.visible, false, 'a closed minimap is not opened by the overlay')
minimap.visible = true
other:destroy()
-- the full map (game_minimap toggleFullMap): wrapped, the minimap stays hidden while it is open
local mm = modules.game_minimap
eq(mm.toggleFullMap ~= baseToggleFullMap, true, 'toggleFullMap wrapped')
mm.toggleFullMap()
eq(M.isFullMap(), true, 'full map open: reported at once')
eq(minimap.visible, false, 'full map open: the minimap is hidden')
runEvents()
eq(minimap.visible, false, 'the tick leaves it hidden')
M.onMapOverlay(true)
M.onMapOverlay(false)
eq(minimap.visible, false, 'the map overlay opened and closed over the full map: still hidden')
mm.toggleFullMap()
eq(M.isFullMap(), false, 'full map closed')
eq(minimap.visible, true, 'the minimap shows again')
eq(minimap.parent, root, 'floating again')
eq(minimap.width, C.FLOAT_DEFAULT.width, 'floating after closing full map')
-- the base key holds the original function: the tick finds the full map; hidden meanwhile, it floats after the close
baseToggleFullMap()
runEvents()
eq(M.isFullMap(), true, 'the key: the tick finds the full map')
M.hide()
eq(minimap.visible, false, 'hidden during the full map: the minimap stays hidden')
eq(minimap.width, C.FLOAT_DEFAULT.width, 'not moved while the full map is open')
baseToggleFullMap()
runEvents()
eq(M.isFullMap(), false, 'the key closed it: the tick finds it')
eq(minimap.visible, true, 'the minimap shows')
eq(minimap.width, C.FLOAT_DEFAULT.width, 'floating at its own width')
eq(minimap.x, 1102 - C.FLOAT_DEFAULT.width - 6, 'over the map\'s corner')
M.show()
-- the overlay open, then the full map: the full map's close leaves it hidden until the overlay closes
M.onMapOverlay(true)
mm.toggleFullMap()
mm.toggleFullMap()
eq(minimap.visible, false, 'full map closed, the overlay still open: hidden')
M.onMapOverlay(false)
eq(minimap.visible, true, 'the overlay closed: it shows')

-- the passive tree covers the game (UI tour 2026-12-10): the floating minimap hides, the tick keeps
-- them hidden and raises nothing over the tree; the close shows them again where they belong
eq(minimap.parent, root, 'before the tree: it floats on the root')
M.setCover('game_passivetree', true)
eq(M.isCovered(), true, 'the tree open: covered')
eq(minimap.visible, false, 'the tree open: the minimap hides')
runEvents()
eq(minimap.visible, false, 'the tick leaves it hidden under the tree')
M.onMapOverlay(true)
M.onMapOverlay(false)
eq(minimap.visible, false, 'the map overlay opened and closed under the tree: still hidden')
mm.toggleFullMap()
mm.toggleFullMap()
runEvents()
eq(minimap.visible, false, 'the full map opened and closed under the tree: still hidden')
M.setCover('game_passivetree', false)
eq(M.isCovered(), false, 'the tree closed')
eq(minimap.visible, true, 'the tree closed: the minimap shows')
eq(minimap.parent, root, 'the tree closed: floating again')
-- a minimap the player closed stays closed after the tree
minimap.visible = false
M.setCover('game_passivetree', true)
M.setCover('game_passivetree', false)
eq(minimap.visible, false, 'a closed minimap is not opened by the tree')
minimap.visible = true
runEvents()
runEvents()
widget('UIMiniWindow', 'container4', panel1)
runEvents()
eq(M.isHidden(), true, 'opening a container keeps the column hidden')

-- logout while hidden: the columns show for the base save; the next login hides them again, Ana is not moved twice
M.hide()
gameHandlers.onGameEnd()
eq(panel1.visible, true, 'logout: the columns show again for the save')
eq(minimap.parent, panel1, 'logout: the minimap is back in its column for the save')
eq(border.anchors[1][1], 'right', 'in its column: the base border on the right edge again')
eq(border.onMouseMove, nil, 'and the base drag')
eq(border.minimum == 178 and border.maximum == 178, true, 'and its own limits')
eq(expandBtn.tooltip, 'Expand minimap', 'the base tooltip back')
local before = added
online = true
gameHandlers.onGameStart()
eq(panel1.visible, false, 'login: hidden again')
eq(minimap.parent, root, 'login: the minimap floats again')
runEvents()
eq(added, before, 'Ana is not moved twice')
M.show()

-- a phone character keeps one column
gameHandlers.onGameEnd()
phone, char = true, 'Pia'
for i = #rp.kids, 2, -1 do table.remove(rp.kids, i) end
-- the one column kept holds the minimap (the base login restore puts it there)
local phoneCol = rp.kids[1]
phoneCol.visible = true
minimap:setParent(nil)
phoneCol:insertChild(1, minimap)
before = added
gameHandlers.onGameStart()
runEvents()
eq(added, before, 'a phone keeps one column')
local mobileButton = root:getChildById('chaosRightPanelToggle')
eq(mobileButton.visible, true, 'phone still has its edge control')
mobileButton.onClick()
eq(M.isHidden(), true, 'phone hides columns')
eq(minimap.parent, root, 'phone hidden: the minimap floats')
eq(border.anchors[1][1], 'left', 'phone floating: the border on the left edge')
eq(rawget(border, 'onMouseMove') ~= nil, true, 'phone floating: the border grows the minimap')
mobileButton.onClick()
eq(M.isHidden(), false, 'phone restores columns')
-- the minimap stops floating (sync attaches it, not a logout): the resize border is the base one again
eq(minimap.parent, phoneCol, 'columns shown: the minimap back in its column')
eq(border.anchors[1][1], 'right', 'back in its column: the border on the right edge')
eq(rawget(border, 'onMouseMove'), nil, 'back in its column: no drag of ours on the instance (the class method runs)')
eq(border.minimum == 178 and border.maximum == 178, true, 'back in its column: its own limits')
eq(expandBtn.tooltip, 'Expand minimap', 'back in its column: the base tooltip')
eq(settings[C.NODE].migrated.Pia, true, 'Pia marked all the same')
M.terminate()
eq(modules.game_minimap.toggleFullMap, baseToggleFullMap, 'terminate: toggleFullMap unwrapped')

print(('rightpaneltoggle_test: %d checks, %d failed'):format(count, fails))
if fails > 0 then os.exit(1) end
