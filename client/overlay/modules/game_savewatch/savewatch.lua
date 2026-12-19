-- Server save countdown and walk lock (O889; client/MANIFEST.md "game_savewatch"). The server's save warning (the stock
-- "Server is saving game in N minutes" broadcast, the stop file of stop_request.lua, the auto-update restart at the save
-- of chaos-ctl O767) reaches this module as extended opcode 175 (data/scripts/chaos/server_save.lua): a toast, a timer
-- at the top of the map, and in the last seconds a walk lock (the server holds the character; here LocalPlayer:lockWalk
-- keeps the client from predicting steps) with an overlay "The server is saving". The overlay goes at "clear", at the
-- disconnect of a restart, or 10 s after the save time. Rules: savewatchlogic.lua (savewatchlogic_test.lua).
-- Not run in a client.
local L = SaveWatchLogic

local state = nil
local timer, overlay = nil, nil
local tickEvent = nil
local handlers = {}
local reported = {}

local function warn(name, err)
  if not reported[name] then
    reported[name] = true
    g_logger.warning('[savewatch] ' .. name .. ': ' .. tostring(err))
  end
end

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then warn(name, res) return nil end
    return res
  end
end

local function root()
  local gi = modules.game_interface
  return gi and gi.getRootPanel and gi.getRootPanel() or nil
end

local function mapPanel()
  local gi = modules.game_interface
  return gi and gi.getMapPanel and gi.getMapPanel() or nil
end

local function destroy(w)
  if w and not w:isDestroyed() then w:destroy() end
  return nil
end

-- the monster bar sits under the timer (MonsterBarMath.TOP_NOTICES): tell it when the timer comes or goes
local function relayoutBelow()
  local mb = modules.game_monsterbar
  if mb and mb.relayout then pcall(mb.relayout) end
end

local function hideAll()
  local had = timer ~= nil and not timer:isDestroyed()
  timer = destroy(timer)
  overlay = destroy(overlay)
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  if had then relayoutBelow() end
end

-- under the menu bar and the PvP zone HUD, whatever their height (UI scale, phone)
local function placeTimer(t, r)
  if not t.baseTop then t.baseTop = t:getMarginTop() end
  local rects = {}
  for _, id in ipairs({ 'chaosMenuBar', 'pvpZoneHud' }) do
    local w = r:getChildById(id)
    if w and w:isVisible() then rects[#rects + 1] = w:getRect() end
  end
  local top = L.timerTop(r:getRect(), t.baseTop, rects)
  if t:getMarginTop() ~= top then
    t:setMarginTop(top)
    relayoutBelow()
  end
end

local function toastText(kind, mark, left)
  if kind == 'stop' then
    return tr('The server restarts in %s. Finish your fight and stand in a safe place.', L.clock(left))
  end
  if mark == 30 then
    return tr('Server save in 30 seconds. Walking stops in the last seconds.')
  end
  return tr('Server save in %s. Finish your fight and stand in a safe place.', L.clock(left))
end

local function ensureTimer()
  local r = root()
  if timer and not timer:isDestroyed() then
    if r then placeTimer(timer, r) end
    return timer
  end
  if not r then return nil end
  timer = L.keepFocus(r, function() return g_ui.createWidget('SaveWatchTimer', r) end, ActiveFocusReason)
  placeTimer(timer, r)
  relayoutBelow()
  return timer
end

local function ensureOverlay()
  if overlay and not overlay:isDestroyed() then return overlay end
  local parent = mapPanel() or root()
  if not parent then return nil end
  overlay = L.keepFocus(parent, function() return g_ui.createWidget('SaveWatchOverlay', parent) end, ActiveFocusReason)
  return overlay
end

local function tick()
  local now = g_clock.millis()
  local view = L.view(state, now)
  if view.phase == 'none' then
    state = nil
    return hideAll()
  end
  local mark = L.toast(state, view)
  if mark then
    local notify = modules.game_chaosnotify
    if notify and notify.showDanger then pcall(notify.showDanger, toastText(view.kind, mark, view.left), true) end
  end
  local t = ensureTimer()
  if t then
    if view.phase == 'saving' then
      t:setText(tr('The server is saving'))
    elseif view.kind == 'stop' then
      t:setText(tr('Server restart in %s', L.clock(view.left)))
    else
      t:setText(tr('Server save in %s', L.clock(view.left)))
    end
    t:setColor(L.color(view))
  end
  if view.phase == 'lock' or view.phase == 'saving' then
    local o = ensureOverlay()
    if o then
      o.title:setText(view.kind == 'stop' and tr('The server is restarting') or tr('The server is saving'))
      if view.phase == 'lock' then
        o.detail:setText(tr('Walking is paused for %d seconds', view.left))
      else
        o.detail:setText(tr('Please wait, the game comes back by itself'))
      end
    end
    local p = g_game.getLocalPlayer()
    if p and p.lockWalk then p:lockWalk(L.lockMs(view)) end
  else
    overlay = destroy(overlay)
  end
  tickEvent = scheduleEvent(safe('tick', tick), L.TICK_MS)
end

local function onMessage(protocol, opcode, msg)
  local had = state ~= nil
  state = L.apply(state, msg, g_clock.millis())
  if not state then return hideAll() end
  if not had or not tickEvent then
    if tickEvent then removeEvent(tickEvent) tickEvent = nil end
    tick()
  end
end

local function onGameEnd()
  state = nil
  hideAll()
end

-- for the terminal
function getView()
  return L.view(state, g_clock.millis())
end

function init()
  g_ui.importStyle('savewatch')
  handlers.game = { onGameEnd = safe('end', onGameEnd) }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(L.OPCODE, safe('message', onMessage))
end

function terminate()
  disconnect(g_game, handlers.game)
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, L.OPCODE)
  state = nil
  hideAll()
end
