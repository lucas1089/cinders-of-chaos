-- Pure helpers of the hunt tracker window (no client API), tested by huntmath_test.lua.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
HuntMath = {}
-- a ChaosKit token (client_chaos_theme kit_tokens.lua), the hex when the theme is not loaded (UI revamp batch 3)
local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

-- the seven rarities' names and colours by rarity id (same list as game_lootfilter and lootfilter_core.lua): 1 Common,
-- 2 Uncommon, 3 Magic, 4 Rare, 5 Legendary, 10 Divine; 6 .. 9 and 11 .. 15 only exist on items saved before the seven
-- rarities and are the rarity they became
local LEGENDARY = { name = 'Legendary', color = kit('rarity.legendary', '#ffd040') }
local DIVINE = { name = 'Divine', color = kit('rarity.divine', '#c8e8ff') }
HuntMath.RARITY = {
  [1] = { name = 'Common', color = kit('rarity.common', '#c8c8c8') }, [2] = { name = 'Uncommon', color = kit('rarity.uncommon', '#5ccf5c') },
  [3] = { name = 'Magic', color = kit('rarity.magic', '#4a90ff') }, [4] = { name = 'Rare', color = kit('rarity.rare', '#a35cf0') },
  [5] = LEGENDARY, [6] = LEGENDARY, [7] = LEGENDARY, [8] = LEGENDARY, [9] = LEGENDARY,
  [10] = DIVINE, [11] = DIVINE, [12] = DIVINE, [13] = DIVINE, [14] = DIVINE, [15] = DIVINE,
}
HuntMath.UNIQUE_COLOR = kit('rarity.unique', '#e07b24')
HuntMath.ORB_COLOR = kit('tint.chaos', '#e080d0')
HuntMath.TEXT_COLOR = kit('text.primary', '#f0e4d0')
HuntMath.GAIN_COLOR = kit('success', '#5fb35a')
HuntMath.LOSS_COLOR = kit('danger.text', '#f07a66')

