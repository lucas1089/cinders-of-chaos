-- luajit scatterlogic_test.lua && lua5.3 scatterlogic_test.lua (from anywhere; CI runs it from the repo root)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'scatterlogic.lua')
local L = DamageScatterLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- key
eq(L.key('Chaos', 'Ana'), 'Chaos/Ana', 'key')
eq(L.key(nil, 'Ana'), '-/Ana', 'key without world')
eq(L.key('Chaos', ''), nil, 'no name, no key')
eq(L.key('Chaos', nil), nil, 'nil name, no key')

-- sanitize
local d = L.sanitize(nil)
eq(d.enabled, true, 'on by default')
eq(d.level, 2, 'level 2 by default')
eq(L.sanitize('junk').level, 2, 'junk -> default')
eq(L.sanitize({ enabled = false }).enabled, false, 'off is kept')
eq(L.sanitize({ enabled = 'no' }).enabled, true, 'a non-boolean flag is ignored')
eq(L.sanitize({ level = 0 }).level, 1, 'level clamps up')
eq(L.sanitize({ level = 9 }).level, 3, 'level clamps down')
eq(L.sanitize({ level = 2.6 }).level, 3, 'level rounds')
eq(L.sanitize({ level = '3' }).level, 3, 'level from text')
eq(L.sanitize({ level = 0 / 0 }).level, 2, 'nan -> default')
eq(L.sanitize({ level = math.huge }).level, 2, 'inf -> default')

-- per character
local node = L.withSettings(nil, 'W/A', { enabled = false, level = 3 })
node = L.withSettings(node, 'W/B', { level = 1, junk = 5 })
eq(L.settingsFor(node, 'W/A').enabled, false, 'A is off')
eq(L.settingsFor(node, 'W/A').level, 3, 'A level')
eq(L.settingsFor(node, 'W/B').enabled, true, 'B is on')
eq(L.settingsFor(node, 'W/B').level, 1, 'B level')
eq(node['W/B'].junk, nil, 'unknown fields are dropped')
eq(L.settingsFor(node, 'W/C').level, 2, 'a new character gets the default')
eq(L.settingsFor(node, nil).enabled, true, 'no key -> default')
eq(L.settingsFor('x', 'W/A').enabled, true, 'a bad node -> default')
local before = L.withSettings(node, 'W/A', { enabled = true })
eq(node['W/A'].enabled, false, 'withSettings does not touch its input')
eq(before['W/B'].level, 1, 'withSettings keeps the others')

-- rng: deterministic, inside [0, 1), not stuck
local r1, r2 = L.newRng(42), L.newRng(42)
local lo, hi = 1, 0
for i = 1, 5000 do
  local a, b = r1.next(), r2.next()
  eq(a, b, 'same seed, same stream')
  if a < lo then lo = a end
  if a > hi then hi = a end
  if a < 0 or a >= 1 then eq(a, 'in [0,1)', 'rng range') break end
end
eq(lo < 0.01 and hi > 0.99, true, 'the stream covers the range')
eq(L.newRng(0).next() >= 0, true, 'seed 0 works')
eq(L.newRng(-5).next() >= 0, true, 'a negative seed works')
eq(L.newRng('x').next() >= 0, true, 'a junk seed works')

-- roll: inside the level's bounds, centred, and the strength grows with the level
local rng = L.newRng(7)
for level = 1, L.LEVELS do
  local s = L.STRENGTH[level]
  local minx, maxx, miny, maxy, minsp, maxsp, sumx = 99, -99, 99, -99, 9, 0, 0
  for i = 1, 4000 do
    local dx, dy, sp = L.roll(level, rng)
    minx, maxx = math.min(minx, dx), math.max(maxx, dx)
    miny, maxy = math.min(miny, dy), math.max(maxy, dy)
    minsp, maxsp = math.min(minsp, sp), math.max(maxsp, sp)
    sumx = sumx + dx
    eq(dx == math.floor(dx) and dy == math.floor(dy), true, 'whole pixels')
  end
  eq(maxx <= s.x and minx >= -s.x, true, 'level ' .. level .. ' x bounds')
  eq(maxy <= s.y and miny >= -s.y, true, 'level ' .. level .. ' y bounds')
  eq(maxx >= s.x - 1 and minx <= -s.x + 1, true, 'level ' .. level .. ' reaches both sides')
  eq(minsp >= 1 - s.speed - 1e-9 and maxsp <= 1 + s.speed + 1e-9, true, 'level ' .. level .. ' speed bounds')
  eq(minsp < 1 and maxsp > 1, true, 'level ' .. level .. ' speed goes both ways')
  eq(math.abs(sumx / 4000) < s.x * 0.1, true, 'level ' .. level .. ' is centred')
