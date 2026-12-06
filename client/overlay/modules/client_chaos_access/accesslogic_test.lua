-- Self test of accesslogic.lua (no client needed). Run from the repository root (CI runs it with luajit and lua5.3):
--   luajit client/overlay/modules/client_chaos_access/accesslogic_test.lua
local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(here .. 'accesslogic.lua')
local L = AccessLogic

local failures, checks = 0, 0
local function ok(cond, what)
  checks = checks + 1
  if not cond then
    failures = failures + 1
    print('FAIL ' .. what)
  end
end
local function eq(got, want, what)
  ok(got == want, string.format('%s: got %s, want %s', what, tostring(got), tostring(want)))
end

-- every palette names every key with a colour
for _, mode in ipairs(L.MODES) do
  for _, k in ipairs(L.RARITY_ALL) do ok(L.parseHex(L.RARITY[mode][k]) ~= nil, 'rarity ' .. mode .. ' ' .. k) end
  for _, k in ipairs(L.ELEMENT_KEYS) do ok(L.parseHex(L.ELEMENT[mode][k]) ~= nil, 'element ' .. mode .. ' ' .. k) end
end

-- the simulation: identity for normal vision, grey stays grey for every mode
local g = L.simulate('#808080', 'none')
ok(math.abs(g[1] - 128) < 0.6 and math.abs(g[3] - 128) < 0.6, 'normal vision keeps the colour')
for _, mode in ipairs({ 'deuteranopia', 'protanopia', 'tritanopia' }) do
  local s = L.simulate('#808080', mode)
  ok(math.abs(s[1] - s[2]) < 3 and math.abs(s[2] - s[3]) < 3, 'grey stays grey under ' .. mode)
  -- red and green fall together for the red-green modes
end
local function dist(a, b, mode)
  local x, y = L.simulate(a, mode), L.simulate(b, mode)
  return math.sqrt((x[1] - y[1]) ^ 2 + (x[2] - y[2]) ^ 2 + (x[3] - y[3]) ^ 2)
end
ok(dist('#ff0000', '#00c000', 'deuteranopia') < dist('#ff0000', '#00c000', 'none') / 2, 'red and green come close for deuteranopia')

-- each palette keeps its colours apart for its own colour vision, where the default palette fails
for _, mode in ipairs({ 'deuteranopia', 'protanopia', 'tritanopia' }) do
  local d, a, b = L.minDistance(L.RARITY[mode], L.RARITY_ALL, mode)
  ok(d >= L.RARITY_MIN, string.format('rarity %s: %s and %s %.1f apart, need %d', mode, a, b, d, L.RARITY_MIN))
  local e, c, f = L.minDistance(L.ELEMENT[mode], L.ELEMENT_KEYS, mode)
  ok(e >= L.ELEMENT_MIN, string.format('elements %s: %s and %s %.1f apart, need %d', mode, c, f, e, L.ELEMENT_MIN))
  -- the palette must beat the default for this vision
  local d0 = L.minDistance(L.RARITY.none, L.RARITY_ALL, mode)
  local e0 = L.minDistance(L.ELEMENT.none, L.ELEMENT_KEYS, mode)
  ok(d > d0, 'rarity ' .. mode .. ' beats the default')
  ok(e > e0, 'elements ' .. mode .. ' beats the default')
end
ok(L.minDistance(L.RARITY.none, L.RARITY_ALL, 'deuteranopia') < L.RARITY_MIN, 'the default rarity colours fail deuteranopia (Magic and Rare)')
ok(L.minDistance(L.ELEMENT.none, L.ELEMENT_KEYS, 'tritanopia') < L.ELEMENT_MIN, 'the default element colours fail tritanopia')

-- every colour is readable on the dark window background (mean of the channels at least 50)
for _, mode in ipairs(L.MODES) do
  for _, pal in ipairs({ L.RARITY[mode], L.ELEMENT[mode] }) do
    for k, hex in pairs(pal) do
      local c = L.parseHex(hex)
      ok((c[1] + c[2] + c[3]) / 3 >= 50, 'readable ' .. mode .. ' ' .. k)
    end
  end
end

-- lookups
eq(L.rarityKey(4), 'rare', 'rarity 4')
eq(L.rarityKey(7), 'legendary', 'old legendary id')
eq(L.rarityKey(12), 'divine', 'old divine id')
eq(L.rarityKey(0), nil, 'no rarity')
eq(L.rarityColor('none', 3, '#4a90ff'), '#4a90ff', 'normal colours keep the module colour')
eq(L.rarityColor('deuteranopia', 4, '#a35cf0'), '#a05000', 'Rare for deuteranopia')
eq(L.rarityColor('tritanopia', 10, 'x'), '#ffffff', 'Divine for tritanopia')
eq(L.rarityColor('deuteranopia', 99, 'x'), 'x', 'unknown rarity keeps the default')
eq(L.rarityColor('bogus', 4, 'x'), 'x', 'unknown mode is normal colours')
eq(L.elementColor('protanopia', 'Fire', 'x'), '#ef5717', 'element names in any case')
eq(L.elementColor('tritanopia', 'heal', 'x'), '#67e06b', 'alias heal')
eq(L.elementColor('tritanopia', 'other', 'x'), 'x', 'unknown element keeps the default')
eq(L.elementColor('none', 'fire', 'x'), 'x', 'normal colours keep the module colour')

-- text size
eq(L.fontFor(-1), 'chaos-body-12px', 'small font')
eq(L.fontFor(0), false, 'stock fonts')
eq(L.fontFor(1), 'chaos-body-13px', 'large font')
eq(L.fontFor(7), 'chaos-body-13px', 'step clamped')
eq(L.validStep('x'), 0, 'bad step')
eq(L.nextStep(-1), 0, 'small -> normal')
eq(L.nextStep(0), 1, 'normal -> large')
eq(L.nextStep(1), -1, 'large -> small')

-- reduced flash
eq(L.flashMs(80, false), 80, 'flash kept')
eq(L.flashMs(80, true), 40, 'flash halved')
eq(L.shakeAmp(4, false), 4, 'shake kept')
eq(L.shakeAmp(4, true), 0, 'no shake')
eq(L.beamCap(8, true), 0, 'beams stand still')
eq(L.beamCap(8, false), 8, 'beams animate')
eq(#L.burstFlashes({ 1, 2 }, true), 0, 'no burst flash')
eq(#L.burstFlashes({ 1, 2 }, false), 2, 'burst flashes kept')
eq(L.dissolveOn(true, true), false, 'no dissolve')
eq(L.dissolveOn(true, false), true, 'dissolve kept')
eq(L.dissolveOn(false, false), false, 'dissolve off stays off')

-- settings
local s = L.clean({ colourMode = 'protanopia', fontStep = 5, reducedFlash = 'yes' })
eq(s.colourMode, 'protanopia', 'mode kept')
eq(s.fontStep, 1, 'step clamped')
eq(s.reducedFlash, false, 'only true turns it on')
eq(L.clean(nil).colourMode, 'none', 'defaults')

if failures > 0 then
  print(string.format('accesslogic_test: %d of %d checks FAILED', failures, checks))
  os.exit(1)
end
print(string.format('accesslogic_test: %d checks ok', checks))
