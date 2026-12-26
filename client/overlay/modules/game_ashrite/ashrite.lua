-- Ashen Rite (O922): HUD, the stoke / seal choice, Vesk's wares, the summary. Server: server/data/scripts/chaos/ashrite.lua,
-- extended opcode 132 (JSON {action, data}); texts are built by ashritelogic.lua from what the server sends.
--   server -> client  hud {st, d, m, k, n, t, b}   hide {}   choice {d, m, nx, seal, s}   summary {d, b, e, o, g, ok, why}
--                     pedlar {nm, t, gold, items}   pedlarhide {}   open {}
--   client -> server  deepen {}   claim {}   buy {k}   pedlar {}
-- Nothing opens by itself before the server speaks; the rite's circle is drawn by the server with magic effects.

local L = AshRiteLogic
local OPCODE = L.OPCODE

local hud, choice, pedlar
local hudData
local tickEvent, summaryEvent, choiceEvent
local pedlarData, pedlarSentAt

local function safe(name, fn)
  local reported = false
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported then
        reported = true
        g_logger.warning('[ashrite] ' .. name .. ': ' .. tostring(res))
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

-- ---------------------------------------------------------------- HUD
local function drawHud()
  if not hud or not hudData then return end
  hud:getChildById('title'):setText(L.title(hudData))
  hud:getChildById('bar'):setPercent(L.progress(hudData))
  local line = hud:getChildById('line')
  line:getChildById('status'):setText(L.status(hudData))
  local timer = line:getChildById('timer')
  timer:setText(L.timer(hudData))
  timer:setColor(L.urgent(hudData) and '#f07a66' or '#e3c04f')
end

-- the map panel starts above the window: under the menu bar
local function placeHud()
  if ChaosHudMove then ChaosHudMove.under(hud, { 'chaosMenuBar' }) end
end

local function tick()
  tickEvent = nil
  if not hudData then return end
  hudData.t = math.max(0, (tonumber(hudData.t) or 0) - 1)
  drawHud()
  placeHud()
  tickEvent = scheduleEvent(tick, 1000)
end

local function showHud(data)
  hudData = data
  hud:getChildById('summary'):hide()
  hud:show()
  placeHud()
  drawHud()
  tickEvent = stop(tickEvent)
  tickEvent = scheduleEvent(tick, 1000)
end

local function hideHud()
  hudData = nil
  tickEvent = stop(tickEvent)
  if hud and not hud:getChildById('summary'):isVisible() then hud:hide() end
end

local function showSummary(data)
  local text = L.summary(data)
  if text == '' then return end
  local label = hud:getChildById('summary')
  label:setText(text)
  label:show()
  hud:show()
  summaryEvent = stop(summaryEvent)
  summaryEvent = scheduleEvent(function()
    summaryEvent = nil
    label:hide()
    if not hudData then hud:hide() end
  end, 8000)
end

-- ---------------------------------------------------------------- choice
local function hideChoice()
  choiceEvent = stop(choiceEvent)
  if choice then choice:hide() end
end

function deepen()
  if choice and choice:isVisible() then send(L.deepenMessage()) end
  hideChoice()
end

function claim()
  if choice and choice:isVisible() then send(L.claimMessage()) end
  hideChoice()
end

local function showChoice(data)
  choice:getChildById('intro'):setText(L.choiceIntro(data))
  local lines = choice:recursiveGetChildById('lines')
  lines:destroyChildren()
  for _, text in ipairs(L.nextLines(data)) do
    local label = g_ui.createWidget('ChaosKitLabel', lines)
    label:setText(text)
    label:setTextAlign(AlignLeft)
    label:setHeight(18)
  end
  choice:getChildById('deepenButton'):setText(L.deepenLabel(data))
  choice:getChildById('claimButton'):setText(L.sealLabel(data))
  local seconds = math.max(1, tonumber(data.s) or 20)
  local left = seconds
  local timeLeft = choice:getChildById('timeLeft')
  local function count()
    choiceEvent = nil
    timeLeft:setText(tr('Sealing in %d s', left))
    left = left - 1
    if left < 0 then hideChoice() return end
    choiceEvent = scheduleEvent(count, 1000)
  end
  choiceEvent = stop(choiceEvent)
  count()
  choice:show()
  choice:raise()
  choice:focus()
