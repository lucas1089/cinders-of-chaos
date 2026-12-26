-- Rarity Forge page (O931): pure parts (no client API), so rarityforgeview_test.lua runs under plain Lua. Every text is
-- {pattern, args...}: the page passes it to tr(pattern, args...), so each pattern is a key of the client's pt-BR table
-- (client_chaos_locale). The server (rarityforge.lua) sends:
--   state {rows = [{s, n, c, r, rn, to, g, fl, et, ec, eh, ch, left, cert, dv, ok, why, tk}], gold, level, minLevel,
--          chance, n, made, divine}
--   result {ok, text}
-- The chance and the pity shown here are the server's own numbers; the page only shows them.

RarityForgeView = {}
local V = RarityForgeView

V.MAX_TEXT = 64
V.OK = '#5fb35a'   -- kit tokens: success
V.BAD = '#f07a66'  -- error
V.DIM = '#9b8c77'  -- muted
V.GOLD = '#e0b04a' -- accent

local function int(v)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return 0 end
  return math.max(0, math.floor(v))
end

local function num(v)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return 0 end
  return v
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

-- the rows of a state message, cleaned: {{slot, name, cid, rarity, from, to, gold, floor, tier, need, have, chance,
-- left, certain, divine, ok, why, tokens}}; at most 10 (the worn slots)
function V.rows(state)
  local out = {}
  for _, r in ipairs(tbl(tbl(state).rows)) do
    if type(r) == 'table' and int(r.s) >= 1 and int(r.s) <= 10 and #out < 10 then
      local ch = num(r.ch)
      if ch < 0 then ch = 0 elseif ch > 1 then ch = 1 end
      out[#out + 1] = {
        slot = int(r.s), name = str(r.n), cid = int(r.c), rarity = int(r.r), from = str(r.rn, 24),
        to = r.to and str(r.to, 24) or nil, gold = int(r.g), floor = r.fl == 1, tier = str(r.et, 16),
        need = int(r.ec), have = int(r.eh), chance = ch, left = int(r.left), certain = r.cert == 1,
        divine = r.dv == 1, ok = r.ok == 1, why = r.why and str(r.why, 120) or nil,
        tokens = r.tk and int(r.tk) or nil,
      }
    end
  end
  return out
end

function V.rowOf(rows, slot)
  for _, r in ipairs(tbl(rows)) do
    if r.slot == slot then return r end
  end
  return nil
end

-- the line of a row in the list
function V.rowLine(row)
  if not row then return { '' } end
  if not row.to then return { '%s: %s (top rarity)', row.name, row.from } end
  return { '%s: %s -> %s', row.name, row.from, row.to }
end

function V.stepLine(row)
  if not row or not row.to then return { 'This item is already Divine.' } end
  return { '%s -> %s', row.from, row.to }
end

function V.goldLine(row)
  if not row or not row.to then return { '' } end
  if row.floor then return { 'Gold: %d (raised to what an NPC pays more for the result)', row.gold } end
  return { 'Gold: %d', row.gold }
end

-- {line, color}: green when the backpack holds enough
function V.essenceLine(row)
  if not row or not row.to then return { '' }, V.DIM end
  return { 'Essences: %d / %d %s', math.min(row.have, row.need), row.need, row.tier },
    row.have >= row.need and V.OK or V.BAD
end

-- the chance of this try, as the server rolls it: a whole percent unless it is under 1%
function V.percent(chance)
  chance = num(chance)
  local p = chance * 100
  if p > 0 and p < 1 then return 1 end
  return math.floor(p + 0.5)
end

function V.chanceLine(row)
  if not row or not row.to then return { '' }, V.DIM end
  if not row.divine or row.certain or row.chance >= 1 then return { 'Success: certain' }, V.OK end
  return { 'Success: %d%%', V.percent(row.chance) }, V.GOLD
end

function V.pityLine(row)
  if not row or not row.divine then return { '' } end
  if row.certain then return { 'This try is certain: the pity is full.' } end
  if row.left > 0 then return { 'A failed try keeps the item and raises the next chance. Certain in at most %d tries.', row.left } end
  return { 'A failed try keeps the item and raises the next chance.' }
end

-- the token road of the Conquest refinement (up to Legendary), shown next to the gold road
function V.tokenLine(row)
  if not row or not row.to or row.divine or not row.tokens or row.tokens <= 0 then return { '' } end
  return { 'Or %d Conquest Tokens at the Conquest refinement.', row.tokens }
end

-- {line, color} of the row's state: ready, or the server's reason
function V.statusLine(row)
  if not row then return { 'Wear a piece of rolled gear to forge it.' }, V.DIM end
  if row.ok then return { 'Ready to forge.' }, V.OK end
  if row.why then return { '%s', row.why }, V.BAD end
  return { '' }, V.DIM
end

function V.canForge(row)
  return row ~= nil and row.ok and row.to ~= nil
end

function V.totals(state)
  state = tbl(state)
  return { 'Steps forged: %d - Divine steps won: %d', int(state.made), int(state.divine) }
end

-- the Divine rule in words, from the server's numbers
function V.divineRule(state)
  state = tbl(state)
  local n = int(state.n)
  local pct = V.percent(state.chance)
  if n > 0 then
    return { 'Divine: %d%% a try, higher after each miss, certain by try %d at the latest.', pct, n }
  end
  return { 'Divine: %d%% a try.', pct }
end

-- the slot and the item the player saw in it: client id, rarity id, gold price. The slot may hold another item by now
function V.payload(row)
  if not row then return { slot = 0 } end
  return { slot = row.slot, c = row.cid, r = row.rarity, g = row.gold }
end

-- {text, color} of a result message
function V.result(d)
  d = tbl(d)
  return { '%s', str(d.text, 200) }, d.ok and V.OK or V.BAD
end
