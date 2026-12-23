-- forgeplay.lua: TEST ONLY, the sign-in of the Forge's play test (O1076, tools/forge/README.md "Testar no jogo").
-- Armed only by CHAOS_FORGE_PLAY=1 (forgeplaylogic.lua parseEnv), which the local Forge sets when it starts this client: it signs in on the
-- server of this computer, enters with the test character and stops. Without the variable init() returns at once. The password is never logged.
ChaosForgePlay = {}
local T = ChaosForgePlay
local L = ChaosForgePlayLogic
local cfg
local events = {}

local function log(text) g_logger.info('forgeplay: ' .. text) end

local function waitFor(cond, ms, yes, no)
  local t0 = g_clock.millis()
  local function poll()
    local ok, v = pcall(cond)
    if ok and v then return yes() end
    if g_clock.millis() - t0 >= ms then return no and no() end
    events[#events + 1] = scheduleEvent(poll, 400)
  end
  poll()
end

local function host()
  if type(G) == 'table' and G.host and G.host ~= '' then return G.host end
  for _, s in pairs(type(Servers) == 'table' and Servers or {}) do
    if type(s) == 'table' and s.host then return s.host end
  end
  return ''
end

local function names()
  local out = {}
  for _, c in ipairs(type(G) == 'table' and G.characters or {}) do out[#out + 1] = c.name end
  return out
end

local function listed()
  return (CharSelect and CharSelect.isVisible and CharSelect.isVisible()) or
    (CharacterList and CharacterList.isVisible and CharacterList.isVisible())
end

local function enter()
  local i = L.pickCharacter(names(), cfg.character)
  if not i then return log('the test character is not in the list') end
  if CharSelect and CharSelect.select then pcall(CharSelect.select, i, true) end
  if CharSelect and CharSelect.play then CharSelect.play() else CharacterList.doLogin() end
  waitFor(function() return g_game.isOnline() end, L.LOGIN_MS, function() log('in the game') end, function() log('not in the game in time') end)
end

local function login(try)
  if g_game.isOnline() then return end
  if not L.localHost(host()) then return log('this client does not point at this computer: sign in by hand') end
  EnterGame.doLogin(cfg.account, cfg.password)
  waitFor(listed, 20000, enter, function()
    if try < L.TRIES then login(try + 1) else log('no character list') end
  end)
end

function T.init()
  local why
  cfg, why = L.parseEnv(os.getenv)
  if not cfg then
    if why ~= 'off' then log(why) end
    return
  end
  log('armed')
  local fs = ChaosFirstStart
  waitFor(function() return EnterGame and EnterGame.doLogin and not (fs and fs.blocking and fs.blocking()) end, L.LOGIN_MS, function()
    events[#events + 1] = scheduleEvent(function() login(1) end, 1200)
  end, function() log('no login screen') end)
end

function T.terminate()
  for _, e in ipairs(events) do removeEvent(e) end
  events = {}
end
