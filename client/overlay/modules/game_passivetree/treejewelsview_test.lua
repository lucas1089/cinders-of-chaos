-- luajit client/overlay/modules/game_passivetree/treejewelsview_test.lua (or lua5.3; from the repo root)
-- Tree jewels (O949): the socket's tooltip lines and menu (treejewelsview.lua) against a server state built by the real
-- server core and config; the sockets of the client tree are the server's (jewelSocket = j); the module names opcode 187.
dofile('client/overlay/modules/game_passivetree/treejewelsview.lua')
local V = TreeJewelsView
local cfg = dofile('server/data/scripts/chaos/tree_jewels_config.lua')
dofile('server/data/scripts/chaos/tree_jewels_core.lua')
local K = ChaosTreeJewelsCore

local count, fails = 0, 0
local function ok(cond, label)
  count = count + 1
  if not cond then
    fails = fails + 1
    print('FAIL ' .. label)
  end
end
local function eq(a, b, label)
  ok(a == b, label .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b))
end
local function tr(text, ...)
  if select('#', ...) > 0 then
    return string.format(text, ...)
  end
  return text
end
local function statFn(stats)
  local out = {}
  for k, v in pairs(stats) do
    out[#out + 1] = '+' .. v .. ' ' .. k
  end
  table.sort(out)
  return out
end

-- the state as tree_jewels.lua X.state sends it
local kinds, grades = {}, {}
for k, kind in ipairs(cfg.kinds) do
  kinds[k] = {key = kind.key, name = kind.name, stats = kind.stats}
end
for g, grade in ipairs(cfg.grades) do
  grades[g] = grade.name
end
local state = {sockets = {{n = 942, i = 2}, {n = 943, i = 3}, {n = 944, i = 4}, {n = 945, i = 5}, {n = 946, i = 6}},
  own = {{i = 7, c = 2}, {i = 1, c = 1}}, max = cfg.maxActive, kinds = kinds, grades = grades, first = cfg.firstItem}

-- the index rule as the server's
for i = 1, K.count(cfg) do
  local k, g = V.parse(state, i)
  local sk, sg = K.parse(cfg, K.idOfIndex(cfg, i))
  ok(k == sk and g == sg, 'index ' .. i .. ' as the server')
  eq(V.name(state, i), K.name(cfg, K.idOfIndex(cfg, i)), 'name ' .. i)
end
eq(V.parse(state, 0), nil, 'no index 0')
eq(V.parse(state, 99), nil, 'no index past the kinds')

local alloc = {[942] = true, [943] = true, [944] = true, [945] = true, [946] = true, [947] = true}
local function isAllocated(n) return alloc[n] == true end
-- the active rule as the server's
local act = V.active(state, isAllocated)
local sact = K.active(cfg, V.map(state), {942, 943, 944, 945, 946, 947})
local n = 0
for _ in pairs(act) do n = n + 1 end
eq(n, #sact, 'as many active as the server')
for _, e in ipairs(sact) do
  ok(act[e.node], 'active ' .. e.node .. ' as the server')
end
ok(not act[946], 'the fifth rests')

-- tooltips
local lines = V.lines(state, 942, isAllocated, statFn, tr)
eq(lines[2], 'Holds: Flawless Blood Jewel.', 'the set jewel')
ok(table.concat(lines, '|'):find('+3 vitality', 1, true), 'its stats')
ok(table.concat(lines, '|'):find('Right-click to take it out.', 1, true), 'how to take it out')
lines = V.lines(state, 946, isAllocated, statFn, tr)
ok(table.concat(lines, '|'):find('Rests: only ' .. cfg.maxActive .. ' jewels', 1, true), 'a resting jewel says so')
lines = V.lines(state, 947, isAllocated, statFn, tr)
eq(lines[2], 'Right-click to set one of your 3 jewels.', 'an empty socket counts the carried jewels')
lines = V.lines(state, 948, isAllocated, statFn, tr)
eq(lines[2], 'Allocate the socket, then right-click it to set a jewel.', 'an unallocated socket')
lines = V.lines({sockets = {}, own = {}, max = 4, kinds = kinds, grades = grades}, 947, isAllocated, statFn, tr)
ok(lines[2]:find('You carry no jewel', 1, true), 'no jewel carried')
alloc[942] = nil
lines = V.lines(state, 942, isAllocated, statFn, tr)
ok(table.concat(lines, '|'):find('Allocate the socket to use the jewel.', 1, true), 'a refunded socket keeps its jewel, inactive')
alloc[942] = true

-- menus
local menu = V.menu(state, 942, tr)
eq(#menu, 1, 'a set socket: one entry')
eq(menu[1].action, 'take', 'take out')
eq(menu[1].data.node, 942, 'the node')
menu = V.menu(state, 947, tr)
eq(#menu, 2, 'an empty socket: one entry per carried jewel')
eq(menu[1].action, 'set', 'set')
eq(menu[1].data.id, cfg.firstItem, 'the lowest index first, as its item id')
eq(menu[2].data.id, cfg.firstItem + 6, 'item id of index 7')
eq(menu[2].label, 'Set Chipped Swift Jewel (2)', 'the label names the jewel and the count')

-- the client tree's sockets are the server's
dofile('client/overlay/modules/game_passivetree/treedata/nodes.lua')
local nodes = getTreeNodes()
local server = dofile('server/data/scripts/chaos/passivetree_data.lua')
local sockets = K.sockets(server)
local clientSockets = {}
for id, node in pairs(nodes) do
  if node.jewelSocket then
    clientSockets[#clientSockets + 1] = id
    ok(node.customStats == nil and node.masteries == nil, id .. ' has no stats')
  end
end
table.sort(clientSockets)
eq(table.concat(clientSockets, ','), table.concat(sockets, ','), 'the client sockets are the server sockets')

-- the module names the opcode, loads its files and hooks the refund and the tooltip
local function read(path)
  local f = assert(io.open(path))
  local t = f:read('*a')
  f:close()
  return t
end
local dir = 'client/overlay/modules/game_passivetree/'
ok(read(dir .. 'treejewels.lua'):find('CODE_TREE_JEWELS = 187', 1, true), 'opcode 187')
ok(read(dir .. 'passivetree.otmod'):find('treejewelsview, treejewels', 1, true), 'loaded by the module')
ok(read(dir .. 'respec.lua'):find('openTreeJewelMenu', 1, true), 'the right-click menu')
ok(read(dir .. 'passivetree.lua'):find('treeJewelSocketLines', 1, true), 'the tooltip')

print(string.format('treejewelsview_test: %d checks, %d failed', count, fails))
if fails > 0 then
  os.exit(1)
end
