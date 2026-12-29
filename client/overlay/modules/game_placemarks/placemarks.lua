-- Place labels and interaction marks (O889; client/MANIFEST.md "game_placemarks"). The place names over the hunt
-- teleports, their ways back, the hall's floor and quest labels, the city portals and the hub's stalls are drawn here as
-- a label on the tile, in the player's language (they used to be the server's orange text, sent again every few seconds),
-- and a small glyph marks what an NPC does (shop, quest, travel, bank, service) and the usable objects (depot, mailbox,
-- forge, roulette). The server (data/scripts/chaos/place_marks.lua, extended opcode 129) sends the list once at the
-- hello; while this client draws the labels the server sends it no orange text for them. Option: Options > Interface
-- "Place labels and marks" (placeMarks, base patch 0234); off, the client says hello {on = 0} and the server's orange
-- labels come back. Rules: placemarkslogic.lua (placemarkslogic_test.lua). Drawing: Tile:addOverlayWidget (base patch
-- 0041) like game_tileoverlays; without it the tile's single widget slot is used when free. Not run in a client.
-- The edge of the protection zone near waypoints and teleports (O1256, pzborder.lua) comes on the same opcode.
local L = PlaceMarksLogic

local state = L.parse(nil)
local entries = {}       -- key -> {w, pos, tile, text, kind}
local on = true
local overlayApi = false
local seq = 0
local events, handlers = {}, {}
local reported = {}
local lastScan = 0
local objectCache = {}   -- tile key -> kind, from the last scan
local pointIdx = {}

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported[name] then
        reported[name] = true
        g_logger.warning('[placemarks] ' .. name .. ': ' .. tostring(res))
      end
      return nil
    end
    return res
  end
end

local function mobile()
  return g_app.isMobile ~= nil and g_app.isMobile() == true
end

local function lang()
  return ChaosLocale and ChaosLocale.get and ChaosLocale.get() or 'en'
end

local function range()
  local s = g_map.getAwareRange and g_map.getAwareRange()
  return L.rangeFromSize(s and s.width, s and s.height)
end

local function tileSize()
  local panel = modules.game_interface and modules.game_interface.getMapPanel and modules.game_interface.getMapPanel()
  local vd = panel and panel:getVisibleDimension()
  local r = panel and panel:getRect()
  if not vd or not r or vd.width <= 0 or vd.height <= 0 then return 64, 64 end
  local w, h = r.width / vd.width, r.height / vd.height
  if panel:isKeepAspectRatioEnabled() then
    local m = math.min(w, h)
    return m, m
  end
  return w, h
end

local function spriteSize()
  local ok, s = pcall(function() return g_sprites.spriteSize() end)
  s = ok and tonumber(s) or nil
  if not s or s <= 0 then return 32 end
  return s
end

local function playerPos()
  local p = g_game.getLocalPlayer()
  return p and p:getPosition()
end

-- ---------------------------------------------------------------- widgets on tiles
local function attach(e)
  local tile = g_map.getTile(e.pos)
  if not tile then
    e.tile = nil
    return
  end
  if overlayApi then
    if not tile:hasOverlayWidget(e.w) then tile:addOverlayWidget(e.w) end
    e.tile = tile
  else
    local cur = tile:getWidget()
    if not cur then
      tile:setWidget(e.w)
      e.tile = tile
    elseif cur:getId() == e.w:getId() then
      e.tile = tile
    else
      e.tile = nil
    end
  end
end

local function detach(e)
  if not e.tile then return end
  if overlayApi then
    pcall(e.tile.removeOverlayWidget, e.tile, e.w)
  else
    local cur = e.tile:getWidget()
    if cur and cur:getId() == e.w:getId() then e.tile:setWidget(nil) end
  end
  e.tile = nil
end

local function dropEntry(key)
  local e = entries[key]
  if not e then return end
  entries[key] = nil
  detach(e)
  if not e.w:isDestroyed() then e.w:destroy() end
end

local function clearAll()
  for key in pairs(entries) do dropEntry(key) end
end

local function place(e, lift, offsetX, tw, th)
  local cx, cy = L.centre(tw, th, spriteSize())
  local key = (cx + offsetX) .. ',' .. (cy - lift)
  if e.place ~= key then
    e.place = key
    e.w:setMarginLeft(cx + offsetX)
    e.w:setMarginTop(cy - lift)
  end
end

local function ensure(key, style, pos, kind)
  local e = entries[key]
  if e and L.posKey(e.pos) ~= L.posKey(pos) then
    detach(e)
    e.pos = { x = pos.x, y = pos.y, z = pos.z }
    e.place = nil
  end
  if not e then
    seq = seq + 1
    local w = g_ui.createWidget(style)
    w:setId('placeMark' .. seq)
    e = { w = w, pos = { x = pos.x, y = pos.y, z = pos.z }, kind = kind }
    entries[key] = e
    local sz = L.sizes(mobile())
    if style == 'PlaceMarkGlyph' then
      w:resize(sz.mark, sz.mark)
      w:setImageClip(L.clip(kind))
      w:setImageColor(L.KINDS[kind].color)
    else
      w:setHeight(sz.labelHeight)
    end
  end
  return e
end

local function drawLabel(l, tw, th, keep)
  local key = 'l:' .. L.posKey(l.pos)
  local e = ensure(key, 'PlaceMarkLabel', l.pos, 'label')
  local text = L.labelText(l, lang())
  if e.text ~= text then
    e.text = text
    e.w:setText(text)
    e.w:resize(e.w:getTextSize().width + L.sizes(mobile()).pad, e.w:getHeight())
    e.place = nil
  end
  place(e, math.floor(th * 0.75 + 0.5), 0, tw, th)
  attach(e)
  keep[key] = true
