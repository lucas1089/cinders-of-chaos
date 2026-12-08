-- Realm War window, toasts and particle layer (O864, docs/GUERRA_DOS_REINOS.md sections 6 and 11; client/MANIFEST.md
-- "Realm War (O864)"). Server: server/data/scripts/chaos/realmwar.lua, extended opcode 158 (JSON {action, data}; the
-- state may come in chunks, joined by ProtocolGame.registerExtendedJSONOpcode).
--   client -> server  open | close | chooseSide {side, confirm} | cancelChange | support {zone} | contracts | claim |
--                     board {zone}
--   server -> client  state {...} (realmwarlogic.lua has the shape) | board {zone, rows} | msg {text, ok} |
--                     toast {kind, zone, side, text} | bars {zones = {{id, bar}}, here} | npc {}
-- Off by default: while realmwar_config.lua has enabled = false the server answers nothing on 158. The module then shows
-- nothing: the hub card (Adventure > War > Realm War) is hidden until the server has spoken once this game. To learn that
-- without a server push at login, the module sends one quiet `open` a few seconds after the game starts and its `close`
-- once the answer came (past the server's 400 ms rate limit); a disabled server stays silent and the card stays hidden.
-- Particles (section 6): while the player stands in a Frontier zone (the `here` of `bars`), embers rise where Hell leads
-- and feathers and light fall where Heaven leads, more layers for a larger bar; three repeated tiles a side over the game
-- map (client/tools/gen_realmwar_art.py), drawn like the ambient specks of game_chaosweather. The check box of the window
-- (g_settings realmWarParticles) turns them off. Every engine call is guarded: a failure is logged once.

local OPCODE = 158
local L = RealmWarLogic

local window
local data, board
local enabled = false
local selectedZone, boardZone = nil, 0
local tab = 'contracts'
local armed, armEvent
local probeEvent, closeEvent, probeAt
local msgEvent
local handlers = {}
local reported = {}
local loading = false
local particlesOn = true
local fx
local fxRoot, fxWidgets = nil, {}
local fxEvent, fxClock0 = nil, 0

local function report(name, err)
  if not reported[name] then
    reported[name] = true
    g_logger.warning('[realmwar] ' .. name .. ': ' .. tostring(err))
  end
end

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      report(name, res)
      return nil
    end
    return res
  end
end

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function cancel(event)
  if event then pcall(removeEvent, event) end
  return nil
end

local function nowMs() return g_clock.millis() end
local function nowS() return g_clock.millis() / 1000 end

local function send(action, d)
  local protocol = g_game.getProtocolGame()
  if protocol and g_game.isOnline() then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = d or {} }))
  end
end

local function child(id)
  if not alive(window) then return nil end
  return window:recursiveGetChildById(id)
end

local function refreshMenu()
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if api and api.refresh then pcall(api.refresh) end
end

-- ---------------------------------------------------------------- the zones
local function fillZone(row, z)
  row.name:setText(z.name)
  row.lvl:setText(z.lvl)
  row.boss:setText(z.boss ~= '' and tr('Boss') or '')
  local side, px = L.barFill(z.bar, L.BAR_WIDTH)
  row.track.fillSky:setWidth(side == 'sky' and px or 0)
  row.track.fillHell:setWidth(side == 'hell' and px or 0)
  row.track.markHell:setMarginLeft(L.markAt(-L.FLIP_AT, L.BAR_WIDTH))
  row.track.markSky:setMarginLeft(L.markAt(L.FLIP_AT, L.BAR_WIDTH))
  row.barLabel:setText(L.barText(z.bar))
  row.barLabel:setColor(L.sideColor(side))
  local ownerText, ownerColor = L.ownerText(z.owner)
  if z.near ~= '' then
    ownerText, ownerColor = tr('Near the flip'), L.sideColor(z.near)
  end
  row.owner:setText(ownerText)
  row.owner:setColor(ownerColor)
  -- the selected zone is the kit row's on state; a supported zone wears an embers border
  row:setOn(z.id == selectedZone)
  if z.supported and z.id ~= selectedZone then
    row:setBorderWidth(1)
    row:setBorderColor('#7a5208')
  end
  row:setTooltip(z.tip)
  local id = z.id
  row.onClick = function()
    selectedZone = id
    modules.game_realmwar.render()
    return true
  end
end

