-- luajit walkrules_core_test.lua && lua5.3 walkrules_core_test.lua (CI runs every client/overlay/modules/*/*_test.lua)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'walkrules_core.lua')
local W = WalkRulesCore
local fails, count = 0, 0
local function eq(a, b, what)
  count = count + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

eq(W.parse({ action = 'state', data = { d = 1 } }), true, 'd = 1: same step')
eq(W.parse({ action = 'state', data = { d = 0 } }), false, 'd = 0: 7/5')
eq(W.parse({ action = 'state', data = { d = true } }), true, 'a boolean too')
eq(W.parse({ action = 'state', data = {} }), nil, 'no d')
eq(W.parse({ action = 'state', data = { d = 2 } }), nil, 'an unknown value')
eq(W.parse({ action = 'other', data = { d = 1 } }), nil, 'another action')
eq(W.parse({ action = 'state' }), nil, 'no data')
eq(W.parse('state'), nil, 'not a table')
eq(W.parse(nil), nil, 'nil')

local set = {}
local game = { setChaosDiagonalSameStep = function(v) set[#set + 1] = v end }
eq(W.apply(game, true), true, 'the engine has the flag')
eq(set[1], true, 'set on')
eq(W.apply(game, nil), true, 'nil')
eq(set[2], false, 'nil is off')
eq(W.apply({}, true), false, 'an engine without base patch 0251: nothing')
eq(W.apply(nil, true), false, 'no game')

-- the module: opcode, the engine call, hello at the start, off at the start and the end (7/5 until the server speaks)
local f = io.open(dir .. 'walkrules.lua')
local src = f and f:read('*a') or ''
if f then f:close() end
eq(src:find('local OPCODE = 112', 1, true) ~= nil, true, 'opcode 112')
eq(src:find("send('hello')", 1, true) ~= nil, true, 'hello at the game start')
eq(select(2, src:gsub('W%.apply%(g_game, false%)', '')) >= 3, true, 'off at the start, the end and the unload')
local sf = io.open(dir .. '../../../../server/data/scripts/chaos/chaos_constants.lua')
if sf then
  eq(sf:read('*a'):find('\nChaosOpcodes.walkRules = 112\n', 1, true) ~= nil, true, 'the server names 112 too')
  sf:close()
end

print(('walkrules_core: %d checks, %d failures'):format(count, fails))
if fails > 0 then os.exit(1) end
