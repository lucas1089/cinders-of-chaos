-- Boss trophies (O932, server trophies.lua): the Trophies tab of the Hideout window. TrophiesPanel goes into
-- game_hideout's trophies widget (trophyPage()); the tab asks the server for the state (registerTrophies). The server
-- talks on extended opcode 182 (JSON, joined by registerExtendedJSONOpcode):
--   client -> server  open | fuse {id} | dedicate {id}
--   server -> client  state {rows, grades, copies, gold, won, fused}, result {ok, text}
-- The server checks everything again; the tab only picks. Pure parts: trophiesview.lua (trophiesview_test.lua).

local OPCODE = 182

local panel
local state
local rows = {}
local enabled = false -- true once the server sends hello or state (trophies_config.lua enabled; off in beta S2)
local handlers = {}

local V = TrophiesView

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function safe(what, fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then g_logger.warning('[trophies] ' .. what .. ': ' .. tostring(err)) end
  end
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol and g_game.isOnline() then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

-- a view text {pattern, args...} through tr(); '%s' alone passes a server text as it is
local function text(t)
  if type(t) ~= 'table' then return '' end
  if t[1] == '%s' then return tostring(t[2] or '') end
  local args = {}
  for i = 2, #t do
    local a = t[i]
    if type(a) == 'string' and a:find('%a%a') then a = tr(a) end
    args[#args + 1] = a
  end
  return tr(t[1], (table.unpack or unpack)(args))
end

local function render()
  if not alive(panel) then return end
  panel.rowList:destroyChildren()
  local copies = V.copies(state)
  for _, r in ipairs(rows) do
    local w = g_ui.createWidget('TrophyRow', panel.rowList)
    w.icon:setItemId(r.look)
    w.name:setText(text(V.nameLine(r)))
    w.counts:setText(text(V.countsLine(r)))
    local line, color = V.shownLine(r)
    w.shown:setText(text(line))
    w.shown:setColor(color)
    local fg = V.fusePick(r, copies)
    w.fuseButton:setText(text(V.fuseLabel(r, copies)))
    w.fuseButton:setEnabled(fg ~= nil)
    w.fuseButton.onClick = function()
      if fg then send('fuse', V.payload(r, fg)) end
    end
    local dg = V.dedicatePick(r)
    w.giveButton:setText(text(V.dedicateLabel(r)))
    w.giveButton:setEnabled(dg ~= nil)
    w.giveButton.onClick = function()
      if dg then send('dedicate', V.payload(r, dg)) end
    end
  end
  panel.listInfo:setText(text(V.emptyLine(state, rows)))
  panel.totals:setText(state and text(V.totals(state)) or '')
end

local function setEnabled(on)
  enabled = on == true
  local h = modules.game_hideout
  if h and h.setTrophiesVisible then pcall(h.setTrophiesVisible, enabled) end
end

local function onShow()
  if enabled then send('open') end
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  if msg.action == 'hello' then
    setEnabled(true)
    return
  end
  if type(msg.data) ~= 'table' then return end
  if msg.action == 'state' then
    setEnabled(true)
    state = msg.data
    rows = V.rows(state)
    render()
  elseif msg.action == 'result' and alive(panel) then
    local line, color = V.result(msg.data)
    panel.result:setText(text(line))
    panel.result:setColor(color)
  end
end

local function clearState()
  state, rows = nil, {}
end

local function onGameEnd()
  clearState()
  setEnabled(false)
end

function init()
  local h = modules.game_hideout
  local page = h and h.trophyPage and h.trophyPage()
  local ok, ui = false, 'no Hideout window (game_hideout)'
  if page then
    g_ui.importStyle('trophies')
    ok, ui = pcall(g_ui.createWidget, 'TrophiesPanel', page)
  end
  if ok and ui then
    panel = ui
    h.registerTrophies(onShow)
    setEnabled(false)
    render()
  else
    g_logger.warning('[trophies] tab not loaded: ' .. tostring(ui))
  end
  handlers.game = { onGameStart = safe('start', clearState), onGameEnd = safe('end', onGameEnd) }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
end

function terminate()
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  local h = modules.game_hideout
  if h and h.unregisterTrophies then pcall(h.unregisterTrophies, onShow) end
  if alive(panel) then panel:destroy() end
  panel = nil
  onGameEnd()
  handlers = {}
end
