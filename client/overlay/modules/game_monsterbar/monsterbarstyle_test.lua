-- luajit monsterbarstyle_test.lua && lua5.3 monsterbarstyle_test.lua
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'monsterbarstyle.lua')
local S = MonsterBarStyle
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- tier and role -> style
eq(S.key('normal'), 'normal', 'normal')
eq(S.key('magic'), 'magic', 'magic')
eq(S.key('rare'), 'rare', 'rare')
eq(S.key('legendary'), 'legendary', 'legendary')
eq(S.key('boss'), 'boss', 'boss')
eq(S.key('legendary', 'guardian'), 'guardian', 'a rift guardian (legendary tier) gets the guardian look')
eq(S.key('boss', 'omen'), 'omen', 'an omen guardian')
eq(S.key(nil, 'omen'), 'omen', 'an omen guardian without a tier')
eq(S.key('legendary', 'miniboss'), 'miniboss', 'a mini boss (legendary tier) gets its own look')
eq(S.key('nemesis'), 'nemesis', 'a nemesis')
eq(S.title('miniboss', 'Legendary', 'Rot King'), 'Mini Boss Rot King', 'mini boss tag')
eq(S.title('nemesis', 'Nemesis', 'Rot King'), 'Nemesis Rot King', 'nemesis tag')
eq(S.key('rare', 'nonsense'), 'rare', 'an unknown role keeps the tier')
eq(S.key('mythic'), 'normal', 'an unknown tier looks normal')
eq(S.key(nil, nil), 'normal', 'nothing known yet')
eq(S.colors('boss').name, S.STYLES.boss.name, 'boss colours')
eq(S.colors('bogus').line, S.STYLES.normal.line, 'unknown style: normal colours')
for key, st in pairs(S.STYLES) do
  eq(type(st.line), 'string', key .. ' has a tier line')
end

-- every chip has its image in the overlay (run from the repo root or from the module folder)
local function exists(p)
  local f = io.open(p, 'rb')
  if f then f:close() return true end
  return false
end
local root
for _, r in ipairs({ dir .. '../../data', 'client/overlay/data' }) do
  if exists(r .. '/images/chaos/monsterbar/mods/unknown.png') then root = r end
end
if root then
  for key in pairs(S.MODS) do
    eq(exists(root .. S.mod(key) .. '.png'), true, 'chip ' .. key)
  end
  eq(exists(root .. S.IMAGES .. 'mods/unknown.png'), true, 'chip unknown')
end

-- O1220: every look but the normal one has a frame of its own, with its art
local plaques = {}
for key in pairs(S.STYLES) do
  for _, mobile in ipairs({ false, true }) do
    local f = S.frame(key, mobile)
    if key == 'normal' then
      eq(f.plaque:find('/kit/', 1, true) ~= nil, true, 'normal: the kit plaque')
      eq(f.width, mobile and 440 or 360, 'normal: the width of before')
    else
      eq(plaques[f.plaque], nil, key .. ': a plaque of its own')
      plaques[f.plaque] = true
      if root then
        eq(exists(root .. f.plaque .. '.png'), true, key .. ' plaque ' .. tostring(mobile))
        if f.crest then eq(exists(root .. f.crest .. '.png'), true, key .. ' crest') end
      end
    end
    eq(f.marks <= S.MAX_MARKS, true, key .. ': as many notches as the window has')
  end
end
for _, key in ipairs({ 'boss', 'omen' }) do
  local f = S.frame(key, false)
  eq(f.width > S.frame('miniboss', false).width and S.frame('miniboss', false).width > S.frame('legendary', false).width,
    true, key .. ' is wider than a mini boss, a mini boss than a legendary')
  eq(f.crest ~= nil, true, key .. ' has a crest')
