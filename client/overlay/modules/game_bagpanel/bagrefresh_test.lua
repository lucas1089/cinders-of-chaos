-- luajit bagrefresh_test.lua && lua5.3 bagrefresh_test.lua (from the repository root or this folder): the real containers.lua
-- (game_chaoslayout) and bagpanel.lua on a fake engine. An auto loot, Organize or a sale ends in one full container packet a
-- window (server src-patch 0054), which the client gets as a new Container on the same id: onOpen(new, old), then the old
-- one's onClose. That is no open by the player: the Inventory stays closed and the bag keeps its name (O1213).
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local Sandbox = dofile(dir .. '../../../tools/sandbox_load.lua')
local n = 0
local function eq(a, b, what)
  n = n + 1
  if a ~= b then error(what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end
end

local BACKPACK, POUCH, PURSE = 2854, 1987, 26052
local open, handlers, clock, opened = {}, {}, 0, 0
g_clock = { millis = function() return clock end }
g_logger = { warning = function(t) error(t) end, info = function() end }
g_app = { isMobile = function() return false end }
Container, LocalPlayer = {}, {}
function connect(object, list) if object == Container then handlers[#handlers + 1] = list end end
function disconnect() end
function scheduleEvent() return {} end
function addEvent() return {} end
function cycleEvent() return {} end
function removeEvent() end
function tr(t) return t end
modules = { game_chaosdock = { ChaosDock = { bagOpened = function(restoring) if not restoring then opened = opened + 1 end end } } }

local function item(id, x, y, z)
  return { getId = function() return id end, isItem = function() return true end, isContainer = function() return true end,
    getPosition = function() return { x = x, y = y, z = z } end }
end
local worn = { [3] = item(BACKPACK, 65535, 3, 0), [11] = item(PURSE, 65535, 11, 0) }
g_game = {
  open = function() end, use = function() end, openParent = function() end, close = function() end,
  isOnline = function() return true end, getContainers = function() return open end,
  getContainer = function(id) return open[id] end,
  getLocalPlayer = function() return { getInventoryItem = function(_, slot) return worn[slot] end } end,
}

local function fire(signal, ...) for _, list in ipairs(handlers) do if list[signal] then list[signal](...) end end end
-- Game::processOpenContainer of the engine: the new object is in the list, then its onOpen, then the old one's onClose
local function packet(id, what, parent)
  local c = { getId = function() return id end, getContainerItem = function() return what end, getCapacity = function() return 20 end,
    hasParent = function() return parent == true end, getItem = function() end, getItems = function() return {} end }
  local old = open[id]
  open[id] = c
  fire('onOpen', c, old)
  if old then fire('onClose', old) end
  return c
end
local function closed(id)
  local old = open[id]
  open[id] = nil
  fire('onClose', old)
end

ChaosLayout = nil
dofile(dir .. '../game_chaoslayout/containers_logic.lua')
dofile(dir .. '../game_chaoslayout/containers.lua')
local K = ChaosLayout.Containers
K.init()
local bag = Sandbox.load(dir, 'game_bagpanel')
bag.init()

-- the player opens the backpack: the dock shows it
g_game.open(worn[3])
local c = packet(0, worn[3])
eq(K.keyOf(c), '3_2854', 'the backpack by its slot')
eq(opened, 1, 'a real open shows the Inventory')
eq(bag.currentBag(), c, 'and its page')

-- one loot after another, long after the open: the same bag again
for i = 1, 3 do
  clock = clock + 10000
  c = packet(0, worn[3])
  eq(K.keyOf(c), '3_2854', 'loot ' .. i .. ': the backpack keeps its name')
  eq(bag.currentBag(), c, 'loot ' .. i .. ': the Inventory still finds it (it said 0 / 0)')
  eq(opened, 1, 'loot ' .. i .. ': the Inventory does not open by itself')
end

-- a bag in it and the purse have no slot to be found by: their names stay too, and so does the page shown
g_game.open(worn[11])
packet(2, worn[11])
g_game.open(item(POUCH, 65535, 64, 4))
local pouch = packet(1, item(POUCH), true)
eq(K.keyOf(pouch), '3_2854/4_1987', 'a bag in the backpack')
eq(bag.currentBag(), pouch, 'the page of the bag opened')
opened, clock = 0, clock + 10000
pouch = packet(1, item(POUCH), true)
local purse = packet(2, worn[11])
c = packet(0, worn[3])
eq(K.keyOf(pouch), '3_2854/4_1987', 'the bag keeps its name')
eq(K.keyOf(purse), '11_26052', 'the purse too')
eq(opened, 0, 'none of them opens the Inventory')
local _, page = bag.currentBag()
eq(page, 'bag4', 'the page stays')

-- another bag in the same window is an open, also with the same look
g_game.open(item(POUCH, 65535, 64, 7))
pouch = packet(1, item(POUCH), true)
eq(K.keyOf(pouch), '3_2854/7_1987', 'the bag opened into the id of another')
eq(opened, 1, 'the player opened it')
-- a container nobody asked for does not take the name of the one before it
packet(1, item(3000), true)
eq(K.keyOf(open[1]), nil, 'another item in the same id has no name')
-- a real close forgets the name; the next container on the id starts clean
closed(0)
eq(K.keyOf(c), nil, 'closed')
eq(K.keyOf(packet(0, item(BACKPACK), true)), nil, 'a backpack in a corpse on the same id is not ours')

print('bagrefresh_test: ' .. n .. ' checks passed')
