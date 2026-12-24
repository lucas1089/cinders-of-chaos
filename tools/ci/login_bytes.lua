-- Replaces test_uitour/uitour.lua only in the assembled CI tree.
ChaosUiTour = {}
local account = os.getenv('CHAOS_LIVE_ACCOUNT')
local password = os.getenv('CHAOS_LIVE_PASSWORD')
local character = os.getenv('CHAOS_LIVE_CHARACTER')
local expected = "Your login data is too long for this server's login protocol."
local callback = os.getenv('LOGIN_PATH') == 'callback'
local playing, started, rejected, pending, done

local function mark(step)
  g_logger.info('login-bytes: ' .. step)
end

-- Never send arbitrary widget text or exception strings to the runner.
local messages = {
  [expected] = 'capacity',
  ['Connecting to login server...'] = 'connecting',
  ['Account name or password is not correct.'] = 'credentials',
  ['Please use the official Cinders of Chaos client.'] = 'guard',
  ['You have been disconnected'] = 'disconnected',
  ['Client needs update.'] = 'update',
  ['You must select a character to login!'] = 'selection',
}
local previous
local function visible()
  local code = 'none'
  for _, box in ipairs(g_ui.getRootWidget():getChildren()) do
    if box:isVisible() then
      for _, label in ipairs(box:getChildren()) do
        if label:isVisible() and label:getWidth() > 0 and label:getHeight() > 0
            and label:getStyleName() == 'MessageBoxLabel' then
          code = messages[label:getText()] or 'withheld'
          if code == 'capacity' and box:getText() ~= tr('Login Error') then code = 'withheld' end
        end
      end
    end
  end
  if previous ~= code then mark('visible-' .. code) end
  previous = code
  return code
end

local function finish(step)
  if done then return end
  done = true
  if not pcall(visible) then mark('visible-unavailable') end
  mark(step)
  scheduleEvent(function() g_app.exit() end, 500)
end

local function later(fn, ms)
  scheduleEvent(function()
    if not done and not pcall(fn) then finish('probe-error') end
  end, ms)
end

local events = {
  onGameStart = function()
    started = true
    mark('started')
    if not playing or rejected then finish('unexpected') end
  end,
  onLoginError = function(message)
    if not playing or started or message ~= expected then
      return later(function() finish('login-error') end, 500)
    end
    rejected = true
  end,
  onConnectionError = function(_, code)
    -- 2 = the server closed the connection
    later(function() finish(code == 2 and 'connection-closed' or 'connection-error') end, 500)
  end,
  onGameEnd = function() later(function() finish('game-ended') end, 500) end,
}

-- Observe the requested ports separately from the engine's onConnect events.
local function watchConnections()
  local login, connected = ProtocolLogin.login, ProtocolLogin.onConnect
  ProtocolLogin.login = function(self, host, port, ...)
    mark(tonumber(port) == 7171 and 'request-7171' or 'unexpected')
    return login(self, host, port, ...)
  end
  ProtocolLogin.onConnect = function(self, ...)
    mark('connected-7171')
    return connected(self, ...)
  end
  local world, gameConnected = g_game.loginWorld, ProtocolGame.onConnect
  g_game.loginWorld = function(...)
    local port, name = select(5, ...)
    mark(port == 7172 and name == character and 'selected' or 'unexpected')
    return world(...)
  end
  ProtocolGame.onConnect = function(...)
    mark('connected-7172')
    if gameConnected then return gameConnected(...) end
  end
end

local function onMap()
  if not started or not g_game.isOnline() then return false end
  local player = g_game.getLocalPlayer()
  if not player or player:getName() ~= character then return false end
  local pos = player:getPosition()
  if not pos or pos.x == 65535 or not g_map.getTile(pos) then return false end
  local panel = modules.game_interface.getMapPanel()
  if not panel or not panel:isVisible() then return false end
  for _, c in ipairs(g_map.getSpectators(pos, false)) do
    if c:getId() == player:getId() and c:getName() == character then return true end
  end
  return false
end

local function inspect()
  if done then return end
  local message = visible()
  if not playing then
    -- CharacterList.isVisible includes the sandboxed card screen.
    if CharacterList.isVisible() then
      if not G.characters or #G.characters ~= 1 or G.characters[1].name ~= character then
        return finish('unexpected')
      end
      mark('list')
      playing = true
      later(function()
        local cards = modules.client_chaos_charselect and modules.client_chaos_charselect.CharSelect
        mark('play')
        if cards and cards.isVisible() then
          cards.select(1, true)
          cards.play()
        else
          CharacterList.doLogin()
        end
      end, 500)
    elseif callback and pending and G.account == account and G.password == ''
        and pending:getText() == '' and not g_game.isOnline() then
      -- performLogin ran and copied the empty field. Check again after
      -- the scheduler has had time to deliver a list or a retry.
      later(function()
        if G.password == '' and not G.characters and not started and not g_game.isOnline()
            and not CharacterList.isVisible() then
          finish('empty')
        else
          finish('unexpected')
        end
      end, 2000)
      return
    end
  elseif rejected and not g_game.isOnline() and message == 'capacity' then
    return finish('dialog')
  elseif onMap() then
    mark('map')
    later(function() finish(onMap() and 'stable' or 'unexpected') end, 11000)
    return
  end
  later(inspect, 100)
end

local function start()
  local fs = rawget(_G, 'ChaosFirstStart')
  if fs and fs.blocking and fs.blocking() then return later(start, 250) end
  assert(ChaosLocale.set('en', true))
  watchConnections()
  mark('ready')
  if callback then
    local original = EnterGame.doLogin
    EnterGame.doLogin = function(...)
      EnterGame.doLogin = original
      local sentAccount, sentPassword = ...
      local form = rootWidget:recursiveGetChildById('enterGame')
      pending = form:getChildById('accountPasswordTextEdit')
      if sentAccount == account and sentPassword == password and pending:getText() == ''
          and form:getChildById('accountNameTextEdit'):getText() == account then
        mark('filled')
      end
      return original(...)
    end
    modules.client_chaos_sociallogin.ChaosSocialLogin.testPoll(account, password)
  else
    mark('direct')
    EnterGame.doLogin(account, password)
  end
  later(inspect, 100)
end

function ChaosUiTour.init()
  mark('opened')
  connect(g_game, events)
  later(start, 8000)
  scheduleEvent(function() finish('timeout') end, 120000)
end

function ChaosUiTour.terminate()
  disconnect(g_game, events)
end
