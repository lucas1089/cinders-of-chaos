-- Fight board (O928), the rules without client API (fightboardlogic_test.lua runs them under LuaJIT and Lua 5.3).
-- The server (fightboard.lua) sends a board at most once a second while a raid, world boss or guild boss fight runs:
--   board {k, t, total, top = {{n, d, s, h?}}, me = {r, d, s, h?}?, heal?, of}   s: share in tenths of a percent
FightBoardLogic = {}
local L = FightBoardLogic

L.MAX_ROWS = 8          -- rows the panel has (the server sends at most cfg.top)
L.NAME_MAX = 30
L.STALE_MS = 15000      -- no board for this long (the server sends a quiet one every 10 s): the panel hides

local function num(v)
  v = tonumber(v) or 0
  if v ~= v or v < 0 or v == math.huge then return 0 end
  return math.floor(v)
end

local function name(v)
  if type(v) ~= 'string' then return '?' end
  v = v:gsub('[%c]', '')
  if #v > L.NAME_MAX then v = v:sub(1, L.NAME_MAX) end
  return v
end

local function row(r)
  if type(r) ~= 'table' then return nil end
  return { n = name(r.n), d = num(r.d), s = math.min(1000, num(r.s)), h = r.h ~= nil and num(r.h) or nil }
end

-- a board from the server, cleaned (the server's table is data); nil when it is not one
function L.clean(b)
  if type(b) ~= 'table' or type(b.k) ~= 'string' or b.k == '' then return nil end
  local out = { k = b.k:sub(1, 64), t = name(b.t), total = num(b.total), of = num(b.of), heal = b.heal == 1 or b.heal == true,
    top = {} }
  for i, r in ipairs(type(b.top) == 'table' and b.top or {}) do
    if i > L.MAX_ROWS then break end
    local c = row(r)
    if c then out.top[#out.top + 1] = c end
  end
  if type(b.me) == 'table' then
    out.me = row(b.me)
    out.me.r = math.max(1, num(b.me.r))
  end
  return out
end

-- "12.5%" (pt-BR "12,5%" through ChaosLocale when it is loaded)
local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end
function L.shareText(s)
  s = num(s)
  return lnum(string.format('%d.%d%%', math.floor(s / 10), s % 10))
end

-- the bar of a row: its damage against the top row's (the leader's bar is full)
function L.barFrac(d, top)
  top = num(top)
  if top <= 0 then return 0 end
  return math.max(0, math.min(1, num(d) / top))
end

-- is the viewer in the rows shown? (then its own line under them is not needed)
function L.meShown(b)
  return b.me ~= nil and b.me.r <= #b.top
end

-- the line of the viewer under the rows: "#12  1.2M  (3.4%)"; short(n) formats a number (DpsMath.short)
function L.meLine(b, short)
  if not b.me then return nil end
  local text = string.format('#%d  %s  (%s)', b.me.r, short(b.me.d), L.shareText(b.me.s))
  if b.heal and (b.me.h or 0) > 0 then text = text .. '  +' .. short(b.me.h) end
  return text
end

-- the value at the right of a row: "1.2M 34.5%" and the healing when the fight counts it
function L.valueText(r, heal, short)
  local text = short(r.d) .. '  ' .. L.shareText(r.s)
  if heal and (r.h or 0) > 0 then text = text .. '  +' .. short(r.h) end
  return text
end

-- settings (g_settings node chaosFightBoard): on = show the board in boss fights
L.DEFAULTS = { on = true }
function L.sanitize(node)
  local out = { on = true }
  if type(node) == 'table' and (node.on == false or node.on == 'false') then out.on = false end
  return out
end
