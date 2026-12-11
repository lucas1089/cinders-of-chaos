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

print(string.format('campaignview_test: %d checks, %d failures', checks, failures))
if failures > 0 then os.exit(1) end
