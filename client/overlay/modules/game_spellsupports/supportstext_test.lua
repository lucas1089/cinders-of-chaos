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

print(string.format('supportstext_test: %d checks, %d failed', n, fails))
if fails > 0 then os.exit(1) end
