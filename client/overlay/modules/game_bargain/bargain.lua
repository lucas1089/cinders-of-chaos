-- Rift Bargains (O921): the choice window and the run panel. Server: server/data/scripts/chaos/bargain.lua, extended opcode
-- 139 (JSON {action, data}); the texts are built by bargainlogic.lua from what the server sends.
--   server -> client  offer {c = [card], s, t, cap}   close {}   panel {p = [card + h, st], cp, cps, cap, left, rares}   end {}
--   client -> server  pick {k}   skip {}   query {}
-- The window opens only on an offer (a rift run with bargains); it is not in the hub menu. It closes by its X, its
-- "Let it pass" button, Escape, a pick, a close from the server (another member picked) or when the offer runs out.
-- The panel shows while the run lasts; it ticks its clock each second and hides 20 s after the end.

local L = BargainLogic
local OPCODE = L.OPCODE

local window
local panel
local keys = {}
local closeEvent
local tickEvent
local hideEvent
local clockLeft = 0

local function safe(name, fn)
  local reported = false
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported then
        reported = true
        g_logger.warning('[bargain] ' .. name .. ': ' .. tostring(res))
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

local function cancel(ev)
  if ev then removeEvent(ev) end
  return nil
end

function hide()
  closeEvent = cancel(closeEvent)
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
  hide()
end

local function fill(slot, c)
  local card = window:recursiveGetChildById('card' .. slot)
  if not card then return end
  if not c then
    card:hide()
    return
  end
  card:show()
  card:getChildById('cardName'):setText(L.title(c))
  card:getChildById('cardBuff'):setText(L.buff(c))
  card:getChildById('cardReward'):setText(L.reward(c))
  card:getChildById('cardCondition'):setText(L.condition(c))
  card:getChildById('cardButton').onClick = function() pick(slot) end
end

local function showOffer(data)
  local list = L.choices(data)
  if #list == 0 then return end
  keys = {}
  for i, c in ipairs(list) do keys[i] = c.k end
  for i = 1, 3 do fill(i, list[i]) end
  window:recursiveGetChildById('slots'):setText(L.slots(data))
  local seconds = tonumber(data.s) or 30
  window:recursiveGetChildById('timeLeft'):setText(L.timeLeft(seconds))
  closeEvent = cancel(closeEvent)
  closeEvent = scheduleEvent(hide, math.max(1, seconds) * 1000)
  window:show()
  window:raise()
  window:focus()
end

local function hidePanel()
  tickEvent = cancel(tickEvent)
  hideEvent = cancel(hideEvent)
  if panel then panel:hide() end
end

local function tick()
  tickEvent = nil
  if not panel or not panel:isVisible() then return end
  clockLeft = math.max(0, clockLeft - 1)
  panel:getChildById('clock'):setText(L.clock(clockLeft))
  if clockLeft > 0 then tickEvent = scheduleEvent(tick, 1000) end
end

local function showPanel(data)
  hideEvent = cancel(hideEvent)
  local rows = panel:getChildById('rows')
  rows:destroyChildren()
  for _, r in ipairs(L.rows(data)) do
    local row = g_ui.createWidget('BargainRow', rows)
    row:getChildById('rowTitle'):setText(r.title)
    row:getChildById('rowBuff'):setText(r.buff)
    row:getChildById('rowReward'):setText(r.reward)
    local bar = row:getChildById('rowBar')
    bar:setPercent(math.floor(r.value * 100))
    bar:setText(r.text)
    bar:setBackgroundColor(r.color)
  end
  clockLeft = tonumber(data.left) or 0
  panel:getChildById('clock'):setText(L.clock(clockLeft))
  panel:getChildById('checkpoints'):setText(L.checkpoints(data))
  panel:getChildById('rares'):setText(L.raresLeft(data))
  panel:show()
  tickEvent = cancel(tickEvent)
  if clockLeft > 0 then tickEvent = scheduleEvent(tick, 1000) end
end

local function onExtendedOpcode(protocol, opcode, buffer)
  if not window then return end
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'offer' then
    showOffer(data)
  elseif msg.action == 'close' then
    hide()
  elseif msg.action == 'panel' then
    showPanel(data)
  elseif msg.action == 'end' then
    hide()
    tickEvent = cancel(tickEvent)
    hideEvent = cancel(hideEvent)
    hideEvent = scheduleEvent(hidePanel, 20000)
  end
end

local function onGameStart()
  send(L.queryMessage())
end

local function onGameEnd()
  hide()
  hidePanel()
end

function init()
  window = g_ui.displayUI('bargain')
  window:hide()
  panel = g_ui.loadUI('bargainpanel', modules.game_interface.getMapPanel())
  panel:hide()
  if ChaosHudMove then
    ChaosHudMove.attach(panel, 'bargainPanel', { panel = false, handles = { panel.title },
      otui = '/modules/game_bargain/bargainpanel' })
  end
  ProtocolGame.registerExtendedOpcode(OPCODE, safe('opcode', onExtendedOpcode))
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  hide()
  hidePanel()
  if panel and ChaosHudMove then ChaosHudMove.detach(panel) end
  if panel then
    panel:destroy()
    panel = nil
  end
  if window then
    window:destroy()
    window = nil
  end
end
