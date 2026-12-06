-- luajit spellpreview_core_test.lua && lua5.3 spellpreview_core_test.lua (CI runs it from the repo root)
-- The Spellbook's spell preview (O890): the data file (parses, every row a chaos spell of spelldata.lua, steps well formed,
-- every effect and projectile id a number of the pair's range), the steps of a spell, the area tiles (centre, target, front
-- turned east), the target rule, the timeline (effects, projectiles, area fan-out, delays, loop), what plays when, phases,
-- the projectile pattern and place, sprite index, extent, layout, pixel of a tile, the floor.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'spellpreview_core.lua')
dofile(dir .. 'spellpreview_data.lua')
dofile(dir .. '../game_chaosspells/spelldata.lua')
local P = ChaosSpellPreviewCore
local D = ChaosSpellPreviewData
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(not not c, true, what) end

-- the data file
eq(D.dist, 3, 'the target three tiles east')
local known = {}
for _, s in ipairs(ChaosSpellData) do known[s.id] = s end
local rows, bad = 0, 0
for id, row in pairs(D.spells) do
  rows = rows + 1
  if not known[id] then bad = bad + 1; print('preview row of no chaos spell: ' .. tostring(id)) end
  ok(row.d == 1 or row.d == 3, 'distance of spell ' .. id)
  ok(#row.s > 0 and #row.s <= 40, 'steps of spell ' .. id)
  for _, st in ipairs(row.s) do
    local k = st[1]
    local n = (k == 'e' and 5) or (k == 'm' and 7) or (k == 'a' and 3) or -1
    if #st ~= n or st[2] <= 0 or st[2] > 65535 then bad = bad + 1; print('bad step of spell ' .. id) end
  end
end
eq(bad, 0, 'every row is a chaos spell with clean steps')
ok(rows >= 120, 'most chaos spells have a preview (' .. rows .. ')')

local steps, d = P.stepsOf(D, 202)
ok(steps and d == 3, 'Forked Storm has steps at distance 3')
eq(P.stepsOf(D, 999999), nil, 'no row: no preview')
eq(P.stepsOf(nil, 202), nil, 'no data')

-- area tiles
local around = { area = { { 0, 1, 0 }, { 1, 3, 1 }, { 0, 1, 0 } }, center = 'caster', target = 'area' }
local tiles = P.areaTiles(around, 3)
eq(#tiles, 5, 'a cross of five with the centre hit')
local set = {}
for _, t in ipairs(tiles) do set[t.x .. ',' .. t.y] = true end
ok(set['0,0'] and set['0,-1'] and set['1,0'] and set['-1,0'] and set['0,1'], 'round the caster')
local onTarget = { area = { { 1, 1, 1 }, { 1, 2, 1 }, { 1, 1, 1 } }, center = 'target', target = 'area' }
tiles = P.areaTiles(onTarget, 3)
eq(#tiles, 8, 'a ring without the centre')
set = {}
for _, t in ipairs(tiles) do set[t.x .. ',' .. t.y] = true end
ok(set['2,-1'] and set['4,1'] and not set['3,0'], 'round the target 3 east')
local front = { area = { { 1, 1, 1 }, { 0, 1, 0 }, { 0, 2, 0 } }, center = 'caster', target = 'front' }
tiles = P.areaTiles(front, 3)
set = {}
for _, t in ipairs(tiles) do set[t.x .. ',' .. t.y] = true end
ok(set['1,0'] and set['2,0'] and set['2,-1'] and set['2,1'], 'a north wave turned to face east')
eq(#P.areaTiles({ target = 'single' }, 3), 0, 'no matrix: no tiles')

ok(P.hasTarget({ target = 'single' }, {}), 'single target: a target')
ok(P.hasTarget({ target = 'self' }, { { 'm', 1, 0, 0, 3, 0, 0 } }), 'a projectile: a target')
ok(not P.hasTarget({ target = 'self' }, { { 'e', 1, 0, 0, 0 } }), 'self: none')

-- timeline
local phases = function(kind, id) return kind == 'm' and 2 or 5 end
local tl = P.timeline({ { 'e', 10, 3, 0, 0 }, { 'm', 20, 0, 0, 3, 0, 0 }, { 'a', 30, 250 } }, P.areaTiles(around, 3), phases)
eq(#tl.items, 2 + 5, 'effect, projectile and five area tiles')
eq(tl.items[1].dur, 500, 'five phases of 100 ms')
eq(tl.items[2].dur, P.flightMs(0, 0, 3, 0), 'the flight')
eq(P.flightMs(0, 0, 4, 0), 300, '150 x sqrt(4)')
eq(P.flightMs(0, 0, 0, 0), 150, 'never shorter than one tile')
eq(tl.items[3].start, 250, 'the area at its delay')
eq(tl.total, 750 + P.PAUSE_MS, 'the loop: the last end and the pause')
eq(P.timeline({}, {}, phases).total, 0, 'no steps: no loop')
eq(#P.timeline({ { 'e', 0, 1, 1, 0 } }, {}, phases).items, 0, 'a zero id is skipped')

local act = P.activeAt(tl, 100)
eq(#act, 2, 'at 100 ms the effect and the projectile')
act = P.activeAt(tl, 300)
eq(#act, 6, 'at 300 ms the effect and the area')
eq(#P.activeAt(tl, 800), 0, 'the pause')
eq(#P.activeAt(tl, tl.total + 100), 2, 'the loop starts again')

eq(P.phaseAt({ kind = 'e' }, 0, 5), 0, 'first phase'); eq(P.phaseAt({ kind = 'e' }, 250, 5), 2, 'third phase')
eq(P.phaseAt({ kind = 'e' }, 9999, 5), 4, 'the last held'); eq(P.phaseAt({ kind = 'm' }, 250, 2), 0, 'a projectile loops')
local px, py = P.missilePattern(1, 0); ok(px == 2 and py == 1, 'east pattern')
px, py = P.missilePattern(0, -1); ok(px == 1 and py == 0, 'north pattern')
px, py = P.missilePattern(-1, 1); ok(px == 0 and py == 2, 'south-west pattern')
local x, y = P.place({ item = { kind = 'm', fx = 0, fy = 0, tx = 4, ty = 0 }, frac = 0.5 })
ok(x == 2 and y == 0, 'half way')
x, y = P.place({ item = { kind = 'e', x = 3, y = 1 }, frac = 0.2 })
ok(x == 3 and y == 1, 'an effect on its tile')

-- sprites, extent, layout
local info = { w = 2, h = 2, layers = 1, px = 1, py = 1, pz = 1, phases = 3, sprites = {} }
for i = 1, 12 do info.sprites[i] = 100 + i end
eq(P.spriteAt(info, 0, 0, 0, 0, 0, 0, 0), 101, 'first sprite')
eq(P.spriteAt(info, 1, 1, 0, 0, 0, 0, 0), 104, 'top left tile of phase 0')
eq(P.spriteAt(info, 0, 0, 0, 0, 0, 0, 2), 109, 'phase 2')
eq(P.spriteAt(info, 0, 0, 0, 0, 0, 0, 3), 101, 'phases wrap')
eq(P.spriteAt(nil, 0, 0, 0, 0, 0, 0, 0), 0, 'no thing')
local x0, y0, x1, y1 = P.extent(tl, function(kind, id) return id == 10 and 2 or 1, id == 10 and 2 or 1 end, { x = 3, y = 0 })
ok(x0 == -1 and y0 == -1 and x1 == 4 and y1 == 2, 'extent: area, the 2x2 effect up-left of its tile, target')
local ax0, ay0, ax1, ay1 = P.extent({ items = {} }, nil, nil, P.areaTiles(onTarget, 3))
ok(ax0 == 0 and ay0 == -1 and ax1 == 5 and ay1 == 2, 'extent: the hit tiles round the target and the caster')
local L = P.layout(x0, y0, x1, y1, 260, 140)
eq(L.T, 32, 'fits at 32 px')
eq(L.tileX, math.floor((260 - 5 * 32) / 2 + 0.5) + 32, 'tile 0 x')
L = P.layout(-5, -5, 6, 6, 260, 140)
eq(L.T, 12, 'an 11 x 11 area at 12 px')
L = P.layout(-30, 0, 30, 1, 260, 140)
eq(L.T, P.MIN_TILE, 'never under the least tile')
L = P.layout(0, 0, 1, 1, 64, 64)
local lx, ly = P.tilePixel(L, 0, 0, 1, 1, 8, 8)
eq(lx, L.tileX - 32 - 8, 'tile w 1 one tile left, displacement 8'); eq(ly, L.tileY - 32 - 8, 'and up')
local fl = P.floor(P.layout(-1, -1, 2, 2, 96, 96), P.areaTiles(around, 3))
eq(#fl, 9, 'nine floor tiles')
local hits = 0
for _, t in ipairs(fl) do if t.hit then hits = hits + 1 end end
eq(hits, 5, 'five hit')

print(string.format('spellpreview_core_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
