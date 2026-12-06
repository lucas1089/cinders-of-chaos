-- luajit placemarkslogic_test.lua && lua5.3 placemarkslogic_test.lua (from anywhere; CI runs it from the repo root)
-- Place labels and marks (O889): the server list read, the language, the NPC kind by list and by word, what is in range,
-- the nearest labels first, object kinds by client id and fixed points, sizes for a phone, the glyph cells held to the
-- hub menu's atlas index, the tile centre held to game_tileoverlays, the opcode held to the server constant.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'placemarkslogic.lua')
local L = PlaceMarksLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(c and true or false, true, what) end

eq(L.OPCODE, 161, 'opcode')
local f = io.open(dir .. '../../../../server/data/scripts/chaos/chaos_constants.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  ok(text:find('ChaosOpcodes.placeMarks = 161', 1, true), 'server constant matches')
end
f = io.open(dir .. '../../../../server/data/scripts/chaos/place_marks_config.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  for kind in pairs(L.KINDS) do ok(text:find(kind, 1, true), 'server config names kind ' .. kind) end
end

-- hello and the option
eq(L.hello(true).data.on, 1, 'hello on'); eq(L.hello(false).data.on, 0, 'hello off'); eq(L.hello(true).action, 'hello', 'hello action')
eq(L.isOn(nil), true, 'no option: on'); eq(L.isOn(false), false, 'off'); eq(L.isOn(0), false, '0 off'); eq(L.isOn(true), true, 'on')

-- parse
local st = L.parse({
  l = { { 100, 200, 7, 'Rat Cave', 'Caverna dos Ratos' }, { 101, 200, 7, 'Plain' }, { 1, 2, 99, 'bad z' }, { 1.5, 2, 7, 'x' },
    { 3, 4, 7, '' }, 'junk' },
  n = { ['Old Brenna'] = 'shop', Ghost = 'nope' },
  w = { { 'Captain', 'travel' }, { 'banker', 'bank' }, { 'x', 'nope' } },
  o = { ['3497'] = 'depot', ['0'] = 'depot', ['12'] = 'nope', [2593] = 'mailbox' },
  p = { { 10, 10, 7, 'roulette' }, { 10, 10, 7, 'bad' } },
})
eq(#st.labels, 2, 'two labels read'); eq(st.labels[1].pt, 'Caverna dos Ratos', 'pt name'); eq(st.labels[2].pt, 'Plain', 'pt falls back to en')
eq(st.npcs['old brenna'], 'shop', 'npc by name, lower case'); eq(st.npcs.ghost, nil, 'unknown kind dropped')
eq(#st.words, 2, 'two words'); eq(st.words[1][1], 'captain', 'word lower')
eq(st.objects[3497], 'depot', 'object by string key'); eq(st.objects[2593], 'mailbox', 'object by number key')
eq(st.objects[0], nil, 'id 0 dropped'); eq(st.objects[12], nil, 'bad kind dropped')
eq(#st.points, 1, 'one point')
eq(#L.parse(nil).labels, 0, 'nil'); eq(#L.parse('x').labels, 0, 'string')

-- language
eq(L.labelText(st.labels[1], 'pt'), 'Caverna dos Ratos', 'pt'); eq(L.labelText(st.labels[1], 'pt-BR'), 'Caverna dos Ratos', 'pt-BR')
eq(L.labelText(st.labels[1], 'en'), 'Rat Cave', 'en'); eq(L.labelText(st.labels[1], nil), 'Rat Cave', 'no language')

-- npc kinds
eq(L.npcKind(st, 'Old Brenna'), 'shop', 'by list'); eq(L.npcKind(st, 'Captain Morrow'), 'travel', 'by word')
eq(L.npcKind(st, 'Captainette'), nil, 'a whole word only'); eq(L.npcKind(st, 'The Banker'), 'bank', 'word anywhere')
eq(L.npcKind(st, ''), nil, 'empty'); eq(L.npcKind(st, nil), nil, 'nil'); eq(L.npcKind(st, 'Nobody'), nil, 'no mark')

-- range and labels
local r = L.rangeFromSize(17, 13)
eq(r.left, 8, 'left'); eq(r.right, 9, 'right'); eq(r.top, 6, 'top'); eq(r.bottom, 7, 'bottom')
eq(L.rangeFromSize(nil, nil).left, 8, 'default range')
local pp = { x = 100, y = 200, z = 7 }
ok(L.inRange({ x = 108, y = 206, z = 7 }, pp, r), 'corner in'); ok(not L.inRange({ x = 91, y = 200, z = 7 }, pp, r), 'left out')
ok(not L.inRange({ x = 100, y = 200, z = 6 }, pp, r), 'other floor out'); ok(not L.inRange(nil, pp, r), 'nil out')
local many = {}
for i = 1, 30 do many[#many + 1] = { pos = { x = 100 + (i % 9), y = 200, z = 7 }, en = 'L' .. i, pt = 'L' .. i } end
many[#many + 1] = { pos = { x = 100, y = 200, z = 6 }, en = 'up', pt = 'up' }
local vis = L.visibleLabels(many, pp, r, 5)
eq(#vis, 5, 'capped'); eq(vis[1].pos.x, 100, 'nearest first')
for _, l in ipairs(vis) do ok(l.pos.z == 7, 'same floor only') end

-- objects and points
local idx = L.pointIndex(st)
eq(idx['10,10,7'], 'roulette', 'point index')
eq(L.objectKind(st, { 1, 3497 }, { x = 1, y = 1, z = 7 }, idx), 'depot', 'object on the tile')
eq(L.objectKind(st, { 1 }, { x = 10, y = 10, z = 7 }, idx), 'roulette', 'fixed point')
eq(L.objectKind(st, {}, { x = 2, y = 2, z = 7 }, idx), nil, 'nothing')
eq(L.posKey({ x = 1, y = 2, z = 3 }), '1,2,3', 'pos key')

-- sizes: a phone gets bigger marks
local d, m = L.sizes(false), L.sizes(true)
ok(m.mark > d.mark, 'phone mark bigger'); ok(m.labelHeight > d.labelHeight, 'phone label taller')
ok(m.mark >= 24, 'phone mark at least 24 px')

-- glyph cells held to the atlas index of the hub menu
local G = dofile(dir .. '../client_chaos_topbar/topbar_glyph_index.lua')
eq('/modules/client_chaos_topbar/' .. G.bar.file, L.ATLAS, 'atlas file'); eq(G.bar.cell, L.CELL, 'cell size')
for kind, k in pairs(L.KINDS) do
  local cell = G.bar.slots[k.glyph]
  ok(cell, kind .. ': glyph ' .. k.glyph .. ' in the atlas')
  if cell then
    eq(cell[1], k.cell[1], kind .. ' cell x'); eq(cell[2], k.cell[2], kind .. ' cell y')
  end
  ok(k.color:match('^#%x%x%x%x%x%x$'), kind .. ' colour')
end
eq(L.clip('forge'), '0 0 32 32', 'clip'); eq(L.clip('nope'), nil, 'no clip')

-- tile centre equal to game_tileoverlays
dofile(dir .. '../game_tileoverlays/tileoverlayslogic.lua')
local TL = TileOverlaysLogic
for _, c in ipairs({ { 64, 64, 32 }, { 48, 48, 32 }, { 37, 41, 32 }, { 128, 128, 64 } }) do
  local ax, ay = L.centre(c[1], c[2], c[3])
  local bx, by = TL.centre(c[1], c[2], c[3])
  eq(ax, bx, 'centre x ' .. c[1]); eq(ay, by, 'centre y ' .. c[2])
end
ok(L.markLift('shop', 64, true) > L.markLift('depot', 64, false), 'npc mark higher than an object mark')

-- the base patch carries the option
f = io.open(dir .. '../../../base-patches/0234-place-marks-recap-options.patch', 'r')
if f then
  local text = f:read('*a'); f:close()
  ok(text:find('+\tplaceMarks = {', 1, true), 'patch 0234: dataset entry')
  ok(text:find('id: placeMarks', 1, true), 'patch 0234: checkbox')
  ok(text:find('modules.game_placemarks', 1, true), 'patch 0234: apply calls this module')
end

print(string.format('placemarkslogic_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
