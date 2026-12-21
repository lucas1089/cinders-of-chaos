-- luajit loginqueue_core_test.lua && lua5.3 loginqueue_core_test.lua (from the repository root or this folder)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'loginqueue_core.lua')
local C = LoginQueueCore
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function tr(key, ...) return select('#', ...) > 0 and string.format(key, ...) or key end

local new = 'Too many players online.\nYou are at place 3 of 12 on the waiting list.'
local old = 'Too many players online.\nYou are at place 7 on the waiting list.'
local p, t = C.parse(new)
eq(p, 3, 'place of 0105')
eq(t, 12, 'length of 0105')
p, t = C.parse(old)
eq(p, 7, 'place of a base server')
eq(t, nil, 'no length from a base server')
eq(C.parse('Your account has been banned.'), nil, 'another login text')
eq(C.parse(nil), nil, 'no text')
eq(C.parse(''), nil, 'an empty text')
eq(C.parse('You are at place x on the waiting list.'), nil, 'no number')
eq(C.parse('You are at place 0 of 3 on the waiting list.'), nil, 'place 0 is no place')
p, t = C.parse('You are at place 5 of 2 on the waiting list.')
eq(t, 5, 'the length is never under the place')

local s = {}
eq(C.step(s, new, 100, tr), 'The server is full.\nYou are at place 3 of 12 in the queue.', 'first answer')
eq(C.step(s, 'You are at place 2 of 9 on the waiting list.', 110, tr),
  'The server is full.\nYou are at place 2 of 9 in the queue.\nYou moved up 1 place.', 'moved up')
eq(C.step(s, 'You are at place 4 of 9 on the waiting list.', 120, tr),
  'The server is full.\nYou are at place 4 of 9 in the queue.', 'moved back: no line')
eq(C.step(s, 'You are at place 1 of 9 on the waiting list.', 120 + C.FORGET_AFTER + 1, tr),
  'The server is full.\nYou are at place 1 of 9 in the queue.', 'an expired entry is a new place')
eq(C.step(s, old, 300, tr), 'The server is full.\nYou are at place 7 in the queue.', 'a base server: the place only')
eq(C.step(s, 'Connection refused.', 310, tr), nil, 'no waiting text: the stock text stays')
eq(s.place, nil, 'a text that is no wait drops the earlier place')
C.step(s, 'You are at place 9 of 9 on the waiting list.', 311, tr)
eq(C.step(s, 'You are at place 4 of 9 on the waiting list.', 312, tr),
  'The server is full.\nYou are at place 4 of 9 in the queue.\nYou moved up 5 places.', 'moved up more than one place')
C.reset(s)
eq(s.place, nil, 'reset on game start or a refusal')
eq(C.step(s, 'You are at place 2 of 9 on the waiting list.', 320, tr),
  'The server is full.\nYou are at place 2 of 9 in the queue.', 'after a reset, no move line')

-- window fit: 3 lines are the stock window's, each line past them grows it by LINE_PX
eq(C.lineCount('a'), 1, 'one short line')
eq(C.lineCount('a\nb\nc'), 3, 'three lines')
eq(C.lineCount(string.rep('x', C.PER_LINE + 1)), 2, 'a long line wraps')
eq(C.lineCount(string.rep('\195\167', C.PER_LINE)), 1, 'UTF-8 characters, not bytes')
local en3 = 'The server is full.\nYou are at place 123 of 456 in the queue.\nYou moved up 12 places.'
eq(C.windowHeight(170, 'The server is full.\nYou are at place 3 of 12 in the queue.'), 170, 'two lines fit the stock window')
eq(C.windowHeight(170, en3), 170 + C.LINE_PX, 'a wrapped place line and a move line: one line more')
local pt3 = 'O servidor est\195\161 cheio.\nVoc\195\170 est\195\161 na posi\195\167\195\163o 123 de 456 na fila.\n' ..
  'Voc\195\170 subiu 12 posi\195\167\195\181es.'
eq(C.windowHeight(170, pt3), 170 + C.LINE_PX, 'pt-BR: the same')

if fails > 0 then error(fails .. ' failure(s)') end
print('loginqueue_core_test: OK')
