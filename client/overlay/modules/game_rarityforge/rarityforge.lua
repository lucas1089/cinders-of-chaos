-- Rarity Forge (O931, server rarityforge.lua): a page of the Crafting window. RarityForgePanel goes into game_crafting's
-- rarityPage (craftPage('rarity')); the page's tab asks the server for the state (registerPage onShow). The server talks
-- on extended opcode 180 (JSON, joined by registerExtendedJSONOpcode):
--   client -> server  open | forge {slot}
--   server -> client  state {rows, gold, level, minLevel, chance, n, made, divine}, result {ok, text}
-- The server checks everything again and rolls the Divine step; the page shows its numbers. Pure parts:
-- rarityforgeview.lua (rarityforgeview_test.lua).

local OPCODE = 180

local window
local rows = {}
local state
local selected
local enabled = false -- true once the server sends hello or state (rarityforge_config.lua enabled; off in beta S2)
local handlers = {}

local V = RarityForgeView

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function safe(what, fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then g_logger.warning('[rarityforge] ' .. what .. ': ' .. tostring(err)) end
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

local function setLine(w, line, color)
  w:setText(text(line))
  if color then w:setColor(color) end
end

local function renderDetail()
  if not alive(window) then return end
  local row = V.rowOf(rows, selected)
  window.itemSlot:setItemId(row and row.cid or 0)
  window.stepHead:setText(row and text(V.stepLine(row)) or '')
  window.itemName:setText(row and row.name or '')
  setLine(window.goldLine, V.goldLine(row))
  setLine(window.essenceLine, V.essenceLine(row))
  setLine(window.chanceLine, V.chanceLine(row))
  setLine(window.pityLine, V.pityLine(row))
  setLine(window.tokenLine, V.tokenLine(row))
  setLine(window.status, V.statusLine(row))
  window.forgeButton:setEnabled(V.canForge(row))
end

local function renderList()
  if not alive(window) then return end
  window.itemList:destroyChildren()
  for _, r in ipairs(rows) do
    local w = g_ui.createWidget('RarityForgeRow', window.itemList)
    w.icon:setItemId(r.cid)
    w.name:setText(text(V.rowLine(r)))
    if r.slot == selected then w:setChecked(true) end
    local slot = r.slot
    w.onClick = function()
      selected = slot
      renderList()
      renderDetail()
    end
  end
  if not state then
    window.listInfo:setText(tr('Loading...'))
  elseif #rows == 0 then
    window.listInfo:setText(tr('Wear a piece of rolled gear to forge it.'))
  else
    window.listInfo:setText('')
  end
  window.rule:setText(text(V.divineRule(state)) .. '\n' .. text(V.totals(state)))
end

function forge()
  local row = V.rowOf(rows, selected)
  if not V.canForge(row) then return end
  window.forgeButton:setEnabled(false)
  send('forge', V.payload(row))
end

local function host()
  return modules.game_crafting
end

local function setEnabled(on)
  enabled = on == true
  local h = host()
  if h and h.setPageVisible then pcall(h.setPageVisible, 'rarity', enabled) end
end

local function isOpen()
  local h = host()
  return alive(window) and h ~= nil and h.isCraftingOpen ~= nil and h.isCraftingOpen('rarity')
end

function show()
  local h = host()
  if not enabled or not alive(window) or not h then return end
  h.openCrafting('rarity')
end

function hide()
  local h = host()
  if isOpen() then h.hideCrafting() end
end

function toggle()
  if not alive(window) then return end
  if isOpen() then hide() else show() end
end

local pageHooks = { onShow = function() if enabled then send('open') end end }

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
    if not V.rowOf(rows, selected) then selected = rows[1] and rows[1].slot or nil end
    renderList()
    renderDetail()
  elseif msg.action == 'result' and alive(window) then
    local line, color = V.result(msg.data)
    setLine(window.status, line, color)
  end
end

local function clearState()
  state, rows, selected = nil, {}, nil
end

local function onGameEnd()
  clearState()
  setEnabled(false)
end

function init()
  local h = host()
  local page = h and h.craftPage and h.craftPage('rarity')
  local ok, ui = false, 'no Crafting window (game_crafting)'
  if page then
    g_ui.importStyle('rarityforge')
    ok, ui = pcall(g_ui.createWidget, 'RarityForgePanel', page)
  end
  if ok and ui then
    window = ui
    h.registerPage('rarity', pageHooks)
    setEnabled(false)
    renderDetail()
  else
    g_logger.warning('[rarityforge] window not loaded: ' .. tostring(ui))
  end
  handlers.game = { onGameStart = safe('start', clearState), onGameEnd = safe('end', onGameEnd) }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
end

function terminate()
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  local h = host()
  if h and h.unregisterPage then pcall(h.unregisterPage, 'rarity', pageHooks) end
  if alive(window) then window:destroy() end
  window = nil
  onGameEnd()
  handlers = {}
end
