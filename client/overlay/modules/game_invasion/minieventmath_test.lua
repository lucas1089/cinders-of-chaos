-- luajit minieventmath_test.lua && lua5.3 minieventmath_test.lua (CI runs every client/overlay/modules/*/*_test.lua)
-- The scheduled mini-event HUD (O829): the texts, the Join rule, and the pt-BR of every text through client_chaos_locale.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'minieventmath.lua')
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local M = MiniEventMath

eq(M.clock(725), '12:05', 'clock')
eq(M.clock(-4), '0:00', 'clock not negative')
eq(M.title({ name = 'Ember Rush' }), 'Ember Rush', 'title')
eq(M.title(nil), 'Mini-event', 'title without data')
eq(M.phaseLine({ phase = 'announce' }, 600), 'Starts in 10:00', 'announce')
eq(M.phaseLine({ phase = 'open' }, 45), 'Join now - it starts in 0:45', 'open')
eq(M.phaseLine({ phase = 'running' }, 61), 'Ends in 1:01', 'running')
eq(M.phaseLine({ phase = 'reward' }, 0), 'Counting the rewards...', 'reward')
eq(M.phaseLine({ phase = 'junk' }, 0), '', 'unknown phase')
eq(M.placeLine({ kind = 'emberrush', place = 'Dragon Scar' }), 'Where: Dragon Scar', 'place')
eq(M.placeLine({ kind = 'champion', left = 3 }), 'Champions left: 3', 'champions left')
eq(M.placeLine({ kind = 'surge' }), nil, 'no place')
local top = M.topLines({ { name = 'Ann', score = 12 }, 'junk', { name = 'Bob', score = 7 }, { name = 'Cid' }, { name = 'Dee', score = 1 } })
eq(#top, 3, 'top 3, junk left out')
eq(top[1], '1. Ann - 12', 'top line')
eq(top[3], '3. Cid - 0', 'top line without a score')
eq(#M.topLines(nil), 0, 'no top')
local line, color = M.youLine({ joined = true, score = 30, unit = 'kills', rank = 2, phase = 'running' })
eq(line, 'You: 30 kills (rank 2)', 'you line')
eq(color, '#f0e4d0', 'you colour')
line, color = M.youLine({ joined = true, score = 4, unit = 'gathered', idle = true, phase = 'running' })
eq(line, 'You: 4 gathered - idle: act to keep counting', 'idle line')
eq(color, '#ec8233', 'idle colour')
eq((M.youLine({ joined = true, score = 4, idle = true, phase = 'open' })), 'You: 4 points', 'not idle before the start')
eq((M.youLine({ joined = false })), 'Not joined: press Join or walk in.', 'not joined')
eq((M.youLine({ kind = 'surge' })), 'Every gather gives double profession experience.', 'surge line')
eq(M.showJoin({ phase = 'open' }), true, 'join while open')
eq(M.showJoin({ phase = 'running' }), true, 'join while running')
eq(M.showJoin({ phase = 'announce' }), false, 'no join before')
eq(M.showJoin({ phase = 'running', joined = true }), false, 'no join twice')
eq(M.showJoin({ phase = 'open', kind = 'surge' }), false, 'no join for the surge')
-- the arena games (O1349)
local game = { kind = 'survival', arena = true, unit = 'rounds', phase = 'open' }
eq(M.showJoin(game), true, 'arena: join while open')
eq((M.youLine(game)), 'Press Join in a protection zone.', 'arena: how to join')
eq(M.placeLine(game), nil, 'arena: no place before the first round')
game.phase = 'announce'
eq((M.youLine(game)), 'The door opens for one minute.', 'arena: before')
game.phase = 'running'
eq(M.showJoin(game), false, 'arena: no join once it runs')
eq((M.youLine(game)), 'The door is closed.', 'arena: closed')
game.round, game.left = 4, 7
eq(M.placeLine(game), 'Round 4 - still in: 7', 'arena: round and players')
game.joined, game.score, game.rank = true, 3, 2
eq((M.youLine(game)), 'You: 3 rounds (rank 2)', 'arena: still in')
game.out = true
eq((M.youLine(game)), 'You: 3 rounds (rank 2) - out', 'arena: out')
eq(M.color('ffa'), '#b48cff', 'kind colour')
eq(M.color('x'), '#e3c04f', 'default colour')

-- pt-BR: every text above has its translation (client_chaos_locale/pt_br.lua)
local pt = dofile(dir .. '../client_chaos_locale/pt_br.lua')
if type(pt) == 'table' then
  for _, key in ipairs({ 'Starts in %s', 'Join now - it starts in %s', 'Ends in %s', 'Counting the rewards...', 'kills',
    'gathered', 'points', 'Champions left: %d', 'Where: %s', 'Every gather gives double profession experience.',
    'Not joined: press Join or walk in.', 'You: %d %s', '(rank %d)', 'idle: act to keep counting', 'Mini-event', 'Join',
    'Ember Rush', 'Champion Hunt', 'Gathering Race', 'Arena Free-for-all', 'Profession Surge', 'Soot Swarm', 'Safe Ground', 'Fire Rain', 'rounds', 'out',
    'Round %d - still in: %d', 'Press Join in a protection zone.', 'The door is closed.', 'The door opens for one minute.' }) do
    if not pt[key] then print('FAIL no pt-BR for ' .. key); fails = fails + 1 end
  end
  -- with the pt-BR table as tr
  local saved = rawget(_G, 'tr')
  tr = function(s, ...) local t = pt[s] or s if select('#', ...) > 0 then return string.format(t, ...) end return t end
  eq(M.phaseLine({ phase = 'running' }, 61), string.format(pt['Ends in %s'], '1:01'), 'pt-BR phase line')
  eq(M.title({ name = 'Ember Rush' }), pt['Ember Rush'], 'pt-BR title')
  tr = saved
end

if fails > 0 then print(fails .. ' failure(s)') os.exit(1) end
print('minieventmath ok')
