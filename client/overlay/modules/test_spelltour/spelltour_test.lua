-- Run the actual tour with a virtual clock. Replay independent 0xA4 fixtures at
-- the client signal boundary, never confirm a spell just because talk ran.
local base = 'client/overlay/modules/'
dofile(base .. 'game_chaosspells/spelldata.lua')
dofile(base .. 'game_spellranks/forms_data.lua')
dofile(base .. 'game_targetguard/targetguard.lua')
dofile(base .. 'test_spelltour/spelltourlogic.lua')
local env = {CHAOS_SPELLTOUR='1', CHAOS_LIVE_ACCOUNT='film', CHAOS_LIVE_PASSWORD='test',
  CHAOS_LIVE_CHARACTER='Showcase Beastmaster', CHAOS_SPELLTOUR_MODE='new', CHAOS_SPELLTOUR_CLASS='beastmaster'}
local packets = {
  ['vael ferh'] = {164,248,0,16,39,0,0},       -- 10000 ms
  ['kah luth skai'] = {164,45,1,160,15,0,0},   -- 4000 ms
  ['drai ferh rhov'] = {164,47,1,40,35,0,0},   -- 9000 ms
}
local function run(drop, replacement, onlyWolf)
  local now, queue, signal, result, attacked = 0, {}
  local function creature(x, kind)
    return {getPosition=function() return {x=x,y=1,z=8} end, isMonster=function() return true end,
      getType=function() return kind end}
  end
  local player, wolf, rat = creature(0,0), creature(1,3), creature(2,1)
  modules = {}
  g_ui = {createWidget=function() return {} end}
  g_map = {getSpectators=function() return onlyWolf and {wolf} or {wolf,rat} end}
  g_clock = {millis=function() return now end}
  g_logger = {info=function(s) if s:find('spelltour: done') then result=s end end}
  function scheduleEvent(fn, ms) queue[#queue+1]={at=now+ms,fn=fn} end
  function connect(_, hooks) signal=hooks.onSpellCooldown end
  g_game = {isOnline=function() return true end, getLocalPlayer=function() return player end,
    getProtocolGame=function() end, attack=function(c) attacked=c end}
  function g_game.talk(words)
    local p = packets[words]
    if not p then return end
    if words == drop then p = replacement end
    if p and #p == 7 and p[1] == 164 then
      scheduleEvent(function()
        signal(p[2]+256*p[3], p[4]+256*p[5]+65536*p[6]+16777216*p[7])
      end, 150)
    end
  end
  dofile(base .. 'test_spelltour/spelltour.lua')
  local old = os.getenv
  os.getenv = function(k) return env[k] end
  ChaosSpellTour.init()
  os.getenv = old
  while not result do
    table.sort(queue,function(a,b) return a.at>b.at end)
    local event = assert(table.remove(queue))
    now = event.at
    event.fn()
  end
  assert(not attacked or attacked == rat)
  return result
end
assert(run() == 'spelltour: done ok script played')
for words, p in pairs(packets) do
  local failure = 'spelltour: done fail no cooldown for ' .. (p[2]+256*p[3])
  assert(run(words) == failure)
  assert(run(words,{164,p[2],p[3],0,0,0,0}) == failure)
  assert(run(words,{164,p[2],p[4],p[5],0,0}) == failure)
  assert(run(words,{164,p[2],1-p[3],p[4],p[5],0,0}) == failure)
end
assert(run(nil,nil,true):find('no target for 301'))
print('spelltour cooldowns OK')
