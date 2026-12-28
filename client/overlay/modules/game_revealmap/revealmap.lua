-- The whole map explored in the beta (O1219, owner 2026-12-28): while the server's beta switch is on, the minimap and the
-- map window show the installed world as if the character had walked all of it. The file (about 11 MB, an ordinary version
-- 2 minimap file made by server/tools/gen_revealed_map.py) comes from the site once and stays beside the player's own map;
-- a new world brings a new one. Nothing to see: no window, no text; without the file the map is the player's own.
-- The player's own explored map is saved before the revealed one goes in and is not written while that one is shown, so
-- it comes back untouched when the server says off. What is walked meanwhile is not added to it.
-- Server: server/data/scripts/chaos/revealmap.lua, extended opcode 142 (JSON {action, data}).
--   client -> server  hello                               (at the game start)
--   server -> client  state {on, name?, sha256?, size?}
-- Pure rules: revealmap_core.lua. Tests: revealmap_core_test.lua.

local OPCODE = 142
local HTTP_TIMEOUT = 20 -- seconds without a byte
local C = RevealMapCore

local engine = {}       -- the engine's own saveOtmm and loadOtmm, while ours stand in for them
local shown             -- sha256 of the revealed map in memory, nil: the player's own map
local request           -- the http request on its way: { id, st, try }
local retryEvent

local function log(text)
  g_logger.info('[game_revealmap] ' .. text)
end

local function base()
  return modules.game_minimap
end

local function loader()
  local m = base()
  return m and m.MinimapLoader or nil
end

local function send(action)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = {} }))
  end
end

local function cancel()
  if request and request.id then g_http.cancel(request.id) end
  request = nil
  if retryEvent then removeEvent(retryEvent) end
  retryEvent = nil
end

-- the minimap widget reads the map again: its own marks, and the camera on the character
local function refreshWidget()
  local m = base()
  local widget = m and m.minimapWidget
  if not widget or widget:isDestroyed() then return end
  if widget.load then widget:load() end
  local player = g_game.getLocalPlayer()
  local pos = player and player:getPosition()
  if pos then
    widget:setCameraPosition(pos)
    widget:setCrossPosition(pos)
  end
end

local function showOwn()
  shown = nil
  g_minimap.clean()
  if g_resources.fileExists(C.OWN) then engine.load(C.OWN) end
end

-- the revealed file, already on the disk and checked, in place of what is in memory
local function reveal(st)
  local l = loader()
  if not shown and l and l.loaded then
    engine.save(C.OWN) -- what was explored before the switch
  end
  g_minimap.clean()
  if not engine.load(C.FILE) then
    log('the revealed map could not be read')
    g_resources.deleteFile(C.FILE)
    showOwn()
    refreshWidget()
    return
  end
  shown = st.sha256
  refreshWidget()
  log('the whole map is shown (beta)')
end

local function onDisk(st)
  return g_resources.fileExists(C.FILE) and g_resources.fileSha256(C.FILE) == st.sha256
end

local function download(st, try)
  local url = C.url(Services and Services.update and Services.update.manifest, st.name)
  if not url then return end
  request = { st = st, try = try }
  request.id = g_http.get(url, HTTP_TIMEOUT, {})
end

local function onGet(id, url, err, res)
  if not request or request.id ~= id then return end
  local st, try = request.st, request.try
  request = nil
  local r = type(res) == 'table' and res or { body = res }
  r = { status = tonumber(r.status) or 0, body = r.body, error = (err and err ~= '') and err or r.error }
  if C.complete(r, st.size) then
    if g_resources.writeFileContents(C.FILE, r.body) and onDisk(st) then
      return reveal(st)
    end
    g_resources.deleteFile(C.FILE)
  end
  log(('map file not received (try %d, status %d)'):format(try, r.status))
  local wait = C.retryIn(try)
  if wait then
    retryEvent = scheduleEvent(function()
      retryEvent = nil
      download(st, try + 1)
    end, wait)
  end
end

local function onState(st)
  cancel()
  if not st.on then
    if shown then
      showOwn()
      refreshWidget()
    end
    if g_resources.fileExists(C.FILE) then g_resources.deleteFile(C.FILE) end
  elseif shown ~= st.sha256 then
    if onDisk(st) then reveal(st) else download(st, 1) end
  end
end

local function onMessage(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  local st = ok and C.parse(msg) or nil
  if st then onState(st) end
end

local function onGameStart()
  send('hello')
end

function init()
  engine.save, engine.load = g_minimap.saveOtmm, g_minimap.loadOtmm
  -- the base saves the map at every logout and loads it again after a clean: while the whole map is shown nothing is
  -- written over the player's own file, and a load of that file gives the revealed one
  g_minimap.saveOtmm = function(path, ...)
    if shown and path == C.OWN then return end
    return engine.save(path, ...)
  end
  g_minimap.loadOtmm = function(path, ...)
    if shown and path == C.OWN then path = C.FILE end
    return engine.load(path, ...)
  end
  ProtocolGame.registerExtendedOpcode(OPCODE, onMessage)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = cancel })
  connect(g_http, { onGet = onGet })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = cancel })
  disconnect(g_http, { onGet = onGet })
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  cancel()
  if shown then
    -- the base may still save after this (the client closes): with nothing loaded it writes nothing, and it reads the
    -- player's own file at the next login
    shown = nil
    g_minimap.clean()
    local l = loader()
    if l then l.loaded, l.otmmLoaded = false, false end
  end
  g_minimap.saveOtmm, g_minimap.loadOtmm = engine.save, engine.load
end
