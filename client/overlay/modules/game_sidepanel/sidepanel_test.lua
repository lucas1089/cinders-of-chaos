-- The module on a fake engine: luajit client/overlay/modules/game_sidepanel/sidepanel_test.lua (or lua5.3)
local dir = arg[0]:match('^(.*/)') or ''
local n = 0
local function eq(a, b, what)
  n = n + 1
  if a ~= b then error(what .. ': ' .. tostring(a) .. ', not ' .. tostring(b), 2) end
end
AnchorLeft, AnchorRight, AnchorTop, AlignLeftCenter, AlignRightCenter, MouseWheelUp = 1, 2, 3, 4, 5, 1
function tr(t, ...) return select('#', ...) > 0 and t:format(...) or t end
local events, handlers = {}, {}
function scheduleEvent(fn) events[#events + 1] = fn return fn end
function removeEvent(fn) for i, e in ipairs(events) do if e == fn then table.remove(events, i) return end end end
function connect(_, t) for k, fn in pairs(t) do handlers[k] = fn end end
function disconnect() handlers = {} end
local function run() local list = events events = {} for _, fn in ipairs(list) do fn() end end

local W = {}
W.__index = W
local function widget(style, parent)
  local w = setmetatable({ style = style, parent = parent, kids = {}, visible = true, rect = { x = 0, y = 0, width = 10, height = 10 } }, W)
  if parent then parent.kids[#parent.kids + 1] = w end
  return w
end
for _, name in ipairs({ 'addAnchor', 'setMarginLeft', 'setTextAlign', 'setColor', 'setPhantom', 'setEnabled', 'setTooltip' }) do
  W[name] = function() end
end
function W:setWidth(v) self.rect.width = v end
function W:setHeight(v) self.rect.height = v end
function W:getWidth() return self.rect.width end
function W:getHeight() return self.rect.height end
function W:getRect() return self.rect end
function W:setMarginTop(v) self.top = v end
function W:setMarginRight(v) self.right = v end
function W:setText(t) self.text = t end
function W:setVisible(v) self.visible = v end
function W:show() self.visible = true end
function W:hide() self.visible = false end
function W:isVisible() return self.visible end
function W:isDestroyed() return self.dead == true end
function W:destroy() self.dead = true end
function W:destroyChildren() self.kids = {} end
function W:getChildren() return self.kids end
function W:getChildCount() return #self.kids end
function W:getChildIndex(w) for i, k in ipairs(self.kids) do if k == w then return i end end end
function W:moveChildToIndex(w, i) table.remove(self.kids, self:getChildIndex(w)) table.insert(self.kids, i, w) end
function W:getChildById(id) for _, k in ipairs(self.kids) do if k.id == id then return k end end end
function W:recursiveGetChildById() end

local root = widget('root')
root.rect = { x = 0, y = 0, width = 1280, height = 720 }
local game = widget('game')
game.rect = root.rect
local map = widget('map', game) map.id = 'gameMapPanel'
local hud = widget('hud', game)
local mini = widget('mini') mini.rect = { x = 1054, y = 6, width = 220, height = 200 }
g_ui = { createWidget = widget, importStyle = function() end, getRootWidget = function() return root end }
local mobile, online, option, open, trade, tree = false, true, nil, false, false, widget('tree')
tree.visible = false
g_app = { isMobile = function() return mobile end }
local player = setmetatable({}, { __index = function() return function() return 42 end end })
g_game = { isOnline = function() return online end, getLocalPlayer = function() return player end }
dofile(dir .. '../game_bagpanel/bagpanel_core.lua')
local bagSize, gear, slots, toggled, placed = 62, {}, {}, 0, 0
local c = { getId = function() return 0 end, getCapacity = function() return bagSize end, getItemsCount = function() return 22 end, getName = function() return 'Bag' end }
modules = {
  game_bagpanel = { BagPanelCore = BagPanelCore, currentBag = function() return c, 'main' end, goldText = function() return '1,234' end,
    updateGearSlot = function(_, _, id) gear[id] = true end, updateBagSlot = function(_, _, i) slots[i] = true end },
  game_cinderspanels = { isOpen = function() return open end, occupied = function() return trade end, toggle = function() toggled = toggled + 1 end },
  game_minimap = { minimapWindow = mini }, game_interface = { getRootPanel = function() return game end },
  client_settings = { getOption = function(k) assert(k == 'fixedPanel') return option end },
  game_passivetree = { getTreeWindow = function() return tree end }, game_goals = { placeTracker = function() placed = placed + 1 end },
}
dofile(dir .. 'sidepanel_core.lua')
dofile(dir .. 'sidepanel.lua')
init()
run()
local p = game.kids[2]
eq(p and p.style, 'FixedSidePanel', 'the panel stands right over the map') eq(game.kids[3], hud, 'under the rest of the game screen')
eq(p.top, 212, 'under the minimap') eq(p.right, 6, 'at the right edge')
eq(placed, 1, 'the quest tracker is told')
local count = 0
for _ in pairs(gear) do count = count + 1 end
eq(count, 10, 'every equipment slot is filled')
eq(slots[0], true, 'the bag is filled')
run()
eq(#game.kids, 3, 'a tick makes no second panel')
mini.visible = false
run()
eq(p.top, 212, 'a window hides the minimap: the panel keeps its place')
local function hiddenWhile(set, back, what)
  set() run()
  eq(p:isVisible(), false, what .. ': hidden') eq(rect(), nil, what .. ': no rect')
  back() run()
  eq(p:isVisible(), true, what .. ': back')
end
hiddenWhile(function() open = true end, function() open = false end, 'the inventory open')
hiddenWhile(function() trade = true end, function() trade = false end, 'a trade')
hiddenWhile(function() tree.visible = true end, function() tree.visible = false end, 'the passive tree')
hiddenWhile(function() root.rect.width = 1024 end, function() root.rect.width = 1280 end, 'a small screen')
hiddenWhile(function() option = false onOption('fixedPanel') end, function() option = true onOption('fixedPanel') end, 'the option')
slots = {}
p.onMouseWheel(p, nil, 2)
eq(slots[0], nil, 'the wheel turns the page') eq(next(slots) ~= nil, true, 'to the next cells')
-- a loot sends the same bag again as a new object (O1213)
local again = {}
for k, v in pairs(c) do again[k] = v end
c, slots = again, {}
run()
eq(next(slots) ~= nil, true, 'the bag sent again is drawn') eq(slots[0], nil, 'on the page turned to')
p.onMouseWheel(p, nil, MouseWheelUp)
eq(slots[0], true, 'and back')
for _, w in ipairs(p.kids) do if w.onClick and w.style ~= 'ChaosKitButton' then w.onClick() end end
eq(toggled, 1, 'the bag\'s name opens the inventory')
bagSize = 8
run()
local shown = 0
for _, w in ipairs(p.kids) do if w.style == 'FixedSideCell' and w.visible then shown = shown + 1 end end
eq(shown, 10 + 8, 'a small bag shows its own cells only')
handlers.onGameEnd()
eq(p.dead, true, 'the end of the game takes the panel away') eq(#events, 0, 'and its timer')
mobile = true
handlers.onGameStart() run()
eq(#game.kids, 3, 'a phone makes no panel')
terminate()

-- the styles stand on what exists when the module loads: an engine class or a style of client_chaos_theme. A base of another
-- module's window is only read when that window is built, and the import fails (seen in the real client: no panel at all)
local known, bases = { UIItem = true, UIWidget = true, UILabel = true, UIButton = true }, 0
for line in io.lines(dir .. '../client_chaos_theme/chaos_kit.otui') do
  local name = line:match('^(%w+) < %w+')
  if name then known[name] = true end
end
for line in io.lines(dir .. 'sidepanel.otui') do
  local name, base = line:match('^(%w+) < (%w+)')
  if name then
    bases = bases + 1
    eq(known[base], true, name .. ' stands on ' .. base)
    known[name] = true
  end
end
eq(bases, 2, 'the styles of the module')
print('sidepanel: ' .. n .. ' checks')
