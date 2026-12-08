-- Cinders Anniversary (O925): the window of the anniversary week. Server: server/data/scripts/chaos/aniversario.lua,
-- extended opcode 148 (JSON {action, data}); texts are built by aniversariologic.lua from what the server sends.
--   server -> client  state {on, y, left, wait, gift, big, tok, cos, own, price, offers, near, mem, bossAt, show}   open {}
--   client -> server  state {}   gift {}   buy {k}
-- Opens on !aniversario (state with show) and at the Celebrant ("open": the client asks the state and shows it); a state
-- without show only redraws an open window. Nothing opens by itself at login.

local L = AniversarioLogic
local OPCODE = L.OPCODE

local window
local data, dataAt
local tickEvent
local wantShow = false

local function safe(name, fn)
  local reported = false
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported then
        reported = true
        g_logger.warning('[aniversario] ' .. name .. ': ' .. tostring(res))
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

local function drawCountdown()
  if not window or not data then return end
  window:getChildById('countdown'):setText(L.countdown(data, os.time() - (dataAt or os.time())))
end

local function draw()
  if not window or not data then return end
  window:getChildById('year'):setText(L.yearTitle(data))
  drawCountdown()
  window:getChildById('buff'):setText(data.on and L.buffLine() or '')
  local card = window:getChildById('giftCard')
  card:getChildById('giftHint'):setText(L.giftHint(data))
  local button = card:getChildById('giftButton')
  button:setText(L.giftLabel(data))
  button:setEnabled(L.giftState(data) == 'take')
  window:getChildById('tokens'):setText(data.on and L.tokens(data) or '')
  local list = window:getChildById('offers')
  list:destroyChildren()
  for _, o in ipairs(L.offers(data)) do
    local row = g_ui.createWidget('AniversarioOffer', list)
    row:getChildById('name'):setText(L.offerName(o, data))
    row:getChildById('price'):setText(L.price(o))
    local buy = row:getChildById('buy')
    local state = L.offerState(o, data)
    if state == 'owned' then
      buy:setText(tr('Owned'))
      buy:setEnabled(false)
      row:setOpacity(0.6)
    elseif state == 'tokens' then
      buy:setEnabled(false)
      buy:setTooltip(tr('Not enough candle tokens'))
    elseif state == 'far' then
      buy:setEnabled(false)
      buy:setTooltip(tr("The Celebrant waits beside Cinderhold's temple"))
    else
      local key = o.k
      buy.onClick = function() send(L.buyMessage(key)) end
    end
  end
  local rows = window:recursiveGetChildById('memRows')
  rows:destroyChildren()
  for _, r in ipairs(L.memoria(data)) do
    local w = g_ui.createWidget('AniversarioMemRow', rows)
    w:getChildById('label'):setText(r.label)
    w:getChildById('value'):setText(r.value)
  end
  window:getChildById('boss'):setText(L.bossLine(data))
end

local function tick()
  tickEvent = nil
  if not window or not window:isVisible() then return end
  drawCountdown()
  tickEvent = scheduleEvent(tick, 1000)
end

local function show()
  if not window then return end
  window:show()
  window:raise()
  window:focus()
  tickEvent = stop(tickEvent)
  tickEvent = scheduleEvent(tick, 1000)
end

function hide()
  tickEvent = stop(tickEvent)
  if window then window:hide() end
end

function takeGift()
  if L.giftState(data) == 'take' then send(L.giftMessage()) end
end

local function onExtendedOpcode(protocol, opcode, buffer)
  if not window then return end
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then return end
  local d = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'state' then
    data, dataAt = d, os.time()
    draw()
    if d.show or wantShow then
      wantShow = false
      show()
    end
  elseif msg.action == 'open' then
    wantShow = true
    send(L.stateMessage())
  end
end

local function onGameEnd()
  hide()
  data, wantShow = nil, false
end

function init()
  window = g_ui.displayUI('aniversario')
  window:hide()
  ProtocolGame.registerExtendedOpcode(OPCODE, safe('opcode', onExtendedOpcode))
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  tickEvent = stop(tickEvent)
  if window then window:destroy() end
  window = nil
end
