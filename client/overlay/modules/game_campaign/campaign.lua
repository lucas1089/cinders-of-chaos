-- Campaign waypoints (O965): the zones a character opened in the campaign world, travel to the least full copy of one
-- (server campaign.lua). The server opens the window when the character steps on a city waypoint stone; nothing in the
-- menu opens it. Extended opcode 131 (JSON, joined by registerExtendedJSONOpcode):
--   client -> server  go {z} | inst {z} (the instance list) | instgo {z, c} or {z, m = "fewest" | "most"}
--   server -> client  list {city, skip, rows = [{z, n, a, lo, hi, s}]} | inst {z, n, rows = [{c, n, cap, lv, here}]}
--                     | msg {text, ok}
-- The instance picker opens at a zone's entrance (the server offers it when more than one instance is open) or from a
-- zone row of the waypoint window.
-- Pure parts: campaignview.lua (campaignview_test.lua).

local OPCODE = 131

local window
local list
local tab -- O1052: the waypoint tab shown ('journey' or 'reaches')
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

local function render()
  if not alive(window) then return end
  local V = CampaignView
  window:setText(text(V.title(list)))
  -- O1052: the tabs (The Journey, The Reaches); one tab alone shows no bar
  tab = V.pickTab(list, tab)
  local bar = window.tabBar
  bar:destroyChildren()
  local tabs = V.tabs(list)
  bar:setVisible(#tabs > 1)
  for _, t in ipairs(tabs) do
    local b = g_ui.createWidget('CampaignTab', bar)
    b:setText(tr(t.text))
    b:setChecked(t.key == tab)
    local key = t.key
    b.onClick = function() tab = key render() end
  end
  window.listPanel:setMarginTop(#tabs > 1 and 34 or 0)
  local box = window.zoneList
  box:destroyChildren()
  for _, r in ipairs(V.rows(list, tab)) do
    if r.kind == 'act' then
      local row = g_ui.createWidget('CampaignActRow', box)
      row:setText(r.text)
      row:setColor(V.COLOR_ACT)
    else
      local row = g_ui.createWidget('CampaignZoneRow', box)
      row.name:setText(r.name)
      row.level:setText(text(r.level))
      if r.skip then
        row.name:setColor(V.COLOR_SKIP)
        row.go:setTooltip(tr('Open to this character because your account finished the campaign'))
      end
      local zone = r.z
      row.go.onClick = function() send('go', { z = zone }) end
      row.inst.onClick = function() send('inst', { z = zone }) end
    end
  end
  local empty = V.emptyLine(list, tab)
  window.emptyHint:setVisible(empty ~= nil)
  window.emptyHint:setText(empty and text(empty) or '')
  local skip = V.skipLine(list)
  window.skipLabel:setText(skip and text(skip) or '')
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
  if not alive(window) then return end
  window:show()
  window:raise()
  window:focus()
end

function hide()
  if alive(window) then window:hide() end
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or nil
  if msg.action == 'list' then
    list = data
    if alive(window) then window.messageLabel:setText('') end
    render()
    show()
  elseif msg.action == 'inst' then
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
  list, inst = nil, nil
end

function init()
  local ok, ui = pcall(g_ui.displayUI, 'campaign')
  if ok and ui then
    window = ui
    window:hide()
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
end

function terminate()
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  if alive(window) then window:destroy() end
  if alive(instWindow) then instWindow:destroy() end
  window, list, instWindow, inst = nil, nil, nil, nil
  handlers = {}
end
