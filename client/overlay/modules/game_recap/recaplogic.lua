-- Session recap on reconnect (O889), the pure part of game_recap (recap.lua shows it; recaplogic_test.lua). At the
-- hello the server (data/scripts/chaos/session_recap.lua, extended opcode 177) sends once:
--   recap {s = seconds hunted, xp, loot, profit, kills, top = {name, n}, drop, at = when the session ended (unix),
--          away = seconds away, notes = [text]}   (the session fields are missing when only notes came)
-- This file turns it into rows (an id the window names, and a value already written for the language). No engine calls.
-- Lua 5.1 / LuaJIT and Lua 5.3.
RecapLogic = {}
local L = RecapLogic

L.OPCODE = 177
L.OPTION = 'sessionRecap'     -- Options > Interface "Session recap at login" (base patch 0234)
L.MAX_NOTES = 4

function L.hello(on)
  return { action = 'hello', data = { on = on and 1 or 0 } }
end

function L.isOn(value)
  return not (value == false or value == 0 or value == '0' or value == 'false')
end

local function num(v)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return nil end
  return math.floor(v)
end

-- seconds -> "2h 05m", "12m", "45s"
function L.duration(s)
  s = math.max(0, num(s) or 0)
  if s >= 86400 then
    return string.format('%dd %02dh', math.floor(s / 86400), math.floor(s % 86400 / 3600))
  elseif s >= 3600 then
    return string.format('%dh %02dm', math.floor(s / 3600), math.floor(s % 3600 / 60))
  elseif s >= 60 then
    return string.format('%dm', math.floor(s / 60))
  end
  return string.format('%ds', s)
end

-- the message read: nil when there is nothing to show
function L.parse(data)
  if type(data) ~= 'table' then return nil end
  local out = { notes = {} }
  out.s, out.xp, out.loot, out.profit, out.kills = num(data.s), num(data.xp), num(data.loot), num(data.profit), num(data.kills)
  out.away = num(data.away)
  if type(data.top) == 'table' and type(data.top[1]) == 'string' and data.top[1] ~= '' then
    out.top = { name = data.top[1], n = num(data.top[2]) or 0 }
  end
  if type(data.drop) == 'string' and data.drop ~= '' then out.drop = data.drop end
  for _, n in ipairs(type(data.notes) == 'table' and data.notes or {}) do
    if type(n) == 'string' and n ~= '' and #out.notes < L.MAX_NOTES then out.notes[#out.notes + 1] = n:sub(1, 160) end
  end
  out.session = out.s ~= nil and out.s > 0
  if not out.session and #out.notes == 0 then return nil end
  return out
end

-- the rows of the session: {id, value}; fmt.int(n) writes a number for the language, fmt.duration(s) a time
function L.rows(r, fmt)
  fmt = fmt or {}
  local int = fmt.int or tostring
  local dur = fmt.duration or L.duration
  local out = {}
  if not r or not r.session then return out end
  out[#out + 1] = { id = 'time', value = dur(r.s) }
  if r.xp then out[#out + 1] = { id = 'xp', value = int(r.xp) } end
  if r.loot then out[#out + 1] = { id = 'loot', value = int(r.loot) } end
  if r.profit then out[#out + 1] = { id = 'profit', value = int(r.profit), loss = r.profit < 0 } end
  if r.kills then out[#out + 1] = { id = 'kills', value = int(r.kills) } end
  if r.top then out[#out + 1] = { id = 'top', value = r.top.name .. ' x' .. int(r.top.n) } end
  if r.drop then out[#out + 1] = { id = 'drop', value = r.drop } end
  return out
end

-- an hour of hunting earns this much an hour (nil under a minute)
function L.perHour(value, seconds)
  value, seconds = num(value), num(seconds)
  if not value or not seconds or seconds < 60 then return nil end
  return math.floor(value * 3600 / seconds + 0.5)
end

return L
