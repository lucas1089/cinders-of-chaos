-- Pure helpers of the Wandering Paths / Sendas Errantes (O964, game_wanderingpaths; no client API), tested by
-- wanderingpathslogic_test.lua. Server: server/data/scripts/chaos/wandering_paths.lua (ChaosOpcodes.wanderingPaths). The
-- modifier keys are wandering_paths_config.lua `mods`, the option keys its `options` (server/tests/wandering_paths_test.lua
-- holds the MODS and OPTIONS below to them).
WanderingPathsLogic = {}
local L = WanderingPathsLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end

L.OPCODE = 100

-- the modifier lines by key (pt-BR in client_chaos_locale/pt_br.lua); v is the rolled value
L.MODS = {
  vitality = function(v) return tr('Monsters have +%d%% health', v) end,
  brutality = function(v) return tr('Monsters deal +%d%% damage', v) end,
  haste = function(v) return tr('Monsters move +%d faster', v) end,
  elites = function(v) return tr('+%d%% magic, rare and legendary monsters', v) end,
  reflection = function(v) return tr('Monsters reflect %d%% of the damage they take', v) end,
  warding = function(v) return tr('Monsters resist %d%% elemental damage', v) end,
  keen = function(v) return tr('Monster hits have a %d%% chance to deal 50%% more', v) end,
  ironhide = function(v) return tr('Monsters take %d%% less physical damage', v) end,
  festering = function(v) return tr('Monster hits have a %d%% chance to fester for 40%% more as earth over 6 s', v) end,
  spiteglass = function(v) return tr('Monsters reflect %d%% of the elemental damage they take', v) end,
  emberbrand = function(v) return tr('Monsters deal +%d%% of their damage as extra fire', v) end,
  frostbrand = function(v) return tr('Monsters deal +%d%% of their damage as extra ice', v) end,
  stormbrand = function(v) return tr('Monsters deal +%d%% of their damage as extra energy', v) end,
  cinder = function(v) return tr('Slain monsters burst for %d%% health', v) end,
  breach = function(v) return tr('%d%% of slain monsters tear open a breach of two more', v) end,
  dread = function(v) return tr('Magic, rare and legendary monsters have +%d%% health and damage', v) end,
  swarm = function(v) return tr('Each kill: %d x 25%% chance of one more monster', v) end,
  teeming = function(v) return tr('+%d%% chance of a new pack at a kill', v) end,
  warband = function(v) return tr('%d%% chance a kill calls a rare warband', v) end,
  brood = function() return tr("The monsters that come are of the hunt's strongest kind") end,
  withering = function() return tr('Players do not regenerate health') end,
  parched = function() return tr('Players do not regenerate mana') end,
  blight = function(v) return tr('Players receive %d%% less healing', v) end,
  searing = function(v) return tr('Players take %d%% more elemental damage', v) end,
  flaying = function(v) return tr('Players take %d%% more physical damage', v) end,
  sapping = function(v) return tr('Players deal %d%% less damage', v) end,
  scorched = function(v) return tr('Burning ground under the players: %d%% of max health a second', v) end,
  rimefloor = function(v) return tr('Freezing ground under the players: %d%% of max health a second and slowed', v) end,
  veilstorm = function(v) return tr('Marked storm strikes near the players: %d%% of max health', v) end,
  frayed = function(v) return tr("Players' maximum resistances are lowered by %d", v) end,
  waning = function(v) return tr('The path closes %d%% sooner', v) end,
  gilded = function(v) return tr('%d%% chance of a fleeing Treasure Goblin', v) end,
  coffer = function(v) return tr('%d%% chance of a guarded coffer', v) end,
  echo = function(v) return tr('%d%% chance of double loot', v) end
}

-- the gold options by key, in the window's order (cheapest first)
L.OPTIONS = {
  raise = function() return tr('Raise the hunt band') end,
  addmod = function() return tr('Add a modifier') end,
  harder = function() return tr('Harder path (with a boon)') end,
  reroll = function() return tr('Reroll the path') end
}
L.ORDER = { 'raise', 'addmod', 'harder', 'reroll' }

L.HINTS = {
  raise = function() return tr('A hunt about 5% above your level') end,
  addmod = function() return tr('One more modifier, never a boon') end,
  harder = function() return tr('Every modifier doubled and a boon') end,
  reroll = function() return tr('A new hunt and new modifiers') end
}

L.ROMAN = { 'I', 'II', 'III', 'IV', 'V' }
L.COLORS = { p = '#f0a070', s = '#8fb8f0', b = '#e3c04f' }

-- 1234567 -> "1,234,567" in English, "1.234.567" in pt-BR (ChaosLocale.localize)
function L.group(n)
  n = math.floor(tonumber(n) or 0)
  local s = tostring(n)
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse()
  out = out:gsub('^,', ''):gsub('^%-,', '-')
  return lnum(out)
end

-- 95 -> "1:35"
function L.clock(seconds)
  seconds = math.max(0, math.floor(tonumber(seconds) or 0))
  return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- ---------------------------------------------------------------- the offer
