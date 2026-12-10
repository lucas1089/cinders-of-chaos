-- luajit pactview_test.lua (CI runs every client *_test.lua)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'pactview.lua')
local V = PactView
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

local head, line = V.status(nil)
eq(head, 'Loading...', 'no data yet')
head, line = V.status({ active = true, ends = '2026-11-09 12:00', daysLeft = 1, title = 'Pactbound' })
eq(head, 'Chaos Pact active', 'active headline')
eq(line:find('1 day left', 1, true) ~= nil, true, 'singular day')
eq(line:find('Pactbound', 1, true) ~= nil, true, 'title shown')
head, line = V.status({ active = false, endsAt = 5, ends = '2026-10-01 10:00' })
eq(head, 'Chaos Pact ended', 'ended headline')
eq(line:find('withdraw-only', 1, true) ~= nil, true, 'ended: nothing lost')
head = V.status({ active = false, endsAt = 0, dailyMarks = 5 })
eq(head, 'No Chaos Pact', 'never bought')
eq(select(2, V.status({ active = false, endsAt = 0, dailyMarks = 5 })):find('remote stash deposit', 1, true) ~= nil, true,
  'the perks name remote stash deposit')

eq(select(2, V.status({ active = false, endsAt = 0, dailyMarks = 5 })):find('5 Pact Marks a day', 1, true) ~= nil, true,
  'the perks name the Marks, not coins')
local text, on = V.claim({ active = true, canClaim = true, dailyMarks = 5 })
eq(text, 'Claim 5 Pact Marks', 'claim text') eq(on, true, 'claim on')
text, on = V.claim({ active = true, canClaim = false })
eq(text, 'Claimed today', 'claimed') eq(on, false, 'claimed off')
text, on = V.claim({ active = false })
eq(on, false, 'no Pact no claim')

