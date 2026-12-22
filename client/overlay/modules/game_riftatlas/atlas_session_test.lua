-- Exercise both real opcode handlers and the menu callbacks without a game window.
local dir = (arg[0]:match('^(.*[/\\])') or './')
local events, opcodes, cards = {}, {}, {}
g_ui = { displayUI = function() return nil end }
g_logger = { warning = function(s) assert(s:find('window not loaded', 1, true), s) end }
g_game = { isOnline = function() return false end }
function connect(_, handlers) events[#events + 1] = handlers end
ProtocolGame = { registerExtendedJSONOpcode = function(op, fn) opcodes[op] = fn end }
modules = { client_chaos_topbar = { ChaosTopBar = {
  addEntry = function(_, card)
    cards[#cards + 1] = card
    return true
  end,
  refresh = function() end
} } }
RiftAtlasView, EmberAtlasView = { DEFAULT_ZOOM = 1 }, { DEFAULT_ZOOM = 1 }
dofile(dir .. 'riftatlas.lua')
init()
dofile(dir .. '../game_emberatlas/emberatlas.lua')
init()
local function event(name)
  for _, handlers in ipairs(events) do handlers[name]() end
end
local function hello(op)
  opcodes[op](nil, op, { action = 'hello', data = {} })
end
local function visible(n)
  local count = 0
  for _, card in ipairs(cards) do
    if not card.unless or not card.unless() then count = count + 1 end
  end
  assert(count == n, 'expected ' .. n .. ' available entries, got ' .. count)
end
visible(1)
hello(159)
hello(184)
event('onGameStart')
visible(3)
assert(isWaystoneOn())
event('onGameEnd')
event('onGameStart')
visible(1)
assert(not isWaystoneOn())
showWaystone()
toggleWaystone()
openAtlas('endgame')
assert(getMode() == 'rift')
event('onGameEnd')
event('onGameStart')
hello(184)
visible(2)
hello(159)
hello(159)
hello(184)
visible(3)
assert(#cards == 3, 'duplicate cards on reconnect')
print('atlas_session_test: OK')
