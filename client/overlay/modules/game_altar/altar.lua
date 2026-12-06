-- Altar of Embers window (O874, season mechanic). Server: server/data/scripts/chaos/altar.lua, extended opcode 161
-- (JSON {action, data}); the texts are built by altarlogic.lua from what the server sends.
--   server -> client  offer {c = [{k, hp, kind, m, n, ch, p}], s}   close {}
--   client -> server  pick {k}   skip {}
-- The window opens only when the server sends an offer (a season character stepped on an altar); it is not in the hub
-- menu. It closes by its X, its "Let it burn out" button, Escape, a pick, or when the offer runs out.

local L = AltarLogic
local OPCODE = L.OPCODE

local window
local keys = {}
local closeEvent

local function safe(name, fn)
  local reported = false
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported then
        reported = true
        g_logger.warning('[altar] ' .. name .. ': ' .. tostring(res))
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

local function cancelClose()
  if closeEvent then
    removeEvent(closeEvent)
    closeEvent = nil
  end
end

function hide()
  cancelClose()
  keys = {}
  if window then window:hide() end
end

function skip()
  if window and window:isVisible() then
    send(L.skipMessage())
  end
  hide()
end

function pick(index)
  local key = keys[index]
  if not key then return end
  send(L.pickMessage(key))
end

local function fill(slot, c)
  local panel = window:recursiveGetChildById('deal' .. slot)
  if not panel then return end
  if not c then
    panel:hide()
    return
  end
  panel:show()
  panel:getChildById('dealName'):setText(L.name(c))
  panel:getChildById('dealUpside'):setText(L.upside(c))
  panel:getChildById('dealReward'):setText(L.reward(c))
  panel:getChildById('dealButton').onClick = function() pick(slot) end
end

local function showOffer(data)
  local list = L.choices(data)
  if #list == 0 then return end
  keys = {}
  for i, c in ipairs(list) do keys[i] = c.k end
  fill(1, list[1])
  fill(2, list[2])
  local seconds = tonumber(data.s) or 30
  window:recursiveGetChildById('timeLeft'):setText(L.timeLeft(seconds))
  cancelClose()
  closeEvent = scheduleEvent(hide, math.max(1, seconds) * 1000)
  window:show()
  window:raise()
  window:focus()
end

local function onExtendedOpcode(protocol, opcode, buffer)
  if not window then return end
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then return end
  if msg.action == 'offer' and type(msg.data) == 'table' then
    showOffer(msg.data)
  elseif msg.action == 'close' then
    hide()
  end
end

local function onGameEnd()
  hide()
end

function init()
  window = g_ui.displayUI('altar')
  window:hide()
  ProtocolGame.registerExtendedOpcode(OPCODE, safe('opcode', onExtendedOpcode))
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  cancelClose()
  if window then
    window:destroy()
    window = nil
  end
end
