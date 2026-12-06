-- Self test of goalboardlogic.lua (no client needed). Run from the repository root (CI runs it with luajit and lua5.3):
--   luajit client/overlay/modules/game_goalboard/goalboardlogic_test.lua
local here = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(here .. 'goalboardlogic.lua')
local L = GoalBoardLogic

local failures, checks = 0, 0
local function eq(got, want, what)
  checks = checks + 1
  if got ~= want then
    failures = failures + 1
    print(string.format('FAIL %s: got %q, want %q', what, tostring(got), tostring(want)))
  end
end

eq(L.OPCODE, 128, 'the opcode of the server (goalboard_config.lua)')

local r = L.row({ key = 'pinnacle_vhoss', kind = 'pinnacle', title = 'Fragments of Ascended Vhoss: 3 of 4 kinds', why = 'Missing: the keystone.',
  cur = 3, max = 4, where = 'Rifts' })
eq(r.pct, 75, 'percent')
eq(r.count, '3 / 4', 'count text')
eq(r.color, '#ffd040', 'the kind colour')
eq(r.where, 'Rifts', 'the button')

local c = L.row({ title = 'x', cur = 9, max = 4 })
eq(c.cur, 4, 'cur clamped to max')
eq(c.pct, 100, 'full')
eq(c.kind, 'level', 'a missing kind')
eq(c.where, nil, 'no button')
local z = L.row({ title = 'x', cur = -3, max = 0 })
eq(z.cur, 0, 'negative cur'); eq(z.max, 1, 'max at least 1')
local nan = L.row({ title = 'x', cur = 0 / 0, max = 1 / 0 })
eq(nan.cur, 0, 'NaN cur'); eq(nan.max, 1, 'inf max')
eq(L.row({ title = '' }), nil, 'no title: no row')
eq(L.row('text'), nil, 'not a table')
eq(#L.row({ title = string.rep('a', 500) }).title, 120, 'long title cut')

local rows = {}
for i = 1, 8 do rows[i] = { key = 'k' .. i, title = 'Goal ' .. i, cur = i, max = 10 } end
local b = L.board({ title = 'Goal Board', rows = rows })
eq(#b.rows, 5, 'at most five rows')
eq(b.title, 'Goal Board', 'title')
eq(b.none, nil, 'no empty text with rows')
local e = L.board({ title = 'Quadro de metas', rows = {}, none = 'Nenhuma meta ainda.' })
eq(#e.rows, 0, 'empty')
eq(e.none, 'Nenhuma meta ainda.', 'the empty text of the server')
eq(#L.board(nil).rows, 0, 'nil board')
eq(#L.board({ rows = { 'bad', { title = 'ok' } } }).rows, 1, 'bad rows skipped')

eq(L.request('open').action, 'open', 'open request')
eq(L.request('refresh').action, 'refresh', 'refresh request')
eq(L.request('drop'), nil, 'unknown action')

if failures > 0 then
  print(string.format('goalboardlogic_test: %d of %d checks FAILED', failures, checks))
  os.exit(1)
end
print(string.format('goalboardlogic_test: %d checks ok', checks))
