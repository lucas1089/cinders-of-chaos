-- Campaign waypoint window: pure parts (no client API), so campaignview_test.lua runs under plain Lua. The server's
-- payloads (campaign.lua, O965) become the lines the window shows. A text is {pattern, args...}: the window passes it to
-- tr(pattern, args...), so every pattern is a key of the client's pt-BR table (client_chaos_locale). Zone, act and city
-- names come from the world's data (already pt-BR) and are shown as they are.
--   list = {city, skip, rows = {{z, n, a, lo, hi, s, g, c}}} (g = 1: a zone of the post-campaign, O1052; c = 1: a city)

local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

CampaignView = {}
local V = CampaignView

V.MAX_TEXT = 48
V.MAX_ROWS = 120
V.COLOR_LOCKED = kit('text.muted', '#9b8c77')
V.COLOR_LOCKED_MAP = kit('text.secondary', '#b5a68e')   -- on the picture, over snow too
V.COLOR_HERE = kit('bar.xp', '#3fb8a8')
V.COLOR_BOSS = kit('danger.text', '#f07a66')
V.COLOR_CITY = kit('warning', '#e3c04f')
V.COLOR_OK = kit('success', '#5fb35a')
V.COLOR_ERROR = kit('danger.text', '#f07a66')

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

-- formats a text without tr() (tests, logs)
function V.plain(t)
  if type(t) ~= 'table' then return tostring(t or '') end
  if #t <= 1 then return tostring(t[1] or '') end
  local ok, s = pcall(string.format, t[1], (table.unpack or unpack)(t, 2))
  return ok and s or tostring(t[1])
end

