-- Cutscenes (client/MANIFEST.md "game_cutscenes"; server data/scripts/chaos/cutscene.lua, extended opcode 133). The
-- server sends a scene; this module plays it over the game screen: black bars, fades, captions, the camera gliding to a
-- tile and back, figures of the scene (client-side creatures, nobody else sees them) that walk, turn and speak, magic
-- effects and a screen shake. Esc or the Skip button ends it when the scene allows it. The player stands still and takes
-- no damage on the server while it plays. Rules: cutscenelogic.lua (cutscenelogic_test.lua). Not run in a client.
local L = CutsceneLogic

local ui = nil
local scene = nil   -- the parsed scene being played
local state = nil   -- {started, cursor, origin, actors, glide, fade, shake, captionEnds, ended}
local tickEvent = nil
local handlers = {}
local reported = {}
local BAR_H = 56

local function warn(name, err)
  if not reported[name] then
    reported[name] = true
    g_logger.warning('[cutscenes] ' .. name .. ': ' .. tostring(err))
  end
end

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then warn(name, res) return nil end
    return res
  end
end

local function mapPanel()
  local gi = modules.game_interface
  return gi and gi.getMapPanel and gi.getMapPanel() or nil
end

local function send(msg)
  local protocol = g_game.getProtocolGame()
  if protocol then protocol:sendExtendedOpcode(L.OPCODE, json.encode(msg)) end
end

local function now()
  return state and (g_clock.millis() - state.started) or 0
end

-- ---------------------------------------------------------------- the figures
local function removeActor(a)
  if a and a.creature then pcall(g_map.removeThing, a.creature) end
end

local function placeActor(a, pos)
  pcall(g_map.removeThing, a.creature)
  g_map.addThing(a.creature, pos, -1)
  a.pos = pos
end

local function addActor(st)
  local c = Creature.create()
  c:setOutfit({ type = st.look.type, head = st.look.head, body = st.look.body, legs = st.look.legs,
    feet = st.look.feet, addons = st.look.addons })
  c:setDirection(st.dir)
  c:setName('')
  c:setPassable(true)
  c:setHealthPercent(0) -- no bars, no battle list entry, no target
  local a = { creature = c, dx = st.dx, dy = st.dy, dir = st.dir }
  placeActor(a, L.posAt(state.origin, st.dx, st.dy))
  if state.actors[st.id] then removeActor(state.actors[st.id]) end
  state.actors[st.id] = a
end

local function playEffect(fx, pos)
  if type(Effect) ~= 'table' or not Effect.create then return end
  local e = Effect.create()
  e:setId(fx)
  g_map.addThing(e, pos, -1)
end

local function speak(a, text)
  if a and type(StaticText) == 'table' and StaticText.create then
    local ok = pcall(function()
      local t = StaticText.create()
      t:addMessage('', MessageModes and MessageModes.MonsterSay or 36, text)
      g_map.addThing(t, a.pos, -1)
    end)
    if ok then return end
  end
  -- no speech bubble in this engine: the caption carries it
  ui.caption:setText(text)
  ui.caption:setVisible(true)
  state.captionEnds = now() + 2500
end

-- ---------------------------------------------------------------- the steps
local RUN = {}
RUN['bars'] = function(st)
  ui.topBar:setHeight(st.on and BAR_H or 0)
  ui.bottomBar:setHeight(st.on and BAR_H or 0)
end
RUN['fade'] = function(st)
  state.fade = { from = L.fadeAt(state.fade, now()), to = st.to, t0 = st.t, ms = st.ms }
end
RUN['text'] = function(st)
  ui.caption:setText(st.text)
  ui.caption:setVisible(true)
  state.captionEnds = st.t + math.max(st.ms, 1200)
end
RUN['camera'] = function(st)
  local x, y = L.glideAt(state.glide, now())
  state.glide = { fx = x, fy = y, tx = st.dx, ty = st.dy, t0 = st.t, ms = st.ms }
end
RUN['follow'] = function()
  state.glide = nil
  local panel, player = mapPanel(), g_game.getLocalPlayer()
  if panel and player then pcall(panel.followCreature, panel, player) end
end
RUN['actor'] = function(st) addActor(st) end
RUN['move'] = function(st)
  local a = state.actors[st.id]
  if a then a.walk = { fx = a.dx, fy = a.dy, tx = st.dx, ty = st.dy, t0 = st.t, ms = st.ms } end
end
RUN['face'] = function(st)
  local a = state.actors[st.id]
  if a then a.dir = st.dir; a.creature:setDirection(st.dir) end
