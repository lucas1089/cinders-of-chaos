-- Slaughtering Grounds (O1177): the window with the ladders, the HUD of a run, the choice of a rest, the result.
-- Server: server/data/scripts/chaos/slaughter.lua, extended opcode 135 (JSON {action, data}); texts: slaughterlogic.lua.
--   server -> client  info  hud  rest  hide  done
--   client -> server  query  enter  leave  stop  take {i}
local L = SlaughterLogic
local OPCODE = L.OPCODE

local window, hud, rest
local tipSerial = 0 -- a new rest is a new set of items: the tooltip cache must not mix them
local hudData, info, board = nil, nil, 'solo_wave'
local tickEvent, restEvent, doneEvent, leaveAt
local menuAdded = false

local function send(action, i)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode(L.message(action, i)))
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
  timer:setText(L.clock(hudData.t))
  timer:setColor(L.urgent(hudData) and '#f07a66' or '#e3c04f')
  hud:getChildById('bag'):setText(L.bag(hudData))
  local curses = hud:getChildById('curses')
  curses:setText(L.bonus(hudData.xp, hudData.loot))
  curses:setTooltip(L.curseTip(hudData))
  hud:getChildById('foot'):getChildById('total'):setText(tr('Run: %s', L.clock(hudData.all)))
end

-- under the menu bar: the map panel starts above the window
local function placeHud()
  if ChaosHudMove then ChaosHudMove.under(hud, { 'chaosMenuBar' }) end
end

local function tick()
  tickEvent = nil
  if not hudData then return end
  hudData.t = math.max(0, (tonumber(hudData.t) or 0) - 1)
  hudData.all = (tonumber(hudData.all) or 0) + 1
  drawHud()
  placeHud()
  tickEvent = scheduleEvent(tick, 1000)
end

local function showHud(data)
  hudData = data
  doneEvent = stop(doneEvent)
  hud:getChildById('done'):hide()
  hud:show()
  placeHud()
  drawHud()
  tickEvent = stop(tickEvent)
  tickEvent = scheduleEvent(tick, 1000)
end

local function hideRest()
  restEvent = stop(restEvent)
  if rest then rest:hide() end
  if modules.game_itemtooltip and modules.game_itemtooltip.hideTip then pcall(modules.game_itemtooltip.hideTip) end
end

local function hideHud()
  hudData = nil
  tickEvent = stop(tickEvent)
  hideRest()
  if hud then hud:hide() end
end

local function showDone(data)
  local label = hud:getChildById('done')
  label:setText(L.done(data))
  label:show()
  hud:show()
  doneEvent = stop(doneEvent)
  doneEvent = scheduleEvent(function()
    doneEvent = nil
    label:hide()
    if not hudData then hud:hide() end
  end, 10000)
  if window and window:isVisible() then send('query') end
end

-- the Leave button asks twice in a wave: it costs half of the loot
function leave()
  local now = g_clock.millis()
  if hudData and hudData.st ~= 'rest' and not (leaveAt and now - leaveAt < 4000) then
    leaveAt = now
    hud:getChildById('foot'):getChildById('leave'):setText(tr('Sure? Half the loot'))
    scheduleEvent(function()
      if hud then hud:getChildById('foot'):getChildById('leave'):setText(tr('Leave')) end
    end, 4000)
    return
  end
  leaveAt = nil
  send('leave')
end

-- ---------------------------------------------------------------- the rest
function stopRun()
  if rest and rest:isVisible() then send('stop') end
  hideRest()
end

function take(i)
  if rest and rest:isVisible() then send('take', i) end
end

-- the item of a curse: the same tooltip as an item in the bag
local function showGift(box, i, gift)
  local slot, name = box:getChildById('cardItem'), box:getChildById('cardItemName')
  slot:setVisible(gift ~= nil)
  name:setVisible(gift ~= nil)
  if not gift then return end
  slot:setItemId(gift.id)
  slot:setBorderColor(gift.color)
  name:setText(gift.name .. '\n' .. gift.kind)
  name:setColor(gift.color)
  local function hover(widget, inside)
    local tt = modules.game_itemtooltip
    if not tt or not gift.tip then return end
    if inside then pcall(tt.showTip, widget, 'slaughter:' .. i .. ':' .. tipSerial, gift.tip) else pcall(tt.hideTip, widget) end
  end
  slot.onHoverChange, name.onHoverChange = hover, hover