end

-- ---------------------------------------------------------------- Vesk
function closePedlar()
  pedlarData = nil
  if pedlar then pedlar:hide() end
end

function buy(key)
  send(L.buyMessage(key))
end

local function drawPedlar()
  if not pedlar or not pedlarData then return end
  local list = pedlar:getChildById('offers')
  list:destroyChildren()
  for _, it in ipairs(L.items(pedlarData)) do
    local card = g_ui.createWidget('AshRiteOffer', list)
    local slot = card:getChildById('item')
    if (tonumber(it.id) or 0) > 0 then
      slot:setItemId(it.id)
      if (tonumber(it.c) or 0) > 1 then slot:setItemCount(it.c) end
    end
    local name = L.offerName(it)
    local count = L.offerCount(it)
    card:getChildById('name'):setText(count ~= '' and (name .. ' ' .. count) or name)
    card:getChildById('price'):setText(L.price(it))
    local button = card:getChildById('buy')
    local state = L.cardState(it, pedlarData.gold)
    if state == 'sold' then
      button:setText(tr('Sold'))
      button:setEnabled(false)
      card:setOpacity(0.55)
    elseif state == 'gold' then
      button:setEnabled(false)
      button:setTooltip(tr('Not enough gold'))
    else
      button.onClick = function() buy(it.k) end
    end
  end
  pedlar:getChildById('gold'):setText(L.goldLeft(pedlarData))
  local left = math.max(0, (tonumber(pedlarData.t) or 0) - (os.time() - (pedlarSentAt or os.time())))
  pedlar:getChildById('leaves'):setText(L.leaves({ t = left }))
end

local function showPedlar(data)
  pedlarData = data
  pedlarSentAt = os.time()
  drawPedlar()
  pedlar:show()
  pedlar:raise()
end

local function pedlarTick()
  if not pedlar then return end
  if pedlar and pedlar:isVisible() and pedlarData then drawPedlar() end
  scheduleEvent(pedlarTick, 1000)
end

-- ---------------------------------------------------------------- opcode
local function onExtendedOpcode(protocol, opcode, buffer)
  if not hud then return end
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'hud' then
    showHud(data)
  elseif msg.action == 'hide' then
    hideHud()
    hideChoice()
  elseif msg.action == 'choice' then
    showChoice(data)
  elseif msg.action == 'summary' then
    showSummary(data)
  elseif msg.action == 'pedlar' then
    showPedlar(data)
  elseif msg.action == 'pedlarhide' then
    closePedlar()
  elseif msg.action == 'open' then
    send(L.pedlarMessage())
  end
end

local function onGameEnd()
  hideHud()
  hideChoice()
  closePedlar()
  summaryEvent = stop(summaryEvent)
  if hud then hud:hide() end
end

function init()
  hud = g_ui.loadUI('ashritehud', modules.game_interface.getMapPanel())
  hud:hide()
  choice = g_ui.displayUI('ashritechoice')
  choice:hide()
  pedlar = g_ui.displayUI('ashritepedlar')
  pedlar:hide()
  ProtocolGame.registerExtendedOpcode(OPCODE, safe('opcode', onExtendedOpcode))
  connect(g_game, { onGameEnd = onGameEnd })
  scheduleEvent(pedlarTick, 1000)
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  tickEvent = stop(tickEvent)
  summaryEvent = stop(summaryEvent)
  choiceEvent = stop(choiceEvent)
  for _, w in ipairs({ hud, choice, pedlar }) do
    if w then w:destroy() end
  end
  hud, choice, pedlar = nil, nil, nil
end
