-- luajit soundlogic_test.lua && lua5.3 soundlogic_test.lua (from anywhere; CI runs it from the repo root)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'soundlevels.lua')
dofile(dir .. 'effectsounds.lua')
dofile(dir .. 'soundlogic.lua')
dofile(dir .. '../game_visualfx/visualfx_logic.lua')
local S = ChaosSoundLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function near(a, b, what) eq(a ~= nil and math.abs(a - b) < 1e-9, true, what .. ' (' .. tostring(a) .. ' vs ' .. tostring(b) .. ')') end

-- ---------------------------------------------------------------- the files
-- every file a set names is on disk, and every file on disk is named by a set (or the quiet ones are not forgotten)
local function exists(path)
  local f = io.open(path, 'rb')
  if f then f:close() end
  return f ~= nil
end
local named = {}
for _, f in ipairs(S.allFiles()) do
  named[f] = true
  eq(exists(dir .. 'sounds/' .. f .. '.ogg'), true, 'file ' .. f .. '.ogg exists')
end
do
  local csv = io.open(dir .. '../../../tools/sfx_sources.csv', 'rb')
  local text = csv and csv:read('*a') or ''
  if csv then csv:close() end
  local rows = 0
  for name in text:gmatch('\n([%w_]+),') do
    rows = rows + 1
    eq(named[name], true, 'csv row ' .. name .. ' is used by a set')
  end
  -- the world sounds (O888): their own csv, files in sounds/world/
  local wcsv = io.open(dir .. '../../../tools/world_sfx_sources.csv', 'rb')
  local wtext = wcsv and wcsv:read('*a') or ''
  if wcsv then wcsv:close() end
  for name in wtext:gmatch('\n([%w_]+),') do
    rows = rows + 1
    eq(named['world/' .. name], true, 'world csv row ' .. name .. ' is used by a set')
  end
  -- the monster sounds (O891): their own csv, files in sounds/monsters/
  local mcsv = io.open(dir .. '../../../tools/monster_sfx_sources.csv', 'rb')
  local mtext = mcsv and mcsv:read('*a') or ''
  if mcsv then mcsv:close() end
  for name in mtext:gmatch('\n([%w_]+),') do
    rows = rows + 1
    eq(named['monsters/' .. name], true, 'monster csv row ' .. name .. ' is used by a set')
  end
  eq(rows, #S.allFiles(), 'the csvs have a row for each file of the sets')
end
-- the world rows: file -> rate, length (columns rate and length_ms of world_sfx_sources.csv)
local worldRows = {}
for csvName, prefix in pairs({ ['world_sfx_sources.csv'] = 'world/', ['monster_sfx_sources.csv'] = 'monsters/' }) do
  local f = io.open(dir .. '../../../tools/' .. csvName, 'rb')
  local text = f and f:read('*a') or ''
  if f then f:close() end
  for line in text:gmatch('[^\n]+') do
    local name = line:match('^([%w_]+),')
    -- start_ms, length_ms, rate, fade_in_ms, lufs: the five numbers after the licence
    local len, rate = line:gsub(',own work,', ',CC0 1.0,'):match(',CC0 1%.0,%d+,(%d+),(%d+),')
    if name and len then worldRows[prefix .. name] = { len = tonumber(len), rate = tonumber(rate) } end
  end
end
for key, set in pairs(S.SETS) do
  eq(#set.files >= 1, true, key .. ' has files')
  eq(set.gain > 0 and set.gain <= 1, true, key .. ' gain in range')
  eq(set.gap > 0 and set.ms > 0, true, key .. ' gap and length')
  local ok = false
  for _, g in ipairs(S.GROUPS) do if g == set.group then ok = true end end
  eq(ok, true, key .. ' group is known')
end

-- ---------------------------------------------------------------- theme mapping
local themes = VisualFxLogic.EFFECT_THEME
local function ev(id) return (S.effectEvent(id, themes)) end
eq(ev(5), 'fire', 'explosion area (5) is fire')          -- THEME_IDS fire {5, 7}
eq(ev(37), 'fire', 'effect 37 is fire')
eq(ev(44), 'ice', 'frost effect (42-44) is ice')
eq(ev(12), 'energy', 'energy effect 12')
eq(ev(11), 'energy', 'arcane plays the energy set')
eq(ev(8), 'holy', 'holy effect 8')
eq(ev(18), 'death', 'death effect 18')
eq(ev(395), 'death', 'shadow plays the death set')
eq(ev(35), 'earth', 'earth effect 35')
eq(ev(9), 'earth', 'poison plays the earth set')
eq(ev(10), 'physical', 'physical effect 10')
eq(ev(15), 'heal', 'healing effect 15')
eq(ev(1), nil, 'blood is silent')
eq(ev(2), nil, 'water is silent')
eq(ev(99999), nil, 'unknown effect is silent')
eq(ev(nil), nil, 'nil effect is silent')
-- O1036: the effects after 854 by their element (effectsounds.lua from spell_fx_elements.csv)
eq(ev(3404), 'ice', 'a glacier breath (ice) plays the ice set')
eq(ev(2888), 'earth', 'mega venom wasps (earth)')
eq(ev(3508), 'holy', 'a sunbeam lance (holy)')
eq(ev(5144), nil, 'the burn loop of the status layer is silent')
eq(ev(3), 'block', 'feedback ids are unchanged')
do
  local n = 0
  for id, theme in pairs(S.EFFECT_SOUND) do
    n = n + 1
    eq(id > 854, true, 'effect sound ' .. id .. ' after 854')
    eq(S.THEME_SOUND[theme] ~= nil, true, 'effect sound theme ' .. theme .. ' plays a set')
  end
  eq(n > 3000, true, 'the newer effects are named: ' .. n)
end
eq(ev('x'), nil, 'junk effect is silent')
do
  local k, own = S.effectEvent(3, themes)
  eq(k, 'block', 'stock block hit is a block'); eq(own, true, 'a block counts on the own tile only')
  k, own = S.effectEvent(416, themes)
  eq(k, 'dodge', 'dodge whoosh is a dodge'); eq(own, true, 'a dodge counts on the own tile only')
  k, own = S.effectEvent(5, themes)
  eq(own, false, 'a spell is not own-tile only')
  eq(S.effectEvent(5, nil), nil, 'no theme table: silent')
end
-- every theme of the visual effects table either plays a set or is on the silent list; every mapped set exists
do
  local silent = { blood = true, water = true }
  for theme in pairs(VisualFxLogic.THEME_IDS) do
    eq(S.THEME_SOUND[theme] ~= nil or silent[theme] == true, true, 'theme ' .. theme .. ' is mapped or silent')
  end
  for theme, key in pairs(S.THEME_SOUND) do
    eq(S.SETS[key] ~= nil, true, 'theme ' .. theme .. ' -> set ' .. key .. ' exists')
    eq(VisualFxLogic.THEME_IDS[theme] ~= nil, true, 'theme ' .. theme .. ' is a theme of game_visualfx')
  end
  -- the eight elements of the brief
  for _, k in ipairs({ 'fire', 'ice', 'energy', 'holy', 'death', 'earth', 'physical', 'heal' }) do
    eq(S.SETS[k] ~= nil and S.SETS[k].group == 'spells', true, 'element set ' .. k)
  end
end

-- ---------------------------------------------------------------- damage numbers and the mode/type numbers
eq(S.MODE.DAMAGE_DEALT, VisualFxLogic.MODE.DAMAGE_DEALT, 'mode dealt = visualfx')
eq(S.MODE.DAMAGE_RECEIVED, VisualFxLogic.MODE.DAMAGE_RECEIVED, 'mode received = visualfx')
eq(S.MODE.DAMAGE_OTHERS, VisualFxLogic.MODE.DAMAGE_OTHERS, 'mode others = visualfx')
eq(S.TYPE.CRITICAL, VisualFxLogic.TYPE.CRITICAL, 'type critical = visualfx')
eq(S.impactEvent(21, 0, 50), 'hit', 'your hit')
eq(S.impactEvent(21, 1, 50), 'crit', 'your critical hit')
eq(S.impactEvent(21, 2, 50), nil, 'a burn tick is silent')
eq(S.impactEvent(21, 4, 50), nil, 'mana gain is silent')
eq(S.impactEvent(21, 5, 50), nil, 'energy shield is silent')
eq(S.impactEvent(22, 0, 50), 'hurt', 'a hit you take')
eq(S.impactEvent(22, 1, 50), 'hurt', 'a critical you take')
eq(S.impactEvent(22, 2, 50), nil, 'a tick you take is silent')
eq(S.impactEvent(25, 0, 50), nil, 'other players numbers are silent')
eq(S.impactEvent(23, 0, 50), nil, 'healing numbers are silent')
eq(S.impactEvent(24, 0, 50), nil, 'experience is silent')
eq(S.impactEvent(21, 0, 0), nil, 'a zero hit is silent')
eq(S.impactEvent(21, nil, 5), 'hit', 'an older server (no type) still plays a hit')
eq(S.impactEvent(nil, 0, 5), nil, 'no mode is silent')

-- ---------------------------------------------------------------- kills
do
  local hits = S.newHits()
  S.noteHit(hits, 7, 1000)
  eq(S.isMyKill(hits, 8, 1100), false, 'a creature you did not hit')
  eq(S.isMyKill(hits, 7, 2000), true, 'a creature you hit a second ago')
  eq(S.isMyKill(hits, 7, 2100), false, 'one kill sounds once')
  S.noteHit(hits, 9, 1000)
  eq(S.isMyKill(hits, 9, 1000 + S.KILL_WINDOW + 1), false, 'too long after your last hit')
  S.noteHit(hits, 0, 1000); S.noteHit(hits, nil, 1000)
  eq(next(hits), nil, 'creature id 0 / nil is not kept')
  S.noteHit(hits, 5, 0); S.noteHit(hits, 6, 5000)
  S.prune(hits, 5000)
  eq(hits[5], nil, 'prune drops the old'); eq(hits[6], 5000, 'prune keeps the new')
end

-- ---------------------------------------------------------------- loot
eq(S.lootEvent({ { rank = 3 } }, false), nil, 'Magic is silent')
eq(S.lootEvent({ { rank = 4 } }, false), 'loot_rare', 'Rare')
eq(S.lootEvent({ { rank = 5 }, { rank = 4 } }, false), 'loot_great', 'the best drop decides: Legendary')
eq(S.lootEvent({ { rank = 10 } }, false), 'loot_great', 'Divine')
eq(S.lootEvent({ { rank = 100 }, { rank = 4 } }, false), 'loot_unique', 'unique')
eq(S.lootEvent({ { rank = 100 } }, true), nil, 'the loot filter already sounded an alert: silent')
eq(S.lootEvent({}, false), nil, 'no drops')
eq(S.lootEvent(nil, false), nil, 'no table')
eq(S.lootEvent({ 'junk', { text = 'x' } }, false), nil, 'junk rows')

-- ---------------------------------------------------------------- settings
do
  local d = S.normalize(nil)
  eq(d.enabled, true, 'on by default'); eq(d.volume, 'normal', 'normal volume'); eq(d.combat, true, 'combat on')
  eq(d.spells, true, 'spells on'); eq(d.events, true, 'events on'); eq(d.ui, false, 'interface sounds are off by default')
  local t = S.normalize({ enabled = false, volume = 'loud', ui = true, combat = 'yes', spells = false })
  eq(t.enabled, false, 'off is kept'); eq(t.volume, 'loud', 'volume kept'); eq(t.ui, true, 'ui on kept')
  eq(t.combat, true, 'junk -> default'); eq(t.spells, false, 'false kept')
  eq(S.normalize({ volume = 'deafening' }).volume, 'normal', 'junk volume -> normal')
  eq(S.normalize('x').enabled, true, 'not a table -> defaults')
end

-- ---------------------------------------------------------------- distance
near(S.distanceGain(0), 1, 'on the player: full')
near(S.distanceGain(1), 1, 'next to the player: full')
near(S.distanceGain(S.MAX_DIST), S.MIN_FADE, 'at the edge: the minimum')
eq(S.distanceGain(S.MAX_DIST + 0.5), nil, 'beyond: skipped')
eq(S.distanceGain(5) < 1 and S.distanceGain(5) > S.MIN_FADE, true, 'in between: faded')
eq(S.distanceGain(3) > S.distanceGain(6), true, 'farther is quieter')
eq(S.distance({ x = 10, y = 10, z = 7 }, { x = 13, y = 8, z = 7 }), 3, 'distance is the bigger axis')
eq(S.distance({ x = 10, y = 10, z = 7 }, { x = 10, y = 10, z = 8 }) > S.MAX_DIST, true, 'another floor is out of reach')
eq(S.distance(nil, { x = 1, y = 1, z = 1 }), 0, 'no position: 0')

-- ---------------------------------------------------------------- the mixer
local function seq(list)
  local i = 0
  return function(n) i = i % #list + 1; return math.min(list[i], n) end
end
do
  local m = S.newMixer()
  local path, gain = S.request(m, 'fire', 0, { rand = seq({ 1 }) })
  eq(path, S.DIR .. 'fire_1.ogg', 'first variant')
  near(gain, S.SETS.fire.gains[1] * S.VOLUMES.normal, 'gain = file gain x volume')
  eq(select(2, S.request(m, 'fire', 100, {})), 'gap', 'the same event inside its gap')
  eq(S.request(m, 'fire', 200, { rand = seq({ 1 }) }) ~= nil, true, 'after the gap it plays')
  eq(select(2, S.request(m, 'nothing', 0, {})), 'unknown', 'unknown event')
end
-- variants: never the same file twice in a row, and every file comes up
do
  local m = S.newMixer()
  local last, seen, repeats = nil, {}, 0
  math.randomseed(7)
  for i = 1, 300 do
    local p = S.request(m, 'ice', i * 1000)
    if p == last then repeats = repeats + 1 end
    last = p; seen[p] = true
  end
  eq(repeats, 0, 'no variant twice in a row')
  local n = 0
  for _ in pairs(seen) do n = n + 1 end
  eq(n, 3, 'all three ice variants are used')
  -- a one-file set always plays its file
  eq(S.request(m, 'levelup', 1e6, {}), S.DIR .. 'levelup.ogg', 'one file')
end
-- off switches and volume
do
  local m = S.newMixer()
  eq(select(2, S.request(m, 'hit', 0, { settings = S.normalize({ enabled = false }) })), 'off', 'master switch off')
  eq(select(2, S.request(m, 'hit', 0, { settings = S.normalize({ combat = false }) })), 'off', 'combat group off')
  eq(S.request(m, 'fire', 0, { settings = S.normalize({ combat = false }) }) ~= nil, true, 'other groups unaffected')
  eq(select(2, S.request(m, 'ui_click', 0, {})), 'off', 'interface sounds are off by default')
  eq(S.request(m, 'ui_click', 0, { settings = S.normalize({ ui = true }) }) ~= nil, true, 'interface sounds when switched on')
  eq(select(2, S.request(m, 'goal', 0, { volume = 0 })), 'mute', 'the client channel gain 0 mutes')
  local _, g1 = S.request(S.newMixer(), 'goal', 0, { volume = 1 })
  local _, g2 = S.request(S.newMixer(), 'goal', 0, { volume = 0.5 })
  near(g2, g1 / 2, 'the channel gain scales the gain')
  local _, gl = S.request(S.newMixer(), 'goal', 0, { settings = S.normalize({ volume = 'loud' }) })
  local _, gq = S.request(S.newMixer(), 'goal', 0, { settings = S.normalize({ volume = 'quiet' }) })
  eq(gl > g1 and g1 > gq, true, 'loud > normal > quiet')
  eq(gl <= 1, true, 'the gain never goes over 1')
end
-- distance in the mixer
do
  local m = S.newMixer()
  eq(select(2, S.request(m, 'fire', 0, { dist = S.MAX_DIST + 2 })), 'far', 'an event off screen is skipped')
  local _, near1 = S.request(m, 'ice', 0, { dist = 0 })
  local _, far1 = S.request(m, 'earth', 0, { dist = 8 })
  eq(near1 > 0 and far1 > 0 and far1 < 0.6 * S.VOLUMES.normal, true, 'a far event is quieter')
  eq(select(2, S.request(m, 'fire', 10, { dist = S.MAX_DIST + 2 })), 'far', 'a skipped event does not start the gap')
  eq(S.request(m, 'fire', 10, { dist = 2 }) ~= nil, true, 'and the next near one plays')
end
-- an area spell on 20 monsters: 20 hit numbers and 20 effects in one frame play a few sounds
do
  local m = S.newMixer()
  local played = 0
  for i = 1, 20 do
    -- the effect of each tile, then the number of each monster, all at the same ms
    if S.request(m, 'fire', 1000, { dist = 3 }) then played = played + 1 end
    if S.request(m, 'hit', 1000, { dist = 0 }) then played = played + 1 end
  end
  eq(played <= S.BURST_MAX, true, 'an area spell plays at most BURST_MAX sounds (' .. played .. ')')
  eq(played >= 1, true, 'but not none')
  -- the burst passes; later it plays again
  eq(S.request(m, 'fire', 1000 + S.BURST_MS + 200, { dist = 3 }) ~= nil, true, 'plays again after the burst window')
end
-- a long fight: sounds per second are bounded for ordinary events
do
  local m = S.newMixer()
  local played = 0
  local t = 0
  while t < 3000 do -- 3 s, a hit and four spell sets every 25 ms
    for _, k in ipairs({ 'hit', 'fire', 'ice', 'earth', 'holy' }) do
      -- distinct times: a new ms each call so only the limits stop it
      if S.request(m, k, t, { dist = 2 }) then played = played + 1 end
    end
    t = t + 25
  end
  eq(played <= 3 * S.SECOND_MAX + 3, true, 'at most about ' .. S.SECOND_MAX .. ' ordinary sounds a second (' .. played .. ' in 3 s)')
  eq(played >= 6, true, 'and the fight is not silent (' .. played .. ')')
end
-- the cap on sounds sounding at once; an important event goes above it
do
  local m = S.newMixer()
  m.active = {}
  for i = 1, S.MAX_ACTIVE do m.active[i] = { at = 5000 } end
  eq(select(2, S.request(m, 'ice', 1000, {})), 'cap', 'the cap stops an ordinary sound')
  eq(S.request(m, 'levelup', 1000, {}) ~= nil, true, 'a level up goes above the cap')
  for i = 1, S.HARD_CAP do m.active[i] = { at = 5000 } end
  eq(select(2, S.request(m, 'loot_rare', 2000, {})), 'cap', 'but not above the hard cap')
  eq(S.request(m, 'ice', 6000, {}) ~= nil, true, 'sounds that ended free their place')
end
-- important events are not eaten by the burst rule the way fluff is
do
  local m = S.newMixer()
  for _, k in ipairs({ 'hit', 'fire', 'ice' }) do eq(S.request(m, k, 50, { dist = 1 }) ~= nil, true, 'burst fill ' .. k) end
  eq(select(2, S.request(m, 'earth', 50, { dist = 1 })), 'burst', 'the 4th ordinary sound in a burst is dropped')
  eq(S.request(m, 'kill', 50, { dist = 1 }) ~= nil, true, 'a kill still sounds')
  eq(S.request(m, 'crit', 50, { dist = 1 }) ~= nil, true, 'a crit still sounds')
  eq(select(2, S.request(m, 'goal', 50, { dist = 1 })), 'burst', 'but the burst bonus is limited too')
end
-- a clean state: a new mixer has no memory
do
  local m = S.newMixer()
  eq(next(m.last), nil, 'new mixer: no last')
  eq(#m.active, 0, 'new mixer: nothing active')
end

-- live sources: a stuck one is stopped after its length + slack, an ended one is let go, the list is bounded
do
  local list = {}
  local a, b, c = { n = 'a' }, { n = 'b' }, { n = 'c' }
  S.track(list, a, 1000, 500)
  S.track(list, b, 1000, 5000)
  S.track(list, nil, 1000, 5000)
  eq(#list, 2, 'a nil source is not tracked')
  eq(#S.reap(list, 2000, nil), 0, 'nothing is due inside length + slack')
  local due = S.reap(list, 1000 + 500 + S.REAP_SLACK, nil)
  eq(#due, 1, 'one is due after its length + slack')
  eq(due[1], a, 'the short one')
  eq(#list, 1, 'the other stays')
  S.track(list, c, 1000, 100)
  local ended = { [c] = true }
  eq(#S.reap(list, 1200, function(src) return not ended[src] end), 0, 'an ended source is let go, not stopped')
  eq(#list, 1, 'only the running one is left')
  eq(#S.reap(list, 0, function() error('boom') end), 0, 'a failing probe keeps the source')
  eq(#list, 1, 'still tracked after a failing probe')
  for i = 1, S.MAX_TRACKED + 10 do S.track(list, { i }, 1000, 100) end
  eq(#list, S.MAX_TRACKED, 'the list is bounded')
end

-- ---------------------------------------------------------------- world sounds (O888)
do
  local msg = { v = 1, door = { wood = { o = { 1211 }, c = { 1210, 1209 } }, iron = { o = { 5106 }, c = { 5105 } },
    stone = { o = { 1224 }, c = { 1223 } }, fence = { o = { 1540 }, c = { 1539 } }, curtain = { o = { 2001 }, c = { 2000 } } },
    lever = { 1945, 1946 }, chest = { 1740, 'x', -3, 2.5 }, crate = { 1739 }, drawer = { 1716 }, coffin = { 1740, 7520 } }
  local idx = S.worldIndex(msg)
  eq(idx[1211].kind, 'door', 'an open wooden door')
  eq(idx[1211].open, true, 'open')
  eq(idx[1210].open, false, 'closed')
  eq(idx[5105].mat, 'iron', 'iron bars')
  eq(idx[1945].kind, 'lever', 'a lever')
  eq(S.containerKey(idx, 1740), 'chest', 'a chest (the first list naming an id wins)')
  eq(S.containerKey(idx, 7520), 'coffin', 'a coffin')
  eq(S.containerKey(idx, 1716), 'drawer', 'a drawer')
  eq(S.containerKey(idx, 1988), nil, 'a backpack is silent')
  eq(S.containerKey(idx, 1211), nil, 'a door is no container')
  local n = 0
  for _ in pairs(idx) do n = n + 1 end
  eq(n, 17, 'bad ids are dropped')
  eq(next(S.worldIndex({ v = 2, lever = { 1945 } })), nil, 'another version: empty')
  eq(next(S.worldIndex('x')), nil, 'not a table: empty')

  eq(S.transformKey(idx, 1210, 1211), 'door_wood_open', 'closed -> open: open')
  eq(S.transformKey(idx, 1211, 1210), 'door_wood_close', 'open -> closed: close')
  eq(S.transformKey(idx, 1209, 1210), nil, 'two closed states (a lock): silent')
  eq(S.transformKey(idx, 5105, 5106), 'door_iron_open', 'iron')
  eq(S.transformKey(idx, 1224, 1223), 'door_stone_close', 'stone')
  eq(S.transformKey(idx, 1539, 1540), 'door_fence_open', 'fence')
  eq(S.transformKey(idx, 2000, 2001), 'door_curtain', 'curtain one way')
  eq(S.transformKey(idx, 2001, 2000), 'door_curtain', 'curtain the other way')
  eq(S.transformKey(idx, 1945, 1946), 'lever', 'lever')
  eq(S.transformKey(idx, 1211, 1211), nil, 'same id (a tile sent again): silent')
  eq(S.transformKey(idx, 1945, 1211), nil, 'a lever and a door: silent')
  eq(S.transformKey(idx, 100, 1211), nil, 'an unknown item: silent')
  for key in pairs({ door_wood_open = 1, door_wood_close = 1, door_iron_open = 1, door_iron_close = 1, door_stone_open = 1,
      door_stone_close = 1, door_fence_open = 1, door_fence_close = 1, door_curtain = 1, lever = 1, chest = 1, crate = 1,
      drawer = 1, coffin = 1 }) do
    eq(S.SETS[key] ~= nil and S.SETS[key].group, 'world', key .. ' is a world set')
  end

  -- the tile watch: a door used is the old item leaving and the new one coming on the same tile at once
  local w = S.newWatch()
  local key = S.posKey({ x = 100, y = 200, z = 7 })
  eq(key, '100,200,7', 'position key')
  eq(S.posKey(nil), nil, 'no position')
  S.noteRemoved(w, idx, key, 1210, 1000)
  eq(S.noteAdded(w, idx, key, 1211, 1010), 'door_wood_open', 'the door opened')
  eq(S.noteAdded(w, idx, key, 1210, 1020), nil, 'nothing left on the tile: an add alone is silent')
  S.noteRemoved(w, idx, key, 1211, 2000)
  eq(S.noteAdded(w, idx, '1,1,7', 1210, 2001), nil, 'another tile: silent')
  eq(S.noteAdded(w, idx, key, 1210, 2000 + S.TRANSFORM_MS + 1), nil, 'too late: silent (a tile that came back into view)')
  S.noteRemoved(w, idx, key, 1988, 3000)
  eq(w.gone[key], nil, 'an item not named is not kept')
  S.noteRemoved(w, idx, key, 1945, 4000)
  S.pruneWatch(w, 4000 + S.TRANSFORM_MS + 1)
  eq(w.gone[key], nil, 'pruned')
  -- a walk: tiles leave the view (removed) and others come (added): never a sound
  local walk = S.newWatch()
  local played = 0
  for x = 1, 20 do
    S.noteRemoved(walk, idx, x .. ',1,7', 1210, 5000)
    if S.noteAdded(walk, idx, x .. ',2,7', 1211, 5000) then played = played + 1 end
  end
  eq(played, 0, 'a walk past doors is silent')

  -- the mixer plays a world set in the world group, and the group switch silences it
  local m = S.newMixer()
  local path = S.request(m, 'door_iron_open', 0, { settings = S.normalize(nil), rand = function() return 1 end })
  eq(path, S.DIR .. 'world/door_iron_open.ogg', 'the world file path')
  eq(select(2, S.request(S.newMixer(), 'chest', 0, { settings = S.normalize({ world = false }) })), 'off', 'world off: silent')
  eq(S.normalize(nil).world, true, 'world sounds on by default')
  eq(S.normalize({ world = false }).world, false, 'world saved off')
end

-- animals (O888)
do
  eq(S.animalKey('Sheep'), 'animal_sheep', 'Sheep by name')
  eq(S.animalKey('Black Sheep'), 'animal_sheep', 'Black Sheep')
  eq(S.animalKey('Chicken'), 'animal_chicken', 'Chicken')
  eq(S.animalKey('Vampire Pig'), nil, 'a monster named like an animal stays quiet')
  eq(S.animalKey(nil), nil, 'no name')
  local st = S.newAnimals()
  local rand = function(a, b) return a end
  local list = { { id = 1, name = 'Pig', dist = 3 }, { id = 2, name = 'Chicken', dist = 5 }, { id = 3, name = 'Rat', dist = 1 },
    { id = 4, name = 'Sheep', dist = 12 } }
  eq(S.animalPick(st, list, 0, rand), nil, 'first sight: no call yet')
  eq(st.next[1], S.ANIMAL_MIN_MS / 2, 'first call time')
  eq(st.next[4], nil, 'too far: not kept')
  eq(st.next[3], nil, 'not an animal: not kept')
  local k, d = S.animalPick(st, list, S.ANIMAL_MIN_MS / 2, rand)
  eq(k, 'animal_pig', 'the nearest due animal calls')
  eq(d, 3, 'at its distance')
  eq(S.animalPick(st, list, S.ANIMAL_MIN_MS / 2 + 100, rand), nil, 'the gap holds the chicken back')
  local k2 = S.animalPick(st, list, S.ANIMAL_MIN_MS / 2 + S.ANIMAL_GAP, rand)
  eq(k2, 'animal_chicken', 'then the chicken')
  S.animalPick(st, { { id = 2, name = 'Chicken', dist = 5 } }, 20000, rand)
  eq(st.next[1], nil, 'a creature gone is forgotten')
  -- ten minutes with six animals in view: calls are spread out
  local s2, calls, t = S.newAnimals(), 0, 0
  local herd = {}
  for i = 1, 6 do herd[i] = { id = i, name = 'Sheep', dist = i } end
  math.randomseed(7)
  while t < 600000 do
    if S.animalPick(s2, herd, t) then calls = calls + 1 end
    t = t + 1000
  end
  eq(calls <= 600000 / S.ANIMAL_GAP and calls >= 600000 / S.ANIMAL_MAX_MS, true, 'ten minutes of a herd: ' .. calls .. ' calls')
  for _, key in pairs(S.ANIMALS) do
    eq(S.SETS[key] ~= nil and S.SETS[key].group, 'world', key .. ' is a world set')
  end
end

-- every sound decodes to the engine's cache size or less (mono 16 bit): the engine streams a longer one
do
  for key, set in pairs(S.SETS) do
    if set.group == 'world' or set.group == 'monsters' then
      -- a world or monster sound is 22050 or 44100 Hz (gen_world_sfx.py, gen_monster_sfx.py); the set's ms covers its longest file
      for _, f in ipairs(set.files) do
        local row = worldRows[f]
        eq(row ~= nil, true, key .. ': ' .. f .. ' has a world csv row')
        if row then
          eq(row.len / 1000 * row.rate * 2 <= 100000, true, f .. ' fits the engine cache (MAX_CACHE_SIZE 100000 bytes)')
          eq(set.ms >= row.len, true, key .. ' ms covers ' .. f)
        end
      end
    else
      -- the event sounds (O1036, gen_event_sounds.py) are 22050 Hz, the recorded picks and the heavy layer 44100
      local rate = (set.dir and set.dir:find('/events/', 1, true)) and 22050 or 44100
      eq(set.ms / 1000 * rate * 2 <= 100000, true, key .. ' fits the engine cache (MAX_CACHE_SIZE 100000 bytes)')
    end
  end
end

-- O1036: the levels and the mix. Every file has a level (soundlevels.lua, gen_sound_levels.py), every file of a set
-- sounds at the set's db at the normal volume (within the clamp to 1 of a file too quiet for it), and the kinds sit in
-- their order: footsteps (game_chaosfootsteps) under the hits, the hits under the monster voices, the rewards on top
do
  local function key(set, f) return S.levelKey(set, f) end
  local function loud(set, i)  -- dB the file sounds at in the game, normal volume
    return ChaosSoundLevels[key(set, set.files[i])] + 20 * math.log(set.gains[i] * 0.7) / math.log(10)
  end
  for name, set in pairs(S.SETS) do
    for i, f in ipairs(set.files) do
      eq(type(ChaosSoundLevels[key(set, f)]), 'number', name .. ': ' .. f .. ' has a level')
      eq(set.gains[i] > 0 and set.gains[i] <= 1, true, name .. ': gain of ' .. f .. ' in range')
      if ChaosSoundLevels[key(set, f)] then
        local l = loud(set, i)
        eq(l <= set.db + 0.01, true, name .. ': ' .. f .. ' not over its db (' .. l .. ')')
        -- a file may fall short of its db only when its gain is already 1 (too quiet a recording for the set)
        if l < set.db - 0.01 then eq(set.gains[i], 1, name .. ': ' .. f .. ' short of its db only at gain 1') end
      end
    end
  end
  local function median(names)
    local all = {}
    for _, n in ipairs(names) do
      local set = S.SETS[n]
      for i = 1, #set.files do all[#all + 1] = loud(set, i) end
    end
    table.sort(all)
    return all[math.floor((#all + 1) / 2)]
  end
  local hits = median({ 'hit', 'block', 'dodge', 'hurt' })
  local voices = median({ 'm_humanoid_attack', 'm_beast_hurt', 'm_undead_death', 'm_demon_attack' })
  eq(hits > -26.5, true, 'the hits over the own footsteps (-26.5): ' .. hits)
  eq(voices > hits, true, 'the monster voices over the hits: ' .. voices .. ' > ' .. hits)
  eq(median({ 'crit', 'kill' }) > hits, true, 'a crit or a kill over a plain hit')
  eq(S.SETS.loot_unique.db > S.SETS.loot_rare.db, true, 'a unique over a rare drop')
  eq(S.SETS.ui_click.db < hits, true, 'the interface under the fight')
  -- the pitch: the fight and the voices bend a little each play, the events and the interface never
  local m = S.newMixer()
  local _, _, p1 = S.request(m, 'hit', 0, { pitchRand = function() return 1 end })
  near(p1, 1 + S.PITCH.combat, 'the top of the hit spread')
  local _, _, p2 = S.request(S.newMixer(), 'levelup', 0, { pitchRand = function() return 1 end })
  eq(p2, 1, 'an event keeps its pitch')
  local _, _, p3 = S.request(S.newMixer(), 'm_humanoid_hurt', 0, { pitchRand = function() return 0 end })
  near(p3, 1 - S.HUMANOID_PITCH, 'a humanoid bends the most')
  eq(S.HUMANOID_PITCH > S.PITCH.monsters, true, 'humanoid over the other monsters')
  -- the cuts: a humanoid says three different grunts
  eq(#S.SETS.m_humanoid_attack.files, 3, 'three humanoid attack cuts')
  eq(S.SETS.m_humanoid_attack.files[3], 'monsters/humanoid_attack_3', 'the third cut')
  eq(#S.SETS.m_golem_attack.files, 1, 'a family with one cut')
  for _, p in ipairs(S.synthFiles()) do
    eq(exists(dir .. p:gsub('^/modules/game_chaossound/', '')), true, p .. ' exists')
  end
  -- the new moments have their sets
  for _, k in ipairs({ 'warn', 'potion', 'player_death', 'quest_step', 'quest_done', 'npc_buy', 'npc_sell' }) do
    eq(S.SETS[k] ~= nil, true, 'event set ' .. k)
  end
end

-- O872: the heavy layer: synthesised files in synth/ (not in sfx_sources.csv), under your crit and kill only
do
  local synth = {}
  for _, p in ipairs(S.synthFiles()) do
    if p:find('/synth/', 1, true) then synth[#synth + 1] = p end
  end
  eq(#synth, 3, 'three heavy variants')
  for _, p in ipairs(synth) do
    eq(p:find('/modules/game_chaossound/synth/', 1, true) == 1, true, p .. ' is in synth/')
    eq(exists(dir .. p:gsub('^/modules/game_chaossound/', '')), true, p .. ' exists')
  end
  for _, f in ipairs(S.allFiles()) do eq(f:find('^heavy_') == nil, true, 'no heavy file among the recorded picks: ' .. f) end
  eq(S.layerOf('crit'), 'heavy', 'a crit has the heavy layer') eq(S.layerOf('kill'), 'heavy', 'a kill too')
  eq(S.layerOf('hit'), nil, 'a plain hit has none') eq(S.layerOf('hurt'), nil, 'a hit you take has none')
  eq(S.layerOf('heavy'), nil, 'the layer has no layer (no loop)')
  eq(S.SETS.heavy.group, 'combat', 'the combat switch mutes it')
  local m = S.newMixer()
  local p = S.request(m, 'heavy', 0, { rand = seq({ 2 }) })
  eq(p, '/modules/game_chaossound/synth/heavy_2.ogg', 'the path is the synth folder')
  eq(select(2, S.request(m, 'heavy', 50, {})), 'gap', 'a spray of crits is one thump')
end

-- ---------------------------------------------------------------- monster families (O891)
do
  eq(#S.FAMILIES, 13, 'thirteen families')
  local fams = {}
  for _, f in ipairs(S.FAMILIES) do fams[f] = true end
  for _, f in ipairs(S.IDLE_FAMILIES) do eq(fams[f], true, 'idle family ' .. f .. ' is a family') end
  local n = 0
  for _, fam in ipairs(S.FAMILIES) do
    for _, ev in ipairs({ 'attack', 'hurt', 'death' }) do
      local key = S.monsterKey(fam, ev)
      eq(key, 'm_' .. fam .. '_' .. ev, fam .. ' ' .. ev .. ' has a set')
      if key then
        n = n + 1
        eq(S.SETS[key].group, 'monsters', key .. ' is a monster set')
        eq(S.SETS[key].voice, true, key .. ' counts as a voice')
      end
    end
  end
  eq(n, 39, 'attack, hurt and death of every family')
  eq(S.monsterKey('beast', 'idle'), 'm_beast_idle', 'beasts growl while they stand')
  eq(S.monsterKey('golem', 'idle'), nil, 'a golem stands silent')
  eq(S.monsterKey('dragonkin', 'attack'), nil, 'unknown family')
  eq(S.monsterKey(nil, 'attack'), nil, 'no family')
  -- the server's message
  local idx = S.familyIndex({ v = 1, f = { undead = { 'skeleton', 'Ghoul' }, beast = { 'wolf' }, unknown = { 'x' },
    ice = { 5, '' } } })
  eq(idx.skeleton, 'undead', 'skeleton is undead')
  eq(idx.ghoul, 'undead', 'names in lower case')
  eq(idx.wolf, 'beast', 'wolf is a beast')
  eq(idx.x, nil, 'an unknown family is dropped')
  eq(S.familyOf(idx, 'Wolf'), 'beast', 'lookup by the creature name in any case')
  eq(S.familyOf(idx, 'Dragon'), nil, 'a name not sent has no family')
  eq(next(S.familyIndex({ v = 2, f = { beast = { 'wolf' } } })), nil, 'another version: empty')
  eq(next(S.familyIndex('junk')), nil, 'junk: empty')
  -- the attacker: the nearest monster with a family, the lower id on a tie
  local a = S.attackerPick({ { id = 9, family = 'beast', dist = 3 }, { id = 5, family = 'undead', dist = 1 },
    { id = 4, family = 'ghost', dist = 1 }, { id = 2, dist = 0 } })
  eq(a.id, 4, 'adjacent, lower id')
  eq(a.family, 'ghost', 'its family')
  eq(S.attackerPick({ { id = 1, family = 'beast', dist = 8 } }), nil, 'too far: nobody')
  eq(S.attackerPick({}), nil, 'nobody in view')
  -- the voice cap: at most MAX_VOICES monster sounds at once, other sounds unaffected
  local m = S.newMixer()
  local fixed = function() return 1 end
  local played = 0
  for i, fam in ipairs({ 'undead', 'ghost', 'beast', 'insect', 'demon' }) do
    if S.request(m, 'm_' .. fam .. '_death', i * 500, { rand = fixed }) then played = played + 1 end
  end
  eq(played, S.MAX_VOICES, 'three monster voices at once')
  eq(select(2, S.request(m, 'm_dragon_death', 2600, { rand = fixed })), 'voices', 'the fourth waits')
  eq(S.request(m, 'levelup', 2600, { rand = fixed }) ~= nil, true, 'a level up still plays')
  eq(S.request(m, 'm_dragon_death', 2600 + 2300, { rand = fixed }) ~= nil, true, 'a voice again once the first ended')
  eq(select(2, S.request(S.newMixer(), 'm_beast_attack', 0, { settings = S.normalize({ monsters = false }) })), 'off',
    'the monsters switch')
  eq(S.normalize(nil).monsters, true, 'monster sounds on by default')
  eq(S.normalize({ monsters = false }).monsters, false, 'monster switch kept')
  -- idle calls: each creature at its own time, a gap between any two, golems never
  local st = S.newBarks()
  local list = { { id = 1, family = 'beast', dist = 2 }, { id = 2, family = 'golem', dist = 1 }, { id = 3, family = 'undead', dist = 9 } }
  local r = function(lo, hi) return lo end
  eq(S.barkPick(st, list, 0, r), nil, 'first sight: no call yet')
  eq(st.next[2], nil, 'a golem is not watched')
  eq(st.next[3], nil, 'too far: not watched')
  local key, dist = S.barkPick(st, list, S.BARK_MIN_MS / 2, r)
  eq(key, 'm_beast_idle', 'the beast growls')
  eq(dist, 2, 'at its distance')
  eq(S.barkPick(st, list, S.BARK_MIN_MS / 2 + 10, r), nil, 'not again at once')
  S.barkPick(st, {}, 100000, r)
  eq(next(st.next), nil, 'gone creatures are forgotten')
  local calls = 0
  local herd = {}
  for i = 1, 12 do herd[i] = { id = i, family = 'undead', dist = 3 } end
  local st2 = S.newBarks()
  for t = 0, 600000, 1000 do
    if S.barkPick(st2, herd, t, function(lo, hi) return math.floor((lo + hi) / 2) end) then calls = calls + 1 end
  end
  eq(calls <= 600000 / S.BARK_GAP + 1, true, 'ten minutes of a crypt: ' .. calls .. ' calls, the gap holds')
end

print(string.format('soundlogic_test: %d checks, %d failed', checks, fails))
os.exit(fails == 0 and 0 or 1)
