-- Wandering Paths / Sendas Errantes (O964): the Pathwarden's offer window, the gold options and the path HUD. Server:
-- server/data/scripts/chaos/wandering_paths.lua, extended opcode 100 (JSON {action, data}); texts are built by
-- wanderingpathslogic.lua from what the server sends.
--   server -> client  open {}   offer {h, lv, lo, hi, t, m, b, min, o, g, n}   hud {h, left, m, b, k, n}   end {why}
--                     error {msg}   warn {s, msg} (O978: seconds left outside the hunt's area; {} clears it)
--   client -> server  offer {}   buy {k}   enter {}   leave {}   hud {}
-- Nothing opens by itself before the server speaks (the Pathwarden sends "open" when a player asks for a path).

local L = WanderingPathsLogic
local OPCODE = L.OPCODE

local window, hud, warn
local hudData
local tickEvent, warnEvent

local function safe(name, fn)
  local reported = false
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported then
        reported = true
        g_logger.warning('[wanderingpaths] ' .. name .. ': ' .. tostring(res))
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

local function stop(ev)
  if ev then removeEvent(ev) end
  return nil
end

-- ---------------------------------------------------------------- the offer window
function closeWindow()
  if window then window:hide() end
end

function enterPath()
  send(L.enterMessage())
  closeWindow()
end

function buy(key)
  send(L.buyMessage(key))
end

local function fillMods(list, data)
  list:destroyChildren()
  for _, m in ipairs(L.mods(data)) do
    local label = g_ui.createWidget('ChaosKitLabel', list)
    label:setText(L.modText(m))
    label:setColor(L.modColor(m))
    label:setTextAlign(AlignLeft)
    label:setTextWrap(true)
    label:setHeight(18)
  end
end

local function showOffer(data)
  window:getChildById('error'):setText('')
  window:getChildById('hunt'):setText(L.huntLine(data))
  window:getChildById('tier'):setText(L.tierLine(data) .. ', ' .. L.minutesLine(data))
  fillMods(window:getChildById('mods'), data)
  window:getChildById('rewards'):setText(L.rewardLine(data.b))
  local list = window:getChildById('options')
  list:destroyChildren()
  for _, o in ipairs(L.options(data)) do
    local row = g_ui.createWidget('WanderingPathsOption', list)
    row:getChildById('name'):setText(L.optionName(o))
    row:getChildById('hint'):setText(L.optionHint(o))
    local button = row:getChildById('buy')
    button:setText(L.price(o))
    local state = L.optionState(o)
    if state == 'ok' then
      button.onClick = function() buy(o.k) end
    else
      button:setEnabled(false)
      button:setTooltip(L.stateText(state))
      if state == 'bought' then button:setText(L.stateText(state)) end
    end
  end
  window:getChildById('gold'):setText(L.goldLine(data))
  window:getChildById('party'):setText(L.partyLine(data))
  window:show()
  window:raise()
  window:focus()
end

-- ---------------------------------------------------------------- the HUD
local function drawHud()
  if not hud or not hudData then return end
  hud:getChildById('title'):setText(L.hudTitle(hudData))
  local timer = hud:getChildById('timer')
  timer:setText(L.clock(hudData.left))
  timer:setColor(L.urgent(hudData) and '#f07a66' or '#e3c04f')
  hud:getChildById('line'):setText(L.hudLine(hudData))
  hud:getChildById('rewards'):setText(L.rewardLine(hudData.b))
end

-- the map panel starts above the window: under the character plate and the buffs
local function placeHud()
  if ChaosHudMove then ChaosHudMove.under(hud, { 'chaosHud', 'buffBar' }) end
end

local function tick()
  tickEvent = nil
  if not hudData then return end
  hudData.left = math.max(0, (tonumber(hudData.left) or 0) - 1)
  drawHud()
  placeHud()
  tickEvent = scheduleEvent(tick, 1000)
end

local function showHud(data)
  hudData = data
  fillMods(hud:getChildById('mods'), data)
  hud:show()
  placeHud()
  drawHud()
  tickEvent = stop(tickEvent)
  tickEvent = scheduleEvent(tick, 1000)
end

local function hideHud()
  hudData = nil
  tickEvent = stop(tickEvent)
  if hud then hud:hide() end
end

-- ---------------------------------------------------------------- the leave warning (O978)
local function hideWarn()
  warnEvent = stop(warnEvent)
  if warn then warn:hide() end
end

local function showWarn(data)
  local text = L.warnText(data)
  if text == '' then return hideWarn() end
  warn:setText(text)
  warn:show()
  warn:raise()
  -- the server sends one a second while the character is out; hide it when they stop coming
  warnEvent = stop(warnEvent)
  warnEvent = scheduleEvent(hideWarn, 2500)
end

function leavePath()
  send(L.leaveMessage())
end

-- ---------------------------------------------------------------- opcode
local function onExtendedOpcode(protocol, opcode, buffer)
  if not window then return end
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'open' then
    send(L.offerMessage())
  elseif msg.action == 'offer' then
    showOffer(data)
  elseif msg.action == 'hud' then
    closeWindow()
    showHud(data)
  elseif msg.action == 'warn' then
    showWarn(data)
  elseif msg.action == 'end' then
    hideWarn()
    hideHud()
    local text = L.endText(data.why)
    if text ~= '' and modules.game_textmessage then
      modules.game_textmessage.displayGameMessage(text)
    end
  elseif msg.action == 'error' then
    local text = tostring(data.msg or '')
    if window:isVisible() then
      window:getChildById('error'):setText(text)
    elseif text ~= '' and modules.game_textmessage then
      modules.game_textmessage.displayFailureMessage(text)
    end
  end
end

local function onGameStart()
  send(L.hudMessage())
end

local function onGameEnd()
  hideWarn()
  hideHud()
  closeWindow()
end

function init()
  window = g_ui.displayUI('wanderingpaths')
  window:hide()
  hud = g_ui.loadUI('wanderingpathshud', modules.game_interface.getMapPanel())
  hud:hide()
  warn = g_ui.loadUI('wanderingpathswarn', modules.game_interface.getMapPanel())
  warn:hide()
  ProtocolGame.registerExtendedOpcode(OPCODE, safe('opcode', onExtendedOpcode))
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  tickEvent = stop(tickEvent)
  warnEvent = stop(warnEvent)
  for _, w in ipairs({ window, hud, warn }) do
    if w then w:destroy() end
  end
  window, hud, warn = nil, nil, nil
end
