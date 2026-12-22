-- Run from the repo root: luajit client/overlay/modules/game_spellsupports/supportstext_test.lua (also lua5.3)
local here = (arg and arg[0] or ''):match('^(.*)/[^/]*$') or '.'
dofile(here .. '/supportstext.lua')
local T = SupportsText
local fails, n = 0, 0
local function eq(a, b, name)
  n = n + 1
  if a ~= b then fails = fails + 1; print('FAIL ' .. name .. ': got ' .. tostring(a) .. ', want ' .. tostring(b)) end
end
local function maxLen(k) return function(s) return #s <= k end end

local long = "Heals you for 6% of the spell's damage (at most 8% of your max health per cast)"
eq((T.shorten(long, maxLen(200))), long, 'fits unchanged')
eq(select(2, T.shorten(long, maxLen(200))), false, 'fits flag')
eq((T.shorten('', maxLen(0))), '', 'empty')
eq((T.shorten(long, maxLen(30))), "Heals you for 6% of the...", 'cut at a word')
eq(select(2, T.shorten(long, maxLen(30))), true, 'cut flag')
eq(#T.shorten(long, maxLen(30)) <= 30, true, 'cut fits')
eq((T.shorten(long, maxLen(42))), "Heals you for 6% of the spell's damage...", 'trailing paren dropped')
eq((T.shorten('Supports: one, two, three', maxLen(21))), 'Supports: one, two...', 'trailing comma dropped')
eq((T.shorten('Abcdefghijklmnop qrs', maxLen(8))), 'Abcde...', 'first word cut by chars')
eq((T.shorten('Abcdefghijklmnop', maxLen(2))), '...', 'nothing fits')
-- a fits() that is not about length: at most 2 "lines" of 20 characters (wrap)
local function twoLines(s) return select(2, T.wrap(s, 20):gsub('\n', '')) <= 1 end
local cut = T.shorten(long, twoLines)
eq(twoLines(cut), true, 'two lines fit')
eq(cut:sub(-3), '...', 'two lines ellipsis')
eq(twoLines(cut:sub(1, -4) .. ' damage...'), false, 'longest that fits')

eq(T.wrap('a b c', 60), 'a b c', 'wrap short')
eq(T.wrap('one two three four', 9), 'one two\nthree\nfour', 'wrap lines')
eq(T.wrap('one two three four five', 9, '  '), 'one two\n  three\n  four\n  five', 'wrap indent')
eq(T.wrap('', 9), '', 'wrap empty')
eq(T.wrap('averyveryverylongword x', 5), 'averyveryverylongword\nx', 'wrap long word')
for line in T.wrap(long, 40, '    '):gmatch('[^\n]+') do eq(#line <= 40, true, 'wrap width ' .. line) end

-- the three sockets stay inside their panel in every layout, with the free line and without it
for name, l in pairs(T.LAYOUTS) do
  eq(T.detailsHeight(l) <= l.details, true, name .. ': the sockets fit the panel')
  local alone = { info = T.infoAlone(l.info, l.free), free = T.NO_FREE, freeTop = l.freeTop, socket = l.socket }
  eq(T.detailsHeight(alone), T.detailsHeight(l), name .. ': without the free line the separator stays')
end
eq(T.NO_FREE > 0, true, 'never a height of 0: the client gives such a label the height of its text')

-- O451: the free support of the held spell modifier mastery (server spell.free), the line of the rune window
local free = {choice = 7, name = 'Crimson Fork', support = 'fork', supportName = 'Fork', active = true}
local mod = 'Crimson Covenant forks to 1 more enemy within 3 sqm for 26% of the hit. A reduced Fork rune, free.'
eq(T.freeLine(free, 'Crimson Covenant', mod), 'Tree mastery Crimson Fork: ' .. mod, 'free line with the mastery sentence')
eq(T.freeLine(free, 'Crimson Covenant', nil), 'Tree mastery Crimson Fork: Crimson Covenant: a reduced Fork rune, free.',
  'free line without game_passivetree: the short form')
eq(T.freeLine(free, 'Crimson Covenant', ''):find('A reduced', 1, true), nil, 'the short form starts lower case after the spell')
local shadowed = {choice = 7, name = 'Crimson Fork', support = 'fork', supportName = 'Fork', active = false}
eq(T.freeLine(shadowed, 'Crimson Covenant', mod), 'Tree mastery Crimson Fork: ' .. mod
  .. ' A stronger socketed rune of the same support counts instead.', 'a stronger rune counts: said so')
eq(T.freeLine(nil, 'X', mod), nil, 'no free support: no line')
eq(T.freeLine(5, 'X', mod), nil, 'a bad server value: no line')
eq(T.freeLine({choice = 'x'}, 'X', mod), nil, 'a choice that is no number: no line')
eq(T.freeLine({choice = 3}, nil, nil), 'Tree mastery : : a reduced  rune, free.', 'missing fields: no error')
-- the pt-BR words of the line (client_chaos_locale/pt_br.lua)
do
  local here2 = here:gsub('game_spellsupports$', 'client_chaos_locale')
  local ok, pt = pcall(dofile, here2 .. '/pt_br.lua')
  if ok and type(pt) == 'table' then
    for _, key in ipairs({'Tree mastery %s: %s', '%s: a reduced %s rune, free.',
        'A stronger socketed rune of the same support counts instead.'}) do
      eq(type(pt[key]) == 'string' and pt[key] ~= '', true, 'pt-BR of ' .. key)
    end
  end
end

-- the window's layout by the screen's room (UI tour 2026-12-10)
do
  local L = T.LAYOUTS
  eq(T.layoutFor(nil).name, 'full', 'a phone or no screen: the style')
  eq(T.layoutFor(700).name, 'full', 'a tall screen: full')
  eq(T.layoutFor(556).name, 'medium', '1280 x 720 above the hotbar: medium')
  eq(T.layoutFor(476).name, 'short', '960 x 540: short')
  for _, room in ipairs({ 476, 556, 616, 700 }) do
    local l = T.layoutFor(room)
    eq(l.window <= room or l.name == 'full', true, 'the window fits a room of ' .. room)
  end
  for name, l in pairs(L) do
    eq(T.columnHeight(l) <= l.window - T.FRAME, true, name .. ': the column fits inside the frame')
    -- three sockets and their spacing, under the header (name 16, info, free, separator 4 + 1, 4 of margin, padding 8)
    local header = 16 + 2 + l.info + l.freeTop + l.free + 4 + 1 + 4
    eq(header + 3 * l.socket + 8 + 8 <= l.details, true, name .. ': three sockets fit the details panel')
    eq(l.buttons[2] <= l.socket - 4, true, name .. ': the buttons fit inside a socket')
    -- the name (16), the text (2 apart on the short layout) inside the socket's padding
    eq(16 + (name == 'short' and 2 or 0) + l.text <= l.socket - 2 * T.SOCKET_PAD, true, name .. ': the socket text fits')
    eq(T.textLines(l.text), name == 'short' and 2 or 3, name .. ': the socket text holds its whole lines')
  end
  eq(L.short.window <= 476, true, 'short fits 960 x 540')
  eq(T.textLines(40), 2, 'a 40 px box holds two lines of this font, not three')
  eq(T.textLines(42), 3, 'three lines need 42 px')
  eq(T.textLines(28), 1, 'a 28 px box holds one line')
end

-- the locked third socket (UI tour 2026-12-10, sixth review: cut at "Needs level..." in the short layout): whole in the
-- lines of the short layout's text box, in English and pt-BR, also with a four-digit level and many orbs
do
  local function lines(s) return select(2, T.wrap(s, T.TEXT_CHARS):gsub('\n', '')) + 1 end
  local most = T.textLines(T.LAYOUTS.short.text)
  eq(most, 2, 'the short socket text holds two lines')
  local pt = dofile(here .. '/../client_chaos_locale/pt_br.lua')
  for _, lang in ipairs({ 'en', 'pt-BR' }) do
    if lang == 'pt-BR' then
      _G.tr = function(k, ...) return string.format(pt[k] or k, ...) end
    end
    for _, c in ipairs({ { 200, 2, 0 }, { 1500, 2, 99 }, { 80, 1, 3 } }) do
      local text = T.lockedText(c[1], c[2], c[3])
      eq(lines(text) <= most, true, lang .. ': the locked socket whole in ' .. most .. ' lines: ' .. T.wrap(text, T.TEXT_CHARS))
      eq(text:find(tostring(c[1]), 1, true) ~= nil, true, lang .. ': the level shows: ' .. text)
      eq(text:find(tostring(c[2]), 1, true) ~= nil and text:find(tostring(c[3]), 1, true) ~= nil, true, lang .. ': the orbs show')
    end
    eq(pt['Needs level %d and %d Orbs of Sockets (you have %d).'] ~= nil, true, 'pt-BR has the locked socket text')
  end
  _G.tr = nil
  -- the old sentence did not fit (the regression this guards)
  eq(lines('Opens with 2 Orbs of Sockets (you have 0). Needs level 200.') > most, true, 'the old sentence took a line more')
end

print(string.format('supportstext_test: %d checks, %d failed', n, fails))
if fails > 0 then os.exit(1) end
