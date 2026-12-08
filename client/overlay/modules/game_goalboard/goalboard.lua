-- Goal Board window (O876; server goalboard.lua, extended opcode 128): the character's next 3-5 concrete goals (the next unlock,
-- the pinnacle fragments of 4, an Uber sigil, the Greater Rift best tier and the next, the waystone tier, the missing set pieces),
-- each with a bar and a button that opens the window where it is done. Opened from the menu, Adventure > Tasks > Goal Board
-- (ChaosTopBar.addEntry). The server talks in JSON, joined by registerExtendedJSONOpcode:
--   client -> server  open | refresh
--   server -> client  board {title, rows = [{key, kind, title, why, cur, max, where}], none}
-- The texts come from the server in the player's language. Pure parts: goalboardlogic.lua (goalboardlogic_test.lua).
-- UI revamp batch 5 (audit H1): a page of the Journal (game_goals journalPage('board')), no window of its own.

local L = GoalBoardLogic
local PAGE = 'board'

local window -- the Goal Board page's panel (GoalBoardPanel)
local handlers = {}

local function journal()
  return modules.game_goals
end

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function safe(what, fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then g_logger.warning('[goalboard] ' .. what .. ': ' .. tostring(err)) end
  end
end

local function send(action)
  local protocol = g_game.getProtocolGame()
  local req = L.request(action)
  if protocol and req and g_game.isOnline() then
    protocol:sendExtendedOpcode(L.OPCODE, json.encode(req))
  end
end

local function go(where)
  if not where then return end
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if api and api.run then pcall(api.run, where) end
end

local function render(board)
  if not alive(window) then return end
  window.rows:destroyChildren()
  window.empty:setText(board.none or '')
  window.empty:setVisible(#board.rows == 0)
  window.emptyIcon:setVisible(#board.rows == 0)
  for _, r in ipairs(board.rows) do
    local row = g_ui.createWidget('GoalBoardRow', window.rows)
    row.title:setText(r.title)
    row.title:setColor(r.color)
    row.why:setText(r.why)
    row.bar:setPercent(r.pct)
    row.count:setText(r.count)
    if r.where then
      row.go.onClick = function() go(r.where) end
    else
      row.go:hide()
    end
  end
  local font = rawget(_G, 'ChaosAccess') and ChaosAccess.bodyFont and ChaosAccess.bodyFont()
  if font then
    for _, row in ipairs(window.rows:getChildren()) do pcall(function() row.why:setFont(font) end) end
  end
end

function show()
  local j = journal()
  if alive(window) and j and j.openJournal then j.openJournal(PAGE) end -- the page's onShow asks the server
end

function hide()
  local j = journal()
  if j and j.isJournalOpen and j.isJournalOpen(PAGE) then j.hide() end
end

function toggle()
  local j = journal()
  if j and j.isJournalOpen and j.isJournalOpen(PAGE) then hide() else show() end
end

function refresh()
  send('refresh')
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' or msg.action ~= 'board' then return end
  render(L.board(msg.data))
end

local function addMenu()
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if not api or not api.addEntry or handlers.menu then return end
  handlers.menu = pcall(api.addEntry, 'adventure',
    { text = 'Goal Board', icon = 'daily', modules = { 'game_goalboard' }, fns = { 'toggle' } })
end

local function onGameStart()
  addMenu()
end

local function onGameEnd()
end

local function buildPage()
  local j = journal()
  local page = j and j.journalPage and j.journalPage(PAGE)
  if not page then
    g_logger.warning('[goalboard] the Journal page is missing (game_goals not loaded?)')
    return
  end
  local ok, ui = pcall(g_ui.createWidget, 'GoalBoardPanel', page)
  if ok and ui then
    window = ui
    handlers.page = { onShow = function() send('open') end }
    j.registerPage(PAGE, handlers.page)
  else
    g_logger.warning('[goalboard] page not loaded: ' .. tostring(ui))
  end
end

function init()
  pcall(g_ui.importStyle, 'goalboard')
  buildPage()
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(L.OPCODE, safe('opcode', onMessage))
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, L.OPCODE)
  local j = journal()
  if handlers.page and j and j.unregisterPage then pcall(j.unregisterPage, PAGE, handlers.page) end
  if alive(window) then window:destroy() end
  window = nil
  handlers = {}
end
