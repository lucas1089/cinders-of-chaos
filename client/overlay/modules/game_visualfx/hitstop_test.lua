-- luajit hitstop_test.lua && lua5.3 hitstop_test.lua (from anywhere; CI runs it from the repo root). Hit stop (O872).
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'hitstop_logic.lua')
local H = HitStopLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- the slider
eq(H.intensity(nil), 60, 'default 60') eq(H.intensity('x'), 60, 'junk') eq(H.intensity(-5), 0, 'floor 0')
eq(H.intensity(140), 100, 'cap 100') eq(H.intensity(42), 40, 'steps of 5') eq(H.intensity(0 / 0), 60, 'nan')

-- the hold stays inside 30-90 ms for every kind and intensity, grows with both
for _, kind in ipairs({ 'crit', 'kill', 'overkill' }) do
  local last = 0
  for i = 0, 100, 5 do
    local ms = H.holdMs(kind, i)
    eq(ms >= 30 and ms <= 90, true, kind .. ' hold in 30-90 at ' .. i .. ' (' .. ms .. ')')
    eq(ms >= last, true, kind .. ' hold grows with the intensity')
    last = ms
  end
end
eq(H.holdMs('overkill', 100), 90, 'the biggest hold is 90')
eq(H.holdMs('crit', 0), 30, 'the smallest is 30')
eq(H.holdMs('crit', 60) < H.holdMs('kill', 60), true, 'a kill holds longer than a crit')
eq(H.holdMs('kill', 60) < H.holdMs('overkill', 60), true, 'an overkill longest')
eq(H.holdMs('heal', 60), 0, 'unknown kind: no hold')
eq(H.nudgePx('overkill', 100), H.MAX_NUDGE, 'full nudge') eq(H.nudgePx('kill', 0), 0, 'no nudge at 0')
eq(H.popScale('crit', 0), 1, 'no pop at 0') eq(H.popScale('overkill', 100) <= 1.12 + 1e-9, true, 'pop at most 12 %')

-- direction
local dx, dy = H.direction({ x = 10, y = 10 }, { x = 13, y = 9 })
eq(dx, 1, 'east') eq(dy, -1, 'north')
dx, dy = H.direction(nil, { x = 1, y = 1 })
eq(dx, 0, 'unknown player') eq(dy, 0, 'unknown player y')

-- the stops: a gap, an overkill cuts in, the option off
local st = H.newState()
local p = H.start(st, 1000, 'crit', { intensity = 60, from = { x = 1, y = 1 }, to = { x = 2, y = 1 } })
eq(p ~= nil, true, 'a crit stops') eq(p.dx, 1, 'toward the target')
eq(H.start(st, 1020, 'crit', { intensity = 60 }), nil, 'a second crit inside the gap is skipped')
eq(H.start(st, 1040, 'kill', { intensity = 60 }) ~= nil, true, 'the kill of the same blow cuts into the crit')
eq(H.start(st, 1050, 'kill', { intensity = 60 }), nil, 'a second kill inside the gap is skipped')
eq(H.start(st, 1060, 'overkill', { intensity = 60 }) ~= nil, true, 'an overkill cuts into the gap')
eq(H.start(st, 1070, 'kill', { intensity = 60 }), nil, 'a kill does not cut into an overkill')
eq(H.start(st, 1080, 'overkill', { intensity = 60 }), nil, 'nor another overkill')
eq(H.start(st, 1080 + H.GAP_MS, 'kill', { intensity = 60 }) ~= nil, true, 'after the gap')
eq(H.start(H.newState(), 0, 'kill', { enabled = false }), nil, 'option off')
eq(H.start(H.newState(), 0, 'nothing', {}), nil, 'unknown kind')

-- the nudge: full during the hold, eased back, then done
p = H.start(H.newState(), 0, 'overkill', { intensity = 100, from = { x = 5, y = 5 }, to = { x = 4, y = 6 } })
local x, y, done = H.offset(p, 10)
eq(x, -7, 'held west') eq(y, 7, 'held south') eq(done, false, 'not done')
x, y, done = H.offset(p, p.hold + H.EASE_MS / 2)
eq(x, -4, 'half way back') eq(y, 4, 'half way back y') eq(done, false, 'easing')
x, y, done = H.offset(p, p.hold + H.EASE_MS)
eq(x, 0, 'back') eq(y, 0, 'back y') eq(done, true, 'done')
x, y, done = H.offset(nil, 0)
eq(done, true, 'no plan: done')

-- the engine hold of base patch 0231, when the client has it
do
  local calls = {}
  local client = { holdCreatureAnimation = function(id, ms) calls[#calls + 1] = { id, ms }; return true end }
  eq(H.engineHold(client, 77, 45), true, 'the engine holds the creature')
  eq(#calls, 1, 'one call') eq(calls[1][1], 77, 'by creature id') eq(calls[1][2], 45, 'for the hold')
  eq(H.engineHold(client, 77, 45.7), true, 'ms floored') eq(calls[2][2], 45, 'whole ms')
  eq(H.engineHold({}, 77, 45), false, 'an older client: no engine hold, the Lua stop stays')
  eq(H.engineHold(nil, 77, 45), false, 'no client')
  eq(H.engineHold(client, 0, 45), false, 'no creature id 0') eq(H.engineHold(client, 77, 0), false, 'no zero hold')
  eq(#calls, 2, 'no call for a refused hold')
  local refuse = { holdCreatureAnimation = function() return false end }
  eq(H.engineHold(refuse, 5, 40), false, 'the engine refused (full table)')
  local broken = { holdCreatureAnimation = function() error('boom') end }
  eq(H.engineHold(broken, 5, 40), false, 'an error is caught')
end

-- the glue reads the option and never touches the game: no walk, no attack, no packet in the hit stop code
do
  local f = io.open(dir .. 'visualfx.lua'); local src = f:read('*a'); f:close()
  local a = src:find('-- ---------------------------------------------------------------- hit stop (O872)', 1, true)
  local b = a and src:find('-- ---------------------------------------------------------------- spell colour light', a, true)
  eq(a ~= nil and b ~= nil, true, 'the hit stop block is in visualfx.lua')
  local block = (a and b) and src:sub(a, b) or ''
  eq(block:find("optionValue('hitStop')", 1, true) ~= nil, true, 'the option is read')
  for _, bad in ipairs({ 'g_game.walk', 'g_game.attack', 'sendExtendedOpcode', 'g_game.talk', 'g_game.move' }) do
    eq(block:find(bad, 1, true), nil, 'the hit stop never calls ' .. bad)
  end
  eq(src:find("name == 'hitStopIntensity'", 1, true) ~= nil, true, 'onOption takes the slider')
  eq(src:find('function onKillStop', 1, true) ~= nil, true, 'game_killdissolve can ask for a kill stop')
  eq(block:find('HS.engineHold(g_client, creature:getId(), plan.hold)', 1, true) ~= nil, true, 'a crit asks the engine hold')
  eq(block:find('HS.engineHold(g_client, creatureId, hold)', 1, true) ~= nil, true, 'a kill asks the engine hold')
end

print(string.format('hitstop_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