end

local function drawMark(key, kind, pos, isNpc, tw, th, keep)
  local e = ensure(key, 'PlaceMarkGlyph', pos, kind)
  if e.kind ~= kind then
    e.kind = kind
    e.w:setImageClip(L.clip(kind))
    e.w:setImageColor(L.KINDS[kind].color)
  end
  -- an NPC's mark sits over the head, a little left of the middle so the quest marks of game_mapmarkers stay free
  place(e, L.markLift(kind, th, isNpc), isNpc and -math.floor(tw * 0.3) or 0, tw, th)
  attach(e)
  keep[key] = true
end

-- the objects of the tiles in view (by client id), looked up every SCAN_MS
local function scanObjects(ppos, r)
  objectCache = {}
  if not next(state.objects) and not next(pointIdx) then return end
  for dy = -r.top, r.bottom do
    for dx = -r.left, r.right do
      local pos = { x = ppos.x + dx, y = ppos.y + dy, z = ppos.z }
      local kind = pointIdx[L.posKey(pos)]
      if not kind and next(state.objects) then
        local tile = g_map.getTile(pos)
        if tile then
          local ids = {}
          for _, item in ipairs(tile:getItems() or {}) do ids[#ids + 1] = item:getId() end
          kind = L.objectKind(state, ids, pos, nil)
        end
      end
      if kind then objectCache[L.posKey(pos)] = { pos = pos, kind = kind } end
    end
  end
end

local function tick()
  if not g_game.isOnline() or not on then return end
  local ppos = playerPos()
  if not ppos then return end
  local r = range()
  local tw, th = tileSize()
  local keep = {}
  for _, l in ipairs(L.visibleLabels(state.labels, ppos, r, L.MAX_LABELS)) do
    drawLabel(l, tw, th, keep)
  end
  local marks = 0
  for _, c in ipairs(g_map.getSpectators(ppos, false) or {}) do
    if marks >= L.MAX_MARKS then break end
    if c:isNpc() then
      local kind = L.npcKind(state, c:getName())
      local pos = c:getPosition()
      if kind and L.inRange(pos, ppos, r) then
        drawMark('n:' .. c:getId(), kind, pos, true, tw, th, keep)
        marks = marks + 1
      end
    end
  end
  local t = g_clock.millis()
  if t - lastScan >= L.SCAN_MS then
    lastScan = t
    scanObjects(ppos, r)
  end
  for key, o in pairs(objectCache) do
    if marks >= L.MAX_MARKS then break end
    if L.inRange(o.pos, ppos, r) then
      drawMark('o:' .. key, o.kind, o.pos, false, tw, th, keep)
      marks = marks + 1
    end
  end
  for key in pairs(entries) do
    if not keep[key] then dropEntry(key) end
  end
end

local function send(msg)
  local protocol = g_game.getProtocolGame()
  if protocol and g_game.isOnline() then
    protocol:sendExtendedOpcode(L.OPCODE, json.encode(msg))
  end
end

-- the edge of the protection zone (O1256): always on, whatever the option says
local function pzTick()
  if not g_game.isOnline() then return end
  local ppos = playerPos()
  if not ppos then return end
  PzBorder.tick(ppos, { range = range(), tilePx = tileSize(), spriteSize = spriteSize(), send = send })
end

local function option()
  local s = modules.client_settings
  local opts = s and s.GameOptions
  if not opts or not opts.getDataSet then return nil end
  local ok, data = pcall(opts.getDataSet, opts, L.OPTION)
  if not ok or type(data) ~= 'table' then return nil end
  return data.value
end

local function setOn(value)
  on = L.isOn(value)
  if not on then clearAll() end
  send(L.hello(on))
end

-- called by the settings module (dataset.lua, base patch 0234) when "Place labels and marks" changes
function onOptionChange(value)
  safe('option', setOn)(value)
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  if msg.action == 'pz' then return PzBorder.onAnswer(msg.data) end
  if msg.action ~= 'marks' then return end
  state = L.parse(msg.data)
  pointIdx = L.pointIndex(state)
  lastScan = 0
  clearAll()
end

local function onGameStart()
  clearAll()
  PzBorder.reset()
  state = L.parse(nil)
  pointIdx = {}
  on = L.isOn(option())
  send(L.hello(on))
end

local function onGameEnd()
  clearAll()
  PzBorder.reset()
  objectCache = {}
end

-- for other modules and the terminal
function getMarks()
  local out = {}
  for key, e in pairs(entries) do
    out[#out + 1] = { key = key, kind = e.kind, pos = e.pos, text = e.text, attached = e.tile ~= nil }
  end
  table.sort(out, function(a, b) return a.key < b.key end)
  return out
end

function getState()
  return state
end

function init()
  g_ui.importStyle('placemarks')
  overlayApi = type(Tile) == 'table' and Tile.addOverlayWidget ~= nil and Tile.hasOverlayWidget ~= nil
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  handlers.opcode = safe('opcode', onMessage)
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(L.OPCODE, handlers.opcode)
  events.tick = cycleEvent(safe('tick', tick), L.TICK_MS)
  events.pz = cycleEvent(safe('pz', pzTick), PzBorderLogic.TICK_MS)
  if ChaosLocale and ChaosLocale.watch then
    ChaosLocale.watch('placemarks', function() for _, e in pairs(entries) do e.text = nil end end)
  end
  if g_game.isOnline() then addEvent(onGameStart) end
end

function terminate()
  for k, e in pairs(events) do
    removeEvent(e)
    events[k] = nil
  end
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, L.OPCODE)
  clearAll()
  PzBorder.reset()
  handlers = {}
end
