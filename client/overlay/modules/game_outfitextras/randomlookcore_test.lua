-- luajit randomlookcore_test.lua && lua5.3 randomlookcore_test.lua   (any directory; run from the repo root in CI)
-- Random look (O897): rolls stay inside what is owned, addons only when owned, none only where it is allowed, a seed
-- gives the same look, the pair gate holds, an empty character does not crash.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'outfitextrascore.lua')
dofile(dir .. 'customisecore.lua')
dofile(dir .. 'randomlookcore.lua')
local C, E, R = CustomiseCore, OutfitExtrasCore, RandomLookCore
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(v, what) eq(v and true or false, true, what) end

local cosmetics = { line = 'ember', rows = {
  { id = 11, kind = 'outline', name = 'Gold Outline', owned = true, selected = true, art = 'gold' },
  { id = 12, kind = 'outline', name = 'Void Outline', owned = true, art = 'void' },
  { id = 13, kind = 'outline', name = 'Storm Outline', owned = false },
  { id = 21, kind = 'footprint', name = 'Ember Prints', owned = true, art = 'ember' },
  { id = 22, kind = 'footprint', name = 'Pair 99 Prints', owned = true, art = 'p99', pair = 99 },
  { id = 31, kind = 'spellskin', name = 'Blue Flame', owned = true, line = 'ember' },
  { id = 32, kind = 'spellskin', name = 'Frost Skin', owned = true, line = 'frost' },
  { id = 51, kind = 'killfx', name = 'Soul Burst', owned = true },
  { id = 41, kind = 'chatcolor', name = 'Ash', owned = true },
  { id = 61, kind = 'lootbeam', name = 'Gold Label', owned = false },
} }
local lists = {
  outfit = { { 128, 'Citizen', 3 }, { 129, 'Hunter', 1 }, { 130, 'Mage', 3, locked = true }, { 3800, 'Future', 3 } },
  mount = { { 368, 'Widow Queen' }, { 370, 'Racing Bird', locked = true } },
  aura = { { 7, 0, 7, 'Ember Ring' }, { 8, 0, 8, 'Frost Ring', locked = true } },
  shader = { { id = 19, name = 'chaos_ember_glow', label = 'Ember Glow' }, { id = 20, name = 'chaos_frost_rime', locked = true } },
}
local src = { cosmetics = cosmetics,
  wings = { stock = { { 5, 'Gold Wings' }, { 6, 'Ash Wings' } }, wardrobe = { { l = 9, n = 'Storm Wings' } }, current = 6 },
  services = { frames = { 'frost', 'ember' }, activeFrame = 'frost' },
  pets = { pets = { { species = 'ashwolf', name = 'Fang', level = 4, look = 400 } }, active = '',
    catalog = { { key = 'emberfox', name = 'Ember Fox', look = 401 } } } }
local rows = E.rows(src)
local temp = { type = 128, head = 10, body = 20, legs = 30, feet = 40, addons = 0, mount = 0, wings = 0, aura = 0, shader = '' }
-- the client's sprites draw looks up to 3600 (the pair gate of the window: g_things.isValidDatId)
local function drawable(kind, value)
  if R.CREATURE_KINDS[kind] then return tonumber(value) <= 3600 end
  return true
end
local function ctx(extra)
  local c = { temp = temp, lists = lists, rows = rows, chosen = {}, layers = C.layerDefaults(temp, rows), pair = 98, ok = drawable }
  for k, v in pairs(extra or {}) do c[k] = v end
  return c
end

-- the owned sets
local OWNED = {
  outfit = { [128] = 3, [129] = 1 }, mount = { [368] = true }, aura = { [7] = true }, shader = { chaos_ember_glow = true },
  wings = { [5] = true, [6] = true }, outline = { [11] = true, [12] = true }, footprint = { [21] = true },
  spellskin = { [31] = true }, killfx = { [51] = true }, chatcolor = { [41] = true }, frame = { frost = true, ember = true },
  pet = { ashwolf = true },
}

