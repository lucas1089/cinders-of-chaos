-- Pure rules of game_debufficons (client/MANIFEST.md "Debuff icons (O944)"): the server's messages, which debuffs of a
-- monster are shown (6 at most: your own first, then by kind), their place in the row, the time line under an icon and the
-- look of own and other players' debuffs. No engine call here (debufficons_test.lua runs it with plain Lua; server/tests/
-- debuff_icons_test.lua holds L.KINDS to the server's list).
DebuffIconsLogic = {}
local L = DebuffIconsLogic

L.OPCODE = 185                 -- server ChaosOpcodes.debuffIcons
L.OPTION = 'debuffIcons'       -- Options > Graphics "Debuff icons under monster bars" (base patch 0246), default on
-- the kinds in index order (server debuff_icons_config.lua `kinds`: the same list) = the cells of debuff_icons.png
L.KINDS = { 'burn', 'freeze', 'shock', 'poison', 'bleed', 'curse', 'slow', 'soak', 'daze', 'stun', 'confuse',
  'weaken', 'sunder', 'expose', 'taunt' }
-- what shows first when a monster has more than MAX: what holds it, then what hurts it
L.PRIORITY = { 'stun', 'freeze', 'slow', 'confuse', 'burn', 'bleed', 'poison', 'shock', 'curse', 'soak', 'daze',
  'taunt', 'sunder', 'expose', 'weaken' }
