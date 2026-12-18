-- run from the repo root: luajit client/overlay/modules/game_passivetree/toolbarview_test.lua (and lua5.3)
local dir = arg[0]:match('^(.*)/[^/]*$') or '.'
dofile(dir .. '/toolbarview.lua')
local T = TreeToolbar
local function eq(a, b, m) if a ~= b then error((m or '') .. ' expected ' .. tostring(b) .. ' got ' .. tostring(a), 2) end end

-- 8 buttons in a 1024 px window: 12 px sides, 4 px gaps
local r = T.row(1024, 8, 4, 12, 150)
eq(r.width, 121, 'width'); eq(r.left, 14, 'left')
-- capped at max on a wide window, the row centred
r = T.row(1920, 8, 4, 12, 150)
eq(r.width, 150); eq(r.left, math.floor((1920 - (150 * 8 + 28)) / 2))
-- a narrow window: the buttons shrink, never below 0, the row stays inside
r = T.row(800, 8, 4, 12, 150)
eq(r.width, 93); eq(r.left + r.width * 8 + 28 <= 800 - 12, true, 'inside')
eq(T.row(10, 8, 4, 12, 150).width, 0)
eq(T.row(500, 0, 4, 12).width, 0)

-- fit: 6 px per byte
local function measure(s) return #s * 6 end
local text, cut = T.fit('Primary: Strength', 200, measure)
eq(text, 'Primary: Strength'); eq(cut, false)
text, cut = T.fit('Primary: Dexterity, Distance skill, Physical damage', 120, measure)
eq(cut, true); eq(text:sub(-3), '...'); eq(#text * 6 <= 120, true, 'fits')
eq(text, 'Primary: Dexterit...')
text = T.fit('Primary: Dexterity, Distance skill, Physical damage', 132, measure)
eq(text, 'Primary: Dexterity...', 'trailing comma and space dropped')
text = T.fit('abc', 6, measure)
eq(text, '...')
eq((T.fit('', 10, measure)), '')
-- a UTF-8 character is never cut in two
text = T.fit('Secund\195\161rio: Vida', 48, measure)
eq(text, 'Secun...')
text = T.fit('Secund\195\161rio: Vida', 54, measure)
eq(text, 'Secund...')
text = T.fit('Secund\195\161rio: Vida', 66, measure)
eq(text, 'Secund\195\161...')
print('toolbarview_test: ok')

-- O899: the tree budget counter
local function trs(fmt, ...) return string.format(fmt, ...) end
eq(T.budget(nil, trs), nil, 'no budget')
eq(T.budget({total = 'x', cap = 250}, trs), nil, 'broken budget')
eq(T.budget({total = 10, cap = 0}, trs), nil, 'no cap')
local b = T.budget({total = 180, cap = 250, over = 0}, trs)
eq(b.text, 'Tree 180/250'); eq(b.full, false)
eq(b.tooltip:find('at most 250 points', 1, true) ~= nil, true, 'the rule in the tooltip')
eq(b.tooltip:find('so far', 1, true), nil, 'nothing past the cap yet')
b = T.budget({total = 250, cap = 250, over = 12}, trs)
eq(b.text, 'Tree 250/250'); eq(b.full, true)
eq(b.tooltip:find('so far: 12', 1, true) ~= nil, true, 'the points past the cap')

-- the zoom pair: centred when the room between the bars holds it, moved into that room, else above the bars
local z = T.zoomPlace(640, 404, 876, 96, 8, 8)
eq(z.shift, 0, '1280: centred'); eq(z.raise, false, '1280: on the bottom line')
z = T.zoomPlace(480, 404, 556, 96, 8, 8)
eq(z.raise, true, '960: no room between the bars, above them')
z = T.zoomPlace(420, 404, 836, 96, 8, 8)
eq(z.raise, false, 'room off centre'); eq(z.shift, 420 - 620, 'moved into the room between the bars')
eq(420 - z.shift + 100 <= 836 - 8 and 420 - z.shift - 100 >= 404 + 8, true, 'clear of both bars')

-- Info & Bonuses sized to its lines (UI tour 2026-12-10)
eq(T.statsHeight(330, 50, 80, 672, 8, 120), 380, '1280 x 720: all lines show')
eq(T.statsHeight(400, 50, 80, 492, 8, 120), 404, '960 x 540: up to the search bar, the list scrolls')
eq(T.statsHeight(40, 50, 80, 672, 8, 120), 120, 'few lines: never lower than the floor')
eq(T.statsHeight(330, 50, 80, 150, 8, 120), 120, 'no room: the floor')
eq(T.statsHeight(nil, nil, nil, nil, nil, nil), 0, 'no numbers')

-- the Primary / Secondary line on two lines when one is too short (UI audit 16)
local px = function(s) return #s * 6 end
local fl = T.fitLines('Primary: A, B   Secondary: C, D', 600, px)
eq(#fl.lines, 1, 'fits: one line'); eq(fl.cut, false, 'fits: nothing hidden')
fl = T.fitLines('Primary: A, B   Secondary: C, D', 120, px)
eq(#fl.lines, 2, 'too long: two lines'); eq(fl.lines[1], 'Primary: A, B', 'first part'); eq(fl.lines[2], 'Secondary: C, D', 'second part')
eq(fl.cut, false, 'both parts fit')
fl = T.fitLines('Primary: Magic level, Intelligence   Secondary: Mana leech, Life leech', 90, px)
eq(fl.cut, true, 'a long part keeps its ellipsis'); eq(#fl.lines, 2, 'still two lines')
eq(#fl.lines[1] * 6 <= 90 and #fl.lines[2] * 6 <= 90, true, 'each line fits')
fl = T.fitLines('one long part only with no separator', 60, px)
eq(#fl.lines, 1, 'no separator: one cut line'); eq(fl.cut, true, 'cut')