end

local function showRest(data)
  tipSerial = tipSerial + 1
  rest:getChildById('intro'):setText(L.restIntro(data))
  rest:getChildById('ahead'):setText(L.restNext(data))
  rest:getChildById('bag'):setText(L.bag(data))
  rest:getChildById('bonus'):setText(L.bonus(data.xp, data.loot))
  for i = 1, 3 do
    local box = rest:getChildById('card' .. i)
    local card = L.card(type(data.offers) == 'table' and data.offers[i])
    box:setVisible(card ~= nil)
    if card then
      local name = box:getChildById('cardName')
      name:setText(card.name)
      name:setColor(card.color)
      local rarity = box:getChildById('cardRarity')
      rarity:setText(card.rarity)
      rarity:setColor(card.color)
      box:getChildById('cardText'):setText(card.text)
      box:getChildById('cardReward'):setText(card.reward)
      showGift(box, i, L.gift(data.offers[i]))
      local button = box:getChildById('cardButton')
      button:setEnabled(data.lead == true)
      button:setText(data.lead and tr('Take the curse') or tr('The leader chooses'))
    end
  end
  local list = rest:getChildById('best')
  list:destroyChildren()
  for _, it in ipairs(type(data.best) == 'table' and data.best or {}) do
    if type(it) == 'table' then
      local slot = g_ui.createWidget('SlaughterBagItem', list)
      slot:setItemId(tonumber(it.id) or 0)
      if (tonumber(it.n) or 1) > 1 then slot:setItemCount(tonumber(it.n)) end
      slot:setBorderColor(L.itemColor(it.r))
      slot:setTooltip(tostring(it.name or ''))
    end
  end
  local left = math.max(1, tonumber(data.s) or 30)
  local timeLeft = rest:getChildById('timeLeft')
  local function count()
    restEvent = nil
    timeLeft:setText(tr('Stops by itself in %d s', left))
    left = left - 1
    if left < 0 then hideRest() return end
    restEvent = scheduleEvent(count, 1000)
  end
  restEvent = stop(restEvent)
  count()
  rest:show()
  rest:raise()
  rest:focus()
end

