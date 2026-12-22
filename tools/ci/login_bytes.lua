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

local function finish(step)
  if done then return end
  done = true
  mark(step)
  scheduleEvent(function() g_app.exit() end, 500)
end

local events = {
  onGameStart = function()
    started = true
    if not playing or rejected then finish('unexpected') end
  end,
  onLoginError = function(message)
    if not playing or started or message ~= expected then return finish('unexpected') end
    rejected = true
  end,
  onConnectionError = function() finish('unexpected') end,
}

local function visibleError()
  for _, box in ipairs(rootWidget:getChildren()) do
    if box:isVisible() and box:getText() == tr('Login Error') then
      for _, label in ipairs(box:getChildren()) do
        if label:isVisible() and label:getWidth() > 0 and label:getHeight() > 0
           and label:getText() == expected then return true end
      end
    end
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
  if not playing then
    if CharSelect.isVisible() or CharacterList.isVisible() then
      if not G.characters or #G.characters ~= 1 or G.characters[1].name ~= character then
        return finish('unexpected')
      end
      mark('list')
      playing = true
      scheduleEvent(function()
        mark('play')
        if CharSelect.isVisible() then
          CharSelect.select(1, true)
          CharSelect.play()
        else
          CharacterList.doLogin()
        end
      end, 500)
    elseif callback and pending and G.account == account and G.password == ''
        and pending:getText() == '' and not g_game.isOnline() then
      -- performLogin ran and copied the empty field. Check again after
      -- the scheduler has had time to deliver a list or a retry.
      scheduleEvent(function()
        if G.password == '' and not G.characters and not started and not g_game.isOnline()
            and not CharacterList.isVisible() and not CharSelect.isVisible() then
          finish('empty')
        else
          finish('unexpected')
        end
      end, 2000)
      return
    end
  elseif rejected and not g_game.isOnline() and visibleError() then
    return finish('dialog')
  elseif onMap() then
    scheduleEvent(function() finish(onMap() and 'map' or 'unexpected') end, 2000)
    return
  end
  scheduleEvent(inspect, 100)
end

local function start()
  local fs = rawget(_G, 'ChaosFirstStart')
  if fs and fs.blocking and fs.blocking() then return scheduleEvent(start, 250) end
  assert(ChaosLocale.set('en', true))
  if callback then
    local original = EnterGame.doLogin
    EnterGame.doLogin = function(...)
      EnterGame.doLogin = original
      local form = rootWidget:recursiveGetChildById('enterGame')
      pending = form:getChildById('accountPasswordTextEdit')
      if select('#', ...) == 0 and pending:getText() == password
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
  scheduleEvent(inspect, 100)
end

function ChaosUiTour.init()
  connect(g_game, events)
  scheduleEvent(start, 8000)
  scheduleEvent(function() finish('timeout') end, 120000)
end

function ChaosUiTour.terminate()
  disconnect(g_game, events)
end
