-- Exercise the actual controller, including collisions, focus, game exit and resize.
local dir = arg[0]:match('^(.*/)') or ''
local function noop() end
local function yes() return true end
local function no() return false end
local screen, height, chat, focused, edit, mobile = 1280, 720, false, true, false, false
local scheduled, launched, used = nil, nil, { C = true, M = true }
local windows, slots, inventory = {}, {}, {}
KeyboardNoModifier, KeyboardShiftModifier = 0, 4
KeyCodeDescs = {}
for _, k in ipairs({'C', 'I', 'V', 'P', 'K', 'J', 'U', 'L', 'M', 'G', 'B', 'O', 'Y', 'H', 'Escape', 'X'}) do KeyCodeDescs[k] = k end
AnchorLeft, AnchorRight, AnchorTop = 1, 2, 3
function tr(t) return t end
function connect(o, t) for k, fn in pairs(t) do o[k] = fn end end
function disconnect(o, t) for k, fn in pairs(t) do assert(o[k] == fn) o[k] = nil end end
function cycleEvent(fn) assert(not scheduled) scheduled = fn return fn end
function removeEvent(fn) assert(scheduled == fn) scheduled = nil end
local player = setmetatable({}, {__index=function() return function() return 42 end end})
g_game = { isOnline = yes, getLocalPlayer = function() return player end }
g_app = { isMobile = function() return mobile end }
local front
local editor = {getClassName=function() return 'UITextEdit' end, isEnabled=yes}
local game = {getClassName=function() return 'UIWidget' end, getFocusedChild=function() if edit then return editor end end}
rootWidget = {getWidth=function() return screen end, getHeight=function() return height end,
  getFocusedChild=function() if focused then return front or game end end}