end
eq(L.STRENGTH[1].x < L.STRENGTH[2].x and L.STRENGTH[2].x < L.STRENGTH[3].x, true, 'x grows with the level')
eq(L.STRENGTH[1].speed < L.STRENGTH[3].speed, true, 'speed spread grows with the level')
eq(L.STRENGTH[3].speed < 0.5, true, 'the engine clamp (0.5 .. 2) is never reached')
local dx, dy, sp = L.roll(99, L.newRng(1))
eq(type(dx) == 'number' and type(sp) == 'number', true, 'an unknown level uses the default')

-- pick: off -> nil; same square within the window -> same roll; later or elsewhere -> new roll
local on = { enabled = true, level = 3 }
local g = {}
local rng2 = L.newRng(11)
local p1 = { x = 100, y = 100, z = 7 }
eq(L.pick(g, { enabled = false, level = 3 }, p1, 0, rng2), nil, 'off -> nothing')
eq(L.pick(g, nil, p1, 0, rng2), nil, 'no settings -> nothing')
local ax, ay, as = L.pick(g, on, p1, 1000, rng2)
local bx, by, bs = L.pick(g, on, { x = 100, y = 100, z = 7 }, 1000 + L.GROUP_MS, rng2)
eq(ax == bx and ay == by and as == bs, true, 'the two numbers of one hit share a roll')
local changed = 0
for i = 1, 30 do
  local cx, cy = L.pick(g, on, p1, 5000 + i * 500, rng2)
  if cx ~= ax or cy ~= ay then changed = changed + 1 end
end
eq(changed > 15, true, 'later hits roll again')
local gx, gy, gz = {}, nil, nil
local ex = L.pick(gx, on, p1, 0, L.newRng(3))
local other = L.pick(gx, on, { x = 101, y = 100, z = 7 }, 10, L.newRng(99))
local elsewhere = 0
for s = 1, 20 do
  local grp = {}
  local a = L.pick(grp, on, p1, 0, L.newRng(s))
  local rb = L.newRng(s + 1000)
  local b = L.pick(grp, on, { x = 101, y = 100, z = 7 }, 10, rb)
  local c = L.roll(3, L.newRng(s + 1000))
  if b == c then elsewhere = elsewhere + 1 end
end
eq(elsewhere, 20, 'another square is a new roll, not the group')
local grp2 = {}
L.pick(grp2, on, p1, 0, L.newRng(5))
local f = { L.pick(grp2, on, { x = 100, y = 100, z = 8 }, 10, L.newRng(77)) }
eq(f[1], (L.roll(3, L.newRng(77))), 'another floor is a new roll')
eq(select('#', L.pick({}, on, nil, 0, L.newRng(1))), 3, 'a missing position still rolls')

-- ---------------------------------------------------------------- typed impact numbers (base patch 0100)
-- types: the same numbers as the server enum (server/src-patches 0051) and chaos_constants.lua
eq(L.TYPE.NORMAL, 0, 'type normal'); eq(L.TYPE.CRITICAL, 1, 'type critical'); eq(L.TYPE.CONDITION, 2, 'type condition')
eq(L.TYPE.MANA_DRAIN, 3, 'type mana drain'); eq(L.TYPE.MANA_GAIN, 4, 'type mana gain')
eq(L.TYPE.ENERGY_SHIELD, 5, 'type energy shield')
-- modes: Otc::MessageMode of this client (const.h), not the 10.98 wire numbers
eq(L.MODE.DAMAGE_DEALT, 21, 'mode damage dealt'); eq(L.MODE.DAMAGE_RECEIVED, 22, 'mode damage received')
eq(L.MODE.HEAL, 23, 'mode heal'); eq(L.MODE.EXP, 24, 'mode exp'); eq(L.MODE.DAMAGE_OTHERS, 25, 'mode damage others')
eq(L.MODE.HEAL_OTHERS, 26, 'mode heal others'); eq(L.MODE.EXP_OTHERS, 27, 'mode exp others'); eq(L.MODE.MANA, 41, 'mode mana')

