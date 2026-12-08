-- Ember Easter (O924): Ovidia the Egg Keeper's window. Server: server/data/scripts/chaos/easter_event.lua, extended
-- opcode 143 (JSON {action, data}); texts are built by easterlogic.lua from what the server sends.
--   server -> client  open {}   state {o, w, e, d, dm, f, fm, h, mi, of, b}
--   client -> server  refresh {}   buy {k}
-- Nothing opens by itself: Ovidia sends "open" when a player asks her for eggs, the window then asks for the state.

local L = EasterLogic
local OPCODE = L.OPCODE

local window
local stateData

local function safe(name, fn)
  local reported = false
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported then
        reported = true
        g_logger.warning('[easter] ' .. name .. ': ' .. tostring(res))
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

function close()
  stateData = nil
  if window then window:hide() end
end

function buy(key)
  send(L.buyMessage(key))
end

local function draw()
  if not window or not stateData then return end
  window:getChildById('window'):setText(L.windowLine(stateData))
  window:getChildById('eggs'):setText(L.eggsLine(stateData))
  window:getChildById('drops'):setText(L.dropsLine(stateData))
  window:getChildById('finds'):setText(L.findsLine(stateData))
  window:getChildById('boss'):setText(L.bossLine(stateData))
  local list = window:getChildById('offers')
  list:destroyChildren()
  for _, it in ipairs(L.offers(stateData)) do
    local card = g_ui.createWidget('EasterOffer', list)
    local slot = card:getChildById('item')
    if (tonumber(it.id) or 0) > 0 then
      slot:setItemId(it.id)
      if (tonumber(it.c) or 0) > 1 then slot:setItemCount(it.c) end
    else
      slot:setItemId(6542)
    end
    card:getChildById('name'):setText(L.offerName(it))
    card:getChildById('price'):setText(L.price(it))
    local button = card:getChildById('buy')
    local state = L.cardState(it, stateData)
    if state == 'owned' then
      button:setText(tr('Owned'))
      button:setEnabled(false)
      card:setOpacity(0.55)
    elseif state == 'eggs' then
      button:setEnabled(false)
      button:setTooltip(tr('Not enough eggs'))
    elseif state == 'shut' then
      button:setEnabled(false)
    else
      button.onClick = function() buy(it.k) end
    end
  end
end

local function onExtendedOpcode(protocol, opcode, buffer)
  if not window then return end
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'open' then
    send(L.refreshMessage())
  elseif msg.action == 'state' then
    stateData = data
    draw()
    if not window:isVisible() then
      window:show()
      window:raise()
      window:focus()
    end
  end
end

local function onGameEnd()
  close()
end

function init()
  window = g_ui.displayUI('easter')
  window:hide()
  ProtocolGame.registerExtendedOpcode(OPCODE, safe('opcode', onExtendedOpcode))
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  if window then window:destroy() end
  window = nil
end
