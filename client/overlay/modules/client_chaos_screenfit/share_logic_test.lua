-- luajit share_logic_test.lua && lua5.3 share_logic_test.lua (from anywhere; CI runs it from the repo root)
-- O952: the pure rules of windows sized by a share of the screen. The real windows on their .otui trees are walked by
-- screenfit_centre_test.lua (section "windows sized by a share of the screen").
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'share_logic.lua')
local S = WindowShareLogic
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- the option
eq(S.mode(nil), S.AUTO, 'no option (a client without base patch 0247): automatic')
eq(S.mode(1), S.AUTO, '1 automatic')
eq(S.mode(2), S.FIXED, '2 fixed')
eq(S.mode('2'), S.FIXED, 'saved as text')
eq(S.mode(7), S.AUTO, 'anything else: automatic')

-- the share of a window
local d = S.shareOf('huntWindow')
eq(d.width, S.DEFAULT.width, 'a plain entry takes the default width share')
eq(d.height, S.DEFAULT.height, 'and the default height share')
eq(S.shareOf('shopWindow').width, 0.58, 'a big window has its own share')
eq(S.shareOf('craftingWindow'), nil, 'an excluded window does not grow')
eq(S.shareOf('someDialog'), nil, 'a window not on the list does not grow')
eq(S.shareOf(nil), nil, 'no id')
for id in pairs(S.SHARES) do eq(S.EXCLUDED[id], nil, id .. ' is not both on the list and excluded') end
for id, why in pairs(S.EXCLUDED) do eq(type(why) == 'string' and #why > 10, true, id .. ' is excluded with a reason') end

-- one axis: the share, at least the designed size, at most 1.5 times it, inside the room
eq(S.axis(640, 0.55, 1920, nil), 960, '0.55 of 1920 = 1056, capped at 1.5 x 640')
eq(S.axis(800, 0.55, 1920, nil), 1056, '0.55 of 1920 inside 1.5 x 800')
eq(S.axis(800, 0.55, 1280, nil), 800, '0.55 of 1280 = 704: never under the designed 800')
eq(S.axis(500, 0.70, 1080, 700), 700, 'the room caps it')
eq(S.axis(500, 0.70, 1080, 450), 500, 'a room under the designed size: the designed size (the fit rule lowers it)')
eq(S.axis(500, 0.70, 1080, nil, 600), 750, 'a minimum of its own over the designed size (1.5 x 500 still caps it)')
eq(S.axis(500, 0.10, 1080, nil, 600), 600, 'the minimum holds against a small share')
eq(S.axis(500, 0.90, 1080, nil, nil, 620), 620, 'a maximum of its own')
eq(S.axis(500, 0.70, 0 / 0, nil), 500, 'NaN screen: the designed size')
eq(S.axis(0, 0.70, 1080, nil), 0, 'no designed size yet: left alone')

-- the size: width first, then the room for that width
local plain = { width = 640, height = 560 }
local s = S.size(plain, d, { width = 1920, height = 1080, roomHeight = 909 })
eq(s.width, 960, '1920 x 1080: width 1.5 x 640'); eq(s.height, 756, 'height 0.70 of 1080')
s = S.size(plain, d, { width = 2560, height = 1440, roomHeight = 1200 })
eq(s.width, 960, '2560 x 1440: capped width'); eq(s.height, 840, 'capped height')
s = S.size(plain, d, { width = 960, height = 540, roomHeight = 494 })
eq(s.width, 640, '960 x 540: the designed width'); eq(s.height, 560, 'the designed height (the fit rule lowers it)')
-- the room of a width (fit_logic F.clearTop): wider than 680 keeps under the character plate, 491 rows at 1280 x 720
local function room(width) return width > 680 and 491 or 549 end
s = S.size(plain, d, { width = 1280, height = 720, roomHeight = room })
eq(s.width, 640, '1280 x 720: no wider, it would lose the room beside the plate')
eq(s.height, 560, 'and keeps its designed height there')
s = S.size({ width = 640, height = 400 }, d, { width = 1280, height = 720, roomHeight = room })
eq(s.width, 640, 'a low window: beside the plate it gets 503 rows, under it only 491: the designed width')
eq(s.height, 503, 'and 0.70 of 720 in height')
s = S.size({ width = 640, height = 400 }, d, { width = 1280, height = 720, roomHeight = function(wd) return wd > 680 and 520 or 549 end })
eq(s.width, 704, 'a low window grows wider when the room under the plate holds its height')
eq(s.height, 503, 'height')
s = S.size(plain, d, { width = 1920, height = 1080, roomHeight = function(wd) return wd > 900 and 851 or 909 end })
eq(s.width, 960, 'a big screen: the room under the plate still holds 756')
eq(s.height, 756, 'height')
eq(S.size(nil, d, {}), nil, 'no designed size')

-- the lists take the room
local function item(rect, scroll, shown) return { rect = rect, scroll = scroll, shown = shown ~= false, parent = 0 } end
local before = { item({ x = 0, y = 0, width = 600, height = 400 }, true), item({ x = 0, y = 400, width = 100, height = 20 }, false) }
local after = { item({ x = 0, y = 0, width = 900, height = 580 }, true), item({ x = 0, y = 580, width = 100, height = 20 }, false) }
local g = S.grows(before, after, 300, 196)
eq(g.width, true, 'the list takes the width'); eq(g.height, true, 'and the height')
after[1].rect.height = 420
g = S.grows(before, after, 300, 196)
eq(g.height, false, 'a list that grew by 20 of 196 rows: the height is not kept')
after[1].shown = false
g = S.grows(before, after, 300, 196)
eq(g.width, false, 'a hidden list does not count')
g = S.grows({ item({ x = 0, y = 0, width = 600, height = 400 }, false) }, { item({ x = 0, y = 0, width = 900, height = 600 }, false) }, 300, 200)
eq(g.width or g.height, false, 'a panel that is no list does not count')
eq(S.grows(before, { after[1] }, 300, 196).width, false, 'the widgets changed')

-- the growth kept the window whole
local win0, win1 = { x = 0, y = 0, width = 640, height = 560 }, { x = 0, y = 0, width = 960, height = 756 }
local function it(id, parent, x, y, w, h) return { id = id, parent = parent, shown = true, rect = { x = x, y = y, width = w, height = h } } end
local b = { it('grain', 0, 0, 0, 640, 560), it('list', 0, 10, 10, 620, 500), it('close', 0, 560, 520, 70, 30) }
local a = { it('grain', 0, 0, 0, 960, 756), it('list', 0, 10, 10, 940, 696), it('close', 0, 880, 716, 70, 30) }
-- the grain covers the list and the button by design, and still does
local ok, why = S.verify(b, a, win0, win1)
eq(ok, true, 'grown whole: ' .. tostring(why))
a[3] = it('close', 0, 560, 520, 70, 30)
a[2] = it('list', 0, 10, 10, 940, 696)
ok, why = S.verify(b, a, win0, win1)
eq(ok, false, 'a button left where it was now meets the grown list')
eq(why, 'overlap: list / close', 'named')
a[3] = it('close', 0, 900, 780, 70, 30)
ok, why = S.verify(b, a, win0, win1)
eq(ok, false, 'a button under the bottom'); eq(why, 'under the bottom: close', 'named')
a[3] = it('close', 0, 970, 716, 70, 30)
ok, why = S.verify(b, a, win0, win1)
eq(ok, false, 'past the right edge'); eq(why, 'past the right edge: close', 'named')
a[3] = it('close', 0, 880, 716, 60, 30)
ok, why = S.verify(b, a, win0, win1)
eq(ok, false, 'a widget made smaller'); eq(why, 'smaller: close', 'named')
eq(S.verify(b, { a[1] }, win0, win1), false, 'the widgets changed')

-- whose size: ours (designed, grown, the fit rule's height), else someone else's and kept
local rec = { designed = { width = 640, height = 560 }, applied = { width = 960, height = 756 }, fitted = 491 }
eq(S.ours({ width = 640, height = 560 }, rec), true, 'the designed size')
eq(S.ours({ width = 960, height = 756 }, rec), true, 'the grown size')
eq(S.ours({ width = 640, height = 491 }, rec), true, 'the fit rule made it lower')
eq(S.ours({ width = 960, height = 491 }, rec), true, 'grown wide, made lower')
eq(S.ours({ width = 700, height = 560 }, rec), false, 'resized by the player: kept')
eq(S.ours({ width = 640, height = 610 }, rec), false, 'a height the module set: kept')
eq(S.ours({ width = 640, height = 560 }, nil), false, 'no record')

-- UI audit 2026-12-16: a phone window between the menu bar and the hotbar
local band = S.mobileBand({ y = 0, height = 540 }, 52, 420, 4)
eq(band.top, 56, 'under the menu bar'); eq(band.height, 360, 'above the globes')
band = S.mobileBand({ y = 0, height = 540 }, nil, nil, 4)
eq(band.top, 4, 'no menu bar: the root top'); eq(band.height, 532, 'no hotbar: the root bottom')
eq(S.mobileBand({ y = 0, height = 540 }, 300, 290, 4) ~= nil, true, 'a hotbar over the bar is ignored')
eq(S.mobileBand(nil, 52, 420, 4), nil, 'no root')
band = S.mobileBand({ y = 0, height = 540 }, 52, 420, 4)
eq(S.mobileY(100, 200, band), 100, 'fits where it is: kept')
eq(S.mobileY(0, 200, band), 56, 'over the menu bar: moved under it')
eq(S.mobileY(300, 200, band), 216, 'over the hotbar: moved above it')
eq(S.mobileY(80, 470, band), 56, 'taller than the band: its title under the bar')

if fails > 0 then error(fails .. ' failure(s)') end
print('share_logic_test: OK')
