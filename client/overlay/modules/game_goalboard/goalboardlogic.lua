-- Goal Board, the pure part (O876; server goalboard.lua, extended opcode 128). No engine calls: goalboardlogic_test.lua runs it.
-- The server sends the rows in the player's language already (title, why); this file checks them, clamps the numbers and works
-- out the bar and the count text.
GoalBoardLogic = {}
local L = GoalBoardLogic

L.OPCODE = 128
L.MAX_ROWS = 5
-- tokens of client/tools/gen_ui_kit.py (UI revamp batch 5); no rarity colour, those mark items only:
-- danger.text, warning, tint.veiled, info, success, text.secondary, text.primary
L.KIND_COLORS = { uber = '#f07a66', pinnacle = '#e3c04f', greater = '#b48cff', waystone = '#5c93d9', sets = '#5fb35a',
  unlock = '#b5a68e', level = '#f0e4d0' }

local function num(v, d)
  v = tonumber(v)
  if v == nil or v ~= v or v == math.huge or v == -math.huge then return d or 0 end
  return v
end

local function str(v, n)
  if type(v) ~= 'string' then return '' end
  if #v > n then return v:sub(1, n) end
  return v
end

-- one row from the server -> {key, kind, title, why, cur, max, pct, count, color, where} or nil
function L.row(r)
  if type(r) ~= 'table' or type(r.title) ~= 'string' or r.title == '' then return nil end
  local mx = math.max(1, math.floor(num(r.max, 1)))
  local cur = math.max(0, math.min(mx, math.floor(num(r.cur, 0))))
  local kind = type(r.kind) == 'string' and r.kind or 'level'
  return { key = str(r.key, 40), kind = kind, title = str(r.title, 120), why = str(r.why, 160), cur = cur, max = mx,
    pct = math.floor(cur * 100 / mx), count = string.format('%d / %d', cur, mx), color = L.KIND_COLORS[kind] or '#b5a68e',
    where = type(r.where) == 'string' and r.where ~= '' and str(r.where, 40) or nil }
end

-- the board message -> {title, rows, none}
function L.board(data)
  local out = { title = '', rows = {}, none = nil }
  if type(data) ~= 'table' then return out end
  out.title = str(data.title, 60)
  for _, r in ipairs(type(data.rows) == 'table' and data.rows or {}) do
    local row = L.row(r)
    if row then out.rows[#out.rows + 1] = row end
    if #out.rows >= L.MAX_ROWS then break end
  end
  if #out.rows == 0 then
    out.none = type(data.none) == 'string' and data.none or ''
  end
  return out
end

-- the request the client sends
function L.request(action)
  if action ~= 'open' and action ~= 'refresh' then return nil end
  return { action = action, data = {} }
end

return L