-- many rolls: everything inside the owned sets, addons only owned, none where allowed, each owned thing comes up
local seen, none = {}, {}
for k in pairs(OWNED) do seen[k], none[k] = {}, 0 end
local roll = R.rng(12345)
local bad = 0
for i = 1, 2000 do
  local r = R.roll(ctx(), roll)
  local t = r.temp
  if not OWNED.outfit[t.type] then bad = bad + 1 print('outfit not owned', t.type) end
  local bits = OWNED.outfit[t.type] or 0
  for _, a in ipairs({ 1, 2 }) do
    if C.addonOwned(t.addons, a) and not C.addonOwned(bits, a) then bad = bad + 1 print('addon not owned', t.type, a) end
  end
  for _, f in ipairs({ 'head', 'body', 'legs', 'feet' }) do
    if t[f] < 0 or t[f] >= C.COLORS or t[f] ~= math.floor(t[f]) then bad = bad + 1 print('colour', f, t[f]) end
  end
  seen.outfit[t.type] = true
  for _, k in ipairs({ 'mount', 'wings', 'aura', 'shader' }) do
    local v = t[k]
    if v == C.defaultValue(k) then none[k] = none[k] + 1
    elseif not OWNED[k][v] then bad = bad + 1 print(k .. ' not owned', v) else seen[k][v] = true end
    if r.layers[k] ~= (v ~= C.defaultValue(k)) then bad = bad + 1 print(k .. ' layer', r.layers[k]) end
  end
  for _, k in ipairs({ 'outline', 'footprint', 'spellskin', 'killfx', 'chatcolor', 'frame', 'pet' }) do
    local v = r.chosen[k]
    if v == C.defaultValue(k) then none[k] = none[k] + 1
    elseif not OWNED[k][v] then bad = bad + 1 print(k .. ' not owned', tostring(v)) else seen[k][v] = true end
  end
  if r.chosen.lootbeam ~= nil then bad = bad + 1 print('lootbeam rolled with nothing owned') end
  if r.layers.outfit ~= true then bad = bad + 1 end
end
eq(bad, 0, 'every roll inside the owned sets')
for k, set in pairs(OWNED) do
  for v in pairs(set) do ok(seen[k][v], k .. ' ' .. tostring(v) .. ' comes up') end
end
eq(none.outfit, 0, 'the outfit is never none')
for _, k in ipairs({ 'mount', 'wings', 'aura', 'shader', 'outline', 'footprint', 'pet', 'frame' }) do
  ok(none[k] > 2000 * 0.18 and none[k] < 2000 * 0.32, k .. ' none about a quarter (' .. none[k] .. ')')
end
-- both addons of the Citizen (bits 3) show up together and apart
local combos = {}
for i = 1, 400 do
  local r = R.roll(ctx({ lists = { outfit = { { 128, 'Citizen', 3 } } } }), roll)
  combos[r.temp.addons] = true
end
ok(combos[0] and combos[1] and combos[2] and combos[3], 'all addon combinations of an outfit with both')

-- the locked, the other line's spell skin, the pair 99 prints and the undrawable look never come up
local r0 = R.roll(ctx(), R.rng(1))
for i = 1, 500 do
  local r = R.roll(ctx(), roll)
  if r.temp.type == 130 or r.temp.type == 3800 then bad = bad + 1 end
  if r.temp.mount == 370 or r.temp.aura == 8 or r.temp.shader == 'chaos_frost_rime' or r.temp.wings == 9 then bad = bad + 1 end
  if r.chosen.outline == 13 or r.chosen.spellskin == 32 or r.chosen.footprint == 22 or r.chosen.pet == 'emberfox' then bad = bad + 1 end
end
eq(bad, 0, 'locked, other line, above the pair and undrawable never rolled')
-- without the predicate the drawable gate is off, the pair gate still holds
local sawFuture = false
for i = 1, 300 do
  local r = R.roll(ctx({ ok = false }), roll)
  if r.temp.type == 3800 then sawFuture = true end
  if r.chosen.footprint == 22 then bad = bad + 1 end
end
ok(sawFuture, 'no drawable check: the look above 3600 may come up')
eq(bad, 0, 'the pair field holds without the predicate')
-- a pair high enough lets the pair 99 prints through
local saw99 = false
for i = 1, 300 do
  if R.roll(ctx({ pair = 99 }), roll).chosen.footprint == 22 then saw99 = true end
end
ok(saw99, 'pair 99 lets the pair 99 prints through')
-- a predicate that errors does not stop the roll
local okc = pcall(R.roll, ctx({ ok = function() error('boom') end }), roll)
ok(okc, 'a failing predicate is ignored')

