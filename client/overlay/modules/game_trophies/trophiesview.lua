-- Boss trophies tab (O932): pure parts (no client API), so trophiesview_test.lua runs under plain Lua. Every text is
-- {pattern, args...}: the tab passes it to tr(pattern, args...), so each pattern is a key of the client's pt-BR table
-- (client_chaos_locale). The server (trophies.lua) sends:
--   state {rows = [{b, boss, kills, shown, counts = {n per grade}, ids = {id per grade}, look, price = {gold per grade}}],
--          grades, copies, gold, won, fused}
--   result {ok, text}

TrophiesView = {}
local V = TrophiesView

V.MAX_TEXT = 48
V.OK = '#5fb35a'
V.BAD = '#f07a66'
V.DIM = '#9b8c77'
V.GRADES = { 'Bronze', 'Silver', 'Gold' }

local function int(v)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return 0 end
  return math.max(0, math.floor(v))
end

local function tbl(v)
  return type(v) == 'table' and v or {}
end

local function str(v, max)
  if type(v) ~= 'string' then return '' end
  max = max or V.MAX_TEXT
  if #v > max then return v:sub(1, max) end
  return v
end

function V.plain(t)
  if type(t) ~= 'table' then return tostring(t or '') end
  if #t <= 1 then return tostring(t[1] or '') end
  local ok, s = pcall(string.format, t[1], (table.unpack or unpack)(t, 2))
  return ok and s or tostring(t[1])
end

function V.copies(state)
  local c = int(tbl(state).copies)
  return c > 0 and c or 3
end

-- the rows, cleaned: {{b, boss, kills, shown, counts, ids, price, look}}; at most 40
function V.rows(state)
  local out = {}
  local n = #V.GRADES
  for _, r in ipairs(tbl(tbl(state).rows)) do
    if type(r) == 'table' and int(r.b) > 0 and #out < 40 then
      local counts, ids, price = {}, {}, {}
      for g = 1, n do
        counts[g] = int(tbl(r.counts)[g])
        ids[g] = int(tbl(r.ids)[g])
        price[g] = int(tbl(r.price)[g])
      end
      local shown = int(r.shown)
      if shown > n then shown = n end
      out[#out + 1] = { b = int(r.b), boss = str(r.boss), kills = int(r.kills), shown = shown, counts = counts,
        ids = ids, price = price, look = int(r.look) }
    end
  end
  return out
end

function V.nameLine(row)
  if not row then return { '' } end
  if row.kills == 1 then return { '%s - slain once', row.boss } end
  return { '%s - slain %d times', row.boss, row.kills }
end

function V.countsLine(row)
  if not row then return { '' } end
  return { 'Bronze %d / Silver %d / Gold %d', row.counts[1] or 0, row.counts[2] or 0, row.counts[3] or 0 }
end

function V.shownLine(row)
  if not row or row.shown < 1 then return { 'Hideout: no grade yet' }, V.DIM end
  return { 'Hideout: %s', V.GRADES[row.shown] }, V.OK
end

-- the grade to fuse: the lowest with enough copies that is not the top
function V.fusePick(row, copies)
  if not row then return nil end
  for g = 1, #V.GRADES - 1 do
    if (row.counts[g] or 0) >= copies then return g end
  end
  return nil
end

function V.fuseLabel(row, copies)
  local g = V.fusePick(row, copies)
  if not g then return { 'Fuse %d', copies } end
  return { 'Fuse %d %s (%d gold)', copies, V.GRADES[g], row.price[g] or 0 }
end

-- the grade to give: the highest held above the one the hideout shows
function V.dedicatePick(row)
  if not row then return nil end
  for g = #V.GRADES, 1, -1 do
    if (row.counts[g] or 0) > 0 and g > row.shown then return g end
  end
  return nil
end

function V.dedicateLabel(row)
  local g = V.dedicatePick(row)
  if not g then return { 'Give to hideout' } end
  return { 'Give %s to hideout', V.GRADES[g] }
end

function V.payload(row, g)
  return { id = row and g and row.ids[g] or 0 }
end

function V.totals(state)
  state = tbl(state)
  return { 'Trophies won: %d - fusions: %d', int(state.won), int(state.fused) }
end

function V.emptyLine(state, rows)
  if not state then return { 'Loading...' } end
  if #rows == 0 then return { 'Slay a boss of the hideout trophies: its first kill gives a Bronze trophy.' } end
  return { '' }
end

function V.result(d)
  d = tbl(d)
  return { '%s', str(d.text, 200) }, d.ok and V.OK or V.BAD
end
