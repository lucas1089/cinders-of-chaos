-- Run from the repository root: luajit client/overlay/modules/game_chaosguard/playcheck_test.lua (and lua5.3)
dofile('client/overlay/modules/game_chaosguard/playcheck.lua')
local n = 0
local function eq(a, b, m)
  n = n + 1
  if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end
end

-- the hello's fields
local f = PlayCheck.helloFields('android', 'h=1;v=clean;w=clean;p=none')
eq(f.platform, 'android', 'android')
eq(f.release, true, 'release build')
eq(f.guard, 'h=1;v=clean;w=clean;p=none', 'guard signal')
eq(PlayCheck.helloFields('Windows', 'h=0;v=clean').release, false, 'dev build')
eq(PlayCheck.helloFields('Windows', 'h=0;v=clean').platform, 'windows', 'windows')
eq(PlayCheck.helloFields('linux', nil).release, false, 'old exe: no guard signal')
eq(PlayCheck.helloFields(nil, nil).platform, '', 'unknown os')
eq(#PlayCheck.helloFields('linux', string.rep('x', 500)).guard, 120, 'guard signal capped')

-- nonces
eq(PlayCheck.validNonce(string.rep('aZ0-_', 9)), true, 'a nonce')
eq(PlayCheck.validNonce('short'), false, 'too short')
eq(PlayCheck.validNonce(string.rep('a', 501)), false, 'too long')
eq(PlayCheck.validNonce(string.rep('a', 20) .. '/'), false, 'not URL-safe')
eq(PlayCheck.validNonce(nil), false, 'nil')

-- the Java status line
local s, v = PlayCheck.parseStatus('pending\t')
eq(s, 'pending', 'pending')
s, v = PlayCheck.parseStatus('ok\t' .. string.rep('t', 40))
eq(s, 'ok', 'ok')
eq(#v, 40, 'token')
eq(PlayCheck.parseStatus(''), 'unavailable', 'off Android')
eq(PlayCheck.parseStatus(nil), 'unavailable', 'nil')
eq(PlayCheck.parseStatus('unavailable\tno library'), 'unavailable', 'no library')
eq(PlayCheck.parseStatus('weird'), 'error', 'unknown state')

-- the answer to the server
eq(PlayCheck.answer('pending', ''), nil, 'still pending')
local a = PlayCheck.answer('ok', string.rep('t', 40))
eq(a.action, 'integrity', 'action')
eq(a.data.state, 'ok', 'ok state')
eq(#a.data.token, 40, 'token sent unread')
eq(PlayCheck.answer('ok', 'short').data.error, 'bad token', 'short token')
eq(PlayCheck.answer('ok', string.rep('t', 6001)).data.state, 'error', 'too long token')
eq(PlayCheck.answer('unavailable', '').data.state, 'unavailable', 'unavailable')
eq(PlayCheck.answer('error', string.rep('e', 200)).data.error:len(), 80, 'error capped')

-- the verdict
eq(PlayCheck.refused({ result = 'refused' }), true, 'refused')
eq(PlayCheck.refused({ result = 'ok' }), false, 'ok')
eq(PlayCheck.refused(nil), false, 'nil')
print('playcheck_test: ' .. n .. ' checks OK')
