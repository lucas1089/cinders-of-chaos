-- CI only, from server/. Feed the SQL emitted by serve_clients through the
-- actual login event and fixStats. Only the engine and unrelated kit UI are mocked.
local events = {}
function CreatureEvent(name)
  local e = {register = function() end}
  events[name] = e
  return e
end
function TalkAction() return {register = function() end, separator = function() end} end
dofile('data/scripts/chaos/newplayer.lua')
local np = ChaosNewPlayer
np.repairInflated = function() end
np.kitFor = function() return nil end
local start, xp = np.startLevel()
assert(start > 1 and xp > 0)
local function check(path, snapshot)
  local sql = assert(io.open(path)):read('*a')
  assert(sql:find("SHA1%('[^']+'%), 1, UNIX_TIMESTAMP%(%)"))
  assert(not sql:find('player_storage'))
  local group, voc, level, exp = sql:match("SELECT '[^']+', (%d+), id, (%d+), (%d+), (%d+),")
  assert(group == '1' and voc == '1' and level == '1' and exp == '0')
  local x,y,z,last = sql:match('(%d+), (%d+), (%d+), (%d+) FROM accounts')
  assert((x..','..y..','..z) == (snapshot and '111,222,7' or '0,0,0'))
  assert((tonumber(last) > 0) == snapshot)
  local p = {level=tonumber(level), xp=tonumber(exp), values={}}
  function p:registerEvent() end
  function p:getName() return 'Fixture' end
  function p:getLastLoginSaved() return tonumber(last) end
  function p:getStorageValue(k) return self.values[k] or -1 end
  function p:setStorageValue(k,v) self.values[k] = v end
  function p:getLevel() return self.level end
  function p:getExperience() return self.xp end
  function p:addExperience(n)
    self.xp = self.xp + n
    if self.xp == xp then self.level = start end
  end
  function p:getVocation() return self end
  function p:getId() return tonumber(voc) end
  function p:getHealthGain() return 5 end
  function p:getManaGain() return 30 end
  function p:getCapacityGain() return 10 end
  -- Sufficient maxima isolate the XP path without mocking the stats check.
  function p:getMaxHealth() return 1000 end
  function p:getMaxMana() return 1000 end
  function p:getCapacity() return 100000 end
  assert(events.ChaosNewPlayerLogin.onLogin(p))
  assert(p.values[np.key('statsFixed')] == 1, 'fixStats did not complete')
  assert(p.level == (snapshot and 1 or start) and p.xp == (snapshot and 0 or xp))
end
check(arg[1], false)
check(arg[2], true)
print('UI tour login: first login raises to ' .. start .. ', snapshot remains 1 with zero XP')
