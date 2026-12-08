-- Container tidy (O889; client/MANIFEST.md "game_containertidy"). A Tidy button in the title of every container window
-- (left of the filter button) stacks the stackables, puts the empty bags into one bag and closes the open windows of
-- empty bags. Every step is one g_game.move, the same packet as a drag with the mouse: the server checks it like any
-- move of the player and nothing is ever deleted. Which bags are empty the server tells (extended opcode 162, peek /
-- bags; data/scripts/chaos/container_tidy.lua). Rules: tidylogic.lua (tidylogic_test.lua). Not run in a client.
local L = ContainerTidyLogic

local run = nil            -- {cid, steps, phase, event}
local reported = {}
local handlers = {}

local function warn(name, err)
  if not reported[name] then
    reported[name] = true
    g_logger.warning('[containertidy] ' .. name .. ': ' .. tostring(err))
  end
end

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then warn(name, res) return nil end
    return res
  end
end

local function mobile()
  return g_app.isMobile ~= nil and g_app.isMobile() == true
end

local function containerOf(cid)
  return g_game.getContainer(cid)
end

local function firstIndex(c)
  return c.getFirstIndex and c:getFirstIndex() or 0
end

local function itemsOf(c)
  local out = {}
  for slot = 0, c:getCapacity() - 1 do
    local it = c:getItem(slot)
    if it then
      out[#out + 1] = { slot = slot, id = it:getId(), count = it:getCount(), stackable = it:isStackable(), container = it:isContainer() }
    end
  end
  return out
end

local function stop()
  if run and run.event then removeEvent(run.event) end
  run = nil
end

local function send(msg)
  local protocol = g_game.getProtocolGame()
  if protocol and g_game.isOnline() then protocol:sendExtendedOpcode(L.OPCODE, json.encode(msg)) end
end

local function closeEmpty()
  local windows = {}
  for _, c in pairs(g_game.getContainers()) do
    windows[#windows + 1] = { id = c:getId(), count = c:getItemsCount(), hasParent = c:hasParent() }
  end
  for _, id in ipairs(L.toClose(windows)) do
    local c = containerOf(id)
    if c then g_game.close(c) end
  end
end

local function finish()
  stop()
  closeEmpty()
end

local function move(c, from, to, count)
  local it = c:getItem(from)
  if not it then return false end
  g_game.move(it, c:getSlotPosition(to), count or it:getCount())
  run.steps = run.steps + 1
  return true
end

local step
local function later(ms, fn)
  run.event = scheduleEvent(safe('step', fn), ms)
end

-- phase 1: stacks (all on the client); phase 2: one bag a peek
step = function()
  if not run then return end
  local c = containerOf(run.cid)
  if not c or not g_game.isOnline() or run.steps >= L.MAX_STEPS then return finish() end
  if run.phase == 'stack' then
    local m = L.stackStep(itemsOf(c))
    if m and move(c, m.from, m.to, m.count) then return later(L.MOVE_MS, step) end
    run.phase = 'bags'
  end
  run.event = nil
  run.waiting = true
  send(L.peek(run.cid))
  later(1500, function() if run and run.waiting then finish() end end) -- no answer: stop
end

local function onBags(protocol, opcode, msg)
  if type(msg) ~= 'table' or msg.action ~= 'bags' or not run or not run.waiting then return end
  local data = msg.data or {}
  if tonumber(data.cid) ~= run.cid then return end
  run.waiting = false
  if run.event then removeEvent(run.event) run.event = nil end
  local c = containerOf(run.cid)
  if not c then return finish() end
  local bags = L.parseBags(data, firstIndex(c))
  local m = L.bagStep(bags, function(slot)
    local it = c:getItem(slot)
    return it ~= nil and it:isContainer()
  end)
  if m and run.steps < L.MAX_STEPS and move(c, m.from, m.to, 1) then
    return later(L.PEEK_MS, step)
  end
  finish()
end

function tidy(cid)
  if run then return end
  local c = containerOf(cid)
  if not c then return end
  run = { cid = cid, steps = 0, phase = 'stack' }
  safe('step', step)()
end

local function addButton(container)
  local window = container and container.window
  if not window or window:isDestroyed() or window:getChildById('tidyButton') then return end
  local b = g_ui.createWidget('ContainerTidyButton', window)
  local phone = mobile()
  local size, glyph = L.buttonSize(phone), L.glyphSize(phone)
  b:resize(size, size)
  local inset = math.floor((size - glyph) / 2)
  b:setImageRect({ x = inset, y = inset, width = glyph, height = glyph })
  local anchor = window:getChildById('filterContainer') and 'filterContainer'
    or (window:getChildById('upButton') and window:getChildById('upButton'):isVisible() and 'upButton') or 'lockButton'
  -- on the window's top edge (the 20 px button covers the title band), left of the title buttons, 4 px apart
  b:addAnchor(AnchorTop, 'parent', AnchorTop)
  b:addAnchor(AnchorRight, anchor, AnchorLeft)
  b:setMarginRight(4)
  local top = L.contentsTop(phone)
  local contents = window:getChildById('contentsPanel')
  if top and contents then
    window.chaosTidyTop = window.chaosTidyTop or contents:getMarginTop()
    contents:setMarginTop(top)
  end
  local cid = container:getId()
  b.onClick = function() tidy(cid) end
end

local function onOpen(container)
  -- the window is made by game_containers in its own onOpen; ours runs after it
  addEvent(safe('open', function() addButton(container) end))
end

local function onGameEnd()
  stop()
end

function init()
  g_ui.importStyle('containertidy')
  handlers.container = { onOpen = onOpen }
  handlers.game = { onGameEnd = onGameEnd }
  connect(Container, handlers.container)
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(L.OPCODE, safe('bags', onBags))
  for _, c in pairs(g_game.getContainers()) do onOpen(c) end
end

function terminate()
  stop()
  disconnect(Container, handlers.container)
  disconnect(g_game, handlers.game)
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, L.OPCODE)
  for _, c in pairs(g_game.getContainers()) do
    local b = c.window and not c.window:isDestroyed() and c.window:getChildById('tidyButton')
    if b then b:destroy() end
    local contents = b and c.window.chaosTidyTop and c.window:getChildById('contentsPanel')
    if contents then
      contents:setMarginTop(c.window.chaosTidyTop)
      c.window.chaosTidyTop = nil
    end
  end
end
