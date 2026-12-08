-- Invasion HUD over the map and the upcoming events window (kit window, UI revamp batch 11).
-- Server: server/data/scripts/chaos/invasion.lua and worldevents.lua, extended opcode 251 (JSON {action, data}).
--   server -> client  hud {phase = running|occupied, area, faction, color, target, wave, waves, left, progress, breach,
--                          sides = [{key, name, color, left, boss, bossHp}] (a clash of two hordes, O410),
--                          time, next, boss, bossHp, top = [{name, share}], you = {rank, share, kills}}   every 2 s
--                     end {result = win|breach|time|liberated|withdrawn, text}
--                     hide {}
--                     calendar {open, list = [{kind, when, inSeconds, name}]}
--                     mini {kind, name, phase, time, top, joined, score, rank, idle, unit, place, left}   the scheduled
--                          mini-event HUD (O829, server minievents.lua; MiniEventMath), every 2 s while one is announced
--                          or runs; minihide {}
--   client -> server  query (after a reload: the HUD if an invasion runs) | calendar {open} | minijoin | miniquery
-- The toasts (30 / 10 / 1 minutes before, start, waves, end) come through game_chaosnotify ("invasion").

local OPCODE = 251

local hud
local window
local miniHud, miniData, miniAt, miniEvent -- O829: the mini-event HUD, its data, when it arrived, its clock event
local miniFolded = false
local data
local receivedAt = 0
local folded = false
local tickEvent, hideEvent

local function now() return g_clock.seconds() end

local function send(action, d)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = d or {} }))
  end
end

local function stopTick()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
end

local function updateClock()
  if not hud or not data then return end
  local left = InvasionMath.left(data.time, receivedAt, now())
  hud.clockRow.clock:setText(InvasionMath.clock(left))
  hud.clockRow.clock:setColor(left <= 60 and '#f07a66' or '#e3c04f')
  if (tonumber(data.wave) or 0) == 0 and data.phase == 'running' then
    hud.clockRow.wave:setText(InvasionMath.waveLine({ wave = 0, waves = data.waves,
      next = InvasionMath.left(data.next, receivedAt, now()) }))
  end
end

local place

local function tick()
  tickEvent = nil
  updateClock()
  place() -- the buff bar under the plate grows and shrinks a row at a time
  if data and not data.ended then tickEvent = scheduleEvent(tick, 500) end
end

local function shownRect(w)
  if not w then return nil end
  local ok, r = pcall(function() return w:isVisible() and w:getRect() or nil end)
  return ok and r or nil
end

