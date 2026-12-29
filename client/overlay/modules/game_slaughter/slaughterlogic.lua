-- Pure helpers of the Slaughtering Grounds (O1177, game_slaughter; no client API), tested by slaughterlogic_test.lua.
-- Server: server/data/scripts/chaos/slaughter.lua (ChaosOpcodes.slaughter); the curse keys are slaughter_config.lua `curses`.
SlaughterLogic = {}
local L = SlaughterLogic

local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end

L.OPCODE = 135

local function num(v) return tonumber(v) or 0 end

-- a curse by key: its name and what it does (percent)
L.CURSES = {
  vigor = { name = function() return tr('Vigor') end, text = function(v) return tr('Monsters have %d%% more health', v) end },
  fury = { name = function() return tr('Fury') end, text = function(v) return tr('Monsters deal %d%% more damage', v) end },
  swiftness = { name = function() return tr('Swiftness') end, text = function(v) return tr('Monsters move %d%% faster', v) end },
  horde = { name = function() return tr('Horde') end, text = function(v) return tr('%d%% more monsters in every wave', v) end },
  elites = { name = function() return tr('Elites') end, text = function(v) return tr('%d%% more Magic and Rare monsters', v) end },
  tyrant = { name = function() return tr('Tyrant') end, text = function(v) return tr('Bosses have %d%% more health and hit harder', v) end },
  frailty = { name = function() return tr('Frailty') end, text = function(v) return tr('You take %d%% more damage', v) end },
  withering = { name = function() return tr('Withering') end, text = function(v) return tr('You receive %d%% less healing', v) end },
  weakness = { name = function() return tr('Weakness') end, text = function(v) return tr('You deal %d%% less damage', v) end }
}

L.RARITY = {
  { name = function() return tr('Common') end, color = '#c8c0b4' },
  { name = function() return tr('Uncommon') end, color = '#6fcf5c' },
  { name = function() return tr('Rare') end, color = '#5aa9f0' },
  { name = function() return tr('Legendary') end, color = '#f0a03c' }
}

-- the rarity colours of items by stored id (1 Common .. 10 Divine, 16 unique or set piece)
function L.itemColor(r)
  r = num(r)
  if r >= 16 then return '#e07b24' elseif r >= 10 then return '#c8e8ff' elseif r >= 5 then return '#ffd040' elseif r == 4 then return '#a35cf0'
  elseif r == 3 then return '#4a90ff' elseif r == 2 then return '#5ccf5c' end
  return '#c8c8c8'
end

-- the item of a card: {id, name, kind ('rare' .. 'unique'), color, tip}; nil without one
L.GIFTS = {
  rare = function() return tr('Rare item') end,
  legendary = function() return tr('Legendary item') end,
  set = function() return tr('Set item') end,
  unique = function() return tr('Unique item') end
}
function L.gift(o)
  local it = type(o) == 'table' and o.item
  if type(it) ~= 'table' or num(it.id) <= 0 or type(it.name) ~= 'string' then return nil end
  local kind = L.GIFTS[it.kind]
  return { id = num(it.id), name = it.name, kind = kind and kind() or '', color = L.itemColor(it.r),
    tip = type(it.tip) == 'table' and it.tip or nil }
end

function L.group(n)
  local out = tostring(math.floor(num(n))):reverse():gsub('(%d%d%d)', '%1,'):reverse():gsub('^,', '')
  return lnum(out)
end

function L.clock(seconds)
  seconds = math.max(0, math.floor(num(seconds)))
  if seconds ~= seconds or seconds > 1e9 then seconds = 0 end
  if seconds >= 3600 then
    return string.format('%d:%02d:%02d', math.floor(seconds / 3600), math.floor(seconds / 60) % 60, seconds % 60)
  end
  return string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
end

-- ---------------------------------------------------------------- the HUD
function L.title(h)
  if type(h) ~= 'table' then return tr('Slaughtering Grounds') end
  if h.st == 'rest' then return tr('Rest after wave %d', num(h.c)) end
  if h.st == 'wait' then return tr('Wave %d is coming', num(h.w) + 1) end
  if h.boss then return tr('Wave %d: boss', num(h.w)) end
  return tr('Wave %d', num(h.w))
end

function L.progress(h)
  if type(h) ~= 'table' or num(h.n) <= 0 or h.st ~= 'wave' then return type(h) == 'table' and h.st == 'rest' and 100 or 0 end
  return math.max(0, math.min(100, math.floor(num(h.k) * 100 / num(h.n))))
end

function L.status(h)
  if type(h) ~= 'table' then return '' end
  if h.st == 'rest' then return tr('Stop or go on') end
  if h.st == 'wait' then return tr('Get ready') end
  return tr('%d / %d slain', num(h.k), num(h.n))
end