function L.modText(m)
  if type(m) ~= 'table' then return '' end
  local f = L.MODS[m.k]
  local text = f and f(tonumber(m.v) or 0) or tostring(m.k or '?')
  local t = tonumber(m.t) or 0
  if t > 0 and L.ROMAN[t] then
    text = text .. ' (' .. L.ROMAN[t] .. ')'
  end
  return text
end

function L.modColor(m)
  return L.COLORS[type(m) == 'table' and m.s or 'p'] or L.COLORS.p
end

-- the modifiers in the window's order: prefixes, suffixes, then the boons in gold
function L.mods(data)
  local out = {}
  for _, side in ipairs({ 'p', 's', 'b' }) do
    for _, m in ipairs(type(data) == 'table' and type(data.m) == 'table' and data.m or {}) do
      if type(m) == 'table' and m.s == side then out[#out + 1] = m end
    end
  end
  return out
end

function L.huntLine(d)
  if type(d) ~= 'table' or (d.h or '') == '' then return tr('No path') end
  return tr('%s (hunt level %d)', tostring(d.h), tonumber(d.lv) or 0)
end

function L.tierLine(d)
  return tr('Modifier tier %d', tonumber(type(d) == 'table' and d.t) or 1)
end

function L.minutesLine(d)
  return tr('The path lasts %d minutes', tonumber(type(d) == 'table' and d.min) or 0)
end

function L.rewardLine(b)
  b = type(b) == 'table' and b or {}
  return tr('Item quantity +%d%%, rarity +%d%%, experience +%d%%', tonumber(b.q) or 0, tonumber(b.r) or 0, tonumber(b.e) or 0)
end

function L.partyLine(d)
  local n = tonumber(type(d) == 'table' and d.n) or 1
  if n <= 1 then return tr('You walk alone') end
  return tr('%d of your party walk with you', n - 1)
end

function L.goldLine(d)
  return tr('Your gold: %s', L.group(type(d) == 'table' and d.g or 0))
end

function L.optionName(o)
  local f = type(o) == 'table' and L.OPTIONS[o.k]
  return f and f() or tr('Option')
end

function L.optionHint(o)
  local f = type(o) == 'table' and L.HINTS[o.k]
  return f and f() or ''
end

function L.price(o)
  return tr('%s gold', L.group(type(o) == 'table' and o.p or 0))
end

-- 'ok', 'bought', 'full', 'max', 'gold'
function L.optionState(o)
  if type(o) ~= 'table' then return 'max' end
  if o.ok then return 'ok' end
  return o.why or 'max'
end

function L.stateText(state)
  if state == 'bought' then return tr('Bought') end
  if state == 'full' then return tr('No room') end
  if state == 'gold' then return tr('Not enough gold') end
  if state == 'max' then return tr('No more') end
  return ''
end

-- the options in the window's order
function L.options(data)
  local by = {}
  for _, o in ipairs(type(data) == 'table' and type(data.o) == 'table' and data.o or {}) do
    if type(o) == 'table' and o.k ~= nil then by[o.k] = o end
  end
  local out = {}
  for _, k in ipairs(L.ORDER) do
    if by[k] then out[#out + 1] = by[k] end
  end
  return out
end

-- ---------------------------------------------------------------- the HUD
function L.hudTitle(h)
  if type(h) ~= 'table' or (h.h or '') == '' then return tr('Wandering Path') end
  return tostring(h.h)
end

function L.hudLine(h)
  h = type(h) == 'table' and h or {}
  return tr('%d slain, %d walking', tonumber(h.k) or 0, tonumber(h.n) or 1)
end

function L.urgent(h)
  return (tonumber(type(h) == 'table' and h.left) or 0) <= 120
end

function L.endText(why)
  if why == 'time' then return tr('The path closes. Well walked.') end
  if why == 'death' then return tr('The path ends with your fall.') end
  if why == 'left' then return tr('You left the path.') end
  if why == 'empty' then return tr('The path is empty and closes.') end
  return ''
end

-- O978: the leave warning outside the hunt's area. "warn" {s, msg}: s the seconds left, msg the server's text in the
-- player's language; {} (no s) clears it. Returns the seconds (a whole number of 1 or more) or nil
function L.warnSeconds(data)
  local s = tonumber(type(data) == 'table' and data.s or nil)
  if not s or s < 1 then return nil end
  return math.floor(s)
end

-- the line on screen: the server's text when it sent one, else our own
function L.warnText(data)
  local s = L.warnSeconds(data)
  if not s then return '' end
  local m = type(data.msg) == 'string' and data.msg or ''
  if m ~= '' then return m end
  return tr('You are leaving the path: %d s to return', s)
end

-- ---------------------------------------------------------------- messages
function L.offerMessage() return { action = 'offer', data = {} } end
function L.buyMessage(k) return { action = 'buy', data = { k = k } } end
function L.enterMessage() return { action = 'enter', data = {} } end
function L.leaveMessage() return { action = 'leave', data = {} } end
function L.hudMessage() return { action = 'hud', data = {} } end