local function renderZones()
  local list = child('zoneList')
  if not alive(list) then return end
  list:destroyChildren()
  for _, z in ipairs(L.zones(data)) do
    fillZone(g_ui.createWidget('RealmWarZoneRow', list), z)
  end
end

-- ---------------------------------------------------------------- the pages
local function renderContracts()
  local list = child('contractList')
  list:destroyChildren()
  local rows = L.contracts(data)
  for _, c in ipairs(rows) do
    local row = g_ui.createWidget('RealmWarContractRow', list)
    row.label:setText(c.label)
    row.label:setTooltip(c.zone ~= '' and (c.label .. '\n' .. c.zone) or c.label)
    row.points:setText(c.points)
    row.progress:setPercent(c.percent)
    row.progress:setText(c.progress)
    if c.done then
      row.progress:setBackgroundColor('#2a6a26')
      row.label:setColor(L.COLORS.dim)
    end
  end
  local empty = child('contractsEmpty')
  empty:setVisible(#rows == 0)
  empty:setText(L.contractsEmpty(data))
  child('supportLabel'):setText(L.supportText(data))
  local shown, on, tip = L.supportButton(data, selectedZone or 0)
  local button = child('supportButton')
  button:setVisible(shown)
  button:setEnabled(on and selectedZone ~= nil)
  button:setTooltip(selectedZone and tip or tr('Click a zone on the map first.'))
end

local function renderRewards()
  local list = child('rewardList')
  list:destroyChildren()
  for _, line in ipairs(L.rewardLines(data)) do
    local l = g_ui.createWidget('RealmWarLine', list)
    l:setText(line[1])
    l:setColor(line[2])
  end
  local on, text = L.claimButton(data)
  local b = child('claimButton')
  b:setEnabled(on)
  b:setText(text)
end

local function renderSide()
  local b = L.sideButtons(data, armed)
  child('sideInfo'):setText(b.info)
  for _, k in ipairs(L.ORDER) do
    local w = child(k .. 'Button')
    w:setVisible(b[k].shown)
    w:setEnabled(b[k].enabled)
    w:setText(b[k].text)
    w:setTooltip(b[k].tip)
    w:setColor(b[k].enabled and L.sideColor(k) or L.COLORS.none)
  end
  child('cancelChangeButton'):setVisible(b.cancel)
end

local function renderBoard()
  child('boardTitle'):setText(L.boardTitle(data, boardZone))
  child('boardZoneButton'):setEnabled(selectedZone ~= nil)
  local list = child('boardList')
  list:destroyChildren()
  local rows = board and L.boardRows(board) or {}
  for _, r in ipairs(rows) do
    local row = g_ui.createWidget('RealmWarBoardRow', list)
    row.name:setText(r.text)
    row.side:setText(r.side)
    row.side:setColor(r.color)
    row.points:setText(r.points)
  end
  local empty = child('boardEmpty')
  empty:setVisible(#rows == 0)
  empty:setText(board and tr('No points yet this week.') or tr('Loading...'))
end

local PAGES = { contracts = 'pageContracts', rewards = 'pageRewards', side = 'pageSide', board = 'pageBoard' }
local TABS = { contracts = 'tabContracts', rewards = 'tabRewards', side = 'tabSide', board = 'tabBoard' }

function render()
  if not alive(window) or not data then return end
  child('skyName'):setText(L.sideName('sky'))
  child('hellName'):setText(L.sideName('hell'))
  child('skyLine'):setText(L.scoreLine(data, 'sky'))
  child('hellLine'):setText(L.scoreLine(data, 'hell'))
  local leader, leaderColor = L.leaderText(data)
  child('leaderLabel'):setText(leader)
  child('leaderLabel'):setColor(leaderColor)
  child('freezeLabel'):setText(L.freezeText(data))
  child('lastLabel'):setText(L.lastText(data))
  local you, youColor = L.youText(data)
  child('youLabel'):setText(you)
  child('youLabel'):setColor(youColor)
  child('noteLabel'):setText(L.noteText(data))
  renderZones()
  for name, id in pairs(PAGES) do
    local page = child(id)
    if page then page:setVisible(name == tab) end
    local t = child(TABS[name])
    if t then t:setChecked(name == tab) end
  end
  if tab == 'contracts' then renderContracts()
  elseif tab == 'rewards' then renderRewards()
  elseif tab == 'side' then renderSide()
  else renderBoard() end
end

-- ---------------------------------------------------------------- messages
local function showMessage(text, ok)
  local label = child('msgLabel')
  if not alive(label) then return end
  label:setText(tostring(text or ''))
  label:setColor(ok and L.COLORS.good or L.COLORS.bad)
  msgEvent = cancel(msgEvent)
  msgEvent = scheduleEvent(function()
    msgEvent = nil
    local l = child('msgLabel')
    if alive(l) then l:setText('') end
  end, 6000)
end

local function toast(d)
  local text = L.toastText(d)
  local notify = modules.game_chaosnotify
  if text and notify and notify.addNotification then pcall(notify.addNotification, L.TOAST_TYPE, text) end
end

-- ---------------------------------------------------------------- particles
local function windowVisible()
  if not g_window or not g_window.isVisible then return true end
  local ok, res = pcall(g_window.isVisible)
  if not ok then return true end
  return res ~= false
end

local function fxHide()
  for _, w in pairs(fxWidgets) do
    if alive(w) then w:setVisible(false) end
  end
end

local function fxDestroy()
  fxEvent = cancel(fxEvent)
  if alive(fxRoot) then fxRoot:destroy() end
  fxRoot, fxWidgets = nil, {}
end

local function fxAttach()
  if alive(fxRoot) then return true end
  local gi = modules.game_interface
  local panel = gi and gi.getMapPanel and gi.getMapPanel() or nil
  if not alive(panel) then return false end
  fxRoot = g_ui.createWidget('RealmWarFxRoot')
  panel:insertChild(1, fxRoot)
  fxRoot:fill('parent')
  fxWidgets = {}
  for _, layer in ipairs(L.LAYERS) do
    local w = g_ui.createWidget('RealmWarFxLayer', fxRoot)
    w:setImageSource(L.IMAGES .. layer.name)
    fxWidgets[layer.name] = w
  end
  fxClock0 = nowMs()
  return true
end

local function fxDraw(on)
  if not alive(fxRoot) then return end
  local size = fxRoot:getSize()
  local t = nowMs() - fxClock0
  for _, layer in ipairs(L.LAYERS) do
    local w = fxWidgets[layer.name]
    if alive(w) then
      if on[layer.name] and size.width > 0 and size.height > 0 then
        local ox, oy = L.offset(layer, t)
        w:setImageRect(L.imageRect(ox, oy, size.width, size.height))
        if not w:isVisible() then w:setVisible(true) end
      elseif w:isVisible() then
        w:setVisible(false)
      end
    end
  end
end

local fxRefresh

local function fxTick()
  local on = L.fxLayers(fx, particlesOn, windowVisible(), nowS())
  if not L.anyOn(on) then
    fxEvent = cancel(fxEvent)
    fxHide()
    return
  end
  fxDraw(on)
end

-- the bars, the option or the window changed: start the drift if something shows, else hide everything
fxRefresh = function()
  local on = L.fxLayers(fx, particlesOn, windowVisible(), nowS())
  if not L.anyOn(on) then
    fxEvent = cancel(fxEvent)
    fxHide()
    return
  end
  if not fxAttach() then return end
  fxDraw(on)
  if not fxEvent then fxEvent = cycleEvent(safe('fx', fxTick), L.TICK_MS) end
end

function setParticles(on)
  on = on and true or false
  if loading then return end
  particlesOn = on
  pcall(g_settings.set, L.OPTION_KEY, on)
  safe('fxRefresh', fxRefresh)()
end

local function readOption()
  local ok, v = pcall(function()
    if g_settings.exists(L.OPTION_KEY) then return g_settings.getBoolean(L.OPTION_KEY) end
    return nil
  end)
  particlesOn = L.optionOn(ok and v or nil)
end

-- ---------------------------------------------------------------- the opcode
local function becameActive()
  if enabled then return end
  enabled = true
  probeEvent = cancel(probeEvent)
  refreshMenu()
end

-- the quiet probe got its answer: close it again once the rate limit allows (unless the player opened the window)
local function endProbe()
  if not probeAt then return end
  local wait = math.max(50, L.CLOSE_AFTER_MS - (nowMs() - probeAt))
  probeAt = nil
  closeEvent = cancel(closeEvent)
  closeEvent = scheduleEvent(function()
    closeEvent = nil
    if not (alive(window) and window:isVisible()) then send('close') end
  end, wait)
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  local d = type(msg.data) == 'table' and msg.data or {}
  local a = msg.action
  if a == 'state' then
    data = d
    becameActive()
    endProbe()
    render()
  elseif a == 'board' then
    board = d
    boardZone = math.floor(tonumber(d.zone) or 0)
    if tab == 'board' then render() end
  elseif a == 'msg' then
    becameActive()
    showMessage(d.text, d.ok)
  elseif a == 'toast' then
    becameActive()
    toast(d)
  elseif a == 'bars' then
    becameActive()
    fx = L.parseBars(d)
    fx.at = nowS()
    safe('fxRefresh', fxRefresh)()
  elseif a == 'npc' then
    becameActive()
    show()
  end
end

-- ---------------------------------------------------------------- window
function hide()
  if alive(window) and window:isVisible() then
    send('close')
    window:hide()
  end
  armed = nil
end

function show()
  if not alive(window) or not enabled then return end
  closeEvent = cancel(closeEvent)
  window:show()
  window:raise()
  window:focus()
  send('open')
  render()
end

function toggle()
  if alive(window) and window:isVisible() then hide() else show() end
end

-- the hub card shows only once the server has spoken this game (a disabled war sends nothing)
function isActive()
  return enabled
end

function showTab(name)
  tab = PAGES[name] and name or 'contracts'
  if tab == 'board' and not board then showBoard(boardZone) end
  render()
end

function showBoard(zone)
  zone = tonumber(zone) or 0
  if zone < 0 then zone = selectedZone or 0 end
  boardZone = zone
  board = nil
  send('board', { zone = zone })
  render()
end

function supportSelected()
  if selectedZone then send('support', { zone = selectedZone }) end
end

function claim()
  send('claim')
end

function cancelChange()
  send('cancelChange')
end

-- O864: the Frontier Field queue of the battleground (the server answers in the battleground's messages)
function joinField()
  send('field')
end

-- a side button asks for a second click: the first choice binds the whole account, a change costs tokens
function pickSide(side)
  side = L.side(side)
  if side == '' then return end
  armEvent = cancel(armEvent)
  if armed == side then
    armed = nil
    send('chooseSide', { side = side, confirm = true })
  else
    armed = side
    armEvent = scheduleEvent(function()
      armEvent = nil
      armed = nil
      modules.game_realmwar.render()
    end, L.ARM_MS)
  end
  render()
end

-- for other modules and tests: load a payload as if the server had sent it
function setData(d)
  onMessage(nil, OPCODE, { action = 'state', data = d })
end

function getState()
  return { enabled = enabled, visible = alive(window) and window:isVisible() or false, tab = tab, zone = selectedZone,
    particles = particlesOn, fx = fx and fx.here or 0, drawing = fxEvent ~= nil }
end

local function addMenu()
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if api and api.addEntry and not handlers.menu then
    handlers.menu = pcall(api.addEntry, 'adventure', { text = 'Realm War', icon = 'pvp', custom = function() modules.game_realmwar.toggle() end, available = function() return modules.game_realmwar.isActive() end })
  end
end

local function onGameStart()
  data, board, fx, selectedZone, armed = nil, nil, nil, nil, nil
  enabled = false
  addMenu()
  refreshMenu()
  probeEvent = cancel(probeEvent)
  probeEvent = scheduleEvent(function()
    probeEvent = nil
    if not enabled and g_game.isOnline() then
      probeAt = nowMs()
      send('open')
    end
  end, L.PROBE_DELAY_MS)
end

local function onGameEnd()
  if alive(window) then window:hide() end
  data, board, fx, armed, probeAt = nil, nil, nil, nil, nil
  enabled = false
  probeEvent = cancel(probeEvent)
  closeEvent = cancel(closeEvent)
  armEvent = cancel(armEvent)
  fxDestroy()
  refreshMenu()
end

function init()
  readOption()
  local ok, ui = pcall(g_ui.displayUI, 'realmwar')
  if ok and ui then
    window = ui
    window:hide()
    loading = true
    pcall(function() child('particlesBox'):setChecked(particlesOn) end)
    loading = false
  else
    report('window', ui)
  end
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
  connect(g_game, handlers.game)
  addMenu()
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, handlers.game)
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  probeEvent = cancel(probeEvent)
  closeEvent = cancel(closeEvent)
  armEvent = cancel(armEvent)
  msgEvent = cancel(msgEvent)
  fxDestroy()
  if alive(window) then window:destroy() end
  window, data, board, fx, handlers = nil, nil, nil, nil, {}
  enabled = false
end