-- Under the character plate, 40 px from the left of the game view; beside the rift HUD while a rift runs. From there
-- down to the first spot clear of the plate (and its energy shield bar), the buff bar, the party frames, the map
-- overlay's corner box and control strip and the character's zone (cast bar), above the console (InvasionMath.place).
place = function(w)
  w = w or hud
  if not w then return end
  local gi = modules.game_interface
  local mapPanel = gi.getMapPanel()
  if not mapPanel then return end
  local view = mapPanel:getRect()
  local function byId(id) return rootWidget:recursiveGetChildById(id) end
  local plate = shownRect(byId('chaosHud'))
  local top = InvasionMath.columnTop(plate, view.y)
  local x = view.x + 40
  local rift = shownRect(mapPanel:recursiveGetChildById('riftHud'))
  if rift then
    x = rift.x + rift.width + InvasionMath.GAP
    top = math.max(top, rift.y)
  end
  -- a hidden widget gives nil: InvasionMath.addRects skips it (ipairs stopped at the first nil, so with no energy shield
  -- bar the buff bar, party frames and map strip were never obstacles and the HUD title sat under the buff icons, V35)
  -- the Next Goals tracker (game_goals) holds the left edge of the view: the HUD stands right of it, never under it (the
  -- text of the two ran together, UI tour review 2026-12-08), and the tracker is an obstacle besides
  local tracker = shownRect(byId('goalsTracker'))
  if tracker and tracker.x < x + w:getWidth() then x = math.max(x, tracker.x + tracker.width + InvasionMath.GAP) end
  local obstacles = InvasionMath.addRects({ InvasionMath.characterZone(view) }, 6, plate, shownRect(byId('energyShieldBar')),
    shownRect(byId('buffBar')), shownRect(byId('partyFrames')), shownRect(byId('mapOverlayStrip')),
    tracker) -- the Next Goals tracker (game_goals) at the left edge: the HUD text ran into it (UI tour review 2026-12-08)
  local overlay = mapPanel:getChildById('mapOverlay')
  local box = shownRect(overlay)
  if box and box.width < view.width * 0.6 then obstacles[#obstacles + 1] = box end -- the corner box (not the full view)
  local bottom = g_window.getHeight()
  -- the central hotbar (game_hotbar) counts too
  for _, getter in ipairs({ gi.getBottomPanel, gi.getBottomActionPanel, function() local hb = rawget(_G, 'ChaosHotbar') return hb and hb.getWidget and hb.getWidget() or nil end }) do
    local ok, w = pcall(function() return getter and getter() end)
    local r = ok and shownRect(w)
    if r and r.height > 0 and r.y > bottom / 2 then bottom = math.min(bottom, r.y) end
  end
  local px, py = InvasionMath.place(x, top, w:getWidth(), w:getHeight(), obstacles, bottom)
  if not px then px, py = x, top end
  if not (ChaosHudMove and ChaosHudMove.isMoved(w)) then -- unless the player put it somewhere (game_hudmove)
    if w:getMarginLeft() ~= px - view.x then w:setMarginLeft(px - view.x) end
    if w:getMarginTop() ~= py - view.y then w:setMarginTop(py - view.y) end
  end
  -- above the map overlay (game_mapoverlay draws the explored map see-through over the game view)
  if overlay and mapPanel:getChildIndex(overlay) > mapPanel:getChildIndex(w) then w:raise() end
end

local function render()
  if not hud or not data then return end
  hud.title:setText(InvasionMath.title(data))
  hud.title:setColor(data.color or '#e3c04f')
  hud.subtitle:setText(InvasionMath.subtitle(data))
  hud.clockRow.wave:setText(InvasionMath.waveLine(data))
  local progress = tonumber(data.progress) or 0
  hud.progress:setPercent(progress)
  hud.progress:setText(data.phase == 'occupied' and tr('Occupied') or tr('Horde slain: %d%%', progress))
  local breach = tonumber(data.breach) or 0
  hud.breach:setPercent(breach)
  hud.breach:setBackgroundColor(InvasionMath.breachColor(breach))
  hud.breach:setText(tr('Breach: %d%%', breach))
  hud.breach:setVisible(data.phase ~= 'occupied')
  if data.boss then
    hud.boss:setText(tr('%s - %d%%', data.boss, tonumber(data.bossHp) or 100))
    hud.boss:setVisible(true)
  else
    hud.boss:setVisible(false)
  end
  -- O410: a clash: one row per horde (the main boss line then repeats nothing: each row names its warlord)
  hud.sides:destroyChildren()
  local sideRows = InvasionMath.sideLines(data)
  for _, row in ipairs(sideRows) do
    local l = g_ui.createWidget('InvasionTopLabel', hud.sides)
    l:setText(row.text)
    l:setColor(row.color)
  end
  hud.sides:setVisible(#sideRows > 0)
  if #sideRows > 0 then hud.boss:setVisible(false) end
  hud.top:destroyChildren()
  if not folded then
    for _, line in ipairs(InvasionMath.topLines(data.top)) do
      local l = g_ui.createWidget('InvasionTopLabel', hud.top)
      l:setText(line)
    end
  end
  hud.top:setVisible(not folded)
  hud.you:setText(InvasionMath.youLine(data.you))
  hud.you:setVisible(not folded)
  updateClock()
  place()
  scheduleEvent(place, 50) -- again once the layout has the new height
end

-- the quest tracker of game_goals steps aside while the HUD shows: both sit at the top left of the map and the tracker
-- covered the HUD's clock and breach meter (V35, seen in a client 2026-11-27); the HUD folds to its title on a click
local function goalsTrackerAside(on)
  local goals = modules.game_goals
  if goals and goals.setHiddenBy then pcall(goals.setHiddenBy, 'invasion', on) end
end

local function hideHud()
  stopTick()
  if hideEvent then removeEvent(hideEvent) hideEvent = nil end
  if hud then hud:setVisible(false) end
  goalsTrackerAside(false)
  data = nil
end

local function onHud(d)
  if hideEvent then removeEvent(hideEvent) hideEvent = nil end
  data = d
  receivedAt = now()
  if d.phase ~= 'occupied' then hud.result:setVisible(false) end -- a lost invasion keeps "X has fallen" up
  hud:setVisible(true)
  goalsTrackerAside(true)
  render()
  stopTick()
  tick()
end

local function onEnd(d)
  if not hud then return end
  if not data then data = { phase = 'running', wave = 0, waves = 0 } end
  data.ended = true
  data.time = 0
  stopTick()
  render()
  hud:setVisible(true)
  goalsTrackerAside(true)
  hud.result:setText(tostring(d.text or ''))
  hud.result:setColor(InvasionMath.resultColor(d.result))
  hud.result:setVisible(true)
end

-- ---------------------------------------------------------------- the mini-event HUD (O829)
local function miniStop()
  if miniEvent then removeEvent(miniEvent) miniEvent = nil end
end

local function miniClock()
  miniEvent = nil
  if not miniHud or not miniData then return end
  local left = InvasionMath.left(miniData.time, miniAt, now())
  miniHud.phase:setText(MiniEventMath.phaseLine(miniData, left))
  miniHud.phase:setColor((miniData.phase == 'running' and left <= 60) and '#f07a66' or '#e3c04f')
  miniEvent = scheduleEvent(miniClock, 500)
end

local function miniRender()
  if not miniHud or not miniData then return end
  local d = miniData
  miniHud.title:setText(MiniEventMath.title(d))
  miniHud.title:setColor(MiniEventMath.color(d.kind))
  local where = MiniEventMath.placeLine(d)
  miniHud.where:setText(where or '')
  miniHud.where:setVisible(where ~= nil and not miniFolded)
  miniHud.top:destroyChildren()
  if not miniFolded then
    for _, line in ipairs(MiniEventMath.topLines(d.top)) do
      local l = g_ui.createWidget('InvasionTopLabel', miniHud.top)
      l:setText(line)
    end
  end
  miniHud.top:setVisible(not miniFolded)
  local you, color = MiniEventMath.youLine(d)
  miniHud.you:setText(you)
  miniHud.you:setColor(color)
  miniHud.you:setVisible(not miniFolded)
  miniHud.join:setVisible(MiniEventMath.showJoin(d) and not miniFolded)
  miniStop()
  miniClock()
  place(miniHud)
  scheduleEvent(function() place(miniHud) end, 50)
end

local function miniHide()
  miniStop()
  miniData = nil
  if miniHud then miniHud:setVisible(false) end
end

local function onMini(d)
  if not miniHud then return end
  miniData = d
  miniAt = now()
  miniHud:setVisible(true)
  miniRender()
end

-- ---------------------------------------------------------------- window
function hideWindow()
  if window then window:hide() end
end

local function showCalendar(d)
  if not window then return end
  window.list:destroyChildren()
  local list = {} -- the events; an entry that is no table is left out
  for _, e in ipairs(type(d.list) == 'table' and d.list or {}) do
    if type(e) == 'table' then list[#list + 1] = e end
  end
  -- an empty list shows the kit empty state over the list (UI revamp batch 11)
  if window.emptyText then window.emptyText:setVisible(#list == 0) end
  for _, e in ipairs(list) do
    local row = g_ui.createWidget('InvasionEventRow', window.list)
    row.when:setText(tostring(e.when or ''))
    row.name:setText(e.kind == 'minievent' and MiniEventMath.title(e) or tostring(e.name or ''))
    row.name:setColor(InvasionMath.kindColor(e.kind))
    if (tonumber(e.inSeconds) or 0) > 0 then
      local left = InvasionMath.countdown(e.inSeconds)
      row:setTooltip(left)
      row:setPhantom(false)
      if row.left then row.left:setText(left) end
    end
  end
  if d.open then
    window:show()
    window:raise()
    window:focus()
  end
end

function toggle()
  if window and window:isVisible() then hideWindow() return end
  send('calendar', { open = true })
end

-- the two other event views (UI revamp batch 11, audit M4): the Events page of Info & Services and Boss Spawns
function openToday()
  local m = modules.game_chaosinfo
  local open = m and rawget(m, 'openPage')
  if type(open) == 'function' then
    hideWindow()
    open('events')
  end
end

function openBossSpawns()
  local m = modules.game_bossspawns
  local show = m and rawget(m, 'show')
  if type(show) == 'function' then
    hideWindow()
    show()
  end
end

-- ---------------------------------------------------------------- protocol
local function onExtendedOpcode(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then
    g_logger.error('[invasion] invalid JSON: ' .. tostring(msg))
    return
  end
  local d = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'hud' then
    onHud(d)
  elseif msg.action == 'end' then
    onEnd(d)
  elseif msg.action == 'hide' then
    hideHud()
  elseif msg.action == 'calendar' then
    showCalendar(d)
  elseif msg.action == 'mini' then
    onMini(d)
  elseif msg.action == 'minihide' then
    miniHide()
  end
end

local function onGameStart()
  send('query')
  send('miniquery')
end

local function onGameEnd()
  hideHud()
  miniHide()
  hideWindow()
end

function init()
  window = g_ui.displayUI('invasion')
  window:hide()
  hud = g_ui.loadUI('invasionhud', modules.game_interface.getMapPanel())
  if hud then
    hud:setVisible(false)
    hud.onClick = function()
      folded = not folded
      render()
      return true
    end
    -- movable, spot saved per character, double-click back (game_hudmove); a click still folds
    if ChaosHudMove then
      ChaosHudMove.attach(hud, 'invasionHud', { otui = '/modules/game_invasion/invasionhud', onDefault = place })
    end
  end
  miniHud = g_ui.loadUI('minieventhud', modules.game_interface.getMapPanel())
  if miniHud then
    miniHud:setVisible(false)
    miniHud.onClick = function()
      miniFolded = not miniFolded
      miniRender()
      return true
    end
    miniHud.join.onClick = function()
      send('minijoin')
      return true
    end
    if ChaosHudMove then
      ChaosHudMove.attach(miniHud, 'miniEventHud', { otui = '/modules/game_invasion/minieventhud', onDefault = function() place(miniHud) end })
    end
  end
  ProtocolGame.registerExtendedOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedOpcode(OPCODE)
  stopTick()
  if hideEvent then removeEvent(hideEvent) hideEvent = nil end
  if hud and ChaosHudMove then ChaosHudMove.detach(hud) end
  if hud then hud:destroy() hud = nil end
  miniStop()
  if miniHud and ChaosHudMove then ChaosHudMove.detach(miniHud) end
  if miniHud then miniHud:destroy() miniHud = nil end
  miniData = nil
  if window then window:destroy() window = nil end
  data = nil
end

-- for game_chaosmusic (O408): the HUD shows while the player is in an invasion
function getState()
  return { hud = hud ~= nil and hud:isVisible() or false, mini = miniHud ~= nil and miniHud:isVisible() or false }
end