-- ---------------------------------------------------------------- the world map (O1210)
-- map = {lv, here, acts = {{n, c = continent, g}}, zones = {{z, k = act number, lo, hi, b}}, cities = {{c, n}}}: the whole
-- world, no name of a zone (the names come with the rows of the list, for the open ones only). nil: a server from before.
-- -> model {entries, acts = {{key, text}}, open, total, lv, here}; an entry is one line of the list and one pin:
--   {id (what the server is asked), pin (place on the map), act (key of its act), name, open, city, lo, hi, boss, skip, here}
function V.build(map, list)
  map = type(map) == 'table' and map or {}
  local out = { entries = {}, acts = {}, open = 0, total = 0, lv = tonumber(map.lv), here = str(map.here) }
  local rows = type(list) == 'table' and type(list.rows) == 'table' and list.rows or {}
  local actOf, byZone, done = {}, {}, {}
  local function act(key, text)
    if not actOf[key] then
      actOf[key] = true
      out.acts[#out.acts + 1] = { key = key, text = text }
    end
    return key
  end
  local function add(e)
    if #out.entries >= V.MAX_ROWS then return end
    e.here = out.here ~= nil and e.pin == out.here
    out.entries[#out.entries + 1] = e
    if not e.city then
      out.total = out.total + 1
      if e.open then out.open = out.open + 1 end
    end
  end
  -- the way back to the city from a hunt's seal: a row with c = 1, no level, no instances; its id is city:ID
  for _, r in ipairs(rows) do
    local z = type(r) == 'table' and str(r.z) or nil
    if z and r.c == 1 then
      local text = str(r.a, '')
      add({ id = z, pin = z:match('^city:(.+)$') or z, act = act('city', text), name = str(r.n, z), open = true, city = true })
    elseif z then
      byZone[z] = r
    end
  end
  local function zone(z, key, r, lo, hi, boss)
    done[z] = true
    add({ id = z, pin = z, act = key, name = r and str(r.n, z) or nil, open = r ~= nil, lo = int(lo), hi = int(hi),
      boss = boss, skip = r ~= nil and r.s == 1 })
  end
  local acts = type(map.acts) == 'table' and map.acts or {}
  for _, m in ipairs(type(map.zones) == 'table' and map.zones or {}) do
    local z = type(m) == 'table' and str(m.z) or nil
    local a = z and acts[tonumber(m.k) or 0]
    if z and type(a) == 'table' and not done[z] then
      local text = str(a.n, '')
      zone(z, act('act:' .. text, text), byZone[z], m.lo, m.hi, m.b == 1)
    end
  end
  for _, r in ipairs(rows) do
    local z = type(r) == 'table' and r.c ~= 1 and str(r.z) or nil
    if z and not done[z] then
      local text = str(r.a, '')
      zone(z, act('act:' .. text, text), r, r.lo, r.hi, false)
    end
  end
  return out
end

-- the level filter: bands by key; 'mine' is the hunts whose band holds the character's level
V.BANDS = { { key = 'any' }, { key = 'mine' }, { key = '1', lo = 1, hi = 100 }, { key = '2', lo = 101, hi = 400 },
  { key = '3', lo = 401, hi = 1000 }, { key = '4', lo = 1001, hi = 2500 } }

function V.bandText(b)
  if b.key == 'any' then return { 'Any level' } end
  if b.key == 'mine' then return { 'My level' } end
  return { 'Levels %d-%d', b.lo, b.hi }
end

local function inBand(e, band, lv)
  if not band or band == 'any' or e.city then return true end
  for _, b in ipairs(V.BANDS) do
    if b.key == band then
      local lo, hi = b.lo or lv, b.hi or lv
      return not lo or (e.lo <= hi and math.max(e.lo, e.hi) >= lo)
    end
  end
  return true
end

-- does an entry pass the filters (an act key or nil, a band key or nil)
function V.passes(model, e, act, band)
  return (not act or e.act == act) and inBand(e, band, model.lv)
end

-- the lines of the list: {kind = 'act', text} before the first entry of each act, then {kind = 'entry', e}
function V.lines(model, act, band)
  local out, last = {}, nil
  local text = {}
  for _, a in ipairs(model.acts) do text[a.key] = a.text end
  for _, e in ipairs(model.entries) do
    if V.passes(model, e, act, band) then
      if e.act ~= last then
        out[#out + 1] = { kind = 'act', text = text[e.act] or '' }
        last = e.act
      end
      out[#out + 1] = { kind = 'entry', e = e }
    end
  end
  return out
end

function V.name(e)
  if e.name then return e.name, false end
  return 'Undiscovered', true      -- true: through tr()
end

-- the short level of a row or a pin: nil for a city
function V.short(e)
  if e.city then return nil end
  if e.hi > e.lo then return { 'Lv. %d-%d', e.lo, e.hi } end
  return { 'Lv. %d', e.lo }
end

-- what follows the level in a row
function V.mark(e)
  if e.here then return { 'You are here' } end
  if e.boss then return { 'Boss' } end
  return nil
end

function V.long(e)
  if e.city then return nil end
  if e.hi > e.lo then return { 'Levels %d-%d', e.lo, e.hi } end
  return { 'Level %d', e.lo }
end

function V.find(model, id)
  for _, e in ipairs(model.entries) do
    if e.id == id then return e end
  end
  return nil
end

-- the entry chosen when the window opens: the last open hunt that holds the character's level, else the open one that
-- starts nearest under it, else the first open one; never the place the character stands at
function V.default(model)
  local lv = model.lv or 0
  local holds, under, first
  for _, e in ipairs(model.entries) do
    if e.open and not e.here then
      first = first or e
      if not e.city then
        if e.lo <= lv and lv <= e.hi then holds = e end
        if e.lo <= lv and (not under or e.lo >= under.lo) then under = e end
      end
    end
  end
  local pick = holds or under or first
  return pick and pick.id or nil
end

-- letters with a space between them, for the names of the continents (one byte a letter: cp1252)
function V.spaced(s)
  return (tostring(s or ''):gsub('.', '%0 '):gsub('%s+$', ''))
end
V.CONTINENTS = { terra = 'Terra', ceu = 'Heaven', inferno = 'Inferno', confins = 'The Reaches' }

-- ---------------------------------------------------------------- the geometry of the map
-- the map picture (w x h) in a view (vw x vh) at a zoom z; pan = the left / top of the picture in the view
V.STEP, V.MAX_ZOOM = 1.25, 1.6

-- the zoom that shows the whole world
function V.fit(w, h, vw, vh)
  if vw <= 0 or vh <= 0 then return 0.5 end
  return math.min(vw / w, vh / h, 1)
end

function V.clampZoom(z, fit)
  return math.max(fit, math.min(math.max(V.MAX_ZOOM, fit), z))
end

-- one axis: a picture smaller than the view stands in the middle, a bigger one never leaves a gap at an edge
function V.clampPan(pan, size, view)
  if size <= view then return math.floor((view - size) / 2) end
  return math.floor(math.max(view - size, math.min(0, pan)))
end

-- the pan that keeps the map point under the view point c in place when the zoom goes from z0 to z1
function V.zoomPan(pan, z0, z1, c)
  return c - (c - pan) * z1 / z0
end

-- the pan that puts map coordinate p in the middle of the view
function V.centre(p, z, view)
  return view / 2 - p * z
end

-- how big a pin is drawn at a zoom, against its art (56 px)
function V.pinScale(z)
  return math.max(0.6, math.min(1, 0.35 + z * 0.65))
end

-- names that do not meet: items = {{x, y, r (pin radius), w, h, p = priority (smaller first)}} -> [i] = {x, y} or false.
-- Under the pin, else over it, right, left; a name over another pin or name is left out (its tooltip has it)
function V.labels(items, w, h, taken)
  local boxes, out, order = {}, {}, {}
  for i, it in ipairs(items) do
    boxes[i] = { it.x - it.r, it.y - it.r, it.x + it.r, it.y + it.r, own = i }
    order[i] = i
  end
  for _, b in ipairs(taken or {}) do boxes[#boxes + 1] = b end
  table.sort(order, function(a, b)
    if items[a].p ~= items[b].p then return items[a].p < items[b].p end
    return a < b
  end)
  local function free(x, y, it, i)
    if x < 0 or y < 0 or x + it.w > w or y + it.h > h then return false end
    for _, b in ipairs(boxes) do
      if b.own ~= i and x < b[3] and x + it.w > b[1] and y < b[4] and y + it.h > b[2] then return false end
    end
    return true
  end
  for _, i in ipairs(order) do
    local it = items[i]
    out[i] = false
    for _, c in ipairs({ { it.x - it.w / 2, it.y + it.r }, { it.x - it.w / 2, it.y - it.r - it.h },
      { it.x + it.r + 2, it.y - it.h / 2 }, { it.x - it.r - 2 - it.w, it.y - it.h / 2 } }) do
      local x, y = math.floor(c[1]), math.floor(c[2])
      if free(x, y, it, i) then
        out[i] = { x = x, y = y }
        boxes[#boxes + 1] = { x, y, x + it.w, y + it.h }
        break
      end
    end
    -- the chosen place always has its name: under its pin when nothing is free
    if not out[i] and it.p <= 0 then
      local x = math.floor(math.max(0, math.min(w - it.w, it.x - it.w / 2)))
      local y = math.floor(math.max(0, math.min(h - it.h, it.y + it.r)))
      out[i] = { x = x, y = y }
      boxes[#boxes + 1] = { x, y, x + it.w, y + it.h }
    end
  end
  return out
end

function V.skipLine(list)
  if type(list) == 'table' and list.skip == 1 then
    return { 'Your account finished the campaign: every act start is open.' }
  end
  return nil
end

-- the line over an empty list: nothing passes the filters, or no hunt is known at all
function V.emptyLine(model, lines)
  if #lines > 0 then return nil end
  if #model.entries > 0 then return { 'No destination passes these filters.' } end
  return { 'No waypoint is open yet. Walk into the start area of a zone to open its waypoint.' }
end

-- a server answer {text, ok} -> text, colour
function V.message(data)
  if type(data) ~= 'table' or type(data.text) ~= 'string' then return nil end
  return data.text:sub(1, 160), data.ok and V.COLOR_OK or V.COLOR_ERROR
end

-- the instance picker (phase 2): inst = {z, n, rows = {{c, n, cap, lv, here}}} -> title text and rows
--   {c, name = text, crowd = text, colour, here}; c is the copy number (instance c + 1 on screen)
V.CROWD = { low = 'low', medium = 'medium', high = 'high' }
V.CROWD_TEXT = { low = 'Few players', medium = 'Some players', high = 'Many players' }
V.COLOR_LOW = kit('success', '#5fb35a')
V.COLOR_MEDIUM = kit('accent', '#ec8233')
V.COLOR_HIGH = kit('danger.text', '#f07a66')
V.MAX_INSTANCES = 16

function V.instanceTitle(inst)
  local name = type(inst) == 'table' and str(inst.n) or nil
  if name then return { 'Instances of %s', name } end
  return { 'Instances' }
end

function V.instanceRows(inst)
  local out = {}
  local rows = type(inst) == 'table' and type(inst.rows) == 'table' and inst.rows or {}
  for _, r in ipairs(rows) do
    if #out >= V.MAX_INSTANCES then break end
    if type(r) == 'table' and tonumber(r.c) then
      local lv = V.CROWD[r.lv] or 'high'
      local colour = lv == 'low' and V.COLOR_LOW or lv == 'medium' and V.COLOR_MEDIUM or V.COLOR_HIGH
      out[#out + 1] = { c = int(r.c), name = { 'Instance %d', int(r.c) + 1 },
        crowd = { '%s (%d of %d)', V.CROWD_TEXT[lv], int(r.n), int(r.cap) }, colour = colour, here = r.here == true, level = lv }
    end
  end
  return out
end

-- the instance combo of the bottom bar: the automatic choice first (the least full one), then each open instance
--   {{text, c}}; c nil: automatic
function V.instanceOptions(inst)
  local out = { { text = { 'Automatic (fewest players)' } } }
  for _, r in ipairs(V.instanceRows(inst)) do
    if not r.here then out[#out + 1] = { text = { '%d: %s', r.c + 1, V.CROWD_TEXT[r.level] }, c = r.c } end
  end
  return out
end