function L.urgent(h)
  return type(h) == 'table' and h.st == 'wave' and num(h.t) <= 20
end

function L.bag(h)
  return tr('Locked: %s gold, %d items', L.group(type(h) == 'table' and h.gold or 0), num(type(h) == 'table' and h.items))
end

function L.bonus(xp, loot)
  if num(xp) <= 0 and num(loot) <= 0 then return tr('No curse yet') end
  return tr('Curses: +%d%% experience, +%d%% loot', num(xp), num(loot))
end

function L.curseLine(c)
  local def = type(c) == 'table' and L.CURSES[c.k]
  return def and def.text(num(c.v)) or ''
end

function L.curseTip(h)
  local out = {}
  for _, c in ipairs(type(h) == 'table' and type(h.curses) == 'table' and h.curses or {}) do
    local line = L.curseLine(c)
    if line ~= '' then out[#out + 1] = line end
  end
  return table.concat(out, '\n')
end

-- ---------------------------------------------------------------- the rest
function L.card(o)
  local def = type(o) == 'table' and L.CURSES[o.k]
  local rarity = type(o) == 'table' and L.RARITY[num(o.r)]
  if not def or not rarity then return nil end
  return { name = def.name(), rarity = rarity.name(), color = rarity.color, text = def.text(num(o.v)),
    reward = tr('+%d%% experience, +%d%% loot', num(o.xp), num(o.loot)) }
end

function L.restIntro(r)
  if r.lead then
    return tr('Stop now and keep everything, or take a curse and fight five more waves. If you fall, you keep only %d%%.', num(r.fall))
  end
  return tr('Stop now and keep everything, or wait: the leader takes the curse for those who go on. If you fall, you keep only %d%%.', num(r.fall))
end

function L.restNext(r)
  return r.boss and tr('A boss waits at the end of the next five waves.') or ''
end

-- ---------------------------------------------------------------- the end
function L.done(d)
  if type(d) ~= 'table' then return '' end
  local head = d.how == 'stop' and tr('You stopped after wave %d', num(d.w)) or tr('You fell after wave %d', num(d.w))
  return tr('%s. You keep %d%% of the loot: %s gold and %d items.', head, num(d.keep), L.group(d.gold), num(d.items))
end

-- ---------------------------------------------------------------- the window
L.BOARDS = {
  { key = 'solo_wave', name = function() return tr('Solo: waves') end },
  { key = 'solo_time', name = function() return tr('Solo: time') end },
  { key = 'group_wave', name = function() return tr('Group: waves') end },
  { key = 'group_time', name = function() return tr('Group: time') end }
}

function L.boardRows(info, key)
  local list = type(info) == 'table' and type(info.boards) == 'table' and info.boards[key]
  local out = {}
  for _, r in ipairs(type(list) == 'table' and list or {}) do
    local time = key:find('_time', 1, true) ~= nil
    r = type(r) == 'table' and r or {}
    out[#out + 1] = { place = num(r.p), name = tostring(r.n or ''), value = time and L.clock(r.t) or tr('Wave %d', num(r.w)),
      extra = time and '' or L.clock(r.t) }
  end
  return out
end

function L.boardHint(info, key)
  if key:find('_time', 1, true) then return tr('The shortest time to clear wave %d this season.', num(info.mark)) end
  return tr('The highest wave cleared this season; ties by the shorter time.')
end

function L.waveMarks(info)
  local boss, rest = num(info.bossEvery), num(info.restEvery)
  local marks = {}
  if boss < 1 or boss > 20 then return marks end
  for wave = 1, boss do
    local stop = rest > 0 and wave % rest == 0
    marks[wave] = {
      state = wave == boss and 'boss' or stop and 'stop' or 'normal',
      text = wave == boss and tr('Boss') or tostring(wave),
      tooltip = tr('Wave %d', wave),
    }
  end
  return marks
end

function L.rules(info)
  return tr('Waves come from four sides, each one harder. A boss every %d waves. Every %d waves you may stop with all the loot, or go on under one of three curses that raise experience and loot. If you fall, you keep %d%% of the loot. Solo or in a group of up to %d.',
    num(info.bossEvery), num(info.restEvery), num(info.fall), num(info.max))
end

function L.mine(info, mode)
  local m = type(info.mine) == 'table' and info.mine[mode]
  m = type(m) == 'table' and m or {}
  local label = mode == 1 and tr('Solo') or tr('Group')
  if num(m.w) <= 0 then return tr('%s: no result yet this season', label) end
  if num(m.m) > 0 then return tr('%s: wave %d in %s, wave %d in %s', label, num(m.w), L.clock(m.t), num(info.mark), L.clock(m.m)) end
  return tr('%s: wave %d in %s', label, num(m.w), L.clock(m.t))
end

function L.message(action, i)
  return { action = action, data = i and { i = i } or {} }
end
