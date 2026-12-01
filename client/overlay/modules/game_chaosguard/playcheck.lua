-- Play Integrity, the client's part (no client API; playcheck_test.lua; O828). The server (playintegrity.lua) sends a
-- nonce on the guard opcode after the hello of an Android release build; the client asks Google Play for a token
-- through g_resources.playIntegrity (base patch 0229, PlayIntegrity.java) and sends it back unread. The server decides;
-- the client only shows the message when the server says the device was refused.
PlayCheck = {}

PlayCheck.POLL_MS = 500
PlayCheck.MAX_POLLS = 60 -- 30 s, the server's tokenTimeout
PlayCheck.MAX_TOKEN = 6000

-- the hello's extra fields: platform ("android", "windows", "linux", "") and release (CHAOS_HARDEN_RUNTIME, base patch
-- 0225: the guard signal starts with "h=1"), and the guard signal itself (verdict and lock steps, no path or name)
function PlayCheck.helloFields(os_, guard)
  local platform = type(os_) == 'string' and os_:lower() or ''
  if platform:find('android', 1, true) then
    platform = 'android'
  elseif platform:find('windows', 1, true) then
    platform = 'windows'
  elseif platform:find('linux', 1, true) then
    platform = 'linux'
  else
    platform = ''
  end
  local g = type(guard) == 'string' and guard:sub(1, 120) or ''
  return { platform = platform, release = g:sub(1, 4) == 'h=1;', guard = g }
end

-- a nonce from the server: URL-safe base64, 16 to 500 characters (what Google takes)
function PlayCheck.validNonce(n)
  return type(n) == 'string' and #n >= 16 and #n <= 500 and n:find('^[%w%-_]+$') ~= nil
end

-- the Java status line "state<TAB>value": state pending | ok | unavailable | error; returns state, value
function PlayCheck.parseStatus(s)
  if type(s) ~= 'string' or s == '' then
    return 'unavailable', ''
  end
  local state, value = s:match('^(%a+)\t?(.*)$')
  if state == 'pending' or state == 'ok' or state == 'unavailable' or state == 'error' then
    return state, value or ''
  end
  return 'error', 'bad status'
end

-- the answer to the server, or nil while still pending
function PlayCheck.answer(state, value)
  if state == 'pending' then
    return nil
  end
  if state == 'ok' then
    if type(value) ~= 'string' or #value < 20 or #value > PlayCheck.MAX_TOKEN then
      return { action = 'integrity', data = { state = 'error', error = 'bad token' } }
    end
    return { action = 'integrity', data = { state = 'ok', token = value } }
  end
  if state == 'unavailable' then
    return { action = 'integrity', data = { state = 'unavailable' } }
  end
  return { action = 'integrity', data = { state = 'error', error = tostring(value or ''):sub(1, 80) } }
end

-- the server's verdict: true when the device was refused (the message is shown, the server logs the player out)
function PlayCheck.refused(data)
  return type(data) == 'table' and data.result == 'refused'
end