end
eq(S.frame('miniboss').crest, nil, 'a mini boss has no crest')
eq(S.frame('bogus').plaque, S.frame('normal').plaque, 'unknown look: the kit plaque')
do
  local f = S.frame('boss', false)
  eq(S.fitWidth(f, false, 1000), 480, 'room enough')
  eq(S.fitWidth(f, false, 500), 424, 'a narrow view takes the extra width first')
  eq(S.fitWidth(f, false, 425), 349, 'between the plate and the minimap of a 960 px window')
  eq(S.fitWidth(f, false, 300), 320, 'never under the least width')
  eq(S.fitWidth(S.frame('normal'), false, 300), 360, 'the normal bar keeps its width')
  eq(S.fitWidth(f, false, nil), 480, 'no view yet')
  eq(S.markX(1, 3, 400), 100, 'first quarter')
  eq(S.markX(3, 3, 400), 300, 'last quarter')
  eq(S.markX(3, 2, 400), nil, 'no third notch on a mini boss')
end

-- text
eq(S.title('legendary', 'Legendary', 'Dragon'), 'Legendary Dragon', 'server label')
eq(S.title('magic', nil, 'Dragon'), 'Magic Dragon', 'style label')
eq(S.title('boss', nil, 'Ferocious Thing'), 'Ferocious Thing', 'a boss has no tag')
eq(S.title('guardian', 'Legendary', 'Rot King'), 'Rift Guardian Rot King', 'the role tag wins over the tier label')
eq(S.title('omen', nil, 'Morvane'), 'Omen Guardian Morvane', 'omen tag')
eq(S.title('guardian', nil, 'Rot King'), 'Rift Guardian Rot King', 'guardian tag')
eq(S.title('normal', '', 'Rat'), 'Rat', 'normal')
eq(S.levelText(245), 'Lv 245', 'level')
eq(S.levelText(245.7), 'Lv 245', 'level floored')
eq(S.levelText(0), nil, 'no level')
eq(S.levelText(nil), nil, 'no level sent')
eq(S.percentText(73), '73%', 'percent')
eq(S.percentText(140), '100%', 'percent capped')
eq(S.percentText(-3), '0%', 'percent floored')
eq(S.fillWidth(50, 344), 172, 'half')
eq(S.fillWidth(100, 344), 344, 'full')
eq(S.fillWidth(0, 344), 0, 'empty')
eq(S.fillWidth(0.1, 344), 1, 'a sliver stays')

-- the name plate: tag dropped, then the name cut, never wider than the plate (8 px per character here)
local w8 = function(text) return #text * 8 end
eq(S.fitTitle('omen', nil, 'Morvane', w8, 272), 'Omen Guardian Morvane', 'a title that fits')
eq(S.fitTitle('omen', nil, 'Sangrith the Bloodmoon Herald', w8, 272), 'Sangrith the Bloodmoon Herald',
  'the longest boss title drops its tag')
