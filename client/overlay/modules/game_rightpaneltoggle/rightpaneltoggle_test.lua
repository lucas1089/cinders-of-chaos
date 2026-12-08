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

eq(C.newWindow({ 'minimapWindow' }, { 'minimapWindow' }), false, 'nothing new')
eq(C.newWindow({ 'minimapWindow' }, { 'minimapWindow', 'container3' }), true, 'a corpse opened')
eq(C.newWindow({ 'a', 'b' }, { 'b' }), false, 'one closed')
eq(C.newWindow(nil, nil), false, 'no lists')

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
function W:destroy() self.destroyed = true end
function W:isExplicitlyVisible() return self.visible end
function W:isVisible() return self.visible end
function W:setVisible(v) self.visible = v == true end
function W:show() self.visible = true end
function W:hide() self.visible = false end
function W:raise() end
function W:getWidth() return self.width end
function W:setTooltip(t) self.tooltip = t end
function W:setImageClip(c) self.clip = c end

local root = widget('UIWidget', 'gameRootPanel')
root.width = 1280
local rp = widget('UIWidget', 'gameRightPanels', root)
widget('UIWidget', 'gameLeftPanels', root).width = 0
local panel1 = widget('UIMiniWindowContainer', 'gameRightPanel', rp)
local minimap = widget('UIMiniWindow', 'minimapWindow', panel1)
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
    local w = widget('UIButton', 'chaosRightPanelToggle', parent)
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
    addRightPanel = function()
      added = added + 1
      local p = widget('UIMiniWindowContainer', 'rightPanel' .. (#rp.kids + 1), nil)
      p.parent = rp
      table.insert(rp.kids, 1, p)
      return p
    end,
  },
  game_chaosdock = { ChaosDock = Dock },
}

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

-- a panel the base adds while hidden hides too (a view refresh)
modules.game_interface.addRightPanel()
runEvents()
eq(rp.kids[1].visible, false, 'a new panel hides while hidden')

-- the button again: the columns and the dock come back
button.onClick()
eq(M.isHidden(), false, 'shown')
eq(panel1.visible, true, 'the column is back')
eq(dockOpen, true, 'the dock opens again')
eq(settings[C.NODE].hidden, false, 'saved shown')
eq(button.tooltip, 'Hide panel', 'shown: Hide panel')

-- hidden, then the dock opens by its key: the panel comes back (quietly)
dockOpen = false
M.hide()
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
local before = added
online = true
gameHandlers.onGameStart()
eq(panel1.visible, false, 'login: hidden again')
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

print(('rightpaneltoggle_test: %d checks, %d failed'):format(count, fails))
if fails > 0 then os.exit(1) end
