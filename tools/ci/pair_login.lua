-- pair_login.lua: TEST ONLY, the login with an encrypted sprite pair (O1126, .github/workflows/pair-key-live.yml).
-- The workflow puts it in place of test_loottour/loottour.lua in the CI tree only, never in a player's package;
-- loottourlogic.lua reads the account from the environment. It logs in through the real login window code and writes
--   pairlogin: before pair N waiting W loaded L required R     what the client knows before the login
--   pairlogin: refused TEXT                                   the message of a refused key, then "box yes|no" (it is on the screen)
--   pairlogin: entered X,Y,Z loaded L                         in the game, then "still" for the picture
--   pairlogin: event TIME NAME TEXT                              what ended the game or threatened it: a server message, a lost
--                                                             connection, a death, the end of the session
--   pairlogin: done STATE                                     and exits. No password and no key is written.
ChaosLootTour = {}
local T = ChaosLootTour
local L = ChaosLootTourLogic
local events, finished = {}, false

local function log(text) g_logger.info('pairlogin: ' .. text) end
local function clock() return os.date('!%H:%M:%S') end

function T.finish(state)
  if finished then return end
  finished = true
  log('done ' .. tostring(state))
  scheduleEvent(function() g_app.exit() end, 1000)
end

local function later(ms, fn)
  events[#events + 1] = scheduleEvent(function()
    local ok, err = pcall(fn)
    if not ok then
      log('error ' .. tostring(err))
      T.finish('error')
    end
  end, ms)
end

local function waitFor(cond, ms, yes, no)
  local t0 = g_clock.millis()
  local function poll()
    if finished then return end
    local ok, v = pcall(cond)
    if ok and v then return yes() end
    if g_clock.millis() - t0 >= ms then return no() end
    later(500, poll)
  end
  poll()
end

local function plain(text) return (tostring(text):gsub('%s+', ' ')) end

local function onScreen(widget, text)
  if not widget:isVisible() then return false end
  local ok, t = pcall(function() return widget:getText() end)
  if ok and t and plain(t):find(plain(text), 1, true) then return true end
  for _, child in ipairs(widget:getChildren()) do
    if onScreen(child, text) then return true end
  end
  return false
end

-- the error a refused key gives goes on to the login window as always; this only writes it down first
local function listen()
  for _, name in ipairs({'parseChaosPairKey', 'checkChaosPairKey', 'parseError'}) do
    local real = ProtocolLogin[name]
    ProtocolLogin[name] = function(self, ...)
      local shown = self.onLoginError
      self.onLoginError = function(protocol, message, ...)
        log('refused ' .. plain(message))
        later(2500, function()
          log('box ' .. (onScreen(rootWidget, message) and 'yes' or 'no'))
          log('still')
          later(4000, function() T.finish(g_game.isOnline() and 'in the game' or 'refused') end)
        end)
        return signalcall(shown, protocol, message, ...)
      end
      local out = real(self, ...)
      self.onLoginError = shown
      return out
    end
  end
end

local function watch()
  local function on(name)
    return function(...)
      local out = {}
      for i = 1, select('#', ...) do out[i] = plain((select(i, ...))) end
      log(('event %s %s %s'):format(clock(), name, table.concat(out, ' ')))
    end
  end
  connect(g_game, {onLoginError = on('login error'), onConnectionError = on('connection error'), onDeath = on('death'),
    onGameStart = on('game start'), onGameEnd = on('game end'), onForceExit = on('forced exit')})
end

local function names()
  local out = {}
  for _, c in ipairs(type(G) == 'table' and G.characters or {}) do out[#out + 1] = c.name end
  return out
end

local function run(cfg)
  local things = modules.game_things
  log(('before pair %s waiting %s loaded %s required %s'):format(tostring(things.getWaitingPairNumber()),
    tostring(things.isWaitingForPairKey()), tostring(things.isLoaded()), tostring(g_game.isChaosPairKeyRequired())))
  listen()
  watch()
  EnterGame.doLogin(cfg.account, cfg.password)
  waitFor(function()
    return (CharSelect and CharSelect.isVisible and CharSelect.isVisible()) or
      (CharacterList and CharacterList.isVisible and CharacterList.isVisible()) or g_game.isOnline()
  end, 120000, function()
    log('character list, loaded ' .. tostring(things.isLoaded()))
    if not g_game.isOnline() then
      local i = L.pickCharacter(names(), cfg.character) or 1
      if CharSelect and CharSelect.select then pcall(CharSelect.select, i, true) end
      if CharSelect and CharSelect.play then CharSelect.play() else CharacterList.doLogin() end
    end
    waitFor(function() return g_game.isOnline() and g_game.getLocalPlayer() end, 120000, function()
      later(12000, function()
        local p = g_game.isOnline() and g_game.getLocalPlayer() and g_game.getLocalPlayer():getPosition()
        if not p then return T.finish('left the game') end
        log(('entered %d,%d,%d loaded %s'):format(p.x, p.y, p.z, tostring(things.isLoaded())))
        local pace = modules.client_chaos_sendpace and modules.client_chaos_sendpace.getStats()
        if pace then log(('requests sent %d, waited %d, longest queue %d'):format(pace.sent, pace.waited, pace.most)) end
        log('still')
        later(4000, function() T.finish('ok') end)
      end)
    end, function() T.finish('not in the game after 120 s') end)
  end, function() T.finish('no character list in 120 s') end)
end

function T.init()
  local cfg = L.parseEnv(os.getenv)
  if not cfg then return end
  later(L.WATCHDOG_MS, function() T.finish('watchdog') end)
  later(8000, function() run(cfg) end)
end

function T.terminate()
  for _, e in ipairs(events) do removeEvent(e) end
  events = {}
end
