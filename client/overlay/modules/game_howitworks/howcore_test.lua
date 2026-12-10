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

-- where the card stands (HowCore.cardPlace). The HUD of the UI tour stills of 2026-12-10, both views: the menu bar, the
-- character plate, the hotbar and its globes, the minimap ("Map View"), the Next Goals tracker and the chat.
local HUD = {
  [1280] = { { x = 460, y = 0, width = 360, height = 52 }, { x = 12, y = 12, width = 248, height = 84 },
    { x = 92, y = 600, width = 740, height = 120 }, { x = 88, y = 595, width = 122, height = 125 },
    { x = 716, y = 595, width = 122, height = 125 }, { x = 925, y = 0, width = 355, height = 195 },
    { x = 12, y = 170, width = 253, height = 270 }, { x = 10, y = 450, width = 255, height = 150 } },
  [960] = { { x = 298, y = 0, width = 307, height = 52 }, { x = 12, y = 12, width = 248, height = 84 },
    { x = 20, y = 445, width = 565, height = 95 }, { x = 20, y = 440, width = 90, height = 100 },
    { x = 492, y = 440, width = 93, height = 100 }, { x = 605, y = 0, width = 355, height = 195 },
    { x = 12, y = 155, width = 218, height = 135 }, { x = 10, y = 298, width = 358, height = 142 } },
}
local SCREEN = { [1280] = { x = 0, y = 0, width = 1280, height = 720 }, [960] = { x = 0, y = 0, width = 960, height = 540 } }
local function over(a, b)
  local ox = math.min(a.x + a.width, b.x + b.width) - math.max(a.x, b.x)
  local oy = math.min(a.y + a.height, b.y + b.height) - math.max(a.y, b.y)
  return (ox > 0 and oy > 0) and ox * oy or 0
end
local function inside(a, p)
  return a.x >= p.x and a.y >= p.y and a.x + a.width <= p.x + p.width and a.y + a.height <= p.y + p.height
