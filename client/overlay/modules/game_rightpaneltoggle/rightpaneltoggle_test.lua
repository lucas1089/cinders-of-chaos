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
function W:breakAnchors() self.anchored = false end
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
M.init()
eq(gameHandlers ~= nil, true, 'game events connected')
online = true
gameHandlers.onGameStart()
local button = root:getChildById('chaosRightPanelToggle')
eq(button ~= nil, true, 'the button is made on the game root')
eq(button.style, 'RightPanelToggle', 'from its own style')
eq(button.visible, true, 'shown in the game')
eq(button.tooltip, 'Hide panel', 'panel shown: Hide panel')

runEvents() -- tick and the two column move
eq(added, 1, 'one column added for Ana')
eq(#rp.kids, 2, 'two right columns')
eq(settings[C.NODE].migrated.Ana, true, 'Ana marked')

-- hide: every column hides, the dock closes through its own toggle
dockOpen = true
eq(M.hide(), true, 'hidden')
eq(M.isHidden(), true, 'isHidden')
eq(rp.kids[1].visible or rp.kids[2].visible, false, 'both columns hidden')
eq(dockOpen, false, 'the dock closed')
eq(settings[C.NODE].hidden, true, 'saved hidden')
eq(settings[C.NODE].dock, true, 'saved: the dock was open')
eq(button.tooltip, 'Show panel', 'hidden: Show panel')
eq(button:getChildById('glyph').clip, '0 0 16 16', 'hidden: left chevron')
eq(M.hide(), false, 'hidden twice: nothing')
-- the minimap floats over the map's top right corner, a stand-in keeps its place in the column
eq(minimap.parent, root, 'hidden: the minimap is on the game root')
eq(minimap.visible, true, 'hidden: the minimap stays visible')
eq(minimap.width, 178, 'its own width')
eq(minimap.height, 160, 'its own height')
eq(minimap.x, 1102 - 178 - 6, 'over the map\'s top right corner')
eq(minimap.y, 6, 'at the top')
eq(expandBtn.visible, false, 'its expand button hides while it floats')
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

-- the button again: the columns and the dock come back
button.onClick()
eq(M.isHidden(), false, 'shown')
eq(panel1.visible, true, 'the column is back')
eq(dockOpen, true, 'the dock opens again')
-- shown with three columns, the others empty: the minimap spans them all at its own height
eq(minimap.parent, root, 'shown, columns empty: the minimap spans them on the root')
eq(minimap.x, rp.kids[1].x, 'from the left edge of the leftmost column')
eq(minimap.width, 1280 - rp.kids[1].x, 'to the right edge of the rightmost')
eq(minimap.height, 160, 'its own height: the view widens')
eq(panel1.kids[1].id, 'chaosMinimapStandIn', 'the stand-in keeps its place')
eq(expandBtn.visible, false, 'no expand button while it spans')
eq(M.minimapRect().width, 1280 - rp.kids[1].x, 'minimapRect for the dock')
M.refreshWindowCover()
eq(minimap.visible, false, 'dock covers minimap')
dockOpen = false
local talk = widget('UIWindow', 'npcTalkWindow', root)
local shop = widget('UIWindow', 'tradeWindow', root)
local mapShown = true
modules.game_mapoverlay = {isShown = function() return mapShown end, setShown = function(on)
  mapShown = on
  M.onMapOverlay(on)
end}
M.refreshWindowCover()
eq(mapShown, false, 'talk hides Tab')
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
-- a window opens in another column: back in its column at its own size
local other = widget('UIMiniWindow', 'battleWindow', rp.kids[1])
runEvents()
eq(minimap.parent, panel1, 'another column holds a window: the minimap is back in its column')
eq(panel1.kids[1], minimap, 'at its place')
eq(minimap.width, 178, 'its own width again')
eq(panel1:getChildById('chaosMinimapStandIn'), nil, 'the stand-in is gone')
eq(expandBtn.visible, true, 'its expand button is back')
eq(M.minimapRect(), nil, 'no minimapRect in its column')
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
-- game_minimap's own window is found too (a minimap in a left panel)
local leftMini = widget('UIMiniWindow', 'minimapWindow', nil)
modules.game_minimap.minimapWindow = leftMini
M.onMapOverlay(true)
eq(leftMini.visible, false, 'game_minimap\'s window hides')
M.onMapOverlay(false)
eq(leftMini.visible, true, 'and shows again')
modules.game_minimap.minimapWindow = minimap
-- the window closes: it spans again; then down to one column: back in it
other.visible = false
runEvents()
eq(minimap.parent, root, 'the other column empty again: it spans')
for i = 1, #rp.kids - 1 do rp.kids[i].visible = false end
runEvents()
eq(minimap.parent, panel1, 'one column: back in it')
eq(minimap.width, 178, 'narrow again')
for i = 1, #rp.kids - 1 do rp.kids[i].visible = true end
other:destroy()
runEvents()
eq(minimap.parent, root, 'two columns again: it spans')

-- the full map (game_minimap toggleFullMap): wrapped, the minimap stays hidden while it is open
local mm = modules.game_minimap
eq(mm.toggleFullMap ~= baseToggleFullMap, true, 'toggleFullMap wrapped')
mm.toggleFullMap()
eq(M.isFullMap(), true, 'full map open: reported at once')
eq(minimap.visible, false, 'full map open: the minimap is hidden')
eq(button.visible, false, 'full map open: no edge button')
runEvents()
eq(minimap.visible, false, 'the tick leaves it hidden')
M.onMapOverlay(true)
M.onMapOverlay(false)
eq(minimap.visible, false, 'the map overlay opened and closed over the full map: still hidden')
mm.toggleFullMap()
eq(M.isFullMap(), false, 'full map closed')
eq(minimap.visible, true, 'the minimap shows again')
eq(button.visible, true, 'full map closed: the edge button again')
eq(minimap.parent, root, 'spanning again')
eq(minimap.width, 1280 - rp.kids[1].x, 'at the span width')
-- the base key holds the original function: the tick finds the full map; hidden meanwhile, it floats after the close
baseToggleFullMap()
runEvents()
eq(M.isFullMap(), true, 'the key: the tick finds the full map')
eq(button.visible, false, 'the key: no edge button')
M.hide()
eq(minimap.visible, false, 'hidden during the full map: the minimap stays hidden')
eq(minimap.width, 1280 - rp.kids[1].x, 'not moved while the full map is open')
baseToggleFullMap()
runEvents()
eq(M.isFullMap(), false, 'the key closed it: the tick finds it')
eq(minimap.visible, true, 'the minimap shows')
eq(minimap.width, 178, 'floating at its own width')
eq(minimap.x, 1102 - 178 - 6, 'over the map\'s corner')
M.show()
-- the overlay open, then the full map: the full map's close leaves it hidden until the overlay closes
M.onMapOverlay(true)
mm.toggleFullMap()
mm.toggleFullMap()
eq(minimap.visible, false, 'full map closed, the overlay still open: hidden')
M.onMapOverlay(false)
eq(minimap.visible, true, 'the overlay closed: it shows')

-- the passive tree covers the game (UI tour 2026-12-10): the spanning minimap and the edge button hide, the tick keeps
-- them hidden and raises nothing over the tree; the close shows them again where they belong
eq(minimap.parent, root, 'before the tree: it spans on the root')
M.setCover('game_passivetree', true)
eq(M.isCovered(), true, 'the tree open: covered')
eq(minimap.visible, false, 'the tree open: the minimap hides')
eq(button.visible, false, 'the tree open: no edge button')
runEvents()
eq(minimap.visible, false, 'the tick leaves it hidden under the tree')
eq(button.visible, false, 'the tick leaves the button hidden under the tree')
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
eq(button.visible, true, 'the tree closed: the edge button again')
eq(minimap.parent, root, 'the tree closed: spanning again')
-- a minimap the player closed stays closed after the tree
minimap.visible = false
M.setCover('game_passivetree', true)
M.setCover('game_passivetree', false)
eq(minimap.visible, false, 'a closed minimap is not opened by the tree')
minimap.visible = true
runEvents()
runEvents()
eq(settings[C.NODE].hidden, false, 'saved shown')
eq(button.tooltip, 'Hide panel', 'shown: Hide panel')

-- hidden, then the dock opens by its key: the panel comes back (quietly)
dockOpen = false
M.hide()
eq(minimap.width, 178, 'hidden from the span: it floats at its own width')
eq(minimap.x, 1102 - 178 - 6, 'over the map\'s corner')
eq(M.minimapRect(), nil, 'floating: no minimapRect for the dock')
dockOpen = true
runEvents()
eq(M.isHidden(), false, 'the dock opened: the panel shows')

-- hidden, then a corpse window opens in a column: the panel comes back
dockOpen = false
M.hide()
widget('UIMiniWindow', 'container4', panel1)
runEvents()
eq(M.isHidden(), false, 'a window opened in the hidden panel: it shows')

-- cinema mode hides the button
cinema = true
runEvents()
eq(button.visible, false, 'cinema: no button')
cinema = false
runEvents()
eq(button.visible, true, 'cinema over: the button again')

-- logout while hidden: the columns show for the base save; the next login hides them again, Ana is not moved twice
M.hide()
gameHandlers.onGameEnd()
eq(panel1.visible, true, 'logout: the columns show again for the save')
eq(minimap.parent, panel1, 'logout: the minimap is back in its column for the save')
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
before = added
gameHandlers.onGameStart()
runEvents()
eq(added, before, 'a phone keeps one column')
eq(settings[C.NODE].migrated.Pia, true, 'Pia marked all the same')
M.terminate()
eq(modules.game_minimap.toggleFullMap, baseToggleFullMap, 'terminate: toggleFullMap unwrapped')

print(('rightpaneltoggle_test: %d checks, %d failed'):format(count, fails))
if fails > 0 then os.exit(1) end
