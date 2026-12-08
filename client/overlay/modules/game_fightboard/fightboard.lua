-- Fight board (O928): a small movable panel that opens by itself in a raid, world boss or guild boss fight and ranks the
-- fighters by the damage they dealt to the fight's bosses: the top dealers with their share, the healing when the fight
-- counts it, and your own rank and share under them. The server counts (fightboard.lua) and sends at most one board a
-- second (JSON on extended opcode 150, joined by registerExtendedJSONOpcode):
--   server -> client  board {k, t, total, top, me, heal, of} | end {k} | on {on}
--   client -> server  set {on} | hello
-- Off: the board's menu or the DPS meter's menu ("Fight board in boss fights"); the choice is kept in g_settings node
-- 'chaosFightBoard' and on the server (no board is sent then). The close X hides it until the next fight. Rows and mini
-- buttons are the DPS meter's (game_dpsmeter). Pure parts: fightboardlogic.lua (fightboardlogic_test.lua).
local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

local L = FightBoardLogic
local OPCODE = 150
local NODE = 'chaosFightBoard'

local panel
local settings = L.sanitize(nil)
local board          -- the last board shown
local hiddenKey      -- the fight whose board the player closed (the next fight opens it again)
local lastAt = 0
local rowPool = {}
local staleEvent
local moveAttached = false

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function dm()
  if DpsMath then return DpsMath end
  return modules.game_dpsmeter and modules.game_dpsmeter.DpsMath
end

local function short(n)
  local m = dm()
  return m and m.short(n) or tostring(n)
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} })) end
end

local function saveSettings()
  pcall(g_settings.setNode, NODE, settings)
  pcall(g_settings.save)
end

local function hudMove()
  return rawget(_G, 'ChaosHudMove') or ChaosHudMove
end

function attachMove()
  if moveAttached or not alive(panel) then return end
  local hm = hudMove()
  if not hm then return end
  local st = hm.attach(panel, 'fightBoard', { handles = { panel.header },
    otui = '/modules/game_fightboard/fightboard', style = 'FightBoardPanel' })
  moveAttached = st ~= nil
end

local function rowAt(i)
  local row = rowPool[i]
  if not alive(row) then
    row = g_ui.createWidget('DpsBarRow', panel.rows)
    row.icon:setVisible(false)
    row.name:setMarginLeft(4)
    rowPool[i] = row
  end
  row:setVisible(true)
  return row
end

local function hideRowsFrom(i)
  for k = i, #rowPool do
    if alive(rowPool[k]) then rowPool[k]:setVisible(false) end
  end
end

local function hidePanel()
  if alive(panel) then panel:setVisible(false) end
end

local function draw()
  if not alive(panel) or not board then return end
  panel.header.title:setText(board.t)
  local topD = board.top[1] and board.top[1].d or 0
  local width = math.max(1, panel.rows:getWidth() - 20)
  for i, r in ipairs(board.top) do
    local row = rowAt(i)
    local mine = board.me and board.me.r == i
    row.name:setText(string.format('%d. %s', i, r.n))
    row.name:setColor(mine and kit('accent', '#ec8233') or kit('text.primary', '#f0e4d0'))
    row.value:setText(L.valueText(r, board.heal, short))
    row.fill:setMarginLeft(0)
    row.fill:setWidth(math.max(1, math.floor((width + 20) * L.barFrac(r.d, topD))))
    row.fill:setBackgroundColor(mine and kit('chart.spell', '#a8432a') or kit('chart.other', '#6b5e50'))
  end
  hideRowsFrom(#board.top + 1)
  local line = L.meLine(board, short)
  panel.me:setText(line and (tr('You') .. ' ' .. line) or tr('You have not hit the boss yet.'))
  panel.me:setVisible(not L.meShown(board))
  panel.footer:setText(tr('%d fighters', board.of))
end

local function show()
  if not alive(panel) then return end
  if not panel:isVisible() then
    panel:setVisible(true)
    panel:raise()
    attachMove()
  end
  draw()
end

function hide()
  -- the X: until the next fight
  hiddenKey = board and board.k or nil
  hidePanel()
end

local function onBoard(data)
  local b = L.clean(data)
  if not b or not settings.on then return end
  board = b
  lastAt = g_clock.millis()
  if hiddenKey == b.k then return end
  hiddenKey = nil
  show()
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'board' then
    onBoard(data)
  elseif msg.action == 'end' then
    if not data.k or (board and board.k == data.k) then
      board = nil
      hidePanel()
    end
  elseif msg.action == 'on' then
    -- the server's copy of the choice: the client's own wins (sent again at login)
    if (data.on ~= false) ~= settings.on then send('set', { on = settings.on }) end
  end
end

-- on = show the board in boss fights (the DPS meter's menu calls this too)
function setEnabled(on)
  settings.on = on and true or false
  saveSettings()
  send('set', { on = settings.on })
  if not settings.on then
    board = nil
    hidePanel()
  end
end

function isEnabled()
  return settings.on
end

function showMenu()
  local menu = g_ui.createWidget('PopupMenu')
  menu:setGameMenu(true)
  menu:addOption((settings.on and '[x] ' or '[ ] ') .. tr('Fight board in boss fights'), function() setEnabled(not settings.on) end)
  menu:addOption(tr('Hide until the next fight'), function() hide() end)
  menu:display(g_window.getMousePosition())
end

local function staleTick()
  if board and g_clock.millis() - lastAt > L.STALE_MS then
    board = nil
    hidePanel()
  end
end

local function onGameStart()
  send('hello')
  send('set', { on = settings.on })
end

local function onGameEnd()
  board, hiddenKey = nil, nil
  hidePanel()
end

function init()
  local ok, node = pcall(g_settings.getNode, NODE)
  settings = L.sanitize(ok and node or nil)
  g_ui.importStyle('fightboard')
  panel = g_ui.createWidget('FightBoardPanel', modules.game_interface.getRootPanel())
  panel:setVisible(false)
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, onMessage)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  staleEvent = cycleEvent(staleTick, 2000)
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if staleEvent then removeEvent(staleEvent) end
  staleEvent = nil
  rowPool = {}
  if alive(panel) then panel:destroy() end
  panel = nil
end
