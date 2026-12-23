-- forgeplaylogic.lua: the pure part of the sign-in the Forge's play test uses (test_forgeplay, O1076). No engine calls.
ChaosForgePlayLogic = {}
local L = ChaosForgePlayLogic

L.ENV_ON = 'CHAOS_FORGE_PLAY'
L.LOGIN_MS = 60000   -- the login screen, the list and the game may each take this long
L.TRIES = 3

-- config from the environment; nil, reason when it is not armed or incomplete. getenv is os.getenv or a fake.
function L.parseEnv(getenv)
  if type(getenv) ~= 'function' then return nil, 'no environment' end
  local function get(name)
    local ok, v = pcall(getenv, name)
    return ok and type(v) == 'string' and v ~= '' and v or nil
  end
  if get(L.ENV_ON) ~= '1' then return nil, 'off' end
  local account, password, character = get('CHAOS_LIVE_ACCOUNT'), get('CHAOS_LIVE_PASSWORD'), get('CHAOS_LIVE_CHARACTER')
  if not account or not password or not character then return nil, 'the environment names no account, password and character' end
  return {account = account, password = password, character = character}
end

-- only a server of this computer: the test account never goes to another machine
function L.localHost(host)
  host = tostring(host or ''):lower()
  return host == 'localhost' or host:match('^127%.%d+%.%d+%.%d+$') ~= nil
end

-- the place of the character in the list, or nil: the wrong one is never entered
function L.pickCharacter(names, wanted)
  for i, n in ipairs(type(names) == 'table' and names or {}) do
    if tostring(n):lower() == tostring(wanted):lower() then return i end
  end
  return nil
end