-- 3725 -> "1h 02m 05s", 65 -> "1m 05s", 9 -> "9s"; days past 24 h
function HuntMath.duration(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  local d = math.floor(seconds / 86400)
  local h = math.floor((seconds % 86400) / 3600)
  local m = math.floor((seconds % 3600) / 60)
  local s = seconds % 60
  if d > 0 then return string.format('%dd %02dh %02dm', d, h, m) end
  if h > 0 then return string.format('%dh %02dm %02ds', h, m, s) end
  if m > 0 then return string.format('%dm %02ds', m, s) end
  return string.format('%ds', s)
end

-- 1234 -> "1.2k", 2500000 -> "2.5M", 3200000000 -> "3.2B"; keeps the sign (the units of client_chaos_numbers;
-- with the display scale a level-1000 session is in the billions)
function HuntMath.short(n)
  n = tonumber(n) or 0
  local sign = n < 0 and '-' or ''
  n = math.abs(n)
  local units = { { 1e12, 'T' }, { 1e9, 'B' }, { 1e6, 'M' }, { 1e3, 'k' } }
  for _, u in ipairs(units) do
    if n >= u[1] then
      local v = math.floor(n / u[1] * 10) / 10
      local text = (v == math.floor(v)) and string.format('%d', v) or string.format('%.1f', v)
      return sign .. text .. u[2]
    end
  end
  return sign .. string.format('%d', math.floor(n))
end

local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end
-- 1234567 -> "1,234,567"
function HuntMath.exact(n)
  n = math.floor(tonumber(n) or 0)
  local sign = n < 0 and '-' or ''
  local s = tostring(math.abs(n))
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse()
  if out:sub(1, 1) == ',' then out = out:sub(2) end
  return lnum((sign .. out))
end

-- session seconds shown now: the server's value, plus the time since it arrived while the session runs
function HuntMath.elapsed(sent, paused, receivedAt, now)
  sent = tonumber(sent) or 0
  if paused then return sent end
  return sent + math.max(0, (now or 0) - (receivedAt or 0))
end

-- the "next level" value: the time to the next level at the current rate ("-" without a rate); the experience left
-- goes in its tooltip
function HuntMath.nextLevel(ttl)
  ttl = tonumber(ttl) or -1
  if ttl < 0 then return '-' end
  return HuntMath.duration(ttl)
end

function HuntMath.profitColor(n)
  n = tonumber(n) or 0
  if n > 0 then return HuntMath.GAIN_COLOR end
  if n < 0 then return HuntMath.LOSS_COLOR end
  return HuntMath.TEXT_COLOR
end

local function cap(s)
  s = tostring(s or '?')
  return (s:gsub('^%l', string.upper))
end

-- label and colour of an item row: "[Legendary] Magic Sword", "[Unique] Soulreaper", "Orb of Upheaval"
function HuntMath.itemLabel(name, rarity, unique, orb)
  rarity = tonumber(rarity) or 0
  if unique == 1 or unique == true then return '[' .. tr('Unique') .. '] ' .. cap(name), HuntMath.UNIQUE_COLOR end
  local r = HuntMath.RARITY[rarity]
  if r then return '[' .. tr(r.name) .. '] ' .. cap(name), r.color end
  if orb == 1 or orb == true then return cap(name), HuntMath.ORB_COLOR end
  return cap(name), HuntMath.TEXT_COLOR
end

-- wire rows (arrays, see server hunt_core.lua H.state) -> tables
function HuntMath.lootRows(list)
  local out = {}
  for _, r in ipairs(type(list) == 'table' and list or {}) do
    if type(r) == 'table' then
      out[#out + 1] = { id = tonumber(r[1]) or 0, count = tonumber(r[2]) or 0, value = tonumber(r[3]) or 0,
        name = tostring(r[4] or '?'), rarity = tonumber(r[5]) or 0, unique = r[6] == 1, orb = r[7] == 1 }
    end
  end
  return out
end

function HuntMath.supplyRows(list)
  local out = {}
  for _, r in ipairs(type(list) == 'table' and list or {}) do
    if type(r) == 'table' then
      out[#out + 1] = { id = tonumber(r[1]) or 0, count = tonumber(r[2]) or 0, value = tonumber(r[3]) or 0,
        name = tostring(r[4] or '?') }
    end
  end
  return out
end

function HuntMath.specialRows(list)
  local out = {}
  for _, r in ipairs(type(list) == 'table' and list or {}) do
    if type(r) == 'table' then
      out[#out + 1] = { id = tonumber(r[1]) or 0, count = tonumber(r[2]) or 0, value = 0, name = tostring(r[3] or '?'),
        rarity = tonumber(r[4]) or 0, unique = r[5] == 1, orb = r[6] == 1 }
    end
  end
  return out
end

function HuntMath.killRows(list, total)
  local out = {}
  total = tonumber(total) or 0
  for _, r in ipairs(type(list) == 'table' and list or {}) do
    if type(r) == 'table' then
      local n = tonumber(r[2]) or 0
      out[#out + 1] = { name = tostring(r[1] or '?'), count = n,
        percent = total > 0 and math.floor(n * 100 / total + 0.5) or 0 }
    end
  end
  return out
end

-- plain-text summary for the clipboard
function HuntMath.summary(st, seconds)
  st = st or {}
  local lines = {
    tr('Hunt session: %s', HuntMath.duration(seconds or st.t)),
    'Experience: ' .. HuntMath.exact(st.xp) .. ' (' .. HuntMath.exact(st.xph) .. '/h)',
    tr('Loot: %s gold (%s/h)', HuntMath.exact(st.lv), HuntMath.exact(st.lvh)),
    'Supplies: ' .. HuntMath.exact(st.sv) .. ' gold',
    tr('Profit: %s gold (%s/h)', HuntMath.exact(st.pf), HuntMath.exact(st.pfh)),
    'Kills: ' .. HuntMath.exact(st.kc),
  }
  for _, k in ipairs(HuntMath.killRows(st.k, st.kc)) do
    lines[#lines + 1] = '  ' .. k.count .. 'x ' .. k.name
  end
  return table.concat(lines, '\n')
end

-- the width of a cell of the two number columns: the panel's inner width (less its padding) split in two less the
-- cell spacing, at most the cell the layout asks for. The fixed 304 (434 on a phone) was one pixel too wide for the
-- panel, so the grid fell back to one column of 14 rows that ran under the list tabs (UI tour: "Supplies/h" over them)
function HuntMath.statCellWidth(panelWidth, padLeft, padRight, spacing, preferred)
  local inner = (tonumber(panelWidth) or 0) - (tonumber(padLeft) or 0) - (tonumber(padRight) or 0)
  local cell = math.floor((inner - (tonumber(spacing) or 0)) / 2)
  preferred = tonumber(preferred)
  if preferred and cell > preferred then cell = preferred end
  return math.max(1, cell)
end