end
-- every card: whole on the screen, opaque size at least the minimum, never over the window it explains (a corner card
-- stands inside the window's own bottom right corner), clear of the HUD unless it is a corner card
local function sound(tag, win, sw, c)
  ok(c ~= nil, tag .. ': placed')
  if not c then return end
  ok(inside(c, SCREEN[sw]), tag .. ': whole on the screen (' .. c.x .. ',' .. c.y .. ' ' .. c.width .. 'x' .. c.height .. ')')
  local narrow = (c.mode == 'right' or c.mode == 'left') and c.width >= H.MIN_SIDE3 and c.height >= H.MIN_H3
  ok((c.width >= H.MIN_SIDE2 and c.height >= H.MIN_H2) or narrow, tag .. ': not shrunk under the minimum')
  if c.mode == 'hud' then
    -- no HUD-free room round a small window: the card at its size beside it, the least HUD covered, never the window
    eq(over(c, win), 0, tag .. ': not over the window (hud, ' .. tostring(c.side) .. ')')
  elseif c.mode == 'corner' then
    ok(inside(c, win), tag .. ': a corner card stays inside the window')
    ok(c.x + c.width > win.x + win.width / 2 and c.y + c.height > win.y + win.height / 2, tag .. ': in the bottom right')
  else
    eq(over(c, win), 0, tag .. ': not over the window (' .. c.mode .. ')')
    for i, o in ipairs(HUD[sw]) do eq(over(c, o), 0, tag .. ': clear of HUD piece ' .. i .. ' (' .. c.mode .. ')') end
  end
end
local function place(win, sw, cover) return H.cardPlace(win, 520, 440, SCREEN[sw], cover or 0, HUD[sw]) end

-- the cases of the stills
local arena = { x = 120, y = 57, width = 800, height = 545 }
local c = place(arena, 1280)
sound('Arena 1280', arena, 1280, c)
eq(c.mode, 'right', 'Arena: right of the window (it stood half behind it, over the minimap)')
ok(c.y >= 195, 'Arena: under the minimap, its title not cut')
local journal = { x = 265, y = 57, width = 797, height = 541 }
c = place(journal, 1280)
sound('Bounty 1280', journal, 1280, c)
eq(c.mode, 'right', 'Bounty: a narrow tall column right of the Journal, not over it (third review 2026-12-10)')
ok(c.x >= journal.x + journal.width and c.height > 440, 'Bounty: beside the window, taller for its narrow width')
-- the Rewards window of the third review: 795 wide, 212 px free on its right, the card lay over its milestone lines
local rewards = { x = 240, y = 60, width = 795, height = 520 }
c = place(rewards, 1280)
sound('Rewards 1280', rewards, 1280, c)
ok(c.mode == 'right' or c.mode == 'left' or c.mode == 'below' or c.mode == 'above', 'Rewards: beside the window, not over it: ' .. tostring(c.mode))
eq(over(c, rewards), 0, 'Rewards: the card covers no part of the window')
-- HowCore.makeRoom (third review 2026-12-10): a window too wide for a card beside it moves sideways the least, and only
-- when it keeps clear of the HUD it kept clear of (the core HUD: menu bar, plate, hotbar, globes, minimap)
local CORE = { [1280] = { HUD[1280][1], HUD[1280][2], HUD[1280][3], HUD[1280][4], HUD[1280][5], HUD[1280][6] },
  [960] = { HUD[960][1], HUD[960][2], HUD[960][3], HUD[960][4], HUD[960][5], HUD[960][6] } }
local function roomFor(tag, win, sw)
  local r = H.makeRoom(win, 520, 440, SCREEN[sw], 0, HUD[sw], CORE[sw])
  if not r then return nil end
  local moved = { x = r.x, y = r.y, width = win.width, height = win.height }
  ok(inside(moved, SCREEN[sw]), tag .. ': the moved window whole on the screen')
  ok(H.hudCover(moved, CORE[sw]) <= H.hudCover(win, CORE[sw]), tag .. ': covers no more of the HUD')
  sound(tag .. ' card', moved, sw, r.card)
  eq(over(r.card, moved), 0, tag .. ': the card off the moved window')
  return r
end
local dungeons = { x = 171, y = 60, width = 938, height = 540 }
local r = roomFor('Dungeons 1280', dungeons, 1280)
ok(r ~= nil, 'Dungeons: room made beside the window (938 wide, 172 px free)')
local finder = { x = 231, y = 60, width = 817, height = 530 }
c = place(finder, 1280)
if c.mode == 'corner' or c.mode == 'hud' then
  ok(roomFor('Item Finder 1280', finder, 1280) ~= nil, 'Item Finder: room made beside the window')
else
  eq(over(c, finder), 0, 'Item Finder: the card already off the window')
end
-- no room on a screen the window fills: nil, the caller keeps the corner card
eq(H.makeRoom({ x = 0, y = 60, width = 1200, height = 500 }, 520, 440, SCREEN[1280], 0, HUD[1280], CORE[1280]), nil,
  'a window of 1200 on 1280: no room, nothing moves')
eq(H.makeRoom(nil, 520, 440, SCREEN[1280], 0, HUD[1280], CORE[1280]), nil, 'no window: nil')
local market = { x = 20, y = 100, width = 900, height = 498 }
sound('Market 1280', market, 1280, place(market, 1280))
local guild = { x = 230, y = 60, width = 820, height = 540 }
sound('Guild 1280', guild, 1280, place(guild, 1280))
local weekly = { x = 400, y = 150, width = 420, height = 300 }
c = place(weekly, 1280)
sound('Weekly chest 1280', weekly, 1280, c)
eq(c.mode, 'right', 'Weekly chest: right of the window, inside the screen (its text ran off the right edge)')
local tree = { x = 0, y = 0, width = 1280, height = 720 }
c = place(tree, 1280)
sound('Passive tree 1280', tree, 1280, c)
eq(c.mode, 'corner', 'Passive tree: a corner card, not the middle of the tree')
ok(c.x >= 640, 'Passive tree: right half')
local small = { x = 380, y = 130, width = 300, height = 250 }
c = place(small, 960)
sound('small 960', small, 960, c)
eq(c.mode, 'right', 'small window at 960: a narrower card right of it, under the minimap')
ok(c.width >= H.MIN_SIDE2 and c.width < 300, 'small window at 960: narrowed')
-- a window too small for a corner card, boxed in by the HUD: beside it over the least HUD, never over it
local boxed = { x = 370, y = 200, width = 220, height = 150 }
c = H.cardPlace(boxed, 520, 440, SCREEN[960], 0, { { x = 0, y = 0, width = 960, height = 110, weight = 2 },
  { x = 0, y = 430, width = 960, height = 110, weight = 2 }, { x = 0, y = 0, width = 290, height = 540, weight = 3 },
  { x = 670, y = 0, width = 290, height = 540 } })
eq(c.mode, 'hud', 'boxed in: the least HUD'); eq(c.side, 'right', 'boxed in: over the lighter side')
eq(over(c, boxed), 0, 'boxed in: not over the window')
-- a wide dock leaves no room right: left, or a corner
c = place({ x = 300, y = 60, width = 400, height = 400 }, 1280, 520)
sound('dock 1280', { x = 300, y = 60, width = 400, height = 400 }, 1280, c)
ok(c.x + c.width <= 1280 - 520 or c.mode == 'corner', 'dock: left of the dock')
-- no window: centred
c = H.cardPlace(nil, 520, 440, SCREEN[1280], 0, HUD[1280])
eq(c.mode, 'centre', 'no window: centred'); eq(c.x, 380, 'no window: x')
eq(H.cardPlace({ x = 0, y = 0, width = 10, height = 10 }, 520, 440, nil, 0, {}), nil, 'no parent: nil')
-- the free spans
local sp = H.freeSpans(0, 100, { { 10, 20 }, { 15, 30 }, { 90, 120 } })
eq(#sp, 2, 'free spans: two'); eq(sp[1][2], 10, 'free spans: first ends at 10'); eq(sp[2][1], 30, 'free spans: second from 30')

-- a sweep: every window size of the hub menu at both views, at many places, keeps the rules
local sizes = { { 420, 300 }, { 560, 440 }, { 640, 520 }, { 700, 580 }, { 800, 545 }, { 820, 498 }, { 900, 498 },
  { 960, 498 }, { 960, 600 }, { 1280, 720 }, { 600, 380 }, { 900, 470 } }
for _, sw in ipairs({ 1280, 960 }) do
  local scr = SCREEN[sw]
  for _, s in ipairs(sizes) do
    local w, h = math.min(s[1], scr.width), math.min(s[2], scr.height)
    for _, fx in ipairs({ 0, 0.25, 0.5, 0.75, 1 }) do
      for _, fy in ipairs({ 0, 0.5, 1 }) do
        local win = { x = math.floor((scr.width - w) * fx), y = math.floor((scr.height - h) * fy), width = w, height = h }
        sound(('sweep %d %dx%d at %d,%d'):format(sw, w, h, win.x, win.y), win, sw, place(win, sw))
      end
    end
  end
end

print(string.format('howcore: %d checks, %d failed', count, fails))
if fails > 0 then os.exit(1) end
