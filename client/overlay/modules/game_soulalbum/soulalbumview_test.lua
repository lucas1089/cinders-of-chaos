-- Self test of soulalbumview.lua (no client needed). Run from the repository root (CI runs it with luajit and lua5.3):
--   luajit client/overlay/modules/game_soulalbum/soulalbumview_test.lua
local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(here .. 'soulalbumview.lua')
local V = SoulAlbumView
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

-- the album as soulalbum.lua sends it
local album = {
  pages = { { k = 'humanoids:easy', c = 'Humanoids', cat = 'humanoids', d = 'easy', h = 8, t = 8, f = 1 },
    { k = 'beasts:harmless', c = 'Beasts', cat = 'beasts', d = 'harmless', h = 2, t = 3 },
    { k = 'undead:deadly', c = 'Undead', cat = 'undead', d = 'deadly', h = 0, t = 8 },
    'junk', { c = 'no key' } },
  filled = 1, bonus = { { cat = 'humanoids', c = 'Humanoids', p = 1 }, { cat = 'x', c = 'X', p = 0 } },
  dust = 12, gain = { souls = 3, cards = 4 }, perPage = 1, maxFamily = 2,
  titles = { { pages = 1, text = 'Soulbinder', held = 1 }, { pages = 10, text = 'Soul Archivist' },
    { pages = 40, text = 'Keeper of Souls' } } }

local rows = V.pageRows(album)
eq(#rows, 3, 'three pages, junk rows dropped')
eq(rows[1].family, 'Humanoids', 'family')
eq(rows[1].band, 'Easy', 'band name')
eq(P(rows[1].progress), '8 / 8', 'progress')
ok(rows[1].full, 'a full page')
eq(rows[1].color, V.COLOR_FULL, 'full colour')
eq(rows[2].color, V.COLOR_PART, 'part colour')
eq(rows[3].color, V.COLOR_NONE, 'empty colour')
eq(V.band('nope'), 'Other', 'unknown band')
eq(P(V.dustLine(album)), 'Soul Dust: 12', 'dust')
eq(P(V.recycleLine(album, false)), 'Recycle duplicates: +3 dust', 'recycle souls')
eq(P(V.recycleLine(album, true)), 'Recycle duplicates: +7 dust', 'recycle with cards')
eq(P(V.recycleLine({ gain = {} }, true)), 'No duplicates to recycle', 'nothing to recycle')
local b = V.bonusLines(album)
eq(#b, 1, 'a zero bonus is not shown')
eq(P(b[1]), 'Humanoids: +1% damage', 'bonus line')
eq(P(V.titleLine(album)), 'Next title: Soul Archivist at 10 pages (1 now)', 'next title')
eq(P(V.titleLine({ filled = 40, titles = album.titles })), 'Every album title held (40 pages)', 'every title')
eq(P(V.filledLine(album)), '1 pages filled - +1% a page, at most +2% a family', 'filled line')

-- a page
local page = { k = 'beasts:harmless', c = 'Beasts', d = 'harmless', slots = {
  { k = 'bat', n = 'Bat', l = 122, s = 2, st = 4, p = 4 },
  { k = 'rat', n = 'Rat', l = 21, s = 0, st = 2, b = 1, p = 4 },
  { k = 'snake', n = 'Snake', l = 28, s = 0, st = 1, p = 4 },
  { k = 'hidden', s = 0, st = 0, l = 99, p = 4 },
  { k = 'poor', n = 'Poor', l = 5, s = 0, st = 3, p = 4 },
  { k = 'one', n = 'One', l = 5, s = 1, st = 3, p = 4 } } }
local s = V.slotRows(page)
eq(#s, 6, 'six slots')
eq(P(s[1].name), 'Bat', 'name of a known monster')
eq(P(s[1].souls), '2 souls', 'souls held')
eq(P(s[6].souls), '1 soul', 'one soul')
eq(P(s[2].souls), 'No soul', 'no soul')
ok(s[2].canBuy, 'can buy')
eq(P(s[2].buy), 'Buy (4 dust)', 'buy text')
eq(P(s[3].tip), 'Study it in the Bestiary to buy its soul.', 'not studied')
eq(P(s[4].name), 'Unknown monster', 'an undiscovered slot hides its name')
eq(s[4].look, 0, 'and its look')
eq(P(s[5].tip), 'Not enough Soul Dust.', 'no dust')
eq(P(s[1].tip), 'You hold this soul.', 'held')
eq(P(V.pageTitle(page)), 'Beasts - Harmless', 'page title')
eq(#V.slotRows(nil), 0, 'no page')
eq(#V.pageRows(nil), 0, 'no album')
eq(P(V.dustLine({ dust = 0 / 0 })), 'Soul Dust: 0', 'NaN dust')
local long = string.rep('x', 200)
eq(#V.pageRows({ pages = { { k = long, c = long, d = 'easy', h = 1, t = 2 } } })[1].family, V.MAX_TEXT, 'long text cut')

-- S2: the Bestiary Album tab appears only after the server sends hello (soulalbum_config.lua enabled)
local fh = io.open(here .. 'soulalbum.lua', 'r')
if fh then
  local src = fh:read('*a'); fh:close()
  ok(src:find("msg.action == 'hello'", 1, true) ~= nil, 'soulalbum enables on hello')
  local startFn = src:match('local function onGameStart%(%)(.-)\nend')
  ok(startFn and startFn:find('if enabled then addBestiaryTab() end', 1, true) ~= nil,
    'onGameStart adds the Album tab only when enabled')
  local endFn = src:match('local function onGameEnd%(%)(.-)\nend')
  ok(endFn and endFn:find('removeBestiaryTab()', 1, true) ~= nil, 'onGameEnd removes the Album tab')
end

print(string.format('soulalbumview_test: %d checks, %d failures', checks, failures))
if failures > 0 then os.exit(1) end
