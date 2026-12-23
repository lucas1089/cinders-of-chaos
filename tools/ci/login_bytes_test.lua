-- Offline regression: CharSelect lives in its module, never in the tour's globals.
local now, queue, steps, handlers, exited = 0, {}, {}
local name = 'Fixture'
local function yes() return true end
local function noop() end
function scheduleEvent(fn, ms)
  queue[#queue + 1] = {at = now + ms, fn = fn}
end
function connect(_, events) handlers = events end
os.getenv = function(key)
  if key == 'CHAOS_LIVE_CHARACTER' then return name end
  return 'SENTINEL'
end
g_logger = {info = function(line)
  assert(not line:find('SENTINEL'))
  steps[#steps + 1] = line:match('login%-bytes: (.+)')
end}
g_app = {exit = function() exited = true end}
g_ui = {getRootWidget = function() return {getChildren = function() return {} end} end}
ChaosLocale = {set = yes}
local player = {
  getPosition = function() return {x = 1, y = 2, z = 7} end,
  getId = function() return 7 end,
  getName = function() return name end,
}
g_map = {getTile = yes, getSpectators = function() return {player} end}
ProtocolGame = {}
g_game = {
  getLocalPlayer = function() return player end, isOnline = yes,
  loginWorld = function()
    ProtocolGame.onConnect()
    handlers.onGameStart()
  end,
}
local cards = {
  isVisible = yes, select = function(i) assert(i == 1) end,
  play = function() g_game.loginWorld(nil, nil, nil, nil, 7172, name) end,
}
modules = {
  client_chaos_charselect = {CharSelect = cards},
  game_interface = {getMapPanel = function() return {isVisible = yes} end},
}
CharacterList = {isVisible = yes}
ProtocolLogin = {
  login = function(self) self:onConnect() end,
  onConnect = function() G = {characters = {{name = name}}} end,
}
EnterGame = {doLogin = function() ProtocolLogin:login('127.0.0.1', 7171) end}
assert(CharSelect == nil)
dofile('tools/ci/login_bytes.lua')
ChaosUiTour.init()
while not exited and now < 120000 do
  table.sort(queue, function(a, b) return a.at < b.at end)
  local event = table.remove(queue, 1)
  now = event.at
  event.fn()
end
assert(table.concat(steps, ' ') ==
  'opened ready direct request-7171 connected-7171 visible-none list play selected connected-7172 started map stable')
assert(exited and now >= 19000)
print('login byte probe with sandboxed character cards: OK')
