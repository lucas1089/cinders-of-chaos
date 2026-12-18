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

eq(P(V.title(list)), 'Waypoints of Ostenvale', 'title with the city')
eq(P(V.title({})), 'Waypoints', 'title without a city')
eq(P(V.title(nil)), 'Waypoints', 'title of nothing')

local rows = V.rows(list)
eq(#rows, 5, 'two act headings, three zones, junk dropped')
eq(rows[1].kind, 'act', 'an act heading first')
eq(rows[1].text, 'Prólogo', 'its name')
eq(rows[2].kind, 'zone', 'then the zone')
eq(rows[2].z, 'chamas', 'zone id')
eq(rows[2].name, 'Brenmoor em chamas', 'zone name')
eq(P(rows[2].level), 'Levels 1-5', 'level band')
ok(not rows[2].skip, 'not a skip row')
eq(rows[3].kind, 'zone', 'one heading per act')
eq(rows[4].text, 'Ato V', 'the next act heading')
eq(P(rows[5].level), 'Level 400', 'a one-level band')
ok(rows[5].skip, 'open by the account skip')

eq(V.skipLine(list), nil, 'no skip line')
eq(P(V.skipLine({ skip = 1 })), 'Your account finished the campaign: every act start is open.', 'skip line')
eq(V.emptyLine(list), nil, 'not empty')
ok(V.emptyLine({ rows = {} }) ~= nil, 'empty hint')
ok(V.emptyLine(nil) ~= nil, 'empty hint without data')

local long = { rows = {} }
for i = 1, 300 do long.rows[i] = { z = 'z' .. i, n = string.rep('x', 200), a = 'A', lo = -5, hi = 'x' } end
local lr = V.rows(long)
eq(#lr, V.MAX_ROWS, 'rows capped')
eq(#lr[2].name, V.MAX_TEXT, 'long names cut')
eq(P(lr[2].level), 'Level 0', 'bad numbers become 0')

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

-- O1052: the two tabs of the waypoints
do
  local L = { rows = {
    { z = 'chamas', n = 'Brenmoor em chamas', a = 'Prólogo', lo = 1, hi = 5 },
    { z = 'costa', n = 'Costa Partida', a = 'Capítulo I', lo = 400, hi = 450, g = 1 },
    { z = 'fenda', n = 'Fenda Rubra', a = 'Capítulo I', lo = 550, hi = 600, g = 1 } } }
  local t = V.tabs(L)
  eq(#t, 2, 'two tabs when both groups have rows')
  eq(t[1].key .. ',' .. t[2].key, 'journey,reaches', 'the journey first')
  eq(t[2].count, 2, 'the reaches count')
  local r = V.rows(L, 'reaches')
  eq(#r, 3, 'one act heading and two zones in the reaches')
  eq(r[1].text, 'Capítulo I', 'the chapter heading')
  eq(#V.rows(L, 'journey'), 2, 'the journey keeps the campaign rows')
  eq(#V.rows(L), 5, 'no tab: every row')
  eq(V.pickTab(L, 'reaches'), 'reaches', 'the asked tab')
  eq(V.pickTab(L, nil), 'journey', 'the default tab')
  local only = { rows = { { z = 'costa', n = 'Costa Partida', a = 'Capítulo I', lo = 400, hi = 450, g = 1 } } }
  eq(#V.tabs(only), 1, 'one tab alone')
  eq(V.pickTab(only, 'journey'), 'reaches', 'a tab with no rows falls to the one filled')
  eq(#V.tabs({ rows = {} }), 1, 'an empty list: the journey tab only')
  ok(V.emptyLine(L, 'reaches') == nil, 'no empty line on a filled tab')
end

print(string.format('campaignview_test: %d checks, %d failures', checks, failures))
if failures > 0 then os.exit(1) end