end
RUN['say'] = function(st) speak(state.actors[st.id], st.text) end
RUN['effect'] = function(st) playEffect(st.fx, L.posAt(state.origin, st.dx, st.dy)) end
RUN['clear'] = function(st)
  if st.id then
    removeActor(state.actors[st.id])
    state.actors[st.id] = nil
  else
    for _, a in pairs(state.actors) do removeActor(a) end
    state.actors = {}
  end
end
RUN['shake'] = function(st)
  state.shake = { t0 = st.t, ms = st.ms, px = st.px }
  state.shook = true
end

-- ---------------------------------------------------------------- the clock
local function stop(tellServer)
  if tickEvent then removeEvent(tickEvent); tickEvent = nil end
  if state then
    for _, a in pairs(state.actors) do removeActor(a) end
    local panel, player = mapPanel(), g_game.getLocalPlayer()
    if panel then
      if state.shook then
        pcall(panel.setMarginLeft, panel, state.marginLeft or 0)
        pcall(panel.setMarginTop, panel, state.marginTop or 0)
      end
      if player then pcall(panel.followCreature, panel, player) end
    end
    if tellServer and g_game.isOnline() then send(L.doneMsg()) end
  end
  g_keyboard.unbindKeyDown('Escape', skip)
  if ui and not ui:isDestroyed() then ui:destroy() end
  ui, scene, state = nil, nil, nil
end

local function tick()
  tickEvent = nil
  if not state then return end
  local t = now()
  local due
  due, state.cursor = L.due(scene.steps, state.cursor, t)
  for _, st in ipairs(due) do
    local fn = RUN[st.k]
    if fn then
      local ok, err = pcall(fn, st)
      if not ok then warn('step ' .. st.k, err) end
    end
  end
  -- the camera glide, tile by tile
  local panel = mapPanel()
  if state.glide and panel then
    local x, y = L.glideAt(state.glide, t)
    if x ~= state.camX or y ~= state.camY then
      state.camX, state.camY = x, y
      pcall(panel.setCameraPosition, panel, L.posAt(state.origin, x, y))
    end
  end
  -- the figures' walks, a tile at a time, facing the way they go
  for _, a in pairs(state.actors) do
    if a.walk then
      local x, y, done = L.glideAt(a.walk, t)
      if x ~= a.dx or y ~= a.dy then
        local dir = L.facing(a.dx, a.dy, x, y, a.dir)
        a.dx, a.dy, a.dir = x, y, dir
        a.creature:setDirection(dir)
        pcall(placeActor, a, L.posAt(state.origin, x, y))
      end
      if done then a.walk = nil end
    end
  end
  ui.fade:setOpacity(L.fadeAt(state.fade, t))
  if panel and state.shake then
    local sx, sy = L.shakeAt(state.shake, t)
    pcall(panel.setMarginLeft, panel, (state.marginLeft or 0) + sx)
    pcall(panel.setMarginTop, panel, (state.marginTop or 0) + sy)
    if sx == 0 and sy == 0 and t >= state.shake.t0 + state.shake.ms then state.shake = nil end
  end
  if state.captionEnds and t >= state.captionEnds then
    ui.caption:setVisible(false)
    state.captionEnds = nil
  end
  if L.over(scene, t) then
    stop(true)
    return
  end
  tickEvent = scheduleEvent(safe('tick', tick), L.TICK_MS)
end

-- the server ignores a skip before its skipAfterMs and keeps the player held: the scene closes only on its `stop`
-- (offline nothing holds the player, so it closes at once)
function skip()
  if not scene or not scene.skip then return false end
  if not g_game.isOnline() then stop(false) return true end
  send(L.skipMsg())
  return true
end

local function play(data)
  local sc = L.parse(data)
  local player = g_game.getLocalPlayer()
  if not sc or not player then return end
  stop(false)
  local ok, w = pcall(g_ui.displayUI, 'cutscene')
  if not ok or not w then return warn('ui', w) end
  ui = w
  scene = sc
  local panel = mapPanel()
  state = { started = g_clock.millis(), cursor = 1, origin = player:getPosition(), actors = {},
    marginLeft = panel and panel:getMarginLeft() or 0, marginTop = panel and panel:getMarginTop() or 0 }
  ui.skipButton:setVisible(sc.skip)
  if sc.skip then g_keyboard.bindKeyDown('Escape', skip) end
  tick()
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  if msg.action == 'play' then
    play(msg.data)
  elseif msg.action == 'stop' then
    if state then stop(false) end
  end
end

function isPlaying()
  return state ~= nil
end

function init()
  handlers.game = { onGameEnd = function() stop(false) end }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(L.OPCODE, safe('message', onMessage))
end

function terminate()
  disconnect(g_game, handlers.game)
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, L.OPCODE)
  stop(false)
end