-- ---------------------------------------------------------------- the window
local function drawWaves()
  local track = window:getChildById('waveTrack')
  track:destroyChildren()
  local marks = L.waveMarks(info)
  if #marks == 0 then return end
  local width = math.floor((track:getWidth() - (#marks - 1) * 4) / #marks)
  if width < 10 then return end
  for _, mark in ipairs(marks) do
    local box = g_ui.createWidget('SlaughterWaveMark', track)
    box:setWidth(width)
    box:setTooltip(mark.tooltip)
    box:getChildById('name'):setText(mark.state == 'stop' and tr('Stop?') or mark.text)
    box:getChildById('bar'):setBackgroundColor(mark.state == 'boss' and '#ec8233'
      or mark.state == 'stop' and '#4d4237' or '#2f2821')
  end
end

local function drawWindow()
  if not window or not info then return end
  local rules = window:recursiveGetChildById('rules')
  rules:setText(tr('Every %d waves, take the loot\nor accept a curse.\nIf you fall, you keep %d%% of the loot.', info.restEvery or 5, info.fall or 50))
  rules:setTooltip(L.rules(info))
  window:getChildById('activityLimits'):setText(tr('Level %d+, up to %d players', info.min or 100, info.max or 4))
  window:getChildById('waveCaption'):setText(tr('A boss every %d waves.', info.bossEvery or 10))
  drawWaves()
  local scene = window:getChildById('scene')
  local rewards = scene:recursiveGetChildById('rewardStrip')
  local caption = scene:recursiveGetChildById('rewardCaption')
  caption:setVisible(ChaosActivityRewards.render(rewards, info.rewardItems))
  window:getChildById('mineSolo'):setText(L.mine(info, 1))
  window:getChildById('mineGroup'):setText(L.mine(info, 2))
  local tabs = window:getChildById('tabs')
  for _, b in ipairs(L.BOARDS) do
    local tab = tabs:getChildById(b.key)
    tab:setText(b.name())
    tab:setChecked(b.key == board)
  end
  window:getChildById('hint'):setTooltip(L.boardHint(info, board))
  local columns = window:getChildById('rankingColumns')
  local byTime = board:find('_time', 1, true) ~= nil
  columns:getChildById('rankingValue'):setText(byTime and tr('Time') or tr('Wave'))
  columns:getChildById('rankingTime'):setVisible(not byTime)
  local list = window:getChildById('list')
  list:destroyChildren()
  local rows = L.boardRows(info, board)
  for _, r in ipairs(rows) do
    local row = g_ui.createWidget('SlaughterRow', list)
    row:getChildById('place'):setText(r.place)
    row:getChildById('name'):setText(r.name)
    row:getChildById('name'):setTooltip(r.name)
    row:getChildById('value'):setText(r.value)
    row:getChildById('extra'):setText(r.extra)
  end
  window:getChildById('empty'):setVisible(#rows == 0)
  window:getChildById('enter'):setText(info.inside and tr('You are inside') or tr('Enter the grounds'))
  window:getChildById('enter'):setEnabled(not info.inside)
end

function pick(key)
  board = key
  drawWindow()
end

function enter()
  send('enter')
  hide()
end

function show()
  if not window then return end
  local w, h = rootWidget:getWidth(), rootWidget:getHeight()
  local width, height = math.min(1160, w - 20), math.min(648, h - 20)
  window:setRect({x = math.floor((w - width) / 2), y = math.floor((h - height) / 2), width = width, height = height})
  local stage = window:getChildById('scene')
  ChaosEndlessStage.bind(stage, 'slaughter')
  send('query')
  window:show()
  window:raise()
  window:focus()
end

function hide()
  if window then window:hide() end
end

function toggle()
  if window and window:isVisible() then hide() else show() end
end

-- ---------------------------------------------------------------- opcode
-- the base client joins the parts of a long answer and decodes it (registerExtendedJSONOpcode)
local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' or not hud then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'hud' then
    if data.st ~= 'rest' then hideRest() end
    showHud(data)
  elseif msg.action == 'rest' then
    showRest(data)
  elseif msg.action == 'hide' then
    hideHud()
  elseif msg.action == 'done' then
    showDone(data)
  elseif msg.action == 'info' then
    info = data
    drawWindow()
  end
end

-- the UI tour shows the windows with data of its own
function receive(msg)
  onMessage(nil, OPCODE, type(msg) == 'string' and json.decode(msg) or msg)
end

local function onGameStart()
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if api and api.addEntry and not menuAdded then
    menuAdded = pcall(api.addEntry, 'adventure',
      { text = 'Slaughtering Grounds', icon = 'pvp', modules = { 'game_slaughter' }, fns = { 'toggle' } })
  end
  send('query')
end

local function onGameEnd()
  hideHud()
  hide()
  doneEvent = stop(doneEvent)
end

function init()
  hud = g_ui.loadUI('slaughterhud', modules.game_interface.getMapPanel())
  hud:hide()
  rest = g_ui.displayUI('slaughterrest')
  rest:hide()
  window = g_ui.displayUI('slaughter')
  window:recursiveGetChildById('backdrop'):setImageSource('/images/activities/stage/SlaughteringGrounds.png')
  pcall(function() modules.game_howitworks.attach(window, 'slaughter') end)
  window:hide()
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, onMessage)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  onGameEnd()
  for _, w in ipairs({ hud, rest, window }) do
    if w then w:destroy() end
  end
  hud, rest, window = nil, nil, nil
end