local r = V.limitRow({ label = 'Stash tabs', free = 2, pact = 2, extra = 1, maxExtra = 6, total = 5, pactActive = true })
eq(r[1], 'Stash tabs', 'label') eq(r[3], '+2', 'pact bonus') eq(r[4], '1 / 6', 'bought') eq(r[5], '5', 'total')
r = V.limitRow({ label = 'Listings', free = 20, pact = 10, extra = 0, maxExtra = 0, total = 20, pactActive = false })
eq(r[3], '+10 (off)', 'inactive bonus') eq(r[4], '-', 'not sold')
r = V.limitRow({ label = 'Slots', free = 5, pact = 0, extra = 3, maxExtra = 10, total = 8 })
eq(r[3], '-', 'no Pact bonus')
eq(#V.limitRows({ limits = { {}, {} } }), 2, 'rows')
eq(V.limitRows({ active = false, limits = { { pact = 10, pactActive = true } } })[1][3], '+10 (premium)', 'premium bonus without the Pact')

eq(V.specialText({ special = { { name = 'Orbs', owned = true }, { name = 'Gems' } }, tabSize = 100 }):find('Orbs (owned), Gems (store)', 1, true) ~= nil,
  true, 'affinity tabs')
eq(V.specialText({ special = { { name = 'Supplies', owned = true } }, tabSize = 30 }):find('30 entries', 1, true) ~= nil, true,
  'general tab size in entries')
eq(V.specialText({}), '', 'no special tabs sent')

local rows = V.buildRows({ buildLimit = 2, builds = { { slot = 1, name = 'Bleed', nodes = 40, cls = 'warrior' }, { slot = 4, name = 'Old', nodes = 1 } } })
eq(#rows, 4, 'rows up to the highest saved slot')
eq(rows[1].sub, 'Warrior line, 40 nodes', 'saved row') eq(rows[1].editable, true, 'editable')
eq(rows[2].saved, false, 'empty slot') eq(rows[2].editable, true, 'empty editable slot')
eq(rows[3].editable, false, 'slot over the limit') eq(rows[3].sub, '', 'empty locked slot')
eq(rows[4].sub:find('read-only', 1, true) ~= nil, true, 'kept build read-only')
eq(rows[4].sub:find('1 node,', 1, true) == nil, true, 'singular node')
eq(V.buildHeader({ buildLimit = 2, builds = { {} } }), 'Saved builds: 1 of 2 slots (account-wide)', 'header')
-- Pact Marks (O317): the balance line, the shelf, the monthly experience
eq(V.thousands(0), '0', 'zero') eq(V.thousands(999), '999', 'three digits') eq(V.thousands(1000), '1,000', 'a thousand')
eq(V.thousands(1234567), '1,234,567', 'millions') eq(V.thousands(nil), '0', 'no value') eq(V.thousands('12500'), '12,500', 'a string')
eq(V.marksLine({ marks = 1250, marksEarned = 3000 }), 'Pact Marks: 1,250 (earned so far: 3,000). They buy only the cosmetics below.', 'balance line')
eq(V.marksLine(nil), '', 'no status')
eq(V.monthLine({ monthExp = 0, monthExpAccount = 0 }), 'This month the Pact has given you no extra experience yet.', 'nothing yet')
eq(V.monthLine({ monthExp = 1234567, monthExpAccount = 1234567 }), 'This month the Pact gave you 1,234,567 extra experience.', 'this character')
eq(V.monthLine({ monthExp = 5000, monthExpAccount = 90000 }),
  'This month the Pact gave you 5,000 extra experience (90,000 on all your characters).', 'and the account')
eq(V.monthLine({ monthExp = 0, monthExpAccount = 700 }), 'This month the Pact gave you 0 extra experience (700 on all your characters).',
  'only another character earned it')
local shelf = V.shelfRows({ marks = 160, shelf = {
  { key = 'loot_ember', name = 'Ember Labels', marks = 150 },
  { key = 'chat_cinder', name = 'Cinder Name', marks = 200 },
  { key = 'loot_azure', name = 'Azure Labels', marks = 150, owned = true } } })
eq(#shelf, 3, 'three rows')
eq(shelf[1].canBuy, true, 'enough Marks') eq(shelf[1].price, '150 Marks', 'price text') eq(shelf[1].button, 'Buy', 'buy button')
eq(shelf[2].canBuy, false, 'not enough Marks') eq(shelf[2].button, 'Buy', 'still says Buy, disabled')
eq(shelf[3].canBuy, false, 'owned: no buy') eq(shelf[3].button, 'Owned', 'owned button') eq(shelf[3].owned, true, 'owned flag')
eq(shelf[1].name, 'Ember Labels', 'name') eq(#V.shelfRows({}), 0, 'no shelf') eq(#V.shelfRows(nil), 0, 'no status')
eq(V.shelfRows({ shelf = { { key = 'x', marks = 1 } } })[1].name, 'x', 'the key when the name is missing')
local slot = V.shelfRows({ marks = 500, shelf = { { key = 'foot_ember', name = 'Ember Footprints', marks = 200, monthly = true, endsAt = 1 } } })[1]
eq(slot.name, 'Ember Footprints (this month)', 'the month slot is named') eq(slot.monthly, true, 'flag kept') eq(slot.canBuy, true, 'and bought like the others')
eq(V.shelfRows({ shelf = { { key = 'x', marks = 1 } } })[1].monthly, false, 'a fixed row is not monthly')
-- V31: the Perk column takes the room the number columns leave
eq(V.perkWidth(608, 4), 608 - 274 - 16, 'a 640 px window: the perk column grows')
eq(V.perkWidth(0, 4), 186, 'not laid out yet: the old width')
eq(V.perkWidth(400, 4), 186, 'never under 186')
-- the limits table shows every row (UI tour: seven rows of 20 in a box of 124 cut the last one at every screen size)
local here = (arg and arg[0] and arg[0]:match('^(.*[/\\])') or '')
local function readAll(path) local f = io.open(path, 'rb') if not f then return nil end local s = f:read('*a') f:close() return s end
local cfg = readAll(here .. '../../../../server/data/scripts/chaos/pact_config.lua')
local rows = 7
if cfg then
  local order = cfg:match('order%s*=%s*(%b{})')
  rows = 0
  for _ in order:gmatch('"[%w_]+"') do rows = rows + 1 end
end
eq(rows >= 7, true, 'the server sends a row per limit (' .. rows .. ')')
local otui = readAll(here .. 'pact.otui')
local block = otui:match('\n  UIWidget\n    id: limits\n(.-)\n\n  ChaosKitLabelMuted')
local box = tonumber(block:match('\n    height: (%d+)'))
local spacing = tonumber(block:match('spacing: (%d+)'))
local mobileBox = tonumber(block:match('%$mobile:%s*\n%s*height: (%d+)'))
eq(box >= V.limitsHeight(rows, V.LIMIT_ROW, spacing), true, 'the box holds every row of 20 (' .. box .. ')')
eq(mobileBox >= V.limitsHeight(rows, V.LIMIT_ROW_MIN, spacing), true, 'the phone box holds every row of 16 (' .. mobileBox .. ')')
eq(V.limitsHeight(7, 20, 1), 146, 'seven rows of 20 and six gaps')
eq(V.limitsHeight(0, 20, 1), 0, 'no rows')
-- rows in their box: 20 when there is room, lower down to 16, never under it
local rh, ch = V.limitRowHeight(146, 7, 1)
eq(rh, 20, 'room: rows of 20') eq(ch, 18, 'cells of 18')
rh, ch = V.limitRowHeight(118, 7, 1)
eq(rh, 16, 'a lowered box: rows of 16') eq(ch, 16, 'cells of 16')
eq(V.limitsHeight(7, rh, 1) <= 118, true, 'every row inside the lowered box')
eq((V.limitRowHeight(130, 7, 1)), 17, 'in between: as tall as the box allows')
eq((V.limitRowHeight(60, 7, 1)), 16, 'never under 16')
eq((V.limitRowHeight(146, 3, 1)), 20, 'few rows: never over 20')
eq((V.limitRowHeight(nil, 7, 1)), 16, 'no size yet: the floor')
-- the window fit (client_chaos_screenfit F.PARTS) lowers the box no further than seven rows of the floor
dofile(here .. '../client_chaos_screenfit/fit_logic.lua')
local partHeight
for _, e in ipairs(WindowFitLogic.PARTS.pactWindow) do if e.id == 'limits' then partHeight = e.height end end
eq(partHeight ~= nil, true, 'the fit lists the limits box')
eq(partHeight >= V.limitsHeight(rows, V.LIMIT_ROW_MIN, spacing), true, 'the fitted box holds every row of 16')
print('pactview_test: ' .. n .. ' checks OK')
