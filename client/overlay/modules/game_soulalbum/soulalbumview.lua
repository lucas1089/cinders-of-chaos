-- Soul Album window: pure parts (no client API), so soulalbumview_test.lua runs under plain Lua. The server's payloads
-- (soulalbum.lua, O930) become the lines the window shows. A text is {pattern, args...}: the window passes it to
-- tr(pattern, args...), so every pattern is a key of the client's pt-BR table (client_chaos_locale).
--   album = {pages = {{k, c, cat, d, h, t, f}}, filled, bonus = {{cat, c, p}}, dust, prices, gain = {souls, cards},
--            titles = {{pages, text, held}}, maxFamily, perPage}
--   page  = {k, c, d, slots = {{k, n, l, s, st, b, p}}}

local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

SoulAlbumView = {}
local V = SoulAlbumView

V.MAX_TEXT = 48
V.COLOR_FULL = kit('success', '#5fb35a')
V.COLOR_PART = kit('text.secondary', '#b5a68e')
V.COLOR_NONE = kit('text.muted', '#9b8c77')
V.COLOR_ERROR = kit('danger.text', '#f07a66')
-- the Bestiary's bands (bestiary_config.lua difficulties): the key the server sends -> the name tr() reads
V.BANDS = { harmless = 'Harmless', easy = 'Easy', medium = 'Medium', hard = 'Hard', challenging = 'Challenging',
  deadly = 'Deadly' }

local function int(v)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return 0 end
  return math.max(0, math.floor(v))
end

local function str(v, fallback)
  if type(v) ~= 'string' or v == '' then return fallback end
  if #v > V.MAX_TEXT then return v:sub(1, V.MAX_TEXT) end
  return v
end

local function list(v)
  return type(v) == 'table' and v or {}
end

-- formats a text without tr() (tests, logs)
function V.plain(t)
  if type(t) ~= 'table' then return tostring(t or '') end
  if #t <= 1 then return tostring(t[1] or '') end
  local ok, s = pcall(string.format, t[1], (table.unpack or unpack)(t, 2))
  return ok and s or tostring(t[1])
end

function V.band(key)
  return V.BANDS[key] or 'Other'
end

-- the left list: one row a page, {key, family, band, progress, color, full}
function V.pageRows(album)
  local rows = {}
  for _, p in ipairs(list(type(album) == 'table' and album.pages)) do
    if type(p) == 'table' and type(p.k) == 'string' then
      local have, total = int(p.h), math.max(1, int(p.t))
      local full = p.f == true or p.f == 1 or have >= total
      rows[#rows + 1] = { key = p.k:sub(1, V.MAX_TEXT), family = str(p.c, '?'), band = V.band(p.d),
        progress = { '%d / %d', math.min(have, total), total },
        color = full and V.COLOR_FULL or (have > 0 and V.COLOR_PART or V.COLOR_NONE), full = full }
    end
  end
  return rows
end

-- the slots of a page: {key, name (a text), look, souls (a text), stage, canBuy, buy (a text), tip}
function V.slotRows(page)
  local rows = {}
  for _, s in ipairs(list(type(page) == 'table' and page.slots)) do
    if type(s) == 'table' then
      local souls, stage = int(s.s), int(s.st)
      local name = stage > 0 and str(s.n, nil) or nil
      local row = { key = str(s.k, ''), name = name and { '%s', name } or { 'Unknown monster' },
        look = stage > 0 and int(s.l) or 0, stage = stage, held = souls > 0, canBuy = s.b == 1 or s.b == true }
      if souls == 0 then
        row.souls = { 'No soul' }
      elseif souls == 1 then
        row.souls = { '1 soul' }
      else
        row.souls = { '%d souls', souls }
      end
      row.buy = { 'Buy (%d dust)', int(s.p) }
      if souls > 0 then
        row.tip = { 'You hold this soul.' }
      elseif stage < 2 then
        row.tip = { 'Study it in the Bestiary to buy its soul.' }
      elseif not row.canBuy then
        row.tip = { 'Not enough Soul Dust.' }
      end
      rows[#rows + 1] = row
    end
  end
  return rows
end

function V.pageTitle(page)
  if type(page) ~= 'table' then return { '' } end
  return { '%s - %s', str(page.c, '?'), V.band(page.d) }
end

function V.dustLine(album)
  return { 'Soul Dust: %d', int(type(album) == 'table' and album.dust) }
end

-- what "Recycle duplicates" gives: souls only, or souls and cards
function V.recycleGain(album, withCards)
  local g = type(album) == 'table' and type(album.gain) == 'table' and album.gain or {}
  return int(g.souls) + (withCards and int(g.cards) or 0)
end

function V.recycleLine(album, withCards)
  local n = V.recycleGain(album, withCards)
  if n <= 0 then return { 'No duplicates to recycle' } end
  return { 'Recycle duplicates: +%d dust', n }
end

-- the bonus lines: {'%s: +%d%% damage', family, percent}
function V.bonusLines(album)
  local out = {}
  for _, b in ipairs(list(type(album) == 'table' and album.bonus)) do
    if type(b) == 'table' and int(b.p) > 0 then
      out[#out + 1] = { '%s: +%d%% damage', str(b.c, '?'), int(b.p) }
    end
  end
  return out
end

function V.titleLine(album)
  local filled = int(type(album) == 'table' and album.filled)
  for _, t in ipairs(list(type(album) == 'table' and album.titles)) do
    if type(t) == 'table' and int(t.pages) > filled then
      return { 'Next title: %s at %d pages (%d now)', str(t.text, '?'), int(t.pages), filled }
    end
  end
  return { 'Every album title held (%d pages)', filled }
end

function V.filledLine(album)
  local a = type(album) == 'table' and album or {}
  return { '%d pages filled - +%d%% a page, at most +%d%% a family', int(a.filled), int(a.perPage), int(a.maxFamily) }
end