-- a seed gives the same look, another seed another one
local function key(r)
  local parts = {}
  for _, f in ipairs({ 'type', 'addons', 'head', 'body', 'legs', 'feet', 'mount', 'wings', 'aura', 'shader' }) do
    parts[#parts + 1] = tostring(r.temp[f])
  end
  for _, k in ipairs(R.SLOTS) do parts[#parts + 1] = tostring(r.chosen[k]) end
  return table.concat(parts, ',')
end
eq(key(R.roll(ctx(), R.rng(777))), key(R.roll(ctx(), R.rng(777))), 'same seed, same look')
local differ = 0
for s = 1, 20 do
  if key(R.roll(ctx(), R.rng(s))) ~= key(R.roll(ctx(), R.rng(s + 1000))) then differ = differ + 1 end
end
ok(differ >= 18, 'other seeds give other looks')
-- the dice: in range, same in both interpreters (a fixed sequence)
local d = R.rng(42)
local seq = {}
for i = 1, 5 do seq[i] = d(100) end
eq(table.concat(seq, ' '), '95 24 10 44 27', 'the dice sequence of seed 42')
local d0 = R.rng(0)
local inRange = true
for i = 1, 200 do local v = d0(7) if v < 1 or v > 7 then inRange = false end end
ok(inRange, 'seed 0 still rolls 1..7')
eq(R.rng(5)(0), 1, 'dice of 0 sides gives 1')

-- kept slots stay as they are
local base = ctx({ temp = { type = 129, head = 1, body = 2, legs = 3, feet = 4, addons = 1, mount = 368, wings = 5, aura = 0, shader = '' },
  chosen = { outline = 12 }, keep = { outfit = true, mount = true, wings = true, outline = true } })
base.layers = { outfit = true, mount = true, wings = true, outline = true }
for i = 1, 100 do
  local r = R.roll(base, roll)
  if r.temp.type ~= 129 or r.temp.head ~= 1 or r.temp.feet ~= 4 or r.temp.addons ~= 1 or r.temp.mount ~= 368 or r.temp.wings ~= 5
    or r.chosen.outline ~= 12 or r.layers.mount ~= true or r.rolled.outfit or r.rolled.mount then bad = bad + 1 end
end
eq(bad, 0, 'kept slots are not rolled')
-- the input is not changed
eq(base.temp.type, 129, 'the input outfit is untouched'); eq(base.chosen.outline, 12, 'the input picks are untouched')

-- an empty character: nothing owned, no rows, no lists: no crash, only the colours move
local okEmpty, rEmpty = pcall(R.roll, { temp = temp }, R.rng(3))
ok(okEmpty, 'an empty character does not crash')
eq(rEmpty.temp.type, 128, 'no outfits: the outfit stays'); eq(rEmpty.temp.mount, 0, 'no mounts: none')
ok(rEmpty.rolled.outfit and not rEmpty.rolled.mount and not rEmpty.rolled.pet, 'only the outfit slot rolled')
local okNil = pcall(R.roll, nil)
ok(okNil, 'no context at all does not crash')
local okEmptyLists = pcall(R.roll, { temp = {}, lists = { outfit = {}, mount = {} }, rows = E.rows({}) }, nil)
ok(okEmptyLists, 'empty lists and math.random do not crash')
-- a row that has not come yet is left alone (the pick stays)
local rNoPets = R.roll(ctx({ rows = E.rows({ cosmetics = cosmetics }), chosen = { pet = 'ashwolf' } }), roll)
eq(rNoPets.chosen.pet, 'ashwolf', 'pets not loaded: the pet pick stays'); eq(rNoPets.rolled.pet, nil, 'pets not rolled')

-- Ok sends a roll as a normal pick: the plan names only owned rows
local r = R.roll(ctx(), R.rng(99))
for _, a in ipairs(E.plan(rows, C.effective(rows, r.chosen, r.layers))) do
  if a.act == 'cosmetic' then ok(OWNED[a.kind][a.id] or a.id == 0, 'plan ' .. a.kind .. ' owned') end
  if a.act == 'pet' then ok(a.value == '' or OWNED.pet[a.value], 'plan pet owned') end
  if a.act == 'frame' then ok(a.value == '' or OWNED.frame[a.value], 'plan frame owned') end
end
local out = C.outfitToSend(r.temp, r.layers)
ok(OWNED.outfit[out.type], 'the outfit sent is owned')

print(string.format('randomlookcore_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
