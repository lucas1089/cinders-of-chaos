-- luajit howcore_test.lua && lua5.3 howcore_test.lua (CI runs every client module test from the repo root)
-- The "How it works" cards on the real generated data (howitworks_data.lua): every card has a title and rows in both
-- languages, the rows are in the fixed order, no {place} is left over, pt-BR converts to the client font, the lookups
-- (unlock key, goal key, window) find the card, and the combat features answer the five questions of the tester report
-- (who, monster levels, what drops, what a death costs, how often). The row headings have a pt-BR entry.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'howitworks_data.lua')
dofile(dir .. 'howcore.lua')
dofile(dir .. '../client_chaos_locale/locale_core.lua')
local pt = dofile(dir .. '../client_chaos_locale/pt_br.lua')
local H, L = HowCore, ChaosLocaleCore
local fails, count = 0, 0
local function eq(a, b, what)
  count = count + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(cond, what) eq(cond and true or false, true, what) end

local rank = {}
for i, id in ipairs(H.ROWS) do rank[id] = i end

local seen = {}
for _, f in ipairs(HowData.features) do
  ok(not seen[f.key], f.key .. ': unique key')
  seen[f.key] = true
  ok(type(f.title) == 'table' and f.title.en and f.title.pt, f.key .. ': title in both languages')
  ok(#f.rows >= 2, f.key .. ': at least two rows')
  local last = 0
  for _, r in ipairs(f.rows) do
    ok(rank[r.id], f.key .. ': known row id ' .. tostring(r.id))
    ok(rank[r.id] and rank[r.id] > last, f.key .. ': rows in order at ' .. tostring(r.id))
    last = rank[r.id] or last
    for _, lang in ipairs({ 'en', 'pt' }) do
      local t = r[lang]
      ok(type(t) == 'string' and #t > 8, f.key .. '.' .. r.id .. '.' .. lang .. ': has text')
      ok(not t:find('[{}]'), f.key .. '.' .. r.id .. '.' .. lang .. ': no place left over')
      ok(not t:find('\226\128\148'), f.key .. '.' .. r.id .. '.' .. lang .. ': no em-dash')
      ok(#t <= 460, f.key .. '.' .. r.id .. '.' .. lang .. ': short enough (' .. #t .. ')')
    end
    ok(r.en ~= r.pt or r.id == 'who' and #r.en < 30, f.key .. '.' .. r.id .. ': pt is not a copy of en')
    ok(not L.toCp1252(r.pt):find('?', 1, true), f.key .. '.' .. r.id .. ': pt converts to cp1252')
  end
end

-- the five questions on the combat features of the tester report
for _, key in ipairs({ 'tower', 'rift', 'arena', 'battleground', 'descent', 'raid', 'siege', 'bosses' }) do
  local f = H.find(HowData, key)
  ok(f, key .. ': card exists')
  local have = {}
  for _, r in ipairs(f.rows) do have[r.id] = true end
  for _, id in ipairs({ 'who', 'levels', 'drops', 'death', 'often' }) do ok(have[id], key .. ': row ' .. id) end
end

-- lookups
eq(H.find(HowData, 'tower').key, 'tower', 'find')
eq(H.find(HowData, 'nope'), nil, 'find: unknown')
eq(H.forUnlock(HowData, 'rifts').key, 'rift', 'unlock rifts -> rift')
eq(H.forUnlock(HowData, 'events').key, 'invasion', 'unlock events -> invasion')
eq(H.forUnlock(HowData, 'pets').key, 'pets', 'unlock without a hand card gets its own')
eq(H.forGoal(HowData, 'rift6').key, 'rift', 'goal rift6 -> rift')
eq(H.forGoal(HowData, 'pocket10').key, 'bosses', 'goal pocket10 -> bosses')
eq(H.forGoal(HowData, 'lvl300'), nil, 'a level goal has no card')
eq(H.forWindow(HowData, 'game_arena').key, 'arena', 'window arena')
eq(H.forWindow(HowData, 'game_crafting').key, 'crafting', 'window crafting is the first of crafting and salvage')
eq(H.forUnlock(HowData, nil), nil, 'nil unlock')

-- language
eq(H.langKey('pt-BR'), 'pt', 'lang pt-BR')
eq(H.langKey('en'), 'en', 'lang en')
eq(H.langKey(nil), 'en', 'lang nil')
local arena = H.find(HowData, 'arena')
eq(H.title(arena, 'en'), 'Arena', 'title en')
local rowsEn = H.rows(arena, 'en')
local rowsPt = H.rows(arena, 'pt-BR', L.toCp1252)
eq(#rowsEn, #arena.rows, 'rows count')
eq(rowsEn[1].id, 'who', 'first row')
ok(rowsPt[1].text ~= rowsEn[1].text, 'pt row differs')
eq(H.pick({ en = 'a' }, 'pt-BR'), 'a', 'a missing pt falls back to en')
eq(H.pick(nil, 'en'), '', 'pick nil')
eq(H.pick({ en = 'a', pt = 'N\195\173vel' }, 'pt', L.toCp1252), 'N\237vel', 'pt converted to cp1252')

-- the headings the module draws exist in pt-BR
for _, k in ipairs({ 'What it is', 'Who is it for', 'Monster levels', 'What drops', 'If you die', 'How often', 'How it works',
    'Close' }) do
  ok(pt[k] and pt[k] ~= '', 'pt-BR entry for "' .. k .. '"')
end

-- first open
eq(H.charKey('Sir Ash-1'), 'Sir_Ash_1', 'char key keeps letters and digits')
eq(H.charKey(nil), '_', 'char key of nil')
local seen = {}
eq(H.firstOpen(seen, 'A', 'arena'), true, 'first open of arena')
eq(H.firstOpen(seen, 'A', 'arena'), false, 'second open of arena')
eq(H.firstOpen(seen, 'B', 'arena'), true, 'another character sees it once too')
eq(H.firstOpen(seen, 'A', 'tower'), true, 'another card')
eq(H.firstOpen(nil, 'A', 'arena'), false, 'no settings table')
eq(H.firstOpen(seen, 'A', nil), false, 'no key')
eq(H.firstOpen({ A = 'bad' }, 'A', 'arena'), true, 'a broken entry is replaced')

-- the button sits in the title bar corner whatever the padding (O493): the skinned window pads 38 / 16
local mt, mr = H.buttonMargins(38, 16)
eq(mt, -31, 'margin top takes the top padding back out')
eq(mr, 6, 'margin right takes the right padding back out')
mt, mr = H.buttonMargins(0, 0)
eq(mt == 7 and mr == 22, true, 'no padding: 7 and 22')
mt, mr = H.buttonMargins(nil, 'x')
eq(mt == 7 and mr == 22, true, 'unknown padding counts as none')

-- the card left of the side dock (O732 follow-up)
eq(H.cardX(0, 1280, 520, 0), 380, 'no dock: centred')
eq(H.cardX(0, 1280, 520, 330), 380, 'a narrow dock: centred is clear')
eq(H.cardX(0, 1280, 520, 714), 38, 'a wide dock: left of it, 8 px clear')
eq(H.cardX(0, 1280, 520, 1000), 0, 'never left of the screen')
local x, w = H.cardFit(0, 1280, 520, 940)
eq(x == 0 and w == 332, true, 'Market dock (940): the card narrows to the room left of it')
x, w = H.cardFit(0, 1280, 520, 1100)
eq(x == 0 and w == H.MIN_CARD, true, 'no room: the narrowest card')
x, w = H.cardFit(0, 1280, 520, 0)
eq(x == 380 and w == 520, true, 'no dock: its own width, centred')

-- beside the window it explains
local P = { x = 0, y = 0, width = 1280, height = 720 }
x, w = H.cardBeside({ x = 100, y = 60, width = 600, height = 500 }, 520, 440, P, 0)
eq(x == 708 and w == 60, true, 'right of the window, its top')
x, w = H.cardBeside({ x = 600, y = 400, width = 600, height = 300 }, 520, 440, P, 0)
eq(x == 72 and w == 280, true, 'no room right: left of it, kept inside the screen')
x = H.cardBeside({ x = 100, y = 60, width = 600, height = 500 }, 520, 440, P, 200)
eq(x == nil, true, 'the dock takes the room right, none left: nil (centred by the caller)')
x = H.cardBeside({ x = 200, y = 60, width = 900, height = 500 }, 520, 440, P, 0)
eq(x == nil, true, 'a wide window: nil')
eq(H.cardBeside(nil, 520, 440, P, 0) == nil, true, 'no window')
-- no room beside: the side with more room, against the screen's edge (it was centred over the window)
x, w = H.cardAside({ x = 150, y = 60, width = 900, height = 500 }, 520, 440, P, 0)
eq(x == 760 and w == 60, true, 'a wide window, more room right: against the right edge')
x = H.cardAside({ x = 300, y = 60, width = 900, height = 500 }, 520, 440, P, 0)
eq(x == 0, true, 'more room left: against the left edge')
x = H.cardAside({ x = 100, y = 60, width = 900, height = 500 }, 520, 440, P, 200)
eq(x == 0, true, 'the dock takes the right: the left edge')
x, w = H.cardAside({ x = 0, y = 400, width = 960, height = 300 }, 520, 440, { x = 0, y = 0, width = 960, height = 540 }, 0)
eq(x == 440 and w == 100, true, '960 x 540: inside the screen, its top kept inside')
local cx = 380 -- the old centred place
local aside = H.cardAside({ x = 150, y = 60, width = 900, height = 500 }, 520, 440, P, 0)
local function covered(cardX) return math.max(0, math.min(cardX + 520, 1050) - math.max(cardX, 150)) end
eq(covered(aside) < covered(cx), true, 'aside covers less of the window than centred')
eq(H.cardAside(nil, 520, 440, P, 0) == nil, true, 'aside: no window')

print(string.format('howcore: %d checks, %d failed', count, fails))
if fails > 0 then os.exit(1) end