local widgets = {}
local W = {}
function W:setId(id) widgets[id] = self end
function W:setVisible(v) self.visible = v end
function W:setItemId(v) self.itemId = v end
function W:setBorderColor(v) self.border = v end
function W:setHeight(h) self.height = h end
function W:getHeight() return self.height end
function W:setText(text) self.text = text end
function W:addAnchor(edge) if edge ~= AnchorTop then self.edge = edge end end
function W:destroy() self.dead = true end
g_ui = {createWidget=function(style, parent)
  local w = setmetatable({}, {__index=function(_, k) return W[k] or (k ~= 'dead' and noop or nil) end})
  if style == 'ChaosKitWindow' then windows[#windows+1] = w end
  if style == 'ChaosKitButton' then inventory[#inventory+1] = w end
  return w
end}
KeyBinds = {hotkeyIsUsed=function(_, key) return used[key] end}
dofile(dir .. '../game_bagpanel/bagpanel_core.lua')
local c = {getId=function() return 0 end, getCapacity=function() return 62 end, getItemsCount=function() return 22 end, getName=function() return 'Bag' end}
modules = {
  game_interface={getRootPanel=function() return game end},
  game_console={isChatEnabled=function() return chat end},
  game_chaosdock={closeDock=noop},
  client_chaos_topbar={ChaosTopBar={runRaw=function(t) launched=t end}},
  client_chaos_charselect={CharSelectCore={iconPath=function() return 'portrait' end,classText=function() return 'Monk' end}},
  game_bagpanel={desktopTabs=function() return {} end,goldText=function() return "Gold" end,BagPanelCore=BagPanelCore,currentBag=function() return c end,
    updateGearSlot=noop,updateBagSlot=function(_, _, i) slots[#slots+1]=i end}
}
dofile(dir .. 'panels.lua')
init()
local function press(k, mod) return rootWidget:onKeyDown(k, mod or 0) end
assert(not press('Escape') and not press('C') and not press('M'))
assert(not press('I', 2))
chat=true assert(not press('I')) chat=false
edit=true assert(not press('I')) edit=false
focused=false assert(not press('I')) focused=true
mobile=true assert(not press('I')) mobile=false
local vendor = {getWindow=function() return {isDestroyed=no, isVisible=yes} end}
modules.game_npctradewindow = vendor
assert(not press('I') and route('Inventory') and not isOpen('I'))
modules.game_npctradewindow = nil
modules.game_npctalk = vendor
assert(not press('P') and route('Character Info') and not isOpen('C'))
modules.game_npctalk = nil
assert(#windows == 0)
assert(press('C', 4) and windows[1].edge == AnchorLeft and windows[1].text:find('Shift+C',1,true))
assert(press('I') and windows[2].edge == AnchorRight and not windows[1].dead)
assert(#slots==40 and slots[1]==0 and slots[40]==39)
for _, b in ipairs(inventory) do if b.text == '>' then b.onClick() end end
assert(#slots==62 and slots[41]==40 and slots[62]==61)
-- a loot sends the same bag again as a new object: the page turned to stays (O1213)
local again = {}
for k, v in pairs(c) do again[k] = v end
c, slots = again, {}
scheduled()
assert(slots[1] == 40, 'page 2 stays after a loot')
slots = {}
local b = modules.game_bagpanel
local selected, tabs = 'main', {}
b.desktopTabs = function() return tabs end
b.selectPage = function(k) selected = k end
b.currentBag = function()
  if selected == 'loot' then return c, selected, BagPanelCore.lootView(1, 42, 50) end
  return c, selected
end
MouseLeftButton = 1
assert(not widgets.inventoryTab_loot.visible)
widgets.inventoryPurse.onClick()
assert(selected == 'purse')
for i, kind in ipairs({'orbs','keys','gems','runes','loot'}) do
  local w = widgets['inventoryTab_' .. kind]
  tabs[kind] = {key='pbag' .. i, id=900+i}
  scheduled()
  assert(w.visible and w.itemId == 900+i)
  assert(w.onMouseRelease(w, nil, MouseLeftButton) and selected == 'pbag' .. i)
  assert(windows[2].dead == nil and isOpen('I'))
end
-- O1196: a drop on a pouch icon goes to that pouch, Organize asks the server
do
  local dropKey, dropped, asked
  b.dropOnPage = function(k, w) dropKey, dropped = k, w return true end
  modules.game_pouches = {organize=function() asked = true end}
  assert(widgets.inventoryTab_orbs:onDrop('orb', nil) == true and dropKey == 'pbag1' and dropped == 'orb')
  widgets.inventoryOrganize.onClick()
  assert(asked)
end
tabs.gems.key = 'pbag8'
widgets.inventoryTab_gems:onMouseRelease(nil, MouseLeftButton)
assert(selected == 'pbag8')
tabs.gems = nil
selected = 'loot'
slots = {}
scheduled()
assert(not widgets.inventoryTab_gems.visible and widgets.inventoryTab_loot.border == '#ec8233')
assert(#slots == 20 and slots[1] == 20 and slots[20] == 39)
selected = 'main'
assert(press('I') and windows[2].dead and not windows[1].dead)
assert(press('Escape') and windows[1].dead and not scheduled)
used.C=nil
assert(press('C') and press('I'))
height=620 scheduled()
assert(windows[3].dead and windows[4].dead and windows[5].height==540 and windows[6].height==540)
assert(press('P') and launched=='Passive Tree' and not scheduled)
height=540 assert(press('I') and isOpen('I') and route('Inventory') and not isOpen('I'))
height=720 assert(route('Character Info') and route('Inventory'))
g_game.onGameEnd()
assert(not scheduled and windows[8].dead and windows[9].dead)
-- Below 1080 px the shortcuts keep working and one panel replaces the other.
for _, size in ipairs({{1024, 768}, {800, 600}}) do
  screen, height = size[1], size[2]
  local n = #windows
  assert(not isDesktop())
  assert(press('C') and isOpen('C') and scheduled, 'C opens at ' .. screen)
  scheduled()
  assert(isOpen('C') and not windows[n+1].dead, 'tick keeps C at ' .. screen)
  assert(press('I') and isOpen('I') and not isOpen('C') and windows[n+1].dead, 'I replaces C at ' .. screen)
  scheduled()
  assert(isOpen('I') and not windows[n+2].dead, 'tick keeps I at ' .. screen)
  assert(press('C') and isOpen('C') and not isOpen('I'), 'C replaces I at ' .. screen)
  assert(press('Escape') and not isOpen('C') and not scheduled, 'Esc closes at ' .. screen)
  launched = nil
  assert(press('P') and launched == 'Passive Tree', 'P launches at ' .. screen)
end
screen, height = 1280, 720
assert(press('C') and press('I') and isOpen('C') and isOpen('I'))
assert(not route('Helper') and isOpen('C') and isOpen('I') and not windows[#windows].dead, 'the Helper keeps both panels')
screen = 1024 scheduled()
assert(isOpen('I') and not isOpen('C'), 'shrinking keeps the latest panel')
assert(press('Escape') and not scheduled)
screen = 1280
-- unified desktop dock: I delegates to ChaosDock('equip'), attaches 50-slot cindersInventory, works beside C, Esc closes both
do
  function W:setWidth(v) self.width = v end
  function W:getWidth() return self.width end
  function W:isVisible() return self.visible ~= false end
  local dockOpen, dockTab = false, nil
  local dockScroller = setmetatable({ width = 376, height = 560, visible = true }, { __index = W })
  modules.game_chaosdock = {
    ChaosDock = {
      isEnabled = yes,
      isOpen = function() return dockOpen end,
      currentTab = function() return dockTab end,
      handles = function(t) return t == 'Main Quest' or t == 'Spellbook' end,
      openTab = function(tab)
        dockOpen, dockTab = true, tab
        if tab == 'equip' then attachInventory(dockScroller, inventoryHeight(560)) end
      end,
      close = function() dockOpen, dockTab = false, nil detachInventory() end,
    },
  }
  slots = {}
  assert(press('I') and dockOpen and dockTab == 'equip' and isOpen('I'))
  assert(#slots == 50 and slots[1] == 0 and slots[50] == 49, '50 starter slots fit on page 1 in unified dock')
  assert(press('C') and isOpen('C') and isOpen('I'), 'C and unified dock open together')
  assert(not route('Main Quest') and dockOpen and isOpen('C'), 'dock route keeps dock and C intact')
  -- Discord bug 2: a hub entry with no dock tab (the Helper) leaves the inventory, the dock and the sheet open
  assert(not route('Helper') and dockOpen and dockTab == 'equip' and isOpen('I') and isOpen('C'),
    'opening the Helper keeps the inventory open')
  assert(press('Escape') and not dockOpen and not isOpen('I') and not isOpen('C'), 'Esc closes both C and unified dock')
  screen = 1024
  assert(press('I') and dockOpen and dockTab == 'equip')
  assert(press('C') and isOpen('C') and not dockOpen, 'C replaces the dock below 1080 px')
  assert(press('I') and dockOpen and not isOpen('C'), 'dock replaces C below 1080 px')
  assert(press('Escape') and not dockOpen and not isOpen('I'))
  screen = 1280
end
-- audit regression: closeAll() detaches inventory; pressing I with modules.game_chaosdock == nil does not error
do
  local savedDock = modules.game_chaosdock
  modules.game_chaosdock = nil
  local okPress = pcall(press, 'I')
  assert(okPress, 'pressing I without game_chaosdock does not error')
  closeAll()
  modules.game_chaosdock = savedDock
end
-- the windows of the side are told, and one that opens on the left takes the sheet's place
do
  local opened = {}
  modules.client_chaos_screenfit = { sideOpened = function(side) opened[#opened + 1] = side end }
  modules.game_chaosdock = nil
  assert(press('C') and opened[1] == 'left' and press('I') and opened[2] == 'right')
  releaseSheet()
  assert(not isOpen('C') and isOpen('I'), 'only the sheet makes room')
  modules.client_chaos_screenfit = nil
end
terminate()
assert(not rootWidget.onKeyDown)
-- The letters of the main windows (owner 2026-12-23): V is the inventory too, a left window stands beside it, and a letter
-- pressed in one window opens the next one.
do
  screen, height, used, chat, edit = 1280, 720, {}, false, false
  local function window(id)
    return {getClassName=function() return 'UIWindow' end, getId=function() return id end,
      getFocusedChild=function(self) return self.child end, focusChild=function(self, c) self.child = c end}
  end
  closeAll()
  modules.game_chaosdock = {closeDock=noop}
  init()
  assert(press('V') and isOpen('I') and press('V') and not isOpen('I'), 'V opens and closes the inventory')
  assert(not press('X'), 'a letter with no window is left alone')
  for k, entry in pairs({K='Spellbook', J='Main Quest', U='Main Quest', L='Quest Log', B='Store', G='Rift Atlas', O='Options', Y='Salvage', H='Helper'}) do
    launched = nil
    assert(press(k) and launched == entry, k .. ' opens ' .. entry)
  end
  assert(press('I') and press('K') and isOpen('I'), 'the Spellbook stands beside the inventory')
  assert(press('Y') and launched == 'Salvage' and isOpen('I'), 'Salvage stands beside the inventory (O1219)')
  assert(press('H') and launched == 'Helper' and isOpen('I'), 'the Helper stands beside the inventory (O1219)')
  assert(press('L') and not isOpen('I'), 'the Quest Log opens alone')
  -- the map stays hidden under a panel, so the panels close first; hiding it leaves them
  local map = false
  modules.game_mapoverlay = {isShown=function() return map end}
  assert(press('I') and press('M') and launched == 'Map Overlay' and not isOpen('I'))
  map = true
  assert(press('I') and press('M') and isOpen('I'))
  closeAll()
  -- focus: the search box the window focuses is released, so the letter is not typed in it and closes the window again
  front = window('spellbookWindow')
  front.child = editor
  assert(not press('K'), 'a letter typed in the search box stays there')
  front.child = nil
  local run = modules.client_chaos_topbar.ChaosTopBar.runRaw
  modules.client_chaos_topbar.ChaosTopBar.runRaw = function(t) launched = t front.child = editor end
  assert(press('K') and front.child == nil, 'the search box does not keep the focus')
  modules.client_chaos_topbar.ChaosTopBar.runRaw = run
  assert(press('J') and launched == 'Main Quest', 'from one window to the next')
  front = window('craftingWindow')
  launched = nil
  assert(press('Y') and launched == 'Salvage', 'Y reaches Salvage again from its own window, which closes it')
  front = window('helperWindow')
  assert(press('H') and launched == 'Helper', 'H reaches the Helper again from its own window')
  front.child = editor
  assert(not press('H'), 'a text field of the Helper keeps the letter')
  front = window('settingsWindow')
  assert(not press('J') and press('O'), 'the settings window answers its own letter only')
  front = window('someDialog')
  assert(not press('J'), 'a dialog keeps the keys')
  front = nil
  -- the letter on the card of the menu
  assert(keyOf('Inventory') == 'I' and keyOf('Main Quest') == 'J' and keyOf('Spellbook') == 'K' and keyOf('Salvage') == 'Y' and keyOf('Helper') == 'H' and keyOf('Guild') == nil)
  used = {K=true}
  assert(keyOf('Spellbook') == 'Shift+K' and not press('K') and press('K', 4), 'a key of the player wins')
  used = {H=true}
  assert(keyOf('Helper') == 'Shift+H' and not press('H') and press('H', 4), 'H given to a spell keeps that use')
  used = {Y=true}
  assert(keyOf('Salvage') == 'Shift+Y' and not press('Y') and press('Y', 4), 'Y given to a spell keeps that use')
  chat = true assert(keyOf('Inventory') == nil) chat = false
  mobile = true assert(keyOf('Inventory') == nil and not press('V')) mobile = false
  terminate()
end
print('Cinders desktop panels OK')
