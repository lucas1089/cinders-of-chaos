-- Self test of campaignview.lua (no client needed). Run from the repository root (CI runs it with luajit and lua5.3):
--   luajit client/overlay/modules/game_campaign/campaignview_test.lua
local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(here .. 'campaignview.lua')
local V = CampaignView
local P = V.plain

local failures, checks = 0, 0
local function eq(got, want, what)
  checks = checks + 1
  if got ~= want then
    failures = failures + 1
    print(string.format('FAIL %s: got %q, want %q', what, tostring(got), tostring(want)))
  end
end
local function ok(cond, what) eq(cond and true or false, true, what) end

-- the list as campaign.lua sends it
local list = { city = 'Ostenvale', rows = {
  { z = 'chamas', n = 'Brenmoor em chamas', a = 'Prólogo', lo = 1, hi = 5 },
  { z = 'poco', n = 'Poço de Brenmoor', a = 'Prólogo', lo = 10, hi = 15 },
  'junk', { n = 'no id' },
  { z = 'trono', n = 'Trono sem Rosto', a = 'Ato V', lo = 400, hi = 400, s = 1 } } }

eq(V.skipLine(list), nil, 'no skip line')
eq(P(V.skipLine({ skip = 1 })), 'Your account finished the campaign: every act start is open.', 'skip line')
local text, colour = V.message({ text = 'ok', ok = true })
eq(text, 'ok', 'message text')
eq(colour, V.COLOR_OK, 'ok colour')
text, colour = V.message({ text = string.rep('y', 400) })
eq(#text, 160, 'message cut')
eq(colour, V.COLOR_ERROR, 'error colour')
eq(V.message('x'), nil, 'no message')

-- the instance picker
local inst = { z = 'poco', n = 'Poço de Brenmoor', rows = {
  { c = 0, n = 45, cap = 50, lv = 'high', here = true }, { c = 1, n = 20, cap = 50, lv = 'medium' },
  { c = 2, n = 0, cap = 50, lv = 'low' }, 'junk', { lv = 'low' }, { c = 3, n = 1, cap = 50, lv = 'odd' } } }
eq(P(V.instanceTitle(inst)), 'Instances of Poço de Brenmoor', 'instance title')
eq(P(V.instanceTitle(nil)), 'Instances', 'instance title of nothing')
local ir = V.instanceRows(inst)
eq(#ir, 4, 'a row an open instance, junk dropped')
eq(P(ir[1].name), 'Instance 1', 'instance numbers from 1')
eq(P(ir[1].crowd), 'Many players (45 of 50)', 'crowd text')
eq(ir[1].here, true, 'the current instance')
eq(ir[1].colour, V.COLOR_HIGH, 'high colour')
eq(ir[2].colour, V.COLOR_MEDIUM, 'medium colour')
eq(P(ir[3].crowd), 'Few players (0 of 50)', 'low text')
eq(ir[3].colour, V.COLOR_LOW, 'low colour')
eq(ir[4].colour, V.COLOR_HIGH, 'an unknown crowd shows as high')
eq(#V.instanceRows(nil), 0, 'no rows of nothing')

do -- the instance combo of the bar: automatic, then every other open instance
  local o = V.instanceOptions(inst)
  eq(#o, 4, 'automatic and the three instances the player is not in')
  eq(o[1].c, nil, 'automatic names no instance')
  eq(o[2].c, 1, 'the second instance')
  eq(P(o[2].text), '2: Some players', 'its text')
  eq(#V.instanceOptions(nil), 1, 'before the answer: automatic only')
end

-- ---------------------------------------------------------------- the world map (O1210)
local map = { lv = 118, here = 'ostenvale',
  acts = { { n = 'Prologue', c = 'terra' }, { n = 'Act II', c = 'terra' }, { n = 'Chapter I', c = 'confins', g = 1 } },
  zones = { { z = 'chamas', k = 1, lo = 1, hi = 5 }, { z = 'poco', k = 1, lo = 10, hi = 15, b = 1 },
    { z = 'suburbios', k = 2, lo = 80, hi = 110 }, { z = 'catacumbas', k = 2, lo = 110, hi = 140 },
    { z = 'costa', k = 3, lo = 400, hi = 440 }, 'junk', { z = 'noact', k = 9 }, { z = 'chamas', k = 1 } },
  cities = { { c = 'ostenvale', n = 'Ostenvale' } } }
local open = { rows = { { z = 'chamas', n = 'Brenmoor em chamas', a = 'Prologue', lo = 1, hi = 5 }, 'junk', { n = 'no id' },
  { z = 'suburbios', n = 'Outskirts', a = 'Act II', lo = 80, hi = 110, s = 1 } } }
local m = V.build(map, open)
eq(#m.entries, 5, 'every zone of the world once, junk dropped')
eq(m.open .. '/' .. m.total, '2/5', 'found of all')
eq(#m.acts, 3, 'the acts in their order')
eq(m.acts[2].text, 'Act II', 'an act by its name')
local e = V.find(m, 'poco')
ok(not e.open and e.name == nil and e.boss, 'an undiscovered hunt: no name, its boss mark')
eq(V.name(e), 'Undiscovered', 'what the window calls it')
eq(P(V.short(e)), 'Lv. 10-15', 'its level still shows')
eq(P(V.long(e)), 'Levels 10-15', 'in words in the bar')
eq(P(V.mark(e)), 'Boss', 'the boss mark')
eq(V.name(V.find(m, 'chamas')), 'Brenmoor em chamas', 'an open hunt by name')
ok(V.find(m, 'suburbios').skip, 'open by the account')
eq(V.find(m, 'nowhere'), nil, 'no such place')

-- the default: the hunt of the character's level when open, else the nearest under it, never the place underfoot
eq(V.default(m), 'suburbios', 'catacumbas is not open: the hunt under it')
open.rows[#open.rows + 1] = { z = 'catacumbas', n = 'Catacombs', a = 'Act II', lo = 110, hi = 140 }
eq(V.default(V.build(map, open)), 'catacumbas', 'the hunt that holds level 118')
map.here = 'catacumbas'
local there = V.build(map, open)
eq(V.default(there), 'suburbios', 'not the place the character stands at')
eq(P(V.mark(V.find(there, 'catacumbas'))), 'You are here', 'its row says so')
eq(V.default(V.build(map, { rows = {} })), nil, 'nothing open: nothing chosen')
map.here = 'ostenvale'

-- the filters
local function count(act, band)
  local acts, n = 0, 0
  for _, l in ipairs(V.lines(m, act, band)) do
    if l.kind == 'act' then acts = acts + 1 else n = n + 1 end
  end
  return acts .. ',' .. n
end
eq(count(), '3,5', 'no filter: every act and hunt')
eq(V.lines(m)[1].text, 'Prologue', 'an act heading first')
eq(count('act:Act II'), '1,2', 'one act')
eq(count(nil, 'mine'), '1,1', 'my level: 118')
eq(count(nil, '1'), '2,3', 'levels 1-100')
eq(count('act:Prologue', '3'), '0,0', 'both filters')
eq(P(V.emptyLine(m, {})), 'No destination passes these filters.', 'the filters leave nothing')
ok(P(V.emptyLine(V.build(nil, nil), {})):find('No waypoint is open yet', 1, true), 'nothing known at all')
eq(V.emptyLine(m, V.lines(m)), nil, 'a filled list')
for _, b in ipairs(V.BANDS) do ok(#P(V.bandText(b)) > 0, 'a text for the band ' .. b.key) end

do -- a hunt's seal: the way back to the city, no level, no instances
  local s = V.build(map, { rows = { { z = 'city:ostenvale', n = 'Ostenvale', a = 'City', c = 1 }, open.rows[1] } })
  local c = s.entries[1]
  ok(c.city and c.open and c.id == 'city:ostenvale' and c.pin == 'ostenvale', 'the city row, on the pin of the city')
  eq(V.short(c), nil, 'no level')
  eq(s.total, 5, 'a city is no destination to discover')
  eq(V.default(s), 'chamas', 'a hunt is chosen before the city')
  eq(V.lines(s)[1].text, 'City', 'its heading')
end

do -- a server from before O1210: no map, the open hunts only
  local old = V.build(nil, open)
  eq(#old.entries, 3, 'the rows of the list')
  eq(old.open .. '/' .. old.total, '3/3', 'all of them open')
  local long = { rows = {} }
  for i = 1, 300 do long.rows[i] = { z = 'z' .. i, n = string.rep('x', 200), a = 'A', lo = -5, hi = 'x' } end
  long = V.build(nil, long)
  eq(#long.entries, V.MAX_ROWS, 'rows capped')
  eq(#long.entries[1].name, V.MAX_TEXT, 'long names cut')
  eq(P(V.short(long.entries[1])), 'Lv. 0', 'bad numbers become 0')
end

-- the geometry
eq(V.fit(2048, 1280, 1024, 700), 0.5, 'the whole world in the view')
eq(V.clampZoom(0.1, 0.5), 0.5, 'never smaller than the world')
eq(V.clampZoom(9, 0.5), V.MAX_ZOOM, 'nor bigger than the biggest zoom')
eq(V.clampPan(50, 2000, 1000), 0, 'no gap at the left')
eq(V.clampPan(-5000, 2000, 1000), -1000, 'no gap at the right')
eq(V.clampPan(-5000, 600, 1000), 200, 'a small picture in the middle')
local pan = V.zoomPan(-300, 1, 1.25, 400)
eq((400 - pan) / 1.25, 700, 'the map point under the mouse stays')
eq(V.centre(700, 1, 1000), -200, 'a point in the middle')
eq(V.spaced('CEU'), 'C E U', 'spaced capitals')

do -- the names on the map never meet and the chosen one always wins
  local items = {}
  for i = 1, 40 do items[i] = { x = 60 + (i - 1) % 8 * 70, y = 40 + math.floor((i - 1) / 8) * 50, r = 14, w = 90, h = 24, p = 3 } end
  items[20].p = 0
  local at = V.labels(items, 640, 320)
  ok(at[20], 'the chosen name shows')
  local shown, bad = {}, 0
  for i, a in ipairs(at) do if a then shown[#shown + 1] = { a.x, a.y, a.x + 90, a.y + 24, i } end end
  for i, a in ipairs(shown) do
    for j = i + 1, #shown do
      local b = shown[j]
      if a[1] < b[3] and a[3] > b[1] and a[2] < b[4] and a[4] > b[2] then bad = bad + 1 end
    end
    for k, it in ipairs(items) do
      if k ~= a[5] and a[5] ~= 20 and a[1] < it.x + 14 and a[3] > it.x - 14 and a[2] < it.y + 14 and a[4] > it.y - 14 then bad = bad + 1 end
    end
  end
  eq(bad, 0, 'no name over a name or a pin')
  ok(#shown > 5, 'and several show')
  -- a continent's name keeps its place: a place name goes to another side of its pin, or away
  local one = { { x = 200, y = 100, r = 14, w = 90, h = 24, p = 3 } }
  eq(V.labels(one, 640, 320)[1].y, 114, 'a free name stands under its pin')
  local moved = V.labels(one, 640, 320, { { 150, 114, 250, 140 } })[1]
  eq(moved.y, 62, 'over the pin when a continent name is under it')
  eq(V.labels(one, 640, 320, { { 0, 0, 640, 320 } })[1], false, 'no room: no name')
end

do -- no widget of the window waits for itself: the engine drops the whole layout then (the list stood empty)
  local f = assert(io.open(here .. 'campaign.otui'))
  local needs, id, inWindow = {}, nil, false
  for line in f:lines() do
    if line:find('^UIWindow') then inWindow = true elseif line:find('^%S') and not line:find('^//') then inWindow = false end
    if inWindow then
      local own = line:match('^    id: (%w+)')
      if own then id = own needs[id] = {} elseif line:find('^  %S') then id = nil end
      local to = line:match('^    anchors%.%w+: (%w+)')
      if id and to and to ~= 'parent' then needs[id][to] = true end
    end
  end
  f:close()
  local state, loop, n = {}, nil, 0
  local function walk(w)
    if state[w] == 1 then loop = loop or w return end
    if state[w] then return end
    state[w] = 1
    for to in pairs(needs[w] or {}) do walk(to) end
    state[w] = 2
  end
  for w in pairs(needs) do n = n + 1 walk(w) end
  ok(n > 20 and needs.zoneList and needs.listScroll, 'the widgets of the window are read')
  eq(loop, nil, 'no anchors in a circle')
end

do -- the drawn places (gen_waymap_art.py): on the picture, an icon, a named continent
  dofile(here .. 'waymap_data.lua')
  local W, n = CampaignWaymap, 0
  for id, p in pairs(W.places) do
    n = n + 1
    ok(p.x > 0 and p.x < W.w and p.y > 0 and p.y < W.h and p.i >= 0 and p.i < 64 and V.CONTINENTS[p.c], 'the place of ' .. id)
  end
  ok(n >= 60, 'every zone and city has a place')
end

print(string.format('campaignview_test: %d checks, %d failures', checks, failures))
if failures > 0 then os.exit(1) end
