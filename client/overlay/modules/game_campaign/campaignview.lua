-- Campaign waypoint window: pure parts (no client API), so campaignview_test.lua runs under plain Lua. The server's
-- payloads (campaign.lua, O965) become the lines the window shows. A text is {pattern, args...}: the window passes it to
-- tr(pattern, args...), so every pattern is a key of the client's pt-BR table (client_chaos_locale). Zone, act and city
-- names come from the world's data (already pt-BR) and are shown as they are.
--   list = {city, skip, rows = {{z, n, a, lo, hi, s, g}}} (g = 1: a zone of the post-campaign, O1052)

local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

CampaignView = {}
local V = CampaignView

V.MAX_TEXT = 48
V.MAX_ROWS = 120
V.COLOR_ACT = kit('text.secondary', '#b5a68e')
V.COLOR_SKIP = kit('accent', '#ec8233')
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

function V.title(list)
  local city = type(list) == 'table' and str(list.city) or nil
  if city then return { 'Waypoints of %s', city } end
  return { 'Waypoints' }
end

-- O1052 (owner 2026-12-17): the waypoints in two tabs, the campaign's acts (The Journey) and the hunts of the
-- post-campaign (The Reaches, rows with g = 1)
V.TABS = { { key = 'journey', text = 'The Journey' }, { key = 'reaches', text = 'The Reaches' } }

local function groupOf(r)
  return r.g == 1 and 'reaches' or 'journey'
end

-- the tabs the list fills: {{key, text, count}} of the groups with at least one row (an empty list: the journey only)
function V.tabs(list)
  local n = { journey = 0, reaches = 0 }
  local rows = type(list) == 'table' and type(list.rows) == 'table' and list.rows or {}
  for _, r in ipairs(rows) do
    if type(r) == 'table' and str(r.z) then n[groupOf(r)] = n[groupOf(r)] + 1 end
  end
  local out = {}
  for _, t in ipairs(V.TABS) do
    if n[t.key] > 0 or (t.key == 'journey' and n.reaches == 0) then
      out[#out + 1] = { key = t.key, text = t.text, count = n[t.key] }
    end
  end
  return out
end

-- the tab to show: the one asked when the list fills it, else the first one it fills
function V.pickTab(list, wanted)
  local tabs = V.tabs(list)
  for _, t in ipairs(tabs) do
    if t.key == wanted then return wanted end
  end
  return tabs[1] and tabs[1].key or 'journey'
end

-- the list: an act heading before the first zone of each act, then one row a zone
--   {kind = 'act', text} | {kind = 'zone', z, name, level = text, skip}
-- tab: 'journey' or 'reaches' (O1052), nil for every row
function V.rows(list, tab)
  local out = {}
  local rows = type(list) == 'table' and type(list.rows) == 'table' and list.rows or {}
  local lastAct
  for _, r in ipairs(rows) do
    if #out >= V.MAX_ROWS then break end
    local z = type(r) == 'table' and str(r.z) or nil
    if z and tab and groupOf(r) ~= tab then z = nil end
    if z then
      local act = str(r.a, '')
      if act ~= lastAct then
        out[#out + 1] = { kind = 'act', text = act }
        lastAct = act
      end
      local lo, hi = int(r.lo), int(r.hi)
      out[#out + 1] = { kind = 'zone', z = z, name = str(r.n, z),
        level = hi > lo and { 'Levels %d-%d', lo, hi } or { 'Level %d', lo }, skip = r.s == 1 }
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

function V.emptyLine(list, tab)
  if #V.rows(list, tab) == 0 then
    return { 'No waypoint is open yet. Walk into the start area of a zone to open its waypoint.' }
  end
  return nil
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
        crowd = { '%s (%d of %d)', V.CROWD_TEXT[lv], int(r.n), int(r.cap) }, colour = colour, here = r.here == true }
    end
  end
  return out
end
