-- game_questguide: the quest guide wisp (O890; rules questguide_core.lua, art client/tools/gen_questguide_art.py; server
-- data/scripts/chaos/questguide.lua; client/MANIFEST.md "game_questguide").
--
-- A small ember wisp floats a few tiles ahead of the character on the way to the current quest target and an arrow on the
-- edge of the game view points at a target out of view or on another floor, with its name, the distance and the floors.
--   * the server's target: extended opcode 123, `target {x, y, z, n, s}` (the open main quest step's place, else the first
--     quest goal of the map markers), asked for with `hello {on}` at the game start and `set {on}` when the option or the level
--     rule turns it on or off, or game_mapmarkers' "Quest objective on the minimap" (on by default) wants it at any level
--     (nothing is sent to a client that shows neither);
--   * a picked marker: game_mapmarkers calls pick(pos, name) on a Ctrl+click on the minimap (a marker, or any tile); it wins
--     until the character reaches it or the player Ctrl+clicks again on the same place (clear()).
-- The way: g_map.findPath on the map the client knows, on every step and at most every QuestGuideCore.PATH_MS; no path ->
-- a straight line toward the target. Options (base patch 0232): Options > Interface "Quest guide" (`questGuide`, on) below
-- level 50, "Quest guide after level 50" (`questGuideAlways`, off). Without the patch: on below level 50.
-- The widgets sit in one phantom layer over the game map panel (they never take the mouse). Not run in a client.

local C = QuestGuideCore
local IMG = '/images/chaos/questguide/'
local TICK_MS = 33

local opts = { guide = nil, always = nil }
local serverTarget, picked
local active = false
local told -- what the server was told last in this game (true / false / nil)
local layer, mapPanel, wisp, arrow, label, floorIcon
local tickEvent
local path = { dirs = nil, at = 0, from = nil, to = nil }
local pos -- the wisp's point now, px
local lastTick = 0
local handlers = {}
local reported = {}

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported[name] then
        reported[name] = true
        g_logger.warning('[questguide] ' .. name .. ': ' .. tostring(res))
      end
      return nil
    end
    return res
  end
end

local function alive(w)
  return w ~= nil and not w:isDestroyed()
end

local function option(name)
  local cs = modules.client_settings
  if not (cs and cs.getOption) then return nil end
  local ok, v = pcall(cs.getOption, name)
  if ok then return v end
  return nil
end

local function level()
  local p = g_game.getLocalPlayer()
  return p and p:getLevel() or 0
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol and g_game.isOnline() then
    protocol:sendExtendedOpcode(C.OPCODE, json.encode({ action = action, data = data }))
  end
end

-- ---------------------------------------------------------------- widgets
local function detach()
  if alive(layer) then layer:destroy() end
  layer, mapPanel, wisp, arrow, label, floorIcon = nil, nil, nil, nil, nil, nil
  pos = nil
end

local function attach()
  local gi = modules.game_interface
  local panel = gi and gi.getMapPanel and gi.getMapPanel()
  if not panel or panel:isDestroyed() then return false end
  if panel == mapPanel and alive(layer) then return true end
  detach()
  mapPanel = panel
  layer = g_ui.createWidget('QuestGuideLayer', mapPanel)
  layer:fill('parent')
  wisp = g_ui.createWidget('QuestGuideWisp', layer)
  arrow = g_ui.createWidget('QuestGuideArrow', layer)
  label = g_ui.createWidget('QuestGuideLabel', layer)
  floorIcon = g_ui.createWidget('QuestGuideFloor', layer)
  return true
end

local function hideAll()
  for _, w in ipairs({ wisp, arrow, label, floorIcon }) do
    if alive(w) then w:hide() end
  end
  pos = nil
end

