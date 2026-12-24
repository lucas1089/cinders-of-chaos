-- luajit chaossound_test.lua && lua5.3 chaossound_test.lua: the engine file against a mocked client (no init(): the
-- hooks other modules call and the guards around g_sounds)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local fails, checks = 0, 0
local S
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

local now = 0
local warnings = {}
g_logger = { warning = function(m) warnings[#warnings + 1] = m end, info = function() end }
g_clock = { millis = function() return now end }
g_game = { isOnline = function() return false end }
modules = {}
SoundChannels = { Music = 1, Ambient = 2, Effect = 3, Bot = 4 }
dofile(dir .. 'soundlevels.lua')
dofile(dir .. 'effectsounds.lua')
dofile(dir .. 'soundlogic.lua')
S = ChaosSoundLogic

-- 1. a client without g_sounds: nothing plays, one warning
g_sounds = nil
dofile(dir .. 'chaossound.lua')
eq(playEvent('hit', 0), false, 'no g_sounds: nothing plays')
now = 1000
eq(playEvent('hit', 0), false, 'no g_sounds: still nothing')
eq(#warnings, 1, 'no g_sounds: logged once')
eq(warnings[1]:find('g_sounds', 1, true) ~= nil, true, 'the warning names g_sounds')

-- 2. a client with sound
local played, audio, chanOn, chanGain = {}, true, true, 1
local channel = {
  isEnabled = function() return chanOn end,
  getGain = function() return chanGain end,
}
g_sounds = {
  isAudioEnabled = function() return audio end,
  getChannel = function(id) channel.id = id; return channel end,
  play = function(file, fade, gain) played[#played + 1] = { file = file, fade = fade, gain = gain }; return {} end,
  preload = function() end,
}
now = 10000
eq(playEvent('hit', 0), true, 'a hit plays')
eq(#played, 1, 'one sound')
eq(played[1].file:match('^/modules/game_chaossound/sounds/hit_%d%.ogg$') ~= nil, true, 'the file path')
eq(played[1].gain > 0 and played[1].gain <= 1, true, 'the gain')
eq(channel.id, SoundChannels.Effect, 'the Effect channel is asked')

now = 20000
audio = false
eq(playEvent('hit', 0), false, 'the client audio switch off: silent')
audio = true
chanOn = false
now = 30000
eq(playEvent('hit', 0), false, 'the Effect channel disabled: silent')
chanOn = true
chanGain = 0
now = 40000
eq(playEvent('hit', 0), false, 'the Effect channel gain 0: silent')
chanGain = 1
now = 50000
local before = played[#played]
eq(playEvent('goal', 0), true, 'a goal plays')
local full = played[#played].gain
chanGain = 0.5
now = 60000
eq(playEvent('goal', 0), true, 'a goal plays at half the channel gain')
eq(math.abs(played[#played].gain - full / 2) < 1e-9, true, 'the channel gain scales the sound')
chanGain = 1

-- 3. an engine error does not escape
g_sounds.play = function() error('boom') end
now = 70000
eq(playEvent('goal', 0), false, 'a failing play is caught')
eq(#warnings, 2, 'and logged once')
now = 80000
playEvent('goal', 0)
eq(#warnings, 2, 'the same file is not logged again')
g_sounds.play = function(file, fade, gain) played[#played + 1] = { file = file, fade = fade, gain = gain }; return {} end

-- 4. rare loot, and the loot filter's own alert
local n = #played
now = 100000
onLootKill({ drops = { { rank = 100 } } }, true)
eq(#played, n, 'the loot filter already played its alert: silent')
onLootKill({ drops = { { rank = 100 } } }, false)
eq(#played, n + 1, 'a unique plays')
eq(played[#played].file:find('loot_unique', 1, true) ~= nil, true, 'the unique sound')
now = 101000
onLootKill({ drops = { { rank = 2 } } }, false)
eq(#played, n + 1, 'a common drop is silent')
onLootKill('junk', false)
onLootKill(nil)
eq(#played, n + 1, 'junk data is ignored')
now = 102000
onGoalDone()
eq(played[#played].file:find('goal', 1, true) ~= nil, true, 'the goal hook plays the goal sound')

-- 4b. a file the client does not have is never handed to the engine; an ended source is let go, a stuck one stopped
do
  local asked, stopped = {}, 0
  g_resources = { fileExists = function(path) asked[#asked + 1] = path; return path:find('hit_', 1, true) == nil end }
  local n2 = #played
  now = 120000
  eq(playEvent('hit', 0), false, 'a missing file is not played')
  local w0 = #warnings
  eq(w0 > 0, true, 'and logged')
  eq(#played, n2, 'and never reaches g_sounds.play')
  now = 121000
  playEvent('hit', 0)
  local seen, dup = {}, false
  for i = w0 + 1, #warnings do if seen[warnings[i]] then dup = true end seen[warnings[i]] = true end
  eq(dup, false, 'a missing file is logged once')
  g_resources = nil
  local stuck = { isPlaying = function() return true end, stop = function() stopped = stopped + 1 end }
  g_sounds.play = function() return stuck end
  now = 130000
  eq(playEvent('goal', 0), true, 'a source is returned')
  g_sounds.play = function(file, fade, gain) played[#played + 1] = { file = file, fade = fade, gain = gain }; return {} end
  now = 130000 + 500 + S.REAP_SLACK + 10
  reapSources()
  eq(stopped, 1, 'a source past its length is stopped')
  reapSources()
  eq(stopped, 1, 'and only once')
end

-- 4c. O1036: the pitch spread reaches the source; playOther plays another module's file the same way
do
  local src = { setPitch = function(s, p) s.pitch = p end }
  g_sounds.play = function(file, fade, gain) played[#played + 1] = { file = file, gain = gain }; return src end
  now = 140000
  eq(playEvent('hit', 0), true, 'a hit plays')
  eq(src.pitch ~= nil and math.abs(src.pitch - 1) <= S.PITCH.combat + 1e-9, true, 'at a pitch inside the spread')
  eq(getLastSound().pitch, src.pitch, 'the last sound keeps its pitch')
  src.pitch = nil
  now = 150000
  playEvent('levelup', 0)
  eq(src.pitch, nil, 'an event keeps its pitch')
  g_sounds.play = function(file, fade, gain) played[#played + 1] = { file = file, gain = gain }; return {} end
  now = 160000
  eq(playOther('/modules/game_spellranks/sounds/combo_a.ogg', 1.0, { group = 'spells', volume = true }), true, 'a combo chime')
  eq(math.abs(played[#played].gain - S.VOLUMES.normal) < 1e-9, true, 'at the game volume')
  chanGain = 0.5
  playOther('/x/lootfilter.ogg', 0.8, { volume = true })
  eq(math.abs(played[#played].gain - 0.8 * 0.5 * S.VOLUMES.normal) < 1e-9, true, 'the rule gain x the channel x the volume')
  chanGain = 1
  local n4 = #played
  eq(playOther('/x/y.ogg', 1, { group = 'ui' }), false, 'a group switched off: silent')
  eq(playOther(nil, 1), false, 'no file')
  eq(#played, n4, 'nothing played')
  eq(onJourney('Main quest 3/12: Find the key'), true, 'a quest step')
  eq(played[#played].file:find('events/quest_step', 1, true) ~= nil, true, 'the quest step sound')
  now = 170000
  onJourney('Main quest 12/12: The end')
  eq(played[#played].file:find('events/quest_done', 1, true) ~= nil, true, 'the last step is the quest done')
end

-- 5. the hooks other modules call are exported and the unknown event is harmless
eq(playEvent('no_such_event', 0), false, 'an unknown event')
eq(type(getLastSound()), 'table', 'the last sound is kept for the in-game check')

-- 6. the other modules call it the way they must: guarded, by name
do
  local function read(rel)
    local f = io.open(dir .. rel, 'rb'); local s = f and f:read('*a') or ''; if f then f:close() end
    return s
  end
  eq(read('../game_lootfilter/lootfilter.lua'):find('cs.onLootKill', 1, true) ~= nil, true, 'game_lootfilter calls onLootKill')
  eq(read('../game_goals/goals.lua'):find('cs.onGoalDone', 1, true) ~= nil, true, 'game_goals calls onGoalDone')
  eq(read('../game_telegraph/telegraph.lua'):find('snd.onTelegraph', 1, true) ~= nil, true, 'game_telegraph calls onTelegraph')
  eq(read('../game_chaosnotify/notifications.lua'):find('snd.onJourney', 1, true) ~= nil, true, 'game_chaosnotify calls onJourney')
  eq(read('../game_spellranks/spellranks.lua'):find('snd.playOther', 1, true) ~= nil, true, 'game_spellranks plays through playOther')
  eq(read('../game_lootfilter/lootfilter.lua'):find('snd.playOther', 1, true) ~= nil, true, 'game_lootfilter plays through playOther')
  eq(read('../game_lootfilter/lootfilter.lua'):find('channel.play', 1, true), nil, 'no Effect channel play left in the loot filter')
end

-- 7. world sounds (O888): init() on a mocked client, the server's list on opcode 124, a door used (the old item leaves the
-- tile, the new one comes), a chest opened, a sheep in view
do
  local handlers, opcodes, cycles, sentOut = {}, {}, {}, {}
  function connect(obj, t) handlers[obj] = t end
  function disconnect(obj) handlers[obj] = nil end
  function cycleEvent(fn, ms) cycles[#cycles + 1] = { fn = fn, ms = ms }; return #cycles end
  function scheduleEvent(fn, ms) return 0 end
  function removeEvent() end
  function tr(s) return s end
  rootWidget = {}
  MouseLeftButton = 1
  g_ui = { importStyle = function() end, createWidget = function() error('no ui in the test') end }
  g_settings = { getNode = function() return nil end, setNode = function() end }
  json = { encode = function(t) return 'hello' end }
  Creature, Tile, LocalPlayer, Container, UIWindow, UIButton = {}, {}, {}, {}, {}, {}
  ProtocolGame = { registerExtendedJSONOpcode = function(op, fn) opcodes[op] = fn end,
    unregisterExtendedJSONOpcode = function(op) opcodes[op] = nil end }
  local me = { x = 100, y = 100, z = 7 }
  local spectators = {}
  g_map = { getSpectators = function() return spectators end }
  g_game = {
    isOnline = function() return true end,
    getLocalPlayer = function() return { getPosition = function() return me end, getLevel = function() return 50 end } end,
    getProtocolGame = function() return { sendExtendedOpcode = function(_, op, s) sentOut[#sentOut + 1] = op end } end,
  }
  played = {}
  now = 500000
  init()
  eq(type(opcodes[124]), 'function', 'listens on opcode 124')
  local tileH = handlers[Tile]
  eq(type(tileH.onRemoveThing), 'function', 'tile removals are watched')
  eq(type(handlers[Container].onOpen), 'function', 'container opens are watched')
  local function item(id) return { isEffect = function() return false end, isItem = function() return true end, getId = function() return id end } end
  local function tile(x) return { getPosition = function() return { x = x, y = 100, z = 7 } end } end
  -- before the list: a door change is silent
  tileH.onRemoveThing(tile(102), item(1210))
  tileH.onAddThing(tile(102), item(1211))
  eq(#played, 0, 'no list yet: silent')
  opcodes[124](nil, 124, { action = 'items', data = { v = 1, door = { wood = { o = { 1211 }, c = { 1210 } }, iron = { o = { 5106 }, c = { 5105 } } },
    lever = { 1945, 1946 }, chest = { 1740 } } })
  now = now + 1000
  tileH.onRemoveThing(tile(102), item(1210))
  now = now + 5
  tileH.onAddThing(tile(102), item(1211))
  eq(#played, 1, 'a door opened two tiles away plays')
  eq(played[#played].file:find('/sounds/world/door_wood_open_', 1, true) ~= nil, true, 'the wooden door opening')
  now = now + 1000
  tileH.onRemoveThing(tile(105), item(5106))
  tileH.onAddThing(tile(105), item(5105))
  eq(played[#played].file:find('world/door_iron_close', 1, true) ~= nil, true, 'iron bars closing')
  now = now + 1000
  tileH.onRemoveThing(tile(101), item(1945))
  tileH.onAddThing(tile(101), item(1946))
  eq(played[#played].file:find('world/lever_', 1, true) ~= nil, true, 'a lever')
  local n0 = #played
  now = now + 1000
  tileH.onAddThing(tile(103), item(1211))
  eq(#played, n0, 'a door that comes into view is silent')
  local box = { getContainerItem = function() return { getId = function() return 1740 end } end }
  now = now + 1000
  handlers[Container].onOpen(box, nil)
  eq(played[#played].file:find('world/chest_', 1, true) ~= nil, true, 'a chest opened')
  local n1 = #played
  now = now + 1000
  handlers[Container].onOpen(box, {})
  eq(#played, n1, 'a container opened inside another is silent')
  -- a sheep in view calls by its own time; the animal cycle runs once a second
  local animalCycle
  for _, c in ipairs(cycles) do if c.ms == 1000 then animalCycle = c.fn end end
  eq(type(animalCycle), 'function', 'the animal cycle runs every second')
  spectators = { { getId = function() return 77 end, getName = function() return 'Sheep' end, isPlayer = function() return false end,
    isNpc = function() return false end, getPosition = function() return { x = 103, y = 100, z = 7 } end } }
  local n2 = #played
  for _ = 1, 20 do now = now + 1000; animalCycle() end
  eq(#played > n2, true, 'the sheep called within 20 s')
  eq(played[#played].file:find('world/animal_sheep', 1, true) ~= nil, true, 'the sheep sound')
  terminate()
  eq(opcodes[124], nil, 'the opcode is released')

  -- 8. monster voices (O891): the families on opcode 124, a hit of yours (hurt), a hit you take (attack), a death in view,
  -- an idle growl
  played = {}
  now = now + 100000
  init()
  local function monster(id, name, x)
    return { getId = function() return id end, getName = function() return name end, isPlayer = function() return false end,
      isNpc = function() return false end, isMonster = function() return true end, isLocalPlayer = function() return false end,
      getPosition = function() return { x = x, y = 100, z = 7 } end, getHealthPercent = function() return 50 end }
  end
  local wolf, ghoul = monster(201, 'Wolf', 101), monster(202, 'Ghoul', 104)
  spectators = { wolf, ghoul }
  g_map.getCreatureById = function(id) return ({ [201] = wolf, [202] = ghoul })[id] end
  handlers[g_map].onImpactText(nil, '10', S.MODE.DAMAGE_DEALT, S.TYPE.NORMAL, 10, 0, 201, { x = 101, y = 100, z = 7 })
  local noFam = 0
  for _, p in ipairs(played) do if p.file:find('/monsters/', 1, true) then noFam = noFam + 1 end end
  eq(noFam, 0, 'no family list yet: no monster voice')
  opcodes[124](nil, 124, { action = 'families', data = { v = 1, f = { beast = { 'wolf' }, undead = { 'ghoul' } } } })
  eq(getFamily('Wolf'), 'beast', 'the wolf is a beast')
  now = now + 1000
  handlers[g_map].onImpactText(nil, '10', S.MODE.DAMAGE_DEALT, S.TYPE.NORMAL, 10, 0, 202, { x = 104, y = 100, z = 7 })
  eq(played[#played].file:find('monsters/undead_hurt', 1, true) ~= nil, true, 'the ghoul you hit cries out')
  now = now + 1000
  handlers[g_map].onImpactText(nil, '7', S.MODE.DAMAGE_RECEIVED, S.TYPE.NORMAL, 7, 0, 0, me)
  eq(played[#played].file:find('monsters/beast_attack', 1, true) ~= nil, true, 'the nearest one (the wolf) snarls when you are hit')
  now = now + 2500
  handlers[Creature].onHealthPercentChange(ghoul, 0)
  local deathAt = 0
  for i, p in ipairs(played) do if p.file:find('monsters/undead_death', 1, true) then deathAt = i end end
  eq(deathAt > 0, true, 'the ghoul dies with an undead cry')
  local animalCycle
  for _, c in ipairs(cycles) do if c.ms == 1000 then animalCycle = c.fn end end
  local n3 = #played
  for _ = 1, 30 do now = now + 1000; animalCycle() end
  local idle = false
  for i = n3 + 1, #played do if played[i].file:find('_idle', 1, true) then idle = true end end
  eq(idle, true, 'a monster in view growled or moaned within 30 s')
  -- O1036: a telegraph in reach warns, a far one not; a potion drunk; an NPC trade; your death
  local function last() return played[#played].file end
  now = now + 5000
  eq(onTelegraph({ z = 7, tiles = { { x = 103, y = 101 } } }), true, 'a boss telegraph three tiles away warns')
  eq(last():find('events/warn_', 1, true) ~= nil, true, 'the warning sound')
  now = now + 5000
  eq(onTelegraph({ z = 7, tiles = { { x = 140, y = 100 } } }), false, 'a far one is silent')
  eq(onTelegraph({ z = 6, tiles = { { x = 100, y = 100 } } }), false, 'another floor is silent')
  now = now + 1000
  handlers[g_game].onTalk('Hero', 50, 1, 'Aaaah...', 0, { x = 100, y = 100, z = 7 })
  eq(last():find('events/potion_', 1, true) ~= nil, true, 'the potion words: a gulp')
  local n5 = #played
  now = now + 1000
  handlers[g_game].onTalk('Hero', 50, 1, 'hello', 0, { x = 100, y = 100, z = 7 })
  eq(#played, n5, 'other words are silent')
  handlers[g_game].onPlayerGoods(500, {})
  eq(#played, n5, 'goods with no trade open: silent')
  handlers[g_game].onOpenNpcTrade({})
  handlers[g_game].onPlayerGoods(500, {})
  eq(#played, n5, 'the first goods of a trade are the baseline')
  handlers[g_game].onPlayerGoods(380, {})
  eq(last():find('events/npc_buy', 1, true) ~= nil, true, 'less money: a buy')
  now = now + 1000
  handlers[g_game].onPlayerGoods(420, {})
  eq(last():find('events/npc_sell', 1, true) ~= nil, true, 'more money: a sale')
  handlers[g_game].onCloseNpcTrade()
  local n6 = #played
  handlers[g_game].onPlayerGoods(100, {})
  eq(#played, n6, 'after the trade closed: silent')
  handlers[LocalPlayer].onHealthChange(nil, 300, 500)
  handlers[LocalPlayer].onHealthChange(nil, 0, 500)
  eq(last():find('events/death', 1, true) ~= nil, true, 'your death')
  local n7 = #played
  now = now + 1000
  handlers[LocalPlayer].onHealthChange(nil, 0, 500)
  eq(#played, n7, 'still dead: no second sound')
  terminate()
end

-- 9. the click sound of a button (option "Interface", off by default). The base's UIButton:onMouseRelease answers whether the
-- button is pressed, which it still is while the signal runs, and a handler that answers true ends the signal: ours must
-- come before it. It never takes the click.
do
  local saved = { connect, disconnect, g_settings.getNode }
  function connect(obj, slots, front)
    for signal, slot in pairs(slots) do
      if obj[signal] == nil then obj[signal] = {}
      elseif type(obj[signal]) == 'function' then obj[signal] = { obj[signal] } end
      table.insert(obj[signal], front and 1 or #obj[signal] + 1, slot)
    end
  end
  function disconnect(obj, slots)
    for signal, slot in pairs(slots) do
      for i, f in ipairs(type(obj[signal]) == 'table' and obj[signal] or {}) do
        if f == slot then table.remove(obj[signal], i) break end
      end
    end
  end
  g_settings.getNode = function(name) return name == 'chaosSound' and { ui = true } or nil end
  local based = 0
  UIButton = { onMouseRelease = function(self) based = based + 1; return self:isPressed() end }
  local button = { isPressed = function() return true end, isEnabled = function() return true end, containsPoint = function() return true end }
  local function click(with)
    for _, f in ipairs(UIButton.onMouseRelease) do if f(button, { x = 1, y = 1 }, with) then return end end
  end
  played = {}
  init()
  now = now + 100000
  click(MouseLeftButton)
  eq(#played, 1, 'a click plays')
  eq(#played > 0 and played[1].file:find('ui', 1, true) ~= nil, true, 'the click sound')
  eq(based, 1, 'the base handler still runs')
  now = now + 1000
  click(2)
  eq(#played, 1, 'the right button is silent')
  terminate()
  eq(#UIButton.onMouseRelease, 1, 'only the base handler is left')
  connect, disconnect, g_settings.getNode = saved[1], saved[2], saved[3]
end

print(string.format('chaossound_test: %d checks, %d failed', checks, fails))
os.exit(fails == 0 and 0 or 1)