-- the tint of each kind's white glyph: ChaosKit token values (client/tools/gen_ui_kit.py TOKENS)
L.TINTS = {
  burn = '#ec6232',     -- element.fire
  freeze = '#7fd3f0',   -- element.ice
  shock = '#b070ff',    -- element.energy
  poison = '#5fbf3a',   -- element.earth
  bleed = '#ea5a72',    -- element.lifedrain
  curse = '#bc6ad4',    -- element.death
  slow = '#e3c04f',     -- warning
  soak = '#4aa0d0',     -- element.drown
  daze = '#f6e27a',     -- element.holy
  stun = '#ffd040',     -- rarity.legendary
  confuse = '#e080d0',  -- tint.chaos
  weaken = '#b0a090',   -- element.physical (the new spells' damage dealt debuff, O982)
  sunder = '#d9743a',   -- class.warrior (armour)
  expose = '#a35cf0',   -- rarity.rare (resistance)
  taunt = '#f07a66',    -- danger.text
}
L.IMAGE = '/images/chaos/debuffs/debuff_icons'
L.CELL = 12                    -- px of a cell of the strip
L.MAX = 6                      -- icons a monster shows
L.GAP = 1                      -- px between two icons
L.OWN_OPACITY = 1.0
L.OTHER_OPACITY = 0.5          -- another player's debuff (or one nobody owns)
L.ROW_DY = -24                 -- px from the creature's draw centre to the middle of the row (a 32 px tile, above the head,
                               -- under the engine's health bar)
L.ROW_H = 14                   -- the icon and its 1 px time line, 1 px apart
L.MAX_PAIRS = 256              -- monsters read from one message
L.MAX_ROWS = 16                -- debuffs read for one monster
L.MAX_MS = 3600000             -- a time left above an hour is taken as no known end
L.TICK_MS = 250                -- the time lines move this often while one is shown

L.INDEX, L.RANK = {}, {}
for i, name in ipairs(L.KINDS) do L.INDEX[name] = i end
for i, name in ipairs(L.PRIORITY) do L.RANK[name] = i end

local function num(v, d)
  v = tonumber(v)
  if v == nil or v ~= v or v == math.huge or v == -math.huge then return d end
  return v
end

function L.optionOn(value)
  return value ~= false
end

function L.hello(on)
  return { action = 'hello', data = { on = on and 1 or 0 } }
end

-- the server's cfg message -> {on} or nil when `msg` is not one
function L.parseCfg(msg)
  if type(msg) ~= 'table' or msg.action ~= 'cfg' or type(msg.data) ~= 'table' then return nil end
  return { on = msg.data.on == 1 }
end

-- the server's d message -> {{id, rows = {{kind, ms, stacks, own}}}} or nil; bad rows are skipped
function L.parseList(msg)
  if type(msg) ~= 'table' or msg.action ~= 'd' or type(msg.data) ~= 'table' or type(msg.data.l) ~= 'table' then
    return nil
  end
  local l, out = msg.data.l, {}
  for i = 1, math.min(#l, L.MAX_PAIRS * 2), 2 do
    local id, flat = num(l[i], nil), l[i + 1]
    if id and id > 0 and type(flat) == 'table' then
      local rows = {}
      for j = 1, math.min(#flat, L.MAX_ROWS * 4), 4 do
        local kind = L.KINDS[math.floor(num(flat[j], 0))]
        if kind then
          local ms = math.floor(num(flat[j + 1], 0))
          if ms < 0 or ms > L.MAX_MS then ms = 0 end
          rows[#rows + 1] = { kind = kind, ms = ms, stacks = math.max(0, math.floor(num(flat[j + 2], 0))),
            own = num(flat[j + 3], 0) == 1 }
        end
      end
      out[#out + 1] = { id = math.floor(id), rows = rows }
    end
  end
  return out
end

function L.newModel()
  return { lists = {} }   -- creature id -> sorted list of {kind, endAt (0: no known end), total, stacks, own}
end

local function better(a, b)
  if a.own ~= b.own then return a.own end
  local ra, rb = L.RANK[a.kind] or 99, L.RANK[b.kind] or 99
  if ra ~= rb then return ra < rb end
  return a.kind < b.kind
end

-- what the server said of creature `id` at `now`; an empty list forgets it. Returns the stored list (nil when none).
function L.set(model, id, rows, now)
  if type(rows) ~= 'table' or #rows == 0 then
    model.lists[id] = nil
    return nil
  end
  local list = {}
  for _, r in ipairs(rows) do
    list[#list + 1] = { kind = r.kind, endAt = r.ms > 0 and now + r.ms or 0, total = r.ms, stacks = r.stacks,
      own = r.own == true }
  end
  table.sort(list, better)
  while #list > L.MAX do list[#list] = nil end
  model.lists[id] = list
  return list
end

-- drop the ended debuffs of creature `id`; true when its list changed
function L.expire(model, id, now)
  local list = model.lists[id]
  if not list then return false end
  local changed = false
  for i = #list, 1, -1 do
    local e = list[i].endAt
    if e > 0 and e <= now then
      table.remove(list, i)
      changed = true
    end
  end
  if #list == 0 then model.lists[id] = nil end
  return changed
end

-- true while a shown debuff has a known end (the time lines need the tick)
function L.anyTimed(model)
  for _, list in pairs(model.lists) do
    for _, r in ipairs(list) do
      if r.endAt > 0 then return true end
    end
  end
  return false
end

-- the left edge of icon i (1-based) of n in a row `width` px wide, icons `size` px, centred
function L.slotX(i, n, size, width, gap)
  gap = gap or L.GAP
  local used = n * size + math.max(0, n - 1) * gap
  return math.floor((width - used) / 2 + 0.5) + (i - 1) * (size + gap)
end

-- the width of the whole row of L.MAX icons
function L.rowWidth(size, gap)
  gap = gap or L.GAP
  return L.MAX * size + (L.MAX - 1) * gap
end

-- the time line under an icon `size` px wide: px left of it (size when no known end)
function L.timeWidth(row, now, size)
  if row.endAt <= 0 or row.total <= 0 then return size end
  local left = row.endAt - now
  if left <= 0 then return 0 end
  return math.max(1, math.min(size, math.ceil(size * left / row.total)))
end

function L.clip(kind, cell)
  cell = cell or L.CELL
  return { x = ((L.INDEX[kind] or 1) - 1) * cell, y = 0, width = cell, height = cell }
end

function L.opacity(row)
  return row.own and L.OWN_OPACITY or L.OTHER_OPACITY
end

-- the text of an icon's tooltip key (tr() keys in pt_br.lua) and its stacks / seconds
L.NAMES = {
  burn = 'Burning', freeze = 'Frozen', shock = 'Shocked', poison = 'Poisoned', bleed = 'Bleeding', curse = 'Cursed',
  slow = 'Slowed', soak = 'Soaked', daze = 'Dazed', stun = 'Stunned', confuse = 'Confused',
  weaken = 'Weakened', sunder = 'Sundered', expose = 'Exposed', taunt = 'Taunted',
}

function L.seconds(row, now)
  if row.endAt <= 0 then return nil end
  return math.max(0, math.ceil((row.endAt - now) / 1000))
end

-- the row of a creature drawn `tiles` tiles wide on a `spr` px tile: {left, top} margins of the row widget whose centre is
-- the creature's draw centre (as game_statusfx's canvas), lifted by the engine's information lift `lift` (sprite px)
function L.rowMargins(spr, tiles, lift, width)
  spr = num(spr, 32)
  tiles = math.max(1, math.min(3, math.floor(num(tiles, 1))))
  local unit = spr / 32
  local shift = math.floor(-(tiles - 1) * spr / 2 + 0.5)
  local top = math.floor((L.ROW_DY - num(lift, 0)) * unit + 0.5) + shift - math.floor((tiles - 1) * spr / 2 + 0.5)
  return shift, top
end

return L