-- ---------------------------------------------------------------- the loop
local function walkOffset(player)
  if player.getWalkOffset then
    local ok, o = pcall(player.getWalkOffset, player)
    if ok and type(o) == 'table' and o.x then
      local s = (g_sprites and g_sprites.spriteSize and g_sprites.spriteSize()) or 32
      return { x = o.x / s, y = o.y / s }
    end
  end
  return { x = 0, y = 0 }
end

local function same(a, b)
  return a ~= nil and b ~= nil and a.x == b.x and a.y == b.y and a.z == b.z
end

-- the path of directions from me to t (nil: none); a new search on a step or a new target, else at most every PATH_MS
local function findPath(me, t, now)
  if me.z ~= t.z then return nil end
  if same(path.from, me) and same(path.to, t) and now - path.at < C.PATH_MS then return path.dirs end
  path.at, path.from, path.to = now, { x = me.x, y = me.y, z = me.z }, { x = t.x, y = t.y, z = t.z }
  path.dirs = nil
  local ok, dirs, result = pcall(g_map.findPath, me, t, C.MAX_COMPLEXITY, 0)
  if ok and type(dirs) == 'table' and #dirs > 0 and (result == nil or result == 0) then
    path.dirs = dirs
  end
  return path.dirs
end

local function tick()
  tickEvent = nil
  if not active or not g_game.isOnline() then hideAll() return end
  if not attach() then
    tickEvent = scheduleEvent(handlers.tick, 500)
    return
  end
  local player = g_game.getLocalPlayer()
  local me = player and player:getPosition()
  local t = C.choose(serverTarget, picked)
  if picked and me and C.reached(me, picked) then
    picked = nil
    t = serverTarget
  end
  if not me or not t then
    hideAll()
    tickEvent = scheduleEvent(handlers.tick, 250)
    return
  end
  local now = g_clock.millis()
  local dt = lastTick > 0 and math.min(200, now - lastTick) or TICK_MS
  lastTick = now
  local vd = mapPanel:getVisibleDimension()
  if not vd or vd.width <= 0 then hideAll() tickEvent = scheduleEvent(handlers.tick, 250) return end
  local panelRect = mapPanel.getPaddingRect and mapPanel:getPaddingRect() or mapPanel:getRect()
  local keep = mapPanel.isKeepAspectRatioEnabled and mapPanel:isKeepAspectRatioEnabled()
  local rect = C.drawnRect(panelRect, vd, keep)
  local tw = C.tileSize(rect, vd, false)
  local off = walkOffset(player)

  -- the wisp: the tile ahead on the way, half a tile up so it floats over the floor
  local goal = C.goalTile(me, t, findPath(me, t, now))
  if goal and (C.dist(me, t) > 0 or me.z ~= t.z) then
    local gx, gy = C.tilePoint(rect, vd, false, goal.x - me.x, goal.y - me.y, off)
    pos = C.glide(pos, { x = gx, y = gy - tw * 0.45 }, dt)
    local size = math.floor(math.max(18, math.min(48, tw * 0.75)) + 0.5)
    wisp:setSize({ width = size, height = size })
    wisp:setImageClip({ x = C.frame(now) * C.WISP, y = 0, width = C.WISP, height = C.WISP })
    wisp:setPosition({ x = math.floor(pos.x - size / 2 + 0.5), y = math.floor(pos.y - size / 2 + C.bob(now) + 0.5) })
    wisp:show()
  else
    wisp:hide()
    pos = nil
  end

  -- the arrow: out of view or on another floor
  local r = C.indicator(me, t, rect, vd, false)
  if r then
    local image = IMG .. 'arrow_' .. (r.dir or 's')
    if arrow.image ~= image then
      arrow:setImageSource(image)
      arrow.image = image
    end
    arrow:setPosition({ x = r.x - math.floor(C.ARROW / 2), y = r.y - math.floor(C.ARROW / 2) })
    arrow:show()
    if r.floor then
      local f = IMG .. 'floor_' .. r.floor
      if floorIcon.image ~= f then
        floorIcon:setImageSource(f)
        floorIcon.image = f
      end
      floorIcon:setPosition({ x = r.x + 4, y = r.y - 12 })
      floorIcon:show()
    else
      floorIcon:hide()
    end
    local text = C.text(t.n, r.dist, r.delta)
    if label.text ~= text then
      label:setText(text)
      label.text = text
    end
    local lw, lh = label:getWidth(), label:getHeight()
    local lx = (r.side == 'left') and (r.x - 12 - lw) or (r.x + 12)
    label:setPosition({ x = lx, y = r.y - math.floor(lh / 2) })
    label:show()
  else
    arrow:hide()
    floorIcon:hide()
    label:hide()
  end
  tickEvent = scheduleEvent(handlers.tick, TICK_MS)