-- fonts: crit and condition get theirs, the rest keep the stock font; a font the client lacks is not used
local all = function() return true end
eq(L.fontFor(1, all), 'chaos-display-16px', 'crit font')
eq(L.fontFor(2, all), 'chaos-outline-11px', 'condition font')
eq(L.fontFor(0, all), nil, 'normal keeps the stock font')
eq(L.fontFor(3, all), nil, 'mana drain keeps the stock font')
eq(L.fontFor(9, all), nil, 'a script type keeps the stock font')
eq(L.fontFor(nil, all), nil, 'no type, stock font')
eq(L.fontFor('1', all), 'chaos-display-16px', 'a type as text')
eq(L.fontFor(1, function() return false end), nil, 'a missing font is not set')
eq(L.fontFor(1, nil), 'chaos-display-16px', 'no check function: the name')
eq(L.FONTS[1] ~= L.FONTS[2], true, 'crit and condition differ, so a tick never merges into a crit')

-- drift: inside the level's bounds, always up, both sideways directions, whole pixels
local rd = L.newRng(21)
for level = 1, L.LEVELS do
  local s = L.STRENGTH[level]
  local minx, maxx, minr, maxr = 99, -99, 999, 0
  for i = 1, 3000 do
    local sx, sy = L.rollDrift(level, rd)
    minx, maxx = math.min(minx, sx), math.max(maxx, sx)
    minr, maxr = math.min(minr, -sy), math.max(maxr, -sy)
    eq(sx == math.floor(sx) and sy == math.floor(sy), true, 'drift in whole pixels')
  end
  eq(minx >= -s.driftX and maxx <= s.driftX, true, 'level ' .. level .. ' drift x bounds')
  eq(minx < 0 and maxx > 0, true, 'level ' .. level .. ' drifts both ways')
  eq(minr == s.riseMin and maxr == s.riseMax, true, 'level ' .. level .. ' rise covers its range, always up')
end
eq(L.STRENGTH[1].driftX < L.STRENGTH[3].driftX, true, 'drift grows with the level')
eq(select('#', L.rollDrift(99, L.newRng(1))), 2, 'an unknown level uses the default drift')