eq(S.fitTitle('boss', nil, 'Kaelgor the Infernal Warlord', w8, 272), 'Kaelgor the Infernal Warlord', 'a boss name')
local cut = S.fitTitle('boss', nil, 'Kaelgor the Infernal Warlord', w8, 120)
eq(cut, 'Kaelgor the...', 'a name too long is cut at a word end with dots')
eq(w8(cut) <= 120, true, 'the cut fits')
eq(S.fitTitle('boss', nil, 'Kaelgor', w8, 8), '...', 'no room at all')
eq(S.fitTitle('normal', nil, nil, w8, 100), '', 'no name')
-- the level after the name survives a cut (the level label is hidden: the name's end is the only level shown)
eq(S.fitTitle('normal', nil, 'Ashen Revenant [240]', w8, 400), 'Ashen Revenant [240]', 'a name and level that fit')
local lv = S.fitTitle('boss', nil, 'Kaelgor the Infernal Warlord [1450]', w8, 160)
eq(lv, 'Kaelgor th... [1450]', 'a long name is cut before its level')
eq(w8(lv) <= 160, true, 'the cut with its level fits')
eq(S.fitTitle('normal', nil, 'Rat [2]', w8, 40), 'Ra...', 'no room for the level: the plain cut')
-- every cut fits, for any width
local okFit = true
for maxW = 24, 300, 7 do
  if w8(S.fitTitle('guardian', 'Legendary', 'Thalcyra the Stormbound Seer', w8, maxW)) > maxW then okFit = false end
end
eq(okFit, true, 'every width: the text fits')

-- colours: the in-world names sit on dark ground and on the boss's own red body
eq(string.format('%.2f', S.contrast('#ffffff', '#000000')), '21.00', 'contrast white on black')
eq(string.format('%.2f', S.contrast('#000000', '#000000')), '1.00', 'contrast equal colours')
for key, st in pairs(S.STYLES) do
  for _, field in ipairs({ 'name', 'world' }) do
    if st[field] then
      eq(S.contrast(st[field], S.GROUND) >= S.MIN_CONTRAST, true, key .. ' ' .. field .. ' readable on dark ground')
    end
  end
end
eq(S.contrast(S.STYLES.boss.world, '#7a1810') >= 3, true, 'boss name readable on a red boss body')
eq(S.contrast('#e03a1e', '#7a1810') < 3, true, 'the old boss red was not')
eq(S.STYLES.boss.world ~= S.STYLES.legendary.world, true, 'boss and legendary differ')
eq(S.STYLES.guardian.world, S.STYLES.boss.world, 'a rift guardian is named like a boss')
eq(S.STYLES.normal.world, nil, 'normal monsters keep the engine colour')

-- modifiers
local img, tip = S.mod('Blazing')
eq(img, '/images/chaos/monsterbar/mods/blazing', 'chip image')
eq(tip:find('^Blazing') ~= nil, true, 'chip tooltip')
img, tip = S.mod('Cursed Thing')
eq(img, '/images/chaos/monsterbar/mods/unknown', 'unknown modifier')
eq(tip, 'Cursed Thing', 'unknown modifier: its name')

-- O462: the server's modifiers (monster_tiers.lua ChaosMods keys) all have a chip tooltip, and every tooltip has a pt-BR text
-- (monsterbar.lua gives the tooltip to tr(): a run-time key of pt_br.lua)
for _, key in ipairs({ 'emberforged', 'frostforged', 'stormforged', 'plated', 'resistant', 'ruthless', 'bulwark', 'juggernaut' }) do
  eq(type(S.MODS[key]), 'string', 'chip tooltip of the modifier ' .. key)
end
do
  local ok = pcall(dofile, dir .. '../client_chaos_locale/pt_br.lua')
  local pt = ok and ChaosLocaleStrings and ChaosLocaleStrings['pt-BR']
  if pt then
    for key, tip in pairs(S.MODS) do
      eq(type(pt[tip]) == 'string' and pt[tip] ~= '', true, 'pt-BR text of the chip tooltip ' .. key)
    end
  end
end

-- damage trail
local t = S.trailHit(nil, 100, 100)
eq(t.value, 100, 'trail starts at the health')
t = S.trailHit(t, 100, 70)
eq(t.value, 100, 'hit: the lost part stays lit')
eq(t.hold, S.TRAIL_HOLD, 'hit: held')
local moving
t, moving = S.trailStep(t, 70, 200)
eq(t.value, 100, 'held: no shrink yet')
eq(moving, true, 'held: still moving')
t = S.trailStep(t, 70, 200) -- the rest of the hold
eq(t.hold, 0, 'hold over')
t = S.trailHit(t, 70, 60) -- a second hit while lit keeps the top and holds again
eq(t.value, 100, 'second hit: top kept')
eq(t.hold, S.TRAIL_HOLD, 'second hit: held again')
local steps = 0
repeat
  t, moving = S.trailStep(t, 60, 30)
  steps = steps + 1
until not moving or steps > 1000
eq(t.value, 60, 'trail reaches the health')
eq(steps * 30 < 2000, true, 'within two seconds')
-- a shrink never overshoots
t = { value = 61, hold = 0 }
t = S.trailStep(t, 60, 1000)
eq(t.value, 60, 'no overshoot')
-- healed above the trail: nothing lit
t = S.trailHit({ value = 50, hold = 100 }, 40, 80)
eq(t.value, 80, 'healed: trail follows')
eq(t.hold, 0, 'healed: no hold')
t, moving = S.trailStep(t, 80, 30)
eq(moving, false, 'healed: still')
-- monotone: each step shrinks or holds
t = S.trailHit(nil, 100, 100); t = S.trailHit(t, 100, 10)
local last, ok = t.value, true
for _ = 1, 100 do
  t = S.trailStep(t, 10, 16)
  if t.value > last or t.value < 10 then ok = false end
  last = t.value
end
eq(ok, true, 'monotone shrink, never below the health')

print(string.format('monsterbar style: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