end

local function restart()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  if active then
    tickEvent = scheduleEvent(handlers.tick, 1)
  else
    hideAll()
  end
end

-- the minimap shows the objective (game_mapmarkers' check box "Quest objective on the minimap", on by default): the
-- target is asked for at every level while it is on, the wisp keeps its own option and level rule
local function minimapWants()
  local mm = modules.game_mapmarkers
  return mm ~= nil and mm.questMarkEnabled ~= nil and mm.questMarkEnabled() == true
end

local function tellMinimap()
  local mm = modules.game_mapmarkers
  if mm and mm.onQuestTarget then mm.onQuestTarget() end
end

-- the option and the level rule; the server is told when it changes
local function refresh()
  local online = g_game.isOnline()
  local now = online and C.active(opts.guide, opts.always, level()) or false
  local want = online and (now or minimapWants()) or false
  if online and told ~= want then
    send(told == nil and 'hello' or 'set', { on = want })
    told = want
  end
  if not want then serverTarget = nil end
  active = now
  restart()
  tellMinimap()
end

-- game_mapmarkers: its check box changed
function refreshTarget()
  refresh()
end

-- ---------------------------------------------------------------- events
local function onMessage(protocol, opcode, msg)
  local t = C.parse(msg)
  if t == nil then return end
  serverTarget = t or nil
  path.at = 0
  restart()
  tellMinimap()
end

local function onGameStart()
  told = nil
  opts.guide, opts.always = option('questGuide'), option('questGuideAlways')
  refresh()
end

local function onGameEnd()
  told, serverTarget, picked = nil, nil, nil
  active = false
  restart()
  detach()
end

local function onLevel()
  refresh()
end

-- the settings module calls this when a value is applied (dataset.lua, base patch 0232)
function onOption(name, value)
  if name == 'questGuide' then opts.guide = value end
  if name == 'questGuideAlways' then opts.always = value end
  refresh()
end

-- a map marker or a tile picked on the minimap (game_mapmarkers, Ctrl+click); the same place again clears it
function pick(p, name)
  local t = C.target({ x = p and p.x, y = p and p.y, z = p and p.z, n = name }, 'pick')
  if not t then return false end
  if picked and picked.x == t.x and picked.y == t.y and picked.z == t.z then
    picked = nil
  else
    picked = t
  end
  path.at = 0
  if not active then
    -- a pick shows the guide even above the level rule while it lasts
    active = g_game.isOnline()
  end
  restart()
  tellMinimap()
  return picked ~= nil
end

function clear()
  picked = nil
  refresh()
end

function getTarget()
  return C.choose(serverTarget, picked)
end

function init()
  g_ui.importStyle('questguide')
  handlers.tick = safe('tick', tick)
  handlers.opcode = safe('opcode', onMessage)
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  handlers.player = { onLevelChange = safe('level', onLevel) }
  ProtocolGame.registerExtendedJSONOpcode(C.OPCODE, handlers.opcode)
  connect(g_game, handlers.game)
  connect(LocalPlayer, handlers.player)
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, handlers.game or {})
  disconnect(LocalPlayer, handlers.player or {})
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, C.OPCODE)
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  detach()
  handlers = {}
end