-- pickImpact: off -> nil; one hit shares shift, speed and drift; experience rises straight; crits are slower
eq(L.pickImpact({}, { enabled = false, level = 2 }, p1, 0, L.newRng(1), 0, L.MODE.DAMAGE_DEALT), nil, 'impact off')
eq(L.pickImpact({}, nil, p1, 0, L.newRng(1), 0, 21), nil, 'impact without settings')
local gi = {}
local ri = L.newRng(31)
local a = { L.pickImpact(gi, on, p1, 2000, ri, 0, L.MODE.DAMAGE_DEALT) }
local b = { L.pickImpact(gi, on, p1, 2000 + L.GROUP_MS, ri, 0, L.MODE.DAMAGE_DEALT) }
eq(#a, 5, 'five answers')
eq(a[1] == b[1] and a[2] == b[2] and a[3] == b[3] and a[4] == b[4] and a[5] == b[5], true, 'one hit, one roll and drift')
eq(a[5] < 0, true, 'the drift goes up')
local drifted = 0
for i = 1, 30 do
  local c = { L.pickImpact(gi, on, p1, 10000 + i * 500, ri, 0, L.MODE.DAMAGE_OTHERS) }
  if c[4] ~= a[4] or c[5] ~= a[5] then drifted = drifted + 1 end
end
eq(drifted > 15, true, 'later hits drift anew')
local e = { L.pickImpact({}, on, p1, 0, L.newRng(4), 0, L.MODE.EXP) }
eq(e[4], 0, 'experience rises straight')
eq(({ L.pickImpact({}, on, p1, 0, L.newRng(4), 0, L.MODE.EXP_OTHERS) })[4], 0, 'experience of others rises straight')
local n = { L.pickImpact({}, on, p1, 0, L.newRng(4), 0, L.MODE.DAMAGE_DEALT) }
local c = { L.pickImpact({}, on, p1, 0, L.newRng(4), 1, L.MODE.DAMAGE_DEALT) }
eq(math.abs(c[3] - n[3] * L.CRIT_SPEED) < 1e-9, true, 'a crit is slower by CRIT_SPEED')
eq(c[1] == n[1], true, 'a crit keeps the same shift')
eq(math.abs(c[4]) > math.abs(n[4]) and (c[4] > 0) == (n[4] > 0), true, 'a crit pulls further to the same side (O877)')
eq(c[5] < n[5], true, 'a crit rises higher (O877)')
eq(n[3] * L.CRIT_SPEED >= 0.5 and (1 + L.STRENGTH[3].speed) <= 2, true, 'speeds stay inside the engine clamp')
local m = { L.pickImpact({}, on, nil, 0, L.newRng(4), 0, 21) }
eq(#m, 5, 'a missing position still rolls')
-- pick (slice A) and pickImpact agree on the shift of the same roll
local g1, g2 = {}, {}
local pa = { L.pick(g1, on, p1, 0, L.newRng(8)) }
local pb = { L.pickImpact(g2, on, p1, 0, L.newRng(8), 0, 21) }
eq(pa[1] == pb[1] and pa[2] == pb[2] and pa[3] == pb[3], true, 'pickImpact shifts like pick')

-- the follow option: on unless explicitly off
eq(L.attachedWanted(true), true, 'attached on'); eq(L.attachedWanted(nil), true, 'attached by default')
eq(L.attachedWanted(false), false, 'attached off'); eq(L.attachedWanted(0), true, 'attached: only false turns it off')

-- O877: up and a little to the side, the side alternating hit by hit, the crit further
local st = {}
eq(L.nextSide(st), 1, 'first hit pulls right'); eq(L.nextSide(st), -1, 'second left'); eq(L.nextSide(st), 1, 'third right')
for level = 1, L.LEVELS do
  local s = L.STRENGTH[level]
  eq(s.driftMin > 0 and s.driftMin < s.driftX, true, 'driftMin inside the drift, level ' .. level)
  local rs = L.newRng(level * 13)
  for i = 1, 300 do
    local side = (i % 2 == 0) and -1 or 1
    local sx, sy = L.rollDrift(level, rs, side)
    if (sx > 0) ~= (side > 0) or math.abs(sx) < s.driftMin or math.abs(sx) > s.driftX then
      eq(sx, 'within ' .. s.driftMin .. '..' .. s.driftX .. ' on side ' .. side, 'side drift level ' .. level)
    end
    if -sy < s.riseMin or -sy > s.riseMax then eq(sy, 'rise in range', 'rise level ' .. level) end
  end
end
eq(L.CRIT_DRIFT > 1 and L.CRIT_DRIFT <= 2, true, 'the crit drifts a bit more, not wildly')
eq(L.CRIT_RISE >= 1 and L.CRIT_RISE <= 1.5, true, 'the crit rises a bit higher')
-- stacked hits on one square fan out: consecutive hits pull to opposite sides, the two texts of one hit share it
local gf, rf = {}, L.newRng(5)
local prev
for i = 1, 20 do
  local h1 = { L.pickImpact(gf, on, p1, i * 200, rf, 0, L.MODE.DAMAGE_DEALT) }
  local h2 = { L.pickImpact(gf, on, p1, i * 200 + 10, rf, 0, L.MODE.DAMAGE_DEALT) }
  eq(h1[4], h2[4], 'one hit, one side ' .. i)
  if prev then eq((h1[4] > 0) ~= (prev > 0), true, 'the next hit pulls to the other side ' .. i) end
  eq(math.abs(h1[4]) >= L.STRENGTH[on.level].driftMin, true, 'every hit pulls to the side ' .. i)
  prev = h1[4]
end
-- owner 2026-12-08 ("os números ainda estão indo pra direita"): the turn is kept per square. One turn for the whole
-- client gave two monsters hit in turn (or an area hit on an even number of them) the same side on every hit.
local gi2, ri2 = {}, L.newRng(21)
local pA, pB = { x = 100, y = 100, z = 7 }, { x = 101, y = 100, z = 7 }
local lastA, lastB
for i = 1, 12 do
  local a = { L.pickImpact(gi2, on, pA, i * 400, ri2, 0, L.MODE.DAMAGE_DEALT) }
  local b = { L.pickImpact(gi2, on, pB, i * 400 + 200, ri2, 0, L.MODE.DAMAGE_DEALT) }
  if lastA then eq((a[4] > 0) ~= (lastA > 0), true, 'two monsters hit in turn: A alternates ' .. i) end
  if lastB then eq((b[4] > 0) ~= (lastB > 0), true, 'two monsters hit in turn: B alternates ' .. i) end
  lastA, lastB = a[4], b[4]
end
-- an area hit on 2, 4 and 6 monsters, ten casts: every monster gets as many left as right pulls
for _, count in ipairs({ 2, 4, 6 }) do
  local ga, ra = {}, L.newRng(count)
  local left, right = {}, {}
  for cast = 1, 10 do
    for m = 1, count do
      local d = { L.pickImpact(ga, on, { x = 200 + m, y = 50, z = 7 }, cast * 700 + m * (L.GROUP_MS + 5), ra, 0, L.MODE.DAMAGE_DEALT) }
      if d[4] < 0 then left[m] = (left[m] or 0) + 1 else right[m] = (right[m] or 0) + 1 end
    end
  end
  for m = 1, count do
    eq((left[m] or 0) == 5 and (right[m] or 0) == 5, true, 'area hit on ' .. count .. ': monster ' .. m .. ' pulls both ways')
  end
end
-- many hits on a handful of squares in a random order: on every square the left share is inside 40-60%
do
  local gm, rm, pickr = {}, L.newRng(77), L.newRng(78)
  local left, total = {}, {}
  for i = 1, 600 do
    local m = 1 + math.floor(pickr.next() * 5)
    local d = { L.pickImpact(gm, on, { x = 300 + m, y = 60, z = 7 }, i * 150, rm, 0, L.MODE.DAMAGE_OTHERS) }
    total[m] = (total[m] or 0) + 1
    if d[4] < 0 then left[m] = (left[m] or 0) + 1 end
  end
  for m = 1, 5 do
    local share = (left[m] or 0) / total[m]
    eq(share >= 0.4 and share <= 0.6, true, string.format('square %d: left share %.2f of %d hits', m, share, total[m]))
  end
end
-- the turn of a square that went quiet is forgotten, and the table stays small on a long hunt
do
  local s0 = {}
  eq(L.nextSide(s0, '1,1,7', 0), 1, 'a new square starts right')
  eq(L.nextSide(s0, '1,1,7', 100), -1, 'its next hit left')
  eq(L.nextSide(s0, '1,1,7', 100 + L.SIDE_KEEP_MS + 1), 1, 'quiet for a while: it starts right again')
  for i = 1, 500 do L.nextSide(s0, tostring(i) .. ',0,7', i * 10) end
  local n = 0
  for _ in pairs(s0.sides) do n = n + 1 end
  eq(n <= L.SIDE_MAX and n == s0.sideCount, true, 'squares kept: ' .. n)
  eq(L.squareKey({ x = 1, y = 2, z = 3 }), '1,2,3', 'square key'); eq(L.squareKey(nil), nil, 'no square')
end
-- base patch 0241 stands each number of a square's row on the side of its pull (chaostextrow.h pickSide)
local p241 = io.open(dir .. '../../../base-patches/0241-damage-numbers-both-sides.patch', 'r')
eq(p241 ~= nil, true, 'patch 0241 is there')
if p241 then
  local text = p241:read('*a')
  p241:close()
  eq(text:find('chaos::textrow::pickSide(animatedText->hasCustomSpeed()', 1, true) ~= nil, true, 'patch 0241: the side is the drift')
  eq(text:find('rightEdge = rightHalf;', 1, true) ~= nil, true, 'patch 0241 takes out the right-only row')
end
-- the crit stays inside the engine's reach: driftX * CRIT_DRIFT is a handful of pixels
eq(L.STRENGTH[L.LEVELS].driftX * L.CRIT_DRIFT <= 48, true, 'the widest crit pull stays near its creature')

-- O877 pixel number fonts
local all = function() return true end
local none = function() return false end
local NF = L.NUMBER_FONTS
eq(L.pixelStyle(0, L.MODE.DAMAGE_DEALT, 180), NF.damage, 'a plain hit: damage font')
eq(select(2, L.pixelStyle(0, L.MODE.DAMAGE_DEALT, 180)), false, 'the damage font keeps the element colour')
eq(L.pixelStyle(0, L.MODE.DAMAGE_RECEIVED, 198), NF.damage, 'a fire hit: damage font in its colour')
eq(L.pixelStyle(1, L.MODE.DAMAGE_OTHERS, 180), NF.critical, 'a crit: critical font')
eq(select(2, L.pixelStyle(1, L.MODE.DAMAGE_DEALT, 180)), true, 'the crit font turns the text white')
eq(L.pixelStyle(0, L.MODE.HEAL, 35), NF.heal, 'a heal: heal font')
eq(L.pixelStyle(1, L.MODE.HEAL, 35), NF.heal, 'a critical heal stays a heal')
eq(L.pixelStyle(0, L.MODE.HEAL_OTHERS, 35), NF.heal, 'the others heal: heal font')
eq(L.pixelStyle(0, L.MODE.MANA, 5), NF.mana, 'mana: mana font')
eq(L.pixelStyle(4, L.MODE.HEAL, 5), NF.heal, 'a heal mode wins over the mana type')
eq(L.pixelStyle(3, L.MODE.DAMAGE_RECEIVED, 5), NF.mana, 'a mana drain: mana font')
eq(L.pixelStyle(2, L.MODE.DAMAGE_DEALT, 30), NF.poison, 'a green tick: poison font')
eq(L.pixelStyle(2, L.MODE.DAMAGE_DEALT, { r = 0, g = 255, b = 0, a = 255 }), NF.poison, 'a Color table')
eq(L.pixelStyle(2, L.MODE.DAMAGE_DEALT, 198), NF.burn, 'an orange tick: burn font')
eq(L.pixelStyle(2, L.MODE.DAMAGE_DEALT, 35), NF.damage, 'another tick: damage font in its colour')
eq(select(2, L.pixelStyle(2, L.MODE.DAMAGE_DEALT, 35)), false, 'another tick keeps its colour')
eq(L.pixelStyle(0, L.MODE.EXP, 215), NF.damage, 'experience: damage font in its white')
eq(L.pixelStyle(0, 99, 215), nil, 'an unknown mode is left alone')
eq(L.tickElement(180), nil, 'red is no tick element')
eq(L.tickElement({ r = 255, g = 153, b = 0 }), 'burn', 'orange table')
local r_, g_, b_ = L.rgb(215)
eq(r_ == 255 and g_ == 255 and b_ == 255, true, 'palette byte 215 is white')
r_, g_, b_ = L.rgb(30)
eq(r_ == 0 and g_ == 255 and b_ == 0, true, 'palette byte 30 is the poison green')
local font, col = L.styleFor(1, L.MODE.DAMAGE_DEALT, 180, true, all)
eq(font, NF.critical, 'styleFor: crit font'); eq(col, L.WHITE, 'styleFor: white')
font, col = L.styleFor(0, L.MODE.DAMAGE_DEALT, 180, true, all)
eq(font, NF.damage, 'styleFor: damage font'); eq(col, nil, 'styleFor: colour kept')
font, col = L.styleFor(1, L.MODE.DAMAGE_DEALT, 180, false, all)
eq(font, 'chaos-display-16px', 'old fonts when the switch is off'); eq(col, nil, 'old fonts keep the colour')
font, col = L.styleFor(2, L.MODE.DAMAGE_DEALT, 30, true, function(n) return n ~= NF.poison end)
eq(font, 'chaos-outline-11px', 'a missing pixel font falls back to the old one'); eq(col, nil, 'and keeps the colour')
eq(L.styleFor(0, L.MODE.DAMAGE_DEALT, 180, true, none), nil, 'nothing loaded: stock font')
eq(L.pixelWanted(nil), true, 'new fonts by default'); eq(L.pixelWanted(false), false, 'turned off')
eq(L.pixelWanted('false'), false, 'off as read back from g_settings'); eq(L.pixelWanted(true), true, 'on')
local names = {}
for _, n in pairs(NF) do
  eq(n:match('^chaos%-number%-%a+%-%d+px$') ~= nil, true, 'font name ' .. n)
  names[n] = true
end
eq(NF.poison ~= NF.heal and NF.critical ~= NF.burn, true, 'poison, heal, crit and burn each their own font')
-- every font the module names is a file the generator made
local fdir = dir .. '../../data/fonts/numbers/'
for n in pairs(names) do
  local fh = io.open(fdir .. n .. '.otfont', 'r')
  eq(fh ~= nil, true, 'the font file of ' .. n)
  if fh then
    local text = fh:read('*a')
    fh:close()
    eq(text:match('name: ([%w%-]+)'), n, 'the .otfont name of ' .. n)
  end
end

-- O893 the number font option (Options > Interface, base patch 0235)
local FM = L.FONT_MODE
eq(#L.FONT_MODES, 4, 'four font modes'); eq(#L.FONT_MODE_NAMES, #L.FONT_MODES, 'a name per mode')
eq(L.fontMode(nil), FM.PIXEL, 'no option: pixel by type')
eq(L.fontMode(2), FM.SINGLE, 'index 2'); eq(L.fontMode('3'), FM.LARGE, 'index as text')
eq(L.fontMode(4), FM.CLASSIC, 'index 4'); eq(L.fontMode(9), FM.PIXEL, 'an index out of range')
eq(L.fontMode(2.5), FM.PIXEL, 'a broken index'); eq(L.fontMode(0 / 0), FM.PIXEL, 'nan')
eq(L.fontMode('classic'), FM.CLASSIC, 'a mode name')
eq(L.fontMode(nil, false), FM.CLASSIC, 'no option and the O877 switch off: classic')
eq(L.fontMode(nil, 'false'), FM.CLASSIC, 'the switch off as g_settings reads it back')
eq(L.fontMode(nil, true), FM.PIXEL, 'no option and the switch on')
eq(L.fontMode(1, false), FM.PIXEL, 'the option wins over the old switch')
-- every mode against the O877 table and the classic one
for _, s in ipairs({ { 0, L.MODE.DAMAGE_DEALT, 180 }, { 1, L.MODE.DAMAGE_DEALT, 180 }, { 2, L.MODE.DAMAGE_DEALT, 30 },
  { 2, L.MODE.DAMAGE_DEALT, 198 }, { 0, L.MODE.HEAL, 30 }, { 4, L.MODE.MANA, 5 }, { 0, L.MODE.EXP, 215 } }) do
  local f1, c1 = L.styleForMode(FM.PIXEL, s[1], s[2], s[3], all)
  local f2, c2 = L.styleFor(s[1], s[2], s[3], true, all)
  eq(f1 == f2 and c1 == c2, true, 'pixel mode is the O877 table ' .. s[1] .. '/' .. s[2])
  f1, c1 = L.styleForMode(FM.CLASSIC, s[1], s[2], s[3], all)
  eq(f1, L.fontFor(s[1], all), 'classic font ' .. s[1] .. '/' .. s[2]); eq(c1, nil, 'classic keeps the colour')
  f1, c1 = L.styleForMode(FM.SINGLE, s[1], s[2], s[3], all)
  eq(f1, NF.damage, 'one font: the damage font ' .. s[1] .. '/' .. s[2]); eq(c1, nil, 'one font keeps the colour')
  f1 = L.styleForMode(FM.LARGE, s[1], s[2], s[3], all)
  eq(f1, NF.critical, 'large: the 16 px font ' .. s[1] .. '/' .. s[2])
end
eq(select(2, L.styleForMode(FM.LARGE, 1, L.MODE.DAMAGE_DEALT, 180, all)), L.WHITE, 'large: a crit in its own colours')
eq(select(2, L.styleForMode(FM.LARGE, 0, L.MODE.DAMAGE_DEALT, 180, all)), nil, 'large: a hit in its colour')
eq(select(2, L.styleForMode(FM.LARGE, 1, L.MODE.HEAL, 30, all)), nil, 'large: a critical heal keeps its colour')
eq(L.styleForMode(FM.SINGLE, 0, 99, 215, all), nil, 'one font: an unknown mode is left alone')
eq(L.styleForMode(FM.SINGLE, 1, L.MODE.DAMAGE_DEALT, 180, none), nil, 'one font missing, crit font missing: stock')
eq(L.styleForMode(FM.LARGE, 1, L.MODE.DAMAGE_DEALT, 180, function(n) return n ~= NF.critical end),
  'chaos-display-16px', 'the large font missing: the classic table')
-- preview rows
eq(L.hex(180), '#ff0000', 'palette red'); eq(L.hex(215), '#ffffff', 'palette white')
for m = 1, #L.FONT_MODES do
  local rows = L.previewRows(m, all)
  eq(#rows, #L.PREVIEW, 'a preview row per sample, mode ' .. m)
  for i, r in ipairs(rows) do
    eq(r.text:match('^%d+$') ~= nil, true, 'the sample is digits only ' .. m .. '/' .. i)
    eq(type(r.font), 'string', 'a font for every sample ' .. m .. '/' .. i)
    eq(r.colour:match('^#%x%x%x%x%x%x$') ~= nil, true, 'a colour for every sample ' .. m .. '/' .. i)
  end
end
-- O1204: the four choices look different from each other, every sample says what it is, every choice has its line
eq(#L.FONT_MODE_HINTS, #L.FONT_MODES, 'a line per mode')
local looks = {}
for m = 1, #L.FONT_MODES do
  local parts = {}
  for i, r in ipairs(L.previewRows(m, all)) do
    eq(type(r.label) == 'string' and r.label ~= '', true, 'the sample has a label ' .. m .. '/' .. i)
    parts[#parts + 1] = r.font .. r.colour
  end
  local look = table.concat(parts, ' ')
  eq(looks[look], nil, 'mode ' .. m .. ' looks like no other')
  looks[look] = m
end
local pr = L.previewRows(FM.PIXEL, all)
eq(pr[1].font, NF.damage, 'preview: the hit in the damage font'); eq(pr[1].colour, '#ff0000', 'in red')
eq(pr[2].font, NF.critical, 'preview: the crit'); eq(pr[2].colour, '#ffffff', 'white')
eq(pr[3].font, NF.heal, 'preview: the heal'); eq(pr[5].font, NF.poison, 'preview: poison'); eq(pr[6].font, NF.burn, 'burn')
pr = L.previewRows(FM.CLASSIC, all)
eq(pr[1].font, L.STOCK_FONT, 'classic preview: the stock font'); eq(pr[2].font, 'chaos-display-16px', 'classic crit')
eq(pr[5].font, 'chaos-outline-11px', 'classic tick'); eq(pr[5].colour, '#00ff00', 'in its green')
eq(L.previewRows(FM.CLASSIC, none)[1].font, nil, 'nothing loaded: the label keeps its own font')
-- the option of base patch 0235
local pf = io.open(dir .. '../../../base-patches/0235-number-font-option.patch', 'r')
eq(pf ~= nil, true, 'patch 0235 is there')
if pf then
  local text = pf:read('*a')
  pf:close()
  eq(text:find('+\t' .. L.FONT_OPTION .. ' = {', 1, true) ~= nil, true, 'patch 0235: dataset entry')
  eq(text:find('+\t\tvalue = ' .. L.FONT_MODE_DEFAULT .. ',', 1, true) ~= nil, true, 'patch 0235: the default mode')
  eq(text:find('id: ' .. L.FONT_OPTION, 1, true) ~= nil, true, 'patch 0235: the combo box')
  eq(text:find('modules.game_damagescatter', 1, true) ~= nil, true, 'patch 0235: calls this module')
  for _, name in ipairs(L.FONT_MODE_NAMES) do
    eq(text:find("tr('" .. name .. "')", 1, true) ~= nil, true, 'patch 0235 offers ' .. name)
  end
end

print(string.format('scatterlogic_test: %d checks, %d failed', checks, fails))
os.exit(fails == 0 and 0 or 1)
