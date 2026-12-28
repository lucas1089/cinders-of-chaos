-- Ember Carnival (O923): the HUD chip and the carnival window. Server: server/data/scripts/chaos/carnaval.lua, extended
-- opcode 134 (JSON {action, data}); texts are built by carnavallogic.lua from what the server sends.
--   server -> client  state {open, from, to, now, c, f, next, gift, near, h, m, shop}   hide {}   open {}
--   client -> server  state {}   buy {k}   fire {}
-- The chip shows while the carnival is open; a click on it, or "trade" to King Momo, opens the window.

local L = CarnavalLogic
local OPCODE = L.OPCODE

local window, chip
local stateData, stateAt
local wantOpen = false
local tickEvent

local function safe(name, fn)
  local reported = false
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported then
        reported = true
        g_logger.warning('[carnaval] ' .. name .. ': ' .. tostring(res))
      end
      return nil
    end
    return res
  end
end

local function send(msg)
  local protocol = g_game.getProtocolGame()
  if protocol and msg then
    protocol:sendExtendedOpcode(OPCODE, json.encode(msg))
  end
end

local function now()
  return L.serverNow(stateData, os.time() - (stateAt or os.time()))
end

-- ---------------------------------------------------------------- chip
local function drawChip()
  if not chip then return end
  local text = L.chip(stateData, now())
  if text == '' then chip:hide() return end
  chip:setText(text)
  chip:show()
  -- under the menu bar and a run's HUD: the map panel starts above the window
  if ChaosHudMove then ChaosHudMove.under(chip, { 'chaosMenuBar', 'slaughterHud', 'ashRiteHud' }) end
end

-- ---------------------------------------------------------------- window
function closeWindow()
  wantOpen = false
  if window then window:hide() end
end

function buy(key)
  send(L.buyMessage(key))
end

function fire()
  send(L.fireMessage())
end

local function drawWindow()
  if not window or not stateData then return end
  window:getChildById('when'):setText(L.windowLine(stateData))
  window:getChildById('confete'):setText(L.confeteLine(stateData))
  window:getChildById('parade'):setText(L.paradeLine(stateData, now()))
  window:getChildById('gift'):setText(L.giftLine(stateData))
  local fw = window:getChildById('fireButton')
  fw:setText(L.fireworksLine(stateData))
  fw:setEnabled(stateData.open and (L.finite(stateData.f) or 0) > 0 or false)
end

local function drawOffers()
  if not window or not stateData then return end
  local list = window:recursiveGetChildById('offers')
  list:destroyChildren()
  for _, it in ipairs(L.items(stateData)) do
    local card = g_ui.createWidget('CarnavalOffer', list)
    local slot = card:getChildById('item')
    local id = L.icon(it)
    if id > 0 then
      slot:setItemId(id)
      local c = L.finite(it.c) or 0
      if c > 1 then slot:setItemCount(math.floor(c)) end
    end
    local name = L.offerName(it)
    local count = L.offerCount(it)
    card:getChildById('name'):setText(count ~= '' and (name .. ' ' .. count) or name)
    card:getChildById('price'):setText(L.price(it))
    local button = card:getChildById('buy')
    local state = L.cardState(it, stateData)
    if state == 'owned' then
      button:setText(tr('Owned'))
      button:setEnabled(false)
      card:setOpacity(0.55)
    elseif state == 'confete' then
      button:setEnabled(false)
      button:setTooltip(tr('Not enough confete'))
    elseif state == 'far' then
      button:setEnabled(false)
      button:setTooltip(tr('Stand beside King Momo to trade'))
    elseif state == 'shut' then
      button:setEnabled(false)
    else
      button.onClick = function() buy(it.k) end
    end
  end
end

local function showWindow()
  drawWindow()
  drawOffers()
  window:show()
  window:raise()
  window:focus()
end

function toggle()
  if not window then return end
  if window:isVisible() then closeWindow() return end
  wantOpen = true
  send(L.stateMessage())
end

local tick
tick = function()
  tickEvent = nil
  drawChip()
  if window and window:isVisible() then drawWindow() end
  tickEvent = scheduleEvent(tick, 1000)
end
tick = safe('tick', tick)

-- ---------------------------------------------------------------- opcode
local function onExtendedOpcode(protocol, opcode, buffer)
  if not window then return end
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'state' then
    stateData = data
    stateAt = os.time()
    drawChip()
    if wantOpen or window:isVisible() then showWindow() end
    wantOpen = false
  elseif msg.action == 'hide' then
    stateData = nil
    if chip then chip:hide() end
    closeWindow()
  elseif msg.action == 'open' then
    wantOpen = true
    send(L.stateMessage())
  end
end

local function onGameEnd()
  stateData = nil
  closeWindow()
  if chip then chip:hide() end
end

function init()
  chip = g_ui.loadUI('carnavalhud', modules.game_interface.getMapPanel())
  chip:hide()
  window = g_ui.displayUI('carnaval')
  window:hide()
  ProtocolGame.registerExtendedOpcode(OPCODE, safe('opcode', onExtendedOpcode))
  connect(g_game, { onGameEnd = onGameEnd })
  tickEvent = scheduleEvent(tick, 1000)
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  for _, w in ipairs({ chip, window }) do
    if w then w:destroy() end
  end
  chip, window = nil, nil
end
