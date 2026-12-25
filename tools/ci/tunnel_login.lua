-- tunnel_login.lua: TEST ONLY, the game through the WebSocket bridge (O1136, .github/workflows/tunnel-live.yml).
-- The workflow puts it in place of test_loottour/loottour.lua in the CI tree only, never in a player's package;
-- loottourlogic.lua reads the account from the environment. It logs in through the real login window code and writes
--   tunnel: login host H, game host G       the addresses the client uses
--   tunnel: refused TEXT                    a login that failed, then "box yes|no" (the message is on the screen)
--   tunnel: entered X,Y,Z                   in the game
--   tunnel: moved X,Y,Z after N ms          the tester teleport from the temple to a hunt: a new map through the same connection
--   tunnel: ping COUNT MEDIAN P95           the pings the client measured, ms
--   tunnel: waiting for the cut             (CHAOS_TUNNEL_CUT=1) the script cuts the connection now; then "cut seen N ms"
--   tunnel: event TIME NAME TEXT            what ended the game or threatened it
--   tunnel: done STATE                      and exits. No password and no key is written.
ChaosLootTour = {}
local T = ChaosLootTour
local L = ChaosLootTourLogic
local events, finished, ended = {}, false, nil

local function log(text) g_logger.info('tunnel: ' .. text) end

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

local function waitFor(cond, ms, yes, no, every)
  local t0 = g_clock.millis()
  local function poll()
    if finished then return end
    local ok, v = pcall(cond)
    if ok and v then return yes(g_clock.millis() - t0) end
    if g_clock.millis() - t0 >= ms then return no() end
    later(every or 500, poll)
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

local function watch()
  local function on(name)
    return function(...)
      local out = {}
      for i = 1, select('#', ...) do out[i] = plain((select(i, ...))) end
      if name == 'game end' then ended = ended or g_clock.millis() end
      log(('event %s %s %s'):format(os.date('!%H:%M:%S'), name, table.concat(out, ' ')))
    end
  end
  connect(g_game, {onLoginError = on('login error'), onConnectionError = on('connection error'), onDeath = on('death'),
    onGameStart = on('game start'), onGameEnd = on('game end'), onForceExit = on('forced exit')})
  -- a login that cannot reach the server
  local real = ProtocolLogin.onError
  ProtocolLogin.onError = function(self, message, code)
    local shown = translateNetworkError(code, self:isConnecting(), message)
    log('refused ' .. plain(shown))
    later(2500, function()
      log('box ' .. (onScreen(rootWidget, shown) and 'yes' or 'no'))
      T.finish(g_game.isOnline() and 'in the game' or 'refused')
    end)
    return real(self, message, code)
  end
end

local function names()
  local out = {}
  for _, c in ipairs(type(G) == 'table' and G.characters or {}) do out[#out + 1] = c.name end
  return out
end

local function position()
  return g_game.isOnline() and g_game.getLocalPlayer() and g_game.getLocalPlayer():getPosition()
end

local function far(a, b) return a and b and (a.z ~= b.z or math.abs(a.x - b.x) > 15 or math.abs(a.y - b.y) > 15) end

local pings = {}
local function pingLine()
  table.sort(pings)
  local n = #pings
  local function at(q) return n > 0 and pings[math.max(1, math.ceil(n * q))] or -1 end
  return ('ping %d %d %d'):format(n, at(0.5), at(0.95))
end

-- a polite way out, so the server saves the character and the address it came from; a fight mark refuses it for a while
local function leave()
  ended = nil
  local asked = 0
  waitFor(function()
    if not g_game.isOnline() then return true end
    if g_clock.millis() - asked >= 3000 then
      asked = g_clock.millis()
      g_game.safeLogout()
    end
  end, 90000, function() T.finish('ok') end, function() T.finish('no logout in 90 s') end)
end

local function measured()
  if not position() then return T.finish('left the game') end
  log(pingLine())
  if os.getenv('CHAOS_TUNNEL_CUT') ~= '1' then return leave() end
  ended = nil
  local c0 = g_clock.millis()
  log('waiting for the cut')
  waitFor(function() return ended end, 90000, function()
    log(('cut seen %d ms'):format(ended - c0))
    T.finish('cut')
  end, function() T.finish('the cut was not seen in 90 s') end, 100)
end

-- the temple first (a character that was cut may stand anywhere), then the hunt spot and back
local function travel()
  local home = position()
  if not home then return T.finish('left the game') end
  local t0 = g_clock.millis()
  g_game.talk('!tester hunt')
  waitFor(function() return far(home, position()) end, 30000, function()
    local p = position()
    log(('moved %d,%d,%d after %d ms'):format(p.x, p.y, p.z, g_clock.millis() - t0))
    g_game.talk('!tester town')
    waitFor(function() return position() and not far(home, position()) end, 30000, function() later(35000, measured) end,
      function() T.finish('no way back from the hunt') end)
  end, function() T.finish('the teleport did not move the character') end, 50)
end

local function play()
  local p = position()
  if not p then return T.finish('left the game') end
  log(('entered %d,%d,%d'):format(p.x, p.y, p.z))
  connect(g_game, {onPingBack = function(ms) if ms and ms >= 0 then pings[#pings + 1] = ms end end})
  g_game.talk('!tester town')
  later(5000, travel)
end

local function run(cfg)
  watch()
  EnterGame.doLogin(cfg.account, cfg.password)
  waitFor(function()
    return (CharSelect and CharSelect.isVisible and CharSelect.isVisible()) or
      (CharacterList and CharacterList.isVisible and CharacterList.isVisible()) or g_game.isOnline()
  end, 120000, function()
    local first = type(G.characters) == 'table' and G.characters[1] or {}
    log(('login host %s, game host %s'):format(tostring(G.host), tostring(first.worldHost or first.worldIp)))
    if not g_game.isOnline() then
      local i = L.pickCharacter(names(), cfg.character) or 1
      if CharSelect and CharSelect.select then pcall(CharSelect.select, i, true) end
      if CharSelect and CharSelect.play then CharSelect.play() else CharacterList.doLogin() end
    end
    waitFor(function() return g_game.isOnline() and g_game.getLocalPlayer() end, 120000, function()
      later(12000, play)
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
