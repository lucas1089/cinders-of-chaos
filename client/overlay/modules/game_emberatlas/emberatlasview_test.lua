-- luajit emberatlasview_test.lua && lua5.3 emberatlasview_test.lua (CI runs every client/overlay/modules/*/*_test.lua)
-- The pure helpers of the Ember Atlas window (O871 phase 3) on a small tree, then on the real payload the server builds
-- from emberatlas_config.lua (emberatlas_core.lua E.treePayload / E.statePayload): every node placed and drawn, the
-- client's allocate rules agree with the server's, the texts and the opcode.
local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(here .. 'emberatlasview.lua')
local fails, checks = 0, 0
local function ok(c, what)
  checks = checks + 1
  if not c then print('FAIL ' .. what); fails = fails + 1 end
end
local function eq(a, b, what) ok(a == b, what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)) end
local V = EmberAtlasView

-- ---------------------------------------------------------------- a small tree
-- start 1, a spoke 2 (rift), 3 (waystone), a junction 4 between 2 and 3, keystones 5 (on 2) and 6 (on 3)
local tree = {
  start = 1, keystoneMax = 1, cost = 20,
  regions = { { k = 'rift', n = 'Rifts', c = '#9a6ae8', a = -90 }, { k = 'waystone', n = 'Waystones', c = '#5fb35a', a = -18 } },
  nodes = {
    { i = 1, n = 'Heart', k = 'start', x = 0, y = 0, c = 0, l = {}, t = {}, r = { 'rift', 'waystone' }, g = 'start' },
    { i = 2, n = 'Tear', k = 'small', x = 0, y = -120, c = 2, l = { 1 }, t = { '+3% monster packs' }, r = { 'rift' }, g = 'density' },
    { i = 3, n = 'Stone', k = 'small', x = 110, y = -40, c = 2, l = { 1 }, t = {}, r = { 'waystone' }, g = 'gold' },
    { i = 4, n = 'Bridge', k = 'junction', x = 90, y = -150, c = 5, l = { 2, 3 }, t = { 'Counts in Rifts and in Waystones.' },
      r = { 'rift', 'waystone' }, p = 'malgrath', g = 'fragment' },
    { i = 5, n = 'Lone Cinder', k = 'keystone', x = 0, y = -260, c = 6, l = { 2 }, t = { 'One life.' }, r = { 'rift' }, g = 'ks_ember' },
    { i = 6, n = 'Ladder', k = 'keystone', x = 220, y = -60, c = 6, l = { 3, 6, 99 }, t = {}, r = { 'waystone' }, g = 'nope' },
  },
}
local ix = V.index(tree)
eq(#ix.list, 6, 'nodes indexed')
eq(#ix.pairs, 6, 'each link once, self and unknown links dropped')
ok(ix.adj[4][2] and ix.adj[2][4], 'links are symmetric')
eq(ix.regions.rift.n, 'Rifts', 'regions by key')
eq(V.index(nil).start, 0, 'no tree')

local alloc = V.allocSet({ alloc = { 2 } })
ok(alloc[2] and not alloc[3], 'alloc set')
ok(V.canAllocate(ix, alloc, 3, 10, 1), 'a node next to the start')
ok(V.canAllocate(ix, alloc, 4, 10, 1), 'a junction next to one held side')
eq(select(2, V.canAllocate(ix, {}, 4, 10, 1)), 'path', 'a junction off the path')
eq(select(2, V.canAllocate(ix, alloc, 4, 4, 1)), 'points', 'not enough points')
eq(select(2, V.canAllocate(ix, alloc, 2, 10, 1)), 'held', 'already held')
eq(select(2, V.canAllocate(ix, alloc, 1, 10, 1)), 'unknown', 'the start is never allocated')
local both = V.allocSet({ alloc = { 2, 3, 5 } })
eq(select(2, V.canAllocate(ix, both, 6, 10, 1)), 'keystone', 'one keystone in the whole tree')
ok(V.canAllocate(ix, both, 6, 10, 2), 'a second keystone with a limit of 2')
ok(not V.canRefund(ix, both, 2), 'a node others hang on stays')
ok(V.canRefund(ix, both, 5), 'a leaf refunds')
eq(select(2, V.canRefund(ix, both, 4)), 'not held', 'refund of a node not held')
ok(both[2] and both[5], 'canRefund leaves the set as it was')
ok(V.connected(ix, both), 'connected')
ok(not V.connected(ix, V.allocSet({ alloc = { 5 } })), 'a lone keystone is not connected')

eq(V.status(ix, alloc, 1, 10, 1), 'start', 'status start')
eq(V.status(ix, alloc, 2, 10, 1), 'alloc', 'status alloc')
eq(V.status(ix, alloc, 4, 10, 1), 'avail', 'status avail')
eq(V.status(ix, alloc, 4, 1, 1), 'reach', 'status reach (no points)')
eq(V.status(ix, alloc, 6, 10, 1), 'locked', 'status locked')
eq(V.status(ix, alloc, 77, 10, 1), 'locked', 'status of an unknown id')
eq(V.linkState(ix, alloc, 1, 2), 'Active', 'link active')
eq(V.linkState(ix, alloc, 2, 4), 'Intermediate', 'link half')
eq(V.linkState(ix, alloc, 3, 6), 'Normal', 'link off')

-- art
eq(V.iconClip('density'), '0 0 64 64', 'first cell')
eq(V.iconClip('ks_ember'), '1088 0 64 64', 'keystone cell')
eq(V.glyphOf(ix.byId[4]), 'fragment', 'glyph from the server')
eq(V.glyphOf(ix.byId[6]), 'density', 'an unknown glyph falls back')
local f = V.frame('junction', 'avail', V.SIZES.notable)
eq(f.source, '/images/passivetree/NotableFrameCanAllocate', 'a junction wears the notable frame')
eq(f.w, 95, 'frame scale 1')
eq(V.frame('start', 'alloc', 90), nil, 'no frame on the start')
eq(V.frame('keystone', 'locked', 60).source, '/images/passivetree/KeystoneFrameUnallocated', 'locked frame')
eq(V.regionColor(ix, ix.byId[2]), '#9a6ae8', 'branch colour')
eq(V.regionColor(ix, ix.byId[4]), '#e3c04f', 'junction gold')

-- view
ok(V.nodeSize('keystone', 1) > V.nodeSize('junction', 1) and V.nodeSize('junction', 1) > V.nodeSize('notable', 1), 'sizes by kind')
ok(V.nodeSize('small', 0.3) >= 8, 'a node never vanishes')
local w = V.world(ix)
eq(w.w, 220 + 2 * V.MARGIN, 'world width')
eq(w.h, 260 + 2 * V.MARGIN, 'world height')
local px, py = V.clampPan(5000, -5000, 1, w, 300, 300)
eq(px, (w.w - 300) / 2, 'pan clamped right')
eq(py, -(w.h - 300) / 2, 'pan clamped up')
eq(V.zoomStep(#V.ZOOMS, 1), #V.ZOOMS, 'zoom stays in range up')
eq(V.zoomStep(1, -1), 1, 'zoom stays in range down')
eq(V.zoomStep(V.DEFAULT_ZOOM, 1), V.DEFAULT_ZOOM + 1, 'zoom step')
local g = V.linkGeometry(w, { x = 0, y = 0 }, { x = 30, y = 40 }, 1)
eq(g.len, 50, 'link length')
ok(math.abs(g.angle - math.deg((math.atan2 or math.atan)(40, 30))) < 1e-6, 'link angle')
local cx, cy = V.panTo(w, ix.byId[1], 1)
local sx, sy = V.place(w, ix.byId[1], 1)
eq(cx, -sx, 'pan to start x')
eq(cy, -sy, 'pan to start y')
local lx, ly = V.regionLabelPlace(w, { a = -90 }, 1)
local tx, ty = V.place(w, { x = 0, y = -820 }, 1)
ok(lx == tx and ly == ty, 'region label out along its axis')

-- text
eq(V.kindLine(ix.byId[4]), 'Junction, 5 points', 'kind line junction')
eq(V.kindLine(ix.byId[1]), 'Start of the atlas', 'kind line start')
eq(V.kindLine({ k = 'small', c = 1 }), 'Node, 1 point', 'singular point')
local tip = V.tooltip(ix.byId[4], 'avail')
ok(tip:find('Bridge', 1, true) and tip:find('Counts in Rifts', 1, true) and tip:find('Allocate', 1, true), 'tooltip')
eq(V.reasonText('keystone'), 'You hold a keystone already: refund it first.', 'reason text')
eq(V.reasonText('odd'), 'odd', 'unknown reason as is')
local state = { earned = 30, max = 226, spent = 4, points = 26, alloc = { 2 },
  regions = { { k = 'rift', e = 20, m = 96 }, { k = 'waystone', e = 10, m = 75 } },
  refund = { gold = 25000, orbs = 1 }, reset = { gold = 1500000, orbs = 3, free = true }, orb = 'Orb of Upheaval',
  totals = { { region = 'rift', name = 'Rifts', lines = { '+3% monster packs' } } }, first = true }
eq(V.pointsLine(state), '26', 'points line')
eq(V.earnedLine(state), 'Earned 30 / 226, spent 4', 'earned line')
local rl = V.regionLines(ix, state)
eq(rl[1].text, 'Rifts  20 / 96', 'region line')
eq(rl[2].color, '#5fb35a', 'region colour')
local tl = V.totalLines(state)
ok(tl[1].head and tl[2].text == '- +3% monster packs', 'total lines')
eq(V.short(25000), '25k', 'short k')
eq(V.short(1500000), '1.5kk', 'short kk')
eq(V.short(2000000), '2kk', 'short whole kk')
local a1, a2 = V.refundLabels(state)
eq(a1, 'Refund 25k', 'refund gold label')
eq(a2, 'Refund 1 orb', 'refund orb label')
eq(V.resetLabel(state), 'Reset all (free)', 'free reset label')
ok(V.resetQuestion(state):find('free', 1, true) ~= nil, 'free reset question')
state.reset.free = false
eq(V.resetLabel(state), 'Reset all', 'paid reset label')
eq(V.resetQuestion(state), 'Refund every node of your atlas for 1.5kk gold or 3 Orb of Upheaval?', 'paid reset question')
ok(V.firstLine(state) ~= '', 'first open line')
eq(V.firstLine({}), '', 'no first line later')

-- ---------------------------------------------------------------- the real payload of the server
local server = here .. '../../../../server/data/scripts/chaos/'
local probe = io.open(server .. 'emberatlas_core.lua')
if probe then
  probe:close()
  dofile(server .. 'atlas_core.lua')
  dofile(server .. 'emberatlas_core.lua')
  local E = ChaosEmberAtlasCore
  local cfg = dofile(server .. 'emberatlas_config.lua')
  for _, lang in ipairs({ 'en', 'pt-BR' }) do
    local t = E.treePayload(cfg, lang, { malgrath = 'Malgrath' })
    local rix = V.index(t)
    eq(#rix.list, #E.index(cfg).list, lang .. ': every node of the config')
    eq(#t.regions, 5, lang .. ': five regions')
    local kinds, glyphs = {}, 0
    for _, n in ipairs(rix.list) do
      kinds[n.k] = (kinds[n.k] or 0) + 1
      ok(V.SIZES[n.k] ~= nil, lang .. ': node ' .. n.i .. ' has a size')
      ok(n.k == 'start' or V.frame(n.k, 'avail', V.nodeSize(n.k, 1)) ~= nil, lang .. ': node ' .. n.i .. ' has a frame')
      if V.glyphOf(n) == n.g then glyphs = glyphs + 1 end
      ok(type(n.n) == 'string' and n.n ~= '', lang .. ': node ' .. n.i .. ' named')
    end
    eq(kinds.junction, 5, lang .. ': five junctions')
    eq(kinds.keystone, 10, lang .. ': ten keystones')
    eq(glyphs, #rix.list - 1, lang .. ': every glyph but the start is in the sheet')
    -- the client's rules agree with the server's on a walk from the start
    local sAlloc, cAlloc = {}, {}
    local budget = 60
    for _ = 1, 40 do
      local taken = false
      for _, n in ipairs(rix.list) do
        local cOk = V.canAllocate(rix, cAlloc, n.i, budget, t.keystoneMax)
        local sOk = E.canAllocate(cfg, sAlloc, n.i, budget)
        eq(cOk and true or false, sOk and true or false, lang .. ': allocate rule of node ' .. n.i)
        if cOk and sOk and not taken then
          sAlloc[n.i], cAlloc[n.i] = true, true
          budget = budget - n.c
          taken = true
        end
      end
      if not taken then break end
    end
    local st = E.statePayload(cfg, { alloc = sAlloc, freeUsed = 0, first = true },
      E.points(cfg, { rift = 40, riftMax = 96, waystone = 20, waystoneMax = 75 }), lang)
    eq(#V.regionLines(rix, st), 5, lang .. ': a line per region')
    ok(#V.totalLines(st) > 0, lang .. ': totals')
    ok(V.connected(rix, V.allocSet(st)), lang .. ': the state is connected')
  end
end

-- the opcode is the server's and the module's
local c2 = io.open(here .. '../../../../server/data/scripts/chaos/chaos_constants.lua')
if c2 then
  local consts = c2:read('*a')
  c2:close()
  ok(consts:find('ChaosOpcodes.emberAtlas = 184', 1, true) ~= nil, 'server opcode 184')
end
local m = io.open(here .. 'emberatlas.lua')
if m then
  local mod = m:read('*a')
  m:close()
  ok(mod:find('local OPCODE = 184', 1, true) ~= nil, 'client opcode 184')
end

print(string.format('emberatlasview_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
