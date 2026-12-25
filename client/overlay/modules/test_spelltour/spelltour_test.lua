-- Run the actual tour with a virtual clock. Replay independent 0xA4 fixtures at
-- the client signal boundary, never confirm a spell just because talk ran.
local base = 'client/overlay/modules/'
-- the data of the two sandboxed modules is in their module tables, never in _G
local Sandbox = dofile('client/tools/sandbox_load.lua')
local spells = Sandbox.load(base .. 'test_spelltour/', 'game_chaosspells', { 'spelldata' })
local forms = Sandbox.load(base .. 'test_spelltour/', 'game_spellranks', { 'forms_data' })
dofile(base .. 'game_targetguard/targetguard.lua')
dofile(base .. 'test_spelltour/spelltourlogic.lua')
local env = {CHAOS_SPELLTOUR='1', CHAOS_LIVE_ACCOUNT='film', CHAOS_LIVE_PASSWORD='test',
  CHAOS_LIVE_CHARACTER='Showcase Beastmaster', CHAOS_SPELLTOUR_MODE='new', CHAOS_SPELLTOUR_CLASS='beastmaster'}
local packets = {
  ['vael ferh'] = {164,248,0,16,39,0,0},       -- 10000 ms
  ['kah luth skai'] = {164,45,1,160,15,0,0},   -- 4000 ms
  ['drai ferh rhov'] = {164,47,1,40,35,0,0},   -- 9000 ms
  ['drai brin thral'] = {164,46,1,88,27,0,0},
  ['kah ferh zarn'] = {164,48,1,248,42,0,0},
  ['drai zar ferh luth'] = {164,49,1,200,175,0,0},
  ['vyr kin ferh'] = {164,50,1,96,234,0,0},
  ['vyr ferh khar'] = {164,51,1,200,175,0,0},
  ['hesh sekh ferh'] = {164,52,1,32,78,0,0},
  ['saen ferh reth'] = {164,53,1,152,58,0,0},
}
local function run(drop, replacement, onlyWolf, scenario)
  local bone = scenario == 'skeleton'
  local now, queue, signal, result, attacked = 0, {}
  local lost, bonds, counts, ready, groups = false, 0, {}, {}, {}
  local function creature(x, kind)
    return {getPosition=function() return {x=x,y=1,z=8} end, isMonster=function() return true end,
      getHealthPercent=function() return (kind == 3 and lost) and 0 or 100 end,
      getName=function() return kind == 3 and 'War Wolf [1000]' or 'Rat [4]' end,
      getType=function() return kind end}
  end
  local player, wolf, rat = creature(0,0), creature(1,3), creature(scenario == 'far' and 8 or 2,1)
  if scenario == 'foreign' then wolf.getType=function() return 4 end end
  if scenario == 'minion' then wolf.getName=function() return 'Minion' end end
  local options = {}
  modules = {
    game_chaosspells = spells, game_spellranks = forms,
    game_visualfx = {onOption=function(k,v) options[k]=v end},
    game_chaosweather = {setEnabled=function(v) options.weather=v end, setAmbientEnabled=function(v) options.ambient=v end},
    game_chaosnotify = {hideAllNotifications=function() options.hidden=true end}
  }
  g_ui = {createWidget=function() return {} end}
  local transient
  g_map = {getSpectators=function()
    if bone then return {rat,transient} end
    if transient then return {wolf,rat,transient} end
    return scenario == 'extra' and {wolf,rat,creature(3,1)} or onlyWolf and {wolf} or {wolf,rat} end}
  g_clock = {millis=function() return now end}
  local invalid, readyToFilm = false, false
  g_logger = {info=function(s)
    if s:find('spelltour: done') then result=s end
    if s:find('spelltour: invalid frame') then invalid=true end
    if s:find('spelltour: ready') then readyToFilm=true end
  end}
  function scheduleEvent(fn, ms) queue[#queue+1]={at=now+ms,fn=fn} end
  function connect(_, hooks) signal=hooks.onSpellCooldown end
  g_game = {isOnline=function() return true end, getLocalPlayer=function() return player end,
    getProtocolGame=function() end, getAttackingCreature=function() return attacked end,
    attack=function(c)
      if attacked == c then attacked=nil else attacked=c end
    end}
  function g_game.talk(words)
    if bone and words == 'kah oss volv' then
      assert(attacked == rat)
      counts[382] = 1
      return
    end
    local p = packets[words]
    if not p then return end
    local id = p[2]+256*p[3]
    local s = ChaosSpellTourLogic.spell(id)
    assert(now >= (ready[id] or 0) and now >= (groups[s.group] or 0))
    ready[id], groups[s.group] = now+s.cooldown, now+s.groupCooldown
    if s.needTarget then assert(attacked == rat, 'target toggled off') end
    counts[id] = (counts[id] or 0)+1
    if id == 248 then bonds=bonds+1; lost=scenario == 'dead' end
    if id == 301 or id == 303 then assert(not lost) end
    if id == 301 and counts[id] == 3 then
      if scenario == 'lost' then lost=true end
      if scenario == 'stall' then now=now+3000 end
    end
    if scenario == 'drop' and counts[id] == (id >= 306 and id <= 308 and 2 or 4) and words == drop then return end
    if scenario ~= 'drop' and words == drop then p = replacement end
    if p and #p == 7 and p[1] == 164 then
      scheduleEvent(function()
        signal(p[2]+256*p[3], p[4]+256*p[5]+65536*p[6]+16777216*p[7])
      end, 150)
    end
  end
  dofile(base .. 'test_spelltour/spelltour.lua')
  local old = os.getenv
  os.getenv = function(k)
    if bone and k == 'CHAOS_SPELLTOUR_CLASS' then return 'bonelord' end
    if bone and k == 'CHAOS_LIVE_CHARACTER' then return 'Showcase Bonelord' end
    return env[k]
  end
  ChaosSpellTour.init()
  os.getenv = old
  while not result do
    table.sort(queue,function(a,b) return a.at>b.at end)
    local event = assert(table.remove(queue))
    now = math.max(now,event.at)
    event.fn()
    if g_ui.onSpellFilmFrame and scenario ~= 'missing' then
      if readyToFilm and (counts[382] or (counts[301] == 1 and not counts[302] and scenario == 'flash')) then
        -- One render between casts. The next frame is clean but the film must fail.
        -- Skeletal Volley uses existing skeletons, never raises one.
        transient = creature(7,bone and 3 or 1)
        if bone then transient.getName=function() return 'Risen Skeleton [4]' end end
        assert(not g_ui.onSpellFilmFrame() and invalid)
        transient = nil
        assert(not g_ui.onSpellFilmFrame())
        return 'rejected flash'
      end
      g_ui.onSpellFilmFrame()
    end
  end
  assert(options.weather == false and options.ambient == false and options.hidden)
  assert(options.atmosphere == 1 and options.screenGrade == false and options.spellLight == nil)
  assert(not attacked or attacked == rat)
  if result:find('done ok') then
    for id=301,309 do assert(counts[id] == (id >= 306 and id <= 308 and 2 or 4)) end
    assert(bonds == (scenario == 'lost' and 2 or 1))
  end
  return result
end
assert(run() == 'spelltour: done ok script played')
for words, p in pairs(packets) do
  local failure = 'spelltour: done fail no cooldown for ' .. (p[2]+256*p[3])
  assert(run(words) == failure)
  if p[3] == 1 then assert(run(words,nil,false,'drop') == failure) end
  assert(run(words,{164,p[2],p[3],0,0,0,0}) == failure)
  assert(run(words,{164,p[2],p[4],p[5],0,0}) == failure)
  assert(run(words,{164,p[2],1-p[3],p[4],p[5],0,0}) == failure)
end
assert(run(nil,nil,false,'skeleton') == 'rejected flash')
assert(run(nil,nil,false,'flash') == 'rejected flash')
for _, scenario in ipairs({'extra','foreign','minion','far'}) do
  assert(run(nil,nil,false,scenario):find('done fail invalid frame'))
end
assert(run(nil,nil,true):find('done fail invalid frame'))
assert(run(nil,nil,false,'missing'):find('frame guard unavailable or invalid'))
for _, mode in ipairs({'lost','stall'}) do assert(run(nil,nil,false,mode):find('done ok')) end
assert(run(nil,nil,false,'dead'):find('no live companion'))
env.CHAOS_SPELLTOUR_SECONDS='120'
assert(run():find('time limit'))
print('spelltour cooldowns OK')
