-- Campaign waypoints (O965): the zones a character opened in the campaign world, travel to the least full copy of one
-- (server campaign.lua). The server opens the window when the character steps on a city waypoint stone; nothing in the
-- menu opens it. Extended opcode 131 (JSON, joined by registerExtendedJSONOpcode):
--   client -> server  go {z} | inst {z} (the instance list) | instgo {z, c} or {z, m = "fewest" | "most"}
--   server -> client  map {lv, here, acts, zones, cities} (O1210: the whole world, just before the list)
--                     | list {city, skip, rows = [{z, n, a, lo, hi, s, c}]} | inst {z, n, rows = [{c, n, cap, lv, here}]}
--                     | msg {text, ok}
-- The window fills the screen (owner 2026-12-28): the world map with a pin a place, the list by act with its filters, the
-- bar of the chosen destination with its instances. The instance picker opens at a zone's entrance (the server offers it
-- when more than one instance is open).
-- Pure parts: campaignview.lua (campaignview_test.lua).

local OPCODE = 131

local window
local map                         -- the server's world map (O1210), nil from a server from before
local list                        -- the server's open waypoints
local model                       -- CampaignView.build(map, list)
local selected                    -- the id of the chosen destination
local actKey, band                -- the filters: an act key, a level band; nil is all
local instWindow
local inst
local handlers = {}

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function safe(what, fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then g_logger.warning('[campaign] ' .. what .. ': ' .. tostring(err)) end
  end
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol and g_game.isOnline() then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

-- a view text {pattern, args...} through tr(); the arguments are names of the world's data, shown as they are
local function text(t)
  if type(t) ~= 'table' then return '' end
  return tr(t[1], (table.unpack or unpack)(t, 2))
end

-- ---------------------------------------------------------------- the world map window (O1210)
local world                       -- waymap_data.lua: the size of the picture, the place and the icon of every zone and city
local zoomNow, panX, panY = 1, 0, 0
local dragFrom
local rowsById = {}               -- [entry id] = its row of the list
local places = {}                 -- what stands on the map: {w = pin, label, x, y, e = entry or nil, city, size}
local continents = {}
local marker
local fillCombos = false          -- guard: filling a combo box fires its change event
local instAsked, instEvent, instAt = nil, nil, 0
local INST_GAP = 650              -- the server takes one instance question each 500 ms

local function cell(widget, i, size)
  widget:setImageClip({ x = (i % 16) * size, y = math.floor(i / 16) * size, width = size, height = size })
end

local function iconOf(e)
  local p = world.places[e.pin]
  if not e.open then return world.lock end
  return p and p.i or world.city
end

local function nameOf(e)
  local name, translate = CampaignView.name(e)
  return translate and tr(name) or name
end

local function plateOf(p, hover)
  local e = p.e
  if e and selected == e.id then return 2 end
  if p.city then return hover and 4 or 3 end
  if e and not e.open then return 5 end
  return hover and 1 or 0
end

local function drawPlate(p, hover)
  p.w:setImageClip({ x = plateOf(p, hover) * 56, y = 0, width = 56, height = 56 })
end

local function moveCanvas()
  local V, map = CampaignView, window.map
  panX = V.clampPan(panX, world.w * zoomNow, map:getWidth())
  panY = V.clampPan(panY, world.h * zoomNow, map:getHeight())
  local canvas = map.canvas
  canvas:setMarginLeft(panX)
  canvas:setMarginTop(panY)
end

-- the pins, the names that fit and the marker at the zoom of now
local function layoutMap()
  if not alive(window) or not world then return end
  local V, map = CampaignView, window.map
  local canvas = map.canvas
  canvas:setSize({ width = math.floor(world.w * zoomNow), height = math.floor(world.h * zoomNow) })
  local scale = V.pinScale(zoomNow)
  local size, icon = math.floor(56 * scale), math.floor(32 * scale)
  local items, shown = {}, {}
  for _, p in ipairs(places) do
    local e = p.e
    local vis = not e or V.passes(model, e, actKey, band)
    p.w:setVisible(vis)
    p.label:setVisible(false)
    if vis then
      local x, y = math.floor(p.x * zoomNow), math.floor(p.y * zoomNow)
      p.w:setSize({ width = size, height = size })
      p.w:setMarginLeft(x - math.floor(size / 2))
      p.w:setMarginTop(y - math.floor(size / 2))
      p.w.icon:setSize({ width = icon, height = icon })
      drawPlate(p, false)
      local prio = e and selected == e.id and 0 or p.here and 1 or p.city and 2 or e and e.open and 3 or 4
      local s = p.label:getSize()
      items[#items + 1] = { x = x, y = y, r = math.floor(size * 0.42), w = s.width, h = s.height, p = prio }
      shown[#shown + 1] = p
    end
  end
  -- the continent names stand first: no place name is written over them
  local titles = {}
  for i, c in ipairs(continents) do
    local s = c.w:getSize()
    local x = math.floor(c.x * zoomNow - s.width / 2)
    local y = math.max(0, math.floor(c.y * zoomNow - s.height / 2))
    c.w:setMarginLeft(x)
    c.w:setMarginTop(y)
    titles[i] = { x, y, x + s.width, y + s.height }
  end
  for i, at in ipairs(V.labels(items, canvas:getWidth(), canvas:getHeight(), titles)) do
    if at then
      local label = shown[i].label
      label:setMarginLeft(at.x)
      label:setMarginTop(at.y)
      label:setVisible(true)
    end
  end
  local spot = model and model.here and world.places[model.here]
  marker:setVisible(spot ~= nil)
  if spot then
    marker:setMarginLeft(math.floor(spot.x * zoomNow) - 12)
    marker:setMarginTop(math.floor(spot.y * zoomNow - size * 0.42) - 20)
    marker:raise()
  end
  moveCanvas()
end

local function fitZoom()
  return CampaignView.fit(world.w, world.h, window.map:getWidth(), window.map:getHeight())
end

-- zoom to z with the view point cx, cy kept in place (the middle when not given)
local function zoomTo(z, cx, cy)
  local V, map = CampaignView, window.map
  z = V.clampZoom(z, fitZoom())
  cx, cy = cx or map:getWidth() / 2, cy or map:getHeight() / 2
  panX, panY = V.zoomPan(panX, zoomNow, z, cx), V.zoomPan(panY, zoomNow, z, cy)
  zoomNow = z
  layoutMap()
end

function zoom(dir, cx, cy)
  if not alive(window) or not world then return end
  zoomTo(dir > 0 and zoomNow * CampaignView.STEP or zoomNow / CampaignView.STEP, cx, cy)
end

function toWorld()
  if alive(window) and world then zoomTo(fitZoom()) end
end

local function centreOn(pin, z)
  local spot = world and world.places[pin]
  if not spot then return end
  zoomNow = CampaignView.clampZoom(z or zoomNow, fitZoom())
  panX = CampaignView.centre(spot.x, zoomNow, window.map:getWidth())
  panY = CampaignView.centre(spot.y, zoomNow, window.map:getHeight())
  layoutMap()
end

function toMine()
  if alive(window) and model and model.here then centreOn(model.here, math.max(zoomNow, 1)) end
end

-- is a place of the map outside the view (a row was clicked for a zone off the screen)
local function hidden(pin)
  local spot = world.places[pin]
  if not spot then return false end
  local x, y = panX + spot.x * zoomNow, panY + spot.y * zoomNow
  return x < 30 or y < 30 or x > window.map:getWidth() - 30 or y > window.map:getHeight() - 60
end

-- ---------------------------------------------------------------- the bar of the chosen destination
local function fillInstances(data)
  local combo = window.instCombo
  fillCombos = true
  combo:clearOptions()
  for _, o in ipairs(CampaignView.instanceOptions(data)) do
    local args = { o.text[1] }
    for i = 2, #o.text do args[i] = type(o.text[i]) == 'string' and tr(o.text[i]) or o.text[i] end
    combo:addOption(text(args), o.c)
  end
  fillCombos = false
end

local function askInstances(id)
  instAsked = id
  if instEvent then return end
  instEvent = scheduleEvent(function()
    instEvent = nil
    if instAsked and alive(window) and window:isVisible() then
      instAt = g_clock.millis()
      send('inst', { z = instAsked })
    end
  end, math.max(1, instAt + INST_GAP - g_clock.millis()))
end

local function renderBar()
  local V = CampaignView
  local e = model and selected and V.find(model, selected)
  local travels = e ~= nil and e.open
  local instances = travels and not e.city
  window.travel:setEnabled(travels)
  window.instCombo:setVisible(instances)
  window.instLabel:setVisible(instances)
  window.barIcon:setVisible(e ~= nil)
  window.barName:setText(e and nameOf(e) or tr('Pick a destination'))
  local line = ''
  if e then
    cell(window.barIcon, iconOf(e), 32)
    for _, a in ipairs(model.acts) do
      if a.key == e.act then line = a.text end
    end
    local level = V.long(e)
    if level then line = (line ~= '' and line .. ', ' or '') .. text(level) end
    if not e.open then line = tr('%s. Walk into its start area to open it.', line) end
  end
  window.barLine:setText(line)
end

function choose(id, move)
  if not model or not alive(window) then return end
  selected = id
  local e = id and CampaignView.find(model, id)
  for key, row in pairs(rowsById) do row:setOn(key == id) end
  fillInstances(nil)
  instAsked = nil
  if e and e.open and not e.city then askInstances(id) end
  renderBar()
  if move and e and hidden(e.pin) then centreOn(e.pin) else layoutMap() end
  if not move and rowsById[id] then window.zoneList:ensureChildVisible(rowsById[id]) end
end

function travel()
  local e = model and selected and CampaignView.find(model, selected)
  if not e or not e.open then return end
  local option = window.instCombo:isVisible() and window.instCombo:getCurrentOption() or nil
  if option and option.data ~= nil then
    send('instgo', { z = e.id, c = option.data })
  else
    send('go', { z = e.id })
  end
end

-- ---------------------------------------------------------------- the list and the pins
local function renderList()
  local V = CampaignView
  local box = window.zoneList
  box:destroyChildren()
  rowsById = {}
  local lines = V.lines(model, actKey, band)
  for _, l in ipairs(lines) do
    if l.kind == 'act' then
      g_ui.createWidget('CampaignActRow', box).name:setText(l.text)
    else
      local e = l.e
      local row = g_ui.createWidget('CampaignZoneRow', box)
      rowsById[e.id] = row
      cell(row.icon, iconOf(e), 32)
      row.name:setText(nameOf(e))
      if not e.open then row.name:setColor(V.COLOR_LOCKED) end
      row.level:setText(text(V.short(e)))
      row.mark:setText(text(V.mark(e)))
      if e.here then row.mark:setColor(V.COLOR_HERE) elseif e.boss then row.mark:setColor(V.COLOR_BOSS) end
      if e.skip then row:setTooltip(tr('Open to this character because your account finished the campaign')) end
      row:setOn(e.id == selected)
      row.onClick = function() choose(e.id, true) end
      row.onDoubleClick = function() choose(e.id, true) travel() return true end
    end
  end
  local empty = V.emptyLine(model, lines)
  window.emptyHint:setVisible(empty ~= nil)
  window.emptyHint:setText(empty and text(empty) or '')
end

local function renderPins()
  local V, canvas = CampaignView, window.map.canvas
  canvas:destroyChildren()
  places, continents = {}, {}
  local core = rawget(_G, 'ChaosLocaleCore')
  for _, c in ipairs(world.continents) do
    local w = g_ui.createWidget('CampaignContinentLabel', canvas)
    local name = tr(V.CONTINENTS[c.id] or c.id)
    w:setText(V.spaced(core and core.upper and core.upper(name) or name:upper()))
    continents[#continents + 1] = { w = w, x = c.x, y = c.y }
  end
  local function pin(spot, e, name, level)
    local w = g_ui.createWidget('CampaignPin', canvas)
    local label = g_ui.createWidget('CampaignPinLabel', canvas)
    local p = { w = w, label = label, x = spot.x, y = spot.y, e = e, city = spot.city, here = e and e.here }
    cell(w.icon, e and iconOf(e) or spot.i, 32)
    local lines = {}
    if name then lines[#lines + 1] = name end
    if level then lines[#lines + 1] = level end
    label:setText(table.concat(lines, '\n'))
    if e and not e.open then label:setColor(V.COLOR_LOCKED_MAP) elseif spot.city then label:setColor(V.COLOR_CITY) end
    local tip = e and nameOf(e) or name or ''
    w:setTooltip(level and tip .. '\n' .. level or tip)
    w.onHoverChange = function(_, hovered) drawPlate(p, hovered) end
    if e then
      w.onClick = function() choose(e.id) end
      w.onDoubleClick = function() choose(e.id) travel() return true end
    end
    places[#places + 1] = p
  end
  local used = {}
  for _, e in ipairs(model.entries) do
    local spot = world.places[e.pin]
    if spot then
      used[e.pin] = true
      local short = V.short(e)
      pin(spot, e, e.name, short and text(short))
    end
  end
  for _, c in ipairs(type(map) == 'table' and type(map.cities) == 'table' and map.cities or {}) do
    local spot = type(c) == 'table' and world.places[c.c]
    if spot and not used[c.c] and type(c.n) == 'string' then pin(spot, nil, c.n) end
  end
  marker = g_ui.createWidget('UIWidget', canvas)
  marker:setPhantom(true)
  marker:setImageSource('/images/waymap/here')
  marker:setSize({ width = 24, height = 20 })
  marker:addAnchor(AnchorTop, 'parent', AnchorTop)
  marker:addAnchor(AnchorLeft, 'parent', AnchorLeft)
end

local function renderFilters()
  local V = CampaignView
  fillCombos = true
  local acts, levels = window.actCombo, window.levelCombo
  acts:clearOptions()
  acts:addOption(tr('All acts'), nil)
  local known = false
  for _, a in ipairs(model.acts) do
    if a.key ~= 'city' then
      acts:addOption(a.text, a.key)
      known = known or a.key == actKey
    end
  end
  if not known then actKey = nil end
  if actKey then acts:setCurrentOptionByData(actKey, true) end
  levels:clearOptions()
  for _, b in ipairs(V.BANDS) do
    if b.key ~= 'mine' or model.lv then levels:addOption(text(V.bandText(b)), b.key) end
  end
  if band then levels:setCurrentOptionByData(band, true) end
  fillCombos = false
end

local function render()
  if not alive(window) or not world then return end
  local V = CampaignView
  model = V.build(map, list)
  if not (selected and V.find(model, selected)) then selected = nil end
  window.foundCount:setText(string.format('%d / %d', model.open, model.total))
  window.foundBar:setPercent(model.total > 0 and math.floor(model.open * 100 / model.total) or 0)
  local skip = V.skipLine(list)
  window.skipLabel:setText(skip and text(skip) or '')
  window.skipLabel:setHeight(skip and 34 or 0)
  local spot = model.here and world.places[model.here]
  local where = spot and tr(V.CONTINENTS[spot.c] or spot.c) or nil
  if model.lv then where = (where and where .. ', ' or '') .. text({ 'Lv. %d', model.lv }) end
  window.whereBox:setVisible(where ~= nil)
  window.whereBox.text:setText(where or '')
  window.whereBox:setWidth(window.whereBox.text:getWidth() + 20)
  window.mineButton:setEnabled(spot ~= nil)
  renderFilters()
  renderPins()
  renderList()
  renderBar()
  layoutMap()
end

local function onFilter()
  if fillCombos or not model then return end
  local a, l = window.actCombo:getCurrentOption(), window.levelCombo:getCurrentOption()
  actKey, band = a and a.data or nil, l and l.data or nil
  renderList()
  layoutMap()
end

local function setupMap()
  local m = window.map
  m.onDragEnter = function(_, pos)
    dragFrom = { x = pos.x, y = pos.y, px = panX, py = panY }
    return true
  end
  m.onDragMove = function(_, pos)
    if not dragFrom then return false end
    panX, panY = dragFrom.px + pos.x - dragFrom.x, dragFrom.py + pos.y - dragFrom.y
    moveCanvas()
    return true
  end
  m.onDragLeave = function() dragFrom = nil return true end
  m.onMouseWheel = function(w, pos, dir)
    local r = w:getRect()
    zoom(dir == MouseWheelUp and 1 or -1, pos.x - r.x, pos.y - r.y)
    return true
  end
  -- the game window changed size: the whole world stays whole, any other view keeps its place
  m.onGeometryChange = function(_, old, new)
    if not model or not window:isVisible() or (old.width == new.width and old.height == new.height) then return end
    addEvent(function()
      if alive(window) and window:isVisible() and model then zoomTo(zoomNow <= 0.0001 and 1 or zoomNow) end
    end)
  end
  window.actCombo.onOptionChange = safe('act filter', onFilter)
  window.levelCombo.onOptionChange = safe('level filter', onFilter)
end

local function renderInstances()
  if not alive(instWindow) or not inst then return end
  local V = CampaignView
  instWindow:setText(text(V.instanceTitle(inst)))
  local box = instWindow.instList
  box:destroyChildren()
  local zone = inst.z
  for _, r in ipairs(V.instanceRows(inst)) do
    local row = g_ui.createWidget('CampaignInstanceRow', box)
    row.name:setText(text(r.name))
    row.crowd:setText(text(r.crowd))
    row.crowd:setColor(r.colour)
    local c = r.c
    row.go:setEnabled(not r.here)
    row.go:setText(r.here and tr('Here') or tr('Go'))
    row.go.onClick = function() send('instgo', { z = zone, c = c }) end
  end
  instWindow.fewest.onClick = function() send('instgo', { z = zone, m = 'fewest' }) end
  instWindow.most.onClick = function() send('instgo', { z = zone, m = 'most' }) end
  instWindow.messageLabel:setText('')
  instWindow:show()
  instWindow:raise()
  instWindow:focus()
end

function hideInstances()
  if alive(instWindow) then instWindow:hide() end
end

function show()
  if not alive(window) or not model then return end
  local fresh = not window:isVisible()
  window:show()
  window:raise()
  window:focus()
  if not fresh then return end
  -- the map has its size one layout after the window shows
  addEvent(safe('open', function()
    if not alive(window) or not window:isVisible() or not model then return end
    zoomNow = fitZoom()
    panX, panY = 0, 0
    choose(CampaignView.default(model))
  end))
end

function hide()
  if alive(window) then window:hide() end
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or nil
  if msg.action == 'map' then
    map = data
  elseif msg.action == 'list' then
    list = data
    if alive(window) then window.messageLabel:setText('') end
    render()
    show()
  elseif msg.action == 'inst' then
    -- the answer to the bar's own question fills its combo box; any other one is the picker at a zone's entrance
    if data and instAsked and data.z == instAsked and alive(window) and window:isVisible() then
      instAsked = nil
      return fillInstances(data)
    end
    inst = data
    renderInstances()
  elseif msg.action == 'msg' then
    local t, colour = CampaignView.message(data)
    if t then
      for _, w in ipairs({ window, instWindow }) do
        if alive(w) and w:isVisible() then
          w.messageLabel:setText(t)
          w.messageLabel:setColor(colour)
        end
      end
      if data.ok then hide(); hideInstances() end
    end
  end
end

local function onGameEnd()
  hide()
  hideInstances()
  map, list, model, selected, inst = nil, nil, nil, nil, nil
  actKey, band = nil, nil
end

function init()
  local ok, ui = pcall(g_ui.displayUI, 'campaign')
  if ok and ui then
    window = ui
    window:hide()
    world = CampaignWaymap
    setupMap()
  else
    g_logger.warning('[campaign] window not loaded: ' .. tostring(ui))
  end
  local okI, uiI = pcall(g_ui.displayUI, 'campaigninstances')
  if okI and uiI then
    instWindow = uiI
    instWindow:hide()
  else
    g_logger.warning('[campaign] instance window not loaded: ' .. tostring(uiI))
  end
  handlers.game = { onGameEnd = safe('end', onGameEnd) }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
  -- a language switch in game: the texts and their widths again
  local L = rawget(_G, 'ChaosLocale')
  if L and L.watch then L.watch('game_campaign', safe('language', function() if model then render() end end)) end
end

function terminate()
  local L = rawget(_G, 'ChaosLocale')
  if L and L.watch then L.watch('game_campaign', nil) end
  if instEvent then removeEvent(instEvent) instEvent = nil end
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  if alive(window) then window:destroy() end
  if alive(instWindow) then instWindow:destroy() end
  window, map, list, model, instWindow, inst = nil, nil, nil, nil, nil, nil
  handlers = {}
end
